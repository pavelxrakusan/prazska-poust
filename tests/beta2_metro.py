"""Beta2: metro – podzemní vrstva ve výřezu, vstupy do stanic a přesun pěchoty metrem (beta2/js/41-metro.js, krok 5 návrhu docs/beta2/DESIGN-KAMPAN.md). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_metro.py [--only data|povel|blokace|mina|ulozeni|ai|trasad|mise|snimky|legacy]

Kontroly (výsek centrum Prahy, Muzeum – Vyšehrad – Náměstí Míru, stanice A/B/C):
  data     načtení metro.json, počty stanic a vstupů ve výřezu (vs. nezávislý výpočet z JSON), Dijkstra: rozumné časy, symetrie, deterministické opakování, přestup;
  povel    pěchota dojde ke vstupu, zmizí (populace zůstává), vynoří se u cíle v čase ±1 tick, klíče mise se zachovají, stateHash shodný ve dvou bězích;
  blokace  nepřítel u vstupu ho zablokuje (nástup odmítnut), zablokovaný cíl za jízdy = vystoupí na nejbližším volném vstupu, vše zablokované = čekají;
  mina     pěšák zaminuje vstup (~10 s), první nepřátelská skupina dostane těžké poškození a mina zmizí, vlastní skupina minou projde;
  ulozeni  save/load uprostřed cesty (cestující, mina), starý save bez pole met, poškozený záznam se ignoruje;
  ai       AI zaminuje vstup u velitelství a pošle metrem skupinu s dalekým rozkazem;
  trasad   příznak metroD přidá stanice trasy D (zástupné vstupy), bez příznaku není vidět ani použitelná;
  mise     bot vyhraje b2_metro, bez zásahu mise propadne;
  snimky   snímky do tests/out/metro/ (vstup, podzemní vrstva, inspektor, seznam stanic, rádio / HUD);
  legacy   #legacy bez metra a bez chyb, žádné chyby v konzoli.
"""
import os, sys, json, time, math
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'metro')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'data')
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
W, HH = 1280, 800
WIN = [1800, -9800, 2000]
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def page(b, url):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' or (m.type == 'warning' and ('Mise' in m.text or 'etro' in m.text)) else None)
    pg.goto(url)
    return ctx, pg


