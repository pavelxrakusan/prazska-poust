"""Výšky mostovek a nájezdových ramp pro celou Prahu -> data/bridges/bridges.json (formát PBR1, viz data/bridges/README.md).

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/bridges.py

Vstupy: OSM PBF (.cache/beta2/osm/Prag.osm.pbf, cesty s bridge≠no a navazující cesty), DMR 5G z data/terrain (L3 2 m, záložně L1),
IPR Praha „Mosty 3D“ (.cache/beta2/ipr_mosty/, pipeline/fetch/ipr_mosty.py; CC BY 4.0, „data base © IPR Praha“), vodní plochy
z data/osm/L1 (jen poloha vody pro světlou výšku u mostů bez IPR).

Postup (návrh docs/research/mosty-audit.md, „Algoritmus“):
  1. Graf mostů přes celou Prahu (ne po dlaždicích): mostní cesty spojené sdílenými uzly OSM = jeden most (shluk).
     Každá cesta se navzorkuje po ≤ 5 m, sdílený uzel = jeden bod grafu (výška v něm je pro všechny cesty stejná).
  2. Výška bodu z IPR: medián nejvyšších bodů buněk 1 m v příčném řezu ±12 m, u pěších cest ±4 m (oblouky, pylony a sochy zabírají menšinu šířky),
     pak medián po grafu do 10 m (odlehlé hodnoty, např. křížení s jiným mostem).
  3. Konce mostu bez IPR: DMR navazující cesty 20 až 40 m za koncem (bez jámy DMR u opěry), jinak DMR v konci.
  4. Body bez IPR: harmonická interpolace po grafu mezi známými body (na cestě = lineárně), nejméně DMR + 0,3 m,
     nad vodou nejméně hladina + světlá výška (Vltava a Berounka 7 m, ostatní voda 2 m) se sklonem náběhu 6 % (železnice 2,5 %).
  5. Rampy: od konce mostu (uzel, kde končí jediná mostní cesta a navazuje jiná) po navazujících cestách klesá výška
     ze mostovky se sklonem 5 % (pěší 8 %, železnice 2 %) až na DMR. Uloží se úseky navazujících cest s výškami.
Výstup: výšky ve vrcholech zjednodušených os cest (Douglas-Peucker 3D, 0,1 m), souřadnice světa W2 po 0,1 m, delta kódování.
Do OSM dlaždic se nic nemíchá (ODbL vs CC BY), klíčem je OSM way id.
"""
import collections
import gzip
import hashlib
import heapq
import json
import math
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.append(os.path.join(ROOT, '.cache', 'pylib'))
import numpy as np  # noqa: E402
from pipeline.common import crs, tilefmt  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402

PBF = os.path.join(ROOT, '.cache', 'beta2', 'osm', 'Prag.osm.pbf')
IPRD = os.path.join(ROOT, '.cache', 'beta2', 'ipr_mosty')
OUT = os.path.join(ROOT, 'data', 'bridges')
T1 = 1280.0
STEP = 5.0
HIGHWAY = {'motorway': 1, 'trunk': 2, 'primary': 3, 'secondary': 4, 'tertiary': 5, 'residential': 6, 'unclassified': 7,
           'living_street': 8, 'service': 9, 'pedestrian': 10, 'track': 11, 'footway': 12, 'path': 13, 'steps': 14,
           'cycleway': 15, 'bridleway': 16, 'busway': 17, 'road': 7, 'corridor': 12}
RAIL = {'rail': 1, 'tram': 2, 'light_rail': 3, 'subway': 4, 'narrow_gauge': 5, 'funicular': 6, 'monorail': 7}
FOOT = {10, 12, 13, 14, 15, 16}
LM = {'Karlův most': 'karluv_most', 'Nuselský most': 'nuselsky_most'}   # mosty s modelem dominanty (data/landmarks)
t0 = time.time()


def log(*a):
    print('[%5.0fs]' % (time.time() - t0), *a, flush=True)


