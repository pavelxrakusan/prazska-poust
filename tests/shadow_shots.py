"""Beta: stíny A2 (kaskády SunLight na high, jedna mapa na mid): snímky bitvy zblízka (60 m), středně (400 m), daleko (1200 m) a po otočení kamery,
cena stínového průchodu (draw cally a trojúhelníky), přichycení kaskád na mřížku texelů, změna kvality za běhu. Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T -e CHROME_ARGS=--disable-dev-shm-usage pp-dev python tests/shadow_shots.py [--quick]

Výstup: tests/out/shadow/<q>_<pohled>.jpg. Kontroly:
  1. high = SunLight s 2 kaskádami (SUNK 'csm'), mid = DirectionalLight (SUNK 'dir'), low = stíny vypnuté;
  2. stínový průchod high: draw cally a trojúhelníky se vypíšou (porovnání s mid), kaskády nesmí přesáhnout rozpočet (calls <= 3x mid + 20);
  3. středy kaskád leží na mřížce texelů (nezávisle na poloze a yaw kamery) = stíny neplavou;
  4. za cam.dist 1300 se stíny vypnou, v blízkosti jsou zapnuté;
  5. změna kvality high -> mid za běhu přepne druh slunce, zpět také, bez chyb v konzoli;
  6. stíny opravdu tmaví: snímek se stíny je tmavší než bez nich (cam.dist 60, 400).
"""
import os, sys, io
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js
from playwright.sync_api import sync_playwright
from PIL import Image, ImageStat

PO = os.path.join(os.path.dirname(OUT), 'shadow')
os.makedirs(PO, exist_ok=True)
QUICK = '--quick' in sys.argv
errs = []
ok = True

HOOK = """()=>{if(window.__shd)return;window.__shd={calls:0,tris:0,n:0};const r=window.renderer.shadowMap,f=r.render.bind(r);
r.render=function(l,s,c){const i=window.renderer.info.render,c0=i.calls,t0=i.triangles;const o=f(l,s,c);const dc=i.calls-c0,dt=i.triangles-t0;if(dc>0||window.__shd.reset){window.__shd.calls=dc;window.__shd.tris=dt;window.__shd.reset=false;}window.__shd.n++;return o;};}"""


def check(cond, msg):
    global ok
    print(('  OK      ' if cond else '  SELHALO ') + msg)
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def battle(ctx, q):
    pg = ctx.new_page()
    pg.set_default_timeout(240000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % q)
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 240)
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.evaluate("()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}")
    pg.evaluate(HOOK)
    return pg


def setcam(pg, hq, d, pitch_deg, yaw=0.5, dx=22, dz=6):
    pg.evaluate("a=>{const g=window.__game;g.cam.yaw=a[0];g.cam.x=a[1];g.cam.z=a[2];g.cam.dist=a[3];g.cam.pitch=a[4];g.cam.pa=false;g.step(0.05,2);}",
                [yaw, hq[0] + dx, hq[1] + dz, d, pitch_deg * 3.14159265 / 180])
    frames(pg, 4)


def grab(pg, name):
    b = pg.screenshot(type='jpeg', quality=88)
    open(os.path.join(PO, name), 'wb').write(b)
    return Image.open(io.BytesIO(b)).convert('L')


