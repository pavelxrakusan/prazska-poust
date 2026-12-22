"""Společné pomůcky budov ve stylu tank_v2 (hq, barracks, factory, refinery, power, dorm, pump, depot).
Vše staví přes kit.Model (m). Osy: Z nahoru, předek (vjezd, brána) = −Y."""
import math, os, sys
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import kit  # noqa: E402

SLAB = 0.3   # výška základové desky


def _rect(x0, x1, y0, y1, nx, ny):
    p = []
    for i in range(nx):
        p.append((x0 + (x1 - x0) * i / nx, y0))
    for j in range(ny):
        p.append((x1, y0 + (y1 - y0) * j / ny))
    for i in range(nx):
        p.append((x1 - (x1 - x0) * i / nx, y1))
    for j in range(ny):
        p.append((x0, y1 - (y1 - y0) * j / ny))
    return p


def blk(m, cx, cy, z0, w, l, h, ch=0.3, lean=0.0, ft=0.0, bt=0.0, nx=1, ny=1, nz=1, mat='pancir',
        name='blk', node='body', tri=False, seam=0.05, bevel=0.008, side=None):
    """Zkosený pancéřový blok: svislé nebo mírně se zužující stěny (lean), nahoře zkosení ch,
    ft/bt = navíc zkosená přední/zadní hrana střechy (glacis), nx/ny/nz = dělení stěn na pláty."""
    hx, hy = w / 2, l / 2
    secs = []
    for i in range(nz + 1):
        t = i / nz
        ins = lean * t
        z = z0 + (h - ch) * t if ch > 0 else z0 + h * t
        secs.append([(cx + x, cy + y, z) for x, y in _rect(-hx + ins, hx - ins, -hy + ins, hy - ins, nx, ny)])
    if ch > 0:
        ins = lean + ch
        sd = ins if side is None else lean + side
        secs.append([(cx + x, cy + y, z0 + h) for x, y in
                     _rect(-hx + sd, hx - sd, -hy + ins + ft, hy - ins - bt, nx, ny)])
    o = m.plate(secs, node, mat, seam=seam, name=name, tri=False, bevel=bevel)
    if tri and mat == 'pancir':
        facet(o, 0.8, 0.06)
    return o


def fixn(o):
    """Pojistka: když je objem dílu záporný (normály dovnitř), převrátí plochy."""
    me = o.data
    v = 0.0
    for p in me.polygons:
        v += p.center.dot(p.normal) * p.area
    if v < 0:
        for p in me.polygons:
            p.flip()
        me.update()
    return o


def facet(o, amin=0.8, off=0.06):
    """Nerovinné fazety jako na tank_v2: velké plochy panelů se zalomí vrcholem posunutým o off ven/dovnitř (každá jinak)."""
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


def tile_pad(m, cx, cy, w, l, step=4.0, z=0.0, mat='beton', name='deska'):
    """Základová deska/dlažba po dlaždicích (spáry)."""
    nx = max(1, round(w / step))
    ny = max(1, round(l / step))
    sx, sy = w / nx, l / ny
    for i in range(nx):
        for j in range(ny):
            m.box((sx - 0.02, sy - 0.02, SLAB), (cx - w / 2 + sx * (i + .5), cy - l / 2 + sy * (j + .5), z + SLAB / 2),
                  m=mat, name=name, seam=0.0)


def _bx(m, w, h, t, loc, face, mat, node, name):
    dims = {'-y': (w, t, h), 'y': (w, t, h), 'x': (t, w, h), '-x': (t, w, h)}[face]
    return m.box(dims, loc, node, mat, name=name, seam=0)


def strip(m, loc, w, h, face='-y', mat='optika', node='body', name='okno', t=0.16):
    """Okno = úzký průzor (optika) v grafitovém rámu; ostatní materiály (lamely) jako dřív."""
    if mat == 'optika' and name == 'okno':
        sh = min(h * 0.4, 0.3)
        sw = w * 0.88
        _bx(m, w + 0.16, sh + 0.2, 0.2, loc, face, 'grafit', node, 'ram_okna')
        return _bx(m, sw, sh, 0.22, loc, face, 'optika', node, name)
    return _bx(m, w, h, t, loc, face, mat, node, name)