# ------------------------------------------------------------------ terén (DMR 5G L3 2 m, záložně L1)
_TER = {}


def _ter(lod, tx, tz):
    k = (lod, tx, tz)
    if k not in _TER:
        p = os.path.join(ROOT, 'data', 'terrain', 'L%d/%d_%d.dem' % (lod, tx, tz))
        if os.path.exists(p):
            vq, m = tilefmt.decode_tile(open(p, 'rb').read())
            _TER[k] = (tilefmt.dequantize(vq, m['offset'], m['quant']).astype(np.float64), m)
        else:
            _TER[k] = None
    return _TER[k]


def dmr(x, z):
    for lod in (3, 1):
        ts = crs.tile_size(lod)
        t = _ter(lod, int(math.floor(x / ts)), int(math.floor(z / ts)))
        if t is None:
            continue
        a, m = t
        st = m['step']
        fx, fz = (x - m['x0']) / st, (z - m['z0']) / st
        i, j = max(0, min(int(fx), m['nx'] - 2)), max(0, min(int(fz), m['nz'] - 2))
        u, v = fx - i, fz - j
        h = a[j, i] * (1 - u) * (1 - v) + a[j, i + 1] * u * (1 - v) + a[j + 1, i] * (1 - u) * v + a[j + 1, i + 1] * u * v
        if h == h:
            return float(h)
    return float('nan')


# ------------------------------------------------------------------ IPR Mosty 3D -> rastr nejvyšších bodů po 1 m
def ipr_raster():
    import DracoPy
    np0 = os.path.join(IPRD, 'nodepages', '0.json')
    if not os.path.exists(np0):
        log('IPR Mosty 3D chybí (%s), spusť pipeline/fetch/ipr_mosty.py; výšky jen odhadem' % IPRD)
        return {}
    nodes = {n['mesh']['geometry']['resource']: n for n in json.load(open(np0))['nodes'] if 'mesh' in n and not n.get('children')}
    top = {}
    R = 6378137.0
    ntri = 0
    for res, n in sorted(nodes.items()):
        p = os.path.join(IPRD, 'geom', '%d.drc' % res)
        if not os.path.exists(p):
            continue
        b = open(p, 'rb').read()
        b = gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b
        m = DracoPy.decode(b)
        c = n['obb']['center']
        P = np.asarray(m.points, np.float64)
        lon = np.degrees((P[:, 0] + c[0]) / R)
        lat = np.degrees(2 * np.arctan(np.exp((P[:, 1] + c[1]) / R)) - np.pi / 2)
        wx, wz = crs.lonlat_to_world(lon, lat)
        wx, wz, hy = np.asarray(wx), np.asarray(wz), P[:, 2] + c[2]
        F = np.asarray(m.faces, np.int64)
        ntri += len(F)
        for f in F:
            xa, za, ya = wx[f], wz[f], hy[f]
            ar = (xa[1] - xa[0]) * (za[2] - za[0]) - (xa[2] - xa[0]) * (za[1] - za[0])
            if abs(ar) < 0.05:
                continue
            i0, i1 = int(math.floor(xa.min())), int(math.ceil(xa.max()))
            j0, j1 = int(math.floor(za.min())), int(math.ceil(za.max()))
            if (i1 - i0) * (j1 - j0) > 400000:
                continue
            gx, gz = np.meshgrid(np.arange(i0, i1 + 1) + 0.5, np.arange(j0, j1 + 1) + 0.5)
            l1 = ((xa[1] - gx) * (za[2] - gz) - (xa[2] - gx) * (za[1] - gz)) / ar
            l2 = ((xa[2] - gx) * (za[0] - gz) - (xa[0] - gx) * (za[2] - gz)) / ar
            l3 = 1 - l1 - l2
            ins = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
            if not ins.any():
                continue
            yy = l1 * ya[0] + l2 * ya[1] + l3 * ya[2]
            for X, Z, Y in zip(gx[ins], gz[ins], yy[ins]):
                k = (int(X), int(Z))
                if Y > top.get(k, -1e9):
                    top[k] = float(Y)
    log('IPR Mosty 3D: %d listů, %d trojúhelníků, %d buněk 1 m' % (len(nodes), ntri, len(top)))
    return top


