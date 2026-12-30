"""Stavebnice vlastních modelů dominant (Mapa Prahy, data/landmarks/<id>.glb). Návod a konvence: README.md v této složce.

Geometrie se skládá v čistém Pythonu/numpy v HERNÍCH lokálních souřadnicích dominanty: x = východ, y = nahoru, z = jih,
metry, počátek = origin z manifestu (y = 0 je origin[1], tj. pata modelu, výšky absolutní = origin[1] + y).
Teprve na konci se díly převedou do Blenderu (to_blender: X = x, Y = −z, Z = y) a export je čte zpátky.

Základ:
    G = Geo(lod)                         # lod 0 = plný model, 1 = vzdálený (≤ 15 % trojúhelníků lod0)
    G.part('vez_sever')                  # pojmenovaný díl = jeden objekt v Blenderu (logické členění pro Pavla)
    with G.at(Frame.axis((x, z), deg)):  # vlastní osy stavby (u podél osy, v napříč, y nahoru)
        G.prism(ring, 0, 30, 'kamen')    # ring = [(u, v), …], libovolné pořadí bodů (orientace se srovná sama)

Plochy se zadávají jako rovinné mnohoúhelníky (G.poly), konvenční pořadí bodů: proti směru hodinových ručiček při
pohledu zvenku (pravotočivá normála ven). Pomocníci (prism, frustum, pyramid, box, …) to dodržují sami.
Stěna jako rámec: Frame.wall(a, b, y0) = osy s (podél stěny a → b), y (nahoru), n (ven z budovy, vpravo od a → b
při pohledu shora… viz Frame.wall). V rámci stěny se kreslí v (s, y) se zápornou n dovnitř zdi.

Materiály: MATS (klíč → sRGB, lesk 0–1, popis). Barva ve vrcholech = sRGB × zapečené AO; lesk do alfy COLOR_0.
"""
import math
from contextlib import contextmanager

import numpy as np

# ------------------------------------------------------------------------------------------------ materiály
# klíč: (sRGB 0–255, lesk 0–1, popis). Lesk: 0 = matné (omítka, kámen), 0,25 břidlice, 0,35 patina, 0,5–0,7 sklo, kov, zlato.
MATS = {
    # kámen a omítky
    'kamen': ((158, 146, 128), 0.0, 'pískovec / opuka, šedohnědý (gotické zdivo)'),
    'kamen_tmavy': ((136, 126, 112), 0.0, 'tmavý zvětralý kámen (věže, sokly)'),
    'kamen_svetly': ((184, 174, 154), 0.0, 'světlý kámen: rámy oken, kružby, římsy, fiály'),
    'kamen_patina': ((138, 122, 100), 0.0, 'pískovec s tmavou patinou (Týn, Prašná brána, Karlův most)'),
    'kamen_patina_tmavy': ((112, 101, 86), 0.0, 'pískovec silně začernalý (věže, sokly)'),
    'kamen_patina_svetly': ((160, 145, 120), 0.0, 'patinovaný kámen: rámy, římsy, fiály (o stupeň světlejší)'),
    'piskovec': ((206, 188, 150), 0.0, 'světlý pískovec (novorenesance, baroko)'),
    'zula': ((150, 148, 144), 0.0, 'žula, dlažba, sokly'),
    'omitka': ((228, 218, 196), 0.0, 'omítka světlá, krémová'),
    'omitka_bila': ((238, 234, 224), 0.0, 'omítka bílá'),
    'omitka_okr': ((226, 196, 136), 0.0, 'omítka okrová (baroko)'),
    'omitka_ruzova': ((222, 190, 176), 0.0, 'omítka růžová'),
    'omitka_seda': ((196, 192, 182), 0.0, 'omítka šedá'),
    'omitka_zluta': ((232, 210, 150), 0.0, 'omítka žlutá'),
    'omitka_zelena': ((196, 206, 176), 0.0, 'omítka zelenkavá'),
    'stuk': ((240, 236, 226), 0.0, 'štuk, šambrány, římsy (bílé)'),
    'cihla': ((160, 84, 62), 0.0, 'režné cihly'),
    'beton': ((176, 174, 168), 0.0, 'pohledový beton'),
    'beton_tmavy': ((128, 126, 122), 0.0, 'tmavý beton, stíny konstrukce'),
    # střechy
    'bridlice': ((52, 54, 60), 0.25, 'břidlice tmavá'),
    'bridlice_svetla': ((74, 76, 82), 0.22, 'břidlice světlejší (hřebeny, vikýře)'),
    'tasky': ((156, 82, 58), 0.05, 'pálené tašky'),
    'tasky_tmave': ((128, 66, 50), 0.05, 'pálené tašky tmavší (staré)'),
    'med': ((92, 142, 120), 0.35, 'měď s patinou'),
    'med_nova': ((176, 108, 70), 0.5, 'nová měď'),
    'plech': ((120, 124, 128), 0.35, 'plech, zinek'),
    'plech_tmavy': ((80, 84, 88), 0.3, 'tmavý plech'),
    # akcenty
    'zlato': ((220, 176, 72), 0.75, 'zlacení: koule, kříže, sochy, ciferníky'),
    'socha': ((170, 164, 150), 0.0, 'kamenná socha'),
    'socha_tmava': ((80, 82, 76), 0.15, 'tmavá socha (bronz, zčernalý pískovec)'),
    'bronz': ((96, 120, 100), 0.35, 'bronz s patinou'),
    'ciselnik': ((40, 60, 96), 0.3, 'modrý ciferník (orloj)'),
    # okna, sklo, kov
    'sklo': ((40, 46, 54), 0.55, 'okna, vitráže (tmavé sklo)'),
    'sklo_modre': ((92, 124, 150), 0.7, 'zrcadlové sklo (moderní fasády)'),
    'sklo_zelene': ((96, 132, 128), 0.7, 'zelenavé sklo'),
    'ocel': ((96, 100, 106), 0.45, 'ocelová konstrukce'),
    'ocel_svetla': ((170, 174, 178), 0.45, 'světlá ocel, hliník'),
    'ram': ((60, 62, 66), 0.3, 'tmavé rámy oken, zábradlí'),
    'drevo': ((110, 76, 50), 0.0, 'dřevo (vrata, krovy)'),
    'cerna': ((34, 34, 36), 0.1, 'černé detaily, otvory, podloubí ve stínu'),
    'zelen': ((86, 112, 64), 0.0, 'zeleň na střeše, trávník'),
    'asfalt': ((92, 92, 94), 0.05, 'asfaltová plocha (letiště, střechy)'),
    'zluta_znacka': ((214, 180, 60), 0.0, 'žluté značení'),
    'bila_znacka': ((230, 230, 226), 0.0, 'bílé značení'),
}
NO_AO = {'sklo', 'sklo_modre', 'sklo_zelene', 'cerna'}   # okna a otvory: bez zastínění (už jsou tmavé)


def mat_rgb(key):
    return MATS[key][0]


def mat_gloss(key):
    return MATS[key][1]


# ------------------------------------------------------------------------------------------------ rámce
class Frame:
    """Afinní rámec: lokální (a, b, c) -> o + a·ex + b·ey + c·ez (ve vnějším rámci). Matice 4×4."""

    def __init__(self, M):
        self.M = np.asarray(M, dtype=float)

    @staticmethod
    def make(o=(0, 0, 0), ex=(1, 0, 0), ey=(0, 1, 0), ez=(0, 0, 1)):
        M = np.eye(4)
        M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = ex, ey, ez, o
        return Frame(M)

    @staticmethod
    def axis(o_xz, deg=0.0, y=0.0):
        """Osy stavby: počátek (x, z) v nadřazeném rámci, osa u otočená o deg od +x (kladně = k jihu, +z).
        Lokální (u, y, v): u podél osy, v napříč (u × y = v, stejná ruka jako x, y, z)."""
        a = math.radians(deg)
        ex = (math.cos(a), 0, math.sin(a))
        ez = (-math.sin(a), 0, math.cos(a))
        return Frame.make((o_xz[0], y, o_xz[1]), ex, (0, 1, 0), ez)

    @staticmethod
    def dir_axis(o_xz, d_xz, y=0.0):
        """Jako axis, osa u = směr d_xz (vektor)."""
        return Frame.axis(o_xz, math.degrees(math.atan2(d_xz[1], d_xz[0])), y)

    @staticmethod
    def wall(a, b, y0=0.0, out=None):
        """Rámec líce stěny z bodu a do b (body (x, z) v nadřazeném rámci). Lokální (s, y, n): s podél stěny od a,
        y nahoru od y0, n kolmo ven. Bez out je 'ven' vlevo při pohledu shora od a k b v osách x→, z↓ (tj. pro obrys
        se zápornou plochou v (x, z) … prakticky: pomocník outline_walls volí stranu sám); out=(x, z) = bod uvnitř
        budovy, n míří od něj."""
        a = np.asarray(a, float)
        b = np.asarray(b, float)
        d = b - a
        L = float(np.hypot(*d)) or 1.0
        s = np.array([d[0] / L, 0, d[1] / L])
        n = np.cross(s, [0, 1, 0])          # s × y = n (pravotočivě: s, y, n jako x, y, z)
        if out is not None:
            c = np.asarray(out, float)
            mid = (a + b) / 2
            if (mid[0] - c[0]) * n[0] + (mid[1] - c[1]) * n[2] < 0:
                n = -n
                s = -s
                a = b
        return Frame.make((a[0], y0, a[1]), s, (0, 1, 0), n)

    def __matmul__(self, other):
        return Frame(self.M @ other.M)

    def apply(self, P):
        P = np.asarray(P, float)
        return P @ self.M[:3, :3].T + self.M[:3, 3]


# ------------------------------------------------------------------------------------------------ 2D pomůcky
def area2(ring):
    """Znaménková plocha prstence [(u, v)…] (shoelace v pořadí u, v)."""
    r = np.asarray(ring, float)
    x, z = r[:, 0], r[:, 1]
    return 0.5 * float(np.sum(x * np.roll(z, -1) - np.roll(x, -1) * z))


