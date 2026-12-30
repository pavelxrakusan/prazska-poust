"""Podolská vodárna (filtrační stanice, Antonín Engel, 1925–1929), Podolské nábřeží.

Půdorys a výšky: OSM r/325681 (areál, výška 22 m, vnitřní dvůr), w/456794630 (věž, 35 m) a w/456794629
(nástavec věže s jehlanovou střechou, 45 m), RÚIAN 42789761 (okap 20 m, hřeben 38,5 m); data
tools/blender/dominanty/data/vodarna_podoli.json (fp_vysehrad.py). Vzhled podle fotek .cache/ref/dominanty/vodarna_podoli/.

Osy stavby (Frame.axis, AX_C, AX_DEG): u od severu k jihu (věž na jižním konci), v napříč, +v k řece (západ).
- Obvodový blok 92,7 × 81,2 m: krémová omítka, sokl, vysoká okna v přízemí, ležatá okna patra, lizény, hlavní římsa
  ve 12,5 m a nad ní cik-cak atika (mělké štítky nad okenními osami), nárožní a vstupní rizality.
- Dlouhé filtrační haly po stranách dvora: nízké měděné sedlové střechy s valbou a světlíkem (pás oken a vlastní
  měděná střecha), severní spojovací křídlo s valbovou střechou, vnitřní dvůr s okny.
- Věž (strojovna) 22 × 24,6 m do 35 m: 9 okenních os, dvě patra vysokých mřížových oken, řada okulů, římsa,
  ustupující nástavec s pásem oken, měděná jehlanová střecha do 45 m s plochým vrcholem a cihlový komín.
- Jižní průčelí: nižší předsazená část s okuly a řadou soch na římse (socha uprostřed na konzole věže), lucerny
  (čtverhranné altánky s měděnou stříškou) na nárožích křídel.
Chybí: interiér (parabolické oblouky hal), lávka k nové filtraci, ploty a okolní menší objekty (zůstávají z OSM).
"""
import math

import numpy as np

import kit
from kit import Frame, rect
import kit_vys as KV

ID = 'vodarna_podoli'
BUDGET = 20000
SOURCE = ('vlastní model (tools/blender/dominanty/vodarna_podoli.py); půdorys a výšky podle OpenStreetMap a RÚIAN, '
          'vzhled podle fotografií')
ATTRIBUTION = '© přispěvatelé OpenStreetMap (ODbL 1.0), RÚIAN © ČÚZK; model Pražská poušť'

AX_C = (0.056, -9.254)       # střed opsaného obdélníku areálu (lokální x, z)
AX_DEG = 108.07              # osa u (k jihu)
U0, U1, V0, V1 = -46.3, 46.3, -40.6, 40.6
CU0, CU1, CV0, CV1 = -28.3, 14.5, -13.3, 12.7      # vnitřní dvůr
TU0, TU1, TV0, TV1 = 16.8, 38.8, -12.3, 12.3       # věž
SU = 39.8                                          # líc nižší jižní části před věží
EAVE = 18.0                  # hlavní římsa obvodu (RÚIAN okap 20 m vč. atiky)
HALL_EAVE, HALL_RIDGE = 19.2, 22.4
TOWER_TOP, ATTIC_TOP, ROOF_TOP = 35.0, 38.6, 45.0
WALL = 'omitka_vodarna'
WALL_S = ('omitka_vodarna', 0.9)
TRIM = ('omitka_vodarna', 1.05)
COPPER = 'med_vodarna'
GLASS = ('sklo', 0.62)
BAR = ('omitka_vodarna', 1.08)


def U(u, v):
    """(u, v) os stavby -> lokální (x, z)."""
    a = math.radians(AX_DEG)
    return (AX_C[0] + u * math.cos(a) - v * math.sin(a), AX_C[1] + u * math.sin(a) + v * math.cos(a))


def osm_ring(ctx, oid):
    for p in ctx['data']['osm_parts']:
        if p['id'] == oid:
            return p['polys'][0]
    raise KeyError(oid)


def to_uv(ring):
    a = math.radians(AX_DEG)
    eu = np.array([math.cos(a), math.sin(a)])
    ev = np.array([-math.sin(a), math.cos(a)])
    P = np.asarray(ring, float) - np.asarray(AX_C)
    return [(float(p @ eu), float(p @ ev)) for p in P]


