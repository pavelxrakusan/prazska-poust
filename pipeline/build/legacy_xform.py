"""Převod starých herních souřadnic (map.json z tools/build8.py) do světa beta2 (S-JTSK, pipeline/common/crs.py).

Staré souřadnice „celé mapy“ 8 × 8 km (mise, SEEDS, WINS, popisky; před ořezem výseku cropMap):
    gx = (lon - lon0) * KX - CX,   gz = -(lat - lat0) * KZ - CZ
    lat0 = 49.986, lon0 = 14.4255, KX = 111320 * cos(lat0), KZ = 110574, CX = -200, CZ = -150
(rovnoměrná aproximace WGS84, build8.py). Nový svět: x = E - E0, z = -(N - N0) (EPSG:5514).

Přímý převod je nelineární (rovnoměrná aproximace vs. Křovák). Proložíme na mřížce 81 × 81 bodů přes 8 × 8 km (+ okraj 500 m):
  - afinní transformaci (6 koeficientů) a
  - kvadratický polynom (12 koeficientů: 1, gx, gz, gx², gx·gz, gz²) pro x i z,
a zapíšeme obojí s rezidui. Hra (beta2/js/36-mapa2.js, LEGX) používá kvadratický polynom, protože afinní nesplní cíl < 1 m
na celé ploše (zakřivení rovnoběžek a změna měřítka cos(lat) dávají v rozích ~2 m). Inverze (svět → staré) je proložená stejně.

Výstup: beta2/data/legacy_xform.json. Spuštění v pp-dev:
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/legacy_xform.py
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402

LAT0, LON0 = 49.986, 14.4255
KX = 111320 * math.cos(math.radians(LAT0))
KZ = 110574.0
CX, CZ, HALF = -200.0, -150.0, 4000.0
OUT = os.path.join(crs.ROOT, 'beta2', 'data', 'legacy_xform.json')


def legacy_to_lonlat(gx, gz):
    lon = LON0 + (np.asarray(gx) + CX) / KX
    lat = LAT0 - (np.asarray(gz) + CZ) / KZ
    return lon, lat


def legacy_to_world_exact(gx, gz):
    lon, lat = legacy_to_lonlat(gx, gz)
    return crs.lonlat_to_world(lon, lat)


def design(a, b, quad):
    a = np.asarray(a, dtype=np.float64) / 1000.0   # škálování na km kvůli podmíněnosti; koeficienty se přepočtou zpět
    b = np.asarray(b, dtype=np.float64) / 1000.0
    cols = [np.ones_like(a), a, b]
    if quad:
        cols += [a * a, a * b, b * b]
    return np.stack(cols, axis=1)


def unscale(c, quad):
    """Koeficienty pro vstup v km → pro vstup v metrech."""
    s = [1.0, 1e-3, 1e-3] + ([1e-6, 1e-6, 1e-6] if quad else [])
    return [float(v * k) for v, k in zip(c, s)]


def fit(src_a, src_b, dst, quad):
    A = design(src_a, src_b, quad)
    c, *_ = np.linalg.lstsq(A, dst, rcond=None)
    return unscale(c, quad)


def apply(coef, a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    v = coef[0] + coef[1] * a + coef[2] * b
    if len(coef) > 3:
        v = v + coef[3] * a * a + coef[4] * a * b + coef[5] * b * b
    return v


def build():
    M = HALF + 500.0
    g = np.linspace(-M, M, 81)
    GX, GZ = np.meshgrid(g, g)
    gx, gz = GX.ravel(), GZ.ravel()
    wx, wz = legacy_to_world_exact(gx, gz)
    res = {}
    for name, quad in (('affine', False), ('quad', True)):
        cx = fit(gx, gz, wx, quad)
        cz = fit(gx, gz, wz, quad)
        ix = fit(wx, wz, gx, quad)
        iz = fit(wx, wz, gz, quad)
        ex = apply(cx, gx, gz) - wx
        ez = apply(cz, gx, gz) - wz
        err = np.hypot(ex, ez)
        bx = apply(ix, wx, wz) - gx
        bz = apply(iz, wx, wz) - gz
        ierr = np.hypot(bx, bz)
        inner = (np.abs(gx) <= HALF) & (np.abs(gz) <= HALF)
        res[name] = {'x': cx, 'z': cz, 'inv_x': ix, 'inv_z': iz,
                     'residual_m': {'max': round(float(err[inner].max()), 4), 'rms': round(float(np.sqrt((err[inner] ** 2).mean())), 4),
                                    'max_with_margin': round(float(err.max()), 4)},
                     'inverse_residual_m': {'max': round(float(ierr[inner].max()), 4)}}
    # natočení a měřítko (z afinní části): úhel osy +x staré mapy ve světě
    a = res['affine']
    rot = math.degrees(math.atan2(a['z'][1], a['x'][1]))
    scale = math.hypot(a['x'][1], a['z'][1])
    # kontrolní body (staré souřadnice → svět přesně)
    pts = {'stred_mapy': [0.0, 0.0], 'letiste_tocna': [268.0, 173.0], 'tocna': [624.0, 1687.0], 'roh_sz': [-4000.0, -4000.0], 'roh_jv': [4000.0, 4000.0]}
    chk = {}
    for k, (px, pz) in pts.items():
        ex, ez = legacy_to_world_exact(px, pz)
        chk[k] = {'legacy': [px, pz], 'world': [round(float(ex), 3), round(float(ez), 3)]}
    out = {
        'format': 'PPLX1', 'version': 1,
        'from': {'name': 'stará herní mapa (tools/build8.py, map.json, souřadnice celé mapy 8 × 8 km)',
                 'lat0': LAT0, 'lon0': LON0, 'KX': KX, 'KZ': KZ, 'CX': CX, 'CZ': CZ, 'half': HALF,
                 'formula': 'gx = (lon - lon0) * KX - CX, gz = -(lat - lat0) * KZ - CZ'},
        'to': {'name': 'svět beta2 (S-JTSK EPSG:5514)', 'E0': crs.E0, 'N0': crs.N0, 'formula': 'x = E - E0, z = -(N - N0)'},
        'model': 'v = c0 + c1*a + c2*b (+ c3*a*a + c4*a*b + c5*b*b u quad); a, b = vstup v metrech',
        'use': 'quad',
        'fit_grid': {'n': 81, 'range_m': [-M, M]},
        'affine': res['affine'], 'quad': res['quad'],
        'rotation_deg': round(rot, 4), 'scale': round(scale, 7),
        'checkpoints': chk,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('legacy_xform: afinní reziduum max %.3f m (rms %.3f), kvadratické max %.4f m, natočení %.3f°, měřítko %.6f'
          % (res['affine']['residual_m']['max'], res['affine']['residual_m']['rms'], res['quad']['residual_m']['max'], rot, scale))
    print('zapsáno', os.path.relpath(OUT, crs.ROOT))
    return out


if __name__ == '__main__':
    build()
