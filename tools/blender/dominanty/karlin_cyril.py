"""Kostel sv. Cyrila a Metoděje v Karlíně (K. Rösner a I. Ullmann, 1854–1863): novorománská trojlodní bazilika.

Hlavní průčelí k severu (Karlínské náměstí) s předsíní (hluboký střední portál s archivoltami a sloupky, dvě nižší boční arkády),
řadou devíti světců v arkádě pod rozetou, velkou rozetou a štítem
s obloučkovým vlysem; vysoká hlavní loď s okny ve dvojicích a lizénami, nižší boční lodě. Dvojice hranolových věží
(73 m) stojí po stranách chóru na jižním konci, mají sdružená románská okna, obloučkové vlysy, hodiny a vysoké
jehlanové střechy; za nimi půlkruhová apsida a sakristie s apsidiolami.

Půdorys a výšky: dnešní model IPR (Budovy 3D) a RÚIAN. Osy: u od severního průčelí k apsidě (78,7° od +x),
v napříč (+v k západu, osa lodi v = −0,75).
Zdroj výšek: věže 73–74 m včetně křížů (Wikipedie), loď a chór podle IPR Budovy 3D.
"""
import numpy as np

import kit
import kit_g3 as K
from kit import Frame, ngon, rect

SOURCE = 'vlastní model (tools/blender/dominanty/karlin_cyril.py); půdorys a výšky z IPR Praha a RÚIAN'
ATTRIBUTION = 'data base © IPR Praha (CC BY 4.0), RÚIAN ČÚZK (CC BY 4.0); model Pražská poušť'
BUDGET = 40000

AX = ((-7.0, -37.0), 78.7)
M, MT, MR = 'omitka_piskova', 'kamen_karlin', 'bridlice'
MW = 'kamen_karlin_pole'       # výplně stěn lodí a chóru: hnědošedé zdivo (fotky 2019–2022), světlé jen pole věží
MD = 'kamen_karlin'             # tmavé pískovcové zdivo (průčelí, apsida); světlé jsou jen omítané výplně
VC = -0.75
NV0, NV1 = -9.6, 8.1          # hlavní loď
EAVE, RIDGE = 28.2, 35.8
AV0, AV1 = -15.4, 15.6        # boční lodě
A_EAVE, A_TOP = 13.2, 18.6
NU0, NU1 = 0.7, 56.1          # loď až ke konci věží
TU0, TU1 = 48.2, 56.1
SHAFT, PYR = 50.0, 71.8
C_EAVE, C_RIDGE = 20.5, 28.0  # chór a apsida
CU1 = 67.6                    # střed apsidy

VIEWS = {
    'sever': dict(target=(-4, 28, -30), az=350, el=8, dist=140, lens=45),
    'sz': dict(target=(-2, 26, -5), az=300, el=16, dist=180, lens=40),
    'jv': dict(target=(-2, 26, 0), az=135, el=16, dist=180, lens=40),
    'veze': dict(target=(3, 50, 14), az=110, el=8, dist=80, lens=50),
}
# průčelí míří na az 348,7°, západní bok na 258,7°, východní na 78,7°
REFS = {
    '01_side': dict(target=(-15, 30, -45), az=325, el=3, dist=135, lens=34),
    '02_front': dict(target=(-3.5, 22, -19.0), az=303, el=-8, dist=72, lens=27),
    '00_front': dict(target=(15.0, 27, 14.0), az=104, el=-24, dist=52, lens=19),
    # 03 dálkový pohled od jihovýchodu přes střechy (věže těsně vedle sebe, loď vpravo za nimi, ~1,5 km, dlouhé ohnisko)
    '03_detail': dict(target=(44.2, 23, -73.9), az=115, el=0, dist=1500, lens=148),
}


def rwin(u, y0, w, h, pair=False, **kw):
    d = dict(u=u, y0=y0, w=w, h=h, kind='round', mullions=1 if pair else 0, tracery=False, depth=0.45, splay=0.15,
             m_frame=MT)
    d.update(kw)
    return d


