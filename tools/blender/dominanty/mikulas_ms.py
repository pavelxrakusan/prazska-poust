"""Kostel sv. Mikuláše na Malé Straně (K. a K. I. Dientzenhofer, A. Lurago, 1704–1761): vrcholně barokní
trojlodí s vlnícím se západním průčelím do Malostranského náměstí, velká zelená měděná kupole na bubnu nad
presbytářem, samostatná městská zvonice na jihovýchodě a jezuitská kolej (dnes MFF UK) na sever.

Půdorysy: RÚIAN (kostel, dvorní křídlo), OSM (kolej, zvonice); výšky: dnešní model z DMP 1G (buben ~49 m,
vrchol kupole ~65 m nad patou). Osy kostela AX: u od západu k východu, v od severu k jihu (natočení 7,5°).
"""
import math

import numpy as np

import kit
import kit_g1 as g1
from kit import Frame, ngon, rect, wall_box

SOURCE = 'Vlastní model (Blender, tools/blender/dominanty/mikulas_ms.py) podle RÚIAN, OSM a DMP 1G'
ATTRIBUTION = 'Půdorysy © ČÚZK (RÚIAN, CC BY 4.0), © přispěvatelé OpenStreetMap (ODbL)'
BUDGET = 40000

AX = g1.Axes((-24.0, -15.0), 7.5)
M_W = 'g1_omitka_mikulas'
M_F = 'g1_mikulas_pruceli'
M_T = 'stuk'
M_CU = 'g1_med_kopule'
Y0 = 0.0
# loď
NU0, NU1, NV0, NV1 = 5.8, 44.0, -1.6, 31.0
EAVE, RIDGE = 27.5, 40.5
# presbytář a kupole
PU0, PU1, PV0, PV1 = 44.0, 71.5, -1.9, 25.0
P_EAVE = 29.0
DC = (54.5, 14.5)
DR = 10.2
D_DRUM0, D_DRUM1 = 29.0, 48.5
TOP = 65.0
# zvonice (OSM, střed v osách kostela)
TW_C = (68.6, 31.3)
TW_H = 5.0

COLLEGE = [(34.1, -38.1), (31.9, -23.7), (30.9, -16.8), (29.8, -10.0), (47.3, -7.5), (47.8, -11.7), (48.6, -17.0),
           (51.1, -32.8), (52.2, -40.5), (53.8, -51.0), (20.6, -55.8), (19.5, -56.9), (19.6, -57.9), (-9.6, -62.2),
           (-11.5, -63.0), (-12.0, -59.5), (-12.7, -54.4), (-13.3, -50.7), (-17.6, -17.7), (-18.3, -16.0),
           (-16.1, -15.6), (-1.9, -12.9), (0.5, -28.2), (2.7, -42.6), (8.2, -41.8), (28.8, -39.0)]

VIEWS = {
    'namesti': dict(target=(-2.0, 28.0, 4.0), az=262, el=8, dist=150, lens=40),
    'jih': dict(target=(20.0, 30.0, 8.0), az=170, el=12, dist=190, lens=40),
    'kupole': dict(target=(30.0, 50.0, 6.0), az=120, el=14, dist=95, lens=45),
    'shora': dict(target=(15.0, 25.0, -15.0), az=220, el=48, dist=230, lens=40),
}
CAM_KARMELITSKA = dict(target=(14.9, 29.1, 39.1), az=160.5, el=-20.0, dist=80.0, lens=24.0)
REFS = {
    # 00_front je z náměstí s posunutým objektivem (svislice rovnoběžné): kamera ve výšce ~21 m, vodorovně
    '00_front': dict(target=(-20.2, 21.0, 0.3), az=277.5, el=0, dist=42, lens=26),
    # 01_aerial: z Karmelitské ulice (~100 m jižně od zvonice), pohled k severu vzhůru
    '01_aerial': CAM_KARMELITSKA,
}


