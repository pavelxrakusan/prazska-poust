"""Pomník svatého Václava na Václavském náměstí (J. V. Myslbek, 1912–1924, architekt podstavce A. Dryák).

Bronzová jezdecká socha sv. Václava na kráčejícím koni (pravá přední zdvižená s ohnutým kolenem), světec v přilbě
s kroužkovým nákrčníkem a dlouhým pláštěm drží v pravé ruce kopí s korouhví, levou otěže. Stojí na vysokém žulovém
podstavci (spodní sokl s bronzovým vlysem z proplétaných listů, dřík s nápisem SVATÝ VÁCLAVE…, horní kvádr se
státním znakem). Na nárožních kvádrech dolního stupně stojí bronzoví světci: vpředu sv. Ludmila a sv. Prokop, vzadu
(k muzeu) sv. Anežka Česká a sv. Vojtěch. Celek na stupňovité plošině, kolem nízké kamenné sloupky s řetězy.
Národní muzeum (narodni_muzeum) ani domy náměstí (vaclavske_namesti) tu nejsou.

Půdorys a poloha: OSM (w/172997075 plošina, w/462522672 a w/462522674 podstavec, body soch n/4785809411, n/4579071984–7),
terén DMR 5G (náměstí stoupá k muzeu ~0,08). Výšky odhadnuté z fotek Commons (00, 01, 02, 05): pata koně ~5,9 m,
přilba ~10 m (OSM height 10), hrot kopí ~12,3 m, světci ~2,7 m na kvádrech ~2,1 m.
"""
import math

import numpy as np

import kit
import kit_kun as KK
from kit import Frame, rect

ID = 'svaty_vaclav'
SOURCE = 'vlastní model (tools/blender/dominanty/svaty_vaclav.py); půdorys z OpenStreetMap, terén DMR 5G'
ATTRIBUTION = '© přispěvatelé OpenStreetMap (ODbL 1.0); model Pražská poušť'
BUDGET = 15000
SMOOTH = {'socha_vaclav': 70.0, 'svetci': 70.0}

# osa pomníku: kůň hledí dolů po náměstí k SZ (podle dlouhé osy plošiny OSM)
AXDEG = -124.1
HW = 2.55            # kohoutek koně (m)
Y_HOOF = 5.9         # horní plocha podstavce pod kopyty
HEAVY = 1.0
POSE = dict(profile='myslbek', rf=1.0, lh=0.35, leg=1.12, head_scale=1.1, feather=0.0, mane=0.8, mane_side=1,
            muscle=1.0)
RIDER = dict(s=1.05, u0=0.1, head='prilba', beard=False, cloak=1.0, lean=0.0,
             arm_l=((0.04, 0.17, -0.19), (0.16, 0.22, -0.08)),
             arm_r=((0.05, 0.18, 0.21), (0.15, 0.27, 0.2)),
             weapon='kopi', weapon_dir=(0.06, 1.0, 0.02), banner_dir=(-1.0, 0.0, -0.25))
SAINTS = {'svatá Ludmila': 'kneZna', 'svatý Prokop': 'mnich', 'svatá Anežka Česká': 'jeptiska', 'svatý Vojtěch': 'biskup'}
H_SAINT = 2.5
Y_BLOCK = 2.6        # horní plocha nárožních kvádrů (pata světců)
M = ('kamen_patina_tmavy', 0.92)   # tmavá hnědavá žula podstavce
M2 = ('kamen_patina_tmavy', 1.0)

VIEWS = {
    'namesti': dict(target=(0, 6, 0), az=305, el=10, dist=40, lens=45),          # z náměstí (od SZ)
    'bok': dict(target=(0, 6, 0), az=35, el=8, dist=34, lens=45),
    'muzeum': dict(target=(0, 5, 0), az=130, el=22, dist=42, lens=45),
    'kun': dict(target=(-1.3, 8.6, -2.0), az=250, el=4, dist=16, lens=50),
}
REFS = {
    # 00: levý bok koně zespodu (hlava vlevo), jen socha a horní kvádr
    '00_side': dict(target=(-1.2, 8.4, -1.6), az=236, el=-18, dist=12.5, lens=48),
    # 01: zepředu zespodu (Ludmila vlevo, Prokop vpravo)
    '01_front': dict(target=(0.0, 6.6, 0.0), az=326, el=-22, dist=15, lens=26),
    # 02: zepředu zleva z chodníku (muzeum vzadu)
    '02_side': dict(target=(-0.5, 5.6, -0.8), az=15, el=-6, dist=30, lens=38),
    # 05: zprava zepředu zespodu, muzeum vlevo za pomníkem
    '05_front': dict(target=(-1.0, 7.0, -1.5), az=352, el=-8, dist=14, lens=24),
    # 08: z kupole muzea k SZ
    '08_aerial': dict(target=(-25, 0, -37), az=146, el=20, dist=190, lens=45),
}


