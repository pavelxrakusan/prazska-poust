"""Export pěchoty Armády v3 jako skinned GLB pro hru (headless bpy).

    .cache/bpyenv/bin/python tools/blender/armada/export_inf.py [typ …|--all] [--poses] [--no-poses] [--out DIR]

Typy: soldier rocket medic engi sniper hero (zdroje tools/blender/armada/pechota/<typ>.py). Pro každý typ postaví model (tělo ze soldier.glb
+ výstroj tuhou vahou na kost), sloučí vše do JEDNOHO skinned meshe a uloží assets/models/armada/inf_<typ>.glb. Kostra, jména kostí,
inverse bind matice a všechny animační klipy se opíšou ze soldier.glb (stejné uzly, stejné indexy; klipy se jen zhutní: konstantní stopy
shodné s klidovou polohou uzlu se vynechají, ostatní konstantní se zkrátí na 2 klíče, rotace jdou jako normalizované int16, stopy škálování
jen když se od 1 liší). Vrcholy jsou v souřadnicích originálu soldier.glb (T-póza, uzel meshe má měřítko 100 jako originál), tj. hra
postavu přeškáluje na `h` stejně jako dosud.

Formát: jeden mesh `inf_<typ>`, skin 0 (62 kostí), primitivy po materiálech `team` (COLOR_0 = světlý šedý odstín 164–221, hra ho přebarví
týmovou barvou), `vc` (skutečné barvy), `glow` (optika, tyrkysová, emissiveFactor), u hrdiny navíc `uni1` a `uni2` (tělo obleku; COLOR_0
je šedý odstín, hra ho přebarví barvou uniformy podle varianty/frakce). Atributy POSITION float32, NORMAL int8 (KHR_mesh_quantization),
COLOR_0 uint8 sRGB, JOINTS_0 uint8, WEIGHTS_0 uint8 normalizované. Barvy jsou NEztlumené jako u ostatních modelů Armády v3.

Zjednodušení: z těla se odstraní plochy skryté pod výstrojí (paprsky v pozici Idle_Gun) a zadní strany pláštů výstroje, tělo se pak
zdecimuje (Collapse se symetrií X, váhy kostí se zachovají) a výstroj se zjednoduší jako u ostatních modelů (export_glb.simplify).
"""
import sys, os, json, math, hashlib, struct, time, importlib
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import render as R  # noqa: E402
import export_glb as E  # noqa: E402

OUTDIR = os.path.join(ROOT, 'assets/models/armada')
CACHE = os.path.join(ROOT, '.cache/armada')
SRC = os.path.join(ROOT, 'assets/models/soldier.glb')
# klipy v souboru: šest, které hra používá (UGANIM v js/50), a pár rezervních; všechny ostatní klipy (24) má dál soldier.glb se stejnými jmény kostí
# a hra je může brát odtud (--clips=all je zapíše i sem, soubor pak má ~600 kB)
CLIPS_GAME = ['Idle_Gun', 'Walk', 'Run', 'Run_Shoot', 'Idle_Gun_Shoot', 'Death']
CLIPS_EXTRA = ['Idle_Gun_Pointing', 'Gun_Shoot', 'HitRecieve', 'HitRecieve_2', 'Run_Back', 'Idle']
TYPES = ['soldier', 'rocket', 'medic', 'engi', 'sniper', 'hero']
BUDGET = 8000
GOAL = 7600
MAX_FILE = 400 * 1024
K = 100.0          # lokální jednotky kostry -> metry originálu
SMOOTH = 35.0
E.SMOOTH_DEG = SMOOTH
HID_BODY = 0.20    # paprsek z plochy těla musí do této vzdálenosti (m) zasáhnout výstroj
HID_GEAR = 0.10    # totéž pro plochy výstroje (zadní strany) vůči čemukoli
CONE = 55.0
UNI_KEYS = {'t2_hrany': 'uni1', 't2_cerna': 'uni2'}


# ------------------------------------------------------------------ soldier.glb
def load_src():
    d = open(SRC, 'rb').read()
    jl = struct.unpack('<I', d[12:16])[0]
    js = json.loads(d[20:20 + jl])
    o = 20 + jl
    bl = struct.unpack('<I', d[o:o + 4])[0]
    return js, d[o + 8:o + 8 + bl]


