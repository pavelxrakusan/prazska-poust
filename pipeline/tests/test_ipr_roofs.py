"""Kontrola data/buildings/ipr/ (střechy IPR, formát PIR1, pipeline/build/ipr_roofs.py). V pp-dev:
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/tests/test_ipr_roofs.py

  - manifest: formát, atribuce a licence, soubory = dlaždice v manifestu (velikost, sha256), žádné cizí .bin, celek do 4 MB (centrum)
  - round-trip: kodér (encode_tile) -> dekodér (decode_tile) na syntetické budově a nezávislý rozbor bajtů podle popisu formátu (struct)
  - všechny `kod` existují v PBD1 (ve stejné dlaždici), profil má tolik hran jako půdorys RÚIAN, střechy leží nad půdorysem, normály střech nahoru
  - kontrola stáří: hřeben IPR sedí s hřebenem PBD1 v mezi manifestu
  - JS dekodér (pipeline/js/ipr_roofs_decode.js) dává přesně totéž co Python (sha256 polí)
Bez vygenerovaných dat (pipeline/build/ipr_roofs.py) selže, aby se test nepřeskakoval potichu.
"""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from pipeline.build import ipr_roofs as IR  # noqa: E402  (přidá si cestu ke shapely)
import numpy as np  # noqa: E402
from pipeline.build import bld_io  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(ROOT, 'data', 'buildings', 'ipr')
ok = True


def check(c, m):
    global ok
    print(('  OK      ' if c else '  SELHALO ') + m)
    ok &= bool(c)


def tile_path(tx, tz):
    return os.path.join(D, 'L1', '%d_%d.bin' % (tx, tz))


def spec_parse(blob):
    """Nezávislý rozbor podle popisu formátu (README): hlavička 'PIR1', tx i32, tz i32, n u32; na budovu kod u32, okap u16, nv, nt, npb u32,
    vrcholy (i16 x, i16 z, u16 y) po 5 cm (y od 150 m), indexy u16, třídy u8, profil (počet bodů u8, pak u16 t, u16 výška)."""
    import gzip
    raw = gzip.decompress(blob)
    assert raw[:4] == b'PIR1'
    tx, tz, n = struct.unpack('<iiI', raw[4:16])
    p = 16
    res = []
    for _ in range(n):
        kod, eave, nv, nt, npb = struct.unpack('<IHIII', raw[p:p + 18])
        p += 18
        vs = [struct.unpack('<hhH', raw[p + 6 * i:p + 6 * i + 6]) for i in range(nv)]
        p += 6 * nv
        ix = struct.unpack('<%dH' % (3 * nt), raw[p:p + 6 * nt])
        p += 6 * nt
        cl = list(raw[p:p + nt])
        p += nt
        pb = raw[p:p + npb]
        p += npb
        q, ne, npts = 0, 0, 0
        while q < len(pb):
            c = pb[q]
            q += 1 + 4 * c
            ne += 1
            npts += c
        res.append((kod, eave, vs, ix, cl, ne, npts))
    assert p == len(raw)
    return tx, tz, res


def test_manifest():
    check(os.path.exists(os.path.join(D, 'manifest.json')), 'manifest.json existuje (spusť pipeline/build/ipr_roofs.py)')
    if not ok:
        sys.exit(1)
    m = json.load(open(os.path.join(D, 'manifest.json'), encoding='utf8'))
    check(m['format'] == 'PIR1' and m['version'] == 1 and m['tileSize'] == 1280, 'formát PIR1, dlaždice L1 1280 m')
    check(m['license'] == 'CC BY 4.0' and 'IPR Praha' in m['attribution'] and 'data base ©' in m['attribution'], 'licence CC BY 4.0 a atribuce IPR')
    check(len(m['sheets']) >= 1 and all(s.get('item') for s in m['sheets']), 'zdroj: %d listů SM5 s id položky' % len(m['sheets']))
    files = sorted(f for f in os.listdir(os.path.join(D, 'L1')) if f.endswith('.bin'))
    names = sorted('%d_%d.bin' % (t[0], t[1]) for t in m['tiles'])
    check(files == names, 'soubory v L1/ = dlaždice v manifestu (%d)' % len(files))
    bad = tot = nb = 0
    for tx, tz, cnt, nbytes, sha in m['tiles']:
        b = open(tile_path(tx, tz), 'rb').read()
        tot += len(b)
        if len(b) != nbytes or hashlib.sha256(b).hexdigest() != sha:
            bad += 1
        nb += cnt
    check(bad == 0, 'velikost a sha256 všech dlaždic sedí s manifestem')
    check(tot == m['bytes'] and nb == m['buildings'], 'součty v manifestu: %d B, %d budov' % (tot, nb))
    check(tot < 4 * 1024 * 1024, 'celek %.2f MB (limit 4 MB pro centrum)' % (tot / 1048576))
    check(all(open(tile_path(t[0], t[1]), 'rb').read(2) == b'\x1f\x8b' for t in m['tiles']), 'dlaždice jsou gzip')
    return m


