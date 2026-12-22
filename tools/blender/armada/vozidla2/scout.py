"""Průzkumný vůz 4x4 (scout): klínový obrněný vůz s velkými koly, věžička RWS na střeše, senzorový stožár."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spol as S

SPEC = {'typ': 'scout', 'kind': 'veh', 'len': 5.8, 'max_w': 3.0, 'tris': 9000, 'nodes': ['head', 'usti']}

R = 0.62     # poloměr kol
XW = 1.15    # osa kol od středu
WY = (-1.95, 1.75)   # nápravy


def build(k, coll=None):
    m = k.Model('scout', coll)
    # ---- spodní trup (klínová příď, úzký ve výšce kol, širší nad nimi)
    S.hull(k, m, [
        (-2.75, .55, .70, .72, .85, .62, .98),
        (-2.45, .80, .58, 1.00, .90, .88, 1.14),
        (-1.95, .80, .58, 1.00, .95, .88, 1.22),
        (-1.0, .95, .55, 1.08, .95, .98, 1.26),
        (0.7, .95, .55, 1.08, .95, .98, 1.30),
        (1.75, .80, .58, 1.00, .95, .88, 1.30),
        (2.45, .85, .62, 1.00, .98, .90, 1.28),
        (2.75, .68, .74, .86, 1.0, .78, 1.22)], jit=0.035, name='trup')
    # ---- kabina (šikmé čelní sklo)
    S.hull(k, m, [
        (-1.05, .86, 1.24, .88, 1.30, .72, 1.52),
        (-0.35, .96, 1.24, .96, 1.48, .78, 1.80),
        (0.95, .96, 1.28, .96, 1.48, .80, 1.80),
        (1.55, .88, 1.28, .90, 1.40, .70, 1.60)], jit=0.02, seed=3, name='kabina')
    S.window(k, m, (0, -0.73, 1.57), 1.0, 0.2, 3, -62)
    for sx in (-1, 1):
        S.window(k, m, (sx * 0.95, 0.3, 1.55), 0.9, 0.09, 3, 0, 'x', fr=0.045)
        S.window(k, m, (sx * 0.95, 1.4, 1.43), 0.4, 0.08, 1, 0, 'x', fr=0.04)
    # ---- blatníky nad koly a prahy
    for y in WY:
        for sx in (-1, 1):
            x0, x1 = (0.95, 1.5) if sx > 0 else (-1.5, -0.95)
            S.fender(m, x0, x1, y, R, R + 0.10, ridge=0.07)
            S.tpanel(m, (sx * 1.225, y, 1.44), (0.28, 0.6), 'z', 'body', 0.06)
            for dy in (-0.45, 0.45):
                m.box((0.14, 0.09, 0.14), (sx * 1.0, y + dy, 1.28), 'body', 'cerna', name='pant_blatniku', seam=0)
    for sx in (-1, 1):
        S.skirt(k, m, sx, -1.3, 1.1, 1.12, 0.42, 2, 1.12)
    # ---- kola, nápravy, pérování
    for y in WY:
        S.axle(m, y, XW, R)
        for sx in (-1, 1):
            S.wheel2(k, m, (sx * XW, y, R), R, 0.5)
            S.suspension(m, XW - 0.2, 0.8, y, R, 0.85, 'body', sx)
    m.box((1.6, 3.4, 0.08), (0, 0, 0.52), 'body', 'grafit', name='kryt_dna', seam=0)
    for y in WY:
        for sx in (-1, 1):
            S.bolts(m, (sx * 1.0, y - 0.55, R + 0.5), (sx * 1.0, y + 0.55, R + 0.5), 5, 'X', 0.03, 0.06) if False else None
            for ang in (35, 70, 110, 145):
                import math as _m
                c, sn = _m.cos(_m.radians(ang)), _m.sin(_m.radians(ang))
                m.cyl(0.03, 0.1, (sx * 1.455, y + c * (R + 0.1) * 1.0, R + sn * (R + 0.1)), 'X', 'body', 'ocel', 6, name='sroub_blatniku')
    for sx in (-1, 1):
        m.box((0.5, 0.5, 0.1), (sx * 0.6, 2.3, 1.33), 'body', 'pancir', name='kryt_motoru', ch=0.03, seam=0.03, tri=True)
        for i in range(5):
            m.box((0.34, 0.05, 0.05), (sx * 0.6, 2.18 + i * 0.07, 1.4), 'body', 'cerna', name='zaluzie', seam=0)
    # ---- světla, optika, větrání, týmové plochy
    S.front_lights(m, -2.77, 0.5, 0.80, 0.24)
    for sx in (-1, 1):
        m.light((sx * 0.5, 2.77, 0.95), 'body', 0.2)
        m.box((0.5, 0.04, 0.1), (sx * 0.55, -2.4, 1.16), 'body', 'optika', name='lista', seam=0)
    m.vents(0.0, -1.55, 1.20, 4, 0.55, 0.16, along='y')
    m.vents(0.0, 2.15, 1.30, 4, 0.7, 0.15, along='y')
    m.team_panel((0, -1.45, 1.19), (0.95, 0.55), 'z')       # kapota
    m.team_panel((0, 0.2, 1.815), (0.85, 0.7), 'z')         # střecha
    m.team_panel((0, 2.35, 1.34), (0.85, 0.7), 'z')         # záď
    for sx in (-1, 1):
        S.tpanel(m, (sx * 1.23, -0.7, 0.9), (0.8, 0.22), 'x', 'body', 0.06)   # bok
        S.tpanel(m, (sx * 1.23, 0.5, 0.9), (0.8, 0.22), 'x', 'body', 0.06)
        S.bolts(m, (sx * 0.8, -0.2, 1.805), (sx * 0.8, 0.9, 1.805), 5, 'Z')
        S.bolts(m, (sx * 0.98, -2.2, 1.17), (sx * 0.98, -1.1, 1.24), 5, 'Z')
        S.bolts(m, (sx * 0.9, 1.9, 1.3), (sx * 0.9, 2.5, 1.29), 3, 'Z')
        m.rod((sx * 0.84, -0.8, 1.4), (sx * 1.2, -0.85, 1.62), 0.025, 'body', 'grafit', 6, name='zrcatko_rameno')
        m.box((0.06, 0.2, 0.28), (sx * 1.23, -0.85, 1.64), 'body', 'pancir', name='zrcatko', seam=0, ch=0.02)
        m.box((0.3, 0.45, 0.1), (sx * 0.88, 0.3, 1.85), 'body', 'pancir', name='zebro_strechy', ch=0.04, seam=0.02, tri=True) if False else None
        m.cyl(0.07, 0.16, (sx * 0.62, -2.86, 0.72), 'Y', 'body', 'ocel', 8, name='tazny_hak')
    # ---- RWS na střeše (head) a senzorový stožár vzadu
    m.node('head', (0, 0.55, 1.82))
    mz = S.rws(k, m, (0, 0.55, 1.82), 1.35, 'head')
    m.muzzle('usti', mz)
    m.box((0.22, 0.04, 0.1), (0, 0.18, 2.25), 'head', 'optika', name='zam_opt', seam=0)
    for i in range(4):
        m.box((0.55, 0.06, 0.05), (0, -2.77, 0.64 + i * 0.07), 'body', 'cerna', name='mrizka', seam=0)
    for sx in (-1, 1):
        m.cyl(0.14, 0.1, (sx * 0.5, -2.76, 0.8), 'Y', 'body', 'optika', 10, name='reflektor')
    for y in (-0.1, 0.7):
        m.box((1.1, 0.07, 0.06), (0, y, 1.82), 'body', 'grafit', name='zebro_strechy', seam=0)
    m.box((0.5, 0.4, 0.28), (0.5, 0.55, 1.97), 'head', 'pancir', name='zasobnik', ch=0.04, seam=0.03, tri=True) if False else None
    # poklop, dýmnice, výfuky, nárazník
    m.box((0.45, 0.45, 0.08), (0.0, 1.15, 1.84), 'body', 'pancir', name='poklop', ch=0.04, seam=0.03)
    for sx in (-1, 1):
        for i in range(3):
            m.cyl(0.05, 0.22, (sx * 0.66, -0.2 + i * 0.12, 1.88), 'Z', 'body', 'cerna', 8, name='dymovnice')
        m.cyl(0.07, 0.26, (sx * 0.5, 2.83, 0.82), 'Y', 'body', 'cerna', 8, name='vyfuk')
    m.box((1.5, 0.16, 0.18), (0, -2.82, 0.72), 'body', 'grafit', name='naraznik', seam=0)
    for sx in (-1, 1):
        m.box((0.25, 0.24, 0.2), (sx * 0.5, -2.62, 0.74), 'body', 'pancir', name='klin', ch=0.04, seam=0.02)
    # stožár
    m.cyl(0.18, 0.12, (0, 2.0, 1.34), 'Z', 'body', 'grafit', 10, name='mast_pata')
    m.rod((0, 2.0, 1.3), (0, 2.0, 2.9), 0.045, 'body', 'ocel', 6, name='mast')
    m.box((0.55, 0.38, 0.34), (0, 2.0, 3.0), 'body', 'pancir', name='senzor', ch=0.05, seam=0.03)
    m.box((0.36, 0.04, 0.16), (0, 1.8, 3.02), 'body', 'optika', name='senzor_opt', seam=0)
    m.team_panel((0, 2.0, 3.19), (0.3, 0.26), 'z')
    m.antenna((0.7, 2.4, 1.24), 2.3)
    m.antenna((-0.7, 2.3, 1.24), 1.7)
    return m
