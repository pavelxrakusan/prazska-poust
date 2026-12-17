"""Beta2: režim „Mapa Prahy“ – streamovaný terén celé Prahy z dlaždic DMR 5G (W2, beta2/js/32-svet.js). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_mapa.py [--page beta2/index.html] [--quick]

Kontroly:
  1. #mapa otevře režim mapy, manifest a všechny dlaždice L0 se načtou, V1/V2 se složí; v konzoli žádná chyba;
  2. W2.heightAt / heightAtLod na kontrolních bodech (Točná, Vltava u Modřan, Petřín, Hrad) = bilineární výška z téže dlaždice v Pythonu
     (pipeline/common/tilefmt.decode_tile, souřadnice z WGS84 přes pipeline/common/crs.py);
  3. snímky z výšek 800 m / 5 km / 30 km a náklonů 30/60/90° (tests/out/beta2_mapa/), počty draw callů a trojúhelníků v rozpočtu (high: ≤ 250, ≤ 4 M);
  4. trhliny: pohled shora nad hranicí LOD (L3/L1, L1/L0) s pozadím magenta bez oblohy a roviny, bez postprocessingu – žádné pixely pozadí;
  5. přechod #mapa → menu (Zpět do menu) → rychlá bitva funguje.
Výstup: řádky VÝKON s počty a časy (zapisují se do zprávy), VÝSLEDEK OK/SELHALO.
"""
import os, sys, math, json, time
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += "camSet:camSet,get cam(){return cam},setPost:setPost,get postOn(){return postOn},"
from smoke import BASE, ROOT, TEST, wait_js
sys.path.insert(0, ROOT)
from pipeline.common import crs, tilefmt   # noqa: E402 (numpy, pyproj z .cache/pylib)
from PIL import Image   # noqa: E402
import io   # noqa: E402
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'beta2_mapa')
os.makedirs(OUT, exist_ok=True)
TER = os.path.join(ROOT, 'beta2', 'data', 'terrain')
QUICK = '--quick' in sys.argv
QL = sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'high'   # kvalita: high (výchozí), mid, low
BUD = {'high': (250, 4e6), 'mid': (190, 3e6), 'low': (125, 2e6)}[QL]   # rozpočet terénu: draw cally, trojúhelníky
W, HH = 960, 600
errs = []
ok = True
PERF = []


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


# ---------- referenční výška z dlaždic (Python) ----------
_tiles = {}


def tile(lod, tx, tz):
    k = (lod, tx, tz)
    if k not in _tiles:
        f = os.path.join(TER, 'L%d' % lod, '%d_%d.dem' % (tx, tz))
        _tiles[k] = tilefmt.decode_tile(open(f, 'rb').read()) if os.path.exists(f) else None
    return _tiles[k]


def py_height(lod, x, z):
    L = {0: (20.0, 128), 1: (10.0, 128), 3: (2.0, 320)}[lod]
    T = L[0] * L[1]
    tx, tz = math.floor(x / T), math.floor(z / T)
    t = tile(lod, tx, tz)
    if t is None:
        return None
    vq, m = t
    gx, gz = (x - m['x0']) / m['step'], (z - m['z0']) / m['step']
    c = m['nx'] - 1
    i, j = min(c - 1, int(math.floor(gx))), min(c - 1, int(math.floor(gz)))
    fx, fz = gx - i, gz - j
    a, b, cc, d = [int(v) for v in (vq[j, i], vq[j, i + 1], vq[j + 1, i], vq[j + 1, i + 1])]
    return 150 + .05 * ((a * (1 - fx) + b * fx) * (1 - fz) + (cc * (1 - fx) + d * fx) * fz)


PTS = {   # WGS84 (lat, lon): zastávky PID GTFS / body na Vltavě, úroveň, s jakou se porovnává
    'Točná': (49.972801, 14.431801, 3),
    'Vltava u Modřan': ('w', -1500, -2100, 3),   # hladina u Modřan (svět. souřadnice, L1 tu má ~189,4 m)
    'Modřany (nádraží)': (50.004581, 14.403307, 3),
    'Petřín': (50.081982, 14.396581, 1),
    'Pražský hrad': (50.093315, 14.397963, 1),
}


def wait_idle(pg, timeout=240):
    t0 = time.time()
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", timeout)
    frames(pg, 3)
    wait_js(pg, "window.__w2.idle()", timeout)
    return time.time() - t0


def stats(pg):
    return pg.evaluate("()=>{const s=window.__w2.stats;return JSON.parse(JSON.stringify(s))}")


