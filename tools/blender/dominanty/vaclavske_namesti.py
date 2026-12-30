"""Václavské náměstí: všechny domy s průčelím do náměstí od Můstku (Na Příkopě / 28. října) po Wilsonovu ulici,
plocha náměstí (chodníky, vozovky, střední pás s tramvajovou tratí, záhony, lipová stromořadí, kiosky) po terénu DMR.

Podklady: tools/blender/dominanty/data/vaclavske_namesti.json (fp_vaclavak.py): budovy RÚIAN s průčelím na uliční
čáře (půdorysy, pata, okap, hřeben z RÚIAN/DMP), uliční čáry náměstí (zlom na křižovatce Vodičkova / Jindřišská),
mřížka DMR 5G, obrys pomníku sv. Václava (OSM w/172997075). Osy: s podél náměstí od Můstku (0) k muzeu, t napříč,
+t = západní strana (sudá čísla: Euro, Lindt, Baťa, Peterkův dům, Juliš, Alfa, Wiehlův dům, Melantrich, Fénix,
Dům módy), −t = východní (lichá: Koruna, Ambassador, Generali, Evropa, Meran, Jalta, The Flow, Dům potravin).
Náměstí stoupá od Můstku k muzeu o ~15 m (DMR), každý dům stojí na terénu u svého průčelí.

Výšky: okap a hřeben z RÚIAN (pata = DMR pod budovou), opravené podle fotek z Wikimedia Commons
(.cache/ref/dominanty/vaclavske_namesti/, jen lokálně), patra a okenní osy podle fotek. Pomník sv. Václava
(dominanta svaty_vaclav) a Národní muzeum (narodni_muzeum, i se schody a terasou) se tu NEmodelují, místo pomníku
je v dlažbě volné místo.
"""
import json
import math
import os

import numpy as np

import kit
import kit_vn as V
from kit import wall_box

ID = 'vaclavske_namesti'
BUDGET = 60000
GROUND_Y = -9.5          # zem pro AO pod nejnižším místem náměstí (Můstek je ~8 m pod origin)
SOURCE = ('vlastní model (tools/blender/dominanty/vaclavske_namesti.py); půdorysy a výšky podle RÚIAN (ČÚZK), '
          'terén DMR 5G (ČÚZK), uliční čáry a pomník podle OpenStreetMap')
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; RÚIAN a DMR 5G © ČÚZK (CC BY 4.0); vlastní model'

_D = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', ID + '.json'), encoding='utf8'))
SQ = V.Square(_D)
PAVE_S = (-6.0, 712.0)   # dlažba od Na Můstku po hranu Wilsonovy ulice (dál je silnice a terasa muzea)
TRAM_S = (292.0, 706.0)  # tramvajová trať ve středním pásu (Vodičkova – Muzeum, obnovená 2025)


def view_st(cam, target, lens=35):
    """Pohled pro export_lm.aim z kamery (s, t, výška nad terénem) na cíl (s, t, výška nad terénem)."""
    cs, ct, ch = cam
    ts, tt, th = target
    cx, cz = SQ.xz(cs, ct)
    tx, tz = SQ.xz(ts, tt)
    cy = SQ.hst(cs, ct) + ch
    ty = SQ.hst(ts, tt) + th
    dx, dy, dz = cx - tx, cy - ty, cz - tz
    hd = math.hypot(dx, dz)
    return dict(target=(tx, ty, tz), az=math.degrees(math.atan2(dx, -dz)) % 360, el=math.degrees(math.atan2(dy, hd)),
                dist=math.hypot(hd, dy), lens=lens)


VIEWS = {
    'od_muzea': view_st((745, 10, 22), (300, 4, 12), 32),          # z terasy muzea dolů k Můstku
    'od_mustku': view_st((12, 2, 7), (400, 6, 14), 30),          # z Na Můstku nahoru k muzeu
    'shora': view_st((345, -90, 720), (345, 2, 0), 30),            # celé náměstí shora (Můstek … Wilsonova)
    'shora_kriz': view_st((285, -25, 230), (285, 4, 0), 30),        # detail shora: Vodičkova / Jindřišská
    'dvory_vychod': view_st((200, -190, 110), (200, -50, 10), 30),  # zadní trakty a dvory východní strany
    'sikmo_vychod': view_st((360, -260, 260), (360, 5, 0), 30),    # šikmo shora od východu
    'zapad_vodickova': view_st((330, -14, 2), (330, 40, 16), 24),  # Wiehlův dům a Melantrich z náměstí
    'vychod_evropa': view_st((355, 18, 2), (355, -26, 15), 24),    # Evropa a Meran z náměstí
    'mustek_koruna': view_st((70, 12, 14), (25, -27, 28), 28),     # Palác Koruna s věží, Euro a Lindt naproti
    'zapad_stred': view_st((440, -10, 26), (520, 40, 18), 30),      # západní fronta nad Štěpánskou (SZIF, Fénix)
}
# srovnání s fotkami (kamera přibližně podle souřadnic snímku na Commons a perspektivy)
REFS_ALL = {
    '00_odmuzea': view_st((752, 12, 8.5), (430, 10, 12), 26),
    '01_kmuzeu': view_st((452, 8, 22), (720, 8, 10), 22),
    '02_evropa': view_st((352, 6, 1.7), (353, -26, 18), 22),
    '04_wiehl': view_st((314, 12, 1.7), (314, 39, 14), 22),
    '05_melantrich': view_st((342, 2, 1.7), (342, 39, 13), 20),
    '08_fenix': view_st((528, 0, 1.7), (575, 40, 14), 24),
    '09_jalta': view_st((470, 0, 1.7), (498, -23, 14), 22),
    '10_dummody': view_st((585, -5, 1.7), (625, 40, 14), 26),
    '11_ckd': view_st((60, -3, 1.7), (-10, -2, 10), 30),
    '13_generali': view_st((250, 2, 1.7), (250, -26, 18), 22),
}
# fotky západní strany se srovnávají u vaclavske_namesti_z (tam je fronta v GLB, tady jen jako okolí)
REFS_WEST = ('04_wiehl', '05_melantrich', '08_fenix', '10_dummody')
REFS = {k: v for k, v in REFS_ALL.items() if k not in REFS_WEST}

