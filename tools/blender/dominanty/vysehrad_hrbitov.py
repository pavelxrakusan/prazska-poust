"""Vyšehradský hřbitov pro vysehrad_hradby.py: arkády (OSM r/422910, r/422909, r/422681), kaple a kapitulní hrobka
(r/422680), Slavín (n/3406896761), hřbitovní zdi, řady náhrobků (jen lod0) a čtyři sousoší J. V. Myslbeka v Karlachových
sadech (n/1200812856 …) jako jednoduché siluety na podstavcích.

Souřadnice: lokální k bazilice (jako vysehrad_okoli.json a DMR okoli()['dmr']); volá se uvnitř rámce build().
"""
import math

import numpy as np

import kit
from kit import Frame, rect

M_ARK = ('omitka_hradby', 1.0)
M_ARK_S = ('omitka_hradby', 0.86)
M_ARK_ROOF = ('plech_tmavy', 1.05)
M_STONE = ('piskovec', 0.92)
M_FIG = ('piskovec', 0.78)
M_DARK = 'cerna'

# arkády: líc do hřbitova (lomená čára), hloubka dozadu; podle OSM (vnitřní hrana multipolygonu)
ARKADY = [
    ('arkady_zapad', [(-55.8, -33.6), (-55.8, -70.2), (-55.0, -70.7), (-30.45, -64.81), (-19.2, -62.1), (-14.4, -60.1)], 4.7),
    ('arkady_sever', [(-9.84, -59.14), (-5.31, -57.93), (-4.48, -58.53), (28.64, -50.52)], 4.6),
    ('arkady_vychod', [(34.4, -49.12), (64.61, -41.87), (65.37, -40.8), (64.54, -20.74)], 4.4),
]
CEM_C = (10.0, -25.0)        # bod uvnitř hřbitova (strana líce arkád)
SLAVIN = ((66.0, -12.0), 180.0)        # střed a natočení (u míří na západ, k hřbitovu)
MYSLBEK = [('Slavoj a Záboj', (21.0, 49.4), 200.0), ('Lumír a Píseň', (-38.8, 53.4), 150.0),
           ('Přemysl a Libuše', (-36.2, 41.0), 30.0), ('Ctirad a Šárka', (18.8, 62.2), 330.0)]


def _y(D, p):
    return float(D.sample(p[0], p[1]))


def arkady(G, D):
    for name, pts, depth in ARKADY:
        G.part(name)
        P = [np.asarray(p, float) for p in pts]
        y0 = min(_y(D, p) for p in P) - 0.1
        H = 5.0
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]
            L = float(np.linalg.norm(b - a))
            if L < 1.5:
                continue
            d = (b - a) / L
            nrm = np.array([d[1], -d[0]])
            if float(nrm @ (np.asarray(CEM_C) - (a + b) / 2)) < 0:
                nrm = -nrm
            back = tuple((a + b) / 2 - nrm * 10.0)          # bod za arkádou: líc míří do hřbitova
            with G.wall(tuple(a), tuple(b), y0, inside=back):
                n = max(1, int(round(L / 3.4)))
                if L >= 3.0 and G.lod == 0:
                    outs = kit.arcade(G, 0.0, L, n, 0.0, 3.7, kind='round', pier=0.8, depth=depth - 0.8, m_wall=M_ARK,
                                      m_in=M_DARK, m_pier=M_ARK_S)
                    G.wall_with_openings(L, 0.0, H, outs, M_ARK, sub=8.0)
                else:
                    G.quad((0, 0, 0), (L, 0, 0), (L, H, 0), (0, H, 0), M_ARK)
                    if L >= 3.0:            # lod1: tmavý pás arkád místo otvorů
                        G.poly([(0.4, 0.0, 0.05), (L - 0.4, 0.0, 0.05), (L - 0.4, 3.3, 0.05), (0.4, 3.3, 0.05)], M_ARK_S)
                if G.lod == 0:
                    kit.wall_box(G, 0.0, L, H - 0.45, H, 0.0, 0.3, M_ARK_S, bottom=True, ends=False)
                    kit.wall_box(G, 0.0, L, 0.0, 0.5, 0.0, 0.15, ('kamen_hradby', 0.9), bottom=False, ends=False)
                # střecha (pult k zadní zdi) a zadní líc
                G.poly([(0, H, 0.35), (L, H, 0.35), (L, H + 1.6, -depth), (0, H + 1.6, -depth)], M_ARK_ROOF)
                G.poly([(L, -0.6, -depth), (0, -0.6, -depth), (0, H + 1.6, -depth), (L, H + 1.6, -depth)], M_ARK_S)
            if i == 0 or i == len(P) - 2:           # čela na koncích
                e = a if i == 0 else b
                f = e - nrm * depth
                q0, q1 = (tuple(e), tuple(f)) if i == 0 else (tuple(f), tuple(e))
                G.quad((q0[0], y0 - 0.6, q0[1]), (q1[0], y0 - 0.6, q1[1]), (q1[0], y0 + H + 1.6, q1[1]),
                       (q0[0], y0 + H + 1.6, q0[1]), M_ARK_S)


