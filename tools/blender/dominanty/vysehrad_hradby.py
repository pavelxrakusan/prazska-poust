"""Vyšehrad: skála nad Vltavou, barokní hradby s bastiony, brány, rotunda sv. Martina, Staré purkrabství, Nové děkanství.

Samostatná dominanta vedle `vysehrad` (bazilika): celý areál by se do jednoho souboru nevešel (bazilika sama má
0,9 MB a ~25 k vrcholů, limit souboru 1,5 MiB / ~40 k vrcholů).

Skála je terén: síť sleduje DMR 5G (data/vysehrad_dmr.npz, 2 m) a jen přidává reliéf vrstev břidlice (0,2–2,6 m po
normále), převisy, zeleň na římsách a barvu. Jednotky ve hře chodí po DMR (model je jen vizuální), takže nad terén
nevystupuje víc než ~2,6 m. Hradby leží na schodu DMR: líc na čáře OSM (historic=citywalls, barrier=city_wall),
pata = vnější terén, koruna = vnitřní terén + parapet.

Souřadnice v build(): vše se kreslí v souřadnicích baziliky (počátek `vysehrad`), rámec posune do origin této
dominanty (offset_from_vysehrad v data/vysehrad_hradby.json): x východ, y nahoru, z jih.
"""
import json
import math
import os

import numpy as np

import kit
import kit_vys as KV
import vysehrad_stavby as S
from kit import Frame, ngon, rect

HERE = os.path.dirname(os.path.abspath(__file__))
ID = 'vysehrad_hradby'
BUDGET = 60000
SOURCE = ('vlastní model (tools/blender/dominanty/vysehrad_hradby.py); hradby, brány a budovy podle OpenStreetMap a RÚIAN, '
          'skála podle DMR 5G')
NAME_NOTE = 'skála, hradby, brány, rotunda, purkrabství, děkanství, hřbitov se Slavínem a sochy'
ATTRIBUTION = '© přispěvatelé OpenStreetMap (ODbL 1.0), RÚIAN a DMR 5G © ČÚZK (CC BY 4.0); model Pražská poušť'

_D = {}


def okoli():
    if 'o' not in _D:
        _D['o'] = json.load(open(os.path.join(HERE, 'data', 'vysehrad_okoli.json'), encoding='utf8'))
        _D['dmr'] = KV.DMR(os.path.join(HERE, 'data', 'vysehrad_dmr.npz'))
        _D['f'] = {f['id'] + ('' if 'polys' in f else '_l'): f for f in _D['o']['osm_vys']}
    return _D


def feat(fid):
    d = okoli()['f']
    return d.get(fid) or d.get(fid + '_l')


def ring_of(fid):
    f = feat(fid)
    return [tuple(p) for p in (f['polys'][0][0] if 'polys' in f else f['line'])]


def offset():
    return json.load(open(os.path.join(HERE, 'data', ID + '.json'), encoding='utf8'))['offset_from_vysehrad']


def B(p):
    """Bod v souřadnicích baziliky -> lokálně v této dominantě (pro VIEWS/REFS)."""
    o = offset()
    return (p[0] - o[0], p[1] - o[1], p[2] - o[2])


# ------------------------------------------------------------------------------------------------ díly
def rock_region(X, Z):
    """Západní svah a skála (mimo plochu uvnitř hradeb), bez silnice a nábřeží pod skálou."""
    D = okoli()['dmr']
    Y = D.sample(X, Z)
    gx, gz = D.grad(X, Z, 2.0)
    sl = np.degrees(np.arctan(np.hypot(gx, gz)))
    north = Z < 30          # severní svah nad Podskalím: vinice a tráva, skála jen ve strmých výchozech
    return (X < -52) & (X > -186) & (Z > -90) & (Z < 228) & (Y > -36.6) & (~north | (sl > 44))


TUNNEL_N = (-136.5, 66.0)    # severní portál Vyšehradského tunelu (k Podskalí), souřadnice baziliky
TUNNEL_S = (-133.0, 107.0)   # jižní portál


def rock_keep(x, z):
    for (px, pz), r in ((TUNNEL_N, 9.0), (TUNNEL_S, 7.5)):
        if abs(x - px) < r and abs(z - pz) < 4.0 and okoli()['dmr'].sample(x, z) < -22:
            return False
    return True


def skala(G):
    G.part('skala')
    D = okoli()['dmr']
    step = 1.6 if G.lod == 0 else 11.0
    KV.rock(G, D, (-186, -90, -50, 228), step, region=rock_region, slope_min=33.0, relief=1.0 if G.lod == 0 else 0.4,
            keep=rock_keep)


