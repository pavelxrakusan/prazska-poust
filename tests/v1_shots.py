"""Beta2 fáze V1 „vyprahlá Praha“: snímky bitvy (Točná, Staré Město se Vltavou, noc) a Mapy Prahy (celek, zblízka, obzor), 1440×900.
Výstup: tests/out/v1/<tag>_*.png (tag = pred nebo po). Bez kontrol, jen snímky (výkon a vzhled posuzuje Pavel v prohlížeči).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/v1_shots.py --tag pred [--only tocna|mesto|noc|mapa]
"""
import os, sys, json
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUT = os.path.join(ROOT, 'tests', 'out', 'v1')
os.makedirs(OUT, exist_ok=True)
TAG = sys.argv[sys.argv.index('--tag') + 1] if '--tag' in sys.argv else 'po'
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
VP = (1440, 900)
EVAL = sys.argv[sys.argv.index('--eval') + 1] if '--eval' in sys.argv else ''
VIEWS = sys.argv[sys.argv.index('--views') + 1].split(',') if '--views' in sys.argv else None
errs = []


def shot(pg, name, wait=700):
    pg.wait_for_timeout(wait)
    pg.screenshot(path=os.path.join(OUT, '%s_%s.png' % (TAG, name)))
    print('  snímek', name)
    sys.stdout.flush()


def frames(pg, n=4):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def newpage(b, url):
    ctx = b.new_context(viewport={'width': VP[0], 'height': VP[1]})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_vycvik','1')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.goto(url)
    return ctx, pg


def start(b, win):
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    bt.update({'ws': 'klasik'} if win is None else {'win': win, 'ws': 'vlastni'})
    ctx, pg = newpage(b, BASE + TEST.replace(os.sep, '/') + boot(bt))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__simSeed=12345;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.wait_for_timeout(2500)
    return ctx, pg


def cam(pg, x, z, dist, yaw, pitch):
    pg.evaluate("a=>window.__game.camSet(a[0],a[1],a[2],a[3],a[4])", [x, z, dist, yaw, pitch])
    frames(pg, 8)


def battle(b, tag, win, views, night=False):
    print('bitva', tag)
    ctx, pg = start(b, win)
    if night:
        pg.evaluate("()=>{time=DAYLEN*0.60;}")
    if EVAL:
        print('eval:', pg.evaluate(EVAL))
    hq = pg.evaluate("()=>{const g=window.__game,h=g.ents.find(e=>e.team===0&&e.type==='hq');return [h.x,h.z]}")
    for name, dx, dz, dist, yaw, pitch in views:
        if VIEWS and name not in VIEWS:
            continue
        cam(pg, hq[0] + dx, hq[1] + dz, dist, yaw, pitch)
        pg.wait_for_timeout(1500)
        shot(pg, '%s_%s' % (tag, name))
    ctx.close()


def mapa(b):
    print('mapa')
    ctx, pg = newpage(b, BASE + TEST.replace(os.sep, '/') + '#mapa')
    wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready", 180)
    pg.evaluate("()=>window.__game.camSet(2500,-7500,9000,0.2,1)")
    frames(pg, 20)
    pg.wait_for_timeout(5000)
    for name, x, z, d, yaw, pitch in (('celek', 2500, -7500, 9000, 0.2, 60 * 3.14159 / 180),
                                      ('zblizka', 1192, -10992, 1200, 0.3, 50 * 3.14159 / 180),
                                      ('obzor', 1192, -10992, 2600, 0.4, 0.32),
                                      ('jih', -1341, -2030, 3000, 0.2, 0.5)):
        pg.evaluate("a=>window.__game.camSet(a[0],a[1],a[2],a[3],a[4])", [x, z, d, yaw, pitch])
        frames(pg, 20)
        pg.wait_for_timeout(6000)
        shot(pg, 'mapa_' + name, 1500)
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        if ONLY in ('', 'tocna'):
            battle(b, 'tocna', None, (('vys', 0, 40, 420, 0.3, 0.9), ('nizko', 0, 60, 110, 0.5, 0.42), ('dal', 0, 300, 1500, 0.2, 0.34)))
        if ONLY in ('', 'mesto'):
            battle(b, 'mesto', [1194, -10990, 2000], (('vys', 0, 0, 420, 0.3, 0.9), ('nizko', 0, 0, 120, 0.5, 0.42), ('dal', 0, 0, 1500, 0.2, 0.34)))
        if ONLY in ('', 'noc'):
            battle(b, 'noc', None, (('vys', 0, 40, 420, 0.3, 0.9),), night=True)
        if ONLY in ('', 'mapa'):
            mapa(b)
        b.close()
    print('chyby:', errs[:5])


if __name__ == '__main__':
    smoke.EXTRA += "camSet:camSet,get cam(){return cam},"
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
