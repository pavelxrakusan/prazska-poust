"""IPR Praha „Mosty 3D“ (Budovy_3D_WSL2, I3S, Draco) celá vrstva -> .cache/beta2/ipr_mosty/ (pro pipeline/build/bridges.py).

Licence CC BY 4.0, atribuce „data base © IPR Praha“ (stejná služba jako dominanty, pipeline/fetch/ipr_3d.py).
Stáhne stránku uzlů (nodepages/0) a všechny listy stromu: geometrii (nodes/<res>/geometries/1, Draco) a atribut f_1.
Slušně: pauza 1 s mezi dotazy (_net.http), cache na disku. Už stažené soubory z .cache/beta2/ipr3d/mosty/ a
.cache/mosty_audit/ipr_mosty/ se jen zkopírují.

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/fetch/ipr_mosty.py
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net as N  # noqa: E402

LAYER = 'https://services5.arcgis.com/SBTXIEUGWbqzUecw/arcgis/rest/services/Budovy_3D_WSL2/SceneServer/layers/0'
D = N.layer_dir('ipr_mosty')
OLD = [os.path.join(N.CACHE_ROOT, 'ipr3d', 'mosty'), os.path.join(N.ROOT, '.cache', 'mosty_audit', 'ipr_mosty')]


def get(sub, url, fn):
    p = os.path.join(D, sub, fn)
    if os.path.exists(p):
        return p
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for o in OLD:
        s = os.path.join(o, sub, fn)
        if os.path.exists(s):
            shutil.copy(s, p)
            return p
    open(p, 'wb').write(N.http(LAYER + url))
    return p


def main():
    np0 = get('nodepages', '/nodepages/0', '0.json')
    nodes = json.load(open(np0))['nodes']
    leaves = [n['mesh']['geometry']['resource'] for n in nodes if 'mesh' in n and not n.get('children')]
    print('listů', len(leaves), flush=True)
    tot = 0
    for res in leaves:
        tot += os.path.getsize(get('geom', '/nodes/%d/geometries/1' % res, '%d.drc' % res))
        get('attr', '/nodes/%d/attributes/f_1/0' % res, '%d_f1.bin' % res)
    json.dump({'source': LAYER, 'license': 'CC BY 4.0', 'license_url': 'https://creativecommons.org/licenses/by/4.0/',
               'attribution': 'data base © IPR Praha', 'leaves': len(leaves), 'bytes': tot},
              open(os.path.join(D, 'source.json'), 'w'), ensure_ascii=False, indent=1)
    print('hotovo, %d listů, %.0f kB' % (len(leaves), tot / 1024), flush=True)


if __name__ == '__main__':
    main()
