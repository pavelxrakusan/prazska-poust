"""Doplňkové díly skupiny G4 (moderní stavby): pásy oken kolem prstenců, plášťové válce, stavba z rámců.
Používá jen kit.py (READ-ONLY). Konvence jako kit: (u, y, v), prstenec v (u, v)."""
import math

import numpy as np

import kit
from kit import Frame, ngon, ring_pos, rect


def out_edges(ring):
    """[(p, q, n_ven)] pro prstenec s kladnou plochou (vnitřek vlevo od p → q, ven = doprava)."""
    r = ring_pos(ring)
    out = []
    for i in range(len(r)):
        p, q = np.array(r[i]), np.array(r[(i + 1) % len(r)])
        d = q - p
        L = float(np.hypot(*d)) or 1.0
        out.append((p, q, np.array([d[1], -d[0]]) / L))
    return out


def band(G, ring, ya, yb, m, off=0.06, skip=None):
    """Souvislý pás (okna, plech) kolem prstence mírně před líc zdi, výška ya..yb. skip(i) = vynechá hranu."""
    for i, (p, q, n) in enumerate(out_edges(ring)):
        if skip and skip(i):
            continue
        a, b = p + n * off, q + n * off
        G.poly([(b[0], ya, b[1]), (a[0], ya, a[1]), (a[0], yb, a[1]), (b[0], yb, b[1])], m)


def cells(G, ring, y0, floors, fh, pitch, win_h, m='sklo', off=0.06, w_frac=0.62, skip=None, y_off=None, mullion=None):
    """Okna po patrech (lod0): na každé hraně buňky po pitch m, okno w_frac z buňky, výška win_h, patro fh."""
    if G.lod >= 1:
        return
    yo = (fh - win_h) * 0.5 if y_off is None else y_off
    for i, (p, q, n) in enumerate(out_edges(ring)):
        if skip and skip(i):
            continue
        d = q - p
        L = float(np.hypot(*d))
        k = int(L / pitch)
        if k < 1:
            continue
        t = d / L
        s0 = (L - k * pitch) / 2
        for f in range(floors):
            ya = y0 + f * fh + yo
            for j in range(k):
                c = p + t * (s0 + (j + 0.5) * pitch) + n * off
                a, b = c - t * pitch * w_frac / 2, c + t * pitch * w_frac / 2
                G.poly([(b[0], ya, b[1]), (a[0], ya, a[1]), (a[0], ya + win_h, a[1]), (b[0], ya + win_h, b[1])], m)


def floor_lines(G, ring, y0, y1, fh, m='beton_tmavy', h=0.35, d=0.12):
    """Vodorovné římsové pásy mezi patry (lod0)."""
    if G.lod >= 1:
        return
    y = y0 + fh
    while y < y1 - 0.2:
        band(G, ring, y - h / 2, y + h / 2, m, off=d)
        y += fh


def frame_at(c, deg, y=0.0):
    return Frame.axis(c, deg, y)


def oct_ring(L, W, ch, c=(0.0, 0.0)):
    """Podlouhlý osmiúhelník (kabiny, uzly)."""
    u, v = L / 2, W / 2
    return [(c[0] - u + ch, c[1] - v), (c[0] + u - ch, c[1] - v), (c[0] + u, c[1] - v + ch), (c[0] + u, c[1] + v - ch),
            (c[0] + u - ch, c[1] + v), (c[0] - u + ch, c[1] + v), (c[0] - u, c[1] + v - ch), (c[0] - u, c[1] - v + ch)]


def scale_ring(ring, k, c=(0.0, 0.0)):
    return [(c[0] + (p[0] - c[0]) * k, c[1] + (p[1] - c[1]) * k) for p in ring]


