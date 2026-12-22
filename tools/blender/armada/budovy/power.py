"""Elektrárna (power): reaktorový válec s tyrkysovým jádrem a týmovým kruhem na víku, dva chladiče s ventilátory (levý je uzel spin),
kabely, řadová transformovna, řídicí stanoviště s vraty. Čitelné shora: svítící jádro uprostřed."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _spol_a import *  # noqa

SPEC = {'typ': 'power', 'kind': 'bld', 'len': 18, 'max_w': 18, 'max_h': 12, 'tris': 16000, 'nodes': ['spin']}


def build(k, coll=None):
    m = k.Model('power', coll)
    z = SLAB
    tile_pad(m, 0, 0, 18, 18, step=3.6)
    # reaktor
    rx, ry = 0.0, 2.0
    drum(m, rx, ry, z, 3.6, 5.6, 12, 2, cap=1.1, cap_r=0.72, name='reaktor', tri=False)
    zt = z + 5.6
    m.cyl(2.35, 0.08, (rx, ry, zt - 0.04), 'Z', 'body', 'team', 12, name='tym_kruh')
    m.cyl(1.55, 0.35, (rx, ry, zt + 0.1), 'Z', 'body', 'ocel', 12, name='jadro_rám')
    m.cyl(1.25, 0.5, (rx, ry, zt + 0.25), 'Z', 'body', 'optika', 12, name='jadro')
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        m.rod((rx + math.cos(a) * 1.3, ry + math.sin(a) * 1.3, zt + 0.2), (rx + math.cos(a) * 1.3, ry + math.sin(a) * 1.3, zt + 1.6), 0.07, 'body', 'cerna', 5, 'tyc')
    m.cyl(0.18, 0.2, (rx, ry, zt + 1.7), 'Z', 'body', 'optika', 8, name='majak')
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        m.rod((rx + math.cos(a) * 1.3, ry + math.sin(a) * 1.3, zt + 1.6), (rx, ry, zt + 1.7), 0.05, 'body', 'cerna', 5, 'vzpera')
    # tyrkysové pásy na reaktoru
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 12 * 0
        for dz in (2.0, 3.4):
            pass
    win_row(m, (-1.4, ry - 3.4, z + 2.7), 2, 1.4, 0.9, 0.45, '-y')
    win_row(m, (3.4, ry - 1.0, z + 2.7), 1, 1.0, 0.9, 0.45, 'x')
    win_row(m, (-3.4, ry - 1.0, z + 2.7), 1, 1.0, 0.9, 0.45, '-x')
    louvre(m, 0, ry - 3.43, z + 0.9, 4, 1.8, 0.22, '-y')
    # chladiče s ventilátory
    for sx, spin in ((-1, True), (1, False)):
        cx, cy = sx * 6.6, 2.0
        blk(m, cx, cy, z, 4.2, 7.0, 3.6, ch=0.6, nx=2, ny=3, name='chladic', tri=True)
        louvre(m, cx + sx * 2.1, cy, z + 0.9, 7, 4.0, 0.28, 'x' if sx > 0 else '-x')
        m.team_panel((cx + sx * 2.1, cy, z + 3.0), (3.5, 0.5), 'x' if sx > 0 else '-x')
        top = z + 3.6
        for dy in (-1.7, 1.7):
            drum(m, cx, cy + dy, top, 1.4, 0.55, 10, 1, cap=0.0, name='ventilator_kryt', seam=0.04)
            if spin and dy == -1.7:
                m.node('spin', (cx, cy + dy, top + 0.5))
                fan(m, cx, cy + dy, top + 0.5, 1.2, 'spin')
            else:
                fan(m, cx, cy + dy, top + 0.5, 1.2)
            m.cyl(0.5, 0.06, (cx, cy + dy, top + 0.3), 'Z', 'body', 'cerna', 8, name='ventilator_dno')
    # kabely a trubky mezi reaktorem a chladiči
    for sx in (-1, 1):
        for dz, dy in ((1.6, -0.8), (2.4, 0.8)):
            m.rod((sx * 3.5, 2.0 + dy, z + dz), (sx * 4.5, 2.0 + dy, z + dz), 0.22, 'body', 'grafit', 8, 'kabel')
    # řídicí stanoviště vpředu
    blk(m, 0, -5.6, z, 8.0, 4.0, 3.2, ch=0.8, ft=0.6, nx=3, ny=2, name='stanoviste', tri=True)
    door(m, 0, -7.6, z, 2.6, 2.3)
    win_row(m, (-3.0, -7.6, z + 2.4), 2, 1.8, 1.3, 0.35, '-y')
    win_row(m, (1.2, -7.6, z + 2.4), 2, 1.8, 1.3, 0.35, '-y')
    m.team_panel((0, -5.4, z + 3.195), (4.0, 1.6), 'z')
    m.vents(2.5, -5.3, z + 3.2, n=4, w=1.2, gap=0.3)
    m.team_panel((4.0, -5.6, z + 1.6), (2.5, 0.9), 'x')
    # blesková anténa
    m.antenna((-3.0, -4.6, z + 3.18), 4.5)
    # transformovna vzadu
    for i, x in enumerate((-5.0, 0.0, 5.0)):
        blk(m, x, 7.2, z, 3.2, 2.2, 2.0, ch=0.45, nx=2, name='transformator', tri=True)
        for dx in (-0.8, 0.0, 0.8):
            m.cyl(0.12, 0.8, (x + dx, 7.2, z + 2.4), 'Z', 'body', 'cerna', 6, name='izolator')
            m.cyl(0.2, 0.12, (x + dx, 7.2, z + 2.0), 'Z', 'body', 'ocel', 8, name='izolator_pata')
        m.team_panel((x, 6.1, z + 1.3), (1.6, 0.7), '-y')
        m.light((x, 6.1, z + 0.5), s=0.35)
    for sx in (-1, 1):
        m.rod((sx * 2.5, 7.2, z + 2.8), (sx * 5.0 - sx * 0.0, 7.2, z + 2.8), 0.05, 'body', 'cerna', 5, 'vodic')
    rws_at(m, (7.4, -6.8, z), 0)
    blk(m, 7.4, -6.8, z, 1.8, 1.8, 1.0, ch=0.3, name='podstavec', tri=True)
    # členitost
    for sx in (-1, 1):
        for dx in (-1.2, 1.2):
            buttress(m, 'y', -1.5, sx * 6.6 + dx, -1, z, 3.0, 0.7, 0.9)
    ladder(m, 4.0, -6.4, z, z + 3.0, 'x')
    for x in (-2.0, 2.0):
        pipe_run(m, (x, -3.6, z + 0.7), (x, -0.5, z + 0.7), 0.13, 'grafit', 0)
    for lx, ly in ((-8.3, -8.3), (8.3, -8.3), (-8.3, 8.3), (8.3, 8.3)):
        lamp(m, lx, ly, z, 3.0, -1)
    smoke_at(m, (-2.6, -6.2, z + 3.18), -1)
    tank_hatch(m, (2.6, -6.4, z + 3.18), 0.9, 0.9)
    return m
