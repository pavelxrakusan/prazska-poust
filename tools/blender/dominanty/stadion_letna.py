"""epet ARENA (stadion AC Sparta Praha na Letné, dříve Toyota / Generali Arena).

Půdorys podle OSM (stadion r/14896251 s otvorem nad hřištěm, části tribun w/1113768000 a hlavní tribuna w/1113768001)
a RÚIAN 22155350 (výška 17,3 m), data/stadion_letna.json (fp_stadiony.py). Osy: u podél hřiště (≈ k jihu), v napříč
(+v = západ, hlavní tribuna), počátek ve středu hřiště.
- Hřiště 105 × 68 m s pruhovaným trávníkem a čarami, branky.
- Dolní prstenec tribun kolem celého hřiště (červená sedadla, na východní tribuně nápis SPARTA), mezi patry pás
  reklam a skyboxů (na hlavní tribuně prosklený), horní tribuny na čtyřech stranách (modrá sedadla), otevřené rohy.
- Plochá střecha kolem dokola (světlá, OSM roof:colour #f2f2f2) na modré ocelové konstrukci, čelní příhradový nosník,
  na obou dlouhých tribunách rampa reflektorů nad střechou, světla na čele střechy, dvě obrazovky.
- Fasáda podle obrysu OSM (hlavní tribuna obloukem do Milady Horákové), modrošedé panely, pásy oken, vstupy.
"""
import json
import math
import os

import numpy as np

import kit
import kit_g4 as g4
import kit_stad as ks
from kit import Frame, ngon

ID = 'stadion_letna'
BUDGET = 15000
SOURCE = 'vlastní model (tools/blender/dominanty/stadion_letna.py); půdorys OSM a RÚIAN, výšky RÚIAN a DMR 5G'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; RÚIAN a DMR 5G © ČÚZK, CC BY 4.0; vlastní model'

C = (6.37, -1.54)          # střed hřiště (lokální x, z)
DEG = 93.37                # osa u (podél hřiště) od +x, ≈ k jihu
UV, XZ = ks.axis_fns(C, DEG)
YP = 0.0                   # úroveň hřiště (DMR v ploše −0,9 … +0,1)
IN_U, IN_V = 57.5, 39.7    # vnitřní hrana tribun (otvor budovy OSM)
ROOF_Y = 18.4              # zadní hrana střechy (RÚIAN 17,3 m = fasáda)
ROOF_F = 20.6              # čelo střechy nad hřištěm (střecha stoupá k hřišti, podle fotek)
LOW_N, LOW_D, LOW_R, LOW_Y = 18, 0.8, 0.45, 1.0
UP_OFF = 10.5                         # horní tribuna začíná nad zadními řadami dolní (převis)
UP_Y = LOW_Y + (UP_OFF / LOW_D) * LOW_R + 3.2
UP_N, UP_D, UP_R = 14, 0.82, 0.55
ROOF_OFF = 7.5                        # čelo střechy od vnitřní hrany

VIEWS = {
    'jz': dict(target=(0.0, 6.0, 0.0), az=230, el=28, dist=330, lens=40),
    'shora': dict(target=(0.0, 0.0, 0.0), az=200, el=62, dist=380, lens=40),
    'hlavni': dict(target=(-40.0, 10.0, 0.0), az=270, el=8, dist=200, lens=40),
    'uvnitr': dict(target=(-30.0, 8.0, 0.0), az=95, el=14, dist=90, lens=24),
}
HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = json.load(open(os.path.join(HERE, 'data', ID + '.json'), encoding='utf8'))['origin']
ks.preview_terrain(ID, ORIGIN, ((-120.0, -120.0), (120.0, 120.0)), step=12.0, pad=380.0)

TER = ks.Ter(ORIGIN)


def _eye(u, v, h=1.7):
    x, z = XZ(u, v)
    return TER(x, z) + h


# srovnání s fotkami (.cache/ref/dominanty/stadion_letna, Wikimedia Commons): poloha kamery v osách stadionu (u, v)
REFS = {
    '00_front': ks.cam(XZ(38, -47), 9.0, XZ(-35, 25), 6.0, lens=22),       # z rohu východní tribuny k hlavní tribuně
    '02_inside': ks.cam(XZ(48, -44), 3.0, XZ(-5, 45), 7.0, lens=24),       # z rohu u pole k hlavní tribuně
    '04_side': ks.cam(XZ(330, 10), _eye(330, 10), XZ(60, 0), 9.0, lens=45),   # z Letenské pláně (od jihu)
    '05_inside': ks.cam(XZ(-8, 47), 13.5, XZ(-8, -40), 4.0, lens=24),        # z horní hlavní tribuny k nápisu SPARTA
}



