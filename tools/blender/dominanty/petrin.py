"""Petřínská rozhledna (1891, F. Prášil, J. Souček): osmiboká ocelová příhradová věž (napodobenina Eiffelovy věže
v měřítku asi 1 : 5) s centrálním schodišťovým válcem, dolní ochozem ve 20 m, prosklenou vyhlídkovou kabinou
nahoře, lucernou a stožárem; u paty vstupní pavilon.

Rozměry: OSM building:part (osmiúhelník r ≈ 11,3 m u paty, ochoz r ≈ 8,2 m v 18–22 m, horní plošina 50–55 m,
vrchol 66 m), RÚIAN pata. Osy x východ, y nahoru, z jih, počátek = manifest. Natočení osmiúhelníku z OSM (32,8°).
"""
import math

import numpy as np

import kit
import kit_g1 as g1
from kit import ngon, rect

SOURCE = 'Vlastní model (Blender, tools/blender/dominanty/petrin.py) podle OSM a RÚIAN'
ATTRIBUTION = 'Rozměry © přispěvatelé OpenStreetMap (ODbL), © ČÚZK (RÚIAN, CC BY 4.0)'
BUDGET = 25000

C = (-0.3, 0.3)
ROT = 32.8
Y0 = 1.5
M = 'g1_ocel_rozhledna'
M_D = ('g1_ocel_rozhledna', 0.82)

# poloměr nároží osmiúhelníku podle výšky (nad Y0): rozšířená pata, ochoz, štíhlý dřík, kabina
PROF = [(0.0, 13.6), (4.0, 11.0), (9.0, 8.6), (14.0, 7.1), (19.5, 6.1), (25.0, 5.3), (31.0, 4.5), (37.0, 3.8),
        (43.0, 3.2), (48.5, 2.75), (50.0, 2.7)]
Y_CAB0, Y_CAB1 = Y0 + 50.0, Y0 + 54.0
Y_TOP = 66.8

VIEWS = {
    'celek': dict(target=(0.0, 32.0, 0.0), az=200, el=6, dist=150, lens=45),
    'pata': dict(target=(0.0, 10.0, 0.0), az=150, el=12, dist=52, lens=35),
    'vrchol': dict(target=(0.0, 55.0, 0.0), az=230, el=8, dist=36, lens=50),
    'shora': dict(target=(0.0, 30.0, 0.0), az=320, el=50, dist=140, lens=45),
}
# 00_front je dálkový pohled ze Starého Města přes Vltavu (věž je jen tečka na kopci), bez terénu se srovnat nedá
REFS = {
    '01_side': dict(target=(-0.3, 30.0, 0.3), az=200, el=-30, dist=58, lens=18),     # od vstupu do pavilonu
    '02_detail': dict(target=(0.0, 30.0, 0.0), az=200, el=-30, dist=60, lens=32),    # v noci zdola z parku
}


def r_at(h):
    for (h0, r0), (h1, r1) in zip(PROF[:-1], PROF[1:]):
        if h <= h1:
            return r0 + (r1 - r0) * (h - h0) / (h1 - h0)
    return PROF[-1][1]


def corner(i, h, dr=0.0):
    a = math.radians(ROT + 45.0 * i)
    r = r_at(h) + dr
    return (C[0] + r * math.cos(a), Y0 + h, C[1] + r * math.sin(a))


