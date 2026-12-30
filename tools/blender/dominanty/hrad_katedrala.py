"""Katedrála sv. Víta, Václava a Vojtěcha (Pražský hrad).

Rozměry a půdorys: dnešní model (OSM building:part) a RÚIAN v tools/blender/dominanty/data/hrad_katedrala.json.
Osy chrámu: u od západního průčelí (u ≈ −4,5) k ochozu chóru na východ (u ≈ 118), osa stočená o −12,5° (k severu),
v napříč k jihu (třetí nádvoří), y nahoru (m nad origin, pata ~0,2 m).
- Západní průčelí (novogotické, 1873–1929): dvě věže 85 m (hranolový dřík s nárožními opěráky, osmiboké patro,
  kamenná jehla s kraby), mezi nimi tři portály, rozeta a štít s fiálami.
- Hlavní loď a chór: klerestorium s velkými lomenými okny s kružbami, dvojité opěrné oblouky (OSM: pilíře 25 a 40 m
  s fiálami, oblouky 20–25 a 25–38 m), ochoz s balustrádou na okapu (40 m), strmá střecha (hřeben 55 m), polygonální
  závěr chóru, věnec kaplí (15 m) s vlastními jehlancovými stříškami (22 m), sanktusník nad křížením (80 m).
- Velká jižní věž (99 m): gotický dřík, „zlatá mříž“ ve velkém okně, dva ciferníky nad sebou, renesanční ochoz
  s balustrádou, čtyři nárožní věžičky s cibulkami, barokní měděná helmice s lucernou (Pacassi).
- Zlatá brána (jižní průčelí transeptu): trojice lomených arkád, mozaika Posledního soudu, kružbové okno a štít.
"""
import math

import numpy as np

import kit
import kit_g1 as g1
from kit import Frame, ngon, rect

ID = 'hrad_katedrala'
BUDGET = 150000
SOURCE = 'vlastní model (tools/blender/dominanty/hrad_katedrala.py); půdorys a výšky podle OpenStreetMap (building:part) a RÚIAN'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; vlastní model podle půdorysu a výšek'

AX = g1.Axes((-46.2, 10.85), -12.5)

NV0, NV1 = -6.3, 5.9          # hlavní loď a chór (v)
VC = (NV0 + NV1) / 2
EAVE, RIDGE = 40.0, 55.0
CH = 15.0                     # kaple a boční lodě
CH_ROOF = 22.0
WEST = -4.5                   # západní líc věží
FAC = -4.7                    # líc průčelí mezi věžemi
TOW_N = (WEST, -15.2, 4.9, -6.1)
TOW_S = (WEST, 6.1, 4.9, 15.3)
NAVE_U0, NAVE_U1 = 4.9, 49.7
TR = (49.7, 61.4, -22.4, 31.3)          # transept u0, u1, v0, v1
APSE_U, APSE_R = 99.5, 6.1
GT_BASE = (27.9, 5.9, 49.8, 33.1)       # Velká věž: spodní blok do 45 m
GT = (31.0, 8.7, 46.9, 24.5)            # dřík 45–62 m
GT_C = ((GT[0] + GT[2]) / 2, (GT[1] + GT[3]) / 2)
GT_BODY = GT                            # gotický dřík 16 × 16 m od země (fotky z Petřína)

M_WALL = 'g1_vit_kamen'
M_LOW = 'g1_vit_spodek'            # spodní partie: očištěné (foto 00_front, 01_side), ale tmavé, ne béžové; z dálky celá tmavá (03_aerial)
M_ROOF_L = 'g1_strecha_vit_vzor'
M_NEW = 'g1_vit_novy'
M_TRIM = 'g1_vit_relief'
M_ROOF = 'g1_strecha_vit'

VIEWS = {
    'nadvori': dict(target=(14.0, 38.0, 22.0), az=160, el=7, dist=150, lens=32),      # ze III. nádvoří (Zlatá brána, Velká věž)
    'malastrana': dict(target=(5.0, 40.0, 0.0), az=135, el=10, dist=520, lens=85),     # z Malé Strany (jihovýchod)
    'chor': dict(target=(38.0, 30.0, -12.0), az=60, el=14, dist=190, lens=40),        # od východu: chór, opěrné oblouky
    'zapad': dict(target=(-52.0, 40.0, 12.0), az=280, el=5, dist=135, lens=34),        # západní průčelí z II. nádvoří
    'shora': dict(target=(5.0, 25.0, 0.0), az=210, el=48, dist=330, lens=45),
}
REFS = {
    '00_front': dict(target=(-50.8, 30.8, 11.7), az=257.5, el=-28, dist=62, lens=30),       # západní průčelí z III. nádvoří
    '02_side': dict(target=(0.0, 48.0, 8.0), az=213, el=5, dist=900, lens=150),              # z Petřínské rozhledny
    '04_detail': dict(target=(15.1, 10.0, 31.0), az=167.5, el=4, dist=26, lens=30),          # Zlatá brána
    '01_side': dict(target=(-1.7, 26.3, 30.2), az=167.5, el=-55, dist=30, lens=18),          # Velká věž zespodu z III. nádvoří
    '03_aerial': dict(target=(-6.3, 39.8, 26.0), az=213.6, el=4.9, dist=880, lens=160),      # z ochozu Petřínské rozhledny (teleobjektiv)
}


# ------------------------------------------------------------------------------------------------ pomocné
def uvring(ctx, oid):
    return [AX.UV(*p) for p in g1.osm_ring(ctx, oid)]


def parts_by_height(ctx, h, kind='yes'):
    out = []
    for p in g1.osm_parts(ctx):
        t = p['tags']
        if t.get('height') == h and t.get('building:part') == kind:
            out.append((p['id'], [AX.UV(*q) for q in p['polys'][0][0]]))
    return out


def tall_masks(ctx):
    """Půdorysy vyšších částí (u, v) pro test, zda je stěna kaple vidět."""
    rings = [rect(*TOW_N), rect(*TOW_S), rect(TR[0], TR[2], TR[1], TR[3]), rect(GT_BASE[0], GT_BASE[1], GT_BASE[2], GT_BASE[3]),
             rect(FAC, NV0, NAVE_U0, NV1), rect(NAVE_U0, NV0, APSE_U, NV1)]
    return rings


def exposed(a, b, c, masks, own=None):
    """Je hrana a–b (u, v) viditelná zvenku? Sonda 0,6 m ven od středu hrany nesmí ležet v jiném tělese."""
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    d = np.array([b[0] - a[0], b[1] - a[1]])
    L = np.linalg.norm(d) or 1
    n = np.array([d[1], -d[0]]) / L
    p = np.array(m) + n * 0.6
    if np.dot(p - np.array(c), n) < 0:
        p = np.array(m) - n * 0.6
    for r in masks:
        if r is own:
            continue
        if g1.pip(tuple(p), r):
            return False
    return True


