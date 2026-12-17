"""OSM (BBBike Praha, ODbL) -> vektorové dlaždice beta2/data/osm/ (formát PVT1) + meziprodukt pro stromy.

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/osm.py

Vrstvy: roads, rails, water, waterways, areas, poi, buildings_extra. Stromy (natural=tree, tree_row) se nezapisují
sem (licence se drží odděleně od IPR), ale do .cache/beta2/osm_extract/ a dál je zpracuje pipeline/build/trees.py.
Potřebuje pyosmium (pip --target .cache/pylib osmium) a .cache/beta2/ruian_budovy/budovy_praha.geojsonl.gz.
"""
import datetime
import gzip
import json
import os
import pickle
import re
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
import numpy as np  # noqa: E402

CACHE = os.path.join(crs.ROOT, '.cache', 'beta2')
PBF = os.path.join(CACHE, 'osm', 'Prag.osm.pbf')
RUIAN = os.path.join(CACHE, 'ruian_budovy', 'budovy_praha.geojsonl.gz')
EXTRACT = os.path.join(CACHE, 'osm_extract')
OUT = os.path.join(crs.ROOT, 'beta2', 'data', 'osm')

ATTRIB = '© přispěvatelé OpenStreetMap, ODbL 1.0 (https://www.openstreetmap.org/copyright); převzato z extraktu BBBike „Prag“, upraveno'

# ------------------------------------------------------------------------------------------ číselníky

HIGHWAY = {'motorway': 1, 'trunk': 2, 'primary': 3, 'secondary': 4, 'tertiary': 5, 'residential': 6, 'unclassified': 7,
           'living_street': 8, 'service': 9, 'pedestrian': 10, 'track': 11, 'footway': 12, 'path': 13, 'steps': 14,
           'cycleway': 15, 'bridleway': 16, 'busway': 17, 'road': 7, 'corridor': 12}
AEROWAY_LINE = {'runway': 20, 'taxiway': 21}
ROAD_CLASSES = {1: 'motorway', 2: 'trunk', 3: 'primary', 4: 'secondary', 5: 'tertiary', 6: 'residential',
                7: 'unclassified', 8: 'living_street', 9: 'service', 10: 'pedestrian', 11: 'track', 12: 'footway',
                13: 'path', 14: 'steps', 15: 'cycleway', 16: 'bridleway', 17: 'busway', 20: 'runway', 21: 'taxiway'}
# výchozí šířka (m) podle třídy
ROAD_W = {1: 12.0, 2: 10.0, 3: 8.0, 4: 7.0, 5: 6.5, 6: 5.5, 7: 5.0, 8: 5.0, 9: 3.5, 10: 4.0, 11: 3.0, 12: 2.0, 13: 1.5,
          14: 2.0, 15: 2.5, 16: 2.0, 17: 3.5, 20: 45.0, 21: 15.0}
ROAD_SUB = {'none': 0, 'sidewalk': 1, 'crossing': 2, 'driveway': 3, 'parking_aisle': 4, 'alley': 5, 'drive-through': 6}
SURF = {'asphalt': 1, 'concrete': 2, 'concrete:plates': 2, 'concrete:lanes': 2, 'paving_stones': 3, 'sett': 3,
        'cobblestone': 3, 'unhewn_cobblestone': 3, 'paved': 7, 'compacted': 4, 'fine_gravel': 4, 'gravel': 4,
        'pebblestone': 4, 'unpaved': 5, 'dirt': 5, 'ground': 5, 'earth': 5, 'mud': 5, 'sand': 5, 'grass': 6,
        'grass_paver': 6, 'wood': 9, 'metal': 10, 'tartan': 8, 'rubber': 8, 'artificial_turf': 8}
SURF_NAMES = {1: 'asphalt', 2: 'beton', 3: 'dlažba/kočičí hlavy', 4: 'štěrk/zhutněný', 5: 'nezpevněný', 6: 'tráva',
              7: 'zpevněný (neurčeno)', 8: 'jiný', 9: 'dřevo', 10: 'kov'}

RAIL = {'rail': 1, 'tram': 2, 'light_rail': 3, 'subway': 4, 'narrow_gauge': 5, 'funicular': 6, 'monorail': 7}
RAIL_SVC = {'yard': 1, 'siding': 2, 'spur': 3, 'crossover': 4}

WATERWAY = {'river': 1, 'stream': 2, 'canal': 3, 'ditch': 4, 'drain': 5, 'weir': 6, 'dam': 7}
WATERWAY_W = {1: 20.0, 2: 2.0, 3: 8.0, 4: 1.0, 5: 1.0, 6: 6.0, 7: 6.0}
WATER_CLS = {1: 'řeka (plocha)', 2: 'jezero/rybník', 3: 'nádrž', 4: 'kanál', 5: 'retenční/vsakovací nádrž',
             6: 'jiná voda', 7: 'bazén', 8: 'dok/přístav'}

