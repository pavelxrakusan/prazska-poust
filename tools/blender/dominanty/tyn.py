"""Týnský chrám (kostel Matky Boží před Týnem) s Týnskou školou a domy bloku na Staroměstském náměstí.

Rozměry a půdorys: dnešní model (OSM building:part, RÚIAN) v tools/blender/dominanty/data/tyn.json (footprints.py).
Osy chrámu: u od západního průčelí (Staroměstské náměstí) k presbytáři na východ, osa je stočená o −9,9° (k severu),
v napříč k jihu, y nahoru (m nad origin, pata chrámu ~0,2–1,7 m).
- Věže 80 m (dřík do 55 m, břidlicová helmice s 4 nárožními a 4 středními věžičkami, zlaté makovice; severní
  věž „Eva“ je o něco užší než jižní „Adam“).
- Trojlodí: hlavní loď 11,7 m (okap 33,5 m, hřeben 49 m, velmi strmá břidlicová střecha s vikýřky a sanktusníkem),
  boční lodě 9,5 m (okap 17,5 m, pultové střechy), opěráky s fiálami, lomená okna s kružbami, polygonální presbytář.
- Západní štít mezi věžemi se zlatou Madonou se svatozáří ve výklenku, velké západní okno.
- Týnská škola před chrámem: podloubí (lomené arkády) do náměstí a dva benátské štíty, za ní domy U Bílého jednorožce,
  Týnská fara, U Černého slona a další (bloky s okny a valbovými střechami podle RÚIAN).
"""
import math

import numpy as np

import kit
from kit import Frame, ngon, rect, window, window_outline

ID = 'tyn'
BUDGET = 60000
SOURCE = 'vlastní model (tools/blender/dominanty/tyn.py); půdorys a výšky podle OpenStreetMap (building:part) a RÚIAN'
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; vlastní model podle půdorysu a výšek'

AX_O = (-13.63, -1.21)       # počátek os chrámu (střed západního líce věží), lokální x, z
AX_DEG = -9.87               # natočení osy u od +x (k severu)

# hlavní loď a věže (u, v)
NV0, NV1 = -6.1, 5.6
VC = (NV0 + NV1) / 2
NAVE_EAVE, NAVE_RIDGE = 33.5, 49.0
APSE_U = 50.3
APSE_R = (NV1 - NV0) / 2
AISLE_N, AISLE_S = -15.6, 14.7
AISLE_EAVE, AISLE_TOP = 17.5, 25.0
AISLE_END = 51.2
TOWERS = {'vez_sever': (0.0, -14.7, 9.5, -5.7), 'vez_jih': (0.0, 5.4, 9.9, 14.8)}
SHAFT = 51.0          # ochoz věží podle fotky 00 (≈ výška vrcholu štítu lodi)
SPIRE_TIP = 79.1
BUT_N = [15.2, 23.4, 30.8, 37.9, 45.1]
BUT_S = [15.7, 23.2, 30.5, 48.0]
CHAPEL = (36.6, 14.7, 45.4, 21.6)

# pohledy pro náhledy z Blenderu (target lokálně ve hře x, y, z; az odkud: 0 sever, 90 východ, 180 jih, 270 západ)
VIEWS = {
    'namesti': dict(target=(-20.0, 34.0, 0.0), az=262, el=9, dist=175, lens=40),      # ze Staroměstského náměstí
    'bok': dict(target=(12.0, 30.0, -8.0), az=20, el=16, dist=190, lens=45),          # od severu (Štupartská/Týnská)
    'shora': dict(target=(5.0, 20.0, 0.0), az=215, el=42, dist=250, lens=45),          # šikmo shora od jihozápadu
    'vez': dict(target=(-9.0, 60.0, -3.0), az=250, el=8, dist=95, lens=55),           # detail věží a Madony
}
# srovnání s fotkami (.cache/ref/dominanty/tyn/<jméno>.jpg, Wikimedia Commons, CC BY-SA, jen lokálně): pohled jako fotka
# (01_front je interiér a 03_detail severní portál: bez pohledu, přeskočí se)
REFS = {
    '00_front': dict(target=(-13.0, 45.0, -1.0), az=260, el=-13, dist=185, lens=70),    # z náměstí, teleobjektiv
    '02_aerial': dict(target=(10.0, 40.0, 0.0), az=45, el=7, dist=340, lens=100),        # od Prašné brány k západu
    '04_detail': dict(target=(-13.5, 44.0, -1.2), az=260, el=-22, dist=70, lens=150),   # štít s Madonou
}


def U(u, v):
    """(u, v) chrámu -> lokální (x, z)."""
    a = math.radians(AX_DEG)
    return (AX_O[0] + u * math.cos(a) - v * math.sin(a), AX_O[1] + u * math.sin(a) + v * math.cos(a))


