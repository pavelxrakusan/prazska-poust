#!/usr/bin/env python3
"""Fáze 5, úkol A1: výšky budov z IPR Praha (Relativní výšky budov, CC BY 4.0) -> assets/map/heights.json.

1. Stáhne výřez rastru (1 m/px, F32) přes ImageServer po dlaždicích 2000x2000 do .cache/map/heights_raw.npy
   (uint16, centimetry, 0 = bez dat). Stahuje se jen jednou, další běh použije cache (--force = znovu).
2. Pro každou budovu z map.json (pořadí `b`) spočítá zonální statistiku nad polygonem zmenšeným o ~1 px:
   ploché střechy medián, šikmé 85. percentil; pokrytí < 30 % = bez dat (0).
3. Zapíše assets/map/heights.json: hlavička (sha256 map.json, počet budov, zdroj, licence) a pole `h` po 0,1 m.

Použití (v kontejneru pp-dev, Pillow/pyproj v .cache/pylib):
    python tools/fetch_heights.py [--force] [--check-only]
"""
import hashlib, json, os, sys, time, io, math, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _mapgeo import *            # noqa: F401,F403  (ROOT, local_to_sjtsk, HALF, UA ...)
import numpy as np
from PIL import Image, ImageDraw

SVC = 'https://gs-pub.praha.eu/imgs/rest/services/d3m/relativni_vysky_budov/ImageServer/exportImage'
# počátek nativní mřížky rastru (kvůli zarovnání na pixely bez převzorkování)
OX, OY = -757500.7777777761, -1059999.888888888
CACHE = os.path.join(ROOT, '.cache', 'map')
RAW = os.path.join(CACHE, 'heights_raw.npy')
RAWMETA = os.path.join(CACHE, 'heights_raw.json')
OUT = os.path.join(ROOT, 'assets', 'map', 'heights.json')
TILE = 2000
MIN_COV = 0.30


def envelope():
    """Obálka výseku 8x8 km v S-JTSK (+ rezerva 30 m), zarovnaná na pixely služby."""
    es, ns = [], []
    t = np.linspace(-HALF, HALF, 41)
    for a in t:
        for (x, z) in ((a, -HALF), (a, HALF), (-HALF, a), (HALF, a)):
            e, n = local_to_sjtsk(x, z); es.append(e); ns.append(n)
    e0 = OX + math.floor((min(es) - 30 - OX)); e1 = OX + math.ceil((max(es) + 30 - OX))
    n0 = OY + math.floor((min(ns) - 30 - OY)); n1 = OY + math.ceil((max(ns) + 30 - OY))
    return e0, e1, n0, n1


def fetch_tile(e0, n0, w, h):
    q = urllib.parse.urlencode({
        'bbox': '%.7f,%.7f,%.7f,%.7f' % (e0, n0, e0 + w, n0 + h), 'bboxSR': 5514, 'imageSR': 5514,
        'size': '%d,%d' % (w, h), 'format': 'tiff', 'pixelType': 'F32',
        'interpolation': 'RSP_NearestNeighbor', 'compression': 'LZ77', 'f': 'image'})
    for attempt in range(4):
        try:
            d = urllib.request.urlopen(urllib.request.Request(SVC + '?' + q, headers={'User-Agent': UA}), timeout=180).read()
            a = np.array(Image.open(io.BytesIO(d)))
            if a.shape != (h, w):
                raise ValueError('tvar %s' % (a.shape,))
            return a
        except Exception as ex:
            print('  chyba %s, pokus %d' % (ex, attempt + 1)); time.sleep(5 * (attempt + 1))
    raise SystemExit('stažení dlaždice selhalo')


def download(force):
    e0, e1, n0, n1 = envelope()
    W, Hh = int(round(e1 - e0)), int(round(n1 - n0))
    meta = {'e0': e0, 'n1': n1, 'w': W, 'h': Hh}
    if os.path.exists(RAW) and os.path.exists(RAWMETA) and not force:
        m = json.load(open(RAWMETA))
        if m == meta:
            print('raster z cache %s (%dx%d px)' % (RAW, W, Hh)); return np.load(RAW, mmap_mode='r'), meta
    os.makedirs(CACHE, exist_ok=True)
    print('stahuji %dx%d px (1 m) po dlaždicích %d' % (W, Hh, TILE))
    mos = np.zeros((Hh, W), np.uint16)
    nt = 0
    for ty in range(0, Hh, TILE):
        for tx in range(0, W, TILE):
            w, h = min(TILE, W - tx), min(TILE, Hh - ty)
            # řádek 0 = sever; dlaždice od severní hrany ty dolů
            a = fetch_tile(e0 + tx, n1 - ty - h, w, h)
            a = np.nan_to_num(a, nan=0.0, posinf=0.0, neginf=0.0)
            mos[ty:ty + h, tx:tx + w] = np.clip(np.round(np.maximum(a, 0) * 100), 0, 65535).astype(np.uint16)
            nt += 1
            print('  dlaždice %d hotova (%d,%d) nenulových %.1f %%' % (nt, tx, ty, 100 * (a > 0).mean()))
            time.sleep(1.5)
    np.save(RAW, mos); json.dump(meta, open(RAWMETA, 'w'))
    return mos, meta


