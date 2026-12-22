"""Sběrač cukru (harv) 6x6: velká násypka s nákladem vzadu, kabina vlevo vpředu, sací rameno s lopatou vpředu. Pomalý a mohutný."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol as S
from mathutils import Vector

SPEC = {'typ': 'harv', 'kind': 'veh', 'len': 8.6, 'max_w': 3.8, 'tris': 12000, 'nodes': []}

R = 0.85
XW = 1.42
WY = (-2.45, 1.55, 3.3)


def build(k, coll=None):
    m = k.Model('harv', coll)
    # ---- podvozek
    S.hull(k, m, [
        (-3.45, .72, .85, 1.0, 1.05, .88, 1.38),
        (-2.8, .95, .78, 1.08, 1.1, 1.0, 1.55),
        (-0.5, .98, .78, 1.1, 1.1, 1.0, 1.58),
        (2.5, .98, .78, 1.1, 1.1, 1.0, 1.58),
        (4.3, .85, .85, 1.02, 1.1, .92, 1.5)], jit=0.03, seed=8, name='podvozek')
    for y in WY:
        S.axle(m, y, XW, R, diff=0.32)
        for sx in (-1, 1):
            S.wheel2(k, m, (sx * XW, y, R), R, 0.7, lugs=10)
            S.suspension(m, XW - 0.3, 0.95, y, R, 1.1, 'body', sx)
            x0, x1 = (1.08, 1.8) if sx > 0 else (-1.8, -1.08)
            S.fender(m, x0, x1, y, R, R + 0.1)
    for sx in (-1, 1):
        S.skirt(k, m, sx, -1.5, 0.6, 1.1, 0.48, 2, 1.12)
    m.box((2.0, 7.4, 0.1), (0, 0.4, 0.68), 'body', 'grafit', name='kryt_dna', seam=0)
    # ---- kabina vlevo (dx = -0.95)
    S.hull(k, m, [
        (-3.1, .62, 1.5, .64, 1.9, .5, 2.35),
        (-2.55, .72, 1.5, .72, 2.3, .6, 3.15),
        (-1.35, .72, 1.5, .72, 2.3, .6, 3.15),
        (-1.0, .66, 1.5, .66, 2.1, .58, 3.0)], dx=-0.95, jit=0.025, seed=9, name='kabina')
    S.window(k, m, (-0.95, -2.83, 2.74), 0.8, 0.3, 2, -40)
    S.window(k, m, (-1.62, -1.95, 2.75), 0.8, 0.28, 2, 0, 'x')
    S.window(k, m, (-0.28, -1.95, 2.75), 0.8, 0.28, 2, 0, 'x')
    m.team_panel((-1.69, -1.95, 2.1), (1.1, 0.35), 'x')
    m.team_panel((-0.95, -1.95, 3.16), (0.9, 0.9), 'z')
    m.box((1.2, 0.1, 0.12), (-0.95, -2.66, 3.11), 'body', 'optika', name='listy', seam=0)
    for i, x in enumerate((-1.4, -0.5)):
        m.cyl(0.13, 0.2, (x, -2.0, 3.27), 'Z', 'body', 'optika', 10, name='majak')
    m.cyl(0.09, 0.9, (-1.55, -0.95, 3.2), 'Z', 'body', 'cerna', 8, name='komin')
    m.cyl(0.13, 0.08, (-1.55, -0.95, 3.68), 'Z', 'body', 'ocel', 8, name='komin_h')
    # ---- násypka s nákladem
    S.hull(k, m, [
        (-0.55, 1.0, 1.7, 1.42, 2.5, 1.55, 3.3),
        (0.5, 1.05, 1.7, 1.55, 2.5, 1.65, 3.35),
        (3.7, 1.05, 1.7, 1.55, 2.5, 1.65, 3.35),
        (4.28, .95, 1.8, 1.4, 2.5, 1.5, 3.25)], jit=0.04, seed=11, name='nasypka')
    m.box((3.0, 0.12, 0.3), (0, 4.3, 3.45), 'body', 'pancir', name='lem_zad', ch=0.05, seam=0.03)
    m.box((3.0, 0.12, 0.3), (0, -0.55, 3.45), 'body', 'pancir', name='lem_predni', ch=0.05, seam=0.03)
    for sx in (-1, 1):
        m.box((0.12, 4.9, 0.3), (sx * 1.54, 1.88, 3.45), 'body', 'pancir', name='lem_bok', ch=0.05, seam=0.03)
        for y in (0.3, 1.5, 2.7):
            m.box((0.1, 0.16, 1.4), (sx * 1.57, y, 2.55), 'body', 'grafit', name='zebro', seam=0)
        m.team_panel((sx * 1.61, 1.5, 2.55), (2.2, 0.7), 'x')
        m.box((0.04, 4.3, 0.1), (sx * 1.6, 1.6, 2.0), 'body', 'cerna', name='pas', seam=0)
    S.hull(k, m, [
        (-0.1, 1.25, 3.3, 1.28, 3.5, .8, 3.85),
        (0.8, 1.3, 3.3, 1.35, 3.55, .95, 3.95),
        (2.6, 1.3, 3.3, 1.35, 3.55, .95, 4.0),
        (4.05, 1.2, 3.3, 1.25, 3.5, .8, 3.8)], mat='bila', jit=0.12, seed=13, name='naklad', seam=0)
    for i in range(22):
        ux = S._noise(i, 1, 5) * 0.95
        uy = 0.2 + (i / 21.0) * 3.7 + S._noise(i, 2, 5) * 0.25
        rr = 0.13 + abs(S._noise(i, 3, 5)) * 0.13
        zz = 3.72 + (0.0 if abs(ux) < 0.7 else -0.1)
        S.cone(m, (ux, uy, zz), (ux + S._noise(i, 4, 5) * 0.08, uy + S._noise(i, 5, 5) * 0.08, zz + 0.1 + rr * 0.8), rr, rr * 0.4, 'body', 'bila', 5, name='hrudka')
    # zadní vykládací klapka, panty, světla
    m.box((2.2, 0.1, 0.9), (0, 4.33, 2.3), 'body', 'grafit', name='klapka', seam=0)
    for sx in (-1, 1):
        m.cyl(0.1, 0.3, (sx * 1.0, 4.35, 2.6), 'Z', 'body', 'cerna', 8, name='pant_klapky')
        m.light((sx * 0.9, 4.33, 1.4), 'body', 0.22)
    m.team_panel((0, 4.395, 2.3), (1.4, 0.45), 'y')
    m.antenna((1.54, 3.9, 3.58), 2.2)
    for sx in (-1, 1):
        S.bolts(m, (sx * 1.54, -0.3, 3.61), (sx * 1.54, 4.1, 3.61), 5, 'Z')
        S.bolts(m, (sx * 1.2, -0.55, 3.61), (sx * 1.2, -0.55, 3.61), 1, 'Z') if False else None
        S.bolts(m, (sx * 0.7, 4.3, 3.61), (sx * 0.2, 4.3, 3.61), 3, 'Z') if False else None
        S.bolts(m, (sx * 1.0, -3.2, 1.45), (sx * 1.0, -1.9, 1.56), 5, 'Z')
        S.bolts(m, (sx * 0.7 - 0.95, -3.0, 2.4), (sx * 0.5 - 0.95, -1.5, 3.1), 5, 'Z') if False else None
    for i in range(5):
        m.box((2.4, 0.05, 0.05), (0, -0.52 - 0.0, 3.0 + i * 0.1), 'body', 'cerna', name='lamela_cela', seam=0) if False else None
    for i in range(5):
        m.box((1.8, 0.05, 0.06), (0, 4.28, 1.9 + i * 0.12), 'body', 'cerna', name='lamela_zad', seam=0) if False else None
    for i in range(5):
        m.box((0.05, 0.5, 0.06), (-1.68, -1.45, 1.9 + i * 0.1), 'body', 'cerna', name='lamela_kabina', seam=0) if False else None
    # ---- žebřík
    for dz in range(5):
        m.rod((1.57, -0.15, 1.95 + dz * 0.3), (1.57, 0.75, 1.95 + dz * 0.3), 0.025, 'body', 'ocel', 6, name='priceli')
    # ---- sací rameno
    A = Vector((0.45, -3.95, 0.9))     # lopata
    E = Vector((0.45, -3.1, 2.05))     # koleno
    T = Vector((0.45, -0.75, 3.2))     # vyústění do násypky
    S.beam(m, A, E, 0.36, 0.36, 0.33, 0.33, 'body', 'grafit', 'trubka_d', seam=0)
    S.beam(m, E, T, 0.33, 0.33, 0.38, 0.38, 'body', 'grafit', 'trubka_h', seam=0)
    for f in (0.22, 0.5, 0.78):    # pískové pancéřové objímky na grafitové trubce
        for a, b, w0 in ((A, E, 0.42), (E, T, 0.4)):
            p = a + (b - a) * f
            dd = (b - a).normalized()
            S.beam(m, p - dd * 0.17, p + dd * 0.17, w0, w0, w0, w0, 'body', 'pancir', 'objimka_ramene', seam=0.03, ch=0.3)
    # klouby: grafitové válce s ocelovými víky a čepy
    for P0, rr in ((E, 0.44), (A + Vector((0, 0, 0.0)), 0.3), (T, 0.4)):
        m.cyl(rr, 0.95, tuple(P0), 'X', 'body', 'grafit', 10, name='kloub')
        for sx in (-1, 1):
            m.cyl(rr * 0.7, 0.07, (0.45 + sx * 0.5, P0.y, P0.z), 'X', 'body', 'ocel', 12, name='kloub_vicko')
    # hydraulika kolena (mezi dolní a horní trubkou) a zdvihu ramene
    for sx in (-1, 1):
        p1 = A + (E - A) * 0.55 + Vector((sx * 0.5, 0, 0.1))
        p2 = E + (T - E) * 0.3 + Vector((sx * 0.5, 0, 0.2))
        m.rod(tuple(p1), tuple(p1 * 0.5 + p2 * 0.5), 0.085, 'body', 'grafit', 8, name='valec_k')
        m.rod(tuple(p1 * 0.5 + p2 * 0.5), tuple(p2), 0.05, 'body', 'ocel', 8, name='pist_k')
        m.cyl(0.11, 0.12, tuple(p1), 'X', 'body', 'cerna', 8, name='oko_k')
        m.cyl(0.11, 0.12, tuple(p2), 'X', 'body', 'cerna', 8, name='oko_k')
        p3 = A + (E - A) * 0.2 + Vector((sx * 0.5, 0.05, 0.0))
        p4 = Vector((0.45 + sx * 0.5, -3.0, 0.95))
        m.rod(tuple(p3), tuple(p4), 0.07, 'body', 'grafit', 8, name='valec_l')
    # lopata
    E = Vector((0.45, -3.1, 2.05))     # koleno
    T = Vector((0.45, -0.75, 3.2))     # vyústění do násypky
    S.beam(m, A, E, 0.42, 0.42, 0.38, 0.38, 'body', 'pancir', 'trubka_d', seam=0.05)
    S.beam(m, E, T, 0.38, 0.38, 0.44, 0.44, 'body', 'pancir', 'trubka_h', seam=0.05)
    for f in (0.2, 0.45, 0.7):
        for a, b in ((A, E), (E, T)):
            p = a + (b - a) * f
            dd = (b - a).normalized()
            S.cone(m, p - dd * 0.05, p + dd * 0.05, 0.47, 0.47, 'body', 'ocel', 8, name='prstenec')
    m.cyl(0.4, 0.8, tuple(E), 'X', 'body', 'grafit', 12, name='koleno')
    m.cyl(0.44, 0.1, (0.45 + 0.42, E.y, E.z), 'X', 'body', 'ocel', 12, name='koleno_vicko')
    m.cyl(0.44, 0.1, (0.45 - 0.42, E.y, E.z), 'X', 'body', 'ocel', 12, name='koleno_vicko')
    # lopata
    m.box((2.9, 0.8, 0.5), (0.45, -4.0, 0.55), 'body', 'pancir', name='lopata', ch=0.1, taper=(0.18, 0.0), seam=0.04, tri=True)
    m.box((2.7, 0.5, 0.06), (0.45, -4.18, 0.82), 'body', 'team', name='lopata_team', seam=0, rot=k.R('X', -8, c=(0.45, -4.18, 0.82)))
    m.cyl(0.22, 2.7, (0.45, -4.38, 0.4), 'X', 'body', 'grafit', 10, name='valec')
    for i in range(5):
        x = 0.45 + (i - 2) * 0.55
        m.box((0.1, 0.1, 0.22), (x, -4.58, 0.32), 'body', 'ocel', name='zub', seam=0)
    for sx in (-1, 1):
        m.box((0.3, 1.0, 0.4), (0.45 + sx * 1.0, -3.9, 0.2), 'body', 'grafit', name='lyzina', seam=0)
    m.rod((0.45 + 0.6, -4.1, 0.6), (0.45 + 0.4, -3.9, 1.8), 0.06, 'body', 'grafit', 6, name='vzpera_p')
    m.rod((0.45 - 0.6, -4.1, 0.6), (0.45 - 0.4, -3.9, 1.8), 0.06, 'body', 'grafit', 6, name='vzpera_l')
    # hydraulika ramene
    for sx in (-1, 1):
        a = Vector((0.45 + sx * 0.55, -2.4, 1.6))
        b = Vector((0.45 + sx * 0.5, -3.3, 1.5))
        m.rod(tuple(a), tuple(a * 0.5 + b * 0.5), 0.1, 'body', 'grafit', 8, name='valec_h')
        m.rod(tuple(a * 0.5 + b * 0.5), tuple(b), 0.06, 'body', 'ocel', 8, name='pist_h')
    # příď: světla, nárazník
    m.light((-0.95, -3.5, 1.1), 'body', 0.25)
    m.light((0.5, -3.55, 1.2), 'body', 0.2) if False else None
    m.box((0.5, 0.16, 0.3), (1.3, -3.4, 1.05), 'body', 'pancir', name='klin', ch=0.05, seam=0.03)
    m.box((0.5, 0.16, 0.3), (-1.4, -3.4, 1.05), 'body', 'pancir', name='klin2', ch=0.05, seam=0.03)
    return m
