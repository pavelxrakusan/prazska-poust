"""Fortuna Arena (stadion SK Slavia Praha v Edenu, Vršovice).

Půdorys podle OSM (stadion r/4143072 s otvorem nad hřištěm, hotel Iris Eden w/1125941788, hřiště w/310060363)
a RÚIAN 27290310 (okap 24,8 m, hřeben 26,9 m) a 27841006 (hotel, 20,5 / 23,3 m), data/stadion_eden.json
(fp_stadiony.py). Osy: u podél hřiště (≈ k jihu), v napříč (+v = západ, hlavní tribuna do Vladivostocké).
- Strmá uzavřená mísa: dolní a horní prstenec tribun kolem dokola se zaoblenými rohy, všechna sedadla červená, sektor
  hostů v jihovýchodním rohu bílý, mezi patry pás skyboxů.
- Střecha přes celé tribuny (světlý plech), vnitřní čelo červené se světly, vnější okraj stříbrný zaoblený s přesahem.
- Fasáda do Vladivostocké a k hotelu: tmavě červené panely s okny po patrech, šedý parter s obchody, čtyři velké
  plachty s legendami klubu; východ a jih: pohledový beton s pilíři a šikmými vzpěrami.
- Hřiště 105 × 68 m, pruhovaný trávník, čáry a branky.
"""
import json
import math
import os

import numpy as np

import kit
import kit_g4 as g4
import kit_stad as ks
from kit import Frame

ID = 'stadion_eden'
BUDGET = 15000
SOURCE = 'vlastní model (tools/blender/dominanty/stadion_eden.py); půdorys OSM a RÚIAN, výšky RÚIAN a DMR 5G'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; RÚIAN a DMR 5G © ČÚZK, CC BY 4.0; vlastní model'

C = (2.52, 1.38)
DEG = 101.8
UV, XZ = ks.axis_fns(C, DEG)
YP = 0.0
IN = (-59.8, -41.2, 60.1, 43.3)        # vnitřní hrana tribun (u0, v0, u1, v1)
CR = 14.0                              # poloměr rohů mísy
LOW_N, LOW_D, LOW_R, LOW_Y = 20, 0.8, 0.46, 1.1
UP_OFF = 13.0
UP_Y = LOW_Y + (UP_OFF / LOW_D) * LOW_R + 3.6
UP_N, UP_D, UP_R = 16, 0.82, 0.62
ROOF_B, ROOF_F = 24.8, 26.9            # RÚIAN okap (vnější hrana) a hřeben (čelo nad hřištěm)
ROOF_OFF = 3.0

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = json.load(open(os.path.join(HERE, 'data', ID + '.json'), encoding='utf8'))['origin']
ks.preview_terrain(ID, ORIGIN, ((-120.0, -120.0), (120.0, 120.0)), step=10.0, pad=200.0)
TER = ks.Ter(ORIGIN)


def _eye(u, v, h=1.7):
    x, z = XZ(u, v)
    return TER(x, z) + h


VIEWS = {
    'jz': dict(target=(0.0, 8.0, 0.0), az=235, el=28, dist=340, lens=40),
    'shora': dict(target=(0.0, 0.0, 0.0), az=200, el=62, dist=400, lens=40),
    'vychod': dict(target=(0.0, 12.0, 0.0), az=80, el=10, dist=260, lens=40),
    'uvnitr': dict(target=(0.0, 8.0, 0.0), az=260, el=16, dist=70, lens=22),
}
REFS = {
    '00_aerial': ks.cam(XZ(30, 175), _eye(30, 175, 12.0), XZ(5, 80), 14.0, lens=24),     # z lávky OC Eden na Vladivostockou
    '01_side': ks.cam(XZ(-150, 70), _eye(-150, 70), XZ(-90, 40), 14.0, lens=20),        # roh u hotelu (od severozápadu)
    '02_inside': ks.cam(XZ(10, 62), 20.0, XZ(0, -40), 6.0, lens=22),                     # z horní hlavní tribuny
    '03_side': ks.cam(XZ(40, -190), _eye(40, -190), XZ(20, -60), 12.0, lens=28),         # východní strana z parkoviště
    '04_front': ks.cam(XZ(-40, 140), _eye(-40, 140), XZ(10, 80), 14.0, lens=24),         # průčelí s plachtami
}


