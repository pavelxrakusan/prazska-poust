"""Emauzy – klášter Na Slovanech (vlastní model, G2) a kostel sv. Jana Nepomuckého na Skalce.

Gotický halový kostel Panny Marie a sv. Jeronýma: vysoká okna s kružbami, opěráky, polygonální presbytář,
strmá střecha s hřebenovou vížkou, na západním průčelí dvě protínající se betonové skořepinové věže
(F. M. Černý 1967) se zlacenými hroty. Na jih ambit kolem rajského dvora a konventní křídla s valbami,
západní dvůr s dalšími křídly, kaple sv. Kosmy a Damiána. Na východě barokní kostel sv. Jana Nepomuckého
na Skalce (K. I. Dientzenhofer) se dvěma úhlopříčně postavenými věžemi. Půdorys a výšky podle OSM a modelu IPR.
"""
import math

import numpy as np

import kit
import kit_g2 as K
from kit import Frame, ngon, rect, wall_box

SOURCE = 'vlastní model (tools/blender/dominanty/emauzy.py); půdorys a výšky podle IPR Praha a OpenStreetMap'
ATTRIBUTION = 'data base © IPR Praha; © přispěvatelé OpenStreetMap'
BUDGET = 60000

STONE = 'piskovec'
GOTH = 'kamen'
NAVE = (-22.0, 21.5, -3.2, 10.0)        # u0, u1, v0, v1 (svět, osa ~2°)
AISLE_N = (-29.5, 20.6, -9.4, -3.2)
AISLE_S = (-30.0, 19.8, 10.0, 16.4)
DEG = 2.0
O = (0.0, 3.5)