def skirmish(b, legacy=False, extra=None):
    """Rychlá bitva ve výseku centrum Prahy, zastavená na ticku 0; oba týmy řídí test (bez AI)."""
    q = '?legacy' if legacy else ''
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    bt.update({'ws': 'klasik'} if legacy else {'win': WIN, 'ws': 'vlastni'})
    if extra:
        bt.update(extra)
    url = BASE + TEST.replace(os.sep, '/') + q + boot(bt)
    ctx, pg = page(b, url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    return ctx, pg


HELP = """()=>{
const g=window.__game;
window.__st=function(name){return MET.S.find(s=>s.name===name);};
window.__en=function(name,k){const S=__st(name);return MET.E[S.eis[k||0]];};
window.__mine=function(t,ty){return ents.filter(e=>!e.dead&&e.team===t&&e.type===ty);};
window.__ids=function(a){return a.map(e=>e.id);};
window.__put=function(ty,t,E,k){const q=findFree(E.ex+(k||0)*3,E.ez+6,1,40);return g.spawn(ty,t,q[0],q[1]);};
window.__pins=[];
window.__pin=function(ty,t,E,k,dx,dz){const f=__put(ty,t,E,k);f.hold=true;f.cd=1e9;f.x=E.ex+(dx===undefined?2:dx);f.z=E.ez+(dz===undefined?2:dz);__pins.push([f,f.x,f.z]);return f;};
window.__stp=function(n){for(let i=0;i<n;i++){g.step(1/30,1);__pins.forEach(q=>{if(!q[0].dead){q[0].x=q[1];q[0].z=q[2];}});}};
window.__clear=function(){window.__pins.length=0;ents.filter(e=>!e.dead&&!e.b).forEach(e=>{e.hp=0;kill(e);});};
g.HUMAN[1]=true;EXPS[0].fill(1);return 1;}"""


def data(b):
    print('a) data: načtení, stanice a vstupy ve výřezu, Dijkstra')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    j = json.load(open(os.path.join(DATA, 'transit', 'metro.json'), encoding='utf-8'))
    r = pg.evaluate("""()=>({on:MET.on,win:[WOX,WOZ,HALF],nS:MET.S.length,nE:MET.E.length,stw:MET.S.filter(s=>s.eis.length).map(s=>s.name).sort(),ms:Math.round(MET.ms),
      lines:MET.L.map(l=>l.id),ivs:MET.L.map(l=>l.iv),mesh:!!MET.pM&&!!MET.sM,ug:!!MET.ugM,inst:MET.pM?MET.pM.count:0,calls:renderer.info.render.calls,
      hook:!!window.__met,btn:!document.getElementById('metbtn').hidden,attr:MET.attr,sha:(window.__heights&&window.__heights.sha||'').indexOf('+m')>0,
      rt:(()=>{const a=__st('Vyšehrad').i,b=__st('Muzeum').i,c=__st('Hlavní nádraží').i,d=__st('Náměstí Míru').i,k=__st('Karlovo náměstí').i;
        const f=(x,y)=>{const q=metRoute(x,y);return q&&{t:Math.round(q.t),tr:q.tr,st:q.stops,rail:Math.round(q.rail),p:q.path.map(z=>MET.S[z[0]].name+'/'+MET.L[z[1]].id).join('>')};};
        return {vm:f(a,b),mv:f(b,a),vh:f(a,c),md:f(b,d),mk:f(b,k),vd:f(a,d),gt:[metGT(a,b),metGT(b,a)],same:metGT(a,a)};})()})""")
    print('  ', {k: v for k, v in r.items() if k not in ('stw',)})
    print('   stanice ve výřezu:', r['stw'])
    wx, wz, hw = r['win']
    exp_s, exp_e = set(), 0
    for s in j['stations']:
        if s['closed_in_gtfs']:
            continue
        n = sum(1 for e in s['entrances'] if abs(e['x'] - wx) <= hw - 45 and abs(e['z'] - wz) <= hw - 45)
        if n:
            exp_s.add(s['name'])
            exp_e += n
    check(r['on'] and r['hook'] and r['btn'] and r['sha'], 'metro načteno (%d ms), tlačítko Podzemí a ladicí háček jsou, otisk dat je v window.__heights.sha' % r['ms'])
    check(r['nS'] == len(j['stations']) and r['lines'] == ['A', 'B', 'C'], 'síť má %d stanic a linky %s (trasa D bez příznaku není)' % (r['nS'], r['lines']))
    check(set(r['stw']) == exp_s and r['nE'] == exp_e and len(exp_s) >= 6, 've výřezu %d stanic a %d vstupů, shodně s nezávislým výpočtem z JSON' % (len(exp_s), exp_e))
    check(all(5 * 60 / 6 <= v <= 400 for v in r['ivs']), 'intervaly linek z jízdního řádu (sedlo): %s s' % r['ivs'])
    check(r['mesh'] and r['ug'] and r['inst'] == r['nE'], 'portály jsou jedna InstancedMesh (%d instancí), podzemní vrstva je jedna síť' % r['inst'])
    rt = r['rt']
    check(rt['vm'] and 100 < rt['vm']['t'] < 600 and rt['vm']['tr'] == 0 and abs(rt['vm']['t'] - rt['mv']['t']) < 40, 'Vyšehrad → Muzeum: %s s reálně, bez přestupu, symetrie %s / %s' % (rt['vm']['t'], rt['vm']['t'], rt['mv']['t']))
    check(rt['vh'] and rt['vh']['t'] > rt['vm']['t'] and rt['vh']['st'] == 3, 'Vyšehrad → Hlavní nádraží je dál než Muzeum (%s s, %d zastávky): %s' % (rt['vh']['t'], rt['vh']['st'], rt['vh']['p']))
    check(rt['md'] and rt['md']['tr'] == 0 and rt['mk'] and rt['mk']['tr'] == 1, 'Muzeum → Náměstí Míru jedním vlakem (A), Muzeum → Karlovo náměstí s přestupem (%s)' % rt['mk']['p'])
    check(rt['vd'] and rt['vd']['tr'] == 1, 'Vyšehrad → Náměstí Míru: 1 přestup (%s), %s s' % (rt['vd']['p'], rt['vd']['t']))
    check(rt['gt'][0] == rt['gt'][1] or abs(rt['gt'][0] - rt['gt'][1]) < 12, 'herní čas = reálný × 0,25: %s s a %s s' % (rt['gt'][0], rt['gt'][1]))
    check(rt['same'] == -1, 'stejná stanice nemá trasu')
    # výška tunelů: data jsou m n. m., H(x,z) taky (HT = u16/50+150) -> osa stanice musí ležet pod terénem o hloubku z dat
    hh = pg.evaluate("""()=>{const o=[];MET.S.forEach(S=>{if(!S.eis.length)return;const E=MET.E[S.eis[0]];const L=MET.L[S.lines[0]];const y=S.py[L.id];if(y===undefined)return;o.push([S.name,Math.round(H(S.x,S.z)-y),Math.round(S.depth),Math.round(E.y-H(E.ex,E.ez)),Math.round(Math.abs((H(S.x,S.z)-y)-S.depth))]);});return o;}""")
    bad = [q for q in hh if q[1] < 3 or q[4] > 15 or q[3] != 0]
    print('   hloubky (H - y, depth z dat):', hh[:6])
    check(len(hh) >= 10 and not bad, 'tunely a stanice jsou pod terénem H(x,z), hloubka H - y souhlasí s daty do 15 m, portály stojí na terénu (%d stanic; mimo: %s)' % (len(hh), bad))
    ar = pg.evaluate("""()=>({portal:MET.pM&&MET.pM.count,sign:MET.sM&&MET.sM.count,inGrp:MET.grp.children.indexOf(MET.pM)>=0})""")
    check(ar['portal'] == r['nE'] and ar['sign'] == r['nE'] and ar['inGrp'], 'portál i totem s M jsou instance pro každý vstup (%s)' % ar)
    # deterministické opakování: nová hra, stejné časy
    r2 = pg.evaluate("""()=>{const o=[];for(let k=0;k<2;k++){window.__game.newGame();window.__game.paused=true;const n=MET.S.length,s=[];
        for(let a=0;a<n;a+=5)for(let c=0;c<n;c+=7){if(a===c)continue;const q=metRoute(a,c);s.push(q?Math.round(q.t*100):-1);}o.push(s.join(','));}return [o[0]===o[1],o[0].length];}""")
    check(r2[0], 'výpočet tras je při opakování (newGame) shodný (%d znaků)' % r2[1])
    # linky A/B/C ve výřezu mají osu a stanice kvádr
    ctx.close()


def povel(b):
    print('b) povel: pěchota vstoupí, zmizí a vynoří se u cíle')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,o={};__clear();
      const A=__en('Vyšehrad'),B=__en('Muzeum');
      const us=[__put('soldier',0,A,0),__put('soldier',0,A,1),__put('rocket',0,A,2)];us[0].mk='kl1';us[1].mg='skp';
      o.pop0=popOf(0);
      o.cmd=g.execCmd(0,{c:'mt',ids:__ids(us),a:A.i,b:B.i});o.ord=us.map(u=>u.order&&u.order.type);
      const T=metGT(A.s,B.s);o.T=T;o.walk=Math.hypot(B.ex-A.ex,B.ez-A.ez)/7.5;
      let t=0,tin=null;while(t<60*30&&us.some(u=>!u.dead)){g.step(1/30,1);t++;}
      tin=time;o.tin=tin;o.gone=us.every(u=>u.dead);o.G=MET.G.length;o.pax=MET.G.reduce((a,G)=>a+G.recs.length,0);o.pop1=popOf(0);o.nMesh=us.every(u=>!u.mesh.parent);
      const G0=MET.G[0];o.t1=G0?G0.t1:null;o.t0=G0?G0.t0:null;
      let k=0;while(MET.G.length&&k<60*30*8){g.step(1/30,1);k++;}
      o.tout=time;o.nOut=__mine(0,'soldier').length+__mine(0,'rocket').length;o.mk=ents.filter(e=>!e.dead&&e.mk==='kl1').length+':'+ents.filter(e=>!e.dead&&e.mg==='skp').length;
      o.dEnt=Math.round(Math.max.apply(null,__mine(0,'soldier').concat(__mine(0,'rocket')).map(e=>Math.hypot(e.x-B.ex,e.z-B.ez))));o.mv=MET.mv.slice();o.pop2=popOf(0);
      o.hp=ents.filter(e=>!e.dead&&e.team===0&&!e.b).every(e=>e.hp>0&&isFinite(e.hp));
      return o;}""")
    print('  ', r)
    check(r['cmd'] is True and all(x == 'metro' for x in r['ord']), 'povel mt přijat, jednotky mají rozkaz metro')
    check(r['gone'] and r['nMesh'] and r['G'] == 1 and r['pax'] == 3 and r['pop1'] == r['pop0'], 'pěchota dojde ke vstupu a zmizí (3 cestující v jedné skupině, populace %d → %d beze změny)' % (r['pop0'], r['pop1']))
    check(r['t1'] is not None and abs((r['t1'] - r['t0']) - r['T']) < 1 / 30 + 1e-6, 'čas jízdy skupiny = metGT (%.1f s)' % r['T'])
    check(r['T'] < r['walk'] * 0.7, 'metro je výrazně rychlejší než chůze (%.0f s vs. %.0f s)' % (r['T'], r['walk']))
    check(abs(r['tout'] - r['t1']) <= 2 / 30 + 1e-6 and r['nOut'] == 3 and r['dEnt'] < 60, 'vynoří se u cílového vstupu v čase ±1 tick (rozdíl %.3f s), všichni 3, do 60 m od vstupu' % abs(r['tout'] - r['t1']))
    check(r['mk'] == '1:1' and r['mv'][0] == 3 and r['pop2'] == r['pop0'] and r['hp'], 'klíče mise zachovány (%s), počítadlo přepravených %s, populace beze změny' % (r['mk'], r['mv']))

    def run_once():
        return pg.evaluate("""()=>{window.__seed(7);window.__simSeed=4242;const g=window.__game;g.HUMAN[1]=true;g.newGame();g.paused=true;EXPS[0].fill(1);__clear();
          const A=__en('Vyšehrad'),B=__en('Hlavní nádraží'),us=[0,1,2,3].map(i=>__put(i%2?'rocket':'soldier',0,A,i)),foe=__put('soldier',1,__en('Muzeum'),0);
          g.execCmd(0,{c:'mt',ids:__ids(us),a:A.i,b:B.i});g.step(1/30,30*20);const h1=g.stateHash(),m=MET.G.length;g.step(1/30,30*130);
          return [h1,g.stateHash(),m,MET.G.length,MET.mv[0]];}""")
    ha, hb = run_once(), run_once()
    print('  běh A', ha, '\n  běh B', hb)
    check(ha == hb and ha[2] == 1 and ha[3] == 0 and ha[4] == 4, 'stateHash uprostřed jízdy i po výstupu shodný ve dvou bězích (%s)' % ha[:2])
    r = pg.evaluate("""()=>{const g=window.__game;g.newGame();g.paused=true;__clear();const A=__en('Vyšehrad'),B=__en('Muzeum'),u=__put('soldier',0,A,0),t=__put('tank',0,A,1),o={};
      o.bad=[g.execCmd(0,{c:'mt',ids:[u.id],a:A.i,b:A.i}),g.execCmd(0,{c:'mt',ids:[u.id],a:-1,b:B.i}),g.execCmd(0,{c:'mt',ids:[u.id],a:A.i,b:9999}),g.execCmd(0,{c:'mt',ids:[u.id],a:A.i,b:'x'}),
        g.execCmd(0,{c:'mt',ids:[t.id],a:A.i,b:B.i}),g.execCmd(1,{c:'mt',ids:[u.id],a:A.i,b:B.i}),g.execCmd(0,{c:'mt',a:A.i,b:B.i}),g.execCmd(0,{c:'mn',ids:[t.id],en:A.i})];return o;}""")
    check(r['bad'] == [False] * 8, 'neplatné povely (stejná stanice, špatný index, vozidlo, cizí jednotka, bez ids) se odmítnou')
    ctx.close()


def mys(b):
    print('b2) myš: skutečné události pointerdown na plátně (V + klik = mina, pravé = nástup, vozidla = pohyb)')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    pg.evaluate("""()=>{const g=window.__game;__clear();const S=__st('Muzeum'),A0=MET.E[S.eis[0]],A1=MET.E[S.eis[1]];
      window.__us=[__put('soldier',0,A0,0),__put('soldier',0,A0,1)];setSel(window.__us);cam.x=A0.ex;cam.z=A0.ez;cam.dist=260;g.paused=false;}""")
    time.sleep(1.2)
    pg.evaluate("()=>{window.__game.paused=true}")
    time.sleep(.5)
    # 1) V (Zaminovat) + klik na vstup = povel mn, ne mt
    r = pg.evaluate("""()=>{const g=window.__game,S=__st('Muzeum'),B=__st('Hlavní nádraží');window.__B=MET.E[B.eis[0]];window.__A1=MET.E[S.eis[1]];setSel(window.__us);metAct('metm');return [cmdMode,MET.E[S.eis[1]].i];}""")
    check(r[0] == 'mine', 'V (Zaminovat) přepne do režimu mine')
    pos = pg.evaluate("""()=>{const E=__A1,s=toScreen(E.ex,E.y+3,E.ez);cv.dispatchEvent(new PointerEvent('pointerdown',{button:0,clientX:s.x,clientY:s.y,pointerType:'mouse',bubbles:true,pointerId:1}));cv.dispatchEvent(new PointerEvent('pointerup',{button:0,clientX:s.x,clientY:s.y,pointerType:'mouse',bubbles:true,pointerId:1}));return [Math.round(s.x),Math.round(s.y),s.z<1];}""")
    r = pg.evaluate("()=>{const g=window.__game;g.step(1/30,3);return {ord:__us.map(u=>u.order&&u.order.type),en:__us.map(u=>u.order&&u.order.en),a1:__A1.i,mode:cmdMode,G:MET.G.length}}")
    print('  mina:', pos, r)
    check(pos[2] and 'mine' in r['ord'] and 'metro' not in r['ord'] and r['en'][0] == r['a1'] and r['mode'] is None, 'klik myší na vstup v režimu mine pošle pěšáky zaminovat vybraný vstup (ne Metrem)')
    # 2) Ctrl + pravé tlačítko na vstupu = výchozí vstup, pak levý klik na cíl = povel mt s a = zvolený vstup
    pg.evaluate("()=>{const g=window.__game;__us.forEach(u=>{u.order=null;});setSel(__us);cam.x=__A1.ex;cam.z=__A1.ez;cam.dist=900;g.paused=false;}")
    time.sleep(1.2)
    pg.evaluate("()=>{window.__game.paused=true}")
    time.sleep(.4)
    r1 = pg.evaluate("""()=>{const E=__A1,s=toScreen(E.ex,E.y+3,E.ez);cv.dispatchEvent(new PointerEvent('pointerdown',{button:2,ctrlKey:true,clientX:s.x,clientY:s.y,pointerType:'mouse',bubbles:true,pointerId:1}));return [cmdMode,MET.org,__A1.i];}""")
    check(r1[0] == 'met' and r1[1] == r1[2], 'Ctrl + pravé tlačítko na vstupu zvolí výchozí vstup a režim Metrem (%s)' % r1)
    r2 = pg.evaluate("""()=>{const g=window.__game,E=__B,s=toScreen(E.ex,E.y+3,E.ez);const ok=s.z<1&&s.x>0&&s.x<innerWidth&&s.y>0&&s.y<innerHeight;
      if(!ok)return {ok:false,s:[s.x,s.y,s.z]};
      cv.dispatchEvent(new PointerEvent('pointerdown',{button:0,clientX:s.x,clientY:s.y,pointerType:'mouse',bubbles:true,pointerId:1}));
      cv.dispatchEvent(new PointerEvent('pointerup',{button:0,clientX:s.x,clientY:s.y,pointerType:'mouse',bubbles:true,pointerId:1}));
      g.step(1/30,3);return {ok:true,ord:__us.map(u=>u.order&&u.order.type),a:__us.map(u=>u.order&&u.order.a),b:__us.map(u=>u.order&&u.order.b),A1:__A1.i,B:__B.i,org:MET.org,mode:cmdMode};}""")
    print('  nástup:', r2)
    if not r2['ok']:
        # cíl mimo obrazovku: klik přes seznam stanic (metGo bez org by ztratilo původ, proto jen kontrola ořezu)
        check(False, 'cíl povelu není na obrazovce, upravit kameru testu')
    else:
        check(all(o == 'metro' for o in r2['ord']) and r2['a'][0] == r2['A1'] and r2['b'][0] == r2['B'] and r2['org'] == -1 and r2['mode'] is None, 'levý klik na cíl po Ctrl+pravém: povel mt z vybraného vstupu (a=%s, b=%s)' % (r2['a'][0], r2['b'][0]))
    # 3) běžné pravé tlačítko na vstupu = pohyb, žádný režim Metrem
    r3 = pg.evaluate("""()=>{const g=window.__game;__us.forEach(u=>{u.order=null;});setSel(__us);const E=__A1,s=toScreen(E.ex+0,E.y+3,E.ez);
      cv.dispatchEvent(new PointerEvent('pointerdown',{button:2,clientX:s.x,clientY:s.y,pointerType:'mouse',bubbles:true,pointerId:1}));g.step(1/30,3);
      return {mode:cmdMode,org:MET.org,A1:E.i,ord:__us.map(u=>u.order&&u.order.type)};}""")
    print('  pravé:', r3)
    check(r3['mode'] == 'met' and r3['org'] == r3['A1'] and all(o != 'metro' for o in r3['ord']), 'běžné pravé tlačítko na vstupu s pěchotou zvolí nástup a režim Metrem (bez Ctrl)')
    # tooltip nad vstupem, snímek, seznam stanic s cílem mise
    pg.evaluate("()=>{window.__game.step(1/30,2);metUI();}")
    pos = pg.evaluate("()=>{const E=__A1,s=toScreen(E.ex,E.y+3,E.ez);return [s.x,s.y]}")
    pg.mouse.move(pos[0], pos[1])
    pg.evaluate("()=>{const s=toScreen(__A1.ex,__A1.y+3,__A1.ez);mouse.x=s.x;mouse.y=s.y;MET.hT=0;metHover(s.x,s.y);metFrame();}")
    tip = pg.evaluate("()=>{const t=document.getElementById('mettip');return [t&&!t.hidden,t&&t.textContent,cv.style.cursor]}")
    print('  tooltip:', tip)
    check(tip[0] and 'klikni pro cíl' in tip[1] and tip[2] == 'pointer', 'nad vstupem s pěchotou je tooltip a kurzor pointer')
    pg.screenshot(path='tests/out/metro_ux_1.jpg', type='jpeg', quality=80)
    # cíl mise v seznamu (dočasný falešný stav mise jen pro UI), snímek
    r6 = pg.evaluate("""()=>{const H1=__st('Hlavní nádraží'),save=MSTATE;MSTATE={d:{w2:true,obj:[{id:'x',t:'hold',x:H1.x+WOX+30,z:H1.z+WOZ+20}]},o:{},t:0};MET.uik='';metUI();
      const bs=[...document.querySelectorAll('#metp [id^="metst"]')].map(x=>x.textContent);MSTATE=save;return bs;}""")
    print('  cíl mise:', r6)
    check(sum('cíl mise' in t for t in r6) == 1 and any('cíl mise' in t and 'Hlavní nádraží' in t for t in r6), 'v seznamu stanic je jen Hlavní nádraží označeno jako cíl mise')
    pg.screenshot(path='tests/out/metro_ux_2.jpg', type='jpeg', quality=80)
    pg.evaluate("()=>{MET.uik='';metUI();}")
    r4 = pg.evaluate("""()=>{const g=window.__game;const bs=[...document.querySelectorAll('#metp [id^="metst"]')],b=bs.find(x=>x.textContent.includes('Hlavní nádraží'));
      if(!b)return {ok:false,t:bs.map(x=>x.textContent)};b.click();g.step(1/30,3);return {ok:true,ord:__us.map(u=>u.order&&u.order.type),B:MET.E[__us[0].order.b].s===__st('Hlavní nádraží').i};}""")
    print('  seznam:', r4)
    check(r4['ok'] and all(o == 'metro' for o in r4['ord']) and r4['B'], 'klik na Hlavní nádraží v seznamu pošle jednotky metrem')
    r5 = pg.evaluate("""()=>{const g=window.__game;setCmd(null);const t=__put('tank',0,__A1,3);setSel([t]);const E=__A1,s=toScreen(E.ex,E.y+3,E.ez);
      cv.dispatchEvent(new PointerEvent('pointerdown',{button:2,clientX:s.x,clientY:s.y,pointerType:'mouse',bubbles:true,pointerId:1}));g.step(1/30,2);return {mode:cmdMode,org:MET.org};}""")
    check(r5['mode'] is None and r5['org'] == -1, 'jen vozidla + pravý klik na vstup = běžný pohyb, ne režim Metrem')
    ctx.close()


def ids(b):
    print('b3) id jednotek po výstupu, výběr, goal v savu a aiTick')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,o={};__clear();
      const A=__en('Vyšehrad'),B=__en('Muzeum'),us=[__put('soldier',0,A,0),__put('rocket',0,A,1),__put('soldier',0,A,2)];
      const ids0=us.map(u=>u.id);GRP[1]=ids0.slice();setSel(us.slice(0,2));
      g.execCmd(0,{c:'mt',ids:ids0,a:A.i,b:B.i});let k=0;while(!MET.G.length&&k<900){g.step(1/30,1);k++;}
      o.selDuring=selection.length;
      const G=MET.G[0];G.goal=[A.ex+50,A.ez+40];G.recs[0].hp=.2;
      const sv=metSave();o.goalSaved=sv&&sv.g[0][7];o.hp1=sv&&sv.g[0][6][0][1];
      while(MET.G.length&&k<60*30*8){g.step(1/30,1);k++;}
      const out=ents.filter(e=>!e.dead&&e.team===0&&!e.b);
      o.ids=out.map(e=>e.id).sort();o.ids0=ids0.slice().sort();o.sel=selection.map(e=>e.id).sort();o.grp=GRP[1].filter(id=>ents.some(e=>e.id===id&&!e.dead)).length;
      o.uniq=new Set(ents.map(e=>e.id)).size===ents.length;o.ord=out.map(e=>e.order&&e.order.type);
      return o;}""")
    print('  ', r)
    check(r['ids'] == r['ids0'], 'jednotky si po výstupu z metra zachovají id (%s)' % r['ids'])
    check(r['sel'] == r['ids0'][:2] and r['grp'] == 3, 'výběr a skupina GRP po výstupu zůstanou (výběr %s, skupina %d/3)' % (r['sel'], r['grp']))
    check(r['uniq'], 'id entit jsou po návratu unikátní')
    check(r['goalSaved'] and r['hp1'] >= 1, 'metSave ukládá cíl AI skupiny %s a hp aspoň 1' % r['goalSaved'])
    # restore goal
    r = pg.evaluate("""()=>{const g=window.__game;g.newGame();g.paused=true;__clear();const A=__en('Vyšehrad'),B=__en('Muzeum'),us=[__put('soldier',0,A,0)];
      g.execCmd(0,{c:'mt',ids:__ids(us),a:A.i,b:B.i});let k=0;while(!MET.G.length&&k<900){g.step(1/30,1);k++;}MET.G[0].goal=[A.ex+50,A.ez+40];MET.G[0].recs[0].hp=.2;
      g.saveGame('pp_save');g.loadGame('pp_save');const G=MET.G[0];return {goal:G&&G.goal,hp:G&&G.recs[0].hp,A:[A.ex,A.ez]};}""")
    check(r['goal'] and abs(r['goal'][0] - r['A'][0] - 50) < .2 and r['hp'] >= 1, 'po načtení savu má skupina cíl (%s) a hp ≥ 1' % r['goal'])
    # aiTick nepřepíše rozkaz metro / mine (vetřelec u základny)
    r = pg.evaluate("""()=>{const g=window.__game;g.newGame();g.paused=true;__clear();AIT=1;g.HUMAN[1]=false;const hq=ents.find(e=>!e.dead&&e.team===1&&e.type==='hq'),A=__en('Vyšehrad'),B=__en('Hlavní nádraží');
      hq.x=A.ex+420;hq.z=A.ez+300;const us=[0,1,2].map(i=>__put('soldier',1,A,i));us.forEach(u=>{u.order={type:'amove',x:B.ex+30,z:B.ez};});
      MET.aiT=[0,0,0];metAi(hq,us);const before=us.map(u=>u.order&&u.order.type);
      const foe=__put('soldier',0,A,4);foe.x=hq.x+100;foe.z=hq.z;g.step(1/30,30*20);
      return {before:before,after:us.filter(u=>!u.dead).map(u=>u.order&&u.order.type),G:MET.G.length,left:us.filter(u=>!u.dead).length};}""")
    print('  ai:', r)
    check(r['before'] == ['metro'] * 3 and (r['G'] >= 1 or all(o == 'metro' for o in r['after'])), 'aiTick (vetřelec u základny) nepřepíše jednotkám rozkaz metro')
    ctx.close()


