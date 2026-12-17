"""Strategická mapa: jednorázová extrakce z OSM (BBBike „Prag“) do .cache/beta2/strategy_src/osm_strategy.json.gz.

  docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/build/strategy_osm.py

Obsah: body obchodu a služeb, čerpací stanice, nemocnice, vodárny a vodní stavby, osa Vltavy (waterway=river, name=Vltava),
všechny mosty (highway/railway s bridge=*) a objekty dominant podle ref ze strategy_data.py (jméno se kontroluje).
Výstup je seřazený podle id (deterministický). Data © přispěvatelé OpenStreetMap, ODbL 1.0.
"""
import gzip
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
from pipeline.build import strategy_data as D  # noqa: E402
import numpy as np  # noqa: E402

PBF = os.path.join(crs.ROOT, '.cache', 'beta2', 'osm', 'Prag.osm.pbf')
CACHE = os.path.join(crs.ROOT, '.cache', 'beta2', 'strategy_src')
OUT = os.path.join(CACHE, 'osm_strategy.json.gz')

SERVICE = {'restaurant', 'cafe', 'fast_food', 'bar', 'pub', 'biergarten', 'bank', 'pharmacy', 'marketplace', 'cinema',
           'theatre', 'nightclub', 'post_office', 'ice_cream', 'food_court', 'bureau_de_change', 'atm_bank'}
WATER_MM = {'water_works', 'water_tower', 'reservoir_covered', 'water_well', 'pumping_station', 'water_tap'}
BRIDGE_HW = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'service', 'living_street',
             'pedestrian', 'footway', 'path', 'cycleway', 'steps', 'track', 'busway', 'motorway_link', 'trunk_link',
             'primary_link', 'secondary_link', 'tertiary_link'}
BRIDGE_RW = {'rail', 'tram', 'light_rail', 'subway', 'narrow_gauge', 'funicular'}


def _rd(a):
    return [[round(float(x), 1), round(float(z), 1)] for x, z in a]


def _poly_cz(p):
    x, z = p[:, 0], p[:, 1]
    x1, z1 = np.roll(x, -1), np.roll(z, -1)
    cr = x * z1 - x1 * z
    a = cr.sum() / 2
    if abs(a) < 1e-6:
        return float(x.mean()), float(z.mean()), 0.0
    return float(((x + x1) * cr).sum() / (6 * a)), float(((z + z1) * cr).sum() / (6 * a)), float(abs(a))