# vnější hrana tribun (obrys OSM w/1113768000 bez vnitřní strany, v osách u, v) a blok hlavní tribuny za horní
# tribunou (OSM w/1113768001 od v = 63 m dál, kanceláře a skyboxy)
STAND_RING = [(-80.5, -27.5), (-53.2, -61.5), (72.8, -61.9), (78.8, -21.3), (78.6, 63.1), (-80.5, 62.4)]
MAIN_RING = [(-38.8, 63.0), (37.0, 63.0), (37.0, 77.0), (-38.8, 77.0)]


def _rings(D):
    """Obrysy v osách (u, v): celý stadion (OSM r/14896251, vnější prstenec), tribuny, blok hlavní tribuny."""
    A = {a['id']: a for a in D['osm']['areas']}
    outer = ks.ring_to([tuple(p) for p in A['r/14896251']['polys'][0][0][:-1]], UV)
    return [outer, STAND_RING, MAIN_RING]


def tiers(G):
    lo = G.lod == 0
    ctr = (0.0, 0.0)
    # dolní prstenec (zkosené rohy)
    G.part('tribuna_dolni')
    ch = 7.0
    path = [(-IN_U + ch, -IN_V), (IN_U - ch, -IN_V), (IN_U, -IN_V + ch), (IN_U, IN_V - ch), (IN_U - ch, IN_V),
            (-IN_U + ch, IN_V), (-IN_U, IN_V - ch), (-IN_U, -IN_V + ch)]
    # východní strana (−v) rozdělená na sloupce písma SPARTA
    east = ks.split_path(path[0], path[1], 44 if lo else 1)
    P = east + path[2:]
    nE = len(east) - 1
    def base(i, k):
        return 'sedadla_ruzova' if (k < 4 or (i // 7) % 3 == 1) else ('sedadla_cervena', 1.0 + 0.05 * math.sin(i * 1.7))
    mat = ks.lettered('SPARTA', base, ('sedadla_zluta', 0.95), 0, nE, 1, 14) if lo else base
    aisles = []
    if lo:
        for i in range(nE):
            if i % 6 == 2:
                aisles.append((i, 0.5))
        for i in range(nE, len(P)):
            n_a = 9 if i == nE + 3 else (6 if i in (nE + 1, nE + 5) else 1)
            for t in range(n_a):
                aisles.append((i, (t + 0.5) / n_a))
    vom = [(i, 0.5, 10) for i in range(nE + 1, len(P), 2)] if lo else None
    ks.tier(G, P, ctr, LOW_Y, LOW_N, LOW_D, LOW_R, mat=mat, closed=True, base=YP, front=1.0, back_h=4.2,
            m_back=('ocel_modra', 0.9), aisles=aisles, vom=vom)
    # pás reklam pod horní tribunou (červený s bílými poli)
    if lo:
        G.part('reklamy')
        for i in range(len(P)):
            a, b = np.asarray(P[i]), np.asarray(P[(i + 1) % len(P)])
            q = ks.offset_path([a, b], UP_OFF - 0.08, ctr)
            y0 = UP_Y - 1.3
            G.poly_away([(q[0][0], y0, q[0][1]), (q[1][0], y0, q[1][1]), (q[1][0], y0 + 0.9, q[1][1]),
                         (q[0][0], y0 + 0.9, q[0][1])], ('cervena', 1.0), (0, y0, 0))
    # horní tribuny (4 strany, otevřené rohy)
    G.part('tribuny_horni')
    gap = 9.0
    sides = {
        'vychod': [(-IN_U + gap, -IN_V), (IN_U - gap, -IN_V)],
        'zapad': [(IN_U - gap, IN_V), (-IN_U + gap, IN_V)],
        'sever': [(-IN_U, IN_V - gap), (-IN_U, -IN_V + gap)],
        'jih': [(IN_U, -IN_V + gap), (IN_U, IN_V - gap)],
    }
    for nm, pth in sides.items():
        L = float(np.hypot(*(np.subtract(pth[1], pth[0]))))
        na = int(L / 12) if lo else 0
        ks.tier(G, pth, ctr, UP_Y, UP_N, UP_D, UP_R, mat=ks.plain('sedadla_modra', 0.05), off0=UP_OFF,
                base=UP_Y - 1.4, front=1.1, back_h=1.2, m_front=('ocel_modra', 1.0),
                aisles=[(0, (k + 0.5) / na) for k in range(na)] if na else None,
                vom=[(0, (k + 1) / na, 4) for k in range(na - 1)] if na > 1 else None)
    # skyboxy hlavní tribuny (+v): prosklená zadní stěna dolní tribuny pod převisem horní
    G.part('skyboxy')
    a, b = ks.offset_path([(-IN_U + gap, IN_V), (IN_U - gap, IN_V)], LOW_N * LOW_D - 0.06, ctr)
    y0 = LOW_Y + (LOW_N - 1) * LOW_R + 0.3
    G.poly_away([(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y0 + 3.6, b[1]), (a[0], y0 + 3.6, a[1])], 'sklo_tmave', (0, y0, 0))
    if lo:
        for k in range(1, 18):
            p = a + (b - a) * k / 18
            G.box((p[0], y0, p[1] + 0.05), (0.25, 3.6, 0.2), 'ocel_modra')


def roof(G, ring3):
    lo = G.lod == 0
    G.part('strecha')
    ctr = (0.0, 0.0)
    fr = [(-IN_U - ROOF_OFF, -IN_V - ROOF_OFF), (IN_U + ROOF_OFF, -IN_V - ROOF_OFF), (IN_U + ROOF_OFF, IN_V + ROOF_OFF),
          (-IN_U - ROOF_OFF, IN_V + ROOF_OFF)]
    # mírný spád střechy ven
    ks.annulus(G, ring3, fr, ctr, ROOF_Y - 0.6, ROOF_F, 'membrana', n=48 if lo else 16)
    ks.annulus(G, ring3, fr, ctr, ROOF_Y - 2.0, ROOF_F - 1.5, ('ocel_modra', 0.7), n=24 if lo else 8, down=True)
    # čelo střechy (modrý plech) a světla
    for i in range(4):
        a, b = np.asarray(fr[i]), np.asarray(fr[(i + 1) % 4])
        G.poly_away([(a[0], ROOF_F - 1.5, a[1]), (b[0], ROOF_F - 1.5, b[1]), (b[0], ROOF_F + 0.3, b[1]),
                     (a[0], ROOF_F + 0.3, a[1])], 'ocel_modra', (0, ROOF_F, 0))
        if lo:
            L = float(np.hypot(*(b - a)))
            ks.light_bar(G, a + (b - a) * 0.03, b - (b - a) * 0.03, ROOF_F - 2.6, ctr, int(L / 9), w=0.8, h=0.6)
    if lo:
        # příhradový nosník na čele střechy (modrá ocel) – horní pás nad střechou
        G.part('strecha_konstrukce')
        for i in range(4):
            a, b = np.asarray(fr[i]), np.asarray(fr[(i + 1) % 4])
            L = float(np.hypot(*(b - a)))
            n = int(L / 6)
            d = ks.offset_path([a, b], 2.2, ctr)
            for k in range(n + 1):
                p = a + (b - a) * k / n
                q = d[0] + (d[1] - d[0]) * k / n
                G.rod((p[0], ROOF_F + 0.3, p[1]), (p[0], ROOF_F + 2.0, p[1]), 0.12, 'ocel_modra', seg=3)
                if k < n:
                    p2 = a + (b - a) * (k + 1) / n
                    G.rod((p[0], ROOF_F + 2.0, p[1]), (p2[0], ROOF_F + 0.3, p2[1]), 0.08, 'ocel_modra', seg=3)
                    G.rod((q[0], ROOF_F + 0.25, q[1]), (p[0], ROOF_F + 2.0, p[1]), 0.08, 'ocel_modra', seg=3)
            G.rod((a[0], ROOF_F + 2.0, a[1]), (b[0], ROOF_F + 2.0, b[1]), 0.18, 'ocel_modra', seg=4)
    # rampy reflektorů nad dlouhými tribunami
    G.part('reflektory')
    for sg in (1, -1):
        v = sg * (IN_V + ROOF_OFF + 6.0)
        a, b = (-IN_U + 6, v), (IN_U - 6, v)
        y0, y1 = ROOF_F - 1.4, ROOF_F + 4.5
        n = 8 if lo else 2
        for k in range(n + 1):
            u = a[0] + (b[0] - a[0]) * k / n
            G.rod((u, y0 - 0.3, v), (u, y1, v), 0.25, 'ocel_svetla', seg=4)
        G.box((0.0, y1, v), (b[0] - a[0] + 2, 0.5, 1.0), 'ocel_svetla')
        if lo:
            ks.light_bar(G, (a[0], v - sg * 0.8), (b[0], v - sg * 0.8), y1 - 1.2, (0.0, 0.0), 26, w=1.2, h=1.0)
            G.rod((a[0], y1 - 1.0, v), (b[0], y1 - 1.0, v), 0.12, 'ocel_svetla', seg=3)
        else:
            G.box((0.0, y1 - 1.2, v - sg * 0.8), (b[0] - a[0], 1.0, 0.5), 'reflektor')
    # obrazovky na čelech krátkých tribun
    G.part('obrazovky')
    for sg in (1, -1):
        u = sg * (IN_U + ROOF_OFF - 0.3)
        with G.at(Frame.axis((u, -IN_V * 0.55), 0)):
            G.box((0, ROOF_F - 7.5, 0), (0.6, 5.0, 9.0), 'obrazovka')
            G.box((0, ROOF_F - 2.5, 0), (0.4, 1.0, 0.6), 'ocel_modra')


ANNEX_Y = 5.2


def facade(G, rings, frame, ter):
    """Fasáda tribun (do střechy), nízké přístavby kolem (1 podlaží, plochá střecha) a blok hlavní tribuny."""
    lo = G.lod == 0
    outer, ring3, main = rings
    G.part('fasada')
    top = ROOF_Y - 0.6
    # nad přístavbami otevřená zadní strana tribun: tmavá ocel, sloupy, prosklený pás pod střechou, reklamní plachty
    ks.skirt(G, ring3, top, ter, 'ocel_tmava', step=8.0, frame=frame)
    g4.band(G, ring3, top - 2.2, top - 0.4, 'polykarbonat', off=0.1)
    if lo:
        g4.mullions(G, ring3, ANNEX_Y, top, 7.0, 'ocel_svetla', w=0.4, off=0.25)
        for p, q, n in g4.out_edges(ring3):
            L = float(np.hypot(*(q - p)))
            t = (q - p) / L
            for k in range(int(L / 24)):
                c = p + t * (12 + 24 * k) + n * 0.32
                a, b = c - t * 4.0, c + t * 4.0
                m = ('cervena', 1.0) if k % 2 == 0 else ('sedadla_bila', 1.0)
                G.poly([(b[0], ANNEX_Y + 1.0, b[1]), (a[0], ANNEX_Y + 1.0, a[1]), (a[0], ANNEX_Y + 6.0, a[1]),
                        (b[0], ANNEX_Y + 6.0, b[1])], m)
    G.part('pristavby')
    ks.skirt(G, outer, ANNEX_Y, ter, ('beton', 0.95), step=8.0, frame=frame)
    ks.annulus(G, outer, ring3, (0.0, 0.0), ANNEX_Y, ANNEX_Y, ('plech', 1.0), n=32 if lo else 12)
    if lo:
        g4.band(G, outer, 1.0, 3.8, 'sklo', off=0.08)
        g4.mullions(G, outer, 0.3, ANNEX_Y, 5.0, 'ocel_svetla', w=0.25, off=0.14)
    G.part('hlavni_tribuna')
    ks.skirt(G, main, ROOF_Y + 0.2, ter, ('ocel_modra', 0.85), step=8.0, frame=frame)
    r = kit.ring_pos(main)
    G.poly([(p[0], ROOF_Y + 0.2, p[1]) for p in r[::-1]], 'membrana')
    g4.band(G, main, ANNEX_Y + 0.6, ANNEX_Y + 3.4, 'sklo', off=0.08)
    g4.band(G, main, 10.0, 15.8, 'sklo_tmave', off=0.08)
    if lo:
        g4.mullions(G, main, ANNEX_Y, ROOF_Y, 3.0, 'ocel_svetla', w=0.18, off=0.14)
        g4.floor_lines(G, main, ANNEX_Y, ROOF_Y, 3.6, m='ocel_modra')


def build(G, ctx):
    D = ctx['data']
    ter = ks.Ter(ctx['man']['origin'])
    F = Frame.axis(C, DEG, 0.0)
    rings = _rings(D)
    with G.at(F):
        G.part('hriste')
        ks.pitch(G, (0.0, 0.0), 0.0, YP + 0.05, margin=(IN_U - 52.5, IN_V - 34.0), stripes=18)
        tiers(G)
        roof(G, rings[1])
        facade(G, rings, F, ter)
