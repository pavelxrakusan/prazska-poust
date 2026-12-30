"""Pražský hrad (bez katedrály sv. Víta, ta je zvlášť v hrad_katedrala.py): Pacassiho křídla kolem nádvoří,
Starý královský palác s Vladislavským sálem, kostel Všech svatých, bazilika sv. Jiří s bílými věžemi a červeným
barokním průčelím, Jiřský klášter, Prašná věž (Mihulka), Zlatá ulička s Bílou věží, Daliborkou a Černou věží,
Matyášova brána, brána Gigantů, obelisk a socha sv. Jiří na III. nádvoří.

Půdorysy: RÚIAN (tools/blender/dominanty/data/hrad.json, pata, okap a hřeben nad patou), polohy a jména z OSM
(.cache/dom_g1/osm_names.py). Osy: x východ, y nahoru, z jih, počátek = manifest (stejný jako u katedrály).
"""
import math

import numpy as np

import kit
import kit_g1 as g1
from kit import Frame, ngon, rect, wall_box

SOURCE = 'Vlastní model (Blender, tools/blender/dominanty/hrad.py) podle půdorysů RÚIAN (ČÚZK) a OSM'
ATTRIBUTION = 'Půdorysy © ČÚZK (RÚIAN, CC BY 4.0), © přispěvatelé OpenStreetMap (ODbL)'
BUDGET = 150000

M_PAC = 'g1_omitka_hrad'
M_TRIM = 'stuk'
M_ROOF_PAC = 'g1_plech_hrad'     # šedý plech (foto 00_front z nábřeží, 03_aerial katedrály)

# speciální stavby (kreslí je vlastní funkce, ne generický blok)
SPECIAL = {40352919, 48923338, 46669141, 115130870, 21666903, 42376181, 46663991}
GOLDEN = {21666741, 21666750, 21666768, 21666776, 21666784, 21666792, 21666806, 40352871, 40352889, 40356027,
          46662936, 46669051, 46669060, 46669078}   # domky Zlaté uličky
PALETTE = [('omitka_zluta', 1.0), ('omitka_ruzova', 1.0), ('omitka_zelena', 1.0), ('omitka_bila', 1.0),
           ('omitka_okr', 1.0), (('g1_mozaika_modra', 1.9)), ('omitka_ruzova', 0.92), ('omitka_zluta', 0.94)]

VIEWS = {
    'jih': dict(target=(40.0, 60.0, 20.0), az=162, el=9, dist=640, lens=45),
    'jiri': dict(target=(170.0, 66.0, -20.0), az=235, el=20, dist=210, lens=45),
    'ulicka': dict(target=(300.0, 46.0, -100.0), az=172, el=50, dist=75, lens=45),
    'sever': dict(target=(250.0, 55.0, -90.0), az=10, el=14, dist=260, lens=45),
    'nadvori': dict(target=(-130.0, 55.0, 60.0), az=250, el=30, dist=260, lens=45),
    'shora': dict(target=(40.0, 50.0, 0.0), az=200, el=45, dist=750, lens=45),
}
# kamery podle místa pořízení fotek (04_detail a 06_detail jsou dvorek a interiér, 02_side neurčené místo na hradbách)
REFS = {
    '05_detail': dict(target=(150.0, 64.0, -18.0), az=254, el=20, dist=150, lens=55),      # z ochozu Velké věže na sv. Jiří
    '00_front': dict(target=(108.2, 36.9, 40.2), az=127.6, el=-2.0, dist=1000, lens=60),   # z nábřeží pod Karlovým mostem
    '01_aerial': dict(target=(104.0, 57.9, -35.5), az=195.0, el=-8.0, dist=35, lens=26),   # Nové proboštství z III. nádvoří
    '03_side': dict(target=(-164.6, 60.0, 101.0), az=290.0, el=-14.0, dist=30.0, lens=22.0),    # Brána gigantů z Hradčanského nám. (u levé budky)
}


def R(ctx):
    return {r['kod']: r for r in ctx['data']['ruian']}


def foot_abs(r):
    return r['foot'], r['foot'] + r['eave'], r['foot'] + max(r['ridge'], r['eave'])


# ------------------------------------------------------------------------------------------------ generické bloky
def pac_roof(x, z):
    """Pacassiho křídla kolem I.–III. nádvoří šedý plech, východní část bloku (Starý královský palác, Ludvíkovo
    a Tereziánské křídlo) pálené tašky (foto 00_front z nábřeží, 05_detail z Velké věže, 03_aerial katedrály)."""
    return M_ROOF_PAC if x < 48.0 else ('tasky', 0.95)


def generic(G, ctx):
    lod0 = G.lod == 0
    for k, r in R(ctx).items():
        if k in SPECIAL or k in GOLDEN:
            continue
        y0, ye, yr = foot_abs(r)
        area = abs(kit.area2(kit.ring_pos(r['rings'][0]))) / 2
        if area < 25:
            continue
        G.part('budova_%d' % k)
        if k == 21666644:          # Pacassiho křídla, Starý královský palác (jih, II. a III. nádvoří)
            g1.court_building(G, r['rings'], y0, ye, ye + 7.5, M_PAC, pac_roof, floors=6, spacing=3.6, win_w=1.35, win_h=2.1,
                              plinth=4.5, m_plinth=('g1_omitka_hrad', 0.86), dormer=7.2, m_dormer=('g1_omitka_hrad', 1.0),
                              pil=14.0, inset=7.0, simplify=0.6, min_edge=5.0)
        elif k == 21667101:        # Arcibiskupský palác (rokoko, bílý)
            g1.court_building(G, r['rings'], y0, ye, max(yr, ye + 6), 'omitka_bila', 'tasky', spacing=3.4,
                              plinth=4.0, m_plinth=('omitka_bila', 0.88), dormer=6.0, pil=6.8, inset=6.0)
        elif k == 21666652:        # Ústav šlechtičen, Lobkovický palác, jižní křídla k Jiřské
            g1.court_building(G, r['rings'], y0, ye, max(yr, ye + 6), 'omitka_okr', 'tasky', spacing=3.4,
                              plinth=3.5, m_plinth=('omitka_okr', 0.86), dormer=7.0, inset=6.0, pil=10.0)
        elif k == 21666946:        # Jiřský klášter
            g1.court_building(G, r['rings'], y0, ye, max(yr, ye + 5), ('omitka_bila', 0.97), 'tasky', spacing=3.3,   # krémově bílý (05_detail)
                              plinth=2.0, inset=5.5)
        elif k == 21666954:        # Nové proboštství (Mocker 1878–81): novogotika, režné cihly, břidlicová střecha (foto 01_aerial)
            g1.court_building(G, r['rings'], y0, ye, max(yr, ye + 6.5), 'g1_cihla_probostvi', ('bridlice', 1.15), floors=3,
                              spacing=3.2, win_w=1.2, win_h=2.2, plinth=1.6, m_plinth=('kamen_svetly', 0.9), m_trim='kamen_svetly',
                              dormer=7.5, m_dormer=('bridlice', 1.15), inset=5.0)
        elif k == 118394118:       # hradba a bašta u Daliborky / Černé věže, vyhlídková terasa s cimbuřím (foto 02_side)
            ring = kit.ring_pos(r['rings'][0])
            G.prism(ring, y0 - 1.0, y0 + 12.5, ('kamen', 0.95), mtop=('g1_dlazba', 1.0))
            if lod0:
                cc = tuple(np.mean(np.asarray(ring), 0))
                for i in range(len(ring)):
                    a, b = ring[i], ring[(i + 1) % len(ring)]
                    L = g1.dist(a, b)
                    if L < 3.0:
                        continue
                    with G.wall(a, b, 0.0, inside=cc):
                        kit.wall_box(G, 0, L, y0 + 12.5, y0 + 13.6, -0.7, 0.0, ('g1_hradba_cihla', 1.0))
                        n = max(1, int(L / 5.5))
                        for j in range(n):
                            sm = (j + 0.5) * L / n
                            kit.wall_box(G, sm - 0.8, sm + 0.8, y0 + 13.6, y0 + 14.4, -0.7, 0.0, ('g1_hradba_cihla', 1.0))
                            for (q0, q1) in ((sm - 0.8, sm - 0.2), (sm + 0.2, sm + 0.8)):     # vlaštovčí ocas
                                kit.wall_box(G, q0, q1, y0 + 14.4, y0 + 15.0, -0.7, 0.0, ('g1_hradba_cihla', 1.0))
        else:
            m = [('omitka', 1.0), ('omitka_zluta', 1.0), ('omitka_bila', 1.0), ('omitka_okr', 1.0)][k % 4]
            g1.court_building(G, r['rings'], y0, ye, max(yr, ye + 3.0), m, ('tasky', 0.94 + 0.04 * (k % 3)),
                              spacing=3.3, plinth=1.2 if lod0 else None, inset=4.5, dormer=6.5 if area > 300 else 0.0)


