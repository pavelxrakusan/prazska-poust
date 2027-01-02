"""Náhledy pěchoty v4 (Cycles, headless): načte vyexportovaný GLB, obarví COLOR_0 (team × barva týmu), vyrenderuje pohledy a pózy.

    .cache/bpyenv/bin/python tools/blender/inf2/nahled.py typ [typ@varianta …] [--team r,g,b] [--out tests/out/vojaci]

Výstup: po_<typ>.png (list 6 póz: klid zepředu a zezadu, střelba, běh, chůze, smrt) a po_<typ>_detail.png (horní polovina zblízka).
"""
import sys, os, math
import numpy as np
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glb  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
GLBDIR = os.path.join(ROOT, 'assets/models/inf2')
OUT = os.path.join(ROOT, 'tests/out/vojaci')


def stage():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.62, 0.72, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.6
    sc.world = w
    bpy.ops.mesh.primitive_plane_add(size=30)
    g = bpy.context.object
    m = bpy.data.materials.new('zem')
    m.use_nodes = True
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.42, 0.34, 0.22, 1)
    m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1
    g.data.materials.append(m)
    ld = bpy.data.lights.new('slunce', 'SUN')
    ld.energy = 4.0
    ld.angle = math.radians(4)
    s = bpy.data.objects.new('slunce', ld)
    s.rotation_euler = (math.radians(48), 0, math.radians(-40))
    sc.collection.objects.link(s)
    cam = bpy.data.objects.new('kam', bpy.data.cameras.new('kam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def glb_pose(js, buf, clip, frac):
    """Pozice vrcholů v póze klipu (numpy, lineární skinning jako three.js): [(uzel sítě, materiál, V, F, C)]."""
    N = len(js['nodes'])
    P = glb.parents(js)
    t = [np.array(n.get('translation', (0, 0, 0)), dtype=np.float64) for n in js['nodes']]
    q = [np.array(n.get('rotation', (0, 0, 0, 1)), dtype=np.float64) for n in js['nodes']]
    s = [np.array(n.get('scale', (1, 1, 1)), dtype=np.float64) for n in js['nodes']]
    if clip:
        a = next(a for a in js['animations'] if a['name'].split('|')[-1] == clip)
        dur = max(glb.acc(js, buf, sm['input'])[:, 0].max() for sm in a['samplers'])
        tm = dur * frac
        for c in a['channels']:
            sm = a['samplers'][c['sampler']]
            tt = glb.acc(js, buf, sm['input'])[:, 0]
            vv = glb.acc(js, buf, sm['output'])
            v = glb.sample(tt, vv, tm, c['target']['path'])
            n = c['target']['node']
            if c['target']['path'] == 'rotation':
                q[n] = v / np.linalg.norm(v)
            elif c['target']['path'] == 'translation':
                t[n] = v
            else:
                s[n] = v
    W = [None] * N
    for i in range(N):
        L = glb.trs(t[i], q[i], s[i])
        W[i] = L if P[i] < 0 else W[P[i]] @ L
    sk = js['skins'][0]
    ibm = glb.acc(js, buf, sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
    SM = np.array([W[j] @ ibm[k] for k, j in enumerate(sk['joints'])])
    out = []
    for ni, nd in enumerate(js['nodes']):
        if 'mesh' not in nd:
            continue
        for pr in js['meshes'][nd['mesh']]['primitives']:
            at = pr['attributes']
            V = glb.acc(js, buf, at['POSITION'])
            J = glb.acc(js, buf, at['JOINTS_0']).astype(np.int64)
            Wt = glb.acc(js, buf, at['WEIGHTS_0'], norm=True)
            C = glb.acc(js, buf, at['COLOR_0'], norm=True)[:, :3]
            F = glb.acc(js, buf, pr['indices']).astype(np.int64).reshape(-1, 3)
            Vh = np.c_[V, np.ones(len(V))]
            X = np.zeros_like(V)
            for k in range(4):
                X += Wt[:, k:k + 1] * np.einsum('nij,nj->ni', SM[J[:, k]], Vh)[:, :3]
            out.append((nd['name'], js['materials'][pr['material']]['name'], X, F, C))
    return out


def load(path, team=(0.8, 0.18, 0.1), clip='Idle_Gun', frac=0.0, variant=None, old=None):
    """Síť v póze jako statický objekt Blenderu (glTF y-nahoru -> Blender z-nahoru)."""
    for o in old or []:
        bpy.data.objects.remove(o)
    js, buf = glb.read(path)
    objs = []
    for nm, mat, X, F, C in glb_pose(js, buf, clip, frac):
        if variant is not None and '@' in nm and not nm.endswith('@' + variant):
            continue
        me = bpy.data.meshes.new(nm + mat)
        Vb = np.c_[X[:, 0], -X[:, 2], X[:, 1]]
        me.from_pydata([tuple(v) for v in Vb], [], [tuple(int(i) for i in f) for f in F])
        ca = me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
        col = np.c_[C, np.ones(len(C))]
        ca.data.foreach_set('color_srgb', col.ravel())
        me.shade_smooth()
        o = bpy.data.objects.new(nm + mat, me)
        bpy.context.scene.collection.objects.link(o)
        m = bpy.data.materials.new(mat)
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
        bs.inputs['Roughness'].default_value = 0.75
        at = nt.nodes.new('ShaderNodeAttribute')
        at.attribute_name = 'Col'
        src = at.outputs['Color']
        if mat == 'team':
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            mx.blend_type = 'MULTIPLY'
            mx.inputs['Factor'].default_value = 1.0
            mx.inputs['B'].default_value = (*team, 1)
            nt.links.new(mx.inputs['A'], src)
            src = mx.outputs['Result']
        nt.links.new(bs.inputs['Base Color'], src)
        if mat == 'glow':
            nt.links.new(bs.inputs['Emission Color'], at.outputs['Color'])
            bs.inputs['Emission Strength'].default_value = 2.0
        nt.links.new(out.inputs['Surface'], bs.outputs['BSDF'])
        me.materials.append(m)
        objs.append(o)
    return objs


def aim(cam, target, dist, az, el, lens=50):
    cam.data.lens = lens
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))   # az 0 = zepředu (předek postavy je v Blenderu −y)
    cam.location = target + d * dist
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()


def render(path, res=(640, 760)):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def sheet(paths, out, cols=None):
    """Složí PNG do listu (Blender image API, bez PIL) a smaže dílčí obrázky."""
    imgs = [bpy.data.images.load(p) for p in paths]
    w, h = imgs[0].size
    cols = cols or len(imgs)
    rows = (len(imgs) + cols - 1) // cols
    big = np.zeros((rows * h, cols * w, 4), dtype=np.float32)
    for i, im in enumerate(imgs):
        px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        r, c = i // cols, i % cols
        big[(rows - 1 - r) * h:(rows - r) * h, c * w:(c + 1) * w] = px
    o = bpy.data.images.new('sheet', cols * w, rows * h, alpha=True)
    o.pixels = big.ravel()
    o.filepath_raw = out
    o.file_format = 'PNG'
    o.save()
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass


PLAN = [('Idle_Gun', 0.0, -30, 12, 4.2), ('Idle_Gun', 0.0, 150, 14, 4.2), ('Idle_Gun_Shoot', 0.1, -60, 8, 4.2),
        ('Run', 0.3, 60, 10, 4.6), ('Walk', 0.25, -100, 20, 4.4), ('Death', 1.0, -40, 35, 5.0)]


def views(typ, out, team, variant=None, tag=None):
    sc, cam = stage()
    path = os.path.join(GLBDIR, f'inf_{typ}.glb')
    tag = tag or typ
    paths = []
    objs = []
    for i, (clip, fr, az, el, dist) in enumerate(PLAN):
        objs = load(path, team, clip, fr, variant, objs)
        aim(cam, Vector((0, 0, 0.95 if clip != 'Death' else 0.3)), dist, az, el)
        p = os.path.join(out, f'_{tag}_{i}.png')
        render(p, (420, 560))
        paths.append(p)
    sheet(paths, os.path.join(out, f'po_{tag}.png'), cols=3)
    objs = load(path, team, 'Idle_Gun', 0.0, variant, objs)
    aim(cam, Vector((0, 0, 1.4)), 1.9, -25, 6, 60)
    render(os.path.join(out, f'po_{tag}_detail.png'), (560, 560))
    objs = load(path, team, None, 0.0, variant, objs)
    aim(cam, Vector((0, 0, 0.95)), 4.6, -15, 6, 50)
    render(os.path.join(out, f'po_{tag}_bind.png'), (560, 560))


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    out = OUT
    if '--out' in args:
        i = args.index('--out')
        out = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    team = (0.8, 0.18, 0.1)
    if '--team' in args:
        i = args.index('--team')
        team = tuple(float(x) for x in args[i + 1].split(','))
        del args[i:i + 2]
    os.makedirs(out, exist_ok=True)
    for t in [a for a in args if not a.startswith('--')]:
        if '@' in t:
            typ, v = t.split('@')
            views(typ, out, team, v, f'{typ}_{v}')
        else:
            views(t, out, team)
