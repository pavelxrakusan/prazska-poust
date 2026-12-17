"""Stromy beta2: IPR vegetační body (CC BY 4.0) + OSM natural=tree / tree_row (ODbL), dvě oddělené sady dlaždic.

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/trees.py

Vstup: .cache/beta2/ipr_stromy/prvky_praha.geojsonl.gz, .cache/beta2/osm_extract/trees.pkl (z pipeline/build/osm.py).
Výstup: beta2/data/trees/ipr/L1/*.pvt (vrstva trees), beta2/data/trees/osm/L1/*.pvt (trees, tree_rows) + manifest.json.
Sloučení duplicit: OSM strom do 2 m od IPR bodu (strom/keř) se zahazuje (IPR má přednost), OSM stromy mezi sebou do 2 m
také (zůstane první), IPR body téhož druhu do 0,3 m od sebe (zdvojené záznamy) také.
"""
import datetime
import gzip
import json
import os
import pickle
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

CACHE = os.path.join(crs.ROOT, '.cache', 'beta2')
IPR = os.path.join(CACHE, 'ipr_stromy', 'prvky_praha.geojsonl.gz')
OSMX = os.path.join(CACHE, 'osm_extract', 'trees.pkl')
OUT = os.path.join(crs.ROOT, 'beta2', 'data', 'trees')

ATTRIB_IPR = 'data base © IPR Praha, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); vegetační prvky – body, upraveno'
ATTRIB_OSM = '© přispěvatelé OpenStreetMap, ODbL 1.0 (https://www.openstreetmap.org/copyright); upraveno'

KIND = {71: 1, 51: 2, 21: 3, 101: 4}                 # strom, keř, zeleň v nádobách, popínavá dřevina
KIND_NAMES = {0: 'jiné', 1: 'strom', 2: 'keř', 3: 'zeleň v nádobách', 4: 'popínavá dřevina'}
LEAF_IPR = {1: 'jehličnatý', 2: 'listnatý', 3: 'ovocný', 4: 'smíšený', 5: 'vřesovištní', 0: 'neurčeno'}
LEAF_OSM = {0: 'neurčeno', 1: 'listnatý (broadleaved)', 2: 'jehličnatý (needleleaved)', 3: 'smíšený'}
DEDUP_OSM_M = 2.0
DEDUP_IPR_M = 0.3

DEFS_IPR = {'trees': (V.KIND_POINT, 0.1, [('kind', 'u8'), ('leaf', 'u8'), ('row', 'u8')])}
DEFS_OSM = {'trees': (V.KIND_POINT, 0.1, [('leaf', 'u8'), ('h', 'u8')]),
            'tree_rows': (V.KIND_LINE, 0.1, [('leaf', 'u8'), ('id', 'f64')])}


def load_ipr():
    xy, kind, leaf, row, upd = [], [], [], [], []
    with gzip.open(IPR, 'rt') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            ft = json.loads(line)
            p = ft['properties']
            k = KIND.get(p.get('kod_vp'), 0)
            lf = int(p.get('kod_drevin') or 0)
            rw = 1 if p.get('id_strom') else 0
            for pt in ft['geometry']['coordinates']:
                xy.append((pt[0], pt[1]))
                kind.append(k)
                leaf.append(lf)
                row.append(rw)
                upd.append(int(p.get('aktualizace') or 0))
    a = np.array(xy, dtype=np.float64)
    x, z = crs.sjtsk_to_world(a[:, 0], a[:, 1])
    return (np.stack([x, z], axis=1), np.array(kind, np.uint8), np.array(leaf, np.uint8), np.array(row, np.uint8),
            np.array(upd, np.int64))


