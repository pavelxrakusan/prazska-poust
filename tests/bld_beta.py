"""Beta: propracovanější budovy (fáze 9, úkol 3): střešní prvky (hala, panelák, občanská, komíny domů) a detail fasády. Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/bld_beta.py

Kontroly:
  1. high: window.__roofStats.props má pro hala/panelak/obcan/dum počty > 0; prvky jsou ve sloučené geometrii budov (žádný další mesh),
  2. low: všechny počty 0,
  3. počet vrcholů BMESH: low s prvky = low bez prvků (window.__noRoofProps), high s prvky > high bez nich (zachytí únik prvků do low),
  4. zřícení budovy s prvky (osmDamage + kroky): všechny vrcholy v0..v1 skončí na base-6 (nic nevisí ve vzduchu),
  5. dbgRay namířený na střešní prvek vrátí správnou budovu,
  6. chyby v konzoli (kompilace shaderu apod.) test shodí,
  7. snímky zblízka ve dne a v noci: tests/out/hra/bld_<typ>_<den|noc>.png.
"""
import os, sys, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
import models_beta as mb
import env_beta as eb
from smoke import BASE, OUT, serve, wait_js
from playwright.sync_api import sync_playwright

errs = mb.errs
PICK = """(t)=>{const B=window.__dbg.BINFO,g=window.__game;let best=null;
  B.forEach(b=>{if(!b.osm||b.typ!==t.typ||b.dead||b.area<t.min||b.area>t.max)return;
    if(!best||Math.hypot(b.x,b.z)<Math.hypot(best.x,best.z))best=b;});
  return best&&{i:B.indexOf(best),x:best.x,z:best.z,top:best.top,area:best.area,h:best.h};}"""
NVERT = "()=>window.__dbg.dbgRay(0,0)[4]"
# nejvyšší trojúhelník budovy (střešní prvek) a jeho střed v obrazovkových souřadnicích aktuální kamery
TOPTRI = """(bi)=>{const b=window.__dbg.BINFO[bi],pa=window.__game.bpos,cam=window.__dbg.camera;let best=-1,by=-1e9,c=null;
  for(let t=b.v0/3;t<b.v1/3;t++){let y=0,x=0,z=0;for(let k=0;k<3;k++){const v=(t*3+k)*3;x+=pa[v];y+=pa[v+1];z+=pa[v+2];}x/=3;y/=3;z/=3;if(y>by){by=y;best=t;c=[x,y,z];}}
  cam.updateMatrixWorld();const e=cam.matrixWorldInverse.elements,P=cam.projectionMatrix.elements;
  const vx=e[0]*c[0]+e[4]*c[1]+e[8]*c[2]+e[12],vy=e[1]*c[0]+e[5]*c[1]+e[9]*c[2]+e[13],vz=e[2]*c[0]+e[6]*c[1]+e[10]*c[2]+e[14];
  const cx=P[0]*vx+P[4]*vy+P[8]*vz+P[12],cy=P[1]*vx+P[5]*vy+P[9]*vz+P[13],cw=P[3]*vx+P[7]*vy+P[11]*vz+P[15];
  return {y:by,top:b.top,tri:best,sx:(cx/cw*.5+.5)*innerWidth,sy:(-cy/cw*.5+.5)*innerHeight,w:cw};}"""
SPOTS = [('hala', {'typ': 2, 'min': 600, 'max': 4000}), ('panelak', {'typ': 1, 'min': 300, 'max': 2500}),
         ('dum', {'typ': 0, 'min': 60, 'max': 250}), ('obcan', {'typ': 4, 'min': 300, 'max': 3000})]


