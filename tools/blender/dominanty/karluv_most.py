"""Karlův most s Malostranskými a Staroměstskou mosteckou věží.

Rozměry a poloha: dnešní model (IPR Mosty 3D) a RÚIAN v tools/blender/dominanty/data/karluv_most.json.
Osy mostu: s od malostranské brány (s ≈ −4) ke Staroměstské věži (s ≈ 494), osa natočená o 20,3° (k jihu),
t napříč (+ = jih = proti proudu). Most není rovný: střednice t(s) je vyčtená z dnešního modelu (mírný oblouk
k jihu, až 7 m), šířka 10 m, mostovka ~19,8 m nad origin (klesá k Malé Straně a Kampě).
- 16 segmentových oblouků, 15 pilířů (2 na Kampě), ledolamy proti proudu, menší zaoblení po proudu.
- Parapety, římsa, 30 soch (zjednodušené siluety: světci, sousoší, bronzový sv. Jan Nepomucký s hvězdami,
  Kalvárie se zlatým nápisem), barokní lampy.
- Staroměstská mostecká věž (gotická, 47 m): průjezd, sochařská výzdoba na východním průčelí, ochoz, strmá
  břidlicová střecha s nárožními věžičkami. Malostranská mostecká věž (vyšší, gotická) a Juditina věž (nižší,
  románská) spojené branou s cimbuřím. Okolní domy podle RÚIAN.
"""
import math

import numpy as np

import kit
import kit_g1 as g1
from kit import Frame, ngon, rect

ID = 'karluv_most'
BUDGET = 60000
SOURCE = 'vlastní model (tools/blender/dominanty/karluv_most.py); poloha a výšky podle IPR Praha (Mosty 3D) a RÚIAN'
ATTRIBUTION = 'data base © IPR Praha, CC BY 4.0; vlastní model podle polohy a výšek'

AX = g1.Axes((-230.0, -80.0), 20.2657)
W = 10.0                           # šířka mostu (líc–líc)
PAR = 0.5                          # tloušťka parapetu
PAR_H = 1.1
# střednice t(s) a mostovka y(s) z dnešního modelu
CS = [-6, 30, 90, 150, 210, 270, 330, 390, 450, 470, 490]
CT = [-8.4, -3.6, 1.2, 5.4, 7.4, 5.3, 2.9, 0.6, 0.6, 0.9, 3.2]
DS = [-6, 20, 42, 58, 88, 150, 162, 470, 488]
DY = [13.6, 15.0, 15.1, 16.0, 17.8, 18.9, 19.8, 19.8, 18.9]
PIERS = [25.0, 58.0, 91.0, 126.0, 155.0, 187.0, 216.0, 246.0, 278.0, 308.0, 339.0, 371.0, 402.0, 432.0, 464.0]
PH = 4.0                           # polovina délky pilíře
S_WEST, S_EAST = -1.0, 488.6       # líc malostranské brány a staroměstské věže
M = 'g1_most_piskovec'
M_RING = 'g1_most_kamen'
M_DECK = 'g1_dlazba'
M_TOWER = 'g1_most_piskovec'
M_ROOF = 'g1_bridlice_tmava'

VIEWS = {
    'pohled_jih': dict(target=(40.0, 18.0, 25.0), az=165, el=9, dist=520, lens=40),       # od jihu (proti proudu, ledolamy)
    'stare_mesto': dict(target=(228.0, 35.0, 92.0), az=110, el=6, dist=95, lens=35),       # Staroměstská věž z Křižovnického nám.
    'mala_strana': dict(target=(-228.0, 32.0, -88.0), az=255, el=8, dist=110, lens=35),    # Malostranské věže z mostu
    'most_detail': dict(target=(60.0, 22.0, 30.0), az=185, el=6, dist=150, lens=50),       # sochy a oblouky zblízka
    'shora': dict(target=(0.0, 15.0, 0.0), az=200, el=40, dist=520, lens=40),
}
REFS = {
    # kamera podle místa pořízení fotky (camv: poloha kamery, směr pohledu, sklon, ohnisko)
    '00_side': dict(target=(-18.5, 23.2, -87.7), az=126.4, el=3.5, dist=300, lens=55),     # z ochozu Staroměstské věže k Malé Straně
    '01_side': dict(target=(8.1, 31.8, 60.2), az=132, el=-5.5, dist=300, lens=28),          # ze Smetanova nábřeží za soumraku
    '02_side': dict(target=(-108.2, 18.8, -60.7), az=115, el=0.5, dist=300, lens=75),         # z mostovky u Staroměstské věže na západ
    '03_front': dict(target=(117.2, 17.6, 481.3), az=153.7, el=-2.4, dist=300, lens=135),   # od jihu přes jez (Smetanovo nábř.)
    '04_aerial': dict(target=(272.2, 46.3, 115.7), az=290.9, el=-4.75, dist=300, lens=160),   # teleobjektiv (Žižkovská věž v pozadí)  # z mostu na Staroměstskou věž
}


