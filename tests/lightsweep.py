"""Ladění konstant LIGHT_K v beta/index.html: v jedné relaci prohodí LIGHT_K.sun/hemi a změří jas 4 scén.
Denní scény (menu, den, velitel) ladí sun/hemi, noc sunN/hemiN (stejné hodnoty ze seznamů; denní sunN/hemiN = --base-n).
Reference = snímky r128 z tests/compare.py (tests/out/cmp_summary.json). Použití (z kořene repa):
    python tests/lightsweep.py [--suns 2.7,3.14,3.6] [--hemis 1.9,2.5,3.14]
"""
import io, json, itertools, os, sys
from playwright.sync_api import sync_playwright
import compare as C

compare_extra = C.EXTRA + "get LK(){return LIGHT_K;},get R(){return renderer;},"
C.EXTRA = compare_extra


def lum(png):
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert('RGB')
    px = list(im.resize((im.width // 2, im.height // 2)).getdata())
    r = sum(p[0] for p in px) / len(px); g = sum(p[1] for p in px) / len(px); b = sum(p[2] for p in px) / len(px)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def lst(name, default):
    v = C.arg(name, default)
    return [float(x) for x in v.split(',')]


def main():
    suns = lst('--suns', '2.7,3.14,3.6'); hemis = lst('--hemis', '1.9,2.5,3.14')
    exps = lst('--exps', '0')   # 0 = nechat expozici bety beze změny
    combos = list(itertools.product(suns, hemis, exps))
    ref = json.load(open(os.path.join(C.OUT, 'cmp_summary.json')))
    res = {c: {} for c in combos}

    BASE_N = (lst('--base-n', '2.4,2.2'))

    SC = C.arg('--scenes', 'menu,den,noc,velitel').split(',')

    def sweep(pg, scene, pre=None, night=False):
        if scene not in SC:
            return
        for s, h, e in combos:
            pg.evaluate("a=>{const k=window.__game.LK;k.sun=a[0];k.hemi=a[1];k.sunN=a[2];k.hemiN=a[3];if(a[4])window.__game.R.toneMappingExposure=a[4];}", [s, h, s if night else BASE_N[0], h if night else BASE_N[1], e])
            if pre: pre()
            pg.wait_for_timeout(700)
            res[(s, h, e)][scene] = lum(pg.screenshot())

    test = C.build_copy('beta/index.html')
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None,
                                  args=os.environ.get('CHROME_ARGS', '').split() or None)
            ctx = b.new_context(viewport={'width': 1440, 'height': 860}); pg = ctx.new_page()
            pg.add_init_script(C.SEED_JS); pg.route(C.BASE + '**', C.serve); pg.set_default_timeout(120000)
            pg.goto(C.BASE + test.replace(os.sep, '/'))
            C.wait_js(pg, "document.getElementById('go').disabled===false", 180)
            pg.wait_for_timeout(1500)
            sweep(pg, 'menu')
            C.click(pg, '#mnav [data-tab=skirm]'); C.click(pg, '#go')
            C.wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.ents.length>5", 240)
            pg.wait_for_timeout(1500)
            pg.evaluate("""t=>{const g=window.__game;const hq=g.ents.find(e=>e.team===0&&e.type==='hq');
              g.cam.x=hq.x;g.cam.z=hq.z;g.cam.yaw=0;g.cam.dist=160;g.time=t;}""", C.TIME_DAY)
            pg.wait_for_timeout(2500)
            sweep(pg, 'den', lambda: C.set_time(pg, C.TIME_DAY))
            C.set_time(pg, C.TIME_NIGHT); pg.wait_for_timeout(2500)
            sweep(pg, 'noc', lambda: C.set_time(pg, C.TIME_NIGHT), True)
            C.set_time(pg, C.TIME_DAY)
            pg.evaluate("""()=>{const g=window.__game;const hq=g.ents.find(e=>e.team===0&&e.type==='hq');
              g.HERO[0].rec=true;const h=g.spawn('hero',0,hq.x+30,hq.z+25);g.setSel([h]);
              g.heroXP(0,1500);['A1','B1','C1','A2'].forEach(id=>g.treeLearn(0,id));g.heroGear(0,1);}""")
            pg.keyboard.press('KeyK'); pg.wait_for_timeout(1500)
            sweep(pg, 'velitel', lambda: C.set_time(pg, C.TIME_DAY))
            b.close()
    finally:
        t = os.path.join(C.ROOT, test)
        if os.path.exists(t): os.remove(t)
    print('rozdíl jasu r187 vs r128 [%]   (sun, hemi)   menu   den   noc   velitel   max|.|')
    for (s, h, e), r in res.items():
        d = [(r[k] - ref[k]['r128']['lum']) / ref[k]['r128']['lum'] * 100 if k in r else 0.0 for k in ('menu', 'den', 'noc', 'velitel')]
        print('  sun %.2f hemi %.2f exp %.2f  %+6.1f %+6.1f %+6.1f %+6.1f   %5.1f' % (s, h, e, *d, max(abs(x) for x in d)))


if __name__ == '__main__':
    main()
