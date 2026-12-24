"""C3 (grafika 2): snímky IBL a okolí bitvy na high. Běží v pp-dev: python tests/c3_shots.py <tag> (tests/out/c3/<tag>_*.jpg).
Scény: bitva z 400 m šikmo (den, soumrak, noc), jednotky zblízko (den, noc)."""
import os, sys, io
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, serve, wait_js, click
from playwright.sync_api import sync_playwright
TAG = next((a for a in sys.argv[1:] if not a.startswith('-') and a != 'index.html'), 'x')
Q = os.environ.get('C3Q', 'high')
OUT = os.path.join(ROOT, 'tests', 'out', 'c3')
os.makedirs(OUT, exist_ok=True)
errs = []


def frames(pg, n=6):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def run():
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            ctx = b.new_context(viewport={'width': 1280, 'height': 720})
            pg = ctx.new_page()
            pg.set_default_timeout(300000)
            pg.add_init_script(smoke.SEED_JS)
            pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % Q)
            pg.route(BASE + '**', serve)
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
            pg.goto(BASE + TEST.replace(os.sep, '/'))
            wait_js(pg, "document.getElementById('go').disabled===false", 300)
            click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go')
            wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
            pg.wait_for_timeout(2500)
            wait_js(pg, "Object.values(window.__unitGlb).every(v=>v!=='loading')", 120)
            pg.evaluate("""()=>{window.__game.paused=true;const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")
            pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),hq1=g.ents.find(e=>e.team===1&&e.type==='hq');
              const mx=(hq.x+hq1.x)/2,mz=(hq.z+hq1.z)/2;window.__mid=[mx,mz,hq.x,hq.z];
              ['tank','htank','scout','raider','arty','aav','heli','soldier','rocket'].forEach((t,i)=>[0,1].forEach(tm=>{try{g.spawn(t,tm,mx+(i-4)*9,mz+tm*14)}catch(e){}}));}""")
            def shot(name, x, z, d, pitch, yaw, tod):
                pg.evaluate("t=>{window.WXTODF=t}", tod)
                pg.evaluate("a=>{const g=window.__game;g.cam.yaw=a[4];g.cam.x=a[0];g.cam.z=a[1];g.cam.dist=a[2];g.cam.pitch=a[3];g.cam.pa=false;g.step(0.05,3);}", [x, z, d, pitch, yaw])
                pg.wait_for_timeout(1800); frames(pg, 8)
                open(os.path.join(OUT, '%s_%s.jpg' % (TAG, name)), 'wb').write(pg.screenshot(type='jpeg', quality=90))
            mid = pg.evaluate("()=>window.__mid")
            hq = pg.evaluate("()=>{const h=window.__game.ents.find(e=>e.team===0&&e.type==='hq');return [h.x,h.z]}")
            shot('bitva400_den', hq[0] + 60, hq[1], 400, .62, .5, .5)
            shot('bitva1400_den', hq[0] + 60, hq[1], 1400, .8, .5, .5)
            shot('bitva400_noc', hq[0] + 60, hq[1], 400, .62, .5, .02)
            shot('bitva1400_noc', hq[0] + 60, hq[1], 1400, .8, .5, .02)
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t): os.remove(t)
    print('chyby:', errs[:6])
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    run()
