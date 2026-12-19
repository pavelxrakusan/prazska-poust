#!/usr/bin/env python3
"""Stáhne písmo Archivo (SIL OFL 1.1, variabilní osy wdth a wght) z repozitáře google/fonts,
podmnožuje na latinku a latin-ext (čeština) a zapíše woff2 do assets/fonts/.

Idempotentní: když MANIFEST.json a soubor sedí, nic nestahuje (--force vynutí nové stažení).
Stažený TTF je nedůvěryhodný vstup: čte ho jen fontTools.
Použití (kontejner pp-dev; fonttools a brotli v .cache/pylib):
  python tools/fetch_fonts.py [--force]
Instalace závislostí: pip install --target .cache/pylib fonttools brotli
"""
import hashlib, io, json, os, sys, urllib.request
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '.cache', 'pylib'))
from fontTools import subset
from fontTools.ttLib import TTFont

OUT = os.path.join(ROOT, 'assets', 'fonts')
BASE = 'https://raw.githubusercontent.com/google/fonts/main/ofl/archivo/'
TTF = 'Archivo%5Bwdth%2Cwght%5D.ttf'
OFL = 'OFL.txt'
HOST = 'raw.githubusercontent.com'
UA = {'User-Agent': 'prazska-poust-asset-fetch/1.0'}
MAX_BYTES = 150 * 1024
# latin + latin-ext (čeština, slovenština, polština…), běžná interpunkce, × a čísla s tabulkovými číslicemi
UNICODES = list(range(0x20, 0x7F)) + list(range(0xA0, 0x180)) + [
    0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2022, 0x2026, 0x2030, 0x2039, 0x203A,
    0x20AC, 0x2122, 0x2212, 0x2190, 0x2191, 0x2192, 0x2193, 0x2215, 0x00D7]
FEATURES = ['kern', 'tnum', 'lnum', 'pnum', 'liga', 'ccmp', 'locl', 'mark', 'mkmk']


def get(url):
    if not url.startswith('https://') or urlparse(url).hostname != HOST:
        raise SystemExit('Nepovolená URL: ' + url)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    force = '--force' in sys.argv
    man_p = os.path.join(OUT, 'MANIFEST.json')
    woff_p = os.path.join(OUT, 'archivo-var.woff2')
    ofl_p = os.path.join(OUT, 'OFL.txt')
    if not force and os.path.exists(man_p) and os.path.exists(woff_p) and os.path.exists(ofl_p):
        m = json.load(open(man_p, encoding='utf-8'))
        if m['files']['archivo-var.woff2']['sha256'] == sha(open(woff_p, 'rb').read()):
            print('Písmo je v pořádku (MANIFEST sedí), nic nestahuji.')
            return
    os.makedirs(OUT, exist_ok=True)
    ttf = get(BASE + TTF)
    ofl = get(BASE + OFL)
    if b'SIL OPEN FONT LICENSE' not in ofl.upper():
        raise SystemExit('OFL.txt nevypadá jako licence OFL')
    font = TTFont(io.BytesIO(ttf))
    if 'fvar' not in font:
        raise SystemExit('Stažené písmo není variabilní')
    axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in font['fvar'].axes}
    opt = subset.Options()
    opt.flavor = 'woff2'
    opt.layout_features = FEATURES
    opt.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    opt.notdef_outline = True
    opt.hinting = False
    opt.desubroutinize = True
    sub = subset.Subsetter(opt)
    sub.populate(unicodes=UNICODES)
    sub.subset(font)
    buf = io.BytesIO()
    font.flavor = 'woff2'
    font.save(buf)
    data = buf.getvalue()
    if len(data) > MAX_BYTES:
        raise SystemExit('Písmo má %d B, limit %d B' % (len(data), MAX_BYTES))
    cmap = TTFont(io.BytesIO(data)).getBestCmap()
    for ch in 'ěščřžýáíéúůďťňĚŠČŘŽÝÁÍÉÚŮĎŤŇóÓ×–—„“':
        if ord(ch) not in cmap:
            raise SystemExit('V písmu chybí znak ' + ch)
    open(woff_p, 'wb').write(data)
    open(ofl_p, 'wb').write(ofl)
    man = {
        'name': 'Archivo',
        'license': 'SIL Open Font License 1.1',
        'author': 'Omnibus-Type',
        'source': BASE + TTF,
        'license_source': BASE + OFL,
        'axes': {k: list(v) for k, v in axes.items()},
        'subset': 'latin + latin-ext (U+0020–017F, interpunkce, šipky), vlastnosti: ' + ', '.join(FEATURES),
        'files': {
            'archivo-var.woff2': {'bytes': len(data), 'sha256': sha(data), 'source_ttf_sha256': sha(ttf)},
            'OFL.txt': {'bytes': len(ofl), 'sha256': sha(ofl)},
        },
        'budget_bytes': MAX_BYTES,
    }
    open(man_p, 'w', encoding='utf-8').write(json.dumps(man, ensure_ascii=False, indent=2) + '\n')
    print('Hotovo: archivo-var.woff2 %d B, osy %s' % (len(data), axes))


if __name__ == '__main__':
    main()
