"""Strategická mapa: zóny dominant (poloha z OSM, výška z DMR 5G, sektor z IPR)."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import strategy_data as D  # noqa: E402
import numpy as np  # noqa: E402

POLY_MIN_M2 = 3000.0      # polygon zóny se přikládá jen u ploch aspoň takto velkých
POLY_MAX_PTS = 120


def _flat(poly):
    return [round(v, 1) for p in poly for v in p]


def _cross(a, b):
    """Průsečík dvou lomených čar (první nalezený; sdílený uzel = jeho poloha)."""
    for i in range(len(a) - 1):
        (x1, z1), (x2, z2) = a[i], a[i + 1]
        for j in range(len(b) - 1):
            (x3, z3), (x4, z4) = b[j], b[j + 1]
            d = (x2 - x1) * (z4 - z3) - (z2 - z1) * (x4 - x3)
            if abs(d) < 1e-9:
                continue
            t = ((x3 - x1) * (z4 - z3) - (z3 - z1) * (x4 - x3)) / d
            u = ((x3 - x1) * (z2 - z1) - (z3 - z1) * (x2 - x1)) / d
            if -1e-6 <= t <= 1 + 1e-6 and -1e-6 <= u <= 1 + 1e-6:
                return round(x1 + t * (x2 - x1), 1), round(z1 + t * (z2 - z1), 1)
    raise SystemExit('ranveje se neprotínají')


def build(S, T, osm):
    out = []
    for lm in D.LANDMARKS:
        zones = []
        for zdef in lm['zones']:
            zid, zname, ref, osm_name, radius = zdef[:5]
            o = osm['landmarks'][ref]
            x, z = o['x'], o['z']
            if len(zdef) > 5:   # střed = průsečík čar dvou ranvejí
                x, z = _cross(o['line'], osm['landmarks'][zdef[5]['cross']]['line'])
            si = S.exact(x, z)
            if si < 0:
                si = int(S.label(x, z)[0])
            zone = dict(id='%s.%s' % (lm['id'], zid), name=zname, center=[x, z], radius=radius,
                        ground_y=round(T.h(x, z), 1), sector=S.codes[si],
                        osm=dict(ref=ref, name=o['name'], x=x, z=z, wikidata=o['tags'].get('wikidata')))
            if o.get('area_m2', 0) >= POLY_MIN_M2 and len(o.get('poly', [])) >= 3:
                p = o['poly']
                step = max(1, int(math.ceil(len(p) / POLY_MAX_PTS)))
                zone['polygon'] = _flat(p[::step])
            zones.append(zone)
        main = zones[0]
        reach = max(math.hypot(z['center'][0] - main['center'][0], z['center'][1] - main['center'][1]) + z['radius'] for z in zones)
        item = dict(id=lm['id'], name=lm['name'], sector=main['sector'], center=main['center'], ground_y=main['ground_y'],
                    radius=round(reach), owner=lm['owner'], prestige=lm['prestige'], capture_s=20 + 6 * lm['prestige'],
                    bonus=lm['bonus'], zones=zones)
        if lm.get('height_m'):
            item['height_m'] = lm['height_m']
        if lm['id'] in ('karluv_most', 'nuselsky_most'):
            item['bridge'] = lm['id']
        out.append(item)
    return out
