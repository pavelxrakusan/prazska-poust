"""Pomůcky pro modely dominant: terén (DMR 5G z dlaždic L3), triangulace polygonů, čištění, normály, zjednodušení,
zápis GLB (glTF 2.0, bez textur, barvy ve vrcholech) a softwarový náhled (PIL)."""
import gzip
import json
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs, tilefmt  # noqa: E402
import numpy as np  # noqa: E402

TERRAIN_DIR = os.path.join(crs.ROOT, 'data', 'terrain')


# ------------------------------------------------------------------------------------------ terén

class Terrain:
    """Bilineární výška DMR 5G z dlaždic L3 (2 m), dlaždice se načítají líně."""

    def __init__(self, lod=3):
        self.lod = lod
        self.T = crs.tile_size(lod)
        self.step = crs.LODS[lod]['step']
        self.tiles = {}

    def _tile(self, tx, tz):
        k = (tx, tz)
        if k not in self.tiles:
            p = os.path.join(TERRAIN_DIR, crs.tile_name(self.lod, tx, tz))
            if not os.path.exists(p):
                self.tiles[k] = None
            else:
                with open(p, 'rb') as f:
                    vq, meta = tilefmt.decode_tile(f.read())
                self.tiles[k] = tilefmt.dequantize(vq, meta['offset'], meta['quant']).astype(np.float64)
        return self.tiles[k]

    def sample(self, x, z):
        x = np.atleast_1d(np.asarray(x, dtype=np.float64))
        z = np.atleast_1d(np.asarray(z, dtype=np.float64))
        out = np.full(x.shape, np.nan)
        tx = np.floor(x / self.T).astype(int)
        tz = np.floor(z / self.T).astype(int)
        for a, b in set(zip(tx.tolist(), tz.tolist())):
            g = self._tile(a, b)
            if g is None:
                continue
            m = (tx == a) & (tz == b)
            c = (x[m] - a * self.T) / self.step
            r = (z[m] - b * self.T) / self.step
            c0 = np.clip(np.floor(c).astype(int), 0, g.shape[1] - 2)
            r0 = np.clip(np.floor(r).astype(int), 0, g.shape[0] - 2)
            fc = c - c0
            fr = r - r0
            v = (g[r0, c0] * (1 - fc) * (1 - fr) + g[r0, c0 + 1] * fc * (1 - fr) +
                 g[r0 + 1, c0] * (1 - fc) * fr + g[r0 + 1, c0 + 1] * fc * fr)
            out[m] = v
        return out


# ------------------------------------------------------------------------------------------ polygony

def ring_area(r):
    x, z = r[:, 0], r[:, 1]
    return 0.5 * float(np.sum(x * np.roll(z, -1) - np.roll(x, -1) * z))


def pip(pts, ring):
    """Bod v polygonu (ray casting), vektorově pro pts (N,2)."""
    x, z = pts[:, 0][:, None], pts[:, 1][:, None]
    a = ring
    b = np.roll(ring, -1, axis=0)
    xa, za, xb, zb = a[:, 0][None], a[:, 1][None], b[:, 0][None], b[:, 1][None]
    cond = (za > z) != (zb > z)
    with np.errstate(divide='ignore', invalid='ignore'):
        xi = (xb - xa) * (z - za) / (zb - za) + xa
    return (np.sum(cond & (x < xi), axis=1) % 2) == 1


def in_poly(pts, outer, holes=()):
    m = pip(pts, outer)
    for h in holes:
        m &= ~pip(pts, h)
    return m


def densify(ring, step):
    out = []
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        d = float(np.hypot(*(b - a)))
        k = max(1, int(math.ceil(d / step)))
        for j in range(k):
            out.append(a + (b - a) * (j / k))
    return np.array(out)


