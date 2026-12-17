"""Testy dat dopravy beta2 (metro A/B/C, trasa D, tramvaje, autobusy, graf). Spuštění v pp-dev:
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/tests/test_transit.py
Data vyrábí pipeline/build/transit.py do beta2/data/transit/."""
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import transit_geo as geo  # noqa: E402
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402

DATA = os.path.join(crs.ROOT, 'beta2', 'data', 'transit')
_c = {}


def J(name):
    if name not in _c:
        _c[name] = json.load(open(os.path.join(DATA, name), encoding='utf8'))
    return _c[name]


def terrain():
    if 'T' not in _c:
        _c['T'] = geo.Terrain()
        _c['S'] = geo.Sectors()
    return _c['T'], _c['S']


def test_manifest():
    man = J('manifest.json')
    for name, f in man['files'].items():
        p = os.path.join(DATA, name)
        assert os.path.getsize(p) == f['bytes'], name
        assert hashlib.sha256(open(p, 'rb').read()).hexdigest() == f['sha256'], name
    assert 'ROPID' in ' '.join(J('metro.json')['attribution']) and 'CC BY 4.0' in ' '.join(J('metro.json')['attribution'])
    assert 'ODbL' in J('osm/metro_d.json')['license']
    assert os.path.exists(os.path.join(DATA, 'README.md'))
    print('  manifest, sha256 a atribuce v pořádku (%d souborů)' % len(man['files']))


def test_station_counts():
    m = J('metro.json')
    by = {L['id']: L for L in m['lines']}
    assert (len(by['A']['stations']), len(by['B']['stations']), len(by['C']['stations'])) == (17, 24, 20)
    assert len(m['stations']) == 58 and sum(len(L['stations']) for L in m['lines']) == 61
    assert sorted(s['name'] for s in m['stations'] if s['transfer']) == ['Florenc', 'Muzeum', 'Můstek']
    assert [s['name'] for s in m['stations'] if s['closed_in_gtfs']] == ['Flora']
    d = J('osm/metro_d.json')
    assert len(d['stations']) == 10 and d['stations'][0]['name'] == 'Náměstí Míru' and d['stations'][-1]['name'] == 'Depo Písnice'
    print('  A 17, B 24, C 20 (61 dvojic, 58 stanic, 3 přestupní, Flora bez zastavení v GTFS), D 10')


def test_stations_in_sectors():
    m = J('metro.json')
    t, S = terrain()
    known = {'Kačerov': 500119, 'Háje': 547034, 'Anděl': 500143, 'Zličín': 539899, 'Letňany': 547417, 'Můstek': 500054,
             'Černý Most': 547361, 'Depo Hostivař': 500224}
    pts = np.array([[s['x'], s['z']] for s in m['stations']])
    idx = S.locate(pts)
    assert (idx >= 0).all(), 'stanice mimo Prahu: %s' % [s['name'] for s, i in zip(m['stations'], idx) if i < 0]
    for s, i in zip(m['stations'], idx):
        assert S.list[i]['code'] == s['sector'], s['name']
        if s['name'] in known:
            assert s['sector'] == known[s['name']], (s['name'], s['sector'])
    assert {s['name']: s['sector'] for s in m['stations']}['Kačerov'] == 500119 and S.by_code[500119]['name'] == 'Praha 4'
    d = J('osm/metro_d.json')
    assert all(s['sector'] is not None for s in d['stations'])
    print('  všech 58 + 10 stanic v Praze, sektor sedí s polygonem (Kačerov = Praha 4)')


def test_axis_through_stations():
    m = J('metro.json')
    by = {s['id']: s for s in m['stations']}
    for L in m['lines']:
        ax = np.array([[a[0], a[1]] for a in L['axis']])
        cl = geo.cumlen(ax)
        for sid, ai in zip(L['stations'], L['station_axis']):
            s = by[sid]
            pl = [q for q in s['platforms'] if q['line'] == L['id']]
            assert pl, (L['id'], s['name'])
            for q in pl:   # nástupiště linky leží u osy
                dist = geo.project(ax, cl, np.array([q['x'], q['z']]))[1]
                assert dist < 30, (L['id'], s['name'], dist)
            cx = np.mean([q['x'] for q in pl]); cz = np.mean([q['z'] for q in pl])
            assert math.hypot(ax[ai][0] - cx, ax[ai][1] - cz) < 30, (L['id'], s['name'])
        # osa je souvislá: rozestup vrcholů do 60 m
        assert np.hypot(*np.diff(ax, axis=0).T).max() < 60
    d = J('osm/metro_d.json')
    ax = np.array([[a[0], a[1]] for a in d['axis']])
    cl = geo.cumlen(ax)
    for s in d['stations']:
        assert geo.project(ax, cl, np.array([s['x'], s['z']]))[1] < 30, s['name']
    print('  osy linek A, B, C, D prochází stanicemi (< 30 m), vrcholy po ≤ 60 m')


