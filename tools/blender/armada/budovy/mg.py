"""Kulometná věž (mg): zmenšená věž tanku s dvojitým kulometem na obrněném podstavci."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol_b as S

SPEC = {'typ': 'mg', 'kind': 'bld', 'len': 6.4, 'max_w': 6.4, 'max_h': 5.0, 'tris': 6000, 'nodes': ['head', 'usti']}


def build(k, coll=None):
    m = k.Model('mg', coll)
    S.slab(m, 0, 0, 6.4, 6.4, 0, 0.2, c=1.5)
    # podstavec: zkosený pancéřový blok se zlomem a klínem vpředu
    S.armor(k, m, 0, 0, 5.0, 5.0, 0.2, 1.3, c=1.3, slope=0.45, taper=0.55, fy=0.15)
    # přední klín (šikmý pancíř vstupu)
    m.plate([[(-1.0, -2.55, 0.2), (1.0, -2.55, 0.2), (0.7, -2.2, 1.0), (-0.7, -2.2, 1.0)],
             [(-0.8, -2.0, 0.2), (0.8, -2.0, 0.2), (0.7, -1.9, 1.2), (-0.7, -1.9, 1.2)]], name='klin')
    # boční výztuhy a lamely
    for s in (-1, 1):
        m.box((0.3, 1.6, 0.9), (s * 2.4, 0.9, 0.85), name='vyztuha', ch=0.08)
        S.vt(k, m, s * 2.18, 1.9, 0.95, n=4, w=0.35, gap=0.2, along='y')
        S.team_top(k, m, s * 2.4, 0.9, 1.4, 0.22, 1.3)
        S.window_row(k, m, s * 2.5, -0.55, 0.8, 3, (0.06, 0.25, 0.07), (-s, 0, 0), 0.42)
        S.bolts(k, m, (s * 2.5, 0.3, 0.6), (s * 2.5, -1.0, 0.6), 5, (-s, 0, 0))
        S.bolts(k, m, (s * 2.56, 0.3, 1.2), (s * 2.56, 1.5, 1.2), 4, (-s, 0, 0))
    S.opt(k, m, (0, -2.28, 0.9), (1.0, 0.05, 0.13), (0, 1, 0), name='optika_predni')
    S.vt(k, m, 0, 2.1, 1.15, n=5, w=0.9, gap=0.15, along='x')
    for s2 in (-1, 1):
        m.box((0.9, 0.7, 0.12), (s2 * 1.7, 1.7, 1.45), name='poklop', ch=0.03, seam=0)
        m.cyl(0.05, 0.9, (s2 * 2.05, -0.9, 1.2), 'Y', 'body', 'cerna', 6, name='madlo')
    # kruh a otočný věnec věže
    m.cyl(1.45, 0.12, (0, 0, 1.56), 'Z', 'body', 'grafit', 16, name='vencik_zakl')
    m.node('head', (0, 0, 1.62))
    m.cyl(1.35, 0.14, (0, 0, 1.68), 'Z', 'head', 'cerna', 16, name='vencik')
    # věž: klínová, šikmá čelo, zkosené boky (jako zmenšená věž tanku)
    S.armor(k, m, 0, 0.15, 2.4, 2.7, 1.75, 0.95, c=0.65, slope=0.5, taper=0.32, fy=0.55, node='head', name='vez')
    # čelní maska a optika
    m.plate([[(-0.7, -1.45, 2.0), (0.7, -1.45, 2.0), (0.6, -1.5, 2.55), (-0.6, -1.5, 2.55)],
             [(-0.9, -0.9, 1.9), (0.9, -0.9, 1.9), (0.75, -0.95, 2.6), (-0.75, -0.95, 2.6)]], node='head', name='maska')
    S.opt(k, m, (0, -1.53, 2.32), (0.8, 0.05, 0.12), (0, 1, 0), 'head', 'zam_okno')
    for s in (-1, 1):
        S.lamp(k, m, (s * 0.95, -1.15, 2.57), (0, 1, 0), 'head', 0.13)
        # dva kulomety: plášť (pancíř) + hlaveň + úsťová brzda
        x = s * 0.55
        m.box((0.34, 1.1, 0.34), (x, -1.8, 2.25), 'head', ch=0.05, seam=0, name='plast')
        m.cyl(0.075, 1.3, (x, -2.5, 2.25), 'Y', 'head', 'grafit', 8, name='hlaven')
        m.cyl(0.11, 0.35, (x, -3.05, 2.25), 'Y', 'head', 'ocel', 8, name='brzda')
        m.cyl(0.14, 0.12, (x, -2.85, 2.25), 'Y', 'head', 'cerna', 8, name='brzda2')
        m.node('usti' if s < 0 else 'usti2', (x, -3.2, 2.25), 'head')
        # dymovnice po bocích
        S.lib_part(k, m, 'dymovnice', (s * 1.15, 0.9, 2.4), sx=1.0, side=s, node='head')
    # RWS-zaměřovač nahoře a klobouk
    S.lib_part(k, m, 'rws', (0.55, 1.0, 2.84), sx=1.0, node='head')
    S.lib_part(k, m, 'zamerovac', (-0.5, 0.6, 2.85), sx=1.15, node='head')
    S.lib_part(k, m, 'zam_opt', (-0.5, 0.45, 2.96), sx=1.15, node='head')
    S.team_top(k, m, 0.0, 0.95, 2.71, 1.0, 0.7, 'head')
    S.team_side(k, m, 1.15, 0.3, 2.1, 0.8, 0.35, 'head', 1)
    S.team_side(k, m, -1.15, 0.3, 2.1, 0.8, 0.35, 'head', -1)
    S.vt(k, m, 0, 1.35, 2.5, n=4, w=0.7, gap=0.14, node='head', along='x')
    S.ant(k, m, -0.6, 0.85, 2.55, 2.0, 'head')
    # --- členitost: žebřík, poklopy, zábradlí, přídavné pláty, střelivo, žebra hlavní
    S.ladder(k, m, 0.9, 2.55, 0.25, 0.85, (0, -1, 0))
    for s in (-1, 1):
        S.hatch(k, m, s * 1.45, 0.9, 1.6)
        S.plating(k, m, s * 1.2, 0.5, 2.15, 0.9, 0.4, (-s, 0, 0), 'head')
        S.bolts(k, m, (s * 1.2, 1.1, 2.0), (s * 1.2, -0.3, 2.0), 4, (-s, 0, 0), node='head')
        m.box((0.45, 0.7, 0.4), (s * 1.12, 0.1, 2.45), 'head', 'pancir', ch=0.05, name='sklad_stfelu', seam=0)
        for yy in (-2.2, -2.6):
            m.cyl(0.11, 0.09, (s * 0.55, yy, 2.25), 'Y', 'head', 'ocel', 8, name='zebro_hlavne')
        S.opt(k, m, (s * 0.8, -1.53, 2.0), (0.4, 0.05, 0.08), (0, 1, 0), 'head', 'zam_okno2')
    S.vt(k, m, 0, -1.9, 1.5, n=3, w=0.9, gap=0.14, along='x')
    S.vt(k, m, 0, 0.55, 2.8, n=3, w=0.6, gap=0.14, node='head', along='y')
    return m