def triangulate(outer, holes=(), extra=None, step=None):
    """Triangulace polygonu s dírami: Delaunay nad vrcholy (+ zhuštění hran, + body extra), ponechají se trojúhelníky
    s těžištěm uvnitř. Vrací (body (N,2), trojúhelníky (M,3))."""
    from scipy.spatial import Delaunay
    if step:
        outer = densify(outer, step)
        holes = [densify(h, step) for h in holes]
    pts = [outer] + list(holes)
    if extra is not None and len(extra):
        e = np.asarray(extra)
        e = e[in_poly(e, outer, holes)]
        pts.append(e)
    P = np.concatenate(pts)
    P, idx = np.unique(np.round(P, 3), axis=0, return_index=True)
    if len(P) < 3:
        return P, np.zeros((0, 3), int)
    try:
        tri = Delaunay(P)
    except Exception:  # noqa: BLE001  (degenerovaný polygon)
        return P, np.zeros((0, 3), int)
    T = tri.simplices
    c = P[T].mean(axis=1)
    keep = in_poly(c, outer, holes)
    return P, T[keep]


def min_rect(ring):
    """Orientovaný obdélník nejmenší plochy (podle hran konvexního obalu): (střed (2,), osa u (2,), a, b), a >= b."""
    from scipy.spatial import ConvexHull
    try:
        h = ring[ConvexHull(ring).vertices]
    except Exception:  # noqa: BLE001
        h = ring
    best = None
    for i in range(len(h)):
        e = h[(i + 1) % len(h)] - h[i]
        ln = np.hypot(*e)
        if ln < 1e-6:
            continue
        u = e / ln
        v = np.array([-u[1], u[0]])
        pu, pv = h @ u, h @ v
        area = (pu.max() - pu.min()) * (pv.max() - pv.min())
        if best is None or area < best[0]:
            c = u * (pu.max() + pu.min()) / 2 + v * (pv.max() + pv.min()) / 2
            best = (area, c, u, (pu.max() - pu.min()) / 2, (pv.max() - pv.min()) / 2)
    _, c, u, a, b = best
    if b > a:
        u = np.array([-u[1], u[0]])
        a, b = b, a
    return c, u, a, b


# ------------------------------------------------------------------------------------------ síť

def clean(tri, col, fid=None):
    """tri (N,3,3), col (N,3) u8, fid (N,) skupina (budova/část): odstraní degenerované trojúhelníky
    (plocha < 1 cm2) a duplicity. Vrací (tri, col, fid)."""
    if fid is None:
        fid = np.zeros(len(tri), np.int64)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    a = 0.5 * np.linalg.norm(n, axis=1)
    k = a > 1e-4
    tri, col, fid = tri[k], col[k], fid[k]
    R = np.round(tri, 2)
    # pořadí vrcholů nezávislé na začátku obíhání: seřadit 3 vrcholy lexikograficky
    k3 = R[:, :, 0] * 1e6 + R[:, :, 1] * 1e3 + R[:, :, 2]
    srt = np.argsort(k3, axis=1)
    key = np.take_along_axis(R, srt[:, :, None], axis=1).reshape(len(R), 9)
    _, first = np.unique(key, axis=0, return_index=True)
    first.sort()
    return tri[first], col[first], fid[first]


def face_normals(tri):
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.maximum(ln, 1e-12)


def simplify(tri, col, target):
    """Zjednoduší síť na ~target trojúhelníků (quadric, fast_simplification) jako celek (svařené vrcholy po 1 cm),
    barva nového trojúhelníku = barva nejbližšího původního (těžiště + normála). tri (N,3,3), col (N,3)."""
    if len(tri) <= target:
        return tri, col
    import fast_simplification
    from scipy.spatial import cKDTree
    V, inv = np.unique(np.round(tri.reshape(-1, 3), 2), axis=0, return_inverse=True)
    F = inv.reshape(-1, 3)
    try:
        V2, F2 = fast_simplification.simplify(V.astype(np.float32), F.astype(np.int64),
                                              target_reduction=1 - target / len(F))
    except Exception:  # noqa: BLE001
        return tri, col
    if not len(F2):
        return tri, col
    t2 = np.asarray(V2, np.float64)[np.asarray(F2)]
    t2 = t2[0.5 * np.linalg.norm(np.cross(t2[:, 1] - t2[:, 0], t2[:, 2] - t2[:, 0]), axis=1) > 1e-4]
    # barva: nejbližší původní trojúhelník v prostoru (těžiště, normála x 3 m)
    k0 = np.concatenate([tri.mean(1), face_normals(tri) * 3.0], 1)
    k2 = np.concatenate([t2.mean(1), face_normals(t2) * 3.0], 1)
    _, nn = cKDTree(k0).query(k2)
    return t2, col[nn]