def _terrain(ctx):
    """Výška terénu DMR (m nad origin) v bodě (x, z) lokálně, bilineárně z mřížky data['terrain'] (±15 m)."""
    T = np.array((ctx.get('data') or {}).get('terrain') or [[0, 0, 0]], float)
    xs = np.unique(T[:, 0])
    zs = np.unique(T[:, 1])
    if len(xs) < 2:
        return lambda x, z: 0.0
    Hg = np.zeros((len(xs), len(zs)))
    for x, z, h in T:
        Hg[np.searchsorted(xs, x), np.searchsorted(zs, z)] = h

    def f(x, z):
        x = min(max(x, xs[0]), xs[-1])
        z = min(max(z, zs[0]), zs[-1])
        i = min(len(xs) - 2, int(np.searchsorted(xs, x, 'right') - 1))
        j = min(len(zs) - 2, int(np.searchsorted(zs, z, 'right') - 1))
        tx = (x - xs[i]) / (xs[i + 1] - xs[i])
        tz = (z - zs[j]) / (zs[j + 1] - zs[j])
        return float(Hg[i, j] * (1 - tx) * (1 - tz) + Hg[i + 1, j] * tx * (1 - tz) + Hg[i, j + 1] * (1 - tx) * tz +
                     Hg[i + 1, j + 1] * tx * tz)
    return f


def _uv(x, z):
    a = math.radians(AXDEG)
    return x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)


def _xz(u, v):
    a = math.radians(AXDEG)
    return u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)


def frieze(G, L, y0, y1, n0=0.02, m='bronz'):
    """Bronzový vlys z proplétaných listů (v rámci stěny): deska a na lod0 řada oválů (listy)."""
    G.poly([(0.2, y0, n0), (L - 0.2, y0, n0), (L - 0.2, y1, n0), (0.2, y1, n0)], KK.M_DARK)
    if G.lod >= 1:
        return
    k = max(2, int((L - 0.4) / 0.9))
    for i in range(k):
        s = 0.2 + (L - 0.4) * (i + 0.5) / k
        r = (y1 - y0) * 0.36
        ym = (y0 + y1) / 2
        tilt = 0.5 if i % 2 else -0.5
        pts = []
        for j in range(8):
            t = 2 * math.pi * j / 8
            x, y = r * 1.5 * math.cos(t), r * 0.55 * math.sin(t)
            pts.append((s + x * math.cos(tilt) - y * math.sin(tilt), ym + x * math.sin(tilt) + y * math.cos(tilt), n0 + 0.04))
        G.poly(pts, m)


def faces(ring):
    n = len(ring)
    return [(ring[i], ring[(i + 1) % n]) for i in range(n)]


def block(G, u0, v0, u1, v1, y0, y1, m, sub=None):
    G.prism(rect(u0, v0, u1, v1), y0, y1, m, top=True, sub=sub)


