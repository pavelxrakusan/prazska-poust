"""Národní památník na Vítkově (J. Zázvorka, 1929–1938; jezdecká socha Jana Žižky B. Kafky, 1950).

Funkcionalistická stavba obložená světlou žulou: západní průčelí s bronzovými dveřmi a reliéfy, vysoká Ústřední síň,
boční křídla s lizénovým rytmem a úzkými okny, nižší východní část; před průčelím dlážděná terasa a na ní jezdecká
socha Jana Žižky (9 m) na dvoustupňovém podstavci nad půlkruhovou baštou se státním znakem, po stranách schodiště
z náměstí (podle fotek z Wikimedia Commons, socha je v ose průčelí).

Půdorys a výšky: dnešní model IPR (Budovy 3D), obrys OSM (památník, socha) a RÚIAN (terasa), DMR 5G (terén na
terase ~6 m nad počátkem). Osy stavby: u podél dlouhé osy (−6° od +x), v napříč (k jihu).
Zdroj výšek: Ústřední síň 32,7 m podle IPR Budovy 3D, terasa podle DMR 5G, socha 9 m (údaj památníku, VHU),
podstavec ~7 m (spodní kvádr 4,9 m, horní 1,4 m, bronzová deska) odhadnutý z fotek 03, 04 a Commons 2024
(„Jan Žižka statue by Bohumil Kafka at Vítkov Hill“). Socha z kit_kun.py (hladký kůň a jezdec).
"""
import math

import kit
import kit_g3 as K
import kit_kun as KK
from kit import Frame, ngon, rect

SOURCE = 'vlastní model (tools/blender/dominanty/vitkov.py); půdorys a výšky z IPR Praha, OpenStreetMap a RÚIAN'
ATTRIBUTION = 'data base © IPR Praha (CC BY 4.0), © přispěvatelé OpenStreetMap (ODbL 1.0); model Pražská poušť'
BUDGET = 25000
SMOOTH = {'socha_zizka': 70.0}     # hladké normály sochy (úhel zlomu 70° místo 35°, GLB i .blend)

# Jezdecká socha Jana Žižky (B. Kafka, odlita 1950): mohutný chladnokrevník stojí na všech čtyřech (pravá přední
# mírně vpředu), krk silně klenutý a hlava sklopená k hrudi, hustá hříva a dlouhý ocas, chlupaté spěnky; Žižka
# vzpřímeně, páska přes oko, knír, kroužková kapuce, levou rukou drží otěže, pravou zdvihá palcát nad hlavu (fotky
# Commons 2024: „Jan Žižka statue by Bohumil Kafka at Vítkov Hill“ 01–11, „Praha-Vitkov-…-Horse-19“).
# Výška sochy 9 m (s palcátem), délka ~9,6 m -> kohoutek ~5,2 m.
HW = 5.2
HEAVY = 1.18
PED0, PED1 = 5.4, 6.8     # horní plocha spodního a horního kvádru nad terasou
# Obrys trupu, krku, hlavy a ocasu je obkreslený z fotky 03_detail (kit_kun.PROFILES['kafka']); nohy podle téže
# fotky: jedna přední svisle pod hrudí, druhá šikmo vzad, zadní obě zanožené (chladnokrevník „rozkročený“).
POSE = dict(profile='kafka', leg=1.4, neck=1.0, head_scale=1.25, mane=1.5, mane_long=1.0, muscle=1.0, feather=0.3,
            du=dict(rf=0.0, lf=-0.24, lh=-0.41, rh=-0.2))
# Žižka sedí vzpřímeně hned za kohoutkem, noha visí podél boku do třmenu, kroužková kapuce s nánosníkem, plášť přes
# záď, palcát v pravé ruce s loktem ohnutým, zvednutý za hlavu (fotky 03, 05).
RIDER = dict(s=1.0, u0=0.05, seat=0.95, head='kapuce', beard=True, cloak=1.0, cloak_w=0.75, cloak_drop=(-0.035, -0.03), lean=0.0,
             leg=(0.06, 0.83, 0.01, 0.66, 0.30),
             arm_l=((0.08, 0.2, -0.21), (0.22, 0.2, -0.09)),
             arm_r=((-0.08, 0.34, 0.30), (-0.17, 0.52, 0.24)), shaft=0.2,
             weapon='palcat', weapon_dir=(0.2, 1.0, 0.05))

AX = ((0.0, 0.0), -6.0)
M = 'kamen_sedy'
TERR_W = 6.1          # úroveň terasy na západě (m nad počátkem, DMR)

