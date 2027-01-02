"""Čtení GLB bez Blenderu (numpy): JSON, binární buffer, accessory, transformace uzlů a kvaterniony (glTF: x, y, z, w)."""
import json, struct
import numpy as np

CT = {5120: (np.int8, 1), 5121: (np.uint8, 1), 5122: (np.int16, 2), 5123: (np.uint16, 2), 5125: (np.uint32, 4), 5126: (np.float32, 4)}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
NORM = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}


def read(path):
    d = open(path, 'rb').read()
    jl = struct.unpack('<I', d[12:16])[0]
    js = json.loads(d[20:20 + jl])
    o = 20 + jl
    bl = struct.unpack('<I', d[o:o + 4])[0]
    return js, d[o + 8:o + 8 + bl]


def acc(js, buf, i, norm=None):
    a = js['accessors'][i]
    bv = js['bufferViews'][a['bufferView']]
    dt, sz = CT[a['componentType']]
    n = NC[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    st = bv.get('byteStride', 0)
    if st and st != sz * n:
        raw = np.frombuffer(buf, dtype=np.uint8, count=st * (a['count'] - 1) + sz * n, offset=off)
        out = np.stack([np.frombuffer(raw[k * st:k * st + sz * n].tobytes(), dtype=dt) for k in range(a['count'])])
    else:
        out = np.frombuffer(buf, dtype=dt, count=a['count'] * n, offset=off).reshape(a['count'], n)
    out = out.astype(np.float64)
    if (a.get('normalized') if norm is None else norm) and a['componentType'] in NORM:
        out = np.maximum(out / NORM[a['componentType']], -1.0)
    return out


# ---------------------------------------------------------------- kvaterniony a matice
def qmat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def mat2q(m):
    m = np.asarray(m, dtype=np.float64)
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0:
        s = np.sqrt(tr + 1.0) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
    elif m[1, 1] > m[2, 2]:
        s = np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
    else:
        s = np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
    q = np.array(q)
    return q / np.linalg.norm(q)


def trs(t=(0, 0, 0), r=(0, 0, 0, 1), s=(1, 1, 1)):
    M = np.eye(4)
    M[:3, :3] = qmat(r) * np.asarray(s)[None, :]
    M[:3, 3] = t
    return M


def node_local(n):
    if 'matrix' in n:
        return np.array(n['matrix']).reshape(4, 4).T
    return trs(n.get('translation', (0, 0, 0)), n.get('rotation', (0, 0, 0, 1)), n.get('scale', (1, 1, 1)))


def parents(js):
    p = [-1] * len(js['nodes'])
    for i, n in enumerate(js['nodes']):
        for c in n.get('children', []):
            p[c] = i
    return p


def world(js, local=None):
    """Světové matice všech uzlů (local = volitelný seznam lokálních matic)."""
    P = parents(js)
    L = local if local is not None else [node_local(n) for n in js['nodes']]
    W = [None] * len(L)

    def w(i):
        if W[i] is None:
            W[i] = L[i] if P[i] < 0 else w(P[i]) @ L[i]
        return W[i]
    for i in range(len(L)):
        w(i)
    return W


def qslerp(a, b, t):
    d = float(np.dot(a, b))
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        q = a + (b - a) * t
    else:
        th = np.arccos(d)
        q = (np.sin((1 - t) * th) * a + np.sin(t * th) * b) / np.sin(th)
    return q / np.linalg.norm(q)


def sample(times, vals, t, path):
    """Lineární vzorkování stopy (rotace slerp)."""
    if t <= times[0]:
        return vals[0]
    if t >= times[-1]:
        return vals[-1]
    i = int(np.searchsorted(times, t) - 1)
    a = (t - times[i]) / max(times[i + 1] - times[i], 1e-9)
    if path == 'rotation':
        return qslerp(vals[i], vals[i + 1], a)
    return vals[i] + (vals[i + 1] - vals[i]) * a
