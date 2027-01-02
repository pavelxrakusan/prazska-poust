"""Tělo pěchoty v4 z Universal Base Characters (Quaternius, CC0): váhy na kostru SWAT (rig.weight_map), žena přizpůsobená mužské
kostře (kosti se přeloží, končetiny a páteř protáhnou podél osy), decimace v Blenderu (Collapse se symetrií X, hlava chráněná),
oblečení přímo na těle: kalhoty, blůza, boty a rukavice = nafouknutí podél normály + barvy po vrcholech (maskování šumem).
"""
import os
import numpy as np
import bpy, bmesh
from mathutils import Vector
import glb, rig, geo

UBCDIR = os.path.join(rig.ROOT, '.cache/inf2dl/ubc/Exports')
BODY = {'m': ('Male', 'M_Human_Body', 'T_Human_Male_BaseColor.png'), 'f': ('Female', 'F_Human_Body', 'T_Human_Female_BaseColor.png')}
CHILD = {'pelvis': 'spine_01', 'spine_01': 'spine_02', 'spine_02': 'spine_03', 'spine_03': 'neck_01', 'neck_01': 'Head',
         'clavicle_l': 'upperarm_l', 'upperarm_l': 'lowerarm_l', 'lowerarm_l': 'hand_l', 'hand_l': 'middle_01_l',
         'clavicle_r': 'upperarm_r', 'upperarm_r': 'lowerarm_r', 'lowerarm_r': 'hand_r', 'hand_r': 'middle_01_r',
         'thigh_l': 'calf_l', 'calf_l': 'foot_l', 'foot_l': 'ball_l', 'thigh_r': 'calf_r', 'calf_r': 'foot_r', 'foot_r': 'ball_r'}
STRETCH = {'pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'upperarm_l', 'lowerarm_l', 'upperarm_r', 'lowerarm_r',
           'thigh_l', 'calf_l', 'thigh_r', 'calf_r', 'clavicle_l', 'clavicle_r'}


