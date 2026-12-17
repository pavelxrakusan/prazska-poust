"""Trasa D (ve výstavbě): osa a stanice z OSM (ODbL: railway=construction/proposed + subway), stav z rešerše 2026-12.

build(O, terrain, sectors) -> dict pro metro_d.json (souřadnice herní, výšky m n. m., režim m: 0 tunel, 1 povrch, 2 most).
"""
import heapq
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import transit_geo as geo  # noqa: E402
from pipeline.build import transit_metro as M  # noqa: E402
from pipeline.build import transit_osm as TO  # noqa: E402
import numpy as np  # noqa: E402

# Pořadí stanic (od severu) a stav k 2026-12 (cs.wikipedia „Trasa D pražského metra“, ČT24, České noviny; viz README)
STATIONS = [
    # name, balíček, stav, zahájení stavby, plánované zprovoznění (rok, úsek), typ stanice (odhad)
    ('Náměstí Míru', 'I.D3', 'priprava', None, 2036),
    ('Nusle', 'I.D3', 'priprava', None, 2036),
    ('Pankrác', 'I.D1a', 'stavba', '2022-04-21', 2032),
    ('Ryšánka', 'I.D1a', 'stavba', '2022-04-21', 2032),
    ('Nádraží Krč', 'I.D1b', 'stavba', '2026-06-19', 2032),
    ('Nemocnice Krč', 'I.D1b', 'stavba', '2026-06-19', 2032),
    ('Nové Dvory', 'I.D1b', 'stavba', '2026-06-19', 2032),
    ('Libuš', 'I.D2', 'priprava', None, 2032),
    ('Písnice', 'I.D2', 'priprava', None, 2033),
    ('Depo Písnice', 'I.D2', 'priprava', None, 2034),
]
# stav úseku mezi stanicemi (i, i+1)
SEG_STATUS = ['priprava', 'priprava', 'stavba', 'stavba', 'stavba', 'stavba', 'priprava', 'priprava', 'priprava']
LAYER_DEPTH = {-1: 10.0, -2: 20.0, -3: 30.0, -4: 40.0}   # odhad hloubky z OSM layer (m)
BRIDGE_DECK = 8.0      # odhad výšky nástupiště nad terénem pro stanici na mostě (m)
JOIN_M = 150.0         # spojení oddělených komponent tratě


def mode_of(w):
    if w['tunnel'] in ('yes', 'building_passage', 'culvert'):
        return M.MODE_TUNNEL
    if w['bridge'] in ('yes', 'viaduct'):
        return M.MODE_BRIDGE
    return M.MODE_SURFACE


class Graph:
    def __init__(self):
        self.xy = {}
        self.adj = {}
        self.edge_mode = {}

    def add(self, a, b, pa, pb, mode, layer):
        self.xy[a] = pa
        self.xy[b] = pb
        w = float(np.hypot(*(pa - pb)))
        self.adj.setdefault(a, []).append((b, w))
        self.adj.setdefault(b, []).append((a, w))
        self.edge_mode[(a, b)] = self.edge_mode[(b, a)] = (mode, layer)

    def split(self, a, b, new, pn):
        """Vloží uzel new doprostřed hrany a-b."""
        mode = self.edge_mode.pop((a, b))
        self.edge_mode.pop((b, a))
        self.adj[a] = [e for e in self.adj[a] if e[0] != b]
        self.adj[b] = [e for e in self.adj[b] if e[0] != a]
        self.add(a, new, self.xy[a], pn, *mode)
        self.add(new, b, pn, self.xy[b], *mode)

    def dijkstra(self, s, t):
        dist = {s: 0.0}
        prev = {}
        pq = [(0.0, s)]
        while pq:
            d, u = heapq.heappop(pq)
            if u == t:
                break
            if d > dist.get(u, 1e18):
                continue
            for v, w in self.adj.get(u, []):
                nd = d + w
                if nd < dist.get(v, 1e18):
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(pq, (nd, v))
        if t not in dist:
            return None
        path = [t]
        while path[-1] != s:
            path.append(prev[path[-1]])
        return path[::-1]


