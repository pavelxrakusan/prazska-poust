"""Zdroj B dominant: OSM Simple 3D Buildings (building / building:part s výškami a tvary střech).

extract()  -> .cache/beta2/ipr3d/osm_lm.json.gz: plochy budov a jejich částí (lon/lat prstence + tagy) v obálce
              všech dominant a pojmenované body a plochy (pro ověření polohy). Čte .cache/beta2/osm/Prag.osm.pbf.
build(lm)  -> trojúhelníky (pozice ve světových souřadnicích, barvy) pro jednu dominantu.

Data © přispěvatelé OpenStreetMap, ODbL 1.0 (https://opendatacommons.org/licenses/odbl/). Výstup se drží
v samostatných souborech (zdroj v manifestu), nemíchá se s daty IPR v jednom GLB.

  python pipeline/build/landmarks_osm.py --extract      # jednorázově (~1–3 min)
  python pipeline/build/landmarks_osm.py --names hrad   # pojmenované objekty u dominanty
"""
import gzip
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import landmarks_list as LL  # noqa: E402
import numpy as np  # noqa: E402

CACHE = os.path.join(crs.ROOT, '.cache', 'beta2', 'ipr3d')
PBF = os.path.join(crs.ROOT, '.cache', 'beta2', 'osm', 'Prag.osm.pbf')
OUT = os.path.join(CACHE, 'osm_lm.json.gz')

KEEP_TAGS = ('building', 'building:part', 'height', 'min_height', 'building:levels', 'building:min_level',
             'roof:shape', 'roof:height', 'roof:levels', 'roof:direction', 'roof:orientation', 'roof:angle',
             'building:colour', 'building:material', 'roof:colour', 'roof:material', 'name', 'man_made', 'bridge',
             'bridge:support', 'layer', 'tower:type', 'location', 'amenity', 'historic', 'tourism', 'wikidata',
             'bridge:structure', 'highway', 'railway', 'colour', 'material', 'aeroway')


def lm_bbox(margin_deg=0.003):
    lo0 = la0 = 1e9
    lo1 = la1 = -1e9
    for d in LL.LANDMARKS:
        for lo, la, r in LL.circles(d):
            dl = r / 71500.0 + margin_deg
            da = r / 111200.0 + margin_deg
            lo0, lo1 = min(lo0, lo - dl), max(lo1, lo + dl)
            la0, la1 = min(la0, la - da), max(la1, la + da)
    return lo0, la0, lo1, la1


def _near_any(lon, lat, boxes):
    for b in boxes:
        if b[0] <= lon <= b[2] and b[1] <= lat <= b[3]:
            return True
    return False


def _boxes(margin_m=150.0):
    out = []
    for d in LL.LANDMARKS:
        for lo, la, r in LL.circles(d):
            rr = r + margin_m
            out.append((lo - rr / 71500.0, la - rr / 111200.0, lo + rr / 71500.0, la + rr / 111200.0))
    return out


