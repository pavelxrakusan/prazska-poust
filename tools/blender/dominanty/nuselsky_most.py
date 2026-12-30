"""Nuselský most (Praha, 1973, 485 m, šest jízdních pruhů nahoře a trasa metra C uvnitř komorového nosníku),
přepracováno podle fotek: předpjatý komorový nosník **stálé výšky** (fotky 02 a 03: bez náběhů), široké konzoly
desky s hustými příčnými žebry na podhledu (fotka 01), čtyři pilíře ze dvou štíhlých stěnových sloupů s rýhami
(fotky 01, 03), vysoké zakřivené zábrany na okrajích, sloupy osvětlení, středový pás, svodidla a značení, čela
s portály metra. Pilíře stojí na terénu údolí (DMR 5G, kit_g4.terrain_h), náhled v Blenderu ukazuje skutečné údolí.
Osa, délka a poloha pilířů z IPR Praha „Mosty 3D“ (CC BY 4.0); šířka 26,5 m a výška nosníku podle fotek a popisu
mostu (výška nosníku ~6,6 m je odhad z poměru k pilířům na fotce 02)."""
import math

import numpy as np

import kit
import kit_g4 as g4
from kit import Frame, rect

ID = 'nuselsky_most'
SOURCE = 'vlastní model; osa, rozpětí a výšky z IPR Praha „Mosty 3D“ (CC BY 4.0), terén DMR 5G (ČÚZK)'
BUDGET = 25000
ORIGIN = (1511.2, 194.38, -8520.8)
CEN = (-0.17, 14.53)
ANG = 96.34
U0, U1 = -281.0, 279.5
PIERS = [-181.4, -66.2, 48.9, 164.4]
Y_TOP = 41.0
HALF = 13.25                     # polovina šířky desky (26,5 m)
BOX_T, BOX_B = 7.6, 6.6          # polovina šířky komory nahoře / dole
DEPTH = 6.6                      # výška nosníku (odhad z fotek)
Y_BOT = Y_TOP - DEPTH
COL_U, COL_V, COL_GAP = 3.0, 2.3, 5.2   # polovina rozměru sloupu podél / napříč, vzdálenost os od středu


def _cam(cam_xz, eye, tgt):
    cx, cz = cam_xz
    tx, ty, tz = tgt
    cy = _ter(cx, cz) + eye
    dx, dy, dz = cx - tx, cy - ty, cz - tz
    d = math.sqrt(dx * dx + dy * dy + dz * dz)
    return dict(target=(tx, ty, tz), az=math.degrees(math.atan2(dx, -dz)) % 360, el=math.degrees(math.asin(dy / d)), dist=d)


def _ter(x, z):
    h = g4.terrain_h(ORIGIN[0] + x, ORIGIN[2] + z)
    return (h - ORIGIN[1]) if h is not None else 0.0


def _w(u, v=0.0):
    a = math.radians(ANG)
    return (CEN[0] + u * math.cos(a) - v * math.sin(a), CEN[1] + u * math.sin(a) + v * math.cos(a))


VIEWS = {
    'bok': dict(target=(0, 22, 15), az=272, el=6, dist=620, lens=50),
    'jz': dict(target=(0, 22, 15), az=215, el=14, dist=560, lens=45),
    'pilire': dict(target=(_w(-66.2)[0], 18, _w(-66.2)[1]), az=250, el=4, dist=90, lens=30),
    'paluba': dict(target=(0, 41, 15), az=170, el=18, dist=110, lens=40),
}
REFS = {'00_aerial': dict(_cam((-260, -330), 75.0, (40, 26, 120)), lens=30),
        '01_side': dict(_cam(_w(-145, -17), 1.7, (_w(-181.4, 2)[0], 30, _w(-181.4, 2)[1])), lens=16),
        '02_side': dict(target=(0, 25, 30), az=292, el=2.6, dist=2900, lens=210),
        '03_front': dict(_cam(_w(-300, -75), 4.0, (_w(-30, 0)[0], 34, _w(-30, 0)[1])), lens=30)}

ext = ((-60.0, -300.0), (60.0, 320.0))
g4.preview_terrain(ID, ORIGIN, ext, step=8.0, pad=260.0)


