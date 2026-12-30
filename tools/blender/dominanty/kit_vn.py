"""Doplňky stavebnice pro Václavské náměstí (vaclavske_namesti.py): osy náměstí a terén DMR, řady domů s průčelím do
náměstí (patra, okenní osy, římsy, výlohy, mansardy s vikýři), střechy s dvory, dlažba po terénu, stromy.
kit.py jen čte. Konvence jako kit.py: lokální x východ, y nahoru, z jih; rámec stěny (s podél, y nahoru, n ven).
"""
import math

import numpy as np

import kit
from kit import wall_box

# ------------------------------------------------------------------------------------------------ materiály
# Doplní kit.MATS jen v běžícím procesu (kit.py se nemění), předpona vn_. Odstíny podle fotek .cache/ref/dominanty/
# vaclavske_namesti/ (Wikimedia Commons, jen lokálně).
VN_MATS = {
    'vn_dlazba': ((176, 170, 160), 0.05, 'mozaiková dlažba chodníků (světlá žula a vápenec)'),
    'vn_dlazba_tmava': ((132, 128, 122), 0.05, 'tmavší vzor dlažby, obrubníky'),
    'vn_kostky': ((112, 110, 108), 0.08, 'žulové kostky vozovek'),
    'vn_trava': ((92, 118, 66), 0.0, 'trávník a záhony středního pásu'),
    'vn_koruna_strom': ((84, 110, 62), 0.0, 'koruny lip'),
    'vn_kmen': ((78, 66, 54), 0.0, 'kmeny stromů'),
    'vn_kolej': ((70, 68, 66), 0.4, 'tramvajové koleje'),
    'vn_koruna': ((136, 130, 120), 0.0, 'Palác Koruna: šedý umělý kámen (fotka 03_koruna)'),
    'vn_evropa': ((232, 216, 150), 0.0, 'Grand Hotel Evropa: žlutá secesní omítka (fotka 02_evropa)'),
    'vn_evropa_cervena': ((168, 52, 44), 0.1, 'Evropa: červené arkýře a stříšky vikýřů'),
    'vn_zelena_secese': ((112, 168, 150), 0.3, 'secesní tyrkysová (zábradlí, rámy, Peterkův dům)'),
    'vn_wiehl': ((178, 132, 92), 0.0, 'Wiehlův dům: okrová malovaná fasáda (fotka 04_wiehl)'),
    'vn_wiehl_bosaz': ((214, 196, 166), 0.0, 'Wiehlův dům: světlá bosáž a pilastry'),
    'vn_melantrich': ((226, 214, 190), 0.0, 'Melantrich: krémový kámen (fotka 05_melantrich)'),
    'vn_generali': ((218, 162, 124), 0.0, 'Palác Generali: lososová omítka (fotka 13_generali)'),
    'vn_fenix': ((188, 170, 152), 0.0, 'Palác Fénix: světlý kámen (fotka 08_fenix)'),
    'vn_fenix_tmavy': ((96, 70, 62), 0.05, 'Palác Fénix: tmavé pilíře a červenohnědý parter'),
    'vn_travertin': ((206, 190, 168), 0.0, 'travertin (Hotel Jalta, fotka 09_jalta)'),
    'vn_kamen_sedy': ((150, 146, 138), 0.0, 'šedý kámen obkladu (ČKD, Dům módy)'),
    'vn_ruzova': ((226, 196, 186), 0.0, 'barokní růžová omítka (hotel na Můstku, Adria)'),
    'vn_sklo_tmave': ((52, 62, 72), 0.6, 'tmavé sklo moderních fasád (Euro, Lindt, Luxor)'),
    'vn_sklo_svetle': ((120, 146, 160), 0.65, 'světlejší zrcadlové sklo (Juliš, ČKD)'),
    'vn_bila': ((236, 236, 230), 0.05, 'bílé pásy a lamely (Baťa, The Flow)'),
    'vn_vyloha': ((44, 50, 56), 0.5, 'výlohy přízemí'),
    'vn_fasie': ((70, 66, 62), 0.2, 'pás nad výlohami (reklamy, markýzy)'),
    'vn_mansarda': ((70, 74, 80), 0.25, 'plechová / břidlicová mansarda'),
    'vn_med_patina': ((104, 150, 128), 0.35, 'měděná střecha s patinou'),
}
VN_MATS.update({
    'vn_okno': ((104, 122, 140), 0.65, 'okna: sklo s odleskem oblohy (světlejší než sklo kit)'),
    'vn_ram_bily': ((228, 226, 218), 0.1, 'bílé rámy a příčle oken'),
    'vn_malba_hneda': ((150, 98, 66), 0.0, 'Wiehlův dům: hnědočervená pole malby'),
    'vn_malba_zelena': ((118, 132, 92), 0.0, 'Wiehlův dům: zelená pole malby'),
    'vn_malba_zluta': ((206, 170, 104), 0.0, 'Wiehlův dům: světle okrová pole malby'),
    'vn_mozaika': ((150, 178, 140), 0.4, 'Evropa: zelenozlatá mozaika ve štítu'),
    'vn_kovani': ((58, 92, 84), 0.3, 'tepané zábradlí balkonů (tmavě zelené)'),
})
for _k, _v in VN_MATS.items():
    kit.MATS.setdefault(_k, _v)
