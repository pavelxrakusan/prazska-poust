"""Sestavení dlaždic budov beta2 (beta2/data/buildings/L1/{tx}_{tz}.bin + manifest.json) z RÚIAN, rastru relativních
výšek IPR a terénu DMR 5G. Formát: beta2/data/buildings/README.md, kodér/dekodér pipeline/build/bld_io.py.

  python pipeline/build/buildings.py --bbox praha          # celá Praha -> beta2/data/buildings/
  python pipeline/build/buildings.py --bbox home           # vývojový běh nad domácím výřezem -> .cache/beta2/bld_home/
Před tím: fetch/ruian_budovy.py, fetch/ipr_vysky_raster.py (stejné --bbox) a build/terrain.py.
"""
import argparse
import collections
import datetime
import gzip
import hashlib
import json
import multiprocessing
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import bld_geom, bld_io, bld_raster, bld_roof  # noqa: E402
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402

CACHE = os.path.join(crs.ROOT, '.cache', 'beta2')
DP_EPS = 0.3
MIN_AREA = 1.0     # m2; menší půdorysy (chyby v RÚIAN) se vyřazují
ATTRIB = ('Budovy: RÚIAN © ČÚZK, CC BY 4.0; výšky budov data base © IPR Praha, CC BY 4.0; DMR 5G © ČÚZK; '
          'odvozeno (výšky, typy střech)')

G = {}   # sdílené (fork): terén, budovy po dlaždicích


def load_buildings(bbox):
    """Načte RÚIAN, vrátí (dlaždice -> seznam budov, statistika vstupu)."""
    src = os.path.join(CACHE, 'ruian_budovy', 'budovy_%s.geojsonl.gz' % bbox)
    stat = collections.Counter()
    tiles = collections.defaultdict(list)
    T = crs.tile_size(1)
    for line in gzip.open(src, 'rt', encoding='utf8'):
        f = json.loads(line)
        stat['vstup'] += 1
        p = f['properties']
        g = f['geometry']
        if not g or not g.get('coordinates'):
            stat['vyrazeno_bez_geometrie'] += 1
            continue
        if p.get('nespravny'):
            stat['vyrazeno_nespravny'] += 1
            continue
        polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        rings = []
        for poly in polys:
            for k, ring in enumerate(poly):
                r = np.asarray(ring, dtype=np.float64)
                if len(r) > 1 and (r[0] == r[-1]).all():
                    r = r[:-1]
                if len(r) < 3:
                    continue
                x, z = crs.sjtsk_to_world(r[:, 0], r[:, 1])
                r = np.column_stack([x, z])
                want_pos = (k == 0)
                if (bld_geom.signed_area(r) > 0) != want_pos:
                    r = r[::-1]
                rings.append(r)
        if not rings or bld_geom.signed_area(rings[0]) <= 0:
            stat['vyrazeno_bez_prstence'] += 1
            continue
        area = sum(bld_geom.signed_area(r) for r in rings)
        if area < MIN_AREA:
            stat['vyrazeno_plocha_pod_1m2'] += 1
            continue
        # zjednodušení; kontrola, že plocha vnějšího prstence se nezměnila o víc než 10 %
        simp = []
        for r in rings:
            s = bld_geom.simplify_ring(r, DP_EPS)
            a0, a1 = abs(bld_geom.signed_area(r)), abs(bld_geom.signed_area(s))
            if a1 < 0.9 * a0 or (bld_geom.signed_area(s) > 0) != (bld_geom.signed_area(r) > 0):
                s = r
                stat['dp_vraceno_puvodni'] += 1
            simp.append(s)
        cx, cz = bld_geom.centroid(max(simp[:1] + [r for r in simp if bld_geom.signed_area(r) > 0], key=bld_geom.signed_area))
        key = (int(np.floor(cx / T)), int(np.floor(cz / T)))
        tiles[key].append({'rings': simp, 'orig_pts': sum(len(r) for r in rings), 'attrs': p, 'area': area,
                           'multi': g['type'] != 'Polygon', 'key': (cx, cz)})
        stat['pouzito'] += 1
    return tiles, stat


def year_of(ms):
    if not ms:
        return 0
    try:
        y = (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=int(ms))).year
    except (OverflowError, ValueError):
        return 0
    return y if 1000 <= y <= 2100 else 0


def u(v, lo=0, hi=2 ** 32 - 1):
    return int(min(max(v, lo), hi)) if v is not None else 0


def q(v, m=0.1, lo=0, hi=65535):
    return int(min(max(round(v / m), lo), hi))


def azim_code(ang):
    return int(round((ang % (2 * np.pi)) / (2 * np.pi) * bld_io.AZ_STEPS)) % bld_io.AZ_STEPS


