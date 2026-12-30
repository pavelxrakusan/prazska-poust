"""Hlavní nádraží – Fantova budova (vlastní model, G2).

Secesní výpravní budova J. Fanty (1901–1909) podél Wilsonovy ulice: střední halová část s velkým obloukovým
oknem mezi dvěma hranolovými věžemi (lucerny, kopule, hroty), za ní rotunda (Fantova kavárna), dvoupatrová
křídla s arkádami v přízemí, nárožní pavilony s mansardami a nárožními věžičkami. Za budovou plochá střecha
spojovací chodby a dvě obloukové nástupištní haly (ocel a sklo, J. Marjanko). Půdorys a výšky podle OSM a modelu IPR.
Lokální rámec: u podél budovy (na jihovýchod), v napříč (záporné v = průčelí do Vrchlického sadů).
"""
import math

import numpy as np

import kit
import kit_g2 as K
from kit import Frame, ngon, rect, wall_box

SOURCE = 'vlastní model (tools/blender/dominanty/hlavni_nadrazi.py); půdorys a výšky podle IPR Praha a OpenStreetMap'
ATTRIBUTION = 'data base © IPR Praha; © přispěvatelé OpenStreetMap'
BUDGET = 60000

O = (0.0, -22.0)
DEG = -56.3
W = 'piskovec'          # světlý pískovec / omítka #efdcb8
TRIM = 'kamen_svetly'
ROOF = 'tasky'          # OSM r:colour #c07b5a
DOMEM = 'plech_tmavy'

VIEWS = {
    'pruceli': dict(target=(-10, 18, -26), az=240, el=10, dist=150, lens=40),
    'veze_detail': dict(target=(-8, 30, -28), az=235, el=8, dist=55, lens=50),
    'haly_shora': dict(target=(40, 10, 10), az=200, el=35, dist=300, lens=45),
    'jih': dict(target=(60, 15, -90), az=170, el=15, dist=120, lens=40),
    'shora_400': dict(target=(40, 10, 10), az=240, el=30, dist=420, lens=70),
}
REFS = {
    # kamery podle fotek: stanoviště ~1,7 m nad zemí (u leteckých výška letadla), směr a ohnisko odhadnuté z perspektivy
    '00_front': dict(target=(30, 5, 10), az=125, el=32, dist=700, lens=60),
    '01_side': dict(target=(20, 5, 5), az=128, el=36, dist=420, lens=50),
}

FRONT = -6.0            # líc křídel
BACK = 17.0
WING_E, WING_R = 15.2, 19.8
PAV_E = 25.0


def wall(G, L, y0, y1, m=W):
    G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), m, 5.0)


# ------------------------------------------------------------------------------------------------ křídla
def wing(G, u0, u1, r0=None, r1=None):
    """Křídlo u0..u1 (průčelí); zadní stěna a střecha r0..r1 (až k věžím)."""
    r0 = u0 if r0 is None else r0
    r1 = u1 if r1 is None else r1
    G.part('kridla')
    L = u1 - u0
    with G.wall((u1, FRONT), (u0, FRONT), 0.0, inside=((u0 + u1) / 2, 5.0)):
        wall(G, L, -0.5, WING_E)
        n = max(2, int(L / 4.4))
        S = K.bays(L, n, 0.8)
        for s in S:
            K.win(G, s, 0.6, 2.8, 5.0, 'round', m_glass='cerna', m_trim=TRIM, frame=0.3, mull=False, sill=False)
            K.win(G, s, 8.0, 1.7, 3.4, 'flat', m_trim=TRIM, frame=0.18, head='cornice')
        if G.lod == 0:
            K.band(G, L, 6.4, 0.5, 0.3, TRIM)
            K.pilaster_row(G, [S[i] + (S[1] - S[0]) / 2 for i in range(len(S) - 1)], 6.4, WING_E - 1.0, w=0.6, d=0.2, m=TRIM)
            K.cornice_wall(G, L, WING_E, 0.9, 0.7, TRIM)
            K.balustrade(G, 0.3, L - 0.3, WING_E, 0.9, -0.2, 0.2, TRIM, step=0.6)
    for uu in (r0, r1):        # čelní stěny (zakryté pavilonem / rotundou)
        sg = 1 if uu == r1 else -1
        with G.wall((uu, BACK if sg > 0 else FRONT), (uu, FRONT if sg > 0 else BACK), 0.0, inside=((r0 + r1) / 2, 5.0)):
            wall(G, BACK - FRONT, -0.5, WING_E)
    L = r1 - r0
    with G.wall((r0, BACK), (r1, BACK), 0.0, inside=((r0 + r1) / 2, 5.0)):
        wall(G, L, -0.5, WING_E)
        if G.lod == 0:
            for s in K.bays(L, max(2, int(L / 4.0)), 0.8):
                K.win(G, s, 9.0, 1.5, 3.0, 'segment', m_trim='stuk', frame=0.14)
            K.cornice_wall(G, L, WING_E, 0.6, 0.5, TRIM, steps=1)
    kit.roof_gable(G, r0, r1, FRONT + 0.8, BACK, WING_E, WING_R, m=ROOF, overhang=0.3, courses=5, step=0.06,
                   m_gable=W)


