"""Tančící dům (Rašínovo nábřeží × Resslova, Vlado Milunić a Frank Gehry, 1996), přepracováno podle fotografií.

Rozmístění (ověřeno na fotkách 00–03 a na dnešním modelu IPR): Resslova je na severu (z < −13), Vltava a nábřeží na
západě (x < −2). Na severozápadním nároží stojí „Fred“ (betonová válcová věž s Medúzou, oblé nároží v RÚIAN), hned na
východ od něj do Resslovy „Ginger“ (skleněná „sukně“ na šikmých sloupech, pas ve ~18 m, horní část se naklání ven).
Za Ginger do Resslovy navazuje vlnitý blok, na nábřeží jižně od Freda vlnitá fasáda až k sousednímu domu.
Fotka 01 (od severu) ukazuje zleva vlnitý blok – Ginger – Freda – volné nábřeží; fotka 00 (Resslovou od východu)
Ginger a za ní konzolu u Freda.
Výšky: Ginger 35,3 m (IPR), Fred střecha 30,8 m + Medúza do ~34 m, hlavní blok 27,3 m (IPR), vlnitý blok do Resslovy
~22,6 m (fotky 01, 02). Půdorys RÚIAN (IPR/ČÚZK, CC BY 4.0)."""
import math

import numpy as np

import kit
import kit_g4 as g4
from kit import Frame, ngon

ID = 'tancici_dum'
SOURCE = 'vlastní model (tools/blender/dominanty/tancici_dum.py) podle fotografií; půdorys z RÚIAN (IPR Praha / ČÚZK)'
ATTRIBUTION = 'půdorys a výšky: IPR Praha / ČÚZK RÚIAN (CC BY 4.0); vlastní model'
BUDGET = 25000

FRED_C = (5.6, -2.9)
FRED_R = 5.55
FRED_Y0, FRED_ROOF = 7.0, 30.8
FRED_ROWS = [9.7, 13.4, 17.0, 20.6, 24.2, 27.9]       # řady oken (fotka 02)
MAIN_ROOF = 27.3
WAVY_ROOF = 22.6
# Ginger: klíčové řezy (y, x0, x1, z0, z1) – spodní lem sukně, pas, horní část nakloněná na jih a východ
GINGER = [(5.4, 10.3, 24.2, -16.2, -3.2), (8.5, 10.4, 22.0, -14.6, -3.3), (12.0, 10.6, 19.2, -12.6, -3.4),
          (15.5, 10.7, 16.8, -10.7, -3.5), (18.5, 10.7, 16.5, -10.4, -3.4), (22.0, 10.5, 16.9, -10.7, -2.8),
          (26.0, 10.2, 17.6, -11.1, -1.8), (30.0, 9.9, 18.2, -11.4, -0.8), (35.3, 9.8, 18.5, -11.6, -0.2)]
GINGER_TOP = 33.9          # poslední strop, sklo pokračuje výš jako atika

VIEWS = {
    'resslova': dict(target=(11, 17, -5), az=352, el=8, dist=95, lens=45),
    'nabrezi': dict(target=(6, 16, 6), az=285, el=8, dist=100, lens=45),
    'jiraskuv_most': dict(target=(9, 16, 0), az=318, el=14, dist=120, lens=45),
    'shora': dict(target=(10, 14, 4), az=330, el=48, dist=110, lens=40),
    'medusa': dict(target=(5.6, 31, -3), az=330, el=22, dist=36, lens=50),
}
REFS = {'00_front': dict(target=(14, 17, -8), az=80, el=-7.5, dist=95, lens=50),
        '01_side': dict(target=(11, 17.5, -5), az=352, el=-15, dist=58, lens=46),
        '02_front': dict(target=(13, 17, -6), az=14, el=-21, dist=42, lens=30),
        '03_detail': dict(target=(14, 22, -9), az=52, el=-51, dist=26, lens=18)}


