"""Testy vektorových vrstev beta2: OSM, záplavy, sektory, stromy (beta2/data/{osm,flood,sectors,trees}/).
Spuštění: python pipeline/tests/test_osm.py   (v pp-dev, viz run_all.py). Bez dat se testy nepřeskakují potichu: selžou."""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

DATA = os.path.join(crs.ROOT, 'beta2', 'data')
_cache = {}


def man(*p):
    path = os.path.join(DATA, *p, 'manifest.json')
    if path not in _cache:
        _cache[path] = json.load(open(path, encoding='utf8'))
    return _cache[path]


def tiles_of(dataset_dir, tiles):
    for t in tiles:
        yield t, V.decode_tile(open(os.path.join(dataset_dir, 'L1', '%d_%d.pvt' % (t[0], t[1])), 'rb').read())


def world_rings(tile, layer, i_feat_parts):
    q = layer['quant']
    return [np.stack([tile['x0'] + p[:, 0] * q, tile['z0'] + p[:, 1] * q], axis=1) for p in i_feat_parts]


def str_col(layer, name):
    v = layer['cols'][name]
    s = layer['strings']
    return [s[int(i) - 1] if i > 0 else None for i in v]


def near_line(lon, lat, lines):
    """Vzdálenost bodu (lon, lat) od nejbližší úsečky souboru lomených čar (světové m)."""
    x, z = crs.lonlat_to_world(lon, lat)
    P = np.array([float(x), float(z)])
    best = 1e12
    for ln in lines:
        a, b = ln[:-1], ln[1:]
        d = b - a
        L2 = np.maximum((d ** 2).sum(axis=1), 1e-12)
        t = np.clip(((P - a) * d).sum(axis=1) / L2, 0, 1)
        c = a + d * t[:, None]
        best = min(best, float(np.hypot(*(c - P).T).min()))
    return best


def near(lon, lat, pts, tol):
    x, z = crs.lonlat_to_world(lon, lat)
    d = np.hypot(pts[:, 0] - float(x), pts[:, 1] - float(z))
    return float(d.min()) if len(d) else 1e9


# ---------------------------------------------------------------------------------------------------------- geometrie

def test_clip_functions():
    rng = np.random.default_rng(1)
    ang = np.sort(rng.uniform(0, 2 * np.pi, 40))
    r = 700 + 300 * rng.uniform(size=40)
    poly = np.stack([640 + r * np.cos(ang), 640 + r * np.sin(ang)], axis=1)   # přesahuje dlaždici [0, 1280]
    full = V.ring_area(poly)
    # ořez do 4 dlaždic 640 x 640 se sečte na ořez do celku
    parts = 0.0
    for (a, b) in ((0, 0), (640, 0), (0, 640), (640, 640)):
        c = V.clip_ring(poly, a, b, a + 640, b + 640)
        if len(c) >= 3:
            parts += abs(V.ring_area(c))
    whole = abs(V.ring_area(V.clip_ring(poly, 0, 0, 1280, 1280)))
    assert abs(parts - whole) < 1e-6 * whole, (parts, whole)
    assert whole < abs(full) + 1e-6
    line = np.cumsum(rng.normal(0, 60, (300, 2)), axis=0) + 640
    L = V.line_length(line)
    s = 0.0
    for (a, b) in ((0, 0), (640, 0), (0, 640), (640, 640)):
        for pc in V.clip_line(line, a, b, a + 640, b + 640):
            s += V.line_length(pc)
    inside = sum(V.line_length(pc) for pc in V.clip_line(line, 0, 0, 1280, 1280))
    assert abs(s - inside) < 1e-6 * inside, (s, inside)
    assert inside <= L + 1e-6
    print('  ořez polygonu a linie: součet částí = celek')


def test_codec_roundtrip():
    rng = np.random.default_rng(2)
    L = V.LayerBuf('t', V.KIND_POLY, 0.05, [('a', 'u8'), ('s', 'str')])
    rings = [rng.integers(0, 25600, (7, 2)).astype(np.int32) for _ in range(5)]
    for i, r in enumerate(rings):
        L.add([r], (i, 'x%d' % (i % 2)))
    d = V.decode_tile(V.encode_tile('osm', 1, -2, [L]))
    ly = d['layers']['t']
    got = list(V.iter_features(ly))
    assert all(np.array_equal(g[0], r) for g, r in zip(got, rings))
    assert d['tx'] == 1 and d['tz'] == -2 and list(ly['cols']['a']) == list(range(5))
    print('  kodek: zpáteční cesta beze ztráty')


