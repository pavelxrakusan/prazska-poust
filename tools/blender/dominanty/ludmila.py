"""Kostel sv. Ludmily na náměstí Míru (J. Mocker, 1888–1892): novogotická trojlodní bazilika s transeptem.

Dvojice západních věží (60 m) s osmibokými kamennými jehlany (žebra s kraby, vikýřky, vysoké nárožní fiály s kraby),
kružbový vlys pod římsami (lodě, transept, chór, věže ve výšce štítu), litinové hřebenové ozdoby, průčelí
s portálem (reliéf v tympanonu), velkou rozetou a štítem s kraby; před průčelím široké schodiště. Boční lodě
s opěráky, příčná loď se štíty a rozetami, sanktusník nad křížením, polygonální presbytář a sakristie.

Půdorys a výšky: dnešní model IPR (Budovy 3D) a RÚIAN. Osy: u k východu (−5° od +x), v k jihu, počátek před
západním průčelím v ose lodi (v = −0,75 je osa).
Zdroj výšek: věže 60 m (údaj farnosti a Wikipedie), model 61,4 m včetně kříže; loď, transept a chór podle IPR
Budovy 3D.
"""
import kit
import kit_g3 as K
from kit import Frame, ngon, rect

SOURCE = 'vlastní model (tools/blender/dominanty/ludmila.py); půdorys a výšky z IPR Praha a RÚIAN'
ATTRIBUTION = 'data base © IPR Praha (CC BY 4.0), RÚIAN ČÚZK (CC BY 4.0); model Pražská poušť'
BUDGET = 40000

AX = ((-28.8, 2.24), -5.0)
M, MT, MR, MS = 'kamen_hnedy', 'kamen_hnedy_svetly', 'bridlice', 'kamen_spire'
VC = -0.75                 # osa lodi
NV0, NV1 = -4.9, 3.4       # loď
EAVE, RIDGE = 21.5, 31.0
A_EAVE, A_TOP = 13.5, 19.5
SHAFT, SP0, SP1 = 39.0, 40.0, 59.4
TU0, TU1 = 27.4, 37.6      # příčná loď
TV0, TV1 = -16.1, 16.5
CU1 = 49.5                 # konec chóru

VIEWS = {
    'zapad': dict(target=(-20, 26, 0), az=275, el=6, dist=140, lens=45),
    'jz': dict(target=(0, 24, 0), az=230, el=14, dist=170, lens=45),
    'sv': dict(target=(0, 22, 0), az=45, el=18, dist=170, lens=45),
    'veze': dict(target=(-24, 46, 0), az=262, el=8, dist=75, lens=60),
}
# pohledy pro srovnání s fotkami (.cache/ref/dominanty/ludmila/)
REFS = {
    # průčelí míří na az 265° (osa u je −5° od +x)
    # 01 panoráma z náměstí Míru (osově, z ~150 m, dlouhé ohnisko, svislice srovnané)
    '01_front': dict(target=(-28.0, 31.0, 1.4), az=265, el=-11, dist=150, lens=75),
    # 04 (Franganillo) osově z náměstí ~150 m, z výšky očí, skoro bez sbíhání svislic
    '04_side': dict(target=(-28.0, 31.0, 1.4), az=265, el=-11.3, dist=150, lens=76),
    # 02 (Ashmarin) od jihovýchodu: jižní rameno transeptu, chór se sakristií, věže vlevo vzadu
    '02_side': dict(target=(11.9, 17.0, 8.7), az=138, el=-10, dist=58, lens=30),
    # 03 (Qasinka) závěr chóru z východu přes ulici
    '03_detail': dict(target=(21.0, 14.0, -2.9), az=85, el=-17, dist=40, lens=26),
}


