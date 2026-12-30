"""Národní muzeum (vlastní model, G2): historická budova (Josef Schulz, 1891) a nová budova (bývalé Federální
shromáždění, Karel Prager 1973, nad budovou bývalé burzy).

Historická budova ~105 × 75 m: nárožní pavilony se čtyřbokými kopulemi a lucernami, boční a zadní rizality,
hlavní průčelí k Václavskému náměstí s mohutným středním rizalitem (sloupy, portály, atika se sochami),
za ním čtverhranný podstavec, tambur a žebrovaná kopule s lucernou. Bosované přízemí, okna piana nobile
s frontony, mezanin, kladí, balustráda. Před průčelím terasa s balustrádou, schody a kašnou.
Nová budova: kamenná budova burzy, nad ní zavěšený dvoupodlažní blok s bronzovým sklem a svislými lamelami na
pylonech, severovýchodní přístavba. Půdorys a výšky podle OSM (building:part) a dnešního modelu IPR.
"""
import math

import numpy as np

import kit
import kit_g2 as K
from kit import Frame, ngon, rect, wall_box

SOURCE = 'vlastní model (tools/blender/dominanty/narodni_muzeum.py); půdorys a výšky podle IPR Praha a OpenStreetMap'
ATTRIBUTION = 'data base © IPR Praha; © přispěvatelé OpenStreetMap'
BUDGET = 60000

C0 = (2.95, 5.75)      # střed historické budovy
DEG = -34.0            # osa u podél hlavního průčelí (od západního k severnímu nároží), v dozadu (k JV)
Y0 = 0.0              # pata zdí (terén u budovy ~4,6 m nad origin, zbytek pod terénem)
EAVE = 29.0
STONE = 'g2_piskovec_nm'
DOME_C = (-0.1, -27.5)

VIEWS = {
    'pruceli': dict(target=(-15, 30, -30), az=300, el=10, dist=210, lens=45),
    'kopule': dict(target=(-12, 52, -17), az=305, el=12, dist=95, lens=55),
    'shora': dict(target=(40, 20, -40), az=250, el=38, dist=330, lens=40),
    'nova_budova': dict(target=(110, 22, -105), az=60, el=14, dist=170, lens=45),
    'z_namesti_600': dict(target=(0, 35, -15), az=305, el=8, dist=600, lens=95),
}
REFS = {
    # kamery podle fotek: stanoviště ~1,7 m nad zemí (u leteckých výška letadla), směr a ohnisko odhadnuté z perspektivy
    '00_front': dict(target=(-19.5, 25, -22.2), az=300, el=-8.1, dist=165, lens=35),
    '03_side': dict(target=(110, 16, -100), az=95, el=-8, dist=105, lens=24),
}

# obrys historické budovy v rámci (u, v), kladná orientace; typ hrany určuje fasádu
OUT = [
    ((-52.3, -37.5), 'pav'), ((-39.2, -37.5), 'krok'), ((-39.2, -35.0), 'kridlo'), ((-12.7, -35.0), 'krok'),
    ((-12.7, -39.3), 'stred'), ((12.7, -39.3), 'krok'), ((12.7, -35.0), 'kridlo'), ((39.2, -35.0), 'krok'),
    ((39.2, -37.5), 'pav'),
    ((52.3, -37.5), 'pav'), ((52.3, -24.5), 'krok'), ((50.0, -24.5), 'kridlo'), ((50.0, -8.0), 'krok'),
    ((51.5, -8.0), 'boc_riz'), ((51.5, 8.0), 'krok'), ((50.0, 8.0), 'kridlo'), ((50.0, 24.5), 'krok'), ((52.3, 24.5), 'pav'),
    ((52.3, 37.5), 'pav'), ((39.2, 37.5), 'krok'), ((39.2, 35.4), 'kridlo'), ((12.6, 35.4), 'krok'),
    ((12.6, 41.1), 'zad_riz'), ((-12.6, 41.1), 'krok'), ((-12.6, 35.4), 'kridlo'), ((-39.2, 35.4), 'krok'),
    ((-39.2, 37.5), 'pav'),
    ((-52.3, 37.5), 'pav'), ((-52.3, 24.5), 'krok'), ((-50.0, 24.5), 'kridlo'), ((-50.0, 8.0), 'krok'),
    ((-51.5, 8.0), 'boc_riz'), ((-51.5, -8.0), 'krok'), ((-50.0, -8.0), 'kridlo'), ((-50.0, -24.5), 'krok'),
    ((-52.3, -24.5), 'pav'),
]
PAVS = [(-45.75, -31.0), (45.75, -31.0), (45.75, 31.0), (-45.75, 31.0)]
PAV_H = 6.55            # polovina strany pavilonu