def win_row(m, start, n, pitch, w, h, face='-y', node='body'):
    """Řada tyrkysových oken od bodu start (x,y,z) po kroku pitch podél stěny."""
    x, y, z = start
    for i in range(n):
        if face in ('-y', 'y'):
            strip(m, (x + i * pitch, y, z), w, h, face, node=node)
        else:
            strip(m, (x, y + i * pitch, z), w, h, face, node=node)


def hinges(m, x, y, z, n, step, along='y', h=0.45, node='body'):
    for i in range(n):
        p = (x, y + i * step, z) if along == 'y' else (x + i * step, y, z)
        m.box((0.14, 0.14, h), p, node, 'cerna', name='pant', seam=0)


def rim(m, x0, x1, y0, y1, z, node='body', mat='cerna'):
    """Úzké lišty (světelné/černé) – nepoužíváno kromě detailů."""
    pass


def door(m, cx, y, z0, w, h, node='body', lamel=True):
    """Pancéřová vrata na čelní stěně (−Y): grafitový rám, tmavá křídla s lamelami, tyrkysová kontrolka nad nimi."""
    f = 0.35
    m.box((w + 2 * f, 0.3, h + f), (cx, y - 0.1, z0 + (h + f) / 2), node, 'grafit', name='ram', seam=0)
    m.box((w, 0.2, h), (cx, y - 0.2, z0 + h / 2), node, 'cerna', name='kridlo', seam=0)
    if lamel:
        n = int(h / 0.5)
        for i in range(n):
            m.box((w - 0.2, 0.1, 0.08), (cx, y - 0.34, z0 + 0.4 + i * 0.5), node, 'grafit', name='lamela', seam=0)
    m.box((w * 0.5, 0.08, 0.12), (cx, y - 0.28, z0 + h + f * 0.5), node, 'optika', name='kontrolka', seam=0)
    m.box((0.06, 0.2, h * 0.95), (cx, y - 0.3, z0 + h / 2), node, 'ocel', name='spara', seam=0)


def rws_at(m, loc, deg=0.0, node='body'):
    """Věžička RWS s kulometem z tanku (kopie dílů rws, rws_telo, kulomet) s patou v loc."""
    ref = Vector((0.32, 1.75, 3.38))
    M = kit.T(loc) @ kit.R('Z', deg) @ kit.T(-ref)
    return m.copy(kit.lib_pick('rws', 'rws_telo', 'kulomet'), M, node)


def smoke_at(m, loc, side=1, deg=0.0, node='body'):
    """Dýmnice z tanku (jedna strana) s patou v loc."""
    objs = kit.lib_side(kit.lib_pick('dymovnice', 'dymovnice2'), side)
    ref = Vector((2.17 * side, 1.37, 2.65))
    M = kit.T(loc) @ kit.R('Z', deg) @ kit.T(-ref)
    return m.copy(objs, M, node)


def zam_at(m, loc, deg=0.0, node='body'):
    """Zaměřovač z tanku (zam, zamerovac, zam_opt)."""
    ref = Vector((-0.32, 0.97, 3.35))
    M = kit.T(loc) @ kit.R('Z', deg) @ kit.T(-ref)
    return m.copy(kit.lib_pick('zam', 'zamerovac', 'zam_opt'), M, node)


def wseg(m, axis, c, fixed, L, h, t, z0, name='zed'):
    """Dílec hradby se zkosenými čely a zkosenou korunou (loft po délce)."""
    ht = t / 2
    def ring(a, ins, dz):
        pts = [(-ht + ins, z0), (ht - ins, z0), (ht - ins, z0 + h - 0.25 - dz), (ht - 0.25 - ins, z0 + h - dz),
               (-ht + 0.25 + ins, z0 + h - dz), (-ht + ins, z0 + h - 0.25 - dz)]
        return [((c + a, fixed + u, zz) if axis == 'x' else (fixed + u, c + a, zz)) for u, zz in pts]
    e = L / 2
    secs = [ring(-e, 0.18, 0.28), ring(-e + 0.2, 0.0, 0.0), ring(e - 0.2, 0.0, 0.0), ring(e, 0.18, 0.28)]
    return m.plate(secs, 'body', 'pancir', seam=0.04, name=name, tri=False)


