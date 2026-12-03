"""Beta: test multiplayeru 1v1 (fáze 8, úkol 5): síť přes BroadcastChannel, lockstep, kontrola shody, pauza, odpojení
a deterministická Math. Jen beta/index.html.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/mp_beta.py
    ... --secs 100      # herní čas bitvy (výchozí 100 s)
    ... --lobby         # jen scénář lobby (krok 9)

Postup:
  1. Deterministická Math (beta/mp-math.js): porovnání s nativní Math na náhodných vstupech (rozsahy podle funkce)
     a speciálních hodnotách (NaN, ±Inf, ±0, meze). Rozdíl smí být nejvýš 2 ulp nebo 1e-15 relativně, speciální hodnoty přesně.
     Na stránce bez #mp musí zůstat nativní Math.
  2. Dvě stránky v jednom kontextu prohlížeče (BroadcastChannel): hostitel #boot={win:Zbraslav}&mp=KÓD&host=1&tr=bc,
     host #mp=KÓD&tr=bc. Host musí převzít výsek mapy od hostitele (přenačte stránku s rb=1), pak hra začne.
  3. Obě stránky se pumpují střídavě po dávkách snímků (virtuální hodiny tools/trailer/clock.js, vykreslení vypnuté).
     Každá stránka zadává povely jen za svůj tým (ME) přes issueCmd: stavba, výroba, pohyb, útok, stop, držet, rally, neplatné povely.
  4. V ~50 s hostitel pozastaví hru (pauza je synchronní na hranici tahu): obě stránky musí stát na stejném ticku se stejným
     stateHash() a stejným počtem provedených povelů obou týmů; pak pauzu zruší host (druhý hráč).
  5. Po --secs s: oba na stejném ticku (± zpoždění), výměna otisků proběhla (≥ 20×), žádný desync (window.__mpDesync), žádné chyby v konzoli.
  6. Hostitel ztratí spojení bez zprávy leave (__game.mpDrop) → druhá stránka do 25 s (virtuálního času) ukáže výhru „Soupeř se odpojil“.
     (Zavření stránky posílá leave a soupeř vyhraje hned.)
  7. Nová dvojice stránek; host uprostřed hry změní HP jedné jednotky → výměna otisků musí na obou stránkách ohlásit desync.
  Navíc: od 62 s simulovaný relay (bc se chová jako Supabase): ≤ 5 odeslaných zpráv/s na hráče, otisky se dál shodují.
  8. Negativní scénáře: cfg a deny od cizího id před startem se ignorují (a hra pak normálně začne), tah s n mimo okno
     a tah s 1000 ids ukončí hru („Spojení ukončeno“), kód místnosti kratší než 8 znaků → hláška.
  9. Lobby (úkol 6): Hra pro dva v menu → Založit hru (kód ≥ 12 znaků v odkazu) → druhá stránka otevře odkaz → přezdívky s HTML jako text →
     Zrušit hosta → znovu → hostitel klikne Spustit (do té doby hra nezačne) → shodné otisky → konec → Odveta (nová místnost -r2, shodné otisky);
     snímky tests/out/beta/mp_lobby*.png (1280 px a 360 px, panel se musí vejít).
  Starší scénáře startují hostitele s &as=1 (hra začne hned po připojení, bez kliknutí).
Návratový kód 0 = OK, 1 = chyba.
"""
import os, sys, json, time as _time
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, serve
from playwright.sync_api import sync_playwright

SECS = float(sys.argv[sys.argv.index('--secs') + 1]) if '--secs' in sys.argv else 100.0
CLOCK = os.path.join(ROOT, 'tools', 'trailer', 'clock.js')
CODE = 'testroom%05d' % (os.getpid() % 100000)   # kód místnosti musí mít 8–40 znaků

