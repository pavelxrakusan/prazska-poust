"""Společná geometrie pro fáze 5: souřadnice mapy <-> S-JTSK (EPSG:5514). Konstanty z tools/build8.py."""
import math, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '.cache', 'pylib'))
from pyproj import Transformer
lat0, lon0 = 49.986, 14.4255
KX = 111320 * math.cos(math.radians(lat0)); KZ = 110574
CX, CZ, HALF = -200.0, -150.0, 4000.0
UA = 'Mozilla/5.0 (compatible; generic-map-data-client)'
_t = Transformer.from_crs('EPSG:4326', 'EPSG:5514', always_xy=True)
_ti = Transformer.from_crs('EPSG:5514', 'EPSG:4326', always_xy=True)

def local_to_lonlat(x, z):
    return lon0 + (x + CX) / KX, lat0 - (z + CZ) / KZ

def local_to_sjtsk(x, z):
    """x, z numpy nebo skalár -> (X_east, Y_north) v S-JTSK (záporné hodnoty, ve smyslu GIS: east, north)."""
    lon, lat = local_to_lonlat(x, z)
    return _t.transform(lon, lat)

def sjtsk_to_local(e, n):
    lon, lat = _ti.transform(e, n)
    return (lon - lon0) * KX - CX, -(lat - lat0) * KZ - CZ