def edge_frames():
    n = len(OUT)
    for i in range(n):
        a, typ = OUT[i]
        b = OUT[(i + 1) % n][0]
        du, dv = b[0] - a[0], b[1] - a[1]
        L = math.hypot(du, dv)
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        ins = (mid[0] - dv / L * 0.5, mid[1] + du / L * 0.5)
        yield a, b, typ, L, ins


# ------------------------------------------------------------------------------------------------ fasády (rámec stěny)
LV = dict(plinth=(Y0, 6.4), ground=(6.4, 12.6), noble=(13.3, 21.6), mezz=(21.9, 26.0), frieze=(26.0, 28.0))


def facade(G, L, typ, top=EAVE):
    """Fasáda úseku délky L: sokl, bosované přízemí, piano nobile, mezanin, kladí a římsa."""
    p0, p1 = LV['plinth']
    g0, g1 = LV['ground']
    G.quad((0, p0, 0), (L, p0, 0), (L, p1, 0), (0, p1, 0), 'zula', 6.0)
    K.rustic(G, L, p1, g1, STONE, step=0.62)
    G.quad((0, g1, 0), (L, g1, 0), (L, top, 0), (0, top, 0), STONE, 5.0)
    if typ == 'krok':
        if G.lod == 0:
            K.cornice_wall(G, L, top, 1.1, 0.9, 'piskovec')
        return
    if G.lod == 0:
        K.band(G, L, 13.3, 0.7, 0.45, 'piskovec')       # kordonová římsa nad přízemím
        K.band(G, L, 21.9, 0.3, 0.2, 'piskovec')
    spacing = 4.3 if typ != 'stred' else 3.2
    n = max(1, int(round((L - 1.0) / spacing)))
    S = K.bays(L, n, 0.5)
    for i, s in enumerate(S):
        if typ == 'stred':
            continue
        K.win(G, s, 7.6, 1.5, 3.6, 'round' if typ == 'pav' else 'flat', m_trim='piskovec', frame=0.22)
        K.win(G, s, 14.3, 1.7, 5.0, 'round' if typ in ('pav', 'boc_riz', 'zad_riz') else 'flat', m_trim='piskovec',
              head=None if typ in ('pav', 'boc_riz', 'zad_riz') else ('tri' if i % 2 == 0 else 'seg'), head_rise=0.75, frame=0.25)
        K.win(G, s, 22.7, 1.4, 2.4, m_trim='piskovec', frame=0.18, sill=G.lod == 0)
    # řád: pilastry na křídlech, polosloupy na pavilonech a rizalitech
    if typ in ('pav', 'boc_riz', 'zad_riz'):
        cols = [0.6, L - 0.6] + [(S[i] + S[i + 1]) / 2 for i in range(len(S) - 1)]
        for s in cols:
            K.half_column(G, s, 13.3, 26.0, r=0.48, m='piskovec')
    elif typ == 'kridlo':
        K.pilaster_row(G, [(S[i] + S[i + 1]) / 2 for i in range(len(S) - 1)], 13.3, 26.0, w=0.7, d=0.2, m='piskovec')
    if G.lod == 0:
        wall_box(G, 0.0, L, 26.0, 26.5, 0.0, 0.35, 'piskovec', ends=False)      # architráv
        K.cornice_wall(G, L, top, 1.1, 1.0, 'piskovec')


def balustrade_top(G, L, y):
    K.balustrade(G, 0.25, L - 0.25, y, 1.15, -0.35, 0.25, 'piskovec', step=0.45, posts=4.3)


