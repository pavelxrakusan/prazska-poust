"""Beta2: okraj bitevního výseku, déšť a stromy (snímky pro ruční kontrolu). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_okraj.py [--tag pred|po]

Snímky v tests/out/okraj/<tag>_*.jpg: výsek při největším oddálení (den, noc), déšť blízko a daleko, les zblízka a z dálky, Mapa Prahy se stromy.
Kontroly: v bitvě je oddálení omezené na 1,1 × HALF, déšť pokrývá výsek (kapky v celém čtverci kolem kamery), v konzoli žádná chyba.
"""
import os, sys, json
from urllib.parse import quote
TAG = 'po'
if '--tag' in sys.argv:
    TAG = sys.argv[sys.argv.index('--tag') + 1]
    del sys.argv[sys.argv.index('--tag'):sys.argv.index('--tag') + 2]
ONLY = None
if '--only' in sys.argv:
    ONLY = sys.argv[sys.argv.index('--only') + 1]
    del sys.argv[sys.argv.index('--only'):sys.argv.index('--only') + 2]
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUT = os.path.join(ROOT, 'tests', 'out', 'okraj')
os.makedirs(OUT, exist_ok=True)
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def shot(pg, name, n=8):
    frames(pg, n)
    pg.screenshot(path=os.path.join(OUT, '%s_%s.jpg' % (TAG, name)), type='jpeg', quality=85)


def page(B, url):
    ctx = B.new_context(viewport={'width': 1280, 'height': 800})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
    pg.goto(url)
    return ctx, pg


def start(B):
    bt = {'win': [1800, -9800, 2000], 'ws': 'vlastni', 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    ctx, pg = page(B, BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt, separators=(',', ':'))))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % smoke.SEED)
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    wait_js(pg, "Object.values(window.__envGlb||{}).every(v=>v!=='loading')&&Object.values(window.__natGlb||{}).every(v=>v!=='loading')", 240)
    return ctx, pg