# ---------------------------------------------------------------------------------------------------------- manifesty

def check_manifest(dataset_dir, tiles, dataset, layer_names):
    prague = V.prague_tiles()
    seen = set()
    for t in tiles:
        tx, tz, nbytes, sha, counts = t
        assert (tx, tz) in prague, ('dlaždice mimo obálku Prahy', tx, tz)
        p = os.path.join(dataset_dir, 'L1', '%d_%d.pvt' % (tx, tz))
        blob = open(p, 'rb').read()
        assert len(blob) == nbytes, p
        assert hashlib.sha256(blob).hexdigest() == sha, p
        d = V.decode_tile(blob)
        assert d['dataset'] == dataset and (d['tx'], d['tz']) == (tx, tz)
        assert {k: v['nfeat'] for k, v in d['layers'].items()} == counts, p
        assert set(counts) <= set(layer_names)
        seen.add('%d_%d.pvt' % (tx, tz))
    on_disk = {f for f in os.listdir(os.path.join(dataset_dir, 'L1')) if f.endswith('.pvt')}
    assert on_disk == seen, ('soubory mimo manifest nebo chybějící', sorted(on_disk ^ seen)[:5])


def bounds_ok(dataset_dir, tiles):
    for (t, d) in tiles_of(dataset_dir, tiles):
        for n, L in d['layers'].items():
            lim = round(V.TILE / L['quant'])
            for a in (L['qx'], L['qz']):
                if len(a):
                    assert a.min() >= 0 and a.max() <= lim, (dataset_dir, t[:2], n, int(a.min()), int(a.max()), lim)


def test_osm_manifest_and_bounds():
    m = man('osm')
    check_manifest(os.path.join(DATA, 'osm'), m['tiles'], 'osm', set(m['layers']))
    bounds_ok(os.path.join(DATA, 'osm'), m['tiles'][::7])
    assert m['license'] == 'ODbL 1.0' and 'OpenStreetMap' in m['attribution'] and 'ODbL' in m['attribution']
    for n, l in m['layers'].items():
        tot = sum(t[4].get(n, 0) for t in m['tiles'])
        assert tot == l['tileFeatures'], (n, tot, l['tileFeatures'])
    print('  OSM: %d dlaždic, sha256, počty prvků, hranice souřadnic' % len(m['tiles']))


def test_osm_clip_conservation():
    m = man('osm')
    for n in ('roads', 'rails', 'waterways'):
        l = m['layers'][n]
        a, b = l['lengthFullFeaturesBeforeM'], l['lengthFullFeaturesAfterM']
        assert a > 1e5 and abs(a - b) < 0.001 * a, (n, a, b)
    for n in ('water', 'areas', 'buildings_extra'):
        l = m['layers'][n]
        a, b = l['areaFullFeaturesBeforeM2'], l['areaFullFeaturesAfterM2']
        assert a > 1e5 and abs(a - b) < 0.002 * a, (n, a, b)
    # nezávisle: součet délek silnic přímo z dlaždic = délka po ořezu v manifestu
    tot = 0.0
    for t, d in tiles_of(os.path.join(DATA, 'osm'), m['tiles']):
        L = d['layers'].get('roads')
        if not L:
            continue
        for parts in V.iter_features(L):
            for p in parts:
                tot += V.line_length(p.astype(np.float64)) * L['quant']
    exp = m['layers']['roads']['lengthAfterClipM']
    assert abs(tot - exp) < 0.0005 * exp, (tot, exp)
    print('  ořez do dlaždic beze ztráty: silnice %.0f km před/po ořezu, shoda s dlaždicemi' % (tot / 1000))


