"""Hotel International (Praha-Dejvice, 1952–56, F. Jeřábek; sorela): středová věž ustupující ve stupních (32, 55, 61, 74 m)
s měděnou jehlancovou střechou, jehlou a pěticípou hvězdou (88 m), tři nižší křídla (24, 24 a 12 m), okna po patrech,
bosovaný sokl, římsy a pilastry. Půdorysy a výšky z OSM (building:part, ODbL), barva omítky z tagu #f2cdb2."""
import math

import numpy as np

import kit
import kit_g4 as g4
from kit import Frame, ngon, rect

SOURCE = 'vlastní model; půdorysy a výšky z © přispěvatelé OpenStreetMap (ODbL 1.0)'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; vlastní model (půdorysy z OSM)'
BUDGET = 40000
WALL = ('omitka_okr', 0.98)
VIEWS = {
    'jz': dict(target=(8, 35, 10), az=215, el=14, dist=330, lens=50),
    'sv': dict(target=(8, 35, 10), az=40, el=14, dist=330, lens=50),
    'vez': dict(target=(13, 68, 1), az=215, el=12, dist=110, lens=50),
    'kridlo': dict(target=(-10, 12, 40), az=250, el=14, dist=150, lens=50),
}
# pohledy podle fotek: průčelí hledí na východ (osa průčelního křídla ~110°, kamera z Terronské ulice)
REFS = {'00_front': dict(target=(12, 32, 8), az=110, el=-15.5, dist=112, lens=18),
        '01_detail': dict(target=(14, 52, 2), az=118, el=-46, dist=72, lens=22),
        '02_side': dict(target=(14, 66, 2), az=125, el=-2.0, dist=420, lens=120),
        '03_side': dict(target=(12, 40, 8), az=95, el=1.0, dist=1300, lens=95),
        '04_side': dict(target=(12, 30, 8), az=140, el=-7.0, dist=230, lens=26)}


def part_ring(parts, pid, tol=0.35):
    return kit.simplify_ring([tuple(p) for p in parts[pid]['polys'][0][0]], tol)


def storeys(G, ring, y0, y1, fh=3.8, pitch=2.7, wh=2.1, m_frame='stuk', skip_ground=True):
    """Okna po patrech + kamenné pásy a lizény."""
    if G.lod >= 1:
        return
    nfl = max(1, int(round((y1 - y0) / fh)))
    f = (y1 - y0) / nfl
    g4.cells(G, ring, y0 + (f if skip_ground else 0.0), nfl - (1 if skip_ground else 0), f, pitch, min(wh, f * 0.58), 'sklo', off=0.07,
             w_frac=0.5)
    g4.cells(G, ring, y0 + (f if skip_ground else 0.0), nfl - (1 if skip_ground else 0), f, pitch, min(wh, f * 0.58) + 0.5, m_frame,
             off=0.04, w_frac=0.62, y_off=(f - min(wh, f * 0.58)) * 0.5 - 0.25)
    for k in range(1, nfl):
        g4.band(G, ring, y0 + k * f - 0.1, y0 + k * f + 0.1, 'stuk', off=0.1)
    for k in range(nfl):      # parapety oken
        g4.band(G, ring, y0 + (f if skip_ground else 0.0) + k * f + (f - min(wh, f * 0.58)) * 0.5 - 0.3, y0 + (f if skip_ground else 0.0) + k * f + (f - min(wh, f * 0.58)) * 0.5 - 0.1, 'kamen_svetly', off=0.12) if k < nfl - (1 if skip_ground else 0) else None
    g4.quoins(G, ring, y0, y1)


def frieze(G, ring, y0, y1):
    """Červenozlatý sgrafitový vlys pod římsou (fotky 00, 02): červený pás s okrovými medailony."""
    g4.band(G, ring, y0, y1, ('cihla', 0.95), off=0.09)
    g4.cells(G, ring, y0 + 0.25, 1, y1 - y0, 2.7, (y1 - y0) - 0.5, ('omitka_okr', 1.15), off=0.11, w_frac=0.45)


