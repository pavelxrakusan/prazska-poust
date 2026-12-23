"""Export herních GLB z modelů Armády v3 (headless bpy).

    .cache/bpyenv/bin/python tools/blender/armada/export_glb.py [typ …|--all] [--manifest] [--stats] [--out DIR]

Pro každý typ postaví model ze zdrojového skriptu (jako render.py), aplikuje modifikátory, sloučí díly do jednoho meshe na
uzel (body, head, spin*, …; prázdné uzly usti* zůstanou bez meshe), zjednoduší model na herní rozpočet a uloží
assets/models/armada/<typ>.glb. Formát jako assets/models/tank_v2/tank_v2.glb: předek +z, metry, uzly na kořeni scény
s translation = pivot (světová poloha uzlu), POSITION float32, NORMAL int8 (KHR_mesh_quantization), COLOR_0 uint8 sRGB,
bez UV a textur. Materiály jen: team (COLOR_0 = světlý šedý odstín, hra ho přebarví týmovou barvou), glow (optika a světla,
COLOR_0 = jejich barva) a vc (vše ostatní, skutečné barvy). Osy: glTF = (x, z, −y) z Blenderu (předek −Y → +Z).

Barvy materiálů t2_* se zapečou do vrcholů: rampa šumu (světlý konec) × rampa ambientní okluze, okluze se zde spočítá
paprsky přes celý model (vzdálenost 0,35 m jako v materiálu). Barvy se NEZTMAVUJÍ: soubor má stejnou konvenci jako tank_v2.glb
(hra je u htank násobí vcK 0,6 a míchá vcTeam 0,5; stejné hodnoty platí pro celou armádu, ladí se na jednom místě v js/50).

Zjednodušení (po dílech, aby se nezničila drobná optika a týmové plochy): sloučení bodů, rozpuštění souběžných ploch
(po materiálech), odstranění skrytých ploch (z každého bodu plochy ven jsou všechny směry zakryté do 0,6 m) a ploch
dotýkajících se země zespodu, a teprve pak Decimate (collapse) velkých dílů, dokud se model nevejde do rozpočtu.
MANIFEST.json se skládá z .cache/armada/glb_<typ>.json (--manifest, automaticky po --all).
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

OUTDIR = os.path.join(ROOT, 'assets/models/armada')
CACHE = os.path.join(ROOT, '.cache/armada')
GROUPS = ['vozidla', 'vozidla2', 'letectvo', 'budovy']
BUDGET = {}
for t in 'tank apc arty aav scout raider mech harv'.split():
    BUDGET[t] = 6000
for t in 'heli hcarrier strike recon'.split():
    BUDGET[t] = 6000
BUDGET['drone'] = 4000
for t in 'mg rturret aa'.split():
    BUDGET[t] = 4000
for t in 'barracks refinery factory radar repair heliport airbase power dorm pump depot silo'.split():
    BUDGET[t] = 9000
BUDGET['hq'] = 12000
TYPES = list(BUDGET)
AO_DIST = 0.35
HIDE_DIST = 0.6
SMOOTH_DEG = 35.0
KEEP_PREFIX = ('team', 'svetlo', 'optika', 'antena', 'zam_opt', 'zam', 'pruh', 'senzor', 'maják', 'majak', 'vlajka', 'usti')
MAX_FILE = 400 * 1024
KEEP_BEVEL = False
QUANT_ABOVE = 360 * 1024   # větší soubor se přepíše s POSITION int16 (mm, měřítko 0,001 na uzlu)


def find_model(typ):
    for g in GROUPS:
        p = os.path.join(HERE, g, typ + '.py')
        if os.path.exists(p):
            return p
    raise SystemExit('chybí zdroj modelu ' + typ)


# ------------------------------------------------------------------ materiály
def srgb_enc(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


MATINFO = {}


def mat_info(name):
    """Třída (team/glow/vc) a barvy materiálu: lin0, lin1 = konce rampy šumu, ao = rampa okluze (p0,p1,c0,c1) nebo None."""
    if name in MATINFO:
        return MATINFO[name]
    m = bpy.data.materials.get(name)
    info = {'cls': 'vc', 'c0': np.array([0.5, 0.5, 0.5]), 'c1': np.array([0.5, 0.5, 0.5]), 'ao': None, 'name': name}
    if m is not None and m.node_tree:
        bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bc = np.array(bsdf.inputs['Base Color'].default_value[:3], dtype=np.float64)
            em = np.array(bsdf.inputs['Emission Color'].default_value[:3], dtype=np.float64)
            es = bsdf.inputs['Emission Strength'].default_value
            info['c0'] = info['c1'] = bc
            if es > 0:
                info['cls'] = 'glow'
                info['c0'] = info['c1'] = em
            elif 'team' in name or name == 'vlajka':
                info['cls'] = 'team'
            ramps = [n for n in m.node_tree.nodes if n.type == 'VALTORGB']
            noise = ao = None
            for r in ramps:
                src = [l.from_node.type for l in m.node_tree.links if l.to_node == r]
                if 'TEX_NOISE' in src:
                    noise = r
                elif 'AMBIENT_OCCLUSION' in src:
                    ao = r
            if noise is not None and bsdf.inputs['Base Color'].is_linked and info['cls'] != 'glow':
                el = noise.color_ramp.elements
                info['c0'] = np.array(el[0].color[:3], dtype=np.float64)
                info['c1'] = np.array(el[-1].color[:3], dtype=np.float64)
            if ao is not None and info['cls'] != 'glow':
                el = ao.color_ramp.elements
                info['ao'] = (el[0].position, el[-1].position, np.array(el[0].color[:3]), np.array(el[-1].color[:3]))
    elif m is not None:
        info['c0'] = info['c1'] = np.array(m.diffuse_color[:3], dtype=np.float64)
    MATINFO[name] = info
    return info


def ao_factor(info, ao):
    """Rampa okluze materiálu (0..1 → barva), nebo 1."""
    if info['ao'] is None:
        return np.ones(3)
    p0, p1, c0, c1 = info['ao']
    t = np.clip((ao - p0) / max(p1 - p0, 1e-6), 0, 1)
    return c0 + (c1 - c0) * t


def vertex_color(info, ao):
    """sRGB uint8 (r,g,b) pro daný materiál a okluzi (0 = zakryto, 1 = volno)."""
    f = ao_factor(info, ao)
    if info['cls'] == 'team':
        g = (f[0] - 0.3) / 0.7   # světlý šedý odstín 164–221 jako tank_v2
        v = int(round(164 + 57 * float(np.clip(g, 0, 1))))
        return (v, v, v)
    if info['cls'] == 'glow':
        c = srgb_enc(info['c0'])
    else:
        c = srgb_enc((info['c0'] + (info['c1'] - info['c0']) * 0.3) * f)
    return tuple(int(round(x * 255)) for x in c)


# ------------------------------------------------------------------ stavba modelu
def build(typ):
    bpy.ops.wm.open_mainfile(filepath=R.LIB)
    MATINFO.clear()
    sc = bpy.data.scenes.new('export')
    try:
        bpy.context.window_manager.windows[0].scene = sc
    except Exception:
        pass
    path = find_model(typ)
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
    return mod, model, kit, sc


def node_of(o, model, typ):
    p = o.parent
    while p is not None:
        for k, e in model.nodes.items():
            if e == p:
                return k
        p = p.parent
    return 'body'


def collect_parts(model, kit, typ, sc):
    """Díly modelu jako bmesh ve světových souřadnicích modelu (Z nahoru), s celočíselnou vrstvou mk = index materiálu."""
    for o in model.coll.objects:   # Bevel 8 mm je ve hře neviditelný a stál by ~35 % trojúhelníků; ostatní modifikátory se aplikují
        for md in o.modifiers:
            if md.type == 'BEVEL' and not KEEP_BEVEL:
                md.show_viewport = False
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    parts = []
    keys = []
    for o in model.coll.objects:
        if o.type != 'MESH':
            continue
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        if not me.polygons:
            bpy.data.meshes.remove(me)
            continue
        W = kit.mw(o)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.transform(bm, matrix=W, verts=bm.verts)
        if W.to_3x3().determinant() < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        lay = bm.faces.layers.int.new('mk')
        for f in bm.faces:
            mname = me.materials[f.material_index].name if f.material_index < len(me.materials) and me.materials[f.material_index] else 'none'
            if mname not in keys:
                keys.append(mname)
            f[lay] = keys.index(mname)
            f.material_index = f[lay]
        bpy.data.meshes.remove(me)
        parts.append({'name': kit.base(o), 'node': node_of(o, model, typ), 'bm': bm})
    return parts, keys


def tri_count(bm):
    return sum(len(f.verts) - 2 for f in bm.faces)


def clean(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    # duplicitní plochy (stejné vrcholy) pryč
    seen = set()
    dup = []
    for f in bm.faces:
        k = tuple(sorted(v.index for v in f.verts))
        if k in seen:
            dup.append(f)
        seen.add(k)
    if dup:
        bmesh.ops.delete(bm, geom=dup, context='FACES')
    bm.verts.index_update()
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.0), use_dissolve_boundaries=False, verts=bm.verts, edges=bm.edges, delimit={'MATERIAL'})
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')


HEMI = []
for i in range(14):   # směry v polokouli (z-nahoru je normála): spirála do 80° od normály
    ct = 1 - (i + 0.5) / 14 * (1 - math.cos(math.radians(80)))
    st = math.sqrt(1 - ct * ct)
    ph = i * 2.399963
    HEMI.append((st * math.cos(ph), st * math.sin(ph), ct))


def basis(n):
    n = Vector(n)
    t = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0))
    b = n.cross(t).normalized()
    t = b.cross(n)
    return t, b, n


def hemi_dirs(n):
    t, b, nn = basis(n)
    return [t * x + b * y + nn * z for x, y, z in HEMI]


def face_samples(f):
    vs = [v.co for v in f.verts]
    out = []
    for i in range(1, len(vs) - 1):
        a, b, c = vs[0], vs[i], vs[i + 1]
        k = int(min(6, max(1, math.ceil(max((b - a).length, (c - b).length, (a - c).length) / 0.3))))
        for u in range(k):
            for w in range(k - u):
                for (x, y) in (((u + 1 / 3) / k, (w + 1 / 3) / k), ((u + 2 / 3) / k, (w + 2 / 3) / k)):
                    if x + y <= 1.0:
                        out.append(a + (b - a) * x + (c - a) * y)
    return out


def remove_hidden(parts, ground):
    """Skryté plochy: všechny směry ven z plochy se do HIDE_DIST zakryjí geometrií stejného uzlu. Plochy ležící na zemi a mířící dolů pryč."""
    by_node = {}
    for p in parts:
        by_node.setdefault(p['node'], []).append(p)
    removed = 0
    for node, ps in by_node.items():
        verts, polys = [], []
        for p in ps:
            bm = p['bm']
            bm.verts.index_update()
            bm.verts.ensure_lookup_table()
            off = len(verts)
            verts.extend([v.co.copy() for v in bm.verts])
            for f in bm.faces:
                vi = [v.index + off for v in f.verts]
                for i in range(1, len(vi) - 1):
                    polys.append((vi[0], vi[i], vi[i + 1]))
        if not polys:
            continue
        bvh = BVHTree.FromPolygons(verts, polys, epsilon=0.0)
        for p in ps:
            bm = p['bm']
            kill = []
            for f in bm.faces:
                n = f.normal
                c = f.calc_center_median()
                if ground and n.z < -0.9 and all(v.co.z < 0.02 for v in f.verts):
                    kill.append(f)
                    continue
                if f.calc_area() < 1e-7:
                    kill.append(f)
                    continue
                hid = True
                dirs = hemi_dirs(n)
                samples = face_samples(f)   # vzorky po celé ploše: dlouhá úzká plocha je skrytá jen celá
                for sp in samples:
                    o = sp + n * 0.01
                    for d in dirs:
                        h = bvh.ray_cast(o, d, HIDE_DIST)
                        if h[0] is None:
                            hid = False
                            break
                    if not hid:
                        break
                if hid:
                    kill.append(f)
            if kill:
                removed += len(kill)
                bmesh.ops.delete(bm, geom=kill, context='FACES')
                bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    return removed


def bbox_of(bm):
    xs = [v.co for v in bm.verts]
    return Vector([min(c[i] for c in xs) for i in range(3)]), Vector([max(c[i] for c in xs) for i in range(3)])


def decimate(bm, ratio):
    """Collapse přes modifikátor na dočasném objektu; vrstva mk se zachová jako atribut. Když díl ztratí víc než 6 % rozměru
    (tenké tyče a hlavně), zkusí vyšší poměr."""
    lo0, hi0 = bbox_of(bm)
    d0 = hi0 - lo0
    lay = bm.faces.layers.int['mk']
    vals0 = [f[lay] for f in bm.faces]
    for attempt in range(4):
        me = bpy.data.meshes.new('dec')
        bm.to_mesh(me)
        me.attributes.new('mkk', 'INT', 'FACE')
        me.attributes['mkk'].data.foreach_set('value', vals0)
        ob = bpy.data.objects.new('dec', me)
        bpy.context.scene.collection.objects.link(ob)
        md = ob.modifiers.new('d', 'DECIMATE')
        md.decimate_type = 'COLLAPSE'
        md.ratio = max(0.02, min(1.0, ratio))
        md.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        me2 = bpy.data.meshes.new_from_object(ev)
        nb = bmesh.new()
        nb.from_mesh(me2)
        lay2 = nb.faces.layers.int.new('mk')
        att = me2.attributes.get('mkk')
        if att is None or len(att.data) != len(nb.faces):
            raise RuntimeError('decimate: atribut mk se nezachoval')
        for f, d in zip(nb.faces, att.data):
            f[lay2] = d.value
            f.material_index = d.value
        bpy.context.scene.collection.objects.unlink(ob)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        bpy.data.meshes.remove(me2)
        if len(nb.verts) == 0:
            ok = False
        else:
            lo1, hi1 = bbox_of(nb)
            d1 = hi1 - lo1
            ok = all(d1[i] >= d0[i] * 0.94 - 0.02 for i in range(3))
        if ok or ratio >= 0.95:
            return nb
        nb.free()
        ratio = min(1.0, ratio * 1.6 + 0.05)
    return nb


def pname(p, typ):
    n = p['name']
    return n[len(typ) + 1:] if n.startswith(typ + '_') else n


def protected(p, typ):
    return tri_count(p['bm']) <= 40 or pname(p, typ).startswith(KEEP_PREFIX)


def simplify(parts, keys, budget, log, typ):
    total = sum(tri_count(p['bm']) for p in parts)
    log['lossless'] = total
    if total <= budget:
        return
    prot = sum(tri_count(p['bm']) for p in parts if protected(p, typ))
    if prot >= budget * 0.9:
        raise RuntimeError('chráněné díly samy přesahují rozpočet: %d > %d' % (prot, budget))
    goal = budget * 0.98
    for it in range(5):
        cnt = []
        for p in parts:
            if protected(p, typ):
                continue
            lo_, hi_ = bbox_of(p['bm'])
            cnt.append((p, tri_count(p['bm']), max((hi_ - lo_).length, 0.1)))
        total = prot + sum(n for _, n, _ in cnt)
        if total <= budget:
            break
        # cíl na díl úměrný jeho velikosti (úhlopříčka obalového kvádru): drobné šrouby a nábojů se zjednoduší víc než plášť trupu
        lo, hi = 0.0, 5000.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if prot + sum(min(n, max(12.0, mid * d)) for _, n, d in cnt) > goal:
                hi = mid
            else:
                lo = mid
        for p, n, d in cnt:
            tgt = min(n, max(12.0, lo * d))
            if tgt < n * 0.98:
                nb = decimate(p['bm'], tgt / n)
                p['bm'].free()
                p['bm'] = nb
                clean_planar(nb)
        goal *= 0.97
        prot = sum(tri_count(p['bm']) for p in parts if protected(p, typ))
    log['decimated'] = True


def clean_planar(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')


# ------------------------------------------------------------------ finální data: trojúhelníky, normály, barvy
def part_arrays(parts, keys):
    """Pro každý uzel: pozice (světové), trojúhelníky, materiálový klíč na trojúhelník."""
    nodes = {}
    for p in parts:
        bm = p['bm']
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
        lay = bm.faces.layers.int['mk']
        bm.verts.index_update()
        bm.verts.ensure_lookup_table()
        V = np.array([v.co[:] for v in bm.verts], dtype=np.float64).reshape(-1, 3)
        T = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int64).reshape(-1, 3)
        M = np.array([f[lay] for f in bm.faces], dtype=np.int64)
        d = nodes.setdefault(p['node'], {'V': [], 'T': [], 'M': [], 'n': 0})
        d['T'].append(T + d['n'])
        d['V'].append(V)
        d['M'].append(M)
        d['n'] += len(V)
    out = {}
    for k, d in nodes.items():
        out[k] = {'V': np.vstack(d['V']), 'T': np.vstack(d['T']), 'M': np.concatenate(d['M'])}
    return out


def face_normals(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(b - a, c - a)
    ar = np.linalg.norm(n, axis=1)
    ok = ar > 1e-14
    n[ok] /= ar[ok, None]
    n[~ok] = (0, 0, 1)
    return n, ar / 2


def corner_normals(V, T):
    """Normály rohů: průměr (vážený plochou) normál ploch kolem vrcholu v úhlu SMOOTH_DEG od vlastní plochy."""
    fn, ar = face_normals(V, T)
    n_v = len(V)
    adj = [[] for _ in range(n_v)]
    for t, tri in enumerate(T):
        for v in tri:
            adj[v].append(t)
    cs = math.cos(math.radians(SMOOTH_DEG))
    cn = np.zeros((len(T), 3, 3))
    for t, tri in enumerate(T):
        for s, v in enumerate(tri):
            fl = adj[v]
            if len(fl) == 1:
                cn[t, s] = fn[t]
                continue
            fa = np.array(fl)
            sel = fa[(fn[fa] @ fn[t]) >= cs]
            nn = (fn[sel] * ar[sel, None]).sum(0)
            ln = np.linalg.norm(nn)
            cn[t, s] = nn / ln if ln > 1e-12 else fn[t]
    return cn, fn


def all_bvh(nodes):
    verts, polys = [], []
    off = 0
    for d in nodes.values():
        verts.extend(Vector(v) for v in d['V'])
        polys.extend(tuple(t + off) for t in d['T'])
        off += len(d['V'])
    return BVHTree.FromPolygons(verts, [tuple(int(i) for i in p) for p in polys], epsilon=0.0)


def build_prims(nodes, keys, bvh, pivots):
    """Pro každý uzel a třídu materiálu: svařené vrcholy (pozice relativní k pivotu, normála, barva) a indexy."""
    res = {}
    ao_cache = {}
    dirs_cache = {}
    for name, d in nodes.items():
        V, T, M = d['V'], d['T'], d['M']
        cn, fn = corner_normals(V, T)
        piv = np.array(pivots[name])
        prims = {}
        for cls in ('team', 'vc', 'glow'):
            sel = [i for i in range(len(T)) if mat_info(keys[M[i]])['cls'] == cls]
            if not sel:
                continue
            vmap = {}
            P, N, C, I = [], [], [], []
            for t in sel:
                info = mat_info(keys[M[t]])
                for s in range(3):
                    p = V[T[t, s]]
                    n = cn[t, s]
                    pk = (round(p[0], 4), round(p[1], 4), round(p[2], 4), round(n[0] * 100), round(n[1] * 100), round(n[2] * 100))
                    ao = ao_cache.get(pk)
                    if ao is None:
                        ao = ao_at(bvh, p, n)
                        ao_cache[pk] = ao
                    aoq = round(ao * 6) / 6
                    col = vertex_color(info, aoq)
                    nq = (int(round(n[0] * 127)), int(round(n[1] * 127)), int(round(n[2] * 127)))
                    key = (pk[:3], nq, col)
                    j = vmap.get(key)
                    if j is None:
                        j = len(P)
                        vmap[key] = j
                        P.append(p - piv)
                        N.append(nq)
                        C.append(col)
                    I.append(j)
            prims[cls] = {'P': np.array(P), 'N': np.array(N, dtype=np.int8), 'C': np.array(C, dtype=np.uint8), 'I': np.array(I)}
        res[name] = prims
    return res


def ao_at(bvh, p, n):
    n = Vector(n)
    o = Vector(p) + n * 0.012
    hit = 0
    for d in hemi_dirs(n):
        if bvh.ray_cast(o, d, AO_DIST)[0] is not None:
            hit += 1
    return 1 - hit / len(HEMI)


# ------------------------------------------------------------------ zápis glTF
def to_gltf(v):
    return [float(v[0]), float(v[2]), float(-v[1])]


def write_glb(path, prims_by_node, pivots, extras, glow_color, quant=False):
    chunks = bytearray()
    views, accs, meshes, nodes_json = [], [], [], []
    mats_used = []
    for nm in prims_by_node:
        for cls in prims_by_node[nm]:
            if cls not in mats_used:
                mats_used.append(cls)
    order = [c for c in ('team', 'vc', 'glow') if c in mats_used]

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

    scene_nodes = []
    for nm, piv in pivots.items():
        nd = {'name': nm}
        pr = prims_by_node.get(nm)
        if pr:
            prs = []
            for cls in order:
                if cls not in pr:
                    continue
                d = pr[cls]
                P = np.array([to_gltf(v) for v in d['P']], dtype=np.float32)
                N = np.array([to_gltf(v) for v in d['N'].astype(np.float64)], dtype=np.float64)
                N = np.round(N).astype(np.int8)
                Np = np.zeros((len(N), 4), dtype=np.int8)
                Np[:, :3] = N
                C = np.zeros((len(d['C']), 4), dtype=np.uint8)
                C[:, :3] = d['C']
                C[:, 3] = 255
                big = len(P) > 65535
                I = d['I'].astype(np.uint32 if big else np.uint16)
                if quant:   # int16 v milimetrech (stride 8), měřítko 0,001 je na uzlu; KHR_mesh_quantization
                    Q = np.round(P.astype(np.float64) * 1000)
                    if np.abs(Q).max() > 32767:
                        raise RuntimeError('kvantizace: souřadnice mimo ±32,7 m od pivotu uzlu ' + nm)
                    Q = Q.astype(np.int16)
                    Qp = np.zeros((len(Q), 4), dtype=np.int16)
                    Qp[:, :3] = Q
                    ap = add(Qp.tobytes(), 34962, len(P), 5122, 'VEC3', {'min': [int(x) for x in Q.min(0)], 'max': [int(x) for x in Q.max(0)]}, stride=8)
                else:
                    ap = add(P.tobytes(), 34962, len(P), 5126, 'VEC3', {'min': [float(x) for x in P.min(0)], 'max': [float(x) for x in P.max(0)]})
                an = add(Np.tobytes(), 34962, len(P), 5120, 'VEC3', {'normalized': True}, stride=4)
                ac = add(C.tobytes(), 34962, len(P), 5121, 'VEC4', {'normalized': True})
                ai = add(I.tobytes(), 34963, len(I), 5125 if big else 5123, 'SCALAR')
                prs.append({'attributes': {'POSITION': ap, 'NORMAL': an, 'COLOR_0': ac}, 'indices': ai, 'material': order.index(cls)})
            meshes.append({'name': nm, 'primitives': prs})
            nd['mesh'] = len(meshes) - 1
            if quant:
                nd['scale'] = [0.001, 0.001, 0.001]
        t = to_gltf(piv)
        if any(abs(x) > 1e-6 for x in t):
            nd['translation'] = [round(x, 4) for x in t]
        nodes_json.append(nd)
        scene_nodes.append(len(nodes_json) - 1)
    materials = []
    for cls in order:
        m = {'name': cls, 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': 0.8}}
        if cls == 'glow':
            m['emissiveFactor'] = [round(float(x), 3) for x in glow_color]
        materials.append(m)
    js = {'asset': {'version': '2.0', 'generator': 'Blender + vlastni export (tools/blender/armada/export_glb.py)', 'copyright': 'Pavel X. Rakusan'},
          'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'],
          'scene': 0, 'scenes': [{'nodes': scene_nodes, 'extras': extras}], 'nodes': nodes_json, 'meshes': meshes,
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
def export(typ, outdir):
    t0 = time.time()
    mod, model, kit, sc = build(typ)
    spec = mod.SPEC
    ground = spec.get('ground', True)
    src_stats = model.stats()
    parts, keys = collect_parts(model, kit, typ, sc)
    raw = sum(tri_count(p['bm']) for p in parts)
    for p in parts:
        clean(p['bm'])
    after_clean = sum(tri_count(p['bm']) for p in parts)
    hidden = remove_hidden(parts, ground)
    for p in parts:
        clean_planar(p['bm'])
    after_hidden = sum(tri_count(p['bm']) for p in parts)
    log = {}
    simplify(parts, keys, BUDGET[typ], log, typ)
    nodes = part_arrays(parts, keys)
    for p in parts:
        p['bm'].free()
    if ground:   # drobné zapuštění do země (≤ 12 cm, decimace posune vrcholy) srovnat na z = 0
        for d in nodes.values():
            z = d['V'][:, 2]
            z[(z < 0) & (z > -0.12)] = 0.0
    pivots = {}
    for k in model.nodes:
        pivots[k] = tuple(model.world(k))
    for k in nodes:
        pivots.setdefault(k, (0, 0, 0))
    bvh = all_bvh(nodes)
    prims = build_prims(nodes, keys, bvh, pivots)
    tris = sum(len(pr['I']) // 3 for n in prims.values() for pr in n.values())
    lo = np.min([d['V'].min(0) for d in nodes.values()], axis=0)
    hi = np.max([d['V'].max(0) for d in nodes.values()], axis=0)
    size = hi - lo
    glow_cols = [mat_info(k)['c0'] for k in keys if mat_info(k)['cls'] == 'glow']
    used_glow = []
    for nm, n in nodes.items():
        for mk in set(n['M'].tolist()):
            if mat_info(keys[mk])['cls'] == 'glow':
                used_glow.append(mat_info(keys[mk])['c0'])
    glow_color = np.mean(used_glow, axis=0) if used_glow else (0.114, 0.552, 0.687)
    glow_color = np.clip(glow_color, 0, 1)
    ext = {'front': '+z', 'length_m': round(float(size[1]), 2), 'width_m': round(float(size[0]), 2), 'height_m': round(float(size[2]), 2)}
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, typ + '.glb')
    js = write_glb(path, prims, pivots, ext, glow_color)
    quant = False
    if os.path.getsize(path) > QUANT_ABOVE or '--quant' in sys.argv:
        js = write_glb(path, prims, pivots, ext, glow_color, True)
        quant = True
    data = open(path, 'rb').read()
    info = {
        'file': typ + '.glb', 'unit': typ, 'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data), 'triangles': tris,
        'source_triangles': src_stats['tris'], 'length_m': ext['length_m'], 'width_m': ext['width_m'], 'height_m': ext['height_m'],
        'front': '+z', 'quantized': quant,
        'nodes': [n['name'] for n in js['nodes']],
        'pivots': {n['name']: n.get('translation', [0, 0, 0]) for n in js['nodes']},
        'muzzles': {n['name']: n.get('translation', [0, 0, 0]) for n in js['nodes'] if n['name'].startswith('usti')},
        'materials': [m['name'] for m in js['materials']], 'team_materials': ['team'] if any(m['name'] == 'team' for m in js['materials']) else [],
        'glow_materials': ['glow'] if any(m['name'] == 'glow' for m in js['materials']) else [],
        'glow_color_linear': [round(float(x), 3) for x in glow_color],
        'bbox_min': [round(float(x), 3) for x in (lo[0], lo[2], -hi[1])], 'bbox_max': [round(float(x), 3) for x in (hi[0], hi[2], -lo[1])],
        'author': 'Pavel X. Rakušan, vlastní model (Blender, skripty tools/blender/armada)',
        'license': '© 2026 Pavel X. Rakušan, vlastní dílo pro hru',
        'stages': {'raw': raw, 'clean': after_clean, 'hidden_removed': hidden, 'after_hidden': after_hidden, **log},
        'source_size_m': [src_stats['size'][0], src_stats['size'][1], src_stats['size'][2]], 'sec': round(time.time() - t0, 1)}
    os.makedirs(CACHE, exist_ok=True)
    with open(os.path.join(CACHE, f'glb_{typ}.json'), 'w') as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print('EXPORT', typ, json.dumps({k: info[k] for k in ('triangles', 'source_triangles', 'size', 'stages', 'sec')}, ensure_ascii=False))
    if len(data) > MAX_FILE:
        print('VAROVANI', typ, 'soubor', len(data), '> 400 kB')
    return info


def manifest(outdir):
    files = []
    for t in TYPES:
        p = os.path.join(CACHE, f'glb_{t}.json')
        g = os.path.join(outdir, t + '.glb')
        if os.path.exists(p) and os.path.exists(g):
            info = json.load(open(p))
            data = open(g, 'rb').read()
            if hashlib.sha256(data).hexdigest() != info['sha256']:
                print('MANIFEST: GLB', t, 'neodpovídá poslednímu exportu, přeskočeno')
                continue
            for k in ('sec', 'stages', 'source_size_m'):
                info.pop(k, None)
            files.append(info)
    mf = {
        'generated': time.strftime('%Y-%m-%d'),
        'note': ('Armáda v3: vlastní modely autora hry (Blender, skripty tools/blender/armada, export tools/blender/armada/export_glb.py). '
                 'Formát jako tank_v2: uzly na kořeni scény s translation = pivot (světová poloha uzlu), materiály team (COLOR_0 = světlý šedý odstín, '
                 'hra ho vynásobí týmovou barvou), glow (optika a světla, COLOR_0 = barva světla, emissiveFactor = průměrná barva) a vc (skutečné barvy), '
                 'COLOR_0 v sRGB, předek +z, metry, KHR_mesh_quantization (NORMAL int8). Barvy jsou NEztlumené stejně jako u tank_v2.glb: '
                 'hra má stejně jako u htank použít vcK 0,6 a vcTeam 0,5 (jedno místo pro ladění, js/50). Zdrojový .blend zůstává u autora.'),
        'recommended_game_cfg': {'vcK': 0.6, 'vcTeam': 0.5},
        'files': files}
    with open(os.path.join(outdir, 'MANIFEST.json'), 'w') as f:
        json.dump(mf, f, ensure_ascii=False, indent=2)
    print('MANIFEST', len(files), 'souborů,', sum(x['size'] for x in files), 'B')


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
    for t in types:
        if t not in BUDGET:
            raise SystemExit('neznámý typ ' + t + ' (htank a pěchota se neexportují)')
    for t in types:
        export(t, outdir)
    if '--manifest' in flags or '--all' in flags:
        manifest(outdir)


if __name__ == '__main__':
    main()