# ------------------------------------------------------------------------------------------------ popis domů
# style: hist (historizující: omítka, šambrány, římsy, mansarda), secese, func (funkcionalismus: pásová okna),
# glass (skleněná fasáda), modern (poválečný kamenný rastr). floors = patra nad přízemím, axes = okenní osy,
# gf = výška přízemí, roof: ('mansard', výška, materiál) | ('flat',) | ('tile', výška) (sedlová krytina k náměstí).
# eave/ridge: oprava výšky okapu / hřebene nad terénem průčelí (m), kde RÚIAN nesedí s fotkou.
HIST = 'hist'
SPEC = {
    # ---- dolní konec (Na Můstku), domy průčelím do osy náměstí
    21644829: dict(name='hotel_na_mustku', style=HIST, m='vn_ruzova', trim='stuk', floors=3, axes=8, gf=4.6,
                   roof=('tile', 4.5), gable=True),                                    # barokní hotel, fotka 11_ckd
    40357431: dict(name='ckd', style='ckd', m='vn_kamen_sedy', floors=5, axes=6),       # budova ČKD (1983), 11_ckd
    21644918: dict(name='na_prikope_1', style='modern', m='vn_kamen_sedy', floors=6, axes=6, statues=True),
    21644926: dict(name='na_prikope_roh', style=HIST, m='piskovec', floors=5, axes=4),
    # západní strana Na Můstku a nároží 28. října (audit 2026-12-30, část vaclavske_namesti_z)
    21644811: dict(name='palac_ara', style='func', m='vn_travertin', floors=8, axes=9),     # nároží 28. října / Perlová
    21644837: dict(name='na_mustku_3', style=HIST, m='omitka_okr', trim='stuk', floors=4, axes=3,
                   roof=('mansard', 3.5, 'vn_mansarda')),
    21644845: dict(name='na_mustku_5', style=HIST, m='omitka', trim='stuk', floors=5, axes=4,
                   roof=('mansard', 3.0, 'tasky')),
    21654131: dict(name='roh_28_rijna', style=HIST, m='omitka_zluta', trim='stuk', floors=6, axes=4,
                   roof=('mansard', 3.5, 'vn_mansarda')),
    # ---- východní strana (lichá čísla)
    21654671: dict(name='palac_koruna', style='koruna', m='vn_koruna', floors=6, axes=9, gf=6.0),   # č. 1, 03_koruna
    21654662: dict(name='c3', style='modern', m='omitka_seda', floors=7, axes=8, roof=('mansard', 3.5, 'vn_mansarda')),
    21654654: dict(name='hotel_ambassador', style='secese', m='omitka', trim='stuk', floors=6, axes=6,
                   roof=('mansard', 4.5, 'vn_med_patina')),                                          # č. 5
    21654646: dict(name='hotel_zlata_husa', style='secese', m='omitka_zluta', trim='stuk', floors=6, axes=6,
                   eave=24.0, roof=('mansard', 5.0, 'vn_mansarda')),                                 # č. 7
    21654638: dict(name='c9', style=HIST, m='omitka_seda', trim='stuk', floors=5, axes=6, eave=23.0,
                   roof=('mansard', 4.0, 'vn_mansarda')),
    21654620: dict(name='c13', style='modern', m='beton', floors=8, axes=7),
    21654611: dict(name='c15', style=HIST, m='omitka', trim='stuk', floors=6, axes=9, eave=25.0,
                   roof=('mansard', 4.0, 'vn_mansarda')),                                 # RÚIAN okap 1,4 m (chyba)
    21654603: dict(name='vn17', style='modern', m='omitka_bila', floors=7, axes=9, roof=('flat',)),
    21654590: dict(name='palac_generali', style='generali', m='vn_generali', trim='piskovec', floors=4, axes=9, gf=5.5,
                   eave=24.0, roof=('mansard', 4.5, 'vn_mansarda')),                                 # č. 19, 13_generali
    21654581: dict(name='obchodni_dum_csvd', style='modern', m='vn_travertin', floors=6, axes=3),     # č. 21, roh Jindřišské
    21654573: dict(name='c23', style=HIST, m='omitka', trim='stuk', floors=5, axes=5, eave=22.5,
                   roof=('mansard', 4.0, 'vn_mansarda'), gable=True),                     # neobaroko vlevo od Evropy
    21654557: dict(name='grand_hotel_evropa', style='evropa', m='vn_evropa', floors=5, axes=7, gf=5.0, eave=22.5,
                   ridge=30.0),                                                           # č. 25, 02_evropa
    21654549: dict(name='hotel_meran', style='meran', m='vn_evropa', floors=5, axes=3, gf=5.0, eave=23.0),
    21654531: dict(name='c29', style=HIST, m='omitka_okr', trim='stuk', floors=4, axes=5, roof=('mansard', 3.5, 'vn_mansarda')),
    21654522: dict(name='c31', style='modern', m='vn_travertin', floors=6, axes=6, roof=('mansard', 3.0, 'vn_mansarda')),
    21654514: dict(name='c33', style=HIST, m='omitka_seda', trim='stuk', floors=5, axes=4, eave=21.0,
                   roof=('mansard', 3.5, 'vn_mansarda')),                                 # RÚIAN okap 10,6 m (chyba)
    21654506: dict(name='c35', style='func', m='omitka_bila', floors=6, axes=10),
    21654492: dict(name='c39', style=HIST, m='omitka_zluta', trim='stuk', floors=5, axes=5, roof=('mansard', 4.0, 'vn_mansarda')),
    21654484: dict(name='palac_luxor', style='glass', m='vn_sklo_tmave', floors=6, axes=5),           # č. 41
    21654476: dict(name='hotel_jalta', style='jalta', m='vn_travertin', floors=7, axes=12, gf=5.0),   # č. 45, 09_jalta
    102947368: dict(name='the_flow', style='flow', m='vn_bila', floors=7, axes=10),                   # č. 47 (2019)
    21654468: dict(name='c49', style=HIST, m='omitka', trim='stuk', floors=5, axes=9, roof=('mansard', 3.5, 'vn_mansarda')),
    21658145: dict(name='c51', style=HIST, m='omitka_okr', trim='stuk', floors=5, axes=4, roof=('mansard', 3.0, 'tasky')),
    21654450: dict(name='c53', style=HIST, m='omitka_seda', trim='stuk', floors=5, axes=5, roof=('mansard', 3.5, 'vn_mansarda')),
    21658200: dict(name='c55', style='modern', m='vn_travertin', floors=6, axes=8),
    21654441: dict(name='c57', style=HIST, m='omitka', trim='stuk', floors=5, axes=8, roof=('mansard', 3.0, 'vn_mansarda')),
    21654433: dict(name='dum_potravin', style='modern', m='vn_kamen_sedy', floors=6, axes=5),         # č. 59
    # ---- kiosky ve středním pásu u křižovatky Vodičkova / Jindřišská
    46679511: dict(name='kiosek_1', style='kiosk', eave=3.4),
    40362531: dict(name='kiosek_2', style='kiosk', eave=3.4),
    46679529: dict(name='kiosek_3', style='kiosk', eave=3.4),
    # ---- západní strana (sudá čísla)
    25150081: dict(name='palac_euro', style='euro', m='vn_sklo_tmave', floors=7, axes=8),            # č. 2 (2002)
    21654140: dict(name='lindtuv_dum', style='glass', m='vn_sklo_tmave', floors=7, axes=6),          # č. 4
    21654158: dict(name='bata', style='bata', m='vn_bila', floors=7, axes=8, gf=5.0),                # č. 6, 07_bata
    21654166: dict(name='adamova_lekarna', style=HIST, m='omitka_okr', trim='stuk', floors=4, axes=5,
                   roof=('mansard', 3.5, 'vn_mansarda')),                                            # č. 8
    21654174: dict(name='c10', style='secese', m='omitka_bila', trim='stuk', floors=5, axes=4,
                   roof=('mansard', 3.5, 'vn_mansarda')),
    21654182: dict(name='peterkuv_dum', style='peterka', m='omitka_bila', floors=4, axes=4, gf=7.5,
                   roof=('mansard', 4.0, 'vn_mansarda')),                                            # č. 12, 06_peterka
    21654191: dict(name='c14', style=HIST, m='omitka_zluta', trim='stuk', floors=3, axes=6, roof=('tile', 4.0)),
    21654204: dict(name='hotel_pytloun', style='modern', m='omitka_seda', floors=8, axes=4),          # č. 16
    21654212: dict(name='c18', style=HIST, m='omitka', trim='stuk', floors=5, axes=7, roof=('mansard', 4.5, 'vn_mansarda')),
    21654221: dict(name='c20', style=HIST, m='omitka_ruzova', trim='stuk', floors=3, axes=3, roof=('tile', 4.0)),
    21654239: dict(name='hotel_julis', style='julis', m='vn_sklo_svetle', floors=8, axes=4, gf=5.0),  # č. 22, 14_julis
    21654247: dict(name='c24', style=HIST, m='omitka_seda', trim='stuk', floors=3, axes=3, roof=('tile', 3.0)),
    21654255: dict(name='hotel_adria', style=HIST, m='vn_ruzova', trim='stuk', floors=4, axes=5,
                   roof=('mansard', 4.5, 'tasky'), gable=True),                                      # č. 26
    21654263: dict(name='palac_alfa', style='func', m='omitka_seda', floors=7, axes=10),             # č. 28
    21654271: dict(name='c30', style=HIST, m='omitka', trim='stuk', floors=6, axes=6, roof=('mansard', 3.0, 'vn_mansarda')),
    21654280: dict(name='c32', style=HIST, m='omitka_zluta', trim='stuk', floors=6, axes=4, roof=('mansard', 3.5, 'vn_mansarda')),
    21654298: dict(name='wiehluv_dum', style='wiehl', m='vn_wiehl', floors=3, axes=7, gf=8.5),       # č. 34, 04_wiehl
    21654301: dict(name='melantrich', style='melantrich', m='vn_melantrich', floors=6, axes=10, gf=6.0),  # č. 36
    21654310: dict(name='palac_rokoko', style='secese', m='omitka', trim='stuk', floors=5, axes=6,
                   roof=('mansard', 5.0, 'vn_med_patina')),                                          # č. 38
    21654328: dict(name='c40', style=HIST, m='omitka_seda', trim='stuk', floors=6, axes=8, roof=('mansard', 4.0, 'vn_mansarda')),
    21654336: dict(name='c42_48', style=HIST, m='omitka', parts=[                                        # č. 42–48
        (0.33, dict(style=HIST, m='omitka_okr', trim='stuk', floors=6, axes=7, roof=('mansard', 4.0, 'vn_mansarda'))),
        (0.37, dict(style='modern', m='vn_travertin', floors=7, axes=8, roof=('flat',))),
        (0.30, dict(style=HIST, m='omitka', trim='stuk', floors=6, axes=6, roof=('mansard', 4.0, 'vn_mansarda')))]),
    21654344: dict(name='c50', style=HIST, m='omitka_zluta', trim='stuk', floors=4, axes=7, roof=('mansard', 3.5, 'tasky')),
    21654352: dict(name='c52', style=HIST, m='omitka_seda', trim='stuk', floors=4, axes=2, roof=('mansard', 3.0, 'tasky')),
    21654361: dict(name='szif', style=HIST, m='omitka_bila', trim='stuk', floors=5, axes=9, gf=5.5,
                   roof=('mansard', 5.0, 'tasky'), balconies=True),                                  # SZIF, 01_kmuzeu
    21654379: dict(name='palac_fenix', style='fenix', m='vn_fenix', floors=6, axes=11, gf=5.0),     # č. 56, 08_fenix
    21654387: dict(name='dum_mody', style='dummody', m='vn_kamen_sedy', floors=6, axes=7, gf=5.0),   # č. 58, 10_dummody
    21654395: dict(name='c60', style=HIST, m='omitka', trim='stuk', floors=5, axes=8, roof=('mansard', 4.0, 'vn_mansarda'),
                   gable=True),
    21654409: dict(name='c62', style=HIST, m='omitka_okr', trim='stuk', floors=5, axes=4, roof=('mansard', 3.5, 'vn_mansarda')),
    21654417: dict(name='c64', style='modern', m='omitka_seda', floors=6, axes=5),
    21654425: dict(name='c66', style=HIST, m='omitka_okr', trim='stuk', floors=5, axes=5, roof=('mansard', 3.0, 'vn_mansarda')),
}


# ------------------------------------------------------------------------------------------------ pomocné
def _ring(r):
    return V.clean_ring(r)


def orient(a, c, ins):
    """Pořadí bodů hrany tak, aby kit.Frame.wall rámec neotočil (s od a k c, n ven od bodu ins)."""
    nx, nz = -(c[1] - a[1]), (c[0] - a[0])
    mx, mz = (a[0] + c[0]) / 2 - ins[0], (a[1] + c[1]) / 2 - ins[1]
    return (a, c) if mx * nx + mz * nz >= 0 else (c, a)


def _edge_inside(ring, a, b):
    """Bod 0,6 m uvnitř budovy u hrany a → b (podle polohy v prstenci)."""
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    e = (b[0] - a[0], b[1] - a[1])
    L = math.hypot(*e) or 1.0
    nn = (-e[1] / L, e[0] / L)
    p = (m[0] + nn[0] * 0.6, m[1] + nn[1] * 0.6)
    q = (m[0] - nn[0] * 0.6, m[1] - nn[1] * 0.6)
    return (p, q) if V.pip(p, ring) else (q, p)       # (uvnitř, venku)


class Ctx:
    def __init__(self, D, extra=()):
        self.bld = list(D['ruian']) + list(extra)
        self.top = {}
        for b in self.bld:
            sp = SPEC.get(b['kod'], {})
            self.top[b['kod']] = self.eave_abs(b, sp)

    def front_ground(self, b):
        """Terén u průčelí (nejnižší konec hlavní hrany do náměstí)."""
        r = b['rings'][0]
        hs = []
        for i in b['front_edges']:
            a, c = r[i], r[(i + 1) % len(r)]
            hs += [SQ.hxz(*a), SQ.hxz(*c)]
        return min(hs) if hs else b['terrain_min']

    def eave_abs(self, b, sp):
        if 'eave' in sp:
            return self.front_ground(b) + sp['eave']
        return b['foot'] + b['eave']

    def ridge_abs(self, b, sp):
        if 'ridge' in sp:
            return self.front_ground(b) + sp['ridge']
        return b['foot'] + b['ridge']

    def neighbour(self, pt, own):
        """Výška okapu sousední budovy modelu, ve které leží bod pt (None = venku)."""
        for b in self.bld:
            if b['kod'] == own:
                continue
            if V.pip(pt, b['rings'][0]) and not any(V.pip(pt, h) for h in b['rings'][1:]):
                return self.top[b['kod']]
        return None


# ------------------------------------------------------------------------------------------------ fasády
def floors_layout(yg, ye, sp):
    gf = sp.get('gf', 4.8)
    nf = sp.get('floors') or max(1, int(round((ye - yg - gf - 0.8) / 3.4)))
    fh = max(2.8, (ye - yg - gf - 0.6) / nf)
    return gf, nf, fh