# ------------------------------------------------------------------------------------------------ Vladislavský sál
def vladislav(G):
    G.part('vladislavsky_sal')
    A = g1.Axes((90.0, 40.0), -12.5)
    L, Wd = 62.0, 16.0
    ye, yr = 73.5, 86.0
    with G.at(A.frame()):
        G.prism(rect(-L / 2, -Wd / 2, L / 2, Wd / 2), 60.0, ye, M_PAC, top=False)
        kit.roof_gable(G, -L / 2, L / 2, -Wd / 2, Wd / 2, ye, yr, 'bridlice', overhang=0.6, hip0=5.0, hip1=5.0, courses=10 if G.lod == 0 else 1)
        if G.lod == 0:
            kit.cornice(G, rect(-L / 2, -Wd / 2, L / 2, Wd / 2), ye, 0.6, 0.5, M_TRIM, steps=2)
            # velká renesanční okna do jižní strany (Ried, 1493–1502)
            # velká renesanční okřídlená okna (Ried, 1493–1502): na jih 5 obdélníkových křížových oken přes výšku sálu
            for (A_, B_) in (((L / 2, Wd / 2), (-L / 2, Wd / 2)), ((-L / 2, -Wd / 2), (L / 2, -Wd / 2))):
                with G.wall(A_, B_, 0.0, inside=(0, 0)):
                    for i in range(5):
                        s = L * (i + 0.5) / 5
                        g1.bwindow(G, s, 63.2, 4.4, 8.2, 'flat', m_frame='kamen_svetly', m_glass='cerna', pediment='cornice', frame=0.35)
                        kit.wall_box(G, s - 0.13, s + 0.13, 63.2, 71.4, 0.0, 0.14, 'kamen_svetly')        # sloupek
                        kit.wall_box(G, s - 2.2, s + 2.2, 67.9, 68.2, 0.0, 0.14, 'kamen_svetly')          # příčel
            for v in (-Wd / 2, Wd / 2):
                for i in range(6):
                    u = -L / 2 + 6 + i * (L - 12) / 5
                    sgn = 1 if v > 0 else -1
                    with G.at(Frame.make((u, 0, v), (1, 0, 0), (0, 1, 0), (0, 0, sgn))):
                        h = (yr - ye) * 0.35
                        y = ye + h * 0.5
                        G.quad((-0.8, y, -1.5), (0.8, y, -1.5), (0.8, y + 1.6, -1.5), (-0.8, y + 1.6, -1.5), 'bridlice_svetla')
                        G.poly([(-0.5, y + 0.2, -1.48), (0.5, y + 0.2, -1.48), (0.5, y + 1.3, -1.48), (-0.5, y + 1.3, -1.48)], 'cerna')
                        G.pyramid(rect(-0.95, -3.2, 0.95, -1.5), y + 1.6, (0, y + 2.6, -1.5), 'bridlice_svetla')


# ------------------------------------------------------------------------------------------------ kostel Všech svatých
def vsech_svatych(G, r):
    G.part('vsech_svatych')
    y0, ye, _ = foot_abs(r)
    A = g1.Axes((121.0, 33.0), -12.5)
    u0, u1, v0, v1 = -1.0, 18.5, -10.5, 1.5       # loď na východ od Vladislavského sálu (presbytář)
    with G.at(A.frame()):
        ring = rect(u0, v0, u1, v1)
        G.prism(ring, 58.0, ye, 'omitka_bila', top=False)
        kit.roof_gable(G, u0, u1, v0, v1, ye, ye + 9.5, 'tasky', overhang=0.4, hip1=4.0)
        if G.lod == 0:
            kit.cornice(G, ring, ye, 0.5, 0.4, M_TRIM, steps=1)
            for v, sgn in ((v1, 1), (v0, -1)):
                for i in range(3):
                    u = u0 + 4.0 + i * 5.5
                    with G.at(Frame.make((u, 0, v), (sgn, 0, 0), (0, 1, 0), (0, 0, sgn))):
                        kit.blind_window(G, 0.0, ye - 11.5, 2.0, 8.5, 'pointed', 0.9, mullions=1, m_glass='cerna')
        # sanktusník (věžička) nad lodí
        kit.spire(G, (u0 + 2.0, (v0 + v1) / 2), 1.1, ye + 8.5, ye + 15.5, 'bridlice', seg=8, ball=0.25, cross=0.8)
    # zbytek bloku (sakristie, kapitulní budovy) generickým blokem
    rr = [p for p in kit.ring_pos(r['rings'][0])]
    g1.court_building(G, [rr], y0, ye - 2.0, ye + 2.5, ('omitka_bila', 0.96), 'tasky', spacing=3.3, inset=4.0)


