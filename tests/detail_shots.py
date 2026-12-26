#!/usr/bin/env python3
"""3D detaily fasád (v13.7): snímky z ~150, ~500 a ~1000 m na sídliště a na činžáky (den, jedna noc), A/B s window.__noBldDet,
statistiky window.__bldDet, zmizení detailů zničené budovy a draw cally/trojúhelníky s detaily a bez (výchozí kamera bitvy, minimum z 9 snímků).
Snímky: tests/out/detaily/<q>_<scéna>_<vzdálenost>_<on|off>.jpg
    python tests/detail_shots.py [--q high|mid]"""
import os, sys, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, TEST, OUT, serve, wait_js, GL_COUNTER_JS, FRAME_SAMPLES_JS
from playwright.sync_api import sync_playwright

PO = os.path.join(os.path.dirname(OUT), 'detaily')
os.makedirs(PO, exist_ok=True)
Q = sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'high'
errs = []


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def start(ctx):
    pg = ctx.new_page()
    pg.set_default_timeout(240000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script(GL_COUNTER_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % Q)
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 240)
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    wait_js(pg, "Object.values(window.__envGlb||{}).every(v=>v!=='loading')&&Object.values(window.__natGlb||{}).every(v=>v!=='loading')&&window.__unitGlb&&Object.values(window.__unitGlb).every(v=>v!=='loading')", 240)
    pg.evaluate("()=>{window.__game.paused=true;const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}")
    return pg


def det(pg):
    return pg.evaluate("()=>{const d=window.__bldDet();d.refresh();const e=window.__bldDet();delete e.refresh;delete e.of;return e;}")


def perf(pg):
    fs = pg.evaluate(FRAME_SAMPLES_JS)
    best = min(fs['samples'], key=lambda x: (x['calls'], x['tris']))
    return {'calls': best['calls'], 'tris': best['tris']}


def cam(pg, c, d, pitch, yaw):
    pg.evaluate("a=>{const g=window.__game;g.cam.yaw=a[0];g.cam.x=a[1];g.cam.z=a[2];g.cam.dist=a[3];g.cam.pitch=g.cam.pt=a[4];g.cam.pa=false;g.cam.top=false;g.step(0.05,2);}",
                [yaw, c['x'], c['z'], d, pitch * 3.14159265 / 180])
    frames(pg, 4)
    pg.evaluate("()=>window.__bldDet().refresh()")
    frames(pg, 6)


