"""Vzhled dominant: pravidla materiálů (barvy, lesk), zjemnění sítě pro zapečené zastínění a samotné zastínění.

Zdroje (IPR i OSM) nemají materiály, takže se barva a lesk určují pravidly podle geometrie trojúhelníku:
sklon (střecha / stěna / plochá střecha), výška nad patou modelu (hf = 0..1), vzdálenost od referenčního bodu
dominanty (dr, m; odliší hlavní stavbu od sousedních domů). Pravidla jsou v RULES (id -> funkce F -> (rgb, spec)).
`spec` 0..1 (lesk: sklo ~0,7, patina mědi ~0,35) se do GLB ukládá do alfy COLOR_0 jako 255 - spec * 255
(stará data mají alfu 255 = matné); hra z ní dělá jemný odlesk (js/35).

Zapečené zastínění (AO) se počítá ve vrcholech výsledné sítě: pro ~64 směrů polokoule se síť vyrasterizuje do hloubkové
mapy (PIL, malířův algoritmus s id trojúhelníku) a vrchol (posunutý o 0,25 m po normále) je v daném směru zakrytý,
když je v jeho pixelu nad ním jiný trojúhelník. AO = vážený (cos) podíl nezakrytých směrů. Spolu s ním se do barev
vrcholů přidá hladký šum (zvětrání, nestejnoměrnost kamene a krytiny) a výškový přechod (odraz oblohy na skle).
Žádné náhodné číslo: šum je funkcí polohy.
"""
import math

import numpy as np

from pipeline.build import landmarks_geom as G

SRGB_LIN = np.array([((v / 255.0) / 12.92 if v / 255.0 <= 0.04045 else ((v / 255.0 + 0.055) / 1.055) ** 2.4)
                     for v in range(256)])


def to_lin(c):
    return SRGB_LIN[np.asarray(c, np.uint8)]


def to_srgb(lin):
    lin = np.clip(lin, 0.0, 1.0)
    s = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return np.round(np.clip(s, 0, 1) * 255).astype(np.uint8)


# ------------------------------------------------------------------------------------------ pravidla materiálů

def features(tri, ref):
    n = G.face_normals(tri)
    c = tri.mean(1)
    ymin, ymax = float(tri[:, :, 1].min()), float(tri[:, :, 1].max())
    H_ = max(ymax - ymin, 1.0)
    ny = n[:, 1]
    return dict(n=n, c=c, ny=ny, h=c[:, 1] - ymin, hf=(c[:, 1] - ymin) / H_, H=H_,
                dr=np.hypot(c[:, 0] - ref[0], c[:, 2] - ref[1]),
                roof=ny > 0.35, flat=ny > 0.85, steep=(ny > 0.35) & (ny <= 0.85), wall=ny <= 0.35)


class Paint:
    """Skládání barev a lesku maskami (pozdější přepíše dřívější)."""

    def __init__(self, n, base=(200, 200, 200)):
        self.c = np.tile(np.array(base, np.uint8), (n, 1))
        self.s = np.zeros(n)

    def set(self, m, rgb, spec=None):
        self.c[m] = rgb
        if spec is not None:
            self.s[m] = spec
        return self


def r_hrad(F):   # areál z IPR: omítka a pálená krytina (katedrála je zvlášť, hrad_katedrala)
    p = Paint(len(F['ny']))
    p.set(F['wall'], (228, 218, 188))
    p.set(F['steep'], (150, 84, 64))
    p.set(F['flat'], (140, 128, 116))
    p.set(F['flat'] & (F['hf'] < 0.12), (150, 138, 124))
    return p


def r_katedrala(F):   # pískovec, patinovaná střecha lodi, tmavé vížky a helmice věží
    p = Paint(len(F['ny']))
    p.set(F['wall'], (178, 168, 148))
    p.set(F['roof'], (104, 122, 112), 0.3)
    p.set(F['flat'], (150, 146, 134))
    p.set(F['hf'] > 0.62, (66, 76, 74), 0.3)         # špice a helmice (strmé stěny, proto bez ohledu na sklon)
    p.set((F['hf'] > 0.62) & (F['hf'] < 0.75) & F['wall'] & (np.abs(F['ny']) < 0.06), (170, 160, 140))   # dřík věže pod helmicí
    return p


def r_karluv_most(F):   # pískovec, dlažba mostovky, břidlicové střechy věží
    p = Paint(len(F['ny']))
    p.set(F['wall'], (164, 146, 116))
    p.set(F['flat'], (150, 140, 124))
    p.set(F['flat'] & (F['hf'] < 0.4), (122, 114, 102))
    p.set(F['steep'], (66, 66, 68), 0.12)
    return p