def _rings(D):
    A = {a['id']: a for a in D['osm']['areas']}
    outer = ks.ring_to([tuple(p) for p in A['r/4143072']['polys'][0][0][:-1]], UV)
    hotel = ks.ring_to([tuple(p) for p in A['w/1125941788']['polys'][0][0][:-1]], UV)
    return kit.simplify_ring(outer, 0.4), hotel


def _side(n):
    """Strana fasády podle normály ven (u, v): 'z' západ (hlavní), 's' sever (hotel), jinak beton."""
    if n[1] > 0.55:
        return 'z'
    if n[0] < -0.55:
        return 's'
    return 'b'


def bowl(G):
    lo = G.lod == 0
    ctr = ((IN[0] + IN[2]) / 2, (IN[1] + IN[3]) / 2)
    path = ks.rrect(IN[2] - IN[0], IN[3] - IN[1], CR, n=4 if lo else 2, c=ctr)
    nP = len(path)

    def low(i, k):
        a = math.atan2(path[i][1] - ctr[1], path[i][0] - ctr[0])
        if -1.35 < a < -0.75:                    # sektor hostů (jihovýchodní roh)
            return ('sedadla_bila', 0.92)
        return ('sedadla_cervena', 1.0 + 0.04 * math.sin(i * 1.3))
    G.part('tribuny_dolni')
    aisles = [(i, 0.5) for i in range(nP) if lo and i % 2 == 0]
    ks.tier(G, path, ctr, LOW_Y, LOW_N, LOW_D, LOW_R, mat=low, closed=True, base=YP, front=1.1, back_h=4.4,
            m_back='sklo_tmave', aisles=aisles, vom=[(i, 0.5, 12) for i in range(1, nP, 3)] if lo else None)
    G.part('tribuny_horni')
    ks.tier(G, path, ctr, UP_Y, UP_N, UP_D, UP_R, mat=ks.plain('sedadla_cervena', 0.04), off0=UP_OFF, closed=True,
            base=UP_Y - 1.6, front=1.1, back_h=1.4, m_front=('cervena', 0.85), m_back='beton_tmavy',
            aisles=[(i, 0.5) for i in range(nP) if lo and i % 2 == 1])
    return path, ctr


def roof(G, outer, path, ctr):
    lo = G.lod == 0
    G.part('strecha')
    fr = ks.offset_path(path, ROOF_OFF, ctr, closed=True)
    ov = kit.offset_ring(outer, -2.5) or outer
    ks.annulus(G, ov, fr, ctr, ROOF_B, ROOF_F, 'plech', n=64 if lo else 12)
    ks.annulus(G, ov, fr, ctr, ROOF_B - 1.6, ROOF_F - 2.0, ('beton_tmavy', 0.8), n=32 if lo else 8, down=True)
    # vnitřní čelo (červené) se světly
    for i in range(len(fr)):
        a, b = fr[i], fr[(i + 1) % len(fr)]
        G.poly_away([(a[0], ROOF_F - 2.0, a[1]), (b[0], ROOF_F - 2.0, b[1]), (b[0], ROOF_F + 0.2, b[1]),
                     (a[0], ROOF_F + 0.2, a[1])], 'cervena', (ctr[0], ROOF_F, ctr[1]))
        if lo:
            L = float(np.hypot(*(np.subtract(b, a))))
            if L > 8:
                ks.light_bar(G, a, b, ROOF_F - 3.0, ctr, max(1, int(L / 10)), w=0.8, h=0.6)
    # vnější zaoblený stříbrný okraj (dvě šikmé plochy = oblý profil)
    G.part('strecha_okraj')
    o1 = kit.offset_ring(outer, -3.2) or outer
    ks.annulus(G, o1, ov, ctr, ROOF_B - 0.9, ROOF_B, 'ocel_svetla', n=64 if lo else 12)
    if lo:
        ks.annulus(G, o1, outer, ctr, ROOF_B - 0.9, ROOF_B - 2.0, ('ocel_svetla', 0.8), n=64, down=True)


