"""AAV: PVO vůz. Podvozek jako tank, věž jako jeden klín, dva fazetované kontejnery raket se vzpěrami a deskový radar na stožáru."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector
from _spol import sec, deck, rot_about, rbox, rcyl, rplate, facet, hinges

SPEC = {'typ': 'aav', 'kind': 'veh', 'len': 8.0, 'max_w': 4.6, 'tris': 20000, 'nodes': ['head']}


def build(k, coll=None):
    m = k.Model('aav', coll)
    m.running_gear(scale=0.63, length=8.19 * 0.78)
    h = m.plate([sec(-3.9, 0.8, 1.0, 0.65, 0.5, 0.9, 1.2),
                 sec(-3.0, 1.25, 1.45, 1.05, 0.42, 1.1, 1.5),
                 sec(-1.8, 1.3, 1.5, 1.25, 0.4, 1.15, 1.55),
                 sec(3.2, 1.3, 1.5, 1.25, 0.4, 1.15, 1.55),
                 sec(3.85, 1.1, 1.3, 1.05, 0.5, 1.05, 1.4)], name='korba', tri=False)
    facet(h, 1.3, 0.05)
    for sd in (-1, 1):
        deck(m, 1.3, 2.15, -3.2, 3.4, 1.12, side=sd, nose=0.7)
        m.side_shields(2.15 * sd, -2.6, 2.4, 1.02, 0.55, -sd, n=4)
        hinges(m, 2.15, -2.6, 2.4, 1.02, sd, 4, 1)
        m.team_panel((1.78 * sd, -0.8, 1.133), (0.5, 1.2), 'z')
        m.light((1.0 * sd, -3.92, 0.95), s=0.3)
        m.cyl(0.14, 0.3, (0.7 * sd, 3.95, 1.0), 'Y', m='cerna', seg=6, name='vyfuk')
        m.vents(0.8 * sd, 2.3, 1.53, n=3, w=0.3, gap=0.25, along='y')
    m.light((0, -3.92, 0.9), s=0.55)
    m.box((0.6, 0.8, 0.3), (1.7, 2.9, 1.3), m='pancir', ch=0.04, name='bedna', tri=False)
    m.team_panel((0, -2.6, 1.51), (0.9, 0.8), 'z')
    m.antenna((-1.0, 3.0, 1.52), 1.5)
    # věž: jeden klín jako u tanku (nízký nos, plochý vrch)
    pv = Vector((0, 0.5, 1.55))
    m.node('head', pv)
    t = m.plate([sec(-1.3, 0.7, 0.9, 0.55, 1.58, 1.85, 2.1),
                 sec(-0.3, 1.05, 1.2, 0.95, 1.58, 2.0, 2.5),
                 sec(1.2, 1.05, 1.2, 0.95, 1.58, 2.0, 2.5),
                 sec(1.75, 0.9, 1.05, 0.8, 1.58, 1.95, 2.3)], node='head', name='vez', tri=False)
    facet(t, 0.6, 0.05)
    m.cyl(0.95, 0.1, (0, pv.y, 1.6), 'Z', 'head', 'grafit', 18, name='prstenec')
    rbox(m, rot_about(24, (0, -0.75, 2.29)), (0.8, 0.5, 0.05), (0, -0.75, 2.29), 'head', 'optika', name='senzor', seam=0)
    m.team_panel((0, 0.3, 2.5), (0.7, 0.8), 'z', node='head')
    # kontejnery raket po stranách (zvednuté o 40 stupňů), zkosená čela, zapuštěná ústí, vzpěry k věži
    for sd in (-1, 1):
        piv = Vector((1.5 * sd, pv.y, 2.2))
        R = rot_about(-40, piv, 'X')
        P = lambda dx, dy, dz: (piv.x + dx, piv.y + dy, piv.z + dz)
        m.box((0.18, 0.9, 0.6), (1.15 * sd, pv.y, 2.0), 'head', taper=(0.1, 0.4), name='nosnik')
        cont = [sec(-1.17, 0.3, 0.38, 0.3, -0.3, 0.05, 0.3, zs0=-0.15),
                sec(-0.95, 0.36, 0.44, 0.36, -0.36, 0.1, 0.36, zs0=-0.2),
                sec(0.9, 0.36, 0.44, 0.36, -0.36, 0.1, 0.36, zs0=-0.2),
                sec(1.1, 0.3, 0.38, 0.3, -0.3, 0.05, 0.3, zs0=-0.15)]
        rplate(m, R, cont, tuple(piv), name='kontejner', facet_amin=0.5, off=0.035)
        rbox(m, R, (0.7, 0.14, 0.6), P(0, -1.2, 0), mat='grafit', name='celo', seam=0, ch=0.04)
        for i in (-1, 1):
            for j in (-1, 1):
                rcyl(m, R, 0.1, 0.06, P(0.17 * i, -1.23, 0.14 * j), 'Y', mat='cerna', seg=6, name='usti_zapustene')
                rcyl(m, R, 0.125, 0.04, P(0.17 * i, -1.3, 0.14 * j), 'Y', mat='ocel', seg=8, name='viceko')
        rbox(m, R, (0.5, 1.4, 0.05), P(0, -0.1, 0.36), mat='team', name='team_kont', seam=0)
        rbox(m, R, (0.6, 0.35, 0.1), P(0, 0.85, 0.2), name='kryt', taper=(0.2, 0.2))
        rbox(m, R, (0.66, 0.22, 0.06), P(0, -1.2, 0.34), name='kryt_cela', taper=(0.0, 0.5), ch=0.03)
        a = Vector((1.1 * sd, pv.y + 0.9, 1.75))
        b = R @ (piv + Vector((0, 0.4, -0.33)))
        m.rod(a, b, 0.07, node='head', m='grafit', seg=6, name='vzpera')
    # radar: obdélníková deska s rámem a mřížkou lamel na stožáru
    my = 1.0
    m.cyl(0.2, 0.2, (0, my, 2.5), 'Z', 'head', 'pancir', 8, name='stozar_pata')
    m.rod((0, my, 2.5), (0, my, 3.3), 0.07, node='head', m='grafit', seg=6, name='stozar')
    C = Vector((0, my, 3.45))
    Rd = rot_about(-15, C, 'X')
    pan = [[(-0.62, -0.06, -0.32), (0.62, -0.06, -0.32), (0.62, -0.06, 0.32), (-0.62, -0.06, 0.32)],
           [(-0.7, -0.02, -0.4), (0.7, -0.02, -0.4), (0.7, -0.02, 0.4), (-0.7, -0.02, 0.4)],
           [(-0.7, 0.06, -0.4), (0.7, 0.06, -0.4), (0.7, 0.06, 0.4), (-0.7, 0.06, 0.4)]]
    rplate(m, Rd, pan, tuple(C), name='radar', seam=0.03)
    rbox(m, Rd, (1.5, 0.08, 0.9), tuple(C + Vector((0, 0.1, 0))), mat='grafit', name='radar_ram', seam=0)
    for i in range(6):
        rbox(m, Rd, (1.1, 0.03, 0.05), tuple(C + Vector((0, -0.075, -0.25 + i * 0.1))), mat='cerna', name='radar_lamela', seam=0)
    m.rod((0, my, 3.0), (0, my, 3.4), 0.06, node='head', m='grafit', seg=6, name='radar_ocep')
    return m
