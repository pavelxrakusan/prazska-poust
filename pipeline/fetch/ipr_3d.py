"""IPR Praha „Budovy 3D“ (I3S SceneServer, meshpyramids, Draco) -> .cache/beta2/ipr3d/ jen pro výřezy dominant.

Služba: https://services5.arcgis.com/SBTXIEUGWbqzUecw/arcgis/rest/services/Budovy_3D_WSL1/SceneServer/layers/0
(I3S 1.9, EPSG:3857, uzly ve stránkách nodepages po 64, geometrie Draco: position, uv0, color, feature-index).
Licence: CC BY 4.0, atribuce „data base © IPR Praha“ (Hub katalog IPR, položka 7e6316e95cfe4f36ae06bbfb687bf34b).

Postup (slušně: pauza 1 s mezi dotazy, cache na disku, obecný User-Agent):
  1. všechny stránky uzlů (nodepages/<n>) -> nodepages/<n>.json
  2. listy stromu (nejvyšší úroveň detailu), jejichž obálka (OBB) protíná kruhy výřezů dominant
     (pipeline/build/landmarks_list.py)
  3. jejich geometrie Draco (nodes/<resource>/geometries/1) -> geom/<resource>.drc
     a atribut ID_BUD (attributes/f_1/0) -> attr/<resource>_f1.bin
  Totéž pro vrstvu „Mosty 3D“ (Budovy_3D_WSL2) do podsložky mosty/, jen pro dominanty s bridge=True.

  python pipeline/fetch/ipr_3d.py             # stáhne, co chybí
  python pipeline/fetch/ipr_3d.py --probe     # jen stránky uzlů a výpis, kolik by se stahovalo
Jen standardní knihovna (Mercator převádí vzorcem).
"""
import gzip
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import _net as N  # noqa: E402
from pipeline.build import landmarks_list as LL  # noqa: E402

BASE = 'https://services5.arcgis.com/SBTXIEUGWbqzUecw/arcgis/rest/services/'
# vrstva -> (URL, podsložka cache). „Mosty 3D“ (WSL2) jen pro dominanty s bridge=True.
LAYERS = {'budovy': (BASE + 'Budovy_3D_WSL1/SceneServer/layers/0', ''),
          'mosty': (BASE + 'Budovy_3D_WSL2/SceneServer/layers/0', 'mosty')}
NAME = 'ipr3d'
R_MERC = 6378137.0
LICENSE = {'license': 'CC BY 4.0', 'license_url': 'https://creativecommons.org/licenses/by/4.0/',
           'attribution': 'data base © IPR Praha',
           'catalog': 'https://opendata.geoportalpraha.cz/api/search/v1/collections/all/items/7e6316e95cfe4f36ae06bbfb687bf34b'}


def merc(lon, lat):
    x = math.radians(lon) * R_MERC
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * R_MERC
    return x, y


def unmerc(x, y):
    lon = math.degrees(x / R_MERC)
    lat = math.degrees(2 * math.atan(math.exp(y / R_MERC)) - math.pi / 2)
    return lon, lat


def _body(b):
    return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b


def cached(path, url, binary=False):
    if os.path.exists(path):
        with open(path, 'rb') as f:
            return f.read()
    b = _body(N.http(url))
    if not binary and b[:1] == b'{' and b'"error"' in b[:200]:
        raise RuntimeError('služba vrátila chybu: %s' % b[:300])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.tmp', 'wb') as f:
        f.write(b)
    os.replace(path + '.tmp', path)
    return b


def nodepages(d, LAYER):
    """Všechny uzly stromu (seznam dictů podle indexu)."""
    meta = json.loads(cached(os.path.join(d, 'layer0.json'), LAYER + '?f=json'))
    per = meta['nodePages']['nodesPerPage']
    nodes = []
    k = 0
    while True:
        p = os.path.join(d, 'nodepages', '%d.json' % k)
        try:
            page = json.loads(cached(p, LAYER + '/nodepages/%d' % k))
        except Exception as ex:  # noqa: BLE001  (konec stromu = 404 / chyba)
            if 'HTTP Error 404' in str(ex) or 'služba vrátila chybu' in str(ex):
                break
            raise
        nodes.extend(page['nodes'])
        if len(page['nodes']) < per:
            break
        k += 1
        if k % 20 == 0:
            N.log('  stránek uzlů: %d (%d uzlů)' % (k, len(nodes)))
    return meta, nodes


