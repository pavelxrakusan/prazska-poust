"""Městské části IPR (57) -> beta2/data/sectors/sectors.json (sektory strategické mapy).

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/sectors.py

Zjednodušení ~10 m se dělá po sdílených obloucích (vrcholy společné dvěma MČ se nikdy neodstraní a oblouk se
zjednodušuje stejně z obou stran), takže sousední MČ na sebe po zjednodušení navazují bez mezer. Sousednost =
společná hranice (>= 1 sdílená hrana). Licence CC BY 4.0, „data base © IPR Praha“.
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
import numpy as np  # noqa: E402

SRC = os.path.join(crs.ROOT, '.cache', 'beta2', 'ipr_mc', 'mestske_casti.geojson')
OUT = os.path.join(crs.ROOT, 'beta2', 'data', 'sectors')
ATTRIB = 'data base © IPR Praha, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); zjednodušeno'
TOL = 10.0


def keyof(p):
    return (int(round(p[0] * 100)), int(round(p[1] * 100)))


def load():
    g = json.load(open(SRC, encoding='utf8'))
    sectors = []
    for f in g['features']:
        pr = f['properties']
        geom = f['geometry']
        polys = [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']
        rings = []   # (polygon_index, ring_index, array)
        for pi, poly in enumerate(polys):
            for ri, r in enumerate(poly):
                a = np.asarray(r, dtype=np.float64)
                x, z = crs.sjtsk_to_world(a[:, 0], a[:, 1])
                p = np.stack([x, z], axis=1)
                if np.array_equal(p[0], p[-1]):
                    p = p[:-1]
                rings.append((pi, ri, p))
        # plocha originálu (SHAPE__Area v atributech je ve Web Mercatoru, tj. ~2,4x větší)
        area = 0.0
        for pi in set(r[0] for r in rings):
            ar = sorted(abs(V.ring_area(p)) for q, _ri, p in rings if q == pi)
            area += ar[-1] - sum(ar[:-1])
        sectors.append(dict(code=int(pr['kod_mc']), name=pr['nazev_mc'], short=pr['nazev_1'], rings=rings, area_src=area))
    return sectors


def build():
    secs = load()
    # členství vrcholů
    member = {}
    for si, s in enumerate(secs):
        for _pi, _ri, p in s['rings']:
            for q in p:
                member.setdefault(keyof(q), set()).add(si)
    cache = {}
    border = {}     # (a,b) -> délka společné hranice (m)

    def simp_arc(arc):
        """oblouk včetně koncových vrcholů; kanonický směr kvůli stejnému výsledku z obou stran."""
        ka, kb = keyof(arc[0]), keyof(arc[-1])
        rev = ka > kb or (ka == kb and keyof(arc[1]) > keyof(arc[-2]))
        a = arc[::-1] if rev else arc
        key = (tuple(keyof(v) for v in a[:2]), tuple(keyof(v) for v in a[-2:]), len(a))
        if key not in cache:
            cache[key] = a[V.dp_mask(a, TOL)]
        r = cache[key]
        return r[::-1] if rev else r

    out_sectors = []
    for si, s in enumerate(secs):
        polys = {}
        for pi, ri, p in s['rings']:
            n = len(p)
            ms = [member[keyof(q)] for q in p]
            # hrana i -> i+1 sdílená s: průnik množin
            edge = [ms[i] & ms[(i + 1) % n] for i in range(n)]
            for i in range(n):
                for o in edge[i]:
                    if o != si:
                        a, b = sorted((si, o))
                        d = float(np.hypot(*(p[(i + 1) % n] - p[i])))
                        border[(a, b)] = border.get((a, b), 0.0) + d / 2   # obě MČ ji započítají -> /2
            # uzly oblouků: změna množiny sdílení hran
            junc = [i for i in range(n) if edge[i - 1] != edge[i]]
            if len(junc) < 2:
                r = V.simplify_ring(p, TOL)
                simp = r if r is not None else p
            else:
                parts = []
                for k in range(len(junc)):
                    i0, i1 = junc[k], junc[(k + 1) % len(junc)]
                    idx = list(range(i0, i1 + 1)) if i1 > i0 else list(range(i0, n)) + list(range(0, i1 + 1))
                    arc = simp_arc(p[idx])
                    parts.append(arc[:-1])
                simp = np.concatenate(parts)
            polys.setdefault(pi, []).append(simp)
        # vnější = největší
        out_polys = []
        for pi, rs in polys.items():
            big = int(np.argmax([abs(V.ring_area(r)) for r in rs]))
            rs = [rs[big]] + [r for i, r in enumerate(rs) if i != big]
            out_polys.append(V.normalize_polygon(rs))
        out_sectors.append(out_polys)
    # výstup
    result = []
    for si, (s, polys) in enumerate(zip(secs, out_sectors)):
        area = 0.0
        cx = cz = 0.0
        allv = []
        for rs in polys:
            for i, r in enumerate(rs):
                a = V.ring_area(r)
                area += a
                if i == 0:
                    c = _cent(r)
                    cx += c[0] * a
                    cz += c[1] * a
                allv.append(r)
        cx /= area
        cz /= area
        v = np.concatenate(allv)
        nb = []
        for (a, b), d in border.items():
            if si in (a, b):
                o = b if si == a else a
                nb.append(dict(code=secs[o]['code'], border_m=round(d, 1)))
        nb.sort(key=lambda t: -t['border_m'])
        result.append(dict(
            code=s['code'], name=s['name'], short=s['short'], centroid=[round(cx, 1), round(cz, 1)],
            area_km2=round(area / 1e6, 4), area_src_km2=round(s['area_src'] / 1e6, 4),
            bbox=[round(float(v[:, 0].min()), 1), round(float(v[:, 1].min()), 1), round(float(v[:, 0].max()), 1),
                  round(float(v[:, 1].max()), 1)],
            neighbors=nb,
            polygons=[[np.round(r, 1).ravel().tolist() for r in rs] for rs in polys]))
    result.sort(key=lambda t: t['code'])
    doc = dict(format='sectors', version=1, crs=dict(epsg=5514, E0=crs.E0, N0=crs.N0,
               world='world_x = E - E0, world_z = -(N - N0); polygons[i] = [vnější, díry…], kruh = [x0,z0,x1,z1,…] bez '
                     'uzavíracího bodu, vnější kruh má kladnou plochu (shoelace v x,z)'),
               license='CC BY 4.0', attribution=ATTRIB, built=datetime.date.today().isoformat(),
               source='IPR Praha, MAP_CUR_MAP_MESTSKECASTI_P (stažení 2026-12-17)', simplifyToleranceM=TOL,
               count=len(result), sectors=result)
    path = os.path.join(OUT, 'sectors.json')
    os.makedirs(OUT, exist_ok=True)
    with open(path, 'w', encoding='utf8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    man = dict(format='sectors', version=1, file='sectors.json', bytes=os.path.getsize(path), sha256=V.sha256_file(path),
               count=len(result), license='CC BY 4.0', attribution=ATTRIB, simplifyToleranceM=TOL,
               built=doc['built'], vertices=int(sum(len(r) // 2 for s in result for pl in s['polygons'] for r in pl)))
    V.write_json(os.path.join(OUT, 'manifest.json'), man)
    print('hotovo: %d MČ, %d B, %d vrcholů' % (len(result), man['bytes'], man['vertices']))


def _cent(r):
    x, z = r[:, 0], r[:, 1]
    x1, z1 = np.roll(x, -1), np.roll(z, -1)
    cr = x * z1 - x1 * z
    a = cr.sum() / 2
    return ((x + x1) * cr).sum() / (6 * a), ((z + z1) * cr).sum() / (6 * a)


if __name__ == '__main__':
    build()
