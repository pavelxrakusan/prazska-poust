"""Stažení rastru relativních výšek budov IPR Praha (ImageServer, 1 m/px, F32) po blocích 1024 x 1024 px.

Zdroj: https://gs-pub.praha.eu/imgs/rest/services/d3m/relativni_vysky_budov/ImageServer, "data base © IPR Praha", CC BY 4.0.
Raster = normalizovaný povrch (výška střech nad terénem v m). Server má vlastní mřížku 1 m (S-JTSK, počátek
X0, Y1 níže), bloky se stahují přesně v ní (nearest, bez převzorkování). Blok (ci, cj) = sloupce
[ci*1024, ci*1024+1024), řádky [cj*1024, ...) vlastní mřížky, řádek 0 = sever.

Stahují se jen bloky, kterých se dotýká obálka nějaké budovy RÚIAN (budovy_<bbox>.geojsonl.gz). Požadavek ≤ 1024 x 1024 px
(ArcGIS vrací 500 u větších). Slušně: pauza 1 s, retry s back-off, obecný UA, cache (hotové bloky se nestahují znovu).
Výstup: .cache/beta2/ipr_vysky/raster/b_<ci>_<cj>.npz (uint16 po 0,1 m, záporné a nesmyslné hodnoty -> 0).

Použití (v pp-dev, z /work):
  python pipeline/fetch/ipr_vysky_raster.py --bbox home|praha [--force] [--probe]
"""
import gzip
import io
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.fetch import _net  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

SERVICE = 'https://gs-pub.praha.eu/imgs/rest/services/d3m/relativni_vysky_budov/ImageServer'
X0 = -757500.7777777761      # západní hrana pixelu 0 (S-JTSK E)
Y1 = -1031999.8888888881     # severní hrana řádku 0 (S-JTSK N)
NCOL = 37501                 # šířka rastru v px (extent xmin..xmax)
NROW = 28000
CH = 1024                    # velikost bloku v px
QUANT = 0.1                  # m
MAXQ = 3000                  # 300 m; vyšší = nesmysl
LAYER = 'ipr_vysky'


def raster_dir():
    d = os.path.join(_net.layer_dir(LAYER), 'raster')
    os.makedirs(d, exist_ok=True)
    return d


def chunk_path(ci, cj):
    return os.path.join(raster_dir(), 'b_%d_%d.npz' % (ci, cj))


def chunk_size(ci, cj):
    """(nx, nz) skutečná velikost bloku (u okraje rastru menší), 0 když mimo rastr."""
    nx = min(CH, NCOL - ci * CH)
    nz = min(CH, NROW - cj * CH)
    return (max(nx, 0), max(nz, 0))


def parse_tiff(data, nx, nz):
    """float32 (nz, nx). PIL čte LZW tiff, ale prázdné (řídké) dlaždice, které GDAL nezapíše (offset/počet bajtů 0),
    nechá s nesmyslným obsahem z paměti: ty se tu vynulují."""
    im = Image.open(io.BytesIO(data))
    a = np.array(im, dtype=np.float32)
    if a.shape != (nz, nx):
        raise RuntimeError('špatný rozměr %s, čekáno %s' % (a.shape, (nz, nx)))
    tv = im.tag_v2
    tw = tv.get(322)
    th = tv.get(323)
    offs = tv.get(324)
    cnts = tv.get(325)
    if tw and th and offs is not None and cnts is not None:
        tpr = int(math.ceil(nx / tw))
        for k, (o, c) in enumerate(zip(offs, cnts)):
            if o == 0 or c == 0:
                r, q = divmod(k, tpr)
                a[r * th:(r + 1) * th, q * tw:(q + 1) * tw] = 0.0
    return a


def clean(a):
    """float32 m -> uint16 po 0,1 m; NaN, nesmysly a záporné hodnoty (mosty, podjezdy) -> 0."""
    bad = ~np.isfinite(a) | (a < 0) | (a > MAXQ * QUANT) | ((a > 0) & (a < 1e-3))
    q = np.rint(np.where(bad, 0.0, a) / QUANT)
    return q.astype(np.uint16), int(bad.sum())