# ------------------------------------------------------------------------------------------------ bazilika sv. Jiří
def jiri(G, r):
    lod0 = G.lod == 0
    y0 = r['foot']
    A = g1.Axes((133.0, -16.0), -11.5)
    N_U0, N_U1, NV0, NV1 = 1.0, 30.5, -7.4, 8.4
    Y_NAVE, Y_NR = y0 + 14.0, y0 + 21.0
    with G.at(A.frame()):
        G.part('jiri_lod')
        G.prism(rect(N_U0, NV0, N_U1, NV1), y0 - 1.0, Y_NAVE, ('g1_omitka_jiri', 0.9), top=False)
        kit.roof_gable(G, N_U0, N_U1 + 2.0, NV0, NV1, Y_NAVE, Y_NR, 'tasky', overhang=0.4)
        # chór a apsida
        G.prism(rect(36.0, -4.6, 44.0, 9.0), y0 - 1.0, y0 + 13.0, 'g1_vez_bila', top=False)
        kit.roof_gable(G, 34.0, 44.0, -4.6, 9.0, y0 + 13.0, y0 + 18.5, 'tasky', overhang=0.3, hip1=0.0)
        apse = [(44.0 + 3.1 * math.cos(a), 2.2 + 3.1 * math.sin(a))
                for a in np.linspace(-math.pi / 2, math.pi / 2, 9)]
        G.prism([(44.0, -0.9)] + apse[1:-1] + [(44.0, 5.3)], y0 - 1.0, y0 + 9.0, 'g1_vez_bila', top=False)
        G.pyramid([(44.0, -0.9)] + apse[1:-1] + [(44.0, 5.3)], y0 + 9.0, (44.0, y0 + 12.5, 2.2), 'tasky')
        # kaple sv. Ludmily (jih u chóru) a kaple sv. Jana Nepomuckého (jih u průčelí)
        G.prism(rect(44.0, 3.5, 48.5, 9.2), y0 - 1.0, y0 + 9.5, 'g1_vez_bila', top=False)
        kit.roof_gable(G, 44.0, 48.5, 3.5, 9.2, y0 + 9.5, y0 + 12.0, 'tasky', overhang=0.3)
        G.prism(rect(0.6, 8.4, 9.2, 15.2), y0 - 1.0, y0 + 13.0, ('g1_omitka_jiri', 1.0), top=False)
        kit.roof_gable(G, 0.6, 9.2, 8.4, 15.2, y0 + 13.0, y0 + 17.0, 'tasky', overhang=0.3)
        if lod0:
            G.lathe((4.9, 11.8), [(1.8, y0 + 17.0), (1.8, y0 + 18.2), (1.5, y0 + 19.5), (0.6, y0 + 20.5), (0.2, y0 + 22.0),
                                  (0.0, y0 + 22.4)], 'med', seg=10)
            # románská okénka chóru a lodi
            for v, sgn in ((NV0, -1), (NV1, 1)):
                for i in range(5):
                    u = N_U0 + 9.0 + i * 4.2
                    if v > 0 and u < 9.5:
                        continue
                    with G.at(Frame.make((u, 0, v), (sgn, 0, 0), (0, 1, 0), (0, 0, sgn))):
                        kit.blind_window(G, 0.0, Y_NAVE - 4.0, 1.1, 2.4, 'round', 1.0, mullions=0, m_glass='cerna')
        # dvě bílé věže (severní Eva užší, jižní Adam širší), románské, se stanovými střechami
        for nm, (u0, v0, u1, v1) in (('jiri_vez_sever', (30.6, -11.6, 35.9, -6.0)), ('jiri_vez_jih', (28.4, 6.2, 36.6, 13.2))):
            G.part(nm)
            ytop = y0 + 28.0 if 'sever' in nm else y0 + 27.0
            ring = rect(u0, v0, u1, v1)
            G.prism(ring, y0 - 1.0, ytop, 'g1_vez_bila', top=False)
            c = ((u0 + u1) / 2, (v0 + v1) / 2)
            apex = y0 + 39.5
            G.pyramid(kit.offset_ring(ring, -0.35) or ring, ytop - 0.2, (c[0], apex, c[1]), ('g1_vez_bila', 0.96))
            if lod0:     # nárožní fialy u paty jehlanu
                for p in kit.ring_pos(ring):
                    G.pyramid(rect(p[0] - 0.35, p[1] - 0.35, p[0] + 0.35, p[1] + 0.35), ytop, (p[0], ytop + 2.2, p[1]), 'g1_vez_bila')
            G.rod((c[0], apex - 0.2, c[1]), (c[0], apex + 1.2, c[1]), 0.06, 'zlato')
            G.sphere((c[0], apex + 0.5, c[1]), 0.22, 'zlato', seg=6, rings=3)
            if lod0:
                kit.cornice(G, ring, ytop, 0.4, 0.3, 'kamen_svetly', steps=1)
                # římsy po patrech a sdružená románská okna (biforia) nahoře
                rp = kit.ring_pos(ring)
                for yy in (y0 + 15.0, y0 + 22.0):
                    kit.cornice(G, ring, yy, 0.3, 0.18, 'kamen_svetly', steps=1)
                for i in range(4):
                    a, b = rp[i], rp[(i + 1) % 4]
                    L = math.hypot(b[0] - a[0], b[1] - a[1])
                    with G.wall(a, b, 0.0, inside=c):
                        for s in ([L / 2] if L < 7 else [L * 0.3, L * 0.7]):
                            for dx in (-0.55, 0.55):
                                kit.blind_window(G, s + dx, ytop - 6.0, 0.8, 2.4, 'round', 1.0, mullions=0, m_glass='cerna')
                            wall_box(G, s - 0.08, s + 0.08, ytop - 6.0, ytop - 3.6, -0.3, 0.0, 'kamen_svetly')
                        kit.blind_window(G, L / 2, y0 + 17.0, 0.7, 1.6, 'round', 1.0, mullions=0, m_glass='cerna')
                        # lizény na nárožích
                        wall_box(G, 0.0, 0.5, y0 + 1, ytop, 0.0, 0.12, 'kamen_svetly', bottom=False)
                        wall_box(G, L - 0.5, L, y0 + 1, ytop, 0.0, 0.12, 'kamen_svetly', bottom=False)
        # červené barokní průčelí (1677–80) do Jiřského náměstí
        G.part('jiri_pruceli')
        W = NV1 - NV0
        with G.at(Frame.make((N_U0, 0, NV1), (0, 0, -1), (0, 1, 0), (-1, 0, 0))):
            G.quad((0, y0 - 1.0, 0), (W, y0 - 1.0, 0), (W, Y_NAVE + 0.5, 0), (0, Y_NAVE + 0.5, 0), 'g1_omitka_jiri')
            kit.gable(G, W, Y_NAVE + 0.5, 7.5, 0.0, 0.45, 'g1_omitka_jiri', 'curved', m_trim=M_TRIM)
            if lod0:
                ss = [0.6, 4.2, W - 4.2, W - 0.6]
                g1.pilaster_row(G, ss, y0, y0 + 7.4, w=0.9, d=0.35, m=M_TRIM)
                g1.pilaster_row(G, ss[1:3], y0 + 8.6, Y_NAVE - 0.4, w=0.8, d=0.3, m=M_TRIM)
                wall_box(G, 0.0, W, y0 + 7.4, y0 + 8.6, 0.0, 0.5, M_TRIM, ends=True)
                g1.entablature(G, W, Y_NAVE + 0.5, 1.0, 0.5, M_TRIM)
                # portál, okna, výklenky se sochami, voluty
                G.poly([(W / 2 - 1.6, y0, 0.05), (W / 2 + 1.6, y0, 0.05), (W / 2 + 1.6, y0 + 4.6, 0.05), (W / 2, y0 + 5.8, 0.05),
                        (W / 2 - 1.6, y0 + 4.6, 0.05)], 'drevo')
                wall_box(G, W / 2 - 2.3, W / 2 + 2.3, y0 + 5.9, y0 + 6.6, 0.0, 0.6, M_TRIM)
                g1.bwindow(G, W / 2, y0 + 9.4, 2.2, 3.6, 'round', m_frame=M_TRIM, pediment='seg')
                for s in (2.4, W - 2.4):
                    g1.bwindow(G, s, y0 + 2.6, 1.3, 2.6, 'round', m_frame=M_TRIM)
                    G.poly([(s - 0.6, y0 + 9.0, 0.05), (s + 0.6, y0 + 9.0, 0.05), (s + 0.6, y0 + 12.0, 0.05), (s, y0 + 12.6, 0.05),
                            (s - 0.6, y0 + 12.0, 0.05)], 'cerna')
                    kit.statue(G, (s, 0.35), y0 + 9.1, 2.6, 'socha', facing=(0, 1))
                g1.bwindow(G, W / 2, Y_NAVE + 2.3, 1.4, 1.9, 'round', m_frame=M_TRIM)
                kit.statue(G, (W / 2, 0.4), Y_NAVE + 7.6, 1.8, 'socha', facing=(0, 1))


