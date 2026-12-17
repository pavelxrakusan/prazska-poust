"""Spustí všechny testy pipeline. V pp-dev:
  docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/tests/run_all.py
Bez dat (beta2/data/terrain/) selže, aby se test na data nepřeskakoval potichu."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if not os.path.exists(os.path.join(ROOT, 'beta2', 'data', 'terrain', 'manifest.json')):
    sys.exit('CELKEM: SELHALO (chybí beta2/data/terrain/manifest.json, nejdřív fetch + build)')
rc = 0
for t in ('test_terrain.py', 'test_js_decoder.py'):
    print('==', t)
    rc |= subprocess.call([sys.executable, os.path.join(HERE, t)])
print('CELKEM:', 'OK' if rc == 0 else 'SELHALO')
sys.exit(rc)
