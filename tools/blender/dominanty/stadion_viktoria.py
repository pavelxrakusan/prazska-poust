"""Stadion FK Viktoria Žižkov (Seifertova, Žižkov).

Půdorys podle OSM (stadion w/30916102, hřiště w/24730737, hlavní tribuna w/30916101) a RÚIAN 40363911 (hlavní
tribuna, okap 9,7 m, hřeben 13,3 m) a 148848516 (přízemní část u východního konce), data/stadion_viktoria.json
(fp_stadiony.py; garáže na jižním okraji v RÚIAN zůstávají). Osy: u podél hřiště (+u ≈ západ), v napříč (+v = sever,
hlavní tribuna do Seifertovy, která leží o 3–5 m níž).
- Hlavní (severní) tribuna: červená a bílá sedadla pod tmavou pultovou střechou na tenkých sloupech, za ní vysoká
  zadní stěna do ulice, na západním konci blok s červeným obkladem a balkony.
- Jižní tribuna ve svahu (šedobílá sedadla, za ní opěrná zeď), východní ocelová tribuna s červenými sedadly na
  lešení, na západě nízká terasa.
- Hřiště 105 × 68 m s pruhy, kolem červený tartan, čtyři stožáry osvětlení.
"""
import json
import math
import os

import numpy as np

import kit
import kit_g4 as g4
import kit_stad as ks
from kit import Frame

ID = 'stadion_viktoria'
BUDGET = 15000
SOURCE = 'vlastní model (tools/blender/dominanty/stadion_viktoria.py); půdorys OSM a RÚIAN, výšky RÚIAN a DMR 5G'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; RÚIAN a DMR 5G © ČÚZK, CC BY 4.0; vlastní model'

C = (1.88, 1.57)
DEG = 164.08
UV, XZ = ks.axis_fns(C, DEG)
YP = 0.0
MAIN_V0, MAIN_V1 = 39.9, 50.6
ROOF_F, ROOF_B = 13.3, 9.7

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = json.load(open(os.path.join(HERE, 'data', ID + '.json'), encoding='utf8'))['origin']
ks.preview_terrain(ID, ORIGIN, ((-110.0, -110.0), (110.0, 110.0)), step=8.0, pad=160.0)
TER = ks.Ter(ORIGIN)


def _eye(u, v, h=1.7):
    x, z = XZ(u, v)
    return TER(x, z) + h