def roof(G, u0, u1, v0, v1, ov=0.6):
    """Sedlová střecha lodi/chóru/transeptu (hřeben podél u) s kosočtverečným vzorem krytiny a hřebenáči."""
    vc, half = (v0 + v1) / 2, (v1 - v0) / 2
    ye = EAVE - ov * (RIDGE - EAVE) / half
    ins = ((u0 + u1) / 2, EAVE, vc)
    g1.diamond_slope(G, (u0, ye, v0 - ov), (u1, ye, v0 - ov), (u1, RIDGE, vc), (u0, RIDGE, vc), M_ROOF, M_ROOF_L, inside=ins)
    g1.diamond_slope(G, (u1, ye, v1 + ov), (u0, ye, v1 + ov), (u0, RIDGE, vc), (u1, RIDGE, vc), M_ROOF, M_ROOF_L, inside=ins)
    if G.lod == 0:
        G.box(((u0 + u1) / 2, RIDGE - 0.15, vc), (u1 - u0, 0.35, 0.35), M_TRIM)


# ------------------------------------------------------------------------------------------------ kaple a boční lodě
def chapels(G, ctx):
    lod0 = G.lod == 0
    masks = tall_masks(ctx)
    lows = [('kaple_sever', 'w/896479228'), ('kaple_jih', 'w/901190409'), ('kaple_chor', 'w/901132773')]
    low_rings = {n: kit.simplify_ring(uvring(ctx, oid), 0.25) for n, oid in lows}
    for name, oid in lows:
        G.part(name)
        ring = kit.ring_pos(low_rings[name])
        c = tuple(np.mean(np.asarray(ring), 0))
        others = masks + [r for k, r in low_rings.items() if k != name]
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            L = g1.dist(a, b)
            if L < 0.05:
                continue
            vis = exposed(a, b, c, others)
            if not vis:
                continue
            wins = []
            if L > 3.6:
                n = max(1, int(L / 6.2))
                w = min(2.8, L / n * 0.5)
                wins = g1.bay_windows(L, n, 3.2, w, 9.6, mull=1 if w > 1.8 else 0, tr=1)
            g1.gwall(G, a, b, c, -1.5, CH, wins, M_LOW, band=[CH + 0.1, 2.6] if lod0 and L > 2 else None, real=lod0)
        kit.roof_ring(G, ring, CH + 0.05, 2.6, M_ROOF, inset=3.0, overhang=0.25)
    # jehlanové stříšky kaplí mezi opěráky (OSM 22 m)
    G.part('kaple_strechy')
    for oid, r in parts_by_height(ctx, '22'):
        rp = kit.ring_pos(r)
        kit.roof_ring(G, rp, CH + 0.05, CH_ROOF - CH, M_ROOF, inset=3.0, overhang=0.35)


# ------------------------------------------------------------------------------------------------ opěrný systém
def buttresses(G, ctx):
    lod0 = G.lod == 0
    G.part('operaky')
    up = [AX_pt for AX_pt in [tuple(np.mean(np.asarray(r), 0)) for _i, r in parts_by_height(ctx, '40')]]
    outer = [tuple(np.mean(np.asarray(r), 0)) for _i, r in parts_by_height(ctx, '25')]
    for t in (-18.0, 18.0):                   # radiální pilíře závěru chóru, které v OSM chybí
        up.append((APSE_U + 13.0 * math.cos(math.radians(t)), VC + 13.0 * math.sin(math.radians(t))))
    for (u, v) in up:
        apse = u > APSE_U + 0.5
        if apse:
            d = np.array([u - APSE_U, v - VC])
            rot = math.degrees(math.atan2(d[1], d[0]))
        else:
            rot = 90.0
        g1.pier(G, (u, v), 1.5, 2.4, CH - 0.5, 33.0, pin_h=8.0 if lod0 else 6.0, m=M_WALL, m_pin=M_TRIM, rot=rot, steps=2)
        # dvojitý opěrný oblouk k zdi klerestoria
        if apse:
            d = np.array([APSE_U - u, VC - v])
            d /= np.linalg.norm(d)
            a = (u + d[0] * 1.2, v + d[1] * 1.2)
            b = (APSE_U - d[0] * APSE_R * 0.95, VC - d[1] * APSE_R * 0.95)
        else:
            sg = 1 if v > VC else -1
            a = (u, v - sg * 1.2)
            b = (u, (NV1 if sg > 0 else NV0))
        g1.flyer(G, a, 28.0, b, 33.5, t=0.8, h=1.1, m=M_WALL, m_top=M_TRIM, drop=2.6)
        g1.flyer(G, a, 32.8, b, 38.6, t=0.8, h=1.0, m=M_WALL, m_top=M_TRIM, drop=2.2)
    for (u, v) in outer:
        g1.pier(G, (u, v), 1.4, 2.2, -1.0, 21.5, pin_h=4.6 if lod0 else 3.5, m=M_LOW, m_pin=M_TRIM, rot=90.0, steps=3)
        # nízký oblouk k hornímu pilíři se stejným u
        best = None
        for (uu, vv) in up:
            if abs(uu - u) < 1.6 and (vv - VC) * (v - VC) > 0 and abs(vv) < abs(v):
                best = (uu, vv)
        if best:
            sg = 1 if v > VC else -1
            g1.flyer(G, (u, v - sg * 1.1), 19.5, (best[0], best[1] + sg * 1.2), 24.0, t=0.7, h=0.9, m=M_WALL, m_top=M_TRIM,
                     drop=1.6, n=4)


