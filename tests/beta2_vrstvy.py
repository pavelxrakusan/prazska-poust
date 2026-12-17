"""Beta2: vrstvy Mapy Prahy – budovy RÚIAN, OSM (silnice, voda, plochy), stromy (beta2/js/33-svet-budovy.js, 34-svet-vrstvy.js,
js/workers/vector-worker.js, mechanismus vrstev W2 v 32-svet.js). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_vrstvy.py [--q high|mid|low] [--quick]

Kontroly:
  1. #mapa spustí vrstvy (budovy, osm, stromy), manifesty se načtou, v konzoli žádná chyba;
  2. pohledy Modřany 800 m/30°, Staré Město 600 m/45°, Staré Město shora 1500 m, celá Praha 30 km: po dočtení jsou všechny dlaždice budov
     v pohledu, které mají být geometrií, postavené a počet budov = manifest; rozpočet celého snímku (high ≤ 250 draw callů, ≤ 8 M trojúhelníků,
     mid/low poloviční/čtvrtinový); řádky VÝKON;
  3. výběr budovy klikem (syntetické pointer události na plátně, pohled shora nad bodem uvnitř půdorysu) vrátí stejný záznam jako Python
     (pipeline/build/bld_io.decode_tile): kód RÚIAN, č. p., využití, podlaží, rok, byty, okap a hřeben; panel #w2info je vidět;
  4. snímky do tests/out/beta2_vrstvy/ (Staré Město shora a z 45°, Modřany panely, Točná rodinné domy, Karlův most, Vltava, celá Praha);
  5. přechod mapa → menu → rychlá bitva funguje.
"""
import os, sys, json, time, math
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += "camSet:camSet,get cam(){return cam},setPost:setPost,get postOn(){return postOn},"
from smoke import BASE, ROOT, TEST, wait_js
sys.path.insert(0, ROOT)
from pipeline.build import bld_io   # noqa: E402
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'beta2_vrstvy')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'beta2', 'data')
QUICK = '--quick' in sys.argv
QL = sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'high'
BUD = {'high': (250, 8e6), 'mid': (150, 4e6), 'low': (80, 2e6)}[QL]
W, HH = 960, 600
errs = []
ok = True


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def wait_idle(pg, timeout=300):
    t0 = time.time()
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", timeout)
    for _ in range(3):   # vrstvy se rozhodují podle snímku: po dočtení ještě pár snímků a znovu čekat
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", timeout)
    return time.time() - t0


def cam(pg, x, z, d, pitch, yaw=0.35):
    pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, pitch])
    frames(pg, 2)
    return wait_idle(pg)


VIEWS = [   # jméno, x, z, výška kamery (m), náklon, yaw
    ('modrany_800_p30', -669, -1816, 800, 30, 0.35),
    ('stare_mesto_600_p45', 1194, -10990, 600, 45, 0.35),
    ('stare_mesto_shora_1500', 1194, -10990, 1500, 90, 0.0),
    ('praha_30km', 2500, -7500, 30000, 90, 0.0),
]
SHOTS = [
    ('modrany_panely', -700, -1820, 420, 38, 2.2),
    ('tocna_domy', 201, 1750, 360, 40, 0.6),
    ('karluv_most', 470, -10975, 330, 32, 1.75),
    ('vltava', 434, -9299, 1300, 38, 0.2),
    ('stare_mesto_zblizka', 1194, -10990, 260, 50, 0.9),
    ('praha_30km_p45', 2500, -2500, 22000, 45, 0.0),
]


def view_check(pg, name):
    """Budovy v pohledu: dlaždice, které chtějí geometrii, jsou postavené a mají všechny budovy z manifestu."""
    r = pg.evaluate("""()=>{const L=window.__w2b.layer;let need=0,built=0,bad=[],nb=0,nm=0;
      for(const k in L.T){const t=L.T[k];if(!t.vis||t.want<1)continue;need++;if(t.o&&t.sl>=1){built++;nb+=t.o.n;nm+=t.meta.n;if(t.o.n!==t.meta.n)bad.push(k);}else bad.push(k+':nepostavena');}
      return {need,built,nb,nm,bad,stats:window.__w2.layerStats(),s:JSON.parse(JSON.stringify(window.__w2.stats))};}""")
    check(r['need'] == r['built'] and not r['bad'] and r['nb'] == r['nm'],
          '%s: budovy v pohledu %d/%d dlaždic, %d budov (manifest %d) %s' % (name, r['built'], r['need'], r['nb'], r['nm'], r['bad'][:4]))
    return r


