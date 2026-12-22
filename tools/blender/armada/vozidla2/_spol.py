"""Společné pomůcky kolových vozidel (skupina vozidla2): lofty trupu, blatníky, kola s dezénem, nápravy a pérování,
kužely, RWS z dílů tanku. Ve stejném jazyce jako kit.py (pískové pláty se spárami, grafit, tyrkysová optika, červený tým)."""
import math, bmesh, bpy
from mathutils import Vector, Matrix


def _noise(i, j, s):
    """Deterministický pseudošum (−1..1) pro lehké vlnění ploch, aby pláty byly fazetované jako na tank_v2."""
    v = math.sin(i * 12.9898 + j * 78.233 + s * 37.719) * 43758.5453
    return (v - math.floor(v)) * 2 - 1


def sec(y, bw, zb, mw, zm, tw, zt):
    """Šestibodový řez trupu (poloviny šířek): dno, bok ve středu výšky, horní hrana."""
    return [(-bw, y, zb), (bw, y, zb), (mw, y, zm), (tw, y, zt), (-tw, y, zt), (-mw, y, zm)]


def hull(k, m, rows, jit=0.0, seed=1, node='body', name='trup', mat='pancir', tri=True, seam=0.05, cap=True, dx=0.0):
    """Trup jako loft: rows = [(y, bw, zb, mw, zm, tw, zt), ...] (od přídě −y k zádi). jit = lehké vlnění vrcholů."""
    secs = [sec(*r) for r in rows]
    if jit:
        out = []
        for i, s in enumerate(secs):
            out.append([(x + (_noise(i, j, seed) * jit * 0.5 if 0 < i < len(secs) - 1 else 0), y,
                         z + (_noise(i, j + 9, seed) * jit if 0 < i < len(secs) - 1 else 0)) for j, (x, y, z) in enumerate(s)])
        secs = out
    if dx:
        secs = [[(x + dx, y, z) for x, y, z in s] for s in secs]
    return m.plate(secs, node, mat, seam=seam, name=name, tri=tri, cap=cap)


def fender(m, x0, x1, y, zc, R, t=0.07, a0=-14, a1=194, n=9, node='body', name='blatnik', mat='pancir', lift=0.0, ridge=0.06):
    """Blatník nad kolem jako jeden zkosený fazetovaný plát: oblouk se třemi řezy po šířce (okraje nižší, hřeben uprostřed),
    mírně vlněné vrcholy. x0..x1 šířka, střed kola (y, zc), vnější poloměr R, tloušťka t."""
    arc = []
    for i in range(n):
        a = math.radians(a0 + (a1 - a0) * i / (n - 1))
        arc.append((math.cos(a), math.sin(a)))
    def ring(x, dr, sd):
        o = [(x, y + (R + t + dr + _noise(i, sd, 3) * 0.018) * c, zc + (R + t + dr + _noise(i, sd, 4) * 0.018) * s + lift) for i, (c, s) in enumerate(arc)]
        n_ = [(x, y + (R + dr * 0.3) * c, zc + (R + dr * 0.3) * s + lift) for c, s in reversed(arc)]
        return o + n_
    xm = (x0 + x1) / 2
    return m.plate([ring(x0, -0.03, 1), ring(xm, ridge, 2), ring(x1, -0.03, 3)], node, mat, seam=0.02, name=name, tri=True, bevel=0.006)


def cone(m, a, b, r1, r2, node='body', mat='grafit', seg=8, name='kuzel'):
    a, b = Vector(a), Vector(b)
    d = b - a
    q = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=d.length)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ q, verts=bm.verts)
    return m._finish(bm, name, node, mat, 0, 0, False, 0)


