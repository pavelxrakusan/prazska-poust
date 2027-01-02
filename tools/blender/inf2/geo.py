"""Geometrie pěchoty v4: díly jako pole numpy (vrcholy v metrech, glTF osy: y nahoru, předek +z, levá strana postavy +x).

Díl (Part) = vrcholy V (n,3), trojúhelníky F (m,3), barva plochy C (m,3) sRGB 0–255, třída plochy K (m,) 0 = vc, 1 = team, 2 = glow,
kosti J (n,4) a váhy W (n,4) (indexy do seznamu kloubů kostry), úhel vyhlazení normál (stupně; 180 = hladce).
Tvary staví bmesh (zaoblené kvádry se zkosením, válce, koule, lofty), aby siluety nebyly z ostrých kvádrů.
"""
import math
import numpy as np
import bmesh
from mathutils import Vector, Matrix

VC, TEAM, GLOW = 0, 1, 2


class Part:
    def __init__(self, V, F, color, cls=VC, smooth=40.0, name=''):
        self.V = np.asarray(V, dtype=np.float64).reshape(-1, 3)
        self.F = np.asarray(F, dtype=np.int64).reshape(-1, 3)
        c = np.asarray(color, dtype=np.float64)
        self.C = np.tile(c, (len(self.F), 1)) if c.ndim == 1 else c
        self.K = np.full(len(self.F), cls, dtype=np.int64) if np.ndim(cls) == 0 else np.asarray(cls)
        self.J = np.zeros((len(self.V), 4), dtype=np.int64)
        self.W = np.zeros((len(self.V), 4))
        self.smooth = smooth
        self.name = name
        self.ao_k = 1.0
        self.CV = None   # volitelné barvy po vrcholech (n,3), mají přednost před C

    def bone(self, j):
        self.J[:] = 0
        self.J[:, 0] = j
        self.W[:] = 0
        self.W[:, 0] = 1.0
        return self

    def xf(self, M):
        M = np.asarray(M, dtype=np.float64)
        self.V = (np.c_[self.V, np.ones(len(self.V))] @ M.T)[:, :3]
        if np.linalg.det(M[:3, :3]) < 0:
            self.F = self.F[:, ::-1].copy()
        return self


def merge(parts, name=''):
    parts = [p for p in parts if p is not None and len(p.F)]
    V, F, C, K, J, W = [], [], [], [], [], []
    off = 0
    for p in parts:
        V.append(p.V)
        F.append(p.F + off)
        C.append(p.C)
        K.append(p.K)
        J.append(p.J)
        W.append(p.W)
        off += len(p.V)
    q = Part(np.vstack(V), np.vstack(F), np.vstack(C), np.concatenate(K), parts[0].smooth, name)
    q.J = np.vstack(J)
    q.W = np.vstack(W)
    if any(p.CV is not None for p in parts):
        q.CV = np.vstack([p.CV if p.CV is not None else np.full((len(p.V), 3), np.nan) for p in parts])
    return q


def from_bm(bm, color, cls=VC, smooth=40.0, name=''):
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.index_update()
    V = np.array([v.co[:] for v in bm.verts], dtype=np.float64).reshape(-1, 3)
    F = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int64).reshape(-1, 3)
    bm.free()
    return Part(V, F, color, cls, smooth, name)


# ------------------------------------------------------------------ rámce
def frame(fwd, up):
    """4x4 rotace: lokální +z -> fwd, +y -> up (ortogonalizuje), +x = y × z."""
    z = np.asarray(fwd, dtype=np.float64)
    z = z / np.linalg.norm(z)
    y = np.asarray(up, dtype=np.float64)
    y = y - z * np.dot(y, z)
    y = y / np.linalg.norm(y)
    x = np.cross(y, z)
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2] = x, y, z
    return M


def T(p):
    M = np.eye(4)
    M[:3, 3] = p
    return M


def Rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.0]])


def Ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1.0]])


def Rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])


def S(x, y=None, z=None):
    M = np.eye(4)
    M[0, 0], M[1, 1], M[2, 2] = x, (x if y is None else y), (x if z is None else z)
    return M


# ------------------------------------------------------------------ tvary (v lokálních osách, střed v počátku)
def rbox(size, color, cls=VC, bevel=0.2, segs=1, taper=None, smooth=40.0, name='box'):
    """Zaoblený kvádr (size = x, y, z). bevel = podíl nejmenšího rozměru; taper = (sx, sz) zúžení horní stěny (+y)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        if taper and v.co.y > 0:
            v.co.x *= taper[0]
            v.co.z *= taper[1]
    if bevel > 0:
        w = bevel * min(size)
        bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=w, segments=segs, affect='EDGES', profile=0.5)
    return from_bm(bm, color, cls, smooth, name)


def cyl(r1, r2, h, color, cls=VC, seg=10, caps=True, smooth=40.0, name='cyl'):
    """Válec/kužel podél +z od z = -h/2 do h/2 (r1 dole, r2 nahoře)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=h)
    return from_bm(bm, color, cls, smooth, name)