# ------------------------------------------------------------------ fasády
def grid_window(G, s, y0, w, h, cols=2, rows=3, glass=GLASS, d=0.06, t=None):
    """Mřížové okno: sklo + světlé příčle (na lod0)."""
    G.poly([(s - w / 2, y0, d), (s + w / 2, y0, d), (s + w / 2, y0 + h, d), (s - w / 2, y0 + h, d)], glass)
    if G.lod > 0:
        return
    t = t or (0.06 + 0.02 * w)
    for i in range(1, cols):
        x = s - w / 2 + w * i / cols
        G.poly([(x - t, y0, d + 0.02), (x + t, y0, d + 0.02), (x + t, y0 + h, d + 0.02), (x - t, y0 + h, d + 0.02)], BAR)
    for j in range(1, rows):
        y = y0 + h * j / rows
        G.poly([(s - w / 2, y - t, d + 0.02), (s + w / 2, y - t, d + 0.02), (s + w / 2, y + t, d + 0.02),
                (s - w / 2, y + t, d + 0.02)], BAR)
    # parapet
    G.poly([(s - w / 2 - 0.15, y0 - 0.2, 0.3), (s + w / 2 + 0.15, y0 - 0.2, 0.3), (s + w / 2 + 0.15, y0, 0.0),
            (s - w / 2 - 0.15, y0, 0.0)], TRIM)


def oculus(G, s, y, r, n=8):
    seg = n if G.lod == 0 else 4
    pts = [(s + r * math.cos(2 * math.pi * k / seg + math.pi / seg), y + r * math.sin(2 * math.pi * k / seg + math.pi / seg),
            0.06) for k in range(seg)]
    G.poly(pts, GLASS)
    if G.lod == 0:
        outer = [(s + (r + 0.3) * math.cos(2 * math.pi * k / seg + math.pi / seg),
                  y + (r + 0.3) * math.sin(2 * math.pi * k / seg + math.pi / seg)) for k in range(seg)]
        inner = [(p[0], p[1]) for p in pts]
        kit._band(G, outer, inner, 0.12, TRIM)


def facade(G, L, kind, y_top=EAVE):
    """Výzdoba líce stěny délky L v rámci stěny (s, y, n): okenní osy po ~4,3 m.
    kind: 'hala' (přízemí vysoká okna + ležatá okna patra), 'dvur' (jedna řada), 'jih' (okna + okuly)."""
    nb = max(1, int(round(L / 4.3)))
    bw = L / nb
    for i in range(nb):
        s = bw * (i + 0.5)
        if kind == 'hala':
            grid_window(G, s, 1.6, min(2.5, bw * 0.58), 7.4, cols=3, rows=5)
            grid_window(G, s, 10.6, min(2.6, bw * 0.6), 4.6, cols=3, rows=3)
            oculus(G, s, 16.2, 0.55)
        elif kind == 'dvur':
            grid_window(G, s, 2.0, min(2.2, bw * 0.55), 8.0, cols=2, rows=4)
            grid_window(G, s, 11.0, min(2.2, bw * 0.55), 4.5, cols=2, rows=2)
        else:
            grid_window(G, s, 1.6, min(2.2, bw * 0.52), 8.0, cols=3, rows=5)
            oculus(G, s, 12.6, 0.8)
            grid_window(G, s, 14.6, min(2.2, bw * 0.52), 2.0, cols=3, rows=1)
    if G.lod == 0 and kind != 'dvur':
        kit.pilasters(G, [bw * i for i in range(1, nb)], 0.9, y_top - 0.7, w=0.7, d=0.22, m=TRIM)
        kit.wall_box(G, 0.0, L, -0.6, 0.9, 0.0, 0.25, ('pisek_sokl', 1.0), bottom=False)
        kit.wall_box(G, 0.0, L, 9.6, 9.95, 0.0, 0.2, TRIM, bottom=False, ends=False)


