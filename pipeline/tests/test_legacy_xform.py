"""Test převodu starých herních souřadnic do světa beta2 (pipeline/build/legacy_xform.py, LEGX v beta2/js/36-mapa2.js).

Ověří:
  1. beta2/data/legacy_xform.json: použitý model (quad) má reziduum < 1 m na celé staré mapě (i v rozích s okrajem),
     inverze také < 1 m, kontrolní body (střed, Letiště Točná, Točná, rohy) sedí s přesným převodem pyproj.
  2. Náhodné body (pevné semínko) staré mapy: polynom vs. přesný převod pyproj < 1 m.
  3. Konstanty LEGX v beta2/js/36-mapa2.js jsou totožné s JSON (hra počítá stejně jako pipeline).
Spuštění v pp-dev:
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/tests/test_legacy_xform.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
from pipeline.build import legacy_xform as LX  # noqa: E402
import numpy as np  # noqa: E402

fails = []


def check(cond, msg):
    print(('OK   ' if cond else 'CHYBA ') + msg)
    if not cond:
        fails.append(msg)


J = json.load(open(os.path.join(ROOT, 'beta2', 'data', 'legacy_xform.json'), encoding='utf-8'))
check(J.get('format') == 'PPLX1' and J.get('use') == 'quad', 'formát PPLX1, model quad')
Q = J['quad']
check(Q['residual_m']['max_with_margin'] < 1.0, 'reziduum quad < 1 m i s okrajem (%.4f m)' % Q['residual_m']['max_with_margin'])
check(Q['inverse_residual_m']['max'] < 1.0, 'reziduum inverze < 1 m (%.4f m)' % Q['inverse_residual_m']['max'])
check(J['affine']['residual_m']['max'] > Q['residual_m']['max'], 'afinní je horší než quad (%.3f m vs %.4f m)' % (J['affine']['residual_m']['max'], Q['residual_m']['max']))

for k, c in J['checkpoints'].items():
    a, b = c['legacy']
    ex, ez = LX.legacy_to_world_exact(a, b)
    px, pz = LX.apply(Q['x'], a, b), LX.apply(Q['z'], a, b)
    d = float(np.hypot(px - ex, pz - ez))
    check(d < 1.0 and abs(c['world'][0] - float(ex)) < 0.01 and abs(c['world'][1] - float(ez)) < 0.01, 'kontrolní bod %s: odchylka %.4f m' % (k, d))

rng = np.random.default_rng(12345)
a = rng.uniform(-4000, 4000, 2000)
b = rng.uniform(-4000, 4000, 2000)
ex, ez = LX.legacy_to_world_exact(a, b)
d = np.hypot(LX.apply(Q['x'], a, b) - ex, LX.apply(Q['z'], a, b) - ez)
check(float(d.max()) < 1.0, 'náhodné body (2000): max odchylka %.4f m' % float(d.max()))
ia = LX.apply(Q['inv_x'], ex, ez)
ib = LX.apply(Q['inv_z'], ex, ez)
check(float(np.hypot(ia - a, ib - b).max()) < 1.0, 'tam a zpět < 1 m')

src = open(os.path.join(ROOT, 'beta2', 'js', '36-mapa2.js'), encoding='utf-8').read()
for key, jk in (('x', 'x'), ('z', 'z'), ('ix', 'inv_x'), ('iz', 'inv_z')):
    m = re.search(r'\b' + key + r':\[([^\]]+)\]', src)
    ok = bool(m)
    if ok:
        vals = [float(v) for v in m.group(1).split(',')]
        ok = len(vals) == 6 and all(v == w for v, w in zip(vals, Q[jk]))
    check(ok, 'LEGX.%s v 36-mapa2.js = legacy_xform.json %s' % (key, jk))

print('CELKEM:', 'OK' if not fails else 'SELHALO (%d)' % len(fails))
sys.exit(1 if fails else 0)
