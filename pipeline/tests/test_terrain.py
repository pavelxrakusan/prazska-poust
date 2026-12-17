"""Testy datové pipeline terénu. Spuštění v pp-dev:  python pipeline/tests/run_all.py
(Testy na hotových datech se přeskočí s hláškou, když beta2/data/terrain/ ještě neexistuje.)
Jiná složka s daty: proměnná prostředí TERRAIN_DIR (např. beta2/data/terrain_next, absolutní nebo od kořene projektu)."""
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs, tilefmt  # noqa: E402
import numpy as np  # noqa: E402

DATA = os.path.join(crs.ROOT, os.environ.get('TERRAIN_DIR') or os.path.join('beta2', 'data', 'terrain'))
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
    assert crs.tile_size(2) == crs.tile_size(1)              # L2 (4 m) má dlaždice jako L1
    assert crs.tile_size(3) * 2 == crs.tile_size(2)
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
    for lod in sorted(int(k[1:]) for k in manifest()['levels']):
        _check_seams(lod)


def _present(man):
    return sorted(int(k[1:]) for k in man['levels'])


def _l3_window(tx0, tz0, nt):
    """Sloučí nt x nt dlaždic L3 od (tx0, tz0) do jedné mřížky (výška v m); vrací (mřížka, index_i0, index_j0 ve vzorcích 2 m)."""
    n = 320
    g = np.zeros((nt * n + 1, nt * n + 1), dtype=np.float64)
    for dz in range(nt):
        for dx in range(nt):
            a, _ = load(3, tx0 + dx, tz0 + dz)
            g[dz * n:dz * n + n + 1, dx * n:dx * n + n + 1] = a.astype(np.float64) * 0.05 + 150.0
    return g


def _find_block(lod, nt, step_t):
    """Najde dlaždici `lod`, jejíž plocha je celá pokryta dlaždicemi L3 (nt x nt) -> (tx, tz, tx3, tz3)."""
    have3 = {(t[0], t[1]) for t in manifest()['levels']['L3']['tiles']}
    for tx, tz, *_ in manifest()['levels']['L%d' % lod]['tiles']:
        tx3, tz3 = tx * step_t, tz * step_t
        if all((tx3 + a, tz3 + b) in have3 for a in range(nt) for b in range(nt)):
            return tx, tz, tx3, tz3
    return None


def _tent_ref(g, ratio, cells):
    """Referenční tent filtr (nezávislá implementace přes konvoluci) ve vrcholech (index 1..cells-1 výstupu)."""
    r = ratio
    k = np.array([1.0 - abs(i) / r for i in range(-(r - 1), r)]) / r
    # horizontálně, pak vertikálně (plná konvoluce, valid)
    h = np.apply_along_axis(lambda v: np.convolve(v, k, mode='valid'), 1, g)    # (N, N-2r+2), index m = g[m + r-1]
    v = np.apply_along_axis(lambda c: np.convolve(c, k, mode='valid'), 0, h)
    # v[m, n] odpovídá vzorku g[m + r-1, n + r-1]; vrchol c výstupu je g[c*r]
    idx = np.arange(1, cells) * r - (r - 1)
    return v[np.ix_(idx, idx)]


def test_pyramid_is_filtered_from_l3():
    """Všechny hrubší úrovně = tent filtr dat 2 m (jednotný zdroj): vnitřní vrcholy dlaždice L0/L1/L2 se shodují s filtrem
    L3 dlaždic (do kvantizace 2 x 0,025 m). Platí jen pro novou pyramidu (L3 po celé obálce); u staré se přeskočí."""
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    man = manifest()
    if 2 not in _present(man):
        print('  (přeskočeno: stará pyramida bez L2, L1 je ze serverové pyramidy)'); return
    for lod, nt, ratio, cells in ((2, 2, 2, 320), (1, 2, 5, 128), (0, 4, 10, 128)):
        found = _find_block(lod, nt, 2 if lod != 0 else 4)
        assert found, ('nenalezen blok pokrytý L3', lod)
        tx, tz, tx3, tz3 = found
        g = _l3_window(tx3, tz3, nt)
        ref = _tent_ref(g, ratio, cells)
        t, _ = load(lod, tx, tz)
        got = t[1:cells, 1:cells].astype(np.float64) * 0.05 + 150.0
        err = np.abs(ref - got).max()
        print('  L%d vs tent(L3), dlaždice %d_%d: max |rozdíl| %.4f m' % (lod, tx, tz, err))
        assert err <= 0.0501, (lod, err)