def zigzag(G, L, y0, h=1.4, nb=None, d=0.0):
    """Cik-cak atika nad římsou: mělké štítky nad okenními osami (líc i rub)."""
    nb = nb or max(1, int(round(L / 4.3)))
    bw = L / nb
    G.poly([(0, y0, d), (L, y0, d), (L, y0 + 0.5, d), (0, y0 + 0.5, d)], WALL)
    G.poly([(0, y0 + 0.5, d - 0.4), (L, y0 + 0.5, d - 0.4), (L, y0, d - 0.4), (0, y0, d - 0.4)], WALL_S)
    for i in range(nb):
        a, b = bw * i, bw * (i + 1)
        c = (a + b) / 2
        G.poly([(a, y0 + 0.5, d), (b, y0 + 0.5, d), (c, y0 + 0.5 + h, d)], WALL)
        G.poly([(b, y0 + 0.5, d - 0.4), (a, y0 + 0.5, d - 0.4), (c, y0 + 0.5 + h, d - 0.4)], WALL_S)
        if G.lod == 0:
            G.poly([(a, y0 + 0.5, d), (c, y0 + 0.5 + h, d), (c, y0 + 0.5 + h, d - 0.4), (a, y0 + 0.5, d - 0.4)], TRIM)
            G.poly([(c, y0 + 0.5 + h, d), (b, y0 + 0.5, d), (b, y0 + 0.5, d - 0.4), (c, y0 + 0.5 + h, d - 0.4)], TRIM)


def lantern(G, c, y0, s=3.2):
    """Lucerna na nároží: čtverhranný altánek s okny a měděnou jehlanovou stříškou."""
    r = rect(c[0] - s / 2, c[1] - s / 2, c[0] + s / 2, c[1] + s / 2)
    G.prism(r, y0, y0 + 2.8, WALL, top=False)
    if G.lod == 0:
        for k in range(4):
            a, b = r[k], r[(k + 1) % 4]
            with G.wall(a, b, y0, inside=c):
                grid_window(G, s / 2, 0.6, s * 0.5, 1.6, cols=2, rows=1)
        kit.cornice(G, r, y0 + 2.8, 0.3, 0.3, TRIM, steps=1)
    G.pyramid(kit.offset_ring(r, -0.35) or r, y0 + 2.9, (c[0], y0 + 5.0, c[1]), COPPER)
    if G.lod == 0:
        G.sphere((c[0], y0 + 5.2, c[1]), 0.22, 'zlato', seg=6, rings=3)


# ------------------------------------------------------------------ hmoty
def obvod(G, ctx):
    """Obvodový blok podle OSM r/325681 (vnější obrys se rizality), římsa, atika."""
    ring = to_uv(osm_ring(ctx, 'r/325681')[0])
    if np.allclose(ring[0], ring[-1]):
        ring = ring[:-1]
    if kit.area2(ring) < 0:
        ring = ring[::-1]
    G.part('obvod')
    G.prism(ring, -0.6, EAVE, WALL, top=False)
    cen = (0.0, 0.0)
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 6.0:
            continue
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        south = mid[0] > SU - 0.5 and abs(mid[1]) < 14
        with G.wall(a, b, 0.0, inside=cen):
            facade(G, L, 'jih' if south else 'hala')
            if not south:
                zigzag(G, L, EAVE + 0.3)
    kit.cornice(G, ring, EAVE, 0.55, 0.45, TRIM, steps=2 if G.lod == 0 else 1)
    # dvůr
    G.part('dvur')
    cr = rect(CU0, CV0, CU1, CV1)
    cc = ((CU0 + CU1) / 2, (CV0 + CV1) / 2)
    for k in range(4):
        a, b = cr[k], cr[(k + 1) % 4]
        out = (2 * (a[0] + b[0]) / 2 - cc[0], 2 * (a[1] + b[1]) / 2 - cc[1])     # líc míří do dvora
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        with G.wall(a, b, 0.0, inside=out):
            G.poly([(0, -0.6, 0), (L, -0.6, 0), (L, EAVE, 0), (0, EAVE, 0)], WALL_S)
            facade(G, L, 'dvur')
    G.poly([(p[0], 0.05, p[1]) for p in cr[::-1]], ('zelen', 0.8))


