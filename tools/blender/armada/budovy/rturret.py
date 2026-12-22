"""Raketová věž (rturret): obrněný podstavec a otočná věž se dvěma kontejnery raket (2×3 trubice), zvednutými o ~14°."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol_b as S
from mathutils import Vector

SPEC = {'typ': 'rturret', 'kind': 'bld', 'len': 6.4, 'max_w': 6.4, 'max_h': 5.2, 'tris': 6000, 'nodes': ['head']}


def build(k, coll=None):
    m = k.Model('rturret', coll)
    hz = S.bunker(k, m)
    S.armor(k, m, 0, 0.1, 2.6, 2.4, hz + 0.1, 0.8, c=0.7, slope=0.5, taper=0.3, fy=0.4, node='head', name='vez')
    zc = hz + 1.55
    xf = k.R('X', -14, (0, 0.2, zc))
    for s in (-1, 1):
        x = s * 1.35
        S.armor(k, m, x, 0.1, 1.5, 3.0, zc - 0.7, 1.4, c=0.3, slope=0.35, taper=0.15, node='head', xf=xf, name='kontejner')
        S.tube_array(m, x, -1.46, zc - 0.05, 2, 3, 0.2, 0.42, 0.5, node='head', xf=xf)
        m.box((0.75, 1.5, 0.03), (x, 0.4, zc + 0.71), 'head', 'team', name='team', seam=0, rot=xf)
        m.box((0.04, 0.5, 0.2), (x + s * 0.76, -0.7, zc + 0.1), 'head', 'optika', name='optika', seam=0, rot=xf)
        S.tube_array(m, x, -1.2, zc - 0.05, 2, 3, 0.13, 0.42, 0.1, node='head', xf=xf, mt='cervena', rim=False)
        S.lamp(k, m, (s * 0.9, -1.1, hz + 0.65), (0, 1, 0), 'head', 0.14)
        m.cyl(0.14, 0.5, (s * 0.7, 0.2, zc - 0.55), 'X', 'head', 'ocel', 8, name='cep')
    S.vt(k, m, 0, 1.2, hz + 0.95, n=4, w=0.8, gap=0.15, node='head', along='x')
    S.opt(k, m, (0, -1.1, hz + 0.45), (0.9, 0.05, 0.13), (0, 1, 0), 'head')
    S.team_top(k, m, 0, 0.4, hz + 0.9, 0.9, 0.9, 'head')
    S.ant(k, m, 0, 1.0, hz + 0.85, 2.2, 'head')
    S.lib_part(k, m, 'dymovnice', (-1.0, 1.0, hz + 0.95), sx=0.9, node='head', side=-1)
    S.lib_part(k, m, 'dymovnice', (1.0, 1.0, hz + 0.95), sx=0.9, node='head', side=1)
    S.window_row(k, m, 0, -1.1, hz + 0.6, 3, (0.2, 0.05, 0.07), (0, 1, 0), 0.5, along='x', node='head')
    S.hatch(k, m, 0.0, 0.5, hz + 1.1, 0.35, 'head')
    for s in (-1, 1):
        S.plating(k, m, s * 1.25, 0.3, hz + 0.45, 1.0, 0.35, (-s, 0, 0), 'head')
        S.bolts(k, m, (s * 1.3, 0.8, hz + 0.3), (s * 1.3, -0.6, hz + 0.3), 5, (-s, 0, 0), node='head')
        for dy in (-0.4, 0.8):
            m.rod((s * 0.9, dy, hz + 0.75), (s * 1.3, dy, zc - 0.5), 0.06, 'head', 'grafit', name='ramp_zvedaci')
        m.cyl(0.1, 1.0, (s * 0.95, 0.5, hz + 1.0), 'Y', 'head', 'ocel', 8, name='hydraulika')
        S.vt(k, m, s * 1.35, 0.4, zc + 0.6, n=3, w=0.4, gap=0.25, node='head', along='y')
        S.bolts(k, m, (s * 1.0, 1.0, zc + 0.3), (s * 1.7, 1.0, zc + 0.3), 4, (0, -1, 0), node='head') if False else None
    m.node('usti', (0, -1.7, zc), 'head')
    return m