CT = {5120: (np.int8, 1), 5121: (np.uint8, 1), 5122: (np.int16, 2), 5123: (np.uint16, 2), 5125: (np.uint32, 4), 5126: (np.float32, 4)}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def acc_data(js, buf, i):
    a = js['accessors'][i]
    bv = js['bufferViews'][a['bufferView']]
    dt, sz = CT[a['componentType']]
    n = NC[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    return np.frombuffer(buf, dtype=dt, count=a['count'] * n, offset=off).reshape(a['count'], n).astype(np.float64)


# ------------------------------------------------------------------ stavba modelu
def build(typ):
    bpy.ops.wm.open_mainfile(filepath=R.LIB)
    E.MATINFO.clear()
    sc = bpy.data.scenes.new('export')
    try:
        bpy.context.window_manager.windows[0].scene = sc
    except Exception:
        pass
    path = os.path.join(HERE, 'pechota', typ + '.py')
    gd = os.path.dirname(path)
    for k in [k for k in sys.modules if k.startswith('_spol')]:
        del sys.modules[k]
    if gd in sys.path:
        sys.path.remove(gd)
    sys.path.insert(0, gd)
    mod = R.load_module(path)
    import kit
    importlib.reload(kit)
    coll = bpy.data.collections.new(typ)
    sc.collection.children.link(coll)
    model = mod.build(kit, coll)
    bpy.context.view_layer.update()
    return mod, model, sc


def pose_matrices(model, jn):
    """Pole (62, 4, 4): rest -> póza Idle_Gun v prostoru kostry (lokální jednotky)."""
    return np.array([np.array(model.skin[n]) for n in jn])


def collect(model, jn, hero):
    """Díly: tělo = jeden bmesh s deform vrstvou, výstroj = bmesh na díl (váha 1 na jednu kost). Souřadnice v metrech originálu."""
    JI = {n: i for i, n in enumerate(jn)}
    keys = []
    body_objs = set(model.body)
    body = bmesh.new()
    dl = body.verts.layers.deform.verify()
    bl = body.faces.layers.int.new('mk')
    gear = []
    for o in model.coll.objects:
        if o.type != 'MESH':
            continue
        me = o.data
        isb = o in body_objs
        names = {g.index: g.name for g in o.vertex_groups}
        if isb:
            bm = body
            lay = bl
            vs = []
            for v in me.vertices:
                nv = bm.verts.new(Vector(v.co) * K)
                ws = sorted(((JI[names[g.group]], g.weight) for g in v.groups if names.get(g.group) in JI and g.weight > 1e-4), key=lambda t: -t[1])[:4]
                s = sum(w for _, w in ws) or 1.0
                for j, w in ws:
                    nv[dl][j] = w / s
                vs.append(nv)
        else:
            bm = bmesh.new()
            lay = bm.faces.layers.int.new('mk')
            vs = [bm.verts.new(Vector(v.co) * K) for v in me.vertices]
            bone = names[o.vertex_groups[0].index] if o.vertex_groups else None
        for p in me.polygons:
            try:
                f = bm.faces.new([vs[i] for i in p.vertices])
            except ValueError:
                continue
            mname = me.materials[p.material_index].name if p.material_index < len(me.materials) and me.materials[p.material_index] else 'none'
            kk = (mname, isb)
            if kk not in keys:
                keys.append(kk)
            f[lay] = keys.index(kk)
        if not isb:
            gear.append({'name': o.name, 'node': bone, 'bm': bm})
    return body, gear, keys


def cls_of(key, hero):
    name, isb = key
    if hero and isb and name in UNI_KEYS:
        return UNI_KEYS[name]
    return E.mat_info(name)['cls']


# ------------------------------------------------------------------ póza a skryté plochy
def body_arrays(bm, jn):
    dl = bm.verts.layers.deform.active
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    n = len(bm.verts)
    J = np.zeros((n, 4), dtype=np.int64)
    W = np.zeros((n, 4))
    for v in bm.verts:
        ws = sorted(v[dl].items(), key=lambda t: -t[1])[:4]
        s = sum(w for _, w in ws)
        for q, (j, w) in enumerate(ws):
            J[v.index, q] = j
            W[v.index, q] = w / s if s > 0 else 0
        if s <= 0:
            J[v.index, 0] = jn.index('Chest')
            W[v.index, 0] = 1.0
    V = np.array([v.co[:] for v in bm.verts], dtype=np.float64).reshape(-1, 3)
    return V, J, W


def skin_points(V, J, W, SM):
    """Pózované body (m): vážený součet matic kostí (matice jsou v lokálních jednotkách, tj. K× menší než metry)."""
    P = np.zeros_like(V)
    h = np.concatenate([V / K, np.ones((len(V), 1))], axis=1)
    for q in range(4):
        m = SM[J[:, q]]
        P += W[:, q:q + 1] * np.einsum('nij,nj->ni', m, h)[:, :3]
    return P * K


def tri_arrays(bm):
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    tr = bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    lay = bm.faces.layers.int['mk']
    T = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int64).reshape(-1, 3)
    M = np.array([f[lay] for f in bm.faces], dtype=np.int64)
    return T, M


def cone_dirs(n, k=8, deg=CONE):
    t, b, nn = E.basis(n)
    out = []
    ct0 = math.cos(math.radians(deg))
    for i in range(k):
        ct = 1 - (i + 0.5) / k * (1 - ct0)
        st = math.sqrt(1 - ct * ct)
        ph = i * 2.399963
        out.append(t * (st * math.cos(ph)) + b * (st * math.sin(ph)) + nn * ct)
    return out


def hidden_faces(bm, Pw, bvh, dist):
    """Indexy ploch bmeshe, jejichž všechny paprsky (kužel kolem normály) zasáhnou bvh do dist. Pw = pózované vrcholy podle indexu."""
    bm.verts.index_update()
    bm.faces.ensure_lookup_table()
    kill = []
    for f in bm.faces:
        vi = [v.index for v in f.verts]
        pts = Pw[vi]
        if len(vi) < 3:
            continue
        n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        ln = np.linalg.norm(n)
        if ln < 1e-12:
            kill.append(f)
            continue
        nv = Vector(n / ln)
        c = pts.mean(0)
        samples = [Vector(c)] + [Vector(c * 0.4 + p * 0.6) for p in pts[:3]]
        dirs = cone_dirs(nv)
        hid = True
        for sp in samples:
            o = sp + nv * 0.004
            for d in dirs:
                if bvh.ray_cast(o, d, dist)[0] is None:
                    hid = False
                    break
            if not hid:
                break
        if hid:
            kill.append(f)
    return kill


