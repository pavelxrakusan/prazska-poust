"""Graf strategické mapy: uzly = městské části + stanice metra, hrany = sousednost, metro, tramvaj, přístup ke stanici."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

ROAD_FACTOR = 1.3        # silniční vzdálenost ~ vzdušná vzdálenost těžišť x 1,3 (odhad)
ACCESS_TIME_S = 240      # odhad: cesta z těžiště sektoru do stanice a k nástupišti (s) - jen pro propojení grafu
ROAD_SPEED_MS = 11.0     # odhad průměrné rychlosti po silnici (m/s), jen pro orientační čas


def build(sectors, metro, metro_d, tram_hops, tram, bus):
    nodes, edges = [], []
    code = {s['code']: str(s['code']) for s in sectors.list}
    for s in sectors.list:
        c = str(s['code'])
        tb = tram['by_sector'].get(s['code']) or tram['by_sector'].get(c) or {}
        bb = bus['by_sector'].get(s['code']) or bus['by_sector'].get(c) or {}
        nodes.append({'id': c, 'kind': 'sector', 'name': s['name'], 'short': s['short'], 'x': s['centroid'][0], 'z': s['centroid'][1],
                      'area_km2': s['area_km2'], 'tram_stops': tb.get('stops', 0), 'tram_lines': tb.get('lines', []),
                      'bus': bb})
    cent = {str(s['code']): s['centroid'] for s in sectors.list}
    seen = set()
    for s in sectors.list:
        a = str(s['code'])
        for nb in s['neighbors']:
            b = str(nb['code'])
            k = tuple(sorted((a, b)))
            if k in seen:
                continue
            seen.add(k)
            d = math.hypot(cent[a][0] - cent[b][0], cent[a][1] - cent[b][1])
            road = d * ROAD_FACTOR
            edges.append({'a': k[0], 'b': k[1], 'type': 'border', 'border_m': nb['border_m'], 'centroid_m': round(d),
                          'road_m': round(road), 'road_time_s': round(road / ROAD_SPEED_MS), 'estimated': True})
    # metro A/B/C
    st_node = {}
    for s in metro['stations']:
        nodes.append({'id': s['id'], 'kind': 'metro', 'name': s['name'], 'lines': s['lines'], 'x': s['x'], 'z': s['z'],
                      'sector': str(s['sector']) if s['sector'] is not None else None, 'planned': False,
                      'closed': s['closed_in_gtfs']})
        st_node[s['id']] = s
    for L in metro['lines']:
        for sg in L['segments']:
            edges.append({'a': sg['from'], 'b': sg['to'], 'type': 'metro', 'line': L['id'], 'time_s': sg['time_s'],
                          'length_m': sg['length_m'], 'planned': False})
    # trasa D (plán)
    for s in metro_d['stations']:
        nodes.append({'id': s['id'], 'kind': 'metro', 'name': s['name'], 'lines': ['D'], 'x': s['x'], 'z': s['z'],
                      'sector': str(s['sector']) if s['sector'] is not None else None, 'planned': True, 'closed': False,
                      'status': s['status']})
    for sg in metro_d['segments']:
        edges.append({'a': sg['from'], 'b': sg['to'], 'type': 'metro', 'line': 'D', 'time_s': sg['time_s_estimated'],
                      'length_m': sg['length_m'], 'planned': True, 'status': sg['status'], 'estimated': True})
    for n in list(nodes):
        if n['kind'] == 'metro' and n['sector']:
            edges.append({'a': n['id'], 'b': n['sector'], 'type': 'access', 'time_s': ACCESS_TIME_S, 'planned': n['planned'],
                          'estimated': True})
    # tramvaje
    for h in tram_hops:
        edges.append({'a': h['a'], 'b': h['b'], 'type': 'tram', 'lines': h['lines'],
                      'n_lines': h['n_lines'], 'interval_s': h['interval_s'], 'time_s': h['time_s'], 'planned': False})
    for e in edges:
        e['a'], e['b'] = str(e['a']), str(e['b'])
    return {'nodes': nodes, 'edges': edges}