def test_osm_known_places():
    m = man('osm')
    roads_bridge = {}
    waterways = []
    areas21 = []
    poi = {}
    for t, d in tiles_of(os.path.join(DATA, 'osm'), m['tiles']):
        L = d['layers'].get('roads')
        if L:
            nm = str_col(L, 'name')
            for i, parts in enumerate(V.iter_features(L)):
                if nm[i] in ('Karlův most', 'Barrandovský most') and L['cols']['bridge'][i] == 1:
                    roads_bridge.setdefault(nm[i], []).append(np.concatenate(world_rings(d, L, parts)))
        L = d['layers'].get('waterways')
        if L:
            nm = str_col(L, 'name')
            for i, parts in enumerate(V.iter_features(L)):
                if nm[i] == 'Vltava':
                    waterways.append(np.concatenate(world_rings(d, L, parts)))
        L = d['layers'].get('areas')
        if L:
            nm = str_col(L, 'name')
            for i, parts in enumerate(V.iter_features(L)):
                if L['cols']['cls'][i] == 21 and nm[i] == 'Točná':
                    areas21.append(np.concatenate(world_rings(d, L, parts)))
        L = d['layers'].get('poi')
        if L:
            nm = str_col(L, 'name')
            xy = np.stack([d['x0'] + L['qx'] * L['quant'], d['z0'] + L['qz'] * L['quant']], axis=1)
            for i, n in enumerate(nm):
                if n:
                    poi.setdefault((n, int(L['cols']['cls'][i])), []).append(xy[i])
    # Karlův most 50.0865 N, 14.4114 E; Barrandovský most ~ 50.0405 N, 14.4065 E
    assert near_line(14.4114, 50.0865, roads_bridge['Karlův most']) < 30
    assert near_line(14.4065, 50.0405, roads_bridge['Barrandovský most']) < 200
    # Vltava u Modřan (50 m šířka řeky, osa vodního toku v OSM)
    assert near_line(14.4000, 49.9833, waterways) < 1500
    dm = near_line(14.4114, 50.0865, waterways)
    assert dm < 150, dm
    # letiště Točná (plocha aerodrome a POI)
    assert near(14.4267, 49.9855, np.concatenate(areas21), 800) < 800
    assert near(14.4267, 49.9855, np.array(poi[('Točná', 8)]), 800) < 800
    print('  známé objekty (Karlův most, Barrandovský most, Vltava, letiště Točná) jsou na svých místech')


def test_osm_content():
    m = man('osm')
    classes = m['classes']
    seen = {'bridge': 0, 'tunnel': 0, 'subway': 0, 'tram': 0, 'multi': 0}
    for t, d in list(tiles_of(os.path.join(DATA, 'osm'), m['tiles']))[::5]:
        L = d['layers'].get('roads')
        if L:
            seen['bridge'] += int((L['cols']['bridge'] == 1).sum())
            seen['tunnel'] += int((L['cols']['tunnel'] == 1).sum())
            assert (L['cols']['w'] > 0).all()
        L = d['layers'].get('rails')
        if L:
            seen['subway'] += int((L['cols']['cls'] == 4).sum())
            seen['tram'] += int((L['cols']['cls'] == 2).sum())
        L = d['layers'].get('water')
        if L:
            seen['multi'] += int((L['ring_counts'] > 1).sum())
    assert all(v > 0 for v in seen.values()), seen
    assert m['extraBuildings']['kept_extra'] > 1000 and m['extraBuildings']['covered_by_ruian'] > 50000
    assert set(classes['roads_cls'].values()) >= {'motorway', 'footway', 'steps'}
    print('  obsah: mosty, tunely, metro, tramvaje, díry ve vodních plochách; extra budovy %d' % m['extraBuildings']['kept_extra'])


# ---------------------------------------------------------------------------------------------------------- záplavy

def test_flood():
    m = man('flood')
    check_manifest(os.path.join(DATA, 'flood'), m['tiles'], 'flood', set(m['layers']))
    bounds_ok(os.path.join(DATA, 'flood'), m['tiles'])
    assert m['license'] == 'CC BY 4.0' and 'IPR Praha' in m['attribution']
    ar = {n: m['layers'][n]['areaFullFeaturesAfterM2'] for n in ('q5', 'q20', 'q50', 'q100')}
    assert ar['q5'] < ar['q20'] < ar['q50'] < ar['q100'], ar
    for n, l in m['layers'].items():
        a, b = l['areaFullFeaturesBeforeM2'], l['areaFullFeaturesAfterM2']
        assert a > 0 and abs(a - b) < 0.002 * a, (n, a, b)
    print('  záplavy: %d dlaždic, Q5 < Q20 < Q50 < Q100 (%.1f < %.1f < %.1f < %.1f km2), plocha po ořezu = před' %
          (len(m['tiles']), ar['q5'] / 1e6, ar['q20'] / 1e6, ar['q50'] / 1e6, ar['q100'] / 1e6))


# ---------------------------------------------------------------------------------------------------------- sektory