def facade(G, L, ha, hb, ye, sp, lod0, end_low):
    """Průčelí do náměstí v rámci stěny (s 0..L, y absolutně, n ven). ha/hb = terén na koncích, ye = okap."""
    style = sp.get('style', HIST)
    m = sp.get('m', 'omitka')
    trim = sp.get('trim', 'stuk')
    yg = (ha + hb) / 2                            # svah podél průčelí: patra od průměru, sokl do nejnižšího bodu
    ybot = min(ha, hb) - 0.8
    gf, nf, fh = floors_layout(yg, ye, sp)
    axes = max(1, sp.get('axes') or int(round(L / 3.4)))
    axes = min(axes, max(1, int(L / 1.6)))
    sp_ax = L / axes
    y1 = yg + gf                                  # horní hrana přízemí
    sub = 10.0 if lod0 else None
    fn = STYLES.get(style)
    if fn:
        return fn(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low)
    # --- obecný dům: stěna, přízemí s výlohami, patra s okny, římsy
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), m, sub)
    V.shopfront(G, L, yg, gf, m, axes)
    if style in (HIST, 'secese'):
        V.band(G, L, y1 + 0.35, 0.45, 0.3, trim)
        ww, wh = min(1.35, sp_ax * 0.45), min(2.1, fh * 0.6)
        yb0 = y1 + 0.6 + (fh - wh) * 0.3
        hsh = (sp.get('kod', 0) * 2654435761 % 1000) / 1000.0
        if style == 'secese':
            V.win_rows(G, L, V.axes_ss(L, axes)[0], ww * 1.1, yb0, nf, fh, wh, m, sill=trim, frame=(-1,), mull=True,
                       arch_top=hsh > 0.5)
        else:
            head = sp.get('head') or ('alt', 'cornice', 'tri', 'seg')[int(hsh * 4) % 4]
            V.win_rows(G, L, V.axes_ss(L, axes)[0], ww, yb0, nf, fh, wh, m, sill=trim, head=head, frame=(0,),
                       bands=trim if nf >= 3 else None, mull=True)
        if style == 'secese' and lod0:          # secesní štítek nad středem a lizény
            V.pilasters(G, [0.4, L - 0.4], y1, ye - 0.5, 0.7, 0.25, trim)
            c = L / 2
            G.poly([(c - L * 0.22, ye, 0.1), (c + L * 0.22, ye, 0.1), (c + L * 0.12, ye + 2.6, 0.1), (c, ye + 3.4, 0.1),
                    (c - L * 0.12, ye + 2.6, 0.1)], m)
        V.cornice(G, L, ye, 0.9, 0.85, trim)
        if sp.get('gable') and lod0:            # barokní / neobarokní štít nad středními osami
            c = L / 2
            w = min(L * 0.45, 9.0)
            pts = [(c - w / 2, ye), (c + w / 2, ye), (c + w / 2, ye + 1.6), (c + w * 0.3, ye + 2.4), (c, ye + 3.6),
                   (c - w * 0.3, ye + 2.4), (c - w / 2, ye + 1.6)]
            G.extrude_profile(pts, -0.2, 0.15, m, mside=trim)
            V.oval(G, c, ye + 1.7, 0.75, 0.55, 0.17, 'vn_okno')
            V.oval(G, c, ye + 1.7, 0.95, 0.75, 0.16, trim)
        if sp.get('balconies') and lod0:
            for f in (1, 3):
                yb = y1 + 0.6 + f * fh - 0.1
                wall_box(G, L * 0.2, L * 0.8, yb - 0.25, yb, 0.0, 0.9, trim)
                wall_box(G, L * 0.2, L * 0.8, yb, yb + 1.0, 0.82, 0.9, 'ram', bottom=False)
    elif style == 'func':
        for f in range(nf if lod0 else 0):
            yb = y1 + 0.5 + f * fh + fh * 0.18
            G.poly([(0.3, yb, 0.06), (L - 0.3, yb, 0.06), (L - 0.3, yb + fh * 0.58, 0.06), (0.3, yb + fh * 0.58, 0.06)], 'vn_okno')
        V.attic(G, L, ye, 0.9, m)
    elif style == 'modern':
        ww, wh = min(1.6, sp_ax * 0.6), fh * 0.55
        V.win_rows(G, L, V.axes_ss(L, axes)[0], ww, y1 + 0.5 + fh * 0.2, nf, fh, wh, m, sill=(m, 1.08), mull=True)
        if lod0:
            V.band(G, L, y1 + 0.3, 0.3, 0.2, m)
        V.attic(G, L, ye, 0.8, m)
        if sp.get('statues') and lod0:
            for s in (L * 0.3, L * 0.7):
                V.figure(G, (s, -0.3), ye + 0.8, 2.6, 'bronz')
    elif style == 'glass':
        kit.glass_facade(G, L - 0.4, y1, ye - 0.6, m_glass=m, m_mullion='ocel', bay=sp_ax, floor=fh, depth=0.1)
        if lod0:
            V.band(G, L, ye, 0.6, 0.25, 'ocel')
    return ybot