# ------------------------------------------------------------------------------------------------ loď a chór
def clerestory(G, ctx):
    lod0 = G.lod == 0
    up = sorted([tuple(np.mean(np.asarray(r), 0)) for _i, r in parts_by_height(ctx, '40')])
    for name, side, v in (('lod_sever', -1, NV0), ('lod_jih', 1, NV1)):
        G.part(name)
        pu = sorted(p[0] for p in up if (p[1] - VC) * side > 0 and p[0] < NAVE_U1)
        cuts = [NAVE_U0] + pu + [NAVE_U1]
        a, b = (NAVE_U0, v), (NAVE_U1, v)
        inside = ((NAVE_U0 + NAVE_U1) / 2, VC)
        u_end = GT_BASE[0] if side > 0 else NAVE_U1
        wins = []
        for i in range(len(cuts) - 1):
            uc, bw = (cuts[i] + cuts[i + 1]) / 2, cuts[i + 1] - cuts[i]
            if uc > u_end - 2:
                continue
            w = min(4.6, bw - 2.4)
            if w < 1.5:
                continue
            wins.append((uc - NAVE_U0, 24.0, w, 14.0, 3 if w > 3.4 else 1, 1, 'pointed'))
        L = NAVE_U1 - NAVE_U0
        g1.gwall(G, a, b, inside, CH - 1.0, EAVE, wins, M_WALL, band=[EAVE + 0.1, 23.0], real=lod0)
        if lod0:
            with G.wall(a, b, 0.0, inside=inside):
                g1.balustrade(G, L, EAVE + 0.1, 1.2, M_TRIM, post=0.6, n0=0.0, n1=0.4)
    # chór: rovné stěny + polygonální závěr
    G.part('chor')
    for side, v in ((-1, NV0), (1, NV1)):
        pu = sorted(p[0] for p in up if (p[1] - VC) * side > 0 and TR[1] < p[0] < APSE_U)
        cuts = [TR[1]] + pu + [APSE_U]
        a, b = (TR[1], v), (APSE_U, v)
        inside = ((TR[1] + APSE_U) / 2, VC)
        L = APSE_U - TR[1]
        wins = []
        for i in range(len(cuts) - 1):
            uc, bw = (cuts[i] + cuts[i + 1]) / 2, cuts[i + 1] - cuts[i]
            w = min(4.6, bw - 2.4)
            if w < 1.5:
                continue
            wins.append((uc - TR[1], 23.0, w, 15.5, 3 if w > 3.4 else 1, 1, 'pointed'))
        g1.gwall(G, a, b, inside, CH - 1.0, EAVE, wins, M_WALL, band=[EAVE + 0.1, 22.0], real=lod0)
        if lod0:
            with G.wall(a, b, 0.0, inside=inside):
                g1.balustrade(G, L, EAVE + 0.1, 1.2, M_TRIM, post=0.6, n0=0.0, n1=0.4)
    angs = [-90, -54, -18, 18, 54, 90]
    P = [(APSE_U + APSE_R * math.cos(math.radians(t)), VC + APSE_R * math.sin(math.radians(t))) for t in angs]
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        L = g1.dist(a, b)
        g1.gwall(G, a, b, (APSE_U, VC), CH - 1.0, EAVE, [('c', 23.0, min(2.6, L - 1.0), 15.5, 1, 1, 'pointed')], M_WALL,
                 band=[EAVE + 0.1, 22.0], real=lod0)
        if lod0:
            with G.wall(a, b, 0.0, inside=(APSE_U, VC)):
                g1.balustrade(G, L, EAVE + 0.1, 1.2, M_TRIM, post=0.6, n0=0.0, n1=0.4)
    # střechy
    G.part('strecha_lod')
    roof(G, FAC + 0.5, NAVE_U1 + 0.2, NV0, NV1)
    G.part('strecha_chor')
    roof(G, TR[1] - 0.2, APSE_U, NV0, NV1)
    ring = [(APSE_U + APSE_R * math.cos(math.radians(t)), VC + APSE_R * math.sin(math.radians(t))) for t in angs]
    ye = EAVE - 0.6 * (RIDGE - EAVE) / APSE_R
    apex = (APSE_U, RIDGE, VC)
    Pe = [(APSE_U + (APSE_R + 0.6) * math.cos(math.radians(t)), VC + (APSE_R + 0.6) * math.sin(math.radians(t))) for t in angs]
    for i in range(len(Pe) - 1):
        a, b = Pe[i], Pe[i + 1]
        g1.diamond_slope(G, (a[0], ye, a[1]), (b[0], ye, b[1]), apex, apex, M_ROOF, M_ROOF_L, inside=(APSE_U - 1, EAVE, VC))
    # sanktusník nad křížením
    G.part('sanktusnik')
    c = ((TR[0] + TR[1]) / 2, VC)
    G.prism(ngon(c, 1.7, 8, 22.5), RIDGE - 4.0, 62.0, 'med', top=False)
    if lod0:
        for i in range(8):
            p, q = ngon(c, 1.72, 8, 22.5)[i], ngon(c, 1.72, 8, 22.5)[(i + 1) % 8]
            G.poly_away([(p[0], 56.5, p[1]), (q[0], 56.5, q[1]), (q[0], 60.8, q[1]), (p[0], 60.8, p[1])], 'cerna', (c[0], 58, c[1]))
        G.prism(ngon(c, 1.95, 8, 22.5), 61.6, 62.2, M_TRIM, top=False, bottom=True)
        for i in range(8):
            a = math.radians(22.5 + 45 * i + 22.5)
            p = (c[0] + 1.75 * math.cos(a), c[1] + 1.75 * math.sin(a))
            G.pyramid(ngon(p, 0.16, 4, 45), 62.2, (p[0], 64.0, p[1]), 'zlato')
    kit.spire(G, c, 1.9, 62.2, 79.6, 'med', seg=8, rot=22.5, ball=0.35, cross=0.9, bands=3 if lod0 else 0, m_band='bronz')


# ------------------------------------------------------------------------------------------------ transept a Zlatá brána
def transept(G, ctx):
    lod0 = G.lod == 0
    u0, u1, v0, v1 = TR
    G.part('transept')
    # boční stěny ramen nad kaplemi
    for (va, vb) in ((v0, NV0), (NV1, v1)):
        for uu, ins in ((u0, (u1, (va + vb) / 2)), (u1, (u0, (va + vb) / 2))):
            a, b = (uu, va), (uu, vb)
            L = abs(vb - va)
            y0 = CH - 1.0
            if uu == u0 and va > 0:          # jižní rameno ze západu kryjí přístavky Velké věže (21 m)
                y0 = 20.0
            wins = [] if y0 > 30 else [('c', 24.0, min(4.2, L - 3.0), 14.0, 2, 1, 'pointed')]
            g1.gwall(G, a, b, ins, y0, EAVE, wins, M_WALL, band=[EAVE + 0.1], real=lod0)
            if lod0:
                with G.wall(a, b, 0.0, inside=ins):
                    g1.balustrade(G, L, EAVE + 0.1, 1.2, M_TRIM, post=0.6, n0=0.0, n1=0.4)
    # severní čelo: velké okno a štít
    a, b = (u1, v0), (u0, v0)
    W = u1 - u0
    g1.gwall(G, a, b, ((u0 + u1) / 2, 0), CH - 1.0, EAVE, [('c', 19.0, 6.4, 19.5, 4, 1, 'pointed')], M_WALL,
             band=[EAVE + 0.1], real=lod0)
    with G.wall(a, b, 0.0, inside=((u0 + u1) / 2, 0)):
        kit.gable(G, W, EAVE, RIDGE - EAVE + 0.6, -0.8, 0.0, M_WALL, 'tri', m_trim=M_TRIM, pinnacles=lod0)
        kit.rose(G, W / 2, EAVE + 5.0, 2.2, n=10)
        if lod0:
            kit.crockets(G, (0.3, EAVE + 0.6), (W / 2, RIDGE - 0.4), 7, 0.18, 0.9, M_TRIM)
            kit.crockets(G, (W - 0.3, EAVE + 0.6), (W / 2, RIDGE - 0.4), 7, 0.18, 0.9, M_TRIM)
    # nárožní pilíře čel
    for (uu, vv) in ((u0, v0), (u1, v0), (u0, v1), (u1, v1)):
        g1.pier(G, (uu, vv), 1.8, 1.8, -1.0, EAVE + 1.0, pin_h=7.0 if lod0 else 5.0, m=M_WALL, m_pin=M_TRIM, steps=3)
    # střecha transeptu (hřeben napříč)
    G.part('strecha_transept')
    with G.at(Frame.make(((u0 + u1) / 2, 0, 0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))):
        hw = (u1 - u0) / 2
        roof(G, v0, v1, -hw, hw)
    golden_gate(G)