AREA_CLS = {1: 'forest', 2: 'park', 3: 'garden', 4: 'meadow', 5: 'farmland', 6: 'orchard', 7: 'vineyard', 8: 'allotments',
            9: 'cemetery', 10: 'industrial', 11: 'quarry/landfill/brownfield', 12: 'commercial/retail', 13: 'residential',
            14: 'sport/playground', 15: 'scrub', 16: 'wetland', 17: 'sand/bare_rock', 18: 'parking', 19: 'military',
            20: 'railway', 21: 'aerodrome', 22: 'apron/runway/taxiway', 23: 'school/hospital grounds',
            24: 'pedestrian/square', 25: 'religious'}
AREA_PRI = {13: 1, 12: 1, 10: 1, 19: 1, 20: 1, 21: 1, 11: 1, 25: 2, 23: 2, 5: 2, 4: 3, 6: 3, 7: 3, 8: 3, 1: 4, 15: 4,
            16: 4, 2: 5, 3: 5, 9: 5, 17: 5, 14: 6, 18: 6, 24: 6, 22: 6}
AREA_NAMED = {1, 2, 9, 14, 21, 23}

POI_CLS = {1: 'nádraží/zastávka (vlak)', 2: 'stanice metra', 3: 'nemocnice/poliklinika', 4: 'škola/univerzita',
           5: 'kostel/místo uctívání', 6: 'památka', 7: 'turistický cíl/muzeum/ZOO', 8: 'letiště/heliport', 9: 'most',
           10: 'název místa (čtvrť, obec)', 11: 'úřad/policie/hasiči/divadlo/stadion', 12: 'park', 13: 'vodní plocha',
           14: 'vrch', 15: 'věž/komín/dominanta', 16: 'obchodní centrum'}

LEAF = {'broadleaved': 1, 'needleleaved': 2, 'mixed': 3}


def _num(s):
    if s is None:
        return None
    m = re.match(r'\s*(-?\d+(?:[.,]\d+)?)', s)
    return float(m.group(1).replace(',', '.')) if m else None


def _int(s, lo=0, hi=255):
    v = _num(s)
    if v is None:
        return 0
    return max(lo, min(hi, int(round(v))))


def _tunnel(tags):
    t = tags.get('tunnel')
    if t is None or t == 'no':
        return 0
    return {'culvert': 2, 'building_passage': 3, 'covered': 1}.get(t, 1)


def _bridge(tags):
    b = tags.get('bridge')
    return 0 if b is None or b == 'no' else 1


def _layer(tags):
    return _int(tags.get('layer'), -5, 5)


def _name(tags):
    n = tags.get('name')
    return n[:80] if n else None


# ------------------------------------------------------------------------------------------ WKB

def _wkb_line(h):
    b = bytes.fromhex(h)
    n = struct.unpack_from('<I', b, 5)[0]
    return np.frombuffer(b, '<f8', 2 * n, 9).reshape(n, 2).copy()


def _wkb_mpoly(h):
    """MultiPolygon -> seznam polygonů [kruh (n,2) bez uzavíracího bodu, ...] (první vnější)."""
    b = bytes.fromhex(h)
    npoly = struct.unpack_from('<I', b, 5)[0]
    off = 9
    out = []
    for _ in range(npoly):
        off += 5
        nr = struct.unpack_from('<I', b, off)[0]
        off += 4
        rings = []
        for _r in range(nr):
            n = struct.unpack_from('<I', b, off)[0]
            off += 4
            a = np.frombuffer(b, '<f8', 2 * n, off).reshape(n, 2)
            off += 16 * n
            rings.append(a[:-1].copy())
        out.append(rings)
    return out


# ------------------------------------------------------------------------------------------ klasifikace

