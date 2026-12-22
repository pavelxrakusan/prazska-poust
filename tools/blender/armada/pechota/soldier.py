"""Pěšák s puškou: tank_v2 styl na kostře soldier.glb (pancéřové pláty, grafitový oblek, tyrkysové hledí, týmová helma a ramena)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol
SPEC = {'typ': 'soldier', 'kind': 'inf', 'max_h': 1.85, 'tris': 11500, 'nodes': ['usti'],
        'pozn': 'tělo ze soldier.glb má 7752 tris (rozpočet 3000 nesplnitelný), výstroj ≈ 1,5–2 k tris'}


def build(k, coll=None):
    p = _spol.make(k, 'soldier', coll)
    p.paint()
    p.helmet()
    p.torso()
    p.belt()
    p.pauldrons()
    p.legs()
    p.arms()
    # batoh
    p.slab((0.004, 0.155, 1.27), (0.26, 0.26, 0.10), (0, 0, 1), (0, 1, 0), 'Chest', 'pancir', taper=(0.2, 0.2), ch=0.014, name='batoh')
    p.slab((0.004, 0.205, 1.27), (0.12, 0.18, 0.03), (0, 0, 1), (0, 1, 0), 'Chest', 'team', ch=0.0, seam=0, name='team_batoh', bevel=0)
    # puška
    p.hold(0.15)
    p.wslab(0.16, 0.03, (0.055, 0.40, 0.08), 'pancir', 'pusku_telo', taper=(0.2, 0.15))
    p.wslab(-0.19, 0.0, (0.05, 0.22, 0.095), 'grafit', 'pusku_pazba', taper=(0.2, 0.3), seam=0)
    p.wslab(0.45, 0.02, (0.05, 0.30, 0.055), 'pancir', 'pusku_predpazbi', taper=(0.2, 0.15))
    p.wslab(0.14, -0.11, (0.035, 0.07, 0.14), 'cerna', 'zasobnik', seam=0)
    p.wslab(0.2, 0.09, (0.04, 0.12, 0.04), 'cerna', 'zameric', seam=0)
    p.wslab(0.265, 0.09, (0.03, 0.02, 0.03), 'optika', 'zameric_opt', ch=0, seam=0)
    p.wcyl(0.70, 0.015, 0.014, 0.26, 'cerna', 8, name='hlaven')
    p.wcyl(0.84, 0.015, 0.02, 0.06, 'ocel', 8, name='usti_brzda')
    p.wslab(-0.13, 0.055, (0.04, 0.06, 0.012), 'team', 'team_puska', ch=0, seam=0)
    p.node('usti', tuple(p.wp(0.88, 0.015)))
    p.write_bones()
    return p
