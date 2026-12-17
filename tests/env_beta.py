"""Beta: prostředí z glTF (fáze 9, úkol 2): stromy Quaternius, keře, tráva, kameny a skály. Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/env_beta.py

Kontroly:
  1. high: všech 7 modelů z window.__envGlb 'ok', stromy z nových modelů (LOD), keře/tráva/drobné kameny/velké skály kolem kamery, žádné NaN v normálách a maticích,
     stejné místo dá dvakrát stejné počty (deterministické rozmístění), nic na vodě/cestě/budově (kontrola přes navigační příznaky), snímky env_*.png;
  2. low: načtou se jen velké skály (ostatní 'skip'), keře a tráva se nekreslí;
  3. fallback: soubory vrací 404, hra běží dál, žádné console.error, žádné env meshe.
Snímky: tests/out/hra/env_*.png.
"""
import os, sys, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
import models_beta as mb
from smoke import BASE, OUT, serve, wait_js
from playwright.sync_api import sync_playwright

errs = mb.errs


def page(ctx, route, q):
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % q)
    pg.route(BASE + '**', route)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', mb.on_console)
    return pg


def shot(pg, name, x, z, dist, yaw=0.0):
    pg.evaluate("""([x,z,d,y])=>{const g=window.__game;g.time=300;g.setFog(1);g.cam.x=x;g.cam.z=z;g.cam.dist=d;g.cam.yaw=y;}""", [x, z, dist, yaw])
    pg.wait_for_timeout(900)   # snímek s novou kamerou (jehlan se bere z její matice)
    pg.evaluate("()=>{window.__treeLod().refresh(true);window.__env().refresh(true);}")
    pg.wait_for_timeout(1500)
    pg.screenshot(path=os.path.join(OUT, name))
    return pg.evaluate("()=>({env:window.__env().groups,per:window.__env().per,trees:window.__treeLod().per,total:window.__treeLod().total})")


def perf_probe(ctx):
    """Stejné měření jako smoke (draw cally a trojúhelníky na snímek u základny po 120 s simulace, vysoká kvalita), jen bez zbytku smoke (~1 min místo 15). Informativní; ENV_PERF_STRICT=1 porovná s perf_baseline.json."""
    ok = True
    # výkon: stejné měření jako smoke (draw cally a trojúhelníky na snímek u základny po 120 s simulace, vysoká kvalita) proti tests/perf_baseline.json
    pg = page(ctx, serve, 'high')
    pg.add_init_script(smoke.GL_COUNTER_JS)
    mb.start_battle(pg)
    wait_js(pg, "Object.values(window.__envGlb||{}).every(v=>v!=='loading')&&Object.values(window.__natGlb||{}).every(v=>v!=='loading')&&Object.values(window.__unitGlb||{}).every(v=>v!=='loading')", 180)
    pg.evaluate("()=>{window.__game.step(0.1,1200)}")
    pg.wait_for_timeout(1500)
    fs = pg.evaluate(smoke.FRAME_SAMPLES_JS)
    best = min(fs['samples'], key=lambda x: (x['calls'], x['tris']))
    perf = {'calls': best['calls'], 'tris': best['tris'], 'sim_ms': 0, 'ents': fs['ents'], 'seed': smoke.SEED}
    print('výkon (rychlé měření):', json.dumps(perf), 'env:', pg.evaluate("()=>({g:window.__env&&window.__env().groups,t:window.__treeLod().total})"))
    pg.screenshot(path=os.path.join(OUT, 'env_base.png'))
    if os.environ.get('ENV_PERF_STRICT'):
        ok &= smoke.perf_check(smoke.PAGE, perf)
    pg.close()

    return ok


