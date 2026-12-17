"""Testy datové pipeline terénu. Spuštění v pp-dev:  python pipeline/tests/run_all.py
(Testy na hotových datech se přeskočí s hláškou, když beta2/data/terrain/ ještě neexistuje.)"""
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs, tilefmt  # noqa: E402
import numpy as np  # noqa: E402

DATA = os.path.join(crs.ROOT, 'beta2', 'data', 'terrain')
HAVE = os.path.exists(os.path.join(DATA, 'manifest.json'))
_man = []


def manifest():
    if not _man:
        _man.append(json.load(open(os.path.join(DATA, 'manifest.json'), encoding='utf8')))
    return _man[0]


def load(lod, tx, tz):
    return tilefmt.decode_tile(open(os.path.join(DATA, crs.tile_name(lod, tx, tz)), 'rb').read())


# ---------- souřadnice ----------

def test_roundtrip_wgs84_5514_world():
    rng = np.random.default_rng(1)
    lon = rng.uniform(14.2, 14.75, 2000)
    lat = rng.uniform(49.92, 50.2, 2000)
    x, z = crs.lonlat_to_world(lon, lat)
    lon2, lat2 = crs.world_to_lonlat(x, z)
    # chyba v metrech: 1e-9 stupně ~ 0,1 mm
    err = np.hypot((lon2 - lon) * 71600, (lat2 - lat) * 111200)
    assert err.max() < 0.01, err.max()
    e, n = crs.world_to_sjtsk(x, z)
    x2, z2 = crs.sjtsk_to_world(e, n)
    assert np.abs(x2 - x).max() < 1e-6 and np.abs(z2 - z).max() < 1e-6


def test_world_axes():
    x1, z1 = crs.lonlat_to_world(14.43, 49.98)
    x2, z2 = crs.lonlat_to_world(14.44, 49.98)
    x3, z3 = crs.lonlat_to_world(14.43, 49.99)
    assert x2 > x1          # východ = +x
    assert z3 < z1          # sever = -z
    cx, cz = crs.lonlat_to_world(14.422705765, 49.987356558)
    assert abs(cx) < 400 and abs(cz) < 400   # střed herní mapy blízko počátku


def test_known_points_in_correct_tile():
    # Václavské náměstí (střed) 50.0810 N, 14.4281 E; Točná (Praha 12) 49.9855 N, 14.4186 E; Zličín 50.0553 N, 14.2776 E
    pts = {'Václavák': (14.4281, 50.0810), 'Točná': (14.4186, 49.9855), 'Zličín': (14.2776, 50.0553)}
    for name, (lon, lat) in pts.items():
        x, z = crs.lonlat_to_world(lon, lat)
        x, z = float(x), float(z)
        for lod in (0, 1, 3):
            tx, tz = crs.tile_index(lod, x, z)
            x0, z0 = crs.tile_origin(lod, tx, tz)
            T = crs.tile_size(lod)
            assert x0 <= x < x0 + T and z0 <= z < z0 + T, (name, lod)
        if HAVE:
            for lod in (0, 1):
                tx, tz = crs.tile_index(lod, x, z)
                assert crs.tile_name(lod, tx, tz) is not None
                assert os.path.exists(os.path.join(DATA, crs.tile_name(lod, tx, tz))), (name, lod, tx, tz)
    # Točná je v domácím výřezu -> musí být i dlaždice L3
    if HAVE:
        x, z = crs.lonlat_to_world(14.4186, 49.9855)
        tx, tz = crs.tile_index(3, float(x), float(z))
        assert os.path.exists(os.path.join(DATA, crs.tile_name(3, tx, tz)))


def test_tile_geometry_consistent():
    for lod, d in crs.LODS.items():
        assert abs(d['step'] * d['cells'] - crs.tile_size(lod)) < 1e-9
    assert crs.tile_size(0) == 2 * crs.tile_size(1)          # quadtree L0 -> L1
    assert crs.tile_size(3) * 2 == crs.tile_size(1)          # L3 dlaždice = polovina L1
    ht = crs.home_tiles()
    assert len(ht) == 196
    assert min(t[0] for t in ht) * crs.tile_size(3) <= -crs.HOME_HALF
    assert (max(t[0] for t in ht) + 1) * crs.tile_size(3) >= crs.HOME_HALF


