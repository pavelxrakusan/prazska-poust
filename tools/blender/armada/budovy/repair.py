"""Opravna vozidel: plošina s výstražnými pruhy, portál s robotickým ramenem nad stáním, velitelská kabina, skříně s nářadím."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol_b as S
from mathutils import Vector

SPEC = {'typ': 'repair', 'kind': 'bld', 'len': 16.0, 'max_w': 16.0, 'max_h': 8.0, 'tris': 12000, 'nodes': []}


def build(k, coll=None):
    m = k.Model('repair', coll)
    S.slab(m, 0, 0, 16, 16, 0, 0.25, c=2.0)
    # stání: tmavá plocha s výstražnými pruhy po stranách a najížděcí rampa
    m.plate([[(-3.6, -7.0, 0.25), (3.6, -7.0, 0.25), (3.6, 3.6, 0.25), (-3.6, 3.6, 0.25)],
            [(-3.6, -7.0, 0.31), (3.6, -7.0, 0.31), (3.6, 3.6, 0.31), (-3.6, 3.6, 0.31)]], m='beton_tm', name='stani', tri=False, seam=0, bevel=0)
    for s in (-1, 1):
        S.hazard(m, s * 3.75, -6.8, s * 3.75, 3.4, 0.3, n=14, along='y', th=0.1)
    S.hazard(m, -3.4, -7.4, 3.4, -7.4, 0.3, n=12, along='x', th=0.1)
    # zadní pancéřová stěna s lamelami
    S.armor(k, m, 0, 6.2, 15.0, 2.0, 0.25, 2.2, c=0.8, slope=0.4, taper=0.5, name='zadni_stena')
    for i in range(-3, 4):
        S.fv(k, m, i * 2.0, 5.15, 1.4, n=3, w=1.0, gap=0.2) if i % 2 == 0 else None
    S.team_top(k, m, 0, 6.2, 2.5, 5.0, 1.0)
    for s in (-1, 1):
        S.team_front(k, m, s * 5.3, 5.2, 1.2, 1.8, 0.9, side=-1)
    S.opt(k, m, (0, 5.17, 2.0), (4.6, 0.05, 0.14), (0, 1, 0), name='okno_stena')
    # portál: dva sloupy, příčník a pojízdný vozík s ramenem
    for s in (-1, 1):
        x = s * 4.55
        S.armor(k, m, x, 0.0, 1.5, 1.8, 0.25, 4.9, c=0.5, slope=0.3, taper=0.22, name='sloup')
        S.team_side(k, m, x + s * 0.74, 0.0, 3.0, 1.0, 1.0, side=s)
        S.sv(k, m, x + s * 0.76, 0, 1.3, n=5, w=0.7, gap=0.2, side=s)
        m.box((0.4, 0.4, 0.9), (x - s * 0.6, -0.2, 4.4), name='konzola', ch=0.05)
        m.cyl(0.28, 0.25, (x, 0, 5.28), 'Z', 'body', 'ocel', 10, name='hlava_sloupu')
        S.hazard(m, x - 0.7, -0.95, x + 0.7, -0.95, 0.9, n=6, along='x', th=0.08)
        S.lamp(k, m, (x, -0.92, 4.2), (0, 1, 0), 'body', 0.2)
        m.box((0.7, 0.7, 0.25), (x, -1.45, 0.38), name='patka', ch=0.04, seam=0)
    # příčník ze zkoseného bloku + příhradový podhled
    S.armor(k, m, 0, 0, 11.4, 1.5, 5.15, 1.0, c=0.4, slope=0.45, taper=0.18, name='pricnik')
    S.team_top(k, m, 0, 0, 6.14, 5.6, 0.7)
    for s in (-1, 1):
        S.team_front(k, m, s * 4.2, -0.78, 5.6, 1.3, 0.5, side=-1)
        S.team_front(k, m, s * 4.2, 0.78, 5.6, 1.3, 0.5, side=1)
    S.opt(k, m, (0, -0.8, 5.5), (4.0, 0.05, 0.1), (0, 1, 0), name='svetla_pricnik')
    S.truss(m, (-5.0, -0.55, 4.5), (5.0, -0.55, 4.5), h=0.55, n=10, r=0.05)
    S.truss(m, (-5.0, 0.55, 4.5), (5.0, 0.55, 4.5), h=0.55, n=10, r=0.05)
    # kolejnice s vozíkem a ramenem (pozice jednoho vozíku, zavěšené nad stáním)
    m.box((8.0, 0.35, 0.12), (0, 0, 4.4), name='kolejnice', seam=0, m='grafit')
    m.box((1.5, 1.0, 0.4), (-0.6, 0, 4.15), m='pancir', ch=0.06, name='vozik')
    m.box((1.0, 0.9, 0.05), (-0.6, 0, 4.37), m='team', name='team', seam=0)
    m.cyl(0.18, 0.3, (-0.6, 0, 3.8), 'Z', 'body', 'ocel', 10, name='kloub')
    m.rod((-0.6, 0, 3.8), (-0.6, -0.6, 2.9), 0.1, 'body', 'grafit', name='rameno1')
    m.cyl(0.16, 0.3, (-0.6, -0.6, 2.9), 'X', 'body', 'ocel', 10, name='kloub2')
    m.rod((-0.6, -0.6, 2.9), (-0.6, -1.9, 2.4), 0.08, 'body', 'grafit', name='rameno2')
    m.box((0.5, 0.35, 0.22), (-0.6, -2.1, 2.35), m='pancir', ch=0.04, name='klest', seam=0)
    m.box((0.1, 0.12, 0.3), (-0.45, -2.3, 2.25), m='cerna', name='celist1', seam=0)
    m.box((0.1, 0.12, 0.3), (-0.75, -2.3, 2.25), m='cerna', name='celist2', seam=0)
    m.box((0.18, 0.05, 0.1), (-0.6, -2.4, 2.45), m='optika', name='svar', seam=0)
    # druhé rameno nad pravým sloupem (kratší, s jeřábovým hákem)
    m.rod((2.6, 0, 4.3), (2.6, -0.4, 3.1), 0.09, 'body', 'grafit', name='lano')
    m.box((0.4, 0.3, 0.35), (2.6, -0.4, 2.95), m='pancir', ch=0.05, name='hak')
    # velitelská kabina vpravo vzadu
    S.armor(k, m, 6.1, 1.9, 3.0, 3.4, 0.25, 2.6, c=0.9, slope=0.4, taper=0.4, name='kabina')
    S.opt(k, m, (6.1, 0.17, 1.9), (2.2, 0.05, 0.4), (0, 1, 0), name='okno_kabina')
    S.opt(k, m, (4.55, 2.2, 1.9), (0.05, 1.6, 0.35), (1, 0, 0), name='okno_kabina2')
    S.team_top(k, m, 6.1, 1.9, 2.87, 1.6, 1.6)
    S.ant(k, m, 6.5, 2.3, 2.85, 3.0)
    # skříně s nářadím vlevo, sudy a bedny, lampy
    for i, y in enumerate((-4.2, -2.7, -1.2)):
        m.box((1.0, 1.1, 1.5), (-6.4, y, 1.0), name='skrin', ch=0.1)
        S.sv(k, m, -5.9, y, 1.2, n=3, w=0.5, gap=0.15, side=1)
        m.box((0.06, 0.5, 0.1), (-5.9, y, 1.7), 'body', 'optika', name='skrin_okno', seam=0)
    S.team_top(k, m, -6.4, -2.7, 1.77, 0.8, 3.7)
    for y in (-6.0, 3.0):
        m.cyl(0.35, 0.9, (-6.8, y, 0.7), 'Z', 'body', 'grafit', 10, name='sud')
        m.cyl(0.36, 0.1, (-6.8, y, 1.0), 'Z', 'body', 'zluta', 10, name='sud_pas')
    m.box((1.4, 1.0, 0.8), (6.4, -5.5, 0.65), name='bedna', ch=0.08)
    m.box((1.0, 0.8, 0.6), (5.6, -6.4, 0.55), name='bedna2', ch=0.08)
    S.team_top(k, m, 6.4, -5.5, 1.06, 0.8, 0.6)
    for s in (-1, 1):   # světelné stožáry u vjezdu
        m.cyl(0.12, 3.2, (s * 4.4, -6.6, 1.85), 'Z', 'body', 'cerna', 8, name='stozar')
        m.box((0.7, 0.3, 0.3), (s * 4.4, -6.6, 3.55), name='lampa', ch=0.04, seam=0)
        S.opt(k, m, (s * 4.4, -6.78, 3.55), (0.6, 0.04, 0.18), (0, 1, 0))
    # --- členitost: žebříky, lávka s zábradlím na příčníku, potrubí, kabely, přídavné pláty, náhradní kola
    for s in (-1, 1):
        S.ladder(k, m, s * 4.55, -0.9, 0.3, 3.2, (0, 1, 0))
        S.ladder(k, m, s * 4.55, 0.9, 0.3, 3.2, (0, -1, 0)) if False else None
        S.plating(k, m, s * 4.55, 0.9, 2.2, 0.9, 1.2, (0, -1, 0))
        S.bolts(k, m, (s * 3.9, -0.9, 3.4), (s * 5.2, -0.9, 3.4), 5, (0, 1, 0))
        S.bolts(k, m, (s * 1.0, -0.77, 5.2), (s * 5.2, -0.77, 5.2), 7, (0, 1, 0))
        S.bolts(k, m, (s * 1.0, 0.77, 5.2), (s * 5.2, 0.77, 5.2), 7, (0, -1, 0))
        S.rail(k, m, [(s * 5.0, -0.4, 6.15), (s * 5.0, 0.4, 6.15)], hgt=0.5, post_every=1.0) if False else None
        S.window_row(k, m, s * 4.55, -0.9, 4.7, 2, (0.5, 0.05, 0.08), (0, 1, 0), 0.9, along='x') if False else None
    S.rail(k, m, [(-5.0, -0.45, 6.15), (5.0, -0.45, 6.15)], hgt=0.5, post_every=1.2)
    S.rail(k, m, [(-5.0, 0.45, 6.15), (5.0, 0.45, 6.15)], hgt=0.5, post_every=1.2)
    S.pipe(m, (-6.0, 5.1, 0.6), (6.0, 5.1, 0.6), 0.12)
    S.pipe(m, (-6.0, 5.1, 1.0), (-2.0, 5.1, 1.0), 0.07)
    S.bolts(k, m, (-6.5, 5.2, 1.9), (6.5, 5.2, 1.9), 14, (0, 1, 0))
    S.hatch(k, m, 6.1, 1.9, 3.2, 0.45)
    S.plating(k, m, 6.1, 0.2, 1.3, 1.4, 0.9, (0, 1, 0))
    S.bolts(k, m, (4.7, 1.0, 1.0), (4.7, 3.0, 1.0), 4, (1, 0, 0))
    S.ladder(k, m, 7.2, 3.6, 0.3, 1.9, (0, -1, 0)) if False else None
    S.vt(k, m, 6.1, 2.4, 2.9, n=4, w=1.4, gap=0.22, along='y')
    for i, (x, y) in enumerate(((6.9, -3.0), (6.9, -4.0))):
        m.wheel((x, y, 0.8), 0.55, 0.45)
    m.cyl(0.07, 5.0, (6.3, -3.5, 0.4), 'Y', 'body', 'cerna', 6, name='kabel_podlaha') if False else None
    for s in (-1, 1):
        m.rod((s * 4.55, 0.0, 5.1), (s * 3.2, 0.0, 4.4), 0.06, 'body', 'grafit', name='vzpera_portalu')
        m.cyl(0.12, 0.6, (s * 3.9, 0.0, 4.2), 'X', 'body', 'ocel', 8, name='hydraulika')
    return m
