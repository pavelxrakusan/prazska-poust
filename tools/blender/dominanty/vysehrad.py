"""Bazilika sv. Petra a Pavla na Vyšehradě (novogotická přestavba J. Mockera a F. Mikše 1885–1903).

Dvě západní věže (58 m) se silnou korunní římsou, nárožními fiálami, vikýřky a prolamovanými kamennými helmicemi
(dole plné se slepou kružbou, podle fotek z Wikimedia Commons), průčelí s hlavním portálem
(mozaika v tympanonu), vysokým kružbovým oknem s mozaikovými medailony a štítem se sochami, trojlodní bazilika s opěráky, kaple na severu, polygonální presbytář
se sanktusníkem. Půdorys a výšky: OSM building:part + RÚIAN (tools/blender/dominanty/data/vysehrad.json).

Osy stavby: počátek uprostřed západního průčelí, u k východu (osa lodi, 11,5° od +x k jihu), v k jihu.
Zdroj výšek: celkem 59,5 m s křížem (OSM height = 60 m, uváděno 58 m bez kříže); dělení dřík věže 38 m a
kamenná helmice ~19 m je odhad z fotek 035 a 046 (poměr dříku a helmice), loď podle IPR Budovy 3D.
"""
import math

import kit
import kit_g3 as K
from kit import Frame, ngon, rect

SOURCE = 'vlastní model (tools/blender/dominanty/vysehrad.py); půdorys a výšky z OpenStreetMap a RÚIAN'
ATTRIBUTION = '© přispěvatelé OpenStreetMap (ODbL 1.0), RÚIAN ČÚZK (CC BY 4.0); model Pražská poušť'
BUDGET = 45000

AX = ((-26.15, -2.5), 11.52)
# rozměry (m)
EAVE_N = 19.0        # okap hlavní lodi
RIDGE_N = 27.0       # hřeben
AISLE_W = 9.6        # okap boční lodi (vnější stěna)
AISLE_T = 14.2       # horní hrana pultové střechy u lodi
SHAFT = 38.0         # hranol věže (podle fotek je helmice ~20 m, celkem s křížem ~59,5 m; OSM 60 m)
SPIRE0, SPIRE1 = 38.6, 56.9

VIEWS = {
    'zapad': dict(target=(-12, 24, -3), az=282, el=6, dist=150, lens=45),
    'jz': dict(target=(-2, 22, 0), az=228, el=14, dist=170, lens=45),
    'sv': dict(target=(-2, 20, 0), az=40, el=18, dist=170, lens=45),
    'veze': dict(target=(-24, 44, -2), az=265, el=8, dist=70, lens=60),
}
REFS = {
    # pohledy: průčelí míří na az 281,5°, jižní bok na 191,5°
    # 020 zdola od jihozápadu přes stromy (dlouhé ohnisko); kamera u země, protože srovnávací scéna nemá kopec
    '00_front': dict(target=(-13, 32, 13.2), az=235, el=-5.7, dist=300, lens=130),
    # 035 zespodu od jihozápadu (průčelí mezi věžemi, pravá jižní věž blíž)
    '01_front': dict(target=(-22.9, 31.0, -1.84), az=229, el=-17, dist=88, lens=50),   # ~85 m, u země
    # 046 průčelí zespodu, mírně zleva (od západo-severozápadu)
    '03_detail': dict(target=(-25.75, 25.3, -4.46), az=288, el=-30.5, dist=46.4, lens=40.7),   # ~40 m před průčelím
    # 006 z Rašínova nábřeží u železničního mostu (od severozápadu, ~520 m; skutečně ~35 m pod kostelem, tady
    #     kamera u země a cíl níž, aby věže seděly v záběru)
    '02_side': dict(target=(-20, -9, -4), az=335, el=1.2, dist=520, lens=34),
}


