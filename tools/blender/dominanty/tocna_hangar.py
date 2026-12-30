"""Letiště Točná: hlavní hangár a klubovna (66 × 26 m), přepracováno podle fotek 01 a 03 (pohled od jihu):
tmavě šedé (skoro černé) plechové opláštění se svislými spárami, velmi plochá sedlová střecha s přesahem, na jižní
fasádě pět velkých čtvercových oken s bílými příčlemi, nápis TOČNA bílými písmeny se žlutým čtvercem kolem „Č“,
vpravo řada malých oken klubovny a vyhlídková terasa s bílým zábradlím a schodištěm, nízká vstupní přístavba na
západním konci, na střeše stožár s červenobílým rukávem (větrný ukazatel), hangárová vrata ve východním štítu.
Půdorys a výšky (okap 6,7 m, hřeben 8,1 m) z RÚIAN (ČÚZK, CC BY 4.0); polohy oken a nápisu odměřené z fotky 03."""
import math

import numpy as np

import kit
import kit_g4 as g4
from kit import Frame, rect

SOURCE = 'vlastní model; půdorys a výšky z RÚIAN (ČÚZK, CC BY 4.0), fasáda podle fotek'
BUDGET = 6000
O = (-34.4, -7.7)
ANG = 2.85
LEN, WID = 65.4, 25.8
EAVE, RIDGE = 6.5, 8.0
WALL = ('plech_tmavy', 0.62)
FS = WID + 0.06                    # rovina jižní fasády (v)

_HC = (O[0] + LEN / 2 * math.cos(math.radians(ANG)) - WID / 2 * math.sin(math.radians(ANG)),
       O[1] + LEN / 2 * math.sin(math.radians(ANG)) + WID / 2 * math.cos(math.radians(ANG)))
VIEWS = {
    'jih': dict(target=(_HC[0], 4, _HC[1]), az=185, el=6, dist=95, lens=40),
    'jv': dict(target=(_HC[0], 4, _HC[1]), az=140, el=16, dist=120, lens=45),
    'sz': dict(target=(_HC[0], 4, _HC[1]), az=315, el=18, dist=120, lens=45),
    'napis': dict(target=(_HC[0] + 10, 4, _HC[1] + 13), az=178, el=3, dist=45, lens=40),
}
REFS = {'00_front': dict(target=(_HC[0] + 95, 4, _HC[1]), az=190, el=1.0, dist=900, lens=110),
        '01_aerial': dict(target=(_HC[0], 4, _HC[1]), az=168, el=0.5, dist=650, lens=50),
        '02_side': dict(target=(_HC[0], 4, _HC[1]), az=205, el=2.2, dist=1100, lens=50),
        '03_side': dict(target=(_HC[0] + 45, 4, _HC[1]), az=182, el=1.3, dist=700, lens=110),
        '04_detail': dict(target=(_HC[0], 3, _HC[1]), az=95, el=0.4, dist=650, lens=30)}

# písmena: tahy v jednotkách (šířka 0..1, výška 0..1)
_C8 = [(0.5 + 0.5 * math.cos(math.radians(a)), 0.5 + 0.5 * math.sin(math.radians(a))) for a in range(0, 361, 45)]
FONT = {
    'T': [[(0, 1), (1, 1)], [(0.5, 1), (0.5, 0)]],
    'O': [_C8],
    'C': [[p for p in _C8 if not (p[0] > 0.8 and 0.2 < p[1] < 0.8)][1:]],
    'N': [[(0, 0), (0, 1), (1, 0), (1, 1)]],
    'A': [[(0, 0), (0.5, 1), (1, 0)], [(0.22, 0.42), (0.78, 0.42)]],
}


def letter(G, ch, u0, y0, w, h, t, m, v):
    for st in FONT[ch]:
        closed = st[0] == st[-1]
        nseg = len(st) - 1
        for i, ((a, b), (c, d)) in enumerate(zip(st[:-1], st[1:])):
            p, q = np.array([u0 + a * w, y0 + b * h]), np.array([u0 + c * w, y0 + d * h])
            dd = q - p
            L = float(np.hypot(*dd))
            if L < 1e-6:
                continue
            n = np.array([-dd[1], dd[0]]) / L * t / 2
            e = dd / L * t / 2
            e0 = e if (i == 0 and not closed) else e * (0.0 if nseg > 3 else 0.5)
            e1 = e if (i == nseg - 1 and not closed) else e * (0.0 if nseg > 3 else 0.5)
            pts = [p - n - e0, q - n + e1, q + n + e1, p + n - e0]
            G.poly_away([(x, y, v) for x, y in pts], m, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, v - 1.0))


