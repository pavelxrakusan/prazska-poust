"""Stadion Juliska (Dukla Praha, Dejvice).

Půdorys podle OSM (hřiště w/457871923, atletický ovál r/12626910, střecha hlavní tribuny w/457871922) a RÚIAN
91614953 (budova za hlavní tribunou nahoře na svahu, pata +15,85 m), data/stadion_juliska.json (fp_stadiony.py).
Osy: u podél hřiště (≈ k jihu), v napříč (+v = západ, hlavní tribuna ve svahu pod Bubenčí/Hanspaulkou).
- Hlavní (západní) tribuna vestavěná do svahu: 38 řad, dole šedomodré, nad nimi sedm bloků střídavě žlutých a vínových
  s nápisem DUKLA ze sedadel v opačné barvě, nahoře budova s lóžemi; plochá střecha s bílými příhradovými vazníky nad
  střechou (jak je vidět z Trojského břehu).
- Atletický ovál 400 m (8 drah, tartan), uvnitř hřiště 105 × 68 m s pruhy, kolem šedá plocha.
- Na východě a v obloucích nízké betonové terasy (bílé stupně, červená zábradlí), čtyři příhradové stožáry osvětlení.
"""
import json
import math
import os

import numpy as np

import kit
import kit_g4 as g4
import kit_stad as ks
from kit import Frame

ID = 'stadion_juliska'
BUDGET = 15000
SOURCE = 'vlastní model (tools/blender/dominanty/stadion_juliska.py); půdorys OSM a RÚIAN, výšky RÚIAN a DMR 5G'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; RÚIAN a DMR 5G © ČÚZK, CC BY 4.0; vlastní model'

C = (0.04, 0.03)
DEG = 108.53
UV, XZ = ks.axis_fns(C, DEG)
YP = 0.0
R_IN, STRAIGHT, LANES, LANE_W = 36.5, 84.39, 8, 1.22
R_OUT = R_IN + LANES * LANE_W
MS_V0, MS_U = 55.0, 66.0              # přední hrana hlavní tribuny (v) a polovina délky (u)
MS_N, MS_D, MS_R = 38, 0.85, 0.45
ROOF_Y = 26.0

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = json.load(open(os.path.join(HERE, 'data', ID + '.json'), encoding='utf8'))['origin']
ks.preview_terrain(ID, ORIGIN, ((-130.0, -130.0), (130.0, 130.0)), step=8.0, pad=200.0)
TER = ks.Ter(ORIGIN)


def _eye(u, v, h=1.7):
    x, z = XZ(u, v)
    return TER(x, z) + h


VIEWS = {
    'jz': dict(target=(0.0, 8.0, 0.0), az=225, el=30, dist=300, lens=40),
    'shora': dict(target=(0.0, 0.0, 0.0), az=200, el=62, dist=340, lens=40),
    'vychod': dict(target=(0.0, 12.0, 0.0), az=70, el=12, dist=260, lens=40),
    'uvnitr': dict(target=(0.0, 10.0, 0.0), az=80, el=12, dist=90, lens=24),
}
REFS = {
    '02_inside': ks.cam(XZ(-20, -45), _eye(-20, -45, 3.0), XZ(5, 70), 12.0, lens=24),     # z východní terasy
    '03_aerial': ks.cam(XZ(-120, -900), 80.0, XZ(0, 60), 14.0, lens=120),               # ze Zoo / Troji
    '04_inside': ks.cam(XZ(88, -30), _eye(88, -30, 5.0), XZ(-40, -58), 2.0, lens=24),    # z jižního oblouku podél východních teras
}


def _ring(D, kind, key):
    if kind == 'osm':
        A = {a['id']: a for a in D['osm']['areas']}
        r = A[key]['polys'][0][0][:-1]
    else:
        r = next(x for x in D['ruian'] if x['kod'] == key)['rings'][0]
    return ks.ring_to([tuple(p) for p in r], UV)


NBLK, BW = 7, 6                       # bloky hlavní tribuny × sloupců (úseků) na blok
YEL, RED = ('sedadla_zluta', 0.95), ('sedadla_ruda', 0.9)
_GL = ks.glyphs('DUKLA')


