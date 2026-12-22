"""Showcase „Armada“: všechny modely armády v jedné scéně (headless bpy).

    .cache/bpyenv/bin/python tools/blender/armada/build_scene.py [--render] [--fast]

Otevře knihovnu (assets/models/armada/knihovna.blend), postaví všechny modely ze skupin do scény „Armada“
(základna uprostřed, vozidla v řadách před ní, letectvo nad nimi, pěchota v hloučku),
uloží assets/models/armada/armada.blend (necommituje se) a volitelně vyrenderuje přehled do .cache/armada/armada_*.png.
"""
import sys, os, math, importlib.util
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import render as R  # noqa: E402

LAYOUT = {
    # budovy: základna (x, y v m, otočení ve stupních)
    'hq': (0, 40, 0), 'factory': (-40, 42, 0), 'barracks': (38, 44, 0), 'refinery': (-78, 40, 0),
    'power': (70, 70, 0), 'dorm': (64, 40, 0), 'pump': (-66, 74, 0), 'depot': (-40, 76, 0),
    'radar': (20, 78, 0), 'repair': (-6, 80, 0), 'heliport': (100, 44, 0), 'airbase': (110, 84, 0),
    'silo': (-110, 80, 0), 'mg': (-24, 12, 0), 'rturret': (24, 12, 0), 'aa': (50, 14, 0),
    # pásová vozidla (první řada), htank uprostřed
    'htank': (0, -6, 0), 'tank': (-14, -6, 0), 'apc': (14, -6, 0), 'arty': (-27, -6, 0), 'aav': (27, -6, 0),
    # kolová (druhá řada)
    'scout': (-12, -24, 0), 'raider': (-4, -24, 0), 'mech': (6, -24, 0), 'harv': (18, -24, 0),
    # letectvo (na zemi vlevo, ve hře ve vzduchu)
    'heli': (-60, -10, 0), 'hcarrier': (-84, -10, 0), 'strike': (-60, -32, 0), 'recon': (-84, -32, 0), 'drone': (-44, -24, 0),
    # pěchota v hloučku vpravo vpředu
    'hero': (40, -22, 0), 'soldier': (37.5, -21, 0), 'rocket': (42.5, -21, 0), 'medic': (38.5, -24, 0),
    'engi': (41.5, -24, 0), 'sniper': (44.5, -23, 0),
}
GROUPS = ['vozidla', 'vozidla2', 'letectvo', 'pechota', 'budovy']


def find_models():
    out = {}
    for g in GROUPS:
        d = os.path.join(HERE, g)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith('.py') and not f.startswith('_'):
                out[f[:-3]] = os.path.join(d, f)
    return out


def main():
    render = '--render' in sys.argv
    fast = '--fast' in sys.argv
    bpy.ops.wm.open_mainfile(filepath=R.LIB)
    sc = bpy.data.scenes.new('Armada')
    try:
        bpy.context.window_manager.windows[0].scene = sc
    except Exception:
        pass
    import kit
    report = []
    for typ, path in find_models().items():
        if typ not in LAYOUT:
            report.append(f'{typ}: bez místa v LAYOUT, přeskočeno')
            continue
        gd = os.path.dirname(path)
        for k in [k for k in sys.modules if k.startswith('_spol')]:
            del sys.modules[k]   # každá skupina má vlastní _spol.py
        if gd in sys.path:
            sys.path.remove(gd)
        sys.path.insert(0, gd)
        try:
            mod = R.load_module(path)
        except Exception as e:
            report.append(f'{typ}: CHYBA načtení {e!r}')
            continue
        coll = bpy.data.collections.new(typ)
        sc.collection.children.link(coll)
        try:
            m = mod.build(kit, coll)
        except Exception as e:  # jeden rozbitý model nesmí shodit celou scénu
            report.append(f'{typ}: CHYBA {e!r}')
            continue
        x, y, rz = LAYOUT[typ]
        roots = [o for o in coll.all_objects if o.parent is None]
        for o in roots:
            o.location = o.location + Vector((x, y, 0))
            o.rotation_euler.z += math.radians(rz)
        report.append(f'{typ}: OK')
    bpy.context.view_layer.update()
    # podlaha, slunce, obloha
    cam = R.stage(sc, 120, Vector((0, 20, 0)))
    out = os.path.join(ROOT, 'assets/models/armada/armada.blend')
    if render:
        sc.cycles.samples = 12 if fast else 48
        sc.render.resolution_x, sc.render.resolution_y = (1280, 720) if fast else (2400, 1350)
        shots = {'celek': (Vector((0, 28, 0)), 62, -22, 42, 35), 'jednotky': (Vector((-12, -16, 2)), 30, -18, 28, 40),
                 'zakladna': (Vector((0, 55, 4)), 52, -15, 45, 35), 'letectvo': (Vector((-68, -21, 3)), 18, -30, 32, 45)}
        for name, (c, r, az, el, lens) in shots.items():
            R.aim(cam, c, r, az, el, lens)
            sc.render.filepath = os.path.join(R.OUT, f'armada_{name}.png')
            bpy.ops.render.render(write_still=True, scene=sc.name)
    # pomocné scény náhledů pryč, ať se v souboru nikdo neztratí
    for s in list(bpy.data.scenes):
        if s.name == 'nahled':
            bpy.data.scenes.remove(s)
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print('SCENA', out)
    print('\n'.join(report))


if __name__ == '__main__':
    main()
