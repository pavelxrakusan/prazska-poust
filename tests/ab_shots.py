"""A/B snímky: vzhled PŘED (commit HEAD, git archive -> .cache/ab_head/) a PO (pracovní strom).
Běží v pp-dev: python tests/ab_shots.py [--only bitva|mapa] [--no-refresh] [--diag]
Výstup tests/out/ab/<scéna>_pred.jpg, _po.jpg, _vedle.jpg (vedle sebe s popiskem) a ab_stats.txt (jas a kontrast výřezu).
data/ se sdílí z pracovního stromu (nemění se), vše ostatní se pro PŘED servíruje z HEAD.
--diag: u scény bitva_900_poledne navíc varianty PO s vypnutým GTAO / výškovou mlhou / stíny mraků a změří jas a kontrast.
Háčky, které v HEAD nejsou (__wx2.atmo, aoPass, ATMOU…), se ošetřují přes typeof."""
import os, sys, io, shutil, subprocess, mimetypes
from urllib.parse import urlparse, unquote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, wait_js
from playwright.sync_api import sync_playwright
from PIL import Image, ImageStat, ImageDraw

HEAD_DIR = os.path.join(ROOT, '.cache', 'ab_head')
OUT = os.path.join(ROOT, 'tests', 'out', 'ab')
os.makedirs(OUT, exist_ok=True)
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
DIAG = '--diag' in sys.argv
NOREF = '--no-refresh' in sys.argv
W, HH = 1280, 800
EXTRA = ("camSet:typeof camSet==='function'?camSet:null,setFog:function(v){if(typeof FOGOFF!=='undefined')FOGOFF.value=v;},")
errs = []
STATS = []

BITVA = [  # jméno, tod, vzdálenost kamery, náklon (°)
    ('bitva_80_poledne', .5, 80, 30), ('bitva_80_vecer', .73, 80, 30),
    ('bitva_900_poledne', .5, 900, 50), ('bitva_900_vecer', .73, 900, 50),
]
MAPA = [  # jméno, x, z, výška, náklon, yaw, noc
    ('mapa_stare_mesto_rts', 900, -10700, 330, 32, 1.75, False),
    ('mapa_stare_mesto_1500', 900, -10700, 1500, 55, .4, False),
    ('mapa_karluv_most_rts', 300, -10750, 330, 32, 1.75, False),
    ('mapa_karluv_most_1500', 300, -10750, 1500, 55, .4, False),
    ('mapa_noc_stare_mesto', 900, -10700, 700, 45, .6, True),
]


def refresh_head():
    if NOREF and os.path.isdir(HEAD_DIR):
        return
    if not shutil.which('git'):   # v pp-dev git není: rozbal na Macu `python3 tests/ab_shots.py --refresh-only`
        if os.path.isdir(HEAD_DIR):
            print('git není k dispozici, použit existující', HEAD_DIR)
            return
        sys.exit('git chybí a %s neexistuje: spusť na Macu python3 tests/ab_shots.py --refresh-only' % HEAD_DIR)
    shutil.rmtree(HEAD_DIR, ignore_errors=True)
    os.makedirs(HEAD_DIR)
    ar = subprocess.run(['git', 'archive', 'HEAD'], cwd=ROOT, stdout=subprocess.PIPE, check=True)
    subprocess.run(['tar', '-x', '-C', HEAD_DIR, '--exclude=data'], input=ar.stdout, check=True)
    print('HEAD rozbalen do', HEAD_DIR)


def build_copy(root):
    """testovací kopie index.html s háčky ve složce dané verze; vrací relativní jméno"""
    s = open(os.path.join(root, 'index.html'), encoding='utf-8').read()
    line = next(l for l in s.split('\n') if l.startswith('window.__dbg='))
    hook = line.replace('window.__game={', smoke.EXTRA + EXTRA, 1) if False else line.replace('window.__game={', 'window.__game={' + EXTRA, 1)
    k = s.index('\n' + line + '\n') + len(line) + 2
    s = s[:k] + hook + '\n' + s[k:]
    name = '_test_ab_%d.html' % os.getpid()
    open(os.path.join(root, name), 'w', encoding='utf-8').write(s)
    return name