def strechy(G):
    """Měděné střechy hal se světlíky, severní křídlo, plochá část u věže."""
    G.part('strechy')
    for v0, v1 in ((CV1, V1), (V0, CV0)):
        vc = (v0 + v1) / 2
        kit.roof_gable(G, U0 + 0.4, U1 - 0.4, v0, v1, HALL_EAVE, HALL_RIDGE, COPPER, overhang=0.3, hip0=6.0, hip1=6.0,
                       sub=12.0)
        # světlík (pás oken po délce haly)
        h0, h1, w = HALL_RIDGE - 1.2, HALL_RIDGE + 2.0, 3.6
        su0, su1 = U0 + 10.0, U1 - 10.0
        r = rect(su0, vc - w, su1, vc + w)
        G.prism(r, h0, h1, WALL_S, top=False)
        for k in (0, 2):
            a, b = r[k], r[(k + 1) % 4]
            with G.wall(a, b, h0, inside=(0.0, vc)):
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                nb = max(1, int(L / 3.0))
                for i in range(nb):
                    grid_window(G, L * (i + 0.5) / nb, 1.4, L / nb * 0.78, 1.5, cols=1, rows=1)
        kit.roof_gable(G, su0, su1, vc - w, vc + w, h1, h1 + 1.3, COPPER, overhang=0.5, hip0=2.0, hip1=2.0, sub=12.0)
    # severní spojovací křídlo
    kit.roof_ring(G, rect(U0 + 0.4, CV0, CU0, CV1), HALL_EAVE - 0.6, 2.6, COPPER, inset=5.0, overhang=0.2)
    # plochá střecha mezi dvorem a věží a před věží
    for a0, a1 in ((CU1, TU0), (TU1, SU)):
        G.poly([(a0, EAVE + 0.05, CV0), (a0, EAVE + 0.05, CV1), (a1, EAVE + 0.05, CV1), (a1, EAVE + 0.05, CV0)],
               ('beton', 0.85))
    # lucerny na nárožích a u věže
    for c in ((U1 - 3.4, V1 - 3.6), (U1 - 3.4, V0 + 3.6), (U0 + 3.4, V1 - 3.6), (U0 + 3.4, V0 + 3.6),
              (U1 - 3.0, CV1 + 2.6), (U1 - 3.0, CV0 - 2.6)):
        lantern(G, c, EAVE + 0.3)


def vez(G):
    """Věž strojovny: dva patra mřížových oken, okuly, římsa, nástavec, jehlanová střecha, komín."""
    G.part('vez')
    r = rect(TU0, TV0, TU1, TV1)
    cen = ((TU0 + TU1) / 2, (TV0 + TV1) / 2)
    G.prism(r, EAVE - 0.5, TOWER_TOP, WALL, top=True, mtop=('beton', 0.9))
    for k in range(4):
        a, b = r[k], r[(k + 1) % 4]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        with G.wall(a, b, 0.0, inside=cen):
            nb = 9 if L > 23 else 8
            bw = L / nb
            front = abs(a[0] - TU1) < 0.1 and abs(b[0] - TU1) < 0.1
            for i in range(nb):
                s = bw * (i + 0.5)
                grid_window(G, s, 19.9, bw * 0.74, 5.6, cols=4, rows=5, t=0.15, glass=('sklo', 0.95))
                grid_window(G, s, 26.0, bw * 0.74, 5.4, cols=4, rows=5, t=0.15, glass=('sklo', 0.95))
                oculus(G, s, 32.9, 0.62)
            if G.lod == 0:
                kit.pilasters(G, [bw * i for i in range(1, nb)] + [0.35, L - 0.35], EAVE, TOWER_TOP - 1.2, w=0.7, d=0.25,
                              m=TRIM)
                kit.wall_box(G, 0.0, L, 19.0, 19.5, 0.0, 0.3, TRIM, bottom=True, ends=False)
    kit.cornice(G, r, TOWER_TOP - 0.2, 0.9, 0.7, TRIM, steps=2 if G.lod == 0 else 1)
    # nástavec s pásem oken (ustupuje)
    ra = kit.offset_ring(r, 1.6)
    ca = cen
    G.prism(ra, TOWER_TOP, ATTIC_TOP, WALL_S, top=False)
    for k in range(4):
        a, b = ra[k], ra[(k + 1) % 4]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        with G.wall(a, b, TOWER_TOP, inside=ca):
            nb = 8
            for i in range(nb):
                grid_window(G, L * (i + 0.5) / nb, 1.1, L / nb * 0.6, 1.9, cols=2, rows=1)
    if G.lod == 0:     # zábradlí ochozu
        rr = kit.offset_ring(r, 0.4)
        for k in range(4):
            a, b = rr[k], rr[(k + 1) % 4]
            G.quad((a[0], TOWER_TOP + 0.3, a[1]), (b[0], TOWER_TOP + 0.3, b[1]), (b[0], TOWER_TOP + 1.1, b[1]),
                   (a[0], TOWER_TOP + 1.1, a[1]), ('ocel_svetla', 1.0))
    # jehlanová měděná střecha (komolá) a komín
    rt = kit.offset_ring(ra, -0.5)
    top = kit.offset_ring(ra, 6.8)
    G.frustum(rt, ATTIC_TOP, top, ROOF_TOP - 0.6, COPPER, mtop=COPPER, top=True)
    ch = rect(cen[0] + 2.0, cen[1] - 1.8, cen[0] + 4.6, cen[1] + 1.8)
    G.prism(ch, ROOF_TOP - 2.0, ROOF_TOP + 3.6, ('cihla', 0.55), top=True)
    if G.lod == 0:
        kit.cornice(G, ch, ROOF_TOP + 3.4, 0.25, 0.2, ('cihla', 0.7), steps=1)


