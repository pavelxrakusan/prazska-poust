"""Beta: načítání glTF modelů jednotek (fáze 3). Jen beta/index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/models_beta.py

Kontroly:
  1. normální běh: tank.glb i htank.glb se načtou (window.__unitGlb), tank v bitvě má glTF model (userData.glb), věž se při míření otáčí,
     zničený tank udělá vrak bez chyby;
  2. jednotka vzniklá před dokončením načítání (soubor je zdržený) se po načtení přepne na glTF model se zachovanou pozicí a rotací;
  3. fallback: soubory vrací 404, hra běží dál s procedurálním modelem, v konzoli je jen console.warn (žádné console.error kromě
     samotného 404 prohlížeče).
Snímek tanku: tests/out/beta/model_tank.png.
"""
import os, sys, time
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click
from playwright.sync_api import sync_playwright

errs = []


def on_console(m):
    t = m.text
    if m.type == 'error' and 'Failed to load resource' not in t:   # 404 u fallback testu hlásí sám prohlížeč
        errs.append('console.error: ' + t)
    elif m.type == 'warning' and 'THREE.' in t:
        errs.append('console.warning: ' + t)


def new_page(ctx, route):
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','low')}catch(e){}")
    pg.route(BASE + '**', route)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', on_console)
    return pg


def start_battle(pg):
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go'); pg.wait_for_timeout(2500)
    pg.evaluate("()=>{window.__game.paused=true}")


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})

        # 1) normální načtení
        pg = new_page(ctx, serve)
        start_battle(pg)
        wait_js(pg, "window.__unitGlb&&window.__unitGlb.tank==='ok'&&window.__unitGlb.htank==='ok'", 120)
        r = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const a=g.spawn('tank',0,hq.x+40,hq.z+40),en=g.spawn('tank',1,hq.x+75,hq.z+50),h=g.spawn('htank',0,hq.x+60,hq.z+40);
          g.cam.x=a.x;g.cam.z=a.z+10;g.cam.dist=70;
          return {glb:!!a.mesh.userData.glb,glbEn:!!en.mesh.userData.glb,glbH:!!h.mesh.userData.glb,head:!!a.mesh.userData.head,id:a.id,idE:en.id,info:window.__ugInfo('tank'),state:window.__unitGlb};}""")
        print('glTF tank:', r)
        ok &= r['glb'] and r['glbEn'] and r['glbH'] and r['head'] and r['state'] == {'tank': 'ok', 'htank': 'ok'}
        # míření: nepřítel v dostřelu, věž se musí otočit od výchozího natočení
        pg.evaluate("""([i,j])=>{const g=window.__game,a=g.ents.find(e=>e.id===i),e=g.ents.find(x=>x.id===j);a.face=0;a.mesh.rotation.y=0;e.hp=e.maxhp=1e9;g.step(0.1,15);}""", [r['id'], r['idE']])
        hr = pg.evaluate("([i])=>{const a=window.__game.ents.find(e=>e.id===i);return Math.abs(a.mesh.userData.head.rotation.y)}", [r['id']])
        print('natočení věže při míření (rad):', round(hr, 3))
        ok &= hr > 0.05
        pg.wait_for_timeout(1200)
        pg.screenshot(path=os.path.join(OUT, 'model_tank.png'))
        # vrak
        wr = pg.evaluate("""([i])=>{const g=window.__game,a=g.ents.find(e=>e.id===i);g.damage(a,1e6,null);g.step(0.1,5);return a.dead}""", [r['id']])
        print('vrak glTF tanku, zničen:', wr); ok &= wr is True
        pg.close()

        # 2) přepnutí jednotky vzniklé před načtením: požadavky na .glb se podrží, dokud test nespawnuje tank
        held = []
        def hold(route):
            if route.request.url.endswith('.glb'):
                held.append(route)
                return
            return serve(route)
        pg = new_page(ctx, hold)
        start_battle(pg)
        r = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');const a=g.spawn('tank',0,hq.x+30,hq.z+30);a.mesh.rotation.y=1.1;
          return {glb:!!a.mesh.userData.glb,id:a.id,x:a.mesh.position.x,y:a.mesh.position.y,z:a.mesh.position.z,ry:a.mesh.rotation.y,st:window.__unitGlb.tank};}""")
        print('před načtením:', r, 'podržených požadavků:', len(held))
        ok &= (not r['glb']) and len(held) >= 1
        for rt in held:
            serve(rt)
        wait_js(pg, "window.__unitGlb.tank==='ok'", 120)
        r2 = pg.evaluate("""([i])=>{const a=window.__game.ents.find(e=>e.id===i);return {glb:!!a.mesh.userData.glb,x:a.mesh.position.x,y:a.mesh.position.y,z:a.mesh.position.z,ry:a.mesh.rotation.y,inScene:!!a.mesh.parent};}""", [r['id']])
        print('po načtení:', r2)
        ok &= r2['glb'] and r2['inScene'] and abs(r2['x'] - r['x']) < 1e-6 and abs(r2['z'] - r['z']) < 1e-6 and abs(r2['ry'] - r['ry']) < 1e-6
        pg.close()

        # 3) fallback: 404
        def notfound(route):
            if route.request.url.endswith('.glb'):
                return route.fulfill(status=404, body='not found')
            return serve(route)
        warns = []
        pg = new_page(ctx, notfound)
        pg.on('console', lambda m: warns.append(m.text) if m.type == 'warning' else None)
        start_battle(pg)
        wait_js(pg, "window.__unitGlb&&window.__unitGlb.tank==='fail'", 60)
        r = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');const a=g.spawn('tank',0,hq.x+30,hq.z+30);g.step(0.1,30);
          return {glb:!!a.mesh.userData.glb,head:!!a.mesh.userData.head,state:window.__unitGlb};}""")
        print('fallback 404:', r, 'varování:', [w[:90] for w in warns if 'glTF' in w])
        ok &= (not r['glb']) and r['head'] and r['state']['tank'] == 'fail' and any('glTF' in w for w in warns)
        pg.close()
        b.close()
    print('chyby v konzoli:', errs[:5]); ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
