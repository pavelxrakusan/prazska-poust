"""Letiště Václava Havla Praha (Ruzyně): celý odbavovací komplex podle RÚIAN 22016457 a OSM, přepracováno podle fotek.

- Terminál 2 (2006): dlouhá hala s válcovou klenbou (oblouk napříč halou 15 → 21 m, prosklené obloukové štíty,
  fotka 00), prosklená fasáda do estakády, šest kontaktních stání s nástupními mosty (OSM bridge) a letadly.
- Spojovací hala a Terminál 1 (RÚIAN 22016457, okap 16,5 m): ploché střechy s technikou, prosklené pásy, vyvýšená
  hala 18–27 m (OSM w/480219569), oblouková střecha průčelí T1 do 27 m (OSM w/480219572, roof:shape=round).
- Tři prsty (mola) s nástupními mosty: západní, severozápadní, severní; oblé střechy a pás zeleného skla (fotka 02).
- Estakáda (odjezdová silnice, OSM bridge) na kruhových sloupech ~6,5 m s prosklenou lávkou (fotky 00, 01).
- Řídicí věž (OSM w/480219579 + kabina 37–44 m, RÚIAN 22016678): podnož, užší dřík s pásy oken, kabina se šikmým
  sklem, radom a stožár (fotka 03).
- Odbavovací plochy a pojezdové dráhy (OSM aeroway apron/taxiway) **položené na terén** DMR 5G (ČÚZK, CC BY 4.0):
  každý vrchol podle data/terrain/L3, buňky 60 m. Náhled v Blenderu ukazuje skutečný terén (kit_g4.preview_terrain).
Půdorysy © přispěvatelé OpenStreetMap (ODbL 1.0), RÚIAN (ČÚZK, CC BY 4.0), výšky z OSM a RÚIAN."""
import json
import math
import os

import numpy as np

import kit
import kit_g4 as g4
from kit import Frame, ngon, rect

HERE = os.path.dirname(os.path.abspath(__file__))
ID = 'ruzyne'
SOURCE = 'vlastní model (tools/blender/dominanty/ruzyne.py); půdorysy OSM a RÚIAN, výšky OSM, RÚIAN a DMR 5G'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; RÚIAN a DMR 5G © ČÚZK, CC BY 4.0; vlastní model'
BUDGET = 60000
ORIGIN = (-9460.0, 356.88, -14561.9)
CLIP = (-430.0, -560.0, 320.0, 330.0)      # plochy a dráhy (x0, z0, x1, z1)

# části RÚIAN 22016457 (zjednodušené, lokální x, z)
HALA = [(-35, -5), (63.0, -112.7), (127.3, -185.8), (156.4, -215.9), (258.2, -248.4), (238.7, -337.3), (208.2, -327.6),
        (133.4, -295.6), (117.5, -292.2), (90.4, -263.6), (61.2, -256.1), (35.0, -239.4), (13.4, -215.8), (-5.7, -182.7),
        (-8.2, -162.3), (-100, -61)]
PRST_Z = [(-100, -61), (-152.0, -5.4), (-319.1, -152.7), (-343.5, -126.0), (-179.1, 24.4), (-181, 58)]
PRST_SZ = [(13.4, -215.8), (-128.2, -345.4), (-150.0, -323.0), (-114.5, -376.2), (35.0, -239.4)]
PRST_S = [(208.2, -327.6), (148.6, -516.5), (179.1, -526.0), (198.1, -466.1), (219.3, -466.6), (238.7, -337.3)]
T2_AX = ((-55.0, 90.0), 45.0)                 # osa haly T2 (střed, úhel)
T2_VAULT = (-116.0, 126.0, -64.0, 40.0)        # u0, u1, v0, v1 klenby v osách T2
T1_FRONT = [(156.4, -215.9), (258.2, -248.4)]

VIEWS = {
    'jz': dict(target=(-20, 10, -60), az=215, el=26, dist=620, lens=40),
    'T2': dict(target=(-30, 12, 100), az=55, el=12, dist=260, lens=40),
    'T1': dict(target=(150, 12, -230), az=80, el=14, dist=260, lens=40),
    'letadla': dict(target=(-110, 6, 170), az=230, el=12, dist=200, lens=40),
    'vez': dict(target=(6, 30, -2), az=60, el=10, dist=110, lens=50),
    'shora': dict(target=(-30, 0, -110), az=200, el=60, dist=1150, lens=40),
}