def bvh_of(chunks):
    verts, polys, off = [], [], 0
    for P, T in chunks:
        verts.extend(Vector(p) for p in P)
        polys.extend(tuple(int(i) + off for i in t) for t in T)
        off += len(P)
    return BVHTree.FromPolygons(verts, polys, epsilon=0.0)


def gear_posed(g, SM, jn):
    bm = g['bm']
    bm.verts.index_update()
    V = np.array([v.co[:] for v in bm.verts], dtype=np.float64).reshape(-1, 3)
    j = jn.index(g['node'])
    J = np.full((len(V), 4), j, dtype=np.int64)
    W = np.zeros((len(V), 4))
    W[:, 0] = 1.0
    return skin_points(V, J, W, SM)


def gear_tris(g):
    bm = g['bm']
    bm.verts.index_update()
    T = []
    for f in bm.faces:
        vi = [v.index for v in f.verts]
        for i in range(1, len(vi) - 1):
            T.append((vi[0], vi[i], vi[i + 1]))
    return np.array(T, dtype=np.int64).reshape(-1, 3)


def body_tris_plain(bm):
    bm.verts.index_update()
    T = []
    for f in bm.faces:
        vi = [v.index for v in f.verts]
        for i in range(1, len(vi) - 1):
            T.append((vi[0], vi[i], vi[i + 1]))
    return np.array(T, dtype=np.int64).reshape(-1, 3)


def tris_of(bm):
    return sum(len(f.verts) - 2 for f in bm.faces)


