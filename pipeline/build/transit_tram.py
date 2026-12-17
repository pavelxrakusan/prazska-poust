"""Tramvaje (tvary, zastávky, intervaly) a autobusy (jen počty linek a zastávek na sektor) z PID GTFS.

build(G, sectors) -> (tram, bus, tram_hops) pro tram.json, bus.json a graf.
"""
import os
import statistics
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import transit_geo as geo  # noqa: E402
from pipeline.build import transit_metro as M  # noqa: E402
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402

SHAPE_EPS = 2.0   # m: zjednodušení tvaru tramvaje


def stop_world(stops, sid):
    s = stops[sid]
    x, z = crs.lonlat_to_world(s['lon'], s['lat'])
    return float(x), float(z)


def build_tram(G, sectors):
    st = G['stops']
    routes = {rid: r for rid, r in G['routes'].items() if r['type'] == 0}
    lines, hops = [], []
    for rid, r in sorted(routes.items(), key=lambda kv: (kv[1]['night'], int(kv[1]['short']))):
        trips = {t: v for t, v in G['trips'].items() if v['route'] == rid and 'pracovni' in v['days'] and t in G['times']}
        if not trips:
            continue
        best = {}
        for tid, tr in trips.items():
            n = len(G['times'][tid])
            if n > best.get(tr['dir'], (0, None))[0]:
                best[tr['dir']] = (n, tid)
        shape_cnt = Counter(v['shape'] for v in trips.values() if v['dir'] == sorted(best)[0] and v['shape'] in G['shapes'])
        sid_shape = shape_cnt.most_common(1)[0][0]
        lo = np.asarray(G['shapes'][sid_shape], dtype=np.float64)
        x, z = crs.lonlat_to_world(lo[:, 0], lo[:, 1])
        shp = np.stack([x, z], axis=1)
        shp = geo.simplify_xy(shp, SHAPE_EPS)
        d0 = sorted(best)[0]
        tid0 = best[d0][1]
        rows0 = G['times'][tid0]
        stops = []
        for _, sid, arr, dep in rows0:
            x, z = stop_world(st, sid)
            stops.append({'id': sid, 'name': st[sid]['name'], 'x': round(x, 1), 'z': round(z, 1)})
        sec = sectors.locate([[s['x'], s['z']] for s in stops])
        for s, i in zip(stops, sec):
            s['sector'] = sectors.list[i]['code'] if i >= 0 else None
        # intervaly z jedné prostřední zastávky (podle směru)
        by_dir = {}
        refs = []
        for d, (_, tid) in best.items():
            rws = G['times'][tid]
            cnt = Counter(sid for t2, tr in trips.items() if tr['dir'] == d for _, sid, _, _ in G['times'][t2])
            top = max(cnt.values())
            # zastávka, kterou projíždí nejvíc jízd směru (nejblíž středu reprezentativní jízdy)
            cand = [(abs(i - len(rws) // 2), sid) for i, (_, sid, _, _) in enumerate(rws) if cnt[sid] >= 0.9 * top]
            mid = min(cand)[1]
            refs.append(st[mid]['name'])
            by_dir[d] = sorted(dep for t2, tr in trips.items() if tr['dir'] == d
                               for _, sid, arr, dep in G['times'][t2] if sid == mid)
        midname = ' / '.join(refs)
        hw = M.headways(by_dir)
        # úseky mezi sektory (pro graf), z reprezentativních jízd obou směrů
        for d, (_, tid) in best.items():
            rows = G['times'][tid]
            ids = [x[1] for x in rows]
            xy = [stop_world(st, s) for s in ids]
            idx = sectors.locate(xy)
            last = None
            for k, (row, i) in enumerate(zip(rows, idx)):
                if i < 0:
                    continue
                if last is not None and i != last[0]:
                    hops.append({'route': r['short'], 'a': sectors.list[last[0]]['code'], 'b': sectors.list[i]['code'],
                                 'time_s': row[2] - last[1], 'night': r['night'], 'interval_s': hw['spicka']['interval_s']})
                last = (int(i), row[3])
        cl = geo.cumlen(shp)
        lines.append({
            'id': r['short'], 'name': r['long'], 'color': '#' + r['color'], 'night': r['night'],
            'headsigns': sorted({tr['head'] for tr in trips.values()}),
            'length_m': round(float(cl[-1]), 1), 'trips_workday': len(trips),
            'run_time_s': rows0[-1][2] - rows0[0][3], 'stops': stops,
            'headway_ref_stop': midname,
            'interval_spicka_s': hw['spicka']['interval_s'], 'interval_sedlo_s': hw['sedlo']['interval_s'],
            'interval_vecer_s': hw['vecer']['interval_s'], 'interval_noc_s': hw['noc']['interval_s'],
            'shape': [[round(float(a), 1), round(float(b), 1)] for a, b in shp]})
    by_sec = {}
    for ln in lines:
        for s in ln['stops']:
            if s['sector']:
                e = by_sec.setdefault(s['sector'], {'stops': set(), 'lines': set()})
                e['stops'].add(s['id'])
                e['lines'].add(ln['id'])
    by_sector = {k: {'stops': len(v['stops']), 'lines': sorted(v['lines'])} for k, v in sorted(by_sec.items())}
    return {'lines': lines, 'by_sector': by_sector}, hops


def build_bus(G, sectors):
    st = G['stops']
    routes = G['routes']
    stop_sec = {}
    ids = sorted({s for ss in G['route_stops'].values() for s in ss})
    xy = np.array([stop_world(st, s) for s in ids])
    idx = sectors.locate(xy)
    for s, i in zip(ids, idx):
        stop_sec[s] = int(i)
    by = {}
    for rid, ss in G['route_stops'].items():
        r = routes[rid]
        for s in ss:
            i = stop_sec.get(s, -1)
            if i < 0:
                continue
            e = by.setdefault(i, {'stops': set(), 'city': set(), 'regional': set(), 'night': set(), 'trolley': set()})
            e['stops'].add(s)
            if r['type'] == 11:
                e['trolley'].add(r['short'])
            elif r['night']:
                e['night'].add(r['short'])
            elif r['regional']:
                e['regional'].add(r['short'])
            else:
                e['city'].add(r['short'])
    out = {}
    for i, e in sorted(by.items()):
        out[sectors.list[i]['code']] = {'stops': len(e['stops']), 'lines_city': len(e['city']),
                                        'lines_regional': len(e['regional']), 'lines_night': len(e['night']),
                                        'lines_trolley': len(e['trolley'])}
    tot = Counter()
    for v in out.values():
        for k, x in v.items():
            tot[k] += x
    return {'by_sector': out, 'totals': dict(tot),
            'routes_total': {'bus': sum(1 for r in routes.values() if r['type'] == 3),
                             'trolley': sum(1 for r in routes.values() if r['type'] == 11)}}


def hop_graph(hops):
    """Úseky tramvají mezi sousedními sektory -> {(a,b): {lines, time_s, interval_s}} (a<b)."""
    agg = {}
    for h in hops:
        if h['night']:
            continue
        k = tuple(sorted((h['a'], h['b'])))
        e = agg.setdefault(k, {'lines': {}, 'times': []})
        e['lines'].setdefault(h['route'], h['interval_s'])
        e['times'].append(h['time_s'])
    out = []
    for (a, b), e in sorted(agg.items()):
        freq = sum(3600.0 / v for v in e['lines'].values() if v)
        out.append({'a': a, 'b': b, 'lines': sorted(e['lines'], key=lambda s: int(s)), 'n_lines': len(e['lines']),
                    'interval_s': round(3600.0 / freq) if freq else None,
                    'time_s': round(statistics.median(e['times']))})
    return out