VIEWS = {
    'zapad_veze': dict(target=(-24, 30, 3), az=268, el=10, dist=110, lens=40),
    'jih_ambit': dict(target=(-10, 18, 25), az=200, el=25, dist=170, lens=40),
    'vez_detail': dict(target=(-24, 42, 3), az=240, el=12, dist=45, lens=55),
    'skalka': dict(target=(70, 25, 22), az=250, el=12, dist=90, lens=45),
    'shora_400': dict(target=(5, 15, 25), az=210, el=30, dist=400, lens=70),
}
REFS = {
    # kamery podle fotek: stanoviště ~1,7 m nad zemí (u leteckých výška letadla), směr a ohnisko odhadnuté z perspektivy
    '00_front': dict(target=(-10, 26, 18), az=268, el=5, dist=330, lens=85),
    '02_aerial': dict(target=(-20, 28, 10), az=272, el=5, dist=290, lens=85),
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


# ------------------------------------------------------------------------------------------------ kostel
def church(G):
    G.part('kostel_lod')
    y_aisle = 19.5
    with G.at(Frame.axis(O, DEG)):
        # boční lodi: vnější stěny s vysokými okny a opěráky (sever, jih), západ a východ jednoduché
        for (u0, u1, v0, v1), side in ((AISLE_N, 'n'), (AISLE_S, 's')):
            vo = v0 if side == 'n' else v1
            a, b = ((u1, vo), (u0, vo)) if side == 'n' else ((u0, vo), (u1, vo))
            L = u1 - u0
            with G.wall(a, b, 0.0, inside=((u0 + u1) / 2, (v0 + v1) / 2)):
                bays = K.bays(L, 8, 0.6)
                wins = [(s, 5.0, 2.2, 11.5, 'pointed') for s in bays]
                gothic(G, L, -0.5, y_aisle, wins)
                for i in range(len(bays) + 1):
                    s = 0.6 + i * (L - 1.2) / 8
                    kit.buttress(G, s, 1.4, 1.9, -0.5, y_aisle - 1.5, steps=2, m=GOTH, m_cap='kamen_svetly')
                if G.lod == 0:
                    K.cornice_wall(G, L, y_aisle, 0.5, 0.4, 'kamen_svetly', steps=1)
            kit.roof_shed(G, u0, u1, vo, (v0 + v1) / 2 + (2.8 if side == 'n' else -2.8), y_aisle, 27.5, m='tasky', overhang=0.4,
                          courses=5, step=0.08)
        # loď: stěny nad bočními loděmi, strmá sedlová střecha, presbytář
        u0, u1, v0, v1 = NAVE
        for a, b in (((u1, v0), (u0, v0)), ((u0, v1), (u1, v1))):
            with G.wall(a, b, 24.0, inside=((u0 + u1) / 2, (v0 + v1) / 2)):
                G.quad((0, 0, 0), (u1 - u0, 0, 0), (u1 - u0, 8.6, 0), (0, 8.6, 0), STONE, 5.0)
        for a, b in (((u0, v0), (u0, v1)), ((u1, v1), (u1, v0))):     # štítové zdi lodi nad bočními loděmi
            with G.wall(a, b, 19.0, inside=((u0 + u1) / 2, (v0 + v1) / 2)):
                G.quad((0, 0, 0), (v1 - v0, 0, 0), (v1 - v0, 13.4, 0), (0, 13.4, 0), STONE, 5.0)
        kit.roof_gable(G, u0, u1, v0, v1, 32.4, 38.6, m='tasky', overhang=0.5, courses=8, step=0.1, m_ridge='tasky_tmave',
                       m_gable=STONE)
        # hřebenová vížka
        kit.turret(G, (14.0, (v0 + v1) / 2), 0.7, 37.4, 39.6, 43.0, seg=6, m='plech_tmavy', m_roof='med', windows=3, corbel=0.0,
                   ball=0.18, spike=0.6)
        # presbytář (polygonální závěr) na východě
        G.part('kostel_presbytar')
        cu, cv = u1, (v0 + v1) / 2
        pts = [(cu + 4.4 * math.cos(a), cv + 6.6 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 5)]
        for i in range(len(pts) - 1):
            p, q = pts[i], pts[i + 1]
            L = math.hypot(q[0] - p[0], q[1] - p[1])
            with G.wall(p, q, 0.0, inside=(cu - 2.0, cv)):
                gothic(G, L, -0.5, 26.0, [(L / 2, 6.0, 1.9, 14.0, 'pointed')])
        G.pyramid(pts + [(cu - 0.1, cv)], 26.0, (cu, 36.0, cv), 'tasky')
        for p in pts:
            with G.at(Frame.dir_axis(p, (p[0] - cu, p[1] - cv))):
                G.box((0.9, -0.5, 0.0), (1.8, 21.0, 1.3), GOTH, mtop='kamen_svetly')
        # západní průčelí: dva bílé bloky s pultovými střechami a gotický portál
        G.part('zapadni_pruceli')
        uw = AISLE_N[0]
        with G.wall((uw, AISLE_S[3]), (uw, AISLE_N[2]), 0.0, inside=(0.0, 3.0)):
            L = AISLE_S[3] - AISLE_N[2]
            G.quad((0, -0.5, 0), (L, -0.5, 0), (L, 22.5, 0), (0, 22.5, 0), STONE, 4.0)
            K.glass(G, kit.window_outline(L / 2, 0.0, 3.4, 6.5, 'pointed', 0.85), 'drevo', 0.05)
            if G.lod == 0:
                o = kit.window_outline(L / 2, -0.1, 4.6, 7.6, 'pointed', 0.85)
                i = kit.window_outline(L / 2, 0.0, 3.4, 6.5, 'pointed', 0.85)
                K._band(G, o[1:] + o[:1], i[1:] + i[:1], 0.35, 'kamen_svetly', closed=False)
                for s_, w_, h_ in ((L / 2, 4.2, 11.5), (L / 2 - 7.5, 2.2, 8.5), (L / 2 + 7.5, 2.2, 8.5)):
                    oi = kit.window_outline(s_, 8.6, w_, h_, 'pointed', 0.85)
                    oo = kit.window_outline(s_, 8.4, w_ + 0.7, h_ + 0.5, 'pointed', 0.85)
                    K.glass(G, oi, 'sklo', 0.05)
                    K._band(G, oo[1:] + oo[:1], oi[1:] + oi[:1], 0.25, 'kamen_svetly', closed=False)
                    wall_box(G, s_ - 0.08, s_ + 0.08, 8.6, 8.6 + h_ - 2.0, 0.0, 0.12, 'kamen_svetly', bottom=False)
        G.prism(rect(uw - 0.2, AISLE_N[2], NAVE[0], AISLE_S[3]), 22.1, 22.5, STONE, mtop='plech_tmavy')
    # betonové věže (skořepiny) – ve světě, podle OSM
    G.part('vez_betonova')
    # dvě skořepiny se rozbíhají od společné paty: při pohledu od západu dva hroty a mezi nimi údolí (V),
    # pod ním prosklený lomený štít
    shell(G, (-21.6, -7.0), (-26.3, 6.0), (-24.3, 1.6), 22.2, 52.2, bulge=1.0)
    shell(G, (-22.1, 12.8), (-26.2, -0.2), (-24.4, 4.2), 22.2, 50.0, bulge=1.0)
    pts = [(-25.8, 22.6, -0.4)] + [(-25.8, 22.6 + 12.0 * math.sin(math.pi / 2 * k / 6) ** 0.7, -0.4 + 3.3 * (1 - math.cos(math.pi / 2 * k / 6)))
                                   for k in range(1, 7)]
    pts = pts + [(x, y, 6.2 - (z + 0.4)) for x, y, z in pts[::-1]]
    G.poly_away(pts, 'sklo', (-20.0, 30.0, 2.9))
    G.poly_away([(x + 0.3, y, z) for x, y, z in pts], 'cerna', (-30.0, 30.0, 2.9))
    if G.lod == 0:
        for z in (1.3, 2.9, 4.5):
            G.box((-25.9, 22.6 + 4.5, z), (0.15, 9.0, 0.12), 'ocel_svetla')


def gothic(G, L, y0, y1, wins, m=STONE):
    """Stěna s gotickými okny (sklo s kružbou na líci, bez otvorů)."""
    G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), m, 4.0)
    for s, y, w, h, kind in wins:
        o = kit.window_outline(s, y, w, h, kind, 0.85)
        K.glass(G, o, 'sklo', 0.04)
        if G.lod == 0:
            oo = kit.window_outline(s, y - 0.25, w + 0.5, h + 0.5, kind, 0.85)
            K._band(G, oo[1:] + oo[:1], o[1:] + o[:1], 0.12, 'kamen_svetly', closed=False)
            wall_box(G, s - 0.07, s + 0.07, y, y + h - 1.6, 0.0, 0.1, 'kamen_svetly', bottom=False)
            K._band(G, ngon((s, y + h - 1.1), w * 0.28, 8, 90), ngon((s, y + h - 1.1), w * 0.18, 8, 90), 0.1, 'kamen_svetly')


