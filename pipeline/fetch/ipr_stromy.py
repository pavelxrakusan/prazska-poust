"""IPR Praha: vegetační prvky (body; stromy, keře, skupiny, trávníky, záhony) -> .cache/beta2/ipr_stromy/prvky_<bbox>.geojsonl.gz

Služba: https://mp.iprpraha.cz/arcgis/rest/services/Hosted/OPK_CUR_OPK_SMZ_VP_B/FeatureServer/0 (multipoint, 358 127 prvků,
maxRecordCount 2000). Licence CC BY 4.0, atribuce „data base © IPR Praha“.
Atributy jsou číselné kódy, jejich významy (domény služby) ukládá skript do source.json ('domains').
Hlavní: kod_vp (71 Strom, 61 Skupina stromů, 51 Keř, 41 Skupina keřů, 81 Stromořadí, 111 Porost dřevin, 121–126 trávníky …),
kod_drevin (1 jehličnatý, 2 listnatý, 3 ovocný, 4 smíšený, 5 vřesovištní). Výška ani průměr koruny v datech nejsou.
Pozn.: data jsou „pilotní“, správci je plní nerovnoměrně.

  python pipeline/fetch/ipr_stromy.py --bbox home|praha      # praha = celá vrstva, ~180 dávek (~10 min)
"""
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net as N  # noqa: E402

LAYER = 'https://mp.iprpraha.cz/arcgis/rest/services/Hosted/OPK_CUR_OPK_SMZ_VP_B/FeatureServer/0'
NAME = 'ipr_stromy'


def main():
    args = N.parse_args(__doc__)
    d = N.layer_dir(NAME)
    meta = N.layer_meta(LAYER)
    domains = {}
    fields = []
    for f in meta['fields']:
        fields.append({'name': f['name'], 'alias': f.get('alias'), 'type': f['type']})
        dm = f.get('domain')
        if dm and dm.get('codedValues'):
            domains[f['name']] = {str(c['code']): c['name'] for c in dm['codedValues']}
    # (kod_sprav a kod_udrz jsou dlouhé seznamy městských částí, ponecháno)
    N.write_json(os.path.join(d, 'layer_meta.json'), {'fields': fields, 'domains': domains,
                                                       'geometryType': meta.get('geometryType')})
    b, mask = N.scope(args.bbox)
    total = N.query_count(LAYER, {})
    N.log('vegetační prvky: celkem ve službě', total)
    if args.probe:
        return
    out = os.path.join(d, 'prvky_%s.geojsonl.gz' % args.bbox)
    if os.path.exists(out) and not args.force:
        N.log('hotovo (cache):', out)
        return
    ids = N.query_ids(LAYER, N.geom_params(b)) if args.bbox == 'home' else N.query_ids(LAYER, {})
    N.log('objectIds:', len(ids))
    paths = N.fetch_batches(LAYER, ids, os.path.join(d, 'raw_' + args.bbox), batch=2000, tag='r')
    n, filled = N.merge_geojsonl(paths, out, seen_key='objectid', nd=2)
    # statistika kódů
    cnt = {'kod_vp': {}, 'kod_drevin': {}, 'kod_sk_vp': {}}
    multi = 0
    with gzip.open(out, 'rt', encoding='utf8') as f:
        for line in f:
            ft = json.loads(line)
            pr = ft['properties']
            for k in cnt:
                v = str(pr.get(k))
                cnt[k][v] = cnt[k].get(v, 0) + 1
            if ft['geometry'] and len(ft['geometry']['coordinates']) > 1:
                multi += 1
    N.log('prvků:', n, 'víceboddových geometrií:', multi)
    N.write_source(NAME, {
        'layer': 'OPK_CUR_OPK_SMZ_VP_B', 'source': LAYER, 'license': 'CC BY 4.0',
        'attribution': 'data base © IPR Praha',
        'crs': 'EPSG:5514 (outSR=5514, souřadnice E,N); geometrie MultiPoint',
        'total_in_service': total, 'fields': fields, 'domains': domains,
        'note': 'Atributy jen číselné kódy (domény v "domains"); bez výšky a koruny.',
    })
    N.write_run(NAME, args.bbox, {'bbox_5514': list(b), 'count': n, 'multipoint_geoms': multi,
                                   'filled_properties': filled, 'counts': cnt, 'output': N.file_info(out)})
    N.log('hotovo', os.path.getsize(out), 'B')


if __name__ == '__main__':
    main()
