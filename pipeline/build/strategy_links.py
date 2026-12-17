"""Strategická mapa: hrany grafu (silnice, mosty, metro, trasa D, tramvaje) a vstupy do metra."""
import math
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import strategy_lib as L  # noqa: E402
import numpy as np  # noqa: E402

ROAD_SPEED = 11.0        # m/s, stejný odhad jako transit/graph.json
ROAD_FACTOR = 1.3
PED_HW = {'pedestrian', 'footway', 'path', 'cycleway', 'steps'}
CLUSTER_M = 130.0        # úseky mostu do této vzdálenosti průsečíků s Vltavou jsou jeden most
SIDE_SHIFT_M = 30.0      # o kolik za konec mostu se hledá sektor břehu
VALLEY = [dict(osm_ways=[4083705, 115927375], name='Nuselský most', crosses='udolí')]


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii').lower()
    return re.sub(r'[^a-z0-9]+', '_', s).strip('_')


def kind_of(b):
    if b['rw'] == 'tram':
        return 'tram'
    if b['rw'] == 'subway':
        return 'metro'
    if b['rw']:
        return 'zeleznice'
    if b['hw'] in PED_HW:
        return 'pesi'
    return 'silnice'


def river_crossings(osm):
    """Pro každý most protínající osu Vltavy: (index mostu, bod průsečíku, tečna řeky)."""
    segs = []
    for w in osm['vltava']:
        p = np.asarray(w['pts'], dtype=np.float64)
        segs.append(np.hstack([p[:-1], p[1:]]))
    A = np.vstack(segs)
    amin = np.minimum(A[:, [0, 2]].min(axis=1), 1e18)
    out = []
    for bi, b in enumerate(osm['bridges']):
        p = np.asarray(b['pts'], dtype=np.float64)
        if len(p) < 2:
            continue
        lo, hi = p.min(axis=0) - 5, p.max(axis=0) + 5
        m = (A[:, [0, 2]].max(axis=1) >= lo[0]) & (A[:, [0, 2]].min(axis=1) <= hi[0]) & \
            (A[:, [1, 3]].max(axis=1) >= lo[1]) & (A[:, [1, 3]].min(axis=1) <= hi[1])
        if not m.any():
            continue
        Aa = A[m]
        found = None
        for k in range(len(p) - 1):
            a, bq = p[k], p[k + 1]
            r = bq - a
            s = Aa[:, 2:] - Aa[:, :2]
            den = r[0] * s[:, 1] - r[1] * s[:, 0]
            ok = den != 0
            ap = Aa[:, :2] - a
            with np.errstate(divide='ignore', invalid='ignore'):
                t = (ap[:, 0] * s[:, 1] - ap[:, 1] * s[:, 0]) / den
                u = (ap[:, 0] * r[1] - ap[:, 1] * r[0]) / den
            hit = ok & (t >= 0) & (t <= 1) & (u >= 0) & (u <= 1)
            if hit.any():
                j = int(np.argmax(hit))
                pt = a + t[j] * r
                tan = s[j] / (np.hypot(*s[j]) or 1.0)
                found = (pt, tan)
                break
        if found:
            out.append((bi, found[0], found[1]))
    return out, A


