"""Rodina vozidel v3 postavená z dílů Pavlova tanku (scéna Tank_v2 v modely_v02.blend).

Spouští se v Blenderu v kopii souboru (assets/models/vozidla_v3/rodina_v3.blend, mimo git):
    exec(open('tools/blender/rodina_v3.py').read())
Vytvoří scénu „Rodina_v3“: každé vozidlo má prázdné objekty <typ>_body a <typ>_head (pivot věže) a díly
jako kopie dílů tanku (vlastní data, tvary přepočítané maticí). Osy jako tank: Z nahoru, předek −Y, metry.
Materiály jsou Pavlovy t2_* (t2_team = týmová barva).
"""
import bpy, bmesh, math
from mathutils import Matrix, Vector

SRC = bpy.data.scenes['Tank_v2']
TUR = ('vencik', 'vez', 'vez_vrch', 'lic', 'bok_veze', 'zada_veze', 'dymovnice', 'dymovnice2', 'maska', 'hlaven', 'plast1',
       'plast2', 'objimka', 'ustova_brzda', 'zebra', 'usti', 'lista', 'brzdovrat', 'zam', 'zamerovac', 'zam_opt', 'rws',
       'rws_telo', 'kulomet', 'poklop', 'anteny')
GUN = ('maska', 'hlaven', 'plast1', 'plast2', 'objimka', 'ustova_brzda', 'zebra', 'usti', 'lista', 'brzdovrat')
RUN = ('pas', 'pas_bloky', 'kola', 'disky', 'naboje')          # pojezd (pásy)
PIV = Vector((0, 0.95, 2.0))                                     # pivot věže tanku (= uzel head v tank_v2.glb)


def base(o):
    return o.name.split('.')[0]


def wbox(o):
    cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector([min(c[i] for c in cs) for i in range(3)]), Vector([max(c[i] for c in cs) for i in range(3)])


def src_parts():
    body, tur = [], []
    for o in SRC.objects:
        if o.type != 'MESH' or base(o) == 'podlaha':
            continue
        lo, hi = wbox(o)
        (tur if base(o) in TUR or lo.z >= 2.2 else body).append(o)
    return body, tur


def S(x, y=None, z=None, c=(0, 0, 0)):
    y = x if y is None else y
    z = x if z is None else z
    c = Vector(c)
    return Matrix.Translation(c) @ Matrix.Diagonal((x, y, z, 1)) @ Matrix.Translation(-c)


def T(x, y, z):
    return Matrix.Translation((x, y, z))


def R(ax, deg, c=(0, 0, 0)):
    c = Vector(c)
    return Matrix.Translation(c) @ Matrix.Rotation(math.radians(deg), 4, ax) @ Matrix.Translation(-c)


class V:
    def __init__(self, typ, coll, at):
        self.typ, self.coll = typ, coll
        self.body = self._empty(typ + '_body', at, None)
        self.head = None

    def _empty(self, name, loc, parent):
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.8
        e.location = loc
        self.coll.objects.link(e)
        e.parent = parent
        return e

    def set_head(self, piv):
        self.head = self._empty(self.typ + '_head', piv, self.body)
        self.piv = Vector(piv)

    def add(self, objs, M=Matrix(), head=False, tag=None):
        out = []
        dg = bpy.context.evaluated_depsgraph_get()
        for o in objs:
            # tvar i s modifikátory (Pavlovy díly mají Bevel), jinak by hrany byly ostré
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)) if o.name in SRC.objects else o.data.copy()
            mw = M @ o.matrix_world
            if head:
                mw = T(*(-self.piv)) @ mw
            me.transform(mw)
            if mw.determinant() < 0:
                me.flip_normals()
            n = bpy.data.objects.new(f'{self.typ}_{tag or base(o)}', me)
            self.coll.objects.link(n)
            n.parent = self.head if head else self.body
            out.append(n)
        return out


