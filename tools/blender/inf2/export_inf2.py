"""Export pěchoty v4 (lidští vojáci) jako skinned GLB pro hru (headless bpy).

    .cache/bpyenv/bin/python tools/blender/inf2/export_inf2.py [typ …|--all] [--poses] [--sheet] [--out DIR]

Typy: soldier rocket medic engi sniper hero (vzhled v tools/blender/inf2/vojaci.py). Výstup assets/models/inf2/inf_<typ>.glb a MANIFEST.json.
Zdroje (.cache/inf2dl, stáhne tools/fetch_inf2.py): tělo Universal Base Characters (Quaternius, CC0), kostra a klipy soldier.glb (Quaternius, CC0)
přestavěné na lidské proporce (rig.py: klouby na polohy UBC, IK paží ke zbrani, IK nohou k chodidlům).

Formát (jako Armáda v3, hra ho čte v ugPrepSkin): kostra 62 kloubů se jmény soldier.glb (rootBone Chest), klipy Idle_Gun, Walk, Run, Run_Shoot,
Idle_Gun_Shoot, Death; uzel sítě bez transformace (vrcholy v metrech, +z vpředu); primitivy team (COLOR_0 = šedý odstín × týmová barva),
vc (skutečné barvy sRGB), glow (optika). Velitel má tři sítě se stejnou kostrou: inf_hero@pra, inf_hero@poust, inf_hero@syn (varianta podle frakce).
POSITION float32, NORMAL int8 (KHR_mesh_quantization), COLOR_0 uint8, JOINTS_0 uint8, WEIGHTS_0 uint8, rotace klipů int16.
"""
import sys, os, json, math, hashlib, struct, time, importlib
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import glb, rig, geo, body  # noqa: E402

ROOT = rig.ROOT
OUTDIR = os.path.join(ROOT, 'assets/models/inf2')
CACHE = os.path.join(ROOT, '.cache/inf2')
TYPES = ['soldier', 'rocket', 'medic', 'engi', 'sniper', 'hero']
MAX_FILE = 400 * 1024


# ------------------------------------------------------------------ normály a AO
def corner_normals(V, F, smooth_deg):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    fa = np.linalg.norm(fn, axis=1, keepdims=True)
    fu = fn / np.maximum(fa, 1e-12)
    adj = [[] for _ in range(len(V))]
    for fi, f in enumerate(F):
        for v in f:
            adj[v].append(fi)
    ct = math.cos(math.radians(smooth_deg))
    CN = np.zeros((len(F), 3, 3))
    for fi, f in enumerate(F):
        for k, v in enumerate(f):
            acc = np.zeros(3)
            for fj in adj[v]:
                if smooth_deg >= 179 or np.dot(fu[fj], fu[fi]) >= ct:
                    acc += fn[fj]
            ln = np.linalg.norm(acc)
            CN[fi, k] = acc / ln if ln > 1e-12 else fu[fi]
    return CN


def hemi_dirs(n, k=10):
    out = []
    for i in range(k):
        ct = 1 - (i + 0.5) / k * 0.85
        st = math.sqrt(1 - ct * ct)
        ph = i * 2.399963
        out.append((st * math.cos(ph), st * math.sin(ph), ct))
    return np.array(out)


def vertex_ao(V, N, bvh, dist=0.22, k=10):
    D = hemi_dirs(None, k)
    ao = np.ones(len(V))
    for i in range(len(V)):
        n = N[i]
        t = np.cross(n, (1, 0, 0) if abs(n[0]) < 0.9 else (0, 1, 0))
        t /= np.linalg.norm(t)
        b = np.cross(n, t)
        o = Vector(V[i] + n * 0.003)
        hit = 0
        for d in D:
            dd = t * d[0] + b * d[1] + n * d[2]
            if bvh.ray_cast(o, Vector(dd), dist)[0] is not None:
                hit += 1
        ao[i] = 1 - hit / k
    return ao


