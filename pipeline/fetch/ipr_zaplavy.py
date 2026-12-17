"""IPR Praha: záplavová území (Vltava, Berounka, drobné toky) a rozliv 2013 -> .cache/beta2/ipr_zaplavy/*.geojson

Vrstvy (FeatureServer, Hosted, polygony, outSR=5514):
  q5, q20, q50, q100   TIV_CUR_TIV_VDS_ZAPL_VLT_Q5_P … _Q100_P  (hranice rozlivu N-letých průtoků, atribut q = průtok m3/s)
  kategorie            TIV_CUR_TIV_VDS_ZAPLAVA_VLT_P  (kateg: 1 aktivní, 2 průtočná, 3 neprůtočná, 4 chráněná městem, 5 chráněná individuálně)
  drobne_toky          TIV_CUR_TIV_VDS_ZAPLAVA_DVT_P  (kat_dvt, kateg)
  rozliv_2013          TIV_CUR_TIV_VDS_ZAPLAVA_2013_P (nazev)
Licence CC BY 4.0, atribuce „data base © IPR Praha“. Mapy záplav jsou z roku 2009.

  python pipeline/fetch/ipr_zaplavy.py --bbox home|praha
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net as N  # noqa: E402

BASE = 'https://mp.iprpraha.cz/arcgis/rest/services/Hosted/%s/FeatureServer/0'
NAME = 'ipr_zaplavy'
LAYERS = {
    'q5': 'TIV_CUR_TIV_VDS_ZAPL_VLT_Q5_P',
    'q20': 'TIV_CUR_TIV_VDS_ZAPL_VLT_Q20_P',
    'q50': 'TIV_CUR_TIV_VDS_ZAPL_VLT_Q50_P',
    'q100': 'TIV_CUR_TIV_VDS_ZAPL_VLT_Q100_P',
    'kategorie': 'TIV_CUR_TIV_VDS_ZAPLAVA_VLT_P',
    'drobne_toky': 'TIV_CUR_TIV_VDS_ZAPLAVA_DVT_P',
    'rozliv_2013': 'TIV_CUR_TIV_VDS_ZAPLAVA_2013_P',
}
CATEG = {'1': 'Aktivní zóna', '2': 'Průtočná', '3': 'Neprůtočná', '4': 'Chráněná městem',
         '5': 'Chráněná individuálně'}


def main():
    args = N.parse_args(__doc__)
    d = N.layer_dir(NAME)
    b, mask = N.scope(args.bbox)
    box = b if args.bbox == 'home' else None   # pro Prahu celé vrstvy (jsou v Praze)
    runs = {}
    for key, svc in LAYERS.items():
        url = BASE % svc
        meta = N.layer_meta(url)
        total = N.query_count(url, {})
        N.log('%s: %s, celkem %s prvků' % (key, svc, total))
        if args.probe:
            continue
        out = os.path.join(d, '%s_%s.geojson' % (key, args.bbox))
        if os.path.exists(out) and not args.force:
            N.log('  cache:', out)
            import json
            with open(out, encoding='utf8') as f:
                n = len(json.load(f)['features'])
        else:
            n, filled = N.fetch_layer_geojson(url, out, box, force=args.force)
            N.log('  uloženo', n, 'prvků')
        runs[key] = {'service': url, 'total_in_service': total, 'count': n,
                     'fields': [f['name'] for f in meta['fields']], 'output': N.file_info(out)}
    if args.probe:
        return
    N.write_source(NAME, {
        'license': 'CC BY 4.0', 'attribution': 'data base © IPR Praha',
        'crs': 'EPSG:5514 (outSR=5514, souřadnice E,N)', 'categories_kateg': CATEG,
        'note': 'Q5–Q100: provozní mapy záplav z 2009; rozliv_2013 = skutečný rozliv povodně 2013.',
    })
    for k, v in runs.items():
        N.write_run(NAME, args.bbox + ':' + k, v)


if __name__ == '__main__':
    main()