def portico(G, lo):
    """Vstupní portikus uprostřed průčelí (fotka 00): předsunutý blok s pilíři, plochou střechou a třemi portály."""
    G.part('portikus')
    a, b = np.array((31.1, -17.6)), np.array((14.1, 29.9))        # východní hrana podnože věže (OSM)
    m = (a + b) / 2
    t = (b - a) / np.linalg.norm(b - a)
    n = np.array([t[1], -t[0]])
    if np.dot(n, np.array([0.94, 0.34])) < 0:
        n = -n
    deg = math.degrees(math.atan2(t[1], t[0]))
    with G.at(Frame.axis((float(m[0]), float(m[1])), deg)):
        sg = 1.0 if np.dot(np.array([-t[1], t[0]]) if False else np.array([-math.sin(math.radians(deg)), math.cos(math.radians(deg))]), n) > 0 else -1.0
        v0, v1 = 0.0, sg * 5.0
        G.prism(rect(-10.0, min(v0, v1), 10.0, max(v0, v1)), 7.0, 8.4, 'kamen_svetly', mtop='plech', bottom=True)
        G.prism(rect(-10.4, min(v0, v1) - 0.2, 10.4, max(v0, v1) + 0.2), 8.4, 9.0, 'stuk', mtop='plech')
        for u in (-9.4, -5.0, -1.6, 1.6, 5.0, 9.4):
            G.prism(rect(u - 0.55, v1 - sg * 1.1 - 0.55, u + 0.55, v1 - sg * 1.1 + 0.55), 0.0, 7.0, ('kamen_svetly', 0.95), top=False)
        if lo:
            for u in (-3.3, 0.0, 3.3):           # tři portály
                G.poly_away([(u - 1.2, 0.0, sg * 0.08), (u + 1.2, 0.0, sg * 0.08), (u + 1.2, 4.6, sg * 0.08), (u - 1.2, 4.6, sg * 0.08)],
                            ('drevo', 0.6), (u, 2, -sg))
            G.prism(rect(-10.0, min(v0, v1), 10.0, max(v0, v1)), 0.0, 0.5, 'zula', top=True)
            g4.cells(G, rect(-10.4, min(v0, v1) - 0.2, 10.4, max(v0, v1) + 0.2), 7.0, 1, 1.4, 2.0, 0.9, ('cihla', 0.95),
                     off=0.04, w_frac=0.8)


