"""Staroměstské náměstí: domy do náměstí ze všech stran, Husův pomník, Mariánský sloup, dlažba (vlastní model, G5).

Nová dominanta (není v manifestu): podklady tools/blender/dominanty/data/staromestske_namesti.json z footprints.py (NEW):
budovy RÚIAN s průčelím do plochy náměstí (OSM r/2362716), origin ve středu plochy na DMR, DMR pod náměstím, okolní
budovy (společné zdi). Export: export_novy.py (export_lm.py se záznamem manifestu z JSON).

Nemodeluje se (jsou samostatně): tyn (Týnský chrám, Týnská škola, U Bílého jednorožce, zadní část U Kamenného zvonu),
radnice (radnice s domy jižní fronty až po dům U Kohouta), mikulas_so (sv. Mikuláš). Na ně model navazuje
(NEIGHBORS se v náhledech načtou z .cache/lm_out jako kontext, do GLB nepatří).

Strany (pohled z náměstí, zleva doprava):
- sever: Schierův dům (bílý, mansarda), růžový barokní dům a Městská pojišťovna (žlutá secese, mozaika ve štítu;
  dnes Ministerstvo pro místní rozvoj, oba v jedné budově RÚIAN), klášter paulánů (barokní štít se sochou),
  Zlatý kříž (věžička s bání), U Zlatého slona;
- východ: palác Kinských (rokoko, 13 os, dva tympanony, balkon na sloupech, sochy na atice), U Kamenného zvonu
  (gotický věžový dům, kvádrové zdivo, kružbová okna, cimbuří, strmá břidlicová střecha);
- jih: Sixtův dům, Štorchův dům (malba sv. Václava, arkýř, stupňovitý štít), U Kamenného beránka, U Kamenného stolu,
  U Lazara, U Zlatého jednorožce, domy u Melantrichovy, U Čápů, U Červené lišky, U Modré hvězdy, Na Kamenci
  (podloubí), protější strana před orlojem (U Vola, U Zlatého anděla) a dům U Minuty (sgrafita, podloubí);
- západ: řada čtyř domů za parkem u radnice.
Pomníky: Husův pomník (bronz na žulové terase se stupni), Mariánský sloup (2020, podle OSM building:part),
pražský poledník (mosazný pás), 27 křížů v dlažbě, dlažba kopírující DMR se světlejšími pruhy.
"""
import math

import numpy as np

import kit
import kit_g5 as K
from kit import Frame, ngon, rect, wall_box

ID = 'staromestske_namesti'
BUDGET = 45000
SOURCE = ('vlastní model (tools/blender/dominanty/staromestske_namesti.py); půdorysy a výšky podle RÚIAN a '
          'OpenStreetMap, plocha náměstí a pomníky podle OpenStreetMap')
ATTRIBUTION = '© přispěvatelé OpenStreetMap, ODbL 1.0; budovy RÚIAN (ČÚZK); vlastní model podle půdorysu a výšek'
NEIGHBORS = ('tyn', 'radnice', 'mikulas_so')
GROUND_Y = -3.0   # zem pro AO a náhled pod nejnižší patou (terén pod náměstím −2,9 až +1,8 m)

VIEWS = {
    'shora': dict(target=(0.0, 0.0, -5.0), az=200, el=48, dist=330, lens=35),
    'z_veze': dict(target=(40.0, 8.0, -30.0), az=232, el=24, dist=120, lens=24),
    'jih': dict(target=(45.0, 14.0, 45.0), az=345, el=6, dist=70, lens=35),
    'sever': dict(target=(10.0, 12.0, -72.0), az=175, el=6, dist=90, lens=30),
}
# kamery podle fotek (.cache/ref/dominanty/staromestske_namesti, Wikimedia Commons, jen lokálně)
REFS = {
    '00_aerial': dict(target=(52.0, 2.0, -14.0), az=235.3, el=28.2, dist=103.6, lens=27),   # z ochozu věže radnice
    '01_sever': dict(target=(10.0, 8.7, -60.2), az=158, el=-5, dist=80, lens=40),
    '02_severhus': dict(target=(10.0, 9.0, -60.0), az=200, el=-6, dist=70, lens=30),
    '03_kinsky': dict(target=(46.0, 10.0, -43.0), az=270, el=-10, dist=48, lens=30),
    '04_zvon': dict(target=(62.0, 12.0, -21.0), az=252, el=-20, dist=34, lens=26),
    '05_vychod': dict(target=(60.0, 16.0, -15.0), az=265, el=-10, dist=81, lens=22),
    '06_jih': dict(target=(48.0, 14.0, 44.0), az=348, el=-2, dist=100, lens=50),
    '07_jihovychod': dict(target=(50.0, 12.0, 44.0), az=327, el=-12, dist=47, lens=24),
    '08_jihozapad': dict(target=(-20.0, 14.0, 82.0), az=283, el=-34, dist=22, lens=18),
    '09_storch': dict(target=(68.0, 13.0, 41.0), az=345, el=-25, dist=26, lens=28),
    '10_hus': dict(target=(26.3, 16.8, -23.3), az=286.9, el=-22.6, dist=40, lens=50),
    '11_zapad': dict(target=(0.8, 7.0, 6.6), az=113, el=-5, dist=60, lens=20),
}

LOD0 = None   # nastaví build