# ------------------------------------------------------------------ primitivy glTF
def build_prims(parts):
    """Všechny díly -> primitivy podle třídy; vrchol = (díl, vrchol, normála, barva)."""
    allV = np.vstack([p.V for p in parts])
    allF = np.vstack([p.F + off for p, off in zip(parts, np.cumsum([0] + [len(p.V) for p in parts])[:-1])])
    bvh = BVHTree.FromPolygons([Vector(v) for v in allV], [tuple(int(i) for i in f) for f in allF], epsilon=0.0)
    prims = {}
    for p in parts:
        CN = corner_normals(p.V, p.F, p.smooth)
        VN = body.vnormals(p.V, p.F)
        ao = vertex_ao(p.V, VN, bvh)
        ao = 1 - (1 - ao) * 0.55 * p.ao_k
        for fi, f in enumerate(p.F):
            cl = int(p.K[fi])
            key = {0: 'vc', 1: 'team', 2: 'glow'}[cl]
            pr = prims.setdefault(key, {'vmap': {}, 'P': [], 'N': [], 'C': [], 'J': [], 'W': [], 'I': []})
            for k in range(3):
                vi = int(f[k])
                if p.CV is not None and not np.isnan(p.CV[vi, 0]):
                    c = p.CV[vi]
                else:
                    c = p.C[fi]
                a = ao[vi] if cl != 2 else 1.0
                if cl == 1:   # team: šedý odstín (hra ho násobí barvou týmu)
                    g = float(np.mean(c)) * a
                    col = (int(round(g)),) * 3
                else:
                    col = tuple(int(round(x)) for x in np.clip(np.asarray(c) * a, 0, 255))
                n = CN[fi, k]
                nq = tuple(int(round(x * 127)) for x in n)
                vk = (id(p), vi, nq, col)
                j = pr['vmap'].get(vk)
                if j is None:
                    j = len(pr['P'])
                    pr['vmap'][vk] = j
                    pr['P'].append(p.V[vi])
                    pr['N'].append(nq)
                    pr['C'].append(col)
                    pr['J'].append(p.J[vi])
                    pr['W'].append(p.W[vi])
                pr['I'].append(j)
    return prims


def quant_weights(W):
    W = np.asarray(W, dtype=np.float64)
    W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
    Wq = np.round(W * 255).astype(np.int64)
    for i in range(len(Wq)):
        d = 255 - Wq[i].sum()
        if d:
            Wq[i, int(np.argmax(Wq[i]))] += d
    return Wq.astype(np.uint8)


# ------------------------------------------------------------------ animace
def prune_keys(t, v, path):
    n = len(t)
    if n <= 2:
        return t, v
    keep = list(range(n))

    def err(i0, i1, i):
        a = (t[i] - t[i0]) / max(t[i1] - t[i0], 1e-9)
        if path == 'rotation':
            q0, q1 = v[i0], v[i1]
            if np.dot(q0, q1) < 0:
                q1 = -q1
            q = q0 + (q1 - q0) * a
            q /= max(np.linalg.norm(q), 1e-12)
            c = abs(float(np.dot(q, v[i])))
            return 2 * math.acos(min(1.0, c))
        return float(np.abs(v[i0] + (v[i1] - v[i0]) * a - v[i]).max())
    tol = {'rotation': math.radians(0.25), 'translation': 2e-5, 'scale': 1e-3}[path]
    changed = True
    while changed:
        changed = False
        best = None
        for k in range(1, len(keep) - 1):
            i0, i, i1 = keep[k - 1], keep[k], keep[k + 1]
            e = max([err(i0, i1, j) for j in range(i0 + 1, i1)] + [0.0])
            if e <= tol and (best is None or e < best[0]):
                best = (e, k)
        if best:
            keep.pop(best[1])
            changed = True
    return t[keep], v[keep]


def make_clips(R, wpn):
    clips = []
    stats = {}
    for c in rig.CLIPS:
        tm, oq, ot, trn, st = R.retarget(c, wpn=wpn)
        stats[c] = {k: round(float(v), 5) for k, v in st.items()}
        chs = []
        for i in range(R.N):
            if i not in R.joints:
                continue
            q = np.array(oq[i])
            for k in range(1, len(q)):   # spojitost znaménka
                if np.dot(q[k], q[k - 1]) < 0:
                    q[k] = -q[k]
            if np.abs(q - q[0]).max() < 2e-4 and (np.abs(q[0] - R.q0[i]).max() < 2e-4 or np.abs(q[0] + R.q0[i]).max() < 2e-4):
                pass   # stejné jako klidová rotace uzlu
            else:
                t_, v_ = (np.array([tm[0], tm[-1]]), np.vstack([q[0], q[0]])) if np.abs(q - q[0]).max() < 2e-4 else prune_keys(tm, q, 'rotation')
                chs.append((i, 'rotation', t_.astype(np.float32), v_))
            if i in trn:
                tv = np.array(ot[i])
                t_, v_ = (np.array([tm[0], tm[-1]]), np.vstack([tv[0], tv[0]])) if np.abs(tv - tv[0]).max() < 1e-7 else prune_keys(tm, tv, 'translation')
                chs.append((i, 'translation', t_.astype(np.float32), v_))
        clips.append({'name': 'CharacterArmature|' + c, 'channels': chs})
    return clips, stats


