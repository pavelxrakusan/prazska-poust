"""Žižkovský vysílač (Mahlerovy sady, V. Aulický a J. Kozák, 1985–92), přepracováno podle fotografií.

Skutečné údaje (Wikipedie cs/en, stránky provozovatele Tower Park Praha): výška 216 m, tři ocelové tubusy,
hlavní (anténní) Ø 6,4 m do 134 m, dva vedlejší Ø 4,8 m (zde s mírnou rezervou podle fotek), kabiny ve třech patrech:
restaurace a hotel ~63–72 m, vyhlídka ~93 m, horní technické kabiny ~102–111 m; nad hlavním tubusem bílý válec
s rastrem laminátových panelů (134–180 m), ocelová příhrada a červenobílý stožár do 216 m.
Kabiny nejsou na jednotlivých tubusech, ale vždy mezi dvěma tubusy (na hranách trojúhelníku) a vybíhají daleko ven
(fotky 00 a 01, dnešní model z IPR má stejný půdorys). Miminka Davida Černého (2000): tmavé postavy ~3,5 m.
Osy: x východ, z jih. Tubus A (hlavní) na západě, B na severovýchodě, C na jihovýchodě.
Výška: dnešní model měl 221,7 m (nepřesný model IPR), skutečnost 216 m (−2,6 %)."""
import math

import numpy as np

import kit_g4 as g4
from kit import Frame, ngon

ID = 'zizkov_vysilac'
BUDGET = 30000
SOURCE = 'vlastní model (tools/blender/dominanty/zizkov_vysilac.py) podle fotografií a veřejných údajů; poloha z IPR Praha'
ATTRIBUTION = 'poloha a půdorys: IPR Praha (CC BY 4.0), © přispěvatelé OpenStreetMap (ODbL 1.0); vlastní model'

TUBES = {'A': (3.45, -18.4, 3.2, 134.0), 'B': (12.5, -25.4, 2.55, 133.0), 'C': (12.5, -14.8, 2.55, 133.0)}
CEN = tuple(np.mean([[t[0], t[1]] for t in TUBES.values()], axis=0))
TOP = 216.0
CYL = (134.0, 180.0, 3.95)          # bílý válec: od, do, poloměr (o kus silnější než tubus, fotky 01, 02)
# patra kabin: (y0, y1, hloubka ven od hrany, šířka podél hrany)
LEVELS = [(63.0, 76.0, 14.5, 16.0), (92.0, 103.0, 12.0, 14.5), (104.0, 115.0, 12.0, 14.5)]   # fotky 01, 02
EDGES = (('A', 'B'), ('B', 'C'), ('C', 'A'))

VIEWS = {
    'zapad': dict(target=(9, 105, -19), az=272, el=4, dist=520, lens=50),
    'jih': dict(target=(9, 105, -19), az=195, el=6, dist=520, lens=50),
    'kabiny': dict(target=(9, 88, -19), az=230, el=10, dist=110, lens=45),
    'miminka': dict(target=(8, 42, -19), az=165, el=8, dist=75, lens=45),
    'vrchol': dict(target=(4, 180, -18), az=230, el=8, dist=110, lens=50),
}
REFS = {'00_front': dict(target=(9, 104, -19), az=276, el=-16.5, dist=350, lens=50),
        '01_side': dict(target=(9, 112, -19), az=196, el=-17, dist=330, lens=46),
        '02_aerial': dict(target=(9, 96, -19), az=262, el=-1.5, dist=2500, lens=168),
        '03_detail': dict(target=(9, 105, -19), az=205, el=-33, dist=190, lens=30)}


def _edge_frame(p, q, y=0.0):
    """Rámec kabiny na hraně p–q: u podél hrany, v ven od středu trojúhelníku, počátek ve středu hrany."""
    a, b = np.array(TUBES[p][:2]), np.array(TUBES[q][:2])
    m = (a + b) / 2
    d = b - a
    deg = math.degrees(math.atan2(d[1], d[0]))
    v = np.array([-math.sin(math.radians(deg)), math.cos(math.radians(deg))])
    if float(v @ (m - np.array(CEN))) < 0:
        deg += 180.0
    return Frame.axis((float(m[0]), float(m[1])), deg, y)