def hradby(G):
    D = okoli()['dmr']

    def mat(p, nn):
        # jižní fronta k Podolí a západní hrana nad skálou: světlý kámen a omítka; jinak režné cihly
        if p[1] > 175 or p[0] < -60:
            return 'omitka_hradby', ('omitka_hradby', 0.9)
        return 'cihla_hradby', 'cihla_hradby_tmava'
    G.part('hradby')
    st = 8.0 if G.lod == 0 else 26.0
    ring = ring_of('w/8888301')
    KV.fort_wall(G, D, ring, closed=True, step=st, mat_fn=mat, hmax=18.0, skip=gate_gap)
    G.part('hradby_vnejsi')
    for fid, out in (('w/8888302', (470, 240)), ('w/33878732', (330, 470))):
        KV.fort_wall(G, D, ring_of(fid), closed=False, outside=out, step=st, mat_fn=mat, hmax=12.0, min_h=1.0,
                     skip=gate_gap)


GATES = {'taborska': ((405.9, 362.4), 9.5), 'spicka': ((344.1, 291.2), 9.0), 'leopoldova': ((249.8, 172.6), 6.5)}


def gate_gap(p):
    """Hradba se přeruší v místě brány (brána má vlastní zdi)."""
    return any(math.hypot(p[0] - c[0], p[1] - c[1]) < r for c, r in GATES.values())


def ring_attach(ring, p):
    """Nejbližší bod obrysu hradeb k bodu p: (bod, úhel osy úseku pro Frame.axis s normálou ven k −v)."""
    P = [np.asarray(q, float) for q in ring]
    n = len(P)
    area = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n))
    best = None
    for i in range(n - 1):
        a, b = P[i], P[i + 1]
        ab = b - a
        L2 = float(ab @ ab)
        if L2 < 1e-6:
            continue
        t = float(np.clip((np.asarray(p) - a) @ ab / L2, 0, 1))
        q = a + ab * t
        d = float(np.linalg.norm(q - p))
        if best is None or d < best[0]:
            best = (d, q, ab / math.sqrt(L2))
    _, q, dvec = best
    out = np.array([dvec[1], -dvec[0]]) * (1 if area > 0 else -1)     # normála ven
    # Frame.axis: v = (−sin a, cos a); líc brány míří k −v, takže v = −out → sin a = out_x, cos a = −out_z
    deg = math.degrees(math.atan2(out[0], -out[1]))
    return (float(q[0]), float(q[1])), deg, out


def nabrezi(G):
    """Nábřežní zeď pod skálou (Rašínovo / Podolské nábřeží): kyklopské zdivo, římsa, zábradlí."""
    D = okoli()['dmr']
    G.part('nabrezi')
    if G.lod > 0:            # nízká nábřežní zeď z dálky splyne s terénem
        return
    st = 8.0
    for fid in ('w/170663960', 'w/525247499'):
        pts = [p for p in ring_of(fid) if -120 < p[1] < 240]
        if len(pts) < 2:
            continue
        KV.fort_wall(G, D, pts, closed=False, outside=(-260, 80), step=st,
                     mat_fn=lambda p, nn: ('kamen_nabrezi', ('kamen_nabrezi', 0.8)), hmax=7.0, min_h=2.0, quoins=False,
                     para=0.9, thick=0.5, batter=0.12)


def rui(kod):
    return next(r for r in okoli()['o']['ruian_vys'] if r['kod'] == kod)


def stavby(G):
    D = okoli()['dmr']
    G.part('tunel')
    S.portal_tunel(G, D, TUNNEL_N, 0.0, tower_side=-1)
    S.portal_tunel(G, D, TUNNEL_S, 180.0, tower_side=1)
    S.libusina_lazen(G, D)
    S.purkrabstvi(G, D, rui(25984519)['rings'][0])
    S.rotunda(G, D)
    S.leopoldova(G, D, (249.8, 172.6), -34.0)
    S.taborska(G, D, rui(21538581)['rings'][0])
    S.spicka(G, D, rui(48661317)['rings'][0])
    q, deg, out = ring_attach(ring_of('w/8888301'), (103.0, -81.0))
    S.cihelna(G, D, (q[0] + out[0] * 1.0, q[1] + out[1] * 1.0), deg)
    S.dekanstvi(G, D, rui(21539057)['rings'][0])
    import vysehrad_hrbitov
    vysehrad_hrbitov.build(G, D, okoli())


# ------------------------------------------------------------------------------------------------ stavba
def build(G, ctx):
    o = offset()
    with G.at(Frame.make((-o[0], -o[1], -o[2]))):
        skala(G)
        hradby(G)
        nabrezi(G)
        stavby(G)


