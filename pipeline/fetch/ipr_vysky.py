"""Ověření dostupnosti rastrů pro výšky a střechy budov (data stáhne až pipeline budov) -> .cache/beta2/ipr_vysky/source.json

 - IPR Praha: Relativní výšky budov, ImageServer https://gs-pub.praha.eu/imgs/rest/services/d3m/relativni_vysky_budov/ImageServer
   (1 m/px, výška budovy nad terénem; CC BY 4.0, „data base © IPR Praha“)
 - ČÚZK: DMP 1G (digitální model povrchu, ImageServer https://ags.cuzk.gov.cz/arcgis2/rest/services/dmp1g/ImageServer)
 Zapíše metadata (?f=json): rozlišení, CRS, rozsah, pixelType, max velikost dotazu, licenční text; a zkušební
 exportImage 16 x 16 px z domácího výřezu (potvrzuje, že export funguje a vrací TIFF).

  python pipeline/fetch/ipr_vysky.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net as N  # noqa: E402

SERVICES = {
    'ipr_relativni_vysky_budov': {
        'url': 'https://gs-pub.praha.eu/imgs/rest/services/d3m/relativni_vysky_budov/ImageServer',
        'license': 'CC BY 4.0', 'attribution': 'data base © IPR Praha'},
    'cuzk_dmp1g': {
        'url': 'https://ags.cuzk.gov.cz/arcgis2/rest/services/dmp1g/ImageServer',
        'license': 'CC BY 4.0 (ČÚZK otevřená data)', 'attribution': 'DMP 1G © ČÚZK'},
}
KEEP = ['name', 'description', 'serviceDescription', 'copyrightText', 'pixelSizeX', 'pixelSizeY', 'pixelType', 'bandCount',
        'extent', 'spatialReference', 'maxImageWidth', 'maxImageHeight', 'minValues', 'maxValues',
        'meanValues', 'noDataValue', 'noDataValues', 'capabilities', 'maxMosaicImageCount',
        'serviceDataType', 'currentVersion', 'rasterFunctionInfos', 'allowedMosaicMethods',
        'defaultResamplingMethod', 'hasMultidimensions']


def main():
    N.parse_args(__doc__)
    out = {}
    for key, s in SERVICES.items():
        N.log(key, s['url'])
        try:
            m = N.get_json(s['url'])
        except Exception as ex:
            out[key] = {'url': s['url'], 'available': False, 'error': str(ex)[:300]}
            N.log('  nedostupné:', ex)
            continue
        info = {k: m.get(k) for k in KEEP if k in m}
        info['url'] = s['url']
        info['license'] = s['license']
        info['attribution'] = s['attribution']
        info['available'] = True
        # zkušební export (home, malý): přes 5514, F32, TIFF
        b = N.HOME_BBOX
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        q = {'bbox': '%.2f,%.2f,%.2f,%.2f' % (cx, cy, cx + 16, cy + 16), 'bboxSR': '5514', 'imageSR': '5514',
             'size': '16,16', 'format': 'tiff', 'pixelType': 'F32', 'interpolation': 'RSP_NearestNeighbor', 'f': 'image'}
        try:
            import urllib.parse
            body = N.http(s['url'] + '/exportImage?' + urllib.parse.urlencode(q, safe=','))
            info['test_export'] = {'bytes': len(body), 'magic': body[:4].hex(),
                                   'is_tiff': body[:2] in (b'II', b'MM'), 'size_px': '16x16', 'pixelType': 'F32'}
        except Exception as ex:
            info['test_export'] = {'error': str(ex)[:300]}
        out[key] = info
        N.log('  pixel %s x %s, CRS %s, max %sx%s, typ %s' % (
            info.get('pixelSizeX'), info.get('pixelSizeY'), (info.get('spatialReference') or {}).get('wkid'),
            info.get('maxImageWidth'), info.get('maxImageHeight'), info.get('pixelType')))
    N.write_source('ipr_vysky', {'services': out,
                                 'note': 'Jen ověření dostupnosti a metadata; data stáhne pipeline budov '
                                         '(výška = IPR relativní výšky, tvar střechy = gradient DMP 1G - DMR 5G).'})


if __name__ == '__main__':
    main()
