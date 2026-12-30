"""Podklady pro nové dominanty skupiny stadiony (fotbalové stadiony a Metronom na Letné): půdorysy z OSM a budovy
RÚIAN v lokálních souřadnicích dominanty (x východ, z jih, m), origin uprostřed hlavní plochy na DMR 5G.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/blender/dominanty/fp_stadiony.py [id …]

Běží v pp-dev (osmium, pyproj, data/buildings, data/terrain). Na rozdíl od footprints.py čte OSM přímo
z .cache/beta2/osm/Prag.osm.pbf (osm_lm.json.gz obsahuje jen okolí dominant z manifestu, stadiony v něm nejsou).
Zapíše tools/blender/dominanty/data/<id>.json: origin, osm (plochy a čáry do R m: stadion, hřiště, dráha, budovy,
schody…; tagy a lokální prstence), ruian (budovy do R m, u každé `inside` = střed v hlavní ploše), replaces_ruian
(kódy RÚIAN, které model nahradí), terrain (výšky DMR v mřížce po 4 m, m nad origin) a syntetický záznam
manifest_entry (export_lm.py ho použije, dokud dominanta není v data/landmarks/manifest.json).
Zdroj: © přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN (ČÚZK), DMR 5G (ČÚZK, CC BY 4.0).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
from pipeline.common import crs  # noqa: E402
from pipeline.build import landmarks as LM  # noqa: E402
from pipeline.build import landmarks_geom as LG  # noqa: E402
import numpy as np  # noqa: E402

PBF = os.path.join(ROOT, '.cache', 'beta2', 'osm', 'Prag.osm.pbf')
CACHE = os.path.join(ROOT, '.cache', 'dom_stad')

# lon, lat přibližně; main = (klíč, hodnota, regulární výraz jména) nebo ('id', 'w/…', None) hlavní plochy (origin = její těžiště);
# R = poloměr výběru OSM a RÚIAN; grow = o kolik m se hlavní plocha rozšíří pro výběr budov RÚIAN;
# ruian = výčet kódů RÚIAN, které model nahradí (místo výběru podle hlavní plochy, např. tribuna mimo hřiště)
DEFS = {
    'stadion_letna': dict(name='epet ARENA (Letná)', ll=(14.4160, 50.0998), R=260, main=('leisure', 'stadium', r'.*'),
                          grow=3.0, group='letna'),
    'stadion_eden': dict(name='Fortuna Arena (Eden)', ll=(14.4716, 50.0679), R=260, main=('leisure', 'stadium', r'.*'),
                         grow=3.0, group='vrsovice'),
    'stadion_strahov': dict(name='Velký strahovský stadion', ll=(14.3870, 50.0805), R=420, main=('leisure', 'stadium', r'.*'),
                            grow=3.0, group='strahov'),
    'stadion_dolicek': dict(name='Ďolíček', ll=(14.4556, 50.0663), R=200, main=('leisure', 'stadium', r'.*'),
                            grow=3.0, group='vrsovice'),
    'stadion_juliska': dict(name='Stadion Juliska', ll=(14.3880, 50.1120), R=260, main=('id', 'w/457871923', None),
                            grow=3.0, group='dejvice', ruian=(91614953,)),
    'stadion_viktoria': dict(name='Stadion FK Viktoria Žižkov', ll=(14.4420, 50.0838), R=200, main=('leisure', 'stadium', r'.*'),
                             grow=3.0, group='zizkov', ruian=(40363911, 148848516)),   # garáže na jihu zůstávají
    'metronom_letna': dict(name='Metronom na Letné', ll=(14.4168, 50.0954), R=200, main=('id', 'r/12273886', None),
                           grow=3.0, group='letna'),
}
KEEP = ('building', 'building:part', 'height', 'min_height', 'building:levels', 'roof:shape', 'roof:height', 'name',
        'leisure', 'sport', 'surface', 'man_made', 'amenity', 'landuse', 'natural', 'highway', 'area:highway', 'tourism',
        'historic', 'barrier', 'layer', 'location', 'building:colour', 'roof:colour', 'colour', 'material', 'artwork_type',
        'memorial', 'step_count', 'incline', 'capacity', 'operator')


def manifest():
    for p in (os.path.join(ROOT, 'data', 'landmarks', 'manifest.json'),
              os.path.join(ROOT, '.cache', 'landmarks_orig', 'manifest.json')):
        if os.path.exists(p):
            return json.load(open(p, encoding='utf8'))
    raise SystemExit('chybí manifest dominant')


def _pip(pt, ring):
    xq, zq = pt
    ins = False
    n = len(ring)
    for i in range(n):
        x1, z1 = ring[i]
        x2, z2 = ring[(i + 1) % n]
        if (z1 > zq) != (z2 > zq) and xq < (x2 - x1) * (zq - z1) / ((z2 - z1) or 1e-12) + x1:
            ins = not ins
    return ins


def _segdist(p, a, b):
    ab = b - a
    t = float(np.clip(np.dot(p - a, ab) / max(1e-9, float(np.dot(ab, ab))), 0, 1))
    return float(np.linalg.norm(p - (a + t * ab)))


def _dist_ring(p, ring):
    r = np.asarray(ring, float)
    if _pip(p, r):
        return 0.0
    return min(_segdist(np.asarray(p, float), r[i], r[(i + 1) % len(r)]) for i in range(len(r)))


def _world(coords):
    a = np.asarray(coords, float)
    x, z = crs.lonlat_to_world(a[:, 0], a[:, 1])
    return np.stack([np.asarray(x, float), np.asarray(z, float)], 1)


def scan():
    """Jeden průchod PBF: plochy, čáry a pojmenované body do R m od každé dominanty -> .cache/dom_stad/osm.json."""
    import osmium
    boxes = {}
    for lid, d in DEFS.items():
        lo, la = d['ll']
        r = d['R'] + 150
        boxes[lid] = (lo - r / 71500.0, la - r / 111200.0, lo + r / 71500.0, la + r / 111200.0)

    def hit(lon, lat):
        return [k for k, b in boxes.items() if b[0] <= lon <= b[2] and b[1] <= lat <= b[3]]
    fp = osmium.FileProcessor(PBF).with_locations().with_areas()
    fac = osmium.geom.GeoJSONFactory()
    out = {k: {'areas': [], 'lines': [], 'nodes': []} for k in DEFS}
    for o in fp:
        c = type(o)
        t = o.tags
        if not t:
            continue
        tags = {k: t.get(k) for k in KEEP if k in t}
        if not tags:
            continue
        if c is osmium.osm.Node:
            if 'name' not in t and 'tourism' not in t and 'man_made' not in t:
                continue
            for k in hit(o.location.lon, o.location.lat):
                out[k]['nodes'].append({'id': 'n/%d' % o.id, 'lonlat': [o.location.lon, o.location.lat], 'tags': tags})
        elif c is osmium.osm.Way:
            if o.is_closed() and 'highway' not in t and 'barrier' not in t:
                continue
            try:
                g = json.loads(fac.create_linestring(o))
            except Exception:  # noqa: BLE001
                continue
            cc = g['coordinates']
            ks = set()
            for p in cc:
                ks.update(hit(p[0], p[1]))
            for k in ks:
                out[k]['lines'].append({'id': 'w/%d' % o.id, 'coords': cc, 'tags': tags})
        elif c is osmium.osm.Area:
            try:
                g = json.loads(fac.create_multipolygon(o))
            except Exception:  # noqa: BLE001
                continue
            p0 = g['coordinates'][0][0][0]
            key = ('w/%d' if o.from_way() else 'r/%d') % o.orig_id()
            for k in hit(p0[0], p0[1]):
                out[k]['areas'].append({'id': key, 'polys': g['coordinates'], 'tags': tags})
    os.makedirs(CACHE, exist_ok=True)
    json.dump(out, open(os.path.join(CACHE, 'osm.json'), 'w', encoding='utf8'), ensure_ascii=False)
    for k, v in out.items():
        print('OSM %s: %d ploch, %d čar, %d bodů' % (k, len(v['areas']), len(v['lines']), len(v['nodes'])))
    return out


def build(lid, raw, man, terr):
    d = DEFS[lid]
    R = d['R']
    c0 = _world([d['ll']])[0]
    key, val, rx = d['main']
    cands = []
    for a in raw['areas']:
        if (a['id'] == val) if key == 'id' else (a['tags'].get(key) == val and re.search(rx, a['tags'].get('name', '') or '')):
            P = _world(a['polys'][0][0])
            cands.append((float(np.hypot(*(P.mean(0) - c0))), a, P))
    main = None
    cands.sort(key=lambda t: t[0])
    if not cands:
        raise SystemExit('%s: hlavní plocha %s=%s nenalezena' % (lid, key, val))
    dist, main, MP = cands[0]
    if MP is not None:
        ring = MP[:-1] if np.allclose(MP[0], MP[-1]) else MP
        # těžiště plochy (shoelace)
        x, z = ring[:, 0], ring[:, 1]
        cr = x * np.roll(z, -1) - np.roll(x, -1) * z
        A = cr.sum() / 2
        c = np.array([((x + np.roll(x, -1)) * cr).sum() / (6 * A), ((z + np.roll(z, -1)) * cr).sum() / (6 * A)])
    else:
        c = _world([main['lonlat']])[0]
        ring = None
    cx, cz = round(float(c[0]), 1), round(float(c[1]), 1)
    cy = round(float(terr.sample([cx], [cz])[0]), 2)
    print('%s: hlavní %s %s (%s), %.0f m od odhadu, origin (%.1f, %.2f, %.1f)' % (
        lid, main['id'], main['tags'].get('name'), '%s=%s' % (key, val), dist, cx, cy, cz))

    def loc(P):
        return [[round(float(u - cx), 2), round(float(v - cz), 2)] for u, v in P]
    areas = []
    for a in raw['areas']:
        P0 = _world(a['polys'][0][0])
        if float(np.min(np.hypot(P0[:, 0] - cx, P0[:, 1] - cz))) > R:
            continue
        areas.append({'id': a['id'], 'tags': a['tags'], 'polys': [[loc(_world(r)) for r in poly] for poly in a['polys']]})
    lines = []
    for ln in raw['lines']:
        P = _world(ln['coords'])
        if float(np.min(np.hypot(P[:, 0] - cx, P[:, 1] - cz))) > R:
            continue
        lines.append({'id': ln['id'], 'tags': ln['tags'], 'pts': loc(P)})
    nodes = []
    for n in raw['nodes']:
        p = _world([n['lonlat']])[0]
        if np.hypot(p[0] - cx, p[1] - cz) <= R:
            nodes.append({'id': n['id'], 'tags': n['tags'], 'p': loc([p])[0]})
    used = {}
    for e in man['landmarks']:
        for k in e['replaces_ruian']:
            used[k] = e['id']
    mring = np.asarray(loc(ring), float) if ring is not None else None
    rui, rep, seen = [], [], set()
    for kod, rings, foot, eave, ridge in LM.ruian_near(cx, cz):
        if kod in seen:
            continue
        o = np.asarray(rings[0], float) - [cx, cz]
        oc = o.mean(0)
        if np.hypot(*oc) > R:
            continue
        seen.add(kod)
        if d.get('ruian') is not None:
            inside = int(kod) in d['ruian']
        else:
            inside = bool(mring is not None and _dist_ring(oc, mring) <= d['grow'])
        rec = {'kod': int(kod), 'rings': [[[round(float(p[0] - cx), 2), round(float(p[1] - cz), 2)] for p in np.asarray(r, float)]
                                          for r in rings],
               'foot': round(float(foot - cy), 2), 'eave': float(eave), 'ridge': float(ridge), 'inside': inside}
        if kod in used:
            rec['landmark'] = used[kod]
        elif inside:
            rep.append(int(kod))
        rui.append(rec)
    # terén: mřížka 4 m přes hlavní plochu + 60 m (m nad origin)
    if mring is not None:
        lo, hi = mring.min(0) - 60, mring.max(0) + 60
    else:
        lo, hi = np.array([-R, -R]) * 0.6, np.array([R, R]) * 0.6
    step = 4.0
    xs = np.arange(lo[0], hi[0] + step, step)
    zs = np.arange(lo[1], hi[1] + step, step)
    X, Z = np.meshgrid(xs, zs)
    Hh = terr.sample((X + cx).ravel(), (Z + cz).ravel()).reshape(X.shape) - cy
    tg = {'x0': round(float(xs[0]), 2), 'z0': round(float(zs[0]), 2), 'step': step, 'nx': len(xs), 'nz': len(zs),
          'h': [[round(float(v), 2) for v in row] for row in Hh]}
    if mring is not None:
        inner = [Hh[j, i] for j in range(len(zs)) for i in range(len(xs)) if _pip((xs[i], zs[j]), mring)]
        print('  terén v ploše: min %+.2f, max %+.2f m nad origin' % (min(inner), max(inner)))
    top = 30.0
    lo2 = (mring.min(0) if mring is not None else np.array([-20.0, -20.0]))
    hi2 = (mring.max(0) if mring is not None else np.array([20.0, 20.0]))
    lon, lat = crs.world_to_lonlat(cx, cz)
    entry = {'id': lid, 'name': d['name'], 'group': d['group'], 'file': lid + '.glb', 'src': 'C',
             'source': 'vlastní model', 'license': 'ODbL-1.0', 'license_url': 'https://opendatacommons.org/licenses/odbl/1-0/',
             'attribution': '© přispěvatelé OpenStreetMap', 'ref_lonlat': [round(float(lon), 5), round(float(lat), 5)],
             'origin': [cx, cy, cz], 'tileL1': [int(v) for v in crs.tile_index(1, cx, cz)],
             'bbox_local': [[round(float(lo2[0]), 2), 0.0, round(float(lo2[1]), 2)], [round(float(hi2[0]), 2), top, round(float(hi2[1]), 2)]],
             'foot_dmr': cy, 'base_model': cy, 'top': round(cy + top, 2), 'height': top, 'height_expected': None,
             'dist_ref': 0.0, 'tris': {'source': 0, 'lod0': 0, 'lod1': 0}, 'budget': 15000,
             'replaces_ruian': rep, 'replaces_cover': {}, 'source_ids': [main['id']], 'bytes': 0, 'sha256': ''}
    out = {'id': lid, 'origin': [cx, cy, cz], 'bbox_local': entry['bbox_local'], 'height': top, 'foot_dmr': cy,
           'base_model': cy, 'source': '© přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN (ČÚZK), DMR 5G (ČÚZK, CC BY 4.0)',
           'main': {'id': main['id'], 'tags': main['tags'], 'ring': mring.tolist() if mring is not None else None},
           'replaces_ruian': rep, 'osm': {'areas': areas, 'lines': lines, 'nodes': nodes}, 'ruian': rui, 'terrain': tg,
           'manifest_entry': entry}
    p = os.path.join(HERE, 'data', lid + '.json')
    with open(p, 'w', encoding='utf8') as f:
        json.dump(out, f, ensure_ascii=False)
    print('  %d ploch, %d čar, %d bodů OSM; RÚIAN %d do %d m, nahrazuje %d %s -> %s' % (
        len(areas), len(lines), len(nodes), len(rui), R, len(rep), rep, os.path.relpath(p, ROOT)))
    for r in rui:
        if r['inside']:
            print('    RÚIAN %d okap %.1f hřeben %.1f pata %+.2f %s' % (r['kod'], r['eave'], r['ridge'], r['foot'],
                                                                    r.get('landmark', '')))


def main(ids):
    ids = ids or list(DEFS)
    cp = os.path.join(CACHE, 'osm.json')
    raw = json.load(open(cp, encoding='utf8')) if os.path.exists(cp) and '--rescan' not in sys.argv else scan()
    man = manifest()
    terr = LG.Terrain()
    for lid in ids:
        build(lid, raw[lid], man, terr)


if __name__ == '__main__':
    main([a for a in sys.argv[1:] if not a.startswith('--')])