def obb_xy_radius(n):
    """Střed (x, y) a poloměr obálky uzlu v rovině 3857 (horní odhad: délka poloviční úhlopříčky)."""
    c = n['obb']['center']
    h = n['obb']['halfSize']
    return c[0], c[1], math.sqrt(h[0] ** 2 + h[1] ** 2 + h[2] ** 2)


def lm_circles_merc(bridges_only=False):
    out = []
    for d in LL.LANDMARKS:
        if bridges_only and not d.get('bridge'):
            continue
        for lo, la, r in LL.circles(d):
            x, y = merc(lo, la)
            out.append((d['id'], x, y, r / math.cos(math.radians(la))))   # metry -> jednotky Mercatoru
    return out


def select_leaves(nodes, bridges_only=False):
    """Listy s geometrií, jejichž obálka protíná některý kruh dominanty. Vrací {resource: [id dominant]}."""
    circ = lm_circles_merc(bridges_only)
    sel = {}
    for n in nodes:
        if n.get('children') or 'mesh' not in n:
            continue
        x, y, rr = obb_xy_radius(n)
        for lid, cx, cy, cr in circ:
            if math.hypot(x - cx, y - cy) <= rr + cr:
                sel.setdefault(n['mesh']['geometry']['resource'], set()).add(lid)
    return {k: sorted(v) for k, v in sel.items()}


def fetch_layer(key, probe):
    LAYER, sub = LAYERS[key]
    d = os.path.join(N.layer_dir(NAME), sub) if sub else N.layer_dir(NAME)
    os.makedirs(d, exist_ok=True)
    t0 = time.time()
    meta, nodes = nodepages(d, LAYER)
    leaves = [n for n in nodes if not n.get('children') and 'mesh' in n]
    N.log('I3S %s: %d uzlů, %d listů s geometrií, verze %s, CRS %s' % (
        key, len(nodes), len(leaves), meta['store']['version'], meta['spatialReference'].get('latestWkid')))
    sel = select_leaves(nodes, bridges_only=(key == 'mosty'))
    N.log('listů v kruzích dominant: %d' % len(sel))
    if probe:
        for res, ids in sorted(sel.items()):
            print(' ', res, ids)
        return None
    for k, res in enumerate(sorted(sel)):
        cached(os.path.join(d, 'geom', '%d.drc' % res), LAYER + '/nodes/%d/geometries/1' % res, binary=True)
        cached(os.path.join(d, 'attr', '%d_f1.bin' % res), LAYER + '/nodes/%d/attributes/f_1/0' % res, binary=True)
        if (k + 1) % 10 == 0:
            N.log('  geometrie %d/%d' % (k + 1, len(sel)))
    gd = os.path.join(d, 'geom')
    tot = sum(os.path.getsize(os.path.join(gd, f)) for f in os.listdir(gd)) if os.path.isdir(gd) else 0
    N.write_json(os.path.join(d, 'selection.json'), {str(k): v for k, v in sel.items()})
    N.log('hotovo %s: %d listů, geometrie %.1f MB, %.0f s' % (key, len(sel), tot / 1e6, time.time() - t0))
    return {'service': LAYER, 'i3s_version': meta['store']['version'], 'profile': meta['store']['profile'],
            'nodes': len(nodes), 'leaves': len(leaves), 'selected_leaves': len(sel), 'geometry_bytes': tot}


def main():
    probe = '--probe' in sys.argv
    info = dict(LICENSE)
    info['crs'] = 'EPSG:3857 (x, y), z = výška v m'
    for key in LAYERS:
        r = fetch_layer(key, probe)
        if r:
            info[key] = r
    if not probe:
        N.write_source(NAME, info)


if __name__ == '__main__':
    main()
