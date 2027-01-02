"""Vzhled pěchoty v4: tělo UBC v uniformě + výstroj a zbraně (vlastní low-poly díly, zaoblené tvary).

build(typ) -> {'rig': Rig, 'wpn': konfigurace zbraně pro IK, 'variants': {'' nebo varianta: [Part…]}, 'muzzle': bod ústí v rámci zbraně}
Souřadnice: glTF bind póza (T-póza UBC muže), metry, y nahoru, předek +z, levá strana postavy +x.
Rámec zbraně: počátek = pistolová rukojeť (střed dlaně pravé ruky), +z = ústí, +y = nahoru, +x = vlevo.
"""
import math, os
import numpy as np
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import rig, geo, body
from geo import Part, rbox, cyl, sphere, tube, strap, loft, frame, T, Rx, Ry, Rz, S, VC, TEAM, GLOW

# ------------------------------------------------------------------ paleta (sRGB)
SAND = [(202, 184, 146), (164, 140, 102), (132, 110, 80), (100, 88, 66)]      # vybledlé pouštní maskování
OLIVE = [(108, 112, 80), (84, 88, 62), (130, 120, 88), (62, 64, 48)]
BLACKS = [(44, 44, 48), (36, 36, 40), (58, 58, 62)]
COYOTE = (150, 122, 88)
RANGER = (96, 100, 76)
TAN = (176, 156, 118)
DARK = (40, 40, 42)
METAL = (70, 72, 76)
BOOT = (112, 90, 64)
GLOVE = (70, 64, 54)
TEAMG = (205, 205, 205)   # týmová plocha: světlý odstín (× barva týmu)
LENS = (60, 200, 210)


# ------------------------------------------------------------------ zbraň: držení
def grip_A(palm=(0.005, 0.05, -0.015)):
    """Rámec zbraně v lokálních osách pravého zápěstí (jako Armáda v3: hold() v _spol.py, osy zbraně z Idle_Gun soldier.glb)."""
    wd = np.array([-0.96, 0.237, 0.147])
    wu = np.array([-0.215, -0.965, 0.152])
    z = wd / np.linalg.norm(wd)
    y = wu - z * np.dot(wu, z)
    y /= np.linalg.norm(y)
    x = np.cross(y, z)
    A = np.eye(4)
    A[:3, 0], A[:3, 1], A[:3, 2], A[:3, 3] = x, y, z, palm
    return A


def kick_fn(clip, t):
    shots = {'Idle_Gun_Shoot': [0.0, 0.667], 'Run_Shoot': [0.0, 0.42, 0.833]}.get(clip, [])
    k = 0.0
    for s in shots:
        if t >= s - 1e-6:
            k = max(k, math.exp(-(t - s) / 0.07))
    return k


def wpn_cfg(butt, fore, ready=None, shoot=None, **kw):
    c = {'A': grip_A(), 'A_L': grip_A((0.0, 0.055, -0.02)) @ Rz(math.radians(kw.get('l_roll', 0))), 'butt': np.array(butt), 'fore': np.array(fore),
         'poses': {'Idle_Gun': 'ready', 'Walk': 'ready', 'Run': 'ready', 'Run_Shoot': 'shoot', 'Idle_Gun_Shoot': 'shoot'},
         'ready': ready or {'anchor': (0.07, -0.11, 0.10), 'yaw': 25, 'pitch': 38, 'twist': -15},
         'shoot': shoot or {'anchor': (0.06, 0.0, 0.06), 'yaw': 0, 'pitch': 0, 'twist': -30},
         'pole_R': (-0.7, -1.0, -0.4), 'pole_L': (0.4, -1.0, -0.1), 'kick': kick_fn}
    c.update({k: v for k, v in kw.items() if k.startswith('pole')})
    return c


def weapon_to_rest(R, parts, wpn):
    """Díly zbraně (v rámci zbraně) -> bind póza, tuze na Wrist.R."""
    Wr = R.W1[R.idx['Wrist.R']]
    Rr, _ = rig.rot_of(Wr)
    F = np.eye(4)
    F[:3, :3] = Rr
    F[:3, 3] = Wr[:3, 3]
    M = F @ wpn['A']
    j = R.jn.index('Wrist.R')
    for p in parts:
        p.xf(M).bone(j)
    return parts


