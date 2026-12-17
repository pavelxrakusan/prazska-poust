"""Strategická mapa: surová ekonomika sektorů z RÚIAN, OSM a DMR a převod na herní stupnici 1–10."""
import glob
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs, tilefmt  # noqa: E402
from pipeline.build import bld_io  # noqa: E402
from pipeline.build import strategy_lib as L  # noqa: E402
import numpy as np  # noqa: E402

# RÚIAN využití (číselník codelists.vyuziti)
U_BYTOVY, U_RODINNY, U_BYDLENI, U_REKREACE = 6, 7, 3, 8
U_PRUMYSL = (1, 12)
U_SLUZBY = (5, 9, 10, 11, 14, 15)
PEOPLE_PER_FLAT = 2.1       # průměr Praha (~1,3 M obyvatel / ~620 tis. bytů)
FLAT_M2 = 70.0              # odhad podlahové plochy bytu při chybějícím údaji
WATER_W = {'water_works': 3000.0, 'water_tower': 800.0, 'reservoir_covered': 800.0, 'pumping_station': 500.0,
           'water_well': 100.0, 'water_tap': 0.0}

RESOURCES = ('nabor', 'benzin', 'voda', 'cukr', 'lecba', 'obrana')


def sample_line(p, step=20.0):
    """Body rovnoměrně po lomené čáře (n,2) po ~step m (vždy aspoň střed)."""
    d = np.hypot(*np.diff(p, axis=0).T)
    c = np.concatenate([[0], np.cumsum(d)])
    n = max(1, int(round(c[-1] / step)))
    t = (np.arange(n) + 0.5) * c[-1] / n
    return np.stack([np.interp(t, c, p[:, 0]), np.interp(t, c, p[:, 1])], axis=1), c[-1] / n


def buildings(S, n):
    """RÚIAN: byty v bytových domech, rodinné domy, průmysl a služby po sektorech."""
    keys = ('byty_bd', 'byty_bd_udaj', 'rd', 'bd_count', 'prum_m2', 'sluzby_m2', 'budov')
    acc = {k: np.zeros(n) for k in keys}
    T = crs.tile_size(1)
    files = sorted(glob.glob(os.path.join(L.DATA, 'buildings', 'L1', '*.bin')))
    for f in files:
        t = bld_io.decode_tile(open(f, 'rb').read())
        r = t['rec']
        if not len(r):
            continue
        x = t['tx'] * T + r['cx'].astype(np.float64) * 0.1
        z = t['tz'] * T + r['cz'].astype(np.float64) * 0.1
        lab = S.label(x, z)
        vy = r['vyuziti']
        zast = np.where(r['zastavena'] > 0, r['zastavena'], r['area']).astype(np.float64)
        pod = r['podlazi'].astype(np.float64)
        pod = np.where(pod > 0, pod, np.maximum(1.0, np.round(r['eave'] * 0.1 / 3.0)))
        by = r['byty'].astype(np.float64)
        has = (by != 65535) & (by > 0)
        est = np.maximum(1.0, np.round(pod * zast * 0.8 / FLAT_M2))
        flats = np.where(has, by, est)
        bd = vy == U_BYTOVY
        np.add.at(acc['byty_bd'], lab[bd], flats[bd])
        np.add.at(acc['byty_bd_udaj'], lab[bd & has], by[bd & has])
        np.add.at(acc['bd_count'], lab[bd], 1)
        rd = (vy == U_RODINNY) | (vy == U_BYDLENI)
        np.add.at(acc['rd'], lab[rd], np.where(has, by, 1.0)[rd])
        pr = np.isin(vy, U_PRUMYSL)
        np.add.at(acc['prum_m2'], lab[pr], zast[pr])
        sl = np.isin(vy, U_SLUZBY)
        np.add.at(acc['sluzby_m2'], lab[sl], zast[sl])
        np.add.at(acc['budov'], lab, 1)
    return acc


def osm_tiles(S, n):
    """OSM dlaždice: průmyslové plochy, vodní plochy a toky."""
    acc = {k: np.zeros(n) for k in ('ind_m2', 'water_m2', 'river_m')}
    for t in L.osm_tiles():
        if 'areas' in t['layers']:
            for f, rings, Ly in L.layer_rings(t, 'areas'):
                if int(Ly['cols']['cls'][f]) != 10:
                    continue
                a = abs(V_area(rings[0])) - sum(abs(V_area(h)) for h in rings[1:])
                c = rings[0].mean(axis=0)
                acc['ind_m2'][S.label(c[0], c[1])[0]] += max(a, 0.0)
        if 'water' in t['layers']:
            for f, rings, Ly in L.layer_rings(t, 'water'):
                if int(Ly['cols']['cls'][f]) not in (2, 3, 5):
                    continue
                a = abs(V_area(rings[0])) - sum(abs(V_area(h)) for h in rings[1:])
                c = rings[0].mean(axis=0)
                acc['water_m2'][S.label(c[0], c[1])[0]] += max(a, 0.0)
        if 'waterways' in t['layers']:
            for f, rings, Ly in L.layer_rings(t, 'waterways'):
                cls = int(Ly['cols']['cls'][f])
                if cls not in (1, 3) or int(Ly['cols']['tunnel'][f]) != 0:
                    continue
                pts, step = sample_line(rings[0])
                lab = S.label(pts[:, 0], pts[:, 1])
                np.add.at(acc['river_m'], lab, step)
    return acc


def V_area(p):
    x, z = p[:, 0], p[:, 1]
    return 0.5 * float(np.sum(x * np.roll(z, -1) - np.roll(x, -1) * z))


