"""Velký strahovský stadion (Břevnov/Strahov).

Půdorys podle OSM (r/1515375 obvod stadionu, tréninková hřiště TCM Strahov w/478134282–88, w/4815564, části tribun
s výškami w/106220817, w/480849464–68, w/456174850) a RÚIAN (46785914 západní tribuna, 46768505 východní,
46785949 severní, 46785957 jižní, 42251796 kancelářská budova na ploše), data/stadion_strahov.json (fp_stadiony.py).
Osy: u podél stadionu (≈ k jihu), v napříč (+v = západ, hlavní tribuna nad Petřínem).
- Obrovský obdélník betonových tribun bez střech (výšky podle OSM 18–20 m, RÚIAN je níž): západní hlavní tribuna (18 m, uprostřed blok 22 m s kolonádou
  a stříškou), východní (18 m), severní a jižní (13 a 16 m), nízké nároží s obloukem
  a dvě 38 m věže na západních nárožích.
- Uvnitř 8 tréninkových hřišť (tráva i umělá tráva) s čarami, osvětlovací stožáry, kancelářská budova.
- Vnější fasády: pohledový beton s rastrem sloupů (kolonáda západní tribuny podle fotek z Petřína).
"""
import json
import math
import os

import numpy as np

import kit
import kit_g4 as g4
import kit_stad as ks
from kit import Frame

ID = 'stadion_strahov'
BUDGET = 20000
SOURCE = 'vlastní model (tools/blender/dominanty/stadion_strahov.py); půdorys OSM a RÚIAN, výšky RÚIAN a DMR 5G'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; RÚIAN a DMR 5G © ČÚZK, CC BY 4.0; vlastní model'

C = (0.0, 0.0)
DEG = 96.4
UV, XZ = ks.axis_fns(C, DEG)
YP = 0.0
# vnitřní hrany tribun v osách (u, v) z RÚIAN
W_IN, E_IN, N_IN, S_IN = 122.2, -126.2, -178.5, 179.2
CORNER_H = 6.5

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = json.load(open(os.path.join(HERE, 'data', ID + '.json'), encoding='utf8'))['origin']
ks.preview_terrain(ID, ORIGIN, ((-230.0, -230.0), (230.0, 230.0)), step=12.0, pad=220.0)
TER = ks.Ter(ORIGIN)


def _eye(u, v, h=1.7):
    x, z = XZ(u, v)
    return TER(x, z) + h


VIEWS = {
    'jz': dict(target=(0.0, 4.0, 0.0), az=220, el=30, dist=620, lens=40),
    'shora': dict(target=(0.0, 0.0, 0.0), az=200, el=64, dist=700, lens=40),
    'zapad': dict(target=(0.0, 10.0, 0.0), az=275, el=8, dist=420, lens=40),
    'uvnitr': dict(target=(0.0, 4.0, 0.0), az=95, el=14, dist=140, lens=24),
}
REFS = {
    '00_aerial': ks.cam(XZ(290, 30), 115.0, XZ(-40, -20), 0.0, lens=20),              # z dronu od jihu
    '01_aerial': ks.cam(XZ(70, -330), 70.0, XZ(-50, -150), 4.0, lens=45),          # z Petřínské rozhledny na kolonádu
    '03_inside': ks.cam(XZ(30, -40), _eye(30, -40, 2.0), XZ(30, 140), 6.0, lens=28),  # z plochy k západní tribuně
}


def _ring(D, kind, key):
    if kind == 'osm':
        A = {a['id']: a for a in D['osm']['areas']}
        r = A[key]['polys'][0][0][:-1]
    else:
        r = next(x for x in D['ruian'] if x['kod'] == key)['rings'][0]
    return ks.ring_to([tuple(p) for p in r], UV)


