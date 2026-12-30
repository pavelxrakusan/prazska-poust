"""Staroměstská radnice s orlojem (vlastní model, G2).

Věž (~11 × 11 m) s ochozem na krakorcích, čtyřmi nárožními arkýřovými věžičkami a strmou valbovou střechou,
na jižní straně orloj (astronomický ciferník, kalendářní deska, okénka apoštolů, sochy) a arkýř kaple,
na východě zbytek zdi zbořeného křídla se schodišťovou věžičkou. Řada domů radničního komplexu na jižní frontě
(od věže na západ): Křížovský dům (novorenesance, nápis), Volflínovský dům (gotický portál, renesanční okno),
Mikešovský dům a dům U Kohouta. Půdorys a výšky podle OSM (building:part) a dnešního modelu IPR.
"""
import math

import numpy as np

import kit
import kit_g2 as K
from kit import Frame, ngon, rect, wall_box

SOURCE = 'vlastní model (tools/blender/dominanty/radnice.py); půdorys a výšky podle IPR Praha a OpenStreetMap'
ATTRIBUTION = 'data base © IPR Praha; © přispěvatelé OpenStreetMap'
BUDGET = 60000

# věž: střed a osa (OSM w/391354925), rozměr u × v
TO = (-1.5, -5.33)
TDEG = -16.0
TU, TV = 5.62, 5.35
# řada domů: počátek = JZ roh věže na jižní frontě, osa podél fronty na východ
HO = (-5.42, 1.36)
HDEG = -19.4
DEPTH = 21.0

STONE = 'g2_radnice_kamen'

VIEWS = {
    'jih': dict(target=(-18, 22, 0), az=195, el=12, dist=105, lens=40),
    'jv_orloj': dict(target=(0, 12, 0), az=160, el=8, dist=45, lens=45),
    'vez': dict(target=(-1.5, 44, -5), az=135, el=14, dist=55, lens=55),
    'sz_shora': dict(target=(-20, 15, -8), az=320, el=35, dist=130, lens=40),
    'jz_300': dict(target=(-20, 25, -5), az=230, el=16, dist=300, lens=85),
}
REFS = {
    # kamery podle fotek: stanoviště ~1,6 m nad zemí, směr a vzdálenost odhadnuté z perspektivy (překryv v .cache/dom_g2)
    '00_front': dict(target=(-1.5, 28.0, -5.3), az=58, el=-27.2, dist=57.6, lens=28),
    '02_side': dict(target=(-1.5, 32.0, -5.3), az=106, el=-24, dist=66, lens=26),
    '01_front': dict(target=(-1.5, 24.0, -5.3), az=105, el=-27.8, dist=48, lens=28),
}


def gothic_wall(G, L, y0, y1, wins, m=STONE, sub=4.0, **kw):
    """Stěna se zapuštěnými gotickými okny wins = [(s, y, w, h, kind)]."""
    if G.lod >= 1 or not wins:
        G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), m, sub)
        for s, y, w, h, kind in wins:
            kit.window(G, s, y, w, h, kind, k=0.85)
        return
    # otvory se nesmí v s překrývat: po řádcích pásy zdi
    rows = sorted({(y, h) for _s, y, _w, h, _k in wins})
    ycut = [y0]
    for y, h in rows:
        ycut += [y - 0.05, y + h + 0.05]
    ycut.append(y1)
    ycut = sorted(set(round(v, 3) for v in ycut))
    for i in range(len(ycut) - 1):
        ya, yb = ycut[i], ycut[i + 1]
        ops = [kit.window_outline(s, y, w, h, kind, 0.85) for s, y, w, h, kind in wins if y >= ya - 1e-3 and y + h <= yb + 1e-3]
        if ops:
            G.wall_with_openings(L, ya, yb, ops, m, sub)
        else:
            G.quad((0, ya, 0), (L, ya, 0), (L, yb, 0), (0, yb, 0), m, sub)
    for s, y, w, h, kind in wins:
        kit.window(G, s, y, w, h, kind, k=0.85, depth=0.45, splay=0.18, mullions=1 if w > 1.3 else 0,
                   tracery=w > 1.3, **kw)


def prism_in(G, ring, y0, y1, m):
    """Stěny hranolu s normálou dovnitř (vnitřní líc parapetu)."""
    r = kit.ring_pos(ring)
    n = len(r)
    for i in range(n):
        p, q = r[i], r[(i + 1) % n]
        G.quad((p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], y1, q[1]), (p[0], y1, p[1]), m)


def annulus_top(G, outer, inner, y, m):
    o, i_ = kit.ring_pos(outer), kit.ring_pos(inner)
    n = len(o)
    for k in range(n):
        a, b = o[k], o[(k + 1) % n]
        c, d = i_[(k + 1) % n], i_[k]
        G.poly([(a[0], y, a[1]), (d[0], y, d[1]), (c[0], y, c[1]), (b[0], y, b[1])], m)