def build(G, ctx):
    lo = G.lod == 0
    parts = {p['id']: p for p in ctx['data']['osm_parts']}
    # --- křídla
    for nm, pid, h in (('kridlo_jz', 'w/457871914', 24.0), ('kridlo_sv', 'w/457871915', 24.0), ('kridlo_z', 'w/457871920', 12.0)):
        G.part(nm)
        r = part_ring(parts, pid)
        G.prism(r, 0.0, 4.5, 'zula', top=False)
        G.prism(r, 4.5, h, WALL, top=False)
        storeys(G, r, 4.5, h, 3.75 if h > 15 else 3.6)
        g4.band(G, r, 4.4, 4.9, 'stuk', off=0.15)
        rr = kit.offset_ring(r, -0.5) or r
        G.prism(rr, h, h + 0.9, 'stuk', mtop='plech')
        if lo:
            g4.band(G, rr, h - 0.7, h, 'kamen_svetly', off=0.2)
            frieze(G, r, h - 2.3, h - 0.8)
            g4.mullions(G, r, 4.5, h, 7.2, 'stuk', w=0.5, off=0.2)
            pass
    # --- věž: stupně
    G.part('vez_sokl')
    r1 = part_ring(parts, 'w/457871913')
    G.prism(r1, 0.0, 5.0, 'zula', top=False)
    G.prism(r1, 5.0, 32.0, WALL, top=False)
    storeys(G, r1, 5.0, 32.0, 3.85)
    g4.band(G, r1, 4.9, 5.4, 'stuk', off=0.15)
    rr = kit.offset_ring(r1, -0.6) or r1
    G.prism(rr, 32.0, 33.2, 'stuk', mtop='plech')
    if lo:
        g4.band(G, rr, 31.2, 32.0, 'kamen_svetly', off=0.2)
        frieze(G, r1, 29.6, 31.1)
        g4.mullions(G, r1, 5.0, 32.0, 7.7, 'stuk', w=0.5, off=0.2)
    portico(G, lo)
    G.part('vez_55')
    r2 = part_ring(parts, 'w/457871916')
    G.prism(r2, 32.0, 55.0, WALL, top=False)
    storeys(G, r2, 32.0, 55.0, 3.83, skip_ground=False)
    rr = kit.offset_ring(r2, -0.5) or r2
    G.prism(rr, 55.0, 56.1, 'stuk', mtop='plech')
    if lo:
        g4.band(G, rr, 54.2, 55.0, 'kamen_svetly', off=0.2)
        g4.mullions(G, r2, 32.0, 55.0, 7.0, 'stuk', w=0.5, off=0.2)
    G.part('vez_61')
    # arkádové patro (fotka 02): obloukové okna mezi pilíři, pod nimi červenozlatý vlys, nad nimi římsa s nápisem
    r3 = part_ring(parts, 'w/457871917')
    G.prism(r3, 55.0, 61.0, WALL, top=False)
    if lo:
        g4.band(G, r3, 55.0, 56.3, ('cihla', 0.85), off=0.06)
        g4.cells(G, r3, 56.8, 1, 3.9, 2.6, 3.4, ('sklo', 0.55), off=0.07, w_frac=0.62)
        for (p0, q0, n0) in g4.out_edges(r3):     # půlkruhová záklenka nad každým oknem
            L = float(np.hypot(*(q0 - p0)))
            t = (q0 - p0) / L
            k = int(L / 2.6)
            for j in range(k):
                c0 = p0 + t * (L - k * 2.6) / 2 + t * 2.6 * (j + 0.5)
                pts = [(c0 + t * 0.8 * math.cos(math.pi * i / 6)) for i in range(7)]
                G.poly_away([(pp[0] + n0[0] * 0.08, 60.2 + 0.8 * math.sin(math.pi * i / 6), pp[1] + n0[1] * 0.08)
                             for i, pp in enumerate(pts)], ('sklo', 0.55), (c0[0] - n0[0], 60.0, c0[1] - n0[1]))
        g4.band(G, r3, 61.0 - 0.5, 61.0, ('kamen_svetly', 1.0), off=0.18)
    rr = kit.offset_ring(r3, -0.4) or r3
    G.prism(kit.offset_ring(r3, 0.5) or r3, 61.0, 62.2, 'stuk', mtop=('plech', 0.9))
    if lo:
        g4.band(G, kit.offset_ring(r3, 0.5) or r3, 61.3, 61.9, ('zlato', 0.8), off=0.05)      # pás s nápisem
    # lucerna (fotka 02): štíhlá hranolová věž s vysokými pilastry a úzkými okny, 62 -> 72 m
    G.part('vez_lucerna')
    r4 = part_ring(parts, 'w/457871918')
    c = np.mean(np.array(r4), axis=0)
    cc = (float(c[0]), float(c[1]))
    r4 = [(cc[0] + (x - cc[0]) * 1.3, cc[1] + (z - cc[1]) * 1.3) for x, z in r4]          # OSM obrys je užší než na fotce
    G.prism(r4, 62.2, 72.0, WALL, top=False)
    if lo:
        g4.cells(G, r4, 63.4, 1, 7.6, 1.6, 7.0, ('sklo', 0.5), off=0.06, w_frac=0.4)
        g4.mullions(G, r4, 62.2, 72.0, 1.6, 'stuk', w=0.45, off=0.18)
        g4.band(G, r4, 62.2, 63.2, 'kamen_svetly', off=0.2)
    rr = kit.offset_ring(r4, 0.6) or r4
    G.prism(rr, 72.0, 73.2, 'stuk', mtop=('med', 0.8))
    if lo:
        for q in kit.ring_pos(rr):          # nárožní vázy
            G.lathe((q[0], q[1]), [(0.35, 73.2), (0.45, 73.6), (0.2, 74.2), (0.0, 74.5)], ('med', 0.8), seg=6)
    # měděná cibule / lotos a jehla (zelená patina) s hvězdou
    G.part('vez_spire')
    G.lathe(cc, [(2.6, 73.2), (2.9, 73.8), (2.2, 74.4), (2.0, 75.2), (2.4, 76.2), (2.1, 77.2), (1.2, 78.0), (0.6, 78.6),
                 (0.5, 79.4), (0.3, 80.0)], ('med', 0.9), seg=12 if lo else 6)
    G.frustum(ngon(cc, 0.32, 6), 80.0, ngon(cc, 0.08, 6), 86.4, ('med', 0.9), top=False)
    if lo:
        G.sphere((cc[0], 81.4, cc[1]), 0.42, ('med', 0.9), seg=8, rings=4)
    G.rod((cc[0], 86.0, cc[1]), (cc[0], 86.6, cc[1]), 0.08, 'zlato', seg=4)
    # pěticípá hvězda (ploché, kolmá na osu pohledu ze západu)
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        rr_ = 1.9 if i % 2 == 0 else 0.76
        pts.append((rr_ * math.cos(a), 87.2 + rr_ * math.sin(a)))
    G.extrude_profile([(cc[0] + p[0], p[1]) for p in pts], cc[1] - 0.25, cc[1] + 0.25, 'zlato')
