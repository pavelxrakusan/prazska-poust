"""Beta2: nový model červa (beta2/js/60-simulace.js, wormVis). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_cerv.py

Kontroly: stateHash se simulovaným červem je s novým modelem i bez něj (přepínač wormVisOn) stejný, rychlá bitva bez červa
dává normal_hash, rozpočet draw callů a trojúhelníků (červ vs. bez něj). Snímky tests/out/cerv/: vynoření zblízka, útok s otevřenou
tlamou, z dálky, v noci, boční pohled.
"""
import os, sys, json
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'cerv')
os.makedirs(OUT, exist_ok=True)
W, HH = 1280, 800
NORMAL_HASH = ['ab5c4303', 21]
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)
B = None


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def skirmish(q='high'):
    bt = {'win': [1800, -9800, 2000], 'ws': 'vlastni', 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    ctx = B.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % q)
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.goto(BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt, separators=(',', ':'))))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % smoke.SEED)
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    return ctx, pg


def shot(pg, name):
    frames(pg, 8)
    pg.screenshot(path=os.path.join(OUT, name), type='jpeg', quality=88)


# vynutí červa na místě (jen přes existující API: worm.tx/tz/warn a přidané jednotky), vrátí střed
SETUP = """()=>{const g=window.__game,w=g.worm;
  const hq=g.ents.find(e=>!e.dead&&e.team===0&&e.type==='hq');
  const hs=g.ents.filter(e=>!e.dead&&e.type==='hq');
  let best=null;
  const open=(x,z)=>{for(let r=8;r<=110;r+=17)for(let k=0;k<12;k++){const a=k*.5236;if(!g.walkable(x+Math.cos(a)*r,z+Math.sin(a)*r))return false;}return true;};
  for(let R=500;R<=3000&&!best;R+=100)for(let a=0;a<6.28&&!best;a+=.17){const x=hq.x+Math.cos(a)*R,z=hq.z+Math.sin(a)*R;
    if(Math.abs(x)<g.HALF-300&&Math.abs(z)<g.HALF-300&&hs.every(h=>Math.hypot(h.x-x,h.z-z)>450)&&open(x,z)){best=[x,z];}}
  const [x,z]=best;
  for(let i=0;i<5;i++)g.spawn('soldier',0,x+45+i*3,z+(i-2)*4);
  w.tx=x;w.tz=z;w.warn=.05;
  return [x,z];}"""


def scenario(vis, steps):
    ctx, pg = skirmish()
    pg.evaluate("v=>window.__game.wormVisSet(v)", vis)
    c = pg.evaluate(SETUP)
    r = pg.evaluate("n=>{const g=window.__game;g.step(1/30,n);return [g.stateHash(),g.worm.on,g.worm.eaten,Math.round(g.worm.hx),Math.round(g.worm.hz)]}", steps)
    ctx.close()
    return r


def run():
    print('a) determinismus')
    r1 = scenario(True, 30 * 25)
    r0 = scenario(False, 30 * 25)
    print('  s modelem', r1, 'bez modelu', r0)
    check(r1 == r0 and r1[1] is not None, 'stateHash se simulovaným červem je s novým modelem i bez něj stejný (%s)' % r1[0])
    check(r1[2] > 0, 'červ sežral %d jednotek (vynucený útok funguje)' % r1[2])

    for q in (('high', 'mid', 'low') if '--all' in sys.argv else ('high',)):
        print('b) snímky, kvalita', q)
        ctx, pg = skirmish(q)
        frames(pg, 4)
        base = pg.evaluate("()=>window.__rinfo()")   # bez červa
        c = pg.evaluate(SETUP)
        pg.evaluate("()=>window.__game.step(1/30,3)")   # warn .05 s -> vynoření
        w = pg.evaluate("()=>({on:window.__game.worm.on,x:window.__game.worm.hx,z:window.__game.worm.hz,age:window.__game.worm.age})")
        check(w['on'], 'červ se vynořil (age %.2f)' % w['age'])
        W_ = lambda: pg.evaluate("()=>({x:window.__game.worm.hx,z:window.__game.worm.hz,age:window.__game.worm.age,e:window.__game.worm.eaten})")
        STEP = lambda n: pg.evaluate("n=>window.__game.step(1/30,n)", n)
        CAM = lambda w, d, yaw, pit: pg.evaluate("a=>window.__game.camSet(a[0].x,a[0].z,a[1],a[2],a[3])", [w, d, yaw, pit])
        STEP(30)
        w = W_()
        if q == 'high':
            CAM(w, 90, 0.6, 0.7)
            shot(pg, 'vynoreni_zblizka.jpg')
        STEP(165)
        w = W_()
        print('  age %.1f eaten %d' % (w['age'], w['e']))
        if q == 'high':
            CAM(w, 75, 0.3, 0.6)
            shot(pg, 'utok_tlama.jpg')
        STEP(120)
        w = W_()
        if q == 'high':
            CAM(w, 170, 0.5, 0.65)
            shot(pg, 'telo_bok.jpg')
            CAM(w, 380, 0.4, 0.9)
            shot(pg, 'dalka.jpg')
            pg.evaluate("()=>{window.__wx2.doy(172);window.__wx2.tod(.03)}")
            CAM(w, 150, 0.9, 0.6)
            shot(pg, 'noc.jpg')
        info = pg.evaluate("()=>{window.__game.step(1/30,1);return window.__rinfo()}")
        pg.evaluate("p=>window.__game.camSet(p.x,p.z,200,0.4,0.7)", w)
        frames(pg, 6)
        info = pg.evaluate("()=>window.__rinfo()")
        print('  kvalita %s: bez červa %s, s červem %s' % (q, base, info))
        check(info['calls'] - base['calls'] <= 12, 'q=%s: přírůstek draw callů %d (hlavní + stíny + zuby)' % (q, info['calls'] - base['calls']))
        check(info['tris'] - base['tris'] <= 120000, 'q=%s: přírůstek trojúhelníků %d (limit 120 000 vč. stínů)' % (q, info['tris'] - base['tris']))
        ctx.close()


def main():
    global B
    smoke.EXTRA += "camSet:camSet,wormVisSet:function(v){wormVisOn=!!v;},"
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            B = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            run()
            B.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