# ------------------------------------------------------------------------------------------------ nárožní pavilon
def pavilion(G, u0, u1, v0, v1, corner):
    G.part('pavilony')
    c = ((u0 + u1) / 2, (v0 + v1) / 2)
    for a, b, ins, nm in K.faces_of_rect(u0, v0, u1, v1):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        with G.wall(a, b, 0.0, inside=ins):
            wall(G, L, -0.5, PAV_E)
            if G.lod >= 1:
                continue
            front = nm == 'sever' or (nm == 'zapad' and corner < 0) or (nm == 'vychod' and corner > 0)
            if nm == 'jih':
                for s in K.bays(L, max(2, int(L / 4.0)), 1.0):
                    for y in (3.0, 10.0, 17.0):
                        K.win(G, s, y, 1.4, 2.8, 'flat', m_trim='stuk', frame=0.14)
                K.cornice_wall(G, L, PAV_E, 0.6, 0.5, TRIM, steps=1)
                continue
            K.rustic(G, L, -0.5, 6.0, TRIM, step=0.6)
            K.band(G, L, 6.4, 0.5, 0.3, TRIM)
            m = L / 2
            if front:
                # velké okno v ose a dvojice oken po stranách, pilastry ve velkém řádu
                K.win(G, m, 0.8, 4.0, 4.8, 'round', m_glass='cerna', m_trim=TRIM, frame=0.35, mull=False, sill=False)
                K.win(G, m, 8.0, 5.0, 12.0, 'round', m_trim=TRIM, frame=0.4, head=None)
                for s in (m - 7.5, m + 7.5):
                    K.win(G, s, 1.0, 2.2, 4.0, 'round', m_glass='cerna', m_trim=TRIM, frame=0.25, mull=False, sill=False)
                    K.win(G, s, 8.4, 1.8, 3.6, 'flat', m_trim=TRIM, frame=0.18, head='tri', head_rise=0.6)
                    K.win(G, s, 15.2, 1.8, 3.4, 'round', m_trim=TRIM, frame=0.18)
                K.pilaster_row(G, [m - 3.6, m + 3.6, m - 11.2, m + 11.2], 6.4, PAV_E - 1.4, w=0.9, d=0.3, m=TRIM)
            else:
                for s in K.bays(L, max(2, int(L / 4.6)), 1.0):
                    K.win(G, s, 1.0, 2.0, 3.8, 'round', m_glass='cerna', m_trim=TRIM, frame=0.25, mull=False, sill=False)
                    K.win(G, s, 8.4, 1.8, 3.6, 'flat', m_trim=TRIM, frame=0.18, head='cornice')
                    K.win(G, s, 15.2, 1.8, 3.4, 'round', m_trim=TRIM, frame=0.18)
            K.cornice_wall(G, L, PAV_E, 1.1, 0.9, TRIM)
            K.attic_wall(G, L, PAV_E, 1.4, TRIM)
    K.mansard(G, rect(u0, v0, u1, v1), PAV_E, PAV_E + 3.6, PAV_E + 6.0, 1.8, 6.0, m=ROOF, m_top=DOMEM)
    # nárožní věžička na vnějším předním rohu
    cu = u0 + 3.4 if corner < 0 else u1 - 3.4
    cv = v0 + 3.2
    tower_small(G, (cu, cv), 3.3, 0.0, PAV_E + 5.5)
    # vikýře na mansardě (průčelí)
    if G.lod == 0:
        for s in np.arange(u0 + 9.0, u1 - 5.0, 6.0):
            with G.at(Frame.axis((s, v0 + 0.7), 0.0, 0.0)):
                G.box((0, PAV_E + 0.4, 0.4), (1.6, 2.4, 1.0), W, mtop=DOMEM)
                G.poly([(-0.5, PAV_E + 0.7, -0.11), (0.5, PAV_E + 0.7, -0.11), (0.5, PAV_E + 2.3, -0.11),
                        (-0.5, PAV_E + 2.3, -0.11)][::-1], 'sklo')