def _cam(cam_xz, eye, tgt):
    """Pohled z pozice kamery (x, z) ve výšce eye nad terénem na cíl (x, y nad terénem, z) -> az/el/dist."""
    cx, cz = cam_xz
    tx, ty, tz = tgt
    cy = _ter0(cx, cz) + eye
    ty = _ter0(tx, tz) + ty
    dx, dy, dz = cx - tx, cy - ty, cz - tz
    d = math.sqrt(dx * dx + dy * dy + dz * dz)
    return dict(target=(tx, ty, tz), az=math.degrees(math.atan2(dx, -dz)) % 360, el=math.degrees(math.asin(dy / d)), dist=d)


def _ter0(x, z):
    h = g4.terrain_h(ORIGIN[0] + x, ORIGIN[2] + z)
    return (h - ORIGIN[1]) if h is not None else 1.96


REFS = {'00_front': dict(_cam((172, 100), 1.7, (40, 12, 110)), lens=22),
        '01_front': dict(_cam((250, -95), 1.7, (185, 8, -225)), lens=22),
        '02_side': dict(_cam((120, -470), 1.7, (195, 9, -430)), lens=28),
        '03_aerial': dict(target=(-20, 25, -100), az=282, el=1.6, dist=4600, lens=260),
        '04_aerial': dict(_cam((-60, -260), 24.0, (-280, 0, -420)), lens=40)}


def _ext():
    return ((CLIP[0], CLIP[1]), (CLIP[2], CLIP[3]))


g4.preview_terrain(ID, ORIGIN, _ext(), step=10.0, pad=120.0)

_HC = {}


def ter(x, z):
    """Výška terénu v lokálních souřadnicích (nad origin)."""
    k = (round(x, 1), round(z, 1))
    if k not in _HC:
        h = g4.terrain_h(ORIGIN[0] + x, ORIGIN[2] + z)
        _HC[k] = (h - ORIGIN[1]) if h is not None else 1.96
    return _HC[k]


def base_of(ring):
    """Pata budovy: nejnižší terén pod obrysem (zdi nesmí viset) a úroveň vstupu z ulice (85. percentil terénu,
    letiště stojí na svahu: ulice je o 3–4 m výš než odbavovací plocha; od ní se počítají výšky OSM)."""
    P = kit.densify(kit.ring_pos(ring), 20.0)
    hs = [ter(p[0], p[1]) for p in P]
    return min(hs) - 0.4, float(np.percentile(hs, 85))


def data(ctx):
    d = ctx['data']
    parts = {p['id']: p for p in d['osm_parts']}
    aero = json.load(open(os.path.join(HERE, 'data', 'ruzyne_aero.json'), encoding='utf8'))
    br = json.load(open(os.path.join(HERE, 'data', 'ruzyne_bridges.json'), encoding='utf8'))
    return parts, aero, br


def ring0(p):
    return [tuple(q) for q in p['polys'][0][0]]