# ------------------------------------------------------------------ zápis GLB
def write_glb(path, R, meshes, anims, extras, glow_color):
    """meshes = [(jméno uzlu, prims)]."""
    chunks = bytearray()
    views, accs = [], []

    def add(data, target, count, ctype, atype, extra=None, stride=None):
        while len(chunks) % 4:
            chunks.append(0)
        bv = {'buffer': 0, 'byteOffset': len(chunks), 'byteLength': len(data)}
        if target:
            bv['target'] = target
        if stride:
            bv['byteStride'] = stride
        chunks.extend(data)
        views.append(bv)
        a = {'bufferView': len(views) - 1, 'componentType': ctype, 'count': count, 'type': atype}
        if extra:
            a.update(extra)
        accs.append(a)
        return len(accs) - 1

    mat_order = ['team', 'vc', 'glow']
    used = [m for m in mat_order if any(m in pr for _, pr in meshes)]
    mesh_defs = []
    for nm, prims in meshes:
        prs = []
        for cl in used:
            if cl not in prims:
                continue
            d = prims[cl]
            P = np.array(d['P'], dtype=np.float32)
            Np = np.zeros((len(P), 4), dtype=np.int8)
            Np[:, :3] = np.array(d['N'], dtype=np.int8)
            C = np.zeros((len(P), 4), dtype=np.uint8)
            C[:, :3] = np.array(d['C'], dtype=np.uint8)
            C[:, 3] = 255
            Jn = np.array(d['J'], dtype=np.uint8)
            Wq = quant_weights(d['W'])
            big = len(P) > 65535
            I = np.array(d['I'], dtype=np.uint32 if big else np.uint16)
            ap = add(P.tobytes(), 34962, len(P), 5126, 'VEC3', {'min': [float(x) for x in P.min(0)], 'max': [float(x) for x in P.max(0)]})
            an = add(Np.tobytes(), 34962, len(P), 5120, 'VEC3', {'normalized': True}, stride=4)
            ac = add(C.tobytes(), 34962, len(P), 5121, 'VEC4', {'normalized': True})
            aj = add(Jn.tobytes(), 34962, len(P), 5121, 'VEC4')
            aw = add(Wq.tobytes(), 34962, len(P), 5121, 'VEC4', {'normalized': True})
            ai = add(I.tobytes(), 34963, len(I), 5125 if big else 5123, 'SCALAR')
            prs.append({'attributes': {'POSITION': ap, 'NORMAL': an, 'COLOR_0': ac, 'JOINTS_0': aj, 'WEIGHTS_0': aw}, 'indices': ai, 'material': used.index(cl)})
        mesh_defs.append({'name': nm, 'primitives': prs})
    ibm = np.array([m.T.reshape(-1) for m in R.ibm], dtype=np.float32)
    a_ibm = add(ibm.tobytes(), None, len(ibm), 5126, 'MAT4')
    while len(chunks) % 4:
        chunks.append(0)
    abase = len(chunks)
    abuf = bytearray()
    views.append(None)
    av = len(views) - 1

    def aadd(data, count, ctype, atype, extra=None):
        while len(abuf) % 4:
            abuf.append(0)
        a = {'bufferView': av, 'byteOffset': len(abuf), 'componentType': ctype, 'count': count, 'type': atype}
        if extra:
            a.update(extra)
        abuf.extend(data)
        accs.append(a)
        return len(accs) - 1
    tcache = {}
    animations = []
    for an in anims:
        samplers, channels = [], []
        for node, pathn, t, v in an['channels']:
            tk = t.tobytes()
            if tk not in tcache:
                tcache[tk] = aadd(tk, len(t), 5126, 'SCALAR', {'min': [float(t.min())], 'max': [float(t.max())]})
            if pathn == 'rotation':
                q = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)
                qi = np.clip(np.round(q * 32767), -32767, 32767).astype(np.int16)
                ao_ = aadd(qi.tobytes(), len(qi), 5122, 'VEC4', {'normalized': True})
            else:
                ao_ = aadd(np.asarray(v, dtype=np.float32).tobytes(), len(v), 5126, 'VEC3')
            samplers.append({'input': tcache[tk], 'output': ao_})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': node, 'path': pathn}})
        animations.append({'name': an['name'], 'samplers': samplers, 'channels': channels})
    views[av] = {'buffer': 0, 'byteOffset': abase, 'byteLength': len(abuf)}
    chunks.extend(abuf)
    nodes = []
    for i, n in enumerate(R.nodes):
        d = {'name': n['name']}
        if n.get('children'):
            d['children'] = list(n['children'])
        if i >= 2:
            d['translation'] = [round(float(x), 5) for x in R.tn[i]]
        else:
            d['translation'] = [round(float(x), 5) for x in R.t0[i]]
        d['rotation'] = [round(float(x), 6) for x in R.q0[i]]
        d['scale'] = [round(float(x), 5) for x in R.s0[i]]
        nodes.append(d)
    mesh_nodes = []
    for k, md in enumerate(mesh_defs):
        nodes.append({'name': md['name'], 'mesh': k, 'skin': 0})
        mesh_nodes.append(len(nodes) - 1)
    nodes[0]['children'] = [1] + mesh_nodes
    materials = []
    for cl in used:
        m = {'name': cl, 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': 0.8}}
        if cl == 'glow':
            m['emissiveFactor'] = [round(float(x), 3) for x in glow_color]
        materials.append(m)
    sk = {'name': 'CharacterArmature', 'joints': list(R.joints), 'inverseBindMatrices': a_ibm, 'skeleton': R.idx['Root']}
    js = {'asset': {'version': '2.0', 'generator': 'tools/blender/inf2/export_inf2.py', 'copyright': 'Pavel X. Rakusan; telo a animace Quaternius (CC0)'},
          'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'],
          'scene': 0, 'scenes': [{'name': 'Root Scene', 'nodes': [0], 'extras': extras}], 'nodes': nodes,
          'meshes': mesh_defs, 'skins': [sk], 'animations': animations,
          'materials': materials, 'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(chunks)}]}
    jb = json.dumps(js, separators=(',', ':')).encode()
    while len(jb) % 4:
        jb += b' '
    while len(chunks) % 4:
        chunks.append(0)
    total = 12 + 8 + len(jb) + 8 + len(chunks)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, total))
        f.write(struct.pack('<II', len(jb), 0x4E4F534A) + jb)
        f.write(struct.pack('<II', len(chunks), 0x004E4942) + bytes(chunks))
    return js