def erode(m):
    """Zmenšení masky o 1 px (4-okolí)."""
    r = m.copy()
    r[1:, :] &= m[:-1, :]; r[:-1, :] &= m[1:, :]; r[:, 1:] &= m[:, :-1]; r[:, :-1] &= m[:, 1:]
    return r


def compute(mos, meta, bld):
    e0, n1 = meta['e0'], meta['n1']
    H_, W_ = mos.shape
    out = np.zeros(len(bld), np.int32)         # 0,1 m
    cov_all = np.zeros(len(bld)); pitched = np.zeros(len(bld), bool)
    for i, b in enumerate(bld):
        c = np.array(b[2], np.float64).reshape(-1, 2) * 0.5      # lokální metry (kvantizace 0,5 m)
        e, n = local_to_sjtsk(c[:, 0], c[:, 1])
        px = np.asarray(e) - e0; py = n1 - np.asarray(n)
        x0, x1 = int(math.floor(px.min())) - 1, int(math.ceil(px.max())) + 1
        y0, y1 = int(math.floor(py.min())) - 1, int(math.ceil(py.max())) + 1
        if x1 <= 0 or y1 <= 0 or x0 >= W_ or y0 >= H_:
            continue
        cx0, cy0 = max(x0, 0), max(y0, 0); cx1, cy1 = min(x1, W_), min(y1, H_)
        if cx1 - cx0 < 1 or cy1 - cy0 < 1:
            continue
        w, h = x1 - x0, y1 - y0
        im = Image.new('1', (w, h), 0)
        ImageDraw.Draw(im).polygon([(float(x - x0), float(y - y0)) for x, y in zip(px, py)], fill=1)
        mask = np.array(im, bool)
        if mask.sum() > 30:
            er = erode(mask)
            if er.sum() >= 6:
                mask = er
        sub = np.zeros((h, w), np.uint16)
        sub[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0] = mos[cy0:cy1, cx0:cx1]
        n_m = int(mask.sum())
        if n_m == 0:
            continue
        v = sub[mask].astype(np.float64) / 100.0
        valid = v > 0.2
        cov = valid.mean(); cov_all[i] = cov
        if cov < MIN_COV:
            continue
        v = v[valid]
        p10, p50, p85, p90 = np.percentile(v, [10, 50, 85, 90])
        pit = len(v) >= 12 and (p90 - p10) > 0.25 * p90      # velký rozptyl = šikmá střecha
        pitched[i] = pit
        out[i] = int(round((p85 if pit else p50) * 10))
    return out, cov_all, pitched


def check(bld, hts, labels):
    print('\nKontrola známých budov (rastr IPR vs. dnešní odhad v map.json):')
    # 1) pojmenované budovy z labelů typu 3 (centroid -> budova, která ho obsahuje nebo nejbližší)
    cents = []
    for b in bld:
        c = np.array(b[2], np.float64).reshape(-1, 2) * 0.5
        cents.append(c.mean(axis=0))
    cents = np.array(cents)
    names = ('Rezidence Modřanka Tower', 'Radnice Prahy 12', 'OC Vltava', 'Nanebevzetí Panny Marie',
             'Modřanský cukrovar', 'zámek Komořany', 'ČHMÚ', 'Modřanská zvonice')
    rows = []
    for l in labels:
        if l[0] in names:
            d = np.hypot(cents[:, 0] - l[1], cents[:, 1] - l[2]); i = int(d.argmin())
            rows.append((l[0], i, bld[i][0], bld[i][1], hts[i] / 10, d[i]))
    for r in rows:
        print('  %-28s #%-6d typ %d  odhad %5.1f m  IPR %5.1f m  (vzdálenost %.0f m)' % r)
    # 2) nejvyšší budovy podle IPR (paneláky/věže)
    top = np.argsort(-hts)[:8]
    print('  nejvyšší podle IPR:')
    for i in top:
        print('    #%-6d typ %d  odhad %5.1f  IPR %5.1f  střed (%.0f, %.0f)' % (i, bld[i][0], bld[i][1], hts[i] / 10, cents[i][0], cents[i][1]))
    # 3) paneláky typ 1 u Modřan (nejvíc podobných) a rodinné domy typ 0 v okolí středu mapy
    t1 = [i for i in range(len(bld)) if bld[i][0] == 1 and hts[i] > 0 and abs(cents[i][0] + 500) < 1500 and abs(cents[i][1] - 200) < 1500]
    t1 = sorted(t1, key=lambda i: -hts[i])[:5]
    print('  paneláky (typ 1, okolí Modřan):')
    for i in t1:
        print('    #%-6d odhad %5.1f  IPR %5.1f  střed (%.0f, %.0f)' % (i, bld[i][1], hts[i] / 10, cents[i][0], cents[i][1]))
    t0 = [i for i in range(len(bld)) if bld[i][0] == 0 and hts[i] > 0 and abs(cents[i][0]) < 800 and abs(cents[i][1] - 300) < 800][:5]
    print('  rodinné domy (typ 0):')
    for i in t0:
        print('    #%-6d odhad %5.1f  IPR %5.1f  střed (%.0f, %.0f)' % (i, bld[i][1], hts[i] / 10, cents[i][0], cents[i][1]))


