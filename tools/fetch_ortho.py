#!/usr/bin/env python3
"""Fáze 5, úkol A2: ortofoto ČÚZK (CC BY 4.0) převzorkované na lokální osy mapy -> assets/map/ortho_{2048,4096}.jpg.

1. Stáhne obálku výseku 8x8 km v S-JTSK (1 m/px) ze služby ORTOFOTO/MapServer po dlaždicích do .cache/map/ortho_raw/*.png
   (jednou, další běh použije cache; --force = znovu).
2. Převzorkuje na lokální osy (x na východ, z na jih; jako map.json / build8.py): obraz 8192² s bilineárním vzorkováním,
   zmenšení boxem na 4096² a 2048². Řádek 0 = sever (z = -4000), sloupec 0 = západ (x = -4000), pixel = (x,z)+4000 / 8000.
3. Uloží JPEG, spočítá sha256, zapíše assets/map/MANIFEST.json (zdroj, licence, úpravy, rozměry, datum).

Použití (kontejner pp-dev; Pillow, pyproj, numpy v .cache/pylib):
    python tools/fetch_ortho.py [--force] [--quality 80]
"""
import hashlib, io, json, math, os, sys, time, urllib.parse, urllib.request, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _mapgeo import *            # noqa: F401,F403
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

SVC = 'https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer/export'
CACHE = os.path.join(ROOT, '.cache', 'map', 'ortho_raw')
OUTD = os.path.join(ROOT, 'assets', 'map')
TILE = 3000
SS = 8192                  # nadvzorkování před zmenšením
Q = 80
for i, a in enumerate(sys.argv):
    if a == '--quality':
        Q = int(sys.argv[i + 1])


def envelope():
    es, ns = [], []
    t = np.linspace(-HALF, HALF, 41)
    for a in t:
        for (x, z) in ((a, -HALF), (a, HALF), (-HALF, a), (HALF, a)):
            e, n = local_to_sjtsk(x, z); es.append(e); ns.append(n)
    return math.floor(min(es)) - 12, math.ceil(max(es)) + 12, math.floor(min(ns)) - 12, math.ceil(max(ns)) + 12


def fetch(e0, n0, w, h, path):
    q = urllib.parse.urlencode({'bbox': '%d,%d,%d,%d' % (e0, n0, e0 + w, n0 + h), 'bboxSR': 5514, 'imageSR': 5514,
                                'size': '%d,%d' % (w, h), 'format': 'png24', 'transparent': 'false', 'f': 'image'})
    for attempt in range(4):
        try:
            d = urllib.request.urlopen(urllib.request.Request(SVC + '?' + q, headers={'User-Agent': UA}), timeout=300).read()
            im = Image.open(io.BytesIO(d)).convert('RGB')
            if im.size != (w, h):
                raise ValueError('rozměr %s' % (im.size,))
            im.save(path)
            return
        except Exception as ex:
            print('  chyba %s, pokus %d' % (ex, attempt + 1)); time.sleep(8 * (attempt + 1))
    raise SystemExit('stažení dlaždice selhalo')


def mosaic(force):
    e0, e1, n0, n1 = envelope()
    W, Hh = e1 - e0, n1 - n0
    os.makedirs(CACHE, exist_ok=True)
    mos = np.zeros((Hh, W, 3), np.uint8)
    nx, ny = math.ceil(W / TILE), math.ceil(Hh / TILE)
    tw, th = math.ceil(W / nx), math.ceil(Hh / ny)
    print('obálka S-JTSK: e %d..%d, n %d..%d (%dx%d px), %d dlaždic' % (e0, e1, n0, n1, W, Hh, nx * ny))
    for ty in range(ny):
        for tx in range(nx):
            x0, y0 = tx * tw, ty * th
            w, h = min(tw, W - x0), min(th, Hh - y0)
            path = os.path.join(CACHE, 't_%d_%d_%d_%d.png' % (e0, n1, tx, ty))
            if force or not os.path.exists(path):
                fetch(e0 + x0, n1 - y0 - h, w, h, path); time.sleep(2.0)
                print('  stažena dlaždice %d/%d' % (ty * nx + tx + 1, nx * ny))
            mos[y0:y0 + h, x0:x0 + w] = np.array(Image.open(path).convert('RGB'))
    return mos, e0, n1


