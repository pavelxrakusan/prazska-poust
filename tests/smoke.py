"""Smoke test Pražské pouště.

Spuštění (z kořene repozitáře):
    pip install playwright && python -m playwright install chromium
    python tests/smoke.py            # bez okna
    python tests/smoke.py --headed   # s oknem prohlížeče

Test si udělá kopii index.html s testovacími háčky (window.__game rozšíří
o interní funkce), servíruje repozitář přes Playwright (page.route, bez lokálního portu) a projde: menu, rychlou bitvu,
velitele + strom dovedností, misi kampaně a 2 minuty simulace s AI.
Snímky obrazovky ukládá do tests/out/hra/ nebo tests/out/hra/ (podle stránky).
"""
import mimetypes, os, re, sys, json
from urllib.parse import urlparse, unquote
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# relativní cesta z .claude/settings.json (env) se vztahuje ke kořeni projektu, ne k aktuální složce
_bp = os.environ.get('PLAYWRIGHT_BROWSERS_PATH')
if _bp and _bp != '0' and not os.path.isabs(_bp):
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = os.path.join(ROOT, _bp)
BASE = 'http://pp.test/'   # fiktivní adresa, soubory servíruje přímo Playwright (žádný lokální port)
# testovaná stránka: index.html (hra)
PAGE = sys.argv[sys.argv.index('--page') + 1] if '--page' in sys.argv else 'index.html'
# kopie s háčky vedle stránky (kvůli relativním cestám), jméno podle PID, aby si souběžné běhy nepřepisovaly soubor
TEST = os.path.join(os.path.dirname(PAGE), '_test_%d.html' % os.getpid())
# stránka, která v testech uložení načte save testované stránky („ostrá verze“): kořenová hra; beta2 s novými daty má jiné souřadnice výseku
# (svět S-JTSK, beta2/js/36-mapa2.js), její save kořenová hra nepřečte, proto beta2 načítá svůj save sama (testovací kopie)
def SK(k):   # beta2 ukládá pod pp2_*, kořenová hra pod pp_*
    return k.replace('pp_', 'pp2_', 1) if PAGE.startswith('beta2/') and k in ('pp_save', 'pp_auto') else k
def skjs(js):   # JS text se zápisy do localStorage: v beta2 přeložit pp_save/pp_auto na pp2_*
    return js.replace("'pp_save'", "'pp2_save'").replace("'pp_auto'", "'pp2_auto'") if PAGE.startswith('beta2/') else js
# beta2 má kampaň 2 pod vlastními klíči pp2_camp2 / pp2_camp2x / pp2_camp2_bad (kořenová hra pp_camp2*). Testy psané pro oba tvary tak v beta2
# automaticky překládají uvozené klíče 'pp_camp2…' v JS textu i v argumentu (kořenový klíč z beta2 se píše 'pp_'+'camp2', aby se nepřeložil).
if PAGE.startswith('beta2/'):
    from playwright.sync_api import Page as _Pg, BrowserContext as _Bc
    _C2RE = re.compile(r"(['\"])pp_camp2(x|_bad)?\1")
    def _c2js(t):
        return _C2RE.sub(lambda m: m.group(1) + 'pp2_camp2' + (m.group(2) or '') + m.group(1), t) if isinstance(t, str) else t
    def _c2arg(a):
        return 'pp2_' + a[3:] if isinstance(a, str) and a in ('pp_camp2', 'pp_camp2x', 'pp_camp2_bad') else a
    _ev0 = _Pg.evaluate
    _Pg.evaluate = lambda self, expression, arg=None, **k: _ev0(self, _c2js(expression), _c2arg(arg), **k)
    _ai0 = _Pg.add_init_script
    _Pg.add_init_script = lambda self, script=None, **k: _ai0(self, _c2js(script), **k)
    _ci0 = _Bc.add_init_script
    _Bc.add_init_script = lambda self, script=None, **k: _ci0(self, _c2js(script), **k)
SAVE_PAGE = TEST.replace(os.sep, '/') if PAGE.startswith('beta2/') else 'index.html'


def newmap():
    """Beta2 hraje na nových datech (beta2/data, výsek ve světě S-JTSK): save kořenové hry a beta2 nejsou navzájem přenosné."""
    return PAGE.startswith('beta2/') and os.path.exists(os.path.join(ROOT, 'beta2', 'data', 'legacy_xform.json')) and \
        os.path.exists(os.path.join(ROOT, 'beta2', 'data', 'terrain', 'manifest.json'))


