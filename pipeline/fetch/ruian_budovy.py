"""RÚIAN stavební objekty (polygony + všechny atributy) -> .cache/beta2/ruian_budovy/budovy_<bbox>.geojsonl.gz

Služba: ČÚZK ArcGIS REST MapServer RUIAN/Prohlizeci_sluzba_nad_daty_RUIAN, vrstva 3 StavebniObjekt (polygon,
S-JTSK). Dotaz po objectIds v dávkách (nejdřív returnIdsOnly s prostorovým filtrem), POST, outSR=5514.
Licence: ČÚZK otevřená data CC BY 4.0 (u REST služby potvrdit písemně, viz docs/research).
Atribuce: „ČÚZK, <rok stažení> (RÚIAN), CC BY 4.0“.

Výstup: GeoJSON Lines (1 Feature na řádek, gzip), souřadnice E,N EPSG:5514 na 0,01 m.
Datumová pole (platiod, platido, dokonceni) jsou ms od epochy (ArcGIS), číselníky: viz source.json.

  python pipeline/fetch/ruian_budovy.py --bbox home      # ~21 tis. budov, ~1 min
  python pipeline/fetch/ruian_budovy.py --bbox praha     # správní území Prahy + 500 m (potřebuje ipr_mc)
  python pipeline/fetch/ruian_budovy.py --probe
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net as N  # noqa: E402

LAYER = 'https://ags.cuzk.gov.cz/arcgis/rest/services/RUIAN/Prohlizeci_sluzba_nad_daty_RUIAN/MapServer/3'
NAME = 'ruian_budovy'
BATCH = 2000


def main():
    args = N.parse_args(__doc__)
    d = N.layer_dir(NAME)
    meta = N.layer_meta(LAYER)
    fields = [{'name': f['name'], 'alias': f.get('alias'), 'type': f['type'],
               'domain': ({'name': f['domain'].get('name'),
                           'codedValues': {str(c['code']): c['name'] for c in f['domain'].get('codedValues', [])}}
                          if f.get('domain') else None)} for f in meta['fields']]
    N.write_json(os.path.join(d, 'layer_meta.json'),
                 {'geometryType': meta.get('geometryType'), 'maxRecordCount': meta.get('maxRecordCount'),
                  'fields': fields})
    b, mask = N.scope(args.bbox)
    if args.probe:
        N.log('RÚIAN %s: geometrie %s, objektů v obdélníku výřezu: %s' % (
            args.bbox, meta.get('geometryType'), N.query_count(LAYER, N.geom_params(b))))
        return
    out = os.path.join(d, 'budovy_%s.geojsonl.gz' % args.bbox)
    if os.path.exists(out) and not args.force:
        N.log('hotovo (cache):', out)
        return
    ids = N.ids_by_cells(LAYER, b, mask)
    N.log('objectIds:', len(ids))
    raw = os.path.join(d, 'raw_' + args.bbox)
    paths = N.fetch_batches(LAYER, ids, raw, batch=BATCH, force=False, tag='r')
    n, filled = N.merge_geojsonl(paths, out, seen_key='objectid',
                            keep=(mask.inside if mask else None))
    N.log('sloučeno:', n, 'budov')
    stats = {k: v for k, v in filled.items()}
    N.write_source(NAME, {
        'layer': 'StavebniObjekt', 'source': LAYER,
        'license': 'CC BY 4.0 (ČÚZK otevřená data; u REST služby písemně potvrdit)',
        'attribution': 'ČÚZK (RÚIAN), CC BY 4.0',
        'crs': 'EPSG:5514 (outSR=5514, souřadnice E,N)', 'geometry': meta.get('geometryType'),
        'fields': fields,
    })
    s = N.write_run(NAME, args.bbox, {
        'bbox_5514': list(b), 'count': n, 'ids_queried': len(ids), 'margin_m': 500 if mask else 0,
        'filled_properties': stats, 'output': N.file_info(out)})
    N.log('hotovo, velikost', s['runs'][args.bbox]['output']['bytes'], 'B')


if __name__ == '__main__':
    main()