# povely jednoho hráče (jen za svůj tým ME) přes issueCmd; počítadla provedených povelů obou týmů přes obal execCmd
DRIVER = r"""__mpDrv:(window.__mpDrvInstall=function(){
  var D=window.__mpd={n:0,cov:{},bad:0,log:[]};
  var oe=execCmd;execCmd=function(t,c){var ok=oe(t,c);var k=(ok?'t':'x')+t+'_'+(c&&c.c);D.cov[k]=(D.cov[k]||0)+1;return ok;};
  var cmd=function(c){D.n++;issueCmd(c);};
  var hqT=function(t){return ents.find(function(e){return !e.dead&&e.team===t&&e.type==='hq';});};
  var unitsT=function(t,f){return ents.filter(function(e){return !e.dead&&e.team===t&&!e.b&&f(e);}).map(function(e){return e.id;});};
  var bldT=function(t,ty){return ents.filter(function(e){return !e.dead&&e.team===t&&e.b&&e.type===ty;}).map(function(e){return e.id;});};
  var foeOf=function(e){var b=null,bd=1e18;ents.forEach(function(u){if(u.dead||u.team===e.team||u.osm)return;var d=Math.hypot(u.x-e.x,u.z-e.z);if(d<bd){bd=d;b=u;}});return b;};
  var spot=function(type,hq,r0,r1,tm){for(var r=r0;r<=r1;r+=10)for(var k=0;k<12;k++){var a=k*Math.PI/6,x=hq.x+Math.cos(a)*r,z=hq.z+Math.sin(a)*r;if(validSpot(tm,type,x,z))return [x,z];}return null;};
  var plan=function(tk){
    var t=ME,hq=hqT(t),fo=hqT(1-t);if(!hq||!fo)return;
    var mx=(hq.x+fo.x)/2,mz=(hq.z+fo.z)/2;
    if(tk===150){var sp=spot('barracks',hq,50,150,t);if(sp)cmd({c:'bd',t:'barracks',x:sp[0],z:sp[1]});
      var us=unitsT(t,function(e){return e.type!=='harv'&&e.type!=='scout';});if(us.length)cmd({c:'am',ids:us,x:mx+(t?25:-25),z:mz});D.log.push('5 s kasárna '+(sp?'ano':'ne'));}
    if(tk===300){cmd({c:'tr',t:'soldier'});cmd({c:'tr',t:'scout'});}
    if(tk===450){var pp=spot('power',hq,50,170,t);if(pp)cmd({c:'bd',t:'power',x:pp[0],z:pp[1]});}
    if(tk===600){var br=bldT(t,'barracks').concat(bldT(t,'hq'));if(br.length)cmd({c:'rl',ids:br,x:hq.x+(t?-40:40),z:hq.z+40});}
    if(tk>=450&&tk%300===0)cmd({c:'tr',t:'soldier'});
    if(tk===900){var um=unitsT(t,function(e){return e.type!=='harv';});if(um.length)cmd({c:'mv',ids:um,x:hq.x+(t?-60:60),z:hq.z+60});}
    if(tk===1350){var sc=ents.find(function(e){return !e.dead&&e.team===t&&!e.b&&e.def.dmg;}),fe=sc?foeOf(sc):null;if(sc&&fe)cmd({c:'at',ids:[sc.id],x:fe.x,z:fe.z,tid:fe.id});}
    if(tk===1800){var hv=unitsT(t,function(e){return e.type==='soldier';}).slice(0,2);if(hv.length){cmd({c:'st',ids:hv});cmd({c:'hd',ids:hv});}}
    if(tk===2100){var ua=unitsT(t,function(e){return e.def.dmg;});if(ua.length)cmd({c:'am',ids:ua,x:mx,z:mz});}
    if(tk===2400){var f0=unitsT(1-t,function(){return true;});   // neplatné povely: cizí jednotky, NaN, neznámý typ, mimo mapu, stavba v mlze
      cmd({c:'mv',ids:f0.slice(0,3),x:0,z:0});cmd({c:'bd',t:'barracks',x:NaN,z:0});cmd({c:'xx'});cmd({c:'tr',t:'tank',ids:'a'});cmd({c:'mv',ids:[1,2],x:1e9,z:0});
      cmd({c:'bd',t:'barracks',x:fo.x+60,z:fo.z+60});cmd({c:'sl',id:fo.id,k:'nuke',x:0,z:0});cmd({c:'hg',n:7});D.bad+=8;}
  };
  var os=simTick;simTick=function(dt){os(dt);if(state==='play')plan(tickNo);};
},1),__noRender:(renderFrame=function(){},1),"""
smoke.EXTRA += DRIVER

errs = []


def setup(pg, name, q):
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script(path=CLOCK)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}" % q)
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('%s pageerror: %s %s' % (name, e, (getattr(e, 'stack', '') or '')[:400])))
    pg.on('console', lambda m: errs.append('%s console.error: %s' % (name, m.text)) if m.type == 'error' and 'Failed to load resource' not in m.text else None)


def pump(pg, n, dt=1000 / 30):
    try:
        pg.evaluate('([n,dt])=>{for(let i=0;i<n;i++)window.__pump(dt)}', [n, dt])
    except Exception:
        pass  # stránka se právě přenačítá (host přebírá výsek mapy)


def ev(pg, expr, dflt=None):
    try:
        return pg.evaluate('()=>(' + expr + ')')
    except Exception:
        return dflt


def wait_pages(pages, expr, max_s, frames=3):
    """Pumpuje všechny stránky, dokud výraz neplatí na všech."""
    end = _time.time() + max_s
    while _time.time() < end:
        for p in pages:
            pump(p, frames)
        if all(ev(p, '!!(' + expr + ')', False) for p in pages):
            return
        _time.sleep(0.15)
    raise TimeoutError('nesplněno do %d s: %s; chyby: %s; stav: %s' % (max_s, expr, errs[:3], [ev(p, 'window.__game&&window.__game.mp&&window.__game.mp()') for p in pages]))


