"""JS dekodér (pipeline/js/terrain_decode.js, Node) dá bit po bitu stejné hodnoty jako Python dekodér."""
import hashlib
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs, tilefmt  # noqa: E402
import numpy as np  # noqa: E402

DATA = os.path.join(crs.ROOT, 'beta2', 'data', 'terrain')
HERE = os.path.dirname(os.path.abspath(__file__))


def _tiles():
    man = json.load(open(os.path.join(DATA, 'manifest.json'), encoding='utf8'))
    files = []
    for k, lv in man['levels'].items():
        ts = lv['tiles']
        for t in (ts[0], ts[len(ts) // 2], ts[-1]):
            files.append(os.path.join(DATA, crs.tile_name(lv['lod'], t[0], t[1])))
    return files


def test_js_decoder_matches_python():
    node = shutil.which('node')
    assert node, 'Node není k dispozici'
    files = _tiles()
    # syntetická dlaždice s NODATA a extrémy (necessary pro wraparound v JS)
    rng = np.random.default_rng(5)
    vq = np.clip(np.cumsum(np.cumsum(rng.integers(-40, 41, (50, 60)), axis=0), axis=1) // 7 + 6000, 0, 65534).astype(np.uint16)
    vq[3, 4] = 65535
    vq[10, 0] = 0
    vq[11, 0] = 65534
    syn = os.path.join(crs.ROOT, '.cache', 'beta2', 'synthetic.dem')
    os.makedirs(os.path.dirname(syn), exist_ok=True)
    open(syn, 'wb').write(tilefmt.encode_tile(vq, 1, 2, 3, 10.0, 20.0, 30.0, 150.0, 0.05))
    files.append(syn)
    res = json.loads(subprocess.check_output([node, os.path.join(HERE, 'decode_check.cjs')] + files))
    for f in files:
        py_q, meta = tilefmt.decode_tile(open(f, 'rb').read())
        py_h = tilefmt.dequantize(py_q, meta['offset'], meta['quant'])
        j = res[f]
        assert j['nx'] == meta['nx'] and j['nz'] == meta['nz'] and j['tx'] == meta['tx'] and j['tz'] == meta['tz'], f
        assert j['q'] == hashlib.sha256(py_q.astype('<u2').tobytes()).hexdigest(), ('q', f)
        # NaN: Python np.nan a JS NaN mají stejný kanonický float32 (0x7fc00000)
        assert j['h'] == hashlib.sha256(py_h.astype('<f4').tobytes()).hexdigest(), ('h', f)
    print('  JS == Python na %d dlaždicích (vč. syntetické s NODATA)' % len(files))


if __name__ == '__main__':
    test_js_decoder_matches_python()
    print('OK')
