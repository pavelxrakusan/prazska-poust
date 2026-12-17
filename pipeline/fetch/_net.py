"""Společné pomůcky stahovacích skriptů vektorových vrstev beta2 (jen standardní knihovna).

- slušné HTTP: pauza mezi dotazy, retry s back-off, obecný User-Agent, GET i POST
- ArcGIS REST: metadata, stránkování přes objectIds po dávkách, cache dávek na disku
- source.json: zdroj, datum stažení, licence, počty
- rozsah: --bbox home|praha (v S-JTSK EPSG:5514, E/N)

Všechno v EPSG:5514 (u ArcGIS REST outSR=5514), pořadí souřadnic (východ, sever).
Cesty: .cache/beta2/<vrstva>/ (mimo git).
"""
import argparse
import gzip
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE_ROOT = os.path.join(ROOT, '.cache', 'beta2')
UA = 'Mozilla/5.0 (compatible; generic-map-data-client)'
PAUSE = 1.0          # s mezi dotazy na jednu službu
TIMEOUT = 300

# Domácí výřez 8 x 8 km kolem herního počátku (stejně jako dmr5g/crs): E0 -744000, N0 -1054000, polovina 4000 m
HOME_BBOX = (-748000.0, -1058000.0, -740000.0, -1050000.0)   # emin, nmin, emax, nmax

_last = [0.0]


def layer_dir(name):
    d = os.path.join(CACHE_ROOT, name)
    os.makedirs(d, exist_ok=True)
    return d


def http(url, data=None, headers=None, tries=6, pause=PAUSE, timeout=TIMEOUT):
    """GET (data=None) nebo POST (data = dict nebo bytes). Vrací bytes. Retry s back-off 4, 8, 16 … s."""
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode('utf8')
    h = {'User-Agent': UA}
    if headers:
        h.update(headers)
    last = None
    for k in range(tries):
        dt = time.time() - _last[0]
        if dt < pause:
            time.sleep(pause - dt)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
            _last[0] = time.time()
            return body
        except urllib.error.HTTPError as ex:
            last = ex
            if ex.code in (400, 401, 403, 404):
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as ex:
            last = ex
        wait = 4 * (2 ** k)
        print('  chyba (%s), pokus %d/%d, čekám %d s' % (last, k + 1, tries, wait), flush=True)
        time.sleep(wait)
    raise RuntimeError('stažení selhalo: %s (%s)' % (url[:200], last))


def get_json(url, params=None, post=False, **kw):
    """ArcGIS REST dotaz s f=json (nebo vlastním f). Chybu v těle ({"error":…}) bere jako výjimku."""
    p = dict(params or {})
    p.setdefault('f', 'json')
    if post:
        body = http(url, data=p, **kw)
    else:
        body = http(url + '?' + urllib.parse.urlencode(p), **kw)
    d = json.loads(body.decode('utf8'))
    if isinstance(d, dict) and 'error' in d:
        raise RuntimeError('služba vrátila chybu: %s' % json.dumps(d['error'], ensure_ascii=False)[:400])
    return d


