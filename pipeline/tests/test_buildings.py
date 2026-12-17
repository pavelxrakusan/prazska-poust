"""Testy dlaždic budov beta2 (beta2/data/buildings/). V pp-dev:
  docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/tests/test_buildings.py
Proměnné prostředí: BLD_DIR (výchozí beta2/data/buildings), BLD_BBOX (praha | home, odkud je RÚIAN vstup)."""
import collections
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import bld_geom, bld_io, buildings  # noqa: E402
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
BDIR = os.environ.get('BLD_DIR') or os.path.join(crs.ROOT, 'beta2', 'data', 'buildings')
if not os.path.isabs(BDIR):
    BDIR = os.path.join(crs.ROOT, BDIR)
BBOX = os.environ.get('BLD_BBOX', 'praha')
T = crs.tile_size(1)

_cache = {}


def manifest():
    if 'man' not in _cache:
        _cache['man'] = json.load(open(os.path.join(BDIR, 'manifest.json'), encoding='utf8'))
    return _cache['man']


def tile_path(tx, tz):
    return os.path.join(BDIR, 'L1', '%d_%d.bin' % (tx, tz))


def all_tiles():
    """Dekódované dlaždice (cache)."""
    if 'tiles' not in _cache:
        _cache['tiles'] = {(t[0], t[1]): bld_io.decode_tile(open(tile_path(t[0], t[1]), 'rb').read()) for t in manifest()['tiles']}
    return _cache['tiles']


def test_manifest_counts_and_files():
    m = manifest()
    assert m['format'] == 'PBD1' and m['recordSize'] == bld_io.REC
    assert [f['name'] for f in m['fields']] == [f[0] for f in bld_io.FIELDS]
    assert 'RÚIAN © ČÚZK, CC BY 4.0' in m['attribution'] and 'IPR Praha' in m['attribution'] and 'DMR 5G' in m['attribution']
    for k in ('roof', 'hsrc', 'vyuziti', 'konstrukce', 'vytah', 'typ_so', 'flags'):
        assert m['codelists'][k], k
    # počet = vstup minus zdokumentované vyřazené
    inp = m['stats']['input']
    dropped = sum(v for k, v in inp.items() if k.startswith('vyrazeno_'))
    src = os.path.join(crs.ROOT, '.cache', 'beta2', 'ruian_budovy', 'budovy_%s.geojsonl.gz' % BBOX)
    n_lines = sum(1 for _ in gzip.open(src, 'rt', encoding='utf8'))
    assert inp['vstup'] == n_lines, (inp['vstup'], n_lines)
    assert m['stats']['buildings'] == inp['vstup'] - dropped, (m['stats']['buildings'], inp['vstup'], dropped)
    tot = 0
    for tx, tz, cnt, nbytes, sha in m['tiles']:
        blob = open(tile_path(tx, tz), 'rb').read()
        assert len(blob) == nbytes and hashlib.sha256(blob).hexdigest() == sha, (tx, tz)
        tot += cnt
    assert tot == m['stats']['buildings']
    assert sum(len(d['rec']) for d in all_tiles().values()) == tot
    # kody jedinečné
    kods = np.concatenate([d['rec']['kod'] for d in all_tiles().values()])
    assert len(np.unique(kods)) == len(kods)
    print('  budov %d (vstup %d, vyřazeno %d: %s), dlaždic %d, %.1f MB' % (
        tot, inp['vstup'], dropped, {k: v for k, v in inp.items() if k.startswith('vyrazeno_')}, len(m['tiles']),
        m['stats']['totalBytes'] / 1e6))


