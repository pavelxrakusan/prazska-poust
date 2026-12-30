"""Veletržní palác (O. Tyl a J. Fuchs, 1925–1928): první velká funkcionalistická stavba Prahy.

Bílý železobetonový blok o osmi až devíti podlažích s průběžnými pásovými okny (tmavé sklo, štíhlé sloupky),
vyššími nástavbami na střeše, plochými střechami s atikou a dvorem uprostřed, kde je zastřešená prosklená
Malá dvorana (sedlo z oceli a skla). Na západě nižší přístavba.

Hmoty a výšky podle dnešního modelu IPR (Budovy 3D). Osy hry (x východ, z jih), budova je k nim natočená jen
nepatrně (zanedbáno).
Zdroj výšek: IPR Budovy 3D (hlavní blok 34–43 m, nástavby do 47,2 m); vzhled fasád podle fotek 01 a 03.
"""
import kit
import kit_g3 as K
from kit import Frame, rect

SOURCE = 'vlastní model (tools/blender/dominanty/veletrzni.py); hmoty a výšky z IPR Praha a RÚIAN'
ATTRIBUTION = 'data base © IPR Praha (CC BY 4.0), RÚIAN ČÚZK (CC BY 4.0); model Pražská poušť'
BUDGET = 30000

MW, MG = 'omitka_veletrzni', 'sklo'
FH = 4.1          # výška podlaží

VIEWS = {
    'jv': dict(target=(0, 18, -8), az=125, el=18, dist=260, lens=40),
    'jz': dict(target=(0, 18, -8), az=230, el=22, dist=260, lens=40),
    'vychod': dict(target=(30, 18, -10), az=88, el=5, dist=150, lens=35),
    'shora': dict(target=(0, 10, -5), az=160, el=55, dist=260, lens=40),
}
REFS = {
    '00_front': dict(target=(20, 17, -55), az=50, el=2, dist=90, lens=26),
    # 01 z ulice Dukelských hrdinů od severu: vpravo severní blok s okny, vlevo ubíhá východní fasáda
    '01_side': dict(target=(38, 8, -40), az=4.6, el=-2.9, dist=125.6, lens=24),
    # 03 od jihovýchodu přes křižovatku: jižní čelo vlevo, dlouhá východní fasáda doprava
    '03_side': dict(target=(30.5, 15, 36), az=128, el=-11, dist=70, lens=31),
}   # 02_front a 04_detail jsou detaily vstupu (výloha NGP, vchod), nesrovnávají se


def block(G, ring, top, y0=0.0, floors=None, ground=4.8, skip=None, parapet=1.1, m=MW, punched=None):
    """Hranol s pásovými okny po podlažích na každé stěně (skip(mid) = stěna bez oken), atikou a plochou střechou."""
    nf = floors or max(1, int((top - y0 - ground - 1.0) / FH))
    for a, b in K.faces(ring):
        L = K.seg_len(a, b)
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        with G.wall(a, b, 0.0):
            G.quad((0, y0, 0), (L, y0, 0), (L, top, 0), (0, top, 0), m, sub=8.0 if G.lod == 0 else None)
            if skip and skip(mid):
                continue
            if L < 3:
                continue
            # přízemí: výlohy, výše pásová okna
            G.poly([(0.6, y0 + 0.6, 0.05), (L - 0.6, y0 + 0.6, 0.05), (L - 0.6, y0 + ground - 0.9, 0.05),
                    (0.6, y0 + ground - 0.9, 0.05)], MG)
            fy = y0 + ground
            if punched and punched(mid):     # jižní blok: jednotlivá čtvercová okna se čtyřmi tabulkami
                nb = max(1, int(L / 3.7))
                for f in range(nf):
                    ya = fy + f * FH + 0.7
                    if ya + 2.4 > top - parapet - 0.2:
                        break
                    for i in range(nb):
                        sc = L * (i + 0.5) / nb
                        G.poly([(sc - 1.1, ya, 0.05), (sc + 1.1, ya, 0.05), (sc + 1.1, ya + 2.4, 0.05), (sc - 1.1, ya + 2.4, 0.05)], MG)
                        if G.lod == 0:
                            G.poly([(sc - 0.04, ya, 0.08), (sc + 0.04, ya, 0.08), (sc + 0.04, ya + 2.4, 0.08), (sc - 0.04, ya + 2.4, 0.08)], 'plech_tmavy')
                            G.poly([(sc - 1.1, ya + 1.16, 0.08), (sc + 1.1, ya + 1.16, 0.08), (sc + 1.1, ya + 1.24, 0.08), (sc - 1.1, ya + 1.24, 0.08)], 'plech_tmavy')
                if G.lod == 0:
                    kit.wall_box(G, -0.05, L + 0.05, top - 0.25, top + 0.05, 0.0, 0.25, m)
                continue
            for f in range(nf):
                ya, yb = fy + f * FH + 0.95, fy + f * FH + FH - 0.85
                if yb > top - parapet - 0.2:
                    break
                G.poly([(0.4, ya, 0.05), (L - 0.4, ya, 0.05), (L - 0.4, yb, 0.05), (0.4, yb, 0.05)], MG)
                if G.lod == 0:
                    n = max(1, int(L / 1.6))
                    for i in range(1, n):
                        s = 0.4 + (L - 0.8) * i / n
                        G.poly([(s - 0.04, ya, 0.09), (s + 0.04, ya, 0.09), (s + 0.04, yb, 0.09), (s - 0.04, yb, 0.09)], 'ocel_svetla')
                    kit.wall_box(G, 0.2, L - 0.2, ya - 0.12, ya, 0.0, 0.12, m, ends=False)     # parapetní římsa
            if G.lod == 0:
                kit.wall_box(G, -0.05, L + 0.05, top - 0.25, top + 0.05, 0.0, 0.25, m)          # oplechování atiky
    G.prism(kit.offset_ring(ring, 0.35) or ring, top - parapet, top - parapet + 0.1, 'beton_tmavy', top=True, walls=False)
    if G.lod == 0:
        inner = kit.offset_ring(ring, 0.35)
        if inner:
            for a, b in K.faces(inner):      # vnitřní líc atiky
                L = K.seg_len(a, b)
                with G.wall(b, a, 0.0):
                    G.quad((0, top - parapet, 0), (L, top - parapet, 0), (L, top, 0), (0, top, 0), m)


