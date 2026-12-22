"""PVO věž (aa): okrouhlý obrněný podstavec, otočná nástavba s radarovou anténou na stožáru a dvěma kontejnery raket mířícími vzhůru."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol_b as S
from mathutils import Vector

SPEC = {'typ': 'aa', 'kind': 'bld', 'len': 6.4, 'max_w': 6.4, 'max_h': 6.6, 'tris': 6000, 'nodes': ['head']}


def build(k, coll=None):
    m = k.Model('aa', coll)
    hz = S.bunker(k, m, w=4.6, h=1.1, c=1.5, taper=0.5)
    # nástavba (otočná): nízký klínový blok, uprostřed stožár s radarem, po stranách dvojice kontejnerů ve V
    S.armor(k, m, 0, 0.0, 2.2, 2.6, hz + 0.1, 0.7, c=0.6, slope=0.5, taper=0.28, fy=0.3, node='head', name='vez')
    zt = hz + 0.8
    for s in (-1, 1):
        # kontejner raket: sklopený o ~55° od vodorovné, pant v ose x = s*1.45
        xf = k.R('X', -58, (s * 1.45, 0.0, zt + 0.2))
        S.armor(k, m, s * 1.45, 0.0, 1.05, 2.6, zt + 0.2, 0.9, c=0.28, slope=0.35, taper=0.12, node='head', xf=xf, name='kontejner')
        S.tube_array(m, s * 1.45, -1.3, zt + 0.65, 2, 2, 0.18, 0.4, 0.4, node='head', xf=xf)
        S.tube_array(m, s * 1.45, -1.0, zt + 0.65, 2, 2, 0.11, 0.4, 0.1, node='head', xf=xf, mt='cervena', rim=False)
        m.box((0.6, 1.3, 0.03), (s * 1.45, 0.2, zt + 1.12), 'head', 'team', name='team', seam=0, rot=xf)
        m.box((0.04, 0.5, 0.18), (s * 1.45 + s * 0.54, -0.6, zt + 0.65), 'head', 'optika', name='optika', seam=0, rot=xf)
        # podpěra kontejneru
        m.rod((s * 1.05, 0.5, zt - 0.1), (s * 1.4, 0.9, zt + 1.3), 0.07, 'head', 'grafit')
        m.cyl(0.14, 0.4, (s * 1.45, 0.0, zt + 0.2), 'X', 'head', 'ocel', 8, name='cep')
        S.lamp(k, m, (s * 0.9, -1.0, hz + 0.55), (0, 1, 0), 'head', 0.13)
    # stožár a radarová anténa (kruhová parabola, plocha dopředu)
    m.cyl(0.22, 1.0, (0, 0.55, zt + 0.45), 'Z', 'head', 'grafit', 8, name='stozar')
    m.cyl(0.14, 1.1, (0, 0.55, zt + 1.4), 'Z', 'head', 'cerna', 8, name='stozar2')
    zr = zt + 2.2
    xr = k.R('X', -35, (0, 0.55, zr))
    rings = []
    n = 12
    for r, dz in ((0.0, 0.0), (0.25, 0.04), (0.55, 0.14), (0.85, 0.3)):
        pass
    # dish jako loft: čtyři kruhové řezy (po osách y), vyhloubená miska
    secs = []
    for r, y in ((0.1, 0.0), (0.38, -0.06), (0.6, -0.16), (0.76, -0.3)):
        secs.append([(r * math.cos(2 * math.pi * i / 10), 0.55 + y, zr + r * math.sin(2 * math.pi * i / 10) * 0.7) for i in range(10)])
    secs = [S.xfp(sx, xr) for sx in secs]
    m.plate(secs, node='head', m='pancir', name='parabola', tri=True, seam=0.04)
    m.cyl(0.07, 0.5, tuple(xr @ Vector((0, 0.45, zr))), 'Y', 'head', 'cerna', 6, name='feed', rot=xr.to_3x3().to_4x4())
    m.cyl(0.18, 0.1, tuple(xr @ Vector((0, 0.15, zr))), 'Y', 'head', 'optika', 8, name='feed_hlava', rot=xr.to_3x3().to_4x4())
    m.box((0.3, 0.3, 0.3), (0, 0.55, zr - 0.2), 'head', 'pancir', ch=0.05, name='motor', seam=0)
    m.rod((0, 0.55, zr - 0.3), (0, 0.55, zt + 1.6), 0.09, 'head', 'ocel')
    S.team_top(k, m, 0, 0.9, hz + 0.78, 0.9, 0.8, 'head')
    S.vt(k, m, 0, 1.2, hz + 0.55, n=4, w=0.8, gap=0.14, node='head', along='x')
    S.opt(k, m, (0, -1.28, hz + 0.45), (0.9, 0.05, 0.13), (0, 1, 0), 'head')
    S.ant(k, m, 0.7, 1.1, hz + 0.6, 2.0, 'head')
    S.window_row(k, m, 0, -1.28, hz + 0.6, 3, (0.2, 0.05, 0.07), (0, 1, 0), 0.5, along='x', node='head')
    S.hatch(k, m, 0.0, -0.4, hz + 0.9, 0.3, 'head')
    for s in (-1, 1):
        S.plating(k, m, s * 1.05, 0.3, hz + 0.4, 1.0, 0.3, (-s, 0, 0), 'head')
        S.bolts(k, m, (s * 1.1, 0.9, hz + 0.3), (s * 1.1, -0.5, hz + 0.3), 5, (-s, 0, 0), node='head')
        m.cyl(0.09, 1.3, (s * 1.0, 0.3, zt + 0.3), 'Y', 'head', 'ocel', 8, name='hydraulika')
    for a in range(6):   # žebra mezi stožárem a nástavbou
        ang = a * math.pi / 3
        m.rod((0.4 * math.cos(ang), 0.55 + 0.4 * math.sin(ang), zt - 0.05), (0.22 * math.cos(ang), 0.55 + 0.22 * math.sin(ang), zt + 0.9), 0.04, 'head', 'grafit', name='zebro_stozar')
    m.node('usti', (0, -1.0, zt + 1.9), 'head')
    return m