def page_win(w):
    """Výsek [x, z, hw] ve starých souřadnicích celé mapy → #boot win testované stránky. Beta2 s novými daty (beta2/data) má výsek
    ve světě S-JTSK: převod LEGX (beta2/data/legacy_xform.json, stejný polynom jako beta2/js/36-mapa2.js), střed na 8 m."""
    xf = os.path.join(ROOT, 'beta2', 'data', 'legacy_xform.json')
    if not newmap():
        return list(w)
    import json as _j, math as _m
    q = _j.load(open(xf, encoding='utf-8'))['quad']
    P = lambda c: c[0] + c[1] * w[0] + c[2] * w[1] + c[3] * w[0] * w[0] + c[4] * w[0] * w[1] + c[5] * w[1] * w[1]
    return [_m.floor(P(q['x']) / 8 + .5) * 8, _m.floor(P(q['z']) / 8 + .5) * 8, w[2]]
OUT = os.path.join(ROOT, 'tests', 'out', 'hra' if not os.path.dirname(PAGE) else 'hra_' + os.path.dirname(PAGE).replace('/', '_'))   # beta nepřepíše snímky ostré verze
os.makedirs(OUT, exist_ok=True)

EXTRA = ("window.__game={"
         # souřadnice celé staré mapy ↔ výsek: beta2 s novými daty převádí přes LEGX (beta2/js/36-mapa2.js), jinak jen posun o WOX/WOZ
         "__g2lI:(window.__g2l=function(x,z){return typeof MAP2!=='undefined'&&MAP2.on?[misLX(x,z),misLZ(x,z)]:[x-WOX,z-WOZ];},1),"
         "__l2gI:(window.__l2g=function(x,z){return typeof MAP2!=='undefined'&&MAP2.on?[legP(LEGX.ix,x+WOX,z+WOZ),legP(LEGX.iz,x+WOX,z+WOZ)]:[x+WOX,z+WOZ];},1),"
         "get HERO(){return HERO;},heroXP:function(t,v){heroXP(t,v)},"
         "treeLearn:treeLearn,heroGear:heroGear,get HMOD(){return HMOD;},damage:damage,"
         "toggleTree:toggleTree,heroCast:heroCast,get time(){return time;},heroAISpend:heroAISpend,"
         "get CAMP(){return CAMP;},get CAMPI(){return CAMPI;},endGame:endGame,campStart:campStart,camp2Load:typeof camp2Load==='function'?camp2Load:null,"
         "fire:fire,corpsesUpdate:typeof corpsesUpdate==='function'?corpsesUpdate:null,get CORPSES(){return typeof CORPSES!=='undefined'?CORPSES:null;},get AU(){return AU;},get paused(){return paused},set paused(v){paused=v},")

def build_test_copy():
    s = open(os.path.join(ROOT, PAGE), encoding='utf-8').read()
    line = next(l for l in s.split('\n') if l.startswith('window.__dbg='))
    hook = line.replace('window.__game={', EXTRA, 1)
    # háček hned za řádek window.__dbg= (ostrá: konec IIFE scriptu; beta: funkce window.__ppHooks, kterou spouští js/99-start.js po načtení jádra)
    k = s.index('\n' + line + '\n') + len(line) + 2
    s = s[:k] + hook + '\n' + s[k:]
    open(os.path.join(ROOT, TEST), 'w', encoding='utf-8').write(s)

def serve(route):
    """Obslouží požadavek na BASE ze souborů projektu (bez HTTP serveru, funguje i v sandboxu)."""
    rel = unquote(urlparse(route.request.url).path).lstrip('/') or 'index.html'
    f = os.path.realpath(os.path.join(ROOT, rel.replace('\0', '')))
    # jen soubory projektu, nikdy .git ani .claude
    if not f.startswith(ROOT + os.sep) or not os.path.isfile(f) or f.split(os.sep)[len(ROOT.split(os.sep))] in ('.git', '.claude', '.venv', '.cache'):
        return route.fulfill(status=404, body='not found')
    ct = mimetypes.guess_type(f)[0] or 'application/octet-stream'
    with open(f, 'rb') as fh:
        route.fulfill(status=200, body=fh.read(), headers={'Content-Type': ct, 'Cache-Control': 'no-store'})

def wait_js(pg, expr, timeout_s):
    """Čeká, až výraz v stránce platí. Náhrada wait_for_function: ta řetězec vyhodnocuje
    přes eval ve stránce a CSP hry (bez 'unsafe-eval') ji správně zablokuje."""
    import time
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            if pg.evaluate('() => !!(' + expr + ')'):
                return
        except Exception:
            pass  # stránka se právě přenačítá (změna výseku mapy)
        pg.wait_for_timeout(250)
    raise TimeoutError('nesplněno do %d s: %s' % (timeout_s, expr))

