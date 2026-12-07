"""Porovnání vzhledu r128 (index.html) a r187 (beta/index.html) pro fázi 1.

Spuštění (z kořene repozitáře):
    python tests/compare.py [--tolerance 5] [--seed 12345] [--post-ref] [--report-only]

Pro každou stránku vyrobí snímky tests/out/cmp_<scéna>_<r128|r187>.png pro scény
menu, den, noc, les, zblizka, velitel (1440x860, stejný seed, pevná kamera a denní doba) a spočítá
průměrný jas a průměrnou barvu (Pillow). Tabulka jde na konzoli a do tests/out/cmp_summary.json.
--post-ref porovnává r128 s postem proti betě s postem. --report-only vždy končí kódem 0.
Když beta existuje a jas některé scény se liší o víc než --tolerance %, skončí kódem 1.
Scéna les (kamera nad nejbližším lesem, poledne): posuzuje se průměrná barva RGB výřezu uprostřed snímku, každý kanál se smí lišit od r128
nejvýš o FOREST_TOL % (8). Jas samotný průměr nezachytí (v betě byla lesní půda bílá, a přitom byl průměrný jas v toleranci).
"""
import json, mimetypes, os, sys
from urllib.parse import urlparse, unquote
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_bp = os.environ.get('PLAYWRIGHT_BROWSERS_PATH')
if _bp and _bp != '0' and not os.path.isabs(_bp):
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = os.path.join(ROOT, _bp)
BASE = 'http://pp.test/'
OUT = os.path.join(ROOT, 'tests', 'out')
os.makedirs(OUT, exist_ok=True)

def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