# ------------------------------------------------------------------------------------------------ historická budova
def historic(G):
    with G.at(Frame.axis(C0, DEG)):
        G.part('fasady')
        G.poly([(p[0], EAVE - 0.3, p[1]) for p in kit.ring_pos([q for q, _t in OUT])[::-1]], 'plech_tmavy')
        G.poly([(p[0], EAVE + 2.6, p[1]) for p in rect(-12.7, -39.3, 12.7, -34.0)[::-1]], 'plech_tmavy')
        for a, b, typ, L, ins in edge_frames():
            top = EAVE + (2.6 if typ == 'stred' else 0.0)
            if typ == 'krok' and abs(abs(a[0]) - 12.7) < 0.1 and a[1] < -34:
                top = EAVE + 5.8
            with G.wall(a, b, 0.0, inside=ins):
                if typ == 'stred':
                    central_front(G, L)
                else:
                    facade(G, L, typ, top)
                    if typ in ('kridlo', 'boc_riz', 'zad_riz'):
                        balustrade_top(G, L, top)
        G.part('pavilony')
        for c in PAVS:
            pavilion(G, c)
        G.part('strechy')
        roofs(G)
        G.part('kopule')
        dome(G)
        G.part('terasa_kasna')
        terrace(G)


def central_front(G, L):
    """Střední rizalit hlavního průčelí: tři portály, obří řád osmi sloupů přes dvě patra, atika s nápisem a sousoším."""
    top = EAVE + 2.6
    p0, p1 = LV['plinth']
    G.quad((0, p0, 0), (L, p0, 0), (L, p1, 0), (0, p1, 0), 'zula', 6.0)
    K.rustic(G, L, p1, 13.3, STONE, step=0.62)
    G.quad((0, 13.3, 0), (L, 13.3, 0), (L, top, 0), (0, top, 0), STONE, 5.0)
    # portály (tři vstupy nahoře na rampě)
    for s in (L / 2 - 5.2, L / 2, L / 2 + 5.2):
        K.win(G, s, 6.4, 3.0, 6.0, 'round', m_glass='cerna', m_trim='piskovec', frame=0.4, sill=False, mull=False)
    # osm sloupů (volně stojící před rizalitem) na soklu, okna mezi nimi
    cs = [L / 2 + (i - 3.5) * 3.05 for i in range(8)]
    if G.lod == 0:
        wall_box(G, cs[0] - 1.0, cs[-1] + 1.0, 12.6, 13.6, 0.0, 2.3, 'piskovec')
    for s in cs:
        K.column_free(G, (s, 1.4), 0.62, 13.6, 26.2, 'piskovec', seg=10)
    for i in range(7):
        s = (cs[i] + cs[i + 1]) / 2
        K.win(G, s, 14.6, 1.6, 5.2, 'round', m_trim='piskovec', frame=0.22)
        K.win(G, s, 22.6, 1.3, 2.4, m_trim='piskovec', frame=0.15)
    # kladí na sloupech, římsa, atika s nápisem NÁRODNÍ MUSEUM
    wall_box(G, cs[0] - 1.0, cs[-1] + 1.0, 26.2, 28.2, 0.0, 2.3, 'piskovec')
    K.cornice_wall(G, L, top - 1.4, 1.2, 1.2, 'piskovec')
    wall_box(G, cs[0] - 1.1, cs[-1] + 1.1, top - 1.6, top - 0.9, 0.0, 2.7, 'piskovec')
    wall_box(G, 0.0, L, top - 0.9, top + 3.2, -0.5, 0.3, STONE)
    wall_box(G, -0.2, L + 0.2, top + 3.2, top + 3.7, -0.5, 0.6, 'piskovec')
    if G.lod == 0:
        wall_box(G, L / 2 - 8.5, L / 2 + 8.5, top + 0.4, top + 1.7, 0.3, 0.36, 'socha_tmava', ends=False)
        for j in range(14):
            s = L / 2 - 7.8 + j * 15.6 / 13
            G.poly([(s - 0.25, top + 0.6, 0.38), (s + 0.25, top + 0.6, 0.38), (s + 0.25, top + 1.5, 0.38), (s - 0.25, top + 1.5, 0.38)], 'zlato')
        # sousoší na atice (střed) a sochy nad sloupy
        for k in (-1.6, 0.0, 1.6):
            K.figure(G, (L / 2 + k, 0.0), top + 3.7, 3.6 if k == 0 else 3.0, 'socha', facing=(0, 1), arms_up=k == 0)
        for s in (cs[0], cs[-1]):
            K.figure(G, (s, 0.0), top + 3.7, 3.0, 'socha', facing=(0, 1))