def pod(G, name, p, q, y0, y1, depth, width):
    """Kabina: masivní bílá „krabice“ se zaoblenými rohy, podbitím a pásem oken; hrana tubusů prochází jejím vnitřkem."""
    G.part(name)
    lo = G.lod == 0
    h = y1 - y0
    v0, v1 = -2.2, depth
    W = width / 2
    n = 5 if lo else 2
    step = (max(1, int(width / 2.6)), max(1, int(depth / 2.6))) if lo else None

    def ring(t):
        return g4.rrect(-W + t, v0 + t, W - t, v1 - t, (2.2 - t * 0.5, 2.2 - t * 0.5, 4.2 - t, 4.2 - t), n=n, step=step)
    wb0, wb1 = (0.34, 0.56) if h > 12 else (0.36, 0.6)     # pás oken (dolní polovina u restaurace)
    if lo:
        prof = [(0.0, 2.3), (0.05, 1.2), (0.12, 0.45), (0.2, 0.08), (wb0 - 0.03, 0.0), (wb0, 0.0), (wb0, 0.45),
                (wb1, 0.45), (wb1, 0.0), (wb1 + 0.03, 0.0), (0.9, 0.0), (0.96, 0.3), (1.0, 0.95)]
        mats = [('ocel_svetla', 0.86), ('ocel_svetla', 0.9), ('ocel_svetla', 0.95), 'ocel_svetla', ('plech', 1.25),
                ('ocel_svetla', 0.8), ('sklo_zelene', 0.62), ('ocel_svetla', 0.8), ('plech', 1.25), 'ocel_svetla',
                'ocel_svetla', 'ocel_svetla']
    else:
        prof = [(0.0, 1.6), (0.15, 0.2), (wb0, 0.0), (wb1, 0.0), (0.95, 0.0), (1.0, 0.8)]
        mats = ['ocel_svetla', 'ocel_svetla', ('sklo_zelene', 0.62), 'ocel_svetla', 'ocel_svetla']
    rings = [ring(t) for _f, t in prof]
    ys = [y0 + f * h for f, _t in prof]
    with G.at(_edge_frame(p, q)):
        g4.loft(G, rings, ys, mats, cap_top='plech', cap_bot=('ocel_svetla', 0.8))
        if lo:
            # svislé sloupky v pásu oken a vodorovné spáry plechu
            rg = ring(0.45)
            ya, yb = y0 + wb0 * h, y0 + wb1 * h
            for i, (pu, pv) in enumerate(rg):
                if i % 2:
                    continue
                c = np.array([pu, pv])
                nb = np.array(rg[(i + 1) % len(rg)]) - np.array(rg[i - 1])
                nrm = np.array([nb[1], -nb[0]]) / (np.linalg.norm(nb) or 1)
                o = c + nrm * 0.42
                G.poly_away([(c[0], ya, c[1]), (o[0], ya, o[1]), (o[0], yb, o[1]), (c[0], yb, c[1])], 'ocel_svetla',
                            (c[0] + nb[0], (ya + yb) / 2, c[1] + nb[1]))
            for f in (0.25, 0.78, 0.86):
                g4.band(G, ring(0.0), y0 + f * h, y0 + f * h + 0.18, ('plech', 1.1), off=0.04)
            if name.endswith('3'):
                tech_deck(G, ring, y1, depth, W)


def tech_deck(G, ring, y, depth, W):
    """Technická patra nad horními kabinami: ocelová klec, zábradlí, paraboly a panelové antény (tmavý pás na fotkách)."""
    r0 = ring(1.4)
    G.prism(r0, y + 0.0, y + 0.5, 'ocel', mtop=('plech', 0.9))
    yt = y + 12.5
    for i, (pu, pv) in enumerate(r0):
        if i % 3 == 0:
            G.rod((pu, y + 0.5, pv), (pu, yt, pv), 0.12, 'ocel', seg=4)
    for yy in (y + 4.4, y + 8.6, yt):
        g4.band(G, r0, yy - 0.35, yy, 'ocel', off=0.0)
        G.prism(r0, yy, yy + 0.12, 'ocel', mtop=('ocel', 0.8), walls=False)
    g4.railing(G, r0, yt, h=1.1, pitch=3.0, m='ocel')
    for k in range(6):
        t = (k + 0.5) / 6
        uu = -W + 1.5 + t * (2 * W - 3.0)
        fwd = (0.15 * (t - 0.5), 0.0, 1.0)
        g4.dish(G, (uu, y + 2.4 + 4.3 * (k % 3), depth - 1.0), fwd, 0.8 + 0.3 * (k % 3), 'bila_znacka', seg=8)
    for k in range(5):
        uu = -W + 2.0 + k * (2 * W - 4.0) / 4
        G.box((uu, y + 4.6 + 4.2 * (k % 2), depth - 1.6), (0.7, 2.6, 0.35), 'ocel_svetla')


