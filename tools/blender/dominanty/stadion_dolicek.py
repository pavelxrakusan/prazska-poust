"""Stadion Ďolíček (Bohemians Praha 1905, Vršovice).

Půdorys podle OSM (stadion w/211776888, hřiště w/45830293, hlavní tribuna w/49731033, severní tribuna w/211776891)
a RÚIAN 22329528 (hlavní tribuna, okap 14,7 m, hřeben 18,2 m), data/stadion_dolicek.json (fp_stadiony.py).
Osy: u podél hřiště (≈ k jihu), v napříč (+v = západ, hlavní tribuna).
- Hlavní (západní) tribuna: zelené a bílé bloky sedadel, nahoře řada lóží, plochá střecha na příhradových vaznících
  s přesahem nad sedadla, zadní stěna obložená zeleně.
- Severní tribuna bez střechy zapuštěná do svahu (zelená sedadla, nahoře tabule), východní nízká tribuna s lavicemi
  u zdi s reklamami, na jihu zeď do Vršovické.
- Hřiště 105 × 68 m s pruhy, čtyři osvětlovací stožáry v rozích.
"""
import json
import math
import os

import numpy as np

import kit
import kit_g4 as g4
import kit_stad as ks
from kit import Frame

ID = 'stadion_dolicek'
BUDGET = 15000
SOURCE = 'vlastní model (tools/blender/dominanty/stadion_dolicek.py); půdorys OSM a RÚIAN, výšky RÚIAN a DMR 5G'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; RÚIAN a DMR 5G © ČÚZK, CC BY 4.0; vlastní model'

C = (15.3, 0.85)
DEG = 78.3
UV, XZ = ks.axis_fns(C, DEG)
YP = 0.0
PC = (-6.5, 4.6)                       # střed hřiště
IN = (-64.3, -33.8, 51.0, 43.1)        # plocha hřiště s okolím (u0, v0, u1, v1)

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = json.load(open(os.path.join(HERE, 'data', ID + '.json'), encoding='utf8'))['origin']
ks.preview_terrain(ID, ORIGIN, ((-110.0, -110.0), (110.0, 110.0)), step=8.0, pad=160.0)
TER = ks.Ter(ORIGIN)


def _eye(u, v, h=1.7):
    x, z = XZ(u, v)
    return TER(x, z) + h


VIEWS = {
    'jz': dict(target=(0.0, 4.0, 0.0), az=230, el=30, dist=260, lens=40),
    'shora': dict(target=(0.0, 0.0, 0.0), az=200, el=62, dist=300, lens=40),
    'vychod': dict(target=(0.0, 6.0, 0.0), az=80, el=12, dist=180, lens=40),
    'uvnitr': dict(target=(-6.0, 6.0, 30.0), az=100, el=10, dist=70, lens=24),
}
REFS = {
    '01_inside': ks.cam(XZ(-58, -38.5), 6.0, XZ(40, -28), 2.0, lens=24),   # z východní tribuny k jihu
    '02_inside': ks.cam(XZ(-6, -30), _eye(-6, -30, 1.6), XZ(-6, 50), 7.0, lens=24),      # z hřiště na hlavní tribunu
    '03_inside': ks.cam(XZ(-40, -20), _eye(-40, -20, 1.6), XZ(-75, 5), 4.0, lens=26),     # na severní tribunu
    '04_side': ks.cam(XZ(88, 20), _eye(88, 20, 1.6), XZ(45, 45), 8.0, lens=28),           # z Vršovické (z jihu)
}


def _ring(D, kind, key):
    if kind == 'osm':
        A = {a['id']: a for a in D['osm']['areas']}
        r = A[key]['polys'][0][0][:-1]
    else:
        r = next(x for x in D['ruian'] if x['kod'] == key)['rings'][0]
    return ks.ring_to([tuple(p) for p in r], UV)