MATH_JS = r"""()=>{
  const P=window.PPMATH,N=P.native,F=P.fn,out={};
  const b=new Float64Array(1),bi=new BigInt64Array(b.buffer);
  const ord=x=>{b[0]=x;let v=bi[0];return v<0n?-(v&0x7fffffffffffffffn):v;};
  const cmp=(a,c)=>{if(Object.is(a,c))return [0,0];if(a!==a||c!==c)return [1e9,1];let d=ord(a)-ord(c);if(d<0n)d=-d;const r=Math.abs(a-c)/Math.max(Math.abs(a),Math.abs(c));return [Number(d),r];};
  let s=987654321;const R=()=>{s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};
  const rngs={sin:[[-7,7],[-1e4,1e4],[-1e9,1e9],[-1e300,1e300]],cos:[[-7,7],[-1e4,1e4],[-1e9,1e9],[-1e300,1e300]],tan:[[-7,7],[-1e4,1e4],[-1e9,1e9]],
    atan:[[-5,5],[-1e20,1e20]],asin:[[-1,1]],acos:[[-1,1]],exp:[[-745,709],[-3,3]],log:[[0,10],[0,1e300],[0,1e-300]],log2:[[0,10],[0,1e300]],log10:[[0,10],[0,1e300]],
    cbrt:[[-1e3,1e3],[-1e300,1e300]],sinh:[[-30,30],[-709,709]],cosh:[[-30,30],[-709,709]],tanh:[[-30,30],[-2,2]]};
  const sp=[NaN,Infinity,-Infinity,0,-0,1,-1,0.5,-0.5,2,-2,3,Math.PI,-Math.PI,Math.PI/2,-Math.PI/2,Math.PI/4,1e-310,5e-324,-5e-324,1.7976931348623157e308,-1.7976931348623157e308,1e-20,709.7,-745.2,746,22,1e6,2**53,0.1];
  const worst={},bad=[];
  const chk=(name,args,exact)=>{const a=F[name](...args),c=N[name](...args);const [u,r]=cmp(a,c);
    if(exact?!(Object.is(a,c)||(u<=1&&a===a&&isFinite(a))):(u>2&&r>1e-15)){if(bad.length<20)bad.push([name,args,a,c,u]);}
    if(!worst[name]||u>worst[name][0])worst[name]=[u,r,args];};
  for(const k in rngs){for(const [lo,hi] of rngs[k])for(let i=0;i<4000;i++)chk(k,[lo+(hi-lo)*R()]);for(const x of sp)chk(k,[x],true);}
  for(let i=0;i<8000;i++){chk('atan2',[(R()*2-1)*10**(R()*10-5),(R()*2-1)*10**(R()*10-5)]);}
  for(const x of sp)for(const y of sp)chk('atan2',[x,y],true);
  for(let i=0;i<6000;i++){chk('pow',[R()*100,(R()*2-1)*50]);chk('pow',[(R()*2-1)*10,Math.round((R()*2-1)*30)]);chk('pow',[R()*2,(R()*2-1)*1000]);}
  for(const x of sp)for(const y of sp)chk('pow',[x,y],true);
  for(let i=0;i<8000;i++){chk('hypot',[(R()*2-1)*1e3,(R()*2-1)*1e3]);chk('hypot',[(R()*2-1)*1e3,(R()*2-1)*1e3,(R()*2-1)*1e3]);}
  for(const x of sp)for(const y of sp)chk('hypot',[x,y],true);
  chk('hypot',[],true);chk('hypot',[NaN,Infinity],true);chk('hypot',[-0],true);
  for(const k in worst)out[k]=worst[k][0];
  return {worst:out,bad:bad.map(x=>JSON.stringify(x)),on:P.on,mathIs:Math.sin===F.sin&&Math.atan2===F.atan2&&Math.hypot===F.hypot};
}"""


def math_test(pg, expect_on):
    r = pg.evaluate(MATH_JS)
    print('  deterministická Math: max. rozdíl proti nativní (ulp):', ', '.join('%s=%s' % kv for kv in sorted(r['worst'].items())))
    ok = not r['bad'] and r['on'] == expect_on and r['mathIs'] == expect_on
    if r['bad']:
        print('  ROZDÍL:', '\n    '.join(r['bad']))
    if r['on'] != expect_on or r['mathIs'] != expect_on:
        print('  CHYBA: PPMATH.on=%s, Math nahrazena=%s, čekáno %s' % (r['on'], r['mathIs'], expect_on))
    return ok


def st(pg):
    return pg.evaluate("()=>Object.assign(window.__game.mp(),{time:window.__game.time,state:window.__game.state,desync:window.__mpDesync||null,n:window.__mpd?window.__mpd.n:0})")


