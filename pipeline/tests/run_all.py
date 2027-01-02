"""Spustí všechny testy pipeline. V pp-dev:
  docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/tests/run_all.py
Bez dat (beta2/data/terrain/) selže, aby se test na data nepřeskakoval potichu."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if not os.path.exists(os.path.join(ROOT, 'data', 'terrain', 'manifest.json')):
    sys.exit('CELKEM: SELHALO (chybí beta2/data/terrain/manifest.json, nejdřív fetch + build)')
if not os.path.exists(os.path.join(ROOT, 'data', 'buildings', 'manifest.json')):
    sys.exit('CELKEM: SELHALO (chybí beta2/data/buildings/manifest.json, nejdřív fetch/ipr_vysky_raster.py + build/buildings.py)')
if not os.path.exists(os.path.join(ROOT, 'data', 'transit', 'manifest.json')):
    sys.exit('CELKEM: SELHALO (chybí beta2/data/transit/manifest.json, spusť pipeline/build/transit.py)')
for d in ('osm', 'flood', 'sectors', 'trees', 'strategy'):
    if not os.path.exists(os.path.join(ROOT, 'data', d, 'manifest.json')):
        sys.exit('CELKEM: SELHALO (chybí beta2/data/%s/manifest.json, spusť pipeline/build/%s.py)' % (d, 'osm' if d == 'osm' else d))
if not os.path.exists(os.path.join(ROOT, 'data', 'landmarks', 'manifest.json')):
    sys.exit('CELKEM: SELHALO (chybí beta2/data/landmarks/manifest.json, spusť pipeline/fetch/ipr_3d.py, '
             'pipeline/build/landmarks_osm.py --extract a pipeline/build/landmarks.py)')
rc = 0
for t in ('test_terrain.py', 'test_js_decoder.py', 'test_buildings.py', 'test_osm.py', 'test_osm_js.py', 'test_transit.py', 'test_legacy_xform.py', 'test_strategy.py',
          'test_landmarks.py', 'test_bridges.py', 'test_ipr_roofs.py'):
    print('==', t)
    if t == 'test_ipr_roofs.py' and not os.path.isdir(os.path.join(ROOT, '.cache', 'pylib_shp')):
        try:
            import shapely  # noqa: F401
        except ImportError:
            print('  PŘESKOČENO: chybí shapely (.cache/pylib_shp)')
            continue
    rc |= subprocess.call([sys.executable, os.path.join(HERE, t)])
print('CELKEM:', 'OK' if rc == 0 else 'SELHALO')
sys.exit(rc)