def ring_pos(ring):
    """Prstenec s kladnou plochou v (u, v) (bez opakovaného posledního bodu)."""
    r = [tuple(map(float, p)) for p in ring]
    if len(r) > 1 and np.allclose(r[0], r[-1]):
        r = r[:-1]
    return r if area2(r) > 0 else r[::-1]


def ngon(c, r, n, rot=0.0):
    """Pravidelný n-úhelník (u, v) se středem c, poloměr r (k vrcholu), první vrchol pod úhlem rot (stupně)."""
    return [(c[0] + r * math.cos(math.radians(rot) + 2 * math.pi * i / n),
             c[1] + r * math.sin(math.radians(rot) + 2 * math.pi * i / n)) for i in range(n)]


def rect(u0, v0, u1, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def densify(pts, step, closed=True):
    """Doplní body na dlouhé úsečky (pro jemnější zapečené AO)."""
    out = []
    n = len(pts)
    m = n if closed else n - 1
    for i in range(m):
        a, b = np.asarray(pts[i], float), np.asarray(pts[(i + 1) % n], float)
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        for j in range(k):
            out.append(tuple(a + (b - a) * j / k))
    if not closed:
        out.append(tuple(pts[-1]))
    return out


def simplify_ring(ring, tol=0.35):
    """Douglas–Peucker pro uzavřený prstenec (odstraní drobné zuby půdorysu)."""
    r = np.asarray(ring_pos(ring), float)
    if len(r) <= 4:
        return [tuple(p) for p in r]
    i0 = 0
    i1 = int(np.argmax(np.linalg.norm(r - r[0], axis=1)))

    def dp(P):
        if len(P) < 3:
            return list(P)
        a, b = P[0], P[-1]
        d = b - a
        L = np.linalg.norm(d) or 1e-9
        dist = np.abs(d[0] * (P[:, 1] - a[1]) - d[1] * (P[:, 0] - a[0])) / L
        k = int(np.argmax(dist))
        if dist[k] > tol:
            return dp(P[:k + 1])[:-1] + dp(P[k:])
        return [a, b]
    A = dp(np.concatenate([r[i0:i1 + 1]]))
    B = dp(np.concatenate([r[i1:], r[:1]]))
    out = A[:-1] + B[:-1]
    out = [tuple(p) for p in out]
    return ring_pos(out) if len(out) >= 3 else [tuple(p) for p in r]


def _seg_x(p1, p2, p3, p4):
    d1 = (p2[0] - p1[0]) * (p3[1] - p1[1]) - (p2[1] - p1[1]) * (p3[0] - p1[0])
    d2 = (p2[0] - p1[0]) * (p4[1] - p1[1]) - (p2[1] - p1[1]) * (p4[0] - p1[0])
    d3 = (p4[0] - p3[0]) * (p1[1] - p3[1]) - (p4[1] - p3[1]) * (p1[0] - p3[0])
    d4 = (p4[0] - p3[0]) * (p2[1] - p3[1]) - (p4[1] - p3[1]) * (p2[0] - p3[0])
    return d1 * d2 < 0 and d3 * d4 < 0


def simple_ring(r):
    n = len(r)
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if _seg_x(r[i], r[(i + 1) % n], r[j], r[(j + 1) % n]):
                return False
    return True


def offset_ring(ring, t):
    """Prstenec posunutý o t dovnitř (t > 0) nebo ven (t < 0); None, když se zkříží nebo převrátí."""
    r = np.asarray(ring_pos(ring), float)
    n = len(r)
    out = []
    for i in range(n):
        p0, p1, p2 = r[i - 1], r[i], r[(i + 1) % n]
        d0 = (p1 - p0) / (np.linalg.norm(p1 - p0) or 1e-9)
        d1 = (p2 - p1) / (np.linalg.norm(p2 - p1) or 1e-9)
        n0 = np.array([-d0[1], d0[0]])      # kladná plocha: vnitřek vlevo (v osách u, v)
        n1 = np.array([-d1[1], d1[0]])
        a0, a1 = p0 + n0 * t, p1 + n1 * t
        den = d0[0] * d1[1] - d0[1] * d1[0]
        if abs(den) < 1e-6:
            q = p1 + n1 * t
        else:
            k = ((a1[0] - a0[0]) * d1[1] - (a1[1] - a0[1]) * d1[0]) / den
            q = a0 + d0 * k
            if np.linalg.norm(q - p1) > 4 * abs(t) + 1e-6:   # ostrý roh: useknout
                return None
        out.append(q)
    q = np.array(out)
    if (area2(q) > 0) != (t < 0 or area2(r) > 0) or area2(q) <= 0.5:
        return None
    for i in range(n):            # hrany nesmí změnit směr
        e0 = r[(i + 1) % n] - r[i]
        e1 = q[(i + 1) % n] - q[i]
        if float(e0 @ e1) <= 0:
            return None
    if not simple_ring([tuple(p) for p in q]):
        return None
    return [tuple(p) for p in q]


# ------------------------------------------------------------------------------------------------ oblouky (s, y)
def arch_pts(w, y_spring, kind='pointed', k=1.0, n=6, y0=0.0, s0=0.0):
    """Obrys okna/otvoru v rovině stěny (s, y), CCW: dole vlevo → dole vpravo → nahoru → oblouk → dolů.
    kind: 'pointed' (lomený, k = poloměr/šířka, 1 = rovnostranný, 0,6 = tupý), 'round' (půlkruh), 'segment'
    (stlačený, k = vzepětí/šířka), 'flat' (obdélník), 'ogee' (oslí hřbet, k jako pointed). Vrací body bez opakování."""
    h = w / 2.0
    pts = [(s0 - h, y0), (s0 + h, y0), (s0 + h, y_spring)]
    arc = []
    if kind == 'flat':
        arc = [(s0 - h, y_spring)]
        return pts + arc
    if kind == 'round':
        for i in range(1, n * 2):
            a = math.pi * i / (n * 2)
            arc.append((s0 + h * math.cos(a), y_spring + h * math.sin(a)))
    elif kind == 'segment':
        rise = max(0.05, k * w)
        R = (h * h + rise * rise) / (2 * rise)
        cy = y_spring + rise - R
        a0 = math.asin(min(1.0, h / R))
        for i in range(1, n * 2):
            a = -a0 + 2 * a0 * i / (n * 2)
            arc.append((s0 + R * math.sin(-a), cy + R * math.cos(a)))
        arc = sorted(arc, key=lambda p: -p[0])
    else:
        R = max(h, k * w)
        cx = h - R                    # pravý oblouk: střed vlevo (s0 + cx), poloměr R
        ya = math.sqrt(max(0.0, R * R - cx * cx))
        a1 = math.atan2(ya, -cx)      # úhel vrcholu z pravého středu
        right = []
        for i in range(1, n + 1):
            a = a1 * i / n
            right.append((s0 + cx + R * math.cos(a), y_spring + R * math.sin(a)))
        if kind == 'ogee':            # horní třetina prohnutá ven (oslí hřbet)
            m = len(right)
            for i in range(m * 2 // 3, m):
                f = (i - m * 2 // 3 + 1) / (m - m * 2 // 3)
                right[i] = (right[i][0] + (s0 - right[i][0]) * 0.35 * f, right[i][1] + 0.25 * w * f)
        right[-1] = (s0, right[-1][1])
        left = [(2 * s0 - p[0], p[1]) for p in right[:-1]][::-1]
        arc = right + left
    pts += arc
    pts.append((s0 - h, y_spring))
    return pts


def arch_height(w, kind='pointed', k=1.0):
    """Vzepětí oblouku nad patkou."""
    h = w / 2.0
    if kind == 'flat':
        return 0.0
    if kind == 'round':
        return h
    if kind == 'segment':
        return max(0.05, k * w)
    R = max(h, k * w)
    cx = h - R
    return math.sqrt(max(0.0, R * R - cx * cx)) + (0.25 * w if kind == 'ogee' else 0.0)


# ------------------------------------------------------------------------------------------------ Geo
def _center_pts(o):
    """Obrys otvoru CCW s body na svislici středu tam, kde ji protíná vodorovná hrana (spodek, plochá hlava).
    Bez nich wall_with_openings při dělení svislicí vynechal roh otvoru (šikmý pruh zdi vlevo dole)."""
    o = [tuple(p) for p in o]
    if area2(o) < 0:
        o = o[::-1]
    xs = [p[0] for p in o]
    c = 0.5 * (min(xs) + max(xs))
    out = []
    n = len(o)
    for i in range(n):
        p, q = o[i], o[(i + 1) % n]
        out.append(p)
        if abs(p[1] - q[1]) < 1e-6 and (p[0] - c) * (q[0] - c) < -1e-9:
            out.append((c, p[1]))
    return out


class Geo:
    """Sběr geometrie po dílech: parts[jméno] = [(body (n, 3) v lokálních souřadnicích dominanty, materiál)]."""

    def __init__(self, lod=0):
        self.lod = lod
        self.parts = {}
        self.cur = 'main'
        self.stack = [Frame(np.eye(4))]

    # --- díly a rámce
    def part(self, name):
        self.cur = name
        self.parts.setdefault(name, [])
        return self

    @contextmanager
    def at(self, frame):
        self.stack.append(self.stack[-1] @ frame)
        try:
            yield self
        finally:
            self.stack.pop()

    @contextmanager
    def in_part(self, name):
        old = self.cur
        self.part(name)
        try:
            yield self
        finally:
            self.cur = old

    def T(self):
        return self.stack[-1]

    def world(self, P):
        return self.T().apply(P)

    # --- plochy
    def poly(self, pts, m):
        """Rovinný mnohoúhelník [(a, b, c)…] v aktuálním rámci, CCW při pohledu zvenku. m = klíč MATS nebo
        (klíč, odstín) – odstín násobí barvu (řady krytiny, zvětrání, odlišení dílů)."""
        if len(pts) < 3:
            return
        key, f = (m if isinstance(m, tuple) else (m, 1.0))
        if key not in MATS:
            raise KeyError('neznámý materiál %s' % key)
        self.parts.setdefault(self.cur, []).append((self.world(np.asarray(pts, float)), (key, float(f))))

    def poly_away(self, pts, m, inside):
        """Mnohoúhelník s normálou otočenou od bodu inside (u, y, v) – když je pořadí bodů nejisté (apsidy, střechy)."""
        P = np.asarray(pts, float)
        n = np.zeros(3)
        for i in range(len(P)):
            n += np.cross(P[i], P[(i + 1) % len(P)])
        if float(n @ (P.mean(0) - np.asarray(inside, float))) < 0:
            P = P[::-1]
        self.poly(P, m)

    def quad(self, a, b, c, d, m, sub=None):
        """Čtyřúhelník; sub = délka buňky (m) pro rozdělení na mřížku (jemnější AO na velkých plochách; jen lod0)."""
        if not sub or self.lod >= 1:
            return self.poly([a, b, c, d], m)
        A, B, C, D = (np.asarray(p, float) for p in (a, b, c, d))
        nu = max(1, int(math.ceil(max(np.linalg.norm(B - A), np.linalg.norm(C - D)) / sub)))
        nv = max(1, int(math.ceil(max(np.linalg.norm(D - A), np.linalg.norm(C - B)) / sub)))

        def P(i, j):
            s, t = i / nu, j / nv
            return (A * (1 - s) + B * s) * (1 - t) + (D * (1 - s) + C * s) * t
        for i in range(nu):
            for j in range(nv):
                self.poly([P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)], m)

    def tri(self, a, b, c, m):
        self.poly([a, b, c], m)

    # --- tělesa (rámec: (u, y, v), půdorys v (u, v))
    def prism(self, ring, y0, y1, m, mtop=None, top=True, bottom=False, sub=None, walls=True):
        """Svislé hranolové těleso nad půdorysem ring [(u, v)…]."""
        r = ring_pos(ring)
        n = len(r)
        if walls:
            for i in range(n):
                p, q = r[i], r[(i + 1) % n]
                self.quad((q[0], y0, q[1]), (p[0], y0, p[1]), (p[0], y1, p[1]), (q[0], y1, q[1]), m, sub)
        if top:
            self.poly([(p[0], y1, p[1]) for p in r[::-1]], mtop or m)
        if bottom:
            self.poly([(p[0], y0, p[1]) for p in r], m)

    def frustum(self, ring0, y0, ring1, y1, m, mtop=None, top=True, sub=None):
        """Plášť mezi dvěma prstenci se stejným počtem bodů (komolý jehlan, nálevka, zúžení)."""
        r0 = list(ring0)
        r1 = list(ring1)
        if area2(r0) < 0:
            r0, r1 = r0[::-1], r1[::-1]
        n = len(r0)
        for i in range(n):
            p, q = r0[i], r0[(i + 1) % n]
            P, Q = r1[i], r1[(i + 1) % n]
            self.quad((q[0], y0, q[1]), (p[0], y0, p[1]), (P[0], y1, P[1]), (Q[0], y1, Q[1]), m, sub)
        if top:
            self.poly([(p[0], y1, p[1]) for p in r1[::-1]], mtop or m)

    def pyramid(self, ring, y0, apex, m, bottom=False):
        """Jehlan (stan, špice) z prstence ring ve výšce y0 do vrcholu apex = (u, y, v)."""
        r = ring_pos(ring)
        n = len(r)
        for i in range(n):
            p, q = r[i], r[(i + 1) % n]
            self.tri((q[0], y0, q[1]), (p[0], y0, p[1]), apex, m)
        if bottom:
            self.poly([(p[0], y0, p[1]) for p in r], m)

    def box(self, c, size, m, mtop=None, bottom=False, sub=None):
        """Kvádr se středem podstavy c = (u, y, v) a rozměry (du, dy, dv)."""
        u, y, v = c
        du, dy, dv = size
        self.prism(rect(u - du / 2, v - dv / 2, u + du / 2, v + dv / 2), y, y + dy, m, mtop=mtop, bottom=bottom, sub=sub)

    def sphere(self, c, r, m, seg=8, rings=4):
        """Koule (zlaté makovice, hlavice); low-poly UV koule."""
        cu, cy, cv = c
        pts = []
        for j in range(1, rings):
            a = math.pi * j / rings
            pts.append([(cu + r * math.sin(a) * math.cos(2 * math.pi * i / seg), cy + r * math.cos(a),
                         cv + r * math.sin(a) * math.sin(2 * math.pi * i / seg)) for i in range(seg)])
        top, bot = (cu, cy + r, cv), (cu, cy - r, cv)
        for i in range(seg):
            k = (i + 1) % seg
            self.tri(top, pts[0][k], pts[0][i], m)
            self.tri(bot, pts[-1][i], pts[-1][k], m)
        for j in range(len(pts) - 1):
            for i in range(seg):
                k = (i + 1) % seg
                self.poly([pts[j][i], pts[j][k], pts[j + 1][k], pts[j + 1][i]], m)

    def lathe(self, c, profile, m, seg=12, rot=0.0, cap=True):
        """Rotační těleso (kopule, lucerna, cibule, balustr): profile = [(r, y)…] zdola nahoru (r > 0, poslední může být 0)."""
        cu, cv = c
        rings = []
        for r, y in profile:
            rings.append(ngon((cu, cv), max(r, 0.0), seg, rot) if r > 1e-6 else None)
        for j in range(len(profile) - 1):
            y0, y1 = profile[j][1], profile[j + 1][1]
            A, B = rings[j], rings[j + 1]
            if A is None:
                continue
            for i in range(seg):
                k = (i + 1) % seg
                if B is None:
                    self.tri((A[k][0], y0, A[k][1]), (A[i][0], y0, A[i][1]), (cu, y1, cv), m)
                else:
                    self.poly([(A[k][0], y0, A[k][1]), (A[i][0], y0, A[i][1]), (B[i][0], y1, B[i][1]),
                               (B[k][0], y1, B[k][1])], m)
        if cap and rings[-1] is not None:
            self.poly([(p[0], profile[-1][1], p[1]) for p in rings[-1][::-1]], m)

    def extrude_profile(self, pts_sy, n0, n1, m, mside=None, back=False):
        """Deska v rovině stěny (s, y) vytažená od n0 do n1 (štít, atika, římsový pás). pts_sy CCW."""
        r = list(pts_sy)
        if area2(r) < 0:
            r = r[::-1]
        self.poly([(p[0], p[1], n1) for p in r], m)
        if back:
            self.poly([(p[0], p[1], n0) for p in r[::-1]], m)
        n = len(r)
        for i in range(n):
            p, q = r[i], r[(i + 1) % n]
            self.poly([(p[0], p[1], n0), (q[0], q[1], n0), (q[0], q[1], n1), (p[0], p[1], n1)], mside or m)

    def rod(self, a, b, r, m, seg=4):
        """Tyč / vzpěra / lano mezi body a, b (ocelové konstrukce, mosty, stožáry)."""
        a = np.asarray(a, float)
        b = np.asarray(b, float)
        d = b - a
        L = np.linalg.norm(d)
        if L < 1e-6:
            return
        d /= L
        t = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 0, 1.0])
        e1 = np.cross(d, t)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        ring = [(math.cos(2 * math.pi * i / seg + math.pi / seg), math.sin(2 * math.pi * i / seg + math.pi / seg))
                for i in range(seg)]
        A = [a + r * (c * e1 + s * e2) for c, s in ring]
        B = [b + r * (c * e1 + s * e2) for c, s in ring]
        for i in range(seg):
            k = (i + 1) % seg
            self.poly([A[i], A[k], B[k], B[i]], m)

    # --- stěny
    @contextmanager
    def wall(self, a, b, y0=0.0, inside=None):
        """Rámec líce stěny (s, y, n) mezi body a → b aktuálního rámce, n ven (od bodu inside)."""
        with self.at(Frame.wall(a, b, y0, out=inside)) as g:
            yield g

    def wall_with_openings(self, L, y0, y1, openings, m, sub=4.0):
        """Plocha stěny v rámci stěny (s od 0 do L, y od y0 do y1, n = 0) s otvory openings = [obrys (s, y) CCW, …]
        (otvory v jedné řadě se nesmí v s překrývat a musí být uvnitř). Otvory nad sebou (např. řady oken věže) se
        zvládnou: stěna se nejdřív rozdělí na vodorovné pásy po řadách (řez uprostřed mezery mezi řadami). V pásu se
        rozřízne svisle středy otvorů na jednoduché mnohoúhelníky, dlouhé hrany se zahustí po sub m."""
        ops = [_center_pts(o) for o in openings]
        if not ops:
            return self.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), m, sub)
        # řady otvorů podle překryvu v y; víc řad = vodorovné pásy, každý zvlášť
        rows = []
        for o in sorted(ops, key=lambda o: min(p[1] for p in o)):
            a, b = min(p[1] for p in o), max(p[1] for p in o)
            if rows and a < rows[-1][1] - 1e-6:
                rows[-1][1] = max(rows[-1][1], b)
                rows[-1][2].append(o)
            else:
                rows.append([a, b, [o]])
        if len(rows) > 1:
            cuts = [y0] + [0.5 * (rows[i][1] + rows[i + 1][0]) for i in range(len(rows) - 1)] + [y1]
            for i, (_, _, os_) in enumerate(rows):
                self._wall_row(L, cuts[i], cuts[i + 1], os_, m, sub)
            return None
        return self._wall_row(L, y0, y1, ops, m, sub)

    def _wall_row(self, L, y0, y1, ops, m, sub):
        """Jedna řada otvorů (bez překryvu v s) ve stěně s 0..L, y0..y1: svislé řezy středy otvorů."""
        ops = sorted(ops, key=lambda o: np.mean([p[0] for p in o]))
        info = []
        for o in ops:
            s = [p[0] for p in o]
            c = 0.5 * (min(s) + max(s))
            ys = [p[1] for p in o]
            # rozdělení obrysu na levou a pravou polovinu: nejnižší a nejvyšší bod na středové svislici
            oo = np.asarray(o, float)
            ib = int(np.argmin(oo[:, 1] + 1e-3 * np.abs(oo[:, 0] - c)))
            it = int(np.argmax(oo[:, 1] - 1e-3 * np.abs(oo[:, 0] - c)))
            n = len(o)
            # CCW: od spodku doprava nahoru k vrcholu = pravá polovina
            right = [o[(ib + i) % n] for i in range(((it - ib) % n) + 1)]
            left = [o[(it + i) % n] for i in range(((ib - it) % n) + 1)]
            yb, yt = min(ys), max(ys)
            info.append((c, right, left, yb, yt))
        cuts = [0.0] + [i[0] for i in info] + [L]
        for k in range(len(cuts) - 1):
            s0, s1 = cuts[k], cuts[k + 1]
            P = []
            # spodní hrana zleva doprava
            if k > 0:
                c, right, left, yb, yt = info[k - 1]
                P += [(s0, y0)]
            else:
                P += [(s0, y0)]
            P += [(s1, y0)]
            if k < len(info):
                c, right, left, yb, yt = info[k]
                # pravý okraj pásu = levá polovina otvoru k (od spodního středu doleva, nahoru, k vrcholu)
                lh = left[::-1]                      # od spodku k vrcholu
                P += [(c, lh[0][1])] + [tuple(p) for p in lh[1:-1]] + [(c, lh[-1][1])]
                P += [(s1, y1)]
            else:
                P += [(s1, y1)]
            P += [(s0, y1)]
            if k > 0:
                c, right, left, yb, yt = info[k - 1]
                rh = right[::-1]                     # od vrcholu dolů ke spodku
                P += [(c, rh[0][1])] + [tuple(p) for p in rh[1:-1]] + [(c, rh[-1][1])]
            P2 = []
            for p in P:                               # bez zdvojených bodů
                if not P2 or abs(P2[-1][0] - p[0]) + abs(P2[-1][1] - p[1]) > 1e-4:
                    P2.append(p)
            if abs(P2[0][0] - P2[-1][0]) + abs(P2[0][1] - P2[-1][1]) < 1e-4:
                P2.pop()
            P2 = densify(P2, sub)
            self.poly([(p[0], p[1], 0.0) for p in P2], m)

    def reveal(self, outline, d0, d1, m, inset=0.0):
        """Ostění otvoru: plášť z obrysu v hloubce n = d0 do obrysu zmenšeného o inset v hloubce d1 (d1 < d0 = dovnitř)."""
        o = list(outline) if area2(outline) > 0 else list(outline)[::-1]
        if inset:
            o2 = shrink_sy(o, inset)
        else:
            o2 = o
        n = len(o)
        for i in range(n):
            p, q = o[i], o[(i + 1) % n]
            P, Q = o2[i], o2[(i + 1) % n]
            # vnitřní plocha otvoru: normála do středu otvoru a ven ze zdi
            self.poly([(p[0], p[1], d0), (q[0], q[1], d0), (Q[0], Q[1], d1), (P[0], P[1], d1)], m)
        return o2


