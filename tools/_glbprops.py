"""Pomocné funkce pro tools/fetch_props.py: čtení GLB (trojúhelníky s transformací uzlů), vzorkování palety colormap.png
do barev trojúhelníků, svaření vrcholů, decimace (quadric edge collapse) a zápis GLB s vertex colors. Jen standardní knihovna."""
import heapq
import json
import math
import struct
import zlib

CT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read_acc(js, bn, i):
    a = js["accessors"][i]
    bv = js["bufferViews"][a["bufferView"]]
    fmt, sz = CT[a["componentType"]]
    n = NC[a["type"]]
    stride = bv.get("byteStride") or sz * n
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    out = []
    for k in range(a["count"]):
        out.append(struct.unpack_from("<" + fmt * n, bn, off + k * stride))
    return out


def decode_png(b):
    """Dekódování PNG 8 bit RGB/RGBA bez prokládání. Vrací (w, h, bpp, bytes řádků bez filtru)."""
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, plte = 8, b"", b""
    while pos < len(b):
        ln, tp = struct.unpack(">I4s", b[pos:pos + 8])
        d = b[pos + 8:pos + 8 + ln]
        if tp == b"IHDR":
            w, h, bd, ct, _, _, il = struct.unpack(">IIBBBBB", d)
            assert bd == 8 and ct in (2, 3, 6) and il == 0, "nepodporovaný PNG"
        elif tp == b"PLTE":
            plte = d
        elif tp == b"IDAT":
            idat += d
        pos += 12 + ln
    bpp = {2: 3, 3: 1, 6: 4}[ct]
    raw = zlib.decompress(idat)
    st = w * bpp
    rows, prev = [], bytearray(st)
    for y in range(h):
        f = raw[y * (st + 1)]
        cur = bytearray(raw[y * (st + 1) + 1:(y + 1) * (st + 1)])
        for x in range(st):
            a = cur[x - bpp] if x >= bpp else 0
            up = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                cur[x] = (cur[x] + a) & 255
            elif f == 2:
                cur[x] = (cur[x] + up) & 255
            elif f == 3:
                cur[x] = (cur[x] + (a + up) // 2) & 255
            elif f == 4:
                p = a + up - c
                pa, pb, pc = abs(p - a), abs(p - up), abs(p - c)
                pr = a if pa <= pb and pa <= pc else (up if pb <= pc else c)
                cur[x] = (cur[x] + pr) & 255
        prev = cur
        rows.append(bytearray(b"".join(plte[v * 3:v * 3 + 3] for v in cur)) if ct == 3 else cur)
    return w, h, (3 if ct == 3 else bpp), rows


def sample(img, u, v):
    w, h, bpp, rows = img
    x = min(w - 1, max(0, int(u * w)))
    y = min(h - 1, max(0, int(v * h)))
    r = rows[y]
    return (r[x * bpp], r[x * bpp + 1], r[x * bpp + 2])


def lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def mat_mul(a, b):
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]


def node_mat(nd):
    if "matrix" in nd:
        m = nd["matrix"]
        return [m[c * 4 + r] for r in range(4) for c in range(4)]   # sloupcově -> řádkově
    t = nd.get("translation", [0, 0, 0])
    q = nd.get("rotation", [0, 0, 0, 1])
    s = nd.get("scale", [1, 1, 1])
    x, y, z, w = q
    r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [r[0][0] * s[0], r[0][1] * s[1], r[0][2] * s[2], t[0],
            r[1][0] * s[0], r[1][1] * s[1], r[1][2] * s[2], t[1],
            r[2][0] * s[0], r[2][1] * s[1], r[2][2] * s[2], t[2], 0, 0, 0, 1]


def xf(m, p):
    return (m[0] * p[0] + m[1] * p[1] + m[2] * p[2] + m[3], m[4] * p[0] + m[5] * p[1] + m[6] * p[2] + m[7], m[8] * p[0] + m[9] * p[1] + m[10] * p[2] + m[11])