def box_between(G, a, b, w, h, m):
    """Vodorovný trám mezi body a, b (3D, výška z a), příčný řez w × h (lávky, nosníky, nástupní mosty)."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    L = float(np.hypot(b[0] - a[0], b[2] - a[2]))
    if L < 0.05:
        return
    ang = math.degrees(math.atan2(b[2] - a[2], b[0] - a[0]))
    with G.at(Frame.axis((a[0], a[2]), ang, 0.0)):
        G.box((L / 2, a[1], 0.0), (L, h, w), m)


def flat(G, ring, y, m):
    """Vodorovná plocha nad prstencem (normála nahoru)."""
    r = ring_pos(ring)
    G.poly([(p[0], y, p[1]) for p in r[::-1]], m)


def poly_out(G, pts, m, inside):
    """Mnohoúhelník s normálou od bodu inside pryč (konvexní tělesa složená po plochách)."""
    P = np.asarray(pts, float)
    n = np.zeros(3)
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        n += np.array([(a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1])])
    if float(n @ (P.mean(0) - np.asarray(inside, float))) < 0:
        P = P[::-1]
    G.poly(P.tolist(), m)


def tube3d(G, secs, m, seg=8, rot=0.0, cap=True):
    """Vodorovné těleso podél osy u z průřezů secs = [(u, rv, ry, yc)…] (elipsa v (v, y) se středem yc), pro trupy, tubusy.
    Normály ven."""
    rings = []
    for u, rv, ry, yc in secs:
        rings.append([(u, yc + ry * math.sin(rot + 2 * math.pi * i / seg), rv * math.cos(rot + 2 * math.pi * i / seg))
                      for i in range(seg)])
    for j in range(len(secs) - 1):
        cen = ((secs[j][0] + secs[j + 1][0]) / 2, (secs[j][3] + secs[j + 1][3]) / 2, 0.0)
        for i in range(seg):
            k = (i + 1) % seg
            poly_out(G, [rings[j][i], rings[j][k], rings[j + 1][k], rings[j + 1][i]], m, cen)
    if cap:
        for j, sgn in ((0, 1), (len(secs) - 1, -1)):
            cen = (secs[j][0] + sgn * 1.0, secs[j][3], 0.0)
            poly_out(G, rings[j], m, cen)


def clip_rect(poly, x0, z0, x1, z1):
    """Sutherland–Hodgman: mnohoúhelník oříznutý obdélníkem."""
    def clip(P, inside, inter):
        out = []
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            ia, ib = inside(a), inside(b)
            if ia and ib:
                out.append(b)
            elif ia and not ib:
                out.append(inter(a, b))
            elif not ia and ib:
                out.append(inter(a, b))
                out.append(b)
        return out
    P = [tuple(p) for p in poly]
    for ins, itr in (
            (lambda p: p[0] >= x0, lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / (b[0] - a[0]))),
            (lambda p: p[0] <= x1, lambda a, b: (x1, a[1] + (b[1] - a[1]) * (x1 - a[0]) / (b[0] - a[0]))),
            (lambda p: p[1] >= z0, lambda a, b: (a[0] + (b[0] - a[0]) * (z0 - a[1]) / (b[1] - a[1]), z0)),
            (lambda p: p[1] <= z1, lambda a, b: (a[0] + (b[0] - a[0]) * (z1 - a[1]) / (b[1] - a[1]), z1))):
        if not P:
            return []
        P = clip(P, ins, itr)
    return P


def clip_seg(a, b, x0, z0, x1, z1):
    """Liang–Barsky: úsečka oříznutá obdélníkem (nebo None)."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dz, a[1] - z0), (dz, z1 - a[1])):
        if abs(p) < 1e-9:
            if q < 0:
                return None
        else:
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    if t0 >= t1:
        return None
    return (a[0] + dx * t0, a[1] + dz * t0), (a[0] + dx * t1, a[1] + dz * t1)


def ribbon(G, pts, w, y, m):
    """Pás šířky w podél lomené čáry pts [(u, v)…] ve výšce y (vodorovně, normála nahoru), po segmentech."""
    for i in range(len(pts) - 1):
        a, b = np.array(pts[i], float), np.array(pts[i + 1], float)
        d = b - a
        L = float(np.hypot(*d))
        if L < 0.05:
            continue
        n = np.array([-d[1], d[0]]) / L * (w / 2)
        flat(G, [a - n, b - n, b + n, a + n], y, m)


def mullions(G, ring, y0, y1, pitch, m='ocel', w=0.14, off=0.1, skip=None):
    """Svislé sloupky okenní fasády po pitch m kolem prstence (lod0)."""
    if G.lod >= 1:
        return
    for i, (p, q, n) in enumerate(out_edges(ring)):
        if skip and skip(i):
            continue
        d = q - p
        L = float(np.hypot(*d))
        k = max(1, int(L / pitch))
        t = d / L
        for j in range(k + 1):
            c = p + t * (L * j / k) + n * off
            a, b = c - t * w / 2, c + t * w / 2
            G.poly([(b[0], y0, b[1]), (a[0], y0, a[1]), (a[0], y1, a[1]), (b[0], y1, b[1])], m)