def kaple(G, D, ring):
    """Hřbitovní kaple s kapitulní hrobkou: hranol s okny, valbová střecha, malá lucerna."""
    G.part('kaple')
    R = [tuple(p) for p in ring[:-1]] if np.allclose(ring[0], ring[-1]) else [tuple(p) for p in ring]
    R = kit.simplify_ring(R, 0.5)
    y0 = min(_y(D, p) for p in R) - 0.2
    G.prism(R, y0 - 0.5, y0 + 7.5, M_ARK, top=False)
    kit.cornice(G, R, y0 + 7.5, 0.4, 0.35, M_ARK_S, steps=1)
    kit.roof_ring(G, R, y0 + 7.6, 2.6, 'plech_tmavy', inset=3.0, overhang=0.3)
    c = np.mean(np.asarray(R), 0)
    kit.dome(G, (float(c[0]), float(c[1])), 1.4, y0 + 10.0, m='med', seg=8, rings=3)


def slavin(G, D):
    """Slavín (A. Wiehl, 1889–93; sochy J. Mauder): schodiště, terasa s bočními stěnami a deskami, pylon s deskami
    a nápisem, sarkofág s okřídleným Géniem vlasti, sedící truchlící postavy, kříž před schodištěm."""
    G.part('slavin')
    c, deg = SLAVIN
    y0 = _y(D, (c[0] + 5.0, c[1])) - 0.1
    with G.at(Frame.axis(c, deg, y0)):
        # schodiště (u kladné = k hřbitovu)
        nst = 8 if G.lod == 0 else 2
        for k in range(nst):
            u0 = 3.0 + 5.0 * k / nst
            G.box((u0 + 2.5, -0.5, 0.0), (5.0 - 5.0 * k / nst + 0.01, 0.5 + 2.0 * (nst - k) / nst, 13.0), M_STONE)
        G.box((0.0, -0.5, 0.0), (6.4, 2.5, 15.0), M_STONE)           # terasa
        # boční stěny s deskami a pilíře s urnami
        for sv in (-1, 1):
            G.box((-0.5, 2.0, sv * 6.0), (3.0, 2.8, 3.0), M_STONE)
            G.box((0.5, 2.0, sv * 7.6), (1.0, 3.6, 1.0), M_STONE)
            if G.lod == 0:
                G.sphere((0.5, 6.0, sv * 7.6), 0.42, M_FIG, seg=6, rings=3)
                for t in (-0.7, 0.7):
                    G.poly([(1.01, 2.6, sv * 6.0 + t - 0.45), (1.01, 2.6, sv * 6.0 + t + 0.45),
                            (1.01, 4.2, sv * 6.0 + t + 0.45), (1.01, 4.2, sv * 6.0 + t - 0.45)][::sv], M_DARK)
        # pylon
        G.box((0.0, 2.0, 0.0), (5.4, 1.4, 5.8), M_STONE)
        G.box((0.0, 3.4, 0.0), (4.4, 5.2, 4.8), M_STONE)
        G.box((0.0, 8.6, 0.0), (5.0, 0.7, 5.4), M_STONE)             # římsa
        G.box((0.0, 9.3, 0.0), (4.6, 0.6, 5.0), ('piskovec', 0.86))  # nápis „Ač zemřeli, ještě mluví“
        if G.lod == 0:
            for t in (-1.4, 0.0, 1.4):
                G.poly([(2.21, 4.6, t + 0.55), (2.21, 4.6, t - 0.55), (2.21, 7.6, t - 0.55), (2.21, 7.6, t + 0.55)], M_DARK)
            G.poly([(2.31, 9.42, 2.0), (2.31, 9.42, -2.0), (2.31, 9.78, -2.0), (2.31, 9.78, 2.0)], ('kamen_hradby', 0.7))
        # sarkofág a Génius
        G.box((-0.3, 9.9, 0.0), (3.0, 1.3, 3.8), M_STONE)
        G.box((-0.3, 11.2, 0.0), (3.3, 0.3, 4.1), M_FIG)
        kit.statue(G, (0.6, 0.6), 11.4, 3.2, m=M_FIG, facing=(1, 0))
        # křídla (dvě šikmé desky)
        for sv in (-1, 1):
            G.poly([(0.2, 13.0, 0.6 + sv * 0.3), (-0.6, 13.1, 0.6 + sv * 0.6), (-1.2, 16.0, 0.6 + sv * 0.9),
                    (-0.3, 14.6, 0.6 + sv * 0.45)][::sv], M_FIG)
            G.poly([(-0.3, 14.6, 0.6 + sv * 0.45), (-1.2, 16.0, 0.6 + sv * 0.9), (-0.6, 13.1, 0.6 + sv * 0.6),
                    (0.2, 13.0, 0.6 + sv * 0.3)][::sv], M_FIG)
        # truchlící postavy po stranách pylonu
        for sv in (-1, 1):
            kit.statue(G, (1.4, sv * 3.4), 2.0, 2.2, m=M_FIG, arms=False, facing=(1, 0))
        # kříž před schodištěm
        if G.lod == 0:
            G.box((3.6, 2.0, 0.0), (1.2, 0.9, 2.2), M_STONE)
            G.rod((3.6, 2.9, 0.0), (3.6, 5.4, 0.0), 0.08, ('socha_tmava', 1.0))
            G.rod((3.6, 4.7, -0.6), (3.6, 4.7, 0.6), 0.07, ('socha_tmava', 1.0))