def classify_area(tags):
    """-> (vrstva, cls) nebo None. Vrstvy: 'buildings_extra', 'water', 'areas'."""
    g = tags.get
    b = g('building')
    if b is not None and b != 'no':
        return 'buildings_extra', 0
    n, w, lu, le, am, ae = g('natural'), g('water'), g('landuse'), g('leisure'), g('amenity'), g('aeroway')
    if g('location') in ('underground', 'underwater') or g('covered') == 'yes':
        w_ok = False
    else:
        w_ok = True
    if w_ok:
        if n == 'water' or w is not None:
            c = {'river': 1, 'lake': 2, 'pond': 2, 'reservoir': 3, 'canal': 4, 'basin': 5, 'lagoon': 2, 'oxbow': 2}.get(w)
            if w in ('reflecting_pool', 'fountain', 'swimming_pool'):
                c = 7
            if w == 'wastewater':
                c = 5
            return 'water', c or 6
        if g('waterway') == 'riverbank':
            return 'water', 1
        if g('waterway') == 'dock':
            return 'water', 8
        if lu == 'reservoir':
            return 'water', 3
        if lu == 'basin':
            return 'water', 5
        if le == 'swimming_pool':
            return 'water', 7
    if g('highway') in ('pedestrian', 'footway', 'service', 'track', 'path', 'cycleway') and g('area') == 'yes':
        return 'areas', 24
    if g('place') == 'square':
        return 'areas', 24
    if ae is not None:
        if ae == 'aerodrome':
            return 'areas', 21
        if ae in ('apron', 'runway', 'taxiway', 'helipad'):
            return 'areas', 22
    if lu is not None:
        c = {'forest': 1, 'meadow': 4, 'grass': 4, 'village_green': 4, 'recreation_ground': 4, 'greenfield': 4,
             'greenery': 4, 'farmland': 5, 'farmyard': 5, 'greenhouse_horticulture': 5, 'plant_nursery': 5,
             'orchard': 6, 'vineyard': 7, 'allotments': 8, 'cemetery': 9, 'industrial': 10, 'depot': 10, 'port': 10,
             'quarry': 11, 'landfill': 11, 'brownfield': 11, 'construction': 11, 'commercial': 12, 'retail': 12,
             'residential': 13, 'military': 19, 'railway': 20, 'religious': 25, 'flowerbed': 3, 'garages': 18,
             'institutional': 23, 'education': 23}.get(lu)
        if c:
            return 'areas', c
    if n is not None:
        c = {'wood': 1, 'scrub': 15, 'heath': 4, 'grassland': 4, 'fell': 4, 'wetland': 16, 'sand': 17, 'beach': 17,
             'bare_rock': 17, 'scree': 17, 'shingle': 17}.get(n)
        if c:
            return 'areas', c
    if le is not None:
        c = {'park': 2, 'garden': 3, 'pitch': 14, 'playground': 14, 'sports_centre': 14, 'stadium': 14, 'track': 14,
             'golf_course': 14, 'ice_rink': 14, 'dog_park': 14, 'fitness_station': 14, 'common': 2,
             'recreation_ground': 4, 'nature_reserve': 0}.get(le)
        if c:
            return 'areas', c
    if am is not None:
        c = {'parking': 18, 'grave_yard': 9, 'school': 23, 'university': 23, 'college': 23, 'hospital': 23,
             'kindergarten': 23, 'place_of_worship': 0}.get(am)
        if c:
            return 'areas', c
    if g('man_made') == 'bridge':
        return 'bridge_area', 0
    return None


def poi_class(tags, is_area=False):
    """-> (cls, hodnota) nebo None. Vyžaduje name (kromě pár výjimek ošetřených volajícím)."""
    g = tags.get
    if g('name') is None:
        return None
    rw, pt, am, hi, to, ae = g('railway'), g('public_transport'), g('amenity'), g('historic'), g('tourism'), g('aeroway')
    pl, mm, le, na = g('place'), g('man_made'), g('leisure'), g('natural')
    if rw in ('station', 'halt'):
        if g('station') == 'subway' or g('subway') == 'yes':
            return 2, 'subway'
        if g('station') == 'light_rail' and False:
            return None
        return 1, rw
    if pt == 'station' and g('subway') == 'yes':
        return 2, 'subway'
    if ae in ('aerodrome', 'heliport'):
        return 8, ae
    if am in ('hospital', 'clinic'):
        return 3, am
    if am in ('school', 'university', 'college'):
        return 4, am
    if am == 'place_of_worship':
        return 5, g('building') or am
    if am in ('townhall', 'police', 'fire_station', 'theatre', 'courthouse', 'embassy'):
        return 11, am
    if le == 'stadium':
        return 11, le
    if g('shop') == 'mall':
        return 16, 'mall'
    if hi in ('castle', 'monument', 'ruins', 'archaeological_site', 'fort', 'manor', 'city_gate', 'tower'):
        return 6, hi
    if to in ('attraction', 'museum', 'gallery', 'zoo', 'viewpoint', 'theme_park'):
        return 7, to
    if mm in ('tower', 'chimney', 'water_tower', 'mast', 'lighthouse'):
        return 15, mm
    if na in ('peak', 'hill'):
        return 14, na
    if pl in ('city', 'town', 'village', 'hamlet', 'suburb', 'quarter', 'neighbourhood', 'locality', 'borough'):
        return 10, pl
    if is_area:
        if le == 'park':
            return 12, 'park'
        if g('natural') == 'water':
            return 13, 'water'
    return None