def test_roundtrip():
    """Syntetická budova: kodér -> dekodér, hodnoty na mřížce 5 cm musí vyjít přesně."""
    tx, tz = 3, -4
    ox, oz = tx * 1280, tz * 1280
    tri_a = np.array([[ox + 10.0, 200.0, oz + 20.0], [ox + 14.0, 203.5, oz + 20.0], [ox + 14.0, 203.5, oz + 26.5]])
    tri_b = np.array([[ox + 10.0, 200.0, oz + 20.0], [ox + 14.0, 203.5, oz + 26.5], [ox + 10.0, 200.0, oz + 26.5]])
    tri_c = np.array([[ox + 11.0, 204.0, oz + 21.0], [ox + 11.5, 205.0, oz + 21.0], [ox + 11.0, 205.0, oz + 21.5]])
    prof = [[[(0.0, 200.0), (1.0, 200.0)], [(0.0, 200.0), (0.5, 203.5), (1.0, 203.5)], []]]
    ntri = {0: 0, 1: 0, 2: 0, 3: 0}
    blob, nraw, npt = IR.encode_tile(tx, tz, [(123456789, 201.25, [(tri_a, 0), (tri_b, 1), (tri_c, 2)], prof), (7, 150.0, [(tri_a, 3)], [])], ntri)
    d = IR.decode_tile(blob)
    tx2, tz2, sp = spec_parse(blob)
    check((d['tx'], d['tz'], len(d['b'])) == (tx, tz, 2) and (tx2, tz2, len(sp)) == (tx, tz, 2), 'round-trip: hlavička a počet budov')
    b = d['b'][0]
    check(b['kod'] == 123456789 and abs(b['eave'] - 201.25) < 1e-9, 'round-trip: kod a okap')
    check(len(b['verts']) == 7 and b['idx'].shape == (3, 3) and list(b['cls']) == [0, 1, 2] and ntri == {0: 1, 1: 1, 2: 1, 3: 1}, 'round-trip: vrcholy se sdílejí, indexy, třídy')
    want = {(10.0, 200.0, 20.0), (14.0, 203.5, 20.0), (14.0, 203.5, 26.5), (10.0, 200.0, 26.5), (11.0, 204.0, 21.0), (11.5, 205.0, 21.0), (11.0, 205.0, 21.5)}
    got = {(round(x, 3), round(y, 3), round(z, 3)) for x, z, y in b['verts']}
    check(got <= want and len(got) == len(b['verts']), 'round-trip: souřadnice vrcholů (x, z lokálně k dlaždici, y n. m.) sedí na 5 cm')
    e = b['edges']
    check(len(e) == 3 and len(e[2]) == 0 and [len(x) for x in e] == [2, 3, 0] and abs(e[1][1][0] - 0.5) < 2e-5 and abs(e[1][1][1] - 203.5) < 1e-9, 'round-trip: profil po hranách (včetně prázdné hrany)')
    check(sp[0][0] == 123456789 and sp[0][5] == 3 and sp[0][6] == 5 and sp[1][0] == 7 and sp[1][5] == 0, 'nezávislý rozbor bajtů podle popisu formátu sedí')


