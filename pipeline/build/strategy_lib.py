"""Společné pomůcky strategické mapy: sektory, přiřazení bodů k sektoru, výška terénu, dekódování dat beta2."""
import glob
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs, tilefmt  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
import numpy as np  # noqa: E402

DATA = os.path.join(crs.ROOT, 'beta2', 'data')
OUTDIR = os.path.join(DATA, 'strategy')
CELL = 25.0


def jload(*p):
    with open(os.path.join(DATA, *p), encoding='utf8') as f:
        return json.load(f)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def dumps(obj):
    """Kompaktní, deterministický JSON (klíče v pořadí vložení, bez mezer) jako bajty."""
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf8')


def write_json(name, obj):
    """Zapíše dumps(obj) do beta2/data/strategy/. Vrací (cesta, sha256)."""
    os.makedirs(OUTDIR, exist_ok=True)
    path = os.path.join(OUTDIR, name)
    raw = dumps(obj)
    with open(path, 'wb') as f:
        f.write(raw)
    return path, sha256_bytes(raw)


# ------------------------------------------------------------------------------------------------------ sektory

class Sectors:
    """Sektory z beta2/data/sectors/sectors.json + mřížka štítků (25 m) pro rychlé přiřazení desítek tisíc bodů."""

    def __init__(self):
        doc = jload('sectors', 'sectors.json')
        self.doc = doc
        self.items = sorted(doc['sectors'], key=lambda s: s['code'])
        self.codes = [s['code'] for s in self.items]
        self.index = {c: i for i, c in enumerate(self.codes)}
        self.rings = []          # [(i, ndarray (n,2))] všechny kruhy (vnější i díry) – even-odd
        self.edges = []          # na sektor (m,4)
        for i, s in enumerate(self.items):
            ed = []
            for poly in s['polygons']:
                for r in poly:
                    p = np.asarray(r, dtype=np.float64).reshape(-1, 2)
                    q = np.roll(p, -1, axis=0)
                    ed.append(np.hstack([p, q]))
            self.edges.append(np.vstack(ed))
        bb = np.array([s['bbox'] for s in self.items])
        self.bbox = bb
        self.gx0 = math.floor(bb[:, 0].min() / CELL) * CELL - CELL
        self.gz0 = math.floor(bb[:, 1].min() / CELL) * CELL - CELL
        self.nx = int((bb[:, 2].max() - self.gx0) / CELL) + 3
        self.nz = int((bb[:, 3].max() - self.gz0) / CELL) + 3
        self.grid = self._raster()

    def _raster(self):
        g = np.full((self.nz, self.nx), -1, dtype=np.int16)
        xc = self.gx0 + (np.arange(self.nx) + 0.5) * CELL
        for i, e in enumerate(self.edges):
            x0, z0, x1, z1 = e[:, 0], e[:, 1], e[:, 2], e[:, 3]
            zlo, zhi = min(z0.min(), z1.min()), max(z0.max(), z1.max())
            j0 = max(0, int((zlo - self.gz0) / CELL) - 1)
            j1 = min(self.nz - 1, int((zhi - self.gz0) / CELL) + 1)
            dz = z1 - z0
            for j in range(j0, j1 + 1):
                zr = self.gz0 + (j + 0.5) * CELL
                m = (z0 <= zr) != (z1 <= zr)
                if not m.any():
                    continue
                xs = np.sort(x0[m] + (zr - z0[m]) * (x1[m] - x0[m]) / dz[m])
                for a, b in zip(xs[0::2], xs[1::2]):
                    ia = max(0, int(math.ceil((a - self.gx0) / CELL - 0.5)))
                    ib = min(self.nx, int(math.ceil((b - self.gx0) / CELL - 0.5)))
                    row = g[j]
                    seg = row[ia:ib]
                    seg[seg < 0] = i
        return g

    def label(self, x, z):
        """Index sektoru (0..56) pro pole bodů; mimo mřížku nebo na nepokryté buňce nejbližší těžiště."""
        x = np.atleast_1d(np.asarray(x, dtype=np.float64))
        z = np.atleast_1d(np.asarray(z, dtype=np.float64))
        ix = np.floor((x - self.gx0) / CELL).astype(np.int64)
        iz = np.floor((z - self.gz0) / CELL).astype(np.int64)
        ok = (ix >= 0) & (ix < self.nx) & (iz >= 0) & (iz < self.nz)
        out = np.full(len(x), -1, dtype=np.int64)
        out[ok] = self.grid[iz[ok], ix[ok]]
        bad = np.where(out < 0)[0]
        if len(bad):
            cen = np.array([s['centroid'] for s in self.items])
            for k in bad:
                e = self.exact(x[k], z[k])
                if e < 0:
                    e = int(np.argmin(np.hypot(cen[:, 0] - x[k], cen[:, 1] - z[k])))
                out[k] = e
        return out

    def exact(self, x, z):
        """Přesné point-in-polygon (even-odd, vč. děr); -1 mimo všechny sektory."""
        for i, s in enumerate(self.items):
            b = s['bbox']
            if x < b[0] or x > b[2] or z < b[1] or z > b[3]:
                continue
            e = self.edges[i]
            m = (e[:, 1] <= z) != (e[:, 3] <= z)
            if not m.any():
                continue
            ee = e[m]
            xi = ee[:, 0] + (z - ee[:, 1]) * (ee[:, 2] - ee[:, 0]) / (ee[:, 3] - ee[:, 1])
            if int(np.sum(xi > x)) % 2 == 1:
                return i
        return -1

    def code_at(self, x, z):
        i = self.exact(x, z)
        return self.codes[i] if i >= 0 else None