VIEWS = {
    'jz': dict(target=(0.0, 4.0, 0.0), az=210, el=30, dist=250, lens=40),
    'shora': dict(target=(0.0, 0.0, 0.0), az=200, el=62, dist=290, lens=40),
    'sever': dict(target=(0.0, 6.0, 0.0), az=345, el=10, dist=200, lens=40),
    'uvnitr': dict(target=(0.0, 6.0, 30.0), az=170, el=10, dist=60, lens=24),
}
REFS = {
    '00_aerial': ks.cam(XZ(165, 72), 42.0, XZ(-20, -8), 0.0, lens=30),                  # z terasy Radost (od severozápadu)
    '01_side': ks.cam(XZ(58, 38), _eye(58, 38, 1.2), XZ(-30, -44), 3.0, lens=22),       # z rohu hřiště na jižní tribunu
    '03_inside': ks.cam(XZ(140, 75), 55.0, XZ(-10, -5), 0.0, lens=26),                  # z výšky od severozápadu
    '04_inside': ks.cam(XZ(60, 33), _eye(60, 33, 1.6), XZ(-60, 43), 7.0, lens=24),      # podél hlavní tribuny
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
    a, b = (38.0, MAIN_V0), (-54.0, MAIN_V0)
    ns = 8 if lo else 1

    def mat(i, k):
        return ('sedadla_bila', 0.95) if (k >= 9 and i % 4 in (1, 2)) else ('sedadla_cervena', 1.0)
    ks.tier(G, ks.split_path(a, b, ns), (0.0, 0.0), YP + 1.1, 12, 0.85, 0.5, mat=mat if lo else ks.plain('sedadla_cervena'),
            base=YP - 1.0, front=1.1, back_h=0.6, aisles=[(i, 0.5) for i in range(ns)] if lo else None,
            m_front=('cervena', 0.8))
    # zadní stěna do ulice a boky (RÚIAN bez strany do hřiště)
    r = _ring(D, 'ruian', 40363911)
    sk = ks.facing(r, (0.0, 0.0))
    G.part('tribuna_plast')
    ks.skirt(G, r, ROOF_B, TER, 'beton_svetly', step=8.0 if lo else 40.0, frame=frame, skip=sk)
    if lo:
        g4.band(G, r, -1.5, 1.5, ('sklo_tmave', 1.0), off=0.06, skip=sk)
        g4.mullions(G, r, -4.0, ROOF_B, 6.0, 'beton', w=0.5, off=0.2, skip=sk)
    # pultová střecha (čelo nad hřištěm výš) na sloupech
    G.part('strecha')
    ks.roof_band(G, [(39.0, MAIN_V0), (-55.0, MAIN_V0)], (0.0, 0.0), -2.0, MAIN_V1 - MAIN_V0 + 0.4, ROOF_F, ROOF_B,
                 thick=0.7, m_top='plech_tmavy', m_under=('ocel_tmava', 0.7), m_fascia='plech_tmavy', fascia_h=1.0)
    for k in range(13 if lo else 4):
        u = 37.0 - 90.0 * k / (12 if lo else 3)
        G.rod((u, YP + 1.1, MAIN_V0 + 0.6), (u, ROOF_F - 0.6, MAIN_V0 + 0.6), 0.14, 'ocel_svetla', seg=4)
    # blok s červeným obkladem na východním konci
    G.part('blok')
    blk = kit.rect(38.6, 39.9, 53.0, 50.6)
    ks.skirt(G, blk, 12.4, TER, 'cervena', step=6.0 if lo else 40.0, frame=frame)
    G.poly([(p[0], 12.4, p[1]) for p in kit.ring_pos(blk)[::-1]], 'plech_tmavy')
    if lo:
        g4.cells(G, blk, 1.5, 3, 3.4, 3.0, 1.6, m='sklo', off=0.06, w_frac=0.5)
        for f in range(3):
            G.box((45.8, 2.0 + f * 3.4, MAIN_V0 - 0.9), (8.0, 0.2, 1.8), 'beton_svetly')
            G.rod((41.8, 3.1 + f * 3.4, MAIN_V0 - 1.8), (49.8, 3.1 + f * 3.4, MAIN_V0 - 1.8), 0.04, 'ocel_svetla', seg=3)


def other_stands(G):
    lo = G.lod == 0
    # jižní tribuna ve svahu
    G.part('jizni_tribuna')
    a, b = (-60.0, -39.4), (62.0, -39.4)
    ns = 6 if lo else 1
    nS = 12
    y0 = max(TER(*XZ(u, -41.0)) for u in np.linspace(-58, 60, 13)) + 0.8
    back = max(TER(*XZ(u, -39.4 - nS * 0.6)) for u in np.linspace(-58, 60, 13)) + 0.8
    rise = max(0.4, (back - y0) / nS)                     # tribuna sleduje svah (DMR stoupá k jihu)
    ks.tier(G, ks.split_path(a, b, ns), (0.0, 0.0), y0, nS, 0.6, rise,
            mat=(lambda i, k: ('sedadla_seda', 1.15) if k % 3 else ('sedadla_bila', 0.95)) if lo else ks.plain('sedadla_seda'),
            base=YP - 1.0, front=y0 - YP, back_h=2.6, m_back='beton', aisles=[(i, 0.5) for i in range(ns)] if lo else None,
            m_front=('beton_svetly', 0.9))
    # východní ocelová tribuna (červená sedadla, lešení)
    G.part('vychodni_tribuna')
    a, b = (-57.5, 30.0), (-57.5, -33.0)
    ks.tier(G, ks.split_path(a, b, 3 if lo else 1), (0.0, 0.0), YP + 1.6, 8, 0.8, 0.6, mat=ks.plain('sedadla_cervena'),
            base=YP + 1.0, front=0.6, back_h=1.4, m_front='ocel_tmava', m_back='ocel_tmava')
    if lo:
        for v in range(-30, 31, 6):
            for du in (0.5, 3.5, 6.2):
                G.rod((-57.5 - du, YP - 0.5, v), (-57.5 - du, YP + 1.6 + du / 0.8 * 0.6, v), 0.08, 'ocel_svetla', seg=3)
        # červené zábradlí po stranách
        for v in (30.0, -33.0):
            G.rod((-57.5, YP + 2.7, v), (-63.9, YP + 7.4, v), 0.06, 'cervena', seg=3)
    # západní terasa (beton)
    G.part('zapadni_terasa')
    ks.tier(G, [(58.5, -30.0), (58.5, 32.0)], (0.0, 0.0), YP + 0.6, 8, 0.8, 0.45, mat=ks.plain('beton_svetly', 0.03),
            base=YP - 1.0, front=0.6, back_h=1.6, m_back='beton')


def masts(G):
    G.part('stozary')
    for p in ((-66.0, 46.0), (70.0, 46.0), (-66.0, -46.0), (70.0, -46.0)):
        y0 = TER(*XZ(*p))
        if G.lod == 0:
            ks.mast(G, p, y0, 34.0 - y0 * 0.5, (0.0, 0.0), head_w=5.0, head_h=4.0, rows=3, cols=4)
        else:
            G.rod((p[0], y0, p[1]), (p[0], 34.0, p[1]), 0.6, 'ocel_svetla', seg=3)


def build(G, ctx):
    D = ctx['data']
    F = Frame.axis(C, DEG, 0.0)
    with G.at(F):
        G.part('plocha')
        g4.flat(G, kit.rect(-57.5, -39.4, 58.5, MAIN_V0), YP + 0.01, ('tartan', 0.9))
        G.part('hriste')
        ks.pitch(G, (0.0, 0.0), 0.0, YP + 0.05, margin=(3.8, 2.7), stripes=18)
        main_stand(G, D, F)
        other_stands(G)
        masts(G)