def pick(objs, *names):
    return [o for o in objs if base(o) in names]


def drop(objs, *names):
    return [o for o in objs if base(o) not in names]


def wheel_proto(coll):
    """Jedno kolo z pojezdu tanku (přední kladka levého pásu: kola + disk + náboj), střed v počátku, osa X."""
    parts = []
    for nm in ('kola', 'disky', 'naboje'):
        o = SRC.objects[nm]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.transform(o.matrix_world)
        bm.verts.ensure_lookup_table()
        # spojité části, vezmi tu s nejmenším y (vpředu)
        seen, comps = set(), []
        for v in bm.verts:
            if v.index in seen:
                continue
            stack, comp = [v], []
            seen.add(v.index)
            while stack:
                a = stack.pop()
                comp.append(a)
                for e in a.link_edges:
                    b = e.other_vert(a)
                    if b.index not in seen:
                        seen.add(b.index)
                        stack.append(b)
            comps.append(comp)
        front = min(comps, key=lambda c: sum(v.co.y for v in c) / len(c))
        keep = set(v.index for v in front)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context='VERTS')
        me = bpy.data.meshes.new('kolo_' + nm)
        bm.to_mesh(me)
        bm.free()
        for m in o.data.materials:
            me.materials.append(m)
        parts.append(me)
    # společný střed podle pneumatiky
    vs = [v.co for v in parts[0].vertices]
    c = Vector([(min(v[i] for v in vs) + max(v[i] for v in vs)) / 2 for i in range(3)])
    r = (max(v.z for v in vs) - min(v.z for v in vs)) / 2
    objs = []
    for me in parts:
        me.transform(Matrix.Translation(-c))
        o = bpy.data.objects.new(me.name, me)
        objs.append(o)
    return objs, r


def wheels(v, proto, r0, xs, ys, r, w=0.6):
    """Kola o poloměru r a šířce w na pozicích (x, y) obou stran; levé zrcadlí pravé (osa X)."""
    k = r / r0
    kw = w / 0.84
    for y in ys:
        for x in xs:
            for o in proto:
                me = o.data.copy()
                M = T(x, y, r) @ Matrix.Diagonal((kw * (1 if x < 0 else -1), k, k, 1))
                me.transform(M)
                if M.determinant() < 0:
                    me.flip_normals()
                n = bpy.data.objects.new(f'{v.typ}_kolo', me)
                v.coll.objects.link(n)
                n.parent = v.body


# ------------------------------------------------------------------ vozidla
def v_htank(v, B, Tu, W):
    """Pavlův těžký tank beze změny (měřítko pro ostatní)."""
    v.add(B)
    v.set_head(PIV)
    v.add(Tu, head=True)


def v_tank(v, B, Tu, W):
    """Tank: menší a lehčí sourozenec – trup ×0,82, kratší hlaveň, bez krajních štítů a kulometu."""
    s = 0.82
    v.add(drop(B, 'detail'), S(s))
    v.set_head(PIV * s)
    t = drop(Tu, 'rws', 'rws_telo', 'kulomet', 'bok_veze')
    gun = pick(t, *GUN)
    v.add([o for o in t if o not in gun], S(s * 0.92, s * 0.85, s), head=True)
    m = Vector((0, -0.75, 2.68))
    v.add(gun, S(s) @ S(1, 0.78, 1, c=m), head=True)