def tower_small(G, c, h, y0, y1):
    """Nárožní věžička pavilonu: hranol, lucerna s okny, zvonová kopule, hrot."""
    G.part('pavilony')
    hw = h / 2
    for a, b, ins, nm in K.faces_of_rect(c[0] - hw, c[1] - hw, c[0] + hw, c[1] + hw):
        with G.wall(a, b, 0.0, inside=ins):
            wall(G, h, y1 - 6.0, y1, W)
            if G.lod == 0:
                K.win(G, h / 2, y1 - 4.6, 1.2, 3.2, 'round', m_glass='cerna', m_trim=TRIM, frame=0.2, mull=False)
                K.cornice_wall(G, h, y1, 0.5, 0.4, TRIM, steps=1)
    yb = y1
    prof = [(hw * 1.45, yb), (hw * 1.3, yb + 1.4), (hw * 0.95, yb + 2.8), (hw * 0.5, yb + 3.8), (hw * 0.25, yb + 4.2)]
    G.lathe(c, prof, DOMEM, seg=4, rot=45.0, cap=True)
    G.sphere((c[0], yb + 4.5, c[1]), 0.35, 'zlato', seg=6, rings=3)
    G.rod((c[0], yb + 4.2, c[1]), (c[0], yb + 7.0, c[1]), 0.06, 'zlato')


# ------------------------------------------------------------------------------------------------ střední část
TW = [(-19.4, -12.3), (11.2, 18.1)]          # u-rozsahy věží
TV0, TV1 = -10.5, -3.2
T_TOP = 31.5


def center(G):
    G.part('stredni_hala')
    # průčelí mezi věžemi s velkým obloukovým oknem
    u0, u1 = TW[0][1], TW[1][0]
    L = u1 - u0
    v = -10.0
    with G.wall((u1, v), (u0, v), 0.0, inside=(0.0, 0.0)):
        wall(G, L, -0.5, 26.0)
        K.back(G, 0.0, L, 18.0, 26.0, -0.6, W)
        wall_box(G, 0.0, L, 25.9, 26.0, -0.6, 0.0, TRIM, bottom=False, ends=False)
        m = L / 2
        r = 9.6
        # vstupní portály a markýza
        for s in (m - 7.0, m, m + 7.0):
            K.win(G, s, 0.0, 3.4, 5.4, 'round', m_glass='cerna', m_trim=TRIM, frame=0.35, mull=False, sill=False)
        # velké okno: obdélník + půlkruh, paprskové příčle
        K.win(G, m, 7.8, 2 * r, 15.5, 'round', m_glass='sklo', m_trim=TRIM, frame=0.6, mull=False, sill=False)
        if G.lod == 0:
            yc = 7.8 + 15.5 - r
            for k in range(1, 8):
                a = math.pi * k / 8
                p0 = (m + 1.0 * math.cos(a), yc + 1.0 * math.sin(a))
                p1 = (m + (r - 0.1) * math.cos(a), yc + (r - 0.1) * math.sin(a))
                G.rod((p0[0], p0[1], 0.1), (p1[0], p1[1], 0.1), 0.07, 'ram')
            for s in (m - 6.4, m - 3.2, m, m + 3.2, m + 6.4):
                wall_box(G, s - 0.08, s + 0.08, 7.8, yc + math.sqrt(max(0.0, r * r - (s - m) ** 2)) - 0.1, 0.0, 0.1, 'ram',
                         bottom=False)
            wall_box(G, m - r, m + r, yc - 0.08, yc + 0.08, 0.0, 0.12, 'ram')
            wall_box(G, m - r, m + r, 12.6, 12.75, 0.0, 0.1, 'ram')
            # markýza nad vchody
            G.box((m, 5.9, -1.6), (L - 1.0, 0.25, 3.2), 'ocel', mtop='g2_sklo_hala', bottom=True)
            K.band(G, L, 7.0, 0.5, 0.35, TRIM)
            K.cornice_wall(G, L, 26.0, 1.0, 0.8, TRIM)
            # sousoší nad oknem (Praha, matka měst) a štítek
            G.box((m, 25.2, 0.3), (8.0, 1.0, 0.4), 'zlato')
            for s, hh in ((m - 2.0, 3.0), (m + 2.0, 3.0), (m, 3.6)):
                K.figure(G, (s, 0.8), 26.0, hh, 'socha_tmava', facing=(0, -1), arms_up=(s == m))
    # boky střední části do střechy křídel, zadní rotunda
    ring = [(-9.3, -9.7), (11.0, -10.1), (12.3, 4.8), (10.0, 11.8), (6.7, 14.6), (-1.5, 16.2), (-9.0, 12.2), (-13.0, 4.7),
            (-13.4, -3.4)]
    rp = kit.ring_pos(ring)
    for i in range(len(rp)):
        a, b = rp[i], rp[(i + 1) % len(rp)]
        if abs(a[1] - v) < 1.0 and abs(b[1] - v) < 1.0:
            continue
        with G.wall(a, b, 0.0, inside=(0.0, 2.0)):
            Lb = math.hypot(b[0] - a[0], b[1] - a[1])
            wall(G, Lb, -0.5, 24.0)
            if G.lod == 0 and Lb > 4:
                K.win(G, Lb / 2, 19.0, 2.0, 3.6, 'round', m_trim=TRIM, frame=0.2)
                K.cornice_wall(G, Lb, 24.0, 0.6, 0.5, TRIM, steps=1)
    G.prism(rp, 23.8, 24.2, DOMEM, top=True)
    # kopule haly (nízká, plech, s lucernou)
    K.ribbed_dome(G, (0.2, 3.0), 10.6, 24.0, 7.0, nrib=12, m=ROOF, m_rib='ocel_svetla', seg=24 if G.lod == 0 else 10,
                  rings=6 if G.lod == 0 else 3, lantern=(1.6, 2.4), m_lantern='g2_sklo_hala', m_lantern_roof=DOMEM)
    # věže
    G.part('veze')
    for tu0, tu1 in TW:
        tower(G, tu0, tu1, TV0, TV1)