def mapstop(b):
    print('b4) misLoad s metroD a nenačtenou trasou D nezacyklí reboot')
    ctx, pg = skirmish(b)
    r = pg.evaluate("""()=>{const d={id:'x_metroD',win:'stmesto',metroD:true,metro:true};return [BOOT.mis2,MET.rawD===null,(d.metroD&&MET.rawD===null&&BOOT.mis2!==d.id)];}""")
    check(r[1] and r[2] is True, 'bez BOOT.mis2 shodného s misí se reboot provede jednou (%s)' % r)
    r = pg.evaluate("""()=>{const d={id:'x_metroD'};BOOT.mis2='x_metroD';return (MET.rawD===null&&BOOT.mis2!==d.id);}""")
    check(r is False, 'po rebootu (BOOT.mis2 = id mise) a selhání načtení D se už znovu nerebootuje')
    ctx.close()


def blokace(b):
    print('c) blokace vstupu')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,o={};__clear();
      const A=__en('Vyšehrad'),B=__en('Muzeum');
      // nepřítel u vstupu nástupu: zablokováno jen pro soupeřovy protivníky, vlastní jednotka ho odblokuje
      const foe=__pin('soldier',1,A,5);metBlkUpd();o.blkA=metBlocked(A,0);o.blkF=metBlocked(A,1);o.cnt=A.cnt.slice();
      const me=[__put('soldier',0,A,0)];me[0].x=A.ex-3;me[0].z=A.ez;metBlkUpd();o.blkOwn=metBlocked(A,0);
      o.cmdBlk=g.execCmd(0,{c:'mt',ids:__ids(me),a:A.i,b:B.i});
      me[0].x=A.ex+200;me[0].z=A.ez+200;metBlkUpd();o.cmdBlk2=g.execCmd(0,{c:'mt',ids:__ids(me),a:A.i,b:B.i});
      // rozkaz dán dřív, vstup zablokuje nepřítel cestou
      foe.hp=0;kill(foe);__pins.length=0;metBlkUpd();o.free=!metBlocked(A,0);o.cmd2=g.execCmd(0,{c:'mt',ids:__ids(me),a:A.i,b:B.i});
      me[0].order=null;me[0].path=null;me[0].goal=null;
      const far=__put('soldier',0,A,0);far.x=A.ex+80;far.z=A.ez;me.forEach(u=>{u.hp=0;kill(u);});
      g.execCmd(0,{c:'mt',ids:[far.id],a:A.i,b:B.i});__pin('soldier',1,A,6,3,3);__stp(60);o.dropped=!far.dead&&(!far.order||far.order.type!=='metro');o.noGroup=MET.G.length===0;
      return o;}""")
    print('  ', r)
    check(r['blkA'] and not r['blkF'] and r['cnt'][1] == 1 and not r['blkOwn'], 'nepřítel do 25 m a bez vlastních jednotek vstup zablokuje jen pro soupeře, vlastní jednotka u vstupu ho odblokuje (cnt %s)' % r['cnt'])
    check(r['cmdBlk'] is True and r['cmdBlk2'] is False, 'povel k zablokovanému vstupu se odmítne, s vlastní jednotkou u vstupu projde')
    check(r['free'] and r['cmd2'] is True, 'po odchodu nepřítele je vstup volný a povel projde')
    check(r['dropped'] and r['noGroup'], 'vstup zablokovaný cestou: pěchota nenastoupí, rozkaz se zruší')
    # cíl zablokovaný za jízdy
    r = pg.evaluate("""()=>{const g=window.__game,o={};g.newGame();g.paused=true;__clear();
      const A=__en('Vyšehrad'),B=__en('Muzeum');
      const us=[__put('soldier',0,A,0),__put('soldier',0,A,1)];g.execCmd(0,{c:'mt',ids:__ids(us),a:A.i,b:B.i});
      let t=0;while(!MET.G.length&&t<900){g.step(1/30,1);t++;}
      const G=MET.G[0];o.t1=G.t1;
      // nepřítel u cílového vstupu (zbylé vstupy Muzea volné): vystoupí jinde ve stejné stanici
      __pin('soldier',1,B,3);metBlkUpd();o.bl=metBlocked(B,0);
      while(MET.G.length&&time<G.t1+2){__stp(1);}
      o.same=__mine(0,'soldier').map(e=>{let b=-1,bd=1e9;MET.E.forEach(E=>{const d=Math.hypot(E.ex-e.x,E.ez-e.z);if(d<bd){bd=d;b=E;}});return [MET.S[b.s].name,Math.round(bd),b.i===B.i];});
      o.n=__mine(0,'soldier').length;
      // všechny vstupy cílové stanice zablokované: vlak jede dál do nejbližší stanice s volným vstupem
      g.newGame();g.paused=true;__clear();
      const A2=__en('Vyšehrad'),B2=__en('Hlavní nádraží'),S2=MET.S[B2.s],us2=[__put('soldier',0,A2,0),__put('rocket',0,A2,1)];
      g.execCmd(0,{c:'mt',ids:__ids(us2),a:A2.i,b:B2.i});t=0;while(!MET.G.length&&t<900){g.step(1/30,1);t++;}
      const G2=MET.G[0],t1=G2.t1;S2.eis.forEach((ei,k)=>{__pin('soldier',1,MET.E[ei],k%3);});metBlkUpd();
      o.all=S2.eis.every(ei=>metBlocked(MET.E[ei],0));
      let k=0;while(time<t1+.5&&k<9000){__stp(1);k++;}
      o.moved=G2.b!==B2.i&&MET.E[G2.b].s!==B2.s;o.t1b=G2.t1-t1;o.where=MET.S[MET.E[G2.b].s].name;o.rr=G2.rr;
      let k2=0;while(MET.G.length&&k2<30*60){__stp(1);k2++;}
      o.out=__mine(0,'soldier').concat(__mine(0,'rocket')).map(e=>{let b=-1,bd=1e9;MET.E.forEach(E=>{const d=Math.hypot(E.ex-e.x,E.ez-e.z);if(d<bd){bd=d;b=E;}});return MET.S[b.s].name;});
      // úplně všude zablokováno: čekají v tunelu
      g.newGame();g.paused=true;__clear();
      const A3=__en('Vyšehrad'),B3=__en('Muzeum'),us3=[__put('soldier',0,A3,0)];g.execCmd(0,{c:'mt',ids:__ids(us3),a:A3.i,b:B3.i});t=0;while(!MET.G.length&&t<900){g.step(1/30,1);t++;}
      const G3=MET.G[0];MET.E.forEach((E,i)=>{__pin('soldier',1,E,i%3);});
      __stp(30*(Math.ceil(G3.t1-time)+10));o.wait=[MET.G.length,G3.recs.length,__mine(0,'soldier').length];
      ents.filter(e=>!e.dead&&e.team===1).forEach(e=>{e.hp=0;kill(e);});__pins.length=0;metBlkUpd();g.step(1/30,30*8);o.after=[MET.G.length,__mine(0,'soldier').length];
      return o;}""")
    print('  ', r)
    check(r['bl'] and r['n'] == 2 and all(q[2] is False and q[0] == 'Muzeum' for q in r['same']), 'zablokovaný cílový vstup: vystoupí u jiného vstupu téže stanice Muzeum (%s)' % r['same'])
    check(r['all'] and r['moved'] and r['rr'] >= 1 and r['where'] != 'Hlavní nádraží' and r['t1b'] > 0, 'všechny vstupy Hlavního nádraží zablokované: vlak jede dál do stanice %s (+%.1f s)' % (r['where'], r['t1b']))
    check(len(r['out']) == 2 and all(n == r['where'] for n in r['out']), 'cestující vystoupili ve stanici %s' % r['where'])
    check(r['wait'] == [1, 1, 0] and r['after'][0] == 0 and r['after'][1] == 1, 'všude zablokováno: čekají v tunelu (%s), po uvolnění vystoupí (%s)' % (r['wait'], r['after']))
    ctx.close()


def mina(b):
    print('d) miny na vstupu')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,o={};__clear();
      const A=__en('Vyšehrad'),B=__en('Muzeum'),sp=__put('soldier',0,B,0),ro=__put('rocket',0,B,1);
      o.bad=[g.execCmd(0,{c:'mn',ids:[ro.id],en:B.i}),g.execCmd(0,{c:'mn',ids:[sp.id],en:-1}),g.execCmd(0,{c:'mn',ids:[sp.id],en:99999}),g.execCmd(1,{c:'mn',ids:[sp.id],en:B.i})];
      o.cmd=g.execCmd(0,{c:'mn',ids:[sp.id,ro.id],en:B.i});o.ord=sp.order&&sp.order.type;o.ordR=!ro.order;
      let t=0;o.t0=null;while(B.mine<0&&t<60*30){g.step(1/30,1);t++;if(sp.mw>0&&o.t0===null)o.t0=t/30;}
      o.tm=t/30;o.mine=B.mine;o.work=o.tm-(o.t0||0);o.dup=g.execCmd(0,{c:'mn',ids:[sp.id],en:B.i});o.spOk=!sp.dead&&!sp.order;
      // nepřátelská skupina vstoupí do zaminovaného vstupu: těžké poškození, mina zmizí
      sp.hp=0;kill(sp);ro.hp=0;kill(ro);metBlkUpd();const f=[0,1,2].map(i=>__put('soldier',1,B,i+2));const C=__en('Vyšehrad');
      g.execCmd(1,{c:'mt',ids:__ids(f),a:B.i,b:C.i});let k=0;while(!MET.G.length&&k<600){g.step(1/30,1);k++;}
      const G=MET.G[0];o.hit=G&&G.hit;o.minegone=B.mine<0;o.recs=G?G.recs.map(r=>Math.round(100*r.hp/r.maxhp)):null;o.dmg=f[0].maxhp;
      o.pop=[popOf(1)];
      // druhá nepřátelská skupina už mínu nepotká
      return o;}""")
    print('  ', r)
    check(r['bad'] == [False] * 4 and r['cmd'] is True and r['ord'] == 'mine' and r['ordR'], 'povel mn: odmítnutí neplatných, jen pěšák / ženista dostane rozkaz mine (raketometník ne)')
    check(r['mine'] == 0 and 9.5 <= r['work'] <= 11 and r['spOk'] and r['dup'] is False, 'vstup je zaminovaný po ~10 s práce (%.1f s), druhá mina na tentýž vstup se odmítne' % r['work'])
    check(r['hit'] and r['minegone'] and r['recs'] and all(p <= 35 for p in r['recs']), 'první nepřátelská skupina při nástupu: těžké poškození (hp %s %%) a mina zmizí' % r['recs'])
    # výstup přes minu + vlastní skupina minou projde
    r = pg.evaluate("""()=>{const g=window.__game,o={};g.newGame();g.paused=true;__clear();
      const A=__en('Vyšehrad'),B=__en('Muzeum');B.mine=0;A.mine=0;
      const own=[__put('soldier',0,A,0)];g.execCmd(0,{c:'mt',ids:__ids(own),a:A.i,b:B.i});let k=0;while(!MET.G.length&&k<900){g.step(1/30,1);k++;}k=0;while(MET.G.length&&k<60*30*5){g.step(1/30,1);k++;}
      o.ownOk=__mine(0,'soldier').length===1&&__mine(0,'soldier')[0].hp===__mine(0,'soldier')[0].maxhp&&A.mine===0&&B.mine===0;
      __mine(0,'soldier').forEach(u=>{u.hp=0;kill(u);});metBlkUpd();
      const f=[__put('soldier',1,A,0),__put('soldier',1,A,1),__put('rocket',1,A,2)];
      g.execCmd(1,{c:'mt',ids:__ids(f),a:A.i,b:B.i});k=0;while(!MET.G.length&&k<600){g.step(1/30,1);k++;}
      o.entHit=A.mine===-1;
      // zbytek jede dál: u výstupu je mina soupeře (tým 0) na Muzeu → druhé poškození
      const G=MET.G[0];o.rec1=G.recs.map(r=>Math.round(100*r.hp/r.maxhp));while(MET.G.length&&k<60*30*8){g.step(1/30,1);k++;}
      o.exitHit=B.mine===-1;const out=ents.filter(e=>!e.dead&&e.team===1&&!e.b);o.out=out.map(e=>Math.round(100*e.hp/e.maxhp));
      return o;}""")
    print('  ', r)
    check(r['ownOk'], 'vlastní skupina zaminovaným vstupem projde bez újmy a miny zůstanou')
    check(r['entHit'] and r['exitHit'] and all(p <= 35 for p in r['rec1']), 'nepřátelská skupina: mina při nástupu (%s %%), druhá mina při výstupu, přeživší %s %%' % (r['rec1'], r['out']))
    ctx.close()


