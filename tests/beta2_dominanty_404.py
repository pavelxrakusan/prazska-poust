"""Beta2: výpadek jednoho modelu dominanty (404) nesmí rozbít Mapu Prahy.
Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_dominanty_404.py [id_dominanty]

(výchozí id = tyn). Soubor data/landmarks/<id>.glbz vrací 404 (page.route). Kontroly:
  1. model je ve stavu st 3 (selhal), stats.fail >= 1;
  2. všechny dlaždice budov W2 v obálce modelu existují v LOD >= 1 (t.o), tileReady na model nečeká donekonečna;
  3. budovy RÚIAN z replaces_ruian jsou v geometrii dlaždic (rec.kod) a nejsou vynechané (o.skip), ani v api.skip (žádná díra);
  4. v konzoli jen očekávané hlášky (404 a varování 'Dominanty: model <id> se nenačetl').
Snímek: tests/out/beta2_dominanty/selhani_<id>.jpg
"""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'beta2_dominanty')
os.makedirs(OUT, exist_ok=True)
MAN = json.load(open(os.path.join(ROOT, 'data', 'landmarks', 'manifest.json'), encoding='utf-8'))
LM = {d['id']: d for d in MAN['landmarks']}
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
LID = ARGS[0] if ARGS else 'tyn'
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
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", timeout)
    for _ in range(3):
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", timeout)


def expected(kind, text):
    return ('GL Driver Message' in text) or ('404' in text) or ('Dominanty: model ' in text and ' se nenačetl' in text)


def run():
    L = LM[LID]
    fail_file = '/' + L['file']
    hits = []

    def serve(route):
        if urlpath(route).endswith('/landmarks' + fail_file):
            hits.append(route.request.url)
            return route.fulfill(status=404, body='not found')
        return smoke.serve(route)

    def urlpath(route):
        from urllib.parse import urlparse, unquote
        return unquote(urlparse(route.request.url).path)

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': W, 'height': HH})
        pg = ctx.new_page()
        pg.set_default_timeout(300000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
        pg.route(BASE + '**', serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type in ('error', 'warning') else None)
        pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')
        print('Mapa Prahy, 404 pro %s (%s)' % (LID, L['file']))
        wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer&&window.__w2lm&&window.__w2lm.settled()", 180)
        wait_idle(pg)
        ox, oz = L['origin'][0], L['origin'][2]
        bb = L['bbox_local']
        for _ in range(2):   # první pohyb přepíše start režimu
            pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)",
                        [ox + (bb[0][0] + bb[1][0]) / 2, oz + (bb[0][2] + bb[1][2]) / 2, 450, math.pi / 4, 30])
            frames(pg, 2)
            wait_idle(pg)
        # dlaždice L1 (1280 m) zasahující do obálky modelu (světové souřadnice)
        tiles = []
        for tx in range(int(math.floor((ox + bb[0][0]) / 1280)), int(math.floor((ox + bb[1][0]) / 1280)) + 1):
            for tz in range(int(math.floor((oz + bb[0][2]) / 1280)), int(math.floor((oz + bb[1][2]) / 1280)) + 1):
                tiles.append('%d_%d' % (tx, tz))
        wait_js(pg, "(()=>{const L=window.__w2lm.byId(%s);const T=window.__w2b.layer.T;return L&&L.st===3&&%s.every(k=>T[k]&&T[k].o);})()"
                % (json.dumps(LID), json.dumps(tiles)), 240)
        frames(pg, 3)
        wait_idle(pg)
        r = pg.evaluate("""([id,tiles,rep])=>{const A=window.__w2lm,L=A.byId(id),T=window.__w2b.layer.T,S=new Set(A.skip),R=new Set(rep);
          const t=tiles.map(k=>{const o=T[k]&&T[k].o;let found=0,skipped=0;
            if(o)for(let i=0;i<o.n;i++){if(R.has(o.rec.kod[i])){found++;if(o.skip&&o.skip[i])skipped++;}}
            return {k:k,built:!!o,found:found,skipped:skipped};});
          return {st:L.st,fail:A.stats.fail,loaded:A.stats.loaded,t:t,skipHas:rep.filter(k=>S.has(k)).length,vis:A.vis(0)[L.i]+A.vis(1)[L.i]};}""",
                        [LID, tiles, L['replaces_ruian']])
        print('  stav: %s' % json.dumps(r, ensure_ascii=False))
        check(len(hits) >= 1, 'požadavek na %s dostal 404 (%dx)' % (L['file'], len(hits)))
        check(r['st'] == 3 and r['fail'] >= 1, 'model %s ve stavu 3 (selhal), stats.fail=%d' % (LID, r['fail']))
        check(r['vis'] == 0, 'selhaný model se nekreslí')
        check(all(q['built'] for q in r['t']), 'dlaždice budov v obálce modelu postavené v LOD >= 1: %s' % [q['k'] for q in r['t']])
        found = sum(q['found'] for q in r['t'])
        skipped = sum(q['skipped'] for q in r['t'])
        check(found > 0 and skipped == 0 and r['skipHas'] == 0,
              'budovy RÚIAN z replaces_ruian (%d z %d) jsou v geometrii dlaždic, nevynechané (skip %d, api.skip %d)'
              % (found, len(L['replaces_ruian']), skipped, r['skipHas']))
        pg.screenshot(path=os.path.join(OUT, 'selhani_%s.jpg' % LID), type='jpeg', quality=85)
        ctx.close()
        b.close()
    bad = [e for e in errs if not expected(*e.split(': ', 1))]
    print('konzole: %d zpráv, neočekávaných %d' % (len(errs), len(bad)))
    for e in bad[:8]:
        print('   ', e[:300])
    check(not bad, 'v konzoli jen očekávané hlášky (404, varování o nenačteném modelu)')


def main():
    if LID not in LM:
        print('neznámé id dominanty:', LID)
        sys.exit(1)
    for d in ('terrain', 'buildings', 'osm', 'landmarks'):
        if not os.path.exists(os.path.join(ROOT, 'data', d, 'manifest.json')):
            print('chybí data/%s (vyrob pipeline)' % d)
            sys.exit(1)
    smoke.EXTRA += "camSet:camSet,"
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
