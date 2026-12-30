"""Metronom na Letné (Vratislav Novák, 1991) na podstavci bývalého Stalinova pomníku.

Půdorys podle OSM (plocha pomníku r/12273886, metronom w/455283559 a w/455283561, parapet w/455283557, mísy
w/903723917 a w/905787066, schody w/1392539735), data/metronom_letna.json (fp_stadiony.py); výšky DMR 5G.
Osy: u podél čela podstavce (≈ k východu), v kolmo (+v = jih, k Vltavě), počátek u kyvadla.
- Horní plocha pomníku (dlažba na terénu), čelo podstavce z tmavé žuly 8 m nad dolní terasou se spárami kvádrů,
  vstupem do podzemí uprostřed a schodišti po stranách; kamenný parapet na hraně a dvě velké kamenné mísy v rozích.
- Metronom: ocelová kozlová konstrukce tvaru A (dvě trojúhelníková čela, výška 10 m, skříň mechanismu), na vrcholu
  kyvadlo 23 m (červené rameno, zúžené ke špičce, dole protizávaží), vychýlené o 20° (stav ze srovnávacích fotek).
"""
import json
import math
import os

import numpy as np

import kit
import kit_g4 as g4
import kit_stad as ks
from kit import Frame

ID = 'metronom_letna'
BUDGET = 8000
SOURCE = 'vlastní model (tools/blender/dominanty/metronom_letna.py); půdorys OSM, výšky DMR 5G a fotky'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; DMR 5G © ČÚZK, CC BY 4.0; vlastní model'

C = (10.0, 28.0)
DEG = -14.0
UV, XZ = ks.axis_fns(C, DEG)
TOP = 0.6                     # horní plocha podstavce u čela (nad origin)
PIV = (-1.7, -0.75)           # kyvadlo (OSM w/455283561)
TR = (-7.4, -4.5, 4.0, -1.0)  # kozlík (OSM w/455283559 je jen stříška, nohy jsou rozkročené víc, podle fotek)
APEX = 9.0                    # vrchol kozlíku nad plošinou
TILT = 22.0                   # výchylka kyvadla (°, kladná = k východu, jako na fotce z pláně)
PLAT = 0.4                    # betonový základ pod kozlíkem

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = json.load(open(os.path.join(HERE, 'data', ID + '.json'), encoding='utf8'))['origin']
ks.preview_terrain(ID, ORIGIN, ((-110.0, -110.0), (110.0, 110.0)), step=6.0, pad=140.0)
TER = ks.Ter(ORIGIN)


def _eye(u, v, h=1.7):
    x, z = XZ(u, v)
    return TER(x, z) + h


VIEWS = {
    'jz': dict(target=(0.0, 4.0, 0.0), az=210, el=24, dist=150, lens=40),
    'shora': dict(target=(0.0, 0.0, 0.0), az=200, el=60, dist=200, lens=40),
    'jih': dict(target=(0.0, 6.0, 0.0), az=166, el=8, dist=140, lens=40),
    'detail': dict(target=(-2.0, 10.0, 0.0), az=300, el=10, dist=45, lens=40),
}
REFS = {
    '01_front': ks.cam(XZ(140, 420), -25.0, XZ(-2, 0), 10.0, lens=200),              # z dálky přes Vltavu (od jihu)
    '02_front': ks.cam(XZ(-14, -26), _eye(-14, -26), XZ(-1, -2), 9.0, lens=24),       # z plochy pomníku
    '03_side': ks.cam(XZ(30, 20), _eye(30, 20), XZ(-4, 0), 3.0, lens=24),             # z dolní terasy na čelo podstavce
    '04_side': ks.cam(XZ(-3, -70), _eye(-3, -70), XZ(-2, -2), 10.0, lens=45),          # z Letenské pláně, čelem kozlíku
}


def _uv_ring(ring):
    return ks.ring_to([tuple(p) for p in ring], UV)


