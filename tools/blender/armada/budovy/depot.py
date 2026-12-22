"""Palivový sklad (depot): tři ležaté nádrže na sedlech s týmovými pásy, potrubí a žebříky, výdejní stojan s přístřeškem a dvěma stojany,
výstražné pruhy zluta/cerna na dlažbě a obrubě, kancelářský kontejner, RWS bunkr."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _spol_a import *  # noqa

SPEC = {'typ': 'depot', 'kind': 'bld', 'len': 16, 'max_w': 16, 'max_h': 12, 'tris': 12000, 'nodes': []}


def build(k, coll=None):
    m = k.Model('depot', coll)
    z = SLAB
    tile_pad(m, 0, 0, 16, 16, step=4.0)
    # ležaté nádrže (podél y)
    for x in (-5.2, -1.6, 2.0):
        hdrum(m, x, 3.0, z + 1.7, 1.6, 9.0, 12, name='nadrz')
        hdrum(m, x, 3.0, z + 1.7, 1.64, 1.4, 12, mat='team', name='tym_pas', cap=0.0)
        for dy in (-3.0, 3.0):
            blk(m, x, 3.0 + dy, z, 2.6, 0.7, 1.35, ch=0.15, nx=2, name='sedlo', tri=True)
        # poklop a vývod
        tank_hatch(m, (x, 3.0, z + 3.2), 0.9, 0.9)
        m.cyl(0.35, 0.5, (x, 3.0 + 4.5, z + 1.7), 'Y', 'body', 'ocel', 10, name='vyvod_cela')
    # potrubí nad nádržemi
    for i in range(2):
        xa, xb = (-5.2, -1.6, 2.0)[i], (-5.2, -1.6, 2.0)[i + 1]
        pipe(m, (xa, 1.2, z + 3.15), (xb, 1.2, z + 3.15), 0.14, 'ocel')
    # výdejní stojan s přístřeškem
    px, py = 4.8, -4.4
    blk(m, px, py, z, 5.4, 5.6, 0.12, ch=0.05, mat='grafit', name='vydejni_deska', seam=0)
    for dx in (-1, 1):
        for dy in (-1, 1):
            blk(m, px + dx * 2.4, py + dy * 2.2, z + 0.12, 0.45, 0.45, 3.5, ch=0.08, name='sloup_pristresku', seam=0)
    blk(m, px, py, z + 3.6, 5.6, 5.2, 0.5, ch=0.2, nx=2, ny=2, name='pristresek', tri=True)
    m.team_panel((px, py, z + 4.095), (4.0, 3.6), 'z')
    strip(m, (px, py - 2.6, z + 3.85), 4.6, 0.2, '-y')
    for dx in (-1.1, 1.1):
        blk(m, px + dx, py, z + 0.12, 0.7, 0.7, 1.7, ch=0.15, name='stojan', seam=0)
        strip(m, (px + dx, py - 0.35, z + 1.4), 0.45, 0.3, '-y')
        m.rod((px + dx + 0.35, py, z + 1.3), (px + dx + 0.6, py, z + 0.4), 0.04, 'body', 'cerna', 5, 'hadice')
    hazard(m, px - 2.8, px + 2.8, py - 2.78, z + 0.12, 0.25, 12, face_t=0.1)
    # výstražné pruhy před nádržemi
    hazard(m, -7.0, 3.6, -1.62, z + 0.0, 0.25, 20, face_t=0.1)
    # kancelář
    blk(m, -5.4, -4.8, z, 4.4, 2.6, 2.6, ch=0.6, ft=0.4, nx=2, name='kancelar', tri=True)
    door(m, -5.4, -6.1, z, 1.6, 2.0, lamel=False)
    win_row(m, (-3.2, -4.8, z + 1.6), 1, 1.4, 1.1, 0.5, 'x')
    win_row(m, (-7.6, -4.8, z + 1.6), 1, 1.4, 1.1, 0.5, '-x')
    m.team_panel((-5.4, -4.8, z + 2.595), (2.4, 1.4), 'z')
    m.antenna((-6.4, -4.7, z + 2.58), 3.0)
    # RWS bunkr
    blk(m, 7.0, 6.8, z, 2.0, 2.0, 1.0, ch=0.3, name='podstavec', tri=True)
    rws_at(m, (7.0, 6.8, z + 0.98), 0)
    # členitost
    pipe_run(m, (-5.2, 7.5, z + 1.7), (2.0, 7.5, z + 1.7), 0.12, 'grafit', 6)
    for x in (-5.2, -1.6, 2.0):
        m.cyl(0.3, 0.1, (x, 7.5, z + 2.3), 'Z', 'body', 'zluta', 10, name='ventil_kolo')
        m.cyl(0.06, 0.6, (x, 7.5, z + 2.0), 'Z', 'body', 'ocel', 6, name='ventil_stonek')
    for i in range(7):
        x = -7.0 + i * 1.6
        m.cyl(0.15, 0.9, (x, -7.4, z + 0.45), 'Z', 'body', 'zluta' if i % 2 == 0 else 'cerna', 8, name='sloupek')
    for lx, ly in ((-7.4, 7.4), (7.4, 3.0), (7.4, -7.0)):
        lamp(m, lx, ly, z, 3.0, -1)
    for x in (-6.8, -4.0):
        rib(m, 'y', -6.1, x, -1, z, z + 2.3)
    blk(m, -1.0, -5.5, z, 2.2, 1.6, 1.0, ch=0.25, name='agregat')
    louvre(m, -1.0, -6.3, z + 0.35, 3, 1.2, 0.2, '-y')
    m.team_panel((-1.0, -5.5, z + 0.995), (1.2, 0.9), 'z')
    return m
