"""Pomůcky letounů v3 (strike, recon) v jazyce dronu a tanku: fazetované trupy s kýlem a hřbetem, křídla s lomenými hranami,
obrněné kruhové kryty dmychadel s libovolnou osou, lamely přes kryt, šikmé ploutve, nohy s patkami.
_spol.py (dron, starší letectvo) se nemění; tady jsou jen nové věci."""
import math
import bmesh
from mathutils import Vector, Matrix


def hsec(y, wb, zb, w, zs, wt, zt, x=0.0, keel=0.0, ridge=0.0):
    """Řez trupem (8 bodů): dno ±wb v zb s kýlem dolů o keel, bok ±w v zs, vrch ±wt v zt s hřbetem nahoru o ridge."""
    return [(x - wb, y, zb), (x, y, zb - keel), (x + wb, y, zb), (x + w, y, zs), (x + wt, y, zt), (x, y, zt + ridge),
            (x - wt, y, zt), (x - w, y, zs)]


def facet(o, amin=0.45, off=0.05):
    """Nerovinné fazety jako na tank_v2: velké plochy pancíře se rozdělí na trojúhelníky s vrcholem lehce ven/dovnitř."""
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


def hull(m, secs, node='body', mat='pancir', name='trup', tri=True, fac=0.0, amin=0.5):
    """Loft trupu ze seznamu řezů hsec(...); fac = výška fazet (poke) na velkých plochách."""
    o = m.plate(secs, node=node, m=mat, name=name, tri=tri)
    if fac:
        facet(o, amin, fac)
    return o


def wsec(x, y_le, y_te, zc, th, droop=0.0):
    """Řez křídlem v rovině x: šestiúhelník s ostrou lomenou náběžnou hranou (−Y) a seříznutou odtokovou hranou."""
    c = y_te - y_le
    z = zc + droop
    return [(x, y_le, z), (x, y_le + 0.2 * c, z + th / 2), (x, y_te - 0.18 * c, z + th / 2), (x, y_te, z + th * 0.12),
            (x, y_te - 0.08 * c, z - th / 2), (x, y_le + 0.3 * c, z - th / 2)]


def wing(m, sections, node='body', name='kridlo', tri=True, fac=0.0):
    """Křídlo jako loft přes řezy wsec(...) od kořene ke špičce (x roste ke špičce, nebo klesá na levé straně)."""
    o = m.plate(sections, node=node, m='pancir', name=name, tri=tri)
    if fac:
        facet(o, 0.6, fac)
    return o


def _axis_mat(axis):
    return {'Z': Matrix(), 'Y': Matrix.Rotation(math.pi / 2, 4, 'X'), 'X': Matrix.Rotation(math.pi / 2, 4, 'Y')}[axis]


def duct(m, c, r_out, r_in, h, axis='Z', seg=16, node='body', name='kryt', ch=0.12, phase=0.0):
    """Obrněný kruhový kryt dmychadla: prstenec se zkosenými vnějšími hranami (6 bodů profilu), osa Z / Y / X."""
    prof = [(r_in, -h / 2), (r_out - ch, -h / 2), (r_out, -h / 2 + ch), (r_out, h / 2 - ch), (r_out - ch, h / 2), (r_in, h / 2)]
    bm = bmesh.new()
    rings = []
    for i in range(seg):
        a = phase + 2 * math.pi * i / seg
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((r * ca, r * sa, z)) for r, z in prof])
    k = len(prof)
    for i in range(seg):
        A, B = rings[i], rings[(i + 1) % seg]
        for j in range(k):
            bm.faces.new((A[j], A[(j + 1) % k], B[(j + 1) % k], B[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(c)) @ _axis_mat(axis), verts=bm.verts)
    return m._finish(bm, name, node, 'pancir', 0.05, 0.012, False, 0.008)


def louvres(m, c, r_in, n=5, axis='Z', off=0.0, th=0.07, depth=0.16, node='body', mat='cerna', name='lamela', tilt=0.0):
    """Černé lamely napříč krytem (rovnoběžné desky, sahají až do stěny krytu). off = posun podél osy krytu."""
    cx, cy, cz = c
    gap = 2 * r_in / (n + 1)
    for i in range(n):
        d = -r_in + gap * (i + 1)
        L = 2 * math.sqrt(max(r_in * r_in - d * d, 0.01)) + 0.12
        if axis == 'Z':
            m.box((L, th, depth), (cx, cy + d, cz + off), node, mat, name=name, seam=0,
                  rot=_rot_about(tilt, (cx, cy + d, cz + off), 'X') if tilt else None)
        else:   # osa Y: lamely vodorovné (podél x), rozložené po z
            m.box((L, depth, th), (cx, cy + off, cz + d), node, mat, name=name, seam=0,
                  rot=_rot_about(tilt, (cx, cy + off, cz + d), 'X') if tilt else None)


def _rot_about(deg, piv, axis='X'):
    p = Vector(piv)
    return Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-p)