def pavilion(G, c):
    """Nárožní pavilon: atika, čtyřboká kopule (měď), lucerna s makovicí, sochy na nárožích atiky."""
    h = PAV_H
    r = rect(c[0] - h, c[1] - h, c[0] + h, c[1] + h)
    G.prism(r, EAVE - 0.2, EAVE + 3.6, STONE, top=False)     # atika
    if G.lod == 0:
        kit.cornice(G, r, EAVE + 3.8, 0.5, 0.35, 'piskovec', steps=1)
        for a, b, ins, nm in K.faces_of_rect(c[0] - h, c[1] - h, c[0] + h, c[1] + h):
            with G.wall(a, b, 0.0, inside=ins):
                for s in (2.6, 2 * h - 2.6):
                    G.poly([(s - 1.0, EAVE + 0.8, 0.04), (s + 1.0, EAVE + 0.8, 0.04), (s + 1.0, EAVE + 2.8, 0.04), (s - 1.0, EAVE + 2.8, 0.04)],
                           ('piskovec', 0.9))
                G.poly([(h - 1.6, EAVE + 0.6, 0.04), (h + 1.6, EAVE + 0.6, 0.04), (h + 1.6, EAVE + 3.0, 0.04), (h, EAVE + 3.4, 0.04),
                        (h - 1.6, EAVE + 3.0, 0.04)], 'sklo')
        for cu, cv in ((c[0] - h, c[1] - h), (c[0] + h, c[1] - h), (c[0] + h, c[1] + h), (c[0] - h, c[1] + h)):
            K.vase(G, (cu + (0.5 if cu < c[0] else -0.5), cv + (0.5 if cv < c[1] else -0.5)), EAVE + 3.8, 1.6, 'piskovec')
    # čtyřboká kopule (konvexní plášť), lucerna
    y0 = EAVE + 3.8
    prof = [(1.0, 0.0), (0.96, 0.25), (0.85, 0.5), (0.66, 0.74), (0.42, 0.9), (0.24, 0.97)]
    rings = [rect(c[0] - h * 0.95 * f, c[1] - h * 0.95 * f, c[0] + h * 0.95 * f, c[1] + h * 0.95 * f) for f, _t in prof]
    if G.lod >= 1:
        prof = [prof[0], prof[2], prof[-1]]
        rings = [rings[0], rings[2], rings[-1]]
    hh = 7.0
    for j in range(len(prof) - 1):
        G.frustum(rings[j], y0 + hh * prof[j][1], rings[j + 1], y0 + hh * prof[j + 1][1], 'med', top=False)
    yt = y0 + hh * prof[-1][1]
    lr = h * 0.95 * prof[-1][0]
    G.prism(rect(c[0] - lr, c[1] - lr, c[0] + lr, c[1] + lr), yt, yt + 0.25, 'med', top=True)
    G.prism(ngon(c, 0.9, 8), yt + 0.25, yt + 1.8, 'piskovec', top=False)
    G.lathe(c, [(1.05, yt + 1.8), (0.7, yt + 2.4), (0.2, yt + 3.0), (0.0, yt + 3.2)], 'med', seg=8 if G.lod == 0 else 5)
    G.sphere((c[0], yt + 3.4, c[1]), 0.25, 'zlato', seg=6, rings=3)
    # žebra na hranách kopule (zlacená lišta) jen lod0
    if G.lod == 0:
        for sx, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            for j in range(len(prof) - 1):
                p = (c[0] + sx * h * 0.95 * prof[j][0], y0 + hh * prof[j][1], c[1] + sv * h * 0.95 * prof[j][0])
                q = (c[0] + sx * h * 0.95 * prof[j + 1][0], y0 + hh * prof[j + 1][1], c[1] + sv * h * 0.95 * prof[j + 1][0])
                G.rod(p, q, 0.16, 'g2_med_svetla', seg=4)


