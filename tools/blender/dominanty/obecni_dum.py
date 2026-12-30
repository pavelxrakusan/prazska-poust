"""Obecní dům a Prašná brána (vlastní model, G2).

Obecní dům (Balšánek a Polívka, 1912, secese): nároží k náměstí Republiky s hlavním vstupem (markýza, balkon),
velkou lunetou s mozaikou Holdu Praze, sousošími po stranách a žebrovanou kopulí s lucernou za ním.
Křídla s okrovou fasádou, výlohy v přízemí, pilastry, římsy, mansardová střecha s vikýři, prosklené střechy sálů.
Prašná brána (Matěj Rejsek, 1475; Mocker 1886): tmavá gotická věž s průjezdem, kružbami a sochami, ochozem,
nárožními věžičkami a strmou valbou; spojovací most do Obecního domu. Půdorys a výšky podle OSM a modelu IPR.
"""
import math

import numpy as np

import kit
import kit_g2 as K
from kit import Frame, ngon, rect, wall_box

SOURCE = 'vlastní model (tools/blender/dominanty/obecni_dum.py); půdorys a výšky podle IPR Praha a OpenStreetMap'
ATTRIBUTION = 'data base © IPR Praha; © přispěvatelé OpenStreetMap'
BUDGET = 60000

WALL = 'g2_secese_omitka'
TRIM = 'piskovec'
EAVE = 23.0
OUTLINE = [(-35.9, -50.2), (-31.1, -49.6), (-30.5, -50.9), (-12.0, -53.1), (38.7, -57.5), (46.7, -55.0), (39.4, -15.6),
           (41.5, -12.8), (35.0, -1.1), (31.4, -1.4), (10.0, 18.4), (-7.0, 11.4), (-11.8, 6.3), (-35.6, -41.6),
           (-34.8, -43.2), (-38.0, -47.1)]
MAIN_EDGE = ((41.5, -12.8), (35.0, -1.1))     # nárožní hlavní průčelí
DOME_C = (30.3, -11.4)
GLASS1 = [(7.0, 7.7), (10.9, 16.4), (30.1, -1.2), (23.8, -8.5)]
GLASS2 = [(29.3, -19.2), (39.4, -17.4), (44.7, -48.3), (35.2, -50.1)]
# Prašná brána
PB_C = (-3.3, 28.2)
PB_DEG = 25.0
PB_H = 6.4
PB_TOP = 43.5
# Skutečná výška Prašné brány 65 m (Prague City Tourism / Muzeum hl. m. Prahy); starý model IPR končil na 56,6 m
# (bez vysoké střechy), proto limit ±5 % zde neplatí: střecha do 63,4 m, hroty do 65 m.

