"""Průzkumný letoun (recon) v3: štíhlý obrněný průzkumník v jazyce dronu a tank_v2.
Dlouhý fazetovaný trup s kýlem a hřbetem, úzký kokpit s tyrkysovými štěrbinami, dlouhá rovná křídla s lomenými hranami
a obrněnými senzorovými gondolami na koncích, vzadu tlačné dmychadlo v obrněném kruhovém krytu s černými lamelami
a šikmými ploutvemi, velká senzorová koule v obrněné schránce pod nosem, satelitní kopule a antény, kola na z = 0. Bez zbraní.
Uzel spin = tlačné dmychadlo: střed (0; 4,6; 2,3), osa otáčení Y (podél trupu), 5 listů."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol as S
import _spol_v3b as V
from mathutils import Vector
import math

SPEC = {'typ': 'recon', 'kind': 'air', 'len': 11.0, 'max_w': 14.0, 'tris': 9000, 'nodes': ['spin'],
        'pozn': 'spin = tlačné dmychadlo v krytu vzadu, osa otáčení Y (podél trupu); bez zbraní, bez usti.'}

DY, DZ = 4.6, 2.3            # střed krytu dmychadla
RO, RI, DH = 1.3, 1.08, 0.9


def build(k, coll=None):
    m = k.Model('recon', coll)
    H = V.hsec
    # ---------- trup
    V.hull(m, [H(-5.6, 0.12, 2.05, 0.2, 2.2, 0.1, 2.32),
               H(-4.6, 0.38, 1.75, 0.6, 2.15, 0.32, 2.55, keel=0.08, ridge=0.04),
               H(-2.6, 0.55, 1.55, 0.9, 2.15, 0.55, 2.85, keel=0.14, ridge=0.06),
               H(0.8, 0.55, 1.55, 0.95, 2.2, 0.6, 2.9, keel=0.14, ridge=0.08),
               H(2.8, 0.42, 1.8, 0.7, 2.25, 0.45, 2.75, keel=0.08, ridge=0.05),
               H(4.3, 0.22, 2.05, 0.36, 2.3, 0.22, 2.55)], name='trup', fac=0.05)
    # ---------- úzký kokpit
    V.hull(m, [H(-4.4, 0.2, 2.45, 0.24, 2.55, 0.14, 2.62),
               H(-3.7, 0.34, 2.55, 0.4, 2.8, 0.24, 3.0, ridge=0.04),
               H(-2.6, 0.38, 2.7, 0.42, 2.92, 0.26, 3.1, ridge=0.05),
               H(-1.7, 0.32, 2.78, 0.35, 2.9, 0.2, 3.0)], name='kabina')
    V.slit(m, (-0.22, -4.0, 2.82), (0.22, -4.0, 2.82), 0.1, 0.07, name='okno_celo')
    for sx in (-1, 1):
        V.slit(m, (sx * 0.4, -3.5, 2.84), (sx * 0.41, -2.5, 2.95), 0.05, 0.09, name='okno_bok')
    m.box((0.1, 1.0, 0.05), (0, -3.0, 3.13), 'body', 'cerna', name='ram_hrbet', seam=0)
    # ---------- křídla s gondolami na koncích
    for sx in (-1, 1):
        V.wing(m, [V.wsec(sx * 0.5, -0.8, 1.1, 2.72, 0.42), V.wsec(sx * 3.5, -0.45, 0.75, 2.8, 0.26),
                   V.wsec(sx * 6.45, -0.3, 0.55, 2.95, 0.2)], name='kridlo', fac=0.0)
        pc = (sx * 4.6, 0.15, 2.982)
        m.box((1.8, 0.42, 0.04), pc, 'body', 'team', name='team', seam=0, rot=V._rot_about(-sx * 2.35, pc, 'Y'))
        m.side_shields(sx * 0.93, -2.4, 0.6, 2.2, 0.45, -sx, n=3)
        m.box((2.2, 0.06, 0.05), (sx * 2.2, 0.45, 2.91), 'body', 'cerna', name='klapka_spara', seam=0)
        m.vents(sx * 1.4, 0.0, 2.92, n=3, w=0.4, gap=0.16, along='x')
        # senzorová gondola na konci křídla
        tx = sx * 6.5
        V.hull(m, [H(-0.9, 0.06, 2.92, 0.1, 2.95, 0.06, 2.98, x=tx),
                   H(-0.5, 0.16, 2.75, 0.22, 2.95, 0.14, 3.15, x=tx, keel=0.04, ridge=0.03),
                   H(0.6, 0.16, 2.75, 0.22, 2.95, 0.14, 3.15, x=tx, keel=0.04, ridge=0.03),
                   H(1.0, 0.08, 2.85, 0.12, 2.95, 0.08, 3.05, x=tx)], name='gondola')
        m.optic((tx, -0.62, 2.95), (0.2, 0.18, 0.1), name='cocka_gondoly')
        m.light((tx, 0.97, 2.95), s=0.06)
        # podvěšená senzorová schránka pod křídlem
        px = sx * 2.7
        m.box((0.16, 0.8, 0.3), (px, 0.15, 2.5), 'body', 'grafit', taper=(0.0, 0.2), name='pylon', seam=0)
        V.hull(m, [H(-0.9, 0.12, 2.15, 0.2, 2.25, 0.12, 2.35, x=px),
                   H(-0.5, 0.2, 2.0, 0.27, 2.22, 0.2, 2.42, x=px, keel=0.04),
                   H(0.8, 0.2, 2.0, 0.27, 2.22, 0.2, 2.42, x=px, keel=0.04),
                   H(1.2, 0.1, 2.1, 0.15, 2.22, 0.1, 2.32, x=px)], name='schranka')
        m.optic((px, -0.82, 2.24), (0.16, 0.16, 0.12), name='cocka_schranky')
        # hlavní podvozek: noha, obrněný kryt, kolo
        m.rod((sx * 0.35, 1.2, 1.75), (sx * 0.95, 1.2, 0.42), 0.08, 'body', 'ocel', 6, 'noha')
        m.box((0.12, 0.6, 0.7), (sx * 0.62, 1.2, 1.25), 'body', 'pancir', taper=(0.0, 0.3), name='kryt_nohy', seam=0,
              rot=V._rot_about(sx * -25, (sx * 0.62, 1.2, 1.25), 'Y'))
        m.wheel((sx * 1.0, 1.2, 0.42), 0.42, 0.3)
        # šikmá ploutev na krytu dmychadla
        cant = sx * 30
        V.fin(m, [(4.2, 3.3), (5.0, 3.3), (5.35, 4.35), (4.85, 4.4)], sx * 0.62, 0.14, cant, name='ploutev')
        R = V._rot_about(cant, (sx * 0.62, 0, 3.3), 'Y')
        p = tuple(R @ Vector((sx * 0.62 + sx * 0.08, 4.9, 3.95)))
        m.box((0.02, 0.45, 0.45), p, 'body', 'team', name='team', seam=0, rot=V._rot_about(cant, p, 'Y'))
    # ---------- hřbet: týmový pás, lamely, satelitní kopule, antény
    m.box((0.75, 1.4, 0.12), (0, -0.3, 2.97), 'body', 'team', name='team', seam=0)
    # obrněná motorová paluba před dmychadlem (jako zadní paluba tanku)
    V.hull(m, [H(1.3, 0.4, 2.65, 0.55, 2.85, 0.35, 3.05),
               H(1.9, 0.5, 2.5, 0.68, 2.9, 0.45, 3.25, ridge=0.04),
               H(3.7, 0.5, 2.4, 0.66, 2.85, 0.45, 3.25, ridge=0.04),
               H(4.35, 0.3, 2.45, 0.45, 2.85, 0.3, 3.12)], name='paluba', fac=0.04)
    m.vents(0, 3.1, 3.27, n=4, w=0.55, gap=0.24)
    for sx in (-1, 1):
        m.box((0.08, 0.9, 0.22), (sx * 0.665, 2.8, 2.85), 'body', 'cerna', name='sani', seam=0)
    S.ball(m, (0, 2.0, 3.15), 0.3, 'body', 'grafit', 'kopule', 1)
    m.cyl(0.33, 0.08, (0, 2.0, 3.25), 'Z', 'body', 'ocel', 10, name='kopule_krouzek')
    S.hatch(m, 0.0, -1.2, 2.9, 0.18)
    m.antenna((0.25, 0.6, 2.9), 1.5)
    m.antenna((-0.25, 0.9, 2.88), 1.0)
    m.antenna((0.3, 3.9, 3.2), 0.7)
    m.light((0, -5.6, 2.2), s=0.08)
    # ---------- tlačné dmychadlo v obrněném krytu
    V.duct(m, (0, DY, DZ), RO, RI, DH, 'Y', 16, name='kryt', phase=math.pi / 16)
    m.cyl(0.24, 0.6, (0, 4.35, DZ), 'Y', 'body', 'grafit', 10, name='hridel')
    V.struts(m, (0, DY, DZ), 0.15, RI + 0.08, 0.28, 4, 0.07, axis='Y', phase=math.pi / 4)
    V.louvres(m, (0, DY, DZ), RI, n=4, axis='Y', off=0.36, th=0.07, depth=0.16, tilt=0)
    for i in range(12):
        a = math.pi / 12 + i * math.pi / 6
        q = (RO - 0.02) * math.cos(a), (RO - 0.02) * math.sin(a)
        if q[1] > 0.9:
            continue   # nahoře ploutve a týmový panel
        m.box((0.13, DH * 0.6, 0.13), (q[0], DY, DZ + q[1]), 'body', 'cerna' if i % 2 else 'grafit', name='kryt_zebro', seam=0,
              rot=V._rot_about(-math.degrees(a), (q[0], DY, DZ + q[1]), 'Y'))
    m.team_panel((0, DY, DZ + RO * math.cos(math.pi / 16) + 0.01), (0.45, 0.6), 'z')
    m.node('spin', (0, DY, DZ))
    S.rotor(m, 'spin', (0, DY, DZ), 'Y', 5, 0.18, RI - 0.06, 0.26, hub=0.26, hub_len=0.4, tip=0.25, th=0.05, phase=0.3)
    # ---------- senzorová hlavice pod nosem, příďový podvozek
    V.hull(m, [H(-4.9, 0.25, 1.55, 0.32, 1.7, 0.25, 1.9),
               H(-4.5, 0.42, 1.3, 0.55, 1.6, 0.45, 2.0, keel=0.05),
               H(-3.3, 0.4, 1.35, 0.5, 1.6, 0.42, 2.0)], name='schranka_senzoru', fac=0.03)
    # věžička optiky jako na tanku: pískové fazetované pouzdro na krátkém krku pod bradou, grafitový rám, čočka, dálkoměr
    m.box((0.5, 0.7, 0.32), (0, -4.0, 1.36), 'body', 'grafit', taper=(0.15, 0.15), name='senzor_krk', seam=0)
    V.hull(m, [H(-4.75, 0.3, 0.85, 0.45, 1.0, 0.3, 1.15),
               H(-4.5, 0.42, 0.72, 0.55, 1.0, 0.45, 1.3, keel=0.04),
               H(-3.5, 0.4, 0.75, 0.52, 1.0, 0.42, 1.3),
               H(-3.25, 0.28, 0.85, 0.38, 1.0, 0.3, 1.2)], name='senzor_pouzdro', fac=0.03)
    m.box((0.8, 0.08, 0.34), (0, -4.77, 1.0), 'body', 'grafit', name='senzor_ram', seam=0)
    m.box((0.62, 0.06, 0.14), (0, -4.81, 1.05), 'body', 'optika', name='cocka', seam=0)
    m.box((0.14, 0.06, 0.1), (0.28, -4.81, 0.9), 'body', 'optika', name='cocka_dalkomer', seam=0)
    m.rod((0, -2.0, 1.7), (0, -2.0, 0.38), 0.08, 'body', 'ocel', 6, 'noha')
    m.wheel((0.0, -2.0, 0.38), 0.38, 0.26)
    return m