# ------------------------------------------------------------------------------------------------ letadlo
def plane(G, c, deg, tail=('cihla', 1.0), k=1.0, ground=0.0, stripe=None):
    """Dopravní letoun (A320, 37,6 m): trup, křídla se šípem, výškovky, směrovka v barvě společnosti, motory pod
    křídly, podvozek; nos ve směru osy u rámce (deg)."""
    lo = G.lod == 0
    with G.at(Frame.axis(c, deg, ground)):
        if not lo:          # vzdálený model: trup, křídla, směrovka
            G.box((0, 2.0 * k, 0), (37.0 * k, 3.4 * k, 3.8 * k), 'bila_znacka')
            G.prism([(2.0 * k, -17 * k), (-6.0 * k, -17 * k), (-6.0 * k, 17 * k), (2.0 * k, 17 * k)], 2.3 * k, 2.7 * k, ('ocel_svetla', 1.08))
            G.box((-17.0 * k, 5.4 * k, 0), (4.0 * k, 6.0 * k, 0.4 * k), tail)
            return
        sec = [(18.8, 0.3, 0.35, 2.9), (17.6, 1.2, 1.25, 3.15), (15.5, 1.85, 1.9, 3.45), (12.0, 2.0, 2.05, 3.6),
               (-9.0, 2.0, 2.05, 3.6), (-13.0, 1.75, 1.7, 3.85), (-16.5, 1.1, 1.0, 4.25), (-18.8, 0.35, 0.4, 4.6)]
        g4.tube3d(G, [(u * k, rv * k, ry * k, yc * k) for u, rv, ry, yc in sec], 'bila_znacka', seg=6,
                  rot=math.pi / 8)
        for sg in (1, -1):
            wing = [(4.0 * k, sg * 1.8 * k), (-4.5 * k, sg * 1.8 * k), (-10.2 * k, sg * 17.0 * k), (-8.0 * k, sg * 17.0 * k)]
            G.prism(wing, 2.3 * k, 2.7 * k, ('ocel_svetla', 1.08), bottom=True)
            if lo:
                st = [(-13.8 * k, sg * 1.0 * k), (-17.0 * k, sg * 1.0 * k), (-19.4 * k, sg * 6.3 * k), (-18.0 * k, sg * 6.3 * k)]
                G.prism(st, 4.3 * k, 4.55 * k, 'bila_znacka', bottom=True)
                G.rod((2.6 * k, 1.55 * k, sg * 5.7 * k), (-1.4 * k, 1.55 * k, sg * 5.7 * k), 0.92 * k, ('ocel_svetla', 0.95), seg=6)
                G.prism(ngon((2.6 * k, sg * 5.7 * k), 0.7 * k, 6), 1.5 * k, 1.6 * k, 'cerna')
                G.rod((0.0, 2.3 * k, sg * 5.7 * k), (0.0, 1.9 * k, sg * 5.7 * k), 0.25 * k, 'ocel', seg=3)
                for uu in (-1.5,):        # hlavní podvozek
                    G.rod((uu * k, 2.0 * k, sg * 3.8 * k), (uu * k, 0.0, sg * 3.8 * k), 0.15 * k, 'ocel', seg=3)
                    G.box((uu * k, 0.0, sg * 3.8 * k), (1.0 * k, 0.9 * k, 0.5 * k), 'cerna')
        if lo:
            G.rod((15.6 * k, 1.6 * k, 0), (15.6 * k, 0.0, 0), 0.12 * k, 'ocel', seg=3)
            G.box((15.6 * k, 0.0, 0), (0.7 * k, 0.6 * k, 0.4 * k), 'cerna')
            # okna kokpitu a pás oken
            g4.poly_out(G, [(17.3 * k, 3.5 * k, -0.85 * k), (17.3 * k, 3.5 * k, 0.85 * k), (16.2 * k, 3.9 * k, 1.25 * k),
                            (16.2 * k, 3.9 * k, -1.25 * k)], 'sklo', (14 * k, 3.4 * k, 0))
            if stripe:
                for sg in (1, -1):
                    G.poly_away([(13.0 * k, 3.1 * k, sg * 2.03 * k), (-12.0 * k, 3.1 * k, sg * 2.03 * k),
                                 (-12.0 * k, 3.5 * k, sg * 2.03 * k), (13.0 * k, 3.5 * k, sg * 2.03 * k)], stripe, (0, 3.3 * k, 0))
        G.extrude_profile([(-12.8 * k, 4.4 * k), (-18.8 * k, 4.5 * k), (-19.8 * k, 11.8 * k), (-17.4 * k, 11.8 * k)],
                          -0.22 * k, 0.22 * k, tail, back=True)


# ------------------------------------------------------------------------------------------------ díly
def glass_hall(G, ring, y0, y1, ybase, m_glass=('sklo_zelene', 0.95), fh=4.2, mull=3.0, plinth=None):
    """Hala: sokl (beton), prosklené pásy po patrech se sloupky, atika."""
    lo = G.lod == 0
    G.prism(ring, ybase, y1, ('beton', 1.05), mtop=('plech', 1.15))
    if lo:
        y = y0
        while y + 1.0 < y1 - 1.2:
            g4.band(G, ring, y + 0.8, min(y + fh - 0.6, y1 - 1.2), m_glass, off=0.08)
            y += fh
        g4.mullions(G, ring, y0 + 0.8, y1 - 1.2, mull, 'ocel_svetla', w=0.16, off=0.12)
        g4.band(G, ring, y1 - 0.7, y1, ('ocel_svetla', 1.05), off=0.14)
        if plinth:
            g4.band(G, ring, ybase, y0 + 0.4, plinth, off=0.06)


def roof_tech(G, ring, y, n, seed, m='plech'):
    """Střešní technika (vzduchotechnika, strojovny) uvnitř obrysu."""
    if G.lod >= 1:
        return
    rnd = np.random.RandomState(seed)
    r = np.array(kit.ring_pos(ring))
    lo_, hi_ = r.min(0), r.max(0)
    k = 0
    tries = 0
    while k < n and tries < n * 20:
        tries += 1
        x, z = rnd.uniform(lo_[0], hi_[0]), rnd.uniform(lo_[1], hi_[1])
        sx, sz = rnd.uniform(4, 12), rnd.uniform(3, 8)
        pts = [(x - sx / 2, z - sz / 2), (x + sx / 2, z - sz / 2), (x + sx / 2, z + sz / 2), (x - sx / 2, z + sz / 2)]
        if not all(_inside(p, r) for p in pts):
            continue
        G.box((x, y, z), (sx, rnd.uniform(1.5, 3.2), sz), (m, rnd.uniform(0.9, 1.1)))
        k += 1


