"""Beta2: střechy z 3D modelu budov IPR Praha (data/buildings/ipr, PIR1, worker bldGeomIpr, v13.14). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_ipr.py [--quick] [--no-shots] [--shots-only] [--only bitva|mapa]

Kontroly:
  a) výsek Staré Město, high i mid: aspoň 3 000 budov se střechou IPR (MAP2.stats.ipr), výkon snímku s IPR a bez (window.__noIpr);
  b) stateHash po 600 tikách stejný se střechami IPR i s window.__noIpr (stejné semínko);
  c) low nestáhne nic z data/buildings/ipr/ (ani manifest);
  d) dlaždice IPR vrací chybu (route abort): hra běží bez chyb, budovy mají dnešní střechy;
  e) zničení budovy se střechou IPR: všechny vrcholy budovy (i střecha) skončí u paty, bez chyb;
  f) žádné chyby v konzoli;
  g) snímky tests/out/ipr/<pohled>_{po,pred}.jpg („pred“ = window.__noIpr): Staroměstské náměstí, Malá Strana z výšky, ulice se štíty zblízka,
     Mapa Prahy nad centrem.
--quick: jen a (high) a b; --no-shots: a–f bez snímků; --shots-only: jen snímky (g).
"""
import os, sys, json, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'ipr')
os.makedirs(OUT, exist_ok=True)
W, HH = 1280, 760
QUICK = '--quick' in sys.argv
SHOTS_ONLY = '--shots-only' in sys.argv
NO_SHOTS = '--no-shots' in sys.argv
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
STMESTO = [1192, -10992, 2000]
ok = True
errs = []


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg, flush=True)
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def new_page(b, q, tag, noipr=False, abort=False, seed=None, reqs=None):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script(smoke.GL_COUNTER_JS)   # draw cally a trojúhelníky všech průchodů snímku (window.__fi.last)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % q)
    if noipr:
        pg.add_init_script("window.__noIpr=true")
    if seed:
        pg.add_init_script("window.__simSeed=%d" % seed)
    pg.on('pageerror', lambda e: errs.append('%s pageerror: %s' % (tag, e)))
    pg.on('console', lambda m: errs.append('%s console.error: %s' % (tag, m.text)) if m.type == 'error' else None)
    if reqs is not None:
        pg.on('request', lambda r: reqs.append(r.url) if 'buildings/ipr/' in r.url else None)
    pg.route(BASE + '**', smoke.serve)
    if abort:   # později registrovaná trasa má přednost
        pg.route(BASE + 'data/buildings/ipr/L1/**', lambda r: r.abort())
    return ctx, pg


def open_battle(b, q, noipr=False, abort=False, seed=None, reqs=None):
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': STMESTO, 'ws': 'stmesto'}
    tag = 'stmesto/%s%s%s' % (q, '/bez' if noipr else '', '/404' if abort else '')
    ctx, pg = new_page(b, q, tag, noipr, abort, seed, reqs)
    pg.goto(BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt, separators=(',', ':'))))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
    pg.evaluate("()=>{window.__game.paused=true}")
    return ctx, pg


def hide_ui(pg):
    pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")


STATS = "()=>{const s=MAP2.stats.ipr,B=MAP2.B;let n=0;if(B.ipB)for(let i=0;i<B.ipB.length;i++)n+=B.ipB[i];return {ipr:s,nb:n,wms:MAP2.stats.workerMs,tris:B.idx.length/3};}"


def perf(pg):
    # stejný pohled (kamera nad Staroměstským náměstím, herní výška), minimum ze 3 snímků
    pg.evaluate("a=>{const g=window.__game;g.camSet(a[0]-WOX,a[1]-WOZ,420,0.35,0.9);}", [1174, -10993])
    frames(pg, 4)
    best = None
    for _ in range(3):
        frames(pg, 1)
        c = pg.evaluate("()=>{const l=window.__fi&&window.__fi.last;return l?{calls:l.calls,tris:l.tris}:{calls:0,tris:0};}")
        if best is None or c['tris'] < best['tris']:
            best = c
    return best


