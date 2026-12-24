"""Beta: postprocessing A1 (GTAO + SMAA): snímky téže scény s AO a bez AO (den, noc, blízko i z dálky; bitva i Mapa Prahy W2), průchody composeru podle Q,
přepnutí postu, změna kvality a resize bez úniků textur. Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T -e CHROME_ARGS=--disable-dev-shm-usage pp-dev python tests/post_shots.py [--quick]

Výstup: tests/out/post/<q>_<scéna>_ao|bez.jpg. Kontroly:
  1. průchody podle kvality: high = Render, GTAO, Bloom, Shader (grade), SMAA (MSAA 4); mid = totéž bez MSAA, s AO v polovičním rozlišení; low = bez AO a SMAA;
  2. AO ztmavuje (průměrný jas s AO < bez AO, ale ne o víc než 12 %), snímky z dálky (3500 m) bez AO šumu: rozdíl s/bez AO je malý;
  3. setPost(false) = composer se nevolá (__dbg.post false), zpět zapnuto funguje;
  4. disposePost + initPost a resize 3× nezvýší počet textur ani render targetů v renderer.info.memory;
  5. v konzoli žádná chyba.
"""
import os, sys, io
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += "camSet:typeof camSet==='function'?camSet:null,"
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js
from playwright.sync_api import sync_playwright
from PIL import Image, ImageStat

PO = os.path.join(os.path.dirname(OUT), 'post')
os.makedirs(PO, exist_ok=True)
QUICK = '--quick' in sys.argv
errs = []
ok = True


def check(cond, msg):
    global ok
    print(('  OK      ' if cond else '  SELHALO ') + msg)
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def newpage(ctx, q, hash_=''):
    pg = ctx.new_page()
    pg.set_default_timeout(240000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % q)
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/') + hash_)
    return pg


def hide_ui(pg):
    pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")


def passes(pg):
    return pg.evaluate("()=>window.composer?window.composer.passes.map(p=>p.constructor.name):null")


def grab(pg, name):
    b = pg.screenshot(type='jpeg', quality=88)
    open(os.path.join(PO, name), 'wb').write(b)
    return Image.open(io.BytesIO(b)).convert('L')


def lum(im):
    return ImageStat.Stat(im).mean[0]


def mad(a, b):
    d = Image.eval(Image.new('L', a.size), lambda v: v)
    from PIL import ImageChops
    return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]


def ao_pair(pg, tag, setcam):
    """Snímek s AO a bez něj (aoPass.enabled) na téže kameře; vrací (jas s, jas bez, průměrný rozdíl)."""
    pg.evaluate(setcam)
    pg.evaluate("()=>{window.aoPass.enabled=true}")
    frames(pg, 4)
    a = grab(pg, tag + '_ao.jpg')
    pg.evaluate("()=>{window.aoPass.enabled=false}")
    frames(pg, 4)
    b = grab(pg, tag + '_bez.jpg')
    pg.evaluate("()=>{window.aoPass.enabled=true}")
    return lum(a), lum(b), mad(a, b)


