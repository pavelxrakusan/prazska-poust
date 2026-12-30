"""Rudolfinum (vlastní model, G2; Josef Zítek a Josef Schulz, 1885).

Novorenesanční budova ze světlého pískovce na Alšově nábřeží: bosované přízemí s okny v obloucích, piano nobile
s vysokými okny v obloucích mezi párovými pilastry, kladí, balustráda se sochami skladatelů a výtvarníků;
nárožní a středové rizality s jehlanovými měděnými střechami, nad Dvořákovou síní (jižní část se zaobleným
závěrem) mansardová střecha s vikýři, nad galerií (severní část) prosklené střechy. Půdorys a výšky podle OSM
a modelu IPR.
"""
import math

import numpy as np

import kit
import kit_g2 as K
from kit import Frame, ngon, rect, wall_box

SOURCE = 'vlastní model (tools/blender/dominanty/rudolfinum.py); půdorys a výšky podle IPR Praha a OpenStreetMap'
ATTRIBUTION = 'data base © IPR Praha; © přispěvatelé OpenStreetMap'
BUDGET = 60000

STONE = 'g2_rudolfinum'
TRIM = 'kamen_svetly'
EAVE = 18.2

OUTLINE = [(-25.6, 15.7), (-26.6, 15.2), (-17.8, -2.6), (-12.8, -0.5), (-11.0, -4.7), (-10.1, -6.8), (-15.8, -9.3),
           (-11.9, -18.4), (-10.8, -17.9), (-3.4, -37.5), (-2.5, -37.1), (1.1, -45.7), (0.0, -46.1), (4.0, -55.1),
           (24.0, -45.4), (24.9, -47.5), (36.4, -42.6), (35.5, -40.4), (46.8, -35.5), (47.3, -36.4), (56.3, -32.5),
           (52.4, -23.6), (51.3, -24.1), (46.0, -11.7), (46.7, -11.3), (45.4, -8.3), (44.6, -8.5), (39.1, 3.8),
           (40.3, 4.3), (36.5, 13.2), (30.7, 10.7), (27.9, 17.0), (32.8, 19.2), (29.6, 26.6), (35.4, 29.2), (30.7, 39.9),
           (25.0, 37.4), (21.9, 44.7), (17.0, 42.8), (13.7, 50.3), (5.5, 46.8), (5.7, 46.1), (-7.3, 42.6), (-13.1, 39.7),
           (-18.4, 35.6), (-18.6, 36.3), (-27.1, 32.8), (-23.9, 25.2), (-28.7, 23.1)]
HALL = [(-19.3, 27.9), (-17.3, 28.7), (-15.3, 31.2), (-11.4, 34.1), (-6.8, 36.7), (-1.1, 39.1), (4.5, 40.3), (8.3, 40.2),
        (10.3, 41.0), (21.5, 15.7), (-8.2, 2.8)]
GAL_GLASS = [(1.9, -14.3), (28.1, -2.8), (39.0, -27.6), (12.8, -39.1)]
MID_GLASS = [(-2.4, -4.4), (23.7, 6.9), (28.1, -2.8), (1.9, -14.3)]
N_RISALIT = [(20.5, -37.3), (32.0, -32.4), (35.5, -40.4), (36.4, -42.6), (24.9, -47.5), (24.0, -45.4)]
PAVS = [  # (střed, poloviční strana) nárožních pavilonů s jehlanovou střechou, osa 24°
    ((33.95, 6.85), 4.8), ((49.85, -30.0), 4.85), ((6.45, -48.65), 4.9), ((-9.35, -11.9), 4.9), ((25.1, 12.15), 3.0),
    ((-7.4, -1.85), 3.0)]
DEG = 24.0