def wall(m, axis, fixed, a, b, h=1.1, t=0.7, step=2.3, z0=SLAB, nm='zed', team=False):
    """Řada pancéřových dílů hradby podél osy x (y=fixed) nebo y se zkosenými čely a pantem v každé spáře."""
    n = max(1, round(abs(b - a) / step))
    s = (b - a) / n
    for i in range(n):
        wseg(m, axis, a + s * (i + .5), fixed, s - 0.06, h, t, z0, nm)
    for i in range(n + 1):
        c = a + s * i
        p = (c, fixed - t / 2 + 0.07, z0 + h * 0.5) if axis == 'x' else (fixed - t / 2 + 0.07, c, z0 + h * 0.5)
        m.box((0.12, 0.2, 0.38) if axis == 'x' else (0.2, 0.12, 0.38), p, 'body', 'cerna', name='pant', seam=0)


def hazard(m, x0, x1, y, z, h=0.3, n=8, axis='x', face_t=0.06):
    """Výstražný pruh zluta/cerna (podél osy x na stěně y)."""
    s = (x1 - x0) / n
    for i in range(n):
        c = x0 + s * (i + .5)
        mat = 'zluta' if i % 2 == 0 else 'cerna'
        m.box((s, face_t, h), (c, y, z), 'body', mat, name='pruh', seam=0)


def pipe(m, a, b, r=0.18, mat='grafit', seg=8):
    return m.rod(a, b, r, 'body', mat, seg, name='potrubi')


def tank_hatch(m, loc, w=1.0, l=1.0, node='body'):
    blk(m, loc[0], loc[1], loc[2], w, l, 0.18, ch=0.08, name='poklop', node=node, seam=0.0)
    m.box((w * 0.5, l * 0.15, 0.06), (loc[0], loc[1], loc[2] + 0.2), node, 'cerna', name='drzadlo', seam=0)


def team_pair(m, cx, cy, z, w, l):
    """Týmová plocha na střeše."""
    m.team_panel((cx, cy, z), (w, l), 'z')


def pad(m, w, l, name='deska'):
    tile_pad(m, 0, 0, w, l, name=name)


def louvre(m, x, y, z, n=6, w=1.2, pitch=0.22, face='-y', node='body'):
    """Svislá řada černých lamel na stěně (jako větrací lamely tanku)."""
    for i in range(n):
        p = (x, y, z + i * pitch)
        strip(m, p, w, 0.08, face, 'cerna', node, 'lamela', t=0.16)


def visor(m, x0, x1, y, z, depth=0.9, h=0.7, node='body', name='kozacek'):
    """Klínový kozáček (štítek) nad okny: zkosená deska zapuštěná do šikmé stěny."""
    secs = [[(x0, y, z), (x1, y, z), (x1, y, z + h * 0.3), (x0, y, z + h * 0.3)],
            [(x0, y + depth, z - 0.05), (x1, y + depth, z - 0.05), (x1, y + depth, z + h), (x0, y + depth, z + h)]]
    return m.plate(secs, node, 'pancir', name=name, tri=True)


def drum(m, cx, cy, z0, r, h, seg=10, nz=2, cap=0.9, cap_r=0.62, mat='pancir', name='sud', node='body', rot=0.0, tri=False, seam=0.05):
    """Svislý válec/silo z fazet (seg stěn), nahoře zkosené víko (cap = výška, cap_r = poměr poloměru)."""
    secs = []
    for i in range(nz + 1):
        z = z0 + (h - cap) * i / nz
        secs.append([(cx + r * math.cos(rot + a * 2 * math.pi / seg), cy + r * math.sin(rot + a * 2 * math.pi / seg), z) for a in range(seg)])
    if cap > 0:
        rr = r * cap_r
        secs.append([(cx + rr * math.cos(rot + a * 2 * math.pi / seg), cy + rr * math.sin(rot + a * 2 * math.pi / seg), z0 + h) for a in range(seg)])
    return m.plate(secs, node, mat, seam=seam, name=name, tri=tri)


