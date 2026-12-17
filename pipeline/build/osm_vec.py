"""Vektorové dlaždice beta2 (formát PVT1): binární kodek + geometrie (zjednodušení, ořez do dlaždic).

Společný základ pro pipeline/build/osm.py, flood.py, trees.py. Přesný popis formátu je v beta2/data/osm/README.md.
JS dekodér: pipeline/js/vector_decode.js (test pipeline/tests/test_osm_js.py).

Soubor = gzip( hlavička 32 B + bloky vrstev ). Souřadnice jsou celá čísla (int16) v jednotkách `quant` metrů,
lokálně k dlaždici (počátek dlaždice L1 = (tx*1280, tz*1280) ve světových souřadnicích crs.py).
"""
import gzip
import hashlib
import json
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402

MAGIC = b'PVT1'
HEADER = 32
TILE_LOD = 1
TILE = crs.tile_size(TILE_LOD)  # 1280 m

KIND_POINT, KIND_LINE, KIND_POLY = 1, 2, 3
KIND_NAMES = {1: 'point', 2: 'line', 3: 'polygon'}
DATASETS = {'osm': 1, 'flood': 2, 'trees_ipr': 3, 'trees_osm': 4}
# typ sloupce -> (kód, dtype)
COLTYPES = {'u8': (1, '<u1'), 'i8': (2, '<i1'), 'u16': (3, '<u2'), 'i16': (4, '<i2'),
            'u32': (5, '<u4'), 'f32': (6, '<f4'), 'str': (7, '<u2'), 'f64': (8, '<f8')}
CODE2COL = {v[0]: (k, v[1]) for k, v in COLTYPES.items()}


# --------------------------------------------------------------------------------------------- kodek

def _shuffle(a):
    """Bajtové roviny: nejdřív nejnižší bajty všech hodnot, pak vyšší (little-endian)."""
    a = np.ascontiguousarray(a)
    if a.dtype.itemsize == 1 or len(a) == 0:
        return a.tobytes()
    return a.view(np.uint8).reshape(len(a), a.dtype.itemsize).T.tobytes()


def _unshuffle(buf, off, n, dtype):
    dt = np.dtype(dtype)
    if dt.itemsize == 1:
        return np.frombuffer(buf, dtype=dt, count=n, offset=off).copy(), off + n
    nb = n * dt.itemsize
    a = np.frombuffer(buf, dtype=np.uint8, count=nb, offset=off).reshape(dt.itemsize, n).T
    return np.ascontiguousarray(a).view(dt).reshape(n).copy(), off + nb


def zigzag_delta(v):
    """int vektor -> uint16 zigzag rozdíly (první proti 0)."""
    d = np.diff(v.astype(np.int64), prepend=0)
    assert (np.abs(d) <= 32767).all(), 'rozdíl souřadnic mimo rozsah int16'
    return (((d << 1) ^ (d >> 63)) & 0xFFFF).astype('<u2')


def unzigzag_cumsum(z):
    z = z.astype(np.int64)
    d = (z >> 1) ^ -(z & 1)
    return np.cumsum(d).astype('<i2')


class LayerBuf:
    """Vrstva jedné dlaždice. Souřadnice se přidávají už kvantizované (int, jednotky quant, lokální k dlaždici)."""

    def __init__(self, name, kind, quant, cols):
        self.name, self.kind, self.quant, self.cols = name, kind, float(quant), list(cols)
        self.rings = []          # list int32 (n,2)
        self.ring_counts = []    # počet kruhů na prvek (nepoužité u bodů)
        self.colvals = [[] for _ in self.cols]   # hodnoty po prvcích (nebo chunk ndarray u add_points_bulk)
        self.bulk = []           # (q (N,2), [col arrays]) pro hromadné body
        self.nfeat = 0
        self.nrings = 0
        self.nverts = 0

    def add(self, parts, attrs):
        """parts = seznam kvantizovaných kruhů/linií (int (n,2)); u bodu jeden (1,2)."""
        if not parts:
            return
        self.rings.extend(parts)
        self.ring_counts.append(len(parts))
        for lst, v in zip(self.colvals, attrs):
            lst.append(v)
        self.nfeat += 1
        self.nrings += len(parts)
        self.nverts += sum(len(p) for p in parts)

    def add_points_bulk(self, q, colarrays):
        self.bulk.append((np.asarray(q, dtype=np.int32).reshape(-1, 2), colarrays))
        self.nfeat += len(q)
        self.nverts += len(q)

    def __len__(self):
        return self.nfeat


