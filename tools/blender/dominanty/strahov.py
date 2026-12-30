"""Strahovský klášter premonstrátů: bazilika Nanebevzetí Panny Marie (barokní přestavba A. Lurago, průčelí 1750)
se dvěma věžemi u presbytáře (bílé, s tmavými měděnými bání a lucernami), bílá konventní křídla kolem
rajského dvora a dalších nádvoří s taškovými střechami, vikýři a komíny.

Půdorysy RÚIAN (tools/blender/dominanty/data/strahov.json), výšky z dnešního modelu (DMP 1G): věže 49 m,
průčelí ~28 m, konvent okap ~21 m. Osy x východ, z jih; bazilika je orientovaná, průčelí k západu (x = −34).
"""
import math

import numpy as np

import kit
import kit_g1 as g1
from kit import Frame, ngon, rect, wall_box

SOURCE = 'Vlastní model (Blender, tools/blender/dominanty/strahov.py) podle RÚIAN a DMP 1G'
ATTRIBUTION = 'Půdorysy © ČÚZK (RÚIAN, CC BY 4.0)'
BUDGET = 45000

M_W = 'g1_omitka_strahov'
M_T = 'stuk'
M_CU = 'g1_med_tmava'   # skoro černozelená ztmavlá měď bání věží (foto 03_side)
# bazilika
NX0, NX1, NZ0, NZ1 = -33.6, 14.6, -21.2, 1.6
N_EAVE, N_RIDGE = 18.5, 27.5
CX1 = 29.0
TOWERS = [(18.2, -26.4), (18.4, 2.0)]
TW = 3.7
T_TOP = 49.2

VIEWS = {
    'petrin': dict(target=(15.0, 25.0, 10.0), az=150, el=28, dist=330, lens=45),
    'pruceli': dict(target=(-34.0, 18.0, -9.8), az=268, el=6, dist=70, lens=35),
    'veze': dict(target=(18.0, 38.0, -12.0), az=60, el=12, dist=110, lens=45),
    'shora': dict(target=(20.0, 20.0, 0.0), az=200, el=50, dist=300, lens=40),
}
# kamery podle místa pořízení (04_detail = rajský dvůr, neověřeno)
REFS = {
    '00_front': dict(target=(-39.9, 11.4, -16.6), az=281.0, el=-14.0, dist=40, lens=24),   # z Strahovského nádvoří, mírně od SZ
    '01_aerial': dict(target=(10.0, 5.0, -5.0), az=136.5, el=10.0, dist=540, lens=90),    # z ochozu Petřínské rozhledny (JV)
    '02_side': dict(target=(-0.6, 16.1, -5.7), az=105.0, el=28.0, dist=200, lens=35),       # muzejní model areálu od V (věže na V konci ověřeny v OSM)
    '03_side': dict(target=(10.2, 7.8, 31.6), az=74.0, el=-1.5, dist=260, lens=50),          # od V z Petřínských sadů, konvent vlevo, věže vpravo
}


def ruian(ctx, k):
    return [r for r in ctx['data']['ruian'] if r['kod'] == k][0]


def convent(G, ctx):
    lod0 = G.lod == 0
    r = ruian(ctx, 21667730)
    G.part('konvent')
    y0 = r['foot']
    # okap konventu podle fotek 03_side (z Úvozu) a 02_side (model areálu): 3 patra, okap ~12,5 m nad patou, věže
    # baziliky výrazně nad střechami (RÚIAN udává pro celý blok okap 19 m, to by věže schovalo)
    ye = y0 + 12.5
    g1.court_building(G, r['rings'], y0 - 1.0, ye, ye + 6.5, M_W, 'tasky', floors=3,
                      spacing=3.5, win_w=1.3, win_h=2.0, plinth=1.2, m_plinth=('g1_omitka_strahov', 0.9), dormer=7.0,
                      m_dormer=M_W, inset=6.5, simplify=0.5, min_edge=4.0)
    if lod0:
        # komíny na hřebenech (typické pro konvent)
        rp = kit.ring_pos(kit.simplify_ring(r['rings'][0], 2.0))
        for i in range(len(rp)):
            a, b = rp[i], rp[(i + 1) % len(rp)]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            n = int(L / 14)
            for k in range(n):
                t = (k + 0.5) / n
                du, dv = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                p = (a[0] + (b[0] - a[0]) * t - dv * 5.5, a[1] + (b[1] - a[1]) * t + du * 5.5)
                if g1.pip(p, rp):
                    G.box((p[0], ye + 4.5, p[1]), (0.8, 3.2, 0.8), M_W, mtop='cerna')
    for k in (21667764, 21668639):
        rr = ruian(ctx, k)
        G.part('budova_%d' % k)
        g1.court_building(G, rr['rings'], rr['foot'] - 1.0, rr['foot'] + max(rr['eave'], 6.0),
                          rr['foot'] + max(rr['ridge'], rr['eave'] + 4.0), ('g1_omitka_strahov', 0.97), 'tasky',
                          spacing=3.3, inset=4.0)