def ipr_cross(top, x, z, dx, dz, half=12.0, along=1.5):
    nx, nz = -dz, dx
    v = []
    for a in np.arange(-along, along + .01, 1.0):
        for b in np.arange(-half, half + .01, 1.0):
            o = top.get((int(math.floor(x + dx * a + nx * b)), int(math.floor(z + dz * a + nz * b))))
            if o is not None:
                v.append(o)
    return float(np.median(v)) if len(v) >= 4 else float('nan')


# ------------------------------------------------------------------ voda (data/osm/L1, vrstva water)
_WT = {}


def _water_tile(tx, tz):
    if (tx, tz) not in _WT:
        out = []
        p = os.path.join(ROOT, 'data', 'osm', 'L1', '%d_%d.pvt' % (tx, tz))
        if os.path.exists(p):
            t = V.decode_tile(open(p, 'rb').read())
            L = t['layers'].get('water')
            if L:
                q = L['quant']
                for f, parts in enumerate(V.iter_features(L)):
                    c = int(L['cols']['cls'][f])
                    if c == 7:
                        continue
                    rr = [np.stack([pp[:, 0] * q + tx * T1, pp[:, 1] * q + tz * T1], 1).astype(np.float64) for pp in parts]
                    r0 = rr[0]
                    big = (r0[:, 0].max() - r0[:, 0].min()) > 120 or (r0[:, 1].max() - r0[:, 1].min()) > 120
                    out.append((c == 1 and big, rr, r0[:, 0].min(), r0[:, 0].max(), r0[:, 1].min(), r0[:, 1].max()))
        _WT[(tx, tz)] = out
    return _WT[(tx, tz)]


def _pip(x, z, ring):
    xs, zs = ring[:, 0], ring[:, 1]
    xj, zj = np.roll(xs, 1), np.roll(zs, 1)
    c = ((zs > z) != (zj > z)) & (x < (xj - xs) * (z - zs) / (zj - zs + 1e-12) + xs)
    return bool(c.sum() % 2)


def water_at(x, z):
    """0 = sucho, 1 = jiná voda, 2 = řeka (velká plocha cls 1)"""
    for big, rr, a, b, c, d in _water_tile(int(math.floor(x / T1)), int(math.floor(z / T1))):
        if x < a or x > b or z < c or z > d:
            continue
        ins = _pip(x, z, rr[0])
        if ins:
            for h in rr[1:]:
                if _pip(x, z, h):
                    ins = False
                    break
        if ins:
            return 2 if big else 1
    return 0


# ------------------------------------------------------------------ PBF
def read_pbf():
    import osmium
    BW, CW = {}, {}
    fp = osmium.FileProcessor(PBF).with_locations().with_filter(osmium.filter.KeyFilter('highway', 'railway'))
    allw = []
    for o in fp:
        if not o.is_way():
            continue
        t = o.tags
        hw, rw = t.get('highway'), t.get('railway')
        if t.get('area') == 'yes':
            continue
        if hw is not None:
            h = hw[:-5] if hw.endswith('_link') else hw
            if h not in HIGHWAY:
                continue
            kind, cls = 'r', HIGHWAY[h]
        elif rw in RAIL:
            kind, cls = 't', RAIL[rw]
        else:
            continue
        try:
            locs = [(n.lon, n.lat) for n in o.nodes]
        except Exception:
            continue
        if len(locs) < 2:
            continue
        lon = np.array([q[0] for q in locs])
        lat = np.array([q[1] for q in locs])
        x, z = crs.lonlat_to_world(lon, lat)
        try:
            lay = max(-5, min(5, int(t.get('layer') or 0)))
        except ValueError:
            lay = 0
        w = dict(id=o.id, nodes=[n.ref for n in o.nodes], xy=np.stack([np.asarray(x), np.asarray(z)], 1), kind=kind, cls=cls, layer=lay,
                 name=t.get('bridge:name') or t.get('name') or '', tunnel=t.get('tunnel') not in (None, 'no'))
        if t.get('bridge') not in (None, 'no') and not w['tunnel']:
            BW[o.id] = w
        else:
            allw.append(w)
    bn = set()
    for w in BW.values():
        bn.update(w['nodes'])
    for w in allw:
        if not w['tunnel'] and any(r in bn for r in w['nodes']):
            CW[w['id']] = w
    log('PBF: %d mostních cest, %d navazujících' % (len(BW), len(CW)))
    return BW, CW, allw