def shrink_sy(o, t):
    """Obrys (s, y) CCW zmenšený o t (jednoduchý posun bodů podél os úhlů; vhodné pro konvexní obrysy oken)."""
    r = np.asarray(o, float)
    n = len(r)
    out = []
    for i in range(n):
        p0, p1, p2 = r[i - 1], r[i], r[(i + 1) % n]
        d0 = (p1 - p0) / (np.linalg.norm(p1 - p0) or 1e-9)
        d1 = (p2 - p1) / (np.linalg.norm(p2 - p1) or 1e-9)
        n0 = np.array([-d0[1], d0[0]])
        n1 = np.array([-d1[1], d1[0]])
        bis = n0 + n1
        ln = np.linalg.norm(bis)
        if ln < 1e-6:
            out.append(p1 + n1 * t)
            continue
        bis /= ln
        cosh = max(0.3, float(bis @ n1))
        out.append(p1 + bis * t / cosh)
    return [tuple(p) for p in out]


# ------------------------------------------------------------------------------------------------ prvky: okna a otvory
def window(G, s, y0, w, h, kind='pointed', k=1.0, depth=0.6, splay=0.25, mullions=0, transoms=0, tracery=True,
           m_wall=None, m_frame='kamen_svetly', m_glass='sklo', hood=False):
    """Okno v rámci stěny. Stěnu s otvorem musí nakreslit volající (wall_with_openings s obrysem window_outline);
    tady ostění (zkosené dovnitř), sklo v hloubce depth, kamenné sloupky, příčle a kružba v hlavě oblouku.
    LOD1: jen tmavé sklo těsně před stěnou (bez otvoru ve zdi)."""
    rise = arch_height(w, kind, k)
    ys = y0 + h - rise
    if G.lod >= 1:
        o = arch_pts(w, ys, kind, k, n=2, y0=y0, s0=s)
        G.poly([(p[0], p[1], 0.06) for p in (o if area2(o) > 0 else o[::-1])], m_glass)
        return
    n_arc = 6 if w > 1.6 else 4
    o = arch_pts(w, ys, kind, k, n=n_arc, y0=y0, s0=s)
    inner = G.reveal(o, 0.0, -depth, m_frame, inset=splay)
    G.poly([(p[0], p[1], -depth) for p in inner], m_glass)
    wi = w - 2 * splay
    yt = y0 + splay
    fr = -depth + 0.02
    bw = min(0.22, 0.12 * wi + 0.05)
    # sloupky
    if mullions:
        for i in range(1, mullions + 1):
            sm = s - wi / 2 + wi * i / (mullions + 1)
            _bar(G, sm, yt, ys + (0.35 * rise if tracery else 0.0), bw, fr, fr + 0.18, m_frame)
    for j in range(1, transoms + 1):
        yy = yt + (ys - yt) * j / (transoms + 1)
        _hbar(G, s - wi / 2, s + wi / 2, yy, bw, fr, fr + 0.16, m_frame)
    if tracery and kind in ('pointed', 'ogee') and wi > 0.9:
        # kružba: kruh v hlavě oblouku + malé oblouky nad světlíky
        rr = min(wi * 0.27, (rise - splay) * 0.4)
        cy = ys + rise * 0.45
        ring = ngon((s, cy), rr, 8 if wi > 1.8 else 6, 90)
        ring_in = ngon((s, cy), rr * 0.62, len(ring), 90)
        _band(G, ring, ring_in, fr + 0.14, m_frame)
        lights = mullions + 1
        lw = wi / lights
        for i in range(lights):
            sc = s - wi / 2 + lw * (i + 0.5)
            a = arch_pts(lw, ys, 'pointed', 0.9, n=3, y0=ys - 0.01, s0=sc)[2:]
            a_in = [(sc + (p[0] - sc) * 0.7, ys + (p[1] - ys) * 0.75) for p in a]
            _band(G, a, a_in, fr + 0.12, m_frame, closed=False)
    if hood:   # okapnice nad oknem
        ho = arch_pts(w + 0.5, ys, kind, k, n=n_arc, y0=ys, s0=s)[2:]
        hi = arch_pts(w + 0.1, ys, kind, k, n=n_arc, y0=ys, s0=s)[2:]
        _band(G, ho, hi, 0.18, m_frame, closed=False, side=True)