# ------------------------------------------------------------------------------------------------ věž
def tower(G):
    ring = rect(-TU, -TV, TU, TV)
    # Skutečná výška věže 69,5 m (Praha.eu / Prague City Tourism: věž radnice 69,5 m; ochoz ve ~50 m).
    # Starý model IPR končil na 54 m (bez střechy a makovice), proto limit ±5 % zde neplatí.
    y_gal = 50.0          # pata krakorců ochozu
    y_top = 53.4          # koruna zdi pod střechou
    G.part('vez')
    with G.at(Frame.axis(TO, TDEG)):
        faces = K.faces_of_rect(-TU, -TV, TU, TV)
        for a, b, ins, nm in faces:
            L = 2 * TU if nm in ('jih', 'sever') else 2 * TV
            with G.wall(a, b, 0.0, inside=ins):
                # okna po patrech (jih: nad orlojem)
                wins = []
                levels = [] if nm == 'jih' else [(30.0, 2.2)]          # podle fotek: věž je skoro bez oken
                for y, h in levels:
                    if nm == 'jih' and y < 20:
                        continue
                    if y >= 35:
                        continue          # místo oken hodiny pod ochozem
                    else:
                        wins.append((L * (0.62 if nm == 'vychod' else 0.5), y, 0.8, h, 'pointed'))
                if nm == 'jih':
                    wins.append((8.9, 18.2, 1.1, 2.8, 'pointed'))
                gothic_wall(G, L, 0.0, y_gal, wins)
                if G.lod == 0:
                    # pestré kvádrové zdivo (tmavší a rezavé kvádry, podle fotek), deterministicky
                    rng = np.random.default_rng(sum(map(ord, nm)) + 7)
                    for yb_ in np.arange(0.6, y_gal - 2.8, 0.62):
                        for s_ in rng.uniform(0.2, L - 1.2, 5):
                            mm_ = 'g2_radnice_tmavy' if rng.random() < 0.6 else 'g2_radnice_rezavy'
                            w_ = rng.uniform(0.6, 1.3)
                            G.poly([(s_, yb_, 0.03), (s_ + w_, yb_, 0.03), (s_ + w_, yb_ + 0.5, 0.03), (s_, yb_ + 0.5, 0.03)], mm_)
                    for yb in (14.2, 40.5):     # kordonové římsy
                        wall_box(G, -0.0, L, yb - 0.3, yb, 0.0, 0.18, (STONE, 1.12), ends=False)
                    # hodiny pod ochozem v pískovcovém rámu (černý ciferník, zlaté číslice) a oválné okénko
                    G.quad((L / 2 - 1.9, 42.6, 0.06), (L / 2 + 1.9, 42.6, 0.06), (L / 2 + 1.9, 48.9, 0.06),
                           (L / 2 - 1.9, 48.9, 0.06), 'kamen_svetly')
                    kit.dial(G, L / 2, 46.6, 1.55, m_face='cerna', m_ring='zlato', m_hand='zlato', marks=12)
                    K.glass(G, ngon((L / 2, 43.9), 0.5, 8), 'cerna', 0.1)
                    if nm == 'vychod':     # znaky (Čechy, Praha) pod ochozem
                        for s, mm in ((L * 0.3, 'g2_cervena'), (L * 0.7, 'g2_cervena')):
                            G.poly([(s - 0.6, 38.0, 0.1), (s + 0.6, 38.0, 0.1), (s + 0.6, 39.4, 0.1), (s, 39.8, 0.1), (s - 0.6, 39.4, 0.1)][::1], mm)
                            G.poly([(s - 0.25, 38.4, 0.12), (s + 0.25, 38.4, 0.12), (s + 0.25, 39.2, 0.12), (s - 0.25, 39.2, 0.12)], 'omitka_bila')
            # zeď nad ochozem (tambur pod střechou) s okénky
            with G.wall(a, b, y_gal, inside=ins):
                ws = [(L * f, 1.2, 0.7, 1.5, 'pointed') for f in (0.3, 0.7)]
                gothic_wall(G, L, 0.0, y_top - y_gal, ws)
        # ochoz: krakorce, podlaha, parapet s kružbou
        outer = rect(-TU - 0.85, -TV - 0.85, TU + 0.85, TV + 0.85)
        G.part('vez_ochoz')
        if G.lod == 0:
            G.frustum(ring, y_gal - 1.4, outer, y_gal, 'kamen_svetly', top=False)
            # konzoly krakorců
            for a, b, ins, nm in faces:
                L = 2 * TU if nm in ('jih', 'sever') else 2 * TV
                with G.wall(a, b, y_gal - 2.6, inside=ins):
                    for s in np.arange(0.9, L - 0.5, 1.05):
                        K.corbel(G, s, 0.2, 1.25, 0.8, 0.42, 'kamen_svetly')
        else:
            G.frustum(ring, y_gal - 1.0, outer, y_gal, 'kamen_svetly', top=False)
        yp0, yp1 = y_gal + 0.25, y_gal + 1.45
        inner = rect(-TU - 0.55, -TV - 0.55, TU + 0.55, TV + 0.55)
        G.prism(outer, y_gal, yp1, 'kamen_svetly', top=False, bottom=True)
        if G.lod == 0:
            prism_in(G, inner, yp0, yp1, 'kamen_svetly')
            annulus_top(G, outer, inner, yp1, ('kamen_svetly', 1.05))
            annulus_top(G, inner, ring, yp0, 'kamen_tmavy')
            # slepá kružba parapetu (tmavé lomené oblouky)
            fo = K.faces_of_rect(-TU - 0.85, -TV - 0.85, TU + 0.85, TV + 0.85)
            for a, b, ins, nm in fo:
                L = 2 * (TU + 0.85) if nm in ('jih', 'sever') else 2 * (TV + 0.85)
                with G.wall(a, b, y_gal, inside=ins):
                    for s in np.arange(2.0, L - 1.6, 0.75):
                        o = kit.arch_pts(0.42, 0.95, 'pointed', 0.8, n=2, y0=0.45, s0=s)
                        K.glass(G, o, 'kamen_tmavy', 0.02)
        else:
            annulus_top(G, outer, ring, yp1, 'kamen_svetly')
        # nárožní arkýřové věžičky
        G.part('vez_vezicky')
        for cu, cv in ((-TU, -TV), (TU, -TV), (TU, TV), (-TU, TV)):
            kit.turret(G, (cu, cv), 1.12, y_gal - 0.6, y_gal + 4.6, y_gal + 13.0, seg=8, m='kamen_svetly', m_roof='bridlice',
                       windows=4, corbel=2.4, ball=0.22, spike=0.7)
        # střecha: strmá valba s krátkým hřebenem, zlatá makovice
        G.part('vez_strecha')
        kit.roof_gable(G, -TU + 0.3, TU - 0.3, -TV + 0.3, TV - 0.3, y_top, 65.6, m='bridlice', overhang=0.25,
                       courses=7, step=0.08, hip0=4.1, hip1=4.1, m_ridge='bridlice_svetla')
        if G.lod == 0:
            for sgn in (-1, 1):     # vikýřky s okénky na delších plochách
                with G.wall((-1.0, sgn * 3.6), (1.0, sgn * 3.6), 55.0, inside=(0.0, 0.0)):
                    kit.lucarne(G, 1.0, 0.0, 1.0, 1.4, 0.6, 1.6)
        kit.spire(G, (0.0, 0.0), 0.35, 65.4, 67.3, m='bridlice_svetla', seg=6, ball=0.35, m_ball='zlato', cross=1.6)


