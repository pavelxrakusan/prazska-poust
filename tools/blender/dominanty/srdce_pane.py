"""Kostel Nejsvětějšího Srdce Páně na náměstí Jiřího z Poděbrad (J. Plečnik, 1928–1932).

Mohutná síňová loď jako antický chrám: spodní dvě třetiny z tmavých klinkerových cihel s vystupujícími žulovými
kvádry („hermelín“), horní pás bílé omítky s obdélnými okny a korunní římsou, nízká střecha za atikou.
Na východním konci široká hranolová věž (42 m) se dvěma obřími kruhovými ciferníky (průměr ~7,6 m,
prosklené) v cihlovém dříku, bílou zvonicí s řadou oken, nízkým štítem, obelisky a měděnou koulí s křížem.
Západní průčelí: tři bílé edikuly se sochami, osm oken pod girlandami a nízký tympanon s koulemi
(podle fotek z Wikimedia Commons). Za věží nižší sakristie.

Půdorys a výšky: dnešní model IPR (Budovy 3D) a RÚIAN. Osy: u k východu (3,1° od +x), v k jihu.
Zdroj výšek: věž 42 m (Wikipedie, Plečnik), model 46,9 m včetně koule a kříže; loď 17,4 m podle IPR Budovy 3D;
sklon měděné střechy odhadnut z leteckého snímku 03.
"""
import math

import kit
import kit_g3 as K
from kit import Frame, ngon, rect

SOURCE = 'vlastní model (tools/blender/dominanty/srdce_pane.py); půdorys a výšky z IPR Praha a RÚIAN'
ATTRIBUTION = 'data base © IPR Praha (CC BY 4.0), RÚIAN ČÚZK (CC BY 4.0); model Pražská poušť'
BUDGET = 25000

AX = ((0.0, 0.0), 3.1)
MB, MW, MS = 'cihla_fialova', 'omitka_bila', 'zula'
U0, U1 = -5.7, 33.9          # loď
V0, V1 = -13.9, 15.0
WB = 11.6                    # horní hrana cihlového zdiva
EAVE = 17.4
TU0, TU1 = 33.9, 41.5        # věž
TV0, TV1 = -10.7, 11.7
TTOP = 41.8
TW0 = 35.0                   # začátek bílé zvonicové části věže

VIEWS = {
    'zapad': dict(target=(14, 16, 0), az=278, el=8, dist=130, lens=40),
    'jz': dict(target=(18, 16, 0), az=225, el=16, dist=150, lens=40),
    'sv': dict(target=(18, 16, 0), az=40, el=18, dist=150, lens=40),
    'vez': dict(target=(37, 32, 0), az=285, el=6, dist=70, lens=50),
}
REFS = {
    '00_front': dict(target=(-5.7, 12.6, 0.5), az=273, el=-12.4, dist=51, lens=30),   # z výšky očí ~50 m před průčelím (věž za štítem)
    '02_side': dict(target=(10, 18, 0.5), az=230, el=3, dist=70, lens=26),
    # 03 z vyhlídky Žižkovské věže (severovýchod, ~600 m, ~90 m nad terénem): severní bok, věž vlevo
    '03_aerial': dict(target=(17, 18, 2), az=8, el=20, dist=560, lens=230),
}   # 01_front je interiér (varhany), nesrovnává se


def ermine(G, L, y0, y1, pitch=1.5, row=1.1, w=0.26, h=0.55, d=0.12, margin=0.4, skip=None):
    """Vystupující žulové kvádry v cihlovém zdivu (střídavé řady), v rámci stěny."""
    if G.lod >= 1:
        return
    y = y0 + row * 0.5
    k = 0
    while y < y1 - 0.3:
        off = pitch * 0.5 if k % 2 else 0.0
        s = margin + off
        while s < L - margin:
            if not (skip and skip(s, y)):
                kit.wall_box(G, s - w / 2, s + w / 2, y - h / 2, y + h / 2, 0.0, d, MS)
            s += pitch
        y += row
        k += 1


