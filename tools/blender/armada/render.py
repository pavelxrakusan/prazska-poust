"""Náhledy a kontrola jednoho nebo více modelů armády (headless bpy, bez GUI Blenderu).

    .cache/bpyenv/bin/python tools/blender/armada/render.py vozidla/tank.py [další.py …] [--fast] [--views a,b,c,d]

Pro každý model: otevře assets/models/armada/knihovna.blend (díly tank_v2 a materiály), zavolá build(k) z modulu,
vyrenderuje 4 pohledy do jednoho listu .cache/armada/<typ>.png (vpředu-vlevo, vzadu-vpravo, bok, pohled hry shora)
a vypíše kontrolu .cache/armada/<typ>.json (rozměry vs SPEC, trojúhelníky, uzly, zem, plovoucí díly, otočené normály).
Uloží i .cache/armada/<typ>.blend pro ruční prohlídku. Modul definuje SPEC (dict) a build(k) -> k.Model.
"""
import sys, os, json, math, importlib.util, time
import bpy, bmesh
from mathutils import Vector, Matrix

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(ROOT, 'assets/models/armada/knihovna.blend')
OUT = os.path.join(ROOT, '.cache/armada')
sys.path.insert(0, HERE)


def load_module(path):
    p = path if os.path.isabs(path) else os.path.join(HERE, path)
    spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(p))[0], p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def stage(sc, size, center):
    """Neutrální podlaha, slunce a obloha z renderovací scény tanku."""
    me = bpy.data.meshes.new('nahled_zem')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=max(60, size * 6))
    bm.to_mesh(me)
    bm.free()
    g = bpy.data.objects.new('nahled_zem', me)
    me.materials.append(bpy.data.materials['t2_podlaha'])
    sc.collection.objects.link(g)
    ld = bpy.data.lights.new('nahled_slunce', 'SUN')
    ld.energy = 4.5
    ld.angle = math.radians(3)
    s = bpy.data.objects.new('nahled_slunce', ld)
    s.rotation_euler = (math.radians(50), 0, math.radians(-35))
    sc.collection.objects.link(s)
    sc.world = bpy.data.worlds.get('obloha_r') or sc.world
    cam = bpy.data.objects.new('nahled_kam', bpy.data.cameras.new('nahled_kam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    return cam


VIEWS = {  # azimut (0 = zepředu, předek je −Y), elevace, ohnisko
    'a': (-35, 22, 50), 'b': (145, 25, 50), 'c': (-90, 6, 50), 'd': (-20, 58, 50),
}


def aim(cam, center, radius, az, el, lens):
    cam.data.lens = lens
    d = radius * 2.9 * 50 / lens + 2
    a, e = math.radians(az), math.radians(el)
    off = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d
    cam.location = center + off
    cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()


def sheet(paths, out):
    import numpy as np
    ims = []
    for p in paths:
        im = bpy.data.images.load(p)
        w, h = im.size
        a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        ims.append(a)
        bpy.data.images.remove(im)
    h, w = ims[0].shape[:2]
    big = np.ones((h * 2, w * 2, 4), dtype=np.float32)
    for i, a in enumerate(ims[:4]):
        r, c = divmod(i, 2)
        big[(1 - r) * h:(2 - r) * h, c * w:(c + 1) * w] = a  # pixely bpy jsou zdola nahoru
    img = bpy.data.images.new('list', w * 2, h * 2, alpha=True)
    img.pixels = big.ravel()
    img.filepath_raw = out
    img.file_format = 'PNG'
    img.save()
    for p in paths:
        os.remove(p)


def contacts(model, ground, spec, tol=0.02):
    """Díly, které nejsou spojené dotykem (mezera <= tol) s hlavní částí modelu.
    Hlavní část = vše, co se přes řetěz dotyků dostane k zemi (pozemní) nebo k největšímu celku (letectvo)."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    parts = []
    for o in model.coll.objects:
        if o.type != 'MESH':
            continue
        me = o.data
        if not me.polygons:
            continue
        vs = [o.matrix_world @ v.co for v in me.vertices]
        polys = [tuple(p.vertices) for p in me.polygons]
        lo = Vector([min(v[i] for v in vs) for i in range(3)])
        hi = Vector([max(v[i] for v in vs) for i in range(3)])
        # vzorky: vrcholy + středy hran a stěn (tenké díly se dotýkají plochou, ne vrcholem)
        smp = list(vs)
        for p in me.polygons:
            smp.append(sum((vs[i] for i in p.vertices), Vector()) / len(p.vertices))
        for e in me.edges:
            smp.append((vs[e.vertices[0]] + vs[e.vertices[1]]) / 2)
        parts.append({'n': o.name, 't': BVHTree.FromPolygons(vs, polys), 'lo': lo, 'hi': hi, 's': smp})
    N = len(parts)
    adj = [set() for _ in range(N)]
    for i in range(N):
        for j in range(i + 1, N):
            A, B = parts[i], parts[j]
            if not all(A['lo'][k] - tol <= B['hi'][k] and B['lo'][k] - tol <= A['hi'][k] for k in range(3)):
                continue
            hit = bool(A['t'].overlap(B['t']))
            if not hit:
                for X, Y in ((A, B), (B, A)):
                    for v in X['s']:
                        if not all(Y['lo'][k] - tol <= v[k] <= Y['hi'][k] + tol for k in range(3)):
                            continue
                        r = Y['t'].find_nearest(v)
                        if r[0] is not None and (r[3] <= tol or (v - r[0]).dot(r[1]) < 0):
                            hit = True   # blízko povrchu, nebo zapuštěný uvnitř dílu Y
                            break
                    if hit:
                        break
            if hit:
                adj[i].add(j)
                adj[j].add(i)
    seen = set()
    comps = []
    for i in range(N):
        if i in seen:
            continue
        st, c = [i], []
        seen.add(i)
        while st:
            k = st.pop()
            c.append(k)
            for m in adj[k]:
                if m not in seen:
                    seen.add(m)
                    st.append(m)
        comps.append(c)
    if ground:
        main = set(k for c in comps if any(parts[x]['lo'].z < 0.03 for x in c) for k in c)
    else:
        main = set(max(comps, key=len)) if comps else set()
    free = tuple(spec.get('free', ()))
    out = []
    for i in range(N):
        if i in main:
            continue
        n = parts[i]['n']
        if free and n.split('_', 1)[-1].startswith(free):
            continue
        out.append(n)
    return out


def check(model, spec):
    dg = bpy.context.evaluated_depsgraph_get()
    st = model.stats()
    warn = []
    L = spec.get('len')
    if L:
        size_y = st['size'][1]
        if abs(size_y - L) > 0.08 * L:
            warn.append(f'délka {size_y:.2f} m, SPEC chce {L} m (±8 %)')
    for k in ('max_w', 'max_h'):
        lim = spec.get(k)
        i = 0 if k == 'max_w' else 2
        if lim and st['size'][i] > lim * 1.03:
            warn.append(f'{"šířka" if i == 0 else "výška"} {st["size"][i]:.2f} m > {lim} m')
    if spec.get('tris') and st['tris'] > spec['tris']:
        warn.append(f'trojúhelníků {st["tris"]} > rozpočet {spec["tris"]}')
    for n in spec.get('nodes', []):
        if n not in model.nodes:
            warn.append(f'chybí uzel {n}')
    ground = spec.get('ground', True)
    if ground and abs(st['min'][2]) > 0.06:
        warn.append(f'model nestojí na zemi: min z = {st["min"][2]:.2f}')
    # díly pod zemí, plovoucí díly a otočené normály
    boxes, flipped, below = [], [], []
    for o in model.coll.objects:
        if o.type != 'MESH':
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        if not me.vertices:
            warn.append(f'prázdný díl {o.name}')
            ev.to_mesh_clear()
            continue
        ws = [o.matrix_world @ v.co for v in me.vertices]
        lo = Vector([min(w[i] for w in ws) for i in range(3)])
        hi = Vector([max(w[i] for w in ws) for i in range(3)])
        boxes.append((o.name, lo, hi))
        if ground and lo.z < -0.08:
            below.append(o.name)
        bm = bmesh.new()
        bm.from_mesh(me)
        n0 = [f.normal.copy() for f in bm.faces]
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bad = sum(1 for f, n in zip(bm.faces, n0) if f.normal.dot(n) < -0.5)
        if bad > max(2, len(n0) * 0.3):
            flipped.append(o.name)
        bm.free()
        ev.to_mesh_clear()
    floating = contacts(model, ground, spec)
    if below:
        warn.append(f'díly pod zemí: {below[:8]}')
    if floating:
        warn.append(f'plovoucí díly (skutečně se nedotýkají zbytku modelu, mezera > 2 cm): {floating[:10]}')
    if flipped:
        warn.append(f'podezřelé normály (dovnitř): {flipped[:8]}')
    st['warn'] = warn
    return st


def run(path, fast=False, views='abcd'):
    bpy.ops.wm.open_mainfile(filepath=LIB)
    sc = bpy.data.scenes.new('nahled')
    bpy.context.window.scene = sc if bpy.context.window else sc
    try:
        bpy.context.window_manager.windows[0].scene = sc
    except Exception:
        pass
    mod = load_module(path)
    import kit
    importlib.reload(kit)
    spec = mod.SPEC
    coll = bpy.data.collections.new(spec['typ'])
    sc.collection.children.link(coll)
    t0 = time.time()
    model = mod.build(kit, coll) if mod.build.__code__.co_argcount > 1 else mod.build(kit)
    bpy.context.view_layer.update()
    res = check(model, spec)
    lo, hi = Vector(res['min']), Vector(res['max'])
    center = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 1.0)
    cam = stage(sc, radius * 2, center)
    sc.cycles.samples = 8 if fast else 20
    sc.render.resolution_x, sc.render.resolution_y = (480, 300) if fast else (800, 500)
    sc.render.resolution_percentage = 100
    paths = []
    for v in views:
        az, el, lens = VIEWS[v]
        aim(cam, center, radius, az, el, lens)
        p = os.path.join(OUT, f'_{spec["typ"]}_{v}.png')
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True, scene=sc.name)
        paths.append(p)
    out = os.path.join(OUT, f'{spec["typ"]}.png')
    if len(paths) == 4:
        sheet(paths, out)
    res['png'] = out if len(paths) == 4 else paths
    res['sec'] = round(time.time() - t0, 1)
    with open(os.path.join(OUT, f'{spec["typ"]}.json'), 'w') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f'{spec["typ"]}.blend'), copy=True)
    print('VYSLEDEK', spec['typ'], json.dumps(res, ensure_ascii=False))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:]]
    fast = '--fast' in args
    views = 'abcd'
    if '--views' in args:
        views = args[args.index('--views') + 1]
    files = [a for a in args if a.endswith('.py')]
    os.makedirs(OUT, exist_ok=True)
    for f in files:
        run(f, fast, views)
