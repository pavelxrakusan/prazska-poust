"""Heliport: velká přistávací plocha s H, okrajová světla, malá řídicí věž, palivová nádrž s výdejem, výstražné pruhy."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol_b as S
from mathutils import Vector

SPEC = {'typ': 'heliport', 'kind': 'bld', 'len': 22.0, 'max_w': 22.0, 'max_h': 11.0, 'tris': 14000, 'nodes': []}


def build(k, coll=None):
    m = k.Model('heliport', coll)
    S.slab(m, 0, 0, 22, 22, 0, 0.3, c=3.0)
    # přistávací plocha: tmavá deska 17 × 17, bílý kruh z segmentů a velké H
    S.slab(m, 0, -1.0, 17.5, 17.0, 0.3, 0.08, c=3.0, mt='beton_tm', name='plocha')
    n = 28
    for i in range(n):
        a = 2 * math.pi * i / n
        r = 7.4
        m.box((1.55, 0.28, 0.04), (r * math.cos(a), -1.0 + r * math.sin(a), 0.4), 'body', 'bila', name='kruh', seam=0,
              rot=k.R('Z', math.degrees(a) + 90, (r * math.cos(a), -1.0 + r * math.sin(a), 0.4)))
    # H (dvě svislé a příčka)
    for s in (-1, 1):
        m.box((0.9, 6.4, 0.05), (s * 2.0, -1.0, 0.41), 'body', 'bila', name='H', seam=0)
    m.box((3.1, 0.9, 0.05), (0, -1.0, 0.41), 'body', 'bila', name='H_pricka', seam=0)
    # okraj plochy: žluto-černý pruh po obvodu a světla
    S.hazard(m, -8.5, -9.5, 8.5, -9.5, 0.4, n=16, along='x', th=0.05)
    S.hazard(m, -8.5, 7.5, 8.5, 7.5, 0.4, n=16, along='x', th=0.05)
    S.hazard(m, -8.6, -9.0, -8.6, 7.0, 0.4, n=14, along='y', th=0.05)
    S.hazard(m, 8.6, -9.0, 8.6, 7.0, 0.4, n=14, along='y', th=0.05)
    for x in (-8.6, -4.3, 0, 4.3, 8.6):
        for y in (-9.5, 7.5):
            m.box((0.6, 0.6, 0.28), (x, y, 0.5), 'body', 'pancir', ch=0.05, name='sv_pata', seam=0)
            m.box((0.4, 0.4, 0.1), (x, y, 0.69), 'body', 'optika', name='sv_ledka', seam=0)
    for y in (-6.0, -1.0, 4.0):
        for x in (-8.6, 8.6):
            m.box((0.6, 0.6, 0.28), (x, y, 0.5), 'body', 'pancir', ch=0.05, name='sv_pata', seam=0)
            m.box((0.4, 0.4, 0.1), (x, y, 0.69), 'body', 'optika', name='sv_ledka', seam=0)
    # řídicí věž vzadu vlevo: pancéřový sokl, štíhlá šachta, kabina s okny, střecha s týmovou barvou
    tx, ty = -8.0, 8.4
    S.armor(k, m, tx, ty, 3.6, 3.0, 0.3, 2.0, c=0.8, slope=0.4, taper=0.4, name='tower_sokl')
    S.armor(k, m, tx, ty, 2.0, 2.0, 2.3, 3.2, c=0.5, slope=0.3, taper=0.2, name='tower_sachta')
    S.armor(k, m, tx, ty, 4.2, 3.4, 5.5, 1.3, c=1.0, slope=0.5, taper=-0.0, fy=0.0, name='tower_kabina')
    S.window_row(k, m, tx + 0.55, ty - 1.7, 5.95, 2, (0.5, 0.05, 0.3), (0, 1, 0), 0.55, along='x')
    for s in (-1, 1):
        S.window_row(k, m, tx + s * 2.1, ty, 5.95, 2, (0.05, 0.5, 0.3), (-s, 0, 0), 0.6)
    m.box((0.06, 3.0, 0.5), (tx, ty + 1.7, 6.0), 'body', 'optika', name='okno_vez_z', seam=0) if False else None
    m.box((4.6, 3.8, 0.2), (tx, ty, 6.9), 'body', 'pancir', ch=0.1, name='strecha_vez')
    S.team_top(k, m, tx, ty, 7.02, 3.6, 2.8)
    S.team_front(k, m, tx - 0.8, ty - 1.72, 5.95, 1.2, 0.4, side=-1)
    S.team_side(k, m, tx + 2.1, ty, 5.95, 1.6, 0.4, side=1)
    S.ant(k, m, tx + 1.6, ty + 1.2, 7.0, 3.4)
    S.ant(k, m, tx - 1.8, ty + 1.2, 7.0, 2.2)
    m.cyl(0.6, 0.1, (tx + 1.4, ty + 0.2, 7.04), 'Z', 'body', 'grafit', 10, name='maják_pata')
    m.cyl(0.35, 0.25, (tx + 1.4, ty + 0.2, 7.22), 'Z', 'body', 'optika', 10, name='majak')
    S.fv(k, m, tx - 1.0, ty - 1.52, 1.4, n=5, w=0.9, gap=0.18)
    m.box((1.2, 0.08, 1.1), (tx, ty - 1.54, 1.0), 'body', 'cerna', name='dvere', seam=0)
    # palivo vpravo vzadu: dvě ležaté nádrže a výdejní stojan
    for y in (7.2, 9.4):
        m.cyl(0.9, 4.2, (8.0, y, 1.25), 'X', 'body', 'grafit', 14, name='nadrz')
        for xx in (6.5, 8.0, 9.5):
            m.cyl(0.93, 0.14, (xx, y, 1.25), 'X', 'body', 'ocel', 14, name='nadrz_pas')
        m.box((0.8, 1.0, 0.6), (8.0, y, 0.45), 'body', 'cerna', name='sedlo', seam=0)
        m.box((1.5, 0.9, 0.05), (8.0, y, 2.18), 'body', 'team', name='team', seam=0)
    m.cyl(0.25, 2.0, (6.0, 8.3, 1.4), 'Z', 'body', 'ocel', 8, name='potrubi')
    S.armor(k, m, 6.5, 5.6, 1.0, 0.8, 0.3, 1.5, c=0.2, slope=0.3, taper=0.1, name='stojan', seam=0.04)
    S.opt(k, m, (6.5, 5.15, 1.4), (0.5, 0.04, 0.3), (0, 1, 0))
    S.hazard(m, 5.4, 4.9, 7.6, 4.9, 0.33, n=6, along='x', th=0.05)
    m.cyl(0.07, 3.2, (6.0, 5.6, 1.9), 'Z', 'body', 'cerna', 6, name='hadice')
    # pancéřové zábrany po stranách plochy a týmové značky v rozích desky
    for s in (-1, 1):
        S.armor(k, m, s * 10.0, -3.0, 1.2, 9.0, 0.3, 1.0, c=0.5, slope=0.5, taper=0.3, name='zabrana')
        S.team_top(k, m, s * 10.0, -3.0, 1.3, 0.5, 5.0)
        S.team_top(k, m, s * 7.6, -10.2, 0.32, 3.2, 0.9)
        S.team_top(k, m, s * 9.4, 9.9, 0.32, 3.0, 0.9) if False else None
        S.lamp(k, m, (s * 10.0, 1.53, 0.85), (0, -1, 0), 'body', 0.2)
    # ukazatel větru
    m.cyl(0.07, 3.0, (9.0, -9.0, 1.8), 'Z', 'body', 'cerna', 6, name='stozar_vetru')
    m.box((0.1, 1.1, 0.5), (9.0, -8.4, 3.2), 'body', 'team', name='vetrny_rukav', seam=0)
    # --- členitost: žebříky, zábradlí věže a plochy, poklopy, šrouby, potrubí, přídavné pláty
    S.ladder(k, m, tx, ty - 1.0, 0.3, 2.2, (0, 1, 0), w=0.5) if False else None
    S.ladder(k, m, tx + 0.7, ty - 1.5, 0.35, 2.3, (0, 1, 0))
    S.ladder(k, m, tx, ty - 0.95, 2.5, 5.4, (0, 1, 0))
    S.rail(k, m, [(tx - 2.1, ty - 1.7, 6.95), (tx + 2.1, ty - 1.7, 6.95), (tx + 2.1, ty + 1.7, 6.95), (tx - 2.1, ty + 1.7, 6.95), (tx - 2.1, ty - 1.7, 6.95)], hgt=0.7, post_every=1.2)
    S.hatch(k, m, tx - 0.3, ty + 0.2, 7.4, 0.4)
    S.bolts(k, m, (tx - 1.5, ty - 1.5, 0.9), (tx + 1.5, ty - 1.5, 0.9), 6, (0, 1, 0))
    S.bolts(k, m, (tx + 1.7, ty - 1.2, 1.0), (tx + 1.7, ty + 1.2, 1.0), 5, (-1, 0, 0))
    S.plating(k, m, tx + 1.7, ty, 1.6, 1.5, 0.8, (-1, 0, 0))
    S.vt(k, m, tx, ty + 0.4, 7.4, n=4, w=0.8, gap=0.2, along='y')
    for s in (-1, 1):
        S.bolts(k, m, (s * 10.0, -6.5, 1.0), (s * 10.0, 0.0, 1.0), 6, (-s, 0, 0))
        S.vt(k, m, s * 10.0, -1.0, 1.4, n=5, w=0.4, gap=0.3, along='y')
        S.hatch(k, m, s * 10.0, -5.5, 1.4, 0.3)
    for y in (7.2, 9.4):
        S.rail(k, m, [(6.2, y - 0.5, 2.1), (9.8, y - 0.5, 2.1)], hgt=0.5, post_every=1.2)
        S.hatch(k, m, 8.0, y, 2.4, 0.3)
    S.ladder(k, m, 10.0, 8.3, 0.3, 2.0, (-1, 0, 0), w=0.6) if False else None
    S.pipe(m, (6.0, 8.3, 0.6), (6.0, 5.8, 0.6), 0.12)
    S.pipe(m, (6.0, 5.8, 0.6), (6.5, 5.8, 0.6), 0.12)
    S.hatch(k, m, 6.5, 5.6, 1.9, 0.3)
    S.bolts(k, m, (6.1, 5.15, 0.6), (6.9, 5.15, 0.6), 4, (0, 1, 0))
    return m
