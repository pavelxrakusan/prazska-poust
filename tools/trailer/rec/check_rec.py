"""Test záznamníku traileru (tools/trailer/rec) v pp-dev: Playwright + Chromium se SwiftShaderem.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/rec/check_rec.py

Kroky: vyrobí _rec.html (build_rec.py) a ověří, že je v .gitignore; načte http://127.0.0.1:8000/_rec.html#mapa (server pp-dev uvnitř kontejneru)
v okně 960×960 (záznamník musí sám nastavit canvas 1920²) a ověří __rec, __game.step a __pump; natočí 1s záběr S1 z shots.json do
.cache/rec_test/S1/ (záložní rec.sink='download') a ověří 30 WebP 1920² a meta.done; simulovaná neaktivní karta a změněná velikost canvasu
uprostřed záběru = chyba; po přenačtení stránky resume('S1') dotočí jen chybějící snímky 15–29; nakonec stejný záběr přes capture.py
(--render --aspect 1x1) a rozdíl snímků rec vs capture.
Srovnání s capture.py je levné: CMPN snímků (4) v CMPS² (480, capture.py --scale 0.25), rec stejný záběr ve stejné velikosti.
Volby: --no-cmp (bez capture.py), --cmp-only (jen srovnání), --cmp-size N, --cmp-n N, --no-resume, --max-diff N (limit průměrného rozdílu 0–255, výchozí 4).
"""
import os, sys, json, time, subprocess, shutil, fnmatch
HERE = os.path.dirname(os.path.abspath(__file__))
TR = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TR))
sys.path.insert(0, HERE)
_argv = list(sys.argv)
import build_rec                                  # noqa: E402  (importuje smoke a capture s prázdným sys.argv)
sys.argv = _argv
from smoke import wait_js                         # noqa: E402
from playwright.sync_api import sync_playwright   # noqa: E402
from PIL import Image, ImageChops, ImageStat     # noqa: E402

BASEURL = os.environ.get('REC_BASE', 'http://127.0.0.1:8000/')
OUT = os.path.join(ROOT, '.cache', 'rec_test')
CMPS = int(sys.argv[sys.argv.index('--cmp-size') + 1]) if '--cmp-size' in sys.argv else 480
CMPN = int(sys.argv[sys.argv.index('--cmp-n') + 1]) if '--cmp-n' in sys.argv else 4
ONLY_CMP = '--cmp-only' in sys.argv
MAXD = float(sys.argv[sys.argv.index('--max-diff') + 1]) if '--max-diff' in sys.argv else 4.0
fails, errs = [], []


def ok(cond, msg):
    print(('  OK   ' if cond else '  CHYBA ') + msg)
    sys.stdout.flush()
    if not cond:
        fails.append(msg)


def ignored(name):
    for l in open(os.path.join(ROOT, '.gitignore'), encoding='utf-8'):
        l = l.strip()
        if l and not l.startswith('#') and fnmatch.fnmatch(name, l):
            return True
    return False


def new_page(br):
    ctx = br.new_context(viewport={'width': 960, 'height': 960}, accept_downloads=True)
    pg = ctx.new_page()
    pg.set_default_timeout(1800000)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
    dls = []
    pg.on('download', lambda d: dls.append(d))
    t0 = time.time()
    pg.goto(BASEURL + '_rec.html?q=high#mapa')
    wait_js(pg, "window.__rec&&window.__game&&typeof window.__game.step==='function'&&typeof window.__pump==='function'&&window.__RECCAP", 600)
    print('  stránka načtena za %.0f s' % (time.time() - t0))
    return ctx, pg, dls


def save_dls(pg, dls, need, sub=None):
    end = time.time() + 300
    while len(dls) < need and time.time() < end:
        pg.wait_for_timeout(250)
    names = []
    for d in dls:   # meta.json se stahuje dvakrát (začátek, konec): poslední vyhraje
        sid, fn = d.suggested_filename.split('__', 1)
        p = os.path.join(OUT, sub or sid, fn)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        d.save_as(p)
        names.append(fn)
    dls.clear()
    return names


def frame_diff(a, b):
    ia, ib = Image.open(a).convert('RGB'), Image.open(b).convert('RGB')
    if ia.size != ib.size:
        return 999.0
    return sum(ImageStat.Stat(ImageChops.difference(ia, ib)).mean) / 3