# ------------------------------------------------------------------------------------------------ věže
def round_tower(G, name, ring, y0, ye, yr, m_wall, m_roof, n_win=6, merlons=False, lantern=False, corbel=0.0):
    G.part(name)
    rp = kit.ring_pos(ring)
    c = tuple(np.mean(np.array(rp), 0))
    rad = float(np.mean([math.hypot(p[0] - c[0], p[1] - c[1]) for p in rp]))
    seg = 16 if G.lod == 0 else 10
    body = ngon(c, rad, seg)
    G.prism(body, y0 - 1.0, ye, m_wall, top=False)
    top = ngon(c, rad + corbel, seg)
    if corbel > 0:
        G.frustum(body, ye, top, ye + 1.2, ('kamen_tmavy', 1.0), top=False)
        ye2 = ye + 1.2
    else:
        ye2 = ye
    G.prism(top, ye2, ye2 + 0.3, m_wall, mtop=m_wall, top=False)
    G.pyramid(ngon(c, rad + corbel + 0.5, seg), ye2 + 0.3, (c[0], yr, c[1]), m_roof)
    if lantern:
        G.lathe(c, [(0.7, yr - 0.6), (0.7, yr + 1.4), (0.9, yr + 1.6), (0.0, yr + 3.2)], m_roof, seg=8)
        G.sphere((c[0], yr + 3.3, c[1]), 0.25, 'zlato', seg=6, rings=3)
    if G.lod == 0:
        for i in range(n_win):
            a = 2 * math.pi * (i + 0.5) / n_win
            nx, nz = math.cos(a), math.sin(a)
            for yy in (y0 + (ye - y0) * 0.45, y0 + (ye - y0) * 0.78):
                p = (c[0] + nx * (rad + 0.02), c[1] + nz * (rad + 0.02))
                with G.at(Frame.make((p[0], 0, p[1]), (-nz, 0, nx), (0, 1, 0), (nx, 0, nz))):
                    G.poly([(-0.35, yy, 0.0), (0.35, yy, 0.0), (0.35, yy + 1.1, 0.0), (0.0, yy + 1.4, 0.0), (-0.35, yy + 1.1, 0.0)], 'cerna')
    return c, rad


def towers(G, ctx):
    lod0 = G.lod == 0
    rr = R(ctx)
    # Prašná věž (Mihulka): okrouhlá dělová bašta, nízká kuželová střecha s vikýři
    r = rr[48923338]
    round_tower(G, 'prasna_vez', r['rings'][0], r['foot'], r['foot'] + 31.0, r['foot'] + 40.5, ('kamen', 1.04), 'tasky_tmave',
                n_win=8, corbel=0.4, lantern=True)
    # Daliborka: válcová, kuželová střecha z tašek
    r = rr[46669141]
    round_tower(G, 'daliborka', r['rings'][0], r['foot'], r['foot'] + 17.8, r['foot'] + 24.1, ('kamen', 0.96), 'g1_tasky_hrad',
                n_win=5, corbel=0.35)
    # Černá věž: hranolová, románská, stanová střecha
    r = rr[115130870]
    G.part('cerna_vez')
    ring = [(346.4, -72.6), (346.8, -61.5), (335.8, -60.8), (335.1, -72.0)]
    y0, ye = r['foot'], r['foot'] + 30.0
    G.prism(ring, y0 - 1.0, ye, ('kamen_svetly', 0.95), top=False)
    c = (341.0, -66.7)
    G.pyramid(kit.offset_ring(ring, -0.4) or ring, ye, (c[0], ye + 7.5, c[1]), 'g1_tasky_hrad')
    G.prism(rect(333.4, -64.2, 335.8, -61.9), y0 - 1.0, y0 + 9.0, ('kamen_tmavy', 0.95), mtop='kamen_tmavy')
    if lod0:
        kit.cornice(G, ring, ye, 0.5, 0.4, 'kamen', steps=1)
        rp = kit.ring_pos(ring)
        for i in range(4):
            a, b = rp[i], rp[(i + 1) % 4]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            with G.wall(a, b, 0.0, inside=c):
                for s in (L * 0.35, L * 0.65):
                    kit.blind_window(G, s, ye - 5.0, 0.9, 2.2, 'round', 1.0, mullions=0, m_glass='cerna')
                kit.blind_window(G, L / 2, ye - 13.0, 0.7, 1.4, 'round', 1.0, mullions=0, m_glass='cerna')
    # Bílá věž: hranolová s valbovou střechou z tašek
    r = rr[21666903]
    G.part('bila_vez')
    ring = kit.ring_pos(r['rings'][0])
    y0, ye, yr = foot_abs(r)
    G.prism(ring, y0 - 1.0, ye, 'g1_vez_bila', top=False)
    kit.roof_ring(G, ring, ye, yr - ye + 1.5, 'g1_tasky_hrad', inset=4.5)
    if lod0:
        kit.cornice(G, ring, ye, 0.45, 0.35, M_TRIM, steps=1)
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 3.5:
                continue
            with G.wall(a, b, 0.0, inside=kit.inside_pt(a, b)):
                kit.facade_grid(G, L, ye - 12.0, 3, 3.6, win_w=0.9, win_h=1.4, spacing=2.6, m_trim=M_TRIM)
    # Východní brána
    r = rr[46663991]
    G.part('vychodni_brana')
    ring = kit.ring_pos(r['rings'][0])
    y0 = r['foot']
    G.prism(ring, y0 - 1.0, y0 + 9.5, ('kamen', 1.0), top=False)
    kit.roof_ring(G, ring, y0 + 9.5, 3.0, 'tasky', inset=3.0)