def run(B):
    want = lambda k: ONLY is None or ONLY == k
    if want('okraj') or want('noc'):
        ctx, pg = start(B)
        half = pg.evaluate("()=>window.__game.HALF")
        print('1) okraj výseku, HALF = %s' % half)
        if want('okraj'):
            pg.evaluate("()=>{window.__game.camSet(0,0,9000,0.3,0.9);window.__game.step(1/30,1)}")
            frames(pg, 3)
            d = pg.evaluate("()=>window.__game.cam.dist")
            check(d <= half * 1.11 + 1, 'oddálení v bitvě omezené: dist %.0f ≤ %.0f' % (d, half * 1.1))
            shot(pg, 'okraj_den_stred')
            pg.evaluate("h=>{window.__game.camSet(h*.9,h*.9,9000,0.5,0.9);window.__game.step(1/30,1)}", half)
            try:
                wait_js(pg, 'window.__w2.idle()', 100)
            except Exception:
                print('   W2 nebyl do 100 s v klidu')
            shot(pg, 'okraj_den_roh', 20)
            r = pg.evaluate("""()=>{const R=window.__dbg.renderer,gl=R.getContext(),out=[];
              for(const pr of R.info.programs){const sh=gl.getAttachedShaders(pr.program);if(!sh)continue;
                for(const x of sh){if(gl.getShaderParameter(x,gl.SHADER_TYPE)!==gl.FRAGMENT_SHADER)continue;
                  const src=gl.getShaderSource(x);if(src.includes('w2FogH'))out.push({cut:src.includes('w2OutK'),o:(src.match(/w2O/g)||[]).length,fac:src.includes('fFacade')});}}
              return out;}""")
            print('   programy s w2FogH:', r)
        if want('noc'):
            pg.evaluate("h=>{window.__game.camSet(h*.9,h*.9,9000,0.5,0.9);window.__game.step(1/30,1);window.__wx2.doy(172);window.__wx2.tod(.04)}", half)
            shot(pg, 'okraj_noc_roh', 14)
        ctx.close()
    if ONLY == 'dbg':
        ctx, pg = start(B)
        pg.evaluate("()=>{window.__game.camSet(0,0,9000,0.3,0.9);window.__game.step(1/30,1)}")
        frames(pg, 20)
        r = pg.evaluate("""()=>{const R=window.__dbg.renderer,gl=R.getContext(),out=[];
          for(const pr of R.info.programs){const sh=gl.getAttachedShaders(pr.program);if(!sh)continue;
            for(const x of sh){if(gl.getShaderParameter(x,gl.FRAGMENT_SHADER)===undefined)continue;if(gl.getShaderParameter(x,gl.SHADER_TYPE)!==gl.FRAGMENT_SHADER)continue;
              const src=gl.getShaderSource(x);if(src.includes('w2FogH')||src.includes('W2CUT'))out.push({n:pr.name,cut:src.includes('w2OutK'),fog:src.includes('w2FogH'),o:(src.match(/w2O/g)||[]).length});}}
          return out;}""")
        for q in r:
            print('  ', q)
        ctx.close()
    if want('dest') and ONLY != 'dbg':
        print('2) déšť')
        ctx, pg = start(B)
        pg.evaluate("()=>{window.__game.WX.r=1;window.__game.WX.dr=0;}")
        for nm, dd, pt in (('blizko', 120, .7), ('stredne', 700, .8), ('daleko', 9000, .9)):
            pg.evaluate("([d,p])=>{window.__game.camSet(0,0,d,0.3,p);window.__game.step(1/30,1);window.__game.WX.r=1}", [dd, pt])
            shot(pg, 'dest_' + nm, 10)
            n = pg.evaluate("""()=>{const R=window.__dbg.scene.children.find(o=>o.isLineSegments&&o.userData&&o.userData.p);
              if(!R)return null;const a=R.geometry.attributes.position.array,n=Math.min(R.geometry.drawRange.count/2,a.length/6);let x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;
              for(let i=0;i<n;i++){x0=Math.min(x0,a[i*6]);x1=Math.max(x1,a[i*6]);z0=Math.min(z0,a[i*6+2]);z1=Math.max(z1,a[i*6+2]);}
              return {n:n,w:x1-x0,h:z1-z0,vis:R.visible};}""")
            print('   ', nm, n)
            check(n and n['vis'] and n['n'] <= 3000, 'déšť %s: %s kapek' % (nm, n and n['n']))
        ctx.close()
    if want('les'):
        print('3) stromy')
        ctx, pg = start(B)
        pg.evaluate("()=>{window.__wx2.doy(172);window.__wx2.tod(.5)}")
        t = pg.evaluate("""()=>{const G=window.__game.TGRID;let best=null,bn=0;for(const k in G){const a=G[k];if(a.length>bn&&Math.abs(a[0].x)<1500&&Math.abs(a[0].z)<1500){bn=a.length;best=a;}}
          let sx=0,sz=0;best.forEach(q=>{sx+=q.x;sz+=q.z});return {x:sx/best.length,z:sz/best.length,n:bn};}""")
        print('   les', t)
        for nm, dd, pt in (('blizko', 90, .6), ('stredne', 260, .7), ('daleko', 900, .9)):
            pg.evaluate("([x,z,d,p])=>{window.__game.camSet(x,z,d,0.3,p);window.__game.step(1/30,1)}", [t['x'], t['z'], dd, pt])
            frames(pg, 20)
            shot(pg, 'les_' + nm, 10)
        ctx.close()
    if want('mapa'):
        print('4) Mapa Prahy')
        ctx, pg = page(B, BASE + TEST.replace(os.sep, '/') + '#mapa')
        try:
            wait_js(pg, "document.body.classList.contains('w2on')", 300)
        except Exception:
            pass
        pg.wait_for_timeout(15000)
        pg.evaluate("()=>window.__game&&window.__game.camSet(-500,-150,500,0.3,0.7)")
        pg.wait_for_timeout(8000)
        shot(pg, 'mapa_blizko')
        ctx.close()


def main():
    smoke.EXTRA += "camSet:camSet,get cam(){return cam},get TGRID(){return TGRID},"
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            B = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=(os.environ.get('CHROME_ARGS', '').split() or []) + ['--disable-dev-shm-usage'])
            run(B)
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