def blind_window(G, s, y0, w, h, kind='pointed', k=1.0, mullions=1, m_frame='kamen_svetly', m_glass='sklo', frame=0.25):
    """Okno jako reliéf na celé stěně (bez otvoru): sklo těsně před lícem, kamenný rám a sloupky vystupují.
    Pro stěny, které nejdou rozříznout (štíty, kaple, nárožní plochy)."""
    rise = arch_height(w, kind, k)
    ys = y0 + h - rise
    o = arch_pts(w, ys, kind, k, n=2 if G.lod else 5, y0=y0, s0=s)
    G.poly([(p[0], p[1], 0.06) for p in o], m_glass)
    if G.lod >= 1:
        return
    oo = shrink_sy(o, -frame)
    _band(G, oo, o, 0.16, m_frame, side=True)
    for i in range(1, mullions + 1):
        sm = s - w / 2 + w * i / (mullions + 1)
        _bar(G, sm, y0, ys + rise * 0.3, 0.16, 0.06, 0.18, m_frame)


def window_outline(s, y0, w, h, kind='pointed', k=1.0):
    """Obrys otvoru pro wall_with_openings (stejný jako u window)."""
    rise = arch_height(w, kind, k)
    return arch_pts(w, y0 + h - rise, kind, k, n=6 if w > 1.6 else 4, y0=y0, s0=s)


def _bar(G, s, y0, y1, w, n0, n1, m):
    G.poly([(s - w / 2, y0, n1), (s + w / 2, y0, n1), (s + w / 2, y1, n1), (s - w / 2, y1, n1)], m)
    G.poly([(s + w / 2, y0, n1), (s + w / 2, y0, n0), (s + w / 2, y1, n0), (s + w / 2, y1, n1)], m)
    G.poly([(s - w / 2, y0, n0), (s - w / 2, y0, n1), (s - w / 2, y1, n1), (s - w / 2, y1, n0)], m)


def _hbar(G, s0, s1, y, w, n0, n1, m):
    G.poly([(s0, y - w / 2, n1), (s1, y - w / 2, n1), (s1, y + w / 2, n1), (s0, y + w / 2, n1)], m)
    G.poly([(s0, y + w / 2, n1), (s1, y + w / 2, n1), (s1, y + w / 2, n0), (s0, y + w / 2, n0)], m)


def _band(G, outer, inner, n, m, closed=True, side=False):
    """Plochý pás mezi dvěma lomenými čarami v rovině stěny (s, y) v hloubce n (kružby, okapnice, ciferníky)."""
    k = len(outer) if closed else len(outer) - 1
    for i in range(k):
        j = (i + 1) % len(outer)
        a, b, c, d = outer[i], outer[j], inner[j], inner[i]
        q = [(a[0], a[1], n), (b[0], b[1], n), (c[0], c[1], n), (d[0], d[1], n)]
        if area2([(p[0], p[1]) for p in q]) < 0:
            q = q[::-1]
        G.poly(q, m)
        if side:
            G.poly([(b[0], b[1], n), (a[0], a[1], n), (a[0], a[1], 0.0), (b[0], b[1], 0.0)], m)


