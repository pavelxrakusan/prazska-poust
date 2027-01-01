"""Všechny kontroly jedním příkazem (běží v kontejneru pp-dev).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/all.py            # plná sada
    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/all.py --fast     # lint + rychlý smoke (~2 min)

Volby: -j N (výchozí 3) = nezávislé kroky souběžně, kroky měřící výkon/časování (smoke, env, mp) vždy samostatně až po nich;
-j 1 = sekvenčně jako dřív; --dry = jen vypíše skupiny a pořadí.

Stránka: index.html (hra; dřív beta/). Pořadí: lint (sekundy) → smoke.
Hlídač hranic (tests/test_guard.py) se spouští na Macu: python3 tests/test_guard.py
"""
import os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAST = '--fast' in sys.argv
DRY = '--dry' in sys.argv
if '-h' in sys.argv or '--help' in sys.argv:
    print(__doc__)
    sys.exit(0)
JOBS = int(sys.argv[sys.argv.index('-j') + 1]) if '-j' in sys.argv else 3
PAGES = ['index.html']
if '--page' in sys.argv:
    PAGES = [sys.argv[sys.argv.index('--page') + 1]]


def run_step(name, cmd):
    """Spustí krok a vrátí (name, ok, sekundy, řádky výstupu); nic netiskne."""
    t = time.time()
    r = subprocess.run([sys.executable, '-u'] + cmd, cwd=ROOT, capture_output=True, text=True)
    return name, r.returncode == 0, time.time() - t, (r.stdout + r.stderr).strip().split('\n')


def report(res):
    name, ok, sec, out = res
    print('%-34s %-8s %5.0f s' % (name, 'OK' if ok else 'SELHALO', sec))
    if not ok:
        tail = out[-25:]
        for line in [l for l in out[:-25] if l.startswith(('CHYBA', 'FAIL', 'Traceback'))][:15]:   # selhané kontroly mimo konec výstupu
            print('    ' + line)
        for line in tail:
            print('    ' + line)
    else:
        for line in out:
            if line.startswith(('výkon:', 'lint ')):
                print('    ' + line)
    sys.stdout.flush()
    return ok


def plan():
    """Vrátí všechny kroky v původním pořadí jako (samostatný, název, příkaz). Samostatné běží po jednom a až po paralelních:
    smoke a env_beta měří výkon (draw cally, čas simulace), mp_beta závisí na časování lockstepu.
    Dočasné soubory jsou unikátní podle PID (_test_<pid>.html), snímky mají různé názvy (smoke jde do out/index|beta,
    ostatní testy do out/beta pod vlastní předponou), a smoke s ostatními nikdy neběží současně."""
    allst = []
    if os.path.isdir(os.path.join(ROOT, 'vendor')):
        allst.append((False, 'vendor (Three.js, sha256)', ['tests/test_vendor.py']))
    if os.path.isdir(os.path.join(ROOT, 'assets')):
        allst.append((False, 'assets (textury, licence)', ['tests/test_assets.py']))
    if os.path.isdir(os.path.join(ROOT, 'assets', 'sounds')):
        allst.append((False, 'zvuky (CC0, manifest)', ['tests/test_sounds.py']))
    for p in PAGES:
        allst.append((False, 'lint ' + p, ['tests/lint.py', '--page', p]))
    for p in PAGES:
        allst.append((True, 'smoke ' + p + (' (rychlý)' if FAST else ''), ['tests/smoke.py', '--page', p] + (['--quick'] if FAST else [])))
    for p in PAGES:
        if True:
            allst.append((False, 'modely glTF ' + p, ['tests/models_beta.py', '--page', p]))
            allst.append((False, 'pěchota z dálky (VAT) ' + p, ['tests/vat_beta.py', '--page', p]))
            allst.append((False, 'ekonomika (voda, palivo) ' + p, ['tests/economy_beta.py', '--page', p]))
            allst.append((False, 'zdroje vody a benzínu (zabírání, výnos, nedostatek) ' + p, ['tests/resources_beta.py', '--page', p]))
            allst.append((False, 'velitel AI (taktiky, směry, nájezdy, obléhání) ' + p, ['tests/ai_beta.py', '--page', p]))
            allst.append((True, 'prostředí (stromy, podrost, skály) ' + p, ['tests/env_beta.py', '--page', p]))
            allst.append((False, 'budovy (střešní prvky, zřícení) ' + p, ['tests/bld_beta.py', '--page', p]))
            allst.append((False, 'determinismus ' + p, ['tests/determinism_beta.py', '--page', p]))
            allst.append((False, 'vítězství (pokračovat do zničení) ' + p, ['tests/victory_beta.py', '--page', p]))
            allst.append((False, 'nové jednotky (opravář, zdravotník, ženista, odstřelovač, transportér) ' + p, ['tests/units_beta.py', '--page', p]))
            allst.append((False, 'mise (stavebnice, nábor, uložení, dohratelnost) ' + p, ['tests/missions_beta.py', '--page', p]))
            allst.append((False, 'kampaň 2 (pp_camp2, převod, cloud c2, menu) ' + p, ['tests/camp2_beta.py', '--page', p]))
            allst.append((False, 'mapa tažení, volba cesty, družina ' + p, ['tests/campmap_beta.py', '--page', p]))
            allst.append((False, 'Dějství V Srdce Prahy (volné pořadí, mapa, dohratelnost) ' + p, ['tests/beta2_kampan5.py', '--page', p]))
            allst.append((False, 'střelba jen s přímým výhledem (budovy blokují) ' + p, ['tests/beta2_strelba_los.py']))
            allst.append((False, 'denní bitva a žebříček ' + p, ['tests/beta2_denni.py']))
            allst.append((False, 'týdenní výzva (pravidla, žebříček) ' + p, ['tests/beta2_tydenni.py']))
            allst.append((False, 'průchod jednotek centrem (Staré Město, Karlín) ' + p, ['tests/beta2_pruchod_centrum.py']))
            allst.append((True, 'multiplayer 1v1 (lockstep) ' + p, ['tests/mp_beta.py', '--page', p]))
    return allst