def _near_pt(p, rings, min_len=35.0):
    """Nejbližší bod na dlouhé hraně obrysu (fasáda, ne bok výběžku pro most)."""
    best, bq = 1e9, p
    for r in rings:
        R = kit.ring_pos(r)
        for i in range(len(R)):
            a, b = np.array(R[i], float), np.array(R[(i + 1) % len(R)], float)
            d = b - a
            if np.hypot(*d) < min_len:
                continue
            t = np.clip(np.dot(p - a, d) / max(np.dot(d, d), 1e-9), 0, 1)
            q = a + d * t
            if np.linalg.norm(p - q) < best:
                best, bq = float(np.linalg.norm(p - q)), q
    return bq


def _dist_rings(p, rings):
    best = 1e9
    for r in rings:
        R = kit.ring_pos(r)
        for i in range(len(R)):
            a, b = np.array(R[i], float), np.array(R[(i + 1) % len(R)], float)
            d = b - a
            t = np.clip(np.dot(p - a, d) / max(np.dot(d, d), 1e-9), 0, 1)
            best = min(best, float(np.linalg.norm(p - (a + d * t))))
    return best


def _inside(p, r):
    c = False
    n = len(r)
    for i in range(n):
        a, b = r[i], r[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]):
            if p[0] < a[0] + (p[1] - a[1]) / (b[1] - a[1]) * (b[0] - a[0]):
                c = not c
    return c


def barrel(G, L0, L1, W0, W1, y0, rise, m, n=12, ends=None, ribs=0.0, m_rib='ocel'):
    """Válcová klenba v aktuálním rámci: osa u (L0..L1), oblouk přes v (W0..W1) z y0 o vzepětí rise; ends = materiál
    štítů (obloukové prosklené štíty), ribs = rozteč žeber."""
    lo = G.lod == 0
    vc, hw = (W0 + W1) / 2, (W1 - W0) / 2
    R = (hw * hw + rise * rise) / (2 * rise)
    a0 = math.asin(hw / R)
    pts = [(vc + R * math.sin(-a0 + 2 * a0 * i / n), y0 + R * math.cos(-a0 + 2 * a0 * i / n) - (R - rise)) for i in range(n + 1)]
    for i in range(n):
        (va, ya), (vb, yb) = pts[i], pts[i + 1]
        G.poly_away([(L0, ya, va), (L1, ya, va), (L1, yb, vb), (L0, yb, vb)], m, ((L0 + L1) / 2, y0 - 50, vc))
    if ends:
        for u, sg in ((L0, -1), (L1, 1)):
            G.poly_away([(u, y, v) for v, y in pts], ends, (u - sg, y0 + rise / 2, vc))
    if lo and ribs:
        u = L0
        while u <= L1 + 0.01:
            for i in range(n):
                (va, ya), (vb, yb) = pts[i], pts[i + 1]
                G.rod((u, ya + 0.12, va), (u, yb + 0.12, vb), 0.18, m_rib, seg=3)
            u += ribs
    return pts


def jet_bridge(G, a, b, y_door, ybase):
    """Nástupní most: rotunda u budovy, tubus na podvozku, kabina u dveří letadla."""
    lo = G.lod == 0
    a = np.array(a, float)
    b = np.array(b, float)
    d = (b - a) / (np.linalg.norm(b - a) or 1)
    ya = y_door + 0.6
    if lo:
        G.prism(ngon(tuple(a), 2.2, 8), ybase, ya + 2.8, ('ocel_svetla', 0.95), mtop='plech')
    g4.box_between(G, (a[0], ya, a[1]), (b[0], y_door, b[1]), 2.8, 2.9, ('ocel_svetla', 1.05))
    if lo:
        c = b - d * 2.5
        G.rod((c[0], y_door, c[1]), (c[0], ybase, c[1]), 0.28, 'ocel', seg=4)
        G.box((c[0], ybase, c[1]), (1.2, 0.8, 3.0), 'cerna')
        G.box((b[0], y_door - 0.1, b[1]), (3.4, 3.2, 3.4), ('ocel_svetla', 0.9))
        g4.box_between(G, (a[0], ya + 2.85, a[1]), (b[0], y_door + 2.85, b[1]), 2.0, 0.12, ('sklo', 1.2))


