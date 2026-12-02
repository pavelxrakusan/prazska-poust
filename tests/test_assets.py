#!/usr/bin/env python3
"""Offline kontrola assets/textures: manifest vs. soubory, licence CC0, limity velikosti."""
import hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'assets', 'textures')
errs = []
m = json.load(open(os.path.join(D, 'MANIFEST.json'), encoding='utf-8'))
listed = {f['file'] for f in m['files']}
present = {f for f in os.listdir(D) if f != 'MANIFEST.json'}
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
    if len(b) > 2 * 1024 * 1024:
        errs.append('soubor nad 2 MB: ' + f['file'])
if total > 4 * 1024 * 1024:
    errs.append('celkem nad 4 MB: %d' % total)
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
        if not (0 < f.get('triangles', 0) <= 400):
            errs.append('trojúhelníky mimo 1-400: ' + n)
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
if errs:
    print('\n'.join('CHYBA: ' + e for e in errs))
    sys.exit(1)
print('OK')