def lerp_profile(keys, y):
    """Plynulá interpolace řezů (kosinová mezi klíči)."""
    if y <= keys[0][0]:
        return keys[0][1:]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0])
            t = 0.5 - 0.5 * math.cos(math.pi * t)
            return tuple(a[i] + (b[i] - a[i]) * t for i in range(1, 5))
    return keys[-1][1:]


def sring(x0, x1, z0, z1, n=24, e=2.6, inset=0.0):
    """Superelipsa (zaoblený obdélník) v řezu."""
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    ax, az = (x1 - x0) / 2 - inset, (z1 - z0) / 2 - inset
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        out.append((cx + ax * math.copysign(abs(c) ** (2 / e), c), cz + az * math.copysign(abs(s) ** (2 / e), s)))
    return out


def wavy_line(G, pts_fn, n, h, m, out_fn):
    """Vlnitá římsa: řetěz čtyřúhelníků podél bodů pts_fn(i) -> (x, y, z), i = 0..n; out_fn(i) -> normála (x, z)."""
    for i in range(n):
        a, b = np.array(pts_fn(i)), np.array(pts_fn(i + 1))
        na, nb = out_fn(i), out_fn(i + 1)
        A = a + np.array([na[0], 0, na[1]]) * 0.09
        B = b + np.array([nb[0], 0, nb[1]]) * 0.09
        G.poly_away([A, B, B + [0, h, 0], A + [0, h, 0]], m, (a[0] - na[0], a[1], a[2] - na[1]))


def framed_window(G, o, t, n, w, h, m_frame=('plech', 1.15), d=0.38, tilt=0.0, fw=0.2):
    """Okno s plechovým rámem vystupujícím z líce (Fred, vlnitá fasáda): o = střed spodní hrany na líci, t = tečna,
    n = normála ven, tilt = mírné natočení (°)."""
    a = math.radians(tilt)
    up = np.array([0.0, 1.0, 0.0])
    t = np.asarray(t, float)
    n = np.asarray(n, float)
    ex = t * math.cos(a) + up * math.sin(a)
    ey = up * math.cos(a) - t * math.sin(a)
    with G.at(Frame.make(tuple(o), tuple(ex), tuple(ey), tuple(n))):
        if G.lod == 0:
            G.poly([(-w / 2, 0, 0.02), (w / 2, 0, 0.02), (w / 2, h, 0.02), (-w / 2, h, 0.02)], ('sklo', 1.1))
            G.box((0, 0, d / 2 - 0.05), (w + 2 * fw, fw, d), m_frame)
            G.box((0, h - fw, d / 2 - 0.05), (w + 2 * fw, fw, d), m_frame)
            G.box((-w / 2 - fw / 2, fw, d / 2 - 0.05), (fw, h - 2 * fw, d), m_frame)
            G.box((w / 2 + fw / 2, fw, d / 2 - 0.05), (fw, h - 2 * fw, d), m_frame)
            G.box((0, fw, 0.06), (0.07, h - 2 * fw, 0.08), 'ocel_svetla')               # kříž křídel
            G.box((0, h * 0.62, 0.06), (w, 0.07, 0.08), 'ocel_svetla')
        else:
            G.poly([(-w / 2, 0, 0.05), (w / 2, 0, 0.05), (w / 2, h, 0.05), (-w / 2, h, 0.05)], ('sklo', 1.1))