def fetch_chunk(ci, cj, force=False):
    p = chunk_path(ci, cj)
    if os.path.exists(p) and not force:
        return False
    nx, nz = chunk_size(ci, cj)
    if nx <= 0 or nz <= 0:
        return False
    e0 = X0 + ci * CH
    n1 = Y1 - cj * CH
    url = SERVICE + '/exportImage?' + '&'.join('%s=%s' % kv for kv in (
        ('bbox', '%.10f,%.10f,%.10f,%.10f' % (e0, n1 - nz, e0 + nx, n1)),
        ('bboxSR', '5514'), ('imageSR', '5514'), ('size', '%d,%d' % (nx, nz)),
        ('format', 'tiff'), ('pixelType', 'F32'), ('compression', 'LZ77'),
        ('interpolation', 'RSP_NearestNeighbor'), ('f', 'image')))
    t0 = time.time()
    data = _net.http(url)
    if data[:2] not in (b'II', b'MM'):
        raise RuntimeError('server nevrátil TIFF: ' + data[:300].decode('utf8', 'replace'))
    a = parse_tiff(data, nx, nz)
    q, nbad = clean(a)
    tmp = p + '.tmp.npz'
    np.savez_compressed(tmp, q=q, ci=ci, cj=cj)
    os.replace(tmp, p)
    print('  blok %d_%d %dx%d: %d kB TIFF, %d kB npz, %.1f s, nesmyslných %d, max %.1f m' % (
        ci, cj, nx, nz, len(data) // 1024, os.path.getsize(p) // 1024, time.time() - t0, nbad, q.max() * QUANT), flush=True)
    return True


def building_chunks(bbox_name):
    """Množina (ci, cj) bloků, kterých se dotýká obálka alespoň jedné budovy RÚIAN."""
    src = os.path.join(_net.CACHE_ROOT, 'ruian_budovy', 'budovy_%s.geojsonl.gz' % bbox_name)
    out = set()
    for line in gzip.open(src, 'rt', encoding='utf8'):
        f = json.loads(line)
        g = f['geometry']
        if not g:
            continue
        polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        xs = [p[0] for poly in polys for r in poly[:1] for p in r]
        ys = [p[1] for poly in polys for r in poly[:1] for p in r]
        i0 = int(math.floor((min(xs) - X0) / CH)); i1 = int(math.floor((max(xs) - X0) / CH))
        j0 = int(math.floor((Y1 - max(ys)) / CH)); j1 = int(math.floor((Y1 - min(ys)) / CH))
        for cj in range(j0, j1 + 1):
            for ci in range(i0, i1 + 1):
                if chunk_size(ci, cj)[0] > 0 and chunk_size(ci, cj)[1] > 0:
                    out.add((ci, cj))
    return out


def main():
    args = _net.parse_args('Raster relativních výšek budov IPR (ImageServer) po blocích')
    t0 = time.time()
    chunks = sorted(building_chunks(args.bbox), key=lambda c: (c[1], c[0]))
    todo = [c for c in chunks if args.force or not os.path.exists(chunk_path(*c))]
    print('bloky (%d x %d px) pro %s: %d, ke stažení %d (cca 0,1-0,3 MB každý)' % (CH, CH, args.bbox, len(chunks), len(todo)))
    if args.probe:
        return
    n = 0
    for k, c in enumerate(todo):
        if fetch_chunk(c[0], c[1], args.force):
            n += 1
        if (k + 1) % 20 == 0:
            print('  %d/%d, %.0f s' % (k + 1, len(todo), time.time() - t0), flush=True)
    tot = sum(os.path.getsize(chunk_path(*c)) for c in chunks if os.path.exists(chunk_path(*c)))
    _net.write_run(LAYER, 'raster_' + args.bbox, {
        'service': SERVICE, 'blocks': len(chunks), 'downloaded_now': n, 'block_px': CH, 'quant_m': QUANT,
        'bytes_total': tot, 'grid_origin_5514': [X0, Y1], 'raster_size_px': [NCOL, NROW],
        'format': 'npz uint16 po 0,1 m; záporné a nesmyslné hodnoty -> 0',
        'attribution': 'data base © IPR Praha, CC BY 4.0'})
    print('hotovo: %d bloků, %.1f MB, %.0f s' % (len(chunks), tot / 1e6, time.time() - t0))


if __name__ == '__main__':
    main()