# ------------------------------------------------------------------------------------------------ domy: výšky a vzhled
# kód RÚIAN -> díl, okap a hřeben nad patou domu (RÚIAN, upraveno podle fotek: počet pater × ~4 m, okap u sousedů),
# vzhled průčelí (kit_g5.facade). Strany z náměstí zleva doprava = s roste doprava.
HOUSES = {
    # --- sever (fotky 01_sever, 02_severhus)
    21649201: dict(name='dum_schieruv', eave=19.5, ridge=24.7, roof='tasky', dormers=9,   # RÚIAN 24,7 = vrchol mansardy
                   st=dict(m='omitka_bila', trim='stuk', floors=5, ground='shop', head='cornice')),
    21649197: dict(name='mestska_pojistovna', eave=21.0, ridge=25.5, roof='tasky', dormers=0,   # RÚIAN okap 9 je chybný
                   split=[(11.0, dict(m='g5_ruzova_syta', trim='stuk', floors=5, axes=4, ground='shop', head='seg',
                                       gable='curved', grise=6.5, gw=0.8, gtop=2.0, gwin=2)),
                          (None, dict(m='g5_zluta_secese', trim='stuk', floors=5, axes=7, ground='arcade', arc=5,
                                      head='tri', gable='venetian', grise=7.0, gw=0.5, mosaic=True, oculus=False))]),
    21649171: dict(name='klaster_paulanu', eave=20.5, ridge=26.0, roof='tasky', dormers=3,
                   st=dict(m='omitka', trim='stuk', floors=4, axes=7, ground='portal', head='cornice', gable='curved',
                           grise=6.0, gw=0.32, gtop=2.2, gwin=1, oculus=False, piano=True)),
    21646783: dict(name='dum_zlaty_kriz', eave=20.5, ridge=24.5, roof='tasky_tmave', dormers=2, turret=(57.9, -77.9),
                   st=dict(m='omitka_okr', trim='stuk', floors=5, axes=5, ground='shop', head='tri')),
    21646791: dict(name='dum_u_zlateho_slona', eave=19.5, ridge=24.0, roof='tasky',
                   st=dict(m='omitka', trim='stuk', floors=4, axes=2, ground='shop', gable='tri', grise=3.5, gw=0.9)),
    # --- východ: palác Kinských a U Kamenného zvonu mají vlastní funkce
    21646767: dict(name='palac_kinskych', eave=17.4, ridge=25.0, roof='tasky', custom='kinsky'),
    # --- jih (fotky 06_jih, 07_jihovychod, 08_jihozapad, 09_storch)
    21646325: dict(name='dum_sixtuv', eave=19.9, ridge=25.9, roof='tasky',
                   st=dict(m='g5_ruzova_syta', trim='stuk', floors=5, axes=1, ground='shop')),
    21646317: dict(name='dum_storchuv', eave=16.6, ridge=22.0, roof='tasky', custom='storch'),
    21646309: dict(name='dum_u_kamenneho_beranka', eave=21.0, ridge=26.3, roof='tasky',
                   st=dict(m='omitka_bila', trim='stuk', floors=5, axes=4, ground='portal', gable='curved', grise=6.5,
                           gw=0.5, gwin=1, oculus=False, oriel=True, gtop=1.2)),
    21646295: dict(name='dum_u_kamenneho_stolu', eave=20.5, ridge=25.0, roof='tasky',
                   st=dict(m='g5_losos', trim='stuk', floors=5, axes=4, ground='arcade', arc=2, head='seg',
                           gable='curved', grise=6.0, gw=0.55, oculus=True)),
    21646287: dict(name='dum_u_lazara', eave=19.4, ridge=22.4, roof='tasky',
                   st=dict(m='g5_zelenkava', trim='stuk', floors=5, axes=3, ground='shop', gable='tri', grise=4.2,
                           gw=0.7, gwin=2, oculus=False)),
    21646279: dict(name='dum_u_zlateho_jednorozce', eave=18.5, ridge=22.0, roof='tasky',   # RÚIAN 16,8, fotka 06: jako U Lazara
                   st=dict(m='omitka_seda', trim='stuk', floors=4, axes=3, ground='shop', gable='tri', grise=3.5, gw=0.9)),
    21645744: dict(name='dum_u_melantrichovy', eave=17.0, ridge=21.7, roof='tasky',
                   st=dict(m='omitka_zluta', trim='stuk', floors=4, axes=3, ground='shop', gable='curved', grise=4.5,
                           gw=0.6)),
    21645736: dict(name='dum_u_capu', eave=17.0, ridge=21.0, roof='tasky',     # RÚIAN 15,6; fotka 08: 4 patra + atika
                   st=dict(m='omitka', trim='omitka_zluta', floors=4, ground='arcade', arc_kind='segment', arc_k=0.25,
                           gable='attic', grise=3.0, head='seg')),
    21645728: dict(name='dum_u_cervene_lisky', eave=16.5, ridge=21.0, roof='tasky',  # RÚIAN 13,1; fotka 08: 4 patra
                   st=dict(m='g5_cervena_liska', trim='omitka_zluta', floors=4, axes=3, ground='arcade', arc=2,
                           arc_kind='round', head='seg', gable='curved', grise=4.5, gw=0.4)),
    21645710: dict(name='dum_u_modre_hvezdy', eave=16.0, ridge=20.1, roof='tasky_tmave',
                   st=dict(m='g5_modra_hvezda', trim='omitka_zluta', floors=4, axes=2, ground='arcade', arc=2,
                           arc_kind='pointed', arc_k=0.7, m_pier='kamen', head='tri', gable='curved', grise=4.5,
                           gw=0.95, oculus=False, gwin=2, pilasters=True)),
    21645701: dict(name='dum_na_kamenci', eave=16.4, ridge=20.1, roof='tasky',
                   st=dict(m='omitka_bila', trim='stuk', floors=4, ground='arcade', arc_kind='round', gable='tri',
                           grise=3.5, gw=0.8)),
    21645566: dict(name='dum_u_vola', eave=17.1, ridge=21.1, roof='tasky',
                   st=dict(m='omitka_okr', trim='stuk', floors=4, ground='shop')),
    21645558: dict(name='dum_jizni_fronta', eave=18.1, ridge=21.5, roof='tasky', dormers=3,
                   st=dict(m='omitka_ruzova', trim='stuk', floors=4, ground='shop', head='cornice')),
    21645540: dict(name='dum_u_zlateho_andela', eave=17.9, ridge=23.8, roof='tasky', dormers=2,
                   st=dict(m='omitka_zluta', trim='stuk', floors=4, ground='shop')),
    21642044: dict(name='dum_u_minuty', eave=18.3, ridge=21.9, roof='tasky', custom='minuta'),
    # --- západ za parkem (fotky 11_zapad, 12_zapad: čtyři domy, červené střechy)
    21642192: dict(name='dum_zapad_1', eave=16.5, ridge=21.0, roof='tasky', dormers=2,     # RÚIAN 14,3; 4 patra
                   st=dict(m='omitka_zluta', trim='stuk', floors=4, ground='shop')),
    21642206: dict(name='dum_zapad_2', eave=16.7, ridge=21.9, roof='tasky', dormers=1,
                   st=dict(m='omitka', trim='stuk', floors=4, ground='shop')),
    21642214: dict(name='dum_zapad_3', eave=15.8, ridge=22.0, roof='tasky',
                   st=dict(m='omitka_ruzova', trim='stuk', floors=4, ground='shop', gable='tri', grise=3.5, gw=0.7)),
    21642222: dict(name='dum_zapad_4', eave=17.0, ridge=21.5, roof='tasky', dormers=3,   # RÚIAN okap = hřeben 18,4
                   st=dict(m='omitka_zluta', trim='stuk', floors=4, ground='shop')),
}

# U Kamenného zvonu: přední věžový dům, zbytek budovy RÚIAN 21646759 kreslí tyn (dům r/12802743, od x ≈ 74)
ZVON_RING = [(64.1, -15.75), (60.4, -27.15), (68.0, -30.05), (68.4, -31.75), (70.8, -32.15), (73.05, -30.15),
             (73.3, -29.05), (75.6, -29.6), (75.6, -18.9)]
ZVON_EAVE, ZVON_ROOF = 19.6, 28.6      # fotka 04_zvon: 3 podlaží po ~6 m + cimbuří, strmá valba (RÚIAN 17,8 / 26,8)


# ------------------------------------------------------------------------------------------------ data
class Ctx:
    def __init__(self, ctx):
        d = ctx['data']
        self.d = d
        self.square = [tuple(p) for p in d['square']]
        if self.square[0] == self.square[-1]:
            self.square = self.square[:-1]
        self.dmr = K.DMR(d['square_dmr'])
        self.rui = {r['kod']: r for r in d['ruian']}
        self.others = []      # (ring, eave_abs) sousedů: naše domy, jiné dominanty, okolní budovy
        for r in d['ruian']:
            e = HOUSES.get(r['kod'], {}).get('eave', r['eave'])
            self.others.append((r['kod'], [tuple(p) for p in r['rings'][0]], r['foot'] + e))
        for r in d.get('context', []):
            self.others.append((r['kod'], [tuple(p) for p in r['ring']], r['foot'] + r['eave']))

    def near_square(self, p, tol=4.0):
        return K.ring_dist(p, self.square) < tol

    def neighbour(self, a, b, own):
        """Nejvyšší okap souseda za hranou a → b (bod 1,2 m vně), nebo None."""
        q = kit.inside_pt(a, b, d=-1.2)
        best = None
        for kod, ring, e in self.others:
            if kod == own:
                continue
            if abs(ring[0][0] - q[0]) > 120 or abs(ring[0][1] - q[1]) > 120:
                continue
            if K.pip(q, ring):
                best = e if best is None else max(best, e)
        return best