# ------------------------------------------------------------------------------------------ čtení PBF

class Raw:
    """Surové (lon/lat) prvky pro jednu vrstvu: seznam (parts, attrs)."""

    def __init__(self):
        self.items = []

    def add(self, parts, attrs):
        self.items.append((parts, attrs))


def to_world_bulk(raw):
    """Hromadný převod lon/lat -> svět pro všechny kruhy/linie ve Raw. Vrací seznam (parts_world, attrs)."""
    arrs = [p for parts, _a in raw.items for p in parts]
    if not arrs:
        return []
    lens = np.array([len(a) for a in arrs])
    allp = np.concatenate(arrs)
    x, z = crs.lonlat_to_world(allp[:, 0], allp[:, 1])
    w = np.stack([x, z], axis=1)
    offs = np.concatenate([[0], np.cumsum(lens)])
    out = []
    k = 0
    for parts, attrs in raw.items:
        pw = []
        for _p in parts:
            pw.append(w[offs[k]:offs[k + 1]])
            k += 1
        out.append((pw, attrs))
    return out


def _bridge_poi(R, t, p, oid):
    """Pojmenovaný most delší než ~40 m -> bod uprostřed (popisek)."""
    if t.get('bridge') in (None, 'no') or not t.get('name'):
        return
    d = np.diff(p, axis=0) * np.array([71500.0, 111200.0])
    ln = np.hypot(d[:, 0], d[:, 1])
    if ln.sum() < 40:
        return
    c = np.cumsum(ln)
    i = int(np.searchsorted(c, c[-1] / 2))
    R['poi_node'].add([p[i:i + 1]], (9, 'bridge', _name(t), oid))