def fred(G):
    lo = G.lod == 0
    cx, cz = FRED_C
    NS = 32 if lo else 12
    G.part('fred_prizemi')
    G.prism(ngon((cx, cz), FRED_R - 1.1, NS), 0.0, FRED_Y0, ('sklo', 1.05), top=False)
    if lo:
        g4.mullions(G, ngon((cx, cz), FRED_R - 1.1, NS), 0.0, FRED_Y0, 1.4, 'ocel_svetla', w=0.1, off=0.05)
        G.prism(ngon((cx, cz), FRED_R - 1.1, NS), 3.6, 3.9, 'beton', top=False)
    for a_deg in (200, 250, 300):                          # sloupy pod válcem (fotka 02)
        a = math.radians(a_deg)
        G.prism(ngon((cx + (FRED_R - 0.9) * math.cos(a), cz + (FRED_R - 0.9) * math.sin(a)), 0.55, 10 if lo else 5),
                0.0, FRED_Y0, ('beton', 1.08), top=False)
    G.part('fred')
    # válec s mírným vyboulením uprostřed, zaoblený spodní lem
    ys = [FRED_Y0 - 0.6, FRED_Y0, FRED_Y0 + 0.4] + list(np.linspace(FRED_Y0 + 2.0, FRED_ROOF, 8 if lo else 3))
    def rad(y):
        if y < FRED_Y0:
            return FRED_R - 0.7
        if y < FRED_Y0 + 0.5:
            return FRED_R - 0.15
        return FRED_R + 0.45 * math.sin(math.pi * (y - FRED_Y0) / (FRED_ROOF - FRED_Y0))
    rings = [ngon((cx, cz), rad(y), NS) for y in ys]
    g4.loft(G, rings, ys, [('omitka', 0.94)] * (len(ys) - 1), cap_bot=('beton', 1.05))
    G.prism(ngon((cx, cz), rad(FRED_ROOF), NS), FRED_ROOF, FRED_ROOF + 1.1, ('omitka', 0.94), mtop=('plech', 1.1))
    if lo:
        # vlnité římsy mezi řadami oken (tenké šedé linky přes celý válec)
        for j, yb in enumerate([FRED_Y0 + 1.6] + [y + 2.75 for y in FRED_ROWS[:-1]]):
            ph = j * 1.1
            wavy_line(G, lambda i, yb=yb, ph=ph: (cx + rad(yb) * math.cos(2 * math.pi * i / NS), yb + 0.42 * math.sin(3 * 2 * math.pi * i / NS + ph),
                                                 cz + rad(yb) * math.sin(2 * math.pi * i / NS)), NS, 0.16, ('omitka_seda', 0.9),
                      lambda i: (math.cos(2 * math.pi * i / NS), math.sin(2 * math.pi * i / NS)))
    # okna: v každé řadě posunutá o půl rozteče a výškově zvlněná, vystupující plechové rámy
    G.part('fred_okna')
    nw = 11
    for r, yr in enumerate(FRED_ROWS):
        for k in range(nw):
            th = 2 * math.pi * (k + 0.5 * (r % 2) + 0.15 * math.sin(r * 1.7 + k)) / nw
            if not lo and k % 2:
                continue
            nx, nz = math.cos(th), math.sin(th)
            if nx > 0.55 and nz > -0.55:           # strana do hlavního bloku (jih a východ): bez oken
                continue
            if nx > 0.3 and nz < -0.6:            # sraz s Ginger
                continue
            y = yr - 1.0 + 0.35 * math.sin(k * 1.9 + r * 0.8)
            rr = rad(y + 1.0)
            o = (cx + rr * nx, y, cz + rr * nz)
            framed_window(G, o, (-nz, 0, nx), (nx, 0, nz), 1.6, 2.2, tilt=3.5 * math.sin(k * 2.3 + r), fw=0.24)
    medusa(G, (cx + 0.3, cz - 0.2), FRED_ROOF + 1.1)
    # skleněná stříška mezi Fredem a Ginger (fotka 02)
    G.part('fred_striska')
    G.poly_away([(8.0, 8.3, -8.4), (13.5, 8.3, -11.8), (16.0, 8.0, -9.0), (11.0, 8.0, -5.0)], ('sklo_zelene', 1.1), (11, 7, -8))
    G.poly_away([(8.0, 8.1, -8.4), (13.5, 8.1, -11.8), (16.0, 7.8, -9.0), (11.0, 7.8, -5.0)], ('ocel_svetla', 0.9), (11, 9, -8))


