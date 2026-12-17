"""Beta2: taktická bitva na nových datech (beta2/js/36-mapa2.js): DMR 5G 2 m, budovy RÚIAN + IPR, OSM, stromy IPR + OSM, okolí z W2.
Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_bitva.py [--quick]

Kontroly:
  1. výchozí výsek (Modřany/Točná): nová data (ne map.json), střed = převod LEGX domácího výseku, Letiště Točná uvnitř a jako sektor,
     budovy RÚIAN (záznam ru u každé budovy mapy), H(x, z) = DMR 5G (L3, Python tilefmt) ±0,1 m v kontrolních bodech mimo vodu;
  2. rychlá bitva: start, výběr budovy ukáže panel s údaji RÚIAN (kód sedí se záznamem), okolí výseku z W2 se vykreslí
     (draw cally okolí ≤ 60), řádky VÝKON (celý snímek: draw cally, trojúhelníky);
  3. Staré Město (#boot win): start, 60 s simulace bez NaN HP, budovy a sektory z dat;
  4. snímky do tests/out/beta2_bitva/, v konzoli žádná chyba.
"""
import os, sys, json, time, math, re
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
sys.path.insert(0, ROOT)
import gzip, struct   # noqa: E402  (dekodér .dem bez numpy: kontejner testů numpy nemá)
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'beta2_bitva')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'beta2', 'data')
QUICK = '--quick' in sys.argv
W, HH = 960, 600
LEGX = json.load(open(os.path.join(DATA, 'legacy_xform.json'), encoding='utf-8'))['quad']
errs = []
ok = True


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    ok &= bool(cond)


def legw(a, b):
    def P(c):
        return c[0] + c[1] * a + c[2] * b + c[3] * a * a + c[4] * a * b + c[5] * b * b
    return P(LEGX['x']), P(LEGX['z'])


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


_tiles = {}


def dmr(X, Z):
    """Výška DMR 5G (L3, 2 m) ve vzorku nejblíž světu (X, Z), stejně jako hra (float32)."""
    tx, tz = int(math.floor(X / 640)), int(math.floor(Z / 640))
    if (tx, tz) not in _tiles:
        _tiles[(tx, tz)] = dem(open(os.path.join(DATA, 'terrain', 'L3', '%d_%d.dem' % (tx, tz)), 'rb').read())
    h, m = _tiles[(tx, tz)]
    c, r = int(round((X - m['x0']) / m['step'])), int(round((Z - m['z0']) / m['step']))
    v = h[r * m['nx'] + c]
    return float('nan') if v == 65535 else struct.unpack('<f', struct.pack('<f', m['offset'] + v * m['quant']))[0]


def dem(blob):
    """Dlaždice PDT1 (pipeline/common/tilefmt.py): hlavička 40 B, zigzag rozdíly zleva (1. sloupec shora), bajtové roviny."""
    raw = gzip.decompress(blob) if blob[:2] == b'\x1f\x8b' else blob
    assert raw[:4] == b'PDT1'
    ver, lod, flags, _r, nx, nz, tx, tz, step, offset, quant, x0, z0 = struct.unpack('<BBBBHHiifffff', raw[4:40])
    body, n = raw[40:], nx * nz
    if flags & 1:
        zz = [body[k] | (body[n + k] << 8) for k in range(n)]
    else:
        zz = list(struct.unpack('<%dH' % n, body[:2 * n]))
    v, prev0 = [0] * n, 0
    for r in range(nz):
        acc = 0
        for c in range(nx):
            q = zz[r * nx + c]
            d = (q >> 1) ^ -(q & 1)
            if c == 0:
                prev0 = (prev0 + d) & 0xFFFF
                acc = prev0
            else:
                acc = (acc + d) & 0xFFFF
            v[r * nx + c] = acc
    return v, dict(nx=nx, nz=nz, step=step, offset=offset, quant=quant, x0=x0, z0=z0)


def boot_hash(win, extra=None):
    b = {'win': win, 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'auto': 1}
    b.update(extra or {})
    from urllib.parse import quote
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def perf(pg, label):
    s = pg.evaluate(smoke.FRAME_SAMPLES_JS)
    sm = s['samples']
    best = min(sm, key=lambda q: q['calls']) if sm else {'calls': -1, 'tris': -1}
    bs = pg.evaluate("()=>window.__w2.batStats()")
    print('  VÝKON %-28s celý snímek %3d draw callů %.2f M trojúh. | okolí W2: %s draw callů (terén %d, %s)'
          % (label, best['calls'], best['tris'] / 1e6, bs['calls'], bs['terCalls'],
             ', '.join('%s %d' % (k, v['calls']) for k, v in bs['layers'].items())))
    return best, bs