def _encode_layer(L):
    strs = {}   # řetězec -> index (od 1)

    def sidx(s):
        if s is None or s == '':
            return 0
        i = strs.get(s)
        if i is None:
            i = len(strs) + 1
            strs[s] = i
        return i

    ring_counts = np.array(L.ring_counts, dtype='<u2')
    if L.kind == KIND_POINT:
        qs = [np.asarray(p, dtype=np.int32).reshape(-1, 2) for p in L.rings] + [b[0] for b in L.bulk]
        ring_verts = np.zeros(0, dtype='<u2')
        nrings = 0
    else:
        qs = L.rings
        ring_verts = np.array([len(r) for r in L.rings], dtype=np.int64)
        assert (ring_verts <= 65535).all(), 'kruh s víc než 65535 vrcholy v dlaždici'
        ring_verts = ring_verts.astype('<u2')
        nrings = len(L.rings)
    q = np.concatenate(qs) if qs else np.zeros((0, 2), dtype=np.int32)
    nverts = len(q)
    assert (q >= -32768).all() and (q <= 32767).all() or nverts == 0, 'souřadnice mimo int16'

    # sloupce
    colbytes = []
    for (cname, ctype), vals in zip(L.cols, L.colvals):
        code, dt = COLTYPES[ctype]
        if ctype == 'str':
            a = np.array([sidx(v) for v in vals], dtype=dt)
        else:
            a = np.array(vals, dtype=dt)
        # hromadné body přidají své sloupce za jednotlivé body
        ci = [c[0] for c in L.cols].index(cname)
        extra = []
        for (_q, cols) in L.bulk:
            e = np.asarray(cols[ci])
            if ctype == 'str':
                e = np.array([sidx(v) for v in e], dtype=dt)
            extra.append(e.astype(dt))
        if extra:
            a = np.concatenate([a.astype(dt)] + extra)
        colbytes.append(a)

    strlist = list(strs.keys())
    sb = [s.encode('utf-8') for s in strlist]
    nfeat = L.nfeat
    strtab = np.array([len(b) for b in sb], dtype='<u2').tobytes() + b''.join(sb)

    name = L.name.encode('ascii')
    head = bytes([len(name)]) + name
    head += struct.pack('<BBBBfIIIII', L.kind, len(L.cols), 0, 0, L.quant, nfeat, nrings, nverts, len(strlist), len(strtab))
    for cname, ctype in L.cols:
        nb = cname.encode('ascii')
        head += bytes([COLTYPES[ctype][0], len(nb)]) + nb
    body = b''
    if L.kind != KIND_POINT:
        body += ring_counts.tobytes() + ring_verts.tobytes()
    body += _shuffle(zigzag_delta(q[:, 0])) + _shuffle(zigzag_delta(q[:, 1]))
    for a in colbytes:
        assert len(a) == nfeat, (L.name, len(a), nfeat)
        body += _shuffle(a)
    body += strtab
    return head + body


def encode_tile(dataset, tx, tz, layers, level=9):
    x0, z0 = tx * TILE, tz * TILE
    layers = [L for L in layers if len(L)]
    head = MAGIC + struct.pack('<BBHiiffff', 1, DATASETS[dataset], len(layers), tx, tz, TILE, x0, z0, 0.0)
    assert len(head) == HEADER, len(head)
    raw = head + b''.join(_encode_layer(L) for L in layers)
    return gzip.compress(raw, compresslevel=level, mtime=0)