def pier(G, name, ring, h, ybase, ymid):
    """Prst (molo): dvě podlaží, pás zeleného skla, oblá plechová střecha podél osy."""
    lo = G.lod == 0
    G.part(name)
    G.prism(ring, ybase, ymid + h, ('ocel_svetla', 0.92), mtop=('plech', 1.1))
    if lo:
        g4.band(G, ring, ymid + 0.4, ymid + 3.2, ('sklo', 1.1), off=0.06)
        g4.band(G, ring, ymid + 5.0, ymid + h - 1.6, ('sklo_zelene', 1.0), off=0.07)
        g4.mullions(G, ring, ymid + 5.0, ymid + h - 1.6, 2.4, 'ocel_svetla', w=0.12, off=0.1)
    c, ang, L, W = g4.pca_axis(ring)
    with G.at(Frame.axis(c, ang)):
        barrel(G, -L / 2 + 4, L / 2 - 4, -W / 2 + 3, W / 2 - 3, ymid + h, 2.4, ('ocel_svetla', 1.12), n=6 if lo else 3,
               ends=('ocel_svetla', 1.0), ribs=0)


def estakada(G, pts, w, hdeck, step_col=18.0, walk=False):
    """Estakáda: deska na kruhových sloupech, zábradlí, osvětlení."""
    lo = G.lod == 0
    P = kit.densify([tuple(p) for p in pts], 12.0 if lo else 60.0, closed=False)
    for i in range(len(P) - 1):
        a, b = np.array(P[i]), np.array(P[i + 1])
        ya, yb = ter(*a) + hdeck, ter(*b) + hdeck
        d = b - a
        L = float(np.hypot(*d))
        if L < 0.1:
            continue
        n = np.array([-d[1], d[0]]) / L * (w / 2)
        q = [a - n, b - n, b + n, a + n]
        ys = [ya, yb, yb, ya]
        G.poly([(q[k][0], ys[k], q[k][1]) for k in (3, 2, 1, 0)], ('asfalt', 0.95))
        if not lo:
            continue
        G.poly([(q[k][0], ys[k] - 1.3, q[k][1]) for k in (0, 1, 2, 3)], ('beton', 0.9))
        for sg in (-1, 1):
            e0, e1 = a + sg * n, b + sg * n
            G.poly_away([(e0[0], ya - 1.3, e0[1]), (e1[0], yb - 1.3, e1[1]), (e1[0], yb + 1.0, e1[1]), (e0[0], ya + 1.0, e0[1])],
                        ('beton', 1.08), ((a[0] + b[0]) / 2, ya, (a[1] + b[1]) / 2))
    s = 0.0
    Lt = 0.0
    for i in range(len(P) - 1):
        a, b = np.array(P[i]), np.array(P[i + 1])
        L = float(np.hypot(*(b - a)))
        while s <= Lt + L:
            t = (s - Lt) / L
            c = a + (b - a) * t
            yc = ter(*c)
            G.prism(ngon(tuple(c), 0.75, 10 if lo else 3), yc - 0.5, yc + hdeck - 1.3, ('beton', 1.12), top=False)
            s += step_col if lo else step_col * 3
        Lt += L
    if walk:     # prosklená lávka na vlastní desce (fotka 01): skleněné stěny, oblouková skleněná střecha s žebry
        for i in range(len(P) - 1):
            a, b = np.array(P[i]), np.array(P[i + 1])
            d = b - a
            L = float(np.hypot(*d))
            if L < 0.1:
                continue
            n = np.array([-d[1], d[0]]) / L
            ya, yb = ter(*a) + hdeck + 1.0, ter(*b) + hdeck + 1.0
            g4.box_between(G, (a[0], ya, a[1]), (b[0], yb, b[1]), w - 0.6, 2.4, ('sklo_modre', 1.05))
            g4.box_between(G, (a[0], ya + 2.4, a[1]), (b[0], yb + 2.4, b[1]), w - 1.6, 0.8, ('sklo_modre', 1.2))
            if lo:
                for t in np.arange(0.0, 1.0, 6.0 / L):
                    c = a + d * t
                    yy = ya + (yb - ya) * t
                    for sg in (-1, 1):
                        e = c + n * sg * (w / 2 - 0.25)
                        G.rod((e[0], yy - 1.0, e[1]), (e[0], yy + 2.4, e[1]), 0.07, 'ocel', seg=3)
                        G.rod((e[0], yy + 2.4, e[1]), (c[0], yy + 3.3, c[1]), 0.07, 'ocel', seg=3)


