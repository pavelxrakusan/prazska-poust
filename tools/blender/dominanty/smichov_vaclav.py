"""Kostel sv. Václava na Smíchově (A. Barvitius, 1881–1885): novorenesanční trojlodní bazilika v duchu raně
křesťanských bazilik.

Západní průčelí k náměstí 14. října se dvěma hranolovými věžemi (49 m) se sdruženými půlkruhovými okny, hodinami,
štítky a měděnými helmicemi s lucernou; mezi nimi štítové průčelí s edikulovým portálem a kruhovým oknem; hlavní kladí ve výšce ~11 m přes celé průčelí,
na věžích boční vstupy s modrými keramickými medailony a nad kladím sochy světců v nikách s rámem. Režné cihly s lososově červenými pilastry a římsami (podle fotek z Wikimedia Commons).
Vysoká hlavní loď se světlíky a lizénami, nižší boční lodě, půlkruhová apsida.

Půdorys a výšky: dnešní model IPR (Budovy 3D) a RÚIAN. Osy: u k východu (8,8° od +x), v k jihu.
Zdroj výšek: věže 49–50 m včetně křížů (Wikipedie), kladí ~11 m, helmice a lucerna podle poměrů na fotce 01;
loď a apsida podle IPR Budovy 3D.
"""
import kit
import kit_g3 as K
from kit import Frame, rect

SOURCE = 'vlastní model (tools/blender/dominanty/smichov_vaclav.py); půdorys a výšky z IPR Praha a RÚIAN'
ATTRIBUTION = 'data base © IPR Praha (CC BY 4.0), RÚIAN ČÚZK (CC BY 4.0); model Pražská poušť'
BUDGET = 30000

AX = ((-15.5, -2.0), 8.8)
M, MT, MR = 'cihla_smichov', 'omitka_lososova', 'bridlice'
MO = 'omitka_okrova'          # okrové výplně v přízemí
VC = -1.3
NV0, NV1 = -5.6, 3.0
EAVE, RIDGE = 23.0, 26.2
AV0, AV1 = -13.1, 12.6
A_EAVE, A_TOP = 11.6, 20.8
NU0, NU1 = 8.0, 51.2
SHAFT, PYR = 36.2, 48.6
TU0, TU1 = -0.2, 8.0

VIEWS = {
    'zapad': dict(target=(-10, 22, -2), az=280, el=6, dist=130, lens=45),
    'jz': dict(target=(8, 20, 0), az=225, el=15, dist=150, lens=40),
    'sv': dict(target=(8, 20, 0), az=40, el=18, dist=150, lens=40),
    'veze': dict(target=(-12, 38, -2), az=275, el=8, dist=70, lens=50),
}
REFS = {
    # průčelí míří na az 278,8°; fotka z náměstí 14. října zblízka, širokoúhle
    '01_front': dict(target=(-15.3, 21, -3.3), az=279, el=-15, dist=52, lens=30),
}


def rw(u, y0, w, h, **kw):
    d = dict(u=u, y0=y0, w=w, h=h, kind='round', tracery=False, depth=0.4, splay=0.12, m_frame=MT)
    d.update(kw)
    return d


