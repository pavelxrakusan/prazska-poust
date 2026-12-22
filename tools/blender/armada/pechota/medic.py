"""Zdravotník: lehčí pancíř, velká zdravotnická brašna na zádech a na boku s tyrkysovým křížem (optika), pistole v ruce."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol
from mathutils import Vector
SPEC = {'typ': 'medic', 'kind': 'inf', 'max_h': 1.85, 'tris': 11500, 'nodes': ['usti'],
        'pozn': 'tělo ze soldier.glb má 7752 tris (rozpočet 3000 nesplnitelný), výstroj ≈ 2 k tris'}


def cross(p, c, f, u, node, s=1.0, name='kriz'):
    """Tyrkysový kříž (optika) jako dvě tenké desky na ploše s normálou u."""
    p.slab(c, (0.2 * s, 0.065 * s, 0.014), f, u, node, 'optika', ch=0, seam=0, name=name, bevel=0)
    p.slab(c, (0.065 * s, 0.2 * s, 0.014), f, u, node, 'optika', ch=0, seam=0, name=name, bevel=0)


def build(k, coll=None):
    p = _spol.make(k, 'medic', coll)
    p.paint()
    p.helmet()
    p.torso(heavy=0.95)
    p.belt()
    p.pauldrons(size=0.9)
    p.legs(shin=False)
    p.arms(guard=0.85)
    # velká brašna na zádech s křížem a týmovým víkem
    p.slab((0.004, 0.165, 1.25), (0.30, 0.36, 0.16), (0, 0, 1), (0, 1, 0), 'Chest', 'pancir', taper=(0.15, 0.15), ch=0.016, name='brasna')
    p.slab((0.004, 0.165, 1.44), (0.30, 0.17, 0.03), (0, 1, 0), (0, 0, 1), 'Chest', 'team', taper=(0.15, 0.15), ch=0, seam=0, name='team_vicko', bevel=0)
    cross(p, (0.004, 0.265, 1.23), (1, 0, 0), (0, 1, 0), 'Chest', 1.0, 'kriz_zada')
    # postranní brašna na pravém boku a kříž na hrudi
    p.slab((-0.2, -0.0, 0.95), (0.13, 0.22, 0.17), (0, 0, 1), (-1, 0, 0), 'Hips', 'pancir', taper=(0.15, 0.15), ch=0.012, name='bok_brasna')
    cross(p, (-0.275, 0.0, 0.95), (0, 1, 0), (-1, 0, 0), 'Hips', 0.55, 'kriz_bok')
    cross(p, (0.07, -0.28, 1.29), (1, 0, 0), (0, -1, 0), 'Chest', 0.3, 'kriz_hrud')
    # zásobník / lahev na boku zad a anténa kolem kříže
    p.ocyl(0.045, 0.3, (0.16, 0.16, 1.2), (0, 0, 1), 'Chest', 'ocel', 8, name='lahev')
    p.ocyl(0.05, 0.03, (0.16, 0.16, 1.365), (0, 0, 1), 'Chest', 'team', 8, name='team_lahev_vicko')
    # pistole
    p.hold(0.15)
    p.wslab(0.07, 0.02, (0.04, 0.2, 0.07), 'pancir', 'pistole_telo', taper=(0.2, 0.2), seam=0)
    p.wslab(0.0, -0.045, (0.035, 0.05, 0.1), 'grafit', 'pistole_rukojet', seam=0)
    p.wcyl(0.2, 0.025, 0.014, 0.1, 'cerna', 8, name='pistole_hlaven')
    p.wslab(0.07, 0.065, (0.015, 0.1, 0.012), 'team', 'team_pistole', ch=0, seam=0)
    p.node('usti', tuple(p.wp(0.25, 0.025)))
    p.write_bones()
    return p