def warp(mos, e0, n1):
    """Vrací pole SSxSSx3 (float32) vzorkované na lokální mřížce (střed pixelu)."""
    H_, W_ = mos.shape[:2]
    # souřadnice pro hrubou mřížku, mezi uzly lineární interpolace (transformace je hladká)
    K = 129
    gx = np.linspace(-HALF, HALF, K)
    GX, GZ = np.meshgrid(gx, gx)               # GZ řádky
    E, N = local_to_sjtsk(GX, GZ)
    PX = (np.asarray(E) - e0); PY = (n1 - np.asarray(N))
    step = 2 * HALF / SS
    pos = (np.arange(SS) + 0.5) * step         # vzdálenost od -HALF
    fi = pos / (2 * HALF) * (K - 1)
    i0 = np.minimum(fi.astype(int), K - 2); ft = fi - i0
    out = np.zeros((SS // 2, SS // 2, 3), np.float32)
    # hrubé pole interpolujeme po řádcích bloku
    def interp(M, r0, r1):
        # M[K,K] (řádek=z, sloupec=x) -> blok [r1-r0, SS]
        rows = M[i0[r0:r1]] * (1 - ft[r0:r1, None]) + M[i0[r0:r1] + 1] * ft[r0:r1, None]       # [rb, K]
        return rows[:, i0] * (1 - ft[None, :]) + rows[:, i0 + 1] * ft[None, :]
    B = 128
    for r0 in range(0, SS, B):
        r1 = min(SS, r0 + B)
        px = interp(PX, r0, r1) - 0.5; py = interp(PY, r0, r1) - 0.5       # střed pixelu rastru = celé číslo
        x0 = np.floor(px).astype(np.int64); y0 = np.floor(py).astype(np.int64)
        fx = (px - x0)[..., None].astype(np.float32); fy = (py - y0)[..., None].astype(np.float32)
        x0 = np.clip(x0, 0, W_ - 2); y0 = np.clip(y0, 0, H_ - 2)
        a = mos[y0, x0].astype(np.float32); b = mos[y0, x0 + 1].astype(np.float32)
        c = mos[y0 + 1, x0].astype(np.float32); d = mos[y0 + 1, x0 + 1].astype(np.float32)
        blk = (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy      # [rb, SS, 3]
        blk = blk.reshape(blk.shape[0] // 2, 2, SS // 2, 2, 3).mean(axis=(1, 3))      # -> 4096
        out[r0 // 2:r1 // 2] = blk
    return out


def save(arr, size, name):
    a = arr
    while a.shape[0] > size:
        a = a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 3).mean(axis=(1, 3))
    im = Image.fromarray(np.clip(np.round(a), 0, 255).astype(np.uint8))
    p = os.path.join(OUTD, name)
    im.save(p, 'JPEG', quality=Q, optimize=True, progressive=True, subsampling='4:2:0')
    b = open(p, 'rb').read()
    print('%s: %d px, %.2f MB' % (name, size, len(b) / 1048576))
    return {'file': name, 'size': len(b), 'sha256': hashlib.sha256(b).hexdigest(), 'width': size, 'height': size,
            'm_per_px': 2 * HALF / size}


def main():
    os.makedirs(OUTD, exist_ok=True)
    mos, e0, n1 = mosaic('--force' in sys.argv)
    t = time.time()
    arr = warp(mos, e0, n1)
    print('převzorkování %.0f s' % (time.time() - t))
    files = [save(arr, 2048, 'ortho_2048.jpg'), save(arr, 4096, 'ortho_4096.jpg')]
    mpath = os.path.join(OUTD, 'MANIFEST.json')
    man = json.load(open(mpath, encoding='utf-8')) if os.path.exists(mpath) else {}
    man['ortho'] = {
        'source': 'ČÚZK, Ortofoto ČR (ArcGIS MapServer ORTOFOTO)',
        'source_url': 'https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer',
        'license': 'CC BY 4.0', 'license_url': 'https://creativecommons.org/licenses/by/4.0/',
        'attribution': 'Ortofoto © ČÚZK',
        'modification': 'Exportováno ve 1 m/px v S-JTSK, převzorkováno (bilineárně, nadvzorkování 2x) na lokální osy mapy (x východ, z jih, 8000 m), uloženo jako JPEG q%d.' % Q,
        'downloaded': datetime.date.today().isoformat(),
        'orientation': 'Pixel (i řádek, j sloupec): x = -4000 + (j+0.5)*8000/N, z = -4000 + (i+0.5)*8000/N metrů v lokálních osách map.json (řádek 0 = sever, z roste k jihu).',
        'files': files}
    json.dump(man, open(mpath, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('zapsáno', mpath)


if __name__ == '__main__':
    main()