def build(G, ctx):
    with G.at(Frame.axis(*AX)):
        # ------------------------------------------------------------------ věže
        for name, ring in (('vez_sever', rect(TU0, -13.3, TU1, -6.3)), ('vez_jih', rect(TU0, 4.7, TU1, 12.7))):
            G.part(name)
            inner_v = ring[2][1] if ring[0][1] < 0 else ring[0][1]

            def keep(mid, r, inner_v=inner_v):
                if abs(mid[1] - inner_v) < 0.2 and r['y0'] < EAVE + 1:
                    return False
                if abs(mid[0] - TU0) < 0.2 and r['y0'] < 15:     # průčelí věže: dveře, medailon a socha v nice
                    return False
                if abs(mid[0] - TU1) < 0.2 and r['y0'] < A_TOP + 1:
                    return False
                return True
            rows = [dict(y0=3.2, h=4.6, n=1, w=1.4, kind='round', tracery=False),
                    dict(y0=12.5, h=4.6, n=1, w=1.5, kind='round', tracery=False),
                    dict(y0=19.5, h=3.6, n=2, w=0.9, kind='round', tracery=False),
                    dict(y0=28.6, h=5.8, n=1, w=2.3, kind='round', tracery=False, m_glass='cerna', depth=0.7)]
            K.tower(G, ring, SHAFT, rows, m=M, m_trim=MT, keep=keep, bands=(10.6, 18.4, 27.4),
                    clock=dict(y=24.6, r=1.5, m_face='cerna', m_ring='zlato', m_hand='zlato'))
            for a, b in K.faces(ring):
                L = K.seg_len(a, b)
                with G.wall(a, b, 0.0):
                    if G.lod == 0:
                        for s in (0.4, L - 0.4):          # nárožní bosáž / pilastry
                            kit.wall_box(G, s - 0.4, s + 0.4, 0.0, SHAFT - 0.6, 0.0, 0.18, MT, bottom=False)
                        kit.wall_box(G, -0.4, L + 0.4, SHAFT - 0.6, SHAFT + 0.1, 0.0, 0.65, MT)     # korunní římsa
                        kit.wall_box(G, -0.2, L + 0.2, 0.0, 2.6, 0.0, 0.3, 'piskovec')          # kamenný sokl
                        # hlavní kladí ve výšce ~11 m přes věže i průčelí (fotka z náměstí 14. října)
                        kit.wall_box(G, -0.3, L + 0.3, 10.0, 10.6, 0.0, 0.5, MT)
                        kit.wall_box(G, -0.55, L + 0.55, 10.6, 11.6, 0.0, 0.95, MT)
                    if abs((a[0] + b[0]) / 2 - TU0) < 0.2:
                        # boční vstup, nad ním modrý keramický medailon, nad kladím socha světce v nice
                        G.poly([(L / 2 - 0.9, 0.0, 0.32), (L / 2 + 0.9, 0.0, 0.32), (L / 2 + 0.9, 3.4, 0.32),
                                (L / 2 - 0.9, 3.4, 0.32)], 'cerna')
                        if G.lod == 0:
                            kit.wall_box(G, L / 2 - 1.2, L / 2 + 1.2, 3.4, 3.9, 0.0, 0.45, 'piskovec')
                            kit._band(G, kit.ngon((L / 2, 6.3), 1.0, 16), kit.ngon((L / 2, 6.3), 0.78, 16), 0.25,
                                      'piskovec', side=True)
                            G.poly([(p[0], p[1], 0.12) for p in kit.ngon((L / 2, 6.3), 0.8, 16)], 'mozaika_modra')
                            kit.wall_box(G, L / 2 - 1.3, L / 2 + 1.3, 12.0, 12.4, 0.0, 0.5, MT)
                            kit.wall_box(G, L / 2 - 1.5, L / 2 - 1.1, 12.4, 17.2, 0.0, 0.3, MT, bottom=False)
                            kit.wall_box(G, L / 2 + 1.1, L / 2 + 1.5, 12.4, 17.2, 0.0, 0.3, MT, bottom=False)
                            kit.wall_box(G, L / 2 - 1.6, L / 2 + 1.6, 17.2, 17.7, 0.0, 0.5, MT)
                        K.niche_statue(G, L / 2, 12.4, 4.4, m='socha', depth=0.6)
            c = ((ring[0][0] + ring[2][0]) / 2, (ring[0][1] + ring[2][1]) / 2)
            hw, hd = (ring[2][0] - ring[0][0]) / 2, (ring[2][1] - ring[0][1]) / 2
            # štítky na každé straně věže, měděná prohnutá helmice s lucernou
            for a2, b2 in K.faces(ring):
                L = K.seg_len(a2, b2)
                with G.wall(a2, b2, 0.0):
                    G.poly([(-0.4, SHAFT + 0.1, 0.5), (L + 0.4, SHAFT + 0.1, 0.5), (L / 2, SHAFT + 2.2, 0.5)], MT)
                    if G.lod == 0:
                        o = kit.arch_pts(0.8, SHAFT + 1.0, 'round', n=4, y0=SHAFT + 0.6, s0=L / 2)
                        G.poly([(p[0], p[1], 0.53) for p in o], 'cerna')
            sq = lambda k: rect(c[0] - hw * k, c[1] - hd * k, c[0] + hw * k, c[1] + hd * k)
            G.prism(sq(0.98), SHAFT, SHAFT + 1.6, M, top=False)
            y = SHAFT + 1.6
            # zvonovitá měděná helmice (vypouklá, u paty široká jako věž; fotka z náměstí)
            prof = ((1.02, 1.0, 1.2), (1.0, 0.86, 1.6), (0.86, 0.6, 1.8), (0.6, 0.4, 1.2)) if G.lod == 0 else \
                ((1.02, 0.4, 5.8),)
            for k0, k1, dy in prof:
                G.frustum(sq(k0), y, sq(k1), y + dy, 'med', top=False)
                y += dy
            G.prism(sq(0.44), y, y + 0.3, 'med', top=False)
            y += 0.3
            G.prism(sq(0.32), y, y + 2.5, 'med_tmava' if G.lod == 0 else 'med', top=False)       # lucerna
            if G.lod == 0:
                for a2, b2 in K.faces(sq(0.3)):
                    L = K.seg_len(a2, b2)
                    with G.wall(a2, b2, 0.0):
                        o = kit.arch_pts(L * 0.45, y + 2.0, 'round', n=3, y0=y + 0.35, s0=L / 2)
                        G.poly([(p[0], p[1], 0.03) for p in o], 'cerna')
            y += 2.5
            G.frustum(sq(0.4), y, sq(0.32), y + 0.4, 'med', top=False)
            G.pyramid(sq(0.32), y + 0.4, (c[0], PYR, c[1]), 'med')
            G.sphere((c[0], PYR + 0.2, c[1]), 0.3, 'zlato', seg=8 if G.lod == 0 else 5, rings=4 if G.lod == 0 else 3)
            K.cross_top(G, c, PYR + 0.4, 1.0, 'zlato')

        # ------------------------------------------------------------------ průčelí mezi věžemi (štít, portikus)
        G.part('pruceli')

        def front(G, L):
            s0 = L / 2
            if G.lod == 0:
                kit.wall_box(G, 0, L, 10.0, 10.6, 0.0, 0.5, MT)
                kit.wall_box(G, -0.3, L + 0.3, 10.6, 11.6, 0.0, 0.95, MT)       # hlavní kladí
                # pilastry, okrové výplně v přízemí, edikulový portál s lunetou a štítkem
                for f in (0.08, 0.3, 0.7, 0.92):
                    kit.wall_box(G, L * f - 0.45, L * f + 0.45, 1.6, EAVE - 0.6, 0.0, 0.3, MT, bottom=False)
                kit.wall_box(G, 0, L, 0.0, 2.6, 0.0, 0.35, 'piskovec')
                kit.wall_box(G, L * 0.3 + 0.45, L * 0.7 - 0.45, 1.6, 4.0, 0.0, 0.06, MO)
                for sx in (s0 - 1.9, s0 + 1.9):
                    kit.wall_box(G, sx - 0.35, sx + 0.35, 0.0, 6.6, 0.0, 0.55, 'piskovec', bottom=False)
                G.box((s0, 6.6, 0.4), (4.8, 0.6, 0.8), 'piskovec')
                with G.at(Frame.make((s0 - 2.4, 0, 0.0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                    kit.gable(G, 4.8, 7.2, 1.3, 0.0, 0.8, 'piskovec', kind='tri')
                o = kit.arch_pts(2.6, 5.3, 'round', n=6, y0=4.2, s0=s0)
                G.poly([(p[0], p[1], 0.08) for p in o], 'mozaika_modra')
                G.poly([(s0 - 1.3, 0.0, 0.05), (s0 + 1.3, 0.0, 0.05), (s0 + 1.3, 4.1, 0.05), (s0 - 1.3, 4.1, 0.05)], 'drevo')
                # kruhové okno v rámu
                kit._band(G, kit.ngon((s0, 15.6), 2.5, 20), kit.ngon((s0, 15.6), 1.9, 20), 0.35, MT, side=True)
                # sochy v nikách po stranách okna
            kit.wall_box(G, -0.2, L + 0.2, EAVE - 0.6, EAVE, 0.0, 0.6, MT)
            kit.gable(G, L, EAVE, RIDGE - EAVE + 1.4, -0.8, 0.3, M, kind='tri', m_trim=MT)
            if G.lod == 0:
                kit.rose(G, s0, EAVE + 1.4, 0.8, n=8, m=MT, m_glass='cerna')
            kit.rose(G, s0, 15.6, 1.9, n=8, m=MT, m_glass='sklo')
            return []
        K.end_wall(G, TU0 + 0.2, -6.3, 4.7, 0.0, EAVE, M, out_sign=-1, fn=front)
        K.cross_top(G, (TU0 - 0.2, VC), RIDGE + 1.4, 1.6, 'zlato')

        # ------------------------------------------------------------------ hlavní loď
        G.part('lod')
        bays = 7
        bu = [NU0 + (NU1 - NU0) * (i + 0.5) / bays for i in range(bays)]
        for v, sg in ((NV0, -1), (NV1, 1)):
            K.nave_walls(G, NU0, NU1, v, A_TOP - 0.8, EAVE, [rw(u, A_TOP + 0.3, 1.5, 1.9, kind='segment', k=0.15)
                                                              for u in bu], M, MT, out_sign=sg)
        kit.roof_gable(G, TU0 + 0.4, NU1 + 0.3, NV0, NV1, EAVE, RIDGE, m=MR, overhang=0.4, courses=6, step=0.04)

        # ------------------------------------------------------------------ boční lodě
        for name, vo, vi, sg in (('lod_bocni_sever', AV0, NV0, -1), ('lod_bocni_jih', AV1, NV1, 1)):
            G.part(name)
            K.nave_walls(G, NU0, NU1, vo, 0.0, A_EAVE, [rw(u, 3.4, 2.0, 5.8) for u in bu], M, MT, out_sign=sg)
            a, b = ((NU0, vo), (NU1, vo)) if sg > 0 else ((NU1, vo), (NU0, vo))
            with G.wall(a, b, 0.0):
                K.lesenes(G, NU1 - NU0, 1.2, A_EAVE - 0.6, (NU1 - NU0) / bays, m=MT)
                if G.lod == 0:
                    kit.wall_box(G, -0.05, NU1 - NU0 + 0.05, 0.0, 1.2, 0.0, 0.22, 'zula')
            kit.roof_shed(G, NU0, NU1, vo, vi, A_EAVE, A_TOP, m=MR, overhang=0.4, courses=6, step=0.04)
            for ue in (NU0, NU1):
                K.poly_out(G, [(ue, A_EAVE, vo), (ue, A_TOP, vi), (ue, A_EAVE, vi)], (1 if ue > 20 else -1, 0, 0), M)
            K.end_wall(G, NU1, min(vo, vi), max(vo, vi), 0.0, A_EAVE, M, out_sign=1,
                       fn=lambda G, L: [dict(s=L / 2, y0=3.4, w=1.6, h=5.0, kind='round', tracery=False, m_frame=MT)])
            tv = -13.3 if sg < 0 else 12.7       # západní čelo boční lodi za věží (jen když přesahuje věž)
            if abs(vo) > abs(tv) + 0.1:
                K.end_wall(G, NU0, min(vo, tv), max(vo, tv), 0.0, A_EAVE, M, out_sign=-1)
        # východní štít hlavní lodi nad apsidou
        K.poly_out(G, [(NU1, EAVE, NV0), (NU1, EAVE, NV1), (NU1, RIDGE, VC)], (1, 0, 0), M)
        K.end_wall(G, NU1, NV0, NV1, A_TOP - 0.8, EAVE, M, out_sign=1)

        # ------------------------------------------------------------------ apsida
        G.part('apsida')

        def apse_win(L):
            return [dict(s=L / 2, y0=7.0, w=min(1.5, L * 0.4), h=5.5, kind='round', tracery=False, m_frame=MT)]
        K.apse(G, NU1, VC, 6.8, 5.9, 7, 0.0, 17.6, 20.4, M, MR, win=apse_win, m_cornice=MT)
