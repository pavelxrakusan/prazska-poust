#!/usr/bin/env python3
"""Snímky stromů z ~400 m (C1, v13.6): před (window.__noTreeFar) a po (daleký LOD z modelu) ze stejné kamery -> tests/out/trees/.
    python tests/trees_shots.py [--q high|mid]"""
import os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, TEST, OUT, serve, wait_js
from playwright.sync_api import sync_playwright

PO = os.path.join(os.path.dirname(OUT), 'trees')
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
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1280, 'height': 720})
        for tag, nofar in ([('po', False)] if '--po' in sys.argv else [('pred', True), ('po', False)]):
            pg = start(ctx, nofar)
            hq = pg.evaluate("()=>{const h=window.__game.ents.find(e=>e.team===0&&e.type==='hq');return [h.x,h.z]}")
            print(tag, 'far:', pg.evaluate("()=>window.__treeFar||null"))
            for nm, d, pt, yaw in (('400', 400, 38, 0.5), ('700', 700, 33, 2.2), ('250', 250, 30, 4.0)):
                pg.evaluate("a=>{const g=window.__game;g.cam.yaw=a[0];g.cam.x=a[1];g.cam.z=a[2];g.cam.dist=a[3];g.cam.pitch=a[4];g.cam.pa=false;g.step(0.05,2);}",
                            [yaw, hq[0] + 22, hq[1] + 6, d, pt * 3.14159265 / 180])
                frames(pg, 6)
                open(os.path.join(PO, '%s_%s_%s.jpg' % (Q, nm, tag)), 'wb').write(pg.screenshot(type='jpeg', quality=90))
            pg.close()
        b.close()
    print('chyby:', errs)
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    smoke.build_test_copy()
    run()
