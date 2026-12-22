"""Ubikace (dorm): tři obytné moduly (dva v přízemí, jeden nad levým) z pancéřových panelů, venkovní schody s odpočívadlem,
klimatizace s ventilátory a lamelami na střeše, okna, dveře, týmové plochy na střechách i bocích."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _spol_a import *  # noqa

SPEC = {'typ': 'dorm', 'kind': 'bld', 'len': 14, 'max_w': 14, 'max_h': 12, 'tris': 10000, 'nodes': []}


def build(k, coll=None):
    m = k.Model('dorm', coll)
    z = SLAB
    tile_pad(m, 0, 0, 14, 14, step=3.5)
    # přízemní moduly
    blk(m, -3.0, 0.0, z, 5.6, 11.0, 3.0, ch=0.7, ft=0.0, nx=2, ny=4, name='modul_a', tri=True)
    blk(m, 3.0, 0.0, z, 5.6, 11.0, 3.0, ch=0.7, ft=0.5, nx=2, ny=4, name='modul_b', tri=True)
    # okna a dveře modulu B
    door(m, 3.0, -5.5, z, 2.2, 2.2, lamel=False)
    win_row(m, (5.8, -3.8, z + 1.7), 4, 2.4, 1.2, 0.55, 'x')
    win_row(m, (0.2, -3.8, z + 1.7), 4, 2.4, 1.2, 0.55, '-x')
    win_row(m, (1.4, -5.5, z + 2.0), 1, 1.0, 1.0, 0.5, '-y')
    win_row(m, (4.6, -5.5, z + 2.0), 1, 1.0, 1.0, 0.5, '-y')
    m.team_panel((5.8, 1.0, z + 0.7), (3.0, 0.6), 'x')
    m.team_panel((3.0, 5.5, z + 1.5), (2.4, 0.8), 'y')
    # modul A: okna a týmový pruh
    win_row(m, (-5.8, -3.8, z + 1.7), 4, 2.4, 1.2, 0.55, '-x')
    win_row(m, (-3.0, -5.5, z + 2.0), 1, 1.0, 1.0, 0.5, '-y')
    m.team_panel((-5.8, 1.0, z + 0.7), (3.0, 0.6), '-x')
    louvre(m, -3.0, 5.5, z + 1.0, 5, 1.6, 0.22, 'y')
    # horní modul
    blk(m, -3.0, 0.5, z + 3.0, 5.0, 7.5, 2.9, ch=0.5, ft=0.4, nx=2, ny=3, name='modul_c', tri=True)
    door(m, -3.0, -3.25, z + 3.0, 1.6, 2.1, lamel=False)
    win_row(m, (-0.5, -1.5, z + 4.5), 3, 1.9, 1.0, 0.5, 'x')
    win_row(m, (-5.5, -1.5, z + 4.5), 3, 1.9, 1.0, 0.5, '-x')
    m.team_panel((-3.0, 0.8, z + 5.895), (3.4, 3.0), 'z')
    # schody a odpočívadlo (vlevo před modulem A, podél stěny)
    steps(m, -6.3, -5.2, 6, 0.5, 0.5, 0.9)
    blk(m, -5.4, -3.0, z + 2.8, 1.9, 1.4, 0.35, ch=0.05, mat='grafit', name='odpocivadlo', seam=0)
    for yy in (-2.3, -3.7):
        m.rod((-6.2, yy, z + 2.8), (-6.2, yy, z + 3.8), 0.05, 'body', 'ocel', 6, 'zabradli')
    m.rod((-6.2, -2.3, z + 3.8), (-6.2, -3.7, z + 3.8), 0.05, 'body', 'ocel', 6, 'zabradli')
    # klimatizace a vybavení na střeše B
    rz = z + 3.0
    for dy in (-2.8, 1.2):
        blk(m, 3.0, dy, rz, 2.6, 2.2, 0.9, ch=0.15, name='klima', nx=2)
        fan(m, 3.0, dy, rz + 0.95, 0.85)
    m.team_panel((3.0, 4.2, rz - 0.005), (3.0, 1.0), 'z')
    m.vents(1.2, -0.3, rz - 0.005, n=3, w=0.8, gap=0.3)
    m.antenna((4.9, 4.3, rz - 0.02), 3.0)
    m.antenna((-1.6, 3.2, z + 5.88), 2.2)
    rws_at(m, (-4.2, 3.0, z + 5.88), 0)
    # členitost
    for x in (-4.8, -1.2, 1.2, 4.8):
        buttress(m, 'y', 5.5, x, 1, z, 2.8, 0.7, 0.9)
    rail(m, (0.8, -4.2), (5.2, -4.2), z + 3.0, 0.9)
    ladder(m, 5.2, 5.5, z, z + 2.8, 'y')
    for lx, ly in ((6.5, -6.4), (-6.5, 6.4), (6.5, 6.4)):
        lamp(m, lx, ly, z, 2.8, -1)
    for x in (1.1, 4.9):
        rib(m, 'y', -5.5, x, -1, z, z + 2.6)
    pipe_run(m, (-5.6, 5.62, z + 0.9), (-0.4, 5.62, z + 0.9), 0.1, 'grafit', 4)
    return m
