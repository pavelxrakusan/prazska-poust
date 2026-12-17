"""Binární formát dlaždic budov beta2 (PBD1), viz beta2/data/buildings/README.md. Kodér a dekodér v Pythonu.

Soubor je gzip (mtime = 0). Po rozbalení: hlavička 36 B, záznamy budov, délky prstenců, vrcholy, textová halda.
Všechno little-endian.
"""
import gzip
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402,F401
import numpy as np  # noqa: E402

MAGIC = b'PBD1'
VERSION = 1
HEADER = 36
XY_QUANT = 0.05        # m, souřadnice vrcholů a kvantum int16 (rozsah +-1638 m od počátku dlaždice)
M_QUANT = 0.1          # m, výšky, rozměry a střed obdélníku
FOOT_OFFSET = 150.0    # m n. m., foot = round((h - 150) / 0.1)
AZ_STEPS = 256         # azim = round(úhel / 2pi * 256), úhel v rovině (x východ, z jih), od +x k +z

# (jméno, typ, popis)
FIELDS = [
    ('kod', '<u4', 'kód stavebního objektu RÚIAN (kod)'),
    ('iskn', '<u4', 'ISKN id budovy (isknbudovaid), 0 = není'),
    ('ring_start', '<u4', 'index prvního prstence v tabulce délek prstenců'),
    ('str_off', '<u4', 'offset čísla domovního v textové haldě'),
    ('zastavena', '<u4', 'zastavěná plocha z RÚIAN, m2 (0 = neuvedeno)'),
    ('podlahova', '<u4', 'podlahová plocha z RÚIAN, m2 (0 = neuvedeno)'),
    ('obestaveny', '<u4', 'obestavěný prostor z RÚIAN, m3 (0 = neuvedeno)'),
    ('cast_obce', '<u4', 'kód části obce (0 = neuvedeno)'),
    ('foot', '<u2', 'výška paty = nízký percentil terénu (DMR 5G) pod půdorysem: (h - 150) / 0,1 m'),
    ('eave', '<u2', 'okap, výška nad patou, po 0,1 m'),
    ('ridge', '<u2', 'hřeben (nejvyšší bod střechy), výška nad patou, po 0,1 m'),
    ('cx', '<i2', 'střed orientovaného obdélníku střechy, x lokálně k dlaždici, po 0,1 m'),
    ('cz', '<i2', 'totéž z'),
    ('rect_a', '<u2', 'poloviční délka obdélníku ve směru hřebene, po 0,1 m'),
    ('rect_b', '<u2', 'poloviční šířka obdélníku kolmo na hřeben, po 0,1 m'),
    ('ridge_len', '<u2', 'délka hřebene, po 0,1 m (0 = pultová, stanová, plochá)'),
    ('ridge_off', '<i2', 'posun hřebene od osy obdélníku kolmo na hřeben, po 0,1 m'),
    ('byty', '<u2', 'počet bytů (65535 = neuvedeno)'),
    ('rok', '<u2', 'rok dokončení (0 = neuvedeno)'),
    ('area', '<u2', 'plocha půdorysu spočtená z geometrie, m2 (max 65535)'),
    ('str_len', '<u1', 'délka čísla domovního v bajtech UTF-8'),
    ('podlazi', '<u1', 'počet podlaží (nadzemních) z RÚIAN, 0 = neuvedeno'),
    ('vyuziti', '<u1', 'způsob využití (zpusobvyuzitikod), 0 = neuvedeno'),
    ('konstrukce', '<u1', 'druh konstrukce (druhkonstrukcekod), 0 = neuvedeno; 4 a 41-43 = panel'),
    ('vytah', '<u1', 'výtah (vybavenivytahemkod): 1 s výtahem, 2 bez, 9 nezjištěno, 0 neuvedeno'),
    ('vytapeni', '<u1', 'způsob vytápění (zpusobvytapenikod), 0 = neuvedeno'),
    ('typ_so', '<u1', 'typ stavebního objektu (typstavebnihoobjektukod)'),
    ('roof', '<u1', 'typ střechy, viz ROOF_TYPES'),
    ('azim', '<u1', 'azimut hřebene (pultová: směr vzestupu) v 1/256 otáčky, viz README'),
    ('slope', '<u1', 'sklon střechy ve stupních'),
    ('hsrc', '<u1', 'zdroj výšky, viz HEIGHT_SRC'),
    ('fit_rms', '<u1', 'střední chyba proložení střechy rastrem, v cm (255 = max), 0 u záložní výšky'),
    ('terr_range', '<u1', 'rozpětí terénu pod půdorysem (p95 - p5), po 0,1 m, max 25,5 m'),
    ('flags', '<u1', 'bit0 vícedílný objekt, bit1 záložní typ střechy (z využití), bit2 mimo rastr IPR'),
    ('ring_count', '<u1', 'počet prstenců budovy (vnější + díry)'),
    ('reserved', '<u1', '0'),
]
DTYPE = np.dtype([(n, t) for n, t, _ in FIELDS])
REC = DTYPE.itemsize
assert REC == 72, REC

