"""Beta2 7b: skutečná poloha slunce, noc, výšková mlha (beta2/js/75-pocasi-ai.js, 32-svet.js). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_slunce.py

Kontroly: sunPosPraha (21. 6. poledne ~63°, 21. 12. poledne ~16,5°, půlnoc pod obzorem, azimut východ ráno / jih v poledne),
převod do světa (sever = −z stočený o 7,8°), stateHash rychlé bitvy se po změně data a mlhy nemění (vizuál), snímky
tests/out/slunce/: den, soumrak, noc, zima, mlha v údolí (Smíchov) bez mlhy / s mlhou, Mapa Prahy bez ladicích hodnot.
"""
import os, sys, json, math
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'slunce')
os.makedirs(OUT, exist_ok=True)
W, HH = 1280, 800
NORMAL_HASH = ['ab5c4303', 21]
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def page(url):
    ctx = B.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.goto(url)
    return ctx, pg


def skirmish(win):
    bt = {'win': win, 'ws': 'vlastni', 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    ctx, pg = page(BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt, separators=(',', ':'))))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % smoke.SEED)
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    return ctx, pg


def shot(pg, name):
    frames(pg, 6)
    pg.screenshot(path=os.path.join(OUT, name), type='jpeg', quality=85)


def run():
    # a) matematika slunce
    print('a) sunPosPraha')
    ctx, pg = skirmish([1800, -9800, 2000])
    P = lambda d, t: pg.evaluate("([d,t])=>{const q=window.__wx2.pos(d,t);return [q.el*180/Math.PI,q.az*180/Math.PI]}", [d, t])
    el, az = P(172, .5)
    check(abs(el - 63.2) < 1.0 and abs(az - 180) < 6, '21. 6. poledne: výška %.1f° (čekám ~63), azimut %.0f° (jih)' % (el, az))
    el, az = P(355, .5)
    check(abs(el - 16.5) < 1.0 and abs(az - 180) < 6, '21. 12. poledne: výška %.1f° (čekám ~16,5)' % el)
    el, az = P(172, 0)
    check(el < -10, '21. 6. půlnoc: výška %.1f° pod obzorem' % el)
    el, az = P(80, .25 + 0.0)
    el2, az2 = P(80, .75)
    check(60 < P(172, .3)[1] < 100 and 260 < P(172, .75)[1] < 310 and el2 > 0 > P(80, 0.99)[0], 'ráno slunce na východě (%.0f°), večer na západě (%.0f°)' % (P(172, .3)[1], P(172, .75)[1]))
    d = pg.evaluate("()=>window.__wx2.dir(172,.5)")
    check(d[2] > 0 and d[1] > .85 and abs(d[0] + 0.13 * math.cos(1.1)) < .2, 'směr ve světě v poledne: %s (jih = +z, stočený o 7,8° k −x)' % [round(v, 2) for v in d])
    # b) stateHash se vizuálem nemění
    pg.evaluate("()=>{window.__wx2.doy(355);window.__wx2.tod(.02);window.__wx2.fog(190,1)}")
    h = pg.evaluate("()=>{const g=window.__game;g.paused=true;g.step(1/30,30*60);return [g.stateHash(),g.ents.length]}")
    check(h == NORMAL_HASH, 'rychlá bitva se semínkem: stateHash beze změny po nastavení data, noci a mlhy (%s, %s entit)' % (h[0], h[1]))
    ctx.close()

    # c) snímky bitvy: stejná kamera, nový vzorec a starý (legacy = vzorec před 7b) pro srovnání
    print('c) snímky bitvy')
    ctx, pg = skirmish([1800, -9800, 2000])
    u = pg.evaluate("()=>{const e=window.__game.ents.filter(e=>e.team===0&&!e.b&&!e.dead);let x=0,z=0;e.forEach(q=>{x+=q.x;z+=q.z});return [x/e.length,z/e.length,e.length]}")
    print('  jednotky hráče:', u)
    cams = {'reka': [1800, -9800, 260, -0.4, 0.62], 'jednotky': [u[0], u[1], 120, -0.4, 0.75]}
    shots = {'den': (172, .30, 0), 'den_stary': (172, .30, 1), 'soumrak': (172, .84, 0), 'noc': (172, .04, 0), 'zima_poledne': (355, .5, 0), 'zima_noc': (355, .0, 0)}
    for cn, cam in cams.items():
        pg.evaluate("c=>window.__game.camSet(...c)", cam)
        for name, (doy, tod, leg) in shots.items():
            if cn == 'jednotky' and name in ('zima_poledne', 'zima_noc'):
                continue
            pg.evaluate("([d,t,l])=>{window.__wx2.doy(d);window.__wx2.tod(t);window.__wx2.legacy(!!l)}", [doy, tod, leg])
            frames(pg, 12)
            shot(pg, '%s_%s.jpg' % (name, cn))
            print('  ', cn, name, doy, tod, leg)
    pg.evaluate("()=>window.__wx2.legacy(false)")
    ctx.close()

    # d) mlha v údolí (Smíchov)
    print('d) mlha v údolí')
    ctx, pg = skirmish([1800, -9800, 2000])
    pg.evaluate("()=>{window.__game.camSet(1800,-9800,500,-0.4,0.55);window.__wx2.doy(172);window.__wx2.tod(.28)}")
    shot(pg, 'udoli_bez_mlhy.jpg')
    pg.evaluate("()=>window.__wx2.fog(200,0.95)")
    shot(pg, 'udoli_mlha.jpg')
    pg.evaluate("()=>{window.__game.camSet(1800,-9800,2200,-0.4,0.9)}")
    shot(pg, 'udoli_mlha_shora.jpg')
    ctx.close()

    # e) Mapa Prahy beze změny
    print('e) Mapa Prahy')
    ctx, pg = page(BASE + TEST.replace(os.sep, '/') + '#mapa')
    wait_js(pg, "window.W2&&W2.on&&W2.stats&&W2.stats.calls>0", 300) if False else None
    try:
        wait_js(pg, "document.body.classList.contains('w2on')", 300)
    except Exception:
        pass
    pg.wait_for_timeout(15000)
    shot(pg, 'mapa_praha.jpg')
    ctx.close()


B = None


def main():
    global B
    smoke.EXTRA += "camSet:camSet,"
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
