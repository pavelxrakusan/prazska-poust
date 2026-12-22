"""Ženista: zdvižená svařovací maska na přilbě, batoh s plynovými lahvemi a nářadím, štít na levém předloktí, plazmová hořák v ruce."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol
from mathutils import Vector
SPEC = {'typ': 'engi', 'kind': 'inf', 'max_h': 1.85, 'tris': 12000, 'nodes': ['usti'],
        'pozn': 'tělo ze soldier.glb má 7752 tris (rozpočet 3000 nesplnitelný), výstroj ≈ 2,4 k tris'}


def build(k, coll=None):
    p = _spol.make(k, 'engi', coll)
    p.paint()
    p.helmet(team=True, crest=False)
    p.torso()
    p.belt(team=True)
    p.pauldrons(size=1.0)
    p.legs()
    p.arms(left=False)
    # zdvižená svařovací maska (sklopená na temeni přilby, hledí vpředu)
    f, u = _spol.Vector((0, -1, -0.28)), _spol.Vector((0, -0.28, 1))
    c0 = _spol.Vector((0.004, -0.215, 1.805))
    p.slab(c0, (0.25, 0.26, 0.035), f, u, 'Head', 'grafit', taper=(0.15, 0.12), ch=0.01, name='maska')
    p.slab(c0 + f.normalized() * 0.13 + u.normalized() * 0.0, (0.17, 0.03, 0.014), (0, 0, 1), (0, -1, -0.28), 'Head', 'optika', ch=0, seam=0, name='maska_okno', bevel=0)
    p.slab(c0 + u.normalized() * 0.02 - f.normalized() * 0.02, (0.06, 0.16, 0.012), f, u, 'Head', 'team', ch=0, seam=0, name='team_maska', bevel=0)
    # batoh: skříň + dvě plynové lahve + trubky
    p.slab((0.004, 0.155, 1.22), (0.30, 0.30, 0.14), (0, 0, 1), (0, 1, 0), 'Chest', 'pancir', taper=(0.2, 0.2), ch=0.014, name='batoh')
    for x in (-0.09, 0.1):
        p.ocyl(0.055, 0.5, (x, 0.255, 1.2), (0, 0, 1), 'Chest', 'ocel', 10, name='lahev')
        p.ocyl(0.057, 0.07, (x, 0.255, 1.3), (0, 0, 1), 'Chest', 'zluta', 10, name='lahev_pas')
        p.ocyl(0.04, 0.05, (x, 0.255, 1.47), (0, 0, 1), 'Chest', 'cerna', 8, r2=0.02, name='lahev_ventil')
    p.slab((0.004, 0.155, 1.39), (0.3, 0.14, 0.03), (0, 1, 0), (0, 0, 1), 'Chest', 'team', ch=0, seam=0, name='team_batoh', bevel=0)
    p.slab((0.004, 0.155, 1.02), (0.30, 0.14, 0.1), (0, 0, 1), (0, 1, 0), 'Chest', 'cerna', ch=0.01, seam=0, name='nastroje')
    # bedna s nářadím na boku
    p.slab((-0.215, -0.02, 0.9), (0.2, 0.26, 0.12), (0, 0, 1), (-1, 0, 0), 'Hips', 'pancir', taper=(0.1, 0.1), ch=0.012, name='bedna')
    p.slab((-0.285, -0.02, 0.9), (0.1, 0.18, 0.02), (0, 0, 1), (-1, 0, 0), 'Hips', 'team', ch=0, seam=0, name='team_bedna', bevel=0)
    # štít na levém předloktí
    E, W = p.P('LowerArm.L'), p.P('Wrist.L')
    d = (W - E).normalized()
    c = E.lerp(W, 0.5) + Vector((0.07, -0.04, 0.03))
    p.slab(c, (0.32, 0.36, 0.05), d, Vector((1, -0.25, 0)), 'LowerArm.L', 'pancir', taper=(0.2, 0.15), ch=0.012, name='stit')
    p.slab(c + Vector((0.025, -0.01, 0)), (0.1, 0.34, 0.012), d, Vector((1, -0.25, 0)), 'LowerArm.L', 'team', ch=0, seam=0, name='team_stit', bevel=0)
    p.slab(c + Vector((0.027, -0.01, 0.1)), (0.14, 0.03, 0.012), d, Vector((1, -0.25, 0)), 'LowerArm.L', 'optika', ch=0, seam=0, name='stit_okno', bevel=0)
    # plazmový hořák
    p.hold(0.2)
    p.wslab(0.12, 0.0, (0.07, 0.36, 0.08), 'pancir', 'horak_telo', taper=(0.2, 0.15))
    p.wslab(-0.02, -0.06, (0.04, 0.06, 0.14), 'grafit', 'horak_rukojet', seam=0)
    p.wcyl(0.37, 0.0, 0.032, 0.14, 'ocel', 8, r2=0.012, name='horak_tryska')
    p.wcyl(0.46, 0.0, 0.016, 0.05, 'optika', 8, name='horak_plamen')
    p.wslab(0.12, 0.05, (0.075, 0.1, 0.02), 'zluta', 'horak_pas', ch=0, seam=0)
    p.node('usti', tuple(p.wp(0.48, 0.0)))
    p.write_bones()
    return p