def cT(s):
    return float(np.interp(s, CS, CT))


def dT(s):
    return (cT(s + 2.0) - cT(s - 2.0)) / 4.0


def yD(s):
    return float(np.interp(s, DS, DY))


def local(s):
    """Rámec v ose mostu v místě s (u podél mostu od s, v napříč k jihu)."""
    return Frame.dir_axis((s, cT(s)), (1.0, dT(s)))


def land(s):
    return s < 62.0


# ------------------------------------------------------------------------------------------------ oblouky a mostovka
def arc3(ua, ub, ys, yc, n):
    """Segmentový oblouk (u, y) přes (ua, ys), (střed, yc), (ub, ys)."""
    h = (ub - ua) / 2
    rise = yc - ys
    R = (h * h + rise * rise) / (2 * rise)
    cy = yc - R
    um = (ua + ub) / 2
    a0 = math.asin(min(1.0, h / R))
    pts = []
    for i in range(n + 1):
        a = -a0 + 2 * a0 * i / n
        pts.append((um + R * math.sin(a), cy + R * math.cos(a)))
    return pts, (um, cy), R


def arch_seg(G, s0, s1, h0, h1, base, ys):
    lod0 = G.lod == 0
    sm = (s0 + s1) / 2
    L = s1 - s0
    ua, ub = -L / 2 + h0, L / 2 - h1
    y0, y1, ym = yD(s0), yD(s1), yD(sm)
    yc = ym - 1.9
    n = 12 if lod0 else 4
    arc, cen, R = arc3(ua, ub, ys, yc, n)
    k = n // 2
    with G.at(local(sm)):
        for v in (-W / 2, W / 2):
            left = [(-L / 2, base), (ua, base)] + arc[:k + 1] + [(arc[k][0], ym + PAR_H), (-L / 2, y0 + PAR_H)]
            right = arc[k:] + [(ub, base), (L / 2, base), (L / 2, y1 + PAR_H), (arc[k][0], ym + PAR_H)]
            for poly in (left, right):
                G.poly_away([(p[0], p[1], v) for p in poly], M, (0.0, ym - 4, 0.0))
            if lod0:   # klenákový věnec (světlejší kámen)
                for i in range(n):
                    p, q = np.asarray(arc[i]), np.asarray(arc[i + 1])
                    dp = (p - np.asarray(cen)) / R
                    dq = (q - np.asarray(cen)) / R
                    P2, Q2 = p + dp * 1.1, q + dq * 1.1
                    vv = v + (0.09 if v > 0 else -0.09)
                    G.poly_away([(p[0], p[1], vv), (q[0], q[1], vv), (Q2[0], Q2[1], vv), (P2[0], P2[1], vv)], (M_RING, 0.97 + 0.06 * (i % 2)),
                                (0.0, ym - 4, 0.0))
                # římsa pod parapetem
                for (ua_, ub_, ya, yb) in ((-L / 2, 0.0, y0, ym), (0.0, L / 2, ym, y1)):
                    o = 0.35 if v > 0 else -0.35
                    G.poly_away([(ua_, ya - 0.05, v), (ub_, yb - 0.05, v), (ub_, yb - 0.05, v + o), (ua_, ya - 0.05, v + o)], M_RING,
                                (0, ym + 3, 0))
                    G.poly_away([(ua_, ya - 0.5, v + o), (ub_, yb - 0.5, v + o), (ub_, yb - 0.05, v + o), (ua_, ya - 0.05, v + o)], M_RING,
                                (0, ym, 0))
        # podhled klenby
        for i in range(n):
            p, q = arc[i], arc[i + 1]
            G.poly_away([(p[0], p[1], -W / 2), (q[0], q[1], -W / 2), (q[0], q[1], W / 2), (p[0], p[1], W / 2)], (M, 0.82),
                        (cen[0], cen[1] + R + 2.0, 0.0))
        # mostovka a parapety
        vi = W / 2 - PAR
        for (ua_, ub_, ya, yb) in ((-L / 2, 0.0, y0, ym), (0.0, L / 2, ym, y1)):
            G.poly_away([(ua_, ya, -vi), (ub_, yb, -vi), (ub_, yb, vi), (ua_, ya, vi)], M_DECK, (0, ym - 3, 0))
            for v, vo in ((-vi, -W / 2), (vi, W / 2)):
                G.poly_away([(ua_, ya, v), (ub_, yb, v), (ub_, yb + PAR_H, v), (ua_, ya + PAR_H, v)], M, (0, ym + 1, vo))
                G.poly_away([(ua_, ya + PAR_H, v), (ub_, yb + PAR_H, v), (ub_, yb + PAR_H, vo), (ua_, ya + PAR_H, vo)], M_RING,
                            (0, ym, 0))
        if lod0:   # dlažba: pás žulových kostek uprostřed (světlejší)
            for (ua_, ub_, ya, yb) in ((-L / 2, 0.0, y0, ym), (0.0, L / 2, ym, y1)):
                G.poly_away([(ua_, ya + 0.02, -1.6), (ub_, yb + 0.02, -1.6), (ub_, yb + 0.02, 1.6), (ua_, ya + 0.02, 1.6)],
                            ('zula', 0.92), (0, ym - 3, 0))