def golden_lane(G, ctx):
    """Zlatá ulička: barevné domky s taškovými střechami, okénka a dvířka do uličky (k jihu), komíny."""
    lod0 = G.lod == 0
    G.part('zlata_ulicka')
    rr = R(ctx)
    for i, k in enumerate(sorted(GOLDEN, key=lambda k: np.mean(np.array(rr[k]['rings'][0])[:, 0]))):
        r = rr[k]
        ring = kit.ring_pos(r['rings'][0])
        y0, ye, yr = foot_abs(r)
        ye = y0 + max(4.2, min(ye - y0, 6.0))
        yr = max(yr, ye + 2.0)
        m = PALETTE[i % len(PALETTE)]
        for j in range(len(ring)):
            a, b = ring[j], ring[(j + 1) % len(ring)]
            G.quad((b[0], y0 - 0.5, b[1]), (a[0], y0 - 0.5, a[1]), (a[0], ye, a[1]), (b[0], ye, b[1]), m)
        kit.roof_ring(G, ring, ye, yr - ye, 'g1_tasky_hrad', inset=1.6)
        if lod0:
            # nejdelší jižní hrana = průčelí do uličky
            best = max(range(len(ring)), key=lambda j: (ring[(j + 1) % len(ring)][1] + ring[j][1]) / 2 +
                       0.05 * math.hypot(ring[(j + 1) % len(ring)][0] - ring[j][0], ring[(j + 1) % len(ring)][1] - ring[j][1]))
            a, b = ring[best], ring[(best + 1) % len(ring)]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            with G.wall(a, b, 0.0, inside=kit.inside_pt(a, b)):
                G.poly([(0.6, y0, 0.03), (1.5, y0, 0.03), (1.5, y0 + 2.0, 0.03), (0.6, y0 + 2.0, 0.03)], 'drevo')
                if L > 2.6:
                    kit.rect_window(G, min(L - 0.8, 2.4), y0 + 1.0, 0.8, 1.0, depth=0.1, m_trim='stuk')
                if ye - y0 > 5.0 and L > 2.0:
                    kit.rect_window(G, L / 2, y0 + 3.4, 0.7, 0.9, depth=0.1, m_trim='stuk')
            c = tuple(np.mean(np.array(ring), 0))
            G.box((c[0] + 0.6, yr - 0.4, c[1]), (0.5, 1.6, 0.5), ('omitka_bila', 0.9))
    # obranná chodba nad domky (dřevěná, na hradbě) – hradební zeď na sever
    G.part('hradba_ulicka')
    wall_pts = [(216.0, -99.5), (262.0, -101.5), (300.0, -104.0), (334.0, -107.5)]
    for a, b in zip(wall_pts[:-1], wall_pts[1:]):
        with G.wall(a, b, 0.0, inside=(a[0], a[1] + 3.0)):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            wall_box(G, 0, L, 30.0, 53.0, -2.2, 0.0, ('kamen', 0.92))
            if lod0:
                n = int(L / 1.6)
                for j in range(n):
                    if j % 2 == 0:
                        wall_box(G, j * 1.6, j * 1.6 + 0.9, 53.0, 53.9, -0.6, 0.0, ('kamen', 0.92))


# ------------------------------------------------------------------------------------------------ brány a nádvoří
def edge_frame(a, b, inside):
    du, dv = b[0] - a[0], b[1] - a[1]
    L = math.hypot(du, dv)
    return L


def matyas_gate(G):
    """Matyášova brána (1614) v západním křídle mezi I. a II. nádvořím: rustikovaný vítězný oblouk s párovými
    pilastry, nikou po každé straně, kladím a atikou s nápisovou deskou a znaky, nad ní stožáry s vlajkami."""
    G.part('matyasova_brana')
    a, b = (-139.9, 76.8), (-134.2, 91.6)
    inside = (-120.0, 84.0)
    y0 = 50.0
    M_P = ('piskovec', 1.0)
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    with G.wall(a, b, 0.0, inside=inside):
        c = L / 2
        s0, s1 = c - 6.0, c + 6.0
        wall_box(G, s0, s1, y0, y0 + 11.5, 0.0, 1.3, M_P)
        G.poly([(c - 2.2, y0, 1.32), (c + 2.2, y0, 1.32), (c + 2.2, y0 + 5.2, 1.32), (c, y0 + 7.0, 1.32),
                (c - 2.2, y0 + 5.2, 1.32)], 'cerna')
        if G.lod == 0:
            # rustika: vodorovné spáry kvádrů přes celé průčelí, klenáky a svorník oblouku
            for k in range(1, 11):
                wall_box(G, s0, s1, y0 + 0.85 * k - 0.05, y0 + 0.85 * k + 0.03, 1.3, 1.36, ('piskovec', 0.78))
            for k in range(7):
                t = math.pi * (k + 0.5) / 7
                sx, sy = c - 2.6 * math.cos(t), y0 + 5.2 + 2.0 * math.sin(t)
                wall_box(G, sx - 0.3, sx + 0.3, sy - 0.25, sy + 0.45, 1.3, 1.45, ('piskovec', 0.9 if k != 3 else 1.1))
            # párové pilastry na soklech, mezi nimi niky
            for s in (c - 3.75, c - 2.95, c + 2.95, c + 3.75, s0 + 0.55, s1 - 0.55):
                wall_box(G, s - 0.6, s + 0.6, y0, y0 + 1.2, 1.3, 1.85, ('piskovec', 0.85))
                wall_box(G, s - 0.35, s + 0.35, y0 + 1.2, y0 + 8.9, 1.3, 1.75, ('piskovec', 0.95))
                wall_box(G, s - 0.5, s + 0.5, y0 + 8.4, y0 + 8.9, 1.3, 1.85, ('piskovec', 1.05))
            for s in (c - 4.85, c + 4.85):
                G.poly([(s - 0.55, y0 + 2.4, 1.33), (s + 0.55, y0 + 2.4, 1.33), (s + 0.55, y0 + 5.6, 1.33),
                        (s + 0.39, y0 + 6.0, 1.33), (s, y0 + 6.15, 1.33), (s - 0.39, y0 + 6.0, 1.33), (s - 0.55, y0 + 5.6, 1.33)],
                       ('cerna', 1.0))
                wall_box(G, s - 0.75, s + 0.75, y0 + 2.2, y0 + 2.4, 1.3, 1.55, ('piskovec', 1.05))
                wall_box(G, s - 0.9, s + 0.9, y0 + 6.6, y0 + 7.6, 1.3, 1.4, ('piskovec', 0.9))   # tabulka nad nikou
            # kladí a atika s nápisovou deskou (tmavá se zlatým písmem), znaky po stranách
            wall_box(G, s0 - 0.3, s1 + 0.3, y0 + 9.0, y0 + 10.0, 1.3, 2.0, ('piskovec', 0.95))
            wall_box(G, s0 + 1.5, s1 - 1.5, y0 + 10.0, y0 + 12.8, 1.3, 1.7, ('piskovec', 1.0))
            G.poly([(c - 2.6, y0 + 10.4, 1.72), (c + 2.6, y0 + 10.4, 1.72), (c + 2.6, y0 + 12.3, 1.72),
                    (c - 2.6, y0 + 12.3, 1.72)], ('cerna', 1.4))
            for k in range(3):
                yy = y0 + 10.7 + 0.5 * k
                G.poly([(c - 2.2, yy, 1.74), (c + 2.2, yy, 1.74), (c + 2.2, yy + 0.18, 1.74), (c - 2.2, yy + 0.18, 1.74)],
                       ('zlato', 0.9))
            for s in (c - 3.7, c + 3.7):
                G.poly([(s - 0.6, y0 + 12.2, 1.74), (s + 0.6, y0 + 12.2, 1.74), (s + 0.6, y0 + 11.2, 1.74), (s, y0 + 10.5, 1.74),
                        (s - 0.6, y0 + 11.2, 1.74)][::-1], ('zlato', 0.85))
                G.poly([(s - 0.35, y0 + 11.9, 1.76), (s + 0.35, y0 + 11.9, 1.76), (s + 0.35, y0 + 11.2, 1.76),
                        (s - 0.35, y0 + 11.2, 1.76)][::-1], ('g1_omitka_jiri', 0.8))
            for s in (s0 + 0.5, s1 - 0.5):
                G.pyramid(rect(s - 0.35, 1.0, s + 0.35, 1.7), y0 + 10.0, (s, y0 + 13.5, 1.35), ('piskovec', 0.95))
            # stožáry s vlajkami nad atikou
            for s in (c - 1.6, c + 1.6):
                G.rod((s, y0 + 12.8, 1.5), (s, y0 + 20.0, 1.5), 0.07, ('omitka_bila', 1.0), seg=4)
                G.sphere((s, y0 + 20.1, 1.5), 0.14, 'zlato', seg=6, rings=3)
                G.poly([(s, y0 + 19.8, 1.5), (s + 1.6, y0 + 19.6, 1.5), (s + 1.6, y0 + 18.6, 1.5), (s, y0 + 18.8, 1.5)],
                       ('g1_omitka_jiri', 0.9))
                G.poly([(s, y0 + 18.8, 1.5), (s + 1.6, y0 + 18.6, 1.5), (s + 1.6, y0 + 19.6, 1.5), (s, y0 + 19.8, 1.5)],
                       ('g1_omitka_jiri', 0.9))


