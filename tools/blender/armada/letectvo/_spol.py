"""Společné pomůcky letectva (vrtulníky, letouny, dron): lofty trupů, desky z půdorysu a profilu, rotory, kryty."""
import math
import bmesh
from mathutils import Vector


def ring(y, hw, zb, zt, ch=0.25, x=0.0, split=False):
    """Zkosený obdélníkový řez trupu (8 bodů, se split=True 12 bodů: stěny rozdělené na menší panely) v rovině y."""
    ch = min(ch, hw * 0.9, (zt - zb) * 0.45)
    if split:
        zm = (zb + zt) / 2
        return [(x - hw + ch, y, zb), (x, y, zb), (x + hw - ch, y, zb), (x + hw, y, zb + ch), (x + hw, y, zm), (x + hw, y, zt - ch),
                (x + hw - ch, y, zt), (x, y, zt), (x - hw + ch, y, zt), (x - hw, y, zt - ch), (x - hw, y, zm), (x - hw, y, zb + ch)]
    return [(x - hw + ch, y, zb), (x + hw - ch, y, zb), (x + hw, y, zb + ch), (x + hw, y, zt - ch),
            (x + hw - ch, y, zt), (x - hw + ch, y, zt), (x - hw, y, zt - ch), (x - hw, y, zb + ch)]


def refine(spec, maxlen=1.0):
    """Vloží mezi řezy další (lineární interpolace), aby pláty nebyly delší než maxlen."""
    sp = [tuple(s) + (0.0,) * (6 - len(s)) for s in spec]
    out = [sp[0]]
    for a, b in zip(sp, sp[1:]):
        n = max(1, int(math.ceil(abs(b[0] - a[0]) / maxlen)))
        for i in range(1, n + 1):
            t = i / n
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(6)))
    return out


def fus(m, spec, node='body', mat='pancir', name='trup', tri=False, seam=0.05, maxlen=0.0, split=False):
    """Trup / gondola z řezů (y, hw, zb, zt, ch, x); maxlen = jemnější dělení na pláty, split = 12bodové řezy."""
    sp = refine(spec, maxlen) if maxlen else spec
    return m.plate([ring(*s, split=split) for s in sp], node=node, m=mat, name=name, tri=tri, seam=seam)


def frames(m, spec, which, r=0.025, off=0.012, node='body', mat='cerna', along=True):
    """Rámy kokpitu: tyčky po obvodu vybraných řezů (indexy which) a podélná tyč po hřbetu; těsně nad sklem."""
    pts = []
    for s in spec:
        y, hw, zb, zt, ch = s[:5]
        x = s[5] if len(s) > 5 else 0.0
        pts.append(ring(y, hw + off, zb - off, zt + off, ch, x))
    for i in (which if which else range(1, len(pts) - 1, 2)):
        if i >= len(pts):
            continue
        p = pts[i]
        for a, b in zip(p[1:], p[2:] + [p[0]]):
            if abs(a[2] - b[2]) < 1e-6 and a[2] < spec[i][2] + 0.05:
                continue
            m.rod(a, b, r, node, mat, 4, 'ram')
    if along:
        for a, b in zip(pts, pts[1:]):
            m.rod(a[4], b[4], r, node, mat, 4, 'ram_hrbet')


def hatch(m, x, y, z, r=0.3, node='body'):
    """Poklop: nízký pancířový válec zapuštěný do plochy a ocelové madlo."""
    m.cyl(r, 0.12, (x, y, z), 'Z', node, 'pancir', 8, name='poklop')
    m.cyl(r * 0.22, 0.05, (x, y, z + 0.07), 'Z', node, 'ocel', 6, name='poklop_madlo')


def flares(m, x, y, z, n=4, node='body', along='x'):
    """Výmetnice klamných cílů: grafitová lišta a řada černých trubek (zapuštěná do povrchu)."""
    gap = 0.17
    L = n * gap + 0.1
    m.box((L, 0.22, 0.14) if along == 'x' else (0.22, L, 0.14), (x, y, z), node, 'grafit', name='vymetnice', seam=0)
    for i in range(n):
        o = (i - (n - 1) / 2) * gap
        m.cyl(0.055, 0.2, (x + (o if along == 'x' else 0), y + (o if along != 'x' else 0), z + 0.1), 'Z', node, 'cerna', 6, name='vymetnice_t')


