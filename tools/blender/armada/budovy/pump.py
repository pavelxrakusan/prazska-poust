"""Čerpací stanice vody (pump): vysoká pancéřová nádrž s týmovým víkem a modrou kapkou (optika), strojovna s čerpadly a ventily,
potrubí, ležaté zásobní nádrže, plnicí místo pro cisterny s výstražnými pruhy."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _spol_a import *  # noqa

SPEC = {'typ': 'pump', 'kind': 'bld', 'len': 13, 'max_w': 13, 'max_h': 12, 'tris': 10000, 'nodes': []}


def build(k, coll=None):
    m = k.Model('pump', coll)
    z = SLAB
    tile_pad(m, 0, 0, 13, 13, step=3.25)
    # hlavní nádrž
    tx, ty = -2.6, 2.6
    drum(m, tx, ty, z, 2.9, 6.0, 12, 3, cap=1.0, cap_r=0.7, name='nadrz', tri=False)
    zt = z + 6.0
    m.cyl(1.8, 0.08, (tx, ty, zt - 0.04), 'Z', 'body', 'team', 12, name='tym_kruh')
    m.cyl(0.55, 0.4, (tx, ty, zt + 0.15), 'Z', 'body', 'ocel', 8, name='stojan')
    drop(m, tx, ty, zt + 0.3, 0.75)
    # prstence a lamely na nádrži
    for i in range(3):
        a = i * 2 * math.pi / 3 + math.pi / 12
        m.rod((tx + math.cos(a) * 2.75, ty + math.sin(a) * 2.75, z + 0.4), (tx + math.cos(a) * 2.75, ty + math.sin(a) * 2.75, z + 5.2), 0.05, 'body', 'cerna', 5, 'zebrik')
    win_row(m, (tx - 0.6, ty - 2.78, z + 3.5), 2, 1.2, 0.3, 0.8, '-y')
    louvre(m, tx, ty - 2.76, z + 1.0, 5, 1.5, 0.25, '-y')
    # strojovna
    blk(m, 3.0, -1.6, z, 5.6, 4.4, 2.8, ch=0.7, ft=0.5, nx=2, ny=2, name='strojovna', tri=True)
    door(m, 3.0, -3.8, z, 2.2, 2.2, lamel=False)
    win_row(m, (5.8, -1.6, z + 1.8), 2, 1.6, 1.1, 0.5, 'x')
    win_row(m, (0.2, -1.6, z + 1.8), 1, 1.2, 1.1, 0.5, '-x')
    m.team_panel((3.0, -1.9, z + 2.795), (3.0, 1.2), 'z')
    m.team_panel((5.8, -2.8, z + 0.8), (1.4, 0.5), 'x')
    m.vents(3.0, -0.65, z + 2.795, n=3, w=2.0, gap=0.3)
    # potrubí k nádrži a ventily
    pipe(m, (0.2, 0.2, z + 1.3), (-0.2, 0.2, z + 1.3), 0.3)
    pipe(m, (0.0, 0.2, z + 1.3), (0.0, 2.6, z + 1.3), 0.3)
    pipe(m, (-0.4, 2.6, z + 1.3), (0.0, 2.6, z + 1.3), 0.3)
    for y in (0.7, 1.7):
        m.cyl(0.07, 0.6, (0.0, y, z + 1.65), 'Z', 'body', 'ocel', 6, name='ventil_stonek')
        m.cyl(0.32, 0.1, (0.0, y, z + 2.0), 'Z', 'body', 'zluta', 10, name='ventil_kolo')
    # ležaté zásobní nádrže
    for x in (-0.8, 2.2, 5.0):
        hdrum(m, x, 4.8, z + 1.0, 1.0, 3.6, 10, name='zasobnik')
        for dy in (-1.2, 1.2):
            blk(m, x, 4.8 + dy, z, 1.4, 0.5, 0.9, ch=0.1, mat='grafit', name='sedlo', seam=0)
    for x in (-0.8, 2.2, 5.0):
        m.box((0.5, 1.0, 0.04), (x, 4.8, z + 2.0 - 0.01), 'body', 'team', name='tym_pas', seam=0)
    # plnicí místo
    blk(m, -3.0, -4.6, z, 5.0, 3.2, 0.12, ch=0.05, mat='grafit', name='plnici_misto', seam=0)
    hazard(m, -5.5, -0.5, -6.2, z + 0.06, 0.2, 10, face_t=0.1)
    m.cyl(0.08, 1.4, (-1.0, -4.4, z + 0.75), 'Z', 'body', 'ocel', 6, name='vyvod')
    m.rod((-1.0, -4.4, z + 1.4), (-1.9, -4.4, z + 1.3), 0.05, 'body', 'cerna', 5, 'hadice')
    rws_at(m, (5.4, -5.2, z), 0)
    blk(m, 5.4, -5.2, z, 1.8, 1.8, 1.0, ch=0.3, name='podstavec', tri=True)
    m.antenna((1.4, -0.2, z + 2.78), 2.6)
    # členitost
    for x in (1.7, 4.3):
        rib(m, 'y', -3.8, x, -1, z, z + 2.6)
    rail(m, (1.2, -2.5), (4.8, -2.5), z + 2.8, 0.85)
    pipe_run(m, (0.4, 0.72, z + 0.9), (5.6, 0.72, z + 0.9), 0.12, 'grafit', 5)
    pipe_run(m, (0.4, 0.68, z + 1.7), (5.6, 0.68, z + 1.7), 0.09, 'ocel', 0)
    for lx, ly in ((-5.8, -5.8), (5.8, -5.8), (5.8, 5.8)):
        lamp(m, lx, ly, z, 2.8, -1)
    return m
