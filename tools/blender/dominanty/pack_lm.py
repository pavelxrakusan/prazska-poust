"""Komprese vlastních modelů dominant pro hru: .cache/lm_out/<id>.glb -> data/landmarks/<id>.glbz + manifest.json.

    python3 tools/blender/dominanty/pack_lm.py [id …] [--src DIR] [--out DIR] [--dry]
    # replaces_cover a kontrola překryvů potřebují pipeline (PBD1, PIL) – v pp-dev:
    docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python tools/blender/dominanty/pack_lm.py

Formát .glbz (popis v data/landmarks/README.md, „Formát C“): celý soubor je gzip (mtime 0, přípona není .gz, aby server
nepřidal Content-Encoding; hra pozná podle 1f 8b, jestli ještě rozbalovat) a uvnitř je platný glTF 2.0 GLB
s rozšířením KHR_mesh_quantization (povinné, GLTFLoader r187 ho umí):
  - POSITION: SHORT normalizovaný (VEC3, krok 8 B), uzel má translation = střed obálky a scale = polovina nejdelší
    hrany (stejné ve všech osách, aby normály zůstaly platné): poloha = translation + scale · q / 32767;
  - NORMAL: BYTE normalizovaný (VEC3, krok 4 B), q = round(n · 127);
  - COLOR_0: UNSIGNED_BYTE normalizovaný VEC4 (beze změny), indexy u16 / u32 (beze změny).
Vrcholy se neslučují ani nepřeřazují (počty trojúhelníků a vrcholů jsou stejné jako v Blenderu).

Manifest: záznamy z <src>/manifest.json (všechny vlastní modely, src 'C'), licence sjednocené ('ODbL 1.0' / 'CC BY 4.0'),
skupina mimo centrum/pankrac/domov -> centrum, replaces_cover přepočítaný z dekódovaného lod0 (stejně jako
pipeline/build/landmarks.replaced_ruian), kód RÚIAN u dvou dominant zůstane jen u té s větším pokrytím.
Pořadí podle pipeline/build/landmarks_list.py. Lze pouštět opakovaně (nové GLB v lm_out = nový .glbz a sha).
"""
import gzip
import hashlib
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)

QPOS = 32767.0
MIN_COVER = {'ruzyne': 0.25}   # jako min_cover v pipeline/build/landmarks_list.py
GROUPS = ('centrum', 'pankrac', 'domov')
LIC = {'odbl': ('ODbL 1.0', 'https://opendatacommons.org/licenses/odbl/1-0/'),
       'cc': ('CC BY 4.0', 'https://creativecommons.org/licenses/by/4.0/')}
ATT_C = ('vlastní model (tools/blender/dominanty); půdorysy a výšky: © přispěvatelé OpenStreetMap, ODbL 1.0; '
         'RÚIAN © ČÚZK, CC BY 4.0; data base © IPR Praha, CC BY 4.0')


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


# ------------------------------------------------------------------------------------------------ čtení GLB (oba formáty)
CT = {5126: '<f4', 5121: 'u1', 5123: '<u2', 5125: '<u4', 5120: 'i1', 5122: '<i2'}
NC = {'VEC3': 3, 'VEC4': 4, 'SCALAR': 1}


def unpack(b):
    """Bajty souboru (GLB nebo gzip GLB) -> bajty GLB."""
    return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b


def read_any(path_or_bytes):
    """{uzel: dict(pos (V,3) f64 lokálně, nrm (V,3) f64, col (V,4) u8, idx (3N,) i64)}, json. Starý i kvantovaný GLB."""
    b = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, 'rb').read()
    b = unpack(bytes(b))
    magic, ver, total = struct.unpack('<4sII', b[:12])
    assert magic == b'glTF' and ver == 2 and total == len(b), 'není GLB 2.0'
    jl = struct.unpack('<I', b[12:16])[0]
    gl = json.loads(b[20:20 + jl])
    binb = b[28 + jl:]

    def acc(i):
        a = gl['accessors'][i]
        v = gl['bufferViews'][a['bufferView']]
        dt = np.dtype(CT[a['componentType']])
        nc = NC[a['type']]
        st = v.get('byteStride') or nc * dt.itemsize
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        raw = np.frombuffer(binb, dtype=np.uint8, count=(a['count'] - 1) * st + nc * dt.itemsize, offset=off)
        arr = np.lib.stride_tricks.as_strided(raw, shape=(a['count'], nc * dt.itemsize), strides=(st, 1)).copy()
        arr = arr.view(dt).reshape(a['count'], nc)
        if a.get('normalized'):
            arr = {5120: lambda x: np.maximum(x / 127.0, -1), 5122: lambda x: np.maximum(x / 32767.0, -1),
                   5121: lambda x: x, 5123: lambda x: x / 65535.0}[a['componentType']](arr.astype(np.float64)) \
                if a['componentType'] != 5121 else arr
        return arr if nc > 1 else arr.reshape(-1)
    out = {}
    for nd in gl['nodes']:
        pr = gl['meshes'][nd['mesh']]['primitives'][0]
        A = pr['attributes']
        pos = acc(A['POSITION']).astype(np.float64)
        s = np.array(nd.get('scale', [1, 1, 1]), float)
        t = np.array(nd.get('translation', [0, 0, 0]), float)
        pos = pos * s + t
        nrm = acc(A['NORMAL']).astype(np.float64)
        ln = np.linalg.norm(nrm, axis=1, keepdims=True)
        nrm = nrm / np.maximum(ln, 1e-9)
        out[nd['name']] = dict(pos=pos, nrm=nrm, col=acc(A['COLOR_0']).astype(np.uint8),
                               idx=acc(pr['indices']).astype(np.int64))
    return out, gl