# ------------------------------------------------------------------ graf a výšky
def grade(w):
    return 0.025 if w['kind'] == 't' else 0.06


def build(BW, CW, allw, top):
    # body grafu: uzly OSM ('n', ref) a mezilehlé vzorky ('s', way, i, k); na každé cestě seznam bodů a parametr s
    P = {}           # klíč -> [x, z]
    ADJ = collections.defaultdict(list)
    WP = {}          # way id -> [(klíč, s)]
    for wid, w in BW.items():
        xy, nd = w['xy'], w['nodes']
        seq = [(('n', nd[0]), 0.0)]
        P[('n', nd[0])] = xy[0]
        s = 0.0
        for i in range(len(nd) - 1):
            a, b = xy[i], xy[i + 1]
            L = float(np.hypot(*(b - a)))
            m = max(1, int(math.ceil(L / STEP)))
            prev = seq[-1][0]
            for k in range(1, m + 1):
                key = ('n', nd[i + 1]) if k == m else ('s', wid, i, k)
                P.setdefault(key, a + (b - a) * k / m)
                ADJ[prev].append((key, L / m))
                ADJ[key].append((prev, L / m))
                prev = key
                seq.append((key, s + L * k / m))
            s += L
        WP[wid] = seq
    # směr ve vzorku (pro příčný řez IPR) a kind/grade
    DIR, GR, WAYOF = {}, {}, collections.defaultdict(set)
    for wid, seq in WP.items():
        for j, (k, s) in enumerate(seq):
            WAYOF[k].add(wid)
            a = P[seq[max(0, j - 1)][0]]
            b = P[seq[min(len(seq) - 1, j + 1)][0]]
            d = b - a
            L = float(np.hypot(*d)) or 1.0
            DIR.setdefault(k, (d[0] / L, d[1] / L))
            GR[k] = min(GR.get(k, 1), grade(BW[wid]))
    keys = list(P)
    log('graf: %d bodů' % len(keys))
    # IPR (ne pod jiným mostem s vyšším layer do 14 m: příčný řez by vzal horní mostovku)
    SG = collections.defaultdict(list)
    for wid, w in BW.items():
        xy = w['xy']
        for i in range(len(xy) - 1):
            a, b = xy[i], xy[i + 1]
            for gx in range(int(math.floor(min(a[0], b[0]) / 32)), int(math.floor(max(a[0], b[0]) / 32)) + 1):
                for gz in range(int(math.floor(min(a[1], b[1]) / 32)), int(math.floor(max(a[1], b[1]) / 32)) + 1):
                    SG[(gx, gz)].append((w['layer'], a, b))
    LAY, HALF = {}, {}
    for wid, seq in WP.items():
        for k, _ in seq:
            LAY[k] = max(LAY.get(k, -9), BW[wid]['layer'])
            # příčný řez: silnice a tratě ±12 m, pěší cesty ±4 m (lávka nebo schody vedle mostu nesmí převzít jeho mostovku)
            HALF[k] = max(HALF.get(k, 0), 4.0 if BW[wid]['cls'] in FOOT and BW[wid]['kind'] == 'r' else 12.0)

    def under(k):
        x, z = P[k]
        la = LAY[k]
        for gx in range(int(math.floor((x - 14) / 32)), int(math.floor((x + 14) / 32)) + 1):
            for gz in range(int(math.floor((z - 14) / 32)), int(math.floor((z + 14) / 32)) + 1):
                for l2, a, b in SG.get((gx, gz), ()):
                    if l2 <= la:
                        continue
                    d = b - a
                    L2 = float(d @ d)
                    t = 0.0 if L2 == 0 else max(0.0, min(1.0, float((P[k] - a) @ d) / L2))
                    if math.hypot(*(P[k] - a - d * t)) < 14:
                        return True
        return False
    raw = {}
    nun = 0
    for k in keys:
        x, z = P[k]
        v = ipr_cross(top, float(x), float(z), *DIR[k], half=HALF[k]) if top else float('nan')
        if v == v:
            h = dmr(float(x), float(z))
            if h == h and v < h - 1.0:
                continue
            if under(k):
                nun += 1
                continue
            raw[k] = v
    log('IPR pod jiným mostem vynecháno: %d bodů' % nun)
    # medián po grafu do 10 m
    ipr = {}
    for k, v in raw.items():
        vals = [v]
        seen = {k: 0.0}
        hq = [(0.0, k)]
        while hq:
            d, c = heapq.heappop(hq)
            if d > seen.get(c, 1e18):
                continue
            for o, L in ADJ[c]:
                nd = d + L
                if nd <= 10.0 and nd < seen.get(o, 1e18):
                    seen[o] = nd
                    heapq.heappush(hq, (nd, o))
                    if o in raw:
                        vals.append(raw[o])
        ipr[k] = float(np.median(vals))
    log('IPR: %d z %d bodů' % (len(ipr), len(keys)))
    D0 = {k: dmr(float(P[k][0]), float(P[k][1])) for k in keys}
    # uzly: kolik mostních cest se jich dotýká (konec cesty = 1, průchod = 2)
    inc = collections.Counter()
    for wid, w in BW.items():
        nd = w['nodes']
        inc[nd[0]] += 1
        inc[nd[-1]] += 1
        for r in nd[1:-1]:
            inc[r] += 2
    n2c = collections.defaultdict(list)
    for wid, w in CW.items():
        for i, r in enumerate(w['nodes']):
            n2c[r].append((wid, i))
    ends = [k for k in keys if k[0] == 'n' and inc[k[1]] == 1]

    def along(w, i, dist):   # body na cestě w od vrcholu i oběma směry ve vzdálenosti dist (seznam [x,z])
        out = []
        xy = w['xy']
        for sg in (1, -1):
            s, j = 0.0, i
            while 0 <= j + sg < len(xy):
                a, b = xy[j], xy[j + sg]
                L = float(np.hypot(*(b - a)))
                if s + L >= dist:
                    t = (dist - s) / L if L > 0 else 0
                    out.append(a + (b - a) * t)
                    break
                s += L
                j += sg
        return out
    known = dict(ipr)
    for k in ends:
        if k in known:
            continue
        hs = []
        for wid, i in n2c.get(k[1], []):
            for dd in (20, 25, 30, 35, 40):
                for q in along(CW[wid], i, dd):
                    h = dmr(float(q[0]), float(q[1]))
                    if h == h:
                        hs.append(h)
        e = D0[k]
        if e == e:
            known[k] = max(e, min(float(np.median(hs)), e + 3.0)) if hs else e   # jen proti jámě DMR u opěry: zvednout nejvýš o 3 m, nikdy nesnížit
        else:
            known[k] = float(np.median(hs)) if hs else 200.0
    # harmonická interpolace neznámých (SOR po komponentách)
    Y = {}
    for k in keys:
        Y[k] = known.get(k, D0[k] if D0[k] == D0[k] else 200.0)
    unk = [k for k in keys if k not in known]
    # počáteční odhad: nejbližší známý bod po grafu
    if unk:
        best = {}
        hq = [(0.0, k, k) for k in known]
        heapq.heapify(hq)
        while hq:
            d, c, src = heapq.heappop(hq)
            if c in best:
                continue
            best[c] = src
            for o, L in ADJ[c]:
                if o not in best:
                    heapq.heappush(hq, (d + L, o, src))
        for k in unk:
            if k in best:
                Y[k] = known[best[k]]
        # řetězy mezi „zvláštními“ body (známé a uzly se stupněm ≠ 2): uvnitř lineárně, neznámé uzly harmonicky (SOR na malém grafu)
        spec = set(known) | {k for k in keys if len(ADJ[k]) != 2}
        chains = []
        done = set()
        for a in spec:
            for o, L in ADJ[a]:
                if (a, o) in done:
                    continue
                path, s, prev, cur = [], L, a, o
                while cur not in spec:
                    path.append((cur, s))
                    nx = [q for q in ADJ[cur] if q[0] != prev]
                    if not nx:
                        break
                    prev, (cur, L2) = cur, nx[0]
                    s += L2
                if cur not in spec:
                    continue
                done.add((a, o))
                done.add((cur, path[-1][0] if path else a))
                chains.append((a, cur, path, s))
        RW = collections.defaultdict(list)
        for a, b2, path, s in chains:
            if a != b2:
                RW[a].append((b2, 1.0 / max(s, 0.05)))
                RW[b2].append((a, 1.0 / max(s, 0.05)))
        ju = [k for k in spec if k not in known]
        for it in range(5000):
            mx = 0.0
            for k in ju:
                ws = RW[k]
                if not ws:
                    continue
                nv = sum(Y[o] * wt for o, wt in ws) / sum(wt for _, wt in ws)
                d = nv - Y[k]
                Y[k] += 1.5 * d
                mx = max(mx, abs(d))
            if mx < 1e-4:
                break
        for a, b2, path, s in chains:
            for c, sc in path:
                Y[c] = Y[a] + (Y[b2] - Y[a]) * sc / s if s > 0 else Y[a]
        log('interpolace: %d neznámých bodů, %d uzlů, %d řetězů, %d iterací' % (len(unk), len(ju), len(chains), it + 1))
    # meze pro body bez IPR: terén + 0,3 m, voda (světlá výška se sklonem náběhu)
    WET = {}
    for k in unk:
        WET[k] = water_at(float(P[k][0]), float(P[k][1]))
    lvl = {}
    if any(WET.values()):
        # hladina po shlucích: medián DMR mokrých bodů ve stejné komponentě grafu
        comp = {}
        for k in keys:
            if k in comp:
                continue
            st = [k]
            comp[k] = k
            while st:
                c = st.pop()
                for o, _ in ADJ[c]:
                    if o not in comp:
                        comp[o] = k
                        st.append(o)
        wl = collections.defaultdict(list)
        for k, v in WET.items():
            if v and D0[k] == D0[k]:
                wl[comp[k]].append(D0[k])
        lv = {c: float(np.median(v)) for c, v in wl.items()}
        src = []
        for k, v in WET.items():
            if v and comp[k] in lv:
                src.append((-(lv[comp[k]] + (7.0 if v == 2 else 2.0)), k))
        # kužel: y >= c - g*d po grafu jen přes neznámé body
        floor = {}
        hq = list(src)
        heapq.heapify(hq)
        while hq:
            nc, c = heapq.heappop(hq)
            c_ = -nc
            if floor.get(c, -1e9) >= c_:
                continue
            floor[c] = c_
            for o, L in ADJ[c]:
                if o in known:
                    continue
                v = c_ - GR.get(o, 0.06) * L
                if v > floor.get(o, -1e9):
                    heapq.heappush(hq, (-v, o))
        lvl = floor
    for k in unk:
        y = Y[k]
        if D0[k] == D0[k]:
            y = max(y, D0[k] + 0.3)
        if k in lvl:
            y = max(y, lvl[k])
        Y[k] = y
    # rampy z konců mostu po navazujících cestách
    by_node = collections.defaultdict(list)
    for w in list(CW.values()):
        for i, r in enumerate(w['nodes']):
            by_node[r].append((w['id'], i))
    ramps = []
    for k in ends:
        yE = Y[k]
        if D0[k] != D0[k] or yE - D0[k] <= 0.3:
            continue
        bwid = next(iter(WAYOF[k]))
        kind = BW[bwid]['kind']
        for wid, i in n2c.get(k[1], []):
            w = CW[wid]
            if w['kind'] != kind or w['cls'] == 14:
                continue
            g = 0.02 if kind == 't' else (0.08 if w['cls'] in FOOT else 0.05)
            seen = {k[1]}
            for sg in (1, -1):
                if not (0 <= i + sg < len(w['nodes'])):
                    continue
                walk_ramp(w, i, sg, yE, g, seen, CW, by_node, ramps)
    log('rampy: %d úseků' % len(ramps))
    return WP, P, Y, ipr, ramps, known