kit.NO_AO.add('vn_okno')     # jako sklo: okno se nezastiňuje (jen v tomto procesu, kit.py se nemění)


# ------------------------------------------------------------------------------------------------ osy a terén
class Square:
    """Osy náměstí (s podél od Můstku k muzeu, t napříč, +t = západ) a terén DMR z data/vaclavske_namesti.json."""

    def __init__(self, D):
        self.o = np.array(D['axis']['o'], float)
        a = math.radians(D['axis']['deg'])
        self.d = np.array([math.cos(a), math.sin(a)])
        self.n = np.array([-self.d[1], self.d[0]])
        T = D['terrain']
        self.gs = np.array(T['s'], float)
        self.gt = np.array(T['t'], float)
        self.gh = np.array(T['h'], float)
        self.lines = D['lines']

    def st(self, p):
        q = np.asarray(p, float) - self.o
        return float(q @ self.d), float(q @ self.n)

    def xz(self, s, t):
        p = self.o + self.d * s + self.n * t
        return (float(p[0]), float(p[1]))

    def hst(self, s, t):
        """Výška DMR (m nad origin) v osách s, t (bilineárně z mřížky 5 × 4 m)."""
        i = float(np.clip((s - self.gs[0]) / (self.gs[1] - self.gs[0]), 0, len(self.gs) - 1.001))
        j = float(np.clip((t - self.gt[0]) / (self.gt[1] - self.gt[0]), 0, len(self.gt) - 1.001))
        i0, j0 = int(i), int(j)
        fi, fj = i - i0, j - j0
        g = self.gh
        return float(g[i0, j0] * (1 - fi) * (1 - fj) + g[i0 + 1, j0] * fi * (1 - fj) + g[i0, j0 + 1] * (1 - fi) * fj +
                     g[i0 + 1, j0 + 1] * fi * fj)

    def hxz(self, x, z):
        return self.hst(*self.st((x, z)))

    def line_t(self, side, s):
        k = self.lines['s_kink']
        if side > 0:
            a, b = self.lines['west'] if s < k else self.lines['west_up']
        else:
            a, b = self.lines['east'] if s < k else self.lines['east_up']
        return a + b * s


