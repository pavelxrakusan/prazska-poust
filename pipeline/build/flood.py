"""Záplavová území IPR Praha -> vektorové dlaždice beta2/data/flood/ (PVT1, dlaždice L1 1280 m).

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/flood.py

Vstup: .cache/beta2/ipr_zaplavy/*_praha.geojson (S-JTSK, fetch/ipr_zaplavy.py). Licence CC BY 4.0, atribuce
„data base © IPR Praha“.  Vrstvy (vykreslovací pořadí zezadu): q100, q50, q20, q5, zones, dvt, rozliv2013.
"""
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
import numpy as np  # noqa: E402

SRC = os.path.join(crs.ROOT, '.cache', 'beta2', 'ipr_zaplavy')
OUT = os.path.join(crs.ROOT, 'beta2', 'data', 'flood')
ATTRIB = 'data base © IPR Praha, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); zjednodušeno a rozděleno do dlaždic'
TOL = 1.5
KATEG = {1: 'Aktivní zóna', 2: 'Průtočná', 3: 'Neprůtočná', 4: 'Chráněná městem', 5: 'Chráněná individuálně'}

LAYER_DEFS = {
    'q100': (V.KIND_POLY, 0.1, [('q', 'u16')]),
    'q50': (V.KIND_POLY, 0.1, [('q', 'u16')]),
    'q20': (V.KIND_POLY, 0.1, [('q', 'u16')]),
    'q5': (V.KIND_POLY, 0.1, [('q', 'u16')]),
    'zones': (V.KIND_POLY, 0.1, [('kateg', 'u8')]),
    'dvt': (V.KIND_POLY, 0.1, [('kateg', 'u8'), ('cat', 'str')]),
    'rozliv2013': (V.KIND_POLY, 0.1, [('name', 'str')]),
}
ORDER = ['q100', 'q50', 'q20', 'q5', 'zones', 'dvt', 'rozliv2013']
FILES = {'q100': 'q100', 'q50': 'q50', 'q20': 'q20', 'q5': 'q5', 'zones': 'kategorie', 'dvt': 'drobne_toky',
         'rozliv2013': 'rozliv_2013'}


def polygons(geom):
    return [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']


def to_rings(poly):
    """GeoJSON polygon (E,N) -> [vnější, díry…] ve světových souřadnicích bez uzavíracího bodu (vnější = největší kruh)."""
    rs = []
    for r in poly:
        a = np.asarray(r, dtype=np.float64)
        x, z = crs.sjtsk_to_world(a[:, 0], a[:, 1])
        p = np.stack([x, z], axis=1)
        if np.array_equal(p[0], p[-1]):
            p = p[:-1]
        if len(p) >= 3:
            rs.append(p)
    if not rs:
        return None
    big = int(np.argmax([abs(V.ring_area(p)) for p in rs]))
    rs = [rs[big]] + [p for i, p in enumerate(rs) if i != big]
    return V.normalize_polygon(rs)


def build():
    t0 = time.time()
    ts = V.TileSet('flood', LAYER_DEFS, allowed=V.prague_tiles())
    counts = {}
    dropped = {n: [0, 0.0] for n in ORDER}
    for name in ORDER:
        g = json.load(open(os.path.join(SRC, FILES[name] + '_praha.geojson'), encoding='utf8'))
        n = 0
        feats = sorted(g['features'], key=lambda f: f['properties'].get('objectid', 0))
        for f in feats:
            p = f['properties']
            if name in ('q100', 'q50', 'q20', 'q5'):
                attrs = (int(p.get('q') or 0),)
            elif name == 'zones':
                attrs = (int(p.get('kateg') or 0),)
            elif name == 'dvt':
                attrs = (int(p.get('kateg') or 0), (p.get('kat_dvt') or None))
            else:
                attrs = (p.get('nazev'),)
            for poly in polygons(f['geometry']):
                rings = to_rings(poly)
                if rings is None:
                    continue
                a0 = V.ring_area(rings[0])
                out = []
                for i, r in enumerate(rings):
                    s = V.simplify_ring(r, TOL)
                    if s is None or abs(V.ring_area(s)) < (1.0 if i == 0 else 0.5):
                        if i == 0:
                            out = None
                            break
                        continue
                    out.append(s)
                if not out:
                    dropped[name][0] += 1
                    dropped[name][1] += a0
                    continue
                ts.add_polygon(name, V.normalize_polygon(out), attrs)
                n += 1
        counts[name] = (len(g['features']), n)
        print('  %s: %d prvků, %d polygonů, %d prvků v dlaždicích' % (name, len(g['features']), n,
                                                                       ts.stats[name]['features']), flush=True)
    tiles, total = ts.write(OUT, ORDER)
    secs = round(time.time() - t0, 1)
    layers = {}
    for n in ORDER:
        s = ts.stats[n]
        layers[n] = dict(kind='polygon', quant=LAYER_DEFS[n][1], columns=[list(c) for c in LAYER_DEFS[n][2]],
                         simplifyToleranceM=TOL, sourceFeatures=counts[n][0], sourcePolygons=counts[n][1], droppedTinyPolygons=dropped[n][0],
                         droppedTinyAreaM2=round(dropped[n][1], 1),
                         tileFeatures=s['features'], areaFullFeaturesBeforeM2=round(s['area_pre_full'], 1),
                         areaFullFeaturesAfterM2=round(s['area_post_full'], 1))
    man = dict(
        format='PVT1', version=1, dataset='flood', tileLod=V.TILE_LOD, tileSize=V.TILE,
        crs=dict(epsg=5514, E0=crs.E0, N0=crs.N0, world='world_x = E - E0, world_z = -(N - N0)'),
        file='L1/{tx}_{tz}.pvt (gzip, viz README.md)', license='CC BY 4.0', attribution=ATTRIB,
        source=dict(name='IPR Praha, záplavová území (ArcGIS FeatureServer, viz .cache/beta2/ipr_zaplavy/source.json)',
                    downloaded='2026-12-17', note='Q5-Q100 provozní mapy 2009 (průtoky 1770/2720/3440/~4020 m3/s pod soutokem), '
                    'rozliv 2013 = skutečný rozliv'),
        built=datetime.date.today().isoformat(),
        classes=dict(kateg=KATEG, q_unit='m3/s'),
        layers=layers,
        stats=dict(totalBytes=total, tileCount=len(tiles), buildSeconds=secs),
        tileFields=['tx', 'tz', 'bytes', 'sha256', 'features per layer'], tiles=tiles)
    V.write_json(os.path.join(OUT, 'manifest.json'), man)
    print('hotovo: %d dlaždic, %.2f MB, %.0f s' % (len(tiles), total / 1e6, secs))


if __name__ == '__main__':
    build()