def make_serve(root):
    def serve(route):
        rel = unquote(urlparse(route.request.url).path).lstrip('/') or 'index.html'
        base = ROOT if (rel.startswith('data/') or root == ROOT) else root
        f = os.path.realpath(os.path.join(base, rel.replace('\0', '')))
        if not f.startswith(base + os.sep) or not os.path.isfile(f) or '/.git/' in f or '/.claude/' in f:
            return route.fulfill(status=404, body='not found')
        ct = mimetypes.guess_type(f)[0] or 'application/octet-stream'
        route.fulfill(status=200, body=open(f, 'rb').read(), headers={'Content-Type': ct, 'Cache-Control': 'no-store'})
    return serve


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def idle(pg):
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", 300)
    for _ in range(2):
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", 300)


def newpage(b, root, tag):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("window.__simSeed=12345")   # semínko simulace nezávislé na počtu vizuálních volání Math.random
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', make_serve(root))
    pg.on('pageerror', lambda e: errs.append('%s pageerror: %s' % (tag, e)))
    pg.on('console', lambda m: errs.append('%s console.error: %s' % (tag, m.text)) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    return pg


def grab(pg, name):
    b = pg.screenshot(type='jpeg', quality=90)
    open(os.path.join(OUT, name + '.jpg'), 'wb').write(b)
    return Image.open(io.BytesIO(b)).convert('RGB')


def stat(im, box=None):
    g = im.convert('L')
    if box is None:   # střed 50 % x 50 % (viditelná oblast kolem základny)
        box = (im.width // 4, im.height // 4, im.width * 3 // 4, im.height * 3 // 4)
    g = g.crop(box)
    h = g.histogram()
    n = sum(h)
    def pct(p):
        a = 0
        for i, c in enumerate(h):
            a += c
            if a >= n * p:
                return i
    st = ImageStat.Stat(g)
    return dict(mean=st.mean[0], sd=st.stddev[0], p5=pct(.05), p95=pct(.95))


def fmt(s):
    return 'jas %.1f  sd %.1f  p5 %d  p95 %d  (p95-p5 %d)' % (s['mean'], s['sd'], s['p5'], s['p95'], s['p95'] - s['p5'])


def night_state(pg, on):
    pg.evaluate("on=>{if(typeof NIGHTU==='undefined')return;if(on){NIGHTU.value=1;sun.intensity=.12;hemi.intensity=.1;SKYH.setRGB(.012,.02,.04);SKYZ.setRGB(.004,.008,.022);scene.fog.color.copy(SKYH);}else{NIGHTU.value=0;sun.intensity=2.2;hemi.intensity=.9;SKYH.setRGB(.7,.6,.45);SKYZ.setRGB(.2,.35,.6);scene.fog.color.copy(SKYH);}}", on)


def hide_ui(pg):
    pg.evaluate("()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}")


def scene_bitva(b, root, tag, res):
    name = build_copy(root)
    try:
        pg = newpage(b, root, tag)
        pg.goto(BASE + name)
        wait_js(pg, "document.getElementById('go').disabled===false", 300)
        pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
        wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
        pg.evaluate("()=>{window.__game.paused=true}")
        # počkat na GLB modely (jednotky, příroda, prostředí) kvůli férovému srovnání
        wait_js(pg, "(typeof __unitGlb==='undefined'||window.__unitGlb)", 120) if False else None
        pg.wait_for_timeout(8000)
        pg.evaluate("()=>{if(window.__wx2&&window.__wx2.real)window.__wx2.real(true)}")
        hide_ui(pg)
        hq = pg.evaluate("()=>{const h=window.__game.ents.find(e=>e.team===0&&e.type==='hq');return [h.x,h.z]}")
        for sn, tod, d, pt in BITVA:
            pg.evaluate("t=>{if(window.__wx2&&window.__wx2.tod)window.__wx2.tod(t)}", tod)
            pg.evaluate("a=>{const g=window.__game;g.cam.yaw=.5;g.cam.x=a[0];g.cam.z=a[1];g.cam.dist=a[2];g.cam.pitch=a[3];g.cam.pa=false;g.step(0.05,2);}", [hq[0] + 22, hq[1] + 6, d, pt * 3.14159265 / 180])
            frames(pg, 10)
            res.setdefault(sn, {})[tag] = grab(pg, '%s_%s' % (sn, tag))
            if DIAG and tag == 'po' and sn == 'bitva_900_poledne':
                diag_bitva(pg, sn)
        pg.context.close()
    finally:
        os.remove(os.path.join(root, name))


def diag_bitva(pg, sn):
    """varianty PO: vypnout GTAO, výškovou mlhu/opar, stíny mraků, měřit střed snímku"""
    has = pg.evaluate("()=>({ao:typeof aoPass!=='undefined'&&!!aoPass,atm:typeof ATMOU!=='undefined',smaa:typeof smaaPass!=='undefined'&&!!smaaPass})")
    print('  diag háčky:', has)
    variants = [
        ('zakladni', ""),
        ('bez_GTAO', "if(typeof aoPass!=='undefined'&&aoPass)aoPass.enabled=false;"),
        ('bez_vyskove_mlhy', "if(typeof ATMOU!=='undefined'){atmoFrame=function(){};ATMOU.hk.y=0;ATMOU.uAtF.value.y=0;}"),
        ('bez_oparu', "if(typeof ATMOU!=='undefined'){atmoFrame=function(){};ATMOU.uAtF.value.z=0;}"),
        ('bez_stinu_mraku', "if(typeof ATMOU!=='undefined'){atmoFrame=function(){};ATMOU.uCloud.value.z=0;}"),
        ('bez_atmo_vseho', "if(typeof ATMOU!=='undefined'){atmoFrame=function(){};ATMOU.hk.y=0;ATMOU.uAtF.value.set(205,0,0,0);ATMOU.uCloud.value.z=0;}"),
        ('bez_GTAO_a_atmo', "if(typeof aoPass!=='undefined'&&aoPass)aoPass.enabled=false;if(typeof ATMOU!=='undefined'){atmoFrame=function(){};ATMOU.hk.y=0;ATMOU.uAtF.value.set(205,0,0,0);ATMOU.uCloud.value.z=0;}"),
    ]
    for vn, js in variants:
        if js:
            pg.evaluate("()=>{" + js + "}")
        frames(pg, 8)
        im = grab(pg, 'diag_%s_%s' % (sn, vn))
        s = stat(im)
        line = 'DIAG %s %-18s %s' % (sn, vn, fmt(s))
        print(line)
        STATS.append(line)
        # kumulativně: další varianty jedou nad předchozími vypnutými věcmi, proto po každé vrátit stav
        if vn != 'zakladni':
            pg.evaluate("()=>{if(typeof aoPass!=='undefined'&&aoPass)aoPass.enabled=true;}")


def scene_mapa(b, root, tag, res):
    name = build_copy(root)
    try:
        pg = newpage(b, root, tag)
        pg.goto(BASE + name + '#mapa')
        wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer&&window.__w2v.osm", 300)
        pg.evaluate("()=>{const u=document.getElementById('w2ui');if(u)u.style.visibility='hidden';if(window.__wx2&&window.__wx2.doy)window.__wx2.doy(172)}")
        pg.wait_for_timeout(6000)
        for sn, x, z, d, pt, yaw, night in MAPA:
            night_state(pg, night)
            pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, pt])
            frames(pg, 2)
            idle(pg)
            frames(pg, 6)
            res.setdefault(sn, {})[tag] = grab(pg, '%s_%s' % (sn, tag))
        pg.context.close()
    finally:
        os.remove(os.path.join(root, name))