def delete_faces(bm, kill):
    if kill:
        bmesh.ops.delete(bm, geom=kill, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')


# ------------------------------------------------------------------ decimace těla (váhy se zachovají)
def decimate_body(bm, ratio, jn):
    me = bpy.data.meshes.new('dec')
    bm.to_mesh(me)
    lay = bm.faces.layers.int['mk']
    me.attributes.new('mkk', 'INT', 'FACE')
    me.attributes['mkk'].data.foreach_set('value', [f[lay] for f in bm.faces])
    ob = bpy.data.objects.new('dec', me)
    for n in jn:
        ob.vertex_groups.new(name=n)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('d', 'DECIMATE')
    md.decimate_type = 'COLLAPSE'
    md.ratio = max(0.05, min(1.0, ratio))
    md.use_collapse_triangulate = True
    md.use_symmetry = True
    md.symmetry_axis = 'X'
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me2 = bpy.data.meshes.new_from_object(ev)
    nb = bmesh.new()
    nb.from_mesh(me2)
    dl = nb.verts.layers.deform.verify()
    l2 = nb.faces.layers.int.new('mk')
    att = me2.attributes['mkk']
    for f, d in zip(nb.faces, att.data):
        f[l2] = d.value
    bad = 0
    for v in nb.verts:   # kontrola: váhy musí přežít decimaci
        if not v[dl]:
            bad += 1
    bpy.context.scene.collection.objects.unlink(ob)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(me2)
    return nb, bad


def fix_body_weights(bm, jn):
    """Vrcholy bez vah (po decimaci) dostanou váhy nejbližšího vrcholu s vahami, ostatní se normalizují na max 4 kosti."""
    dl = bm.verts.layers.deform.verify()
    have = [v for v in bm.verts if v[dl]]
    if not have:
        raise RuntimeError('decimace zničila váhy')
    for v in bm.verts:
        if not v[dl]:
            n = min(have, key=lambda h: (h.co - v.co).length_squared)
            for j, w in n[dl].items():
                v[dl][j] = w
        ws = sorted(v[dl].items(), key=lambda t: -t[1])[:4]
        s = sum(w for _, w in ws) or 1.0
        for j in list(v[dl].keys()):
            del v[dl][j]
        for j, w in ws:
            v[dl][j] = w / s


# ------------------------------------------------------------------ finální data
def final_arrays(body, gear, keys, jn, SM, hero):
    """Slepí tělo a výstroj: klidové a pózované polohy, kosti a váhy po vrcholech, trojúhelníky s klíčem materiálu a příznakem těla."""
    Vr, Vp, J, W, T, M = [], [], [], [], [], []
    off = 0
    bV, bJ, bW = body_arrays(body, jn)
    bT, bM = tri_arrays(body)
    bP = skin_points(bV, bJ, bW, SM)
    Vr.append(bV)
    Vp.append(bP)
    J.append(bJ)
    W.append(bW)
    T.append(bT + off)
    M.append(bM)
    off += len(bV)
    for g in gear:
        bm = g['bm']
        T_, M_ = tri_arrays(bm)
        V = np.array([v.co[:] for v in bm.verts], dtype=np.float64).reshape(-1, 3)
        j = jn.index(g['node'])
        Jg = np.zeros((len(V), 4), dtype=np.int64)
        Jg[:] = j
        Wg = np.zeros((len(V), 4))
        Wg[:, 0] = 1.0
        Vr.append(V)
        Vp.append(skin_points(V, Jg, Wg, SM))
        J.append(Jg)
        W.append(Wg)
        T.append(T_ + off)
        M.append(M_)
        off += len(V)
    return np.vstack(Vr), np.vstack(Vp), np.vstack(J), np.vstack(W), np.vstack(T), np.concatenate(M)


def team_shade(f):
    g = (f[0] - 0.3) / 0.7
    v = int(round(164 + 57 * float(np.clip(g, 0, 1))))
    return (v, v, v)


def vcolor(key, hero, ao):
    name, isb = key
    cl = cls_of(key, hero)
    info = E.mat_info(name)
    if cl in ('uni1', 'uni2'):
        return team_shade(E.ao_factor(info, ao))
    return E.vertex_color(info, ao)


def build_prims(Vr, Vp, J, W, T, M, keys, hero):
    E.SMOOTH_DEG = SMOOTH
    cn_r, fn_r = E.corner_normals(Vr, T)
    cn_p, _ = E.corner_normals(Vp, T)
    E.SMOOTH_DEG = 180.0   # tělo: hladké normály po vrcholu (organický tvar, méně rozdvojených vrcholů)
    cn_rb, _ = E.corner_normals(Vr, T)
    cn_pb, _ = E.corner_normals(Vp, T)
    E.SMOOTH_DEG = SMOOTH
    isb = np.array([keys[m][1] for m in M])
    cn_r[isb] = cn_rb[isb]
    cn_p[isb] = cn_pb[isb]
    bvh = E.all_bvh({'a': {'V': Vp, 'T': T}})
    ao_cache = {}
    prims = {}
    for t in range(len(T)):
        key = keys[M[t]]
        cl = cls_of(key, hero)
        pr = prims.setdefault(cl, {'vmap': {}, 'P': [], 'N': [], 'C': [], 'J': [], 'W': [], 'I': []})
        for s in range(3):
            vi = int(T[t, s])
            p = Vp[vi]
            n = cn_p[t, s]
            pk = (round(p[0], 3), round(p[1], 3), round(p[2], 3), round(n[0] * 20), round(n[1] * 20), round(n[2] * 20))
            ao = ao_cache.get(pk)
            if ao is None:
                ao = E.ao_at(bvh, p, n)
                ao_cache[pk] = ao
            col = vcolor(key, hero, round(ao * 6) / 6)
            nr = cn_r[t, s]
            nq = (int(round(nr[0] * 127)), int(round(nr[1] * 127)), int(round(nr[2] * 127)))
            vk = (vi, nq, col)
            j = pr['vmap'].get(vk)
            if j is None:
                j = len(pr['P'])
                pr['vmap'][vk] = j
                pr['P'].append(Vr[vi] / K)   # zpět do lokálních jednotek originálu (uzel meshe má měřítko 100)
                pr['N'].append(nq)
                pr['C'].append(col)
                pr['J'].append(J[vi])
                pr['W'].append(W[vi])
            pr['I'].append(j)
    return prims


def quant_weights(W):
    """uint8 normalizované váhy se součtem přesně 255."""
    Wq = np.round(W * 255).astype(np.int64)
    for i in range(len(Wq)):
        d = 255 - Wq[i].sum()
        if d:
            Wq[i, int(np.argmax(Wq[i]))] += d
    return Wq.astype(np.uint8)


# ------------------------------------------------------------------ animace
def prune_keys(t, v, path):
    """Greedy odstranění klíčů, které lineární interpolace sousedů nahradí v toleranci (rotace 0,12°, posun 0,05 mm, škálování 1e-3)."""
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
    tol = {'rotation': math.radians(0.12), 'translation': 5e-6, 'scale': 1e-3}[path]
    changed = True
    while changed:
        changed = False
        best = None
        for k in range(1, len(keep) - 1):
            i0, i, i1 = keep[k - 1], keep[k], keep[k + 1]
            e = max(err(i0, i1, j) for j in range(i0 + 1, i1)) if i1 - i0 > 1 else 0.0
            e = max(e, err(i0, i1, i))
            if e <= tol and (best is None or e < best[0]):
                best = (e, k)
        if best:
            keep.pop(best[1])
            changed = True
    return t[keep], v[keep]


def compact_anims(js, buf, only=None):
    """Zhutněné klipy: [{name, channels:[(node, path, times, values)]}]."""
    nodes = js['nodes']
    out = []
    stat = {'orig_ch': 0, 'kept': 0, 'const': 0, 'dropped': 0, 'keys_in': 0, 'keys_out': 0}
    for a in js['animations']:
        if only and a['name'].split('|')[-1] not in only:
            continue
        chs = []
        for c in a['channels']:
            smp = a['samplers'][c['sampler']]
            t = acc_data(js, buf, smp['input'])[:, 0]
            v = acc_data(js, buf, smp['output'])
            node = c['target']['node']
            path = c['target']['path']
            nd = nodes[node]
            rest = np.array(nd.get(path, {'translation': [0, 0, 0], 'rotation': [0, 0, 0, 1], 'scale': [1, 1, 1]}[path]))
            stat['orig_ch'] += 1
            stat['keys_in'] += len(t)
            eps = {'translation': 1e-6, 'rotation': 2e-4, 'scale': 2e-3}[path]
            const = np.abs(v - v[0]).max() <= eps
            if const:
                same = np.abs(v[0] - rest).max() <= eps
                if path == 'rotation':   # q a −q jsou stejná rotace
                    same = same or np.abs(-v[0] - rest).max() <= eps
                if same:
                    stat['dropped'] += 1
                    continue
                t = np.array([0.0, t[-1]])
                v = np.vstack([v[0], v[0]])
                stat['const'] += 1
            elif path == 'scale' and np.abs(v - 1).max() <= 2e-2:   # jako ugPrepSkin: stopy škálování blízké 1 hra zahazuje
                stat['dropped'] += 1
                continue
            else:
                t, v = prune_keys(t, v, path)
            stat['kept'] += 1
            stat['keys_out'] += len(t)
            chs.append((node, path, t.astype(np.float32), v))
        out.append({'name': a['name'], 'channels': chs})
    return out, stat


# ------------------------------------------------------------------ zápis GLB
def write_glb(path, js0, buf0, prims, anims, extras, glow_color):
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

    order = [c for c in ('team', 'vc', 'glow', 'uni1', 'uni2') if c in prims]
    prs = []
    for cl in order:
        d = prims[cl]
        P = np.array([[p[0], p[2], -p[1]] for p in d['P']], dtype=np.float32)   # Blender (x, y, z) -> glTF (x, z, -y)
        N = np.array([[n[0], n[2], -n[1]] for n in d['N']], dtype=np.float64)
        Np = np.zeros((len(N), 4), dtype=np.int8)
        Np[:, :3] = np.round(N).astype(np.int8)
        C = np.zeros((len(d['C']), 4), dtype=np.uint8)
        C[:, :3] = d['C']
        C[:, 3] = 255
        Jn = np.array(d['J'], dtype=np.uint8)
        Wq = quant_weights(np.array(d['W']))
        I = np.array(d['I'], dtype=np.uint16 if len(P) <= 65535 else np.uint32)
        ap = add(P.tobytes(), 34962, len(P), 5126, 'VEC3', {'min': [float(x) for x in P.min(0)], 'max': [float(x) for x in P.max(0)]})
        an = add(Np.tobytes(), 34962, len(P), 5120, 'VEC3', {'normalized': True}, stride=4)
        ac = add(C.tobytes(), 34962, len(P), 5121, 'VEC4', {'normalized': True})
        aj = add(Jn.tobytes(), 34962, len(P), 5121, 'VEC4')
        aw = add(Wq.tobytes(), 34962, len(P), 5121, 'VEC4', {'normalized': True})
        ai = add(I.tobytes(), 34963, len(I), 5125 if len(P) > 65535 else 5123, 'SCALAR')
        prs.append({'attributes': {'POSITION': ap, 'NORMAL': an, 'COLOR_0': ac, 'JOINTS_0': aj, 'WEIGHTS_0': aw}, 'indices': ai, 'material': order.index(cl)})
    # inverse bind matice z originálu
    ibm = acc_data(js0, buf0, js0['skins'][0]['inverseBindMatrices']).astype(np.float32)
    a_ibm = add(ibm.tobytes(), None, len(ibm), 5126, 'MAT4')
    # animace: všechna data v jednom bufferView, accessory jen s byteOffset (malý JSON)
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
            tk = (t.tobytes())
            if tk not in tcache:
                tcache[tk] = aadd(t.tobytes(), len(t), 5126, 'SCALAR', {'min': [float(t.min())], 'max': [float(t.max())]})
            if pathn == 'rotation':
                q = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)
                qi = np.clip(np.round(q * 32767), -32767, 32767).astype(np.int16)
                ao_ = aadd(qi.tobytes(), len(qi), 5122, 'VEC4', {'normalized': True})
            else:
                ao_ = aadd(v.astype(np.float32).tobytes(), len(v), 5126, 'VEC3')
            samplers.append({'input': tcache[tk], 'output': ao_})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': node, 'path': pathn}})
        animations.append({'name': an['name'], 'samplers': samplers, 'channels': channels})
    views[av] = {'buffer': 0, 'byteOffset': abase, 'byteLength': len(abuf)}
    chunks.extend(abuf)
    nodes = [dict(n) for n in js0['nodes'][:81]]
    mesh_node = {'name': 'inf_mesh', 'translation': [0.0, 0.0, 0.0], 'rotation': [-0.7071068, 0.0, 0.0, 0.7071068], 'scale': [100.0, 100.0, 100.0], 'mesh': 0, 'skin': 0}
    nodes.append(mesh_node)
    nodes[0] = dict(nodes[0])
    nodes[0]['children'] = [1, 81]
    materials = []
    for cl in order:
        m = {'name': cl, 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': 0.8}}
        if cl == 'glow':
            m['emissiveFactor'] = [round(float(x), 3) for x in glow_color]
        materials.append(m)
    sk = dict(js0['skins'][0])
    sk['inverseBindMatrices'] = a_ibm
    js = {'asset': {'version': '2.0', 'generator': 'Blender + vlastni export (tools/blender/armada/export_inf.py)', 'copyright': 'Pavel X. Rakusan'},
          'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'],
          'scene': 0, 'scenes': [{'name': 'Root Scene', 'nodes': [0], 'extras': extras}], 'nodes': nodes,
          'meshes': [{'name': extras['name'], 'primitives': prs}], 'skins': [sk], 'animations': animations,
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


# ------------------------------------------------------------------ jeden typ
CLIP_SET = None


def export(typ, outdir):
    global CLIP_SET
    t0 = time.time()
    js0, buf0 = load_src()
    jn = [js0['nodes'][i]['name'] for i in js0['skins'][0]['joints']]
    hero = typ == 'hero'
    mod, model, sc = build(typ)
    src_tris = model.stats()['tris']
    SM = pose_matrices(model, jn)
    body, gear, keys = collect(model, jn, hero)
    raw_body, raw_gear = tris_of(body), sum(tris_of(g['bm']) for g in gear)
    # čištění: svaření bodů (tělo napříč původními meshi), degenerované plochy
    body_v = list(body.verts)
    bmesh.ops.remove_doubles(body, verts=body_v, dist=1e-4)
    bmesh.ops.dissolve_degenerate(body, edges=body.edges, dist=1e-6)
    for g in gear:
        bmesh.ops.remove_doubles(g['bm'], verts=g['bm'].verts, dist=1e-4)
        bmesh.ops.dissolve_degenerate(g['bm'], edges=g['bm'].edges, dist=1e-6)
    # skryté plochy: tělo pod výstrojí (paprsky na BVH výstroje), zadní strany výstroje (BVH všeho)
    bV, bJ, bW = body_arrays(body, jn)
    bP = skin_points(bV, bJ, bW, SM)
    gP = [gear_posed(g, SM, jn) for g in gear]
    gT = [gear_tris(g) for g in gear]
    bvh_g = bvh_of(list(zip(gP, gT)))
    kill_b = hidden_faces(body, bP, bvh_g, HID_BODY)
    delete_faces(body, kill_b)
    bV, bJ, bW = body_arrays(body, jn)
    bP = skin_points(bV, bJ, bW, SM)
    bvh_all = bvh_of([(bP, body_tris_plain(body))] + list(zip(gP, gT)))
    gone_g = 0
    for g, P in zip(gear, gP):
        k = hidden_faces(g['bm'], P, bvh_all, HID_GEAR)
        gone_g += len(k)
        delete_faces(g['bm'], k)
    for g in gear:
        bmesh.ops.delete(g['bm'], geom=[v for v in g['bm'].verts if not v.link_faces], context='VERTS')
    gear = [g for g in gear if len(g['bm'].faces)]
    after_hidden = (tris_of(body), sum(tris_of(g['bm']) for g in gear))
    # decimace: výstroj (E.simplify, chráněné díly zůstanou), tělo podle zbytku rozpočtu
    log = {}
    gtri = after_hidden[1]
    btri = after_hidden[0]
    gear_goal = min(gtri, 3300)
    body_goal = GOAL - gear_goal
    if btri > body_goal:
        body, bad = decimate_body(body, body_goal / btri, jn)
        fix_body_weights(body, jn)
        log['body_nowt'] = bad
    gparts = [{'name': g['name'], 'node': g['node'], 'bm': g['bm']} for g in gear]
    if gtri > gear_goal:
        E.simplify(gparts, [k[0] for k in keys], gear_goal, log, typ)
    gear = gparts
    # pokud pořád přesahuje, zdecimuj tělo ještě trochu
    for it in range(4):
        tot = tris_of(body) + sum(tris_of(g['bm']) for g in gear)
        if tot <= GOAL:
            break
        nb, bad = decimate_body(body, max(0.3, (tris_of(body) - (tot - GOAL) - 20) / tris_of(body)), jn)
        body = nb
        fix_body_weights(body, jn)
    Vr, Vp, J, W, T, M = final_arrays(body, gear, keys, jn, SM, hero)
    tris = len(T)
    prims = build_prims(Vr, Vp, J, W, T, M, keys, hero)
    # barva světla (průměr optiky)
    used = [E.mat_info(keys[m][0])['c0'] for m in set(M.tolist()) if E.mat_info(keys[m][0])['cls'] == 'glow']
    glow = np.clip(np.mean(used, axis=0) if used else (0.114, 0.552, 0.687), 0, 1)
    anims, ast = compact_anims(js0, buf0, CLIP_SET)
    lo, hi = Vr.min(0), Vr.max(0)
    plo, phi = Vp.min(0), Vp.max(0)
    F = model.F
    bind_h = float(hi[1] - lo[1])   # výška modelu je podél lokální osy −Y meshe originálu (uzel meshe je otočený o −90° kolem X)
    mz = model.nodes['usti'].location if 'usti' in model.nodes else None
    ext = {'name': 'inf_' + typ, 'front': '+z', 'units': 'm (soldier.glb: uzel meshe a kostry měřítko 100)', 'rootBone': 'Chest', 'F': round(F, 4),
           'bind_height_m': round(bind_h, 3), 'game_h_m': round(bind_h * F, 3)}
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, 'inf_' + typ + '.glb')
    js = write_glb(path, js0, buf0, prims, anims, ext, glow)
    data = open(path, 'rb').read()
    clip_names = [a['name'] for a in js['animations']]
    info = {
        'file': 'inf_' + typ + '.glb', 'unit': typ, 'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data), 'triangles': tris,
        'source_triangles': src_tris, 'front': '+z', 'skinned': True, 'rootBone': 'Chest',
        'bones': jn, 'clips': clip_names, 'quantized': True,
        'materials': [m['name'] for m in js['materials']],
        'team_materials': ['team'], 'glow_materials': ['glow'], 'uniform_materials': [m['name'] for m in js['materials'] if m['name'].startswith('uni')],
        'glow_color_linear': [round(float(x), 3) for x in glow],
        'bind_height_m': ext['bind_height_m'], 'height_idle_gun_m': round(float(phi[1] - plo[1]) * F, 3), 'F': ext['F'], 'game_h_m': ext['game_h_m'],
        'bind_bbox_m': {'min': [round(float(x), 3) for x in lo], 'max': [round(float(x), 3) for x in hi], 'axes': 'Blender (x, y, z), předek -y, nahoru z, T-póza'},
        'muzzle_idle_gun_m': ([round(float(mz[0]), 3), round(float(mz[2]), 3), round(float(-mz[1]), 3)] if mz is not None else None),
        'weapon_in_model': True,
        'author': 'Pavel X. Rakušan, vlastní model (Blender, skripty tools/blender/armada); tělo a kostra z assets/models/soldier.glb (viz MANIFEST.json), animace opsané ze soldier.glb',
        'license': '© 2026 Pavel X. Rakušan, vlastní dílo pro hru; tělo a animace soldier.glb: licence viz assets/models/MANIFEST.json',
        'stages': {'raw_body': raw_body, 'raw_gear': raw_gear, 'after_hidden_body': after_hidden[0], 'after_hidden_gear': after_hidden[1], 'hidden_gear_removed': gone_g, **log},
        'anim': ast, 'sec': round(time.time() - t0, 1)}
    os.makedirs(CACHE, exist_ok=True)
    with open(os.path.join(CACHE, f'inf_{typ}.json'), 'w') as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print('EXPORT', typ, json.dumps({k: info[k] for k in ('triangles', 'size', 'stages', 'anim', 'game_h_m', 'sec')}, ensure_ascii=False))
    if len(data) > MAX_FILE:
        print('VAROVANI', typ, 'soubor', len(data), '> 400 kB')
    if tris > BUDGET:
        print('VAROVANI', typ, 'trojúhelníků', tris, '>', BUDGET)
    return info


