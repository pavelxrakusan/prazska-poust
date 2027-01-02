"""Beta2: silnice, chodníky a tratě v bitvě jako pásy (js/44-silnice.js, worker battleRoads, v13.13). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_silnice.py [--quick] [--shots-only] [--only stmesto|klasik]

Kontroly:
  a) high a mid: pásy existují (vrcholy > 0, dlaždice > 0), chodníky s obrubníky v zástavbě (počet a délka > 0);
  b) low: pásy se nestaví (__roads().on = false, důvod kvalita);
  c) stateHash po 600 tikách je stejný s pásy a bez nich (window.__noRoads), stejné semínko;
  d) žádné chyby v konzoli (pageerror, console.error: chunk shaderu, WebGL).
Snímky tests/out/silnice/<místo>_<pohled>_{po,pred}.jpg: „pred“ = stejný pohled s window.__noRoads (stav před pásy, jen podklad groundCanvas).
Místa: Staroměstské náměstí, Václavské náměstí (výsek Staré Město), sídliště a vilová čtvrť (hledá se podle budov RÚIAN), Točná (výsek Modřany a Točná).
--quick: jen klasický výsek (a, c, d) bez snímků; --no-shots: všechny kontroly vč. mid/low bez snímků; --shots-only: bez kontrol b, c; --po-only: snímky jen s pásy (ladění).
"""
import os, sys, json
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'silnice')
os.makedirs(OUT, exist_ok=True)
W, HH = 1280, 760
QUICK = '--quick' in sys.argv
SHOTS_ONLY = '--shots-only' in sys.argv
NO_SHOTS = '--no-shots' in sys.argv   # kontroly a měření (a–d) bez snímků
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


def open_battle(b, q, win=None, ws=None, noroads=False, seed=None, lowrd=False):
    hsh = ''
    if win:
        bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': win, 'ws': ws or 'vlastni'}
        hsh = '#boot=' + quote(json.dumps(bt, separators=(',', ':')))
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % q)
    if noroads:
        pg.add_init_script("window.__noRoads=true")
    if seed:
        pg.add_init_script("window.__simSeed=%d" % seed)
    if '--dbg' in sys.argv:
        pg.add_init_script("window.__rdDbg=true")   # ladění: barvy podle druhu pásu
    if lowrd:
        pg.add_init_script("window.__rdLow=true")   # jen měření: levná varianta pásů i na low
    tag = '%s/%s%s' % (ws or 'klasik', q, '/bez' if noroads else '')
    pg.on('pageerror', lambda e: errs.append('%s pageerror: %s' % (tag, e)))
    pg.on('console', lambda m: errs.append('%s console.error: %s' % (tag, m.text)) if m.type == 'error' else None)
    pg.route(BASE + '**', smoke.serve)
    pg.goto(BASE + TEST.replace(os.sep, '/') + hsh)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    # start a pauza v jednom volání (tick 0): stav simulace nezávisí na rychlosti snímků
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
    pg.evaluate("()=>{window.__game.paused=true}")
    return ctx, pg


def hide_ui(pg):
    pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")


# místa ve výseku: světové body (W2) a hledání sídliště / vilové čtvrti podle budov RÚIAN (BINFO.typ 1 bytový dům, 0 rodinný dům)
SPOTS_JS = """([world])=>{
  const out={};for(const k in world){const w=world[k];out[k]=[w[0]-WOX,w[1]-WOZ];}
  const best=(ty,minA,maxA)=>{let bx=null,bn=-1;const L=HALF-350;
    for(let z=-L;z<=L;z+=100)for(let x=-L;x<=L;x+=100){let n=0;for(const b of BINFO){if(b.typ!==ty||b.area<minA||b.area>maxA)continue;if(Math.abs(b.x-x)<140&&Math.abs(b.z-z)<140)n++;}if(n>bn){bn=n;bx=[x,z];}}
    return bx;};
  out.sidliste=best(1,500,1e9);out.vily=best(0,60,300);
  const tc=MAP2.poi.find(p=>p[1]==='Točná'&&p[0]===10);if(tc)out.tocna=[tc[3],tc[4]];
  // nejbližší bod ulice třídy c (uprostřed úseku) k bodu p: detail vozovky a chodníku
  const road=(p,c)=>{if(!p)return null;let bp=null,bd=1e18;for(const r of MAPD.r){if(r[0]!==c||r[1]!==0)continue;const q=r[2];for(let k=2;k<q.length;k+=2){const x=(q[k-2]+q[k])/2,z=(q[k-1]+q[k+1])/2,d=Math.hypot(x-p[0],z-p[1]);if(d<bd){bd=d;bp=[x,z];}}}return bp;};
  const k0=Object.keys(out)[0];out.ulice1=road(out.sidliste||out[k0],1);out.ulice2=road(out.vily||out[k0],2);
  return out;}"""


def shots(pg, place, views, suffix):
    for name, xz, d, yaw, pitch in views:
        if xz is None:
            print('  pohled', name, 'nenalezen', flush=True)
            continue
        pg.evaluate("a=>{const g=window.__game;g.camSet(a[0],a[1],a[2],a[3],a[4]);g.step(0.05,2);}", [xz[0], xz[1], d, yaw, pitch])
        pg.wait_for_timeout(1200)
        frames(pg, 6)
        pg.screenshot(path=os.path.join(OUT, '%s_%s_%s.jpg' % (place, name, suffix)), type='jpeg', quality=88)
        print('  snímek', place, name, suffix, flush=True)