def build(O, terrain, sectors):
    nodes = {n['name']: n for n in O['d_nodes']}
    assert all(s[0] in nodes for s in STATIONS), 'chybí stanice D v OSM: %s' % [s[0] for s in STATIONS if s[0] not in nodes]
    ways = [w for w in O['d_ways'] if not w['service']]
    # jen hlavní komponenta a severní úsek (Pankrác -> Náměstí Míru); vyřadit vzdálené osamělé cesty
    ways = [w for w in ways if all(49.99 <= p[1] <= 50.08 and 14.43 <= p[0] <= 14.49 for p in w['pts'])]
    # OSM má dvě jednosměrné koleje; osa = jedna (jižní) kolej + dlouhé obousměrné úseky (Nusle). Krátké spojky vyřadit.
    def keep(w):
        P = TO.to_world(w['pts'])
        if w['oneway'] == 'yes':
            return w['pts'][0][1] > w['pts'][-1][1]
        return float(geo.cumlen(P)[-1]) > 300.0
    ways = [w for w in ways if keep(w)]
    g = Graph()
    for w in ways:
        P = TO.to_world(w['pts'])
        md = mode_of(w)
        lay = int(w['layer']) if w['layer'].lstrip('-').isdigit() else 0
        for i in range(len(P) - 1):
            g.add(w['nodes'][i], w['nodes'][i + 1], P[i], P[i + 1], md, lay)
    # spojení komponent (nejbližší dvojice uzlů < JOIN_M)
    comp = {}
    def find(a):
        while comp.setdefault(a, a) != a:
            comp[a] = comp[comp[a]]
            a = comp[a]
        return a
    for a, es in g.adj.items():
        for b, _ in es:
            comp[find(a)] = find(b)
    changed = True
    while changed:
        changed = False
        cs = {}
        for a in g.xy:
            cs.setdefault(find(a), []).append(a)
        keys = list(cs)
        if len(keys) < 2:
            break
        best = None
        for i in range(len(keys)):
            A = np.array([g.xy[a] for a in cs[keys[i]]])
            for j in range(i + 1, len(keys)):
                B = np.array([g.xy[b] for b in cs[keys[j]]])
                d = np.hypot(A[:, None, 0] - B[None, :, 0], A[:, None, 1] - B[None, :, 1])
                k = np.unravel_index(np.argmin(d), d.shape)
                if best is None or d[k] < best[0]:
                    best = (float(d[k]), cs[keys[i]][k[0]], cs[keys[j]][k[1]])
        if best and best[0] < JOIN_M:
            _, a, b = best
            md = (M.MODE_TUNNEL, -2)
            g.add(a, b, g.xy[a], g.xy[b], *md)
            comp[find(a)] = find(b)
            changed = True
    # stanice -> uzly (vložením do nejbližší hrany)
    st_nodes, st_xy = [], []
    for k, (name, *_rest) in enumerate(STATIONS):
        n = nodes[name]
        q = np.array(TO.to_world([(n['lon'], n['lat'])])[0])
        best = None
        for a, es in g.adj.items():
            for b, _ in es:
                if a < b:
                    A, B = g.xy[a], g.xy[b]
                    ab = B - A
                    L2 = float(ab @ ab) or 1e-9
                    t = min(max(float((q - A) @ ab) / L2, 0), 1)
                    pr = A + ab * t
                    d = float(np.hypot(*(pr - q)))
                    if best is None or d < best[0]:
                        best = (d, a, b, pr, t)
        d, a, b, pr, t = best
        sid = -(k + 1)
        if t <= 1e-6:
            sid = a
        elif t >= 1 - 1e-6:
            sid = b
        else:
            g.split(a, b, sid, pr)
        st_nodes.append(sid)
        st_xy.append(pr)
    # osa: Dijkstra mezi sousedními stanicemi, spojení
    pts, modes, layers, st_idx = [], [], [], []
    for k in range(len(STATIONS) - 1):
        path = g.dijkstra(st_nodes[k], st_nodes[k + 1])
        assert path, 'bez cesty %s -> %s' % (STATIONS[k][0], STATIONS[k + 1][0])
        for i, u in enumerate(path):
            if k > 0 and i == 0:
                continue
            pts.append(g.xy[u])
            if i < len(path) - 1:
                md, lay = g.edge_mode[(u, path[i + 1])]
            else:
                md, lay = modes[-1] if modes else M.MODE_TUNNEL, layers[-1] if layers else -2
            modes.append(md)
            layers.append(lay)
            if i == 0 and k == 0:
                st_idx.append(0)
        st_idx.append(len(pts) - 1)
    P = np.asarray(pts)
    modes = np.asarray(modes, dtype=np.int8)
    layers = np.asarray(layers)
    # zhuštění osy na ~10 m (pro profil), pak zachovat stanice
    dense, dmodes, dlayers, dmap = [P[0]], [modes[0]], [layers[0]], {0: 0}
    for i in range(1, len(P)):
        seg = float(np.hypot(*(P[i] - P[i - 1])))
        n = max(1, int(math.ceil(seg / M.AXIS_STEP)))
        for j in range(1, n + 1):
            dense.append(P[i - 1] + (P[i] - P[i - 1]) * (j / n))
            dmodes.append(modes[i - 1] if j < n else modes[i])
            dlayers.append(layers[i - 1] if j < n else layers[i])
        dmap[i] = len(dense) - 1
    dst = [dmap[i] for i in st_idx]
    assert len(dst) == len(STATIONS), (len(dst), len(STATIONS))
    D = np.asarray(dense)
    dm = np.asarray(dmodes, dtype=np.int8)
    dl = np.asarray(dlayers)
    # režim uvnitř segmentu = režim hrany odcházející; v uzlech mezi tunelem a mostem vyhlazení
    gnd = np.array([terrain.h(x, z) for x, z in D])
    bad = np.isnan(gnd)
    if bad.any():
        gnd[bad] = np.interp(np.where(bad)[0], np.where(~bad)[0], gnd[~bad])
    # stanice: hloubka
    sy, sinfo = [], []
    for k, (name, pkg, status, start, opening) in enumerate(STATIONS):
        i = dst[k]
        n = nodes[name]
        if n['depth']:
            depth, src = float(n['depth']), 'OSM (tag depth)'
        else:
            lay = int(dl[i]) if int(dl[i]) in LAYER_DEPTH else -2
            depth, src = LAYER_DEPTH[lay], 'odhad z OSM layer %d' % lay
        mode = int(dm[i])
        if mode == M.MODE_TUNNEL:
            sy.append(float(gnd[i] - depth))
        elif mode == M.MODE_BRIDGE:
            sy.append(float(gnd[i] + BRIDGE_DECK))
            depth = -BRIDGE_DECK
            src = 'odhad (stanice na mostě)'
        else:
            sy.append(float(gnd[i]))
            depth, src = 0.0, 'povrch'
        sinfo.append((depth, src, mode))
    # povrchové stanice a stanice na mostě: nastavit režim okolí, ať profil drží výšku
    y = M.profile(D, dm, gnd, dst, sy)
    # most: výška nástupiště nad terénem i mimo stanici (interpolace profilu stačí)
    cl = geo.cumlen(D)
    out_st = []
    for k, (name, pkg, status, start, opening) in enumerate(STATIONS):
        n = nodes[name]
        i = dst[k]
        x, z = float(D[i][0]), float(D[i][1])
        sec = int(sectors.locate([[x, z]])[0])
        out_st.append({
            'id': 'D-%s' % name.replace(' ', '_'), 'name': name, 'old_name': n['old_name'] or None, 'line': 'D',
            'x': round(x, 1), 'z': round(z, 1), 'ground_y': round(float(gnd[i]), 1), 'y': round(float(y[i]), 1),
            'depth_m': sinfo[k][0], 'depth_src': sinfo[k][1], 'mode': sinfo[k][2],
            'package': pkg, 'status': status, 'construction_start': start, 'planned_opening_year': opening,
            'sector': sectors.list[sec]['code'] if sec >= 0 else None,
            'osm_node': n['id'], 'wikidata': n['wikidata'] or None})
    sel = M.thin_axis({'P': D, 'modes': dm, 'y': y, 'g': gnd, 'st_idx': dst})
    pos_in = {i: j for j, i in enumerate(sel)}
    axis = [[round(float(D[i][0]), 1), round(float(D[i][1]), 1), round(float(y[i]), 1), int(dm[i])] for i in sel]
    segs = []
    for k in range(len(STATIONS) - 1):
        a, b = dst[k], dst[k + 1]
        length = float(cl[b] - cl[a])
        segs.append({'from': out_st[k]['id'], 'to': out_st[k + 1]['id'], 'length_m': round(length, 1),
                     'status': SEG_STATUS[k], 'time_s_estimated': round(length / 16.0 + 20.0),
                     'surface_m': round(float(sum(cl[i + 1] - cl[i] for i in range(a, b) if dm[i] != M.MODE_TUNNEL)), 1)})
    # depo: koleje service=yard/siding jako samostatné polyline
    depot = []
    for w in O['d_ways']:
        if w['service'] in ('yard', 'siding') and 49.99 <= w['pts'][0][1] <= 50.0 and 14.46 <= w['pts'][0][0] <= 14.5:
            p = TO.to_world(w['pts'])
            p = p[geo.rdp(p, 0.5)]
            depot.append({'osm_way': w['id'], 'service': w['service'], 'mode': mode_of(w),
                          'xz': [[round(float(a), 1), round(float(b), 1)] for a, b in p]})
    return {
        'line': 'D', 'name': 'Linka D (ve výstavbě)', 'color': '#0072BC', 'text_color': '#FFFFFF',
        'status_note': 'Stav k 2026-12 podle cs.wikipedia (Trasa D pražského metra), ČT24, České noviny. Zprovoznění dle harmonogramu: '
                       'Pankrác–Libuš 2032, Libuš–Písnice 2033, Písnice–Depo 2034, Náměstí Míru–Pankrác 2036 (zdroje uvádějí i posun).',
        'stations': out_st, 'axis': axis, 'station_axis': [pos_in[i] for i in dst], 'segments': segs,
        'length_m': round(float(cl[-1]), 1), 'depot': depot,
        'automatic': True,
    }