def basilica(G, ctx):
    lod0 = G.lod == 0
    r = ruian(ctx, 43646832)
    y0 = r['foot']
    G.part('bazilika')
    # boční kaple a přístavky (celý půdorys RÚIAN, nízko)
    g1.court_building(G, r['rings'], y0 - 1.0, y0 + 11.5, y0 + 15.0, M_W, 'tasky', floors=2, spacing=4.0, win_w=1.6,
                      win_h=2.6, inset=3.5, simplify=0.4, cornice=True)
    # hlavní loď a presbytář
    G.prism(rect(NX0 + 0.4, NZ0, NX1, NZ1), y0 + 11.0, N_EAVE, M_W, top=False)
    kit.roof_gable(G, NX0 + 0.6, NX1, NZ0, NZ1, N_EAVE, N_RIDGE, 'tasky', overhang=0.5, hip0=7.0)   # valba za průčelím
    G.prism(rect(NX1, -17.0, CX1, 3.0), y0 + 11.0, N_EAVE - 1.0, M_W, top=False)
    kit.roof_gable(G, NX1 - 1.0, CX1, -17.0, 3.0, N_EAVE - 1.0, N_RIDGE - 2.0, 'tasky', overhang=0.4, hip1=5.0)
    apse = [(CX1 + 4.2 * math.cos(a), -7.0 + 10.0 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 9)]
    G.prism([(CX1, -17.0)] + apse[1:-1] + [(CX1, 3.0)], y0 - 1.0, N_EAVE - 3.0, M_W, top=False)
    G.pyramid([(CX1, -17.0)] + apse[1:-1] + [(CX1, 3.0)], N_EAVE - 3.0, (CX1, N_RIDGE - 4.0, -7.0), 'tasky')
    if lod0:
        g1.cornice_band(G, rect(NX0 + 0.4, NZ0, NX1, NZ1), N_EAVE + 0.05, 0.9, 0.6, M_T)
        for z, sgn in ((NZ0, -1), (NZ1, 1)):
            a, b = ((NX1, z), (NX0 + 0.4, z)) if sgn < 0 else ((NX0 + 0.4, z), (NX1, z))
            L = NX1 - NX0 - 0.4
            with G.wall(a, b, 0.0, inside=((NX0 + NX1) / 2, (NZ0 + NZ1) / 2)):
                n = 5
                for i in range(n):
                    g1.bwindow(G, L * (i + 0.5) / n, y0 + 13.5, 2.4, 5.2, 'round', m_frame=M_T)
                g1.pilaster_row(G, [L * i / n for i in range(n + 1)], y0 + 11.5, N_EAVE - 1.0, w=0.9, d=0.3, m=M_T)