def UV(x, z):
    a = math.radians(AX_DEG)
    dx, dz = x - AX_O[0], z - AX_O[1]
    return (dx * math.cos(a) + dz * math.sin(a), -dx * math.sin(a) + dz * math.cos(a))


# ------------------------------------------------------------------------------------------------ chrám
def nave(G):
    G.part('lod_hlavni')
    lod0 = G.lod == 0
    # severní a jižní zeď lodi nad střechami bočních lodí (klerestorium)
    bays = [19.3, 27.1, 34.35, 41.5, 47.4]
    for v, inside in ((NV0, (20, 0)), (NV1, (20, 0))):
        a, b = (9.7, v), (APSE_U, v)
        with G.wall(a, b, 0.0, inside=inside):
            L = APSE_U - 9.7
            s0 = 0.0 if a[0] < b[0] else 0.0
            ss = [(x - 9.7) if v == NV1 else (APSE_U - x) for x in bays]
            outs = [window_outline(s, 26.0, 2.3, 6.4) for s in ss]
            G.wall_with_openings(L, 22.5, NAVE_EAVE, outs if lod0 else [], 'kamen_patina')
            for s in ss:
                window(G, s, 26.0, 2.3, 6.4, mullions=1, depth=0.55, splay=0.25)
            if lod0:
                kit.band_wall(G, L, NAVE_EAVE + 0.1, 0.7, 0.5, 'kamen_patina_svetly')
    # presbytář (5/10 polygon)
    G.part('presbytar')
    angs = [-90, -54, -18, 18, 54, 90]
    P = [(APSE_U + APSE_R * math.cos(math.radians(t)), VC + APSE_R * math.sin(math.radians(t))) for t in angs]
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        with G.wall(a, b, 0.0, inside=(APSE_U, VC)):
            o = [window_outline(L / 2, 6.0, 2.0, 24.0)]
            G.wall_with_openings(L, 0.0, NAVE_EAVE, o if lod0 else [], 'kamen_patina')
            window(G, L / 2, 6.0, 2.0, 24.0, mullions=1, transoms=2, depth=0.6, splay=0.22)
            if lod0:
                kit.band_wall(G, L, NAVE_EAVE + 0.1, 0.7, 0.5, 'kamen_patina_svetly')
                kit.band_wall(G, L, 5.0, 0.4, 0.3, 'kamen_patina_svetly')
        # radiální opěráky ve vrcholech
        if 0 < i:
            c = a
            d = np.array([c[0] - APSE_U, c[1] - VC])
            d /= np.linalg.norm(d)
            t = np.array([-d[1], d[0]])
            p0 = (c[0] - t[0] * 0.01, c[1] - t[1] * 0.01)
            p1 = (c[0] + t[0] * 0.01, c[1] + t[1] * 0.01)
            with G.at(Frame.make((c[0], 0, c[1]), (t[0], 0, t[1]), (0, 1, 0), (d[0], 0, d[1]))):
                kit.buttress(G, 0.0, 1.3, 2.2, 0.0, 27.0, steps=3, m='kamen_patina', pin_h=4.5 if lod0 else 0)
    # střecha hlavní lodi + valba presbytáře
    G.part('strecha_lod')
    kit.roof_gable(G, 0.4, APSE_U, NV0, NV1, NAVE_EAVE, NAVE_RIDGE, 'tasky_tmave', overhang=0.5, courses=16 if lod0 else 1,
                   sub=6.0, m_ridge='tasky')   # podle fotek: loď kryjí tmavé pálené tašky, ne břidlice
    apex = (APSE_U, NAVE_RIDGE, VC)
    Pe = [(APSE_U + (APSE_R + 0.5) * math.cos(math.radians(t)), VC + (APSE_R + 0.5) * math.sin(math.radians(t))) for t in angs]
    ye = NAVE_EAVE - 0.5 * (NAVE_RIDGE - NAVE_EAVE) / APSE_R
    nc = 16 if lod0 else 1
    for i in range(len(Pe) - 1):
        a, b = Pe[i], Pe[i + 1]
        for k in range(nc):
            t0, t1 = k / nc, (k + 1) / nc
            q = []
            for (pp, tt) in ((a, t0), (b, t0), (b, t1), (a, t1)):
                q.append((pp[0] + (apex[0] - pp[0]) * tt, ye + (apex[1] - ye) * tt, pp[1] + (apex[2] - pp[1]) * tt))
            if t1 >= 1:
                q = q[:3]
            sh = (1.0 + 0.055 * math.sin(k * 2.4 + 0.7) - (0.04 if k % 2 else 0.0)) if lod0 else 1.0
            G.poly_away(q, ('tasky_tmave', sh), (APSE_U - 3, NAVE_EAVE, VC))
    # vikýřky na střeše lodi
    if lod0:
        G.part('vikyre')
        half = (NV1 - NV0) / 2
        for row, (yb, us) in enumerate(((36.0, np.linspace(6, 46, 8)), (40.5, np.linspace(9, 43, 6)), (44.6, np.linspace(13, 39, 4)))):
            for side in (0, 1):
                f = (yb - NAVE_EAVE) / (NAVE_RIDGE - NAVE_EAVE)
                vf = NV0 + half * f if side == 0 else NV1 - half * f
                for u in us:
                    a, b = (u - 0.6, vf), (u + 0.6, vf)
                    with G.wall(a, b, 0.0, inside=(u, VC)):
                        kit.lucarne(G, 0.6, yb, 1.0, 1.1, 0.7, 1.4, m_roof='tasky_tmave', m_front='tasky')
        # sanktusník na hřebeni
        G.part('sanktusnik')
        c = (41.2, VC)
        G.prism(ngon(c, 0.85, 8, 22.5), NAVE_RIDGE - 2.0, NAVE_RIDGE + 2.6, 'bridlice_svetla', top=False)
        for i in range(0, 8, 2):
            p, q = ngon(c, 0.87, 8, 22.5)[i], ngon(c, 0.87, 8, 22.5)[i + 1]
            G.poly_away([(p[0], NAVE_RIDGE + 0.6, p[1]), (q[0], NAVE_RIDGE + 0.6, q[1]), (q[0], NAVE_RIDGE + 2.2, q[1]),
                         (p[0], NAVE_RIDGE + 2.2, p[1])], 'cerna', (c[0], NAVE_RIDGE + 1, c[1]))
        kit.spire(G, c, 1.05, NAVE_RIDGE + 2.6, 55.2, 'bridlice', seg=8, ball=0.25, cross=0.6)