ROOF_TYPES = {0: 'plochá', 1: 'pultová', 2: 'sedlová', 3: 'valbová', 4: 'stanová', 5: 'složitá'}
ROOF_FLAT, ROOF_MONO, ROOF_GABLE, ROOF_HIP, ROOF_PYR, ROOF_COMPLEX = range(6)
HEIGHT_SRC = {0: 'raster IPR (výšky budov)', 1: 'záloha: počet podlaží z RÚIAN (3 m na patro + 1 m)',
              2: 'záloha: typické podlaží podle využití'}
FLAG_MULTI, FLAG_ROOF_FALLBACK, FLAG_NO_RASTER = 1, 2, 4


def build_tile(tx, tz, items):
    """items: seznam dict {'rec': dict polí DTYPE (bez ring_start/str_off/str_len/ring_count), 'rings': [N x 2 world x,z],
    'tel': str}. Vrací gzip bajty. Prstence se kvantizují lokálně k počátku dlaždice (x - tx*T)."""
    T = crs.tile_size(1)
    ox, oz = tx * T, tz * T
    n = len(items)
    recs = np.zeros(n, dtype=DTYPE)
    ring_len = []
    verts = []
    strings = bytearray()
    for i, it in enumerate(items):
        r = recs[i]
        for k, v in it['rec'].items():
            r[k] = v
        r['ring_start'] = len(ring_len)
        r['ring_count'] = len(it['rings'])
        for ring in it['rings']:
            q = np.rint(np.column_stack([(ring[:, 0] - ox), (ring[:, 1] - oz)]) / XY_QUANT)
            assert np.abs(q).max() < 32768, ('půdorys mimo rozsah int16', tx, tz)
            verts.append(q.astype('<i2'))
            ring_len.append(len(ring))
        b = it['tel'].encode('utf8')[:255]
        r['str_off'] = len(strings)
        r['str_len'] = len(b)
        strings += b
    vq = np.concatenate(verts) if verts else np.zeros((0, 2), '<i2')
    head = struct.pack('<4sBBHiiIIIIf', MAGIC, VERSION, 1, REC, tx, tz, n, len(ring_len), len(vq), len(strings), XY_QUANT)
    assert len(head) == HEADER
    raw = head + recs.tobytes() + np.asarray(ring_len, '<u2').tobytes() + vq.astype('<i2').tobytes() + bytes(strings)
    return gzip.compress(raw, 9, mtime=0)


def decode_tile(blob):
    """Vrací dict: tx, tz, quant, rec (strukturované pole), rings (seznam budov, každá seznam float64 polí N x 2 ve
    světových souřadnicích), tel (seznam čísel domovních), ring_len, verts (int16 N x 2), raw_strings."""
    raw = gzip.decompress(blob) if blob[:2] == b'\x1f\x8b' else blob
    assert raw[:4] == MAGIC
    ver, lod, rec_size, tx, tz, n, nr, nv, ns, quant = struct.unpack('<BBHiiIIIIf', raw[4:HEADER])
    assert ver == VERSION and rec_size == REC
    o = HEADER
    recs = np.frombuffer(raw, dtype=DTYPE, count=n, offset=o)
    o += n * REC
    ring_len = np.frombuffer(raw, dtype='<u2', count=nr, offset=o)
    o += nr * 2
    verts = np.frombuffer(raw, dtype='<i2', count=nv * 2, offset=o).reshape(nv, 2)
    o += nv * 4
    strings = raw[o:o + ns]
    T = crs.tile_size(1)
    ox, oz = tx * T, tz * T
    ends = np.zeros(nr + 1, dtype=np.int64)
    ends[1:] = np.cumsum(ring_len, dtype=np.int64)
    rings = []
    tel = []
    for r in recs:
        lst = []
        for k in range(int(r['ring_start']), int(r['ring_start']) + int(r['ring_count'])):
            v = verts[ends[k]:ends[k + 1]].astype(np.float64) * quant
            lst.append(np.column_stack([v[:, 0] + ox, v[:, 1] + oz]))
        rings.append(lst)
        tel.append(strings[int(r['str_off']):int(r['str_off']) + int(r['str_len'])].decode('utf8'))
    return dict(tx=tx, tz=tz, quant=quant, rec=recs, rings=rings, tel=tel, ring_len=ring_len, verts=verts, strings=strings)