def pier(G, s, base, ys):
    lod0 = G.lod == 0
    wl = land(s)
    with G.at(local(s)):
        hv = W / 2 + 0.4
        G.prism(rect(-PH, -hv, PH, hv), base, ys + 0.3, M, top=False)
        if lod0:
            kit.cornice(G, rect(-PH, -hv, PH, hv), ys + 0.6, 0.5, 0.25, M_RING, steps=1)
        if wl:
            return
        # ledolam proti proudu (jih, +v) a menší zaoblení po proudu
        yi = ys - 1.2
        up = [(-PH, hv), (PH, hv), (0.0, hv + 7.0)]
        G.prism(up, base, yi, M, top=False)
        G.pyramid(up, yi, (0.0, ys + 0.3, hv), M_RING)
        dn = [(PH, -hv), (-PH, -hv), (-PH * 0.6, -hv - 2.4), (PH * 0.6, -hv - 2.4)]
        G.prism(dn, base, yi, M, top=False)
        G.frustum(dn, yi, [(PH * 0.8, -hv), (-PH * 0.8, -hv), (-PH * 0.4, -hv - 0.3), (PH * 0.4, -hv - 0.3)], ys + 0.2, M_RING, top=False)


# ------------------------------------------------------------------------------------------------ sochy a lampy
# 15 dvojic soch nad pilíři (od Malé Strany): druh na severní (−v) a jižní (+v) straně
STATUES = [('skupina', 'jeden'), ('jeden', 'skupina'), ('skupina', 'jeden'), ('jeden', 'skupina'), ('skupina', 'skupina'),
           ('jeden', 'jeden'), ('skupina', 'jeden'), ('nepomucky', 'skupina'), ('jeden', 'jeden'), ('skupina', 'jeden'),
           ('jeden', 'skupina'), ('kalvarie', 'jeden'), ('jeden', 'skupina'), ('skupina', 'jeden'), ('jeden', 'skupina')]


