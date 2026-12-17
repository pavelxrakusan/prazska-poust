"""Sestavení pyramidy dlaždic terénu (L3 2 m, L2 4 m, L1 10 m, L0 20 m) z jednoho zdroje: DMR 5G v plném rozlišení 2 m
pro celou Prahu (.cache/beta2/dmr5g/, po `python pipeline/fetch/dmr5g.py prague2`). Výstup do beta2/data/terrain_next/
(přepsat proměnnou prostředí TERRAIN_OUT). Hrubší úrovně vznikají filtrací (tent) 2 m dat, ne ze serverové pyramidy.

  python pipeline/build/terrain.py            # vše + manifest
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

OUT = os.environ.get('TERRAIN_OUT') or os.path.join(crs.ROOT, 'beta2', 'data', 'terrain_next')
ATTRIB = ('Digitální model reliéfu ČR 5. generace (DMR 5G), © ČÚZK, 2026, CC BY 4.0 '
          '(https://creativecommons.org/licenses/by/4.0/); převzorkováno a kvantizováno')
SOURCE = dmr5g.SERVICE


def decimate(g, gi0, gj0, lod, tx, tz):
    """Dlaždice (cells+1)^2 úrovně `lod` ze zdrojové mřížky 2 m (vzorek [0][0] mřížky má index gi0, gj0).
    L3 = řez, ostatní = separabilní trojúhelníkový (tent) filtr o poloměru = poměr kroků (antialias; 4 m: [1,2,1]/4),
    vyhodnocený jen ve vrcholech výstupní mřížky. Vrchol výstupu leží přesně na vzorku 2 m."""
    d = crs.LODS[lod]
    cells = d['cells']
    ratio = int(round(d['step'] / 2.0))
    i0 = int(round(tx * crs.tile_size(lod) / 2.0)) - gi0
    j0 = int(round(tz * crs.tile_size(lod) / 2.0)) - gj0
    n = cells * ratio
    if ratio == 1:
        sub = g[j0:j0 + n + 1, i0:i0 + n + 1]
        assert sub.shape == (cells + 1,) * 2, (lod, tx, tz, sub.shape, i0, j0, g.shape)
        return sub
    r = ratio
    assert i0 - (r - 1) >= 0 and j0 - (r - 1) >= 0, (lod, tx, tz, i0, j0)
    w = g[j0 - (r - 1):j0 + n + r, i0 - (r - 1):i0 + n + r].astype(np.float64)
    assert w.shape == (n + 2 * r - 1,) * 2, (lod, tx, tz, w.shape, g.shape)
    taps = [(k, 1.0 - abs(k) / r) for k in range(-(r - 1), r)]
    h = 0
    for k, wk in taps:
        h = h + wk * w[:, r - 1 + k:r - 1 + k + n + 1:ratio]
    out = 0
    for k, wk in taps:
        out = out + wk * h[r - 1 + k:r - 1 + k + n + 1:ratio, :]
    return out / (r * r)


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


def tiles_for(lod):
    ts = set(crs.tiles_intersecting_prague(lod))
    if lod == 3:
        ts |= set(crs.home_tiles())
    return sorted(ts, key=lambda t: (t[1], t[0]))


def build():
    t0 = time.time()
    (gi0, gi1, gj0, gj1), g = dmr5g.load_prague2()
    print('zdroj 2 m: %s, načteno za %.0f s' % (g.shape, time.time() - t0), flush=True)
    levels = {}
    for lod in (3, 2, 1, 0):
        t1 = time.time()
        st = []
        for tx, tz in tiles_for(lod):
            h = decimate(g, gi0, gj0, lod, tx, tz)
            if not np.all(np.isfinite(h)):
                raise SystemExit('NoData v dlaždici L%d %d_%d (chybí zdrojový blok)' % (lod, tx, tz))
            write_tile(lod, tx, tz, h, st)
        levels[lod] = st
        print('L%d: %d dlaždic, %.2f MB, %.0f s' % (lod, len(st), sum(x[2] for x in st) / 1e6, time.time() - t1), flush=True)
    secs = time.time() - t0
    write_manifest(levels, secs, g)
    return levels


def write_manifest(levels, secs, g):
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
    here = os.path.join(dmr5g.CACHE, 'last_prague2.json')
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
        'home': {'halfExtent': crs.HOME_HALF, 'note': 'domácí výřez = dlaždice L3 tx,tz = -7..6 (±4480 m), tj. celá herní mapa 8 x 8 km; L3 (2 m) a L2 (4 m) pokrývají od téhle verze celou obálku Prahy'},
        'prague': {'bboxLonLat': crs.PRAGUE_BBOX, 'marginLon': crs.MARGIN_LON, 'marginLat': crs.MARGIN_LAT,
                   'note': 'obálka = bbox, ne správní hranice; dlaždice všech úrovní jsou ty, které protínají obálku s okrajem'},
        'source': {'name': 'DMR 5G', 'service': SOURCE, 'fetched': fetched, 'license': 'CC BY 4.0',
                   'sourceL3': 'exportImage 2 m (plné rozlišení), bilineární, vzorky ve vrcholech mřížky; přímý řez',
                   'sourceL2': 'ze zdroje 2 m, tent filtr [1,2,1]/4 x [1,2,1]/4, každý 2. vzorek',
                   'sourceL1': 'ze zdroje 2 m, separabilní tent filtr poloměru 5 vzorků (+-10 m), každý 5. vzorek',
                   'sourceL0': 'ze zdroje 2 m, separabilní tent filtr poloměru 10 vzorků (+-20 m), každý 10. vzorek',
                   'method': 'jednotná pyramida z jednoho zdroje (2 m) pro celou obálku Prahy; žádná data ze serverové přehledové pyramidy',
                   'gridHeightRange': {'L3': [float(np.nanmin(g)), float(np.nanmax(g))]}},
        'attribution': ATTRIB,
        'stats': {'totalBytes': total, 'totalFiles': sum(len(s) for s in levels.values()), 'buildSeconds': round(secs, 1),
                  'fetchSeconds': {w: round(json.load(open(os.path.join(dmr5g.CACHE, 'last_%s.json' % w)))['seconds'], 1)
                                   for w in ('prague2',) if os.path.exists(os.path.join(dmr5g.CACHE, 'last_%s.json' % w))},
                  'fetchNote': 'zdroj 2 m pro celou obálku, bloky exportImage po <= 2000 px (jen bloky protínající dlaždice L0), pauza 1,5 s; 9 bloků domácího výřezu se vzalo z dřívější cache',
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