def tower(G, u0, u1, v0, v1):
    c = ((u0 + u1) / 2, (v0 + v1) / 2)
    h = u1 - u0
    for a, b, ins, nm in K.faces_of_rect(u0, v0, u1, v1):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        with G.wall(a, b, 0.0, inside=ins):
            wall(G, L, -0.5, T_TOP)
            if G.lod >= 1:
                continue
            K.rustic(G, L, -0.5, 6.0, TRIM, step=0.6)
            K.win(G, L / 2, 1.0, 2.0, 4.0, 'round', m_glass='cerna', m_trim=TRIM, frame=0.25, mull=False, sill=False)
            K.win(G, L / 2, 9.0, 1.1, 9.0, 'round', m_trim=TRIM, frame=0.2)
            K.win(G, L / 2, 21.0, 2.4, 5.0, 'round', m_glass='cerna', m_trim=TRIM, frame=0.3, mull=False)
            K.pilaster_row(G, [0.45, L - 0.45], 6.0, T_TOP - 1.0, w=0.8, d=0.3, m=TRIM)
            K.cornice_wall(G, L, T_TOP, 0.9, 0.7, TRIM)
            # hodiny pod lucernou
            kit.dial(G, L / 2, 19.0, 1.0, m_face='ciselnik', m_ring='zlato', m_hand='cerna', marks=12)
    # lucerna se sloupky, kopule, koruna a hrot
    y = T_TOP
    G.poly([(p[0], y + 0.02, p[1]) for p in rect(u0, v0, u1, v1)[::-1]], DOMEM)
    G.prism(ngon(c, h * 0.42, 8, 22.5), y, y + 0.6, TRIM, mtop=DOMEM)
    if G.lod == 0:
        for p in ngon(c, h * 0.36, 8, 22.5):
            K.column_free(G, p, 0.22, y + 0.6, y + 4.0, TRIM, seg=6)
        G.prism(ngon(c, h * 0.25, 8, 22.5), y + 0.6, y + 4.0, 'cerna', top=False)
    else:
        G.prism(ngon(c, h * 0.36, 8, 22.5), y + 0.6, y + 4.0, W, top=False)
    G.prism(ngon(c, h * 0.42, 8, 22.5), y + 4.0, y + 4.6, TRIM, top=False)
    K.ribbed_dome(G, c, h * 0.4, y + 4.6, 4.4, nrib=8, m=DOMEM, m_rib='zlato', seg=16 if G.lod == 0 else 8,
                  rings=5 if G.lod == 0 else 3, profile='bell')
    G.sphere((c[0], y + 9.4, c[1]), 0.5, 'zlato', seg=8, rings=4)
    G.rod((c[0], y + 9.6, c[1]), (c[0], y + 11.7, c[1]), 0.07, 'zlato')


# ------------------------------------------------------------------------------------------------ haly
HALLS = [(27.0, 62.0), (62.0, 96.5)]
HU0, HU1 = -95.0, 95.0          # podle leteckých fotek kratší než OSM (-108..120); pokrytí půdorysu drží ≥ 85 %
H_E, H_C = 11.5, 23.4