def nave(G):
    lod0 = G.lod == 0
    G.part('lod')
    G.prism(rect(NU0, NV0, NU1, NV1), Y0 - 1.0, EAVE, M_W, top=False)
    kit.roof_gable(G, NU0 + 0.5, NU1 + 3.0, NV0, NV1, EAVE, RIDGE, M_CU, overhang=0.6)
    if not lod0:
        return
    g1.cornice_band(G, rect(NU0, NV0, NU1, NV1), EAVE + 0.05, 1.0, 0.7, M_T)
    # boční fasády: pilastry, velká okna kaplí a empor, malá okna nahoře
    for v, sgn in ((NV0, -1), (NV1, 1)):
        a, b = (NU1, v), (NU0, v)
        if sgn > 0:
            a, b = (NU0, v), (NU1, v)
        A, B = a, b
        inside = ((NU0 + NU1) / 2, (NV0 + NV1) / 2)
        L = NU1 - NU0
        with G.wall(A, B, 0.0, inside=inside):
            n = 5
            ss = [L * (i + 0.5) / n for i in range(n)]
            g1.pilaster_row(G, [L * i / n for i in range(n + 1)], Y0, EAVE - 1.2, w=1.2, d=0.4, m=M_T)
            g1.entablature(G, L, EAVE - 0.2, 1.4, 0.6, M_T)
            for s in ss:
                g1.bwindow(G, s, Y0 + 4.0, 2.4, 6.0, 'round', m_frame=M_T, pediment='seg')
                g1.bwindow(G, s, Y0 + 13.5, 2.8, 8.0, 'round', m_frame=M_T)
                g1.bwindow(G, s, Y0 + 23.0, 1.8, 2.2, 'segment', m_frame=M_T)
    # vikýře lodě (střešní okénka)
    for v in (NV0, NV1):
        for i in range(4):
            u = NU0 + 7 + i * 9.5
            sgn = 1 if v > 0 else -1
            fr = Frame.make((u, 0, v - sgn * 3.0), (sgn, 0, 0), (0, 1, 0), (0, 0, sgn))
            with G.at(fr):
                y = EAVE + 2.6
                G.quad((-0.9, y, 0), (0.9, y, 0), (0.9, y + 2.0, 0), (-0.9, y + 2.0, 0), M_CU)
                G.poly([(-0.6, y + 0.3, 0.03), (0.6, y + 0.3, 0.03), (0.6, y + 1.7, 0.03), (-0.6, y + 1.7, 0.03)], 'cerna')
                G.pyramid(rect(-1.05, -2.5, 1.05, 0.15), y + 2.0, (0.0, y + 3.0, 0.15), M_CU)


