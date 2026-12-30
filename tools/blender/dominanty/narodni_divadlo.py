"""Národní divadlo (vlastní model, G2; Josef Zítek 1881, Josef Schulz 1883).

Novorenesanční budova z hořického pískovce na nábřeží: bosované přízemí s okny v obloucích, piano nobile s
oblouky mezi pilastry, horní patro, kladí, balustráda se sochami. Jižní průčelí k Národní třídě s lodžií
(pět arkád se sloupy) a pylony s trigami (vozatajové se třemi koni) na nárožích. Nad hledištěm a jevištěm velká
zaoblená mansardová střecha (tmavě modrá se zlatými hvězdami) se zlatým hřebenovým věncem (koruna),
nad předními trakty měděné valby. Půdorys a výšky podle OSM (building:part) a dnešního modelu IPR.
"""
import math

import numpy as np

import kit
import kit_g2 as K
from kit import Frame, ngon, rect, wall_box

SOURCE = 'vlastní model (tools/blender/dominanty/narodni_divadlo.py); půdorys a výšky podle IPR Praha a OpenStreetMap'
ATTRIBUTION = 'data base © IPR Praha; © přispěvatelé OpenStreetMap'
BUDGET = 60000

STONE = 'g2_piskovec_tmavy'
TRIM = 'g2_piskovec_nd'
EAVE = 24.6

MAIN = [(-15.6, -54.5), (-15.9, -47.9), (-16.0, -34.9), (-14.4, -12.4), (-14.8, -12.3), (-13.9, 0.7), (-12.8, 0.6),
        (-11.3, 9.6), (-8.0, 23.6), (-4.9, 36.6), (-5.3, 36.6), (-3.6, 44.0), (16.8, 42.9), (17.5, 35.4), (18.2, 24.4),
        (20.5, 3.5), (19.9, 3.4), (20.0, -0.1), (20.6, -0.1), (21.3, -20.4), (22.0, -43.4), (21.4, -43.5), (21.5, -50.0),
        (15.8, -50.9), (3.5, -52.3), (-8.9, -53.7)]
NORTH = [(-8.1, -60.4), (-8.9, -53.7), (3.5, -52.3), (15.8, -50.9), (16.6, -57.6)]
BIG_ROOF = [(-12.3, -48.4), (-8.4, -0.5), (15.2, -1.4), (15.9, -45.5)]
CROWN_OUT = [(-5.5, -40.6), (-3.6, -9.1), (7.5, -8.7), (7.9, -39.2)]
CROWN_IN = [(-4.9, -39.9), (7.2, -38.6), (6.7, -9.5), (-2.9, -9.7)]
MID_ROOF = [(-11.3, 5.4), (-7.4, 23.9), (16.9, 24.9), (19.2, 4.2), (-8.4, 4.7)]
FRONT_ROOF = [(-7.4, 23.9), (-2.5, 43.4), (15.6, 42.2), (16.9, 24.9)]
TRANS_ROOF = [(-8.4, -0.5), (-8.4, 4.7), (19.2, 4.2), (15.2, -1.4)]

VIEWS = {
    'od_reky': dict(target=(3, 22, -5), az=262, el=10, dist=150, lens=40),
    'narodni': dict(target=(6, 18, 40), az=200, el=10, dist=85, lens=40),
    'strecha': dict(target=(3, 38, -25), az=240, el=28, dist=95, lens=50),
    'jz_300': dict(target=(3, 25, 0), az=230, el=14, dist=300, lens=80),
}
REFS = {
    # kamery podle fotek: stanoviště ~1,7 m nad zemí (u leteckých výška letadla), směr a ohnisko odhadnuté z perspektivy
    '01_front': dict(target=(5, 18, 30), az=212, el=-12, dist=78, lens=24),
    '02_side': dict(target=(3, 20, 0), az=268, el=2, dist=330, lens=70),
}