def extract():
    import osmium
    boxes = _boxes()
    fp = osmium.FileProcessor(PBF).with_locations().with_areas()
    fac = osmium.geom.GeoJSONFactory()
    areas, named = [], []
    Node, Way, Area = osmium.osm.Node, osmium.osm.Way, osmium.osm.Area
    for o in fp:
        c = type(o)
        if c is Node:
            t = o.tags
            if not t or 'name' not in t:
                continue
            if not _near_any(o.location.lon, o.location.lat, boxes):
                continue
            named.append({'kind': 'node', 'id': o.id, 'lon': o.location.lon, 'lat': o.location.lat,
                          'tags': {k: t.get(k) for k in KEEP_TAGS if k in t}})
        elif c is Way:
            t = o.tags
            # linie mostů (Karlův most, Nuselský most) jako pás: highway/railway + bridge
            if t.get('bridge') in (None, 'no') or 'name' not in t or o.is_closed():
                continue
            try:
                g = json.loads(fac.create_linestring(o))
            except Exception:  # noqa: BLE001
                continue
            cc = g['coordinates']
            if not any(_near_any(p[0], p[1], boxes) for p in cc):
                continue
            named.append({'kind': 'bridge_line', 'id': o.id, 'coords': cc,
                          'tags': {k: t.get(k) for k in KEEP_TAGS if k in t}})
        elif c is Area:
            t = o.tags
            isb = 'building' in t or 'building:part' in t or t.get('man_made') in ('tower', 'bridge') \
                or 'bridge:support' in t
            if not isb and 'name' not in t:
                continue
            try:
                g = json.loads(fac.create_multipolygon(o))
            except Exception:  # noqa: BLE001
                continue
            p0 = g['coordinates'][0][0][0]
            if not _near_any(p0[0], p0[1], boxes):
                continue
            rec = {'kind': 'area', 'id': o.orig_id(), 'rel': 0 if o.from_way() else 1, 'polys': g['coordinates'],
                   'tags': {k: t.get(k) for k in KEEP_TAGS if k in t}}
            if isb:
                areas.append(rec)
            else:
                named.append(rec)
    os.makedirs(CACHE, exist_ok=True)
    with gzip.open(OUT, 'wt', encoding='utf8') as f:
        json.dump({'areas': areas, 'named': named}, f, ensure_ascii=False)
    print('OSM: %d ploch budov a částí, %d pojmenovaných' % (len(areas), len(named)))


_DATA = {}


def load():
    if 'd' not in _DATA:
        with gzip.open(OUT, 'rt', encoding='utf8') as f:
            _DATA['d'] = json.load(f)
    return _DATA['d']