VIEWS = {
    'od_reky': dict(target=(10, 14, 0), az=245, el=8, dist=130, lens=40),
    'nam_palacha': dict(target=(0, 15, 35), az=190, el=10, dist=95, lens=40),
    'shora': dict(target=(12, 10, -5), az=210, el=42, dist=180, lens=40),
    'sv': dict(target=(25, 12, -10), az=40, el=14, dist=150, lens=40),
    'jz_400': dict(target=(10, 18, 0), az=225, el=10, dist=400, lens=85),
}
REFS = {
    # kamery podle fotek: stanoviště ~1,7 m nad zemí (u leteckých výška letadla), směr a ohnisko odhadnuté z perspektivy
    '00_front': dict(target=(0, 10, -45), az=330, el=-11.5, dist=38, lens=26),
    '01_front': dict(target=(-7.5, 11, 36.5), az=212, el=-6.3, dist=85, lens=28),
}


def walk(ring):
    r = kit.ring_pos(ring)
    n = len(r)
    for i in range(n):
        a, b = r[i], r[(i + 1) % n]
        du, dv = b[0] - a[0], b[1] - a[1]
        L = math.hypot(du, dv)
        if L < 0.3:
            continue
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        yield a, b, L, (mid[0] - dv / L * 0.5, mid[1] + du / L * 0.5)


def facade(G, L, statues=True):
    G.quad((0, -0.5, 0), (L, -0.5, 0), (L, 1.2, 0), (0, 1.2, 0), 'zula', 6.0)
    K.rustic(G, L, 1.2, 7.4, STONE, step=0.66)
    G.quad((0, 7.4, 0), (L, 7.4, 0), (L, EAVE, 0), (0, EAVE, 0), STONE, 5.0)
    if L < 3.5:
        if G.lod == 0:
            K.cornice_wall(G, L, EAVE, 1.1, 0.9, TRIM)
        return
    n = max(1, int(round(L / 4.4)))
    S = K.bays(L, n, 0.4)
    for s in S:
        K.win(G, s, 2.4, 1.7, 3.8, 'round', m_trim=TRIM, frame=0.22, sill=False)
        K.win(G, s, 9.0, 2.0, 5.6, 'round', m_trim=TRIM, frame=0.3)
    if G.lod == 0:
        K.band(G, L, 8.1, 0.7, 0.5, TRIM)
        cols = [0.45, L - 0.45]
        for i in range(len(S) - 1):
            m = (S[i] + S[i + 1]) / 2
            cols += [m - 0.45, m + 0.45]
        K.pilaster_row(G, cols, 8.1, 15.6, w=0.5, d=0.22, m=TRIM)
        wall_box(G, 0.0, L, 15.6, 16.8, 0.0, 0.32, TRIM, ends=False)
        K.cornice_wall(G, L, EAVE, 1.3, 1.0, TRIM)
        K.balustrade(G, 0.3, L - 0.3, EAVE, 1.05, -0.4, 0.2, TRIM, step=0.44, posts=4.4)
        if statues and L > 8:
            for s in S:
                K.figure(G, (s, -0.1), EAVE + 1.05, 2.3, 'socha', facing=(0, 1))


def pavilion(G, c, h):
    """Nárožní rizalit: atika nad římsou a jehlanová měděná střecha s lucernou."""
    with G.at(Frame.axis(c, DEG)):
        r = rect(-h, -h, h, h)
        G.prism(r, EAVE - 0.3, 22.0, STONE, top=False)
        if G.lod == 0:
            for a, b, ins, nm in K.faces_of_rect(-h, -h, h, h):
                with G.wall(a, b, EAVE, inside=ins):
                    for s in K.bays(2 * h, 2 if h > 4 else 1, 0.5):
                        K.win(G, s, 0.8, 1.6, 2.2, 'flat', m_trim=TRIM, frame=0.18, sill=False)
            kit.cornice(G, r, 22.3, 0.7, 0.5, TRIM, steps=2)
        G.pyramid(rect(-h - 0.2, -h - 0.2, h + 0.2, h + 0.2), 22.3, (0.0, 25.4, 0.0), 'g2_med_svetla')
        if G.lod == 0 and h > 4:
            G.prism(ngon((0, 0), 0.6, 6), 24.9, 26.0, 'g2_med_svetla', top=False)
            G.sphere((0.0, 26.3, 0.0), 0.3, 'zlato', seg=6, rings=3)
            for cu, cv in ((-h, -h), (h, -h), (h, h), (-h, h)):
                K.vase(G, (cu * 0.92, cv * 0.92), 22.3, 1.4, TRIM)