# ---------- formát dlaždice ----------

def test_codec_roundtrip_lossless():
    rng = np.random.default_rng(2)
    base = np.cumsum(np.cumsum(rng.integers(-3, 4, (129, 129)), axis=0), axis=1)
    vq = np.clip(base + 5000, 0, 65534).astype(np.uint16)
    vq[0, 0] = 5000
    vq[5, 7] = 65535     # NODATA
    for shuffle in (True, False):
        blob = tilefmt.encode_tile(vq, 1, -3, 4, 10.0, -3840.0, 5120.0, 150.0, 0.05, shuffle=shuffle)
        out, meta = tilefmt.decode_tile(blob)
        assert np.array_equal(out, vq)
        assert meta['tx'] == -3 and meta['tz'] == 4 and meta['nx'] == 129 and meta['lod'] == 1
        assert meta['step'] == 10.0 and meta['x0'] == -3840.0 and meta['z0'] == 5120.0
    # extrémy a skoky (wraparound)
    vq = np.array([[0, 65535, 0], [65535, 0, 65535], [1, 2, 3]], dtype=np.uint16)
    out, _ = tilefmt.decode_tile(tilefmt.encode_tile(vq, 0, 0, 0, 20.0, 0.0, 0.0, 150.0, 0.05))
    assert np.array_equal(out, vq)


def test_quantization_error():
    rng = np.random.default_rng(3)
    h = rng.uniform(170, 420, 100000).astype(np.float32)
    q = tilefmt.quantize(h, 150.0, 0.05)
    back = tilefmt.dequantize(q, 150.0, 0.05)
    assert np.abs(back - h).max() <= 0.025 + 1e-4
    assert tilefmt.quantize(np.array([np.nan]), 150.0, 0.05)[0] == 65535


# ---------- na hotových datech ----------

def test_manifest_matches_files():
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    man = manifest()
    assert man['crs']['E0'] == crs.E0 and man['crs']['N0'] == crs.N0
    assert 'ČÚZK' in man['attribution'] and 'CC BY 4.0' in man['attribution']
    n = 0
    for k, lv in man['levels'].items():
        for tx, tz, nb, mn, mx, sha in lv['tiles']:
            b = open(os.path.join(DATA, crs.tile_name(lv['lod'], tx, tz)), 'rb').read()
            assert len(b) == nb and hashlib.sha256(b).hexdigest() == sha, (k, tx, tz)
            n += 1
    assert n == man['stats']['totalFiles']


def _check_seams(lod):
    lv = manifest()['levels']['L%d' % lod]
    have = {(t[0], t[1]) for t in lv['tiles']}
    pairs = 0
    for tx, tz in sorted(have):
        a, _ = load(lod, tx, tz)
        if (tx + 1, tz) in have:
            b, _ = load(lod, tx + 1, tz)
            assert np.array_equal(a[:, -1], b[:, 0]), (lod, 'x-šev', tx, tz)
            pairs += 1
        if (tx, tz + 1) in have:
            b, _ = load(lod, tx, tz + 1)
            assert np.array_equal(a[-1, :], b[0, :]), (lod, 'z-šev', tx, tz)
            pairs += 1
    assert pairs > 0
    print('  L%d: %d sousedních párů se shoduje' % (lod, pairs))


def test_seams_all_lods():
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    for lod in (0, 1, 3):
        _check_seams(lod)