# ------------------------------------------------------------------------------------------------ build
def build(G, ctx):
    lo = G.lod == 0
    parts, aero, bridges = data(ctx)
    # ---------------- plochy a dráhy na terénu
    G.part('plochy')
    for i, a in enumerate(aero['areas']):
        if a['cls'] != 22:
            continue
        r = g4.clip_rect([tuple(p) for p in a['rings'][0]], *CLIP)
        if len(r) < 3 or abs(kit.area2(r)) < 400:
            continue
        r = kit.simplify_ring(r, 0.8 if lo else 4.0)
        g4.drape_area(G, r, ter, 0.10 + 0.01 * (i % 4), ('beton', 0.97 + 0.03 * (i % 3)), cell=60.0 if lo else 160.0)
    G.part('pojezdy')
    lines = []
    for l in aero['lines']:
        if l['cls'] != 21:
            continue
        P = l['pts']
        for i in range(len(P) - 1):
            s = g4.clip_seg(P[i], P[i + 1], *CLIP)
            if s:
                lines.append(s)
    for k, (a, b) in enumerate(lines):
        if lo or np.hypot(b[0] - a[0], b[1] - a[1]) > 120:
            g4.drape_ribbon(G, [a, b], 23.0, ter, 0.16 + 0.004 * (k % 5), ('asfalt', 0.92), step=30.0 if lo else 400.0)
    if lo:
        G.part('znaceni')
        for k, (a, b) in enumerate(lines):
            g4.drape_ribbon(G, [a, b], 0.4, ter, 0.24 + 0.002 * (k % 5), 'zluta_znacka', step=30.0)
    # ---------------- Terminál 2
    t2 = kit.simplify_ring(ring0(parts['r/12182622']), 0.5 if lo else 2.5)
    b0, bm = base_of(t2)
    G.part('terminal2')
    glass_hall(G, t2, bm + 7.0, bm + 16.0, b0, m_glass=('sklo_zelene', 1.0), fh=8.0, mull=3.0, plinth=('beton_tmavy', 1.0))
    if lo:
        g4.band(G, t2, bm + 0.4, bm + 5.6, ('sklo', 1.1), off=0.07)
        g4.band(G, t2, bm + 6.2, bm + 7.0, ('ocel_svetla', 1.0), off=0.1)
    G.part('terminal2_klenba')
    u0, u1, v0, v1 = T2_VAULT
    with G.at(Frame.axis(*T2_AX)):
        G.prism(rect(u0, v0, u1, v1), bm + 15.0, bm + 16.2, ('ocel_svetla', 1.0), top=False)
        barrel(G, u0, u1, v0, v1, bm + 16.2, 6.0, ('ocel_svetla', 1.1), n=14 if lo else 5, ends=('sklo_modre', 1.1),
               ribs=12.0 if lo else 0)
        if lo:
            for v in (-18.0, 0.0, 18.0):        # světlíky podél vrcholu klenby
                G.box(((u0 + u1) / 2, bm + 22.0 - abs(v) * 0.03, v - 6.0), (u1 - u0 - 20, 0.35, 3.0), ('sklo_modre', 1.2))
            for u in np.arange(u0, u1 + 0.1, 6.0):     # sloupky obloukových štítů
                pass
            for uu in (u0, u1):
                for v in np.arange(v0 + 6, v1 - 5, 6.0):
                    yv = bm + 16.2 + 6.0 * (1 - ((v - (v0 + v1) / 2) / ((v1 - v0) / 2)) ** 2)
                    G.rod((uu + (0.2 if uu == u1 else -0.2), bm + 16.2, v), (uu + (0.2 if uu == u1 else -0.2), yv, v), 0.12, 'ocel_svetla', seg=3)
    roof_tech(G, t2, bm + 16.0, 10, 3)
    # kontaktní stání T2: mosty a letadla (OSM bridge podél jihozápadní strany)
    jbs = [b for b in bridges if b['cls'] == 12 and b['w'] <= 20 and len(b['pts']) <= 4 and
           np.hypot(*(np.array(b['pts'][-1]) - np.array(b['pts'][0]))) < 34]
    tails = [('cihla', 1.1), ('sklo_modre', 0.9), ('zluta_znacka', 1.0), ('bridlice', 1.0), ('cihla', 0.8), ('zelen', 1.0),
             ('ocel', 0.8), ('bila_znacka', 1.0)]
    G.part('nastupni_mosty')
    planes = []
    rings = [t2, HALA, PRST_Z, PRST_SZ, PRST_S]
    for i, b in enumerate(jbs):
        pa, pb = np.array(b['pts'][0], float), np.array(b['pts'][-1], float)
        # konec u budovy (rotunda) = bod blíž k obrysu terminálu nebo prstu
        if _dist_rings(pb, rings) < _dist_rings(pa, rings):
            pa, pb = pb, pa
        gy = ter(*pb)
        jet_bridge(G, tuple(pa), tuple(pb), gy + 4.6, gy - 0.3)
        if (i * 7) % 10 < 5:            # obsazenost stání ~50 %
            # letadlo nosem kolmo k fasádě (normála z nejbližšího bodu obrysu), přední levé dveře u kabiny mostu,
            # trup na straně odvrácené od rotundy (mosty v Ruzyni vedou šikmo podél fasády)
            q = _near_pt(pb, rings)
            n_out = (pb - q) / (np.linalg.norm(pb - q) or 1)
            t = (pb - pa) - np.dot(pb - pa, n_out) * n_out
            t = t / (np.linalg.norm(t) or 1)
            c = pb + t * 2.6 + n_out * 13.0
            ax = -n_out
            planes.append((tuple(c), math.degrees(math.atan2(ax[1], ax[0])), tails[i % len(tails)], ter(*c)))
    G.part('letadla')
    for c, deg, tl, gy in planes:
        plane(G, c, deg, tl, ground=gy + 0.1, stripe=(tl[0], 0.9))
    # ---------------- spojovací hala a T1
    hb0, hbm = base_of(HALA)
    G.part('hala_t1')
    glass_hall(G, HALA, hbm + 5.5, hbm + 16.5, hb0, m_glass=('sklo_zelene', 0.95), fh=5.5, mull=3.2, plinth=('beton_tmavy', 1.0))
    roof_tech(G, HALA, hbm + 16.5, 22, 5)
    G.part('t1_hala_vyvysena')
    r = ring0(parts['w/480219569'])
    G.prism(r, hbm + 16.5, hbm + 27.0, ('sklo_modre', 1.05), mtop=('plech', 1.1))
    if lo:
        g4.mullions(G, r, hbm + 16.5, hbm + 27.0, 2.6, 'ocel_svetla', w=0.14, off=0.08)
        for yy in (hbm + 20.0, hbm + 23.5):
            g4.band(G, r, yy, yy + 0.4, 'ocel_svetla', off=0.1)
    G.part('t1_prucelni_oblouk')
    r = ring0(parts['w/480219572'])
    c, ang, L, W = g4.pca_axis(r)
    tb0, tbm = base_of(r)
    with G.at(Frame.axis(c, ang)):
        G.prism(rect(-L / 2, -W / 2, L / 2, W / 2), hbm + 15.0, tbm + 19.0, ('omitka_bila', 1.0), top=False)
        if lo:
            g4.band(G, rect(-L / 2, -W / 2, L / 2, W / 2), tbm + 16.8, tbm + 18.4, ('sklo', 1.1), off=0.06)
        barrel(G, -L / 2, L / 2, -W / 2, W / 2, tbm + 19.0, 6.0, ('ocel_svetla', 1.12), n=8 if lo else 3, ends=('omitka_bila', 1.0),
               ribs=8.0 if lo else 0)
    if lo:
        G.part('t1_napis')
        a, b = np.array(T1_FRONT[0]), np.array(T1_FRONT[1])
        d = (b - a) / np.linalg.norm(b - a)
        nrm = np.array([d[1], -d[0]])
        m = (a + b) / 2 + nrm * 0.6
        for k in range(5):              # nápis PRAHA na střeše průčelí (fotka 01): pět bílých bloků
            p = m + d * (k - 2) * 4.2
            G.box((p[0], hbm + 16.5, p[1]), (3.0, 3.0, 0.4), 'bila_znacka')
    # stříšky před T1 (OSM building=roof, layer 1/2)
    G.part('t1_pristresky')
    for pid, hh in (('w/893795901', 10.5), ('w/900798517', 13.0)):
        r = ring0(parts[pid])
        rb0, rbm = base_of(r)
        G.prism(r, rbm + hh - 0.8, rbm + hh, ('ocel_svetla', 1.05), mtop=('sklo_modre', 1.15), bottom=True)
        c, ang, L, W = g4.pca_axis(r)
        with G.at(Frame.axis(c, ang)):
            n = max(2, int(L / 14))
            for i in range(n + 1):
                u = -L / 2 + L * i / n
                G.prism(ngon((u, 0.0), 0.45, 8 if lo else 4), rb0, rbm + hh - 0.8, ('ocel', 1.0), top=False)
    # ---------------- prsty
    for nm, ring in (('prst_zapadni', PRST_Z), ('prst_severozapadni', PRST_SZ), ('prst_severni', PRST_S)):
        pb0, pbm = base_of(ring)
        pier(G, nm, ring, 11.5, pb0, pbm)
    # ---------------- estakáda (OSM bridge, silnice a lávka)
    G.part('estakada')
    for b in bridges:
        if b['cls'] == 9 and b['w'] <= 35:
            P = [tuple(p) for p in b['pts'] if CLIP[0] <= p[0] <= CLIP[2] and CLIP[1] <= p[1] <= CLIP[3]]
            if len(P) >= 2:
                estakada(G, P, 9.0, 6.6)
    G.part('lavka')
    for b in bridges:
        if b['cls'] == 12 and np.hypot(*(np.array(b['pts'][-1]) - np.array(b['pts'][0]))) > 100:
            estakada(G, b['pts'], 5.0, 6.6, step_col=24.0, walk=True)
    # ---------------- drobné stavby u severního prstu (OSM building=roof)
    G.part('drobne')
    for pid, h in (('w/1380113138', 7.0), ('w/1380113139', 7.0), ('w/1432587342', 7.0), ('w/1167558293', 4.0)):
        r = ring0(parts[pid])
        rb0, rbm = base_of(r)
        G.prism(r, rb0, rbm + h, ('ocel_svetla', 0.95), mtop=('plech_tmavy', 1.0))
    # ---------------- řídicí věž
    tower(G, parts)