def manifest(outdir, types):
    p = os.path.join(outdir, 'MANIFEST_inf.json')
    cur = json.load(open(p)) if os.path.exists(p) else {'files': []}
    by = {f['unit']: f for f in cur.get('files', [])}
    for t in types:
        q = os.path.join(CACHE, f'inf_{t}.json')
        g = os.path.join(outdir, f'inf_{t}.glb')
        if not (os.path.exists(q) and os.path.exists(g)):
            continue
        info = json.load(open(q))
        if hashlib.sha256(open(g, 'rb').read()).hexdigest() != info['sha256']:
            continue
        for k in ('sec', 'stages', 'source_size_m'):
            info.pop(k, None)
        by[t] = info
    files = [by[t] for t in TYPES if t in by]
    mf = {
        'generated': time.strftime('%Y-%m-%d'),
        'note': ('Pěchota Armády v3 (skinned): jeden SkinnedMesh na typ na kostře soldier.glb (62 kostí, stejná jména, IBM a uzly; klipy zhutněné ze soldier.glb: '
                 'Idle_Gun, Walk, Run, Run_Shoot, Idle_Gun_Shoot, Death a všechny ostatní). Primitivy team (COLOR_0 = šedý odstín × týmová barva), vc (skutečné barvy, sRGB), '
                 'glow (optika), u hrdiny uni1/uni2 (oblek, šedý odstín × barva uniformy podle varianty). Zbraň je součástí modelu (kost Wrist.R). '
                 'Vrcholy v jednotkách originálu soldier.glb (uzel meshe má měřítko 100 a rotaci −90° X jako originál), hra škáluje na game_h_m. '
                 'Vyrobil tools/blender/armada/export_inf.py.'),
        'files': files}
    with open(p, 'w') as f:
        json.dump(mf, f, ensure_ascii=False, indent=2)
    print('MANIFEST_inf', len(files), 'souborů,', sum(x['size'] for x in files), 'B')


