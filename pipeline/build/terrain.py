"""Sestavení dlaždic terénu do beta2/data/terrain/ z .cache/beta2/dmr5g/ (po `fetch/dmr5g.py prague` a `home`).

  python pipeline/build/terrain.py            # vše (L1, L0, L3) + manifest
  python pipeline/build/terrain.py --verify   # jen zkontroluje hotové soubory proti manifestu (sha256)
"""
import datetime
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs, tilefmt  # noqa: E402
from pipeline.fetch import dmr5g  # noqa: E402
import numpy as np  # noqa: E402

OUT = os.path.join(crs.ROOT, 'beta2', 'data', 'terrain')
ATTRIB = ('Digitální model reliéfu ČR 5. generace (DMR 5G), © ČÚZK, 2026, CC BY 4.0 '
          '(https://creativecommons.org/licenses/by/4.0/); převzorkováno a kvantizováno')
SOURCE = dmr5g.SERVICE


def tent_downsample2(a):
    """Vrcholová mřížka 2x řidší: separabilní filtr [1,2,1]/4 a výběr každého 2. vzorku. Vzorek 2i = vážený průměr 3 x 3."""
    p = np.pad(a, 1, mode='edge').astype(np.float64)
    f = (p[:, :-2] + 2 * p[:, 1:-1] + p[:, 2:]) / 4
    f = (f[:-2, :] + 2 * f[1:-1, :] + f[2:, :]) / 4
    return f


def cut_tile(grid, grid_i0, grid_j0, lod, tx, tz):
    """Vyřízne dlaždici (cells+1)^2 z mřížky se vzorky na indexech (grid_i0, grid_j0)."""
    d = crs.LODS[lod]
    step, cells = d['step'], d['cells']
    i0 = int(round(tx * crs.tile_size(lod) / step)) - grid_i0
    j0 = int(round(tz * crs.tile_size(lod) / step)) - grid_j0
    sub = grid[j0:j0 + cells + 1, i0:i0 + cells + 1]
    assert sub.shape == (cells + 1, cells + 1), (lod, tx, tz, sub.shape, i0, j0, grid.shape)
    return sub


def write_tile(lod, tx, tz, h, stats):
    d = crs.LODS[lod]
    vq = tilefmt.quantize(h, crs.HEIGHT_OFFSET, crs.HEIGHT_QUANT)
    x0, z0 = crs.tile_origin(lod, tx, tz)
    blob = tilefmt.encode_tile(vq, lod, tx, tz, d['step'], x0, z0, crs.HEIGHT_OFFSET, crs.HEIGHT_QUANT)
    rel = crs.tile_name(lod, tx, tz)
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(blob)
    valid = vq[vq != crs.NODATA_Q]
    stats.append([tx, tz, len(blob), int(valid.min()), int(valid.max()), hashlib.sha256(blob).hexdigest()])
    return len(blob)


def build():
    t0 = time.time()
    (pi0, pi1, pj0, pj1), g1 = dmr5g.load_prague()
    (hi0, hi1, hj0, hj1), g3 = dmr5g.load_home()
    nan1, nan3 = int(np.isnan(g1).sum()), int(np.isnan(g3).sum())
    print('NoData: L1 %d, L3 %d' % (nan1, nan3))
    if nan1 or nan3:
        raise SystemExit('NoData v zdrojových datech, nejdřív rozhodnout, jak je vyplnit')
    levels = {}
    # L1: 10 m
    st = []
    for tx, tz in crs.tiles_intersecting_prague(1):
        write_tile(1, tx, tz, cut_tile(g1, pi0, pj0, 1, tx, tz), st)
    levels[1] = st
    # L0: 20 m z L1 (filtr [1,2,1], vrcholová mřížka 20 m leží na každém 2. vzorku L1)
    # g1 má index 0 na i=pi0; vzorky L0 jsou na sudých i (násobky 20 m), tedy filtrujeme celou mřížku a bereme sudé indexy
    f1 = tent_downsample2(g1)
    st = []
    for tx, tz in crs.tiles_intersecting_prague(0):
        d0 = crs.LODS[0]
        T = crs.tile_size(0)
        i0 = int(round(tx * T / 10.0)) - pi0      # index prvního vzorku L0 v mřížce L1
        j0 = int(round(tz * T / 10.0)) - pj0
        sub = f1[j0:j0 + 2 * d0['cells'] + 1:2, i0:i0 + 2 * d0['cells'] + 1:2]
        assert sub.shape == (d0['cells'] + 1,) * 2, sub.shape
        write_tile(0, tx, tz, sub, st)
    levels[0] = st
    # L3: 2 m, domácí výřez
    st = []
    for tx, tz in crs.home_tiles():
        write_tile(3, tx, tz, cut_tile(g3, hi0, hj0, 3, tx, tz), st)
    levels[3] = st
    secs = time.time() - t0
    write_manifest(levels, secs, g1, g3)
    return levels