def read_pbf():
    import osmium
    fp = osmium.FileProcessor(PBF).with_locations().with_areas()
    fac = osmium.geom.WKBFactory()
    R = {n: Raw() for n in ('roads', 'rails', 'waterways', 'water', 'areas', 'buildings_extra', 'poi_node', 'poi_area',
                            'trees', 'tree_rows', 'bridge_area')}
    cnt = dict(node=0, way=0, area=0, relation=0)
    Node, Way, Area, Rel = osmium.osm.Node, osmium.osm.Way, osmium.osm.Area, osmium.osm.Relation
    for o in fp:
        c = type(o)
        if c is Node:
            if not o.tags:
                continue
            cnt['node'] += 1
            t = o.tags
            if t.get('natural') == 'tree':
                lf = LEAF.get(t.get('leaf_type'), 0)
                R['trees'].add([np.array([[o.location.lon, o.location.lat]])], (lf, _int(t.get('height'), 0, 255)))
                continue
            pc = poi_class(t)
            if pc:
                R['poi_node'].add([np.array([[o.location.lon, o.location.lat]])], (pc[0], pc[1], _name(t), o.id))
        elif c is Way:
            cnt['way'] += 1
            t = o.tags
            g = t.get
            hw = g('highway')
            if hw is not None:
                if g('area') == 'yes':
                    continue
                link = 0
                if hw.endswith('_link'):
                    hw = hw[:-5]
                    link = 1
                cls = HIGHWAY.get(hw)
                if cls is None:
                    continue
                p = _wkb_line(fac.create_linestring(o))
                oneway = g('oneway')
                if oneway in ('-1', 'reverse'):
                    p = p[::-1].copy()
                    ow = 1
                elif oneway in ('yes', '1', 'true') or g('junction') == 'roundabout':
                    ow = 1
                else:
                    ow = 0
                sub = 0
                if hw == 'footway':
                    sub = ROAD_SUB.get(g('footway'), 0) if g('footway') in ('sidewalk', 'crossing') else 0
                elif hw == 'service':
                    sub = ROAD_SUB.get(g('service'), 0) if g('service') in ('driveway', 'parking_aisle', 'alley', 'drive-through') else 0
                wd = _num(g('width'))
                lanes = _int(g('lanes'), 0, 20)
                if wd is not None and 0.5 <= wd <= 80:
                    w, wsrc = wd, 2
                elif lanes and cls <= 9:
                    w, wsrc = lanes * 3.25, 1
                else:
                    w, wsrc = ROAD_W[cls], 0
                    if sub == 1:
                        w = 1.8
                    elif sub == 2:
                        w = 3.0
                    if link and wsrc == 0:
                        w = max(3.5, w * 0.6)
                R['roads'].add([p], (cls, int(round(w * 10)), wsrc, sub, _bridge(t), _tunnel(t), _layer(t), ow, lanes,
                                     SURF.get(g('surface'), 0), _name(t), o.id, link))
                _bridge_poi(R, t, p, o.id)
                continue
            rw = g('railway')
            if rw is not None:
                cls = RAIL.get(rw)
                if cls is None:
                    continue
                svc = RAIL_SVC.get(g('service'), 0)
                br, tu = _bridge(t), _tunnel(t)
                if cls == 4 and not br and g('tunnel') is None:
                    tu = 1
                p = _wkb_line(fac.create_linestring(o))
                R['rails'].add([p], (cls, br, tu, _layer(t), svc, _name(t), o.id))
                _bridge_poi(R, t, p, o.id)
                continue
            ww = g('waterway')
            if ww is not None:
                cls = WATERWAY.get(ww)
                if cls is None:
                    continue
                wd = _num(g('width'))
                if wd is not None and 0.2 <= wd <= 400:
                    w, wsrc = wd, 2
                else:
                    w, wsrc = WATERWAY_W[cls], 0
                p = _wkb_line(fac.create_linestring(o))
                R['waterways'].add([p], (cls, int(round(w * 10)), wsrc, _tunnel(t), _name(t), o.id))
                continue
            ae = g('aeroway')
            if ae in AEROWAY_LINE:
                if g('area') == 'yes':
                    continue
                cls = AEROWAY_LINE[ae]
                wd = _num(g('width'))
                w = wd if wd else ROAD_W[cls]
                p = _wkb_line(fac.create_linestring(o))
                R['roads'].add([p], (cls, int(round(w * 10)), 2 if wd else 0, 0, 0, 0, 0, 0, 0, SURF.get(g('surface'), 0),
                                     _name(t), o.id, 0))
                continue
            if g('natural') == 'tree_row':
                p = _wkb_line(fac.create_linestring(o))
                R['tree_rows'].add([p], (LEAF.get(g('leaf_type'), 0), o.id))
        elif c is Area:
            cnt['area'] += 1
            t = o.tags
            ca = classify_area(t)
            pc = poi_class(t, True)
            if ca is None and pc is None:
                continue
            try:
                polys = _wkb_mpoly(fac.create_multipolygon(o))
            except Exception:  # noqa: BLE001  (poškozená geometrie)
                continue
            rel = 0 if o.from_way() else 1
            oid = o.orig_id()
            if ca is not None:
                lay, cls = ca
                if lay == 'buildings_extra':
                    g = t.get
                    if g('building:part') is not None and g('building') is None:
                        continue
                    lev = _int(g('building:levels'), 0, 255)
                    hh = _num(g('height'))
                    hd = int(round(hh * 10)) if hh and 0 < hh < 1000 else 0
                    bt = g('building') or ''
                    for rings in polys:
                        R[lay].add(rings, (bt[:24], lev, hd, g('roof:shape'), _name(t), oid, rel))
                elif lay == 'bridge_area':
                    for rings in polys:
                        R[lay].add(rings, (oid, _name(t)))
                elif lay == 'water':
                    for rings in polys:
                        R[lay].add(rings, (cls, rel, _name(t), oid))
                else:
                    nm = _name(t) if cls in AREA_NAMED else None
                    for rings in polys:
                        R[lay].add(rings, (cls, rel, nm, oid))
            if pc is not None:
                R['poi_area'].add([polys[0][0]], (pc[0], pc[1], _name(t), oid))
    return R, cnt


# ------------------------------------------------------------------------------------------ pomocné geometrie

def centroid(ring):
    x, z = ring[:, 0], ring[:, 1]
    x1, z1 = np.roll(x, -1), np.roll(z, -1)
    cr = x * z1 - x1 * z
    a = cr.sum() / 2
    if abs(a) < 1e-9:
        return float(x.mean()), float(z.mean())
    return float(((x + x1) * cr).sum() / (6 * a)), float(((z + z1) * cr).sum() / (6 * a))


def load_ruian():
    """Vnější kruhy RÚIAN budov ve světových souřadnicích (seznam (n,2) float)."""
    out = []
    with gzip.open(RUIAN, 'rt') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            g = json.loads(line)['geometry']
            if g['type'] == 'Polygon':
                polys = [g['coordinates']]
            else:
                polys = g['coordinates']
            for pl in polys:
                a = np.asarray(pl[0], dtype=np.float64)
                x, z = crs.sjtsk_to_world(a[:, 0], a[:, 1])
                out.append(np.stack([x, z], axis=1))
    return out