def decode_tile(blob):
    """-> dict(dataset, tx, tz, tile, x0, z0, layers={name: dict(kind, quant, nfeat, ring_counts, ring_verts, qx, qz,
    cols={name: ndarray}, strings=[...], coltypes={name: typ})})."""
    raw = gzip.decompress(blob) if blob[:2] == b'\x1f\x8b' else blob
    assert raw[:4] == MAGIC
    ver, ds, nl, tx, tz, tsize, x0, z0, _r = struct.unpack_from('<BBHiiffff', raw, 4)
    assert ver == 1
    off = HEADER
    out = dict(dataset=[k for k, v in DATASETS.items() if v == ds][0], tx=tx, tz=tz, tile=tsize, x0=x0, z0=z0, layers={})
    for _ in range(nl):
        nlen = raw[off]
        name = raw[off + 1:off + 1 + nlen].decode('ascii')
        off += 1 + nlen
        kind, ncols, _a, _b, quant, nfeat, nrings, nverts, nstr, strbytes = struct.unpack_from('<BBBBfIIIII', raw, off)
        off += struct.calcsize('<BBBBfIIIII')
        cols = []
        for _c in range(ncols):
            code, cl = raw[off], raw[off + 1]
            cols.append((raw[off + 2:off + 2 + cl].decode('ascii'), code))
            off += 2 + cl
        if kind != KIND_POINT:
            rc = np.frombuffer(raw, dtype='<u2', count=nfeat, offset=off).copy(); off += 2 * nfeat
            rv = np.frombuffer(raw, dtype='<u2', count=nrings, offset=off).copy(); off += 2 * nrings
        else:
            rc = np.zeros(0, '<u2'); rv = np.zeros(0, '<u2')
        zx, off = _unshuffle(raw, off, nverts, '<u2')
        zz, off = _unshuffle(raw, off, nverts, '<u2')
        colvals, coltypes = {}, {}
        for cname, code in cols:
            ct, dt = CODE2COL[code]
            colvals[cname], off = _unshuffle(raw, off, nfeat, dt)
            coltypes[cname] = ct
        lens = np.frombuffer(raw, dtype='<u2', count=nstr, offset=off); off += 2 * nstr
        strings = []
        p = off
        for ln in lens:
            strings.append(raw[p:p + int(ln)].decode('utf-8')); p += int(ln)
        off += strbytes - 2 * nstr
        assert off == p
        out['layers'][name] = dict(kind=kind, quant=quant, nfeat=nfeat, ring_counts=rc, ring_verts=rv,
                                   qx=unzigzag_cumsum(zx), qz=unzigzag_cumsum(zz), cols=colvals, strings=strings,
                                   coltypes=coltypes)
    assert off == len(raw), (off, len(raw))
    return out


def iter_features(layer):
    """Pomocník pro testy: pro čáry/polygony vrací seznam kruhů (n,2) kvantizovaných jednotek na prvek."""
    qx, qz = layer['qx'].astype(np.int64), layer['qz'].astype(np.int64)
    if layer['kind'] == KIND_POINT:
        for i in range(layer['nfeat']):
            yield [np.stack([qx[i:i + 1], qz[i:i + 1]], axis=1)]
        return
    vi = 0
    ri = 0
    for f in range(layer['nfeat']):
        parts = []
        for _ in range(int(layer['ring_counts'][f])):
            n = int(layer['ring_verts'][ri]); ri += 1
            parts.append(np.stack([qx[vi:vi + n], qz[vi:vi + n]], axis=1)); vi += n
        yield parts


# --------------------------------------------------------------------------------------------- geometrie

def ring_area(p):
    """Podepsaná plocha (shoelace v (x, z)), kladná = vnější kruh podle konvence PVT1."""
    x, z = p[:, 0], p[:, 1]
    return 0.5 * float(np.sum(x * np.roll(z, -1) - np.roll(x, -1) * z))


def line_length(p):
    d = np.diff(p, axis=0)
    return float(np.hypot(d[:, 0], d[:, 1]).sum())


def dp_mask(p, tol):
    """Douglas-Peucker nad otevřenou lomenou čarou (n,2): maska ponechaných vrcholů."""
    n = len(p)
    keep = np.zeros(n, bool)
    keep[0] = keep[-1] = True
    if n <= 2 or tol <= 0:
        keep[:] = True
        return keep
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a = p[i]
        d = p[j] - a
        seg = p[i + 1:j]
        L = math.hypot(d[0], d[1])
        if L == 0:
            dist = np.hypot(seg[:, 0] - a[0], seg[:, 1] - a[1])
        else:
            dist = np.abs(d[0] * (seg[:, 1] - a[1]) - d[1] * (seg[:, 0] - a[0])) / L
        k = int(np.argmax(dist))
        if dist[k] > tol:
            m = i + 1 + k
            keep[m] = True
            stack.append((i, m))
            stack.append((m, j))
    return keep


def simplify_line(p, tol):
    if len(p) <= 2:
        return p
    return p[dp_mask(p, tol)]


