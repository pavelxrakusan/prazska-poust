"""Radar: obrněné stanoviště s otočným podstavcem (spin) a velkou fazetovou radarovou anténou na vidlici."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol_b as S
from mathutils import Vector

SPEC = {'typ': 'radar', 'kind': 'bld', 'len': 11.0, 'max_w': 11.0, 'max_h': 10.5, 'tris': 10000, 'nodes': ['spin']}


def build(k, coll=None):
    m = k.Model('radar', coll)
    S.slab(m, 0, 0, 11, 11, 0, 0.25, c=2.2)
    # stanoviště: zkosený pancéřový blok + klín s vjezdem
    S.armor(k, m, 0, 0.3, 7.4, 6.8, 0.25, 2.3, c=1.8, slope=0.45, taper=0.9, fy=0.2)
    S.fplate(m, [[(-1.8, -3.5, 0.25), (1.8, -3.5, 0.25), (1.3, -2.9, 1.5), (-1.3, -2.9, 1.5)],
             [(-1.5, -2.7, 0.25), (1.5, -2.7, 0.25), (1.3, -2.5, 1.7), (-1.3, -2.5, 1.7)]], name='klin_vstup')
    m.box((1.6, 0.08, 1.0), (0, -3.02, 0.95), 'body', 'cerna', name='vrata', seam=0)
    S.opt(k, m, (0, -3.07, 1.6), (1.7, 0.05, 0.14), (0, 1, 0), name='okno_vstup')
    S.hazard(m, -1.6, -3.55, 1.6, -3.3, 0.28, n=10, along='x')
    for s in (-1, 1):
        S.team_side(k, m, s * 3.68, -0.2, 1.1, 2.2, 0.8, side=s)
        S.vt(k, m, s * 3.4, 1.6, 1.6, n=5, w=0.5, gap=0.22, along='y')
        S.opt(k, m, (s * 3.4, -1.6, 1.75), (0.06, 1.2, 0.2), (-s, 0, 0), name='okno')
        m.box((0.5, 1.6, 0.45), (s * 3.45, 2.2, 0.55), name='agregat', ch=0.06)
        m.cyl(0.35, 1.4, (s * 4.3, 3.0, 0.6), 'Y', 'body', 'grafit', 10, name='nadrz')
        m.cyl(0.37, 0.12, (s * 4.3, 2.5, 0.6), 'Y', 'body', 'ocel', 10, name='nadrz_pas')
        m.cyl(0.37, 0.12, (s * 4.3, 3.5, 0.6), 'Y', 'body', 'ocel', 10, name='nadrz_pas')
        m.box((1.0, 0.8, 0.06), (s * 4.3, 3.0, 0.28), 'body', 'cerna', name='podstavec', seam=0)
    S.team_top(k, m, 0, 0.9, 2.55, 2.6, 1.4)
    S.team_top(k, m, 0, -1.8, 2.55, 2.0, 0.6)
    S.ant(k, m, -2.0, 2.2, 2.55, 3.2)
    S.ant(k, m, 2.0, 2.2, 2.55, 2.4)
    S.vt(k, m, 0, 3.0, 1.8, n=7, w=1.4, gap=0.22, along='x')
    # otočný stolek
    zb = 2.55
    m.cyl(1.7, 0.35, (0, 0.3, zb + 0.17), 'Z', 'body', 'grafit', 20, name='loziskovy_vencek')
    m.cyl(1.35, 0.5, (0, 0.3, zb + 0.5), 'Z', 'body', 'cerna', 20, name='loziskovy_zakl')
    zs = zb + 0.8
    cy = 0.3
    m.node('spin', (0, cy, zs))
    m.cyl(1.5, 0.3, (0, cy, zs + 0.1), 'Z', 'spin', 'grafit', 20, name='stolek')
    S.armor(k, m, 0, cy + 0.5, 4.2, 1.8, zs + 0.2, 0.7, c=0.5, slope=0.5, taper=0.3, node='spin', name='podstavec_vidlice')
    zc = zs + 3.9     # střed antény
    ay = cy - 0.1
    # vidlice
    for s in (-1, 1):
        S.armor(k, m, s * 1.85, cy + 0.5, 0.55, 1.2, zs + 0.8, zc - zs - 0.8, c=0.2, slope=0.4, taper=0.12, node='spin', name='rameno')
        m.cyl(0.34, 0.5, (s * 1.85, cy + 0.5, zc), 'X', 'spin', 'ocel', 12, name='cep')
        S.team_side(k, m, s * 2.12, cy + 0.5, zs + 1.9, 0.8, 0.9, 'spin', s)
    # parabola: fazetovaná miska, osa dopředu a nahoru
    n = 14
    xr = k.R('X', -35, (0, ay, zc))
    secs = []
    R_ = (0.3, 1.0, 1.8, 2.5, 2.9)
    for r in R_:
        yy = ay + 0.8 - 0.8 * (r / 2.9) ** 2
        secs.append([(r * math.cos(2 * math.pi * i / n), yy, zc + r * math.sin(2 * math.pi * i / n)) for i in range(n)])
    nf = len(secs)
    for r in reversed(R_):
        yy = ay + 0.8 - 0.8 * (r / 2.9) ** 2 + 0.2 + 0.12 * (r / 2.9)
        secs.append([(0.97 * r * math.cos(2 * math.pi * i / n), yy, zc + 0.97 * r * math.sin(2 * math.pi * i / n)) for i in range(n)])
    raw = secs
    secs = [S.xfp(sx, xr) for sx in secs]
    S.fplate(m, secs, 'spin', 'pancir', 'parabola', seam=0.06, fa=0.15, off=0.08, bevel=0)
    # okraj z tyčí a žebra na zadní straně
    rim = secs[nf - 1]
    for i in range(n):
        m.rod(rim[i], rim[(i + 1) % n], 0.07, 'spin', 'grafit', name='okraj')
        if i % 2 == 0:
            m.rod(rim[i], secs[0][i], 0.04, 'spin', 'grafit', name='zebro')
    # týmové plochy na antény: tři klíny na zadní straně
    for a in (0, 4, 10):
        pa = Vector(raw[2][a]); pb = Vector(raw[2][(a + 1) % n])
        c = (pa + pb) / 2
        m.box((0.9, 0.05, 0.5), tuple(c + Vector((0, 0.03, 0))), 'spin', 'team', name='team', seam=0, rot=xr)
    # budič na třech vzpěrách a jeho tyrkysová hlava
    f = Vector(xr @ Vector((0, ay - 1.9, zc)))
    for i in (0, 4, 9):
        m.rod(rim[i], f, 0.05, 'spin', 'grafit', name='vzpera')
    m.box((0.5, 0.5, 0.5), tuple(f), 'spin', 'pancir', ch=0.08, name='budic', seam=0)
    m.box((0.35, 0.05, 0.3), (0, ay - 1.9 - 0.27, zc), 'spin', 'optika', name='budic_optika', seam=0, rot=xr)
    # protizávaží vzadu
    m.box((1.6, 1.0, 1.0), (0, cy + 1.8, zs + 1.0), 'spin', 'pancir', ch=0.12, name='protizavazi')
    S.fv(k, m, 0, cy + 2.55, zs + 1.0, n=3, w=1.0, gap=0.2, d=(0, -1, 0), node='spin')
    S.lamp(k, m, (0, cy + 2.55, zs + 1.4), (0, -1, 0), 'spin', 0.2)
    # --- členitost stanoviště: žebříky, zábradlí střechy, poklopy, potrubí, kabely, přídavné pláty, šrouby věnce
    for s in (-1, 1):
        S.ladder(k, m, s * 1.3, 3.65, 0.3, 1.1, (0, -1, 0))
        S.plating(k, m, s * 3.3, -1.2, 1.15, 1.3, 0.7, (-s, 0, 0))
        S.plating(k, m, s * 3.3, 1.2, 1.15, 1.3, 0.7, (-s, 0, 0))
        S.bolts(k, m, (s * 3.7, -2.4, 0.5), (s * 3.7, 2.8, 0.5), 8, (-s, 0, 0))
        S.hatch(k, m, s * 2.1, -1.2, 2.9, 0.4)
        S.pipe(m, (s * 3.7, 0.5, 0.45), (s * 4.3, 0.5, 0.45), 0.1)
        S.pipe(m, (s * 4.3, 0.5, 0.45), (s * 4.3, 2.9, 0.45), 0.1)
        S.team_front(k, m, s * 2.6, -3.1, 0.75, 0.9, 0.7)
        m.box((0.9, 0.9, 0.5), (s * 3.2, -3.9, 0.5), 'body', 'pancir', ch=0.06, name='bedna')
        m.box((0.85, 0.85, 0.05), (s * 3.2, -3.9, 0.76), 'body', 'team', name='team', seam=0)
    S.rail(k, m, [(-1.7, -1.6, 2.55), (1.7, -1.6, 2.55), (1.7, 1.9, 2.55), (-1.7, 1.9, 2.55), (-1.7, -1.6, 2.55)], hgt=0.6, post_every=1.4)
    S.vt(k, m, 0, -0.4, 2.8, n=4, w=1.6, gap=0.2, along='y')
    for a in range(10):
        ang = a * math.pi / 5
        m.cyl(0.06, 0.12, (1.45 * math.cos(ang), cy + 1.45 * math.sin(ang), zs + 0.31), 'Z', 'spin', 'ocel', 6, name='vencik_sroub')
    for dy in (-0.8, 0.8):
        m.rod((-1.0, cy + dy, zs + 0.3), (-1.85, cy + 0.5, zs + 1.6), 0.05, 'spin', 'cerna', name='kabel')
    S.lamp(k, m, (0, -3.1, 2.4), (0, 1, 0), 'body', 0.18) if False else None
    for s in (-1, 1):
        m.cyl(0.08, 1.2, (s * 3.9, -3.2, 0.85), 'Z', 'body', 'cerna', 6, name='stozar_svetla')
        m.box((0.5, 0.25, 0.25), (s * 3.9, -3.2, 1.52), 'body', 'pancir', ch=0.04, name='reflektor', seam=0)
    return m
