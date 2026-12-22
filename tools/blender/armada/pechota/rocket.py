"""Raketometník: raketomet na pravé ruce (dlouhá trubice s kuželem vzadu) + velký batoh s raketami čnícími nad ramena."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol
from mathutils import Vector
SPEC = {'typ': 'rocket', 'kind': 'inf', 'max_h': 1.85, 'tris': 12500, 'nodes': ['usti'],
        'pozn': 'tělo ze soldier.glb má 7752 tris (rozpočet 3000 nesplnitelný), výstroj ≈ 2,5 k tris'}


def build(k, coll=None):
    p = _spol.make(k, 'rocket', coll)
    p.paint()
    p.helmet(heavy=1.04)
    p.torso(heavy=1.05)
    p.belt()
    p.pauldrons(size=1.1)
    p.legs()
    p.arms()
    # batoh se třemi raketami (špičky čnějí nad rameny)
    p.slab((0.004, 0.16, 1.24), (0.30, 0.34, 0.14), (0, 0, 1), (0, 1, 0), 'Chest', 'pancir', taper=(0.2, 0.2), ch=0.014, name='batoh')
    for i, x in enumerate((-0.085, 0.004, 0.093)):
        p.ocyl(0.037, 0.46, (x, 0.19, 1.50), (0, 0.06, 1), 'Chest', 'grafit', 8, name='raketa_telo')
        p.ocyl(0.036, 0.09, (x, 0.19, 1.77), (0, 0.06, 1), 'Chest', 'team', 8, r2=0.004, name='team_raketa_hlavice')
    p.slab((0.004, 0.245, 1.22), (0.22, 0.20, 0.03), (0, 0, 1), (0, 1, 0), 'Chest', 'team', ch=0, seam=0, name='team_batoh', bevel=0)
    # raketomet v pravé ruce
    p.hold(0.2)
    p.wcyl(0.16, 0.07, 0.07, 1.0, 'pancir', 10, name='trubice')
    p.wcyl(0.69, 0.07, 0.092, 0.09, 'ocel', 10, name='ustovy_kruh')
    p.wcyl(-0.40, 0.07, 0.09, 0.16, 'cerna', 10, r2=0.05, name='dyza')
    p.wcyl(0.28, 0.07, 0.077, 0.11, 'team', 10, name='team_pas')
    p.wslab(0.05, 0.0, (0.05, 0.08, 0.10), 'cerna', 'rukojet', seam=0)
    p.wslab(0.38, 0.14, (0.04, 0.16, 0.05), 'cerna', 'zameric', seam=0)
    p.wslab(0.40, 0.095, (0.045, 0.1, 0.04), 'grafit', 'zameric_pata', seam=0)
    p.wslab(0.476, 0.14, (0.03, 0.02, 0.03), 'optika', 'zameric_opt', ch=0, seam=0)
    p.wslab(-0.05, 0.13, (0.06, 0.14, 0.05), 'pancir', 'zadni_zam', taper=(0.2, 0.2))
    p.node('usti', tuple(p.wp(0.70, 0.07)))
    p.write_bones()
    return p
