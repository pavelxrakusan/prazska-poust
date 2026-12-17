"""Souřadnice beta2: S-JTSK (EPSG:5514) s pevným počátkem.

world_x = E - E0   (metry na východ)
world_z = -(N - N0) (metry na jih)
výška   = m n. m. (1 jednotka = 1 m)

E, N jsou souřadnice EPSG:5514 v pořadí (východ, sever) tak, jak je vrací pyproj s always_xy=True
(v ČR záporné; východ roste s x).
"""
import math
import os
import sys

# numpy/pyproj/scipy z lokální cache pro kontejner pp-dev (/work/.cache/pylib); na konec cesty, aby vyhrály nativní balíky
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(_ROOT, '.cache', 'pylib'))

import numpy as np  # noqa: E402
from pyproj import Transformer  # noqa: E402

ROOT = _ROOT

# Počátek světa: zaokrouhlený kilometr poblíž středu herní mapy Praha 12
# (střed mapy lon 14,4227 lat 49,9874 = E -744 224, N -1 054 057).
E0 = -744000.0
N0 = -1054000.0

# Obálka Prahy (lon/lat) + okraj ~1 km
PRAGUE_BBOX = (14.22, 49.94, 14.71, 50.18)   # lon_min, lat_min, lon_max, lat_max
MARGIN_LON = 0.0135
MARGIN_LAT = 0.009

# Domácí výřez (herní mapa 8 x 8 km kolem počátku): dlaždice L3 v rozsahu tx,tz = HOME_T0..HOME_T1 (včetně)
HOME_HALF = 4000.0

# Pyramida LOD: krok vzorků (m), počet buněk na dlaždici (vzorků na stranu = buněk + 1, 1 vzorek přesahu)
# Velikost dlaždice = krok * buněk. L0 20 m * 128 = 2560 m, L1 10 m * 128 = 1280 m, L2 4 m * 320 = 1280 m (stejné
# dlaždice jako L1), L3 2 m * 320 = 640 m. Všechny úrovně vznikají z jednoho zdroje (2 m), viz build/terrain.py.
LODS = {
    0: {'step': 20.0, 'cells': 128},
    1: {'step': 10.0, 'cells': 128},
    2: {'step': 4.0, 'cells': 320},
    3: {'step': 2.0, 'cells': 320},
}

# Kvantizace výšky: v = round((h - HEIGHT_OFFSET) / HEIGHT_QUANT), uint16
HEIGHT_OFFSET = 150.0
HEIGHT_QUANT = 0.05
NODATA_Q = 65535

_to5514 = Transformer.from_crs('EPSG:4326', 'EPSG:5514', always_xy=True)
_from5514 = Transformer.from_crs('EPSG:5514', 'EPSG:4326', always_xy=True)


def tile_size(lod):
    d = LODS[lod]
    return d['step'] * d['cells']


def lonlat_to_sjtsk(lon, lat):
    return _to5514.transform(lon, lat)


def sjtsk_to_lonlat(e, n):
    return _from5514.transform(e, n)


def sjtsk_to_world(e, n):
    return np.asarray(e) - E0, -(np.asarray(n) - N0)


def world_to_sjtsk(x, z):
    return np.asarray(x) + E0, N0 - np.asarray(z)


def lonlat_to_world(lon, lat):
    e, n = _to5514.transform(lon, lat)
    return sjtsk_to_world(e, n)


def world_to_lonlat(x, z):
    e, n = world_to_sjtsk(x, z)
    return _from5514.transform(e, n)


def tile_index(lod, x, z):
    """Index dlaždice (tx, tz) obsahující svět. bod (x, z). Dlaždice tx pokrývá [tx*T, (tx+1)*T]."""
    t = tile_size(lod)
    return int(math.floor(x / t)), int(math.floor(z / t))


def tile_origin(lod, tx, tz):
    t = tile_size(lod)
    return tx * t, tz * t


def tile_name(lod, tx, tz):
    return 'L%d/%d_%d.dem' % (lod, tx, tz)


def prague_polygon_world():
    """Čtyřúhelník obálky Prahy + okraj ve světových souřadnicích (hrany zhuštěné, 4 x 16 bodů)."""
    lo0, la0, lo1, la1 = PRAGUE_BBOX
    lo0 -= MARGIN_LON; lo1 += MARGIN_LON; la0 -= MARGIN_LAT; la1 += MARGIN_LAT
    k = np.linspace(0, 1, 17)[:-1]
    lons = np.concatenate([lo0 + (lo1 - lo0) * k, np.full(16, lo1), lo1 - (lo1 - lo0) * k, np.full(16, lo0)])
    lats = np.concatenate([np.full(16, la0), la0 + (la1 - la0) * k, np.full(16, la1), la1 - (la1 - la0) * k])
    x, z = lonlat_to_world(lons, lats)
    return np.stack([x, z], axis=1)


def _convex_overlap(poly, rect):
    """Překryv konvexního polygonu (N x 2) a AABB rect=(x0,z0,x1,z1) metodou dělicí osy."""
    x0, z0, x1, z1 = rect
    sq = np.array([[x0, z0], [x1, z0], [x1, z1], [x0, z1]])
    axes = [np.array([1.0, 0.0]), np.array([0.0, 1.0])]
    p = np.roll(poly, -1, axis=0) - poly
    for e in p:
        n = np.array([-e[1], e[0]])
        nn = np.hypot(*n)
        if nn > 0:
            axes.append(n / nn)
    for a in axes:
        pp = poly @ a
        ss = sq @ a
        if pp.max() < ss.min() or ss.max() < pp.min():
            return False
    return True


def tiles_intersecting_prague(lod):
    """Seznam (tx, tz) dlaždic LOD, které protínají obálku Prahy s okrajem."""
    poly = prague_polygon_world()
    t = tile_size(lod)
    tx0 = int(math.floor(poly[:, 0].min() / t)); tx1 = int(math.floor(poly[:, 0].max() / t))
    tz0 = int(math.floor(poly[:, 1].min() / t)); tz1 = int(math.floor(poly[:, 1].max() / t))
    out = []
    for tz in range(tz0, tz1 + 1):
        for tx in range(tx0, tx1 + 1):
            if _convex_overlap(poly, (tx * t, tz * t, (tx + 1) * t, (tz + 1) * t)):
                out.append((tx, tz))
    return out


def home_tiles():
    """Dlaždice L3 pokrývající domácí výřez [-HOME_HALF, HOME_HALF]^2."""
    t = tile_size(3)
    a = int(math.floor(-HOME_HALF / t)); b = int(math.floor((HOME_HALF - 1e-9) / t))
    return [(tx, tz) for tz in range(a, b + 1) for tx in range(a, b + 1)]
