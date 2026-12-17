"""Formát dlaždice terénu (.dem), verze 1. Přesný popis je v beta2/data/terrain/README.md.

Soubor = gzip( hlavička 40 B + datová část ).
Hlavička (little-endian): magic 'PDT1' | u8 verze | u8 lod | u8 flags | u8 0 | u16 nx | u16 nz | i32 tx | i32 tz |
                          f32 krok | f32 offset | f32 kvant | f32 x0 | f32 z0
Data: nx*nz hodnot v (uint16) po řádcích (řádek = z, sloupec = x), výška = offset + v*kvant.
Kódování: predikce zleva (první sloupec: shora, vzorek [0,0]: 0), rozdíl modulo 65536 jako int16, zigzag, uint16;
flags bit0 = bajtové roviny (nejdřív všechny nižší bajty, pak všechny vyšší).
"""
import gzip
import struct

import numpy as np

MAGIC = b'PDT1'
HEADER = 40
FLAG_SHUFFLE = 1


def _zigzag(d16):
    d = d16.astype(np.int32)
    return ((d << 1) ^ (d >> 15)).astype(np.uint16)


def _unzigzag(z):
    z = z.astype(np.int32)
    return ((z >> 1) ^ -(z & 1)).astype(np.int32)


def delta_encode(v):
    """v uint16 (nz, nx) -> zigzag rozdíly uint16 (nz, nx)."""
    v = v.astype(np.int32)
    pred = np.empty_like(v)
    pred[:, 1:] = v[:, :-1]
    pred[1:, 0] = v[:-1, 0]
    pred[0, 0] = 0
    d = ((v - pred) & 0xFFFF).astype(np.uint16).view(np.int16)
    return _zigzag(d)


def delta_decode(z):
    d = _unzigzag(z)
    col0 = np.cumsum(d[:, 0]) & 0xFFFF
    d[:, 0] = col0
    return (np.cumsum(d, axis=1) & 0xFFFF).astype(np.uint16)


def encode_tile(vq, lod, tx, tz, step, x0, z0, offset, quant, shuffle=True, level=9):
    nz, nx = vq.shape
    z = delta_encode(vq)
    if shuffle:
        body = (z & 0xFF).astype(np.uint8).tobytes() + (z >> 8).astype(np.uint8).tobytes()
    else:
        body = z.astype('<u2').tobytes()
    head = MAGIC + struct.pack('<BBBBHHiifffff', 1, lod, FLAG_SHUFFLE if shuffle else 0, 0, nx, nz, tx, tz,
                               step, offset, quant, x0, z0)
    assert len(head) == HEADER
    return gzip.compress(head + body, compresslevel=level, mtime=0)


def decode_tile(blob):
    raw = gzip.decompress(blob) if blob[:2] == b'\x1f\x8b' else blob
    assert raw[:4] == MAGIC
    ver, lod, flags, _r, nx, nz, tx, tz, step, offset, quant, x0, z0 = struct.unpack('<BBBBHHiifffff', raw[4:HEADER])
    assert ver == 1
    body = raw[HEADER:]
    n = nx * nz
    if flags & FLAG_SHUFFLE:
        lo = np.frombuffer(body, dtype=np.uint8, count=n, offset=0).astype(np.uint16)
        hi = np.frombuffer(body, dtype=np.uint8, count=n, offset=n).astype(np.uint16)
        z = (lo | (hi << 8)).reshape(nz, nx)
    else:
        z = np.frombuffer(body, dtype='<u2', count=n).reshape(nz, nx)
    vq = delta_decode(z)
    meta = dict(lod=lod, nx=nx, nz=nz, tx=tx, tz=tz, step=step, offset=offset, quant=quant, x0=x0, z0=z0)
    return vq, meta


def quantize(h, offset, quant, nodata=65535):
    """float (m n. m.) -> uint16; NaN -> nodata."""
    q = np.rint((h - offset) / quant)
    bad = ~np.isfinite(q)
    q = np.clip(np.where(bad, 0, q), 0, nodata - 1)
    q[bad] = nodata
    return q.astype(np.uint16)


def dequantize(vq, offset, quant):
    """Stejný výpočet jako JS dekodér: ve dvojité přesnosti, pak float32. NODATA -> NaN."""
    h = (offset + vq.astype(np.float64) * quant).astype(np.float32)
    h[vq == 65535] = np.nan
    return h