def orloj_and_oriel(G):
    with G.at(Frame.axis(TO, TDEG)):
        a, b = (-TU, TV), (TU, TV)
        with G.wall(a, b, 0.0, inside=(0.0, 0.0)):
            G.part('orloj')
            K.orloj(G, 3.3, 0.0, scale=1.08)
    # arkýř kaple Panny Marie: na východní stěně kaple u jihovýchodního rohu (podle fotek z východu, kde stojí
    # před věží vlevo od červené novogotické fasády; z jihu je vidět z profilu vpravo od orloje)
    with G.wall((10.3, -3.0), (6.8, -13.4), 0.0, inside=(6.0, -7.0)):
        G.part('arkyr_kaple')
        # podle fotek: arkýř je vysoký (~10 m) s vysokou břidlicovou jehlancovou střechou
        cs, hw, dp = 2.7, 1.75, 2.15
        ring = [(cs - hw, 0.0), (cs - hw * 0.8, dp * 0.72), (cs, dp), (cs + hw * 0.8, dp * 0.72), (cs + hw, 0.0)]
        ring_s = [(cs - hw * 0.6, 0.0), (cs - hw * 0.45, dp * 0.35), (cs, dp * 0.48), (cs + hw * 0.45, dp * 0.35),
                  (cs + hw * 0.6, 0.0)]
        y0, y1 = 9.0, 19.2
        if G.lod == 0:
            G.frustum(ring_s, 6.4, ring, y0, 'kamen_svetly', top=False)
        G.prism(ring, y0, y1, 'kamen_svetly', top=False, bottom=G.lod >= 1)
        # vysoká lomená okna s kružbou na třech čelech, znaky pod nimi
        for i in range(len(ring) - 1):
            p, q = np.asarray(ring[i]), np.asarray(ring[i + 1])
            L = float(np.hypot(*(q - p)))
            with G.at(Frame.wall(tuple(p), tuple(q), 0.0, out=(cs, -1.0))):
                o = kit.window_outline(L / 2, y0 + 2.0, min(1.0, L * 0.62), 6.8, 'pointed', 0.9)
                K.glass(G, o, 'sklo', 0.03)
                if G.lod == 0:
                    wall_box(G, L / 2 - 0.05, L / 2 + 0.05, y0 + 2.0, y0 + 7.6, 0.0, 0.08, 'kamen_svetly', bottom=False)
                    G.poly([(L / 2 - 0.3, y0 + 0.6, 0.05), (L / 2 + 0.3, y0 + 0.6, 0.05), (L / 2 + 0.3, y0 + 1.4, 0.05),
                            (L / 2 - 0.3, y0 + 1.4, 0.05)], 'zlato' if i % 2 else 'g2_cervena')
        if G.lod == 0:
            big = [(cs - hw - 0.15, 0.0), (cs - hw * 0.8 - 0.1, dp * 0.72 + 0.1), (cs, dp + 0.15),
                   (cs + hw * 0.8 + 0.1, dp * 0.72 + 0.1), (cs + hw + 0.15, 0.0)]
            G.prism(big, y1, y1 + 0.4, 'kamen_svetly', top=False, bottom=True)
        # střecha arkýře: vysoký břidlicový jehlan s měděnou špicí a fiálami
        # štíhlá osmiboká břidlicová jehla (podle fotek přesahuje střechu kaple), zlatá makovice a křížek
        G.pyramid(ring + [(cs, -0.4)], y1 + 0.4, (cs, y1 + 2.0, dp * 0.4), 'bridlice')
        kit.spire(G, (cs, dp * 0.42), 1.05, y1 + 1.2, y1 + 12.5, m='bridlice', seg=8, ball=0.18, m_ball='zlato', cross=0.9)
        if G.lod == 0:
            for p_ in ring:
                kit.pinnacle(G, p_, 0.15, y1 + 0.4, 2.4, 'kamen_svetly')
            # vimperky (štítky) nad okny a kružba ve třech výškách
            for i in range(len(ring) - 1):
                p, q = np.asarray(ring[i]), np.asarray(ring[i + 1])
                L = float(np.hypot(*(q - p)))
                with G.at(Frame.wall(tuple(p), tuple(q), 0.0, out=(cs, -1.0))):
                    G.poly([(0.05, y1 - 0.2, 0.12), (L - 0.05, y1 - 0.2, 0.12), (L / 2, y1 + 1.6, 0.12)], 'kamen_svetly')
                    for yy in (y0 + 4.2, y0 + 6.6):
                        wall_box(G, L / 2 - 0.5, L / 2 + 0.5, yy, yy + 0.08, 0.0, 0.08, 'kamen_svetly', bottom=False)
                    wall_box(G, -0.06, 0.06, y0, y1, 0.0, 0.16, 'kamen_svetly', bottom=False)
            # znaky na konzole pod arkýřem
            for k_, mm_ in ((-0.8, 'g2_cervena'), (0.0, 'zlato'), (0.8, 'g2_cervena')):
                G.poly([(cs + k_ - 0.25, 7.3, dp * 0.5 + 0.15), (cs + k_ + 0.25, 7.3, dp * 0.5 + 0.15),
                        (cs + k_ + 0.25, 8.0, dp * 0.5 + 0.15), (cs + k_ - 0.25, 8.0, dp * 0.5 + 0.15)], mm_)
    # kaple pod arkýřem: opěráky s fiálami, slepá kružba a vlys (podle fotek 01_front a 02_side)
    if G.lod == 0:
        with G.wall((10.3, -3.0), (6.8, -13.4), 0.0, inside=(6.0, -7.0)):
            for sx in (0.35, 4.8):
                wall_box(G, sx - 0.35, sx + 0.35, -0.3, 19.6, 0.0, 0.7, 'kamen_svetly')
                kit.pinnacle(G, (sx, 0.35), 0.22, 19.6, 3.0, 'kamen_svetly')
            wall_box(G, 0.0, 5.0, 19.0, 19.8, 0.0, 0.45, 'kamen_svetly')
            for sx in np.arange(0.9, 4.4, 0.62):
                if abs(sx - 2.7) > 1.9:
                    o = kit.arch_pts(0.42, 18.3, 'pointed', 0.8, n=2, y0=16.6, s0=sx)
                    K.glass(G, o, 'kamen_tmavy', 0.05)
            for sx in (0.9, 4.3):
                o = kit.window_outline(sx, 10.0, 0.6, 4.6, 'pointed', 0.9)
                K.glass(G, o, 'kamen_tmavy', 0.05)
            wall_box(G, 0.0, 5.0, 6.2, 6.5, 0.0, 0.3, 'kamen_svetly')
    # červená novogotická fasáda severně od arkýře (bohaté kamenné členění, podle fotek 00_front a 02_side)
    G.part('cervena_novogoticka_fasada')
    with G.wall((10.3, -3.0), (6.8, -13.4), 0.0, inside=(6.0, -7.0)):
        s0, s1, yt = 5.0, 10.9, 21.0
        wall_box(G, s0, s1, -0.3, yt, 0.0, 0.6, 'g2_oxblood', bottom=False)
        if G.lod == 0:
            n = 0.62
            for sx in (s0 + 0.35, (s0 + s1) / 2, s1 - 0.35):        # kamenné pilíře s fiálami
                wall_box(G, sx - 0.32, sx + 0.32, -0.3, yt + 0.4, n - 0.6, n + 0.18, 'kamen_svetly')
                kit.pinnacle(G, (sx, n - 0.2), 0.2, yt + 0.4, 2.2, 'kamen_svetly')
            wall_box(G, s0, s1, yt - 0.9, yt + 0.1, n - 0.6, n + 0.3, 'kamen_svetly')      # vlys s kružbou
            for yy, hh, kind in ((15.2, 3.8, 'flat'), (9.6, 3.6, 'flat'), (4.4, 3.4, 'pointed')):
                for sx in ((s0 + s1) / 2 - 1.45, (s0 + s1) / 2 + 1.45):
                    o = kit.window_outline(sx, yy, 1.9, hh, kind, 0.9)
                    oo = kit.window_outline(sx, yy - 0.25, 2.5, hh + 0.5, kind, 0.9)
                    K.glass(G, o, 'sklo', n + 0.03)
                    if kind == 'flat':
                        kit._band(G, oo, o, n + 0.12, 'kamen_svetly')
                    else:
                        kit._band(G, oo[1:] + oo[:1], o[1:] + o[:1], n + 0.12, 'kamen_svetly', closed=False)
                    wall_box(G, sx - 0.05, sx + 0.05, yy, yy + hh - 0.3, n, n + 0.1, 'kamen_svetly', bottom=False)
                wall_box(G, s0 + 0.7, s1 - 0.7, yy - 0.5, yy - 0.3, n, n + 0.25, 'kamen_svetly')
            o = kit.window_outline((s0 + s1) / 2, 0.0, 2.2, 3.6, 'pointed', 0.9)       # portál
            K.glass(G, o, 'cerna', n + 0.03)