# ------------------------------------------------------------------------------------------------ geometrie půdorysů
def pip(pt, ring):
    x, z = pt
    ins = False
    n = len(ring)
    for i in range(n):
        x1, z1 = ring[i]
        x2, z2 = ring[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / ((z2 - z1) or 1e-12) + x1:
            ins = not ins
    return ins


def clean_ring(r, tol=0.05):
    """Bez zdvojených bodů a uzavírajícího bodu."""
    out = []
    for p in r:
        p = (float(p[0]), float(p[1]))
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > tol:
            out.append(p)
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= tol:
        out.pop()
    return out


def roof_cap(G, outer, holes, y, m):
    """Plochá střecha nad půdorysem s dvory (holes) ve výšce y: triangulace mathutils.tessellate_polygon (Blender),
    bez Blenderu (testy) jen vnější obrys."""
    outer = kit.ring_pos(outer)
    try:
        from mathutils import Vector
        from mathutils.geometry import tessellate_polygon
    except ImportError:
        G.poly([(p[0], y, p[1]) for p in outer[::-1]], m)
        return
    rings = [outer] + [kit.ring_pos(h)[::-1] for h in holes]
    flat = [p for r in rings for p in r]
    tris = tessellate_polygon([[Vector((p[0], p[1], 0.0)) for p in r] for r in rings])
    for t in tris:
        P = [flat[i] for i in t]
        a = kit.area2(P)
        if abs(a) < 1e-4:
            continue
        if a > 0:      # normála nahoru: v (x, z) po směru hodinových ručiček při pohledu shora (CCW v u, v je dolů)
            P = P[::-1]
        G.poly([(p[0], y, p[1]) for p in P], m)


# ------------------------------------------------------------------------------------------------ prvky fasád
def win(G, s, y, w, h, m_glass='vn_okno', m_trim=None, sill=True, head=False, frame=0.0, d=0.15):
    """Okno bez otvoru (sklo před lícem) se šambránou, parapetem a nadokenní římsou. lod1: jen sklo."""
    if G.lod >= 1:
        G.poly([(s - w / 2, y, 0.07), (s + w / 2, y, 0.07), (s + w / 2, y + h, 0.07), (s - w / 2, y + h, 0.07)], m_glass)
        return
    G.poly([(s - w / 2, y, 0.05), (s + w / 2, y, 0.05), (s + w / 2, y + h, 0.05), (s - w / 2, y + h, 0.05)], m_glass)
    if frame > 0 and m_trim:
        f = frame
        kit._band(G, kit.rect(s - w / 2 - f, y - f * 0.3, s + w / 2 + f, y + h + f), kit.rect(s - w / 2, y, s + w / 2, y + h),
                  0.08, m_trim)
    if sill and m_trim:
        G.poly([(s - w / 2 - 0.15, y - 0.16, d + 0.08), (s + w / 2 + 0.15, y - 0.16, d + 0.08), (s + w / 2 + 0.15, y, 0.0),
                (s - w / 2 - 0.15, y, 0.0)], m_trim)
    if head and m_trim:
        wall_box(G, s - w / 2 - 0.25, s + w / 2 + 0.25, y + h + 0.12, y + h + 0.38, 0.0, d + 0.1, m_trim, bottom=False)


def band(G, L, y, h, d, m, s0=0.0, s1=None):
    """Kordonová římsa (bez spodku a čel, levné). Jen lod0."""
    if G.lod >= 1:
        return
    s1 = L if s1 is None else s1
    G.poly([(s0, y - h, d), (s1, y - h, d), (s1, y, d), (s0, y, d)], m)
    G.poly([(s0, y, d), (s1, y, d), (s1, y, 0.0), (s0, y, 0.0)], m)
    if G.lod == 0:
        G.poly([(s0, y - h, 0.0), (s1, y - h, 0.0), (s1, y - h, d), (s0, y - h, d)], m)


def cornice(G, L, y, h=0.9, d=0.8, m='stuk', steps=2):
    """Korunní římsa (odstupňovaná), horní hrana y, vyložení d. lod1: jen líc a horní plocha."""
    if G.lod >= 1:
        wall_box(G, -0.05, L + 0.05, y - h, y, 0.0, d, m, bottom=False, ends=False)
        return
    st = steps if G.lod == 0 else 1
    for i in range(st):
        t = d * (i + 1) / st
        ya = y - h + h * i / st
        yb = y - h + h * (i + 1) / st
        wall_box(G, -0.05, L + 0.05, ya, yb, 0.0, t, m, ends=G.lod == 0)


def shopfront(G, L, y0, gh, m_wall, axes, m_glass='vn_vyloha', fascia='vn_fasie', arch=False, pier=None):
    """Přízemí s výlohami: tmavé výlohy mezi pilíři po okenních osách, nad nimi pás (reklamy, markýzy)."""
    if axes < 1:
        return
    if G.lod >= 1:     # lod1: jeden tmavý pás výloh
        G.poly([(0.3, y0 + 0.2, 0.06), (L - 0.3, y0 + 0.2, 0.06), (L - 0.3, y0 + gh * 0.75, 0.06), (0.3, y0 + gh * 0.75, 0.06)],
               m_glass)
        return
    sp = L / axes
    pw = pier if pier is not None else min(1.0, sp * 0.22)
    gtop = y0 + gh * (0.78 if fascia else 0.9)
    for i in range(axes):
        a, b = i * sp + pw / 2, (i + 1) * sp - pw / 2
        if b - a < 0.6:
            continue
        if arch and G.lod == 0:
            o = kit.arch_pts(b - a, gtop - (b - a) * 0.5, 'round', 1.0, n=4, y0=y0 + 0.2, s0=(a + b) / 2)
            G.poly([(p[0], p[1], 0.06) for p in o], m_glass)
        else:
            G.poly([(a, y0 + 0.2, 0.06), (b, y0 + 0.2, 0.06), (b, gtop, 0.06), (a, gtop, 0.06)], m_glass)
    if fascia and G.lod == 0:
        G.poly([(0.0, gtop + 0.15, 0.12), (L, gtop + 0.15, 0.12), (L, gtop + gh * 0.13, 0.12), (0.0, gtop + gh * 0.13, 0.12)],
               fascia)


def mansard(G, L, ye, rise, depth, m, k=0.45, dormers=0, m_dormer=None, y_top=None, ends=(True, True), lod_ok=True):
    """Mansarda podél líce v rámci stěny: strmý plášť od okapu (n = +0,3) do výšky ye + rise a hloubky k·rise, plochá
    horní část do hloubky depth, zadní stěna, boční štíty (ends). dormers = počet vikýřů v plášti (jen lod0)."""
    run = k * rise
    yt = ye + rise
    G.poly([(0.0, ye, 0.3), (L, ye, 0.3), (L, yt, -run), (0.0, yt, -run)], m)
    G.poly([(0.0, yt, -run), (L, yt, -run), (L, yt, -depth), (0.0, yt, -depth)], m)
    G.poly([(L, ye, -depth), (0.0, ye, -depth), (0.0, yt, -depth), (L, yt, -depth)], m)
    if ends[0]:
        G.poly([(0.0, ye, 0.3), (0.0, yt, -run), (0.0, yt, -depth), (0.0, ye, -depth)], m)
    if ends[1]:
        G.poly([(L, ye, -depth), (L, yt, -depth), (L, yt, -run), (L, ye, 0.3)], m)
    if dormers and G.lod == 0 and rise > 2.0:
        sp = L / dormers
        y0 = ye + 0.4
        h = min(1.9, rise * 0.55)
        for i in range(dormers):
            s = (i + 0.5) * sp
            n0 = 0.3 - k * (y0 - ye) + 0.05
            with G.at(kit.Frame.make((0, 0, n0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                kit.lucarne(G, s, y0, min(1.5, sp * 0.55), h, 0.6, 1.2, m_roof=m, m_front=m_dormer or m, m_win='vn_okno')


def attic(G, L, ye, h, m, d=0.35):
    """Atika ploché střechy (zábradlí nad korunní římsou)."""
    if G.lod >= 1:
        G.poly([(0.0, ye, 0.0), (L, ye, 0.0), (L, ye + h, 0.0), (0.0, ye + h, 0.0)], m)
        return
    wall_box(G, 0.0, L, ye, ye + h, -d, 0.0, m, bottom=False, ends=G.lod == 0)


def pilasters(G, ss, y0, y1, w, d, m):
    if G.lod >= 1:
        return
    for s in ss:
        G.poly([(s - w / 2, y0, d), (s + w / 2, y0, d), (s + w / 2, y1, d), (s - w / 2, y1, d)], m)
        G.poly([(s - w / 2, y0, 0.0), (s - w / 2, y0, d), (s - w / 2, y1, d), (s - w / 2, y1, 0.0)], m)
        G.poly([(s + w / 2, y0, d), (s + w / 2, y0, 0.0), (s + w / 2, y1, 0.0), (s + w / 2, y1, d)], m)


def oriel(G, s, w, y0, y1, d, m, m_glass='vn_okno', m_roof=None, floors=1, round_=False):
    """Arkýř (kvádr nebo polokruh) předsazený o d s okny v každém patře, stříška nahoře. Jen lod0."""
    if G.lod >= 1:
        return
    if round_:
        c = (s, 0.0)
        pts = [(s + w / 2 * math.cos(math.pi * i / 6), d * math.sin(math.pi * i / 6)) for i in range(7)]
    else:
        pts = [(s + w / 2, 0.0), (s + w / 2, d), (s - w / 2, d), (s - w / 2, 0.0)]
    for i in range(len(pts) - 1):
        p, q = pts[i], pts[i + 1]
        G.poly([(q[0], y0, q[1]), (p[0], y0, p[1]), (p[0], y1, p[1]), (q[0], y1, q[1])], m)
        if G.lod == 0 and floors:
            fh = (y1 - y0) / floors
            for f in range(floors):
                ya, yb = y0 + f * fh + fh * 0.22, y0 + f * fh + fh * 0.85
                L = math.hypot(q[0] - p[0], q[1] - p[1])
                if L < 0.6:
                    continue
                e = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
                nn = (e[1], -e[0])
                a = (p[0] + e[0] * 0.15 + nn[0] * 0.03, p[1] + e[1] * 0.15 + nn[1] * 0.03)
                b = (q[0] - e[0] * 0.15 + nn[0] * 0.03, q[1] - e[1] * 0.15 + nn[1] * 0.03)
                G.poly([(b[0], ya, b[1]), (a[0], ya, a[1]), (a[0], yb, a[1]), (b[0], yb, b[1])], m_glass)
    bot = [(p[0], y0, p[1]) for p in pts]
    G.poly(bot, m)
    G.poly([(p[0], y1, p[1]) for p in pts[::-1]], m_roof or m)


# ------------------------------------------------------------------------------------------------ stromy
def tree(G, x, y, z, h=9.0, r=3.2, seed=0.0):
    """Lípa: kmen (3 boky) a koruna (6boký dvojkužel s pásem), 24 trojúhelníků; díl 'stromy' má hladké normály
    (SMOOTH), takže vrcholy koruny se sdílí. Odstín koruny podle seed."""
    G.lathe((x, z), [(0.22, y - 0.2), (0.18, y + h * 0.4)], 'vn_kmen', seg=3, cap=False)
    f = 0.88 + 0.24 * (math.sin(seed * 12.9898) * 0.5 + 0.5)
    G.lathe((x, z), [(0.0001, y + h * 0.3), (r, y + h * 0.58), (r * 0.8, y + h * 0.8), (0.0, y + h)],
            ('vn_koruna_strom', f), seg=6, rot=seed * 37 % 60, cap=False)


# ------------------------------------------------------------------------------------------------ levná okna a sochy
def axes_ss(L, axes, margin=0.0, skip=()):
    sp = (L - 2 * margin) / axes
    return [margin + (i + 0.5) * sp for i in range(axes) if i not in skip], sp


def figure(G, c, y0, h, m, facing=(0, 1)):
    """Levná socha na atice (~14 trojúhelníků): podstavec, roucho (4boký komolý jehlan), hlava."""
    G.box((c[0], y0, c[1]), (h * 0.3, h * 0.08, h * 0.3), m)
    r0 = kit.ngon(c, h * 0.17, 4, 45)
    r1 = kit.ngon(c, h * 0.1, 4, 45)
    G.frustum(r0, y0 + h * 0.08, r1, y0 + h * 0.78, m, top=True)
    G.pyramid(kit.ngon(c, h * 0.08, 4, 0), y0 + h * 0.78, (c[0], y0 + h, c[1]), m)


# ------------------------------------------------------------------------------------------------ okna po kusech
def win_rows(G, L, ss, w, y0, nf, fh, wh, m_wall, m_glass='vn_okno', sill=None, head=None, frame=(), arch_top=False,
             bands=None, mull=False, skip=None):
    """Jednotlivá okna v patrech (jako Staroměstské náměstí, kit_g5): sklo s odleskem oblohy před lícem, parapet,
    šambrána (patra ve frame, -1 = všechna), nadokenní římsa (head: 'cornice', 'tri', 'seg', 'alt' = střídavě
    trojúhelník a segment), kordonová římsa mezi patry (bands = materiál), příčle (mull), poslední patro s půlkruhovým
    záhlavím (arch_top). skip(f, s) -> True vynechá okno. Jen lod0."""
    if G.lod >= 1 or nf < 1 or not ss:
        return
    if m_glass == 'sklo':
        m_glass = 'vn_okno'
    for f in range(nf):
        yb = y0 + f * fh
        top = arch_top and f == nf - 1
        for s in ss:
            if skip and skip(f, s):
                continue
            if top:
                o = kit.arch_pts(w, yb + wh - w / 2, 'round', 1.0, n=4, y0=yb, s0=s)
                G.poly([(p[0], p[1], 0.05) for p in o], m_glass)
                if sill:
                    ob = kit.arch_pts(w + 0.3, yb + wh - w / 2, 'round', 1.0, n=4, y0=yb, s0=s)
                    kit._band(G, ob[2:], o[2:], 0.09, sill, closed=False)
            else:
                G.poly([(s - w / 2, yb, 0.05), (s + w / 2, yb, 0.05), (s + w / 2, yb + wh, 0.05), (s - w / 2, yb + wh, 0.05)],
                       m_glass)
                if mull and w > 0.9:
                    G.poly([(s - 0.05, yb, 0.08), (s + 0.05, yb, 0.08), (s + 0.05, yb + wh, 0.08), (s - 0.05, yb + wh, 0.08)],
                           'vn_ram_bily')
                if sill and (f in frame or -1 in frame):
                    fw = 0.14
                    kit._band(G, kit.rect(s - w / 2 - fw, yb - fw * 0.5, s + w / 2 + fw, yb + wh + fw),
                              kit.rect(s - w / 2, yb, s + w / 2, yb + wh), 0.09, sill)
            if sill:
                G.poly([(s - w / 2 - 0.14, yb - 0.2, 0.2), (s + w / 2 + 0.14, yb - 0.2, 0.2), (s + w / 2 + 0.14, yb, 0.0),
                        (s - w / 2 - 0.14, yb, 0.0)], sill)
            hk = head
            if hk == 'alt':
                hk = 'tri' if (int(round(s * 7)) + f) % 2 == 0 else 'seg'
            if sill and hk and not top and f < nf - 1:
                y1 = yb + wh + 0.14
                if hk == 'tri':
                    G.poly([(s - w / 2 - 0.3, y1, 0.16), (s + w / 2 + 0.3, y1, 0.16), (s, y1 + 0.55, 0.16)], sill)
                    G.poly([(s - w / 2 - 0.3, y1, 0.0), (s + w / 2 + 0.3, y1, 0.0), (s + w / 2 + 0.3, y1, 0.16),
                            (s - w / 2 - 0.3, y1, 0.16)], sill)
                elif hk == 'seg':
                    pts = [(s - w / 2 - 0.25, y1), (s + w / 2 + 0.25, y1)] + \
                          [(s + (w / 2 + 0.25) * math.cos(math.pi * k / 4), y1 + 0.35 * math.sin(math.pi * k / 4))
                           for k in range(1, 4)]
                    G.poly([(p[0], p[1], 0.16) for p in pts], sill)
                else:
                    G.poly([(s - w / 2 - 0.22, y1, 0.18), (s + w / 2 + 0.22, y1, 0.18), (s + w / 2 + 0.22, y1 + 0.3, 0.18),
                            (s - w / 2 - 0.22, y1 + 0.3, 0.18)], sill)
                    G.poly([(s - w / 2 - 0.22, y1 + 0.3, 0.18), (s + w / 2 + 0.22, y1 + 0.3, 0.18), (s + w / 2 + 0.22, y1 + 0.3, 0.0),
                            (s - w / 2 - 0.22, y1 + 0.3, 0.0)], sill)
        if bands and f > 0:
            yk = yb - (fh - wh) * 0.45
            G.poly([(0.0, yk - 0.22, 0.14), (L, yk - 0.22, 0.14), (L, yk, 0.14), (0.0, yk, 0.14)], bands)
            G.poly([(0.0, yk, 0.14), (L, yk, 0.14), (L, yk, 0.0), (0.0, yk, 0.0)], bands)


def grid(G, L, ss, w, y0, nf, fh, wh, m_wall, m_glass='vn_okno', sill=None, d=0.09, **kw):
    """Dřívější levná mřížka oken: dnes jen jednotlivá okna (win_rows)."""
    win_rows(G, L, ss, w, y0, nf, fh, wh, m_wall, m_glass, sill=sill, **kw)


def balcony(G, s0, s1, y, d, m_slab, m_rail='vn_kovani'):
    """Balkon: deska a tepané zábradlí (líc a boky, světlá mezera = tmavá barva zábradlí)."""
    wall_box(G, s0, s1, y - 0.22, y, 0.0, d, m_slab, ends=G.lod == 0)
    if G.lod == 0:
        G.poly([(s0, y, d - 0.03), (s1, y, d - 0.03), (s1, y + 0.95, d - 0.03), (s0, y + 0.95, d - 0.03)], m_rail)
        G.poly([(s0, y, 0.0), (s0, y, d - 0.03), (s0, y + 0.95, d - 0.03), (s0, y + 0.95, 0.0)], m_rail)
        G.poly([(s1, y, d - 0.03), (s1, y, 0.0), (s1, y + 0.95, 0.0), (s1, y + 0.95, d - 0.03)], m_rail)


def oval(G, s, y, rw, rh, n, m):
    """Oválné okno (okulus) v rovině stěny v hloubce n."""
    k = 8 if G.lod == 0 else 4
    G.poly([(s + rw * math.cos(2 * math.pi * i / k), y + rh * math.sin(2 * math.pi * i / k), n) for i in range(k)], m)


def glass_oriel(G, s, w, y0, y1, d, floors, m_frame, m_glass='vn_okno', m_roof=None):
    """Prosklený arkýř přes několik pater (Evropa): trojboký (čelo a dva šikmé boky), rám v barvě m_frame, v každém
    patře velká skla s příčlí, stříška nahoře a konzola dole."""
    pts = [(s + w / 2, 0.0), (s + w * 0.32, d), (s - w * 0.32, d), (s - w / 2, 0.0)]
    fh = (y1 - y0) / max(1, floors)
    for i in range(3):
        p, q = pts[i], pts[i + 1]
        G.poly([(q[0], y0, q[1]), (p[0], y0, p[1]), (p[0], y1, p[1]), (q[0], y1, q[1])], m_frame)
        if G.lod >= 1:
            continue
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        e = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        nn = (e[1], -e[0])
        for f in range(floors):
            ya, yb = y0 + f * fh + fh * 0.12, y0 + f * fh + fh * 0.88
            a = (p[0] + e[0] * 0.12 + nn[0] * 0.03, p[1] + e[1] * 0.12 + nn[1] * 0.03)
            b = (q[0] - e[0] * 0.12 + nn[0] * 0.03, q[1] - e[1] * 0.12 + nn[1] * 0.03)
            G.poly([(b[0], ya, b[1]), (a[0], ya, a[1]), (a[0], yb, a[1]), (b[0], yb, b[1])], m_glass)
            if L > 1.0:
                c0 = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                ym = ya + (yb - ya) * 0.72
                G.poly([(c0[0] - e[0] * L * 0.42 + nn[0] * 0.02, ym, c0[1] - e[1] * L * 0.42 + nn[1] * 0.02),
                        (c0[0] + e[0] * L * 0.42 + nn[0] * 0.02, ym, c0[1] + e[1] * L * 0.42 + nn[1] * 0.02),
                        (c0[0] + e[0] * L * 0.42 + nn[0] * 0.02, ym + 0.1, c0[1] + e[1] * L * 0.42 + nn[1] * 0.02),
                        (c0[0] - e[0] * L * 0.42 + nn[0] * 0.02, ym + 0.1, c0[1] - e[1] * L * 0.42 + nn[1] * 0.02)][::-1],
                       m_frame)
    G.poly([(p[0], y0, p[1]) for p in pts], m_frame)
    G.pyramid([(pts[3][0] - 0.15, 0.0), (pts[2][0] - 0.1, d + 0.2), (pts[1][0] + 0.1, d + 0.2), (pts[0][0] + 0.15, 0.0)],
              y1, (s, y1 + 1.0, 0.0), m_roof or m_frame)


def letters(G, s0, s1, y, h, n, m, d=0.12):
    """Nápis z n písmen (zlacené obdélníčky s mezerami) v rovině stěny."""
    if G.lod >= 1:
        G.poly([(s0, y, d), (s1, y, d), (s1, y + h * 0.6, d), (s0, y + h * 0.6, d)], m)
        return
    step = (s1 - s0) / n
    for i in range(n):
        a = s0 + i * step + step * 0.12
        G.poly([(a, y, d), (a + step * 0.72, y, d), (a + step * 0.72, y + h, d), (a, y + h, d)], m)
