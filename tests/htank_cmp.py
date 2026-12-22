"""Beta: porovnání barev těžkého tanku (tank_v2 proti zálohe units2/htank.glb a ostatním vozidlům units2), den a noc, oba týmy.
Jen index.html, běží v pp-dev:  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/htank_cmp.py
Výstup: tests/out/htank/cmp_<nový|starý>_<den|noc>.png (řada htank, tank, scout, harv, arty; tým 0 vpředu, tým 1 vzadu).
"""
import os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click
from playwright.sync_api import sync_playwright

HT = os.path.join(os.path.dirname(OUT), 'htank')
os.makedirs(HT, exist_ok=True)
errs = []


def page(ctx, fn):
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', fn)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go'); pg.wait_for_timeout(2500)
    wait_js(pg, "Object.values(window.__unitGlb).every(v=>v!=='loading')", 120)
    pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")
    return pg


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})

        def nf(route):
            if route.request.url.endswith('/tank_v2/tank_v2.glb'):
                return route.fulfill(status=404, body='not found')
            return serve(route)
        for nm, fn in (('novy', serve), ('stary', nf)):
            pg = page(ctx, fn)
            print(nm, pg.evaluate("()=>window.__unitGlbSrc.htank"))
            pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),sc=window.__dbg.scene,T=window.__THREE,B={x:hq.x+300,z:hq.z+300};
              const gr=new T.Mesh(new T.PlaneGeometry(500,500),new T.MeshStandardMaterial({color:0x9a8a6a,roughness:1}));gr.rotation.x=-Math.PI/2;gr.position.set(B.x,g.H(B.x,B.z)-.02,B.z);gr.receiveShadow=true;sc.add(gr);
              const keep=[gr];['htank','tank','scout','harv','arty'].forEach((t,i)=>[0,1].forEach(tm=>{const m=window.__ugModel(t,tm);if(!m)return;if(t==='htank')m.scale.setScalar(1.22);m.position.set(B.x+(i-2)*15,g.H(B.x,B.z),B.z+tm*17);m.rotation.y=.6+tm*.4;sc.add(m);keep.push(m);}));
              window.__B=B;window.__keep=keep;}""")
            for tod, tn in ((.5, 'den'), (.02, 'noc')):
                pg.evaluate("""([t])=>{const g=window.__game,B=window.__B;g.paused=true;window.__wx2.tod(t);g.cam.x=B.x;g.cam.z=B.z+8;g.cam.dist=60;g.cam.yaw=0;g.step(0.05,80);window.__dbg.scene.children.forEach(c=>{if(!c.isLight&&!window.__keep.includes(c)&&!c.isCamera&&!c.isInstancedMesh)c.visible=false;});}""", [tod])
                pg.wait_for_timeout(1000); pg.screenshot(path=os.path.join(HT, 'cmp_%s_%s.png' % (nm, tn)))
            pg.close()
        b.close()
    print('chyby:', errs)
    return not errs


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
