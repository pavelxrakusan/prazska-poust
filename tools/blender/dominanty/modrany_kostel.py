"""Kostel Nanebevzetí Panny Marie v Modřanech: malý jednolodní kostel gotického původu s barokní úpravou.

Orientace podle RÚIAN a fotek (Wikimedia Commons, MartinVeselka a Ladislav Pelcl): na ZÁPADĚ průčelí s barokním
štítem (nástavec s lizénami, volutová křídla, trojúhelníkový štítek se zlatou monstrancí) a před ním polygonální
předsíň (v RÚIAN zkosený výstupek u −17,4 m), na VÝCHODĚ presbytář se zkosenými nárožími a valbou, na jeho severu
sakristie (výstupek u 7,4–13 m), na severu lodi boční předsíňka. Krémová omítka, světle okrové pilastry, šambrány
a římsy, pálené tašky. Na hřebeni nad presbytářem sanktusník: čtyřboký sokl, otevřená lucerna, měděná zvonovitá
helmice, makovice a patriarší kříž.

Výšky: okap 8,9 m a hřeben 13,3 m (IPR Budovy 3D, nejvyšší bod střechy 13,8 m); štít průčelí a sanktusník starý model
nemá, odhad z fotky „Modřany – kostel Nanebevzetí Panny Marie (1)“ (pohled z jihu, měřítko podle okapu a hřebene):
nástavec štítu ~15,5 m, monstrance ~16,6 m, sanktusník (kříž) ~21,3 m.
Dříve byl model otočený (presbytář na západě): polygonální výstupek na západě je předsíň, ne presbytář – jasně to
ukazuje fotka průčelí (3) s předsíní se zkosenými rohy a fotka (Pelcl 03) z východu, kde je valba se sanktusníkem.
Osy: u k východu (−8,5° od +x), v k jihu.
"""
import math

import kit
import kit_g3 as K
from kit import Frame, ngon, rect

SOURCE = 'vlastní model (tools/blender/dominanty/modrany_kostel.py); půdorys a výšky z IPR Praha a RÚIAN, štít a sanktusník podle fotek'
ATTRIBUTION = 'data base © IPR Praha (CC BY 4.0), RÚIAN ČÚZK (CC BY 4.0); model Pražská poušť'
BUDGET = 15000

AX = ((0.0, 0.0), -8.5)
M, MT, MR = 'omitka_kremova', 'omitka_okrova_svetla', 'tasky'
TURRET = True                # sanktusník (výška nad tolerancí starého modelu je skutečná, viz docstring)
G0 = 0.9                     # terén (DMR) nad počátkem
NU0, NU1 = -14.0, 13.4       # loď + presbytář (RÚIAN), zkosený závěr do 14,7
NV0, NV1 = -3.6, 5.6
VC = 1.0
EAVE, RIDGE = 8.9, 13.3
TU = 8.2                     # sanktusník na konci hřebene nad presbytářem (fotka z jihu)

# obrys lodi a presbytáře (RÚIAN v osách u, v; bez předsíní a sakristie), CCW v (u, v)
BODY = [(-14.0, -3.6), (1.1, -3.6), (1.1, -2.5), (6.8, -2.5), (6.8, -3.6), (13.4, -3.6), (14.7, -2.3), (14.7, 4.5),
        (13.4, 5.5), (6.8, 5.5), (6.8, 4.5), (1.1, 4.5), (1.1, 5.6), (-14.0, 5.6)]
PORCH = [(-14.0, -2.1), (-17.35, -1.0), (-17.35, 2.9), (-14.0, 4.1)]