def lobby_test(ctx):
    """Lobby (úkol 6): menu → Založit hru → odkaz → druhá stránka → přezdívky jako text → Zrušit hosta → znovu → Spustit → hra → konec → Odveta."""
    import re
    ok = True
    outd = os.path.join(ROOT, 'tests', 'out', 'beta'); os.makedirs(outd, exist_ok=True)
    NA, NB = '<b>x</b>', '<i>y</i>&amp;'
    a = ctx.new_page(); setup(a, 'LA', 'high')
    a.goto(BASE + TEST.replace(os.sep, '/') + '#tr=bc')
    wait_pages([a], "document.getElementById('go')&&document.getElementById('go').disabled===false", 240)
    smoke.click(a, '#mnav [data-tab=mp]')
    smoke.click(a, '[data-mpfc=poust]')
    a.eval_on_selector('#mpwin', "e=>{e.value='zbraslav';e.dispatchEvent(new Event('change',{bubbles:true}))}")
    a.eval_on_selector('#mpnick0', "(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}", NA)
    smoke.click(a, '[data-act=mpcreate]')
    wait_pages([a], "window.__game&&window.__game.mp&&window.__game.mp().phase==='host'", 240)
    link = ev(a, "document.getElementById('mplink').value", '')
    m = re.search(r'#mp=([A-Za-z0-9]+)&tr=bc$', link)
    good = bool(m) and len(m.group(1)) >= 12 and 'host=1' not in link and ev(a, 'window.__game.mp().code', '') == (m.group(1) if m else None)
    print('  lobby: odkaz pro soupeře %s: %s' % ('OK' if good else 'CHYBA', link)); ok &= good
    win = ev(a, '[window.__game.HALF]')
    print('  lobby: stav hostitele: %s' % ev(a, 'document.getElementById("mpsttx").textContent'))

    def join(name):
        pg = ctx.new_page(); setup(pg, name, 'low')
        pg.add_init_script("try{localStorage.setItem('pp_mpnick',%s)}catch(e){}" % json.dumps(NB))
        pg.goto(link)
        return pg
    b = join('LB')
    ready = "(function(m){return m.ready||m.phase==='ready'})(window.__game.mp())"
    wait_pages([a, b], "window.__game&&window.__game.mp&&" + ready, 300)
    for pg in (a, b):
        pump(pg, 60)
    ma, mb = ev(a, 'window.__game.mp()'), ev(b, 'window.__game.mp()')
    if ma['play'] or mb['play']:
        print('CHYBA: hra začala bez kliknutí hostitele'); ok = False
    fa = ev(a, "[document.getElementById('mpfoe').textContent,document.querySelectorAll('#mpst #mpfoe *').length,document.getElementById('mpgo').disabled]")
    fb = ev(b, "[document.getElementById('mpfoe').textContent,document.querySelectorAll('#mpst #mpfoe *').length,document.getElementById('mpgo').style.display]")
    print('  lobby: hostitel vidí soupeře %r, host vidí %r, tlačítko Spustit %s' % (fa, fb, 'aktivní' if fa and not fa[2] else 'zablokované'))
    if not fa or fa[0] != NB or fa[1] != 0 or fa[2] or not fb or fb[0] != NA or fb[1] != 0 or fb[2] != 'none':
        print('CHYBA: přezdívky nebo tlačítko Spustit'); ok = False
    if 'Spojení:' not in (ev(a, 'document.getElementById("mpsttx").textContent', '') or ''):
        print('CHYBA: lobby neukazuje stav spojení'); ok = False
    # snímky a vejde se na 360 px
    for pg, nm in ((a, 'mp_lobby'), (b, 'mp_lobby_host')):
        pg.set_viewport_size({'width': 1280, 'height': 720}); pump(pg, 5)
        pg.screenshot(path=os.path.join(outd, nm + '.png'))
        pg.set_viewport_size({'width': 360, 'height': 640}); pump(pg, 5)
        pg.screenshot(path=os.path.join(outd, nm + '_360.png'))
        r = ev(pg, "(function(){var e=document.getElementById('mpst').getBoundingClientRect(),l=document.getElementById('mplb').getBoundingClientRect();return [e.left,e.right,e.top,e.bottom,innerWidth,innerHeight,document.documentElement.scrollWidth]})()")
        fit = r and r[0] >= 0 and r[1] <= r[4] and r[2] >= 0 and r[3] <= r[5] and r[6] <= r[4]
        print('  lobby 360 px (%s): panel %s %s' % (nm, [round(x) for x in r], 'se vejde' if fit else 'NEVEJDE SE')); ok &= bool(fit)
        pg.set_viewport_size({'width': 480, 'height': 300})
    # host zruší: hostitel se vrátí do čekání
    smoke.click(b, '#mpstx')
    for i in range(20):
        pump(a, 5); _time.sleep(0.1)
    ra = ev(a, "[window.__game.mp().ready,window.__game.mp().cand,document.getElementById('mpfoe').textContent]")
    print('  lobby: po zrušení hosta hostitel %s' % ra)
    if ra != [False, False, '–']:
        print('CHYBA: hostitel po odchodu hosta nečeká znovu'); ok = False
    b.close()
    b = join('LB2')
    wait_pages([a, b], "window.__game&&window.__game.mp&&" + ready, 300)
    for pg in (a, b):
        pump(pg, 30)
    # falešný timeout: hostitel zahodí hosta (lastRx hluboko v minulosti), host dostane deny 'gone' a musí se připojit znovu
    a.evaluate('()=>window.__game.mpTestRx(70000)')
    dropped = False
    for i in range(30):
        pump(a, 5); _time.sleep(0.1)
        if ev(a, 'window.__game.mp().ready') is False:
            dropped = True; break
    print('  lobby: falešný timeout, hostitel hosta zahodil: %s' % dropped)
    if not dropped:
        print('CHYBA: hostitel host nezahodil'); ok = False
    rej = False
    for i in range(120):
        pump(a, 5); pump(b, 5); _time.sleep(0.1)
        if ev(a, 'window.__game.mp().ready') and ev(b, "window.__game.mp().phase")=='ready':
            rej = True; break
    print('  lobby: host se po zahození připojil znovu: %s' % rej)
    if not rej:
        print('CHYBA: slepá ulička po falešném timeoutu'); ok = False
    # třetí příchozí dostane odpověď 'Hra je plná'
    c3 = join('LC')
    full = False
    wait_pages([c3], "window.__game&&window.__game.mp&&window.__game.mp().phase==='hello'", 300)
    for i in range(80):
        pump(a, 5); pump(c3, 5); _time.sleep(0.1)
        if 'plná' in (ev(c3, "document.getElementById('mpsttx').textContent", '') or ''):
            full = True; break
    print('  lobby: třetí příchozí vidí „Hra je plná“: %s' % full)
    if not full:
        print('CHYBA: třetí příchozí nedostal odpověď'); ok = False
    c3.close()
    smoke.click(a, '#mpgo')
    wait_pages([a, b], "window.__game.mp().play&&window.__game.mp().hashN>=2", 400, frames=8)
    sa, sb = st(a), st(b)
    print('  lobby: hra běží, tick %d / %d, shodných otisků %d / %d, ME %s / %s' % (sa['tick'], sb['tick'], sa['hashN'], sb['hashN'], sa['me'], sb['me']))
    if sa['desync'] or sb['desync'] or sa['me'] != 0 or sb['me'] != 1 or sa['hashOk'] < 0 or sb['hashOk'] < 0:
        print('CHYBA: hra z lobby se rozjela'); ok = False
    cfg = [ev(x, '[window.__game.HALF,window.__game.mp().code]') for x in (a, b)]
    code1 = cfg[0][1]
    # konec hry, odveta
    for pg in (a, b):
        pg.evaluate('()=>window.__game.mpTestEnd(1)')
    wait_pages([a, b], "window.__game.state==='over'&&document.getElementById('mprm')", 60)
    smoke.click(a, '#mprm')
    for pg in (a, b):
        pump(pg, 20)
    ta, tb = ev(a, "document.querySelector('#mprm small').textContent"), ev(b, "document.querySelector('#mprm small').textContent")
    print('  odveta: po kliknutí hostitele: hostitel „%s“, host „%s“' % (ta, tb))
    if ta != 'čekám na soupeře' or tb != 'soupeř chce odvetu':
        print('CHYBA: stav tlačítka Odveta'); ok = False
    smoke.click(b, '#mprm')
    wait_pages([a, b], "window.__game&&window.__game.mp&&window.__game.mp().play&&window.__game.mp().hashN>=2&&window.__game.mp().code.slice(-3)==='-r2'", 500, frames=8)
    sa, sb = st(a), st(b)
    c2 = ev(a, 'window.__game.mp().code')
    print('  odveta: nová hra v místnosti %s, tick %d / %d, shodných otisků %d / %d, výsek %s' % (c2, sa['tick'], sb['tick'], sa['hashN'], sb['hashN'], [ev(x, 'window.__game.HALF') for x in (a, b)]))
    if sa['desync'] or sb['desync'] or sa['hashOk'] < 0 or sb['hashOk'] < 0 or c2 != code1 + '-r2' or ev(b, 'window.__game.mp().code') != c2:
        print('CHYBA: odveta'); ok = False
    a.close(); b.close()
    return ok