def plaza(G, D, frame):
    lo = G.lod == 0
    A = {a['id']: a for a in D['osm']['areas']}
    G.part('plocha')
    outer = _uv_ring(A['r/12273886']['polys'][0][0][:-1])
    up = g4.clip_rect(outer, -90.0, -70.0, 90.0, -0.4)
    ks.drape(G, up if lo else kit.simplify_ring(up, 3.0), lambda u, v: TER(*XZ(u, v)), 0.08, 'dlazba',
             cell=10.0 if lo else 90.0)
    G.part('podstavec')
    blk = kit.rect(-44.5, -1.5, 36.8, 6.6)
    ks.skirt(G, blk, TOP, TER, 'zula_tmava', step=6.0 if lo else 40.0, frame=frame, below=0.8)
    G.poly([(p[0], TOP, p[1]) for p in kit.ring_pos(blk)[::-1]], 'dlazba')
    yb = TER(*XZ(-2.0, 9.0))
    if lo:
        for k in range(1, int((TOP - yb) / 1.1) + 1):          # spáry kvádrů
            g4.band(G, blk, TOP - k * 1.1, TOP - k * 1.1 + 0.08, ('beton_tmavy', 0.6), off=0.03)
        for k in range(0, 18):
            u = -44.0 + k * 4.75
            G.box((u, yb, 6.62), (0.06, TOP - yb - 0.2, 0.04), ('beton_tmavy', 0.6))
    # vstup do podzemí uprostřed čela
    G.poly_away([(-4.2, yb, 6.68), (0.8, yb, 6.68), (0.8, yb + 3.4, 6.68), (-4.2, yb + 3.4, 6.68)], 'sklo_tmave',
                (-1.7, yb + 1.7, 0.0))
    G.box((-1.7, yb + 3.4, 6.6), (6.4, 0.5, 0.6), 'zula')
    # dolní terasa a schody po stranách (dolů k Vltavě)
    G.part('terasa')
    g4.flat(G, kit.rect(-44.5, 6.6, 36.8, 12.5), yb + 0.05, 'dlazba')
    for s, u0 in (((-1, -44.5), (1, 36.8)) if lo else ()):
        for k in range(12):
            y = TOP - (TOP - yb) * (k + 1) / 12
            v0 = -1.5 + k * 0.67
            u1 = u0 + s * 6.0
            ua, ub = (u0, u1) if s > 0 else (u1, u0)
            G.box(((ua + ub) / 2, yb, v0 + 0.34), (abs(ub - ua), y - yb, 0.67), 'zula')
    # parapet na hraně a mísy
    G.part('parapet')
    par = _uv_ring(A['w/455283557']['polys'][0][0][:-1])
    par = kit.simplify_ring(par, 0.3 if lo else 1.5)
    G.prism(par, TOP, TOP + 1.0, 'zula')
    for key in ('w/903723917', 'w/905787066'):
        r = np.asarray(_uv_ring(A[key]['polys'][0][0][:-1]))
        c = tuple(r.mean(0))
        G.box((c[0], TOP, c[1]), (4.2, 3.0, 4.2), 'zula_tmava')
        y = TOP + 3.0
        if not lo:
            continue
        G.lathe(c, [(1.1, y), (0.9, y + 1.0), (0.7, y + 1.3), (2.0, y + 2.1), (2.3, y + 2.6), (0.0, y + 2.4)],
                'zula_tmava', seg=16 if lo else 8, cap=False)


def metronome(G):
    lo = G.lod == 0
    G.part('kozlik')
    u0, v0, u1, v1 = TR
    pu = PIV[0]
    base = TOP + PLAT
    ya = base + APEX
    G.box(((u0 + u1) / 2, TOP, (v0 + v1) / 2 + 0.5), (u1 - u0 + 4.0, PLAT, v1 - v0 + 4.0), 'zula')
    for v in (v0, v1):
        # trojúhelníkové čelo: dvě nohy a příčky
        G.rod((u0, base, v), (pu, ya, v), 0.28, 'ocel_tmava', seg=4)
        G.rod((u1, base, v), (pu, ya, v), 0.28, 'ocel_tmava', seg=4)
        G.rod((u0, base + 0.1, v), (u1, base + 0.1, v), 0.22, 'ocel_tmava', seg=4)
        if lo:
            for t in (0.35, 0.65):
                ua = u0 + (pu - u0) * t
                ub = u1 + (pu - u1) * t
                G.rod((ua, base + (ya - base) * t, v), (ub, base + (ya - base) * t, v), 0.14,
                      'ocel_tmava', seg=4)
            G.rod((u0, base + 0.1, v), ((pu + u1) / 2, base + (ya - base) * 0.5, v), 0.1, 'ocel_tmava', seg=3)
            G.rod((u1, base + 0.1, v), ((pu + u0) / 2, base + (ya - base) * 0.5, v), 0.1, 'ocel_tmava', seg=3)
    G.rod((pu, ya, v0), (pu, ya, v1), 0.35, 'ocel_tmava', seg=6)
    # skříň mechanismu (mřížová klec)
    G.box((pu, base + 0.9, (v0 + v1) / 2), (4.2, 2.6, v1 - v0 - 0.4), ('ocel_tmava', 0.8))
    if lo:
        for k in range(5):
            u = pu - 2.1 + k * 1.05
            G.rod((u, base + 0.9, v0), (u, base + 3.5, v0), 0.04, 'ocel_svetla', seg=3)
    # kyvadlo (rameno vychýlené o TILT v rovině čela)
    G.part('kyvadlo')
    vm = (v0 + v1) / 2
    a = math.radians(TILT)
    d = np.array([math.sin(a), math.cos(a), 0.0])
    p = np.array([pu, ya, vm])
    top = p + d * (23.0 + TOP - ya + 1.0)
    low = p - d * 6.0
    mid = p + d * 6.0
    G.rod(tuple(low), tuple(mid), 0.3, 'ocel_cervena', seg=6 if lo else 4)
    G.rod(tuple(mid), tuple(top), 0.14, 'ocel_cervena', seg=6 if lo else 3)
    # protizávaží dole a závaží na rameni
    G.rod(tuple(low - d * 0.2), tuple(low + d * 1.4), 0.9, ('ocel_tmava', 1.0), seg=6)


def build(G, ctx):
    D = ctx['data']
    F = Frame.axis(C, DEG, 0.0)
    with G.at(F):
        plaza(G, D, F)
        metronome(G)