def front_chords(C, rp, tol=4.0, dev=1.0, minlen=2.5):
    """Průčelí do náměstí: hrany prstence (ring_pos) blízko obrysu náměstí, sousední spojené do tětiv, když body
    neodbočí o víc než dev. Vrací [(a, b, {indexy hran})]."""
    n = len(rp)
    near = []
    for i in range(n):
        a, b = np.asarray(rp[i]), np.asarray(rp[(i + 1) % n])
        if np.linalg.norm(b - a) < 0.3:
            near.append(False)
            continue
        ok = C.near_square((a + b) / 2, tol) and C.near_square(a * 0.8 + b * 0.2, tol + 1) and \
            C.near_square(a * 0.2 + b * 0.8, tol + 1)
        near.append(ok)
    if all(near):
        near = [False] * n
    # začni na hraně, před kterou není průčelí
    start = next((i for i in range(n) if not near[i - 1]), 0)
    chords = []
    i = 0
    while i < n:
        k = (start + i) % n
        if not near[k]:
            i += 1
            continue
        run = [k]
        j = i + 1
        while j < n and near[(start + j) % n]:
            run.append((start + j) % n)
            j += 1
        i = j
        # rozdělit běh na tětivy
        pts = [rp[run[0]]] + [rp[(r + 1) % n] for r in run]
        a0 = 0
        while a0 < len(pts) - 1:
            b0 = len(pts) - 1
            while b0 > a0 + 1:
                A, B = np.asarray(pts[a0]), np.asarray(pts[b0])
                if all(K.seg_dist(pts[q], A, B) <= dev for q in range(a0 + 1, b0)):
                    break
                b0 -= 1
            edges = {run[q] for q in range(a0, b0)}
            A, B = pts[a0], pts[b0]
            if math.hypot(B[0] - A[0], B[1] - A[1]) >= minlen:
                chords.append((tuple(A), tuple(B), edges))
            a0 = b0
    return chords


# ------------------------------------------------------------------------------------------------ obecný dům
def house(G, C, kod, spec, ring=None, chords=None):
    r = C.rui.get(kod)
    foot = r['foot'] if r else 0.0
    y0 = foot - 0.4
    eave = foot + spec['eave']
    ridge = foot + spec['ridge']
    raw = ring or [tuple(p) for p in r['rings'][0]]
    rp = kit.ring_pos(kit.simplify_ring(raw, 0.4))
    if chords is None:
        chords = front_chords(C, rp)
    front = set().union(*[c[2] for c in chords]) if chords else set()
    n = len(rp)
    skip_e, nowin = set(), set()
    for i in range(n):
        if i in front:
            continue
        a, b = rp[i], rp[(i + 1) % n]
        ne = C.neighbour(a, b, kod)
        if ne is not None:
            if ne >= eave - 0.3:
                skip_e.add(i)
            else:
                nowin.add(i)

    G.part(spec['name'])
    K.block(G, rp, y0, eave, ridge, spec.get('m_back', (spec.get('st') or {}).get('m', 'omitka')), spec.get('roof', 'tasky'),
            skip=lambda i: i in front or i in skip_e, nowin=lambda i: i in nowin, back_win=spec.get('back_win', False),
            gable_roof=spec.get('gable_roof', True))
    return rp, chords, y0, eave, ridge, foot


def generic_house(G, C, kod, spec):
    rp, chords, y0, eave, ridge, foot = house(G, C, kod, spec)
    if not chords:
        return
    imain = max(range(len(chords)), key=lambda i: math.hypot(chords[i][1][0] - chords[i][0][0], chords[i][1][1] - chords[i][0][1]))
    for ci, (a, b, edges) in enumerate(chords):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        ins = kit.inside_pt(a, b, 1.5)
        with G.wall(a, b, 0.0, inside=ins):
            if 'split' in spec:
                s0 = 0.0
                for w, st in spec['split']:
                    w = (L - s0) if w is None else w
                    with G.at(Frame.make((s0, 0, 0))):
                        st2 = dict(st, gf=st.get('gf', 4.6) + 0.4)
                        K.facade(G, w, y0, eave, st2)
                        if st.get('mosaic') and G.lod == 0:
                            mosaic(G, w, eave, st)
                    s0 += w
            else:
                st = dict(spec['st'])
                if ci != imain:
                    st = dict(st, gable=None, oriel=False)
                    st['axes'] = max(1, int(round(L / 3.3)))
                st['gf'] = st.get('gf', 4.6) + 0.4
                K.facade(G, L, y0, eave, st)
                if st.get('oriel') and G.lod == 0:
                    oriel(G, L / 2, foot + 9.0, 3.2, 3.0)
                if ci == imain and spec.get('dormers'):
                    K.roof_dormers(G, L, eave, ridge, min(6.0, (ridge - eave) * 1.2), spec['dormers'],
                                   m_roof=spec.get('roof', 'tasky'))
    if spec.get('turret'):
        turret_onion(G, spec['turret'], eave, foot)


def mosaic(G, w, eave, st):
    """Mozaika ve štítu Městské pojišťovny (zlatavé pole s modrým lemem, fotka 01_sever) a sochy na krajích."""
    gw = w * st.get('gw', 0.5)
    s0 = (w - gw) / 2
    c, y = w / 2, eave + st.get('grise', 7.0) * 0.38
    R = gw * 0.24
    pts = [(c + R * math.cos(math.pi * k / 10), y + R * 0.9 * math.sin(math.pi * k / 10), 0.2) for k in range(11)]
    G.poly(pts[::-1] if kit.area2([(p[0], p[1]) for p in pts]) < 0 else pts, 'g5_mozaika')
    for s in (s0 + 0.5, s0 + gw - 0.5):
        kit.statue(G, (s, 0.0), eave + 0.1, 2.0, m='socha', facing=(0, 1))


def oriel(G, s, y0, w, h):
    """Arkýř (balkonová skříň) uprostřed průčelí (U Kamenného beránka, fotka 06_jih)."""
    wall_box(G, s - w / 2, s + w / 2, y0, y0 + h, 0.0, 0.9, 'stuk')
    G.poly([(s - w / 2 + 0.3, y0 + 0.6, 0.92), (s + w / 2 - 0.3, y0 + 0.6, 0.92), (s + w / 2 - 0.3, y0 + h - 0.4, 0.92),
            (s - w / 2 + 0.3, y0 + h - 0.4, 0.92)], 'sklo')
    wall_box(G, s - w / 2 - 0.1, s + w / 2 + 0.1, y0 + h, y0 + h + 0.25, 0.0, 1.05, 'ram')


def turret_onion(G, c, eave, foot):
    """Nárožní věžička s bání (Zlatý kříž, fotka 02_severhus)."""
    G.part('dum_zlaty_kriz_vezicka')
    G.prism(ngon(c, 1.6, 8, 22.5), eave - 4.0, eave + 2.5, 'omitka_okr', top=False)
    if G.lod == 0:
        for k in range(0, 8, 2):
            p, q = ngon(c, 1.62, 8, 22.5)[k], ngon(c, 1.62, 8, 22.5)[k + 1]
            G.poly_away([(p[0], eave - 1.0, p[1]), (q[0], eave - 1.0, q[1]), (q[0], eave + 1.6, q[1]), (p[0], eave + 1.6, p[1])],
                        'sklo', (c[0], eave, c[1]))
    kit.onion(G, c, 1.8, eave + 2.5, 4.8, m='med', seg=8 if G.lod == 0 else 5, ball=0.25 if G.lod == 0 else 0)


# ------------------------------------------------------------------------------------------------ palác Kinských
KIN_FRONT = ((44.3, -62.45), (48.65, -23.55))      # tětiva průčelí do náměstí (rizality ±1 m vystupují)