def pick_case(pg, tx, tz, choose, label):
    """Vybere budovu v Pythonu, klikne na ni shora a porovná záznam z panelu."""
    d = bld_io.decode_tile(open(os.path.join(DATA, 'buildings', 'L1', '%d_%d.bin' % (tx, tz)), 'rb').read())
    rec = d['rec']
    i = choose(rec)
    rings = d['rings'][i]

    def pip(x, z):
        ins = False
        for r in rings:
            n = len(r)
            for a in range(n):
                xi, zi = r[a]
                xj, zj = r[a - 1]
                if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
                    ins = not ins
        return ins
    # bod uvnitř, co nejdál od hran (mřížka 1 m v obálce)
    o = rings[0]
    x0, z0, x1, z1 = o[:, 0].min(), o[:, 1].min(), o[:, 0].max(), o[:, 1].max()
    best, bd = None, -1
    for gx in range(int(x0), int(x1) + 1):
        for gz in range(int(z0), int(z1) + 1):
            if not pip(gx + .5, gz + .5):
                continue
            dm = min(min(math.hypot(gx + .5 - p[0], gz + .5 - p[1]) for p in r) for r in rings)
            if dm > bd:
                bd, best = dm, (gx + .5, gz + .5)
    px, pz = best
    cam(pg, px, pz, 260, 90, 0.0)
    frames(pg, 3)
    got = pg.evaluate("""([w,h])=>{const c=document.getElementById('c');const o={bubbles:true,clientX:w/2,clientY:h/2,button:0,pointerId:7,isPrimary:true,pointerType:'mouse'};
      c.dispatchEvent(new PointerEvent('pointerdown',o));c.dispatchEvent(new PointerEvent('pointerup',o));
      return {r:window.__w2b.selected(),vis:document.getElementById('w2info').className!=='hide',txt:document.getElementById('w2infob').textContent};}""", [W, HH])
    r = got['r'] or {}
    exp = dict(kod=int(rec['kod'][i]), tel=d['tel'][i], vyuziti=int(rec['vyuziti'][i]), podlazi=int(rec['podlazi'][i]), rok=int(rec['rok'][i]),
               byty=None if int(rec['byty'][i]) == 65535 else int(rec['byty'][i]), eave=int(rec['eave'][i]) / 10, ridge=int(rec['ridge'][i]) / 10,
               roof=int(rec['roof'][i]), konstrukce=int(rec['konstrukce'][i]))
    same = all(r.get(k) == v for k, v in exp.items())
    check(same and got['vis'], '%s: výběr klikem (bod %.1f, %.1f, %.1f m od hrany) = kód %s, č. %s, podlaží %s, rok %s, okap %s m; Python %s'
          % (label, px, pz, bd, r.get('kod'), r.get('tel'), r.get('podlazi'), r.get('rok'), r.get('eave'), exp if not same else 'shodně'))
    return got