def r_tyn(F):   # opukový/pískovcový chrám s tmavou břidlicí, před ním domy s pálenou krytinou
    p = Paint(len(F['ny']))
    low = F['hf'] < 0.25
    p.set(F['wall'], (180, 166, 140))
    p.set(F['roof'], (56, 56, 62), 0.15)
    p.set(F['hf'] > 0.66, (50, 50, 54), 0.15)       # štíhlé špice věží (stěny strmější než 70°, proto bez ohledu na sklon)
    p.set(low & F['wall'], (214, 198, 168))
    p.set(low & F['steep'], (150, 84, 64))
    p.set(low & F['flat'], (146, 82, 62))
    return p


def r_radnice(F):   # věž z pískovce s patinovanou střechou, sousední domy s omítkou a taškami
    p = Paint(len(F['ny']))
    main = F['dr'] < 22
    p.set(F['wall'], (222, 200, 162))
    p.set(F['steep'], (150, 84, 64))
    p.set(F['flat'], (136, 124, 110))
    p.set(main & F['wall'], (206, 190, 156))
    p.set(main & F['roof'], (98, 128, 114), 0.3)
    p.set(main & (F['hf'] > 0.7), (98, 128, 114), 0.3)    # věžičky a střecha věže
    return p


def r_muzeum(F):   # historická budova: světlý kámen, měděná kopule a střechy; nová budova: tmavší beton a sklo
    p = Paint(len(F['ny']))
    hist = F['dr'] < 90
    p.set(hist & F['wall'], (212, 196, 164))
    p.set(hist & F['wall'] & (F['hf'] < 0.12), (186, 170, 142))
    p.set(hist & F['roof'], (118, 150, 134), 0.35)
    p.set(hist & F['steep'] & (F['hf'] > 0.62), (96, 138, 120), 0.4)
    p.set(~hist & F['wall'], (138, 142, 148), 0.4)
    p.set(~hist & F['roof'], (118, 122, 124))
    return p


def r_vitkov(F):   # světlá žulová stavba
    p = Paint(len(F['ny']))
    p.set(F['wall'], (214, 212, 204))
    p.set(F['roof'], (192, 190, 184))
    p.set(F['wall'] & (F['hf'] < 0.1), (176, 172, 164))
    return p


def r_vysilac(F):   # betonový dřík, kabiny a stožár světle šedé až stříbrné
    p = Paint(len(F['ny']))
    p.set(F['wall'], (182, 184, 186))
    p.set(F['roof'], (170, 174, 178))
    pods = (F['hf'] > 0.28) & (F['hf'] < 0.68)
    p.set(pods & F['wall'], (214, 218, 222), 0.5)
    p.set(pods & F['roof'], (196, 200, 204), 0.5)
    p.set(F['hf'] >= 0.68, (208, 210, 212))
    return p


def r_vysehrad(F):   # novogotická bazilika: světlý kámen, tmavá břidlice
    p = Paint(len(F['ny']))
    p.set(F['wall'], (190, 180, 158))
    p.set(F['roof'], (72, 76, 82), 0.15)
    p.set(F['hf'] > 0.62, (66, 80, 78), 0.2)        # helmice věží (tmavé, zelenavé)
    return p


def r_nuselsky(F):   # beton
    p = Paint(len(F['ny']))
    p.set(F['wall'], (172, 170, 164))
    p.set(F['roof'], (146, 146, 142))
    return p


def r_kongres(F):   # beton, štěrková střecha
    p = Paint(len(F['ny']))
    p.set(F['wall'], (178, 176, 170))
    p.set(F['roof'], (122, 124, 124))
    return p


def r_city_tower(F):   # modrozelené sklo, betonový sokl
    p = Paint(len(F['ny']))
    p.set(F['wall'], (122, 160, 192), 0.8)
    p.set(F['roof'], (140, 146, 152))
    p.set(F['wall'] & (F['hf'] < 0.08), (150, 152, 150))
    return p


def r_city_empiria(F):   # tmavší modrošedé sklo
    p = Paint(len(F['ny']))
    p.set(F['wall'], (130, 150, 176), 0.7)
    p.set(F['roof'], (148, 152, 156))
    p.set(F['wall'] & (F['hf'] < 0.06), (150, 152, 150))
    return p


RULES = {'hrad': r_hrad, 'hrad_katedrala': r_katedrala, 'karluv_most': r_karluv_most, 'tyn': r_tyn, 'radnice': r_radnice, 'narodni_muzeum': r_muzeum,
         'vitkov': r_vitkov, 'zizkov_vysilac': r_vysilac, 'vysehrad': r_vysehrad, 'nuselsky_most': r_nuselsky,
         'kongresove_centrum': r_kongres, 'city_tower': r_city_tower, 'city_empiria': r_city_empiria}