M_PIL = 'g1_brana_pilir'
M_SOCHA = 'g1_brana_socha'


def _pier(G, x, z, w, d, y0, h, lod0):
    """Pilíř brány: sokl, rustikované kvádry s vpadlým zrcadlem, profilovaná římsa s přesahem, stupňovitý podstavec."""
    G.box((x, y0 - 0.5, z), (d + 0.5, 1.1, w + 0.5), (M_PIL, 0.9))                       # sokl
    G.box((x, y0 + 0.6, z), (d, h - 0.6, w), (M_PIL, 1.0), mtop=(M_PIL, 0.85))
    if lod0:
        # rustika: vodorovné spáry kvádrů a vystouplé zrcadlo na všech stranách
        for k in range(1, int((h - 0.6) / 0.85) + 1):
            G.box((x, y0 + 0.6 + 0.85 * k - 0.05, z), (d + 0.08, 0.08, w + 0.08), (M_PIL, 0.72))
        G.box((x, y0 + 1.4, z), (d - 0.9, h - 2.6, w + 0.1), (M_PIL, 1.08))
        G.box((x, y0 + 1.4, z), (d + 0.1, h - 2.6, w - 0.9), (M_PIL, 1.08))
    # profilovaná římsa: tři stupně s přesahem
    for k, (e, t) in enumerate(((0.25, 0.3), (0.55, 0.35), (0.8, 0.3))):
        G.box((x, y0 + h + 0.3 * k + (0.05 if k == 2 else 0), z), (d + e, t, w + e), (M_PIL, 0.92 - 0.06 * k))
    yt = y0 + h + 0.95
    G.box((x, yt, z), (d - 0.3, 0.35, w - 0.3), (M_PIL, 0.85))                         # podstavec sousoší
    G.box((x, yt + 0.35, z), (d - 0.7, 0.3, w - 0.7), (M_PIL, 0.8))
    return yt + 0.65


def _giants(G, x, y, z, flip, club, S=1.5):
    """Sousoší bojujících obrů (kopie Platzerových): vítěz stojí s napřaženou paží (dýka / kyj), poražený klečí pod
    ním. Skládá se z trupu, hlavy a končetin (tyče a koule), tmavý pískovec. Rámec: s podél brány, n ven (na západ)."""
    m = M_SOCHA
    # bez zrcadlení (zachová orientaci ploch); druhé sousoší se liší kyjem a pootočením
    rot = math.radians(-20.0 if flip else 20.0)
    ex = (math.sin(rot), 0.0, math.cos(rot))
    ez = (-math.cos(rot), 0.0, math.sin(rot))

    def P(p):
        return (p[0] * S, p[1] * S, p[2] * S)

    def R(a, b, r, mm, seg=6):
        G.rod(P(a), P(b), r * S, mm, seg=seg)

    def SP(c, r, mm, seg=8, rings=4):
        G.sphere(P(c), r * S, mm, seg=seg, rings=rings)
    with G.at(Frame.make((x, y, z), ex, (0, 1, 0), ez)):
        G.box((0.0, 0.0, 0.0), (2.4 * S * 0.85, 0.35 * S, 2.0 * S * 0.85), (m, 0.9))                               # skála
        # poražený: klečí vpředu, trup skloněný, hlava dole, ruka se brání
        R((0.35, 0.45, 0.35), (0.95, 0.35, 0.75), 0.26, m, seg=6)                   # stehno
        R((0.95, 0.35, 0.75), (1.05, 0.35, 0.05), 0.2, m, seg=6)                    # bérec
        R((-0.25, 0.45, 0.55), (-0.55, 0.35, 0.95), 0.25, m, seg=6)
        R((0.2, 0.55, 0.45), (0.55, 1.45, 0.75), 0.46, m, seg=8)                    # trup
        SP((0.45, 0.95, 0.65), 0.5, m, seg=8, rings=4)                             # bedra
        SP((0.95, 1.55, 0.95), 0.27, m, seg=8, rings=4)                            # hlava
        R((0.55, 1.45, 0.75), (1.2, 1.75, 0.35), 0.15, m, seg=6)                    # paže vzhůru
        R((0.4, 1.35, 0.95), (0.75, 0.6, 1.2), 0.15, m, seg=6)                      # opřená ruka
        # vítěz: noha na zádech poraženého, druhá stojí, trup vzpřímený, plášť za zády
        R((-0.65, 0.35, -0.1), (-0.45, 1.25, 0.0), 0.24, m, seg=6)                  # stojná bérec
        R((-0.45, 1.25, 0.0), (-0.2, 2.15, 0.0), 0.3, m, seg=6)                     # stehno
        R((0.45, 1.6, 0.55), (0.5, 1.95, 0.2), 0.22, m, seg=6)                      # nakročená noha
        R((0.5, 1.95, 0.2), (0.15, 2.2, 0.0), 0.28, m, seg=6)
        SP((-0.05, 2.25, 0.0), 0.42, m, seg=8, rings=4)                            # pánev
        R((-0.05, 2.25, 0.0), (0.05, 3.25, 0.1), 0.5, m, seg=8)                     # trup
        SP((0.05, 3.25, 0.1), 0.52, m, seg=8, rings=4)                             # hruď a ramena
        SP((0.2, 3.85, 0.25), 0.27, m, seg=8, rings=4)                             # hlava
        R((0.4, 3.45, 0.0), (0.6, 4.1, -0.15), 0.17, m, seg=6)                      # napřažená paže
        R((0.6, 4.1, -0.15), (0.55, 4.7, -0.1), 0.15, m, seg=6)
        if club:
            R((0.55, 4.6, -0.1), (0.1, 5.3, -0.2), 0.16, (m, 1.15), seg=6)          # kyj
        else:
            R((0.55, 4.75, -0.1), (0.6, 5.35, -0.1), 0.05, ('ram', 1.4), seg=4)     # dýka
        R((-0.35, 3.35, 0.1), (0.25, 2.6, 0.65), 0.17, m, seg=6)                    # paže dolů na protivníka
        R((0.25, 2.6, 0.65), (0.75, 1.95, 0.9), 0.15, m, seg=6)
        R((-0.4, 3.45, -0.25), (-0.75, 1.5, -0.55), 0.32, (m, 0.92), seg=6)         # plášť


