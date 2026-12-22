"""Stavebnice armády ve stylu Pavlova tanku tank_v2 (scéna Tank_v2 v assets/models/armada/knihovna.blend).

Používá se z modelů tools/blender/armada/<skupina>/<typ>.py (každý definuje build(k) a SPEC) přes render.py.
Osy jako tank_v2 v Blenderu: Z nahoru, předek −Y, X vpravo, metry, model stojí na z = 0 se středem v (0, 0).
Uzly: <typ>_body (kořen), <typ>_head (věž/otočná část), případně spin* (rotory), usti* (ústí zbraní, jen prázdné).

STYL (závazný, viz SPEC.md): pískové pláty t2_pancir se spárami t2_hrany, konstrukce t2_grafit, detaily t2_cerna/t2_ocel,
optika a světla t2_optika (svítí tyrkysově), týmové plochy t2_team (červené, ve hře se přebarví), panty, štíty, kladky.
Pláty jsou šikmé a fazetované (lofty přes řezy, nikdy holý kvádr bez zkosení), na hranách spáry (inset s materiálem hrany).
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix

LIB = 'Tank_v2'
MATS = {'pancir': 't2_pancir', 'hrany': 't2_hrany', 'grafit': 't2_grafit', 'cerna': 't2_cerna', 'ocel': 't2_ocel',
        'optika': 't2_optika', 'team': 't2_team', 'cervena': 'v2_cervena', 'zluta': 'v2_zluta', 'beton': 'v2_beton',
        'beton_tm': 'v2_beton_tm', 'pytel': 'v2_pytel', 'zem': 'v2_zem', 'bila': 'v2_bila', 'kov': 'v2_kov'}
# části tanku: věž (head) a hlaveň (pivot hlavně = (0, -0.75, 2.68) v souřadnicích tanku)
TUR = ('vencik', 'vez', 'vez_vrch', 'lic', 'bok_veze', 'zada_veze', 'dymovnice', 'dymovnice2', 'maska', 'hlaven', 'plast1',
       'plast2', 'objimka', 'ustova_brzda', 'zebra', 'usti', 'lista', 'brzdovrat', 'zam', 'zamerovac', 'zam_opt', 'rws',
       'rws_telo', 'kulomet', 'poklop', 'anteny')
GUN = ('maska', 'hlaven', 'plast1', 'plast2', 'objimka', 'ustova_brzda', 'zebra', 'usti', 'lista', 'brzdovrat')
RUN = ('pas', 'pas_bloky', 'kola', 'disky', 'naboje')
HTANK_PIVOT = Vector((0, 0.95, 2.0))
HTANK_GUN = Vector((0, -0.75, 2.68))


def mat(key):
    n = MATS.get(key, key)
    m = bpy.data.materials.get(n)
    if m is None:
        raise KeyError(f'materiál {n} v knihovně není')
    return m


def base(o):
    return o.name.split('.')[0]


def mw(o):
    """Světová matice z loc/rot/scale a rodičů (matrix_world u objektů mimo aktivní scénu v headless bpy neplatí)."""
    M = o.matrix_basis.copy()
    p = o.parent
    if p is not None:
        M = mw(p) @ o.matrix_parent_inverse @ M
    return M


def wbox(o):
    cs = [mw(o) @ Vector(c) for c in o.bound_box]
    return Vector([min(c[i] for c in cs) for i in range(3)]), Vector([max(c[i] for c in cs) for i in range(3)])


def T(x, y=0, z=0):
    if isinstance(x, (Vector, tuple, list)):
        return Matrix.Translation(Vector(x))
    return Matrix.Translation((x, y, z))


def S(x, y=None, z=None, c=(0, 0, 0)):
    y = x if y is None else y
    z = x if z is None else z
    c = Vector(c)
    return Matrix.Translation(c) @ Matrix.Diagonal((x, y, z, 1)) @ Matrix.Translation(-c)


def R(axis, deg, c=(0, 0, 0)):
    c = Vector(c)
    return Matrix.Translation(c) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-c)


def lib_objects():
    sc = bpy.data.scenes[LIB]
    return [o for o in sc.objects if o.type == 'MESH' and base(o) != 'podlaha']


def lib_pick(*names):
    return [o for o in lib_objects() if base(o) in names]


def lib_body():
    return [o for o in lib_objects() if base(o) not in TUR and wbox(o)[0].z < 2.2]


def lib_turret():
    return [o for o in lib_objects() if base(o) in TUR or wbox(o)[0].z >= 2.2]


def lib_side(objs, side):
    """Jen díly na jedné straně (side=-1 levá, +1 pravá, 0 = středové), podle středu bboxu."""
    out = []
    for o in objs:
        lo, hi = wbox(o)
        cx = (lo.x + hi.x) / 2
        if side == 0 and abs(cx) < 0.3 or side and cx * side > 0.3:
            out.append(o)
    return out


class Model:
    """Jeden model (jednotka nebo budova). Všechny díly mají souřadnice v metrech vůči modelu (model stojí v počátku)."""

    def __init__(self, typ, coll=None):
        self.typ = typ
        self.coll = coll or bpy.data.collections.new(typ)
        if coll is None:
            bpy.context.scene.collection.children.link(self.coll)
        self.nodes = {}
        self.node('body', (0, 0, 0), None)
        self.parts = 0

    # ---------- uzly
    def node(self, name, loc, parent='body'):
        e = bpy.data.objects.new(f'{self.typ}_{name}', None)
        e.empty_display_size = 0.5
        self.coll.objects.link(e)
        if parent:
            p = self.nodes[parent]
            e.parent = p
            e.location = Vector(loc) - self.world(parent)
        else:
            e.location = loc
        self.nodes[name] = e
        return e

    def world(self, name):
        v = Vector((0, 0, 0))
        e = self.nodes[name]
        while e is not None:
            v += e.location
            e = e.parent
        return v

    def _link(self, me, n, node):
        """Mesh je v souřadnicích modelu; posune ho do lokálních souřadnic uzlu."""
        me.transform(T(-self.world(node)))
        o = bpy.data.objects.new(f'{self.typ}_{n}', me)
        self.coll.objects.link(o)
        o.parent = self.nodes[node]
        self.parts += 1
        return o

    # ---------- kopie Pavlových dílů
    def copy(self, objs, M=Matrix(), node='body', tag=None):
        """Zkopíruje díly tanku (i s modifikátory) s transformací M (v souřadnicích tanku → modelu)."""
        out = []
        for o in objs:
            me = o.data.copy()   # bez modifikátorů (do hry jdou jen základní tvary jako u tank_v2.glb), Bevel se přenese níž
            W = M @ mw(o)
            me.transform(W)
            if W.to_3x3().determinant() < 0:
                for p in me.polygons:
                    p.flip()
            n = self._link(me, tag or base(o), node)
            for md in o.modifiers:
                if md.type == 'BEVEL':
                    b = n.modifiers.new('Bevel', 'BEVEL')
                    b.width, b.segments, b.limit_method, b.angle_limit = md.width, md.segments, md.limit_method, md.angle_limit
            out.append(n)
        return out

    def copy_turret(self, M=Matrix(), pivot=None, drop=(), node='head'):
        """Celá věž tanku (bez dílů drop) na uzel head; pivot = kam přijde pivot věže tanku (výchozí M @ pivot)."""
        if node not in self.nodes:
            p = M @ HTANK_PIVOT if pivot is None else Vector(pivot)
            self.node(node, p)
        return self.copy([o for o in lib_turret() if base(o) not in drop], M, node)

    # ---------- nové pláty ve stejném jazyce
    def plate(self, secs, node='body', m='pancir', seam=0.05, depth=0.012, name='plat', cap=True, tri=False, bevel=0.008):
        """Loft přes řezy (seznamy bodů (x, y, z), všechny stejně dlouhé). Každá stěna dostane spáru (inset, materiál hrany).
        tri=True rozdělí stěny na trojúhelníkové fazety jako na tank_v2."""
        bm = bmesh.new()
        rings = [[bm.verts.new(Vector(p)) for p in s] for s in secs]
        k = len(secs[0])
        for a, b in zip(rings, rings[1:]):
            for i in range(k):
                bm.faces.new((a[i], a[(i + 1) % k], b[(i + 1) % k], b[i]))
        if cap:
            bm.faces.new(list(reversed(rings[0])))
            bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self._finish(bm, name, node, m, seam, depth, tri, bevel)

    def _finish(self, bm, name, node, m, seam, depth, tri, bevel):
        if tri:
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) == 4 and f.calc_area() > 0.6], quad_method='BEAUTY')
        for f in bm.faces:
            f.material_index = 0
        if seam and m in ('pancir', 'beton'):
            faces = [f for f in bm.faces if f.calc_area() > seam * seam * 12]
            res = bmesh.ops.inset_individual(bm, faces=faces, thickness=seam, depth=-depth, use_even_offset=True)
            inner = set(faces)
            for f in bm.faces:
                if f not in inner:
                    f.material_index = 1
        me = bpy.data.meshes.new(name)
        bm.normal_update()
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat(m))
        if m in ('pancir', 'beton'):
            me.materials.append(mat('hrany' if m == 'pancir' else 'beton_tm'))
        o = self._link(me, name, node)
        if bevel:
            b = o.modifiers.new('Bevel', 'BEVEL')
            b.width = bevel
            b.segments = 1
            b.limit_method = 'ANGLE'
            b.angle_limit = math.radians(25)
        return o

    def box(self, size, loc, node='body', m='pancir', taper=(0, 0), shift=(0, 0), ch=0.0, name='box', seam=0.05, rot=None, tri=False):
        """Kvádr (sx, sy, sz) se středem loc; taper zúží horní stěnu (podíl x, y), shift ji posune, ch zkosí horní hrany."""
        sx, sy, sz = (v / 2 for v in size)
        x0, y0, z0 = loc
        tx, ty = sx * (1 - taper[0]), sy * (1 - taper[1])
        bot = [(-sx, -sy), (sx, -sy), (sx, sy), (-sx, sy)]
        top = [(-tx, -ty), (tx, -ty), (tx, ty), (-tx, ty)]
        if ch:
            secs = [[(x0 + x, y0 + y0b, z0 - sz) for x in (-sx, sx)] for y0b in ()]  # nepoužito
        bm = bmesh.new()
        vb = [bm.verts.new((x0 + x, y0 + y, z0 - sz)) for x, y in bot]
        vt = [bm.verts.new((x0 + x + shift[0], y0 + y + shift[1], z0 + sz)) for x, y in top]
        bm.faces.new(list(reversed(vb)))
        bm.faces.new(vt)
        for i in range(4):
            bm.faces.new((vb[i], vb[(i + 1) % 4], vt[(i + 1) % 4], vt[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if ch:
            top_edges = [e for e in bm.edges if all(v in vt for v in e.verts)]
            bmesh.ops.bevel(bm, geom=top_edges, offset=ch, segments=1, affect='EDGES', clamp_overlap=True)
        if rot is not None:
            bmesh.ops.transform(bm, matrix=rot, verts=bm.verts)
        return self._finish(bm, name, node, m, seam if min(size) > 0.25 else 0, 0.012, tri, 0.008)

    def cyl(self, r, h, loc, axis='Z', node='body', m='grafit', seg=12, r2=None, name='val', rot=None):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
        q = {'X': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'Y': Matrix.Rotation(math.pi / 2, 4, 'X'), 'Z': Matrix()}[axis]
        if rot is not None:
            q = rot @ q
        bmesh.ops.transform(bm, matrix=T(loc) @ q, verts=bm.verts)
        return self._finish(bm, name, node, m, 0, 0, False, 0.006 if r > 0.05 else 0)

    def rod(self, a, b, r=0.03, node='body', m='grafit', seg=6, name='tyc'):
        a, b = Vector(a), Vector(b)
        d = b - a
        q = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        return self.cyl(r, d.length, (a + b) / 2, 'Z', node, m, seg, name=name, rot=q) if False else self._rod(a, b, d, q, r, node, m, seg, name)

    def _rod(self, a, b, d, q, r, node, m, seg, name):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length)
        bmesh.ops.transform(bm, matrix=T((a + b) / 2) @ q, verts=bm.verts)
        return self._finish(bm, name, node, m, 0, 0, False, 0)

    # ---------- složené detaily ve stylu tank_v2
    def team_panel(self, loc, size, normal='x', node='body'):
        """Červená týmová plocha (tenká deska těsně nad povrchem). normal: 'x', '-x', 'y', '-y', 'z'."""
        sx, sy = size
        d = 0.02
        dims = {'x': (d, sx, sy), '-x': (d, sx, sy), 'y': (sx, d, sy), '-y': (sx, d, sy), 'z': (sx, sy, d)}[normal]
        return self.box(dims, loc, node, 'team', name='team', seam=0)

    def optic(self, loc, size=(0.3, 0.05, 0.15), node='body', name='optika'):
        return self.box(size, loc, node, 'optika', name=name, seam=0)

    def vents(self, x, y, z, n=5, w=0.5, gap=0.15, node='body', along='y'):
        """Černé větrací lamely (jako na korbě tank_v2)."""
        for i in range(n):
            o = (i - (n - 1) / 2) * gap
            p = (x, y + o, z) if along == 'y' else (x + o, y, z)
            s = (w, 0.08, 0.05) if along == 'y' else (0.08, w, 0.05)
            self.box(s, p, node, 'cerna', name='vetrak', seam=0)

    def light(self, loc, node='body', s=0.22):
        self.box((s * 2, 0.06, s * 0.35), loc, node, 'optika', name='svetlo', seam=0)

    def antenna(self, loc, h=2.2, node='body'):
        x, y, z = loc
        self.cyl(0.05, 0.12, (x, y, z + 0.06), 'Z', node, 'grafit', 8, name='antena_pata')
        self.cyl(0.012, h, (x, y, z + h / 2), 'Z', node, 'cerna', 4, name='antena')

    def side_shields(self, x, y0, y1, z_top, h, side, node='body', n=None):
        """Boční štíty s panty jako na tank_v2 (kopie stit + panty, roztažené mezi y0..y1)."""
        src = sorted(lib_side(lib_pick('stit'), -1), key=lambda o: wbox(o)[0].y)
        hin = sorted(lib_side(lib_pick('panty'), -1), key=lambda o: wbox(o)[0].y)
        n = n or len(src)
        L = (y1 - y0) / n
        for i in range(n):
            s = src[min(i, len(src) - 1)] if 0 < i < n - 1 else src[0 if i == 0 else -1]
            lo, hi = wbox(s)
            c = (lo + hi) / 2
            k = Vector((1, L * 0.96 / (hi.y - lo.y), h / (hi.z - lo.z)))
            tgt = Vector((x, y0 + L * (i + 0.5), z_top - h / 2))
            M = T(tgt) @ Matrix.Diagonal((k.x * (1 if side < 0 else -1), k.y, k.z, 1)) @ T(-c)
            self.copy([s], M, node, 'stit')
            hh = hin[min(i, len(hin) - 1)]
            lo2, hi2 = wbox(hh)
            c2 = (lo2 + hi2) / 2
            M2 = T(tgt + Vector((-side * 0.0, 0, h / 2 - 0.08))) @ Matrix.Diagonal((1 if side < 0 else -1, L * 0.7 / (hi2.y - lo2.y), 1, 1)) @ T(-c2)
            self.copy([hh], M2, node, 'panty')

    def running_gear(self, scale=1.0, length=None, x_off=0.0, node='body'):
        """Pásy, kola, disky a náboje tanku (obě strany). scale = jednotné měřítko; length = délka pásu v m (natáhne jen podél y),
        x_off posune pásy dál od osy (+) nebo blíž (−)."""
        objs = lib_pick(*RUN)
        L0 = 8.19
        ky = (length / L0) if length else scale
        for o in objs:
            lo, hi = wbox(o)
            s = 1 if (lo.x + hi.x) > 0 else -1
            M = T(s * x_off, 0, 0) @ Matrix.Diagonal((scale, ky, scale, 1))
            self.copy([o], M, node)

    def gun(self, length=1.0, thick=1.0, M=Matrix(), node='head', drop=()):
        """Hlaveň tanku (maska, plášť, úsťová brzda…) zkrácená/ztenčená kolem pivotu hlavně, pak transformovaná M."""
        g = [o for o in lib_pick(*GUN) if base(o) not in drop]
        self.copy(g, M @ S(thick, length, thick, c=HTANK_GUN), node)

    def muzzle(self, name, loc, node='head'):
        """Prázdný uzel na ústí zbraně (odtud ve hře vychází výstřel)."""
        return self.node(name, loc, node)

    def wheel(self, loc, r=0.55, w=0.45, node='body', name='kolo'):
        """Kolo ve stylu tank_v2: grafitová pneumatika, pískový disk, ocelový náboj, šrouby."""
        x, y, z = loc
        s = 1 if x > 0 else -1
        self.cyl(r, w, (x, y, z), 'X', node, 'grafit', 16, name=name)
        self.cyl(r * 0.92, w * 0.15, (x + s * w * 0.48, y, z), 'X', node, 'cerna', 16, name=name + '_bok')
        self.cyl(r * 0.6, w * 0.2, (x + s * w * 0.52, y, z), 'X', node, 'pancir', 10, name=name + '_disk')
        self.cyl(r * 0.22, w * 0.25, (x + s * w * 0.6, y, z), 'X', node, 'ocel', 8, name=name + '_naboj')
        for i in range(5):
            a = i * 2 * math.pi / 5
            self.cyl(0.03, 0.05, (x + s * w * 0.63, y + math.cos(a) * r * 0.4, z + math.sin(a) * r * 0.4), 'X', node, 'ocel', 6, name='sroub')

    def stats(self):
        dg = bpy.context.evaluated_depsgraph_get()
        tris = 0
        lo = Vector((1e9,) * 3)
        hi = Vector((-1e9,) * 3)
        for o in self.coll.objects:
            if o.type != 'MESH':
                continue
            me = o.data   # trojúhelníky bez modifikátorů = co půjde do hry
            tris += sum(len(p.vertices) - 2 for p in me.polygons)
            for v in me.vertices:
                w = o.matrix_world @ v.co
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
        return {'tris': tris, 'min': [round(v, 2) for v in lo], 'max': [round(v, 2) for v in hi],
                'size': [round(h - l, 2) for l, h in zip(lo, hi)], 'parts': self.parts,
                'nodes': {k: [round(v, 2) for v in self.world(k)] for k in self.nodes}}