def build(G, ctx):
    lo = G.lod == 0
    tg = _terrain(ctx)
    d = ctx.get('data') or {}
    with G.at(Frame.axis((0.0, 0.0), AXDEG)):
        # ------------------------------------------------------------------ plošina se stupni (OSM 11,1 × 6,8 m)
        G.part('plosina')
        Lu, Lv = 5.55, 3.4
        steps = [(0.0, -1.2, 0.05), (0.32, 0.05, 0.27), (0.64, 0.27, 0.5)] if lo else [(0.0, -1.2, 0.5)]
        for inset, y0, y1 in steps:
            block(G, -Lu + inset, -Lv + inset, Lu - inset, Lv - inset, y0, y1, M2)
        # ------------------------------------------------------------------ nárožní kvádry světců a spodní sokl
        G.part('podstavec')
        SU, SV = 3.3, 1.22         # středy kvádrů (OSM body soch)
        bu, bv = 0.7, 0.63
        for su in (-1, 1):
            for sv in (-1, 1):
                cu, cv = su * SU, sv * SV
                block(G, cu - bu, cv - bv, cu + bu, cv + bv, 0.5, Y_BLOCK - 0.12, M)
                block(G, cu - bu - 0.06, cv - bv - 0.06, cu + bu + 0.06, cv + bv + 0.06, Y_BLOCK - 0.12, Y_BLOCK, M2)
        # sokl mezi kvádry: stupně vpředu a vzadu, bronzový vlys
        core = rect(-2.7, -1.77, 2.7, 1.77)       # OSM w/462522672 (7,8 × 3,5 m i s kvádry)
        G.prism(core, 0.5, 2.45, M, top=True)
        if lo:
            for k in range(3):
                for su in (-1, 1):
                    u = su * (2.7 + 0.22 * (2.5 - k))
                    block(G, min(u, su * 2.7), -0.6, max(u, su * 2.7), 0.6, 0.5, 0.5 + 0.22 * (k + 1), M2)
        for a, b in faces(core):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            with G.wall(a, b, 0.0, inside=(0, 0)):
                frieze(G, L, 1.75, 2.3, m=('bronz', 0.7))
                if lo:
                    kit.wall_box(G, -0.05, L + 0.05, 2.3, 2.45, 0.0, 0.12, M2)
        # ------------------------------------------------------------------ dřík s nápisem a horní kvádr se znakem
        sh0 = rect(-2.15, -0.98, 2.15, 0.98)
        sh1 = rect(-2.0, -0.9, 2.0, 0.9)
        G.frustum(sh0, 2.45, sh1, 4.75, M, top=False)
        block(G, -2.12, -0.98, 2.12, 0.98, 4.75, 5.05, M2)       # římsa
        block(G, -1.98, -0.69, 1.98, 0.69, 5.05, Y_HOOF - 0.08, M)
        block(G, -2.03, -0.74, 2.03, 0.74, Y_HOOF - 0.08, Y_HOOF, M2)
        # nápis SVATÝ VÁCLAVE na čelní (SZ) straně dříku, znak (orlice) na horním kvádru
        with G.at(Frame.make((2.04, 0, 0), (0, 0, -1), (0, 1, 0), (1, 0, 0))):
            G.poly([(-0.85, 4.25, 0.0), (0.85, 4.25, 0.0), (0.85, 4.62, 0.0), (-0.85, 4.62, 0.0)], ('zula', 0.7))
            if lo:
                for k in range(13):
                    s = -0.75 + k * 0.125
                    G.poly([(s, 4.32, 0.02), (s + 0.08, 4.32, 0.02), (s + 0.08, 4.55, 0.02), (s, 4.55, 0.02)], 'bronz')
        with G.at(Frame.make((1.99, 0, 0), (0, 0, -1), (0, 1, 0), (1, 0, 0))):
            shield = [(-0.33, 5.68, 0.03), (0.33, 5.68, 0.03), (0.33, 5.42, 0.03), (0.0, 5.12, 0.03), (-0.33, 5.42, 0.03)]
            G.poly(shield[::-1], KK.M_DARK)
        for sv in (-1, 1):          # znak i na bocích horního kvádru
            with G.at(Frame.make((0, 0, sv * 0.70), (sv * 1.0, 0, 0), (0, 1, 0), (0, 0, sv * 1.0))):
                G.poly([(-0.36, 5.66, 0.02), (0.36, 5.66, 0.02), (0.36, 5.40, 0.02), (0.0, 5.12, 0.02), (-0.36, 5.40, 0.02)][::-1],
                       KK.M_DARK)
        # ------------------------------------------------------------------ jezdecká socha
        G.part('socha_vaclav')
        KK.kun(G, (0.15, 0.0), Y_HOOF, HW, yaw=0.0, pose=POSE, rider_cfg=RIDER, heavy=HEAVY)
        # ------------------------------------------------------------------ světci (poloha z OSM)
        G.part('svetci')
        pos = {s['name']: s['pos'] for s in d.get('statues', [])}
        for name, kind in SAINTS.items():
            if name in pos:
                u, v = _uv(*pos[name])
            else:
                u, v = {'svatá Ludmila': (SU, SV), 'svatý Prokop': (SU, -SV), 'svatá Anežka Česká': (-SU, SV),
                        'svatý Vojtěch': (-SU, -SV)}[name]
            u = math.copysign(SU, u)       # na střed kvádru
            v = math.copysign(SV, v)
            KK.figure(G, (u, v), Y_BLOCK, H_SAINT, facing=0.0 if u > 0 else 180.0, kind=kind)
        # ------------------------------------------------------------------ sloupky s řetězy kolem plošiny
        if not lo:
            return
        G.part('zabradli')
        Ru, Rv = Lu + 1.1, Lv + 1.1
        ring = [(-Ru, -Rv), (Ru, -Rv), (Ru, Rv), (-Ru, Rv)]
        posts = []
        for (a, b) in faces(ring):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(1, int(round(L / 2.3)))
            for k in range(n):
                t = k / n
                posts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        tops = []
        for (u, v) in posts:
            x, z = _xz(u, v)
            g = tg(x, z)
            G.prism(rect(u - 0.14, v - 0.14, u + 0.14, v + 0.14), g - 0.3, g + 0.72, 'zula', top=False)
            G.pyramid(rect(u - 0.16, v - 0.16, u + 0.16, v + 0.16), g + 0.72, (u, g + 0.84, v), 'zula')
            tops.append((u, g + 0.62, v))
        if lo:
            for i in range(len(tops)):
                a, b = np.array(tops[i]), np.array(tops[(i + 1) % len(tops)])
                mid = (a + b) / 2 - np.array([0, 0.18, 0])
                KK.tube(G, [tuple(a), tuple(mid), tuple(b)], [.02, .02, .02], nseg=4, spans=2, m=KK.M_DARK,
                        cap0=False, cap1=False)
