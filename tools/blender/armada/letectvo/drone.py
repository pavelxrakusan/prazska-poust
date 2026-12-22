"""Průzkumný dron (drone): čtyřrotor s pancéřovaným trupem, rotory v kruhových krytech, senzorová koule, nožky na z = 0.
Rotory (všechny osa Z, 2 listy, poloměr 0,9, střed ve výšce z = 1,75): spin = vlevo vpředu (−1,95; −1,95), spinM1 = vpravo vpředu (1,95; −1,95),
spinM2 = vlevo vzadu (−1,95; 1,95), spinM3 = vpravo vzadu (1,95; 1,95). Bez zbraní."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol as S

SPEC = {'typ': 'drone', 'kind': 'air', 'len': 6.0, 'max_w': 6.0, 'tris': 7000, 'nodes': ['spin', 'spinM1', 'spinM2', 'spinM3']}
C = 1.95
KAB = [(-1.5, 0.25, 1.4, 1.55, 0.05), (-1.15, 0.45, 1.45, 1.8, 0.12), (-0.6, 0.42, 1.5, 1.85, 0.12), (-0.3, 0.35, 1.55, 1.85, 0.1)]


def build(k, coll=None):
    m = k.Model('drone', coll)
    S.fus(m, [(-1.8, 0.2, 0.95, 1.2, 0.08), (-1.2, 0.6, 0.8, 1.55, 0.2), (0.0, 0.85, 0.75, 1.65, 0.3), (1.2, 0.7, 0.8, 1.55, 0.25),
              (1.9, 0.3, 0.95, 1.3, 0.1)], name='trup')
    S.canopy(m, KAB)
    for sx in (-1, 1):
        S.dvirka_v(m, sx, sx * 0.84, 0.3, 1.2, 0.7, 0.4, 8)
    m.box((0.9, 1.0, 0.3), (0, 0.8, 1.7), 'body', 'grafit', taper=(0.3, 0.2), name='mechanika')
    m.team_panel((-0.4, 0.2, 1.64), (0.35, 0.8), 'z')
    m.team_panel((0.4, 0.2, 1.64), (0.35, 0.8), 'z')
    m.vents(0, 0.8, 1.84, n=3, w=0.4, gap=0.2)
    S.hatch(m, 0.0, 1.45, 1.55, 0.18)
    S.flares(m, 0.0, 0.2, 1.63, 3, along='x') if False else None
    # senzorová koule pod nosem
    m.box((0.5, 0.5, 0.3), (0, -1.15, 0.85), 'body', 'pancir', name='drzak', seam=0)
    S.sensor(m, (0, -1.15, 0.5), 0.36)
    # čtyři kryty a rotory
    names = [('spin', -C, -C), ('spinM1', C, -C), ('spinM2', -C, C), ('spinM3', C, C)]
    for n, x, y in names:
        sx = 1 if x > 0 else -1
        sy = 1 if y > 0 else -1
        S.tube(m, (x, y, 1.65), 1.05, 0.95, 0.5, 24, 'body', 'pancir', 'kryt')
        for i in range(8):
            a = i * 0.7854 + 0.39
            m.box((0.12, 0.12, 0.3), (x + 1.04 * __import__('math').cos(a), y + 1.04 * __import__('math').sin(a), 1.65), 'body', 'cerna' if i % 2 else 'grafit', name='kryt_zebro', seam=0)
        poly = [(sx * 0.5, y * 0.35), (sx * (C - 0.5), y * 0.95 - sy * 0.25), (sx * (C - 0.5), y * 0.95 + sy * 0.25), (sx * 0.5, y * 0.35 + sy * 0.4)]
        S.hslab(m, poly, 1.05, 1.4, 0.15, name='rameno', tri=True)
        m.team_panel((sx * 1.15, y * 0.62, 1.4), (0.5, 0.35), 'z')
        m.box((2 * 0.95, 0.1, 0.08), (x, y, 1.5), 'body', 'grafit', name='pricka', seam=0)
        m.box((0.1, 2 * 0.95, 0.08), (x, y, 1.5), 'body', 'grafit', name='pricka', seam=0)
        m.rod((sx * 1.1, y * 0.6, 1.2), (sx * 1.3, y * 0.78, 0.12), 0.07, 'body', 'ocel', 6, 'nozka')
        m.cyl(0.16, 0.12, (sx * 1.3, y * 0.78, 0.06), 'Z', 'body', 'grafit', 8, name='pata')
        m.cyl(0.05, 0.2, (x, y + sy * 1.0, 1.65), 'Y', 'body', 'cerna', 6, name='osvetleni') if False else None
        m.node(n, (x, y, 1.75))
        S.rotor(m, n, (x, y, 1.75), 'Z', 2, 0.15, 0.9, 0.2, hub=0.16, hub_len=0.25, tip=0.35, th=0.04)
    m.light((0, -1.78, 1.08), s=0.08)
    m.antenna((0, 1.6, 1.4), 1.1)
    return m