# ------------------------------------------------------------------------------------------------ zápis kvantovaného GLB
def write_q(nodes, gl0):
    """nodes: [(jméno, pos f64 (V,3), nrm (V,3), col u8 (V,4), idx)] -> (bajty gzip, chyby {uzel: (max cm, úhel °)})."""
    parts, views, accs, meshes, gnodes, err = [], [], [], [], [], {}
    off = 0

    def add(b, target, stride=None):
        nonlocal off
        pad = (-len(b)) % 4
        v = {'buffer': 0, 'byteOffset': off, 'byteLength': len(b), 'target': target}
        if stride:
            v['byteStride'] = stride
        views.append(v)
        parts.append(b + b'\0' * pad)
        off += len(b) + pad
        return len(views) - 1
    for name, pos, nrm, col, idx in nodes:
        lo, hi = pos.min(0), pos.max(0)
        t = (lo + hi) / 2
        s = float(max((hi - lo).max() / 2, 1e-3))
        q = np.clip(np.round((pos - t) / s * QPOS), -32767, 32767).astype('<i2')
        qp = np.zeros((len(pos), 4), '<i2')
        qp[:, :3] = q
        dec = t + s * q.astype(np.float64) / QPOS
        ep = float(np.abs(dec - pos).max())
        vp = add(qp.tobytes(), 34962, 8)
        accs.append({'bufferView': vp, 'componentType': 5122, 'normalized': True, 'count': len(pos), 'type': 'VEC3',
                     'min': q.min(0).astype(int).tolist(), 'max': q.max(0).astype(int).tolist()})
        ap = len(accs) - 1
        n = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        qn = np.clip(np.round(n * 127), -127, 127).astype('i1')
        dn = qn.astype(np.float64)
        dn /= np.maximum(np.linalg.norm(dn, axis=1, keepdims=True), 1e-9)
        en = float(np.degrees(np.arccos(np.clip((dn * n).sum(1), -1, 1))).max())
        qn4 = np.zeros((len(pos), 4), 'i1')
        qn4[:, :3] = qn
        vn = add(qn4.tobytes(), 34962, 4)
        accs.append({'bufferView': vn, 'componentType': 5120, 'normalized': True, 'count': len(pos), 'type': 'VEC3'})
        an = len(accs) - 1
        vc = add(np.ascontiguousarray(col, np.uint8).tobytes(), 34962)
        accs.append({'bufferView': vc, 'componentType': 5121, 'normalized': True, 'count': len(col), 'type': 'VEC4'})
        ac = len(accs) - 1
        big = len(pos) >= 65536
        vi = add(idx.astype('<u4' if big else '<u2').tobytes(), 34963)
        accs.append({'bufferView': vi, 'componentType': 5125 if big else 5123, 'count': len(idx), 'type': 'SCALAR'})
        ai = len(accs) - 1
        meshes.append({'name': name, 'primitives': [{'attributes': {'POSITION': ap, 'NORMAL': an, 'COLOR_0': ac},
                                                    'indices': ai, 'material': 0}]})
        gnodes.append({'name': name, 'mesh': len(meshes) - 1, 'translation': [float(v) for v in t], 'scale': [s, s, s]})
        err[name] = (round(ep * 100, 3), round(en, 2))
    binb = b''.join(parts)
    gl = {'asset': dict(gl0['asset'], generator='prazska-poust tools/blender/dominanty/pack_lm.py'),
          'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'],
          'scene': 0, 'scenes': [{'nodes': list(range(len(gnodes)))}], 'nodes': gnodes, 'meshes': meshes,
          'materials': gl0['materials'], 'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(binb)}]}
    js = json.dumps(gl, ensure_ascii=False, separators=(',', ':')).encode('utf8')
    js += b' ' * ((-len(js)) % 4)
    total = 28 + len(js) + len(binb)
    glb = struct.pack('<4sII', b'glTF', 2, total) + struct.pack('<I4s', len(js), b'JSON') + js + \
        struct.pack('<I4s', len(binb), b'BIN\0') + binb
    return gzip.compress(glb, compresslevel=9, mtime=0), err


