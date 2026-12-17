"""Výřez PID GTFS pro dopravu beta2 (metro A/B/C, tramvaje, počty autobusů) do mezipaměti .cache/beta2/transit_src/.

GTFS ZIP je v .cache/beta2/gtfs/PID_GTFS.zip (stáhne pipeline/fetch/gtfs.py). stop_times.txt (148 MB) a shapes.txt
(134 MB) se čtou proudově. Výsledek (pickle) se použije příště, dokud se nezmění sha256 ZIPu nebo vybrané dny.

Typické dny (mají platné jízdní řády, mimo svátky): pracovní úterý, sobota, neděle.
"""
import csv
import hashlib
import io
import os
import pickle
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402

ZIP = os.path.join(crs.ROOT, '.cache', 'beta2', 'gtfs', 'PID_GTFS.zip')
CACHE = os.path.join(crs.ROOT, '.cache', 'beta2', 'transit_src', 'gtfs_extract.pkl')
DAYS = {'pracovni': '20261222', 'sobota': '20261219', 'nedele': '20261220'}   # út, so, ne
WEEKDAY = {'pracovni': 'tuesday', 'sobota': 'saturday', 'nedele': 'sunday'}


def rows(z, name):
    with z.open(name) as f:
        r = csv.reader(io.TextIOWrapper(f, encoding='utf-8-sig', newline=''))
        head = next(r)
        ix = {h: i for i, h in enumerate(head)}
        yield ix
        for row in r:
            yield row


def hms(s):
    h, m, sec = s.split(':')
    return int(h) * 3600 + int(m) * 60 + int(sec)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def active_services(z):
    act = {k: set() for k in DAYS}
    it = rows(z, 'calendar.txt')
    ix = next(it)
    for r in it:
        for k, ds in DAYS.items():
            if r[ix['start_date']] <= ds <= r[ix['end_date']] and r[ix[WEEKDAY[k]]] == '1':
                act[k].add(r[ix['service_id']])
    it = rows(z, 'calendar_dates.txt')
    ix = next(it)
    for r in it:
        for k, ds in DAYS.items():
            if r[ix['date']] == ds:
                (act[k].add if r[ix['exception_type']] == '1' else act[k].discard)(r[ix['service_id']])
    return act


def extract(force=False):
    digest = sha256(ZIP)
    if not force and os.path.exists(CACHE):
        d = pickle.load(open(CACHE, 'rb'))
        if d.get('zip_sha256') == digest and d.get('days') == DAYS:
            return d
    z = zipfile.ZipFile(ZIP)
    act = active_services(z)
    # ---- trasy
    routes = {}
    it = rows(z, 'routes.txt')
    ix = next(it)
    for r in it:
        routes[r[ix['route_id']]] = {
            'short': r[ix['route_short_name']], 'long': r[ix['route_long_name']], 'type': int(r[ix['route_type']]),
            'color': r[ix['route_color']], 'text_color': r[ix['route_text_color']],
            'night': r[ix['is_night']] == '1', 'regional': r[ix['is_regional']] == '1'}
    # ---- jízdy: metro (všechny dny), tramvaje (pracovní den)
    trips = {}
    it = rows(z, 'trips.txt')
    ix = next(it)
    for r in it:
        rid = r[ix['route_id']]
        rt = routes.get(rid, {}).get('type')
        if rt not in (0, 1):
            continue
        sv = r[ix['service_id']]
        days = frozenset(k for k in DAYS if sv in act[k])
        if rt == 0 and 'pracovni' not in days:
            continue
        if not days:
            continue
        trips[r[ix['trip_id']]] = {'route': rid, 'dir': r[ix['direction_id']], 'head': r[ix['trip_headsign']],
                                   'shape': r[ix['shape_id']], 'days': days}
    # ---- stop_times
    times = {}
    it = rows(z, 'stop_times.txt')
    ix = next(it)
    ti, si, sq, ar, dp = ix['trip_id'], ix['stop_id'], ix['stop_sequence'], ix['arrival_time'], ix['departure_time']
    for r in it:
        t = r[ti]
        if t in trips:
            times.setdefault(t, []).append((int(r[sq]), r[si], hms(r[ar]), hms(r[dp])))
    for t in times.values():
        t.sort()
    # ---- tvary
    need = {t['shape'] for t in trips.values()}
    shapes = {}
    it = rows(z, 'shapes.txt')
    ix = next(it)
    hi, la, lo, sqi = ix['shape_id'], ix['shape_pt_lat'], ix['shape_pt_lon'], ix['shape_pt_sequence']
    for r in it:
        if r[hi] in need:
            shapes.setdefault(r[hi], []).append((int(r[sqi]), float(r[lo]), float(r[la])))
    for k in shapes:
        shapes[k].sort()
        shapes[k] = [(lo_, la_) for _, lo_, la_ in shapes[k]]
    # ---- zastávky
    stops = {}
    it = rows(z, 'stops.txt')
    ix = next(it)
    for r in it:
        stops[r[ix['stop_id']]] = {
            'name': r[ix['stop_name']], 'lat': float(r[ix['stop_lat']]), 'lon': float(r[ix['stop_lon']]),
            'lt': r[ix['location_type']], 'parent': r[ix['parent_station']], 'level': r[ix['level_id']],
            'code': r[ix['platform_code']], 'wc': r[ix['wheelchair_boarding']]}
    levels = {}
    it = rows(z, 'levels.txt')
    ix = next(it)
    for r in it:
        levels[r[ix['level_id']]] = {'index': float(r[ix['level_index']]), 'name': r[ix['level_name']]}
    # ---- autobusy: zastávky podle tras
    route_stops = {}
    it = rows(z, 'route_stops.txt')
    ix = next(it)
    for r in it:
        rt = routes.get(r[ix['route_id']], {}).get('type')
        if rt in (3, 11):
            route_stops.setdefault(r[ix['route_id']], set()).add(r[ix['stop_id']])
    d = {'zip_sha256': digest, 'days': DAYS, 'active_counts': {k: len(v) for k, v in act.items()},
         'routes': routes, 'trips': trips, 'times': times, 'shapes': shapes, 'stops': stops, 'levels': levels,
         'route_stops': route_stops}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    pickle.dump(d, open(CACHE, 'wb'), protocol=4)
    return d


if __name__ == '__main__':
    d = extract(force='--force' in sys.argv)
    print('jízd:', len(d['trips']), 'se stop_times:', len(d['times']), 'tvarů:', len(d['shapes']), 'zastávek:', len(d['stops']),
          'aktivních služeb:', d['active_counts'])
