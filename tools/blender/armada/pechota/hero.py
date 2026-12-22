"""Velitel (hrdina) 2,0 m: těžký bojový oblek, vysoký týmový hřeben přilby, velká ramena, plášť s týmovou podšívkou, velitelský modul s anténou a praporkem."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol
from mathutils import Vector
SPEC = {'typ': 'hero', 'kind': 'inf', 'max_h': 2.08, 'tris': 15000, 'nodes': ['usti'],
        'pozn': 'tělo ze soldier.glb má 7752 tris (rozpočet 5000 nesplnitelný), výstroj ≈ 4 k tris; výška 2,0 m včetně hřebenu přilby'}


def build(k, coll=None):
    # originál s přilbou a hřebenem má 1,915 m → F = 2,0 / 1,915 (make dělí 1,855)
    p = _spol.make(k, 'hero', coll, height=2.0 * 1.855 / 1.915)
    p.paint()
    p.helmet(heavy=1.12, crest=False)
    cx, cy = 0.004, -0.148
    # velký hřeben: svislá týmová ploutev od čela k zátylku + 
    p.slab((cx, cy + 0.01, 1.865), (0.09, 0.24, 0.022), (0, -1, 0), (1, 0, 0), 'Head', 'team', taper=(0.3, 0.1), ch=0, seam=0, name='team_hreben', bevel=0)
    p.torso(heavy=1.2)
    # velitelský znak na hrudi
    p.slab((0.004, -0.292, 1.33), (0.16, 0.12, 0.02), (0, 0, 1), (0, -1, 0), 'Chest', 'team', taper=(0.3, 0.3), ch=0.004, seam=0, name='team_hrud', bevel=0)
    p.slab((0.004, -0.305, 1.33), (0.04, 0.07, 0.016), (0, 0, 1), (0, -1, 0), 'Chest', 'optika', ch=0, seam=0, name='hrud_opt', bevel=0)
    p.belt(team=True)
    p.pauldrons(size=1.4, team=True)
    p.legs(thigh=1.2)
    p.arms(guard=1.25)
    for s, side in ((1, 'L'), (-1, 'R')):   # druhá vrstva: ramenní lamely a lokty
        j = p.P(f'UpperArm.{side}')
        p.slab(j + Vector((s * 0.1, 0.0, -0.06)), (0.15, 0.16, 0.035), (0, -1, 0), (s * 0.9, 0, 0.3), f'UpperArm.{side}', 'grafit', taper=(0.2, 0.2), ch=0.008, seam=0, name='lamela')
    # plášť: zadní plát a boční cípy, týmová podšívka
    p.slab((0.004, 0.085, 1.12), (0.5, 0.78, 0.035), (0, 0.1, -1), (0, 1, 0.1), 'Chest', 'pancir', taper=(0.3, 0.1), ch=0.012, name='plast_zada')
    p.slab((0.004, 0.065, 1.12), (0.42, 0.7, 0.014), (0, 0.1, -1), (0, -1, -0.1), 'Chest', 'team', taper=(0.3, 0.1), ch=0, seam=0, name='team_plast_podsivka', bevel=0)
    for s in (-1, 1):
        p.slab((s * 0.225, 0.0, 1.24), (0.30, 0.5, 0.03), (s * 0.1, 0, -1), (s, 0, 0.1), 'Chest', 'pancir', taper=(0.25, 0.2), ch=0.01, name='plast_bok')
    # velitelský modul na zádech s anténou a praporkem
    p.slab((0.004, 0.15, 1.42), (0.22, 0.2, 0.1), (0, 0, 1), (0, 1, 0), 'Chest', 'grafit', taper=(0.2, 0.2), ch=0.01, name='modul')
    p.slab((0.004, 0.205, 1.42), (0.12, 0.1, 0.012), (0, 0, 1), (0, 1, 0), 'Chest', 'optika', ch=0, seam=0, name='modul_opt', bevel=0)
    p.ocyl(0.012, 0.42, (0.1, 0.15, 1.66), (0, 0, 1), 'Chest', 'cerna', 6, name='antena')
    p.slab((0.1, 0.15, 1.82), (0.22, 0.012, 0.11), (1, 0, 0), (0, 1, 0), 'Chest', 'team', ch=0, seam=0, name='team_prapor', bevel=0)
    # těžká puška
    p.hold(0.15)
    p.wslab(0.14, 0.03, (0.075, 0.40, 0.10), 'pancir', 'pusku_telo', taper=(0.2, 0.15))
    p.wslab(-0.19, 0.0, (0.06, 0.24, 0.11), 'grafit', 'pusku_pazba', taper=(0.2, 0.3), seam=0)
    p.wslab(0.5, 0.02, (0.07, 0.36, 0.07), 'pancir', 'pusku_predpazbi', taper=(0.2, 0.15))
    p.wslab(0.14, -0.12, (0.04, 0.08, 0.15), 'cerna', 'zasobnik', seam=0)
    p.wslab(0.22, 0.095, (0.045, 0.14, 0.045), 'cerna', 'zameric', seam=0)
    p.wslab(0.3, 0.095, (0.035, 0.02, 0.035), 'optika', 'zameric_opt', ch=0, seam=0)
    p.wcyl(0.79, 0.02, 0.018, 0.42, 'cerna', 8, name='hlaven')
    p.wcyl(0.99, 0.02, 0.028, 0.09, 'ocel', 8, name='usti_brzda')
    p.wslab(0.3, 0.065, (0.08, 0.1, 0.015), 'team', 'team_puska', ch=0, seam=0)
    p.wslab(0.5, 0.065, (0.08, 0.1, 0.015), 'optika', 'puska_pruh', ch=0, seam=0)
    p.node('usti', tuple(p.wp(1.04, 0.02)))
    p.write_bones()
    return p