def views_for(sp):
    # (jméno, bod, vzdálenost, yaw, pitch): typická herní kamera (~420 m, náklon 0,9) a zblízka
    V = []
    if 'stmesto' in sp:
        V += [('staromestske', sp['stmesto'], 420, 0.35, 0.9), ('staromestske_blizko', sp['stmesto'], 90, 0.35, 0.55),
              ('vaclavske', sp['vaclav'], 420, 0.5, 0.9), ('vaclavske_blizko', sp['vaclav'], 110, 0.5, 0.5)]
    if 'sidliste' in sp:
        V += [('sidliste', sp['sidliste'], 420, 0.3, 0.9), ('sidliste_blizko', sp['sidliste'], 100, 0.3, 0.5),
              ('vily', sp['vily'], 420, 1.1, 0.9), ('vily_blizko', sp['vily'], 90, 1.1, 0.5),
              ('tocna', sp.get('tocna'), 420, 2.4, 0.9), ('tocna_blizko', sp.get('tocna'), 110, 2.4, 0.5)]
    V += [('ulice1_detail', sp.get('ulice1'), 38, 0.2, 1.2), ('ulice2_detail', sp.get('ulice2'), 30, 0.2, 1.15)]
    return V


def place_run(b, place, win, ws, world):
    res = {}
    for noroads in ((False,) if '--po-only' in sys.argv else (False, True)):
        ctx, pg = open_battle(b, 'high', win, ws, noroads)
        wait_js(pg, "Object.values(window.__unitGlb||{}).every(v=>v!=='loading')", 180)
        r = pg.evaluate("()=>window.__roads()")
        print(place, 'bez pásů' if noroads else 's pásy', json.dumps(r), flush=True)
        if not noroads:
            check(r['on'] and r['nv'] > 0 and r['tiles'] > 0, '%s high: pásy postavené (vrcholy %d, dlaždice %d, trojúhelníky %d, %d ms, worker %d ms)' % (place, r['nv'], r['tiles'], r['tris'], r['ms'], r['wms']))
            check(r['sw'] > 0 and r['swLen'] > 200, '%s high: chodníky s obrubníky (%d úseků, %d m)' % (place, r['sw'], r['swLen']))
        else:
            check(not r['on'] and r['why'] == 'vypnuto', '%s: window.__noRoads vypne pásy' % place)
        sp = pg.evaluate(SPOTS_JS, [world])
        sp = {k: v for k, v in sp.items() if k in world or k in ('ulice1', 'ulice2') or k in (('sidliste', 'vily', 'tocna') if place == 'klasik' else ())}
        print('  místa (lokálně):', {k: [round(v[0]), round(v[1])] for k, v in sp.items() if v}, flush=True)
        hide_ui(pg)
        V = views_for(sp)
        if '--detail' in sys.argv:
            V = [v for v in V if 'detail' in v[0]] + [(v[0] + '_nad', v[1], 14, v[3], 1.45) for v in V if 'detail' in v[0]]
        shots(pg, place, V, ('dbg' if '--dbg' in sys.argv else 'pred' if noroads else 'po'))
        res[noroads] = r
        ctx.close()
    return res


def main():
    smoke.EXTRA += "camSet:camSet,"
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=os.environ.get('CHROME_ARGS', '').split() or None)
            if not SHOTS_ONLY:
                print('c) stateHash s pásy / bez nich (klasický výsek, high, 600 tiků)')
                hs = []
                for noroads in (False, True):
                    ctx, pg = open_battle(b, 'high', noroads=noroads, seed=424242)
                    wait_js(pg, "Object.values(window.__unitGlb||{}).every(v=>v!=='loading')&&Object.values(window.__envGlb||{}).every(v=>v!=='loading')", 180)
                    hs.append(pg.evaluate("()=>{const r=window.__roads();window.__game.step(0.1,600);return {h:String(window.__game.stateHash()),t:window.__game.tickNo,on:r.on,nv:r.nv,tris:r.tris,sw:r.sw}}"))
                    ctx.close()
                print('  ', hs, flush=True)
                check(hs[0]['on'] and not hs[1]['on'], 'pásy zapnuté / vypnuté podle window.__noRoads')
                check(hs[0]['h'] == hs[1]['h'] and hs[0]['t'] == hs[1]['t'], 'stateHash stejný s pásy i bez nich (%s)' % hs[0]['h'])
                if not QUICK:
                    print('a, b) mid a low')
                    for q, lowrd in (('high', False), ('mid', False), ('low', False), ('low', True)):
                        ctx, pg = open_battle(b, q, lowrd=lowrd)
                        r = pg.evaluate("()=>window.__roads()")
                        cost = pg.evaluate("()=>{const i=window.__dbg.renderer.info;const a=i.autoReset;i.autoReset=false;i.reset();const c=window.__rdCost();const o={calls:i.render.calls,tris:i.render.triangles,rd:c};i.autoReset=a;return o;}")
                        print('   %s%s' % (q, ' (__rdLow)' if lowrd else ''), json.dumps(r), 'snímek (renderer.info, všechny průchody):', json.dumps(cost), flush=True)
                        if q == 'mid':
                            check(r['on'] and r['nv'] > 0 and r['sw'] > 0, 'mid: pásy a chodníky postavené')
                        elif q == 'low' and not lowrd:
                            check(not r['on'] and r['why'] == 'kvalita/data', 'low: pásy se nestaví (zůstává podklad groundCanvas)')
                        ctx.close()
            if not QUICK and not NO_SHOTS:
                if ONLY in ('', 'klasik'):
                    place_run(b, 'klasik', None, None, {})
                if ONLY in ('', 'stmesto'):
                    place_run(b, 'stmesto', STMESTO, 'stmesto', {'stmesto': [1174, -10993], 'vaclav': [1500, -10330]})
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    bad = [e for e in errs if 'favicon' not in e]
    print('chyby v konzoli:', bad[:8])
    check(not bad, 'žádné chyby v konzoli')
    print('CELKEM:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