def roofs(G):
    """Střechy křídel (měď), prosklené dvory, vyšší střední trakt."""
    m = 'med'
    # přední blok, zadní blok, boční křídla (valby s plochým vrcholem)
    blocks = [rect(-39.2, -35.0, 39.2, -6.0), rect(-39.2, 14.0, 39.2, 35.4), rect(-50.0, -24.5, -33.0, 24.5),
              rect(33.0, -24.5, 50.0, 24.5)]
    for r in blocks:
        kit.roof_ring(G, r, EAVE + 0.3, 5.6, m, inset=6.5, mtop='plech_tmavy', overhang=0.0)
    kit.roof_ring(G, rect(-12.6, -6.0, 12.6, 41.1), EAVE + 0.3, 8.0, m, inset=7.0, mtop='plech_tmavy', overhang=0.0)
    for cu in (-23.5, 23.5):     # prosklené střechy dvorů
        r = rect(cu - 9.5, -6.0, cu + 9.5, 14.0)
        G.prism(r, EAVE - 2.0, EAVE + 0.4, 'omitka_seda', top=False)
        kit.roof_ring(G, r, EAVE + 0.4, 3.4, 'g2_sklo_hala', inset=6.0, mtop='g2_sklo_hala', overhang=0.0)
        if G.lod == 0:
            for k in range(-4, 5):
                G.rod((cu + k * 2.0, EAVE + 0.45, -6.0 + 3.0), (cu + k * 2.0, EAVE + 3.6, 4.0), 0.06, 'ocel', seg=3)


def dome(G):
    """Čtverhranný podstavec kopule s termálními okny a nárožními věžičkami, tambur, žebrovaná kopule, lucerna."""
    c = DOME_C
    hb = 11.0
    yb0, yb1 = EAVE - 1.0, 46.6
    r = rect(c[0] - hb, c[1] - hb, c[0] + hb, c[1] + hb)
    for a, b, ins, nm in K.faces_of_rect(c[0] - hb, c[1] - hb, c[0] + hb, c[1] + hb):
        with G.wall(a, b, 0.0, inside=ins):
            G.quad((0, yb0, 0), (2 * hb, yb0, 0), (2 * hb, yb1, 0), (0, yb1, 0), STONE, 5.0)
            # velké termální (půlkruhové) okno a pilastry
            # podle fotek: tři vysoká oblouková okna na každé straně podstavce
            for s_ in (hb - 4.6, hb, hb + 4.6):
                K.win(G, s_, 36.2, 2.6, 7.0, 'round', m_trim='piskovec', frame=0.35, sill=True, mull=False)
            if G.lod == 0:
                for s in (2.0, 2 * hb - 2.0):
                    wall_box(G, s - 0.8, s + 0.8, yb0, yb1 - 1.2, 0.0, 0.35, 'piskovec')
                K.cornice_wall(G, 2 * hb, yb1, 1.2, 1.0, 'piskovec')
                K.band(G, 2 * hb, 35.0, 0.5, 0.3, 'piskovec')
    # nárožní věžičky (obelisky s jehlanem)
    for cu, cv in ((c[0] - hb + 1.6, c[1] - hb + 1.6), (c[0] + hb - 1.6, c[1] - hb + 1.6), (c[0] + hb - 1.6, c[1] + hb - 1.6),
                   (c[0] - hb + 1.6, c[1] + hb - 1.6)):
        G.prism(rect(cu - 1.5, cv - 1.5, cu + 1.5, cv + 1.5), yb1, yb1 + 3.0, STONE, top=False)
        if G.lod == 0:
            kit.cornice(G, rect(cu - 1.5, cv - 1.5, cu + 1.5, cv + 1.5), yb1 + 3.3, 0.35, 0.25, 'piskovec', steps=1)
        G.pyramid(rect(cu - 1.3, cv - 1.3, cu + 1.3, cv + 1.3), yb1 + 3.3, (cu, yb1 + 6.4, cv), 'med')
        G.sphere((cu, yb1 + 6.7, cv), 0.25, 'zlato', seg=6, rings=3)
    # plochá střecha podstavce kolem tamburu
    K_ring = ngon(c, 9.9, 24 if G.lod == 0 else 8)
    G.poly([(p[0], yb1, p[1]) for p in kit.ring_pos(r)[::-1]], 'plech_tmavy')
    # tambur s okny a polosloupy
    R = 9.6
    yd0, yd1 = yb1, yb1 + 4.6
    seg = 24 if G.lod == 0 else 8
    G.prism(ngon(c, R, seg, 7.5), yd0, yd1, STONE, top=False)
    if G.lod == 0:
        ring = ngon(c, R + 0.03, seg, 7.5)
        for i in range(seg):
            p, q = np.asarray(ring[i]), np.asarray(ring[(i + 1) % seg])
            with G.at(Frame.wall(tuple(p), tuple(q), 0.0, out=c)):
                L = float(np.hypot(*(q - p)))
                if i % 2 == 0:
                    K.glass(G, kit.arch_pts(1.1, yd0 + 3.2, 'round', 1, n=3, y0=yd0 + 0.9, s0=L / 2), 'sklo', 0.02)
                else:
                    wall_box(G, L / 2 - 0.3, L / 2 + 0.3, yd0, yd1 - 0.3, 0.0, 0.3, 'piskovec')
        kit.cornice(G, ngon(c, R, seg, 7.5), yd1 + 0.4, 0.6, 0.5, 'piskovec', steps=2)
    # kopule (žebrovaná, měď) a lucerna
    top = K.ribbed_dome(G, c, R - 0.2, yd1 + 0.4, 10.0, nrib=16, m='g2_kopule_nm', m_rib='zlato', seg=32, rings=8,
                        rib_w=0.45, rib_d=0.22, lantern=(2.1, 8.2), m_lantern='zlato', m_lantern_roof='zlato', oculi=8)
    G.sphere((c[0], top + 0.3, c[1]), 0.4, 'zlato', seg=8, rings=4)
    if G.lod == 0:
        G.box((c[0], top + 0.6, c[1]), (0.12, 1.2, 0.12), 'zlato')