# ------------------------------------------------------------------ póza pro kontrolu (numpy skinning)
def pose_points(R, parts, clip, frac, wpn):
    tm, oq, ot, trn, st = R.retarget(clip, wpn=wpn)
    k = int(round(frac * (len(tm) - 1)))
    W = R.fk([ot[i][k] for i in range(R.N)], [oq[i][k] for i in range(R.N)], R.s0)
    SM = [W[j] @ R.ibm[n] for n, j in enumerate(R.joints)]
    out = []
    for p in parts:
        Vh = np.c_[p.V, np.ones(len(p.V))]
        P = np.zeros_like(p.V)
        for q in range(4):
            M = np.array([SM[j] for j in p.J[:, q]])
            P += p.W[:, q:q + 1] * np.einsum('nij,nj->ni', M, Vh)[:, :3]
        out.append(P)
    return out


def export(typ, outdir, do_sheet=False):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import vojaci
    importlib.reload(vojaci)
    spec = vojaci.build(typ)   # {'wpn':…, 'variants': {jméno: [Part…]}, 'muzzle': (bod ve zbrani)}
    R = spec['rig']
    wpn = spec['wpn']
    clips, ast = make_clips(R, wpn)
    meshes = []
    tris = {}
    allparts = []
    for vn, parts in spec['variants'].items():
        prims = build_prims(parts)
        nm = 'inf_' + typ + ('@' + vn if vn else '')
        meshes.append((nm, prims))
        tris[vn or typ] = int(sum(len(p.F) for p in parts))
        allparts += parts
    V = np.vstack([p.V for p in allparts])
    bind_h = float(V[:, 1].max() - V[:, 1].min())
    # ústí ve střelecké póze (Idle_Gun_Shoot, začátek), metry modelu
    mz = None
    if spec.get('muzzle') is not None:
        tm, oq, ot, trn, st = R.retarget('Idle_Gun_Shoot', wpn=wpn)
        W = R.fk([ot[i][0] for i in range(R.N)], [oq[i][0] for i in range(R.N)], R.s0)
        Ww = R.weapon_frame(wpn, 'Idle_Gun_Shoot', W, None, tm[0], tm)
        mz = (Ww @ np.append(spec['muzzle'], 1.0))[:3]
        mz[1] -= float(V[:, 1].min())
    glow = np.array(spec.get('glow', (0.2, 0.85, 0.8)))
    ext = {'name': 'inf_' + typ, 'front': '+z', 'units': 'm', 'rootBone': 'Chest', 'bind_height_m': round(bind_h, 3),
           'variants': [v for v in spec['variants'] if v]}
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, 'inf_' + typ + '.glb')
    js = write_glb(path, R, meshes, clips, ext, glow)
    data = open(path, 'rb').read()
    info = {'file': 'inf_' + typ + '.glb', 'unit': typ, 'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data),
            'triangles': max(tris.values()), 'triangles_by_variant': tris, 'front': '+z', 'skinned': True, 'rootBone': 'Chest',
            'bones': R.jn, 'clips': [a['name'] for a in js['animations']], 'quantized': True,
            'materials': [m['name'] for m in js['materials']], 'team_materials': ['team'], 'glow_materials': ['glow'],
            'variants': ext['variants'], 'mesh_nodes': [m[0] for m in meshes],
            'bind_height_m': ext['bind_height_m'], 'game_h_m': round(bind_h * spec.get('scale', 1.0), 3),
            'muzzle_shoot_m': [round(float(x), 3) for x in mz] if mz is not None else None,
            'anim_ik': ast, 'sec': round(time.time() - t0, 1)}
    os.makedirs(CACHE, exist_ok=True)
    with open(os.path.join(CACHE, f'inf_{typ}.json'), 'w') as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print('EXPORT', typ, json.dumps({k: info[k] for k in ('triangles_by_variant', 'size', 'game_h_m', 'muzzle_shoot_m', 'sec')}, ensure_ascii=False))
    if len(data) > MAX_FILE:
        print('VAROVANI', typ, 'soubor', len(data), '> 400 kB')
    return info


