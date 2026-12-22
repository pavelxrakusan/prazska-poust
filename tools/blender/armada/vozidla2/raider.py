"""Pouštní stíhač (raider, Pouštní klany): lehký otevřený rám s přivařenými pláty, velká kola s dlouhým pérováním,
raketnice 3x2 na otočném čepu vzadu (head), rolovací klec, výfuky, nádrže, anténa s týmovým praporkem."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol as S
from mathutils import Vector, Matrix

SPEC = {'typ': 'raider', 'kind': 'veh', 'len': 5.6, 'max_w': 3.0, 'tris': 9000, 'nodes': ['head', 'usti']}

R = 0.78
XW = 1.09
WY = (-1.75, 1.55)
PIV = Vector((0, 1.65, 1.78))
EL = 18.0


def build(k, coll=None):
    m = k.Model('raider', coll)
    # ---- rám: dva nosníky, příčníky, podlaha
    for sx in (-1, 1):
        m.rod((sx * 0.55, -2.55, 0.8), (sx * 0.55, 2.6, 0.8), 0.07, 'body', 'grafit', 8, name='nosnik')
        m.rod((sx * 0.55, -2.55, 1.0), (sx * 0.55, 2.6, 1.0), 0.05, 'body', 'grafit', 6, name='nosnik_h')
    for y in (-2.5, -0.95, 0.4, 2.0, 2.6):
        m.box((1.25, 0.1, 0.12), (0, y, 0.9), 'body', 'grafit', name='pricnik', seam=0)
    m.box((1.3, 3.0, 0.08), (0, 0.25, 0.86), 'body', 'pancir', name='podlaha', seam=0.04)
    # ---- kapota a přivařené pláty
    S.hull(k, m, [
        (-2.7, .42, .82, .55, .95, .42, 1.05),
        (-1.9, .6, .8, .74, 1.0, .58, 1.26),
        (-0.95, .66, .8, .82, 1.02, .66, 1.32)], jit=0.05, seed=5, name='kapota')
    S.hull(k, m, [
        (-0.95, .7, .8, .84, .95, .8, 1.2),
        (0.85, .7, .8, .84, .95, .8, 1.2)], jit=0.03, seed=2, name='korba')
    m.box((0.5, 0.12, 0.5), (0, -2.72, 0.95), 'body', 'pancir', name='cela', ch=0.07, taper=(0.3, 0), seam=0.03)
    m.box((1.5, 0.14, 0.14), (0, -2.8, 0.78), 'body', 'grafit', name='naraznik', seam=0)
    for sx in (-1, 1):   # boční přivařené pláty (nestejné)
        m.box((0.07, 1.1, 0.5), (sx * 0.74, -0.3, 0.98), 'body', 'pancir', name='plat_bok', ch=0.06, taper=(0, 0.2), seam=0.03)
        m.box((0.07, 0.8, 0.42), (sx * 0.74, 1.0, 1.0), 'body', 'pancir', name='plat_bok2', ch=0.05, taper=(0, 0.3), shift=(0, 0.06), seam=0.03)
        m.box((0.07, 0.7, 0.3), (sx * 0.74, -1.5, 1.05), 'body', 'pancir', name='plat_bok3', ch=0.05, seam=0.03)
        S.hinge_row(m, sx * 0.785, -0.7, 1.3, 0.78, 4, 'body', sx)
    # ---- kola, nápravy, pérování (lichoběžníky + pružiny viditelné, žádné blatníky)
    for y in WY:
        S.axle(m, y, XW, R, diff=0.25)
        for sx in (-1, 1):
            S.wheel2(k, m, (sx * XW, y, R), R, 0.6, lugs=16)
            S.suspension(m, XW - 0.3, 0.55, y, R, 1.05, 'body', sx)
            m.rod((sx * 0.55, y - 0.5, 0.95), (sx * (XW - 0.3), y + 0.05, R + 0.35), 0.035, 'body', 'ocel', 6, name='tahlo')
    # ---- kabina: rolovací klec, sedačky, volant, čelní sklo
    for sx in (-1, 1):
        for y in (-0.8, 0.85):
            m.rod((sx * 0.68, y, 1.1), (sx * 0.68, y, 1.85), 0.05, 'body', 'grafit', 6, name='klec')
        m.rod((sx * 0.68, -0.8, 1.85), (sx * 0.68, 0.85, 1.85), 0.05, 'body', 'grafit', 6, name='klec_h')
        m.rod((sx * 0.68, -0.8, 1.1), (sx * 0.68, 0.0, 1.85), 0.035, 'body', 'grafit', 6, name='klec_x')
        m.box((0.38, 0.4, 0.42), (sx * 0.3, 0.25, 1.15), 'body', 'grafit', name='sedacka', ch=0.05, seam=0)
    m.rod((-0.68, -0.8, 1.85), (0.68, -0.8, 1.85), 0.05, 'body', 'grafit', 6, name='klec_p')
    m.rod((-0.68, 0.85, 1.85), (0.68, 0.85, 1.85), 0.05, 'body', 'grafit', 6, name='klec_p2')
    m.box((1.5, 1.6, 0.07), (0, 0.02, 1.91), 'body', 'pancir', name='strecha', ch=0.04, seam=0.03)
    m.team_panel((0, 0.02, 1.95), (1.1, 1.2), 'z')
    m.box((1.3, 0.04, 0.45), (0, -0.88, 1.5), 'body', 'optika', name='sklo', seam=0, rot=k.R('X', -58, c=(0, -0.88, 1.5)))
    m.rod((-0.3, -0.62, 1.1), (-0.3, -0.40, 1.55), 0.03, 'body', 'grafit', 6, name='sloupek')
    m.cyl(0.17, 0.05, (-0.3, -0.45, 1.5), 'Y', 'body', 'cerna', 12, name='volant', rot=Matrix.Rotation(math.radians(40), 4, 'X'))
    # ---- světla, vzduchové vstupy, týmová kapota
    for sx in (-1, 1):
        m.cyl(0.17, 0.12, (sx * 0.5, -2.78, 1.12), 'Y', 'body', 'optika', 12, name='reflektor')
        m.light((sx * 0.45, 2.73, 1.0), 'body', 0.2)
    m.vents(0, -1.4, 1.27, 4, 0.5, 0.17, along='y')
    S.tpanel(m, (0, -2.1, 1.17), (0.55, 0.6), 'z')
    S.tpanel(m, (0.0, -1.1, 1.29), (0.9, 0.2), 'z', 'body', 0.08)
    # ---- záď: motor, nádrže, výfuky, anténa s praporkem
    m.box((0.95, 0.9, 0.5), (0, 2.2, 1.15), 'body', 'grafit', name='motor', ch=0.05, seam=0)
    m.vents(0, 2.67, 1.18, 4, 0.6, 0.1, along='x') if False else None
    for i in range(4):
        m.box((0.7, 0.05, 0.06), (0, 2.67, 1.0 + i * 0.1), 'body', 'cerna', name='vetrak', seam=0)
    for sx in (-1, 1):
        m.cyl(0.26, 0.55, (sx * 0.55, 2.0, 1.2), 'Z', 'body', 'pancir', 12, name='nadrz')
        m.box((0.38, 0.02, 0.2), (sx * 0.55, 1.73, 1.2), 'body', 'team', name='nadrz_team', seam=0)
        m.rod((sx * 0.6, 2.6, 0.92), (sx * 0.82, 2.72, 1.08), 0.04, 'body', 'grafit', 6, name='drzak_vyfuku')
        m.cyl(0.07, 1.0, (sx * 0.82, 2.72, 1.52), 'Z', 'body', 'cerna', 8, name='vyfuk')
        m.cyl(0.1, 0.1, (sx * 0.82, 2.72, 2.03), 'Z', 'body', 'ocel', 8, name='vyfuk_h')
    m.antenna((-0.6, 2.6, 0.9), 2.6)
    m.box((0.02, 0.5, 0.3), (-0.6, 2.37, 3.3), 'body', 'team', name='prapor', seam=0)
    m.light((0, -2.85, 0.5), 'body', 0.0001) if False else None
    # ---- doplňky: nárazová klec, nýty, kanystry, opěrky hlavy, boční světla, zrcátka
    for x in (-0.65, -0.22, 0.22, 0.65):
        m.rod((x, -2.74, 0.9), (x, -2.93, 1.3), 0.035, 'body', 'grafit', 6, name='klec_prutu')
    m.rod((-0.75, -2.93, 1.3), (0.75, -2.93, 1.3), 0.04, 'body', 'grafit', 6, name='klec_horni')
    m.rod((-0.75, -2.93, 1.3), (-0.65, -2.74, 1.0), 0.03, 'body', 'grafit', 6, name='klec_roh')
    m.rod((0.75, -2.93, 1.3), (0.65, -2.74, 1.0), 0.03, 'body', 'grafit', 6, name='klec_roh')
    for sx in (-1, 1):
        S.bolts(m, (sx * 0.74, -1.7, 1.02), (sx * 0.74, 1.4, 1.0), 9, 'X', 0.028, 0.14)
        S.bolts(m, (sx * 0.5, -2.5, 1.05), (sx * 0.58, -1.2, 1.27), 5, 'Z')
        m.box((0.32, 0.12, 0.4), (sx * 0.3, 0.62, 1.4), 'body', 'grafit', name='operka_hlavy', ch=0.04, seam=0, tri=True)
        m.box((0.3, 0.18, 0.42), (sx * 0.98, 1.55, 1.15), 'body', 'pancir', name='kanystr', ch=0.05, taper=(0.1, 0.1), seam=0.03)
        m.cyl(0.045, 0.06, (sx * 0.98, 1.55, 1.4), 'Z', 'body', 'ocel', 6, name='kanystr_vicko')
        m.rod((sx * 0.7, 1.55, 1.0), (sx * 0.9, 1.55, 1.1), 0.035, 'body', 'grafit', 6, name='kanystr_drzak')
        m.rod((sx * 0.68, -0.8, 1.5), (sx * 1.15, -1.0, 1.75), 0.025, 'body', 'grafit', 6, name='zrcatko_rameno')
        m.box((0.06, 0.2, 0.3), (sx * 1.18, -1.0, 1.75), 'body', 'pancir', name='zrcatko', seam=0, ch=0.02)
        m.cyl(0.08, 0.08, (sx * 0.88, -2.3, 1.0), 'X', 'body', 'optika', 8, name='boc_svetlo')
        for i in range(4):
            m.box((0.3, 0.05, 0.05), (sx * 0.6, -1.35 + i * 0.09, 1.28), 'body', 'cerna', name='zaluzie', seam=0)
    # ---- pedestal a otočná raketnice (head)
    m.cyl(0.32, 1.0, (0, PIV.y, 1.4), 'Z', 'body', 'grafit', 12, name='pedestal')
    for a in range(4):
        ang = math.radians(45 + 90 * a)
        m.rod((math.cos(ang) * 0.5, PIV.y + math.sin(ang) * 0.5, 0.92), (math.cos(ang) * 0.3, PIV.y + math.sin(ang) * 0.3, 1.8), 0.04, 'body', 'grafit', 6, name='vzpera')
    m.node('head', tuple(PIV))
    m.cyl(0.5, 0.14, tuple(PIV + Vector((0, 0, 0.0))), 'Z', 'head', 'cerna', 16, name='cep')
    m.cyl(0.4, 0.1, tuple(PIV + Vector((0, 0, 0.1))), 'Z', 'head', 'pancir', 12, name='cep_deska')
    e = math.radians(EL)
    d = Vector((0, -math.cos(e), math.sin(e)))
    u = Vector((0, math.sin(e), math.cos(e)))
    P0 = PIV + Vector((0, 0, 0.38))

    def P(x, t, zo):
        return P0 + Vector((x, 0, 0)) + d * t + u * zo

    rotp = lambda c: k.R('X', -EL, c=tuple(c))
    for sx in (-1, 1):
        c = P(sx * 0.45, 0.35, 0.0)
        m.box((0.07, 1.9, 0.46), tuple(c), 'head', 'pancir', name='cradle', ch=0.05, rot=rotp(c), seam=0.03)
    c = P(0, 0.35, 0.27)
    m.box((1.0, 1.9, 0.05), tuple(c), 'head', 'pancir', name='cradle_h', seam=0.03, rot=rotp(c))
    c = P(0, 0.36, 0.31)
    m.box((0.6, 1.3, 0.02), tuple(c), 'head', 'team', name='team_h', seam=0, rot=rotp(c))
    c = P(0, -0.6, 0.0)
    m.box((1.0, 0.08, 0.5), tuple(c), 'head', 'cerna', name='cradle_z', seam=0, rot=rotp(c))
    for sx in (-1, 0, 1):
        for zo in (-0.14, 0.14):
            a, b = P(sx * 0.26, -0.55, zo), P(sx * 0.26, 1.2, zo)
            m.rod(tuple(a), tuple(b), 0.115, 'head', 'grafit', 10, name='truba')
            S.cone(m, P(sx * 0.26, 1.1, zo), P(sx * 0.26, 1.55, zo), 0.085, 0.0, 'head', 'pancir', 8, name='raketa')
            m.rod(tuple(P(sx * 0.26, 1.2, zo)), tuple(P(sx * 0.26, 1.27, zo)), 0.125, 'head', 'cerna', 10, name='lem')
    for sx in (-1, 1):
        S.bolts(m, tuple(P(sx * 0.49, -0.4, 0.15)), tuple(P(sx * 0.49, 1.0, 0.15)), 6, 'X', 0.03, 0.06, 'head')
        S.bolts(m, tuple(P(sx * 0.49, -0.4, -0.15)), tuple(P(sx * 0.49, 1.0, -0.15)), 6, 'X', 0.03, 0.06, 'head')
        for t in (-0.2, 0.5, 1.1):
            c = P(sx * 0.37, t, 0.3)
            m.box((0.16, 0.12, 0.1), tuple(c), 'head', 'cerna', name='zamek', seam=0, rot=rotp(c))
    for t in (-0.3, 0.1, 0.5, 0.9):
        c = P(0, t, 0.32)
        m.box((0.7, 0.05, 0.04), tuple(c), 'head', 'cerna', name='lamela_pod', seam=0, rot=rotp(c))
    # zaměřovač
    c = P(0.5, 0.6, 0.0)
    m.box((0.12, 0.45, 0.25), tuple(c), 'head', 'pancir', name='zam', ch=0.03, seam=0, rot=rotp(c))
    m.box((0.02, 0.18, 0.12), tuple(P(0.565, 0.5, 0.0)), 'head', 'optika', name='zam_opt', seam=0, rot=rotp(P(0.565, 0.5, 0.0)))
    m.muzzle('usti', tuple(P(0, 1.55, 0.0)))
    return m