def terrace(G):
    """Terasa před hlavním průčelím s balustrádou, schody dolů a kašnou se sousoším (zjednodušeně)."""
    yt = 4.6
    u0, u1, v0, v1 = -26.0, 26.0, -50.0, -39.3
    G.prism(rect(u0, v0, u1, v1), -1.5, yt, 'zula', mtop=('zula', 1.05), sub=5.0)
    if G.lod == 0:
        for a, b, ins, nm in K.faces_of_rect(u0, v0, u1, v1):
            if nm == 'jih':
                continue
            L = (u1 - u0) if nm in ('jih', 'sever') else (v1 - v0)
            with G.wall(a, b, 0.0, inside=ins):
                segs = [(0.3, L / 2 - 7.2), (L / 2 + 7.2, L - 0.3)] if nm == 'sever' else [(0.3, L - 0.3)]
                for s0, s1 in segs:
                    K.balustrade(G, s0, s1, yt, 1.0, -0.4, 0.0, 'piskovec', step=0.45, posts=5.0)
        # schody dolů uprostřed (k náměstí)
        for k in range(8):
            d = 0.45 * k
            G.box((0.0, yt - 0.6 * (k + 1), v0 - 0.3 - d), (14.0, 0.6, 0.9), 'zula')
        # kašna se sousoším (Čechie) – kruhová nádrž a skupina soch
        cc = (0.0, -45.0)
        G.prism(ngon(cc, 4.2, 16), yt, yt + 0.8, 'piskovec', mtop='g2_sklo_hala')
        G.prism(ngon(cc, 1.4, 8), yt + 0.8, yt + 2.4, 'piskovec')
        K.figure(G, cc, yt + 2.4, 3.4, 'socha_tmava', facing=(0, -1), arms_up=True)
        for k in range(3):
            a = math.radians(210 + k * 60)
            K.figure(G, (cc[0] + math.cos(a) * 2.6, cc[1] + math.sin(a) * 2.6), yt + 0.8, 2.2, 'socha_tmava', facing=(math.cos(a), math.sin(a)))


# ------------------------------------------------------------------------------------------------ nová budova
NEW_BASE = [(81.9, -129.0), (85.4, -123.8), (81.5, -121.1), (85.2, -115.9), (111.8, -78.1), (113.5, -75.8), (154.7, -103.6),
            (119.6, -154.9), (114.6, -151.6), (113.5, -153.2), (104.0, -146.9), (103.2, -148.1), (92.2, -140.8),
            (92.9, -139.7), (84.2, -133.9), (85.7, -131.6)]