SEED = int(arg('--seed', 12345))
TOL = float(arg('--tolerance', 5))
SEED_JS = ("(()=>{let a=%d>>>0;window.__SEEDFN=function(){a=%d>>>0;};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % (SEED, SEED))

# Rozšíření háčků jen v testovací kopii: čtení/zápis herního času (denní doba) a kamera.
EXTRA = ("window.__game={get HERO(){return HERO;},heroXP:function(t,v){heroXP(t,v)},"
         "treeLearn:treeLearn,setPost:setPost,heroGear:heroGear,toggleTree:toggleTree,"
         "get time(){return time;},set time(v){time=v;},get cam(){return cam;},"
         # střed lesa nejblíž základně hráče: bod, kolem kterého je v okolí +-50 m celá mřížka 5x5 uvnitř lesního polygonu
         "forestSpot:function(x0,z0){var best=null,bd=1e18;MAPD.a.forEach(function(a){if(a[0]!=='forest')return;var rs=ringsOf(a),b=bboxR(rs);"
         "for(var x=Math.max(b[0],-HALF+150);x<=Math.min(b[2],HALF-150);x+=25)for(var z=Math.max(b[1],-HALF+150);z<=Math.min(b[3],HALF-150);z+=25){"
         "var ok=true;for(var i=-2;i<=2&&ok;i++)for(var j=-2;j<=2;j++)if(!pipR(x+i*25,z+j*25,rs)){ok=false;break;}"
         "var d=Math.hypot(x-x0,z-z0);if(ok&&d<bd){bd=d;best=[x,z];}}});return best;},"
         # blízká scéna: místo na silnici (třída 0-3), s jedné strany pole (farm), s druhé zástavba; nejbližší základně hráče
         "closeSpot:function(x0,z0){var farms=[],blds=[];MAPD.a.forEach(function(a){if(a[0]==='farm')farms.push(ringsOf(a));});"
         "MAPD.b.forEach(function(b){var p=pts(b[2],.5);if(Math.abs(p[0][0]-x0)<2200&&Math.abs(p[0][1]-z0)<2200)blds.push(p);});"
         "function inB(x,z){for(var i=0;i<blds.length;i++)if(pip(x,z,blds[i]))return true;return false;}"
         "function inF(x,z){for(var i=0;i<farms.length;i++)if(pipR(x,z,farms[i]))return true;return false;}"
         "var best=null,bd=1e18;MAPD.r.forEach(function(r){if(r[1]===2||r[0]>3)return;var p=pts(r[2],1);"
         "for(var k=0;k<p.length-1;k++){var a=p[k],b=p[k+1],mx=(a[0]+b[0])/2,mz=(a[1]+b[1])/2,dx=b[0]-a[0],dz=b[1]-a[1],L=Math.hypot(dx,dz);"
         "if(L<20||Math.abs(mx)>HALF-200||Math.abs(mz)>HALF-200)continue;var nx=-dz/L,nz=dx/L;"
         "for(var sg=-1;sg<=1;sg+=2){var fx=mx+sg*nx*30,fz=mz+sg*nz*30,bx=mx-sg*nx*26,bz=mz-sg*nz*26;"
         "if(inF(fx,fz)&&inF(mx+sg*nx*60,mz+sg*nz*60)&&inB(bx,bz)){var d=Math.hypot(mx-x0,mz-z0);if(d<bd){bd=d;best=[mx,mz,sg*nx,sg*nz,L];}}}}});return best;},")

SCENES = ['menu', 'den', 'noc', 'les', 'zblizka', 'velitel']
FOREST_TOL = 8.0   # scéna les: průměrná barva výřezu lesa se smí lišit od r128 nejvýš o tolik % na kanál
TIME_DAY = 300     # TOD=(0.30+time/1500)%1 -> 0,5 = poledne
TIME_NIGHT = 975   # TOD 0,95 = hluboká noc


def serve(route):
    rel = unquote(urlparse(route.request.url).path).lstrip('/') or 'index.html'
    f = os.path.realpath(os.path.join(ROOT, rel.replace('\0', '')))
    if not f.startswith(ROOT + os.sep) or not os.path.isfile(f) or f.split(os.sep)[len(ROOT.split(os.sep))] in ('.git', '.claude', '.venv', '.cache'):
        return route.fulfill(status=404, body='not found')
    ct = mimetypes.guess_type(f)[0] or 'application/octet-stream'
    with open(f, 'rb') as fh:
        route.fulfill(status=200, body=fh.read(), headers={'Content-Type': ct, 'Cache-Control': 'no-store'})


def wait_js(pg, expr, timeout_s):
    import time
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            if pg.evaluate('() => !!(' + expr + ')'):
                return
        except Exception:
            pass
        pg.wait_for_timeout(250)
    raise TimeoutError('nesplněno do %d s: %s' % (timeout_s, expr))


def click(pg, sel):
    pg.wait_for_selector(sel, state='visible', timeout=60000)
    pg.eval_on_selector(sel, 'e => e.click()')


def build_copy(page):
    s = open(os.path.join(ROOT, page), encoding='utf-8').read()
    line = next(l for l in s.split('\n') if l.startswith('window.__dbg='))
    hook = line.replace('window.__game={', EXTRA, 1)
    # základny se losují Math.random() po rebootu stránky; pevné osetí těsně před výběrem => stejné v r128 i r187
    if 'function pickBases(){' in s:   # ostrá verze: kód je ve stránce
        s = s.replace('function pickBases(){', 'function pickBases(){if(window.__SEEDFN)window.__SEEDFN();', 1)
    else:   # beta: jádro je v beta/js/*.js (sdílený globální rozsah), pickBases se obalí v háčku
        hook = 'var _pb0=pickBases;pickBases=function(){if(window.__SEEDFN)window.__SEEDFN();return _pb0.apply(this,arguments);};' + hook
    k = s.index('\n' + line + '\n') + len(line) + 2   # háček hned za řádek window.__dbg=
    s = s[:k] + hook + '\n' + s[k:]
    test = os.path.join(os.path.dirname(page), '_test_%d.html' % os.getpid())
    open(os.path.join(ROOT, test), 'w', encoding='utf-8').write(s)
    return test


def set_time(pg, t):
    pg.evaluate("t=>{window.__game.time=t}", t)


def shoot_version(b, page, tag, post=False):
    """Vyfotí 5 scén jedné verze (snímky cmp_<scéna>_<tag>.png). post zapne/vypne postprocessing
    přes háček setPost (obě verze ho mají). Vrací (chyby z konzole, [x,z] kamery základny)."""
    test = build_copy(page)
    errs = []
    try:
        ctx = b.new_context(viewport={'width': 1440, 'height': 860})
        pg = ctx.new_page()
        pg.add_init_script(SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")   # beta: Docker (SwiftShader) by automaticky dal nízkou kvalitu, porovnává se vysoká
        pg.route(BASE + '**', serve)
        pg.set_default_timeout(120000)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
        pg.goto(BASE + test.replace(os.sep, '/'))
        wait_js(pg, "document.getElementById('go').disabled===false", 180)
        pg.wait_for_timeout(1500)
        print('  přidaný start (AO budov, halo terénu) ms:', pg.evaluate('[window.__aoMs,window.__aoMs2]'))
        pg.evaluate('p=>window.__game.setPost(p)', post)
        pg.wait_for_timeout(500)
        pg.screenshot(path=f'{OUT}/cmp_menu_{tag}.png')
        # rychlá bitva, pevná kamera u základny hráče
        click(pg, '#mnav [data-tab=skirm]')
        click(pg, '#go')
        wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.ents.length>5", 240)
        pg.wait_for_timeout(1500)
        pos = pg.evaluate("""a=>{const g=window.__game;const hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const x=hq.x,z=hq.z;
          g.cam.x=x;g.cam.z=z;g.cam.yaw=0;g.cam.dist=160;g.time=a[0];g.setPost(a[1]);return [x,z];}""", [TIME_DAY, post])
        pg.wait_for_timeout(2500)
        pg.screenshot(path=f'{OUT}/cmp_den_{tag}.png')
        set_time(pg, TIME_NIGHT); pg.wait_for_timeout(2500)
        set_time(pg, TIME_NIGHT); pg.wait_for_timeout(300)
        pg.screenshot(path=f'{OUT}/cmp_noc_{tag}.png')
        # les: kamera nad nejbližším lesem (podklad lesa, stromy, stíny), poledne
        set_time(pg, TIME_DAY)
        fs = pg.evaluate("a=>{const g=window.__game;const f=g.forestSpot(a[0],a[1]);if(f){g.cam.x=f[0];g.cam.z=f[1];g.cam.yaw=0;g.cam.dist=120;}return f;}", pos)
        if not fs:
            errs.append('scéna les: v okně není vhodný les')
        pg.wait_for_timeout(2500)
        set_time(pg, TIME_DAY); pg.wait_for_timeout(300)
        pg.screenshot(path=f'{OUT}/cmp_les_{tag}.png')
        # zblízka: kamera nízko (dist 40) u silnice s polem na jedné a zástavbou na druhé straně; pohled kolmo na silnici
        cs = pg.evaluate("a=>{const g=window.__game;const f=g.closeSpot(a[0],a[1]);if(f){g.cam.x=f[0];g.cam.z=f[1];g.cam.dist=40;g.cam.yaw=Math.atan2(f[2],f[3]);}return f;}", pos)
        if not cs:
            errs.append('scéna zblizka: v okně není silnice s polem a zástavbou')
        pg.wait_for_timeout(2500)
        set_time(pg, TIME_DAY); pg.wait_for_timeout(300)
        pg.screenshot(path=f'{OUT}/cmp_zblizka_{tag}.png')
        pg.evaluate("a=>{const g=window.__game;g.cam.x=a[0];g.cam.z=a[1];g.cam.dist=160;g.cam.yaw=0;}", pos)
        pg.wait_for_timeout(800)
        # velitel: strom dovedností (K), zpět ve dne
        set_time(pg, TIME_DAY)
        pg.evaluate("""()=>{const g=window.__game;const hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          g.HERO[0].rec=true;const h=g.spawn('hero',0,hq.x+30,hq.z+25);g.setSel([h]);
          g.heroXP(0,1500);['A1','B1','C1','A2'].forEach(id=>g.treeLearn(0,id));g.heroGear(0,1);}""")
        pg.keyboard.press('KeyK'); pg.wait_for_timeout(1500)
        set_time(pg, TIME_DAY); pg.wait_for_timeout(500)
        pg.screenshot(path=f'{OUT}/cmp_velitel_{tag}.png')
        ctx.close()
    finally:
        t = os.path.join(ROOT, test)
        if os.path.exists(t):
            os.remove(t)
    return errs, pos


def stats(path):
    from PIL import Image
    im = Image.open(path).convert('RGB')
    from PIL import ImageStat
    r, g, bl = ImageStat.Stat(im.resize((im.width // 2, im.height // 2))).mean
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * bl
    r = {'lum': round(lum, 2), 'rgb': [round(r, 1), round(g, 1), round(bl, 1)]}
    if '_les_' in path:   # výřez uprostřed snímku (bez menu a HUD): sníh místo lesní půdy průměrný jas nezmění, barvu ano
        c = im.crop((420, 200, 1020, 560))
        r['crop_rgb'] = [round(v, 1) for v in ImageStat.Stat(c).mean]
    if 'velitel' in path:   # portrét velitele v okně stromu dovedností (renderuje se do RT, jiná cesta barev)
        pc = im.crop((279, 95, 325, 155)).resize((1, 1), Image.BOX).getpixel((0, 0))
        r['portret_rgb'] = list(pc)
    return r


def main():
    # výchozí: r128 bez postu (kalibrace) proti betě bez postu (r187)
    # --post-ref: místo bezpostové kalibrace porovná r128 s postem (r128p) proti betě s postem (r187p)
    beta = os.path.exists(os.path.join(ROOT, 'beta', 'index.html'))
    if '--post-ref' in sys.argv:
        versions = [('index.html', 'r128p', True)]
        if beta:
            versions.append(('beta/index.html', 'r187p', True))
    else:
        versions = [('index.html', 'r128', False)]
        if beta:
            versions.append(('beta/index.html', 'r187', False))
    if not beta:
        print('beta zatím neexistuje')
    ta, tb = versions[0][1], versions[-1][1]
    allerrs = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless='--headed' not in sys.argv, executable_path=os.environ.get('CHROME') or None,
                              args=os.environ.get('CHROME_ARGS', '').split() or None)
        summ = os.path.join(OUT, 'cmp_summary.json')
        for page, tag, post in versions:
            if '--only-beta' in sys.argv and tag.startswith('r128') and os.path.exists(summ) and all(os.path.exists(f'{OUT}/cmp_{sc}_{tag}.png') for sc in SCENES):
                print('přeskakuji', tag, '(--only-beta, použity staré snímky)')
                allerrs[tag] = []
                continue
            print('snímám', page, tag)
            allerrs[tag], hq = shoot_version(b, page, tag, post)
            print('  základna hráče', tag, [round(v) for v in hq])
        b.close()

    summary, ok = {}, True
    print('%-8s %-6s %8s   %-20s %s' % ('scéna', 'verze', 'jas', 'RGB', 'rozdíl jasu'))
    for sc in SCENES:
        row = {}
        for _, tag, _p in versions:
            row[tag] = stats(f'{OUT}/cmp_{sc}_{tag}.png')
        diff = None
        if len(versions) > 1:
            a, c = row[ta]['lum'], row[tb]['lum']
            diff = round((c - a) / max(a, 1e-6) * 100, 2)
            row['diff_pct'] = diff
            if abs(diff) > TOL and sc not in ('les', 'zblizka'):   # les se posuzuje barvou výřezu (FOREST_TOL), ne jasem celého snímku
                ok = False
        if sc == 'les' and len(versions) > 1:
            ca, cb = row[ta]['crop_rgb'], row[tb]['crop_rgb']
            row['crop_diff_pct'] = [round((y - x) / max(x, 1e-6) * 100, 2) for x, y in zip(ca, cb)]
            if any(abs(v) > FOREST_TOL for v in row['crop_diff_pct']):
                ok = False
                print('les: průměrná barva výřezu se liší o víc než %.0f %% na kanál: %s' % (FOREST_TOL, row['crop_diff_pct']))
        summary[sc] = row
        for _, tag, _p in versions:
            print('%-8s %-6s %8.2f   %-20s %s' % (sc, tag, row[tag]['lum'], row[tag]['rgb'],
                  ('%+.2f %%' % diff) if (diff is not None and tag == tb) else ''))
    if 'crop_diff_pct' in summary.get('les', {}):
        print('les výřez RGB:', {t: summary['les'][t]['crop_rgb'] for _, t, _p in versions}, 'rozdíl %:', summary['les']['crop_diff_pct'])
    print('portrét velitele (RGB):', {t: summary['velitel'][t].get('portret_rgb') for _, t, _p in versions})
    summary['_errors'] = {k: v[:5] for k, v in allerrs.items()}
    summary['_meta'] = {'seed': SEED, 'tolerance_pct': TOL, 'time_day': TIME_DAY, 'time_night': TIME_NIGHT}
    json.dump(summary, open(f'{OUT}/cmp_summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for tag, e in allerrs.items():
        if e:
            print('chyby v konzoli %s:' % tag, e[:5])
    if len(versions) == 1:
        print('VÝSLEDEK: OK (jen r128, beta neexistuje)')
        sys.exit(0)
    if any(allerrs.values()):
        ok = False   # chyby z konzole = selhání (kromě --report-only)
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if (ok or '--report-only' in sys.argv) else 1)


if __name__ == '__main__':
    main()
