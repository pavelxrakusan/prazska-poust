"""Kostel sv. Mikuláše na Staroměstském náměstí (vlastní model, G2; K. I. Dientzenhofer 1735).

Barokní kostel s bílou fasádou do náměstí (boční jižní průčelí): dvě nárožní věže se zvonovými střechami,
lucernami a cibulemi, střední rizalit s portálem, sloupy, sochami (A. Braun) a volutovým štítem, obří pilastry.
Uprostřed osmiboký tambur s okny, měděná kopule s lucernou a cibulí. Loď s valbovou střechou z pálených tašek,
na východě zaoblený presbytář. Na severu navazující obytný blok (nahrazuje budovy RÚIAN pod dnešním modelem).
"""
import math

import numpy as np

import kit
import kit_g2 as K
from kit import Frame, ngon, rect, wall_box

SOURCE = 'vlastní model (tools/blender/dominanty/mikulas_so.py); půdorys a výšky podle IPR Praha a OpenStreetMap'
ATTRIBUTION = 'data base © IPR Praha; © přispěvatelé OpenStreetMap'
BUDGET = 30000

O = (-2.9, 0.9)
DEG = -3.4
U0, U1, V0, V1 = -18.2, 18.0, -12.4, 13.0       # loď (rámec): západ, východ (bez apsidy), sever, jih
EAVE = 17.6
WALL = 'omitka_bila'
TRIM = 'stuk'
TOWERS = [(-12.4, 8.4), (12.4, 7.0)]            # středy věží v rámci
TH = 4.2                                        # polovina strany věže
DOME = (0.2, -1.3)

VIEWS = {
    'namesti': dict(target=(-2, 22, 6), az=165, el=10, dist=85, lens=40),
    'jz': dict(target=(-2, 22, 0), az=220, el=16, dist=95, lens=40),
    'vez': dict(target=(-15, 36, 9), az=190, el=12, dist=40, lens=50),
    'sv_shora': dict(target=(0, 18, -8), az=40, el=35, dist=110, lens=40),
    'jih_300': dict(target=(0, 25, 0), az=175, el=8, dist=300, lens=85),
}
REFS = {}


def south_facade(G, L):
    """Jižní průčelí mezi věžemi: obří pilastry, okna, střední rizalit s portálem, sloupy a štítem."""
    G.quad((0, -0.5, 0), (L, -0.5, 0), (L, EAVE, 0), (0, EAVE, 0), WALL, 4.0)
    c = L / 2
    S = [c - 6.0, c + 6.0]
    for s in S:
        K.win(G, s, 2.5, 1.8, 3.6, 'segment', m_trim=TRIM, frame=0.25, head='seg', head_rise=0.5)
        K.win(G, s, 9.6, 2.0, 5.2, 'round', m_trim=TRIM, frame=0.3)
    K.pilaster_row(G, [c - 8.6, c - 3.4, c + 3.4, c + 8.6], 0.0, EAVE - 1.4, w=1.0, d=0.35, m=TRIM)
    # střední rizalit
    wall_box(G, c - 3.3, c + 3.3, -0.5, EAVE + 4.5, 0.0, 0.8, WALL)
    K.win(G, c, 0.0, 2.6, 4.8, 'round', m_glass='drevo', m_trim='kamen_svetly', frame=0.35, sill=False, mull=False, d=0.95)
    K.win(G, c, 8.6, 2.2, 5.0, 'round', m_trim=TRIM, frame=0.3, d=0.95)
    if G.lod == 0:
        with G.at(Frame.make((0, 0, 0.8))):
            for s in (c - 2.5, c + 2.5):
                K.column_free(G, (s, 0.55), 0.38, 0.0, 6.4, 'kamen_svetly', seg=8)
            wall_box(G, c - 3.1, c + 3.1, 6.4, 7.2, 0.0, 1.1, 'kamen_svetly')
            # sochy na kladí portálu a v nikách
            for s in (c - 2.5, c + 2.5):
                K.figure(G, (s, 0.6), 7.2, 2.2, 'socha', facing=(0, 1), arms_up=s > c)
        with G.at(Frame.make((c - 3.3, 0, 0.8))):
            kit.gable(G, 6.6, EAVE - 0.4, 4.8, n0=-0.6, n1=0.3, m=WALL, kind='curved', m_trim=TRIM)
            K.glass(G, ngon((3.3, EAVE + 1.6), 0.9, 8), 'sklo', 0.35)
            K.figure(G, (3.3, -0.2), EAVE + 4.4, 2.0, 'socha', facing=(0, 1))
        K.cornice_wall(G, L, EAVE, 1.0, 0.9, TRIM)
        for s in (c - 8.6, c + 8.6):
            K.vase(G, (s, 0.2), EAVE, 1.6, TRIM)