def simplify_ring(p, tol):
    """Uzavřený kruh bez opakovaného posledního vrcholu. Vrací None, když zanikne (< 3 vrcholy)."""
    n = len(p)
    if n < 3:
        return None
    if n <= 4 or tol <= 0:
        return p
    d = np.hypot(p[:, 0] - p[0, 0], p[:, 1] - p[0, 1])
    m = int(np.argmax(d))
    if m == 0:
        return None
    c1 = p[:m + 1]
    c2 = np.concatenate([p[m:], p[:1]])
    k1 = dp_mask(c1, tol)
    k2 = dp_mask(c2, tol)
    out = np.concatenate([c1[k1], c2[k2][1:-1]])
    return out if len(out) >= 3 else None


def dedupe_consecutive(p, closed=False):
    if len(p) < 2:
        return p
    same = np.all(p[1:] == p[:-1], axis=1)
    if closed and np.array_equal(p[0], p[-1]):
        pass
    keep = np.concatenate([[True], ~same])
    p = p[keep]
    if closed and len(p) > 1 and np.array_equal(p[0], p[-1]):
        p = p[:-1]
    return p


def normalize_polygon(rings):
    """rings = [vnější, díry…] jako (n,2) float bez uzavírajícího bodu. Vnější kladná plocha, díry záporná."""
    out = []
    for i, r in enumerate(rings):
        a = ring_area(r)
        want_pos = (i == 0)
        if (a > 0) != want_pos:
            r = r[::-1]
        out.append(r)
    return out


def clip_line(p, x0, z0, x1, z1):
    """Liang-Barsky nad celou lomenou čarou naráz. Obdélník [x0,x1) x [z0,z1). Vrací seznam float polylinií (>= 2 body)."""
    if len(p) < 2:
        return []
    a = p[:-1]
    d = p[1:] - a
    t0 = np.zeros(len(a))
    t1 = np.ones(len(a))
    ok = np.ones(len(a), bool)
    for ax, lo, hi in ((0, x0, x1), (1, z0, z1)):
        da = d[:, ax]
        aa = a[:, ax]
        par = da == 0
        with np.errstate(divide='ignore', invalid='ignore'):
            tl = (lo - aa) / da
            th = (hi - aa) / da
        tmin = np.where(da > 0, tl, th)
        tmax = np.where(da > 0, th, tl)
        tmin = np.where(par, -np.inf, tmin)
        tmax = np.where(par, np.inf, tmax)
        ok &= ~(par & ((aa < lo) | (aa >= hi)))
        t0 = np.maximum(t0, tmin)
        t1 = np.minimum(t1, tmax)
    ok &= t0 < t1
    idx = np.nonzero(ok)[0]
    if len(idx) == 0:
        return []
    st = a[idx] + d[idx] * t0[idx, None]
    en = a[idx] + d[idx] * t1[idx, None]
    brk = np.ones(len(idx), bool)
    brk[1:] = ~((idx[1:] == idx[:-1] + 1) & (t1[idx[:-1]] >= 1.0) & (t0[idx[1:]] <= 0.0))
    starts = np.nonzero(brk)[0]
    ends = np.concatenate([starts[1:], [len(idx)]])
    out = []
    for s, e in zip(starts, ends):
        out.append(np.concatenate([st[s:s + 1], en[s:e]]))
    return out


def _sh_halfplane(p, axis, c, keep_ge):
    """Jeden krok Sutherland-Hodgman (vektorově): ponechá část kruhu s p[axis] >= c (keep_ge) nebo <= c."""
    if len(p) == 0:
        return p
    q = np.roll(p, -1, axis=0)
    pa, qa = p[:, axis], q[:, axis]
    if keep_ge:
        inp, inq = pa >= c, qa >= c
    else:
        inp, inq = pa <= c, qa <= c
    if inp.all():
        return p
    if not inp.any():
        return p[:0]
    with np.errstate(divide='ignore', invalid='ignore'):
        t = (c - pa) / (qa - pa)
        inter = p + (q - p) * t[:, None]
    inter[:, axis] = c
    first = np.where((inp & inq)[:, None], q, inter)
    v1 = inp | inq
    v2 = (~inp) & inq
    both = np.stack([first, q], axis=1)           # (n,2,2): [první, druhý]
    mask = np.stack([v1, v2], axis=1)             # (n,2)
    return both[mask]


def clip_ring(p, x0, z0, x1, z1):
    """Sutherland-Hodgman ring proti obdélníku [x0,x1] x [z0,z1]. Vrací (m,2) nebo prázdné pole."""
    for ax, c, ge in ((0, x0, True), (0, x1, False), (1, z0, True), (1, z1, False)):
        p = _sh_halfplane(p, ax, c, ge)
        if len(p) == 0:
            return p
    return p