def main_stand(G, D, frame):
    lo = G.lod == 0
    G.part('hlavni_tribuna')
    a, b = (44.0, 43.4), (-64.0, 43.4)
    nseg = 6 if lo else 1

    def mat(i, k):
        return ('sedadla_bila', 0.95) if i % 2 == 1 else ('sedadla_zelena', 1.0)
    ks.tier(G, ks.split_path(a, b, nseg), PC, YP + 1.2, 13, 0.75, 0.52, mat=mat if lo else ks.plain('sedadla_zelena'),
            base=YP - 2.0, front=1.2, back_h=0.6, aisles=[(i, 0.0) for i in range(1, nseg)] if lo else None,
            m_front=('zelena', 0.9))
    top = YP + 1.2 + 13 * 0.52
    # lóže (prosklený pás nad sedadly)
    G.part('loze')
    v0 = 43.4 + 13 * 0.75
    G.poly_away([(a[0], top, v0), (b[0], top, v0), (b[0], top + 3.0, v0), (a[0], top + 3.0, v0)], 'sklo_tmave',
                (0.0, top, v0 + 5))
    if lo:
        for k in range(1, 22):
            u = a[0] + (b[0] - a[0]) * k / 22
            G.box((u, top + 1.5, v0 - 0.15), (0.25, 3.0, 0.2), 'ocel_svetla')
    # zadní stěna a boky (RÚIAN bez strany do hřiště)
    G.part('tribuna_plast')
    r = _ring(D, 'ruian', 22329528)
    E = g4.out_edges(r)
    sk = lambda i: E[i][2][1] < 0.5          # jen zadní stěna (boky tribuny jsou otevřené, podle fotky z Vršovické)
    ks.skirt(G, r, 12.0, TER, ('zelena', 0.75), step=8.0 if lo else 40.0, frame=frame, skip=sk)
    # boční štíty jen pod sedadly (šikmá zeď od přední hrany k zadní)
    for u_end in (44.0, -64.0):
        P = [(u_end, YP - 2.0, 43.4), (u_end, YP - 2.0, 56.0), (u_end, 12.0, 56.0), (u_end, top, 43.4 + 13 * 0.75),
             (u_end, YP + 1.2, 43.4)]
        G.poly_away(P, ('zelena', 0.8), (u_end - 20.0 * (1 if u_end > 0 else -1), 6.0, 50.0))
    if lo:
        g4.band(G, r, 2.5, 4.5, ('sedadla_bila', 0.9), off=0.06, skip=sk)
        g4.mullions(G, r, -1.0, 14.0, 5.0, ('ocel_tmava', 1.0), w=0.3, off=0.1, skip=sk)
    # střecha: plochá, čelo nad první řadou, na vaznících
    G.part('strecha')
    ks.roof_band(G, [a, b], PC, -1.5, 13.4, 16.8, 12.6, thick=1.0, m_top='plech', m_under='ocel_tmava',
                 m_fascia=('zelena', 0.8), trusses=5.5 if lo else 0, m_truss=('zelena', 0.7), fascia_h=1.4)
    if lo:
        ks.light_bar(G, (a[0] - 2, 41.9), (b[0] + 2, 41.9), 14.0, PC, 14, w=0.8, h=0.5)


def north_stand(G, D, frame):
    lo = G.lod == 0
    G.part('severni_tribuna')
    a, b = (-64.6, 43.0), (-64.6, -30.9)
    nseg = 3 if lo else 1
    ks.tier(G, ks.split_path(a, b, nseg), PC, max(YP + 1.0, TER(*XZ(-64.6, 0)) + 0.6), 20, 0.8, 0.42,
            mat=ks.plain('sedadla_zelena', 0.05), base=YP - 2.0, front=1.0, back_h=1.0,
            aisles=[(i, t) for i in range(nseg) for t in (0.5,)] if lo else None)
    r = _ring(D, 'osm', 'w/211776891')
    sk = ks.facing(r, PC)
    ks.skirt(G, r, YP + 1.0 + 20 * 0.42 + 1.0, TER, 'beton', step=8.0 if lo else 40.0, frame=frame, skip=sk)
    if lo:
        # tabule a budka nahoře, síť za brankou
        yt = max(YP + 1.0, TER(*XZ(-64.6, 0)) + 0.6) + 20 * 0.42 + 1.0
        G.box((-82.0, yt, 20.0), (1.0, 4.0, 9.0), ('obrazovka', 1.0))
        G.box((-81.5, yt - 0.4, -10.0), (3.0, 2.8, 7.0), ('beton_svetly', 0.9))
        for k in range(6):
            v = -20 + k * 8
            G.rod((-63.4, YP, v), (-63.4, YP + 9.0, v), 0.08, 'ocel_tmava', seg=3)
        G.rod((-63.4, YP + 9.0, -20), (-63.4, YP + 9.0, 20), 0.06, 'ocel_tmava', seg=3)


