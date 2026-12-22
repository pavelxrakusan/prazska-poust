"""Opravář vozidel (mech) 6x6 bez zbraně: kabina vpředu s majáky, korba s bednami nářadí, otočný jeřáb (head) s hákem."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol as S
from mathutils import Vector

SPEC = {'typ': 'mech', 'kind': 'veh', 'len': 7.6, 'max_w': 3.4, 'tris': 12000, 'nodes': ['head']}

R = 0.72
XW = 1.30
WY = (-2.5, 0.95, 2.55)
CR = Vector((0, 2.35, 1.45))   # pivot jeřábu
EL = 24.0


def build(k, coll=None):
    m = k.Model('mech', coll)
    # ---- podvozek a rám
    S.hull(k, m, [
        (-3.7, .72, .78, .92, .96, .82, 1.18),
        (-3.0, .88, .68, 1.06, .98, .96, 1.32),
        (-1.9, .9, .68, 1.08, 1.0, 1.0, 1.38),
        (0.0, .9, .68, 1.08, 1.0, 1.0, 1.38),
        (3.0, .9, .68, 1.08, 1.0, 1.0, 1.38),
        (3.78, .75, .76, .95, 1.0, .88, 1.3)], jit=0.03, seed=4, name='podvozek')
    for y in WY:
        S.axle(m, y, XW, R, diff=0.28)
        for sx in (-1, 1):
            S.wheel2(k, m, (sx * XW, y, R), R, 0.55)
            S.suspension(m, XW - 0.22, 0.85, y, R, 0.95, 'body', sx)
            x0, x1 = (1.04, 1.64) if sx > 0 else (-1.64, -1.04)
            S.fender(m, x0, x1, y, R, R + 0.09)
    for sx in (-1, 1):   # prahy a stupně mezi koly
        for y0, y1 in ((-1.45, 0.1), (1.7, 1.8)):
            if y1 - y0 > 0.5:
                m.box((0.5, y1 - y0, 0.14), (sx * 1.35, (y0 + y1) / 2, 0.98), 'body', 'grafit', name='stupen', seam=0)
        S.skirt(k, m, sx, -1.7, 0.15, 1.12, 0.45, 2, 1.1)
    m.box((1.9, 7.2, 0.1), (0, 0, 0.62), 'body', 'grafit', name='kryt_dna', seam=0)
    # ---- kabina
    S.hull(k, m, [
        (-3.55, .88, 1.3, .94, 1.6, .76, 2.0),
        (-2.95, 1.05, 1.3, 1.1, 1.9, .94, 2.5),
        (-1.9, 1.05, 1.3, 1.1, 1.9, .94, 2.5)], jit=0.025, seed=7, name='kabina')
    S.window(k, m, (0, -3.27, 2.02), 1.2, 0.3, 3, -48)
    for sx in (-1, 1):
        S.window(k, m, (sx * 1.07, -2.45, 2.1), 0.8, 0.26, 2, 0, 'x')
        m.team_panel((sx * 1.12, -2.45, 1.62), (1.0, 0.3), 'x')
        m.cyl(0.07, 0.1, (sx * 1.14, -2.1, 1.52), 'X', 'body', 'ocel', 8, name='klika')
    m.box((1.3, 1.0, 0.07), (0, -2.45, 2.49), 'body', 'pancir', name='strecha_vrstva', ch=0.04, seam=0.03)
    S.tpanel(m, (0, -2.45, 2.51), (0.9, 0.7), 'z', 'body', 0.1)
    for sx in (-1, 1):   # majáky
        m.cyl(0.12, 0.2, (sx * 0.45, -2.1, 2.66), 'Z', 'body', 'optika', 10, name='majak')
        m.cyl(0.15, 0.08, (sx * 0.45, -2.1, 2.55), 'Z', 'body', 'cerna', 10, name='majak_pata')
    m.box((1.2, 0.1, 0.1), (0, -3.05, 2.4), 'body', 'optika', name='listy_strecha', seam=0)
    # ---- příď: nárazník, naviják, světla
    m.box((1.9, 0.22, 0.28), (0, -3.82, 0.82), 'body', 'grafit', name='naraznik', seam=0)
    m.cyl(0.2, 1.2, (0, -3.86, 0.85), 'X', 'body', 'ocel', 10, name='navijak')
    for sx in (-1, 1):
        m.box((0.4, 0.3, 0.25), (sx * 0.7, -3.72, 1.02), 'body', 'pancir', name='klin', ch=0.05, seam=0.03)
        m.light((sx * 0.6, -3.7, 1.12), 'body', 0.24)
        m.light((sx * 0.55, 3.75, 1.12), 'body', 0.2)
    m.vents(0, -3.2, 1.32, 3, 0.7, 0.2, along='y')
    # ---- korba: bedny nářadí po stranách, rampa uprostřed
    for sx in (-1, 1):
        for y, ln, h in ((-1.1, 0.95, 0.62), (0.0, 0.95, 0.72), (1.1, 0.95, 0.6)):
            S.crate(m, (sx * 0.78, y, 1.38 + h / 2), (0.64, ln, h), 'body', sx)
        m.box((0.08, 3.6, 0.14), (sx * 1.1, 0.0, 1.36), 'body', 'grafit', name='lista_korby', seam=0)
        m.box((0.4, 0.5, 0.3), (sx * 0.75, 3.15, 1.55), 'body', 'pancir', name='bedna_zad', ch=0.05, seam=0.03)
        m.cyl(0.09, 0.35, (sx * 0.5, 3.45, 1.42), 'Z', 'body', 'cerna', 8, name='drzak')
    for i in range(4):
        m.box((0.9, 0.05, 0.06), (0, -1.72, 1.5 + i * 0.12), 'body', 'cerna', name='lamela_zadni_stena', seam=0)
    m.box((1.2, 0.2, 1.1), (0, -1.82, 1.88), 'body', 'pancir', name='prepazka', ch=0.05, seam=0.03)
    S.tpanel(m, (0, -1.72, 2.0), (0.8, 0.5), 'y', 'body', 0.06)
    # ---- jeřáb (head)
    m.cyl(0.62, 0.12, tuple(CR + Vector((0, 0, -0.04))), 'Z', 'body', 'cerna', 16, name='loziska')
    m.node('head', tuple(CR))
    m.cyl(0.55, 0.3, tuple(CR + Vector((0, 0, 0.15))), 'Z', 'head', 'grafit', 16, name='otocna_deska')
    m.box((0.95, 1.2, 0.3), tuple(CR + Vector((0, 0.1, 0.44))), 'head', 'pancir', name='podstavec', ch=0.06, taper=(0.1, 0.1), seam=0.03)
    m.box((0.7, 0.55, 0.42), tuple(CR + Vector((0, 0.5, 0.78))), 'head', 'pancir', name='protivaha', ch=0.05, seam=0.03)
    S.tpanel(m, tuple(CR + Vector((0, 0.5, 0.96))), (0.5, 0.35), 'z', 'head', 0.08)
    m.box((0.4, 0.45, 0.4), tuple(CR + Vector((0.62, -0.05, 0.75))), 'head', 'pancir', name='ovladani', ch=0.05, seam=0.03)
    m.box((0.02, 0.3, 0.2), tuple(CR + Vector((0.83, -0.05, 0.8))), 'head', 'optika', name='ovladani_opt', seam=0)
    PV = CR + Vector((0, -0.1, 0.95))
    for sx in (-1, 1):
        m.box((0.07, 0.5, 0.7), tuple(PV + Vector((sx * 0.22, 0.05, -0.1))), 'head', 'pancir', name='uchyt', ch=0.05, seam=0.03)
    e = math.radians(EL)
    d = Vector((0, -math.cos(e), math.sin(e)))
    A = PV
    B = A + d * 2.0
    C = B + d * 1.5
    S.beam(m, A - d * 0.2, B, 0.17, 0.2, 0.15, 0.17, 'head', 'pancir', 'vyloznik1')
    S.beam(m, B - d * 0.4, C, 0.12, 0.14, 0.1, 0.12, 'head', 'grafit', 'vyloznik2', seam=0)
    S.beam(m, B - d * 0.1, B + d * 0.45, 0.19, 0.22, 0.19, 0.22, 'head', 'pancir', 'objimka', seam=0.03)
    for sx in (-1, 1):   # týmový pruh na bocích výložníku
        m.team_panel(tuple((A + B) / 2 + Vector((sx * 0.18, 0, 0.0))), (0.02, 0.9), 'x', 'head') if False else None
    # tým na boku výložníku: tenká deska ve směru výložníku
    mid = (A + d * 0.6 + B) / 2
    for sx in (-1, 1):
        S.beam(m, A + d * 0.3 + Vector((sx * 0.172, 0, 0)), B - d * 0.4 + Vector((sx * 0.172, 0, 0)), 0.012, 0.1, 0.012, 0.1, 'head', 'team', 'vyloznik_team', seam=0, ch=0)
    # hydraulika
    h0 = CR + Vector((0, 0.5, 0.45))
    h1 = A + d * 1.15 + Vector((0, 0, -0.18))
    m.rod(tuple(h0), tuple(h0 * 0.45 + h1 * 0.55), 0.09, 'head', 'grafit', 8, name='valec')
    m.rod(tuple(h0 * 0.5 + h1 * 0.5), tuple(h1), 0.05, 'head', 'ocel', 8, name='pist')
    # kladka, lano, hák
    m.cyl(0.17, 0.3, tuple(C + Vector((0, -0.03, 0.0))), 'X', 'head', 'cerna', 12, name='kladka')
    hook = C + Vector((0, -0.05, -1.25))
    m.rod(tuple(C + Vector((0, -0.05, -0.05))), tuple(hook + Vector((0, 0, 0.25))), 0.022, 'head', 'cerna', 4, name='lano')
    m.box((0.28, 0.2, 0.3), tuple(hook + Vector((0, 0, 0.08))), 'head', 'grafit', name='hakovy_blok', ch=0.05, seam=0)
    m.box((0.2, 0.01, 0.06), tuple(hook + Vector((0, -0.11, 0.1))), 'head', 'team', name='blok_team', seam=0)
    m.cyl(0.04, 0.25, tuple(hook + Vector((0, 0, -0.15))), 'Z', 'head', 'ocel', 8, name='hak_stopka')
    m.cyl(0.11, 0.05, tuple(hook + Vector((0, 0, -0.32))), 'X', 'head', 'ocel', 10, name='hak_oko')
    m.cyl(0.09, 0.2, tuple(C + Vector((0, 0, 0.18))), 'Z', 'head', 'optika', 10, name='majak_jerabu')
    for sx in (-1, 1):
        S.bolts(m, (sx * 0.8, -3.2, 2.2), (sx * 0.9, -2.0, 2.52), 6, 'Z')
        S.bolts(m, (sx * 1.0, -3.4, 1.28), (sx * 1.0, -1.9, 1.38), 5, 'Z')
        for y, top in ((-1.1, 2.0), (0.0, 2.1), (1.1, 1.98)):
            m.rod((sx * 0.6, y - 0.3, top - 0.01), (sx * 0.6, y + 0.3, top - 0.01), 0.025, 'body', 'ocel', 6, name='drzak_naradi')
        m.box((0.09, 0.9, 0.12), (sx * 1.2, 3.55, 0.88), 'body', 'grafit', name='vyloznik_podpery', seam=0)
        m.box((0.45, 0.45, 0.06), (sx * 1.2, 3.55, 0.7), 'body', 'pancir', name='podpera_patka', ch=0.03, seam=0.02)
        m.rod((sx * 1.2, 3.4, 0.75), (sx * 1.2, 3.4, 0.9), 0.05, 'body', 'ocel', 6, name='podpera_sloupek')
    for i in range(4):
        m.box((0.7, 0.05, 0.05), (0, 3.79, 0.9 + i * 0.1), 'body', 'cerna', name='zaluzie_zad', seam=0)
    m.antenna((-0.9, 3.55, 1.34), 2.0)
    return m