def main():
    args = sys.argv[1:]
    outdir = OUTDIR
    if '--out' in args:
        i = args.index('--out')
        outdir = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    flags = [a for a in args if a.startswith('--')]
    types = [a for a in args if not a.startswith('--')] or (TYPES if '--all' in flags else [])
    infos = [export(t, outdir) for t in types]
    if '--poses' in flags:
        import nahled
        for t in types:
            nahled.poses(t, outdir)
    if infos and outdir == OUTDIR:
        manifest(outdir)


def manifest(outdir):
    files = []
    for t in TYPES:
        q = os.path.join(CACHE, f'inf_{t}.json')
        g = os.path.join(outdir, f'inf_{t}.glb')
        if not (os.path.exists(q) and os.path.exists(g)):
            continue
        info = json.load(open(q))
        if hashlib.sha256(open(g, 'rb').read()).hexdigest() != info['sha256']:
            continue
        info.pop('sec', None)
        info['author'] = 'Pavel X. Rakušan (výstroj, zbraně, úpravy, skript tools/blender/inf2); tělo Quaternius (Universal Base Characters), kostra a animace Quaternius (SWAT, soldier.glb), upravené'
        info['license'] = 'CC0 1.0 (zdroje Quaternius) + vlastní dílo autora hry'
        files.append(info)
    mf = {'generated': time.strftime('%Y-%m-%d'),
          'sources': [
              {'name': 'Universal Base Characters [Standard]', 'author': 'Quaternius', 'license': 'CC0 1.0', 'url': 'https://quaternius.com/packs/universalbasecharacters.html',
               'download': 'https://quaternius.itch.io/universal-base-characters', 'file': 'Universal Base Characters[Standard].zip',
               'sha256': '8b1e799844051f6606b4239600895f0cee493cb5dc724abb37a1297c90bd1287', 'used': 'Exports/Godot - UE/Male.glb, Female.glb (síť těla a váhy), textura barvy kůže pro obličej'},
              {'name': 'SWAT (soldier.glb v repozitáři)', 'author': 'Quaternius', 'license': 'CC0 1.0', 'url': 'https://poly.pizza/m/Btfn3G5Xv4',
               'used': 'kostra (jména kloubů) a 6 klipů, přestavěné na proporce UBC (IK paží ke zbrani, IK nohou)'}],
          'note': ('Pěchota v4 (lidští vojáci): jedna skinned síť na typ (velitel: tři sítě inf_hero@pra/@poust/@syn se společnou kostrou). Kostra a jména kloubů jako '
                   'soldier.glb (rootBone Chest), klidové polohy kloubů z UBC, klipy přepočítané (rig.py). Primitivy team (COLOR_0 = šedý odstín × barva týmu), vc '
                   '(skutečné barvy sRGB), glow (optika). Vrcholy v metrech, uzel sítě bez transformace, +z vpředu. Vyrobil tools/blender/inf2/export_inf2.py.'),
          'files': files}
    with open(os.path.join(outdir, 'MANIFEST.json'), 'w') as f:
        json.dump(mf, f, ensure_ascii=False, indent=1)
    print('MANIFEST', len(files), 'souborů,', sum(x['size'] for x in files), 'B')


if __name__ == '__main__':
    main()
