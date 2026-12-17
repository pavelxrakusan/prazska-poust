"""Přístup k datům pro budovy: raster relativních výšek IPR (bloky) a terén DMR 5G (dlaždice L1/L3 složené do mřížky)."""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs, tilefmt  # noqa: E402
from pipeline.fetch import ipr_vysky_raster as ipr  # noqa: E402
import numpy as np  # noqa: E402
from scipy import ndimage  # noqa: E402

# Pixel rastru IPR (i, j) má střed ve světových souřadnicích x = i + 0,5 - PX_X, z = j + 0,5 - PX_Z
PX_X = crs.E0 - ipr.X0
PX_Z = ipr.Y1 - crs.N0
TERRAIN_DIR = os.path.join(crs.ROOT, 'beta2', 'data', 'terrain')


class RasterStore:
    """Rastr relativních výšek: window(i0, j0, i1, j1) -> uint16 (po 0,1 m), kde bloky chybí, jsou nuly."""

    def __init__(self, keep=10):
        self.cache = collections.OrderedDict()
        self.keep = keep

    def chunk(self, ci, cj):
        k = (ci, cj)
        if k in self.cache:
            self.cache.move_to_end(k)
            return self.cache[k]
        p = ipr.chunk_path(ci, cj)
        a = None
        if os.path.exists(p):
            with np.load(p) as z:
                a = z['q']
        self.cache[k] = a
        while len(self.cache) > self.keep:
            self.cache.popitem(last=False)
        return a

    def window(self, i0, j0, i1, j1):
        out = np.zeros((j1 - j0, i1 - i0), dtype=np.uint16)
        covered = False
        for cj in range(j0 // ipr.CH, (j1 - 1) // ipr.CH + 1):
            for ci in range(i0 // ipr.CH, (i1 - 1) // ipr.CH + 1):
                a = self.chunk(ci, cj)
                if a is None:
                    continue
                covered = True
                ga, gb = max(i0, ci * ipr.CH), min(i1, ci * ipr.CH + a.shape[1])
                ra, rb = max(j0, cj * ipr.CH), min(j1, cj * ipr.CH + a.shape[0])
                if ga < gb and ra < rb:
                    out[ra - j0:rb - j0, ga - i0:gb - i0] = a[ra - cj * ipr.CH:rb - cj * ipr.CH, ga - ci * ipr.CH:gb - ci * ipr.CH]
        return out, covered


class Terrain:
    """DMR 5G složený z dlaždic do souvislých mřížek: L1 (10 m, celá Praha) a L3 (2 m, domácí výřez)."""

    def __init__(self):
        man = json.load(open(os.path.join(TERRAIN_DIR, 'manifest.json'), encoding='utf8'))
        self.levels = {}
        for lv in (1, 3):
            info = man['levels']['L%d' % lv]
            step, cells = info['step'], info['cells']
            tiles = info['tiles']
            tx0 = min(t[0] for t in tiles); tx1 = max(t[0] for t in tiles)
            tz0 = min(t[1] for t in tiles); tz1 = max(t[1] for t in tiles)
            g = np.full(((tz1 - tz0 + 1) * cells + 1, (tx1 - tx0 + 1) * cells + 1), np.nan, dtype=np.float32)
            for t in tiles:
                blob = open(os.path.join(TERRAIN_DIR, crs.tile_name(lv, t[0], t[1])), 'rb').read()
                vq, meta = tilefmt.decode_tile(blob)
                h = tilefmt.dequantize(vq, meta['offset'], meta['quant'])
                r0 = (t[1] - tz0) * cells
                c0 = (t[0] - tx0) * cells
                g[r0:r0 + h.shape[0], c0:c0 + h.shape[1]] = h
            self.levels[lv] = (g, step, tx0 * cells, tz0 * cells)   # mřížka, krok, index vzorku [0][0] v ose x a z

    def sample(self, x, z):
        """Bilineární výška (m n. m.) v bodech světa; L3 kde je, jinak L1; NaN mimo data -> nejbližší hodnota L1."""
        x = np.asarray(x, dtype=np.float64)
        z = np.asarray(z, dtype=np.float64)
        out = np.full(x.shape, np.nan)
        for lv in (1, 3):
            g, step, i0, j0 = self.levels[lv]
            c = x / step - i0
            r = z / step - j0
            ok = (c >= 0) & (r >= 0) & (c <= g.shape[1] - 1) & (r <= g.shape[0] - 1)
            if not ok.any():
                continue
            v = ndimage.map_coordinates(g, [r[ok], c[ok]], order=1, mode='nearest')
            cur = out[ok]
            out[ok] = np.where(np.isfinite(v), v, cur)
        if np.isnan(out).any():
            fill = np.nanmean(out) if np.isfinite(out).any() else 300.0
            out = np.where(np.isfinite(out), out, fill)
        return out
