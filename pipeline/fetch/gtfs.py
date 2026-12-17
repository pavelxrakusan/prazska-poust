"""PID GTFS (ROPID, CC BY 4.0) -> .cache/beta2/gtfs/PID_GTFS.zip + metro.json (výřez metra) + source.json.

Zdroj: https://data.pid.cz/PID_GTFS.zip (denně ~4:30, jízdní řády 14 dní dopředu).
GTFS je ve WGS84; metro.json obsahuje navíc souřadnice E,N v EPSG:5514 (pyproj z pipeline.common.crs).
Do metro.json se zapíše: stanice metra (route_type 1; stop_id → nadřazená stanice, jméno, lon/lat, E/N), tvary linek
(shapes, jeden nejčastější shape_id na linku a směr, body i v 5514) a intervaly (headway) na prvním nástupišti
pracovního dne po hodinách.

  python pipeline/fetch/gtfs.py            # bbox se nepoužívá
"""
import csv
import datetime
import io
import json
import os
import sys
import zipfile
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net as N  # noqa: E402

URL = 'https://data.pid.cz/PID_GTFS.zip'
NAME = 'gtfs'


def rows(z, name):
    with z.open(name) as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding='utf-8-sig', newline='')):
            yield r


def hms(s):
    h, m, sec = s.split(':')
    return int(h) * 3600 + int(m) * 60 + int(sec)