def pack_file(src, e=None):
    nodes, gl = read_any(src)
    if e is not None:   # extras v GLB = údaje záznamu manifestu (licence sjednocená, origin)
        ex = dict(gl['asset'].get('extras', {}))
        ex.update({'id': e['id'], 'license': e['license'], 'attribution': e['attribution'], 'origin': e['origin']})
        gl['asset'] = dict(gl['asset'], extras=ex)
    order = [n for n in ('lod0', 'lod1') if n in nodes]
    data, err = write_q([(n, nodes[n]['pos'], nodes[n]['nrm'], nodes[n]['col'], nodes[n]['idx']) for n in order], gl)
    back, _ = read_any(data)       # kontrola: dekódovat a porovnat
    for n in order:
        assert np.array_equal(back[n]['idx'], nodes[n]['idx']) and np.array_equal(back[n]['col'], nodes[n]['col'])
        assert np.abs(back[n]['pos'] - nodes[n]['pos']).max() < 0.02, 'chyba polohy %s' % n
    return data, err, nodes


# ------------------------------------------------------------------------------------------------ pokrytí RÚIAN
def cover(e, nodes, LM, G, want):
    """{kód: podíl půdorysu pod lod0} pro kódy want (jako landmarks.replaced_ruian), jen budovy u obálky modelu."""
    org = np.array(e['origin'], float)
    tri = (nodes['lod0']['pos'] + org)[nodes['lod0']['idx'].reshape(-1, 3)]
    mask, mx, mz, res = LM.footprint_mask(tri)
    out = {}
    for kod, rings, _f, _e, _r in LM.ruian_near(org[0], org[2]):
        if kod not in want or kod in out:
            continue
        outer = rings[0]
        lo, hi = outer.min(0), outer.max(0)
        if hi[0] < mx or hi[1] < mz or lo[0] > mx + mask.shape[1] * res or lo[1] > mz + mask.shape[0] * res:
            continue
        gx = np.arange(lo[0] + res / 2, hi[0], res)
        gz = np.arange(lo[1] + res / 2, hi[1], res)
        if not len(gx) or not len(gz):
            out[kod] = 0.0
            continue
        X, Z = np.meshgrid(gx, gz)
        P = np.stack([X.ravel(), Z.ravel()], 1)
        P = P[G.in_poly(P, outer, rings[1:])]
        if len(P) < 1:
            out[kod] = 0.0
            continue
        i = ((P[:, 0] - mx) / res).astype(int)
        j = ((P[:, 1] - mz) / res).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < mask.shape[1]) & (j < mask.shape[0])
        cov = np.zeros(len(P), bool)
        cov[ok] = mask[j[ok], i[ok]]
        out[kod] = round(float(cov.mean()), 3)
    return out


_TERR = []


def meta(e, nodes):
    """Údaje manifestu přepočítané z dekódovaného lod0 stejně jako pipeline/tests/test_landmarks.py: obálka, vrchol,
    výška nad DMR v místě nejvyššího bodu; ref_lonlat = origin (vlastní model má počátek v referenčním bodě)."""
    from pipeline.common import crs
    from pipeline.build import landmarks_geom as G
    if not _TERR:
        _TERR.append(G.Terrain())
    org = np.array(e['origin'], float)
    P = nodes['lod0']['pos']
    W = P + org
    top = W[:, 1].max()
    kk = W[:, 1] >= top - 0.1
    e['height'] = round(float(top - _TERR[0].sample(W[kk, 0], W[kk, 2]).mean()), 2)
    e['top'] = round(float(top), 2)
    lo, hi = P.min(0), P.max(0)
    e['bbox_local'] = [[round(float(v), 2) for v in lo], [round(float(v), 2) for v in hi]]
    x0, z0 = crs.lonlat_to_world(*e['ref_lonlat'])
    if abs(float(x0) - org[0]) > 0.05 or abs(float(z0) - org[2]) > 0.05:
        lon, lat = crs.world_to_lonlat(org[0], org[2])
        e['ref_lonlat'] = [round(float(lon), 7), round(float(lat), 7)]
        print('  %s: ref_lonlat = origin %s (stejně uprav lon/lat v landmarks_list.py)' % (e['id'], e['ref_lonlat']))
    tx, tz = crs.tile_index(1, org[0], org[2])
    e['tileL1'] = [int(tx), int(tz)]