def preview_context(G, ctx):
    """Okolí jen pro náhledy v Blenderu: terén z DMR, řeka, okolní domy RÚIAN (hranoly), bazilika (vysehrad.py)."""
    o = offset()
    D = okoli()['dmr']
    with G.at(Frame.make((-o[0], -o[1], -o[2]))):
        G.part('teren')
        st = 5.0
        xs = np.arange(-540, 515, st)
        zs = np.arange(-415, 375, st)
        X, Z = np.meshgrid(xs, zs)
        Y = D.sample(X, Z) - 0.05
        for i in range(len(zs) - 1):
            for j in range(len(xs) - 1):
                a, b = (X[i, j], Y[i, j], Z[i, j]), (X[i, j + 1], Y[i, j + 1], Z[i, j + 1])
                c, d = (X[i + 1, j + 1], Y[i + 1, j + 1], Z[i + 1, j + 1]), (X[i + 1, j], Y[i + 1, j], Z[i + 1, j])
                ym = (a[1] + b[1] + c[1] + d[1]) / 4
                m = ('sklo', 1.3) if ym < -38.6 else (('asfalt', 1.2) if -36.0 < ym < -33.0 and X[i, j] < -150 else
                                                    ('zelen', 0.85 + 0.1 * math.sin(X[i, j] * 0.07) * math.sin(Z[i, j] * 0.05)))
                G.poly([a, d, c, b], m)
        G.part('domy')
        rep = set(json.load(open(os.path.join(HERE, 'data', ID + '.json'), encoding='utf8'))['replaces_ruian']) | {40355187}
        for r in okoli()['o']['ruian_vys']:
            if r['kod'] in rep:
                continue
            ring = r['rings'][0]
            c = np.mean(ring, 0)
            if not (-540 < c[0] < 510 and -410 < c[1] < 370):
                continue
            y0 = float(D.sample(c[0], c[1])) - 1.0
            kit.house_block(G, ring, y0, y0 + 1.0 + r['eave'], y0 + 1.0 + max(r['ridge'], r['eave'] + 0.5),
                            m_wall='omitka', m_roof='tasky', win=False)
    # bazilika (samostatná dominanta vysehrad)
    import vysehrad
    with G.at(Frame.make((-o[0], -o[1], -o[2]))):
        G.part('bazilika')
        vysehrad.build(G, ctx)


def _views():
    return {
        'reka': dict(target=B((-60, -18, 60)), az=262, el=4, dist=520, lens=40),
        'skala': dict(target=B((-130, -20, 90)), az=285, el=6, dist=230, lens=45),
        'shora': dict(target=B((110, -10, 60)), az=225, el=38, dist=900, lens=40),
        'hrbitov': dict(target=B((10, 2, -30)), az=200, el=35, dist=170, lens=40),
        'vychod': dict(target=B((250, -10, 120)), az=110, el=20, dist=520, lens=40),
    }


VIEWS = _views()
REFS = {
    # cíle v souřadnicích baziliky (B), az = odkud se kamera dívá, kamera u hladiny (≈ −36 m pod bazilikou)
    '04_side': dict(target=B((-100, -14, 110)), az=246, el=-3.5, dist=270, lens=30),      # z Císařské louky
    '05_side': dict(target=B((-40, -12, 150)), az=226, el=-2.2, dist=640, lens=34),      # od jihozápadu, Podolí
    '06_side': dict(target=B((-125, -16, 110)), az=232, el=8.0, dist=115, lens=26),       # z lodi od SZ, portál
    '07_side': dict(target=B((-115, -16, 95)), az=272, el=3.5, dist=150, lens=28),       # z lodi od západu
    '08_detail': dict(target=B((-136, -28, 66)), az=322, el=6.0, dist=42, lens=30),      # severní portál tunelu
    '10_gate': dict(target=B((405, 15, 362)), az=128, el=2.0, dist=34, lens=32),         # Táborská brána zvenku
    '11_gate': dict(target=B((250, 7, 172)), az=146, el=2.5, dist=62, lens=45),          # Leopoldova brána
    '12_gate': dict(target=B((104, -4, -90)), az=322, el=3.0, dist=34, lens=24),         # Cihelná brána zvenku
    '13_slavin': dict(target=B((66.5, 6.5, -12.0)), az=272, el=-8.0, dist=24, lens=24),          # Slavín ze hřbitova
    '14_rotunda': dict(target=B((249, 9, 122)), az=222, el=6.0, dist=24, lens=26),       # rotunda od JZ
    '16_pano': dict(target=B((-60, -16, 110)), az=262, el=-1.5, dist=560, lens=18),      # panorama z řeky
}
