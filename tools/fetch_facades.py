#!/usr/bin/env python3
"""Stáhne CC0 textury fasád a střech (Poly Haven 1K + ambientCG 1K), zmenší na 512 px
a uloží do assets/textures/facades/ (jpg) s MANIFEST.json. Záznam do assets/LICENSES.md.

Idempotentní: když MANIFEST.json a soubory sedí, nic nestahuje. Stažené soubory jsou
nedůvěryhodná data: čtou se jen přes Pillow / zipfile (jen vybrané členy, s limitem velikosti).
Použití (v kontejneru): python tools/fetch_facades.py [--force] [--preview]
  --preview  navíc vyrobí náhledy 2x2 do .cache/facades/preview_*.png
"""
import hashlib, io, json, os, sys, urllib.request, zipfile
from urllib.parse import urlparse
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'textures', 'facades')
CACHE = os.path.join(ROOT, '.cache', 'facades')
# (id, zdroj, role)  role = jen popis do manifestu
SETS = [
    ('concrete_slab_wall', 'ph', 'panelak'),
    ('Concrete034', 'acg', 'beton'),
    ('plastered_wall_02', 'ph', 'omitka_svetla'),
    ('grey_plaster_03', 'ph', 'omitka_okrova'),
    ('red_brick_03', 'ph', 'cihla'),
    ('concrete_wall_007', 'ph', 'prumysl'),
    ('Facade024A', 'acg', 'sklo'),
    ('clay_roof_tiles_02', 'ph', 'strecha_taska'),
    ('bitumen', 'ph', 'strecha_lepenka'),
    ('box_profile_metal_sheet', 'ph', 'strecha_plech'),
]
# Po náhledu 2x2 zamítnuto: concrete_tile_facade (skoro černá, spáry nečitelné), concrete_slab_wall_02
# (bednění jako prkna), beige_wall_002 (svislé švy), yellow_plaster_02 (svislé pruhy jako prkna).
ALT = {'concrete_wall_007': 'concrete_wall_005', 'Facade024A': 'Facade023A'}
SIZE = 512
MAX_TOTAL = 6 * 1024 * 1024
MAX_FILE = 1536 * 1024
HOSTS = ('dl.polyhaven.org', 'dl.polyhaven.com', 'api.polyhaven.com', 'ambientcg.com',
         'acg-download.struffelproductions.com')
PH_API = 'https://api.polyhaven.com/files/'
ACG_URL = 'https://ambientcg.com/get?file=%s_1K-JPG.zip'
UA = {'User-Agent': 'prazska-poust-asset-fetch/1.0'}


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check(url):
    if not url.startswith('https://') or urlparse(url).hostname not in HOSTS:
        raise SystemExit('Nepovolená URL: ' + url)


def get(url, limit=40 * 1024 * 1024):
    check(url)
    op = urllib.request.build_opener(SafeRedirect)
    with op.open(urllib.request.Request(url, headers=UA), timeout=120) as r:
        d = r.read(limit + 1)
    if len(d) > limit:
        raise SystemExit('Příliš velké: ' + url)
    return d


def sha(data):
    return hashlib.sha256(data).hexdigest()


def enc(raw, q):
    img = Image.open(io.BytesIO(raw))
    img.load()
    img = img.convert('RGB').resize((SIZE, SIZE), Image.LANCZOS)
    b = io.BytesIO()
    img.save(b, 'JPEG', quality=q, optimize=True, progressive=True)
    return b.getvalue()


def names(sets):
    return {'%s_%s.jpg' % (s, k) for s in sets for k in ('diff', 'nor')}


def manifest_ok(sets):
    mp = os.path.join(OUT, 'MANIFEST.json')
    try:
        m = json.load(open(mp, encoding='utf-8'))
        if {f['file'] for f in m['files']} != names(sets):
            return False
        return all(sha(open(os.path.join(OUT, f['file']), 'rb').read()) == f['sha256'] for f in m['files'])
    except Exception:
        return False


def fetch_ph(s):
    files = json.loads(get(PH_API + s, 5 << 20))
    out = {}
    for kind, key in (('diff', 'Diffuse'), ('nor', 'nor_gl')):
        m = files.get(key) or files.get(key.lower())
        if not m or '1k' not in m or 'jpg' not in m['1k']:
            return None
        info = m['1k']['jpg']
        raw = get(info['url'])
        if info.get('md5') and hashlib.md5(raw).hexdigest() != info['md5']:
            raise SystemExit('Nesedí md5: ' + info['url'])
        out[kind] = (raw, info['url'])
    return out, 'https://polyhaven.com/a/' + s, 'https://polyhaven.com/license'