def extract():
    import osmium
    wanted = {}
    for lm in D.LANDMARKS:
        for z in lm['zones']:
            wanted[z[2]] = z[3]
            if len(z) > 5:
                wanted[z[5]['cross']] = ''
    fp = osmium.FileProcessor(PBF).with_locations().with_areas()
    Node, Way, Area = osmium.osm.Node, osmium.osm.Way, osmium.osm.Area
    res = dict(fuel=[], shop=[], service=[], hospital=[], clinic=[], water=[], bridges=[], vltava=[], landmarks={})

    def pt(lon, lat):
        x, z = crs.lonlat_to_world(lon, lat)
        return round(float(x), 1), round(float(z), 1)

    def classify(t, x, z, oid, area=0.0):
        am = t.get('amenity')
        nm = t.get('name', '')
        if am == 'fuel':
            res['fuel'].append([x, z, oid])
        if 'shop' in t and t.get('shop') not in ('vacant', 'no'):
            res['shop'].append([x, z, oid])
        elif am in SERVICE:
            res['service'].append([x, z, oid])
        if am == 'hospital' or t.get('healthcare') == 'hospital':
            res['hospital'].append([x, z, oid, round(area), nm])
        elif am in ('clinic', 'doctors', 'dentist') or t.get('healthcare') in ('clinic', 'doctor', 'centre'):
            res['clinic'].append([x, z, oid])
        low = nm.lower()
        mm = t.get('man_made')
        if mm in WATER_MM or (mm == 'storage_tank' and t.get('content') == 'water') or \
                ('vodárn' in low or 'vodojem' in low or 'úpravn' in low) and (mm or t.get('building')):
            res['water'].append([x, z, oid, mm or t.get('building') or '', nm])

    for o in fp:
        c = type(o)
        if c is Node:
            t = o.tags
            if not t:
                continue
            x, z = pt(o.location.lon, o.location.lat)
            classify(t, x, z, 'n%d' % o.id)
            ref = 'n:%d' % o.id
            if ref in wanted:
                res['landmarks'][ref] = dict(name=t.get('name', ''), x=x, z=z, tags={k: t[k] for k in ('tourism', 'historic', 'wikidata') if k in t})
        elif c is Area:
            t = o.tags
            if not t:
                continue
            ref = ('w:%d' if o.from_way() else 'r:%d') % o.orig_id()
            need = ref in wanted
            if not need and not (t.get('amenity') or t.get('shop') or t.get('man_made') or t.get('healthcare')):
                continue
            try:
                rings = [np.array([[n.lon, n.lat] for n in r]) for r in o.outer_rings()]
            except Exception:
                continue
            if not rings:
                continue
            best = None
            for r in rings:
                xx, zz = crs.lonlat_to_world(r[:, 0], r[:, 1])
                p = np.stack([xx, zz], axis=1)
                cx, cz, ar = _poly_cz(p)
                if best is None or ar > best[3]:
                    best = (cx, cz, p, ar)
            cx, cz, p, ar = best
            tot = 0.0
            for r in rings:
                xx, zz = crs.lonlat_to_world(r[:, 0], r[:, 1])
                tot += _poly_cz(np.stack([xx, zz], axis=1))[2]
            oid = ('w%d' if o.from_way() else 'r%d') % o.orig_id()
            classify(t, round(cx, 1), round(cz, 1), oid, tot)
            if need:
                q = p[V.dp_mask(np.vstack([p, p[:1]]), 2.0)[:-1]] if len(p) > 4 else p
                res['landmarks'][ref] = dict(name=t.get('name', ''), x=round(cx, 1), z=round(cz, 1), area_m2=round(tot),
                                             poly=_rd(q), tags={k: t[k] for k in ('tourism', 'historic', 'wikidata', 'building', 'man_made') if k in t})
        elif c is Way:
            t = o.tags
            if not t:
                continue
            ref = 'w:%d' % o.id
            if ref in wanted and ref not in res['landmarks'] and (t.get('bridge') or t.get('name') or t.get('aeroway') == 'runway'):
                # čára (most) – jen střed a osa
                pts = np.array([[n.lon, n.lat] for n in o.nodes])
                xx, zz = crs.lonlat_to_world(pts[:, 0], pts[:, 1])
                p = np.stack([xx, zz], axis=1)
                mid = p[len(p) // 2]
                res['landmarks'][ref] = dict(name=t.get('name', ''), x=round(float(mid[0]), 1), z=round(float(mid[1]), 1), line=_rd(p),
                                             tags={k: t[k] for k in ('tourism', 'historic', 'wikidata', 'bridge', 'aeroway') if k in t})
            hw, rw, br = t.get('highway'), t.get('railway'), t.get('bridge')
            if br and br != 'no' and (hw in BRIDGE_HW or rw in BRIDGE_RW):
                pts = np.array([[n.lon, n.lat] for n in o.nodes])
                xx, zz = crs.lonlat_to_world(pts[:, 0], pts[:, 1])
                res['bridges'].append(dict(id=o.id, name=t.get('name', ''), hw=hw or '', rw=rw or '', layer=t.get('layer', ''),
                                           pts=_rd(np.stack([xx, zz], axis=1))))
            if t.get('waterway') in ('river', 'canal') and t.get('name') == 'Vltava':
                pts = np.array([[n.lon, n.lat] for n in o.nodes])
                xx, zz = crs.lonlat_to_world(pts[:, 0], pts[:, 1])
                res['vltava'].append(dict(id=o.id, pts=_rd(np.stack([xx, zz], axis=1))))
    # kontrola jmen dominant
    for ref, nm in sorted(wanted.items()):
        got = res['landmarks'].get(ref)
        if got is None:
            raise SystemExit('chybí OSM objekt %s (%s)' % (ref, nm))
        if got['name'] != nm:
            raise SystemExit('jméno %s: čekáno „%s“, v OSM „%s“' % (ref, nm, got['name']))
    for k in ('fuel', 'shop', 'service', 'hospital', 'clinic', 'water'):
        res[k].sort(key=lambda r: (r[2], r[0], r[1]))
    res['bridges'].sort(key=lambda b: b['id'])
    res['vltava'].sort(key=lambda b: b['id'])
    res['landmarks'] = {k: res['landmarks'][k] for k in sorted(res['landmarks'])}
    res['source'] = dict(pbf='Prag.osm.pbf', sha256=json.load(open(os.path.join(os.path.dirname(PBF), 'source.json'), encoding='utf8'))['file']['sha256'])
    os.makedirs(CACHE, exist_ok=True)
    raw = json.dumps(res, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf8')
    with open(OUT, 'wb') as f:
        f.write(gzip.compress(raw, 9, mtime=0))
    print('hotovo: %s (%d B); obchod %d, služby %d, paliva %d, nemocnice %d, vodní %d, mosty %d, Vltava %d cest' % (
        OUT, os.path.getsize(OUT), len(res['shop']), len(res['service']), len(res['fuel']), len(res['hospital']),
        len(res['water']), len(res['bridges']), len(res['vltava'])))


def load():
    with gzip.open(OUT, 'rb') as f:
        return json.loads(f.read().decode('utf8'))


def sha():
    return hashlib.sha256(open(OUT, 'rb').read()).hexdigest()


if __name__ == '__main__':
    extract()
