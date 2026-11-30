"""Smoke test Pražské pouště.

Spuštění (z kořene repozitáře):
    pip install playwright && python -m playwright install chromium
    python tests/smoke.py            # bez okna
    python tests/smoke.py --headed   # s oknem prohlížeče

Test si udělá kopii index.html s testovacími háčky (window.__game rozšíří
o interní funkce), servíruje repozitář přes Playwright (page.route, bez lokálního portu) a projde: menu, rychlou bitvu,
velitele + strom dovedností, misi kampaně a 2 minuty simulace s AI.
Snímky obrazovky ukládá do tests/out/.
"""
import mimetypes, os, re, sys, json
from urllib.parse import urlparse, unquote
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# relativní cesta z .claude/settings.json (env) se vztahuje ke kořeni projektu, ne k aktuální složce
_bp = os.environ.get('PLAYWRIGHT_BROWSERS_PATH')
if _bp and _bp != '0' and not os.path.isabs(_bp):
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = os.path.join(ROOT, _bp)
BASE = 'http://pp.test/'   # fiktivní adresa, soubory servíruje přímo Playwright (žádný lokální port)
# testovaná stránka: index.html (ostrá hra) nebo --page beta/index.html (testovací verze)
PAGE = sys.argv[sys.argv.index('--page') + 1] if '--page' in sys.argv else 'index.html'
# kopie s háčky vedle stránky (kvůli relativním cestám), jméno podle PID, aby si souběžné běhy nepřepisovaly soubor
TEST = os.path.join(os.path.dirname(PAGE), '_test_%d.html' % os.getpid())
OUT = os.path.join(ROOT, 'tests', 'out')
os.makedirs(OUT, exist_ok=True)

EXTRA = ("window.__game={get HERO(){return HERO;},heroXP:function(t,v){heroXP(t,v)},"
         "treeLearn:treeLearn,heroGear:heroGear,get HMOD(){return HMOD;},damage:damage,"
         "toggleTree:toggleTree,heroCast:heroCast,get time(){return time;},heroAISpend:heroAISpend,"
         "get CAMP(){return CAMP;},get CAMPI(){return CAMPI;},endGame:endGame,campStart:campStart,"
         "get AU(){return AU;},")

def build_test_copy():
    s = open(os.path.join(ROOT, PAGE), encoding='utf-8').read()
    line = next(l for l in s.split('\n') if l.startswith('window.__dbg='))
    hook = line.replace('window.__game={', EXTRA, 1)
    k = s.rindex('})();\n</script>')
    s = s[:k] + hook + '\n' + s[k:]
    open(os.path.join(ROOT, TEST), 'w', encoding='utf-8').write(s)

def serve(route):
    """Obslouží požadavek na BASE ze souborů projektu (bez HTTP serveru, funguje i v sandboxu)."""
    rel = unquote(urlparse(route.request.url).path).lstrip('/') or 'index.html'
    f = os.path.realpath(os.path.join(ROOT, rel.replace('\0', '')))
    # jen soubory projektu, nikdy .git ani .claude
    if not f.startswith(ROOT + os.sep) or not os.path.isfile(f) or f.split(os.sep)[len(ROOT.split(os.sep))] in ('.git', '.claude', '.venv', '.cache'):
        return route.fulfill(status=404, body='not found')
    ct = mimetypes.guess_type(f)[0] or 'application/octet-stream'
    with open(f, 'rb') as fh:
        route.fulfill(status=200, body=fh.read(), headers={'Content-Type': ct, 'Cache-Control': 'no-store'})

def wait_js(pg, expr, timeout_s):
    """Čeká, až výraz v stránce platí. Náhrada wait_for_function: ta řetězec vyhodnocuje
    přes eval ve stránce a CSP hry (bez 'unsafe-eval') ji správně zablokuje."""
    import time
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            if pg.evaluate('() => !!(' + expr + ')'):
                return
        except Exception:
            pass  # stránka se právě přenačítá (změna výseku mapy)
        pg.wait_for_timeout(250)
    raise TimeoutError('nesplněno do %d s: %s' % (timeout_s, expr))

def click(pg, sel):
    """Klik přes DOM: nečeká na snímek animace, který je při softwarovém WebGL (Docker, bez GPU) velmi pomalý."""
    pg.wait_for_selector(sel, state='visible', timeout=60000)
    pg.eval_on_selector(sel, 'e => e.click()')

def main():
    build_test_copy()
    try:
        run()
    finally:  # _test.html nikdy nezůstane v repozitáři
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)

def run():
    url = BASE + TEST.replace(os.sep, '/')
    errs = []; ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless='--headed' not in sys.argv, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS','').split() or None)
        pg = b.new_page(viewport={'width': 1440, 'height': 860})
        pg.route(BASE + '**', serve)
        pg.set_default_timeout(120000)  # softwarové WebGL v Dockeru: snímky a akce čekají na pomalé framy
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(url)
        wait_js(pg, "document.getElementById('go').disabled===false", 180)
        pg.screenshot(path=f'{OUT}/01_menu.png')
        # rychlá bitva
        click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go'); pg.wait_for_timeout(2500)
        r = pg.evaluate("""()=>{const g=window.__game;const hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const HS=g.HERO[0];HS.rec=true;const h=g.spawn('hero',0,hq.x+30,hq.z+25);g.setSel([h]);
          g.heroXP(0,1500);const L=['A1','B1','C1','A2'].map(id=>g.treeLearn(0,id));g.heroGear(0,1);
          return {lvl:HS.lvl,learned:L,tree:HS.tree,hp:Math.round(h.maxhp)};}""")
        print('velitel:', json.dumps(r, ensure_ascii=False))
        ok &= all(r['learned'])
        pg.keyboard.press('KeyK'); pg.wait_for_timeout(500); pg.screenshot(path=f'{OUT}/02_strom.png')
        pg.keyboard.press('Escape')
        pg.evaluate("window.__game.step(0.1,1200)")
        bad = pg.evaluate("window.__game.ents.filter(e=>!e.dead&&!isFinite(e.hp)).length")
        print('simulace 120 s, jednotek s NaN HP:', bad); ok &= bad == 0
        pg.screenshot(path=f'{OUT}/03_bitva.png')
        # kampaň (čistý stav)
        pg.evaluate("localStorage.removeItem('pp_camp')"); pg.goto(url)
        wait_js(pg, "document.getElementById('go').disabled===false", 180)
        click(pg, '#mnav [data-tab=camp]'); click(pg, '[data-cn="pra"]'); pg.wait_for_timeout(300)
        click(pg, '[data-cm="0"]')   # mise může přenačíst stránku s jiným výsekem mapy
        for _ in range(5):
            try:
                wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.CAMPI===0", 180); break
            except Exception:
                pg.wait_for_timeout(1500)
        pg.wait_for_timeout(800)
        pg.evaluate("()=>{const g=window.__game;g.SECTORS.slice(0,4).forEach(S=>{S.owner=0;S.cap=100});g.step(0.1,3)}")
        pg.wait_for_timeout(500)
        r = pg.evaluate("[window.__game.state, window.__game.CAMP&&window.__game.CAMP.done]")
        print('kampaň mise 1:', r); ok &= r[0] == 'over' and r[1] == [0]
        pg.screenshot(path=f'{OUT}/04_kampan.png')
        b.close()
    print('chyby v konzoli:', errs[:5]); ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO'); sys.exit(0 if ok else 1)

if __name__ == '__main__':
    main()