def aisles(G):
    lod0 = G.lod == 0
    for name, vo, vin, buts, tower_end in (('lod_severni', AISLE_N, NV0, BUT_N, 9.5), ('lod_jizni', AISLE_S, NV1, BUT_S, 9.9)):
        G.part(name)
        sgn = -1 if vo < 0 else 1
        u_start, u_end = tower_end, AISLE_END
        inside = ((u_start + u_end) / 2, (vo + vin) / 2)
        # vnější zeď s okny mezi opěráky
        cuts = [u_start] + buts + [u_end]
        if name == 'lod_jizni':
            cuts = [u_start] + [b for b in buts if b < CHAPEL[0]] + [CHAPEL[0], CHAPEL[2]] + [b for b in buts if b > CHAPEL[2]] + [u_end]
        bays = [((cuts[i] + cuts[i + 1]) / 2, cuts[i + 1] - cuts[i]) for i in range(len(cuts) - 1)]
        a, b = (u_start, vo), (u_end, vo)
        with G.wall(a, b, 0.0, inside=inside):
            L = u_end - u_start
            fl = (lambda u: u - u_start) if sgn > 0 else (lambda u: u_end - u)
            outs, wins = [], []
            for uc, bw in bays:
                if name == 'lod_jizni' and CHAPEL[0] - 0.1 <= uc <= CHAPEL[2] + 0.1:
                    continue
                w = min(3.0, bw - 2.2)
                if w < 1.2:
                    continue
                wins.append((fl(uc), w))
                outs.append(window_outline(fl(uc), 4.2, w, 11.0))
            G.wall_with_openings(L, 0.0, AISLE_EAVE, outs if lod0 else [], 'kamen_patina')
            for s, w in wins:
                window(G, s, 4.2, w, 11.0, mullions=2 if w > 2.4 else 1, transoms=1, depth=0.6, splay=0.25, hood=lod0)
            if lod0:
                kit.band_wall(G, L, AISLE_EAVE + 0.1, 0.6, 0.45, 'kamen_patina_svetly')
                kit.band_wall(G, L, 3.6, 0.35, 0.25, 'kamen_patina_svetly')
            for bu in buts:
                kit.buttress(G, fl(bu), 1.6, 1.8, 0.0, AISLE_EAVE - 0.5, steps=2, pin_h=4.2 if lod0 else 1.5)
            kit.buttress(G, fl(u_end) + (0.8 if sgn < 0 else -0.8), 1.6, 1.8, 0.0, AISLE_EAVE - 0.5, steps=2,
                         pin_h=4.2 if lod0 else 1.5)
        # východní čelo boční lodi
        a2, b2 = (u_end, vo), (u_end, vin)
        with G.wall(a2, b2, 0.0, inside=(u_end - 3, (vo + vin) / 2)):
            L2 = abs(vo - vin)
            G.quad((0, 0, 0), (L2, 0, 0), (L2, AISLE_EAVE, 0), (0, AISLE_EAVE, 0), 'kamen_patina', sub=4.0)
            kit.blind_window(G, L2 / 2, 4.2, 2.6, 11.0, mullions=1)
        tri_pts = [(u_end, AISLE_EAVE, vo), (u_end, AISLE_EAVE, vin), (u_end, AISLE_TOP + 0.3, vin)]
        G.poly_away(tri_pts, 'kamen_patina', (u_end - 3, 20, (vo + vin) / 2))
        # pultová střecha
        G.part(name.replace('lod_', 'strecha_'))
        kit.roof_shed(G, u_start, u_end + 0.3, vo, vin, AISLE_EAVE, AISLE_TOP, 'tasky_tmave', overhang=0.5,
                      courses=7 if lod0 else 1, sub=6.0)
    # jižní kaple
    G.part('kaple')
    u0, v0, u1, v1 = CHAPEL
    ring = rect(u0, v0 - 0.3, u1, v1)
    for a, b, L, ins in kit.outline_walls(G, ring, 0.0, 15.5, 'kamen_patina', skip=lambda a, b: abs(a[1] - (v0 - 0.3)) < 0.01 and abs(b[1] - (v0 - 0.3)) < 0.01):
        with G.wall(a, b, 0.0, inside=ins):
            if L > 6:
                for s in (L * 0.3, L * 0.7):
                    kit.blind_window(G, s, 4.0, 2.0, 9.0, mullions=1)
            if lod0:
                kit.band_wall(G, L, 15.6, 0.5, 0.4, 'kamen_patina_svetly')
    # střecha kaple: sedlová s hřebenem napříč (k jihu), štít do jihu
    with G.at(Frame.make(((u0 + u1) / 2, 0, v0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))):
        hw = (u1 - u0) / 2
        kit.roof_gable(G, -0.3, v1 - v0, -hw, hw, 15.5, 21.5, 'tasky_tmave', overhang=0.4, courses=6 if lod0 else 1,
                       m_gable=None)
    with G.wall((u1, v1), (u0, v1), 15.5, inside=((u0 + u1) / 2, v1 - 2)):
        pts = kit.gable(G, u1 - u0, 0.0, 6.2, -0.4, 0.3, 'kamen_patina', 'tri', m_trim='kamen_patina_svetly', pinnacles=lod0)
        kit.rose(G, (u1 - u0) / 2, 2.4, 1.2, n=8) if lod0 else None
        if lod0:
            kit.crockets(G, (0, 0.2), ((u1 - u0) / 2, 6.0), 4, 0.15, 0.7, 'kamen_patina_svetly')
            kit.crockets(G, (u1 - u0, 0.2), ((u1 - u0) / 2, 6.0), 4, 0.15, 0.7, 'kamen_patina_svetly')