def _putti(G, x, y, z):
    """Andílci se znakem na nižších pilířích."""
    m = M_SOCHA
    G.box((x, y, z), (1.4, 0.3, 1.4), (m, 0.9))
    for dz, hh in ((-0.3, 1.5), (0.35, 1.3)):
        G.rod((x, y + 0.3, z + dz), (x, y + 0.3 + hh * 0.55, z + dz), 0.26, m, seg=6)
        G.sphere((x, y + 0.3 + hh * 0.7, z + dz), 0.22, m, seg=6, rings=3)
    G.box((x - 0.3, y + 0.6, z), (0.15, 0.9, 0.7), (m, 1.1))                               # znak


def _sentry(G, x, z):
    """Strážní budka: úzká, bílá s šedými šikmými pruhy, stříška, tmavý otvor na západ."""
    w, d, hh = 1.25, 1.1, 2.6
    G.box((x, 51.0, z), (d, hh, w), ('omitka_bila', 1.0))
    if G.lod == 0:
        with G.at(Frame.make((x - d / 2 - 0.01, 51.0, z + w / 2), (0, 0, -1), (0, 1, 0), (-1, 0, 0))):
            G.poly([(0.3, 0.1, 0.0), (w - 0.3, 0.1, 0.0), (w - 0.3, 2.0, 0.0), (w / 2, 2.25, 0.0), (0.3, 2.0, 0.0)], 'cerna')
        for side in (-1, 1):                   # boky: šikmé pruhy
            zf = z + side * (w / 2 + 0.01)
            for k in range(6):
                y_ = 51.2 + k * 0.42
                G.poly([(x - d / 2, y_, zf), (x + d / 2, y_ + 0.35, zf), (x + d / 2, y_ + 0.55, zf), (x - d / 2, y_ + 0.2, zf)]
                       if side > 0 else
                       [(x - d / 2, y_ + 0.2, zf), (x + d / 2, y_ + 0.55, zf), (x + d / 2, y_ + 0.35, zf), (x - d / 2, y_, zf)],
                       'g1_budka_seda')
        for k in range(5):                     # čelo: šikmé pruhy vedle otvoru
            y_ = 51.2 + k * 0.48
            for (za, zb) in ((z - w / 2, z - w / 2 + 0.3), (z + w / 2 - 0.3, z + w / 2)):
                G.poly([(x - d / 2 - 0.02, y_, zb), (x - d / 2 - 0.02, y_ + 0.22, zb), (x - d / 2 - 0.02, y_ + 0.42, za),
                        (x - d / 2 - 0.02, y_ + 0.2, za)], 'g1_budka_seda')
    # stříška (sedlová, hřeben kolmo k bráně)
    G.quad((x - d / 2 - 0.15, 51.0 + hh, z - w / 2 - 0.12), (x + d / 2 + 0.1, 51.0 + hh, z - w / 2 - 0.12),
           (x + d / 2 + 0.1, 51.0 + hh + 0.45, z), (x - d / 2 - 0.15, 51.0 + hh + 0.45, z), ('ram', 1.2))
    G.quad((x + d / 2 + 0.1, 51.0 + hh, z + w / 2 + 0.12), (x - d / 2 - 0.15, 51.0 + hh, z + w / 2 + 0.12),
           (x - d / 2 - 0.15, 51.0 + hh + 0.45, z), (x + d / 2 + 0.1, 51.0 + hh + 0.45, z), ('ram', 1.2))


def _ring_yz(G, x, y, z, r, m, rr=0.06, n=8):
    """Kroužek (volutka) mříže ve svislé rovině brány."""
    pts = [(x, y + r * math.sin(2 * math.pi * k / n), z + r * math.cos(2 * math.pi * k / n)) for k in range(n)]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        G.rod(a, b, rr, m, seg=3)