def tower(G, parts):
    """Řídicí věž: podnož (RÚIAN 22016678), blok s pásy oken (OSM 37 m, 10 podlaží), užší dřík, kabina se šikmým sklem,
    bílý límec, radom a stožár (fotka 03)."""
    lo = G.lod == 0
    G.part('ridici_vez')
    pod = [(4, -24), (28, -3), (10, 16), (1, 7), (-2, 11), (-7, 7), (-4, 3), (-13, -6)]
    b0, bm = base_of(pod)
    G.prism(pod, b0, bm + 8.0, ('beton', 1.02), mtop=('plech', 1.1))
    if lo:
        g4.band(G, pod, bm + 1.0, bm + 3.2, ('sklo', 1.1), off=0.06)
        g4.band(G, pod, bm + 4.6, bm + 6.8, ('sklo', 1.1), off=0.06)
    blk = kit.simplify_ring(ring0(parts['w/480219579']), 0.4)
    G.prism(blk, bm + 8.0, bm + 30.0, ('omitka_bila', 0.96), mtop=('plech', 1.1))
    if lo:
        for f in range(7):
            ya = bm + 9.0 + f * 3.0
            g4.band(G, blk, ya, ya + 1.5, ('sklo', 1.15), off=0.06)
    cc = (5.5, -1.8)
    n_sh = 16 if lo else 8
    G.prism(ngon(cc, 4.4, n_sh), bm + 30.0, bm + 37.0, ('omitka_bila', 0.98), top=False)
    if lo:
        g4.band(G, ngon(cc, 4.4, n_sh), bm + 32.0, bm + 35.0, ('sklo', 1.1), off=0.05)
    G.frustum(ngon(cc, 4.4, 16), bm + 37.0, ngon(cc, 6.6, 16), bm + 38.6, ('omitka_bila', 1.0), top=False)
    G.frustum(ngon(cc, 6.6, 16), bm + 38.6, ngon(cc, 7.2, 16), bm + 42.2, ('sklo', 1.25), top=False)
    if lo:
        for q in range(16):
            a_ = 2 * math.pi * q / 16
            G.rod((cc[0] + 6.62 * math.cos(a_), bm + 38.6, cc[1] + 6.62 * math.sin(a_)),
                  (cc[0] + 7.22 * math.cos(a_), bm + 42.2, cc[1] + 7.22 * math.sin(a_)), 0.09, 'ocel', seg=3)
    G.frustum(ngon(cc, 7.5, 16), bm + 42.2, ngon(cc, 6.2, 16), bm + 43.4, ('omitka_bila', 1.05), mtop=('plech', 1.1))
    G.lathe(cc, [(1.6, bm + 43.4), (1.7, bm + 44.4), (1.2, bm + 45.4), (0.0, bm + 45.8)], ('bila_znacka', 1.0), seg=10 if lo else 5)
    G.prism(ngon((cc[0] + 3.5, cc[1] + 2.0), 0.18, 4), bm + 43.4, bm + 48.0, ('ocel_svetla', 1.0), mtop='cihla')
    if lo:
        G.rod((cc[0] - 3.5, bm + 43.4, cc[1] - 2.0), (cc[0] - 3.5, bm + 46.4, cc[1] - 2.0), 0.08, 'ocel', seg=3)
