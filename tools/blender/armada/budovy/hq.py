"""Velitelství (hq): velitelský bunkr ve stylu tanku tank_v2: podium s vraty, nad ním zkosený velitelský blok s tyrkysovými průzory
a věží, heliport, radar na rotujícím uzlu spin, generátorový blok, hradby s RWS bunkry a týmovými panely shora i z boku."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _spol_a import *  # noqa

SPEC = {'typ': 'hq', 'kind': 'bld', 'len': 20, 'max_w': 26, 'max_h': 12, 'tris': 25000, 'nodes': ['spin']}


def build(k, coll=None):
    m = k.Model('hq', coll)
    z = SLAB
    tile_pad(m, 0, 0, 26, 20)

    # podium (spodní patro bunkru) s velkými vraty
    blk(m, -4, 1.5, z, 14, 11, 3.6, ch=0.6, ft=1.0, nx=3, ny=3, nz=2, name='podium', tri=True)
    door(m, -4, -4.0, z, 3.6, 2.6)
    blk(m, -4, -5.5, z, 5.6, 2.6, 0.3, ch=0.25, ft=0.5, mat='grafit', name='rampa')
    # boční světla podia
    for x in (-10.0, 2.0):
        m.light((x, -4.06, 1.2), s=0.5)
    # týmové plochy podia (bok i předek)
    m.team_panel((-8.2, -4.06, 2.2), (1.6, 1.0), 'y')
    m.team_panel((0.2, -4.06, 2.2), (1.6, 1.0), 'y')

    m.side_shields(-11.05, -3.0, 6.0, 3.0, 1.9, -1, n=4)
    m.side_shields(3.05, -3.0, 6.0, 3.0, 1.9, 1, n=4)
    m.team_panel((-11.165, 0.375, 2.0), (1.4, 0.8), '-x')
    m.team_panel((3.165, 0.375, 2.0), (1.4, 0.8), 'x')
    for sx, cx in ((-1, -8.6), (1, 0.6)):
        blk(m, cx, -4.4, z, 3.0, 1.4, 2.5, ch=0.4, ft=0.2, nx=2, name='licnice', tri=True)
        louvre(m, cx, -5.1, z + 0.7, 5, 1.2, 0.22)
    # velitelský blok
    blk(m, -5, 3.0, z + 3.6, 10, 7, 3.2, ch=0.9, lean=0.5, ft=1.2, nx=3, ny=2, nz=1, name='velitelstvi', tri=True)
    win_row(m, (-8.3, -0.32, 5.35), 4, 2.2, 1.6, 0.5, '-y')
    win_row(m, (-0.28, 1.4, 5.35), 3, 2.2, 1.4, 0.5, 'x')
    win_row(m, (-9.72, 1.4, 5.35), 3, 2.2, 1.4, 0.5, '-x')
    visor(m, -9.0, -1.0, -0.95, 5.85)
    # střešní týmové panely před velitelským blokem
    m.team_panel((-8.0, -1.5, z + 3.595), (3.2, 1.0), 'z')
    m.team_panel((-2.0, -1.5, z + 3.595), (3.2, 1.0), 'z')

    # věž velení
    blk(m, -4.0, 3.6, z + 6.8, 4.6, 3.6, 2.0, ch=0.5, lean=0.3, ft=0.6, nx=2, ny=2, name='vez', tri=True)
    win_row(m, (-4.6, 2.0, 8.1), 2, 1.2, 0.9, 0.5, '-y')
    m.team_panel((-4.0, 3.9, z + 8.82), (2.0, 1.3), 'z')
    zam_at(m, (-4.0, 4.3, z + 8.8), 0)

    # radar na stožáru: mohutná příhradovina na soklu
    mx, my, mz = -7.6, 3.3, z + 6.8
    blk(m, mx, my, mz, 2.3, 2.3, 0.45, ch=0.15, name='sokl', tri=True)
    mz += 0.4
    H = 2.4
    def lv(t):
        return 1.0 - 0.6 * t
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.rod((mx + sx * 1.0, my + sy * 1.0, mz - 0.03), (mx + sx * 0.4, my + sy * 0.4, mz + H), 0.1, 'body', 'grafit', 6, 'stozar')
    lev = (0.0, 0.34, 0.67, 1.0)
    for t in lev:
        q = lv(t)
        zz = mz + H * t
        for sa, sb in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            m.rod((mx + sa[0] * q, my + sa[1] * q, zz), (mx + sb[0] * q, my + sb[1] * q, zz), 0.05, 'body', 'ocel', 5, 'vzpera')
    for a, b in zip(lev, lev[1:]):
        q0, q1 = lv(a), lv(b)
        z0_, z1_ = mz + H * a, mz + H * b
        for sa, sb in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            m.rod((mx + sa[0] * q0, my + sa[1] * q0, z0_), (mx + sb[0] * q1, my + sb[1] * q1, z1_), 0.04, 'body', 'ocel', 4, 'diagonala')
    m.box((1.9, 1.9, 0.14), (mx, my, mz + H + 0.07), 'body', 'grafit', name='plosina', seam=0)
    rail(m, (mx - 0.9, my - 0.9), (mx + 0.9, my - 0.9), mz + H + 0.1, 0.7)
    rail(m, (mx - 0.9, my - 0.9), (mx - 0.9, my + 0.9), mz + H + 0.1, 0.7)
    rail(m, (mx + 0.9, my - 0.9), (mx + 0.9, my + 0.9), mz + H + 0.1, 0.7)
    mz_top = mz
    top = mz + H + 0.1
    m.node('spin', (mx, my, top + 0.45))
    m.cyl(0.35, 0.5, (mx, my, top + 0.2), 'Z', 'spin', 'ocel', 10, name='loziska')
    blk(m, mx, my, top + 0.45, 3.8, 0.4, 1.5, ch=0.2, nx=2, nz=1, name='radar', node='spin', tri=True)
    m.box((3.4, 0.2, 0.18), (mx, my - 0.28, top + 0.6), 'spin', 'grafit', name='radar_rám', seam=0)
    m.box((0.5, 0.5, 0.3), (mx, my - 0.4, top + 1.2), 'spin', 'optika', name='radar_oko', seam=0)
    m.team_panel((mx + 1.3, my - 0.22, top + 1.15), (0.9, 0.5), '-y', 'spin')

    # větrání, anténa, poklopy
    m.vents(1.3, 3.0, z + 3.62, n=6, w=1.3, gap=0.32)
    m.antenna((-1.55, 3.0, z + 6.78), 4.2)
    m.antenna((-1.55, 4.2, z + 6.78), 3.4)
    tank_hatch(m, (1.3, 5.6, z + 3.6), 1.0, 1.0)
    rws_at(m, (1.6, -1.5, z + 3.55))
    rws_at(m, (-10.0, -1.5, z + 3.55))
    smoke_at(m, (-1.0, 6.0, z + 3.55), 1)
    smoke_at(m, (-9.2, 6.0, z + 3.55), -1)

    # heliport
    px, py = 8.6, -1.0
    blk(m, px, py, z, 8.6, 8.6, 0.14, ch=0.07, mat='grafit', name='heliport')
    hz = z + 0.16
    for sx in (-1, 1):
        m.box((0.36, 2.8, 0.04), (px + sx * 0.9, py, hz), 'body', 'zluta', name='H', seam=0)
    m.box((1.5, 0.36, 0.04), (px, py, hz), 'body', 'zluta', name='H', seam=0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.team_panel((px + sx * 3.4, py + sy * 3.4, hz), (1.4, 1.4), 'z')
    import math as _m
    for i in range(12):
        a = i * _m.pi / 6
        m.box((0.2, 0.2, 0.1), (px + _m.cos(a) * 3.9, py + _m.sin(a) * 3.9, hz + 0.02), 'body', 'optika', name='svetlo', seam=0)

    # generátorový blok vzadu vpravo
    blk(m, 8.4, 7.4, z, 7.4, 3.2, 2.3, ch=0.45, ft=0.6, nx=3, ny=1, name='generator', tri=True)
    win_row(m, (6.2, 5.74, 1.6), 3, 2.2, 1.0, 0.35, '-y')
    m.team_panel((8.4, 7.9, z + 2.32), (3.0, 1.0), 'z')
    m.vents(8.4, 7.6, z + 2.32, n=4, w=1.2, gap=0.3)
    m.cyl(0.4, 0.15, (11.0, 8.2, z + 2.35), 'Z', 'body', 'cerna', 10, name='vyfuk')
    # parabola
    m.cyl(0.07, 1.2, (5.7, 8.0, z + 2.9), 'Z', 'body', 'ocel', 6, name='stojan')
    m.cyl(0.9, 0.2, (5.7, 8.0, z + 3.6), 'Z', 'body', 'pancir', 14, r2=0.15, name='parabola',
          rot=k.Matrix.Rotation(-0.8, 4, 'X'))

    # hradby, brána, RWS bunkry
    wall(m, 'x', -9.3, -12.4, -7.0)
    wall(m, 'x', -9.3, -1.4, 12.4)
    wall(m, 'y', -12.4, -9.3, 9.4)
    wall(m, 'x', 9.4, -12.4, 12.4, step=2.6)
    wall(m, 'y', 12.4, 3.5, 9.4)
    for x in (-7.0, -1.4):
        blk(m, x, -9.3, z, 1.0, 1.0, 3.0, ch=0.3, lean=0.1, name='sloup', tri=True)
        m.light((x, -9.72, z + 2.4), s=0.3)
        hazard(m, x - 0.5, x + 0.5, -9.78, z + 0.5, 0.25, 4, face_t=0.1)
    m.box((5.0, 0.3, 0.3), (-4.2, -9.3, z + 2.7), 'body', 'team', name='zavora', seam=0)
    for sx in (-1, 1):
        cx = 11.2 * sx if sx > 0 else -11.2
        blk(m, cx, -8.2, z, 2.4, 2.4, 1.5, ch=0.4, name='bunkr', tri=True)
        rws_at(m, (cx, -8.2, z + 1.45))
        m.team_panel((cx, -8.2 + 1.22, z + 0.8), (1.2, 0.6), '-y')
        m.team_panel((cx + sx * -1.22 * -1, -8.2, z + 0.8), (1.2, 0.6), 'x' if sx > 0 else '-x')
    # pytle
    for dx in (-1.0, 0.0, 1.0):
        m.box((0.9, 0.5, 0.35), (-1.6 + dx * 0.95 + 0.5, -7.0, z + 0.18), 'body', 'pytel', name='pytel', seam=0)
    m.box((0.9, 0.5, 0.35), (-1.1, -7.0, z + 0.53), 'body', 'pytel', name='pytel', seam=0)

    # členitost: pilíře a potrubí na zadní stěně podia, žebříky, zábradlí, lampy, moduly
    for x in (-9.0, -5.5, -2.0, 1.5):
        buttress(m, 'y', 7.0, x, 1, z, 3.0, 0.8, 0.95)
    pipe_run(m, (-10.4, 7.12, z + 1.1), (2.4, 7.12, z + 1.1), 0.12, 'grafit', 6)
    pipe_run(m, (-10.4, 7.12, z + 1.6), (2.4, 7.12, z + 1.6), 0.09, 'ocel', 0)
    ladder(m, 10.6, 9.0, z, z + 2.3, 'y')
    rail(m, (5.2, 6.95), (11.6, 6.95), z + 2.3, 0.9)
    rail(m, (-5.3, 3.35), (-2.7, 3.35), z + 8.8, 0.8)
    for lx, ly in ((2.3, 6.3), (-10.3, 6.3), (-10.3, -2.2)):
        lamp(m, lx, ly, z + 3.58 + 0.32 - 0.3, 2.0, -1)
    for y in (2.0, 4.5):
        blk(m, 3.75, y, z, 1.6, 1.6, 1.5, ch=0.35, name='skrin', tri=True)
        louvre(m, 4.55, y, z + 0.4, 4, 1.0, 0.22, 'x')
    for x in (-9.2, -6.6, -1.4, 1.2):
        rib(m, 'y', -4.0, x, -1, z, z + 2.9)
    m.antenna((11.3, 8.6, z + 2.28), 3.0)

    # vlajka
    m.cyl(0.08, 6.0, (-7.2, -7.2, z + 3.0), 'Z', 'body', 'ocel', 6, name='stozar_vlajky')
    m.box((0.05, 2.0, 1.2), (-7.2, -6.2, z + 5.3), 'body', 'team', name='vlajka', seam=0)
    return m
