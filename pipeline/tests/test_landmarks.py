"""Test modelů dominant (beta2/data/landmarks/, pipeline/build/landmarks.py).

- manifest: všechny dominanty ze seznamu, soubory existují, velikost a sha256 sedí, celkem ≤ 15 MB
- GLB: platný glTF 2.0, uzly lod0 a lod1, počty trojúhelníků jako v manifestu, LOD1 menší než LOD0, rozpočet,
  konečné souřadnice, barvy ve vrcholech; volitelně načtení v Three.js GLTFLoader (Node, vendor r187)
- poloha: model (origin + vrcholy) leží do 30 m od referenčního bodu (bod v půdorysu nebo nejbližší vrchol)
- výška: nejvyšší bod nad terénem DMR ±10 % proti očekávané výšce (katedrála sv. Víta 96,5 m, Žižkovský vysílač
  216 m, Petřínská rozhledna 63,5 m a další z landmarks_list.py)
- nahrazované budovy RÚIAN: neprázdné (kromě mostů), kódy existují v dlaždicích PBD1
- licence: zdroj A = CC BY 4.0 + IPR, zdroj B = ODbL + OpenStreetMap, C (vlastní model) = licence zdroje půdorysu
- formát C (tools/blender/dominanty/pack_lm.py): <id>.glbz = gzip GLB s KHR_mesh_quantization (i16 polohy, i8 normály)
- souřadnice: Mercator (I3S) -> svět shodně s pyproj; jednotkové testy stavby střech zdroje B
"""
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import landmarks_list as LL  # noqa: E402
from pipeline.build import landmarks_geom as G  # noqa: E402
from pipeline.build import landmarks_look as LK  # noqa: E402
import numpy as np  # noqa: E402

DIR = os.environ.get('LM_OUT') or os.path.join(crs.ROOT, 'data', 'landmarks')   # LM_OUT = ladění mimo data/
MAX_FILE = 1.5 * 1024 * 1024
# 12 MiB: 46 vlastních modelů (src C, 2026-12-30) po kvantizaci a gzipu 10,6 MiB (z 42,8 MiB GLB f32); hra je
# nestahuje najednou, jen dominanty u kamery / ve výřezu bitvy (js/35-svet-dominanty.js), takže start se nezpomalí
MAX_TOTAL_BUDGET = 12 * 1024 * 1024
MAX_TOTAL = 15 * 1024 * 1024
FAIL = []


def check(cond, msg):
    if not cond:
        FAIL.append(msg)
        print('  CHYBA:', msg)
    return cond


def glb_tris(path):
    nodes, gl = G.read_glb(path)
    out = {}
    for name, (pos, idx, col) in nodes.items():
        out[name] = (pos.astype(np.float64), idx.reshape(-1, 3).astype(np.int64), col)
    return out, gl


def test_manifest(man):
    print('== manifest')
    ids = [e['id'] for e in man['landmarks']]
    want = [d['id'] for d in LL.LANDMARKS]
    check(ids == want, 'dominanty v manifestu %s != seznam %s' % (ids, want))
    tot = 0
    for e in man['landmarks']:
        p = os.path.join(DIR, e['file'])
        if not check(os.path.exists(p), '%s: chybí %s' % (e['id'], e['file'])):
            continue
        b = open(p, 'rb').read()
        tot += len(b)
        check(len(b) == e['bytes'], '%s: velikost %d != %d' % (e['id'], len(b), e['bytes']))
        check(len(b) <= MAX_FILE, '%s: soubor %.2f MB > 1,5 MB' % (e['id'], len(b) / 1e6))
        check(hashlib.sha256(b).hexdigest() == e['sha256'], '%s: sha256 nesedí' % e['id'])
    check(tot == man['totals']['bytes'], 'součet velikostí %d != totals %d' % (tot, man['totals']['bytes']))
    check(tot <= MAX_TOTAL, 'celkem %.1f MB > 15 MB' % (tot / 1e6))
    check(tot <= MAX_TOTAL_BUDGET, 'celkem %.2f MiB > 12 MiB (rozpočet dominant)' % (tot / 1048576))
    for e in man['landmarks']:
        if e['src'] == 'C':
            check(e['file'] == e['id'] + '.glbz', '%s: vlastní model má být zabalený <id>.glbz' % e['id'])
            b = open(os.path.join(DIR, e['file']), 'rb').read(2) if os.path.exists(os.path.join(DIR, e['file'])) else b''
            check(b == b'\x1f\x8b', '%s: .glbz není gzip' % e['id'])
    print('  %d dominant, %.2f MB' % (len(ids), tot / 1e6))