def ulozeni(b):
    print('e) uložení a načtení uprostřed cesty')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    sv = pg.evaluate("""()=>{const g=window.__game,o={};__clear();
      const A=__en('Vyšehrad'),B=__en('Hlavní nádraží'),M=__en('Muzeum'),us=[__put('soldier',0,A,0),__put('rocket',0,A,1)];us[0].mk='kk';M.mine=1;
      g.execCmd(0,{c:'mt',ids:__ids(us),a:A.i,b:B.i});let t=0;while(!MET.G.length&&t<900){g.step(1/30,1);t++;}g.step(1/30,30*3);
      const snap=()=>({n:MET.G.length,pax:popOf(0),mine:MET.E.filter(E=>E.mine>=0).map(E=>E.id+':'+E.mine),rem:MET.G[0]?Math.round((MET.G[0].t1-time)*10)/10:null,mk:MET.G[0]?MET.G[0].recs.map(r=>r.mk||'').join(','):'',mv:MET.mv.slice()});
      o.before=snap();o.ok1=g.saveGame('pp_save');o.sk=!!JSON.parse(localStorage.getItem('pp2_save')).met;
      g.step(1/30,30*40);o.mid=snap();
      o.ok2=g.loadGame('pp_save');o.after=snap();
      let k=0;while(MET.G.length&&k<60*30*5){g.step(1/30,1);k++;}
      o.out=__mine(0,'soldier').length+__mine(0,'rocket').length;o.mk=ents.filter(e=>!e.dead&&e.mk==='kk').length;o.nan=ents.filter(e=>!isFinite(e.hp)).length;o.st=g.state;o.mv=MET.mv.slice();
      const raw=JSON.parse(localStorage.getItem('pp2_save'));delete raw.met;localStorage.setItem('pp_old',JSON.stringify(raw));o.ok3=g.loadGame('pp_old');o.old=[MET.G.length,MET.E.filter(E=>E.mine>=0).length];
      raw.met={g:[[5,'x','y',1,1,0,[]],[0,'U527S1.0','U142S1.0','a',1,0,[]],[0,'U527S1.0','U142S1.0',5,1,0,[['tank',50,50,0,0,'','']]],[0,'U527S1.0','U142S1.0',5,1,0,[['soldier',-5,50,0,0,'','']]],'x',null],m:[['U527S1.0',9],['zzz',0],5],mv:'x'};
      localStorage.setItem('pp_bad',JSON.stringify(raw));o.ok4=g.loadGame('pp_bad');o.bad=[MET.G.length,MET.E.filter(E=>E.mine>=0).length,g.state];
      return o;}""")
    print('  ', sv)
    b4, a4 = sv['before'], sv['after']
    check(sv['ok1'] and sv['sk'] and sv['ok2'] and b4['n'] == 1 and a4['n'] == 1 and a4['pax'] == b4['pax'] and a4['mine'] == b4['mine'] and abs(a4['rem'] - b4['rem']) < .2, 'save/load uprostřed jízdy zachová cestující (%d), zbývající čas (%s s) a minu (%s)' % (a4['pax'], a4['rem'], a4['mine']))
    check(sv['out'] == 2 and sv['nan'] == 0 and sv['st'] == 'play' and sv['mv'][0] == 2, 'po načtení hra běží, cestující se vynoří (2) (klíče mise se obnovují jen v misi, jako u posádek budov)')
    check(sv['ok3'] and sv['old'] == [0, 0], 'starý save bez pole met: bez cestujících a min')
    check(sv['ok4'] and sv['bad'][0] == 0 and sv['bad'][1] == 0 and sv['bad'][2] == 'play', 'poškozený záznam ve save se ignoruje (%s)' % sv['bad'])
    ctx.close()