def golden_gate(G):
    """Jižní čelo transeptu: arkády Zlaté brány, mozaika Posledního soudu, kružbové okno, štít."""
    lod0 = G.lod == 0
    u0, u1, v0, v1 = TR
    G.part('zlata_brana')
    W = u1 - u0
    a, b = (u0, v1), (u1, v1)
    ins = ((u0 + u1) / 2, v1 - 5)
    PV = 2.0                                   # předsíň vystupuje o 2 m
    with G.wall(a, b, 0.0, inside=ins):
        # hlavní stěna čela nad předsíní: okno transeptu
        o = kit.window_outline(W / 2, 20.5, 6.6, 18.5)
        G.wall_with_openings(W, 17.5, EAVE, [o] if lod0 else [], M_WALL, sub=4.0)
        kit.window(G, W / 2, 20.5, 6.6, 18.5, mullions=4, transoms=1, depth=0.8, splay=0.35, hood=lod0)
        G.quad((0, -1.0, 0), (W, -1.0, 0), (W, 17.5, 0), (0, 17.5, 0), M_LOW, sub=4.0)
        kit.gable(G, W, EAVE, RIDGE - EAVE + 0.6, -0.8, 0.0, M_WALL, 'tri', m_trim=M_TRIM, pinnacles=lod0)
        if lod0:
            kit.band_wall(G, W, EAVE + 0.1, 0.6, 0.45, M_TRIM)
            kit.crockets(G, (0.3, EAVE + 0.6), (W / 2, RIDGE - 0.4), 7, 0.18, 0.9, M_TRIM)
            kit.crockets(G, (W - 0.3, EAVE + 0.6), (W / 2, RIDGE - 0.4), 7, 0.18, 0.9, M_TRIM)
            g1.balustrade(G, W, EAVE + 0.1, 1.2, M_TRIM, post=0.6, n0=0.0, n1=0.5)
            kit.rose(G, W / 2, EAVE + 5.0, 2.0, n=8)
        # předsíň: přední stěna v n = PV se třemi arkádami, mozaika nad nimi
        with G.at(Frame.make((0, 0, PV), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            outs = []
            PW = 0.75
            aw = (W - 4 * PW) / 3
            AH = 9.4
            for i in range(3):
                sc = PW + aw / 2 + i * (aw + PW)
                outs.append(kit.window_outline(sc, 0.0, aw, AH, 'pointed', 0.8))
            if lod0:
                for o2 in outs:
                    G.reveal(o2, 0.0, -PV + 0.1, M_LOW)
                    G.poly([(p[0], p[1], -PV + 0.1) for p in o2], 'cerna')
                    kit._band(G, kit.shrink_sy(o2, -0.35), o2, 0.12, ('g1_mozaika_cervena', 0.9), side=True)
                G.wall_with_openings(W, -1.0, 17.5, outs, M_LOW, sub=3.0)
            else:
                G.quad((0, -1.0, 0), (W, -1.0, 0), (W, 17.5, 0), (0, 17.5, 0), M_LOW)
                for o2 in outs:
                    G.poly([(p[0], p[1], 0.06) for p in o2], 'cerna')
            # mozaika Posledního soudu (1370–71): tři zlatá pole s červenými okraji nad arkádami
            yb, yt = AH + 0.3, 17.0
            for k in range(3):
                s0 = PW * 0.5 + k * (aw + PW)
                s1 = s0 + aw + PW
                G.poly([(s0, yb, 0.08), (s1, yb, 0.08), (s1, yt, 0.08), (s0, yt, 0.08)], 'g1_mozaika')
            if not lod0:
                pass
            else:
                kit._band(G, rect(0.15, yb - 0.25, W - 0.15, yt + 0.25), rect(0.35, yb, W - 0.35, yt), 0.12,
                          ('g1_mozaika_cervena', 0.9), side=True)
                rnd = np.random.default_rng(7)
                cols = [('g1_mozaika_modra', 1.15), ('g1_mozaika_cervena', 1.1), ('stuk', 0.95), ('zelen', 1.2),
                        ('g1_mozaika_modra', 0.9), ('omitka_ruzova', 1.0)]
                for k in range(3):
                    s0 = PW * 0.5 + k * (aw + PW)
                    s1 = s0 + aw + PW
                    if k in (0, 2):            # boční pole: okénko nahoře, postavy (vzkříšení / peklo) dole
                        sw = (s0 + s1) / 2 + (-0.5 if k == 0 else 0.5)
                        G.poly([(sw - 0.5, 13.4, 0.1), (sw + 0.5, 13.4, 0.1), (sw + 0.5, 15.4, 0.1), (sw, 16.2, 0.1),
                                (sw - 0.5, 15.4, 0.1)], 'cerna')
                        kit._band(G, [(sw - 0.65, 13.25), (sw + 0.65, 13.25), (sw + 0.65, 15.45), (sw, 16.4), (sw - 0.65, 15.45)],
                                  [(sw - 0.5, 13.4), (sw + 0.5, 13.4), (sw + 0.5, 15.4), (sw, 16.2), (sw - 0.5, 15.4)], 0.12,
                                  M_LOW, side=True)
                        rows = ((yb + 0.3, 7, 1.1), (yb + 1.8, 7, 1.0), (13.6, 2, 1.2))
                    else:                      # střed: Kristus v mandorle, andělé, světci dole
                        cx, cy = (s0 + s1) / 2, 14.6
                        for rr, m in ((1.25, ('g1_mozaika_cervena', 1.0)), (1.05, ('zelen', 1.15)), (0.85, ('g1_mozaika_modra', 1.1))):
                            G.poly([(cx + rr * 0.72 * math.cos(2 * math.pi * i / 14), cy + rr * math.sin(2 * math.pi * i / 14),
                                     0.1 + (1.25 - rr) * 0.02) for i in range(14)], m)
                        G.poly([(cx - 0.3, cy - 0.8, 0.13), (cx + 0.3, cy - 0.8, 0.13), (cx + 0.22, cy + 0.6, 0.13),
                                (cx - 0.22, cy + 0.6, 0.13)], ('omitka_ruzova', 1.05))
                        rows = ((yb + 0.3, 6, 1.4), (yb + 1.95, 6, 1.0), (13.5, 2, 1.0), (15.6, 2, 0.9))
                    for (yy, n, hh) in rows:
                        for j in range(n):
                            if k == 1 and yy > 13:
                                ss = (s0 + s1) / 2 + (-1.7 if j == 0 else 1.7)
                            elif k != 1 and yy > 13:
                                ss = s0 + 0.5 + j * 0.55 if k == 0 else s1 - 0.5 - j * 0.55
                            else:
                                ss = s0 + 0.35 + (s1 - s0 - 0.7) * (j + 0.5) / n
                            G.poly([(ss - 0.17, yy, 0.11), (ss + 0.17, yy, 0.11), (ss + 0.13, yy + hh, 0.11), (ss - 0.13, yy + hh, 0.11)],
                                   cols[int(rnd.integers(0, len(cols)))])
                            G.poly([(p[0], p[1], 0.115) for p in ngon((ss, yy + hh + 0.12), 0.11, 5)], ('omitka_ruzova', 1.0))
                kit.band_wall(G, W, 17.5, 0.5, 0.4, M_LOW)
                g1.balustrade(G, W, 17.5, 1.0, M_LOW, post=0.5, n0=-0.2, n1=0.2)
                # pilíře mezi arkádami s fialami až k balustrádě
                for i in range(4):
                    s = PW / 2 + i * (aw + PW)
                    kit.wall_box(G, s - PW / 2, s + PW / 2, -1.0, AH - 2.0, 0.0, 0.5, M_LOW)
                    kit.wall_box(G, s - 0.14, s + 0.14, AH - 2.0, 16.6, 0.0, 0.3, M_LOW, bottom=False)
                    G.pyramid(ngon((s, 0.15), 0.22, 4, 45), 16.6, (s, 17.6, 0.15), M_LOW)
        # boky předsíně
        if lod0:
            for s in (0.0, W):
                G.poly_away([(s, -1.0, 0.0), (s, -1.0, PV), (s, 17.5, PV), (s, 17.5, 0.0)], M_LOW, (W / 2, 8, 1.0))
            G.poly([(0, 17.5, 0), (W, 17.5, 0), (W, 17.5, PV), (0, 17.5, PV)][::-1], M_ROOF)


# ------------------------------------------------------------------------------------------------ západní průčelí a věže
def west_front(G):
    lod0 = G.lod == 0
    G.part('zapadni_pruceli')
    a, b = (FAC, NV1), (FAC, NV0)
    W = NV1 - NV0
    ins = (10.0, VC)
    with G.wall(a, b, 0.0, inside=ins):
        outs = [kit.window_outline(W / 2, 0.0, 5.4, 13.5, 'pointed', 0.9)]
        rose_c, rose_r = 27.0, 5.3
        G.wall_with_openings(W, -1.0, 19.5, outs if lod0 else [], M_LOW, sub=3.0)
        G.quad((0, 19.5, 0), (W, 19.5, 0), (W, EAVE + 1.0, 0), (0, EAVE + 1.0, 0), M_NEW, sub=3.0)
        if lod0:
            o_in = kit.shrink_sy(outs[0], 0.4)
            G.reveal(outs[0], 0.0, -1.2, M_LOW, inset=0.4)
            o2 = kit.shrink_sy(outs[0], 0.9)
            G.reveal(o_in, -1.2, -2.4, M_LOW, inset=0.5)
            G.poly([(p[0], p[1], -2.4) for p in o2], 'cerna')
            # dvoje bronzová vrata a tympanon s reliéfem
            G.poly([(W / 2 - 2.0, 0.0, -2.35), (W / 2 + 2.0, 0.0, -2.35), (W / 2 + 2.0, 7.0, -2.35), (W / 2 - 2.0, 7.0, -2.35)], 'socha_tmava')
            G.poly([(W / 2 - 2.0, 7.4, -2.33), (W / 2 + 2.0, 7.4, -2.33), (W / 2 + 1.6, 9.6, -2.33), (W / 2 - 1.6, 9.6, -2.33)],
                   (M_TRIM, 1.0))
            # portálový štít (vimperk) nad hlavním portálem s kraby a kruhem
            with G.at(Frame.make((W / 2 - 3.6, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                kit.gable(G, 7.2, 12.8, 7.6, 0.0, 0.55, M_LOW, 'tri', m_trim=M_LOW, pinnacles=True)
                kit.crockets(G, (0.3, 13.0), (3.6, 20.1), 9, 0.15, 0.75, M_TRIM)
                kit.crockets(G, (6.9, 13.0), (3.6, 20.1), 9, 0.15, 0.75, M_TRIM)
                G.poly([(p[0], p[1], 0.6) for p in ngon((3.6, 15.6), 1.2, 12)], (M_TRIM, 0.95))
            # sochy ve výklencích po stranách portálu
            for s in (0.75, W - 0.75):
                for yy in (2.0, 7.2):
                    G.poly([(s - 0.45, yy, 0.05), (s + 0.45, yy, 0.05), (s + 0.45, yy + 3.6, 0.05), (s, yy + 4.2, 0.05),
                            (s - 0.45, yy + 3.6, 0.05)], 'cerna')
                    kit.statue(G, (s, 0.35), yy + 0.1, 3.2, 'socha_tmava', facing=(0, 1))
            g1.balustrade(G, W, 19.6, 1.3, M_LOW, post=0.5, n0=0.0, n1=0.6)
            # lomený rám kolem rozety
            fo = kit.arch_pts(W - 0.6, rose_c, 'pointed', 0.75, n=6, y0=rose_c - rose_r - 1.0, s0=W / 2)
            kit._band(G, kit.shrink_sy(fo, -0.4), fo, 0.35, M_NEW, side=True)
        # rozeta
        kit.rose(G, W / 2, rose_c, rose_r, n=16)
        if lod0:
            kit._band(G, ngon((W / 2, rose_c), rose_r + 0.9, 16), ngon((W / 2, rose_c), rose_r + 0.35, 16), 0.3, M_TRIM, side=True)
            # kružbová galerie nad rozetou a slepé arkády
            g1.balustrade(G, W, 34.0, 1.3, M_TRIM, post=0.5, n0=0.0, n1=0.5)
            for i in range(5):
                s = W * (i + 0.5) / 5
                kit.blind_window(G, s, 35.6, 1.5, 4.6, mullions=0, m_frame=M_TRIM)
            kit.band_wall(G, W, EAVE + 1.0, 0.7, 0.5, M_TRIM)
        # štít
        rise = RIDGE - EAVE + 1.5
        kit.gable(G, W, EAVE + 1.0, rise, -1.0, 0.0, M_NEW, 'tri', m_trim=M_TRIM, pinnacles=lod0)
        kit.blind_window(G, W / 2, EAVE + 3.0, 2.6, 8.0, mullions=1, m_frame=M_TRIM)
        if lod0:
            # kružbový štít: další slepá okna po stranách, husté kraby (foto 00_front)
            for s in (W / 2 - 3.2, W / 2 + 3.2):
                kit.blind_window(G, s, EAVE + 2.4, 1.6, 4.8, mullions=0, m_frame=M_TRIM)
            kit.crockets(G, (0.3, EAVE + 1.6), (W / 2, EAVE + rise - 0.5), 13, 0.2, 1.0, M_TRIM)
            kit.crockets(G, (W - 0.3, EAVE + 1.6), (W / 2, EAVE + rise - 0.5), 13, 0.2, 1.0, M_TRIM)
            # slepé kružby po stranách rozety (celá výška průčelí je členitá)
            for s in (1.1, W - 1.1):
                kit.blind_window(G, s, 20.8, 1.2, 11.5, mullions=0, m_frame=M_TRIM)
                kit.wall_box(G, s - 0.2, s + 0.2, 19.6, EAVE + 1.0, 0.0, 0.35, M_TRIM)
            kit.statue(G, (W / 2, 0.3), EAVE + rise - 0.2, 2.6, 'zlato', facing=(0, 1))


def west_tower(G, name, box):
    lod0 = G.lod == 0
    u0, v0, u1, v1 = box
    c = ((u0 + u1) / 2, (v0 + v1) / 2)
    G.part(name)
    SQ_TOP = 52.0
    stages = [(-1.0, 19.5), (19.5, 28.0), (28.0, 40.0), (40.0, SQ_TOP)]
    rp = kit.ring_pos(rect(u0, v0, u1, v1))
    inner_v = v1 if v1 < 0 else v0           # strana k průčelí (bez oken)
    for k, (ya, yb) in enumerate(stages):
        for i in range(4):
            a, b = rp[i], rp[(i + 1) % 4]
            L = g1.dist(a, b)
            is_inner = abs(a[1] - inner_v) < 0.01 and abs(b[1] - inner_v) < 0.01
            is_east = abs(a[0] - u1) < 0.01 and abs(b[0] - u1) < 0.01
            wins = []
            if is_inner or (is_east and k < 3):
                wins = []
            elif k == 0:
                wins = [('c', 0.0, 3.8, 11.0, 0, 0, 'pointed')] if abs(a[0] - u0) < 0.01 and abs(b[0] - u0) < 0.01 else []
            elif k == 1:
                wins = [('c', 21.0, 2.4, 6.2, 1, 0, 'pointed')]
            elif k == 2:
                wins = [(L / 2 - 1.5, 30.0, 1.9, 8.6, 1, 0, 'pointed'), (L / 2 + 1.5, 30.0, 1.9, 8.6, 1, 0, 'pointed')]
            else:
                wins = [(L / 2 - 1.5, 41.5, 2.0, 9.2, 1, 1, 'pointed'), (L / 2 + 1.5, 41.5, 2.0, 9.2, 1, 1, 'pointed')]
            g1.gwall(G, a, b, c, ya, yb, wins, M_LOW if k == 0 else M_NEW, band=[yb] if lod0 else None, real=lod0)
            if k >= 1 and lod0 and not is_inner:     # štíhlé slepé kružby mezi okny a opěráky (foto 00_front)
                with G.wall(a, b, 0.0, inside=c):
                    hh = yb - ya - 2.2
                    for s_ in ((1.75, L - 1.75) if wins else (L * 0.3, L / 2, L * 0.7)):
                        kit.blind_window(G, s_, ya + 1.0, 0.8, hh, mullions=0, m_frame=M_TRIM)
            if k == 0 and wins and lod0:
                with G.wall(a, b, 0.0, inside=c):
                    o = kit.window_outline(L / 2, 0.0, 3.8, 11.0)
                    G.poly([(p[0], p[1], -0.65) for p in kit.shrink_sy(o, 0.28)], 'socha_tmava')
                    with G.at(Frame.make((L / 2 - 2.6, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                        kit.gable(G, 5.2, 10.6, 6.0, 0.0, 0.5, M_LOW, 'tri', m_trim=M_LOW, pinnacles=True)
                        kit.crockets(G, (0.3, 10.8), (2.6, 16.4), 7, 0.14, 0.65, M_TRIM)
                        kit.crockets(G, (4.9, 10.8), (2.6, 16.4), 7, 0.14, 0.65, M_TRIM)
    # nárožní opěráky
    for i in range(4):
        a, b = rp[i], rp[(i + 1) % 4]
        L = g1.dist(a, b)
        with G.wall(a, b, 0.0, inside=c):
            for s in (0.55, L - 0.55):
                kit.buttress(G, s, 1.1, 1.2, -1.0, 40.0, steps=3, m=M_NEW, m_cap=M_TRIM)
                if lod0:     # hustší fiály a kraby na opěrácích v každém patře (foto 00_front, 03_aerial)
                    for y in (19.5, 28.0, 34.0, 40.0):
                        G.pyramid(ngon((s, 1.0), 0.32, 4, 45), y, (s, y + 2.6, 1.0), M_TRIM)
                    for y in np.arange(20.5, 40.0, 1.6):
                        G.box((s, y, 1.25), (0.22, 0.22, 0.22), M_TRIM)
    # ochoz s balustrádou a nárožní fiály (OSM 40–55 m)
    kit.cornice(G, rect(u0, v0, u1, v1), SQ_TOP + 0.4, 0.9, 0.5, M_TRIM, steps=2 if lod0 else 1)
    if lod0:
        g1.ring_balustrade(G, rect(u0 - 0.3, v0 - 0.3, u1 + 0.3, v1 + 0.3), SQ_TOP + 0.4, 1.2, M_TRIM, post=0.5)
    for (pu, pv) in ((u0 + 0.5, v0 + 0.5), (u1 - 0.5, v0 + 0.5), (u0 + 0.5, v1 - 0.5), (u1 - 0.5, v1 - 0.5)):
        g1.pier(G, (pu, pv), 1.2, 1.2, 40.0, SQ_TOP + 1.0, pin_h=6.0 if lod0 else 4.0, m=M_NEW, m_pin=M_TRIM)
    # osmiboké patro (52–65 m) se štítky (vimperky) a vysokými okny
    G.part(name + '_osmiboke')
    r8 = 3.9
    ring8 = ngon(c, r8, 8, 22.5)
    for i in range(8):
        a, b = ring8[i], ring8[(i + 1) % 8]
        L = g1.dist(a, b)
        g1.gwall(G, a, b, c, SQ_TOP, 65.0, [('c', 54.4, min(1.7, L - 0.7), 8.0, 0, 0, 'pointed')], M_NEW, real=lod0)
        if lod0:
            with G.wall(a, b, 0.0, inside=c):
                kit.gable(G, L, 63.0, 3.2, 0.0, 0.35, M_NEW, 'tri', m_trim=M_TRIM)
                kit.crockets(G, (0.1, 63.2), (L / 2, 66.0), 2, 0.12, 0.6, M_TRIM)
                kit.crockets(G, (L - 0.1, 63.2), (L / 2, 66.0), 2, 0.12, 0.6, M_TRIM)
    for i in range(8):
        p = ring8[i]
        g1.pier(G, p, 0.6, 0.6, SQ_TOP + 1.0, 64.5, pin_h=3.2 if lod0 else 2.0, m=M_NEW, m_pin=M_TRIM, rot=22.5 + 45 * i)
    # jehla s kraby
    G.part(name + '_jehla')
    yt = kit.spire(G, c, r8 * 0.92, 65.0, 84.2, M_NEW, seg=8, rot=22.5, ball=0.3, cross=0.8, bands=4 if lod0 else 0,
                   m_band=(M_NEW, 0.85))
    if lod0:
        for i in range(8):
            a = math.radians(22.5 + 45 * i)
            for j in range(1, 15):
                f = j / 15
                rr = r8 * 0.92 * (1 - f) + 0.12
                y = 65.0 + (84.2 - 65.0) * f
                G.box((c[0] + rr * math.cos(a), y, c[1] + rr * math.sin(a)), (0.32, 0.32, 0.32), M_TRIM)
    return yt


def great_tower(G):
    lod0 = G.lod == 0
    # přízemní přístavky před věží (kaple sv. Václava, předsíň; ~18 m) – zbytek půdorysu OSM „Velká jižní věž“
    G.part('velka_vez_pristavky')
    bu0, bv0, bu1, bv1 = GT_BASE
    cb = ((bu0 + bu1) / 2, (bv0 + bv1) / 2)
    AN = 18.0
    ring = kit.ring_pos(rect(bu0, bv0, bu1, bv1))
    for i in range(4):
        a, b = ring[i], ring[(i + 1) % 4]
        L = g1.dist(a, b)
        south = abs(a[1] - bv1) < 0.01 and abs(b[1] - bv1) < 0.01
        west = abs(a[0] - bu0) < 0.01 and abs(b[0] - bu0) < 0.01
        if not (south or west):
            continue                          # sever: loď, východ: transept
        if south:
            wins = [(abs(u - a[0]), 4.0, 2.6, 9.5, 1, 1, 'pointed') for u in (31.5, 39.0, 46.4)]
        else:
            wins = [(abs(v - a[1]), 4.0, 2.4, 9.5, 1, 1, 'pointed') for v in (15.0, 28.5)]
        g1.gwall(G, a, b, cb, -1.0, AN, wins, M_LOW, band=[AN + 0.1, 2.8], real=lod0)
        with G.wall(a, b, 0.0, inside=cb):
            for s in (0.7, L - 0.7):
                kit.buttress(G, s, 1.4, 1.6, -1.0, AN - 0.5, steps=2, m=M_LOW, m_cap=M_TRIM, pin_h=3.8 if lod0 else 0)
            if lod0:
                g1.balustrade(G, L, AN + 0.1, 1.1, M_TRIM, post=0.55, n0=0.0, n1=0.4)
    kit.roof_ring(G, rect(bu0, bv0, bu1, bv1), AN + 0.1, 3.5, M_ROOF, inset=3.0, overhang=0.2)
    # gotický dřík 20 × 20 m do 57 m (střed pod helmicí, OSM w/462765681)
    G.part('velka_vez')
    u0, v0, u1, v1 = GT_BODY
    c = GT_C
    rp = kit.ring_pos(rect(u0, v0, u1, v1))
    TOP = 56.0
    for i in range(4):
        a, b = rp[i], rp[(i + 1) % 4]
        L = g1.dist(a, b)
        south = abs(a[1] - v1) < 0.01 and abs(b[1] - v1) < 0.01
        north = abs(a[1] - v0) < 0.01 and abs(b[1] - v0) < 0.01
        west = abs(a[0] - u0) < 0.01 and abs(b[0] - u0) < 0.01
        if south:
            wins = [('c', 19.5, 6.6, 20.5, 3, 2, 'pointed')]
        elif north:
            wins = []
        else:
            wins = [('c', 21.0, 3.2, 17.0, 1, 1, 'pointed')]
        g1.gwall(G, a, b, c, AN - 1.0, 40.5, wins, M_WALL, band=[40.5, 30.0], real=lod0)
        # zvonové patro s ciferníkem uprostřed (jih a západ) a dvojicí oken po stranách
        wins2 = [(L / 2 - 4.7, 42.0, 2.0, 11.5, 1, 1, 'pointed'), (L / 2 + 4.7, 42.0, 2.0, 11.5, 1, 1, 'pointed')]
        g1.gwall(G, a, b, c, 40.5, TOP, wins2, M_WALL, band=[TOP], real=lod0)
        with G.wall(a, b, 0.0, inside=c):
            for s in (0.8, L - 0.8):
                kit.buttress(G, s, 1.7, 1.8, AN - 1.0, TOP - 2.0, steps=4, m=M_WALL, m_cap=M_TRIM, pin_h=4.8 if lod0 else 0)
            if south and lod0:                 # zlatá mříž (renesanční, 1560) přes velké okno
                s_c = L / 2
                for k in range(10):
                    yy = 21.0 + k * 1.9
                    kit.wall_box(G, s_c - 3.0, s_c + 3.0, yy, yy + 0.18, 0.02, 0.18, 'zlato', ends=False)
                for k in range(7):
                    ss = s_c - 2.7 + k * 0.9
                    kit.wall_box(G, ss - 0.06, ss + 0.06, 20.0, 37.5, 0.02, 0.18, 'zlato', top=False, bottom=False)
            if south or west:
                kit.dial(G, L / 2, 49.0, 2.4, m_face='cerna', m_ring='zlato', m_hand='zlato', t=(10, 10))
                if lod0:
                    kit._band(G, ngon((L / 2, 49.0), 3.0, 16), ngon((L / 2, 49.0), 2.65, 16), 0.14, M_TRIM, side=True)
    kit.cornice(G, rect(u0, v0, u1, v1), TOP + 0.4, 0.9, 0.6, M_TRIM, steps=2 if lod0 else 1)
    # renesanční patro (Wohlmut) 16 × 16 m: světlý kámen, řada půlkruhových okének, římsa
    G.part('velka_vez_ochoz')
    s0, t0, s1, t1 = GT[0] + 0.3, GT[1] + 0.3, GT[2] - 0.3, GT[3] - 0.3
    YS = 63.5
    rq = kit.ring_pos(rect(s0, t0, s1, t1))
    for i in range(4):
        a, b = rq[i], rq[(i + 1) % 4]
        L = g1.dist(a, b)
        with G.wall(a, b, 0.0, inside=c):
            G.quad((0, TOP + 0.4, 0), (L, TOP + 0.4, 0), (L, YS, 0), (0, YS, 0), 'g1_vit_renes', sub=4.0)
            g1.window_row(G, L, 59.0, 1.1, 2.9, 6, margin=1.6, kind='round', m_frame='g1_vit_renes', sill=False)
            g1.pilaster_row(G, [0.4, L - 0.4], TOP + 0.4, YS - 0.3, w=0.8, d=0.3, m='g1_vit_renes')
    kit.cornice(G, rect(s0, t0, s1, t1), YS + 0.3, 0.8, 0.55, 'g1_vit_renes', steps=2 if lod0 else 1)
    if lod0:
        g1.ring_balustrade(G, rect(s0 - 0.4, t0 - 0.4, s1 + 0.4, t1 + 0.4), YS + 0.3, 1.0, 'g1_vit_renes', post=0.5)
    for (pu, pv) in ((s0 + 1.7, t0 + 1.7), (s1 - 1.7, t0 + 1.7), (s0 + 1.7, t1 - 1.7), (s1 - 1.7, t1 - 1.7)):
        cc = (pu, pv)
        G.prism(ngon(cc, 1.5, 8, 22.5), YS + 0.3, 68.4, 'g1_vit_renes', top=False)
        if lod0:
            for k in range(0, 8, 2):
                p, q = ngon(cc, 1.52, 8, 22.5)[k], ngon(cc, 1.52, 8, 22.5)[k + 1]
                G.poly_away([(p[0], 65.2, p[1]), (q[0], 65.2, q[1]), (q[0], 67.6, q[1]), (p[0], 67.6, p[1])], 'cerna',
                            (cc[0], 66, cc[1]))
        G.prism(ngon(cc, 1.7, 8, 22.5), 68.4, 68.8, M_TRIM, top=False, bottom=True)
        kit.onion(G, cc, 1.65, 68.8, 3.4, 'med', seg=10, ball=0.22)
        if lod0:
            G.box((cc[0], 72.6, cc[1]), (0.1, 0.9, 0.1), 'zlato')
    # barokní helmice (Pacassi, 1770) s lucernou
    G.part('velka_vez_helmice')
    seg = 8 if G.lod == 0 else 8
    G.prism(ngon(c, 6.1, 8, 22.5), 63.5, 64.6, 'g1_vit_renes', top=False)   # sokl helmice (OSM kopule 62–65)
    prof = [(6.25, 64.6), (6.45, 65.6), (6.3, 67.0), (5.7, 68.8), (4.6, 70.8), (3.3, 72.6), (2.4, 74.0), (2.1, 74.8)]
    G.lathe(c, prof, 'med', seg=seg, rot=22.5, cap=True)
    if lod0:     # vikýře s okénky v dolní části helmice (čtyři strany)
        for k in range(4):
            a = math.radians(22.5 + 45 * (2 * k) + 22.5)
            e = np.array([math.cos(a), math.sin(a)])
            t = np.array([-e[1], e[0]])
            p0 = np.asarray(c) + e * 6.0
            A, B = tuple(p0 - t * 0.9), tuple(p0 + t * 0.9)
            with G.wall(A, B, 0.0, inside=c):
                G.poly([(0.2, 65.2, 0.0), (1.6, 65.2, 0.0), (1.6, 67.4, 0.0), (0.9, 68.3, 0.0), (0.2, 67.4, 0.0)], 'stuk')
                G.poly([(0.5, 65.6, 0.03), (1.3, 65.6, 0.03), (1.3, 67.1, 0.03), (0.5, 67.1, 0.03)], 'cerna')
    # lucerna (otevřená arkáda), druhá báň, jehla a korunka
    yl = 74.8
    G.prism(ngon(c, 2.0, 8, 22.5), yl, yl + 4.6, 'med', top=False)
    if lod0:
        for k in range(8):
            p, q = ngon(c, 2.02, 8, 22.5)[k], ngon(c, 2.02, 8, 22.5)[(k + 1) % 8]
            pm = (np.asarray(p) * 0.78 + np.asarray(q) * 0.22)
            qm = (np.asarray(p) * 0.22 + np.asarray(q) * 0.78)
            G.poly_away([(pm[0], yl + 0.8, pm[1]), (qm[0], yl + 0.8, qm[1]), (qm[0], yl + 3.8, qm[1]), (pm[0], yl + 3.8, pm[1])],
                        'cerna', (c[0], yl + 2, c[1]))
    G.prism(ngon(c, 2.4, 8, 22.5), yl + 4.6, yl + 5.1, 'med', top=False, bottom=True)
    prof2 = [(2.3, yl + 5.1), (2.7, yl + 6.4), (2.4, yl + 7.6), (1.5, yl + 8.8), (0.7, yl + 9.8), (0.42, yl + 10.6)]
    G.lathe(c, prof2, 'med', seg=seg, rot=22.5, cap=True)
    ys = yl + 10.6
    G.prism(ngon(c, 0.42, 8, 22.5), ys, ys + 2.2, 'med', top=False)
    kit.onion(G, c, 0.85, ys + 2.2, 3.0, 'med', seg=8, ball=0.0)
    G.sphere((c[0], ys + 5.7, c[1]), 0.5, 'zlato', seg=8, rings=4)
    # pozlacená korunka a lev na vrcholu (zjednodušeně: koruna + hrot)
    G.lathe(c, [(0.55, ys + 6.1), (0.75, ys + 6.8), (0.45, ys + 7.1)], 'zlato', seg=8, cap=True)
    G.pyramid(ngon(c, 0.22, 4, 45), ys + 7.1, (c[0], 98.6, c[1]), 'zlato')


# ------------------------------------------------------------------------------------------------ build
def build(G, ctx):
    g1.GWALL_TRIM = M_TRIM
    _build(G, ctx)
    g1.GWALL_TRIM = None


def _build(G, ctx):
    with G.at(AX.frame()):
        chapels(G, ctx)
        buttresses(G, ctx)
        clerestory(G, ctx)
        transept(G, ctx)
        west_front(G)
        west_tower(G, 'vez_zapad_sever', TOW_N)
        west_tower(G, 'vez_zapad_jih', TOW_S)
        great_tower(G)
