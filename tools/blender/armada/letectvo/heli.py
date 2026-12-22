"""Bitevní vrtulník (heli) v3, sci-fi gunship v jazyce dronu a tanku: klínový obrněný trup jako věž tanku, úzký
fazetovaný tandemový kokpit, dva velké rotory v kruhových krytech po stranách (na pylonech s čepy), krátká křídla
s kontejnery raket, kanon pod nosem na otočné hlavě, vyklopené kýlovky s týmovými pruhy, čtyři krátké nohy na z = 0.
Uzly: spin = levý hlavní rotor (osa Z, střed (−4,4; 0,9; 2,73)), spin2 = pravý hlavní rotor (osa Z, (4,4; 0,9; 2,73)),
head = kanonová hlava pod nosem (pivot (0; −4,7; 0,85), otáčí se kolem Z), usti = ústí kanonu."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol as S
import _spol_v3 as V

SPEC = {'typ': 'heli', 'kind': 'air', 'len': 15.0, 'max_w': 13.0, 'tris': 12000, 'nodes': ['spin', 'spin2', 'head', 'usti']}

#        y     hb    zb    hw    zc    zc2   hu    zt    ridge
TRUP = [(-6.1, 0.3, 1.25, 0.55, 1.4, 1.52, 0.3, 1.68, 0.02),
        (-5.2, 0.5, 1.0, 0.9, 1.3, 1.5, 0.48, 1.95, 0.04),
        (-3.4, 0.62, 0.9, 1.15, 1.35, 1.7, 0.62, 2.35, 0.06),
        (-1.2, 0.85, 0.85, 1.55, 1.4, 1.95, 0.85, 2.7, 0.1),
        (1.8, 0.88, 0.85, 1.6, 1.4, 2.0, 0.9, 2.8, 0.1),
        (3.8, 0.7, 1.0, 1.35, 1.5, 1.95, 0.72, 2.6, 0.08),
        (5.2, 0.28, 1.45, 0.6, 1.75, 2.0, 0.38, 2.35, 0.04)]
OCAS = [(4.8, 0.24, 1.6, 0.42, 1.8, 1.95, 0.3, 2.35, 0.03), (7.0, 0.12, 1.95, 0.24, 2.05, 2.12, 0.14, 2.3, 0.02)]
MOTOR = [(-1.0, 0.62, 2.55, 0.82, 2.75, 2.95, 0.5, 3.2, 0.05),
         (0.9, 0.72, 2.6, 0.95, 2.8, 3.05, 0.58, 3.4, 0.08),
         (3.0, 0.62, 2.4, 0.8, 2.6, 2.85, 0.48, 3.15, 0.06),
         (4.4, 0.4, 2.2, 0.5, 2.35, 2.5, 0.28, 2.7, 0.03)]
K1 = [(-5.0, 0.18, 1.8, 2.0, 0.05), (-4.5, 0.4, 1.85, 2.45, 0.14), (-3.8, 0.46, 1.95, 2.6, 0.16), (-3.2, 0.4, 2.1, 2.55, 0.14)]
K2 = [(-3.1, 0.38, 2.2, 2.65, 0.12), (-2.6, 0.5, 2.25, 3.0, 0.18), (-1.7, 0.54, 2.4, 3.1, 0.18), (-1.0, 0.44, 2.55, 2.95, 0.14)]
DX, DY, DZ, RI, RO, DH = 4.4, 0.9, 2.45, 1.85, 2.1, 1.0


def build(k, coll=None):
    m = k.Model('heli', coll)
    V.wedge(m, TRUP, name='trup')
    V.wedge(m, OCAS, name='ocas')
    V.wedge(m, MOTOR, name='motor_blok')
    S.canopy(m, K1)
    S.canopy(m, K2)
    # motorový blok: lamely, výfuky, poklop, antény
    m.vents(0, 1.0, 3.42, n=4, w=0.5, gap=0.22)
    for sx in (-1, 1):
        m.box((0.36, 0.1, 0.32), (sx * 0.55, -1.05, 2.95), 'body', 'cerna', name='sani', seam=0)
        m.cyl(0.2, 0.5, (sx * 0.38, 4.55, 2.5), 'Y', 'body', 'grafit', 8, name='vyfuk')
        m.cyl(0.14, 0.1, (sx * 0.38, 4.82, 2.5), 'Y', 'body', 'cerna', 8, name='vyfuk_c')
        # svislý pás trupu: krycí panely, lamely, schůdky
        S.dvirka_v(m, sx, sx * 1.58, 0.3, 1.7, 0.9, 0.45, 9 * sx)
        m.vents(sx * 1.53, 2.6, 1.7, n=3, w=0.1, gap=0.16)
        m.box((0.06, 0.45, 0.05), (sx * 1.07, -3.0, 1.55), 'body', 'ocel', name='schudek', seam=0)
    S.hatch(m, 0.0, 3.35, 3.16, 0.18)
    for sx in (-1, 1):   # dýmnice jako na věži tanku
        m.box((0.3, 0.75, 0.3), (sx * 0.98, 2.0, 2.85), 'body', 'grafit', name='dymnice', seam=0)
        for i in range(3):
            m.cyl(0.075, 0.3, (sx * 1.13, 1.75 + i * 0.25, 2.95), 'X', 'body', 'cerna', 8, name='dymnice_t',
                  rot=V.Matrix.Rotation(sx * -0.5, 4, 'Y'))
    m.antenna((0.35, 2.2, 3.25), 1.3)
    m.antenna((-0.3, -0.6, 3.2), 0.8)
    # nos: úzká tyrkysová lišta světel a optika
    m.light((0, -6.13, 1.46), s=0.16)
    for sx in (-1, 1):
        m.optic((sx * 0.8, -5.3, 1.42), (0.05, 0.5, 0.08), name='optika_nos')
    # ocas: vyklopené kýlovky s týmovými pruhy, lišta světel
    prof = [(5.3, 2.1), (7.0, 2.1), (7.55, 3.55), (6.6, 3.6)]
    pt = [(6.15, 2.7), (7.05, 2.7), (7.3, 3.3), (6.55, 3.33)]
    for sx in (-1, 1):
        V.fin(m, prof, 0.12, 2.1, 28, 0.16, sx, name='kyl')
        V.fin(m, pt, 0.12, 2.1, 28, 0.03, sx, mat='team', name='team_kyl', off=0.095, tri=False)
        V.fin(m, pt, 0.12, 2.1, 28, 0.03, sx, mat='team', name='team_kyl', off=-0.095, tri=False)
    m.light((0, 7.02, 2.15), s=0.08)
    # krátká křídla s kontejnery raket
    for sx in (-1, 1):
        poly = [(sx * 0.9, -2.7), (sx * 3.7, -2.35), (sx * 3.7, -0.85), (sx * 0.9, -0.35)]
        S.hslab(m, poly, 1.72, 1.98, 0.12, name='kridlo', tri=True)
        m.team_panel((sx * 2.55, -1.55, 1.98), (1.3, 0.75), 'z')
        for xx in (2.15, 3.2):
            V.launcher(m, sx * xx, -1.55, 1.42, 2.1, 0.72, 0.56, 2, 2)
            m.box((0.2, 0.5, 0.12), (sx * xx, -1.55, 1.74), 'body', 'grafit', name='zaves', seam=0)
        m.optic((sx * 3.6, -1.6, 1.85), (0.04, 0.5, 0.08), name='svetlo_kridlo')
    # pylony krytů s čepy
    for sx in (-1, 1):
        poly = [(sx * 1.1, 0.0), (sx * 2.5, 0.25), (sx * 2.5, 1.55), (sx * 0.95, 1.9)]
        S.hslab(m, poly, 2.15, 2.6, 0.1, name='pylon', tri=True)
        m.team_panel((sx * 1.75, 0.95, 2.6), (0.9, 0.9), 'z')
        m.cyl(0.36, 0.6, (sx * 2.3, DY, 2.38), 'X', 'body', 'grafit', 10, name='cep')
        m.cyl(0.42, 0.12, (sx * 2.05, DY, 2.38), 'X', 'body', 'ocel', 10, name='cep_krouzek')
    # kryty a rotory: spin vlevo, spin2 vpravo
    for n, sx in (('spin', -1), ('spin2', 1)):
        o = 0.0 if sx < 0 else 3.14159
        team = ((0.3 + o, 1.3 + o), (1.85 + o, 2.85 + o))
        fz = V.duct(m, (sx * DX, DY, DZ), RI, RO, DH, 20, team=team, ribs=8, stators=3, stator_a=0.5)
        m.node(n, (sx * DX, DY, fz))
        V.fan(m, n, (sx * DX, DY, fz), 4, 0.34, RI - 0.13, chord=0.7, pitch=20, tip=0.32, phase=0.4 if sx < 0 else 0.0)
    # nohy na z = 0
    for sx in (-1, 1):
        V.leg(m, (sx * 0.5, -3.2, 1.15), (sx * 1.0, -3.4, 0.0), 0.13, pad=0.3)
        V.leg(m, (sx * 0.6, 2.6, 1.1), (sx * 1.35, 2.8, 0.0), 0.14, pad=0.32)
    # kanon pod nosem (head)
    m.cyl(0.34, 0.24, (0, -4.7, 0.92), 'Z', 'body', 'grafit', 12, name='lafeta')
    m.node('head', (0, -4.7, 0.85))
    m.box((0.62, 0.85, 0.42), (0, -4.75, 0.6), 'head', 'pancir', taper=(0.25, 0.2), name='hlava', tri=True)
    m.box((0.5, 0.1, 0.3), (0, -5.2, 0.58), 'head', 'grafit', name='hlava_celo', seam=0)
    m.optic((0.25, -5.0, 0.72), (0.05, 0.3, 0.07), name='hlava_opt')
    m.cyl(0.1, 0.55, (0, -5.45, 0.52), 'Y', 'head', 'ocel', 8, name='plast')
    m.cyl(0.085, 1.7, (0, -6.4, 0.52), 'Y', 'head', 'grafit', 8, name='hlaven')
    m.box((0.26, 0.34, 0.2), (0, -7.25, 0.52), 'head', 'cerna', name='brzda', seam=0)
    m.box((0.32, 0.06, 0.08), (0, -7.25, 0.52), 'head', 'grafit', name='brzda_zebro', seam=0)
    m.muzzle('usti', (0, -7.42, 0.52), 'head')
    return m