def build(G, ctx):
    with G.at(Frame.axis(*AX)):
        # ------------------------------------------------------------------ věže
        for name, ring, inner_v in (('vez_sever', rect(0.9, -12.2, 8.1, -4.9), NV0), ('vez_jih', rect(0.9, 3.4, 8.1, 10.7), NV1)):
            G.part(name)

            def keep(mid, r, inner_v=inner_v):
                if abs(mid[1] - inner_v) < 0.2 and r['y0'] < EAVE + 1:
                    return False
                if abs(mid[0] - 8.1) < 0.2 and r['y0'] < A_TOP + 1:
                    return False
                if abs(mid[0] - 0.9) < 0.2 and r['y0'] < 9:
                    return False
                return True

            def west_fn(G, L):
                K.portal(G, L / 2, 0.0, 1.9, 5.0, kind='pointed', k=0.9, steps=2, m=MT, depth=0.7, gable_rise=1.4)
            rows = [dict(y0=10.8, h=5.8, n=1, w=1.7, mullions=1, transoms=1),
                    dict(y0=19.0, h=3.4, n=1, w=1.2, kind='pointed', mullions=1),
                    dict(y0=24.6, h=6.2, n=3, w=0.9, kind='pointed', tracery=False),
                    dict(y0=31.8, h=6.6, n=2, w=1.25, kind='pointed', tracery=False, m_glass='cerna', depth=0.7)]
            K.tower(G, ring, SHAFT, rows, m=M, m_trim=MT, keep=keep, bands=(10.2, 18.2, 24.0, 31.2),
                    butt=dict(w=1.2, d=1.4, steps=4, y1=28.0), west=(lambda mid: abs(mid[0] - 0.9) < 0.2, west_fn),
                    wimperg=dict(rise=6.0, clock=True), corner_pins=dict(r=0.55, h=8.0, m=MT, m_tip=MS, crockets=3))
            # kružbový vlys (ochoz) ve výšce štítu průčelí, jako na fotkách z náměstí
            for a, b in K.faces(ring):
                mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                if abs(mid[1] - inner_v) < 0.2:
                    continue
                with G.wall(a, b, 0.0):
                    K.tracery_frieze(G, K.seg_len(a, b), 23.9, h=0.8, m=MT)
            c = ((ring[0][0] + ring[2][0]) / 2, (ring[0][1] + ring[2][1]) / 2)
            G.prism(ngon(c, 3.3, 8, 22.5), SHAFT - 0.4, SP0, M, top=True)
            K.solid_spire(G, c, 3.15, SP0, SP1, seg=8, rot=22.5, m=MS, m_rib=MT, crockets=True, cross=1.6,
                          m_cross='zlato', ball=0.3, lucarnes=4, lucarne_t=0.3)

        # ------------------------------------------------------------------ průčelí, schodiště
        G.part('pruceli')

        def front(G, L):
            K.portal(G, L / 2, 1.8, 3.2, 8.4, kind='pointed', k=0.85, steps=4, m=MT, depth=1.3, gable_rise=3.2,
                     tympanum='relief')
            kit.rose(G, L / 2, 16.9, 2.8, n=16, m=MT, m_glass='sklo')
            if G.lod == 0:       # čtvercový rám rozety a vlys pod štítem
                kit._band(G, rect(L / 2 - 3.5, 13.4, L / 2 + 3.5, 20.4), rect(L / 2 - 3.1, 13.8, L / 2 + 3.1, 20.0), 0.15, MT)
            kit.wall_box(G, 0, L, EAVE - 0.5, EAVE, 0.0, 0.45, MT)
            K.tracery_frieze(G, L, EAVE - 0.5, h=0.8, m=MT)
            kit.gable(G, L, EAVE, RIDGE - EAVE + 0.5, -0.8, 0.2, M, kind='tri', m_trim=MT, pinnacles=True)
            if G.lod == 0:
                kit.crockets(G, (0.4, EAVE + 0.5), (L / 2, RIDGE + 0.3), 6, 0.14, 0.55, MT)
                kit.crockets(G, (L / 2, RIDGE + 0.3), (L - 0.4, EAVE + 0.5), 6, 0.14, 0.55, MT)
                K.niche_statue(G, L / 2, EAVE + 1.0, 3.6, m='socha')
                for f in (0.18, 0.34, 0.66, 0.82):     # slepé lomené arkády ve štítu
                    hh = (RIDGE - EAVE) * (1 - abs(f - 0.5) * 2) * 0.75 + 1.0
                    o = kit.arch_pts(0.9, EAVE + 0.6 + hh - 0.5, 'pointed', 0.9, n=2, y0=EAVE + 0.6, s0=L * f)
                    G.poly([(p[0], p[1], 0.25) for p in o], 'cerna')
            return []
        K.end_wall(G, 0.9, NV0, NV1, 0.0, EAVE, M, out_sign=-1, fn=front)
        K.cross_top(G, (0.6, VC), RIDGE + 1.0, 1.5, MT)
        for k in range(7):       # schodiště před průčelím
            G.box((0.9 - (7 - k) * 0.6, 0.0, VC + 0.4), (1.2 * (7 - k), 0.26 * (k + 1), 9.2), 'zula')

        # ------------------------------------------------------------------ hlavní loď
        G.part('lod')
        bays_u = [8.1 + (TU0 - 8.1) * (i + 0.5) / 4 for i in range(4)]
        for v, sg in ((NV0, -1), (NV1, 1)):
            K.nave_walls(G, 8.1, TU0, v, A_TOP - 1.0, EAVE,
                         [dict(u=u, y0=A_TOP + 0.4, w=2.2, h=1.6 + (EAVE - A_TOP - 2.6), kind='pointed', k=0.9, mullions=1)
                          for u in bays_u], M, MT, out_sign=sg, frieze=dict(m=MT))
        kit.roof_gable(G, 0.6, TU0 + 0.5, NV0, NV1, EAVE, RIDGE, m=MR, overhang=0.45, courses=12, step=0.05,
                       m_ridge='med')
        K.cresting(G, 9.0, TU0, RIDGE + 0.05, v=VC)          # litinový hřebenový ozdobný hřeben (fotka z jihovýchodu)

        # ------------------------------------------------------------------ boční lodě
        for name, vo, vi, sg in (('lod_bocni_sever', -11.4, NV0, -1), ('lod_bocni_jih', 11.5, NV1, 1)):
            G.part(name)
            K.nave_walls(G, 8.1, TU0, vo, 0.0, A_EAVE,
                         [dict(u=u, y0=2.6, w=2.1, h=8.0, kind='pointed', k=0.9, mullions=1, transoms=1) for u in bays_u],
                         M, MT, butt_u=[8.4] + [8.1 + (TU0 - 8.1) * i / 4 for i in range(1, 4)],
                         butt=dict(w=0.9, d=1.3, steps=2, pin_h=2.2, y1=A_EAVE + 0.8), out_sign=sg, frieze=dict(m=MT, h=0.6))
            # západní čelo boční lodi (mezi věží a okrajem)
            tv = -12.2 if sg < 0 else 10.7
            kit.roof_shed(G, 8.1, TU0, vo, vi, A_EAVE, A_TOP, m=MR, overhang=0.4, courses=6, step=0.05)
            for ue in (8.1, TU0):
                K.poly_out(G, [(ue, A_EAVE, vo), (ue, A_TOP, vi), (ue, A_EAVE, vi)], (1 if ue > 10 else -1, 0, 0), M)
            if abs(vo) > abs(tv):
                K.end_wall(G, 8.1, min(vo, tv), max(vo, tv), 0.0, A_EAVE, M, out_sign=-1)

        # ------------------------------------------------------------------ příčná loď
        G.part('transept')
        for v, sg in ((TV0, -1), (TV1, 1)):
            def tgable(G, L):
                kit.wall_box(G, 0, L, EAVE - 0.5, EAVE, 0.0, 0.45, MT)
                kit.gable(G, L, EAVE, RIDGE - EAVE + 0.4, -0.8, 0.2, M, kind='tri', m_trim=MT, pinnacles=True)
                kit.rose(G, L / 2, EAVE + 3.2, 1.8, n=12, m=MT)
                if G.lod == 0:
                    kit.crockets(G, (0.4, EAVE + 0.5), (L / 2, RIDGE + 0.2), 5, 0.14, 0.55, MT)
                    kit.crockets(G, (L / 2, RIDGE + 0.2), (L - 0.4, EAVE + 0.5), 5, 0.14, 0.55, MT)
                return [dict(s=L / 2, y0=4.0, w=4.2, h=13.5, kind='pointed', k=0.85, mullions=3, transoms=2)]
            a, b = ((TU0, v), (TU1, v)) if sg > 0 else ((TU1, v), (TU0, v))
            with G.wall(a, b, 0.0):
                L = TU1 - TU0
                K.wall_wins(G, L, 0.0, EAVE, tgable(G, L), M)
            # úhlopříčné nárožní opěráky s fiálami
            for u in (TU0, TU1):
                du = -1 if u == TU0 else 1
                d = (du * 0.7071, sg * 0.7071)
                with G.at(Frame.make((u, 0, v), (-d[1], 0, d[0]), (0, 1, 0), (d[0], 0, d[1]))):
                    kit.buttress(G, 0.0, 1.2, 1.8, 0.0, EAVE + 0.5, steps=3, m=M, m_cap=MT, pin_h=3.0 if G.lod == 0 else 0)
        # boční stěny transeptu (mimo loď a chór): (u, v0, v1, y0, okno)
        segs = [(TU0, TV0, -11.4, 0.0, True), (TU0, 11.5, TV1, 0.0, True), (TU0, -11.4, NV0, A_EAVE, False),
                (TU0, NV1, 11.5, A_EAVE, False), (TU1, TV0, -5.2, 0.0, True), (TU1, 3.7, TV1, 0.0, True)]
        for u, v0, v1, y0, win in segs:
            sg = -1 if u == TU0 else 1
            a, b = ((u, v0), (u, v1)) if sg < 0 else ((u, v1), (u, v0))
            L = v1 - v0
            with G.wall(a, b, 0.0):
                wins = [dict(s=L / 2, y0=A_EAVE + 1.5 if sg > 0 else 4.0, w=1.7, h=5.0 if sg > 0 else 12.0,
                             kind='pointed', k=0.9, mullions=1)] if (win and L > 3.5) else []
                K.wall_wins(G, L, y0, EAVE, wins, M)
                kit.wall_box(G, -0.05, L + 0.05, EAVE - 0.55, EAVE, 0.0, 0.45, MT)
                K.tracery_frieze(G, L, EAVE - 0.55, h=0.8, m=MT)
        with G.at(Frame.make((0, 0, 0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))):     # hřeben podél v
            kit.roof_gable(G, TV0 - 0.0, TV1, -TU1, -TU0, EAVE, RIDGE, m=MR, overhang=0.45, courses=12, step=0.05,
                           m_ridge='med')
            K.cresting(G, TV0 + 1.0, -3.0, RIDGE + 0.05, v=-(TU0 + TU1) / 2)
            K.cresting(G, 2.0, TV1 - 1.0, RIDGE + 0.05, v=-(TU0 + TU1) / 2)
        # sanktusník nad křížením
        G.part('sanktusnik')
        c = ((TU0 + TU1) / 2, VC)
        G.prism(ngon(c, 1.3, 8, 22.5), RIDGE - 1.0, RIDGE + 4.2, 'med', top=False)
        if G.lod == 0:
            ring = ngon(c, 1.32, 8, 22.5)
            for i in range(8):
                p, q = ring[i], ring[(i + 1) % 8]
                mx, mz = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                dd = ((q[0] - p[0]) * 0.24, (q[1] - p[1]) * 0.24)
                G.poly([(mx + dd[0], RIDGE + 0.6, mz + dd[1]), (mx - dd[0], RIDGE + 0.6, mz - dd[1]),
                        (mx - dd[0], RIDGE + 3.6, mz - dd[1]), (mx + dd[0], RIDGE + 3.6, mz + dd[1])], 'cerna')
        kit.spire(G, c, 1.45, RIDGE + 4.2, 45.0, m='med', seg=8, ball=0.2, m_ball='zlato', cross=1.0)

        # ------------------------------------------------------------------ chór a závěr
        G.part('chor')
        CV0, CV1 = -5.2, 3.7
        C_EAVE, C_RIDGE = 20.5, 29.6
        for v, sg in ((CV0, -1), (CV1, 1)):
            K.nave_walls(G, TU1, CU1, v, 0.0, C_EAVE,
                         [dict(u=u, y0=10.5, w=1.9, h=8.5, kind='pointed', k=0.9, mullions=1) for u in (41.5, 46.0)],
                         M, MT, butt_u=[43.8], butt=dict(w=0.9, d=1.3, steps=3, pin_h=2.4, y1=C_EAVE - 0.8), out_sign=sg,
                         frieze=dict(m=MT))
        kit.roof_gable(G, TU1 - 0.4, CU1, CV0, CV1, C_EAVE, C_RIDGE, m=MR, overhang=0.45, courses=10, step=0.05)
        K.cresting(G, TU1 + 0.5, CU1 - 0.3, C_RIDGE + 0.05, v=VC)

        def apse_win(L):
            return [dict(s=L / 2, y0=4.5, w=min(1.8, L * 0.42), h=13.0, kind='pointed', k=0.9, mullions=1, transoms=2)]
        K.apse(G, CU1, VC, 6.3, 4.45, 5, 0.0, C_EAVE, C_RIDGE, M, MR, win=apse_win,
               butt=dict(w=0.9, d=1.5, steps=3, pin_h=2.4, y1=C_EAVE - 0.8, m=M, m_cap=MT), m_cornice=MT,
               frieze=dict(m=MT))

        # ------------------------------------------------------------------ sakristie (u chóru)
        G.part('sakristie')
        for vo, vi, sg in ((-13.8, CV0, -1), (12.6, CV1, 1)):
            ring = rect(38.6, min(vo, vi), CU1, max(vo, vi))

            def sface(i, L, G, vi=vi, ring=ring):
                return [dict(s=L * f, y0=2.5, w=1.4, h=4.2, kind='pointed', k=0.9) for f in ((0.3, 0.7) if L > 8 else (0.5,))]
            for a, b in K.faces(ring):
                mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                if abs(mid[1] - vi) < 0.1:
                    continue
                L = K.seg_len(a, b)
                with G.wall(a, b, 0.0):
                    K.wall_wins(G, L, 0.0, 9.0, sface(0, L, G), M)
                    kit.wall_box(G, -0.05, L + 0.05, 8.5, 9.0, 0.0, 0.4, MT)
            # strmá valbová břidlicová střecha (fotky z východu a jihovýchodu)
            kit.roof_ring(G, ring, 9.0, 5.0, MR, inset=4.4, overhang=0.35)
