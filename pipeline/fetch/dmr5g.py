"""Stažení DMR 5G z ImageServeru ČÚZK po blocích do .cache/beta2/dmr5g/ (neopakuje už stažené).

Vzorky leží ve vrcholech mřížky světových souřadnic (x = i*krok, z = j*krok, relativně k E0/N0).
exportImage vzorkuje ve středech pixelů, proto je bbox posunutý o půl kroku.
Řádek 0 obrázku = sever = nejmenší z.

Použití (v kontejneru pp-dev, z /work):
  python pipeline/fetch/dmr5g.py prague2    # celá Praha, 2 m (zdroj pyramidy terrain.py), ~1,2 GB F32, cache komprimovaná
  python pipeline/fetch/dmr5g.py prague     # (stará varianta) celá Praha, 10 m ze serverové pyramidy
  python pipeline/fetch/dmr5g.py home       # domácí výřez, 2 m
"""
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

SERVICE = 'https://ags.cuzk.gov.cz/arcgis2/rest/services/dmr5g/ImageServer'
UA = 'Mozilla/5.0 (compatible; generic-map-data-client)'
CACHE = os.path.join(crs.ROOT, '.cache', 'beta2', 'dmr5g')
MAX_PX = 2000   # server vrací HTTP 500 už u 2178 x 3587 px; 2200 x 2000 prošlo
PAUSE = 1.5
NODATA_LIMIT = -1000.0   # ČÚZK NoData je velké záporné číslo / NaN

_last = [0.0]


def _get(url, tries=5):
    for k in range(tries):
        dt = time.time() - _last[0]
        if dt < PAUSE:
            time.sleep(PAUSE - dt)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
                ctype = r.headers.get('Content-Type', '')
            if 'json' in ctype or data[:1] == b'{':
                raise RuntimeError('server vrátil JSON: ' + data[:300].decode('utf8', 'replace'))
            return data
        except (urllib.error.URLError, RuntimeError, TimeoutError, ConnectionError) as ex:
            wait = 5 * (2 ** k)
            print('  chyba (%s), pokus %d/%d, čekám %d s' % (ex, k + 1, tries, wait), flush=True)
            time.sleep(wait)
    raise RuntimeError('stažení selhalo: ' + url)


QOFF = 100.0     # komprimovaná cache bloků: uint16, h = QOFF + v * QSTEP, 65535 = NoData (chyba <= 5 mm)
QSTEP = 0.01


def block_path(step, i0, j0, nx, nz):
    return os.path.join(CACHE, 's%g_i%d_j%d_%dx%d.npy' % (step, i0, j0, nx, nz))


def block_path_z(step, i0, j0, nx, nz):
    return os.path.join(CACHE, 's%g_i%d_j%d_%dx%d.npz' % (step, i0, j0, nx, nz))


def _pack(a):
    q = np.rint((a - QOFF) / QSTEP)
    bad = ~np.isfinite(q)
    q = np.clip(np.where(bad, 0, q), 0, 65534)
    q[bad] = 65535
    return q.astype(np.uint16)


def _unpack(q):
    a = (QOFF + q.astype(np.float64) * QSTEP).astype(np.float32)
    a[q == 65535] = np.nan
    return a


def block_url(step, i0, j0, nx, nz):
    e_min = crs.E0 + i0 * step - step / 2
    e_max = crs.E0 + (i0 + nx - 1) * step + step / 2
    n_top = crs.N0 - (j0 * step - step / 2)
    n_bot = crs.N0 - ((j0 + nz - 1) * step + step / 2)
    q = {
        'bbox': '%.3f,%.3f,%.3f,%.3f' % (e_min, n_bot, e_max, n_top),
        'bboxSR': '5514', 'imageSR': '5514', 'size': '%d,%d' % (nx, nz),
        'format': 'tiff', 'pixelType': 'F32', 'interpolation': 'RSP_BilinearInterpolation', 'f': 'image',
    }
    return SERVICE + '/exportImage?' + urllib.parse.urlencode(q, safe=',')


def fetch_block(step, i0, j0, nx, nz):
    """Vzorky x = (i0..i0+nx-1)*krok, z = (j0..j0+nz-1)*krok. Vrací float32 (nz, nx), NaN = NoData."""
    p = block_path(step, i0, j0, nx, nz)
    pz = block_path_z(step, i0, j0, nx, nz)
    if os.path.exists(pz):
        return _unpack(np.load(pz)['q'])
    if os.path.exists(p):
        return np.load(p)
    assert nx <= MAX_PX and nz <= MAX_PX
    url = block_url(step, i0, j0, nx, nz)
    print('stahuji %s' % os.path.basename(pz), flush=True)
    t0 = time.time()
    data = _get(url)
    im = Image.open(io.BytesIO(data))
    a = np.array(im, dtype=np.float32)
    if a.shape != (nz, nx):
        raise RuntimeError('špatný rozměr %s, čekáno %s' % (a.shape, (nz, nx)))
    bad = ~np.isfinite(a) | (a < NODATA_LIMIT)
    a[bad] = np.nan
    os.makedirs(CACHE, exist_ok=True)
    np.savez_compressed(pz + '.tmp.npz', q=_pack(a))
    os.replace(pz + '.tmp.npz', pz)
    print('  %d B za %.1f s, NoData %d, rozsah %.2f..%.2f' % (len(data), time.time() - t0, int(bad.sum()),
                                                            float(np.nanmin(a)), float(np.nanmax(a))), flush=True)
    return a


