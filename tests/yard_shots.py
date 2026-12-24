"""C5: drobné prvky u budov (kontejnery, popelnice, palety, sudy, lavičky). Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/yard_shots.py

Kontroly: high i mid načtou 5 GLB z assets/models/yard, mají místa a instance; žádné místo na vodě/cestě/budově (statická NAVF0) ani v bezpečné zóně;
low nic nevytvoří; stateHash se vzhledem k hře bez prvků nemění (zajišťuje determinism_beta). Snímky tests/out/hra/yard_*.png (hala, domy, sídliště).
"""
import os, sys, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
import models_beta as mb
from smoke import BASE, OUT, serve, wait_js
from playwright.sync_api import sync_playwright
import env_beta as eb

errs = mb.errs


def shot(pg, name, x, z, dist, yaw=0.0):
    pg.evaluate("""([x,z,d,y])=>{const g=window.__game;g.time=300;g.setFog(1);g.cam.x=x;g.cam.z=z;g.cam.dist=d;g.cam.yaw=y;}""", [x, z, dist, yaw])
    pg.wait_for_timeout(900)
    pg.evaluate("()=>{window.__treeLod().refresh(true);window.__env().refresh(true);window.__yard().refresh();}")
    pg.wait_for_timeout(1500)
    pg.screenshot(path=os.path.join(OUT, name))
    return pg.evaluate("()=>window.__yard().counts")


def run():
    ok = True
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})
        for q in ('high', 'mid', 'low'):
            pg = eb.page(ctx, serve, q)
            mb.start_battle(pg)
            wait_js(pg, "Object.keys(window.__propsGlb).every(k=>window.__propsGlb[k]!=='loading')", 180)
            wait_js(pg, "Object.values(window.__envGlb||{}).every(v=>v!=='loading')", 120)
            pg.wait_for_timeout(1500)
            info = pg.evaluate("()=>{const y=window.__yard();return {glb:y.glb,spots:y.spots}}")
            print(q, info, {k: v for k, v in pg.evaluate("()=>window.__propsGlb").items() if k.startswith('yard')})
            if q == 'low':
                if info['glb'] or info['spots']:
                    errs.append('low: prvky se nemají vytvořit')
                pg.close()
                continue
            if not info['glb'] or info['spots'] < 50:
                errs.append('%s: málo míst (%s)' % (q, info))
            bad = pg.evaluate("""()=>{const L=window.__yard().list();let bad=0,wat=0;
              for(const o of L){const c=navCell(o.x,o.z);if(c<0||(NAVF0[c]&7))bad++;if(Math.abs(o.x)>HALF||Math.abs(o.z)>HALF)bad++;}
              return {n:L.length,bad:bad}}""")
            print(q, 'kontrola navigace', bad)
            if bad['bad']:
                errs.append('%s: %d míst na vodě/cestě/budově' % (q, bad['bad']))
            if q == 'mid':
                pg.close()
                continue
            # kam se podívat: hala s kontejnerem, bytový dům s popelnicí, sídliště (nejvíc míst v 120 m)
            pick = pg.evaluate("""()=>{const L=window.__yard().list(),bs=(k)=>L.filter(o=>o.k===k);
              const dens=(o)=>L.filter(p=>Math.hypot(p.x-o.x,p.z-o.z)<80).length;
              const best=(a)=>a.reduce((m,o)=>(!m||dens(o)>dens(m))?o:m,null);
              const h=best(bs(0)),d=best(bs(1)),s=best(L);return {hala:h&&[h.x,h.z],dum:d&&[d.x,d.z],sid:s&&[s.x,s.z]}}""")
            print(pick)
            for nm, key, dist in (('hala', 'hala', 30), ('kontejnery', 'hala', 12), ('domy', 'dum', 40), ('sidliste', 'sid', 90)):
                if not pick[key]:
                    errs.append('chybí místo ' + key)
                    continue
                print(nm, shot(pg, 'yard_%s.png' % nm, pick[key][0], pick[key][1], dist, 0.6))
            print('barvy kontejnerů', pg.evaluate("()=>window.__yard().colors()"))
            c = pg.evaluate("()=>window.__yard().counts")
            if sum(c) < 5:
                errs.append('high: v okolí nic nevykresleno %s' % c)
            pg.close()
        b.close()
    for e in errs:
        print('CHYBA:', e)
    return not errs


if __name__ == '__main__':
    smoke.build_test_copy()
    tp = os.path.join(smoke.ROOT, mb.TEST)   # háčky: denní doba a odkrytá mlha války
    h = open(tp, encoding='utf-8').read()
    i = h.rindex('window.__game={')
    open(tp, 'w', encoding='utf-8').write(h[:i] + 'window.__game={stateHash:function(){return stateHash();},set time(v){time=v;},setFog:function(v){FOGOFF.value=v;},' + h[i + len('window.__game={'):])
    res = False
    try:
        res = run()
    finally:
        t = os.path.join(smoke.ROOT, mb.TEST)
        if os.path.exists(t):
            os.remove(t)
    print('yard_shots:', 'OK' if res else 'SELHALO')
    sys.exit(0 if res else 1)