def kinsky(G, C, kod, spec):
    """Palác Kinských (fotka 03_kinsky): 13 os (2 + 3 + 3 + 3 + 2), dva rizality s tympanony, portály v jejich ose,
    balkon na sloupech přes osy 3–11, tři podlaží, korunní římsa, sochy na atice, nárožní vikýře s okuly."""
    r = C.rui[kod]
    foot = r['foot']
    raw = [tuple(p) for p in kit.simplify_ring([tuple(p) for p in r['rings'][0]], 0.4)]
    # přední křídlo (x < 60) s vysokou střechou, zbytek bloku (dvory) nižší
    west = K.clip_convex(raw, kit.ring_pos([(20, -130), (60.2, -130), (60.2, 0), (20, 0)]))
    east = K.clip_convex(raw, kit.ring_pos([(60.2, -130), (140, -130), (140, 0), (60.2, 0)]))
    y0 = foot - 0.4
    eave = foot + spec['eave']
    ridge = foot + spec['ridge']
    rpw = kit.ring_pos(kit.simplify_ring(west, 0.4))
    chords = front_chords(C, rpw, minlen=0.3)
    # průčelí: jedna tětiva KIN_FRONT místo zubů rizalitů (hrany s x < 49,5 mezi z −63 a −23)

    def on_front(c):
        return max(c[0][0], c[1][0]) < 49.5 and all(-62.6 <= p[1] <= -23.3 for p in (c[0], c[1]))
    fr = [c for c in chords if on_front(c)]
    other = [c for c in chords if not on_front(c) and math.hypot(c[1][0] - c[0][0], c[1][1] - c[0][1]) > 3.0]
    fedges = set().union(*[c[2] for c in fr]) if fr else set()
    G.part('palac_kinskych_blok')
    rp, ch2, _y0, _e, _r, _f = house(G, C, kod, dict(spec, name='palac_kinskych_blok', eave=15.0, ridge=19.0),
                                     ring=east, chords=[])
    house(G, C, kod, dict(spec, name='palac_kinskych', st=dict(m='g5_kinsky')), ring=west, chords=fr + other)
    G.part('palac_kinskych')
    st_side = dict(m='g5_kinsky', trim='g5_kinsky_stuk', floors=3, ground='shop', gf=5.0, head='seg', piano=True)
    for a, b, _e in other:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        with G.wall(a, b, 0.0, inside=kit.inside_pt(a, b, 1.5)):
            K.facade(G, L, y0, eave, dict(st_side, axes=max(1, int(round(L / 3.1)))))
    # průčelí: hrany pod tětivou jsou přeskočené (house -> skip front), stěnu kreslí kinsky_front
    a, b = KIN_FRONT
    with G.wall(a, b, 0.0, inside=(55.0, -43.0)):
        Lk = math.hypot(b[0] - a[0], b[1] - a[1])
        kinsky_front(G, Lk, y0, eave, foot)
        if G.lod == 0:     # fotka 03: řada malých vikýřů nad atikou
            K.roof_dormers(G, Lk, eave + 1.0, ridge, 6.0, 5, m_roof=spec.get('roof', 'tasky'))
    return fedges


def kinsky_front(G, L, y0, eave, foot):
    lod0 = G.lod == 0
    m, tr = 'g5_kinsky', 'g5_kinsky_stuk'
    sp = L / 13
    S = [sp * (i + 0.5) for i in range(13)]
    gf = foot + 5.6
    f1 = foot + 11.0
    # stěna (hloubka rizalitů 0,35 m přes celou výšku)
    G.quad((0, y0, 0), (L, y0, 0), (L, eave, 0), (0, eave, 0), m, 5.0)
    for i0, i1 in ((2, 5), (8, 11)):
        wall_box(G, sp * i0, sp * i1, y0, eave - 0.5, 0.0, 0.35, m, bottom=False)
    # portály v ose rizalitů (osy 4 a 10), sloupy a balkon přes osy 3–11
    for i in (3, 9):
        o = kit.window_outline(S[i], foot, 3.0, 4.6, 'round', 0.8)
        G.poly([(p[0], p[1], 0.4) for p in o], 'cerna')
        if lod0:
            kit._band(G, kit.shrink_sy(o, -0.4), o, 0.45, 'kamen_svetly', side=False)
    if lod0:
        for i in (3, 9, 6):
            for ds in (-2.1, -1.6, 1.6, 2.1) if i != 6 else (-1.2, 1.2):
                kit.column(G, (S[i] + ds, 1.0), 0.26, foot, gf - 0.3, m='kamen_svetly', seg=6)
        wall_box(G, S[2] - 1.0, S[10] + 1.0, gf - 0.3, gf + 0.25, 0.0, 1.55, 'kamen_svetly')           # deska balkonu
        wall_box(G, S[2] - 1.0, S[10] + 1.0, gf + 0.25, gf + 1.25, 1.35, 1.5, 'kamen_svetly', bottom=False)  # zábradlí
        wall_box(G, S[2] - 1.0, S[10] + 1.0, gf + 1.25, gf + 1.45, 1.3, 1.6, 'kamen_svetly', bottom=False)  # madlo
        for k in range(int((S[10] - S[2] + 2) / 0.8)):     # kuželky jako tmavé mezery
            s = S[2] - 0.6 + k * 0.8
            G.poly([(s - 0.18, gf + 0.4, 1.52), (s + 0.18, gf + 0.4, 1.52), (s + 0.18, gf + 1.1, 1.52), (s - 0.18, gf + 1.1, 1.52)],
                   'cerna')
    else:
        wall_box(G, S[2] - 1.0, S[10] + 1.0, gf - 0.3, gf + 1.2, 0.0, 1.4, 'kamen_svetly')
    # okna: přízemí (mřížovaná, nízká), piano nobile, druhé patro; štukové šambrány a nadokenní kartuše
    for i, s in enumerate(S):
        n_off = 0.35 if (2 <= i < 5 or 8 <= i < 11) else 0.0
        with G.at(Frame.make((0, 0, n_off))):
            if i not in (3, 9):
                kit.rect_window(G, s, foot + 1.6, 1.25, 2.0, depth=0.15, m_trim=tr, sill=lod0, frame_w=0.15 if lod0 else 0)
            for yb, wh in ((gf + 1.3, 2.9), (f1 + 1.0, 2.6)):
                kit.rect_window(G, s, yb, 1.3, wh, depth=0.18, m_trim=tr, sill=lod0, frame_w=0.18 if lod0 else 0,
                                m_frame='stuk')
                if lod0:      # rokoková kartuše nad oknem a pod ním (cihlově růžový štuk)
                    G.poly([(s - 0.9, yb + wh + 0.2, 0.12), (s + 0.9, yb + wh + 0.2, 0.12), (s + 0.5, yb + wh + 0.95, 0.12),
                            (s, yb + wh + 1.15, 0.12), (s - 0.5, yb + wh + 0.95, 0.12)], tr)
                    G.poly([(s - 0.75, yb - 0.85, 0.1), (s + 0.75, yb - 0.85, 0.1), (s + 0.75, yb - 0.25, 0.1),
                            (s - 0.75, yb - 0.25, 0.1)], tr)
    if lod0:
        wall_box(G, 0, L, gf - 0.1, gf + 0.25, 0.0, 0.3, 'stuk', ends=False)
        wall_box(G, 0, L, f1 + 0.1, f1 + 0.4, 0.0, 0.3, 'stuk', ends=False)
        for k in (3, 4, 9, 10):        # pilastry mezi osami rizalitů (fotka 03: štukové pilastry s hlavicemi)
            s = sp * k
            wall_box(G, s - 0.28, s + 0.28, gf + 0.3, eave - 0.7, 0.35, 0.5, 'stuk', bottom=False)
            wall_box(G, s - 0.4, s + 0.4, eave - 1.1, eave - 0.7, 0.35, 0.6, tr, bottom=False)
        for i in (1, 4, 6, 8, 11):     # erbovní kartuše nad okny piana nobile (fotka 03)
            s = S[i]
            G.poly([(s - 0.45, gf + 4.75, 0.5 if 2 <= i < 5 or 8 <= i < 11 else 0.15),
                    (s + 0.45, gf + 4.75, 0.5 if 2 <= i < 5 or 8 <= i < 11 else 0.15),
                    (s + 0.45, gf + 5.35, 0.5 if 2 <= i < 5 or 8 <= i < 11 else 0.15),
                    (s, gf + 5.6, 0.5 if 2 <= i < 5 or 8 <= i < 11 else 0.15),
                    (s - 0.45, gf + 5.35, 0.5 if 2 <= i < 5 or 8 <= i < 11 else 0.15)], 'stuk')
        for s in [sp * k for k in (0.15, 2, 5, 8, 11, 12.85)]:     # lizény na nárožích a u rizalitů
            wall_box(G, s - 0.35, s + 0.35, gf, eave - 0.5, 0.35 if 2 <= s / sp <= 11 else 0.0,
                     0.55 if 2 <= s / sp <= 11 else 0.2, m, bottom=False)
    wall_box(G, -0.1, L + 0.1, eave - 0.6, eave, 0.0, 0.85 if lod0 else 0.5, 'stuk')
    # tympanony nad rizality
    for i0, i1 in ((2, 5), (8, 11)):
        w = (i1 - i0) * sp + 0.6
        with G.at(Frame.make((sp * i0 - 0.3, 0, 0))):
            kit.gable(G, w, eave - 0.05, 3.4, n0=-0.8, n1=0.6, m=m, kind='tri', m_trim='stuk' if lod0 else None)
            if lod0:
                G.poly([(1.6, eave + 0.5, 0.62), (w - 1.6, eave + 0.5, 0.62), (w / 2, eave + 2.5, 0.62)], tr)
                for s, h in ((0.5, 2.0), (w / 2, 2.2), (w - 0.5, 2.0)):
                    yb = eave + (3.3 if s == w / 2 else 0.1)
                    kit.statue(G, (s, 0.2), yb, h, m='socha_tmava', arms=True, facing=(0, 1))
    # atika se sochami nad středními osami
    if lod0:
        wall_box(G, sp * 5.2, sp * 7.8, eave, eave + 1.3, -0.4, 0.3, m)
        wall_box(G, sp * 5.1, sp * 7.9, eave + 1.3, eave + 1.5, -0.4, 0.4, 'stuk')
        for k in range(4):
            kit.statue(G, (sp * (5.4 + k * 0.73), 0.0), eave + 1.5, 2.0, m='socha_tmava', facing=(0, 1))
    # nárožní vikýře s okulem (v rovině průčelí, na krajních osách)
    for s in (S[0] + sp * 0.5, S[12] - sp * 0.5):
        with G.at(Frame.make((s - 1.6, 0, -0.8))):
            kit.gable(G, 3.2, eave + 0.2, 3.6, n0=-1.6, n1=0.1, m=m, kind='curved', m_trim='stuk' if lod0 else None)
            G.poly([(1.6 + 0.55 * math.cos(2 * math.pi * k / 8), eave + 2.0 + 0.55 * math.sin(2 * math.pi * k / 8), 0.14)
                    for k in range(8)], 'sklo')