def run():
    global ok
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': W, 'height': HH})
        pg = ctx.new_page()
        pg.set_default_timeout(300000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','%s')" % QL + "}catch(e){}")
        pg.route(BASE + '**', smoke.serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' or (m.type == 'warning' and 'W2' in m.text) else None)
        t0 = time.time()
        pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')
        print('1) start a vrstvy')
        wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer&&window.__w2v.osm", 180)
        ids = pg.evaluate("()=>window.__w2.layers.map(l=>l.id)")
        check(set(ids) >= {'budovy', 'osm', 'stromy'}, 'vrstvy zaregistrované: %s' % ids)
        src = pg.evaluate("()=>document.getElementById('w2src').textContent")
        check('RÚIAN' in src and 'OpenStreetMap' in src and 'IPR' in src and 'DMR 5G' in src, 'atribuce v liště: %s' % src)
        pg.evaluate("()=>{document.getElementById('w2ui').style.visibility='hidden'}")

        print('2) pohledy a rozpočet (%s: ≤ %d draw callů, ≤ %.0f M trojúhelníků)' % (QL, BUD[0], BUD[1] / 1e6))
        for name, x, z, dist, pt, yaw in VIEWS:
            tl = cam(pg, x, z, dist, pt, yaw)
            frames(pg, 3)
            pg.screenshot(path=os.path.join(OUT, '%s%s.jpg' % ('' if QL == 'high' else QL + '_', name)), type='jpeg', quality=85)
            r = view_check(pg, name)
            s, ls = r['s'], r['stats']
            print('  VÝKON %-24s celkem %3d draw callů %.2f M trojúh. | terén %d/%.2f M | %s | CPU snímek %.1f ms, dočteno za %.0f s'
                  % (name, s['glCalls'], s['glTris'] / 1e6, s['calls'], s['tris'] / 1e6,
                     ', '.join('%s %d dc %.2f M (%d/%d dl., %d MB)' % (k, v['calls'], v['tris'] / 1e6, v['shown'], v['built'], v['mem']) for k, v in ls.items()), s['ms'], tl))
            check(s['glCalls'] <= BUD[0] and s['glTris'] <= BUD[1], '%s: rozpočet %d ≤ %d draw callů, %.2f ≤ %.0f M' % (name, s['glCalls'], BUD[0], s['glTris'] / 1e6, BUD[1] / 1e6))
        vs = pg.evaluate("()=>window.__w2.vstats")
        print('  VÝKON vrstvy: %d úloh, worker ø %.0f ms / max %.0f ms, stavba na hlavním vlákně ø %.2f / max %.2f ms'
              % (vs['jobs'], vs['wms'] / max(1, vs['jobs']), vs['wmax'], vs['ams'] / max(1, vs['jobs']), vs['amax']))
        check(vs['amax'] < 25 and vs['fail'] == 0, 'stavba dlaždice na hlavním vlákně max %.1f ms, selhalo %d' % (vs['amax'], vs['fail']))
        mem = pg.evaluate("()=>performance.memory?Math.round(performance.memory.usedJSHeapSize/1048576):-1")
        print('  VÝKON JS heap %d MB' % mem)

        print('3) výběr budovy')
        pick_case(pg, 0, -9, lambda rec: int(max(range(len(rec)), key=lambda i: (rec['area'][i] if rec['ring_count'][i] == 1 and rec['podlazi'][i] > 0 else 0))), 'Staré Město, největší budova')
        pick_case(pg, -1, -2, lambda rec: int(max(range(len(rec)), key=lambda i: (int(rec['podlazi'][i]) * 100000 + int(rec['area'][i])) if rec['konstrukce'][i] in (4, 41) else -1)), 'Modřany, panelák')
        pg.evaluate("()=>{document.getElementById('w2ui').style.visibility=''}")
        frames(pg, 3)
        pg.screenshot(path=os.path.join(OUT, 'vyber_panelak.jpg'), type='jpeg', quality=85)
        pg.evaluate("()=>{document.getElementById('w2ui').style.visibility='hidden';document.getElementById('w2infox').click()}")
        check(pg.evaluate("()=>window.__w2b.selected()===null&&document.getElementById('w2info').className==='hide'"), 'zavření panelu zruší výběr')

        if not QUICK:
            print('4) snímky')
            for name, x, z, dist, pt, yaw in SHOTS:
                tl = cam(pg, x, z, dist, pt, yaw)
                frames(pg, 3)
                pg.screenshot(path=os.path.join(OUT, '%s%s.jpg' % ('' if QL == 'high' else QL + '_', name)), type='jpeg', quality=85)
                s = pg.evaluate("()=>window.__w2.stats")
                print('  snímek %-22s %3d draw callů %.2f M trojúh., dočteno za %.0f s' % (name, s['glCalls'], s['glTris'] / 1e6, tl))

        print('5) mapa → menu → rychlá bitva')
        pg.evaluate("()=>{document.getElementById('w2ui').style.visibility='';document.getElementById('w2back').click()}")
        frames(pg, 2)
        check(pg.evaluate("!window.__w2.on&&document.getElementById('modal').className!=='hide'&&document.getElementById('w2info').offsetParent===null"), 'Zpět do menu: mapa vypnutá, panel budovy skrytý')
        wait_js(pg, "document.getElementById('go').disabled===false", 240)
        pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
        wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
        frames(pg, 3)
        check(pg.evaluate("()=>window.__dbg.camera.far<=30000"), 'bitva běží')
        pg.screenshot(path=os.path.join(OUT, 'bitva_po_mape.jpg'), type='jpeg', quality=75)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', errs[:6])
    ok &= not errs


def main():
    for d in ('terrain', 'buildings', 'osm', 'trees'):
        if not os.path.exists(os.path.join(DATA, d, 'manifest.json')):
            print('chybí beta2/data/%s (vyrob pipeline)' % d)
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