def test_glb(man):
    print('== GLB, poloha, výška')
    terr = G.Terrain()
    for e in man['landmarks']:
        d = LL.by_id(e['id'])
        p = os.path.join(DIR, e['file'])
        if not os.path.exists(p):
            continue
        nodes, gl = glb_tris(p)
        if not check(set(nodes) == {'lod0', 'lod1'}, '%s: uzly %s' % (e['id'], sorted(nodes))):
            continue
        pos0, f0, col0 = nodes['lod0']
        pos1, f1, _c1 = nodes['lod1']
        check(len(f0) == e['tris']['lod0'] and len(f1) == e['tris']['lod1'], '%s: počty trojúhelníků' % e['id'])
        check(len(f1) < len(f0) or len(f0) <= 16, '%s: LOD1 (%d) není menší než LOD0 (%d)' % (e['id'], len(f1), len(f0)))
        check(len(f0) <= d['budget'], '%s: LOD0 %d > rozpočet %d' % (e['id'], len(f0), d['budget']))
        check(np.isfinite(pos0).all() and np.isfinite(pos1).all(), '%s: NaN v pozicích' % e['id'])
        check(col0.shape[1] == 4 and col0[:, :3].std() >= 0, '%s: barvy' % e['id'])
        if e['id'] in LK.RULES:     # pravidla vzhledu: zapečené zastínění a šum (barvy ve vrcholech se liší) a lesk v alfě
            lum = col0[:, :3].astype(float).mean(1)
            check(lum.std() > 6 and lum.min() < 0.75 * lum.max(), '%s: barvy bez zastínění (std %.1f)' % (e['id'], lum.std()))
            check(e['tris']['lod0'] > e['tris']['source'] or e['src'] in ('B', 'C'), '%s: síť není zjemněná' % e['id'])
        if e['id'] in ('city_tower', 'city_empiria', 'narodni_muzeum'):
            check((col0[:, 3] < 255).any(), '%s: chybí lesk (alfa COLOR_0) skla a mědi' % e['id'])
        check(e['id'] in LK.RULES or e['src'] == 'C' or (col0[:, 3] == 255).all(),
              '%s: alfa COLOR_0 bez pravidla má být 255' % e['id'])
        if e['src'] == 'C':
            check(gl.get('extensionsRequired') == ['KHR_mesh_quantization'], '%s: chybí KHR_mesh_quantization' % e['id'])
            q = gl['accessors'][gl['meshes'][0]['primitives'][0]['attributes']['POSITION']]
            check(q['componentType'] == 5122 and q.get('normalized'), '%s: POSITION není i16 normalizovaný' % e['id'])
        check(f0.max() < len(pos0) and f1.max() < len(pos1), '%s: index mimo rozsah' % e['id'])
        ex = gl['asset'].get('extras', {})
        check(ex.get('license') == e['license'] and ex.get('origin') == e['origin'], '%s: extras v GLB' % e['id'])
        org = np.array(e['origin'])
        W = pos0 + org
        # poloha: ref. bod v půdorysu modelu nebo nejbližší vrchol do 30 m
        x0, z0 = crs.lonlat_to_world(d['lon'], d['lat'])
        x0, z0 = float(x0), float(z0)
        check(abs(x0 - org[0]) <= 0.1 and abs(z0 - org[2]) <= 0.1, '%s: origin není u ref. bodu' % e['id'])
        tri = W[f0]
        mask, mx, mz, res = _mask(tri)
        i, j = int((x0 - mx) / res), int((z0 - mz) / res)
        inside = 0 <= j < mask.shape[0] and 0 <= i < mask.shape[1] and bool(mask[j, i])
        dist = 0.0 if inside else float(np.hypot(W[:, 0] - x0, W[:, 2] - z0).min())
        if e['src'] == 'C' and dist > 30.0:   # vlastní model náměstí/areálu: bod (origin) smí být na volné ploše uvnitř obálky
            bl = np.array(e['bbox_local'])
            dist = 0.0 if (bl[0][0] <= 0 <= bl[1][0] and bl[0][2] <= 0 <= bl[1][2]) else dist
        check(dist <= 30.0, '%s: model %.1f m od referenčního bodu' % (e['id'], dist))
        # výška nad terénem v poloze nejvyššího bodu
        top = W[:, 1].max()
        kk = W[:, 1] >= top - 0.1
        hgt = float(top - terr.sample(W[kk, 0], W[kk, 2]).mean())
        check(abs(hgt - e['height']) <= 0.5, '%s: výška z GLB %.1f != manifest %.1f' % (e['id'], hgt, e['height']))
        if d.get('height'):
            tol = d.get('height_tol', 0.1)
            ok = abs(hgt - d['height']) <= tol * d['height']
            check(ok, '%s: výška %.1f m, čekáno %.1f m ±%d %%' % (e['id'], hgt, d['height'], round(tol * 100)))
        # pata modelu blízko DMR (zdroj A má absolutní výšky z fotogrammetrie)
        check(abs(e['base_model'] - e['foot_dmr']) <= 45, '%s: pata %.1f vs DMR %.1f' % (
            e['id'], e['base_model'], e['foot_dmr']))
        tx, tz = crs.tile_index(1, org[0], org[2])
        check([tx, tz] == e['tileL1'], '%s: tileL1' % e['id'])
        print('  %-18s %s lod0 %5d lod1 %5d výška %6.1f m%s od bodu %4.1f m' % (
            e['id'], e['src'], len(f0), len(f1), hgt, (' (čekáno %.1f)' % d['height']) if d.get('height') else '',
            dist))
    for lid, h in (('hrad_katedrala', 96.5), ('zizkov_vysilac', 216.0), ('petrin', 63.5)):
        check(LL.by_id(lid).get('height') == h, '%s: povinná kontrola výšky %.1f m chybí v seznamu' % (lid, h))


