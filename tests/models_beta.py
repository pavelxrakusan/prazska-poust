"""Beta: načítání glTF modelů jednotek (fáze 3). Jen beta/index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/models_beta.py

Kontroly:
  1. normální běh: všechna vozidla (tank, htank, scout, raider, harv, arty, aav, heli, drone) se načtou (window.__unitGlb), v bitvě mají glTF model
     (userData.glb), indexovanou geometrii, barvu týmu (geometrie týmů se liší), věž `head` (kromě harv) nebo maják `blink` (harv), nejvýš 8 k
     trojúhelníků na vozidlo (htank výjimka), letecké (heli, drone) mají rotory spin/spin2/spinMore a ty se po krocích simulace otočí, věž tanku se při míření otáčí, každé zničené vozidlo udělá vrak bez chyby;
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
TYPES = ['tank', 'htank', 'scout', 'raider', 'harv', 'arty', 'aav', 'heli', 'drone']
AIR = ('heli', 'drone')   # letecké: rotory (spin; heli i spin2, dron spinMore = 3 další), bez věže, bez vraku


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
        wait_js(pg, "Object.values(window.__unitGlb).length===%d&&Object.values(window.__unitGlb).every(v=>v==='ok')" % len(TYPES), 120)
        r = pg.evaluate("""(types)=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const a=g.spawn('tank',0,hq.x+40,hq.z+40),en=g.spawn('tank',1,hq.x+75,hq.z+50),h=g.spawn('htank',0,hq.x+60,hq.z+40);
          g.cam.x=a.x;g.cam.z=a.z+10;g.cam.dist=70;
          return {glb:!!a.mesh.userData.glb,glbEn:!!en.mesh.userData.glb,glbH:!!h.mesh.userData.glb,head:!!a.mesh.userData.head,id:a.id,idE:en.id,info:window.__ugInfo('tank'),state:window.__unitGlb};}""", TYPES)
        print('glTF tank:', {k: r[k] for k in ('glb', 'glbEn', 'glbH', 'head', 'state')})
        ok &= r['glb'] and r['glbEn'] and r['glbH'] and r['head'] and all(v == 'ok' for v in r['state'].values())
        # míření: nepřítel v dostřelu, věž se musí otočit od výchozího natočení
        pg.evaluate("""([i,j])=>{const g=window.__game,a=g.ents.find(e=>e.id===i),e=g.ents.find(x=>x.id===j);a.face=0;a.mesh.rotation.y=0;e.hp=e.maxhp=1e9;for(let k=0;k<15;k++){e.x=a.x+50;e.z=a.z+30;a.target=e;g.step(0.1,1);}}   // cíl pevně na azimutu ~1,03 rad (AI by ho jinak posouvala)""", [r['id'], r['idE']])
        hr = pg.evaluate("([i])=>{const a=window.__game.ents.find(e=>e.id===i);return Math.abs(a.mesh.userData.head.rotation.y)}", [r['id']])
        print('natočení věže při míření (rad):', round(hr, 3))
        ok &= hr > 0.05
        pg.wait_for_timeout(1200)
        pg.screenshot(path=os.path.join(OUT, 'model_tank.png'))
        per = pg.evaluate("""(types)=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const per={};types.forEach((t,i)=>{const u0=g.spawn(t,0,hq.x+20+i*9,hq.z+90),u1=g.spawn(t,1,hq.x+20+i*9,hq.z+105);
            const ms=[];u0.mesh.traverse(o=>{if(o.isMesh)ms.push(o)});
            per[t]={glb:!!u0.mesh.userData.glb&&!!u1.mesh.userData.glb,head:!!u0.mesh.userData.head,blink:!!u0.mesh.userData.blink,spin:!!u0.mesh.userData.spin,spin2:!!u0.mesh.userData.spin2,more:(u0.mesh.userData.spinMore||[]).length,indexed:ms.every(o=>!!o.geometry.index),
              team:(function(){let s0=0,s1=0;u0.mesh.traverse(o=>{if(o.isMesh&&o.geometry.attributes.color)s0+=o.geometry.attributes.color.array.reduce((x,y)=>x+y,0)});u1.mesh.traverse(o=>{if(o.isMesh&&o.geometry.attributes.color)s1+=o.geometry.attributes.color.array.reduce((x,y)=>x+y,0)});return Math.abs(s0-s1)>1e-3;})(),
              tris:window.__ugInfo(t).tris,wreck:null,id:u0.id,id1:u1.id};});
          return per;}""", TYPES)
        r['per'] = per
        for t, d in r['per'].items():
            exp_head = t != 'harv' and t not in AIR
            good = d['glb'] and d['indexed'] and d['team'] and d['head'] == exp_head and d['blink'] == (t == 'harv') and (d['tris'] <= 8000 or t == 'htank')
            if t in AIR:   # rotory: heli spin + spin2, dron spin + 3 další; ostatní typy žádný spin
                good = good and d['spin'] and d['spin2'] == (t == 'heli') and d['more'] == (3 if t == 'drone' else 0)
            else:
                good = good and not d['spin']
            print('  %-7s glb=%s indexed=%s tým=%s head=%s blink=%s spin=%s/%s/%d tris=%d %s' % (t, d['glb'], d['indexed'], d['team'], d['head'], d['blink'], d['spin'], d['spin2'], d['more'], d['tris'], 'OK' if good else 'SELHALO'))
            ok &= good
        # rotory se točí: po několika krocích simulace se úhel změní (spin heli, spin2 heli, všechny 4 rotory dronu)
        sp = pg.evaluate("""([ids])=>{const g=window.__game,res={};ids.forEach(([t,i])=>{const a=g.ents.find(e=>e.id===i),u=a.mesh.userData;
            const rs=[u.spin].concat(u.spin2?[u.spin2]:[],u.spinMore||[]),b=rs.map(o=>o.rotation.x+o.rotation.y);res[t]={b:b,rs:rs};});
          g.step(0.1,10);
          Object.keys(res).forEach(t=>{res[t]=res[t].rs.map((o,k)=>Math.abs(o.rotation.x+o.rotation.y-res[t].b[k])>.5);});return res;}""", [[[t, r['per'][t]['id']] for t in AIR]])
        print('rotory se točí:', sp)
        ok &= all(all(v) and len(v) > 0 for v in sp.values())
        # vraky: každé vozidlo zničit (makeWreck volá buildModel + traverse), bez chyby
        wr = pg.evaluate("""([ids])=>{const g=window.__game;const res=[];ids.forEach(i=>{const a=g.ents.find(e=>e.id===i);if(!a){res.push(false);return;}g.damage(a,1e6,null);});g.step(0.1,5);
          ids.forEach(i=>{const a=g.ents.find(e=>e.id===i);res.push(!a||a.dead)});return res;}""", [[r['id']] + [d['id'] for d in r['per'].values()] + [d['id1'] for d in r['per'].values()]])
        print('vraky glTF vozidel, zničeno:', all(wr), len(wr)); ok &= all(wr)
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