def west_front(G):
    """Západní štít mezi věžemi: velké okno, štít s kraby a zlatou Madonou ve výklenku."""
    lod0 = G.lod == 0
    G.part('stit_zapad')
    a, b = (-0.6, 5.4), (-0.6, -5.7)
    with G.wall(a, b, 0.0, inside=(5.0, 0.0)):
        L = 11.1
        o = window_outline(L / 2, 18.5, 4.6, 13.0)
        G.wall_with_openings(L, 0.0, NAVE_EAVE, [o] if lod0 else [], 'kamen_patina')
        window(G, L / 2, 18.5, 4.6, 13.0, mullions=3, transoms=1, depth=0.8, splay=0.35, hood=lod0)
        rise = NAVE_RIDGE + 0.9 - NAVE_EAVE
        kit.gable(G, L, NAVE_EAVE, rise, -1.0, 0.0, 'kamen_patina', 'tri', m_trim='kamen_patina_svetly', pinnacles=lod0)
        if lod0:
            kit.band_wall(G, L, NAVE_EAVE + 0.2, 0.7, 0.5, 'kamen_patina_svetly')
            kit.crockets(G, (0.3, NAVE_EAVE + 0.6), (L / 2, NAVE_EAVE + rise - 0.6), 6, 0.18, 0.9, 'kamen_patina_svetly')
            kit.crockets(G, (L - 0.3, NAVE_EAVE + 0.6), (L / 2, NAVE_EAVE + rise - 0.6), 6, 0.18, 0.9, 'kamen_patina_svetly')
            # slepé kružby po stranách výklenku
            for s in (L / 2 - 2.9, L / 2 + 2.9):
                ob = kit.arch_pts(1.5, 39.2, 'pointed', 1.0, n=4, y0=34.4, s0=s)
                ib = kit.shrink_sy(ob, 0.2)
                kit._band(G, ob, ib, 0.14, 'kamen_patina_svetly', side=True)
        # Madona se svatozáří vysoko na ploše štítu (fotka 04): pod ní slepá kružba a konzola, bez výklenku
        G.part('madona')
        s = L / 2
        if lod0:
            ob = kit.arch_pts(1.2, 46.4, 'pointed', 1.0, n=4, y0=44.6, s0=s)
            kit._band(G, ob, kit.shrink_sy(ob, 0.18), 0.12, 'kamen_patina_svetly', side=True)
            kit.wall_box(G, s - 0.9, s + 0.9, 39.9, 40.4, 0.0, 0.7, 'kamen_patina_svetly')
        kit.statue(G, (s, 0.45), 40.4, 3.4, 'zlato', halo=1.6, facing=(0, 1))
        if lod0:
            G.part('stit_kriz')
            yk = NAVE_EAVE + rise
            kit.wall_box(G, s - 0.14, s + 0.14, yk - 0.2, yk + 4.6, -0.64, -0.36, 'cerna')
            kit.wall_box(G, s - 1.6, s + 1.6, yk + 2.7, yk + 3.0, -0.62, -0.38, 'cerna')
            for k, (ds, h) in enumerate(((1.6, 7.5), (3.2, 6.0), (4.6, 4.6))):
                for sg in (-1, 1):
                    ss = s + sg * ds
                    y0 = NAVE_EAVE + rise * (1 - ds / (L / 2)) - 0.8
                    kit.pinnacle(G, (ss, 0.25), 0.3, y0, h, 'kamen_patina_svetly', seg=4)