def cluster_bridges(osm, crossings):
    """Sloučí úseky téhož mostu (stejné jméno nebo bez jména, průsečíky do 130 m)."""
    n = len(crossings)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            bi, bj = osm['bridges'][crossings[i][0]], osm['bridges'][crossings[j][0]]
            if math.hypot(*(crossings[i][1] - crossings[j][1])) > CLUSTER_M:
                continue
            ni, nj = bi['name'], bj['name']
            if ni and nj and ni != nj:
                continue
            parent[find(i)] = find(j)
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def bridges(S, osm):
    """Mosty přes Vltavu + údolní mosty. -> seznam dict (seřazeno podle polohy od jihu k severu)."""
    crossings, A = river_crossings(osm)
    out = []
    for g in cluster_bridges(osm, crossings):
        ways = [osm['bridges'][crossings[i][0]] for i in g]
        pts = np.array([crossings[i][1] for i in g])
        c = pts.mean(axis=0)
        tan = np.mean([crossings[i][2] for i in g], axis=0)
        tan /= (np.hypot(*tan) or 1.0)
        nrm = np.array([-tan[1], tan[0]])
        allp = np.vstack([np.asarray(w['pts'], dtype=np.float64) for w in ways])
        s = (allp - c) @ nrm
        e_lo, e_hi = allp[int(np.argmin(s))], allp[int(np.argmax(s))]
        a_pt = e_lo - nrm * SIDE_SHIFT_M
        b_pt = e_hi + nrm * SIDE_SHIFT_M
        names = [w['name'] for w in ways if w['name']]
        name = max(sorted(set(names)), key=names.count) if names else ''
        kinds = sorted({kind_of(w) for w in ways})
        out.append(dict(name=name, kinds=kinds, c=c, a=a_pt, b=b_pt, span_m=float(s.max() - s.min()),
                        osm_ways=sorted(w['id'] for w in ways), crosses='vltava'))
    wmap = {b['id']: b for b in osm['bridges']}
    for v in VALLEY:
        ways = [wmap[i] for i in v['osm_ways'] if i in wmap]
        allp = np.vstack([np.asarray(w['pts'], dtype=np.float64) for w in ways])
        # konce = nejvzdálenější dva body (osa mostu)
        d0 = allp[0]
        e1 = allp[int(np.argmax(np.hypot(*(allp - d0).T)))]
        e2 = allp[int(np.argmax(np.hypot(*(allp - e1).T)))]
        u = (e2 - e1) / (np.hypot(*(e2 - e1)) or 1.0)
        out.append(dict(name=v['name'], kinds=sorted({kind_of(w) for w in ways} | {'metro'}), c=(e1 + e2) / 2,
                        a=e1 - u * SIDE_SHIFT_M, b=e2 + u * SIDE_SHIFT_M, span_m=float(np.hypot(*(e2 - e1))),
                        osm_ways=sorted(v['osm_ways']), crosses=v['crosses']))
    # sektory břehů a odfiltrování drobných lávek a hospodářských mostů přes jezy
    res = []
    for b in out:
        sa, sb = S.exact(*b['a']), S.exact(*b['b'])
        if sa < 0:
            sa = int(S.label(b['a'][0], b['a'][1])[0])
        if sb < 0:
            sb = int(S.label(b['b'][0], b['b'][1])[0])
        b['sec'] = (S.codes[sa], S.codes[sb])
        res.append(b)
    res.sort(key=lambda b: (-b['c'][1], b['c'][0]))
    return res


def finalize_bridges(S, raw):
    """Pojmenuje a očísluje mosty (JSON)."""
    used = {}
    out = []
    for b in raw:
        sa, sb = b['sec']
        sname = S.items[S.index[sa]]['short']
        if b['name']:
            base = slug(b['name'])
        else:
            lab = {'zeleznice': 'zeleznicni', 'tram': 'tramvajovy', 'metro': 'metro', 'pesi': 'lavka', 'silnice': 'most'}[b['kinds'][0]]
            base = '%s_%s' % (lab, slug(sname))
        k = used.get(base, 0) + 1
        used[base] = k
        bid = base if k == 1 else '%s_%d' % (base, k)
        main = 'pesi' if b['kinds'] == ['pesi'] else b['kinds'][0] if len(b['kinds']) == 1 else \
            ('silnice' if 'silnice' in b['kinds'] else b['kinds'][0])
        nm = b['name'] or {'zeleznice': 'Železniční most', 'tram': 'Tramvajový most', 'metro': 'Metro most', 'pesi': 'Lávka',
                           'silnice': 'Most'}[main] + ' (%s)' % sname
        out.append(dict(id=bid, name=nm, named=bool(b['name']), x=round(float(b['c'][0]), 1), z=round(float(b['c'][1]), 1),
                        kinds=b['kinds'], main=main, crosses=b['crosses'], span_m=round(b['span_m'], 1),
                        sectors=[sa, sb], destructible=True, heritage=(bid == 'karluv_most'),
                        osm_ways=b['osm_ways']))
    return out


