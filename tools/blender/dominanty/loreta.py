"""Loreta na Hradčanech (průčelí K. I. Dientzenhofer, 1721–1725): dlouhé bílé barokní průčelí se žlutými
články, balustrádou a sochami andílků do Loretánského náměstí, uprostřed hodinová věž se zvonkohrou a měděnou
báň s lucernou; za ním ambity kolem nádvoří, uprostřed Santa Casa, na východě kostel Narození Páně se dvěma
věžičkami.

Půdorysy RÚIAN (tools/blender/dominanty/data/loreta.json), výšky z dnešního modelu (DMP 1G): západní křídlo
okap ~13 m, věž 40,5 m, ambity ~10 m, kostel hřeben ~21 m, věžičky kostela ~28 m. Osy x východ, z jih.
"""
import math

import numpy as np

import kit
import kit_g1 as g1
from kit import Frame, ngon, rect, wall_box

SOURCE = 'Vlastní model (Blender, tools/blender/dominanty/loreta.py) podle RÚIAN a DMP 1G'
ATTRIBUTION = 'Půdorysy © ČÚZK (RÚIAN, CC BY 4.0)'
BUDGET = 25000

M_W = 'g1_omitka_loreta'
M_Y = 'g1_loreta_zluta'
M_CU = 'g1_med_kopule'
Y0 = 1.3
WX0, WX1, WZ0, WZ1 = -26.4, -20.0, -22.8, 31.9      # západní křídlo (průčelí)
W_EAVE, W_RIDGE = 12.7, 18.6     # okap podle foto 04_detail (poměr věž : okap 3,7), DMP 1G dával 13,8
TC = (-23.4, 4.2)                                   # hodinová věž
TH = 3.2
TOP = 43.5      # DMP 1G dává 40,5 m, štíhlou jehlu ale nezachytí; foto 03_side: jehla nad lucernou ~5,5 m

VIEWS = {
    'namesti': dict(target=(-24.0, 16.0, 4.0), az=290, el=8, dist=110, lens=38),
    'vez': dict(target=(-23.4, 30.0, 4.2), az=265, el=6, dist=45, lens=45),
    'nadvori': dict(target=(-2.0, 8.0, 4.0), az=150, el=40, dist=95, lens=40),
    'shora': dict(target=(2.0, 8.0, 4.0), az=200, el=55, dist=140, lens=40),
}
# kamery podle místa pořízení fotek
REFS = {
    '00_front': dict(target=(-18.7, 31.0, 8.9), az=230, el=-45, dist=24, lens=28),     # věž zdola od JZ
    '01_front': dict(target=(-27.4, 5.1, 4.2), az=270.0, el=-14.0, dist=14.0, lens=24.0),      # portál zblízka
    '02_side': dict(target=(-19.6, 12.8, 21.0), az=201.0, el=-8.0, dist=80.0, lens=35.0),       # od jihu z Loretánského nám.
    '03_side': dict(target=(-11.5, 16.3, 4.2), az=270.0, el=-12.0, dist=70.0, lens=28.0),       # čelně z náměstí
}


def ruian(ctx, k):
    return [r for r in ctx['data']['ruian'] if r['kod'] == k][0]


def cloister(G, ctx):
    G.part('ambity')
    r = ruian(ctx, 21667519)
    g1.court_building(G, r['rings'], Y0 - 1.0, Y0 + 9.2, Y0 + 13.0, M_W, 'tasky', floors=2, spacing=3.6, win_w=1.4,
                      win_h=2.0, plinth=1.0, m_plinth=('omitka_bila', 0.9), m_trim=M_Y, inset=4.0, simplify=0.5,
                      min_edge=3.0)
    if G.lod == 0:
        # rohové kaple ambitů s měděnými kupolkami
        for c in ((-12.0, -19.8), (14.0, -19.6), (-12.0, 28.4), (16.0, 27.6)):
            G.prism(ngon(c, 2.4, 8, 22.5), Y0 + 9.0, Y0 + 11.5, M_W, top=False)
            G.lathe(c, [(2.6, Y0 + 11.5), (2.2, Y0 + 12.8), (1.2, Y0 + 13.8), (0.5, Y0 + 14.2), (0.5, Y0 + 15.2),
                        (0.7, Y0 + 15.4), (0.0, Y0 + 16.4)], M_CU, seg=8)