def shot(pg, name):
    open(os.path.join(PO, name + '.jpg'), 'wb').write(pg.screenshot(type='jpeg', quality=90))


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1280, 'height': 720})
        pg = start(ctx)
        d0 = det(pg)
        print('__bldDet (výchozí kamera):', json.dumps(d0))
        if Q != 'low':
            ok &= d0['on'] and d0['mods'] > 0
        # výkon na výchozí kameře bitvy: s detaily a bez (stejný postup jako smoke: minimum z 9 snímků)
        if '--perf' in sys.argv:   # jako smoke: 120 s simulace před měřením
            pg.evaluate("()=>window.__game.step(0.1,1200)")
        frames(pg, 20)
        pg.evaluate("()=>{window.__noBldDet=1;window.__bldDet().refresh();}")
        frames(pg, 4)
        p_off = perf(pg)
        pg.evaluate("()=>{window.__noBldDet=0;window.__bldDet().refresh();}")
        frames(pg, 4)
        p_on = perf(pg)
        print('výkon s detaily:', json.dumps(p_on), 'bez:', json.dumps(p_off),
              'rozdíl: calls %+d, tris %+d' % (p_on['calls'] - p_off['calls'], p_on['tris'] - p_off['tris']))
        print('__bldDet po měření:', json.dumps(det(pg)))
        if '--perf' in sys.argv:
            pg.close(); b.close(); print('chyby:', errs); sys.exit(0 if not errs else 1)
        pick = pg.evaluate("""()=>{
          const hq=window.__game.ents.find(e=>e.team===0&&e.type==='hq'),R=window.MAP2.B.rec,out={};
          const near=b=>Math.hypot(b.x-hq.x,b.z-hq.z);
          const ok=b=>b.osm&&!b.dead&&b.ru!==undefined&&!(b.lm!==undefined&&b.lm!==null&&b.lm>=0)&&near(b)<2600;
          let pan=null,cin=null,civ=null;
          window.BINFO.forEach((b,i)=>{if(!ok(b))return;const kon=R.konstrukce[b.ru],rok=R.rok[b.ru],pod=R.podlazi[b.ru],vy=R.vyuziti[b.ru];
            if(([4,41,43].includes(kon)||(vy===6&&rok>=1958&&rok<=1994&&pod>=6))&&b.h>=18&&(!pan||near(b)<pan.d))pan={i,x:b.x,z:b.z,r:b.r,d:near(b)};
            if([3,6,7,8,2,11,30].includes(vy)&&rok&&rok<1935&&pod>=3&&(!cin||near(b)<cin.d))cin={i,x:b.x,z:b.z,r:b.r,d:near(b)};
            if(![3,6,7,8,2,11,30,1,12,13,16,4,21,29,28,18,0].includes(vy)&&pod>=3&&(!civ||near(b)<civ.d))civ={i,x:b.x,z:b.z,r:b.r,d:near(b)};});
          if(pan)out.sidliste=pan;if(cin)out.cinzaky=cin;if(civ)out.obcanska=civ;return out;}""")
        print('scény:', pick)
        pg.evaluate("t=>window.__wx2.tod(t)", .42)
        for nm, c in pick.items():
            for dist, pitch in ((60, 18), (150, 28), (500, 26), (1000, 22)):
                if nm == 'obcanska' and dist > 150:
                    continue
                cam(pg, c, dist, pitch, 0.7)
                dd = det(pg)
                print(nm, dist, 'detaily: inst', dd['inst'], 'tris', dd['tris'], 'dlaždice', dd['tiles'])
                if dist <= 500:
                    ok &= dd['tris'] > 0
                shot(pg, '%s_%s_%d_on' % (Q, nm, dist))
                pg.evaluate("()=>{window.__noBldDet=1;window.__bldDet().refresh();}")
                frames(pg, 4)
                shot(pg, '%s_%s_%d_off' % (Q, nm, dist))
                pg.evaluate("()=>{window.__noBldDet=0;window.__bldDet().refresh();}")
                frames(pg, 3)
        # noc: sídliště z 150 m
        if 'sidliste' in pick:
            pg.evaluate("t=>window.__wx2.tod(t)", .93)
            frames(pg, 6)
            cam(pg, pick['sidliste'], 150, 28, 0.7)
            shot(pg, '%s_sidliste_150_noc' % Q)
            pg.evaluate("t=>window.__wx2.tod(t)", .42)
            frames(pg, 4)
        # zničená budova: detaily zmizí hned při začátku zřícení a po zřícení nezůstanou
        tgt = pick.get('sidliste') or pick.get('cinzaky')
        if tgt:
            cam(pg, tgt, 150, 28, 0.7)
            before = pg.evaluate("i=>window.__bldDet().of(i)", tgt['i'])
            pg.evaluate("i=>{const b=window.BINFO[i];window.osmDamage(b,b.maxhp*3);}", tgt['i'])
            after = pg.evaluate("i=>window.__bldDet().of(i)", tgt['i'])
            print('zničená budova', tgt['i'], 'před:', before, 'po:', after)
            has = any(v and v['n'] > 0 for v in before.values())
            gone = all((v is None) or v['zero'] == v['n'] for v in after.values())
            ok &= has and gone
            pg.evaluate("()=>{for(let k=0;k<40;k++)window.updateCollapse(0.1);window.flushBuildings();}")
            pg.evaluate("()=>window.__bldDet().refresh()")
            frames(pg, 6)
            after2 = pg.evaluate("i=>window.__bldDet().of(i)", tgt['i'])
            print('po zřícení a přestavbě LOD:', after2)
            ok &= all((v is None) or v['zero'] == v['n'] for v in after2.values())
            shot(pg, '%s_znicena_150_on' % Q)
        pg.close()
        b.close()
    print('chyby:', errs)
    ok &= not errs
    print('DETAIL_SHOTS:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    run()
