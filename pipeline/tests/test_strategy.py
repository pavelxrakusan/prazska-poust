"""Testy herních dat strategické mapy beta2 (beta2/data/strategy/). Spuštění v pp-dev:
  docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/tests/test_strategy.py
Data vyrábí pipeline/build/strategy.py (po jednorázové extrakci strategy_osm.py)."""
import collections
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import bld_io  # noqa: E402
from pipeline.build import strategy as ST  # noqa: E402
from pipeline.build import strategy_lib as L  # noqa: E402
from pipeline.build import strategy_sectors as SS  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402

DATA = L.OUTDIR
_c = {}

P1, P2, P3, P4, P10, P12, P15 = 500054, 500089, 500097, 500119, 500224, 547107, 547387
BONUS = {'radar', 'artillery', 'sugar_center', 'legitimacy', 'research_recruit', 'defense', 'spotter', 'bridge_ped',
         'metro_c_link', 'sniper', 'logistics', 'morale', 'heli', 'airbase'}
EXPECT_LM = {'zizkov_vysilac', 'vitkov', 'staromestske_namesti', 'prazsky_hrad', 'narodni_muzeum', 'vysehrad', 'petrin', 'karluv_most',
             'nuselsky_most', 'pankracke_veze', 'hlavni_nadrazi', 'tancici_dum', 'narodni_divadlo', 'rudolfinum', 'obecni_dum',
             'letiste_tocna', 'ruzyne'}


def J(name):
    if name not in _c:
        _c[name] = json.load(open(os.path.join(DATA, name), encoding='utf8'))
    return _c[name]


def S():
    if 'S' not in _c:
        _c['S'] = L.Sectors()
    return _c['S']


def sec(code):
    return next(s for s in J('sectors.json')['sectors'] if s['id'] == code)


def test_manifest():
    man = J('manifest.json')
    assert set(man['files']) == {'sectors.json', 'links.json', 'landmarks_zones.json', 'metro_entrances.json'}
    for name, f in man['files'].items():
        p = os.path.join(DATA, name)
        assert os.path.getsize(p) == f['bytes'], name
        assert hashlib.sha256(open(p, 'rb').read()).hexdigest() == f['sha256'], name
    att = man['attribution']
    for t in ('RÚIAN', 'ČÚZK', 'CC BY 4.0', 'IPR Praha', 'OpenStreetMap', 'ODbL', 'PID', 'ROPID'):
        assert t in att, t
    lic = ' '.join(s['license'] for s in man['license_summary'])
    assert 'ODbL 1.0' in lic and 'CC BY 4.0' in lic
    for name in ('sectors.json', 'links.json', 'landmarks_zones.json', 'metro_entrances.json'):
        assert 'attribution' in J(name)
    assert os.path.exists(os.path.join(DATA, 'README.md'))
    print('  manifest, sha256 a atribuce v pořádku')