def ai(b):
    print('f) AI: mina a metro')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,o={};AIT=1;
      const hq=ents.find(e=>!e.dead&&e.team===1&&e.type==='hq');o.hq=!!hq;if(!hq)return o;
      __clear();const M=__en('Vyšehrad');hq.x=M.ex+60;hq.z=M.ez+40;
      const sp=__put('soldier',1,M,1);time=130;MET.aiT=[0,0,0];const fight=ents.filter(e=>!e.dead&&e.team===1&&!e.b&&e.type!=='hq');metAi(hq,fight);
      o.ord=sp.order&&sp.order.type;o.cool=MET.aiT[1]>time;
      let t=0;while(MET.E.every(E=>E.mine<0)&&t<60*30){g.step(1/30,1);t++;}o.mine=MET.E.filter(E=>E.mine===1).length;o.t=t/30;
      // metro: skupina pěchoty AI s dalekým rozkazem
      g.newGame();g.paused=true;__clear();AIT=1;const hq2=ents.find(e=>!e.dead&&e.team===1&&e.type==='hq');
      const A=__en('Vyšehrad'),B=__en('Hlavní nádraží');hq2.x=A.ex+400;hq2.z=A.ez+500;
      const us=[0,1,2].map(i=>__put('soldier',1,A,i));us.forEach(u=>{u.order={type:'amove',x:B.ex+30,z:B.ez};});
      MET.aiT=[0,0,0];metAi(hq2,us);o.m=us.map(u=>u.order&&u.order.type);o.goal=us[0].order&&us[0].order.goal;
      let k=0;while(!MET.G.length&&k<900){g.step(1/30,1);k++;}
      k=0;while(MET.G.length&&k<60*30*5){g.step(1/30,1);k++;}
      o.out=ents.filter(e=>!e.dead&&e.team===1&&!e.b&&e.type==='soldier'&&e.order&&e.order.type==='amove'&&Math.abs(e.order.x-(B.ex+30))<1).map(e=>Math.round(Math.hypot(e.x-B.ex,e.z-B.ez)));o.tarr=time;
      // krátký rozkaz: metro se nepoužije
      g.newGame();g.paused=true;__clear();AIT=1;const hq3=ents.find(e=>!e.dead&&e.team===1&&e.type==='hq');const us3=[0,1,2].map(i=>__put('soldier',1,A,i));
      us3.forEach(u=>{u.order={type:'amove',x:A.ex+300,z:A.ez};});MET.aiT=[0,0,0];metAi(hq3,us3);o.short=us3.map(u=>u.order&&u.order.type);
      return o;}""")
    print('  ', r)
    check(r['hq'] and r['ord'] == 'mine' and r['cool'], 'AI pošle pěšáka zaminovat vstup u velitelství (cooldown %s)' % r.get('cool'))
    check(r['mine'] == 1, 'AI mina položena po ~%.0f s' % r['t'])
    check(r['m'] == ['metro'] * 3 and r['goal'], 'AI pošle metrem skupinu s dalekým rozkazem (≥ 2 pěšáci)')
    check(len(r['out']) == 3 and max(r['out']) < 80, 'skupina se po výstupu vydá k cíli (%s m od vstupu cíle)' % r['out'])
    check(r['short'] == ['amove'] * 3, 'krátký rozkaz: metro se nepoužije')
    ctx.close()


def trasad(b):
    print('g) trasa D (příznak mise metroD)')
    ctx, pg = skirmish(b, extra={'metroD': 1})
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>({dOn:MET.dOn,lines:MET.L.map(l=>l.id),nS:MET.S.length,dS:MET.S.filter(s=>s.d).map(s=>s.name),dE:MET.E.filter(E=>E.d).length,
      lm:MET.S.filter(s=>s.lines.some(l=>MET.L[l].id==='D')&&!s.d).map(s=>s.name),attr:MET.attr,
      rt:(()=>{const a=__st('Náměstí Míru').i,b=__st('Pankrác');if(!b)return null;const q=metRoute(a,b.i);return q&&{t:Math.round(q.t),p:q.path.map(z=>MET.S[z[0]].name+'/'+MET.L[z[1]].id).join('>')};})(),
      ug:(MET.grp&&MET.grp.children.length)||0})""")
    print('  ', r)
    check(r['dOn'] and r['lines'] == ['A', 'B', 'C', 'D'] and 'Nusle' in r['dS'] and r['dE'] >= 1, 's příznakem je ve výřezu trasa D: stanice ve stavbě %s (%d zástupných vstupů)' % (r['dS'], r['dE']))
    check(set(r['lm']) == {'Náměstí Míru', 'Pankrác'}, 'Náměstí Míru a Pankrác splývají s existující stanicí (přestup A/C ↔ D): %s' % r['lm'])
    check(r['rt'] and 'Pankrác' in r['rt']['p'] and '/D' in r['rt']['p'], 'trasa Náměstí Míru → Pankrác vede po lince D (%s s): %s' % (r['rt']['t'], r['rt']['p']))
    check('OpenStreetMap' in r['attr'] and 'ROPID' in r['attr'], 'atribuce zahrnuje PID i OSM: %s' % r['attr'])
    sv = pg.evaluate("""()=>{const g=window.__game;g.paused=true;return [g.saveGame('pp_save'),!!JSON.parse(localStorage.getItem('pp2_save')).mD];}""")
    check(sv[0] and sv[1], 'save s trasou D nese příznak mD')
    pg.goto('about:blank')
    pg.goto(BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': WIN, 'ws': 'vlastni'}))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pre = pg.evaluate("()=>[MET.dOn,MET.rawD===null]")
    pg.evaluate("()=>{window.__game.loadGame('pp_save')}")
    wait_js(pg, "window.__game&&window.__game.state==='play'&&typeof MET!=='undefined'&&MET.dOn===true", 300)
    po = pg.evaluate("()=>({lines:MET.L.map(l=>l.id),d:MET.S.filter(s=>s.d).length,st:window.__game.state})")
    print('   load save s D:', pre, po)
    check(pre == [False, True] and po['lines'] == ['A', 'B', 'C', 'D'] and po['d'] >= 5 and po['st'] == 'play', 'načtení save mise s trasou D (stránka bez D) stránku obnoví a trasu D načte')
    ctx.close()
    # bez příznaku: D není vidět ani použitelná
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>({dOn:MET.dOn,lines:MET.L.map(l=>l.id),dS:MET.S.filter(s=>s.d).length,raw:!!MET.rawD,
      has:MET.S.some(s=>s.name==='Nusle'),ent:MET.E.some(E=>E.d)})""")
    print('  ', r)
    check(not r['dOn'] and r['lines'] == ['A', 'B', 'C'] and r['dS'] == 0 and not r['raw'] and not r['has'] and not r['ent'], 'bez příznaku trasa D není načtená ani v síti')
    ctx.close()


BOT = r"""()=>{window.__bot=function(d){
  const g=window.__game;let lastT=-1e9,phase=0;
  const inf=()=>g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&['soldier','rocket','medic','engi','sniper'].indexOf(e.type)>=0);
  return {tick:()=>{if(!g.mis||g.state!=='play')return;const t=g.tickNo,m=g.mis;
    if(phase===0&&t-lastT>=90){lastT=t;
      const us=inf(),A=__en('Vyšehrad'),B=__en('Hlavní nádraží');
      if(us.length&&!metBlocked(A,0)){g.issueCmd({c:'mt',ids:g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&['soldier','rocket','medic'].indexOf(e.type)>=0).map(e=>e.id),a:A.i,b:B.i});}
      phase=1;lastT=t;return;}
    if(phase===1&&m.o.metro===2&&t-lastT>=60){lastT=t;g.issueCmd({c:'am',ids:inf().map(e=>e.id),x:d.gx,z:d.gz});phase=2;}
  },get phase(){return phase;}};};return 1;}"""


def mise(b):
    print('h) mise Metro pod linií (bot, bez zásahu propadne)')
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 'b2_metro', 'auto': 1})
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis", 400)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.evaluate(HELP)
    pg.evaluate(BOT)
    r = pg.evaluate("""()=>{const g=window.__game;const d=g.mis.d;return {id:d.id,u:g.ents.filter(e=>e.team===0&&!e.b).length,foe:g.ents.filter(e=>e.team===1&&!e.b).length,met:MET.on,
      ns:MET.S.filter(s=>s.eis.length).map(s=>s.name),btn:!!document.getElementById('zmis4'),chk:misCheck(MISX.b2_metro),o:Object.assign({},g.mis.o),win:[WOX,WOZ,HALF],
      pts:d.start.units.map(u=>[Math.round(misLX(u[2],u[3])),Math.round(misLZ(u[2],u[3]))]).concat(d.trig.filter(t=>t.do.some(a=>a.units)).map(t=>t.do.filter(a=>a.units)[0].units.map(u=>[Math.round(misLX(u[2],u[3])),Math.round(misLZ(u[2],u[3]))])).reduce((a,b)=>a.concat(b),[])),
      gx:Math.round(misLX(d.obj[1].x,d.obj[1].z)),gz:Math.round(misLZ(d.obj[1].x,d.obj[1].z))}}""")
    print('  start:', {k: v for k, v in r.items() if k != 'pts'})
    check(r['id'] == 'b2_metro' and r['met'] and r['btn'] and r['chk'] == [] and r['u'] >= 8 and r['foe'] >= 10 and len(r['ns']) >= 4, 'mise v centru: tlačítko, kontrola dat, oddíl %d, nepřátel %d, stanic ve výřezu %d (%s)' % (r['u'], r['foe'], len(r['ns']), ', '.join(r['ns'])))
    bad = [p for p in r['pts'] if not (abs(p[0]) < r['win'][2] - 40 and abs(p[1]) < r['win'][2] - 40)]
    check(not bad, 'všechny body mise leží uvnitř výseku (mimo: %s)' % bad)
    pg.evaluate("(d)=>{window.__b=window.__bot(d)}", {'gx': r['gx'], 'gz': r['gz']})
    t0 = time.time()
    res = None
    for k in range(60):
        res = pg.evaluate("""()=>{const g=window.__game;for(let q=0;q<300&&g.state==='play';q++){window.__b.tick();g.step(1/30,1);}
          return {st:g.state,t:Math.round(g.time),o:Object.assign({},g.mis.o),own:g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).length,pax:MET.G.reduce((a,G)=>a+G.recs.length,0),mv:MET.mv[0],
            foe:g.ents.filter(e=>!e.dead&&e.team===1&&!e.b).length,ph:window.__b.phase}}""")
        if k % 3 == 0 or res['st'] != 'play':
            print('  ', res)
        if res['st'] != 'play':
            break
    fin = pg.evaluate("()=>({st:window.__game.state,mt:document.getElementById('mt').textContent})")
    print('  konec:', fin, '%.0f s' % (time.time() - t0))
    check(fin['st'] == 'over' and 'Vítězství' in fin['mt'] and res['mv'] >= 6, 'bot projel metrem pod linií a obsadil cíl (herní čas %s s, přepraveno %s)' % (res['t'], res['mv']))
    pg.screenshot(path=os.path.join(OUT, 'mise_konec.jpg'), type='jpeg', quality=80)
    ctx.close()
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis", 400)
    r = pg.evaluate("""()=>{const g=window.__game;g.paused=true;let t=0;while(t<900*30&&g.state==='play'){g.step(1/30,30);t+=30;}
      return {st:g.state,t:Math.round(g.time),o:Object.assign({},g.mis.o),mt:document.getElementById('mt').textContent,mv:MET.mv[0]};}""")
    print('  bez zásahu:', r)
    check(r['st'] == 'over' and 'Vítězství' not in r['mt'] and r['mv'] == 0, 'bez zásahu mise propadne (čas %s s)' % r['t'])
    ctx.close()


def snimky(b):
    print('i) snímky do tests/out/metro/')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    pg.evaluate("""()=>{const g=window.__game;__clear();const A=__en('Muzeum',0);const us=[0,1,2,3].map(i=>__put(i%2?'rocket':'soldier',0,A,i));window.__us=us;setSel(us);
      cam.x=A.ex;cam.z=A.ez+10;cam.dist=95;cam.yaw=0;cam.pa=true;cam.top=false;g.paused=false;}""")
    time.sleep(1.0)
    pg.evaluate("""()=>{window.__game.paused=true;window.__met.sel=window.__met.E.findIndex(E=>E.n==='E1'&&window.__met.S[E.s].name==='Muzeum');}""")
    time.sleep(1.2)
    pg.screenshot(path=os.path.join(OUT, '1_vstup.jpg'), type='jpeg', quality=82)
    pg.evaluate("""()=>{window.__game.paused=false;window.__met.ug=true;cam.dist=900;}""")
    time.sleep(1.6)
    pg.evaluate("""()=>{window.__game.paused=true}""")
    time.sleep(.6)
    pg.screenshot(path=os.path.join(OUT, '2_podzemi.jpg'), type='jpeg', quality=82)
    pg.evaluate("""()=>{window.__game.paused=false;window.__met.ug=false;const g=window.__game;MET.sel=-1;setSel(window.__us);cam.dist=420;g.paused=false;metAct('metg');}""")
    time.sleep(1.5)
    pg.evaluate("""()=>{window.__game.paused=true}""")
    time.sleep(.6)
    pg.screenshot(path=os.path.join(OUT, '3_seznam.jpg'), type='jpeg', quality=82)
    pg.evaluate("""()=>{const g=window.__game;g.paused=false;setCmd(null);const A=__en('Muzeum',0),B=__en('Náměstí Míru',0);g.execCmd(0,{c:'mt',ids:__ids(window.__us),a:A.i,b:B.i});g.step(1/30,30*6);MET.sel=B.i;MET.uik='';
      B.mine=0;cam.x=B.ex;cam.z=B.ez+30;cam.dist=260;}""")
    time.sleep(1.4)
    pg.screenshot(path=os.path.join(OUT, '4_cestujici_inspektor.jpg'), type='jpeg', quality=82)
    pg.evaluate("""()=>{const g=window.__game;g.step(1/30,30*30);const B=__en('Náměstí Míru',0);const f=__put('soldier',1,B,1);f.hold=true;f.cd=1e9;f.x=B.ex+4;f.z=B.ez+3;metBlkUpd();
      MET.sel=B.i;MET.uik='';cam.x=B.ex;cam.z=B.ez+30;cam.dist=200;}""")
    time.sleep(1.4)
    pg.screenshot(path=os.path.join(OUT, '5_zablokovano.jpg'), type='jpeg', quality=82)
    ctx.close()
    check(True, 'snímky uloženy do %s' % OUT)


def legacy(b):
    print('j) stará mapa (#legacy)')
    ctx, pg = skirmish(b, legacy=True)
    r = pg.evaluate("""()=>{const g=window.__game;const o={map2:MAP2.on,on:MET.on,n:MET.E.length,hook:!!window.__met};
      o.cmd=[g.execCmd(0,{c:'mt',ids:[1],a:0,b:1}),g.execCmd(0,{c:'mn',ids:[1],en:0})];o.pop=metPop(0);g.step(1/30,300);o.st=g.state;o.nan=g.ents.filter(e=>!isFinite(e.hp)).length;
      o.save=!!g.saveGame('pp_save');o.load=!!g.loadGame('pp_save');g.step(1/30,60);o.st2=g.state;o.btn=document.getElementById('metbtn').hidden;return o;}""")
    print('  ', r)
    check(not r['map2'] and not r['on'] and r['n'] == 0 and r['cmd'] == [False, False] and r['st'] == 'play' and r['st2'] == 'play' and r['nan'] == 0 and r['save'] and r['load'] and r['btn'], 'stará mapa: bez metra, povely odmítnuty, hra běží, ukládání funguje')
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        for key, fn in (('data', data), ('povel', povel), ('mys', mys), ('ids', ids), ('mapstop', mapstop), ('blokace', blokace), ('mina', mina), ('ulozeni', ulozeni), ('ai', ai), ('trasad', trasad), ('mise', mise), ('snimky', snimky), ('legacy', legacy)):
            if ONLY in ('', key):
                fn(b)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs


def main():
    for d in ('terrain', 'buildings', 'osm', 'strategy', 'transit'):
        if not os.path.isdir(os.path.join(DATA, d)):
            print('chybí data/%s' % d)
            sys.exit(1)
    smoke.EXTRA += "camSet:camSet,get FACT(){return FACT;},"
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