def names_near(d, extra=50.0):
    """Pojmenované objekty a budovy s názvem u dominanty d (pro kontrolu polohy)."""
    D = load()
    x0, z0 = crs.lonlat_to_world(d['lon'], d['lat'])
    out = []
    for rec in D['named'] + D['areas']:
        nm = rec['tags'].get('name')
        if not nm:
            continue
        if rec['kind'] == 'node':
            lo, la = rec['lon'], rec['lat']
        elif rec['kind'] == 'bridge_line':
            lo, la = rec['coords'][len(rec['coords']) // 2]
        else:
            ring = np.array(rec['polys'][0][0])
            lo, la = ring[:, 0].mean(), ring[:, 1].mean()
        x, z = crs.lonlat_to_world(lo, la)
        dist = math.hypot(float(x - x0), float(z - z0))
        if dist <= d['r'] + extra:
            out.append((dist, rec['kind'], nm, rec['tags'].get('building') or rec['tags'].get('building:part'),
                        rec['tags'].get('height'), lo, la))
    out.sort()
    return out


# ------------------------------------------------------------------------------------------ stavba geometrie

CSS = {
    'white': (255, 255, 255), 'black': (30, 30, 30), 'gray': (128, 128, 128), 'grey': (128, 128, 128),
    'darkgray': (169, 169, 169), 'darkgrey': (169, 169, 169), 'lightgray': (211, 211, 211),
    'lightgrey': (211, 211, 211), 'silver': (192, 192, 192), 'dimgray': (105, 105, 105), 'gainsboro': (220, 220, 220),
    'whitesmoke': (245, 245, 245), 'red': (178, 60, 50), 'darkred': (139, 0, 0), 'firebrick': (178, 34, 34),
    'brown': (140, 70, 50), 'maroon': (128, 0, 0), 'sienna': (160, 82, 45), 'saddlebrown': (139, 69, 19),
    'tan': (210, 180, 140), 'beige': (245, 245, 220), 'bisque': (255, 228, 196), 'wheat': (245, 222, 179),
    'khaki': (240, 230, 140), 'darkkhaki': (189, 183, 107), 'sand': (220, 200, 160), 'yellow': (240, 220, 90),
    'lightyellow': (255, 255, 224), 'gold': (255, 215, 0), 'orange': (230, 150, 50), 'green': (60, 128, 60),
    'darkgreen': (0, 100, 0), 'lightgreen': (144, 238, 144), 'olive': (128, 128, 0), 'teal': (0, 128, 128),
    'cyan': (0, 200, 200), 'blue': (60, 90, 170), 'navy': (0, 0, 128), 'lightblue': (173, 216, 230),
    'steelblue': (70, 130, 180), 'slategray': (112, 128, 144), 'darkslategray': (47, 79, 79),
    'ivory': (255, 255, 240), 'linen': (250, 240, 230), 'cream': (255, 253, 208), 'pink': (255, 192, 203),
    'salmon': (250, 128, 114), 'coral': (255, 127, 80), 'burlywood': (222, 184, 135), 'peru': (205, 133, 63),
    'chocolate': (210, 105, 30), 'goldenrod': (218, 165, 32), 'seagreen': (46, 139, 87),
    'mediumseagreen': (60, 179, 113), 'darkolivegreen': (85, 107, 47), 'antiquewhite': (250, 235, 215),
    'lightslategray': (119, 136, 153), 'rosybrown': (188, 143, 143), 'indianred': (205, 92, 92),
    'darkslategrey': (47, 79, 79), 'lightsteelblue': (176, 196, 222), 'cadetblue': (95, 158, 160),
    'darkseagreen': (143, 188, 143), 'palegoldenrod': (238, 232, 170), 'navajowhite': (255, 222, 173),
    'moccasin': (255, 228, 181), 'oldlace': (253, 245, 230), 'seashell': (255, 245, 238), 'snow': (255, 250, 250),
}
ROOF_MAT = {'copper': (86, 132, 112), 'slate': (70, 72, 78), 'roof_tiles': (150, 78, 60), 'tile': (150, 78, 60),
            'metal': (130, 132, 134), 'tin': (130, 132, 134), 'glass': (120, 150, 170), 'concrete': (170, 170, 166),
            'stone': (150, 144, 132), 'gold': (210, 175, 60)}
WALL_MAT = {'stone': (176, 166, 150), 'brick': (160, 82, 60), 'glass': (130, 160, 180), 'concrete': (190, 190, 186),
            'sandstone': (214, 196, 160), 'plaster': (232, 224, 206), 'metal': (150, 152, 156), 'steel': (120, 124, 128)}


def colour(s):
    if not s:
        return None
    s = s.strip().lower().replace(' ', '').replace('_', '')
    if s.startswith('#'):
        h = s[1:]
        if len(h) == 3:
            h = ''.join(c * 2 for c in h)
        if len(h) == 6:
            try:
                return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
            except ValueError:
                return None
        return None
    return CSS.get(s)


def num(s):
    if s is None:
        return None
    s = str(s).split(';')[0].strip().lower().replace(',', '.')
    for suf in ('m', 'meters', 'metres'):
        if s.endswith(suf) and not s.endswith('mm'):
            s = s[:-len(suf)].strip()
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


DIRS = {'n': 0, 'nne': 22.5, 'ne': 45, 'ene': 67.5, 'e': 90, 'ese': 112.5, 'se': 135, 'sse': 157.5, 's': 180,
        'ssw': 202.5, 'sw': 225, 'wsw': 247.5, 'w': 270, 'wnw': 292.5, 'nw': 315, 'nnw': 337.5}


def direction(s):
    if s is None:
        return None
    s = str(s).strip().lower()
    if s in DIRS:
        return DIRS[s]
    v = num(s)
    return v % 360 if v is not None else None


def _world_rings(poly):
    """[[lon,lat],…] prstence -> svět (x, z), bez opakovaného bodu; vnější CCW v (x, z) (kladná plocha)."""
    out = []
    for k, r in enumerate(poly):
        a = np.array(r[:-1] if r[0] == r[-1] else r, dtype=np.float64)
        x, z = crs.lonlat_to_world(a[:, 0], a[:, 1])
        w = np.stack([np.asarray(x), np.asarray(z)], 1)
        ar = _area(w)
        if (k == 0 and ar < 0) or (k > 0 and ar > 0):
            w = w[::-1]
        out.append(w)
    return out


def _area(r):
    x, z = r[:, 0], r[:, 1]
    return 0.5 * float(np.sum(x * np.roll(z, -1) - np.roll(x, -1) * z))


def roof_height_fn(shape, outer, rh, tags):
    """Výška střechy nad okapem jako funkce bodu (N,2) a body hřebenů (pro triangulaci). Vrací (fn, extra_pts)."""
    from pipeline.build import landmarks_geom as G
    c, u, a, b = G.min_rect(outer)
    v = np.array([-u[1], u[0]])
    across = tags.get('roof:orientation') == 'across'
    if across:
        u, v, a, b = v, u, b, a
    cen = outer.mean(0)
    rmax = float(np.hypot(*(outer - cen).T).max())
    if shape in ('gabled', 'round', 'gambrel', 'saltbox', 'half-hipped', 'mansard') and b > 0.3:
        def fn(P):
            q = P - c
            pv = q @ v
            return rh * np.clip(1 - np.abs(pv) / b, 0, 1)
        t = np.linspace(-a * 1.2, a * 1.2, 40)
        extra = c + np.outer(t, u)
        return fn, extra
    if shape == 'hipped' and b > 0.3:
        def fn(P):
            q = P - c
            pu, pv = q @ u, q @ v
            return rh * np.clip(np.minimum(1 - np.abs(pv) / b, (a - np.abs(pu)) / b), 0, 1)
        e = max(a - b, 0.0)
        t = np.linspace(-e, e, max(2, int(2 * e / 2) + 1))
        ridge = c + np.outer(t, u)
        hips = []
        for su in (-1, 1):
            for sv in (-1, 1):
                k = np.linspace(0, 1, 12)[:, None]
                p0 = c + su * e * u
                p1 = c + su * a * u + sv * b * v
                hips.append(p0 + (p1 - p0) * k)
        return fn, np.concatenate([ridge] + hips)
    if shape == 'skillion':
        dd = direction(tags.get('roof:direction'))
        if dd is not None:
            # roof:direction = kam střecha klesá (azimut od severu); svět: x východ, z jih
            dv = np.array([math.sin(math.radians(dd)), -math.cos(math.radians(dd))])
        else:
            dv = v
        pd = (outer - cen) @ dv
        lo, hi = pd.min(), pd.max()

        def fn(P):
            return rh * np.clip((hi - (P - cen) @ dv) / max(hi - lo, 1e-6), 0, 1)
        return fn, None
    if shape in ('dome', 'onion'):
        return None, None   # zvlášť (prstence)
    # pyramidal, cone, a neznámé nebo bez šířky: jehlan do těžiště
    def fn(P):
        d = np.hypot(*(P - cen).T)
        return rh * np.clip(1 - d / max(rmax, 1e-6), 0, 1)
    k = np.linspace(0, 1, 8)[:, None]
    extra = np.concatenate([cen[None] + (p - cen) * k for p in outer[::max(1, len(outer) // 12)]] + [cen[None]])
    return fn, extra


def _ring_tris(ring, y0, y1, close=True):
    """Stěny: prstenec (N,2), y0 (N,), y1 (N,) -> trojúhelníky (M,3,3), normály ven pro CCW prstenec."""
    n = len(ring)
    i = np.arange(n)
    j = (i + 1) % n
    A = np.stack([ring[i, 0], y0[i], ring[i, 1]], 1)
    B = np.stack([ring[j, 0], y0[j], ring[j, 1]], 1)
    C = np.stack([ring[j, 0], y1[j], ring[j, 1]], 1)
    D = np.stack([ring[i, 0], y1[i], ring[i, 1]], 1)
    t1 = np.stack([A, C, B], 1)
    t2 = np.stack([A, D, C], 1)
    T = np.concatenate([t1, t2])
    h = np.concatenate([y1[i] - y0[i] + y1[j] - y0[j]] * 2)
    return T[h > 1e-3]


def _orient_up(T):
    from pipeline.build import landmarks_geom as G
    n = G.face_normals(T)
    flip = n[:, 1] < 0
    T = T.copy()
    T[flip] = T[flip][:, ::-1]
    return T


def build_part(rings, tags, ground, foot, wall_c, roof_c):
    """Jedna část (building nebo building:part): stěny od paty po okap, střecha podle roof:shape.
    ground = výška terénu pro výpočet height/min_height, foot = nejnižší terén pod částí (pata stěn).
    Vrací (tri (N,3,3), col (N,3))."""
    from pipeline.build import landmarks_geom as G
    outer = rings[0]
    holes = rings[1:]
    if len(outer) < 3 or abs(_area(outer)) < 0.5:
        return None
    lev = num(tags.get('building:levels'))
    h = num(tags.get('height'))
    if h is None:
        h = (lev * 3.2 + 1.0) if lev else 10.0
    mh = num(tags.get('min_height'))
    if mh is None:
        ml = num(tags.get('building:min_level'))
        mh = ml * 3.2 if ml else 0.0
    shape = (tags.get('roof:shape') or 'flat').strip().lower()
    rh = num(tags.get('roof:height'))
    if rh is None and num(tags.get('roof:levels')):
        rh = num(tags.get('roof:levels')) * 3.0
    c, u, a, b = G.min_rect(outer)
    cen = outer.mean(0)
    rmax = float(np.hypot(*(outer - cen).T).max())
    if shape == 'flat':
        rh = 0.0
    elif rh is None:
        if shape in ('dome',):
            rh = rmax
        elif shape == 'onion':
            rh = 1.6 * rmax
        elif shape in ('pyramidal', 'cone'):
            rh = min(max(1.5 * rmax, 2.0), max(h - mh, 1.0) * 0.6)
        else:
            rh = min(math.tan(math.radians(35)) * b, max(h - mh, 1.0) * 0.5)
    rh = max(0.0, min(rh, h - mh))
    top = ground + h
    eave = top - rh
    base = max(foot, ground + mh) if mh > 0 else foot
    if eave <= base + 0.05 and shape == 'flat':
        return None
    tris, cols = [], []
    wc = np.array(wall_c, np.uint8)
    rc = np.array(roof_c, np.uint8)
    if shape in ('dome', 'onion') and rh > 0.1:
        # stěny po okap, pak prstence ke středu
        o = G.densify(outer, max(rmax / 8, 0.5))
        for r in [o] + list(holes):
            T = _ring_tris(r, np.full(len(r), base), np.full(len(r), eave))
            tris.append(T)
            cols.append(np.repeat(wc[None], len(T), 0))
        if shape == 'dome':
            ang = np.linspace(0, math.pi / 2, 7)
            prof = [(math.cos(t), math.sin(t)) for t in ang]
        else:
            prof = [(1.0, 0.0), (1.18, 0.12), (1.22, 0.25), (1.05, 0.42), (0.7, 0.6), (0.38, 0.75), (0.16, 0.88),
                    (0.0, 1.0)]
        prev = None
        for s, t in prof:
            ring = cen + (o - cen) * s
            y = np.full(len(o), eave + rh * t)
            if prev is not None:
                pr, py = prev
                n = len(o)
                i = np.arange(n)
                j = (i + 1) % n
                A = np.stack([pr[i, 0], py[i], pr[i, 1]], 1)
                B = np.stack([pr[j, 0], py[j], pr[j, 1]], 1)
                C = np.stack([ring[j, 0], y[j], ring[j, 1]], 1)
                D = np.stack([ring[i, 0], y[i], ring[i, 1]], 1)
                T = np.concatenate([np.stack([A, C, B], 1), np.stack([A, D, C], 1)])
                tris.append(T)
                cols.append(np.repeat(rc[None], len(T), 0))
            prev = (ring, y)
        if mh > 0:
            P, F = G.triangulate(outer, holes)
            if len(F):
                T = np.stack([P[F][:, :, 0], np.full(F.shape, base), P[F][:, :, 1]], 2)
                tris.append(T)
                cols.append(np.repeat(wc[None], len(T), 0))
    else:
        fn, extra = (None, None) if rh <= 0.05 else roof_height_fn(shape, outer, rh, tags)
        step = max(1.0, min(4.0, math.sqrt(abs(_area(outer))) / 6))
        P, F = G.triangulate(outer, holes, extra=extra, step=step)
        if not len(F):
            return None
        ry = eave + (fn(P) if fn is not None else np.zeros(len(P)))
        T = np.stack([P[F][:, :, 0], ry[F], P[F][:, :, 1]], 2)
        T = _orient_up(T)
        tris.append(T)
        cols.append(np.repeat(rc[None], len(T), 0))
        # stěny: obrys zhuštěný stejně (štíty sledují střechu)
        for r in [G.densify(outer, step)] + [G.densify(hh, step) for hh in holes]:
            ytop = eave + (fn(r) if fn is not None else np.zeros(len(r)))
            T = _ring_tris(r, np.full(len(r), base), ytop)
            tris.append(T)
            cols.append(np.repeat(wc[None], len(T), 0))
        if mh > 0:
            T = np.stack([P[F][:, :, 0], np.full(F.shape, base), P[F][:, :, 1]], 2)
            tris.append(T[:, ::-1])
            cols.append(np.repeat(wc[None], len(T), 0))
    T = np.concatenate(tris)
    C = np.concatenate(cols)
    return T, C


def select(d, circ):
    """Plochy budov a částí patřící dominantě: těžiště nebo ≥ 50 % vrcholů ve výřezu. Obrysy budov, které obsahují
    části (building:part), se nekreslí (pravidlo Simple 3D Buildings)."""
    D = load()
    cand = []
    for rec in D['areas']:
        t = rec['tags']
        if 'building' not in t and 'building:part' not in t:
            continue
        if t.get('building') == 'no' and 'building:part' not in t:
            continue
        for poly in rec['polys']:
            rings = _world_rings(poly)
            o = rings[0]
            m = np.zeros(len(o), bool)
            cc = np.zeros(1, bool)
            ce = o.mean(0)
            for x, z, r in circ:
                m |= np.hypot(o[:, 0] - x, o[:, 1] - z) <= r
                cc |= math.hypot(ce[0] - x, ce[1] - z) <= r
            if cc[0] or m.mean() >= 0.5:
                cand.append((rec, rings))
    from pipeline.build import landmarks_geom as G
    parts = [(rec, rings) for rec, rings in cand if 'building:part' in rec['tags']]
    pc = np.array([r[0].mean(0) for _rec, r in parts]) if parts else np.zeros((0, 2))
    out = []
    for rec, rings in cand:
        if 'building:part' not in rec['tags'] and len(pc):
            inside = G.in_poly(pc, rings[0], rings[1:])
            if inside.any():
                continue
        out.append((rec, rings))
    return out


def build(d, terr, pal, def_wall, def_roof):
    """Geometrie dominanty ze zdroje B. Vrací dict(tri, col, ids) nebo None."""
    from pipeline.build import landmarks as LM
    from pipeline.build import landmarks_geom as G
    circ = LM.circles_world(d)
    sel = select(d, circ)
    if d.get('only_zone') and sel:      # jen části, jejichž těžiště leží v půdorysu zóny (zvětšeném o 12 %), např. katedrála bez okolních křídel
        zp = LM.zone_polygon(d['only_zone'])
        zc = zp.mean(0)
        zp = zc + (zp - zc) * 1.12
        cen = np.array([r[0].mean(0) for _rec, r in sel])
        keep = G.in_poly(cen, zp)
        sel = [x for x, k in zip(sel, keep) if k]
    if not sel:
        return None
    outlines = [(rec, rings) for rec, rings in load_outlines(circ)]
    tris, cols, ids, fids = [], [], [], []
    for rec, rings in sel:
        t = rec['tags']
        # terén: obrys budovy, do které část patří (nebo část sama)
        ref = rings
        if 'building:part' in t:
            c0 = rings[0].mean(0)[None]
            for _r2, ro in outlines:
                if G.in_poly(c0, ro[0], ro[1:])[0]:
                    ref = ro
                    break
        dense = G.densify(ref[0], 2.0)
        gref = terr.sample(dense[:, 0], dense[:, 1])
        ground = float(np.percentile(gref, 10))
        own = terr.sample(*G.densify(rings[0], 2.0).T)
        foot = float(min(own.min(), ground))
        wall = colour(t.get('building:colour') or t.get('colour')) or \
            WALL_MAT.get((t.get('building:material') or t.get('material') or '').lower()) or pal.get('wall', def_wall)
        roof = colour(t.get('roof:colour')) or ROOF_MAT.get((t.get('roof:material') or '').lower()) or \
            pal.get('roof', def_roof)
        r = build_part(rings, t, ground, foot, wall, roof)
        if r is None:
            continue
        tris.append(r[0])
        cols.append(r[1])
        fids.append(np.full(len(r[0]), len(ids)))
        ids.append('%s/%d' % ('r' if rec['rel'] else 'w', rec['id']))
    if not tris:
        return None
    return {'tri': np.concatenate(tris), 'col': np.concatenate(cols).astype(np.uint8), 'ids': ids,
            'fid': np.concatenate(fids)}


def load_outlines(circ, extra=200.0):
    """Obrysy budov (building=*) v okolí výřezu (pro terén pod částmi)."""
    out = []
    for rec in load()['areas']:
        if 'building' not in rec['tags']:
            continue
        for poly in rec['polys']:
            rings = _world_rings(poly)
            ce = rings[0].mean(0)
            if any(math.hypot(ce[0] - x, ce[1] - z) <= r + extra for x, z, r in circ):
                out.append((rec, rings))
    return out


if __name__ == '__main__':
    if '--grep' in sys.argv:
        # --grep <podřetězec> [tag=hodnota]: všechny objekty extraktu, jejichž jméno nebo tag obsahuje podřetězec
        q = sys.argv[sys.argv.index('--grep') + 1].lower()
        for rec in load()['named'] + load()['areas']:
            t = rec['tags']
            s = ' '.join('%s=%s' % kv for kv in t.items()).lower()
            if q in s:
                if rec['kind'] == 'node':
                    lo, la = rec['lon'], rec['lat']
                elif rec['kind'] == 'bridge_line':
                    lo, la = rec['coords'][0][0], rec['coords'][0][1]
                else:
                    ring = np.array(rec['polys'][0][0])
                    lo, la = ring[:, 0].mean(), ring[:, 1].mean()
                print('%-11s %-12s %.5f %.5f %s' % (rec['kind'], rec['id'], lo, la, s[:150]))
    if '--extract' in sys.argv:
        extract()
    if '--names' in sys.argv:
        ids = sys.argv[sys.argv.index('--names') + 1:]
        for d in LL.LANDMARKS:
            if ids and d['id'] not in ids and ids != ['all']:
                continue
            print('==', d['id'], d['name'])
            rows = names_near(d, 150.0)
            kw = d.get('osm') or []
            hit = [r for r in rows if any(k in r[2].lower() for k in kw)]
            for r in (hit[:5] if hit else rows[:3]):
                print('  %6.1f m %-11s %-45.45s %-10.10s h=%s  %.5f %.5f' % r)