def v_apc(v, B, Tu, W):
    """Bojový transportér: vyšší a delší trup (výsadkový prostor), pásy, věžička RWS s kanonem."""
    hull = pick(B, 'korba', 'kabina', 'blok')
    rest = [o for o in B if o not in hull]
    v.add(hull, S(0.9, 1.0, 1.0) @ S(1, 1, 1.45, c=(0, 0, 0.42)))
    v.add(rest, S(0.9, 1.0, 1.0) @ T(0, 0, 0))
    v.add(pick(B, 'detail'), S(0.9, 1, 1) @ T(0, 0, 0.75), tag='detail_h')
    top = 0.42 + 1.73 * 1.45
    v.set_head((0, 1.2, top))
    rws = pick(Tu, 'rws', 'rws_telo', 'kulomet', 'zam', 'zamerovac', 'zam_opt')
    c = Vector((0.32, 1.7, 3.6))
    v.add(rws, T(*(Vector((0, 1.2, top + 0.25)) - c)) @ S(2.4, c=c), head=True)
    v.add(pick(Tu, 'anteny'), T(0, 0.3, top - 3.0), head=True)


def launcher_tubes(v, pod_c, w, h, nx, ny, M, tag='trubka'):
    usti = SRC.objects['usti']
    for i in range(nx):
        for j in range(ny):
            x = -w / 2 + w * (i + 0.5) / nx
            z = -h / 2 + h * (j + 0.5) / ny
            lo, hi = wbox(usti)
            c = (lo + hi) / 2
            Mi = M @ T(x, 0, z) @ T(*(pod_c - c)) @ S(1.6, 1, 1.6, c=c)
            v.add([usti], Mi, head=True, tag=tag)


def v_arty(v, B, Tu, W):
    """Raketomet: podvozek tanku, na věnci velký kontejner raket (horní díl věže tanku, zvednutý o 24°)."""
    s = 0.9
    v.add(B, S(s))
    v.set_head(PIV * s)
    v.add(pick(Tu, 'vencik'), S(s), head=True)
    v.add(pick(Tu, 'zada_veze'), S(s), head=True)
    vv = SRC.objects['vez_vrch']
    lo, hi = wbox(vv)
    c = (lo + hi) / 2
    at = PIV * s + Vector((0, 0.3, 1.25))
    tilt = R('X', 24, c=at)
    v.add([vv], tilt @ T(*(at - c)) @ S(1.55, 1.15, 3.0, c=c), head=True, tag='kontejner')
    face = at + Vector((0, -2.84 * 1.15 / 2 - 0.02, 0))
    launcher_tubes(v, face, 2.0, 1.1, 4, 2, tilt)
    for sx in (-1, 1):
        v.add(pick(Tu, 'bok_veze')[:1], S(s) @ T(0 if sx < 0 else 0, 0, 0), head=True)
    v.add(pick(Tu, 'zam', 'zamerovac', 'zam_opt'), S(s), head=True)
    v.add(pick(Tu, 'anteny'), S(s), head=True)


def v_aav(v, B, Tu, W):
    """PVO vůz: podvozek tanku, věž z horní části věže tanku, dva kontejnery raket a radar."""
    s = 0.9
    v.add(B, S(s))
    v.set_head(PIV * s)
    v.add(pick(Tu, 'vencik'), S(s), head=True)
    v.add(pick(Tu, 'vez_vrch'), S(s) @ S(1.5, 1.1, 1.6, c=(0, 1.3, 2.97)) @ T(0, 0, -0.8), head=True)
    blok = SRC.objects['blok']
    lo, hi = wbox(blok)
    c = (lo + hi) / 2
    for sx in (-1, 1):
        at = PIV * s + Vector((sx * 1.25, -0.2, 1.1))
        tilt = R('X', 30, c=at)
        v.add([blok], tilt @ T(*(at - c)) @ S(1.1, 1.0, 1.0, c=c), head=True, tag='kontejner')
        face = at + Vector((0, -1.03, 0))
        launcher_tubes(v, face, 0.6, 0.6, 2, 2, tilt, tag='raketa')
    pok = SRC.objects['poklop']
    lo, hi = wbox(pok)
    c = (lo + hi) / 2
    at = PIV * s + Vector((0, 1.0, 2.3))
    v.add([pok], R('X', 70, c=at) @ T(*(at - c)) @ S(3.2, 3.2, 1.5, c=c), head=True, tag='radar')
    v.add(pick(Tu, 'hlaven'), T(0, 0, 0) @ Matrix.Translation(at - Vector((0, 0, 0.9))) @ R('X', 90) @ S(1, 0.17, 1)
          @ Matrix.Translation(-Vector((0, -0.75 - 2.7, 2.68))), head=True, tag='stozar')


