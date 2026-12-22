"""Pomůcky budov skupiny B (radar, repair, mg, rturret, aa, heliport, airbase, silo). Jen nad kit.py, kit.py se needituje."""
import math
from mathutils import Vector, Matrix


def oct_ring(cx, cy, w, d, z, c, fy=0.0, by=0.0, dx=0.0):
    """Osmiúhelníkový řez (zkosené rohy c). fy posune přední hranu (−Y) dozadu, by zadní dopředu."""
    hx, hy = w / 2, d / 2
    y0, y1 = cy - hy + fy, cy + hy - by
    c = max(0.01, min(c, hx * 0.9, (y1 - y0) / 2 * 0.9))
    x0, x1 = cx - hx + dx, cx + hx + dx
    return [(x0 + c, y0, z), (x1 - c, y0, z), (x1, y0 + c, z), (x1, y1 - c, z),
            (x1 - c, y1, z), (x0 + c, y1, z), (x0, y1 - c, z), (x0, y0 + c, z)]


def xfp(pts, xf):
    return pts if xf is None else [tuple(xf @ Vector(p)) for p in pts]


def facet(o, amin=0.4, off=0.06):
    """Nerovinné fazety jako na tank_v2: velké vnitřní plochy (materiál 0) se rozdělí na trojúhelníky s vrcholem posunutým o off."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    fs = [f for f in bm.faces if f.material_index == 0 and f.calc_area() > amin]
    for f in fs:
        c = f.calc_center_median()
        h = int(abs(c.x * 7.3 + c.y * 3.1 + c.z * 11.7) * 100) % 3
        bmesh.ops.poke(bm, faces=[f], offset=off * (1, -0.6, 0.8)[h])
    bm.normal_update()
    bm.to_mesh(o.data)
    bm.free()
    return o


def fplate(m, secs, node='body', mt='pancir', name='plat', seam=0.05, cap=True, fa=0.4, off=0.06, bevel=0.008):
    """Plát s fazetami (poke) místo diagonál."""
    o = m.plate(secs, node=node, m=mt, name=name, tri=False, seam=seam, cap=cap, bevel=bevel)
    if fa:
        facet(o, fa, off)
    return o


def armor(k, m, cx, cy, w, d, z0, h, c=0.5, node='body', mt='pancir', slope=0.35, taper=0.25, fy=0.0, by=0.0,
          tri=False, xf=None, name='plat', seam=0.05, c_top=None, fa=0.3, off=0.1):
    """Zkosený pancéřový blok: spodek plný, zlom v (1−slope)·h, vršek zúžený o taper (m) a předek o fy. Fazety posunuté (poke)."""
    zm = z0 + h * (1 - slope)
    ct = c if c_top is None else c_top
    secs = [oct_ring(cx, cy, w, d, z0, c),
            oct_ring(cx, cy, w, d, zm, c),
            oct_ring(cx, cy, w - 2 * taper, d - 2 * taper, z0 + h, ct, fy=fy, by=by)]
    secs = [xfp(s_, xf) for s_ in secs]
    return fplate(m, secs, node, mt, name, seam, True, fa, off)


def k_plate(k, m, secs, node, mt, name, tri, seam=0.05, cap=True, bevel=0.008):
    return m.plate(secs, node=node, m=mt, name=name, tri=tri, seam=seam, cap=cap, bevel=bevel)


def slab(m, cx, cy, w, d, z0, h, c=0.8, mt='beton', node='body', name='deska'):
    """Základová deska (beton) se zkosenými hranami."""
    secs = [oct_ring(cx, cy, w, d, z0, c), oct_ring(cx, cy, w, d, z0 + h * 0.6, c), oct_ring(cx, cy, w - 0.3, d - 0.3, z0 + h, c)]
    return m.plate(secs, node=node, m=mt, name=name, tri=False, seam=0.0, bevel=0.0)


def hazard(m, x0, y0, x1, y1, z, n=10, node='body', along='x', th=0.03, wd=0.35):
    """Výstražný pruh žluto-černě mezi (x0,y0)-(x1,y1) ve výšce z (tenké desky)."""
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        mt = 'zluta' if i % 2 == 0 else 'cerna'
        if along == 'x':
            sx, sy = (x1 - x0) / n, max(abs(y1 - y0), wd)
            m.box((sx, sy, th), ((x0 + (x1 - x0) * (t0 + t1) / 2), (y0 + y1) / 2, z), node, mt, name='pruh', seam=0)
        else:
            sx, sy = max(abs(x1 - x0), wd), (y1 - y0) / n
            m.box((sx, sy, th), ((x0 + x1) / 2, y0 + (y1 - y0) * (t0 + t1) / 2, z), node, mt, name='pruh', seam=0)


def lib_part(k, m, name, target, sx=1.0, sy=None, sz=None, side=None, node='body', flip=False):
    """Díl tanku (např. 'rws', 'kulomet', 'dymovnice', 'ustova_brzda') přesunutý středem bboxu na target a zvětšený."""
    sy = sx if sy is None else sy
    sz = sx if sz is None else sz
    objs = k.lib_pick(name)
    if side is not None and len(objs) > 1:
        objs = [o for o in objs if (k.wbox(o)[0].x + k.wbox(o)[1].x) * side > 0] or objs
    elif len(objs) > 1:
        objs = objs[:1]
    for o in objs:
        lo, hi = k.wbox(o)
        c = (lo + hi) / 2
        M = k.T(target) @ Matrix.Diagonal((-sx if flip else sx, sy, sz, 1)) @ k.T(-c)
        m.copy([o], M, node)


def tube_array(m, cx, cy, z, nx, nz, r, pitch, depth, node='body', xf=None, mt='cerna', rim=True, y_front=None):
    """Mřížka ústí raketových trubic (válce podél Y) na přední stěně v y=cy. xf natočí celek (kolem počátku bodů)."""
    for i in range(nx):
        for j in range(nz):
            x = cx + (i - (nx - 1) / 2) * pitch
            zz = z + (j - (nz - 1) / 2) * pitch
            p = Vector((x, cy, zz))
            rot = None
            if xf is not None:
                p = xf @ p
                rot = xf.to_3x3().to_4x4()
            m.cyl(r, depth, p, 'Y', node, mt, 8, name='trubice', rot=rot)
            if rim:
                p2 = Vector((x, cy - depth / 2 - 0.01, zz))
                if xf is not None:
                    p2 = xf @ p2
                m.cyl(r * 0.8, 0.03, p2, 'Y', node, 'ocel', 8, name='raketa_cep', rot=rot)


def truss(m, a, b, h=0.5, n=4, r=0.035, node='body', mt='grafit'):
    """Příhradový nosník (horní a dolní pás + diagonály) z bodu a do b, výška h (v Z)."""
    a, b = Vector(a), Vector(b)
    up = Vector((0, 0, h))
    m.rod(a, b, r * 1.3, node, mt, name='pas_d')
    m.rod(a + up, b + up, r * 1.3, node, mt, name='pas_h')
    for i in range(n + 1):
        p = a + (b - a) * (i / n)
        m.rod(p, p + up, r, node, mt, name='sloupek')
        if i < n:
            q = a + (b - a) * ((i + 1) / n)
            m.rod(p, q + up, r * 0.8, node, mt, name='diag')


_BV = {}


def _bvh(k, m):
    from mathutils.bvhtree import BVHTree
    key = (id(m), m.parts)
    if _BV.get('key') != key:
        vs, ps = [], []
        for o in m.coll.objects:
            if o.type != 'MESH' or not o.data.polygons:
                continue
            M = k.mw(o)
            b = len(vs)
            vs += [M @ v.co for v in o.data.vertices]
            ps += [tuple(b + i for i in p.vertices) for p in o.data.polygons]
        _BV['key'] = key
        _BV['t'] = BVHTree.FromPolygons(vs, ps)
    return _BV['t']


def hit(k, m, origin, direction):
    """Zásah paprsku do dosavadních dílů modelu: bod na povrchu, nebo None."""
    r = _bvh(k, m).ray_cast(Vector(origin), Vector(direction).normalized())
    return r[0]


def snap(k, m, p, d, back=1.5, warn=True):
    """Bod p posune po směru d na povrch dílů (paprsek ze vzdálenosti back proti d). Bez zásahu vrátí p."""
    d = Vector(d).normalized()
    h = hit(k, m, Vector(p) - d * back, d)
    if h is None:
        if warn:
            print('SNAP BEZ ZASAHU', tuple(round(v, 2) for v in p), tuple(d))
        return Vector(p)
    return h


def vt(k, m, x, y, z, n=5, w=0.5, gap=0.15, node='body', along='y'):
    """Černé lamely na horní ploše (jako m.vents), každá posazená paprskem shora na povrch pod ní."""
    for i in range(n):
        o = (i - (n - 1) / 2) * gap
        p = (x, y + o, z) if along == 'y' else (x + o, y, z)
        s = (w, 0.08, 0.05) if along == 'y' else (0.08, w, 0.05)
        h = snap(k, m, p, (0, 0, -1), 0.4)
        m.box(s, (h.x, h.y, h.z + 0.005), node, 'cerna', name='vetrak', seam=0)


def sv(k, m, x, y, z, n=4, w=0.6, gap=0.14, node='body', side=1):
    """Lamely na svislé boční stěně (±x), paprsek zvenku."""
    for i in range(n):
        h = snap(k, m, (x, y, z + (i - (n - 1) / 2) * gap), (-side, 0, 0), 1.5)
        m.box((0.08, w, 0.05), (h.x, h.y, h.z), node, 'cerna', name='vetrak', seam=0)


def opt(k, m, loc, size, d, node='body', name='optika', mt='optika'):
    """Optika/světlo posazené paprskem ve směru d (zvenku dovnitř, d = −vnější normála)."""
    if mt == 'optika' and min(size) < 0.12:
        return win(k, m, loc, size, d, node, name)
    h = snap(k, m, loc, d, 1.2)
    return m.box(size, (h.x, h.y, h.z), node, mt, name=name, seam=0)


def lamp(k, m, loc, d, node='body', s=0.2):
    h = snap(k, m, loc, d, 1.2)
    return m.box((s * 2, 0.06, s * 0.35), (h.x, h.y, h.z), node, 'optika', name='svetlo', seam=0)


def team_top(k, m, cx, cy, z, w, d, node='body'):
    """Týmová plocha vodorovně, usazená na povrch pod ní (paprsek shora)."""
    h = snap(k, m, (cx, cy, z), (0, 0, -1), 0.5)
    return m.team_panel((cx, cy, h.z + 0.005), (w, d), 'z', node)


def team_side(k, m, x, y, z, w, hgt, node='body', side=1):
    h = snap(k, m, (x, y, z), (-side, 0, 0), 1.5)
    return m.team_panel((h.x + side * 0.005, y, z), (w, hgt), 'x' if side > 0 else '-x', node)


def team_front(k, m, x, y, z, w, hgt, node='body', side=-1):
    h = snap(k, m, (x, y, z), (0, -side, 0), 1.5)
    return m.team_panel((x, h.y + side * 0.005, z), (w, hgt), 'y', node)


def bunker(k, m, w=5.0, h=1.3, c=1.3, z0=0.2, head_z=None, ring_r=1.45, pad=6.4, pad_c=1.5, taper=0.55):
    """Společný obrněný podstavec obranných věží: deska, zkosený blok, klín vpředu, řada průzorů, lamely, týmové pruhy, žebřík, poklopy, šrouby, otočný věnec a uzel head."""
    slab(m, 0, 0, pad, pad, 0, z0, c=pad_c)
    armor(k, m, 0, 0, w, w, z0, h, c=c, slope=0.45, taper=taper, fy=0.15)
    hw = w / 2
    fplate(m, [[(-1.0, -hw - 0.05, z0), (1.0, -hw - 0.05, z0), (0.7, -hw + 0.3, z0 + 0.8), (-0.7, -hw + 0.3, z0 + 0.8)],
               [(-0.8, -hw + 0.5, z0), (0.8, -hw + 0.5, z0), (0.7, -hw + 0.6, z0 + 1.0), (-0.7, -hw + 0.6, z0 + 1.0)]], name='klin')
    zv = z0 + 0.58 * h * 0.8   # svislá část stěny
    for s in (-1, 1):
        m.box((0.3, 1.6, 0.9), (s * (hw - 0.1), 0.9, z0 + 0.65), name='vyztuha', ch=0.08)
        vt(k, m, s * (hw - 0.32), 1.9, z0 + 0.75, n=4, w=0.35, gap=0.2, along='y')
        team_top(k, m, s * (hw - 0.1), 0.9, z0 + 1.2, 0.22, 1.3)
        window_row(k, m, s * hw, -0.55, zv + 0.12, 3, (0.06, 0.25, 0.07), (-s, 0, 0), 0.42)
        bolts(k, m, (s * hw, 0.3, z0 + 0.4), (s * hw, -1.0, z0 + 0.4), 5, (-s, 0, 0))
        bolts(k, m, (s * (hw + 0.06), 0.3, z0 + 1.0), (s * (hw + 0.06), 1.5, z0 + 1.0), 4, (-s, 0, 0))
        hatch(k, m, s * 1.2, 1.2, z0 + h + 0.3)
    window_row(k, m, 0, -hw + 0.22, z0 + 0.62, 1, (1.0, 0.05, 0.1), (0, 1, 0), 0.0)
    for s in (-1, 1):
        bolts(k, m, (s * 0.9, -hw, z0 + 0.4), (s * 0.3, -hw, z0 + 0.4), 3, (0, 1, 0))
    vt(k, m, 0, hw - 0.6, z0 + 0.95, n=5, w=0.9, gap=0.15, along='x')
    ladder(k, m, 0.9, hw, z0 + 0.05, z0 + 0.7, (0, -1, 0))
    pipe(m, (-1.0, hw + 0.2, 0.55), (1.0, hw + 0.2, 0.55), 0.09, 'body')
    hz = z0 + h + 0.12 if head_z is None else head_z
    m.cyl(ring_r, 0.12, (0, 0, hz - 0.06), 'Z', 'body', 'grafit', 16, name='vencik_zakl')
    m.node('head', (0, 0, hz))
    m.cyl(ring_r - 0.1, 0.14, (0, 0, hz + 0.06), 'Z', 'head', 'cerna', 16, name='vencik')
    for a in range(8):
        ang = a * math.pi / 4
        m.cyl(0.05, 0.1, (ring_r * 0.88 * math.cos(ang), ring_r * 0.88 * math.sin(ang), hz + 0.14), 'Z', 'head', 'ocel', 6, name='vencik_sroub')
    return hz

def ant(k, m, x, y, z, h=2.2, node='body'):
    """Anténa zapuštěná do povrchu pod ní (paprsek shora)."""
    p = snap(k, m, (x, y, z + 0.3), (0, 0, -1), 0.5)
    m.antenna((x, y, p.z - 0.03), h, node)


def fv(k, m, x, y, z, n=4, w=0.6, gap=0.14, d=(0, 1, 0), node='body'):
    """Lamely na svislé stěně s normálou ±y, řazené ve svislé ose; d = směr paprsku (−vnější normála)."""
    for i in range(n):
        h = snap(k, m, (x, y, z + (i - (n - 1) / 2) * gap), d, 1.5)
        m.box((w, 0.08, 0.05), (h.x, h.y, h.z), node, 'cerna', name='vetrak', seam=0)


def win(k, m, loc, size, d, node='body', name='okno'):
    """Úzké zapuštěné okno s rámem: sklo (optika) v rovině povrchu, rám ze 4 tyčí 3 cm nad povrch."""
    h = snap(k, m, loc, d, 1.2)
    ax = min(range(3), key=lambda i: size[i])
    o_ = [i for i in range(3) if i != ax]
    sa, sb = size[o_[0]], size[o_[1]]
    g = [0.0, 0.0, 0.0]
    t, f = 0.05, 0.09   # tloušťka rámu, hloubka rámu
    m.box(tuple(size[:ax]) + (0.04,) + tuple(size[ax + 1:]) if False else size, (h.x, h.y, h.z), node, 'optika', name=name, seam=0)
    for sg in (-1, 1):
        for q, (la, lb) in ((0, (sa + 2 * t, t)), (1, (t, sb))):
            dims = [0.0, 0.0, 0.0]
            pos = [h.x, h.y, h.z]
            dims[ax] = f
            if q == 0:   # vodorovná/vedlejší osa o_[1] posunutá
                dims[o_[0]] = sa + 2 * t
                dims[o_[1]] = t
                pos[o_[1]] += sg * (sb / 2 + t / 2)
            else:
                dims[o_[0]] = t
                dims[o_[1]] = sb
                pos[o_[0]] += sg * (sa / 2 + t / 2)
            m.box(tuple(dims), tuple(pos), node, 'cerna', name=name + '_ram', seam=0)


def window_row(k, m, x, y, z, n, size, d, step, along='y', node='body'):
    for i in range(n):
        o = (i - (n - 1) / 2) * step
        p = (x, y + o, z) if along == 'y' else (x + o, y, z)
        win(k, m, p, size, d, node)


def bolts(k, m, p0, p1, n, d, r=0.035, node='body'):
    """Řada šroubů (malé ocelové válce) mezi p0 a p1, každý posazený paprskem ve směru d."""
    p0, p1 = Vector(p0), Vector(p1)
    ax = max(range(3), key=lambda i: abs(Vector(d)[i]))
    ax_name = 'XYZ'[ax]
    for i in range(n):
        p = p0 + (p1 - p0) * (i / max(1, n - 1))
        h = hit(k, m, p - Vector(d).normalized() * 1.0, d)
        if h is None:
            continue
        m.cyl(r, 0.07, (h.x, h.y, h.z), ax_name, node, 'ocel', 6, name='sroub')


def hatch(k, m, x, y, z, r=0.45, node='body'):
    """Kruhový poklop s ocelovým rámem a madlem, usazený shora."""
    h = snap(k, m, (x, y, z), (0, 0, -1), 1.0)
    m.cyl(r * 1.15, 0.1, (h.x, h.y, h.z + 0.02), 'Z', node, 'ocel', 12, name='poklop_ram')
    m.cyl(r, 0.1, (h.x, h.y, h.z + 0.05), 'Z', node, 'pancir', 12, name='poklop')
    m.box((r * 0.9, 0.08, 0.06), (h.x, h.y, h.z + 0.12), node, 'cerna', name='poklop_madlo', seam=0)


def ladder(k, m, x, y, z0, z1, d, node='body', w=0.5):
    """Žebřík na svislé stěně (d = směr paprsku, ±x nebo ±y), dva svislé nosníky a příčky."""
    dv = Vector(d)
    side_ax = 1 if abs(dv.x) > 0.5 else 0
    for sg in (-1, 1):
        p = [x, y, z0]
        p[side_ax] += sg * w / 2
        h0 = snap(k, m, (p[0], p[1], z0 + 0.2), d, 1.2, warn=False)
        off = -dv * 0.035
        m.rod((h0.x + off.x, h0.y + off.y, z0), (h0.x + off.x, h0.y + off.y, z1), 0.035, node, 'grafit', name='zebrik_nosnik')
    n = int((z1 - z0) / 0.3)
    for i in range(1, n):
        z = z0 + i * 0.3
        pa = [x, y, z]; pb = [x, y, z]
        pa[side_ax] -= w / 2; pb[side_ax] += w / 2
        ha = snap(k, m, pa, d, 1.2, warn=False); hb = snap(k, m, pb, d, 1.2, warn=False)
        off = -dv * 0.035
        m.rod(tuple(ha + off), tuple(hb + off), 0.02, node, 'ocel', 4, name='zebrik_pricka')


def rail(k, m, pts, hgt=0.9, post_every=1.5, node='body', r=0.03):
    """Zábradlí: svislé sloupky (zapuštěné do povrchu pod nimi) a madlo + střední tyč podél lomené čáry pts (x, y, z_podlahy)."""
    pts = [Vector(p) for p in pts]
    gz = []   # výšky povrchu předem, jinak by paprsek zasáhl už postavené sloupky
    for p in pts:
        hh = snap(k, m, (p.x, p.y, p.z + 0.5), (0, 0, -1), 0.5, warn=False)
        gz.append(hh)
    for (a, b), (ha, hb) in zip(zip(pts, pts[1:]), zip(gz, gz[1:])):
        L = (b - a).length
        n = max(1, int(L / post_every))
        for i in range(n + 1):
            t = i / n
            x, y = a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t
            zf = ha.z + (hb.z - ha.z) * t
            m.rod((x, y, zf - 0.03), (x, y, zf + hgt + 0.06), r, node, 'grafit', name='sloupek_zab')
        m.rod((ha.x, ha.y, ha.z + hgt), (hb.x, hb.y, hb.z + hgt), r, node, 'ocel', name='madlo_zab')
        m.rod((ha.x, ha.y, ha.z + hgt * 0.5), (hb.x, hb.y, hb.z + hgt * 0.5), r, node, 'ocel', 6, name='tyc_zab')


def pipe(m, a, b, r=0.12, node='body', mt='grafit', flanges=True):
    """Potrubí s přírubami na koncích a uprostřed."""
    a, b = Vector(a), Vector(b)
    m.rod(a, b, r, node, mt, 8, name='potrubi')
    if flanges:
        d = (b - a)
        q = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        for t in (0.04, 0.5, 0.96):
            p = a + d * t
            m.cyl(r * 1.5, 0.08, p, 'Z', node, 'ocel', 8, name='prirub', rot=q)


def plating(k, m, x, y, z, w, hh, d, node='body', depth=0.07):
    """Přídavný pancéřový plát (appliqué) s fazetou nasazený na stěnu (paprskem ve směru d)."""
    h = hit(k, m, Vector((x, y, z)) - Vector(d).normalized() * 1.2, d)
    if h is None:
        return None
    dv = Vector(d)
    ax = max(range(3), key=lambda i: abs(dv[i]))
    dims = [w, w, w]
    o_ = [i for i in range(3) if i != ax and i != 2] if ax != 2 else [0, 1]
    dims[ax] = depth * 2
    if ax == 2:
        dims[0], dims[1] = w, hh
    else:
        dims[[i for i in range(2) if i != ax][0]] = w
        dims[2] = hh
    return m.box(tuple(dims), (h.x, h.y, h.z), node, 'pancir', ch=0.03, name='plat_pridavny')