def rect_window(G, s, y0, w, h, depth=0.25, m_glass='sklo', m_frame=None, sill=True, lintel=False, m_trim='stuk',
                frame_w=0.0):
    """Obdélníkové okno činžáku/paláce BEZ otvoru ve zdi: sklo mírně před stěnou + parapet, nadpraží, šambrána.
    (Levné: ~6–20 trojúhelníků.) depth: jak daleko před líc vystupuje šambrána."""
    if G.lod >= 1:
        G.poly([(s - w / 2, y0, 0.07), (s + w / 2, y0, 0.07), (s + w / 2, y0 + h, 0.07), (s - w / 2, y0 + h, 0.07)], m_glass)
        return
    G.poly([(s - w / 2, y0, 0.06), (s + w / 2, y0, 0.06), (s + w / 2, y0 + h, 0.06), (s - w / 2, y0 + h, 0.06)], m_glass)
    if frame_w > 0:
        o = rect(s - w / 2 - frame_w, y0 - frame_w, s + w / 2 + frame_w, y0 + h + frame_w)
        i = rect(s - w / 2, y0, s + w / 2, y0 + h)
        _band(G, o, i, 0.1, m_trim)
    if sill:   # parapet: jedna šikmá plocha (levné, čte se jako světlá linka pod oknem)
        G.poly([(s - w / 2 - 0.12, y0 - 0.18, depth), (s + w / 2 + 0.12, y0 - 0.18, depth), (s + w / 2 + 0.12, y0, 0.0),
                (s - w / 2 - 0.12, y0, 0.0)], m_trim)
    if lintel:
        wall_box(G, s - w / 2 - 0.2, s + w / 2 + 0.2, y0 + h + 0.05, y0 + h + 0.35, 0.0, depth * 0.8, m_trim)


def wall_box(G, s0, s1, y0, y1, n0, n1, m, top=True, bottom=True, ends=True):
    """Kvádr přiložený ke stěně (římsa, parapet, pilastr, lizéna) v rámci stěny: s0..s1, y0..y1, n0..n1."""
    G.poly([(s0, y0, n1), (s1, y0, n1), (s1, y1, n1), (s0, y1, n1)], m)
    if top:
        G.poly([(s0, y1, n1), (s1, y1, n1), (s1, y1, n0), (s0, y1, n0)], m)
    if bottom:
        G.poly([(s0, y0, n0), (s1, y0, n0), (s1, y0, n1), (s0, y0, n1)], m)
    if ends:
        G.poly([(s1, y0, n1), (s1, y0, n0), (s1, y1, n0), (s1, y1, n1)], m)
        G.poly([(s0, y0, n0), (s0, y0, n1), (s0, y1, n1), (s0, y1, n0)], m)


def arcade(G, s0, s1, n, y0, h, kind='pointed', k=0.8, pier=0.9, depth=3.0, m_wall='omitka', m_in='cerna',
           m_pier=None):
    """Podloubí / arkády v rámci stěny: n oblouků mezi s0 a s1 do výšky h. Kreslí i stěnu (s0..s1, y0..y0+h+1)
    s otvory a hluboké tmavé ostění (průchod). Vrací seznam obrysů otvorů."""
    w = (s1 - s0 - pier * (n + 1)) / n
    outs = []
    for i in range(n):
        sc = s0 + pier + w / 2 + i * (w + pier)
        outs.append(window_outline(sc, y0, w, h, kind, k))
    if G.lod >= 1:
        for o in outs:
            G.poly([(p[0], p[1], 0.06) for p in o], m_in)
        return outs
    for o in outs:
        G.reveal(o, 0.0, -depth, m_pier or m_wall)
        G.poly([(p[0], p[1], -depth) for p in o], m_in)
    return outs


def pilasters(G, s_list, y0, y1, w=0.6, d=0.18, m='stuk', cap=True):
    """Pilastry / lizény na stěně v místech s_list (s středů)."""
    if G.lod >= 1:
        return
    for s in s_list:
        wall_box(G, s - w / 2, s + w / 2, y0, y1, 0.0, d, m, bottom=False)
        if cap:
            wall_box(G, s - w / 2 - 0.1, s + w / 2 + 0.1, y1 - 0.35, y1, d, d + 0.12, m)


def column(G, c, r, y0, y1, m='piskovec', seg=10, base=True, capital=True):
    """Sloup (portiky, kolonády): dřík + patka + hlavice (v aktuálním rámci, c = (u, v))."""
    seg = seg if G.lod == 0 else 6
    G.lathe(c, [(r * 1.0, y0 + (0.3 if base else 0)), (r * 0.88, y1 - (0.4 if capital else 0))], m, seg=seg, cap=False)
    if base:
        G.box((c[0], y0, c[1]), (r * 2.6, 0.3, r * 2.6), m)
    if capital:
        G.box((c[0], y1 - 0.4, c[1]), (r * 2.5, 0.4, r * 2.5), m)


# ------------------------------------------------------------------------------------------------ prvky: římsy, štíty
def cornice(G, ring, y, h=0.6, d=0.5, m='kamen_svetly', steps=2):
    """Římsa kolem půdorysu (aktuální rámec, (u, v)): odstupňovaný pás do vzdálenosti d ven, výška h, horní hrana y."""
    r = ring_pos(ring)
    if G.lod >= 1:
        steps = 1
    for i in range(steps):
        t = d * (i + 1) / steps
        o = offset_ring(r, -t) or _grow(r, t)
        y0 = y - h + h * i / steps
        y1 = y - h + h * (i + 1) / steps
        G.prism(o, y0, y1, m, top=(i == steps - 1), bottom=True)


def _grow(r, t):
    c = np.mean(np.asarray(r), axis=0)
    out = []
    for p in r:
        d = np.asarray(p) - c
        L = np.linalg.norm(d) or 1.0
        out.append(tuple(np.asarray(p) + d / L * t))
    return out


def band_wall(G, L, y, h=0.4, d=0.25, m='kamen_svetly'):
    """Kordonová římsa na stěně v rámci stěny (celá délka L)."""
    wall_box(G, -0.0, L, y - h, y, 0.0, d, m)


def gable_profile(w, y0, rise, kind='tri', steps=4):
    """Obrys štítu (s, y) CCW nad úsečkou (0, y0)–(w, y0): 'tri', 'stepped' (stupňovitý), 'venetian' (benátský:
    voluty a půlkruhový závěr), 'curved' (barokní: konkávní křivka do nástavce)."""
    if kind == 'tri':
        Lp = [(0.0, y0), (w / 2, y0 + rise)]
    elif kind == 'stepped':
        sw = w / (2 * steps + 1)
        Lp = [(0.0, y0)]
        for i in range(steps):
            yi = y0 + rise * (i + 1) / (steps + 1)
            Lp += [(i * sw, yi), ((i + 1) * sw, yi)]
        Lp += [(steps * sw, y0 + rise)]
    elif kind == 'venetian':
        n = 5
        h1 = rise * 0.55
        w2 = w * 0.44
        x2 = (w - w2) / 2
        Lp = [(0.0, y0), (0.0, y0 + h1 * 0.3)]
        for i in range(1, n + 1):                     # voluta: čtvrtkruh dovnitř a nahoru
            a = math.pi / 2 * i / n
            Lp.append((x2 * (1 - math.cos(a)), y0 + h1 * 0.3 + h1 * 0.7 * math.sin(a)))
        yt = y0 + h1 + rise * 0.16
        Lp.append((x2, yt))
        R = w2 / 2
        for i in range(1, n * 2):                     # půlkruhový závěr, levá polovina
            a = math.pi - math.pi / 2 * i / (n * 2)
            Lp.append((w / 2 + R * math.cos(a), yt + (y0 + rise - yt) * math.sin(a)))
        Lp.append((w / 2, y0 + rise))
    else:   # curved
        n = 6
        x2 = w * 0.32
        Lp = [(0.0, y0), (0.0, y0 + rise * 0.12)]
        for i in range(1, n + 1):
            t = i / n
            Lp.append((x2 * math.sin(t * math.pi / 2), y0 + rise * (0.12 + 0.6 * (1 - math.cos(t * math.pi / 2)))))
        Lp += [(x2, y0 + rise * 0.86), (w / 2, y0 + rise)]
    mir = [(w - p[0], p[1]) for p in Lp]
    end_c = abs(Lp[-1][0] - w / 2) < 1e-6
    pts = [Lp[0]] + mir + (Lp[1:-1][::-1] if end_c else Lp[1:][::-1])
    out = []
    for p in pts:
        if not out or abs(out[-1][0] - p[0]) + abs(out[-1][1] - p[1]) > 1e-5:
            out.append(p)
    return out


def gable(G, w, y0, rise, n0=0.0, n1=0.6, m='kamen', kind='tri', steps=4, m_trim=None, pinnacles=False):
    """Štít jako deska v rámci stěny (s od 0 do w, nad y0, tloušťka n0..n1), obrys gable_profile; pinnacles = fiály
    na nárožích a vrcholu. Vrací obrys."""
    pts = gable_profile(w, y0, rise, kind if G.lod == 0 or kind == 'stepped' else 'tri', steps)
    G.extrude_profile(pts, n0, n1, m, mside=m_trim or m)
    if pinnacles and G.lod == 0:
        nc = (n0 + n1) / 2
        for s in (0.3, w - 0.3):
            pinnacle(G, (s, nc), 0.22, y0, 1.6, m_trim or m)
        pinnacle(G, (w / 2, nc), 0.25, y0 + rise - 0.2, 1.8, m_trim or m)
    return pts


def crockets(G, a, b, n, r, h, m):
    """Řada drobných fiál podél šikmé hrany štítu (a, b body (s, y) v rámci stěny, n = počet)."""
    if G.lod >= 1:
        return
    for i in range(1, n + 1):
        t = i / (n + 1)
        s, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        G.pyramid(ngon((s, 0.25), r, 4, 45), y - 0.2, (s, y + h, 0.25), m)