def _mode_color(c):
    if not len(c):
        return None
    u, k = np.unique(c, axis=0, return_counts=True)
    return u[np.argmax(k)]


def box_of(t, c):
    """Blok budovy pro vzdálený LOD: orientovaný obdélník půdorysu, výška = 90. percentil vrcholů, 10 trojúhelníků
    (4 stěny + střecha, bez dna). Barvy: nejčastější barva stěn a střech budovy."""
    P = t.reshape(-1, 3)
    cen, u, a, b = min_rect(P[:, [0, 2]])
    v = np.array([-u[1], u[0]])
    ring = np.array([cen - u * a - v * b, cen + u * a - v * b, cen + u * a + v * b, cen - u * a + v * b])
    x, z = ring[:, 0], ring[:, 1]
    if 0.5 * np.sum(x * np.roll(z, -1) - np.roll(x, -1) * z) < 0:
        ring = ring[::-1]
    y0 = P[:, 1].min()
    y1 = max(np.percentile(P[:, 1], 90), y0 + 1.0)
    n = face_normals(t)
    wall = _mode_color(c[np.abs(n[:, 1]) < 0.35])
    roof = _mode_color(c[n[:, 1] >= 0.35])
    wall = wall if wall is not None else c[0]
    roof = roof if roof is not None else wall
    out = []
    for k in range(4):
        p0, p1 = ring[k], ring[(k + 1) % 4]
        A = [p0[0], y0, p0[1]]
        B = [p1[0], y0, p1[1]]
        C = [p1[0], y1, p1[1]]
        D = [p0[0], y1, p0[1]]
        out += [[A, C, B], [A, D, C]]
    R = [[q[0], y1, q[1]] for q in ring]
    out += [[R[0], R[2], R[1]], [R[0], R[3], R[2]]]
    T = np.array(out, dtype=np.float64)
    # střecha nahoru
    nr = face_normals(T[8:])
    if nr[0, 1] < 0:
        T[8:] = T[8:, ::-1]
    C = np.array([wall] * 8 + [roof] * 2, dtype=np.uint8)
    return T, C


def fill_ratio(t, res=1.0):
    """Podíl plochy půdorysu budovy (sjednocení průmětů trojúhelníků) a jejího orientovaného obdélníku."""
    from PIL import Image, ImageDraw
    xz = t[:, :, [0, 2]]
    lo = xz.reshape(-1, 2).min(0) - 1
    hi = xz.reshape(-1, 2).max(0) + 1
    W, Hh = int((hi[0] - lo[0]) / res) + 1, int((hi[1] - lo[1]) / res) + 1
    img = Image.new('1', (W, Hh), 0)
    dr = ImageDraw.Draw(img)
    for q in (xz - lo) / res:
        dr.polygon([tuple(p) for p in q], fill=1)
    area = np.asarray(img, dtype=bool).sum() * res * res
    _c, _u, a, b = min_rect(xz.reshape(-1, 2))
    return float(area / max(4 * a * b, 1e-6))


def simplify_closed(tri, col, target):
    """Zjednodušení s pevnými okraji (pyfqmr, preserve_border): nedělá díry v nesvařené síti, ale nemusí dosáhnout
    cíle. Barva jako u simplify(). Bez pyfqmr vrací vstup."""
    try:
        import pyfqmr
    except ImportError:
        return tri, col
    from scipy.spatial import cKDTree
    V, inv = np.unique(np.round(tri.reshape(-1, 3), 2), axis=0, return_inverse=True)
    F = inv.reshape(-1, 3)
    s = pyfqmr.Simplify()
    s.setMesh(V.astype(np.float64), F.astype(np.int32))
    s.simplify_mesh(target_count=int(target), aggressiveness=7, preserve_border=True, verbose=False)
    v2, f2, _n2 = s.getMesh()
    if not len(f2):
        return tri, col
    t2 = np.asarray(v2, np.float64)[np.asarray(f2)]
    t2 = t2[0.5 * np.linalg.norm(np.cross(t2[:, 1] - t2[:, 0], t2[:, 2] - t2[:, 0]), axis=1) > 1e-4]
    k0 = np.concatenate([tri.mean(1), face_normals(tri) * 3.0], 1)
    k2 = np.concatenate([t2.mean(1), face_normals(t2) * 3.0], 1)
    _, nn = cKDTree(k0).query(k2)
    return t2, col[nn]