def pca_axis(pts):
    """Hlavní osa množiny bodů: (střed, úhel ve stupních od +x, délka, šířka)."""
    P = np.asarray(pts, float)
    c = P.mean(0)
    w, V = np.linalg.eigh(np.cov((P - c).T))
    ax = V[:, 1]
    ang = math.degrees(math.atan2(ax[1], ax[0]))
    q = (P - c) @ V
    return tuple(c), ang, float(np.ptp(q[:, 1])), float(np.ptp(q[:, 0]))


def curtain_tower(G, ring, y0, y1, fh, m_wall='beton', m_glass='sklo', glass_h=0.62, mull=None, mull_m='ocel_svetla',
                  mull_w=0.14, mull_off=0.1, floor_m=None, skip=None, glass_off=0.06, m_lod1=None, m_spandrel=None, sills=False, sub_mull=None):
    """Kancelářská věž nad prstencem: stěna do y1, pásy oken po patrech fh (glass_h = podíl výšky patra), svislé sloupky/žebra
    po mull m (None = bez), patrové římsy floor_m. Pásy se kreslí po patrech (čitelné i bez textury)."""
    r = ring_pos(ring)
    nfl = int(round((y1 - y0) / fh))
    if G.lod >= 1:        # vzdálený model: jeden pláš s průměrnou barvou, bez pater
        G.prism(r, y0, y1, (m_lod1 or m_wall, 1.0), top=False)
        return nfl
    G.prism(r, y0, y1, m_wall, top=False)
    for f in range(nfl):
        ya = y0 + f * fh + fh * (1 - glass_h) * 0.5
        band(G, r, ya, ya + fh * glass_h, m_glass, off=glass_off, skip=skip)
        if G.lod == 0 and m_spandrel:
            band(G, r, ya + fh * glass_h, ya + fh * (1 - (1 - glass_h) * 0.5) + (1 - glass_h) * fh * 0.5 - 0.0, m_spandrel, off=glass_off * 0.8, skip=skip)
        if G.lod == 0 and sills:
            band(G, r, ya - 0.14, ya + 0.04, 'beton_tmavy' if sills is True else sills, off=0.22, skip=skip)
    if G.lod == 0:
        if mull:
            mullions(G, r, y0, y1, mull, mull_m, w=mull_w, off=mull_off, skip=skip)
        if sub_mull:
            mullions(G, r, y0, y1, sub_mull, 'ram', w=0.06, off=glass_off + 0.03, skip=skip)
        if floor_m:
            for f in range(1, nfl):
                band(G, r, y0 + f * fh - 0.15, y0 + f * fh + 0.15, floor_m, off=0.12, skip=skip)
    return nfl


def railing(G, ring, y, h=1.1, pitch=4.0, m='ocel_svetla', r=0.05, off=-0.3):
    """Zábradlí kolem prstence (lod0): sloupky po pitch a madlo; off < 0 = dovnitř od hrany."""
    if G.lod >= 1:
        return
    for p, q, n in out_edges(ring):
        L = float(np.hypot(*(q - p)))
        if L < 1.0:
            continue
        t = (q - p) / L
        k = max(1, int(L / pitch))
        for j in range(k + 1):
            c = p + t * L * j / k + n * off
            G.rod((c[0], y, c[1]), (c[0], y + h, c[1]), r, m, seg=4)
        a = p + n * off
        b = q + n * off
        G.rod((a[0], y + h, a[1]), (b[0], y + h, b[1]), r * 1.1, m, seg=4)


def quoins(G, ring, y0, y1, w=0.8, off=0.12, m='kamen_svetly'):
    """Nárožní armatura: svislé kamenné pásy v každém rohu prstence (lod0)."""
    if G.lod >= 1:
        return
    r = ring_pos(ring)
    for i, (p, q, n) in enumerate(out_edges(r)):
        t = (q - p) / (np.hypot(*(q - p)) or 1.0)
        for c, sg in ((p, 1), (q, -1)):
            a = c + n * off
            b = c + t * sg * w + n * off
            pts = [(b[0], y0, b[1]), (a[0], y0, a[1]), (a[0], y1, a[1]), (b[0], y1, b[1])] if sg > 0 else \
                [(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])]
            G.poly(pts, m)