def groups(js, bn, img):
    """Vrací {jméno uzlu nejvyšší úrovně: [(p0,p1,p2,(r,g,b) sRGB 0-255)]} ve světových souřadnicích; barva trojúhelníku z UV těžiště."""
    out = {}
    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    sc = js.get("scenes", [{}])[js.get("scene", 0)]
    roots = sc.get("nodes", list(range(len(js["nodes"]))))

    def walk(i, m, top):
        nd = js["nodes"][i]
        mm = mat_mul(m, node_mat(nd))
        name = top if top is not None else nd.get("name", "n%d" % i)
        if "mesh" in nd:
            for pr in js["meshes"][nd["mesh"]]["primitives"]:
                pos = read_acc(js, bn, pr["attributes"]["POSITION"])
                uv = read_acc(js, bn, pr["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in pr["attributes"] else None
                idx = [x[0] for x in read_acc(js, bn, pr["indices"])] if "indices" in pr else list(range(len(pos)))
                for k in range(0, len(idx) - 2, 3):
                    a, b, c = idx[k:k + 3]
                    if uv and img:
                        col = sample(img, (uv[a][0] + uv[b][0] + uv[c][0]) / 3, (uv[a][1] + uv[b][1] + uv[c][1]) / 3)
                    else:
                        col = (200, 200, 200)
                    out.setdefault(name, []).append((xf(mm, pos[a]), xf(mm, pos[b]), xf(mm, pos[c]), col))
        for c in nd.get("children", []):
            walk(c, mm, name)

    for r in roots:
        walk(r, ident, js["nodes"][r].get("name", "n%d" % r))
    return out


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def tri_n(p0, p1, p2):
    return cross(sub(p1, p0), sub(p2, p0))   # délka = 2 * plocha


def decimate(tris, target):
    """Quadric edge collapse. tris = [(p0,p1,p2,col)], vrací stejný tvar s <= target trojúhelníky. Barva zůstává u plochy."""
    vid, V = {}, []

    def gv(p):
        k = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
        if k not in vid:
            vid[k] = len(V)
            V.append(list(k))
        return vid[k]
    F = []
    for p0, p1, p2, c in tris:
        a, b, d = gv(p0), gv(p1), gv(p2)
        if a != b and b != d and a != d:
            F.append([a, b, d, c])
    alive = [True] * len(F)
    nal = len(F)
    if nal <= target:
        return tris
    Q = [[0.0] * 10 for _ in V]   # symetrická matice 4x4 jako 10 čísel

    def plane_q(n, p, w):
        ln = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
        if ln < 1e-12:
            return None
        a, b, c = n[0] / ln, n[1] / ln, n[2] / ln
        d = -(a * p[0] + b * p[1] + c * p[2])
        return [w * a * a, w * a * b, w * a * c, w * a * d, w * b * b, w * b * c, w * b * d, w * c * c, w * c * d, w * d * d]

    def addq(q, o):
        for i in range(10):
            q[i] += o[i]

    def evalq(q, p):
        x, y, z = p
        return (q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z + 2 * q[6] * y + q[7] * z * z + 2 * q[8] * z + q[9])
    vf = [set() for _ in V]
    edges = {}
    for fi, f in enumerate(F):
        n = tri_n(V[f[0]], V[f[1]], V[f[2]])
        area = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) / 2
        q = plane_q(n, V[f[0]], area)
        for v in f[:3]:
            vf[v].add(fi)
            if q:
                addq(Q[v], q)
        for i in range(3):
            e = tuple(sorted((f[i], f[(i + 1) % 3])))
            edges.setdefault(e, []).append(fi)
    for e, fl in edges.items():   # hranice: kolmá rovina přes hranu, velká váha
        if len(fl) == 1:
            f = F[fl[0]]
            n = tri_n(V[f[0]], V[f[1]], V[f[2]])
            ed = sub(V[e[1]], V[e[0]])
            bn_ = cross(ed, n)
            q = plane_q(bn_, V[e[0]], 1000.0 * math.sqrt(sum(x * x for x in ed)))
            if q:
                addq(Q[e[0]], q)
                addq(Q[e[1]], q)
    ver = [0] * len(V)
    heap = []

    def push(a, b):
        q = [Q[a][i] + Q[b][i] for i in range(10)]
        best = None
        for p in (V[a], V[b], [(V[a][i] + V[b][i]) / 2 for i in range(3)]):
            c = evalq(q, p)
            if best is None or c < best[0]:
                best = (c, p)
        heapq.heappush(heap, (best[0], a, b, ver[a], ver[b], best[1]))
    for (a, b) in edges:
        push(a, b)
    while nal > target and heap:
        c, a, b, va, vb, p = heapq.heappop(heap)
        if ver[a] != va or ver[b] != vb or not vf[a] or not vf[b]:
            continue
        # kontrola překlopení ploch kolem a, b po přesunu do p
        ok = True
        shared = vf[a] & vf[b]
        for v in (a, b):
            for fi in vf[v]:
                if fi in shared:
                    continue
                f = F[fi]
                ps = [V[f[i]] for i in range(3)]
                n0 = tri_n(*ps)
                ps2 = [p if f[i] in (a, b) else V[f[i]] for i in range(3)]
                n1 = tri_n(*ps2)
                l0 = math.sqrt(sum(x * x for x in n0))
                l1 = math.sqrt(sum(x * x for x in n1))
                if l1 < 1e-9 or sum(n0[i] * n1[i] for i in range(3)) / (l0 * l1 + 1e-12) < 0.2:
                    ok = False
                    break
            if not ok:
                break
        if not ok:
            continue
        for fi in list(shared):
            alive[fi] = False
            nal -= 1
            for v in F[fi][:3]:
                vf[v].discard(fi)
        for fi in list(vf[b]):
            f = F[fi]
            for i in range(3):
                if f[i] == b:
                    f[i] = a
            vf[a].add(fi)
        vf[b] = set()
        V[a] = list(p)
        addq(Q[a], Q[b])
        ver[a] += 1
        ver[b] += 1
        nb = set()
        for fi in vf[a]:
            for v in F[fi][:3]:
                if v != a:
                    nb.add(v)
        for v in nb:
            push(a, v)
    out = []
    for fi, f in enumerate(F):
        if alive[fi] and len({f[0], f[1], f[2]}) == 3:
            out.append((tuple(V[f[0]]), tuple(V[f[1]]), tuple(V[f[2]]), f[3]))
    return out


def write_glb(tris, color_fn, name):
    """Neindexovaná geometrie: POSITION + COLOR_0 (lineární float). color_fn(srgb255) -> (r,g,b) lineární."""
    pos, col = b"", b""
    lo, hi = [1e9] * 3, [-1e9] * 3
    for p0, p1, p2, c in tris:
        cc = color_fn(c)
        for p in (p0, p1, p2):
            pos += struct.pack("<3f", *p)
            col += struct.pack("<3f", *cc)
            for i in range(3):
                lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
    n = len(tris) * 3
    js = {"asset": {"version": "2.0", "generator": "tools/fetch_props.py"}, "scene": 0, "scenes": [{"nodes": [0]}],
          "nodes": [{"mesh": 0, "name": name}],
          "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "COLOR_0": 1}, "material": 0}]}],
          "materials": [{"name": "vertexcolor", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 1.0}, "doubleSided": True}],
          "accessors": [{"bufferView": 0, "componentType": 5126, "count": n, "type": "VEC3", "min": lo, "max": hi},
                        {"bufferView": 1, "componentType": 5126, "count": n, "type": "VEC3"}],
          "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos), "target": 34962},
                          {"buffer": 0, "byteOffset": len(pos), "byteLength": len(col), "target": 34962}],
          "buffers": [{"byteLength": len(pos) + len(col)}]}
    j = json.dumps(js, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    bn = pos + col
    total = 12 + 8 + len(j) + 8 + len(bn)
    return b"glTF" + struct.pack("<II", 2, total) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(bn), 0x004E4942) + bn