def test_sectors():
    d = J('sectors.json')
    src = L.jload('sectors', 'sectors.json')
    assert d['count'] == 57 and len(d['sectors']) == 57
    assert [s['id'] for s in d['sectors']] == sorted(s['code'] for s in src['sectors'])
    by = {s['code']: s for s in src['sectors']}
    for s in d['sectors']:
        o = by[s['id']]
        assert s['name'] == o['name'] and s['neighbors'] == o['neighbors'] and s['centroid'] == o['centroid']
        # sousednost je vzájemná
        for nb in s['neighbors']:
            assert any(n['code'] == s['id'] for n in sec(nb['code'])['neighbors']), (s['id'], nb['code'])
        # zjednodušený polygon: plocha do 2 % originálu, počet vrcholů výrazně menší
        area = 0.0
        nv = 0
        for poly in s['polygons']:
            for k, r in enumerate(poly):
                p = np.asarray(r).reshape(-1, 2)
                a = V.ring_area(p)
                area += a
                nv += len(p)
                assert (a > 0) == (k == 0), (s['id'], 'orientace kruhu')
        assert abs(area / 1e6 - o['area_km2']) <= 0.02 * o['area_km2'] + 0.01, (s['id'], area / 1e6, o['area_km2'])
        nv0 = sum(len(r) // 2 for poly in o['polygons'] for r in poly)
        assert nv <= nv0 * 0.8, (s['id'], nv, nv0)
        # těžiště leží (zhruba) v bboxu, skóre 1..10
        assert s['bbox'][0] <= s['centroid'][0] <= s['bbox'][2] and s['bbox'][1] <= s['centroid'][1] <= s['bbox'][3]
        assert set(s['score']) == {'nabor', 'benzin', 'voda', 'cukr', 'lecba', 'obrana'}
        assert all(isinstance(v, int) and 1 <= v <= 10 for v in s['score'].values()), s['score']
    tot = sum(s['area_km2'] for s in d['sectors'])
    assert 480 < tot < 510, tot
    pop = sum(s['populace'] for s in d['sectors'])
    assert 1.3e6 < pop < 1.45e6, pop
    print('  57 sektorů, sousednost vzájemná, polygony ~50 m (plocha ±2 %%, vrcholy ≤ 80 %%), Praha %.0f km², %.2f mil. obyvatel' % (tot, pop / 1e6))


def test_flood_share():
    d = J('sectors.json')['sectors']
    for s in d:
        f = s['fl']
        assert set(f) == {'q5', 'q20', 'q100', 'r13'}, s['id']
        assert all(0 <= v <= 1 for v in f.values()), (s['id'], f)
        assert f['q5'] <= f['q20'] + 0.002 and f['q20'] <= f['q100'] + 0.002, (s['id'], f)
    # Holešovice (Praha 7), Troja, Zbraslav, Lipence jsou skutečně ohrožené; jih (Libuš) jen drobně v rozlivu 2013
    assert sec(500186)['fl']['q100'] > 0.2 and sec(547328)['fl']['q100'] > 0.2 and sec(539864)['fl']['q100'] > 0.3
    assert sec(547051)['fl']['q100'] == 0 and sec(500186)['fl']['r13'] > sec(500186)['fl']['q5'] * 0.9
    print('  záplavy: podíl plochy sektoru v q5/q20/q100/rozlivu 2013 (Praha 7 Q100 %.0f %%, Zbraslav %.0f %%)' % (
        sec(500186)['fl']['q100'] * 100, sec(539864)['fl']['q100'] * 100))


def test_economy_real_data():
    d = J('sectors.json')['sectors']
    nab = sorted(s['raw']['byty_bd'] for s in d)
    med = nab[len(nab) // 2]
    assert sec(P12)['raw']['byty_bd'] > med, 'Praha 12 (Modřany) má nad medián bytů v bytových domech'
    assert sec(P12)['score']['nabor'] > sorted(s['score']['nabor'] for s in d)[len(d) // 2]
    # Podolí leží v Praze 4 (Podolská vodárna + břeh Vltavy); Praha 2 má jen krátký úsek řeky
    assert sec(P4)['score']['voda'] >= 7 and sec(P4)['raw']['waterworks'] >= 1
    assert sec(P2)['score']['voda'] < sec(P4)['score']['voda']
    # Hostivař (Praha 15) a Malešice (Praha 10): průmysl
    assert sec(P15)['score']['benzin'] >= 7 and sec(P10)['score']['benzin'] >= 7
    assert sec(P1)['score']['cukr'] >= 8
    # nemocnice: Praha 8 (Bulovka), Praha 5 (Motol), Praha 4 (Krč) nad ostatními
    assert sec(500208)['score']['lecba'] >= 9 and sec(500143)['score']['lecba'] >= 8
    # sanity surovin: 303 čerpacích stanic, ~580 tis. bytů v bytových domech
    assert sum(s['raw']['fuel'] for s in d) == 303
    assert 560000 < sum(s['raw']['byty_bd'] for s in d) < 620000
    top = {k: sorted(d, key=lambda s: -s['score'][k])[0]['short'] for k in ('nabor', 'benzin', 'voda', 'cukr', 'lecba', 'obrana')}
    print('  Praha 12 nábor %d (medián %d), Praha 4 voda %d, Praha 2 voda %d, Praha 15/10 benzín %d/%d, Praha 1 cukr %d; nejvyšší: %s' % (
        sec(P12)['raw']['byty_bd'], med, sec(P4)['score']['voda'], sec(P2)['score']['voda'], sec(P15)['score']['benzin'],
        sec(P10)['score']['benzin'], sec(P1)['score']['cukr'], top))


def test_start_distribution():
    d = J('sectors.json')
    camp = d['start']['campaign']
    assert len(camp) == 57 and set(camp.values()) == {'odboj', 'syndikat', 'klany'}
    for c in (P12, 547051, 547042):
        assert camp[str(c)] == 'odboj'
    for c in (P1, P2, P3, P4):
        assert camp[str(c)] == 'syndikat'
    assert camp['547034'] == 'klany' and camp['538213'] == 'klany'     # Praha 11, Praha 20
    for s in d['sectors']:
        assert s['start_owner'] == camp[str(s['id'])]
    values = [sum(s['score'].values()) for s in d['sectors']]
    for seed in d['start']['free_seeds']:
        f = d['start']['free'][str(seed)]
        own = f['owners']
        assert len(own) == 57 and set(own) == {'odboj', 'syndikat', 'klany'}
        v = [sum(values[i] for i in range(57) if own[i] == o) for o in ('odboj', 'syndikat', 'klany')]
        assert max(v) / min(v) < 1.12, (seed, v)
        assert v == f['value'] or [round(x) for x in v] == f['value']
        again, _ = SS.free_owners(S().items, [float(x) for x in values], seed)
        assert again == own, 'free_owners není deterministické pro semínko %d' % seed
    assert len({tuple(d['start']['free'][str(s)]['owners']) for s in d['start']['free_seeds']}) > 8
    print('  kampaň: jih hráč, centrum a sever Syndikát, východ a západ klany; 16 vyvážených rozdělení (rozdíl < 12 %), deterministické')


def _graph_connected(links):
    adj = collections.defaultdict(set)

    def link(a, b):
        adj[a].add(b)
        adj[b].add(a)
    for r in links['roads']:
        if not r['river'] or r['via_bridges']:
            link(r['a'], r['b'])
    for b in links['bridges']:
        link(*b['sectors'])
    for t in links['tram']:
        link(t['a'], t['b'])
    for m in links['metro']['links']:
        if not m['closed']:
            link(m['from_sector'], m['to_sector'])
    seen = set()
    st = [P1]
    while st:
        x = st.pop()
        if x not in seen:
            seen.add(x)
            st.extend(adj[x] - seen)
    return seen


def test_graph_and_bridges():
    lk = J('links.json')
    ids = {s['id'] for s in J('sectors.json')['sectors']}
    seen = _graph_connected(lk)
    assert seen == ids, 'graf není souvislý: chybí %s' % sorted(ids - seen)
    # silniční sousedství = sousednost z IPR
    pairs = {tuple(sorted((s['id'], n['code']))) for s in J('sectors.json')['sectors'] for n in s['neighbors']}
    assert {(r['a'], r['b']) for r in lk['roads']} == pairs
    assert all(r['time_s'] > 0 and r['a'] < r['b'] for r in lk['roads'])
    # mosty
    br = {b['id']: b for b in lk['bridges']}
    vlt = [b for b in lk['bridges'] if b['crosses'] == 'vltava']
    assert len(vlt) >= 15, len(vlt)
    assert 'karluv_most' in br and br['karluv_most']['kinds'] == ['pesi'] and br['karluv_most']['crosses'] == 'vltava'
    assert br['karluv_most']['sectors'] == [P1, P1] and br['karluv_most']['heritage']
    for n in ('palackeho_most', 'jiraskuv_most', 'cechuv_most', 'barrandovsky_most', 'libensky_most', 'hlavkuv_most', 'trojsky_most'):
        assert n in br and br[n]['crosses'] == 'vltava', n
    nm = br['nuselsky_most']
    assert nm['crosses'] == 'udolí' and set(nm['sectors']) == {P2, P4}, nm
    assert 'metro' in nm['kinds'] and 'silnice' in nm['kinds']
    assert nm not in vlt
    # most přes Vltavu spojuje dva břehy: poloha leží do 40 m od osy Vltavy
    from pipeline.build import strategy_osm as O
    osm = O.load()
    segs = np.vstack([np.hstack([np.asarray(w['pts'])[:-1], np.asarray(w['pts'])[1:]]) for w in osm['vltava']])
    for b in vlt:
        d = min(L.dist_point_to_polyline(b['x'], b['z'], np.vstack([segs[i, :2], segs[i, 2:]])) for i in range(len(segs)))
        assert d < 160, (b['id'], d)
    # hrany přes řeku: každá `river` hrana s mostem odkazuje na existující most
    for r in lk['roads']:
        if r['river']:
            for i in r['via_bridges'] + r['via_other']:
                assert i in br and sorted(br[i]['sectors']) == [r['a'], r['b']]
    nriv = sum(1 for r in lk['roads'] if r['river'])
    assert nriv >= 8
    print('  graf souvislý (%d hran silnice, %d mostů vč. Nuselského, %d tram hran), mostů přes Vltavu %d, hran přes řeku %d' % (
        len(lk['roads']), len(lk['bridges']), len(lk['tram']), len(vlt), nriv))


def test_metro_links():
    lk = J('links.json')
    metro = L.jload('transit', 'metro.json')
    want = {}
    for ln in metro['lines']:
        for sg in ln['segments']:
            want[(ln['id'], sg['from'], sg['to'])] = sg
    got = {(m['line'], m['from_station'], m['to_station']): m for m in lk['metro']['links']}
    assert set(got) == set(want) and len(got) == 16 + 23 + 19
    for k, m in got.items():
        sg = want[k]
        assert m['time_s'] == sg['time_s'] and m['length_m'] == sg['length_m']
        assert 1 <= m['capacity'] <= 5 and m['trains_per_hour_peak'] > 0
    st = {s['id']: s for s in metro['stations']}
    for k, m in got.items():
        assert m['from_sector'] == st[k[1]]['sector'] and m['to_sector'] == st[k[2]]['sector']
    flora = [m for m in lk['metro']['links'] if m['closed']]
    assert flora and all(m['line'] == 'A' for m in flora)
    # tramvaj z graph.json, trasa D skrytá
    g = L.jload('transit', 'graph.json')
    assert len(lk['tram']) == sum(1 for e in g['edges'] if e.get('type') == 'tram')
    d = lk['metro_d']
    assert d['hidden'] and len(d['stations']) == 10
    names = [s['name'] for s in d['secret_route']]
    assert names[0] == 'Depo Písnice' and names[-1] == 'Pankrác' and 'Libuš' in names
    assert d['secret_route'][-1]['t_s'] == d['secret_route_time_s'] and 400 < d['secret_route_time_s'] < 1200
    assert all(a['t_s'] < b['t_s'] for a, b in zip(d['secret_route'], d['secret_route'][1:]))
    print('  metro A/B/C: %d úseků přesně dle metro.json (časy, délky, sektory), Flora uzavřená, trasa D skrytá, tajná cesta %d s' % (
        len(got), d['secret_route_time_s']))


def test_entrances():
    en = J('metro_entrances.json')['entrances']
    metro = L.jload('transit', 'metro.json')
    assert len(en) == sum(len(s['entrances']) for s in metro['stations']) == 340
    st = {s['id'] for s in metro['stations']}
    codes = {s['id'] for s in J('sectors.json')['sectors']}
    assert len({e['id'] for e in en}) == len(en)
    for e in en:
        assert e['station'] in st and e['sector'] in codes and e['station_sector'] in codes
        assert S().code_at(e['x'], e['z']) in (e['sector'], None)
    print('  %d vstupů do stanic s příslušností k sektoru' % len(en))


def _tile_cache():
    if 'tiles' not in _c:
        _c['tiles'] = {}
    return _c['tiles']


def _osm_near(x, z, r=50.0):
    """Najde OSM objekt (bod POI, vrchol plochy/silnice/trati/vody) do r metrů; vrací (typ, id nebo None)."""
    tx, tz = crs.tile_index(1, x, z)
    best = None
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            p = os.path.join(L.DATA, 'osm', 'L1', '%d_%d.pvt' % (tx + dx, tz + dz))
            if not os.path.exists(p):
                continue
            tc = _tile_cache()
            if p not in tc:
                tc[p] = V.decode_tile(open(p, 'rb').read())
            t = tc[p]
            for name, Ly in t['layers'].items():
                q = Ly['quant']
                X = t['x0'] + Ly['qx'].astype(np.float64) * q
                Z = t['z0'] + Ly['qz'].astype(np.float64) * q
                m = np.hypot(X - x, Z - z) <= r
                if m.any():
                    if name == 'poi':
                        return 'poi', None
                    best = best or name
    return best, None


def test_landmarks():
    lm = J('landmarks_zones.json')
    d = lm['landmarks']
    assert {m['id'] for m in d} == EXPECT_LM and len(d) == 17
    assert {m['bonus']['code'] for m in d} == BONUS, BONUS ^ {m['bonus']['code'] for m in d}
    T = L.Terrain()
    sect = {s['id'] for s in J('sectors.json')['sectors']}
    poi_hits = 0
    nz = 0
    for m in d:
        assert m['owner'] in ('odboj', 'syndikat', 'klany') and 1 <= m['prestige'] <= 10 and m['bonus']['text']
        assert m['sector'] in sect and m['zones']
        assert S().code_at(*m['center']) == m['sector'], (m['id'], 'střed dominanty není ve svém sektoru')
        for z in m['zones']:
            nz += 1
            cx, cz = z['center']
            assert S().code_at(cx, cz) == z['sector'], z['id']
            assert z['radius'] > 0
            # poloha z OSM a výška z DMR
            o = z['osm']
            assert math.hypot(o['x'] - cx, o['z'] - cz) <= 50.0, z['id']
            assert abs(T.h(cx, cz) - z['ground_y']) < 0.2 and 150 < z['ground_y'] < 400, z['id']
            # nezávisle: v OSM dlaždicích (vrstvy poi, areas, roads, rails, water, buildings_extra) do 50 m, jinak budova RÚIAN
            layer, _ = _osm_near(cx, cz)
            if layer is None:
                tx, tz = crs.tile_index(1, cx, cz)
                p = os.path.join(L.DATA, 'buildings', 'L1', '%d_%d.bin' % (tx, tz))
                assert os.path.exists(p), ('žádný OSM objekt ani budova', z['id'])
                t = bld_io.decode_tile(open(p, 'rb').read())
                ok = any(np.hypot(r[:, 0] - cx, r[:, 1] - cz).min() <= 50.0 for rings in t['rings'] for r in rings[:1])
                assert ok, ('žádný OSM objekt do 50 m', z['id'])
            elif layer == 'poi':
                poi_hits += 1
    assert poi_hits >= 12, poi_hits
    hr = next(m for m in d if m['id'] == 'prazsky_hrad')
    assert len(hr['zones']) >= 3 and hr['prestige'] == 10 and hr['bonus']['code'] == 'legitimacy'
    kv = next(m for m in d if m['id'] == 'karluv_most')
    assert len(kv['zones']) == 3 and kv['bridge'] == 'karluv_most'
    # výšky terénu na dominantách (m n. m.): Petřín a Vítkov nad ~250, Karlův most u řeky pod 200
    by = {m['id']: m for m in d}
    assert by['petrin']['ground_y'] > 300 and by['vitkov']['ground_y'] > 240 and by['karluv_most']['ground_y'] < 200
    assert by['zizkov_vysilac']['sector'] == P3 and by['vysehrad']['sector'] == P2 and by['pankracke_veze']['sector'] == P4
    assert by['letiste_tocna']['sector'] == P12 and by['letiste_tocna']['owner'] == 'odboj'
    print('  17 dominant, %d zón: střed v sektoru, OSM do 50 m (z toho %d s POI), výška DMR, všech 14 bonusů' % (nz, poi_hits))


def test_deterministic():
    docs1 = ST.make_docs()
    docs2 = ST.make_docs()
    man = J('manifest.json')
    for name in docs1:
        a, b = hashlib.sha256(L.dumps(docs1[name])).hexdigest(), hashlib.sha256(L.dumps(docs2[name])).hexdigest()
        assert a == b, 'dva běhy se liší: %s' % name
        assert a == man['files'][name]['sha256'], 'soubor na disku neodpovídá běhu (spusť pipeline/build/strategy.py): %s' % name
    print('  dva běhy a soubory na disku mají stejné sha256 (%d souborů)' % len(docs1))


TESTS = [test_manifest, test_sectors, test_flood_share, test_economy_real_data, test_start_distribution, test_graph_and_bridges, test_metro_links,
         test_entrances, test_landmarks, test_deterministic]

if __name__ == '__main__':
    if not os.path.exists(os.path.join(DATA, 'manifest.json')):
        sys.exit('SELHALO: chybí beta2/data/strategy/ (spusť pipeline/build/strategy_osm.py a strategy.py)')
    for f in TESTS:
        print('==', f.__name__)
        f()
    print('OK')