def build(G, ctx):
    lo = G.lod == 0
    with G.at(Frame.axis(CEN, ANG)):
        # --- nosník: komora stálé výšky + konzoly desky
        G.part('nosnik')
        sec = [(-HALF, Y_TOP), (HALF, Y_TOP), (HALF, Y_TOP - 0.45), (BOX_T, Y_TOP - 1.05), (BOX_B, Y_BOT), (-BOX_B, Y_BOT),
               (-BOX_T, Y_TOP - 1.05), (-HALF, Y_TOP - 0.45)]
        n = len(sec)
        for j in range(n):
            k = (j + 1) % n
            a, b = sec[j], sec[k]
            mt = ('beton', 1.02) if j in (0,) else (('beton', 0.86) if j in (2, 6) else ('beton', 0.95))
            g4.poly_out(G, [(U0, a[1], a[0]), (U0, b[1], b[0]), (U1, b[1], b[0]), (U1, a[1], a[0])], mt, (0.0, Y_TOP - 3.0, 0.0))
        # okrajová římsa (světlý pás na čele konzoly, fotka 03)
        for sg in (-1, 1):
            G.poly_away([(U0, Y_TOP - 0.55, sg * (HALF + 0.05)), (U1, Y_TOP - 0.55, sg * (HALF + 0.05)),
                         (U1, Y_TOP + 0.25, sg * (HALF + 0.05)), (U0, Y_TOP + 0.25, sg * (HALF + 0.05))], ('beton', 1.12), (0, Y_TOP, 0))
        # čela s portály metra
        for u, sg in ((U0, -1), (U1, 1)):
            g4.poly_out(G, [(u, y, v) for v, y in sec], 'beton_tmavy', (u - sg * 5, Y_TOP - 3, 0.0))
            for vc in (-3.0, 3.0):
                g4.poly_out(G, [(u + sg * 0.05, Y_BOT + 0.6, vc - 2.4), (u + sg * 0.05, Y_BOT + 0.6, vc + 2.4),
                                (u + sg * 0.05, Y_BOT + 4.8, vc + 2.4), (u + sg * 0.05, Y_BOT + 4.8, vc - 2.4)], 'cerna',
                            (u - sg * 5, Y_TOP - 3, vc))
        if lo:
            # příčná žebra pod konzolami (fotka 01): po 3 m
            G.part('zebra')
            u = U0 + 1.5
            while u < U1 - 1.0:
                for sg in (-1, 1):
                    v0, v1 = sg * (BOX_T + 0.1), sg * (HALF - 0.4)
                    q = [(u - 0.2, Y_TOP - 0.45, v1), (u + 0.2, Y_TOP - 0.45, v1), (u + 0.2, Y_TOP - 1.35, v0), (u - 0.2, Y_TOP - 1.35, v0)]
                    # spodní plocha žebra (šikmá) + dva boky (trojúhelníky)
                    G.poly_away(q, ('beton', 0.82), (u, Y_TOP + 2, (v0 + v1) / 2))
                    for uu in (u - 0.2, u + 0.2):
                        G.poly_away([(uu, Y_TOP - 0.45, v1), (uu, Y_TOP - 1.35, v0), (uu, Y_TOP - 0.45, v0)], ('beton', 0.88),
                                    (u + (u - uu) * 5, Y_TOP - 0.8, (v0 + v1) / 2))
                u += 3.0
            # pracovní spáry lamel na bocích komory (svislé tmavší pásy po 6 m, fotka 01)
            u = U0 + 3.0
            while u < U1 - 3:
                for sg in (-1, 1):
                    v = sg * (BOX_B + (BOX_T - BOX_B) * 0.5 + 0.06)
                    G.poly_away([(u - 0.06, Y_BOT + 0.2, sg * (BOX_B + 0.06)), (u + 0.06, Y_BOT + 0.2, sg * (BOX_B + 0.06)),
                                 (u + 0.06, Y_TOP - 1.2, sg * (BOX_T + 0.02)), (u - 0.06, Y_TOP - 1.2, sg * (BOX_T + 0.02))],
                                ('beton_tmavy', 0.95), (u, Y_TOP - 3, 0))
                u += 6.0
        # --- vozovka
        G.part('vozovka')
        g4.flat(G, rect(U0, -HALF + 1.6, U1, HALF - 1.6), Y_TOP + 0.06, ('asfalt', 0.95))
        G.prism(rect(U0, -0.6, U1, 0.6), Y_TOP, Y_TOP + 0.9, 'beton', mtop='zelen')        # středový pás
        for v0, v1 in ((-HALF + 0.1, -HALF + 1.6), (HALF - 1.6, HALF - 0.1)):               # chodníky
            G.prism(rect(U0, v0, U1, v1), Y_TOP, Y_TOP + 0.3, 'beton', mtop=('beton', 1.1))
        if lo:
            for off in (-8.0, -4.6, 4.6, 8.0):
                u = U0 + 6
                while u < U1 - 12:
                    g4.flat(G, rect(u, off - 0.08, u + 4.0, off + 0.08), Y_TOP + 0.09, 'bila_znacka')
                    u += 12.0
            for off in (-HALF + 1.9, -1.1, 1.1, HALF - 1.9):
                g4.flat(G, rect(U0, off - 0.1, U1, off + 0.1), Y_TOP + 0.09, 'bila_znacka')
            for sg in (-1, 1):            # svodidla u chodníků
                v = sg * (HALF - 1.7)
                G.prism(rect(U0, v - 0.08, U1, v + 0.08), Y_TOP + 0.5, Y_TOP + 0.85, 'ocel_svetla', top=True)
            # vysoké zakřivené zábrany (fotka 03): sloupky po 2,5 m, ohyb dovnitř, pletivo jako průhledný pás
            G.part('zabrany')
            u = U0 + 1.0
            while u < U1 - 1.0:
                for sg in (-1, 1):
                    v = sg * (HALF - 0.1)
                    G.rod((u, Y_TOP + 0.3, v), (u, Y_TOP + 2.2, v), 0.05, 'ocel', seg=3)
                    G.rod((u, Y_TOP + 2.2, v), (u, Y_TOP + 3.0, v - sg * 0.8), 0.05, 'ocel', seg=3)
                u += 2.5
            for sg in (-1, 1):
                v = sg * (HALF - 0.1)
                G.poly_away([(U0, Y_TOP + 0.3, v), (U1, Y_TOP + 0.3, v), (U1, Y_TOP + 2.2, v), (U0, Y_TOP + 2.2, v)],
                            ('sklo', 1.25), (0, Y_TOP + 1, 0))
                G.poly_away([(U0, Y_TOP + 2.2, v), (U1, Y_TOP + 2.2, v), (U1, Y_TOP + 3.0, v - sg * 0.8), (U0, Y_TOP + 3.0, v - sg * 0.8)],
                            ('sklo', 1.25), (0, Y_TOP - 5, 0))
                G.rod((U0, Y_TOP + 1.1, v), (U1, Y_TOP + 1.1, v), 0.06, 'ocel_svetla', seg=3)
            G.part('osvetleni')
            u = U0 + 12
            while u < U1 - 10:
                for sg in (-1, 1):
                    v = sg * (HALF - 1.0)
                    G.rod((u, Y_TOP + 0.3, v), (u, Y_TOP + 9.0, v), 0.11, 'ocel_svetla', seg=4)
                    G.rod((u, Y_TOP + 9.0, v), (u, Y_TOP + 9.4, v - sg * 1.2), 0.07, 'ocel_svetla', seg=3)
                    G.box((u, Y_TOP + 9.1, v - sg * 1.4), (0.7, 0.25, 0.45), 'sklo')
                u += 26.0
        # --- pilíře: dvojice stěnových sloupů na terénu
        G.part('pilire')
        for p in PIERS:
            for sg in (-1, 1):
                vc = sg * COL_GAP
                fp = [(p - COL_U, vc - COL_V), (p + COL_U, vc - COL_V), (p + COL_U, vc + COL_V), (p - COL_U, vc + COL_V)]
                gw = min(_ter(*_w(a, b)) for a, b in fp) - 1.0
                r0 = rect(p - COL_U - 0.4, vc - COL_V - 0.25, p + COL_U + 0.4, vc + COL_V + 0.25)
                r1 = rect(p - COL_U, vc - COL_V, p + COL_U, vc + COL_V)
                G.frustum(r0, gw, r1, Y_BOT, ('beton', 0.98), top=False)
                if lo:
                    # svislé rýhy (fotka 01): tmavé pásy na širších stranách
                    for du in (-1.2, 0.0, 1.2):
                        for s2 in (-1, 1):
                            vv = vc + s2 * (COL_V + 0.03)
                            G.poly_away([(p + du - 0.12, gw + 2, vv), (p + du + 0.12, gw + 2, vv), (p + du + 0.12, Y_BOT - 0.3, vv),
                                         (p + du - 0.12, Y_BOT - 0.3, vv)], ('beton_tmavy', 0.9), (p, Y_BOT - 10, vc))
                    G.prism(rect(p - COL_U - 1.2, vc - COL_V - 1.0, p + COL_U + 1.2, vc + COL_V + 1.0), gw - 0.5, gw + 1.4,
                            ('beton_tmavy', 1.0))
            # ložiska a příčník pod komorou
            G.prism(rect(p - COL_U, -COL_GAP - COL_V, p + COL_U, COL_GAP + COL_V), Y_BOT - 0.9, Y_BOT, ('beton', 0.9), top=False)
        # --- opěry na koncích (krátké, na svahu)
        G.part('opery')
        for u, sg in ((U0 + 4, -1), (U1 - 4, 1)):
            gw = min(_ter(*_w(u, v)) for v in (-HALF, 0, HALF)) - 1.0
            if gw < Y_BOT - 0.5:
                G.prism(rect(u - 4, -HALF + 0.5, u + 4, HALF - 0.5), gw, Y_BOT + 0.2, ('beton', 0.92), top=False)