def side(G, L, kind):
    G.quad((0, -0.5, 0), (L, -0.5, 0), (L, EAVE, 0), (0, EAVE, 0), WALL, 4.0)
    if L > 3.5:
        n = max(1, int(L / 5.0))
        S = K.bays(L, n, 1.0 if L > 6 else 0.3)
        for s in S:
            K.win(G, s, 9.0, 2.0, 5.4, 'round', m_trim=TRIM, frame=0.28)
            if kind == 'west':
                K.win(G, s, 2.6, 1.6, 3.2, 'segment', m_trim=TRIM, frame=0.2)
        K.pilaster_row(G, [0.5, L - 0.5] + [(S[i] + S[i + 1]) / 2 for i in range(len(S) - 1)], 0.0, EAVE - 1.4, w=0.9,
                       d=0.3, m=TRIM)
    if G.lod == 0:
        K.cornice_wall(G, L, EAVE, 1.0, 0.9, TRIM)


def tower(G, c):
    """Věž: hranol s pilastry a okny, nad římsou zvonové patro, zvonová střecha, lucerna, cibule, kříž."""
    h = TH
    r = rect(c[0] - h, c[1] - h, c[0] + h, c[1] + h)
    y1 = 28.0
    for a, b, ins, nm in K.faces_of_rect(c[0] - h, c[1] - h, c[0] + h, c[1] + h):
        with G.wall(a, b, 0.0, inside=ins):
            L = 2 * h
            G.quad((0, -0.5, 0), (L, -0.5, 0), (L, y1, 0), (0, y1, 0), WALL, 4.0)
            if nm in ('vychod', 'zapad', 'sever') and abs(c[0]) < 5:
                continue
            K.win(G, L / 2, 20.6, 1.8, 4.6, 'round', m_glass='cerna', m_trim=TRIM, frame=0.3)
            if nm == 'jih':
                K.win(G, L / 2, 9.5, 1.6, 3.6, 'round', m_trim=TRIM, frame=0.25)
                K.glass(G, ngon((L / 2, 15.6), 0.8, 10), 'ciselnik', 0.06)
            if G.lod == 0:
                K.pilaster_row(G, [0.35, L - 0.35], 0.0, EAVE - 1.2, w=0.7, d=0.3, m=TRIM)
                K.pilaster_row(G, [0.35, L - 0.35], EAVE + 0.4, y1 - 1.0, w=0.7, d=0.3, m=TRIM)
                K.cornice_wall(G, L, y1, 0.9, 0.7, TRIM)
                K.band(G, L, EAVE + 0.3, 0.6, 0.5, TRIM)
    # zvonová střecha (konkávně-konvexní), lucerna, cibule
    k2 = math.sqrt(2.0)
    prof = [((h + 0.35) * k2, y1), (h * 0.96 * k2, y1 + 1.0), (h * 0.8 * k2, y1 + 2.1), (h * 0.55 * k2, y1 + 3.3),
            (h * 0.34 * k2, y1 + 4.2)]
    G.poly([(p[0], y1 - 0.05, p[1]) for p in r[::-1]], 'plech_tmavy')
    G.lathe(c, prof, 'med', seg=4, rot=45.0, cap=True)
    seg = 8 if G.lod == 0 else 4
    yl = prof[-1][1]
    G.prism(ngon(c, h * 0.34, seg, 22.5), yl, yl + 3.4, WALL, top=False)
    if G.lod == 0:
        ring = ngon(c, h * 0.345, seg, 22.5)
        for i in range(seg):
            p, q = np.asarray(ring[i]), np.asarray(ring[(i + 1) % seg])
            with G.at(Frame.wall(tuple(p), tuple(q), 0.0, out=c)):
                Lq = float(np.hypot(*(q - p)))
                K.glass(G, kit.arch_pts(Lq * 0.5, yl + 2.4, 'round', 1, n=2, y0=yl + 0.8, s0=Lq / 2), 'cerna', 0.02)
    kit.onion(G, c, h * 0.42, yl + 3.4, 4.6, m='med', seg=10 if G.lod == 0 else 6, ball=0.3)
    yt = yl + 3.4 + 4.6 + 0.6
    G.prism(ngon(c, 0.15, 4), yt, yt + 0.9, 'med', top=True)
    kit.onion(G, c, 0.35, yt + 0.9, 1.1, m='med', seg=6, ball=0.2)
    if G.lod == 0:
        G.box((c[0], yt + 2.2, c[1]), (0.12, 1.6, 0.12), 'zlato')
        G.box((c[0], yt + 3.2, c[1]), (0.8, 0.12, 0.12), 'zlato')


