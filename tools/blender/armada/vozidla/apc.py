"""APC: pásový transportér pro 5 vojáků. Pásy z dílů tanku, členěná klínová korba s přídavnými panely, dělená zadní rampa, malá věž s kanonem a RWS."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector
from _spol import sec, deck, hinges, facet

SPEC = {'typ': 'apc', 'kind': 'veh', 'len': 8.0, 'max_w': 4.6, 'tris': 20000, 'nodes': ['head', 'usti']}


def build(k, coll=None):
    m = k.Model('apc', coll)
    m.running_gear(scale=0.63, length=8.19 * 0.78)
    # korba: klínový předek, vysoký střed, šikmé boky; velké plochy dostanou nerovinné fazety
    h = m.plate([sec(-3.75, 0.8, 1.0, 0.8, 0.5, 0.9, 1.3, zs0=0.7),
                 sec(-2.8, 1.3, 1.5, 1.35, 0.45, 1.35, 2.0, zs0=0.9),
                 sec(-1.9, 1.35, 1.58, 1.3, 0.42, 1.5, 2.3, zs0=0.9),
                 sec(2.9, 1.35, 1.58, 1.3, 0.42, 1.5, 2.3, zs0=0.9),
                 sec(3.6, 1.2, 1.45, 1.2, 0.5, 1.4, 2.15, zs0=0.9)], name='korba', tri=False)
    facet(h, 1.4, 0.05)
    # zadní rampa dělená na dva panely s panty a zámkem
    for sd in (-1, 1):
        a, b = 0.03 * sd, 1.15 * sd
        m.plate([[(a, 3.6, 0.55), (b, 3.6, 0.55), (b - 0.1 * sd, 3.62, 2.05), (a, 3.62, 2.05)],
                 [(a, 3.85, 0.62), (b, 3.85, 0.62), (b - 0.05 * sd, 3.8, 1.95), (a, 3.8, 1.95)]], name='rampa', tri=False)
        m.team_panel((0.6 * sd, 3.84, 1.0), (0.8, 0.6), '-y')
        for z in (0.85, 1.7):
            m.cyl(0.06, 0.28, (1.17 * sd, 3.83, z), 'Z', m='cerna', seg=6, name='pant')
        m.cyl(0.13, 0.3, (0.8 * sd, 3.95, 0.9), 'Y', m='cerna', seg=5, name='vyfuk') if False else None
    m.box((0.14, 0.1, 0.34), (0, 3.84, 1.3), m='cerna', name='zamek', seam=0)
    for sd in (-1, 1):
        m.optic((0.6 * sd, 3.81, 1.7), (0.34, 0.05, 0.2), name='pruzor_dveri')
        m.box((0.06, 0.08, 0.5), (0.2 * sd, 3.85, 1.2), m='cerna', name='madlo', seam=0)
        m.cyl(0.1, 0.12, (0.6 * sd, -3.78, 0.72), 'Y', m='ocel', seg=6, name='tazne_oko')
    m.box((0.6, 0.8, 0.3), (1.75, 2.9, 1.3), m='pancir', ch=0.04, name='bedna', tri=False)
    for sd in (-1, 1):
        deck(m, 1.3, 2.15, -3.2, 3.5, 1.12, side=sd, nose=0.7)
        m.side_shields(2.15 * sd, -2.6, 2.5, 1.02, 0.55, -sd, n=4)
        hinges(m, 2.15, -2.6, 2.5, 1.02, sd, 4, 1)
        m.team_panel((1.68 * sd, 0.3, 1.133), (0.5, 1.2), 'z')
        # předsazené přídavné panely na bocích nad pásy
        for y in (-2.35, -0.9, 0.55):
            m.box((0.16, 1.3, 0.72), (1.52 * sd, y, 1.22), taper=(0.0, 0.0), ch=0.05, name='pridavny_panel', tri=False)
        m.team_panel((1.6 * sd, 0.55, 1.22), (0.7, 0.35), 'x')
        # šikmé horní moduly s mezerami a šrouby
        for y, L in ((-1.65, 0.8), (0.3, 0.8), (1.95, 0.42)):
            m.box((0.16, L, 0.62), (1.55 * sd, y, 1.8), taper=(0.5, 0.0), name='modul', tri=False)
            for dy in (-L * 0.35, L * 0.35):
                m.cyl(0.035, 0.06, (1.61 * sd, y + dy, 1.9), 'X', m='ocel', seg=5, name='sroub')
        # průzory se šikmými rámečky
        for y in (-0.6, 1.2, 2.6):
            m.box((0.1, 0.85, 0.34), (1.5 * sd, y, 1.78), taper=(0.0, 0.2), ch=0.03, name='ramecek', seam=0)
            m.optic((1.55 * sd, y, 1.78), (0.06, 0.6, 0.16), name='pruzor')
        m.light((1.0 * sd, -3.78, 0.9), s=0.3)
        m.cyl(0.13, 0.3, (0.8 * sd, 3.7, 0.5), 'Y', m='cerna', seg=5, name='vyfuk')
    m.light((0, -3.77, 1.1), s=0.55)
    # střecha: poklopy pro výsadek, ventilace, týmová plocha
    for y in (1.1, 2.0):
        for sd in (-1, 1):
            m.box((0.8, 0.7, 0.14), (0.7 * sd, y, 2.32), taper=(0.15, 0.15), name='poklop', seam=0)
            m.cyl(0.04, 0.5, (0.7 * sd, y + 0.37, 2.34), 'X', m='cerna', seg=5, name='pant_poklopu')
            m.box((0.14, 0.14, 0.14), (0.7 * sd, y, 2.43), m='cerna', name='periskop', seam=0)
            m.optic((0.7 * sd, y - 0.07, 2.45), (0.1, 0.04, 0.06), name='periskop_opt')
    m.team_panel((0, 1.55, 2.3), (0.5, 2.6), 'z')
    m.antenna((1.0, 3.0, 2.27), 1.2)
    # věž
    piv = Vector((0, -1.15, 2.2))
    M = Matrix.Translation(piv) @ k.S(0.5) @ Matrix.Translation(-k.HTANK_PIVOT)
    m.copy_turret(M, pivot=piv, drop=('dymovnice', 'dymovnice2', 'zam_opt', 'anteny', 'vencik') + k.GUN)
    m.gun(length=0.6, thick=0.8, M=M)
    m.muzzle('usti', (0, -3.45, 3.1))
    return m
