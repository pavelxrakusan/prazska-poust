"""Všechny kontroly jedním příkazem (běží v kontejneru pp-dev).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/all.py            # plná sada
    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/all.py --fast     # lint + rychlý smoke (~2 min)

Stránky: index.html a beta/index.html (pokud existuje). Pořadí: lint (sekundy) → smoke.
Hlídač hranic (tests/test_guard.py) se spouští na Macu: python3 tests/test_guard.py
"""
import os, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAST = '--fast' in sys.argv
PAGES = ['index.html'] + (['beta/index.html'] if os.path.exists(os.path.join(ROOT, 'beta', 'index.html')) else [])
if '--page' in sys.argv:
    PAGES = [sys.argv[sys.argv.index('--page') + 1]]


def step(name, cmd):
    t = time.time()
    r = subprocess.run([sys.executable, '-u'] + cmd, cwd=ROOT, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip().split('\n')
    status = 'OK' if r.returncode == 0 else 'SELHALO'
    print('%-34s %-8s %5.0f s' % (name, status, time.time() - t))
    if r.returncode != 0:
        for line in out[-25:]:
            print('    ' + line)
    else:
        for line in out:
            if line.startswith(('výkon:', 'lint ')):
                print('    ' + line)
    return r.returncode == 0


def main():
    ok = True
    if os.path.isdir(os.path.join(ROOT, 'vendor')):
        ok &= step('vendor (Three.js, sha256)', ['tests/test_vendor.py'])
    if os.path.isdir(os.path.join(ROOT, 'assets')):
        ok &= step('assets (textury, licence)', ['tests/test_assets.py'])
    for p in PAGES:
        ok &= step('lint ' + p, ['tests/lint.py', '--page', p])
    for p in PAGES:
        ok &= step('smoke ' + p + (' (rychlý)' if FAST else ''), ['tests/smoke.py', '--page', p] + (['--quick'] if FAST else []))
    for p in PAGES:
        if p.replace(os.sep, '/').startswith('beta/'):
            ok &= step('modely glTF ' + p, ['tests/models_beta.py', '--page', p])
            ok &= step('ekonomika (voda, palivo) ' + p, ['tests/economy_beta.py', '--page', p])
            ok &= step('prostředí (stromy, podrost, skály) ' + p, ['tests/env_beta.py', '--page', p])
            ok &= step('budovy (střešní prvky, zřícení) ' + p, ['tests/bld_beta.py', '--page', p])
            ok &= step('determinismus ' + p, ['tests/determinism_beta.py', '--page', p])
            ok &= step('multiplayer 1v1 (lockstep) ' + p, ['tests/mp_beta.py', '--page', p])
    print('CELKEM:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