def dome(G):
    c = DOME
    R = 7.4
    seg = 8
    y0, y1 = EAVE - 1.0, 30.8
    ring = ngon(c, R, seg, 22.5)
    G.prism(ring, y0, y1, WALL, top=False)
    if G.lod == 0:
        rr = ngon(c, R + 0.02, seg, 22.5)
        for i in range(seg):
            p, q = np.asarray(rr[i]), np.asarray(rr[(i + 1) % seg])
            with G.at(Frame.wall(tuple(p), tuple(q), 0.0, out=c)):
                L = float(np.hypot(*(q - p)))
                K.win(G, L / 2, y0 + 6.4, 1.8, 4.6, 'round', m_trim=TRIM, frame=0.25)
                K.pilaster_row(G, [0.3, L - 0.3], y0 + 4.0, y1 - 0.8, w=0.6, d=0.3, m=TRIM, base=False)
        kit.cornice(G, ring, y1 + 0.5, 0.8, 0.7, TRIM, steps=2)
    # kopule (osmiboká, mírně zvoncová) a lucerna s cibulí
    prof = [(R + 0.4, y1 + 0.5), (R * 0.95, y1 + 2.0), (R * 0.82, y1 + 3.6), (R * 0.6, y1 + 5.0), (R * 0.32, y1 + 6.0),
            (R * 0.2, y1 + 6.3)]
    if G.lod >= 1:
        prof = [prof[0], prof[2], prof[4], prof[5]]
    G.lathe(c, prof, 'med', seg=seg, rot=22.5, cap=True)
    if G.lod == 0:
        for i in range(seg):                 # žebra na hranách kopule
            a = math.radians(22.5 + 45 * i)
            for j in range(len(prof) - 1):
                p = (c[0] + math.cos(a) * prof[j][0], prof[j][1], c[1] + math.sin(a) * prof[j][0])
                q = (c[0] + math.cos(a) * prof[j + 1][0], prof[j + 1][1], c[1] + math.sin(a) * prof[j + 1][0])
                G.rod(p, q, 0.18, 'g2_med_svetla', seg=4)
    yl = prof[-1][1]
    G.prism(ngon(c, 1.4, 8, 22.5), yl, yl + 3.2, WALL, top=False)
    if G.lod == 0:
        rl = ngon(c, 1.42, 8, 22.5)
        for i in range(8):
            p, q = np.asarray(rl[i]), np.asarray(rl[(i + 1) % 8])
            with G.at(Frame.wall(tuple(p), tuple(q), 0.0, out=c)):
                Lq = float(np.hypot(*(q - p)))
                K.glass(G, kit.arch_pts(Lq * 0.55, yl + 2.2, 'round', 1, n=2, y0=yl + 0.6, s0=Lq / 2), 'sklo', 0.02)
    kit.onion(G, c, 1.6, yl + 3.2, 4.0, m='med', seg=10 if G.lod == 0 else 6, ball=0.3)
    yt = yl + 3.2 + 4.0 + 0.6
    if G.lod == 0:
        G.box((c[0], yt, c[1]), (0.14, 1.9, 0.14), 'zlato')
        G.box((c[0], yt + 1.2, c[1]), (0.9, 0.14, 0.14), 'zlato')


