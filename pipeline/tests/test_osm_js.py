"""JS dekodér vektorových dlaždic (pipeline/js/vector_decode.js) dává stejná data jako Python (osm_vec.decode_tile).
Bere reprezentativní dlaždice z OSM, záplav, stromů (IPR, OSM) a syntetickou dlaždici se všemi typy sloupců."""
import hashlib
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
import numpy as np  # noqa: E402

DATA = os.path.join(crs.ROOT, 'beta2', 'data')
HERE = os.path.dirname(os.path.abspath(__file__))


def _sample(man_path, base):
    man = json.load(open(man_path, encoding='utf8'))
    ts = man['tiles'] if 'tiles' in man else None
    return ts, man


def _files():
    files = []
    man = json.load(open(os.path.join(DATA, 'osm', 'manifest.json'), encoding='utf8'))
    big = sorted(man['tiles'], key=lambda t: -t[2])[:2] + [man['tiles'][0], man['tiles'][-1]]
    files += [os.path.join(DATA, 'osm', 'L1', '%d_%d.pvt' % (t[0], t[1])) for t in big]
    fm = json.load(open(os.path.join(DATA, 'flood', 'manifest.json'), encoding='utf8'))
    big = sorted(fm['tiles'], key=lambda t: -t[2])[:2]
    files += [os.path.join(DATA, 'flood', 'L1', '%d_%d.pvt' % (t[0], t[1])) for t in big]
    tm = json.load(open(os.path.join(DATA, 'trees', 'manifest.json'), encoding='utf8'))
    for k in ('ipr', 'osm'):
        t = sorted(tm['sets'][k]['tiles'], key=lambda t: -t[2])[0]
        files.append(os.path.join(DATA, 'trees', k, 'L1', '%d_%d.pvt' % (t[0], t[1])))
    return files


def _synthetic():
    rng = np.random.default_rng(3)
    L1 = V.LayerBuf('pts', V.KIND_POINT, 0.1, [('a', 'u8'), ('b', 'i8'), ('c', 'u16'), ('d', 'i16'), ('e', 'u32'),
                                              ('f', 'f32'), ('g', 'f64'), ('s', 'str')])
    for i in range(50):
        L1.add([rng.integers(0, 12000, (1, 2)).astype(np.int32)], (i, -i, 60000 + i, -3000 + i, 4000000000 + i, i / 3, 14085174984.0 + i,
                                                                      ['příliš', 'žluťoučký', None, 'kůň'][i % 4]))
    L2 = V.LayerBuf('poly', V.KIND_POLY, 0.05, [('x', 'u8')])
    L2.add([np.array([[0, 0], [25600, 0], [25600, 25600], [0, 25600]], np.int32),
            np.array([[100, 100], [100, 200], [200, 200]], np.int32)], (7,))
    L2.add([np.array([[5, 5], [9, 5], [9, 9]], np.int32)], (9,))
    L3 = V.LayerBuf('lines', V.KIND_LINE, 0.05, [])
    L3.add([np.array([[0, 25600], [25600, 0]], np.int32)], ())
    blob = V.encode_tile('osm', -3, 4, [L1, L2, L3])
    p = os.path.join(crs.ROOT, '.cache', 'beta2', 'synthetic.pvt')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'wb').write(blob)
    return p


def _sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def test_js_decoder_matches_python():
    node = shutil.which('node')
    assert node, 'Node není k dispozici'
    files = _files() + [_synthetic()]
    res = json.loads(subprocess.check_output([node, os.path.join(HERE, 'vector_check.cjs')] + files))
    for f in files:
        py = V.decode_tile(open(f, 'rb').read())
        j = res[f]
        assert (j['dataset'], j['tx'], j['tz']) == (py['dataset'], py['tx'], py['tz']), f
        assert set(j['layers']) == set(py['layers']), f
        for n, L in py['layers'].items():
            J = j['layers'][n]
            assert J['kind'] == L['kind'] and J['nfeat'] == L['nfeat'], (f, n)
            assert abs(J['quant'] - L['quant']) < 1e-6
            assert J['rc'] == _sha(L['ring_counts'].astype('<u2')) and J['rv'] == _sha(L['ring_verts'].astype('<u2')), (f, n)
            assert J['qx'] == _sha(L['qx'].astype('<i2')) and J['qz'] == _sha(L['qz'].astype('<i2')), (f, n)
            q = np.float64(L['quant'])
            assert J['x'] == _sha((L['qx'].astype(np.float64) * q).astype(np.float32)), (f, n, 'x')
            assert J['z'] == _sha((L['qz'].astype(np.float64) * q).astype(np.float32)), (f, n, 'z')
            assert J['strings'] == L['strings'], (f, n)
            assert J['colTypes'] == L['coltypes'], (f, n)
            for cn, a in L['cols'].items():
                assert J['cols'][cn] == _sha(a), (f, n, cn)
    print('  JS == Python na %d dlaždicích (vč. syntetické se všemi typy sloupců)' % len(files))


if __name__ == '__main__':
    test_js_decoder_matches_python()
    print('OK')
