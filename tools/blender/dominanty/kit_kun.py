"""Jezdecké sochy: parametrický kůň a jezdec z hladkých tažených těles (loft po kostře), pro vitkov.py (Žižka,
B. Kafka) a svaty_vaclav.py (sv. Václav, J. V. Myslbek). Čistý Python + numpy jako kit.py.

Postup: každá část těla (trup, krk, hlava, nohy, ocas, hříva, jezdec) je tažené těleso po kostře v rovině
souměrnosti (u dopředu, y nahoru, v doprava). Klíčové řezy (střed, výška nad/pod osou, poloviční šířka nahoře/dole,
exponent superelipsy) se interpolují Catmull-Romem, takže obrysy jsou plynulé (hrudník, záď, klenutý krk, kolena,
hlezna, spěnky a kopyta). Díly se prolínají (krk v hrudi, nohy v trupu), na soše z dálky to nevadí a drží rozpočet.
Rozměry jsou v násobcích výšky koně v kohoutku (hw); 1 = kohoutek. Plochy nahoru dostanou zelenou patinu (déšť),
ostatní tmavý bronz (jako skutečné sochy).

    kun(G, c=(u, v), y0, hw, yaw, pose=…, rider=…)    # c = střed koně (pod sedlem), y0 = horní plocha podstavce

Rozpočet: lod0 ~4,5–6 k trojúhelníků na sochu (kůň ~3 k, jezdec ~1,5 k), lod1 ~400 (silueta).
"""
import math

import numpy as np

import kit
from kit import Frame

# Bronz soch: hnědozelený kov, ve světle teplejší a světlejší, ve stínu (spodní plochy) skoro černohnědý, na
# plochách k nebi zelená patina (déšť). Barva jde do vrcholů, AO se zapeče navrch.
kit.MATS.update({k: v for k, v in {
    'bronz_svetly': ((122, 110, 72), 0.4, 'bronz soch ve světle (hnědozelený)'),
    'bronz_hnedy': ((84, 78, 56), 0.4, 'bronz soch (hnědozelený kov, světlo a stín dělá osvětlení)'),
    'bronz_stin': ((52, 47, 36), 0.3, 'bronz soch ve stínu (spodní plochy)'),
    'bronz_patina': ((84, 98, 80), 0.32, 'zelená patina na plochách k nebi'),
}.items() if k not in kit.MATS})

M_DARK = ('bronz_stin', 1.0)
M_MID = ('bronz_hnedy', 1.0)
M_LIT = ('bronz_svetly', 1.0)
M_PAT = ('bronz_patina', 1.0)


# ------------------------------------------------------------------------------------------------ interpolace a loft
def _cr(P, n):
    """Catmull-Rom přes klíče P (k, d), n vzorků na úsek, vrací ((k-1)·n+1, d)."""
    P = np.asarray(P, float)
    if len(P) < 2 or n <= 1 and len(P) == 2:
        return P
    ext = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = ext[i:i + 4]
        for j in range(n):
            t = j / n
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return np.array(out)


def _bronze(G, pts, mode):
    """Materiál podle sklonu plochy: nahoru patina, svisle přechod, dolů tmavý bronz."""
    if mode != 'auto':
        G.poly(pts, mode)
        return
    P = G.world(np.asarray(pts, float))
    n = np.cross(P[1] - P[0], P[2] - P[0])
    if len(P) > 3:
        n = n + np.cross(P[2] - P[0], P[3] - P[0])
    ln = np.linalg.norm(n)
    ny = n[1] / ln if ln > 1e-12 else 0.0
    G.poly(pts, M_PAT if ny > 0.94 else M_MID)


