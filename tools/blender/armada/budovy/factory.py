"""Továrna (factory): velká montážní hala s vraty pro tank vpředu (5,6 m), jeřábová dráha s mostem na střeše, světlíky,
komín, montážní portál s plošinou před halou, kontejnery, týmové panely na střeše a bocích."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _spol_a import *  # noqa

SPEC = {'typ': 'factory', 'kind': 'bld', 'len': 24, 'max_w': 25, 'max_h': 12, 'tris': 22000, 'nodes': []}


def build(k, coll=None):
    m = k.Model('factory', coll)
    z = SLAB
    tile_pad(m, 0, 0, 25, 24)
    # hala
    blk(m, 0, 3.0, z, 20, 16, 7.5, ch=1.3, ft=1.2, nx=4, ny=3, nz=2, name='hala', tri=True)
    # vrata pro tank
    door(m, 0, -5.0, z, 5.6, 4.6)
    for sx in (-1, 1):
        hazard(m, sx * 3.6 - 0.3, sx * 3.6 + 0.3, -5.0, z + 0.5, 0.25, 2)
        hazard(m, sx * 3.6 - 0.3, sx * 3.6 + 0.3, -5.0, z + 1.5, 0.25, 2)
        m.light((sx * 4.6, -5.02, z + 5.0), s=0.5)
        blk(m, sx * 6.6, -5.3, z, 3.2, 1.0, 3.6, ch=0.5, ft=0.2, nx=2, name='licnice', tri=True)
        louvre(m, sx * 6.6, -5.9, z + 0.8, 5, 1.4, 0.22)
        m.team_panel((sx * 6.6, -5.82, z + 2.7), (2.0, 0.55), '-y')
    # pás oken nad vraty a po bocích
    win_row(m, (-7.0, -5.06, 6.3), 4, 4.6, 3.0, 0.5, '-y')
    win_row(m, (10.04, -1.0, 6.1), 4, 3.2, 2.2, 0.5, 'x')
    win_row(m, (-10.04, -1.0, 6.1), 4, 3.2, 2.2, 0.5, '-x')
    # boční stěny: opěrné šikmé pilíře, týmové panely, lamely, potrubí
    for sx, f in ((1, 'x'), (-1, '-x')):
        for y in (-3.5, -0.5, 2.5, 5.5, 8.5):
            buttress(m, 'x', sx * 10.0, y, sx, z, 5.0, 0.8, 1.1)
        for y in (-1.5, 1.5, 4.5, 7.5):
            m.team_panel((sx * 10.0, y, 3.9), (1.8, 2.0), f)
        louvre(m, sx * 10.0, 4.5, 0.7, 6, 1.4, 0.3, f)
        louvre(m, sx * 10.0, -1.5, 0.7, 6, 1.4, 0.3, f)
        pipe_run(m, (sx * 10.12, -4.0, z + 4.9), (sx * 10.12, 10.5, z + 4.9), 0.1, 'grafit', 7)
    # zadní stěna
    for x in (-8.5, -4.5, -0.5, 3.5, 7.5):
        buttress(m, 'y', 11.0, x, 1, z, 5.0, 0.8, 1.1)
    pipe_run(m, (-10.4, 11.12, z + 1.5), (10.4, 11.12, z + 1.5), 0.13, 'grafit', 9)
    pipe_run(m, (-10.4, 11.1, z + 2.2), (10.4, 11.1, z + 2.2), 0.09, 'ocel', 0)
    ladder(m, 6.0, 11.0, z, z + 7.6, 'y')
    # čelo: výztuhy, kozáček nad vraty
    for x in (-3.3, 3.3, -3.9, 3.9):
        rib(m, 'y', -5.0, x, -1, z, z + 5.1)
    visor(m, -3.5, 3.5, -5.95, z + 5.4, 0.95, 0.8)
    # střecha: světlíky a týmové panely
    rz = z + 7.5
    for i, y in enumerate((-1.0, 3.5, 8.0)):
        blk(m, 0, y, rz, 12.0, 1.8, 0.9, ch=0.3, ft=0.2, nx=3, name='svetlik', tri=True)
        strip(m, (0, y - 1.0, rz + 0.45), 10.0, 0.3, '-y')
    for x in (-6.5, 6.5):
        m.team_panel((x, 3.5, rz - 0.02), (4.5, 2.6), 'z')
        m.team_panel((x, -1.0, rz - 0.02), (4.5, 2.0), 'z')
    rail(m, (-8.0, -2.3), (8.0, -2.3), rz, 0.9)
    tank_hatch(m, (-5.0, 8.4, rz), 1.1, 1.1)
    tank_hatch(m, (5.0, 10.0, rz - 0.02), 1.0, 1.0)
    smoke_at(m, (-7.6, -2.0, rz - 0.02), -1)
    smoke_at(m, (7.6, -2.0, rz - 0.02), 1)
    # jeřábová dráha a most
    for sx in (-1, 1):
        m.box((0.5, 14.5, 0.5), (sx * 8.6, 3.0, rz + 1.9), 'body', 'grafit', name='draha', seam=0)
        for y in (-3.5, 3.0, 9.5):
            blk(m, sx * 8.6, y, rz, 0.8, 0.8, 1.7, ch=0.1, name='podpera', tri=False, seam=0)
    m.box((17.6, 1.2, 0.8), (0, 4.8, rz + 2.4), 'body', 'pancir', name='most', seam=0.03)
    m.box((2.2, 1.6, 0.5), (3.0, 4.8, rz + 2.95), 'body', 'grafit', name='vozik', seam=0)
    m.box((0.45, 0.45, 0.4), (3.0, 4.8, rz + 3.35), 'body', 'optika', name='majak', seam=0)
    m.team_panel((-4.0, 4.8, rz + 2.795), (3.0, 0.9), 'z')
    m.rod((3.0, 4.8, rz + 2.4), (3.0, 4.8, rz + 0.9), 0.05, 'body', 'cerna', 5, 'lano')
    m.box((0.5, 0.5, 0.45), (3.0, 4.8, rz + 0.7), 'body', 'ocel', name='hak', seam=0)
    # komín a výdechy
    m.cyl(0.9, 3.6, (-8.0, 9.8, rz + 1.8), 'Z', 'body', 'grafit', 12, r2=0.7, name='komin')
    m.cyl(0.95, 0.5, (-8.0, 9.8, rz + 3.7), 'Z', 'body', 'zluta', 12, name='komin_pruh')
    m.cyl(0.75, 0.2, (-8.0, 9.8, rz + 4.0), 'Z', 'body', 'cerna', 12, name='komin_ustí')
    m.vents(7.5, 8.6, rz + 0.02, n=6, w=1.6, gap=0.32)
    m.antenna((8.2, 9.0, rz - 0.02), 3.5)
    # montážní portál s plošinou vlevo před halou
    cx, cy = -8.0, -9.0
    blk(m, cx, cy, z, 8.0, 6.0, 0.5, ch=0.2, mat='grafit', name='plosina')
    hazard(m, cx - 4, cx + 4, cy - 3.02, z + 0.25, 0.3, 10)
    for sx in (-1, 1):
        blk(m, cx + sx * 3.6, cy, z + 0.5, 0.7, 0.7, 5.0, ch=0.2, name='portal_sloup', tri=False, seam=0.03)
        blk(m, cx + sx * 3.6, cy + 2.4, z + 0.5, 0.7, 0.7, 5.0, ch=0.2, name='portal_sloup', tri=False, seam=0.03)
    blk(m, cx, cy, z + 5.5, 8.4, 0.9, 0.9, ch=0.25, name='portal_nosnik', tri=True)
    blk(m, cx, cy + 2.4, z + 5.5, 8.4, 0.9, 0.9, ch=0.25, name='portal_nosnik', tri=True)
    m.team_panel((cx, cy, z + 6.42), (7.0, 0.6), 'z')
    m.team_panel((cx, cy + 2.4, z + 6.42), (7.0, 0.6), 'z')
    m.light((cx, cy - 0.45, z + 5.95), s=0.8)
    m.box((3.4, 0.2, 0.2), (cx, cy - 0.05, z + 0.62), 'body', 'cerna', name='svarec', seam=0)
    # schody
    for i, hh in enumerate((0.4, 0.27, 0.14)):
        m.box((0.5, 1.4, hh), (cx + 4.25 + i * 0.5, cy - 1.0, z + hh / 2 - 0.02), 'body', 'pancir', name='schod', seam=0)
    rws_at(m, (cx + 3.0, cy + 0.0, z + 0.5), 0)
    # kontejnery a nádrže vpravo před halou
    for i, (x, y) in enumerate(((7.0, -9.0), (7.0, -11.0), (10.2, -9.0))):
        blk(m, x, y, z, 2.8 if i != 2 else 2.0, 1.8, 1.7, ch=0.3, name='kontejner')
        m.team_panel((x, y - 0.91, z + 0.9), (1.2, 0.6), '-y')
    blk(m, 7.0, -10.0, z + 1.7, 2.8, 1.8, 1.7, ch=0.3, name='kontejner')
    smoke_at(m, (10.3, -9.0, z + 1.65), 1)
    for lx, ly in ((-11.6, -4.0), (11.6, -4.0), (-3.8, -11.5), (3.8, -11.5)):
        lamp(m, lx, ly, z, 3.4, -1)
    # brána plotu a vlajka
    m.cyl(0.08, 5.5, (11.5, -11.5, z + 2.75), 'Z', 'body', 'ocel', 6, name='stozar')
    m.box((0.05, 1.8, 1.1), (11.5, -10.6, z + 5.0), 'body', 'team', name='vlajka', seam=0)
    return m
