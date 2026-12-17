"""Geometrické pomůcky pro pipeline dopravy (metro, tramvaje, graf): terén, sektory, polyline, RDP.

Všechno ve světových souřadnicích beta2 (pipeline/common/crs.py: x = E - E0, z = -(N - N0)).
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs, tilefmt  # noqa: E402
import numpy as np  # noqa: E402

TERRAIN = os.path.join(crs.ROOT, 'beta2', 'data', 'terrain')
SECTORS = os.path.join(crs.ROOT, 'beta2', 'data', 'sectors', 'sectors.json')


class Terrain:
    """Výška terénu z dlaždic L1 (10 m) s bilineární interpolací; mimo pokrytí vrací NaN."""

    def __init__(self, lod=1):
        self.lod = lod
        self.cache = {}

    def _tile(self, tx, tz):
        k = (tx, tz)
        if k not in self.cache:
            fn = os.path.join(TERRAIN, crs.tile_name(self.lod, tx, tz))
            if not os.path.exists(fn):
                self.cache[k] = None
            else:
                vq, m = tilefmt.decode_tile(open(fn, 'rb').read())
                h = tilefmt.dequantize(vq, m['offset'], m['quant']).astype(np.float64)
                self.cache[k] = (h, m)
        return self.cache[k]

    def h(self, x, z):
        t = crs.tile_size(self.lod)
        tx, tz = int(math.floor(x / t)), int(math.floor(z / t))
        e = self._tile(tx, tz)
        if e is None:
            return float('nan')
        h, m = e
        step = m['step']
        fx = (x - m['x0']) / step
        fz = (z - m['z0']) / step
        i = min(max(int(math.floor(fx)), 0), m['nx'] - 2)
        j = min(max(int(math.floor(fz)), 0), m['nz'] - 2)
        ax, az = fx - i, fz - j
        v = (h[j, i] * (1 - ax) * (1 - az) + h[j, i + 1] * ax * (1 - az)
             + h[j + 1, i] * (1 - ax) * az + h[j + 1, i + 1] * ax * az)
        return float(v)


class Sectors:
    """Městské části: bod v polygonu (even-odd, díry) a metadata."""

    def __init__(self):
        d = json.load(open(SECTORS, encoding='utf8'))
        self.data = d
        self.list = d['sectors']
        self.by_code = {s['code']: s for s in self.list}
        self._rings = []
        for s in self.list:
            polys = []
            for poly in s['polygons']:
                rings = [np.asarray(r, dtype=np.float64).reshape(-1, 2) for r in poly]
                polys.append(rings)
            self._rings.append(polys)

    @staticmethod
    def _inside(pts, ring):
        x, z = pts[:, 0], pts[:, 1]
        x1, z1 = ring[:, 0], ring[:, 1]
        x2, z2 = np.roll(x1, -1), np.roll(z1, -1)
        ins = np.zeros(len(pts), dtype=bool)
        for a, b, c, d in zip(x1, z1, x2, z2):
            if b == d:
                continue
            m = ((b > z) != (d > z)) & (x < (c - a) * (z - b) / (d - b) + a)
            ins ^= m
        return ins

    def locate(self, pts):
        """Pole indexů sektorů (-1 = mimo všechny) pro (N,2) body."""
        pts = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
        out = np.full(len(pts), -1, dtype=np.int32)
        for i, s in enumerate(self.list):
            x0, z0, x1, z1 = s['bbox']
            cand = np.where((out < 0) & (pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 1] >= z0) & (pts[:, 1] <= z1))[0]
            if not len(cand):
                continue
            hit = np.zeros(len(cand), dtype=bool)
            for rings in self._rings[i]:
                ins = self._inside(pts[cand], rings[0])
                for hole in rings[1:]:
                    ins &= ~self._inside(pts[cand], hole)
                hit |= ins
            out[cand[hit]] = i
        return out


# ------------------------------------------------------------------------------------------ polyline

def cumlen(p):
    p = np.asarray(p, dtype=np.float64)
    d = np.hypot(*np.diff(p, axis=0).T) if len(p) > 1 else np.zeros(0)
    return np.concatenate([[0.0], np.cumsum(d)])


def project(p, cl, q):
    """Nejbližší bod polyline p (N,2; cl = kumulativní délky) k bodu q: (s, vzdálenost, bod)."""
    a, b = p[:-1], p[1:]
    ab = b - a
    L2 = (ab ** 2).sum(axis=1)
    L2[L2 == 0] = 1e-12
    t = np.clip(((q - a) * ab).sum(axis=1) / L2, 0, 1)
    pr = a + ab * t[:, None]
    d = np.hypot(*(pr - q).T)
    i = int(np.argmin(d))
    return float(cl[i] + t[i] * math.sqrt(L2[i])), float(d[i]), pr[i]


def point_at(p, cl, s):
    s = min(max(s, 0.0), cl[-1])
    i = int(np.searchsorted(cl, s, side='right')) - 1
    i = min(max(i, 0), len(p) - 2)
    seg = cl[i + 1] - cl[i]
    t = 0.0 if seg <= 0 else (s - cl[i]) / seg
    return p[i] + (p[i + 1] - p[i]) * t


def sub_polyline(p, cl, s0, s1):
    """Úsek polyline mezi s0 a s1 (s0 <= s1), včetně krajních interpolovaných bodů."""
    idx = [i for i in range(len(p)) if s0 < cl[i] < s1]
    pts = [point_at(p, cl, s0)] + [p[i] for i in idx] + [point_at(p, cl, s1)]
    return np.asarray(pts)


def resample(p, n):
    cl = cumlen(p)
    if cl[-1] <= 0:
        return np.repeat(np.asarray(p)[:1], n, axis=0)
    return np.asarray([point_at(p, cl, s) for s in np.linspace(0, cl[-1], n)])


def rdp(p, eps):
    """Ramer-Douglas-Peucker; vrací indexy ponechaných bodů."""
    p = np.asarray(p, dtype=np.float64)
    n = len(p)
    if n < 3:
        return list(range(n))
    keep = np.zeros(n, dtype=bool)
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = p[i], p[j]
        ab = b - a
        L = math.hypot(*ab)
        seg = p[i + 1:j]
        if L == 0:
            d = np.hypot(*(seg - a).T)
        else:
            d = np.abs(ab[0] * (seg[:, 1] - a[1]) - ab[1] * (seg[:, 0] - a[0])) / L
        k = int(np.argmax(d))
        if d[k] > eps:
            m = i + 1 + k
            keep[m] = True
            stack.append((i, m))
            stack.append((m, j))
    return [int(i) for i in np.where(keep)[0]]


def simplify_xy(p, eps):
    idx = rdp(p, eps)
    return np.asarray(p)[idx]