def write_manifest(levels, secs, g1, g3):
    out_levels = {}
    total = 0
    for lod, st in sorted(levels.items()):
        d = crs.LODS[lod]
        b = sum(s[2] for s in st)
        total += b
        out_levels['L%d' % lod] = {
            'lod': lod, 'step': d['step'], 'cells': d['cells'], 'samples': d['cells'] + 1, 'tileSize': crs.tile_size(lod),
            'tileCount': len(st), 'bytes': b, 'maxTileBytes': max(s[2] for s in st),
            'heightRange': [crs.HEIGHT_OFFSET + min(s[3] for s in st) * crs.HEIGHT_QUANT,
                            crs.HEIGHT_OFFSET + max(s[4] for s in st) * crs.HEIGHT_QUANT],
            'tileFields': ['tx', 'tz', 'bytes', 'minQ', 'maxQ', 'sha256'],
            'tiles': sorted(st, key=lambda s: (s[1], s[0])),
        }
    here = os.path.join(dmr5g.CACHE, 'last_prague.json')
    fetched = datetime.date.fromtimestamp(os.path.getmtime(here)).isoformat() if os.path.exists(here) else None
    man = {
        'format': 'PDT1', 'version': 1,
        'crs': {'name': 'S-JTSK / Krovak East North', 'epsg': 5514, 'axes': 'x = východ, y = sever, jak vrací pyproj always_xy',
                'E0': crs.E0, 'N0': crs.N0,
                'world': 'world_x = E - E0 (východ, m), world_z = -(N - N0) (jih, m), výška v m n. m.'},
        'quantization': {'offset': crs.HEIGHT_OFFSET, 'quant': crs.HEIGHT_QUANT, 'type': 'uint16', 'nodata': crs.NODATA_Q,
                         'formula': 'h = offset + v * quant'},
        'tileGrid': 'dlaždice (tx,tz) pokrývá x in [tx*tileSize, (tx+1)*tileSize], z analogicky; vzorky ve vrcholech, '
                    'poslední řádek/sloupec je prvním vzorkem souseda (přesah 1 vzorek)',
        'file': 'L{lod}/{tx}_{tz}.dem (gzip, viz README.md)',
        'levels': out_levels,
        'home': {'halfExtent': crs.HOME_HALF, 'note': 'L3 (2 m) pokrývá dlaždice tx,tz = -7..6 (±4480 m), tj. celou herní mapu 8 x 8 km'},
        'prague': {'bboxLonLat': crs.PRAGUE_BBOX, 'marginLon': crs.MARGIN_LON, 'marginLat': crs.MARGIN_LAT,
                   'note': 'obálka = bbox, ne správní hranice; dlaždice L0/L1 jsou ty, které protínají obálku s okrajem'},
        'source': {'name': 'DMR 5G', 'service': SOURCE, 'fetched': fetched, 'license': 'CC BY 4.0',
                   'sourceL1': 'exportImage 10 m, bilineární, vzorky ve vrcholech mřížky',
                   'sourceL3': 'exportImage 2 m, bilineární', 'sourceL0': 'z L1 filtrem [1,2,1] x [1,2,1] / 16, každý 2. vzorek',
                   'gridHeightRange': {'L1': [float(np.min(g1)), float(np.max(g1))], 'L3': [float(np.min(g3)), float(np.max(g3))]}},
        'attribution': ATTRIB,
        'stats': {'totalBytes': total, 'totalFiles': sum(len(s) for s in levels.values()), 'buildSeconds': round(secs, 1),
                  'fetchSeconds': {w: round(json.load(open(os.path.join(dmr5g.CACHE, 'last_%s.json' % w)))['seconds'], 1)
                                   for w in ('prague', 'home') if os.path.exists(os.path.join(dmr5g.CACHE, 'last_%s.json' % w))},
                  'fetchNote': 'běh s prázdnou cache; 6 + 4 bloků exportImage po <= 2000 px, pauza 1,5 s',
                  'bytesPerLevel': {k: v['bytes'] for k, v in out_levels.items()},
                  'tilesPerLevel': {k: v['tileCount'] for k, v in out_levels.items()}},
    }
    with open(os.path.join(OUT, 'manifest.json'), 'w', encoding='utf8') as f:
        json.dump(man, f, ensure_ascii=False, separators=(',', ':'))
    print('manifest: %d souborů, %.2f MB' % (man['stats']['totalFiles'], total / 1e6))


def verify():
    man = json.load(open(os.path.join(OUT, 'manifest.json'), encoding='utf8'))
    bad = 0
    for k, lv in man['levels'].items():
        for tx, tz, nb, mn, mx, sha in lv['tiles']:
            b = open(os.path.join(OUT, crs.tile_name(lv['lod'], tx, tz)), 'rb').read()
            if len(b) != nb or hashlib.sha256(b).hexdigest() != sha:
                print('NESEDÍ', k, tx, tz)
                bad += 1
    print('verify:', 'OK' if not bad else '%d chyb' % bad)
    return bad == 0


if __name__ == '__main__':
    if '--verify' in sys.argv:
        sys.exit(0 if verify() else 1)
    build()