def lattice(G):
    lod0 = G.lod == 0
    G.part('konstrukce')
    hs = [p[0] for p in PROF]
    if not lod0:
        # lod1: nohy po dvou polích, tři vodorovné pásy
        hh = hs[::2] + ([hs[-1]] if hs[-1] != hs[::2][-1] else [])
        for i in range(8):
            for h0, h1 in zip(hh[:-1], hh[1:]):
                G.rod(corner(i, h0), corner(i, h1), 0.45, M, seg=3)
        for h in (9.0, 31.0):
            for i in range(8):
                G.rod(corner(i, h), corner(i + 1, h), 0.2, M_D, seg=3)
        return
    for i in range(8):
        for h0, h1 in zip(hs[:-1], hs[1:]):
            k = 1.0 - 0.45 * h0 / 50.0
            # nárožní sloup jako příhradový nosník: dva pasy a cikcak mezi nimi
            a, b = corner(i, h0), corner(i, h1)
            ai, bi = corner(i, h0, -0.75 * k), corner(i, h1, -0.75 * k)
            G.rod(a, b, 0.2 * k, M, seg=4)
            G.rod(ai, bi, 0.16 * k, M, seg=4)
            n = max(2, int((h1 - h0) / 1.6))
            for j in range(n):
                t0, t1 = j / n, (j + 1) / n
                p = tuple(a[q] + (b[q] - a[q]) * t0 for q in range(3))
                q2 = tuple(ai[q] + (bi[q] - ai[q]) * t1 for q in range(3))
                G.rod(p, q2, 0.05, M_D, seg=3)
    for h0, h1 in zip(hs[:-1], hs[1:]):
        for i in range(8):
            a0, a1 = corner(i, h0), corner(i + 1, h0)
            b0, b1 = corner(i, h1), corner(i + 1, h1)
            G.rod(a0, a1, 0.16, M, seg=4)                      # vodorovné pásy
            G.rod(a0, b1, 0.08, M_D, seg=3)                   # ondřejské kříže
            G.rod(a1, b0, 0.08, M_D, seg=3)
            if h1 - h0 > 5.0:                                  # mezilehlý pás ve vysokých polích
                hm = (h0 + h1) / 2
                G.rod(corner(i, hm), corner(i + 1, hm), 0.07, M_D, seg=3)
    # vnitřní pás nohou k jádru po 9 m (výztuhy)
    for h in (9.0, 19.5, 31.0, 43.0):
        for i in range(0, 8, 2):
            p = corner(i, h)
            G.rod(p, (C[0] + (p[0] - C[0]) * 0.22, p[1], C[2 - 1] + (p[2] - C[1]) * 0.22), 0.07, M_D, seg=3)


def core(G):
    lod0 = G.lod == 0
    G.part('schodiste')
    G.prism(ngon(C, 0.8, 8), Y0, Y_CAB0, ('g1_ocel_rozhledna', 0.8), top=False)
    if lod0:
        # šroubovice schodiště (zábradlí) kolem válce
        n = 140
        pts = [(C[0] + 1.32 * math.cos(2 * math.pi * k / 14), Y0 + 0.5 + (Y_CAB0 - Y0 - 1.0) * k / n,
                C[1] + 1.32 * math.sin(2 * math.pi * k / 14)) for k in range(n + 1)]
        pts = [(C[0] + (p[0] - C[0]) * 0.75, p[1], C[1] + (p[2] - C[1]) * 0.75) for p in pts]
        for p, q in zip(pts[:-1], pts[1:]):
            G.rod(p, q, 0.05, 'ram', seg=3)


def galleries(G):
    lod0 = G.lod == 0
    G.part('ochozy')
    # dolní ochoz (18–20 m nad patou): osmiboká plošina přesahující nohy, zábradlí
    for (hb, ro, rail) in ((19.5, 8.3, 1.1), (49.6, 4.3, 1.1)):
        ring = ngon(C, ro, 8, ROT)
        G.prism(ring, Y0 + hb - 0.45, Y0 + hb, M, mtop=('zula', 0.9), bottom=True)
        if lod0:
            for i in range(8):
                a, b = ring[i], ring[(i + 1) % 8]
                for k in range(6):
                    t = k / 6
                    p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                    G.rod((p[0], Y0 + hb, p[1]), (p[0], Y0 + hb + rail, p[1]), 0.035, 'ram', seg=3)
                G.rod((a[0], Y0 + hb + rail, a[1]), (b[0], Y0 + hb + rail, b[1]), 0.05, 'ram', seg=3)
                G.rod((a[0], Y0 + hb + rail * 0.5, a[1]), (b[0], Y0 + hb + rail * 0.5, b[1]), 0.03, 'ram', seg=3)
                # konzoly pod ochozem
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                p_in = corner(i, hb - 2.6)
                G.rod((a[0], Y0 + hb - 0.45, a[1]), p_in, 0.08, M_D, seg=3)
        else:
            G.prism(ring, Y0 + hb, Y0 + hb + rail, 'ram', top=False)
    # prosklená místnost na dolním ochozu
    G.prism(ngon(C, 6.0, 8, ROT), Y0 + 19.5, Y0 + 22.3, 'sklo', top=False)
    G.prism(ngon(C, 6.3, 8, ROT), Y0 + 22.3, Y0 + 22.7, M, top=False)