# --------------------------------------------------------------------------------------------------- hrany

def river_border_fraction(S, osm):
    """Pro každou dvojici sousedních sektorů podíl společné hranice (podle délky), který leží do 150 m od osy Vltavy.
    Hranice vedoucí řekou = Vltava je mezi sektory fronta."""
    segs = []
    for w in osm['vltava']:
        p = np.asarray(w['pts'], dtype=np.float64)
        segs.append(np.hstack([p[:-1], p[1:]]))
    A = np.vstack(segs)

    def dist_to_river(px, pz):
        a, b = A[:, :2], A[:, 2:]
        d = b - a
        ll = (d ** 2).sum(axis=1)
        ll[ll == 0] = 1e-12
        t = np.clip(((px - a[:, 0]) * d[:, 0] + (pz - a[:, 1]) * d[:, 1]) / ll, 0, 1)
        return float(np.hypot(a[:, 0] + t * d[:, 0] - px, a[:, 1] + t * d[:, 1] - pz).min())

    key = lambda q: (int(round(q[0] * 10)), int(round(q[1] * 10)))  # noqa: E731
    member = {}
    for si, s in enumerate(S.items):
        for poly in s['polygons']:
            for r in poly:
                p = np.asarray(r, dtype=np.float64).reshape(-1, 2)
                for q in p:
                    member.setdefault(key(q), set()).add(si)
    tot, near = {}, {}
    for si, s in enumerate(S.items):
        for poly in s['polygons']:
            for r in poly:
                p = np.asarray(r, dtype=np.float64).reshape(-1, 2)
                n = len(p)
                for i in range(n):
                    a, b = p[i], p[(i + 1) % n]
                    sh = member[key(a)] & member[key(b)]
                    for o in sh:
                        if o <= si:
                            continue
                        ln = float(np.hypot(*(b - a)))
                        m = (a + b) / 2
                        k = (si, o)
                        tot[k] = tot.get(k, 0.0) + ln
                        if dist_to_river(m[0], m[1]) <= 150.0:
                            near[k] = near.get(k, 0.0) + ln
    return {(S.codes[a], S.codes[b]): near.get((a, b), 0.0) / t for (a, b), t in tot.items() if t > 0}


def road_links(S, osm, bridge_list):
    """Silniční sousedství sektorů; hrana, jejíž společná hranice vede převážně řekou, je `river` a jde jen přes mosty
    z via_bridges (jinak jen vrtulníky a obojživelníci)."""
    frac = river_border_fraction(S, osm)
    byp, byo = {}, {}
    for b in bridge_list:
        if b['crosses'] == 'vltava' and b['sectors'][0] != b['sectors'][1]:
            road = 'silnice' in b['kinds'] or 'tram' in b['kinds']
            (byp if road else byo).setdefault(tuple(sorted(b['sectors'])), []).append(b['id'])
    out = []
    seen = set()
    for s in S.items:
        for nb in s['neighbors']:
            a, b = sorted((s['code'], nb['code']))
            if (a, b) in seen:
                continue
            seen.add((a, b))
            ca, cb = np.array(S.items[S.index[a]]['centroid']), np.array(S.items[S.index[b]]['centroid'])
            d = float(np.hypot(*(cb - ca)))
            river = frac.get((a, b), 0.0) >= 0.5
            e = dict(a=a, b=b, border_m=nb['border_m'], dist_m=round(d), road_m=round(d * ROAD_FACTOR),
                     time_s=int(round(d * ROAD_FACTOR / ROAD_SPEED)), river=river)
            if river:
                e['via_bridges'] = byp.get((a, b), [])
                e['via_other'] = byo.get((a, b), [])      # jen železnice a lávky (pěchota)
            out.append(e)
    out.sort(key=lambda e: (e['a'], e['b']))
    return out


def capacity_from_interval(interval_s):
    """Kapacita 1–5 z intervalu (s): čím častěji, tím víc posil za tah."""
    if not interval_s:
        return 1
    for lim, c in ((150, 5), (200, 4), (300, 3), (450, 2)):
        if interval_s <= lim:
            return c
    return 1