def build(G, ctx):
    with G.at(Frame.axis(*AX)):
        # ------------------------------------------------------------------ hlavní loď (světlíky)
        G.part('lod')
        bays = 8
        bu = [NU0 + 3.0 + (TU0 - NU0 - 3.0) * (i + 0.5) / bays for i in range(bays)]
        for v, sg in ((NV0, -1), (NV1, 1)):
            K.nave_walls(G, NU0, TU0, v, A_TOP - 1.0, EAVE, [rwin(u, A_TOP + 1.2, 2.4, 6.0, pair=True) for u in bu],
                         MW, MT, cornice=False, out_sign=sg)
            a, b = ((NU0, v), (TU0, v)) if sg > 0 else ((TU0, v), (NU0, v))
            with G.wall(a, b, 0.0):
                L = TU0 - NU0
                K.lombard(G, L, EAVE - 0.4, pitch=1.1, h=0.9, d=0.22, m=MT)
                K.lesenes(G, L, A_TOP, EAVE - 1.0, L / bays, m=MT)
        kit.roof_gable(G, NU0 + 0.3, NU1 + 0.2, NV0, NV1, EAVE, RIDGE, m=MR, overhang=0.5, courses=12, step=0.05,
                       m_ridge='bridlice_svetla')

        # ------------------------------------------------------------------ boční lodě
        for name, vo, vi, sg in (('lod_bocni_vychod', AV0, NV0, -1), ('lod_bocni_zapad', AV1, NV1, 1)):
            G.part(name)
            K.nave_walls(G, NU0 + 2.2, TU0, vo, 0.0, A_EAVE, [rwin(u, 3.2, 2.0, 6.4) for u in bu], MW, MT, cornice=False,
                         out_sign=sg)
            a, b = ((NU0 + 2.2, vo), (TU0, vo)) if sg > 0 else ((TU0, vo), (NU0 + 2.2, vo))
            with G.wall(a, b, 0.0):
                L = TU0 - NU0 - 2.2
                K.lombard(G, L, A_EAVE - 0.3, pitch=1.1, h=0.9, d=0.22, m=MT)
                K.lesenes(G, L, 0.0, A_EAVE - 0.9, L / bays, m=MT)
                if G.lod == 0:
                    kit.wall_box(G, -0.05, L + 0.05, 0.0, 0.9, 0.0, 0.2, 'zula')
            kit.roof_shed(G, NU0 + 2.2, TU0, vo, vi, A_EAVE, A_TOP, m=MR, overhang=0.4, courses=6, step=0.05)
            K.poly_out(G, [(NU0 + 2.2, A_EAVE, vo), (NU0 + 2.2, A_TOP, vi), (NU0 + 2.2, A_EAVE, vi)], (-1, 0, 0), MW)
            K.end_wall(G, NU0 + 2.2, min(vo, vi), max(vo, vi), 0.0, A_EAVE, MW, out_sign=-1,
                       fn=lambda G, L: [dict(s=L / 2, y0=4.0, w=1.6, h=5.0, kind='round', tracery=False, m_frame=MT)])

        # ------------------------------------------------------------------ severní průčelí s předsíní
        G.part('pruceli')

        L = NV1 - NV0
        with G.wall((NU0, NV0), (NU0, NV1), 0.0, inside=(20.0, VC)):
            # předsíň: hluboký střední portál s ustupujícími archivoltami a sloupky, dvě nižší boční arkády
            arcs = [(L / 2, 5.6, 10.4, 2.8), (2.9, 3.0, 7.6, 1.8), (L - 2.9, 3.0, 7.6, 1.8)]   # (s, w, h, hloubka)
            outs = [K.fix_outline(kit.window_outline(sc, 0.0, w, h, 'round')) for sc, w, h, dp in arcs]
            if G.lod == 0:
                G.wall_with_openings(L, 0.0, EAVE, outs, MD)
                for (sc, w, h, dp), o in zip(arcs, outs):
                    G.reveal(o, 0.0, -dp, MT)
                    G.poly([(p[0], p[1], -dp) for p in o], 'cerna')
                    nst = 4 if w > 4 else 2           # archivolty a sloupky v ostění
                    for j in range(nst):
                        ww = w + 0.5 * (nst - j)
                        oo = kit.arch_pts(ww, h - w / 2, 'round', n=6, y0=0.0, s0=sc)
                        ii = kit.arch_pts(ww - 0.5, h - w / 2, 'round', n=6, y0=0.0, s0=sc)
                        kit._band(G, oo, ii, 0.12 * (nst - j) + 0.05, MT if j % 2 == 0 else MD, side=True)
                        for sg in (-1, 1):
                            kit.column(G, (sc + sg * (ww / 2 - 0.25), 0.15 * (nst - j)), 0.16, 0.0, h - w / 2, m=MT, seg=6)
                kit.wall_box(G, 0.0, L, 11.4, 11.9, 0.0, 0.45, MT)
                K.lombard(G, L, 11.2, m=MT)
                # řada světců v arkádě pod rozetou (fotka 02 z Karlínského náměstí)
                nsa = 9
                for i in range(nsa):
                    sc = 1.4 + (L - 2.8) * (i + 0.5) / nsa
                    ww = (L - 2.8) / nsa * 0.78
                    o = kit.arch_pts(ww, 14.6 - ww / 2, 'round', n=3, y0=12.0, s0=sc)
                    G.poly([(p[0], p[1], 0.02) for p in o], 'kamen_tmavy')
                    kit.statue(G, (sc, 0.22), 12.05, 2.3, m='socha', arms=True)
                    if i < nsa - 1:
                        kit.column(G, (sc + (L - 2.8) / nsa / 2, 0.15), 0.12, 12.0, 14.4, m=MT, seg=6)
                kit.wall_box(G, 0.0, L, 14.6, 15.1, 0.0, 0.4, MT)
            else:
                G.quad((0, 0.0, 0), (L, 0.0, 0), (L, EAVE, 0), (0, EAVE, 0), MD)
                for o in outs:
                    G.poly([(p[0], p[1], 0.06) for p in o], 'cerna')
            kit.rose(G, L / 2, 20.6, 3.6, n=16, m=MT, m_glass='sklo')
            if G.lod == 0:
                for s in (0.6, L - 0.6):          # nárožní pilíře průčelí
                    kit.wall_box(G, s - 0.6, s + 0.6, 0.0, EAVE + 0.4, 0.0, 0.7, MT, bottom=False)
            kit.wall_box(G, -0.3, L + 0.3, EAVE - 0.5, EAVE + 0.1, 0.0, 0.6, MT)
            pts = kit.gable(G, L, EAVE, RIDGE - EAVE + 0.6, -0.8, 0.3, MD, kind='tri', m_trim='kamen_tmavy')
            if G.lod == 0:      # obloučkový vlys podél štítu (schodovitě)
                for i in range(1, 12):
                    s = L * i / 12
                    y = EAVE + (RIDGE - EAVE) * (1 - abs(s - L / 2) / (L / 2)) - 0.7
                    o = kit.arch_pts(L / 12 * 0.7, y - 0.3, 'round', n=2, y0=y - 0.8, s0=s)
                    G.poly([(p[0], p[1], 0.33) for p in o], 'kamen_tmavy')
                kit.rose(G, L / 2, EAVE + 3.0, 1.0, n=8, m=MT, m_glass='cerna')
        K.cross_top(G, (NU0 - 0.2, VC), RIDGE + 0.8, 2.0, 'zlato')
        # schody
        for k in range(4):
            G.box((NU0 - 2.6 + k * 0.6, 0.0, VC), (5.2 - k * 1.2, 0.2 * (k + 1), L + 2.0), 'zula')

        # ------------------------------------------------------------------ věže u chóru
        for name, ring in (('vez_vychod', rect(TU0, -17.0, TU1, -9.4)), ('vez_zapad', rect(TU0, 7.9, TU1, 15.5))):
            G.part(name)
            inner_v = ring[0][1] if ring[0][1] > 0 else ring[2][1]

            def keep(mid, r, inner_v=inner_v):
                if abs(mid[1] - inner_v) < 0.2 and r['y0'] < EAVE + 1:
                    return False
                if abs(mid[0] - TU0) < 0.2 and r['y0'] < A_TOP + 1:
                    return False
                if abs(mid[0] - TU1) < 0.2 and r['y0'] < 11.5:
                    return False
                return True
            rows = [dict(y0=4.0, h=4.0, n=1, w=1.2, kind='round', tracery=False),
                    dict(y0=19.0, h=4.6, n=1, w=1.3, kind='round', tracery=False),
                    dict(y0=29.5, h=4.0, n=2, w=1.1, kind='round', tracery=False),
                    dict(y0=41.0, h=6.4, n=2, w=1.5, kind='round', mullions=1, tracery=False, m_glass='cerna', depth=0.7)]
            K.tower(G, ring, SHAFT, rows, m=M, m_trim=MT, keep=keep, bands=(13.4, 27.8, 39.6), m_low=(13.4, MW),
                    clock=dict(y=36.0, r=1.9, m_face='cerna', test=lambda mid: True))
            for a, b in K.faces(ring):
                L = K.seg_len(a, b)
                with G.wall(a, b, 0.0):
                    K.lombard(G, L, SHAFT - 0.3, pitch=0.8, m=MT)
                    K.lombard(G, L, 39.2, pitch=0.8, m=MT)
                    if G.lod == 0:
                        for s in (0.45, L - 0.45):
                            kit.wall_box(G, s - 0.45, s + 0.45, 0.0, SHAFT - 0.8, 0.0, 0.2, MT, bottom=False)
            c = ((ring[0][0] + ring[2][0]) / 2, (ring[0][1] + ring[2][1]) / 2)
            hw = (ring[2][0] - ring[0][0]) / 2 + 0.5
            hd = (ring[2][1] - ring[0][1]) / 2 + 0.5
            G.prism(rect(c[0] - hw, c[1] - hd, c[0] + hw, c[1] + hd), SHAFT, SHAFT + 0.4, MT, top=False, bottom=True)
            # čtyři štíty s pilovým vlysem a světlou výplní, z nich osmiboký břidlicový jehlan
            GR = 5.2
            ring2 = rect(c[0] - hw + 0.3, c[1] - hd + 0.3, c[0] + hw - 0.3, c[1] + hd - 0.3)
            for a2, b2 in K.faces(ring2):
                L = K.seg_len(a2, b2)
                with G.wall(a2, b2, 0.0):
                    G.poly([(0, SHAFT + 0.4, 0.0), (L, SHAFT + 0.4, 0.0), (L / 2, SHAFT + 0.4 + GR, 0.0)], MT)
                    if G.lod == 0:
                        G.poly([(0.9, SHAFT + 0.9, 0.08), (L - 0.9, SHAFT + 0.9, 0.08), (L / 2, SHAFT + GR - 0.6, 0.08)], M)
                        o = kit.arch_pts(1.0, SHAFT + 3.0, 'round', n=4, y0=SHAFT + 1.0, s0=L / 2)
                        G.poly([(p[0], p[1], 0.12) for p in o], 'cerna')
                        for k in range(1, 6):        # zubořez podél štítu
                            for sd in (-1, 1):
                                t = k / 6
                                sx = L / 2 + sd * (L / 2) * (1 - t)
                                y = SHAFT + 0.4 + GR * t - 0.35
                                kit.wall_box(G, sx - 0.18, sx + 0.18, y - 0.25, y + 0.1, 0.0, 0.25, MT)
                # sedlové stříšky štítů (krátké hřebeny k jehlanu)
                with G.wall(a2, b2, 0.0):
                    pass
            for a2, b2 in K.faces(ring2):
                L = K.seg_len(a2, b2)
                mid = ((a2[0] + b2[0]) / 2, (a2[1] + b2[1]) / 2)
                dn = np.array([mid[0] - c[0], mid[1] - c[1]])
                dn = dn / (np.linalg.norm(dn) + 1e-9)
                tv = np.array([b2[0] - a2[0], b2[1] - a2[1]]) / L
                apex = (mid[0], SHAFT + 0.4 + GR, mid[1])
                inner = (c[0] + dn[0] * 1.2, SHAFT + 0.4 + GR, c[1] + dn[1] * 1.2)
                pa = (a2[0], SHAFT + 0.4, a2[1])
                pb = (b2[0], SHAFT + 0.4, b2[1])
                ca = (c[0] + (a2[0] - c[0]) * 0.35, SHAFT + 0.4 + GR * 0.5, c[1] + (a2[1] - c[1]) * 0.35)
                cb = (c[0] + (b2[0] - c[0]) * 0.35, SHAFT + 0.4 + GR * 0.5, c[1] + (b2[1] - c[1]) * 0.35)
                G.tri(pa, apex, inner, MR)
                G.tri(pa, inner, ca, MR)
                G.tri(apex, pb, inner, MR)
                G.tri(inner, pb, cb, MR)
            r8 = min(hw, hd) * 0.62
            G.pyramid(ngon(c, r8, 8, 22.5), SHAFT + 0.4 + GR * 0.5, (c[0], PYR, c[1]), MR)
            G.sphere((c[0], PYR + 0.25, c[1]), 0.3, 'zlato', seg=8 if G.lod == 0 else 5, rings=4 if G.lod == 0 else 3)
            K.cross_top(G, c, PYR + 0.5, 1.6, 'zlato')

        # ------------------------------------------------------------------ chór, apsida, sakristie
        G.part('chor')
        CV0, CV1 = -7.0, 7.7
        for v, sg in ((CV0, -1), (CV1, 1)):
            K.nave_walls(G, TU1, CU1, v, 0.0, C_EAVE, [rwin(59.4, 10.0, 1.6, 5.0)], MW, MT, cornice=False, out_sign=sg)
            a, b = ((TU1, v), (CU1, v)) if sg > 0 else ((CU1, v), (TU1, v))
            with G.wall(a, b, 0.0):
                K.lombard(G, CU1 - TU1, C_EAVE - 0.3, m=MT)
        kit.roof_gable(G, TU1 - 0.5, CU1, CV0, CV1, C_EAVE, C_RIDGE, m=MR, overhang=0.45, courses=8, step=0.05)
        # štít chóru nad střechou chóru (východní konec hlavní lodi)
        with G.wall((TU1, NV1), (TU1, NV0), 0.0, inside=(TU0, VC)):
            K.poly_out(G, [(0.0, EAVE, 0.0), (NV1 - NV0, EAVE, 0.0), ((NV1 - NV0) / 2, RIDGE, 0.0)], (0, 0, 1), MW)
            K.wall_wins(G, NV1 - NV0, C_EAVE - 0.5, EAVE, [], MW)

        def apse_win(L):
            return [dict(s=L / 2, y0=7.0, w=min(1.5, L * 0.4), h=5.5, kind='round', tracery=False, m_frame=MT)]
        K.apse(G, CU1, (CV0 + CV1) / 2, 6.9, 7.35, 7, 0.0, C_EAVE, C_RIDGE, MD, MR, win=apse_win, m_cornice=MT)
        G.part('sakristie')
        for ring, vi in ((rect(TU1, -15.0, 63.0, -7.0), CV0), (rect(TU1, 7.7, 63.0, 14.1), CV1)):
            for a, b in K.faces(ring):
                mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                if abs(mid[1] - vi) < 0.1 or abs(mid[0] - TU1) < 0.1:
                    continue
                L = K.seg_len(a, b)
                with G.wall(a, b, 0.0):
                    K.wall_wins(G, L, 0.0, 10.4, [dict(s=L / 2, y0=3.5, w=1.3, h=3.6, kind='round', tracery=False, m_frame=MT)]
                                if L > 3 else [], MW)
                    K.lombard(G, L, 10.2, pitch=0.8, m=MT)
            G.prism(ring, 10.4, 10.7, 'plech_tmavy', top=True, walls=False)
            u0, v0, u1, v1 = ring[0][0], ring[0][1], ring[2][0], ring[2][1]
            K.apse(G, u1, (v0 + v1) / 2, 2.6, (v1 - v0) / 2 * 0.45, 5, 0.0, 9.6, 12.0, MW, MR,
                   win=lambda L: [dict(s=L / 2, y0=3.5, w=min(0.8, L * 0.4), h=2.8, kind='round', tracery=False, m_frame=MT)]
                   if L > 1.2 else [], m_cornice=MT)