NEW_TOP = [(55.0, -110.2), (59.5, -103.5), (75.2, -80.4), (89.3, -59.5), (99.9, -66.6), (113.5, -75.8), (154.7, -103.6),
           (159.4, -106.7), (125.0, -157.4)]
NEW_HOLE = [(88.4, -118.9), (123.8, -143.0), (143.3, -114.5), (108.0, -90.4)]
NEW_ANNEX_LOW = [(99.9, -66.6), (114.1, -45.5), (137.7, -61.3), (169.2, -82.2), (157.8, -98.8), (154.7, -103.6), (113.5, -75.8)]
NEW_ANNEX_HI = [(126.5, -77.8), (137.7, -61.3), (140.0, -57.8), (171.0, -78.7), (175.7, -81.8), (162.2, -101.8), (157.8, -98.8)]
PYLONS = [(62.0, -102.6), (63.95, -99.85), (85.65, -67.9), (83.55, -71.0), (149.9, -115.0), (129.3, -145.7)]


def edge_walls(G, ring, fn, inside_pt=None):
    """Pro každou hranu prstence (svět) zavolá fn(G, L) v rámci stěny (n ven)."""
    r = kit.ring_pos(ring)
    n = len(r)
    for i in range(n):
        a, b = r[i], r[(i + 1) % n]
        du, dv = b[0] - a[0], b[1] - a[1]
        L = math.hypot(du, dv)
        if L < 0.5:
            continue
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        ins = (mid[0] - dv / L * 0.5, mid[1] + du / L * 0.5)
        with G.wall(a, b, 0.0, inside=ins):
            fn(G, L)