def lod_blocks(tri, col, fid, ratio, min_keep=12):
    """Vzdálený LOD: nejvyšší budovy si nechají tvar (dokud se vejdou do rozpočtu ratio * N, nejvyšší případně
    zjednodušená), ostatní se nahradí bloky (box_of), když jejich půdorys vyplňuje obdélník aspoň ze 70 %, jinak
    (dvory, tvar L) zjednodušení s pevnými okraji. Drží siluetu věží a nedělá díry (síť IPR není uzavřená,
    kvadrikové zjednodušení celku trhá malé domy). Cíl ratio je orientační. Vrací (tri, col)."""
    budget = max(min_keep, int(round(len(tri) * ratio)))
    groups = [np.flatnonzero(fid == g) for g in np.unique(fid)]
    groups.sort(key=lambda ix: -tri[ix][:, :, 1].max())
    cost = [min(10, len(ix)) for ix in groups]
    keep_cost = sum(cost)
    ot, oc = [], []
    for k, ix in enumerate(groups):
        t, c = tri[ix], col[ix]
        rest = keep_cost - cost[k]
        if len(t) <= 10:
            ot.append(t)
            oc.append(c)
            continue
        if rest + len(t) <= budget:
            ot.append(t)
            oc.append(c)
            keep_cost = rest + len(t)
            continue
        if k == 0 and budget - rest >= min_keep:
            t2, c2 = simplify(t, c, budget - rest)
            ot.append(t2)
            oc.append(c2)
            keep_cost = rest + len(t2)
            continue
        if fill_ratio(t) >= 0.7:
            t2, c2 = box_of(t, c)
        else:
            t2, c2 = simplify_closed(t, c, max(min_keep, len(t) * ratio))
        ot.append(t2)
        oc.append(c2)
    return np.concatenate(ot), np.concatenate(oc)


def simplify_groups(tri, col, fid, ratio, min_keep=12):
    """Zjednodušení po budovách (skupinách fid): každá na max(min_keep, ratio * n) trojúhelníků. Tvar jednotlivých
    budov drží lépe než zjednodušení celku (síť IPR není uzavřená mezi budovami). Vrací (tri, col, fid)."""
    if ratio >= 1:
        return tri, col, fid
    ot, oc, of = [], [], []
    for g in np.unique(fid):
        m = fid == g
        t, c = tri[m], col[m]
        want = max(min_keep, int(round(len(t) * ratio)))
        if len(t) > want:
            t, c = simplify(t, c, want)
        ot.append(t)
        oc.append(c)
        of.append(np.full(len(t), g))
    return np.concatenate(ot), np.concatenate(oc), np.concatenate(of)