def tower(G, name, box):
    """Věž: dřík ve 5 patrech s římsami, nárožní opěráky, lomená okna, helmice se 4 nárožními a 4 středními věžičkami."""
    lod0 = G.lod == 0
    u0, v0, u1, v1 = box
    c = ((u0 + u1) / 2, (v0 + v1) / 2)
    G.part(name)
    stages = [(0.0, 15.0), (15.0, 27.0), (27.0, 38.0), (38.0, SHAFT)]
    inset = 0.0
    for k, (ya, yb) in enumerate(stages):
        ring = rect(u0 + inset, v0 + inset, u1 - inset, v1 - inset)
        rp = kit.ring_pos(ring)
        for i in range(4):
            a, b = rp[i], rp[(i + 1) % 4]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            with G.wall(a, b, 0.0, inside=c):
                outs = []
                wins = []
                if k == 2:
                    wins = [(L / 2, 32.6, 0.9, 1.5)]
                elif k == 3:   # zvonové patro (fotka 00): malé okénko nad ochozem, nad ním jedno lomené okno
                    wins = [(L / 2, 38.8, 2.0, 6.0), (L / 2, 46.6, 0.8, 1.3)]
                elif k == 1:
                    wins = [(L / 2, 19.5, 1.0, 3.6)]
                outs = [window_outline(s, y, w, h) for s, y, w, h in wins]
                G.wall_with_openings(L, ya, yb, outs if lod0 else [], 'kamen_patina_tmavy', sub=4.0)
                for s, y, w, h in wins:
                    window(G, s, y, w, h, mullions=1 if w >= 1.4 else 0, depth=0.7, splay=0.25,
                           m_glass='cerna' if k >= 3 else 'sklo', tracery=w >= 1.4)
        if k > 0:
            kit.cornice(G, ring, ya + 0.15, 0.55, 0.35, 'kamen_patina_svetly', steps=1 if not lod0 else 2)
        inset += 0.1
    # ochoz s balustrádou na úrovni okapu lodi (fotka 00: výrazná vodorovná linie přes věže i štít)
    if lod0:
        rpg = kit.ring_pos(rect(u0 - 1.0, v0 - 1.0, u1 + 1.0, v1 + 1.0))
        for i in range(4):
            a, b = rpg[i], rpg[(i + 1) % 4]
            Lg = math.hypot(b[0] - a[0], b[1] - a[1])
            with G.wall(a, b, 0.0, inside=c):
                kit.wall_box(G, 0.0, Lg, 33.2, 34.0, -1.2, 0.0, 'kamen_patina_svetly')          # konzolová deska
                kit.wall_box(G, 0.0, Lg, 34.0, 35.1, -0.25, 0.0, 'kamen_patina_tmavy', bottom=False)  # zábradlí
                for j in range(1, 8):
                    sj = Lg * j / 8
                    G.poly([(sj - 0.25, 34.15, 0.02), (sj + 0.25, 34.15, 0.02), (sj + 0.25, 34.6, 0.02), (sj, 34.95, 0.02),
                            (sj - 0.25, 34.6, 0.02)], 'cerna')
    # nárožní opěráky (do 38 m, odstupňované)
    rp = kit.ring_pos(rect(u0, v0, u1, v1))
    for i in range(4):
        a, b = rp[i], rp[(i + 1) % 4]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        with G.wall(a, b, 0.0, inside=c):
            for s in (0.65, L - 0.65):
                kit.buttress(G, s, 1.3, 1.0, 0.0, 38.0, steps=3, m='kamen_patina_tmavy')
    # korunní římsa a ochoz
    top = rect(u0 + inset, v0 + inset, u1 - inset, v1 - inset)
    kit.cornice(G, top, SHAFT + 0.4, 0.9, 0.55, 'kamen_patina_svetly', steps=2 if lod0 else 1)
    # ochoz s kamenným zábradlím nad korunní římsou (fotka 00: kružbová balustráda mezi nárožními věžičkami)
    if lod0:
        rpt = kit.ring_pos(rect(u0 + inset - 0.45, v0 + inset - 0.45, u1 - inset + 0.45, v1 - inset + 0.45))
        for i in range(4):
            a, b = rpt[i], rpt[(i + 1) % 4]
            Lp = math.hypot(b[0] - a[0], b[1] - a[1])
            with G.wall(a, b, 0.0, inside=c):
                kit.wall_box(G, 0.0, Lp, SHAFT + 0.9, SHAFT + 2.0, -0.3, 0.0, 'kamen_patina_tmavy', bottom=False)
                for j in range(1, 7):   # slepé kružby v zábradlí
                    sj = Lp * j / 7
                    G.poly([(sj - 0.28, SHAFT + 1.1, 0.02), (sj + 0.28, SHAFT + 1.1, 0.02), (sj + 0.28, SHAFT + 1.55, 0.02),
                            (sj, SHAFT + 1.85, 0.02), (sj - 0.28, SHAFT + 1.55, 0.02)], 'cerna')
    # helmice: podsada ze čtverce do osmiúhelníku, hlavní jehla s pásy, makovice
    G.part(name + '_helmice')
    r_oct = 3.1          # štíhlejší jehla (fotka 00)
    sq = kit.ring_pos(rect(u0 + inset + 0.3, v0 + inset + 0.3, u1 - inset - 0.3, v1 - inset - 0.3))
    # 8 bodů čtverce: rohy + středy hran, k nim vrcholy osmiúhelníku (rohy -> diagonály)
    sq8 = []
    for i in range(4):
        p, q = np.asarray(sq[i]), np.asarray(sq[(i + 1) % 4])
        sq8 += [tuple(p), tuple((p + q) / 2)]
    ang = [math.degrees(math.atan2(p[1] - c[1], p[0] - c[0])) for p in sq8]
    oct8 = [(c[0] + r_oct * math.cos(math.radians(t)), c[1] + r_oct * math.sin(math.radians(t))) for t in ang]
    y_sk = 57.0
    G.frustum(sq8, SHAFT + 0.4, oct8, y_sk, 'bridlice', top=False)
    # hlavní jehla (osmiboká) s pásy krytiny
    yt = kit.spire(G, c, r_oct, y_sk, SPIRE_TIP, 'bridlice', seg=8, rot=ang[1], ball=0.45, cross=0.75,
                   bands=3 if lod0 else 0)
    # vikýře ve středech hran podsady (štítky s okénkem)
    if lod0:
        for i in range(4):
            p, q = np.asarray(sq[i]), np.asarray(sq[(i + 1) % 4])
            m = (p + q) / 2
            d = (q - p) / np.linalg.norm(q - p)
            a, b = tuple(m - d * 0.9), tuple(m + d * 0.9)
            with G.wall(a, b, 0.0, inside=c):
                kit.lucarne(G, 0.9, SHAFT + 0.5, 1.6, 2.2, 1.4, 2.4, m_front='kamen_patina_svetly', m_roof='bridlice')
                G.pyramid(ngon((0.9, 0.2), 0.12, 4, 45), SHAFT + 0.5 + 3.6, (0.9, SHAFT + 0.5 + 4.6, 0.2), 'zlato')
    # vikýřky na diagonálních plochách hlavní jehly (dvě řady)
    if lod0:
        for yy, rr in ((62.2, 2.3), (68.6, 1.55)):
            for i in range(4):
                t = math.radians(ang[0] + 90 * i)
                m = np.array([c[0] + rr * math.cos(t), c[1] + rr * math.sin(t)])
                d = np.array([-math.sin(t), math.cos(t)])
                with G.wall(tuple(m - d * 0.4), tuple(m + d * 0.4), 0.0, inside=c):
                    kit.lucarne(G, 0.4, yy, 0.7, 0.9, 0.55, 1.0)
    # nárožní věžičky
    G.part(name + '_vezicky')
    for p in sq:
        d = np.asarray(p) - np.asarray(c)
        d = d / np.linalg.norm(d)
        cc = (p[0] + d[0] * 0.25, p[1] + d[1] * 0.25)
        kit.turret(G, cc, 0.85, 50.4, 56.0, 66.0, seg=8, m='kamen_patina_tmavy', m_roof='bridlice', windows=2, corbel=1.0,
                   ball=0.22, spike=0.5)
    # střední věžičky na jehle (ve směrech os)
    for i in range(4):
        t = math.radians(ang[1] + 90 * i)
        cc = (c[0] + 3.45 * math.cos(t), c[1] + 3.45 * math.sin(t))   # lucerny visí na patě jehly (fotka 00)
        kit.turret(G, cc, 0.68, 57.8, 60.0, 63.6, seg=8, m='bridlice_svetla', m_roof='bridlice', windows=1, corbel=0.6,
                   ball=0.2, spike=0.45)
    return yt