def medusa(G, c, y0):
    """Medúza: kovová „hlava“ z propletených nerezových pásů nad střechou Freda (~8 m široká, ~3,5 m vysoká)."""
    lo = G.lod == 0
    G.part('fred_medusa')
    cx, cz = c
    G.prism(ngon((cx, cz), 3.6, 16 if lo else 8), y0, y0 + 0.5, 'ocel', mtop='plech_tmavy')
    # tmavé jádro hnízda (stín uvnitř propletených pásů)
    G.lathe((cx, cz), [(3.6, y0 + 0.5), (4.0, y0 + 1.4), (3.6, y0 + 2.6), (2.2, y0 + 3.5), (0.0, y0 + 3.8)],
            ('ocel', 0.75), seg=12 if lo else 6)
    if not lo:
        return
    rnd = np.random.RandomState(7)
    for k in range(40):
        a0 = 2 * math.pi * k / 40 + rnd.uniform(-0.2, 0.2)
        span = rnd.uniform(1.6, 3.2)
        hgt = rnd.uniform(1.8, 3.8)
        rr0 = rnd.uniform(3.4, 4.9)
        pts = []
        for j in range(8):
            u = j / 7
            aa = a0 + span * u
            rr = rr0 * (1 - 0.55 * math.sin(math.pi * u)) + rnd.uniform(-0.25, 0.25)
            yy = y0 + 0.6 + hgt * math.sin(math.pi * u) ** 0.7 + (0.9 if (k % 5 == 0 and 0.3 < u < 0.7) else 0)
            pts.append((cx + rr * math.cos(aa), yy, cz + rr * math.sin(aa)))
        for p, q in zip(pts, pts[1:]):
            G.rod(p, q, 0.11 if k % 3 else 0.17, ('ocel_svetla', 1.15), seg=3)
    for k in range(9):                    # několik odstávajících pásů (silueta)
        a = 2 * math.pi * k / 9 + 0.3
        p = (cx + 2.4 * math.cos(a), y0 + 2.2, cz + 2.4 * math.sin(a))
        q = (cx + 4.6 * math.cos(a + 0.4), y0 + 3.6 + 0.5 * math.sin(k), cz + 4.6 * math.sin(a + 0.4))
        G.rod(p, q, 0.13, ('ocel_svetla', 1.15), seg=3)