def sphere(r, color, cls=VC, seg=12, rings=8, cut=None, smooth=180.0, name='sph'):
    """Koule (r = poloměry x, y, z); cut = spodní mez y (vrchlík), řez se uzavře."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    rr = r if np.ndim(r) else (r, r, r)
    for v in bm.verts:   # create_uvsphere má pól v ose z: prohodit na y
        x, y, z = v.co
        v.co = Vector((x * rr[0], z * rr[1], y * rr[2]))
    if cut is not None:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, cut, 0), plane_no=(0, 1, 0), clear_inner=True)
        edges = [e for e in res['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
        if edges:
            bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    return from_bm(bm, color, cls, smooth, name)


def loft(rings, color, cls=VC, closed=True, caps=True, smooth=40.0, name='loft'):
    """Plášť přes řezy (seznam polí (k,3) se stejným počtem bodů); closed = řezy jsou uzavřené smyčky."""
    bm = bmesh.new()
    vs = [[bm.verts.new(Vector(p)) for p in r] for r in rings]
    k = len(rings[0])
    for a, b in zip(vs[:-1], vs[1:]):
        for i in range(k if closed else k - 1):
            j = (i + 1) % k
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if caps and closed:
        bm.faces.new(vs[0][::-1])
        bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return from_bm(bm, color, cls, smooth, name)


def ring_pts(c, rx, rz, y, n=10, ph=0.0, rzb=None):
    """Elipsa v rovině xz ve výšce y (rzb = poloměr vzadu, jinak rz)."""
    out = []
    for i in range(n):
        a = ph + 2 * math.pi * i / n
        z = math.sin(a)
        out.append((c[0] + rx * math.cos(a), y, c[2] + z * (rz if z >= 0 or rzb is None else rzb)))
    return np.array(out)


def tube(pts, r, color, cls=VC, seg=6, smooth=60.0, name='tube', up=(0, 1, 0)):
    """Trubka podél lomené čáry (popruhy, hadice, kabely)."""
    pts = np.asarray(pts, dtype=np.float64)
    rings = []
    rr = r if np.ndim(r) else [r] * len(pts)
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        M = frame(d, up if abs(np.dot(d / np.linalg.norm(d), up)) < 0.95 else (1, 0, 0))
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            ring.append(p + M[:3, 0] * math.cos(a) * rr[i] + M[:3, 1] * math.sin(a) * rr[i])
        rings.append(np.array(ring))
    return loft(rings, color, cls, True, True, smooth, name)


def strap(pts, w, t, color, cls=VC, up=None, smooth=50.0, name='strap'):
    """Plochý pás (popruh) podél čáry: šířka w, tloušťka t; up = normála pásu v každém bodě (seznam) nebo None (kolmo k ose a y)."""
    pts = np.asarray(pts, dtype=np.float64)
    rings = []
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        d = d / np.linalg.norm(d)
        n = np.asarray(up[i] if up is not None else (0, 0, 1), dtype=np.float64)
        n = n - d * np.dot(n, d)
        n /= np.linalg.norm(n)
        s = np.cross(d, n)
        rings.append(np.array([p + s * w / 2 + n * t / 2, p - s * w / 2 + n * t / 2, p - s * w / 2 - n * t / 2, p + s * w / 2 - n * t / 2]))
    return loft(rings, color, cls, True, True, smooth, name)


# ------------------------------------------------------------------ šum pro maskování (deterministický)
def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 144665) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def vnoise(P, freq, seed=0):
    P = np.asarray(P) * freq
    out = np.zeros(len(P))
    for n, p in enumerate(P):
        i = np.floor(p).astype(np.int64)
        f = p - i
        u = f * f * (3 - 2 * f)
        acc = 0.0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (u[0] if dx else 1 - u[0]) * (u[1] if dy else 1 - u[1]) * (u[2] if dz else 1 - u[2])
                    acc += w * _hash(int(i[0] + dx), int(i[1] + dy), int(i[2] + dz), seed)
        out[n] = acc
    return out


def camo(P, pal, freq=7.0, seed=1, th=(0.5, 0.56, 0.64)):
    """Barva maskování po vrcholech: pal = [základ, skvrna1, skvrna2, tmavá]; dvě oktávy šumu, prahy s měkkým přechodem."""
    n1 = vnoise(P, freq, seed) * 0.7 + vnoise(P, freq * 2.3, seed + 7) * 0.3
    n2 = vnoise(P, freq * 1.3, seed + 3) * 0.7 + vnoise(P, freq * 2.9, seed + 11) * 0.3
    n1 = 0.5 + (n1 - n1.mean()) / max(n1.std(), 1e-6) * 0.15   # normovaný rozptyl: prahy th platí v jednotkách ~0,15 σ kolem 0,5
    n2 = 0.5 + (n2 - n2.mean()) / max(n2.std(), 1e-6) * 0.15
    pal = np.asarray(pal, dtype=np.float64)
    C = np.tile(pal[0], (len(P), 1))

    def mix(C, m, col):
        return C * (1 - m[:, None]) + col[None, :] * m[:, None]
    C = mix(C, np.clip((n1 - th[0]) / 0.03, 0, 1), pal[1])
    C = mix(C, np.clip((n2 - th[1]) / 0.03, 0, 1), pal[2])
    if len(pal) > 3:
        C = mix(C, np.clip((n1 * 0.5 + n2 * 0.5 - th[2]) / 0.05, 0, 1), pal[3])
    return C