def jih(G):
    """Jižní průčelí: sochy na římse před věží a socha na konzole věže."""
    if G.lod > 0:
        return
    G.part('sochy')
    n = 10
    for i in range(n):
        v = TV0 + 1.2 + (TV1 - TV0 - 2.4) * i / (n - 1)
        kit.statue(G, (SU - 0.5, v), EAVE + 0.3, 2.6, m=('socha_tmava', 0.9), facing=(1, 0))
    kit.statue(G, (TU1 + 0.5, 0.0), 22.6, 3.0, m=('socha_tmava', 0.9), facing=(1, 0))
    G.box((TU1 + 0.5, 22.0, 0.0), (1.3, 0.6, 1.6), TRIM)


def build(G, ctx):
    with G.at(Frame.axis(AX_C, AX_DEG, 0.0)):
        obvod(G, ctx)
        strechy(G)
        vez(G)
        jih(G)


def preview_context(G, ctx):
    """Okolí jen pro náhled: terén z DMR, okolní budovy RÚIAN (hranoly), řeka na západě."""
    import os
    D = KV.DMR(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'vodarna_podoli_dmr.npz'))
    G.part('teren')
    st = 6.0
    xs = np.arange(D.x0, D.x0 + D.st * (D.h.shape[1] - 1), st)
    zs = np.arange(D.z0, D.z0 + D.st * (D.h.shape[0] - 1), st)
    X, Z = np.meshgrid(xs, zs)
    Y = D.sample(X, Z) - 0.05
    for i in range(len(zs) - 1):
        for j in range(len(xs) - 1):
            a, b = (X[i, j], Y[i, j], Z[i, j]), (X[i, j + 1], Y[i, j + 1], Z[i, j + 1])
            c, d = (X[i + 1, j + 1], Y[i + 1, j + 1], Z[i + 1, j + 1]), (X[i + 1, j], Y[i + 1, j], Z[i + 1, j])
            G.poly([a, d, c, b], ('zelen', 0.9))
    # řeka (rovina západně od nábřeží, za okraj DMR)
    G.poly([(-1200, -4.6, -900), (-1200, -4.6, 900), (-150, -4.6, 900), (-150, -4.6, -900)], ('sklo', 1.3))
    G.poly([(-150, -4.6, -900), (-150, -4.6, 900), (D.x0, -0.5, 900), (D.x0, -0.5, -900)], ('zelen', 0.8))
    G.part('domy')
    rep = set(ctx['data']['replaces_ruian'])
    for r in ctx['data']['ruian']:
        if r['kod'] in rep:
            continue
        ring = r['rings'][0]
        y0 = float(D.sample(*np.mean(ring, 0))) - 1.0
        kit.house_block(G, ring, y0, y0 + 1.0 + r['eave'], y0 + 1.0 + max(r['ridge'], r['eave'] + 0.5),
                        m_wall='omitka', m_roof='tasky', win=False)


_T = U(27.8, 0.0)
_C = U(0.0, 0.0)
_S = U(44.0, 0.0)
VIEWS = {
    'reka': dict(target=(_C[0], 14.0, _C[1]), az=258, el=4, dist=330, lens=45),        # z Císařské louky přes řeku
    'jih': dict(target=(_S[0], 24.0, _S[1]), az=198, el=10, dist=130, lens=40),         # jižní průčelí s věží
    'shora': dict(target=(_C[0], 8.0, _C[1]), az=230, el=40, dist=260, lens=40),
    'vychod': dict(target=(_C[0], 12.0, _C[1]), az=80, el=14, dist=230, lens=40),
}
REFS = {
    '00_side': dict(target=(U(8.0, 0.0)[0], 20.0, U(8.0, 0.0)[1]), az=262, el=0.6, dist=430, lens=150),
    '03_south': dict(target=(U(39.0, 0.0)[0], 25.0, U(39.0, 0.0)[1]), az=198, el=-14.0, dist=82, lens=44),
    '04_aerial': dict(target=(_C[0], 14.0, _C[1] + 10.0), az=268, el=6.5, dist=1100, lens=190),
}