def east_parts(G):
    """Zbytek zbořeného východního křídla (gotická zeď) a válcová schodišťová věžička."""
    G.part('vychodni_zed')
    ring = [(2.3, -12.0), (5.5, -1.8), (10.3, -3.0), (6.8, -13.4)]
    kit.house_block(G, ring, 0.0, 19.8, 23.5, m_wall=STONE, m_roof='bridlice', win=False, cornice_m='kamen_svetly', roof_inset=2.4)
    # velké gotické okno (zazděné kružby) na východní straně
    with G.wall((10.3, -3.0), (6.8, -13.4), 0.0, inside=(6.0, -7.0)):
        if G.lod == 0:
            K.glass(G, kit.window_outline(8.8, 8.0, 2.2, 7.5, 'pointed', 0.9), 'kamen_tmavy', 0.04)
    G.part('schodistni_vezicka')
    K.stair_turret(G, (8.1, -8.55), 2.0, 0.0, 24.0, 27.6, m=STONE, m_roof='bridlice')


def north_wing(G):
    G.part('severni_kridlo')
    ring = [(-8.7, -16.3), (-8.4, -8.9), (2.3, -12.0), (5.8, -13.1), (4.6, -18.0), (3.3, -20.3), (-6.3, -16.9)]
    kit.house_block(G, ring, 0.0, 21.0, 25.0, m_wall='omitka_seda', m_roof='tasky_tmave', floors=5, cornice_m='stuk', roof_inset=3.0)
    ring2 = [(-16.8, -16.9), (-15.0, -11.4), (-8.6, -13.1), (-8.7, -16.3), (-9.5, -19.3)]
    kit.house_block(G, ring2, 0.0, 10.0, 12.5, m_wall='omitka_seda', m_roof='plech_tmavy', floors=2, roof_inset=2.0)


