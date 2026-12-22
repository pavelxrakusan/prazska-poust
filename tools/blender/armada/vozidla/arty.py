"""Arty: raketomet. Pásový podvozek z dílů tanku, kabina vpředu, otočná raketnice 2x6 zvednutá o 25 stupňů s hydraulickým válcem, zadní podpěry."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector
from _spol import sec, deck, rot_about, rbox, rcyl, rplate, facet, hinges

SPEC = {'typ': 'arty', 'kind': 'veh', 'len': 8.2, 'max_w': 4.6, 'tris': 20000, 'nodes': ['head']}


def build(k, coll=None):
    m = k.Model('arty', coll)
    m.running_gear(scale=0.63, length=8.19 * 0.78)
    # kabina vpředu (klínová, vysoká) a podvozek za ní, plochy s nerovinnými fazetami
    c = m.plate([sec(-3.9, 0.85, 1.05, 0.7, 0.5, 0.9, 1.25),
                 sec(-3.1, 1.3, 1.5, 1.05, 0.45, 1.25, 1.95),
                 sec(-1.9, 1.3, 1.5, 1.2, 0.45, 1.35, 2.1)], name='kabina', tri=False)
    facet(c, 0.7, 0.05)
    c = m.plate([sec(-1.9, 1.3, 1.5, 1.35, 0.45, 1.1, 1.45),
                 sec(3.6, 1.3, 1.5, 1.35, 0.45, 1.1, 1.45),
                 sec(3.95, 1.15, 1.3, 1.15, 0.5, 1.05, 1.35)], name='korba', tri=False)
    facet(c, 1.4, 0.05)
    for sd in (-1, 1):
        deck(m, 1.3, 2.15, -3.2, 3.5, 1.12, side=sd, nose=0.7)
        m.side_shields(2.15 * sd, -2.6, 2.5, 1.02, 0.55, -sd, n=4)
        hinges(m, 2.15, -2.6, 2.5, 1.02, sd, 4, 1)
        m.team_panel((1.78 * sd, 0.4, 1.133), (0.5, 1.4), 'z')
        m.optic((1.49 * sd, -2.5, 1.3), (0.06, 0.9, 0.22), name='okno')
        m.optic((1.3 * sd, -3.2, 1.05), (0.06, 0.4, 0.14), name='stesbina')
        m.light((1.0 * sd, -3.92, 0.95), s=0.3)
        # dýmnice na střeše kabiny
        for i in range(3):
            m.cyl(0.05, 0.22, (0.7 * sd, -2.95 + i * 0.17, 2.2), 'Z', m='cerna', seg=5, name='dymnice')
        # podpěry: hydraulická noha z boku korby na zem, patka na z = 0
        m.rod((1.4 * sd, 3.45, 1.1), (1.95 * sd, 3.95, 0.12), 0.08, m='grafit', name='podpera')
        m.box((0.7, 0.7, 0.1), (1.95 * sd, 3.95, 0.05), m='grafit', name='patka', seam=0)
        m.box((0.5, 0.5, 0.06), (1.95 * sd, 3.95, 0.13), m='ocel', name='patka_ocel', seam=0)
    m.light((0, -3.9, 0.75), s=0.5)
    rbox(m, rot_about(-49, (0, -3.43, 1.66)), (1.3, 0.05, 0.2), (0, -3.43, 1.66), 'body', 'optika', name='celni_sklo', seam=0)
    for sd in (-1, 1):
        rbox(m, rot_about(-49, (0, -3.4, 1.66)), (0.08, 0.07, 0.5), (0.72 * sd, -3.4, 1.66), 'body', 'cerna', name='sloupek', seam=0)
        rbox(m, rot_about(-49, (0, -3.4, 1.66)), (0.08, 0.07, 0.5), (0.24 * sd, -3.4, 1.66), 'body', 'cerna', name='sloupek', seam=0)
    m.box((1.6, 1.1, 0.12), (0, -2.55, 2.1), taper=(0.1, 0.1), name='strecha_kabiny', tri=False)
    m.team_panel((0, -2.55, 2.18), (1.1, 0.7), 'z')
    m.vents(0, 3.1, 1.45, n=3, w=1.0, gap=0.25, along='y')
    m.antenna((-0.6, -2.3, 2.12), 1.8)
    m.cyl(0.14, 0.3, (0.5, 4.0, 1.0), 'Y', m='cerna', seg=6, name='vyfuk')
    m.cyl(0.14, 0.3, (-0.5, 4.0, 1.0), 'Y', m='cerna', seg=6, name='vyfuk')
    # otočná část: točna + pylony + raketnice
    pv = Vector((0, 0.9, 2.6))
    m.node('head', (0, pv.y, 1.45))
    m.cyl(1.3, 0.25, (0, pv.y, 1.55), 'Z', 'head', 'grafit', 20, name='tocna')
    m.cyl(1.1, 0.15, (0, pv.y, 1.7), 'Z', 'head', 'pancir', 16, name='tocna_vrch')
    for sd in (-1, 1):
        m.box((0.22, 1.0, 1.0), (1.15 * sd, pv.y, 2.1), 'head', taper=(0.1, 0.5), ch=0.03, name='pylon')
        m.cyl(0.14, 0.3, (1.28 * sd, pv.y, pv.z), 'X', 'head', 'ocel', 10, name='cep')
    R = rot_about(-25, pv, 'X')
    P = lambda x, y, z: (x, pv.y + y, pv.z + z)
    # kontejner: fazetované bočnice (zkosené hrany i čelo)
    rel = lambda *a, **kw: sec(*a, **kw)
    cont = [sec(-1.97, 0.72, 0.88, 0.76, -0.4, 0.1, 0.4, zs0=-0.2),
            sec(-1.7, 0.85, 1.0, 0.85, -0.48, 0.15, 0.48, zs0=-0.25),
            sec(0.5, 0.85, 1.0, 0.85, -0.48, 0.15, 0.48, zs0=-0.25),
            sec(0.85, 0.75, 0.9, 0.75, -0.42, 0.1, 0.42, zs0=-0.22)]
    rplate(m, R, cont, (0, pv.y, pv.z), name='raketnice', facet_amin=0.6, off=0.04)
    rbox(m, R, (1.76, 0.16, 0.86), P(0, -1.95, 0), mat='grafit', name='celo', seam=0, ch=0.04)
    for i in range(6):
        for j in (-1, 1):
            rcyl(m, R, 0.1, 0.06, P(0.27 * (i - 2.5), -2.04, 0.18 * j), 'Y', mat='cerna', seg=6, name='truba')
    rbox(m, R, (1.5, 2.2, 0.08), P(0, -0.45, 0.47), mat='team', name='team_top', seam=0)
    for sd in (-1, 1):
        rbox(m, R, (0.06, 1.4, 0.4), P(0.98 * sd, -0.5, 0.0), mat='team', name='team_bok', seam=0)
    rbox(m, R, (1.0, 0.6, 0.14), P(0, 0.5, 0.5), name='zadni_kryt', taper=(0.2, 0.3))
    for i in range(4):
        rbox(m, R, (0.8, 0.07, 0.05), P(0, -1.5 + i * 0.3, 0.5), mat='cerna', name='vetrak', seam=0)
    for sd in (-1, 1):
        for yy in (-1.25, 1.25):
            m.box((0.7, 0.3, 0.4), (0.55 * sd, pv.y + yy, 1.82), 'head', 'pancir', taper=(0.1, 0.2), ch=0.04, name='tocna_kryt', tri=False)
    m.box((0.6, 0.8, 0.3), (1.7, 2.9, 1.3), m='pancir', ch=0.04, name='bedna', tri=False)
    # hydraulický válec náměru: grafitové pouzdro + ocelový píst
    for sd in (-1, 1):
        A = Vector((0.6 * sd, pv.y + 0.9, 1.75))
        B = R @ Vector(P(0.6 * sd, -0.7, -0.45))
        m.rod(A, A + (B - A) * 0.55, 0.09, node='head', m='grafit', seg=8, name='valec')
        m.rod(A + (B - A) * 0.5, B, 0.055, node='head', m='ocel', seg=8, name='pist')
    # skříňka a kabel
    m.box((0.35, 0.4, 0.4), (-0.75, pv.y + 1.0, 1.95), 'head', 'cerna', name='skrinka', seam=0)
    m.rod((-0.75, pv.y + 1.0, 2.1), (-1.1, pv.y + 0.2, 2.0), 0.025, node='head', m='cerna', seg=4, name='kabel')
    m.muzzle('usti', R @ Vector(P(0, -2.1, 0)))
    return m