def wheel2(k, m, loc, r=0.6, w=0.5, node='body', lugs=18):
    """Kolo: grafitová pneumatika (20 segmentů) s výrazným dezénem po obvodu (bloky), černá boční stěna, malý pískový disk (~0,5 r)
    v ocelovém lemu, náboj a šrouby. Celkový poloměr r, šířka w."""
    x, y, z = loc
    s = 1 if x > 0 else -1
    m.cyl(r - 0.04, w, (x, y, z), 'X', node, 'grafit', 20, name='kolo')
    m.cyl(r * 0.9, w * 0.14, (x + s * w * 0.46, y, z), 'X', node, 'cerna', 20, name='kolo_bok')
    m.cyl(r * 0.6, w * 0.12, (x + s * w * 0.5, y, z), 'X', node, 'ocel', 16, name='kolo_lem')
    m.cyl(r * 0.5, w * 0.12, (x + s * w * 0.54, y, z), 'X', node, 'pancir', 12, name='kolo_disk')
    m.cyl(r * 0.2, w * 0.2, (x + s * w * 0.6, y, z), 'X', node, 'ocel', 8, name='kolo_naboj')
    for i in range(5):
        a = i * 2 * math.pi / 5
        m.cyl(0.028, 0.05, (x + s * w * 0.6, y + math.cos(a) * r * 0.34, z + math.sin(a) * r * 0.34), 'X', node, 'ocel', 6, name='sroub')
    chord = 2 * math.pi * r / lugs * 0.55
    for i in range(lugs):
        a = 360.0 * i / lugs
        ang = math.radians(a)
        p = (x, y + math.cos(ang) * (r - 0.02), z + math.sin(ang) * (r - 0.02))
        m.box((w * 0.97, chord, 0.075), p, node, 'cerna', name='dezen', seam=0, rot=_lugrot(k, a, p))


def _lugrot(k, a, p):
    return k.R('X', a - 90, c=p)


def window(k, m, c, w, h, n=2, deg=0.0, ax='y', node='body', fr=0.05):
    """Okno kabiny: zapuštěné tyrkysové průzory (n polí) v grafitovém rámu se sloupky. ax = 'y' (čelo/záď, deg = sklon kolem X)
    nebo 'x' (boky). c = střed okna ve rovině povrchu. Rám je tlustší (0,06) než pole (0,03), takže pole jsou zapuštěná."""
    cx, cy, cz = c
    parts = []   # (u, v, bw, bh, mat, tloušťka)
    parts.append((0, h / 2 + fr / 2, w + 2 * fr, fr, 'grafit', 0.07))
    parts.append((0, -h / 2 - fr / 2, w + 2 * fr, fr, 'grafit', 0.07))
    pw = (w - fr * (n - 1)) / n
    for i in range(n + 1):
        u = -w / 2 + i * (pw + fr) - fr / 2 if 0 < i < n else (-w / 2 - fr / 2 if i == 0 else w / 2 + fr / 2)
        parts.append((u, 0, fr, h, 'grafit', 0.07))
    for i in range(n):
        u = -w / 2 + pw / 2 + i * (pw + fr)
        parts.append((u, 0, pw, h, 'optika', 0.03))
    rot = k.R('X', deg, c=tuple(c)) if deg else None
    for u, v, bw, bh, mt, t in parts:
        if ax == 'y':
            m.box((bw, t, bh), (cx + u, cy, cz + v), node, mt, name='okno_' + mt, seam=0, rot=rot)
        else:
            m.box((t, bw, bh), (cx, cy + u, cz + v), node, mt, name='okno_' + mt, seam=0)


def axle(m, y, x, z, node='body', r=0.07, diff=0.26):
    """Tuhá náprava: ocelová hřídel mezi koly, diferenciál uprostřed, rám a výztuha."""
    m.rod((-x, y, z), (x, y, z), r, node, 'ocel', 8, name='naprava')
    m.cyl(diff, 0.45, (0, y, z), 'Y', node, 'grafit', 12, name='diferencial')
    m.cyl(diff * 0.55, 0.5, (0, y, z), 'Y', node, 'ocel', 8, name='diferencial_s')


def suspension(m, x_hub, x_in, y, z_hub, z_frame, node='body', side=1, coil=True):
    """Lichoběžníky a tlumič s pružinou na jedné straně nápravy (side = ±1; x_hub/x_in kladné)."""
    xh, xi = side * x_hub, side * x_in
    m.rod((xi, y - 0.35, z_hub - 0.12), (xh, y, z_hub - 0.1), 0.045, node, 'grafit', 6, name='rameno_d')
    m.rod((xi, y + 0.35, z_hub - 0.12), (xh, y, z_hub - 0.1), 0.045, node, 'grafit', 6, name='rameno_d2')
    m.rod((xi, y, z_frame - 0.05), (xh, y, z_hub + 0.15), 0.045, node, 'grafit', 6, name='rameno_h')
    if coil:
        top = (xi + side * 0.05, y, z_frame + 0.1)
        bot = (xh - side * 0.12, y, z_hub - 0.02)
        m.rod(top, bot, 0.035, node, 'ocel', 6, name='tlumic')
        a, b = Vector(top), Vector(bot)
        cone(m, a * 0.35 + b * 0.65, a * 0.8 + b * 0.2, 0.075, 0.075, node, 'cerna', 8, name='pruzina')