def walk_ramp(w, i, sg, yE, g, seen, CW, by_node, ramps, s0=0.0, depth=0):
    """klesající rampa po cestě w od vrcholu i směrem sg; na konci cesty pokračuje navazující cestou stejného druhu"""
    xy, nd = w['xy'], w['nodes']
    pts = [(float(xy[i][0]), float(xy[i][1]), yE - g * s0)]
    s, j = s0, i
    while 0 <= j + sg < len(xy):
        a, b = xy[j], xy[j + sg]
        L = float(np.hypot(*(b - a)))
        m = max(1, int(math.ceil(L / 4.0)))
        for q in range(1, m + 1):
            p = a + (b - a) * q / m
            ss = s + L * q / m
            y = yE - g * ss
            h = dmr(float(p[0]), float(p[1]))
            if h != h or y <= h + 0.06 or ss > 400:
                pts.append((float(p[0]), float(p[1]), y))
                ramps.append((w['id'], pts))
                return
            pts.append((float(p[0]), float(p[1]), y))
        s += L
        j += sg
    ramps.append((w['id'], pts))
    # pokračování za koncem cesty: navazující cesta stejného druhu, nejrovnější směr
    if depth >= 6 or nd[j] in seen:
        return
    seen.add(nd[j])
    dx, dz = xy[j] - xy[j - sg]
    dl = math.hypot(dx, dz) or 1
    best = None
    for wid, i2 in by_node.get(nd[j], []):
        if wid == w['id']:
            continue
        w2 = CW.get(wid)
        if w2 is None or w2['kind'] != w['kind'] or w2['cls'] == 14:
            continue
        for sg2 in (1, -1):
            if not (0 <= i2 + sg2 < len(w2['nodes'])):
                continue
            ex, ez = w2['xy'][i2 + sg2] - w2['xy'][i2]
            c = (dx * ex + dz * ez) / (dl * (math.hypot(ex, ez) or 1))
            if c > 0.5 and (best is None or c > best[0]):
                best = (c, w2, i2, sg2)
    if best:
        walk_ramp(best[1], best[2], best[3], yE, g, seen, CW, by_node, ramps, s, depth + 1)


