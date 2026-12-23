"""Kontrola herních GLB Armády v3 a náhledové listy (headless bpy).

    .cache/bpyenv/bin/python tools/blender/armada/check_glb.py [typ …|--all] [--no-render] [--fast] [--dir DIR]

Pro každý GLB v assets/models/armada/ (nebo --dir) znovu načte soubor (vlastní parser JSON + binárka, bez knihoven) a ověří:
trojúhelníky vs. rozpočet, velikost souboru, uzly ze SPEC zdrojového modelu, materiály (jen team/glow/vc), povolená rozšíření,
atributy (jen POSITION/NORMAL/COLOR_0), rozměry ±3 % vůči zdroji (.cache/armada/<typ>.json z render.py), nic pod zemí
(světové y < −0,01), neprázdné indexy a shodu s MANIFEST.json. Pak GLB importuje do Blenderu a vyrenderuje list 4 pohledů
(.cache/armada/glb_<typ>.png, stejné pohledy jako zdrojové .cache/armada/<typ>.png). Návratový kód 1 při chybě.
"""
import sys, os, json, struct, hashlib, math
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render as R  # noqa: E402
import export_glb as E  # noqa: E402

CT = {5120: (np.int8, 1), 5121: (np.uint8, 1), 5122: (np.int16, 2), 5123: (np.uint16, 2), 5125: (np.uint32, 4), 5126: (np.float32, 4)}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def load_glb(path):
    d = open(path, 'rb').read()
    magic, ver, total = struct.unpack('<III', d[:12])
    assert magic == 0x46546C67 and ver == 2 and total == len(d), 'hlavička GLB'
    jl, jt = struct.unpack('<II', d[12:20])
    assert jt == 0x4E4F534A
    js = json.loads(d[20:20 + jl])
    o = 20 + jl
    bl, bt = struct.unpack('<II', d[o:o + 8])
    assert bt == 0x004E4942
    return js, d[o + 8:o + 8 + bl], d


def acc(js, buf, i):
    a = js['accessors'][i]
    bv = js['bufferViews'][a['bufferView']]
    dt, sz = CT[a['componentType']]
    n = NC[a['type']]
    stride = bv.get('byteStride', n * sz)
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    raw = np.frombuffer(buf, dtype=np.uint8, count=stride * (a['count'] - 1) + n * sz, offset=off)
    rows = np.lib.stride_tricks.as_strided(raw, shape=(a['count'], n * sz), strides=(stride, 1))
    return np.ascontiguousarray(rows).view(dt).reshape(a['count'], n)


def source_spec(typ):
    p = E.find_model(typ)
    gd = os.path.dirname(p)
    for k in [k for k in sys.modules if k.startswith('_spol')]:
        del sys.modules[k]
    if gd in sys.path:
        sys.path.remove(gd)
    sys.path.insert(0, gd)
    mod = R.load_module(p)
    return mod.SPEC


def check(typ, d, mf):
    errs = []
    path = os.path.join(d, typ + '.glb')
    if not os.path.exists(path):
        return ['soubor chybí'], {}
    js, buf, raw = load_glb(path)
    spec = source_spec(typ)
    if len(raw) > E.MAX_FILE:
        errs.append(f'soubor {len(raw)} B > 400 kB')
    for e in js.get('extensionsRequired', []):
        if e != 'KHR_mesh_quantization':
            errs.append('nepovolené rozšíření ' + e)
    if js.get('images') or js.get('textures'):
        errs.append('model má textury')
    mats = [m['name'] for m in js['materials']]
    if not set(mats) <= {'team', 'glow', 'vc'}:
        errs.append(f'materiály mimo team/glow/vc: {mats}')
    names = [n['name'] for n in js['nodes']]
    for n in ['body'] + list(spec.get('nodes', [])):
        if n not in names:
            errs.append('chybí uzel ' + n)
    tris = 0
    lo = np.array([1e9] * 3)
    hi = np.array([-1e9] * 3)
    for nd in js['nodes']:
        t = np.array(nd.get('translation', [0, 0, 0]))
        if 'mesh' not in nd:
            continue
        for pr in js['meshes'][nd['mesh']]['primitives']:
            if set(pr['attributes']) != {'POSITION', 'NORMAL', 'COLOR_0'}:
                errs.append(f'atributy {sorted(pr["attributes"])}')
            P = acc(js, buf, pr['attributes']['POSITION']).astype(np.float64) * np.array(nd.get('scale', [1, 1, 1])) + t
            N = acc(js, buf, pr['attributes']['NORMAL'])
            I = acc(js, buf, pr['indices'])[:, 0]
            if len(I) % 3 or len(I) == 0:
                errs.append('indexy nejsou trojice')
            if I.max() >= len(P):
                errs.append('index mimo vrcholy')
            if np.abs(N[:, :3].astype(float)).sum(1).min() == 0:
                errs.append('nulová normála')
            tris += len(I) // 3
            lo = np.minimum(lo, P.min(0))
            hi = np.maximum(hi, P.max(0))
    budget = E.BUDGET[typ]
    if tris > budget:
        errs.append(f'trojúhelníků {tris} > rozpočet {budget}')
    if lo[1] < -0.01:
        errs.append(f'něco je pod zemí: min y = {lo[1]:.3f}')
    size = hi - lo   # x šířka, y výška, z délka
    sj = os.path.join(E.CACHE, typ + '.json')
    src = None
    if os.path.exists(sj):
        src = json.load(open(sj))['size']   # x šířka, y délka, z výška
        for nm, a, b in (('šířka', size[0], src[0]), ('délka', size[2], src[1]), ('výška', size[1], src[2])):
            if b > 0.2 and abs(a - b) > 0.03 * b:
                errs.append(f'{nm} {a:.2f} vs zdroj {b:.2f} (±3 %)')
    ent = next((f for f in mf.get('files', []) if f['file'] == typ + '.glb'), None)
    if ent is None:
        errs.append('chybí v MANIFEST.json')
    else:
        if ent['sha256'] != hashlib.sha256(raw).hexdigest():
            errs.append('sha256 v MANIFEST.json nesedí')
        if ent['triangles'] != tris:
            errs.append(f'triangles v MANIFEST {ent["triangles"]} != {tris}')
    info = {'typ': typ, 'tris': tris, 'size': len(raw), 'dims': [round(x, 2) for x in (size[0], size[2], size[1])], 'src': src,
            'nodes': names, 'pivot_head': next((n.get('translation') for n in js['nodes'] if n['name'] == 'head'), None)}
    return errs, info