# ------------------------------------------------------------------ zbraně (v rámci zbraně)
def rifle(scope=True, long=False, supp=False, tan=False):
    """Útočná puška (obecná, AR styl): pouzdro závěru, předpažbí, hlaveň s tlumičem plamene, výsuvná pažba, zakřivený zásobník, kolimátor/optika."""
    f = TAN if tan else DARK
    L = 1.35 if long else 1.0
    P = [rbox((0.042, 0.062, 0.26), DARK, name='pouzdro').xf(T((0, 0.035, 0.06))),
         rbox((0.05, 0.055, 0.27 * L), f, bevel=0.35, name='predpazbi').xf(T((0, 0.038, 0.32 * L + 0.02))),
         cyl(0.011, 0.011, 0.16 * L, DARK, seg=8, name='hlaven').xf(T((0, 0.04, 0.53 * L + 0.02))),
         rbox((0.036, 0.085, 0.04), DARK, bevel=0.3, name='rukojet').xf(T((0, -0.03, -0.005)) @ Rx(math.radians(-18))),
         rbox((0.026, 0.11, 0.055), DARK, bevel=0.25, name='zasobnik').xf(T((0, -0.045, 0.11)) @ Rx(math.radians(12))),
         cyl(0.016, 0.016, 0.16, DARK, seg=8, name='trubka').xf(T((0, 0.045, -0.12))),
         rbox((0.04, 0.085, 0.16), f, bevel=0.3, taper=(1.0, 0.8), name='pazba').xf(T((0, 0.03, -0.22)) @ Rx(math.radians(4)))]
    if supp:
        P.append(cyl(0.02, 0.02, 0.17, DARK, seg=10, name='tlumic').xf(T((0, 0.04, 0.53 * L + 0.17))))
    else:
        P.append(cyl(0.015, 0.015, 0.05, METAL, seg=8, name='usti').xf(T((0, 0.04, 0.61 * L + 0.02))))
    if scope == 'long':
        P += [cyl(0.022, 0.024, 0.3, DARK, seg=10, name='optika').xf(T((0, 0.11, 0.06))),
              cyl(0.028, 0.022, 0.05, DARK, seg=10, name='optika_obj').xf(T((0, 0.11, 0.23))),
              cyl(0.02, 0.02, 0.004, LENS, GLOW, seg=10, name='cocka').xf(T((0, 0.11, 0.258))),
              rbox((0.02, 0.04, 0.05), DARK, name='montaz').xf(T((0, 0.075, 0.03)))]
    elif scope:
        P += [rbox((0.034, 0.045, 0.075), DARK, bevel=0.3, name='kolimator').xf(T((0, 0.095, 0.08))),
              cyl(0.014, 0.014, 0.004, LENS, GLOW, seg=8, name='cocka').xf(T((0, 0.1, 0.119)))]
    return P, {'butt': (0, 0.03, -0.30), 'fore': (0, 0.012, 0.30 * L), 'muzzle': (0, 0.04, (0.7 if supp else 0.64) * L + 0.02)}


def launcher():
    """Protitankový raketomet (RPG styl): trubka s rozšířenou zadní tryskou, hlavice s kuželem, dvě rukojeti, optika."""
    P = [cyl(0.035, 0.035, 0.95, (92, 98, 70), seg=10, name='trubka').xf(T((0, 0.06, 0.08))),
         cyl(0.035, 0.055, 0.16, (70, 74, 54), seg=10, name='tryska').xf(T((0, 0.06, -0.46)) @ Rx(math.pi)),
         cyl(0.045, 0.045, 0.14, (84, 90, 62), seg=10, name='hlavice').xf(T((0, 0.06, 0.62))),
         cyl(0.045, 0.004, 0.2, (84, 90, 62), seg=10, name='kuzel').xf(T((0, 0.06, 0.79))),
         rbox((0.034, 0.09, 0.04), DARK, bevel=0.3, name='rukojet').xf(T((0, 0.0, 0.0)) @ Rx(math.radians(-15))),
         rbox((0.034, 0.08, 0.04), DARK, bevel=0.3, name='rukojet2').xf(T((0, 0.01, 0.28))),
         rbox((0.03, 0.05, 0.08), DARK, name='optika').xf(T((0.055, 0.1, 0.12))),
         cyl(0.012, 0.012, 0.004, LENS, GLOW, seg=8, name='cocka').xf(T((0.055, 0.1, 0.162)))]
    return P, {'butt': (0, 0.06, -0.2), 'fore': (0, 0.0, 0.28), 'muzzle': (0, 0.06, 0.9)}


def shotgun():
    P = [rbox((0.042, 0.06, 0.22), DARK, name='pouzdro').xf(T((0, 0.035, 0.06))),
         cyl(0.013, 0.013, 0.42, DARK, seg=8, name='hlaven').xf(T((0, 0.05, 0.38))),
         cyl(0.013, 0.013, 0.34, DARK, seg=8, name='trubka').xf(T((0, 0.02, 0.34))),
         rbox((0.046, 0.045, 0.14), (120, 92, 62), bevel=0.35, name='pumpa').xf(T((0, 0.022, 0.3))),
         rbox((0.036, 0.085, 0.04), DARK, bevel=0.3, name='rukojet').xf(T((0, -0.03, -0.005)) @ Rx(math.radians(-18))),
         rbox((0.04, 0.08, 0.2), (120, 92, 62), bevel=0.3, taper=(1.0, 0.8), name='pazba').xf(T((0, 0.025, -0.18)))]
    return P, {'butt': (0, 0.03, -0.28), 'fore': (0, 0.0, 0.3), 'muzzle': (0, 0.05, 0.6)}


def smg():
    """Kompaktní samopal s tlumičem (PDW styl), přední rukojeť v 0,3 m a vysunutá pažba (stejné úchopy jako puška velitele)."""
    K = (30, 30, 32)
    P = [rbox((0.044, 0.07, 0.26), K, bevel=0.3, name='telo').xf(T((0, 0.035, 0.08))),
         rbox((0.05, 0.05, 0.14), K, bevel=0.3, name='predpazbi').xf(T((0, 0.035, 0.27))),
         cyl(0.021, 0.021, 0.2, K, seg=10, name='tlumic').xf(T((0, 0.04, 0.44))),
         rbox((0.03, 0.07, 0.035), K, bevel=0.3, name='predni_rukojet').xf(T((0, -0.02, 0.3))),
         rbox((0.034, 0.08, 0.04), K, bevel=0.3, name='rukojet').xf(T((0, -0.03, 0.0)) @ Rx(math.radians(-15))),
         rbox((0.024, 0.15, 0.035), K, bevel=0.2, name='zasobnik').xf(T((0, -0.07, 0.11)) @ Rx(math.radians(6))),
         rbox((0.034, 0.024, 0.2), K, name='ramenni_opora').xf(T((0, 0.05, -0.15))),
         rbox((0.036, 0.08, 0.035), K, bevel=0.3, name='botka').xf(T((0, 0.03, -0.27))),
         rbox((0.03, 0.04, 0.06), K, bevel=0.3, name='kolimator').xf(T((0, 0.095, 0.1))),
         cyl(0.012, 0.012, 0.004, LENS, GLOW, seg=8, name='cocka').xf(T((0, 0.1, 0.131)))]
    return P, {'butt': (0, 0.03, -0.30), 'fore': (0, 0.012, 0.30), 'muzzle': (0, 0.04, 0.54)}


