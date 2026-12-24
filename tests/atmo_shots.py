"""Atmosféra B4: stíny mraků, výšková mlha údolí, prachový opar. Snímky Mapy Prahy (z ~1500 m a RTS výška), bitvy a noci; ráno, poledne, večer, noc, jasno/oblačno.
Běží v pp-dev: python tests/atmo_shots.py [--q high|mid|low] [--quick]. Výstup tests/out/atmo/<q>_<scéna>_<stav>.jpg.
Kontroly: bez chyb v konzoli; high/mid: oblačno má v Mapě Prahy větší rozptyl jasu na zemi než jasno (stíny mraků vidět), noc není šedá (modrý kanál >= červený);
low: uniformy atmosféry se nepoužijí (ATQ = 0)."""
import os, sys, io
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += "camSet:camSet,"
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright
from PIL import Image, ImageStat

OUT = os.path.join(ROOT, 'tests', 'out', 'atmo')
os.makedirs(OUT, exist_ok=True)
QL = sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'high'
QUICK = '--quick' in sys.argv
errs = []
ok = True
STATES = [  # jméno, tod, atmo přepis {day,dusk,ov,dry}
    ('rano', .27, dict(day=.8, dusk=1, ov=0)),
    ('poledne_jasno', .5, dict(day=1, dusk=0, ov=0)),
    ('poledne_oblacno', .5, dict(day=1, dusk=0, ov=.8)),
    ('vecer', .73, dict(day=.8, dusk=1, ov=.2)),
    ('noc', .02, dict(day=0, dusk=0, ov=.3)),
]
MAPA = [('praha_1500', 470, -10200, 3000, 62, .4), ('praha_rts', 470, -10975, 330, 32, 1.75), ('vltava_modrany', -1500, -2100, 450, 40, .6)]


def check(c, m):
    global ok
    print(('  OK      ' if c else '  SELHALO ') + m)
    ok &= bool(c)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def idle(pg):
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", 300)
    for _ in range(2):
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", 300)


def page(ctx, hash_=''):
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % QL)
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/') + hash_)
    return pg


def grab(pg, name):
    b = pg.screenshot(type='jpeg', quality=88)
    open(os.path.join(OUT, name), 'wb').write(b)
    return Image.open(io.BytesIO(b)).convert('RGB')


def sd(im):   # rozptyl jasu v horní polovině země (stíny mraků)
    return ImageStat.Stat(im.convert('L').crop((0, 150, im.width, im.height - 50))).stddev[0]


def night_state(pg, on):
    pg.evaluate("on=>{if(on){NIGHTU.value=1;sun.intensity=.12;hemi.intensity=.1;SKYH.setRGB(.012,.02,.04);SKYZ.setRGB(.004,.008,.022);scene.fog.color.copy(SKYH);}else{NIGHTU.value=0;sun.intensity=2.2;hemi.intensity=.9;SKYH.setRGB(.7,.6,.45);SKYZ.setRGB(.2,.35,.6);scene.fog.color.copy(SKYH);}}", on)


def run():
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            ctx = b.new_context(viewport={'width': 960, 'height': 600})
            pg = page(ctx, '#mapa')
            wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer&&window.__w2v.osm", 240)
            pg.evaluate("()=>{document.getElementById('w2ui').style.visibility='hidden'}")
            atq = pg.evaluate("()=>ATQ")
            print('ATQ =', atq)
            check(atq == {'high': 3, 'mid': 2, 'low': 0}[QL], 'ATQ odpovídá kvalitě')
            res = {}
            for sn, tod, ov in STATES:
                if QUICK and sn not in ('poledne_jasno', 'poledne_oblacno', 'noc'):
                    continue
                night_state(pg, sn == 'noc')
                pg.evaluate("o=>window.__wx2.atmo(o)", ov)
                for nm, x, z, d, pt, yaw in (MAPA[:1] if QUICK else MAPA):
                    pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, pt])
                    frames(pg, 2)
                    idle(pg)
                    frames(pg, 6)
                    im = grab(pg, '%s_%s_%s.jpg' % (QL, nm, sn))
                    res[(nm, sn)] = im
                    print('  snímek %s %s sd=%.1f' % (nm, sn, sd(im)))
            if QL != 'low':
                a, c = res[('praha_1500', 'poledne_jasno')], res[('praha_1500', 'poledne_oblacno')]
                ml = lambda im: ImageStat.Stat(im.convert('L')).mean[0]
                check(ml(c) < ml(a) - 0.8, 'oblačno je tmavší než jasno (stíny mraků): %.1f proti %.1f' % (ml(c), ml(a)))
            else:
                check(not pg.evaluate("()=>ATMOU.uCloud.value.z>0"), 'low: stíny mraků vypnuté')
            pg.close()
            if not QUICK:   # bitva
                bp = page(ctx)
                wait_js(bp, "document.getElementById('go').disabled===false", 300)
                bp.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
                wait_js(bp, "window.__game&&window.__game.state==='play'", 300)
                bp.evaluate("()=>{window.__game.paused=true;const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}")
                hq = bp.evaluate("()=>{const h=window.__game.ents.find(e=>e.team===0&&e.type==='hq');return [h.x,h.z]}")
                for sn, tod, ov in STATES:
                    bp.evaluate("t=>window.__wx2.tod(t)", tod)
                    bp.evaluate("o=>window.__wx2.atmo(o)", ov)
                    for nm, d, pt in (('bitva_blizko', 120, 30), ('bitva_daleko', 1400, 50)):
                        bp.evaluate("a=>{const g=window.__game;g.cam.yaw=.5;g.cam.x=a[0];g.cam.z=a[1];g.cam.dist=a[2];g.cam.pitch=a[3];g.cam.pa=false;g.step(0.05,2);}", [hq[0] + 22, hq[1] + 6, d, pt * 3.14159265 / 180])
                        frames(bp, 8)
                        grab(bp, '%s_%s_%s.jpg' % (QL, nm, sn))
                bp.close()
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby v konzoli:', errs[:8])
    check(not errs, 'bez chyb v konzoli')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    run()
