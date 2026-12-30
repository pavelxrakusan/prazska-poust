"""Podklady pro jezdecké sochy (nové dominanty mimo manifest): svaty_vaclav (pomník sv. Václava, J. V. Myslbek).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/blender/dominanty/fp_kun.py svaty_vaclav

Vzor footprints.py (new_landmark): obrys pomníku a části podstavce z OSM (.cache/beta2/ipr3d/osm_lm.json.gz), sochy
(OSM body historic=memorial) a budovy RÚIAN pod obrysem (LM.ruian_near) v lokálních souřadnicích, origin ve středu
obrysu na DMR. Zapíše tools/blender/dominanty/data/<id>.json s replaces_ruian a syntetickým manifest_entry
(export_lm.py ho použije, když id není v data/landmarks/manifest.json). Zdroj: © přispěvatelé OpenStreetMap (ODbL 1.0).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from pipeline.common import crs  # noqa: E402
from pipeline.build import landmarks_osm as LO  # noqa: E402
from pipeline.build import landmarks as LM  # noqa: E402
import numpy as np  # noqa: E402
from footprints import _pip, _ring_world, manifest  # noqa: E402

NEW = {
    'svaty_vaclav': dict(name='Pomník svatého Václava', group='centrum', base=172997075,
                         parts=(462522672, 462522674), statues=(4785809411, 4579071984, 4579071985, 4579071986, 4579071987),
                         near=40.0, budget=15000),
}


def build(lid, man, D):
    from pipeline.build import landmarks_geom as LG
    d = NEW[lid]
    terr = LG.Terrain()
    base = next(r for r in D['areas'] if r['id'] == d['base'])
    B = _ring_world(base['polys'][0][0])
    c = B[:-1].mean(0) if np.allclose(B[0], B[-1]) else B.mean(0)
    cx, cz = round(float(c[0]), 1), round(float(c[1]), 1)
    cy = round(float(terr.sample([cx], [cz])[0]), 2)
    org = [cx, cy, cz]

    def loc(ring):
        return [[round(float(u - cx), 2), round(float(v - cz), 2)] for u, v in _ring_world(ring)]
    parts = [{'id': 'w/%d' % base['id'], 'tags': base['tags'], 'polys': [[loc(r) for r in p] for p in base['polys']]}]
    for rec in D['areas']:
        if rec['id'] in d['parts']:
            parts.append({'id': 'w/%d' % rec['id'], 'tags': rec['tags'], 'polys': [[loc(r) for r in p] for p in rec['polys']]})
    statues = []
    for rec in D['named']:
        if rec['kind'] == 'node' and rec['id'] in d['statues']:
            x, z = crs.lonlat_to_world(np.array([rec['lon']]), np.array([rec['lat']]))
            x, z = float(np.asarray(x)[0]), float(np.asarray(z)[0])
            statues.append({'id': 'n/%d' % rec['id'], 'name': rec['tags'].get('name'), 'tags': rec['tags'],
                            'pos': [round(x - cx, 2), round(z - cz, 2)],
                            'dmr': round(float(terr.sample([x], [z])[0]) - cy, 2)})
    # terén v okolí (sklon náměstí: pomník stojí na svahu pod muzeem)
    g = np.linspace(-15, 15, 7)
    terrain = [[float(u), float(v), round(float(terr.sample([cx + u], [cz + v])[0]) - cy, 2)] for u in g for v in g]
    used = {}
    for e in man['landmarks']:
        for k in e['replaces_ruian']:
            used[k] = e['id']
    BL = np.asarray(parts[0]['polys'][0][0], float)
    sel, shared = [], []
    for kod, rings, foot, eave, ridge in LM.ruian_near(cx, cz):
        o = np.asarray(rings[0], float) - [cx, cz]
        if np.hypot(*o.mean(0)) > d['near']:
            continue
        hit = _pip(o.mean(0), BL.tolist()) or any(_pip(p, o.tolist()) for p in BL)
        if not hit:
            continue
        rec = {'kod': int(kod), 'rings': [[[round(float(p[0] - cx), 2), round(float(p[1] - cz), 2)] for p in np.asarray(r, float)]
                                          for r in rings], 'foot': round(float(foot - cy), 2), 'eave': float(eave),
               'ridge': float(ridge)}
        (shared if kod in used else sel).append(dict(rec, landmark=used.get(kod)))
    allp = np.array([p for q in parts for p in q['polys'][0][0]])
    lo, hi = allp.min(0), allp.max(0)
    top = 14.0
    lon, lat = crs.world_to_lonlat(cx, cz) if hasattr(crs, 'world_to_lonlat') else (None, None)
    entry = {'id': lid, 'name': d['name'], 'group': d['group'], 'file': lid + '.glb', 'src': 'C',
             'source': 'vlastní model', 'license': 'ODbL-1.0', 'license_url': 'https://opendatacommons.org/licenses/odbl/1-0/',
             'attribution': '© přispěvatelé OpenStreetMap', 'ref_lonlat': [round(float(lon), 5), round(float(lat), 5)] if lon is not None else None,
             'origin': org, 'tileL1': [int(v) for v in crs.tile_index(1, cx, cz)],
             'bbox_local': [[round(float(lo[0]), 2), 0.0, round(float(lo[1]), 2)], [round(float(hi[0]), 2), top, round(float(hi[1]), 2)]],
             'foot_dmr': cy, 'base_model': cy, 'top': round(cy + top, 2), 'height': top, 'height_expected': None,
             'dist_ref': 0.0, 'tris': {'source': 0, 'lod0': 0, 'lod1': 0}, 'budget': d['budget'],
             'replaces_ruian': [r['kod'] for r in sel], 'replaces_cover': {}, 'source_ids': [p['id'] for p in parts] + [s['id'] for s in statues],
             'bytes': 0, 'sha256': ''}
    out = {'id': lid, 'origin': org, 'bbox_local': entry['bbox_local'], 'height': top, 'foot_dmr': cy, 'base_model': cy,
           'source': '© přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN', 'replaces_ruian': entry['replaces_ruian'],
           'shared_ruian': [{'kod': r['kod'], 'landmark': r['landmark']} for r in shared], 'osm_parts': parts,
           'statues': statues, 'terrain': terrain, 'ruian': sel + shared, 'manifest_entry': entry}
    p = os.path.join(HERE, 'data', lid + '.json')
    with open(p, 'w', encoding='utf8') as f:
        json.dump(out, f, ensure_ascii=False)
    print('%s: origin %s, %d částí OSM, %d soch, %d budov RÚIAN (+%d jiných) -> %s' % (
        lid, org, len(parts), len(statues), len(sel), len(shared), os.path.relpath(p, ROOT)))
    for q in parts:
        print('  ', q['id'], q['tags'].get('height'), q['polys'][0][0])
    for s in statues:
        print('  ', s['name'], s['pos'], s['dmr'])
    for r in sel + shared:
        print('   RÚIAN', r['kod'], r['foot'], r['eave'], r['ridge'], r['landmark'], r['rings'][0][:6])
    print('   terén', [t for t in terrain if t[0] in (-15.0, 0.0, 15.0) and t[1] in (-15.0, 0.0, 15.0)])


def main(ids):
    man = manifest()
    D = LO.load()
    for lid in ids:
        build(lid, man, D)


if __name__ == '__main__':
    main(sys.argv[1:] or ['svaty_vaclav'])
