"""Společné pomůcky pěchoty: skinned postava ze soldier.glb + výstroj ve stylu tank_v2 připnutá k kostem.

Souřadnice výstroje jsou v metrech ORIGINÁLNÍHO modelu soldier.glb v pozici Idle_Gun (tělo 1,805 m, s přilbou 1,855 m, předek −Y, +X = levá strana
postavy, pravá ruka je −X, zbraň drží kost Wrist.R). Při tvorbě dílu se vše vynásobí F = cílová výška / 1,855 (1,78 nebo 2,0 m).
Každý díl je jeden mesh s vertex group (váha 1) pro právě jednu kost + modifikátor Armature, takže jde exportovat se stejnou kostrou.
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix
Vector = Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
GLB = os.path.join(ROOT, 'assets', 'models', 'soldier.glb')
KOSTI = os.path.join(ROOT, '.cache', 'armada', 'pechota_kosti.txt')
ORIG_H = 1.855   # výška originálu v Idle_Gun po přidání přilby (temeno těla 1,805, kopule 1,845, týmový hřeben 1,854)
POSE = 'CharacterArmature|Idle_Gun'
ALIAS = {'body': 'Chest'}
SOLDIER_TRIS = 7752   # tělo z glb (Body 3106 + Legs 1778 + Head 2308 + Feet 560): samo přesahuje rozpočet SPEC 3000


def frame(f, u):
    """Matice 3x3 se sloupci (side, forward, up), f = směr podél dílu, u = přibližně nahoru."""
    f = Vector(f).normalized()
    if abs(Vector(u).normalized().dot(f)) > 0.99:
        u = Vector((0, 1, 0)) if abs(f.y) < 0.9 else Vector((0, 0, 1))
    u = (Vector(u) - f * Vector(u).dot(f)).normalized()
    s = f.cross(u)
    return Matrix(((s.x, f.x, u.x), (s.y, f.y, u.y), (s.z, f.z, u.z)))


def frame_z(f, u):
    """Matice 3x3 se sloupci (X, Y, Z=f): válec ve směru f."""
    f = Vector(f).normalized()
    if abs(Vector(u).normalized().dot(f)) > 0.99:
        u = Vector((0, 1, 0)) if abs(f.y) < 0.9 else Vector((0, 0, 1))
    u = (Vector(u) - f * Vector(u).dot(f)).normalized()
    x = u.cross(f)
    return Matrix(((x.x, u.x, f.x), (x.y, u.y, f.y), (x.z, u.z, f.z)))


def make(k, typ, coll, height=1.78):
    return Pech(k, typ, coll, height)


class Pech:
    """Kompatibilní s render.py: coll, nodes, stats(), parts. Stavební metody (plate, box, cyl, rod…) jsou z kit.Model."""

    def __init__(self, k, typ, coll=None, height=1.78):
        self.k = k
        self.typ = typ
        self.F = height / ORIG_H
        self.coll = coll or bpy.data.collections.new(typ)
        if coll is None:
            bpy.context.scene.collection.children.link(self.coll)
        self.nodes = {}
        self.parts = 0
        self.attach = {}
        self.M = k.Model.__new__(k.Model)
        self.M.typ = typ
        self.M.coll = self.coll
        self.M.nodes = self.nodes
        self.M.parts = 0
        self.M._link = self._link
        self.M.world = lambda n: Vector((0, 0, 0))
        self.node('body', (0, 0, 0))
        self._import()

    def __getattr__(self, n):
        if n in ('plate', 'box', 'cyl', 'rod', 'team_panel', 'optic', 'vents', 'light', 'antenna'):
            return getattr(self.__dict__['M'], n)
        raise AttributeError(n)

    def node(self, name, loc, parent=None):
        e = bpy.data.objects.new(f'{self.typ}_{name}', None)
        e.empty_display_size = 0.1
        self.coll.objects.link(e)
        e.location = Vector(loc) * self.F
        self.nodes[name] = e
        return e

    def _import(self):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=GLB)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
        for o in list(new):
            if o.name.startswith('Icosphere') or o.name == 'RootNode':
                bpy.data.objects.remove(o)
                new.remove(o)
        self.arm = next(o for o in new if o.type == 'ARMATURE')
        self.arm.parent = None
        self.body = [o for o in new if o.type == 'MESH']
        for o in list(new):
            if o.type == 'EMPTY':
                bpy.data.objects.remove(o)
                new.remove(o)
        for o in new:
            self.coll.objects.link(o)
        self.arm.rotation_mode = 'QUATERNION'
        self.arm.scale = self.arm.scale * self.F
        for o in self.body:   # svařit rozpojené vrcholy (ploché stínování zůstává ze sharp_face, UV a váhy se nemění); bez toho kontrola normál hlásí falešné chyby
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
            bm.to_mesh(o.data)
            bm.free()
        sc = bpy.context.scene
        self.arm.animation_data.action = bpy.data.actions[POSE]
        sc.frame_set(1)
        bpy.context.view_layer.update()
        self.A = self.arm.matrix_world.copy()
        self.skin = {}
        for pb in self.arm.pose.bones:
            self.skin[pb.name] = pb.matrix @ pb.bone.matrix_local.inverted()   # rest -> pose v prostoru kostry
        mb = {pb.name: pb.matrix_basis.copy() for pb in self.arm.pose.bones}
        self.bone_pos = {pb.name: (self.A @ pb.head) / self.F for pb in self.arm.pose.bones}
        self.arm.animation_data_clear()   # póza zmrazená, ve showcase se nehýbe
        for pb in self.arm.pose.bones:
            pb.rotation_mode = 'QUATERNION'
            pb.matrix_basis = mb[pb.name]
        bpy.context.view_layer.update()

    def recolor(self, mapping):
        for o in self.body:
            for s in o.material_slots:
                key = mapping.get(s.material.name if s.material else '')
                if key:
                    s.material = self.k.mat(key)

    def _link(self, me, n, node):
        """Mesh je v metrech originálu (pozice Idle_Gun); převede se do rest prostoru kostry a připne tuhou vahou k jedné kosti."""
        bone = ALIAS.get(node, node)
        if bone not in self.skin:
            raise KeyError(f'kost {bone} neexistuje')
        M = self.skin[bone].inverted() @ self.A.inverted() @ Matrix.Scale(self.F, 4)
        me.transform(M)
        me.update()
        o = bpy.data.objects.new(f'{self.typ}_{n}', me)
        self.coll.objects.link(o)
        o.parent = self.arm
        vg = o.vertex_groups.new(name=bone)
        vg.add(list(range(len(me.vertices))), 1.0, 'REPLACE')
        md = o.modifiers.new('Armature', 'ARMATURE')
        md.object = self.arm
        self.parts += 1
        self.attach.setdefault(bone, []).append(n)
        return o

    # ---------- díly v orientaci (směr f podél dílu, u nahoru)
    def obox(self, size, center, f, u, node, m='pancir', name='box', taper=(0, 0), seam=0.05, ch=0.0, tri=False):
        """Kvádr (šířka přes, délka podél f, výška podél u) se středem center."""
        R = frame(f, u).to_4x4()
        return self.M.box(size, (0, 0, 0), node, m, taper=taper, ch=ch, name=name, seam=seam, tri=tri,
                          rot=Matrix.Translation(Vector(center)) @ R)

    def ocyl(self, r, h, center, f, node, m='grafit', seg=10, r2=None, name='val', u=(0, 0, 1)):
        R = frame_z(f, u).to_4x4()
        # válec se postaví v počátku, otočí R a posune do center (cyl: loc se aplikuje po rot)
        return self.M.cyl(r, h, Vector(center), 'Z', node, m, seg, r2=r2, name=name, rot=R)

    # ---------- fazetovaný pancéřový plát (zkosený, se spárami) v orientaci f/u
    def slab(self, center, size, f, u, node, m='pancir', taper=(0.0, 0.0), ch=0.012, seam=0.011, name='plat', shift=(0.0, 0.0), bevel=0.003):
        """Plát (šířka přes s, délka podél f, tloušťka podél u) se středem center. taper zúží vnější stěnu (+u), ch = zkosení hran,
        shift posune vnější stěnu (přes, podél). Pláty mají spáry (inset) jako na tank_v2."""
        w, l, t = size
        c = min(ch, t * 0.45)
        tw, tl = max(w * (1 - taper[0]) - 2 * c, 0.01), max(l * (1 - taper[1]) - 2 * c, 0.01)
        R = frame(f, u)

        def rect(ww, ll, z, dx=0.0, dy=0.0):
            return [Vector(center) + R @ Vector((x + dx, y + dy, z)) for x, y in
                    ((-ww / 2, -ll / 2), (ww / 2, -ll / 2), (ww / 2, ll / 2), (-ww / 2, ll / 2))]
        secs = [rect(w, l, -t / 2), rect(w, l, t / 2 - c), rect(tw, tl, t / 2, shift[0], shift[1])]
        return self.M.plate(secs, node, m, seam=seam, depth=0.006, name=name, bevel=bevel)

    def loft(self, rings, node, m='pancir', seam=0.012, name='kopule', bevel=0.003):
        """Zavřený loft přes řezy (seznamy Vector)."""
        return self.M.plate(rings, node, m, seam=seam, depth=0.006, name=name, bevel=bevel)

    def ring(self, z, cx, cy, rx, ryf, ryb, n=8, rot=22.5):
        """Osmiúhelníkový řez (elipsa, jiný poloměr vpředu (−y) a vzadu) ve výšce z."""
        pts = []
        for i in range(n):
            a = math.radians(rot + i * 360 / n)
            sy = math.sin(a)
            pts.append(Vector((cx + rx * math.cos(a), cy + sy * (ryf if sy < 0 else ryb), z)))
        return pts

    def P(self, bone):
        return self.bone_pos[bone].copy()

    def lerp(self, a, b, t):
        return self.P(a).lerp(self.P(b), t)

    # ---------- zbraň v pravé ruce (kost Wrist.R), osa zbraně míří dopředu a o phi dolů
    def hold(self, phi=0.7, palm=(-0.207, -0.075, 0.955)):
        self.palm = Vector(palm)
        self.wd = Vector((0, -math.cos(phi), -math.sin(phi)))
        self.wu = Vector((0, -math.sin(phi), math.cos(phi)))

    def wp(self, a, v=0.0, s=0.0):
        return self.palm + self.wd * a + self.wu * v + Vector((s, 0, 0))

    def wslab(self, a, v, size, m='pancir', name='zbran', taper=(0, 0), ch=0.008, s=0.0, seam=0.01, shift=(0, 0)):
        return self.slab(self.wp(a, v, s), size, self.wd, self.wu, 'Wrist.R', m, taper, ch, seam, name, shift)

    def wcyl(self, a, v, r, h, m='cerna', seg=8, r2=None, name='hlaven', s=0.0):
        return self.ocyl(r, h, self.wp(a, v, s), self.wd, 'Wrist.R', m, seg, r2, name, u=self.wu)

    # ---------- společné díly výstroje
    def helmet(self, heavy=1.0, team=True, crest=True, name='helma'):
        """Fazetovaná kopule přilby nad hledím (hledí z těla zůstává, přebarvené na optiku) + ušní boxy, zadní štít, týmový hřeben."""
        cx, cy = 0.004, -0.148
        g = heavy
        rings = [self.ring(1.672, cx, cy, 0.135 * g, 0.152, 0.150), self.ring(1.735, cx, cy, 0.128 * g, 0.148, 0.150),
                 self.ring(1.795, cx, cy, 0.103 * g, 0.122, 0.125), self.ring(1.845, cx, cy, 0.056 * g, 0.072, 0.078)]
        self.loft(rings, 'Head', 'pancir', name=name + '_kopule')
        # čelní hrana nad hledím (šikmý kšilt)
        self.slab((cx, -0.292, 1.705), (0.19 * g, 0.045, 0.03), (0, 0, 1), (0, -1, 0.25), 'Head', 'grafit', name=name + '_ksilt', seam=0)
        # zadní krční štít
        self.slab((cx, -0.002, 1.62), (0.16 * g, 0.11, 0.04), (0, 0, 1), (0, 1, 0), 'Head', 'pancir', taper=(0.2, 0.25), name=name + '_zada')
        for s in (-1, 1):   # ušní boxy se sluchátky a týmový pruh na boku
            self.ocyl(0.04, 0.05, (cx + s * 0.13 * g, cy + 0.0, 1.635), (s, 0, 0), 'Head', 'cerna', 8, name=name + '_ucho')
            if team:
                self.slab((cx + s * 0.131 * g, cy - 0.01, 1.745), (0.085, 0.1, 0.012), (0, -1, 0), (s, 0, 0), 'Head', 'team', ch=0.0, seam=0, name='team_helma_bok', bevel=0)
        if crest and team:
            self.slab((cx, cy - 0.005, 1.848), (0.05, 0.21, 0.012), (0, -1, 0), (0, 0, 1), 'Head', 'team', ch=0.0, seam=0, name='team_helma_hreben', bevel=0)
        self.visor()

    def visor(self, g=1.0):
        """Klínové hledí: horní a spodní pancéřový klín, mezi nimi úzký tyrkysový průzor (hledí těla zůstává pod nimi)."""
        cx = 0.004
        self.slab((cx, -0.30, 1.685), (0.2, 0.055, 0.032), (0, 0, 1), (0, -1, 0.45), 'Head', 'pancir', taper=(0.2, 0.35), ch=0.01, seam=0.01, name='hledi_horni')
        self.slab((cx, -0.298, 1.575), (0.19, 0.05, 0.032), (0, 0, 1), (0, -1, -0.4), 'Head', 'pancir', taper=(0.2, 0.35), ch=0.01, seam=0.01, name='hledi_spodni')

    def paint(self):
        self.recolor({'Swat': 'hrany', 'Swat_Black': 'cerna', 'Visor': 'optika'})

    def torso(self, heavy=1.0, team_belt=False):
        """Hrudní pancíř (čelní plát + hřbet), límec, pás s kapsami."""
        h = heavy
        for sx in (-1, 1):   # hrudní plát jako klín: dvě poloviny ve V se spárou uprostřed, zkosené hrany
            n = Vector((sx * 0.32, -1, 0.08)).normalized()
            self.slab((0.004 + sx * 0.088 * h, -0.222, 1.325), (0.19 * h, 0.27, 0.075), (0, 0, 1), n, 'Chest', 'pancir', taper=(0.25, 0.3), ch=0.02, seam=0.011, name='hrud')
        self.slab((0.004, -0.276, 1.20), (0.26 * h, 0.15, 0.04), (0, 0, 1), (0, -1, 0), 'Torso', 'pancir', taper=(0.2, 0.2), ch=0.012, name='bricho')
        self.slab((0.004, -0.265, 1.325), (0.07, 0.17, 0.03), (0, 0, 1), (0, -1, 0), 'Chest', 'grafit', taper=(0.3, 0.2), ch=0.008, name='hrud_zebro', seam=0)
        self.slab((0.004, -0.282, 1.39), (0.10, 0.012, 0.014), (0, 0, 1), (0, -1, 0), 'Chest', 'optika', ch=0, seam=0, name='kontrolka_hrud', bevel=0)
        self.slab((0.004, -0.085, 1.468), (0.42 * h, 0.24, 0.05), (0, -1, 0), (0, 0, 1), 'Chest', 'pancir', taper=(0.22, 0.2), ch=0.014, name='limec')
        self.slab((0.004, 0.065, 1.30), (0.34 * h, 0.34, 0.07), (0, 0, 1), (0, 1, 0), 'Chest', 'pancir', taper=(0.25, 0.2), ch=0.014, name='hrbet')

    def belt(self, team=False):
        self.slab((0.004, -0.222, 0.94), (0.40, 0.10, 0.05), (0, 0, 1), (0, -1, 0), 'Hips', 'grafit', ch=0.01, seam=0, name='opasek')
        self.slab((0.004, -0.250, 0.945), (0.09, 0.07, 0.025), (0, 0, 1), (0, -1, 0), 'Hips', 'team' if team else 'pancir', ch=0.006, seam=0, name='prezka')
        for s in (-1, 1):
            self.slab((0.004 + s * 0.17, -0.19, 0.885), (0.10, 0.12, 0.07), (0, 0, 1), (s, -0.4, 0), 'Hips', 'cerna', ch=0.008, seam=0, name='kapsa')

    def pauldrons(self, size=1.0, team=True):
        """Ramenní pláty: 3 šikmé segmenty po oblouku přes rameno, prostřední má týmovou plochu."""
        for s, side in ((1, 'L'), (-1, 'R')):
            j = self.P(f'UpperArm.{side}') + Vector((0, 0, 0.02))
            for i, th in enumerate((10, 42, 74)):
                t = math.radians(th)
                n = Vector((s * math.sin(t), 0, math.cos(t)))
                c = j + n * (0.075 + 0.006 * size)
                w = (0.085, 0.09, 0.075)[i]
                self.slab(c, (w, 0.19 * size - 0.02 * i, 0.034), (0, -1, 0), n, f'UpperArm.{side}', 'pancir', taper=(0.15, 0.2), ch=0.012, seam=0.01, name='rameno')
                if team and i == 1:
                    self.slab(c + n * 0.024, (0.05 * size + 0.02, 0.12 * size, 0.012), (0, -1, 0), n, f'UpperArm.{side}', 'team', ch=0, seam=0, name='team_rameno', bevel=0)

    def legs(self, thigh=1.0, shin=True, knee=True):
        for s, side in ((1, 'L'), (-1, 'R')):
            ub, lb = f'UpperLeg.{side}', f'LowerLeg.{side}'
            J, K = self.P(ub), self.P(lb)
            d = (K - J)
            L = d.length
            d.normalize()
            nf = Vector((0, -1, 0))
            self.slab(J + d * L * 0.45 + nf * 0.105 + Vector((s * 0.01, 0, 0)), (0.14 * thigh, L * 0.55, 0.05), d, nf, ub, 'pancir', taper=(0.2, 0.25), ch=0.012, name='stehno')
            if knee:
                self.slab(K + nf * 0.095, (0.13, 0.12, 0.05), d, nf + Vector((0, 0, 0.3)), lb, 'grafit', taper=(0.2, 0.2), ch=0.012, name='koleno', seam=0)
            if shin:
                F = self.P(f'Foot.{side}')
                A = K + (Vector((F.x, F.y, 0.11)) - K) * 1.0
                sd = (A - K).normalized()
                self.slab(K.lerp(A, 0.52) + nf * 0.085, (0.12, (A - K).length * 0.6, 0.045), sd, nf, lb, 'pancir', taper=(0.2, 0.25), ch=0.012, name='holen')

    def arms(self, guard=1.0, left=True):
        """Chrániče předloktí (vnější strana)."""
        for s, side in ((1, 'L'), (-1, 'R')):
            if side == 'L' and not left:
                continue
            E, W = self.P(f'LowerArm.{side}'), self.P(f'Wrist.{side}')
            d = (W - E)
            L = d.length
            d.normalize()
            self.slab(E + d * L * 0.5 + Vector((s * 0.078, 0.0, 0.0)), (0.11 * guard, L * 0.62, 0.04), d, Vector((s, 0, 0)), f'LowerArm.{side}', 'pancir', taper=(0.2, 0.25), ch=0.01, name='predlokti')

    def stats(self):
        dg = bpy.context.evaluated_depsgraph_get()
        tris = 0
        lo = Vector((1e9,) * 3)
        hi = Vector((-1e9,) * 3)
        for o in self.coll.objects:
            if o.type != 'MESH':
                continue
            tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            W = o.matrix_world
            for v in me.vertices:
                w = W @ v.co
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
            ev.to_mesh_clear()
        return {'tris': tris, 'tris_telo': SOLDIER_TRIS, 'tris_vystroj': tris - SOLDIER_TRIS,
                'min': [round(v, 2) for v in lo], 'max': [round(v, 2) for v in hi],
                'size': [round(h - l, 2) for l, h in zip(lo, hi)], 'parts': self.parts,
                'nodes': {k: [round(v, 2) for v in e.location] for k, e in self.nodes.items()}}

    def write_bones(self):
        """Dokončí model (šířka Bevelu z metrů do lokálních jednotek kostry) a zapíše sekci typu do .cache/armada/pechota_kosti.txt."""
        sc = self.A.to_scale().x
        for o in self.coll.objects:
            if o.type == 'MESH':
                for md in o.modifiers:
                    if md.type == 'BEVEL':
                        md.width = md.width / sc
        head = ['KOSTI soldier.glb (jména z Blenderu; v glTF bez tečky, např. Wrist.R = WristR). Díl výstroje = jeden mesh, vertex group',
                'váha 1 na jedné kosti + Armature. Souřadnice v metrech originálu (Idle_Gun, tělo 1,805 m), ve showcase × F',
                '(soldier/rocket/medic/engi/sniper 0,960, hero 1,044). Předek −Y, pravá ruka −X (zbraň na Wrist.R).', '']
        secs = {}
        if os.path.exists(KOSTI):
            cur = None
            for ln in open(KOSTI, encoding='utf-8').read().split('\n'):
                if ln.startswith('## '):
                    cur = ln[3:].strip()
                    secs[cur] = []
                elif cur:
                    secs[cur].append(ln)
        lines = []
        for b, ns in sorted(self.attach.items()):
            cnt = {}
            for n in ns:
                cnt[n] = cnt.get(n, 0) + 1
            lines.append(f'{b}: ' + ', '.join(f'{n}×{c}' if c > 1 else n for n, c in cnt.items()))
        secs[self.typ] = lines + ['']
        os.makedirs(os.path.dirname(KOSTI), exist_ok=True)
        with open(KOSTI, 'w', encoding='utf-8') as f:
            f.write('\n'.join(head) + '\n')
            f.write('Kosti kostry (62): ' + ', '.join(sorted(self.skin)) + '\n\n')
            f.write('Tělo (původní meshe Swat_Body, Swat_Legs, Swat_Head, Swat_Feet, 7752 tris) zůstává s vahami z glb.\n\n')
            for t in ('soldier', 'rocket', 'medic', 'engi', 'sniper', 'hero'):
                if t in secs:
                    f.write(f'## {t}\n' + '\n'.join(secs[t]).rstrip() + '\n\n')