# ------------------------------------------------------------------ výstroj na těle (bind póza)
class Kit:
    def __init__(self, R, bp):
        self.R = R
        self.bp = bp   # tělo (Part)
        self.hc = R.target['Head'] + np.array([0, 0.095, 0.012])   # střed hlavy
        self.bvh = BVHTree.FromPolygons([Vector(v) for v in bp.V], [tuple(int(i) for i in f) for f in bp.F], epsilon=0.0)
        self.kd = KDTree(len(bp.V))
        for i, v in enumerate(bp.V):
            self.kd.insert(Vector(v), i)
        self.kd.balance()

    def j(self, n):
        return self.R.jn.index(n)

    def surf(self, x, y, side=1, pad=0.0):
        """Bod na povrchu těla (paprsek zepředu side=1 / zezadu -1 v rovině x, y) + pad podél normály."""
        o = Vector((x, y, side * 0.6))
        hit = self.bvh.ray_cast(o, Vector((0, 0, -side)), 2.0)
        if hit[0] is None:
            return np.array([x, y, 0.0]), np.array([0, 0, side])
        n = np.array(hit[1])
        return np.array(hit[0]) + n * pad, n

    def skin_weights(self, p, allow=None, k=4):
        """Váhy dílu podle nejbližších vrcholů těla (jen kosti z allow, jinak všechny)."""
        ids = None if allow is None else {self.j(n) for n in allow}
        for i, v in enumerate(p.V):
            acc = {}
            for (co, bi, d) in self.kd.find_n(Vector(v), k):
                w0 = 1.0 / (d + 0.01)
                for q in range(4):
                    jj, ww = int(self.bp.J[bi, q]), self.bp.W[bi, q]
                    if ww <= 0 or (ids is not None and jj not in ids):
                        continue
                    acc[jj] = acc.get(jj, 0.0) + ww * w0
            if not acc:
                acc = {self.j(allow[0]) if allow else self.j('Chest'): 1.0}
            ws = sorted(acc.items(), key=lambda t: -t[1])[:4]
            s = sum(w for _, w in ws)
            p.J[i] = 0
            p.W[i] = 0
            for q, (jj, ww) in enumerate(ws):
                p.J[i, q] = jj
                p.W[i, q] = ww / s
        return p

    def shell(self, sel, off, color, cls=VC, thick=0.012, allow=None, name='shell', flat=None, any_vert=False):
        """Plášť z ploch těla (sel(V) -> bool po vrcholech, plocha se bere, když platí pro všechny 3) posunutý o off podél normály,
        s tloušťkou (bmesh solidify). flat = (z_front, z_back): přední/zadní strana se srovná k rovině (pláty vesty)."""
        V, F = self.bp.V, self.bp.F
        N = body.vnormals(V, F)
        m = sel(V)
        fm = m[F].any(1) if any_vert else m[F].all(1)
        used = np.unique(F[fm])
        remap = -np.ones(len(V), dtype=np.int64)
        remap[used] = np.arange(len(used))
        P = V[used] + N[used] * off
        if flat:
            zf, zb, k = flat
            front = P[:, 2] > zf
            P[front, 2] = P[front, 2] * (1 - k) + np.maximum(P[front, 2], zf + 0.0) * k
        bm = bmesh.new()
        vs = [bm.verts.new(Vector(p)) for p in P]
        for f in F[fm]:
            try:
                bm.faces.new([vs[remap[i]] for i in f])
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        if thick:
            bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-thick)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        p = geo.from_bm(bm, color, cls, 45.0, name)
        return self.skin_weights(p, allow)

    def rigid(self, parts, bone):
        jj = self.j(bone)
        for p in parts:
            p.bone(jj)
        return parts

    def ring(self, y, off, n=16, zc=-0.03, amin=None, amax=None, rmax=0.19):
        """Obrys těla ve výšce y (paprsky zvenku ke středu (0, y, zc)) posunutý o off ven; amin/amax = jen výseč (úhel 0 = vpředu, kladný = vlevo)."""
        pts = []
        full = amin is None
        for i in range(n if full else n + 1):
            a = 2 * math.pi * i / n if full else amin + (amax - amin) * i / n
            d = np.array([math.sin(a), 0.0, math.cos(a)])
            o = np.array([0, y, zc]) + d * 0.6
            hit = self.bvh.ray_cast(Vector(o), Vector(-d), 0.6)
            q = np.array(hit[0]) if hit[0] is not None else np.array([0, y, zc]) + d * 0.12
            r = float(np.dot(q - np.array([0, y, zc]), d))
            if r > rmax:   # paprsek trefil paži (T-póza): obrys trupu má nejvýš rmax
                q = np.array([0, y, zc]) + d * rmax
            pts.append(q + d * off)
        return np.array(pts)

    def wrap(self, ys, off, color, cls=VC, n=16, thick=0.012, allow=None, name='obal', offs=None, zc=-0.03):
        """Pás kolem trupu (vesta, opasek): loft obrysů ve výškách ys, tloušťka solidify, váhy z těla."""
        rings = [self.ring(y, (offs[i] if offs else off), n, zc) for i, y in enumerate(ys)]
        bm = bmesh.new()
        vs = [[bm.verts.new(Vector(p)) for p in r] for r in rings]
        for a, b in zip(vs[:-1], vs[1:]):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], b[j], b[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        if thick:
            bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-thick)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        p = geo.from_bm(bm, color, cls, 50.0, name)
        return self.skin_weights(p, allow)

    # -------------------------------------------------------------- díly
    def helmet(self, cover=SAND[1], band=True, nvg=True, goggles=True, color_cls=VC):
        c = self.hc
        P = []
        dome = sphere((0.122, 0.118, 0.138), cover, color_cls, seg=14, rings=10, cut=-0.02, smooth=70, name='helma')
        dome.xf(T(c + np.array([0, 0.012, -0.008])) @ Rx(math.radians(-10)))
        P.append(dome)
        rim = cyl(0.126, 0.126, 0.016, cover, seg=14, caps=False, name='lem')
        rim.xf(T(c + np.array([0, -0.004, -0.01])) @ Rx(math.radians(-10)) @ Rx(math.pi / 2) @ S(1, 1.1, 1))
        P.append(rim)
        if band:   # týmový pás kolem helmy
            b = cyl(0.127, 0.123, 0.03, TEAMG, TEAM, seg=14, caps=False, smooth=60, name='team_helma')
            b.xf(T(c + np.array([0, 0.045, -0.014])) @ Rx(math.radians(-10)) @ Rx(-math.pi / 2) @ S(1, 1.12, 1))
            P.append(b)
        for s in (-1, 1):   # sluchátka (headset)
            P.append(cyl(0.036, 0.036, 0.03, DARK, seg=10, name='sluchatko').xf(T(c + np.array([s * 0.093, -0.045, -0.005])) @ Ry(s * math.pi / 2)))
            P.append(rbox((0.012, 0.07, 0.03), DARK, name='lista').xf(T(c + np.array([s * 0.116, 0.02, -0.005]))))
        if nvg:
            P.append(rbox((0.05, 0.04, 0.025), DARK, bevel=0.3, name='nvg').xf(T(c + np.array([0, 0.085, 0.118])) @ Rx(math.radians(-30))))
        if goggles:   # brýle na helmě
            P.append(rbox((0.15, 0.04, 0.03), (58, 56, 50), bevel=0.45, name='bryle').xf(T(c + np.array([0, 0.072, 0.112])) @ Rx(math.radians(-25)) @ S(1, 1, 1)))
            P.append(rbox((0.12, 0.028, 0.01), (60, 90, 96), bevel=0.3, name='bryle_sklo').xf(T(c + np.array([0, 0.074, 0.13])) @ Rx(math.radians(-25))))
        return self.rigid(P, 'Head')

    def vest(self, color=TEAMG, cls=TEAM, pouches=COYOTE, back=True, mags=3, radio=True):
        """Nosič plátů: plášť kolem trupu (týmová barva), přední a zadní plát, sumky na zásobníky, vysílačka, ramenní popruhy."""
        R = self.R
        xa = abs(R.target['UpperArm.L'][0]) - 0.02

        def sel(V):
            arm = body.bone_w(self.bp, R, ('UpperArm', 'LowerArm', 'Wrist'))
            return (V[:, 1] > 1.0) & (V[:, 1] < 1.47) & (np.abs(V[:, 0]) < xa) & (arm < 0.25)
        P = [self.wrap([1.04, 1.12, 1.2, 1.28, 1.35], 0.028, color, cls, 16, 0.014, ['Hips', 'Abdomen', 'Torso', 'Chest'], 'vesta', offs=[0.026, 0.03, 0.03, 0.03, 0.028])]
        for sx in (-1, 1):   # ramenní popruhy vesty přes rameno
            xs = sx * 0.1
            pf0, _ = self.surf(xs, 1.36, 1, 0.03)
            pb0, _ = self.surf(xs, 1.36, -1, 0.03)
            top = np.array([xs * 1.05, R.target['Shoulder.L'][1] + 0.035, -0.035])
            pts = [pf0, (pf0 + top) / 2 + np.array([0, 0.02, 0.02]), top, (pb0 + top) / 2 + np.array([0, 0.02, -0.02]), pb0]
            ups = [(0, 0, 1), (0, 0.7, 0.7), (0, 1, 0), (0, 0.7, -0.7), (0, 0, -1)]
            P.append(self.skin_weights(strap(pts, 0.075, 0.014, color, cls, up=ups, name='popruh'), ['Chest', 'Neck']))
        allow = ['Chest']
        # pláty: zaoblené desky vpředu a vzadu
        pf, nf = self.surf(0, 1.30, 1, 0.04)
        plate = rbox((0.27, 0.3, 0.03), color, cls, bevel=0.45, segs=2, taper=(0.82, 1.0), name='plat')
        P += self.rigid([plate.xf(T(pf + np.array([0, -0.02, 0.0])) @ Rx(math.radians(-6)))], 'Chest')
        if back:
            pb, nb = self.surf(0, 1.28, -1, 0.04)
            P += self.rigid([rbox((0.28, 0.32, 0.03), color, cls, bevel=0.45, segs=2, taper=(0.85, 1.0), name='plat_zada').xf(T(pb + np.array([0, -0.02, 0.0])) @ Rx(math.radians(4)))], 'Chest')
        # sumky na zásobníky (břicho)
        for i in range(mags):
            x = (i - (mags - 1) / 2) * 0.078
            p0, _ = self.surf(x, 1.13, 1, 0.075)
            P += self.rigid([rbox((0.068, 0.12, 0.05), pouches, bevel=0.3, name='sumka').xf(T(p0)),
                             rbox((0.072, 0.035, 0.056), (pouches[0] * 0.85, pouches[1] * 0.85, pouches[2] * 0.85), bevel=0.3, name='klopa').xf(T(p0 + np.array([0, 0.055, 0.002])))], 'Torso')
        if radio:
            p0, _ = self.surf(-0.16, 1.18, 1, 0.02)
            P += self.rigid([rbox((0.06, 0.13, 0.05), RANGER, bevel=0.25, name='radio').xf(T(p0 + np.array([-0.01, 0, -0.04]))),
                             cyl(0.005, 0.005, 0.22, DARK, seg=5, name='antena').xf(T(p0 + np.array([-0.02, 0.17, -0.05])) @ Rx(-math.pi / 2))], 'Chest')
        return P

    def belt(self, color=RANGER, pouches=COYOTE, holster=False):
        def sel(V):
            return (V[:, 1] > 0.93) & (V[:, 1] < 1.0) & (np.abs(V[:, 0]) < 0.2)
        P = [self.wrap([0.94, 0.99], 0.02, color, VC, 16, 0.012, ['Hips', 'Abdomen'], 'opasek')]
        for s in (-1, 1):
            p0, _ = self.surf(s * 0.15, 0.96, 1, 0.03)
            P += self.rigid([rbox((0.06, 0.08, 0.05), pouches, bevel=0.3, name='kapsa').xf(T(p0 + np.array([s * 0.01, 0, -0.04])))], 'Hips')
        if holster:
            P += self.rigid([rbox((0.05, 0.15, 0.06), DARK, bevel=0.3, name='pouzdro').xf(T((-0.15, 0.82, 0.03)))], 'UpperLeg.R')
        return P

    def boots(self, color=BOOT, sole=(52, 46, 40)):
        """Kotníkové boty: zaoblená bota na chodidle (kost Foot) + nízká holeň kolem kotníku (kost LowerLeg)."""
        P = []
        for sx, S_ in ((1, 'L'), (-1, 'R')):
            f = self.R.target[f'Foot.{S_}']
            k = self.R.target[f'LowerLeg.{S_}']
            P += self.rigid([rbox((0.1, 0.085, 0.26), color, bevel=0.45, segs=2, taper=(0.9, 0.75), name='bota').xf(T((f[0], 0.05, f[2] + 0.07))),
                             rbox((0.108, 0.026, 0.275), sole, bevel=0.35, name='podrazka').xf(T((f[0], 0.013, f[2] + 0.072)))], f'Foot.{S_}')
            d = (f - k) / np.linalg.norm(f - k)
            c = f + (k - f) * 0.2
            P += self.rigid([cyl(0.056, 0.05, 0.14, color, seg=10, caps=False, name='holen').xf(T(c + np.array([0, 0, 0.005])) @ frame(-d, (0, 0, 1)))], f'LowerLeg.{S_}')
        return P

    def knees(self, color=(74, 72, 62)):
        P = []
        for s, S_ in ((1, 'L'), (-1, 'R')):
            k = self.R.target[f'LowerLeg.{S_}']
            P += self.rigid([rbox((0.1, 0.12, 0.05), color, bevel=0.45, segs=2, name='koleno').xf(T(k + np.array([0, -0.005, 0.085])))], f'LowerLeg.{S_}')
        return P

    def cargo(self, color):
        P = []
        for s, S_ in ((1, 'L'), (-1, 'R')):
            h = self.R.target[f'UpperLeg.{S_}']
            P += self.rigid([rbox((0.05, 0.13, 0.11), color, bevel=0.35, name='cargo').xf(T(h + np.array([s * 0.085, -0.27, 0.01])))], f'UpperLeg.{S_}')
        return P

    def backpack(self, size=(0.3, 0.38, 0.16), color=RANGER, y=1.22, flap=True, flap_cls=TEAM):
        pb, _ = self.surf(0, y, -1, 0.045)
        c = pb + np.array([0, 0, -size[2] / 2])
        P = [rbox(size, color, bevel=0.3, segs=2, taper=(0.9, 0.85), name='batoh').xf(T(c))]
        if flap:
            P.append(rbox((size[0] * 0.92, size[1] * 0.35, size[2] * 0.6), TEAMG if flap_cls == TEAM else color, flap_cls, bevel=0.35, name='team_batoh').xf(T(c + np.array([0, size[1] * 0.38, -size[2] * 0.12]))))
        P.append(rbox((size[0] * 0.7, size[1] * 0.3, 0.05), color, bevel=0.35, name='kapsa_batohu').xf(T(c + np.array([0, -size[1] * 0.18, -size[2] / 2 - 0.02]))))
        return self.rigid(P, 'Chest'), c

    def armband(self, side='L', color=TEAMG, cls=TEAM, y=None):
        """Páska na paži (kolem nadloktí)."""
        R = self.R
        a, b = R.target[f'UpperArm.{side}'], R.target[f'LowerArm.{side}']
        c = a + (b - a) * 0.45
        d = (b - a) / np.linalg.norm(b - a)
        return self.rigid([cyl(0.058, 0.058, 0.06, color, cls, seg=10, caps=False, name='paska').xf(T(c + np.array([0, 0, -0.012])) @ frame(d, (0, 1, 0)) @ S(1, 0.9, 1))], f'UpperArm.{side}')

    def patch(self, side='L', color=TEAMG, cls=TEAM):
        """Nášivka na rameni (vnější strana nadloktí)."""
        R = self.R
        a, b = R.target[f'UpperArm.{side}'], R.target[f'LowerArm.{side}']
        c = a + (b - a) * 0.3
        s = 1 if side == 'L' else -1
        return self.rigid([rbox((0.07, 0.012, 0.08), color, cls, bevel=0.4, name='nasivka').xf(T(c + np.array([0, 0.05, -0.012])))], f'UpperArm.{side}')