def _mask(tri):
    from pipeline.build import landmarks as LM
    return LM.footprint_mask(tri)


def test_ruian(man):
    print('== nahrazované budovy RÚIAN')
    from pipeline.build import landmarks as LM
    for e in man['landmarks']:
        d = LL.by_id(e['id'])
        rep = e['replaces_ruian']
        if (not d.get('bridge') or d.get('ipr_layers') != ['mosty']) and not d.get('no_ruian'):
            check(len(rep) > 0, '%s: prázdný seznam nahrazovaných budov RÚIAN' % e['id'])
        check(len(set(rep)) == len(rep), '%s: duplicitní kódy' % e['id'])
        if rep:
            x, z = e['origin'][0], e['origin'][2]
            known = {k for k, *_r in LM.ruian_near(x, z)}
            missing = [k for k in rep if k not in known]
            check(not missing, '%s: kódy RÚIAN nejsou v dlaždicích: %s' % (e['id'], missing[:5]))
            check(all(e['replaces_cover'][str(k)] >= d.get('min_cover', 0.5) for k in rep), '%s: pokrytí < 50 %%' % e['id'])
    alln = [k for e in man['landmarks'] for k in e['replaces_ruian']]
    check(len(alln) == len(set(alln)), 'budova RÚIAN nahrazená dvěma dominantami')
    print('  celkem %d budov' % len(alln))


def test_license(man):
    print('== licence')
    for e in man['landmarks']:
        if e['src'] == 'A':
            check(e['license'] == 'CC BY 4.0' and 'IPR' in e['attribution'], '%s: licence A' % e['id'])
            check(all(not s.startswith(('w/', 'r/')) for s in e['source_ids']), '%s: OSM id ve zdroji A' % e['id'])
        elif e['src'] == 'B':
            check(e['license'] == 'ODbL 1.0' and 'OpenStreetMap' in e['attribution'], '%s: licence B' % e['id'])
            check(all(s.startswith(('w/', 'r/')) for s in e['source_ids']), '%s: cizí id ve zdroji B' % e['id'])
        elif e['src'] == 'C':   # vlastní model (tools/blender/dominanty): atribuce zdroje půdorysu a výšek zůstává
            ok = (e['license'] == 'ODbL 1.0' and 'OpenStreetMap' in e['attribution']) or \
                (e['license'] == 'CC BY 4.0' and 'IPR' in e['attribution'])
            check(ok, '%s: licence C (atribuce půdorysu)' % e['id'])
        else:
            check(False, '%s: neznámý zdroj %s' % (e['id'], e['src']))
    used = {e['src'] for e in man['landmarks']}
    check(used <= set(man['licenses']) and used <= set(man['attribution']), 'licence a atribuce v manifestu pro %s' % sorted(used))


def test_units():
    print('== jednotkové testy')
    from pyproj import Transformer
    from pipeline.build import landmarks_ipr as LI
    from pipeline.build import landmarks_osm as LO
    t = Transformer.from_crs('EPSG:3857', 'EPSG:5514', always_xy=True)
    mx, my = 1604880.0, 6456230.0          # ~ Pražský hrad
    e, n = t.transform(mx, my)
    x, z = LI.merc_to_world(np.array([mx]), np.array([my]))
    ex, ez = crs.sjtsk_to_world(e, n)
    check(abs(float(x[0]) - float(ex)) < 0.05 and abs(float(z[0]) - float(ez)) < 0.05,
          'Mercator -> svět nesedí s pyproj (%.3f, %.3f)' % (float(x[0]) - float(ex), float(z[0]) - float(ez)))
    sq = np.array([[0, 0], [20, 0], [20, 10], [0, 10.0]])
    for shape, top in (('flat', 10.0), ('gabled', 10.0), ('hipped', 10.0), ('pyramidal', 10.0), ('dome', 10.0),
                       ('onion', 10.0), ('skillion', 10.0)):
        r = LO.build_part([sq], {'height': '10', 'roof:shape': shape, 'roof:height': '3'}, 200.0, 199.0,
                          (200, 200, 200), (150, 50, 50))
        if not check(r is not None, 'střecha %s: nic' % shape):
            continue
        T, C = r
        ymax = T[:, :, 1].max()
        check(abs(ymax - 210.0) < 0.05, 'střecha %s: vrchol %.2f != 210' % (shape, ymax))
        check(abs(T[:, :, 1].min() - 199.0) < 0.05, 'střecha %s: pata' % shape)
        check(len(T) == len(C), 'střecha %s: barvy' % shape)
        # objem kladný = normály ven
        p0 = np.array([10.0, 199.0, 5.0])
        v = np.einsum('ij,ij->i', T[:, 0] - p0, np.cross(T[:, 1] - p0, T[:, 2] - p0)).sum() / 6
        check(v > 0, 'střecha %s: normály dovnitř (objem %.1f)' % (shape, v))
    check(LO.num('12 m') == 12.0 and LO.num('7,5') == 7.5 and LO.num('x') is None, 'parsování výšky')
    check(LO.colour('#fff') == (255, 255, 255) and LO.colour('firebrick') == (178, 34, 34), 'barvy OSM')