def palace(G, L, statues=True):
    """Fasáda dlouhých stran: sokl, bosované přízemí, piano nobile s oblouky a pilastry, horní patro, kladí."""
    G.quad((0, -0.5, 0), (L, -0.5, 0), (L, 1.4, 0), (0, 1.4, 0), 'zula', 6.0)
    K.rustic(G, L, 1.4, 8.4, STONE, step=0.7)
    G.quad((0, 8.4, 0), (L, 8.4, 0), (L, EAVE, 0), (0, EAVE, 0), STONE, 5.0)
    if L < 3.0:
        return
    n = max(1, int(round(L / 4.0)))
    S = K.bays(L, n, 0.3)
    for i, s in enumerate(S):
        K.win(G, s, 2.6, 1.6, 4.0, 'round', m_trim=TRIM, frame=0.2, sill=False)
        K.win(G, s, 10.0, 1.9, 5.4, 'round', m_trim=TRIM, frame=0.3, head=None)
        K.win(G, s, 17.4, 1.5, 2.4, m_trim=TRIM, frame=0.18, head='cornice')
    if G.lod == 0:
        K.band(G, L, 9.1, 0.7, 0.5, TRIM)
        K.band(G, L, 16.6, 0.35, 0.25, TRIM)
        K.pilaster_row(G, [0.4, L - 0.4] + [(S[i] + S[i + 1]) / 2 for i in range(len(S) - 1)], 9.1, 21.0, w=0.62, d=0.22, m=TRIM)
        wall_box(G, 0.0, L, 21.0, 22.6, 0.0, 0.3, TRIM, ends=False)        # kladí s vlysem
        K.cornice_wall(G, L, EAVE, 1.4, 1.0, TRIM)
        K.balustrade(G, 0.3, L - 0.3, EAVE, 1.1, -0.4, 0.2, TRIM, step=0.45, posts=4.0)
        if statues and L > 8:
            for s in S[1::2]:
                K.figure(G, (s, -0.1), EAVE + 1.1, 2.4, 'socha_tmava', facing=(0, 1))


def loggia(G, L):
    """Jižní průčelí k Národní třídě: tři vstupy, lodžie s pěti arkádami a sloupy, atika se sochami Apollóna a Múz."""
    G.quad((0, -0.5, 0), (L, -0.5, 0), (L, 1.4, 0), (0, 1.4, 0), 'zula', 6.0)
    K.rustic(G, L, 1.4, 8.4, STONE, step=0.7)
    G.quad((0, 8.4, 0), (L, 8.4, 0), (L, EAVE, 0), (0, EAVE, 0), STONE, 5.0)
    for s in (L / 2 - 4.2, L / 2, L / 2 + 4.2):
        K.win(G, s, 1.4, 2.4, 5.0, 'round', m_glass='drevo', m_trim=TRIM, frame=0.3, sill=False, mull=False)
    # lodžie: pět oblouků (hluboké stíny) a sloupy před nimi
    w5 = (L - 6.0) / 5
    for i in range(5):
        s = 3.0 + w5 * (i + 0.5)
        K.win(G, s, 9.6, w5 - 1.0, 8.6, 'round', m_glass='cerna', m_trim=TRIM, frame=0.25, sill=False, mull=False)
    if G.lod == 0:
        wall_box(G, 2.6, L - 2.6, 8.4, 9.6, 0.0, 1.0, TRIM)
        for i in range(6):
            s = 3.0 + w5 * i
            K.column_free(G, (s, 0.7), 0.42, 9.6, 18.6, TRIM, seg=8)
        K.balustrade(G, 3.0, L - 3.0, 9.6, 1.1, 0.3, 1.0, TRIM, step=0.42)
        wall_box(G, 2.6, L - 2.6, 18.6, 20.4, 0.0, 1.1, TRIM)
        wall_box(G, 3.0, L - 3.0, 20.6, 21.5, 0.0, 0.25, 'zlato', ends=False)     # nápis NÁROD SOBĚ
        K.cornice_wall(G, L, EAVE, 1.4, 1.1, TRIM)
        # atika se sochami
        wall_box(G, 2.0, L - 2.0, EAVE, EAVE + 2.6, -0.6, 0.2, STONE)
        for s in np.linspace(4.5, L - 4.5, 5):
            K.figure(G, (s, -0.2), EAVE + 2.6, 2.6, 'socha_tmava', facing=(0, 1))
    # nárožní pylony s trigami
    for s in (1.3, L - 1.3):
        G.box((s, EAVE - 2.0, 0.2), (3.0, 5.6, 3.0), STONE)
        if G.lod == 0:
            G.box((s, EAVE + 3.6, 0.2), (3.5, 0.4, 3.5), TRIM)
        triga(G, s, EAVE + 4.0, 0.2)