# výškový přechod (odraz oblohy: nahoře světlejší) a síla šumu podle dominanty
GRAD = {'city_tower': 0.22, 'city_empiria': 0.18, 'zizkov_vysilac': 0.08}
NOISE = {'city_tower': 0.03, 'city_empiria': 0.03, 'nuselsky_most': 0.05, 'kongresove_centrum': 0.05}
NOISE_DEF = 0.11
# mosty nestojí na zemi: AO i ze směrů pod horizont
NO_GROUND = {'karluv_most', 'nuselsky_most'}


def style(d, tri, col, ref):
    """Barvy a lesk trojúhelníků podle pravidel dominanty; bez pravidla zůstanou barvy ze zdroje. Vrací (col (N,3) u8, spec (N,))."""
    r = RULES.get(d['id'])
    if r is None or not len(tri):
        return col, np.zeros(len(tri))
    p = r(features(tri, ref))
    return p.c, p.s


# ------------------------------------------------------------------------------------------ zjemnění sítě

def _split(tri, col, L):
    """Jedno kolo: hrany delší než L se půlí (rozhodnutí závisí jen na hraně, takže sousedé sedí bez T spojů)."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    e = np.stack([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)], 1)
    s = e > L
    cnt = s.sum(1)
    if not cnt.any():
        return tri, col, False
    out, oc = [tri[cnt == 0]], [col[cnt == 0]]
    N = len(tri)
    ar = np.arange(N)[:, None]
    # rotace: 1 dělená hrana -> hrana 0, 2 dělené -> hrany 0 a 1 (nedělená je hrana 2)
    rot = np.zeros(N, int)
    rot[cnt == 1] = np.argmax(s[cnt == 1], 1)
    rot[cnt == 2] = (np.argmin(s[cnt == 2], 1) + 1) % 3
    V = tri[ar, (np.arange(3)[None] + rot[:, None]) % 3]
    A, B, C = V[:, 0], V[:, 1], V[:, 2]
    m1 = cnt == 1
    M = (A + B) / 2
    out += [np.stack([A, M, C], 1)[m1], np.stack([M, B, C], 1)[m1]]
    oc += [col[m1], col[m1]]
    m2 = cnt == 2
    M1, M2 = (A + B) / 2, (B + C) / 2
    out += [np.stack([M1, B, M2], 1)[m2], np.stack([A, M1, M2], 1)[m2], np.stack([A, M2, C], 1)[m2]]
    oc += [col[m2]] * 3
    m3 = cnt == 3
    M1, M2, M3 = (A + B) / 2, (B + C) / 2, (C + A) / 2
    out += [np.stack([A, M1, M3], 1)[m3], np.stack([M1, B, M2], 1)[m3], np.stack([M3, M2, C], 1)[m3],
            np.stack([M1, M2, M3], 1)[m3]]
    oc += [col[m3]] * 4
    return np.concatenate(out), np.concatenate(oc), True


def subdivide(tri, col, budget):
    """Půlí dlouhé hrany (nejmenší práh L z řady, při kterém se síť vejde do rozpočtu), aby barvy ve vrcholech
    (zastínění) měly rozlišení i na velkých plochách. Geometrie se nemění (jen se přidávají body na hranách)."""
    best = (tri, col)
    for L in (40.0, 28.0, 20.0, 14.0, 10.0, 7.0, 5.0, 3.5, 2.5):
        t, c = tri, col
        for _ in range(8):
            t, c, ch = _split(t, c, L)
            if not ch:
                break
            if len(t) > budget:
                break
        if len(t) > budget:
            break
        best = (t, c)
    return best


# ------------------------------------------------------------------------------------------ zastínění

def _dirs(n, ground):
    i = np.arange(n) + 0.5
    y = i / n if ground else 2 * i / n - 1
    if ground:
        y = 0.04 + 0.96 * y
    r = np.sqrt(np.maximum(1 - y * y, 0))
    phi = i * math.pi * (3 - math.sqrt(5))
    return np.stack([r * np.cos(phi), y, r * np.sin(phi)], 1)


def ao_vertices(P, N, occ, ground=True, ndirs=64, maxpix=2048, off=0.25, bias=0.35):
    """Zastínění ve vrcholech P (V,3) s normálami N: podíl (cos-vážený) směrů, ze kterých na vrchol vidí obloha.
    occ (M,3,3) = zakrývající síť (stejné souřadnice jako P). Vrací (V,) 0..1 (1 = otevřený)."""
    from PIL import Image, ImageDraw
    Q = P + N * off
    fn = G.face_normals(occ)
    v0 = occ[:, 0]
    nv0 = np.einsum('ij,ij->i', fn, v0)
    num = np.zeros(len(P))
    den = np.zeros(len(P))
    for d in _dirs(ndirs if ground else ndirs * 2, ground):
        w = np.maximum(N @ d, 0.0)
        if w.max() < 0.02:
            continue
        a = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 0, 1.0])
        u = np.cross(d, a)
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        Tx, Ty, Tt = occ @ u, occ @ v, occ @ d
        Vx, Vy, Vt = Q @ u, Q @ v, Q @ d
        lx = min(Tx.min(), Vx.min()) - 1
        ly = min(Ty.min(), Vy.min()) - 1
        ext = max(max(Tx.max(), Vx.max()) - lx, max(Ty.max(), Vy.max()) - ly) + 2
        res = max(ext / maxpix, 0.1)
        Wd = int((max(Tx.max(), Vx.max()) - lx + 1) / res) + 2
        Hd = int((max(Ty.max(), Vy.max()) - ly + 1) / res) + 2
        img = Image.new('I', (Wd, Hd), -1)
        dr = ImageDraw.Draw(img)
        pts = np.stack([(Tx - lx) / res, (Ty - ly) / res], 2).reshape(len(occ), 6).tolist()
        for k in np.argsort(Tt.mean(1), kind='stable').tolist():
            dr.polygon(pts[k], fill=k)
        arr = np.asarray(img)
        ix = np.clip(((Vx - lx) / res).astype(int), 0, Wd - 1)
        iy = np.clip(((Vy - ly) / res).astype(int), 0, Hd - 1)
        k = arr[iy, ix]
        hit = k >= 0
        kk = np.where(hit, k, 0)
        x = lx + (ix + 0.5) * res
        y = ly + (iy + 0.5) * res
        nd = fn[kk] @ d
        with np.errstate(divide='ignore', invalid='ignore'):
            tk = (nv0[kk] - (fn[kk] @ u) * x - (fn[kk] @ v) * y) / nd
        tk = np.where(np.abs(nd) < 0.05, Tt[kk].max(axis=1), tk)
        occl = hit & (tk > Vt + bias + res)
        num += w * (~occl)
        den += w
    return np.where(den > 0.05, num / np.maximum(den, 1e-9), 0.55)


def _hash(ix, iy, iz):
    h = np.sin(ix * 127.1 + iy * 311.7 + iz * 74.7) * 43758.5453
    return h - np.floor(h)


def vnoise(p, cell):
    q = p / cell
    i = np.floor(q)
    f = q - i
    f = f * f * (3 - 2 * f)
    ix, iy, iz = i[:, 0], i[:, 1], i[:, 2]
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                wgt = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + wgt * _hash(ix + dx, iy + dy, iz + dz)
    return out


def shade_vertices(d, pos_world, nrm, cc, occ_world, ymin, H_, ground_y=None, amin=0.28, ndirs=64):
    """Vrchol je (pos, nrm, cc u8 RGBA): vynásobí barvu zastíněním, šumem a výškovým přechodem (lineárně). Vrací nové cc."""
    ground = d['id'] not in NO_GROUND
    # vinutí trojúhelníků IPR není spolehlivé (síť není uzavřená): AO z obou stran, platí otevřenější (vnější)
    ao = np.maximum(ao_vertices(pos_world, nrm, occ_world, ground=ground, ndirs=ndirs),
                    ao_vertices(pos_world, -nrm, occ_world, ground=ground, ndirs=ndirs))
    m = amin + (1 - amin) * ao
    nz = NOISE.get(d['id'], NOISE_DEF)
    n1 = vnoise(pos_world + np.array([0.0, 0, 0]), 7.0)
    n2 = vnoise(pos_world * np.array([1.0, 0.35, 1.0]) + 91.7, 1.6)      # svislé pruhy (stékající voda, zvětrání)
    m = m * (1 + nz * ((n1 - 0.5) * 2 * 0.65 + (n2 - 0.5) * 2 * 0.35))
    if ground_y is not None and d['id'] not in NO_GROUND:       # zašpinění u paty stěn (do 5 m nad terénem)
        hg = np.clip((pos_world[:, 1] - ground_y) / 5.0, 0, 1)
        wallv = np.abs(nrm[:, 1]) < 0.5
        m = m * np.where(wallv, 0.8 + 0.2 * hg * hg * (3 - 2 * hg), 1.0)
    g = GRAD.get(d['id'])
    if g:
        hf = np.clip((pos_world[:, 1] - ymin) / H_, 0, 1)
        m = m * (1 + g * (hf - 0.4))
    lin = to_lin(cc[:, :3]) * m[:, None]
    out = cc.copy()
    out[:, :3] = to_srgb(lin)
    return out, ao