def shell(G, a, b, top_xz, y0, y1, bulge=1.5, rows=9, cols=7, t=0.35):
    """Zakřivená betonová skořepina: patka podél úsečky a → b (v y0), hrot nad top_xz (y1), prohnutá o bulge
    kolmo k patce; oboustranná (líc i rub), zlacený hrot."""
    if G.lod >= 1:
        rows, cols = 4, 3
    a, b, T = np.array([a[0], y0, a[1]]), np.array([b[0], y0, b[1]]), np.array([top_xz[0], y1, top_xz[1]])
    d = b - a
    nrm = np.cross(d, [0, 1, 0])
    nrm /= np.linalg.norm(nrm)
    P = np.zeros((rows + 1, cols + 1, 3))
    for j in range(rows + 1):
        v = j / rows
        for i in range(cols + 1):
            u = i / cols
            base = a + d * u
            f = v ** 1.6          # skořepina zůstává široká do půl výšky, k hrotu se rychle zužuje
            p = base + (T - base) * f
            p[1] = y0 + (y1 - y0) * v
            # prohnutí: nejvíc uprostřed patky a v dolních dvou třetinách
            p = p + nrm * bulge * math.sin(math.pi * u) * math.sin(math.pi * min(1.0, v * 1.2)) * (1 - v)
            # zúžení k hrotu do špičatého oblouku
            P[j, i] = p
    for j in range(rows):
        for i in range(cols):
            q = [P[j, i], P[j, i + 1], P[j + 1, i + 1], P[j + 1, i]]
            n0 = np.cross(q[1] - q[0], q[3] - q[0])
            off = n0 / (np.linalg.norm(n0) or 1) * t
            mm = 'g2_beton_emauzy' if j < rows - 1 else 'zlato'
            G.poly([tuple(x + off * 0.5) for x in q], mm)
            G.poly([tuple(x - off * 0.5) for x in q[::-1]], mm)
    # boční hrany (tloušťka) podél okrajů: normála od středu skořepiny
    for edge in (P[:, 0], P[:, -1]):
        for j in range(rows):
            p, q = edge[j], edge[j + 1]
            n0 = np.cross(P[min(j + 1, rows), 1] - P[j, 0], P[j, 1] - P[j, 0])
            off = n0 / (np.linalg.norm(n0) or 1) * t * 0.5
            quad = [p + off, q + off, q - off, p - off]
            G.poly([tuple(x) for x in quad], 'g2_beton_emauzy')
            G.poly([tuple(x) for x in quad[::-1]], 'g2_beton_emauzy')