def _kit_extra():
    def boonie(self, color=SAND[1], band=True):
        c = self.hc
        P = [sphere((0.118, 0.1, 0.13), color, seg=12, rings=7, cut=0.0, smooth=70, name='klobouk').xf(T(c + np.array([0, 0.045, -0.01]))),
             cyl(0.2, 0.19, 0.016, color, seg=16, name='krempa').xf(T(c + np.array([0, 0.04, -0.01])) @ Rx(-math.pi / 2) @ S(1, 1.08, 1))]
        if band:
            P.append(cyl(0.121, 0.119, 0.028, TEAMG, TEAM, seg=12, caps=False, smooth=60, name='team_klobouk').xf(T(c + np.array([0, 0.065, -0.01])) @ Rx(-math.pi / 2) @ S(1, 1.1, 1)))
        return self.rigid(P, 'Head')

    def beret(self, color=TEAMG, cls=TEAM, headset=True):
        c = self.hc
        P = [sphere((0.13, 0.055, 0.135), color, cls, seg=14, rings=6, cut=0.0, smooth=70, name='baret').xf(T(c + np.array([0.02, 0.075, -0.01])) @ Rz(math.radians(-14))),
             cyl(0.112, 0.112, 0.02, (40, 30, 24), seg=14, caps=False, name='lem_baretu').xf(T(c + np.array([0, 0.07, -0.01])) @ Rz(math.radians(-10)) @ Rx(-math.pi / 2) @ S(1, 1.1, 1)),
             rbox((0.025, 0.03, 0.008), (214, 180, 74), bevel=0.3, name='odznak').xf(T(c + np.array([-0.055, 0.095, 0.1])))]
        if headset:
            P += [cyl(0.034, 0.034, 0.028, DARK, seg=10, name='sluchatko').xf(T(c + np.array([-0.093, -0.01, -0.005])) @ Ry(-math.pi / 2)),
                  cyl(0.005, 0.005, 0.11, DARK, seg=5, name='mikrofon').xf(T(c + np.array([-0.07, -0.05, 0.06])) @ Ry(math.radians(35)))]
        return self.rigid(P, 'Head')

    def cap(self, color=(34, 34, 38)):
        c = self.hc
        return self.rigid([sphere((0.118, 0.095, 0.128), color, seg=12, rings=6, cut=0.0, smooth=70, name='cepice').xf(T(c + np.array([0, 0.03, -0.01]))),
                           rbox((0.15, 0.012, 0.085), color, bevel=0.45, name='stitek').xf(T(c + np.array([0, 0.04, 0.135])) @ Rx(math.radians(-10)))], 'Head')

    def shades(self, color=(14, 14, 16)):
        c = self.hc
        P = [rbox((0.135, 0.032, 0.01), color, bevel=0.4, name='bryle').xf(T(c + np.array([0, -0.008, 0.098])))]
        for sx in (-1, 1):   # stranice k uším
            P.append(rbox((0.006, 0.012, 0.1), color, name='stranice').xf(T(c + np.array([sx * 0.07, -0.004, 0.05]))))
        return self.rigid(P, 'Head')

    def eyewear(self, color=(58, 56, 50), lens=(150, 170, 160), glow=False, up=False):
        """Brýle na očích (ochranné / proti písku); glow = svítící skla (vizuálně čitelné zblízka)."""
        c = self.hc
        dy = 0.065 if up else 0.004
        P = [rbox((0.155, 0.042, 0.03), color, bevel=0.45, name='bryle').xf(T(c + np.array([0, dy, 0.108 if not up else 0.1])) @ Rx(math.radians(-20 if up else 0)))]
        for sx in (-1, 1):
            P.append(cyl(0.02, 0.02, 0.006, LENS if glow else lens, GLOW if glow else VC, seg=10, name='sklo').xf(T(c + np.array([sx * 0.034, dy, 0.124 if not up else 0.116])) @ Rx(math.radians(-20 if up else 0))))
        P.append(cyl(0.128, 0.128, 0.012, color, seg=14, caps=False, name='gumicka').xf(T(c + np.array([0, dy, -0.012])) @ Rx(-math.pi / 2) @ S(1, 1.12, 1)))
        return self.rigid(P, 'Head')

    def headwrap(self, color=TEAMG, cls=TEAM, face=True):
        """Šátek (šemág) kolem hlavy a krku; face = přes nos a ústa."""
        c = self.hc
        P = [self.rigid([sphere((0.124, 0.125, 0.138), color, cls, seg=14, rings=9, cut=-0.05, smooth=70, name='satek').xf(T(c + np.array([0, 0.018, -0.01])))], 'Head')[0]]
        if face:
            P += self.rigid([sphere((0.118, 0.075, 0.13), color, cls, seg=14, rings=6, cut=0.0, smooth=70, name='rousko').xf(T(c + np.array([0, -0.06, 0.0])) @ Rx(math.pi))], 'Head')
        n = self.R.target['Neck']
        P += self.skin_weights(cyl(0.085, 0.1, 0.09, color, cls, seg=14, caps=False, smooth=70, name='nakrcnik').xf(T(n + np.array([0, 0.02, -0.005])) @ Rx(-math.pi / 2)), ['Neck', 'Chest']),
        P.append(self.rigid([sphere((0.06, 0.1, 0.04), color, cls, seg=8, rings=5, smooth=60, name='cip').xf(T(c + np.array([0, -0.1, -0.13])))], 'Neck')[0])
        return P

    def cloak(self, color=(138, 108, 72), length=0.62, hood=True):
        """Pouštní plášť: obal přes ramena a trup + zadní díl ke kolenům, kapuce spuštěná na zádech."""
        R = self.R
        P = [self.wrap([1.18, 1.28, 1.37, 1.45], 0.045, color, VC, 16, 0.01, ['Torso', 'Chest', 'Neck'], 'plast', offs=[0.05, 0.05, 0.05, 0.035])]
        top = R.target['Shoulder.L'][1] + 0.02
        pts = [np.array([0, top, -0.11]), np.array([0, 1.15, -0.17]), np.array([0, 1.15 - length * 0.5, -0.2]), np.array([0, 1.15 - length, -0.2])]
        w = [0.36, 0.42, 0.46, 0.48]
        bm = bmesh.new()
        rows = []
        for q, wd in zip(pts, w):
            rows.append([bm.verts.new(Vector(q + np.array([x * wd / 2, 0, -0.02 * (1 - x * x)]))) for x in np.linspace(-1, 1, 7)])
        for a, b in zip(rows[:-1], rows[1:]):
            for i in range(6):
                bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.012)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        cape = geo.from_bm(bm, color, VC, 50.0, 'plast_zada')
        P.append(self.skin_weights(cape, ['Chest', 'Torso', 'Abdomen']))
        if hood:
            P += self.rigid([sphere((0.15, 0.08, 0.1), (color[0] * 0.9, color[1] * 0.9, color[2] * 0.9), seg=10, rings=5, smooth=60, name='kapuce').xf(T(np.array([0, top + 0.02, -0.15])))], 'Chest')
        return P

    def medpack(self):
        (P, c) = self.backpack((0.3, 0.34, 0.15), RANGER, 1.22, flap=True)
        back = c + np.array([0, 0, -0.085])
        P += self.rigid([rbox((0.17, 0.17, 0.012), (236, 236, 230), bevel=0.2, name='kriz_pole').xf(T(back + np.array([0, -0.03, -0.0]))),
                         rbox((0.11, 0.035, 0.014), (200, 30, 30), name='kriz').xf(T(back + np.array([0, -0.03, -0.004]))),
                         rbox((0.035, 0.11, 0.014), (200, 30, 30), name='kriz').xf(T(back + np.array([0, -0.03, -0.004])))], 'Chest')
        return P

    def redcross_band(self, side='R'):
        P = self.armband(side, (236, 236, 230), VC)
        R = self.R
        a, b = R.target[f'UpperArm.{side}'], R.target[f'LowerArm.{side}']
        c = a + (b - a) * 0.45
        P += self.rigid([rbox((0.03, 0.012, 0.045), (200, 30, 30), name='kriz').xf(T(c + np.array([0, 0.058, -0.012]))),
                         rbox((0.045, 0.012, 0.016), (200, 30, 30), name='kriz').xf(T(c + np.array([0, 0.059, -0.012])))], f'UpperArm.{side}')
        return P

    def toolpack(self):
        (P, c) = self.backpack((0.32, 0.36, 0.17), (84, 80, 62), 1.2, flap=True)
        top = c + np.array([0, 0.19, 0])
        P += self.rigid([cyl(0.012, 0.012, 0.3, (120, 92, 62), seg=6, name='nasada').xf(T(top + np.array([0.09, 0.08, -0.02])) @ Rx(-math.pi / 2) @ Rz(0.2)),
                         rbox((0.12, 0.03, 0.04), METAL, bevel=0.2, name='lopatka').xf(T(top + np.array([0.12, 0.24, -0.02]))),
                         cyl(0.01, 0.01, 0.26, (200, 60, 30), seg=6, name='pacidlo').xf(T(top + np.array([-0.1, 0.06, -0.04])) @ Rx(-math.pi / 2) @ Rz(-0.25)),
                         cyl(0.045, 0.045, 0.24, (96, 100, 76), seg=10, name='karimatka').xf(T(c + np.array([0, -0.2, -0.02])) @ Ry(math.pi / 2))], 'Chest')
        return P

    def toolbelt(self):
        P = self.belt(RANGER, COYOTE)
        p0, _ = self.surf(0.19, 0.93, 1, 0.0)
        P += self.rigid([rbox((0.07, 0.1, 0.06), (120, 96, 66), bevel=0.3, name='brasna').xf(T(p0 + np.array([0.02, -0.03, -0.05]))),
                         cyl(0.012, 0.012, 0.2, (120, 92, 62), seg=6, name='kladivo').xf(T(p0 + np.array([0.045, -0.1, -0.1]))),
                         rbox((0.08, 0.03, 0.03), METAL, name='kladivo_hlava').xf(T(p0 + np.array([0.045, 0.0, -0.1])))], 'Hips')
        return P

    def rockets(self, c):
        P = []
        for dx in (-0.07, 0.05):
            base = c + np.array([dx, 0.15, -0.02])
            P += [cyl(0.03, 0.03, 0.22, (84, 90, 62), seg=10, name='raketa').xf(T(base + np.array([0, 0.11, 0])) @ Rx(-math.pi / 2)),
                  cyl(0.036, 0.004, 0.13, (84, 90, 62), seg=10, name='hlavice').xf(T(base + np.array([0, 0.285, 0])) @ Rx(-math.pi / 2))]
        return self.rigid(P, 'Chest')

    def shoulderboards(self, color=TEAMG, cls=TEAM):
        P = []
        for S_ in ('L', 'R'):
            a = self.R.target[f'UpperArm.{S_}']
            P += self.rigid([rbox((0.12, 0.016, 0.06), color, cls, bevel=0.3, name='naramenik').xf(T(a + np.array([-0.03 * (1 if S_ == 'L' else -1), 0.06, -0.01])))], 'Chest')
        return P

    for f in (boonie, beret, cap, shades, eyewear, headwrap, cloak, medpack, redcross_band, toolpack, toolbelt, rockets, shoulderboards):
        setattr(Kit, f.__name__, f)