def struts(m, c, r_a, r_b, z, n=4, w=0.12, h=0.12, axis='Z', phase=0.0, node='body', mat='grafit', name='vzpera'):
    """Radiální vzpěry v krytu (od náboje r_a ke stěně r_b), osa Z nebo Y."""
    cx, cy, cz = c
    for i in range(n):
        a = phase + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        if axis == 'Z':
            p0 = Vector((cx + ca * r_a, cy + sa * r_a, cz + z))
            p1 = Vector((cx + ca * r_b, cy + sa * r_b, cz + z))
        else:
            p0 = Vector((cx + ca * r_a, cy + z, cz + sa * r_a))
            p1 = Vector((cx + ca * r_b, cy + z, cz + sa * r_b))
        m.rod(tuple(p0), tuple(p1), w, node, mat, 4, name)


def fin(m, prof, x, t, cant=0.0, node='body', name='ploutev', tri=True, inset=0.12):
    """Ploutev z bočního profilu (y, z) tloušťky t ve středu x, nakloněná o cant stupňů kolem osy Y v patě (x, z_min)."""
    zmin = min(p[1] for p in prof)
    cy = sum(p[0] for p in prof) / len(prof)
    cz = sum(p[1] for p in prof) / len(prof)
    inner = [(y, z) for y, z in prof]
    outer = [(cy + (y - cy) * (1 - inset), cz + (z - cz) * (1 - inset)) for y, z in prof]
    R = _rot_about(cant, (x, 0, zmin), 'Y')
    secs = [[tuple(R @ Vector((x - t / 2, y, z))) for y, z in inner],
            [tuple(R @ Vector((x + t / 2, y, z))) for y, z in inner]]
    o = m.plate(secs, node=node, m='pancir', name=name, tri=tri)
    return o


def leg(m, top, foot, r=0.08, pad=0.2, node='body', name='noha'):
    """Noha s patkou jako na dronu: ocelová vzpěra a grafitová patka na z = 0."""
    fx, fy = foot
    m.rod(top, (fx, fy, 0.14), r, node, 'ocel', 6, name)
    m.cyl(r * 1.5, 0.25, (fx, fy, 0.2), 'Z', node, 'grafit', 8, name=name + '_tlumic')
    m.cyl(pad, 0.12, (fx, fy, 0.06), 'Z', node, 'grafit', 8, name=name + '_pata')


def pod_box(m, x, y, z, L=2.4, w=0.6, h=0.55, n=(2, 3), node='body', name='raketnice'):
    """Obrněná raketnice: fazetovaná schránka, černé čelo a trubky raket mířící na −Y."""
    y0, y1 = y - L / 2, y + L / 2
    secs = [hsec(y0, w / 2 * 0.8, z - h / 2 + 0.05, w / 2, z, w / 2 * 0.8, z + h / 2 - 0.05, x=x),
            hsec(y0 + 0.25, w / 2 * 0.85, z - h / 2, w / 2, z, w / 2 * 0.85, z + h / 2, x=x, ridge=0.04),
            hsec(y1 - 0.4, w / 2 * 0.85, z - h / 2, w / 2, z, w / 2 * 0.85, z + h / 2, x=x, ridge=0.04),
            hsec(y1, w / 2 * 0.45, z - h / 4, w / 2 * 0.6, z, w / 2 * 0.45, z + h / 4, x=x)]
    m.plate(secs, node=node, m='pancir', name=name, tri=True)
    cols, rows = n
    for i in range(cols):
        for j in range(rows):
            px = x + (i - (cols - 1) / 2) * (w * 0.8 / cols)
            pz = z + (j - (rows - 1) / 2) * (h * 0.75 / rows)
            m.cyl(min(w / cols, h / rows) * 0.32, 0.2, (px, y0 + 0.05, pz), 'Y', node, 'cerna', 8, name=name + '_trubka')


def slit(m, a, b, w=0.06, t=0.05, node='body', name='optika'):
    """Úzká tyrkysová štěrbina (optika) mezi body a, b (krabička podél úsečky)."""
    a, b = Vector(a), Vector(b)
    d = b - a
    q = d.to_track_quat('Y', 'Z').to_matrix().to_4x4()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ q @ Matrix.Diagonal((w, d.length, t, 1)), verts=bm.verts)
    return m._finish(bm, name, node, 'optika', 0, 0, False, 0)


def sensor_head(m, c, r, node='body'):
    """Velká senzorová koule: fazetovaná grafitová koule, ocelový prstenec nahoře, zapuštěná široká tyrkysová čočka na −Y
    a malá čočka dálkoměru vedle ní."""
    import _spol as S
    x, y, z = c
    S.ball(m, c, r, node, 'grafit', 'senzor', 1)
    m.cyl(r * 0.8, 0.08, (x, y, z + r * 0.78), 'Z', node, 'ocel', 10, name='senzor_krouzek')
    m.box((r * 0.95, r * 0.3, r * 0.42), (x, y - r * 0.82, z + r * 0.05), node, 'optika', name='cocka', seam=0)
    m.box((r * 0.3, r * 0.3, r * 0.22), (x + r * 0.45, y - r * 0.72, z - r * 0.42), node, 'optika', name='cocka_dalkomer', seam=0)