def run():
    ok = True
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})
        pg = eb.page(ctx, serve, 'high')
        mb.start_battle_fast(pg)
        st = pg.evaluate("()=>({props:window.__roofStats.props,roof:window.__roofStats,fac:window.__facStats})")
        print('high:', json.dumps(st))
        ok &= all(st['props'][k] > 0 for k in ('hala', 'panelak', 'obcan', 'dum'))
        for name, q in SPOTS:
            sp = pg.evaluate(PICK, q)
            print(name, sp)
            if not sp:
                ok = False
                continue
            for tn, tm in (('den', 300), ('noc', 975)):
                pg.evaluate("([x,z,t])=>{const g=window.__game;g.time=t;g.setFog(1);g.cam.x=x;g.cam.z=z;g.cam.dist=75;g.cam.yaw=0.7;}", [sp['x'], sp['z'], tm])
                pg.evaluate("()=>{window.__game.paused=false;document.querySelectorAll('body > *:not(canvas)').forEach(e=>{e.dataset.d=e.style.display;e.style.display='none'})}")
                pg.wait_for_timeout(1200)
                pg.evaluate("()=>{window.__game.paused=true}")
                pg.wait_for_timeout(500)
                pg.screenshot(path=os.path.join(OUT, 'bld_%s_%s.png' % (name, tn)))
                pg.evaluate("()=>document.querySelectorAll('body > *:not(canvas)').forEach(e=>{e.style.display=e.dataset.d||''})")
        ok &= mb.normals_ok(pg, 'budovy')
        nv_high = pg.evaluate(NVERT)
        # dbgRay na střešní prvek haly a zřícení té samé budovy
        sp = pg.evaluate(PICK, SPOTS[0][1])
        pg.evaluate("([x,z])=>{const g=window.__game;g.time=300;g.setFog(1);g.cam.x=x;g.cam.z=z;g.cam.dist=60;g.cam.yaw=0.4;g.paused=false}", [sp['x'], sp['z']])
        pg.wait_for_timeout(1500)
        pg.evaluate("()=>{window.__game.paused=true}")
        pg.wait_for_timeout(600)
        tt = pg.evaluate(TOPTRI, sp['i'])
        print('prvek na střeše:', tt)
        ok &= tt['y'] > tt['top'] + 1 and tt['w'] > 0
        ray = pg.evaluate("([x,y])=>window.__dbg.dbgRay(x,y)", [tt['sx'], tt['sy']])
        print('dbgRay:', ray, 'čekáno budova', sp['i'])
        ok &= ray[0] > 0 and ray[2] == sp['i']
        pg.evaluate("(i)=>{const b=window.__dbg.BINFO[i];window.__game.paused=false;window.__dbg.osmDamage(b,1e7);}", sp['i'])
        # zřícení se posouvá ve snímku (updateCollapse); místo čekání na pomalé snímky ho posuneme přímo (stejná funkce, 60 × 1/30 s);
        # čekání na podmínku níž zůstává jako záloha
        pg.evaluate("()=>{const g=window.__game;for(let k=0;k<60&&!window.__dbg.BINFO[%d].rubble;k++)g.updateCollapse(1/30);}" % sp['i'])
        # zřícení trvá 1,8 s herního času = 54 ticků; reálná smyčka v SwiftShaderu dá ~3 ticky na snímek a snímek trvá 4 s samostatně, 10–20 s při all.py -j 3
        wait_js(pg, "!!window.__dbg.BINFO[%d].rubble" % sp['i'], 360)
        col = pg.evaluate("""(i)=>{const b=window.__dbg.BINFO[i],pa=window.__game.bpos;let n=0,bad=0;
          for(let v=b.v0;v<b.v1;v++){n++;if(Math.abs(pa[v*3+1]-(b.base-6))>1e-3)bad++;}return {n:n,bad:bad,dead:b.dead};}""", sp['i'])
        print('zřícení:', col)
        ok &= col['n'] > 0 and col['bad'] == 0 and col['dead']
        pg.close()
        # stejný počet vrcholů s prvky a bez nich: low (prvky se nesmí dostat do low), high bez prvků musí mít méně
        nv = {}
        for q, flag in (('low', False), ('low', True), ('high', True)):
            pg = eb.page(ctx, serve, q)
            if flag:
                pg.add_init_script("window.__noRoofProps=1")
            # počet vrcholů BMESH vzniká už při načtení mapy (init), bitva není potřeba (ověřeno: stejné číslo před startem bitvy i po něm)
            pg.goto(BASE + mb.TEST.replace(os.sep, '/'))
            wait_js(pg, "document.getElementById('go').disabled===false&&window.__game&&window.__dbg.BINFO", 180)
            nv[(q, flag)] = pg.evaluate(NVERT)
            if q == 'low' and not flag:
                st = pg.evaluate("()=>window.__roofStats.props")
                print('low:', st)
                ok &= all(v == 0 for v in st.values())
            pg.close()
        print('vrcholy BMESH:', nv, 'high s prvky:', nv_high)
        ok &= nv[('low', False)] == nv[('low', True)]
        ok &= nv_high > nv[('high', True)] and nv_high - nv[('high', True)] > 5000
        b.close()
    print('chyby:', errs[:5])
    ok &= not errs
    print('BUDOVY: OK' if ok else 'BUDOVY: SELHALO')
    return ok


if __name__ == '__main__':
    smoke.build_test_copy()
    tp = os.path.join(smoke.ROOT, mb.TEST)
    h = open(tp, encoding='utf-8').read()
    i = h.rindex('window.__game={')
    open(tp, 'w', encoding='utf-8').write(h[:i] + 'window.__game={updateCollapse:updateCollapse,get bpos(){return BMESH.geometry.attributes.position.array;},set time(v){time=v;},setFog:function(v){FOGOFF.value=v;},' + h[i + len('window.__game={'):])
    res = False
    try:
        res = run()
    finally:
        t = os.path.join(smoke.ROOT, mb.TEST)
        if os.path.exists(t):
            os.remove(t)
    sys.exit(0 if res else 1)