def new_building(G):
    G.part('nova_budova_burza')
    yb = 19.3

    def burza(G, L):
        G.quad((0, -0.5, 0), (L, -0.5, 0), (L, yb, 0), (0, yb, 0), 'omitka_seda', 5.0)
        if L > 6:
            n = int(L / 3.0)
            for s in K.bays(L, n, 0.8):
                K.win(G, s, 1.0, 1.6, 4.2, m_glass='sklo', m_trim='kamen_svetly', frame=0.12, sill=False, mull=False)
                K.win(G, s, 6.8, 1.6, 5.6, m_glass='sklo', m_trim='kamen_svetly', frame=0.12, sill=False, mull=False)
                K.win(G, s, 13.8, 1.6, 3.6, m_glass='sklo', m_trim='kamen_svetly', frame=0.12, sill=False, mull=False)
            if G.lod == 0:
                K.cornice_wall(G, L, yb, 0.6, 0.5, 'kamen_svetly', steps=2)
    edge_walls(G, NEW_BASE, burza)
    G.poly([(p[0], yb, p[1]) for p in kit.ring_pos(NEW_BASE)[::-1]], 'plech_tmavy')
    # zavěšený blok Federálního shromáždění
    G.part('nova_budova_blok')
    y0, y1 = 22.0, 34.2

    def blok(G, L):
        G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), 'socha_tmava', 6.0)
        G.quad((0, y0 + 1.2, 0.03), (L, y0 + 1.2, 0.03), (L, y0 + 5.6, 0.03), (0, y0 + 5.6, 0.03), 'sklo', 6.0)
        G.quad((0, y0 + 6.6, 0.03), (L, y0 + 6.6, 0.03), (L, y0 + 11.0, 0.03), (0, y0 + 11.0, 0.03), 'sklo', 6.0)
        if G.lod == 0:
            n = int(L / 1.6)
            for i in range(1, n):
                s = L * i / n
                wall_box(G, s - 0.07, s + 0.07, y0 + 0.4, y1 - 0.3, 0.0, 0.55, 'ocel', top=True, bottom=True, ends=True)
            wall_box(G, 0, L, y1 - 0.6, y1, 0.0, 0.6, 'ocel', ends=False)
            wall_box(G, 0, L, y0, y0 + 0.6, 0.0, 0.6, 'ocel', ends=False)
    edge_walls(G, NEW_TOP, blok)

    def blok_in(G, L):
        G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), 'socha_tmava', 6.0)
        G.quad((0, y0 + 1.2, 0.03), (L, y0 + 1.2, 0.03), (L, y1 - 1.0, 0.03), (0, y1 - 1.0, 0.03), 'sklo', 6.0)
    hole = kit.ring_pos(NEW_HOLE)          # dvůr: stěny s normálou do dvora
    hc = np.mean(np.asarray(hole), axis=0)
    n = len(hole)
    for i in range(n):
        a, b = np.asarray(hole[i]), np.asarray(hole[(i + 1) % n])
        mid = (a + b) / 2
        ins = mid + (mid - hc) / (np.linalg.norm(mid - hc) or 1) * 0.5
        with G.wall(tuple(a), tuple(b), 0.0, inside=tuple(ins)):
            blok_in(G, float(np.hypot(*(b - a))))
    # střecha a podhled (mezikruží mezi obrysem a dvorem: rozdělit na čtyři lichoběžníky)
    out_r = kit.ring_pos(NEW_TOP)
    roof_ring_with_hole(G, out_r, kit.ring_pos(NEW_HOLE), y1, 'plech_tmavy', up=True)
    roof_ring_with_hole(G, out_r, kit.ring_pos(NEW_HOLE), y0, 'beton_tmavy', up=False)
    if G.lod == 0:
        for c in ((100.0, -110.0), (125.0, -120.0), (118.0, -102.0)):
            G.box((c[0], y1, c[1]), (6.0, 2.2, 4.0), 'beton')
    G.part('nova_budova_pylony')
    for c in PYLONS:
        G.prism(ngon(c, 1.9, 6 if G.lod == 0 else 4, 30), -0.5, y0 + 0.2, 'beton_tmavy', top=False)
    G.part('nova_budova_pristavba')

    def annex_low(G, L):
        G.quad((0, -0.5, 0), (L, -0.5, 0), (L, 16.0, 0), (0, 16.0, 0), 'omitka_seda', 5.0)
        kit.ribbon_windows(G, L, 0.0, 4, 4.0, m_glass='sklo', band=0.5)
    edge_walls(G, NEW_ANNEX_LOW, annex_low)
    G.poly([(p[0], 16.0, p[1]) for p in kit.ring_pos(NEW_ANNEX_LOW)[::-1]], 'plech_tmavy')

    def annex_hi(G, L):
        G.quad((0, 16.0, 0), (L, 16.0, 0), (L, 28.4, 0), (0, 28.4, 0), 'piskovec', 5.0)
        if L > 6:
            for s in K.bays(L, int(L / 2.6), 0.8):
                for y in (17.2, 20.8, 24.4):
                    K.win(G, s, y, 1.3, 2.2, m_trim='kamen_svetly', frame=0.0, sill=False, mull=False)
    edge_walls(G, NEW_ANNEX_HI, annex_hi)
    G.poly([(p[0], 28.4, p[1]) for p in kit.ring_pos(NEW_ANNEX_HI)[::-1]], 'plech_tmavy')


def roof_ring_with_hole(G, outer, hole, y, m, up=True):
    """Vodorovná plocha mezi vnějším obrysem a otvorem (každý bod obrysu spojí s nejbližším bodem otvoru)."""
    o = np.asarray(outer)
    h = np.asarray(hole)
    # pro každou hranu obrysu: trojúhelník k nejbližšímu bodu otvoru, mezery dorovnat trojúhelníky podél otvoru
    near = [int(np.argmin(np.linalg.norm(h - p, axis=1))) for p in o]
    tris = []
    n = len(o)
    for i in range(n):
        j = (i + 1) % n
        a, b = o[i], o[j]
        ka, kb = near[i], near[j]
        tris.append((a, b, h[kb]))
        k = ka
        while k != kb:
            k2 = (k + 1) % len(h)
            tris.append((a, h[k2], h[k]))
            k = k2
    for a, b, c in tris:
        P = [(a[0], y, a[1]), (b[0], y, b[1]), (c[0], y, c[1])]
        nrm = np.cross(np.subtract(P[1], P[0]), np.subtract(P[2], P[0]))
        if (nrm[1] > 0) != up:
            P = P[::-1]
        G.poly(P, m)


def build(G, ctx):
    historic(G)
    new_building(G)