def load_ubc(g):
    fn, node, tex = BODY[g]
    js, buf = glb.read(os.path.join(UBCDIR, 'Godot - UE', fn + '.glb'))
    ni = next(i for i, n in enumerate(js['nodes']) if n.get('name') == node)
    pr = js['meshes'][js['nodes'][ni]['mesh']]['primitives'][0]
    a = pr['attributes']
    V = glb.acc(js, buf, a['POSITION'])
    UV = glb.acc(js, buf, a['TEXCOORD_0'])
    Jr = glb.acc(js, buf, a['JOINTS_0']).astype(np.int64)
    Wr = glb.acc(js, buf, a['WEIGHTS_0'], norm=True)
    F = glb.acc(js, buf, pr['indices']).astype(np.int64).reshape(-1, 3)
    sk = js['skins'][js['nodes'][ni]['skin']]
    names = [js['nodes'][j]['name'] for j in sk['joints']]
    ibm = glb.acc(js, buf, sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
    Wj = {n: np.linalg.inv(ibm[i]) for i, n in enumerate(names)}
    return V, F, UV, [[names[j] for j in row] for row in Jr], Wr, Wj, os.path.join(UBCDIR, 'Textures', tex)


def fit_female(V, Jn, Wr, Wf, Wm):
    """Vrcholy ženy přeložené na klouby muže (kostra je jedna): A_b = posun hlavy kosti, natočení osy, protažení podél osy (jen STRETCH)."""
    A = {}
    for b in Wf:
        hf, hm = Wf[b][:3, 3], Wm[b][:3, 3]
        M = np.eye(4)
        M[:3, 3] = -hf
        if b in CHILD:
            df = Wf[CHILD[b]][:3, 3] - hf
            dm = Wm[CHILD[b]][:3, 3] - hm
            R = np.eye(4)
            R[:3, :3] = rig.align(df, dm)
            Sm = np.eye(4)
            if b in STRETCH:
                u = dm / np.linalg.norm(dm)
                k = np.clip(np.linalg.norm(dm) / np.linalg.norm(df), 0.8, 1.25)
                Sm[:3, :3] = np.eye(3) + (k - 1) * np.outer(u, u)
            M = Sm @ R @ M
        M[:3, 3] += hm
        A[b] = M
    out = np.zeros_like(V)
    Vh = np.c_[V, np.ones(len(V))]
    for i in range(len(V)):
        acc = np.zeros(3)
        s = 0.0
        for q in range(4):
            w = Wr[i, q]
            if w > 0:
                acc += w * (A[Jn[i][q]] @ Vh[i])[:3]
                s += w
        out[i] = acc / s if s > 0 else V[i]
    return out


def build_body(R, g="m", tris=2600, keep_head=1.0):
    """Tělo jako Part s vahami na kostře R (indexy R.jn) a UV (pro barvu obličeje)."""
    V, F, UV, Jn, Wr, Wj, tex = load_ubc(g)
    if g == 'f':
        _, _, _, _, _, Wm, _ = load_ubc('m')
        V = fit_female(V, Jn, Wr, Wj, Wm)
    wm = rig.weight_map()
    JI = {n: i for i, n in enumerate(R.jn)}
    # svaření vrcholů na švech UV (jinak se síť při decimaci rozpadne na ostrůvky a Collapse ji zničí); UV zůstávají po rozích
    key = np.round(V * 1e5).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    F0 = F
    F = inv[F0]
    V, Wr = V[first], Wr[first]
    Jn = [Jn[i] for i in first]
    me = bpy.data.meshes.new('ubc_' + g)
    me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in f) for f in F])
    uvl = me.uv_layers.new(name='UV')
    loop_uv = UV[F0.reshape(-1)]
    for li in range(len(me.loops)):
        uvl.data[li].uv = (loop_uv[li, 0], 1 - loop_uv[li, 1])
    ob = bpy.data.objects.new('ubc_' + g, me)
    bpy.context.scene.collection.objects.link(ob)
    groups = {n: ob.vertex_groups.new(name=n) for n in R.jn}
    keep = ob.vertex_groups.new(name='_keep')
    for i in range(len(V)):
        acc = {}
        for q in range(4):
            if Wr[i, q] > 1e-4:
                n = wm.get(Jn[i][q])
                if n is None:
                    continue
                acc[n] = acc.get(n, 0.0) + Wr[i, q]
        for n, w in acc.items():
            groups[n].add([i], w, 'REPLACE')
        hw = acc.get('Head', 0.0) + acc.get('Neck', 0.0) * 0.5
        hand = sum(w for n, w in acc.items() if n.startswith(('Wrist', 'Thumb', 'Index', 'Middle', 'Ring', 'Pinky'))) * 0.5
        keep.add([i], min(1.0, hw + hand), 'REPLACE')
    md = ob.modifiers.new('d', 'DECIMATE')
    md.decimate_type = 'COLLAPSE'
    md.ratio = min(1.0, tris / len(F))
    md.use_collapse_triangulate = True
    md.use_symmetry = True
    md.symmetry_axis = 'X'
    md.vertex_group = '_keep'
    md.invert_vertex_group = True
    md.vertex_group_factor = keep_head
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    m2 = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    bm = bmesh.new()
    bm.from_mesh(m2)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    dl = bm.verts.layers.deform.verify()
    ul = bm.loops.layers.uv.active
    bm.verts.index_update()
    names = [g_.name for g_ in ob.vertex_groups]
    n = len(bm.verts)
    P = np.array([v.co[:] for v in bm.verts]).reshape(-1, 3)
    Fo = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int64)
    UVo = np.zeros((n, 2))
    for f in bm.faces:
        for l in f.loops:
            UVo[l.vert.index] = l[ul].uv[:]   # UV Blenderu (v zdola), jako řádky pixels
    J = np.zeros((n, 4), dtype=np.int64)
    W = np.zeros((n, 4))
    for v in bm.verts:
        ws = sorted(((names[k], w) for k, w in v[dl].items() if names[k] in JI), key=lambda t: -t[1])[:4]
        s = sum(w for _, w in ws)
        if s <= 0:
            ws, s = [('Chest', 1.0)], 1.0
        for q, (nm, w) in enumerate(ws):
            J[v.index, q] = JI[nm]
            W[v.index, q] = w / s
    bm.free()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(m2)
    p = geo.Part(P, Fo, (200, 200, 200), geo.VC, 180.0, 'telo')
    p.J, p.W = J, W
    p.UV = UVo
    p.tex = tex
    return p