VIEWS = {
    'jz': dict(target=(-2, 7, 2), az=215, el=14, dist=62, lens=40),
    'sv': dict(target=(0, 7, 0), az=35, el=16, dist=65, lens=40),
    'zapad': dict(target=(-14.2, 8, 3.1), az=255, el=4, dist=40, lens=40),
    'shora': dict(target=(0, 5, 6), az=200, el=50, dist=80, lens=40),
}
REFS = {
    # pohledy (target v herních osách x, y, z); normála průčelí míří na az 261,5°, jižního boku na 171,5°
    # (1) jižní bok přes hřbitovní zeď, průčelí vlevo, sanktusník vpravo
    '00_front': dict(target=(-3.3, 7.0, 1.5), az=172, el=-1, dist=44, lens=34),
    # (2) průčelí s předsíní zespodu z jihozápadu, sanktusník vzadu
    '01_side': dict(target=(-4, 8.0, 2.5), az=228, el=-9, dist=50, lens=42),
    # Pelcl 01: předsíň a průčelí z jihozápadu ve večerním slunci
    '02_front': dict(target=(-9.5, 8.0, 4.5), az=214, el=-5, dist=36, lens=34),
    # (3) průčelí zespodu ze schodů (osově)
    '03_detail': dict(target=(-14.2, 8.5, 3.1), az=261.5, el=-28, dist=13, lens=22),
    # Pelcl 03: silueta presbytáře se sanktusníkem z východu proti západu slunce
    '04_detail': dict(target=(8.3, 12.0, -0.2), az=84, el=-7, dist=40, lens=42),
}


def sw(s, y0, w, h, **kw):
    d = dict(s=s, y0=y0, w=w, h=h, kind='segment', k=0.12, tracery=False, depth=0.4, splay=0.12, m_frame=MT,
             mullions=1, transoms=1, m_glass='cerna')
    d.update(kw)
    return d


def face_s(a, b, u):
    """Poloha s bodu na ose u ve stěně a→b (stěny podél u)."""
    return abs(u - a[0])


# okna lodi (u) podle fotky z jihu: dvě v lodi, jedno v užší střední části, jedno v presbytáři
WIN_S = {5.6: (-9.6, -4.0), 4.5: (3.95,), 5.5: (10.1,), -3.6: (-3.0,), -2.5: (3.95,)}


def facade_gable(G, L):
    """Barokní štít průčelí: šikmá křídla s volutami, nástavec s lizénami, trojúhelníkový štítek, monstrance."""
    y0 = EAVE
    c = L / 2
    hw = 1.95                       # polovina šířky nástavce
    pts = [(0.0, y0), (L, y0), (c + hw + 0.35, y0 + 2.5), (c + hw + 0.55, y0 + 2.95), (c + hw + 0.25, y0 + 3.35),
           (c + hw, y0 + 3.35), (c + hw, y0 + 5.7), (c + hw + 0.3, y0 + 5.7), (c, y0 + 6.7), (c - hw - 0.3, y0 + 5.7),
           (c - hw, y0 + 5.7), (c - hw, y0 + 3.35), (c - hw - 0.25, y0 + 3.35), (c - hw - 0.55, y0 + 2.95),
           (c - hw - 0.35, y0 + 2.5)]
    if G.lod >= 1:
        pts = [(0.0, y0), (L, y0), (c + hw, y0 + 2.9), (c + hw, y0 + 5.7), (c, y0 + 6.7), (c - hw, y0 + 5.7),
               (c - hw, y0 + 2.9)]
    G.extrude_profile(pts, -0.5, 0.2, M, mside=MT)
    if G.lod == 0:
        # lizény nástavce, římsa pod štítkem, oplechování šikmých křídel
        for s in (c - hw + 0.35, c + hw - 0.35):
            kit.wall_box(G, s - 0.32, s + 0.32, y0 + 0.2, y0 + 5.5, 0.2, 0.34, MT, bottom=False)
        kit.wall_box(G, c - hw - 0.3, c + hw + 0.3, y0 + 5.45, y0 + 5.75, 0.2, 0.45, MT)
        kit.wall_box(G, c - hw - 0.4, c + hw + 0.4, y0 + 3.2, y0 + 3.4, 0.2, 0.32, MT)
        for sd in (-1, 1):            # voluty (kruhové terče)
            vc = (c + sd * (hw + 0.2), y0 + 2.95)
            kit._band(G, ngon(vc, 0.42, 10), ngon(vc, 0.2, 10), 0.36, MT, side=True)
        for sd in (-1, 1):            # oplechované okraje křídel
            p0 = (c + sd * (L / 2), y0)
            p1 = (c + sd * (hw + 0.35), y0 + 2.5)
            n = 5
            for k in range(n):
                t0, t1 = k / n, (k + 1) / n
                sa = p0[0] + (p1[0] - p0[0]) * t0
                sb = p0[0] + (p1[0] - p0[0]) * t1
                ya = p0[1] + (p1[1] - p0[1]) * t0
                yb = p0[1] + (p1[1] - p0[1]) * t1
                kit.wall_box(G, min(sa, sb), max(sa, sb), min(ya, yb) - 0.05, max(ya, yb) + 0.12, 0.2, 0.32, MT)
    # zlatá monstrance (paprsčitá) na vrcholu štítku
    ym = y0 + 7.35
    G.poly([(c + 0.3 * math.cos(math.radians(a)), ym + 0.3 * math.sin(math.radians(a)), 0.05) for a in range(0, 360, 36)],
           'zlato')
    if G.lod == 0:
        for k in range(12):
            a = math.radians(k * 30)
            G.rod((c + 0.3 * math.cos(a), ym + 0.3 * math.sin(a), 0.05), (c + 0.68 * math.cos(a), ym + 0.68 * math.sin(a), 0.05),
                  0.035, 'zlato', seg=3)
        G.rod((c, y0 + 6.7, 0.05), (c, ym - 0.3, 0.05), 0.06, 'zlato', seg=4)