def clip_polygon(rings, x0, z0, x1, z1):
    """[vnější, díry…] -> oříznuté kruhy ve stejném pořadí (vnější první; díry mimo se zahodí). None = nic."""
    out = []
    outer = clip_ring(rings[0], x0, z0, x1, z1)
    if len(outer) < 3:
        return None
    out.append(outer)
    for h in rings[1:]:
        hc = clip_ring(h, x0, z0, x1, z1)
        if len(hc) >= 3:
            out.append(hc)
    return out


def quantize_local(p, ox, oz, quant):
    q = np.empty(p.shape, dtype=np.int32)
    q[:, 0] = np.rint((p[:, 0] - ox) / quant)
    q[:, 1] = np.rint((p[:, 1] - oz) / quant)
    return q


def tile_range(minx, minz, maxx, maxz):
    return (int(math.floor(minx / TILE)), int(math.floor(minz / TILE)),
            int(math.floor(maxx / TILE)), int(math.floor(maxz / TILE)))


# --------------------------------------------------------------------------------------------- rozdělení do dlaždic

class TileSet:
    """Sběr vrstev po dlaždicích. Prague set = dlaždice L1 protínající obálku Prahy; mimo ni se nic nezapisuje."""

    def __init__(self, dataset, layer_defs, allowed=None):
        """layer_defs: {name: (kind, quant, cols)}. allowed: množina (tx,tz) nebo None."""
        self.dataset = dataset
        self.defs = layer_defs
        self.allowed = allowed
        self.tiles = {}   # (tx,tz) -> {name: LayerBuf}
        self.stats = {n: dict(features=0, source=0, length_pre=0.0, length_post=0.0, area_pre=0.0, area_post=0.0,
                              length_pre_full=0.0, length_post_full=0.0, area_pre_full=0.0, area_post_full=0.0)
                      for n in layer_defs}

    def layer(self, tile, name):
        d = self.tiles.setdefault(tile, {})
        L = d.get(name)
        if L is None:
            kind, quant, cols = self.defs[name]
            L = d[name] = LayerBuf(name, kind, quant, cols)
        return L

    def ok(self, tile):
        return self.allowed is None or tile in self.allowed

    def add_line(self, name, parts, attrs):
        """parts = seznam float polylinií (světové souřadnice, už zjednodušené). Ořízne do dlaždic."""
        kind, quant, _cols = self.defs[name]
        st = self.stats[name]
        st['source'] += 1
        per_tile = {}
        pre_full = 0.0
        post_full = 0.0
        for p in parts:
            if len(p) < 2:
                continue
            ln = line_length(p)
            st['length_pre'] += ln
            tx0, tz0, tx1, tz1 = tile_range(p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max())
            if self.allowed is None or all((a, b) in self.allowed for a in range(tx0, tx1 + 1) for b in range(tz0, tz1 + 1)):
                pre_full += ln
            for tz in range(tz0, tz1 + 1):
                for tx in range(tx0, tx1 + 1):
                    if not self.ok((tx, tz)):
                        continue
                    ox, oz = tx * TILE, tz * TILE
                    if tx0 == tx1 and tz0 == tz1:
                        pieces = [p]
                    else:
                        pieces = clip_line(p, ox, oz, ox + TILE, oz + TILE)
                    for pc in pieces:
                        q = dedupe_consecutive(quantize_local(pc, ox, oz, quant))
                        if len(q) >= 2:
                            for s in range(0, len(q), 60000):  # zřídka: příliš dlouhá linie v jedné dlaždici
                                seg = q[max(s - 1, 0):s + 60000]
                                per_tile.setdefault((tx, tz), []).append(seg)
        for tile, qs in per_tile.items():
            self.layer(tile, name).add(qs, attrs)
            st['features'] += 1
            for q in qs:
                lp = line_length(q.astype(np.float64)) * quant
                st['length_post'] += lp
                post_full += lp
        st['length_pre_full'] += pre_full
        if pre_full > 0:
            st['length_post_full'] += post_full

    def add_polygon(self, name, rings, attrs):
        """rings = [vnější, díry…] float (n,2) bez uzavíracího bodu, vnější kladná plocha."""
        kind, quant, _cols = self.defs[name]
        st = self.stats[name]
        st['source'] += 1
        a_out = ring_area(rings[0])
        st['area_pre'] += a_out + sum(ring_area(h) for h in rings[1:])
        o = rings[0]
        tx0, tz0, tx1, tz1 = tile_range(o[:, 0].min(), o[:, 1].min(), o[:, 0].max(), o[:, 1].max())
        full = self.allowed is None or all((a, b) in self.allowed for a in range(tx0, tx1 + 1) for b in range(tz0, tz1 + 1))
        pre = a_out + sum(ring_area(h) for h in rings[1:])
        post_f = 0.0
        for tz in range(tz0, tz1 + 1):
            for tx in range(tx0, tx1 + 1):
                if not self.ok((tx, tz)):
                    continue
                ox, oz = tx * TILE, tz * TILE
                if tx0 == tx1 and tz0 == tz1:
                    cl = rings
                else:
                    cl = clip_polygon(rings, ox, oz, ox + TILE, oz + TILE)
                    if cl is None:
                        continue
                qs = []
                for i, r in enumerate(cl):
                    q = dedupe_consecutive(quantize_local(r, ox, oz, quant), closed=True)
                    if len(q) < 3:
                        if i == 0:
                            qs = []
                            break
                        continue
                    qs.append(q)
                if not qs:
                    continue
                ar = [ring_area(q.astype(np.float64)) * quant * quant for q in qs]
                net = ar[0] + sum(ar[1:])
                if net < 1e-6 and len(qs) > 1:   # díra zakrývá celou dlaždici
                    continue
                if net <= 0 and len(qs) == 1:
                    continue
                self.layer((tx, tz), name).add(qs, attrs)
                st['features'] += 1
                st['area_post'] += net
                post_f += net
        if full:
            st['area_pre_full'] += pre
            st['area_post_full'] += post_f

    def add_points(self, name, xy, colarrays):
        """Hromadné body (N,2) světově + sloupce (numerické pole, nebo seznam řetězců)."""
        kind, quant, cols = self.defs[name]
        st = self.stats[name]
        st['source'] += len(xy)
        tx = np.floor(xy[:, 0] / TILE).astype(np.int64)
        tz = np.floor(xy[:, 1] / TILE).astype(np.int64)
        key = (tx + 100000) * 200000 + (tz + 100000)
        order = np.argsort(key, kind='stable')
        key_s = key[order]
        cuts = np.nonzero(np.diff(key_s))[0] + 1
        for grp in np.split(order, cuts):
            if len(grp) == 0:
                continue
            t = (int(tx[grp[0]]), int(tz[grp[0]]))
            if not self.ok(t):
                continue
            q = quantize_local(xy[grp], t[0] * TILE, t[1] * TILE, quant)
            cc = [np.asarray(c)[grp] if not isinstance(c, list) else [c[i] for i in grp] for c in colarrays]
            self.layer(t, name).add_points_bulk(q, cc)
            st['features'] += len(grp)

    def add_point(self, name, x, z, attrs):
        kind, quant, _cols = self.defs[name]
        t = (int(math.floor(x / TILE)), int(math.floor(z / TILE)))
        st = self.stats[name]
        st['source'] += 1
        if not self.ok(t):
            return
        q = quantize_local(np.array([[x, z]]), t[0] * TILE, t[1] * TILE, quant)
        self.layer(t, name).add([q], attrs)
        st['features'] += 1

    def write(self, outdir, order):
        """Zapíše dlaždice. Vrací seznam [tx, tz, bytes, sha256, počty prvků po vrstvách]."""
        tiles = []
        total = 0
        for (tx, tz) in sorted(self.tiles, key=lambda t: (t[1], t[0])):
            d = self.tiles[(tx, tz)]
            layers = [d[n] for n in order if n in d]
            blob = encode_tile(self.dataset, tx, tz, layers)
            rel = 'L%d/%d_%d.pvt' % (TILE_LOD, tx, tz)
            path = os.path.join(outdir, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'wb') as f:
                f.write(blob)
            tiles.append([tx, tz, len(blob), hashlib.sha256(blob).hexdigest(), {L.name: len(L) for L in layers}])
            total += len(blob)
        return tiles, total


def prague_tiles():
    return set(crs.tiles_intersecting_prague(TILE_LOD))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for ch in iter(lambda: f.read(1 << 20), b''):
            h.update(ch)
    return h.hexdigest()


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