def hdrum(m, cx, cy, z, r, l, seg=10, mat='pancir', name='nadrz', axis='y', cap=0.35, seam=0.05):
    """Ležatý válec (osa y nebo x), s kónickými čely, střed (cx,cy,z)."""
    secs = []
    for t, rr in ((-l / 2, r * 0.7), (-l / 2 + cap, r), (l / 2 - cap, r), (l / 2, r * 0.7)):
        ring = []
        for a in range(seg):
            c = rr * math.cos(a * 2 * math.pi / seg + 0.2)
            s = rr * math.sin(a * 2 * math.pi / seg + 0.2)
            ring.append((cx + c, cy + t, z + s) if axis == 'y' else (cx + t, cy + c, z + s))
        secs.append(ring)
    return m.plate(secs, 'body', mat, seam=seam, name=name)


def belt(m, a, b, w=1.2, th=0.5, mat='grafit', name='pas', tri=False):
    """Šikmý dopravník od a=(x,y,z) po b (stejné x)."""
    def ring(p):
        x, y, z = p
        return [(x - w / 2, y, z - th / 2), (x + w / 2, y, z - th / 2), (x + w / 2, y, z + th / 2), (x - w / 2, y, z + th / 2)]
    return m.plate([ring(a), ring(b)], 'body', mat, name=name, seam=0.04 if mat == 'pancir' else 0, tri=tri)


def fan(m, cx, cy, z, r=1.4, node='body', n=4, mat='grafit'):
    """Ventilátor: náboj + n lopatek (u node='spin' se otáčí)."""
    m.cyl(0.28, 0.3, (cx, cy, z), 'Z', node, 'ocel', 8, name='ventilator_naboj')
    for i in range(n):
        a = i * 2 * math.pi / n
        ca, sa = math.cos(a), math.sin(a)

        def P(u, v, zz):
            return (cx + ca * u - sa * v, cy + sa * u + ca * v, zz)
        secs = [[P(0.15, -0.22, z - 0.05), P(r, -0.12, z - 0.05), P(r, 0.12, z - 0.05), P(0.15, 0.22, z - 0.05)],
                [P(0.15, -0.22, z + 0.05), P(r, -0.12, z + 0.05), P(r, 0.12, z + 0.05), P(0.15, 0.22, z + 0.05)]]
        m.plate(secs, node, mat, name='lopatka', seam=0, bevel=0)


def steps(m, x, y0, n, run, rise, w, axis='y', z0=SLAB, mat='pancir', node='body'):
    """Schody od (x,y0) po n stupních, každý stupeň roste od země (plný blok)."""
    for i in range(n):
        h = rise * (i + 1)
        m.box((w, run, h), (x, y0 + run * (i + .5), z0 + h / 2 - 0.01), node, mat, name='schod', seam=0)


def drop(m, cx, cy, z0, r=0.6, node='body', mat='optika', seg=8):
    """Modrá kapka (čepice z lofu), pata na z0."""
    prof = [(r * 0.55, 0.0), (r, 0.25 * r * 2), (r * 0.8, 0.9 * r * 2), (r * 0.4, 1.4 * r * 2), (r * 0.04, 1.9 * r * 2)]
    secs = [[(cx + rr * math.cos(a * 2 * math.pi / seg), cy + rr * math.sin(a * 2 * math.pi / seg), z0 + zz) for a in range(seg)] for rr, zz in prof]
    return m.plate(secs, node, mat, seam=0, name='kapka', bevel=0)


def rail(m, a, b, z, h=0.95, step=1.3, r=0.035):
    """Zábradlí od a=(x,y) po b ve výšce z (patky zapuštěné 3 cm)."""
    a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
    n = max(1, round((b - a).length / step))
    for i in range(n + 1):
        p = a + (b - a) * (i / n)
        m.rod((p.x, p.y, z - 0.03), (p.x, p.y, z + h), r, 'body', 'ocel', 5, 'zabradli_sloupek')
    m.rod((a.x, a.y, z + h), (b.x, b.y, z + h), r, 'body', 'ocel', 5, 'zabradli')
    m.rod((a.x, a.y, z + h * 0.5), (b.x, b.y, z + h * 0.5), r * 0.8, 'body', 'ocel', 5, 'zabradli')


