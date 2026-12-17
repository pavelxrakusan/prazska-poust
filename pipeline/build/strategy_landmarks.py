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


def build(S, T, osm):
    out = []
    for lm in D.LANDMARKS:
        zones = []
        for zid, zname, ref, osm_name, radius in lm['zones']:
            o = osm['landmarks'][ref]
            x, z = o['x'], o['z']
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
