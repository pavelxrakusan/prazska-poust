"""Export vlastních modelů dominant (headless bpy). Návod: README.md v této složce.

    .cache/bpyenv/bin/python tools/blender/dominanty/export_lm.py tyn [id …] [--preview] [--compare] [--no-blend]
                                                                  [--samples 24] [--res 1280x720]

Pro každé id: importuje tools/blender/dominanty/<id>.py, postaví lod0 a lod1 (kit.Geo), složí scénu v Blenderu
(kolekce <id> = lod0 po pojmenovaných dílech, skrytá <id>_lod1 a <id>_orig = dnešní model z data/landmarks/<id>.glb,
slunce, kamera, zem) a uloží tools/blender/dominanty/<id>.blend (necommituje se). Z objektů scény upeče GLB přesně ve
formátu data/landmarks/README.md (uzly lod0/lod1, POSITION f32, NORMAL f32, COLOR_0 u8 RGBA = sRGB × AO, A = 255 − lesk,
indexy u16/u32, lokální souřadnice k origin z manifestu) do .cache/lm_out/<id>.glb a připraví .cache/lm_out/manifest.json
(kopie data/landmarks/manifest.json s aktualizovaným záznamem). Do data/ NIC nezapisuje – to je až po schválení
(tools/blender/dominanty/README.md, „Schválení“).

--preview: náhledy z Blenderu (Cycles) do docs/marketing/dominanty/<id>_blender_<pohled>.png (pohledy VIEWS z <id>.py).
--compare: srovnání s fotkami z .cache/ref/dominanty/<id>/*.jpg (pohledy REFS z <id>.py) -> <id>_srovnani_<foto>.jpg.
"""
import hashlib
import importlib
import json
import math
import os
import struct
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import kit  # noqa: E402

LM_DIR = os.path.join(ROOT, 'data', 'landmarks')
OUT = os.environ.get('LM_OUT') or os.path.join(ROOT, '.cache', 'lm_out')
PREV = os.path.join(ROOT, 'docs', 'marketing', 'dominanty')
REF = os.path.join(ROOT, '.cache', 'ref', 'dominanty')
CREASE = 35.0
AO_DIST = 9.0
AO_RAYS = 16
AO_SKIP = 0.6


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


# ------------------------------------------------------------------------------------------------ manifest a starý model
def manifest():
    return json.load(open(os.path.join(LM_DIR, 'manifest.json'), encoding='utf8'))


def entry(man, lid):
    for e in man['landmarks']:
        if e['id'] == lid:
            return e
    dp = os.path.join(HERE, 'data', lid + '.json')   # nová dominanta mimo manifest: záznam z fp_<skupina>.py
    if os.path.exists(dp):
        me = json.load(open(dp, encoding='utf8')).get('manifest_entry')
        if me:
            return me
    raise SystemExit('dominanta %s není v data/landmarks/manifest.json' % lid)


def read_glb(path):
    """{uzel: (pos (V,3), idx (3N,), col (V,4) u8, nrm (V,3))}, json. Stejný formát čte pipeline i hra.
    Zabalený model z data/landmarks (<id>.glbz, pack_lm.py) čte pack_lm.read_any."""
    if path.endswith('.glbz'):
        import pack_lm
        nodes, gl = pack_lm.read_any(path)
        return {k: (v['pos'], v['idx'], v['col'], v['nrm']) for k, v in nodes.items()}, gl
    b = open(path, 'rb').read()
    jl = struct.unpack('<I', b[12:16])[0]
    gl = json.loads(b[20:20 + jl])
    binb = b[28 + jl:]
    ct = {5126: '<f4', 5121: 'u1', 5123: '<u2', 5125: '<u4'}
    nc = {'VEC3': 3, 'VEC4': 4, 'SCALAR': 1}

    def acc(i):
        a = gl['accessors'][i]
        v = gl['bufferViews'][a['bufferView']]
        arr = np.frombuffer(binb, dtype=ct[a['componentType']], count=a['count'] * nc[a['type']],
                            offset=v.get('byteOffset', 0) + a.get('byteOffset', 0))
        return arr.reshape(a['count'], nc[a['type']]) if nc[a['type']] > 1 else arr
    out = {}
    for nd in gl['nodes']:
        pr = gl['meshes'][nd['mesh']]['primitives'][0]
        A = pr['attributes']
        out[nd['name']] = (acc(A['POSITION']).astype(np.float64), acc(pr['indices']).astype(np.int64), acc(A['COLOR_0']),
                           acc(A['NORMAL']).astype(np.float64))
    return out, gl