def tower(G, ring, south):
    """Západní věž: hranol s nárožními opěráky, patra s okny, zvonice, vimperky, ochoz a prolamovaná helmice."""
    u0, v0, u1, v1 = ring[0][0], ring[0][1], ring[2][0], ring[2][1]
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    outer_v = v1 if south else v0     # vnější boční stěna

    def face(i, L, G):
        # stěny: indexy z K.faces (pořadí nezávislé) – rozhodne poloha středu stěny v rámci
        wins = []
        wins += K.bay_wins(L, 1, 11.0, 1.5, 6.2, kind='pointed', k=0.9, mullions=1, depth=0.5)
        wins += K.bay_wins(L, 1, 21.0, 1.3, 5.0, kind='pointed', k=0.9, mullions=0, tracery=False, depth=0.45)
        wins += K.belfry_wins(L, 29.6, 7.0, n=2, w=1.35, kind='pointed', k=0.95, mullions=1, transoms=1, depth=0.7,
                              m_glass='cerna')
        return wins
    ring_r = rect(u0, v0, u1, v1)
    # stěny s okny (spodek bez oken: portál/plné zdivo kreslíme zvlášť)
    for a, b in K.faces(ring_r):
        L = K.seg_len(a, b)
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        inner = abs(mid[1] - (5.5 if south else -5.5)) < 0.2       # stěna k lodi
        east = abs(mid[0] - u1) < 0.2
        west = abs(mid[0] - u0) < 0.2
        with G.wall(a, b, 0.0):
            wins = face(0, L, G)
            if inner:
                wins = [w for w in wins if w['y0'] > EAVE_N + 1]       # pod střechou lodi bez oken
            if east:
                wins = [w for w in wins if w['y0'] > AISLE_T + 1]
            if west:   # dole boční portál, nad ním okno
                wins = [w for w in wins if w['y0'] > 10]
            K.wall_wins(G, L, 0.0, SHAFT, wins, 'kamen_sedy_tmavy')
            if west:
                K.portal(G, L / 2, 0.0, 2.2, 5.6, kind='pointed', k=0.9, steps=3, m='kamen_vys_clanky', depth=0.9,
                         gable_rise=1.8, tympanum='svetci')
            # kordonové římsy
            for y in (10.0, 20.0, 28.8):
                kit.wall_box(G, 0.0, L, y - 0.45, y, 0.0, 0.35, 'kamen_vys_clanky')
    # nárožní opěráky
    K.corner_buttresses(G, ring_r, 0.0, 30.0, w=1.25, d=0.9, steps=3, m='kamen_sedy_tmavy', m_cap='kamen_vys_clanky')
    # nárožní fiály nad hranolem
    for p in ring_r:
        kit.pinnacle(G, (p[0], p[1]), 0.6, SHAFT - 0.5, 7.6, 'kamen_sedy_tmavy', m_tip='kamen_cerny')
    # silná korunní římsa hranolu (fotky: bez vimperků, helmice nasedá přímo za římsu)
    kit.cornice(G, ring_r, SHAFT - 0.1, 1.0, 0.8, 'kamen_sedy_tmavy', steps=3)
    # podesta helmice
    G.prism(ngon((cu, cv), 3.25, 8, 22.5), SHAFT - 0.4, SPIRE0, 'kamen_sedy_tmavy', top=True)
    # vikýřky (štítky s otvorem) na patě helmice ve čtyřech hlavních směrech
    if G.lod == 0:
        for k in range(4):
            ang = math.radians(90 * k)
            d = (math.cos(ang), math.sin(ang))
            o = (cu + d[0] * 2.55, cv + d[1] * 2.55)
            t = (-d[1], d[0])
            fr = Frame.make((o[0], 0, o[1]), (t[0], 0, t[1]), (0, 1, 0), (d[0], 0, d[1]))
            with G.at(fr):
                kit.gable(G, 1.9, SPIRE0 + 0.4, 3.4, -0.9, 0.2, 'kamen_cerny', kind='tri', m_trim='kamen_sedy_tmavy')
                o2 = kit.arch_pts(0.8, SPIRE0 + 2.2, 'pointed', 0.9, n=3, y0=SPIRE0 + 0.7, s0=0.95)
                G.poly([(p[0], p[1], 0.22) for p in o2], 'cerna')
                kit.crockets(G, (0.1, SPIRE0 + 0.6), (0.95, SPIRE0 + 3.7), 3, 0.12, 0.45, 'kamen_sedy_tmavy')
                kit.crockets(G, (0.95, SPIRE0 + 3.7), (1.8, SPIRE0 + 0.6), 3, 0.12, 0.45, 'kamen_sedy_tmavy')
            # stříška vikýře do helmice
            ap = (cu + d[0] * 1.2, SPIRE0 + 3.8, cv + d[1] * 1.2)
            l0 = (o[0] - t[0] * 0.95 + d[0] * 0.2, SPIRE0 + 0.4, o[1] - t[1] * 0.95 + d[1] * 0.2)
            r0 = (o[0] + t[0] * 0.95 + d[0] * 0.2, SPIRE0 + 0.4, o[1] + t[1] * 0.95 + d[1] * 0.2)
            pk = (o[0] + d[0] * 0.2, SPIRE0 + 3.8, o[1] + d[1] * 0.2)
            G.poly([l0, pk, ap], 'kamen_cerny')
            G.poly([pk, r0, ap], 'kamen_cerny')
    # helmice podle fotek: dolní třetina plná se slepou kružbou, průhledy menší, husté kraby po žebrech
    K.openwork_spire(G, (cu, cv), 3.0, SPIRE0, SPIRE1, seg=8, rot=22.5, m='kamen_cerny', m_rib='kamen_sedy_tmavy', rows=9,
                     cross=1.7, m_cross='kamen_cerny', solid_bottom=0.34, hole=0.72, crocket_step=1.0, crocket_size=1.35)
    # střecha nad hranolem pod helmicí (plochá)
    G.prism(ring_r, SHAFT - 0.6, SHAFT - 0.3, 'kamen_tmavy', top=True, walls=False)