# ------------------------------------------------------------------------------------------------------ terén

class Terrain:
    """Výška terénu z dlaždic L1 (10 m), bilineárně; dlaždice se načítají líně."""

    def __init__(self):
        self.t = {}
        self.T = crs.tile_size(1)

    def _tile(self, tx, tz):
        k = (tx, tz)
        if k not in self.t:
            p = os.path.join(DATA, 'terrain', crs.tile_name(1, tx, tz))
            if not os.path.exists(p):
                self.t[k] = None
            else:
                vq, meta = tilefmt.decode_tile(open(p, 'rb').read())
                self.t[k] = (tilefmt.dequantize(vq, meta['offset'], meta['quant']), meta)
        return self.t[k]

    def tile_h(self, tx, tz):
        t = self._tile(tx, tz)
        return None if t is None else t

    def h(self, x, z):
        tx, tz = int(math.floor(x / self.T)), int(math.floor(z / self.T))
        t = self._tile(tx, tz)
        if t is None:
            return float('nan')
        arr, meta = t
        fx = (x - meta['x0']) / meta['step']
        fz = (z - meta['z0']) / meta['step']
        i = int(min(max(math.floor(fx), 0), meta['nx'] - 2))
        j = int(min(max(math.floor(fz), 0), meta['nz'] - 2))
        ax, az = fx - i, fz - j
        v = arr[j:j + 2, i:i + 2].astype(np.float64)
        return float((v[0, 0] * (1 - ax) + v[0, 1] * ax) * (1 - az) + (v[1, 0] * (1 - ax) + v[1, 1] * ax) * az)


# ------------------------------------------------------------------------------------------------------ OSM a RÚIAN dlaždice

def osm_tiles():
    """Generátor (tx, tz, dict dlaždice PVT1) pro všechny OSM dlaždice."""
    for f in sorted(glob.glob(os.path.join(DATA, 'osm', 'L1', '*.pvt'))):
        yield V.decode_tile(open(f, 'rb').read())


def layer_points(t, name):
    """Vrstva bodů: (x, z, cols, strings) ve světových souřadnicích."""
    L = t['layers'].get(name)
    if not L:
        return None
    q = L['quant']
    return t['x0'] + L['qx'].astype(np.float64) * q, t['z0'] + L['qz'].astype(np.float64) * q, L


def layer_rings(t, name):
    """Vrstva polygonů/linií: pro každý prvek seznam kruhů (n,2) ve světových souřadnicích + index prvku."""
    L = t['layers'].get(name)
    if not L:
        return
    q = L['quant']
    ox, oz = t['x0'], t['z0']
    for f, parts in enumerate(V.iter_features(L)):
        yield f, [np.stack([ox + p[:, 0] * q, oz + p[:, 1] * q], axis=1) for p in parts], L


def col_str(L, name, f):
    v = int(L['cols'][name][f])
    return L['strings'][v - 1] if v else ''


def dist_point_to_polyline(px, pz, line):
    """Nejmenší vzdálenost bodu k lomené čáře (n,2)."""
    a, b = line[:-1], line[1:]
    d = b - a
    ll = (d ** 2).sum(axis=1)
    ll[ll == 0] = 1e-12
    t = np.clip(((px - a[:, 0]) * d[:, 0] + (pz - a[:, 1]) * d[:, 1]) / ll, 0, 1)
    qx, qz = a[:, 0] + t * d[:, 0], a[:, 1] + t * d[:, 1]
    return float(np.hypot(qx - px, qz - pz).min())


def seg_intersect(p, q, a, b):
    """Průsečík úseček pq a ab nebo None; vrací (t na pq, bod)."""
    r = q - p
    s = b - a
    den = r[0] * s[1] - r[1] * s[0]
    if den == 0:
        return None
    ap = a - p
    t = (ap[0] * s[1] - ap[1] * s[0]) / den
    u = (ap[0] * r[1] - ap[1] * r[0]) / den
    if 0 <= t <= 1 and 0 <= u <= 1:
        return t, p + t * r
    return None