def run():
    global ok
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': W, 'height': HH})
        pg = ctx.new_page()
        pg.set_default_timeout(300000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script(smoke.GL_COUNTER_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
        req = []
        pg.on('request', lambda r: req.append(r.url))
        pg.route(BASE + '**', smoke.serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
        t0 = time.time()
        url = BASE + TEST.replace(os.sep, '/')
        print('1) výchozí výsek')
        pg.goto(url)
        wait_js(pg, "document.getElementById('go').disabled===false", 300)
        r = pg.evaluate("""()=>{const M=window.__map2,g=window.__game,B=window.__dbg.BINFO;
          return {on:M.on,ok:M.ok,err:M.err,stats:M.stats,sig:M.sig,WOX:g.WOX,WOZ:g.WOZ,HALF:(window.__dbg.HALF||window.__game.HALF||(window.__map2.B&&2000)),nb:B.length,ru:B.filter(b=>b.ru!==undefined).length,
            sect:g.SECTORS.map(s=>[s.name,s.x,s.z]),air:g.SECTORS.findIndex(s=>s.name==='Letiště Točná'),hs:(window.__heights||{}).sha}}""")
        print('  data:', json.dumps(r['stats'], ensure_ascii=False))
        check(r['on'] and r['ok'] and not r['err'], 'nová data načtená (%s)' % (r['err'] or r['sig']))
        check(not any(u.endswith('/map.json') or 'heights.json' in u for u in req), 'map.json ani heights.json se nestahují')
        hx, hz = legw(0, 0)
        check(abs(r['WOX'] - round(hx / 8) * 8) < 1 and abs(r['WOZ'] - round(hz / 8) * 8) < 1, 'střed výseku %s, %s = LEGX(0, 0) na 8 m' % (r['WOX'], r['WOZ']))
        ax, az = legw(268, 173)
        lx, lz = ax - r['WOX'], az - r['WOZ']
        check(abs(lx) < r['HALF'] - 300 and abs(lz) < r['HALF'] - 300 and r['air'] >= 0, 'Letiště Točná uvnitř (%.0f, %.0f), sektor %d z %d' % (lx, lz, r['air'], len(r['sect'])))
        check(r['nb'] > 3000 and r['ru'] == r['nb'], 'budovy RÚIAN v bitvě: %d (se záznamem %d)' % (r['nb'], r['ru']))
        check(re.fullmatch(re.escape(r['sig']) + r'\+z[0-9a-f]+\.[0-9a-f]+', r['hs'] or ''), 'otisk dat pro MP = manifesty + zóny a manifest dominant (%s)' % r['hs'])
        # H = DMR 5G v kontrolních bodech (vzorky 2 m); kde hra vyhloubila vodu, je H níž (ne výš)
        pts = [(x, z) for x in range(-1800, 1801, 450) for z in range(-1800, 1801, 450)]
        hv = pg.evaluate("p=>p.map(q=>window.__game.H(q[0],q[1]))", pts)
        d = [hv[i] - dmr(r['WOX'] + x, r['WOZ'] + z) for i, (x, z) in enumerate(pts)]
        same = sum(1 for v in d if abs(v) <= 0.1)
        carved = sum(1 for v in d if v < -0.1)
        check(max(d) <= 0.1 and same >= len(d) - 3 and same + carved == len(d), 'H = DMR 5G ±0,1 m: %d/%d bodů (vyhloubená voda %d, max odchylka %.3f m)' % (same, len(d), carved, max(abs(v) for v in d)))

        # mise: body (start, cíle, spouštěče) po převodu LEGX leží ve výseku mise (natočení 7,8° vůči staré mapě by je mohlo odříznout)
        mm = pg.evaluate("""()=>{const out=[],g=window.__game;(g.MISD||[]).forEach(d=>{const w=misWin(d),hw=w[2]-40,P=[];
            const walk=(v,k)=>{if(!v||typeof v!=='object')return;if(Array.isArray(v)){if((k==='hq'||k==='hero')&&typeof v[0]==='number')P.push(v);else if(k==='pts')v.forEach(q=>P.push(q));
                else if(k==='units')v.forEach(u=>P.push([u[2],u[3]]));else v.forEach(q=>walk(q,''));return;}
              if(typeof v.x==='number')P.push([v.x,typeof v.z==='number'?v.z:0]);for(const kk in v)walk(v[kk],kk);};walk(d,'');
            let bad=0;P.forEach(q=>{if(typeof q[0]!=='number'||typeof q[1]!=='number')return;const x=legP(LEGX.x,q[0],q[1])-w[0],z=legP(LEGX.z,q[0],q[1])-w[1];if(Math.abs(x)>hw||Math.abs(z)>hw)bad++;});
            out.push([d.id,P.length,bad]);});return out;}""")
        badm = [m for m in mm if m[2]]
        check(len(mm) > 10 and not badm, 'mise: %d misí, %d bodů, mimo výsek %s' % (len(mm), sum(m[1] for m in mm), badm[:8]))

        print('2) rychlá bitva, výběr budovy, okolí')
        pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
        wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
        pg.evaluate("()=>{window.__game.paused=true}")
        wait_js(pg, "window.__w2&&window.__w2.batStats().on&&window.__w2.idle()", 300)
        frames(pg, 4)
        wait_js(pg, "window.__w2.idle()", 300)
        pg.screenshot(path=os.path.join(OUT, 'modrany_start.jpg'), type='jpeg', quality=80)
        best, bs = perf(pg, 'Modřany start')
        sel = pg.evaluate("""()=>{const g=window.__game,B=window.__dbg.BINFO.filter(b=>b.ru!==undefined&&!b.dead);B.sort((a,b)=>b.area-a.area);const b=B[0];
          g.setSel([b]);g.camSet(b.x,b.z,420,0.4,0.9);return {ru:b.ru,kod:window.__map2.B.rec.kod[b.ru],x:b.x,z:b.z,name:b.def.name}}""")
        frames(pg, 3)
        info = pg.evaluate("()=>({vis:getComputedStyle(document.getElementById('w2info')).display!=='none',txt:document.getElementById('w2infob').textContent})")
        check(info['vis'] and ('%d' % sel['kod']) in info['txt'] and 'Kód RÚIAN' in info['txt'], 'výběr budovy (%s, kód %d): panel RÚIAN %s' % (sel['name'], sel['kod'], info['txt'][:90]))
        pg.screenshot(path=os.path.join(OUT, 'vyber_budovy.jpg'), type='jpeg', quality=80)
        pg.evaluate("()=>{window.__game.setSel([]);document.getElementById('w2infox').click()}")
        # oddálený pohled: okolí za hranou výseku
        pg.evaluate("()=>window.__game.camSet(0,0,5200,0.5,0.75)")
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", 300)
        frames(pg, 4)
        wait_js(pg, "window.__w2.idle()", 300)
        pg.screenshot(path=os.path.join(OUT, 'modrany_okoli.jpg'), type='jpeg', quality=80)
        best2, bs2 = perf(pg, 'Modřany oddáleno (okolí)')
        check(bs2['calls'] > 0 and bs2['calls'] <= 60, 'okolí W2 se kreslí: %d draw callů (≤ 60)' % bs2['calls'])

        print('3) Staré Město')
        sx, sz = 1192, -10992
        pg.goto(url + boot_hash([sx, sz, 2000]))
        pg.reload()
        wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
        pg.evaluate("()=>{window.__game.paused=true}")
        r2 = pg.evaluate("""()=>{const g=window.__game,B=window.__dbg.BINFO;return {WOX:g.WOX,WOZ:g.WOZ,nb:B.length,ru:B.filter(b=>b.ru!==undefined).length,
          sect:g.SECTORS.map(s=>s.name),ents:g.ents.filter(e=>!e.dead).length,stats:window.__map2.stats}}""")
        print('  data:', json.dumps(r2['stats'], ensure_ascii=False))
        check(abs(r2['WOX'] - sx) <= 8 and abs(r2['WOZ'] - sz) <= 8 and r2['nb'] > 3000 and r2['ru'] == r2['nb'],
              'výsek Staré Město (%s, %s): %d budov RÚIAN, %d jednotek' % (r2['WOX'], r2['WOZ'], r2['nb'], r2['ents']))
        check(len(r2['sect']) >= 7, 'sektory z dat: %s' % ', '.join(r2['sect']))
        frames(pg, 3)
        pg.screenshot(path=os.path.join(OUT, 'stare_mesto_start.jpg'), type='jpeg', quality=80)
        t1 = time.time()
        for _ in range(4 if QUICK else 12):
            pg.evaluate("()=>window.__game.step(1/20,100)")   # 12 × 5 s = 60 s simulace
        nan = pg.evaluate("()=>window.__game.ents.filter(e=>!(e.hp===e.hp)||!isFinite(e.x)||!isFinite(e.z)).map(e=>e.type)")
        check(not nan, '%d s simulace bez NaN (%.0f s): %s' % (20 if QUICK else 60, time.time() - t1, nan[:5]))
        frames(pg, 3)
        pg.screenshot(path=os.path.join(OUT, 'stare_mesto_60s.jpg'), type='jpeg', quality=80)
        if not QUICK:
            wait_js(pg, "window.__w2&&window.__w2.batStats().on&&window.__w2.idle()", 300)
            frames(pg, 4)
            perf(pg, 'Staré Město')
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', errs[:6])
    ok &= not errs


def main():
    for d in ('terrain', 'buildings', 'osm', 'trees'):
        if not os.path.exists(os.path.join(DATA, d, 'manifest.json')):
            print('chybí beta2/data/%s (vyrob pipeline)' % d)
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