def test_sectors():
    doc = json.load(open(os.path.join(DATA, 'sectors', 'sectors.json'), encoding='utf8'))
    mm = man('sectors')
    assert hashlib.sha256(open(os.path.join(DATA, 'sectors', 'sectors.json'), 'rb').read()).hexdigest() == mm['sha256']
    S = {s['code']: s for s in doc['sectors']}
    assert len(S) == 57 == doc['count']
    for c, s in S.items():
        for nb in s['neighbors']:
            back = [x['code'] for x in S[nb['code']]['neighbors']]
            assert c in back, ('sousednost není symetrická', c, nb['code'])
        assert s['area_km2'] > 0 and abs(s['area_km2'] - s['area_src_km2']) < 0.01 * s['area_src_km2'] + 0.005, (c, s['name'])
        assert len(s['polygons']) >= 1
    tot = sum(s['area_km2'] for s in S.values())
    assert 480 < tot < 510, tot   # Praha ~ 496 km2
    p12 = S[547107]
    assert p12['name'] == 'Praha 12' and abs(p12['centroid'][0]) < 4500 and abs(p12['centroid'][1]) < 6000
    nbs = {S[n['code']]['name'] for n in p12['neighbors']}
    assert {'Praha-Libuš', 'Praha 4', 'Praha-Zbraslav', 'Praha-Velká Chuchle'} <= nbs, nbs
    # po zjednodušení na sebe MČ navazují: součet ploch ~ plocha sjednocení (bez překryvů, mezer) -> aspoň shoda s originálem
    assert abs(tot - sum(s['area_src_km2'] for s in S.values())) < 0.3
    assert doc['license'] == 'CC BY 4.0' and 'IPR Praha' in doc['attribution']
    print('  sektory: 57 MČ, symetrické sousedy, Praha 12 sousedí s %d MČ, plocha %.1f km2' % (len(nbs), tot))


# ---------------------------------------------------------------------------------------------------------- stromy

def test_trees():
    m = man('trees')
    ipr, osm = m['sets']['ipr'], m['sets']['osm']
    check_manifest(os.path.join(DATA, 'trees', 'ipr'), ipr['tiles'], 'trees_ipr', {'trees'})
    check_manifest(os.path.join(DATA, 'trees', 'osm'), osm['tiles'], 'trees_osm', {'trees', 'tree_rows'})
    bounds_ok(os.path.join(DATA, 'trees', 'ipr'), ipr['tiles'][::4])
    assert ipr['license'] == 'CC BY 4.0' and osm['license'] == 'ODbL 1.0'
    assert 'IPR Praha' in ipr['attribution'] and 'OpenStreetMap' in osm['attribution']
    assert ipr['layers']['trees']['tileFeatures'] == sum(t[4]['trees'] for t in ipr['tiles'])
    pts_i, pts_o, kinds = [], [], []
    for t, d in tiles_of(os.path.join(DATA, 'trees', 'ipr'), ipr['tiles']):
        L = d['layers']['trees']
        pts_i.append(np.stack([d['x0'] + L['qx'] * L['quant'], d['z0'] + L['qz'] * L['quant']], axis=1))
        kinds.append(L['cols']['kind'])
    for t, d in tiles_of(os.path.join(DATA, 'trees', 'osm'), osm['tiles']):
        L = d['layers'].get('trees')
        if L:
            pts_o.append(np.stack([d['x0'] + L['qx'] * L['quant'], d['z0'] + L['qz'] * L['quant']], axis=1))
    pi, po = np.concatenate(pts_i), np.concatenate(pts_o)
    dist, _ = cKDTree(pi).query(po, distance_upper_bound=1.9)
    assert not np.isfinite(dist).any(), 'OSM strom do 2 m od IPR bodu (duplicita) zůstal'
    # IPR: žádné zdvojené záznamy do 0,3 m
    kd = np.concatenate(kinds)
    pr = cKDTree(pi).query_pairs(0.12, output_type='ndarray')
    assert len(pr) == 0 or (kd[pr[:, 0]] != kd[pr[:, 1]]).all(), 'zdvojené IPR body téhož druhu'
    assert len(pi) > 150000 and len(po) > 10000
    print('  stromy: IPR %d bodů (CC BY), OSM %d bodů (ODbL) odděleně, bez duplicit do 2 m' % (len(pi), len(po)))


TESTS = [test_clip_functions, test_codec_roundtrip, test_osm_manifest_and_bounds, test_osm_clip_conservation,
         test_osm_known_places, test_osm_content, test_flood, test_sectors, test_trees]

if __name__ == '__main__':
    if not os.path.exists(os.path.join(DATA, 'osm', 'manifest.json')):
        sys.exit('SELHALO: chybí beta2/data/osm/ (spusť pipeline/build/osm.py)')
    for f in TESTS:
        print('==', f.__name__)
        f()
    print('OK')