# ------------------------------------------------------------------------------------------------ U Kamenného zvonu
def zvon(G, C):
    """Gotický věžový dům (fotka 04_zvon): kvádrové zdivo, přízemí s lomeným portálem, dvě patra po třech kružbových
    oknech mezi slepými arkádami, kordonové římsy, cimbuří (atika s lizénami), strmá břidlicová valba s vikýřky."""
    lod0 = G.lod == 0
    G.part('dum_u_kamenneho_zvonu')
    r = C.rui[21646759]
    foot = r['foot']
    y0 = foot - 0.4
    ye = foot + ZVON_EAVE
    rp = kit.ring_pos(ZVON_RING)
    n = len(rp)
    c = tuple(np.mean(np.asarray(rp), 0))
    fa, fb = (60.4, -27.15), (64.1, -15.75)
    for i in range(n):
        a, b = rp[i], rp[(i + 1) % n]
        if {tuple(a), tuple(b)} == {fa, fb}:
            continue
        ne = C.neighbour(a, b, 21646759)
        if b[0] > 75 and a[0] > 75:          # konec u domu z modelu tyn: zeď jen nad ním
            G.quad((b[0], foot + 15.5, b[1]), (a[0], foot + 15.5, a[1]), (a[0], ye, a[1]), (b[0], ye, b[1]), 'g5_zvon_kamen')
            continue
        y_from = y0 if ne is None else max(y0, ne - 0.5)
        G.quad((b[0], y_from, b[1]), (a[0], y_from, a[1]), (a[0], ye, a[1]), (b[0], ye, b[1]), 'g5_zvon_kamen', 4.0)
    L = math.hypot(fb[0] - fa[0], fb[1] - fa[1])
    with G.wall(fa, fb, 0.0, inside=c):
        G.quad((0, y0, 0), (L, y0, 0), (L, ye, 0), (0, ye, 0), 'g5_zvon_kamen', 3.0)
        # přízemí: lomený portál, okénko
        o = kit.window_outline(L * 0.5, foot, 2.6, 5.0, 'pointed', 0.8)
        G.poly([(p[0], p[1], 0.04) for p in o], 'cerna')
        if lod0:
            kit._band(G, kit.shrink_sy(o, -0.45), o, 0.12, 'g5_zvon_kamen_tmavy', side=True)
            kit.rect_window(G, L * 0.18, foot + 1.6, 1.1, 1.8, depth=0.15, m_trim='g5_zvon_kamen_tmavy')
        for y, h in ((foot + 7.4, 4.3), (foot + 13.4, 3.9)):
            for k, s in enumerate((L * 0.2, L * 0.5, L * 0.8)):
                kit.blind_window(G, s, y, 1.7, h, 'pointed', 1.0, mullions=1, m_frame='g5_zvon_kamen_tmavy',
                                 frame=0.22)
            if lod0:
                for s in (L * 0.05, L * 0.35, L * 0.65, L * 0.95):     # slepé niky mezi okny
                    kit.blind_window(G, s, y + 0.6, 0.7, h - 1.0, 'pointed', 1.0, mullions=0,
                                     m_frame='g5_zvon_kamen_tmavy', m_glass='g5_zvon_kamen_tmavy', frame=0.1)
        for y in (foot + 6.6, foot + 12.6, foot + 18.0):
            wall_box(G, -0.05, L + 0.05, y, y + 0.35, 0.0, 0.3, 'g5_zvon_kamen_tmavy', ends=lod0)
    # cimbuří po obvodu (deska + lizény)
    if lod0:
        for i in range(n):
            a, b = rp[i], rp[(i + 1) % n]
            Lw = math.hypot(b[0] - a[0], b[1] - a[1])
            if Lw < 3:
                continue
            with G.wall(a, b, 0.0, inside=c):
                for k in range(int(Lw / 1.3)):
                    s = 0.65 + k * 1.3
                    wall_box(G, s - 0.18, s + 0.18, ye - 1.4, ye, 0.0, 0.2, 'g5_zvon_kamen_tmavy', bottom=False)
    G.part('dum_u_kamenneho_zvonu_strecha')
    inner = kit.offset_ring(kit.ring_pos(kit.simplify_ring(ZVON_RING, 1.2)), 0.6) or rp
    kit.roof_ring(G, inner, ye - 0.2, ZVON_ROOF - ZVON_EAVE + 0.2, 'bridlice', inset=5.2, overhang=0.0)
    if lod0:     # vikýřky v přední ploše střechy (fotka 04: jeden dole, dva výš)
        slope = (ZVON_ROOF - ZVON_EAVE + 0.2) / 5.2
        for s0, dh in ((0.5, 2.4), (0.3, 5.4), (0.7, 5.4)):
            d = 0.6 + (dh + 0.2) / slope + 0.3
            with G.wall(fa, fb, 0.0, inside=c), G.at(Frame.make((0, 0, -d))):
                kit.lucarne(G, L * s0, ye + dh, 0.9, 0.7, 0.35, 1.0, m_roof='bridlice', m_front='plech', m_win='sklo')


