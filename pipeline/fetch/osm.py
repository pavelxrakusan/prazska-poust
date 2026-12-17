"""OSM: extrakt BBBike „Prag“ (.osm.pbf, ODbL) -> .cache/beta2/osm/Prag.osm.pbf + ověření.

Zdroj: https://download.bbbike.org/osm/bbbike/Prag/Prag.osm.pbf (+ .md5), obdélník Prahy s okolím, aktualizace ~týdně.
Ověření: velikost, md5 proti BBBike, sha256, hlavička PBF (bbox, časové razítko replikace, program).
Souřadnice v PBF jsou WGS84 (EPSG:4326); do S-JTSK je převede až zpracování (pipeline/build) přes pyproj.
Licence ODbL 1.0, atribuce „© přispěvatelé OpenStreetMap“ (ODbL: odvozená databáze zůstává v samostatném souboru).
Zpracování PBF: v kontejneru ani .venv není osmium/pyosmium, viz poznámka v source.json a pipeline/fetch/README.md.

  python pipeline/fetch/osm.py            # bbox se nepoužívá (extrakt je celá Praha)
"""
import hashlib
import os
import struct
import sys
import time
import urllib.request
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net as N  # noqa: E402

BASE = 'https://download.bbbike.org/osm/bbbike/Prag/'
FILE = 'Prag.osm.pbf'
NAME = 'osm'


def _varint(b, i):
    r = s = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 0x7f) << s
        if not c & 0x80:
            return r, i
        s += 7


def _fields(b):
    i = 0
    while i < len(b):
        k, i = _varint(b, i)
        f, w = k >> 3, k & 7
        if w == 0:
            v, i = _varint(b, i)
        elif w == 2:
            n, i = _varint(b, i)
            v = b[i:i + n]
            i += n
        elif w == 1:
            v = b[i:i + 8]
            i += 8
        elif w == 5:
            v = b[i:i + 4]
            i += 4
        else:
            raise ValueError('wire type %d' % w)
        yield f, v


def _sint(v):
    return (v >> 1) ^ -(v & 1)


def pbf_header(path):
    """Přečte HeaderBlock (bbox v ° ve WGS84, replikační čas, program, požadované funkce)."""
    with open(path, 'rb') as f:
        n = struct.unpack('>I', f.read(4))[0]
        bh = f.read(n)
        dsz = None
        typ = None
        for fl, v in _fields(bh):
            if fl == 1:
                typ = v.decode()
            elif fl == 3:
                dsz = v
        blob = f.read(dsz)
    raw = None
    for fl, v in _fields(blob):
        if fl == 1:
            raw = v
        elif fl == 3:
            raw = zlib.decompress(v)
    out = {'blob_type': typ, 'required_features': [], 'optional_features': []}
    for fl, v in _fields(raw):
        if fl == 1:
            bb = {}
            for f2, v2 in _fields(v):
                bb[{1: 'left', 2: 'right', 3: 'top', 4: 'bottom'}[f2]] = _sint(v2) * 1e-9
            out['bbox_lonlat'] = bb
        elif fl == 4:
            out['required_features'].append(v.decode())
        elif fl == 5:
            out['optional_features'].append(v.decode())
        elif fl == 16:
            out['writingprogram'] = v.decode()
        elif fl == 17:
            out['source'] = v.decode()
        elif fl == 32:
            out['replication_timestamp'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(v))
    return out


def main():
    args = N.parse_args(__doc__)
    d = N.layer_dir(NAME)
    path = os.path.join(d, FILE)
    # metadata ze serveru (HEAD)
    req = urllib.request.Request(BASE + FILE, method='HEAD', headers={'User-Agent': N.UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        head = {'content_length': int(r.headers.get('Content-Length', -1)), 'last_modified': r.headers.get('Last-Modified')}
    N.log('BBBike Prag.osm.pbf:', head)
    md5_remote = None
    try:
        md5_remote = N.http(BASE + FILE + '.md5').decode().split()[0].strip()
    except Exception as ex:
        N.log('md5 nedostupné:', ex)
    if args.probe:
        return
    if os.path.exists(path) and not args.force and os.path.getsize(path) == head['content_length']:
        N.log('hotovo (cache):', path)
    else:
        N.log('stahuji …')
        body = N.http(BASE + FILE, timeout=900)
        with open(path + '.tmp', 'wb') as f:
            f.write(body)
        os.replace(path + '.tmp', path)
    md5 = hashlib.md5()
    sha = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            md5.update(b)
            sha.update(b)
    ok = (md5_remote is None) or (md5.hexdigest() == md5_remote)
    hdr = pbf_header(path)
    N.log('velikost', os.path.getsize(path), 'B, md5 sedí:', ok, 'hlavička:', hdr)
    N.write_source(NAME, {
        'source': BASE + FILE, 'license': 'ODbL 1.0', 'attribution': '© přispěvatelé OpenStreetMap (ODbL)',
        'crs': 'EPSG:4326 (WGS84) v PBF; do EPSG:5514 až při zpracování (pyproj)',
        'server': head, 'md5_remote': md5_remote, 'md5_ok': ok,
        'file': {'file': FILE, 'bytes': os.path.getsize(path), 'sha256': sha.hexdigest(), 'md5': md5.hexdigest()},
        'pbf_header': hdr,
        'tooling_note': 'osmium ani pyosmium nejsou v pp-dev ani v .venv; viz pipeline/fetch/README.md (návrh řešení).',
    })
    if not ok:
        sys.exit('md5 nesedí')


if __name__ == '__main__':
    main()