# ------------------------------------------------------------------ kontrola a pózy
def check_glb(typ, outdir):
    """Znovu načte GLB (vlastní parser) a porovná kosti, klipy a trojúhelníky se soldier.glb."""
    path = os.path.join(outdir, 'inf_' + typ + '.glb')
    d = open(path, 'rb').read()
    jl = struct.unpack('<I', d[12:16])[0]
    js = json.loads(d[20:20 + jl])
    o = 20 + jl
    bl = struct.unpack('<I', d[o:o + 4])[0]
    buf = d[o + 8:o + 8 + bl]
    js0, _ = load_src()
    err = []
    jn = [js['nodes'][i]['name'] for i in js['skins'][0]['joints']]
    jn0 = [js0['nodes'][i]['name'] for i in js0['skins'][0]['joints']]
    if jn != jn0:
        err.append('kosti se liší')
    if [n['name'] for n in js['nodes'][:81]] != [n['name'] for n in js0['nodes'][:81]]:
        err.append('uzly se liší')
    n0 = [a['name'] for a in js0['animations']]
    if not all(a['name'] in n0 for a in js['animations']) or not all(('CharacterArmature|' + c) in [a['name'] for a in js['animations']] for c in CLIPS_GAME):
        err.append('klipy nejsou podmnožina soldier.glb nebo chybí herní')
    tris = 0
    for p in js['meshes'][0]['primitives']:
        n = js['accessors'][p['indices']]['count']
        tris += n // 3
        mx = acc_data(js, buf, p['indices']).max()
        if mx >= js['accessors'][p['attributes']['POSITION']]['count']:
            err.append('index mimo')
        Wt = acc_data(js, buf, p['attributes']['WEIGHTS_0']) / 255
        if np.abs(Wt.sum(1) - 1).max() > 0.01:
            err.append('váhy nesčítají 1')
    return tris, err, len(d)


