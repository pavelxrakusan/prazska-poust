"""IPR Praha: městské části (57 polygonů) -> .cache/beta2/ipr_mc/mestske_casti.geojson (EPSG:5514).

Služba: https://mp.iprpraha.cz/arcgis/rest/services/Hosted/MAP_CUR_MAP_MESTSKECASTI_P/FeatureServer/0
Licence CC BY 4.0, atribuce „data base © IPR Praha“.
Celá Praha je malá (desítky kB), --bbox se nepoužívá (vždy všech 57).

  python pipeline/fetch/ipr_mc.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net as N  # noqa: E402

LAYER = 'https://mp.iprpraha.cz/arcgis/rest/services/Hosted/MAP_CUR_MAP_MESTSKECASTI_P/FeatureServer/0'
NAME = 'ipr_mc'


def main():
    args = N.parse_args(__doc__)
    d = N.layer_dir(NAME)
    out = os.path.join(d, 'mestske_casti.geojson')
    meta = N.layer_meta(LAYER)
    fields = [{'name': f['name'], 'alias': f.get('alias'), 'type': f['type']} for f in meta['fields']]
    N.write_json(os.path.join(d, 'layer_meta.json'), {'fields': fields, 'name': meta.get('name'),
                                                       'maxRecordCount': meta.get('maxRecordCount'),
                                                       'description': meta.get('description'),
                                                       'copyrightText': meta.get('copyrightText')})
    N.log('MČ: pole =', [f['name'] for f in fields])
    if args.probe:
        return
    if os.path.exists(out) and not args.force:
        N.log('hotovo (cache):', out)
        return
    ids = N.query_ids(LAYER, {})
    N.log('MČ: počet =', len(ids))
    paths = N.fetch_batches(LAYER, ids, os.path.join(d, 'raw'), batch=500, force=args.force)
    feats = []
    for p in paths:
        import gzip
        with gzip.open(p, 'rt', encoding='utf8') as f:
            gj = json.load(f)
        for ft in gj['features']:
            if ft.get('geometry'):
                ft['geometry']['coordinates'] = N.round_coords(ft['geometry']['coordinates'], 2)
            feats.append(ft)
    gj = {'type': 'FeatureCollection', 'crs': {'type': 'name', 'properties': {'name': 'EPSG:5514'}},
          'features': feats}
    with open(out, 'w', encoding='utf8') as f:
        json.dump(gj, f, ensure_ascii=False, separators=(',', ':'))
    props = [k for k in (feats[0]['properties'] if feats else {})]
    info = N.write_source(NAME, {
        'layer': 'mestske_casti', 'source': LAYER,
        'license': 'CC BY 4.0', 'attribution': 'data base © IPR Praha',
        'crs': 'EPSG:5514 (outSR=5514, souřadnice E,N)', 'count': len(feats),
        'properties': props, 'output': N.file_info(out),
        'note': 'Hranice MČ; slouží jako sektory a jako obálka Prahy pro ostatní vrstvy (+ 500 m).',
    })
    N.log('hotovo:', len(feats), 'MČ,', info['output']['bytes'], 'B')


if __name__ == '__main__':
    main()
