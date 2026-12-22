"""Cukrovar (refinery): vykládací rampa pro sběrače, násypka s cukrem (bila), dopravník do tří sil s týmovými víky, výrobní hala,
potrubí a komín. Funkce čitelná shora: rampa + násypka vlevo vpředu, tři sila vzadu."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _spol_a import *  # noqa

SPEC = {'typ': 'refinery', 'kind': 'bld', 'len': 22, 'max_w': 22, 'max_h': 12, 'tris': 18000, 'nodes': []}


def build(k, coll=None):
    m = k.Model('refinery', coll)
    z = SLAB
    tile_pad(m, 0, 0, 22, 22)
    hx = -3.5
    # rampa pro sběrač (klín nahoru)
    ramp = [[(hx - 2.9, -10.5, z), (hx + 2.9, -10.5, z), (hx + 2.9, -10.5, z + 0.15), (hx - 2.9, -10.5, z + 0.15)],
            [(hx - 2.9, -6.0, z), (hx + 2.9, -6.0, z), (hx + 2.9, -6.0, z + 2.0), (hx - 2.9, -6.0, z + 2.0)]]
    m.plate(ramp, 'body', 'grafit', name='rampa', seam=0)
    for sx in (-1, 1):
        m.plate([[(hx + sx * 2.9, -10.5, z), (hx + sx * 3.4, -10.5, z), (hx + sx * 3.4, -10.5, z + 0.3), (hx + sx * 2.9, -10.5, z + 0.3)],
                 [(hx + sx * 2.9, -6.0, z), (hx + sx * 3.4, -6.0, z), (hx + sx * 3.4, -6.0, z + 2.2), (hx + sx * 2.9, -6.0, z + 2.2)]],
                'body', 'pancir', name='rampa_bok', tri=True)
        m.team_panel((hx + sx * 3.4 + sx * 0.0, -8.4, z + 0.9), (3.5, 0.7), 'x' if sx > 0 else '-x')
    for i in range(6):
        y = -10.0 + i * 0.75
        m.box((4.8, 0.14, 0.05), (hx, y, z + 0.15 + (y + 10.5) * 0.4 + 0.02), 'body', 'zluta' if i % 2 == 0 else 'cerna', name='pruh', seam=0)
    # plošina před násypkou
    blk(m, hx, -4.8, z, 6.0, 2.4, 2.0, ch=0.25, mat='grafit', name='plosina')
    # násypka
    blk(m, hx, -1.8, z, 6.6, 4.6, 4.2, ch=0.8, ft=1.0, nx=2, ny=2, nz=2, name='nasypka', tri=True)
    m.box((4.2, 0.2, 1.3), (hx, -4.1, z + 3.0), 'body', 'cerna', name='vyklad', seam=0)
    m.box((4.0, 0.1, 0.18), (hx, -4.22, z + 3.75), 'body', 'optika', name='kontrolka', seam=0)
    hazard(m, hx - 3.2, hx + 3.2, -4.12, z + 2.2, 0.3, 10)
    m.cyl(1.7, 1.0, (hx, -1.0, z + 4.3), 'Z', 'body', 'bila', 12, r2=0.3, name='cukr')
    m.cyl(0.9, 0.5, (hx + 1.5, -2.2, z + 4.1), 'Z', 'body', 'bila', 10, r2=0.2, name='cukr')
    louvre(m, hx - 3.35, -1.8, z + 1.2, 5, 2.0, 0.28, '-x')
    louvre(m, hx + 3.35, -1.8, z + 1.2, 5, 2.0, 0.28, 'x')
    m.team_panel((hx - 3.0, -1.0, z + 4.22), (1.0, 2.0), 'z')
    m.team_panel((hx + 3.0, -1.0, z + 4.22), (1.0, 2.0), 'z')
    # dopravník do prostředního sila
    belt(m, (hx, 0.4, z + 4.6), (hx, 5.2, z + 9.3), 1.3, 0.55, 'pancir', 'dopravnik', True)
    for t in (0.0, 0.5, 1.0):
        y = 0.4 + 4.8 * t
        zz = z + 4.6 + 4.7 * t
        for sx in (-1, 1):
            m.rod((hx + sx * 0.5, y, z), (hx + sx * 0.5, y, zz - 0.3), 0.07, 'body', 'grafit', 6, 'podpera')
    m.team_panel((hx, 2.2, z + 6.9), (0.7, 1.4), 'z')
    # sila
    for i, x in enumerate((-8.0, -3.5, 1.0)):
        drum(m, x, 6.2, z, 2.1, 7.8, 10, 3, cap=1.0, cap_r=0.55, name='silo', tri=False)
        m.cyl(0.62 * 2.1 * 0.8, 0.12, (x, 6.2, z + 7.85), 'Z', 'body', 'team', 10, name='viko_team')
        m.box((0.9, 0.12, 0.7), (x, 6.2 - 2.0, z + 1.0), 'body', 'cerna', name='vypust', seam=0)
        win_row(m, (x - 0.5, 6.2 - 2.0, z + 5.5), 2, 1.0, 0.25, 0.4, '-y')
    m.cyl(0.35, 1.0, (-3.5, 6.2, z + 8.4), 'Z', 'body', 'ocel', 8, name='hlava_dopravniku')
    # výrobní hala vpravo
    blk(m, 7.4, 1.0, z, 6.8, 10.0, 5.0, ch=0.9, ft=0.0, nx=2, ny=3, nz=2, name='vyrobna', tri=True)
    win_row(m, (7.4 - 2.0, -4.08, 3.6), 2, 2.4, 1.3, 0.55, '-y')
    win_row(m, (3.96, -2.5, 3.5), 3, 2.8, 1.8, 0.5, '-x')
    m.team_panel((10.8, 0.0, 2.4), (3.0, 1.6), 'x')
    m.team_panel((7.4, 1.0, z + 5.005), (3.6, 3.0), 'z')
    m.vents(7.4, 3.8, z + 5.02, n=5, w=1.6, gap=0.3)
    door(m, 7.4, -4.0, z, 2.6, 2.2, lamel=False)
    # komín a potrubí
    m.cyl(0.8, 11.0, (9.0, 7.3, z + 5.5), 'Z', 'body', 'grafit', 12, r2=0.55, name='komin')
    for q in (9.4, 10.2):
        m.cyl(0.66, 0.4, (9.0, 7.3, z + q + 0.2), 'Z', 'body', 'zluta' if q < 10 else 'cerna', 12, name='komin_pruh')
    m.cyl(0.4, 0.4, (9.0, 7.3, z + 11.0), 'Z', 'body', 'optika', 10, name='komin_svetlo')
    for zz in (4.4, 5.6):
        pipe(m, (3.1, 6.2, z + zz), (4.5, 6.2, z + zz), 0.2)
        pipe(m, (4.5, 6.2, z + zz), (4.5, 3.0, z + zz), 0.2)
    pipe(m, (-8.0, 8.8, z + 6.0), (3.0, 8.8, z + 6.0), 0.22, 'ocel')
    for x in (-8.0, -3.5, 1.0):
        pipe(m, (x, 8.1, z + 6.0), (x, 8.8, z + 6.0), 0.18, 'ocel')
    m.antenna((5.4, 4.2, z + 5.0), 3.2)
    rws_at(m, (-10.2, -7.0, z), 0)
    blk(m, -10.0, -7.0, z, 1.8, 1.8, 1.0, ch=0.3, name='podstavec', tri=True)
    # pytle cukru a vlajka
    for i in range(3):
        m.box((0.9, 0.6, 0.3), (-9.6 + i * 0.95, -3.2, z + 0.15), 'body', 'bila', name='pytel_cukru', seam=0)
    m.box((0.9, 0.6, 0.3), (-9.1, -3.2, z + 0.45), 'body', 'bila', name='pytel_cukru', seam=0)
    m.cyl(0.08, 4.5, (10.4, -9.5, z + 2.25), 'Z', 'body', 'ocel', 6, name='stozar')
    m.box((0.05, 1.7, 1.0), (10.4, -8.7, z + 4.0), 'body', 'team', name='vlajka', seam=0)
    # členitost
    for x in (5.2, 7.0):
        buttress(m, 'y', 6.0, x, 1, z, 3.8, 0.8, 0.9)
    ladder(m, 10.2, 6.0, z, z + 4.9, 'y')
    rail(m, (5.0, -3.0), (9.8, -3.0), z + 5.0, 0.9)
    for x in (5.4, 9.4):
        rib(m, 'y', -4.0, x, -1, z, z + 4.0)
    rail(m, (hx - 2.9, -5.7), (hx - 2.9, -3.9), z + 2.0, 0.9)
    rail(m, (hx + 2.9, -5.7), (hx + 2.9, -3.9), z + 2.0, 0.9)
    for x in (-8.0, 1.0):
        ladder(m, x, 4.2, z, z + 7.0, '-y')
    for x in (-8.0, -3.5, 1.0):
        for hz in (2.6, 5.4):
            drum(m, x, 6.2, z + hz, 2.14, 0.22, 10, 1, cap=0, mat='grafit', name='pas_sila', seam=0)
    for lx, ly in ((hx - 3.8, -10.0), (hx + 3.8, -10.0), (10.0, -4.5), (-10.4, 2.0)):
        lamp(m, lx, ly, z, 3.0, -1)
    blk(m, -9.2, 0.5, z, 2.4, 2.4, 1.6, ch=0.35, name='modul', tri=True)
    louvre(m, -9.2, -0.7, z + 0.5, 4, 1.4, 0.22, '-y')
    m.team_panel((-9.2, 0.5, z + 1.595), (1.4, 1.4), 'z')
    return m
