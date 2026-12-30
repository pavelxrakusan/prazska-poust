"""Doplňky stavebnice pro skupinu G1 (Hradčany a Malá Strana): gotické opěrné oblouky, pilíře s fiálami, zdi s okny
mezi opěráky, balustrády, barokní okna a průčelí, rotační báně a lucerny, mostní oblouky.

Používá kit.py jen ke čtení (Geo, Frame, okna, římsy…). Konvence jako kit.py: rámec (u, y, v), stěna (s, y, n).
Navíc materiály G1 (přidané do kit.MATS při importu, klíče s předponou g1_).
"""
import math

import numpy as np

import kit
from kit import Frame, ngon, rect, window, window_outline, wall_box

# vlastní materiály skupiny (sRGB, lesk, popis); export čte kit.MATS
G1_MATS = {
    'g1_strecha_vit': ((84, 86, 88), 0.22, 'krytina katedrály: šedá s kosočtverečným vzorem (foto z Petřína)'),
    'g1_strecha_vit_vzor': ((60, 62, 66), 0.22, 'tmavší kosočtverce krytiny katedrály'),
    'g1_vit_kamen': ((82, 76, 68), 0.0, 'zčernalý pískovec katedrály (téměř černohnědý, celá výška)'),
    'g1_vit_spodek': ((110, 100, 87), 0.0, 'spodní partie katedrály (portály, kaple): očištěný, ale stále tmavý pískovec'),
    'g1_vit_novy': ((90, 84, 75), 0.0, 'novogotický pískovec katedrály, zčernalý (západní část)'),
    'g1_vit_relief': ((122, 112, 98), 0.0, 'kraby, fiály, římsy a kružby katedrály (o stupeň světlejší, aby reliéf četl)'),
    'g1_vit_renes': ((196, 176, 132), 0.0, 'renesanční patro Velké věže (světlý okrový kámen)'),
    'g1_piskovec_tmavy': ((100, 92, 82), 0.0, 'zčernalý gotický pískovec (horní partie katedrály, Velká věž)'),
    'g1_piskovec_svetly': ((182, 164, 128), 0.0, 'očištěný pískovec (spodní partie katedrály, okrový)'),
    'g1_piskovec_novy': ((112, 102, 90), 0.0, 'novogotický pískovec, ztmavlý (západní průčelí nad portály)'),
    'g1_mozaika': ((226, 180, 76), 0.7, 'mozaika Zlaté brány (zlato, barevné kostky)'),
    'g1_mozaika_modra': ((70, 92, 132), 0.4, 'mozaika – modré a červené plochy'),
    'g1_mozaika_cervena': ((150, 64, 52), 0.4, 'mozaika – červené plochy'),
    'g1_omitka_hrad': ((228, 214, 178), 0.0, 'omítka Pražského hradu (světle okrová / krémová, Pacassi; foto z nábřeží)'),
    'g1_cihla_probostvi': ((150, 112, 92), 0.0, 'režné cihly Nového proboštství (novogotika)'),
    'g1_hradba_cihla': ((140, 104, 84), 0.0, 'cihlové a kamenné zdivo hradeb (cimbuří)'),
    'g1_piskovec_brana': ((128, 112, 94), 0.0, 'tmavší pískovec pilířů Brány gigantů'),
    'g1_brana_pilir': ((112, 100, 86), 0.0, 'zvětralý šedohnědý pískovec pilířů Brány gigantů (foto 03_side)'),
    'g1_brana_socha': ((86, 78, 68), 0.0, 'tmavý zvětralý pískovec sousoší obrů'),
    'g1_budka_seda': ((120, 124, 130), 0.0, 'šedé šikmé pruhy strážních budek'),
    'g1_plech_hrad': ((96, 100, 104), 0.35, 'šedý plech střech Pacassiho křídel'),
    'g1_omitka_jiri': ((196, 76, 58), 0.0, 'cihlově červená omítka barokního průčelí sv. Jiří'),
    'g1_vez_bila': ((228, 222, 206), 0.0, 'bílé věže sv. Jiří (omítka, opuka)'),
    'g1_tasky_hrad': ((150, 76, 54), 0.05, 'pálené tašky (Zlatá ulička, Daliborka)'),
    'g1_most_piskovec': ((86, 80, 72), 0.0, 'pískovec Karlova mostu a mosteckých věží (zčernalý, téměř černošedý)'),
    'g1_bridlice_tmava': ((40, 42, 46), 0.3, 'velmi tmavá břidlice (mostecké věže, katedrála)'),
    'g1_most_kamen': ((106, 98, 88), 0.0, 'kamenné články mostu (římsy, kružby, parapety; o stupeň světlejší než zdivo)'),
    'g1_dlazba': ((118, 112, 104), 0.0, 'dlažba mostu'),
    'g1_ocel_rozhledna': ((170, 174, 176), 0.35, 'ocelová příhradová konstrukce rozhledny (stříbřitě šedý nátěr)'),
    'g1_omitka_mikulas': ((232, 214, 174), 0.0, 'sv. Mikuláš: světle okrová omítka věže a bubnu (foto 01_aerial)'),
    'g1_mikulas_pruceli': ((204, 184, 146), 0.0, 'sv. Mikuláš: teplý béžový pískovec průčelí (foto 00_front)'),
    'g1_med_kopule': ((96, 150, 128), 0.38, 'měděná kopule s patinou (sv. Mikuláš, Loreta)'),
    'g1_med_tmava': ((46, 66, 58), 0.3, 'tmavá ztmavlá měď s patinou (báně Strahova)'),
    'g1_omitka_loreta': ((238, 232, 214), 0.0, 'Loreta: bílá omítka průčelí'),
    'g1_loreta_zluta': ((222, 196, 128), 0.0, 'Loreta: okrově žluté články (pilastry, římsy, šambrány)'),
    'g1_omitka_strahov': ((236, 226, 200), 0.0, 'Strahov: krémově bílá omítka'),
    'g1_omitka_strahov_zluta': ((226, 196, 132), 0.0, 'Strahov: okrová omítka (Nanebevzetí P. Marie)'),
}
kit.MATS.update({k: v for k, v in G1_MATS.items() if k not in kit.MATS})