def ginger(G):
    lo = G.lod == 0
    NS = 24 if lo else 12
    G.part('ginger')
    y_bot = GINGER[0][0]
    if lo:
        ys = list(np.arange(y_bot, GINGER_TOP, 1.1)) + [GINGER_TOP]
    else:
        ys = [y_bot, 9.5, 14.0, 18.5, 24.0, 30.0, GINGER_TOP]
    floors = [y_bot + 0.6 + 3.2 * i for i in range(9)]
    # vnitřní plášť (zelené sklo s bílými čely stropů) mírně uvnitř vnější vrstvy
    rings = [sring(*lerp_profile(GINGER, y), n=NS, inset=0.35) for y in ys]
    mats = []
    for a, b in zip(ys, ys[1:]):
        slab = any(a - 0.05 <= f < b for f in floors) and lo
        k = len(mats)
        mats.append(('beton', 1.15) if slab else (('sklo_modre', 1.12) if k % 2 else ('ocel_svetla', 0.8)))
    g4.loft(G, rings, ys, mats, cap_top=('plech', 1.05), cap_bot=('beton', 1.1))
    # vnější skleněná vrstva: hustý rám (svislé žebrování po plášti, vodorovné příčle), přesah nad střechu
    G.part('ginger_ram')
    ys2 = list(np.arange(y_bot, 35.3, 1.8 if lo else 6.0)) + [35.3]
    R2 = [sring(*lerp_profile(GINGER, y), n=NS) for y in ys2]
    for i in range(NS):
        if not lo and i % 2:
            continue
        for j in range(len(ys2) - 1):
            p, q = R2[j][i], R2[j + 1][i]
            G.rod((p[0], ys2[j], p[1]), (q[0], ys2[j + 1], q[1]), 0.08, ('ocel', 1.0), seg=3)
    if lo:
        for j, y in enumerate(ys2):
            if j % 1:
                continue
            r = R2[j]
            for i in range(NS):
                p, q = r[i], r[(i + 1) % NS]
                G.rod((p[0], y, p[1]), (q[0], y, q[1]), 0.05, ('ocel', 1.1), seg=3)
        # skleněná atika nad posledním stropem (vnější vrstva přesahuje)
        rt = sring(*lerp_profile(GINGER, 35.3), n=NS)
        rb = sring(*lerp_profile(GINGER, GINGER_TOP), n=NS)
        g4.loft(G, [rb, rt], [GINGER_TOP, 35.3], [('sklo_modre', 1.15)])
    # šikmé sloupy pod sukní (rozevřené do ulice, fotky 01 a 02)
    G.part('ginger_sloupy')
    rb = sring(*lerp_profile(GINGER, y_bot), n=16)
    legs = [(9, 0.0, 0.0), (10, 0.4, -0.6), (11, 0.8, -1.0), (12, 1.2, -1.2), (13, 1.6, -0.8), (14, 2.0, -0.2), (15, 1.8, 0.4), (0, 1.2, 0.8)]
    cxr = np.mean([p[0] for p in rb])
    czr = np.mean([p[1] for p in rb])
    for idx, dx, dz in legs:
        tp = rb[idx % 16]
        tp = (tp[0] + (cxr - tp[0]) * 0.12, tp[1] + (czr - tp[1]) * 0.12)
        bt = (tp[0] + dx, tp[1] - 0.6 + dz)
        G.rod((bt[0], 0.0, bt[1]), (tp[0], y_bot + 0.2, tp[1]), 0.42, ('beton', 1.12), seg=4)
    # přízemí pod Ginger (ustoupená prosklená stěna)
    G.part('ginger_prizemi')
    base = [(10.6, -9.6), (18.5, -10.6), (19.0, -3.4), (11.0, -3.6)]
    G.prism(base, 0.0, y_bot, ('sklo', 1.15), top=False)
    if lo:
        g4.mullions(G, base, 0.0, y_bot, 1.3, 'ocel_svetla', w=0.1, off=0.05)
    # konzola („nos“) mezi Ginger a Fredem ve ~18 m se šikmou vzpěrou
    G.part('konzola')
    y = 17.6
    top = [(9.6, -8.2), (11.4, -9.0), (13.6, -13.4), (10.6, -13.8)]
    G.prism(top, y, y + 0.8, ('beton', 1.1), mtop=('beton', 1.0), bottom=True)
    if lo:
        G.prism([(p[0], p[1]) for p in top], y + 0.8, y + 1.9, ('beton', 1.06), top=False)
    G.rod((12.0, y, -13.0), (11.2, y - 6.2, -9.6), 0.38, ('beton', 1.1), seg=5)
    G.rod((11.2, y - 6.2, -9.6), (10.6, y - 7.2, -8.6), 0.3, ('beton', 1.1), seg=5)


def wavy_facade(G, a, b, y0, y1, rows, cols, phase, name):
    """Vlnitá fasáda: krémová omítka, okna ve vlnách (každé jinak vysoko), vlnité římsy mezi patry."""
    lo = G.lod == 0
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    d = b - a
    L = float(np.hypot(*d))
    t = d / L
    n = np.array([t[1], -t[0]])
    if float(n @ ((a + b) / 2 - np.array([10.0, 5.0]))) < 0:      # normála ven od středu domu
        n = -n
    G.part(name + '_okna')
    for c in range(cols):
        s = (c + 0.5) * L / cols
        for r in range(rows):
            if not lo and (r + c) % 2:
                continue
            y = y0 + 1.0 + r * (y1 - y0 - 1.6) / rows + 0.42 * math.sin(c * 1.5 + r * 0.9 + phase)
            o = a + t * s
            framed_window(G, (o[0], y, o[1]), (t[0], 0, t[1]), (n[0], 0, n[1]), 1.5, 1.85, tilt=2.0 * math.sin(c + r * 1.3))
    if lo:
        G.part(name + '_rimsy')
        for r in range(rows):
            yb = y0 + 0.35 + r * (y1 - y0 - 1.6) / rows
            k = max(4, int(L / 1.5))
            wavy_line(G, lambda i, yb=yb, r=r: (a[0] + d[0] * i / k, yb + 0.38 * math.sin(2 * math.pi * i / k * L / 7.5 + r * 1.2 + phase),
                                                 a[1] + d[1] * i / k), k, 0.16, ('omitka_seda', 0.9), lambda i: (n[0], n[1]))