def process_tile(key):
    tx, tz = key
    items_in = G['tiles'][key]
    rast = bld_raster.RasterStore()
    T = crs.tile_size(1)
    ox, oz = tx * T, tz * T
    items = []
    st = collections.Counter()
    st['budov'] = len(items_in)
    for b in sorted(items_in, key=lambda b: (b['attrs'].get('kod') or 0)):
        p = b['attrs']
        r = bld_roof.analyze(b['rings'], p, b['area'], rast, G['terr'])
        flags = (bld_io.FLAG_MULTI if b['multi'] else 0) | (bld_io.FLAG_ROOF_FALLBACK if r['roof_fallback'] else 0)
        if r['hsrc'] != 0:
            flags |= bld_io.FLAG_NO_RASTER
        t = r['type']
        slope_deg = int(round(np.degrees(r['slope'])))
        rec = dict(
            kod=u(p.get('kod')), iskn=u(p.get('isknbudovaid')),
            zastavena=u(p.get('zastavenaplocha')), podlahova=u(p.get('podlahovaplocha')),
            obestaveny=u(p.get('obestavenyprostor')), cast_obce=u(p.get('castobce')),
            foot=q(r['foot'] - bld_io.FOOT_OFFSET, 0.1), eave=q(r['eave']), ridge=q(r['ridge']),
            cx=q(r['cx'] - ox, 0.1, -32768, 32767), cz=q(r['cz'] - oz, 0.1, -32768, 32767),
            rect_a=q(r['ra']), rect_b=q(r['rb']), ridge_len=q(r['ridge_len']), ridge_off=q(r['off'], 0.1, -32768, 32767),
            byty=65535 if p.get('pocetbytu') is None else u(p.get('pocetbytu'), 0, 65534), rok=year_of(p.get('dokonceni')),
            area=u(round(b['area']), 0, 65535),
            podlazi=u(p.get('pocetpodlazi'), 0, 255), vyuziti=u(p.get('zpusobvyuzitikod'), 0, 255),
            konstrukce=u(p.get('druhkonstrukcekod'), 0, 255), vytah=u(p.get('vybavenivytahemkod'), 0, 255),
            vytapeni=u(p.get('zpusobvytapenikod'), 0, 255), typ_so=u(p.get('typstavebnihoobjektukod'), 0, 255),
            roof=t, azim=azim_code(r['ang']), slope=u(slope_deg, 0, 90), hsrc=r['hsrc'],
            fit_rms=u(round(r['rms'] * 100), 0, 255), terr_range=u(round(r['terr_range'] * 10), 0, 255), flags=flags)
        items.append({'rec': rec, 'rings': b['rings'], 'tel': str(p.get('cisladomovni') or '')})
        st['roof_%d' % t] += 1
        st['hsrc_%d' % r['hsrc']] += 1
        st['verts_in'] += b['orig_pts']
        st['verts_out'] += sum(len(x) for x in b['rings'])
        if not r['covered']:
            st['mimo_rastr'] += 1
    blob = bld_io.build_tile(tx, tz, items)
    return key, blob, dict(st)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bbox', choices=['home', 'praha'], default='praha')
    ap.add_argument('-j', type=int, default=6)
    ap.add_argument('--limit', type=int, default=0, help='jen prvních N dlaždic (ladění)')
    ap.add_argument('--no-terrain', action='store_true', help='nepřičítat terén k relativní výšce (experiment)')
    ap.add_argument('--out', default='', help='jiná výstupní složka (experimenty)')
    args = ap.parse_args()
    t0 = time.time()
    if args.no_terrain:
        bld_roof.USE_TERRAIN = False
    out = os.path.join(crs.ROOT, 'beta2', 'data', 'buildings') if args.bbox == 'praha' else os.path.join(CACHE, 'bld_home')
    if args.out:
        out = os.path.join(crs.ROOT, args.out)
    os.makedirs(os.path.join(out, 'L1'), exist_ok=True)
    tiles, instat = load_buildings(args.bbox)
    print('RÚIAN: %s, načteno za %.0f s' % (dict(instat), time.time() - t0), flush=True)
    G['tiles'] = tiles
    G['terr'] = bld_raster.Terrain()
    print('terén načten %.0f s, dlaždic budov %d' % (time.time() - t0, len(tiles)), flush=True)
    keys = sorted(tiles, key=lambda k: (k[1], k[0]))
    if args.limit:
        keys = keys[:args.limit]
    tot = collections.Counter()
    manifest_tiles = []
    ctx = multiprocessing.get_context('fork')
    with ctx.Pool(args.j) as pool:
        for n, (key, blob, st) in enumerate(pool.imap(process_tile, keys, chunksize=1)):
            path = os.path.join(out, 'L1', '%d_%d.bin' % key)
            with open(path, 'wb') as f:
                f.write(blob)
            manifest_tiles.append([key[0], key[1], st['budov'], len(blob), hashlib.sha256(blob).hexdigest()])
            tot.update(st)
            if (n + 1) % 25 == 0:
                print('  %d/%d dlaždic, %.0f s' % (n + 1, len(keys), time.time() - t0), flush=True)
    src_man = json.load(open(os.path.join(CACHE, 'ruian_budovy', 'source.json'), encoding='utf8'))
    cl = {}
    for fld in src_man['fields']:
        if fld.get('domain'):
            cl[fld['name']] = fld['domain']['codedValues']
    roof_stat = {bld_io.ROOF_TYPES[k]: tot.get('roof_%d' % k, 0) for k in bld_io.ROOF_TYPES}
    manifest = {
        'format': 'PBD1', 'version': 1, 'level': 'L1', 'tileSize': crs.tile_size(1),
        'tileGrid': 'dlaždice (tx,tz) = stejná mřížka a pojmenování jako terén L1 (pokrývá x in [tx*1280, (tx+1)*1280], z analogicky); budova patří dlaždici podle těžiště půdorysu, nekrájí se',
        'file': 'L1/{tx}_{tz}.bin (gzip, viz README.md)',
        'crs': {'epsg': 5514, 'E0': crs.E0, 'N0': crs.N0, 'world': 'world_x = E - E0, world_z = -(N - N0)'},
        'quantization': {'xy_m': bld_io.XY_QUANT, 'heights_m': bld_io.M_QUANT, 'foot_offset_m': bld_io.FOOT_OFFSET,
                         'azimuth_steps': bld_io.AZ_STEPS},
        'recordSize': bld_io.REC,
        'fields': [{'name': n, 'type': t, 'offset': bld_io.DTYPE.fields[n][1], 'desc': d} for n, t, d in bld_io.FIELDS],
        'codelists': {
            'roof': {str(k): v for k, v in bld_io.ROOF_TYPES.items()},
            'hsrc': {str(k): v for k, v in bld_io.HEIGHT_SRC.items()},
            'vyuziti': cl.get('zpusobvyuzitikod', {}), 'konstrukce': cl.get('druhkonstrukcekod', {}),
            'vytah': cl.get('vybavenivytahemkod', {}), 'vytapeni': cl.get('zpusobvytapenikod', {}),
            'typ_so': cl.get('typstavebnihoobjektukod', {}),
            'flags': {'1': 'vícedílný objekt', '2': 'záložní typ střechy (z využití)', '4': 'bez signálu v rastru IPR'}},
        'tileFields': ['tx', 'tz', 'count', 'bytes', 'sha256'],
        'tiles': manifest_tiles,
        'source': {'ruian': 'RÚIAN stavební objekty, ČÚZK (ags.cuzk.gov.cz)', 'heights': 'IPR Praha, relativní výšky budov (ImageServer 1 m)',
                   'terrain': 'DMR 5G, ČÚZK (beta2/data/terrain)', 'bbox': args.bbox},
        'attribution': ATTRIB,
        'stats': {
            'input': dict(instat), 'buildings': int(sum(t[2] for t in manifest_tiles)), 'tiles': len(manifest_tiles),
            'totalBytes': int(sum(t[3] for t in manifest_tiles)), 'maxTileBytes': int(max(t[3] for t in manifest_tiles)),
            'roofTypes': roof_stat, 'heightSource': {bld_io.HEIGHT_SRC[k]: tot.get('hsrc_%d' % k, 0) for k in bld_io.HEIGHT_SRC},
            'outsideRaster': int(tot.get('mimo_rastr', 0)),
            'vertices': {'before_dp': int(tot['verts_in']), 'after_dp': int(tot['verts_out'])},
            'buildSeconds': round(time.time() - t0, 1), 'built': time.strftime('%Y-%m-%d'),
            'dropped': 'nespravny příznak, bez geometrie, plocha půdorysu < 1 m2'},
        'dpEpsilon_m': DP_EPS,
    }
    manifest['tiles'].sort(key=lambda t: (t[1], t[0]))
    with open(os.path.join(out, 'manifest.json'), 'w', encoding='utf8') as f:
        json.dump(manifest, f, ensure_ascii=False, separators=(',', ':'))
    print('hotovo: %d budov v %d dlaždicích, %.1f MB, typy střech %s, výšky %s, %.0f s' % (
        manifest['stats']['buildings'], len(manifest_tiles), manifest['stats']['totalBytes'] / 1e6, roof_stat,
        manifest['stats']['heightSource'], time.time() - t0))


if __name__ == '__main__':
    main()