def build(G, ctx):
    with G.at(Frame.axis(*AX)):
        # ------------------------------------------------------------------ věže
        G.part('vez_sever')
        tower(G, rect(0.0, -11.5, 6.6, -5.5), south=False)
        G.part('vez_jih')
        tower(G, rect(0.0, 5.5, 6.7, 11.5), south=True)

        # ------------------------------------------------------------------ průčelí mezi věžemi
        G.part('pruceli')
        with G.wall((0.0, -5.5), (0.0, 5.5), 0.0, inside=(10.0, 0.0)):
            L = 11.0
            # podle fotky 046 (průčelí zblízka): nad portálem vysoké kružbové okno (ne rozeta), po stranách mozaikové
            # medailony ve čtyřlistech, ve štítu tři sochy apoštolů a dvě menší v nikách s fiálami, kraby po hraně
            K.wall_wins(G, L, 0.0, EAVE_N, [dict(s=L / 2, y0=10.9, w=4.2, h=7.5, kind='pointed', k=0.9, mullions=3,
                                                  transoms=2, tracery=True, depth=0.6, splay=0.3, m_frame='kamen_vys_clanky',
                                                  m_glass='sklo', hood=True)], 'kamen_sedy_tmavy')
            K.portal(G, L / 2, 0.0, 4.0, 9.0, kind='pointed', k=0.85, steps=4, m='kamen_vys_clanky', depth=1.5,
                     gable_rise=2.0, tympanum='soud')
            if G.lod == 0:
                for sm in (1.75, L - 1.75):                 # medailony (čtyřlist s mozaikou)
                    for dx, dy in ((0, 0.45), (0, -0.45), (0.45, 0), (-0.45, 0)):
                        G.poly([(sm + dx + 0.5 * math.cos(math.radians(a)), 15.6 + dy + 0.5 * math.sin(math.radians(a)), 0.08)
                                for a in range(0, 360, 45)], 'kamen_vys_clanky')
                    G.poly([(sm + 0.55 * math.cos(math.radians(a)), 15.6 + 0.55 * math.sin(math.radians(a)), 0.12)
                            for a in range(0, 360, 45)], 'mozaika_zlata')
                kit.wall_box(G, 0, L, 9.8, 10.2, 0.0, 0.3, 'kamen_vys_clanky')
            kit.wall_box(G, 0, L, EAVE_N - 0.5, EAVE_N, 0.0, 0.45, 'kamen_vys_clanky')
            # štít s nikami a sochami, fiály mezi nikami
            kit.gable(G, L, EAVE_N, RIDGE_N - EAVE_N + 0.6, -0.8, 0.2, 'kamen_sedy_tmavy', kind='tri', m_trim='kamen_vys_clanky',
                      pinnacles=True)
            if G.lod == 0:
                for i, (f, hs) in enumerate(((0.18, 1.6), (0.34, 2.5), (0.5, 2.9), (0.66, 2.5), (0.82, 1.6))):
                    sx = L * f
                    o = kit.arch_pts(1.0, EAVE_N + 0.8 + hs + 0.2, 'pointed', 0.9, n=3, y0=EAVE_N + 0.5, s0=sx)
                    G.poly([(p[0], p[1], 0.22) for p in o], 'cerna')
                    kit.statue(G, (sx, 0.35), EAVE_N + 0.6, hs, m='kamen_cerny', arms=True, facing=(0, 1))
                for f in (0.26, 0.42, 0.58, 0.74):
                    kit.pinnacle(G, (L * f, 0.35), 0.15, EAVE_N + 0.5, 4.2 - 2.4 * abs(f - 0.5), 'kamen_vys_clanky',
                                 m_tip='kamen_vys_clanky')
                kit.crockets(G, (0.4, EAVE_N + 0.5), (L / 2, RIDGE_N + 0.4), 9, 0.14, 0.55, 'kamen_vys_clanky')
                kit.crockets(G, (L / 2, RIDGE_N + 0.4), (L - 0.4, EAVE_N + 0.5), 9, 0.14, 0.55, 'kamen_vys_clanky')
        # kamenný kříž na štítu
        K.cross_top(G, (-0.3, 0.0), RIDGE_N + 0.6, 1.6, 'kamen_vys_clanky')

        # ------------------------------------------------------------------ hlavní loď (světlíková část) a presbytář
        G.part('lod')
        UE = 49.2           # začátek závěru
        bays = 7
        for side in (-1, 1):
            v = 5.5 * side
            u_aisle_end = 45.8 if side < 0 else 42.0
            a, b = ((0.2, v), (UE, v)) if side > 0 else ((UE, v), (0.2, v))
            with G.wall(a, b, 0.0, inside=(20.0, 0.0)):
                L = UE - 0.2
                # s běží od západu k východu (jih) / od východu k západu (sever): poloha u = s nebo UE - s
                wins = []
                for i in range(bays):
                    uc = 6.6 + (u_aisle_end - 6.6) * (i + 0.5) / bays
                    s = uc - 0.2 if side > 0 else UE - uc
                    wins.append(dict(s=s, y0=AISLE_T + 0.5, w=2.0, h=4.0, kind='pointed', k=0.9, mullions=1, depth=0.4))
                # presbytář: vysoká okna pod okapem (bez boční lodi)
                pres = [u_aisle_end + 1.0, UE - 1.0]
                n_p = max(1, int((pres[1] - pres[0]) / 3.4))
                for i in range(n_p):
                    uc = pres[0] + (pres[1] - pres[0]) * (i + 0.5) / n_p
                    s = uc - 0.2 if side > 0 else UE - uc
                    wins.append(dict(s=s, y0=4.0, w=1.9, h=12.5, kind='pointed', k=0.9, mullions=1, transoms=2, depth=0.5))
                K.wall_wins(G, L, 0.0, EAVE_N, wins, 'kamen_sedy_tmavy')
                kit.wall_box(G, 0, L, EAVE_N - 0.6, EAVE_N, 0.0, 0.5, 'kamen_vys_clanky')
            # opěráky presbytáře
            with G.wall(a, b, 0.0, inside=(20.0, 0.0)):
                for uc in (u_aisle_end + 0.4, (u_aisle_end + UE) / 2 + 0.6):
                    s = uc - 0.2 if side > 0 else UE - uc
                    kit.buttress(G, s, 0.9, 1.3, 0.0, EAVE_N - 1.0, steps=3, m='kamen_sedy_tmavy', pin_h=2.4 if G.lod == 0 else 0)
        kit.roof_gable(G, 0.4, UE, -5.5, 5.5, EAVE_N, RIDGE_N, m='bridlice', overhang=0.45, courses=12, step=0.05,
                       m_ridge='kamen_tmavy')
        # sanktusník nad presbytářem
        G.part('sanktusnik')
        c = (47.6, -0.3)
        G.prism(ngon(c, 0.95, 8, 22.5), RIDGE_N - 1.2, RIDGE_N + 3.4, 'kamen_tmavy', top=False)
        if G.lod == 0:
            ring = ngon(c, 0.97, 8, 22.5)
            for i in range(8):
                p, q = ring[i], ring[(i + 1) % 8]
                mx, mz = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                d = ((q[0] - p[0]) * 0.22, (q[1] - p[1]) * 0.22)
                G.poly([(mx + d[0], RIDGE_N + 0.6, mz + d[1]), (mx - d[0], RIDGE_N + 0.6, mz - d[1]),
                        (mx - d[0], RIDGE_N + 2.9, mz - d[1]), (mx + d[0], RIDGE_N + 2.9, mz + d[1])], 'cerna')
        kit.spire(G, c, 1.1, RIDGE_N + 3.4, 36.0, m='bridlice', seg=8, ball=0.18, m_ball='zlato', cross=0.9)

        # ------------------------------------------------------------------ závěr (presbytář)
        G.part('presbytar')

        def apse_win(L):
            return [dict(s=L / 2, y0=4.0, w=min(1.9, L * 0.45), h=12.5, kind='pointed', k=0.9, mullions=1, transoms=2,
                         depth=0.5)]
        K.apse(G, UE, 0.0, 3.7, 5.5, 3, 0.0, EAVE_N, RIDGE_N, 'kamen_sedy_tmavy', 'bridlice', win=apse_win,
               butt=dict(w=0.9, d=1.5, steps=3, pin_h=2.4, y1=EAVE_N - 0.8))

        # ------------------------------------------------------------------ boční lodi
        for side in (-1, 1):
            G.part('lod_bocni_' + ('jih' if side > 0 else 'sever'))
            vo = 13.9 * side
            u1 = 42.0 if side > 0 else 45.8
            ring = rect(6.6, min(5.5 * side, vo), u1, max(5.5 * side, vo))

            for a, b in K.faces(ring):
                L = K.seg_len(a, b)
                mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                if abs(mid[1] - 5.5 * side) < 0.1:
                    continue                                   # stěna k lodi
                with G.wall(a, b, 0.0):
                    wins = []
                    outer = abs(mid[1] - vo) < 0.1
                    if outer:
                        bays_a = 7 if side < 0 else 6
                        wins = K.bay_wins(L, bays_a, 2.2, 2.1, 6.4, kind='pointed', k=0.9, mullions=1, depth=0.5)
                        if side < 0:      # u kaple bez okna
                            wins = [w for w in wins if not (33.0 < a[0] + (b[0] - a[0]) * w['s'] / L < 40.8)]
                    elif abs(mid[0] - u1) < 0.1:
                        wins = [dict(s=L / 2, y0=2.5, w=1.8, h=5.5, kind='pointed', k=0.9, mullions=1)]
                    K.wall_wins(G, L, 0.0, AISLE_W, wins, 'kamen_sedy_tmavy')
                    kit.wall_box(G, -0.05, L + 0.05, AISLE_W - 0.5, AISLE_W, 0.0, 0.45, 'kamen_vys_clanky')
                    if outer:            # opěráky mezi poli
                        nb = 7 if side < 0 else 6
                        for k in range(nb + 1):
                            kit.buttress(G, L * k / nb, 0.85, 1.25, 0.0, AISLE_W + 0.6, steps=2, m='kamen_sedy_tmavy',
                                         pin_h=2.0 if G.lod == 0 else 0, pin_m='kamen_vys_clanky')
            # pultová střecha a trojúhelníkové štítky na koncích
            kit.roof_shed(G, 6.6, u1, vo, 5.5 * side, AISLE_W, AISLE_T, m='bridlice', overhang=0.4, courses=6, step=0.05)
            for ue in (6.6, u1):
                K.poly_out(G, [(ue, AISLE_W, vo), (ue, AISLE_T, 5.5 * side), (ue, AISLE_W, 5.5 * side)],
                           (1 if ue > 10 else -1, 0, 0), 'kamen_sedy_tmavy')

        # ------------------------------------------------------------------ severní kaple (u 33,7–40)
        G.part('kaple')
        ring = rect(33.7, -16.5, 40.0, -13.9)
        K.ring_walls(G, ring, 0.0, AISLE_W - 1.2,
                     'kamen_sedy_tmavy', lambda i, L, G: ([dict(s=L / 2, y0=2.0, w=1.6, h=4.8, kind='pointed', k=0.9, mullions=1)]
                                               if L > 5 else ([] if i != 99 else False)))
        kit.roof_gable(G, 33.7, 40.0, -16.5, -13.9, AISLE_W - 1.2, AISLE_W + 0.6, m='bridlice', overhang=0.3,
                       courses=0, m_gable='kamen_sedy_tmavy')
