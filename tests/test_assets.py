#!/usr/bin/env python3
"""Offline kontrola assets/textures: manifest vs. soubory, licence CC0, limity velikosti."""
import hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'assets', 'textures')
errs = []
m = json.load(open(os.path.join(D, 'MANIFEST.json'), encoding='utf-8'))
listed = {f['file'] for f in m['files']}
present = {f for f in os.listdir(D) if f != 'MANIFEST.json' and os.path.isfile(os.path.join(D, f)) and not f.startswith('.')}
for x in sorted(listed - present):
    errs.append('chybí soubor: ' + x)
for x in sorted(present - listed):
    errs.append('soubor navíc: ' + x)
total = 0
for f in m['files']:
    p = os.path.join(D, f['file'])
    if not os.path.exists(p):
        continue
    b = open(p, 'rb').read()
    total += len(b)
    if hashlib.sha256(b).hexdigest() != f['sha256']:
        errs.append('sha256 nesedí: ' + f['file'])
    if len(b) != f['size']:
        errs.append('velikost nesedí: ' + f['file'])
    if f.get('license') != 'CC0':
        errs.append('licence není CC0: ' + f['file'])
    if not f.get('source_url', '').startswith('https://'):
        errs.append('chybí zdroj: ' + f['file'])
    if len(b) > 600 * 1024:
        errs.append('soubor nad 600 kB: ' + f['file'])
    if f.get('width') != f.get('height') or f.get('width') not in (512, 1024):
        errs.append('rozměr není 512/1024 čtverec: ' + f['file'])
if total > 8 * 1024 * 1024:
    errs.append('celkem nad 8 MB: %d' % total)
for f in m['files']:   # ke každé 1k textuře musí existovat 512 záloha
    if f['file'].split('.')[0].endswith('_1k') and not any(g['file'].split('.')[0] == f['file'].split('.')[0][:-3] for g in m['files']):
        errs.append('1k bez 512 zálohy: ' + f['file'])
lic = open(os.path.join(ROOT, 'assets', 'LICENSES.md'), encoding='utf-8').read()
if 'polyhaven.com/license' not in lic:
    errs.append('LICENSES.md neobsahuje Poly Haven')
for s in {f['set'] for f in m['files']}:
    if s not in lic:
        errs.append('LICENSES.md neobsahuje sadu ' + s)
print('assets/textures: %d souborů, %.2f MB' % (len(listed), total / 1048576))

