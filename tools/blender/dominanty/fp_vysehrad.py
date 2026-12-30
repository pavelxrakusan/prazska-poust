"""Podklady pro vlastní modely Vyšehradu (skála, hradby, hřbitov) a Podolské vodárny (kolo 2 dominant).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/blender/dominanty/fp_vysehrad.py [--dump]

Běží v pp-dev (osmium, pyproj, data/terrain, data/buildings). Čte .cache/beta2/osm/Prag.osm.pbf (OSM, ODbL 1.0),
budovy RÚIAN z data/buildings (LM.ruian_near) a DMR 5G z data/terrain/L3 (2 m, ČÚZK, CC BY 4.0).

--dump: jen výpis všech prvků OSM v obálkách do .cache/dom_vys/osm_dump.json (průzkum).
Jinak zapíše:
  tools/blender/dominanty/data/vysehrad_okoli.json (osm_vys, ruian_vys v lokálních souřadnicích baziliky; vysehrad.json
                                                    z footprints.py se nemění)
  tools/blender/dominanty/data/vysehrad_dmr.npz    (DMR 2 m v lokálních souřadnicích vysehrad, výška nad origin[1])
  tools/blender/dominanty/data/vodarna_podoli.json (nová dominanta: origin, osm_parts, ruian, replaces_ruian,
                                                    manifest_entry pro export_lm.py)
  tools/blender/dominanty/data/vodarna_podoli_dmr.npz
Souřadnice: x východ, z jih (svět S-JTSK posunutý, viz data/terrain/README.md), lokálně k origin.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
sys.path.insert(1, os.path.join(ROOT, '.cache', 'pylib'))
from pipeline.common import crs  # noqa: E402
from pipeline.build import landmarks as LM  # noqa: E402
from pipeline.build import landmarks_geom as LG  # noqa: E402
import numpy as np  # noqa: E402

PBF = os.path.join(ROOT, '.cache', 'beta2', 'osm', 'Prag.osm.pbf')
DUMP = os.path.join(ROOT, '.cache', 'dom_vys', 'osm_dump.json')

# obálky (lon0, lat0, lon1, lat1)
BOX = {
    'vysehrad': (14.4085, 50.0575, 14.4290, 50.0690),
    'vodarna_podoli': (14.4110, 50.0490, 14.4230, 50.0590),
}
TAGS = ('building', 'building:part', 'barrier', 'historic', 'natural', 'landuse', 'leisure', 'man_made', 'amenity',
        'waterway', 'water', 'tunnel', 'railway', 'name', 'height', 'min_height', 'building:levels', 'roof:shape',
        'roof:height', 'tourism', 'memorial', 'artwork_type', 'wall', 'fortification_type', 'defensive_works',
        'ruins', 'surface', 'highway', 'layer', 'bridge', 'location', 'religion', 'building:material', 'description',
        'wikidata', 'start_date', 'artist_name', 'subject', 'wetland')


def _in(lon, lat, b):
    return b[0] <= lon <= b[2] and b[1] <= lat <= b[3]


def dump():
    import osmium
    fp = osmium.FileProcessor(PBF).with_locations().with_areas()
    fac = osmium.geom.GeoJSONFactory()
    Node, Way, Area = osmium.osm.Node, osmium.osm.Way, osmium.osm.Area
    out = {k: [] for k in BOX}
    for o in fp:
        c = type(o)
        t = o.tags
        if not t:
            continue
        tg = {k: t.get(k) for k in TAGS if k in t}
        if not tg:
            continue
        if c is Node:
            for k, b in BOX.items():
                if _in(o.location.lon, o.location.lat, b):
                    out[k].append({'kind': 'node', 'id': o.id, 'pt': [o.location.lon, o.location.lat], 'tags': tg})
        elif c is Way:
            try:
                cc = json.loads(fac.create_linestring(o))['coordinates']
            except Exception:  # noqa: BLE001
                continue
            for k, b in BOX.items():
                if any(_in(p[0], p[1], b) for p in cc):
                    out[k].append({'kind': 'way', 'id': o.id, 'closed': o.is_closed(), 'coords': cc, 'tags': tg})
        elif c is Area:
            try:
                g = json.loads(fac.create_multipolygon(o))
            except Exception:  # noqa: BLE001
                continue
            p0 = g['coordinates'][0][0][0]
            for k, b in BOX.items():
                if _in(p0[0], p0[1], b):
                    out[k].append({'kind': 'area', 'id': o.orig_id(), 'rel': 0 if o.from_way() else 1,
                                   'polys': g['coordinates'], 'tags': tg})
    os.makedirs(os.path.dirname(DUMP), exist_ok=True)
    json.dump(out, open(DUMP, 'w', encoding='utf8'), ensure_ascii=False)
    for k, v in out.items():
        print(k, len(v), 'prvků')


def _w(lonlat):
    a = np.asarray(lonlat, float)
    x, z = crs.lonlat_to_world(a[:, 0], a[:, 1])
    return np.stack([np.asarray(x, float), np.asarray(z, float)], 1)


def _loc(P, org):
    return [[round(float(p[0] - org[0]), 2), round(float(p[1] - org[2]), 2)] for p in P]


def local_feats(items, org, box_m):
    """Prvky OSM v lokálních souřadnicích (jen ty, které zasahují do obdélníku box_m = (x0, z0, x1, z1))."""
    feats = []
    for r in items:
        if r['kind'] == 'node':
            P = _w([r['pt']])
            geo = {'pt': _loc(P, org)[0]}
            Q = P
        elif r['kind'] == 'way':
            P = _w(r['coords'])
            geo = {'line': _loc(P, org), 'closed': r['closed']}
            Q = P
        else:
            polys = [[_loc(_w(ring), org) for ring in poly] for poly in r['polys']]
            geo = {'polys': polys}
            Q = _w(r['polys'][0][0])
        L = Q - [org[0], org[2]]
        if not ((L[:, 0] >= box_m[0]) & (L[:, 0] <= box_m[2]) & (L[:, 1] >= box_m[1]) & (L[:, 1] <= box_m[3])).any():
            continue
        f = {'id': ('n/%d' if r['kind'] == 'node' else ('r/%d' if r.get('rel') else 'w/%d')) % r['id'],
             'kind': r['kind'], 'tags': r['tags']}
        f.update(geo)
        feats.append(f)
    return feats


def ruian_local(org, box_m):
    out = []
    seen = set()
    for kod, rings, foot, eave, ridge in LM.ruian_near(org[0], org[2]):
        if kod in seen:
            continue
        o = np.asarray(rings[0], float) - [org[0], org[2]]
        c = o.mean(0)
        if not (box_m[0] <= c[0] <= box_m[2] and box_m[1] <= c[1] <= box_m[3]):
            continue
        seen.add(kod)
        out.append({'kod': int(kod), 'rings': [_loc(np.asarray(r, float), org) for r in rings],
                    'foot': round(float(foot - org[1]), 2), 'eave': float(eave), 'ridge': float(ridge)})
    return out


def dmr_grid(org, box_m, step=2.0):
    terr = LG.Terrain()
    xs = np.arange(box_m[0], box_m[2] + 0.01, step)
    zs = np.arange(box_m[1], box_m[3] + 0.01, step)
    X, Z = np.meshgrid(xs, zs)
    h = terr.sample((X + org[0]).ravel(), (Z + org[2]).ravel()).reshape(X.shape) - org[1]
    return xs, zs, h


def save_dmr(p, xs, zs, h):
    q = np.round((h + 100.0) / 0.05).astype(np.uint16)       # 5 cm, rozsah −100…+3176 m
    np.savez_compressed(p, x0=xs[0], z0=zs[0], step=xs[1] - xs[0], nx=len(xs), nz=len(zs), q=q, off=-100.0, quant=0.05,
                        source='DMR 5G © ČÚZK (CC BY 4.0), dlaždice L3 2 m')
    print('  DMR %d x %d -> %s (%.0f kB), výšky %.1f…%.1f m' % (len(xs), len(zs), os.path.relpath(p, ROOT),
                                                              os.path.getsize(p) / 1024, np.nanmin(h), np.nanmax(h)))


# ------------------------------------------------------------------------------------------------ Vyšehrad
VYS_BOX = (-560.0, -420.0, 520.0, 380.0)     # lokálně k bazilice (x0, z0, x1, z1)


def vysehrad(D):
    org = json.load(open(os.path.join(HERE, 'data', 'vysehrad.json'), encoding='utf8'))['origin']
    p = os.path.join(HERE, 'data', 'vysehrad_okoli.json')
    d = {'id': 'vysehrad', 'origin': org, 'box': VYS_BOX}
    d['osm_vys'] = local_feats(D['vysehrad'], org, VYS_BOX)
    d['ruian_vys'] = ruian_local(org, VYS_BOX)
    d['source_vys'] = '© přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN (ČÚZK), DMR 5G © ČÚZK (CC BY 4.0)'
    json.dump(d, open(p, 'w', encoding='utf8'), ensure_ascii=False)
    print('vysehrad: %d prvků OSM, %d budov RÚIAN -> %s' % (len(d['osm_vys']), len(d['ruian_vys']), os.path.relpath(p, ROOT)))
    xs, zs, h = dmr_grid(org, VYS_BOX)
    save_dmr(os.path.join(HERE, 'data', 'vysehrad_dmr.npz'), xs, zs, h)


# Skála, hradby a areál Vyšehradu jako samostatná dominanta (bazilika v souboru vysehrad má vlastní rozpočet a 0,9 MB):
# origin = posun od baziliky (střed areálu) ve výšce hladiny Vltavy pod skálou (nejnižší bod modelu: nábřežní zeď).
# nejvyšší bod modelu: (y lokálně, výška nad DMR jako v pipeline/tests/test_landmarks.py), měřeno po exportu
HRADBY_TOP = (60.26, 12.39)
HRADBY_OFF = (115.0, 130.0)
VODARNA_TOP = (48.6, 47.97)     # vodárna: vrchol komína (y lokálně, výška nad DMR), měřeno po exportu
HRADBY_REPLACES = (21538646, 21539057, 25984519, 46661921, 21538581, 48661317)   # Cihelná br., Nové děkanství,
#                                                    Staré purkrabství, rotunda sv. Martina, Táborská br., Špička


def hradby():
    d0 = json.load(open(os.path.join(HERE, 'data', 'vysehrad_okoli.json'), encoding='utf8'))
    ob = d0['origin']
    z = np.load(os.path.join(HERE, 'data', 'vysehrad_dmr.npz'))
    hmin = float(z['q'].min()) * float(z['quant']) + float(z['off'])
    org = [round(ob[0] + HRADBY_OFF[0], 1), round(ob[1] + max(hmin, -40.0), 2), round(ob[2] + HRADBY_OFF[1], 1)]
    dx, dy, dz = org[0] - ob[0], org[1] - ob[1], org[2] - ob[2]
    rui = []
    for r in d0['ruian_vys']:
        if r['kod'] in HRADBY_REPLACES:
            rr = dict(r)
            rr['rings'] = [[[round(p[0] - dx, 2), round(p[1] - dz, 2)] for p in ring] for ring in r['rings']]
            rr['foot'] = round(r['foot'] - dy, 2)
            rui.append(rr)
    lon, lat = crs.world_to_lonlat(org[0], org[2])
    entry = {'id': 'vysehrad_hradby', 'name': 'Vyšehrad: skála, hradby a brány', 'group': 'centrum',
             'file': 'vysehrad_hradby.glb', 'src': 'C', 'source': 'vlastní model', 'license': 'ODbL-1.0',
             'license_url': 'https://opendatacommons.org/licenses/odbl/1-0/',
             'attribution': '© přispěvatelé OpenStreetMap, DMR 5G © ČÚZK', 'ref_lonlat': [round(float(lon), 5), round(float(lat), 5)],
             'origin': org, 'tileL1': [int(v) for v in crs.tile_index(1, org[0], org[2])],
             # height/bbox: export_lm počítá výšku jako height + max y − bbox_top; výšku nad DMR doladí model (TOP_DMR)
             'bbox_local': [[-310.0, 0.0, -240.0], [310.0, HRADBY_TOP[0], 250.0]], 'foot_dmr': org[1], 'base_model': org[1],
             'top': round(org[1] + HRADBY_TOP[0], 2), 'height': HRADBY_TOP[1], 'height_expected': None, 'dist_ref': 0.0,
             'tris': {'source': 0, 'lod0': 0, 'lod1': 0}, 'budget': 60000, 'replaces_ruian': [r['kod'] for r in rui],
             'replaces_cover': {}, 'source_ids': ['w/8888301', 'w/8888302', 'w/33878732', 'w/387679433'], 'bytes': 0, 'sha256': ''}
    out = {'id': 'vysehrad_hradby', 'origin': org, 'offset_from_vysehrad': [dx, dy, dz], 'bbox_local': entry['bbox_local'],
           'height': 0.0, 'foot_dmr': org[1], 'base_model': org[1],
           'source': '© přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN, DMR 5G © ČÚZK (CC BY 4.0)',
           'osm_from': 'vysehrad_okoli.json (souřadnice k bazilice, posun offset_from_vysehrad)',
           'dmr': 'vysehrad_dmr.npz (k bazilice)', 'replaces_ruian': entry['replaces_ruian'], 'ruian': rui,
           'manifest_entry': entry}
    p = os.path.join(HERE, 'data', 'vysehrad_hradby.json')
    json.dump(out, open(p, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
    print('vysehrad_hradby: origin %s (posun od baziliky %s), nahrazuje %d budov RÚIAN -> %s' % (
        org, [dx, dy, dz], len(rui), os.path.relpath(p, ROOT)))


# ------------------------------------------------------------------------------------------------ Podolská vodárna
POD_BOX_LL = None
POD_NAME = ('vodárna', 'Vodárna', 'Muzeum pražského vodárenství')
POD_KEEP = 'vodarna_podoli_keep'


def vodarna(D):
    items = D['vodarna_podoli']
    terr = LG.Terrain()
    # areál vodárny: OSM plocha s názvem / man_made=water_works
    site = [r for r in items if r['kind'] == 'area' and (r['tags'].get('man_made') == 'water_works' or
                                                         any(n in (r['tags'].get('name') or '') for n in POD_NAME))]
    site.sort(key=lambda r: -len(r['polys'][0][0]))
    if not site:
        raise SystemExit('nenašel jsem areál vodárny v OSM')
    S = _w(site[0]['polys'][0][0])
    c = S[:-1].mean(0)
    # origin: střed hlavní budovy (největší budova v areálu)
    best = None
    for r in items:
        if r['kind'] != 'area' or 'building' not in r['tags']:
            continue
        P = _w(r['polys'][0][0])
        m = P.mean(0)
        if not LG.pip(m[None, :], S)[0]:
            continue
        a = abs(LG.ring_area(P))
        if best is None or a > best[0]:
            best = (a, r, P)
    m = best[2][:-1].mean(0)
    cx, cz = round(float(m[0]), 1), round(float(m[1]), 1)
    cy = round(float(np.nanpercentile(terr.sample(best[2][:, 0], best[2][:, 1]), 5)), 2)
    org = [cx, cy, cz]
    box = tuple(float(v) for v in (S[:, 0].min() - cx - 40, S[:, 1].min() - cz - 40, S[:, 0].max() - cx + 40,
                                   S[:, 1].max() - cz + 40))
    feats = local_feats(items, org, box)
    rui = ruian_local(org, box)
    site_loc = _loc(S, org)
    # nahrazované budovy RÚIAN: střed uvnitř areálu
    rep = [r['kod'] for r in rui if LG.pip(np.asarray(r['rings'][0], float).mean(0)[None, :], np.asarray(site_loc))[0]]
    parts = [f for f in feats if f['kind'] == 'area' and ('building' in f['tags'] or 'building:part' in f['tags'])]
    lon, lat = crs.world_to_lonlat(cx, cz)
    sel = [r for r in rui if r['kod'] in rep]
    allp = np.array([p for r in sel for p in r['rings'][0]] or site_loc)
    top = max([r['ridge'] for r in sel] + [10.0])
    lo, hi = allp.min(0), allp.max(0)
    entry = {'id': 'vodarna_podoli', 'name': 'Podolská vodárna', 'group': 'centrum', 'file': 'vodarna_podoli.glb',
             'src': 'C', 'source': 'vlastní model', 'license': 'ODbL-1.0',
             'license_url': 'https://opendatacommons.org/licenses/odbl/1-0/', 'attribution': '© přispěvatelé OpenStreetMap',
             'ref_lonlat': [round(float(lon), 5), round(float(lat), 5)], 'origin': org,
             'tileL1': [int(v) for v in crs.tile_index(1, cx, cz)],
             'bbox_local': [[round(float(lo[0]), 2), 0.0, round(float(lo[1]), 2)],
                            [round(float(hi[0]), 2), VODARNA_TOP[0], round(float(hi[1]), 2)]],
             'foot_dmr': cy, 'base_model': cy, 'top': round(cy + VODARNA_TOP[0], 2), 'height': VODARNA_TOP[1],
             'height_expected': None,
             'dist_ref': 0.0, 'tris': {'source': 0, 'lod0': 0, 'lod1': 0}, 'budget': 20000,
             'replaces_ruian': rep, 'replaces_cover': {}, 'source_ids': ['r/325681', 'w/456794630', 'w/456794629'], 'bytes': 0,
             'sha256': ''}
    out = {'id': 'vodarna_podoli', 'origin': org, 'bbox_local': entry['bbox_local'], 'height': top, 'foot_dmr': cy,
           'base_model': cy, 'source': '© přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN, DMR 5G © ČÚZK (CC BY 4.0)',
           'site': site_loc, 'site_id': site[0]['id'], 'replaces_ruian': rep, 'osm_parts': parts, 'osm': feats,
           'ruian': rui, 'manifest_entry': entry}
    p = os.path.join(HERE, 'data', 'vodarna_podoli.json')
    json.dump(out, open(p, 'w', encoding='utf8'), ensure_ascii=False)
    print('vodarna_podoli: origin %s, areál %s, %d prvků OSM, %d budov RÚIAN (%d nahrazuje) -> %s' % (
        org, site[0]['tags'].get('name'), len(feats), len(rui), len(rep), os.path.relpath(p, ROOT)))
    for r in sel:
        print('  %d okap %4.1f hřeben %4.1f pata %+.2f' % (r['kod'], r['eave'], r['ridge'], r['foot']))
    xs, zs, h = dmr_grid(org, box)
    save_dmr(os.path.join(HERE, 'data', 'vodarna_podoli_dmr.npz'), xs, zs, h)


def draw_map(lid, scale=2, crop=None, tag=''):
    """Průzkum: stínovaný DMR + sklon + prvky OSM do .cache/dom_vys/map_<id>.png (1 px = 1 m / scale)."""
    from PIL import Image, ImageDraw
    if lid == 'vysehrad':
        d = json.load(open(os.path.join(HERE, 'data', 'vysehrad_okoli.json'), encoding='utf8'))
        feats, rui = d['osm_vys'], d['ruian_vys']
    else:
        d = json.load(open(os.path.join(HERE, 'data', lid + '.json'), encoding='utf8'))
        feats, rui = d['osm'], d['ruian']
    z = np.load(os.path.join(HERE, 'data', lid + '_dmr.npz'))
    h = z['q'].astype(float) * float(z['quant']) + float(z['off'])
    st = float(z['step'])
    gz, gx = np.gradient(h, st)
    slope = np.degrees(np.arctan(np.hypot(gx, gz)))
    shade = np.clip(0.6 + (-gx * 0.5 - gz * 0.5) / 2.0, 0, 1)
    rgb = np.stack([shade * 200, shade * 200, shade * 200], -1)
    rgb[slope > 35] = rgb[slope > 35] * [1.0, 0.55, 0.55]
    rgb[slope > 55] = [150, 30, 30]
    rgb[slope < 6] = rgb[slope < 6] * [0.8, 1.0, 0.8]
    im = Image.fromarray(rgb.astype(np.uint8)).resize((h.shape[1] * scale, h.shape[0] * scale))
    dr = ImageDraw.Draw(im)
    x0, z0 = float(z['x0']), float(z['z0'])
    k = scale / st

    def P(p):
        return ((p[0] - x0) * k, (p[1] - z0) * k)
    for r in rui:
        dr.polygon([P(p) for p in r['rings'][0]], outline=(40, 40, 200))
        c = np.mean(r['rings'][0], 0)
    for f in feats:
        t = f['tags']
        col = None
        if t.get('barrier') in ('city_wall',) or t.get('historic') in ('citywalls',):
            col = (255, 140, 0)
        elif t.get('barrier') in ('wall', 'retaining_wall'):
            col = (200, 120, 60)
        elif t.get('natural') in ('cliff', 'bare_rock'):
            col = (160, 0, 160)
        elif 'building' in t and 'name' in t:
            col = (0, 0, 255)
        elif t.get('landuse') == 'cemetery':
            col = (0, 120, 0)
        elif f['kind'] == 'node' and ('artwork_type' in t or t.get('historic') in ('ruins', 'monument')):
            col = (255, 0, 255)
        if col is None:
            continue
        if 'pt' in f:
            q = P(f['pt'])
            dr.ellipse([q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3], fill=col)
            dr.text((q[0] + 4, q[1]), (t.get('name') or '')[:18], fill=col)
        elif 'line' in f:
            dr.line([P(p) for p in f['line']], fill=col, width=2)
            if tag:
                dr.text(P(f['line'][len(f['line']) // 2]), f['id'][2:], fill=col)
        else:
            dr.polygon([P(p) for p in f['polys'][0][0]], outline=col)
            if 'name' in t:
                dr.text(P(np.mean(f['polys'][0][0], 0)), t['name'][:20], fill=col)
    # mřížka po 50 m
    for gxv in range(int(x0 // 50) * 50, int(x0 + h.shape[1] * st), 50):
        dr.line([P((gxv, z0)), P((gxv, z0 + 8))], fill=(0, 0, 0))
        dr.text(P((gxv + 1, z0 + 2)), str(gxv), fill=(0, 0, 0))
    for gzv in range(int(z0 // 50) * 50, int(z0 + h.shape[0] * st), 50):
        dr.line([P((x0, gzv)), P((x0 + 8, gzv))], fill=(0, 0, 0))
        dr.text(P((x0 + 2, gzv + 1)), str(gzv), fill=(0, 0, 0))
    out = os.path.join(ROOT, '.cache', 'dom_vys', 'map_%s%s.png' % (lid, tag))
    if crop:
        a, b = P(crop[:2]), P(crop[2:])
        im = im.crop((int(a[0]), int(a[1]), int(b[0]), int(b[1])))
    im.save(out)
    print('mapa', out)


def main():
    if '--crop' in sys.argv:
        i = sys.argv.index('--crop')
        v = [float(a) for a in sys.argv[i + 1:i + 6]]
        draw_map('vysehrad', int(v[4]), tuple(v[:4]), tag='_crop')
        return
    if '--map' in sys.argv:
        for lid in ('vysehrad', 'vodarna_podoli'):
            draw_map(lid, 2 if lid == 'vysehrad' else 4, (-220, -250, 440, 400) if lid == 'vysehrad' else None)
        return
    if '--dump' in sys.argv or not os.path.exists(DUMP):
        dump()
        if '--dump' in sys.argv:
            return
    D = json.load(open(DUMP, encoding='utf8'))
    vysehrad(D)
    hradby()
    vodarna(D)


if __name__ == '__main__':
    main()