def triga(G, s, y, n):
    """Triga: vůz, vozataj a tři koně (zjednodušeně, tmavý bronz)."""
    m = 'socha_tmava'
    G.box((s, y, n), (1.6, 0.9, 1.4), m)
    K.figure(G, (s, n - 0.2), y + 0.4, 2.4, m, facing=(0, 1), arms_up=True)
    if G.lod >= 1:
        G.box((s, y, n + 1.6), (2.4, 1.6, 1.6), m)
        return
    for k in (-0.75, 0.0, 0.75):
        c = (s + k, y, n + 1.9)
        G.box((c[0], y + 0.55, c[2]), (0.45, 0.6, 1.7), m)                # trup
        G.box((c[0], y + 0.9, c[2] + 0.9), (0.32, 0.8, 0.4), m)           # krk a hlava
        for dz in (-0.6, 0.6):
            G.box((c[0], y, c[2] + dz), (0.3, 0.6, 0.2), m)               # nohy


def walls(G):
    G.part('fasady')
    r = kit.ring_pos(kit.simplify_ring(MAIN, 0.5))
    n = len(r)
    for i in range(n):
        a, b = r[i], r[(i + 1) % n]
        du, dv = b[0] - a[0], b[1] - a[1]
        L = math.hypot(du, dv)
        if L < 0.3:
            continue
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        ins = (mid[0] - dv / L * 0.5, mid[1] + du / L * 0.5)
        with G.wall(a, b, 0.0, inside=ins):
            if mid[1] > 42.0 and L > 12:
                G.part('jizni_pruceli_lodzie')
                loggia(G, L)
                G.part('fasady')
            else:
                palace(G, L, statues=abs(du) < abs(dv))
    G.poly([(p[0], EAVE - 0.2, p[1]) for p in r[::-1]], 'plech_tmavy')
    G.part('severni_trakt')
    rn = kit.ring_pos(NORTH)
    for i in range(len(rn)):
        a, b = rn[i], rn[(i + 1) % len(rn)]
        du, dv = b[0] - a[0], b[1] - a[1]
        L = math.hypot(du, dv)
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if mid[1] > -54.0:
            continue     # společná stěna s hlavní budovou
        ins = (mid[0] - dv / L * 0.5, mid[1] + du / L * 0.5)
        with G.wall(a, b, 0.0, inside=ins):
            G.quad((0, -0.5, 0), (L, -0.5, 0), (L, 23.6, 0), (0, 23.6, 0), STONE, 5.0)
            K.rustic(G, L, 0.0, 6.0, STONE)
            for s in K.bays(L, max(1, int(L / 3.6)), 0.6):
                for y in (2.0, 8.0, 13.0, 18.0):
                    K.win(G, s, y, 1.3, 2.6 if y > 3 else 2.2, m_trim=TRIM, frame=0.15)
            if G.lod == 0:
                K.cornice_wall(G, L, 23.6, 1.0, 0.8, TRIM)
    G.poly([(p[0], 23.6, p[1]) for p in rn[::-1]], 'plech_tmavy')