# ------------------------------------------------------------------------------------------------ zaoblené tvary (převzetí G4)
def rrect(u0, v0, u1, v1, r, n=5, step=None):
    """Obdélník se zaoblenými rohy (u0..u1, v0..v1), r = poloměr (číslo nebo 4 hodnoty: (u0,v0), (u1,v0), (u1,v1),
    (u0,v1)), n bodů na roh; step = (ku, kv) počet dílů rovných hran podél u a v. Stejný počet bodů pro libovolné
    rozměry a r (kvůli loft)."""
    rs = list(r) if isinstance(r, (list, tuple)) else [r] * 4
    w, h = u1 - u0, v1 - v0
    rs = [max(0.05, min(x, w / 2 - 0.01, h / 2 - 0.01)) for x in rs]
    cs = [(u0 + rs[0], v0 + rs[0], math.pi, 1.5 * math.pi), (u1 - rs[1], v0 + rs[1], 1.5 * math.pi, 2 * math.pi),
          (u1 - rs[2], v1 - rs[2], 0.0, 0.5 * math.pi), (u0 + rs[3], v1 - rs[3], 0.5 * math.pi, math.pi)]
    pts = []
    for (cu, cv, a0, a1), rr in zip(cs, rs):
        for i in range(n):
            a = a0 + (a1 - a0) * i / (n - 1)
            pts.append((cu + rr * math.cos(a), cv + rr * math.sin(a)))
    if step:
        out = []
        for i in range(len(pts)):
            a, b = np.asarray(pts[i]), np.asarray(pts[(i + 1) % len(pts)])
            k = 1 if (i % n) != n - 1 else (step[0] if (i // n) % 2 == 0 else step[1])
            for j in range(k):
                out.append(tuple(a + (b - a) * j / k))
        pts = out
    return pts


def loft(G, rings, ys, mats, cap_top=None, cap_bot=None):
    """Plášť přes prstence rings[i] ve výškách ys[i] (stejný počet bodů); mats[i] = materiál úseku i → i+1.
    cap_top / cap_bot = materiál víka (normála nahoru / dolů)."""
    for i in range(len(rings) - 1):
        if mats[i] is None:
            continue
        G.frustum(rings[i], ys[i], rings[i + 1], ys[i + 1], mats[i], top=False)
    if cap_top:
        G.poly([(p[0], ys[-1], p[1]) for p in ring_pos(rings[-1])[::-1]], cap_top)
    if cap_bot:
        G.poly([(p[0], ys[0], p[1]) for p in ring_pos(rings[0])], cap_bot)


def orient(o, fwd, up=(0.0, 1.0, 0.0)):
    """Rámec s osou y = fwd (pro lathe ve vodorovném směru: talíře antén, kola), x ⟂."""
    f = np.asarray(fwd, float)
    f /= np.linalg.norm(f)
    u = np.asarray(up, float)
    if abs(float(f @ u)) > 0.95:
        u = np.array([1.0, 0, 0])
    x = np.cross(u, f)
    x /= np.linalg.norm(x)
    z = np.cross(x, f)
    return Frame.make(tuple(o), tuple(x), tuple(f), tuple(z))


def dish(G, o, fwd, r, m='bila_znacka', seg=8):
    """Parabolická anténa: miska o poloměru r natočená směrem fwd (střed misky v o)."""
    with G.at(orient(o, fwd)):
        G.lathe((0.0, 0.0), [(0.05, -0.15 * r), (0.55 * r, -0.05 * r), (r, 0.25 * r)], m, seg=seg, cap=True)
        G.rod((0, -0.15 * r, 0), (0, -0.7 * r, 0), 0.08 * r, 'ocel', seg=3)


def ellipsoid(G, c, rx, ry, rz, m, seg=8, rings=5, ax=None):
    """Elipsoid se středem c; ax = (ex, ey, ez) jednotkové osy (jinak x, y, z)."""
    ex, ey, ez = ax or ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    with G.at(Frame.make(tuple(c), tuple(np.asarray(ex) * rx), tuple(np.asarray(ey) * ry), tuple(np.asarray(ez) * rz))):
        G.sphere((0, 0, 0), 1.0, m, seg=seg, rings=rings)


# ------------------------------------------------------------------------------------------------ terén (DMR 5G, L3 2 m)
_TER = {}


def terrain_h(xw, zw, lod=3):
    """Výška terénu (m n. m.) ve světových souřadnicích hry (bilineárně z data/terrain/L{lod}); None, když dlaždice chybí.
    Jen pro umístění ploch na terén (letiště); data/terrain je lokální (necommituje se)."""
    import os
    import sys
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if root not in sys.path:
        sys.path.insert(0, root)
    from pipeline.common import tilefmt
    T = {3: 640.0, 1: 1280.0, 0: 2560.0}[lod]
    tx, tz = int(math.floor(xw / T)), int(math.floor(zw / T))
    key = (lod, tx, tz)
    if key not in _TER:
        p = os.path.join(root, 'data', 'terrain', 'L%d' % lod, '%d_%d.dem' % (tx, tz))
        if not os.path.exists(p):
            _TER[key] = None
        else:
            vq, meta = tilefmt.decode_tile(open(p, 'rb').read())
            _TER[key] = (meta['offset'] + vq.astype(np.float64) * meta['quant'], meta)
    t = _TER[key]
    if t is None:
        return None
    h, meta = t
    fx = (xw - meta['x0']) / meta['step']
    fz = (zw - meta['z0']) / meta['step']
    c0, r0 = int(min(max(math.floor(fx), 0), meta['nx'] - 2)), int(min(max(math.floor(fz), 0), meta['nz'] - 2))
    u, v = fx - c0, fz - r0
    return float(h[r0, c0] * (1 - u) * (1 - v) + h[r0, c0 + 1] * u * (1 - v) + h[r0 + 1, c0] * (1 - u) * v + h[r0 + 1, c0 + 1] * u * v)


def drape_poly(G, ring, hfun, lift, m):
    """Vodorovná plocha (normála nahoru) s výškou vrcholů hfun(x, z) + lift (plochy položené na terén)."""
    r = ring_pos(ring)
    G.poly([(p[0], hfun(p[0], p[1]) + lift, p[1]) for p in r[::-1]], m)


def drape_area(G, ring, hfun, lift, m, cell=60.0):
    """Velká plocha rozřezaná na buňky cell × cell, vrcholy na terénu (bez propadání a vznášení)."""
    r = ring_pos(ring)
    xs = [p[0] for p in r]
    zs = [p[1] for p in r]
    x = math.floor(min(xs) / cell) * cell
    while x < max(xs):
        z = math.floor(min(zs) / cell) * cell
        while z < max(zs):
            c = clip_rect(r, x, z, x + cell, z + cell)
            if len(c) >= 3 and abs(kit.area2(c)) > 1.0:
                c = kit.densify(c, cell / 2)
                drape_poly(G, c, hfun, lift, m)
            z += cell
        x += cell


def drape_ribbon(G, pts, w, hfun, lift, m, step=30.0):
    """Pás šířky w podél lomené čáry, zahuštěný po step m, každý vrchol na terénu."""
    P = kit.densify([tuple(p) for p in pts], step, closed=False)
    for i in range(len(P) - 1):
        a, b = np.array(P[i], float), np.array(P[i + 1], float)
        d = b - a
        L = float(np.hypot(*d))
        if L < 0.05:
            continue
        n = np.array([-d[1], d[0]]) / L * (w / 2)
        q = [a - n, b - n, b + n, a + n]
        drape_poly(G, [tuple(v) for v in q], hfun, lift, m)


def preview_terrain(lid, origin, ext, step=10.0, pad=150.0):
    """Do náhledu v Blenderu (export_lm.py) přidá terén z DMR 5G místo rovné země (letiště, mosty přes údolí).
    Volá se z <id>.py: obalí scene_setup v běžícím export_lm (__main__), samotný export_lm.py se nemění."""
    import sys
    X = sys.modules.get('__main__')
    if X is None or not hasattr(X, 'scene_setup') or getattr(X.scene_setup, '_ter', None) == lid:
        return
    orig = X.scene_setup

    def scene_setup(lid_, ext_):
        cam = orig(lid_, ext_)
        if lid_ != lid:
            return cam
        import bpy
        ox, oy, oz = origin
        (x0, z0), (x1, z1) = (ext[0][0] - pad, ext[0][1] - pad), (ext[1][0] + pad, ext[1][1] + pad)
        nx, nz = int((x1 - x0) / step) + 1, int((z1 - z0) / step) + 1
        verts, faces = [], []
        hmin = 1e9
        for j in range(nz):
            for i in range(nx):
                x, z = x0 + i * step, z0 + j * step
                h = terrain_h(ox + x, oz + z)
                h = (h - oy) if h is not None else 0.0
                hmin = min(hmin, h)
                verts.append((x, -z, h - 0.05))
        for j in range(nz - 1):
            for i in range(nx - 1):
                a = j * nx + i
                faces.append((a, a + nx, a + nx + 1, a + 1))
        me = bpy.data.meshes.new('teren')
        me.from_pydata(verts, [], faces)
        me.materials.append(bpy.data.materials.get('lm_zem'))
        for p in me.polygons:
            p.use_smooth = True
        ob = bpy.data.objects.new('teren', me)
        zem = bpy.data.objects.get('zem')
        coll = zem.users_collection[0] if zem else bpy.context.scene.collection
        coll.objects.link(ob)
        if zem:
            zem.location.z = hmin - 0.5
        return cam
    scene_setup._ter = lid
    X.scene_setup = scene_setup