def terrain(S, n):
    """Členitost: převýšení (p95 − p5) a průměrný sklon po sektorech z dlaždic L1 (10 m, vzorek po 40 m)."""
    h_by = [[] for _ in range(n)]
    sl_by = [[] for _ in range(n)]
    for f in sorted(glob.glob(os.path.join(L.DATA, 'terrain', 'L1', '*.dem'))):
        vq, meta = tilefmt.decode_tile(open(f, 'rb').read())
        h = tilefmt.dequantize(vq, meta['offset'], meta['quant']).astype(np.float64)
        step = meta['step']
        gz, gx = np.gradient(h, step)
        slope = np.degrees(np.arctan(np.hypot(gx, gz)))
        sub = slice(0, meta['nx'] - 1, 4)
        hh, ss = h[sub, sub], slope[sub, sub]
        jj, ii = np.meshgrid(np.arange(0, meta['nz'] - 1, 4), np.arange(0, meta['nx'] - 1, 4), indexing='ij')
        xs = meta['x0'] + ii * step
        zs = meta['z0'] + jj * step
        ok = np.isfinite(hh) & np.isfinite(ss)
        if not ok.any():
            continue
        lab = S.label(xs[ok], zs[ok])
        hv, sv = hh[ok], ss[ok]
        for s in np.unique(lab):
            m = lab == s
            h_by[s].append(hv[m])
            sl_by[s].append(sv[m])
    relief = np.zeros(n)
    slope = np.zeros(n)
    hmean = np.zeros(n)
    for i in range(n):
        hv = np.concatenate(h_by[i]) if h_by[i] else np.zeros(1)
        sv = np.concatenate(sl_by[i]) if sl_by[i] else np.zeros(1)
        relief[i] = np.percentile(hv, 95) - np.percentile(hv, 5)
        slope[i] = sv.mean()
        hmean[i] = hv.mean()
    return dict(relief_m=relief, slope_deg=slope, h_mean=hmean)


def points_by_sector(S, pts, n, w=None):
    out = np.zeros(n)
    if not len(pts):
        return out
    a = np.asarray(pts, dtype=np.float64)
    lab = S.label(a[:, 0], a[:, 1])
    np.add.at(out, lab, 1.0 if w is None else np.asarray(w, dtype=np.float64))
    return out


def dedupe_hospitals(rows):
    """Nemocnice z uzlů a ploch: sloučit stejné jméno do 400 m nebo cokoli do 120 m; zůstane největší plocha."""
    rows = sorted(rows, key=lambda r: (-r[3], r[2]))
    keep = []
    for r in rows:
        dup = False
        for k in keep:
            d = math.hypot(r[0] - k[0], r[1] - k[1])
            if d < 120 or (r[4] and r[4] == k[4] and d < 400):
                dup = True
                break
        if not dup:
            keep.append(r)
    return keep


def raw(S, osm):
    """-> dict jméno -> pole (n,) všech surových veličin."""
    n = len(S.items)
    R = {}
    R.update(buildings(S, n))
    R.update(osm_tiles(S, n))
    R.update(terrain(S, n))
    R['fuel'] = points_by_sector(S, [p[:2] for p in osm['fuel']], n)
    R['shops'] = points_by_sector(S, [p[:2] for p in osm['shop']], n)
    R['services'] = points_by_sector(S, [p[:2] for p in osm['service']], n)
    hosp = dedupe_hospitals(osm['hospital'])
    R['hospitals'] = points_by_sector(S, [p[:2] for p in hosp], n)
    R['hospital_m2'] = points_by_sector(S, [p[:2] for p in hosp], n, [p[3] for p in hosp])
    R['clinics'] = points_by_sector(S, [p[:2] for p in osm['clinic']], n)
    wk = [p for p in osm['water'] if WATER_W.get(p[3], 300.0) > 0]
    R['waterworks'] = points_by_sector(S, [p[:2] for p in wk], n)
    R['waterworks_w'] = points_by_sector(S, [p[:2] for p in wk], n, [WATER_W.get(p[3], 300.0) for p in wk])
    # odvozené suroviny
    R['byty_rd'] = R['rd']
    R['populace'] = np.round(R['byty_bd'] * PEOPLE_PER_FLAT + R['rd'] * 3.0)
    R['nabor_raw'] = R['byty_bd']
    R['benzin_raw'] = R['ind_m2'] + 2.0 * R['prum_m2'] + 15000.0 * R['fuel']
    R['voda_raw'] = R['river_m'] + R['water_m2'] / 40.0 + R['waterworks_w']
    R['cukr_raw'] = R['shops'] + 0.5 * R['services'] + R['sluzby_m2'] / 400.0
    R['lecba_raw'] = R['hospitals'] + R['hospital_m2'] / 20000.0 + 0.1 * R['clinics']
    R['obrana_raw'] = np.sqrt(np.maximum(R['relief_m'], 0.0) * np.maximum(R['slope_deg'], 0.0))
    return R


def to_scale(v):
    """Surová hodnota -> 1..10 (int). Kombinace pořadí (percentil) a poměru k největší hodnotě (odmocnina):
    každý sektor s nenulovou hodnotou má aspoň 1, největší 10."""
    v = np.asarray(v, dtype=np.float64)
    n = len(v)
    order = np.argsort(np.argsort(v, kind='stable'), kind='stable')
    pct = order / max(1, n - 1)
    ratio = np.sqrt(np.clip(v / max(v.max(), 1e-9), 0, 1))
    s = 0.5 * pct + 0.5 * ratio
    return np.clip(np.rint(1 + 9 * s), 1, 10).astype(int)