def loft(G, keys, nseg=12, spans=3, m='auto', cap0=True, cap1=True, lateral=(0.0, 0.0, 1.0)):
    """Tažené těleso. keys = [(u, y, v, up, dn, wt, wb[, e[, arc]])…]: střed řezu (u, y, v), výška řezu nad osou (up,
    směr kolmý na osu v rovině u-y, „nahoru/vpřed“) a pod ní (dn), poloviční šířka v horní a dolní půlce (wt, wb),
    exponent superelipsy e (2 = elipsa, víc = hranatější) a průhyb arc (boky řezu se ohnou dolů o arc·(v/w)², plášť).
    Řez je kolmý na tečnu osy promítnutou do roviny u-y; lateral = směr šířky (v)."""
    K = []
    for k in keys:
        k = list(k) + [2.0, 0.0][len(k) - 7:] if len(k) < 9 else list(k)
        K.append(k[:9])
    if G.lod >= 1:          # lod1: každý druhý řez, nejvýš 6 stran (silueta)
        if len(K) > 4:
            K = K[::2] + ([K[-1]] if (len(K) - 1) % 2 else [])
        nseg = min(nseg, 6)
        spans = 1
    S = _cr(K, spans)
    C = S[:, 0:3]
    T = np.gradient(C, axis=0)
    lat = np.asarray(lateral, float)
    rings = []
    ang = [2 * math.pi * i / nseg for i in range(nseg)]
    for j in range(len(S)):
        t = T[j].copy()
        t -= lat * float(t @ lat)
        ln = np.linalg.norm(t)
        t = t / ln if ln > 1e-9 else np.array([1.0, 0, 0])
        nrm = np.cross(lat, t)          # v × t: pro t = +u je to +y (nahoru), pro t = −y je to +u (vpřed)
        up, dn, wt, wb, e, arc = S[j, 3:9]
        e = max(1.2, e)
        ring = []
        for a in ang:
            s, c = math.sin(a + math.pi / 2), math.cos(a + math.pi / 2)    # i = 0 nahoře
            ss = math.copysign(abs(s) ** (2 / e), s)
            cc = math.copysign(abs(c) ** (2 / e), c)
            h = up if ss > 0 else dn
            w = wb + (wt - wb) * (1 + s) / 2
            off = h * ss - arc * cc * cc
            ring.append(C[j] + nrm * off + lat * (w * cc))
        rings.append(ring)
    # orientace: normála plochy ve středu tělesa ven od osy (radiálně, bez podélné složky)
    jm = max(0, len(rings) // 2 - 1)
    flip = 0.0
    for i in range(nseg):
        a0, a1, b1 = rings[jm][i], rings[jm][(i + 1) % nseg], rings[jm + 1][(i + 1) % nseg]
        flip += float(np.cross(a1 - a0, b1 - a0) @ ((a0 + a1) / 2 - C[jm]))
    flip = flip < 0
    for j in range(len(rings) - 1):
        A, B = rings[j], rings[j + 1]
        for i in range(nseg):
            k = (i + 1) % nseg
            q = [A[i], A[k], B[k], B[i]]
            _bronze(G, q[::-1] if flip else q, m)
    if cap0:
        r = rings[0]
        _bronze(G, r if flip else r[::-1], m)
    if cap1:
        r = rings[-1]
        _bronze(G, r[::-1] if flip else r, m)


def tube(G, pts, radii, nseg=8, spans=2, m='auto', cap0=True, cap1=True):
    """Kulatá trubka po bodech pts [(u, y, v)…] s poloměry radii (končetiny jezdce, ocas, otěže). Osa smí vybočit
    z roviny u-y: řez je kolmý na tečnu, šířka podél vektoru kolmého na tečnu a svislici."""
    if G.lod >= 1:
        nseg, spans = min(nseg, 4), 1
    P = _cr(np.asarray(pts, float), spans)
    R = _cr(np.asarray(radii, float).reshape(-1, 1), spans)[:, 0]
    T = np.gradient(P, axis=0)
    rings = []
    ref = np.array([0, 1.0, 0])
    for j in range(len(P)):
        t = T[j] / (np.linalg.norm(T[j]) or 1)
        r0 = ref if abs(t @ ref) < 0.9 else np.array([1.0, 0, 0])
        e1 = np.cross(t, r0)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(e1, t)
        rings.append([P[j] + R[j] * (math.cos(2 * math.pi * i / nseg) * e2 + math.sin(2 * math.pi * i / nseg) * e1)
                      for i in range(nseg)])
    jm = max(0, len(rings) // 2 - 1)
    a0, a1, b1 = rings[jm][0], rings[jm][1], rings[jm + 1][1]
    flip = float(np.cross(a1 - a0, b1 - a0) @ ((a0 + a1) / 2 - P[jm])) < 0
    for j in range(len(rings) - 1):
        A, B = rings[j], rings[j + 1]
        for i in range(nseg):
            k = (i + 1) % nseg
            q = [A[i], A[k], B[k], B[i]]
            _bronze(G, q[::-1] if flip else q, m)
    if cap0 and R[0] > 1e-4:
        _bronze(G, rings[0] if flip else rings[0][::-1], m)
    if cap1 and R[-1] > 1e-4:
        _bronze(G, rings[-1][::-1] if flip else rings[-1], m)


def blob(G, c, r, nseg=8, rings=5, m='auto'):
    """Elipsoid c = (u, y, v), r = (ru, ry, rv) (hlava jezdce, kopule palcátu, svaly)."""
    ru, ry, rv = r
    keys = []
    for j in range(rings + 1):
        a = math.pi * j / rings
        y = c[1] - ry * math.cos(a)
        s = max(math.sin(a), 0.0)
        keys.append((c[0], y, c[2], ru * s, ru * s, rv * s, rv * s))
    keys[0] = (c[0], c[1] - ry * 0.999, c[2], 1e-4, 1e-4, 1e-4, 1e-4)
    keys[-1] = (c[0], c[1] + ry * 0.999, c[2], 1e-4, 1e-4, 1e-4, 1e-4)
    loft(G, keys, nseg=nseg, spans=1, m=m, cap0=False, cap1=False)


def flag(G, p0, up, along, w, h, wave=0.04, n=6, m=M_DARK, tails=True):
    """Korouhev: oboustranná vlnitá deska od žerdi (p0 = horní roh u žerdi, up = směr žerdi, along = směr vlání)."""
    p0, up, along = (np.asarray(x, float) for x in (p0, up, along))
    side = np.cross(up, along)
    side /= np.linalg.norm(side) or 1
    cols = []
    for i in range(n + 1):
        s = i / n
        off = side * wave * math.sin(s * math.pi * 1.6)
        top = p0 + along * w * s + off - up * 0.04 * s
        bot = p0 - up * h + along * w * s + off + up * 0.05 * s
        if tails and i == n:       # vlaštovčí ocas
            mid = (top + bot) / 2 - along * w * 0.22
            cols.append((top, mid, bot))
            break
        cols.append((top, None, bot))
    for i in range(len(cols) - 1):
        a, _, b = cols[i]
        c, mid, d = cols[i + 1]
        if mid is not None:
            G.poly([a, c, mid, b], m)
            G.poly([b, mid, d], m)
            G.poly([b, mid, c, a], m)
            G.poly([d, mid, b], m)
        else:
            G.poly([a, c, d, b], m)
            G.poly([b, d, c, a], m)


# ------------------------------------------------------------------------------------------------ kůň
def _lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# Nohy: osa (u, y) kloubů a řezy (vpředu, vzadu, šířka). Stojící a zdvižená (krok) poloha se míchá podle pose.
FRONT_SEC = [(.11, .12, .075), (.095, .105, .092), (.055, .062, .062), (.058, .056, .07), (.038, .045, .044),
             (.034, .042, .038), (.045, .053, .048), (.037, .037, .042), (.053, .048, .057), (.058, .053, .061)]
FRONT_STAND = [(0.355, 0.84), (0.36, 0.62), (0.36, 0.45), (0.36, 0.31), (0.36, 0.25), (0.36, 0.15), (0.362, 0.085),
               (0.385, 0.045), (0.402, 0.02), (0.41, 0.0)]
FRONT_STEP = [(0.355, 0.84), (0.42, 0.64), (0.53, 0.585), (0.63, 0.55), (0.645, 0.49), (0.625, 0.38), (0.61, 0.32),
              (0.585, 0.28), (0.56, 0.255), (0.545, 0.245)]
FRONT_WALK = [(0.355, 0.84), (0.385, 0.62), (0.43, 0.46), (0.465, 0.33), (0.47, 0.27), (0.465, 0.17), (0.46, 0.105),
              (0.475, 0.06), (0.49, 0.03), (0.5, 0.012)]
HIND_SEC = [(.16, .18, .075), (.15, .14, .10), (.10, .115, .09), (.06, .078, .064), (.052, .10, .064),
            (.04, .05, .046), (.034, .044, .039), (.045, .053, .048), (.037, .037, .042), (.053, .048, .057),
            (.058, .053, .061)]
HIND_STAND = [(-0.40, 0.86), (-0.38, 0.64), (-0.405, 0.50), (-0.445, 0.39), (-0.475, 0.30), (-0.47, 0.22),
              (-0.46, 0.13), (-0.455, 0.085), (-0.432, 0.045), (-0.415, 0.02), (-0.408, 0.0)]
HIND_BACK = [(-0.40, 0.86), (-0.40, 0.64), (-0.44, 0.50), (-0.50, 0.40), (-0.545, 0.31), (-0.55, 0.23),
             (-0.555, 0.135), (-0.56, 0.09), (-0.545, 0.05), (-0.535, 0.022), (-0.53, 0.0)]


def _shift(J, du):
    """Noha šikmo: kopyto posunuté o du (vpřed +), kloub u trupu na místě, mezi tím úměrně výšce."""
    if not du:
        return J
    y0 = J[0][1]
    return [(u + du * (y0 - y) / y0, y) for u, y in J]


def _leg(G, joints, secs, v, feather, nseg, spans, m, thick=1.0):
    keys = []
    for i, ((u, y), (f, b, w)) in enumerate(zip(joints, secs)):
        k = thick if i else min(thick, 1.0) * 0.8     # horní řez schovaný v trupu (okraj nesmí vyčnívat ze zádě)
        if feather and i >= len(secs) - 4:      # chlupaté spěnky chladnokrevníka
            k = thick + feather * (1.0 if i < len(secs) - 1 else 0.6)
        keys.append((u, y, v, f * k, b * k, w * k, w * k))
    loft(G, keys, nseg=nseg, spans=spans, m=m, cap0=False, cap1=True)


# Krk a hlava vůči přednímu bodu hrudi (u = 0 na hrudi): krk (u, y, nad osou = hřeben, pod osou = hrdlo, šířka),
# hlava (osa od týla k nozdrám). 'tuck' = Kafkův chladnokrevník: dlouhý krk klenutý dopředu jako labuť, hlava visí
# kolmo dolů s bradou k hrudi (týl ~1,1, nozdry ~0,66 nad zemí). 'proud' = Myslbek: krk vzhůru, hlava sebraná,
# nozdry ve výšce kohoutku.
HEADS = {
    'tuck': dict(neck=[(-0.28, 0.80, .17, .25, .22), (-0.12, 0.93, .2, .23, .21), (0.03, 1.01, .18, .19, .18),
                       (0.16, 1.02, .14, .15, .14), (0.25, 0.98, .1, .11, .105)],
                 head=[(0.29, 1.01), (0.28, 0.91), (0.262, 0.81), (0.246, 0.725), (0.235, 0.66), (0.23, 0.635)]),
    'proud': dict(neck=[(-0.28, 0.80, .17, .20, .19), (-0.15, 1.0, .16, .17, .165), (-0.05, 1.16, .14, .13, .14),
                        (0.02, 1.28, .11, .10, .115), (0.055, 1.35, .085, .08, .095)],
                  head=[(0.07, 1.39), (0.105, 1.30), (0.13, 1.18), (0.15, 1.07), (0.16, 0.99), (0.162, 0.965)]),
}
HEAD_SEC = [(.065, .10, .085, .085), (.07, .135, .105, .1), (.06, .085, .078, .075), (.05, .065, .062, .06),
            (.055, .07, .068, .066), (.03, .035, .035, .035)]
BODY = [(-0.59, 0.885, 0.75, .04, .035, 2.0), (-0.57, 0.95, 0.665, .155, .13, 2.0),
        (-0.51, 0.99, 0.60, .235, .19, 2.05), (-0.40, 1.0, 0.565, .265, .225, 2.1), (-0.26, 0.985, 0.535, .27, .25, 2.1),
        (-0.08, 0.952, 0.51, .28, .275, 2.05), (0.08, 0.958, 0.50, .28, .27, 2.05), (0.22, 1.0, 0.505, .245, .235, 2.05),
        (0.34, 0.985, 0.535, .235, .2, 2.05), (0.445, 0.89, 0.595, .2, .15, 2.0), (0.51, 0.815, 0.65, .125, .09, 2.0),
        (0.54, 0.765, 0.69, .035, .03, 2.0)]
CHEST = 0.535

# Boční obrysy obkreslené z fotek (jednotky kohoutku, u = 0 pod sedlem, zem y = 0). body: (u, hřbet, břicho,
# poloviční šířka nahoře, dole) zezadu dopředu; neck: osa krku (u, y, nad osou = hřeben, pod osou = hrdlo, šířka);
# head: osa hlavy od týla k nozdrám; tail: řezy ocasu (u, y, v, up, dn, wt, wb). Šířky jsou konečné (bez heavy).
PROFILES = {
    # Kafka (Vítkov): obkresleno z fotky 03_detail (Commons, čistý bok zespodu), 490 px = kohoutek, zem y 838 px,
    # u = 0 v x 680 px. Kohoutek ~1,0, záď 0,94, ocas od vrchu zádě až skoro k zemi, břicho 0,37 (krátké nohy),
    # hruď vystupuje do u 0,55, krk z kohoutku klenutý vzhůru k týlu (1,10), hlava sklopená nosem dolů (nozdry 0,6).
    'kafka': dict(
        body=[(-0.752, 0.77, 0.63, .03, .03), (-0.735, 0.80, 0.575, .11, .11), (-0.70, 0.835, 0.525, .175, .19),
              (-0.65, 0.87, 0.48, .22, .24),
              (-0.58, 0.905, 0.46, .25, .27), (-0.45, 0.935, 0.44, .27, .28), (-0.33, 0.935, 0.40, .285, .29),
              (-0.18, 0.905, 0.375, .30, .30), (0.0, 0.92, 0.37, .30, .29), (0.18, 0.975, 0.41, .285, .265),
              (0.32, 0.99, 0.48, .26, .24), (0.44, 0.93, 0.53, .24, .21), (0.52, 0.85, 0.57, .20, .16),
              (0.555, 0.76, 0.62, .12, .10), (0.57, 0.70, 0.66, .03, .03)],
        neck=[(0.28, 0.78, .22, .22, .24), (0.44, 0.89, .20, .17, .22), (0.60, 0.96, .165, .18, .20),
              (0.75, 0.98, .14, .19, .17), (0.88, 0.99, .11, .13, .13)],
        head=[(0.95, 1.06), (0.928, 0.96), (0.905, 0.875), (0.865, 0.78), (0.828, 0.68), (0.812, 0.64)],
        tail=[(-0.72, 0.82, 0.0, .045, .045, .05, .05), (-0.765, 0.74, 0.0, .06, .06, .055, .055),
              (-0.82, 0.60, 0.005, .07, .07, .06, .06), (-0.90, 0.42, 0.01, .08, .075, .065, .06),
              (-0.99, 0.25, 0.015, .08, .07, .06, .055), (-1.06, 0.13, 0.02, .06, .05, .045, .04),
              (-1.09, 0.09, 0.02, .015, .015, .015, .015)]),
    # Myslbek (sv. Václav): štíhlejší teplokrevník, hřbet kratší, břicho výš (0,5), krk z kohoutku strmě vzhůru
    # (~55°), týl ~1,48, hlava sebraná skoro svisle (nozdry ~1,0); obrys podle fotek 00, 03 a 05 (3/4 pohledy).
    'myslbek': dict(
        body=[(-0.62, 0.84, 0.74, .03, .03), (-0.605, 0.90, 0.64, .12, .12), (-0.55, 0.955, 0.57, .19, .20),
              (-0.45, 0.985, 0.535, .22, .23), (-0.32, 0.975, 0.50, .235, .24), (-0.16, 0.945, 0.475, .25, .25),
              (0.0, 0.95, 0.465, .255, .25), (0.15, 0.985, 0.48, .245, .23), (0.28, 1.0, 0.53, .225, .21),
              (0.39, 0.96, 0.57, .21, .18), (0.47, 0.88, 0.60, .18, .14), (0.51, 0.80, 0.64, .11, .09),
              (0.525, 0.74, 0.68, .03, .03)],
        neck=[(0.24, 0.80, .20, .22, .21), (0.36, 0.98, .18, .17, .19), (0.45, 1.15, .155, .14, .165),
              (0.52, 1.30, .12, .11, .135), (0.56, 1.40, .09, .085, .105)],
        head=[(0.585, 1.47), (0.625, 1.37), (0.66, 1.25), (0.685, 1.14), (0.70, 1.06), (0.705, 1.035)],
        tail=[(-0.585, 0.93, 0.0, .04, .04, .04, .04), (-0.625, 0.89, 0.0, .05, .045, .045, .045),
              (-0.66, 0.76, 0.005, .055, .05, .05, .05), (-0.675, 0.56, 0.01, .06, .055, .055, .055),
              (-0.665, 0.36, 0.015, .06, .055, .05, .05), (-0.65, 0.25, 0.015, .025, .025, .025, .025)]),
}


def horse(G, pose, heavy=1.0, lo=True):
    """Kůň v jednotkách kohoutku, rámec (u vpřed, y nahoru, v doprava), u = 0 pod sedlem. pose: lf/rf ∈ ⟨0, 1⟩
    zdvižená přední s ohnutým kolenem, lf_walk/rf_walk předkročená přední na zemi, lh/rh zanožená zadní,
    head 'tuck' / 'proud' (HEADS), length = délka trupu (1 = teplokrevník, ~1,2 chladnokrevník), leg = tloušťka
    nohou, feather = rousy na spěnkách, tail 'long' / 'mid'. Vrací body hlavy (pro otěže)."""
    seg = 13 if lo else 6
    sp = 2 if lo else 1
    hv = heavy
    ln = pose.get('length', 1.0)
    PR = PROFILES.get(pose.get('profile'))
    # ---------------- trup
    keys = []
    dp = pose.get('depth', 0.0)
    mu_ = pose.get('muscle', 0.0)
    if PR:      # obrys z fotky: délky a šířky jsou konečné
        ln, hv_b, dp = 1.0, 1.0, 0.0
        src = [(u, t, b, wt, wb, 2.05) for u, t, b, wt, wb in PR['body']]
    else:
        hv_b = hv
        src = BODY
    for u, t, b, wt, wb, e in src:
        b = b - dp * max(0.0, 1.0 - abs(u - 0.02) / 0.6)     # hlubší hrudník a břicho (chladnokrevník)
        c = (t + b) / 2
        sh = math.exp(-((u - 0.38) / 0.11) ** 2)          # plece a hruď
        cr = math.exp(-((u + 0.42) / 0.13) ** 2)          # záď a stehna (kulatá „jablka“ zezadu)
        ft_ = 1 + mu_ * (0.07 * sh + 0.05 * cr)
        fb_ = 1 + mu_ * (0.09 * sh + 0.11 * cr)
        t = t + mu_ * 0.015 * cr                            # klenutá záď
        c = (t + b) / 2
        keys.append((u * ln, c, 0.0, t - c, c - b, wt * hv_b * ft_, wb * hv_b * fb_, e))
    loft(G, keys, nseg=seg + 3 if lo else seg, spans=sp, cap0=True, cap1=True)
    # ---------------- krk a hlava (vůči hrudi)
    H = HEADS[pose.get('head', 'tuck')]
    cu = CHEST * ln
    nk = pose.get('neck', 1.0)
    hs_ = pose.get('head_scale', 1.0)
    if PR:
        neck = [(u, y, a * nk, b * nk, w * nk) for u, y, a, b, w in PR['neck']]
        head = [tuple(p) for p in PR['head']]
        nw = 1.0
    else:
        neck = [(u + cu, y, a * nk, b * nk, w * nk) for u, y, a, b, w in H['neck']]
        h0 = np.array(H['head'][0])
        head = [tuple(h0 + (np.array(p) - h0) * hs_ + [cu, 0.0]) for p in H['head']]
        nw = hv
    loft(G, [(u, y, 0.0, a, b, w * nw, w * nw) for u, y, a, b, w in neck], nseg=seg, spans=sp, cap0=False, cap1=False)
    loft(G, [(u, y, 0.0, a * hs_, b * hs_, wt * hs_, wb * hs_) for (u, y), (a, b, wt, wb) in zip(head, HEAD_SEC)],
         nseg=seg, spans=sp, cap0=True, cap1=True)
    hp = np.array(head[0])
    hd = np.array(head[-1]) - hp
    hd /= np.linalg.norm(hd)
    fwd = np.array([-hd[1], hd[0]])       # kolmo na hlavu, vpřed (čelo)
    if lo:
        for sv in (-1, 1):
            # uši: od týla nahoru, špičky mírně vpřed
            e0 = hp + fwd * 0.01
            tip = e0 - hd * 0.12 + fwd * 0.035
            loft(G, [(e0[0], e0[1], sv * 0.05, .024, .016, .022, .022),
                     (e0[0] * .5 + tip[0] * .5, e0[1] * .5 + tip[1] * .5, sv * 0.06, .022, .012, .02, .02),
                     (tip[0], tip[1], sv * 0.068, .003, .003, .003, .003)], nseg=6, spans=2, cap0=False, cap1=False)
            eye = hp + hd * 0.12 + fwd * 0.03
            blob(G, (eye[0], eye[1], sv * 0.085), (.02, .024, .016), nseg=6, rings=3)
            nos = np.array(head[-2]) + fwd * 0.03
            blob(G, (nos[0], nos[1], sv * 0.045), (.024, .026, .022), nseg=6, rings=3)
        # hříva: hřeben po horní linii krku až k týlu, pramen spadá na levý bok
        cr = np.array([(u, y) for u, y, _a, _b, _w in neck])
        T = np.gradient(cr, axis=0)
        mk = []
        side = pose.get('mane_side', -1)
        for j, ((u, y, a, b, w), t) in enumerate(zip(neck, T)):
            t = t / np.linalg.norm(t)
            nn = np.array([-t[1], t[0]])
            p = np.array([u, y]) + nn * (a * 0.82)
            thick = [.02, .065, .075, .065, .045][j] * pose.get('mane', 1.0)
            mk.append((p[0], p[1], side * 0.035, thick, thick * 0.3, .06 * hv, .085 * hv, 2.0, 0.05))
        top = hp + fwd * 0.035
        mk.append((top[0], top[1], side * 0.02, .03, .015, .045, .045, 2.0, 0.0))
        loft(G, mk, nseg=10, spans=2, cap0=True, cap1=True)
        if pose.get('mane_long'):     # dlouhá vlnitá hříva spadá po boku krku až k plecím
            ml = []
            for j, (u, y, a, b, w) in enumerate(neck):
                t = T[j] / np.linalg.norm(T[j])
                nn = np.array([-t[1], t[0]])
                p = np.array([u, y]) + nn * (a * 0.35) + np.array([-0.03 * j, 0.0])
                hang = [.05, .12, .15, .12, .06][j] * pose['mane_long']
                ml.append((p[0], p[1] - hang * 0.3, side * (w * hv * 0.72), .03, hang, .05, .04, 2.0, 0.0))
            loft(G, ml, nseg=8, spans=2, cap0=True, cap1=True)
    mu = pose.get('muscle', 0.0)     # svaly: plec a záď v řezech trupu, předloktí a bérec jako překrývající tělesa
    # ---------------- nohy
    lt = pose.get('leg', 1.0)
    ft = pose.get('feather', 0.0)
    ls = 11 if lo else 5

    def scl(J):
        return [(u * ln, y) for u, y in J]
    for sv, amt, walk in ((-1, pose.get('lf', 0.0), pose.get('lf_walk', 0.0)), (1, pose.get('rf', 0.0), pose.get('rf_walk', 0.0))):
        J = [_lerp(_lerp(a, c, walk), b, amt) for a, b, c in zip(FRONT_STAND, FRONT_STEP, FRONT_WALK)]
        J = _shift(J, pose.get('du', {}).get('lf' if sv < 0 else 'rf', 0.0))
        _leg(G, scl(J), FRONT_SEC, sv * 0.125 * hv, ft, ls, 1, 'auto', lt)
        if mu > 0:     # předloktí: sval vpředu a zvenku nahoře, k zápěstí se zužuje
            Js = scl(J)
            a1, a2 = np.array(Js[1]), np.array(Js[2])
            m1 = a1 * 0.8 + a2 * 0.2
            m2 = a1 * 0.35 + a2 * 0.65
            if lo:
                loft(G, [(Js[0][0], Js[0][1] - 0.1, sv * 0.13 * hv, .05, .05, .05, .05),
                         (m1[0] + 0.012, m1[1], sv * 0.132 * hv, .095 * mu * lt, .07 * mu * lt, .075 * mu * lt, .075 * mu * lt),
                         (m2[0] + 0.006, m2[1], sv * 0.128 * hv, .062 * mu * lt, .055 * mu * lt, .06 * mu * lt, .06 * mu * lt),
                         (a2[0], a2[1] - 0.04, sv * 0.125 * hv, .01, .01, .01, .01)], nseg=10, spans=2, cap0=False, cap1=False)
    for sv, amt in ((-1, pose.get('lh', 0.0)), (1, pose.get('rh', 0.0))):
        J = [_lerp(a, b, amt) for a, b in zip(HIND_STAND, HIND_BACK)]
        J = _shift(J, pose.get('du', {}).get('lh' if sv < 0 else 'rh', 0.0))
        _leg(G, scl(J), HIND_SEC, sv * 0.14 * hv, ft, ls, 1, 'auto', lt)
        if mu > 0:     # bérec (holeň zadní nohy): sval vzadu nad hleznem
            Js = scl(J)
            a1, a2 = np.array(Js[1]), np.array(Js[3])
            m1 = a1 * 0.5 + a2 * 0.5
            if lo:
                loft(G, [(a1[0], a1[1] + 0.04, sv * 0.14 * hv, .05, .05, .05, .05),
                         (m1[0] - 0.012, m1[1], sv * 0.142 * hv, .07 * mu * lt, .09 * mu * lt, .07 * mu * lt, .07 * mu * lt),
                         (a2[0] - 0.006, a2[1] + 0.01, sv * 0.14 * hv, .01, .01, .01, .01)], nseg=10, spans=2, cap0=False, cap1=False)
    # ---------------- ocas (hustý svazek žíní, kořen nad hýžděmi)
    r0 = -0.585 * ln
    if PR and pose.get('tail', 'profile') == 'profile':
        tl = PR['tail']
    elif pose.get('tail') == 'flare':     # Kafka: hustý ocas odstává od hýždí a rozšiřuje se dolů
        tl = [(r0 + 0.02, 0.93, 0.0, .05, .05, .05, .05), (r0 - 0.05, 0.89, 0.0, .06, .055, .055, .055),
              (r0 - 0.10, 0.74, 0.005, .07, .065, .06, .06), (r0 - 0.14, 0.52, 0.01, .085, .08, .065, .065),
              (r0 - 0.16, 0.30, 0.015, .095, .085, .065, .06), (r0 - 0.15, 0.15, 0.02, .08, .06, .05, .045),
              (r0 - 0.13, 0.09, 0.02, .02, .02, .02, .02)]
    elif pose.get('tail', 'long') == 'long':
        tl = [(r0 + 0.02, 0.93, 0.0, .04, .04, .04, .04), (r0 - 0.035, 0.89, 0.0, .05, .045, .045, .045),
              (r0 - 0.07, 0.76, 0.005, .055, .05, .05, .05), (r0 - 0.085, 0.56, 0.01, .06, .055, .055, .055),
              (r0 - 0.075, 0.36, 0.015, .06, .055, .05, .05), (r0 - 0.06, 0.25, 0.015, .025, .025, .025, .025)]
    else:
        tl = [(r0 + 0.02, 0.93, 0.0, .04, .04, .04, .04), (r0 - 0.04, 0.88, 0.0, .05, .045, .045, .045),
              (r0 - 0.08, 0.72, 0.0, .055, .05, .05, .05), (r0 - 0.085, 0.52, 0.0, .05, .045, .045, .045),
              (r0 - 0.075, 0.40, 0.0, .02, .02, .02, .02)]
    loft(G, tl, nseg=11 if lo else 5, spans=sp, cap0=True, cap1=True)
    return dict(head=head, neck=neck)


# ------------------------------------------------------------------------------------------------ jezdec
def rider(G, cfg, lo=True):
    """Jezdec v rámci koně (jednotky kohoutku). cfg: s = měřítko postavy (1 = muž 1,75 m na koni 1,6 m), u0 = sedlo,
    head = 'kapuce' (Žižka: čepice s kroužkovou kapucí) / 'prilba' (sv. Václav: přilba se špičkou),
    arm_r / arm_l = (loket, ruka) v jednotkách kohoutku, weapon = 'palcat' / 'kopi', cloak = délka pláště (0 = bez),
    beard = vous, bend = předklon trupu."""
    s = cfg.get('s', 1.0)
    u0 = cfg.get('u0', 0.08)
    seat = cfg.get('seat', 0.975)
    lean = cfg.get('lean', 0.0)
    seg = 12 if lo else 6
    sp = 2 if lo else 1

    def P(u, y, v=0.0):          # body jezdce kolem sedla v měřítku s, předklon posune horní partie dopředu
        yy = seat + y * s
        return (u0 + u * s + lean * y * s, yy, v * s)
    # sedlo (zadní a přední rozsocha) a sedlová deka přes hřbet
    if lo:
        loft(G, [(u0 - 0.15, seat - 0.02, 0.0, .035, .02, .06, .06), (u0 - 0.12, seat - 0.01, 0.0, .03, .03, .15, .16, 2.0, .09),
                 (u0 + 0.06, seat - 0.01, 0.0, .03, .03, .15, .16, 2.0, .09), (u0 + 0.12, seat + 0.015, 0.0, .045, .02, .06, .06)],
             nseg=11, spans=1)
    # trup (osa nahoru: up = záda, dn = hruď)
    tor = [(0.0, 0.03, .085, .08, .13, .14), (0.01, 0.12, .075, .085, .12, .125), (0.015, 0.22, .08, .10, .145, .135),
           (0.01, 0.30, .075, .085, .165, .16), (0.01, 0.345, .05, .05, .10, .12), (0.015, 0.39, .035, .035, .04, .04)]
    loft(G, [P(u, y) + (a * s, b * s, wt * s, wb * s) for u, y, a, b, wt, wb in tor], nseg=seg, spans=sp, cap0=True,
         cap1=False)
    # hlava
    hc = P(0.02, 0.45)
    hr = (.06 * s, .075 * s, .055 * s)
    blob(G, hc, hr, nseg=seg - 2 if lo else 6, rings=6 if lo else 3)
    if lo and cfg.get('beard', False):
        loft(G, [P(0.06, 0.43, 0) + (.02 * s, .02 * s, .045 * s, .045 * s), P(0.085, 0.395) + (.03 * s, .02 * s, .05 * s, .045 * s),
                 P(0.075, 0.345) + (.02 * s, .01 * s, .02 * s, .02 * s)], nseg=8, spans=2)
    hd = cfg.get('head', 'kapuce')
    if hd == 'kapuce':
        # čepice (kulatá, s okrajem) a kroužková kapuce přes ramena
        loft(G, [P(0.015, 0.47) + (.07 * s, .07 * s, .066 * s, .066 * s), P(0.015, 0.5) + (.065 * s, .065 * s, .062 * s, .062 * s),
                 P(0.01, 0.54) + (.045 * s, .045 * s, .043 * s, .043 * s), P(0.005, 0.56) + (.005 * s, .005 * s, .005 * s, .005 * s)],
             nseg=seg - 2 if lo else 6, spans=sp, cap0=True, cap1=False)
        if lo:
            tube(G, [P(0.075, 0.48), P(0.082, 0.43)], [.009 * s, .007 * s], nseg=4, spans=1)       # nánosník
            # kroužková kapuce kolem obličeje (rámuje tvář, zezadu přes temeno)
            loft(G, [P(-0.005, 0.505) + (.07 * s, .06 * s, .07 * s, .072 * s), P(-0.012, 0.45) + (.078 * s, .045 * s, .073 * s, .076 * s),
                     P(-0.01, 0.395) + (.075 * s, .05 * s, .078 * s, .085 * s)], nseg=seg, spans=1, cap0=True, cap1=False)
            loft(G, [P(0.01, 0.46) + (.068 * s, .03 * s, .066 * s, .066 * s), P(0.01, 0.40) + (.072 * s, .065 * s, .085 * s, .09 * s),
                     P(0.01, 0.335) + (.09 * s, .10 * s, .175 * s, .175 * s, 2.0, .015 * s),
                     P(0.01, 0.25) + (.088 * s, .107 * s, .168 * s, .155 * s)], nseg=seg, spans=2, cap0=False, cap1=False)
    else:
        # přilba se špičkou a nánosníkem
        loft(G, [P(0.015, 0.455) + (.068 * s, .068 * s, .064 * s, .064 * s), P(0.015, 0.50) + (.063 * s, .063 * s, .06 * s, .06 * s),
                 P(0.012, 0.535) + (.045 * s, .045 * s, .043 * s, .043 * s), P(0.005, 0.585) + (.006 * s, .006 * s, .006 * s, .006 * s)],
             nseg=seg - 2 if lo else 6, spans=sp, cap0=True, cap1=False)
        if lo:
            tube(G, [P(0.08, 0.47), P(0.083, 0.42)], [.008 * s, .006 * s], nseg=4, spans=1)
            loft(G, [P(0.0, 0.455) + (.07 * s, .05 * s, .066 * s, .066 * s), P(-0.01, 0.39) + (.07 * s, .045 * s, .07 * s, .075 * s),
                     P(-0.015, 0.345) + (.08 * s, .07 * s, .14 * s, .14 * s, 2.0, .02 * s)], nseg=seg, spans=2, cap0=False,
                 cap1=False)
    # stehna a holeně přes boky koně (koleno vpřed, chodidla ve třmenech)
    for sv in (-1, 1):
        hip = P(0.0, 0.05, sv * 0.09)
        kx, ky, ax, ay, lv = cfg.get('leg', (0.16, 0.86, 0.10, 0.63, 0.285))
        knee = (u0 + kx * s, ky, sv * (lv * cfg.get('heavy', 1.0)))
        ank = (u0 + ax * s, ay, sv * ((lv - 0.015) * cfg.get('heavy', 1.0)))
        toe = (u0 + (ax + 0.07) * s, ay - 0.02, sv * ((lv - 0.015) * cfg.get('heavy', 1.0)))
        tube(G, [hip, knee, ank], [.075 * s, .055 * s, .042 * s], nseg=seg - 3 if lo else 5, spans=sp, cap0=False)
        if lo:
            tube(G, [ank, toe], [.045 * s, .03 * s], nseg=6, spans=1)
            G.poly([(ank[0] - .04 * s, ank[1] - .05 * s, ank[2] - .03 * sv), (ank[0] + .1 * s, ank[1] - .05 * s, ank[2] - .03 * sv),
                    (ank[0] + .1 * s, ank[1] - .05 * s, ank[2] + .03 * sv), (ank[0] - .04 * s, ank[1] - .05 * s, ank[2] + .03 * sv)][::sv],
                   M_DARK)
            tube(G, [(ank[0], ank[1] - .04, ank[2]), (ank[0] - .01, 0.88, ank[2] * 0.9)], [.006, .006], nseg=4, spans=1,
                 cap0=False, cap1=False)       # třmen
    # sukně kabátce přes stehna
    if lo:
        loft(G, [P(0.01, 0.13) + (.078 * s, .088 * s, .123 * s, .128 * s), P(0.0, 0.04) + (.092 * s, .10 * s, .16 * s, .17 * s, 2.0, .02 * s),
                 P(-0.01, -0.07) + (.10 * s, .11 * s, .19 * s, .20 * s, 2.0, .10 * s)], nseg=seg, spans=2, cap0=False,
             cap1=False)
    # paže: rameno -> loket -> ruka
    for sv, key in ((-1, 'arm_l'), (1, 'arm_r')):
        sh = P(0.0, 0.31, sv * 0.13)
        el, ha = cfg[key]
        el = (u0 + el[0] * s, seat + el[1] * s, el[2] * s)
        ha = (u0 + ha[0] * s, seat + ha[1] * s, ha[2] * s)
        tube(G, [sh, el, ha], [.055 * s, .045 * s, .034 * s], nseg=seg - 3 if lo else 5, spans=sp)
        if lo:
            blob(G, ha, (.03 * s, .03 * s, .028 * s), nseg=6, rings=3)
        cfg.setdefault('_hand', {})[key] = np.array(ha)
    # plášť: od ramen dolů přes záď koně
    cl = cfg.get('cloak', 0.0)
    cw = cfg.get('cloak_w', 1.0)       # šířka a převis pláště přes boky koně
    if cl > 0:
        # průhyb záporný: boky pláště se stáčejí dopředu kolem ramen a přes boky koně
        keys = [P(-0.075, 0.34) + (.025 * s, .02 * s, .15 * s, .15 * s, 2.0, -.03 * s),
                P(-0.105, 0.22) + (.025 * s, .02 * s, .2 * s, .21 * s, 2.0, -.08 * s),
                P(-0.15, 0.09) + (.025 * s, .02 * s, .25 * s, .26 * s, 2.0, -.13 * s)]
        if cl > 0.5:
            d1, d2 = cfg.get('cloak_drop', (0.0, 0.05))     # pokles pláště za sedlem (musí ležet nad zádí)
            keys.append((u0 - 0.24 * s, seat - d1, 0.0, .025 * s, .02 * s, .29 * s * cw, .30 * s * cw, 2.0, -.17 * s * cw))
            keys.append((u0 - 0.33 * s, seat - d2, 0.0, .02 * s, .02 * s, .27 * s * cw, .28 * s * cw, 2.0, -.17 * s * cw))
            # konec pláště se zaoblí a uzavře (bez plochých zubatých hran)
            keys.append((u0 - 0.40 * s, seat - d2 - 0.02, 0.0, .018 * s, .018 * s, .17 * s * cw, .18 * s * cw, 2.0, -.08 * s * cw))
            keys.append((u0 - 0.435 * s, seat - d2 - 0.035, 0.0, .012 * s, .012 * s, .05 * s * cw, .05 * s * cw, 2.0, -.01 * s))
        loft(G, keys, nseg=seg, spans=sp, cap0=False, cap1=True)
    # zbraň
    w = cfg.get('weapon')
    hr_ = cfg['_hand']['arm_r']
    if w == 'palcat':
        d = np.asarray(cfg.get('weapon_dir', (0.5, -0.8, 0.1)), float)
        d /= np.linalg.norm(d)
        a = hr_ - d * 0.05 * s
        b = hr_ + d * cfg.get('shaft', 0.30) * s
        tube(G, [a, b], [.012 * s, .012 * s], nseg=6 if lo else 4, spans=1)
        hb = b + d * 0.05 * s
        blob(G, tuple(hb), (.045 * s, .045 * s, .045 * s), nseg=8 if lo else 5, rings=4 if lo else 2)
        if lo:     # lamely palcátu
            for k in range(6):
                ang = 2 * math.pi * k / 6
                e1 = np.cross(d, [0, 0, 1.0])
                e1 /= np.linalg.norm(e1)
                e2 = np.cross(d, e1)
                o = hb + (math.cos(ang) * e1 + math.sin(ang) * e2) * .045 * s
                G.poly_away([tuple(hb - d * .05 * s), tuple(o + d * .02 * s), tuple(hb + d * .06 * s)], M_DARK, tuple(hb))
    elif w == 'kopi':
        d = np.asarray(cfg.get('weapon_dir', (0.12, 1.0, 0.0)), float)
        d /= np.linalg.norm(d)
        a = hr_ - d * 0.55 * s
        b = hr_ + d * 1.15 * s
        tube(G, [a, b], [.011 * s, .011 * s], nseg=6 if lo else 4, spans=1)
        tip = b + d * 0.10 * s
        tube(G, [b, tip], [.02 * s, .001 * s], nseg=4, spans=1, cap1=False)
        if cfg.get('banner', True):
            along = np.asarray(cfg.get('banner_dir', (1.0, 0.0, 0.0)), float)
            along -= d * float(along @ d)
            along /= np.linalg.norm(along)
            flag(G, b - d * 0.03 * s, d, along, 0.42 * s, 0.24 * s, wave=0.035 * s, n=6 if lo else 2, tails=lo)


# ------------------------------------------------------------------------------------------------ socha celkem
def kun(G, c, y0, hw, yaw=0.0, pose=None, rider_cfg=None, heavy=1.0):
    """Jezdecká socha: kůň s výškou v kohoutku hw (m) na ploše y0, střed (pod sedlem) c = (u, v) aktuálního rámce,
    hlava ve směru +u otočeném o yaw (stupně, od +u k +v). Bez rider_cfg jen kůň."""
    lo = G.lod == 0
    a = math.radians(yaw)
    U = np.array([math.cos(a), 0, math.sin(a)])
    V = np.array([-math.sin(a), 0, math.cos(a)])
    with G.at(Frame.make((c[0], y0, c[1]), U * hw, np.array([0, hw, 0.0]), V * hw)):
        info = horse(G, pose or {}, heavy=heavy, lo=lo)
        if rider_cfg:
            cfg = dict(rider_cfg, heavy=heavy)
            rider(G, cfg, lo=lo)
            if lo and cfg.get('reins', True):
                hl = cfg['_hand']['arm_l']
                h = info['head']
                bit = np.array(h[-2]) * 0.75 + np.array(h[-3]) * 0.25
                for sv in (-1, 1):
                    mid = (hl[0] * 0.5 + bit[0] * 0.5, max(hl[1], bit[1]) - 0.02, sv * 0.08)
                    tube(G, [tuple(hl), mid, (bit[0], bit[1], sv * 0.05)], [.007, .007, .007], nseg=4, spans=2,
                         cap0=False, cap1=False)


# ------------------------------------------------------------------------------------------------ stojící světec
def figure(G, c, y0, h, facing=0.0, kind='mnich'):
    """Stojící postava v rouchu (Myslbekovi světci u pomníku sv. Václava): c = (u, v), y0 = pata, h = výška (m),
    facing = směr pohledu (stupně od +u k +v). kind: 'kneZna' (Ludmila: závoj, čelenka, ruce u hrudi),
    'jeptiska' (Anežka: závoj, korunka, ruce sepjaté), 'mnich' (Prokop: vous, kříž v ruce), 'biskup' (Vojtěch: mitra,
    berla)."""
    lo = G.lod == 0
    a = math.radians(facing)
    U = np.array([math.cos(a), 0, math.sin(a)])
    V = np.array([-math.sin(a), 0, math.cos(a)])
    seg = 12 if lo else 6
    with G.at(Frame.make((c[0], y0, c[1]), U * h, np.array([0, h, 0.0]), V * h)):
        # roucho: lem rozšířený u země, pas, hruď, ramena (osa nahoru: up = záda, dn = hruď)
        robe = [(0.0, 0.0, .14, .15, .18, .19), (0.0, 0.03, .145, .155, .185, .19), (0.005, 0.3, .12, .125, .16, .165),
                (0.01, 0.52, .105, .115, .155, .155), (0.015, 0.68, .095, .11, .17, .165), (0.01, 0.78, .08, .085, .18, .175),
                (0.01, 0.82, .045, .045, .07, .08), (0.01, 0.85, .035, .035, .04, .04)]
        loft(G, [(u, y, 0.0, b, f, wt, wb) for u, y, b, f, wt, wb in robe], nseg=seg, spans=2 if lo else 1,
             cap0=True, cap1=False)
        blob(G, (0.02, 0.9, 0.0), (.055, .068, .05), nseg=seg - 2 if lo else 6, rings=5 if lo else 3)
        if not lo:
            return
        # paže v rukávech k hrudi
        for sv in (-1, 1):
            tube(G, [(0.0, 0.77, sv * 0.16), (0.06, 0.58, sv * 0.175), (0.15, 0.64, sv * 0.05)], [.05, .05, .04],
                 nseg=8, spans=2)
            blob(G, (0.16, 0.645, sv * 0.035), (.025, .022, .022), nseg=6, rings=3)
        if kind in ('kneZna', 'jeptiska'):
            # závoj přes hlavu a ramena, korunka
            loft(G, [(0.01, 0.97, 0.0, .05, .045, .05, .05), (0.0, 0.92, 0.0, .068, .05, .065, .065),
                     (-0.01, 0.84, 0.0, .075, .05, .09, .1), (-0.02, 0.72, 0.0, .09, .07, .16, .16, 2.0, .02)],
                 nseg=10, spans=2, cap0=True, cap1=False)
            loft(G, [(0.02, 0.955, 0.0, .052, .052, .05, .05), (0.02, 0.99, 0.0, .05, .05, .048, .048)], nseg=10, spans=1,
                 cap0=False, cap1=False)
            if kind == 'jeptiska':
                tube(G, [(0.16, 0.6, 0.0), (0.16, 0.74, 0.0)], [.012, .012], nseg=4, spans=1)       # kříž
                tube(G, [(0.16, 0.7, -0.04), (0.16, 0.7, 0.04)], [.01, .01], nseg=4, spans=1)
            else:
                G.box((0.15, 0.58, 0.0), (0.04, 0.09, 0.12), M_DARK)                              # kniha / šátek
        elif kind == 'mnich':
            loft(G, [(0.06, 0.885, 0.0, .02, .02, .04, .04), (0.075, 0.83, 0.0, .03, .02, .045, .04),
                     (0.07, 0.77, 0.0, .02, .01, .02, .02)], nseg=8, spans=2)                       # vous
            loft(G, [(-0.04, 0.84, 0.0, .03, .02, .08, .08), (-0.06, 0.76, 0.0, .03, .03, .11, .11, 2.0, .02),
                     (-0.07, 0.66, 0.0, .02, .02, .1, .1)], nseg=8, spans=2)                        # kápě na zádech
            G.box((0.15, 0.6, 0.0), (0.05, 0.13, 0.1), M_DARK)                                    # kniha
        elif kind == 'biskup':
            loft(G, [(0.02, 0.95, 0.0, .052, .052, .05, .05), (0.02, 1.02, 0.0, .04, .04, .045, .045),
                     (0.02, 1.07, 0.0, .006, .006, .03, .03)], nseg=8, spans=1, cap0=False, cap1=False)   # mitra
            loft(G, [(0.06, 0.885, 0.0, .02, .02, .04, .04), (0.075, 0.82, 0.0, .03, .02, .045, .04),
                     (0.07, 0.76, 0.0, .02, .01, .02, .02)], nseg=8, spans=2)                       # vous
            tube(G, [(0.12, 0.02, -0.2), (0.12, 1.02, -0.2)], [.014, .014], nseg=5, spans=1)          # berla
            tube(G, [(0.12, 1.02, -0.2), (0.17, 1.09, -0.2), (0.21, 1.04, -0.2), (0.18, 1.0, -0.2)], [.016, .016, .016, .012],
                 nseg=5, spans=2)