# ------------------------------------------------------------------------------------------------ domy na jižní frontě
HOUSES = [
    # jméno, u0, u1, okap, hřeben, omítka, patra
    ('dum_kriz', -13.25, 0.0, 22.6, 28.6, 'g2_omitka_kriz', 4),
    ('dum_volflin', -25.6, -13.25, 22.0, 29.4, 'g2_omitka_volflin', 4),
    ('dum_mikes', -41.0, -25.6, 22.4, 29.3, 'g2_omitka_mikes', 5),
    ('dum_u_kohouta', -51.3, -41.0, 17.0, 21.4, 'g2_omitka_kohout', 3),
]


def facade_kriz(G, L, m):
    """Křížovský dům (1880, novorenesance): bosované přízemí s oblouky, okna s frontony, pilastry, nápisový vlys."""
    K.rustic(G, L, 0.0, 5.4, 'piskovec')
    if G.lod == 0:
        for s in (2.2, 6.6, 11.0):
            K.win(G, s, 0.5, 2.6, 4.1, 'round', m_glass='cerna', m_trim='piskovec', frame=0.3, sill=False, mull=False)
        K.band(G, L, 5.8, 0.45, 0.35, 'piskovec')
    G.quad((0, 5.4, 0), (L, 5.4, 0), (L, 22.6, 0), (0, 22.6, 0), m, 4.0)
    S = K.bays(L, 4, 0.6)
    for i, s in enumerate(S):
        K.win(G, s, 7.0, 1.4, 3.0, m_trim='stuk', head='tri' if i % 3 == 0 else 'seg', head_rise=0.6)
        K.win(G, s, 11.6, 1.4, 2.8, m_trim='stuk', head='cornice')
        K.win(G, s, 16.0, 1.3, 2.2, m_trim='stuk')
    K.pilaster_row(G, [0.35, L - 0.35] + [(S[i] + S[i + 1]) / 2 for i in range(3)], 6.0, 15.2, w=0.55, m='stuk')
    if G.lod == 0:
        K.band(G, L, 10.9, 0.35, 0.25, 'stuk')
        K.band(G, L, 15.5, 0.35, 0.3, 'stuk')
        # nápisový vlys PRAHA MATI MĚST (tmavá páska se zlatými písmeny)
        wall_box(G, 0.5, L - 0.5, 19.2, 20.6, 0.0, 0.06, 'g2_cervena', ends=False)
        for j in range(22):
            s = 1.0 + j * (L - 2.0) / 21
            if j in (5, 10):
                continue
            G.poly([(s - 0.14, 19.5, 0.08), (s + 0.14, 19.5, 0.08), (s + 0.14, 20.3, 0.08), (s - 0.14, 20.3, 0.08)], 'zlato')
    K.cornice_wall(G, L, 22.6, 0.9, 0.75, 'stuk')