def fetch_acg(s):
    url = ACG_URL % s
    z = zipfile.ZipFile(io.BytesIO(get(url, 30 << 20)))
    out = {}
    for kind, suf in (('diff', '_Color.jpg'), ('nor', '_NormalGL.jpg')):
        mem = [i for i in z.infolist() if i.filename.endswith(suf) and '/' not in i.filename and not i.filename.startswith('.')]
        if len(mem) != 1 or mem[0].file_size > 30 << 20:
            return None
        out[kind] = (z.read(mem[0]), url + '#' + mem[0].filename)
    return out, 'https://ambientcg.com/a/' + s, 'https://docs.ambientcg.com/license/'


def write_licenses(entries):
    p = os.path.join(ROOT, 'assets', 'LICENSES.md')
    marker = '## Textury fasád a střech (`assets/textures/facades/`)'
    sets = []
    for e in entries:
        if e['set'] not in [x[0] for x in sets]:
            sets.append((e['set'], e['source_page'], e['author_site']))
    block = (marker + '\n\n'
             '- Autoři: Poly Haven a přispěvatelé (https://polyhaven.com/license) a ambientCG (https://docs.ambientcg.com/license/), obojí **CC0 1.0** (bez nutnosti uvádět autora).\n'
             '- Použití: fasády a střechy budov (shader `sampler2DArray`), mapy Color/diffuse a normal GL, 1K zmenšeno na 512 px, JPEG; stahuje `tools/fetch_facades.py`.\n'
             '- Úpravy: pouze zmenšení (Lanczos) a překódování; zdroje, sha256 a velikosti v `assets/textures/facades/MANIFEST.json`.\n'
             '- Sady:\n' + ''.join('  - `%s` (%s): %s\n' % (s, a, u) for s, u, a in sets))
    old = open(p, encoding='utf-8').read()
    if marker in old:
        i = old.index(marker)
        j = old.find('\n## ', i + 1)
        old = old[:i] + (old[j + 1:] if j >= 0 else '')
    open(p, 'w', encoding='utf-8').write(old.rstrip('\n') + '\n\n' + block)


def preview(sets):
    for s in sets:
        d = Image.open(os.path.join(OUT, s + '_diff.jpg')).convert('RGB')
        sheet = Image.new('RGB', (SIZE * 2, SIZE * 2))
        for i in range(4):
            sheet.paste(d, ((i % 2) * SIZE, (i // 2) * SIZE))
        sheet.resize((SIZE, SIZE), Image.LANCZOS).save(os.path.join(CACHE, 'preview_%s.png' % s))


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    sets = [s for s, _, _ in SETS]
    # volitelný přepis: --use A=B (použije náhradu B místo A)
    for a in sys.argv[1:]:
        if a.startswith('--use='):
            k, v = a[6:].split(':')
            SETS[:] = [(v, src, r) if s == k else (s, src, r) for s, src, r in SETS]
    sets = [s for s, _, _ in SETS]
    if '--force' not in sys.argv and manifest_ok(sets):
        print('Fasády už sedí na MANIFEST.json, nic se nestahuje.')
        if '--preview' in sys.argv:
            preview(sets)
        return
    entries = []
    for s, src, role in SETS:
        r = (fetch_ph if src == 'ph' else fetch_acg)(s)
        if not r:
            raise SystemExit('CHYBÍ sada %s (bez 1K Color/NormalGL). Náhrada z rešerše: %s' % (s, ALT.get(s, '?')))
        got, page, lic = r
        for kind, q in (('diff', 82), ('nor', 85)):
            raw, url = got[kind]
            open(os.path.join(CACHE, '%s_%s_src.jpg' % (s, kind)), 'wb').write(raw)
            data = enc(raw, q)
            fn = '%s_%s.jpg' % (s, kind)
            open(os.path.join(OUT, fn), 'wb').write(data)
            print('%-44s %7d B' % (fn, len(data)))
            entries.append({'file': fn, 'set': s, 'role': role, 'map': 'diffuse' if kind == 'diff' else 'normal_gl',
                            'source_url': url, 'source_page': page, 'license': 'CC0', 'license_url': lic,
                            'author_site': 'Poly Haven' if src == 'ph' else 'ambientCG',
                            'sha256': sha(data), 'size': len(data), 'width': SIZE, 'height': SIZE})
    for f in os.listdir(OUT):
        if f != 'MANIFEST.json' and f not in names(sets):
            os.remove(os.path.join(OUT, f))
    for e in entries:
        if e['size'] > MAX_FILE:
            raise SystemExit('Soubor nad 1,5 MB: ' + e['file'])
    json.dump({'generator': 'tools/fetch_facades.py', 'order': sets,
               'files': sorted(entries, key=lambda e: e['file'])},
              open(os.path.join(OUT, 'MANIFEST.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    write_licenses(entries)
    t = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print('Celkem assets/textures/facades/: %.2f MB' % (t / 1048576))
    if t > MAX_TOTAL:
        raise SystemExit('Celkem nad 6 MB')
    if '--preview' in sys.argv:
        preview(sets)


if __name__ == '__main__':
    main()