def facade(G, outer, hotel, frame):
    lo = G.lod == 0
    top = ROOF_B - 2.0
    G.part('fasada')
    E = g4.out_edges(outer)
    sides = [_side(n) for _p, _q, n in E]

    def sk(*want):
        return lambda i: sides[i] not in want
    ks.skirt(G, outer, top, TER, lambda i: 'panel_bordo' if sides[i] in 'zs' else 'beton', step=10.0 if lo else 40.0,
             frame=frame)
    # parter (šedý obklad, výlohy)
    if lo:
        g4.band(G, outer, 0.2, 4.6, 'sklo', off=0.08, skip=sk('z', 's'))
        g4.band(G, outer, 4.6, 5.4, 'beton_svetly', off=0.1, skip=sk('z', 's'))
    if lo:
        g4.cells(G, outer, 5.8, 5, 3.3, 3.0, 1.6, m='sklo_tmave', off=0.08, w_frac=0.5, skip=sk('z', 's'))
        # červené linky v panelech
        for f in range(5):
            g4.band(G, outer, 7.7 + f * 3.3, 7.85 + f * 3.3, ('cervena', 1.15), off=0.09, skip=sk('z', 's'))
        # beton: pilíře a šikmé vzpěry tribun
        g4.mullions(G, outer, 0.0, top, 9.0, 'beton_svetly', w=0.9, off=0.3, skip=sk('b'))
        g4.band(G, outer, 6.2, 7.0, 'beton_svetly', off=0.25, skip=sk('b'))
        g4.band(G, outer, 0.2, 3.6, ('sklo', 0.9), off=0.05, skip=sk('b'))
        for i, (p, q, n) in enumerate(E):
            if sides[i] != 'b':
                continue
            L = float(np.hypot(*(q - p)))
            t = (q - p) / L
            for k in range(int(L / 9)):
                a = p + t * (9 * k + 0.5) + n * 0.35
                b = p + t * (9 * k + 8.5) + n * 0.35
                G.rod((a[0], 7.0, a[1]), (b[0], top - 1.0, b[1]), 0.25, 'beton_svetly', seg=4)
        # plachty s legendami (šedé) na západní fasádě
        G.part('plachty')
        def west_at(u):
            for i, (p, q, n) in enumerate(E):
                if sides[i] == 'z' and min(p[0], q[0]) <= u <= max(p[0], q[0]) and abs(q[0] - p[0]) > 1e-6:
                    t = (u - p[0]) / (q[0] - p[0])
                    return p + (q - p) * t, (q - p) / float(np.hypot(*(q - p))), n
            return None
        for uc, w in ((-52.0, 6.0), (-36.0, 7.5), (-18.0, 7.5), (0.0, 7.5), (18.0, 7.5)):
            r = west_at(uc)
            if r is None:
                continue
            c, t, n = r
            c = c + n * 0.75
            a, b = c - t * w, c + t * w
            G.poly_away([(a[0], 6.5, a[1]), (b[0], 6.5, b[1]), (b[0], 19.5, b[1]), (a[0], 19.5, a[1])], 'plachta',
                        (c[0] - n[0], 12.0, c[1] - n[1]))
        r = west_at(-30.0)
        p, t, n = r if r else (E[0][0], np.array([1.0, 0.0]), E[0][2])
        L = 0.0
        c = p + n * 0.4
        with G.at(Frame.axis(tuple(c), math.degrees(math.atan2(t[1], t[0])), top + 2.4)):
            G.box((0, 0, 0), (24.0, 2.2, 0.4), 'sedadla_bila')
    G.part('hotel')
    ks.skirt(G, hotel, 20.5, TER, 'panel_bordo', step=8.0 if lo else 40.0, frame=frame)
    r = kit.ring_pos(hotel)
    G.poly([(p[0], 20.5, p[1]) for p in r[::-1]], 'plech_tmavy')
    if lo:
        g4.band(G, hotel, 0.4, 4.4, 'sklo', off=0.08)
        g4.cells(G, hotel, 5.2, 5, 3.0, 2.6, 1.7, m='sklo_tmave', off=0.08, w_frac=0.55)


def build(G, ctx):
    D = ctx['data']
    outer, hotel = _rings(D)
    F = Frame.axis(C, DEG, 0.0)
    with G.at(F):
        G.part('hriste')
        ks.pitch(G, (0.0, 0.0), 0.0, YP + 0.05, margin=(5.0, 5.0), stripes=20)
        G.part('okoli_hriste')
        g4.flat(G, kit.rect(IN[0], IN[1], IN[2], IN[3]), YP + 0.02, ('travnik_pruh', 0.9))
        path, ctr = bowl(G)
        roof(G, outer, path, ctr)
        facade(G, outer, hotel, F)