def v_mech(v, B, Tu, W):
    """Opravář: podvozek tanku bez věže, na korbě bedny z bloků tanku, otočný jeřáb z pláště hlavně."""
    s = 0.88
    v.add(B, S(s))
    for (x, y) in ((-0.55, 1.6), (0.55, 2.6)):
        v.add(pick(B, 'blok')[:1], S(s) @ T(x + 1.14, y + 2.5, 0.75) @ S(1.0, 0.45, 0.7, c=(-1.14, -2.52, 1.7)), tag='bedna')
    v.set_head(Vector((0, 0.6, 2.15)) * s)
    v.add(pick(Tu, 'vencik'), S(s) @ S(0.55, c=PIV) @ T(0, -0.35, 0.15), head=True)
    boom = pick(Tu, 'plast1', 'objimka')
    m = Vector((0, -0.75, 2.68))
    v.add(boom, T(0, 0.35, 0.2) @ R('X', 28, c=m) @ S(1.3, 2.3, 1.3, c=m) @ T(0, 0.75 - 0.6, -0.5), head=True, tag='vyloznik')
    v.add(pick(Tu, 'zamerovac'), S(s) @ T(0.35, -0.6, -1.2), head=True, tag='kabina_jerabu')
    v.add(pick(Tu, 'anteny'), S(s), head=True)


def v_scout(v, B, Tu, W):
    """Průzkumný vůz 4×4: zmenšená korba a kabina tanku, kola z pojezdu tanku, věžička RWS."""
    hull = pick(B, 'korba', 'kabina', 'svetlo', 'vyfuk', 'vyfuk2')
    v.add(hull, T(0, 0, 0.35) @ S(0.62, 0.58, 0.7))
    v.add(pick(B, 'blatnik'), T(0, 0, 0.35) @ S(0.5, 0.58, 0.7))
    v.add(pick(B, 'detail')[:6], T(0, 0, 0.35) @ S(0.58, 0.58, 0.7))
    proto, r0 = W
    wheels(v, proto, r0, (-1.25, 1.25), (-1.55, 1.4), 0.62)
    top = 0.35 + 2.15 * 0.7
    v.set_head((0, 0.4, top))
    c = Vector((0.32, 1.7, 3.6))
    v.add(pick(Tu, 'rws', 'rws_telo', 'kulomet'), T(*(Vector((0, 0.4, top + 0.25)) - c)) @ S(2.0, c=c), head=True)
    v.add(pick(Tu, 'anteny'), T(0, 0, top - 3.05) @ S(0.8, 0.8, 0.8), head=True)


def v_raider(v, B, Tu, W):
    """Pouštní stíhač: nízká klínová korba tanku, velká kola, malá raketnice na zádi."""
    v.add(pick(B, 'korba', 'svetlo'), T(0, 0, 0.45) @ S(0.5, 0.55, 0.45))
    v.add(pick(B, 'blatnik'), T(0, 0, 0.3) @ S(0.55, 0.55, 0.6))
    proto, r0 = W
    wheels(v, proto, r0, (-1.15, 1.15), (-1.6, 1.5), 0.7)
    v.set_head((0, 1.1, 1.4))
    blok = SRC.objects['blok']
    lo, hi = wbox(blok)
    c = (lo + hi) / 2
    at = Vector((0, 1.1, 1.75))
    tilt = R('X', 14, c=at)
    v.add([blok], tilt @ T(*(at - c)) @ S(1.3, 0.7, 0.75, c=c), head=True, tag='raketnice')
    launcher_tubes(v, at + Vector((0, -0.72, 0)), 0.75, 0.4, 3, 1, tilt, tag='raketa')