VIEWS = {
    'zapad': dict(target=(-50, 14, 4), az=275, el=8, dist=120, lens=40),
    'jz': dict(target=(-10, 14, 2), az=225, el=18, dist=190, lens=40),
    'sever': dict(target=(0, 14, 0), az=355, el=14, dist=170, lens=40),
    'socha': dict(target=(-69.4, 16, 6.7), az=240, el=6, dist=36, lens=50),
}
REFS = {
    '04_front': dict(target=(-50, 15, 5.6), az=264, el=-7, dist=85, lens=46),   # noc, od paty schodiště
    '02_aerial': dict(target=(-30, 12, 3), az=215, el=12, dist=900, lens=200),
    # 03 socha Žižky zespodu z terasy (jižně od podstavce, hlava koně vlevo)
    '03_detail': dict(target=(-71.2, 16.9, 6.9), az=174, el=-8, dist=32, lens=85),     # čistý bok (osa koně −6°)
    # 05 Žižka zprava zespodu (hlava koně vpravo, palcát nad hlavou), 06 hlava koně a Žižka zleva, 07 zleva zepředu
    '05_side': dict(target=(-71.1, 16.5, 7.3), az=326, el=-31, dist=14, lens=24),
    '06_detail': dict(target=(-73.0, 18.5, 7.2), az=235, el=-14, dist=12, lens=50),
    '07_front': dict(target=(-69.8, 16.0, 6.7), az=243, el=-20, dist=38, lens=50),
}


def slit_wins(L, y0, h, pitch, w=0.8, margin=1.0):
    n = max(1, int((L - 2 * margin) / pitch))
    return [dict(s=margin + (L - 2 * margin) * (i + 0.5) / n, y0=y0, w=w, h=h, kind='flat', tracery=False, depth=0.35,
                 splay=0.08, m_frame=M) for i in range(n)]


def lizeny(G, L, y0, y1, pitch, w=1.0, d=0.8, margin=0.0):
    n = max(1, int(round((L - 2 * margin) / pitch)))
    for i in range(n + 1):
        s = margin + (L - 2 * margin) * i / n
        kit.wall_box(G, s - w / 2, s + w / 2, y0, y1, 0.0, d, M, bottom=False)


def joints(G, L, y0, y1, step=1.35, m='zula'):
    """Spáry žulového obkladu (vodorovné řady desek) v rámci stěny, jen lod0."""
    if G.lod >= 1:
        return
    y = y0 + step
    while y < y1 - 0.3:
        G.poly([(0.0, y - 0.05, 0.03), (L, y - 0.05, 0.03), (L, y + 0.05, 0.03), (0.0, y + 0.05, 0.03)], m)
        y += step