def magenta(png):
    im = Image.open(io.BytesIO(png)).convert('RGB')
    n = 0
    for r, g, b in (im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata()):
        if r > 200 and g < 70 and b > 200:
            n += 1
    return n, im.size[0] * im.size[1]


def run():
    global ok
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': W, 'height': HH})
        pg = ctx.new_page()
        pg.set_default_timeout(240000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','%s')" % QL + "}catch(e){}")
        pg.route(BASE + '**', smoke.serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
        t0 = time.time()
        pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')

        # 1) start
        print('1) start režimu mapy')
        wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready", 120)
        check(pg.evaluate("document.body.classList.contains('w2on')&&document.getElementById('modal').className==='hide'"), 'režim mapy je zapnutý, menu skryté')
        wait_js(pg, "window.__w2.stats.lod&&window.__w2.stats.lod.L0.loaded>=%d" % len(json.load(open(os.path.join(TER, 'manifest.json')))['levels']['L0']['tiles']), 240)
        dt = wait_idle(pg)
        st = stats(pg)
        print('  první obraz s celým L0 za %.1f s od načtení stránky (SwiftShader), V1 %s, V2 %s' % (time.time() - t0, st['lod']['V1'], st['lod']['V2']))
        riv = pg.evaluate("()=>window.__w2.river||null")
        print('  hladina Vltavy po pásech 640 m (z = -25600 + 640 k), každý 4.:', riv and [round(v, 1) for v in riv[::4]])
        check(bool(riv) and 186 < riv[36] < 191 and 170 < riv[4] < 176, 'profil hladiny Vltavy: u Modřan %.1f m, na severu %.1f m' % ((riv or [0] * 64)[36], (riv or [0] * 64)[4]))
        check(st['lod']['V2']['loaded'] > 0 and st['lod']['V1']['loaded'] > 0 and st['fail'] == 0, 'virtuální úrovně V1/V2 složené, žádná dlaždice neselhala')

        # 2) výšky
        print('2) W2.heightAt proti Pythonu')
        for name, pt in PTS.items():
            if pt[0] == 'w':
                x, z, lod = float(pt[1]), float(pt[2]), pt[3]
            else:
                la, lo, lod = pt
                x, z = [float(v) for v in crs.lonlat_to_world(lo, la)]
            bb = [x - 50, z - 50, x + 50, z + 50]
            pg.evaluate("([bb,l])=>window.__w2.ensure(bb,l)", [bb, lod])
            r = pg.evaluate("([x,z,l])=>({lod:window.__w2.heightAtLod(x,z,l),best:window.__w2.heightAt(x,z)})", [x, z, lod])
            ref = py_height(lod, x, z)
            good = ref is not None and r['lod'] is not None and abs(r['lod'] - ref) < 1e-3 and abs(r['best'] - ref) < 1e-3
            check(good, '%s (x %.0f, z %.0f, L%d): JS %.3f m, Python %.3f m' % (name, x, z, lod, r['lod'] or float('nan'), ref or float('nan')))
        r = pg.evaluate("()=>window.__w2.heightAt(1e6,1e6)")
        check(r is None or r != r, 'mimo data: heightAt = NaN')
        pg.evaluate("()=>window.__w2.unpin()")

        # 3) snímky a rozpočet
        print('3) snímky a rozpočet (%s: ≤ %d draw callů, ≤ %.1f M trojúhelníků terénu)' % (QL, BUD[0], BUD[1] / 1e6))
        views = [(800, -600, -200), (5000, -500, -1000), (30000, 2500, -7500)]
        pitches = [30, 60, 90] if not QUICK else [30, 90]
        for dist, x, z in views:
            for pt in pitches:
                pg.evaluate("([x,z,d,p])=>window.__game.camSet(x,z,d,0.35,p*Math.PI/180)", [x, z, dist, pt])
                frames(pg, 2)
                tl = wait_idle(pg)
                frames(pg, 2)
                s = stats(pg)
                pg.screenshot(path=os.path.join(OUT, '%sv%d_p%d.jpg' % ('' if QL == 'high' else QL + '_', dist, pt)), type='jpeg', quality=82)
                lods = ' '.join('%s %d/%d' % (k, v['vis'], v['loaded']) for k, v in s['lod'].items())
                PERF.append((dist, pt, s['calls'], s['tris'], s['glCalls'], s['glTris'], s['cacheMB'], s['tau'], tl))
                print('  VÝKON výška %5d m náklon %2d°: terén %3d draw callů %.2f M trojúh., celkem %3d / %.2f M, cache %.1f MB, práh %.2f px, dočteno za %.1f s | %s'
                      % (dist, pt, s['calls'], s['tris'] / 1e6, s['glCalls'], s['glTris'] / 1e6, s['cacheMB'], s['tau'], tl, lods))
                ok &= s['calls'] <= BUD[0] and s['tris'] <= BUD[1]
                if not (s['calls'] <= BUD[0] and s['tris'] <= BUD[1]):
                    print('  SELHALO rozpočet')
        pg.evaluate("()=>window.dispatchEvent(new KeyboardEvent('keydown',{code:'Backquote',bubbles:true}))")
        frames(pg, 20)
        check(pg.evaluate("document.body.classList.contains('w2dbg')&&document.getElementById('w2dbg').textContent.indexOf('draw call')>0"), 'ladicí panel (klávesa `) ukazuje počty')
        pg.screenshot(path=os.path.join(OUT, 'ladeni_%s.jpg' % QL), type='jpeg', quality=82)
        s = stats(pg)
        print('  VÝKON dlaždice: worker (fetch+dekód+normály+chyby) ø %.1f ms / max %.1f ms, nahrání na GPU ø %.2f / max %.2f ms, postaveno %d, vystěhováno %d'
              % (s['workerMsAvg'], s['workerMsMax'], s['uploadMsAvg'], s['uploadMsMax'], s['built'], s['evicted']))
        mem = pg.evaluate("()=>performance.memory?Math.round(performance.memory.usedJSHeapSize/1048576):-1")
        print('  VÝKON JS heap %d MB, cache dlaždic %.1f MB' % (mem, s['cacheMB']))

        # 4) trhliny
        print('4) trhliny nad hranicemi LOD (pozadí magenta, bez oblohy, roviny a postu)')
        post0 = pg.evaluate("()=>window.__game.postOn")
        pg.evaluate("()=>{window.__game.setPost(false);window.__w2.debugBg(0xff00ff);document.body.classList.remove('w2dbg');document.getElementById('w2ui').style.visibility='hidden';}")
        spots = [('L3_L1', 4480, 0, 1400, 90), ('L3_L1_sikmo', 4480, -900, 1400, 45), ('L1_L0', 9000, -12000, 4000, 90), ('celek', 2500, -7500, 9000, 90)]
        for name, x, z, dist, pt in spots:
            pg.evaluate("([x,z,d,p])=>window.__game.camSet(x,z,d,0.2,p*Math.PI/180)", [x, z, dist, pt])
            frames(pg, 2)
            wait_idle(pg)
            frames(pg, 2)
            png = pg.screenshot(type='png')
            open(os.path.join(OUT, 'trhliny_%s.png' % name), 'wb').write(png)
            n, tot = magenta(png)
            lods = ' '.join('%s %d' % (k, v['vis']) for k, v in stats(pg)['lod'].items())
            check(n <= tot * 2e-5, 'trhliny %s: %d pixelů pozadí z %d (%s)' % (name, n, tot, lods))
        pg.evaluate("([p])=>{window.__w2.debugBg(null);window.__game.setPost(p);document.getElementById('w2ui').style.visibility='';}", [post0])

        # 5) přechod do menu a bitvy
        print('5) mapa → menu → rychlá bitva')
        pg.evaluate("()=>document.getElementById('w2back').click()")
        frames(pg, 2)
        check(pg.evaluate("!window.__w2.on&&document.getElementById('modal').className!=='hide'&&!document.body.classList.contains('w2on')"), 'Zpět do menu: menu je vidět, mapa vypnutá')
        wait_js(pg, "document.getElementById('go').disabled===false", 240)
        pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
        wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
        frames(pg, 3)
        c = pg.evaluate("()=>{const c=window.__game.cam;return {d:c.dist,x:c.x,far:window.__dbg.camera.far}}")
        check(c['far'] <= 30000, 'bitva běží, kamera bitvy (far %d m, DMAX zpět)' % c['far'])
        pg.screenshot(path=os.path.join(OUT, 'bitva_po_mape.jpg'), type='jpeg', quality=75)
        b.close()
    print('chyby v konzoli:', errs[:5])
    ok &= not errs


def main():
    if not os.path.exists(os.path.join(TER, 'manifest.json')):
        print('chybí beta2/data/terrain (vyrob pipeline/build/terrain.py)')
        sys.exit(1)
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
