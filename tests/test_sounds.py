#!/usr/bin/env python3
"""Offline kontrola beta2/assets/sounds: manifest vs. soubory (sha256, velikosti, CC0, zdroj), CREDITS.md a shoda
s klíči, které volá beta2/js/20-zvuk.js (ausPlay('klíč', …) musí mít aspoň jednu variantu)."""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import fetch_sounds  # noqa: E402

D = os.path.join(ROOT, 'beta2', 'assets', 'sounds')
rc = fetch_sounds.check()
errs = []
m = json.load(open(os.path.join(D, 'MANIFEST.json'), encoding='utf-8'))
keys = {re.sub(r'\d+$', '', f['file'][:-4]) for f in m['files']}
js = open(os.path.join(ROOT, 'beta2', 'js', '20-zvuk.js'), encoding='utf-8').read()
used = set()
for call in re.findall(r"ausPlay\(([^,]+),", js):   # první argument může být i podmínka ('a':'b')
    used |= set(re.findall(r"'([a-z_]+)'", call))
for line in re.findall(r"var sk=[^\n]*", js):
    used |= set(re.findall(r"\['([a-z_]+)'", line))
for k in sorted(used):
    if k not in keys:
        errs.append('20-zvuk.js volá skupinu bez souborů: ' + k)
credits = open(os.path.join(D, 'CREDITS.md'), encoding='utf-8').read()
for pack in {f['source_pack'] for f in m['files']}:
    if pack not in credits:
        errs.append('CREDITS.md neobsahuje: ' + pack)
if len(m['files']) < 25:
    errs.append('méně než 25 zvuků: %d' % len(m['files']))
for e in errs:
    print('CHYBA:', e)
print('zvuky: %s' % ('OK' if not rc and not errs else 'SELHALO'))
sys.exit(1 if rc or errs else 0)