def filter_extra_buildings(items, ruian):
    """items: [(rings_world, attrs)]. Vrátí ty bez protějšku v RÚIAN (těžiště + podíl vrcholů v budově RÚIAN)."""
    from PIL import Image, ImageDraw
    T = V.TILE
    PX = 0.5
    # RÚIAN po dlaždicích (bbox) + pokrytí 100 m
    by_tile = {}
    cov = set()
    for i, r in enumerate(ruian):
        mn, mx = r.min(axis=0) - 5, r.max(axis=0) + 5
        tx0, tz0, tx1, tz1 = V.tile_range(mn[0], mn[1], mx[0], mx[1])
        for tz in range(tz0, tz1 + 1):
            for tx in range(tx0, tx1 + 1):
                by_tile.setdefault((tx, tz), []).append(i)
        cx, cz = r.mean(axis=0)
        cov.add((int(cx // 100), int(cz // 100)))
    cov2 = set()
    for (a, b) in cov:
        for da in (-1, 0, 1):
            for db in (-1, 0, 1):
                cov2.add((a + da, b + db))
    cand = {}
    skipped_outside = 0
    for k, (rings, attrs) in enumerate(items):
        cx, cz = centroid(rings[0])
        if (int(cx // 100), int(cz // 100)) not in cov2:
            skipped_outside += 1
            continue
        cand.setdefault((int(cx // T), int(cz // T)), []).append(k)
    keep = []
    n_cov = 0
    size = int(T / PX) + 2 * int(5 / PX)
    for tile, ks in cand.items():
        ox, oz = tile[0] * T - 5, tile[1] * T - 5
        img = Image.new('1', (size, size), 0)
        dr = ImageDraw.Draw(img)
        for i in by_tile.get(tile, []):
            r = ruian[i]
            dr.polygon([((px - ox) / PX, (pz - oz) / PX) for px, pz in r], fill=1)
        mask = np.asarray(img, dtype=bool)
        for k in ks:
            ring = items[k][0][0]
            cx, cz = centroid(ring)
            idx = np.linspace(0, len(ring) - 1, min(len(ring), 12)).astype(int)
            vs = ring[idx]
            d = np.array([cx, cz]) - vs
            ln = np.hypot(d[:, 0], d[:, 1])
            ln[ln == 0] = 1
            vs = vs + d / ln[:, None] * 0.5
            pts = np.vstack([[[cx, cz]], vs])
            px = np.clip(((pts[:, 0] - ox) / PX).astype(int), 0, size - 1)
            pz = np.clip(((pts[:, 1] - oz) / PX).astype(int), 0, size - 1)
            hit = mask[pz, px]
            if hit[0] or hit[1:].mean() >= 0.5:
                n_cov += 1
            else:
                keep.append(k)
    return keep, dict(candidates=sum(len(v) for v in cand.values()), covered_by_ruian=n_cov,
                      outside_ruian_coverage=skipped_outside)


# ------------------------------------------------------------------------------------------ sestavení

LAYER_DEFS = {
    'areas': (V.KIND_POLY, 0.1, [('cls', 'u8'), ('rel', 'u8'), ('name', 'str'), ('id', 'f64')]),
    'water': (V.KIND_POLY, 0.05, [('cls', 'u8'), ('rel', 'u8'), ('name', 'str'), ('id', 'f64')]),
    'waterways': (V.KIND_LINE, 0.05, [('cls', 'u8'), ('w', 'u16'), ('wsrc', 'u8'), ('tunnel', 'u8'), ('name', 'str'),
                                      ('id', 'f64')]),
    'roads': (V.KIND_LINE, 0.05, [('cls', 'u8'), ('w', 'u16'), ('wsrc', 'u8'), ('sub', 'u8'), ('bridge', 'u8'),
                                  ('tunnel', 'u8'), ('layer', 'i8'), ('oneway', 'u8'), ('lanes', 'u8'), ('surf', 'u8'),
                                  ('name', 'str'), ('id', 'f64'), ('link', 'u8')]),
    'rails': (V.KIND_LINE, 0.05, [('cls', 'u8'), ('bridge', 'u8'), ('tunnel', 'u8'), ('layer', 'i8'), ('svc', 'u8'),
                                  ('name', 'str'), ('id', 'f64')]),
    'buildings_extra': (V.KIND_POLY, 0.05, [('btype', 'str'), ('levels', 'u8'), ('height', 'u16'), ('roof', 'str'),
                                            ('name', 'str'), ('id', 'f64'), ('rel', 'u8')]),
    'poi': (V.KIND_POINT, 0.1, [('cls', 'u8'), ('val', 'str'), ('name', 'str'), ('id', 'f64')]),
}
ORDER = ['areas', 'water', 'waterways', 'rails', 'roads', 'buildings_extra', 'poi']
# tolerance zjednodušení (m)
TOL = {'roads': 0.3, 'rails': 0.3, 'waterways': 0.5, 'water': 0.5, 'areas': 1.0, 'buildings_extra': 0.3}
MIN_AREA = {'areas': 8.0, 'water': 2.0, 'buildings_extra': 1.5}


def simplify_polygon_rings(rings, tol, min_area):
    out = []
    for i, r in enumerate(rings):
        s = V.simplify_ring(r, tol)
        if s is None or abs(V.ring_area(s)) < (min_area if i == 0 else 0.25):
            if i == 0:
                return None
            continue
        out.append(s)
    return V.normalize_polygon(out)


def build():
    t0 = time.time()
    timing = {}
    print('čtení PBF …', flush=True)
    R, cnt = read_pbf()
    timing['read_pbf'] = round(time.time() - t0, 1)
    print('  hotovo za %.0f s: %s, prvky: %s' % (timing['read_pbf'], cnt, {k: len(v.items) for k, v in R.items()}), flush=True)

    ts = V.TileSet('osm', LAYER_DEFS, allowed=V.prague_tiles())
    # --- linie
    for name in ('roads', 'rails', 'waterways'):
        items = to_world_bulk(R[name])
        if name == 'roads':
            items.sort(key=lambda it: (it[1][6], -it[1][0]))   # layer, třída (nejnižší důležitost první)
        elif name == 'rails':
            items.sort(key=lambda it: (it[1][3], -it[1][0]))
        for parts, attrs in items:
            pw = [V.simplify_line(p, TOL[name]) for p in parts]
            ts.add_line(name, pw, attrs)
        R[name] = None
        print('  %s: %d prvků -> %d v dlaždicích' % (name, len(items), ts.stats[name]['features']), flush=True)
    # --- polygony
    for name in ('water', 'areas'):
        items = to_world_bulk(R[name])
        prepared = []
        for rings, attrs in items:
            sr = simplify_polygon_rings(rings, TOL[name], MIN_AREA[name])
            if sr is None:
                continue
            prepared.append((sr, attrs))
        if name == 'areas':
            prepared.sort(key=lambda it: (AREA_PRI.get(it[1][0], 3), -V.ring_area(it[0][0])))
        else:
            prepared.sort(key=lambda it: (it[1][0], -V.ring_area(it[0][0])))
        for sr, attrs in prepared:
            ts.add_polygon(name, sr, attrs)
        R[name] = None
        print('  %s: %d prvků -> %d v dlaždicích' % (name, len(prepared), ts.stats[name]['features']), flush=True)
    # --- budovy bez protějšku v RÚIAN
    items = to_world_bulk(R['buildings_extra'])
    items = [(r, a) for r, a in items if len(r[0]) >= 3]
    print('  OSM budovy: %d, načítám RÚIAN …' % len(items), flush=True)
    t1 = time.time()
    ruian = load_ruian()
    keep, bstat = filter_extra_buildings(items, ruian)
    bstat['ruian_buildings'] = len(ruian)
    bstat['osm_buildings'] = len(items)
    bstat['kept_extra'] = len(keep)
    timing['ruian_filter'] = round(time.time() - t1, 1)
    print('  RÚIAN filtr: %s (%.0f s)' % (bstat, timing['ruian_filter']), flush=True)
    for k in keep:
        rings, attrs = items[k]
        sr = simplify_polygon_rings(rings, TOL['buildings_extra'], MIN_AREA['buildings_extra'])
        if sr is None:
            continue
        ts.add_polygon('buildings_extra', sr, attrs)
    # --- POI
    poi = []
    for src in ('poi_node', 'poi_area'):
        for parts, attrs in to_world_bulk(R[src]):
            p = parts[0]
            if len(p) == 1:
                x, z = float(p[0, 0]), float(p[0, 1])
            else:
                x, z = centroid(p)
            poi.append((x, z, attrs))
    # pojmenované plochy mostů (man_made=bridge); mosty z cest jsou už v poi_node
    for parts, attrs in to_world_bulk(R['bridge_area']):
        if attrs[1]:
            x, z = centroid(parts[0])
            poi.append((x, z, (9, 'bridge', attrs[1], attrs[0])))
    poi = dedupe_poi(poi)
    for x, z, attrs in poi:
        ts.add_point('poi', x, z, attrs)
    print('  poi: %d' % len(poi), flush=True)

    # --- stromy do meziproduktu
    os.makedirs(EXTRACT, exist_ok=True)
    tr = to_world_bulk(R['trees'])
    txy = np.array([p[0][0][0] for p in tr]) if tr else np.zeros((0, 2))
    tattr = np.array([a for _p, a in tr], dtype=np.int32).reshape(-1, 2)
    rows = [(parts[0], a) for parts, a in to_world_bulk(R['tree_rows'])]
    with open(os.path.join(EXTRACT, 'trees.pkl'), 'wb') as f:
        pickle.dump(dict(xy=txy, leaf=tattr[:, 0], h=tattr[:, 1], rows=rows), f)
    print('  stromy: %d bodů, %d stromořadí' % (len(txy), len(rows)), flush=True)

    # --- zápis
    tiles, total = ts.write(OUT, ORDER)
    timing['total'] = round(time.time() - t0, 1)
    write_manifest(ts, tiles, total, cnt, bstat, timing, len(txy), len(rows))
    print('hotovo: %d dlaždic, %.2f MB, %.0f s' % (len(tiles), total / 1e6, timing['total']))


def dedupe_poi(poi):
    """Stejné jméno + třída do 150 m = jeden bod (uzel a plocha téhož objektu); mosty 400 m."""
    seen = {}
    out = []
    for x, z, a in poi:
        key = (a[0], a[2])
        lim = 400.0 if a[0] == 9 else 150.0
        lst = seen.setdefault(key, [])
        if any((x - px) ** 2 + (z - pz) ** 2 < lim * lim for px, pz in lst):
            continue
        lst.append((x, z))
        out.append((x, z, a))
    return out


def write_manifest(ts, tiles, total, cnt, bstat, timing, ntrees, nrows):
    cols = {n: [[c, t] for c, t in LAYER_DEFS[n][2]] for n in ORDER}
    layers = {}
    for n in ORDER:
        s = ts.stats[n]
        layers[n] = dict(kind=V.KIND_NAMES[LAYER_DEFS[n][0]], quant=LAYER_DEFS[n][1], columns=cols[n],
                         simplifyToleranceM=TOL.get(n), sourceFeatures=s['source'], tileFeatures=s['features'],
                         lengthBeforeClipM=round(s['length_pre'], 2), lengthAfterClipM=round(s['length_post'], 2),
                         areaBeforeClipM2=round(s['area_pre'], 1), areaAfterClipM2=round(s['area_post'], 1),
                         lengthFullFeaturesBeforeM=round(s['length_pre_full'], 2),
                         lengthFullFeaturesAfterM=round(s['length_post_full'], 2),
                         areaFullFeaturesBeforeM2=round(s['area_pre_full'], 1),
                         areaFullFeaturesAfterM2=round(s['area_post_full'], 1))
    man = dict(
        format='PVT1', version=1, dataset='osm', tileLod=V.TILE_LOD, tileSize=V.TILE,
        crs=dict(epsg=5514, E0=crs.E0, N0=crs.N0, world='world_x = E - E0, world_z = -(N - N0); souřadnice v dlaždici jsou '
                 'lokální k (tx*1280, tz*1280) v jednotkách quant'),
        file='L1/{tx}_{tz}.pvt (gzip, viz README.md)',
        license='ODbL 1.0', attribution=ATTRIB,
        source=dict(name='BBBike extrakt Praha (Prag.osm.pbf)', pbf_sha256=_pbf_sha(), downloaded='2026-12-17',
                    replicationTimestamp='2026-12-12T00:00:00Z'),
        built=datetime.date.today().isoformat(),
        classes=dict(roads_cls=ROAD_CLASSES, roads_sub={v: k for k, v in ROAD_SUB.items()},
                     roads_wsrc={0: 'výchozí podle třídy', 1: 'lanes x 3,25', 2: 'tag width'},
                     roads_surf=SURF_NAMES, tunnel={0: 'ne', 1: 'tunel', 2: 'propustek', 3: 'průchod budovou'},
                     rails_cls={v: k for k, v in RAIL.items()}, rails_svc={0: 'hlavní', **{v: k for k, v in RAIL_SVC.items()}},
                     waterways_cls={v: k for k, v in WATERWAY.items()}, water_cls=WATER_CLS, areas_cls=AREA_CLS,
                     areas_priority=AREA_PRI, poi_cls=POI_CLS),
        layers=layers,
        extraBuildings=bstat,
        trees=dict(note='natural=tree a tree_row nejsou v těchto dlaždicích, viz beta2/data/trees/', osm_points=ntrees,
                   osm_tree_rows=nrows),
        osmObjects=cnt,
        stats=dict(totalBytes=total, tileCount=len(tiles), timingSeconds=timing,
                   bytesPerLayerNote='velikost po vrstvách viz tests (decode)'),
        tileFields=['tx', 'tz', 'bytes', 'sha256', 'features per layer'],
        tiles=tiles,
    )
    V.write_json(os.path.join(OUT, 'manifest.json'), man)


def _pbf_sha():
    try:
        return json.load(open(os.path.join(CACHE, 'osm', 'source.json')))['file']['sha256']
    except Exception:  # noqa: BLE001
        return None


if __name__ == '__main__':
    build()
