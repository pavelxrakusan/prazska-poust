"""Herní data strategické mapy beta2 -> beta2/data/strategy/ (deterministicky, bez náhody a bez data v souborech).

  docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/build/strategy_osm.py   # jednou (OSM extrakce)
  docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/build/strategy.py

Vstupy: sectors/sectors.json (IPR), buildings (RÚIAN + IPR), osm (ODbL), transit (PID, OSM), terrain (DMR 5G),
.cache/beta2/strategy_src/osm_strategy.json.gz (extrakce strategy_osm.py). Výstupy: sectors.json, links.json,
landmarks_zones.json, metro_entrances.json, manifest.json (README.md je psané ručně).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import strategy_data as D  # noqa: E402
from pipeline.build import strategy_econ as E  # noqa: E402
from pipeline.build import strategy_flood as FL  # noqa: E402
from pipeline.build import strategy_landmarks as LMK  # noqa: E402
from pipeline.build import strategy_lib as L  # noqa: E402
from pipeline.build import strategy_links as K  # noqa: E402
from pipeline.build import strategy_osm as O  # noqa: E402
from pipeline.build import strategy_sectors as SS  # noqa: E402
import numpy as np  # noqa: E402

CRS = dict(epsg=5514, E0=crs.E0, N0=crs.N0, world='world_x = E - E0, world_z = -(N - N0); 1 jednotka = 1 m; y = m n. m.')
POP_TOTAL = 1380000       # kalibrace odhadu obyvatel na celkový počet Prahy (ČSÚ, zaokrouhleno)
FREE_SEEDS = tuple(range(1, 17))
ATTR = ('Hranice MČ: data base © IPR Praha, CC BY 4.0; budovy a byty: RÚIAN © ČÚZK, CC BY 4.0, výšky budov IPR Praha CC BY 4.0; '
        'terén: DMR 5G © ČÚZK, CC BY 4.0; metro a tramvaje: Jízdní řády PID © ROPID, CC BY 4.0; mosty, obchody, služby, '
        'nemocnice, vodárny, dominanty: © přispěvatelé OpenStreetMap, ODbL 1.0')
SOURCES = [
    dict(name='RÚIAN stavební objekty (byty, využití, podlaží)', license='CC BY 4.0', owner='ČÚZK'),
    dict(name='IPR Praha: městské části, relativní výšky budov, záplavy', license='CC BY 4.0', owner='IPR Praha'),
    dict(name='DMR 5G (členitost terénu, výška dominant)', license='CC BY 4.0', owner='ČÚZK'),
    dict(name='OpenStreetMap, extrakt BBBike Praha (obchody, služby, paliva, nemocnice, vodárny, mosty, dominanty)', license='ODbL 1.0',
         owner='přispěvatelé OpenStreetMap'),
    dict(name='PID GTFS (metro, tramvaje, jízdní doby a intervaly)', license='CC BY 4.0', owner='ROPID'),
    dict(name='Trasa D: OSM + veřejné zdroje o stavu výstavby', license='ODbL 1.0', owner='přispěvatelé OpenStreetMap'),
]


def _num(v):
    f = float(v)
    return int(round(f)) if abs(f - round(f)) < 1e-9 else round(f, 1)


def sectors_doc(S, osm):
    n = len(S.items)
    R = E.raw(S, osm)
    est = R['byty_bd'] * 1.9 + R['rd'] * 2.6
    R['populace'] = np.round(est * (POP_TOTAL / est.sum()))
    scores = {k: E.to_scale(R['%s_raw' % k]) for k in E.RESOURCES}
    simp = SS.simplify(S)
    camp = SS.campaign_owners(S.items)
    # herní hodnota sektoru = součet stupnic (pro vyvážení volného režimu)
    values = [float(sum(scores[k][i] for k in E.RESOURCES)) for i in range(n)]
    raw_keys = ('populace', 'byty_bd', 'byty_rd', 'bd_count', 'budov', 'ind_m2', 'prum_m2', 'fuel', 'river_m', 'water_m2',
                'waterworks', 'shops', 'services', 'sluzby_m2', 'hospitals', 'hospital_m2', 'clinics', 'relief_m',
                'slope_deg', 'h_mean', 'nabor_raw', 'benzin_raw', 'voda_raw', 'cukr_raw', 'lecba_raw', 'obrana_raw')
    fl = FL.shares(S)
    items = []
    for i, s in enumerate(S.items):
        polys = [[np.round(r, 1).ravel().tolist() for r in rs] for rs in simp[i]]
        items.append(dict(
            id=s['code'], name=s['name'], short=s['short'], centroid=s['centroid'], area_km2=s['area_km2'],
            bbox=s['bbox'], polygons=polys, neighbors=s['neighbors'],
            score={k: int(scores[k][i]) for k in E.RESOURCES},
            populace=int(R['populace'][i]), fl=fl[i],
            raw={k: _num(R[k][i]) for k in raw_keys},
            start_owner=camp[s['code']]))
    free = {}
    for seed in FREE_SEEDS:
        own, tot = SS.free_owners(S.items, values, seed)
        free[str(seed)] = dict(owners=own, value=[round(t) for t in tot])
    doc = dict(format='strategy-sectors', version=1, crs=CRS, attribution=ATTR,
               scale=dict(min=1, max=10, method='0,5 × percentil pořadí + 0,5 × odmocnina z poměru k největší hodnotě, zaokrouhleno; '
                                                'surové hodnoty v `raw`'),
               simplify_m=SS.TOL,
               population_note='odhad: byty v bytových domech × 1,9 + rodinné domy × 2,6, kalibrováno na %d obyvatel Prahy' % POP_TOTAL,
               owners={k: D.OWNER_NAMES[k] for k in D.OWNERS}, count=n,
               start=dict(campaign={str(s['code']): camp[s['code']] for s in S.items},
                          free_algorithm=SS.free_owners.__doc__.strip(), free_seeds=list(FREE_SEEDS), free=free),
               sectors=items)
    return doc, values


def links_doc(S, osm):
    metro = L.jload('transit', 'metro.json')
    graph = L.jload('transit', 'graph.json')
    tram = L.jload('transit', 'tram.json')
    d = L.jload('transit', 'osm', 'metro_d.json')
    br = K.finalize_bridges(S, K.bridges(S, osm))
    doc = dict(format='strategy-links', version=1, crs=CRS, attribution=ATTR,
               note='roads: sousedství sektorů (čas = vzdušná vzdálenost těžišť × 1,3 / 11 m/s, odhad); hrana s river=true '
                    'jde jen přes mosty z via_bridges (jinak jen vrtulníky a obojživelníci).',
               roads=K.road_links(S, osm, br), bridges=br,
               metro=dict(lines=[dict(id=ln['id'], name=ln['name'], color=ln['color'], stations=ln['stations'],
                                      closed_stations=ln['closed_stations']) for ln in metro['lines']],
                          stations=[dict(id=s['id'], name=s['name'], lines=s['lines'], sector=s['sector'], x=s['x'], z=s['z'],
                                         transfer=s['transfer'], closed=s['closed_in_gtfs'], depth_m=s['depth_m'])
                                    for s in metro['stations']],
                          links=K.metro_links(metro)),
               metro_d=K.metro_d(d), tram=K.tram_links(graph, tram))
    return doc


def make_docs():
    """Všechny datové soubory jako dict jméno -> objekt (nic nezapisuje)."""
    S = L.Sectors()
    T = L.Terrain()
    osm = O.load()
    sdoc, _values = sectors_doc(S, osm)
    ldoc = links_doc(S, osm)
    lmk = dict(format='strategy-landmarks', version=1, crs=CRS, attribution=ATTR,
               bonus_codes=['radar', 'artillery', 'sugar_center', 'legitimacy', 'research_recruit', 'defense', 'spotter',
                            'bridge_ped', 'metro_c_link', 'sniper', 'logistics', 'morale', 'heli', 'airbase'],
               landmarks=LMK.build(S, T, osm))
    ent = dict(format='strategy-metro-entrances', version=1, crs=CRS, attribution=ATTR,
               entrances=K.entrances(S, L.jload('transit', 'metro.json')))
    return {'sectors.json': sdoc, 'links.json': ldoc, 'landmarks_zones.json': lmk, 'metro_entrances.json': ent}


def manifest(docs, files):
    sdoc, ldoc, lmk, ent = (docs[k] for k in ('sectors.json', 'links.json', 'landmarks_zones.json', 'metro_entrances.json'))
    inputs = {}
    for rel in (('sectors', 'sectors.json'), ('transit', 'metro.json'), ('transit', 'graph.json'), ('transit', 'tram.json'),
                ('transit', 'osm', 'metro_d.json'), ('buildings', 'manifest.json'), ('terrain', 'manifest.json'),
                ('osm', 'manifest.json')):
        inputs['/'.join(rel)] = L.sha256_bytes(open(os.path.join(L.DATA, *rel), 'rb').read())
    inputs['osm_strategy.json.gz (extrakce z Prag.osm.pbf)'] = O.sha()
    return dict(format='strategy', version=1, files=files, inputs=inputs, license_summary=SOURCES, attribution=ATTR,
                counts=dict(sectors=sdoc['count'], bridges=len(ldoc['bridges']), roads=len(ldoc['roads']),
                            metro_links=len(ldoc['metro']['links']), tram=len(ldoc['tram']),
                            landmarks=len(lmk['landmarks']), entrances=len(ent['entrances'])))


def build():
    docs = make_docs()
    files = {}
    for name, obj in docs.items():
        path, sha = L.write_json(name, obj)
        files[name] = dict(bytes=os.path.getsize(path), sha256=sha)
    man = manifest(docs, files)
    L.write_json('manifest.json', man)
    print('hotovo:', {k: v['bytes'] for k, v in files.items()}, man['counts'])
    return docs


if __name__ == '__main__':
    build()
