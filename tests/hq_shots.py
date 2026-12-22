"""Beta: snímky budovy Velitelství z glTF (assets/models/hq/velitelstvi.glb): den a noc, tým 0 a 1, zblízka, a fallback bez GLB. Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/hq_shots.py

Výstup: tests/out/hq/hq_<den|noc>_t<0|1>.png, hq_fallback.png. Kontroly: oba týmy mají glTF model (userData.glb), zdroj `__unitGlbSrc.hq==='hq'`,
bez GLB (404) zůstane procedurální model a v konzoli není console.error (kromě 404 prohlížeče).
"""
import os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click
from playwright.sync_api import sync_playwright

HQ = os.path.join(os.path.dirname(OUT), 'hq')
os.makedirs(HQ, exist_ok=True)
errs = []


def page(ctx, route_fn):
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', route_fn)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go'); pg.wait_for_timeout(2500)
    wait_js(pg, "Object.values(window.__unitGlb).every(v=>v!=='loading')", 120)
    pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")
    return pg


def shot(pg, team, time_, name, dist, pitch=None):
    pg.evaluate("""([team,tm,dist])=>{const g=window.__game,hq=g.ents.find(e=>e.team===team&&e.type==='hq');g.paused=true;window.__wx2.tod(tm);g.cam.yaw=0;g.cam.x=hq.x+22;g.cam.z=hq.z+6;g.cam.dist=dist;g.step(0.05,3);}""", [team, time_, dist])
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(HQ, name))


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})
        pg = page(ctx, serve)
        r = pg.evaluate("""()=>{const g=window.__game,o={};g.ents.filter(e=>e.type==='hq').forEach(e=>{o['t'+e.team]={glb:!!e.mesh.userData.glb,ui:!!e.mesh.userData.ui,ry:e.mesh.rotation.y,x:e.x,z:e.z};});
          o.src=window.__unitGlbSrc.hq;o.st=window.__unitGlb.hq;o.info=window.__ugInfo('hq');return o;}""")
        print('hq:', r)
        ok &= r.get('t0', {}).get('glb') and r.get('t1', {}).get('glb') and r['src'] == 'hq' and r['st'] == 'ok'
        # tým 1: jeho velitelství je v mlze války, proto model týmu 1 (otočený o π jako při spawnu) stojí vedle velitelství týmu 0
        pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),m=window.__ugModel('hq',1);
          m.position.set(hq.x+45,g.H(hq.x+45,hq.z),hq.z);m.rotation.y=Math.PI;window.__dbg.scene.add(m);}""")
        for tm, nm in ((.5, 'den'), (.02, 'noc')):
            shot(pg, 0, tm, 'hq_%s.png' % nm, 75, 22)
            shot(pg, 0, tm, 'hq_%s_blizko.png' % nm, 48, 22)
        pg.close()

        def nf(route):
            if route.request.url.endswith('hq/velitelstvi.glb'):
                return route.fulfill(status=404, body='not found')
            return serve(route)
        pg = page(ctx, nf)
        r = pg.evaluate("""()=>{const g=window.__game,o={};g.ents.filter(e=>e.type==='hq').forEach(e=>{o['t'+e.team]={glb:!!e.mesh.userData.glb,kids:e.mesh.children.length};});o.st=window.__unitGlb.hq;return o;}""")
        print('hq bez GLB:', r)
        ok &= r['st'] == 'fail' and not r['t0']['glb'] and not r['t1']['glb'] and r['t0']['kids'] > 0
        shot(pg, 0, .5, 'hq_fallback.png', 48)
        pg.close()
        b.close()
    if errs:
        print('CHYBY:'); [print(' ', e) for e in errs]
    print('hq_shots:', 'OK' if ok and not errs else 'SELHALO')
    return ok and not errs


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        good = run()
    finally:
        try:
            os.remove(os.path.join(ROOT, TEST))
        except OSError:
            pass
    sys.exit(0 if good else 1)