def church(G):
    with G.at(Frame.axis(O, DEG)):
        G.part('jizni_pruceli')
        # jih mezi věžemi
        s0, s1 = TOWERS[0][0] + TH, TOWERS[1][0] - TH
        with G.wall((s0, V1), (s1, V1), 0.0, inside=(0.0, 0.0)):
            south_facade(G, s1 - s0)
        G.part('lod')
        for (a, b, kind) in (((U0, V1), (TOWERS[0][0] - TH, V1), 'west'), ((U1, V0), (U0, V0), 'north'),
                             ((U0, V0), (U0, V1), 'west'), ((TOWERS[1][0] + TH, V1), (U1, V1), 'west')):
            with G.wall(a, b, 0.0, inside=(0.0, 0.0)):
                side(G, math.hypot(b[0] - a[0], b[1] - a[1]), kind)
        # presbytář: půlosmiúhelník na východě
        apse = [(U1, V0 + 1.0)] + [(U1 + 4.8 * math.cos(a), 0.3 + 7.6 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 5)] + \
            [(U1, V1 - 1.0)]
        pts = apse[1:-1]
        for i in range(len(pts) - 1):
            with G.wall(pts[i], pts[i + 1], 0.0, inside=(U1 - 2.0, 0.3)):
                side(G, math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]), 'apse')
        with G.wall((U1, V1), (U1, pts[-1][1]), 0.0, inside=(U1 - 3, 5.0)):
            side(G, abs(V1 - pts[-1][1]), 'x')
        with G.wall((U1, pts[0][1]), (U1, V0), 0.0, inside=(U1 - 3, -5.0)):
            side(G, abs(pts[0][1] - V0), 'x')
        G.part('strecha')
        G.poly([(p[0], EAVE - 0.2, p[1]) for p in rect(U0, V0, U1, V1)[::-1]], 'plech_tmavy')
        kit.roof_gable(G, U0, U1, V0, V1, EAVE + 0.2, 25.0, m='tasky', overhang=0.4, courses=8, step=0.1, hip0=7.0,
                       hip1=4.0, m_ridge='tasky_tmave')
        G.pyramid(pts, EAVE + 0.2, (U1, 23.0, 0.3), 'tasky')
        G.part('veze')
        for c in TOWERS:
            tower(G, c)
        G.part('kopule')
        dome(G)


def north_block(G):
    """Obytný blok severně od kostela (pod dnešním modelem; RÚIAN 21650217)."""
    G.part('severni_blok')
    ring = [(11.4, -26.7), (12.8, -21.2), (13.5, -21.0), (15.0, -12.6), (3.7, -11.9), (2.8, -14.9), (0.2, -14.2),
            (-0.1, -15.3), (-4.3, -14.4), (-5.0, -17.4), (-11.2, -15.8), (-10.9, -14.0), (-12.0, -13.9), (-11.4, -11.0),
            (-20.7, -10.4), (-21.3, -18.3), (-25.0, -26.0)]
    kit.house_block(G, ring, -0.5, 21.0, 25.0, m_wall='omitka_zluta', m_roof='tasky', floors=5, roof_inset=4.0)


def build(G, ctx):
    church(G)
    north_block(G)
