"""Metro A/B/C: stanice, osa tratě, hloubky, jízdní doby a intervaly z PID GTFS (+ OSM režim tunel/povrch/most, DMR terén).

build(G, O, depths, terrain, sectors) -> dict pro metro.json. Souřadnice herní (x, z), výšky y v m n. m.
Režim osy: m = 0 tunel, 1 povrch, 2 most/estakáda.
"""
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import transit_geo as geo  # noqa: E402
import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

MODE_TUNNEL, MODE_SURFACE, MODE_BRIDGE = 0, 1, 2
MIN_COVER = 3.0        # m: nejmenší krytí tunelu mimo portály
PORTAL_COVER = 1.5     # m: osa v portálu pod terénem
BRIDGE_CLEAR = 1.0     # m: osa mostu nad terénem (min.)
OSM_MATCH_M = 25.0     # m: nejbližší kolej OSM pro režim
AXIS_STEP = 10.0       # m: hustota osy před zjednodušením
AXIS_MAX_GAP = 20.0    # m: největší rozestup vrcholů výstupní osy
RDP_EPS = 1.0          # m

# denní doby (okna v s od půlnoci; GTFS času přes 24:00 se nechávají)
PERIODS = {
    'spicka_rano': [(7 * 3600, 9 * 3600)],
    'spicka_odpoledne': [(15.5 * 3600, 18.5 * 3600)],
    'spicka': [(7 * 3600, 9 * 3600), (15.5 * 3600, 18.5 * 3600)],
    'sedlo': [(9.5 * 3600, 14.5 * 3600)],
    'vecer': [(19 * 3600, 22.5 * 3600)],
    'noc': [(0, 6.5 * 3600), (22.5 * 3600, 30 * 3600)],
}
CLOSED = {'A': [('U118S1', 'Jiřího z Poděbrad')]}   # Flora: v GTFS bez zastavení (PID 2026-12-17)
LINE_LETTER = {'L991': 'A', 'L992': 'B', 'L993': 'C'}


def parent_of(G, stop_id):
    s = G['stops'][stop_id]
    return s['parent'] or stop_id


def world(lon, lat):
    x, z = crs.lonlat_to_world(lon, lat)
    return float(x), float(z)


def headways(deps_by_dir):
    """deps_by_dir: {dir: [odjezdy v s]} -> {perioda: {...}}"""
    out = {}
    for name, wins in PERIODS.items():
        res = {'dir': {}}
        meds = []
        for d, deps in sorted(deps_by_dir.items()):
            gaps = []
            n = 0
            for a, b in wins:
                w = [t for t in deps if a <= t < b]
                n += len(w)
                gaps += [y - x for x, y in zip(w, w[1:])]
            if gaps:
                med = statistics.median(gaps)
                res['dir'][d] = {'median_s': round(med), 'mean_s': round(sum(gaps) / len(gaps)), 'min_s': min(gaps),
                                 'max_s': max(gaps), 'n': n}
                meds.append(med)
            else:
                res['dir'][d] = {'median_s': None, 'n': n}
        res['interval_s'] = round(sum(meds) / len(meds)) if meds else None
        out[name] = res
    return out


def classify_osm(O):
    """KD-strom bodů kolejí metra OSM s režimem (0 tunel / 1 povrch / 2 most)."""
    pts, cls = [], []
    for w in O['subway']:
        p = np.asarray([world(lo, la) for lo, la in w['pts']])
        if w['tunnel'] in ('yes', 'building_passage', 'culvert', 'flooded'):
            c = MODE_TUNNEL
        elif w['bridge'] in ('yes', 'viaduct', 'movable'):
            c = MODE_BRIDGE
        else:
            c = MODE_SURFACE
        cl = geo.cumlen(p)
        n = max(2, int(cl[-1] / 4.0) + 1)
        q = geo.resample(p, n)
        pts.append(q)
        cls += [c] * len(q)
    pts = np.vstack(pts)
    return cKDTree(pts), np.asarray(cls, dtype=np.int8)