# světové body (W2): Staroměstské nám., Malostranské nám., Celetná (štíty), Týnská
SPOTS = {'staromestske': [1174, -10993], 'mala_strana': [-60, -11000], 'celetna': [1420, -10960]}
VIEWS = [('staromestske', 420, 0.35, 0.9), ('staromestske_blizko', 160, 0.35, 0.62), ('mala_strana_vyska', 650, 2.6, 0.75),
         ('celetna_nad', 120, 4.0, 0.7)]
# ulice se štíty zblízka: nejbližší úsek ulice (MAPD.r, ne tunel) k bodu, kamera nízko podél ulice
STREET_JS = """(p)=>{const x0=p[0]-WOX,z0=p[1]-WOZ;let best=null,bd=1e18;for(const r of MAPD.r){if(r[1]===2||r[0]>4)continue;const q=r[2];
  for(let k=2;k<q.length;k+=2){const ax=q[k-2],az=q[k-1],bx=q[k],bz=q[k+1],L=Math.hypot(bx-ax,bz-az);if(L<12)continue;const mx=(ax+bx)/2,mz=(az+bz)/2,d=Math.hypot(mx-x0,mz-z0);
    if(d<bd){bd=d;best=[mx,mz,Math.atan2(-(bx-ax),-(bz-az))];}}}return best;}"""


def shots_battle(b):
    for noipr in (False, True):
        ctx, pg = open_battle(b, 'high', noipr)
        wait_js(pg, "Object.values(window.__unitGlb||{}).every(v=>v!=='loading')", 180)
        hide_ui(pg)
        for name, d, yaw, pitch in VIEWS:
            key = name.split('_')[0] if not name.startswith('mala') else 'mala_strana'
            p = SPOTS[key]
            pg.evaluate("a=>{const g=window.__game;g.time=400;g.camSet(a[0]-WOX,a[1]-WOZ,a[2],a[3],a[4]);g.step(0.05,2);}", [p[0], p[1], d, yaw, pitch])
            pg.wait_for_timeout(1200)
            frames(pg, 6)
            pg.screenshot(path=os.path.join(OUT, '%s_%s.jpg' % (name, 'pred' if noipr else 'po')), type='jpeg', quality=88)
            print('  snímek', name, 'pred' if noipr else 'po', flush=True)
        for name, p in (('celetna_stity', SPOTS['celetna']), ('karlova_stity', [820, -10890])):
            st = pg.evaluate(STREET_JS, p)
            if not st:
                print('  ulice u', name, 'nenalezena', flush=True)
                continue
            pg.evaluate("a=>{const g=window.__game;g.camSet(a[0],a[1],80,a[2],0.5);g.step(0.05,2);}", st)
            pg.wait_for_timeout(1200)
            frames(pg, 6)
            pg.screenshot(path=os.path.join(OUT, '%s_%s.jpg' % (name, 'pred' if noipr else 'po')), type='jpeg', quality=88)
            print('  snímek', name, 'pred' if noipr else 'po', [round(v, 2) for v in st], flush=True)
        ctx.close()


def wait_w2(pg, timeout=300):
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", timeout)
    for _ in range(3):
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", timeout)


def mapa(b):
    res = {}
    for noipr in (False, True):
        ctx, pg = new_page(b, 'high', 'mapa' + ('/bez' if noipr else ''), noipr)
        pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')
        wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b&&window.__w2b.layer", 300)
        wait_w2(pg)
        hide_ui(pg)
        for name, x, z, d, pitch, yaw in (('mapa_centrum', 1000, -10800, 900, 32, 0.5), ('mapa_staromestske', 1174, -10993, 380, 28, 0.9)):
            for _ in range(2):
                pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, pitch])
                frames(pg, 2)
                wait_w2(pg)
            r = pg.evaluate("()=>{const o=window.__w2b.ipr;let b=0,t=0,n=0;for(const k in o){b+=o[k].b;t+=o[k].tris;n++;}return {tiles:n,b:b,tris:t,calls:window.__w2.stats.glCalls,glTris:window.__w2.stats.glTris};}")
            res[(name, noipr)] = r
            print('  Mapa Prahy', name, 'bez IPR' if noipr else 's IPR', json.dumps(r), flush=True)
            if not NO_SHOTS:
                pg.screenshot(path=os.path.join(OUT, '%s_%s.jpg' % (name, 'pred' if noipr else 'po')), type='jpeg', quality=88)
        ctx.close()
    r = res[('mapa_staromestske', False)]
    check(r['b'] >= 500, 'Mapa Prahy nad centrem: střechy IPR v plné LOD (%d budov v %d dlaždicích)' % (r['b'], r['tiles']))
    check(res[('mapa_staromestske', True)]['b'] == 0, 'Mapa Prahy s window.__noIpr: bez střech IPR')