def build(G, ctx):
    with G.at(Frame.axis(*AX)):
        # ------------------------------------------------------------------ loď a presbytář (jeden obrys z RÚIAN)
        G.part('lod')
        for a, b in K.faces(BODY):
            L = K.seg_len(a, b)
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            with G.wall(a, b, 0.0):
                if abs(mid[0] - NU0) < 0.05:                 # západní průčelí
                    K.wall_wins(G, L, 0.0, EAVE, [], M)
                    if G.lod == 0:
                        kit.pilasters(G, [0.4, L - 0.4], G0 + 0.4, EAVE - 0.5, w=0.8, d=0.2, m=MT)
                        kit.wall_box(G, -0.1, L + 0.1, EAVE - 0.55, EAVE, 0.0, 0.42, MT)
                    facade_gable(G, L)
                    continue
                wins = []
                along_u = abs(a[1] - b[1]) < 0.05 and L > 3
                if along_u:
                    for key, us in WIN_S.items():
                        if abs(mid[1] - key) < 0.05:
                            wins = [sw(face_s(a, b, u), G0 + 3.0, 1.45, 3.0) for u in us
                                    if min(a[0], b[0]) + 1.2 < u < max(a[0], b[0]) - 1.2]
                K.wall_wins(G, L, 0.0, EAVE, wins, M)
                if G.lod == 0 and L > 0.5:
                    kit.wall_box(G, -0.05, L + 0.05, 0.0, G0 + 0.4, 0.0, 0.08, MT)          # sokl
                    kit.wall_box(G, -0.1, L + 0.1, EAVE - 0.5, EAVE, 0.0, 0.4, MT)           # korunní římsa
                    if L > 3:
                        kit.pilasters(G, [0.35, L - 0.35], G0 + 0.4, EAVE - 0.5, w=0.7, d=0.16, m=MT, cap=False)
                    for w in wins:                                                          # šambrány
                        s = w['s']
                        kit._band(G, kit.rect(s - 0.95, w['y0'] - 0.2, s + 0.95, w['y0'] + 3.25),
                                  kit.rect(s - 0.74, w['y0'], s + 0.74, w['y0'] + 3.05), 0.08, MT)
                        kit.wall_box(G, s - 1.0, s + 1.0, w['y0'] - 0.4, w['y0'] - 0.18, 0.0, 0.2, MT)
        # střecha: sedlová, na východě valba nad zkoseným závěrem presbytáře
        kit.roof_gable(G, NU0 + 0.5, 14.7, NV0, NV1, EAVE, RIDGE, m=MR, overhang=0.45, courses=16, step=0.05, sub=3.0,
                       hip1=7.4, m_ridge='tasky_tmave')    # dlouhá valba nad presbytářem (fotka z jihu)

        # ------------------------------------------------------------------ západní polygonální předsíň s portálem
        G.part('predsin_zapad')
        for a, b in K.faces(PORCH):
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if abs(mid[0] - NU0) < 0.05:
                continue
            L = K.seg_len(a, b)
            front = abs(mid[0] + 17.35) < 0.05
            with G.wall(a, b, 0.0):
                wins = [] if front else [dict(s=L / 2, y0=G0 + 0.4, w=0.75, h=2.6, kind='segment', k=0.15, tracery=False,
                                               m_frame=MT, m_glass='cerna', depth=0.25)]
                K.wall_wins(G, L, 0.0, 4.8, wins, M)
                if G.lod == 0:
                    kit.pilasters(G, [0.3, L - 0.3], G0 + 0.3, 4.4, w=0.55, d=0.14, m=MT, cap=False)
                    kit.wall_box(G, -0.1, L + 0.1, 4.4, 4.8, 0.0, 0.4, MT)
                if front:            # portál: segmentový záklenek v kamenném (červeném) ostění, okrová dvoukřídlá vrata
                    s0 = L / 2
                    o = kit.arch_pts(2.6, G0 + 2.7, 'segment', 0.3, n=5, y0=G0, s0=s0)
                    G.poly([(p[0], p[1], 0.06) for p in o], 'piskovec_cerveny')
                    o2 = kit.arch_pts(2.0, G0 + 2.55, 'segment', 0.3, n=5, y0=G0, s0=s0)
                    G.poly([(p[0], p[1], 0.09) for p in o2], 'drevo_okr')
                    if G.lod == 0:
                        G.box((L / 2 * 0 + s0, G0 - 0.3, 0.9), (3.4, 0.3, 1.6), 'zula')
                    # štítek předsíně s křížem
                    G.poly([(-0.25, 4.8, 0.3), (L + 0.25, 4.8, 0.3), (L / 2, 5.9, 0.3)], M)
                    if G.lod == 0:
                        kit.wall_box(G, -0.25, L + 0.25, 4.75, 4.95, 0.0, 0.5, MT)
        kit.roof_ring(G, PORCH, 4.8, 1.7, MR, inset=1.7, overhang=0.35)
        K.cross_top(G, (-17.0, VC), 5.8, 0.8, 'zlato')

        # ------------------------------------------------------------------ sanktusník nad presbytářem
        if TURRET:
            G.part('sanktusnik')
            tc = (TU, VC)
            sq = lambda r: rect(tc[0] - r, tc[1] - r, tc[0] + r, tc[1] + r)
            G.prism(sq(0.95), RIDGE - 1.4, 15.2, 'plech_tmavy', top=False)
            G.prism(sq(1.08), 15.2, 15.4, 'med', top=False)
            n8 = 8 if G.lod == 0 else 4
            for k in range(n8):           # otevřená lucerna se sloupky
                a = math.radians(45 + 360 * k / n8)
                G.rod((tc[0] + 0.85 * math.cos(a), 15.4, tc[1] + 0.85 * math.sin(a)),
                      (tc[0] + 0.85 * math.cos(a), 16.75, tc[1] + 0.85 * math.sin(a)), 0.09, 'plech_tmavy', seg=4)
            G.prism(ngon(tc, 0.4, 8, 22.5), 15.4, 16.75, 'cerna', top=False)
            G.prism(sq(1.08), 16.75, 16.95, 'med', top=False)
            # zvonovitá (prohnutá) helmice
            G.frustum(sq(1.12), 16.95, sq(0.75), 17.55, 'med', top=False)
            G.frustum(sq(0.75), 17.55, sq(0.3), 18.45, 'med', top=False)
            G.pyramid(sq(0.3), 18.45, (tc[0], 19.55, tc[1]), 'med')
            G.sphere((tc[0], 19.7, tc[1]), 0.22, 'zlato', seg=8 if G.lod == 0 else 5, rings=4 if G.lod == 0 else 3)
            # patriarší (dvouramenný) kříž
            G.box((tc[0], 19.75, tc[1]), (0.1, 1.55, 0.1), 'zlato')
            G.box((tc[0], 20.85, tc[1]), (0.1, 0.09, 0.5), 'zlato')
            G.box((tc[0], 20.45, tc[1]), (0.1, 0.09, 0.8), 'zlato')

        # ------------------------------------------------------------------ sakristie na severu presbytáře
        G.part('sakristie')
        sac = rect(7.4, -7.6, 13.0, NV0)
        for a, b in K.faces(sac):
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if abs(mid[1] - NV0) < 0.1:
                continue
            L = K.seg_len(a, b)
            with G.wall(a, b, 0.0):
                K.wall_wins(G, L, 0.0, 5.6, [dict(s=L / 2, y0=G0 + 1.6, w=0.9, h=1.6, kind='segment', k=0.1, tracery=False,
                                                  m_frame=MT, m_glass='cerna')], M)
                kit.wall_box(G, -0.05, L + 0.05, 5.2, 5.6, 0.0, 0.35, MT)
        with G.at(Frame.make((0, 0, 0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))):        # hřeben napříč (podél v)
            kit.roof_gable(G, -7.6, NV0 + 0.3, -13.0, -7.4, 5.6, 8.8, m=MR, overhang=0.35, courses=0, hip0=1.6)

        # ------------------------------------------------------------------ boční předsíňka na severu lodi
        G.part('predsin_sever')
        por = rect(-11.4, -4.9, -6.7, NV0)
        for a, b in K.faces(por):
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if abs(mid[1] - NV0) < 0.1:
                continue
            L = K.seg_len(a, b)
            with G.wall(a, b, 0.0):
                if L > 4:
                    G.poly([(L / 2 - 0.8, G0, 0.05), (L / 2 + 0.8, G0, 0.05), (L / 2 + 0.8, G0 + 2.8, 0.05), (L / 2 - 0.8, G0 + 2.8, 0.05)],
                           'drevo')
                K.wall_wins(G, L, 0.0, 6.0, [], M)
                kit.wall_box(G, -0.05, L + 0.05, 5.6, 6.0, 0.0, 0.3, MT)
        kit.roof_shed(G, -11.4, -6.7, -4.9, NV0, 6.0, 7.6, m=MR, overhang=0.3, courses=0)
        for u in (-11.4, -6.7):
            K.poly_out(G, [(u, 6.0, -4.9), (u, 7.6, NV0), (u, 6.0, NV0)], (1 if u > -9 else -1, 0, 0), M)

        # ------------------------------------------------------------------ nízká stavba opodál (RÚIAN)
        G.part('pristavek')
        ring = [(-7.5, 20.5), (-8.4, 27.4), (-13.4, 26.8), (-12.5, 19.8)]
        K.ring_walls(G, ring, -0.5, 3.0, M, lambda i, L, G: [dict(s=L / 2, y0=0.9, w=0.9, h=1.1, kind='flat', tracery=False,
                                                                   m_frame=MT)] if L > 6 else [])
        kit.roof_ring(G, ring, 3.0, 1.4, MR, inset=2.0)