def team_stripe(m, loc, size, normal, node='body'):
    return m.team_panel(loc, size, normal, node)


def front_lights(m, y, x=0.55, z=0.8, s=0.26, node='body'):
    for sx in (-1, 1):
        m.light((sx * x, y, z), node, s)


def rws(k, m, target, scale=1.25, node='head'):
    """Věžička RWS s kulometem z dílů tanku (rws, rws_telo, kulomet) s patou na target; vrací polohu ústí."""
    objs = k.lib_pick('rws', 'rws_telo', 'kulomet')
    c = Vector((0.32, 1.75, 3.38))
    M = k.T(target) @ k.S(scale) @ k.T(-c)
    m.copy(objs, M, node)
    mz = M @ Vector((0.32, 0.40, 3.75))
    return mz


def hinge_row(m, x, y0, y1, z, n, node='body', side=1):
    """Řada černých pantů/zámků na boku (jako na štítech tanku)."""
    for i in range(n):
        y = y0 + (y1 - y0) * (i + 0.5) / n
        m.box((0.05, 0.1, 0.14), (x + side * 0.015, y, z), node, 'cerna', name='pant', seam=0)


def beam(m, a, b, w1, h1, w2=None, h2=None, node='body', mat='pancir', name='nosnik', ch=0.28, seam=0.04, tri=False, caps=True):
    """Zkosený nosník (rameno, výložník) z bodu a do b; w, h = poloviny šířky a výšky průřezu na obou koncích.
    Průřez je osmiúhelník (zkosené hrany), 'nahoru' je v rovině kolmé na směr, nejblíž ose Z."""
    a, b = Vector(a), Vector(b)
    w2 = w1 if w2 is None else w2
    h2 = h1 if h2 is None else h2
    d = (b - a).normalized()
    ex = d.cross(Vector((0, 0, 1)))
    if ex.length < 1e-4:
        ex = Vector((1, 0, 0))
    ex.normalize()
    u = ex.cross(d).normalized()

    def ring(p, w, h):
        c = ch * min(w, h)
        pts = [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]
        return [tuple(p + ex * x + u * z) for x, z in pts]
    return m.plate([ring(a, w1, h1), ring(b, w2, h2)], node, mat, seam=seam, name=name, tri=tri, cap=caps)


def crate(m, c, size, node='body', team_side=0, lid=True, name='bedna'):
    """Bedna s nářadím: pískový zkosený box, černé panty a lamely, volitelně týmový pruh na boku (team_side = ±1 pro osu x)."""
    x, y, z = c
    sx, sy, sz = size
    m.box(size, c, node, 'pancir', name=name, ch=0.05, taper=(0.06, 0.06), seam=0.04)
    for dy in (-0.3, 0.3):
        if abs(dy) < sy / 2 - 0.1:
            m.box((sx * 0.9, 0.06, 0.05), (x, y + dy * sy / 0.9 * 0.5 * 0.9, z + sz / 2 + 0.01), node, 'cerna', name='zamek', seam=0)
    if team_side:
        m.team_panel((x + team_side * (sx / 2 + 0.005), y, z + sz * 0.1), (sy * 0.6, sz * 0.3), 'x', node)


def tpanel(m, loc, size, normal='z', node='body', depth=0.1):
    """Týmová deska zapuštěná do nosného dílu (tloušťka depth, střed loc leží těsně pod povrchem, takže plochy se protínají)."""
    sx, sy = size
    dims = {'x': (depth, sx, sy), '-x': (depth, sx, sy), 'y': (sx, depth, sy), '-y': (sx, depth, sy), 'z': (sx, sy, depth)}[normal]
    return m.box(dims, loc, node, 'team', name='team', seam=0)


def bolts(m, a, b, n, axis='Z', r=0.028, h=0.07, node='body', mat='ocel'):
    """Řada šroubů/nýtů mezi body a, b (osa válce axis); h je výška hlavy, střed leží na povrchu, takže plochy se protínají."""
    a, b = Vector(a), Vector(b)
    for i in range(n):
        p = a + (b - a) * ((i + 0.5) / n)
        m.cyl(r, h, tuple(p), axis, node, mat, 6, name='sroub')


def skirt(k, m, sx, y0, y1, z_top, h=0.4, n=2, x=1.13):
    """Boční štíty s panty z dílů tanku na boku trupu (sx = ±1)."""
    m.side_shields(sx * x, y0, y1, z_top, h, sx, 'body', n)