def build(G, ctx):
    G.part('fasady')
    for a, b, L, ins in walk(kit.simplify_ring(OUTLINE, 0.4)):
        with G.wall(a, b, 0.0, inside=ins):
            facade(G, L)
    G.poly([(p[0], EAVE - 0.3, p[1]) for p in kit.ring_pos(OUTLINE)[::-1]], 'plech_tmavy')
    G.part('rizality')
    for c, h in PAVS:
        pavilion(G, c, h)
    G.part('dvorakova_sin')
    hall = kit.ring_pos(HALL)
    for a, b, L, ins in walk(hall):
        with G.wall(a, b, EAVE - 0.3, inside=ins):
            G.quad((0, 0, 0), (L, 0, 0), (L, 27.0 - EAVE + 0.3, 0), (0, 27.0 - EAVE + 0.3, 0), STONE, 5.0)
            if L > 3.0:
                for s in K.bays(L, max(1, int(L / 3.6)), 0.4):
                    K.win(G, s, 2.6, 1.4, 4.2, 'round', m_trim=TRIM, frame=0.15, sill=False, mull=False)
                if G.lod == 0:
                    K.cornice_wall(G, L, 27.0 - EAVE + 0.3, 0.7, 0.6, TRIM, steps=2)
    K.mansard(G, hall, 27.0, 31.6, 33.1, 1.6, 4.0, m='med', m_top='plech_tmavy', overhang=0.15)
    if G.lod == 0:
        for a, b, L, ins in walk(hall):
            if L < 8:
                continue
            d = np.array([b[0] - a[0], b[1] - a[1]]) / L
            nrm = np.array([d[1], -d[0]])
            a2, b2 = np.asarray(a) - nrm * 0.7, np.asarray(b) - nrm * 0.7
            with G.wall(tuple(a2), tuple(b2), 0.0, inside=tuple(np.asarray(ins) - nrm * 0.7)):
                for s in np.arange(2.5, L - 2.0, 4.0):
                    kit.lucarne(G, s, 27.6, 1.3, 1.8, 0.8, 1.1, m_roof='med', m_front='g2_med_svetla', m_win='sklo')
    G.part('sklenene_strechy')
    for ring, y0, y1 in ((GAL_GLASS, EAVE + 0.4, 28.6), (MID_GLASS, EAVE + 0.4, 25.0)):
        rg = kit.ring_pos(ring)
        G.prism(rg, EAVE - 0.3, y0 + 3.0, STONE, top=False)
        kit.roof_ring(G, rg, y0 + 3.0, y1 - y0 - 3.0, 'g2_sklo_hala', inset=5.0, mtop='g2_sklo_hala', overhang=0.2)
        if G.lod == 0:
            c = np.mean(np.asarray(rg), axis=0)
            for t in np.linspace(-0.8, 0.8, 7):
                p = np.asarray(rg[0]) + (np.asarray(rg[1]) - np.asarray(rg[0])) * (0.5 + t * 0.5)
                G.rod((p[0], y0 + 3.05, p[1]), (c[0] + (p[0] - c[0]) * 0.2, y1 - 0.1, c[1] + (p[1] - c[1]) * 0.2), 0.05, 'ocel', seg=3)
    G.part('severni_rizalit')
    nr = kit.ring_pos(N_RISALIT)
    G.prism(nr, EAVE - 0.3, 22.0, STONE, top=False)
    K.mansard(G, nr, 22.0, 27.6, 29.3, 1.4, 3.2, m='g2_med_svetla', m_top='plech_tmavy', overhang=0.15)