def main():
    r = build_rec.build()
    print('_rec.html vyroben (akcí js %d, until %d)' % (r['js'], r['until']))
    ok(ignored('_rec.html'), '_rec.html je v .gitignore')
    if os.path.isdir(OUT) and not ONLY_CMP:
        shutil.rmtree(OUT)
    for x in ('S1_cmp', 'cap'):
        shutil.rmtree(os.path.join(OUT, x), ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        br = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        if not ONLY_CMP:
            main_checks(br)
        if '--no-cmp' not in sys.argv:
            rec_small(br)
        br.close()
    if '--no-cmp' not in sys.argv:
        cmp_capture()
    print('chyby v konzoli:', errs[:8])
    print('CELKEM: ' + ('OK' if not fails else 'SELHALO (%d): %s' % (len(fails), '; '.join(fails))))
    sys.exit(1 if fails else 0)


def rec_small(br):
    print('rec: S1 v %d², %d snímky (pro srovnání s capture.py)' % (CMPS, CMPN))
    ctx, pg, dls = new_page(br)
    res = pg.evaluate("async(a)=>{__rec.sink='download';await __rec.load();await __rec.open('mapa');const s=__rec.spec('S1');s.id='S1_cmp';s.dur=1;"
                      "return await __rec.shot(s,{w:a[0],h:a[0],limit:a[1]});}", [CMPS, CMPN])
    print('  výsledek:', json.dumps(res))
    save_dls(pg, dls, CMPN + 2)
    ctx.close()


def cmp_capture():
    print('capture.py: stejný záběr (S1, %d snímky, 1x1 %d²)' % (CMPN, CMPS))
    cfg = json.load(open(os.path.join(TR, 'shots.json'), encoding='utf-8'))
    s1 = dict(next(s for s in cfg['shots'] if s['id'] == 'S1'), dur=1)
    rj = os.path.join(OUT, 'cmp_reel.json')
    json.dump({'shots': [s1]}, open(rj, 'w', encoding='utf-8'))
    cap = os.path.join(OUT, 'cap')
    t0 = time.time()
    rc = subprocess.call([sys.executable, os.path.join(TR, 'capture.py'), '--render', '--aspect', '1x1', '--scale', str(CMPS / 1920), '--limit', str(CMPN),
                          '--shots', rj, '--frames', cap, '--out', os.path.join(OUT, 'cap_stills')], cwd=ROOT)
    print('  capture.py za %.0f s (kód %d)' % (time.time() - t0, rc))
    ok(rc == 0, 'capture.py proběhl')
    cf = sorted(f for f in os.listdir(cap) if f.endswith('.jpg')) if os.path.isdir(cap) else []
    ok(len(cf) == CMPN, 'capture.py: %d snímků (%d)' % (CMPN, len(cf)))
    if len(cf) != CMPN:
        return
    rd = os.path.join(OUT, 'S1_cmp')
    dd = [frame_diff(os.path.join(rd, 'f_%05d.webp' % i), os.path.join(cap, 'f_%04d.jpg' % i)) for i in range(CMPN)]
    print('  rozdíl rec vs capture.py po snímcích (0–255):', ' '.join('%.2f' % x for x in dd))
    print('  ROZDÍL REC vs CAPTURE: průměr %.2f, max %.2f' % (sum(dd) / len(dd), max(dd)))
    ok(sum(dd) / len(dd) < MAXD, 'rec a capture.py dávají stejný obraz (průměr %.2f < %.1f)' % (sum(dd) / len(dd), MAXD))
    k = CMPN - 1
    a, b = Image.open(os.path.join(rd, 'f_%05d.webp' % k)).convert('RGB'), Image.open(os.path.join(cap, 'f_%04d.jpg' % k)).convert('RGB')
    sheet = Image.new('RGB', (a.width * 2, a.height))
    sheet.paste(a, (0, 0)); sheet.paste(b, (a.width, 0))
    sheet.save(os.path.join(OUT, 'srovnani_rec_vs_capture.jpg'), quality=90)
    ImageChops.difference(a, b).point(lambda v: min(255, v * 8)).save(os.path.join(OUT, 'rozdil_x8.png'))


def main_checks(br):
    if True:
        # ---- krok 1: stránka, háčky ----
        print('krok 1: _rec.html#mapa')
        ctx, pg, dls = new_page(br)
        ok(True, '__rec, __game.step a __pump existují')
        wh = pg.evaluate("async()=>{__rec.sink='download';await __rec.load();await __rec.open('mapa');return __rec.size(1920,1920);}")
        ok(wh == [1920, 1920], 'size(1920,1920) v okně 960×960 -> canvas %s' % wh)
        # ---- krok 3: záběr S1 1 s ----
        print('záběr S1 (1 s, 1920²)')
        t0 = time.time()
        res = pg.evaluate("async()=>{const s=__rec.spec('S1');s.dur=1;return await __rec.shot(s);}")
        print('  výsledek:', json.dumps(res))
        print('  záběr za %.0f s' % (time.time() - t0))
        names = save_dls(pg, dls, 32)
        d = os.path.join(OUT, 'S1')
        webp = sorted(f for f in os.listdir(d) if f.endswith('.webp'))
        ok(len(webp) == 30 and webp[0] == 'f_00000.webp' and webp[-1] == 'f_00029.webp', '30 snímků WebP (%d)' % len(webp))
        sizes = set(Image.open(os.path.join(d, f)).size for f in webp)
        ok(sizes == {(1920, 1920)}, 'všechny snímky 1920×1920 (%s)' % sizes)
        fmt = set(Image.open(os.path.join(d, f)).format for f in webp)
        ok(fmt == {'WEBP'}, 'formát WebP (%s)' % fmt)
        meta = json.load(open(os.path.join(d, 'meta.json'), encoding='utf-8'))
        ok(meta.get('done') is True and meta.get('n') == 30 and meta.get('w') == 1920 and meta.get('fps') == 30, 'meta.json done=true, n=30, w=1920, fps=30')
        blank = [f for f in webp if max(ImageStat.Stat(Image.open(os.path.join(d, f)).convert('L')).stddev) < 3]
        ok(not blank, 'žádný prázdný snímek (%s)' % blank[:3])
        ffd = [frame_diff(os.path.join(d, webp[i]), os.path.join(d, webp[i + 1])) for i in range(len(webp) - 1)]
        print('  rozdíl sousedních snímků (pohyb kamery): průměr %.2f, max %.2f' % (sum(ffd) / len(ffd), max(ffd)))
        # ---- neaktivní karta uprostřed záběru ----
        print('neaktivní karta')
        h = pg.evaluate("""async()=>{const s=__rec.spec('S1');s.id='S1_hidden';s.dur=1;
          __rec.onframe=function(i){if(i===2){Object.defineProperty(document,'visibilityState',{configurable:true,get:function(){return 'hidden';}});document.dispatchEvent(new Event('visibilitychange'));}};
          try{await __rec.shot(s);return {err:null};}catch(e){return {err:String(e.message),st:__rec.status};}
          finally{__rec.onframe=null;delete document.visibilityState;__rec.hidden=false;}}""")
        ok(bool(h['err']) and 'karta není aktivní' in h['err'] and h['st']['written'] <= 3, 'skrytá karta -> chyba: %s (zapsáno %s)' % (h['err'], h.get('st')))
        # ---- špatná velikost canvasu ----
        print('velikost canvasu')
        z = pg.evaluate("""async()=>{const s=__rec.spec('S1');s.id='S1_size';s.dur=1;
          __rec.onframe=function(i){if(i===1)__dbg.renderer.setSize(800,800,false);};
          try{await __rec.shot(s);return {err:null};}catch(e){return {err:String(e.message)};}finally{__rec.onframe=null;}}""")
        ok(bool(z['err']) and 'canvas má 800×800' in z['err'], 'jiná velikost canvasu -> chyba: %s' % z['err'])
        pg.set_viewport_size({'width': 700, 'height': 500})
        pg.wait_for_timeout(500)
        wh2 = pg.evaluate("()=>{__rec.size(1920,1920);dispatchEvent(new Event('resize'));const c=__dbg.renderer.domElement;return [c.width,c.height];}")
        ok(wh2 == [1920, 1920], 'po změně okna (resize) zůstane canvas 1920² (%s)' % wh2)
        save_dls(pg, dls, 0, '_ostatni')
        ctx.close()
        # ---- resume po přenačtení ----
        if '--no-resume' not in sys.argv:
            print('resume po přenačtení stránky')
            ctx, pg, dls = new_page(br)
            m = dict(meta, done=False)
            have = ['f_%05d.webp' % i for i in range(15)]
            res2 = pg.evaluate("""async(a)=>{__rec.sink='download';__rec.dlHave={S1:a[0]};__rec.dlMeta={S1:a[1]};await __rec.load();await __rec.open('mapa');
              return await __rec.resume('S1');}""", [have, m])
            print('  výsledek:', json.dumps(res2))
            names = save_dls(pg, dls, 16, 'S1_resume')
            got = sorted(n for n in names if n.endswith('.webp'))
            ok(res2['frames'] == 15 and res2['skipped'] == 15 and got == ['f_%05d.webp' % i for i in range(15, 30)], 'resume: přeskočeno 15, dotočeno 15 (%s…%s)' % (got[:1], got[-1:]))
            rd = [frame_diff(os.path.join(OUT, 'S1', f), os.path.join(OUT, 'S1_resume', f)) for f in got]
            if rd:
                print('  rozdíl dotočených snímků proti prvnímu běhu: průměr %.2f, max %.2f' % (sum(rd) / len(rd), max(rd)))
                ok(max(rd) < MAXD, 'dotočené snímky sedí s prvním během (max %.2f < %.1f)' % (max(rd), MAXD))
            ctx.close()


if __name__ == '__main__':
    main()