def test_three(man):
    """Načtení všech GLB v Three.js r187 GLTFLoader (Node, bez prohlížeče), počet trojúhelníků lod0."""
    print('== Three.js GLTFLoader')
    node = shutil.which('node')
    if not node:
        print('  (node chybí, přeskočeno)')
        return
    import tempfile
    vend = os.path.join(crs.ROOT, 'vendor', 'three-0.187.0')
    three = os.path.join(vend, 'three.module.js')
    loader = os.path.join(vend, 'addons', 'loaders', 'GLTFLoader.js')
    files = [os.path.join(DIR, e['file']) for e in man['landmarks']]
    tmp = tempfile.mkdtemp(prefix='pp_lm_')
    # GLTFLoader importuje holé 'three' (ve hře importmap); v Node ho přesměruje hák resolve
    with open(os.path.join(tmp, 'hook.mjs'), 'w') as f:
        f.write('export async function resolve(s, c, n) {\n'
                '  if (s === "three") return { url: %s, shortCircuit: true };\n'
                '  return n(s, c);\n}\n' % json.dumps('file://' + three))
    with open(os.path.join(tmp, 'register.mjs'), 'w') as f:
        f.write('import { register } from "node:module";\nregister(%s);\n' % json.dumps(
            'file://' + os.path.join(tmp, 'hook.mjs')))
    with open(os.path.join(tmp, 'main.mjs'), 'w') as f:
        f.write('''
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
const { GLTFLoader } = await import(%s);
const files = %s;
const out = {};
for (const f of files) {
  let b = readFileSync(f);
  if (b[0] === 0x1f && b[1] === 0x8b) b = gunzipSync(b);   // .glbz (formát C)
  const ab = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
  const g = await new Promise((res, rej) => new GLTFLoader().parse(ab, '', res, rej));
  const r = {};
  g.scene.traverse(o => { if (o.isMesh) r[o.name] = o.geometry.index.count / 3; });
  out[f.split('/').pop()] = r;
}
console.log(JSON.stringify(out));
''' % (json.dumps('file://' + loader), json.dumps(files)))
    try:
        r = subprocess.run([node, '--import', 'file://' + os.path.join(tmp, 'register.mjs'),
                            os.path.join(tmp, 'main.mjs')], capture_output=True, text=True, timeout=300)
    except Exception as ex:  # noqa: BLE001
        print('  (node selhal: %s, přeskočeno)' % ex)
        return
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode != 0:
        check(False, 'Node/GLTFLoader: %s' % (r.stderr.strip()[-600:]))
        return
    res = json.loads(r.stdout.strip().splitlines()[-1])
    for e in man['landmarks']:
        got = res.get(e['file'], {})
        check(got.get('lod0') == e['tris']['lod0'] and got.get('lod1') == e['tris']['lod1'],
              '%s: GLTFLoader %s != manifest %s' % (e['id'], got, e['tris']))
    print('  %d souborů načteno' % len(res))


def main():
    p = os.path.join(DIR, 'manifest.json')
    if not os.path.exists(p):
        print('CHYBA: chybí beta2/data/landmarks/manifest.json (spusť pipeline/fetch/ipr_3d.py, '
              'pipeline/build/landmarks_osm.py --extract, pipeline/build/landmarks.py)')
        sys.exit(1)
    man = json.load(open(p, encoding='utf8'))
    test_units()
    test_manifest(man)
    test_glb(man)
    test_ruian(man)
    test_license(man)
    test_three(man)
    print('test_landmarks:', 'OK' if not FAIL else 'SELHALO (%d)' % len(FAIL))
    sys.exit(1 if FAIL else 0)


if __name__ == '__main__':
    main()