def main():
    args = N.parse_args(__doc__)
    d = N.layer_dir(NAME)
    path = os.path.join(d, 'PID_GTFS.zip')
    if os.path.exists(path) and not args.force:
        N.log('cache:', path)
    else:
        if args.probe:
            N.log('probe: stáhnu až bez --probe')
            return
        N.log('stahuji', URL)
        body = N.http(URL, timeout=900)
        with open(path + '.tmp', 'wb') as f:
            f.write(body)
        os.replace(path + '.tmp', path)
    size = os.path.getsize(path)
    N.log('velikost ZIP:', size, 'B')
    sys.path.insert(0, N.ROOT)
    from pipeline.common import crs
    z = zipfile.ZipFile(path)
    names = {i.filename: i.file_size for i in z.infolist()}
    N.log('soubory:', names)

    routes = {r['route_id']: r for r in rows(z, 'routes.txt')}
    rtypes = Counter(r['route_type'] for r in routes.values())
    metro = {k: r for k, r in routes.items() if r['route_type'] == '1'}
    N.log('route_type:', dict(rtypes), 'metro linky:', [r['route_short_name'] for r in metro.values()])

    trips = {}
    shape_cnt = defaultdict(Counter)   # (route, direction) -> shape_id -> počet jízd
    for t in rows(z, 'trips.txt'):
        if t['route_id'] in metro:
            trips[t['trip_id']] = t
            shape_cnt[(t['route_id'], t.get('direction_id', ''))][t.get('shape_id', '')] += 1
    metro_shapes = {s for c in shape_cnt.values() for s in c}
    N.log('jízd metra:', len(trips), 'různých shape_id:', len(metro_shapes))

    # stop_times jen pro jízdy metra: zastávky + první odjezd jízdy
    stops_used = set()
    first_dep = {}   # trip -> (seq, dep)
    for st in rows(z, 'stop_times.txt'):
        tid = st['trip_id']
        if tid not in trips:
            continue
        stops_used.add(st['stop_id'])
        sq = int(st['stop_sequence'])
        if tid not in first_dep or sq < first_dep[tid][0]:
            first_dep[tid] = (sq, st['departure_time'], st['stop_id'])
    stops = {s['stop_id']: s for s in rows(z, 'stops.txt')}
    parents = {}
    for sid in stops_used:
        s = stops[sid]
        key = s.get('parent_station') or sid
        p = stops.get(key, s)
        parents.setdefault(key, {'name': p['stop_name'], 'lat': float(p['stop_lat']), 'lon': float(p['stop_lon']),
                                 'platform_stop_ids': [], 'lines': set()})
        parents[key]['platform_stop_ids'].append(sid)
    N.log('zastávek metra (nástupiště):', len(stops_used), 'stanic (nadřazených):', len(parents))
    stations = []
    for key, p in sorted(parents.items(), key=lambda kv: kv[1]['name']):
        e, n = crs.lonlat_to_sjtsk(p['lon'], p['lat'])
        stations.append({'id': key, 'name': p['name'], 'lon': p['lon'], 'lat': p['lat'],
                         'E': round(float(e), 1), 'N': round(float(n), 1), 'platform_stop_ids': p['platform_stop_ids']})

    # tvary
    shapes = defaultdict(list)
    for s in rows(z, 'shapes.txt'):
        if s['shape_id'] in metro_shapes:
            shapes[s['shape_id']].append((int(s['shape_pt_sequence']), float(s['shape_pt_lon']), float(s['shape_pt_lat'])))
    out_shapes = {}
    for (rid, dirn), c in shape_cnt.items():
        sid = c.most_common(1)[0][0]
        pts = sorted(shapes.get(sid, []))
        ee = []
        for _, lo, la in pts:
            e, n = crs.lonlat_to_sjtsk(lo, la)
            ee.append([round(float(e), 1), round(float(n), 1)])
        out_shapes['%s_%s' % (metro[rid]['route_short_name'], dirn)] = {'shape_id': sid, 'points_5514': ee, 'trips_with_shape': c[sid]}

    # aktivní služby v nejbližší pracovní den (úterý)
    today = datetime.date.today()
    day = today + datetime.timedelta(days=(1 - today.weekday()) % 7)
    ds = day.strftime('%Y%m%d')
    active = set()
    cal = {}
    try:
        for c in rows(z, 'calendar.txt'):
            cal[c['service_id']] = c
            if c['start_date'] <= ds <= c['end_date'] and c['tuesday'] == '1':
                active.add(c['service_id'])
    except KeyError:
        pass
    try:
        for c in rows(z, 'calendar_dates.txt'):
            if c['date'] == ds:
                (active.add if c['exception_type'] == '1' else active.discard)(c['service_id'])
    except KeyError:
        pass
    headways = {}
    for rid, r in metro.items():
        name = r['route_short_name']
        for dirn in ('0', '1'):
            deps = sorted(hms(first_dep[t][1]) for t, tr in trips.items()
                          if tr['route_id'] == rid and tr.get('direction_id', '') == dirn
                          and tr['service_id'] in active and t in first_dep
                          and 7 * 3600 <= hms(first_dep[t][1]) < 9 * 3600)
            gaps = [b - a for a, b in zip(deps, deps[1:])]
            headways['%s_%s' % (name, dirn)] = {
                'date': day.isoformat(), 'window': '07:00-09:00', 'departures': len(deps),
                'headway_s_min': min(gaps) if gaps else None, 'headway_s_max': max(gaps) if gaps else None,
                'headway_s_median': sorted(gaps)[len(gaps) // 2] if gaps else None,
            }
    N.write_json(os.path.join(d, 'metro.json'), {
        'note': 'Výřez metra z PID GTFS; souřadnice EPSG:5514 (E,N); intervaly z prvního odjezdu jízdy.',
        'routes': {k: r['route_short_name'] for k, r in metro.items()},
        'stations': stations, 'shapes': out_shapes, 'headways_workday_morning': headways})
    N.write_source(NAME, {
        'source': URL, 'license': 'CC BY 4.0 (PID/ROPID; uvést autora a změny)',
        'attribution': 'Data: Pražská integrovaná doprava (ROPID), CC BY 4.0, upraveno',
        'crs': 'GTFS ve WGS84 (EPSG:4326); metro.json navíc v EPSG:5514',
        'zip': N.file_info(path), 'zip_files': names, 'route_types': dict(rtypes),
        'metro': {'routes': [r['route_short_name'] for r in metro.values()], 'stations': len(stations),
                  'platform_stops': len(stops_used), 'trips': len(trips), 'shapes_distinct': len(metro_shapes),
                  'shape_pt_total': sum(len(v) for v in shapes.values())},
        'headways_workday_morning': headways,
    })
    N.log(json.dumps(headways, ensure_ascii=False))


if __name__ == '__main__':
    main()
