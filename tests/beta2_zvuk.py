"""Beta2: jednorázové zvuky ze vzorků (beta2/js/20-zvuk.js, beta2/assets/sounds). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_zvuk.py

a) po auInit se vzorky načtou (window.__snd: loaded == total >= 25, failed 0) a všechny skupiny, které kód volá, mají varianty,
b) simulované selhání fetch (route abort na assets/sounds/**): hra se spustí a hraje, __snd.failed > 0, žádné chyby v konzoli,
   volání zvukových funkcí nic nerozbije (fallback = dnešní syntéza),
c) stateHash po stejném počtu ticků je s vzorky i bez nich stejný (zvuk nesmí ovlivnit simulaci).
"""
import os, sys, json
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)
B = None


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def skirmish(block):
    bt = {'win': [1800, -9800, 2000], 'ws': 'vlastni', 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    ctx = B.new_context(viewport={'width': 1024, 'height': 640})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','low')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    if block:
        pg.route('**/assets/sounds/**', lambda r: r.abort())
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' and 'ERR_FAILED' not in m.text and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt, separators=(',', ':'))))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__simSeed=%d;auInit();document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % smoke.SEED)
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    return ctx, pg


def run():
    print('a) vzorky se načtou')
    ctx, pg = skirmish(False)
    wait_js(pg, "window.__snd&&window.__snd.done===true", 120)
    s = pg.evaluate("()=>({s:window.__snd,v:Object.keys(AUS.v).sort()})")
    print('  ', s['s'], s['v'])
    check(s['s']['loaded'] >= 25 and s['s']['loaded'] == s['s']['total'] and s['s']['failed'] == 0, 'načteno %d/%d, selhalo %d' % (s['s']['loaded'], s['s']['total'], s['s']['failed']))
    for k in ('rifle', 'mg', 'cannon', 'rocket', 'boom_s', 'boom_l', 'collapse', 'ui_click', 'ui_sel', 'ui_ok', 'ui_err', 'alarm'):
        check(k in s['v'], 'skupina ' + k)
    r = pg.evaluate("""()=>{const out={};try{
      out.st=AU.ctx.state;
      out.p1=ausPlay('rifle',null,.3,0,1,2);out.p2=ausPlay('nic',null,.3,0,1,2);
      let n=0;for(let i=0;i<6;i++)if(ausPlay('mg',null,.3,0,1,2))n++;out.n=n;
      auShot({team:0,x:cam.x,z:cam.z},'rifle');auBoom(cam.x,cam.z,14,false);auCollapse(cam.x,cam.z,10);auClick();auSel('b');auCmd();auChime('built');auChime('deny');auAlert({});auStep(cam.x,cam.z);auBuild(cam.x,cam.z);auHitB(cam.x,cam.z);
      out.ok=true;}catch(e){out.err=String(e);}return out;}""")
    print('  ', r)
    check(r.get('ok') and r['p1'] is True and r['p2'] is False, 'ausPlay: známá skupina true, neznámá false, volání funkcí bez chyby')
    h1 = pg.evaluate("()=>{const g=window.__game;g.step(1/30,300);return g.stateHash();}")
    ctx.close()

    print('b) selhání načtení (route abort)')
    ctx, pg = skirmish(True)
    wait_js(pg, "window.__snd&&window.__snd.done===true", 120)
    s = pg.evaluate("()=>window.__snd")
    check(s['loaded'] == 0 and s['failed'] != 0, 'bez vzorků: %s' % s)
    r = pg.evaluate("""()=>{const out={};try{
      auShot({team:0,x:cam.x,z:cam.z},'rifle');auShot({team:0,x:cam.x,z:cam.z},'rocket');auBoom(cam.x,cam.z,14,false);auCollapse(cam.x,cam.z,10);auClick();auSel('b');auCmd();auChime('built');auChime('deny');auAlert({});
      out.ok=true;}catch(e){out.err=String(e);}return out;}""")
    check(r.get('ok'), 'fallback na syntézu bez chyby %s' % r)
    h2 = pg.evaluate("()=>{const g=window.__game;g.step(1/30,300);return [g.stateHash(),g.state];}")
    check(h2[1] == 'play', 'hra běží (%s)' % h2[1])
    check(h1 == h2[0], 'stateHash po 300 ticích je s vzorky i bez nich stejný (%s)' % h1)
    ctx.close()


def main():
    global B
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            B = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            run()
            B.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