def stair_turrets(G):
    """Schodišťové věžičky u jižní věže (OSM w/950050198, w/950050199, w/951078829)."""
    G.part('schodistove_vezicky')
    for (u, v, h) in ((-1.07, 14.1, 20.0), (-0.95, 5.63, 17.0), (8.24, 15.88, 20.0)):
        G.prism(ngon((u, v), 1.15, 8, 22.5), 0.0, h, 'kamen_patina_tmavy', top=False)
        if G.lod == 0:
            for y in np.arange(3.0, h - 2, 3.2):
                G.poly_away([(u - 0.25, y, v + 1.17), (u + 0.25, y, v + 1.17), (u + 0.25, y + 1.0, v + 1.17),
                             (u - 0.25, y + 1.0, v + 1.17)], 'cerna', (u, y, v))
        kit.spire(G, (u, v), 1.3, h, h + 4.2, 'bridlice', seg=8, ball=0.15)


# ------------------------------------------------------------------------------------------------ Týnská škola a domy
def osm_ring(ctx, oid):
    for p in ctx['data']['osm_parts']:
        if p['id'] == oid:
            return [tuple(q) for q in p['polys'][0][0]]
    raise KeyError(oid)


def school(G, ctx):
    """Týnská škola: podloubí do náměstí, dvě patra oken, dva benátské štíty, valbová střecha."""
    lod0 = G.lod == 0
    G.part('tynska_skola')
    ring_xz = osm_ring(ctx, 'w/30825032')
    ring = [UV(*p) for p in ring_xz]
    EAVE = 12.8
    front_u = -29.95

    def is_front(a, b):
        return a[0] < -29.0 and b[0] < -29.0 and abs(a[1] - b[1]) > 3

    with G.at(Frame.axis(AX_O, AX_DEG)):
        kit.house_block(G, ring, 0.0, EAVE, 16.8, m_wall='omitka', m_roof='tasky_tmave', floors=3, win=lod0,
                        skip=is_front, simplify=0.4, roof_inset=4.5,
                        win_skip=party_walls(ctx, 'w/30825032', lambda p: U(p[0], p[1])))
        # průčelí do náměstí (v od −13,7 do 5,2)
        a, b = (front_u, 5.2), (front_u, -13.7)
        with G.wall(a, b, 0.0, inside=(-20.0, -4.0)):
            L = 18.9
            n_arch = 5
            outs = kit.arcade(G, 0.4, L - 0.4, n_arch, 0.0, 5.2, 'pointed', 0.75, pier=0.9, depth=3.2, m_wall='omitka',
                              m_in='cerna', m_pier='kamen_svetly')
            G.wall_with_openings(L, 0.0, EAVE, outs if lod0 else [], 'omitka', sub=3.0)
            if lod0:
                kit.band_wall(G, L, 6.0, 0.35, 0.25, 'stuk')
                kit.band_wall(G, L, EAVE + 0.1, 0.5, 0.4, 'stuk')
            for f, y in enumerate((6.9, 9.9)):
                for i in range(6):
                    kit.rect_window(G, 1.6 + i * (L - 3.2) / 5, y, 1.15, 1.9, depth=0.2, lintel=lod0, frame_w=0.12 if lod0 else 0)
            # atika a čtyři menší benátské štíty v řadě (fotka 00: půlkruhové štítky se štukovými žebry a vázami)
            ATT = 3.0
            kit.wall_box(G, 0.0, L, EAVE, EAVE + ATT, -0.5, 0.25, 'omitka')
            if lod0:
                kit.wall_box(G, -0.05, L + 0.05, EAVE + ATT - 0.05, EAVE + ATT + 0.2, -0.5, 0.45, 'stuk')
            nq = 4
            qw = L / nq
            for k in range(nq):
                with G.at(Frame.make((k * qw, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                    kit.gable(G, qw, EAVE + ATT, 4.4, -0.5, 0.25, 'omitka', 'venetian', m_trim='stuk', pinnacles=lod0)
                    kit.rect_window(G, qw / 2, EAVE + 0.8, 0.9, 1.4, depth=0.15, sill=lod0)
                    if lod0:
                        kit.wall_box(G, 0.0, 0.3, EAVE, EAVE + ATT + 2.0, 0.25, 0.42, 'stuk')   # štuková žebra
                        kit.rect_window(G, qw / 2, EAVE + ATT + 1.0, 0.7, 1.1, depth=0.12)


def _pip(pt, ring):
    x, z = pt
    inside = False
    n = len(ring)
    for i in range(n):
        x1, z1 = ring[i]
        x2, z2 = ring[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / ((z2 - z1) or 1e-12) + x1:
            inside = not inside
    return inside


def party_walls(ctx, own, to_xz=None):
    """Predikát pro house_block(win_skip=…): hrana je společná zeď se sousedem (bod 1,5 m před ní leží v jiném
    domě bloku nebo v chrámu) – bez oken."""
    rings = [osm_ring(ctx, oid) for oid in [h[0] for h in HOUSES] + ['w/30825032'] if oid != own]
    ch = [r for r in ctx['data']['ruian'] if r['kod'] == 46662022]
    if ch:
        rings.append([tuple(p) for p in ch[0]['rings'][0]])
    f = to_xz or (lambda p: p)

    def skip(a, b):
        ins = kit.inside_pt(a, b, d=-1.5)          # záporně = ven
        q = f(ins)
        return any(_pip(q, r) for r in rings)
    return skip


HOUSES = [   # (osm id, eave, hřeben, omítka, střecha)
    ('w/30825030', 19.1, 23.0, 'omitka_ruzova', 'tasky'),       # U Bílého jednorožce
    ('w/30825029', 17.1, 21.7, 'omitka_zluta', 'tasky'),
    ('w/30825027', 16.1, 20.5, 'omitka_okr', 'tasky_tmave'),    # Týnská fara
    ('r/127988', 18.1, 21.2, 'omitka_bila', 'tasky'),           # U Černého slona
    ('r/12802743', 15.8, 22.8, 'omitka_seda', 'tasky_tmave'),
]


# Přední věžový dům U Kamenného zvonu (RÚIAN 21646759) kreslí staromestske_namesti (ZVON_RING do x = 75,6 m v jeho
# souřadnicích = -35,4 m zde, origin tyn je o 111,0 m východněji); zadní dům r/12802743 proto začíná až za ním.
ZVON_X = -35.4


def _clip_x(ring, x0):
    """Ořízne prstenec polorovinou x >= x0 (Sutherland–Hodgman)."""
    out = []
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        ia, ib = a[0] >= x0, b[0] >= x0
        if ia:
            out.append(a)
        if ia != ib:
            t = (x0 - a[0]) / (b[0] - a[0])
            out.append((x0, a[1] + t * (b[1] - a[1])))
    return out


def houses(G, ctx):
    lod0 = G.lod == 0
    for oid, eave, ridge, mw, mr in HOUSES:
        G.part('dum_' + oid.replace('/', '_'))
        ring = osm_ring(ctx, oid)
        if oid == 'r/12802743':
            ring = _clip_x(ring[:-1] if ring[0] == ring[-1] else ring, ZVON_X)
        kit.house_block(G, ring, 0.0, eave, ridge, m_wall=mw, m_roof=mr, win=lod0, simplify=0.5,
                        roof_inset=min(6.0, (ridge - eave) * 1.2), win_skip=party_walls(ctx, oid))
    # krytý průchod (most) mezi domy u severní lodi
    G.part('pruchod')
    ring = osm_ring(ctx, 'w/1236328369')
    G.prism(ring, 4.0, 7.0, 'omitka_seda', bottom=True, top=False)
    kit.roof_ring(G, ring, 7.0, 1.4, 'tasky', inset=1.2)


# ------------------------------------------------------------------------------------------------ build
def build(G, ctx):
    with G.at(Frame.axis(AX_O, AX_DEG)):
        nave(G)
        aisles(G)
        west_front(G)
        for name, box in TOWERS.items():
            tower(G, name, box)
        stair_turrets(G)
    school(G, ctx)
    houses(G, ctx)