def giants_gate(G):
    """Brána Gigantů (1768, sousoší obrů kopie podle I. F. Platzera): mříž mezi Hradčanským náměstím a I. nádvořím.
    Hlavní pilíře se sousošími bojujících obrů, pozlacený ornamentální oblouk s korunou nad průchodem, otevřená
    kovaná vrata, nižší boční pilíře s andílky a vázami, kovaný plot se zlacenými hroty na nízké podezdívce, strážní
    budky (foto 03_side)."""
    G.part('brana_gigantu')
    lod0 = G.lod == 0
    x0 = -179.0
    y0 = 51.0
    z0, z1 = 64.0, 126.0
    piers = [z0, 80.0, 90.0, 100.0, 110.0, z1]
    HW = {}
    for z in piers:
        main = z in (90.0, 100.0)
        w, d, h = (4.0, 3.4, 4.3) if main else ((2.0, 2.0, 4.4) if z in (80.0, 110.0) else (1.5, 1.5, 3.8))
        HW[z] = w
        if lod0:
            yt = _pier(G, x0, z, w, d, y0, h, lod0)
        else:
            G.box((x0, y0 - 0.5, z), (d, h + 1.5, w), M_PIL)
            yt = y0 + h + 1.0
        if main:
            if lod0:
                _giants(G, x0, yt, z, z > 95.0, z > 95.0)
            else:
                G.box((x0, yt, z), (1.6, 4.0, 1.8), M_SOCHA)
                G.box((x0 - 0.4, yt, z), (1.0, 1.6, 1.4), M_SOCHA)
        elif lod0 and z in (80.0, 110.0):
            _putti(G, x0, yt, z)
        elif lod0:
            G.lathe((x0, z), [(0.35, yt), (0.55, yt + 0.5), (0.4, yt + 1.0), (0.2, yt + 1.15), (0.0, yt + 1.3)], (M_PIL, 0.9), seg=8)
    # pozlacený ornamentální oblouk nad průchodem a otevřená vrata
    za, zb = 90.0 + HW[90.0] / 2, 100.0 - HW[100.0] / 2
    zc, half = (za + zb) / 2, (zb - za) / 2
    ys = y0 + 4.3 + 0.6
    n = 14 if lod0 else 6
    for (ry, m, rr) in ((1.0, ('ram', 1.0), 0.09), (1.9, 'zlato', 0.1), (2.6, 'zlato', 0.09)) if lod0 else ((1.4, 'zlato', 0.1),):
        pts = [(x0, ys + ry * math.sin(math.pi * k / n), za + (zb - za) * k / n) for k in range(n + 1)]
        for a, b in zip(pts[:-1], pts[1:]):
            G.rod(a, b, rr, m, seg=4)
    if lod0:
        for k in range(1, 12):                 # svislé spojky a volutky mezi oblouky
            t = k / 12
            zz = za + (zb - za) * t
            yl = ys + 1.0 * math.sin(math.pi * t)
            yh = ys + 2.6 * math.sin(math.pi * t)
            G.rod((x0, yl, zz), (x0, yh, zz), 0.04, 'zlato', seg=3)
            _ring_yz(G, x0, yl + (yh - yl) * 0.35, zz + 0.2, 0.2 + 0.06 * (k % 3), 'zlato')
            _ring_yz(G, x0, yl + (yh - yl) * 0.72, zz - 0.15, 0.16 + 0.05 * ((k + 1) % 3), 'zlato')
            _ring_yz(G, x0, yh + 0.25 * math.sin(math.pi * t), zz, 0.14, 'zlato', n=6)       # listy a úponky nad obloukem
            G.rod((x0, yl + 0.1, zz - 0.3), (x0, yh - 0.1, zz + 0.3), 0.04, 'zlato', seg=3)
        for side in (-1, 1):                   # velké volutové úponky u pilířů
            _ring_yz(G, x0, ys + 0.7, zc + side * (half - 0.7), 0.45, 'zlato', rr=0.05, n=10)
            _ring_yz(G, x0, ys + 0.35, zc + side * (half - 1.4), 0.3, 'zlato', rr=0.05)
        # koruna s křížkem
        yk = ys + 2.6
        G.lathe((x0, zc), [(0.28, yk), (0.34, yk + 0.2), (0.26, yk + 0.4), (0.42, yk + 0.65), (0.0, yk + 0.8)], 'zlato', seg=8)
        G.sphere((x0, yk + 0.9, zc), 0.1, 'zlato', seg=6, rings=3)
        G.box((x0, yk + 0.95, zc), (0.06, 0.35, 0.06), 'zlato')
        G.box((x0, yk + 1.15, zc), (0.06, 0.06, 0.25), 'zlato')
        # otevřená vrata: dvě křídla přiklopená dovnitř k pilířům, svislé pruty se zlatými hroty
        for zl in (za + 0.15, zb - 0.15):
            xa, xb = x0 + 1.7, x0 + 1.7 + half
            G.box((xa, y0 + 0.15, zl), (0.04, 0.08, 0.04), 'ram')
            for yy in (y0 + 0.3, y0 + 2.2, y0 + 4.1):
                G.rod((xa, yy, zl), (xb, yy, zl), 0.05, 'ram', seg=4)
            for j in range(int(half / 0.22) + 1):
                xx = xa + j * 0.22
                G.rod((xx, y0 + 0.2, zl), (xx, y0 + 4.4, zl), 0.025, 'ram', seg=3)
                G.pyramid(rect(xx - 0.05, zl - 0.05, xx + 0.05, zl + 0.05), y0 + 4.4, (xx, y0 + 4.7, zl), 'zlato')
    # kovaný plot na nízké podezdívce mezi bočními pilíři
    for zpa, zpb in zip(piers[:-1], piers[1:]):
        if zpa == 90.0:
            continue
        ua, ub = zpa + HW[zpa] / 2, zpb - HW[zpb] / 2
        G.box((x0, y0 - 0.5, (ua + ub) / 2), (0.8, 1.1, ub - ua), (M_PIL, 0.95))
        if not lod0:
            G.box((x0, y0 + 0.6, (ua + ub) / 2), (0.05, 3.0, ub - ua), ('ram', 1.0))
            continue
        for yy in (y0 + 0.9, y0 + 3.3):
            G.box((x0, yy, (ua + ub) / 2), (0.08, 0.1, ub - ua), 'ram')
        nb = int((ub - ua) / 0.32)
        for j in range(1, nb):
            zz = ua + (ub - ua) * j / nb
            G.rod((x0, y0 + 0.6, zz), (x0, y0 + 3.5, zz), 0.03, 'ram', seg=3)
            G.pyramid(rect(x0 - 0.05, zz - 0.05, x0 + 0.05, zz + 0.05), y0 + 3.5, (x0, y0 + 3.75, zz), 'zlato')
    # strážní budky před hlavními pilíři (z náměstí)
    _sentry(G, x0 - 3.2 / 2 - 0.75, 90.6)
    _sentry(G, x0 - 3.2 / 2 - 0.75, 100.4)


def courtyard_monuments(G):
    G.part('obelisk_sv_jiri')
    y0 = 53.0
    # žulový obelisk (Plečnik, 1928)
    G.box((-35.0, y0 + 0.4, 63.0), (2.2, 0.8, 2.2), 'zula')
    G.frustum(rect(-35.6, 62.4, -34.4, 63.6), y0 + 0.8, rect(-35.35, 62.65, -34.65, 63.35), y0 + 16.0, ('zula', 0.92), top=False)
    G.pyramid(rect(-35.35, 62.65, -34.65, 63.35), y0 + 16.0, (-35.0, y0 + 16.8, 63.0), 'zlato')
    # jezdecká socha sv. Jiří (bronz) na podstavci s kašnou
    G.box((-12.0, y0 + 1.4, 58.0), (1.6, 2.8, 3.0), 'piskovec')
    if G.lod == 0:
        G.box((-12.0, y0 + 3.6, 58.0), (0.8, 1.2, 2.2), 'bronz')
        G.box((-12.0, y0 + 4.6, 59.0), (0.6, 0.9, 0.6), 'bronz')
        G.box((-12.0, y0 + 5.0, 57.6), (0.4, 1.4, 0.4), 'bronz')


def build(G, ctx):
    rr = R(ctx)
    generic(G, ctx)
    vladislav(G)
    vsech_svatych(G, rr[42376181])
    jiri(G, rr[40352919])
    towers(G, ctx)
    golden_lane(G, ctx)
    matyas_gate(G)
    giants_gate(G)
    courtyard_monuments(G)
