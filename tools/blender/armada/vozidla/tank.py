"""Tank: lehčí sourozenec htank. Pásy z dílů tanku (zkrácené), vlastní nižší trup, menší věž, jedna hlaveň s úsťovou brzdou."""
from mathutils import Matrix, Vector
import math
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _spol import sec, deck, hinges

SPEC = {'typ': 'tank', 'kind': 'veh', 'len': 9.6, 'max_w': 5.0, 'tris': 20000, 'nodes': ['head', 'usti']}


def build(k, coll=None):
    m = k.Model('tank', coll)
    s = 0.7
    m.running_gear(scale=s, length=8.19 * 0.78)
    # trup: nízký klín
    m.plate([sec(-3.75, 0.75, 0.95, 0.6, 0.45, 0.85, 1.05),
             sec(-2.9, 1.05, 1.3, 0.95, 0.4, 0.95, 1.3),
             sec(-2.0, 1.1, 1.4, 1.1, 0.38, 1.1, 1.5),
             sec(2.4, 1.1, 1.4, 1.1, 0.38, 1.1, 1.5),
             sec(3.4, 1.0, 1.25, 0.95, 0.4, 1.0, 1.4),
             sec(3.55, 0.9, 1.1, 0.9, 0.5, 0.95, 1.3)], name='korba', tri=True)
    for sd in (-1, 1):
        deck(m, 1.3, 2.3, -3.2, 3.15, 1.17, side=sd, nose=0.7)
        m.side_shields(2.3 * sd, -2.5, 2.4, 1.05, 0.58, -sd, n=5)
        hinges(m, 2.3, -2.5, 2.4, 1.05, sd, 5, 1)
        m.team_panel((1.8 * sd, -0.2, 1.175), (0.6, 0.9), 'z')
        m.vents(1.55 * sd, 1.9, 1.2, n=2, w=0.45, gap=0.2, along='y')
        m.light((1.8 * sd, -3.19, 1.08), s=0.28)
    m.light((0, -3.77, 0.92), s=0.6)
    m.box((1.7, 1.9, 0.22), (0, 2.45, 1.55), taper=(0.2, 0.15), shift=(0, 0.1), ch=0.04, name='motor', tri=False)
    m.vents(0, 2.45, 1.67, n=4, w=1.0, gap=0.3, along='y')
    for sd in (-1, 1):
        m.cyl(0.14, 0.3, (0.6 * sd, 3.7, 1.05), 'Y', m='cerna', seg=6, name='vyfuk')
    # věž
    piv = Vector((0, 0.35, 1.5))
    sc = 0.7
    M = Matrix.Translation(piv) @ k.S(sc) @ Matrix.Translation(-k.HTANK_PIVOT)
    m.copy_turret(M, pivot=piv, drop=('dymovnice2', 'zam_opt') + k.GUN)
    m.gun(length=1.1, thick=0.9, M=M)
    m.muzzle('usti', (0, -5.85, 2.6))
    return m