# ---- styly klíčových domů (v rámci stěny průčelí; end_low = 0 když dolní konec s = 0 leží blíž Můstku)
def st_koruna(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Palác Koruna (Antonín Pfeiffer, 1912–14): šedý umělý kámen, dvoupatrový parter s pasáží, okna po osách,
    sochařské skupiny na atice, nárožní věž s rotundou a korunou (nároží k Na Příkopě)."""
    m = sp['m']
    sub = 10.0 if lod0 else None
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), m, sub)
    sp_ax = L / axes
    G.quad((0, ybot, 0.03), (L, ybot, 0.03), (L, yg + gf, 0.03), (0, yg + gf, 0.03), ('vn_kamen_sedy', 0.55), None)  # žula
    V.shopfront(G, L, yg, gf, m, axes, fascia=None)
    c = L * 0.55                 # vstup do pasáže s velkým obloukovým oknem a arkýř nad ním (fotka 03_koruna)
    bw = min(10.0, L * 0.3)
    if lod0:
        o = kit.arch_pts(6.0, yg + gf - 1.6, 'segment', 0.3, n=5, y0=yg + 0.2, s0=c)
        G.poly([(p[0], p[1], 0.1) for p in o], 'vn_vyloha')
    y1 = yg + gf + 1.0
    V.band(G, L, y1, 0.6, 0.45, m)
    if lod0:
        G.poly([(c - 3.4, y1 - 0.5, 1.3), (c + 3.4, y1 - 0.5, 1.3), (c + 3.4, y1 + 0.3, 1.3), (c - 3.4, y1 + 0.3, 1.3)], 'zlato')
    ss, _ = V.axes_ss(L, axes)
    V.win_rows(G, L, [x for x in ss if abs(x - c) > bw / 2 + 0.4], min(1.7, sp_ax * 0.55), y1 + 0.5 + fh * 0.2, nf, fh,
               fh * 0.6, m, 'vn_okno', sill=(m, 0.85), head='cornice', mull=True)
    V.oriel(G, c, bw, y1 + 0.3, ye - fh, 1.3, m, 'vn_okno', m_roof=m, floors=max(1, nf - 1), round_=True)
    V.pilasters(G, [i * sp_ax for i in range(1, axes) if abs(i * sp_ax - c) > bw / 2 + 0.5], y1, ye - 1.0, 0.5, 0.2, m)
    V.cornice(G, L, ye, 1.0, 0.7, m)
    V.attic(G, L, ye, 1.6, m)
    if lod0:
        for s in (L * 0.25, L * 0.62):
            V.figure(G, (s, -0.4), ye + 1.6, 3.2, 'socha_tmava')
    # nárožní věž s rotundou a korunou (na konci u Na Příkopě = dolní konec)
    s_c = 0.0 if end_low == 0 else L
    G.part('palac_koruna_vez')
    c = (s_c, -3.6)
    r = 4.6
    seg = 12 if lod0 else 8
    y0 = ye - 2.0
    G.prism(kit.ngon(c, r, seg), y0, y0 + 7.5, m, top=False)
    if lod0:
        for i in range(seg):
            a0 = 2 * math.pi * (i + 0.25) / seg
            a1 = 2 * math.pi * (i + 0.75) / seg
            p0 = (c[0] + (r + 0.05) * math.cos(a0), c[1] + (r + 0.05) * math.sin(a0))
            p1 = (c[0] + (r + 0.05) * math.cos(a1), c[1] + (r + 0.05) * math.sin(a1))
            G.poly_away([(p0[0], y0 + 3.0, p0[1]), (p1[0], y0 + 3.0, p1[1]), (p1[0], y0 + 6.2, p1[1]),
                         (p0[0], y0 + 6.2, p0[1])], 'vn_okno', (c[0], y0 + 4, c[1]))
    kit.cornice(G, kit.ngon(c, r, seg), y0 + 7.9, 0.5, 0.4, m, steps=1)
    yd = kit.dome(G, c, r * 0.92, y0 + 7.9, h=2.8, m='plech_tmavy', seg=seg, rings=3 if lod0 else 2)
    # sochy nesoucí korunu (věnec postav kolem kopule rotundy)
    for i in range(6 if lod0 else 3):
        a = 2 * math.pi * (i + 0.5) / (6 if lod0 else 3)
        V.figure(G, (c[0] + r * 0.82 * math.cos(a), c[1] + r * 0.82 * math.sin(a)), y0 + 7.9, 3.0, 'socha_tmava')
    G.prism(kit.ngon(c, 1.6, seg), yd - 0.4, yd + 0.6, m, top=True)
    # koruna: obruč a hroty s perlami (zlacený kov, v noci svítí)
    yk = yd + 0.6
    G.lathe(c, [(1.9, yk), (2.1, yk + 1.0), (2.1, yk + 1.6), (1.9, yk + 1.6)], 'zlato', seg=seg, cap=False)
    if lod0:
        for i in range(8):
            a = 2 * math.pi * i / 8
            p = (c[0] + 2.0 * math.cos(a), c[1] + 2.0 * math.sin(a))
            G.pyramid(kit.ngon(p, 0.35, 4, 45 + math.degrees(a)), yk + 1.6, (p[0], yk + 3.1, p[1]), 'zlato')
            G.sphere((p[0], yk + 3.3, p[1]), 0.28, 'zlato', seg=6, rings=3)
    G.pyramid(kit.ngon(c, 0.9, 6), yk + 1.6, (c[0], yk + 3.8, c[1]), 'zlato')
    G.part('palac_koruna')
    return ybot


def st_evropa(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Grand Hotel Evropa (Bendelmayer, Dryák, 1903–05, dnes W Prague): žlutá secesní fasáda, střední osy s červenými
    arkýři, vysoký obloukový štít se zlaceným sousoším nymf, boční vikýře s červenými stříškami, zábradlí balkonů."""
    m = sp['m']
    sub = 10.0 if lod0 else None
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), m, sub)
    V.shopfront(G, L, yg, gf, m, axes, fascia=None)
    sp_ax = L / axes
    y1 = yg + gf
    V.band(G, L, y1 + 0.3, 0.4, 0.3, 'stuk')
    mid = axes // 2
    cm = (mid + 0.5) * sp_ax
    if lod0:      # balkon s tepaným zábradlím nad přízemím (fotka 02_evropa)
        V.balcony(G, 0.4, L - 0.4, y1 + 0.45, 1.1, 'stuk')
    # okna: šambrány, příčle, v posledním patře půlkruhová záhlaví
    V.win_rows(G, L, V.axes_ss(L, axes, skip=(mid,))[0], sp_ax * 0.46, y1 + 0.6 + fh * 0.25, nf, fh, fh * 0.6, m,
               sill='stuk', frame=(-1,), mull=True, arch_top=True)
    # prosklený červený arkýř ve střední ose přes tři patra (nad ním nápis a štít)
    V.glass_oriel(G, cm, sp_ax * 0.95, y1 + 0.6 + fh * 0.1, y1 + 0.6 + fh * 3.0, 1.1, 3, 'vn_evropa_cervena',
                  m_roof='vn_evropa_cervena')
    if lod0:     # tepané balkony po stranách (tři patra)
        for f in (1, 2, 3):
            yb = y1 + 0.6 + f * fh
            for s0, s1 in ((sp_ax * 0.55, sp_ax * 2.45), (L - sp_ax * 2.45, L - sp_ax * 0.55)):
                V.balcony(G, s0, s1, yb, 0.75, 'stuk')
        V.pilasters(G, [cm - sp_ax * 0.75, cm + sp_ax * 0.75], y1 + 0.6, ye, 0.45, 0.25, 'stuk')
        # štukové secesní pásy (zlatozelené) pod římsou
        G.poly([(0.3, ye - 1.1, 0.05), (L - 0.3, ye - 1.1, 0.05), (L - 0.3, ye - 0.7, 0.05), (0.3, ye - 0.7, 0.05)],
               'vn_mozaika')
    V.cornice(G, L, ye, 0.7, 0.6, 'stuk')
    # boční mansardy s červenými stříškami vikýřů
    yr = ye + 4.0
    for s0, s1 in ((0.0, cm - sp_ax * 1.5), (cm + sp_ax * 1.5, L)):
        with G.at(kit.Frame.make((s0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            V.mansard(G, s1 - s0, ye, 4.0, 7.0, 'vn_mansarda', k=0.5)
            if lod0:
                w = s1 - s0
                wall_box(G, w * 0.2, w * 0.8, ye + 2.6, ye + 2.9, -1.0, 1.0, 'vn_evropa_cervena')
                G.poly([(w * 0.25, ye + 0.5, -0.5), (w * 0.75, ye + 0.5, -0.5), (w * 0.75, ye + 2.5, -0.5),
                        (w * 0.25, ye + 2.5, -0.5)], 'vn_evropa_cervena')
                for k in range(3):
                    s = w * (0.32 + 0.18 * k)
                    G.poly([(s - 0.35, ye + 0.9, -0.45), (s + 0.35, ye + 0.9, -0.45), (s + 0.35, ye + 2.2, -0.45),
                            (s - 0.35, ye + 2.2, -0.45)], 'vn_okno')
    # střední obloukový štít (šířka 3 osy) s mozaikou „HOTEL“, zlaté sousoší nahoře
    w = sp_ax * 3.4
    top = ye + 8.0 if 'ridge' not in sp else yg + sp['ridge'] - 2.0
    pts = [(cm - w / 2, ye), (cm + w / 2, ye)]
    for k in range(9):
        a = math.pi * k / 8
        pts.append((cm + w / 2 * math.cos(a), ye + 2.0 + (top - ye - 2.0) * math.sin(a) ** 0.8))
    G.extrude_profile(pts, -6.0, 0.25, m, mside=m)
    if lod0:
        o = kit.arch_pts(w * 0.5, ye + 3.4, 'round', 1.0, n=6, y0=ye + 1.6, s0=cm)
        G.poly([(p[0], p[1], 0.27) for p in o], 'vn_mozaika')                    # mozaika ve štítu
        ob = kit.arch_pts(w * 0.5 + 0.5, ye + 3.4, 'round', 1.0, n=6, y0=ye + 1.6, s0=cm)
        kit._band(G, ob[2:], o[2:], 0.3, 'zlato', closed=False)
        for s in (cm - w * 0.32, cm + w * 0.32):
            V.win(G, s, ye + 0.9, 0.8, 1.6, 'vn_okno', None, sill=False)
        V.letters(G, cm - w * 0.48, cm + w * 0.48, ye + 0.15, 0.85, 17, 'zlato', d=0.3)   # GRAND HOTEL EVROPA
        for s in (cm - w / 2 - 0.3, cm + w / 2 + 0.3):
            G.pyramid(kit.ngon((s, 0.0), 0.35, 4, 45), ye, (s, ye + 2.2, 0.0), 'vn_zelena_secese')
    G.box((cm, top - 0.3, -0.4), (3.2, 0.9, 1.4), 'zlato')
    V.figure(G, (cm - 0.8, -0.4), top + 0.5, 3.2, 'zlato')
    V.figure(G, (cm + 0.8, -0.4), top + 0.5, 3.0, 'zlato')
    G.pyramid(kit.ngon((cm, -0.4), 0.5, 4, 45), top + 0.6, (cm, top + 4.0, -0.4), 'zlato')
    return ybot


def st_meran(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Hotel Meran (č. 27): úzká secesní fasáda, nahoře zaoblený štít s nápisem a mozaikou."""
    m = sp['m']
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), m, 10.0 if lod0 else None)
    V.shopfront(G, L, yg, gf, m, axes, fascia=None)
    sp_ax = L / axes
    y1 = yg + gf
    V.win_rows(G, L, V.axes_ss(L, axes)[0], sp_ax * 0.45, y1 + 0.6 + fh * 0.25, nf, fh, fh * 0.6, m, 'vn_okno', sill='stuk',
               frame=(-1,), mull=True, arch_top=True)
    for f in (1, 3):
        V.balcony(G, L * 0.15, L * 0.85, y1 + 0.6 + f * fh, 0.7, 'stuk')
    V.cornice(G, L, ye, 0.6, 0.5, 'stuk')
    pts = [(0.3, ye), (L - 0.3, ye)] + [(L / 2 + (L / 2 - 0.3) * math.cos(math.pi * k / 6),
                                         ye + 3.0 * math.sin(math.pi * k / 6)) for k in range(7)]
    G.extrude_profile(pts, -5.0, 0.2, m)
    if lod0:
        o = kit.arch_pts(L * 0.5, ye + 0.9, 'round', 1.0, n=5, y0=ye + 0.2, s0=L / 2)
        G.poly([(p[0], p[1], 0.22) for p in o], 'vn_zelena_secese')
    return ybot


def st_wiehl(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Wiehlův dům (Antonín Wiehl, 1896): novorenesance, malovaná fasáda (Mikoláš Aleš), bosované přízemí s výlohami,
    mezanin se třemi velkými půlkruhovými okny, nárožní arkýř, valbová tašková střecha s vikýři, štít s věžičkou."""
    m = sp['m']
    sub = 10.0 if lod0 else None
    y_mez = yg + 4.0                      # přízemí s výlohami, nad ním mezanin se třemi oblouky
    y1 = yg + gf                          # horní hrana mezaninu
    G.quad((0, ybot, 0), (L, ybot, 0), (L, y1, 0), (0, y1, 0), 'vn_wiehl_bosaz', sub)
    G.quad((0, y1, 0), (L, y1, 0), (L, ye, 0), (0, ye, 0), m, sub)
    V.shopfront(G, L, yg, 4.0, m, 5, fascia='vn_vyloha')
    if lod0:
        for k in range(3):
            c = L * (0.3 + 0.2 * k)
            o = kit.arch_pts(3.4, y1 - 0.4 - 1.7, 'round', 1.0, n=6, y0=y_mez + 0.5, s0=c)
            G.poly([(p[0], p[1], 0.06) for p in o], 'vn_okno')
            ob = kit.arch_pts(3.9, y1 - 0.4 - 1.7, 'round', 1.0, n=6, y0=y_mez + 0.5, s0=c)
            kit._band(G, ob[1:] + ob[:1], o[1:] + o[:1], 0.12, 'stuk', closed=False)
        wall_box(G, L * 0.15, L * 0.75, y_mez + 0.2, y_mez + 0.5, 0.0, 0.9, 'stuk')
        G.poly([(L * 0.15, y_mez + 0.5, 0.88), (L * 0.75, y_mez + 0.5, 0.88), (L * 0.75, y_mez + 1.3, 0.88),
                (L * 0.15, y_mez + 1.3, 0.88)], 'vn_fasie')
        for s in (0.3, L - 0.3):        # bosované lizény na nárožích
            wall_box(G, s - 0.5, s + 0.5, y1, ye, 0.0, 0.2, 'vn_wiehl_bosaz', bottom=False)
    V.band(G, L, y1 + 0.3, 0.5, 0.35, 'vn_wiehl_bosaz')
    sp_ax = (L - 2.0) / axes
    ss = [1.0 + (i + 0.5) * sp_ax for i in range(axes - 2)]
    V.win_rows(G, L, ss, sp_ax * 0.5, y1 + 0.8 + fh * 0.2, nf, fh, fh * 0.58, m, sill='vn_wiehl_bosaz', frame=(-1,),
               head='cornice', mull=True)
    if lod0:     # malovaná fasáda (Mikoláš Aleš) jako barevná pole mezi okny a vlys pod římsou
        cols = ('vn_malba_hneda', 'vn_malba_zelena', 'vn_malba_zluta')
        ww = sp_ax * 0.5
        for f in range(nf):
            ya = y1 + 0.8 + f * fh + fh * 0.2 - 0.1
            yb = ya + fh * 0.58 + 0.2
            for i in range(len(ss) + 1):
                a = (ss[i - 1] + ww / 2 + 0.2) if i > 0 else 1.2
                b = (ss[i] - ww / 2 - 0.2) if i < len(ss) else min(L - 1.0, 1.0 + (axes - 1.0) * sp_ax - sp_ax * 0.85 - 0.2)
                if b - a > 0.4:
                    G.poly([(a, ya, 0.02), (b, ya, 0.02), (b, yb, 0.02), (a, yb, 0.02)], cols[(i + f) % 3])
            yp = yb + 0.15        # pole pod okny vyššího patra (parapetní pás malby)
            if f < nf - 1:
                G.poly([(1.2, yp, 0.02), (L - 1.2, yp, 0.02), (L - 1.2, yp + fh * 0.18, 0.02), (1.2, yp + fh * 0.18, 0.02)],
                       cols[(f + 1) % 3])
        G.poly([(0.9, ye - 2.0, 0.03), (L - 0.9, ye - 2.0, 0.03), (L - 0.9, ye - 0.9, 0.03), (0.9, ye - 0.9, 0.03)],
               'vn_malba_hneda')
        for k in range(int((L - 2) / 1.6)):
            sx = 1.3 + k * 1.6
            G.poly([(sx, ye - 1.85, 0.05), (sx + 0.9, ye - 1.85, 0.05), (sx + 0.9, ye - 1.05, 0.05), (sx, ye - 1.05, 0.05)],
                   'vn_malba_zluta')
    # arkýř u nároží s Vodičkovou (dvě patra) s balkonem
    so = 1.0 + (axes - 1.0) * sp_ax
    V.oriel(G, so, sp_ax * 1.6, y1 + 0.5, y1 + 0.5 + fh * 2.0, 1.1, 'vn_wiehl_bosaz', 'vn_okno', m_roof='tasky', floors=2)
    if lod0:
        G.pyramid(kit.rect(so - sp_ax * 0.85, -0.1, so + sp_ax * 0.85, 1.2), y1 + 0.5 + fh * 2.0,
                  (so, y1 + 2.2 + fh * 2.0, 0.5), 'tasky')
    V.cornice(G, L, ye, 0.8, 0.7, 'vn_wiehl_bosaz')
    # valbová tašková střecha, štít s věžičkou uprostřed, dva vikýře s měděnými stříškami
    V.mansard(G, L, ye, 6.5, 8.0, 'tasky', k=0.35)
    c = L / 2
    pts = [(c - 3.2, ye), (c + 3.2, ye), (c + 3.2, ye + 2.6), (c + 2.0, ye + 3.6), (c + 2.0, ye + 5.0), (c, ye + 5.8),
           (c - 2.0, ye + 5.0), (c - 2.0, ye + 3.6), (c - 3.2, ye + 2.6)]
    G.extrude_profile(pts, -5.0, 0.2, 'vn_wiehl_bosaz')
    if lod0:
        V.win(G, c, ye + 1.0, 1.4, 1.6, 'vn_okno', 'stuk', sill=False)
        V.win(G, c, ye + 3.6, 0.8, 1.1, 'vn_okno', None, sill=False)
        for s in (L * 0.18, L * 0.82):
            with G.at(kit.Frame.make((0, 0, 0.3 - 0.35 * 0.5), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                kit.lucarne(G, s, ye + 0.5, 1.6, 2.0, 0.9, 1.6, m_roof='vn_med_patina', m_front='vn_wiehl_bosaz', m_win='vn_okno')
    # věžička s lucernou a cibulkou nad štítem
    G.part('wiehluv_dum_vezicka')
    cc = (c, -2.5)
    sg = 8 if lod0 else 5
    G.prism(kit.ngon(cc, 1.6, sg, 22.5), ye + 4.0, ye + 7.8, 'vn_wiehl_bosaz', top=False)
    G.prism(kit.ngon(cc, 1.25, sg, 22.5), ye + 7.8, ye + 10.2, ('cerna', 1.0), top=False)
    kit.onion(G, cc, 1.45, ye + 10.2, 3.4, m='bridlice', seg=8 if lod0 else 5, ball=0.25 if lod0 else 0)
    G.part('wiehluv_dum')
    return ybot


def st_melantrich(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Melantrich (Palác Hvězda, Matěj Blecha 1913): krémový kámen, dva polokruhové nárožní rizality, balkon ve
    druhém patře (projev Václava Havla 1989), atlanti, tmavá mansarda s oválnými okny a měděná střecha."""
    m = sp['m']
    sub = 10.0 if lod0 else None
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), m, sub)
    V.shopfront(G, L, yg, gf, m, 8, fascia='vn_fasie', pier=0.6)
    y1 = yg + gf
    V.band(G, L, y1 + 0.3, 0.5, 0.35, m)
    sp_ax = L / axes
    bays = (L * 0.2, L * 0.8)
    ss = [(i + 0.5) * sp_ax for i in range(axes) if not any(abs((i + 0.5) * sp_ax - b) < L * 0.09 for b in bays)]
    V.win_rows(G, L, ss, sp_ax * 0.5, y1 + 0.6 + fh * 0.22, nf, fh, fh * 0.6, m, sill=(m, 0.9), mull=True, frame=(0,),
               head='cornice')
    for b in bays:
        V.oriel(G, b, L * 0.17, y1 + 0.4, ye - 1.0, 1.4, m, 'vn_okno', floors=nf, round_=True)
    if lod0:     # balkon
        yb = y1 + 0.6 + fh * 1.0
        wall_box(G, L * 0.33, L * 0.67, yb - 0.3, yb, 0.0, 1.2, m)
        wall_box(G, L * 0.33, L * 0.67, yb, yb + 1.0, 1.1, 1.2, 'ram', bottom=False)
        for s in (L * 0.4, L * 0.47, L * 0.54, L * 0.61):
            V.figure(G, (s, 0.25), y1 + 0.6, yb - y1 - 1.0, 'kamen_svetly')
    V.cornice(G, L, ye, 0.7, 0.6, m)
    V.mansard(G, L, ye, 5.5, 9.0, ('vn_mansarda', 0.8), k=0.15)
    if lod0:
        for i in range(9):
            s = L * (0.1 + 0.1 * i)
            for yy in (1.2, 3.6):     # dvě řady oválných oken
                G.poly([(s - 0.5, ye + yy, 0.3 - 0.15 * yy + 0.04), (s + 0.5, ye + yy, 0.3 - 0.15 * yy + 0.04),
                        (s + 0.5, ye + yy + 0.9, 0.3 - 0.15 * (yy + 0.9) + 0.04),
                        (s - 0.5, ye + yy + 0.9, 0.3 - 0.15 * (yy + 0.9) + 0.04)], 'vn_sklo_svetle')
    with G.at(kit.Frame.make((0, 0, -0.825))):
        V.mansard(G, L, ye + 5.5, 2.4, 7.0, 'vn_med_patina', k=1.2)
    return ybot


def st_peterka(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Peterkův dům (Jan Kotěra, 1899–1900): secese, bílá omítka, dvě patra velkých obloukových výloh se zelenými
    rámy mezi kamennými pilíři, štukový dekor, horní patra po čtyřech osách, mansarda."""
    m = sp['m']
    sub = 10.0 if lod0 else None
    y1 = yg + gf
    G.quad((0, ybot, 0), (L, ybot, 0), (L, yg + 4.0, 0), (0, yg + 4.0, 0), 'kamen', sub)
    G.quad((0, yg + 4.0, 0), (L, yg + 4.0, 0), (L, ye, 0), (0, ye, 0), m, sub)
    V.shopfront(G, L, yg, 4.0, m, 3, fascia=None, pier=1.2)
    for k, c in enumerate((L * 0.3, L * 0.7)):
        o = kit.arch_pts(L * 0.3, y1 - L * 0.15, 'round', 1.0, n=6 if lod0 else 3, y0=yg + 4.2, s0=c)
        G.poly([(p[0], p[1], 0.06) for p in o], 'vn_okno')
        if lod0:
            ob = kit.arch_pts(L * 0.3 + 0.5, y1 - L * 0.15, 'round', 1.0, n=6, y0=yg + 4.2, s0=c)
            kit._band(G, ob[1:] + ob[:1], o[1:] + o[:1], 0.15, 'vn_zelena_secese', closed=False)
    if lod0:
        for s in (0.5, L / 2, L - 0.5):
            wall_box(G, s - 0.55, s + 0.55, ybot, y1, 0.0, 0.35, 'kamen', bottom=False)
    sp_ax = L / axes
    V.win_rows(G, L, V.axes_ss(L, axes)[0], sp_ax * 0.5, y1 + 0.5 + fh * 0.22, nf, fh, fh * 0.6, m, 'vn_okno',
               sill='vn_zelena_secese', frame=(-1,), mull=True, arch_top=True)
    if lod0:     # štukový secesní dekor (zlatá a zelená) pod římsou
        G.poly([(L * 0.15, ye - 2.2, 0.08), (L * 0.85, ye - 2.2, 0.08), (L * 0.85, ye - 1.2, 0.08), (L * 0.15, ye - 1.2, 0.08)],
               'g_dekor' if 'g_dekor' in kit.MATS else 'zlato')
    V.cornice(G, L, ye, 0.6, 0.6, 'stuk')
    V.mansard(G, L, ye, 4.0, 7.0, 'vn_mansarda', k=0.45, dormers=2, m_dormer='omitka_bila')
    return ybot


def st_bata(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Obchodní dům Baťa (Ludvík Kysela, 1929): bílé parapetní pásy a pásová okna přes celou šířku, výlohy v přízemí,
    ustupující horní patro a světelný nápis Baťa."""
    y1 = yg + gf
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), 'vn_bila', 10.0 if lod0 else None)
    G.poly([(0.3, yg + 0.2, 0.06), (L - 0.3, yg + 0.2, 0.06), (L - 0.3, y1 - 0.5, 0.06), (0.3, y1 - 0.5, 0.06)], 'vn_vyloha')
    fh2 = (ye - y1 - 3.2) / nf
    for f in range(nf):
        yb = y1 + f * fh2 + fh2 * 0.3
        G.poly([(0.4, yb, 0.08), (L - 0.4, yb, 0.08), (L - 0.4, yb + fh2 * 0.62, 0.08), (0.4, yb + fh2 * 0.62, 0.08)],
               'vn_sklo_svetle')
        if lod0:
            for i in range(1, axes):
                s = L * i / axes
                G.poly([(s - 0.05, yb, 0.12), (s + 0.05, yb, 0.12), (s + 0.05, yb + fh2 * 0.62, 0.12),
                        (s - 0.05, yb + fh2 * 0.62, 0.12)], 'ocel_svetla')
    yt = y1 + nf * fh2
    G.poly([(0.4, yt + 0.4, -0.8), (L - 0.4, yt + 0.4, -0.8), (L - 0.4, ye - 0.3, -0.8), (0.4, ye - 0.3, -0.8)], 'vn_sklo_tmave')
    V.attic(G, L, ye, 0.6, 'vn_bila')
    if lod0:     # nápis Baťa na střeše (červený)
        G.poly([(L * 0.2, ye + 0.8, -1.0), (L * 0.8, ye + 0.8, -1.0), (L * 0.8, ye + 3.0, -1.0), (L * 0.2, ye + 3.0, -1.0)],
               'vn_evropa_cervena')
    return ybot


def st_glasslike(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low, m_glass, fins=None, top_band=None):
    y1 = yg + gf
    G.quad((0, ybot, 0), (L, ybot, 0), (L, y1, 0), (0, y1, 0), 'vn_kamen_sedy', None)
    G.poly([(0.3, yg + 0.2, 0.06), (L - 0.3, yg + 0.2, 0.06), (L - 0.3, y1 - 0.4, 0.06), (0.3, y1 - 0.4, 0.06)], 'vn_vyloha')
    kit.glass_facade(G, L, y1, ye, m_glass=m_glass, m_mullion='ocel', bay=L / max(2, axes), floor=fh, depth=0.12)
    if fins and lod0:
        n = int(L / 1.6)
        for i in range(1, n):
            s = L * i / n
            ph = math.sin(i * 0.9) * 0.6
            G.poly([(s - 0.3 + ph, y1, 0.35), (s + 0.3 + ph, y1, 0.35), (s + 0.3 - ph, ye, 0.35),
                    (s - 0.3 - ph, ye, 0.35)], fins)
    if top_band:
        G.poly([(0, ye - 3.2, 0.15), (L, ye - 3.2, 0.15), (L, ye, 0.15), (0, ye, 0.15)], top_band)
    V.attic(G, L, ye, 0.5, 'ocel')
    return ybot


def st_euro(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Palác Euro (č. 2, 2002): tmavá skleněná fasáda s vodorovnými pásy, nahoře hnědý pás svislých lamel."""
    return st_glasslike(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low, 'vn_sklo_tmave', top_band='vn_fenix_tmavy')


def st_julis(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Hotel Juliš (Pavel Janák, 1926–33): úzká funkcionalistická sklená fasáda s modrými rámy, ustupující horní patra."""
    return st_glasslike(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low, 'vn_sklo_svetle')


def st_flow(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """The Flow Building (č. 47, 2019): sklo za bílými vlnitými lamelami."""
    return st_glasslike(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low, 'vn_sklo_svetle', fins='vn_bila')


def st_ckd(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Budova ČKD na Můstku (Alena Šrámková 1983): šedý kamenný rastr, prosklené nároží k Na Můstku, na střeše
    prosklená nástavba s velkými hodinami."""
    m = sp['m']
    y1 = yg + gf
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), m, 10.0 if lod0 else None)
    G.poly([(0.3, yg + 0.2, 0.06), (L - 0.3, yg + 0.2, 0.06), (L - 0.3, y1 - 0.3, 0.06), (0.3, y1 - 0.3, 0.06)], 'vn_vyloha')
    sp_ax = L / axes
    V.grid(G, L, V.axes_ss(L, axes)[0], sp_ax * 0.7, y1 + 0.3 + fh * 0.15, nf, fh, fh * 0.7, m, 'vn_okno', sill=None, mull=True)
    # prosklené nároží (konec u Na Můstku = konec s vyšším t, tj. s = L nebo 0 podle orientace)
    s_c = L if end_low == 0 else 0.0
    G.part('ckd_narozi')
    a = s_c - 4.0 if s_c > 0 else 0.0
    G.box((a + 2.0, ybot, 0.6), (4.0, ye - ybot + 0.6, 1.4), 'vn_sklo_svetle')
    G.part('ckd_hodiny')
    c = L * 0.6
    G.box((c, ye + 1.6, -3.0), (L * 0.45, 3.2, 5.0), 'vn_sklo_svetle')
    o = [(c + 3.2 * math.cos(math.pi * k / 8), ye + 3.2 + 3.2 * math.sin(math.pi * k / 8)) for k in range(9)]
    G.extrude_profile([(c - 3.2, ye + 3.2), (c + 3.2, ye + 3.2)] + o[1:-1], -1.0, -0.4, 'vn_sklo_tmave')
    if lod0:
        kit.dial(G, c, ye + 4.6, 1.5, m_face='omitka_bila', m_ring='ram', m_hand='cerna', marks=4)
    G.part('ckd')
    V.attic(G, L, ye, 0.5, m)
    return ybot


def st_generali(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Palác Assicurazioni Generali (č. 19, Friedrich Ohmann 1896): lososová neobarokní fasáda, střední rizalit se
    sloupy přes dvě patra, balkon, bohaté šambrány, atika se sochami a střední štít se sousoším, mansarda."""
    m = sp['m']
    tr = sp.get('trim', 'piskovec')
    sub = 10.0 if lod0 else None
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), m, sub)
    V.shopfront(G, L, yg, gf, m, axes, fascia=None)
    y1 = yg + gf
    V.band(G, L, y1 + 0.4, 0.6, 0.4, tr)
    sp_ax = L / axes
    c = L / 2
    ss, _ = V.axes_ss(L, axes)
    out = [x for x in ss if abs(x - c) > sp_ax * 1.6]
    mid = [x for x in ss if abs(x - c) <= sp_ax * 1.6]
    V.win_rows(G, L, out, sp_ax * 0.45, y1 + 0.7 + fh * 0.2, nf, fh, fh * 0.6, m, 'vn_okno', sill=tr, frame=(-1,),
               head='alt', mull=True, bands=tr)
    if lod0:
        wall_box(G, c - sp_ax * 1.6, c + sp_ax * 1.6, y1 + 0.3, ye, 0.0, 0.5, m, bottom=False)
        with G.at(kit.Frame.make((0, 0, 0.5))):     # okna rizalitu na jeho líci
            V.win_rows(G, L, mid, sp_ax * 0.5, y1 + 0.7 + fh * 0.2, nf, fh, fh * 0.6, m, 'vn_okno', sill=tr, frame=(-1,),
                       mull=True, arch_top=True)
        for s in (c - sp_ax * 1.45, c - sp_ax * 1.15, c + sp_ax * 1.15, c + sp_ax * 1.45):
            kit.column(G, (s, 0.9), 0.35, y1 + 0.7 + fh, y1 + 0.7 + fh * 3.0, m=tr, seg=8)
        wall_box(G, c - sp_ax * 1.9, c + sp_ax * 1.9, y1 + 0.6, y1 + 0.95, 0.0, 1.4, tr)
        G.poly([(c - sp_ax * 1.9, y1 + 0.95, 1.38), (c + sp_ax * 1.9, y1 + 0.95, 1.38), (c + sp_ax * 1.9, y1 + 1.85, 1.38),
                (c - sp_ax * 1.9, y1 + 1.85, 1.38)], ('zlato', 0.8))        # zlacené zábradlí balkonu
    V.cornice(G, L, ye, 0.9, 0.8, tr)
    V.mansard(G, L, ye, 4.5, 8.0, 'vn_mansarda', k=0.35, dormers=4 if lod0 else 0, m_dormer=m)
    # střední štít se sousoším
    w = sp_ax * 3.2
    pts = [(c - w / 2, ye), (c + w / 2, ye), (c + w / 2, ye + 3.0)] + \
          [(c + w * 0.36 * math.cos(math.pi * k / 6), ye + 3.0 + 1.6 * math.sin(math.pi * k / 6)) for k in range(7)] + \
          [(c - w / 2, ye + 3.0)]
    G.extrude_profile(pts, -2.0, 0.5, m, mside=tr)
    if lod0:
        for s in (c - 1.6, c, c + 1.6):
            V.figure(G, (s, 0.9), ye + 2.4, 2.8, 'socha')
        for s in (0.8, L - 0.8):
            G.sphere((s, ye + 1.2, 0.3), 0.6, tr, seg=6, rings=3)
    return ybot


def st_jalta(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Hotel Jalta (Antonín Tenzer, 1958): travertin, okna se šambránami, předsazené lodžie s kamennou mříží
    (vlevo 4, vpravo 6 pater), dlouhý balkon se sochami nad vstupem, výrazná korunní římsa s nápisem HOTEL."""
    m = sp['m']
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), m, 10.0 if lod0 else None)
    V.shopfront(G, L, yg, gf, m, 6, fascia='vn_fasie', pier=0.8)
    y1 = yg + gf
    sp_ax = L / axes
    V.win_rows(G, L, V.axes_ss(L, axes)[0], sp_ax * 0.5, y1 + 0.8 + fh * 0.2, nf, fh, fh * 0.6, m, 'vn_okno',
               sill='kamen_svetly', frame=(-1,), mull=True)
    # lodžie
    for (s0, s1, f0, f1) in ((sp_ax * 1.0, sp_ax * 3.0, 1, 5), (L - sp_ax * 3.0, L - sp_ax * 1.0, 1, 6)):
        for f in range(f0, f1 + 1):
            yb = y1 + 0.8 + f * fh
            wall_box(G, s0, s1, yb - 0.1, yb + 1.1, 0.0, 1.2, 'kamen_svetly', ends=lod0, bottom=lod0)
    if lod0:     # balkon se sochami nad vstupem
        wall_box(G, L * 0.25, L * 0.85, y1 + 0.3, y1 + 1.5, 0.0, 1.5, 'kamen_svetly')
        for s in (L * 0.32, L * 0.45, L * 0.62, L * 0.78):
            V.figure(G, (s, 0.3), y1 + 1.5, 2.6, 'kamen_svetly')
    V.cornice(G, L, ye, 1.4, 1.3, 'kamen_svetly')
    G.poly([(0.2, ye, -0.6), (L - 0.2, ye, -0.6), (L - 0.2, ye + 2.2, -0.6), (0.2, ye + 2.2, -0.6)], m)
    V.attic(G, L, ye + 2.2, 0.4, m)
    return ybot


def st_fenix(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Palác Fénix (Ernst Mühlstein, Victor Fürth, 1929): světlý kamenný obklad, tmavé svislé pilíře mezi
    trojdílnými okny, vodorovné parapetní pásy, červenohnědý parter s podloubím, ustupující cihlové horní patro."""
    m = sp['m']
    y1 = yg + gf
    G.quad((0, ybot, 0), (L, ybot, 0), (L, y1, 0), (0, y1, 0), 'vn_fenix_tmavy', None)
    V.shopfront(G, L, yg, gf, 'vn_fenix_tmavy', 10, fascia=None, pier=0.6)
    yt = ye - 3.2
    G.quad((0, y1, 0), (L, y1, 0), (L, yt, 0), (0, yt, 0), m, 10.0 if lod0 else None)
    fh2 = (yt - y1) / (nf - 1)
    sp_ax = L / axes
    V.win_rows(G, L, V.axes_ss(L, axes)[0], sp_ax * 0.7, y1 + fh2 * 0.3, nf - 1, fh2, fh2 * 0.55, m, 'vn_okno', sill=None,
               mull=True)
    if lod0:
        for i in range(0, axes + 1, 2):
            s = i * sp_ax
            G.poly([(s - 0.3, y1, 0.12), (s + 0.3, y1, 0.12), (s + 0.3, yt, 0.12), (s - 0.3, yt, 0.12)], 'vn_fenix_tmavy')
    V.band(G, L, y1 + 0.2, 0.5, 0.5, 'vn_fenix_tmavy')
    G.quad((0, yt, -1.2), (L, yt, -1.2), (L, ye, -1.2), (0, ye, -1.2), 'cihla', None)
    G.poly([(0, yt, 0.0), (L, yt, 0.0), (L, yt, -1.2), (0, yt, -1.2)], m)
    for i in range(axes):
        V.win(G, (i + 0.5) * sp_ax, yt + 0.8, sp_ax * 0.6, 1.6, 'vn_okno', None, sill=False) if lod0 else None
    V.attic(G, L, yt, 1.0, 'ram')
    return ybot


def st_dummody(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    """Dům módy (Josef Kittrich, Josef Hrubý, 1956): šedý kámen, velká okna v rastru, reliéf u vstupu, ustupující
    horní patro s plochou střechou."""
    m = sp['m']
    y1 = yg + gf
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), m, 10.0 if lod0 else None)
    V.shopfront(G, L, yg, gf, m, 5, fascia='vn_evropa_cervena', pier=0.7)
    sp_ax = L / axes
    V.grid(G, L, V.axes_ss(L, axes)[0], sp_ax * 0.72, y1 + 0.5 + fh * 0.15, nf - 1, fh, fh * 0.68, m, 'vn_okno', sill=None, mull=True)
    if lod0:
        G.poly([(L * 0.08, y1 + 0.3, 0.1), (L * 0.3, y1 + 0.3, 0.1), (L * 0.3, y1 + 3.2, 0.1), (L * 0.08, y1 + 3.2, 0.1)],
               'socha')
    V.cornice(G, L, ye - fh + 0.3, 0.5, 0.4, m)
    G.poly([(0, ye - fh + 0.3, -1.5), (L, ye - fh + 0.3, -1.5), (L, ye, -1.5), (0, ye, -1.5)], 'omitka_bila')
    G.poly([(0, ye - fh + 0.3, 0.0), (L, ye - fh + 0.3, 0.0), (L, ye - fh + 0.3, -1.5), (0, ye - fh + 0.3, -1.5)], m)
    for i in range(axes):
        if lod0:
            V.win(G, (i + 0.5) * sp_ax, ye - fh + 1.0, sp_ax * 0.7, fh * 0.55, 'vn_sklo_svetle', None, sill=False)
    V.attic(G, L, ye, 0.5, 'omitka_bila')
    return ybot


def st_kiosk(G, L, yg, ybot, ye, gf, nf, fh, axes, sp, lod0, end_low):
    G.quad((0, ybot, 0), (L, ybot, 0), (L, ye, 0), (0, ye, 0), 'vn_sklo_svetle', None)
    return ybot


STYLES = {'koruna': st_koruna, 'evropa': st_evropa, 'meran': st_meran, 'wiehl': st_wiehl, 'melantrich': st_melantrich,
          'peterka': st_peterka, 'bata': st_bata, 'euro': st_euro, 'julis': st_julis, 'flow': st_flow, 'ckd': st_ckd,
          'generali': st_generali, 'jalta': st_jalta, 'fenix': st_fenix, 'dummody': st_dummody, 'kiosk': st_kiosk}


# ------------------------------------------------------------------------------------------------ jedna budova
def side_windows(G, L, yg, ye, m, trim, lod0):
    """Boční fasáda do ulice (nároží): řídší okna po patrech."""
    if not lod0 or L < 5.0:
        return
    nf = max(1, int((ye - yg - 5.0) / 3.5))
    fh = (ye - yg - 5.0) / nf
    n = max(1, int(L / 4.0))
    sp = L / n
    V.win_rows(G, L, V.axes_ss(L, n)[0], 1.2, yg + 5.4 + fh * 0.25, nf, fh, fh * 0.55, m, sill=(m, 0.9))


def back_rows(G, L, yg, ye, m):
    """Zadní a dvorní stěna: okna jako tmavší pásy po patrech (jeden obdélník na patro, levné), jen lod0."""
    key, f = (m if isinstance(m, tuple) else (m, 1.0))
    mw = (key, f * 0.68)
    y = yg + 4.6
    s0, s1 = 1.0, L - 1.0
    while y + 1.5 < ye - 0.8:
        G.poly([(s0, y, 0.04), (s1, y, 0.04), (s1, y + 1.5, 0.04), (s0, y + 1.5, 0.04)], mw)
        y += 3.3


def merge_fronts(raw, idx):
    """Hrany průčelí (indexy v prstenci RÚIAN) -> (hrany ke skrytí, průčelí jako přímé úseky): sousední téměř
    přímé hrany (mezery do 2,5 m, odchylka od tětivy do 1,2 m) se slijí do jednoho úseku, aby se klíčové prvky
    (věž, štít, sochy) kreslily jen jednou a fasáda neměla zlomy po metrových kouscích obrysu."""
    n = len(raw)
    P = [tuple(map(float, p)) for p in raw]
    idx = sorted(set(idx))
    hide, chains = [], []
    used = set()
    for i0 in idx:
        if i0 in used:
            continue
        chain = [i0]
        used.add(i0)
        while True:
            last = chain[-1]
            ext = None
            gap = 0.0
            for d in range(1, 5):
                j = (last + d) % n
                if j in idx and j not in used:
                    ext = (j, [(last + q) % n for q in range(1, d)])
                    break
                gap += math.dist(P[j], P[(j + 1) % n])
                if gap > 2.5:
                    break
            if not ext:
                break
            j, between = ext
            pts = [P[chain[0]]] + [P[(q + 1) % n] for q in chain + between + [j]]
            a, c = pts[0], pts[-1]
            L = math.dist(a, c) or 1.0
            dev = max(abs((p[0] - a[0]) * (c[1] - a[1]) - (p[1] - a[1]) * (c[0] - a[0])) / L for p in pts)
            if dev > 1.2:
                break
            chain += between + [j]
            used.add(j)
        hide += chain
        chains.append((P[chain[0]], P[(chain[-1] + 1) % n]))
    return [(P[i], P[(i + 1) % n]) for i in hide], chains


def building(G, b, C):
    lod0 = G.lod == 0
    sp = dict(SPEC.get(b['kod'], {}), kod=b['kod'])
    if not lod0 and sp.get('style') == 'kiosk':
        return
    name = sp.get('name', 'dum_%d' % b['kod'])
    G.part(name)
    rings = [_ring(r) for r in b['rings']]
    if not lod0:       # lod1: zjednodušený obrys (stěny a střecha), drobné dvory pryč
        rings = [kit.simplify_ring(rings[0], 1.0)] + [kit.simplify_ring(h, 1.0) for h in rings[1:] if abs(kit.area2(h)) > 60]
    outer = rings[0]
    raw = b['rings'][0]
    ye = C.top[b['kod']]
    yr = C.ridge_abs(b, sp)
    m = sp.get('m', 'omitka')
    trim = sp.get('trim', 'stuk')
    kiosk = sp.get('style') == 'kiosk'
    if kiosk:
        ye = b['terrain_max'] + sp['eave']
    roof = sp.get('roof')
    if roof is None:
        roof = ('mansard', min(5.0, yr - ye), 'vn_mansarda') if yr - ye > 2.0 else ('flat',)
    # hrany průčelí (indexy v původním prstenci) -> body
    fronts, chains = merge_fronts(raw, b['front_edges'])

    def is_front(a, c):
        """Hrana obrysu leží na průčelí (kreslí ji fasáda): rovnoběžná s úsekem průčelí a do 0,8 m od něj."""
        L = math.dist(a, c) or 1.0
        m_ = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
        for fa, fc in chains:
            Lf = math.dist(fa, fc) or 1.0
            cos = abs((c[0] - a[0]) * (fc[0] - fa[0]) + (c[1] - a[1]) * (fc[1] - fa[1])) / (L * Lf)
            if cos < 0.95:
                continue
            u = ((m_[0] - fa[0]) * (fc[0] - fa[0]) + (m_[1] - fa[1]) * (fc[1] - fa[1])) / (Lf * Lf)
            dd = abs((m_[0] - fa[0]) * (fc[1] - fa[1]) - (m_[1] - fa[1]) * (fc[0] - fa[0])) / Lf
            if -0.02 <= u <= 1.02 and dd < 0.8:
                return True
        return False
    ybot_all = b['terrain_min'] - 0.8
    # --- obvodové a dvorní stěny (průčelí kreslí fasáda)
    for ri, ring in enumerate(rings):
        n = len(ring)
        for i in range(n):
            a, c = ring[i], ring[(i + 1) % n]
            L = math.hypot(c[0] - a[0], c[1] - a[1])
            if L < 0.3:
                continue
            if ri == 0 and is_front(a, c) and not kiosk:
                continue
            ins, out = _edge_inside(ring if ri == 0 else outer, a, c) if ri == 0 else (None, None)
            if ri == 0:
                nb = C.neighbour(out, b['kod'])
                y0 = ybot_all if nb is None else max(ybot_all, nb - 0.3)
                if y0 >= ye - 0.2:
                    continue       # celá stěna schovaná za vyšším sousedem
                insp = ins
            else:
                y0 = ybot_all
                m_ = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
                insp = None
            ha, hc = SQ.hxz(*a), SQ.hxz(*c)
            # zadní trakty a dvory v barvě fasády (dvůr o odstín tmavší), ne šedé krabice
            wm = m if ri == 0 else ((m, 0.9) if isinstance(m, str) else m)
            if ri == 0:
                with G.wall(a, c, 0.0, inside=insp):
                    G.quad((0, y0, 0), (L, y0, 0), (L, ye, 0), (0, ye, 0), wm, None)
                    near = abs(SQ.st(((a[0] + c[0]) / 2, (a[1] + c[1]) / 2))[1]) < 70
                    if nb is None and near and not kiosk and L >= 5.0:
                        side_windows(G, L, min(ha, hc), ye, wm, trim, lod0)
                    elif not kiosk and lod0 and L >= 6.0:
                        back_rows(G, L, max(y0, min(ha, hc)), ye, wm)
            else:      # dvůr: normála do dvora (dovnitř díry)
                cx = sum(p[0] for p in ring) / n
                cz = sum(p[1] for p in ring) / n
                e = (c[0] - a[0], c[1] - a[1])
                nn = (-e[1] / L, e[0] / L)
                pm = ((a[0] + c[0]) / 2 + nn[0] * 0.5, (a[1] + c[1]) / 2 + nn[1] * 0.5)
                insp = pm if not V.pip(pm, ring) else ((a[0] + c[0]) / 2 - nn[0] * 0.5, (a[1] + c[1]) / 2 - nn[1] * 0.5)
                with G.wall(a, c, 0.0, inside=insp):
                    G.quad((0, y0, 0), (L, y0, 0), (L, ye, 0), (0, ye, 0), wm, None)
                    if lod0 and L >= 6.0:
                        back_rows(G, L, min(SQ.hxz(*a), SQ.hxz(*c)), ye, wm)
    # --- střecha
    # krytina zbytku půdorysu (plochá plocha ve výšce okapu): historické domy převážně pálené tašky, část plech,
    # poválečné a moderní lepenka / beton (při pohledu ze strategické kamery čte jako střešní krajina)
    hsh = (b['kod'] * 2654435761 % 1000) / 1000.0
    oldst = sp.get('style', HIST) in (HIST, 'secese', 'evropa', 'meran', 'wiehl', 'peterka', 'generali', 'melantrich')
    if oldst:
        mr = ('tasky', 0.82 + 0.22 * hsh) if hsh < 0.65 else ('plech', 0.95 + 0.2 * hsh)
    else:
        mr = ('asfalt', 1.15 + 0.3 * hsh) if hsh < 0.4 else ('beton', 0.9 + 0.15 * hsh)
    rise_r = min(yr - ye, 6.0)
    if oldst and roof[0] != 'flat' and len(rings) == 1 and rise_r >= 2.0 and not kiosk and lod0:
        # valbová střecha nad celým půdorysem (bez dvorů): za mansardou průčelí stoupá krytina k ploché části
        kit.roof_ring(G, outer, ye, rise_r, m=mr[0] if mr[0] == 'tasky' else 'plech', inset=min(6.0, rise_r * 1.2),
                      mtop=mr, overhang=0.0)
    else:
        V.roof_cap(G, outer, rings[1:], ye, mr)
    # --- průčelí
    main = max(range(len(chains)), key=lambda k: math.dist(*chains[k])) if chains else -1
    for k, (a, c) in enumerate(chains):
        L = math.hypot(c[0] - a[0], c[1] - a[1])
        if L < 1.5:
            continue
        spk = sp if k == main else dict(style=HIST if sp.get('style', HIST) in (HIST, 'secese') or L < 8 else
                                        ('modern' if sp.get('style') not in ('glass', 'euro', 'julis', 'flow') else 'glass'),
                                        m=sp.get('m', 'omitka'), trim=sp.get('trim', 'stuk'), floors=sp.get('floors'),
                                        gf=sp.get('gf', 4.8), axes=max(1, int(round(L / 3.4))), roof=roof)
        ins, out = _edge_inside(outer, a, c)
        a, c = orient(a, c, ins)
        sa, sc = SQ.st(a)[0], SQ.st(c)[0]
        end_low = 0 if sa < sc else 1
        ha, hc = SQ.hxz(*a), SQ.hxz(*c)
        # rámec stěny: s od a do c (G.wall), terén na koncích
        with G.wall(a, c, 0.0, inside=ins):
            parts = spk.get('parts')
            if parts and L > 20:
                s0 = 0.0
                for k, (fr, psp) in enumerate(parts):
                    Lp = L * fr
                    with G.at(kit.Frame.make((s0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                        h0 = ha + (hc - ha) * s0 / L
                        h1 = ha + (hc - ha) * (s0 + Lp) / L
                        facade(G, Lp, h0, h1, ye, psp, lod0, end_low)
                        _front_roof(G, Lp, ye, yr, psp, lod0)
                    s0 += Lp
            elif kiosk:
                pass
            else:
                facade(G, L, ha, hc, ye, spk, lod0, end_low)
                _front_roof(G, L, ye, yr, spk, lod0, roof)
    if kiosk:      # kiosek / vstup: plochá stříška
        G.prism(outer, ye, ye + 0.35, 'ocel', top=True)


def _front_roof(G, L, ye, yr, sp, lod0, roof=None):
    roof = roof or sp.get('roof') or ('flat',)
    style = sp.get('style', HIST)
    if style in STYLES and style not in ('kiosk',):
        return             # klíčové domy mají střechu ve svém stylu
    if roof[0] == 'mansard':
        V.mansard(G, L, ye, roof[1], 7.0, roof[2], k=0.45, dormers=max(1, int(L / 5.0)) if lod0 else 0,
                  m_dormer=sp.get('m', 'omitka'))
    elif roof[0] == 'tile':
        V.mansard(G, L, ye, roof[1], 6.0, 'tasky', k=1.1, dormers=max(1, int(L / 6.0)) if lod0 else 0,
                  m_dormer=sp.get('m', 'omitka'))


# ------------------------------------------------------------------------------------------------ plocha náměstí
# Uliční čáry pro plochu náměstí: proložené přímky mají zlom na křižovatce Vodičkova / Jindřišská (nahoře je náměstí
# širší a posunuté k západu). Plocha (dlažba, vozovky, střední pás, koleje) je jedna geometrie podél osy, a aby neměla
# schod, přechází dolní čára do horní plynule (smoothstep) v ústí bočních ulic: západ od konce č. 30 (s 266) po
# Wiehlův dům (s 302), východ od konce Generali (s 265) po ustoupené průčelí č. 21 (s 286).
BLEND = {1: (266.0, 302.0), -1: (265.0, 286.0)}


def pave_t(side, s):
    a, b = BLEND[side]
    lo = SQ.lines['west' if side > 0 else 'east']
    up = SQ.lines['west_up' if side > 0 else 'east_up']
    u = min(1.0, max(0.0, (s - a) / (b - a)))
    u = u * u * (3.0 - 2.0 * u)
    return (lo[0] + lo[1] * s) * (1.0 - u) + (up[0] + up[1] * s) * u


def centre_t(s):
    return (pave_t(-1, s) + pave_t(1, s)) / 2


def zones(s):
    """Pásy napříč náměstím v úseku s (od východu): (t0, t1, materiál, druh)."""
    tE, tW = pave_t(-1, s), pave_t(1, s)
    w = tW - tE
    if s < 40:      # pěší zóna u Můstku
        return [(tE, tW, 'vn_dlazba', 'pesi')]
    f = [0.0, 0.24, 0.40, 0.60, 0.76, 1.0]
    kinds = [('vn_dlazba', 'chodnik'), ('vn_kostky', 'vozovka'), ('vn_dlazba_tmava', 'stred'), ('vn_kostky', 'vozovka'),
             ('vn_dlazba', 'chodnik')]
    return [(tE + w * f[i], tE + w * f[i + 1], kinds[i][0], kinds[i][1]) for i in range(5)]


def mon_box():
    P = [SQ.st(p) for p in _D['monument']]
    s = [p[0] for p in P]
    t = [p[1] for p in P]
    return (min(s) - 0.6, max(s) + 0.6, min(t) - 0.6, max(t) + 0.6)


def square(G):
    lod0 = G.lod == 0
    G.part('dlazba')
    ms0, ms1, mt0, mt1 = mon_box()
    step = 10.0 if lod0 else 60.0
    ss = list(np.arange(PAVE_S[0], PAVE_S[1], step)) + [PAVE_S[1], ms0, ms1, 40.0]
    ss += list(np.arange(min(BLEND[1][0], BLEND[-1][0]), max(BLEND[1][1], BLEND[-1][1]) + 0.1, 3.0 if lod0 else 9.0))
    ss = sorted(set(round(float(v), 2) for v in ss if PAVE_S[0] <= v <= PAVE_S[1]))
    lift = 0.2
    for k in range(len(ss) - 1):
        s0, s1 = ss[k], ss[k + 1]
        if s1 - s0 < 0.05:
            continue
        sm = (s0 + s1) / 2
        Z0, Z1 = zones(s0 + 0.01), zones(s1 - 0.01)
        if len(Z0) != len(Z1):
            Z0 = Z1 = zones(sm)
        for (a0, b0, mat, kind), (a1, b1, _, _) in zip(Z0, Z1):
            tm = (a0 + b0 + a1 + b1) / 4
            if ms0 <= sm <= ms1 and mt0 - 3 < tm < mt1 + 3 and kind in ('stred', 'pesi'):
                # kolem pomníku nechat volno (dominanta svaty_vaclav): dlažba jen po stranách díry
                parts = [(a0, min(b0, mt0), a1, min(b1, mt0)), (max(a0, mt1), b0, max(a1, mt1), b1)]
            else:
                parts = [(a0, b0, a1, b1)]
            for (p0, q0, p1, q1) in parts:
                if q0 - p0 < 0.3:
                    continue
                nt = 1 if (not lod0 or q0 - p0 < 12) else 2
                for j in range(nt):
                    u0, u1 = j / nt, (j + 1) / nt
                    ta0, tb0 = p0 + (q0 - p0) * u0, p0 + (q0 - p0) * u1
                    ta1, tb1 = p1 + (q1 - p1) * u0, p1 + (q1 - p1) * u1
                    pts = []
                    for (s, t) in ((s0, tb0), (s0, ta0), (s1, ta1), (s1, tb1)):
                        x, z = SQ.xz(s, t)
                        pts.append((x, SQ.hst(s, t) + lift, z))
                    G.poly_away(pts, mat, (pts[0][0], pts[0][1] - 5.0, pts[0][2]))
    # dlažba až k průčelím: úseky průčelí ustoupené za proloženou uliční čáru (obě části modelu) dostanou pás dlažby
    # od čáry k líci (+0,5 m pod dům), boční ulice zůstávají bez dlažby (pás jen v rozsahu průčelí)
    for bb in list(_D['ruian']) + list(_data(ID + '_z')['ruian']):
        if bb.get('pavilion'):
            continue
        for fa, fc in merge_fronts(bb['rings'][0], bb['front_edges'])[1]:
            pa, pc = SQ.st(fa), SQ.st(fc)
            if pa[0] > pc[0]:
                pa, pc = pc, pa
            ds = pc[0] - pa[0]
            if ds < 0.9 * math.dist(pa, pc) or ds < 1.0:
                continue
            sg = 1 if pa[1] + pc[1] > 0 else -1
            cuts = [pa[0]] + [v for v in np.arange(BLEND[sg][0], BLEND[sg][1] + 0.1, 3.0) if pa[0] < v < pc[0]]
            cuts += list(np.arange(math.ceil(pa[0] / 10.0) * 10.0, pc[0], 10.0 if lod0 else 60.0)) + [pc[0]]
            cuts = sorted(set(round(float(v), 2) for v in cuts if PAVE_S[0] <= v <= PAVE_S[1]))
            for k in range(len(cuts) - 1):
                s0, s1 = cuts[k], cuts[k + 1]
                if s1 - s0 < 0.2:
                    continue
                f0 = pa[1] + (pc[1] - pa[1]) * (s0 - pa[0]) / ds
                f1 = pa[1] + (pc[1] - pa[1]) * (s1 - pa[0]) / ds
                l0, l1 = pave_t(sg, s0), pave_t(sg, s1)
                if sg * (f0 - l0) < -0.3 and sg * (f1 - l1) < -0.3:
                    continue
                mat = zones(s0 + 0.01)[0 if sg < 0 else -1][2]
                o0 = (max(f0, l0) if sg > 0 else min(f0, l0)) + sg * 0.5     # líc (nebo čára) + 0,5 m pod dům
                o1 = (max(f1, l1) if sg > 0 else min(f1, l1)) + sg * 0.5
                q = [(s0, l0 - sg * 0.3), (s1, l1 - sg * 0.3), (s1, o1), (s0, o0)]
                pts = []
                for (ss_, tt) in q:
                    x, z = SQ.xz(ss_, tt)
                    pts.append((x, SQ.hst(ss_, tt) + lift, z))
                G.poly_away(pts, mat, (pts[0][0], pts[0][1] - 5.0, pts[0][2]))
    # obrubníky podél vozovek (lod0), koleje, záhony
    if lod0:
        G.part('tramvajova_trat')
        for s0 in np.arange(TRAM_S[0], TRAM_S[1] - 1, 10.0):
            s1 = min(s0 + 10.0, TRAM_S[1])
            if ms0 - 2 < s0 < ms1 + 2 or ms0 - 2 < s1 < ms1 + 2:
                continue
            for off in (-2.4, -0.97, 0.97, 2.4):
                pts = []
                for s, dt in ((s0, -0.06), (s1, -0.06), (s1, 0.06), (s0, 0.06)):
                    tc = centre_t(s) + off + dt
                    x, z = SQ.xz(s, tc)
                    pts.append((x, SQ.hst(s, tc) + lift + 0.03, z))
                G.poly_away(pts, 'vn_kolej', (pts[0][0], pts[0][1] - 5, pts[0][2]))
        G.part('zahony')
        for s0, s1 in ((60, 130), (180, 250), (430, 470), (600, 640)):
            if s1 > ms0 - 2 and s0 < ms1 + 2:
                continue
            pts = []
            for s, side in ((s0, -1), (s1, -1), (s1, 1), (s0, 1)):
                tc = centre_t(s) + side * (3.6 if s >= TRAM_S[0] else 2.5)
                x, z = SQ.xz(s, tc)
                pts.append((x, SQ.hst(s, tc) + lift + 0.25, z))
            if s0 >= TRAM_S[0]:      # záhon vedle kolejí jen na východní straně
                pts = []
                for s, tt in ((s0, -4.6), (s1, -4.6), (s1, -3.0), (s0, -3.0)):
                    tc = centre_t(s) + tt
                    x, z = SQ.xz(s, tc)
                    pts.append((x, SQ.hst(s, tc) + lift + 0.25, z))
            G.poly_away(pts, 'vn_trava', (pts[0][0], pts[0][1] - 5, pts[0][2]))
    # stromy nejsou: hra má vlastní vrstvu stromů (OSM), v modelu by byly dvakrát


# ------------------------------------------------------------------------------------------------ build
# Náměstí jsou dvě dominanty (limit souboru): vaclavske_namesti = plocha, východní fronta, dolní konec u Můstku a kiosky;
# vaclavske_namesti_z (vaclavske_namesti_z.py) = západní fronta. Sdílí origin, osy a tento kód. Sousedé pro skrývání
# štítových zdí se hledají v obou částech.
def _data(lid):
    return json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', lid + '.json'), encoding='utf8'))


def buildings(G, D, other):
    C = Ctx(D, other['ruian'])
    for b in D['ruian']:
        building(G, b, C)


def build(G, ctx):
    square(G)
    buildings(G, ctx['data'], _data(ID + '_z'))


def preview_context(G, ctx):
    """Jen náhledy a srovnání: západní fronta (vaclavske_namesti_z), do GLB nejde."""
    buildings(G, _data(ID + '_z'), ctx['data'])