def facade(G):
    """Západní průčelí (1750): dvě patra pilastrů, pískovcový portál, velké okno, štít s volutami, zlaté slunce."""
    lod0 = G.lod == 0
    G.part('pruceli')
    W = NZ1 - NZ0
    x = NX0
    # poměry z foto 00_front (výška ke šířce 0,8; boční části nižší než rizalit) a 03_side (věže vysoko nad lodí)
    Y1, Y2, Y3 = 10.0, 19.0, 23.5
    Y2S = 18.0      # boční části průčelí nižší než střední rizalit (foto 00_front: nad nimi vidět severní věž)
    with G.at(Frame.make((x, 0, NZ1), (0, 0, -1), (0, 1, 0), (-1, 0, 0))):
        G.quad((0, 2.0, 0), (W, 2.0, 0), (W, Y2S, 0), (0, Y2S, 0), M_W)
        wall_box(G, W / 2 - 5.0, W / 2 + 5.0, 2.0, Y2, 0.0, 1.0, M_W)            # střední rizalit
        with G.at(Frame.make((W / 2 - 4.5, 0, 1.0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            kit.gable(G, 9.0, Y2 + 0.8, 2.2, -1.0, 0.0, M_W, 'tri', m_trim=M_T)
        # nástavec štítu s volutami a segmentovým závěrem
        wall_box(G, W / 2 - 3.6, W / 2 + 3.6, Y2 + 1.6, Y3, 0.2, 0.9, M_W)
        with G.at(Frame.make((W / 2 - 3.6, 0, 0.9), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            kit.gable(G, 7.2, Y3, 2.2, -0.7, 0.0, M_W, 'curved', m_trim=M_T)
        if not lod0:
            return
        g1.entablature(G, W, Y2S + 0.8, 1.6, 0.8, M_T)
        g1.balustrade(G, W, Y2S + 0.8, 1.1, M_T, post=0.4, n0=0.0, n1=0.5)
        with G.at(Frame.make((W / 2 - 5.0, 0, 1.0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            g1.entablature(G, 10.0, Y2 + 0.8, 1.4, 0.7, M_T)
        for s_ in (0.8, W - 0.8):
            kit.statue(G, (s_, 0.3), Y2S + 1.9, 2.0, 'socha', facing=(0, 1))
        for (s0, s1, d) in ((0.0, W, 0.0), (W / 2 - 5.0, W / 2 + 5.0, 1.0)):
            with G.at(Frame.make((s0, 0, d), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                L = s1 - s0
                ss = [0.4, L - 0.4] if d == 0 else [0.4, 2.6, L - 2.6, L - 0.4]
                g1.pilaster_row(G, ss, 2.0, Y1 - 1.0, w=0.9, d=0.35, m=M_T)
                g1.pilaster_row(G, ss, Y1 + 0.4, (Y2S if d == 0 else Y2) - 0.6, w=0.8, d=0.35, m=M_T)
                g1.entablature(G, L, Y1 + 0.4, 1.2, 0.6, M_T)
        with G.at(Frame.make((0, 0, 1.0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            # portál z pískovce s nadsvětlíkem a sousoším
            wall_box(G, W / 2 - 2.6, W / 2 + 2.6, 2.0, 8.6, 0.0, 0.5, ('piskovec', 0.95))
            G.poly([(W / 2 - 1.4, 2.0, 0.52), (W / 2 + 1.4, 2.0, 0.52), (W / 2 + 1.4, 6.8, 0.52), (W / 2, 8.2, 0.52),
                    (W / 2 - 1.4, 6.8, 0.52)], 'socha_tmava')
            kit.statue(G, (W / 2, 0.5), 8.8, 1.8, 'socha', facing=(0, 1))
            for dx in (-1.6, 1.6):
                kit.statue(G, (W / 2 + dx, 0.5), 8.6, 1.3, 'socha', facing=(0, 1))
            g1.bwindow(G, W / 2, Y1 + 1.6, 2.2, 4.6, 'round', m_frame=M_T, pediment='seg')
            # zlaté slunce v nástavci, socha na vrcholu
            G.poly([(W / 2 + 1.3 * math.cos(2 * math.pi * k / 14), Y3 - 1.0 + 1.3 * math.sin(2 * math.pi * k / 14), 0.95)
                    for k in range(14)], 'zlato')
            kit.statue(G, (W / 2, 0.4), Y3 + 2.3, 2.0, 'socha_tmava', facing=(0, 1))
            for s in (W / 2 - 3.2, W / 2 + 3.2):
                kit.statue(G, (s, 0.3), Y2 + 2.4, 2.0, 'socha', facing=(0, 1))
        for s in (2.8, W - 2.8):
            g1.bwindow(G, s, Y1 + 1.2, 2.0, 4.4, 'round', m_frame=M_T, pediment='cornice')
            g1.bwindow(G, s, 4.0, 1.6, 3.0, 'flat', m_frame=M_T)


def towers(G):
    lod0 = G.lod == 0
    for i, c in enumerate(TOWERS):
        G.part('vez_%s' % ('sever' if i == 0 else 'jih'))
        h = TW
        # proporce podle foto 03_side (z Úvozu): zvonové patro jen kousek nad hřebenem lodi, báň ~16 m (2× bílé patro)
        Y_SH, Y_BEL = 27.5, 33.2
        G.prism(rect(c[0] - h, c[1] - h, c[0] + h, c[1] + h), 3.0, Y_SH, M_W, top=False)
        G.prism(rect(c[0] - h + 0.4, c[1] - h + 0.4, c[0] + h - 0.4, c[1] + h - 0.4), Y_SH, Y_BEL, M_W, top=False)
        # báň: prohnutý zvon, velká cibule, lucerna, malá cibule, jehla s křížem (tmavá měď)
        sc = (T_TOP - Y_BEL) / 16.0
        prof = [(h + 0.1, Y_BEL), (h - 0.5, Y_BEL + 0.8 * sc), (h - 1.3, Y_BEL + 1.8 * sc), (2.3, Y_BEL + 2.6 * sc),
                (2.75, Y_BEL + 3.8 * sc), (2.5, Y_BEL + 5.0 * sc), (1.5, Y_BEL + 6.0 * sc), (0.8, Y_BEL + 6.6 * sc)]
        G.lathe(c, prof, M_CU, seg=12 if lod0 else 8, rot=45.0)
        yl = Y_BEL + 6.6 * sc
        G.prism(ngon(c, 0.8, 8, 22.5), yl, yl + 2.4 * sc, 'cerna' if lod0 else M_CU, top=False)
        if lod0:
            for k in range(8):
                a = math.radians(22.5 + 45 * k)
                p = (c[0] + 0.83 * math.cos(a), c[1] + 0.83 * math.sin(a))
                G.rod((p[0], yl, p[1]), (p[0], yl + 2.4 * sc, p[1]), 0.1, M_CU, seg=4)
        y2 = yl + 2.4 * sc
        G.lathe(c, [(1.0, y2), (1.35, y2 + 0.9 * sc), (1.1, y2 + 1.8 * sc), (0.35, y2 + 2.6 * sc), (0.12, y2 + 3.2 * sc),
                    (0.0, T_TOP - 1.0)], M_CU, seg=8)
        G.box((c[0], T_TOP - 1.2, c[1]), (0.08, 1.2, 0.08), 'zlato')
        G.box((c[0], T_TOP - 0.5, c[1]), (0.6, 0.08, 0.08), 'zlato')
        if lod0:
            ring = rect(c[0] - h, c[1] - h, c[0] + h, c[1] + h)
            g1.cornice_band(G, ring, Y_SH + 0.05, 0.8, 0.45, M_T)
            g1.cornice_band(G, ring, N_EAVE + 0.05, 0.5, 0.3, M_T)
            rp = kit.ring_pos(ring)
            for k in range(4):
                a, b = rp[k], rp[(k + 1) % 4]
                with G.wall(a, b, 0.0, inside=c):
                    L = 2 * h
                    g1.pilaster_row(G, [0.4, L - 0.4], N_EAVE, Y_SH - 0.8, w=0.7, d=0.3, m=M_T)
                    g1.bwindow(G, h, N_EAVE + 2.5, 1.2, 2.6, 'round', m_frame=M_T)
                    kit.dial(G, h, Y_SH - 2.2, 1.2, m_face='cerna')
                ai = (c[0] + (a[0] - c[0]) * (h - 0.4) / h, c[1] + (a[1] - c[1]) * (h - 0.4) / h)
                bi = (c[0] + (b[0] - c[0]) * (h - 0.4) / h, c[1] + (b[1] - c[1]) * (h - 0.4) / h)
                with G.wall(ai, bi, 0.0, inside=c):
                    kit.blind_window(G, h - 0.4, Y_SH + 1.0, 1.6, 4.0, 'round', 1.0, mullions=0, m_glass='cerna')


def build(G, ctx):
    convent(G, ctx)
    basilica(G, ctx)
    facade(G)
    towers(G)