def split(n, maxn=MAX_PX):
    """Rozdělí n vzorků na co nejrovnoměrnější díly <= maxn: [(offset, délka)]."""
    k = math.ceil(n / maxn)
    base, extra = divmod(n, k)
    out = []
    o = 0
    for q in range(k):
        L = base + (1 if q < extra else 0)
        out.append((o, L))
        o += L
    return out


def fetch_grid(step, i_min, i_max, j_min, j_max):
    """Souvislá mřížka vzorků i in [i_min, i_max], j in [j_min, j_max] (včetně), složená z bloků. float32 (nz, nx)."""
    nx = i_max - i_min + 1
    nz = j_max - j_min + 1
    out = np.full((nz, nx), np.nan, dtype=np.float32)
    for oj, lj in split(nz):
        for oi, li in split(nx):
            out[oj:oj + lj, oi:oi + li] = fetch_block(step, i_min + oi, j_min + oj, li, lj)
    return out


def prague_range():
    """Rozsah indexů vzorků 10 m: obálka dlaždic L0 protínajících Prahu + 1 vzorek (kvůli filtru L1 -> L0)."""
    ts = crs.tiles_intersecting_prague(0)
    T = crs.tile_size(0)
    step = crs.LODS[1]['step']
    tx0 = min(t[0] for t in ts); tx1 = max(t[0] for t in ts) + 1
    tz0 = min(t[1] for t in ts); tz1 = max(t[1] for t in ts) + 1
    return (int(round(tx0 * T / step)) - 1, int(round(tx1 * T / step)) + 1,
            int(round(tz0 * T / step)) - 1, int(round(tz1 * T / step)) + 1)


def home_range():
    t = crs.tile_size(3)
    ts = crs.home_tiles()
    step = crs.LODS[3]['step']
    tx0 = min(a for a, b in ts); tx1 = max(a for a, b in ts) + 1
    tz0 = min(b for a, b in ts); tz1 = max(b for a, b in ts) + 1
    return (int(round(tx0 * t / step)), int(round(tx1 * t / step)), int(round(tz0 * t / step)), int(round(tz1 * t / step)))


def split_forced(lo, hi, cuts, maxn=MAX_PX):
    """Rozdělí [lo, hi) na bloky <= maxn s pevnými řezy `cuts` (aby se znovu použily už stažené bloky): [(začátek, délka)]."""
    pts = [lo] + sorted(c for c in cuts if lo < c < hi) + [hi]
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        for o, L in split(b - a, maxn):
            out.append((a + o, L))
    return out


# řezy shodné s dřívějším stažením domácího výřezu (4 481 vzorků 2 m ve 3 blocích po 1494/1494/1493)
HOME2_CUTS = (-2240, -746, 748, 2241)


def prague2_range(margin=10):
    """Rozsah vzorků 2 m (i0, i1, j0, j1 včetně): obálka dlaždic L0 protínajících Prahu + margin vzorků (filtr L0 má poloměr 10)."""
    ts = crs.tiles_intersecting_prague(0)
    k = int(round(crs.tile_size(0) / 2.0))
    return (min(t[0] for t in ts) * k - margin, (max(t[0] for t in ts) + 1) * k + margin,
            min(t[1] for t in ts) * k - margin, (max(t[1] for t in ts) + 1) * k + margin)


def load_prague2(margin=10):
    """Celá Praha v 2 m: float32 (nz, nx), NaN tam, kde není potřeba (bloky mimo dlaždice L0 se nestahují)."""
    i0, i1, j0, j1 = prague2_range(margin)
    k = int(round(crs.tile_size(0) / 2.0))
    need = set(crs.tiles_intersecting_prague(0))
    out = np.full((j1 - j0 + 1, i1 - i0 + 1), np.nan, dtype=np.float32)
    nb = 0
    skipped = 0
    for oj, lj in split_forced(j0, j1 + 1, HOME2_CUTS):
        for oi, li in split_forced(i0, i1 + 1, HOME2_CUTS):
            tx0 = math.floor((oi - margin) / k); tx1 = math.floor((oi + li - 1 + margin) / k)
            tz0 = math.floor((oj - margin) / k); tz1 = math.floor((oj + lj - 1 + margin) / k)
            if not any((tx, tz) in need for tx in range(tx0, tx1 + 1) for tz in range(tz0, tz1 + 1)):
                skipped += 1
                continue
            out[oj - j0:oj - j0 + lj, oi - i0:oi - i0 + li] = fetch_block(2.0, oi, oj, li, lj)
            nb += 1
    print('bloků stažených/načtených %d, přeskočených %d' % (nb, skipped), flush=True)
    return (i0, i1, j0, j1), out


def load_prague():
    r = prague_range()
    return r, fetch_grid(crs.LODS[1]['step'], *r)


def load_home():
    r = home_range()
    return r, fetch_grid(crs.LODS[3]['step'], *r)


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    t0 = time.time()
    if what == 'prague2':
        r, a = load_prague2()
    elif what == 'prague':
        r, a = load_prague()
    elif what == 'home':
        r, a = load_home()
    else:
        sys.exit(__doc__)
    secs = time.time() - t0
    print('hotovo', what, r, a.shape, 'NaN', int(np.isnan(a).sum()), 'min/max', float(np.nanmin(a)), float(np.nanmax(a)),
          'za %.0f s' % secs)
    os.makedirs(CACHE, exist_ok=True)
    json.dump({'what': what, 'range': r, 'seconds': secs}, open(os.path.join(CACHE, 'last_%s.json' % what), 'w'))
