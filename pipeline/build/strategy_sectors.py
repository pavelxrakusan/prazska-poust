"""Strategická mapa: zjednodušení hranic na ~50 m (po sdílených obloucích), herní stupnice a počáteční rozdělení."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import osm_vec as V  # noqa: E402
from pipeline.build import strategy_data as D  # noqa: E402
import numpy as np  # noqa: E402

TOL = 50.0


def _key(p):
    return (int(round(p[0] * 10)), int(round(p[1] * 10)))


def simplify(S, tol=TOL):
    """-> seznam (podle S.items) polygonů [[kruh ndarray…]…]; sdílené oblouky se zjednodušují stejně z obou stran.
    Vychází ze zjednodušených hranic sectors.json (10 m), vrcholy společné dvěma MČ se nikdy neruší."""
    member = {}
    rings = []
    for si, s in enumerate(S.items):
        for pi, poly in enumerate(s['polygons']):
            for ri, r in enumerate(poly):
                p = np.asarray(r, dtype=np.float64).reshape(-1, 2)
                rings.append((si, pi, ri, p))
                for q in p:
                    member.setdefault(_key(q), set()).add(si)
    cache = {}

    def simp_arc(arc):
        ka, kb = _key(arc[0]), _key(arc[-1])
        rev = ka > kb or (ka == kb and _key(arc[1]) > _key(arc[-2]))
        a = arc[::-1] if rev else arc
        key = (tuple(_key(v) for v in a[:2]), tuple(_key(v) for v in a[-2:]), len(a))
        if key not in cache:
            cache[key] = a[V.dp_mask(a, tol)]
        r = cache[key]
        return r[::-1] if rev else r

    out = [[[] for _ in s['polygons']] for s in S.items]
    for si, pi, ri, p in rings:
        n = len(p)
        ms = [member[_key(q)] for q in p]
        edge = [ms[i] & ms[(i + 1) % n] for i in range(n)]
        junc = [i for i in range(n) if edge[i - 1] != edge[i]]
        if len(junc) < 2:
            r = V.simplify_ring(p, tol)
            simp = r if r is not None else p
        else:
            parts = []
            for k in range(len(junc)):
                i0, i1 = junc[k], junc[(k + 1) % len(junc)]
                idx = list(range(i0, i1 + 1)) if i1 > i0 else list(range(i0, n)) + list(range(0, i1 + 1))
                arc = simp_arc(p[idx])
                parts.append(arc[:-1])
            simp = np.concatenate(parts)
        if len(simp) >= 3:
            out[si][pi].append(simp)
    res = []
    for si, polys in enumerate(out):
        pl = []
        for rs in polys:
            if not rs:
                continue
            pl.append(V.normalize_polygon(rs))
        res.append(pl)
    return res


# ------------------------------------------------------------------------------------------------ počáteční rozdělení

def mulberry32(seed):
    """Stejný generátor lze napsat v JS (32bitová aritmetika): vrací funkci -> float v [0,1)."""
    state = [seed & 0xFFFFFFFF]

    def rnd():
        state[0] = (state[0] + 0x6D2B79F5) & 0xFFFFFFFF
        t = state[0]
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0
    return rnd


def campaign_owners(items):
    """Kampaň: hráč jih (Praha 12, Libuš, Kunratice, Šeberov); Syndikát = centrum (do 7,5 km od středu) a sever;
    Pouštní klany = zbytek (východ a západ)."""
    cx, cz = D.CENTER_XZ
    own = {}
    for s in items:
        c = s['code']
        x, z = s['centroid']
        if c in D.START_PLAYER:
            own[c] = D.OWN_PLAYER
        elif math.hypot(x - cx, z - cz) <= D.SYND_RADIUS_M or (z - cz <= D.SYND_NORTH_DZ and abs(x - cx) <= D.SYND_NORTH_DX):
            own[c] = D.OWN_SYND
        else:
            own[c] = D.OWN_CLANS
    return own


def free_owners(items, values, seed):
    """Volný režim: vyvážené rozdělení tří frakcí (podle součtu herní hodnoty sektorů) deterministicky ze semínka.

    Algoritmus (portovatelný do JS s mulberry32): 1. první zárodek = sektor s indexem floor(rnd()*n); další dva
    nejvzdálenější od už zvolených (max z min vzdáleností těžišť, remízu řeší nižší kód). 2. Dokud jsou volné sektory:
    frakce s nejmenším součtem hodnoty (remíza: nižší pořadí frakce) vezme ze sousedů svých sektorů volný sektor
    s nejvyšší hodnotou + rnd()*0.35; nemá-li souseda, vezme nejbližší volný k svému zárodku.
    Pořadí frakcí: odboj, syndikat, klany. items = sektory seřazené podle kódu, values = herní hodnota sektoru."""
    rnd = mulberry32(seed)
    n = len(items)
    idx = {s['code']: i for i, s in enumerate(items)}
    cen = np.array([s['centroid'] for s in items])
    owner = [-1] * n
    seeds = [int(math.floor(rnd() * n))]
    for _ in range(2):
        best, bd = -1, -1.0
        for i in range(n):
            if i in seeds:
                continue
            d = min(math.hypot(*(cen[i] - cen[j])) for j in seeds)
            if d > bd + 1e-9:
                best, bd = i, d
        seeds.append(best)
    tot = [0.0, 0.0, 0.0]
    for f, i in enumerate(seeds):
        owner[i] = f
        tot[f] += values[i]
    free = n - 3
    while free > 0:
        f = min(range(3), key=lambda k: (tot[k], k))
        cand = set()
        for i in range(n):
            if owner[i] == f:
                for nb in items[i]['neighbors']:
                    j = idx[nb['code']]
                    if owner[j] < 0:
                        cand.add(j)
        if cand:
            pick = max(sorted(cand), key=lambda j: values[j] + rnd() * 0.35)
        else:
            fr = [i for i in range(n) if owner[i] < 0]
            pick = min(fr, key=lambda j: (math.hypot(*(cen[j] - cen[seeds[f]])), j))
        owner[pick] = f
        tot[f] += values[pick]
        free -= 1
    names = (D.OWN_PLAYER, D.OWN_SYND, D.OWN_CLANS)
    return [names[o] for o in owner], tot