def test_lod_consistency_l0_vs_l1():
    """Vzorek L0 = vážený průměr 3x3 vzorků L1 [1,2,1]x[1,2,1]/16 (do kvantizace); a jen mírná odchylka od prostého bodu L1."""
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    lv0 = manifest()['levels']['L0']
    checked = 0
    for tx, tz, *_ in lv0['tiles'][::17]:
        t0, _ = load(0, tx, tz)
        # L1 dlaždice, které leží uvnitř téhle L0 dlaždice (2 x 2)
        full = {}
        ok = True
        for dx in (0, 1):
            for dz in (0, 1):
                p = os.path.join(DATA, crs.tile_name(1, tx * 2 + dx, tz * 2 + dz))
                if not os.path.exists(p):
                    ok = False
                    break
                full[(dx, dz)] = load(1, tx * 2 + dx, tz * 2 + dz)[0]
            if not ok:
                break
        if not ok:
            continue
        n1 = 128
        g = np.zeros((2 * n1 + 1, 2 * n1 + 1), dtype=np.float64)
        for (dx, dz), a in full.items():
            g[dz * n1:dz * n1 + n1 + 1, dx * n1:dx * n1 + n1 + 1] = a
        g = g * 0.05 + 150.0
        c = g[1:-1:2, 1:-1:2]   # vnitřní vzorky L0 (index 1..127), střed 3x3 okolí je g[2i, 2j]
        k = np.array([1, 2, 1]) / 4.0
        pad = g
        f = pad[1:-1, 1:-1] * 0
        sm = (pad[:, :-2] * k[0] + pad[:, 1:-1] * k[1] + pad[:, 2:] * k[2])
        sm = sm[:-2, :] * k[0] + sm[1:-1, :] * k[1] + sm[2:, :] * k[2]    # (255, 255), index m ~ g[m+1]
        pred = sm[1::2, 1::2]                                               # vrcholy L0 1..127 -> g[2i]
        l0 = t0[1:-1, 1:-1].astype(np.float64) * 0.05 + 150.0
        assert pred.shape == l0.shape, (pred.shape, l0.shape)
        err = np.abs(pred - l0).max()
        assert err <= 0.05 + 1e-6, err          # kvantizace L1 i L0 (každá 0,025) + zaokrouhlení
        # a L0 není daleko od prostého bodu L1 (hladký terén): průměr rozdílu < 0,3 m
        pt = g[2:-2:2, 2:-2:2]
        assert np.abs(pt - l0).mean() < 0.3
        checked += 1
    assert checked >= 1
    print('  L0 vs L1: zkontrolováno %d dlaždic' % checked)


def test_l3_vs_l1_sampling():
    """Domácí výřez: L3 (2 m) a L1 (10 m) ve společných vrcholech (každý 5. vzorek) mají shodné výšky jen přibližně
    (server vzorkuje 10 m z přehledové pyramidy). Test hlídá, že nejsou posunuté (medián |rozdíl| < 0,5 m)."""
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    t3, _ = load(3, 0, 0)    # x,z in [0, 640]
    t1, _ = load(1, 0, 0)    # x,z in [0, 1280]
    a = t3[0:321:5, 0:321:5].astype(np.float64) * 0.05 + 150   # x = 0..640 po 10 m
    b = t1[0:65, 0:65].astype(np.float64) * 0.05 + 150
    d = np.abs(a - b)
    print('  L3 vs L1 ve společných bodech: medián %.3f m, p99 %.3f m, max %.3f m' % (np.median(d), np.percentile(d, 99), d.max()))
    assert np.median(d) < 0.5


def test_height_range():
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    # skutečné rozsahy dlaždic (obálka s okrajem zasahuje i do okolí Prahy: Vltava u Klecan ~155 m, kopce u Řitky ~556 m)
    for k, lv in manifest()['levels'].items():
        lo, hi = lv['heightRange']
        assert 150 < lo < 200 and 380 < hi < 700, (k, lo, hi)
        assert hi < 150 + 65535 * 0.05
    lo3, hi3 = manifest()['levels']['L3']['heightRange']
    assert 180 < lo3 and hi3 < 420      # domácí výřez je uvnitř Prahy (177-399 m n. m.)


def test_home_crop_on_pixel():
    """Ořez výřezu sedí na vzorek: L3 dlaždice (0,0) začíná na světových x0=z0=0 a krok je přesně 2 m."""
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    _, m = load(3, 0, 0)
    assert m['x0'] == 0 and m['z0'] == 0 and m['step'] == 2.0 and m['nx'] == 321
    _, m = load(3, -7, -7)
    assert m['x0'] == -4480 and m['z0'] == -4480
    # sedí i na S-JTSK mřížku 2 m (E0, N0 jsou celé kilometry)
    assert (crs.E0 + m['x0']) % 2 == 0 and (crs.N0 - m['z0']) % 2 == 0


if __name__ == '__main__':
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print('OK   ', name)
            except Exception as ex:  # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc()
                print('FAIL ', name, ex)
    print('CELKEM:', 'OK' if not fails else 'SELHALO (%d)' % fails)
    sys.exit(1 if fails else 0)