def lum(im):
    return ImageStat.Stat(im).mean[0]


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 960, 'height': 600})
        cost = {}
        for q in (['high'] if QUICK else ['high', 'mid']):
            print(q)
            pg = battle(ctx, q)
            kind = pg.evaluate("()=>window.SUNK")
            check(kind == ('csm' if q == 'high' else 'dir'), '%s: druh slunce %s' % (q, kind))
            if q == 'high':
                check(pg.evaluate("()=>window.sun.isSunLight===true&&window.sun.shadow.getViewportCount()===2"), 'high: SunLight se 2 kaskádami')
            hq = pg.evaluate("()=>{const h=window.__game.ents.find(e=>e.team===0&&e.type==='hq');return [h.x,h.z]}")
            pg.evaluate("t=>window.__wx2.tod(t)", .5)
            views = [('blizko', 60, 28), ('stred', 400, 40), ('daleko', 1200, 55)]
            for nm, d, pt in views:
                setcam(pg, hq, d, pt)
                a = grab(pg, '%s_%s.jpg' % (q, nm))
                s = pg.evaluate("()=>({...window.__shd,on:window.sun.castShadow})")
                cost[(q, nm)] = s
                print('  %s: stínový průchod %d draw callů, %.2f M trojúhelníků (castShadow %s)' % (nm, s['calls'], s['tris'] / 1e6, s['on']))
                check(s['on'], '%s %s: stíny zapnuté' % (q, nm))
                if q == 'high':
                    px = pg.evaluate("()=>window.CSMT.map(P=>P?P.im.map(m=>m.userData.n):null)")
                    print('  proxy stromů v kaskádách (kind -> [c0, c1]):', px)
                    check(any(P and (P[0] + P[1]) > 0 for P in px), 'high %s: proxy stromů mají instance' % nm)
                    check(pg.evaluate("()=>window.TREES.every(T=>!T||T.castShadow===false)"), 'high %s: originální primitivní stromy bez stínu (kreslí proxy)' % nm)
                if nm != 'daleko':
                    pg.evaluate("()=>{window.sun.castShadow=false;window.shadowsOn=false}")
                    frames(pg, 3)
                    bz = grab(pg, '%s_%s_bez.jpg' % (q, nm))
                    pg.evaluate("()=>{window.shadowsOn=true}")
                    frames(pg, 3)
                    check(lum(a) < lum(bz) - 0.3, '%s %s: stíny ztmavují (%.1f proti %.1f bez)' % (q, nm, lum(a), lum(bz)))
            # otočení kamery
            for i, yaw in enumerate((1.4, 2.6, 4.0)):
                setcam(pg, hq, 60, 28, yaw=yaw)
                grab(pg, '%s_otoceni%d.jpg' % (q, i))
            # noc
            pg.evaluate("t=>window.__wx2.tod(t)", .02)
            setcam(pg, hq, 60, 28)
            grab(pg, '%s_noc.jpg' % q)
            pg.evaluate("t=>window.__wx2.tod(t)", .5)
            # vypnutí stínů tlačítkem a daleko
            setcam(pg, hq, 1350, 55)
            check(pg.evaluate("()=>window.sun.castShadow===false"), '%s: za 1300 m stíny vypnuté' % q)
            if q == 'high':
                # přichycení středů kaskád na mřížku texelů
                bad = 0
                import random
                rnd = random.Random(7)
                for k in range(8):
                    setcam(pg, hq, 120 + rnd.random() * 400, 30, yaw=rnd.random() * 6.28, dx=rnd.random() * 300, dz=rnd.random() * 300)
                    r = pg.evaluate("""()=>{const sh=window.sun.shadow,out=[];for(let i=0;i<2;i++){const c=sh._cameras[i],v=sh._viewports[i];
                      const t=(c.right-c.left)/(sh.mapSize.x*v.z);const m=c.matrixWorldInverse.elements;
                      const x=m[12]/t,y=m[13]/t;out.push([Math.abs(x-Math.round(x)),Math.abs(y-Math.round(y)),t]);}return out;}""")
                    for fx, fy, t in r:
                        if fx > 0.02 or fy > 0.02:
                            bad += 1
                print('  odchylky od mřížky texelů (poslední):', r)
                check(bad == 0, 'high: středy kaskád na mřížce texelů (%d porušení z 16)' % bad)
                # změna kvality za běhu
                pg.evaluate("()=>{window.Q='mid'}")
                setcam(pg, hq, 60, 28)
                check(pg.evaluate("()=>window.SUNK==='dir'&&window.scene.children.filter(o=>o.isDirectionalLight).length===1&&window.scene.children.filter(o=>o.isSunLight).length===0"), 'high -> mid za běhu: jedna DirectionalLight, bez SunLight')
                grab(pg, 'high_na_mid.jpg')
                # cena kaskád proti jedné mapě na téže scéně (stejná stránka, jen přepnuté Q)
                for nm, d, pt in views:
                    pg.evaluate("()=>{window.Q='mid'}")
                    setcam(pg, hq, d, pt)
                    pg.evaluate("()=>{window.__shd.reset=true}")
                    frames(pg, 3)
                    m1 = pg.evaluate("()=>({...window.__shd})")
                    pg.evaluate("()=>{window.Q='high'}")
                    setcam(pg, hq, d, pt)
                    pg.evaluate("()=>{window.__shd.reset=true}")
                    frames(pg, 3)
                    h1 = pg.evaluate("()=>({...window.__shd})")
                    print('  stejná scéna %s: kaskády %d calls / %.2f M, jedna mapa %d calls / %.2f M' % (nm, h1['calls'], h1['tris'] / 1e6, m1['calls'], m1['tris'] / 1e6))
                    check(h1['calls'] <= m1['calls'] + 26, 'high %s: kaskády přidají nejvýš 26 draw callů proti jedné mapě (+%d)' % (nm, h1['calls'] - m1['calls']))
                    check(h1['tris'] <= m1['tris'] * 1.1 + 1e5, 'high %s: kaskády nepřidají trojúhelníky (%.2f M proti %.2f M)' % (nm, h1['tris'] / 1e6, m1['tris'] / 1e6))
                pg.evaluate("()=>{window.Q='high'}")
                setcam(pg, hq, 60, 28)
                check(pg.evaluate("()=>window.SUNK==='csm'&&window.scene.children.filter(o=>o.isSunLight).length===1&&window.scene.children.filter(o=>o.isDirectionalLight&&o!==window.sun).length===0"), 'mid -> high za běhu: SunLight zpět')
            pg.close()
        if ('high', 'blizko') in cost and ('mid', 'blizko') in cost:
            for nm in ('blizko', 'stred', 'daleko'):
                h, m = cost[('high', nm)], cost[('mid', nm)]
                print('  cena %s: high %d calls / %.2f M, mid %d calls / %.2f M' % (nm, h['calls'], h['tris'] / 1e6, m['calls'], m['tris'] / 1e6))
                check(h['calls'] <= 3 * m['calls'] + 20, 'high %s: stínový průchod v rozpočtu draw callů' % nm)
        # low: bez stínů
        pg = battle(ctx, 'low')
        check(pg.evaluate("()=>window.shadowsOn===false"), 'low: stíny vypnuté')
        pg.close()
        b.close()
    check(not errs, 'v konzoli žádná chyba %s' % errs[:3])
    print('CELKEM: ' + ('OK' if ok else 'SELHALO'))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        try:
            os.remove(os.path.join(ROOT, TEST))
        except OSError:
            pass