# ------------------------------------------------------------------------------------------------ klášter
def monastery(G):
    G.part('ambit_a_konvent')
    wings = [  # (prstenec, okap, hřeben, omítka, patra)
        (rect(-33.6, 16.2, -18.4, 59.8), 19.5, 29.8, 'omitka_okr', 4),       # západní křídlo ambitu
        (rect(-33.6, 43.1, 17.9, 60.8), 19.5, 30.4, 'omitka_okr', 4),        # jižní křídlo
        (rect(3.0, 16.6, 18.2, 43.2), 19.0, 29.0, 'omitka_okr', 4),          # východní křídlo
        (rect(-66.0, 11.3, -57.0, 52.0), 14.0, 20.0, 'omitka_okr', 3),    # západní dvůr: západní křídlo
        (rect(-64.2, 11.3, -33.6, 22.8), 14.0, 20.5, 'omitka_okr', 3),    # severní křídlo
        (rect(-70.0, 52.0, -33.4, 70.0), 15.5, 24.0, 'omitka_okr', 3),    # jižní křídlo
    ]
    for r, eave, ridge, m, fl in wings:
        kit.house_block(G, r, -0.5, eave, ridge, m_wall=m, m_roof='tasky_tmave', floors=fl, roof_inset=min(7.0, (ridge - eave) * 1.1))
    # rizalit západního křídla se štítem a mozaikou sv. Josefa (podle fotky 01_side)
    with G.wall((-33.6, 46.0), (-33.6, 30.0), 0.0, inside=(-25.0, 38.0)):
        w0, w1 = 4.6, 11.4
        wall_box(G, w0, w1, -0.5, 19.5, 0.0, 0.5, 'omitka_okr', bottom=False)
        G.poly([(w0, 19.5, 0.5), (w1, 19.5, 0.5), ((w0 + w1) / 2, 27.5, 0.5)], 'omitka_okr')
        G.poly([(w1, 19.5, 0.0), (w0, 19.5, 0.0), ((w0 + w1) / 2, 27.5, 0.0)], 'omitka_okr')
        K.glass(G, kit.window_outline(8.0, 11.0, 3.0, 11.5, 'pointed', 0.8), 'g2_mozaika', 0.55)
        if G.lod == 0:
            K.glass(G, ngon((8.0, 17.0), 0.8, 8), 'zlato', 0.6)
            oo = kit.window_outline(8.0, 10.7, 3.8, 12.2, 'pointed', 0.8)
            ii = kit.window_outline(8.0, 11.0, 3.0, 11.5, 'pointed', 0.8)
            K._band(G, oo[1:] + oo[:1], ii[1:] + ii[:1], 0.65, 'stuk', closed=False)
            for s_ in (2.0, 14.0):       # opěráky přízemí
                wall_box(G, s_ - 0.5, s_ + 0.5, -0.5, 7.5, 0.0, 1.0, 'omitka_okr')
    # ambit: arkády do rajského dvora
    G.part('rajsky_dvur')
    court = (-18.4, 16.6, 3.0, 43.1)
    if G.lod == 0:
        u0, v0, u1, v1 = court
        for a, b, ins, nm in K.faces_of_rect(u0, v0, u1, v1):
            if nm == 'sever':
                continue
            # stěny do dvora: normála do dvora (inside = bod mimo dvůr)
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            c = ((u0 + u1) / 2, (v0 + v1) / 2)
            out = (mid[0] + (mid[0] - c[0]) * 0.2, mid[1] + (mid[1] - c[1]) * 0.2)
            with G.wall(b, a, 0.0, inside=out):
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                n = max(2, int(L / 3.3))
                for s in K.bays(L, n, 0.4):
                    o = kit.window_outline(s, 0.3, 2.3, 4.4, 'pointed', 0.8)
                    K.glass(G, o, 'cerna', 0.04)
                    oo = kit.window_outline(s, 0.25, 2.7, 4.75, 'pointed', 0.8)
                    K._band(G, oo[1:] + oo[:1], o[1:] + o[:1], 0.1, 'kamen_svetly', closed=False)
                K.band(G, L, 5.6, 0.35, 0.2, 'kamen_svetly')
        # tráva a kašna ve dvoře
        G.poly([(p[0], 0.15, p[1]) for p in rect(u0 + 2.5, v0 + 2.5, u1 - 2.5, v1 - 2.5)[::-1]], 'zelen')
    G.part('kaple_kosmy_damiana')
    chap = [(-52.9, -17.4), (-42.1, -16.5), (-42.2, -15.1), (-41.5, -14.9), (-37.7, -15.1), (-38.3, -7.6), (-42.1, -8.6),
            (-42.8, -7.0), (-59.0, -8.1), (-59.0, -9.2), (-60.0, -9.2), (-59.6, -17.9)]
    for a, b, L, ins in walk(chap):
        with G.wall(a, b, 0.0, inside=ins):
            G.quad((0, 2.0, 0), (L, 2.0, 0), (L, 15.0, 0), (0, 15.0, 0), STONE, 4.0)
            if L > 5:
                for s in K.bays(L, max(1, int(L / 4.5)), 0.6):
                    K.glass(G, kit.window_outline(s, 6.0, 1.4, 5.2, 'pointed', 0.85), 'sklo', 0.04)
    with G.at(Frame.axis((-48.9, -12.4), 3.0)):
        kit.roof_gable(G, -11.2, 10.6, -4.6, 4.6, 15.0, 21.2, m='tasky', overhang=0.4, courses=5, step=0.08, m_gable=STONE)
    kit.turret(G, (-56.4, -13.0), 0.55, 19.0, 20.2, 22.6, seg=6, m='plech_tmavy', m_roof='med', windows=2, corbel=0.0, ball=0.12,
               spike=0.4)


