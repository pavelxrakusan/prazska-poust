"""Kasárna (barracks): dlouhá pancéřová ubikace s dveřmi pro pěchotu, křídlo, cvičiště s překážkami a terči, strážní věž s RWS,
stožár s velkou týmovou vlajkou, týmové panely na střechách a bocích."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _spol_a import *  # noqa

SPEC = {'typ': 'barracks', 'kind': 'bld', 'len': 19, 'max_w': 19, 'max_h': 12, 'tris': 14000, 'nodes': []}


def build(k, coll=None):
    m = k.Model('barracks', coll)
    z = SLAB
    tile_pad(m, 0, 0, 19, 19, step=3.8)
    # hlavní ubikace
    blk(m, 0.5, 5.0, z, 17, 7, 4.0, ch=0.9, ft=0.8, nx=4, ny=2, name='ubikace', tri=True)
    door(m, 0.5, 1.5, z, 2.4, 2.3, lamel=False)
    for i, x in enumerate((-6.5, -4.3, -2.1, 3.1, 5.3, 7.5)):
        strip(m, (x, 1.5, z + 1.9), 1.2, 0.6, '-y')
    m.team_panel((0.5, 1.5, z + 2.95), (2.0, 0.28), '-y')
    # křídlo vlevo
    blk(m, -6.5, -2.0, z, 5.0, 9.0, 3.2, ch=0.8, ft=0.0, nx=2, ny=3, name='kridlo', tri=True)
    win_row(m, (-9.0, -4.5, z + 1.7), 3, 2.6, 1.2, 0.55, '-x')
    win_row(m, (-4.0, -4.5, z + 1.7), 3, 2.6, 1.2, 0.55, 'x')
    door(m, -6.5, -6.5, z, 1.8, 2.0, lamel=False)
    m.team_panel((-9.0, -2.0, z + 1.0), (3.0, 0.8), '-x')
    # střechy
    rz = z + 4.0
    m.team_panel((0.5, 5.8, rz + 0.01), (6.0, 3.0), 'z')
    m.team_panel((-6.5, -2.0, z + 3.205), (2.6, 4.2), 'z')
    m.vents(7.0, 5.4, rz + 0.02, n=5, w=1.6, gap=0.32)
    m.vents(-6.5, 6.0, rz + 0.02, n=5, w=1.6, gap=0.32)
    tank_hatch(m, (4.5, 7.0, rz), 1.0, 1.0)
    smoke_at(m, (8.0, 7.5, rz), 1)
    m.antenna((-3.2, 7.2, rz), 3.4)
    m.team_panel((9.0, 5.0, z + 1.8), (4.0, 1.6), 'x')
    louvre(m, 9.0, 5.0, z + 2.3, 5, 1.6, 0.22, 'x')
    # cvičiště
    blk(m, 3.5, -4.5, z, 11.0, 8.0, 0.12, ch=0.06, mat='grafit', name='cvicak')
    cz = z + 0.12
    for i in range(5):
        m.box((0.35, 1.6, 0.03), (-1.5 + i * 1.7 + 1.5, -4.5, cz), 'body', 'zluta', name='znacka', seam=0)
    # překážky
    blk(m, 6.5, -2.4, cz, 3.0, 0.6, 1.3, ch=0.2, name='stena', nx=2)
    blk(m, 2.0, -2.4, cz, 3.0, 0.6, 0.9, ch=0.2, name='stena', nx=2)
    for sx in (-1, 1):
        m.rod((4.5 + sx * 1.3, -5.0, cz), (4.5 + sx * 1.3, -5.0, cz + 2.4), 0.07, 'body', 'ocel', 6, 'sloup')
    m.rod((3.2, -5.0, cz + 2.4), (5.8, -5.0, cz + 2.4), 0.06, 'body', 'ocel', 6, 'hrazda')
    m.box((3.6, 0.35, 0.3), (4.5, -7.0, cz + 0.4), 'body', 'pancir', name='kladina', seam=0.03)
    m.box((0.3, 0.3, 0.4), (2.9, -7.0, cz + 0.2), 'body', 'grafit', name='noha', seam=0)
    m.box((0.3, 0.3, 0.4), (6.1, -7.0, cz + 0.2), 'body', 'grafit', name='noha', seam=0)
    # střelnice: terče u zadní stěny cvičiště
    blk(m, 3.5, -8.6, z, 11.0, 0.6, 1.0, ch=0.2, nx=4, name='valu')
    for i in range(3):
        x = 0.0 + i * 3.5
        m.rod((x, -8.6, z + 1.0), (x, -8.6, z + 1.9), 0.05, 'body', 'cerna', 5, 'terc_nohy')
        m.box((0.9, 0.1, 0.9), (x, -8.62, z + 2.1), 'body', 'team', name='terc', seam=0)
        m.box((0.35, 0.12, 0.35), (x, -8.69, z + 2.1), 'body', 'optika', name='terc_stred', seam=0)
    # strážní věž s RWS
    tx, ty = 7.5, -7.5
    blk(m, tx, ty, z, 2.6, 2.6, 5.4, ch=0.4, lean=0.35, nx=2, ny=2, nz=2, name='vez', tri=True)
    blk(m, tx, ty, z + 5.4, 3.6, 3.6, 1.7, ch=0.5, lean=0.2, ft=0.3, nx=2, ny=2, name='kabina', tri=True)
    win_row(m, (tx - 0.8, ty - 1.8, z + 6.2), 2, 1.6, 1.0, 0.5, '-y')
    win_row(m, (tx - 1.8, ty, z + 6.2), 1, 1.0, 1.2, 0.5, '-x')
    m.team_panel((tx, ty, z + 7.12), (2.0, 1.6), 'z')
    rws_at(m, (tx + 1.0, ty + 0.6, z + 7.1))
    m.antenna((tx - 0.8, ty + 0.8, z + 7.1), 2.6)
    m.light((tx, ty - 1.03, z + 4.0), s=0.4)
    # stožár s vlajkou
    m.cyl(0.1, 9.0, (-1.5, -6.0, z + 4.5), 'Z', 'body', 'ocel', 8, name='stozar')
    m.box((0.06, 3.2, 1.8), (-1.5, -7.6, z + 8.0), 'body', 'team', name='vlajka', seam=0)
    blk(m, -1.5, -6.0, z, 0.9, 0.9, 0.5, ch=0.1, name='patka', seam=0)
    # pytle u dveří
    for i in range(3):
        m.box((0.9, 0.5, 0.35), (-1.2 + i * 0.95 + 2.5, -0.1 + 1.5, z + 0.18), 'body', 'pytel', name='pytel', seam=0)
    # členitost
    for x in (-6.0, -2.0, 2.0, 6.0):
        buttress(m, 'y', 8.5, x, 1, z, 3.4, 0.7, 0.9)
    for y in (2.2, 7.8):
        rib(m, 'x', 9.0, y, 1, z, z + 3.1)
    for y in (-6.0, -3.2, -0.6, 1.8):
        rib(m, 'x', -9.0, y, -1, z, z + 2.5)
    rail(m, (tx - 1.0, ty - 1.05), (tx + 1.0, ty - 1.05), z + 7.1, 0.8)
    rail(m, (tx - 1.05, ty - 1.0), (tx - 1.05, ty + 1.0), z + 7.1, 0.8)
    ladder(m, 9.0, 2.6, z, z + 3.0, 'x')
    for lx, ly in ((9.0, -3.2), (-3.0, -8.8), (-1.0, 0.0)):
        lamp(m, lx, ly, z, 3.0, -1)
    blk(m, -1.0, 6.5, rz, 2.4, 1.8, 0.8, ch=0.15, name='klima')
    fan(m, -1.0, 6.5, rz + 0.85, 0.7)
    pipe_run(m, (-7.6, 8.62, z + 1.0), (8.6, 8.62, z + 1.0), 0.1, 'grafit', 6)
    return m