def big_roof(G):
    """Zaoblená mansarda nad hledištěm a jevištěm (modrá se zlatými hvězdami) a zlatý hřebenový věnec."""
    G.part('strecha_hlediste')
    base = kit.ring_pos(BIG_ROOF)
    y0, y1 = EAVE + 0.4, 41.6
    prof = [(0.0, 0.0), (0.18, 0.32), (0.42, 0.6), (0.68, 0.82), (1.0, 1.0)]     # (podíl odsazení, podíl výšky)
    if G.lod >= 1:
        prof = [prof[0], prof[2], prof[-1]]
    ins = 7.4
    rings = []
    for f, _t in prof:
        rr = kit.offset_ring(base, ins * f) if f > 0 else kit.offset_ring(base, -0.3)
        rings.append(rr or base)
    for j in range(len(prof) - 1):
        G.frustum(rings[j], y0 + (y1 - y0) * prof[j][1], rings[j + 1], y0 + (y1 - y0) * prof[j + 1][1], 'g2_modra_strecha',
                  top=(j == len(prof) - 2), mtop='plech_tmavy', sub=6.0)
    if G.lod == 0:
        # zlaté hvězdy na střeše (řady drobných kosočtverců na spodním plášti)
        r0, r1 = rings[1], rings[2]
        ya, yb = y0 + (y1 - y0) * prof[1][1], y0 + (y1 - y0) * prof[2][1]
        for i in range(len(r0)):
            p0, q0 = np.asarray(r0[i]), np.asarray(r0[(i + 1) % len(r0)])
            p1, q1 = np.asarray(r1[i]), np.asarray(r1[(i + 1) % len(r1)])
            L = float(np.linalg.norm(q0 - p0))
            for t in np.linspace(0.06, 0.94, max(2, int(L / 2.2))):
                for f in (0.3, 0.7):
                    pa = p0 + (q0 - p0) * t
                    pb = p1 + (q1 - p1) * t
                    c = pa + (pb - pa) * f
                    yy = ya + (yb - ya) * f
                    _star(G, (c[0], yy, c[1]), q0 - p0, pb - pa, yb - ya)
    # věnec: zlatý ozdobný hřeben kolem plochého vrcholu (prolamovaná mříž s korunkami)
    G.part('zlaty_venec')
    co, ci = kit.ring_pos(CROWN_OUT), kit.ring_pos(CROWN_IN)
    yc0, yc1 = y1, 44.4
    G.prism(co, yc0, yc0 + 0.5, 'zlato', top=False)
    if G.lod >= 1:
        G.prism(co, yc0 + 0.5, yc1 - 0.6, 'zlato', top=False)
        return
    cen = np.mean(np.asarray(co), axis=0)
    for i in range(len(co) * 2):
        a, b = np.asarray(co[i % len(co)]), np.asarray(co[(i + 1) % len(co)])
        L = float(np.linalg.norm(b - a))
        mid = (a + b) / 2
        out = cen if i < len(co) else mid + (mid - cen) * 0.5      # druhý průchod: vnitřní líc mříže
        with G.at(Frame.wall(tuple(a), tuple(b), 0.0, out=tuple(out))):
            # mřížka: svislé pruty a oblouky, nahoře korunky (lilie)
            nb = int(L / 0.9)
            for k in range(nb + 1):
                s = L * k / nb
                wall_box(G, s - 0.07, s + 0.07, yc0 + 0.5, yc1 - 0.9, -0.08, 0.08, 'zlato')
                if k < nb:
                    s2 = L * (k + 0.5) / nb
                    G.pyramid(ngon((s2, 0.0), 0.16, 4, 45), yc1 - 0.9, (s2, yc1 + 0.2, 0.0), 'zlato')
            wall_box(G, 0.0, L, yc1 - 1.1, yc1 - 0.8, -0.1, 0.1, 'zlato')
            wall_box(G, 0.0, L, yc0 + 1.6, yc0 + 1.8, -0.1, 0.1, 'zlato')
    # korunky na nárožích věnce a lucerny (větrací vížky) na plochém vrcholu
    for p in co:
        G.lathe(p, [(0.5, yc0), (0.55, yc1 - 0.8), (0.75, yc1 - 0.4), (0.3, yc1 + 0.3), (0.0, yc1 + 0.8)], 'zlato', seg=8)
        G.sphere((p[0], yc1 + 1.0, p[1]), 0.22, 'zlato', seg=6, rings=3)


def _star(G, c, du, dv, dy):
    """Hvězda (kosočtverec) na šikmé ploše střechy, mírně nad ní."""
    u = np.array([du[0], 0.0, du[1]])
    u /= np.linalg.norm(u) or 1
    w = np.array([dv[0], dy, dv[1]])
    w /= np.linalg.norm(w) or 1
    nrm = np.cross(u, w)
    if nrm[1] < 0:
        nrm = -nrm
    p = np.asarray(c) + nrm * 0.05
    r = 0.32
    pts = [p + u * r, p + w * r, p - u * r, p - w * r]
    if np.dot(np.cross(pts[1] - pts[0], pts[2] - pts[0]), nrm) < 0:
        pts = pts[::-1]
    G.poly([tuple(q) for q in pts], 'zlato')


def other_roofs(G):
    G.part('strechy_predni')
    m = 'g2_med_svetla'
    kit.roof_ring(G, MID_ROOF, EAVE + 0.4, 7.8, m, inset=6.0, mtop='med', overhang=0.0)
    kit.roof_ring(G, FRONT_ROOF, EAVE + 0.4, 5.2, m, inset=5.0, mtop='med', overhang=0.0)
    kit.roof_ring(G, TRANS_ROOF, EAVE + 0.4, 6.0, m, inset=2.6, mtop='med', overhang=0.0)
    if G.lod == 0:
        # lyra a sousoší na štítu nad příčným traktem (zlatá lyra), světlíky
        G.box((5.5, EAVE + 6.4, 1.8), (1.2, 2.2, 0.3), 'zlato')
        for c in ((2.0, 14.0), (10.0, 14.5), (5.0, 33.0)):
            G.box((c[0], EAVE + 5.0, c[1]), (3.2, 1.2, 2.2), 'g2_sklo_hala')


def build(G, ctx):
    walls(G)
    big_roof(G)
    other_roofs(G)