def facade(G):
    """Západní průčelí: konvexně-konkávní střední část, dvě patra řádů, atika se sochami, štít s volutami."""
    lod0 = G.lod == 0
    G.part('pruceli')
    W = NV1 - NV0
    with G.at(Frame.make((AX.U(NU0, NV1)[0], 0, AX.U(NU0, NV1)[1]), (AX.s, 0, -AX.c), (0, 1, 0), (-AX.c, 0, -AX.s))):
        # výšky z foto 00_front (perspektivně srovnané, měřítko podle šířky průčelí 32,6 m): první římsa ~11,5 m,
        # hlavní římsa ~28,5 m, vrchol štítu ~38,5 m
        Y1 = 11.5             # první řád
        Y2 = 28.5             # druhý řád (hlavní římsa)
        Y3 = 34.0             # horní patro štítu
        G.quad((0, Y0 - 1, 0), (W, Y0 - 1, 0), (W, Y2, 0), (0, Y2, 0), M_F)
        # vystupující střed (vlna): tři roviny vpředu
        cs = [(W / 2 - 7.5, W / 2 - 4.0, 1.2), (W / 2 - 4.0, W / 2 + 4.0, 2.2), (W / 2 + 4.0, W / 2 + 7.5, 1.2)]
        for s0, s1, d in cs:
            wall_box(G, s0, s1, Y0 - 1, Y2, 0.0, d, M_F)
        # horní patro štítu (užší, s pilastry), zvlněný segmentový štít, kříž; boční balustrády se sochami
        gw = 13.0
        g0 = W / 2 - gw / 2
        wall_box(G, g0, g0 + gw, Y2, Y3, 0.0, 2.2, M_F)
        with G.at(Frame.make((g0, 0, 2.2), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            kit.gable(G, gw, Y3 + 0.9, 3.6, -2.2, 0.0, M_F, 'curved', m_trim=M_T)
            if lod0:
                g1.pilaster_row(G, [0.5, 3.4, gw - 3.4, gw - 0.5], Y2 + 1.4, Y3 - 0.4, w=0.8, d=0.35, m=M_T)
                g1.entablature(G, gw, Y3 + 0.9, 1.2, 0.6, M_T)
                G.poly([(gw / 2 - 1.0, Y2 + 3.0, 0.05), (gw / 2 + 1.0, Y2 + 3.0, 0.05), (gw / 2 + 1.0, Y2 + 7.5, 0.05),
                        (gw / 2, Y2 + 8.3, 0.05), (gw / 2 - 1.0, Y2 + 7.5, 0.05)], 'cerna')
                kit.statue(G, (gw / 2, 0.4), Y2 + 3.1, 3.4, 'socha', facing=(0, 1))
                G.poly([(gw / 2 + 1.4 * math.cos(2 * math.pi * k / 12), Y3 + 3.0 + 1.4 * math.sin(2 * math.pi * k / 12), 0.1)
                        for k in range(12)], 'zlato')
                for s in (0.6, 2.4, gw - 2.4, gw - 0.6):
                    # zlacené vázy s plameny po stranách vrcholu štítu (foto 00_front)
                    G.lathe((s, 0.4), [(0.4, Y3 + 0.9), (0.4, Y3 + 1.6), (0.6, Y3 + 2.2), (0.25, Y3 + 3.2), (0.0, Y3 + 4.4)],
                            'zlato', seg=6)
            G.box((gw / 2, Y3 + 5.4, 0.3), (0.25, 2.6, 0.2), 'zlato')
            G.box((gw / 2, Y3 + 6.8, 0.3), (1.6, 0.25, 0.2), 'zlato')
        if lod0:
            for s0, s1 in ((1.0, g0), (g0 + gw, W - 1.0)):
                with G.at(Frame.make((s0, 0, 0.2), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                    g1.balustrade(G, s1 - s0, Y2 + 1.4, 1.2, M_T, post=0.4, n0=0.0, n1=0.6)
        if not lod0:
            return
        for s0, s1, d in [(0.0, W, 0.0)] + cs:
            L = s1 - s0
            with G.at(Frame.make((s0, 0, d), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                n = max(1, int(round(L / 3.6)))
                ss = [L * i / n for i in range(n + 1)]
                g1.pilaster_row(G, ss, Y0, Y1 - 1.4, w=1.0, d=0.5, m=M_T)
                g1.pilaster_row(G, ss, Y1 + 0.2, Y2 - 1.6, w=0.9, d=0.45, m=M_T)
                g1.entablature(G, L, Y1 + 0.2, 1.6, 0.8, M_T)
                g1.entablature(G, L, Y2 + 0.2, 1.8, 0.9, M_T)
        # portál, okna, sochy
        with G.at(Frame.make((0, 0, 2.25), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            G.poly([(W / 2 - 1.8, Y0, 0.05), (W / 2 + 1.8, Y0, 0.05), (W / 2 + 1.8, Y0 + 5.5, 0.05), (W / 2, Y0 + 7.0, 0.05),
                    (W / 2 - 1.8, Y0 + 5.5, 0.05)], 'drevo')
            wall_box(G, W / 2 - 3.0, W / 2 + 3.0, Y0 + 7.3, Y0 + 8.1, 0.0, 0.9, M_T)
            kit.statue(G, (W / 2, 0.6), Y0 + 8.1, 2.6, 'socha', facing=(0, 1))
            g1.bwindow(G, W / 2, Y1 + 3.0, 3.4, 7.2, 'round', m_frame=M_T, pediment='seg')
            kit.statue(G, (W / 2, 0.8), Y2 + 1.4, 3.0, 'socha', facing=(0, 1))
        for s in (W / 2 - 5.8, W / 2 + 5.8):
            with G.at(Frame.make((0, 0, 1.25), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                g1.bwindow(G, s, Y0 + 4.2, 1.8, 4.6, 'round', m_frame=M_T, pediment='tri')
                g1.bwindow(G, s, Y1 + 3.5, 1.9, 5.0, 'round', m_frame=M_T)
        for s in (2.6, W - 2.6):
            g1.bwindow(G, s, Y0 + 4.0, 1.7, 4.2, 'round', m_frame=M_T, pediment='seg')
            G.poly([(s - 0.8, Y1 + 2.5, 0.05), (s + 0.8, Y1 + 2.5, 0.05), (s + 0.8, Y1 + 7.2, 0.05), (s, Y1 + 8.0, 0.05),
                    (s - 0.8, Y1 + 7.2, 0.05)], 'cerna')
            kit.statue(G, (s, 0.4), Y1 + 2.6, 3.2, 'socha', facing=(0, 1))
        # vlnění: sloupy před vystupujícím středem, segmentové štíty nad osami na hlavní římse, balkon s balustrádou
        # a dvojicemi soch na první římse (foto 00_front, 03_detail: sochy církevních otců v nadživotní velikosti)
        s0c, s1c, dc = cs[1]
        with G.at(Frame.make((s0c, 0, dc), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            Lc = s1c - s0c
            for s in (0.7, 2.1, Lc - 2.1, Lc - 0.7):
                kit.column(G, (s, 0.75), 0.55, Y0, Y1 - 1.4, M_F, seg=10)
        for s0, s1, d in cs:
            with G.at(Frame.make((s0, 0, d), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                g1.balustrade(G, s1 - s0, Y1 + 0.3, 1.1, M_T, post=0.35, n0=0.0, n1=0.9)
        for s in (W / 2 - 3.9, W / 2 - 2.9, W / 2 + 2.9, W / 2 + 3.9):
            kit.statue(G, (s, 2.2 + 0.5), Y1 + 0.3, 2.9, 'socha', facing=(0, 1))
        for (a, b, d, rise) in ((0.6, W / 2 - 7.6, 0.9, 1.6), (W / 2 + 7.6, W - 0.6, 0.9, 1.6),
                                (W / 2 - 5.0, W / 2 + 5.0, 3.0, 2.4)):
            with G.at(Frame.make((a, 0, d - 0.8), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                kit.gable(G, b - a, Y2 + 0.3, rise, 0.0, 0.8, M_F, 'curved', m_trim=M_T)
        # sochy na atice nad krajními osami
        for s in (1.0, g0 - 0.6, g0 + gw + 0.6, W - 1.0):
            G.box((s, Y2 + 1.4, 0.6), (1.2, 1.6, 1.2), M_F)
            kit.statue(G, (s, 0.6), Y2 + 3.0, 2.8, 'socha', facing=(0, 1))


def presbytery(G):
    lod0 = G.lod == 0
    G.part('presbytar')
    ring = rect(PU0, PV0, PU1, PV1)
    G.prism(ring, Y0 - 1.0, P_EAVE, M_W, top=False)
    kit.roof_gable(G, PU0, PU1, PV0, PV1, P_EAVE, P_EAVE + 7.5, M_CU, overhang=0.6, hip1=6.0)
    if lod0:
        g1.cornice_band(G, ring, P_EAVE + 0.05, 1.0, 0.7, M_T)
        for (a, b) in (((PU1, PV0), (PU1, PV1)), ((PU0, PV0), (PU1, PV0))):
            A, B = a, b
            L = math.hypot(B[0] - A[0], B[1] - A[1])
            with G.wall(A, B, 0.0, inside=(58, 12)):
                n = max(2, int(L / 6.5))
                g1.pilaster_row(G, [L * i / n for i in range(n + 1)], Y0, P_EAVE - 1.2, w=1.2, d=0.4, m=M_T)
                g1.entablature(G, L, P_EAVE - 0.2, 1.4, 0.6, M_T)
                for i in range(n):
                    s = L * (i + 0.5) / n
                    g1.bwindow(G, s, Y0 + 13.0, 2.6, 7.5, 'round', m_frame=M_T)
                    g1.bwindow(G, s, Y0 + 4.0, 2.0, 5.0, 'segment', m_frame=M_T)


def dome(G):
    lod0 = G.lod == 0
    G.part('kupole')
    seg = 24 if lod0 else 12
    c = DC
    # buben s okny a dvojicemi pilastrů, kupole, lucerna
    G.prism(ngon(c, DR, seg), D_DRUM0 - 2.0, D_DRUM1, M_W, top=False)
    if lod0:
        g1.cornice_band(G, ngon(c, DR, seg), D_DRUM1 + 0.1, 1.2, 0.8, M_T)
        g1.cornice_band(G, ngon(c, DR, seg), D_DRUM0 + 6.0, 0.6, 0.4, M_T)
        n = 8
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            nx, nz = math.cos(a), math.sin(a)
            p = (c[0] + nx * (DR - 0.05), c[1] + nz * (DR - 0.05))
            with G.at(Frame.make((p[0], 0, p[1]), (-nz, 0, nx), (0, 1, 0), (nx, 0, nz))):
                g1.bwindow(G, 0.0, D_DRUM0 + 8.0, 2.6, 8.0, 'round', m_frame=M_T, pediment='seg')
            a2 = 2 * math.pi * i / n
            nx, nz = math.cos(a2), math.sin(a2)
            p = (c[0] + nx * (DR - 0.05), c[1] + nz * (DR - 0.05))
            with G.at(Frame.make((p[0], 0, p[1]), (-nz, 0, nx), (0, 1, 0), (nx, 0, nz))):
                for dx in (-0.9, 0.9):
                    wall_box(G, dx - 0.4, dx + 0.4, D_DRUM0 + 6.0, D_DRUM1 - 1.1, 0.0, 0.5, M_T, bottom=False)
    prof = []
    H = 12.0
    for k in range(9 if lod0 else 5):
        t = k / (8 if lod0 else 4)
        ang = t * math.pi / 2
        prof.append((DR * 0.98 * math.cos(ang) + 0.001, D_DRUM1 + 0.6 + H * math.sin(ang)))
    prof[-1] = (2.0, prof[-1][1])
    G.lathe(c, [(DR + 0.6, D_DRUM1 + 0.1)] + prof, M_CU, seg=seg)
    if lod0:
        # žebra kupole
        for i in range(8):
            a = 2 * math.pi * i / 8
            pts = [(c[0] + r * math.cos(a), y, c[1] + r * math.sin(a)) for r, y in prof[:-1]]
            for p, q in zip(pts[:-1], pts[1:]):
                G.rod((p[0], p[1] + 0.12, p[2]), (q[0], q[1] + 0.12, q[2]), 0.18, (M_CU, 0.85), seg=3)
        # oválná okénka v kupoli
        for i in range(8):
            a = 2 * math.pi * (i + 0.5) / 8
            r, y = prof[3]
            p = (c[0] + (r + 0.15) * math.cos(a), c[1] + (r + 0.15) * math.sin(a))
            with G.at(Frame.make((p[0], 0, p[1]), (-math.sin(a), 0, math.cos(a)), (0, 1, 0), (math.cos(a), 0, math.sin(a)))):
                G.poly([(0.55 * math.cos(2 * math.pi * k / 8), y + 0.75 * math.sin(2 * math.pi * k / 8), 0.0) for k in range(8)], 'cerna')
    yL = prof[-1][1]
    g1.lantern(G, c, 2.0, yL, TOP - yL - 1.0, m=M_CU, m_body=M_W, seg=8 if lod0 else 6, cross=1.0)


def tower(G):
    lod0 = G.lod == 0
    G.part('zvonice')
    u, v = TW_C
    h = TW_H
    with G.at(Frame.make((AX.U(u, v)[0], 0, AX.U(u, v)[1]), (AX.c, 0, AX.s), (0, 1, 0), (-AX.s, 0, AX.c))):
        ring = rect(-h, -h, h, h)
        # výška zvonice 79 m (cs.wikipedia: Kostel svatého Mikuláše (Malá Strana), K. I. Dientzenhofer a A. Lurago
        # 1751–1756); starý model z DMP 1G měl jen ~67 m (štíhlou lucernu lidar nezachytí). Poměry pater z foto
        # 01_aerial: dřík s hodinami pod ochozem, zvonové patro, vysoká prohnutá báň s lucernou
        T_TOP = 79.0
        Y_SH, Y_BEL = 47.0, 59.5
        G.prism(ring, Y0 - 1.0, Y_SH, M_W, top=False)
        G.prism(rect(-h + 0.5, -h + 0.5, h - 0.5, h - 0.5), Y_SH, Y_BEL, M_W, top=False)
        G.prism(rect(-h + 0.3, -h + 0.3, h - 0.3, h - 0.3), Y_BEL, Y_BEL + 1.2, M_T, top=False)
        # barokní báň: zvon, krček, lucerna, cibulka
        # barokní báň: prohnutý zvon, krček, cibule, lucerna
        G.lathe((0.0, 0.0), [(h - 0.2, Y_BEL + 1.2), (h - 1.4, Y_BEL + 2.6), (h - 2.6, Y_BEL + 3.7), (3.0, Y_BEL + 4.7),
                             (3.4, Y_BEL + 6.0), (2.9, Y_BEL + 7.2), (1.4, Y_BEL + 8.2), (1.6, Y_BEL + 9.4)], M_CU,
                seg=16 if lod0 else 8, rot=22.5)
        if lod0:
            # nárožní vázy a balkónky zvonového patra
            for cx, cz in ((-h, -h), (h, -h), (h, h), (-h, h)):
                G.lathe((cx * 0.92, cz * 0.92), [(0.45, Y_BEL + 1.2), (0.55, Y_BEL + 1.8), (0.25, Y_BEL + 2.6), (0.0, Y_BEL + 3.0)],
                        'zlato', seg=6)
        g1.lantern(G, (0.0, 0.0), 1.6, Y_BEL + 9.4, T_TOP - Y_BEL - 9.4 - 1.0, m=M_CU, m_body=M_W, seg=8 if lod0 else 6,
                   cross=1.0)
        if lod0:
            g1.cornice_band(G, ring, Y_SH + 0.1, 0.9, 0.5, M_T)
            g1.cornice_band(G, ring, 13.0, 0.6, 0.3, M_T)
            g1.cornice_band(G, ring, 26.0, 0.6, 0.3, M_T)
            g1.cornice_band(G, ring, 36.0, 0.6, 0.3, M_T)
            for i in range(4):
                a, b = ring[i], ring[(i + 1) % 4]
                with G.wall(a, b, 0.0, inside=(0, 0)):
                    L = 2 * h
                    g1.pilaster_row(G, [0.5, L - 0.5], Y0, Y_SH - 1.0, w=1.0, d=0.35, m=M_T)
                    g1.bwindow(G, h, 15.5, 1.4, 3.2, 'round', m_frame=M_T)
                    g1.bwindow(G, h, 28.5, 1.6, 4.5, 'round', m_frame=M_T, pediment='seg')
                    g1.bwindow(G, h, 37.5, 1.6, 3.6, 'round', m_frame=M_T)
                    kit.dial(G, h, 44.0, 1.9)
                with G.wall((a[0] * (h - 0.5) / h, a[1] * (h - 0.5) / h), (b[0] * (h - 0.5) / h, b[1] * (h - 0.5) / h), 0.0,
                            inside=(0, 0)):
                    L = 2 * (h - 0.5)
                    for s in (L * 0.3, L * 0.7):
                        kit.blind_window(G, s, Y_SH + 2.5, 1.7, 7.0, 'round', 1.0, mullions=0, m_glass='cerna')
                    g1.pilaster_row(G, [0.4, L / 2, L - 0.4], Y_SH, Y_BEL - 0.4, w=0.7, d=0.3, m=M_T)
            g1.ring_balustrade(G, rect(-h, -h, h, h), Y_SH + 0.1, 1.0, M_T, post=0.45)


def college(G, ctx):
    lod0 = G.lod == 0
    G.part('kolej')
    g1.court_building(G, [COLLEGE], Y0 - 1.0, 21.0, 28.5, ('omitka_zluta', 1.02), 'tasky', floors=5, spacing=3.4,
                      plinth=3.5, m_plinth=('omitka_zluta', 0.88), dormer=6.5, inset=6.5, pil=0.0)
    r = [x for x in ctx['data']['ruian'] if x['kod'] == 21661324][0]
    G.part('dvorni_kridlo')
    g1.court_building(G, r['rings'], Y0, Y0 + 7.5, Y0 + 12.0, ('omitka_zluta', 0.95), 'tasky', spacing=3.2, inset=4.5)


def build(G, ctx):
    with G.at(AX.frame()):
        nave(G)
        presbytery(G)
        dome(G)
    facade(G)
    tower(G)
    college(G, ctx)