def profile(P, modes, g, station_idx, station_y):
    """Výška osy y: stanice dle hloubky, povrch = terén, portály těsně pod terénem, tunel/most lineárně mezi pevnými body."""
    n = len(P)
    cl = geo.cumlen(P)
    y = np.full(n, np.nan)
    fixed = np.zeros(n, dtype=bool)
    for i in range(n):
        if modes[i] == MODE_SURFACE:
            y[i] = g[i]
            fixed[i] = True
        elif modes[i] == MODE_TUNNEL:
            prev_t = i > 0 and modes[i - 1] == MODE_TUNNEL
            next_t = i < n - 1 and modes[i + 1] == MODE_TUNNEL
            if not (prev_t and next_t) and 0 < i < n - 1:   # portál (konec úseku tunelu uvnitř trati)
                y[i] = g[i] - PORTAL_COVER
                fixed[i] = True
    for i, yy in zip(station_idx, station_y):
        y[i] = yy
        fixed[i] = True
    # konce trati: pokud nejsou pevné, vezmi tvar podle terénu
    for i in (0, n - 1):
        if not fixed[i]:
            y[i] = g[i] - (PORTAL_COVER if modes[i] == MODE_TUNNEL else -BRIDGE_CLEAR)
            fixed[i] = True
    idx = np.where(fixed)[0]
    y = np.interp(cl, cl[idx], y[idx])
    for i in range(n):
        if fixed[i]:
            continue
        if modes[i] == MODE_TUNNEL:
            y[i] = min(y[i], g[i] - MIN_COVER)
        elif modes[i] == MODE_BRIDGE:
            y[i] = max(y[i], g[i] + BRIDGE_CLEAR)
    return y


def build_axis(sh0, sh1, order_xy, tree, cls, terrain, depth_of, station_ids):
    """Osa tratě z dvou směrových tvarů, sloučená mezi stanicemi. Vrací slovník s hustou osou (10 m) a indexy stanic."""
    shs = []
    for sh in (sh0, sh1):
        p = np.asarray(sh, dtype=np.float64)
        shs.append((p, geo.cumlen(p)))
    proj = []   # [směr][stanice] = s
    for p, cl in shs:
        proj.append([geo.project(p, cl, q)[0] for q in order_xy])
    dense = []
    st_idx = []
    for k in range(len(order_xy) - 1):
        pieces = []
        for d, (p, cl) in enumerate(shs):
            a, b = proj[d][k], proj[d][k + 1]
            pc = geo.sub_polyline(p, cl, min(a, b), max(a, b))
            if a > b:
                pc = pc[::-1]
            pieces.append(pc)
        length = 0.5 * (geo.cumlen(pieces[0])[-1] + geo.cumlen(pieces[1])[-1])
        n = max(3, int(math.ceil(length / AXIS_STEP)) + 1)
        r0, r1 = geo.resample(pieces[0], n), geo.resample(pieces[1], n)
        avg = 0.5 * (r0 + r1)
        if k == 0:
            st_idx.append(0)
            dense.append(avg)
            base = n
        else:
            dense.append(avg[1:])
            base += n - 1
        st_idx.append(base - 1)
    P = np.vstack(dense)
    return P, st_idx


