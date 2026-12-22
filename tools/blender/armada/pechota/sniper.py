"""Odstřelovač: kápě přes přilbu, plášť přes ramena a záda, dlouhá puška s velkou optikou a dvojnožkou."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol
from mathutils import Vector
SPEC = {'typ': 'sniper', 'kind': 'inf', 'max_h': 1.85, 'tris': 12000, 'nodes': ['usti'],
        'pozn': 'tělo ze soldier.glb má 7752 tris (rozpočet 3000 nesplnitelný), výstroj ≈ 2,5 k tris'}


def build(k, coll=None):
    p = _spol.make(k, 'sniper', coll)
    p.paint()
    cx, cy = 0.004, -0.148
    # kápě: kopule větší než přilba, vpředu stažená za hledí; lem na ramena
    rings = [p.ring(1.56, cx, cy, 0.165, 0.11, 0.19), p.ring(1.64, cx, cy, 0.17, 0.115, 0.185), p.ring(1.73, cx, cy, 0.155, 0.12, 0.175),
             p.ring(1.80, cx, cy, 0.11, 0.115, 0.14), p.ring(1.853, cx, cy - 0.01, 0.05, 0.06, 0.1)]
    p.loft(rings, 'Head', 'pancir', name='kapuce')
    p.slab((cx, cy - 0.005, 1.858), (0.05, 0.2, 0.012), (0, -1, 0), (0, 0, 1), 'Head', 'team', ch=0, seam=0, name='team_kapuce_hreben', bevel=0)
    p.visor()
    for s in (-1, 1):
        p.slab((cx + s * 0.172, cy - 0.01, 1.72), (0.1, 0.1, 0.012), (0, -1, 0), (s, 0, 0), 'Head', 'team', ch=0, seam=0, name='team_kapuce_bok', bevel=0)
    p.torso(heavy=0.95)
    p.belt()
    p.pauldrons(size=1.35, team=False)
    p.legs(knee=True)
    p.arms()
    # plášť: zadní plát, boční cípy a týmový prapor na levém rameni
    p.slab((0.004, 0.08, 1.14), (0.46, 0.70, 0.035), (0, 0.12, -1), (0, 1, 0.12), 'Chest', 'pancir', taper=(0.25, 0.1), ch=0.012, name='plast_zada')
    for s in (-1, 1):
        p.slab((s * 0.215, 0.0, 1.26), (0.30, 0.46, 0.03), (s * 0.12, 0, -1), (s, 0, 0.12), 'Chest', 'pancir', taper=(0.25, 0.2), ch=0.01, name='plast_bok')
    for i, (x, z, a) in enumerate(((-0.12, 0.98, 0.2), (0.1, 0.93, -0.3), (0.0, 1.0, 0.1))):   # cáry pláště
        p.slab((x, 0.12 + 0.01 * i, z), (0.12, 0.24, 0.03), (a, 0.1, -1), (0, 1, 0.1), 'Chest', 'grafit', taper=(0.4, 0.3), ch=0.006, seam=0, name='plast_cip')
    p.slab((0.2, -0.02, 1.52), (0.12, 0.2, 0.012), (0, -1, 0), (0.3, 0, 1), 'Chest', 'team', ch=0, seam=0, name='team_prapor', bevel=0)
    # dlouhá puška
    p.hold(0.15)
    p.wslab(0.12, 0.03, (0.06, 0.52, 0.09), 'pancir', 'pusku_telo', taper=(0.2, 0.15))
    p.wslab(-0.22, 0.01, (0.055, 0.26, 0.11), 'grafit', 'pusku_pazba', taper=(0.2, 0.3), seam=0)
    p.wslab(0.55, 0.02, (0.05, 0.42, 0.06), 'pancir', 'pusku_predpazbi', taper=(0.2, 0.15))
    p.wslab(0.1, -0.1, (0.035, 0.08, 0.14), 'cerna', 'zasobnik', seam=0)
    p.wcyl(0.98, 0.03, 0.017, 0.6, 'cerna', 8, name='hlaven')
    p.wcyl(1.27, 0.03, 0.026, 0.08, 'ocel', 8, name='usti_brzda')
    p.wcyl(0.12, 0.13, 0.04, 0.38, 'grafit', 10, name='optika_telo')
    p.wcyl(-0.07, 0.13, 0.05, 0.05, 'cerna', 10, r2=0.04, name='optika_okular')
    p.wcyl(0.32, 0.13, 0.05, 0.06, 'cerna', 10, r2=0.056, name='optika_objektiv')
    p.wcyl(0.355, 0.13, 0.04, 0.012, 'optika', 10, name='optika_sklo')
    p.wcyl(0.12, 0.13, 0.044, 0.05, 'team', 10, name='team_optika_pas')
    for s in (0.0,):
        p.wslab(0.07, 0.075, (0.035, 0.05, 0.05), 'cerna', 'optika_pata', seam=0)
        p.wslab(0.24, 0.075, (0.035, 0.05, 0.05), 'cerna', 'optika_pata2', seam=0)
    # dvojnožka
    for sx in (-1, 1):
        a = p.wp(0.78, 0.0, sx * 0.0)
        b = p.wp(0.78, -0.2, sx * 0.14)
        d = (b - p.wp(0.62, -0.02, 0)).normalized()
        p.ocyl(0.01, (b - p.wp(0.62, -0.02, 0)).length, (b + p.wp(0.62, -0.02, 0)) / 2, d, 'Wrist.R', 'ocel', 6, name='dvojnozka')
    p.node('usti', tuple(p.wp(1.32, 0.03)))
    p.write_bones()
    return p