VIEWS = {
    'namesti': dict(target=(30, 20, -8), az=120, el=8, dist=95, lens=40),
    'prasna_brana': dict(target=(-3, 30, 28), az=150, el=10, dist=85, lens=45),
    'shora': dict(target=(5, 15, -20), az=160, el=40, dist=190, lens=40),
    'sz': dict(target=(5, 20, -20), az=300, el=16, dist=170, lens=40),
    'jv_400': dict(target=(10, 25, -5), az=135, el=12, dist=400, lens=85),
}
REFS = {
    # kamery podle fotek: stanoviště ~1,7 m nad zemí (u leteckých výška letadla), směr a ohnisko odhadnuté z perspektivy
    '00_front': dict(target=(30, 14, 0), az=143.6, el=-17, dist=41.9, lens=22),
    '01_front': dict(target=(28, 14, 2), az=140, el=-19, dist=38, lens=24),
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


# ------------------------------------------------------------------------------------------------ Obecní dům
def wing(G, L):
    """Secesní fasáda křídla (podle fotek): velké výlohy kaváren v přízemí, v 1. patře vysoká oblouková okna
    se souvislým zeleným (měděným) balkonem, nad nimi nízké 2. patro s medailony, vlys, korunní římsa a atika."""
    G.quad((0, -0.5, 0), (L, -0.5, 0), (L, 0.8, 0), (0, 0.8, 0), 'zula', 6.0)
    G.quad((0, 0.8, 0), (L, 0.8, 0), (L, 6.4, 0), (0, 6.4, 0), TRIM, 6.0)
    G.quad((0, 6.4, 0), (L, 6.4, 0), (L, EAVE, 0), (0, EAVE, 0), WALL, 5.0)
    if L < 3.0:
        return
    n = max(1, int(round(L / 4.9)))      # podle fotky 00_front: 6 oken v křídle do nám. Republiky (29 m)
    S = K.bays(L, n, 0.5)
    for i, s in enumerate(S):
        K.win(G, s, 1.0, 3.2, 4.6, 'flat', m_glass='sklo', m_trim='ram', frame=0.12, sill=False)
        K.win(G, s, 7.4, 2.7, 6.8, 'round', m_glass='sklo', m_trim='stuk', frame=0.3, head=None, sill=False)
        K.win(G, s, 16.2, 1.7, 2.4, 'flat', m_trim='stuk', frame=0.2, head='cornice')
    if G.lod == 0:
        K.band(G, L, 6.4, 0.5, 0.35, TRIM)
        K.pilaster_row(G, [(S[i] + S[i + 1]) / 2 for i in range(len(S) - 1)], 6.6, 20.0, w=0.6, d=0.2, m='stuk', base=False)
        for s in S:          # štukové kartuše a festony nad okny (reliéf v barvě pískovce)
            wall_box(G, s - 0.55, s + 0.55, 14.5, 15.6, 0.0, 0.28, TRIM)
            G.sphere((s, 16.0, 0.12), 0.32, TRIM, seg=6, rings=3)
            fo = [(s + 1.5 * math.cos(a), 14.6 - 0.7 * math.sin(a)) for a in np.linspace(0, math.pi, 7)]
            fi = [(s + 1.2 * math.cos(a), 14.6 - 0.45 * math.sin(a)) for a in np.linspace(0, math.pi, 7)]
            kit._band(G, fo, fi, 0.18, TRIM, closed=False, side=True)
            for k in (-1, 1):
                wall_box(G, s + k * 1.55 - 0.12, s + k * 1.55 + 0.12, 13.2, 14.7, 0.0, 0.18, TRIM)
        # souvislý balkon 1. patra: deska a zelené zábradlí (měď/litina)
        wall_box(G, 0.0, L, 6.6, 7.0, 0.0, 1.15, 'stuk')
        # prolamované kované zábradlí po celé délce (zelené): madlo, spodní pás a sloupky
        wall_box(G, 0.0, L, 8.0, 8.12, 0.98, 1.18, ('med', 0.7))
        wall_box(G, 0.0, L, 7.0, 7.12, 1.02, 1.14, ('med', 0.7))
        for s in np.arange(0.25, L, 0.55):
            wall_box(G, s - 0.035, s + 0.035, 7.12, 8.0, 1.05, 1.11, ('med', 0.7), top=False, bottom=False)
        for s in np.arange(1.1, L - 0.5, 2.2):          # ozdobné kruhy v zábradlí
            kit._band(G, ngon((s, 7.56), 0.36, 8), ngon((s, 7.56), 0.28, 8), 1.1, ('med', 0.7))
        for s in np.arange(0.8, L - 0.4, 2.2):
            G.poly([(s - 0.25, 6.6, 1.15), (s + 0.25, 6.6, 1.15), (s, 5.4, 0.05)], 'stuk')     # konzoly
        # secesní vlys pod římsou (zlacené ornamenty) a korunní římsa s atikou
        wall_box(G, 0.0, L, 19.6, 20.8, 0.0, 0.12, (TRIM, 0.92), ends=False)
        for s in np.arange(1.0, L - 0.6, 1.9):
            G.poly([(s - 0.3, 19.8, 0.14), (s + 0.3, 19.8, 0.14), (s, 20.65, 0.14)], (TRIM, 1.06))
        K.cornice_wall(G, L, 21.8, 1.0, 0.9, 'stuk')
        K.attic_wall(G, L, 21.8, 1.2, 'stuk')
        if L > 18:      # secesní štít v ose křídla (zaoblený, s oknem a ozdobou)
            m_ = L / 2
            pts = [(m_ + 3.2 * math.cos(t), 23.0 + 3.6 * math.sin(t)) for t in np.linspace(0, math.pi, 9)]
            G.poly([(x, y, 0.15) for x, y in pts], WALL)
            G.poly([(x, y, -0.4) for x, y in pts[::-1]], WALL)
            kit._band(G, [(m_ + 3.5 * math.cos(t), 23.0 + 3.9 * math.sin(t)) for t in np.linspace(0, math.pi, 9)], pts, 0.3, TRIM,
                    closed=False, side=True)
            K.win(G, m_, 23.4, 1.8, 2.2, 'round', m_trim=TRIM, frame=0.2, sill=False, mull=False)
            G.sphere((m_, 27.3, 0.0), 0.35, TRIM, seg=6, rings=3)


def main_corner(G, L):
    """Hlavní nárožní průčelí: vstup s markýzou, balkon, okna, luneta s mozaikou Holdu Praze, sousoší."""
    G.quad((0, -0.5, 0), (L, -0.5, 0), (L, 0.8, 0), (0, 0.8, 0), 'zula', 6.0)
    G.quad((0, 0.8, 0), (L, 0.8, 0), (L, EAVE + 2.6, 0), (0, EAVE + 2.6, 0), TRIM, 4.0)   # podle fotek: oblouk končí těsně pod kopulí
    c = L / 2
    for s in (c - 3.6, c, c + 3.6):
        K.win(G, s, 0.8, 2.6, 4.8, 'round', m_glass='sklo', m_trim='zlato', frame=0.15, sill=False, mull=False)
    if G.lod == 0:
        # markýza (sklo a kov)
        G.poly([(0.8, 5.8, 0.0), (L - 0.8, 5.8, 0.0), (L - 0.8, 6.2, 3.6), (0.8, 6.2, 3.6)][::-1], 'g2_od_kopule_sklo')
        G.poly([(0.8, 5.7, 0.0), (L - 0.8, 5.7, 0.0), (L - 0.8, 6.1, 3.6), (0.8, 6.1, 3.6)], ('med', 0.7))
        wall_box(G, 0.8, L - 0.8, 5.6, 6.4, 3.5, 3.75, ('med', 0.7))      # zdobená obruba markýzy
        # sloupy markýzy s lucernami (zelená litina)
        for s in (1.3, L - 1.3):
            G.rod((s, -0.5, 3.4), (s, 5.7, 3.4), 0.26, ('med', 0.7), seg=8)
            G.sphere((s, 6.9, 3.4), 0.42, 'g2_od_kopule_sklo', seg=8, rings=4)
            G.rod((s, 6.3, 3.4), (s, 7.6, 3.4), 0.05, ('med', 0.7), seg=4)
        # balkon 1. patra
        # vystupující arkýřový balkon nad vchodem (půlkruh, zelené prolamované zábradlí, konzoly)
        bp = [(c + 4.6 * math.cos(t), 2.4 * math.sin(t)) for t in np.linspace(0, math.pi, 11)]
        G.prism([(x, z) for x, z in bp[::-1]], 7.1, 7.6, 'stuk')
        for i_ in range(len(bp) - 1):
            p_, q_ = bp[i_], bp[i_ + 1]
            G.quad((p_[0], 8.7, p_[1]), (q_[0], 8.7, q_[1]), (q_[0], 8.85, q_[1]), (p_[0], 8.85, p_[1]), ('med', 0.7))
            G.quad((q_[0], 8.7, q_[1]), (p_[0], 8.7, p_[1]), (p_[0], 8.85, p_[1]), (q_[0], 8.85, q_[1]), ('med', 0.7))
        for x, z in bp:
            G.rod((x, 7.6, z), (x, 8.75, z), 0.05, ('med', 0.7), seg=4)
        for t in np.linspace(0.3, math.pi - 0.3, 5):
            x, z = c + 3.6 * math.cos(t), 1.9 * math.sin(t)
            G.rod((x, 7.1, z * 0.3), (x, 5.4, 0.05), 0.12, ('med', 0.7), seg=4)
    for s in (c - 3.6, c, c + 3.6):
        K.win(G, s, 7.8, 2.4, 4.8, 'flat', m_trim='stuk', frame=0.25)
    # velká luneta s mozaikou (polokruh) a vysoké okno pod ní
    R = 5.4
    yl = 18.4          # podle fotek je mozaika vysoko pod kopulí, oblouk přesahuje korunní římsu
    if G.lod == 0:
        # výrazný oblouk kolem lunety (dvojitá archivolta, vystupuje 1 m)
        kit._band(G, [(c + (R + 1.3) * math.cos(a), yl + (R + 1.3) * math.sin(a)) for a in np.linspace(0, math.pi, 18)],
                [(c + (R + 0.5) * math.cos(a), yl + (R + 0.5) * math.sin(a)) for a in np.linspace(0, math.pi, 18)], 1.0, TRIM,
                closed=False, side=True)
        kit._band(G, [(c + (R + 0.5) * math.cos(a), yl + (R + 0.5) * math.sin(a)) for a in np.linspace(0, math.pi, 18)],
                [(c + R * math.cos(a), yl + R * math.sin(a)) for a in np.linspace(0, math.pi, 18)], 0.6, ('stuk', 0.95),
                closed=False, side=True)
        for k in (-1, 1):       # pilíře oblouku
            wall_box(G, c + k * (R + 0.9) - 0.4, c + k * (R + 0.9) + 0.4, 7.6, yl, 0.0, 1.0, TRIM)
        wall_box(G, c - R - 0.6, c + R + 0.6, yl - 0.6, yl, 0.0, 0.4, 'stuk')
    pts = [(c + R, yl)] + [(c + R * math.cos(a), yl + R * math.sin(a)) for a in np.linspace(0, math.pi, 14)[1:-1]] + [(c - R, yl)]
    K.glass(G, pts, 'g2_mozaika', 0.12)
    if G.lod == 0:
        # mozaika Hold Praze (K. Špillar) jako malba z ploch: nebe, obzor s městem, uprostřed alegorie Prahy,
        # po stranách skupiny postav
        sky = [(c + R * 0.97 * math.cos(a), yl + R * 0.97 * math.sin(a)) for a in np.linspace(0.38, math.pi - 0.38, 12)]
        K.glass(G, [(c + R * 0.97 * math.cos(0.38), yl + 2.2)] + sky + [(c - R * 0.97 * math.cos(0.38), yl + 2.2)],
                'g2_mozaika_modra', 0.13)
        K.glass(G, [(c - R * 0.95, yl + 1.7), (c + R * 0.95, yl + 1.7), (c + R * 0.9, yl + 2.3), (c - R * 0.9, yl + 2.3)],
                ('zelen', 0.8), 0.135)
        for k in range(-4, 5):            # siluety domů a věží na obzoru
            hh = 0.5 + 0.35 * ((k * 7) % 3)
            K.glass(G, rect(c + k * 0.6 - 0.22, yl + 2.25, c + k * 0.6 + 0.22, yl + 2.25 + hh), ('omitka_okr', 0.8), 0.14)
        K.glass(G, ngon((c, yl + 3.1), 0.55, 8), ('omitka_bila', 1.0), 0.145)            # hlava a roucho Prahy
        K.glass(G, [(c - 0.7, yl), (c + 0.7, yl), (c + 0.45, yl + 2.7), (c - 0.45, yl + 2.7)], ('omitka_bila', 0.95), 0.145)
        cols = ['g2_cervena', ('omitka_bila', 0.9), 'g2_mozaika_modra', ('zelen', 0.9), ('omitka_okr', 0.9), 'g2_cervena']
        for k in (-1, 1):
            for j in range(5):
                x = c + k * (1.6 + j * 0.85)
                hh = 2.4 - 0.25 * j
                K.glass(G, [(x - 0.3, yl + 0.05), (x + 0.3, yl + 0.05), (x + 0.2, yl + hh), (x - 0.2, yl + hh)], cols[(j + (k > 0)) % 6], 0.145)
                K.glass(G, ngon((x, yl + hh + 0.22), 0.22, 6), ('omitka_ruzova', 1.0), 0.145)
        for s in (c - 2.6, c, c + 2.6):
            K.win(G, s, 14.2, 1.8, 3.2, 'round', m_trim='stuk', frame=0.2, sill=False, mull=False)
        # sousoší po stranách lunety (Ponížení a Vzkříšení národa)
        # velká sousoší po stranách oblouku pod kopulí (Ponížení a Vzkříšení národa, L. Šaloun)
        for s in (0.9, L - 0.9):
            k = 1 if s < L / 2 else -1
            wall_box(G, s - 1.4, s + 1.4, EAVE + 1.0, EAVE + 1.6, 0.0, 2.0, TRIM)
            K.figure(G, (s, 1.0), EAVE + 1.6, 4.2, 'socha_tmava', facing=(0, 1), arms_up=s > L / 2)
            K.figure(G, (s + k * 1.0, 0.7), EAVE + 1.6, 3.2, 'socha_tmava', facing=(0, 1))
            K.figure(G, (s - k * 0.4, 1.5), EAVE + 1.6, 2.6, 'socha_tmava', facing=(0, 1), arms_up=s < L / 2)
        K.cornice_wall(G, L, EAVE + 2.6, 0.8, 0.7, 'stuk')
        # nástavec s oknem a ozdobou nad lunetou
        wall_box(G, c - 2.5, c + 2.5, EAVE + 2.6, EAVE + 3.6, -0.5, 0.2, TRIM)
        G.poly([(c - 1.4, EAVE + 3.6, 0.2), (c + 1.4, EAVE + 3.6, 0.2), (c, EAVE + 5.0, 0.2)], TRIM)


def obecni_dum(G):
    G.part('fasady')
    for a, b, L, ins in walk(OUTLINE):
        main = (abs(a[0] - MAIN_EDGE[0][0]) < 0.2 and abs(b[0] - MAIN_EDGE[1][0]) < 0.2) or \
            (abs(b[0] - MAIN_EDGE[0][0]) < 0.2 and abs(a[0] - MAIN_EDGE[1][0]) < 0.2)
        with G.wall(a, b, 0.0, inside=ins):
            if main:
                G.part('hlavni_pruceli')
                main_corner(G, L)
                G.part('fasady')
            else:
                wing(G, L)
    G.part('strechy')
    r = kit.ring_pos(OUTLINE)
    G.poly([(p[0], EAVE - 0.3, p[1]) for p in r[::-1]], 'plech_tmavy')
    K.ridge_roof(G, r, EAVE + 0.2, EAVE + 3.4, EAVE + 4.6, EAVE + 2.6, t1=2.0, t2=5.0, t3=10.0, m='med')   # podle fotek nízká mansarda
    # vikýře v mansardě
    if G.lod == 0:
        for a, b, L, ins in walk(OUTLINE):
            if L < 8:
                continue
            d = np.array([b[0] - a[0], b[1] - a[1]]) / L
            nrm = np.array([d[1], -d[0]])          # ven (vnitřek je vlevo)
            off = 1.1
            a2 = np.asarray(a) - nrm * off
            b2 = np.asarray(b) - nrm * off
            with G.wall(tuple(a2), tuple(b2), 0.0, inside=tuple(np.asarray(ins) - nrm * off)):
                for s in np.arange(2.9, L - 2.4, 4.9):        # řada vikýřů v osách oken
                    kit.lucarne(G, s, EAVE + 0.8, 1.6, 2.0, 0.9, 1.8, m_roof='med', m_front='stuk', m_win='sklo')
    # prosklené střechy sálů (Smetanova síň a další), na plochém vrcholu mansardy
    for gr in (GLASS1, GLASS2):
        g = kit.ring_pos(gr)
        y = EAVE + 3.0
        G.prism(g, y - 0.2, y + 1.2, 'plech_tmavy', top=False)
        y += 0.8
        kit.roof_ring(G, g, y + 0.4, 2.0, 'g2_sklo_hala', inset=3.2, mtop='g2_sklo_hala', overhang=0.0)
    # vnitřní příčné křídlo (sály) od kopule k západu
    with G.at(Frame.dir_axis(DOME_C, (-35.0 - DOME_C[0], -46.0 - DOME_C[1]))):
        G.prism(rect(4.0, -6.5, 58.0, 6.5), EAVE - 1.0, EAVE + 3.0, WALL, top=False)
        kit.roof_gable(G, 4.0, 58.0, -6.5, 6.5, EAVE + 3.0, EAVE + 8.0, m='bridlice', overhang=0.3, courses=4, step=0.06,
                       hip0=4.0, hip1=4.0, m_ridge='bridlice_svetla')
    G.part('kopule')
    dome(G)


def dome(G):
    c = DOME_C
    R = 6.4
    y0 = EAVE + 5.5          # kopule vystupuje nad oblouk i mansardu (fotky 00 a 01)
    seg = 24 if G.lod == 0 else 8
    G.prism(ngon(c, R + 0.3, seg), EAVE - 1.0, y0 + 3.0, TRIM, top=False)          # tambur
    if G.lod == 0:
        ring = ngon(c, R + 0.33, seg)
        for i in range(0, seg, 2):
            p, q = np.asarray(ring[i]), np.asarray(ring[(i + 1) % seg])
            with G.at(Frame.wall(tuple(p), tuple(q), 0.0, out=c)):
                L = float(np.hypot(*(q - p)))
                K.glass(G, ngon((L / 2, y0 + 1.2), 0.55, 8), 'sklo', 0.02)                  # oválná okna
                G.poly([(L / 2 - 0.15, y0 - 1.6, 0.04), (L / 2 + 0.15, y0 - 1.6, 0.04), (L / 2 + 0.15, y0 + 2.6, 0.04),
                        (L / 2 - 0.15, y0 - 1.6 + 4.2, 0.04)], 'zlato')
        kit.cornice(G, ngon(c, R + 0.3, seg), y0 + 3.3, 0.5, 0.45, 'stuk', steps=2)
    # prosklená kopule na zeleném měděném žebroví (podle fotek: světlá skleněná pole mezi zelenými žebry)
    # vysoká strmá baňatá kopule: tmavá prosklená pole mezi zelenými měděnými žebry, vysoká lucerna (fotky 00, 01)
    top = K.ribbed_dome(G, c, R, y0 + 3.3, 10.5, nrib=16, m='g2_od_kopule_tmave', m_rib='med', seg=32, rings=9,
                        rib_w=0.85, rib_d=0.35, lantern=(1.6, 4.6), m_lantern='med', m_lantern_roof='med',
                        profile='bell')
    G.sphere((c[0], top + 0.25, c[1]), 0.3, 'zlato', seg=6, rings=3)


# ------------------------------------------------------------------------------------------------ Prašná brána
def prasna_brana(G):
    h = PB_H
    m = 'socha_tmava'              # zčernalý pískovec
    mt = 'kamen_tmavy'
    with G.at(Frame.axis(PB_C, PB_DEG)):
        G.part('prasna_brana')
        faces = K.faces_of_rect(-h, -h, h, h)
        for a, b, ins, nm in faces:
            L = 2 * h
            with G.wall(a, b, 0.0, inside=ins):
                gate = nm in ('vychod', 'zapad')       # průjezd ve směru osy u (Celetná – náměstí Republiky)
                if gate:
                    o = kit.window_outline(L / 2, -0.5, 5.6, 9.0, 'pointed', 0.8)
                    G.wall_with_openings(L, -0.5, 10.5, [o], m, 3.0) if G.lod == 0 else \
                        G.quad((0, -0.5, 0), (L, -0.5, 0), (L, 10.5, 0), (0, 10.5, 0), m, 3.0)
                    if G.lod == 0:
                        G.reveal(o, 0.0, -0.4, mt)
                    else:
                        K.glass(G, o, 'cerna', 0.05)
                    G.quad((0, 10.5, 0), (L, 10.5, 0), (L, PB_TOP, 0), (0, PB_TOP, 0), m, 4.0)
                else:
                    G.quad((0, -0.5, 0), (L, -0.5, 0), (L, PB_TOP, 0), (0, PB_TOP, 0), m, 4.0)
                if G.lod >= 1:
                    for y in (14.0, 24.0, 33.0):
                        K.glass(G, kit.window_outline(L / 2, y, 2.4, 5.5, 'pointed', 0.85), 'cerna', 0.06)
                    continue
                # gotické členění: římsy, okna s kružbou, slepé kružby, sochy v baldachýnech, fiály
                for yb in (10.8, 20.6, 30.0, 39.0):
                    wall_box(G, 0.0, L, yb - 0.35, yb, 0.0, 0.3, mt, ends=False)
                for y, hh in ((13.0, 6.2), (22.5, 6.0), (31.5, 6.0)):
                    K.glass(G, kit.window_outline(L / 2, y, 2.6, hh, 'pointed', 0.85), 'cerna', 0.04)
                    wall_box(G, L / 2 - 0.08, L / 2 + 0.08, y, y + hh - 1.3, 0.0, 0.12, mt, bottom=False)
                    kit._band(G, ngon((L / 2, y + hh - 0.9), 0.55, 8, 90), ngon((L / 2, y + hh - 0.9), 0.38, 8, 90), 0.1, mt)
                    kit._band(G, kit.window_outline(L / 2, y - 0.3, 3.4, hh + 0.8, 'pointed', 0.85)[1:] +
                            kit.window_outline(L / 2, y - 0.3, 3.4, hh + 0.8, 'pointed', 0.85)[:1],
                            kit.window_outline(L / 2, y, 2.6, hh, 'pointed', 0.85)[1:] +
                            kit.window_outline(L / 2, y, 2.6, hh, 'pointed', 0.85)[:1], 0.1, mt, closed=False)
                    for s in (2.0, L - 2.0):
                        K.glass(G, kit.window_outline(s, y + 0.6, 1.0, hh - 1.2, 'pointed', 0.9), mt, 0.05)
                for s in (3.2, L - 3.2):         # sochy v baldachýnech po stranách průjezdu
                    K.figure(G, (s, 0.45), 11.2, 2.2, m, facing=(0, 1))
                    G.pyramid(ngon((s, 0.45), 0.55, 4, 45), 13.5, (s, 15.4, 0.45), mt)
                for s in (0.35, L - 0.35):        # nárožní fiály po patrech
                    for yb in (10.8, 20.6, 30.0):
                        kit.pinnacle(G, (s, 0.25), 0.28, yb, 2.6, mt)
                # slepá kružba pod ochozem (řada lomených oblouků)
                for s in np.arange(0.9, L - 0.5, 0.95):
                    K.glass(G, kit.arch_pts(0.6, 41.3, 'pointed', 0.8, n=2, y0=39.6, s0=s), 'cerna', 0.03)
        # průjezd (klenutý tunel mezi branami)
        if G.lod == 0:
            for sv in (-1, 1):
                a_, b_ = (h, sv * 2.8), (-h, sv * 2.8)
                if sv > 0:
                    a_, b_ = b_, a_
                with G.wall(a_, b_, -0.5, inside=(0.0, sv * 4.0)):
                    G.quad((0, 0, 0), (2 * h, 0, 0), (2 * h, 6.4, 0), (0, 6.4, 0), mt)
            G.poly([(-h, 8.0, -2.8), (h, 8.0, -2.8), (h, 8.0, 2.8), (-h, 8.0, 2.8)], mt)
            for sv in (-1, 1):
                G.poly([(-h, 5.9, sv * 2.8), (h, 5.9, sv * 2.8), (h, 8.0, sv * 1.2), (-h, 8.0, sv * 1.2)][::(1 if sv > 0 else -1)], mt)
        # ochoz na krakorcích s kružbovým zábradlím
        G.part('prasna_brana_ochoz')
        hg = h + 0.75
        ring = rect(-h, -h, h, h)
        outer = rect(-hg, -hg, hg, hg)
        G.frustum(ring, PB_TOP - 1.2, outer, PB_TOP, mt, top=False)
        G.prism(outer, PB_TOP, PB_TOP + 1.3, mt, top=G.lod >= 1, bottom=False)
        if G.lod == 0:
            inner = rect(-hg + 0.3, -hg + 0.3, hg - 0.3, hg - 0.3)
            r_in = kit.ring_pos(inner)
            for i in range(4):
                p, q = r_in[i], r_in[(i + 1) % 4]
                G.quad((p[0], PB_TOP + 0.2, p[1]), (q[0], PB_TOP + 0.2, q[1]), (q[0], PB_TOP + 1.3, q[1]), (p[0], PB_TOP + 1.3, p[1]), mt)
            ro = kit.ring_pos(outer)
            for i in range(4):
                a_, b_ = ro[i], ro[(i + 1) % 4]
                c_, d_ = r_in[(i + 1) % 4], r_in[i]
                G.poly([(a_[0], PB_TOP + 1.3, a_[1]), (d_[0], PB_TOP + 1.3, d_[1]), (c_[0], PB_TOP + 1.3, c_[1]), (b_[0], PB_TOP + 1.3, b_[1])], mt)
            for a, b, ins, nm in K.faces_of_rect(-hg, -hg, hg, hg):
                with G.wall(a, b, PB_TOP, inside=ins):
                    for s in np.arange(1.6, 2 * hg - 1.2, 0.8):
                        K.glass(G, kit.arch_pts(0.45, 0.95, 'pointed', 0.8, n=2, y0=0.35, s0=s), 'cerna', 0.02)
        # zeď pod střechou a nárožní věžičky
        G.part('prasna_brana_strecha')
        G.prism(rect(-h + 0.2, -h + 0.2, h - 0.2, h - 0.2), PB_TOP, PB_TOP + 2.2, m, top=False)
        for cu, cv in ((-hg + 0.2, -hg + 0.2), (hg - 0.2, -hg + 0.2), (hg - 0.2, hg - 0.2), (-hg + 0.2, hg - 0.2)):
            kit.turret(G, (cu, cv), 0.95, PB_TOP - 0.5, PB_TOP + 3.6, PB_TOP + 12.5, seg=8, m=mt, m_roof='bridlice',
                       windows=2, corbel=1.6, ball=0.18, spike=0.5)
        kit.roof_gable(G, -h + 0.3, h - 0.3, -h + 0.3, h - 0.3, PB_TOP + 2.2, 63.4, m='bridlice', overhang=0.2, courses=6,
                       step=0.06, hip0=5.0, hip1=5.0, m_ridge='bridlice_svetla')
        if G.lod == 0:
            for sgn in (-1, 1):     # vikýřky (věžní okénka) na plochách střechy
                with G.wall((-0.9, sgn * 3.0), (0.9, sgn * 3.0), PB_TOP + 4.0, inside=(0.0, 0.0)):
                    kit.lucarne(G, 0.9, 0.0, 0.9, 1.3, 0.6, 1.4)
            for k in (-1, 1):
                kit.spire(G, (k * 0.7, 0.0), 0.12, 63.1, 65.0, m='bridlice_svetla', seg=4, ball=0.15, m_ball='zlato')
        # schodišťová věžička na severním nároží
        G.part('prasna_brana_vezicka')
    K.stair_turret(G, (-3.7, 19.85), 1.35, 0.0, 15.0, 17.8, m=m, m_roof='bridlice', seg=8, slits=3)
    # spojovací most do Obecního domu (průchod v patře)
    G.part('spojovaci_most')
    br = [(-1.5, 21.7), (4.6, 24.5), (7.3, 17.8), (1.4, 15.3)]
    rb = kit.ring_pos(br)
    G.prism(rb, 6.0, 15.0, TRIM, top=True, bottom=True)
    if G.lod == 0:
        for a, b, L, ins in walk(br):
            if L < 5:
                continue
            with G.wall(a, b, 6.0, inside=ins):
                for s in K.bays(L, 3, 0.6):
                    K.win(G, s, 2.2, 1.2, 3.0, 'round', m_trim='stuk', frame=0.15, sill=False)


def build(G, ctx):
    obecni_dum(G)
    prasna_brana(G)
