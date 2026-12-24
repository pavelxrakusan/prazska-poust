#!/usr/bin/env python3
"""Stáhne CC0 textury terénu z Poly Haven (1K), zmenší na 512 a zapíše do assets/textures/.

Idempotentní: když MANIFEST.json a soubory sedí, nic nestahuje.
Stažené soubory jsou nedůvěryhodná data: čtou se jen přes Pillow.
Použití (v kontejneru): python tools/fetch_textures.py [--force]
"""
import hashlib, io, json, os, sys, urllib.request
from urllib.parse import urlparse
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'textures')
CACHE = os.path.join(ROOT, '.cache', 'textures')
SETS = ['sand_01', 'grass_ground', 'dry_mud_field_001', 'asphalt_02', 'concrete_floor_worn_001', 'gravelly_sand',
        'rock_face_03', 'gravel_stones']   # poslední dvě: skála a suť pro strmé svahy (vrstvy 6 a 7)
SIZE = 512
MAX_TOTAL = 4 * 1024 * 1024
MAX_FILE = 2 * 1024 * 1024
WEBP_RATIO = 0.7  # WebP se použije, jen když je < 70 % velikosti JPG
HOSTS = ('dl.polyhaven.org', 'dl.polyhaven.com')
API = 'https://api.polyhaven.com/files/'
UA = {'User-Agent': 'prazska-poust-asset-fetch/1.0'}


def get(url):
    host = urlparse(url).hostname
    if not url.startswith('https://') or (host not in HOSTS and host != 'api.polyhaven.com'):
        raise SystemExit('Nepovolená URL: ' + url)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def pick(files, names):
    for k, v in files.items():
        if k.lower() in names:
            return v
    return None


def find_url(files, names):
    m = pick(files, names)
    if not m or '1k' not in m or 'jpg' not in m['1k']:
        return None
    return m['1k']['jpg']


def encode(img, q, fmt):
    b = io.BytesIO()
    if fmt == 'jpg':
        img.save(b, 'JPEG', quality=q, optimize=True, progressive=True)
    else:
        img.save(b, 'WEBP', quality=q, method=6)
    return b.getvalue()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manifest_ok():
    mp = os.path.join(OUT, 'MANIFEST.json')
    if not os.path.exists(mp):
        return False
    try:
        m = json.load(open(mp, encoding='utf-8'))
        names = {f['file'] for f in m['files']}
        if {s + k for s in SETS for k in ('_diff', '_nor')} != {os.path.splitext(n)[0] for n in names}:
            return False
        return all(sha(open(os.path.join(OUT, f['file']), 'rb').read()) == f['sha256'] for f in m['files'])
    except Exception:
        return False


def write_licenses(sets):
    p = os.path.join(ROOT, 'assets', 'LICENSES.md')
    marker = '## Poly Haven (textury terénu)'
    block = (marker + '\n\n'
             '- Autor: Poly Haven a přispěvatelé, licence **CC0 1.0** (bez nutnosti uvádět autora), https://polyhaven.com/license\n'
             '- Použití: `assets/textures/` (mapy diffuse a normal GL, 1K zmenšeno na 512 px, JPG/WebP), stahuje `tools/fetch_textures.py`.\n'
             '- Úpravy: pouze zmenšení (Lanczos) a překódování; zdroje, sha256 a velikosti v `assets/textures/MANIFEST.json`.\n'
             '- Sady:\n' + ''.join('  - `%s`: https://polyhaven.com/a/%s\n' % (s, s) for s in sets))
    old = open(p, encoding='utf-8').read() if os.path.exists(p) else '# Licence assetů\n\nKaždý asset: název, autor, licence, URL, úpravy.\n'
    if marker in old:
        i = old.index(marker)
        j = old.find('\n## ', i + 1)
        old = old[:i] + (old[j + 1:] if j >= 0 else '')
    open(p, 'w', encoding='utf-8').write(old.rstrip('\n') + '\n\n' + block)


def total_size():
    return sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    if '--force' not in sys.argv and manifest_ok():
        print('Textury už sedí na MANIFEST.json, nic se nestahuje.')
        print('Celkem assets/textures/: %.2f MB' % (total_size() / 1048576))
        return
    entries, used, problems = [], [], []
    for s in SETS:
        files = json.loads(get(API + s))
        d = find_url(files, ('diffuse', 'diff'))
        n = find_url(files, ('nor_gl',))
        if not d or not n:
            problems.append(s)
            print('CHYBÍ sada %s (nemá 1K JPG Diffuse + nor_gl). Návrh náhrady: jiná CC0 sada z Poly Haven, nestaženo.' % s)
            continue
        for kind, info, q in (('diff', d, 85), ('nor', n, 90)):
            raw = get(info['url'])
            cp = os.path.join(CACHE, '%s_%s.jpg' % (s, kind))
            open(cp, 'wb').write(raw)
            if info.get('md5') and hashlib.md5(raw).hexdigest() != info['md5']:
                raise SystemExit('Nesedí md5: ' + info['url'])
            img = Image.open(io.BytesIO(raw))
            img.load()
            img = img.convert('RGB').resize((SIZE, SIZE), Image.LANCZOS)
            jpg = encode(img, q, 'jpg')
            webp = encode(img, q, 'webp')
            fmt, data = ('webp', webp) if len(webp) < WEBP_RATIO * len(jpg) else ('jpg', jpg)
            fn = '%s_%s.%s' % (s, kind, fmt)
            for ext in ('jpg', 'webp'):
                old = os.path.join(OUT, '%s_%s.%s' % (s, kind, ext))
                if os.path.exists(old):
                    os.remove(old)
            open(os.path.join(OUT, fn), 'wb').write(data)
            print('%-40s %7d B (jpg %d, webp %d)' % (fn, len(data), len(jpg), len(webp)))
            entries.append({'file': fn, 'set': s, 'map': 'diffuse' if kind == 'diff' else 'normal_gl',
                            'source_url': info['url'], 'source_page': 'https://polyhaven.com/a/' + s,
                            'license': 'CC0', 'license_url': 'https://polyhaven.com/license',
                            'sha256': sha(data), 'size': len(data), 'width': SIZE, 'height': SIZE})
        used.append(s)
    if problems:
        raise SystemExit('Chybí sady: %s. Doplň náhradu ručně.' % ', '.join(problems))
    for e in entries:
        if e['size'] > MAX_FILE:
            raise SystemExit('Soubor nad 2 MB: ' + e['file'])
    json.dump({'generator': 'tools/fetch_textures.py', 'files': sorted(entries, key=lambda e: e['file'])},
              open(os.path.join(OUT, 'MANIFEST.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    write_licenses(used)
    t = total_size()
    print('Celkem assets/textures/: %.2f MB' % (t / 1048576))
    if t > MAX_TOTAL:
        raise SystemExit('Celkem nad 4 MB')


if __name__ == '__main__':
    main()