def build(G, ctx):
    with G.at(Frame.axis(*AX)):
        # ------------------------------------------------------------------ podnož a východní část (výška 10,5)
        G.part('podnoz')
        base = [(-44.7, -13.8), (24.8, -13.8), (24.8, -13.5), (62.6, -13.5), (62.6, 2.4), (24.8, 2.4), (24.8, 12.3),
                (-44.7, 12.3), (-44.7, 5.9), (-38.7, 5.9), (-38.7, -7.2), (-44.7, -7.2)]

        def base_face(i, L, G):
            if L < 6:
                return []
            wins = slit_wins(L, 6.8, 2.8, 3.2, w=0.7, margin=1.6)
            joints(G, L, 1.2, 10.0)
            if G.lod == 0:
                kit.wall_box(G, -0.05, L + 0.05, 10.0, 10.6, 0.0, 0.35, M)      # atika
                kit.wall_box(G, -0.05, L + 0.05, 0.0, 1.2, 0.0, 0.25, 'zula')   # sokl
            return wins
        K.ring_walls(G, base, 0.0, 10.5, M, base_face)
        G.prism(base, 10.2, 10.5, 'beton_tmavy', top=True, walls=False)

        # ------------------------------------------------------------------ křídla s lizénami (výška 21)
        G.part('kridla')
        wing = rect(-23.0, -13.9, 24.8, 12.6)
        for a, b in K.faces(wing):
            L = K.seg_len(a, b)
            with G.wall(a, b, 0.0):
                long_side = L > 30
                wins = slit_wins(L, 12.0, 7.2, 4.4, w=1.1, margin=0.0) if long_side else []
                if long_side and G.lod == 0:
                    lizeny(G, L, 10.5, 20.4, 4.4, w=1.0, d=0.8)
                K.wall_wins(G, L, 10.5, 21.0, wins, M)
                joints(G, L, 10.5, 20.4)
                if G.lod == 0:
                    kit.wall_box(G, -0.4, L + 0.4, 20.4, 21.2, 0.0, 1.0, M)       # korunní římsa
        G.prism(wing, 20.8, 21.0, 'beton_tmavy', top=True, walls=False)
        # světlík na střeše křídla
        G.box((19.8, 21.0, -0.6), (10.0, 0.9, 8.6), 'sklo')

        # ------------------------------------------------------------------ Ústřední síň (výška 29–31)
        G.part('ustredni_sin')
        hall = rect(-34.7, -9.0, 10.3, 7.6)
        for a, b in K.faces(hall):
            L = K.seg_len(a, b)
            with G.wall(a, b, 0.0):
                wins = []
                if L > 30:
                    wins = slit_wins(L, 22.6, 5.0, 3.0, w=1.3, margin=1.5)
                K.wall_wins(G, L, 20.0, 29.0, wins, M)
                joints(G, L, 21.0, 28.4)
                if G.lod == 0:
                    kit.wall_box(G, -0.3, L + 0.3, 28.4, 29.2, 0.0, 0.7, M)
        kit.roof_gable(G, -34.7, 10.3, -9.0, 7.6, 29.0, 31.0, m='plech', overhang=0.3, courses=0)
        for u in (-34.7, 10.3):
            K.poly_out(G, [(u, 29.0, -9.0), (u, 29.0, 7.6), (u, 31.0, -0.7)], (1 if u > 0 else -1, 0, 0), M)

        # ------------------------------------------------------------------ západní průčelí (pylon 32,7 m)
        G.part('pruceli')
        front = rect(-38.7, -6.9, -34.7, 5.6)
        for a, b in K.faces(front):
            L = K.seg_len(a, b)
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            with G.wall(a, b, 0.0):
                K.wall_wins(G, L, 0.0, 32.6, [], M)
                joints(G, L, TERR_W + 11.6, 31.8, step=1.6)
                if abs(mid[0] + 38.7) < 0.1:           # západní líc
                    # bronzové dveře, reliéfy po stranách, nápis nad vchodem
                    s0 = L / 2
                    G.poly([(s0 - 2.2, TERR_W + 0.8, 0.12), (s0 + 2.2, TERR_W + 0.8, 0.12), (s0 + 2.2, TERR_W + 8.6, 0.12),
                            (s0 - 2.2, TERR_W + 8.6, 0.12)], 'bronz')
                    if G.lod == 0:
                        kit.wall_box(G, s0 - 2.6, s0 + 2.6, TERR_W + 0.6, TERR_W + 9.0, -0.6, 0.05, 'zula', bottom=False)
                        for k in range(1, 4):
                            G.poly([(s0 - 2.2 + 1.1 * k - 0.04, TERR_W + 0.8, 0.14), (s0 - 2.2 + 1.1 * k + 0.04, TERR_W + 0.8, 0.14),
                                    (s0 - 2.2 + 1.1 * k + 0.04, TERR_W + 8.6, 0.14), (s0 - 2.2 + 1.1 * k - 0.04, TERR_W + 8.6, 0.14)],
                                   'bronz')
                        for sr in (1.1, L - 1.1):
                            G.poly([(sr - 0.8, TERR_W + 2.0, 0.1), (sr + 0.8, TERR_W + 2.0, 0.1), (sr + 0.8, TERR_W + 7.6, 0.1),
                                    (sr - 0.8, TERR_W + 7.6, 0.1)], 'bronz')
                        # nápis (řada bronzových písmen)
                        for k in range(14):
                            s = s0 - 4.2 + k * 0.62
                            G.poly([(s, TERR_W + 10.2, 0.08), (s + 0.42, TERR_W + 10.2, 0.08), (s + 0.42, TERR_W + 10.9, 0.08),
                                    (s, TERR_W + 10.9, 0.08)], 'bronz')
                if G.lod == 0:
                    kit.wall_box(G, -0.3, L + 0.3, 31.8, 32.7, 0.0, 0.6, M)
        G.prism(front, 32.3, 32.6, 'beton_tmavy', top=True, walls=False)
        # schodiště a podesta před vchodem
        for k in range(6):
            G.box((-41.7 - k * 0.5, TERR_W - 0.8, -0.65), (6.0 + 0.0 * k, 0.8 + 0.16 * (5 - k), 12.5), 'zula')

        # ------------------------------------------------------------------ jižní schodiště / přístavek (7 m)
        G.part('pristavek')
        G.prism(rect(9.5, 12.3, 19.5, 26.5), 0.0, 7.0, M, top=True)
        if G.lod == 0:
            for k in range(8):
                G.box((14.5, 0.0, 26.5 + 0.35 * k), (8.0, 7.0 - 0.85 * (k + 1), 0.35), 'zula')

        # ------------------------------------------------------------------ terasa, bašta a socha (osa průčelí v ≈ −0,6)
        G.part('terasa')
        AXV = -0.6
        G.prism(rect(-58.0, AXV - 6.3, -38.7, AXV + 6.3), TERR_W - 1.4, TERR_W + 0.15, 'zula', top=True)
        # půlkruhová bašta se státním znakem (RÚIAN: zaoblený konec terasy), od náměstí (~1 m) do úrovně terasy
        R = 6.0
        na = 10 if G.lod == 0 else 4
        bast = [(-58.0, AXV - R), (-71.0, AXV - R)] + \
            [(-71.0 - R * math.sin(math.pi * k / na), AXV - R * math.cos(math.pi * k / na)) for k in range(1, na)] + \
            [(-71.0, AXV + R), (-58.0, AXV + R)]
        for a2, b2 in K.faces(bast):
            L = K.seg_len(a2, b2)
            with G.wall(a2, b2, 0.0):
                G.quad((0, 0.0, 0), (L, 0.0, 0), (L, TERR_W + 0.5, 0), (0, TERR_W + 0.5, 0), 'kamen_sedy')
                joints(G, L, 0.8, TERR_W, step=1.2)
        G.prism(bast, TERR_W + 0.3, TERR_W + 0.5, 'kamen_sedy', top=True, walls=False)
        with G.at(Frame.make((-77.05, 0, AXV), (0, 0, -1), (0, 1, 0), (-1, 0, 0))):     # znak na čele bašty
            G.poly([(-1.4, 1.4, 0.06), (1.4, 1.4, 0.06), (1.4, 5.0, 0.06), (-1.4, 5.0, 0.06)], 'socha')
            if G.lod == 0:
                kit.statue(G, (0.0, 0.3), 1.6, 3.2, m='socha', arms=True, facing=(0, 1))
        # schodiště po obou stranách bašty (z náměstí na terasu)
        for sgn in (-1, 1):
            v0, v1 = (AXV + R, AXV + R + 7.5) if sgn > 0 else (AXV - R - 7.5, AXV - R)
            n = 16 if G.lod == 0 else 3
            for k in range(n):
                du = 15.2 / n
                u_top = -58.0 - k * du
                G.box((u_top - du / 2, 0.0, (v0 + v1) / 2), (du, TERR_W - k * (TERR_W - 1.0) / n, v1 - v0), 'zula',
                      bottom=False)
            # zídky schodišť
            vw = v1 if sgn > 0 else v0
            G.prism(rect(-73.2, vw - 0.4 * (1 if sgn > 0 else 0), -58.0, vw + 0.4 * (0 if sgn > 0 else 1)), 0.0,
                    TERR_W + 0.9, 'kamen_sedy', top=True)
        G.part('socha_zizka')
        PU = -69.8
        # podstavec: spodní kvádr a užší horní kvádr (fotky Commons 2024: spodní ~4,9 m, horní ~1,4 m), bronzová deska
        G.prism(rect(PU - 4.6, AXV - 2.3, PU + 4.6, AXV + 2.3), TERR_W + 0.5, TERR_W + PED0, 'kamen_sedy', top=True)
        G.prism(rect(PU - 4.2, AXV - 1.9, PU + 4.2, AXV + 1.9), TERR_W + PED0, TERR_W + PED1, 'kamen_sedy', top=True)
        G.prism(rect(PU - 4.35, AXV - 2.0, PU + 4.35, AXV + 2.0), TERR_W + PED1, TERR_W + PED1 + 0.18, KK.M_DARK, top=True)
        if G.lod == 0:
            for a2, b2 in K.faces(rect(PU - 4.6, AXV - 2.3, PU + 4.6, AXV + 2.3)):
                L = K.seg_len(a2, b2)
                with G.wall(a2, b2, 0.0):
                    joints(G, L, TERR_W + 0.5, TERR_W + PED0, step=1.0)
        # kopyta od u 0,4 po −0,82 (střed −0,21): kůň posunutý dozadu, aby stál uprostřed desky
        KK.kun(G, (PU - 0.25 * HW, AXV), TERR_W + PED1 + 0.18, HW, yaw=180.0, pose=POSE, rider_cfg=RIDER, heavy=HEAVY)
