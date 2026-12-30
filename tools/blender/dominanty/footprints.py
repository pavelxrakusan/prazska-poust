"""Podklady pro vlastní modely dominant: půdorysy a výšky částí z OSM (building:part) a budov RÚIAN, které model
nahrazuje, v lokálních souřadnicích dominanty (x východ, z jih, výšky m nad origin[1] jako v GLB).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/blender/dominanty/footprints.py tyn [id …]

Nová dominanta mimo manifest (NEW, např. staromestske_namesti): výběr budov RÚIAN s průčelím do plochy náměstí z OSM,
origin ve středu plochy na DMR, seznam replaces_ruian a syntetický záznam manifest_entry (pro export_novy.py).

Běží v pp-dev (pyproj, data/buildings). Čte .cache/beta2/ipr3d/osm_lm.json.gz (pipeline/build/landmarks_osm.py --extract),
manifest dominant ze zálohy .cache/landmarks_orig/manifest.json (nebo data/landmarks/manifest.json) a zapíše
tools/blender/dominanty/data/<id>.json. Zdroj: © přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN z data/buildings.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
from pipeline.common import crs  # noqa: E402
from pipeline.build import landmarks_osm as LO  # noqa: E402
from pipeline.build import landmarks as LM  # noqa: E402
import numpy as np  # noqa: E402


def manifest():
    for p in (os.path.join(ROOT, '.cache', 'landmarks_orig', 'manifest.json'),
              os.path.join(ROOT, 'data', 'landmarks', 'manifest.json')):
        if os.path.exists(p):
            return json.load(open(p, encoding='utf8'))
    raise SystemExit('chybí manifest dominant')


# Nové dominanty, které ještě nejsou v manifestu: definice výběru budov (origin = střed náměstí na DMR).
# square = OSM plocha náměstí (named, area id), front_d / front_min = budova RÚIAN patří k náměstí, když má aspoň
# front_min m obvodu do front_d m od hranice plochy (průčelí do náměstí); budovy jiných dominant se vynechají.
NEW = {
    'staromestske_namesti': dict(name='Staroměstské náměstí', square=2362716, ref_lonlat=None, front_d=4.0, front_min=4.0,
                                 near=150.0, group='centrum',
                                 # pomníky a prvky v ploše náměstí (OSM named + building:part sloupu)
                                 extra_named=(176442801, 340086966, 475495865),
                                 extra_parts=tuple('w/%d' % i for i in range(815041616, 815041626)),
        # U Kamenného zvonu: přední věžový dům kreslí tento model, tyn.py zadní dům ořízne za ním (ZVON_X)
        claim=(21646759,)),
}


def _segdist(p, a, b):
    ab = b - a
    t = float(np.clip(np.dot(p - a, ab) / max(1e-9, float(np.dot(ab, ab))), 0, 1))
    return float(np.linalg.norm(p - (a + t * ab)))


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


def _ring_world(ring):
    a = np.array(ring)
    x, z = crs.lonlat_to_world(a[:, 0], a[:, 1])
    return np.stack([np.asarray(x, float), np.asarray(z, float)], 1)


def new_landmark(lid, man, D):
    """Podklady pro novou dominantu (bez záznamu v manifestu): výběr budov RÚIAN s průčelím do náměstí,
    origin na DMR ve středu plochy, OSM budovy a části v těchto budovách, pomníky a syntetický záznam manifestu
    (manifest_entry, jen pro export_novy.py; do data/ se nic nepíše)."""
    from pipeline.build import landmarks_geom as LG
    d = NEW[lid]
    terr = LG.Terrain()
    sq = next(r for r in D['named'] if r['kind'] == 'area' and r['id'] == d['square'])
    SQ = _ring_world(sq['polys'][0][0])
    c = SQ[:-1].mean(0) if np.allclose(SQ[0], SQ[-1]) else SQ.mean(0)
    cx, cz = round(float(c[0]), 1), round(float(c[1]), 1)
    cy = round(float(terr.sample([cx], [cz])[0]), 2)
    org = [cx, cy, cz]
    used = {}
    for e in man['landmarks']:
        for k in e['replaces_ruian']:
            if k not in d.get('claim', ()):      # převzato od jiné dominanty (claim)
                used[k] = e['id']
    sel, shared, context = [], [], []
    for kod, rings, foot, eave, ridge in LM.ruian_near(cx, cz):
        o = np.asarray(rings[0], float)
        if np.hypot(*(o.mean(0) - c)) > d['near'] + 60:
            continue
        # okolní budovy (sousedé bloku): jen obrys a výšky, pro společné zdi bez oken
        ctx_rec = {'kod': int(kod), 'ring': [[round(float(p[0] - cx), 2), round(float(p[1] - cz), 2)] for p in o],
                   'foot': round(float(foot - cy), 2), 'eave': float(eave), 'ridge': float(ridge)}
        if np.hypot(*(o.mean(0) - c)) > d['near']:
            context.append(ctx_rec)
            continue
        front = 0.0
        for i in range(len(o)):
            a, b = o[i], o[(i + 1) % len(o)]
            m = (a + b) / 2
            if min(_segdist(m, SQ[j], SQ[j + 1]) for j in range(len(SQ) - 1)) < d['front_d']:
                front += float(np.linalg.norm(b - a))
        if front < d['front_min']:
            context.append(ctx_rec)
            continue
        rr = [[[round(float(p[0] - cx), 2), round(float(p[1] - cz), 2)] for p in np.asarray(r, float)] for r in rings]
        rec = {'kod': int(kod), 'rings': rr, 'foot': round(float(foot - cy), 2), 'eave': float(eave), 'ridge': float(ridge),
               'front': round(front, 1)}
        if kod in used:
            rec['landmark'] = used[kod]
            shared.append(rec)
        else:
            sel.append(rec)
    # OSM budovy (s názvem a podlažími) uvnitř vybraných budov RÚIAN + části sloupu
    parts = []
    for rec in D['areas']:
        key = ('r/%d' if rec['rel'] else 'w/%d') % rec['id']
        P = _ring_world(rec['polys'][0][0])
        pc = P.mean(0) - [cx, cz]
        hit = [r['kod'] for r in sel + shared if _pip(pc, r['rings'][0])]
        if not hit and key not in d['extra_parts']:
            continue
        polys = [[[[round(float(u - cx), 2), round(float(v - cz), 2)] for u, v in _ring_world(ring)] for ring in poly]
                 for poly in rec['polys']]
        parts.append({'id': key, 'tags': rec['tags'], 'polys': polys, 'ruian': hit[0] if hit else None})
    named = []
    for rec in D['named']:
        if rec['kind'] == 'area' and rec['id'] in d['extra_named']:
            named.append({'id': 'w/%d' % rec['id'], 'tags': rec['tags'],
                          'polys': [[[[round(float(u - cx), 2), round(float(v - cz), 2)] for u, v in _ring_world(ring)]
                                     for ring in poly] for poly in rec['polys']]})
    sqr = [[round(float(u - cx), 2), round(float(v - cz), 2)] for u, v in SQ]
    # DMR pod plochou náměstí (mřížka 4 m, výška nad origin[1]) pro dlažbu kopírující terén
    st = 4.0
    lo2, hi2 = SQ.min(0) - st, SQ.max(0) + st
    gx = np.arange(np.floor((lo2[0] - cx) / st) * st, (hi2[0] - cx) + st, st)
    gz = np.arange(np.floor((lo2[1] - cz) / st) * st, (hi2[1] - cz) + st, st)
    GX, GZ = np.meshgrid(gx, gz)
    gh = terr.sample((GX + cx).ravel(), (GZ + cz).ravel()).reshape(GX.shape) - cy
    dmr = {'x0': float(gx[0]), 'z0': float(gz[0]), 'step': st, 'nx': len(gx), 'nz': len(gz),
           'h': [[round(float(v), 2) for v in row] for row in gh]}
    allp = np.array([p for r in sel for p in r['rings'][0]] + sqr)
    top = max([r['ridge'] for r in sel] + [1.0])
    lo, hi = allp.min(0), allp.max(0)
    lon, lat = crs.world_to_lonlat(cx, cz) if hasattr(crs, 'world_to_lonlat') else (None, None)
    entry = {'id': lid, 'name': d['name'], 'group': d['group'], 'file': lid + '.glb', 'src': 'C',
             'source': 'vlastní model', 'license': 'ODbL-1.0', 'license_url': 'https://opendatacommons.org/licenses/odbl/1-0/',
             'attribution': '© přispěvatelé OpenStreetMap', 'ref_lonlat': [round(float(lon), 5), round(float(lat), 5)] if lon is not None else None,
             'origin': org, 'tileL1': [int(v) for v in crs.tile_index(1, cx, cz)],
             'bbox_local': [[round(float(lo[0]), 2), 0.0, round(float(lo[1]), 2)], [round(float(hi[0]), 2), top, round(float(hi[1]), 2)]],
             'foot_dmr': cy, 'base_model': cy, 'top': round(cy + top, 2), 'height': top, 'height_expected': None,
             'dist_ref': 0.0, 'tris': {'source': 0, 'lod0': 0, 'lod1': 0}, 'budget': 45000,
             'replaces_ruian': [r['kod'] for r in sel], 'replaces_cover': {}, 'source_ids': [p['id'] for p in parts],
             'bytes': 0, 'sha256': ''}
    out = {'id': lid, 'origin': org, 'bbox_local': entry['bbox_local'], 'height': top, 'foot_dmr': cy, 'base_model': cy,
           'source': '© přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN', 'square': sqr,
           'replaces_ruian': entry['replaces_ruian'], 'shared_ruian': [{'kod': r['kod'], 'landmark': r['landmark']} for r in shared],
           'square_dmr': dmr, 'context': context, 'osm_parts': parts, 'named': named, 'ruian': sel + shared, 'manifest_entry': entry}
    p = os.path.join(HERE, 'data', lid + '.json')
    with open(p, 'w', encoding='utf8') as f:
        json.dump(out, f, ensure_ascii=False)
    print('%s (nová): origin %s, %d budov RÚIAN (+%d jiných dominant: %s), %d částí OSM -> %s' % (
        lid, org, len(sel), len(shared), ', '.join('%d %s' % (r['kod'], r['landmark']) for r in shared), len(parts),
        os.path.relpath(p, ROOT)))
    for r in sel:
        nm = [q['tags'].get('name') for q in parts if q['ruian'] == r['kod'] and q['tags'].get('name')]
        print('  %d průčelí %5.1f m, okap %4.1f, hřeben %4.1f, pata %+.2f %s' % (r['kod'], r['front'], r['eave'], r['ridge'],
                                                                             r['foot'], ', '.join(nm)))


def main(ids):
    man = manifest()
    D = LO.load()
    for lid in ids:
        if lid in NEW and not any(x['id'] == lid for x in man['landmarks']):
            new_landmark(lid, man, D)
            continue
        e = next(x for x in man['landmarks'] if x['id'] == lid)
        org = np.array(e['origin'])
        want = set(e['source_ids'])
        parts = []
        for rec in D['areas']:
            key = ('r/%d' if rec['rel'] else 'w/%d') % rec['id']
            if key not in want:
                continue
            polys = []
            for poly in rec['polys']:
                rings = []
                for ring in poly:
                    a = np.array(ring)
                    x, z = crs.lonlat_to_world(a[:, 0], a[:, 1])
                    rings.append([[round(float(u - org[0]), 2), round(float(v - org[2]), 2)] for u, v in zip(x, z)])
                polys.append(rings)
            parts.append({'id': key, 'tags': rec['tags'], 'polys': polys})
        rui = []
        rep = set(e['replaces_ruian'])
        for kod, rings, foot, eave, ridge in LM.ruian_near(org[0], org[2]):
            if kod not in rep:
                continue
            rr = []
            for ring in rings:
                a = np.asarray(ring, dtype=float)
                rr.append([[round(float(p[0] - org[0]), 2), round(float(p[1] - org[2]), 2)] for p in a])
            rui.append({'kod': kod, 'rings': rr, 'foot': round(float(foot - org[1]), 2), 'eave': float(eave),
                        'ridge': float(ridge)})
        out = {'id': lid, 'origin': e['origin'], 'bbox_local': e['bbox_local'], 'height': e['height'],
               'foot_dmr': e['foot_dmr'], 'base_model': e['base_model'],
               'source': '© přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN', 'osm_parts': parts, 'ruian': rui}
        p = os.path.join(HERE, 'data', lid + '.json')
        with open(p, 'w', encoding='utf8') as f:
            json.dump(out, f, ensure_ascii=False)
        print('%s: %d částí OSM, %d budov RÚIAN -> %s' % (lid, len(parts), len(rui), os.path.relpath(p, ROOT)))


if __name__ == '__main__':
    main(sys.argv[1:] or ['tyn'])