def hall(G, v0, v1):
    G.part('nastupistni_haly')
    nseg = 10 if G.lod == 0 else 4
    half = (v1 - v0) / 2
    vc = (v0 + v1) / 2
    prof = []
    for i in range(nseg + 1):
        t = -1.0 + 2.0 * i / nseg
        prof.append((vc + t * half, H_E + (H_C - H_E) * (1 - t * t) ** 0.6))
    du = 12.0 if G.lod == 0 else 57.0
    us = list(np.arange(HU0, HU1 + 0.01, du))
    if us[-1] < HU1:
        us.append(HU1)
    for i in range(nseg):
        (va, ya), (vb, yb) = prof[i], prof[i + 1]
        mm = 'g2_hala_strecha' if 2 <= i < nseg - 2 or G.lod >= 1 else 'ocel_svetla'
        for j in range(len(us) - 1):
            ua, ub = us[j], us[j + 1]
            q = [(ua, ya, va), (ua, yb, vb), (ub, yb, vb), (ub, ya, va)]
            G.poly(q, mm)
            G.poly([(x, y - 0.2, z) for x, y, z in q[::-1]], 'g2_ocel_hala')
    # světlík na vrcholu (lanterna po celé délce)
    if G.lod == 0:
        G.box(((HU0 + HU1) / 2, H_C - 0.1, vc), (HU1 - HU0, 1.4, 3.2), 'g2_sklo_hala', mtop=DOMEM)
        # oblouková žebra
        for u in np.arange(HU0, HU1 + 0.01, 12.0):
            for i in range(nseg):
                (va, ya), (vb, yb) = prof[i], prof[i + 1]
                G.rod((u, ya + 0.12, va), (u, yb + 0.12, vb), 0.16, 'g2_ocel_hala')
    # boční stěny (nízké, kamenné) a čela hal s prosklenými oblouky
    for (a, b) in (((HU1, v0), (HU0, v0)), ((HU0, v1), (HU1, v1))):
        with G.wall(a, b, 0.0, inside=((HU0 + HU1) / 2, vc)):
            L = HU1 - HU0
            wall(G, L, -0.5, H_E, W)
            if G.lod == 0:
                for s in np.arange(6.0, L - 3.0, 12.0):
                    K.win(G, s, 4.0, 4.2, 6.2, 'round', m_glass='cerna', m_trim=TRIM, frame=0.3, mull=False, sill=False)
                K.cornice_wall(G, L, H_E, 0.5, 0.4, TRIM, steps=1)
    for u, sgn in ((HU0, -1), (HU1, 1)):
        pts = [(u, -0.5, v0), (u, H_E, v0)] + [(u, y, v) for v, y in prof[1:-1]] + [(u, H_E, v1), (u, -0.5, v1)]
        G.poly_away(pts, 'g2_sklo_hala', (u - sgn * 5.0, 5.0, vc))
        G.poly_away([(x - sgn * 0.2, y, z) for x, y, z in pts], 'g2_ocel_hala', (u + sgn * 5.0, 5.0, vc))
        if G.lod == 0:
            for v in np.linspace(v0 + 3, v1 - 3, 6):
                y = H_E + (H_C - H_E) * (1 - ((v - vc) / half) ** 2) ** 0.6
                G.rod((u + sgn * 0.1, -0.5, v), (u + sgn * 0.1, y, v), 0.14, 'g2_ocel_hala')
            for p, q in zip(prof[:-1], prof[1:]):
                G.rod((u + sgn * 0.15, p[1], p[0]), (u + sgn * 0.15, q[1], q[0]), 0.3, 'g2_ocel_hala')


def connector(G):
    G.part('spojovaci_chodba')
    ring = [(-108.6, 17.0), (107.0, 16.3), (107.0, 27.0), (-108.3, 27.0)]
    G.prism(ring, -0.5, 8.0, W, mtop='plech_tmavy')
    if G.lod == 0:
        for u in np.arange(-100.0, 118.0, 16.0):
            G.box((u, 8.3, 22.0), (6.0, 0.6, 4.0), 'g2_sklo_hala', mtop='g2_sklo_hala')


def build(G, ctx):
    with G.at(Frame.axis(O, DEG)):
        wing(G, -72.5, -19.4, r1=-12.6)
        wing(G, 18.1, 73.5, r0=11.4)
        pavilion(G, -108.7, -72.5, -5.6, 17.0, -1)
        pavilion(G, 73.5, 107.5, -7.0, 17.0, 1)
        center(G)
        connector(G)
        for v0, v1 in HALLS:
            hall(G, v0, v1)