def zdi(G, D, lines):
    """Hřbitovní zdi (OSM barrier=wall): líc, rub a koruna, výška 2,4 m nad terénem."""
    G.part('zdi_hrbitov')
    for pts in lines:
        P = [np.asarray(p, float) for p in pts]
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]
            L = float(np.linalg.norm(b - a))
            if L < 0.5:
                continue
            ya, yb = _y(D, a) - 0.4, _y(D, b) - 0.4
            d = (b - a) / L
            n = np.array([d[1], -d[0]]) * 0.25
            A0, A1, B0, B1 = a + n, a - n, b + n, b - n
            h = 2.8
            G.quad((A0[0], ya, A0[1]), (B0[0], yb, B0[1]), (B0[0], yb + h, B0[1]), (A0[0], ya + h, A0[1]), M_ARK_S)
            G.quad((B1[0], yb, B1[1]), (A1[0], ya, A1[1]), (A1[0], ya + h, A1[1]), (B1[0], yb + h, B1[1]), M_ARK_S)
            G.quad((A0[0], ya + h, A0[1]), (B0[0], yb + h, B0[1]), (B1[0], yb + h, B1[1]), (A1[0], ya + h, A1[1]),
                   ('kamen_hradby', 0.85))


def hroby(G, D, cem_ring, avoid, step=(2.6, 3.4), limit=300):
    """Řady náhrobků (jen lod0): deska + stéla, hash podle polohy; mimo stavby (avoid = seznam (ring, odstup))."""
    if G.lod > 0:
        return
    G.part('hroby')
    R = np.asarray(cem_ring, float)
    lo, hi = R.min(0), R.max(0)
    xs = np.arange(lo[0] + 2, hi[0] - 2, step[0])
    zs = np.arange(lo[1] + 2, hi[1] - 2, step[1])
    X, Z = np.meshgrid(xs, zs)
    Q = np.stack([X.ravel(), Z.ravel()], -1)
    ok = pip(Q, R)
    for ring, dist in avoid:
        ok &= ~pip_buf(Q, np.asarray(ring, float), dist)
    rows = np.round((Q[:, 1] - lo[1]) / step[1]).astype(int)
    cols = np.round((Q[:, 0] - lo[0]) / step[0]).astype(int)
    ok &= (rows % 4 != 0) & (cols % 7 != 3)        # cestičky
    idx = np.nonzero(ok)[0]
    idx = idx[::max(1, int(math.ceil(len(idx) / limit)))]       # rovnoměrně po celém hřbitově
    for k in idx:
        x, z = Q[k]
        hsh = (int(x * 13.7) * 73856093 ^ int(z * 7.3) * 19349663) & 0xffff
        u = hsh / 65535.0
        y = _y(D, (x, z))
        w, hh = 0.9 + 0.5 * u, 0.9 + 1.1 * ((hsh >> 4) & 15) / 15.0
        m = ('kamen_hradby', 0.7 + 0.35 * u) if u < 0.6 else ('socha_tmava', 1.0 + 0.3 * u)
        # stéla (líc k jihu i k severu) a deska hrobu
        G.poly([(x - w / 2, y - 0.1, z), (x + w / 2, y - 0.1, z), (x + w / 2, y + hh, z), (x - w / 2, y + hh, z)], m)
        G.poly([(x - w / 2, y + hh, z - 0.2), (x + w / 2, y + hh, z - 0.2), (x + w / 2, y + hh, z), (x - w / 2, y + hh, z)], m)
        G.poly([(x - 0.5, y + 0.25, z + 0.1), (x + 0.5, y + 0.25, z + 0.1), (x + 0.5, y + 0.25, z + 2.0),
                (x - 0.5, y + 0.25, z + 2.0)][::-1], ('kamen_hradby', 0.8 + 0.2 * u) if u > 0.3 else ('zelen_tmava', 1.0))