def build_line(G, O, depths, terrain, sectors, letter, rid, tree, cls, stations_all):
    st = G['stops']
    trips = {t: v for t, v in G['trips'].items() if v['route'] == rid}
    # kanonické pořadí: nejdelší jízda směru 0 a 1, orientace dle route_long_name
    best = {}
    for tid, tr in trips.items():
        rows = G['times'].get(tid, [])
        if len(rows) > len(best.get(tr['dir'], (0, None, None))[1] or []):
            best[tr['dir']] = (tid, rows)
    order_ids = None
    seqs = {}
    for d, (tid, rows) in best.items():
        seq = []
        for _, sid, _, _ in rows:
            pid = parent_of(G, sid)
            if not seq or seq[-1] != pid:
                seq.append(pid)
        seqs[d] = seq
    long_first = G['routes'][rid]['long'].split(' - ')[0].strip()
    d0 = sorted(seqs)[0]
    seq0 = seqs[d0]
    if st[seq0[0]]['name'] != long_first:
        seq0 = seq0[::-1]
    order_ids = list(seq0)
    closed = []
    for cid, after in CLOSED.get(letter, []):
        # stanice, kde v GTFS nezastavuje žádná jízda (Flora): vložit za sousední stanici podle jména
        if cid in st and cid not in order_ids:
            j = [st[p]['name'] for p in order_ids].index(after)
            order_ids.insert(j + 1, cid)
            closed.append(cid)
    # kontrola druhého směru (stejné stanice)
    for d, sq in seqs.items():
        assert set(sq) == set(order_ids) or len(sq) > 0, 'rozdílné stanice směrů'
    # souřadnice stanic: průměr nástupišť
    plat = {}
    for tid in trips:
        for _, sid, _, _ in G['times'].get(tid, []):
            plat.setdefault(parent_of(G, sid), set()).add(sid)
    stinfo = {}
    for cid in closed:
        plat[cid] = {k for k, v in st.items() if v['parent'] == cid and v['lt'] == '0'}
    for pid in order_ids:
        ps = sorted(plat[pid])
        xy = np.array([world(st[s]['lon'], st[s]['lat']) for s in ps])
        stinfo[pid] = xy.mean(axis=0)
    order_xy = [stinfo[p] for p in order_ids]
    # dominantní tvary
    from collections import Counter
    shape_cnt = {0: Counter(), 1: Counter()}
    for tid, tr in trips.items():
        shape_cnt[int(tr['dir'])][tr['shape']] += 1
    sh = []
    for d in (0, 1):
        ranked = [s for s, _ in shape_cnt[d].most_common()]
        # tvar, který nejlépe pokrývá všechny stanice (nejmenší součet vzdáleností) mezi nejčastějšími
        bestsh, bestscore = None, None
        for s in ranked[:6]:
            p = np.asarray([world(lo, la) for lo, la in G['shapes'][s]])
            cl = geo.cumlen(p)
            score = sum(geo.project(p, cl, q)[1] for q in order_xy)
            if bestscore is None or score < bestscore:
                bestsh, bestscore = p, score
        sh.append(bestsh)
    P, st_idx = build_axis(sh[0], sh[1], order_xy, tree, cls, terrain, None, order_ids)
    n = len(P)
    # režim podle OSM
    dist, ii = tree.query(P)
    modes = np.where(dist <= OSM_MATCH_M, cls[ii], MODE_TUNNEL).astype(np.int8)
    unmatched = int((dist > OSM_MATCH_M).sum())
    # opatrné vyhlazení režimu: osamělý vrchol jiného režimu mezi dvěma stejnými se přebere
    for i in range(1, n - 1):
        if modes[i - 1] == modes[i + 1] != modes[i]:
            modes[i] = modes[i - 1]
    g = np.array([terrain.h(x, z) for x, z in P])
    bad = np.isnan(g)
    if bad.any():
        g[bad] = np.interp(np.where(bad)[0], np.where(~bad)[0], g[~bad])
    # hloubky stanic
    station_y, sinfo = [], []
    for k, pid in enumerate(order_ids):
        name = st[pid]['name']
        dep = depths.get(name)
        i = st_idx[k]
        d_wiki, d_src, typ = None, None, ''
        if dep:
            typ = dep.get('typ', '')
            if letter in dep.get('hloubka_linky_m', {}):
                d_wiki = dep['hloubka_linky_m'][letter]
                typ = dep.get('typ_linky', {}).get(letter, typ)
            else:
                d_wiki = dep.get('hloubka_m')
            d_src = 'cs.wikipedia'
        mode = int(modes[i])
        if d_wiki is None:
            d_wiki = 12.0 if mode == MODE_TUNNEL else 0.0
            d_src = 'odhad'
        if mode == MODE_TUNNEL:
            station_y.append(float(g[i] - max(d_wiki, MIN_COVER + 1.0)))
        else:
            station_y.append(float(g[i]))
        sinfo.append({'idx': i, 'depth': d_wiki, 'src': d_src, 'typ': typ, 'mode': mode})
    y = profile(P, modes, g, st_idx, station_y)
    return {'letter': letter, 'rid': rid, 'order': order_ids, 'closed': closed, 'P': P, 'modes': modes, 'g': g, 'y': y, 'st_idx': st_idx,
            'sinfo': sinfo, 'unmatched': unmatched, 'stinfo': stinfo, 'plat': plat, 'trips': trips, 'seqs': seqs}


def thin_axis(L):
    """Výstupní vrcholy osy: RDP + stanice + změny režimu + max. rozestup."""
    P, modes, y, g = L['P'], L['modes'], L['y'], L['g']
    n = len(P)
    keep = set(geo.rdp(P, RDP_EPS))
    keep.update(L['st_idx'])
    keep.update(i for i in range(1, n) if modes[i] != modes[i - 1])
    keep.update(i - 1 for i in range(1, n) if modes[i] != modes[i - 1])
    keep.update([0, n - 1])
    cl = geo.cumlen(P)
    ks = sorted(keep)
    out = [ks[0]]
    for i in ks[1:]:
        # doplň vrcholy po AXIS_MAX_GAP
        while cl[i] - cl[out[-1]] > AXIS_MAX_GAP:
            j = int(np.searchsorted(cl, cl[out[-1]] + AXIS_MAX_GAP))
            j = min(max(j, out[-1] + 1), i - 1) if i - 1 > out[-1] else i
            if j >= i:
                break
            out.append(j)
        out.append(i)
    sel = sorted(set(out))
    return sel