# ---- assets/models (volitelné, dokud složka neexistuje) ----
MD = os.path.join(ROOT, 'assets', 'models')
if os.path.isdir(MD):
    mm = json.load(open(os.path.join(MD, 'MANIFEST.json'), encoding='utf-8'))
    mlisted = {f['file'] for f in mm['files']}
    mpresent = {f for f in os.listdir(MD) if f.endswith('.glb')}   # jen modely (ne .DS_Store apod.)
    for x in sorted(mlisted - mpresent):
        errs.append('model chybí: ' + x)
    for x in sorted(mpresent - mlisted):
        errs.append('model navíc: ' + x)
    mtotal = 0
    for f in mm['files']:
        p = os.path.join(MD, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        mtotal += len(b)
        n = f['file']
        if b[:4] != b'glTF' or not n.endswith('.glb'):
            errs.append('není GLB: ' + n)
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 modelu nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost modelu nesedí: ' + n)
        if len(b) > 1536 * 1024:
            errs.append('model nad 1,5 MB: ' + n)
        for k in ('source_url', 'source_page'):
            if not f.get(k, '').startswith('https://'):
                errs.append('model %s: chybí %s' % (n, k))
        for k in ('author', 'license', 'downloaded'):
            if not f.get(k):
                errs.append('model %s: chybí %s' % (n, k))
        if not (f.get('license', '').startswith('CC0') or f.get('license', '').startswith('CC BY')):
            errs.append('model %s: neznámá licence' % n)
        if not f.get('triangles'):
            errs.append('model %s: chybí počet trojúhelníků' % n)
    if mtotal > 6 * 1024 * 1024:
        errs.append('modely celkem nad 6 MB: %d' % mtotal)
    lic2 = open(os.path.join(ROOT, 'assets', 'LICENSES.md'), encoding='utf-8').read()
    for a in {f['author'] for f in mm['files']}:
        if a not in lic2:
            errs.append('LICENSES.md neobsahuje autora modelu ' + a)
    print('assets/models: %d souborů, %.2f MB' % (len(mlisted), mtotal / 1048576))

# ---- assets/models/nature (Kenney Nature Kit, CC0; volitelné, dokud složka neexistuje) ----
ND = os.path.join(MD, 'nature')
if os.path.isdir(ND):
    nm = json.load(open(os.path.join(ND, 'MANIFEST.json'), encoding='utf-8'))
    nlisted = {f['file'] for f in nm['files']}
    npresent = {f for f in os.listdir(ND) if f.endswith('.glb')}
    for x in sorted(nlisted - npresent):
        errs.append('nature: model chybí: ' + x)
    for x in sorted(npresent - nlisted):
        errs.append('nature: model navíc: ' + x)
    ntotal = 0
    for f in nm['files']:
        p = os.path.join(ND, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        ntotal += len(b)
        n = 'nature/' + f['file']
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost nesedí: ' + n)
        if len(b) > 64 * 1024:
            errs.append('model nad 64 kB: ' + n)
        if not f.get('license', '').startswith('CC0'):
            errs.append('licence není CC0: ' + n)
        if f.get('author') != 'Kenney':
            errs.append('autor není Kenney: ' + n)
        if f.get('kind') not in ('leaf', 'conifer', 'bush', 'dead'):
            errs.append('neznámé kind: ' + n)
        if not (0 < f.get('triangles', 0) <= 600):
            errs.append('trojúhelníky mimo 1-600: ' + n)
        for k in ('source_url', 'source_page'):
            if not f.get(k, '').startswith('https://'):
                errs.append('%s: chybí %s' % (n, k))
    kinds = {f['kind'] for f in nm['files']}
    for k in ('leaf', 'conifer', 'bush'):
        if k not in kinds:
            errs.append('nature: chybí druh ' + k)
    if ntotal > 1024 * 1024:
        errs.append('nature celkem nad 1 MB: %d' % ntotal)
    if 'Kenney' not in lic2 or 'nature-kit' not in lic2:
        errs.append('LICENSES.md neobsahuje Kenney Nature Kit')
    print('assets/models/nature: %d souborů, %.1f kB' % (len(nlisted), ntotal / 1024))
# ---- assets/models/props (Kenney Car Kit + City Kit, CC0; volitelné, dokud složka neexistuje) ----
PD = os.path.join(MD, 'props')
if os.path.isdir(PD):
    pm = json.load(open(os.path.join(PD, 'MANIFEST.json'), encoding='utf-8'))
    plisted = {f['file'] for f in pm['files']}
    ppresent = {f for f in os.listdir(PD) if f.endswith('.glb')}
    for x in sorted(plisted - ppresent):
        errs.append('props: model chybí: ' + x)
    for x in sorted(ppresent - plisted):
        errs.append('props: model navíc: ' + x)
    ptotal = 0
    for f in pm['files']:
        p = os.path.join(PD, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        ptotal += len(b)
        n = 'props/' + f['file']
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost nesedí: ' + n)
        if len(b) > 48 * 1024:
            errs.append('model nad 48 kB: ' + n)
        if not f.get('license', '').startswith('CC0'):
            errs.append('licence není CC0: ' + n)
        if f.get('author') != 'Kenney':
            errs.append('autor není Kenney: ' + n)
        if f.get('kind') not in ('car', 'lamp', 'fence', 'bench'):
            errs.append('neznámé kind: ' + n)
        if not (0 < f.get('triangles', 0) <= 320):
            errs.append('trojúhelníky mimo 1-320: ' + n)
        for k in ('source_url', 'source_page'):
            if not f.get(k, '').startswith('https://'):
                errs.append('%s: chybí %s' % (n, k))
    kinds = {f['kind'] for f in pm['files']}
    for k in ('car', 'lamp', 'fence'):
        if k not in kinds:
            errs.append('props: chybí druh ' + k)
    if ptotal > 512 * 1024:
        errs.append('props celkem nad 0,5 MB: %d' % ptotal)
    for k in ('car-kit', 'city-kit-roads', 'city-kit-suburban'):
        if k not in lic2:
            errs.append('LICENSES.md neobsahuje Kenney ' + k)
    print('assets/models/props: %d souborů, %.1f kB' % (len(plisted), ptotal / 1024))
# ---- assets/models/yard (vlastní tvorba, CC0; kontejner, popelnice, palety, sudy, lavička; volitelné) ----
YD = os.path.join(MD, 'yard')
if os.path.isdir(YD):
    ym = json.load(open(os.path.join(YD, 'MANIFEST.json'), encoding='utf-8'))
    ylisted = {f['file'] for f in ym['files']}
    ypresent = {f for f in os.listdir(YD) if f.endswith('.glb')}
    for x in sorted(ylisted - ypresent):
        errs.append('yard: model chybí: ' + x)
    for x in sorted(ypresent - ylisted):
        errs.append('yard: model navíc: ' + x)
    ytotal = 0
    for f in ym['files']:
        p = os.path.join(YD, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        ytotal += len(b)
        n = 'yard/' + f['file']
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
        if hashlib.sha256(b).hexdigest() != f['sha256'] or len(b) != f['size']:
            errs.append('sha256 nebo velikost nesedí: ' + n)
        if len(b) > 48 * 1024:
            errs.append('model nad 48 kB: ' + n)
        if not f.get('license', '').startswith('CC0'):
            errs.append('licence není CC0: ' + n)
        if not (0 < f.get('triangles', 0) <= 600):
            errs.append('trojúhelníky mimo 1-600: ' + n)
    if ytotal > 256 * 1024:
        errs.append('yard celkem nad 256 kB: %d' % ytotal)
    if 'yard' not in open(os.path.join(ROOT, 'assets', 'LICENSES.md'), encoding='utf-8').read():
        errs.append('LICENSES.md neobsahuje yard')
    print('assets/models/yard: %d souborů, %.1f kB' % (len(ylisted), ytotal / 1024))
# ---- assets/models/env (Quaternius Stylized Nature MegaKit, CC0; stromy, keře, tráva, skály; volitelné, dokud složka neexistuje) ----
ED = os.path.join(MD, 'env')
if os.path.isdir(ED):
    em = json.load(open(os.path.join(ED, 'MANIFEST.json'), encoding='utf-8'))
    elisted = {f['file'] for f in em['files']}
    epresent = {f for f in os.listdir(ED) if f.endswith('.glb')}
    for x in sorted(elisted - epresent):
        errs.append('env: model chybí: ' + x)
    for x in sorted(epresent - elisted):
        errs.append('env: model navíc: ' + x)
    ekinds = ('tree_birch', 'tree_round', 'tree_pine', 'tree_spruce', 'tree_dead', 'bush', 'grass', 'rock_big', 'rock_small')
    etotal = 0
    for f in em['files']:
        p = os.path.join(ED, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        etotal += len(b)
        n = 'env/' + f['file']
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost nesedí: ' + n)
        if len(b) > 1536 * 1024:
            errs.append('model nad 1,5 MB: ' + n)
        if not f.get('license', '').startswith('CC0'):
            errs.append('licence není CC0: ' + n)
        if not f.get('author') or f.get('author') not in lic2:
            errs.append('autor chybí v LICENSES.md: ' + n)
        if f.get('kind') not in ekinds:
            errs.append('neznámé kind: ' + n)
        if not (0 < f.get('triangles', 0) <= 3000):
            errs.append('trojúhelníky mimo 1-3000: ' + n)
        if not (0.05 < f.get('height', 0) < 30):
            errs.append('výška mimo 0,05-30 m: ' + n)
        for k in ('source_url', 'source_page'):
            if not f.get(k, '').startswith('https://'):
                errs.append('%s: chybí %s' % (n, k))
        for k in ('downloaded', 'source_file', 'source_sha256', 'note'):
            if not f.get(k):
                errs.append('%s: chybí %s' % (n, k))
    kinds = {f['kind'] for f in em['files']}
    for k in ekinds:
        if k not in kinds:
            errs.append('env: chybí druh ' + k)
    if etotal > 8 * 1024 * 1024:
        errs.append('env celkem nad 8 MB: %d' % etotal)
    if 'Stylized Nature MegaKit' not in lic2 or 'assets/models/env' not in lic2 or 'Quaternius' not in lic2:
        errs.append('LICENSES.md neobsahuje Quaternius Stylized Nature MegaKit')
    if len(em.get('zip_sha256', '')) != 64:
        errs.append('env: v MANIFESTu chybí zip_sha256')
    print('assets/models/env: %d souborů, %.0f kB' % (len(elisted), etotal / 1024))
# ---- assets/models/units2 (tevy.dev, CC0; vozidla a letectvo fáze 10; volitelné, dokud složka neexistuje) ----
UD = os.path.join(MD, 'units2')
if os.path.isdir(UD):
    import struct
    um = json.load(open(os.path.join(UD, 'MANIFEST.json'), encoding='utf-8'))
    ulisted = {f['file'] for f in um['files']}
    upresent = {f for f in os.listdir(UD) if f.endswith('.glb')}
    for x in sorted(ulisted - upresent):
        errs.append('units2: model chybí: ' + x)
    for x in sorted(upresent - ulisted):
        errs.append('units2: model navíc: ' + x)
    uunits = ('tank', 'htank', 'harv', 'scout', 'raider', 'arty', 'aav', 'heli', 'drone', 'mech', 'apc')
    for u in uunits:
        if u not in {f['unit'] for f in um['files']}:
            errs.append('units2: chybí jednotka ' + u)
    utotal = 0
    for f in um['files']:
        p = os.path.join(UD, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        utotal += len(b)
        n = 'units2/' + f['file']
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
            continue
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost nesedí: ' + n)
        if len(b) > 250 * 1024:
            errs.append('model nad 250 kB: ' + n)
        if not f.get('license', '').startswith('CC0'):
            errs.append('licence není CC0: ' + n)
        if not f.get('source_url', '').startswith('https://tevy.dev/models/'):
            errs.append('chybí zdroj tevy.dev: ' + n)
        if len(f.get('source_sha256', '')) != 64 or not f.get('downloaded'):
            errs.append('chybí sha256 zdroje nebo datum: ' + n)
        if not (500 <= f.get('triangles', 0) <= 9000):
            errs.append('trojúhelníky mimo 500-9000: ' + n)
        for k in ('length_m', 'game_len_m', 'game_scale'):
            if not f.get(k):
                errs.append('%s: chybí %s' % (n, k))
        # obsah GLB: bez textur, jen KHR_mesh_quantization, materiály team/vc, COLOR_0, uzly body (+head/spin), předek +z v extras
        jl = struct.unpack('<I', b[12:16])[0]
        js = json.loads(b[20:20 + jl].decode('utf-8'))
        if js.get('images') or js.get('textures'):
            errs.append('units2: model má textury: ' + n)
        if set(js.get('extensionsRequired', [])) - {'KHR_mesh_quantization'}:
            errs.append('units2: nepovolené rozšíření %s: %s' % (js.get('extensionsRequired'), n))
        mats = {m.get('name') for m in js.get('materials', [])}
        if not mats or mats - {'team', 'vc'}:
            errs.append('units2: materiály mimo team/vc %s: %s' % (sorted(m or '' for m in mats), n))
        names = [x.get('name') for x in js.get('nodes', [])]
        if 'body' not in names or set(names) - {'body', 'head', 'spin', 'spin2', 'spinM1', 'spinM2', 'spinM3', 'blink'}:
            errs.append('units2: uzly mimo kontrakt %s: %s' % (names, n))
        if f['unit'] in ('tank', 'htank', 'apc', 'aav', 'arty', 'raider') and 'head' not in names:
            errs.append('units2: chybí uzel head: ' + n)
        if f['unit'] in ('heli', 'drone') and 'spin' not in names:
            errs.append('units2: chybí uzel spin: ' + n)
        if not all('COLOR_0' in pr['attributes'] and 'TEXCOORD_0' not in pr['attributes'] for m in js.get('meshes', []) for pr in m['primitives']):
            errs.append('units2: chybí COLOR_0 nebo zbylé UV: ' + n)
        ex = (js.get('scenes') or [{}])[0].get('extras') or {}
        if ex.get('front') != '+z' or abs(ex.get('length_m', 0) - f.get('length_m', -1)) > 0.01:
            errs.append('units2: extras scény nesedí s MANIFESTem: ' + n)
    if utotal > 4 * 1024 * 1024:
        errs.append('units2 celkem nad 4 MB: %d' % utotal)
    if 'tevy.dev' not in lic2 or 'assets/models/units2' not in lic2:
        errs.append('LICENSES.md neobsahuje tevy.dev / assets/models/units2')
    print('assets/models/units2: %d souborů, %.0f kB' % (len(ulisted), utotal / 1024))
# ---- assets/models/hq (vlastní model budovy Velitelství; volitelné, dokud složka neexistuje) ----
HD = os.path.join(MD, 'hq')
if os.path.isdir(HD):
    import struct
    hm = json.load(open(os.path.join(HD, 'MANIFEST.json'), encoding='utf-8'))
    hlisted = {f['file'] for f in hm['files']}
    hpresent = {f for f in os.listdir(HD) if f.endswith('.glb')}
    for x in sorted(hlisted - hpresent):
        errs.append('hq: model chybí: ' + x)
    for x in sorted(hpresent - hlisted):
        errs.append('hq: model navíc: ' + x)
    htotal = 0
    for f in hm['files']:
        p = os.path.join(HD, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        htotal += len(b)
        n = 'hq/' + f['file']
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
            continue
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost nesedí: ' + n)
        if len(b) > 1536 * 1024:
            errs.append('model nad 1,5 MB: ' + n)
        if 'Rakušan' not in f.get('author', '') or 'vlastní' not in f.get('license', ''):
            errs.append('hq: chybí autor nebo licence vlastního modelu: ' + n)
        jl = struct.unpack('<I', b[12:16])[0]
        js = json.loads(b[20:20 + jl].decode('utf-8'))
        if js.get('images') or js.get('textures'):
            errs.append('hq: model má textury: ' + n)
        mats = [m.get('name') for m in js.get('materials', [])]
        if 'team' not in mats or sorted(mats) != sorted(f.get('materials', [])):
            errs.append('hq: materiály nesedí s MANIFESTem: ' + n)
        for g in f.get('glow_materials', []) + f.get('team_materials', []):
            if g not in mats:
                errs.append('hq: neznámý materiál %s: %s' % (g, n))
    if htotal > 1536 * 1024:
        errs.append('hq celkem nad 1,5 MB: %d' % htotal)
    if 'assets/models/hq' not in lic2 or 'Pavel X. Rakušan' not in lic2:
        errs.append('LICENSES.md neobsahuje assets/models/hq')
    print('assets/models/hq: %d souborů, %.0f kB' % (len(hlisted), htotal / 1024))
# ---- assets/models/tank_v2 (vlastní model těžkého tanku; volitelné, dokud složka neexistuje) ----
TD = os.path.join(MD, 'tank_v2')
if os.path.isdir(TD):
    import struct
    tm = json.load(open(os.path.join(TD, 'MANIFEST.json'), encoding='utf-8'))
    tlisted = {f['file'] for f in tm['files']}
    tpresent = {f for f in os.listdir(TD) if f.endswith('.glb')}
    for x in sorted(tlisted - tpresent):
        errs.append('tank_v2: model chybí: ' + x)
    for x in sorted(tpresent - tlisted):
        errs.append('tank_v2: model navíc: ' + x)
    ttotal = 0
    for f in tm['files']:
        p = os.path.join(TD, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        ttotal += len(b)
        n = 'tank_v2/' + f['file']
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
            continue
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost nesedí: ' + n)
        if len(b) > 1024 * 1024:
            errs.append('model nad 1 MB: ' + n)
        if 'Rakušan' not in f.get('author', '') or 'vlastní' not in f.get('license', ''):
            errs.append('tank_v2: chybí autor nebo licence vlastního modelu: ' + n)
        jl = struct.unpack('<I', b[12:16])[0]
        js = json.loads(b[20:20 + jl].decode('utf-8'))
        if js.get('images') or js.get('textures'):
            errs.append('tank_v2: model má textury: ' + n)
        if set(js.get('extensionsRequired', [])) - {'KHR_mesh_quantization'}:
            errs.append('tank_v2: nepovolené rozšíření %s: %s' % (js.get('extensionsRequired'), n))
        if {m.get('name') for m in js.get('materials', [])} != {'team', 'vc'}:
            errs.append('tank_v2: materiály mimo team/vc: ' + n)
        names = [x.get('name') for x in js.get('nodes', [])]
        if sorted(names) != ['body', 'head']:
            errs.append('tank_v2: uzly mimo kontrakt %s: %s' % (names, n))
        if not all('COLOR_0' in pr['attributes'] and 'TEXCOORD_0' not in pr['attributes'] for m in js.get('meshes', []) for pr in m['primitives']):
            errs.append('tank_v2: chybí COLOR_0 nebo zbylé UV: ' + n)
        ex = (js.get('scenes') or [{}])[0].get('extras') or {}
        if ex.get('front') != '+z' or abs(ex.get('length_m', 0) - f.get('length_m', -1)) > 0.01:
            errs.append('tank_v2: extras scény nesedí s MANIFESTem: ' + n)
        if not (3000 <= f.get('triangles', 0) <= 12000):
            errs.append('tank_v2: trojúhelníky mimo 3000-12000: ' + n)
    if 'assets/models/tank_v2' not in lic2 or 'Pavel X. Rakušan' not in lic2:
        errs.append('LICENSES.md neobsahuje assets/models/tank_v2')
    print('assets/models/tank_v2: %d souborů, %.0f kB' % (len(tlisted), ttotal / 1024))
# ---- assets/models/armada (Armáda v3: vlastní modely vozidel, letectva a budov; volitelné, dokud složka neexistuje) ----
AD = os.path.join(MD, 'armada')
if os.path.isdir(AD):
    import struct
    am = json.load(open(os.path.join(AD, 'MANIFEST.json'), encoding='utf-8'))
    alisted = {f['file'] for f in am['files']}
    imf = json.load(open(os.path.join(AD, 'MANIFEST_inf.json'), encoding='utf-8'))   # pěchota (skinned) má vlastní manifest
    ilisted = {f['file'] for f in imf['files']}
    apresent = {f for f in os.listdir(AD) if f.endswith('.glb')}
    for x in sorted((alisted | ilisted) - apresent):
        errs.append('armada: model chybí: ' + x)
    for x in sorted(apresent - alisted - ilisted):
        errs.append('armada: model navíc: ' + x)
    INFT = {'soldier', 'rocket', 'medic', 'engi', 'sniper', 'hero'}
    itotal = 0
    if {f['unit'] for f in imf['files']} != INFT or len(ilisted) != 6:
        errs.append('armada inf: čekám 6 typů pěchoty %s' % sorted(INFT))
    for f in imf['files']:
        p = os.path.join(AD, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        itotal += len(b)
        n = 'armada/' + f['file']
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
            continue
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost nesedí: ' + n)
        if len(b) > 400 * 1024:
            errs.append('armada inf: model nad 400 kB: ' + n)
        if not (5000 <= f.get('triangles', 0) <= 8200):
            errs.append('armada inf: trojúhelníky %s mimo 5000-8200: %s' % (f.get('triangles'), n))
        if 'Rakušan' not in f.get('author', '') or not f.get('license'):
            errs.append('armada inf: chybí autor nebo licence: ' + n)
        if f.get('rootBone') != 'Chest' or len(f.get('bones', [])) != 62 or not f.get('skinned') or f.get('front') != '+z':
            errs.append('armada inf: kostra/rootBone/přední strana nesedí: ' + n)
        jl = struct.unpack('<I', b[12:16])[0]
        js = json.loads(b[20:20 + jl].decode('utf-8'))
        if js.get('images') or js.get('textures'):
            errs.append('armada inf: model má textury: ' + n)
        mats = {m.get('name') for m in js.get('materials', [])}
        if not {'team', 'vc', 'glow'} <= mats or not mats <= {'team', 'vc', 'glow', 'uni1', 'uni2'} or (('uni1' in mats) != (f['unit'] == 'hero')):
            errs.append('armada inf: materiály %s: %s' % (sorted(mats), n))
        if sorted(a['name'].replace('CharacterArmature|', '') for a in js.get('animations', [])) != sorted(['Death', 'Idle_Gun', 'Idle_Gun_Shoot', 'Run', 'Run_Shoot', 'Walk']):
            errs.append('armada inf: klipy nesedí: ' + n)
        if not all('COLOR_0' in pr['attributes'] and 'JOINTS_0' in pr['attributes'] for m in js.get('meshes', []) for pr in m['primitives']):
            errs.append('armada inf: chybí COLOR_0 nebo JOINTS_0: ' + n)
        if len((js.get('skins') or [{}])[0].get('joints', [])) != 62:
            errs.append('armada inf: počet kostí != 62: ' + n)
    atotal0 = itotal
    atotal = 0
    BLDS = {'hq', 'barracks', 'refinery', 'factory', 'radar', 'repair', 'mg', 'rturret', 'aa', 'heliport', 'airbase', 'power', 'dorm', 'pump', 'depot', 'silo'}
    for f in am['files']:
        p = os.path.join(AD, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        atotal += len(b)
        n = 'armada/' + f['file']
        t = f.get('unit') or f['file'][:-4]
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
            continue
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost nesedí: ' + n)
        if len(b) > 400 * 1024:
            errs.append('armada: model nad 400 kB: ' + n)
        if 'Rakušan' not in f.get('author', '') or 'vlastní' not in f.get('license', ''):
            errs.append('armada: chybí autor nebo licence vlastního modelu: ' + n)
        jl = struct.unpack('<I', b[12:16])[0]
        js = json.loads(b[20:20 + jl].decode('utf-8'))
        if js.get('images') or js.get('textures'):
            errs.append('armada: model má textury: ' + n)
        if set(js.get('extensionsRequired', [])) - {'KHR_mesh_quantization'}:
            errs.append('armada: nepovolené rozšíření %s: %s' % (js.get('extensionsRequired'), n))
        if not {m.get('name') for m in js.get('materials', [])} <= {'team', 'vc', 'glow'} or 'team' not in {m.get('name') for m in js.get('materials', [])}:
            errs.append('armada: materiály mimo team/vc/glow: ' + n)
        names = [x.get('name') for x in js.get('nodes', [])]
        if sorted(names) != sorted(f.get('nodes', [])) or 'body' not in names:
            errs.append('armada: uzly nesedí s MANIFESTem %s: %s' % (names, n))
        if not all('COLOR_0' in pr['attributes'] and 'TEXCOORD_0' not in pr['attributes'] for m in js.get('meshes', []) for pr in m['primitives']):
            errs.append('armada: chybí COLOR_0 nebo zbylé UV: ' + n)
        ex = (js.get('scenes') or [{}])[0].get('extras') or {}
        if ex.get('front') != '+z' or abs(ex.get('length_m', 0) - f.get('length_m', -1)) > 0.01:
            errs.append('armada: extras scény nesedí s MANIFESTem: ' + n)
        lim = 12000 if t == 'hq' else (9000 if t in BLDS and t not in ('mg', 'rturret', 'aa') else (4000 if t in ('drone', 'mg', 'rturret', 'aa') else 6000))
        if not (500 <= f.get('triangles', 0) <= lim):
            errs.append('armada: trojúhelníky %s mimo 500-%d: %s' % (f.get('triangles'), lim, n))
    atotal += atotal0
    if atotal > 10 * 1024 * 1024:
        errs.append('armada celkem nad 10 MB: %d' % atotal)
    if 'assets/models/armada' not in lic2 or 'Pavel X. Rakušan' not in lic2:
        errs.append('LICENSES.md neobsahuje assets/models/armada')
    if len(alisted) != 29:
        errs.append('armada: čekám 29 modelů, v MANIFESTu %d' % len(alisted))
    print('assets/models/armada: %d souborů (+%d pěchota), %.0f kB' % (len(alisted), len(ilisted), atotal / 1024))
# ---- assets/models/inf2 (pěchota v4: lidští vojáci, tělo Quaternius UBC + vlastní výstroj; volitelné, dokud složka neexistuje) ----
I2 = os.path.join(MD, 'inf2')
if os.path.isdir(I2):
    import struct
    i2m = json.load(open(os.path.join(I2, 'MANIFEST.json'), encoding='utf-8'))
    i2listed = {f['file'] for f in i2m['files']}
    i2present = {f for f in os.listdir(I2) if f.endswith('.glb')}
    for x in sorted(i2listed - i2present):
        errs.append('inf2: model chybí: ' + x)
    for x in sorted(i2present - i2listed):
        errs.append('inf2: model navíc: ' + x)
    I2T = {'soldier', 'rocket', 'medic', 'engi', 'sniper', 'hero'}
    if {f['unit'] for f in i2m['files']} != I2T or len(i2listed) != 6:
        errs.append('inf2: čekám 6 typů pěchoty %s' % sorted(I2T))
    for src in i2m.get('sources', []):
        if src.get('license') != 'CC0 1.0' or not src.get('url'):
            errs.append('inf2: zdroj bez licence CC0 nebo URL: %s' % src.get('name'))
    i2total = 0
    for f in i2m['files']:
        p = os.path.join(I2, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        i2total += len(b)
        n = 'inf2/' + f['file']
        hero = f['unit'] == 'hero'
        if b[:4] != b'glTF':
            errs.append('není GLB: ' + n)
            continue
        if hashlib.sha256(b).hexdigest() != f['sha256'] or len(b) != f['size']:
            errs.append('sha256 nebo velikost nesedí: ' + n)
        if len(b) > (640 if hero else 400) * 1024:   # velitel = tři sítě (varianty frakcí) v jednom souboru
            errs.append('inf2: model nad limit: ' + n)
        tv = f.get('triangles_by_variant', {})
        if not tv or not all(3500 <= v <= 6500 for v in tv.values()):
            errs.append('inf2: trojúhelníky %s mimo 3500-6500: %s' % (tv, n))
        if sorted(f.get('variants', [])) != (['poust', 'pra', 'syn'] if hero else []):
            errs.append('inf2: varianty %s: %s' % (f.get('variants'), n))
        if 'Rakušan' not in f.get('author', '') or 'CC0' not in f.get('license', ''):
            errs.append('inf2: chybí autor nebo licence: ' + n)
        if f.get('rootBone') != 'Chest' or len(f.get('bones', [])) != 62 or not f.get('skinned') or f.get('front') != '+z':
            errs.append('inf2: kostra/rootBone/přední strana nesedí: ' + n)
        jl = struct.unpack('<I', b[12:16])[0]
        js = json.loads(b[20:20 + jl].decode('utf-8'))
        if js.get('images') or js.get('textures'):
            errs.append('inf2: model má textury: ' + n)
        if set(js.get('extensionsRequired', [])) - {'KHR_mesh_quantization'}:
            errs.append('inf2: nepovolené rozšíření: ' + n)
        mats = {m.get('name') for m in js.get('materials', [])}
        if not {'team', 'vc'} <= mats or not mats <= {'team', 'vc', 'glow'}:
            errs.append('inf2: materiály %s: %s' % (sorted(mats), n))
        meshn = sorted(x['name'] for x in js.get('nodes', []) if 'mesh' in x)
        if meshn != (sorted('inf_hero@' + v for v in ('pra', 'poust', 'syn')) if hero else ['inf_' + f['unit']]):
            errs.append('inf2: uzly sítí %s: %s' % (meshn, n))
        if sorted(a['name'].replace('CharacterArmature|', '') for a in js.get('animations', [])) != sorted(['Death', 'Idle_Gun', 'Idle_Gun_Shoot', 'Run', 'Run_Shoot', 'Walk']):
            errs.append('inf2: klipy nesedí: ' + n)
        if not all('COLOR_0' in pr['attributes'] and 'JOINTS_0' in pr['attributes'] and 'WEIGHTS_0' in pr['attributes'] for m in js.get('meshes', []) for pr in m['primitives']):
            errs.append('inf2: chybí COLOR_0, JOINTS_0 nebo WEIGHTS_0: ' + n)
        if len((js.get('skins') or [{}])[0].get('joints', [])) != 62:
            errs.append('inf2: počet kostí != 62: ' + n)
        if not (1.7 < f.get('game_h_m', 0) < 1.95) or len(f.get('muzzle_shoot_m') or []) != 3:
            errs.append('inf2: výška nebo ústí zbraně chybí: ' + n)
    if i2total > 4 * 1024 * 1024:
        errs.append('inf2 celkem nad 4 MB: %d' % i2total)
    if 'assets/models/inf2' not in lic2 or 'Universal Base Characters' not in lic2:
        errs.append('LICENSES.md neobsahuje assets/models/inf2')
    print('assets/models/inf2: %d souborů, %.0f kB' % (len(i2listed), i2total / 1024))
# ---- assets/map (výšky budov IPR + ortofoto ČÚZK, CC BY 4.0; volitelné, dokud složka neexistuje) ----
MPD = os.path.join(ROOT, 'assets', 'map')
if os.path.isdir(MPD):
    mman = json.load(open(os.path.join(MPD, 'MANIFEST.json'), encoding='utf-8'))
    lic3 = open(os.path.join(ROOT, 'assets', 'LICENSES.md'), encoding='utf-8').read()
    mfiles = [(mman['heights'], 'heights')] + [(dict(mman['ortho'], **f), 'ortho') for f in mman['ortho']['files']]
    mnames = {f['file'] for f, _ in mfiles}
    mpresent = {f for f in os.listdir(MPD) if f != 'MANIFEST.json' and not f.startswith('.')}
    for x in sorted(mnames - mpresent):
        errs.append('map: chybí soubor: ' + x)
    for x in sorted(mpresent - mnames):
        errs.append('map: soubor navíc: ' + x)
    mtot = 0
    for f, kind in mfiles:
        p = os.path.join(MPD, f['file'])
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        mtot += len(b)
        n = 'map/' + f['file']
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('sha256 nesedí: ' + n)
        if len(b) != f['size']:
            errs.append('velikost nesedí: ' + n)
        if len(b) > 5 * 1024 * 1024:
            errs.append('soubor nad 5 MB: ' + n)
        if f.get('license') != 'CC BY 4.0':
            errs.append('licence není CC BY 4.0: ' + n)
        if not f.get('source_url', '').startswith('https://'):
            errs.append('chybí zdroj: ' + n)
        if not f.get('attribution') or not f.get('downloaded') or not f.get('modification'):
            errs.append('chybí atribuce/datum/úprava: ' + n)
        if kind == 'ortho':
            if b[:2] != b'\xff\xd8':
                errs.append('není JPEG: ' + n)
            if f.get('width') != f.get('height'):
                errs.append('ortofoto není čtvercové: ' + n)
    if mtot > 8 * 1024 * 1024:
        errs.append('assets/map celkem nad 8 MB: %d' % mtot)
    for k in ('IPR Praha', 'ČÚZK', 'CC BY 4.0', 'assets/map'):
        if k not in lic3:
            errs.append('LICENSES.md (assets/map) neobsahuje: ' + k)
    # heights.json: hlavička sedí na map.json, počet a rozsah výšek
    hj = json.load(open(os.path.join(MPD, 'heights.json'), encoding='utf-8'))
    mraw = open(os.path.join(ROOT, 'map.json'), 'rb').read()
    mj = json.loads(mraw)
    if hj.get('map_sha256') != hashlib.sha256(mraw).hexdigest():
        errs.append('heights.json: sha256 map.json nesedí (map.json se změnil, spusť tools/fetch_heights.py)')
    if hj.get('count') != len(mj['b']) or len(hj.get('h', [])) != len(mj['b']):
        errs.append('heights.json: počet budov nesedí s map.json')
    hv = hj.get('h', [])
    if any((not isinstance(v, int)) or v < 0 or v > 2500 for v in hv):
        errs.append('heights.json: výška mimo 0 až 250 m nebo není celé číslo')
    nz = sum(1 for v in hv if v > 0)
    if hv and nz < 0.6 * len(hv):
        errs.append('heights.json: podezřele málo budov s výškou (%d z %d)' % (nz, len(hv)))
    print('assets/map: %d souborů, %.2f MB, výšky %d/%d budov' % (len(mnames), mtot / 1048576, nz, len(hv)))
# ---- assets/fonts (Archivo, SIL OFL 1.1; volitelné, dokud složka neexistuje) ----
FD = os.path.join(ROOT, 'assets', 'fonts')
if os.path.isdir(FD):
    fman = json.load(open(os.path.join(FD, 'MANIFEST.json'), encoding='utf-8'))
    lic4 = open(os.path.join(ROOT, 'assets', 'LICENSES.md'), encoding='utf-8').read()
    ftot = 0
    for fname, f in fman['files'].items():
        p = os.path.join(FD, fname)
        if not os.path.exists(p):
            errs.append('fonts: chybí soubor: ' + fname)
            continue
        b = open(p, 'rb').read()
        ftot += len(b)
        if hashlib.sha256(b).hexdigest() != f['sha256']:
            errs.append('fonts: sha256 nesedí: ' + fname)
        if len(b) != f['bytes']:
            errs.append('fonts: velikost nesedí: ' + fname)
    wb = open(os.path.join(FD, 'archivo-var.woff2'), 'rb').read() if os.path.exists(os.path.join(FD, 'archivo-var.woff2')) else b''
    if wb[:4] != b'wOF2':
        errs.append('fonts: archivo-var.woff2 není woff2')
    if len(wb) > fman.get('budget_bytes', 150 * 1024):
        errs.append('fonts: archivo-var.woff2 nad rozpočtem: %d' % len(wb))
    if 'OPEN FONT LICENSE' not in open(os.path.join(FD, 'OFL.txt'), encoding='utf-8', errors='replace').read().upper():
        errs.append('fonts: OFL.txt neobsahuje licenci')
    if not fman.get('source', '').startswith('https://raw.githubusercontent.com/google/fonts/'):
        errs.append('fonts: chybí zdroj')
    for k in ('Archivo', 'OFL', 'assets/fonts'):
        if k not in lic4:
            errs.append('LICENSES.md (assets/fonts) neobsahuje: ' + k)
    print('assets/fonts: %d souborů, %.0f kB' % (len(fman['files']), ftot / 1024))
if errs:
    print('\n'.join('CHYBA: ' + e for e in errs))
    sys.exit(1)
print('OK')