def window(G, u0, u1, y0, y1, nu, ny, v, lo):
    """Okno na jižní fasádě: bílý rám, tmavé sklo, bílé příčle."""
    G.poly_away([(u0 - 0.12, y0 - 0.12, v), (u1 + 0.12, y0 - 0.12, v), (u1 + 0.12, y1 + 0.12, v), (u0 - 0.12, y1 + 0.12, v)],
                ('bila_znacka', 0.95), ((u0 + u1) / 2, (y0 + y1) / 2, v - 1))
    G.poly_away([(u0, y0, v + 0.01), (u1, y0, v + 0.01), (u1, y1, v + 0.01), (u0, y1, v + 0.01)], ('sklo', 0.7),
                ((u0 + u1) / 2, (y0 + y1) / 2, v - 1))
    if lo:
        for i in range(1, nu):
            uu = u0 + (u1 - u0) * i / nu
            G.poly_away([(uu - 0.04, y0, v + 0.02), (uu + 0.04, y0, v + 0.02), (uu + 0.04, y1, v + 0.02), (uu - 0.04, y1, v + 0.02)],
                        'bila_znacka', (uu, (y0 + y1) / 2, v - 1))
        for j in range(1, ny):
            yy = y0 + (y1 - y0) * j / ny
            G.poly_away([(u0, yy - 0.04, v + 0.02), (u1, yy - 0.04, v + 0.02), (u1, yy + 0.04, v + 0.02), (u0, yy + 0.04, v + 0.02)],
                        'bila_znacka', ((u0 + u1) / 2, yy, v - 1))