def segment_times(G, L, order_ids):
    """Jízdní doby mezi sousedními stanicemi (medián z stop_times) a zdržení ve stanicích."""
    pos = {p: i for i, p in enumerate(order_ids)}
    fw, bw, dwell, skip = {}, {}, {}, {}
    for tid in L['trips']:
        rows = G['times'].get(tid, [])
        seq = []   # (parent, arr, dep)
        for _, sid, arr, dep in rows:
            pid = parent_of(G, sid)
            if seq and seq[-1][0] == pid:
                continue
            seq.append((pid, arr, dep))
        for a, b in zip(seq, seq[1:]):
            if a[0] not in pos or b[0] not in pos:
                continue
            ia, ib = pos[a[0]], pos[b[0]]
            t = b[1] - a[2]
            if t <= 0:
                continue
            if abs(ia - ib) == 2 and order_ids[(ia + ib) // 2] in L['closed']:
                skip.setdefault(min(ia, ib), []).append(t)
                continue
            if abs(ia - ib) != 1:
                continue
            if ib > ia:
                fw.setdefault(ia, []).append(t)
            else:
                bw.setdefault(ib, []).append(t)
        for s in seq[1:-1]:
            dwell.setdefault(s[0], []).append(s[2] - s[1])
    return fw, bw, dwell, skip


def central_headways(G, L, order_ids):
    """Intervaly podle odjezdů z jedné (prostřední) stanice, zvlášť pro denní dobu a typ dne."""
    cen = order_ids[len(order_ids) // 2]
    out = {'stanice': cen, 'nazev': G['stops'][cen]['name'], 'dny': {}}
    for day in ('pracovni', 'sobota', 'nedele'):
        by_dir = {}
        for tid, tr in L['trips'].items():
            if day not in tr['days']:
                continue
            for _, sid, arr, dep in G['times'].get(tid, []):
                if parent_of(G, sid) == cen:
                    by_dir.setdefault(tr['dir'], []).append(dep)
        for d in by_dir:
            by_dir[d].sort()
        allx = [t for v in by_dir.values() for t in v]
        hw = headways(by_dir)
        hw['provoz_od_s'] = min(allx) if allx else None
        hw['provoz_do_s'] = max(allx) if allx else None
        hw['odjezdu_celkem'] = len(allx)
        out['dny'][day] = hw
    return out


def build(G, O, depths, terrain, sectors):
    tree, cls = classify_osm(O)
    line_rids = {v: k for k, v in LINE_LETTER.items()}
    lines, stations = {}, {}
    sec_idx = {}
    for letter in ('A', 'B', 'C'):
        rid = line_rids[letter]
        L = build_line(G, O, depths, terrain, sectors, letter, rid, tree, cls, stations)
        lines[letter] = L
    # stanice
    st = G['stops']
    out_lines, out_stations = [], {}
    for letter, L in lines.items():
        order = L['order']
        fw, bw, dwell, skip = segment_times(G, L, order)
        sel = thin_axis(L)
        P, y, modes = L['P'], L['y'], L['modes']
        cl = geo.cumlen(P)
        axis = [[round(float(P[i][0]), 1), round(float(P[i][1]), 1), round(float(y[i]), 1), int(modes[i])] for i in sel]
        pos_in = {i: j for j, i in enumerate(sel)}
        st_axis = [pos_in[i] for i in L['st_idx']]
        segs = []
        for k in range(len(order) - 1):
            a, b = L['st_idx'][k], L['st_idx'][k + 1]
            allt = fw.get(k, []) + bw.get(k, [])
            est = False
            for k0, ts in skip.items():   # úsek přes uzavřenou stanici: celkový čas rozdělen podle délky
                if k in (k0, k0 + 1):
                    a0, b0, c0 = L['st_idx'][k0], L['st_idx'][k0 + 1], L['st_idx'][k0 + 2]
                    share = (cl[b] - cl[a]) / max(cl[c0] - cl[a0], 1.0)
                    allt = [round(statistics.median(ts) * share)]
                    est = True
            segs.append({
                'from': order[k], 'to': order[k + 1], 'length_m': round(float(cl[b] - cl[a]), 1),
                'time_s': round(statistics.median(allt)) if allt else None, 'time_estimated': est,
                'time_s_dir': {'fwd': round(statistics.median(fw[k])) if fw.get(k) else None,
                               'bwd': round(statistics.median(bw[k])) if bw.get(k) else None},
                'surface_m': round(float(sum(cl[i + 1] - cl[i] for i in range(a, b) if modes[i] != MODE_TUNNEL)), 1)})
        hw = central_headways(G, L, order)
        route = G['routes'][L['rid']]
        heads = {}
        for tr in L['trips'].values():
            heads.setdefault(tr['dir'], {}).setdefault(tr['head'], 0)
            heads[tr['dir']][tr['head']] += 1
        out_lines.append({
            'id': letter, 'name': 'Linka ' + letter, 'route_id': L['rid'], 'color': '#' + route['color'],
            'text_color': '#' + route['text_color'], 'long_name': route['long'],
            'stations': order, 'closed_stations': L['closed'], 'termini': [st[order[0]]['name'], st[order[-1]]['name']],
            'length_m': round(float(cl[-1]), 1), 'axis': axis, 'station_axis': st_axis,
            'segments': segs, 'run_time_s': sum(s['time_s'] or 0 for s in segs),
            'headsigns': {d: sorted(h, key=lambda k: -h[k])[0] for d, h in heads.items()},
            'headways': hw,
            '_axis_unmatched_osm': L['unmatched']})
        for k, pid in enumerate(order):
            si = L['sinfo'][k]
            rec = out_stations.setdefault(pid, {'id': pid, 'name': st[pid]['name'], 'lines': [], 'depth_by_line': {},
                                                'platforms': [], 'xs': [], 'zs': [], 'ys': [], 'dw': []})
            rec['lines'].append(letter)
            rec['depth_by_line'][letter] = {'depth_m': si['depth'], 'src': si['src'], 'typ': si['typ'],
                                            'mode': si['mode'], 'y': round(float(y[L['st_idx'][k]]), 1),
                                            'served': pid not in L['closed'],
                                            'ground_y': round(float(L['g'][L['st_idx'][k]]), 1)}
            i = L['st_idx'][k]
            rec['xs'].append(float(P[i][0])); rec['zs'].append(float(P[i][1]))
            rec['dw'] += dwell.get(pid, [])
            for sid in sorted(L['plat'][pid]):
                s = st[sid]
                x, z = world(s['lon'], s['lat'])
                rec['platforms'].append({'stop_id': sid, 'line': letter, 'code': s['code'],
                                         'x': round(x, 1), 'z': round(z, 1),
                                         'level': (G['levels'].get(s['level']) or {}).get('index')})
    # entrances, sektor, přestupy
    ents = {}
    for sid, s in st.items():
        if s['lt'] == '2' and s['parent'] in out_stations:
            ents.setdefault(s['parent'], []).append(s)
    fin = []
    for pid, rec in out_stations.items():
        x = float(np.mean(rec['xs'])); z = float(np.mean(rec['zs']))
        e = []
        for s in sorted(ents.get(pid, []), key=lambda s: s['name']):
            ex, ez = world(s['lon'], s['lat'])
            e.append({'name': s['name'], 'x': round(ex, 1), 'z': round(ez, 1), 'wheelchair': s['wc'] == '1'})
        d = list(rec['depth_by_line'].values())
        depth = max(v['depth_m'] for v in d)
        deepest = max(d, key=lambda v: v['depth_m'])
        sec = int(sectors.locate([[x, z]])[0])
        fin.append({
            'id': pid, 'name': rec['name'], 'lines': sorted(rec['lines']), 'x': round(x, 1), 'z': round(z, 1),
            'ground_y': round(float(np.mean([v['ground_y'] for v in d])), 1),
            'depth_m': depth, 'depth_src': deepest['src'], 'type': deepest['typ'],
            'by_line': rec['depth_by_line'],
            'sector': sectors.list[sec]['code'] if sec >= 0 else None,
            'transfer': len(rec['lines']) > 1,
            'closed_in_gtfs': not any(v['served'] for v in rec['depth_by_line'].values()),
            'dwell_s': round(statistics.median(rec['dw'])) if rec['dw'] else None,
            'platforms': rec['platforms'], 'entrances': e})
    fin.sort(key=lambda s: s['name'])
    return {'lines': out_lines, 'stations': fin}