def side_by_side(sn, d):
    a, c = d['pred'], d['po']
    pad = 28
    im = Image.new('RGB', (a.width + c.width + 10, a.height + pad), (20, 20, 20))
    im.paste(a, (0, pad))
    im.paste(c, (a.width + 10, pad))
    dr = ImageDraw.Draw(im)
    dr.text((8, 8), 'PRED (HEAD)  %s   %s' % (sn, fmt(stat(a))), fill=(255, 255, 255))
    dr.text((a.width + 18, 8), 'PO (pracovni strom)  %s' % fmt(stat(c)), fill=(255, 220, 120))
    im.save(os.path.join(OUT, sn + '_vedle.jpg'), quality=88)


def main():
    refresh_head()
    if '--refresh-only' in sys.argv:
        return
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        for tag, root in (('pred', HEAD_DIR), ('po', ROOT)):
            if ONLY in ('', 'bitva'):
                print('== bitva', tag)
                scene_bitva(b, root, tag, res)
            if ONLY in ('', 'mapa'):
                print('== mapa', tag)
                scene_mapa(b, root, tag, res)
        b.close()
    for sn, d in res.items():
        if 'pred' in d and 'po' in d:
            side_by_side(sn, d)
            l = '%-24s PRED %s\n%-24s PO   %s' % (sn, fmt(stat(d['pred'])), '', fmt(stat(d['po'])))
            print(l)
            STATS.append(l)
    open(os.path.join(OUT, 'ab_stats.txt'), 'w').write('\n'.join(STATS) + '\n')
    print('chyby v konzoli:', errs[:8])


if __name__ == '__main__':
    main()