# ------------------------------------------------------------------------------------------------ prvky: gotika
def pinnacle(G, c, r, y0, h, m='kamen_svetly', m_tip=None, seg=4, finial=True):
    """Fiála: hranolek (40 %) + jehlan (60 %) + kytka; c = (u, v) v aktuálním rámci."""
    seg = seg if G.lod == 0 else 4
    ring = ngon(c, r, seg, 45 if seg == 4 else 0)
    ys = y0 + h * 0.4
    G.prism(ring, y0, ys, m, top=False)
    G.pyramid(ngon(c, r * 1.15, seg, 45 if seg == 4 else 0), ys, (c[0], y0 + h, c[1]), m_tip or m)
    if finial and G.lod == 0:
        G.prism(ngon(c, r * 1.2, seg, 45 if seg == 4 else 0), ys - 0.08, ys, m, top=True, bottom=True)


def buttress(G, s, w, d, y0, y1, steps=2, m='kamen', m_cap='kamen_svetly', pin_h=0.0, pin_m=None):
    """Opěrák v rámci stěny: střed s, šířka w, hloubka d (ven od stěny), od y0 do y1, odstupňovaný (steps) se
    šikmými stříškami; volitelně fiála nad ním (pin_h)."""
    h = (y1 - y0) / steps
    for i in range(steps):
        dd = d * (1 - 0.3 * i / max(1, steps))
        ya, yb = y0 + h * i, y0 + h * (i + 1) - (0.5 if G.lod == 0 else 0)
        wall_box(G, s - w / 2, s + w / 2, ya, yb, -0.2, dd, m, top=False, bottom=False)
        # šikmá stříška (odkap)
        dn = d * (1 - 0.3 * (i + 1) / max(1, steps)) if i < steps - 1 else 0.0
        yc = yb + (0.5 if G.lod == 0 else 0.3) + (0.6 if i == steps - 1 else 0.0)
        G.poly([(s - w / 2, yb, dd), (s + w / 2, yb, dd), (s + w / 2, yc, dn), (s - w / 2, yc, dn)], m_cap)
        G.poly([(s + w / 2, yb, dd), (s + w / 2, yb, -0.2), (s + w / 2, yc, -0.2), (s + w / 2, yc, dn)], m)
        G.poly([(s - w / 2, yb, -0.2), (s - w / 2, yb, dd), (s - w / 2, yc, dn), (s - w / 2, yc, -0.2)], m)
    if pin_h > 0:
        with G.at(Frame.make((s, 0, d * 0.35), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            pinnacle(G, (0, 0), min(w, d) * 0.32, y1 - 0.3, pin_h, pin_m or m_cap)


def spire(G, c, r, y0, y1, m='bridlice', seg=8, rot=22.5, ball=0.0, m_ball='zlato', cross=0.0, flare=0.0, bands=0,
          m_band='bridlice_svetla'):
    """Špičatá věž/helmice: n-boký jehlan z poloměru r (k vrcholu) ve výšce y0 do y1; flare = podsada (rozšíření dole
    o flare m na prvních 15 %), bands = počet světlejších pásů (krytina), ball = poloměr zlaté makovice, cross = výška
    kříže/hrotu nad ní."""
    seg = seg if G.lod == 0 else min(seg, 6)
    if flare > 0 and G.lod == 0:
        yf = y0 + (y1 - y0) * 0.12
        rf = r * (1 - 0.12)
        G.frustum(ngon(c, r + flare, seg, rot), y0, ngon(c, rf, seg, rot), yf, m, top=False)
        y0, r = yf, rf
    if bands and G.lod == 0:
        hs = [y0 + (y1 - y0) * f for f in np.linspace(0, 1, bands + 2)[:-1]]
        for i in range(len(hs)):
            ya = hs[i]
            yb = hs[i + 1] if i + 1 < len(hs) else y1
            ra = r * (y1 - ya) / (y1 - y0 + 1e-9) * (1 if i == 0 else 1)
            rb = r * (y1 - yb) / (y1 - y0 + 1e-9)
            mm = m_band if i % 2 == 1 else m
            if yb >= y1 - 1e-6:
                G.pyramid(ngon(c, ra, seg, rot), ya, (c[0], y1, c[1]), mm)
            else:
                G.frustum(ngon(c, ra, seg, rot), ya, ngon(c, rb, seg, rot), yb, mm, top=False)
    else:
        G.pyramid(ngon(c, r, seg, rot), y0, (c[0], y1, c[1]), m)
    yt = y1
    if ball > 0:
        G.sphere((c[0], yt - ball * 0.3 + ball, c[1]), ball, m_ball, seg=(8 if ball > 0.35 else 6) if G.lod == 0 else 4, rings=4 if G.lod == 0 and ball > 0.35 else 3)
        yt += ball * 1.7
    if cross > 0:
        if G.lod == 0:
            G.box((c[0], yt, c[1]), (0.12, cross, 0.12), m_ball)
            G.box((c[0], yt + cross * 0.6, c[1]), (cross * 0.5, 0.12, 0.12), m_ball)
        else:
            G.pyramid(ngon(c, 0.1, 4, 45), yt, (c[0], yt + cross, c[1]), m_ball)
        yt += cross
    return yt


def turret(G, c, r, y0, y_shaft, y_tip, seg=8, m='kamen', m_roof='bridlice', windows=2, corbel=0.8, ball=0.25,
           spike=0.6, m_win='cerna'):
    """Nárožní věžička: krakorec (obrácený kužel), n-boký dřík s úzkými okénky, špička se zlatou makovicí."""
    if G.lod >= 1:   # vzdálený model: jen hranolek a jehlan
        G.prism(ngon(c, r, 4, 45), y0, y_shaft, m, top=False)
        G.pyramid(ngon(c, r * 1.1, 4, 45), y_shaft, (c[0], y_tip, c[1]), m_roof)
        return y_tip
    if corbel > 0 and G.lod == 0:
        G.frustum(ngon(c, r * 0.35, seg, 22.5), y0 - corbel, ngon(c, r, seg, 22.5), y0, m, top=False)
    G.prism(ngon(c, r, seg, 22.5), y0, y_shaft, m, top=False, bottom=G.lod == 0 and corbel <= 0)
    if windows and G.lod == 0:
        ring = ngon(c, r + 0.02, seg, 22.5)
        hw = math.pi * r / seg * 0.45
        for i in range(0, seg, max(1, seg // windows)):
            p, q = np.asarray(ring[i]), np.asarray(ring[(i + 1) % seg])
            mid = (p + q) / 2
            d = (q - p) / (np.linalg.norm(q - p) or 1)
            ya, yb = y0 + (y_shaft - y0) * 0.3, y0 + (y_shaft - y0) * 0.85
            a = mid - d * hw
            b = mid + d * hw
            G.poly([(b[0], ya, b[1]), (a[0], ya, a[1]), (a[0], yb, a[1]), (b[0], yb, b[1])], m_win)
    G.prism(ngon(c, r * 1.12, seg, 22.5), y_shaft, y_shaft + 0.25, m, top=False, bottom=True)
    return spire(G, c, r * 1.12, y_shaft + 0.25, y_tip, m_roof, seg=seg, ball=ball, cross=spike)


def lucarne(G, s, y0, w, h, rise, d, m_roof='bridlice', m_front='bridlice_svetla', m_win='cerna'):
    """Vikýř na střeše (v rámci roviny střechy není nutný): v rámci stěny pod střechou s pohledem ven; s střed, y0
    spodek, w šířka, h výška čela do okapu, rise výška štítku, d hloubka do střechy (n záporné)."""
    if G.lod >= 1:
        return
    s0, s1 = s - w / 2, s + w / 2
    G.poly([(s0, y0, 0), (s1, y0, 0), (s1, y0 + h, 0), (s + 0, y0 + h + rise, 0), (s0, y0 + h, 0)], m_front)
    G.poly([(s - w * 0.25, y0 + h * 0.15, 0.03), (s + w * 0.25, y0 + h * 0.15, 0.03), (s + w * 0.25, y0 + h * 0.9, 0.03),
            (s - w * 0.25, y0 + h * 0.9, 0.03)], m_win)
    G.poly([(s1 + 0.1, y0 + h - 0.05, 0.1), (s1 + 0.1, y0 + h - 0.05, -d), (s, y0 + h + rise, -d), (s, y0 + h + rise, 0.1)], m_roof)
    G.poly([(s, y0 + h + rise, 0.1), (s, y0 + h + rise, -d), (s0 - 0.1, y0 + h - 0.05, -d), (s0 - 0.1, y0 + h - 0.05, 0.1)], m_roof)
    G.poly([(s1, y0, 0), (s1, y0, -d), (s1, y0 + h, -d), (s1, y0 + h, 0)], m_front)
    G.poly([(s0, y0, -d), (s0, y0, 0), (s0, y0 + h, 0), (s0, y0 + h, -d)], m_front)


def rose(G, s, y, r, n=12, m='kamen_svetly', m_glass='sklo', depth=0.4):
    """Rozeta / kruhové okno v rámci stěny (bez otvoru ve zdi: sklo + paprskovitá kružba na líci)."""
    seg = n if G.lod == 0 else 8
    G.poly([(p[0], p[1], 0.05) for p in ngon((s, y), r, seg)], m_glass)
    if G.lod >= 1:
        return
    _band(G, ngon((s, y), r * 1.12, seg), ngon((s, y), r * 0.92, seg), 0.18, m, side=True)
    _band(G, ngon((s, y), r * 0.3, seg), ngon((s, y), r * 0.18, seg), 0.16, m)
    for i in range(n):
        a = 2 * math.pi * i / n
        p = (s + math.cos(a) * r * 0.3, y + math.sin(a) * r * 0.3)
        q = (s + math.cos(a) * r * 0.92, y + math.sin(a) * r * 0.92)
        dv = np.array([-(q[1] - p[1]), q[0] - p[0]])
        dv = dv / (np.linalg.norm(dv) or 1) * 0.08
        G.poly([(p[0] - dv[0], p[1] - dv[1], 0.15), (q[0] - dv[0], q[1] - dv[1], 0.15), (q[0] + dv[0], q[1] + dv[1], 0.15),
                (p[0] + dv[0], p[1] + dv[1], 0.15)], m)


def dial(G, s, y, r, m_face='ciselnik', m_ring='zlato', m_hand='zlato', marks=12, t=(10, 10)):
    """Ciferník (hodiny, orloj) v rámci stěny: kotouč, zlatý obvod, značky hodin, ručičky (t = (h, min))."""
    seg = 16 if G.lod == 0 else 8
    G.poly([(p[0], p[1], 0.12) for p in ngon((s, y), r, seg)], m_face)
    if G.lod >= 1:
        return
    _band(G, ngon((s, y), r * 1.08, seg), ngon((s, y), r * 0.96, seg), 0.16, m_ring, side=True)
    for i in range(marks):
        a = 2 * math.pi * i / marks
        c = (s + math.cos(a) * r * 0.85, y + math.sin(a) * r * 0.85)
        G.poly([(p[0], p[1], 0.14) for p in ngon(c, r * 0.06, 4, math.degrees(a) + 45)], m_ring)
    for ang, L, wd in ((math.pi / 2 - 2 * math.pi * (t[0] % 12) / 12, 0.55, 0.06), (math.pi / 2 - 2 * math.pi * t[1] / 60, 0.8, 0.04)):
        e = np.array([math.cos(ang), math.sin(ang)])
        nrm = np.array([-e[1], e[0]]) * wd * r
        a0 = np.array([s, y])
        b0 = a0 + e * L * r
        G.poly([(*(a0 - nrm), 0.16), (*(b0 - nrm * 0.3), 0.16), (*(b0 + nrm * 0.3), 0.16), (*(a0 + nrm), 0.16)], m_hand)


def statue(G, c, y0, h, m='zlato', halo=0.0, arms=True, facing=(0, 1)):
    """Zjednodušená stojící socha (Madona, světec): podstavec, roucho (kužel), ramena, hlava, svatozář.
    c = (u, v), facing = směr pohledu (u, v)."""
    seg = 8 if G.lod == 0 else 5
    G.box((c[0], y0, c[1]), (h * 0.35, h * 0.08, h * 0.35), m)
    y1 = y0 + h * 0.08
    G.lathe(c, [(h * 0.17, y1), (h * 0.12, y1 + h * 0.45), (h * 0.11, y1 + h * 0.66), (h * 0.075, y1 + h * 0.74)], m,
            seg=seg, cap=True)
    G.sphere((c[0], y1 + h * 0.82, c[1]), h * 0.075, m, seg=seg, rings=4 if G.lod == 0 else 3)
    f = np.asarray(facing, float)
    f /= np.linalg.norm(f) or 1
    if arms and G.lod == 0:   # ruce před tělem (dítě / sepjaté)
        G.box((c[0] + f[0] * h * 0.12, y1 + h * 0.5, c[1] + f[1] * h * 0.12), (h * 0.12, h * 0.12, h * 0.12), m)
    if halo > 0:
        hc = (c[0] - f[0] * h * 0.06, y1 + h * 0.85, c[1] - f[1] * h * 0.06)
        side = np.array([-f[1], f[0]])
        pts = []
        for i in range(12 if G.lod == 0 else 6):
            a = 2 * math.pi * i / (12 if G.lod == 0 else 6)
            q = np.array([hc[0], hc[1], hc[2]]) + halo * (math.cos(a) * np.array([side[0], 0, side[1]]) + math.sin(a) * np.array([0, 1, 0]))
            pts.append(tuple(q))
        G.poly(pts, m)
        G.poly(pts[::-1], m)
        if G.lod == 0:   # paprsky (hvězdy)
            for i in range(12):
                a = 2 * math.pi * i / 12
                d = math.cos(a) * np.array([side[0], 0, side[1]]) + math.sin(a) * np.array([0, 1, 0])
                p = np.array(hc) + d * halo * 1.35
                G.sphere(tuple(p), halo * 0.09, m, seg=4, rings=2)


# ------------------------------------------------------------------------------------------------ střechy
def _slope(G, side, u_a, u_b, v_a, v_b, y_a, y_b, n, m, sub, step, ua_fn=None, ub_fn=None):
    """Šikmá plocha střechy z okapu (v_a, y_a) k hřebeni (v_b, y_b) v n řadách krytiny se schůdky step (reliéf
    tašek/břidlice). side 0 = plocha hledí k −v, 1 = k +v. ua_fn/ub_fn(t) = u začátku/konce řady (valby)."""
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        va, vb = v_a + (v_b - v_a) * t0, v_a + (v_b - v_a) * t1
        ya, yb = y_a + (y_b - y_a) * t0, y_a + (y_b - y_a) * t1
        a0, a1 = (ua_fn(t0), ub_fn(t0)) if ua_fn else (u_a, u_b)
        b0, b1 = (ua_fn(t1), ub_fn(t1)) if ua_fn else (u_a, u_b)
        off = step if n > 1 else 0.0
        if n > 1:   # řady krytiny: jemně střídavý odstín (čitelná struktura i z dálky)
            mk = m[0] if isinstance(m, tuple) else m
            base = m[1] if isinstance(m, tuple) else 1.0
            mm = (mk, base * (1.0 + 0.055 * math.sin(i * 2.4 + 0.7) - (0.04 if i % 2 else 0.0)))
        else:
            mm = m
        if side == 0:
            G.quad((a1, ya - off, va), (a0, ya - off, va), (b0, yb, vb), (b1, yb, vb), mm, sub)
            if off:
                G.quad((a1, ya - off, va), (a0, ya - off, va), (a0, ya, va), (a1, ya, va), mm, sub)
        else:
            G.quad((a0, ya - off, va), (a1, ya - off, va), (b1, yb, vb), (b0, yb, vb), mm, sub)
            if off:
                G.quad((a0, ya - off, va), (a1, ya - off, va), (a1, ya, va), (a0, ya, va), mm, sub)


def roof_gable(G, u0, u1, v0, v1, y_eave, y_ridge, m='bridlice', overhang=0.4, courses=0, sub=5.0, hip0=0.0, hip1=0.0,
               m_ridge=None, m_gable=None, step=0.0):
    """Sedlová střecha nad obdélníkem u0..u1 × v0..v1 aktuálního rámce, hřeben podél u ve výšce y_ridge, okap y_eave
    na v0 a v1; hip0/hip1 > 0 = valba na začátku/konci (o kolik je hřeben kratší). courses = řady krytiny (reliéf),
    m_gable = materiál štítových trojúhelníků na koncích bez valby (None = nekreslit, štít dělá volající)."""
    vc = (v0 + v1) / 2
    half = max(0.1, (v1 - v0) / 2)
    a0, a1 = v0 - overhang, v1 + overhang
    ye = y_eave - overhang * (y_ridge - y_eave) / half
    ue0, ue1 = u0 - overhang, u1 + overhang
    ur0, ur1 = u0 + hip0, u1 - hip1
    n = max(1, courses if G.lod == 0 else 1)
    fa = (lambda t: ue0 + (ur0 - ue0) * t) if hip0 else (lambda t: ue0)
    fb = (lambda t: ue1 + (ur1 - ue1) * t) if hip1 else (lambda t: ue1)
    _slope(G, 0, ue0, ue1, a0, vc, ye, y_ridge, n, m, sub, step, fa, fb)
    _slope(G, 1, ue0, ue1, a1, vc, ye, y_ridge, n, m, sub, step, fa, fb)
    if hip0:
        G.tri((ue0, ye, a0), (ue0, ye, a1), (ur0, y_ridge, vc), m)
    elif m_gable:
        G.tri((u0, y_eave, v0), (u0, y_eave, v1), (u0, y_ridge, vc), m_gable)
    if hip1:
        G.tri((ue1, ye, a1), (ue1, ye, a0), (ur1, y_ridge, vc), m)
    elif m_gable:
        G.tri((u1, y_eave, v1), (u1, y_eave, v0), (u1, y_ridge, vc), m_gable)
    if m_ridge and G.lod == 0:
        G.box(((ur0 + ur1) / 2, y_ridge - 0.12, vc), (ur1 - ur0 + 0.3, 0.3, 0.3), m_ridge)


def roof_shed(G, u0, u1, v_low, v_high, y_low, y_high, m='bridlice', overhang=0.3, sub=5.0, courses=0, step=0.0):
    """Pultová střecha (boční lodě, přístavky): okap v_low (y_low), horní hrana v_high (y_high), délka u0..u1."""
    sgn = 1 if v_high > v_low else -1
    vl = v_low - sgn * overhang
    yl = y_low - overhang * (y_high - y_low) / max(0.1, abs(v_high - v_low))
    n = max(1, courses if G.lod == 0 else 1)
    _slope(G, 0 if sgn > 0 else 1, u0, u1, vl, v_high, yl, y_high, n, m, sub, step)


def roof_ring(G, ring, y_eave, rise, m='tasky', inset=4.0, mtop=None, overhang=0.3):
    """Valbová střecha nad libovolným půdorysem: šikmý pás od okapu (prstenec posunutý ven o overhang) k prstenci
    posunutému dovnitř o inset (zmenší se, když se prstenec zkříží), nahoře plochá část. Pro bloky činžáků."""
    r = ring_pos(ring)
    out = offset_ring(r, -overhang) or r
    t = inset
    inner = None
    while t >= 0.8:
        inner = offset_ring(r, t)
        if inner is not None:
            break
        t *= 0.7
    if inner is None:
        G.prism(out, y_eave - 0.3, y_eave + 0.5, m, top=True)
        return
    ye = y_eave - overhang * rise / max(t, 0.1)
    G.frustum(out, ye, inner, y_eave + rise, m, mtop=mtop or m, top=True)


def roof_cone(G, c, r, y0, y1, seg=12, m='bridlice', rot=0.0):
    """Kuželová / jehlanová střecha (apsidy, věžičky)."""
    G.pyramid(ngon(c, r, seg, rot), y0, (c[0], y1, c[1]), m)


def dome(G, c, r, y0, h=None, m='med', seg=16, rings=5, lantern=None, m_lantern='med', drum=0.0, m_drum='piskovec',
         drum_windows=0):
    """Kopule (polokoule nebo zploštělá h) na tamburu výšky drum; lantern = (r, h) lucerna se špičkou a koulí."""
    seg = seg if G.lod == 0 else max(8, seg // 2)
    rings = rings if G.lod == 0 else 3
    h = h if h is not None else r
    y = y0
    if drum > 0:
        G.prism(ngon(c, r * 1.02, seg), y, y + drum, m_drum, top=False)
        if drum_windows and G.lod == 0:
            ring = ngon(c, r * 1.03, seg)
            for i in range(0, seg, max(1, seg // drum_windows)):
                p, q = np.asarray(ring[i]), np.asarray(ring[(i + 1) % seg])
                mid = (p + q) / 2
                d = (q - p) / (np.linalg.norm(q - p) or 1)
                hw = np.linalg.norm(q - p) * 0.25
                a, b = mid - d * hw, mid + d * hw
                G.poly([(b[0], y + drum * 0.2, b[1]), (a[0], y + drum * 0.2, a[1]), (a[0], y + drum * 0.8, a[1]),
                        (b[0], y + drum * 0.8, b[1])], 'sklo')
        y += drum
    prof = [(r * math.cos(math.pi / 2 * j / rings), y + h * math.sin(math.pi / 2 * j / rings)) for j in range(rings + 1)]
    if lantern:
        lr, lh = lantern
        prof = [p for p in prof if p[0] > lr] + [(lr, y + h * math.sqrt(max(0, 1 - (lr / r) ** 2)))]
        G.lathe(c, prof, m, seg=seg, cap=True)
        yl = prof[-1][1]
        G.prism(ngon(c, lr, 8), yl, yl + lh * 0.6, m_drum, top=False)
        G.lathe(c, [(lr * 1.15, yl + lh * 0.6), (lr * 0.6, yl + lh * 0.85), (0.0, yl + lh)], m_lantern, seg=8)
        G.sphere((c[0], yl + lh + 0.3, c[1]), 0.3, 'zlato', seg=6, rings=3)
        return yl + lh + 0.6
    G.lathe(c, prof, m, seg=seg, cap=False)
    return y + h


def onion(G, c, r, y0, h, m='med', seg=12, ball=0.3):
    """Cibulová báň (baroko)."""
    prof = [(r * 0.7, y0), (r, y0 + h * 0.25), (r * 0.95, y0 + h * 0.45), (r * 0.5, y0 + h * 0.65), (r * 0.18, y0 + h * 0.8),
            (r * 0.12, y0 + h * 0.9), (0.0, y0 + h)]
    G.lathe(c, prof, m, seg=seg if G.lod == 0 else 6)
    if ball:
        G.sphere((c[0], y0 + h + ball, c[1]), ball, 'zlato', seg=6, rings=3)


# ------------------------------------------------------------------------------------------------ moderní stavby
def glass_facade(G, L, y0, y1, m_glass='sklo_modre', m_mullion='ocel_svetla', bay=1.5, floor=3.6, depth=0.12):
    """Skleněná fasáda v rámci stěny: sklo + svislé sloupky po bay a vodorovné pásy po floor (ocel)."""
    G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), m_glass, sub=6.0)
    if G.lod >= 1:
        return
    n = max(1, int(L / bay))
    for i in range(1, n):
        s = L * i / n
        G.poly([(s - 0.05, y0, depth), (s + 0.05, y0, depth), (s + 0.05, y1, depth), (s - 0.05, y1, depth)], m_mullion)
    y = y0 + floor
    while y < y1 - 0.5:
        wall_box(G, 0, L, y - 0.25, y, 0.0, depth, m_mullion, ends=False)
        y += floor


def ribbon_windows(G, L, y0, floors, floor_h, m_wall='beton', m_glass='sklo', band=0.45):
    """Pásová okna (funkcionalismus, panelové a kancelářské domy): tmavé pásy oken po patrech přes celou délku."""
    for f in range(floors):
        ya = y0 + f * floor_h + floor_h * 0.3
        yb = ya + floor_h * band
        G.poly([(0.1, ya, 0.05), (L - 0.1, ya, 0.05), (L - 0.1, yb, 0.05), (0.1, yb, 0.05)], m_glass)


def truss(G, a, b, h, n, r=0.12, m='ocel'):
    """Příhradový nosník mezi body a, b (3D) s výškou h (nahoru), n polí: horní a dolní pás + diagonály."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    up = np.array([0, h, 0])
    G.rod(a, b, r, m)
    G.rod(a + up, b + up, r, m)
    if G.lod >= 1:
        return
    for i in range(n + 1):
        p = a + (b - a) * i / n
        G.rod(p, p + up, r * 0.7, m)
        if i < n:
            q = a + (b - a) * (i + 1) / n
            G.rod(p if i % 2 == 0 else p + up, q + up if i % 2 == 0 else q, r * 0.7, m)


def facade_grid(G, L, y0, floors, floor_h, win_w=1.2, win_h=1.6, spacing=3.2, m_glass='sklo', margin=1.2, sill=True,
                m_trim='stuk', ground=None):
    """Řady obdélníkových oken na stěně délky L (činžáky, paláce): po patrech od y0, rozestup spacing.
    ground = výška přízemí s výlohami/bez oken (None = přízemí jako ostatní patra)."""
    n = int((L - 2 * margin) / spacing) + 1
    if n < 1 or L < win_w + 0.6:
        return
    s0 = (L - (n - 1) * spacing) / 2
    for f in range(floors):
        yb = y0 + f * floor_h + (floor_h - win_h) * 0.45
        if ground is not None and f == 0:
            continue
        for i in range(n):
            rect_window(G, s0 + i * spacing, yb, win_w, win_h, depth=0.18, m_glass=m_glass, sill=sill, m_trim=m_trim)


# ------------------------------------------------------------------------------------------------ generické budovy
def inside_pt(a, b, d=0.5):
    """Bod uvnitř budovy u hrany a → b prstence s kladnou plochou (ring_pos): vnitřek je vlevo od směru (u, v)."""
    du, dv = b[0] - a[0], b[1] - a[1]
    L = math.hypot(du, dv) or 1.0
    return ((a[0] + b[0]) / 2 - dv / L * d, (a[1] + b[1]) / 2 + du / L * d)


def outline_walls(G, ring, y0, y1, m, sub=4.0, skip=None):
    """Svislé stěny po obvodu prstence; vrací seznam (a, b, L, inside) hran pro další výzdobu (G.wall(a, b, …))."""
    rp = ring_pos(ring)
    out = []
    for i in range(len(rp)):
        a, b = rp[i], rp[(i + 1) % len(rp)]
        if skip and skip(a, b):
            continue
        G.quad((b[0], y0, b[1]), (a[0], y0, a[1]), (a[0], y1, a[1]), (b[0], y1, b[1]), m, sub)
        out.append((a, b, math.hypot(b[0] - a[0], b[1] - a[1]), inside_pt(a, b)))
    return out


def house_block(G, ring, y0, eave, ridge, m_wall='omitka', m_roof='tasky', floors=None, win=True, cornice_m='stuk',
                roof_inset=None, sub=6.0, m_trim='stuk', skip=None, simplify=0.3, win_skip=None, spacing=3.2):
    """Měšťanský dům / blok nad libovolným půdorysem (u, v): stěny do eave, římsa, okna po patrech na každé hraně
    delší než 4 m, valbová střecha do ridge (roof_ring). floors = počet pater (výchozí podle výšky / 3,4 m).
    skip(a, b) -> True = hranu a → b vynechat (stěnu s vlastní fasádou kreslí volající)."""
    r = simplify_ring(ring, simplify) if simplify else ring_pos(ring)
    rp0 = ring_pos(r)
    for i in range(len(rp0)):
        a, b = rp0[i], rp0[(i + 1) % len(rp0)]
        if skip and skip(a, b):
            continue
        G.quad((b[0], y0, b[1]), (a[0], y0, a[1]), (a[0], eave, a[1]), (b[0], eave, b[1]), m_wall, sub)
    if G.lod == 0:
        cornice(G, r, eave + 0.05, 0.45, 0.35, cornice_m, steps=1)
    rise = max(0.5, ridge - eave)
    roof_ring(G, r, eave, rise, m_roof, inset=roof_inset or min(6.0, rise * 1.1))
    if not win or G.lod >= 1:
        return
    nf = floors or max(1, int((eave - y0 - 1.0) / 3.4))
    fh = (eave - y0 - 0.8) / nf
    rp = ring_pos(r)
    for i in range(len(rp)):
        a, b = rp[i], rp[(i + 1) % len(rp)]
        L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
        if L < 4.0 or (skip and skip(a, b)) or (win_skip and win_skip(a, b)):
            continue
        with G.wall(a, b, 0.0, inside=inside_pt(a, b)):
            facade_grid(G, L, y0 + 0.4, nf, fh, win_w=1.15, win_h=min(1.9, fh * 0.55), spacing=spacing, m_trim=m_trim)


# ------------------------------------------------------------------------------------------------ manifest a umístění
def place(man_entry):
    """Údaje pro umístění ze záznamu manifestu: dict(origin, bbox (lo, hi) lokální, top, height, foot)."""
    lo, hi = man_entry['bbox_local']
    return {'origin': man_entry['origin'], 'lo': lo, 'hi': hi, 'top': man_entry['top'] - man_entry['origin'][1],
            'height': man_entry['height'], 'foot': man_entry['foot_dmr'] - man_entry['origin'][1]}


def stats(G):
    """Počet trojúhelníků po dílech (odhad z mnohoúhelníků)."""
    out = {}
    for k, polys in G.parts.items():
        out[k] = int(sum(len(p) - 2 for p, _m in polys))
    return out