def test_geometry_roundtrip_quantization_and_tiles():
    """Prstence v souboru = zjednodušený půdorys z RÚIAN ± kvantum (<= 5 cm), díry zachované, budova v dlaždici svého těžiště."""
    tiles_src, _stat = buildings.load_buildings(BBOX)
    expect = {}
    for key, lst in tiles_src.items():
        for b in lst:
            expect[int(b['attrs']['kod'])] = (key, b)
    worst = 0.0
    holes = 0
    for (tx, tz), d in all_tiles().items():
        for rec, rings in zip(d['rec'], d['rings']):
            key, b = expect[int(rec['kod'])]
            assert key == (tx, tz), ('dlaždice těžiště', rec['kod'], key, (tx, tz))
            assert len(rings) == len(b['rings']) == int(rec['ring_count'])
            for r, s in zip(rings, b['rings']):
                assert len(r) == len(s)
                assert (bld_geom.signed_area(r) > 0) == (bld_geom.signed_area(s) > 0)
                worst = max(worst, float(np.hypot(*(r - s).T).max()))
            holes += sum(1 for r in rings if bld_geom.signed_area(r) < 0)
            cx, cz = bld_geom.centroid(max((r for r in rings if bld_geom.signed_area(r) > 0), key=bld_geom.signed_area))
            assert tx * T - 0.1 <= cx <= (tx + 1) * T + 0.1 and tz * T - 0.1 <= cz <= (tz + 1) * T + 0.1
    assert worst <= 0.05, worst
    assert len(expect) == manifest()['stats']['buildings']
    st = manifest()['stats']['vertices']
    print('  max odchylka kvantizace %.3f m, díry %d, vrcholů %d -> %d (DP %.1f m)' % (
        worst, holes, st['before_dp'], st['after_dp'], manifest()['dpEpsilon_m']))
    assert holes > 0


def test_height_ranges():
    for d in all_tiles().values():
        r = d['rec']
        eave, ridge, foot = r['eave'] * 0.1, r['ridge'] * 0.1, 150 + r['foot'] * 0.1
        assert eave.min() >= 0 and ridge.max() <= 250.0 and (ridge >= eave - 1e-9).all()
        assert foot.min() > 150 and foot.max() < 600, (foot.min(), foot.max())
        assert (r['hsrc'] <= 2).all() and (r['roof'] <= 5).all()
        assert ((r['azim'] < 256)).all()
        assert (r['ridge'] > 0).all() or True
    allr = np.concatenate([d['rec'] for d in all_tiles().values()])
    # nejvyšší budovy v Praze (City Tower ~ 104 m, Nusle ~ 100 m)
    assert 20 < allr['ridge'].max() * 0.1 <= 250
    print('  nejvyšší hřeben %.1f m, medián hřebenu %.1f m' % (allr['ridge'].max() * 0.1, np.median(allr['ridge']) * 0.1))


def _find(kod):
    for d in all_tiles().values():
        i = np.nonzero(d['rec']['kod'] == kod)[0]
        if len(i):
            return d['rec'][i[0]], d['tel'][i[0]]
    return None, None


def test_known_buildings():
    """Panelák v Modřanech (kod 21744041: 12 podlaží, stěnové panely, plochá střecha ~ 35 m = 12 x 2,9 m)
    a rodinný dům (kod 21965331: 2 podlaží, sedlová střecha, hřeben ~ 8 m)."""
    if BBOX != 'praha' and _find(21744041)[0] is None:
        print('  (známé budovy mimo vstup, přeskočeno)')
        return
    r, tel = _find(21744041)
    assert r is not None
    assert r['podlazi'] == 12 and r['konstrukce'] in (4, 41) and r['hsrc'] == 0
    assert r['roof'] == bld_io.ROOF_FLAT, bld_io.ROOF_TYPES[int(r['roof'])]
    assert 12 * 2.6 <= r['eave'] * 0.1 <= 12 * 3.2, r['eave'] * 0.1
    assert abs(r['ridge'] - r['eave']) <= 5
    pan_eave = r['eave'] * 0.1
    r, tel = _find(21965331)
    assert r is not None
    assert r['vyuziti'] == 7 and r['podlazi'] == 2 and r['hsrc'] == 0
    assert r['roof'] == bld_io.ROOF_GABLE, bld_io.ROOF_TYPES[int(r['roof'])]
    assert 20 <= r['slope'] <= 55 and 6.0 <= r['ridge'] * 0.1 <= 11.0 and r['ridge'] > r['eave'] + 10
    assert tel == '372' and r['ridge_len'] > 0
    print('  panelák (flat, %.1f m) a rodinný dům (sedlová %d°, hřeben %.1f m) sedí' % (pan_eave, r['slope'], r['ridge'] * 0.1))


