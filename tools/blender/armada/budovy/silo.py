"""Raketové silo: pancéřový límec otvoru, dvě posuvná víla (head) napůl odsunutá, raketa na lafetě, řídicí bunkr, nádrže, výstražné pruhy."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol_b as S
from mathutils import Vector

SPEC = {'typ': 'silo', 'kind': 'bld', 'len': 25.0, 'max_w': 25.0, 'max_h': 9.5, 'tris': 18000, 'nodes': ['head']}

NG = 12


def circ(r, z, n=NG):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]


def build(k, coll=None):
    m = k.Model('silo', coll)
    S.slab(m, 0, 0, 25, 25, 0, 0.3, c=4.0)
    # --- límec otvoru (4 zkosené pancéřové bloky) a tmavé dno
    m.box((6.4, 9.0, 0.06), (0, 0, 0.32), 'body', 'cerna', name='dno', seam=0)
    for s in (-1, 1):
        S.armor(k, m, s * 4.2, 0, 2.0, 13.0, 0.3, 1.4, c=0.6, slope=0.45, taper=0.45, name='limec_bok')
        S.armor(k, m, 0, s * 5.5, 8.4, 2.0, 0.3, 1.4, c=0.6, slope=0.45, taper=0.45, name='limec_celo')
        S.sv(k, m, s * 5.2, -2.0, 0.9, n=3, w=0.9, gap=0.2, side=s)
        S.sv(k, m, s * 5.2, 2.0, 0.9, n=3, w=0.9, gap=0.2, side=s)
        S.hazard(m, s * 5.9, -6.3, s * 5.9, 6.3, 0.3, n=13, along='y', th=0.1, wd=0.45)
        S.hazard(m, -4.6, s * 7.1, 4.6, s * 7.1, 0.3, n=9, along='x', th=0.1, wd=0.45)
    # --- víka: dvě ocelové desky odsunuté o 2,4 m na límec, kolejnice a hlavice
    m.node('head', (0, 0, 1.7))
    for s in (-1, 1):
        S.armor(k, m, s * 4.1, 0, 3.4, 9.6, 1.68, 0.5, c=0.7, slope=0.5, taper=0.14, node='head', name='viko')
        S.team_top(k, m, s * 4.3, 0, 2.3, 1.2, 5.0, 'head')
        S.hazard(m, s * 2.55, -4.5, s * 2.55, 4.5, 1.9, n=9, along='y', node='head', th=0.1, wd=0.3)
        for y in (-3.2, 3.2):
            S.sv(k, m, s * 5.8, y, 1.95, n=2, w=0.8, gap=0.12, side=s) if False else None
            m.cyl(0.22, 0.5, (s * 5.1, y, 1.95), 'X', 'head', 'ocel', 10, name='panty')
        m.rod((s * 2.2, -4.0, 1.74), (s * 6.0, -4.0, 1.74), 0.07, 'head', 'grafit', name='kolejnice')
        m.rod((s * 2.2, 4.0, 1.74), (s * 6.0, 4.0, 1.74), 0.07, 'head', 'grafit', name='kolejnice')
    # --- raketa na lafetě
    m.cyl(1.5, 0.45, (0, 0, 0.5), 'Z', 'body', 'grafit', 16, name='lafeta')
    m.cyl(1.0, 0.3, (0, 0, 0.88), 'Z', 'body', 'cerna', 12, name='lafeta_hlava')
    rr = [(0.75, 0.55), (0.9, 0.95), (0.9, 5.8), (0.82, 6.3)]
    S.fplate(m, [circ(r, z) for r, z in rr], name='raketa_telo', seam=0.05, fa=0.3, off=0.06, bevel=0)
    nr = [(0.82, 6.3), (0.58, 7.1), (0.28, 7.9), (0.04, 8.5)]
    m.plate([circ(r, z) for r, z in nr], m='team', name='raketa_hlava', tri=False, seam=0, bevel=0)
    for z in (2.1, 4.6):
        m.cyl(0.93, 0.18, (0, 0, z), 'Z', 'body', 'cerna', NG, name='raketa_pas')
    for a in range(4):
        x, y = (1, 0) if a % 2 == 0 else (0, 1)
        sg = 1 if a < 2 else -1
        pts = [[(sg * 0.8 * x, sg * 0.8 * y, 0.9), (sg * 2.0 * x, sg * 2.0 * y, 0.6)],
               [(sg * 0.8 * x, sg * 0.8 * y, 2.6), (sg * 1.5 * x, sg * 1.5 * y, 2.3)]]
        w = 0.08
        fin = [[(p[0] - y * w, p[1] - x * w, p[2]) for p in rw] + [(p[0] + y * w, p[1] + x * w, p[2]) for p in reversed(rw)] for rw in pts]
        m.plate(fin, m='grafit', name='stabilizator', tri=False, seam=0, bevel=0)
        m.rod((sg * x * 1.2, sg * y * 1.2, 0.5), (sg * x * 0.85, sg * y * 0.85, 1.8), 0.07, 'body', 'grafit', name='vzpera')
    for a, (x, y) in enumerate(((0, -0.88), (0, 0.88), (-0.88, 0), (0.88, 0))):
        m.box((0.5, 0.05, 0.8) if y else (0.05, 0.5, 0.8), (x, y, 3.3), 'body', 'optika', name='raketa_okno', seam=0)
        m.box((0.4, 0.05, 1.4) if y else (0.05, 0.4, 1.4), (x * 0.99, y * 0.99, 5.1), 'body', 'team', name='raketa_team', seam=0)
    # --- majáky na límci
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = S.snap(k, m, (sx * 4.2, sy * 5.6, 3.0), (0, 0, -1), 0.5)
            m.cyl(0.3, 0.14, (p.x, p.y, p.z + 0.04), 'Z', 'body', 'grafit', 8, name='majak_pata')
            m.cyl(0.2, 0.3, (p.x, p.y, p.z + 0.2), 'Z', 'body', 'optika', 8, name='majak')
    # --- řídicí bunkr vlevo vpředu
    bx, by = -7.0, -8.5
    S.armor(k, m, bx, by, 6.0, 4.4, 0.3, 2.6, c=1.2, slope=0.45, taper=0.7, name='bunkr')
    S.opt(k, m, (bx, by + 2.3, 1.7), (3.2, 0.05, 0.3), (0, -1, 0), name='okno_bunkr') if False else None
    S.window_row(k, m, bx, by - 2.2, 1.75, 4, (0.6, 0.05, 0.25), (0, 1, 0), 0.8, along='x')
    m.box((1.3, 0.08, 1.2), (bx - 1.6, by - 2.1, 1.0), 'body', 'cerna', name='dvere', seam=0)
    S.team_top(k, m, bx, by, 2.9, 3.0, 1.8)
    S.team_front(k, m, bx + 2.0, by - 2.1, 1.5, 0.8, 0.5)
    S.vt(k, m, bx + 1.2, by + 1.2, 2.9, n=5, w=1.0, gap=0.18, along='x')
    S.ant(k, m, bx - 2.0, by + 1.0, 2.9, 3.4)
    S.ant(k, m, bx + 0.5, by + 1.2, 2.9, 2.2)
    m.rod((-4.5, -8.0, 0.6), (-4.2, -6.4, 0.6), 0.12, 'body', 'grafit', name='kabel')
    m.rod((-4.5, -9.0, 1.0), (-4.2, -6.2, 1.0), 0.09, 'body', 'cerna', name='kabel2')
    # --- palivové nádrže vpravo vpředu
    for x in (6.8, 9.2):
        m.cyl(1.1, 3.6, (x, -8.5, 2.1), 'Z', 'body', 'grafit', 14, name='nadrz')
        m.cyl(1.16, 0.3, (x, -8.5, 3.85), 'Z', 'body', 'pancir', 14, name='nadrz_vicko')
        for z in (0.9, 2.1, 3.3):
            m.cyl(1.15, 0.12, (x, -8.5, z), 'Z', 'body', 'ocel', 14, name='nadrz_pas')
        m.cyl(1.17, 0.35, (x, -8.5, 1.5), 'Z', 'body', 'zluta', 14, name='nadrz_vystraha')
        m.box((0.6, 0.6, 0.06), (x, -8.5, 4.03), 'body', 'team', name='team', seam=0)
        m.rod((x + 0.7, -7.6, 0.6), (x + 0.7, -7.6, 3.9), 0.05, 'body', 'cerna', name='zebrik')
    m.rod((5.9, -8.5, 0.8), (4.5, -6.0, 0.8), 0.14, 'body', 'grafit', name='potrubi') if False else None
    m.rod((5.9, -8.5, 1.2), (5.6, -6.0, 1.2), 0.14, 'body', 'grafit', name='potrubi')
    # --- větrací komíny vzadu
    for s in (-1, 1):
        S.armor(k, m, s * 8.0, 9.0, 2.2, 2.2, 0.3, 3.2, c=0.6, slope=0.35, taper=0.3, name='komin')
        S.hazard(m, s * 8.0 - 0.9, 9.0, s * 8.0 + 0.9, 9.0, 3.45, n=6, along='x', th=0.1, wd=1.2)
        S.fv(k, m, s * 8.0, 7.9, 1.6, n=4, w=0.9, gap=0.2)
        S.team_front(k, m, s * 8.0, 7.9, 3.0, 0.9, 0.4)
    # --- členitost: žebříky, zábradlí kolem otvoru, poklopy, potrubí, kabelové žlaby, přídavné pláty, šrouby
    for s in (-1, 1):
        S.ladder(k, m, s * 4.2, -6.5, 0.3, 1.2, (0, 1, 0), w=0.5) if False else None
        S.ladder(k, m, s * 2.0, -6.5, 0.3, 1.3, (0, 1, 0))
        S.rail(k, m, [(s * 5.0, -5.0, 1.7), (s * 5.0, 5.0, 1.7)], hgt=0.0001, post_every=99) if False else None
        S.bolts(k, m, (s * 3.2, -2.5, 1.5), (s * 3.2, 2.5, 1.5), 6, (-s, 0, 0), node='body') if False else None
        S.bolts(k, m, (s * 5.2, -5.5, 0.9), (s * 5.2, 5.5, 0.9), 10, (-s, 0, 0))
        S.plating(k, m, s * 5.2, 0.0, 0.9, 2.0, 0.6, (-s, 0, 0))
        S.hatch(k, m, s * 4.6, -5.6, 1.9, 0.4)
        S.hatch(k, m, s * 4.6, 5.6, 1.9, 0.4)
        S.bolts(k, m, (s * 1.0, 6.5, 0.8), (s * 3.0, 6.5, 0.8), 4, (0, -1, 0))
        S.bolts(k, m, (s * 1.0, -6.5, 0.8), (s * 3.0, -6.5, 0.8), 4, (0, 1, 0))
        S.vt(k, m, s * 1.8, 5.5, 1.9, n=4, w=0.8, gap=0.2, along='x')
        for y in (-3.5, 0.0, 3.5):
            m.box((0.5, 1.0, 0.18), (s * 5.65, y, 0.65), 'body', 'cerna', name='zlab', seam=0) if False else None
    S.pipe(m, (-9.0, -8.5, 0.5), (-5.2, -8.5, 0.5), 0.14) if False else None
    S.pipe(m, (-4.2, -6.5, 0.6), (-4.2, -7.2, 0.6), 0.14)
    S.pipe(m, (0.0, -6.5, 0.8), (0.0, -8.0, 0.8), 0.18) if False else None
    S.pipe(m, (-5.15, -6.0, 0.55), (-5.15, 6.0, 0.55), 0.1)
    S.bolts(k, m, (bx - 2.0, by - 2.2, 0.7), (bx + 2.0, by - 2.2, 0.7), 6, (0, 1, 0))
    S.plating(k, m, bx + 2.2, by, 1.2, 1.6, 0.8, (-1, 0, 0)) if False else None
    S.plating(k, m, bx, by - 2.2, 1.0, 1.4, 0.8, (0, 1, 0))
    S.hatch(k, m, bx + 1.6, by + 0.2, 2.9, 0.4)
    S.ladder(k, m, bx + 2.6, by, 0.3, 1.5, (-1, 0, 0), w=0.6) if False else None
    for x in (6.8, 9.2):
        S.hatch(k, m, x, -8.5, 4.1, 0.35)
        S.rail(k, m, [(x - 0.7, -8.5, 4.0), (x + 0.7, -8.5, 4.0)], hgt=0.0001, post_every=99) if False else None
    S.pipe(m, (6.8, -7.4, 1.0), (9.2, -7.4, 1.0), 0.12)
    for s in (-1, 1):
        S.ladder(k, m, s * 8.0, 7.9, 0.3, 2.6, (0, 1, 0), w=0.5)
        S.bolts(k, m, (s * 7.4, 7.9, 0.8), (s * 8.6, 7.9, 0.8), 4, (0, 1, 0))
        S.rail(k, m, [(s * 8.0 - 0.8, 8.6, 3.5), (s * 8.0 + 0.8, 8.6, 3.5)], hgt=0.5, post_every=0.8)
    # kabelová trasa bunkr -> límec -> rampa
    m.rod((-4.5, -9.4, 0.7), (-4.2, -6.3, 0.7), 0.08, 'body', 'cerna', name='kabel3')
    return m