_kit_extra()

# ------------------------------------------------------------------ typy
UNIFORM_DESERT = {'jacket': {'pal': SAND, 'freq': 7.5}, 'pants': {'pal': [(c[0] * 0.93, c[1] * 0.92, c[2] * 0.9) for c in SAND], 'freq': 7.0}, 'boots': BOOT, 'gloves': GLOVE,
                  'infl': {'jacket': 0.012, 'pants': 0.016, 'boots': 0.014}, 'boot_top': 0.25}


OLIVE_UNI = {'jacket': {'pal': OLIVE, 'freq': 7.0}, 'pants': {'pal': OLIVE, 'freq': 6.5}, 'boots': (56, 46, 38), 'gloves': None,
             'infl': {'jacket': 0.016, 'pants': 0.016, 'boots': 0.014}, 'boot_top': 0.25, 'sleeve': 0.85}
DUNE_UNI = {'jacket': (186, 160, 118), 'pants': {'pal': SAND, 'freq': 6.0}, 'boots': (120, 96, 66), 'gloves': (110, 92, 70),
            'infl': {'jacket': 0.012, 'pants': 0.02, 'boots': 0.014}, 'boot_top': 0.25}
SYN_UNI = {'jacket': (36, 36, 40), 'pants': (44, 44, 48), 'boots': (26, 26, 28), 'gloves': (24, 24, 26),
           'infl': {'jacket': 0.02, 'pants': 0.016, 'boots': 0.014}, 'boot_top': 0.24, 'beard': (40, 32, 26)}