def _mat_w(i, k):
    if 2 <= i <= 4 and k >= 6:
        return ('sedadla_zluta', 0.75)
    return ('beton', 0.95 + 0.04 * ((i + k // 6) % 2))


def _mat_e(i, k):
    if 2 <= i <= 4 and k >= 4:
        return ('sedadla_zelena', 0.8)
    return ('beton', 0.92 + 0.04 * ((i + k // 6) % 2))


def _front_y(a, b):
    """Výška přední hrany tribuny: nad terénem DMR podél celé hrany (DMR pod tribunami stoupá)."""
    return max(TER(*XZ(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)) for t in np.linspace(0, 1, 9)) + 1.2


def stands(G):
    lo = G.lod == 0
    ctr = (0.0, 0.0)
    G.part('tribuny')
    nseg = 7 if lo else 1
    ais = (lambda n: [(i, t) for i in range(n) for t in (0.25, 0.75)]) if lo else (lambda n: None)
    # (a, b, počet úseků, výška horní řady, hloubka stupně, materiál): západní hlavní, východní, severní, jižní
    defs = (((156.0, W_IN), (-156.0, W_IN), nseg, 17.0, 0.85, _mat_w),
            ((-156.0, E_IN), (157.0, E_IN), nseg, 16.6, 0.82, _mat_e),
            ((N_IN, W_IN - 23.0), (N_IN, E_IN + 21.0), 3 if lo else 1, 12.2, 0.82, None),
            ((S_IN, E_IN + 21.0), (S_IN, W_IN - 23.0), 3 if lo else 1, 14.8, 0.85, None))
    for a, b, ns, top, dep, mat in defs:
        y0 = _front_y(a, b)
        depth_tot = {W_IN: 25.0, E_IN: 18.0}.get(a[1], 13.0 if a[0] < 0 else 23.0)
        n = max(6, int(depth_tot / dep))
        rise = max(0.25, (top - y0) / n)
        ks.tier(G, ks.split_path(a, b, ns), ctr, y0, n, dep, rise, mat=mat if (lo and mat) else ks.plain('beton'),
                base=YP - 2.8, front=1.2, back_h=1.2, aisles=ais(ns))


def _top_of(ring, y):
    G_ = None
    return [(p[0], y, p[1]) for p in kit.ring_pos(ring)[::-1]]


def blocks(G, D, frame):
    lo = G.lod == 0
    st = 10.0 if lo else 60.0
    G.part('fasady')
    for kod, top in ((46785914, 18.2), (46768505, 17.8), (46785949, 13.4), (46785957, 16.0)):
        r = _ring(D, 'ruian', kod)
        colon = kod in (46785914, 46768505)
        sk = ks.facing(r)
        ks.skirt(G, r, top, TER, ('beton_tmavy', 0.9) if colon else 'beton', step=st, frame=frame, skip=sk)
        if lo:
            g4.mullions(G, r, -3.0, top - 0.8, 4.2, 'beton_svetly' if colon else 'beton', w=1.0, off=0.45, skip=sk)
            if colon:
                g4.band(G, r, 7.2, 8.2, 'beton_svetly', off=0.5, skip=sk)
            g4.band(G, r, top - 0.8, top, 'beton_svetly', off=0.36, skip=sk)
            g4.band(G, r, 2.0, 4.5, ('sklo_tmave', 1.0), off=0.05, skip=sk)
    # vyšší střední blok západní tribuny (22 m s kolonádou) a věže 38 m
    G.part('bloky')
    wb = _ring(D, 'osm', 'w/106220817')
    ks.skirt(G, wb, 25.0, TER, 'beton', step=st, frame=frame)
    G.poly(_top_of(wb, 25.0), 'beton_tmavy')
    if lo:
        g4.mullions(G, wb, 0.5, 24.0, 3.2, 'beton_svetly', w=0.9, off=0.4)
        g4.band(G, wb, 24.0, 25.0, 'beton_svetly', off=0.42)
        # stříška nad středem západní tribuny (konzola od bloku nad sedadla)
        G.part('striska')
        G.poly([(-52.0, 24.0, 128.0), (52.0, 24.0, 128.0), (52.0, 25.4, 143.0), (-52.0, 25.4, 143.0)], 'beton_tmavy')
        G.poly([(-52.0, 24.0, 128.0), (-52.0, 25.4, 143.0), (52.0, 25.4, 143.0), (52.0, 24.0, 128.0)], ('beton_tmavy', 0.8))
        G.poly_away([(-52.0, 23.2, 128.0), (52.0, 23.2, 128.0), (52.0, 24.0, 128.0), (-52.0, 24.0, 128.0)], 'beton_svetly',
                    (0.0, 24.0, 135.0))
    for key in ('w/480849468', 'w/456174850'):
        r = _ring(D, 'osm', key)
        ks.skirt(G, r, 38.0, TER, 'cihla', step=st, frame=frame)
        G.poly(_top_of(r, 38.0), 'beton_tmavy')
        if lo:
            g4.band(G, r, 34.0, 37.0, 'sklo_tmave', off=0.05)
            g4.band(G, r, 37.0, 38.6, 'beton_svetly', off=0.1)
    # kancelářská budova na ploše
    G.part('kancelare')
    ob = _ring(D, 'ruian', 42251796)
    ks.skirt(G, ob, 8.0, TER, 'beton_svetly', step=st, frame=frame)
    G.poly(_top_of(ob, 8.0), 'plech_tmavy')
    if lo:
        g4.cells(G, ob, 1.0, 2, 3.3, 3.0, 1.6, m='sklo', off=0.06, w_frac=0.7)


def corners(G, D, frame):
    """Nízká nároží mezi tribunami: oblouk obvodu stadionu od konce jedné tribuny ke konci druhé."""
    lo = G.lod == 0
    G.part('narozi')
    outer = _ring(D, 'osm', 'r/1515375')
    P = np.asarray(kit.ring_pos(outer))
    defs = (((S_IN, W_IN), (S_IN, W_IN - 23.0), (156.0, W_IN)), ((S_IN, E_IN), (157.0, E_IN), (S_IN, E_IN + 21.0)),
            ((N_IN, E_IN), (N_IN, E_IN + 21.0), (-156.0, E_IN)), ((N_IN, W_IN), (-156.0, W_IN), (N_IN, W_IN - 23.0)))
    for ci, (I, A, B) in enumerate(defs):
        I = np.asarray(I)
        a0 = math.atan2(A[1] - I[1], A[0] - I[0])
        a1 = math.atan2(B[1] - I[1], B[0] - I[0])
        span = (a1 - a0) % (2 * math.pi)
        if span > math.pi:
            a0, a1, A, B = a1, a0, B, A
            span = 2 * math.pi - span
        sel = []
        for p in P:
            d = p - I
            if np.hypot(*d) < 4.0:
                continue
            t = (math.atan2(d[1], d[0]) - a0) % (2 * math.pi)
            if t <= span and np.hypot(*d) < 70.0:
                sel.append((t, tuple(p)))
        sel.sort()
        poly = [tuple(I), tuple(A)] + [p for _t, p in sel] + [tuple(B)]
        if kit.area2(poly) < 0:
            poly = poly[::-1]
        m = 'cihla' if ci == 1 else 'beton'
        ks.skirt(G, poly, CORNER_H, TER, m, step=10.0 if lo else 60.0, frame=frame)
        G.poly([(p[0], CORNER_H, p[1]) for p in poly[::-1]], ('beton_tmavy', 0.9))
        if lo:
            g4.band(G, poly, 2.4, 3.6, 'sklo_tmave', off=0.05)


def field(G, D, frame):
    lo = G.lod == 0
    G.part('plocha')
    ks.drape(G, kit.rect(N_IN, E_IN, S_IN, W_IN), lambda x, z: _ter_uv(frame, x, z), 0.25, ('travnik_okoli', 0.95),
             cell=24.0 if lo else 120.0)
    G.part('hriste')
    A = {a['id']: a for a in D['osm']['areas']}
    keys = ['w/478134282', 'w/478134283', 'w/478134284', 'w/478134285', 'w/478134286', 'w/478134287', 'w/478134288',
            'w/4815564']
    for key in keys:
        a = A[key]
        r = np.asarray(ks.ring_to([tuple(p) for p in a['polys'][0][0][:-1]], UV))
        c = r.mean(0)
        L = float(r[:, 0].max() - r[:, 0].min())
        Wd = float(r[:, 1].max() - r[:, 1].min())
        art = a['tags'].get('surface') == 'artificial_turf'
        y = max(_ter_uv(frame, c[0] + du * L / 2, c[1] + dv * Wd / 2) for du in (-1, 0, 1) for dv in (-1, 0, 1)) + 0.4
        ks.pitch(G, tuple(c), 0.0, y, L=L - 6.0, W=Wd - 6.0, stripes=14 if not art else 2, margin=(3.0, 3.0),
                 m='umela_trava' if art else 'travnik', m_surround='umela_trava' if art else None, goals=lo,
                 m2='umela_trava' if art else 'travnik_pruh')
        if lo:
            for su in (-1, 1):
                for sv in (-1, 1):
                    p = (c[0] + su * (L / 2 - 1.0), c[1] + sv * (Wd / 2 + 0.5))
                    G.rod((p[0], y - 0.5, p[1]), (p[0], y + 18.0, p[1]), 0.18, 'ocel_svetla', seg=4)
                    G.box((p[0], y + 18.4, p[1]), (2.4, 1.2, 0.5), 'reflektor')


def _ter_uv(frame, u, v):
    """Terén v osách stavby (u, v) -> výška nad origin."""
    x, z = XZ(u, v)
    return TER(x, z)


def build(G, ctx):
    D = ctx['data']
    F = Frame.axis(C, DEG, 0.0)
    with G.at(F):
        field(G, D, F)
        stands(G)
        blocks(G, D, F)
        corners(G, D, F)