def pip(Q, ring):
    """Body Q (N, 2) uvnitř prstence (paprsek)."""
    R = np.asarray(ring, float)
    x, z = Q[:, 0], Q[:, 1]
    ins = np.zeros(len(Q), bool)
    for i in range(len(R) - 1):
        (x1, z1), (x2, z2) = R[i], R[i + 1]
        c = ((z1 > z) != (z2 > z)) & (x < (x2 - x1) * (z - z1) / ((z2 - z1) or 1e-9) + x1)
        ins ^= c
    return ins


def pip_buf(Q, ring, dist):
    inside = pip(Q, ring)
    if dist <= 0:
        return inside
    # vzdálenost k hranám
    dm = np.full(len(Q), np.inf)
    for i in range(len(ring) - 1):
        a, b = ring[i], ring[i + 1]
        ab = b - a
        L2 = float(ab @ ab) or 1.0
        t = np.clip(((Q - a) @ ab) / L2, 0, 1)
        p = a + t[:, None] * ab
        dm = np.minimum(dm, np.hypot(*(Q - p).T))
    return inside | (dm < dist)


def myslbek(G, D):
    """Sousoší J. V. Myslbeka (Slavoj a Záboj, Lumír a Píseň, Přemysl a Libuše, Ctirad a Šárka): podstavec a dvě
    postavy (siluety)."""
    G.part('myslbek')
    for name, c, deg in MYSLBEK:
        y0 = _y(D, c) - 0.2
        with G.at(Frame.axis(c, deg, y0)):
            G.box((0.0, 0.0, 0.0), (3.0, 0.5, 3.6), ('kamen_hradby', 0.95))
            G.box((0.0, 0.5, 0.0), (2.4, 2.3, 3.0), ('kamen_hradby', 1.05))
            G.box((0.0, 2.8, 0.0), (2.7, 0.3, 3.3), ('kamen_hradby', 0.95))
            for sv, h in ((-0.6, 3.4), (0.65, 3.1)):
                if G.lod > 0:
                    G.box((0.0, 3.1, sv), (0.9, h * 0.9, 0.9), ('socha_tmava', 1.15))
                    continue
                kit.statue(G, (0.0, sv), 3.1, h, m=('socha_tmava', 1.15), arms=G.lod == 0, facing=(1, 0))


def build(G, D, okoli):
    """Celý hřbitov a sochy (souřadnice k bazilice)."""
    o = okoli['o']
    feats = {}
    for f in o['osm_vys']:
        feats.setdefault(f['id'], []).append(f)

    def area(oid):
        for f in feats.get(oid, []):
            if f['kind'] == 'area':
                return f['polys'][0][0]
        raise KeyError(oid)

    def line(oid):
        for f in feats.get(oid, []):
            if f['kind'] == 'way':
                return f['line']
        raise KeyError(oid)
    arkady(G, D)
    kaple(G, D, area('r/422680'))
    slavin(G, D)
    zdi(G, D, [line('w/51666061'), line('w/351536139'), line('w/51689840')])
    avoid = [(area('w/24376643'), 3.0), (area('r/422910'), 1.5), (area('r/422909'), 1.5), (area('r/422681'), 1.5),
             (area('r/422680'), 2.0), ([(62.0, -19.0), (72.0, -19.0), (72.0, -5.0), (62.0, -5.0), (62.0, -19.0)], 1.0)]
    hroby(G, D, area('r/422679'), avoid)
    myslbek(G, D)
