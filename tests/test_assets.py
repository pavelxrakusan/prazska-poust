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
if errs:
    print('\n'.join('CHYBA: ' + e for e in errs))
    sys.exit(1)
print('OK')