def run():
    ok = True
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})
        if '--perf-only' in sys.argv:
            r = perf_probe(ctx)
            b.close()
            return r
        pg = page(ctx, serve, 'high')
        mb.start_battle(pg)
        wait_js(pg, "Object.values(window.__envGlb).length===7&&Object.values(window.__envGlb).every(v=>v==='ok')", 180)
        wait_js(pg, "Object.values(window.__natGlb).every(v=>v!=='loading')", 60)
        spots = pg.evaluate("()=>{const f=window.__env().find;return {forest:f('forest'),edge:f('edge'),slope:f('slope'),edge2:f('edge',3),slope2:f('slope',3)}}")
        print('místa:', spots)
        for k in ('forest', 'edge', 'slope'):
            ok &= bool(spots[k])
        r = pg.evaluate("()=>({nat:window.__natGlb,env:window.__env()})")
        print('natGlb:', r['nat'], 'meshes env:', r['env']['meshes'])
        ok &= all(v == 'skip' for v in r['nat'].values()) and r['env']['meshes'] == 3
        res = {}
        for name, key, dist, yaw in [('env_forest_close', 'forest', 60, 0.6), ('env_forest_mid', 'forest', 140, 0.3), ('env_edge_close', 'edge', 65, 0.9), ('env_edge_mid', 'edge', 150, 2.2),
                                     ('env_slope_close', 'slope', 70, 0.4), ('env_slope_far', 'slope', 330, 0.0), ('env_far', 'edge2', 420, 0.0), ('env_slope2', 'slope2', 110, 1.7)]:
            sp = spots[key]
            if not sp:
                continue
            res[name] = shot(pg, name + '.png', sp['x'], sp['z'], dist, yaw)
            print(name, json.dumps(res[name]))
        ok &= res['env_forest_close']['total'] > 0 and sum(res['env_forest_close']['env']) > 0
        ok &= res['env_edge_close']['env'][0] > 0 and res['env_edge_close']['env'][1] > 0
        # deterministické rozmístění: znovu na stejném místě stejné počty
        sp = spots['edge']
        a = pg.evaluate("([x,z])=>{const g=window.__game;g.cam.x=x;g.cam.z=z;window.__env().refresh();return window.__env().groups}", [sp['x'], sp['z']])
        pg.evaluate("()=>{const g=window.__game;g.cam.x=0;g.cam.z=0;window.__env().refresh();}")
        c = pg.evaluate("([x,z])=>{const g=window.__game;g.cam.x=x;g.cam.z=z;window.__env().refresh();return window.__env().groups}", [sp['x'], sp['z']])
        print('opakování:', a, c); ok &= a == c
        # nic na vodě, cestách a budovách: ověření přes výběr instancí (poloha vs. navigační příznaky) na skutečné mřížce hry
        bad = pg.evaluate("""()=>{const g=window.__game,out={checked:0,bad:0};
          window.__env().pos().forEach(([x,z])=>{out.checked++;if(g.navFlags(x,z)&7)out.bad++;});return out;}""")
        print('mimo vodu/cesty/budovy:', bad)
        ok &= bad['checked'] > 500 and bad['bad'] == 0
        ok &= mb.normals_ok(pg, 'prostředí')
        z = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');g.cam.x=hq.x;g.cam.z=hq.z;window.__env().refresh();
          const P=window.__env().pos();let a=1e9,b=1e9;P.forEach(([x,z,k])=>{const d=Math.hypot(x-hq.x,z-hq.z);if(k===1)a=Math.min(a,d);else b=Math.min(b,d);});return {n:P.length,grass:a,other:b};}""")
        print('bezpečná zóna kolem základny:', z); ok &= z['n'] > 50 and z['grass'] >= 20 and z['other'] >= 50
        pg.close()

        ok &= perf_probe(ctx)

        # mid: nižší dosahy a stropy
        pg = page(ctx, serve, 'mid')
        mb.start_battle(pg)
        wait_js(pg, "Object.values(window.__envGlb).length===7&&Object.values(window.__envGlb).every(v=>v==='ok')", 180)
        sp = spots['forest']
        res['mid'] = shot(pg, 'env_mid.png', sp['x'], sp['z'], 90, 0.6)
        cap = pg.evaluate("()=>window.__env().cap")
        print('mid', json.dumps(res['mid']), 'stropy', cap)
        e = res['mid']['env']
        ok &= e[0] > 0 and e[1] > 0 and e[0] <= cap[0] and e[1] <= cap[1] and e[2] <= cap[2] and e[3] <= cap[3] and res['mid']['total'] > 0
        pg.close()

        # prostředí nesmí měnit simulaci: stejné semínko, stateHash po 600 tickách s modely a bez nich (404 jen na assets/models/env/)
        hs = []
        for route in (serve, mb.notfound_env):
            pg = page(ctx, route, 'high')
            pg.add_init_script("window.__simSeed=424242")
            # start a pauza v jednom volání (tick 0, jako měření výkonu ve smoke): mb.start_battle nechá hru 2,5 s běžet reálnými snímky
            # a počet ticků pak závisí na rychlosti snímků (beta2 dočítá okolí výseku), stateHash by se lišil i bez vlivu prostředí
            pg.goto(BASE + mb.TEST.replace(os.sep, '/'))
            wait_js(pg, "document.getElementById('go').disabled===false", 180)
            pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true}")
            wait_js(pg, "window.__game&&window.__game.state==='play'", 180)
            wait_js(pg, "Object.values(window.__envGlb).every(v=>v!=='loading')&&Object.values(window.__unitGlb||{}).every(v=>v!=='loading')&&Object.values(window.__natGlb||{}).every(v=>v!=='loading')", 180)
            hs.append(pg.evaluate("()=>{window.__game.step(0.1,600);return {h:String(window.__game.stateHash()),env:window.__env().meshes,t:window.__game.tickNo}}"))
            pg.close()
        print('stateHash s modely / bez nich:', hs)
        ok &= hs[0]['h'] == hs[1]['h'] and hs[0]['env'] > 0 and hs[1]['env'] == 0

        # low: jen velké skály
        pg = page(ctx, serve, 'low')
        mb.start_battle(pg)
        wait_js(pg, "Object.values(window.__envGlb).every(v=>v!=='loading')", 120)
        pg.wait_for_timeout(1500)
        r = pg.evaluate("()=>({glb:window.__envGlb,e:window.__env()})")
        print('low envGlb:', {k: v for k, v in r['glb'].items() if v != 'skip'}, 'meshes:', r['e']['meshes'])
        ok &= r['glb']['rock_big_a'] == 'ok' and r['glb']['bush_a'] == 'skip' and r['glb']['tree_pine_a'] == 'skip' and r['e']['meshes'] == 1
        sp = spots['slope']
        res['low'] = shot(pg, 'env_low.png', sp['x'], sp['z'], 160, 0.4)
        print('low', json.dumps(res['low']))
        ok &= res['low']['env'][0] == 0 and res['low']['env'][1] == 0 and res['low']['env'][2] == 0 and res['low']['total'] == 0
        pg.close()

        # fallback: 404
        pg = page(ctx, mb.notfound_nat, 'high')
        mb.start_battle(pg)
        wait_js(pg, "Object.values(window.__envGlb).every(v=>v==='fail')", 120)
        pg.wait_for_timeout(1500)
        r = pg.evaluate("()=>({m:window.__env().meshes,ms:window.__env().groups.reduce((a,b)=>a+b,0),tiles:window.__env().tiles,t:window.__treeLod().meshes,tot:window.__treeLod().total})")
        print('fallback 404:', r); ok &= r['m'] == 0 and r['t'] == 0 and r['tiles'] == 0 and r['ms'] == 0
        pg.screenshot(path=os.path.join(OUT, 'env_fallback.png'))
        pg.close()
        b.close()
    print('chyby:', errs[:5])
    ok &= not errs
    print('PROSTŘEDÍ: OK' if ok else 'PROSTŘEDÍ: SELHALO')
    return ok


if __name__ == '__main__':
    smoke.build_test_copy()
    tp = os.path.join(smoke.ROOT, mb.TEST)   # ladicí háčky jen v testovací kopii: denní doba a odkrytá mlha války (jinak je mimo základnu tma)
    h = open(tp, encoding='utf-8').read()
    assert 'window.__game={' in h
    i = h.rindex('window.__game={')   # poslední výskyt = háček z smoke.build_test_copy
    open(tp, 'w', encoding='utf-8').write(h[:i] + 'window.__game={stateHash:function(){return stateHash();},set time(v){time=v;},setFog:function(v){FOGOFF.value=v;},' + h[i + len('window.__game={'):])
    res = False
    try:
        res = run()
    finally:
        t = os.path.join(smoke.ROOT, mb.TEST)
        if os.path.exists(t):
            os.remove(t)
    sys.exit(0 if res else 1)
