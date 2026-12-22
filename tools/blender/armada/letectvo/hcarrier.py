"""Těžký transportní vrtulník (hcarrier) v3, „létající nákladní člun“ v jazyce dronu a tanku: mohutný klínový nákladní
trup, vyvýšený fazetovaný kokpit vpředu, čtyři rotory v kruhových krytech na pancéřových ramenech (zvětšený dron),
velká zadní rampa se závěsem a písty, boční sponsony s koly a příďový podvozek na z = 0.
Uzly (všechny rotory osa Z, střed ve výšce z = 4,08): spin = vlevo vpředu (−6,3; −5,3), spin2 = vpravo vpředu (6,3; −5,3),
spinM1 = vlevo vzadu (−6,3; 5,3), spinM2 = vpravo vzadu (6,3; 5,3)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol as S
import _spol_v3 as V

SPEC = {'typ': 'hcarrier', 'kind': 'air', 'len': 19.0, 'max_w': 18.0, 'tris': 14000, 'nodes': ['spin', 'spin2', 'spinM1', 'spinM2']}

#        y     hb    zb    hw    zc    zc2   hu    zt    ridge
TRUP = [(-9.25, 0.75, 1.95, 1.05, 2.1, 2.3, 0.75, 2.5, 0.0),
        (-8.4, 1.1, 1.45, 1.75, 1.9, 2.55, 1.15, 3.25, 0.03),
        (-6.9, 1.32, 1.12, 2.1, 1.82, 2.95, 1.45, 4.05, 0.07),
        (-4.5, 1.4, 1.05, 2.2, 1.8, 3.1, 1.6, 4.3, 0.1)]
ZAD = [(-4.5, 1.4, 1.05, 2.2, 1.8, 3.1, 1.6, 4.3, 0.1),
       (-1.6, 1.4, 1.05, 2.2, 1.8, 3.1, 1.6, 4.3, 0.1),
       (1.3, 1.4, 1.05, 2.2, 1.8, 3.1, 1.6, 4.3, 0.1),
       (4.2, 1.4, 1.05, 2.2, 1.8, 3.1, 1.6, 4.3, 0.1),
       (6.4, 1.38, 1.2, 2.15, 1.85, 3.1, 1.55, 4.25, 0.1),
       (8.2, 1.15, 3.35, 1.85, 3.55, 3.75, 1.35, 4.2, 0.06),
       (8.8, 0.8, 3.7, 1.3, 3.8, 3.9, 0.9, 4.1, 0.02)]
KAB = [(-8.7, 0.4, 2.7, 2.95, 0.05), (-8.1, 0.8, 2.85, 3.7, 0.22), (-7.2, 0.92, 3.3, 4.3, 0.28), (-6.3, 0.72, 3.7, 4.42, 0.2)]
DX, DY, DZ, RI, RO, DH = 6.3, 5.3, 3.75, 2.05, 2.35, 1.1


def zb_rear(y):
    """Spodek trupu na zadním šikmém úseku (y 6,0 až 8,4)."""
    return 1.2 + (y - 6.0) * (2.9 - 1.2) / 2.4


def build(k, coll=None):
    m = k.Model('hcarrier', coll)
    V.wedge(m, TRUP, name='trup')
    V.wedge(m, ZAD, name='trup_zad', tri=False)
    S.canopy(m, KAB)
    m.light((0, -9.27, 2.2), s=0.35)
    for sx in (-1, 1):
        m.optic((sx * 1.4, -8.6, 2.25), (0.05, 0.6, 0.1), name='optika_nos')
    # hřbet: dva pancéřové motorové bloky, lamely, poklopy, výmetnice, týmové plochy
    for sx in (-1, 1):
        V.wedge(m, [(-3.2, 0.45, 4.1, 0.55, 4.3, 4.55, 0.35, 4.85, 0.04, sx * 0.75),
                    (-1.8, 0.55, 4.1, 0.65, 4.3, 4.65, 0.42, 5.05, 0.06, sx * 0.75),
                    (2.0, 0.55, 4.1, 0.65, 4.3, 4.65, 0.42, 5.05, 0.06, sx * 0.75),
                    (3.2, 0.4, 4.1, 0.5, 4.3, 4.5, 0.3, 4.8, 0.03, sx * 0.75)], name='motor', maxlen=1.6)
        m.box((0.7, 0.1, 0.4), (sx * 0.75, -3.25, 4.55), 'body', 'cerna', name='sani', seam=0)
        m.cyl(0.26, 0.5, (sx * 0.75, 3.4, 4.55), 'Y', 'body', 'grafit', 8, name='vyfuk')
        m.cyl(0.18, 0.1, (sx * 0.75, 3.67, 4.55), 'Y', 'body', 'cerna', 8, name='vyfuk_c')
        m.vents(sx * 0.75, 0.1, 5.08, n=4, w=0.45, gap=0.24)
        m.team_panel((sx * 1.55, -1.2, 4.315), (0.5, 2.4), 'z')
        m.team_panel((sx * 1.55, 5.6, 4.3), (0.5, 1.4), 'z')
        # svislý pás boků: krycí panely, úzká okna, dveře
        # boční štíty s panty jako na tanku (chrání nákladový prostor)
        m.side_shields(sx * 2.3, -4.3, 3.2, 3.0, 1.05, sx, n=5)
        m.box((0.06, 0.07, 1.25), (sx * 2.215, 4.0, 2.45), 'body', 'cerna', name='dvere_spara', seam=0)
        m.box((0.06, 0.07, 1.25), (sx * 2.215, 5.1, 2.45), 'body', 'cerna', name='dvere_spara', seam=0)
        m.vents(sx * 2.16, -5.4, 2.45, n=4, w=0.08, gap=0.2)
    S.hatch(m, 0.0, -4.0, 4.38, 0.28)
    S.hatch(m, 0.0, 4.6, 4.37, 0.26)
    m.box((0.5, 1.1, 0.25), (0, 0.0, 4.45), 'body', 'grafit', name='hrbet_skrin', taper=(0.2, 0.1))
    m.antenna((0.35, 5.5, 4.35), 1.4)
    m.antenna((-0.4, -5.2, 4.25), 1.0)
    # zadní rampa: velká pancéřová deska na strmé zádi (y 6,4 až 8,2), závěs dole, grafitové lišty, písty, týmový pruh
    def rz_(y):
        return 1.2 + (y - 6.4) * (3.35 - 1.2) / 1.8
    secs = []
    for y in (6.5, 7.3, 8.1):
        z = rz_(y)
        w = 1.3 - (y - 6.5) * 0.12
        secs.append([(-w, y + 0.08, z - 0.06), (w, y + 0.08, z - 0.06), (w, y - 0.06, z + 0.06), (-w, y - 0.06, z + 0.06)])
    m.plate(secs, m='pancir', name='rampa', tri=False)
    for sx in (-1, 1):
        m.rod((sx * 1.36, 6.5, rz_(6.5) + 0.02), (sx * 1.17, 8.15, rz_(8.15) + 0.02), 0.08, 'body', 'grafit', 6, 'rampa_lista')
        m.rod((sx * 1.62, 6.2, 2.0), (sx * 1.45, 7.9, 3.15), 0.06, 'body', 'ocel', 6, 'rampa_pist')
    m.cyl(0.18, 2.6, (0, 6.5, 1.22), 'X', 'body', 'grafit', 10, name='rampa_zaves')
    ny, nz = 0.77, -0.64   # vnější normála zádi
    for y0, y1, mt, w in ((6.9, 7.35, 'team', 0.95), (7.65, 7.75, 'cerna', 1.05)):
        st = []
        for y in (y0, y1):
            py, pz = y + 0.08 - 0.01 * ny, rz_(y) - 0.06 - 0.01 * nz
            st.append([(-w, py, pz), (w, py, pz), (w, py + 0.04 * ny, pz + 0.04 * nz), (-w, py + 0.04 * ny, pz + 0.04 * nz)])
        m.plate(st, m=mt, name='team_rampa' if mt == 'team' else 'rampa_spara', seam=0)
    m.light((0, 8.83, 3.95), s=0.22)
    # sponsony s koly a příďový podvozek
    for sx in (-1, 1):
        V.wedge(m, [(-3.6, 0.3, 0.95, 0.5, 1.2, 1.5, 0.38, 2.0, 0.0, sx * 2.2),
                    (-2.6, 0.4, 0.85, 0.62, 1.15, 1.6, 0.45, 2.35, 0.0, sx * 2.25),
                    (2.4, 0.4, 0.85, 0.62, 1.15, 1.6, 0.45, 2.35, 0.0, sx * 2.25),
                    (3.4, 0.3, 0.95, 0.5, 1.2, 1.5, 0.38, 2.0, 0.0, sx * 2.2)], name='sponson')
        for yy in (-1.6, 1.4):
            m.wheel((sx * 2.25, yy, 0.52), 0.52, 0.45)
            m.box((0.3, 0.5, 0.35), (sx * 2.25, yy, 1.0), 'body', 'grafit', name='kolo_vidlice', seam=0)
    m.box((0.5, 0.6, 0.5), (0, -6.6, 1.1), 'body', 'grafit', name='prid_noha', seam=0)
    m.rod((0, -6.6, 1.0), (0, -6.7, 0.42), 0.1, 'body', 'ocel', 6, 'prid_pist')
    m.cyl(0.08, 0.8, (0, -6.7, 0.42), 'X', 'body', 'ocel', 6, name='prid_osa')
    for sx in (-1, 1):
        m.wheel((sx * 0.3, -6.7, 0.42), 0.42, 0.28)
    # čtyři kryty s rotory na ramenech
    names = [('spin', -1, -1), ('spin2', 1, -1), ('spinM1', -1, 1), ('spinM2', 1, 1)]
    for n, sx, sy in names:
        cx, cy = sx * DX, sy * DY
        # ramena: z boku trupu k stěně krytu
        d = math.atan2(sy * 2.8 - cy, sx * 1.6 - cx)
        e1 = (cx + 2.2 * math.cos(d - 0.42), cy + 2.2 * math.sin(d - 0.42))
        e2 = (cx + 2.2 * math.cos(d + 0.42), cy + 2.2 * math.sin(d + 0.42))
        poly = [(sx * 1.5, sy * 1.4), e1, e2, (sx * 1.5, sy * 4.6)]
        V.S.hslab(m, poly, 3.2, 3.85, 0.1, name='rameno', tri=True)
        mx, my = (sx * 1.5 + (e1[0] + e2[0]) / 2) / 2, (sy * 3.0 + (e1[1] + e2[1]) / 2) / 2
        m.team_panel((mx, my, 3.85), (1.1, 0.9), 'z')
        m.box((0.9, 0.25, 0.08), (mx, my + sy * 0.75, 3.87), 'body', 'cerna', name='lamela', seam=0)
        o = math.atan2(-sy, -sx)   # týmové oblouky na vnější straně krytu (pryč od trupu)
        team = ((o - 1.0, o - 0.25), (o + 0.25, o + 1.0))
        fz = V.duct(m, (cx, cy, DZ), RI, RO, DH, 20, team=team, ribs=8, stators=3, stator_a=d)
        m.node(n, (cx, cy, fz))
        V.fan(m, n, (cx, cy, fz), 4, 0.36, RI - 0.14, chord=0.75, pitch=20, tip=0.34, phase=0.4 if sx * sy > 0 else 0.0)
    return m