def run_lobby():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 480, 'height': 300}, device_scale_factor=1)
        ok = lobby_test(ctx)
        ctx.close(); b.close()
    print('chyby v konzoli:', errs[:8])
    ok = ok and not errs
    print('VÝSLEDEK (jen lobby):', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 480, 'height': 300}, device_scale_factor=1)
        t0 = _time.time()
        # --- 1. stránka bez #mp: nativní Math ---
        sp = ctx.new_page(); setup(sp, 'SP', 'low')
        sp.goto(BASE + TEST.replace(os.sep, '/'))
        wait_pages([sp], "document.getElementById('go')&&document.getElementById('go').disabled===false", 240)
        on = sp.evaluate('()=>!!(window.PPMATH&&window.PPMATH.on)')
        print('Hra jednoho hráče: deterministická Math %s' % ('ZAPNUTÁ (chyba)' if on else 'vypnutá (nativní)'))
        ok &= not on
        sp.close()
        # --- 2. hostitel a host ---
        win = json.dumps({'win': [-1100, 900, 2000]}, separators=(',', ':'))
        from urllib.parse import quote
        host = ctx.new_page(); setup(host, 'HOST', 'high')
        host.goto(BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(win) + '&mp=' + CODE + '&host=1&as=1&tr=bc')
        wait_pages([host], "window.__game&&window.__game.mp&&window.__game.mp().phase==='host'", 240)
        print('hostitel čeká po %.0f s: %s' % (_time.time() - t0, ev(host, 'window.__game.mp().info')))
        print('Math na stránce hostitele:'); ok &= math_test(host, True)
        guest = ctx.new_page(); setup(guest, 'GUEST', 'low')
        guest.goto(BASE + TEST.replace(os.sep, '/') + '#mp=' + CODE + '&tr=bc')
        pages = [host, guest]
        wait_pages(pages, "window.__game&&window.__game.mp&&window.__game.mp().play", 300)
        nav = ev(guest, 'performance.getEntriesByType("navigation")[0].type')
        print('hra začala po %.0f s (host převzal výsek přenačtením stránky: %s)' % (_time.time() - t0, 'ano' if nav == 'reload' else 'NE (%s)' % nav))
        if nav != 'reload':
            ok = False
        for pg in pages:
            pg.evaluate('()=>window.__mpDrvInstall()')
        s0, s1 = st(host), st(guest)
        print('  hostitel ME=%s, host ME=%s, výsek hostitele %s, hosta %s' % (s0['me'], s1['me'], ev(host, '[window.__game.HALF]'), ev(guest, '[window.__game.HALF]')))
        if s0['me'] != 0 or s1['me'] != 1:
            print('CHYBA: role'); ok = False
        # --- 3. bitva, střídavé pumpování ---
        t1 = _time.time(); paused_done = False; pause_req = False; last = -1; pz_t = None; relay0 = None; RELAY_T = 62.0
        while True:
            pump(host, 8); pump(guest, 8)
            a, c = st(host), st(guest)
            if a['desync'] or c['desync']:
                print('DESYNC:', a['desync'], c['desync']); ok = False; break
            if a['state'] != 'play' or c['state'] != 'play':
                print('hra skončila předčasně: host %s, host2 %s (%.1f s)' % (a['state'], c['state'], a['time'])); ok = False; break
            if int(a['time']) // 10 != last:
                last = int(a['time']) // 10
                print('  herní čas %.1f / %.1f s, tick %d / %d, otisků %d / %d, %s, čekání %s/%s (%.0f s reálně)' % (a['time'], c['time'], a['tick'], c['tick'], a['hashN'], c['hashN'], a['path'], a['waiting'], c['waiting'], _time.time() - t1))
            if not pause_req and a['time'] >= 50:
                host.evaluate('()=>window.__game.mpPause()'); pause_req = True
            if pause_req and not paused_done and a['paused'] and c['paused']:
                h0, h1 = host.evaluate('()=>window.__game.stateHash()'), guest.evaluate('()=>window.__game.stateHash()')
                cv0, cv1 = host.evaluate('()=>window.__mpd.cov'), guest.evaluate('()=>window.__mpd.cov')
                print('  PAUZA: tick %d / %d, stateHash %s / %s, pauzy %s / %s' % (a['tick'], c['tick'], h0, h1, a['pauses'], c['pauses']))
                print('  povely (t=provedeno, x=zahozeno, tým_typ): %s' % json.dumps(cv0, sort_keys=True))
                if a['tick'] != c['tick'] or h0 != h1 or cv0 != cv1:
                    print('CHYBA: při pauze se stránky liší (povely host2: %s)' % json.dumps(cv1, sort_keys=True)); ok = False
                pump(host, 30); pump(guest, 30)
                a2, c2 = st(host), st(guest)
                if a2['tick'] != a['tick'] or c2['tick'] != c['tick']:
                    print('CHYBA: simulace během pauzy běžela'); ok = False
                guest.evaluate('()=>window.__game.mpPause()')   # druhý hráč pauzu zruší
                paused_done = True; pz_t = a['tick']
            if relay0 is None and paused_done and a['time'] >= RELAY_T - 2:   # simulovaný relay (bc se chová jako Supabase): méně zpráv
                for x in pages:
                    x.evaluate('()=>window.__game.mpRelaySim(true)')
                relay0 = 'on'
            if relay0 == 'on' and a['time'] >= RELAY_T and c['time'] >= RELAY_T:
                relay0 = (a['txN'], c['txN'], a['time'], c['time'], a['hashN'], c['hashN'])
            if a['time'] >= SECS and c['time'] >= SECS:
                break
            if _time.time() - t1 > 1500:
                print('CHYBA: bitva nedoběhla v časovém limitu'); ok = False; break
        a, c = st(host), st(guest)
        print('konec bitvy: herní čas %.1f / %.1f s, tick %d / %d, otisků shodných %d / %d (poslední tah %d / %d), povelů zadáno %d / %d, cesta %s, za %.0f s'
              % (a['time'], c['time'], a['tick'], c['tick'], a['hashN'], c['hashN'], a['hashOk'], c['hashOk'], a['n'], c['n'], a['path'], _time.time() - t1))
        if isinstance(relay0, tuple):
            ra = (a['txN'] - relay0[0]) / max(1e-6, a['time'] - relay0[2]); rc = (c['txN'] - relay0[1]) / max(1e-6, c['time'] - relay0[3])
            print('relay (simulovaný): odesláno %.2f / %.2f zpráv/s na hráče za %.0f s, nových shodných otisků %d / %d' % (ra, rc, a['time'] - relay0[2], a['hashN'] - relay0[4], c['hashN'] - relay0[5]))
            if ra > 5 or rc > 5:
                print('CHYBA: relay posílá víc než 5 zpráv/s'); ok = False
            if min(a['hashN'] - relay0[4], c['hashN'] - relay0[5]) < 3 and SECS - RELAY_T >= 25:
                print('CHYBA: v relayi se neporovnaly otisky'); ok = False
        else:
            print('CHYBA: měření relaye neproběhlo'); ok = False
        if abs(a['tick'] - c['tick']) > 3 * 6:
            print('CHYBA: rozdíl ticků %d' % abs(a['tick'] - c['tick'])); ok = False
        if min(a['hashN'], c['hashN']) < 15 and SECS >= 90:
            print('CHYBA: málo porovnaných otisků'); ok = False
        if not paused_done:
            print('CHYBA: pauza neproběhla'); ok = False
        elif a['paused'] or c['paused']:
            print('CHYBA: pauza nebyla zrušena'); ok = False
        cvf = host.evaluate('()=>window.__mpd.cov')
        need = [k for k in ('t0_bd', 't0_tr', 't0_am', 't0_mv', 't0_at', 't0_st', 't0_hd', 't0_rl', 't1_bd', 't1_tr', 't1_am', 't1_mv', 't1_at', 't1_st', 't1_hd', 't1_rl') if not cvf.get(k)]
        if need or cvf.get('x0_mv', 0) + cvf.get('x0_bd', 0) < 2 or cvf.get('x1_mv', 0) + cvf.get('x1_bd', 0) < 2:
            print('CHYBA: chybí provedené / zahozené povely %s (%s)' % (need, json.dumps(cvf, sort_keys=True))); ok = False
        # --- 6. výpadek hostitele (bez zprávy leave, jako spadlé spojení), pak zavření stránky ---
        host.evaluate('()=>window.__game.mpDrop()')
        tg0 = ev(guest, 'performance.now()')
        won = False
        for i in range(80):
            pump(guest, 10)
            r = ev(guest, "({state:window.__game.state,mt:document.getElementById('mt').textContent,ms:document.getElementById('ms').textContent,vt:performance.now()})", {})
            if r.get('state') == 'over':
                print('po zavření hostitele: %s – %s (za %.1f s virtuálního času)' % (r['mt'], r['ms'], (r['vt'] - tg0) / 1000))
                won = r['mt'].startswith('Vítězství') and 'odpojil' in r['ms'] and (r['vt'] - tg0) / 1000 <= 25
                break
        if not won:
            print('CHYBA: host nevyhrál odpojením do 25 s: %s' % ev(guest, "({state:window.__game.state,mp:window.__game.mp()})")); ok = False
        host.close()
        print('Math na stránce hosta (po hře):'); ok &= math_test(guest, True)
        guest.close()
        # --- 7. kontrola shody musí odhalit rozjetou simulaci: host změní HP jedné jednotky ---
        h2 = ctx.new_page(); setup(h2, 'H2', 'low')
        h2.goto(BASE + TEST.replace(os.sep, '/') + '#mp=' + CODE + 'd&host=1&as=1&tr=bc')
        wait_pages([h2], "window.__game&&window.__game.mp&&window.__game.mp().phase==='host'", 240)
        g2 = ctx.new_page(); setup(g2, 'G2', 'low')
        g2.goto(BASE + TEST.replace(os.sep, '/') + '#mp=' + CODE + 'd&tr=bc')
        wait_pages([h2, g2], "window.__game&&window.__game.mp&&window.__game.mp().play&&window.__game.tickNo>120", 300)
        g2.evaluate("()=>{const u=window.__game.ents.find(e=>!e.dead&&!e.b&&e.team===1);u.hp-=0.5;}")
        for i in range(60):
            pump(h2, 8); pump(g2, 8)
            if all(ev(x, "window.__game.state==='over'", False) for x in (h2, g2)):
                break
        dd = [ev(x, "({d:window.__mpDesync||null,mt:document.getElementById('mt').textContent})", {}) for x in (h2, g2)]
        print('rozjetá simulace (HP jednotky hosta -0,5):', ' | '.join('%s, %s' % (x.get('mt'), x.get('d')) for x in dd))
        if not all(x.get('d') and 'desync' in (x.get('mt') or '') for x in dd):
            print('CHYBA: desync nebyl odhalen na obou stránkách'); ok = False
        errs[:] = [e for e in errs if not (e.startswith(('H2 console.error', 'G2 console.error')) and 'desync' in e)]   # očekávané hlášení desyncu
        h2.close(); g2.close()
        # --- 8. negativní scénáře: podvržené cfg/deny před startem, tah mimo okno, tah s 1000 ids, krátký kód ---
        def inject(pg, code, env):
            pg.evaluate("([c,e])=>{const b=new BroadcastChannel('pp-mp-'+c);b.postMessage(JSON.stringify(e));setTimeout(()=>b.close(),500);}", [code, env])
        def ended_bad(pg, what):
            for i in range(40):
                pump(pg, 5)
                r = ev(pg, "({state:window.__game.state,mt:document.getElementById('mt').textContent})", {})
                if r.get('state') == 'over':
                    break
            good = r.get('state') == 'over' and 'Spojení ukončeno' in (r.get('mt') or '')
            print('  %s: %s' % (what, 'odmítnuto, hra ukončena (%s)' % r.get('mt') if good else 'NEODMÍTNUTO %s' % r))
            return good
        C3 = CODE + 'neg'
        g3 = ctx.new_page(); setup(g3, 'G3', 'low')
        g3.goto(BASE + TEST.replace(os.sep, '/') + '#mp=' + C3 + '&tr=bc')
        wait_pages([g3], "window.__game&&window.__game.mp&&window.__game.mp().phase==='hello'", 240)
        g3.evaluate('()=>{window.__evilMark=1}')
        inject(g3, C3, {'f': 'evil1', 'to': None, 'd': {'t': 'cfg', 'win': [-1100, 900, 2000], 'fac': 'pra', 'seed': 1, 'diff': 'normal'}})
        inject(g3, C3, {'f': 'evil1', 'to': None, 'd': {'t': 'deny', 'why': 'ver'}})
        for i in range(10):
            pump(g3, 3); _time.sleep(0.1)
        r = ev(g3, "({ph:window.__game.mp().phase,mark:window.__evilMark,host:window.__game.mp().hostId})", {})
        ign = r.get('ph') == 'hello' and r.get('mark') == 1 and not r.get('host')
        print('  podvržené cfg a deny od cizího id: %s (%s)' % ('ignorováno' if ign else 'NEIGNOROVÁNO', r))
        ok &= ign
        h3 = ctx.new_page(); setup(h3, 'H3', 'low')
        h3.goto(BASE + TEST.replace(os.sep, '/') + '#mp=' + C3 + '&host=1&as=1&tr=bc')
        wait_pages([h3, g3], "window.__game&&window.__game.mp&&window.__game.mp().play&&window.__game.tickNo>30", 300)
        m3 = g3.evaluate('()=>window.__game.mp()')
        inject(g3, C3, {'f': m3['peer'], 'to': None, 'd': {'t': 'turn', 'n': m3['entered'] + 60, 'c': []}})
        ok &= ended_bad(g3, 'tah s n mimo okno')
        h3.close(); g3.close()
        C4 = CODE + 'ids'
        h4 = ctx.new_page(); setup(h4, 'H4', 'low')
        h4.goto(BASE + TEST.replace(os.sep, '/') + '#mp=' + C4 + '&host=1&as=1&tr=bc')
        wait_pages([h4], "window.__game&&window.__game.mp&&window.__game.mp().phase==='host'", 240)
        g4 = ctx.new_page(); setup(g4, 'G4', 'low')
        g4.goto(BASE + TEST.replace(os.sep, '/') + '#mp=' + C4 + '&tr=bc')
        wait_pages([h4, g4], "window.__game&&window.__game.mp&&window.__game.mp().play&&window.__game.tickNo>30", 300)
        m4 = g4.evaluate('()=>window.__game.mp()')
        big = [{'c': 'mv', 'ids': list(range(1, 401)), 'x': 0, 'z': 0}, {'c': 'mv', 'ids': list(range(401, 801)), 'x': 0, 'z': 0}, {'c': 'mv', 'ids': list(range(801, 1001)), 'x': 0, 'z': 0}]
        inject(g4, C4, {'f': m4['peer'], 'to': None, 'd': {'t': 'turn', 'n': m4['rNext'], 'c': big}})
        ok &= ended_bad(g4, 'tah s 1000 ids')
        h4.close(); g4.close()
        g5 = ctx.new_page(); setup(g5, 'G5', 'low')
        g5.goto(BASE + TEST.replace(os.sep, '/') + '#mp=abc12&tr=bc')
        wait_pages([g5], "window.__game&&window.__game.mp&&window.__game.mp().phase==='fail'", 240)
        inf = ev(g5, "window.__game.mp().info", '')
        sk = 'Neplatný kód' in inf and not ev(g5, 'window.PPMATH.on', True)
        print('  krátký kód místnosti: %s' % (inf if sk else 'CHYBA: ' + str(inf)))
        ok &= sk
        g5.close()
        print('Lobby (kliknutí v menu, přezdívky, Spustit, Odveta):')
        ok &= lobby_test(ctx)
        ctx.close(); b.close()
    print('chyby v konzoli:', errs[:8])
    if errs:
        ok = False
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run_lobby() if '--lobby' in sys.argv else run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