def build(G, ctx):
    lo = G.lod == 0
    with G.at(Frame.axis(O, ANG)):
        G.part('hangar')
        ring = rect(0, 0, LEN, WID)
        G.prism(ring, -0.6, 0.35, 'beton_tmavy', top=False)
        G.prism(ring, 0.35, EAVE, WALL, top=False)
        if lo:
            g4.mullions(G, ring, 0.35, EAVE, 1.0, ('plech_tmavy', 0.55), w=0.06, off=0.04)
            for u in (4.2, 24.4, 45.5):           # svislé spáry / pilastry (fotka 03)
                G.box((u, 0.35, FS - 0.02), (0.35, EAVE - 0.35, 0.18), ('plech_tmavy', 0.5))
        kit.roof_gable(G, 0.0, LEN, 0.0, WID, EAVE, RIDGE, m=('plech_tmavy', 0.72), overhang=0.6, courses=10 if lo else 1,
                       m_ridge=('plech_tmavy', 0.5), m_gable=WALL, step=0.03 if lo else 0.0)
        if lo:
            G.prism(rect(-0.6, -0.6, LEN + 0.6, 0.0), EAVE - 0.35, EAVE, ('plech_tmavy', 0.45), top=False)
            G.prism(rect(-0.6, WID, LEN + 0.6, WID + 0.6), EAVE - 0.35, EAVE, ('plech_tmavy', 0.45), top=False)
        # --- jižní fasáda
        G.part('fasada_jih')
        for uc in (8.0, 13.0, 17.9, 22.8, 27.8):        # pět velkých oken 4 × 4 tabulky
            window(G, uc - 1.25, uc + 1.25, 1.1, 4.9, 4, 4, FS, lo)
        for uc in (51.8, 54.0, 56.6, 58.8, 61.0):        # malá okna klubovny
            window(G, uc - 0.75, uc + 0.75, 4.1, 5.6, 2, 2, FS, lo)
        # nápis TOČNA: písmena 3 m, žlutý čtverec kolem Č
        G.part('napis')
        sq = (38.9, 43.3, 0.9, 5.2)
        G.poly_away([(sq[0], sq[2], FS + 0.02), (sq[1], sq[2], FS + 0.02), (sq[1], sq[3], FS + 0.02), (sq[0], sq[3], FS + 0.02)],
                    ('zluta_znacka', 1.05), ((sq[0] + sq[1]) / 2, 3, FS - 1))
        y0, hh, ww, t = 1.55, 3.0, 2.3, 0.55
        for ch, u0, m, dv in (('T', 32.4, 'bila_znacka', 0.03), ('O', 35.6, 'bila_znacka', 0.03), ('C', 40.0, 'cerna', 0.05),
                              ('N', 44.4, 'bila_znacka', 0.03), ('A', 47.6, 'bila_znacka', 0.03)):
            letter(G, ch, u0, y0, ww, hh, t, m, FS + dv)
        if lo:      # háček nad Č
            letter(G, 'A', 40.75, 4.75, 0.8, -0.3, 0.2, 'cerna', FS + 0.05)
        # --- terasa klubovny s bílým zábradlím a schodištěm (fotky 01, 03)
        G.part('terasa')
        tv0, tv1 = WID, WID + 3.2
        tu0, tu1 = 50.0, LEN + 2.5
        G.prism(rect(tu0, tv0, tu1, tv1), 2.75, 3.0, ('beton', 0.95))
        for u in np.arange(tu0 + 0.3, tu1, 4.0):
            G.prism(rect(u - 0.12, tv1 - 0.3, u + 0.12, tv1 - 0.06), 0.0, 2.75, 'ocel', top=False)
        G.prism(rect(tu1 - 0.3, tv1 - 0.3, tu1 - 0.06, tv1 - 0.06), 0.0, 2.75, 'ocel', top=False)
        if lo:
            for u in np.arange(tu0, tu1 + 0.01, 1.2):
                G.rod((u, 3.0, tv1 - 0.05), (u, 4.05, tv1 - 0.05), 0.03, 'bila_znacka', seg=3)
            G.box(((tu0 + tu1) / 2, 4.0, tv1 - 0.05), (tu1 - tu0, 0.1, 0.1), 'bila_znacka')
            G.box(((tu0 + tu1) / 2, 3.45, tv1 - 0.05), (tu1 - tu0, 0.06, 0.06), 'bila_znacka')
            for v in np.arange(tv0 + 0.3, tv1, 1.2):
                G.rod((tu1, 3.0, v), (tu1, 4.05, v), 0.03, 'bila_znacka', seg=3)
            # schodiště na východním konci (šikmé rameno)
            for k in range(9):
                y = 0.3 * (k + 1)
                G.box((tu1 - 1.0 - k * 0.3, y - 0.15, tv1 + 0.6), (0.32, 0.3, 1.2), ('beton', 0.9))
            G.prism(rect(tu0 + 1, WID + 0.06, tu1 - 3, WID + 0.2), 0.0, 0.8, ('bila_znacka', 0.9), top=False)
        # --- nízká vstupní přístavba na západním konci
        G.part('pristavba')
        G.prism(rect(-3.2, 9.0, 0.0, 19.0), 0.0, 3.6, WALL, top=False)
        kit.roof_gable(G, -3.6, 0.2, 8.6, 19.4, 3.6, 4.6, m=('plech_tmavy', 0.7), overhang=0.0, m_gable=WALL)
        if lo:
            G.poly_away([(-3.25, 0.0, 12.6), (-3.25, 0.0, 15.4), (-3.25, 2.4, 15.4), (-3.25, 2.4, 12.6)], ('drevo', 0.8),
                        (-1, 1, 14))
        # --- vrata ve východním štítu
        G.part('vrata')
        ve = LEN + 0.06
        G.poly_away([(ve, 0.0, 3.0), (ve, 0.0, WID - 6.5), (ve, 5.6, WID - 6.5), (ve, 5.6, 3.0)], ('plech_tmavy', 0.8),
                    (LEN - 1, 3, WID / 2))
        if lo:
            for i in range(5):
                v = 3.0 + (WID - 9.5) * i / 4
                G.box((ve + 0.05, 0.0, v), (0.12, 5.6, 0.2), 'ocel')
            G.box((ve + 0.1, 5.6, (WID - 3.5) / 2), (0.3, 0.4, WID - 9.0), 'ocel')
        # --- stožár s větrným rukávem na střeše (fotka 03)
        G.part('rukav')
        ry = EAVE + (RIDGE - EAVE) * 0.5
        G.rod((9.2, ry, WID * 0.25), (9.2, ry + 6.5, WID * 0.25), 0.08, ('bila_znacka', 0.95), seg=4)
        if lo:
            for k, mt in enumerate(('cihla', 'bila_znacka', 'cihla', 'bila_znacka', 'cihla')):
                r0, r1 = 0.45 - k * 0.05, 0.40 - k * 0.05
                with G.at(g4.orient((9.2 + 0.2 + k * 0.6, ry + 6.0, WID * 0.25), (1, -0.15, 0))):
                    G.frustum(kit.ngon((0, 0), r0, 8), 0.0, kit.ngon((0, 0), r1, 8), 0.6, mt, top=False)
        # --- zpevněná plocha před vraty
        G.part('plocha')
        G.prism(rect(LEN, -2.0, LEN + 16.0, WID - 4.0), -0.4, 0.06, ('beton', 0.92), mtop=('beton', 0.98))