def west_wing(G):
    lod0 = G.lod == 0
    G.part('pruceli')
    ring = rect(WX0, WZ0, WX1, WZ1)
    G.prism(ring, Y0 - 1.0, W_EAVE, M_W, top=False)
    with G.at(Frame.make((0, 0, 0), (0, 0, 1), (0, 1, 0), (1, 0, 0))):
        kit.roof_gable(G, WZ0, WZ1, WX0, WX1, W_EAVE, W_RIDGE, 'tasky', overhang=0.5, hip0=3.0, hip1=3.0)
    if not lod0:
        return
    g1.cornice_band(G, ring, W_EAVE + 0.05, 0.9, 0.6, M_Y)
    a, b = (WX0, WZ1), (WX0, WZ0)          # západní líc: s od jihu k severu
    L = WZ1 - WZ0
    with G.wall(a, b, 0.0, inside=(0.0, 4.0)):
        s_t = WZ1 - TC[1]
        n = 14
        ss = [L * i / n for i in range(n + 1)]
        g1.pilaster_row(G, [s for s in ss if abs(s - s_t) > TH + 0.4], Y0, W_EAVE - 1.0, w=0.8, d=0.3, m=M_Y)
        wall_box(G, 0.0, L, Y0 + 5.8, Y0 + 6.5, 0.0, 0.35, M_Y)
        g1.entablature(G, L, W_EAVE - 0.1, 1.1, 0.5, M_Y)
        for i in range(n):
            s = L * (i + 0.5) / n
            if abs(s - s_t) < TH + 1.0:
                continue
            g1.bwindow(G, s, Y0 + 1.6, 1.4, 2.6, 'flat', m_frame=M_Y, pediment='cornice')
            g1.bwindow(G, s, Y0 + 6.7, 1.3, 1.7, 'flat', m_frame=M_Y, pediment='seg')
            G.poly([(s - 0.45, W_EAVE - 2.6, 0.06), (s + 0.45, W_EAVE - 2.6, 0.06), (s + 0.45, W_EAVE - 1.8, 0.06),
                    (s - 0.45, W_EAVE - 1.8, 0.06)], ('sklo', 1.0))
        # atikové pavilony nad krajními rizality: obdélné patro s oknem, prohnutý štít, socha (foto 03_side, 04_detail)
        for s in (3.2, L - 3.2):
            wall_box(G, s - 3.0, s + 3.0, W_EAVE + 0.2, W_EAVE + 4.0, -3.5, 0.5, M_W)
            with G.at(Frame.make((0, 0, 0.5), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                g1.bwindow(G, s, W_EAVE + 1.0, 1.5, 2.6, 'round', m_frame=M_Y)
                g1.pilaster_row(G, [s - 2.8, s + 2.8], W_EAVE + 0.2, W_EAVE + 3.8, w=0.5, d=0.25, m=M_Y)
            with G.at(Frame.make((s - 3.0, 0, 0.5), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                kit.gable(G, 6.0, W_EAVE + 4.0, 2.0, -3.9, 0.0, M_W, 'curved', m_trim=M_Y)
            kit.statue(G, (s, 0.0), W_EAVE + 6.0, 1.9, 'socha_tmava', facing=(0, 1))
        # sochy světců na okapu před střechou
        for s in (L * 0.24, L * 0.34, L * 0.64, L * 0.76, L * 0.88):
            kit.statue(G, (s, 0.5), W_EAVE + 0.5, 1.8, 'socha_tmava', facing=(0, 1))
        # hlavní portál z pískovce s balkonem, kovaným zábradlím a sochami, tři červené dveře (foto 01_front, 03_side)
        with G.at(Frame.make((0, 0, 0.8), (1, 0, 0), (0, 1, 0), (0, 0, 1))):   # líc rizalitu pod věží
            for d0 in (-2.4, 1.6):
                wall_box(G, s_t + d0, s_t + d0 + 0.8, Y0, Y0 + 5.4, 0.0, 0.9, ('piskovec', 0.85))
            wall_box(G, s_t - 2.8, s_t + 2.8, Y0 + 5.4, Y0 + 5.95, 0.0, 1.4, ('piskovec', 0.85))
            G.box((s_t, Y0 + 6.0, 1.25), (3.0, 1.0, 0.06), 'cerna')
            for d0 in (-2.1, 2.1):
                G.box((s_t + d0, Y0 + 5.95, 0.8), (0.8, 0.9, 0.8), ('piskovec', 0.8))
                kit.statue(G, (s_t + d0, 0.8), Y0 + 6.85, 1.9, 'socha_tmava', facing=(0, 1))
            for (sc, w, hh, n) in ((s_t, 2.0, 3.9, 0.06), (s_t, 1.4, 2.6, 0.06)):
                y_ = Y0 if hh > 3 else Y0 + 6.0
                G.poly([(sc - w / 2, y_, n), (sc + w / 2, y_, n), (sc + w / 2, y_ + hh, n), (sc - w / 2, y_ + hh, n)],
                       ('g1_omitka_jiri', 0.55))
        for sc in (s_t - 4.6, s_t + 4.6):
            G.poly([(sc - 0.75, Y0, 0.06), (sc + 0.75, Y0, 0.06), (sc + 0.75, Y0 + 3.2, 0.06), (sc - 0.75, Y0 + 3.2, 0.06)],
                   ('g1_omitka_jiri', 0.55))
    # terasa s balustrádou a sochami andílků před průčelím (1721)
    G.part('terasa')
    xb = WX0 - 3.2
    G.prism(rect(xb, WZ0 + 2.0, WX0, WZ1 - 2.0), Y0 - 1.0, Y0 + 0.6, ('kamen', 1.0), mtop=('zula', 1.0))
    with G.wall((xb, WZ1 - 2.0), (xb, WZ0 + 2.0), 0.0, inside=(WX0, 4.0)):
        Lb = WZ1 - WZ0 - 4.0
        g1.balustrade(G, Lb, Y0 + 0.6, 1.1, M_Y, post=0.45, n0=0.0, n1=0.4)
        for k in range(9):
            s = Lb * k / 8
            G.box((s, Y0 + 0.6, 0.2), (0.6, 1.4, 0.6), ('kamen', 0.95))
            kit.statue(G, (s, 0.2), Y0 + 2.0, 1.4, 'socha_tmava', facing=(0, 1))


def tower(G):
    lod0 = G.lod == 0
    G.part('vez')
    c = TC
    h = TH
    ring = [(c[0] + x, c[1] + z) for x, z in ngon((0, 0), h / math.cos(math.radians(22.5)), 8, 22.5)]
    # patra podle foto 03_side (čelně, měřítko z výšky 40,5 m): štít s volutami do ~19 m, hodinové patro s hodinami
    # ve ~22 m, zvonové patro 25–29 m, báň ~29,8–33 m, lucerna se zlatou hvězdou, jehla
    Y1, Y2, Y3 = Y0 + 17.7, Y0 + 23.5, Y0 + 27.9
    G.prism(rect(c[0] - h - 0.6, c[1] - h - 0.4, c[0] + h, c[1] + h + 0.4), Y0 - 1.0, W_EAVE + 0.4, M_W, top=False)
    G.prism(ring, W_EAVE + 0.4, Y3, M_W, top=False)
    # štít průčelí před věží (11 m široký, prohnutý)
    with G.at(Frame.make((c[0] - h - 0.6, 0, c[1] + 5.5), (0, 0, -1), (0, 1, 0), (-1, 0, 0))):
        kit.gable(G, 11.0, W_EAVE + 0.3, Y1 - W_EAVE - 0.3, -0.2, 0.5, M_W, 'curved', m_trim=M_Y)
        if lod0:
            for s_ in (0.6, 10.4):
                G.lathe((s_, 0.3), [(0.55, W_EAVE + 0.3), (0.55, W_EAVE + 1.3), (0.0, W_EAVE + 1.35)], M_Y, seg=8)
            G.poly([(3.6, W_EAVE + 1.2, 0.52), (7.4, W_EAVE + 1.2, 0.52), (7.4, W_EAVE + 4.0, 0.52), (5.5, W_EAVE + 4.6, 0.52),
                    (3.6, W_EAVE + 4.0, 0.52)], ('g1_loreta_zluta', 0.9))
    if lod0:
        # střední rizalit pod věží: žluté pilastry a kladí jako zbytek průčelí
        x0, z0, z1 = c[0] - h - 0.6, c[1] - h - 0.4, c[1] + h + 0.4
        with G.wall((x0, z1), (x0, z0), 0.0, inside=c):
            Lr = z1 - z0
            g1.pilaster_row(G, [0.4, 1.6, Lr - 1.6, Lr - 0.4], Y0, W_EAVE - 1.0, w=0.7, d=0.35, m=M_Y)
            wall_box(G, 0.0, Lr, Y0 + 5.8, Y0 + 6.5, 0.0, 0.4, M_Y)
            g1.entablature(G, Lr, W_EAVE - 0.1, 1.1, 0.55, M_Y)
            g1.bwindow(G, Lr / 2, Y0 + 9.0, 1.3, 2.0, 'flat', m_frame=M_Y, pediment='seg')
        for i in range(4):
            a = math.radians(45 + 90 * i)
            kit.pinnacle(G, (c[0] + (h + 0.1) * math.cos(a), c[1] + (h + 0.1) * math.sin(a)), 0.3, Y1, 2.6, M_Y)
        g1.cornice_band(G, ring, Y2, 0.6, 0.35, M_Y)
        g1.cornice_band(G, ring, Y3 + 0.05, 0.8, 0.55, M_Y)
        rp = kit.ring_pos(ring)
        for i in range(8):
            a, b = rp[i], rp[(i + 1) % 8]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            mid = ((a[0] + b[0]) / 2 - c[0], (a[1] + b[1]) / 2 - c[1])
            with G.wall(a, b, 0.0, inside=c):
                major = abs(mid[0]) < 0.3 or abs(mid[1]) < 0.3
                if major:
                    kit.dial(G, L / 2, Y1 + 3.0, 1.1, m_face='cerna', m_ring='zlato')
                kit.blind_window(G, L / 2, Y2 + 0.6, 1.1, 3.2, 'round', 1.0, mullions=0, m_glass='cerna')
                g1.pilaster_row(G, [0.15, L - 0.15], Y1, Y3 - 0.6, w=0.3, d=0.2, m=M_Y, cap=False)
    # báň: široká cibule, lucerna, malá cibulka, jehla s koulí a hvězdou
    yb = Y3 + 0.6
    G.lathe(c, [(h + 0.6, yb), (h + 0.3, yb + 0.7), (h + 0.6, yb + 1.5), (h - 0.4, yb + 2.4), (1.3, yb + 3.0),
                (1.1, yb + 3.3)], M_CU, seg=16 if lod0 else 8, rot=22.5)
    yl = yb + 3.3
    G.prism(ngon(c, 1.4, 8, 22.5), yl, yl + 2.3, (M_CU, 0.4) if lod0 else M_CU, top=False)
    if lod0:
        for i in range(8):
            a = math.radians(22.5 + 45 * i)
            p = (c[0] + 1.43 * math.cos(a), c[1] + 1.43 * math.sin(a))
            G.rod((p[0], yl, p[1]), (p[0], yl + 2.3, p[1]), 0.12, (M_CU, 0.7), seg=4)
        # zlatá paprsčitá hvězda na lucerně (foto 00_front, 04_detail)
        for i in range(4):
            a = math.pi / 2 * i
            nx, nz = math.cos(a), math.sin(a)
            with G.at(Frame.make((c[0] + nx * 1.55, 0, c[1] + nz * 1.55), (-nz, 0, nx), (0, 1, 0), (nx, 0, nz))):
                G.poly([((0.95 if k % 2 == 0 else 0.35) * math.cos(math.pi * k / 8), yl + 1.15 +
                         (0.95 if k % 2 == 0 else 0.35) * math.sin(math.pi * k / 8), 0.0) for k in range(16)], 'zlato')
    G.lathe(c, [(1.7, yl + 2.3), (1.3, yl + 2.8), (0.7, yl + 3.3), (0.25, yl + 3.6), (0.12, yl + 5.0), (0.0, TOP - 0.6)],
            M_CU, seg=8, rot=22.5)
    G.sphere((c[0], TOP - 0.9, c[1]), 0.3, 'zlato', seg=8, rings=4)
    if lod0:
        for k in range(4):
            a = math.pi * k / 4
            G.box((c[0], TOP - 0.55, c[1]), (0.06 + 0.5 * abs(math.cos(a)), 0.06 + 0.5 * abs(math.sin(a)), 0.06), 'zlato')


def santa_casa(G, ctx):
    lod0 = G.lod == 0
    G.part('santa_casa')
    r = ruian(ctx, 40354270)
    x0, z0, x1, z1 = -10.3, 0.2, 2.5, 8.2
    ring = rect(x0, z0, x1, z1)
    y0 = r['foot']
    G.prism(ring, y0 - 0.5, y0 + 6.8, ('kamen_svetly', 1.08), top=False)
    with G.at(Frame.make((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
        kit.roof_gable(G, x0, x1, z0, z1, y0 + 6.8, y0 + 8.6, 'plech_tmavy', overhang=0.2)
    if lod0:
        g1.cornice_band(G, ring, y0 + 6.8, 0.6, 0.35, 'kamen_svetly')
        rp = kit.ring_pos(ring)
        for i in range(4):
            a, b = rp[i], rp[(i + 1) % 4]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            with G.wall(a, b, 0.0, inside=((x0 + x1) / 2, (z0 + z1) / 2)):
                n = max(2, int(L / 2.2))
                g1.pilaster_row(G, [L * k / n for k in range(n + 1)], y0, y0 + 6.2, w=0.4, d=0.25, m='kamen_svetly')
                for k in range(n):
                    s = L * (k + 0.5) / n
                    G.poly([(s - 0.35, y0 + 3.2, 0.05), (s + 0.35, y0 + 3.2, 0.05), (s + 0.35, y0 + 5.0, 0.05), (s, y0 + 5.4, 0.05),
                            (s - 0.35, y0 + 5.0, 0.05)], 'cerna')
                    kit.statue(G, (s, 0.3), y0 + 3.3, 1.7, 'socha', facing=(0, 1))
        G.prism(ngon((-4.0, 4.2), 0.9, 8), y0 + 8.4, y0 + 9.4, 'kamen_svetly', top=False)
        G.pyramid(ngon((-4.0, 4.2), 1.1, 8), y0 + 9.4, (-4.0, y0 + 10.4, 4.2), 'plech_tmavy')


def church(G, ctx):
    lod0 = G.lod == 0
    G.part('kostel')
    r = ruian(ctx, 46663835)
    ring = kit.ring_pos(kit.simplify_ring(r['rings'][0], 0.3))
    y0 = r['foot']
    g1.court_building(G, [ring], y0 - 1.0, Y0 + 13.5, Y0 + 20.5, M_W, 'tasky', floors=2, spacing=4.2, win_w=1.6,
                      win_h=3.0, m_trim=M_Y, inset=6.0, simplify=0.0)
    # dvě věžičky po stranách presbytáře s měděnými bání
    for c in ((16.0, -5.0), (16.0, 12.0)):
        G.part('kostel_vezicka')
        G.prism(rect(c[0] - 1.8, c[1] - 1.8, c[0] + 1.8, c[1] + 1.8), Y0 + 10.0, Y0 + 20.0, M_W, top=False)
        if lod0:
            g1.cornice_band(G, rect(c[0] - 1.8, c[1] - 1.8, c[0] + 1.8, c[1] + 1.8), Y0 + 20.0, 0.5, 0.3, M_Y)
            for (a, b) in (((c[0] - 1.8, c[1] + 1.8), (c[0] + 1.8, c[1] + 1.8)), ((c[0] + 1.8, c[1] + 1.8), (c[0] + 1.8, c[1] - 1.8)),
                           ((c[0] + 1.8, c[1] - 1.8), (c[0] - 1.8, c[1] - 1.8)), ((c[0] - 1.8, c[1] - 1.8), (c[0] - 1.8, c[1] + 1.8))):
                with G.wall(a, b, 0.0, inside=c):
                    kit.blind_window(G, 1.8, Y0 + 16.0, 1.0, 2.6, 'round', 1.0, mullions=0, m_glass='cerna')
        G.lathe(c, [(2.1, Y0 + 20.0), (1.9, Y0 + 21.2), (1.2, Y0 + 22.4), (0.6, Y0 + 22.8), (0.6, Y0 + 23.8), (0.8, Y0 + 24.0),
                    (0.3, Y0 + 25.0), (0.08, Y0 + 26.4), (0.0, Y0 + 26.8)], M_CU, seg=8, rot=22.5)
        G.sphere((c[0], Y0 + 26.2, c[1]), 0.2, 'zlato', seg=6, rings=3)


def build(G, ctx):
    cloister(G, ctx)
    west_wing(G)
    tower(G)
    santa_casa(G, ctx)
    church(G, ctx)