def main():
    force = '--force' in sys.argv
    mp = os.path.join(ROOT, 'map.json')
    raw = open(mp, 'rb').read()
    j = json.loads(raw)
    bld = j['b']
    mos, meta = download(force)
    t = time.time()
    hts, cov, pit = compute(mos, meta, bld)
    print('zonální statistika %.0f s' % (time.time() - t))
    nz = hts > 0
    n = len(bld)
    print('budov %d, s výškou %d (%.1f %%), bez dat %d (%.1f %%)' % (n, nz.sum(), 100 * nz.mean(), n - nz.sum(), 100 * (1 - nz.mean())))
    print('šikmé střechy (p85): %d, ploché (medián): %d' % (pit[nz].sum(), (~pit[nz]).sum()))
    v = hts[nz] / 10
    print('výšky m: min %.1f, p5 %.1f, medián %.1f, p95 %.1f, max %.1f' % (v.min(), *np.percentile(v, [5, 50, 95]), v.max()))
    hist = np.histogram(v, bins=[0, 3, 5, 8, 12, 20, 30, 50, 300])
    print('histogram:', ', '.join('%g-%g: %d' % (hist[1][k], hist[1][k + 1], hist[0][k]) for k in range(len(hist[0]))))
    for ty in range(7):
        sel = np.array([b[0] == ty for b in bld])
        if sel.sum():
            print('  typ %d: %5d budov, bez dat %.1f %%, medián IPR %.1f m, medián odhad %.1f m' % (
                ty, sel.sum(), 100 * (1 - (hts[sel] > 0).mean()), np.median(hts[sel][hts[sel] > 0]) / 10 if (hts[sel] > 0).any() else 0,
                np.median([b[1] for b, s in zip(bld, sel) if s])))
    check(bld, hts, j['l'])
    if '--check-only' in sys.argv:
        return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc = {'v': 1, 'unit_m': 0.1, 'count': n, 'map_sha256': hashlib.sha256(raw).hexdigest(),
           'source': 'IPR Praha, Relativní výšky budov (ImageServer d3m/relativni_vysky_budov)',
           'license': 'CC BY 4.0', 'attribution': 'Výšky budov © IPR Praha (CC BY 4.0)',
           'method': 'zonální statistika (medián / 85. percentil při šikmé střeše) nad polygony budov z map.json zmenšenými o 1 px; pokrytí < 30 % = 0 (bez dat)',
           'h': [int(x) for x in hts]}
    s = json.dumps(doc, separators=(',', ':'), ensure_ascii=False)
    open(OUT, 'w', encoding='utf-8').write(s)
    print('zapsáno %s (%.1f kB)' % (OUT, len(s) / 1024))
    # sekce 'heights' v assets/map/MANIFEST.json (sekci 'ortho' zapisuje tools/fetch_ortho.py)
    import datetime
    b = s.encode('utf-8')
    mpath = os.path.join(os.path.dirname(OUT), 'MANIFEST.json')
    man = json.load(open(mpath, encoding='utf-8')) if os.path.exists(mpath) else {}
    man['heights'] = {
        'file': 'heights.json', 'size': len(b), 'sha256': hashlib.sha256(b).hexdigest(),
        'source': doc['source'], 'source_url': 'https://gs-pub.praha.eu/imgs/rest/services/d3m/relativni_vysky_budov/ImageServer',
        'license': 'CC BY 4.0', 'license_url': 'https://creativecommons.org/licenses/by/4.0/',
        'attribution': doc['attribution'], 'modification': doc['method'],
        'downloaded': datetime.date.today().isoformat(), 'count': n, 'map_sha256': doc['map_sha256']}
    json.dump(man, open(mpath, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
