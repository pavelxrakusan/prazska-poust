"""Letecká základna: hangár s obloukovou střechou z pancéřových segmentů, plocha s dráhou a označením, řídicí věž, muniční bunkr."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol_b as S
from mathutils import Vector

SPEC = {'typ': 'airbase', 'kind': 'bld', 'len': 27.0, 'max_w': 27.0, 'max_h': 11.0, 'tris': 22000, 'nodes': []}

A, B, ZB, Z0 = 8.5, 4.3, 2.4, 0.3     # půlšířka oblouku, výška oblouku, výška stěn, výška desky
N = 8


def profile(a, b, zb, z_base, thick):
    """Uzavřený obrys pásu oblouku (vnější linie zleva doprava a vnitřní zpět) v rovině XZ."""
    out = [(-a, z_base)] + [(-a * math.cos(math.pi * i / N), zb + b * math.sin(math.pi * i / N)) for i in range(N + 1)] + [(a, z_base)]
    inn = [(a - thick, z_base)] + [(-(a - thick) * math.cos(math.pi * i / N), zb + (b - thick) * math.sin(math.pi * i / N)) for i in reversed(range(N + 1))] + [(-(a - thick), z_base)]
    return out + inn


def ring(pr, y):
    return [(x, y, z) for x, z in pr]


def build(k, coll=None):
    m = k.Model('airbase', coll)
    S.slab(m, 0, 0, 27, 27, 0, 0.3, c=3.5)
    # --- hangár
    pr = profile(A, B, ZB, Z0, 0.4)
    y0, L, nseg = 0.0, 13.2, 6
    sl = L / nseg
    for i in range(nseg):
        ya, yb = y0 + i * sl + 0.1, y0 + (i + 1) * sl - 0.1
        S.fplate(m, [ring(pr, ya), ring(pr, yb)], name='segment', seam=0.05, fa=0.25, off=0.1, bevel=0)
    for i in range(nseg + 1):
        y = y0 + i * sl
        pr2 = profile(A + 0.18, B + 0.18, ZB, Z0, 0.55)
        m.plate([ring(pr2, y - 0.14), ring(pr2, y + 0.14)], m='grafit', name='zebro', tri=False, seam=0, bevel=0)
    solid = [(-A, Z0)] + [(-A * math.cos(math.pi * i / N), ZB + B * math.sin(math.pi * i / N)) for i in range(N + 1)] + [(A, Z0)]
    S.fplate(m, [ring(solid, L + 0.0), ring(solid, L + 0.35)], name='zadni_stena', seam=0.05, fa=0.4, off=0.1, bevel=0)
    m.box((16.0, 13.0, 0.06), (0, 6.6, Z0 + 0.03), 'body', 'beton_tm', name='podlaha_hangaru', seam=0)
    for i in range(nseg):
        yc = y0 + (i + 0.5) * sl
        m.box((3.0, 1.0, 0.08), (0, yc, ZB + B - 0.5), 'body', 'optika', name='stropni_svetlo', seam=0)
    for s in (-1, 1):
        S.sv(k, m, s * A, 2.5, 1.4, n=4, w=0.9, gap=0.2, side=s)
        S.sv(k, m, s * A, 10.5, 1.4, n=4, w=0.9, gap=0.2, side=s)
    for i in (1, 3, 5):
        yc = y0 + (i + 0.5) * sl
        S.team_top(k, m, 0, yc, ZB + B + 0.02, 1.4, sl - 0.8)
    for s in (-1, 1):
        for yc in (5.0, 8.0):
            m.team_panel((s * (A + 0.01), yc, 1.2), (2.0, 0.8), 'x' if s > 0 else '-x')
    for i in (0, 2, 4):
        yc = y0 + (i + 0.5) * sl
        for sx in (-1.3, 1.3):
            S.vt(k, m, sx, yc, ZB + B + 1.0, n=3, w=0.55, gap=0.35, along='y')
    pr3 = profile(A + 0.3, B + 0.3, ZB, Z0, 0.9)
    S.fplate(m, [ring(pr3, -0.35), ring(pr3, 0.15)], name='portal', seam=0.05, fa=0.3, off=0.08, bevel=0)
    S.hazard(m, -7.5, -0.7, 7.5, -0.7, 0.33, n=15, along='x', th=0.06, wd=0.5)
    # --- plocha před hangárem
    S.slab(m, 0, -7.3, 17.0, 13.0, 0.3, 0.07, c=1.5, mt='beton_tm', name='plocha')
    for i in range(5):
        m.box((0.3, 1.8, 0.05), (0, -12.0 + i * 2.5, 0.4), 'body', 'bila', name='osa', seam=0)
    for s in (-1, 1):
        for i in range(6):
            y = -12.5 + i * 2.3
            m.box((0.35, 0.35, 0.2), (s * 8.7, y, 0.42), 'body', 'pancir', ch=0.04, name='sv_pata', seam=0)
            m.box((0.24, 0.24, 0.08), (s * 8.7, y, 0.56), 'body', 'optika', name='sv_ledka', seam=0)
    S.team_top(k, m, 0, -12.6, 0.38, 5.0, 0.7)
    for s in (-1, 1):
        S.team_top(k, m, s * 3.6, -10.0, 0.38, 0.5, 2.5)
    # --- řídicí věž vpravo
    tx, ty = 10.6, 5.5
    S.armor(k, m, tx, ty, 3.6, 3.4, 0.3, 2.2, c=0.9, slope=0.4, taper=0.4, name='tower_sokl')
    S.armor(k, m, tx, ty, 2.1, 2.1, 2.5, 4.2, c=0.5, slope=0.3, taper=0.25, name='tower_sachta')
    S.armor(k, m, tx, ty, 4.4, 3.8, 6.7, 1.4, c=1.0, slope=0.5, taper=0.0, name='tower_kabina')
    for s in (-1, 1):
        S.window_row(k, m, tx + s * 2.2, ty, 7.2, 3, (0.05, 0.6, 0.3), (-s, 0, 0), 0.8)
    S.window_row(k, m, tx, ty - 1.9, 7.2, 4, (0.6, 0.05, 0.3), (0, 1, 0), 0.8, along='x')
    m.box((4.9, 4.3, 0.22), (tx, ty, 8.2), 'body', 'pancir', ch=0.1, name='strecha_vez')
    S.team_top(k, m, tx, ty, 8.33, 3.8, 3.2)
    S.team_side(k, m, tx + 2.2, ty, 6.95, 1.8, 0.4, side=1)
    S.team_front(k, m, tx, ty - 1.9, 6.95, 1.8, 0.4, side=-1)
    S.ant(k, m, tx + 1.8, ty + 1.4, 8.3, 2.6)
    S.ant(k, m, tx - 1.8, ty - 1.4, 8.3, 2.2)
    m.cyl(0.3, 0.3, (tx, ty, 8.4), 'Z', 'body', 'ocel', 8, name='radar_pata')
    m.box((1.4, 0.15, 0.8), (tx, ty, 8.95), 'body', 'pancir', ch=0.05, name='radar_mala', seam=0)
    m.box((0.08, 0.2, 0.5), (tx, ty - 0.1, 8.95), 'body', 'optika', name='radar_oko', seam=0)
    m.box((1.3, 0.08, 1.2), (tx, ty - 1.74, 1.1), 'body', 'cerna', name='dvere', seam=0)
    # --- muniční bunkr vlevo vpředu, rakety na paletě
    S.armor(k, m, -11.0, -3.5, 4.0, 5.5, 0.3, 1.7, c=1.0, slope=0.45, taper=0.7, name='bunkr')
    S.team_top(k, m, -11.0, -3.5, 1.99, 1.8, 2.4)
    S.opt(k, m, (-11.0, -6.27, 1.1), (2.0, 0.05, 0.14), (0, 1, 0), name='okno_bunkr')
    S.hazard(m, -12.5, -6.6, -9.5, -6.6, 0.33, n=8, along='x', th=0.05, wd=0.4)
    m.box((3.5, 3.0, 0.3), (-11.0, 1.2, 0.45), 'body', 'pancir', ch=0.1, name='paleta')
    for i in range(3):
        m.cyl(0.32, 2.6, (-11.0 + (i - 1) * 0.9, 1.2, 0.88), 'Y', 'body', 'ocel', 10, name='raketa')
        m.cyl(0.33, 0.3, (-11.0 + (i - 1) * 0.9, 0.0, 0.88), 'Y', 'body', 'cervena', 10, name='raketa_hlava')
    m.cyl(0.07, 4.0, (11.0, -11.0, 2.3), 'Z', 'body', 'cerna', 6, name='stozar_vetru')
    m.box((0.1, 1.2, 0.55), (11.0, -10.4, 4.1), 'body', 'team', name='vetrny_rukav', seam=0)
    # --- členitost: boční okna hangáru, žebříky, zábradlí věže, poklopy, potrubí, přídavné pláty, šrouby, osvětlení
    for s in (-1, 1):
        S.window_row(k, m, s * A, 6.6, 1.95, 4, (0.05, 0.9, 0.2), (-s, 0, 0), 2.6)
        S.bolts(k, m, (s * A, 0.6, 0.7), (s * A, 12.6, 0.7), 14, (-s, 0, 0))
        S.plating(k, m, s * A, 5.0, 1.1, 1.8, 0.9, (-s, 0, 0))
        S.plating(k, m, s * A, 8.2, 1.1, 1.8, 0.9, (-s, 0, 0))
        S.pipe(m, (s * (A + 0.3), 0.4, 0.55), (s * (A + 0.3), 12.8, 0.55), 0.13)
        for y in (1.5, 5.5, 9.5, 12.5):
            m.box((0.35, 0.3, 0.4), (s * (A + 0.3), y, 0.45), 'body', 'ocel', name='drzak_potrubi', seam=0, ch=0.03)
    S.ladder(k, m, tx, ty - 1.1, 0.3, 2.3, (0, 1, 0))
    S.ladder(k, m, tx + 0.7, ty - 1.1, 2.5, 6.5, (0, 1, 0), w=0.5) if False else None
    S.rail(k, m, [(tx - 2.3, ty - 2.0, 8.3), (tx + 2.3, ty - 2.0, 8.3), (tx + 2.3, ty + 2.0, 8.3), (tx - 2.3, ty + 2.0, 8.3), (tx - 2.3, ty - 2.0, 8.3)], hgt=0.7, post_every=1.2)
    S.hatch(k, m, tx - 1.2, ty + 0.6, 8.45, 0.4)
    S.vt(k, m, tx, ty + 1.2, 8.45, n=3, w=0.8, gap=0.2, along='x')
    S.bolts(k, m, (tx - 1.5, ty - 1.7, 1.0), (tx + 1.5, ty - 1.7, 1.0), 6, (0, 1, 0))
    for s in (-1, 1):   # portál: lamely a šrouby
        S.bolts(k, m, (s * 8.8, -0.35, 0.8), (s * 8.8, -0.35, 2.6), 5, (0, 1, 0))
    S.bolts(k, m, (-7.0, -0.37, ZB + B + 0.3), (7.0, -0.37, ZB + B + 0.3), 14, (0, 1, 0)) if False else None
    for i in range(nseg):   # stropní průzory hangáru (zapuštěné řady) a větráky
        yc = y0 + (i + 0.5) * sl
        for sx in (-3.2, 3.2):
            S.window_row(k, m, sx, yc, ZB + B - 0.9, 1, (1.0, 0.7, 0.04), (0, 0, -1), 0.0) if False else None
    # bunkr: lamely, přídavné pláty, šrouby, madlo
    S.plating(k, m, -9.0, -3.5, 1.0, 1.8, 0.8, (1, 0, 0)) if False else None
    S.bolts(k, m, (-11.8, -5.9, 0.7), (-10.2, -5.9, 0.7), 4, (0, 1, 0))
    S.vt(k, m, -11.0, -2.0, 2.0, n=5, w=1.2, gap=0.2, along='y')
    S.hatch(k, m, -11.0, -4.8, 1.9, 0.4)
    S.ladder(k, m, -12.5, -3.5, 0.3, 1.4, (1, 0, 0), w=0.5) if False else None
    # osvětlení plochy: stožáry s reflektory
    for s in (-1, 1):
        m.cyl(0.1, 3.4, (s * 9.6, -5.0, 2.0), 'Z', 'body', 'cerna', 6, name='stozar_svetla')
        m.box((0.8, 0.3, 0.35), (s * 9.6, -5.0, 3.7), 'body', 'pancir', ch=0.05, name='reflektor', seam=0)
        S.opt(k, m, (s * 9.6, -5.17, 3.7), (0.6, 0.05, 0.2), (0, 1, 0))
    return m