def orig_glb(lid):
    """Původní model (záloha .cache/landmarks_orig/<id>.glb má přednost před data/landmarks)."""
    for p in (os.path.join(ROOT, '.cache', 'landmarks_orig', lid + '.glb'), os.path.join(LM_DIR, lid + '.glb'),
              os.path.join(LM_DIR, lid + '.glbz')):
        if os.path.exists(p):
            return p
    return None


# ------------------------------------------------------------------------------------------------ geometrie -> trojúhelníky
def geo_tris(G):
    """Trojúhelníky z kit.Geo bez Blenderu (fan pro konvexní, ear clipping pro konkávní mnohoúhelníky).
    Vrací (tri (N,3,3), mat [klíč…], shade (N,), part [jméno…])."""
    T, M, S, P = [], [], [], []
    for pname, polys in G.parts.items():
        for pts, (key, f) in polys:
            for t in triangulate(pts):
                T.append(t)
                M.append(key)
                S.append(f)
                P.append(pname)
    return np.array(T, dtype=np.float64).reshape(-1, 3, 3), M, np.array(S), P


def triangulate(pts):
    pts = np.asarray(pts, float)
    n = len(pts)
    if n == 3:
        return [pts]
    nrm = np.zeros(3)
    for i in range(n):
        nrm += np.cross(pts[i], pts[(i + 1) % n])
    ln = np.linalg.norm(nrm)
    if ln < 1e-12:
        return []
    nrm /= ln
    # průmět do roviny
    t = np.array([1.0, 0, 0]) if abs(nrm[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(nrm, t)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(nrm, e1)
    q = np.stack([pts @ e1, pts @ e2], 1)      # CCW při pohledu proti normále
    if kit.area2(q) < 0:
        q = q[::-1]
        order = list(range(n))[::-1]
    else:
        order = list(range(n))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    convex = all(cross(q[i - 1], q[i], q[(i + 1) % n]) >= -1e-9 for i in range(n))
    if convex:
        return [pts[[0, i, i + 1]] for i in range(1, n - 1)]
    idx = list(range(n))
    out = []
    guard = 0
    while len(idx) > 3 and guard < 10 * n:
        guard += 1
        m = len(idx)
        cut = False
        for k in range(m):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % m]
            a, b, c = q[i0], q[i1], q[i2]
            if cross(a, b, c) <= 1e-10:
                continue
            ok = True
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                p = q[j]
                if cross(a, b, p) >= -1e-10 and cross(b, c, p) >= -1e-10 and cross(c, a, p) >= -1e-10:
                    ok = False
                    break
            if ok:
                out.append(pts[[order[i0], order[i1], order[i2]]])
                idx.pop(k)
                cut = True
                break
        if not cut:
            break
    if len(idx) == 3:
        out.append(pts[[order[idx[0]], order[idx[1]], order[idx[2]]]])
    return out


def face_normals(tri):
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.maximum(ln, 1e-12)


def drop_degenerate(tri, *arrs):
    a = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    k = a > 1e-6
    return (tri[k],) + tuple(np.asarray(x)[k] if not isinstance(x, list) else [v for v, kk in zip(x, k) if kk] for x in arrs)


def indexed(tri, col, crease_deg=CREASE):
    """Trojúhelníky -> indexovaná síť s normálami podle úhlu zlomu (jako pipeline/build/landmarks_geom.indexed).
    crease_deg = číslo, nebo pole úhlů po trojúhelnících (hladké sochy, SMOOTH v <id>.py)."""
    fn = face_normals(tri)
    P = tri.reshape(-1, 3)
    corner_face = np.repeat(np.arange(len(tri)), 3)
    _, pid = np.unique(np.round(P, 3), axis=0, return_inverse=True)
    pid = pid.reshape(-1)
    order = np.argsort(pid, kind='stable')
    cut = np.flatnonzero(np.diff(pid[order])) + 1
    cosl = np.cos(np.radians(np.broadcast_to(np.asarray(crease_deg, float), (len(tri),))))
    nrm = np.zeros_like(P)
    for grp in np.split(order, cut):
        fns = fn[corner_face[grp]]
        if len(grp) == 1:
            nrm[grp] = fns
            continue
        dots = fns @ fns.T
        acc = (dots >= cosl[corner_face[grp]][:, None]).astype(np.float64) @ fns
        ln = np.linalg.norm(acc, axis=1, keepdims=True)
        nrm[grp] = np.where(ln > 1e-9, acc / np.maximum(ln, 1e-12), fns)
    C = np.repeat(col, 3, axis=0)
    key = np.concatenate([np.round(P, 3), np.round(nrm, 2), C.astype(np.float64)], axis=1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return P[first].astype(np.float32), nrm[first].astype(np.float32), C[first], inv.reshape(-1).astype(np.uint32)


# ------------------------------------------------------------------------------------------------ zapečení barev
def hemi_dirs(n):
    out = []
    for i in range(n):
        ct = 1 - (i + 0.5) / n * (1 - math.cos(math.radians(80)))
        st = math.sqrt(max(0.0, 1 - ct * ct))
        ph = i * 2.399963
        out.append((st * math.cos(ph), st * math.sin(ph), ct))
    return np.array(out)


def bake(pos, nrm, base, keys, tri_all, ground_y):
    """RGB = barva × AO (paprsky do polokoule nad normálou, zem a celý model) × šum zvětrání × špína u země."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    verts = [Vector(v) for v in tri_all.reshape(-1, 3)]
    faces = [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(tri_all))]
    lo, hi = tri_all.reshape(-1, 3).min(0) - 60, tri_all.reshape(-1, 3).max(0) + 60
    b = len(verts)
    verts += [Vector((lo[0], ground_y, lo[2])), Vector((hi[0], ground_y, lo[2])), Vector((hi[0], ground_y, hi[2])),
              Vector((lo[0], ground_y, hi[2]))]
    faces += [(b, b + 3, b + 2), (b, b + 2, b + 1)]
    bvh = BVHTree.FromPolygons(verts, faces, all_triangles=True, epsilon=0.0)
    H = hemi_dirs(AO_RAYS)
    ao = np.ones(len(pos))
    t0 = time.time()
    for i in range(len(pos)):
        if keys[i] in kit.NO_AO:
            continue
        n = nrm[i].astype(float)
        t = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
        e1 = np.cross(n, t)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(n, e1)
        D = H[:, 0:1] * e1 + H[:, 1:2] * e2 + H[:, 2:3] * n
        p0 = pos[i].astype(float) + n * 0.03
        occ = 0.0
        for d in D:   # paprsek začíná AO_SKIP od povrchu: ostění oken a drobné lišty nedělají skvrny přes velké trojúhelníky
            hit = bvh.ray_cast(Vector(p0 + d * AO_SKIP), Vector(d), AO_DIST - AO_SKIP)
            if hit[0] is not None:
                occ += 1.0 - 0.55 * (hit[3] + AO_SKIP) / AO_DIST
        ao[i] = 1.0 - occ / len(D)
    p = pos.astype(float)
    noise = (np.sin(p[:, 0] * 0.41 + 1.3) * np.sin(p[:, 2] * 0.37 + 0.2) * 0.5 + np.sin(p[:, 1] * 0.23 + p[:, 0] * 0.11) * 0.5)
    wall = np.abs(nrm[:, 1]) < 0.5
    grime = np.where(wall, 0.86 + 0.14 * np.clip((p[:, 1] - ground_y) / 7.0, 0, 1), 1.0)
    stone = np.array([k not in kit.NO_AO and k not in ('zlato',) for k in keys])
    f = (0.45 + 0.55 * ao) * np.where(stone, 1.0 + 0.045 * noise, 1.0) * grime
    rgb = np.clip(base[:, :3].astype(float) * f[:, None], 0, 255)
    print('    AO: %d vrcholů za %.0f s, průměr %.2f' % (len(pos), time.time() - t0, ao.mean()), flush=True)
    return np.round(rgb).astype(np.uint8)


def lod_mesh(G, ground_y, smooth=None):
    tri, M, S, P = geo_tris(G)
    tri, M, S, P = drop_degenerate(tri, M, S, P)
    crease = np.array([smooth.get(p, CREASE) for p in P]) if smooth else CREASE
    rgb = np.array([kit.MATS[k][0] for k in M], float) * S[:, None]
    gloss = np.array([kit.MATS[k][1] for k in M], float)
    mid = np.array([sorted(kit.MATS).index(k) for k in M], float)
    col = np.concatenate([np.clip(np.round(rgb), 0, 255), np.round(255 - gloss * 255)[:, None], mid[:, None]], 1)
    pos, nrm, cc, idx = indexed(tri, col, crease)
    keys = [sorted(kit.MATS)[int(c)] for c in cc[:, 4]]
    rgb8 = bake(pos, nrm, cc, keys, tri, ground_y)
    col8 = np.concatenate([rgb8, cc[:, 3:4].astype(np.uint8)], 1)
    return {'tri': tri, 'mat': M, 'part': P, 'pos': pos, 'nrm': nrm, 'col': col8, 'idx': idx}


# ------------------------------------------------------------------------------------------------ zápis GLB
def write_glb(path, meshes, extras):
    bin_parts, views, accs, gl_meshes, nodes = [], [], [], [], []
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
    gl = {'asset': {'version': '2.0', 'generator': 'prazska-poust tools/blender/dominanty/export_lm.py', 'extras': extras},
          'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': gl_meshes,
          'materials': [mat], 'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(binb)}]}
    js = json.dumps(gl, ensure_ascii=False, separators=(',', ':')).encode('utf8')
    js += b' ' * ((-len(js)) % 4)
    total = 12 + 8 + len(js) + 8 + len(binb)
    out = struct.pack('<4sII', b'glTF', 2, total) + struct.pack('<I4s', len(js), b'JSON') + js + \
        struct.pack('<I4s', len(binb), b'BIN\0') + binb
    with open(path, 'wb') as f:
        f.write(out)
    return out


# ------------------------------------------------------------------------------------------------ kontroly
def footprint(tri, lo, res=0.5):
    """Maska půdorysu (průmět trojúhelníků do x, z) na mřížce od lo s krokem res."""
    W = int(math.ceil((lo[2] - lo[0]) / res))
    Hh = int(math.ceil((lo[3] - lo[1]) / res))
    M = np.zeros((Hh, W), bool)
    for t in tri:
        x, z = t[:, 0], t[:, 2]
        d = (z[1] - z[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (z[0] - z[2])
        if abs(d) < 1e-6:
            continue
        i0, i1 = max(0, int((x.min() - lo[0]) / res)), min(W - 1, int((x.max() - lo[0]) / res) + 1)
        j0, j1 = max(0, int((z.min() - lo[1]) / res)), min(Hh - 1, int((z.max() - lo[1]) / res) + 1)
        if i1 < i0 or j1 < j0:
            continue
        X, Z = np.meshgrid(lo[0] + (np.arange(i0, i1 + 1) + 0.5) * res, lo[1] + (np.arange(j0, j1 + 1) + 0.5) * res)
        l1 = ((z[1] - z[2]) * (X - x[2]) + (x[2] - x[1]) * (Z - z[2])) / d
        l2 = ((z[2] - z[0]) * (X - x[2]) + (x[0] - x[2]) * (Z - z[2])) / d
        m = (l1 >= 0) & (l2 >= 0) & (1 - l1 - l2 >= 0)
        M[j0:j1 + 1, i0:i1 + 1] |= m
    return M


def compare_old(tri_new, lid):
    p = orig_glb(lid)
    if not p:
        return {}
    o, _gl = read_glb(p)
    P, I, _C, _N = o['lod0']
    to = P[I.reshape(-1, 3)]
    allp = np.concatenate([to.reshape(-1, 3), tri_new.reshape(-1, 3)])
    lo = [allp[:, 0].min() - 1, allp[:, 2].min() - 1, allp[:, 0].max() + 1, allp[:, 2].max() + 1]
    A = footprint(to, lo)
    B = footprint(tri_new, lo)
    return {'pokryti_stareho': float((A & B).sum() / max(1, A.sum())), 'iou': float((A & B).sum() / max(1, (A | B).sum())),
            'vyska_stara': float(P[:, 1].max()), 'vyska_nova': float(tri_new[:, :, 1].max()),
            'plocha_stara_m2': float(A.sum() * 0.25), 'plocha_nova_m2': float(B.sum() * 0.25)}


# ------------------------------------------------------------------------------------------------ Blender
def bl_vec(p):
    return (float(p[0]), float(-p[2]), float(p[1]))


def srgb_lin(c):
    c = np.asarray(c, float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def bl_material(key):
    import bpy
    name = 'lm_' + key
    m = bpy.data.materials.get(name)
    if m:
        return m
    rgb, gloss, desc = kit.MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    lin = srgb_lin(rgb)
    bsdf.inputs['Base Color'].default_value = (lin[0], lin[1], lin[2], 1.0)
    # odstín plochy (atribut 'odstin' z to_blender) násobí barvu jako v GLB, aby náhled a .blend ukazovaly totéž
    nt = m.node_tree
    att = nt.nodes.new('ShaderNodeAttribute')
    att.attribute_name = 'odstin'
    gam = nt.nodes.new('ShaderNodeMath')     # odstín se v GLB násobí v sRGB -> lineárně zhruba f^2,2
    gam.operation = 'POWER'
    gam.inputs[1].default_value = 2.2
    nt.links.new(att.outputs['Fac'], gam.inputs[0])
    mul = nt.nodes.new('ShaderNodeVectorMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[0].default_value = (lin[0], lin[1], lin[2])
    nt.links.new(gam.outputs[0], mul.inputs[1])
    nt.links.new(mul.outputs[0], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = max(0.08, 0.92 - 0.8 * gloss)
    if key in ('zlato', 'med_nova', 'ocel', 'ocel_svetla', 'plech'):
        bsdf.inputs['Metallic'].default_value = 0.85 if key == 'zlato' else 0.5
    m.diffuse_color = (lin[0], lin[1], lin[2], 1.0)
    m['srgb'] = list(rgb)
    m['lesk'] = gloss
    m['popis'] = desc
    return m


def bl_collection(name, parent=None, hide=False):
    import bpy
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in [x.name for x in (parent or bpy.context.scene.collection).children]:
        (parent or bpy.context.scene.collection).children.link(c)
    lc = bpy.context.view_layer.layer_collection.children.get(name)
    if lc is not None:
        lc.exclude = False
        lc.hide_viewport = hide
    c.hide_render = hide
    return c


def to_blender(G, coll, suffix='', smooth=()):
    """Každý díl G jako objekt (mnohoúhelníky, materiály lm_<klíč>, atribut plochy 'odstin'). Díly v smooth (SMOOTH
    v <id>.py, např. sochy) se sloučí podle polohy a vyhladí s úhlem zlomu jako v GLB (SMOOTH = {díl: úhel})."""
    import bpy
    objs = []
    for pname, polys in G.parts.items():
        if not polys:
            continue
        verts, faces, mats, shades = [], [], [], []
        keys = sorted({m[0] for _p, m in polys})
        for pts, (key, f) in polys:
            b = len(verts)
            verts += [bl_vec(p) for p in pts]
            faces.append(list(range(b, b + len(pts))))
            mats.append(keys.index(key))
            shades.append(f)
        me = bpy.data.meshes.new(pname + suffix)
        me.from_pydata(verts, [], faces)
        for k in keys:
            me.materials.append(bl_material(k))
        me.polygons.foreach_set('material_index', mats)
        at = me.attributes.new('odstin', 'FLOAT', 'FACE')
        at.data.foreach_set('value', shades)
        me.validate()
        me.update()
        if pname in smooth:
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
            bm.to_mesh(me)
            bm.free()
            me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
            me.set_sharp_from_angle(angle=math.radians(smooth[pname] if isinstance(smooth, dict) else CREASE))
            me.update()
        o = bpy.data.objects.new(pname + suffix, me)
        coll.objects.link(o)
        objs.append(o)
    return objs


def orig_to_blender(lid, coll):
    import bpy
    p = orig_glb(lid)
    if not p:
        return None
    o, _gl = read_glb(p)
    P, I, C, _N = o['lod0']
    me = bpy.data.meshes.new(lid + '_puvodni')
    me.from_pydata([bl_vec(v) for v in P], [], I.reshape(-1, 3).tolist())
    ca = me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
    lin = srgb_lin(C[:, :3])
    ca.data.foreach_set('color', np.concatenate([lin, np.ones((len(lin), 1))], 1).ravel().tolist())
    m = bpy.data.materials.new('lm_puvodni')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    att = nt.nodes.new('ShaderNodeAttribute')
    att.attribute_name = 'Col'
    nt.links.new(att.outputs['Color'], bsdf.inputs['Base Color'])
    me.materials.append(m)
    ob = bpy.data.objects.new(lid + '_puvodni', me)
    coll.objects.link(ob)
    return ob


def scene_setup(lid, ext, ground=0.0):
    """Zem, slunce, obloha a kamera (pohled ze VIEWS[0])."""
    import bpy
    sc = bpy.context.scene
    env = bl_collection(lid + '_prostredi')
    lo, hi = ext
    size = max(hi[0] - lo[0], hi[2] - lo[2]) * 6 + 200
    me = bpy.data.meshes.new('zem')
    c = ((lo[0] + hi[0]) / 2, -(lo[2] + hi[2]) / 2)
    h = size / 2
    g0 = min(0.0, ground)
    me.from_pydata([(c[0] - h, c[1] - h, g0), (c[0] + h, c[1] - h, g0), (c[0] + h, c[1] + h, g0), (c[0] - h, c[1] + h, g0)],
                   [], [[0, 1, 2, 3]])
    mz = bpy.data.materials.get('lm_zem') or bpy.data.materials.new('lm_zem')
    mz.use_nodes = True
    bs = next(n for n in mz.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    zl = srgb_lin((168, 160, 148))
    bs.inputs['Base Color'].default_value = (zl[0], zl[1], zl[2], 1)
    bs.inputs['Roughness'].default_value = 0.95
    me.materials.append(mz)
    g = bpy.data.objects.new('zem', me)
    env.objects.link(g)
    ld = bpy.data.lights.new('slunce', 'SUN')
    ld.energy = 4.2
    ld.angle = math.radians(2.5)
    s = bpy.data.objects.new('slunce', ld)
    s.rotation_euler = (math.radians(48), 0, math.radians(-125))   # odpoledne od jihozápadu
    env.objects.link(s)
    w = bpy.data.worlds.new('obloha')
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0.42, 0.55, 0.78, 1)
    bg.inputs['Strength'].default_value = 0.9
    sc.world = w
    cam = bpy.data.objects.new('kamera', bpy.data.cameras.new('kamera'))
    env.objects.link(cam)
    sc.camera = cam
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = int(arg('--samples', 24))
    sc.cycles.use_denoising = True
    try:
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    sc.unit_settings.system = 'METRIC'
    return cam


def aim(cam, view):
    """view: dict(target=(x, y, z) lokálně ve hře, az = odkud se kamera dívá (0 sever, 90 východ, 180 jih, 270 západ),
    el = výška nad obzorem (°), dist = vzdálenost (m), lens = ohnisko (mm, 36 mm snímač))."""
    from mathutils import Vector
    t = view['target']
    a, e, d = math.radians(view['az']), math.radians(view['el']), view['dist']
    p = (t[0] + d * math.sin(a) * math.cos(e), t[1] + d * math.sin(e), t[2] - d * math.cos(a) * math.cos(e))
    cam.location = Vector(bl_vec(p))
    cam.rotation_euler = (Vector(bl_vec(t)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = view.get('lens', 50)
    cam.data.clip_end = 5000


def render(path, res):
    import bpy
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def compose(left, right, out):
    """Fotka vlevo, render vpravo, stejná výška, JPEG."""
    import bpy
    ims = []
    for p in (left, right):
        im = bpy.data.images.load(p)
        w, h = im.size
        a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        ims.append(a)
        bpy.data.images.remove(im)
    h = min(a.shape[0] for a in ims)
    rs = []
    for a in ims:
        if a.shape[0] != h:   # nejbližší soused (náhled stačí)
            ys = (np.arange(h) * a.shape[0] / h).astype(int)
            w2 = int(a.shape[1] * h / a.shape[0])
            xs = (np.arange(w2) * a.shape[1] / w2).astype(int)
            a = a[ys][:, xs]
        rs.append(a)
    big = np.concatenate([rs[0], np.ones((h, 8, 4), np.float32), rs[1]], 1)
    img = bpy.data.images.new('srovnani', big.shape[1], big.shape[0], alpha=False)
    img.pixels = big.ravel()
    img.filepath_raw = out
    img.file_format = 'JPEG'
    img.save()
    bpy.data.images.remove(img)


# ------------------------------------------------------------------------------------------------ jeden model
def export(lid):
    import bpy
    t0 = time.time()
    man = manifest()
    e = entry(man, lid)
    mod = importlib.import_module(lid)
    data_p = os.path.join(HERE, 'data', lid + '.json')
    ctx = {'id': lid, 'man': e, 'place': kit.place(e), 'data': json.load(open(data_p, encoding='utf8')) if os.path.exists(data_p) else None}
    geos = []
    for lod in (0, 1):
        G = kit.Geo(lod)
        mod.build(G, ctx)
        geos.append(G)
    print('%s: díly lod0 %s' % (lid, kit.stats(geos[0])))
    ground = getattr(mod, 'GROUND_Y', ctx['place']['foot'])   # svažitá dominanta: zem pro AO pod nejnižším bodem
    meshes = []
    res = {}
    for name, G in (('lod0', geos[0]), ('lod1', geos[1])):
        r = lod_mesh(G, ground, getattr(mod, 'SMOOTH', None))
        res[name] = r
        meshes.append((name, r['pos'], r['nrm'], r['col'], r['idx']))
        print('  %s: %d trojúhelníků, %d vrcholů' % (name, len(r['idx']) // 3, len(r['pos'])), flush=True)
    os.makedirs(OUT, exist_ok=True)
    org = e['origin']
    extras = {'id': lid, 'name': e['name'], 'source': getattr(mod, 'SOURCE', e['source']), 'license': e['license'],
              'attribution': getattr(mod, 'ATTRIBUTION', e['attribution']), 'origin': org, 'model': 'tools/blender/dominanty/%s.py' % lid}
    blob = write_glb(os.path.join(OUT, lid + '.glb'), meshes, extras)
    t0n, t1n = len(res['lod0']['idx']) // 3, len(res['lod1']['idx']) // 3
    P0 = res['lod0']['pos'].astype(float)
    cmp = compare_old(res['lod0']['tri'], lid)
    # záznam manifestu (pro .cache/lm_out/manifest.json; do data/ se kopíruje až po schválení)
    ne = dict(e)
    old_top_local = e['bbox_local'][1][1]
    ne.update({
        'src': 'C', 'file': lid + '.glb', 'source': extras['source'], 'attribution': extras['attribution'],
        'bbox_local': [[round(float(v), 2) for v in P0.min(0)], [round(float(v), 2) for v in P0.max(0)]],
        'top': round(org[1] + float(P0[:, 1].max()), 2),
        'height': round(e['height'] + float(P0[:, 1].max()) - old_top_local, 2),
        'tris': {'source': t0n, 'lod0': t0n, 'lod1': t1n},
        'budget': getattr(mod, 'BUDGET', e['budget']),
        'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest(),
    })
    m2 = json.loads(json.dumps(man))
    m2['landmarks'] = [ne if x['id'] == lid else x for x in m2['landmarks']]
    if not any(x['id'] == lid for x in m2['landmarks']):    # nová dominanta (záznam z data/<id>.json)
        m2['landmarks'].append(ne)
    tot = 0
    for x in m2['landmarks']:
        tot += x['bytes']
    m2['totals']['bytes'] = tot
    m2['totals']['tris_lod0'] = sum(x['tris']['lod0'] for x in m2['landmarks'])
    m2['totals']['tris_lod1'] = sum(x['tris']['lod1'] for x in m2['landmarks'])
    m2['totals']['by_src'] = {k: sum(1 for x in m2['landmarks'] if x['src'] == k) for k in sorted({x['src'] for x in m2['landmarks']})}
    om = os.path.join(OUT, 'manifest.json')
    if os.path.exists(om):      # už exportované jiné dominanty v lm_out zachovat
        prev = json.load(open(om, encoding='utf8'))
        done = {x['id']: x for x in prev['landmarks'] if x.get('src') == 'C' and x['id'] != lid and
                os.path.exists(os.path.join(OUT, x['file']))}
        m2['landmarks'] = [done.get(x['id'], x) for x in m2['landmarks']]
        m2['landmarks'] += [x for i, x in done.items() if not any(y['id'] == i for y in m2['landmarks'])]
        m2['totals']['bytes'] = sum(x['bytes'] for x in m2['landmarks'])
        m2['totals']['tris_lod0'] = sum(x['tris']['lod0'] for x in m2['landmarks'])
        m2['totals']['tris_lod1'] = sum(x['tris']['lod1'] for x in m2['landmarks'])
        m2['totals']['by_src'] = {k: sum(1 for x in m2['landmarks'] if x['src'] == k) for k in sorted({x['src'] for x in m2['landmarks']})}
    json.dump(m2, open(om, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    rep = {'id': lid, 'tris_lod0': t0n, 'tris_lod1': t1n, 'lod1_podil': round(t1n / max(1, t0n), 3),
           'vrcholy_lod0': len(res['lod0']['pos']), 'bytes': len(blob), 'rozpocet': ne['budget'], 'srovnani': cmp,
           'manifest_vyska': ne['height'], 'soubor': os.path.relpath(os.path.join(OUT, lid + '.glb'), ROOT)}
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    json.dump(rep, open(os.path.join(OUT, lid + '_report.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    # ---------- scéna v Blenderu
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c0 = bl_collection(lid)
    sm = getattr(mod, 'SMOOTH', ())
    to_blender(geos[0], c0, smooth=sm)
    c1 = bl_collection(lid + '_lod1', hide=True)
    to_blender(geos[1], c1, '_lod1', smooth=sm)
    co = bl_collection(lid + '_orig', hide=True)
    orig_to_blender(lid, co)
    if hasattr(mod, 'preview_context'):    # jen náhled a srovnání: okolí (terén z DMR…), do GLB nejde
        Gc = kit.Geo(0)
        mod.preview_context(Gc, ctx)
        to_blender(Gc, bl_collection(lid + '_okoli'), '_okoli')
    lo, hi = P0.min(0), P0.max(0)
    cam = scene_setup(lid, (lo, hi), ground)
    views = getattr(mod, 'VIEWS', None) or default_views(lo, hi)
    aim(cam, list(views.values())[0])
    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name in (lid + '_lod1', lid + '_orig'):
            lc.hide_viewport = True
    if '--no-blend' not in sys.argv:
        bp = os.path.join(HERE, lid + '.blend')
        bpy.ops.wm.save_as_mainfile(filepath=bp)
        print('  scéna:', os.path.relpath(bp, ROOT))
    resx = tuple(int(v) for v in arg('--res', '1280x720').split('x'))
    if '--preview' in sys.argv:
        os.makedirs(PREV, exist_ok=True)
        for vn, v in views.items():
            aim(cam, v)
            p = os.path.join(PREV, '%s_blender_%s.png' % (lid, vn))
            render(p, resx)
            print('  náhled:', os.path.relpath(p, ROOT), flush=True)
    if '--compare' in sys.argv:
        refs = getattr(mod, 'REFS', {})
        rd = os.path.join(REF, lid)
        photos = sorted(f for f in os.listdir(rd) if f.lower().endswith(('.jpg', '.jpeg', '.png'))) if os.path.isdir(rd) else []
        if not photos:
            print('  srovnání: žádné fotky v', os.path.relpath(rd, ROOT))
        for f in photos:
            v = refs.get(f) or refs.get(os.path.splitext(f)[0])
            if not v:
                print('  srovnání: %s nemá pohled v REFS (%s.py), přeskočeno' % (f, lid))
                continue
            import bpy as _b
            im = _b.data.images.load(os.path.join(rd, f))
            w, h = im.size
            _b.data.images.remove(im)
            rh = 720
            rw = int(round(w * rh / h))
            aim(cam, v)
            tmp = os.path.join(OUT, '%s_ref_%s.png' % (lid, os.path.splitext(f)[0]))
            render(tmp, (rw, rh))
            outp = os.path.join(PREV, '%s_srovnani_%s.jpg' % (lid, os.path.splitext(f)[0]))
            compose(os.path.join(rd, f), tmp, outp)
            print('  srovnání:', os.path.relpath(outp, ROOT), flush=True)
    print('%s hotovo za %.0f s' % (lid, time.time() - t0))
    return rep


def default_views(lo, hi):
    c = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) * 0.4, (lo[2] + hi[2]) / 2)
    R = float(max(hi - lo))
    return {'jz': dict(target=c, az=225, el=18, dist=R * 2.4, lens=50),
            'bok': dict(target=c, az=135, el=10, dist=R * 2.4, lens=50),
            'shora': dict(target=c, az=200, el=55, dist=R * 2.6, lens=50),
            'detail': dict(target=(c[0], hi[1] * 0.8, c[2]), az=240, el=12, dist=R * 1.0, lens=70)}


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith('--') and not (sys.argv[sys.argv.index(a) - 1] in ('--samples', '--res'))]
    if not ids:
        raise SystemExit(__doc__)
    for lid in ids:
        export(lid)


if __name__ == '__main__':
    main()