def click(pg, sel):
    """Klik přes DOM: nečeká na snímek animace, který je při softwarovém WebGL (Docker, bez GPU) velmi pomalý."""
    # 180 s: viditelnost se ověřuje přes requestAnimationFrame a v SwiftShaderu při souběhu 3 testů (all.py -j 3) trvá snímek 10–20 s,
    # zatímco se dočítají glTF modely (60 s nestačilo na první klik po povolení „Začít bitvu“)
    pg.wait_for_selector(sel, state='visible', timeout=180000)
    pg.eval_on_selector(sel, 'e => e.click()')

def main():
    build_test_copy()
    try:
        run()
    finally:  # _test.html nikdy nezůstane v repozitáři
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)

SEED = int(sys.argv[sys.argv.index('--seed') + 1]) if '--seed' in sys.argv else 12345
QUICK = '--quick' in sys.argv
PERF_BASE = os.path.join(ROOT, 'tests', 'perf_baseline.json')
# deterministický Math.random (mulberry32): stejný běh = stejná bitva, výsledky jdou porovnávat
SEED_JS = ("(()=>{let a=%d>>>0;Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % SEED)


# Počítadlo draw callů a trojúhelníků na snímek přímo na úrovni WebGL (nezávisí na verzi Three.js).
# Instaluje se před načtením stránky (add_init_script), sčítá mezi dvěma requestAnimationFrame.
GL_COUNTER_JS = """(()=>{let acc={calls:0,tris:0};window.__fi={last:null};
  const wrap=(P)=>{if(!P)return;
    const de=P.drawElements,da=P.drawArrays,dei=P.drawElementsInstanced,dai=P.drawArraysInstanced;
    const tri=(mode,n,inst)=>{if(mode===4)acc.tris+=Math.floor(n/3)*(inst||1);};
    P.drawElements=function(m,n,t,o){acc.calls++;tri(m,n);return de.call(this,m,n,t,o)};
    P.drawArrays=function(m,f,n){acc.calls++;tri(m,n);return da.call(this,m,f,n)};
    if(dei)P.drawElementsInstanced=function(m,n,t,o,c){acc.calls++;tri(m,n,c);return dei.call(this,m,n,t,o,c)};
    if(dai)P.drawArraysInstanced=function(m,f,n,c){acc.calls++;tri(m,n,c);return dai.call(this,m,f,n,c)};};
  wrap(window.WebGLRenderingContext&&WebGLRenderingContext.prototype);
  wrap(window.WebGL2RenderingContext&&WebGL2RenderingContext.prototype);
  const tick=()=>{if(acc.calls)window.__fi.last=acc;acc={calls:0,tris:0};requestAnimationFrame(tick)};requestAnimationFrame(tick);})();"""
FRAME_INFO_JS = """async ()=>{
  for(let i=0;i<40&&!(window.__fi&&window.__fi.last&&window.__fi.last.calls>2);i++) await new Promise(r=>setTimeout(r,250));
  const l=(window.__fi&&window.__fi.last)||{calls:0,tris:0};
  return {calls:l.calls,tris:l.tris,ents:window.__game.ents.filter(e=>!e.dead).length};
}"""
# Měřený snímek není deterministický (reálná smyčka hry běží i po step(): exploze, vraky, částice).
# Proto se vzorkuje několik po sobě jdoucích snímků a bere se snímek s nejmenším počtem draw callů
# (přechodné efekty jen přidávají). Vzorky se vypisují, aby šlo selhání dohledat.
FRAME_SAMPLES_JS = """async ()=>{
  const out=[];let last=null;
  for(let i=0;i<400&&out.length<9;i++){
    await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
    const l=window.__fi&&window.__fi.last;
    if(l&&l.calls>2&&l!==last){last=l;out.push({calls:l.calls,tris:l.tris});}
  }
  const g=window.__game,live=g.ents.filter(e=>!e.dead);
  const types={};live.forEach(e=>{types[e.type]=(types[e.type]||0)+1;});
  return {samples:out,ents:live.length,types:types,worm:!!(g.worm&&g.worm.active)};
}"""


SCENE_DIAG_JS = """()=>{const d=window.__dbg;if(!d||!d.scene)return null;
  const sc=d.scene,cam=d.camera,r={mesh:0,instanced:0,points:0,sprite:0,other:0,cast:0,transpDouble:0,multiMat:0,culledOff:0,calls:d.renderer.info.render.calls,tris:d.renderer.info.render.triangles,progs:d.renderer.info.programs.length,mats:{}};
  sc.traverse(o=>{let v=true;for(let p=o;p;p=p.parent)if(!p.visible){v=false;break;}if(!v)return;
    if(o.isInstancedMesh)r.instanced++;else if(o.isMesh)r.mesh++;else if(o.isPoints)r.points++;else if(o.isSprite)r.sprite++;else return;
    if(o.castShadow)r.cast++;if(o.frustumCulled===false)r.culledOff++;
    const ms=Array.isArray(o.material)?o.material:[o.material];if(ms.length>1)r.multiMat++;
    ms.forEach(m=>{if(m.transparent&&m.side===2)r.transpDouble++;r.mats[m.type]=(r.mats[m.type]||0)+1;});});
  return r;}"""


def perf_check(page, perf):
    """Porovná výkon s tests/perf_baseline.json. Draw cally a trojúhelníky +15 % = chyba, čas simulace 2× = varování."""
    base = json.load(open(PERF_BASE, encoding='utf-8')) if os.path.exists(PERF_BASE) else {}
    if page not in base and '--update-perf' not in sys.argv and page != 'index.html':
        print('výkon: pro %s není baseline (nic se neukládá, --update-perf ji vytvoří)' % page)
        return True
    if '--update-perf' in sys.argv or page not in base:
        base[page] = perf
        json.dump(base, open(PERF_BASE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('výkon: baseline pro %s uložena' % page)
        return True
    b, ok = base[page], True
    for k in ('calls', 'tris'):
        if b.get(k) and perf[k] > b[k] * 1.15:
            print('výkon: %s %d > baseline %d (+15 %%) SELHALO' % (k, perf[k], b[k])); ok = False
    if b.get('sim_ms') and perf["sim_ms"] > b["sim_ms"] * 2:
        print('výkon: VAROVÁNÍ simulace %d ms > baseline %d ms (2×)' % (perf['sim_ms'], b['sim_ms']))
    return ok


BETA = True
NOGL2_JS = ("(()=>{const o=HTMLCanvasElement.prototype.getContext;"
            "HTMLCanvasElement.prototype.getContext=function(t,...a){if(t==='webgl2')return null;return o.call(this,t,...a)};})();")
NOIMPORTMAP_JS = "(()=>{HTMLScriptElement.supports=()=>false;})();"


def beta_checks(b, pg, url, errs):
    """(1) bez WebGL2 se zobrazí hláška a hra nenastartuje, (2) save ze stránky bez testovacích háčků se načte v testovací kopii a naopak."""
    ok = True
    # (1) bez WebGL2
    p2 = b.new_page(viewport={'width': 1000, 'height': 600})
    p2.add_init_script(NOGL2_JS)
    p2.route(BASE + '**', serve)
    p2.goto(url)
    wait_js(p2, "document.getElementById('nogl2')", 60)
    txt = p2.evaluate("document.getElementById('nogl2').textContent")
    print('bez WebGL2:', txt)
    ok &= txt.startswith('Tvůj prohlížeč nepodporuje WebGL2.') and 'původní verzi' not in txt
    ok &= p2.evaluate("!window.__game") is True
    href = p2.evaluate("(()=>{const a=document.querySelector('#nogl2 a');return a?a.getAttribute('href'):null})()")
    print('odkaz v hlášce (nemá být):', href); ok &= href is None
    p2.close()
    # (1b) bez podpory importmap (HTMLScriptElement.supports -> false)
    p2 = b.new_page(viewport={'width': 1000, 'height': 600})
    p2.add_init_script(NOIMPORTMAP_JS)
    p2.route(BASE + '**', serve)
    p2.goto(url)
    wait_js(p2, "document.getElementById('nogl2')", 60)
    txt = p2.evaluate("document.getElementById('nogl2').textContent")
    print('bez importmap:', txt)
    ok &= 'importmap' in txt
    ok &= p2.evaluate("!window.__game") is True
    href = p2.evaluate("(()=>{const a=document.querySelector('#nogl2 a');return a?a.getAttribute('href'):null})()")
    print('odkaz v hlášce bez importmap (nemá být):', href); ok &= href is None
    p2.close()
    # (1c) jádro js: chybějící soubor zastaví načítání a ukáže hlášku (bez čekání na pojistku 30 s)
    if 'window.PPJS=' in open(os.path.join(ROOT, PAGE), encoding='utf-8').read():
        p2 = b.new_page(viewport={'width': 1000, 'height': 600})
        p2.route(BASE + '**', lambda r: r.fulfill(status=404, body='') if '/js/50-' in r.request.url else serve(r))
        p2.goto(url)
        wait_js(p2, "document.getElementById('nogl2')", 60)
        st = p2.evaluate("({txt:document.getElementById('nogl2').textContent,n:(window.__ppLoaded||[]).length,game:!!window.__game})")
        print('chybějící soubor jádra: hláška', st['txt'][:40], '| spuštěno souborů:', st['n'])
        ok &= st['txt'].startswith('Hru se nepodařilo načíst') and st['n'] == 0 and not st['game']
        p2.close()
    # (2) save vyrobený ostrou verzí (stejný origin = sdílený localStorage)
    p3 = pg.context.new_page()
    p3.add_init_script(SEED_JS)
    p3.on('pageerror', lambda e: errs.append('ostrá verze: ' + str(e)))
    p3.on('console', lambda m: errs.append('ostrá verze console.error: ' + m.text) if m.type == 'error' else None)
    p3.route(BASE + '**', serve)
    p3.set_default_timeout(120000)
    p3.goto(BASE + 'index.html')
    wait_js(p3, "document.getElementById('go').disabled===false", 180)
    click(p3, '#mnav [data-tab=skirm]'); click(p3, '#go')
    wait_js(p3, "window.__game&&window.__game.state==='play'&&window.__game.ents.length>5", 180)
    saved = p3.evaluate("()=>{const r=window.__game.saveGame('pp_save');return r&&!!localStorage.getItem('pp_save')}")
    if PAGE.startswith('beta2/'):   # beta2 čte jen pp2_save: kopie savu kořenové hry slouží k ověření odmítnutí staré mapy
        p3.evaluate("()=>{localStorage.setItem('pp2_save',localStorage.getItem('pp_save'));localStorage.removeItem('pp_save')}")
    p3.close()
    print('save z ostré verze vytvořen:', saved); ok &= bool(saved)
    pg.goto(url)
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    click(pg, '#ld')
    if newmap():   # beta2 na nových datech: save staré mapy odmítne s hláškou a zůstane v menu; dál se pokračuje rychlou bitvou
        wait_js(pg, "document.getElementById('banner').className==='on'", 30)
        rf = pg.evaluate("()=>({st:window.__game.state,txt:document.getElementById('banner').textContent})")
        print('save staré mapy v beta2:', rf); ok &= rf['st'] != 'play' and 'staré mapy' in rf['txt']
        pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    try:
        wait_js(pg, "window.__game&&window.__game.state==='play'", 90)  # save z jiného výseku mapy přenačte stránku
    except TimeoutError:
        print('diagnostika:', pg.evaluate("()=>({hash:location.hash,ms:document.getElementById('ms').textContent,go:document.getElementById('go').textContent,st:window.__game&&window.__game.state})"))
        raise
    n = pg.evaluate("window.__game.ents.filter(e=>!e.dead).length")
    print('cizí save načten v betě, jednotek:' if not newmap() else 'beta2 po odmítnutí hraje rychlou bitvu, jednotek:', n); ok &= n > 5
    if pg.evaluate("!!window.PPJS"):   # jádro js: všechny soubory se spustily celé a v pořadí zavaděče
        ld = pg.evaluate("({ppjs:window.PPJS,loaded:window.__ppLoaded})")
        print('jádro js: spuštěno %d/%d souborů v pořadí: %s' % (len(ld['loaded']), len(ld['ppjs']), ld['loaded'] == ld['ppjs']))
        ok &= len(ld['ppjs']) > 0 and ld['loaded'] == ld['ppjs']
    # (3) opačný směr: save z bety (pg běží ve hře) se načte v ostré verzi
    saved_b = pg.evaluate("()=>{const r=window.__game.saveGame('pp_save');return r&&!!localStorage.getItem('%s')}" % SK('pp_save'))
    if PAGE.startswith('beta2/'):   # kořenový klíč zůstal nedotčený
        pr = pg.evaluate("()=>localStorage.getItem('pp_save')===null&&localStorage.getItem('pp_auto')===null")
        print('beta2 nezapisuje pp_save/pp_auto:', pr); ok &= bool(pr)
    print('save z bety vytvořen:', saved_b); ok &= bool(saved_b)
    pg.goto('about:blank')  # pg přestane renderovat bitvu, ať softwarové WebGL nezpomaluje p4
    p4 = pg.context.new_page()
    p4.add_init_script(SEED_JS)
    p4.on('pageerror', lambda e: errs.append('ostrá verze (load): ' + str(e)))
    p4.on('console', lambda m: errs.append('ostrá verze (load) console.error: ' + m.text) if m.type == 'error' else None)
    p4.route(BASE + '**', serve)
    p4.set_default_timeout(120000)
    p4.goto(BASE + SAVE_PAGE)   # beta2 na nových datech: save načte zase beta2 (kořenová hra má jiné souřadnice výseku)
    wait_js(p4, "document.getElementById('go').disabled===false", 180)
    click(p4, '#ld')
    wait_js(p4, "window.__game&&window.__game.state==='play'", 90)
    n2 = p4.evaluate("window.__game.ents.filter(e=>!e.dead).length")
    print('save z bety načten v %s, jednotek:' % ('ostré verzi' if SAVE_PAGE == 'index.html' else SAVE_PAGE), n2); ok &= n2 > 5
    p4.evaluate("localStorage.removeItem('%s');localStorage.removeItem('%s')" % (SK('pp_save'), SK('pp_auto')))
    p4.close()
    return ok


def quality_checks(b, ctx, url, errs, on_console):
    """Jen beta: tři úrovně kvality se načtou bez chyb (kompilace shaderů, konzole) a dělají, co mají. Automatika v Dockeru (SwiftShader) dá nízkou."""
    ok = True
    exp = {'low': (False, 1.0), 'mid': (True, 1.25), 'high': (True, 1.75)}   # (postprocessing, nejvyšší pixelRatio)
    for lv, via_bench in (('low', True), ('mid', False)):
        pq = ctx.new_page()
        pq.set_default_timeout(120000)
        pq.on('pageerror', lambda e, lv=lv: errs.append('kvalita %s: %s' % (lv, e)))
        pq.on('console', on_console)
        pq.route(BASE + '**', serve)
        if via_bench:   # #bench&q=low přebije uložené pp_q=high
            pq.goto(url + '#bench=2&q=' + lv)
            wait_js(pq, "window.__bench", 400)
            bq = pq.evaluate("window.__bench.q")
        else:
            pq.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % lv)
            pq.goto(url)
            wait_js(pq, "document.getElementById('go').disabled===false", 180)
            bq = lv
        pq.evaluate("()=>{const d=window.__dbg;d.renderer.compile(d.scene,d.camera)}")
        info = pq.evaluate("()=>({q:window.__q(),post:window.__dbg.post})")
        print('kvalita', lv, ':', json.dumps(info))
        good = bq == lv and info['q']['q'] == lv and info['post'] == exp[lv][0] and info['q']['pr'] <= exp[lv][1] + 1e-6
        print('  kvalita %s: %s' % (lv, 'OK' if good else 'SELHALO')); ok &= good
        pq.evaluate("localStorage.removeItem('pp_q')")   # nenechat mid/low pro další stránky kontextu
        pq.close()
    # automatika bez uložené volby (nový kontext = čisté úložiště): SwiftShader/slabá GPU = low
    c2 = b.new_context(viewport={'width': 1000, 'height': 600})
    pa = c2.new_page(); pa.set_default_timeout(120000)
    pa.on('pageerror', lambda e: errs.append('kvalita auto: %s' % e))
    pa.on('console', on_console)
    pa.route(BASE + '**', serve)
    pa.goto(url); wait_js(pa, "document.getElementById('go').disabled===false", 180)
    q = pa.evaluate("window.__q()")
    print('kvalita auto:', json.dumps(q))
    good = q['q'] in ('low', 'mid', 'high') and (not q['weak'] or q['q'] == 'low')
    print('  kvalita auto: %s' % ('OK' if good else 'SELHALO')); ok &= good
    c2.close()
    return ok


def run():
    url = BASE + TEST.replace(os.sep, '/')
    errs = []; ok = True
    def on_console(m):
        # chyby vždy; u bety i varování Three.js o zastaralém API (text začíná „THREE.“)
        if m.type == 'error':
            errs.append('console.error: ' + m.text); print('console.error:', m.text[:1500])
        elif BETA and ('WebGL:' in m.text or 'GL_INVALID' in m.text):
            errs.append('console.%s (WebGL): ' % m.type + m.text); print('console.%s (WebGL):' % m.type, m.text[:600])
        elif BETA and m.type == 'warning' and 'THREE.' in m.text:
            errs.append('console.warning: ' + m.text); print('console.warning:', m.text[:600])
    with sync_playwright() as p:
        b = p.chromium.launch(headless='--headed' not in sys.argv, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS','').split() or None)
        ctx = b.new_context(viewport={'width': 1440, 'height': 860})   # explicitní kontext: stránky v něm sdílejí localStorage
        pg = ctx.new_page()
        pg.add_init_script(SEED_JS)
        pg.add_init_script(GL_COUNTER_JS)
        if BETA:   # Docker = SwiftShader, automatika by dala nízkou kvalitu: výkon a snímky se měří na vysoké (stejně jako před zavedením úrovní)
            pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
        pg.route(BASE + '**', serve)
        pg.set_default_timeout(120000)  # softwarové WebGL v Dockeru: snímky a akce čekají na pomalé framy
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', on_console)
        if BETA:
            ok &= beta_checks(b, pg, url, errs)
        pg.goto(url)
        wait_js(pg, "document.getElementById('go').disabled===false", 180)
        pg.screenshot(path=f'{OUT}/01_menu.png')
        # rychlá bitva
        click(pg, '#mnav [data-tab=skirm]')
        if BETA:  # reálná smyčka by odehrála různý počet ticků (podle rychlosti snímků) = jiná bitva a jiné draw cally; start a pauza synchronně, simulaci řídí jen step()
            pg.wait_for_selector('#go', state='visible', timeout=60000)
            pg.evaluate("()=>{document.getElementById('go').click();window.__game.paused=true}"); pg.wait_for_timeout(2500)
            print('start bitvy: tick', pg.evaluate("()=>window.__game.tickNo"))
        else:
            click(pg, '#go'); pg.wait_for_timeout(2500)
        r = pg.evaluate("""()=>{const g=window.__game;const hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const HS=g.HERO[0];HS.rec=true;const h=g.spawn('hero',0,hq.x+30,hq.z+25);g.setSel([h]);
          g.heroXP(0,1500);const L=['A1','B1','C1','A2'].map(id=>g.treeLearn(0,id));g.heroGear(0,1);
          return {lvl:HS.lvl,learned:L,tree:HS.tree,hp:Math.round(h.maxhp)};}""")
        if BETA:  # kompilace všech programů: chyba shaderu přijde jako console.error ('THREE.WebGLProgram: Shader Error')
            pg.evaluate("()=>{const d=window.__dbg;d.renderer.compile(d.scene,d.camera)}")
            print('renderer.compile(scene, camera) proběhl')
            post = pg.evaluate("()=>window.__dbg.post")
            print('postprocessing (window.__dbg.post):', post); ok &= post is True
        print('velitel:', json.dumps(r, ensure_ascii=False))
        ok &= all(r['learned'])
        pg.keyboard.press('KeyK'); pg.wait_for_timeout(500); pg.screenshot(path=f'{OUT}/02_strom.png')
        pg.keyboard.press('Escape')
        # Reálná smyčka hry (počasí, bouře, déšť, boj) závisí na rychlosti CPU a měnila by měřený snímek.
        # Od teď simulaci řídí jen step(): hra se zastaví (proměnná paused, bez bannerů), snímky se jen vykreslují.
        if BETA:  # glTF modely se načítají za běhu: počet trojúhelníků je stabilní až po načtení všech (žádná hodnota 'loading')
            wait_js(pg, "window.__unitGlb&&Object.keys(window.__unitGlb).length>0&&Object.values(window.__unitGlb).every(v=>v!=='loading')", 120)
            # prostředí (fáze 9) a stromy Kenney se načítají asynchronně: bez čekání měří smoke jednou primitiva, jednou modely
            wait_js(pg, "Object.values(window.__natGlb||{}).every(v=>v!=='loading')&&Object.values(window.__envGlb||{}).every(v=>v!=='loading')", 240)
            print('prostředí glTF:', pg.evaluate("()=>window.__envGlb"))
            print('glTF modely:', pg.evaluate("()=>window.__unitGlb"))
        pg.evaluate("()=>{window.__game.paused=true}")
        sim_ms = pg.evaluate("()=>{const t=performance.now();window.__game.step(0.1,1200);return Math.round(performance.now()-t)}")
        bad = pg.evaluate("window.__game.ents.filter(e=>!e.dead&&!isFinite(e.hp)).length")
        print('simulace 120 s, jednotek s NaN HP:', bad); ok &= bad == 0
        pg.wait_for_timeout(1000)
        pg.screenshot(path=f'{OUT}/03_bitva.png')
        fs = pg.evaluate(FRAME_SAMPLES_JS)
        print('vzorky snímků:', json.dumps(fs, ensure_ascii=False))
        best = min(fs['samples'], key=lambda x: (x['calls'], x['tris']))
        ri = {'calls': best['calls'], 'tris': best['tris'], 'ents': fs['ents']}
        perf = {'calls': ri['calls'], 'tris': ri['tris'], 'sim_ms': sim_ms, 'ents': ri['ents'], 'seed': SEED}
        if BETA:  # diagnostika draw callů: co je ve scéně viditelné a ve frustu (jen výpis, nic netvrdí)
            print('scéna:', json.dumps(pg.evaluate(SCENE_DIAG_JS), ensure_ascii=False))
        print('výkon:', json.dumps(perf))
        ok &= perf_check(PAGE, perf)
        # benchmark #bench (krátký běh #bench=4): doběhne, vrátí rozumná čísla a nic neuloží
        pg.evaluate("localStorage.removeItem('%s');localStorage.removeItem('%s')" % (SK('pp_auto'), SK('pp_save')))
        pg.goto('about:blank')   # hra na této stránce by si za 90 s sama uložila pp_auto
        pb = ctx.new_page()
        pb.set_default_timeout(120000)
        pb.on('pageerror', lambda e: errs.append('bench: ' + str(e)))
        pb.on('console', lambda m: errs.append('bench console.error: ' + m.text) if m.type == 'error' else None)
        pb.route(BASE + '**', serve)
        pb.goto(url + '#bench=4')
        wait_js(pb, "window.__bench", 400)
        bn = pb.evaluate("window.__bench")
        print('bench:', json.dumps(bn))
        ok &= bn['fps_avg'] > 0 and bn['draw_calls'] > 0 and bn['triangles'] > 0
        ok &= bn['version'] == ('r187' if BETA else 'r128')
        ok &= bn.get('q') == ('high' if BETA else 'r128')
        if BETA:  # textury terénu (assets/textures) se musí opravdu načíst, selhání je jen console.warn
            tt = pb.evaluate("window.__terTex||null")
            print('textury terénu:', json.dumps(tt)); ok &= bool(tt and tt.get('ok'))
        sv = pb.evaluate("[localStorage.getItem('%s'),localStorage.getItem('%s'),localStorage.getItem('pp_auto'),localStorage.getItem('pp_save')]" % (SK('pp_auto'), SK('pp_save')))
        print('bench neukládá:', sv == [None] * 4); ok &= sv == [None] * 4
        pb.screenshot(path=f'{OUT}/05_bench.png')
        pb.evaluate("localStorage.removeItem('pp_camp')")   # čistý stav pro kampaň níž
        pb.close()
        if BETA:
            ok &= quality_checks(b, ctx, url, errs, on_console)
        if QUICK:
            b.close()
            print('chyby v konzoli:', errs[:5]); ok &= not errs
            print('VÝSLEDEK:', 'OK' if ok else 'SELHALO'); sys.exit(0 if ok else 1)
        # kampaň (čistý stav)
        pg.goto(url)   # pg je po benchi na about:blank, pp_camp smazán ještě na stránce benche
        wait_js(pg, "document.getElementById('go').disabled===false", 180)
        if BETA:   # kampaň 2: klasická mise 1 (c0) je dostupná po Výsadku u Chuchle a Noci v rokli
            pg.evaluate("()=>{localStorage.setItem('pp_camp2',JSON.stringify({v:2,fac:'pra',done:['vysadek','rokle'],choice:{},squad:[],hero:{lvl:1,xp:0,pts:1,tree:[],gear:[0,0,0],kills:0},t:1}));window.__game.camp2Load();}")
            click(pg, '#mnav [data-tab=camp]'); click(pg, '[data-c2="c0"]')   # mise může přenačíst stránku s jiným výsekem mapy
        else:
            click(pg, '#mnav [data-tab=camp]'); click(pg, '[data-cn="pra"]'); pg.wait_for_timeout(300)
            click(pg, '[data-cm="0"]')   # mise může přenačíst stránku s jiným výsekem mapy
        for _ in range(5):
            try:
                wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.CAMPI===0", 180); break
            except Exception:
                pg.wait_for_timeout(1500)
        pg.wait_for_timeout(800)
        pg.evaluate("()=>{const g=window.__game;g.SECTORS.slice(0,4).forEach(S=>{S.owner=0;S.cap=100});g.step(0.1,3)}")
        pg.wait_for_timeout(500)
        r = pg.evaluate("[window.__game.state, window.__game.CAMP&&window.__game.CAMP.done]")
        print('kampaň mise 1:', r); ok &= r[0] == 'over' and r[1] == [0]
        pg.screenshot(path=f'{OUT}/04_kampan.png')
        b.close()
    print('chyby v konzoli:', errs[:5]); ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO'); sys.exit(0 if ok else 1)

if __name__ == '__main__':
    main()