# ------------------------------------------------------------------ výstup
def dp3(pts, tol=0.1):
    """Douglas-Peucker v 3D (x, z, y), konce zůstávají"""
    n = len(pts)
    if n <= 2:
        return list(range(n))
    A = np.asarray(pts)
    keep = np.zeros(n, bool)
    keep[0] = keep[-1] = True
    st = [(0, n - 1)]
    while st:
        a, b = st.pop()
        if b <= a + 1:
            continue
        p0, p1 = A[a], A[b]
        d = p1 - p0
        L2 = float(d @ d)
        Q = A[a + 1:b] - p0
        t = np.clip((Q @ d) / L2, 0, 1) if L2 > 0 else np.zeros(len(Q))
        e = np.linalg.norm(Q - np.outer(t, d), axis=1)
        m = int(np.argmax(e))
        if e[m] > tol:
            keep[a + 1 + m] = True
            st.append((a, a + 1 + m))
            st.append((a + 1 + m, b))
    return [i for i in range(n) if keep[i]]


def enc(pts):
    out = []
    px = pz = py = 0
    for x, z, y in pts:
        qx, qz, qy = int(round(x * 10)), int(round(z * 10)), int(round(y * 10))
        out += [qx - px, qz - pz, qy - py]
        px, pz, py = qx, qz, qy
    return out