def build(G, ctx):
    # ------------------------------------------------------------------ jižní blok (8 podlaží)
    G.part('jizni_blok')
    # severní blok do Veletržní ulice: jednotlivá okna (foto z křižovatky s Dukelských hrdinů)
    block(G, rect(-30.0, -73.4, 34.5, -55.0), 34.2, punched=lambda mid: mid[1] < -70.0 or mid[0] > 30.0)
    # ------------------------------------------------------------------ západní a východní křídlo kolem dvora
    G.part('zapadni_kridlo')
    block(G, rect(-31.0, -55.0, -14.5, 40.0), 38.2, skip=lambda mid: abs(mid[1] + 55.0) < 0.1)
    G.part('vychodni_kridlo')
    block(G, rect(14.5, -55.0, 30.5, 40.0), 38.2, skip=lambda mid: abs(mid[1] + 55.0) < 0.1)
    # ------------------------------------------------------------------ severní blok
    G.part('severni_blok')
    block(G, rect(-31.0, 40.0, 30.5, 57.2), 40.6)
    # ------------------------------------------------------------------ střední vyšší blok (nástavby)
    G.part('stredni_blok')
    block(G, rect(-14.5, -55.0, 14.5, -31.0), 42.6, skip=lambda mid: abs(mid[1] + 55.0) < 0.1)
    block(G, rect(-17.5, -53.6, 21.2, -38.5), 46.0, y0=42.0, floors=0, ground=0.2)
    G.part('nastavby')
    for r, h in ((rect(14.4, -43.6, 20.4, -31.9), 47.2), (rect(-20.0, -8.5, -14.6, 15.5), 41.2),
                 (rect(14.6, -8.5, 21.4, 15.5), 41.2), (rect(-28.2, 47.5, 26.8, 56.5), 42.0)):
        y0 = 38.0 if h < 42.5 else 42.0
        G.prism(r, y0, h, MW, top=True)
        if G.lod == 0:
            for a, b in K.faces(r):
                L = K.seg_len(a, b)
                with G.wall(a, b, 0.0):
                    if L > 4:
                        G.poly([(0.4, y0 + 0.9, 0.05), (L - 0.4, y0 + 0.9, 0.05), (L - 0.4, h - 0.9, 0.05), (0.4, h - 0.9, 0.05)], MG)
    # ------------------------------------------------------------------ Malá dvorana: prosklená střecha nad dvorem
    G.part('dvorana')
    yr = 20.0
    with G.at(Frame.make((0, 0, 0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))):        # hřeben podél z
        kit.roof_gable(G, -31.0, 40.0, -14.5, 14.5, yr - 1.6, yr + 1.4, m='sklo_zelene', overhang=0.0, courses=0)
    if G.lod == 0:
        for k in range(24):     # ocelová žebra
            z = -31.0 + 71.0 * (k + 0.5) / 24
            G.rod((-14.4, yr - 1.5, z), (0.0, yr + 1.5, z), 0.12, 'ocel_svetla')
            G.rod((14.4, yr - 1.5, z), (0.0, yr + 1.5, z), 0.12, 'ocel_svetla')
        G.rod((0.0, yr + 1.5, -31.0), (0.0, yr + 1.5, 40.0), 0.18, 'ocel_svetla')
    # ------------------------------------------------------------------ západní nižší přístavba
    G.part('pristavba')
    block(G, rect(-37.6, -51.3, -31.0, 57.2), 29.8, skip=lambda mid: abs(mid[0] + 31.0) < 0.1)