TRIS = lambda d: int(os.environ.get("INF2_TRIS", d))


def _body(R, g, outfit, tris):
    return body.dress(body.build_body(R, g, TRIS(tris)), R, outfit)


def build(typ):
    R = rig.Rig()
    variants = {}
    ready = shoot = None
    kw = {}
    if typ in ('soldier', 'rocket', 'medic', 'engi', 'sniper'):
        bp = _body(R, 'm', UNIFORM_DESERT, 3000 if typ == 'soldier' else 2700)
        k = Kit(R, bp)
        P = [bp] + k.belt() if typ != 'engi' else [bp] + k.toolbelt()
        P += k.boots() + k.knees() + k.cargo(SAND[1])
        if typ == 'soldier':
            P += k.helmet() + k.vest() + k.armband('L')
            wp, wi = rifle(scope=True)
        elif typ == 'rocket':
            P += k.helmet(nvg=False) + k.vest(mags=2, radio=False) + k.armband('L')
            bpk, c = k.backpack((0.3, 0.36, 0.16), RANGER, 1.2)
            P += bpk + k.rockets(c)
            wp, wi = launcher()
            ready = {'anchor': (0.0, 0.08, -0.02), 'yaw': 8, 'pitch': -22, 'twist': -10}
            shoot = {'anchor': (0.0, 0.075, 0.0), 'yaw': 0, 'pitch': -3, 'twist': -20, 'kick_deg': 2.0}
        elif typ == 'medic':
            P += k.helmet(nvg=False, goggles=False) + k.vest(mags=2, radio=False, back=False) + k.medpack() + k.redcross_band('R') + k.armband('L')
            wp, wi = rifle(scope=False, long=False)
        elif typ == 'engi':
            P += k.helmet(nvg=False, goggles=False) + k.eyewear((70, 66, 54), (170, 190, 180)) + k.vest(mags=2, radio=True, back=False) + k.toolpack() + k.armband('L')
            wp, wi = shotgun()
        else:
            P += k.boonie() + k.vest(color=SAND[2], cls=VC, mags=2, radio=False) + k.patch('L') + k.armband('R')
            wp, wi = rifle(scope='long', long=True, supp=True, tan=True)
        variants[''] = P
    elif typ == 'hero':
        wi = None
        # poručík Horák: olivová polní uniforma, baret v barvě týmu s náhlavní soupravou, nosič plátů, nárameníky, pistole na stehně
        bp = _body(R, 'm', dict(OLIVE_UNI, hair=(52, 40, 30)), 2600)
        k = Kit(R, bp)
        wp, wi = rifle(scope=True)
        variants['pra'] = [bp] + k.beret() + k.vest(mags=3, radio=True) + k.shoulderboards() + k.belt(holster=True) + k.boots((56, 46, 38)) + k.knees() + k.armband('L') + weapon_to_rest(R, [geo.merge(wp, 'zbran')], wpn_cfg(wi['butt'], wi['fore']))
        # Jarmila „Duna“: žena, šátek v barvě týmu přes hlavu a obličej, brýle proti písku, pouštní plášť
        bp = _body(R, 'f', DUNE_UNI, 2600)
        k = Kit(R, bp)
        wp2, _ = rifle(scope=True, tan=True)
        variants['poust'] = [bp] + k.headwrap() + k.eyewear((60, 52, 40), glow=True) + k.cloak() + k.belt((110, 90, 64), (140, 112, 80)) + k.boots((120, 96, 66)) + weapon_to_rest(R, [geo.merge(wp2, 'zbran')], wpn_cfg(wi['butt'], wi['fore']))
        # šéf syndikátu: černá bunda, vesta v barvě týmu, kšiltovka, tmavé brýle, strniště, samopal s tlumičem
        bp = _body(R, 'm', SYN_UNI, 2600)
        k = Kit(R, bp)
        wp3, _ = smg()
        variants['syn'] = [bp] + k.cap() + k.shades() + k.vest(mags=2, radio=False, back=True) + k.belt((30, 30, 32), (40, 40, 44), holster=True) + k.boots((26, 26, 28)) + k.armband('L') + weapon_to_rest(R, [geo.merge(wp3, 'zbran')], wpn_cfg(wi['butt'], wi['fore']))
        return {'rig': R, 'wpn': wpn_cfg(wi['butt'], wi['fore']), 'variants': variants, 'muzzle': np.array(wi['muzzle'])}
    else:
        raise SystemExit('neznámý typ: ' + typ)
    wpn = wpn_cfg(wi['butt'], wi['fore'], ready, shoot, **kw)
    variants[''] += weapon_to_rest(R, [geo.merge(wp, 'zbran')], wpn)
    return {'rig': R, 'wpn': wpn, 'variants': variants, 'muzzle': np.array(wi['muzzle'])}