def bitva(b):
    global ok
    if not SHOTS_ONLY:
        print('a) Staré Město: budovy se střechou IPR, výkon s IPR a bez')
        for q in (('high',) if QUICK else ('high', 'mid')):
            row = {}
            for noipr in (False, True):
                ctx, pg = open_battle(b, q, noipr)
                wait_js(pg, "Object.values(window.__unitGlb||{}).every(v=>v!=='loading')", 180)
                s = pg.evaluate(STATS)
                c = perf(pg)
                row[noipr] = (s, c)
                print('   %s %s' % (q, 'bez IPR' if noipr else 's IPR'), json.dumps(s), 'snímek:', json.dumps(c), flush=True)
                ctx.close()
            s, c = row[False]
            check(s['nb'] >= 3000 and s['ipr'] and s['ipr']['b'] == s['nb'], '%s: %d budov se střechou IPR (trojúhelníky IPR %d, odmítnuté %d, worker IPR %d ms, načtení %d ms)'
                  % (q, s['nb'], s['ipr']['tris'] if s['ipr'] else 0, s['ipr']['bad'] if s['ipr'] else -1, s['ipr']['ms'] if s['ipr'] else 0, s['ipr']['loadMs'] if s['ipr'] else 0))
            check(row[True][0]['nb'] == 0, '%s: window.__noIpr vypne střechy IPR' % q)
            c0 = row[True][1]
            print('   %s výkon: draw cally %d → %d, trojúhelníky %d → %d (%+.1f %%), budovy %d → %d trojúhelníků, worker %d → %d ms'
                  % (q, c0['calls'], c['calls'], c0['tris'], c['tris'], 100.0 * (c['tris'] - c0['tris']) / max(1, c0['tris']), row[True][0]['tris'], s['tris'], row[True][0]['wms'], s['wms']), flush=True)
            check(c['calls'] <= c0['calls'] + 2, '%s: draw cally beze změny nebo nejvýš +2 (%d → %d)' % (q, c0['calls'], c['calls']))

        print('b) stateHash se střechami IPR a bez nich (Staré Město, high, 600 tiků)')
        hs = []
        for noipr in (False, True):
            ctx, pg = open_battle(b, 'high', noipr, seed=424242)
            wait_js(pg, "Object.values(window.__unitGlb||{}).every(v=>v!=='loading')&&Object.values(window.__envGlb||{}).every(v=>v!=='loading')", 180)
            hs.append(pg.evaluate("()=>{const s=MAP2.stats.ipr;window.__game.step(0.1,600);return {h:String(window.__game.stateHash()),t:window.__game.tickNo,b:s?s.b:0}}"))
            ctx.close()
        print('  ', hs, flush=True)
        check(hs[0]['b'] > 0 and hs[1]['b'] == 0, 'střechy IPR zapnuté / vypnuté podle window.__noIpr')
        check(hs[0]['h'] == hs[1]['h'] and hs[0]['t'] == hs[1]['t'], 'stateHash stejný se střechami IPR i bez nich (%s)' % hs[0]['h'])
        if QUICK:
            return

        print('c) low: nic z data/buildings/ipr/')
        reqs = []
        ctx, pg = open_battle(b, 'low', reqs=reqs)
        s = pg.evaluate(STATS)
        ctx.close()
        check(not reqs and s['nb'] == 0, 'low: žádný požadavek na data/buildings/ipr/ (%d), budov se střechou IPR %d' % (len(reqs), s['nb']))

        print('d) dlaždice IPR selžou (route abort)')
        n0 = len(errs)
        ctx, pg = open_battle(b, 'high', abort=True)
        s = pg.evaluate(STATS)
        pg.evaluate("()=>{window.__game.step(0.1,60);}")
        frames(pg, 3)
        st = pg.evaluate("()=>window.__game.state")
        ctx.close()
        # abort vyvolá v Chromu hlášku net::ERR_FAILED u fetch ve workeru (console error sítě), to není chyba hry
        e404 = [e for e in errs[n0:] if 'ERR_FAILED' not in e and 'Failed to load resource' not in e]
        del errs[n0:]
        errs.extend(e404)
        check(s['nb'] == 0 and st == 'play' and not e404, 'bez dlaždic IPR: hra běží (%s), budovy bez střech IPR (%d), chyby %s' % (st, s['nb'], e404[:3]))

        print('e) zničení budovy se střechou IPR')
        ctx, pg = open_battle(b, 'high')
        i = pg.evaluate("""()=>{const B=MAP2.B,BI=window.__dbg.BINFO;let best=-1,ba=0;for(let k=0;k<BI.length;k++){const b=BI[k];if(b.ru===undefined||!B.ipB[b.ru]||b.lm!==undefined)continue;
          if(Math.hypot(b.x-(1174-WOX),b.z-(-10993-WOZ))<260&&b.area>ba&&b.area<2500){ba=b.area;best=k;}}return best;}""")
        r = None
        if i >= 0:
            r0 = pg.evaluate("(i)=>{const b=window.__dbg.BINFO[i],pa=window.__game.bpos;let mx=-1e9;for(let v=b.v0;v<b.v1;v++)mx=Math.max(mx,pa[v*3+1]);return {mx,base:b.base,n:b.v1-b.v0};}", i)
            pg.evaluate("(i)=>{const b=window.__dbg.BINFO[i];window.__dbg.osmDamage(b,1e7);}", i)
            pg.evaluate("(i)=>{const g=window.__game;for(let k=0;k<90&&!window.__dbg.BINFO[i].rubble;k++)g.updateCollapse(1/30);}", i)
            frames(pg, 3)
            r = pg.evaluate("(i)=>{const b=window.__dbg.BINFO[i],pa=window.__game.bpos;let mx=-1e9;for(let v=b.v0;v<b.v1;v++)mx=Math.max(mx,pa[v*3+1]);return {mx,base:b.base,dead:b.dead,rubble:!!b.rubble};}", i)
            print('   budova', i, r0, '→', r, flush=True)
        ctx.close()
        check(r is not None and r['dead'] and r['mx'] <= r['base'] + 0.5, 'zničená budova se střechou IPR spadla celá (nejvyšší vrchol %.1f, pata %.1f)' % ((r or {}).get('mx', 0), (r or {}).get('base', 0)))

    if not NO_SHOTS:
        print('g) snímky bitvy')
        shots_battle(b)


def main():
    if not os.path.exists(os.path.join(ROOT, 'data', 'buildings', 'ipr', 'manifest.json')):
        print('chybí data/buildings/ipr')
        sys.exit(1)
    smoke.EXTRA += "camSet:camSet,updateCollapse:updateCollapse,get bpos(){return BMESH.geometry.attributes.position.array;},set time(v){time=v;},"
    smoke.build_test_copy()
    t0 = time.time()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=os.environ.get('CHROME_ARGS', '').split() or None)
            if ONLY in ('', 'bitva'):
                bitva(b)
            if ONLY in ('', 'mapa') and not QUICK:
                print('Mapa Prahy nad centrem')
                mapa(b)
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    bad = [e for e in errs if 'favicon' not in e]
    print('chyby v konzoli:', bad[:8])
    check(not bad, 'žádné chyby v konzoli')
    print('  celkem %.0f s' % (time.time() - t0))
    print('CELKEM:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
