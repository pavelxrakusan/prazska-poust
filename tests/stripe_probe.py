"""Jednorázová sonda: příčina vodorovných pruhů na zemi (high). Snímky do tests/out/stripe/, síla pruhů = směrodatná odchylka
řádkových průměrů jasu v oblasti země po odečtení klouzavého průměru (okno 81 řádků).
    docker compose -f docker/compose.yml -p pp-dev exec -T -e CHROME_ARGS=--disable-dev-shm-usage pp-dev python tests/stripe_probe.py [--scan]
"""
import os, sys, io, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js
from playwright.sync_api import sync_playwright
from PIL import Image

PO = os.path.join(os.path.dirname(OUT), 'stripe')
os.makedirs(PO, exist_ok=True)
SCAN = '--scan' in sys.argv
W, Hh = 960, 600
TAG = os.environ.get('TAG', '')
FAR = (60, 20, 520, 250)
ROI = (240, 330, 720, 590)   # x0,y0,x1,y1 oblast země (spodek snímku)


def frames(pg, n=4):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def setcam(pg, x, z, d=200, pitch=35, yaw=0.5):
    pg.evaluate("a=>{const g=window.__game;g.cam.yaw=a[0];g.cam.x=a[1];g.cam.z=a[2];g.cam.dist=a[3];g.cam.pitch=a[4];g.cam.pa=false;g.step(0.05,2);}",
                [yaw, x, z, d, pitch * 3.14159265 / 180])
    frames(pg, 5)


def strength(im, roi=ROI, win=81):
    c = im.convert('L').crop(roi)
    rows = list(c.resize((1, c.height), Image.BOX).getdata())
    n = len(rows)
    hp = []
    h = win // 2
    for i in range(h, n - h):
        m = sum(rows[i - h:i + h + 1]) / win
        hp.append(rows[i] - m)
    mean = sum(hp) / len(hp)
    return (sum((v - mean) ** 2 for v in hp) / len(hp)) ** .5


