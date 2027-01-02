"""Stáhne zdroje pěchoty v4 (inf2) z oficiální stránky autora na itch.io do .cache/inf2dl/ (nic necommituje).

    python3 tools/fetch_inf2.py [--list]

Zdroje (vše CC0 1.0, autor Quaternius, https://quaternius.com):
  - Universal Base Characters [Standard] (tělo muž / žena, humanoidní kostra)
Stahuje se veřejnou anonymní cestou itch.io pro balíčky „zadej vlastní cenu“ (tlačítko „No thanks, just take me to the downloads“),
bez přihlášení. Když itch.io vyžaduje přihlášení nebo CAPTCHA, skript skončí chybou (nic neobchází).
Po stažení vypíše sha256 každého archivu; ten se zapisuje do assets/models/inf2/MANIFEST.json.
"""
import sys, os, re, json, hashlib, urllib.request, urllib.parse, http.cookiejar

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(ROOT, '.cache', 'inf2dl')
PACKS = [
    ('ubc', 'https://quaternius.itch.io/universal-base-characters', r'Standard'),
]


def opener():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [('User-Agent', 'Mozilla/5.0 (pp-fetch)')]
    return op


def get(op, u, data=None, hdr=None, raw=False):
    r = urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None, headers=hdr or {})
    err = None
    for _ in range(5):
        try:
            b = op.open(r, timeout=120).read()
            return b if raw else b.decode('utf-8', 'replace')
        except Exception as e:   # proxy občas utne spojení
            err = e
    raise err


def fetch(key, page, want, list_only=False):
    op = opener()
    s = get(op, page)
    if 'captcha' in s.lower():
        raise SystemExit(f'{key}: stránka chce CAPTCHA, neobcházím')
    tok = re.search(r'name="csrf_token" value="([^"]+)"', s).group(1)
    j = json.loads(get(op, page + '/download_url', {'csrf_token': tok}, {'X-Requested-With': 'XMLHttpRequest', 'Referer': page}))
    if 'url' not in j:
        raise SystemExit(f'{key}: itch.io nevrátil stránku ke stažení ({j}), neobcházím')
    dl = j['url']
    k = urllib.parse.unquote(dl.rsplit('/', 1)[1])
    d = get(op, dl)
    ups = re.findall(r'data-upload_id="(\d+)"', d)
    names = re.findall(r'class="upload_name".*?title="([^"]+)"', d, re.S)
    tok = re.search(r'name="csrf_token" value="([^"]+)"', d).group(1)
    for u, n in zip(ups, names):
        print(f'{key}: {n} (upload {u})')
        if list_only or not re.search(want, n):
            continue
        dst = os.path.join(OUT, n)
        if not os.path.exists(dst):
            r = json.loads(get(op, page + '/file/' + u + '?source=game_download', {'csrf_token': tok, 'download_key': k},
                               {'X-Requested-With': 'XMLHttpRequest', 'Referer': dl}))
            if 'url' not in r:
                raise SystemExit(f'{key}: odkaz na soubor nevrácen ({r})')
            b = get(op, r['url'], raw=True)
            open(dst, 'wb').write(b)
        h = hashlib.sha256(open(dst, 'rb').read()).hexdigest()
        print(f'  -> {os.path.relpath(dst, ROOT)} {os.path.getsize(dst)} B sha256 {h}')


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for key, page, want in PACKS:
        fetch(key, page, want, '--list' in sys.argv)