def clusters(BW):
    par = {}

    def fd(a):
        while par.setdefault(a, a) != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    n2w = collections.defaultdict(list)
    for wid, w in BW.items():
        fd(wid)
        for r in w['nodes']:
            n2w[r].append(wid)
    for ws in n2w.values():
        for b in ws[1:]:
            a, c = fd(ws[0]), fd(b)
            if a != c:
                par[max(a, c)] = min(a, c)
    CL = collections.defaultdict(list)
    for wid in BW:
        CL[fd(wid)].append(wid)
    return list(CL.values())


def main():
    BW, CW, allw = read_pbf()
    top = ipr_raster()
    WP, P, Y, ipr, ramps, known = build(BW, CW, allw, top)
    ways = []
    lmw = set()
    summ = []
    for ws in clusters(BW):
        names = collections.Counter(BW[w]['name'] for w in ws if BW[w]['name'] and any(s in BW[w]['name'].lower() for s in ('most', 'viadukt', 'lávka', 'estakáda')))
        nm = names.most_common(1)[0][0] if names else ''
        L = sum(float(np.hypot(*np.diff(BW[w]['xy'], axis=0).T).sum()) for w in ws)
        ni = sum(1 for w in ws for k, _ in WP[w] if k in ipr)
        nt = sum(len(WP[w]) for w in ws)
        if nm in LM:
            lmw.update(ws)
        if nm and L >= 40:
            summ.append({'name': nm, 'ways': sorted(ws), 'L': round(L), 'ipr': round(ni / max(1, nt), 2), 'lm': LM.get(nm)})
    for wid in sorted(BW):
        seq = WP[wid]
        pts = [(float(P[k][0]), float(P[k][1]), Y[k]) for k, _ in seq]
        keep = dp3(pts, 0.1)
        pts = [pts[i] for i in keep]
        flags = (1 if BW[wid]['kind'] == 't' else 0) | (2 if wid in lmw else 0) | (4 if any(k in ipr for k, _ in seq) else 0)
        ways.append([wid, flags, enc(pts)])
    rr = []
    for wid, pts in ramps:
        if len(pts) < 2:
            continue
        keep = dp3(pts, 0.1)
        rr.append([wid, 0, enc([pts[i] for i in keep])])
    rr.sort(key=lambda r: (r[0], r[2][:3]))
    summ.sort(key=lambda s: s['name'])
    src = {'osm_pbf_sha256': hashlib.sha256(open(PBF, 'rb').read()).hexdigest()}
    sj = os.path.join(IPRD, 'source.json')
    if os.path.exists(sj):
        src['ipr'] = json.load(open(sj))
    doc = {'format': 'PBR1', 'version': 1, 'quant': 0.1,
           'license': 'ODbL 1.0 (osy z OSM); výšky odvozené z dat CC BY 4.0',
           'attribution': 'osy mostů © přispěvatelé OpenStreetMap, ODbL; výšky mostovek: data base © IPR Praha (Mosty 3D), CC BY 4.0, odvozeno; '
                          'terén DMR 5G © ČÚZK, CC BY 4.0',
           'source': src, 'counts': {'ways': len(ways), 'ramps': len(rr), 'ipr_points': len(ipr), 'points': len(P)},
           'ways': ways, 'ramps': rr, 'bridges': summ}
    os.makedirs(OUT, exist_ok=True)
    s = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
    open(os.path.join(OUT, 'bridges.json'), 'w').write(s)
    log('zapsáno data/bridges/bridges.json: %d cest, %d ramp, %.0f kB (gzip %.0f kB)' % (len(ways), len(rr), len(s) / 1024, len(gzip.compress(s.encode())) / 1024))


if __name__ == '__main__':
    main()