def test_data(m):
    tiles = {}
    for tx, tz, *_ in m['tiles']:
        blob = open(tile_path(tx, tz), 'rb').read()
        tiles[(tx, tz)] = (IR.decode_tile(blob), spec_parse(blob))
    # shoda Python dekodéru s nezávislým rozborem
    same = True
    for (tx, tz), (d, (_tx, _tz, sp)) in tiles.items():
        for b, s in zip(d['b'], sp):
            same &= b['kod'] == s[0] and len(b['verts']) == len(s[2]) and len(b['cls']) == len(s[4]) and len(b['edges']) == s[5] and sum(len(e) for e in b['edges']) == s[6]
    check(same, 'dekodér = nezávislý rozbor (počty vrcholů, trojúhelníků, hran a bodů) na všech dlaždicích')
    # PBD1
    miss = det_out = dup = prof_bad = nbld = out_of_fp = flipped = degenerate = ntri = ridge_ok = ridge_n = 0
    lm = IR.landmark_kods()
    n_lm = 0
    lim = m['params']['max_ridge_diff_m']
    for (tx, tz), (d, _) in tiles.items():
        p = os.path.join(ROOT, 'data', 'buildings', 'L1', '%d_%d.bin' % (tx, tz))
        if not os.path.exists(p):
            miss += len(d['b'])
            continue
        t = bld_io.decode_tile(open(p, 'rb').read())
        byk = {int(r['kod']): i for i, r in enumerate(t['rec'])}
        seen = set()
        for b in d['b']:
            nbld += 1
            if b['kod'] in seen:
                dup += 1
            seen.add(b['kod'])
            i = byk.get(b['kod'])
            if i is None:
                miss += 1
                continue
            if b['kod'] in lm:
                n_lm += 1
            R = t['rec'][i]
            rings = t['rings'][i]
            if len(b['edges']) != sum(len(r) for r in rings):
                prof_bad += 1
            allv = np.vstack(rings)
            v = b['verts']
            wx, wz = v[:, 0] + tx * 1280, v[:, 1] + tz * 1280
            # vrcholy leží v obálce půdorysu (+ 0,3 m, detaily a střechy nepřesahují), ne mimo budovu
            idx, cls = b['idx'], b['cls']
            rv = np.unique(idx[cls <= 1].ravel())      # vrcholy střech (oříznuté na půdorys), detaily smí přesahovat
            if len(rv) and (wx[rv].min() < allv[:, 0].min() - 0.3 or wx[rv].max() > allv[:, 0].max() + 0.3 or wz[rv].min() < allv[:, 1].min() - 0.3 or wz[rv].max() > allv[:, 1].max() + 0.3):
                out_of_fp += 1
            if wx.min() < allv[:, 0].min() - 3 or wx.max() > allv[:, 0].max() + 3 or wz.min() < allv[:, 1].min() - 3 or wz.max() > allv[:, 1].max() + 3:
                det_out += 1
            if len(idx) and idx.max() >= len(v):
                prof_bad += 1
            a = v[idx[:, 1]] - v[idx[:, 0]]
            c = v[idx[:, 2]] - v[idx[:, 0]]
            # (x, z, y): normála y = a_z c_x - a_x c_z ... v souřadnicích (x, y, z) cross(a, c)[1] = a_z*c_x - a_x*c_z
            ny = a[:, 1] * c[:, 0] - a[:, 0] * c[:, 1]
            roof = cls <= 1
            flipped += int(np.sum(ny[roof] < -1e-6))
            degenerate += int(np.sum(np.abs(ny[roof]) < 1e-9))
            ntri += int(roof.sum())
            if roof.any():
                ridge_n += 1
                top = v[idx[roof].ravel(), 2].max()
                Rr = 150 + R['foot'] * 0.1 + R['ridge'] * 0.1
                ridge_ok += abs(top - Rr) <= lim + 2.5     # kusy pod 3 m2 (komínky, špičky) mohou ležet výš než kontrolované velké plochy
    check(miss == 0, 'všechna kod (%d budov) existují v PBD1 ve stejné dlaždici' % nbld)
    check(dup == 0, 'kod se v dlaždici neopakuje')
    check(prof_bad == 0, 'počet hran profilu = počet hran půdorysu RÚIAN, indexy v rozsahu')
    check(out_of_fp == 0, 'vrcholy střech leží v obálce půdorysu RÚIAN (mimo: %d z %d)' % (out_of_fp, nbld))
    check(det_out <= 0.005 * nbld, 'detaily nepřesahují obálku půdorysu o víc než 3 m (mimo: %d z %d)' % (det_out, nbld))
    check(flipped == 0, 'střechy mají normály nahoru (obrácených %d z %d trojúhelníků)' % (flipped, ntri))
    check(degenerate == 0, 'střechy bez degenerovaných trojúhelníků (%d)' % degenerate)
    check(ridge_ok >= 0.97 * ridge_n, 'hřeben IPR sedí s PBD1 v mezi %g m (+2,5 m pro malé kusy): %d z %d' % (lim, ridge_ok, ridge_n))
    check(m['stats']['landmark_replaced_with_ipr'] == n_lm, 'kusy pod dominantami (replaces_ruian) jsou v datech: %d (vynechání řeší hra za běhu)' % n_lm)
    return tiles