def body_wall(G, L, wins_hi, door=None, y_top=EAVE):
    """Stěna lodi: cihelný sokl s kvádry, bílý pás s okny, korunní římsa."""
    K.wall_wins(G, L, 0.0, WB, [], MB)
    K.wall_wins(G, L, WB, y_top, wins_hi, MW)
    if G.lod == 0:
        kit.wall_box(G, -0.05, L + 0.05, 0.0, 0.8, 0.0, 0.2, MS)                  # žulový sokl
        kit.wall_box(G, -0.1, L + 0.1, WB - 0.25, WB + 0.15, 0.0, 0.3, MW)          # předěl
        kit.wall_box(G, -0.4, L + 0.4, y_top - 0.2, y_top + 0.55, 0.0, 0.9, MW)     # korunní římsa
        skip = None
        if door:
            s0, s1, yh = door
            skip = (lambda s, y: s0 - 0.6 < s < s1 + 0.6 and y < yh + 0.6)
        ermine(G, L, 0.9, WB - 0.4, skip=skip)


def build(G, ctx):
    with G.at(Frame.axis(*AX)):
        # ------------------------------------------------------------------ loď
        G.part('lod')
        for v, sg in ((V0, -1), (V1, 1)):
            a, b = ((U0, v), (U1, v)) if sg > 0 else ((U1, v), (U0, v))
            L = U1 - U0
            with G.wall(a, b, 0.0):
                n = 16
                wins = [dict(s=L * (i + 0.5) / n, y0=WB + 1.6, w=1.15, h=2.6, kind='flat', tracery=False, mullions=0,
                             transoms=1, depth=0.35, splay=0.06, m_frame=MW, m_glass='cerna') for i in range(n)]
                body_wall(G, L, wins)
        # západní průčelí: tři bílé edikuly se sochami, v bílém pásu 8 oken pod girlandami, nízký tympanon s koulemi
        G.part('pruceli')
        a, b = (U0, V0), (U0, V1)
        L = V1 - V0
        s0 = L / 2
        sides = (L * 0.17, L * 0.83)
        with G.wall(a, b, 0.0, inside=(10.0, 0.0)):
            wins = [dict(s=L * (i + 0.5) / 8, y0=WB + 1.6, w=1.5, h=2.6, kind='flat', tracery=False, depth=0.35, splay=0.06,
                         m_frame=MW, m_glass='cerna') for i in range(8)]
            K.wall_wins(G, L, 0.0, WB, [], MB)
            K.wall_wins(G, L, WB, EAVE, wins, MW)
            if G.lod == 0:
                kit.wall_box(G, -0.05, L + 0.05, 0.0, 0.8, 0.0, 0.2, MS)
                kit.wall_box(G, -0.1, L + 0.1, WB - 0.25, WB + 0.15, 0.0, 0.3, MW)
                kit.wall_box(G, -0.4, L + 0.4, EAVE - 0.2, EAVE + 0.55, 0.0, 0.9, MW)
                ermine(G, L, 0.9, WB - 0.4, skip=(lambda s, y: abs(s - s0) < 3.3 or any(abs(s - c) < 2.4 for c in sides)))
                for i in range(8):        # girlandy (oblouky) nad okny
                    c = L * (i + 0.5) / 8
                    pts = [(c - 0.9 + 1.8 * t / 6, EAVE - 1.2 - 0.35 * math.sin(math.pi * t / 6)) for t in range(7)]
                    for p, q in zip(pts[:-1], pts[1:]):
                        kit.wall_box(G, p[0], q[0], min(p[1], q[1]) - 0.08, max(p[1], q[1]) + 0.08, 0.0, 0.12, MW)
            # edikuly: střední vyšší s dveřmi a sochou Krista, boční nižší s anděly
            for c, hw, top, yd, big in ((s0, 2.9, WB + 0.15, 6.2, True), (sides[0], 2.0, WB - 1.8, 4.6, False),
                                        (sides[1], 2.0, WB - 1.8, 4.6, False)):
                kit.wall_box(G, c - hw, c + hw, 0.0, top, 0.0, 0.45, MW, bottom=False)
                G.poly([(c - hw * 0.45, 0.4, 0.47), (c + hw * 0.45, 0.4, 0.47), (c + hw * 0.45, yd, 0.47),
                        (c - hw * 0.45, yd, 0.47)], 'drevo' if big else 'cerna')
                if G.lod == 0:
                    kit.wall_box(G, c - hw - 0.25, c + hw + 0.25, top - 0.6, top, 0.0, 0.75, MW)      # římsa edikuly
                    kit.wall_box(G, c - hw * 0.55, c + hw * 0.55, yd + 0.35, top - 0.9, 0.0, 0.2, MW)  # nika
                    G.box((c, yd + 0.5, 0.6), (0.9, 0.5, 0.5), MS)
                    kit.statue(G, (c, 0.65), yd + 0.75, 2.0 if big else 1.6, m='socha')
        # nízký tympanon nad korunní římsou, koule na nárožích, sousoší andělů u věže
        with G.wall((U0, V0), (U0, V1), 0.0):
            G.poly([(-0.4, EAVE + 0.55, 0.3), (L + 0.4, EAVE + 0.55, 0.3), (L / 2, EAVE + 2.0, 0.3)], MW)
        K.poly_out(G, [(U0 + 0.2, EAVE + 0.55, V0 - 0.4), (U0 + 0.2, EAVE + 0.55, V1 + 0.4), (U0 + 0.2, EAVE + 2.0, (V0 + V1) / 2)],
                   (-1, 0, 0), MW)
        if G.lod == 0:
            for v in (V0 + 0.2, V1 - 0.2):
                G.sphere((U0 + 0.2, EAVE + 1.0, v), 0.42, MS, seg=8, rings=4)
        if G.lod == 0:
            for dv in (-2.2, 2.2):
                kit.statue(G, (TU0 - 1.0, (TV0 + TV1) / 2 + dv), 18.9, 2.4, m='socha_tmava', arms=True, facing=(-1, 0))
        # schody před vchodem
        for k in range(5):
            G.box((U0 - 3.0 + k * 0.55, 0.0, 0.5), (6.0 - k * 1.1, 0.22 * (k + 1), 12.0), MS)
        # střecha: měděná sedlová za atikou, sklon ~11° (letecký snímek ze Žižkovské věže)
        kit.roof_gable(G, U0 + 0.2, U1, V0 + 0.2, V1 - 0.2, EAVE - 0.2, 20.0, m='med', overhang=0.0, courses=0)
        for u, sg in ((U0 + 0.2, -1), (U1, 1)):
            K.poly_out(G, [(u, EAVE - 0.2, V0 + 0.2), (u, EAVE - 0.2, V1 - 0.2), (u, 18.4, (V0 + V1) / 2)], (sg, 0, 0), MW)

        # ------------------------------------------------------------------ věž (spodní část přes celou šířku lodi)
        G.part('vez')
        low = rect(TU0, V0 + 0.3, TU1, V1 - 0.3)
        for a, b in K.faces(low):
            L = K.seg_len(a, b)
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if abs(mid[0] - TU0) < 0.1:
                continue                            # stěna do lodi
            with G.wall(a, b, 0.0):
                wins = []
                if L > 10:
                    wins = [dict(s=L * f, y0=WB + 1.0, w=2.0, h=4.0, kind='flat', tracery=False, depth=0.4, splay=0.1,
                                 m_frame=MW) for f in (0.12, 0.88)]
                body_wall(G, L, wins, y_top=21.0)
        G.prism(low, 20.8, 21.0, 'plech_tmavy', top=True, walls=False)
        tw = rect(TU0, TV0, TU1, TV1)
        for a, b in K.faces(tw):
            L = K.seg_len(a, b)
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            broad = L > 15
            with G.wall(a, b, 0.0):
                wins = []
                # bílá horní část věže s řadou oken (zvonice), cihlový dřík jen s ciferníkem
                n = 8 if broad else 3
                top_w = [dict(s=L * (i + 0.5) / n, y0=TW0 + 0.9, w=1.0 if broad else 1.1, h=TTOP - TW0 - 2.6, kind='flat',
                              tracery=False, depth=0.6, splay=0.04, m_frame=MW, m_glass='cerna') for i in range(n)]
                K.wall_wins(G, L, 18.0, TW0, wins, MB)
                K.wall_wins(G, L, TW0, TTOP, top_w, MW)
                if G.lod == 0:
                    ermine(G, L, 21.4, TW0 - 0.4, skip=(lambda s, y, L=L, broad=broad: broad and abs(s - L / 2) < 4.6 and 24.0 < y < 33.6))
                    kit.wall_box(G, -0.1, L + 0.1, TW0 - 0.2, TW0 + 0.25, 0.0, 0.35, MW)
                    kit.wall_box(G, -0.5, L + 0.5, TTOP - 0.2, TTOP + 0.6, 0.0, 0.9, MW)
                if broad:      # obří prosklený ciferník
                    s0, yc, r = L / 2, 28.0, 3.8
                    if G.lod == 0:
                        kit._band(G, ngon((s0, yc), r * 1.12, 24), ngon((s0, yc), r * 0.98, 24), 0.25, MS, side=True)
                    kit.dial(G, s0, yc, r, m_face='sklo', m_ring='zlato', m_hand='zlato', marks=12, t=(10, 9))
        # zakončení: nízký štít (hřeben napříč) se čtyřmi obelisky a křížem
        with G.at(Frame.make((0, 0, 0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))):
            kit.roof_gable(G, TV0 - 0.4, TV1 + 0.4, -TU1 - 0.4, -TU0 + 0.4, TTOP + 0.6, TTOP + 2.6, m='med',
                           overhang=0.2, courses=0)
        for v in (TV0 - 0.4, TV1 + 0.4):
            K.poly_out(G, [(TU0 - 0.4, TTOP + 0.6, v), (TU1 + 0.4, TTOP + 0.6, v), ((TU0 + TU1) / 2, TTOP + 2.6, v)],
                       (0, 0, 1 if v > 0 else -1), MW)
        for u in (TU0 + 0.3, TU1 - 0.3):
            for v in (TV0 + 0.3, TV1 - 0.3):
                G.box((u, TTOP + 0.6, v), (0.9, 0.5, 0.9), MW)
                G.pyramid(ngon((u, v), 0.42, 4, 45), TTOP + 1.1, (u, TTOP + 3.3, v), MW)
        cc = ((TU0 + TU1) / 2, (TV0 + TV1) / 2)
        G.sphere((cc[0], TTOP + 2.75, cc[1]), 0.75, 'med', seg=10, rings=5)
        K.cross_top(G, cc, TTOP + 3.4, 1.7, 'zlato', w=1.0)

        # ------------------------------------------------------------------ sakristie za věží
        G.part('sakristie')
        sac = rect(TU1, -13.5, 50.2, 15.0)
        for a, b in K.faces(sac):
            L = K.seg_len(a, b)
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if abs(mid[0] - TU1) < 0.1:
                continue
            with G.wall(a, b, 0.0):
                n = max(1, int(L / 4.5))
                wins = [dict(s=L * (i + 0.5) / n, y0=WB + 0.6, w=1.4, h=2.2, kind='flat', tracery=False, depth=0.3, splay=0.08,
                             m_frame=MW) for i in range(n)]
                body_wall(G, L, wins, y_top=15.2)
        G.prism(sac, 15.0, 15.4, 'plech_tmavy', top=True, walls=False)