def build():
    t0 = time.time()
    xy, kind, leaf, row, upd = load_ipr()
    n_ipr_src = len(xy)
    # při zdvojení zůstane záznam s vyplněnou kategorií dřevin a novější aktualizací (menší index = přednost)
    pri = np.lexsort((-upd, (leaf == 0)))
    xy, kind, leaf, row = xy[pri], kind[pri], leaf[pri], row[pri]
    # zdvojené IPR záznamy (stejný druh do 0,3 m)
    tree = cKDTree(xy)
    pairs = tree.query_pairs(DEDUP_IPR_M, output_type='ndarray')
    drop = np.zeros(len(xy), bool)
    if len(pairs):
        same = kind[pairs[:, 0]] == kind[pairs[:, 1]]
        drop[pairs[same][:, 1]] = True
    keep = ~drop
    xy, kind, leaf, row = xy[keep], kind[keep], leaf[keep], row[keep]
    print('  IPR: %d bodů, %d zdvojených zahozeno' % (n_ipr_src, int(drop.sum())), flush=True)

    allowed = V.prague_tiles()
    ts_i = V.TileSet('trees_ipr', DEFS_IPR, allowed=allowed)
    order = np.lexsort((xy[:, 0], xy[:, 1]))   # stabilní pořadí
    ts_i.add_points('trees', xy[order], [kind[order], leaf[order], row[order]])
    tiles_i, tot_i = ts_i.write(os.path.join(OUT, 'ipr'), ['trees'])
    print('  IPR dlaždice: %d, %.2f MB' % (len(tiles_i), tot_i / 1e6), flush=True)

    # OSM
    with open(OSMX, 'rb') as f:
        ox = pickle.load(f)
    oxy = ox['xy']
    n_osm_src = len(oxy)
    itree = cKDTree(xy[(kind == 1) | (kind == 2)])
    d, _i = itree.query(oxy, distance_upper_bound=DEDUP_OSM_M)
    dup_ipr = np.isfinite(d)
    ok = np.nonzero(~dup_ipr)[0]
    otree = cKDTree(oxy[ok])
    pr = otree.query_pairs(DEDUP_OSM_M, output_type='ndarray')
    drop2 = np.zeros(len(ok), bool)
    if len(pr):
        drop2[np.maximum(pr[:, 0], pr[:, 1])] = True
    ok = ok[~drop2]
    print('  OSM: %d stromů, %d zahozeno (IPR do %.0f m), %d zahozeno (OSM mezi sebou), zbývá %d'
          % (n_osm_src, int(dup_ipr.sum()), DEDUP_OSM_M, int(drop2.sum()), len(ok)), flush=True)
    ts_o = V.TileSet('trees_osm', DEFS_OSM, allowed=allowed)
    ts_o.add_points('trees', oxy[ok], [ox['leaf'][ok].astype(np.uint8), ox['h'][ok].astype(np.uint8)])
    for p, (lf, oid) in ox['rows']:
        ts_o.add_line('tree_rows', [V.simplify_line(p, 0.5)], (int(lf), float(oid)))
    tiles_o, tot_o = ts_o.write(os.path.join(OUT, 'osm'), ['trees', 'tree_rows'])
    print('  OSM dlaždice: %d, %.2f MB' % (len(tiles_o), tot_o / 1e6), flush=True)

    secs = round(time.time() - t0, 1)
    man = dict(
        format='PVT1', version=1, tileLod=V.TILE_LOD, tileSize=V.TILE,
        crs=dict(epsg=5514, E0=crs.E0, N0=crs.N0, world='world_x = E - E0, world_z = -(N - N0)'),
        file='{set}/L1/{tx}_{tz}.pvt (gzip, viz README.md)', built=datetime.date.today().isoformat(),
        note='Dvě sady s různou licencí, drží se v samostatných souborech a dlaždicích (konzervativně kvůli ODbL).',
        sets=dict(
            ipr=dict(dataset='trees_ipr', dir='ipr', license='CC BY 4.0', attribution=ATTRIB_IPR,
                     source='IPR Praha, OPK_CUR_OPK_SMZ_VP_B (stažení 2026-12-17)',
                     layers=dict(trees=dict(kind='point', quant=0.1, columns=[list(c) for c in DEFS_IPR['trees'][2]],
                                            sourceFeatures=n_ipr_src, duplicatesDropped=int(drop.sum()),
                                            tileFeatures=ts_i.stats['trees']['features'])),
                     classes=dict(kind=KIND_NAMES, leaf=LEAF_IPR, row={0: 'ne', 1: 'uliční stromořadí (id_strom vyplněno)'}),
                     stats=dict(totalBytes=tot_i, tileCount=len(tiles_i)),
                     tileFields=['tx', 'tz', 'bytes', 'sha256', 'features per layer'], tiles=tiles_i),
            osm=dict(dataset='trees_osm', dir='osm', license='ODbL 1.0', attribution=ATTRIB_OSM,
                     source='BBBike Praha, Prag.osm.pbf (stažení 2026-12-17)',
                     layers=dict(
                         trees=dict(kind='point', quant=0.1, columns=[list(c) for c in DEFS_OSM['trees'][2]],
                                    sourceFeatures=n_osm_src, droppedAsIprDuplicate=int(dup_ipr.sum()),
                                    droppedOsmDuplicate=int(drop2.sum()), tileFeatures=ts_o.stats['trees']['features']),
                         tree_rows=dict(kind='line', quant=0.1, columns=[list(c) for c in DEFS_OSM['tree_rows'][2]],
                                        sourceFeatures=ts_o.stats['tree_rows']['source'],
                                        tileFeatures=ts_o.stats['tree_rows']['features'],
                                        lengthFullFeaturesBeforeM=round(ts_o.stats['tree_rows']['length_pre_full'], 2),
                                        lengthFullFeaturesAfterM=round(ts_o.stats['tree_rows']['length_post_full'], 2))),
                     classes=dict(leaf=LEAF_OSM, h='výška v m z tagu height (0 = neuvedeno)'),
                     stats=dict(totalBytes=tot_o, tileCount=len(tiles_o)),
                     tileFields=['tx', 'tz', 'bytes', 'sha256', 'features per layer'], tiles=tiles_o)),
        stats=dict(buildSeconds=secs, dedupOsmToIprM=DEDUP_OSM_M, dedupIprM=DEDUP_IPR_M))
    V.write_json(os.path.join(OUT, 'manifest.json'), man)
    print('hotovo za %.0f s' % secs)


if __name__ == '__main__':
    build()