def statues(G):
    lod0 = G.lod == 0
    G.part('sochy')
    for i, s in enumerate(PIERS):
        y = yD(s)
        with G.at(local(s)):
            for side, kind in ((-1, STATUES[i][0]), (1, STATUES[i][1])):
                v = side * (W / 2 - 0.55)
                f = (0, -side)                  # tvář k mostovce
                yb = y + 3.7
                if not lod0:              # lod1: podstavec a socha jako dva komolé hranoly
                    G.frustum(rect(-1.2, v - 0.8, 1.2, v + 0.8), y, rect(-1.05, v - 0.7, 1.05, v + 0.7), yb, M_RING, top=False)
                    G.frustum(rect(-0.8, v - 0.55, 0.8, v + 0.55), yb, rect(-0.3, v - 0.25, 0.3, v + 0.25),
                              yb + (4.0 if kind != 'kalvarie' else 4.6), 'socha_tmava', top=True)
                    continue
                G.box((0.0, y, v), (2.6, 1.2, 1.7), M)
                G.box((0.0, y + 1.2, v), (2.1, 2.2, 1.4), M_RING)
                G.box((0.0, y + 3.4, v), (2.4, 0.3, 1.6), M_RING)
                if kind == 'jeden':
                    kit.statue(G, (0.0, v), yb, 4.0, 'socha_tmava', halo=0.0, facing=f)
                    G.box((0.0, yb, v), (1.3, 1.2, 1.0), 'socha_tmava')
                elif kind == 'skupina':      # sousoší: hlavní postava, vedlejší postava, skála/oblaka
                    G.lathe((0.0, v), [(1.15, yb), (0.9, yb + 1.4), (0.45, yb + 2.2), (0.0, yb + 2.5)], 'socha_tmava', seg=6)
                    kit.statue(G, (-0.4, v), yb + 0.4, 4.2, 'socha_tmava', facing=f)
                    kit.statue(G, (0.6, v + side * 0.1), yb + 0.2, 3.0, 'socha_tmava', facing=f)
                elif kind == 'nepomucky':      # bronz, svatozář s pěti hvězdami
                    kit.statue(G, (0.0, v), yb, 3.8, 'bronz', halo=0.6, facing=f)
                else:                          # Kalvárie: kříž se zlatým Kristem a nápisem
                    G.box((0.0, yb, v), (0.25, 4.6, 0.25), 'socha_tmava')
                    G.box((0.0, yb + 3.2, v), (2.2, 0.22, 0.22), 'socha_tmava')
                    G.box((0.0, yb + 1.6, v - side * 0.16), (0.35, 1.9, 0.14), 'zlato')
                    G.box((0.0, yb + 3.0, v - side * 0.16), (1.7, 0.3, 0.12), 'zlato')
                    G.box((0.0, yb + 3.9, v - side * 0.2), (2.8, 0.5, 0.08), 'zlato')
                    for dx in (-0.9, 0.9):
                        kit.statue(G, (dx, v), yb, 2.4, 'bronz', facing=f)
    if not lod0:
        return
    G.part('lampy')
    stops = [S_WEST] + PIERS + [S_EAST]
    for i in range(len(stops) - 1):
        s = (stops[i] + stops[i + 1]) / 2
        y = yD(s) + PAR_H
        with G.at(local(s)):
            for side in (-1, 1):
                v = side * (W / 2 - 0.25)
                G.box((0.0, y, v), (0.3, 0.4, 0.3), 'ram')
                G.rod((0.0, y + 0.4, v), (0.0, y + 3.3, v), 0.07, 'ram', seg=4)
                G.box((0.0, y + 3.3, v), (0.45, 0.6, 0.45), 'sklo')
                G.pyramid(ngon((0.0, v), 0.34, 4, 45), y + 3.9, (0.0, y + 4.3, v), 'ram')