def battle(ctx, q):
    pg = newpage(ctx, q)
    wait_js(pg, "document.getElementById('go').disabled===false", 240)
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    hide_ui(pg)
    return pg


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 960, 'height': 600})
        # ---- low: bez AO a SMAA
        print('low')
        pg = battle(ctx, 'low')
        ps = passes(pg)
        print('  průchody:', ps)
        check(not ps or ('GTAOPass' not in ps and 'SMAAPass' not in ps), 'low: composer bez GTAO a SMAA (post je tam stejně vypnutý)')
        check(pg.evaluate("()=>!window.__dbg.post"), 'low: post vypnutý')
        pg.close()
        for q in (['high'] if QUICK else ['high', 'mid']):
            print(q)
            pg = battle(ctx, q)
            ps = passes(pg)
            print('  průchody:', ps)
            check(ps == ['RenderPass', 'GTAOPass', 'UnrealBloomPass', 'ShaderPass', 'SMAAPass'], '%s: RenderPass, GTAO, bloom, grade, SMAA' % q)
            info = pg.evaluate("()=>({samples:window.composer.renderTarget1.samples,depth:!!window.composer.renderTarget1.depthTexture,aoW:window.aoPass.gtaoRenderTarget.width,w:window.composer.renderTarget1.width})")
            print('  ', info)
            check(info['samples'] == (4 if q == 'high' else 0) and info['depth'], '%s: MSAA %s, depthTexture v cíli' % (q, 4 if q == 'high' else 'vypnuté'))
            check(info['aoW'] == (info['w'] if q == 'high' else info['w'] // 2), '%s: AO v %s rozlišení' % (q, 'plném' if q == 'high' else 'polovičním'))
            hq = pg.evaluate("()=>{const h=window.__game.ents.find(e=>e.team===0&&e.type==='hq');return [h.x,h.z]}")
            views = [('blizko', 60, 22), ('stred', 400, 40), ('daleko', 3500, 55)]
            for tm, tn in ((.5, 'den'), (.02, 'noc')):
                pg.evaluate("t=>window.__wx2.tod(t)", tm)
                for nm, d, pt in (views[:2] if tn == 'noc' else views):
                    cam = "()=>{const g=window.__game;g.cam.yaw=0.5;g.cam.x=%f+22;g.cam.z=%f+6;g.cam.dist=%d;g.cam.pitch=%f;g.cam.pa=false;g.step(0.05,2);}" % (hq[0], hq[1], d, pt * 3.14159265 / 180)
                    a, bb, md = ao_pair(pg, '%s_%s_%s' % (q, tn, nm), cam)
                    print('  %s %s: jas s AO %.1f, bez %.1f, průměrný rozdíl %.2f' % (tn, nm, a, bb, md))
                    if tn == 'den' and nm != 'daleko':
                        check(a < bb and (bb - a) / bb < .12, '%s %s %s: AO ztmavuje (%.1f %%)' % (q, tn, nm, 100 * (bb - a) / max(bb, 1)))
                    if nm == 'daleko':
                        check(md < 3.5, '%s %s daleko: AO se z dálky téměř vytrácí (rozdíl %.2f)' % (q, tn, md))
            # přepnutí postu
            pg.evaluate("()=>{window.setPost(false)}")
            frames(pg, 3)
            check(pg.evaluate("()=>!window.__dbg.post"), '%s: setPost(false) vypne composer' % q)
            pg.evaluate("()=>{window.setPost(true)}")
            frames(pg, 3)
            check(pg.evaluate("()=>window.__dbg.post"), '%s: setPost(true) ho zapne' % q)
            # úniky: dispose + init + resize 3x
            def mem():
                return pg.evaluate("()=>{const m=window.renderer.info.memory;return [m.textures,m.geometries]}")
            frames(pg, 6)
            pg.wait_for_timeout(1500)
            m0 = mem()
            for i in range(3):
                pg.evaluate("()=>{window.disposePost();window.initPost();window.setPost(true);window.resize();}")
                frames(pg, 3)
            pg.evaluate("()=>{window.dispatchEvent(new Event('resize'));}")
            frames(pg, 6)
            pg.wait_for_timeout(1500)
            m1 = mem()
            print('  textur/geometrií před %s po %s' % (m0, m1))
            check(m1[0] <= m0[0] and m1[1] <= m0[1], '%s: dispose/init/resize bez úniku textur a geometrií' % q)
            # změna kvality za běhu (jako qAutoFrame: high -> mid)
            if q == 'high':
                pg.evaluate("()=>{window.Q='mid';window.disposePost();window.initPost();window.setPost(true);window.resize();}")
                frames(pg, 4)
                check(pg.evaluate("()=>window.composer.renderTarget1.samples===0&&window.aoPass.gtaoRenderTarget.width===Math.floor(window.composer.renderTarget1.width/2)"), 'změna high -> mid za běhu: bez MSAA, AO v polovičním rozlišení')
                pg.evaluate("()=>{window.Q='high';window.disposePost();window.initPost();window.setPost(true);window.resize();}")
                frames(pg, 3)
            pg.close()
        if not QUICK:
            print('Mapa Prahy (W2), high')
            pg = newpage(ctx, 'high', '#mapa')
            wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready", 240)
            pg.wait_for_timeout(8000)
            hide_ui(pg)
            for tm, tn in ((.5, 'den'), (.02, 'noc')):
                pg.evaluate("t=>window.__wx2.tod(t)", tm)
                for d, x, z, pt in ((300, -600, -200, 35), (1500, -600, -200, 45), (4000, -500, -1000, 55)):
                    cam = "()=>window.__game.camSet(%d,%d,%d,0.35,%f)" % (x, z, d, pt * 3.14159265 / 180)
                    a, bb, md = ao_pair(pg, 'high_w2_%s_%d' % (tn, d), cam)
                    pg.wait_for_timeout(3000)
                    a, bb, md = ao_pair(pg, 'high_w2_%s_%d' % (tn, d), cam)
                    print('  W2 %s %d m: jas s AO %.1f, bez %.1f, průměrný rozdíl %.2f' % (tn, d, a, bb, md))
                    check(a <= bb + .3 and (bb - a) / max(bb, 1) < .16, 'W2 %s %d m: AO nepřehání (%.1f %%)' % (tn, d, 100 * (bb - a) / max(bb, 1)))
            print('  průchody:', passes(pg))
            pg.close()
        b.close()
    if errs:
        print('CHYBY:')
        [print(' ', e) for e in errs]
    print('post_shots:', 'OK' if ok and not errs else 'SELHALO')
    return ok and not errs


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