def facade_volflin(G, L, m):
    """Volflínovský dům: gotický hlavní portál radnice, renesanční trojdílné okno s nápisem PRAGA CAPUT REGNI."""
    G.quad((0, 0, 0), (L, 0, 0), (L, 22.0, 0), (0, 22.0, 0), m, 4.0)
    # gotický portál (vpravo, u Křížovského domu)
    sp = L - 3.0
    K.glass(G, kit.window_outline(sp, 0.0, 2.6, 4.6, 'ogee', 0.75), 'drevo', 0.05)
    if G.lod == 0:
        o = kit.window_outline(sp, -0.05, 3.6, 5.6, 'ogee', 0.75)
        i = kit.window_outline(sp, 0.0, 2.6, 4.6, 'ogee', 0.75)
        _band_open(G, o, i, 0.3, 'kamen_svetly')
        kit.pinnacle(G, (sp - 2.0, 0.25), 0.18, 0.0, 6.4, 'kamen_svetly')
        kit.pinnacle(G, (sp + 2.0, 0.25), 0.18, 0.0, 6.4, 'kamen_svetly')
        G.pyramid(ngon((sp, 0.25), 0.2, 4, 45), 5.6, (sp, 7.0, 0.25), 'kamen_svetly')
    # přízemí: dvě okna vlevo
    for s in (2.0, 4.8):
        K.win(G, s, 1.2, 1.2, 2.0, m_trim='kamen_svetly')
    # renesanční okno 1. patra (trojdílné, s nápisem)
    sr = L * 0.42
    if G.lod == 0:
        wall_box(G, sr - 2.4, sr + 2.4, 6.3, 10.6, 0.0, 0.18, 'kamen_svetly')
        for k in (-1, 0, 1):
            G.poly([(sr + k * 1.45 - 0.55, 6.8, 0.22), (sr + k * 1.45 + 0.55, 6.8, 0.22), (sr + k * 1.45 + 0.55, 9.7, 0.22),
                    (sr + k * 1.45 - 0.55, 9.7, 0.22)], 'sklo')
        wall_box(G, sr - 2.0, sr + 2.0, 10.0, 10.45, 0.18, 0.22, 'socha_tmava', ends=False)   # nápisová páska
        wall_box(G, sr - 2.7, sr + 2.7, 10.6, 11.0, 0.0, 0.35, 'kamen_svetly')
    else:
        G.poly([(sr - 2.2, 6.8, 0.08), (sr + 2.2, 6.8, 0.08), (sr + 2.2, 9.7, 0.08), (sr - 2.2, 9.7, 0.08)], 'sklo')
    for s in (L * 0.12, L * 0.82):
        K.win(G, s, 7.2, 1.2, 2.6, m_trim='stuk', head='cornice')
    for y in (12.4, 17.0):
        for s in K.bays(L, 4, 0.4):
            K.win(G, s, y, 1.15, 2.4 if y < 15 else 2.1, m_trim='stuk')
    if G.lod == 0:
        K.band(G, L, 6.0, 0.3, 0.2, 'kamen_svetly')
    K.cornice_wall(G, L, 22.0, 0.7, 0.6, 'stuk')