def grab(pg, name):
    b = pg.screenshot(type='png')
    open(os.path.join(PO, name + '.png'), 'wb').write(b)
    return Image.open(io.BytesIO(b))


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': W, 'height': Hh})
        pg = ctx.new_page()
        pg.set_default_timeout(240000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
        pg.route(BASE + '**', serve)
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(BASE + TEST.replace(os.sep, '/'))
        wait_js(pg, "document.getElementById('go').disabled===false", 240)
        pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
        wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
        pg.evaluate("()=>{window.__game.paused=true}")
        pg.evaluate("()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}")
        pg.evaluate("t=>window.__wx2&&window.__wx2.tod(t)", float(os.environ.get("TOD", .5)))
        hq = pg.evaluate("()=>{const h=window.__game.ents.find(e=>e.team===0&&e.type==='hq');return [h.x,h.z]}")
        print('hq', hq, 'sunK', pg.evaluate("()=>window.SUNK"), 'ao', pg.evaluate("()=>!!window.aoPass"))
        if SCAN:
            for i, (dx, dz) in enumerate([(0, 0), (150, 0), (-150, 0), (0, 150), (0, -150), (300, 300), (-300, -300), (300, -300)]):
                setcam(pg, hq[0] + dx, hq[1] + dz)
                im = grab(pg, 'scan%d' % i)
                print('scan', i, dx, dz, round(strength(im), 3))
            b.close()
            return
        cx, cz = [float(v) for v in os.environ.get('CAMXZ', '%f,%f' % (hq[0], hq[1])).split(',')]
        pg.evaluate("""()=>{window.__noCloud=()=>Object.defineProperty(window.ATMOU.uCloud.value,'z',{get:()=>0,set:()=>{},configurable:true});}""")
        if EXP:
            exp(pg, cx, cz)
            b.close()
            return
        res = {}
        def snap(name, dx=0.0, dz=0.0, **kw):
            setcam(pg, cx + dx, cz + dz, d=float(os.environ.get('DIST', 200)), pitch=float(os.environ.get('PITCH', 35)), yaw=float(os.environ.get('YAW', .5)))
            im = grab(pg, TAG + name)
            res[name] = round(strength(im), 3)
            res[name + '_far'] = round(strength(im, FAR, 21), 3)
            print('%-22s blizko %.3f dalka %.3f' % (name, res[name], res[name + '_far']))
        # a) vše
        snap('a_vse'); snap('a_vse_posun', 3, 1.7)
        # b) AO off
        pg.evaluate("()=>{window.aoPass.enabled=false}")
        snap('b_bez_AO'); snap('b_bez_AO_posun', 3, 1.7)
        pg.evaluate("()=>{window.aoPass.enabled=true}")
        # c) stíny off (sun.castShadow se každý snímek přepisuje -> shadowsOn)
        pg.evaluate("()=>{window.shadowsOn=false}")
        snap('c_bez_stinu'); snap('c_bez_stinu_posun', 3, 1.7)
        # e) obojí off
        pg.evaluate("()=>{window.aoPass.enabled=false}")
        snap('e_bez_AO_a_stinu')
        pg.evaluate("()=>{window.aoPass.enabled=true;window.shadowsOn=true}")
        # d) mraky
        pg.evaluate("()=>window.__noCloud()")
        snap('d_bez_mraku')
        json.dump(res, open(os.path.join(PO, TAG + 'vysledky.json'), 'w'), indent=1)
        print('errs', errs[:3])
        b.close()


EXP = '--exp' in sys.argv
VARIANTS = [
    ('self', ''),
    ('self_nohaze', "Object.defineProperty(window.HZ,'haze',{get:()=>0,set:()=>{},configurable:true});"),
    ('base', ''),
    ('near5', "window.camera.near=5;window.camera.updateProjectionMatrix();"),
    ('near20', "window.camera.near=20;window.camera.updateProjectionMatrix();"),
    ('pdrad20', "window.aoPass.updatePdMaterial({radius:20});"),
    ('depthPhi8', "window.aoPass.updatePdMaterial({depthPhi:8});"),
    ('scale0.8', "window.aoPass.updateGtaoMaterial({scale:0.8});"),
    ('samples32', "window.aoPass.updateGtaoMaterial({samples:32});"),
    ('aoInt0.5', "window.aoPass.aoInt=0.5;"),
]
RESET = "Object.defineProperty(window.HZ,'haze',{value:0,writable:true,configurable:true,enumerable:true});window.camera.near=1;window.camera.updateProjectionMatrix();window.aoPass.updatePdMaterial({radius:7,depthPhi:2});window.aoPass.updateGtaoMaterial({scale:1.6,samples:16});window.aoPass.aoInt=1;"


def exp(pg, cx, cz):
    from PIL import ImageChops
    only = os.environ.get('ONLY')
    for nm, js in VARIANTS:
        if only and nm not in only.split(','):
            continue
        pg.evaluate('()=>{' + RESET + js + '}')
        out = {}
        for on in ((True, False) if not nm.startswith('self') else (True, 'again')):
            pg.evaluate('o=>{window.aoPass.enabled=(o!==false)}', on)
            setcam(pg, cx, cz, d=float(os.environ.get('DIST', 200)), pitch=float(os.environ.get('PITCH', 35)), yaw=float(os.environ.get('YAW', .5)))
            out[on] = grab(pg, 'x_%s_%s' % (nm, 'AO' if on is True else ('again' if on == 'again' else 'noAO'))).convert('RGB')
        d = ImageChops.difference(out[True], out['again'] if 'again' in out else out[False])
        g = d.convert('L')
        pg.evaluate("()=>{window.__hzv=window.HZ.haze}")
        print('haze=%.2f' % pg.evaluate("()=>window.__hzv"), end=' ')
        print('%-10s rozdil prumer %.2f  pruhy dalka %.3f  blizko %.3f' % (nm, sum(g.getdata()) / (g.width * g.height), strength(g, FAR, 21), strength(g, ROI, 21)), flush=True)
        d.point(lambda v: min(255, v * 8)).save(os.path.join(PO, 'x_%s_diff.png' % nm))


def analyze():
    from PIL import ImageChops, ImageOps
    ld = lambda n: Image.open(os.path.join(PO, TAG + n + '.png')).convert('RGB')
    for nm, x, y in [('AO', 'a_vse', 'b_bez_AO'), ('AO_posun', 'a_vse_posun', 'b_bez_AO_posun'), ('stiny', 'a_vse', 'c_bez_stinu'),
                     ('stiny_posun', 'a_vse_posun', 'c_bez_stinu_posun'), ('mraky', 'a_vse', 'd_bez_mraku'), ('AO+stiny', 'a_vse', 'e_bez_AO_a_stinu')]:
        d = ImageChops.difference(ld(x), ld(y))
        g = d.convert('L')
        mx = max(g.getdata())
        print('rozdil %-12s prumer %.2f max %d  pruhy(rozdil, dalka) %.3f  pruhy(rozdil, blizko) %.3f' % (nm, sum(g.getdata()) / (g.width * g.height), mx, strength(g, FAR, 21), strength(g, ROI, 21)))
        d.point(lambda v: min(255, v * 8)).save(os.path.join(PO, TAG + 'diff_%s.png' % nm))


if __name__ == '__main__':
    if '--analyze' in sys.argv:
        analyze(); sys.exit(0)
    smoke.build_test_copy()
    try:
        run()
    finally:
        try:
            os.remove(os.path.join(ROOT, TEST))
        except OSError:
            pass