def metro_links(metro):
    """Úseky metra A/B/C: kapacita z intervalu ve špičce (pracovní den)."""
    st = {s['id']: s for s in metro['stations']}
    out = []
    for ln in metro['lines']:
        hw = ln['headways']['dny']['pracovni']['spicka']['interval_s']
        closed = set(ln.get('closed_stations', []))
        for sg in ln['segments']:
            a, b = st[sg['from']], st[sg['to']]
            out.append(dict(line=ln['id'], from_station=sg['from'], to_station=sg['to'], from_name=a['name'], to_name=b['name'],
                            from_sector=a['sector'], to_sector=b['sector'], time_s=sg['time_s'], length_m=sg['length_m'],
                            time_estimated=bool(sg['time_estimated']), interval_peak_s=hw,
                            trains_per_hour_peak=round(3600.0 / hw, 1) if hw else 0, capacity=capacity_from_interval(hw),
                            closed=(sg['from'] in closed or sg['to'] in closed)))
    return out


def metro_d(d):
    """Rozestavěná trasa D (skrytá): stanice, úseky a tajná cesta Písnice -> Pankrác."""
    st = {s['id']: s for s in d['stations']}
    segs = [dict(from_station=s['from'], to_station=s['to'], from_name=st[s['from']]['name'], to_name=st[s['to']]['name'],
                 from_sector=st[s['from']]['sector'], to_sector=st[s['to']]['sector'], length_m=s['length_m'],
                 time_s=s['time_s_estimated'], time_estimated=True, status=s['status']) for s in d['segments']]
    # stanice jsou v souboru seřazené od Náměstí Míru po Depo Písnice, úseky na sebe navazují
    chain = [d['stations'][0]['id']]
    for sg in segs:
        assert sg['from_station'] == chain[-1], sg
        chain.append(sg['to_station'])
    seg_t = {(sg['from_station'], sg['to_station']): sg['time_s'] for sg in segs}
    route = chain[chain.index('D-Pankrác'):][::-1]            # Depo Písnice -> Pankrác
    t = 0
    secret = []
    for k, sid in enumerate(route):
        if k:
            t += seg_t[(sid, route[k - 1])]
        secret.append(dict(station=sid, name=st[sid]['name'], sector=st[sid]['sector'], t_s=t,
                           x=st[sid]['x'], z=st[sid]['z'], depth_m=st[sid]['depth_m']))
    stations = [dict(id=s['id'], name=s['name'], sector=s['sector'], x=s['x'], z=s['z'], depth_m=s['depth_m'], status=s['status'],
                     package=s['package'], planned_opening_year=s['planned_opening_year']) for s in d['stations']]
    return dict(hidden=True, status_note=d['status_note'], stations=stations, segments=segs, secret_route=secret,
                secret_route_time_s=t)


def tram_links(graph, tram):
    """Tramvajové hrany mezi sousedními sektory (z transit/graph.json) s kapacitou z intervalu."""
    out = []
    for e in graph['edges']:
        if e.get('type') != 'tram':
            continue
        out.append(dict(a=int(e['a']), b=int(e['b']), lines=e['lines'], n_lines=e['n_lines'], interval_s=e['interval_s'],
                        time_s=e['time_s'], capacity=capacity_from_interval(e['interval_s'])))
    out.sort(key=lambda e: (e['a'], e['b']))
    return out


def entrances(S, metro):
    """Vstupy do stanic metra A/B/C s příslušností k sektoru (podle polohy vstupu) a stanici."""
    out = []
    for s in metro['stations']:
        for k, e in enumerate(s['entrances']):
            i = S.exact(e['x'], e['z'])
            if i < 0:
                i = int(S.label(e['x'], e['z'])[0])
            out.append(dict(id='%s.%d' % (s['id'], k + 1), station=s['id'], station_name=s['name'], lines=s['lines'],
                            name=e['name'], x=e['x'], z=e['z'], sector=S.codes[i], station_sector=s['sector'],
                            wheelchair=bool(e['wheelchair']), depth_m=s['depth_m'], dwell_s=s['dwell_s']))
    out.sort(key=lambda e: e['id'])
    return out
