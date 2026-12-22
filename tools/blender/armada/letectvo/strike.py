"""Bitevní letoun (strike) v3: „letící tank“ – těžký obrněný VTOL gunship v jazyce dronu a tank_v2.
Klínový fazetovaný trup s kýlem a hřbetem, úzký obrněný kokpit s tyrkysovými štěrbinami, krátká šípová křídla zakončená
dvěma dmychadly v obrněných kruhových krytech s černými lamelami, dvě obrněné motorové gondoly vzadu se šikmými ploutvemi,
raketnice pod křídly, kanon tanku (s úsťovou brzdou) v bradové schránce pod nosem, čtyři nohy s patkami na z = 0.
Uzly: spin = levé dmychadlo (střed (−4,75; 1,6; 2,15)), spin2 = pravé dmychadlo (4,75; 1,6; 2,15), obě osa otáčení Z,
3 listy; usti = ústí kanonu (míří na −Y)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol as S
import _spol_v3b as V
from mathutils import Vector, Matrix
import math

SPEC = {'typ': 'strike', 'kind': 'air', 'len': 15.0, 'max_w': 13.0, 'tris': 12000, 'nodes': ['spin', 'spin2', 'usti'],
        'pozn': 'spin (vlevo) a spin2 (vpravo) jsou dmychadla v krytech, osa otáčení Z; usti = ústí kanonu pod nosem.'}

FX, FY, FZ = 4.72, 1.6, 2.2           # střed krytu dmychadla (pravá strana, levá zrcadlově)
RO, RI, FH = 1.75, 1.48, 1.0           # vnější / vnitřní poloměr a výška krytu


def build(k, coll=None):
    m = k.Model('strike', coll)
    H = V.hsec
    # ---------- trup: klín s kýlem a hřbetem
    V.hull(m, [H(-6.4, 0.3, 1.55, 0.48, 1.72, 0.28, 1.9),
               H(-5.3, 0.62, 1.28, 1.1, 1.75, 0.58, 2.35, keel=0.12, ridge=0.05),
               H(-3.4, 0.8, 1.1, 1.45, 1.85, 0.85, 2.8, keel=0.18, ridge=0.08),
               H(-0.5, 0.95, 1.0, 1.85, 1.9, 1.2, 3.15, keel=0.2, ridge=0.1),
               H(2.8, 0.95, 1.05, 1.8, 1.95, 1.2, 3.1, keel=0.18, ridge=0.1),
               H(5.4, 0.65, 1.35, 1.2, 2.0, 0.8, 2.75, keel=0.1, ridge=0.06),
               H(6.6, 0.35, 1.65, 0.6, 2.0, 0.35, 2.3)], name='trup', fac=0.06)
    # ---------- úzký obrněný kokpit
    V.hull(m, [H(-5.1, 0.25, 2.2, 0.3, 2.3, 0.18, 2.42),
               H(-4.3, 0.42, 2.4, 0.5, 2.75, 0.3, 3.1, ridge=0.05),
               H(-2.9, 0.48, 2.6, 0.55, 3.0, 0.32, 3.32, ridge=0.06),
               H(-1.7, 0.42, 2.8, 0.45, 3.0, 0.25, 3.2)], name='kabina', fac=0.0)
    V.slit(m, (-0.3, -4.72, 2.83), (0.3, -4.72, 2.83), 0.12, 0.08, name='okno_celo')
    for sx in (-1, 1):
        V.slit(m, (sx * 0.52, -4.1, 2.82), (sx * 0.54, -2.9, 3.0), 0.06, 0.1, name='okno_bok')
    m.box((0.12, 1.2, 0.05), (0, -3.5, 3.3), 'body', 'cerna', name='ram_hrbet', seam=0)
    # ---------- křídla, kryty dmychadel, raketnice, nohy
    for sx in (-1, 1):
        V.wing(m, [V.wsec(sx * 1.2, -1.6, 3.4, 1.95, 0.5), V.wsec(sx * 2.3, -0.4, 3.0, 1.97, 0.44),
                   V.wsec(sx * 3.45, 0.8, 2.5, 2.0, 0.36)], name='kridlo', fac=0.04)
        m.team_panel((sx * 2.55, 1.35, 2.2), (0.85, 1.3), 'z')
        m.box((0.9, 0.07, 0.05), (sx * 2.5, 2.2, 2.19), 'body', 'cerna', name='klapka_spara', seam=0)
        cx = sx * FX
        V.duct(m, (cx, FY, FZ), RO, RI, FH, 'Z', 16, name='kryt', phase=math.pi / 16)
        # černé lamely na vnější straně krytu (jako dron) a lamely napříč pod dmychadlem
        for i in range(12):
            a = math.radians(15 + i * 30)
            if abs(math.cos(a) * sx + 1) < 0.25:
                continue   # tady do krytu vchází křídlo
            m.box((0.14, 0.14, FH * 0.6), (cx + (RO - 0.02) * math.cos(a), FY + (RO - 0.02) * math.sin(a), FZ),
                  'body', 'cerna' if i % 2 else 'grafit', name='kryt_zebro', seam=0, rot=V._rot_about(math.degrees(a), (cx + (RO - 0.02) * math.cos(a), FY + (RO - 0.02) * math.sin(a), FZ), 'Z'))
        V.louvres(m, (cx, FY, FZ), RI, n=6, axis='Z', off=-0.22, th=0.08, depth=0.2, tilt=20)
        V.struts(m, (cx, FY, FZ), 0.0, RI + 0.08, 0.1, 4, 0.07, axis='Z', phase=math.pi / 4)
        m.cyl(0.32, 0.45, (cx, FY, FZ - 0.05), 'Z', 'body', 'grafit', 10, name='motor_dmych')
        m.light((cx, FY - RO + 0.01, FZ + 0.12), s=0.16)
        m.team_panel((cx, FY + RO - 0.18, FZ + FH / 2 + 0.01), (0.9, 0.16), 'z')
        m.team_panel((cx, FY - RO + 0.18, FZ + FH / 2 + 0.01), (0.9, 0.16), 'z')
        nd = 'spin' if sx < 0 else 'spin2'
        m.node(nd, (cx, FY, FZ + 0.15))
        S.rotor(m, nd, (cx, FY, FZ + 0.15), 'Z', 3, 0.2, RI - 0.08, 0.34, hub=0.22, hub_len=0.3, tip=0.35, th=0.05,
                phase=0.3 if sx > 0 else 0.9)
        # raketnice na pylonu pod křídlem
        m.box((0.2, 1.3, 0.42), (sx * 2.45, 1.15, 1.62), 'body', 'grafit', taper=(0.0, 0.2), name='pylon', seam=0)
        V.pod_box(m, sx * 2.45, 1.0, 1.22, L=2.6, w=0.62, h=0.56)
        # motorová gondola nad kořenem křídla
        gx = sx * 1.8
        V.hull(m, [H(1.8, 0.3, 2.45, 0.45, 2.75, 0.3, 3.1, x=gx),
                   H(2.4, 0.4, 2.25, 0.56, 2.75, 0.4, 3.3, x=gx, ridge=0.05),
                   H(5.4, 0.4, 2.3, 0.56, 2.75, 0.4, 3.25, x=gx, ridge=0.05),
                   H(6.6, 0.3, 2.45, 0.42, 2.75, 0.3, 3.05, x=gx)], name='gondola', fac=0.04)
        m.box((0.62, 0.12, 0.5), (gx, 1.82, 2.75), 'body', 'cerna', name='sani', seam=0)
        m.cyl(0.3, 0.45, (gx, 6.75, 2.75), 'Y', 'body', 'grafit', 10, name='vyfuk')
        m.cyl(0.21, 0.12, (gx, 6.98, 2.75), 'Y', 'body', 'cerna', 8, name='vyfuk_c')
        m.vents(gx, 4.0, 3.33, n=4, w=0.48, gap=0.3)
        # dýmnice z tanku na vnějším boku gondoly
        d = [o for o in k.lib_pick('dymovnice', 'dymovnice2') if (k.wbox(o)[0].x > 0) == (sx > 0)]
        m.copy(d, Matrix.Translation((gx + sx * (0.5 - 2.01), 2.9 - 1.37, 2.72 - 2.79)), 'body')
        # šikmá ploutev na gondole
        cant = sx * 22
        V.fin(m, [(4.4, 3.15), (6.5, 3.0), (7.0, 4.4), (6.35, 4.5)], gx, 0.16, cant, name='ploutev')
        R = V._rot_about(cant, (gx, 0, 3.0), 'Y')
        m.box((0.02, 0.85, 0.6), tuple(R @ Vector((gx + sx * 0.09, 6.2, 3.9))), 'body', 'team', name='team', seam=0,
              rot=V._rot_about(cant, tuple(R @ Vector((gx + sx * 0.09, 6.2, 3.9))), 'Y'))
        # boční štíty s panty (jako tank)
        m.side_shields(sx * 1.48, -3.1, -0.2, 1.78, 0.55, -sx, n=3)
        # nohy s patkami
        V.leg(m, (sx * 0.5, -3.4, 1.25), (sx * 0.95, -3.6), 0.08, 0.24)
        V.leg(m, (sx * 1.0, 1.9, 1.3), (sx * 1.6, 2.1), 0.09, 0.26)
    # ---------- hřbet: týmový pás, lamely, poklop, antény
    m.box((0.9, 1.6, 0.1), (0, -0.6, 3.2), 'body', 'team', name='team', seam=0)
    m.vents(0, 4.2, 2.97, n=4, w=0.6, gap=0.28)
    S.hatch(m, 0.0, 2.4, 3.15, 0.24)
    S.flares(m, 0.0, 5.6, 2.74, 3, along='x')
    m.antenna((0.35, 0.8, 3.15), 1.3)
    m.antenna((-0.3, 2.6, 3.12), 0.8)
    m.light((0, -6.4, 1.73), s=0.2)
    for sx in (-1, 1):
        m.light((sx * 0.85, -5.0, 1.62), s=0.12)
    # věžička RWS s kulometem z tanku na hřbetě
    m.copy(k.lib_pick('rws', 'rws_telo', 'kulomet'), Matrix.Translation((-0.32, -0.85, -0.21)), 'body')
    # ---------- bradová schránka a kanon tanku pod nosem
    V.hull(m, [H(-5.6, 0.22, 0.85, 0.3, 1.0, 0.22, 1.2),
               H(-5.2, 0.32, 0.75, 0.45, 1.0, 0.4, 1.35, keel=0.05),
               H(-3.9, 0.3, 0.85, 0.42, 1.05, 0.38, 1.35)], name='brada', fac=0.0)
    piv = Vector((0, -4.9, 0.85))
    M = Matrix.Translation(piv) @ k.S(0.55, 0.4, 0.55) @ Matrix.Translation(-k.HTANK_GUN)
    vs = []
    for o in k.lib_pick(*k.GUN):
        if k.base(o) in ('maska', 'brzdovrat', 'lista'):
            continue
        n = m.copy([o], M, 'body', 'kanon_' + k.base(o))[0]
        if k.base(o) == 'usti':
            vs = [v.co.copy() for v in n.data.vertices]
    c = sum(vs, Vector()) / len(vs)
    m.muzzle('usti', (0, min(v.y for v in vs) - 0.02, c.z), 'body')
    S.sensor(m, (0.0, -4.3, 0.72), 0.2)
    return m
