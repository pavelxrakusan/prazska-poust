#!/usr/bin/env python3
"""Snímky budov zblízka (C2, v13.6): hala, panelák, dům z ~60-100 m -> tests/out/budovy/<q>_<typ>_<tag>.jpg. Volba --tag pred|po.
    python tests/trees_shots.py [--q high|mid]"""
import os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, TEST, OUT, serve, wait_js
from playwright.sync_api import sync_playwright

PO = os.path.join(os.path.dirname(OUT), 'budovy')
os.makedirs(PO, exist_ok=True)
Q = sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'high'
errs = []


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def start(ctx, nofar):
    pg = ctx.new_page()
    pg.set_default_timeout(240000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % Q)
    if nofar:
        pg.add_init_script("window.__noTreeFar=1")
    if '--head' in sys.argv:   # stav HEAD: js/40 a vector-worker z .cache/head (git show HEAD:...)
        hf = {'js/40-budovy-prostredi.js': '.cache/head/40.js', 'js/workers/vector-worker.js': '.cache/head/vw.js'}
        def h(route):
            from urllib.parse import urlparse
            rel = urlparse(route.request.url).path.lstrip('/')
            if rel in hf:
                return route.fulfill(status=200, body=open(os.path.join(smoke.ROOT, hf[rel]), 'rb').read(), headers={'Content-Type': 'text/javascript', 'Cache-Control': 'no-store'})
            return serve(route)
        pg.route(BASE + '**', h)
    else:
        pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 240)
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    wait_js(pg, "Object.values(window.__envGlb||{}).every(v=>v!=='loading')&&Object.values(window.__natGlb||{}).every(v=>v!=='loading')", 240)
    pg.evaluate("()=>{window.__game.paused=true;const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}")
    return pg


def run():
    import atexit
    atexit.register(lambda: print('chyby:', errs))
    tag = sys.argv[sys.argv.index('--tag') + 1] if '--tag' in sys.argv else 'po'
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1280, 'height': 720})
        pg = start(ctx, False)
        pick = pg.evaluate("""()=>{
          const hq=window.__game.ents.find(e=>e.team===0&&e.type==='hq');const out={};
          const near=b=>Math.hypot(b.x-hq.x,b.z-hq.z);
          [[2,'hala'],[1,'panelak'],[0,'dum'],[4,'obcan']].forEach(([t,n])=>{
            let best=null;for(const b of window.BINFO){if(!b.osm||b.dead||b.typ!==t||b.lm!==undefined&&b.lm!==null&&b.lm>=0)continue;if(t!==2&&near(b)>900)continue;
              const sc=(t===2||t===1)?b.r:-near(b);if(!best||sc>best.sc)best={sc,x:b.x,z:b.z,r:b.r,h:b.h};}
            if(best)out[n]=best;});return out;}""")
        print(tag, pick)
        pg.evaluate("t=>window.__wx2.tod(t)", .5)
        for nm, c in pick.items():
            for d, pt, yaw in ((90, 35, 0.6), (45, 28, 2.4)):
                pg.evaluate("a=>{const g=window.__game;g.cam.yaw=a[0];g.cam.x=a[1];g.cam.z=a[2];g.cam.dist=a[3];g.cam.pitch=a[4];g.cam.pa=false;g.step(0.05,2);}",
                            [yaw, c['x'], c['z'], d + c['r'] * 0.6, pt * 3.14159265 / 180])
                frames(pg, 8)
                open(os.path.join(PO, '%s_%s_%d_%s.jpg' % (Q, nm, d, tag)), 'wb').write(pg.screenshot(type='jpeg', quality=90))
        pg.close()
        b.close()
    print('chyby:', errs)
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    smoke.build_test_copy()
    run()