def render(typ, d, fast):
    bpy.ops.wm.open_mainfile(filepath=R.LIB)
    sc = bpy.data.scenes.new('nahled')
    try:
        bpy.context.window_manager.windows[0].scene = sc
    except Exception:
        pass
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(d, typ + '.glb'))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        sc.collection.objects.link(o)
    # materiály náhledu: barva z vrcholů, tým červeně, glow svítí
    def mk(name):
        m = bpy.data.materials.new('gl_' + name)
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        b = nt.nodes.new('ShaderNodeBsdfPrincipled')
        ca = nt.nodes.new('ShaderNodeVertexColor')
        ca.layer_name = 'Color'
        b.inputs['Roughness'].default_value = 0.8
        lin = nt.nodes.new('ShaderNodeGamma')   # COLOR_0 je sRGB, Blender ho při importu nepřevádí
        lin.inputs['Gamma'].default_value = 2.2
        nt.links.new(ca.outputs['Color'], lin.inputs['Color'])
        if name == 'team':
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            mx.blend_type = 'MULTIPLY'
            mx.inputs[0].default_value = 1
            mx.inputs[7].default_value = (1.6, 0.14, 0.05, 1)
            nt.links.new(lin.outputs['Color'], mx.inputs[6])
            nt.links.new(mx.outputs[2], b.inputs['Base Color'])
        else:
            nt.links.new(lin.outputs['Color'], b.inputs['Base Color'])
        if name == 'glow':
            nt.links.new(lin.outputs['Color'], b.inputs['Emission Color'])
            b.inputs['Emission Strength'].default_value = 1.5
        nt.links.new(b.outputs['BSDF'], out.inputs['Surface'])
        return m
    pm = {n: mk(n) for n in ('team', 'vc', 'glow')}
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    for o in new:
        if o.type != 'MESH':
            continue
        for i, s in enumerate(o.material_slots):
            s.material = pm[s.material.name.split('.')[0]]
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    center = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 1.0)
    cam = R.stage(sc, radius * 2, center)
    sc.cycles.samples = 8 if fast else 20
    sc.render.resolution_x, sc.render.resolution_y = (480, 300) if fast else (800, 500)
    paths = []
    for v in 'abcd':
        az, el, lens = R.VIEWS[v]
        R.aim(cam, center, radius, az, el, lens)
        p = os.path.join(R.OUT, f'_glb_{typ}_{v}.png')
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True, scene=sc.name)
        paths.append(p)
    out = os.path.join(R.OUT, f'glb_{typ}.png')
    R.sheet(paths, out)
    return out


def main():
    args = sys.argv[1:]
    if '--' in sys.argv:
        args = sys.argv[sys.argv.index('--') + 1:]
    d = E.OUTDIR
    if '--dir' in args:
        i = args.index('--dir')
        d = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    flags = [a for a in args if a.startswith('--')]
    types = E.TYPES if '--all' in flags else [a for a in args if not a.startswith('--')]
    mfp = os.path.join(d, 'MANIFEST.json')
    mf = json.load(open(mfp)) if os.path.exists(mfp) else {'files': []}
    bad = 0
    rows = []
    total = 0
    for t in types:
        errs, info = check(t, d, mf)
        total += info.get('size', 0)
        rows.append(info)
        print(('CHYBA ' if errs else 'OK    ') + t, json.dumps(info, ensure_ascii=False), *errs, sep='\n  ' if errs else ' ')
        bad += bool(errs)
        if '--no-render' not in flags and info:
            os.makedirs(R.OUT, exist_ok=True)
            render(t, d, '--fast' in flags)
    print(f'CELKEM {len(types)} typů, {total / 1024:.0f} kB, chyb: {bad}')
    if '--all' in flags and total > 10 * 1024 * 1024:
        print('CHYBA: složka přes 10 MB')
        bad += 1
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