def _mat_main(i, k):
    """Sedadla hlavní tribuny: dole šedomodré, výš bloky žlutá/vínová, písmena DUKLA v opačné barvě."""
    if k < 9:
        return ('sedadla_modra', 0.6)
    b = i // BW
    base, ink = (YEL, RED) if b % 2 == 0 else (RED, YEL)
    if 1 <= b <= 5 and 13 <= k < 34:
        col = i % BW
        row = 6 - (k - 13) // 3
        if col < 5 and 0 <= row < 7 and _GL[(b - 1) * 6 + col][row]:
            return ink
    return base


def main_stand(G, D, frame):
    lo = G.lod == 0
    G.part('hlavni_tribuna')
    a, b = (MS_U, MS_V0), (-MS_U, MS_V0)
    ns = NBLK * BW if lo else 1
    ks.tier(G, ks.split_path(a, b, ns), (0.0, 0.0), YP + 1.4, MS_N, MS_D, MS_R,
            mat=_mat_main if lo else ks.plain('sedadla_ruda'), base=YP - 1.0, front=1.4, back_h=1.0,
            m_front=('beton_svetly', 0.9), aisles=[(i, 0.0) for i in range(BW, ns, BW)] if lo else None,
            vom=[(i * BW + BW // 2, 0.5, 9) for i in range(NBLK)] if lo else None)
    top = YP + 1.4 + MS_N * MS_R
    vb = MS_V0 + MS_N * MS_D
    # boky tribuny (zeď mezi terénem svahu a sedadly)
    for uu in (MS_U, -MS_U):
        P = [(uu, YP - 1.0, MS_V0), (uu, YP + 1.4, MS_V0), (uu, top + 1.0, vb), (uu, YP - 1.0, vb)]
        G.poly_away(P, 'beton', (uu - 20.0 * (1 if uu > 0 else -1), 5.0, 70.0))
    # budova lóží nad tribunou (RÚIAN 91614953)
    G.part('budova')
    r = _ring(D, 'ruian', 91614953)
    ks.skirt(G, r, ROOF_Y - 1.4, TER, 'beton_svetly', step=10.0 if lo else 60.0, frame=frame)
    G.poly_away([(a[0], top + 1.0, vb), (b[0], top + 1.0, vb), (b[0], ROOF_Y - 1.4, vb), (a[0], ROOF_Y - 1.4, vb)],
                'sklo_tmave', (0.0, top, vb + 10))
    if lo:
        g4.band(G, r, TER(*XZ(0, 100)) + 3.0, TER(*XZ(0, 100)) + 5.0, 'sklo', off=0.06)
        for k in range(1, 30):
            u = a[0] + (b[0] - a[0]) * k / 30
            G.box((u, top + 1.0, vb - 0.15), (0.3, ROOF_Y - 2.4 - top, 0.2), 'beton_svetly')
    # střecha s vazníky nad střechou
    G.part('strecha')
    F, B = ks.roof_band(G, [(MS_U + 4.0, MS_V0), (-MS_U - 4.0, MS_V0)], (0.0, 0.0), 6.0, 46.0, ROOF_Y, ROOF_Y - 0.8,
                        thick=1.0, m_top='plech', m_under=('beton_tmavy', 0.8), m_fascia='ocel_svetla')
    nt = 16 if lo else 5
    for k in range(nt + 1):
        u = (MS_U + 4.0) - (2 * MS_U + 8.0) * k / nt
        p0, p1, pm = (u, ROOF_Y + 0.05, MS_V0 + 6.0), (u, ROOF_Y - 0.75, MS_V0 + 46.0), (u, ROOF_Y + 4.0, MS_V0 + 22.0)
        G.rod(p0, pm, 0.25, 'ocel_svetla', seg=3)
        G.rod(pm, p1, 0.25, 'ocel_svetla', seg=3)
        if lo:
            G.rod((u, ROOF_Y + 0.05, MS_V0 + 14.0), pm, 0.12, 'ocel_svetla', seg=3)
            G.rod(pm, (u, ROOF_Y - 0.3, MS_V0 + 32.0), 0.12, 'ocel_svetla', seg=3)
    G.rod((MS_U + 4.0, ROOF_Y + 4.0, MS_V0 + 22.0), (-MS_U - 4.0, ROOF_Y + 4.0, MS_V0 + 22.0), 0.3, 'ocel_svetla', seg=4)
    if lo:
        ks.light_bar(G, F[0], F[1], ROOF_Y - 1.4, (0.0, 0.0), 18, w=0.8, h=0.5)


def _oval(r, n):
    pts = []
    for sgn, a0 in ((1, -90), (-1, 90)):
        cu = sgn * STRAIGHT / 2
        for j in range(n + 1):
            a = math.radians(a0 + 180 * j / n)
            pts.append((cu + r * math.cos(a), r * math.sin(a)))
    return pts


def terraces(G):
    """Nízké betonové terasy: východní rovinka a oba oblouky až k hlavní tribuně."""
    lo = G.lod == 0
    G.part('terasy')
    n = 8 if lo else 3
    R = R_OUT + 3.0
    path = []
    for j in range(n, -1, -1):                     # severní oblouk: od západu (v+) přes sever k východu
        a = math.radians(90 + 90 * j / n)
        path.append((-STRAIGHT / 2 + R * math.cos(a), R * math.sin(a)))
    path = path[:-1] + [(-STRAIGHT / 2, -R), (STRAIGHT / 2, -R)]
    for j in range(1, n + 1):
        a = math.radians(-90 + 90 * j / n)
        path.append((STRAIGHT / 2 + R * math.cos(a), R * math.sin(a)))
    path = [p for p in path if p[1] < MS_V0 - 6.0 or abs(p[0]) > MS_U + 8.0]
    ks.tier(G, path, (0.0, 0.0), YP + 0.8, 8, 0.8, 0.38, mat=ks.plain('beton_svetly', 0.04), base=YP - 1.0, front=0.8,
            back_h=1.0, m_tread='beton_svetly', aisles=[(i, 0.5) for i in range(0, len(path) - 1, 2)] if lo else None)
    if lo:
        # červená zábradlí na hraně teras
        Q = ks.offset_path(path, 0.3, (0.0, 0.0))
        for i in range(len(Q) - 1):
            G.rod((Q[i][0], YP + 1.8, Q[i][1]), (Q[i + 1][0], YP + 1.8, Q[i + 1][1]), 0.05, 'cervena', seg=3)


def masts(G):
    G.part('stozary')
    for p in ((-100.0, 72.0), (100.0, 72.0), (-100.0, -60.0), (100.0, -60.0)):
        y0 = TER(*XZ(*p))
        h = 52.0 - max(0.0, y0) * 0.6
        if G.lod == 0:
            # příhradový dřík (3 pásnice + příčky)
            for k in range(3):
                a = math.radians(120 * k)
                q0 = (p[0] + 1.2 * math.cos(a), y0, p[1] + 1.2 * math.sin(a))
                q1 = (p[0] + 0.5 * math.cos(a), y0 + h - 3.0, p[1] + 0.5 * math.sin(a))
                G.rod(q0, q1, 0.12, 'ocel_svetla', seg=3)
            ks.mast(G, p, y0 + h - 4.0, 4.0, (0.0, 0.0), head_w=7.0, head_h=4.0, rows=3, cols=5)
        else:
            G.rod((p[0], y0, p[1]), (p[0], y0 + h, p[1]), 0.7, 'ocel_svetla', seg=3)


def build(G, ctx):
    D = ctx['data']
    F = Frame.axis(C, DEG, 0.0)
    with G.at(F):
        G.part('plocha')
        g4.flat(G, kit.rect(-STRAIGHT / 2 - R_OUT - 6.0, -R_OUT - 3.0, STRAIGHT / 2 + R_OUT + 6.0, MS_V0), YP + 0.01,
                ('dlazba', 0.9))
        G.part('oval')
        ks.track(G, (0.0, 0.0), 0.0, YP + 0.04, R=R_IN, straight=STRAIGHT, lanes=LANES, lane_w=LANE_W)
        G.part('hriste')
        ks.pitch(G, (0.0, 0.0), 0.0, YP + 0.07, margin=(2.0, 2.0), stripes=18)
        main_stand(G, D, F)
        terraces(G)
        masts(G)
