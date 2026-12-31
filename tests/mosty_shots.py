"""Snímky mostů před a po opravě výšek (Mapa Prahy a bitva): Trojský, Radotínský, Karlův, Výtoň, Čechův.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/mosty_shots.py --tag pred|po [mapa] [bitva]

Výstup tests/out/mosty/<tag>_mapa_<most>.jpg a <tag>_bitva_<most>.jpg. Bitva = rychlá bitva přes #boot s výsekem kolem mostu
(svět W2), zastavená; na Karlově mostě stojí tank, pěšák a průzkumník (mají stát na mostovce, ne v obloucích).
"""
import os, sys, json
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUT = os.path.join(ROOT, 'tests', 'out', 'mosty')
os.makedirs(OUT, exist_ok=True)
TAG = sys.argv[sys.argv.index('--tag') + 1] if '--tag' in sys.argv else 'po'
if '--only' in sys.argv:   # totéž jako proměnná ONLY: jen vybrané pohledy (čárkou)
    os.environ['ONLY'] = sys.argv[sys.argv.index('--only') + 1]
W, HH = 1100, 650
# (jméno, x, z, vzdálenost, yaw, pitch) ve světě W2
MAPV = [
    ('trojsky', 2616, -13601, 350, 1.717, 0.3),
    ('trojsky_blizko', 2605, -13760, 110, 1.717, 0.35),   # jižní nájezd zblízka
    ('radotinsky', -2560, -373, 700, -0.73, 0.3),
    ('karluv', 402, -11000, 300, 2.77, 0.3),
    ('vyton', 439, -8815, 420, 0.104, 0.3),
    ('cechuv', 978, -11643, 300, 1.35, 0.3),
]
# výsek bitvy (střed ve světě W2) a pohledy v něm
BATV = [
    ([1192, -11000], [('karluv', 402, -11000, 260, 2.77, 0.22), ('karluv_shora', 402, -11000, 420, 2.77, 0.7), ('cechuv', 978, -11643, 260, 1.35, 0.22)]),
    ([2600, -13200], [('trojsky', 2616, -13601, 300, 1.717, 0.22)]),
    ([-2400, -400], [('radotinsky', -2560, -373, 600, -0.73, 0.25)]),
    ([440, -9000], [('vyton', 439, -8815, 380, 0.104, 0.22)]),
]


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def page(p, url, errs):
    b = p.chromium.launch(args=os.environ.get('CHROME_ARGS', '').split() or None)
    pg = b.new_context(viewport={'width': W, 'height': HH}).new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(url)
    return b, pg


def mapa(p, errs):
    b, pg = page(p, BASE + TEST.replace(os.sep, '/') + '#mapa', errs)
    wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer", 300)
    try:
        wait_js(pg, "window.__w2.idle()&&window.__w2.drawn()>0", 300)
    except TimeoutError:
        print('  start: nedočkal se idle', flush=True)
    for name, x, z, d, yaw, pitch in MAPV:
        if os.environ.get('ONLY') and name not in os.environ['ONLY'].split(','):
            continue
        pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p)", [x, z, d, yaw, pitch])
        frames(pg, 2)
        try:
            wait_js(pg, "window.__w2.idle()", 150)
            frames(pg, 3)
            wait_js(pg, "window.__w2.idle()", 60)
        except TimeoutError:
            print('  ', name, 'nedočkal se idle, snímek i tak', flush=True)
        frames(pg, 3)
        pg.screenshot(path=os.path.join(OUT, '%s_mapa_%s.jpg' % (TAG, name)), type='jpeg', quality=85)
        print('  snímek mapa', name, flush=True)
    b.close()


def bitva(p, errs):
    for (cx, cz), views in BATV:
        if os.environ.get('ONLY') and not any(v[0] in os.environ['ONLY'].split(',') for v in views):
            continue
        bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': [cx, cz, 2000], 'ws': 'vlastni'}
        b, pg = page(p, BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt, separators=(',', ':'))), errs)
        wait_js(pg, "document.getElementById('go').disabled===false", 300)
        pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
        wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
        pg.wait_for_timeout(2000)
        pg.evaluate("""()=>{window.__game.paused=true;const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")
        wox, woz = pg.evaluate("()=>[WOX,WOZ]")
        if any(v[0] == 'karluv' for v in views):
            pg.evaluate("([x,z])=>{const g=window.__game;['tank','soldier','scout'].forEach((t,i)=>{try{g.spawn(t,0,x+(i-1)*12,z)}catch(e){}});}", [402 - wox, -11000 - woz])
        for name, x, z, d, yaw, pitch in views:
            pg.evaluate("a=>{const g=window.__game;g.camSet(a[0],a[1],a[2],a[3],a[4]);g.step(0.05,3);}", [x - wox, z - woz, d, yaw, pitch])
            pg.wait_for_timeout(1500)
            frames(pg, 8)
            pg.screenshot(path=os.path.join(OUT, '%s_bitva_%s.jpg' % (TAG, name)), type='jpeg', quality=85)
            print('  snímek bitva', name, flush=True)
        b.close()


def main():
    what = [a for a in sys.argv[1:] if a in ('mapa', 'bitva')] or ['mapa', 'bitva']
    errs = []
    smoke.EXTRA += "camSet:camSet,"
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            if 'bitva' in what:
                bitva(p, errs)
            if 'mapa' in what:
                mapa(p, errs)
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby:', errs[:5])
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    main()