def _band_open(G, o, i, n, m):
    oo = list(o) if kit.area2(o) > 0 else list(o)[::-1]
    ii = list(i) if kit.area2(i) > 0 else list(i)[::-1]
    if len(oo) == len(ii):
        kit._band(G, oo[1:] + oo[:1], ii[1:] + ii[:1], n, m, closed=False)


def facade_plain(G, L, m, eave, floors, bays_n, trim='stuk', heads=None, ground_arch=False):
    G.quad((0, 0, 0), (L, 0, 0), (L, eave, 0), (0, eave, 0), m, 4.0)
    fh = (eave - 1.0) / floors
    S = K.bays(L, bays_n, 0.4)
    for f in range(floors):
        y = 0.9 + f * fh + (0.6 if f else 0.3)
        h = min(2.6, fh * 0.58)
        for i, s in enumerate(S):
            if f == 0 and ground_arch:
                K.win(G, s, 0.0, 1.8, 3.2, 'round', m_glass='cerna' if i == len(S) // 2 else 'sklo', m_trim=trim, sill=False, mull=False)
            else:
                K.win(G, s, y, 1.15, h, m_trim=trim, head=(heads[f] if heads else None))
        if f and G.lod == 0:
            K.band(G, L, 0.9 + f * fh + 0.05, 0.25, 0.15, trim)
    K.cornice_wall(G, L, eave, 0.7, 0.6, trim)


def renesancni_stit(G, L, e, m):
    """Renesanční štít nad římsou do náměstí (podle fotek 01_front: stupňovité štíty s volutami a okénky)."""
    wall_box(G, 0.18 * L, 0.82 * L, e, e + 1.9, -0.3, 0.12, m)
    wall_box(G, 0.30 * L, 0.70 * L, e + 1.9, e + 3.5, -0.3, 0.12, m)
    G.poly([(0.38 * L, e + 3.5, 0.12), (0.62 * L, e + 3.5, 0.12), (0.5 * L, e + 4.8, 0.12)], m)
    G.poly([(0.62 * L, e + 3.5, -0.3), (0.38 * L, e + 3.5, -0.3), (0.5 * L, e + 4.8, -0.3)], m)
    for s_, y_ in ((0.18 * L, e + 1.9), (0.82 * L, e + 1.9), (0.30 * L, e + 3.5), (0.70 * L, e + 3.5)):
        G.sphere((s_, y_ + 0.25, 0.0), 0.25, 'kamen_svetly', seg=6, rings=3)       # kamenné koule na stupních
    for k in (-1, 1):                                                               # volutky
        kit._band(G, ngon((0.5 * L + k * 0.24 * L, e + 0.9), 0.75, 8), ngon((0.5 * L + k * 0.24 * L, e + 0.9), 0.5, 8), 0.16,
                'kamen_svetly')
    K.glass(G, rect(0.46 * L, e + 0.5, 0.54 * L, e + 1.6), 'sklo', 0.14)
    wall_box(G, 0.17 * L, 0.83 * L, e + 1.8, e + 2.0, -0.3, 0.25, 'kamen_svetly')


def sgrafito(G, L, e):
    """Psaníčková sgrafita (dům U Minuty a sousedé): vlys pod římsou a pás v přízemí."""
    for y0, y1 in ((e - 2.2, e - 0.5), (0.6, 3.4)):
        for row, y in enumerate(np.arange(y0, y1 - 0.35, 0.42)):
            for s_ in np.arange(0.3 + (row % 2) * 0.35, L - 0.3, 0.7):
                G.poly([(s_ - 0.28, y + 0.04, 0.04), (s_ + 0.28, y + 0.04, 0.04), (s_ + 0.28, y + 0.36, 0.04),
                        (s_ - 0.28, y + 0.36, 0.04)], 'g2_sgrafito')


def houses(G):
    with G.at(Frame.axis(HO, HDEG)):
        for name, u0, u1, eave, ridge, m, floors in HOUSES:
            G.part(name)
            L = u1 - u0
            with G.wall((u0, 0.0), (u1, 0.0), 0.0, inside=(u0 + L / 2, -5.0)), G.at(Frame.make((0, 0, 0.1 if name == 'dum_u_kohouta' else 0.0))):
                if name == 'dum_kriz':
                    facade_kriz(G, L, m)
                elif name == 'dum_volflin':
                    facade_volflin(G, L, m)
                elif name == 'dum_mikes':
                    facade_plain(G, L, m, eave, floors, 5, heads=[None, 'tri', 'cornice', 'cornice', None])
                else:
                    facade_plain(G, L, m, eave, floors, 3, heads=[None, 'cornice', None], ground_arch=True)
                if G.lod == 0 and name != 'dum_kriz':
                    renesancni_stit(G, L, eave, m)
                if G.lod == 0 and name == 'dum_mikes':
                    sgrafito(G, L, eave)
            # zadní a boční stěny (dvůr, štíty)
            if name != 'dum_u_kohouta':
                with G.wall((u1, -DEPTH), (u0, -DEPTH), 0.0, inside=(u0 + L / 2, -5.0)):
                    G.quad((0, 0, 0), (L, 0, 0), (L, eave, 0), (0, eave, 0), 'omitka_seda', 5.0)
                    kit.facade_grid(G, L, 0.6, floors, (eave - 1.2) / floors, win_w=1.1, win_h=1.6, spacing=3.1)
                for ua, ub in ((u0, u0), (u1, u1)):     # boční stěny (vidět nad nižším sousedem)
                    with G.wall((ua, -DEPTH) if ua == u0 else (ua, 0.0), (ua, 0.0) if ua == u0 else (ua, -DEPTH), 0.0,
                                inside=(u0 + L / 2, -5.0)):
                        G.quad((0, eave - 7.0, 0), (DEPTH, eave - 7.0, 0), (DEPTH, eave, 0), (0, eave, 0), 'omitka_seda')
            G.part(name + '_strecha')
            if name == 'dum_u_kohouta':
                continue
            kit.roof_gable(G, u0, u1, -DEPTH, 0.0, eave, ridge, m='tasky', overhang=0.45, courses=9, step=0.1,
                           m_gable='omitka_seda', m_ridge='tasky_tmave')
            # vikýře v přední ploše
            if G.lod == 0:
                nd = 2 if L < 14 else 3
                for s in K.bays(L, nd, 1.0):
                    vd = -2.2
                    y_at = eave + (ridge - eave) * (2.2 / (DEPTH / 2))
                    with G.wall((u0 + s - 1.0, vd), (u0 + s + 1.0, vd), 0.0, inside=(u0 + s, -10.0)):
                        kit.lucarne(G, 1.0, y_at - 0.4, 1.5, 1.6, 0.7, 2.4, m_roof='tasky', m_front='omitka_bila', m_win='sklo')


def west_block(G):
    """Západní konec komplexu (dům U Kohouta a zadní trakty k Malému náměstí): nižší blok s valbou."""
    G.part('zapadni_trakt')
    ring = [(-53.7, 18.4), (-56.7, 10.4), (-59.3, 3.8), (-61.5, -2.0), (-63.0, -10.1), (-60.3, -11.0), (-58.9, -6.4),
            (-57.8, -3.1), (-51.9, -4.8), (-50.5, -5.4), (-44.4, -7.4), (-41.2, 1.0), (-44.5, 14.9)]
    kit.house_block(G, ring, 0.0, 17.0, 21.6, m_wall='omitka_okr', m_roof='tasky', floors=4, roof_inset=5.0, win=False)
    if G.lod == 0:
        rp = kit.ring_pos(kit.simplify_ring(ring, 0.3))
        c = tuple(np.mean(np.asarray(rp), axis=0))
        for i in range(len(rp)):
            a, b = rp[i], rp[(i + 1) % len(rp)]
            L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
            if L < 4.0 or (abs(a[0] + 44.5) < 0.5 and abs(b[0] + 53.7) < 0.5) or (abs(b[0] + 44.5) < 0.5 and abs(a[0] + 53.7) < 0.5):
                continue
            with G.wall(a, b, 0.0, inside=c):
                kit.facade_grid(G, L, 0.4, 4, 4.0, win_w=1.1, win_h=1.8, spacing=3.0)


def build(G, ctx):
    tower(G)
    orloj_and_oriel(G)
    east_parts(G)
    north_wing(G)
    houses(G)
    west_block(G)