def sensor(m, c, r, node='body', ahead=-1):
    """Senzorová hlavice: kulička, objímka a tyrkysová čočka na −Y."""
    x, y, z = c
    ball(m, c, r, node, 'grafit', 'senzor', 1)
    m.cyl(r * 0.85, 0.07, (x, y, z + r * 0.8), 'Z', node, 'ocel', 8, name='senzor_krouzek')
    m.box((r * 0.9, 0.05, r * 0.6), (x, y - r * 0.93, z), node, 'optika', name='cocka', seam=0)


def _shrink(poly, k):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    return [(cx + (p[0] - cx) * k, cy + (p[1] - cy) * k) for p in poly]


def hslab(m, poly, z0, z1, inset=0.1, node='body', mat='pancir', name='kridlo', seam=0.05, tri=False):
    """Deska z půdorysu (x, y) mezi z0 a z1, horní plocha zmenšená (zkosené boky)."""
    top = _shrink(poly, 1 - inset)
    return m.plate([[(x, y, z0) for x, y in poly], [(x, y, z1) for x, y in top]], node=node, m=mat, name=name, seam=seam, tri=tri)


def vslab(m, poly, x0, x1, inset=0.1, node='body', mat='pancir', name='ploutev', seam=0.05, tri=False):
    """Deska z bočního profilu (y, z) mezi x0 a x1 (ploutve, pylony), x1 strana zmenšená."""
    top = _shrink(poly, 1 - inset)
    return m.plate([[(x0, y, z) for y, z in poly], [(x1, y, z) for y, z in top]], node=node, m=mat, name=name, seam=seam, tri=tri)


def mir(poly):
    return [(-x, y) for x, y in reversed(poly)]


def blade(m, node, c, u, v, r0, r1, ch0, ch1, th=0.06, mat='grafit', name='list'):
    c, u, v = Vector(c), Vector(u), Vector(v)
    w = u.cross(v)
    secs = []
    for r, ch in ((r0, ch0), (r1, ch1)):
        p = c + u * r
        secs.append([p - v * ch / 2 + w * th / 2, p + v * ch / 2 + w * th / 2, p + v * ch / 2 - w * th / 2, p - v * ch / 2 - w * th / 2])
    return m.plate([[tuple(q) for q in s] for s in secs], node=node, m=mat, name=name, seam=0, bevel=0)


def rotor(m, node, c, axis, n, r0, r1, chord, hub=0.3, hub_len=0.3, tip=0.9, phase=0.0, th=0.06):
    """Rotor celý pod uzlem `node`: náboj (válec v ose), n plochých listů, červené špičky (team). axis Z/X/Y."""
    c = Vector(c)
    m.cyl(hub, hub_len, c, axis, node, 'grafit', 10, name='naboj_r')
    m.cyl(hub * 0.55, hub_len * 1.25, c, axis, node, 'ocel', 8, name='naboj_r2')
    for i in range(n):
        a = phase + i * 2 * math.pi / n
        ca, sa = math.cos(a), math.sin(a)
        if axis == 'Z':
            u, v = (ca, sa, 0), (-sa, ca, 0)
        elif axis == 'X':
            u, v = (0, ca, sa), (0, -sa, ca)
        else:
            u, v = (ca, 0, sa), (-sa, 0, ca)
        blade(m, node, c, u, v, r0, r1 - tip, chord, chord * 0.85, th, 'grafit', 'list')
        blade(m, node, c, u, v, r1 - tip - 0.02, r1, chord * 0.85, chord * 0.75, th * 1.1, 'team', 'list_tip')


def pod(m, x, y, z, L=2.2, r=0.3, node='body', name='raketnice'):
    """Raketnice: pancířový válec s černou čelní deskou a zkoseným nosem, ústí na −Y."""
    m.cyl(r, L, (x, y, z), 'Y', node, 'pancir', 8, name=name)
    m.cyl(r * 0.8, 0.12, (x, y - L / 2 - 0.05, z), 'Y', node, 'cerna', 8, name=name + '_celo')
    m.cyl(r * 0.85, 0.4, (x, y + L / 2 + 0.2, z), 'Y', node, 'grafit', 8, r2=r * 0.4, name=name + '_zad')