def test_js(m, tiles):
    node = shutil.which('node')
    if not node:
        check(False, 'Node není k dispozici')
        return
    tl = m['tiles']
    big = max(tl, key=lambda t: t[3])
    small = min(tl, key=lambda t: t[3])
    pick = {(big[0], big[1]), (small[0], small[1]), (tl[len(tl) // 2][0], tl[len(tl) // 2][1])}
    files = [tile_path(*k) for k in sorted(pick)]
    out = json.loads(subprocess.check_output([node, os.path.join(HERE, 'ipr_roofs_check.cjs')] + files))
    allok = True
    for f, (tx, tz) in zip(files, sorted(pick)):
        d = tiles[(tx, tz)][0]
        j = out[f]
        n = len(d['b'])
        kod = np.array([b['kod'] for b in d['b']], '<u4')
        eave = np.array([b['eave'] for b in d['b']], '<f4')
        vOff = np.cumsum([0] + [len(b['verts']) for b in d['b']]).astype('<u4')
        pos = np.concatenate([np.column_stack([b['verts'][:, 0], b['verts'][:, 2], b['verts'][:, 1]]) for b in d['b']]).astype('<f4')
        tOff = np.cumsum([0] + [len(b['cls']) for b in d['b']]).astype('<u4')
        idx = np.concatenate([b['idx'] for b in d['b']]).astype('<u2')
        cls = np.concatenate([b['cls'] for b in d['b']]).astype('u1')
        eOff = np.cumsum([0] + [len(b['edges']) for b in d['b']]).astype('<u4')
        edges = [e for b in d['b'] for e in b['edges']]
        pc = np.array([len(e) for e in edges], 'u1')
        pOff = np.cumsum([0] + [len(e) for e in edges]).astype('<u4')
        pt = np.array([t for e in edges for t, _ in e], '<f4')
        ph = np.array([h for e in edges for _, h in e], '<f4')
        want = {'kod': kod, 'eave': eave, 'vOff': vOff, 'pos': pos, 'tOff': tOff, 'idx': idx, 'cls': cls, 'eOff': eOff, 'pc': pc, 'pOff': pOff, 'pt': pt, 'ph': ph}
        good = j['n'] == n and j['tx'] == tx and j['tz'] == tz and j['ox'] == tx * 1280 and j['oz'] == tz * 1280 and j['find0'] == 0 and j['findX'] == -1
        for k, arr in want.items():
            if j[k] != hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest():
                print('    nesedí pole', k, f)
                good = False
        allok &= good
    check(allok, 'JS dekodér == Python dekodér na %d dlaždicích (všechna pole, find)' % len(files))


if __name__ == '__main__':
    man = test_manifest()
    test_roundtrip()
    tl = test_data(man)
    test_js(man, tl)
    print('CELKEM:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)