def render_poses(typ, outdir):
    """Načte vyexportovaný GLB do Blenderu a vyrenderuje pózy (Idle_Gun, Run uprostřed, střelba, Death na konci) zepředu a zezadu."""
    bpy.ops.wm.open_mainfile(filepath=R.LIB)
    sc = bpy.data.scenes.new('poses')
    try:
        bpy.context.window_manager.windows[0].scene = sc
    except Exception:
        pass
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(outdir, 'inf_' + typ + '.glb'))
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == 'ARMATURE')
    for o in list(new):   # importér přidává tvary kostí (Icosphere), ty se nerenderují
        if o.name.startswith('Icosphere'):
            bpy.data.objects.remove(o)
            new.remove(o)
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        sc.collection.objects.link(o)
    meshes = [o for o in new if o.type == 'MESH']
    team = (0.80, 0.16, 0.08)
    for o in meshes:
        for s in o.material_slots:
            m = s.material
            nm = m.name.split('.')[0]
            m.use_nodes = True
            nt = m.node_tree
            for n in list(nt.nodes):
                nt.nodes.remove(n)
            out = nt.nodes.new('ShaderNodeOutputMaterial')
            bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
            bs.inputs['Roughness'].default_value = 0.7
            at = nt.nodes.new('ShaderNodeAttribute')
            at.attribute_name = 'Color'
            nt.links.new(bs.inputs['Base Color'], at.outputs['Color'])
            if nm == 'team' or nm.startswith('uni'):
                mx = nt.nodes.new('ShaderNodeMix')
                mx.data_type = 'RGBA'
                mx.blend_type = 'MULTIPLY'
                mx.inputs['Factor'].default_value = 1.0
                mx.inputs['B'].default_value = (*team, 1) if nm == 'team' else (0.35, 0.40, 0.25, 1)
                nt.links.new(mx.inputs['A'], at.outputs['Color'])
                nt.links.new(bs.inputs['Base Color'], mx.outputs['Result'])
            if nm == 'glow':
                nt.links.new(bs.inputs['Emission Color'], at.outputs['Color'])
                bs.inputs['Emission Strength'].default_value = 1.5
            nt.links.new(out.inputs['Surface'], bs.outputs['BSDF'])
    acts = {a.name.split('|')[-1]: a for a in bpy.data.actions}
    fps = sc.render.fps
    # pózy: (klip, podíl délky)
    plan = [('Idle_Gun', 0.0), ('Run', 0.5), ('Run_Shoot', 0.5), ('Death', 1.0)]
    bpy.context.view_layer.update()
    cam = R.stage(sc, 4, Vector((0, 0, 0.9)))
    sc.cycles.samples = 16
    sc.render.resolution_x, sc.render.resolution_y = 600, 600
    sc.render.resolution_percentage = 100
    outs = {'a': [], 'b': []}
    for nm, frac in plan:
        act = acts[nm]
        arm.animation_data_create()
        arm.animation_data.action = act
        f0, f1 = act.frame_range
        sc.frame_set(int(f0) + 3)   # vynutí přepočet póz po výměně klipu
        bpy.context.view_layer.update()
        sc.frame_set(int(round(f0 + (f1 - f0) * frac)))
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        lo = Vector((1e9,) * 3)
        hi = Vector((-1e9,) * 3)
        for o in meshes:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            for v in me.vertices:
                w = o.matrix_world @ v.co
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
            ev.to_mesh_clear()
        c = (lo + hi) / 2
        for view, az in (('a', -35), ('b', 150)):
            R.aim(cam, Vector((c.x, c.y, max(c.z, 0.8))), 0.95, az, 14, 55)
            p = os.path.join(CACHE, f'_ip_{typ}_{view}_{nm}.png')
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True, scene=sc.name)
            outs[view].append(p)
    R.sheet(outs['a'], os.path.join(CACHE, f'inf_{typ}_poses.png'))
    R.sheet(outs['b'], os.path.join(CACHE, f'inf_{typ}_poses_b.png'))
    print('POSES', os.path.join(CACHE, f'inf_{typ}_poses.png'))


def main():
    args = sys.argv[1:]
    if '--' in sys.argv:
        args = sys.argv[sys.argv.index('--') + 1:]
    outdir = OUTDIR
    if '--out' in args:
        i = args.index('--out')
        outdir = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    flags = [a for a in args if a.startswith('--')]
    types = [a for a in args if not a.startswith('--')]
    if '--all' in flags:
        types = TYPES
    global CLIP_SET
    cl = [a for a in flags if a.startswith('--clips=')]
    mode = cl[0].split('=')[1] if cl else 'game'
    CLIP_SET = {'all': None, 'game': set(CLIPS_GAME), 'game+': set(CLIPS_GAME + CLIPS_EXTRA)}[mode]
    for t in types:
        if t not in TYPES:
            raise SystemExit('neznámý typ ' + t)
    os.makedirs(CACHE, exist_ok=True)
    for t in types:
        export(t, outdir)
        tris, err, size = check_glb(t, outdir)
        print('KONTROLA', t, 'tris', tris, 'bytes', size, 'chyby', err)
        if '--poses' in flags:
            render_poses(t, outdir)
    manifest(outdir, types)


if __name__ == '__main__':
    main()