def indexed(tri, col, crease_deg=35.0):
    """Trojúhelníky -> indexovaná síť s normálami podle úhlu zlomu (hladké kopule, ostré hrany zdí).
    Vrací (pos (V,3) f32, nrm (V,3) f32, col (V,4) u8, idx (3N,) u32)."""
    fn = face_normals(tri)
    P = tri.reshape(-1, 3)
    corner_face = np.repeat(np.arange(len(tri)), 3)
    _, pid = np.unique(np.round(P, 3), axis=0, return_inverse=True)
    pid = pid.reshape(-1)
    order = np.argsort(pid, kind='stable')
    cut = np.flatnonzero(np.diff(pid[order])) + 1
    cosl = math.cos(math.radians(crease_deg))
    nrm = np.zeros_like(P)
    for grp in np.split(order, cut):
        fns = fn[corner_face[grp]]
        if len(grp) == 1:
            nrm[grp] = fns
            continue
        dots = fns @ fns.T
        acc = (dots >= cosl).astype(np.float64) @ fns
        ln = np.linalg.norm(acc, axis=1, keepdims=True)
        nrm[grp] = np.where(ln > 1e-9, acc / np.maximum(ln, 1e-12), fns)
    C = np.repeat(col, 3, axis=0)
    key = np.concatenate([np.round(P, 3), np.round(nrm, 2), C.astype(np.float64)], axis=1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    pos = P[first].astype(np.float32)
    nn = nrm[first].astype(np.float32)
    if C.shape[1] == 4:      # col (N,4): čtvrtý kanál = alfa (lesk, viz landmarks_look)
        cc = C[first].astype(np.uint8)
    else:
        cc = np.concatenate([C[first], np.full((len(first), 1), 255)], axis=1).astype(np.uint8)
    return pos, nn, cc, inv.reshape(-1).astype(np.uint32)


# ------------------------------------------------------------------------------------------ GLB

def write_glb(path, meshes, extras=None):
    """meshes: seznam (jméno, pos, nrm, col u8 RGBA, idx). Každá síť = jeden uzel (lod0, lod1). Vrací bajty."""
    bin_parts = []
    views, accs, gl_meshes, nodes = [], [], [], []
    off = 0

    def add(arr, target):
        nonlocal off
        b = arr.tobytes()
        pad = (-len(b)) % 4
        views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(b), 'target': target})
        bin_parts.append(b + b'\0' * pad)
        off += len(b) + pad
        return len(views) - 1

    mat = {'name': 'dominanta', 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0.0,
                                                          'roughnessFactor': 0.9}, 'doubleSided': False}
    for name, pos, nrm, col, idx in meshes:
        vp = add(pos.astype('<f4'), 34962)
        accs.append({'bufferView': vp, 'componentType': 5126, 'count': len(pos), 'type': 'VEC3',
                     'min': pos.min(0).tolist(), 'max': pos.max(0).tolist()})
        ap = len(accs) - 1
        vn = add(nrm.astype('<f4'), 34962)
        accs.append({'bufferView': vn, 'componentType': 5126, 'count': len(nrm), 'type': 'VEC3'})
        an = len(accs) - 1
        vc = add(col.astype(np.uint8), 34962)
        accs.append({'bufferView': vc, 'componentType': 5121, 'normalized': True, 'count': len(col), 'type': 'VEC4'})
        ac = len(accs) - 1
        if len(pos) < 65536:
            vi = add(idx.astype('<u2'), 34963)
            accs.append({'bufferView': vi, 'componentType': 5123, 'count': len(idx), 'type': 'SCALAR'})
        else:
            vi = add(idx.astype('<u4'), 34963)
            accs.append({'bufferView': vi, 'componentType': 5125, 'count': len(idx), 'type': 'SCALAR'})
        ai = len(accs) - 1
        gl_meshes.append({'name': name, 'primitives': [{'attributes': {'POSITION': ap, 'NORMAL': an, 'COLOR_0': ac},
                                                        'indices': ai, 'material': 0}]})
        nodes.append({'name': name, 'mesh': len(gl_meshes) - 1})
    binb = b''.join(bin_parts)
    gl = {'asset': {'version': '2.0', 'generator': 'prazska-poust pipeline/build/landmarks.py'},
          'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': gl_meshes,
          'materials': [mat], 'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(binb)}]}
    if extras:
        gl['asset']['extras'] = extras
    js = json.dumps(gl, ensure_ascii=False, separators=(',', ':')).encode('utf8')
    js += b' ' * ((-len(js)) % 4)
    total = 12 + 8 + len(js) + 8 + len(binb)
    out = struct.pack('<4sII', b'glTF', 2, total) + struct.pack('<I4s', len(js), b'JSON') + js + \
        struct.pack('<I4s', len(binb), b'BIN\0') + binb
    with open(path, 'wb') as f:
        f.write(out)
    return out


def read_glb(path):
    """Minimální čtečka (pro testy): {jméno uzlu: (pos (V,3), idx (3N,), col (V,4))}, json.
    Umí i formát C (tools/blender/dominanty/pack_lm.py): gzip, KHR_mesh_quantization (POSITION i16 / NORMAL i8
    normalizované, prokládání byteStride, translation + scale uzlu). pos je pak f64 po dekvantizaci."""
    import gzip
    with open(path, 'rb') as f:
        b = f.read()
    if b[:2] == b'\x1f\x8b':
        b = gzip.decompress(b)
    magic, ver, total = struct.unpack('<4sII', b[:12])
    assert magic == b'glTF' and ver == 2 and total == len(b)
    jl, jt = struct.unpack('<I4s', b[12:20])
    gl = json.loads(b[20:20 + jl])
    bl, bt = struct.unpack('<I4s', b[20 + jl:28 + jl])
    binb = b[28 + jl:28 + jl + bl]
    ct = {5126: '<f4', 5121: 'u1', 5123: '<u2', 5125: '<u4', 5120: 'i1', 5122: '<i2'}
    nc = {'VEC3': 3, 'VEC4': 4, 'SCALAR': 1}

    def acc(i, dequant=True):
        a = gl['accessors'][i]
        v = gl['bufferViews'][a['bufferView']]
        dt = np.dtype(ct[a['componentType']])
        n = nc[a['type']]
        st = v.get('byteStride') or n * dt.itemsize
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        if st == n * dt.itemsize:
            arr = np.frombuffer(binb, dtype=dt, count=a['count'] * n, offset=off)
        else:
            raw = np.frombuffer(binb, dtype=np.uint8, count=(a['count'] - 1) * st + n * dt.itemsize, offset=off)
            arr = np.lib.stride_tricks.as_strided(raw, shape=(a['count'], n * dt.itemsize), strides=(st, 1)).copy().view(dt)
        arr = arr.reshape(a['count'], n) if n > 1 else arr.reshape(-1)
        if dequant and a.get('normalized') and a['componentType'] in (5120, 5122):
            arr = np.maximum(arr.astype(np.float64) / (127.0 if a['componentType'] == 5120 else 32767.0), -1.0)
        return arr
    out = {}
    for nd in gl['nodes']:
        pr = gl['meshes'][nd['mesh']]['primitives'][0]
        pos = acc(pr['attributes']['POSITION'])
        if 'scale' in nd or 'translation' in nd:
            pos = pos.astype(np.float64) * np.array(nd.get('scale', [1, 1, 1])) + np.array(nd.get('translation', [0, 0, 0]))
        out[nd['name']] = (pos, acc(pr['indices']), acc(pr['attributes']['COLOR_0']))
    return out, gl


# ------------------------------------------------------------------------------------------ náhled

def render(tri, col, size=(640, 480), elev=45.0, azim=-35.0, bg=(236, 240, 244), title=None):
    """Softwarový náhled (PIL): ortografický pohled z výšky elev°, azimut azim°, malířův algoritmus, Lambert.
    tri (N,3,3) (x, výška, z), col (N,3). Vrací PIL.Image."""
    from PIL import Image, ImageDraw
    img = Image.new('RGB', size, bg)
    if not len(tri):
        return img
    a = math.radians(azim)
    e = math.radians(elev)
    # kamera: otočení kolem svislé osy, pak sklon
    P = tri.reshape(-1, 3) - tri.reshape(-1, 3).mean(0)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    xr = x * math.cos(a) - z * math.sin(a)
    zr = x * math.sin(a) + z * math.cos(a)
    sx = xr
    sy = -(y * math.cos(e) - zr * math.sin(e))
    depth = y * math.sin(e) + zr * math.cos(e)
    S = np.stack([sx, sy], 1).reshape(-1, 3, 2)
    D = depth.reshape(-1, 3).mean(1)
    lo, hi = S.reshape(-1, 2).min(0), S.reshape(-1, 2).max(0)
    W, H_ = size[0] - 40, size[1] - (60 if title else 40)
    sc = min(W / max(hi[0] - lo[0], 1e-6), H_ / max(hi[1] - lo[1], 1e-6))
    S = (S - lo) * sc + np.array([20 + (W - (hi[0] - lo[0]) * sc) / 2, (40 if title else 20) + (H_ - (hi[1] - lo[1]) * sc) / 2])
    n = face_normals(tri)
    L = np.array([-0.45, 0.8, -0.35])
    L /= np.linalg.norm(L)
    lam = np.abs(n @ L) * 0.65 + 0.35
    order = np.argsort(D)
    dr = ImageDraw.Draw(img)
    for i in order:
        c = tuple(int(min(255, v * lam[i])) for v in col[i])
        dr.polygon([tuple(p) for p in S[i]], fill=c, outline=c)
    if title:
        import unicodedata   # výchozí písmo PIL nemá českou diakritiku
        t = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode('ascii')
        dr.text((10, 8), t, fill=(20, 20, 20))
    return img