# Orientační délka kroků v sekundách (poslední měření při -j 3): paralelní skupina spouští nejdelší kroky jako první, ať žádný dlouhý
# krok nezačne až na konci a nenatáhne celou sadu. Jen pořadí spouštění a výpisu; kroky bez záznamu zůstanou v původním pořadí.
HINT = {'tests/models_beta.py': 570, 'tests/missions_beta.py': 570, 'tests/bld_beta.py': 390, 'tests/economy_beta.py': 250, 'tests/victory_beta.py': 220}


def main():
    allst = plan()
    if JOBS > 1:
        par = sorted([x for x in allst if not x[0]], key=lambda x: -HINT.get(x[2][0], 0))   # sorted je stabilní
        allst = par + [x for x in allst if x[0]]
    if JOBS <= 1:   # dnešní chování: sekvenčně, původní pořadí
        groups = [('sekvenčně', [(n, c) for _, n, c in allst], 1)]
    else:
        groups = [('paralelně (-j %d)' % JOBS, [(n, c) for sl, n, c in allst if not sl], JOBS),
                  ('samostatně (výkon, časování)', [(n, c) for sl, n, c in allst if sl], 1)]
    if DRY:
        for title, steps, n in groups:
            print('[%s]' % title)
            for i, (name, cmd) in enumerate(steps):
                print('  %2d. %-40s %s' % (i + 1, name, ' '.join(cmd)))
        return
    ok = True
    for title, steps, n in groups:
        if n <= 1:
            for name, cmd in steps:
                ok &= report(run_step(name, cmd))
        else:
            # kroky se stejným zámkem (lint.py maže a plní sdílený .cache/lint/) běží po sobě v jednom vlákně
            def job(batch):
                return [run_step(nm, cm) for nm, cm in batch]
            batches, bykey = [], {}
            for name, cmd in steps:
                key = 'lint' if cmd[0] == 'tests/lint.py' else None
                if key and key in bykey:
                    bykey[key].append((name, cmd))
                else:
                    b = [(name, cmd)]
                    batches.append(b)
                    if key:
                        bykey[key] = b
            with ThreadPoolExecutor(max_workers=n) as ex:
                futs = [ex.submit(job, b) for b in batches]
                for f in futs:   # výpis v plánovaném pořadí, každý krok vcelku
                    for res in f.result():
                        ok &= report(res)
    print('CELKEM:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