def cabin(G):
    lod0 = G.lod == 0
    G.part('kabina')
    r = 3.3
    ring = ngon(C, r, 8, ROT)
    G.prism(ring, Y_CAB0, Y_CAB0 + 1.0, M, top=False)
    G.prism(ngon(C, r - 0.05, 8, ROT), Y_CAB0 + 1.0, Y_CAB1, 'sklo', top=False)
    if lod0:
        for i in range(8):
            p = ring[i]
            G.rod((p[0], Y_CAB0 + 1.0, p[1]), (p[0], Y_CAB1, p[1]), 0.09, M, seg=4)
        kit.cornice(G, ring, Y_CAB1 + 0.35, 0.35, 0.3, M, steps=1)
    # plochá střecha kabiny a příhradový anténní stožár (dnešní stav)
    G.prism(ngon(C, r + 0.35, 8, ROT), Y_CAB1, Y_CAB1 + 0.6, ('omitka_bila', 0.95), mtop=('plech', 1.0))
    ya, yt = Y_CAB1 + 0.6, Y_TOP - 0.2
    sq = [(C[0] + 1.1 * math.cos(math.radians(45 + 90 * k)), C[1] + 1.1 * math.sin(math.radians(45 + 90 * k))) for k in range(4)]
    for p in sq:
        G.rod((p[0], ya, p[1]), (C[0] + (p[0] - C[0]) * 0.6, yt, C[1] + (p[1] - C[1]) * 0.6), 0.1, M, seg=3)
    if lod0:
        n = 8
        for j in range(n):
            y = ya + (yt - ya) * j / n
            k = 1.0 - 0.4 * j / n
            pts = [(C[0] + (p[0] - C[0]) * k, y, C[1] + (p[1] - C[1]) * k) for p in sq]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                G.rod(a, b, 0.05, M, seg=3)
            G.rod(pts[0], pts[2], 0.04, M, seg=3)
        # panelové antény ve dvou patrech (foto 01_side, 02_detail: stožár ~2 m široký, ~10 m vysoký)
        for j, yy in enumerate((ya + 3.5, ya + 7.0)):
            for k in range(4):
                a = math.radians(45 * j + 90 * k)
                G.box((C[0] + 0.95 * math.cos(a), yy, C[1] + 0.95 * math.sin(a)), (0.35, 1.6, 0.35), ('omitka_bila', 1.0))


def pavilion(G, ctx):
    lod0 = G.lod == 0
    G.part('pavilon')
    # vstupní pavilon mezi nohami (osmiboký, bílý, nízká plechová střecha); patky nohou na obrysu OSM
    # dlážděná terasa kolem paty v obrysu OSM (s výběžky patek)
    terr = kit.ring_pos(kit.simplify_ring(kit.ring_pos(g1.osm_ring(ctx, 'w/27337091')), 0.4))
    G.prism(terr, Y0 - 1.0, Y0 + 0.25, ('zula', 0.95), top=False)
    for a, b, c in g1._tess(terr, []):
        G.poly_away([(a[0], Y0 + 0.25, a[1]), (b[0], Y0 + 0.25, b[1]), (c[0], Y0 + 0.25, c[1])], ('zula', 0.95), (C[0], Y0 - 2, C[1]))
    ring = kit.ring_pos(ngon(C, 10.6, 8, ROT + 22.5))
    G.prism(ring, Y0 - 1.0, Y0 + 4.2, ('omitka_bila', 1.0), top=False)
    G.pyramid(ngon(C, 11.2, 8, ROT + 22.5), Y0 + 4.2, (C[0], Y0 + 7.4, C[1]), ('plech', 1.0))
    for i in range(8):
        p = corner(i, 0.0)
        G.box((p[0], Y0 - 0.6, p[2]), (1.7, 1.3, 1.7), ('kamen', 1.0), mtop=('kamen', 1.0))
    if lod0:
        g1.cornice_band(G, ring, Y0 + 4.2, 0.3, 0.25, 'stuk')
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 3.0:
                continue
            with G.wall(a, b, 0.0, inside=kit.inside_pt(a, b)):
                n = max(1, int(L / 2.6))
                for k in range(n):
                    s = L * (k + 0.5) / n
                    kit.rect_window(G, s, Y0 + 0.8, 1.1, 1.9, depth=0.12, m_trim='stuk')


def build(G, ctx):
    lattice(G)
    core(G)
    galleries(G)
    cabin(G)
    pavilion(G, ctx)