# ------------------------------------------------------------------------------------------------ věže
def tower_roof(G, u0, v0, u1, v1, y0, ridge, tip, m=M_ROOF, turrets=True, mid=True, ridge_k=0.18, finials=False, tur_h=9.5):
    """Gotická mostecká střecha: ochoz s krakorci a cimbuřím, strmá valba s krátkým hřebenem, nárožní věžičky."""
    lod0 = G.lod == 0
    ring = rect(u0, v0, u1, v1)
    kit.cornice(G, ring, y0 + 0.4, 1.0, 0.7, 'g1_most_kamen', steps=3 if lod0 else 1)
    # cimbuří ochozu
    if lod0:
        rp = kit.ring_pos(rect(u0 - 0.7, v0 - 0.7, u1 + 0.7, v1 + 0.7))
        c = ((u0 + u1) / 2, (v0 + v1) / 2)
        for i in range(4):
            a, b = rp[i], rp[(i + 1) % 4]
            L = g1.dist(a, b)
            with G.wall(a, b, 0.0, inside=c):
                kit.wall_box(G, 0, L, y0 + 0.4, y0 + 1.3, -0.4, 0.0, 'g1_most_kamen')
                n = int(L / 1.4)
                for k in range(n):
                    s = (k + 0.5) * L / n
                    kit.wall_box(G, s - 0.35, s + 0.35, y0 + 1.3, y0 + 2.0, -0.4, 0.0, 'g1_most_kamen')
    # střecha: valba z obdélníku do krátkého hřebene podél u
    c = ((u0 + u1) / 2, (v0 + v1) / 2)
    if finials:     # Staroměstská věž: krátký hřeben napříč mostem, na koncích dvě štíhlé makovice (foto 04_aerial)
        du = (v1 - v0) * ridge_k
        with G.at(Frame.make((0, 0, 0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))):
            kit.roof_gable(G, v0 + 1.3, v1 - 1.3, -u1 + 1.3, -u0 + 1.3, y0 + 0.5, ridge, m, overhang=0.0,
                           courses=12 if lod0 else 1, sub=6.0, hip0=(v1 - v0) / 2 - 0.8 - du, hip1=(v1 - v0) / 2 - 0.8 - du)
        for pv in (c[1] - du, c[1] + du):
            G.rod((c[0], ridge - 0.2, pv), (c[0], tip, pv), 0.12, 'plech_tmavy', seg=4)
            G.sphere((c[0], tip - 1.4, pv), 0.4, 'zlato', seg=6, rings=3)
            G.sphere((c[0], tip + 0.15, pv), 0.22, 'zlato', seg=6, rings=3)
    else:
        du = (u1 - u0) * ridge_k
        with G.at(Frame.make((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            kit.roof_gable(G, u0 + 0.5, u1 - 0.5, v0 + 0.5, v1 - 0.5, y0 + 0.5, ridge, m, overhang=0.0,
                           courses=12 if lod0 else 1, sub=6.0, hip0=(u1 - u0) / 2 - du, hip1=(u1 - u0) / 2 - du)
    if not finials:
        kit.spire(G, c, 0.6, ridge - 0.3, tip, m, seg=8, ball=0.3, cross=0.0)
        if lod0:
            G.sphere((c[0], tip + 0.2, c[1]), 0.25, 'zlato', seg=6, rings=3)
    if turrets:
        for (pu, pv) in ((u0 + 0.4, v0 + 0.4), (u1 - 0.4, v0 + 0.4), (u0 + 0.4, v1 - 0.4), (u1 - 0.4, v1 - 0.4)):
            kit.turret(G, (pu, pv), 0.85, y0 + 0.4, y0 + 4.2, y0 + tur_h, seg=8, m='g1_most_kamen', m_roof=m, windows=2, corbel=1.0,
                       ball=0.18, spike=0.5)
    if mid and lod0:   # vikýřky ve středech valeb
        for (pu, pv, d) in ((c[0], v0 + 1.6, (0, -1)), (c[0], v1 - 1.6, (0, 1))):
            a, b = (pu - 0.7, pv), (pu + 0.7, pv)
            with G.wall(a, b, 0.0, inside=(c[0], c[1])):
                kit.lucarne(G, 0.7, y0 + 3.5, 1.1, 1.4, 0.9, 1.8)


def old_town_tower(G):
    lod0 = G.lod == 0
    G.part('vez_staromestska')
    c = (231.8, 93.6)
    F = Frame.axis(c, 23.3)
    foot, deck, y0 = 11.6, 18.9, 38.6   # ochoz níž, střecha strmější a vyšší (foto 04_aerial: střecha ≈ výška těla nad mostovkou)
    hu, hv = 5.45, 5.5
    with G.at(F):
        rp = kit.ring_pos(rect(-hu, -hv, hu, hv))
        for i in range(4):
            a, b = rp[i], rp[(i + 1) % 4]
            L = g1.dist(a, b)
            east = abs(a[0] - hu) < 0.01 and abs(b[0] - hu) < 0.01
            west = abs(a[0] + hu) < 0.01 and abs(b[0] + hu) < 0.01
            with G.wall(a, b, 0.0, inside=(0, 0)):
                if east or west:
                    o = kit.window_outline(L / 2, deck, 5.6, 8.0, 'pointed', 0.8)
                    G.wall_with_openings(L, foot - 1.0, y0, [o], M_TOWER, sub=4.0)
                    G.reveal(o, 0.0, -2 * hu, M_TOWER)
                    if lod0:
                        kit._band(G, kit.shrink_sy(o, -0.5), o, 0.2, 'g1_most_kamen', side=True)
                        # gotická výzdoba po stranách průjezdu: slepé kružby ve dvou patrech, fiály
                        for s_ in (1.3, L - 1.3):
                            kit.blind_window(G, s_, deck + 0.8, 1.3, 6.6, mullions=1, m_frame='g1_most_kamen')
                            kit.blind_window(G, s_, deck + 8.2, 1.3, 3.2, mullions=1, m_frame='g1_most_kamen')
                            kit.wall_box(G, s_ - 0.25, s_ + 0.25, deck, 27.4, 0.0, 0.25, 'g1_most_kamen')
                else:
                    G.quad((0, foot - 1.0, 0), (L, foot - 1.0, 0), (L, y0, 0), (0, y0, 0), M_TOWER, sub=4.0)
                    for s_ in (L * 0.3, L * 0.7):
                        kit.blind_window(G, s_, 21.0, 1.4, 5.0, mullions=1, m_frame='g1_most_kamen')
                if lod0:
                    kit.band_wall(G, L, 27.6, 0.45, 0.3, 'g1_most_kamen')
                    kit.band_wall(G, L, 33.4, 0.45, 0.3, 'g1_most_kamen')
                # výzdoba: slepé kružby v horních patrech na všech stranách
                for s_ in (L * 0.3, L * 0.7):
                    kit.blind_window(G, s_, 34.0, 1.6, 3.8, mullions=1)
                if east and lod0:
                    # sochařská výzdoba: erby, sv. Vít, Karel IV., Václav IV., nad nimi sv. Vojtěch a Zikmund
                    for k, col in enumerate(('g1_mozaika_cervena', 'stuk', 'g1_mozaika_modra', 'zlato', 'g1_mozaika_cervena',
                                             'stuk', 'g1_mozaika_modra', 'zlato', 'g1_mozaika_cervena')):
                        s_ = 0.9 + k * (L - 1.8) / 8
                        G.poly_away([(s_ - 0.4, 27.0, 0.1), (s_ + 0.4, 27.0, 0.1), (s_ + 0.4, 26.2, 0.1), (s_, 25.7, 0.1),
                                     (s_ - 0.4, 26.2, 0.1)], col, (s_, 26.6, -1.0))
                    kit.wall_box(G, 1.0, L - 1.0, 28.9, 29.2, 0.0, 0.7, 'g1_most_kamen')
                    for s_ in (L / 2 - 2.6, L / 2, L / 2 + 2.6):
                        G.poly([(s_ - 0.8, 29.2, 0.05), (s_ + 0.8, 29.2, 0.05), (s_ + 0.8, 31.9, 0.05), (s_, 32.7, 0.05),
                                (s_ - 0.8, 31.9, 0.05)], 'cerna')
                        kit.statue(G, (s_, 0.35), 29.2, 2.6, 'socha_tmava', facing=(0, 1))
                    for s_ in (L / 2 - 1.5, L / 2 + 1.5):
                        kit.statue(G, (s_, 0.3), 33.7, 2.2, 'socha_tmava', facing=(0, 1))
                    with G.at(Frame.make((L / 2 - 3.6, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                        kit.gable(G, 7.2, deck + 7.1, 3.0, 0.0, 0.4, 'g1_most_kamen', 'tri', m_trim='g1_most_kamen', pinnacles=True)
        # nárožní lizény
        for i in range(4):
            a, b = rp[i], rp[(i + 1) % 4]
            L = g1.dist(a, b)
            with G.wall(a, b, 0.0, inside=(0, 0)):
                for s_ in (0.45, L - 0.45):
                    kit.wall_box(G, s_ - 0.45, s_ + 0.45, foot - 1, y0 - 0.5, 0.0, 0.35, M_TOWER, bottom=False)
        tower_roof(G, -hu, -hv, hu, hv, y0, 54.6, 58.0, m='g1_bridlice_tmava', finials=True, ridge_k=0.2, tur_h=13.0)


def lesser_towers(G, ctx):
    lod0 = G.lod == 0
    # Malostranská mostecká věž (vyšší, gotická)
    G.part('vez_malostranska')
    c = (-229.7, -97.6)
    foot, deck, y0 = 13.5, 14.2, 41.5
    hu, hv = 5.0, 5.2
    with G.at(Frame.axis(c, 10.0)):
        rp = kit.ring_pos(rect(-hu, -hv, hu, hv))
        for i in range(4):
            a, b = rp[i], rp[(i + 1) % 4]
            L = g1.dist(a, b)
            south = abs(a[1] - hv) < 0.01 and abs(b[1] - hv) < 0.01
            with G.wall(a, b, 0.0, inside=(0, 0)):
                G.quad((0, foot - 1.0, 0), (L, foot - 1.0, 0), (L, y0, 0), (0, y0, 0), M_TOWER, sub=4.0)
                if lod0:
                    kit.band_wall(G, L, 24.0, 0.4, 0.3, 'g1_most_kamen')
                    kit.band_wall(G, L, 30.2, 0.4, 0.3, 'g1_most_kamen')
                    kit.band_wall(G, L, 36.6, 0.4, 0.3, 'g1_most_kamen')
                # slepé kružby (bílé, jako dnes na věži) ve dvou patrech, okénka
                for s_ in (L * 0.27, L * 0.5, L * 0.73):
                    kit.blind_window(G, s_, 31.0, 1.2, 5.0, mullions=0, m_frame='stuk')
                    kit.blind_window(G, s_, 37.4, 1.0, 3.0, mullions=0, m_frame='stuk')
                if not south:
                    kit.rect_window(G, L / 2, 27.0, 0.9, 1.6, depth=0.15, m_trim='g1_most_kamen')
                    kit.rect_window(G, L / 2, 18.0, 0.9, 1.6, depth=0.15, m_trim='g1_most_kamen')
            with G.wall(a, b, 0.0, inside=(0, 0)):
                for s_ in (0.4, L - 0.4):
                    kit.wall_box(G, s_ - 0.4, s_ + 0.4, foot - 1, y0 - 0.5, 0.0, 0.3, M_TOWER, bottom=False)
        tower_roof(G, -hu, -hv, hu, hv, y0, 53.0, 57.6, ridge_k=0.02, tur_h=10.5)
    # Juditina věž (románská, nižší, valbová střecha s taškami)
    G.part('vez_juditina')
    ring = [(-235.35, -85.55), (-228.5, -84.4), (-227.05, -84.75), (-228.35, -73.25), (-237.8, -74.35), (-236.75, -86.35)]
    ring = kit.ring_pos(ring)
    cj = tuple(np.mean(np.asarray(ring), 0))
    yj = 31.5
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        L = g1.dist(a, b)
        with G.wall(a, b, 0.0, inside=cj):
            G.quad((0, 11.3, 0), (L, 11.3, 0), (L, yj, 0), (0, yj, 0), M_TOWER, sub=4.0)
            if L > 5:
                for y in (18.0, 23.5, 28.0):
                    kit.rect_window(G, L / 2, y, 0.8, 1.4, depth=0.12, m_trim='g1_most_kamen', sill=lod0)
                if lod0:
                    kit.blind_window(G, L * 0.25, 25.0, 1.0, 2.2, kind='round', mullions=0)
                    kit.blind_window(G, L * 0.75, 25.0, 1.0, 2.2, kind='round', mullions=0)
    if lod0:
        kit.cornice(G, ring, yj + 0.3, 0.6, 0.4, 'g1_most_kamen', steps=1)
    g1.field_roof(G, [ring], yj + 0.3, 10.0, ('bridlice', 1.1), inset=4.8)   # strmá valba, tmavá (foto 00_side, 02_side)
    # brána mezi věžemi (průjezd, cimbuří)
    G.part('brana')
    with G.at(Frame.axis((-230.6, -88.8), 10.0)):
        hu2, hv2 = 3.6, 3.0
        rp = kit.ring_pos(rect(-hu2, -hv2, hu2, hv2))
        for i in range(4):
            a, b = rp[i], rp[(i + 1) % 4]
            L = g1.dist(a, b)
            ew = abs(a[0] - b[0]) < 0.01
            with G.wall(a, b, 0.0, inside=(0, 0)):
                if ew:
                    o = kit.window_outline(L / 2, 13.3, 4.4, 7.0, 'round')
                    G.wall_with_openings(L, 12.0, 22.0, [o], M_TOWER, sub=3.0)
                    G.reveal(o, 0.0, -2 * hu2, M_TOWER)
                    if lod0:
                        for k in range(int(L / 1.2)):
                            s_ = (k + 0.5) * L / int(L / 1.2)
                            kit.wall_box(G, s_ - 0.3, s_ + 0.3, 22.0, 22.9, -0.5, 0.0, M_TOWER)
                        kit._band(G, kit.shrink_sy(o, -0.45), o, 0.15, 'g1_most_kamen', side=True)
                        G.poly_away([(L / 2 - 0.6, 19.6, 0.12), (L / 2 + 0.6, 19.6, 0.12), (L / 2 + 0.6, 18.6, 0.12),
                                     (L / 2, 18.0, 0.12), (L / 2 - 0.6, 18.6, 0.12)], 'g1_mozaika_cervena', (L / 2, 19, -1))
                else:
                    G.quad((0, 12.0, 0), (L, 12.0, 0), (L, 22.0, 0), (0, 22.0, 0), M_TOWER)
        G.poly([(p[0], 22.0, p[1]) for p in rp[::-1]], 'g1_dlazba')
    # navazující domy (RÚIAN)
    G.part('domy')
    cols = ['omitka_okr', 'omitka_ruzova', 'omitka_zluta', 'omitka_bila', 'omitka_seda', 'omitka']
    skip = {30714851, 43633421, 46669388}
    for k, r in enumerate((ctx.get('data') or {}).get('ruian', [])):
        if r['kod'] in skip:
            continue
        foot = r['foot']
        org = ctx['data']['origin'][1]
        eave = r['eave'] - org if r['eave'] > 100 else foot + r['eave']
        ridge = r['ridge'] - org if r['ridge'] > 100 else foot + r['ridge']
        ring = kit.ring_pos(r['rings'][0])
        kit.house_block(G, ring, foot - 1.0, eave, max(ridge, eave + 0.6), m_wall=cols[k % len(cols)], m_roof='tasky',
                        win=lod0, simplify=0.5, roof_inset=min(5.0, max(1.0, (ridge - eave) * 1.2)))


# ------------------------------------------------------------------------------------------------ build
def build(G, ctx):
    with G.at(AX.frame()):
        G.part('most_oblouky')
        stops = [(S_WEST, 0.0)] + [(s, PH) for s in PIERS] + [(S_EAST, 0.0)]
        for i in range(len(stops) - 1):
            (s0, h0), (s1, h1) = stops[i], stops[i + 1]
            sm = (s0 + s1) / 2
            if land(sm):
                base, ys = 3.0, 11.0
            else:
                base, ys = 0.0, 9.4
            arch_seg(G, s0, s1, h0, h1, base, ys)
        G.part('most_pilire')
        for s in PIERS:
            if land(s):
                pier(G, s, 3.0, 11.0)
            else:
                pier(G, s, 0.0, 9.4)
        statues(G)
    old_town_tower(G)
    lesser_towers(G, ctx)