def v_harv(v, B, Tu, W):
    """Sběrač: pásový podvozek tanku, kabina tanku vpředu, vzadu velká násypka z věže tanku a dopravník."""
    s = 0.95
    v.add(drop(B, 'detail'), S(s))
    v.add(pick(B, 'detail'), S(s), tag='detail')
    vez = SRC.objects['vez']
    lo, hi = wbox(vez)
    c = (lo + hi) / 2
    # násypka: věž tanku otočená dnem vzhůru (širší nahoře), vysoká, na zadní polovině korby
    at = Vector((0, 1.5, 3.05))
    v.add([vez], T(*(at - c)) @ S(0.86, 0.95, -1.5, c=c), tag='nasypka')
    vv = SRC.objects['vez_vrch']
    lo, hi = wbox(vv)
    c = (lo + hi) / 2
    v.add([vv], T(*(Vector((0, 1.5, 3.62)) - c)) @ S(1.7, 1.2, 0.4, c=c), tag='naklad')
    # dopravník z hlavně (šikmo z čela nahoru do násypky)
    m = Vector((0, -0.75 - 2.7, 2.68))
    v.add(pick(Tu, 'plast1'), T(1.35, 0.5, 0.1) @ R('X', -22, c=(0, -0.75, 2.68)) @ S(1.6, 1.4, 0.7, c=(0, -0.75, 2.68)), tag='dopravnik')
    v.add(pick(Tu, 'zamerovac', 'zam_opt'), T(-0.9, -3.3, -1.45), tag='majak')
    v.add(pick(Tu, 'anteny'), T(0, -2.2, -1.2) @ S(0.8), tag='anteny')


VEH = [  # typ, funkce, poloha
    ('htank', v_htank, (0, 0)),
    ('tank', v_tank, (-11, 1)),
    ('apc', v_apc, (11, 1)),
    ('arty', v_arty, (-20, 13)),
    ('aav', v_aav, (-6.5, 14)),
    ('mech', v_mech, (6.5, 14)),
    ('harv', v_harv, (20, 13)),
    ('scout', v_scout, (-6, -11)),
    ('raider', v_raider, (6, -11)),
]


def build():
    sc = bpy.data.scenes.get('Rodina_v3') or bpy.data.scenes.new('Rodina_v3')
    coll = bpy.data.collections.get('rodina_v3')
    if coll:
        for o in list(coll.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    else:
        coll = bpy.data.collections.new('rodina_v3')
        sc.collection.children.link(coll)
    B, Tu = src_parts()
    W = wheel_proto(coll)
    for typ, fn, (x, y) in VEH:
        v = V(typ, coll, (x, y, 0))
        fn(v, B, Tu, W)
    stage(sc)
    return sc


def stage(sc):
    ref = bpy.data.scenes['Tank_v2_render']
    sc.world = ref.world
    for nm in ('podlaha', 'slunce_r'):
        pass
    # zem a slunce z renderovací scény tanku (sdílené objekty, jen nalinkované)
    for o in ref.objects:
        if o.type == 'LIGHT' or o.name in ('pisek_r', 'kameny_r'):
            if o.name not in sc.collection.objects:
                sc.collection.objects.link(o)
    vs, rv = sc.view_settings, ref.view_settings
    vs.view_transform, vs.look, vs.exposure = rv.view_transform, rv.look, rv.exposure
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    cam = bpy.data.objects.get('kam_rodina')
    if not cam:
        cam = bpy.data.objects.new('kam_rodina', bpy.data.cameras.new('kam_rodina'))
        sc.collection.objects.link(cam)
    cam.data.lens = 38
    cam.location = (36, -42, 24)
    cam.rotation_euler = (Vector((0, 3, 0.5)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080


build()
result = {'ok': True}
