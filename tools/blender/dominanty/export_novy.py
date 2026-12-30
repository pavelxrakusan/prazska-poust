"""Export NOVÉ dominanty, která ještě není v data/landmarks/manifest.json (např. staromestske_namesti).

    .cache/bpyenv/bin/python tools/blender/dominanty/export_novy.py staromestske_namesti --preview --compare --samples 16

Stejné jako export_lm.py (ten se nemění), jen záznam manifestu se vezme z tools/blender/dominanty/data/<id>.json
(pole manifest_entry, vyrábí ho footprints.py pro dominanty v NEW). Do data/ nic nezapisuje; .cache/lm_out/manifest.json
dostane nový záznam navíc (pro náhled ve hře s LM_OUT). Starý model neexistuje, takže pokrytí starého půdorysu se
nepočítá (srovnání v reportu je prázdné).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import export_lm as E  # noqa: E402

_orig_manifest = E.manifest


def manifest_with_new():
    man = _orig_manifest()
    ids = {x['id'] for x in man['landmarks']}
    for a in sys.argv[1:]:
        p = os.path.join(HERE, 'data', a + '.json')
        if a.startswith('--') or a in ids or not os.path.exists(p):
            continue
        d = json.load(open(p, encoding='utf8'))
        if 'manifest_entry' in d:
            man['landmarks'].append(d['manifest_entry'])
    return man


E.manifest = manifest_with_new

_orig_scene_setup = E.scene_setup


def neighbours_to_blender(lid):
    """Sousední dominanty (NEIGHBORS v <id>.py) z .cache/lm_out (nebo data/landmarks) do kolekce <id>_sousede,
    posunuté o rozdíl origin: kontrola napojení a kontext ve srovnání s fotkami. Do GLB se nedostanou."""
    import importlib
    import bpy
    import numpy as np
    mod = importlib.import_module(lid)
    nb = getattr(mod, 'NEIGHBORS', ())
    if not nb:
        return
    org = np.array(json.load(open(os.path.join(HERE, 'data', lid + '.json'), encoding='utf8'))['origin'])
    coll = E.bl_collection(lid + '_sousede')
    m = bpy.data.materials.get('lm_soused') or bpy.data.materials.new('lm_soused')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    att = nt.nodes.new('ShaderNodeAttribute')
    att.attribute_name = 'Col'
    nt.links.new(att.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.85
    for nid in nb:
        p = os.path.join(E.OUT, nid + '.glb')
        if not os.path.exists(p):
            p = os.path.join(E.LM_DIR, nid + '.glb')
        if not os.path.exists(p):
            continue
        o, gl = E.read_glb(p)
        P, I, C, _N = o['lod0']
        off = np.array(gl['asset']['extras']['origin']) - org
        me = bpy.data.meshes.new(nid + '_soused')
        me.from_pydata([E.bl_vec(v) for v in P + off], [], I.reshape(-1, 3).tolist())
        ca = me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
        lin = E.srgb_lin(C[:, :3])
        ca.data.foreach_set('color', np.concatenate([lin, np.ones((len(lin), 1))], 1).ravel().tolist())
        me.materials.append(m)
        ob = bpy.data.objects.new(nid + '_soused', me)
        coll.objects.link(ob)
        print('  soused:', nid, os.path.relpath(p, os.path.dirname(os.path.dirname(os.path.dirname(HERE)))))


def scene_setup_with_neighbours(lid, ext, *args, **kw):
    import bpy
    import importlib
    cam = _orig_scene_setup(lid, ext, *args, **kw)
    neighbours_to_blender(lid)
    zg = getattr(importlib.import_module(lid), 'RENDER_GROUND', None)   # zem náhledu níž (terén pod náměstím klesá)
    if zg is not None and bpy.data.objects.get('zem'):
        bpy.data.objects['zem'].location.z = zg
    return cam


E.scene_setup = scene_setup_with_neighbours

if __name__ == '__main__':
    E.main()