# ------------------------------------------------------------------------------------------------ Štorchův dům
def storch(G, C, kod, spec):
    """Štorchův dům (1897, fotka 09_storch): krémové průčelí s malbou sv. Václava na koni, arkýř vlevo v 1.–2. patře
    se špičatou stříškou, velký půlkruhový vstup, malovaný vlys, stupňovitý štít s okny a sochami."""
    lod0 = G.lod == 0
    rp, chords, y0, eave, ridge, foot = house(G, C, kod, spec)
    if not chords:
        return
    a, b = chords[0][0], chords[-1][1]
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    m = 'g5_storch'
    with G.wall(a, b, 0.0, inside=kit.inside_pt(a, b, 2.0)):
        gf = foot + 5.4
        G.quad((0, y0, 0), (L, y0, 0), (L, eave, 0), (0, eave, 0), m, 4.0)
        o = kit.window_outline(L * 0.36, foot, 4.2, 4.8, 'round')
        G.poly([(p[0], p[1], 0.05) for p in o], 'cerna')
        if lod0:
            kit._band(G, kit.shrink_sy(o, -0.35), o, 0.12, 'g5_malba_okr', side=True)
            # malovaný vlys nad přízemím (A. Storch syn) a pod římsou
            wall_box(G, 0.0, L, gf, gf + 1.6, 0.0, 0.04, 'g5_malba_okr', ends=False, top=False, bottom=False)
            wall_box(G, 0.0, L, eave - 2.6, eave - 1.7, 0.0, 0.04, 'g5_malba_okr', ends=False, top=False, bottom=False)
            # malba sv. Václava: okrový rám, bílý kůň, postava se svatozáří, zelené úponky
            sp0, sp1 = L * 0.42, L * 0.74
            G.poly([(sp0, gf + 2.4, 0.05), (sp1, gf + 2.4, 0.05), (sp1, gf + 7.8, 0.05), (sp0, gf + 7.8, 0.05)], 'g5_malba_zelena')
            G.poly([(sp0 + 0.35, gf + 2.8, 0.07), (sp1 - 0.35, gf + 2.8, 0.07), (sp1 - 0.35, gf + 7.4, 0.07),
                    (sp0 + 0.35, gf + 7.4, 0.07)], 'g5_storch')
            cx = (sp0 + sp1) / 2
            G.poly([(cx - 0.9, gf + 3.2, 0.09), (cx + 0.9, gf + 3.2, 0.09), (cx + 1.1, gf + 4.6, 0.09), (cx - 1.0, gf + 4.9, 0.09)],
                   'omitka_bila')    # kůň
            G.poly([(cx - 0.35, gf + 4.8, 0.1), (cx + 0.35, gf + 4.8, 0.1), (cx + 0.25, gf + 6.4, 0.1), (cx - 0.25, gf + 6.4, 0.1)],
                   'g5_malba_okr')   # jezdec
            G.poly([(cx + 0.45 * math.cos(2 * math.pi * k / 8), gf + 6.7 + 0.45 * math.sin(2 * math.pi * k / 8), 0.1)
                    for k in range(8)], 'zlato')
        # okna (3 osy vpravo od arkýře)
        for y, h in ((gf + 2.2, 2.2), (gf + 5.4, 2.2), (gf + 8.4, 1.9)):
            for s in (L * 0.6, L * 0.86):
                kit.rect_window(G, s, y, 1.25, h, depth=0.14, m_trim='g5_malba_okr', sill=lod0)
        for s in (L * 0.18, L * 0.42):
            kit.rect_window(G, s, gf + 8.4, 1.1, 1.9, depth=0.14, m_trim='g5_malba_okr', sill=lod0)
        # arkýř
        s0, s1 = L * 0.06, L * 0.34
        yb, yt = gf + 1.0, gf + 7.2
        wall_box(G, s0, s1, yb, yt, 0.0, 1.2, 'g5_malba_okr')
        if lod0:
            G.poly([(s0 + 0.3, yb + 0.8, 1.22), (s1 - 0.3, yb + 0.8, 1.22), (s1 - 0.3, yt - 0.6, 1.22), (s0 + 0.3, yt - 0.6, 1.22)],
                   'sklo')
            G.pyramid(rect(s0, 0.0, s1, 1.2), yt, ((s0 + s1) / 2, yt + 3.2, 0.6), 'bridlice')
            G.pyramid([(s0, 0.0), (s1, 0.0), ((s0 + s1) / 2, 1.2)][::-1], yb, ((s0 + s1) / 2, yb - 1.6, 0.2), 'g5_malba_okr')
        wall_box(G, -0.05, L + 0.05, eave - 0.45, eave, 0.0, 0.4, 'g5_malba_okr', ends=lod0)
        # stupňovitý štít (3 stupně) s okny a dvěma sochami na nárožích
        gw = L * 0.82
        with G.at(Frame.make(((L - gw) / 2, 0, 0))):
            kit.gable(G, gw, eave - 0.05, ridge - eave + 3.2, n0=-0.6, n1=0.12, m=m, kind='stepped', steps=3,
                      m_trim='g5_malba_okr' if lod0 else None)
            if lod0:
                kit.rect_window(G, gw / 2, eave + 2.6, 1.6, 2.0, depth=0.12, m_trim='g5_malba_okr')
                for s in (gw * 0.2, gw * 0.8):
                    kit.rect_window(G, s, eave + 0.8, 0.9, 1.3, depth=0.1, m_trim='g5_malba_okr')
                for s in (-0.2, gw + 0.2):
                    kit.statue(G, (s, 0.2), eave, 1.6, m='socha_tmava', facing=(0, 1))


# ------------------------------------------------------------------------------------------------ U Minuty
def minuta(G, C, kod, spec):
    """Dům U Minuty: renesanční sgrafita po celém průčelí (tmavá kresba na světlém), podloubí na nároží, atika."""
    lod0 = G.lod == 0
    rp, chords, y0, eave, ridge, foot = house(G, C, kod, spec)
    for a, b, _e in chords:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        with G.wall(a, b, 0.0, inside=kit.inside_pt(a, b, 2.0)):
            K.facade(G, L, y0, eave, dict(m='g5_sgrafito_svetle', trim='stuk', floors=4, gf=5.0,
                                          ground='arcade' if L > 8 else 'shop', arc=3, arc_kind='round',
                                          gable='attic' if L > 8 else None, grise=3.6, bands=False, pilasters=False,
                                          frame=False))
            if lod0:   # sgrafita: řady obrazových polí (z dálky šedavá mřížka)
                gf = foot + 5.4
                for row, y in enumerate(np.arange(gf + 0.3, eave - 1.0, 1.05)):
                    for s in np.arange(0.5 + (row % 2) * 0.75, L - 0.5, 1.5):
                        G.poly([(s - 0.5, y, 0.03), (s + 0.5, y, 0.03), (s + 0.5, y + 0.75, 0.03), (s - 0.5, y + 0.75, 0.03)],
                               'g5_sgrafito_tmave')