# ------------------------------------------------------------------------------------------------ sv. Jan na Skalce
SKALKA = [(53.4, 12.9), (58.0, 10.3), (60.2, 14.2), (64.2, 11.0), (68.1, 12.7), (72.9, 11.8), (74.5, 12.3), (77.0, 15.9),
          (81.3, 17.1), (81.7, 12.9), (83.2, 11.8), (87.0, 12.2), (87.8, 13.5), (85.9, 33.2), (84.6, 34.2), (80.6, 33.6),
          (79.6, 32.3), (80.0, 28.5), (79.3, 28.4), (75.2, 29.4), (72.4, 32.4), (71.2, 32.6), (66.7, 30.6), (62.4, 31.6),
          (58.7, 26.9), (56.6, 29.8), (55.6, 29.9), (51.6, 26.7), (53.3, 24.1), (52.8, 21.9), (53.5, 21.3), (53.4, 17.1),
          (54.5, 15.7)]


def skalka(G):
    G.part('sv_jan_na_skalce')
    yb = 5.0
    W = 'omitka_bila'
    for a, b, L, ins in walk(kit.simplify_ring(SKALKA, 0.4)):
        with G.wall(a, b, yb, inside=ins):
            G.quad((0, -1.0, 0), (L, -1.0, 0), (L, 18.0, 0), (0, 18.0, 0), W, 4.0)
            if L > 3.5:
                for s in K.bays(L, max(1, int(L / 4.0)), 0.5):
                    K.win(G, s, 5.0, 1.6, 6.0, 'round', m_trim='stuk', frame=0.25)
            if G.lod == 0:
                K.cornice_wall(G, L, 18.0, 0.8, 0.7, 'stuk')
    G.poly([(p[0], yb + 17.8, p[1]) for p in kit.ring_pos(SKALKA)[::-1]], 'plech_tmavy')
    # oválná loď s mansardou (střední část) a presbytář
    nave = ngon((70.0, 22.0), 9.5, 12 if G.lod == 0 else 8)
    nave = [(70.0 + (p[0] - 70.0) * 1.15, 22.0 + (p[1] - 22.0) * 0.95) for p in nave]
    G.prism(nave, yb + 17.5, yb + 20.5, W, top=False)
    K.mansard(G, nave, yb + 20.5, yb + 25.5, yb + 28.8, 1.6, 5.0, m='bridlice', m_top='bridlice')
    G.sphere((70.0, yb + 29.3, 22.0), 0.4, 'zlato', seg=6, rings=3)
    with G.at(Frame.axis((83.6, 23.1), 96.0)):
        kit.roof_gable(G, -10.2, 10.2, -3.6, 3.6, yb + 17.8, yb + 24.6, m='bridlice', overhang=0.3, courses=4, step=0.06,
                       hip0=3.0, hip1=3.0)
    # dvě úhlopříčné věže (západní průčelí)
    for c, deg in (((55.6, 26.0), 38.0), ((56.8, 14.0), -28.0)):
        with G.at(Frame.axis(c, deg)):
            h = 2.9
            for a, b, ins, nm in K.faces_of_rect(-h, -h, h, h):
                with G.wall(a, b, yb, inside=ins):
                    G.quad((0, -1.0, 0), (2 * h, -1.0, 0), (2 * h, 26.0, 0), (0, 26.0, 0), W, 4.0)
                    K.win(G, h, 19.0, 1.4, 3.6, 'round', m_glass='cerna', m_trim='stuk', frame=0.25)
                    K.win(G, h, 8.0, 1.2, 3.2, 'round', m_trim='stuk', frame=0.2)
                    if G.lod == 0:
                        K.cornice_wall(G, 2 * h, 26.0, 0.8, 0.6, 'stuk')
                        K.pilaster_row(G, [0.3, 2 * h - 0.3], 0.0, 25.0, w=0.5, d=0.25, m='stuk')
            prof = [(h * 1.45, yb + 26.2), (h * 1.3, yb + 27.6), (h * 0.95, yb + 29.0), (h * 0.55, yb + 30.4), (h * 0.35, yb + 31.0)]
            G.lathe((0, 0), prof, 'med', seg=4, rot=45.0, cap=True)
            G.prism(ngon((0, 0), 1.0, 8), yb + 31.0, yb + 33.6, W, top=False)
            kit.onion(G, (0, 0), 1.2, yb + 33.6, 3.6, m='med', seg=10 if G.lod == 0 else 6, ball=0.25)
            if G.lod == 0:
                G.box((0, yb + 37.6, 0), (0.12, 1.4, 0.12), 'zlato')
                G.box((0, yb + 38.5, 0), (0.7, 0.12, 0.12), 'zlato')
    # dvouramenné schodiště před průčelím
    if G.lod == 0:
        for k in range(6):
            G.box((50.4 - k * 0.8, yb - 0.6 * (k + 1), 20.0), (0.8, 0.6, 9.0 + k * 1.2), 'zula')


def build(G, ctx):
    church(G)
    monastery(G)
    skalka(G)