def build(G, ctx):
    lo = G.lod == 0
    # --- hlavní blok (zbytek půdorysu RÚIAN): nábřeží jižně od Freda, dvůr, zadní štíty k sousedům
    G.part('blok')
    main = [(5.5, 3.1), (2.1, 2.0), (-0.1, 6.3), (-1.3, 14.2), (-1.6, 21.4), (16.4, 23.2), (16.9, 17.7), (17.6, 15.9),
            (19.6, 14.5), (21.9, 14.4), (22.4, -3.1), (16.0, -3.2), (11.0, -3.0)]
    G.prism(main, 0.0, MAIN_ROOF, ('omitka', 0.96), mtop=('plech', 1.1))
    if lo:
        g4.band(G, main, MAIN_ROOF - 0.45, MAIN_ROOF, ('omitka_seda', 0.95), off=0.08)
        # přízemí do nábřeží: výlohy
        for p, q in ((( 2.1, 2.0), (-0.1, 6.3)), ((-0.1, 6.3), (-1.3, 14.2)), ((-1.3, 14.2), (-1.6, 21.4))):
            pp, qq = np.array(p), np.array(q)
            dd = qq - pp
            nn = np.array([dd[1], -dd[0]]) / np.linalg.norm(dd)
            A, B = pp + nn * 0.05, qq + nn * 0.05
            G.poly_away([(A[0], 0.4, A[1]), (B[0], 0.4, B[1]), (B[0], 3.9, B[1]), (A[0], 3.9, A[1])], ('sklo', 1.15), (5, 2, 10))
    # nábřežní vlnitá fasáda (3 úseky půdorysu)
    wavy_facade(G, (-0.1, 6.3), (-1.3, 14.2), 4.4, MAIN_ROOF - 0.6, 7, 2, 0.3, 'nabrezi_a')
    wavy_facade(G, (-1.3, 14.2), (-1.6, 21.4), 4.4, MAIN_ROOF - 0.6, 7, 2, 1.7, 'nabrezi_b')
    wavy_facade(G, (2.1, 2.0), (-0.1, 6.3), 4.4, MAIN_ROOF - 0.6, 7, 1, 2.5, 'nabrezi_c')
    # střešní nástavba z tmavého plechu (fotky 01, 02)
    G.part('strecha_nastavba')
    nast = [(15.6, -9.8), (21.4, -10.2), (21.8, -1.0), (15.6, -1.0)]
    G.prism(nast, WAVY_ROOF, WAVY_ROOF + 3.4, ('plech_tmavy', 1.1), mtop=('plech_tmavy', 1.2))
    if lo:
        for i in range(10):
            x = 15.9 + i * 0.6
            G.box((x, WAVY_ROOF + 3.4, -5.5), (0.08, 0.12, 8.6), ('plech', 1.0))
        g4.railing(G, main, MAIN_ROOF, h=1.0, pitch=3.0, m='ocel', off=-0.3)
    # --- vlnitý blok do Resslovy (východně od Ginger)
    G.part('blok_resslova')
    rb = [(16.0, -3.0), (16.0, -10.8), (21.0, -11.2), (22.2, -9.5), (22.4, -3.1)]
    G.prism(rb, 0.0, WAVY_ROOF, ('omitka', 0.97), mtop=('plech', 1.1))
    if lo:
        G.prism(rb, 0.0, 4.2, ('omitka_seda', 0.95), top=False)
    wavy_facade(G, (16.0, -10.8), (21.0, -11.2), 4.6, WAVY_ROOF - 0.6, 6, 2, 0.9, 'resslova')
    # --- Fred a Ginger
    fred(G)
    ginger(G)