# ------------------------------------------------------------------------------------------------ pomníky
def named_ring(C, oid):
    for p in C.d['named']:
        if p['id'] == oid:
            return [tuple(q) for q in p['polys'][0][0]]
    return None


def hus(G, C):
    """Pomník mistra Jana Husa (L. Šaloun, 1915, fotky 00_aerial, 01_sever, 10_hus): kolem dokola záhon / živý plot
    s lavicemi (otevřený k jihu), tři stupně z tmavé žuly podle obrysu OSM, žulový sokl s nápisem k jihu, na něm
    bronzová kompozice téměř černohnědá se zelenou patinou: vlevo padlí a bojující husité, vpravo exulanti a matka
    s dítětem před vysokou deskou, uprostřed na vyvýšené skále Hus v dlouhém plášti (vrchol ~9,5 m nad terasou)."""
    lod0 = G.lod == 0
    ring = named_ring(C, 'w/176442801')
    if not ring:
        return
    rp = kit.ring_pos(kit.simplify_ring(ring, 0.3))
    P = np.asarray(rp)
    c = P.mean(0)
    base = C.dmr(c[0], c[1]) + 0.15
    w = P[:, 0].max() - P[:, 0].min()
    # záhon s živým plotem a lavice (vně stupňů), mezera k jihu (vstup na terasu)
    if lod0:
        G.part('husuv_pomnik_zelen')
        outer = kit.offset_ring(rp, -2.2)
        inner = kit.offset_ring(rp, -1.0)
        if outer and inner and len(outer) == len(inner):
            n = len(outer)
            for i in range(n):
                j = (i + 1) % n
                mid = ((outer[i][0] + outer[j][0]) / 2, (outer[i][1] + outer[j][1]) / 2)
                if mid[1] > c[1] + 4.0 and abs(mid[0] - c[0]) < 5.0:
                    continue
                ya = C.dmr(*mid) + 0.15
                yt = ya + 0.6
                oi, oj, ii, ij = outer[i], outer[j], inner[i], inner[j]
                G.poly_away([(oi[0], yt, oi[1]), (oj[0], yt, oj[1]), (ij[0], yt, ij[1]), (ii[0], yt, ii[1])],
                            'g5_zelen', (mid[0], -100.0, mid[1]))
                G.quad((oj[0], ya - 0.3, oj[1]), (oi[0], ya - 0.3, oi[1]), (oi[0], yt, oi[1]), (oj[0], yt, oj[1]),
                       'g5_zelen')
                G.quad((ii[0], ya - 0.3, ii[1]), (ij[0], ya - 0.3, ij[1]), (ij[0], yt, ij[1]), (ii[0], yt, ii[1]),
                       'g5_zelen')
            bench = kit.offset_ring(rp, -3.4) or rp
            nb = len(bench)
            for i in range(0, nb, max(1, nb // 14)):
                a2, b2 = bench[i], bench[(i + 1) % nb]
                L2 = math.hypot(b2[0] - a2[0], b2[1] - a2[1])
                mid = ((a2[0] + b2[0]) / 2, (a2[1] + b2[1]) / 2)
                if L2 < 2.4 or (mid[1] > c[1] + 4.0 and abs(mid[0] - c[0]) < 6.0):
                    continue
                yb = C.dmr(*mid) + 0.15
                with G.wall(a2, b2, 0.0, inside=tuple(c)):
                    s0 = L2 / 2
                    wall_box(G, s0 - 1.0, s0 + 1.0, yb + 0.4, yb + 0.48, 0.0, 0.45, 'g5_lavicka')
                    wall_box(G, s0 - 1.0, s0 + 1.0, yb + 0.48, yb + 0.85, 0.0, 0.06, 'g5_lavicka', bottom=False)
                    for ds in (-0.85, 0.85):
                        wall_box(G, s0 + ds - 0.04, s0 + ds + 0.04, yb, yb + 0.4, 0.05, 0.4, 'cerna', top=False,
                                 bottom=False)
    G.part('husuv_pomnik')
    for t, h in ((0.0, 0.3), (0.7, 0.6), (1.4, 0.9)) if lod0 else ((0.0, 0.9),):   # tři stupně
        rr = kit.offset_ring(rp, t) or rp
        G.prism(rr, base - 0.6, base + h, 'g5_terasa' if t == 0.0 else 'g5_zula_tmava', top=True)
    core = kit.offset_ring(rp, 4.6) or rp
    G.prism(core, base + 0.9, base + 2.4, 'g5_zula_tmava', top=True)
    if lod0:   # nápisová páska na jižní straně soklu
        south = max(range(len(core)), key=lambda i: core[i][1] + core[(i + 1) % len(core)][1])
        a, b = core[south], core[(south + 1) % len(core)]
        with G.wall(a, b, 0.0, inside=tuple(c)):
            Lw = math.hypot(b[0] - a[0], b[1] - a[1])
            G.poly([(0.4, base + 1.9, 0.04), (Lw - 0.4, base + 1.9, 0.04), (Lw - 0.4, base + 2.4, 0.04),
                    (0.4, base + 2.4, 0.04)], 'g5_patina')
    G.part('husuv_pomnik_bronz')
    zc = c[1] - 0.8
    y2 = base + 2.4
    hc = (c[0] - 0.1 * w, c[1] - 1.6)              # Hus uprostřed, mírně k západu, vzadu
    seg = 7 if lod0 else 5
    # bronzová masa: souvislá kupa, k Husovi stoupá, vpravo vysoká žulová deska (stéla)
    mound = [(-0.40, 1.4, 2.3, 'g5_bronz'), (-0.27, 2.0, 2.7, 'g5_patina'), (-0.14, 2.4, 2.8, 'g5_bronz'),
             (0.06, 2.2, 2.6, 'g5_bronz'), (0.20, 2.5, 2.6, 'g5_patina'), (0.34, 2.1, 2.4, 'g5_bronz'),
             (0.44, 1.3, 1.9, 'g5_bronz')]
    for f, hgt, rad, mm in (mound if lod0 else mound[::2]):
        mc = (c[0] + f * w, zc + (0.6 if abs(f) > 0.3 else 0.2))
        G.frustum(ngon(mc, rad, seg, 10), y2, ngon(mc, rad * 0.72, seg, 30), y2 + hgt, mm, top=True)
    G.frustum(ngon(hc, 2.3, seg, 0), y2, ngon(hc, 1.3, seg, 20), y2 + 2.8, 'g5_bronz', top=True)  # skála pod Husem
    G.box((c[0] + 0.3 * w, y2, c[1] - 1.4), (1.1, 4.4, 3.0), 'g5_zula_tmava')                    # deska vpravo
    if lod0:
        rng = np.random.RandomState(5)
        # levá skupina (padlí a bojující husité): stojící, klečící a ležící postavy
        left = [(-0.44, 2.2), (-0.38, 2.7), (-0.33, 2.4), (-0.29, 3.0), (-0.24, 2.5), (-0.19, 2.8), (-0.15, 2.2),
                (-0.36, 1.2), (-0.26, 1.3)]
        # pravá skupina (exulanti, matka s dítětem, mladík)
        right = [(0.10, 2.5), (0.15, 2.9), (0.20, 3.1), (0.25, 2.7), (0.30, 2.4), (0.36, 2.6), (0.41, 2.2),
                 (0.46, 1.2), (0.18, 1.3)]
        for k, (f, hgt) in enumerate(left + right):
            p = (c[0] + f * w + rng.uniform(-0.5, 0.5), zc + rng.uniform(0.8, 2.4))
            mm = 'g5_patina' if k % 3 == 1 else 'g5_bronz'
            if hgt < 1.5:      # ležící postava (padlý bojovník) jako protáhlý trup
                yb = y2 + 0.3
                G.box((p[0], yb, p[1] + 0.6), (2.0, 0.55, 0.7), mm)
                G.sphere((p[0] + 1.1, yb + 0.35, p[1] + 0.6), 0.22, mm, seg=5, rings=2)
            else:
                yb = y2 + 0.3 + rng.uniform(0.0, 0.8)
                kit.statue(G, p, yb, hgt, m=mm, facing=(0.25 * rng.uniform(-1, 1), 1), arms=True)
    # Hus: dlouhý plášť (zvonový kužel), ramena, hlava, cíp pláště přes skálu
    hy = y2 + 2.8
    G.lathe(hc, [(1.05, hy), (0.85, hy + 1.9), (0.65, hy + 3.4), (0.42, hy + 3.9)], 'g5_bronz', seg=8 if lod0 else 5)
    G.sphere((hc[0], hy + 4.25, hc[1] + 0.1), 0.34, 'g5_bronz', seg=6 if lod0 else 4, rings=3)
    if lod0:
        G.poly_away([(hc[0] - 0.7, hy + 2.8, hc[1] + 0.7), (hc[0] - 3.4, hy - 0.2, hc[1] + 1.4),
                     (hc[0] - 0.9, hy - 0.2, hc[1] + 1.6)], 'g5_patina', (hc[0], hy + 1, hc[1] - 2))


def marian_column(G, C):
    """Mariánský sloup (obnova 2020; OSM building:part w/815041616–625): plošina 0,5 m, podstavec 1,5 m, čtyři
    nárožní sokly s anděly do 3,5 m, střední podstavec do 6 m, sloup do 13 m s hlavicí, socha P. Marie se zlatou
    svatozáří z hvězd."""
    lod0 = G.lod == 0
    parts = {p['id']: p for p in C.d['osm_parts']}

    def ring_of(oid):
        return [tuple(q) for q in parts[oid]['polys'][0][0]]
    plat = kit.ring_pos(kit.simplify_ring(ring_of('w/815041625'), 0.2))
    c = np.mean(np.asarray(plat), 0)
    base = C.dmr(c[0], c[1]) + 0.15
    G.part('mariansky_sloup')
    G.prism(plat, base - 0.5, base + 0.5, 'g5_terasa', top=True)
    G.prism(kit.ring_pos(kit.simplify_ring(ring_of('w/815041621'), 0.2)), base + 0.5, base + 1.5, 'piskovec', top=True)
    for oid in ('w/815041616', 'w/815041617', 'w/815041618', 'w/815041619'):
        r = kit.ring_pos(kit.simplify_ring(ring_of(oid), 0.1))
        cc = np.mean(np.asarray(r), 0)
        G.prism(r, base + 1.5, base + 3.5, 'piskovec', top=True)
        if lod0:
            kit.statue(G, (cc[0], cc[1]), base + 3.5, 2.0, m='socha', facing=(cc[0] - c[0], cc[1] - c[1]), arms=True)
    G.prism(kit.ring_pos(kit.simplify_ring(ring_of('w/815041620'), 0.2)), base + 3.5, base + 4.0, 'piskovec', top=True)
    G.prism(kit.ring_pos(kit.simplify_ring(ring_of('w/815041622'), 0.1)), base + 4.0, base + 6.0, 'piskovec', top=True)
    if lod0:
        cornice_r = kit.offset_ring(kit.ring_pos(kit.simplify_ring(ring_of('w/815041622'), 0.1)), -0.15)
        if cornice_r:
            G.prism(cornice_r, base + 5.7, base + 6.0, 'piskovec', top=True, bottom=True)
    cc = np.mean(np.asarray(ring_of('w/815041624')), 0)
    G.lathe((cc[0], cc[1]), [(0.45, base + 6.0), (0.38, base + 12.6), (0.55, base + 13.0)], 'piskovec', seg=10 if lod0 else 6)
    G.prism(ngon((cc[0], cc[1]), 0.62, 4, 45), base + 13.0, base + 13.5, 'piskovec', top=True)
    kit.statue(G, (cc[0], cc[1]), base + 13.5, 2.6, m='socha', halo=0.55 if lod0 else 0.0, facing=(0, -1))
    if lod0:     # zlaté hvězdy svatozáře
        for k in range(12):
            a = 2 * math.pi * k / 12
            G.sphere((cc[0] + 0.7 * math.cos(a), base + 15.9 + 0.7 * math.sin(a), cc[1] - 0.1), 0.09, 'zlato', seg=4, rings=2)


def meridian_and_crosses(G, C):
    if G.lod >= 1:
        return
    G.part('dlazba_znaky')
    ring = named_ring(C, 'w/340086966')
    if ring:   # pražský poledník: mosazný pás sever–jih
        P = np.asarray(ring)
        x = float(P[:, 0].mean())
        z0, z1 = float(P[:, 1].min()), float(P[:, 1].max())
        steps = np.linspace(z0, z1, 4)
        for a, b in zip(steps[:-1], steps[1:]):
            G.poly_away([(x - 0.08, C.dmr(x, a) + 0.19, a), (x + 0.08, C.dmr(x, a) + 0.19, a),
                         (x + 0.08, C.dmr(x, b) + 0.19, b), (x - 0.08, C.dmr(x, b) + 0.19, b)], 'g5_mosaz',
                        (x, -50, (a + b) / 2))
    ring = named_ring(C, 'w/475495865')
    if ring:   # 27 křížů v dlažbě před východní stěnou radnice (3 řady po 9)
        P = np.asarray(ring)
        c = P.mean(0)
        d = P.max(0) - P.min(0)
        for i in range(27):
            px = c[0] - d[0] * 0.25 + (i % 3) * d[0] * 0.25
            pz = c[1] - d[1] * 0.4 + (i // 3) * d[1] * 0.1
            y = C.dmr(px, pz) + 0.19
            for (hx, hz) in ((0.12, 0.45), (0.35, 0.1)):
                G.poly_away([(px - hx, y, pz - hz), (px + hx, y, pz - hz), (px + hx, y, pz + hz), (px - hx, y, pz + hz)],
                            'omitka_bila', (px, -50, pz))


def light_paving(C, x, z):
    """Světlejší dlažba (fotka 00_aerial): pás ~8 m podél jižní a východní fronty a kolem pomníků."""
    if (z > 28.0 and x > -2.0) or x > 38.0:          # jižní řada (x 3–77, z 40–66) a východ (Kinský, Zvon)
        if K.ring_dist((x, z), C.square) < 8.0:
            return True
    for oid, d in (('w/176442801', 5.0),):
        r = named_ring(C, oid)
        if r and K.ring_dist((x, z), r) < d:
            return True
    return math.hypot(x - 19.7, z - 17.4) < 9.0     # kolem Mariánského sloupu


# ------------------------------------------------------------------------------------------------ build
def build(G, ctx):
    C = Ctx(ctx)
    G.part('dlazba')
    K.paving(G, C.square, C.dmr, cell=5.0 if G.lod == 0 else 22.0, light=lambda x, z: light_paving(C, x, z))
    meridian_and_crosses(G, C)
    hus(G, C)
    marian_column(G, C)
    zvon(G, C)
    for kod, spec in HOUSES.items():
        if kod not in C.rui:
            continue
        cu = spec.get('custom')
        if cu == 'kinsky':
            kinsky(G, C, kod, spec)
        elif cu == 'storch':
            storch(G, C, kod, spec)
        elif cu == 'minuta':
            minuta(G, C, kod, spec)
        else:
            generic_house(G, C, kod, spec)