def baby(G, name, tube, ang_deg, y, k=1.3, tilt=0.0):
    """Miminko (D. Černý) lezoucí po tubusu hlavou vzhůru: trup, velká hlava, pokrčené ruce a nohy; tmavý bronz."""
    cx, cz, r, _ = TUBES[tube]
    a = math.radians(ang_deg)
    n = np.array([math.cos(a), 0.0, math.sin(a)])
    t = np.array([-math.sin(a), 0.0, math.cos(a)])
    up = np.array([0.0, 1.0, 0.0])
    up2 = up * math.cos(tilt) + t * math.sin(tilt)
    t2 = np.cross(up2, n)
    base = np.array([cx, y, cz]) + n * r
    m = ('socha_tmava', 0.62)
    G.part(name)

    def P(s, h, d):
        return base + t2 * s * k + up2 * h * k + n * d * k
    g4.ellipsoid(G, P(0, 1.25, 0.42), 0.5 * k, 0.95 * k, 0.4 * k, m, seg=8, rings=5, ax=(t2, up2, n))
    g4.ellipsoid(G, P(0, 2.5, 0.5), 0.46 * k, 0.5 * k, 0.46 * k, m, seg=8, rings=5, ax=(t2, up2, n))
    for sd in (-1, 1):
        sh, el, hd = P(sd * 0.42, 1.85, 0.4), P(sd * 0.95, 2.15, 0.55), P(sd * 0.85, 2.75, 0.18)
        G.rod(sh, el, 0.17 * k, m, seg=5)
        G.rod(el, hd, 0.15 * k, m, seg=5)
        hip, kn, ft = P(sd * 0.3, 0.55, 0.38), P(sd * 0.9, 0.35, 0.62), P(sd * 0.55, -0.55, 0.2)
        G.rod(hip, kn, 0.22 * k, m, seg=5)
        G.rod(kn, ft, 0.17 * k, m, seg=5)


BABIES = [('A', 200, 24.0, 0.15), ('A', 135, 47.0, -0.1), ('A', 250, 80.0, 0.0), ('A', 165, 85.0, 0.2),
          ('B', 300, 33.0, -0.15), ('B', 20, 52.0, 0.1), ('B', 260, 79.0, 0.0),
          ('C', 60, 28.0, 0.1), ('C', 330, 44.0, -0.2), ('C', 100, 82.0, 0.15)]