def east_side(G, frame):
    lo = G.lod == 0
    G.part('vychodni_tribuna')
    a, b = (-60.0, -34.0), (48.0, -34.0)
    ks.tier(G, ks.split_path(a, b, 4 if lo else 1), PC, YP + 0.9, 7, 0.8, 0.4, mat=ks.plain('sedadla_zelena', 0.06),
            base=YP - 1.5, front=0.9, back_h=0.5, m_back='beton')
    # zeď s reklamami za tribunou
    v = -34.0 - 7 * 0.8 - 0.3
    y0 = YP + 0.9 + 7 * 0.4
    G.poly_away([(a[0], y0 - 4, v), (b[0], y0 - 4, v), (b[0], y0 + 3.0, v), (a[0], y0 + 3.0, v)], 'beton_svetly',
                (0.0, y0, v + 5.0))
    if lo:
        for k in range(14):
            u0 = a[0] + 1.0 + k * 7.6
            G.poly_away([(u0, y0 + 0.4, v + 0.08), (u0 + 6.8, y0 + 0.4, v + 0.08), (u0 + 6.8, y0 + 2.6, v + 0.08),
                         (u0, y0 + 2.6, v + 0.08)], ('cervena', 1.0) if k % 3 == 0 else (('zluta', 1.0) if k % 3 == 1 else 'sedadla_modra'),
                        (u0, y0, v + 5.0))


def south_wall(G, D, frame):
    lo = G.lod == 0
    G.part('jizni_zed')
    outer = _ring(D, 'osm', 'w/211776888')
    E = g4.out_edges(outer)
    sk = lambda i: not ((E[i][0][0] + E[i][1][0]) / 2 > 48.0 and abs(E[i][2][0]) > 0.3)
    ks.skirt(G, outer, 3.8, TER, ('zelena', 0.85), step=8.0 if lo else 40.0, frame=frame, skip=sk)
    if lo:
        g4.band(G, outer, 0.8, 3.2, ('sedadla_bila', 0.95), off=0.06, skip=sk)
        g4.mullions(G, outer, 0.0, 3.8, 6.0, ('zelena', 0.6), w=0.4, off=0.12, skip=sk)
    # ochozy (beton) kolem hřiště na jihu
    g4.flat(G, kit.rect(51.0, -34.0, 64.0, 43.0), YP + 0.05, 'dlazba')


def masts(G):
    if G.lod != 0:
        for p in ((-70.0, -40.0), (58.0, -40.0)):
            G.rod((p[0], YP, p[1]), (p[0], YP + 40.0, p[1]), 0.8, 'ocel_svetla', seg=4)
        return
    G.part('stozary')
    for p in ((-70.0, -40.0), (58.0, -40.0), (-70.0, 58.0), (58.0, 58.0)):
        y0 = TER(*XZ(*p))
        ks.mast(G, p, y0, 40.0 - y0, PC, head_w=5.0, head_h=4.0, rows=3, cols=4)


def build(G, ctx):
    D = ctx['data']
    F = Frame.axis(C, DEG, 0.0)
    with G.at(F):
        G.part('hriste')
        ks.pitch(G, PC, 0.0, YP + 0.05, margin=((IN[2] - IN[0] - 105.0) / 2, (IN[3] - IN[1] - 68.0) / 2), stripes=18)
        main_stand(G, D, F)
        north_stand(G, D, F)
        east_side(G, F)
        south_wall(G, D, F)
        masts(G)