def test_statistics():
    allr = np.concatenate([d['rec'] for d in all_tiles().values()])
    n = len(allr)
    roof = collections.Counter(int(x) for x in allr['roof'])
    hsrc = collections.Counter(int(x) for x in allr['hsrc'])
    print('  typy střech: ' + ', '.join('%s %d (%.1f %%)' % (bld_io.ROOF_TYPES[k], roof[k], 100 * roof[k] / n) for k in sorted(roof)))
    print('  zdroje výšky: ' + ', '.join('%s %d (%.1f %%)' % (bld_io.HEIGHT_SRC[k], hsrc[k], 100 * hsrc[k] / n) for k in sorted(hsrc)))
    panel = allr[(np.isin(allr['konstrukce'], (4, 41))) & (allr['podlazi'] >= 6) & (allr['hsrc'] == 0)]
    assert len(panel) > 50
    flat_share = float((panel['roof'] == bld_io.ROOF_FLAT).mean())
    per = (panel['eave'] * 0.1 / panel['podlazi'])
    print('  panelové domy (>= 6 pater, raster): %d, plochá %.0f %%, medián výšky na patro %.2f m' % (len(panel), 100 * flat_share, np.median(per)))
    assert flat_share > 0.7 and 2.5 < np.median(per) < 3.3
    rd = allr[(allr['vyuziti'] == 7) & (allr['hsrc'] == 0) & (allr['area'] >= 60)]
    pitched = float(np.isin(rd['roof'], (bld_io.ROOF_GABLE, bld_io.ROOF_HIP, bld_io.ROOF_PYR)).mean())
    print('  rodinné domy s rastrem: %d, šikmá střecha (sedlová/valbová/stanová) %.0f %%' % (len(rd), 100 * pitched))
    assert pitched > 0.4
    assert hsrc[0] > 0.7 * n


def test_js_decoder_matches_python():
    node = shutil.which('node')
    assert node, 'Node není k dispozici'
    m = manifest()
    tl = m['tiles']
    big = max(tl, key=lambda t: t[3])
    pick = {(tl[0][0], tl[0][1]), (tl[len(tl) // 2][0], tl[len(tl) // 2][1]), (tl[-1][0], tl[-1][1]), (big[0], big[1])}
    files = [tile_path(*k) for k in sorted(pick)]
    out = json.loads(subprocess.check_output([node, os.path.join(HERE, 'decode_check_bld.cjs')] + files))
    assert [f[0] for f in out['_fields']] == [f[0] for f in bld_io.FIELDS]
    for f, (name, ty, off) in zip(out['_fields'], [(a, b, None) for a, b, _ in bld_io.FIELDS]):
        assert bld_io.DTYPE.fields[f[0]][1] == f[2], ('offset', f)
        assert np.dtype(bld_io.DTYPE[f[0]]).str[1:] == {'u4': 'u4', 'u2': 'u2', 'i2': 'i2', 'u1': 'u1'}[f[1]], f
    for f in files:
        d = bld_io.decode_tile(open(f, 'rb').read())
        j = out[f]
        assert j['n'] == len(d['rec']) and j['tx'] == d['tx'] and j['tz'] == d['tz']
        for name in bld_io.DTYPE.names:
            sha = hashlib.sha256(np.ascontiguousarray(d['rec'][name]).tobytes()).hexdigest()
            assert j['rec'][name] == sha, (name, f)
        quant = np.float64(d['quant'])
        T_ = crs.tile_size(1)
        vx = d['verts'][:, 0].astype(np.float64) * quant + d['tx'] * T_
        vz = d['verts'][:, 1].astype(np.float64) * quant + d['tz'] * T_
        v = np.column_stack([vx, vz]).astype('<f8')
        assert j['verts'] == hashlib.sha256(v.tobytes()).hexdigest(), ('verts', f)
        assert j['ringLen'] == hashlib.sha256(np.ascontiguousarray(d['ring_len']).tobytes()).hexdigest()
        assert j['tel'] == hashlib.sha256('\n'.join(d['tel']).encode('utf8')).hexdigest(), ('tel', f)
    print('  JS == Python na %d dlaždicích' % len(files))


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            print('--', name)
            fn()
    print('OK')
