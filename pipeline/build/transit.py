"""Doprava beta2: metro A/B/C + D (ve výstavbě), tramvaje, autobusy, graf strategické mapy -> beta2/data/transit/.

Spuštění v pp-dev (z /work):
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/transit.py [--force]

Vstupy: .cache/beta2/gtfs/PID_GTFS.zip (CC BY 4.0), .cache/beta2/osm/Prag.osm.pbf (ODbL), beta2/data/terrain/ (DMR 5G),
beta2/data/sectors/sectors.json, hloubky stanic z cs.wikipedia (transit_depth.py, mezipaměť .cache/beta2/transit_src/).
Výstup: metro.json, osm/metro_d.json (ODbL), tram.json, bus.json, graph.json, manifest.json. Formát a atribuce: README.md.
"""
import datetime
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import transit_gtfs, transit_osm, transit_depth, transit_metro, transit_d, transit_tram, transit_graph  # noqa: E402
from pipeline.build import transit_geo as geo  # noqa: E402

OUT = os.path.join(crs.ROOT, 'beta2', 'data', 'transit')
ATTR_PID = 'Jízdní řády PID © ROPID, CC BY 4.0, upraveno (https://pid.cz/o-systemu/opendata/)'
ATTR_OSM = '© přispěvatelé OpenStreetMap, ODbL 1.0 (https://www.openstreetmap.org/copyright); extrakt BBBike „Prag“, upraveno'
ATTR_DMR = 'Výška terénu: DMR 5G © ČÚZK, CC BY 4.0'
ATTR_WIKI = 'Hloubky a typy stanic: cs.wikipedia.org (infobox článků o stanicích, údaje převzaté jako fakta)'
ATTR_SECTORS = 'Městské části: data base © IPR Praha, CC BY 4.0'


def write(name, obj, compact=True):
    path = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf8') as f:
        if compact:
            json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))
        else:
            json.dump(obj, f, ensure_ascii=False, indent=1)
    return path


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def main():
    force = '--force' in sys.argv
    G = transit_gtfs.extract(force=force)
    O = transit_osm.extract(force=force)
    depths = transit_depth.load()
    terrain = geo.Terrain()
    sectors = geo.Sectors()
    today = datetime.date.today().isoformat()

    metro = transit_metro.build(G, O, depths, terrain, sectors)
    metro_d = transit_d.build(O, terrain, sectors)
    tram, hops = transit_tram.build_tram(G, sectors)
    bus = transit_tram.build_bus(G, sectors)
    graph = transit_graph.build(sectors, metro, metro_d, transit_tram.hop_graph(hops), tram, bus)

    days = {k: '%s-%s-%s' % (v[:4], v[4:6], v[6:]) for k, v in transit_gtfs.DAYS.items()}
    common = {'format': 'beta2-transit', 'version': 1, 'crs': 'herní souřadnice beta2: x = E - E0, z = -(N - N0) (S-JTSK EPSG:5514, E0=-744000, N0=-1054000), 1 jednotka = 1 m; y = m n. m.',
              'generated': today}
    metro_out = dict(common, **{
        'attribution': [ATTR_PID, ATTR_DMR, ATTR_WIKI, ATTR_SECTORS,
                        'Režim osy (tunel/povrch/most) a krytí odvozeno i z OSM (ODbL): ' + ATTR_OSM],
        'license': 'CC BY 4.0 (PID, ČÚZK, IPR); pole „m“ osy a výška y odvozené z OSM podléhají ODbL 1.0',
        'gtfs': {'feed': 'https://data.pid.cz/PID_GTFS.zip', 'zip_sha256': G['zip_sha256'], 'typical_days': days},
        'axis_modes': {'0': 'tunel', '1': 'povrch', '2': 'most/estakáda'},
        'periods': {k: [[a / 3600.0, b / 3600.0] for a, b in w] for k, w in transit_metro.PERIODS.items()},
        'periods_note': 'okna v hodinách od půlnoci (24+ = po půlnoci); interval_s = průměr mediánů obou směrů',
        'lines': metro['lines'], 'stations': metro['stations']})
    metro_out['stations_count'] = len(metro['stations'])
    d_out = dict(common, **{
        'attribution': [ATTR_OSM, ATTR_DMR, ATTR_SECTORS, 'Stav výstavby: cs.wikipedia „Trasa D pražského metra“ (2026-12), ČT24, České noviny'],
        'license': 'ODbL 1.0 (OSM) + CC BY 4.0 (ČÚZK, IPR); stav výstavby jsou fakta z veřejných zdrojů',
        'axis_modes': {'0': 'tunel', '1': 'povrch', '2': 'most/estakáda'}}, **metro_d)
    tram_out = dict(common, **{'attribution': [ATTR_PID, ATTR_SECTORS], 'license': 'CC BY 4.0',
                               'day': days['pracovni'], 'periods_note': 'interval_*_s = průměr mediánů obou směrů na jedné zastávce (pracovní den)'}, **tram)
    bus_out = dict(common, **{'attribution': [ATTR_PID, ATTR_SECTORS], 'license': 'CC BY 4.0',
                              'note': 'jen počty (zastávkové stojany a linky, které mají v sektoru zastávku) – pro zásobování, bez tvarů'}, **bus)
    graph_out = dict(common, **{
        'attribution': [ATTR_PID, ATTR_SECTORS, 'Plánovaná linka D: OSM (ODbL), jen stanice a délky'],
        'license': 'CC BY 4.0; uzly/hrany linky D (planned: true) odvozeny z OSM (ODbL)',
        'estimates': {'road_m': 'vzdušná vzdálenost těžišť x %.1f' % transit_graph.ROAD_FACTOR,
                      'access': 'pevný čas %d s z těžiště sektoru do stanice' % transit_graph.ACCESS_TIME_S,
                      'road_time_s': 'road_m / %.0f m/s' % transit_graph.ROAD_SPEED_MS}}, **graph)
    files = {}
    for name, obj in (('metro.json', metro_out), ('osm/metro_d.json', d_out), ('tram.json', tram_out), ('bus.json', bus_out),
                      ('graph.json', graph_out)):
        p = write(name, obj)
        files[name] = {'bytes': os.path.getsize(p), 'sha256': sha(p)}
    man = dict(common, **{'files': files, 'counts': {
        'metro_lines': len(metro['lines']),
        'metro_stations': len(metro['stations']),
        'metro_station_line_pairs': sum(len(L['stations']) for L in metro['lines']),
        'd_stations': len(metro_d['stations']), 'tram_lines': len(tram['lines']),
        'graph_nodes': len(graph['nodes']), 'graph_edges': len(graph['edges'])}})
    write('manifest.json', man, compact=False)
    for k, v in files.items():
        print('%-18s %8d B' % (k, v['bytes']))
    print(json.dumps(man['counts'], ensure_ascii=False))


if __name__ == '__main__':
    main()