def write_json(path, obj):
    with open(path, 'w', encoding='utf8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def write_source(layer, info):
    """Zapíše .cache/beta2/<vrstva>/source.json (sloučí s existujícím, pole 'date' = datum stažení)."""
    p = os.path.join(layer_dir(layer), 'source.json')
    cur = {}
    if os.path.exists(p):
        with open(p, encoding='utf8') as f:
            cur = json.load(f)
    cur.update(info)
    cur['downloaded'] = time.strftime('%Y-%m-%d')
    write_json(p, cur)
    return cur


def write_run(layer, key, info):
    """source.json -> runs[key] = info (výsledky pro home/praha vedle sebe)."""
    p = os.path.join(layer_dir(layer), 'source.json')
    cur = {}
    if os.path.exists(p):
        with open(p, encoding='utf8') as f:
            cur = json.load(f)
    cur.setdefault('runs', {})[key] = info
    cur['downloaded'] = time.strftime('%Y-%m-%d')
    write_json(p, cur)
    return cur


def file_info(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return {'file': os.path.basename(path), 'bytes': os.path.getsize(path), 'sha256': h.hexdigest()}


def parse_args(desc):
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument('--bbox', choices=['home', 'praha'], default='home',
                    help='home = 8 x 8 km kolem herního počátku (výchozí), praha = správní území + 500 m')
    ap.add_argument('--force', action='store_true', help='ignorovat cache a stáhnout znovu')
    ap.add_argument('--probe', action='store_true', help='jen metadata a počty, nestahovat data')
    return ap.parse_args()


# ---------------------------------------------------------------- rozsah

def mc_path():
    return os.path.join(CACHE_ROOT, 'ipr_mc', 'mestske_casti.geojson')


def praha_polys():
    """Polygony MČ jako seznam okruhů [[vnější, díra, …], …] (S-JTSK), nebo None."""
    p = mc_path()
    if not os.path.exists(p):
        return None
    with open(p, encoding='utf8') as f:
        gj = json.load(f)
    out = []
    for ft in gj['features']:
        g = ft['geometry']
        out.extend(g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']])
    return out


def praha_rings():
    """Všechny okruhy MČ (jen pro obálku bbox)."""
    polys = praha_polys()
    return None if polys is None else [r for poly in polys for r in poly]


def _pip(x, y, ring):
    c = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


class PrahaMask:
    """Maska "uvnitř správního území Prahy + buffer" jako raster 250 m (ray casting po okruzích s předfiltrem
    bbox, potom dilatace o buffer). inside(e, n) -> bool."""
    CELL = 250.0

    def __init__(self, buffer_m=500.0):
        polys = praha_polys()
        if polys is None:
            raise RuntimeError('chybí ipr_mc (spusť nejdřív ipr_mc.py)')
        allr = [r for poly in polys for r in poly]
        bb = bbox_of_rings(allr)
        c = self.CELL
        self.x0 = math.floor(bb[0] / c) * c - 2 * c * math.ceil(buffer_m / c)
        self.y0 = math.floor(bb[1] / c) * c - 2 * c * math.ceil(buffer_m / c)
        self.nx = int((bb[2] - self.x0) / c) + 2 * math.ceil(buffer_m / c) + 3
        self.ny = int((bb[3] - self.y0) / c) + 2 * math.ceil(buffer_m / c) + 3
        pre = []
        for poly in polys:
            ob = bbox_of_rings([poly[0]])
            pre.append((ob, poly))
        raw = [[False] * self.nx for _ in range(self.ny)]
        for j in range(self.ny):
            y = self.y0 + (j + 0.5) * c
            for i in range(self.nx):
                x = self.x0 + (i + 0.5) * c
                for ob, poly in pre:
                    if ob[0] <= x <= ob[2] and ob[1] <= y <= ob[3] and _pip(x, y, poly[0]):
                        if not any(_pip(x, y, h) for h in poly[1:]):
                            raw[j][i] = True
                            break
        k = int(math.ceil(buffer_m / c))
        self.m = [[False] * self.nx for _ in range(self.ny)]
        for j in range(self.ny):
            for i in range(self.nx):
                if raw[j][i]:
                    for jj in range(max(0, j - k), min(self.ny, j + k + 1)):
                        row = self.m[jj]
                        for ii in range(max(0, i - k), min(self.nx, i + k + 1)):
                            row[ii] = True
        self.bbox = (self.x0, self.y0, self.x0 + self.nx * c, self.y0 + self.ny * c)

    def inside(self, e, n):
        i = int((e - self.x0) // self.CELL)
        j = int((n - self.y0) // self.CELL)
        return 0 <= i < self.nx and 0 <= j < self.ny and self.m[j][i]

    def cell_hit(self, b):
        """Protíná obdélník b maska?"""
        c = self.CELL
        i0 = max(0, int((b[0] - self.x0) // c))
        i1 = min(self.nx - 1, int((b[2] - self.x0) // c))
        j0 = max(0, int((b[1] - self.y0) // c))
        j1 = min(self.ny - 1, int((b[3] - self.y0) // c))
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                if self.m[j][i]:
                    return True
        return False


def bbox_of_rings(rings):
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    return (min(xs), min(ys), max(xs), max(ys))


def scope(which, margin=500.0):
    """Vrací (bbox, mask|None). home: HOME_BBOX, bez masky. praha: PrahaMask (MČ + margin) a její obálka;
    bez ipr_mc spadne na hrubou obálku Prahy z crs (bez masky)."""
    if which == 'home':
        return HOME_BBOX, None
    if praha_polys() is None:
        print('POZOR: chybí ipr_mc, beru hrubou obálku Prahy (spusť nejdřív ipr_mc.py)', flush=True)
        sys.path.insert(0, ROOT)
        from pipeline.common import crs
        lo0, la0, lo1, la1 = crs.PRAGUE_BBOX
        e0, n0 = crs.lonlat_to_sjtsk(lo0, la0)
        e1, n1 = crs.lonlat_to_sjtsk(lo1, la1)
        return (min(e0, e1) - margin, min(n0, n1) - margin, max(e0, e1) + margin, max(n0, n1) + margin), None
    m = PrahaMask(margin)
    return m.bbox, m


def esri_polygon(rings, sr=5514):
    return json.dumps({'rings': rings, 'spatialReference': {'wkid': sr}})


def envelope(b, sr=5514):
    return '%.2f,%.2f,%.2f,%.2f' % b


def in_bbox_cells(b, cell):
    """Rozdělí bbox na buňky cell x cell m: [(e0,n0,e1,n1), …]."""
    out = []
    ny = int(math.ceil((b[3] - b[1]) / cell))
    nx = int(math.ceil((b[2] - b[0]) / cell))
    for j in range(ny):
        for i in range(nx):
            out.append((b[0] + i * cell, b[1] + j * cell,
                        min(b[0] + (i + 1) * cell, b[2]), min(b[1] + (j + 1) * cell, b[3])))
    return out


# ---------------------------------------------------------------- ArcGIS REST

def layer_meta(layer_url):
    return get_json(layer_url)


def query_ids(layer_url, geom_params, where='1=1'):
    p = {'where': where, 'returnIdsOnly': 'true', 'inSR': '5514'}
    p.update(geom_params)
    d = get_json(layer_url + '/query', p, post=True)
    return d.get('objectIds') or []


def query_count(layer_url, geom_params, where='1=1'):
    p = {'where': where, 'returnCountOnly': 'true', 'inSR': '5514'}
    p.update(geom_params)
    return get_json(layer_url + '/query', p, post=True).get('count')


def geom_params(b):
    """Prostorový filtr: obdélník (S-JTSK)."""
    return {'geometry': envelope(b), 'geometryType': 'esriGeometryEnvelope',
            'spatialRel': 'esriSpatialRelIntersects'}


def ids_by_cells(layer_url, b, mask=None, cell=2000.0):
    """objectIds ve výřezu b; u masky po buňkách cell x cell m (jen buňky protínající masku), s deduplikací.
    Dotaz na celou Prahu naráz ArcGIS u složitého polygonu odmítá, proto buňky + filtr na klientu."""
    if mask is None:
        return query_ids(layer_url, geom_params(b))
    ids = set()
    cells = [c for c in in_bbox_cells(b, cell) if mask.cell_hit(c)]
    for k, c in enumerate(cells):
        got = query_ids(layer_url, geom_params(c))
        ids.update(got)
        print('  buňka %d/%d: %d id (celkem %d)' % (k + 1, len(cells), len(got), len(ids)), flush=True)
    return sorted(ids)


def fetch_batches(layer_url, ids, out_dir, batch=2000, out_fields='*', fmt='geojson', extra=None,
                  force=False, id_field='objectid', tag='b'):
    """Stáhne prvky podle objectIds po dávkách (POST), každou dávku uloží jako out_dir/<tag><n>.json.gz.
    Hotové dávky přeskočí (cache). Vrací seznam cest."""
    os.makedirs(out_dir, exist_ok=True)
    ids = sorted(ids)
    paths = []
    nb = int(math.ceil(len(ids) / batch))
    t0 = time.time()
    for k in range(nb):
        chunk = ids[k * batch:(k + 1) * batch]
        p = os.path.join(out_dir, '%s%05d_%d_%d.json.gz' % (tag, k, chunk[0], chunk[-1]))
        paths.append(p)
        if os.path.exists(p) and not force:
            continue
        params = {'objectIds': ','.join(str(i) for i in chunk), 'outFields': out_fields,
                  'outSR': '5514', 'returnGeometry': 'true', 'f': fmt}
        if extra:
            params.update(extra)
        body = http(layer_url + '/query', data=params)
        d = json.loads(body.decode('utf8'))
        if 'error' in d:
            raise RuntimeError('chyba dávky %d: %s' % (k, json.dumps(d['error'], ensure_ascii=False)[:300]))
        n = len(d.get('features', []))
        if n != len(chunk):
            print('  POZOR dávka %d: čekáno %d prvků, vráceno %d (exceededTransferLimit=%s)' % (
                k, len(chunk), n, d.get('exceededTransferLimit')), flush=True)
        with gzip.open(p + '.tmp', 'wt', encoding='utf8', compresslevel=6) as f:
            json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(p + '.tmp', p)
        el = time.time() - t0
        print('  dávka %d/%d (%d prvků), %.0f s' % (k + 1, nb, n, el), flush=True)
    return paths


def round_coords(c, nd=2):
    if not c:
        return c
    if isinstance(c[0], (int, float)):
        return [round(c[0], nd), round(c[1], nd)] + [round(v, nd) for v in c[2:]]
    return [round_coords(x, nd) for x in c]


def rep_point(g):
    """Reprezentativní bod geometrie GeoJSON (první vrchol) pro filtr maskou."""
    c = g.get('coordinates')
    while isinstance(c[0], list):
        c = c[0]
    return c[0], c[1]


def merge_geojsonl(paths, out_path, seen_key=None, nd=2, keep=None):
    """Spojí dávky GeoJSON do jednoho souboru GeoJSON Lines (1 Feature na řádek), gzip.
    Duplicitní id (seen_key = jméno vlastnosti) vynechá, keep(e, n) filtruje podle prvního vrcholu. Souřadnice zaokrouhlí na nd míst.
    Vrací (počet, statistika vlastností {pole: vyplněno})."""
    seen = set()
    n = 0
    filled = {}
    with gzip.open(out_path + '.tmp', 'wt', encoding='utf8', compresslevel=6) as out:
        for p in paths:
            with gzip.open(p, 'rt', encoding='utf8') as f:
                d = json.load(f)
            for ft in d.get('features', []):
                pr = ft.get('properties') or {}
                if seen_key:
                    k = pr.get(seen_key)
                    if k in seen:
                        continue
                    seen.add(k)
                g = ft.get('geometry')
                if keep is not None and g:
                    pe, pn = rep_point(g)
                    if not keep(pe, pn):
                        continue
                if g and g.get('coordinates') is not None:
                    g['coordinates'] = round_coords(g['coordinates'], nd)
                ft.pop('id', None)
                for kk, vv in pr.items():
                    if vv is not None and vv != '':
                        filled[kk] = filled.get(kk, 0) + 1
                out.write(json.dumps(ft, ensure_ascii=False, separators=(',', ':')) + '\n')
                n += 1
    os.replace(out_path + '.tmp', out_path)
    return n, filled


def log(*a):
    print(*a, flush=True)


def fetch_layer_geojson(layer_url, out_path, b=None, tag='r', batch=2000, force=False, nd=2):
    """Celá vrstva (nebo prvky protínající obdélník b) -> jeden GeoJSON (S-JTSK). Vrací (počet, vyplněnost polí).
    Dávky po objectIds v out_path + '.raw/', cache."""
    gp = geom_params(b) if b else {}
    ids = query_ids(layer_url, gp)
    n, filled, empty = 0, {}, 0
    if not ids:
        feats = []
    else:
        paths = fetch_batches(layer_url, ids, out_path + '.raw', batch=batch, tag=tag, force=force)
        feats = []
        seen = set()
        for p in paths:
            with gzip.open(p, 'rt', encoding='utf8') as f:
                d = json.load(f)
            for ft in d.get('features', []):
                ft.pop('id', None)
                pr = ft.get('properties') or {}
                oid = pr.get('objectid')
                if oid in seen:
                    continue
                seen.add(oid)
                g = ft.get('geometry')
                if not g or not g.get('coordinates'):
                    empty += 1
                    continue
                g['coordinates'] = round_coords(g['coordinates'], nd)
                for k, v in pr.items():
                    if v is not None and v != '':
                        filled[k] = filled.get(k, 0) + 1
                feats.append(ft)
    gj = {'type': 'FeatureCollection', 'crs': {'type': 'name', 'properties': {'name': 'EPSG:5514'}},
          'features': feats}
    with open(out_path, 'w', encoding='utf8') as f:
        json.dump(gj, f, ensure_ascii=False, separators=(',', ':'))
    if empty:
        print('  vynecháno %d prvků bez geometrie' % empty, flush=True)
    return len(feats), filled