def test_l3_cell_mean_vs_l1():
    """Průměr L3 (2 m) v buňce L1 (10 m kolem vrcholu, 5 x 5 vzorků) vs hodnota L1: max odchylka < 0,3 m kromě strmých hran
    (strmá hrana = lokální rozptyl L3 v okolí > 1 m; tam jen kontrola, že je odchylka menší než rozptyl).
    L1 je tent filtr (okno 2 buňky), box 1 buňky se od něj liší na ostrých žebrech (obrubníky, zdi): proto u nestrmých buněk
    > 99,9 % (ze všech dlaždic dohromady) pod 0,3 m a absolutní strop 0,6 m (naměřeno: p99 0,25 m, max 0,51 m u nestrmých)."""
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    man = manifest()
    if 2 not in _present(man):
        print('  (přeskočeno: stará pyramida, kde L1 je ze serverové pyramidy a s L3 nesedí)'); return
    tiles = man['levels']['L1']['tiles']
    have3 = {(t[0], t[1]) for t in man['levels']['L3']['tiles']}
    done = 0
    allerr = []
    for tx, tz, *_ in tiles[::40]:
        if not all((2 * tx + a, 2 * tz + b) in have3 for a in (0, 1) for b in (0, 1)):
            continue
        g = _l3_window(2 * tx, 2 * tz, 2)
        t1, _ = load(1, tx, tz)
        l1 = t1.astype(np.float64) * 0.05 + 150.0
        # vrcholy c=1..127 -> g[5c], okno 5 x 5 vzorků (+-2) = 10 m x 10 m
        idx = np.arange(1, 128) * 5
        acc = np.zeros((127, 127))
        mx = np.full((127, 127), -1e9); mn = np.full((127, 127), 1e9)
        for dj in range(-2, 3):
            for di in range(-2, 3):
                sub = g[np.ix_(idx + dj, idx + di)]
                acc += sub
                mx = np.maximum(mx, sub); mn = np.minimum(mn, sub)
        mean = acc / 25.0
        err = np.abs(mean - l1[1:128, 1:128])
        steep = (mx - mn) > 1.0
        e = err[~steep]
        assert e.max() < 0.6, (tx, tz, e.max())
        assert (err[steep] <= (mx - mn)[steep]).all()
        allerr.append(err[~steep])
        done += 1
    assert done >= 1
    e = np.concatenate([x.ravel() for x in allerr])
    assert (e >= 0.3).mean() < 0.001, (e >= 0.3).mean()
    print('  L3 průměr v buňce vs L1 (%d dlaždic): medián %.4f m, p99 %.3f m, max %.3f m' % (done, np.median(e), np.percentile(e, 99), e.max()))


def test_lod_consistency_l0_vs_l1():
    """L0 a L1 ve společných vrcholech (každý 2. vzorek L1) se u hladkého terénu shodují: střední |rozdíl| < 0,3 m
    (obě jsou filtry téhož zdroje, L0 jen širším okénkem)."""
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    lv0 = manifest()['levels']['L0']
    checked = 0
    for tx, tz, *_ in lv0['tiles'][::17]:
        t0, _ = load(0, tx, tz)
        n1 = 128
        g = np.zeros((2 * n1 + 1, 2 * n1 + 1), dtype=np.float64)
        ok = True
        for dx in (0, 1):
            for dz in (0, 1):
                p = os.path.join(DATA, crs.tile_name(1, tx * 2 + dx, tz * 2 + dz))
                if not os.path.exists(p):
                    ok = False
                    continue
                g[dz * n1:dz * n1 + n1 + 1, dx * n1:dx * n1 + n1 + 1] = load(1, tx * 2 + dx, tz * 2 + dz)[0] * 0.05 + 150.0
        if not ok:
            continue
        l0 = t0[2:-2, 2:-2].astype(np.float64) * 0.05 + 150.0
        pt = g[4:-4:2, 4:-4:2]
        assert pt.shape == l0.shape, (pt.shape, l0.shape)
        d = np.abs(pt - l0)
        assert d.mean() < 0.3, d.mean()
        checked += 1
    assert checked >= 1
    print('  L0 vs L1: zkontrolováno %d dlaždic' % checked)


def test_tile_sets_match_envelope():
    """Počet dlaždic v manifestu = počet dlaždic protínajících obálku (L3 navíc domácí výřez)."""
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    man = manifest()
    if 2 not in _present(man):
        print('  (přeskočeno: stará pyramida)'); return
    for lod in _present(man):
        want = set(crs.tiles_intersecting_prague(lod))
        if lod == 3:
            want |= set(crs.home_tiles())
        got = {(t[0], t[1]) for t in man['levels']['L%d' % lod]['tiles']}
        assert got == want, (lod, len(got), len(want))
        for tx, tz in list(got)[:3]:
            assert os.path.exists(os.path.join(DATA, crs.tile_name(lod, tx, tz)))


def test_height_range():
    if not HAVE:
        print('  (přeskočeno: data nejsou)'); return
    # skutečné rozsahy dlaždic (obálka s okrajem zasahuje i do okolí Prahy: Vltava u Klecan ~155 m, kopce u Řitky ~556 m)
    for k, lv in manifest()['levels'].items():
        lo, hi = lv['heightRange']
        assert 150 < lo < 200 and 380 < hi < 700, (k, lo, hi)
        assert hi < 150 + 65535 * 0.05
    lo3, hi3 = manifest()['levels']['L3']['heightRange']
    if 2 in _present(manifest()):
        assert 150 < lo3 and hi3 < 700      # L3 po celé obálce
    else:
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