# ------------------------------------------------------------------------------------------------ souřadnice
class Axes:
    """Osy stavby: počátek o = (x, z) a natočení deg (jako Frame.axis). U(u, v) -> (x, z), UV(x, z) -> (u, v)."""

    def __init__(self, o, deg):
        self.o, self.deg = o, deg
        a = math.radians(deg)
        self.c, self.s = math.cos(a), math.sin(a)

    def U(self, u, v):
        return (self.o[0] + u * self.c - v * self.s, self.o[1] + u * self.s + v * self.c)

    def UV(self, x, z):
        dx, dz = x - self.o[0], z - self.o[1]
        return (dx * self.c + dz * self.s, -dx * self.s + dz * self.c)

    def frame(self):
        return Frame.axis(self.o, self.deg)


def osm_parts(ctx):
    return (ctx.get('data') or {}).get('osm_parts', [])


def osm_ring(ctx, oid):
    for p in osm_parts(ctx):
        if p['id'] == oid:
            return [tuple(q) for q in p['polys'][0][0]]
    raise KeyError(oid)


def pip(p, ring):
    """Bod v mnohoúhelníku (sudo-liché pravidlo)."""
    x, y = p
    ins = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xi > x:
                ins = not ins
    return ins


def dist(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


# ------------------------------------------------------------------------------------------------ gotika
def flyer(G, a, ya, b, yb, t=0.9, h=1.2, m='kamen', m_top='kamen_svetly', drop=3.2, n=6):
    """Opěrný oblouk ve svislé rovině z bodu a (u, v) ve výšce ya (líc pilíře) do bodu b (líc zdi) ve výšce yb.
    Horní hrana je přímá (h nad ya … yb), spodek je oblouk (u pilíře o drop níž, u zdi těsně pod yb). t = tloušťka."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    if L < 0.3:
        return
    d = (b - a) / L
    nn = 6 if G.lod == 0 else 2
    n = n if G.lod == 0 else 2
    top0, top1 = ya + h, yb + h
    lo0, lo1 = ya - drop, yb - 0.4
    pts_top = [(0.0, top0), (L, top1)]
    under = []
    for i in range(n + 1):
        f = i / n
        y = lo0 + (lo1 - lo0) * math.sin(f * math.pi / 2)
        y = min(y, top0 + (top1 - top0) * f - 0.7)
        under.append((L * f, y))
    prof = [pts_top[0]] + under + [pts_top[1]]
    # obrys CCW: zleva dole -> doprava dole (spodek) -> nahoru vpravo -> horní hrana zpět
    poly = under + [(L, top1), (0.0, top0)]
    with G.at(Frame.make((a[0], 0, a[1]), (d[0], 0, d[1]), (0, 1, 0), (-d[1], 0, d[0]))):
        G.extrude_profile(poly, -t / 2, t / 2, m, mside=m, back=True)
        if G.lod == 0:   # krycí deska nahoře (světlejší) s kraby
            G.poly([(0.0, top0 + 0.05, -t / 2 - 0.08), (L, top1 + 0.05, -t / 2 - 0.08), (L, top1 + 0.05, t / 2 + 0.08),
                    (0.0, top0 + 0.05, t / 2 + 0.08)][::-1], m_top)
            for i in range(1, nn):
                f = i / nn
                G.pyramid(ngon((L * f, 0.0), 0.16, 4, 45), top0 + (top1 - top0) * f, (L * f, top0 + (top1 - top0) * f + 0.55, 0.0),
                          m_top)
    _ = prof


def pier(G, c, w, d, y0, y1, pin_h=0.0, m='kamen', m_pin='kamen_svetly', rot=0.0, steps=1):
    """Samostatný pilíř (opěrák) obdélníkového průřezu w × d se středem c = (u, v), natočený o rot (°) kolem y,
    nahoře fiála výšky pin_h. steps > 1: odstupňovaný (každý stupeň užší) se šikmými odkapy."""
    cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))

    def R(p):
        return (c[0] + p[0] * cr - p[1] * sr, c[1] + p[0] * sr + p[1] * cr)
    h = (y1 - y0) / steps
    for i in range(steps):
        k = 1.0 - 0.18 * i
        ya, yb = y0 + h * i, y0 + h * (i + 1)
        ring = [R(p) for p in rect(-w / 2 * k, -d / 2 * k, w / 2 * k, d / 2 * k)]
        G.prism(ring, ya, yb, m, top=(i == steps - 1), bottom=False)
        if G.lod == 0 and i < steps - 1:
            k2 = 1.0 - 0.18 * (i + 1)
            ro = [R(p) for p in rect(-w / 2 * k - 0.08, -d / 2 * k - 0.08, w / 2 * k + 0.08, d / 2 * k + 0.08)]
            ri = [R(p) for p in rect(-w / 2 * k2, -d / 2 * k2, w / 2 * k2, d / 2 * k2)]
            G.frustum(ro, yb - 0.05, ri, yb + 0.45, m_pin, top=False)
    if pin_h > 0:
        k = 1.0 - 0.18 * (steps - 1)
        r = min(w, d) * k * 0.5
        if G.lod == 0:
            # fiála: hranolek se štítky + jehlan s kraby a kytkou
            G.prism([R(p) for p in rect(-w / 2 * k - 0.1, -d / 2 * k - 0.1, w / 2 * k + 0.1, d / 2 * k + 0.1)], y1, y1 + 0.3,
                    m_pin, top=True, bottom=True)
            ys = y1 + 0.3 + pin_h * 0.35
            G.prism(ngon(c, r * 1.0, 4, 45 + rot), y1 + 0.3, ys, m_pin, top=False)
            for j in range(4):   # štítky
                a = math.radians(rot + 90 * j)
                e = np.array([math.cos(a), math.sin(a)])
                t = np.array([-e[1], e[0]])
                p0 = np.asarray(c) + e * r * 0.72
                G.poly_away([(p0[0] - t[0] * r * 0.7, ys, p0[1] - t[1] * r * 0.7), (p0[0] + t[0] * r * 0.7, ys, p0[1] + t[1] * r * 0.7),
                             (p0[0], ys + r * 1.4, p0[1])], m_pin, (c[0], ys, c[1]))
            G.pyramid(ngon(c, r * 0.95, 4, 45 + rot), ys, (c[0], y1 + 0.3 + pin_h, c[1]), m_pin)
            for j in range(1, 4):   # kraby na hranách jehlanu
                f = j / 4
                yy = ys + (pin_h * 0.65) * f
                rr = r * 0.95 * (1 - f)
                for q in ngon(c, rr + 0.12, 4, 45 + rot):
                    G.box((q[0], yy - 0.1, q[1]), (0.18, 0.2, 0.18), m_pin)
            G.sphere((c[0], y1 + 0.3 + pin_h + 0.12, c[1]), 0.16, m_pin, seg=4, rings=2)
        else:
            G.pyramid(ngon(c, r, 4, 45 + rot), y1, (c[0], y1 + pin_h, c[1]), m_pin)


def wall_flipped(a, b, inside):
    """True, když Frame.wall(a, b, out=inside) otočí směr stěny (s pak běží od b k a)."""
    d = np.array([b[0] - a[0], b[1] - a[1]], float)
    n = np.array([-d[1], d[0]])
    mid = (np.asarray(a, float) + np.asarray(b, float)) / 2
    return float((mid - np.asarray(inside, float)) @ n) < 0


def wall_s(a, b, inside, s):
    """Poloha s měřená od bodu a -> s v rámci G.wall(a, b, inside=…)."""
    return dist(a, b) - s if wall_flipped(a, b, inside) else s


GWALL_TRIM = None     # volitelně: materiál rámů oken a říms pro všechny gwall (katedrála: tmavý reliéf)


def gwall(G, a, b, inside, y0, y1, wins, m='kamen', band=None, band_m='kamen_svetly', sub=4.0, real=True):
    """Stěna z a do b (rámec stěny) s gotickými okny. wins = [(s, y_parapet, šířka, výška, sloupky, příčle, druh)],
    s = poloha středu měřená od bodu a, nebo 'c' = uprostřed. Okna se nesmí v s překrývat.
    real=False: okna jen reliéfem (kit.blind_window), bez otvoru. band = [výšky kordonových říms]. Vrací délku."""
    L = dist(a, b)
    with G.wall(a, b, 0.0, inside=inside):
        W = []
        for wd in wins:
            s, ys, w, h, mull, tr, kind = tuple(wd) + (1, 0, 'pointed')[len(wd) - 4:]
            s = L / 2 if s == 'c' else wall_s(a, b, inside, s)
            if s - w / 2 < 0.15 or s + w / 2 > L - 0.15 or ys < y0 + 0.1 or ys + h > y1 - 0.1:
                continue
            W.append((s, ys, w, h, mull, tr, kind))
        if real and G.lod == 0:
            outs = [window_outline(s, ys, w, h, kind) for s, ys, w, h, mull, tr, kind in W]
            G.wall_with_openings(L, y0, y1, outs, m, sub=sub)
            for s, ys, w, h, mull, tr, kind in W:
                window(G, s, ys, w, h, kind=kind, mullions=mull, transoms=tr, depth=0.7, splay=0.28, hood=h > 5,
                       m_frame=GWALL_TRIM or 'kamen_svetly')
        else:
            G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), m, sub=sub)
            for s, ys, w, h, mull, tr, kind in W:
                kit.blind_window(G, s, ys, w, h, kind=kind, mullions=mull, m_frame=GWALL_TRIM or 'kamen_svetly')
        if band and G.lod == 0:
            for yb in band:
                kit.band_wall(G, L, yb, 0.45, 0.32, GWALL_TRIM or band_m)
    return L


def bay_windows(L, n, ys, w, h, mull=1, tr=0, kind='pointed', margin=None):
    """n oken rovnoměrně po stěně délky L."""
    if n <= 0:
        return []
    step = L / n
    return [(step * (i + 0.5), ys, w, h, mull, tr, kind) for i in range(n)]


def balustrade(G, L, y, h=1.1, m='kamen_svetly', post=0.55, n0=0.0, n1=0.35, s0=0.0):
    """Balustráda / kružbové zábradlí na stěně v rámci stěny (s0 … s0+L, nad y): madlo, sokl a sloupky."""
    if G.lod >= 1:
        wall_box(G, s0, s0 + L, y, y + h, n0, n1, m, bottom=False)
        return
    wall_box(G, s0, s0 + L, y, y + 0.18, n0 - 0.05, n1 + 0.05, m)
    wall_box(G, s0, s0 + L, y + h - 0.16, y + h, n0 - 0.05, n1 + 0.08, m)
    k = max(2, int(L / post))
    for i in range(k + 1):
        s = s0 + L * i / k
        wall_box(G, s - 0.07, s + 0.07, y + 0.18, y + h - 0.16, n0 + 0.08, n1 - 0.06, m, top=False, bottom=False)


def ring_balustrade(G, ring, y, h=1.1, m='kamen_svetly', post=0.55, out=0.0):
    """Balustráda po obvodu prstence (u, v) – na vnější hraně (out = přesah ven)."""
    rp = kit.ring_pos(ring)
    c = tuple(np.mean(np.asarray(rp), 0))
    for i in range(len(rp)):
        a, b = rp[i], rp[(i + 1) % len(rp)]
        with G.wall(a, b, 0.0, inside=c):
            balustrade(G, dist(a, b), y, h, m, post, n0=out - 0.3, n1=out)


def hip_poly(G, ring, y_eave, apex, m, overhang=0.4, courses=1, inside=None):
    """Jehlanová střecha nad libovolným prstencem (apsidy, polygonální stany): plochy od okapu k vrcholu apex (u, y, v)
    v courses řadách se střídáním odstínu (krytina)."""
    rp = kit.ring_pos(ring)
    c = np.mean(np.asarray(rp), 0)
    ro = [tuple(np.asarray(p) + (np.asarray(p) - c) / (np.linalg.norm(np.asarray(p) - c) or 1) * overhang) for p in rp]
    ins = inside or (c[0], y_eave - 2, c[1])
    nc = courses if G.lod == 0 else 1
    for i in range(len(ro)):
        a, b = ro[i], ro[(i + 1) % len(ro)]
        for k in range(nc):
            t0, t1 = k / nc, (k + 1) / nc
            q = [(pp[0] + (apex[0] - pp[0]) * tt, y_eave + (apex[1] - y_eave) * tt, pp[1] + (apex[2] - pp[1]) * tt)
                 for pp, tt in ((a, t0), (b, t0), (b, t1), (a, t1))]
            if t1 >= 1:
                q = q[:3]
            sh = (1.0 + 0.05 * math.sin(k * 2.4 + 0.7) - (0.035 if k % 2 else 0.0)) if nc > 1 else 1.0
            mk = m[0] if isinstance(m, tuple) else m
            base = m[1] if isinstance(m, tuple) else 1.0
            G.poly_away(q, (mk, base * sh), ins)


def diamond_slope(G, A, B, C, D, m_dark, m_light, cu=2.6, cv=3.0, inside=None):
    """Šikmá plocha střechy (čtyřúhelník A → B okap, D → C hřeben, 3D body v aktuálním rámci) s kosočtverečným vzorem
    krytiny: buňky cu × cv rozdělené úhlopříčkami na 4 trojúhelníky (horní a dolní světlé = kosočtverce na
    vodorovných hranách). LOD1: jedna plocha."""
    A, B, C, D = (np.asarray(p, float) for p in (A, B, C, D))
    ins = inside
    if G.lod >= 1:
        if np.linalg.norm(C - D) < 1e-6:
            G.poly_away([A, B, C], m_dark, ins) if ins is not None else G.poly([A, B, C], m_dark)
        else:
            G.poly_away([A, B, C, D], m_dark, ins) if ins is not None else G.poly([A, B, C, D], m_dark)
        return
    nu = max(1, int(round(max(np.linalg.norm(B - A), np.linalg.norm(C - D)) / cu)))
    nv = max(1, int(round(max(np.linalg.norm(D - A), np.linalg.norm(C - B)) / cv)))

    def P(i, j):
        s, t = i / nu, j / nv
        return (A * (1 - s) + B * s) * (1 - t) + (D * (1 - s) + C * s) * t
    put = (lambda pts, m: G.poly_away(pts, m, ins)) if ins is not None else (lambda pts, m: G.poly(pts, m))
    for i in range(nu):
        for j in range(nv):
            p00, p10, p11, p01 = P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)
            c = (p00 + p10 + p11 + p01) / 4
            for (a, b, m) in ((p00, p10, m_light), (p10, p11, m_dark), (p11, p01, m_light), (p01, p00, m_dark)):
                if np.linalg.norm(np.cross(b - a, c - a)) < 1e-6:
                    continue
                put([a, b, c], m)


# ------------------------------------------------------------------------------------------------ baroko
def bwindow(G, s, y0, w, h, kind='flat', m_frame='stuk', m_glass='sklo', pediment=None, frame=0.22, sill=True, ear=False):
    """Barokní/klasicistní okno jako reliéf (bez otvoru): sklo, šambrána, parapet, volitelně frontonek
    ('tri' trojúhelníkový, 'seg' segmentový, 'cornice' rovná římsa). kind: 'flat', 'round' (půlkruhový záklenek),
    'segment'."""
    rise = kit.arch_height(w, kind, 0.18) if kind != 'flat' else 0.0
    o = kit.arch_pts(w, y0 + h - rise, kind, 0.18, n=2 if G.lod else 4, y0=y0, s0=s)
    G.poly([(p[0], p[1], 0.05) for p in o], m_glass)
    if G.lod >= 1:
        return
    oo = kit.shrink_sy(o, -frame)
    kit._band(G, oo, o, 0.12, m_frame, side=True)
    if sill:
        wall_box(G, s - w / 2 - frame - 0.1, s + w / 2 + frame + 0.1, y0 - frame - 0.18, y0 - frame + 0.02, 0.0, 0.26, m_frame)
    yt = y0 + h + frame
    if pediment == 'cornice':
        wall_box(G, s - w / 2 - frame - 0.2, s + w / 2 + frame + 0.2, yt + 0.05, yt + 0.3, 0.0, 0.32, m_frame)
    elif pediment == 'tri':
        wall_box(G, s - w / 2 - frame - 0.2, s + w / 2 + frame + 0.2, yt + 0.05, yt + 0.22, 0.0, 0.3, m_frame)
        hw = w / 2 + frame + 0.2
        G.extrude_profile([(s - hw, yt + 0.22), (s + hw, yt + 0.22), (s, yt + 0.22 + hw * 0.42)], 0.0, 0.28, m_frame)
    elif pediment == 'seg':
        hw = w / 2 + frame + 0.2
        pts = [(s - hw, yt + 0.05)] + [(s + hw * math.cos(math.pi - math.pi * i / 6), yt + 0.05 + hw * 0.4 * math.sin(math.pi * i / 6))
                                        for i in range(1, 6)] + [(s + hw, yt + 0.05)]
        pts = [(s - hw, yt + 0.05), (s + hw, yt + 0.05)] + pts[::-1][1:-1]
        G.extrude_profile(pts + [], 0.0, 0.28, m_frame)


def window_row(G, L, y0, w, h, n, margin=1.0, **kw):
    """n barokních oken v řadě po stěně délky L (rovnoměrně mezi okraji margin)."""
    if n <= 0:
        return []
    if n == 1:
        ss = [L / 2]
    else:
        ss = [margin + w / 2 + (L - 2 * margin - w) * i / (n - 1) for i in range(n)]
    for s in ss:
        bwindow(G, s, y0, w, h, **kw)
    return ss


def lantern(G, c, r, y0, h, m='g1_med_kopule', m_body='g1_omitka_mikulas', seg=8, windows=True, cap='bell', ball=0.35,
            cross=1.2):
    """Lucerna nad kopulí: válcové tělo s okny a římsou, stříška (zvon/cibule), zlatá koule a kříž."""
    seg = seg if G.lod == 0 else 6
    yb = y0 + h * 0.55
    G.prism(ngon(c, r, seg, 180 / seg), y0, yb, m_body, top=False)
    if windows and G.lod == 0:
        ring = ngon(c, r + 0.03, seg, 180 / seg)
        for i in range(seg):
            p, q = np.asarray(ring[i]), np.asarray(ring[(i + 1) % seg])
            mid = (p + q) / 2
            dd = (q - p) / (np.linalg.norm(q - p) or 1)
            hw = np.linalg.norm(q - p) * 0.26
            A, B = mid - dd * hw, mid + dd * hw
            G.poly_away([(A[0], y0 + h * 0.12, A[1]), (B[0], y0 + h * 0.12, B[1]), (B[0], yb - h * 0.08, B[1]),
                         (A[0], yb - h * 0.08, A[1])], 'cerna', (c[0], y0 + h * 0.3, c[1]))
    G.prism(ngon(c, r * 1.15, seg, 180 / seg), yb, yb + h * 0.06, m_body, top=False, bottom=True)
    y = yb + h * 0.06
    if cap == 'bell':
        prof = [(r * 1.1, y), (r * 0.95, y + h * 0.12), (r * 0.55, y + h * 0.26), (r * 0.22, y + h * 0.36), (r * 0.12, y + h * 0.42)]
    else:   # cibule
        prof = [(r * 1.05, y), (r * 1.2, y + h * 0.12), (r * 0.9, y + h * 0.24), (r * 0.3, y + h * 0.34), (r * 0.12, y + h * 0.42)]
    G.lathe(c, prof, m, seg=seg, rot=180 / seg, cap=True)
    yt = y + h * 0.42
    if ball:
        G.sphere((c[0], yt + ball, c[1]), ball, 'zlato', seg=8 if G.lod == 0 else 5, rings=4 if G.lod == 0 else 3)
        yt += ball * 2
    if cross:
        if G.lod == 0:
            G.box((c[0], yt, c[1]), (0.14, cross, 0.14), 'zlato')
            G.box((c[0], yt + cross * 0.62, c[1]), (cross * 0.55, 0.13, 0.13), 'zlato')
        yt += cross
    return yt


def pilaster_row(G, ss, y0, y1, w=0.8, d=0.25, m='stuk', cap=True):
    """Pilastry (rámec stěny) v polohách ss se hlavicí a patkou (lod0)."""
    if G.lod >= 1:
        return
    for s in ss:
        wall_box(G, s - w / 2, s + w / 2, y0, y1, 0.0, d, m, bottom=False)
        if cap:
            wall_box(G, s - w / 2 - 0.12, s + w / 2 + 0.12, y1 - 0.45, y1, d, d + 0.14, m)
            wall_box(G, s - w / 2 - 0.1, s + w / 2 + 0.1, y0, y0 + 0.4, d, d + 0.1, m)


def entablature(G, L, y, h=1.2, d=0.55, m='stuk'):
    """Kladí (architráv, vlys, římsa) přes celou stěnu v rámci stěny, horní hrana y."""
    if G.lod >= 1:
        wall_box(G, 0, L, y - h * 0.4, y, 0.0, d * 0.6, m, ends=False)
        return
    wall_box(G, 0, L, y - h, y - h * 0.62, 0.0, d * 0.45, m, ends=False)
    wall_box(G, 0, L, y - h * 0.32, y - h * 0.12, 0.0, d * 0.75, m, ends=False)
    wall_box(G, 0, L, y - h * 0.12, y, 0.0, d, m, ends=False)


def mansard_ring(G, ring, y0, h, m='tasky', inset=2.0, m_top=None):
    """Lomená/valbová střecha nad prstencem s horní plochou (zjednodušená mansarda)."""
    kit.roof_ring(G, ring, y0, h, m, inset=inset, mtop=m_top)


# ------------------------------------------------------------------------------------------------ bloky s dvory (hrad)
def _tess(outer, holes):
    """Triangulace rovinného mnohoúhelníku s dírami (u, v) přes mathutils (scanfill). Vrací seznam trojic (u, v)."""
    from mathutils import Vector
    from mathutils.geometry import tessellate_polygon
    loops = [list(outer)] + [list(h) for h in holes]
    pts = [p for lp in loops for p in lp]
    tris = tessellate_polygon([[Vector((p[0], p[1], 0.0)) for p in lp] for lp in loops])
    return [(pts[a], pts[b], pts[c]) for a, b, c in tris]


def _offset_try(r, t):
    """offset_ring s postupným zmenšením; vrací (prstenec, t) nebo (None, 0)."""
    while abs(t) >= 0.6:
        q = kit.offset_ring(r, t)
        if q is not None:
            return q, t
        t *= 0.75
    return None, 0.0


def court_roof(G, rings, y_eave, rise, m, inset=5.0, overhang=0.35, m_top=None):
    """Valbová střecha nad křídly kolem dvorů: vnější pás šikmo dovnitř, pásy od dvorů šikmo ven, nahoře plocha
    s dírami (triangulace). rings[0] vnější obrys, další = dvory."""
    outer = kit.ring_pos(rings[0])
    holes = [kit.ring_pos(h) for h in rings[1:] if len(h) >= 3 and abs(kit.area2(kit.ring_pos(h))) > 20]
    o_out = kit.offset_ring(outer, -overhang) or outer
    o_in, t = _offset_try(outer, inset)
    if o_in is None:
        G.prism(o_out, y_eave - 0.3, y_eave + 0.4, m, top=True)
        return
    top_y = y_eave + rise * t / inset
    ye = y_eave - overhang * rise / inset
    G.frustum(o_out, ye, o_in, top_y, m, top=False)
    hin = []
    for h in holes:
        h_eave = kit.offset_ring(h, overhang) or h
        h_top, th = _offset_try(h, -t)
        if h_top is None or abs(th) < 0.7 * t:
            # obrys dvora se nedá posunout: svislá atika od okapu k ploché střeše
            G.frustum(h, y_eave, h, top_y, m, top=False)
            hin.append(h)
            continue
        # pás od dvora nahoru (normála ke dvoru = dovnitř díry)
        G.frustum(h_eave, ye, h_top, top_y, m, top=False)
        hin.append(h_top)
    for a, b, c in _tess(o_in, hin):
        G.poly_away([(a[0], top_y, a[1]), (b[0], top_y, b[1]), (c[0], top_y, c[1])], m_top or m,
                    ((a[0] + b[0] + c[0]) / 3, top_y - 5.0, (a[1] + b[1] + c[1]) / 3))


def _pip_many(P, ring):
    """Body P (N, 2) uvnitř prstence (ray casting, numpy)."""
    r = np.asarray(ring, float)
    x, y = P[:, 0][:, None], P[:, 1][:, None]
    x0, y0 = r[:, 0][None, :], r[:, 1][None, :]
    x1, y1 = np.roll(r[:, 0], -1)[None, :], np.roll(r[:, 1], -1)[None, :]
    cond = (y0 > y) != (y1 > y)
    xi = x0 + (y - y0) * (x1 - x0) / np.where(np.abs(y1 - y0) < 1e-12, 1e-12, y1 - y0)
    return (np.sum(cond & (x < xi), axis=1) % 2) == 1


def _seg_dist(P, ring):
    r = np.asarray(ring, float)
    A, B = r, np.roll(r, -1, axis=0)
    AB = B - A
    L2 = np.maximum(np.sum(AB * AB, 1), 1e-12)
    AP = P[:, None, :] - A[None, :, :]
    t = np.clip(np.sum(AP * AB[None], 2) / L2[None], 0, 1)
    Q = A[None] + t[..., None] * AB[None]
    return np.min(np.linalg.norm(P[:, None, :] - Q, axis=2), axis=1)


def field_roof(G, rings, y_eave, rise, m, inset=5.0, step=None, m_top=None, overhang=0.3, bands=0):
    """Robustní valbová střecha s plochým hřbetem nad libovolným půdorysem s dvory: výška každého bodu =
    okap + rise * min(vzdálenost k obrysu, inset) / inset (vzdálenostní pole). Body: zahuštěný obrys + mřížka uvnitř,
    triangulace constrained Delaunay (mathutils). rings[0] vnější, další dvory."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    lod0 = G.lod == 0
    step = step or (2.6 if lod0 else 7.0)
    outer = kit.ring_pos(rings[0])
    holes = [kit.ring_pos(h) for h in rings[1:] if len(h) >= 3 and kit.area2(kit.ring_pos(h)) > 15]
    loops = [kit.densify(outer, step)] + [kit.densify(h, step) for h in holes]
    verts, edges = [], []
    for lp in loops:
        n0 = len(verts)
        verts += [tuple(p) for p in lp]
        edges += [(n0 + i, n0 + (i + 1) % len(lp)) for i in range(len(lp))]
    b = np.array(outer)
    lo, hi = b.min(0), b.max(0)
    allr = [outer] + holes

    def inside(P):
        ok = _pip_many(P, outer)
        for h in holes:
            ok &= ~_pip_many(P, h)
        return ok

    def near(P):
        """Vzdálenost a nejbližší bod obrysu."""
        best_d = np.full(len(P), 1e9)
        best_q = np.zeros_like(P)
        for lp in allr:
            r = np.asarray(lp, float)
            A, B = r, np.roll(r, -1, axis=0)
            AB = B - A
            L2 = np.maximum(np.sum(AB * AB, 1), 1e-12)
            AP = P[:, None, :] - A[None, :, :]
            t = np.clip(np.sum(AP * AB[None], 2) / L2[None], 0, 1)
            Q = A[None] + t[..., None] * AB[None]
            D = np.linalg.norm(P[:, None, :] - Q, axis=2)
            j = np.argmin(D, 1)
            dj = D[np.arange(len(P)), j]
            upd = dj < best_d
            best_d[upd] = dj[upd]
            best_q[upd] = Q[np.arange(len(P)), j][upd]
        return best_d, best_q

    fine = 0.8 if lod0 else 2.2
    thin = 1.7 if lod0 else 5.0
    gx, gz = np.meshgrid(np.arange(lo[0], hi[0], fine), np.arange(lo[1], hi[1], fine))
    Pc = np.stack([gx.ravel(), gz.ravel()], 1)
    Pc = Pc[inside(Pc)] if len(Pc) else Pc
    pts = []
    if len(Pc):
        dc, qc = near(Pc)
        nb = bands if (bands and lod0) else 0
        levels = tuple(inset * k / nb for k in range(nb, 0, -1)) if nb else ((inset, inset * 0.5) if lod0 else (inset,))
        for lv in levels:
            sel = np.abs(dc - lv) < fine * 0.75
            if not np.any(sel):
                continue
            u = (Pc[sel] - qc[sel]) / np.maximum(dc[sel], 1e-6)[:, None]
            Pp = qc[sel] + u * lv
            # zředit
            key = np.round(Pp / thin).astype(np.int64)
            _, iu = np.unique(key[:, 0] * 1000003 + key[:, 1], return_index=True)
            Pp = Pp[iu]
            Pp = Pp[inside(Pp)]
            if len(Pp):
                d2, _ = near(Pp)
                Pp = Pp[np.abs(d2 - lv) < 0.25]
            pts.append(Pp)
        # plošina: řídká mřížka
        gs = max(step * 3.0, 8.0)
        gx, gz = np.meshgrid(np.arange(lo[0] + gs / 2, hi[0], gs), np.arange(lo[1] + gs / 2, hi[1], gs))
        Pg = np.stack([gx.ravel(), gz.ravel()], 1)
        if len(Pg):
            Pg = Pg[inside(Pg)]
            if len(Pg):
                dg, _ = near(Pg)
                pts.append(Pg[dg > inset + thin])
    Pg = np.concatenate(pts) if pts else np.zeros((0, 2))
    verts += [tuple(p) for p in Pg]
    res = delaunay_2d_cdt([Vector(p) for p in verts], edges, [], 0, 1e-5)
    V = np.array([(v[0], v[1]) for v in res[0]])
    F = [f for f in res[2] if len(f) == 3]
    if not F:
        return
    F = np.array(F)
    C = V[F].mean(1)
    ok = _pip_many(C, outer)
    for h in holes:
        ok &= ~_pip_many(C, h)
    F = F[ok]
    d = np.min(np.stack([_seg_dist(V, lp) for lp in [outer] + holes]), 0)
    Y = y_eave + rise * np.minimum(d, inset) / inset
    m_fn = m if callable(m) else None      # m(x, z) -> materiál (části jedné budovy s jinou krytinou)
    nb = bands if (bands and lod0) else 0
    for f in F:
        if m_fn:
            cx, cz = float(np.mean(V[f, 0])), float(np.mean(V[f, 1]))
            m = m_fn(cx, cz)
        mn, mf = (m if isinstance(m, tuple) else (m, 1.0))
        if nb:     # pásy krytiny rovnoběžně s okapem (střídavě o odstín tmavší)
            dm = float(np.mean(d[f]))
            band_m = (mn, mf * (0.88 if int(min(dm, inset - 1e-3) / (inset / nb)) % 2 else 1.0))
        else:
            band_m = m
        p = [(V[i, 0], Y[i], V[i, 1]) for i in f]
        e1 = np.subtract(p[1], p[0])
        e2 = np.subtract(p[2], p[0])
        if np.cross(e1, e2)[1] < 0:
            p = p[::-1]
        flat = min(Y[i] for i in f) > y_eave + rise - 1e-3
        G.poly(p, (m_top or m) if flat else band_m)


def dormers(G, a, b, y_eave, inset, rise, spacing=6.5, w=1.3, h=1.5, m='omitka', m_roof='tasky', margin=3.0, dd=1.2):
    """Vikýře na střeše podél hrany a → b (vnitřek vlevo = ring_pos): krabice s okénkem a sedlovou stříškou."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    n = int((L - 2 * margin) / spacing) + 1
    if n < 1 or G.lod >= 1:
        return
    s0 = (L - (n - 1) * spacing) / 2
    du, dv = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    nu, nv = -dv, du                       # dovnitř
    k = rise / inset
    off = 1.0 + dd                         # zadní hrana vikýře od okapu
    y_back = y_eave + k * off
    for i in range(n):
        s = s0 + i * spacing
        cu, cv = a[0] + du * s + nu * 1.0, a[1] + dv * s + nv * 1.0
        fr = Frame.make((cu, 0, cv), (du, 0, dv), (0, 1, 0), (-nu, 0, -nv))
        with G.at(fr):
            y0 = y_eave + k * 0.9
            G.quad((-w / 2, y0, 0), (w / 2, y0, 0), (w / 2, y0 + h, 0), (-w / 2, y0 + h, 0), m)
            G.poly([(-w / 2 + 0.2, y0 + 0.2, 0.02), (w / 2 - 0.2, y0 + 0.2, 0.02), (w / 2 - 0.2, y0 + h - 0.25, 0.02),
                    (-w / 2 + 0.2, y0 + h - 0.25, 0.02)], 'cerna')
            G.quad((-w / 2, y0, -dd), (-w / 2, y0, 0), (-w / 2, y0 + h, 0), (-w / 2, y0 + h, -dd), m)
            G.quad((w / 2, y0, 0), (w / 2, y0, -dd), (w / 2, y0 + h, -dd), (w / 2, y0 + h, 0), m)
            yr = y0 + h + w * 0.45
            G.quad((-w / 2 - 0.15, y0 + h - 0.05, 0.15), (0, yr, 0.15), (0, max(yr, y_back + 0.3), -dd - 0.3),
                   (-w / 2 - 0.15, max(y0 + h - 0.05, y_back), -dd - 0.3), m_roof)
            G.quad((0, yr, 0.15), (w / 2 + 0.15, y0 + h - 0.05, 0.15), (w / 2 + 0.15, max(y0 + h - 0.05, y_back), -dd - 0.3),
                   (0, max(yr, y_back + 0.3), -dd - 0.3), m_roof)
            G.tri((-w / 2, y0 + h, 0.0), (w / 2, y0 + h, 0.0), (0, yr - 0.1, 0.0), m)


def court_building(G, rings, y0, eave, ridge, m_wall='omitka', m_roof='tasky', floors=None, win=True, m_trim='stuk',
                   spacing=3.4, win_w=1.2, win_h=None, plinth=None, m_plinth=None, inset=None, dormer=0.0,
                   m_dormer=None, simplify=0.4, min_edge=4.0, cornice=True, ground_h=None, pil=0.0, sub=6.0,
                   y0_fn=None, bands=5):
    """Budova s dvory (prstence RÚIAN: první vnější, další dvory): stěny vně i do dvorů, okna po patrech, římsa,
    sokl, střecha court_roof, vikýře každých `dormer` m (0 = žádné), lizény po `pil` m (0 = žádné).
    y0_fn(u, v) -> pata stěny (svah), výchozí y0."""
    rs = [kit.simplify_ring(r, simplify) if simplify else kit.ring_pos(r) for r in rings]
    rs = [kit.ring_pos(r) for r in rs if len(r) >= 3]
    lod0 = G.lod == 0
    rise = max(0.6, ridge - eave)
    ins = inset or min(6.0, rise * 1.15)
    nf = floors or max(1, int((eave - y0 - 1.0) / 3.6))
    edges = []
    for k, r in enumerate(rs):
        for i in range(len(r)):
            a, b = r[i], r[(i + 1) % len(r)]
            if k > 0:                      # dvůr: líc stěny do dvora, vnitřek budovy vpravo
                a, b = b, a
            edges.append((a, b, k))
    for a, b, k in edges:
        ya = y0_fn(*a) if y0_fn else y0
        yb = y0_fn(*b) if y0_fn else y0
        G.quad((b[0], yb, b[1]), (a[0], ya, a[1]), (a[0], eave, a[1]), (b[0], eave, b[1]), m_wall, sub)
    if lod0 and cornice:
        for k, r in enumerate(rs):
            cornice_band(G, r, eave + 0.05, 0.55, 0.4, m_trim, hole=k > 0)
    field_roof(G, rs, eave, rise, m_roof, inset=ins, bands=bands)
    if not lod0:
        return
    fh = (eave - y0 - 0.8) / nf
    wh = win_h or min(2.0, fh * 0.52)
    for a, b, k in edges:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < min_edge:
            continue
        ins_pt = kit.inside_pt(a, b)
        yl = max(y0_fn(*a), y0_fn(*b)) if y0_fn else y0
        with G.wall(a, b, 0.0, inside=ins_pt):
            if plinth:
                wall_box(G, 0, L, yl - 0.5, y0 + plinth, 0.0, 0.18, m_plinth or m_trim, ends=False, bottom=False)
            if win:
                kit.facade_grid(G, L, y0 + 0.4, nf, fh, win_w=win_w, win_h=wh, spacing=spacing, m_trim=m_trim,
                                ground=ground_h)
            if pil > 0 and L > pil * 1.5:
                npl = int(L / pil)
                ss = [L * (j + 0.5) / npl for j in range(npl)] if False else [L * j / npl for j in range(1, npl)]
                for s in ss:
                    wall_box(G, s - 0.4, s + 0.4, y0 + (plinth or 0), eave - 0.3, 0.0, 0.16, m_trim, bottom=False)
        if dormer > 0 and k == 0 and L > 12:
            dormers(G, a, b, eave, ins, rise, spacing=dormer, m=m_dormer or m_wall,
                    m_roof=m_roof((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) if callable(m_roof) else m_roof)


def cornice_band(G, ring, y, h=0.55, d=0.4, m='stuk', hole=False):
    """Římsa jako pás kolem obrysu bez víka (na rozdíl od kit.cornice nepřekryje dvory ani konkávní půdorysy):
    svislé čelo v odsazení d ven (u dvora dovnitř dvora), horní a spodní pás mezi obrysem a čelem."""
    r = kit.ring_pos(ring)
    o = kit.offset_ring(r, d if hole else -d) or (kit._grow(r, -d) if hole else kit._grow(r, d))
    if o is None or len(o) != len(r):
        return
    n = len(r)
    for i in range(n):
        p, q = r[i], r[(i + 1) % n]
        P, Q = o[i], o[(i + 1) % n]
        G.quad((Q[0], y - h, Q[1]), (P[0], y - h, P[1]), (P[0], y, P[1]), (Q[0], y, Q[1]), m)
        G.quad((P[0], y, P[1]), (p[0], y, p[1]), (q[0], y, q[1]), (Q[0], y, Q[1]), m)
        if G.lod == 0:
            G.quad((p[0], y - h, p[1]), (P[0], y - h, P[1]), (Q[0], y - h, Q[1]), (q[0], y - h, q[1]), m)