def tube(m, c, r_out, r_in, h, seg=16, node='body', mat='pancir', name='kryt', seam=0.05):
    """Kruhový kryt rotoru (trubice) kolem svislé osy ve středu c."""
    cx, cy, cz = c
    bm = bmesh.new()
    vs = {}
    for k, (r, z) in {'ob': (r_out, cz - h / 2), 'ot': (r_out, cz + h / 2), 'ib': (r_in, cz - h / 2), 'it': (r_in, cz + h / 2)}.items():
        vs[k] = [bm.verts.new((cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((vs['ob'][i], vs['ob'][j], vs['ot'][j], vs['ot'][i]))
        bm.faces.new((vs['ib'][j], vs['ib'][i], vs['it'][i], vs['it'][j]))
        bm.faces.new((vs['ot'][i], vs['ot'][j], vs['it'][j], vs['it'][i]))
        bm.faces.new((vs['ob'][j], vs['ob'][i], vs['ib'][i], vs['ib'][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return m._finish(bm, name, node, mat, seam, 0.012, False, 0.008)


def ball(m, c, r, node='body', mat='grafit', name='koule', sub=1):
    """Fazetovaná koule (senzor)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    bmesh.ops.translate(bm, vec=Vector(c), verts=bm.verts)
    return m._finish(bm, name, node, mat, 0, 0, False, 0)


def canopy(m, spec, node='body', mat='pancir'):
    """Kokpit: pancířový fazetovaný plášť s rámy a jen úzkými tyrkysovými tabulemi (boční štěrbiny a pruh na hřbetu)."""
    fus(m, spec, node, mat, 'kabina_telo')
    a, b = spec[1], spec[-2]
    ym = (a[0] + b[0]) / 2
    L = abs(b[0] - a[0]) * 0.7
    hw = (a[1] + b[1]) / 2
    zt = (a[3] + b[3]) / 2
    ch = min(0.25, (a[4] + b[4]) / 2)
    m.box((min(hw, 0.6) * 1.0, L, 0.06), (0, ym, zt + 0.0), node, 'optika', name='tabule_hrbet', seam=0)
    for sx in (-1, 1):
        m.box((0.06, L * 0.95, 0.16), (sx * (hw - ch * 0.5), ym, zt - ch * 0.5), node, 'optika', name='tabule_bok', seam=0)
    # čelní tabule na sklonu před první střední řezem
    y0, y1 = spec[0][0], spec[1][0]
    m.box((min(hw, 0.5) * 0.7, abs(y1 - y0) * 0.5, 0.05), (0, (y0 + y1) / 2, (spec[0][3] + spec[1][3]) / 2), node, 'optika', name='tabule_celo', seam=0)


def dvirka_h(m, x, y, z, w=0.5, l=0.7, rot=14, node='body', raise_=0.03):
    """Vsazený krycí panel na vodorovné ploše: pootočený a zkosený obrys, 3 cm nad povrchem, se spárou."""
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    q = [(-w / 2, -l / 2), (w / 2, -l / 2 + 0.07 * l), (w / 2 - 0.1 * w, l / 2), (-w / 2, l / 2 - 0.05 * l)]
    poly = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in q]
    return hslab(m, poly, z - 0.1, z + raise_, 0.25, node=node, name='dvirka', seam=0, bevel=0) if False else hslab(m, poly, z - 0.1, z + raise_, 0.25, node=node, name='dvirka', seam=0)


def dvirka_v(m, side, x, y, z, w=0.7, h=0.6, rot=12, node='body', raise_=0.03):
    """Vsazený krycí panel na svislé boční stěně (x = poloha stěny, side = ±1): pootočený zkosený obrys."""
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    q = [(-w / 2, -h / 2), (w / 2, -h / 2 + 0.08 * h), (w / 2 - 0.1 * w, h / 2), (-w / 2, h / 2 - 0.06 * h)]
    poly = [(y + px * ca - py * sa, z + px * sa + py * ca) for px, py in q]
    xa, xb = x - side * 0.1, x + side * raise_
    return vslab(m, poly, xa, xb, 0.25, node=node, name='dvirka', seam=0)