def _check_under(axis, name):
    t, _ = terrain()
    n = 0
    for a, b in zip(axis, axis[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        k = max(1, int(L // 10))
        for i in range(k + 1):
            f = i / k
            x, z = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
            y = a[2] + (b[2] - a[2]) * f
            h = t.h(x, z)
            if math.isnan(h):
                continue
            ma = a[3] if f < 0.5 else b[3]
            if a[3] == 0 and b[3] == 0:
                assert y < h, '%s: tunel nad terénem %.1f >= %.1f na (%.0f,%.0f)' % (name, y, h, x, z)
                n += 1
            elif a[3] == 2 and b[3] == 2:
                assert y > h - 0.5, '%s: most pod terénem' % name
            assert -80 < y - h < 60, '%s: výška mimo rozumný rozsah (%.1f)' % (name, y - h)
    return n


def test_tunnels_below_terrain():
    m = J('metro.json')
    tot = 0
    for L in m['lines']:
        tot += _check_under(L['axis'], L['id'])
        modes = {a[3] for a in L['axis']}
        assert 0 in modes
    # známé povrchové a mostní úseky: A u Depa Hostivař, C přes Nuselský most, B Černý Most
    by = {L['id']: L for L in m['lines']}
    assert any(a[3] == 1 for a in by['A']['axis']), 'A: chybí povrchový úsek u Depa'
    assert any(a[3] == 2 for a in by['C']['axis']), 'C: chybí most (Nuselský)'
    assert any(a[3] in (1, 2) for a in by['B']['axis']), 'B: chybí povrchový úsek'
    tot += _check_under(J('osm/metro_d.json')['axis'], 'D')
    print('  tunely pod terénem (%d vzorků po 10 m), povrchové/mostní úseky A, B, C přítomny' % tot)


def test_depths_and_times():
    m = J('metro.json')
    by = {s['name']: s for s in m['stations']}
    assert by['Náměstí Míru']['depth_m'] == 53.0 and by['Náměstí Míru']['depth_src'] == 'cs.wikipedia'
    assert by['Kačerov']['depth_m'] == 10.0
    assert by['Florenc']['by_line']['B']['depth_m'] == 39.0 and by['Florenc']['by_line']['C']['depth_m'] == 9.35
    assert all(s['depth_m'] is not None for s in m['stations'])
    for L in m['lines']:
        assert all(sg['time_s'] and 20 <= sg['time_s'] <= 250 for sg in L['segments']), L['id']
    lens = {L['id']: L['length_m'] for L in m['lines']}
    assert 16500 < lens['A'] < 17600 and 25000 < lens['B'] < 26400 and 22000 < lens['C'] < 23000, lens
    runs = {L['id']: L['run_time_s'] for L in m['lines']}
    assert 1300 < runs['A'] < 1800 and 1700 < runs['B'] < 2200 and 1500 < runs['C'] < 1900, runs
    d = J('osm/metro_d.json')
    assert 10200 < d['length_m'] < 11000, d['length_m']
    print('  hloubky z Wikipedie (Nám. Míru 53 m), délky a jízdní doby v mezích:', lens, runs)


def test_headways():
    m = J('metro.json')
    by = {L['id']: L for L in m['lines']}
    for L in m['lines']:
        for day in ('pracovni', 'sobota', 'nedele'):
            h = L['headways']['dny'][day]
            assert h['spicka']['interval_s'] and h['sedlo']['interval_s'] and h['vecer']['interval_s']
            assert h['provoz_od_s'] < 6 * 3600 and h['provoz_do_s'] > 23.5 * 3600, (L['id'], day)
        w = L['headways']['dny']['pracovni']
        assert w['spicka_rano']['interval_s'] <= w['sedlo']['interval_s'] <= w['vecer']['interval_s'] <= w['noc']['interval_s'], L['id']
    c = by['C']['headways']['dny']['pracovni']['spicka_rano']['interval_s']
    assert 100 <= c <= 140, 'C ve špičce ~2 min, je %s s' % c
    assert 120 <= by['A']['headways']['dny']['pracovni']['spicka_rano']['interval_s'] <= 200
    assert by['C']['headways']['dny']['sobota']['sedlo']['interval_s'] >= 240
    print('  intervaly: C špička %d s; A/B/C sedlo %s' % (c, [by[x]['headways']['dny']['pracovni']['sedlo']['interval_s'] for x in 'ABC']))


def test_tram_bus():
    tr = J('tram.json')
    ids = {ln['id'] for ln in tr['lines']}
    assert len(tr['lines']) >= 30 and {'9', '22', '17'} <= ids, len(tr['lines'])
    for ln in tr['lines']:
        assert len(ln['shape']) > 3 and ln['stops'] and ln['length_m'] > 1000
        if not ln['night']:
            assert ln['interval_spicka_s'] and 120 <= ln["interval_spicka_s"] <= 2400, (ln['id'], ln['interval_spicka_s'])
    bus = J('bus.json')
    assert bus['totals']['stops'] > 3000 and bus['totals']['lines_city'] > 100
    assert len(bus['by_sector']) >= 55
    print('  tramvaje: %d linek, autobusy: %d zastávkových stojanů v %d sektorech' % (len(tr['lines']), bus['totals']['stops'], len(bus['by_sector'])))


def test_graph_connected():
    g = J('graph.json')
    ids = {n['id'] for n in g['nodes']}
    assert len(ids) == len(g['nodes']) == 125
    assert sum(1 for n in g['nodes'] if n['kind'] == 'sector') == 57
    for e in g['edges']:
        assert e['a'] in ids and e['b'] in ids, e

    def comps(planned):
        adj = {i: [] for i in ids if planned or not _planned(g, i)}
        for e in g['edges']:
            if not planned and e.get('planned'):
                continue
            if e['a'] in adj and e['b'] in adj:
                adj[e['a']].append(e['b'])
                adj[e['b']].append(e['a'])
        seen, st = set(), [next(iter(adj))]
        while st:
            u = st.pop()
            if u in seen:
                continue
            seen.add(u)
            st += adj[u]
        return len(seen), len(adj)

    a, b = comps(True)
    assert a == b, 'graf není souvislý (%d z %d)' % (a, b)
    a, b = comps(False)
    assert a == b, 'graf bez plánované linky D není souvislý (%d z %d)' % (a, b)
    # hrany: sousednost MČ s odhadem silniční délky
    sec = [e for e in g['edges'] if e['type'] == 'border']
    assert len(sec) > 100 and all(e['road_m'] >= e['centroid_m'] for e in sec)
    # sousednost ze sectors.json je v grafu celá
    t, S = terrain()
    exp = {tuple(sorted((str(s['code']), str(n['code'])))) for s in S.list for n in s['neighbors']}
    assert exp == {tuple(sorted((e['a'], e['b']))) for e in sec}
    kinds = {e['type'] for e in g['edges']}
    assert {'border', 'metro', 'tram', 'access'} <= kinds
    print('  graf: %d uzlů, %d hran (%s), souvislý i bez linky D' % (len(g['nodes']), len(g['edges']), ', '.join(sorted(kinds))))


def _planned(g, i):
    for n in g['nodes']:
        if n['id'] == i:
            return n.get('planned', False)
    return False


TESTS = [test_manifest, test_station_counts, test_stations_in_sectors, test_axis_through_stations,
         test_tunnels_below_terrain, test_depths_and_times, test_headways, test_tram_bus, test_graph_connected]

if __name__ == '__main__':
    if not os.path.exists(os.path.join(DATA, 'manifest.json')):
        sys.exit('SELHALO: chybí beta2/data/transit/ (spusť pipeline/build/transit.py)')
    for f in TESTS:
        print('==', f.__name__)
        f()
    print('OK')