# ------------------------------------------------------------------------------------------------ hlavní
def norm_entry(e):
    lic = e.get('license', '')
    k = 'odbl' if 'odbl' in lic.lower() else 'cc'
    e['license'], e['license_url'] = LIC[k]
    if e.get('group') not in GROUPS:
        e['group'] = 'centrum'
    e['src'] = 'C'
    att = e.get('attribution') or ''
    if k == 'odbl' and 'OpenStreetMap' not in att:
        att = '© přispěvatelé OpenStreetMap, ODbL 1.0; ' + att
    if k == 'cc' and 'IPR' not in att:
        att = 'data base © IPR Praha, CC BY 4.0; ' + att
    if 'vlastní model' not in att:
        att += '; vlastní model'
    e['attribution'] = att.strip('; ')
    e['file'] = e['id'] + '.glbz'
    return e


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith('--') and a not in (arg('--src'), arg('--out'))]
    src = arg('--src', os.path.join(ROOT, '.cache', 'lm_out'))
    out = arg('--out', os.path.join(ROOT, 'data', 'landmarks'))
    dry = '--dry' in sys.argv
    sman = json.load(open(os.path.join(src, 'manifest.json'), encoding='utf8'))
    op = os.path.join(out, 'manifest.json')
    oman = json.load(open(op, encoding='utf8')) if os.path.exists(op) else {'landmarks': []}
    old = {e['id']: e for e in oman['landmarks']}
    try:
        from pipeline.build import landmarks as LM
        from pipeline.build import landmarks_geom as G
        from pipeline.build import landmarks_list as LL
        order = [d['id'] for d in LL.LANDMARKS]
    except Exception as ex:  # noqa: BLE001  (na Macu bez PIL/pyproj: bez pokrytí)
        print('  (pipeline nedostupná: %s; pokrytí RÚIAN se nepřepočítá)' % ex)
        LM = G = None
        order = None
    entries = {}
    NODES = {}
    raw = tot = 0
    rows = []
    for e0 in sman['landmarks']:
        lid = e0['id']
        if e0.get('src') != 'C':
            continue
        p = os.path.join(src, e0['file'])
        if ids and lid not in ids:      # ostatní beze změny (pokud už jsou zabalené)
            if lid in old and old[lid].get('file', '').endswith('.glbz'):
                entries[lid] = old[lid]
                tot += old[lid]['bytes']
                continue
        e = norm_entry(json.loads(json.dumps(e0)))
        dp = os.path.join(HERE, 'data', lid + '.json')   # podklady footprints/fp_*.py: replaces_ruian může být novější než lm_out/manifest
        if os.path.exists(dp):
            dj = json.load(open(dp, encoding='utf8'))
            extra = [k for k in (dj.get('replaces_ruian') or []) if isinstance(k, int) and k not in e['replaces_ruian']]
            if extra:
                print('  %s: + %d kandidátů RÚIAN z data/%s.json %s' % (lid, len(extra), lid, extra))
                e['replaces_ruian'] = list(e['replaces_ruian']) + extra
        data, err, nodes = pack_file(p, e)
        raw += os.path.getsize(p)
        tot += len(data)
        e['bytes'] = len(data)
        e['sha256'] = hashlib.sha256(data).hexdigest()
        e['verts'] = {n: int(len(nodes[n]['pos'])) for n in ('lod0', 'lod1') if n in nodes}
        e['quant_err_cm'] = err['lod0'][0]
        NODES[lid] = nodes
        if LM is not None:
            meta(e, nodes)
        if not dry:
            with open(os.path.join(out, e['file']), 'wb') as f:
                f.write(data)
        entries[lid] = e
        rows.append((lid, os.path.getsize(p), len(data), err))
    # pokrytí každé kandidátní budovy RÚIAN (replaces_ruian ze všech záznamů) pod každým přebaleným modelem;
    # budova patří dominantě s největším pokrytím, pod MIN_COVER zůstane z RÚIAN (žádná díra ve městě)
    if LM is not None and NODES:
        allk = {k for e in entries.values() for k in e['replaces_ruian']}
        cov = {lid: cover(entries[lid], NODES[lid], LM, G, allk) for lid in NODES}
        owner = {}
        for lid, c in cov.items():
            for k, f in c.items():
                if f >= MIN_COVER.get(lid, 0.5) and (k not in owner or f > owner[k][1]):
                    owner[k] = (lid, f)
        for lid in NODES:
            e = entries[lid]
            mine = sorted(k for k, (o, _f) in owner.items() if o == lid)
            lost = [k for k in e['replaces_ruian'] if k not in mine]
            gain = [k for k in mine if k not in e['replaces_ruian']]
            for k in lost:
                print('  %s: RÚIAN %d vynechán (pokrytí %.2f%s)' % (lid, k, cov[lid].get(k, 0.0),
                      ', patří %s %.2f' % owner[k] if k in owner else ', zůstane z RÚIAN'))
            for k in gain:
                print('  %s: RÚIAN %d převzat (pokrytí %.2f)' % (lid, k, owner[k][1]))
            e['replaces_ruian'] = mine
            e['replaces_cover'] = {str(k): owner[k][1] for k in mine}
    seen = {}
    for lid, e in entries.items():   # kontrola: žádný kód dvakrát
        for k in e['replaces_ruian']:
            assert k not in seen, 'RÚIAN %d u %s i %s' % (k, seen[k], lid)
            seen[k] = lid
    ids_all = list(entries)
    if order:
        missing = [i for i in ids_all if i not in order]
        if missing:
            print('  POZOR: nejsou v landmarks_list.py: %s (na konec)' % missing)
        ids_all = [i for i in order if i in entries] + missing
    lst = [entries[i] for i in ids_all]
    man = {
        'format': ('GLB (glTF 2.0) v gzipu (.glbz, bez Content-Encoding), KHR_mesh_quantization: POSITION i16 normalizovaný '
                   '(uzel translation + scale), NORMAL i8 normalizovaný, COLOR_0 u8 RGBA, indexy u16/u32; uzly lod0 a lod1'),
        'version': 1,
        'built': sman.get('built'),
        'crs': sman['crs'], 'tileL1': sman['tileL1'],
        'attribution': dict(sman.get('attribution', {}), C=ATT_C),
        'licenses': dict(sman.get('licenses', {}), C={'license': 'ODbL 1.0 / CC BY 4.0 (podle půdorysu)',
                                                      'url': LIC['odbl'][1],
                                                      'source': 'vlastní modely (tools/blender/dominanty), půdorysy a výšky '
                                                                'z OpenStreetMap, RÚIAN a IPR Praha'}),
        'runtime': ('Hra stahuje jen dominanty v okolí kamery nebo výřezu bitvy (js/35-svet-dominanty.js), soubor rozbalí '
                    '(DecompressionStream) a čte vlastním parserem; GLTFLoader ho přečte po rozbalení. Posun na origin. '
                    'Budovy z replaces_ruian (kód RÚIAN = pole kod v PBD1) se nekreslí jen u načtených modelů.'),
        'totals': {'count': len(lst), 'bytes': sum(e['bytes'] for e in lst),
                   'tris_lod0': sum(e['tris']['lod0'] for e in lst), 'tris_lod1': sum(e['tris']['lod1'] for e in lst),
                   'by_src': {'C': len(lst)}},
        'landmarks': lst,
    }
    for lid, a, b, err in rows:
        print('  %-22s %8.1f kB -> %7.1f kB (%4.1f %%)  chyba poloh lod0 %.2f cm, lod1 %.2f cm, normály %.1f°' % (
            lid, a / 1024, b / 1024, 100 * b / a, err['lod0'][0], err.get('lod1', (0, 0))[0], err['lod0'][1]))
    print('celkem %d dominant: %.2f MB (zdroj %.2f MB přebaleno), největší %s %.2f MB' % (
        len(lst), tot / 1048576, raw / 1048576, max(lst, key=lambda e: e['bytes'])['id'],
        max(e['bytes'] for e in lst) / 1048576))
    if not dry:
        with open(op, 'w', encoding='utf8') as f:
            json.dump(man, f, ensure_ascii=False, indent=1)
        keep = {e['file'] for e in lst} | {'manifest.json', 'README.md'}
        for fn in os.listdir(out):      # staré GLB (formát A/B) z data/landmarks pryč
            if fn.endswith(('.glb', '.glbz')) and fn not in keep:
                os.remove(os.path.join(out, fn))
                print('  smazán %s' % fn)


if __name__ == '__main__':
    main()
