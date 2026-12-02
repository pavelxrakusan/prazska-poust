"""Render trailerů Pražské pouště: deterministicky snímek po snímku z beta/index.html (Three.js r187).

POUŽITÍ (vše v kontejneru pp-dev, každý příkaz samostatně, začínat `docker`):

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev pip install --target .cache/pylib imageio-ffmpeg numpy   # jednou
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/render.py --fmt 16x9 --draft          # náhled 1280x720, 15 fps
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/render.py --fmt 16x9                  # plný render 1920x1080, 30 fps
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/render.py --fmt 9x16                  # 1080x1920
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/music.py --fmt 16x9                   # hudba z events (po renderu)
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/build.py --fmt 16x9                   # mp4, náhledy, kontaktní arch

Volby renderu: --shots id1,id2 (jen vybrané záběry; stav jiných záběrů se nepřenáší, každý záběr se rozjíždí od nuly se svým semínkem),
--preview (3 snímky z každého záběru pro kontrolu kamer, v kombinaci s --draft za pár minut), --seed N, --q low|mid|high (výchozí high),
--probe '{json}' nebo --probe @soubor.json (průzkum mapy a měření, viz probe.py). Výběr kamer a míst: tools/trailer/plan.py (souřadnice, předkontrola kamery proti budovám).

JAK TO FUNGUJE
- Stránku servíruje page.route (žádný port), beta/index.html se zkopíruje do _trailer_<pid>.html s háčky z tools/trailer/hook.js
  (originál se nemění, kopie se vždy smaže).
- Čas je virtuální (tools/trailer/clock.js): requestAnimationFrame / performance.now / Date.now řídí skript. Jedno volání
  __pump(33,33 ms) = přesně jeden snímek hry a jeden render. Video je plynulé bez ohledu na rychlost softwarového WebGL.
  (Playwright page.clock by při kroku 33 ms vyvolal 2 snímky rAF = 2 rendery na jeden snímek videa, proto vlastní fronta rAF.)
- Math.random je ze semínka (--seed), takže stejné semínko = stejný trailer.
- Mlha války je vypnutá, HUD skrytý, volná kamera (oko, cíl, fov) s Catmull-Rom interpolací klíčů.
- Titulky a závěrečná karta jsou DOM overlay (#trl), jejich stav se počítá z času snímku (žádné CSS animace v reálném čase).
- Zvukové události (výbuchy, výstřely, čas ve videu) se ukládají do .cache/trailer/work/<fmt>/events.json pro music.py.
- Snímky: .cache/trailer/work/<fmt>/frames/%05d.jpg. Výstup: .cache/trailer/out/.
"""
import mimetypes, os, sys, json, time as _time
from urllib.parse import urlparse, unquote

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'trailer'))
_bp = os.environ.get('PLAYWRIGHT_BROWSERS_PATH')
if _bp and _bp != '0' and not os.path.isabs(_bp):
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = os.path.join(ROOT, _bp)
from playwright.sync_api import sync_playwright

BASE = 'http://pp.test/'
HERE = os.path.join(ROOT, 'tools', 'trailer')
CACHE = os.path.join(ROOT, '.cache', 'trailer')
PAGE = 'beta/index.html'
TEST = 'beta/_trailer_%d.html' % os.getpid()


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


SEED = int(arg('--seed', 12345))
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % SEED)


def build_copy():
    import subprocess
    snap = os.path.join(CACHE, 'beta_snapshot.html')
    if not os.path.exists(snap) or '--resnap' in sys.argv:   # jednorázový snímek bety z pevného commitu (--commit SHA), aby změny v betě render nerozbily
        os.makedirs(CACHE, exist_ok=True)
        sha = arg('--commit', '29b026e')
        open(snap, 'wb').write(subprocess.run(['git', 'show', '%s:beta/index.html' % sha], capture_output=True, cwd=ROOT).stdout)
    s = open(snap, encoding='utf-8').read()
    hook = open(os.path.join(HERE, 'hook.js'), encoding='utf-8').read()
    k = s.rindex('})();\n</script>')
    s = s[:k] + hook + '\n' + s[k:]
    assert 'function pickBases(){' in s
    global PAGE_HTML
    PAGE_HTML = s.encode('utf-8')


PAGE_HTML = b''


def serve(route):
    if unquote(urlparse(route.request.url).path).lstrip('/') == TEST:   # kopie bety s háčky se servíruje z paměti, na disku nevzniká
        return route.fulfill(status=200, body=PAGE_HTML, headers={'Content-Type': 'text/html', 'Cache-Control': 'no-store'})
    rel = unquote(urlparse(route.request.url).path).lstrip('/') or 'index.html'
    f = os.path.realpath(os.path.join(ROOT, rel.replace('\0', '')))
    if not f.startswith(ROOT + os.sep) or not os.path.isfile(f) or f.split(os.sep)[len(ROOT.split(os.sep))] in ('.git', '.claude', '.venv', '.cache'):
        return route.fulfill(status=404, body='not found')
    ct = mimetypes.guess_type(f)[0] or 'application/octet-stream'
    with open(f, 'rb') as fh:
        route.fulfill(status=200, body=fh.read(), headers={'Content-Type': ct, 'Cache-Control': 'no-store'})


def pump(pg, n=1, dt=1000 / 30):
    pg.evaluate('([n,dt])=>{for(let i=0;i<n;i++)window.__pump(dt)}', [n, dt])


def wait_pump(pg, expr, max_s=240, dt=33):
    """Čeká na výraz a přitom točí virtuální snímky (načítání hry potřebuje rAF)."""
    end = _time.time() + max_s
    while _time.time() < end:
        pump(pg, 1, dt)
        try:
            if pg.evaluate('()=>!!(' + expr + ')'):
                return
        except Exception:
            pass
        pg.wait_for_timeout(400)
    raise TimeoutError(expr)


def open_game(p, w, h, errs):
    b = p.chromium.launch(headless=True)
    ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.add_init_script(SEED_JS)
    pg.add_init_script(path=os.path.join(HERE, 'clock.js'))
    pg.add_init_script("try{localStorage.setItem('pp_q','%s');" % arg('--q', 'high') + "localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}")
    pg.route(BASE + '**', serve)
    pg.set_default_timeout(300000)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
    pg.goto(BASE + TEST)
    wait_pump(pg, "document.getElementById('go')&&document.getElementById('go').disabled===false")
    # počkat na asynchronní glTF modely a textury (jinak by se vzhled mezi běhy lišil)
    wait_pump(pg, "window.__terTex&&Object.values(window.__unitGlb||{}).every(v=>v!=='loading')&&Object.values(window.__natGlb||{}).every(v=>v!=='loading')&&Object.values(window.__propsGlb||{}).every(v=>v!=='loading')", 400)
    return b, ctx, pg


def start_battle(pg):
    pg.evaluate("()=>{window.__seed(%d);document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}" % SEED)
    wait_pump(pg, "window.__game&&window.__game.state==='play'&&window.__game.ents.length>5", 120)
    pg.evaluate('()=>window.__tr.hide()')


def main():
    errs = []
    if '--probe' in sys.argv:
        import probe
        return probe.run(sys.modules[__name__], errs)
    import shots
    return shots.run(sys.modules[__name__], errs)


if __name__ == '__main__':
    build_copy()
    try:
        main()
    finally:
        pass
