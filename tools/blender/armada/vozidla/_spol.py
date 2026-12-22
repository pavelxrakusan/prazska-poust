"""Společné pomůcky pásových vozidel (tank, apc, arty, aav). Kit se needituje, vlastní věci jsou tady."""
import math
from mathutils import Vector, Matrix


def sec(y, wb, w, wt, zb, zs, zt, dx=0.0, zs0=None):
    """Řez trupem (6 nebo 8 bodů): dno wb, bok w ve výšce zs, vrch wt ve výšce zt. zs0 = dolní lom boku."""
    if zs0 is None:
        return [(dx - wb, y, zb), (dx + wb, y, zb), (dx + w, y, zs), (dx + wt, y, zt), (dx - wt, y, zt), (dx - w, y, zs)]
    wl = (wb + w) / 2
    return [(dx - wb, y, zb), (dx + wb, y, zb), (dx + wl, y, zs0), (dx + w, y, zs), (dx + wt, y, zt), (dx - wt, y, zt),
            (dx - w, y, zs), (dx - wl, y, zs0)]


def deck(m, x0, x1, y0, y1, z, t=0.1, side=1, nose=0.5, name='blatnik', tail=0.2):
    """Blatník/paluba nad pásem se šikmou přídí a zádí. x0..x1 absolutně, side = ±1."""
    a, b = x0 * side, x1 * side
    secs = [
        [(a, y0, z - t - 0.12), (b, y0, z - t - 0.12), (b, y0, z - 0.06), (a, y0, z - 0.02)],
        [(a, y0 + nose, z - t), (b, y0 + nose, z - t), (b, y0 + nose, z), (a, y0 + nose, z)],
        [(a, y1 - tail, z - t), (b, y1 - tail, z - t), (b, y1 - tail, z), (a, y1 - tail, z)],
        [(a, y1, z - t - 0.05), (b, y1, z - t - 0.05), (b, y1, z - 0.04), (a, y1, z - 0.04)],
    ]
    return m.plate(secs, 'body', 'pancir', name=name, tri=False)


def rot_about(deg, piv, axis='X'):
    """Matice otočení o deg stupňů kolem osy axis procházející bodem piv (4x4, světové souřadnice)."""
    return (Matrix.Translation(Vector(piv)) @ Matrix.Rotation(math.radians(deg), 4, axis)
            @ Matrix.Translation(-Vector(piv)))


def rbox(m, R, size, loc, node='head', mat='pancir', name='box', taper=(0, 0), shift=(0, 0), ch=0.0, seam=0.05, tri=False):
    """Kvádr otočený maticí R (kolem libovolného bodu, viz rot_about)."""
    return m.box(size, loc, node, mat, taper=taper, shift=shift, ch=ch, name=name, seam=seam, rot=R, tri=tri)


def rcyl(m, R, r, h, loc, axis='Y', node='head', mat='cerna', seg=10, name='val'):
    """Válec otočený kolem bodu: poloha se otočí R, orientace jen rotační částí R."""
    p = R @ Vector(loc)
    return m.cyl(r, h, p, axis, node, mat, seg, name=name, rot=R.to_3x3().to_4x4())


def facet(o, amin=0.45, off=0.05):
    """Nerovinné fazety jako na tank_v2: velké plochy se rozdělí na trojúhelníky s vrcholem posunutým o off ven/dovnitř."""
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


def rplate(m, R, secs, piv, node='head', facet_amin=None, off=0.05, **kw):
    """Plát (loft) v souřadnicích relativních k piv, pak otočený maticí R (viz rot_about)."""
    pv = Vector(piv)
    ns = [[tuple(R @ (Vector(p) + pv)) for p in s] for s in secs]
    kw.setdefault('tri', False)
    o = m.plate(ns, node, **kw)
    if facet_amin:
        facet(o, facet_amin, off)
    return o


def hinges(m, x, y0, y1, z_top, sd, n, per=2):
    """Černé panty na vnější straně horní hrany každého štítu (štít je tlustý 0,23 m)."""
    L = (y1 - y0) / n
    for i in range(n):
        for j in range(per):
            yy = y0 + L * (i + 0.5) + ((j - (per - 1) / 2) * 0.5 * L if per > 1 else 0)
            m.box((0.08, 0.14, 0.24), ((x + 0.115 + 0.02) * sd, yy, z_top - 0.03), 'body', 'cerna', name='pant', seam=0)