def ladder(m, x, y, z0, z1, face='-y', w=0.55):
    """Žebřík na stěně; face = směr ven od stěny, (x,y) = bod na stěně."""
    d = {'-y': (0, -1), 'y': (0, 1), 'x': (1, 0), '-x': (-1, 0)}[face]
    px = (1, 0) if d[0] == 0 else (0, 1)
    off = 0.05
    for sd in (-1, 1):
        q = (x + d[0] * off + px[0] * sd * w / 2, y + d[1] * off + px[1] * sd * w / 2)
        m.rod((q[0], q[1], z0), (q[0], q[1], z1), 0.035, 'body', 'cerna', 5, 'zebrik')
    n = int((z1 - z0) / 0.32)
    for i in range(1, n):
        zz = z0 + i * 0.32
        a = (x + d[0] * off - px[0] * w / 2, y + d[1] * off - px[1] * w / 2, zz)
        b = (x + d[0] * off + px[0] * w / 2, y + d[1] * off + px[1] * w / 2, zz)
        m.rod(a, b, 0.025, 'body', 'ocel', 4, 'priecka')
    for zz in (z0 + 0.4, z1 - 0.4):
        for sd in (-1, 1):
            q = (x + px[0] * sd * w / 2, y + px[1] * sd * w / 2)
            m.rod((q[0], q[1], zz), (q[0] + d[0] * off, q[1] + d[1] * off, zz), 0.03, 'body', 'cerna', 4, 'konzola')


def buttress(m, axis, wall_c, pos, sgn, z0, h, w=0.7, out=1.0, name='pilir'):
    """Opěrný šikmý pilíř: pata dál od stěny (out), nahoře zapuštěný 5 cm do stěny. axis 'x' = stěna x=wall_c, sgn = směr ven."""
    def ring(off, zl, zh):
        c = wall_c + sgn * off
        if axis == 'x':
            return [(c, pos - w / 2, zl), (c, pos + w / 2, zl), (c, pos + w / 2, zh), (c, pos - w / 2, zh)]
        return [(pos - w / 2, c, zl), (pos + w / 2, c, zl), (pos + w / 2, c, zh), (pos - w / 2, c, zh)]
    secs = [ring(out, z0, z0 + 0.35), ring(out * 0.5, z0, z0 + h * 0.62), ring(-0.05, z0, z0 + h)]
    return m.plate(secs, 'body', 'pancir', seam=0, name=name, tri=False, bevel=0)


def rib(m, axis, wall_c, pos, sgn, z0, z1, w=0.22, out=0.12):
    """Svislá výztuha (grafit) na stěně."""
    t = out + 0.06
    c = wall_c + sgn * (out / 2 - 0.03)
    size = (t, w, z1 - z0) if axis == 'x' else (w, t, z1 - z0)
    loc = (c, pos, (z0 + z1) / 2) if axis == 'x' else (pos, c, (z0 + z1) / 2)
    return m.box(size, loc, 'body', 'grafit', name='vyztuha', seam=0)


def lamp(m, x, y, z, h=2.4, face=-1):
    """Reflektor na stožáru: stožár, rameno, hlava s tyrkysovou lištou."""
    m.cyl(0.06, h, (x, y, z + h / 2 - 0.03), 'Z', 'body', 'cerna', 6, name='lampa')
    m.box((0.5, 0.3, 0.22), (x, y + face * 0.12, z + h), 'body', 'grafit', name='lampa_hlava', seam=0)
    m.box((0.4, 0.1, 0.1), (x, y + face * 0.3, z + h), 'body', 'optika', name='lampa_svetlo', seam=0)


def pipe_run(m, a, b, r=0.12, mat='grafit', brackets=0):
    """Potrubí (rod) s objímkami."""
    a, b = Vector(a), Vector(b)
    m.rod(a, b, r, 'body', mat, 8, 'potrubi')
    for i in range(brackets):
        p = a + (b - a) * ((i + 0.5) / brackets)
        m.cyl(r * 1.4, 0.12, p, 'Z', 'body', 'cerna', 8, name='objimka', rot=Matrix.Rotation(math.pi / 2, 4, 'X') if abs((b - a).y) > abs((b - a).x) else Matrix.Rotation(math.pi / 2, 4, 'Y'))