def vnormals(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def bone_w(p, R, prefixes):
    """Součet vah vrcholů pro kosti, jejichž jméno začíná některou z předpon."""
    ids = [i for i, n in enumerate(R.jn) if n.startswith(prefixes)]
    m = np.isin(p.J, ids)
    return (p.W * m).sum(1)


def sample_tex(path, UV):
    img = bpy.data.images.load(path, check_existing=True)
    w, h = img.size
    px = np.array(img.pixels[:]).reshape(h, w, 4)
    x = np.clip((UV[:, 0] % 1) * (w - 1), 0, w - 1).astype(int)
    y = np.clip((UV[:, 1] % 1) * (h - 1), 0, h - 1).astype(int)
    c = px[y, x, :3]
    if img.colorspace_settings.name != 'sRGB':
        pass
    return np.clip(c, 0, 1) * 255   # pixely PNG v Blenderu jsou lineární? (obrázek sRGB: pixels vrací hodnoty v prostoru obrázku)


def dress(p, R, outfit):
    """Oblečení na těle: outfit = {'jacket': paleta maskování nebo barva, 'pants': …, 'boots': barva, 'gloves': barva nebo None (kůže),
    'infl': {'jacket': m, 'pants': m, 'boots': m}, 'boot_top': výška bot, 'hair': barva vlasů na temeni nebo None, 'sleeve': délka rukávu
    (1 = k zápěstí, 0,5 = vyhrnuté), 'beard': barva strniště nebo None}."""
    V, F = p.V, p.F
    N = vnormals(V, F)
    head = bone_w(p, R, ('Head', 'Neck'))
    hand = bone_w(p, R, ('Wrist', 'Thumb', 'Index', 'Middle', 'Ring', 'Pinky'))
    foot = bone_w(p, R, ('Foot',))
    leg = bone_w(p, R, ('UpperLeg', 'LowerLeg'))
    y = V[:, 1]
    bt = outfit.get('boot_top', 0.26)
    boots = np.clip(foot + np.clip((bt - y) / 0.03, 0, 1), 0, 1)
    pants = np.clip(leg + bone_w(p, R, ('Hips',)) * (y < 1.02), 0, 1) * (1 - boots)
    skin_head = np.clip((head - 0.6) / 0.1, 0, 1) * np.clip((y - 1.54) / 0.015, 0, 1)
    # rukáv: předloktí od zápěstí (x) podle délky
    ax = np.abs(V[:, 0])
    wrist_x = abs(R.target['Wrist.L'][0])
    elbow_x = abs(R.target['LowerArm.L'][0])
    sl = outfit.get('sleeve', 1.0)
    cuff = elbow_x + (wrist_x - elbow_x) * sl
    bare_arm = np.clip((ax - cuff) / 0.02, 0, 1) * (ax > 0.3) * (1 - hand)
    gl = outfit.get('gloves')
    infl = outfit.get('infl', {})
    jacket = np.clip(1 - boots - pants - skin_head - hand - bare_arm, 0, 1)
    d = jacket * infl.get('jacket', 0.012) + pants * infl.get('pants', 0.014) + boots * infl.get('boots', 0.012) + hand * (0.004 if gl else 0.0)
    p.V = V + N * d[:, None]
    # barvy
    skin = sample_tex(p.tex, p.UV) if outfit.get('face_tex', True) else np.tile([196, 150, 118], (len(V), 1))
    skin = skin * 0.92
    C = np.zeros((len(V), 3))

    def col(spec, seed):
        if isinstance(spec, dict):
            return geo.camo(p.V, spec['pal'], spec.get('freq', 7.0), seed, spec.get('th', (0.5, 0.56, 0.64)))
        return np.tile(np.asarray(spec, dtype=np.float64), (len(V), 1))
    Cj = col(outfit['jacket'], 3)
    Cp = col(outfit['pants'], 5)
    Cb = col(outfit['boots'], 9)
    Cg = col(gl, 11) if gl else skin
    C = Cj * jacket[:, None] + Cp * pants[:, None] + Cb * boots[:, None] + Cg * hand[:, None] + skin * (skin_head + bare_arm)[:, None]
    tot = jacket + pants + boots + hand + skin_head + bare_arm
    C = C / np.maximum(tot, 1e-6)[:, None]
    if outfit.get('hair') is not None:   # krátké vlasy: temeno a zátylek nad ušima
        hc = R.target['Head']
        hair = (head > 0.6) & ((y > hc[1] + 0.105) | ((V[:, 2] < hc[2] - 0.03) & (y > hc[1] + 0.02)))
        C[hair] = C[hair] * 0.2 + np.asarray(outfit['hair']) * 0.8
    if outfit.get('beard') is not None:
        hc = R.target['Head']
        bd = (head > 0.6) & (V[:, 2] > hc[2] + 0.04) & (y < hc[1] + 0.03) & (y > hc[1] - 0.06)
        C[bd] = C[bd] * 0.5 + np.asarray(outfit['beard']) * 0.5
    # tmavší lem rukávu, pásek bot
    p.CV = np.clip(C, 0, 255)
    p.regions = {'boots': boots, 'pants': pants, 'jacket': jacket, 'head': skin_head, 'hand': hand}
    return p