def build(G, ctx):
    lo = G.lod == 0
    seg = 28 if lo else 8
    # --- vstupní pavilon mezi tubusy (prosklené přízemí)
    G.part('vstup')
    hub = [(0.2, -22.6), (9.5, -30.0), (16.2, -24.5), (16.2, -15.6), (9.5, -9.8), (0.2, -14.4)]
    G.prism(hub, 0.0, 0.6, 'beton_tmavy', mtop='beton')
    G.prism([(p[0] * 0.98 + 0.2, p[1] * 0.98 - 0.4) for p in hub], 0.6, 4.6, ('sklo', 1.1), top=False)
    G.prism(hub, 4.6, 5.8, 'ocel_svetla', mtop=('plech', 1.1))
    if lo:
        g4.mullions(G, hub, 0.6, 4.6, 1.8, 'ocel_svetla', w=0.14, off=-0.3)
    # --- tubusy (hladký světle šedý plech, jen pár spár)
    for k, (cx, cz, r, top) in TUBES.items():
        G.part('tubus_' + k)
        G.prism(ngon((cx, cz), r, seg), 0.0, top, ('ocel_svetla', 1.04), top=(k == 'A'))
        if lo:
            for yy in (5.8, 30.0, 56.0, 82.0, 116.0):
                G.prism(ngon((cx, cz), r + 0.04, seg), yy, yy + 0.16, ('ocel_svetla', 0.84), top=False)
        if k != 'A':   # vedlejší tubusy končí oblou čepičkou (fotka 01)
            G.lathe((cx, cz), [(r, top), (r * 0.92, top + 0.9), (r * 0.7, top + 1.7), (r * 0.35, top + 2.25), (0.0, top + 2.4)],
                    ('ocel_svetla', 1.04), seg=seg)
    # --- kabiny ve třech patrech na hranách trojúhelníku
    for li, (y0, y1, dep, wid) in enumerate(LEVELS):
        for p, q in EDGES:
            pod(G, 'kabina_%s%s_%d' % (p.lower(), q.lower(), li + 1), p, q, y0, y1, dep, wid)
    # --- spojovací plošiny mezi tubusy nad horními kabinami (technika)
    G.part('technika_stred')
    tri = [(TUBES[k][0], TUBES[k][1]) for k in 'ABC']
    G.prism(tri, 115.0, 116.0, 'ocel', mtop='plech')
    if lo:
        for yy in (119.5, 123.6, 127.5):
            G.prism(tri, yy, yy + 0.4, 'ocel', mtop='plech')
        for k in 'BC':
            cx, cz, r, top = TUBES[k]
            for i in range(4):
                a = math.radians(30 + 90 * i)
                g4.dish(G, (cx + (r + 0.9) * math.cos(a), 121.0 + 3 * (i % 2), cz + (r + 0.9) * math.sin(a)),
                        (math.cos(a), 0, math.sin(a)), 0.9, 'bila_znacka')
    # --- válec nad hlavním tubusem: bílé laminátové panely (pyramidové „polštáře“ v posunutých řadách)
    G.part('valec')
    cx, cz = TUBES['A'][0], TUBES['A'][1]
    yA, yB, R = CYL
    G.lathe((cx, cz), [(3.6, yA - 1.2), (4.0, yA - 0.6), (4.0, yA + 0.4), (R, yA + 0.6)], 'ocel', seg=seg)
    nseg = 18 if lo else 10
    G.prism(ngon((cx, cz), R, nseg), yA + 0.6, yB, ('omitka_bila', 1.02), top=False)
    if lo:
        rows = int((yB - yA - 1.0) / 1.85)
        dy = (yB - yA - 1.0) / rows
        for j in range(rows):
            ya = yA + 0.8 + j * dy
            yb = ya + dy - 0.12
            for i in range(nseg):
                a0 = 2 * math.pi * (i + 0.5 * (j % 2)) / nseg
                a1 = 2 * math.pi * (i + 1 + 0.5 * (j % 2)) / nseg
                am = (a0 + a1) / 2
                Rp = R + 0.03
                p00 = (cx + Rp * math.cos(a0), ya, cz + Rp * math.sin(a0))
                p10 = (cx + Rp * math.cos(a1), ya, cz + Rp * math.sin(a1))
                p11 = (cx + Rp * math.cos(a1), yb, cz + Rp * math.sin(a1))
                p01 = (cx + Rp * math.cos(a0), yb, cz + Rp * math.sin(a0))
                ap = (cx + (R + 0.42) * math.cos(am), (ya + yb) / 2, cz + (R + 0.42) * math.sin(am))
                ctr = (cx, (ya + yb) / 2, cz)
                for e0, e1 in ((p00, p10), (p10, p11), (p11, p01), (p01, p00)):
                    G.poly_away([e0, e1, ap], ('omitka_bila', 0.98 if (i + j) % 2 else 1.03), ctr)
        for yy in (yA + 15.5, yA + 31.0):
            G.prism(ngon((cx, cz), R + 0.08, nseg), yy, yy + 0.25, ('beton', 0.95), top=False)
    G.lathe((cx, cz), [(R + 0.1, yB), (R + 0.1, yB + 1.1), (2.6, yB + 1.6), (2.0, yB + 1.8)], ('zlato', 0.62), seg=nseg)
    # --- příhradový nástavec 182–194 m
    G.part('prihrada')
    y0, y1 = yB + 1.8, 194.0
    G.prism(ngon((cx, cz), 0.9, 8), y0, y1, 'ocel', top=False)
    for kk in range(4):
        a_ = math.pi / 4 + kk * math.pi / 2
        p0 = (cx + 1.7 * math.cos(a_), y0, cz + 1.7 * math.sin(a_))
        p1 = (cx + 1.0 * math.cos(a_), y1, cz + 1.0 * math.sin(a_))
        G.rod(p0, p1, 0.13, 'ocel', seg=4)
        if lo:
            a2 = a_ + math.pi / 2
            for s in range(3):
                f0, f1 = s / 3, (s + 1) / 3
                ra, rb = 1.7 - 0.7 * f0, 1.7 - 0.7 * f1
                ya, yb = y0 + (y1 - y0) * f0, y0 + (y1 - y0) * f1
                G.rod((cx + ra * math.cos(a_), ya, cz + ra * math.sin(a_)), (cx + rb * math.cos(a2), yb, cz + rb * math.sin(a2)),
                      0.05, 'ocel', seg=3)
    for yy in (y0 + 4.0, y1 - 0.4):
        G.prism(ngon((cx, cz), 2.0 if yy < y1 - 1 else 1.4, 10), yy, yy + 0.35, 'ocel', mtop='plech')
    # --- červenobílý stožár 194–216 m
    G.part('stozar')
    nseg_m = 8
    hs = (TOP - y1) / nseg_m
    for i in range(nseg_m):
        ya = y1 + i * hs
        ra = 0.75 - 0.25 * i / nseg_m
        rb = 0.75 - 0.25 * (i + 1) / nseg_m
        m = 'cihla' if (nseg_m - 1 - i) % 2 == 0 else 'bila_znacka'
        G.frustum(ngon((cx, cz), ra, 10 if lo else 5), ya, ngon((cx, cz), rb, 10 if lo else 5), ya + hs,
                  (m, 1.25) if m == 'cihla' else m, mtop='cihla')
    # --- Miminka
    if lo:
        for i, (tb, ang, yy, tl) in enumerate(BABIES):
            baby(G, 'miminko_%d' % (i + 1), tb, ang, yy, tilt=tl)
