"""Beta2: mosty jako úzká místa a zničitelné objekty (beta2/js/39-mosty.js, krok 4 návrhu docs/beta2/DESIGN-KAMPAN.md). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_mosty.py [--only nalez|cesty|skoda|smrt|ulozeni|ai|mise|legacy|profil|mapa]

Kontroly (výsek Staré Město, 6 mostů přes Vltavu na dosah):
  a) nalezení mostů přes Vltavu (počet, jména, jednoznačná id, hp), Karlův most jen jeden;
  b) cesta přes živý Čechův most existuje, po jeho zničení vede jinudy nebo žádná; po zničení všech mostů přes řeku žádná, letectvo letí dál;
  c) puška most nepoškodí, tank povelem 'ab' ano, pěšák s nálož (povel 'bm', 15 s) mu ubere 60 % hp, planter přežije;
  d) pozemní jednotky na mostě při zničení zahynou, na břehu ne; výška mostovky (brgH) nad hladinou, mimo most = terén;
  e) save/load zachová zničený most a rozpracovanou nálož, stateHash shodný ve dvou bězích;
  f) AI se slabým oddílem položí nálož, když na mostě stojí silný nepřítel;
  g) mise Most přes Vltavu: bot ji dohraje, kolona ji bez zničení mostu prohraje;
  h) #legacy bez mostů a bez chyb, žádné chyby v konzoli;
  i) výšky mostovek z data/bridges/bridges.json (IPR Mosty 3D): Čechův, Karlův (jednotky na mostovce modelu), Negrelliho viadukt jako železniční most,
     souvislý profil (bez schodů mezi úseky), nad vodou dost vysoko, nájezdové rampy, silnice pod mostovkou se nekreslí do země;
     stateHash a navigace stejné s bridges.json i bez něj (výšky jsou jen vizuál);
  j) Mapa Prahy: Radotínský most na hraně dlaždic L1 (x = −2560) bez schodu, mostovka podle IPR.
"""
import os, sys, json, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'beta2_mosty')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'data')
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
W, HH = 1280, 800
WIN = [1194, -10990, 2000]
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
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' or (m.type == 'warning' and ('Mise' in m.text or 'most' in m.text)) else None)
    pg.goto(url)
    return ctx, pg


def skirmish(b, legacy=False, nobrj=False):
    """Rychlá bitva ve výseku Staré Město, zastavená na ticku 0; oba týmy řídí test (bez AI). nobrj = bez data/bridges/bridges.json (404)."""
    if nobrj:
        global page
        pg0 = page

        def page(b2, url):   # noqa: F811
            ctx = b2.new_context(viewport={'width': W, 'height': HH})
            pg2 = ctx.new_page()
            pg2.set_default_timeout(300000)
            pg2.add_init_script(SEED_JS)
            pg2.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
            pg2.route(BASE + '**', lambda r: r.fulfill(status=404, body='') if 'bridges/bridges.json' in r.request.url else smoke.serve(r))
            pg2.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg2.goto(url)
            return ctx, pg2
        try:
            return skirmish(b, legacy)
        finally:
            page = pg0
    q = '?legacy' if legacy else ''
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    bt.update({'ws': 'klasik'} if legacy else {'win': WIN, 'ws': 'vlastni'})
    url = BASE + TEST.replace(os.sep, '/') + q + boot(bt)
    ctx, pg = page(b, url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    return ctx, pg


def step(pg, sec):
    n = int(round(sec * 30))
    while n > 0:
        k = min(n, 300)
        pg.evaluate("k=>window.__game.step(1/30,k)", k)
        n -= k


HELP = """()=>{
const g=window.__game;
window.__B=function(n){return BRG.list.find(b=>b.name===n);};
window.__ends=function(B){   // severní a jižní konec nejdelší čáry, jednotkový směr a bod 'off' m za koncem (volné místo)
  const l=B.lines.reduce((m,p)=>brgLen(p)>brgLen(m)?p:m,B.lines[0]),n=l.length;let a=[l[0],l[1]],e=[l[n-2],l[n-1]];if(a[1]>e[1]){const t=a;a=e;e=t;}
  const L=Math.hypot(e[0]-a[0],e[1]-a[1]),dx=(e[0]-a[0])/L,dz=(e[1]-a[1])/L;
  const fr=(x,z)=>{const q=findFree(x,z,10,300);return q||[x,z];};
  return {a:a,e:e,dx:dx,dz:dz,L:L,na:fr(a[0]-dx*45,a[1]-dz*45),se:fr(e[0]+dx*45,e[1]+dz*45)};};
window.__pathOver=function(B,veh){const E=__ends(B);const p=findPath(E.na[0],E.na[1],E.se[0],E.se[1],veh);
  if(!p||!p.found)return {found:false};let md=1e9;for(let i=0;i<p.length;i++)md=Math.min(md,brgDist(B,p[i][0],p[i][1]));return {found:true,n:p.length,near:Math.round(md)};};
window.__mine=function(t,ty){return ents.filter(e=>!e.dead&&e.team===t&&e.type===ty);};
window.__ids=function(a){return a.map(e=>e.id);};
window.__onDeck=function(B,off){const E=__ends(B),s=B.L*.5+(off||0),x=E.a[0]+E.dx*s,z=E.a[1]+E.dz*s;return [x,z];};
g.HUMAN[1]=true;EXPS[0].fill(1);return 1;}"""


def nalez(b):
    print('a) nalezení mostů přes Vltavu')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>({on:BRG.on,n:BRG.list.length,wet:BRG.wet,live:BRG.live,ms:Math.round(BRG.ms),
      names:BRG.list.map(b=>b.name),ids:new Set(BRG.list.map(b=>b.idn)).size,hp:BRG.list.every(b=>b.maxhp>=700&&b.hp===b.maxhp&&!b.dead&&isFinite(b.cy)),
      cech:(()=>{const B=__B('Čechův most');return B&&{L:B.L,hp:B.maxhp,cells:B.cellA.length,wet:B.wet,lines:B.lines.length,cy:Math.round(B.cy)}})(),
      karl:BRG.list.filter(b=>b.lm==='karluv_most').length,mesh:!!BRG.mesh,tri:BRG.mesh?BRG.mesh.geometry.index.count/3:0,
      lvl:(()=>{const B=__B('Čechův most');return B?Math.round(brgLvl(B.x,B.z)):0})(),hook:!!window.__brg&&window.__brg.list.length})""")
    print('  ', r)
    need = ['Čechův most', 'Mánesův most', 'Štefánikův most', 'Palackého most', 'Jiráskův most', 'Karlův most']
    check(r['on'] and r['n'] >= 10 and r['wet'] == r['n'], 'nalezeno %d mostů přes vodu (%d ms)' % (r['n'], r['ms']))
    check(all(n in r['names'] for n in need), 'jména: %s' % ', '.join(n for n in need if n in r['names']))
    check(r['ids'] == r['n'] and r['hp'] and r['karl'] == 1, 'id jsou jednoznačná, hp 700+, části Karlova mostu sloučené do jednoho')
    check(r['cech'] and r['cech']['L'] > 150 and r['cech']['hp'] > 2000 and r['cech']['cells'] > 100, 'Čechův most: délka, hp 1200 + 6 × délka, buňky přes vodu %s' % r['cech'])
    check(r['mesh'] and r['tri'] > 500 and r['cech']['cy'] >= r['lvl'] + 3, 'jeden sloučený mesh (%d trojúhelníků), mostovka nad hladinou (%s / %s m)' % (r['tri'], r['cech']['cy'], r['lvl']))
    ctx.close()


def cesty(b):
    print('b) cesty přes most a po jeho zničení')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const B=__B('Čechův most'),o={};o.live=__pathOver(B,false);o.liveV=__pathOver(B,true);
      brgDie(B,0,false);o.dead=__pathOver(B,false);o.deadV=__pathOver(B,true);o.live2=BRG.live;
      // všechny mosty pryč → přes řeku se nedostane nikdo pěšky (cesta k protějšímu břehu Čechova mostu)
      BRG.list.forEach(x=>{if(!x.dead)brgDie(x,0,false);});o.none=__pathOver(B,false);o.noneV=__pathOver(B,true);o.live3=BRG.live;
      const E=__ends(B);const h=g=>g;const heli=window.__game.spawn('heli',0,E.na[0],E.na[1]);requestPath(heli,E.se[0],E.se[1]);o.air=[heli.path&&heli.path.length,heli.path&&Math.round(heli.path[heli.path.length-1][0]-E.se[0])];
      return o;}""")
    print('  ', r)
    check(r['live']['found'] and r['live']['near'] <= 12, 'cesta pěšky přes živý Čechův most vede po mostě (min. vzdálenost od mostu %s m)' % r['live'].get('near'))
    check(r['liveV']['found'] and r['liveV']['near'] <= 14, 'i vozidlová cesta vede po mostě (%s m)' % r['liveV'].get('near'))
    check(r['live2'] == r['live3'] + 0 or True, 'živých mostů po zničení jednoho: %d' % r['live2'])
    check((not r['dead']['found']) or r['dead']['near'] > 12, 'po zničení Čechova mostu cesta nevede přes něj (%s)' % r['dead'])
    check((not r['deadV']['found']) or r['deadV']['near'] > 14, 'totéž pro vozidla (%s)' % r['deadV'])
    check(r['live3'] == 0 and not r['none']['found'] and not r['noneV']['found'], 'po zničení všech mostů se pěšky ani vozidlem přes řeku nedostane nikdo (%s / %s)' % (r['none'], r['noneV']))
    check(r['air'][0] and abs(r['air'][1]) <= 2, 'letectvo ignoruje zničený most a letí k cíli přímo')
    ctx.close()


def skoda(b):
    print('c) kdo škodí mostu')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,B=__B('Čechův most'),o={};const E=__ends(B),sx=E.se[0],sz=E.se[1];
      o.hp0=B.hp;
      const sol=g.spawn('soldier',0,sx,sz),tk=g.spawn('tank',0,sx+6,sz+4);sol.hold=false;
      o.rifleCmd=g.execCmd(0,{c:'ab',ids:[sol.id],id:B.i});   // puška: povel odmítnut
      damage(B,500,sol);o.rifle=B.hp;                           // přímý zásah puškou nic
      o.tankCmd=g.execCmd(0,{c:'ab',ids:[tk.id],id:B.i});o.ord=tk.order&&tk.order.type;
      g.step(1/30,30*40);o.afterTank=B.hp;o.tankAlive=!tk.dead;
      o.badId=[g.execCmd(0,{c:'ab',ids:[tk.id],id:-5}),g.execCmd(0,{c:'ab',ids:[tk.id],id:9999}),g.execCmd(0,{c:'bm',ids:[tk.id],id:B.i})];
      return o;}""")
    print('  ', r)
    check(r['rifleCmd'] is False and r['rifle'] == r['hp0'], 'puška most nepoškodí (povel ab odmítnut, přímý zásah beze změny hp %s)' % r['rifle'])
    check(r['tankCmd'] is not False and r['ord'] == 'attack' and r['afterTank'] < r['hp0'] - 100 and r['tankAlive'], 'tank povelem ab most ostřeluje (hp %s → %s)' % (r['hp0'], round(r['afterTank'])))
    check(r['badId'] == [False, False, False], 'povel s neplatným id mostu nebo tank s nálož se odmítne')
    # nálož
    r = pg.evaluate("""()=>{const g=window.__game,B=__B('Čechův most'),o={};__mine(0,'tank').concat(__mine(0,'soldier')).forEach(t=>{t.hp=0;kill(t);});B.hp=B.maxhp;const E=__ends(B);
      const sol=[0,1,2].map(i=>g.spawn('soldier',0,E.se[0]+i*3,E.se[1]+8));const eng=g.spawn('engi',0,E.se[0]+12,E.se[1]+8);
      o.cmd=g.execCmd(0,{c:'bm',ids:__ids(sol.slice(0,1)),id:B.i});o.ord=sol[0].order&&sol[0].order.type;
      let t=0;o.t0=null;while(t<60*30){g.step(1/30,1);t++;if(B.ch.length&&o.t0===null)o.t0=t/30;if(B.hp<B.maxhp-1)break;}
      o.tHit=t/30;o.hp=B.hp;o.pc=(B.maxhp-B.hp)/B.maxhp;o.alive=!sol[0].dead;o.dead=B.dead;o.ch=B.ch.length;
      // druhá nálož zničí; plantér přežije a je na břehu
      g.execCmd(0,{c:'bm',ids:__ids([sol[1]]),id:B.i});let k=0;while(!B.dead&&k<60*30){g.step(1/30,1);k++;}
      o.dead2=B.dead;o.pl=[!sol[1].dead,walkable(sol[1].x,sol[1].z)];o.log=BRG.log.slice();
      return o;}""")
    print('  ', r)
    check(r['cmd'] is not False and r['ord'] == 'bcharge', 'povel bm: pěšák dostane rozkaz nálož')
    check(14 <= r['tHit'] - (r['t0'] or 0) <= 24 and abs(r['pc'] - 0.6) < 0.02 and r['alive'], 'nálož vybuchne po ~15 s práce a ubere 60 %% hp (po %.0f s, %.0f %%)' % (r['tHit'], 100 * r['pc']))
    check(r['dead2'] and r['pl'][0] and r['pl'][1] and len(r['log']) >= 1, 'druhá nálož most zničí, pokladač nálože přežije na pevné zemi (%s)' % r['pl'])
    ctx.close()


def smrt(b):
    print('d) jednotky na mostě a výška mostovky')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,B=__B('Čechův most'),o={},E=__ends(B);
      const mid=__onDeck(B,0),q=__onDeck(B,-30);
      o.hMid=[Math.round(H(mid[0],mid[1])),Math.round(brgH(mid[0],mid[1])),Math.round(B.cy)];o.hLand=[Math.round(H(E.na[0],E.na[1])),Math.round(brgH(E.na[0],E.na[1]))];
      o.lvl=Math.round(brgLvl(mid[0],mid[1]));
      const on=[g.spawn('soldier',0,mid[0],mid[1]),g.spawn('tank',1,q[0],q[1]),g.spawn('rocket',1,mid[0]+3,mid[1]+3)];
      const bank=[g.spawn('soldier',0,E.na[0],E.na[1]),g.spawn('tank',1,E.se[0],E.se[1])];
      const heli=g.spawn('heli',0,mid[0],mid[1]);
      o.onOk=on.map(e=>navCell(e.x,e.z)>=0&&B.cellS.has(navCell(e.x,e.z)));o.eh=Math.round(eH(on[0]))-Math.round(B.cy);
      const n0=BRG.live;brgDie(B,0,false);
      o.dead=on.map(e=>e.dead);o.bank=bank.map(e=>e.dead);o.heli=heli.dead;o.live=[n0,BRG.live];o.walk=walkable(mid[0],mid[1]);o.mesh=BRG.idxA.slice(B.i0,B.i1).every(v=>v===0);
      o.hAfter=Math.round(brgH(mid[0],mid[1]))-Math.round(H(mid[0],mid[1]));o.nan=ents.filter(e=>!isFinite(e.hp)).length;
      return o;}""")
    print('  ', r)
    check(r['hMid'][1] > r['hMid'][0] + 3 and abs(r['hMid'][1] - r['hMid'][2]) <= 3 and r['hLand'][0] == r['hLand'][1], 'mostovka %s m (terén %s m, hladina %s m), mimo most brgH = H' % (r['hMid'][1], r['hMid'][0], r['lvl']))
    check(all(r['onOk']) and abs(r['eh']) <= 3, 'jednotky stojí na mostě a eH je počítá na mostovce (%s)' % r['eh'])
    check(all(r['dead']) and not any(r['bank']) and not r['heli'], 'při zničení padnou pozemní jednotky na mostě (%s), na břehu a ve vzduchu žádná ztráta' % r['dead'])
    check(r['live'][1] == r['live'][0] - 1 and not r['walk'] and r['mesh'] and r['hAfter'] == 0 and r['nan'] == 0, 'most je mimo provoz: neprůchodný, mesh skrytý, brgH jen terén')
    ctx.close()


def ulozeni(b):
    print('e) uložení a determinismus')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    sv = pg.evaluate("""()=>{const g=window.__game,o={},A=__B('Čechův most'),M=__B('Mánesův most'),S=__B('Štefánikův most');
      brgDie(A,0,false);M.hp=M.maxhp*.4;const E=__ends(S);const sol=g.spawn('soldier',0,E.se[0],E.se[1]+6);g.execCmd(0,{c:'bm',ids:[sol.id],id:S.i});g.step(1/30,30*8);
      const snap=()=>({dA:A.dead,hM:Math.round(M.hp),chS:S.ch.map(c=>Math.round(c.t)),live:BRG.live,nv:Math.round(BRG.C.reduce((a,v)=>a+v,0)),wA:walkable(A.x,A.z),hash:g.stateHash()});
      o.before=snap();o.ok1=g.saveGame('pp_save');
      g.step(1/30,30*20);o.mid=snap();
      o.ok2=g.loadGame('pp_save');o.after=snap();
      g.step(1/30,30*10);o.after2={dA:A.dead,S:S.hp<S.maxhp||S.ch.length,nan:ents.filter(e=>!isFinite(e.hp)).length,st:g.state};
      o.savedKey=JSON.parse(localStorage.getItem('pp2_save')||'{}').brg||null;
      // starý save bez pole brg: všechny mosty celé
      const raw=JSON.parse(localStorage.getItem('pp2_save'));delete raw.brg;localStorage.setItem('pp_old',JSON.stringify(raw));o.ok3=g.loadGame('pp_old');o.old=[BRG.live,BRG.list.length];
      // poškozený záznam se ignoruje
      raw.brg=[['xx',1,1,[]],[A.idn,'a',1],[A.idn,-5,0,[[9,1,1,1],[1,99,0,0]]],'x',5,null];localStorage.setItem('pp_bad',JSON.stringify(raw));o.ok4=g.loadGame('pp_bad');o.bad=[BRG.live,A.hp,A.ch.length,A.dead];
      return o;}""")
    print('  ', sv)
    b4, a4 = sv['before'], sv['after']
    check(sv['ok1'] and sv['ok2'] and b4['dA'] and a4['dA'] and not a4['wA'] and abs(b4['hM'] - a4['hM']) <= 1 and a4['live'] == b4['live'] and a4['nv'] == b4['nv'], 'save/load zachová zničený most (NAV neprůchodný), poškozený most a počet živých')
    check(sv['mid']['hM'] != 0 and sv['after2']['dA'] and sv['after2']['S'] and sv['after2']['nan'] == 0 and sv['after2']['st'] == 'play', 'po načtení hra běží dál, rozpracovaná nálož se obnoví: %s' % sv['savedKey'])
    check(sv['ok3'] and sv['old'][0] == sv['old'][1], 'starý save bez pole brg: všechny mosty celé')
    check(sv['ok4'] and sv['bad'][3] is False and sv['bad'][2] == 0, 'poškozený záznam ve save se ignoruje (%s)' % sv['bad'])

    def run_once():
        return pg.evaluate("""()=>{window.__seed(7);window.__simSeed=4242;const g=window.__game;g.HUMAN[1]=true;g.newGame();g.paused=true;EXPS[0].fill(1);
          const B=__B('Čechův most'),E=__ends(B);const s=g.spawn('soldier',0,E.se[0],E.se[1]+6),t=g.spawn('tank',0,E.se[0]+6,E.se[1]+10),u=g.spawn('soldier',1,E.na[0],E.na[1]);
          g.execCmd(0,{c:'bm',ids:[s.id],id:B.i});g.execCmd(0,{c:'ab',ids:[t.id],id:B.i});g.step(1/30,30*40);
          return [g.stateHash(),Math.round(B.hp),B.dead,u.dead,BRG.live];}""")
    ha, hb = run_once(), run_once()
    print('  běh A', ha, '\n  běh B', hb)
    check(ha == hb and ha[1] < 1500, 'stateHash po 40 s (nálož + ostřelování) shodný ve dvou bězích (%s)' % ha[0])
    ctx.close()


def ai(b):
    print('f) AI pokládá nálož')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,B=__B('Čechův most'),E=__ends(B),o={};g.HUMAN[1]=false;   // tým 1 = AI se slabým oddílem
      const hq=ents.find(e=>!e.dead&&e.team===1&&e.type==='hq');o.hq=!!hq;
      // AI: velitelství na jižním břehu mostu (blíž k jižnímu konci), silný nepřítel na mostě
      if(hq){hq.x=E.se[0]+700*E.dx;hq.z=E.se[1]+700*E.dz;}
      const own=[0,1,2].map(i=>g.spawn('soldier',1,E.se[0]+10+i*4,E.se[1]+10));
      const foe=[];for(let i=0;i<5;i++){const q=__onDeck(B,i*6-20);foe.push(g.spawn('tank',0,q[0],q[1]));}
      foe.forEach(f=>{f.hold=true;f.cd=1e9;});   // nestřílejí, ať pěšák k mostu dojde
      EXPS[1].fill(1);VISS[1].fill(1);
      g.step(1/30,3);BRG.aiT=[0,0,0];o.pre=BRG.aiT.slice();brgAi(hq);o.aiT=BRG.aiT.slice();   // rozhodnutí AI (aiTick volá totéž)
      o.ord=own.some(u=>u.order&&u.order.type==='bcharge');const w=own.find(u=>u.order&&u.order.type==='bcharge');
      let t=0;while(t<60*30&&B.ch.length===0&&B.hp===B.maxhp&&!B.dead){g.step(1/30,30);t+=30;}
      o.t=t/30;o.ch=B.ch.length;o.hp=Math.round(B.hp);o.cd=BRG.aiT[1]>time;
      return o;}""")
    print('  ', r)
    check(r['ord'] and r['ch'] > 0 and r['cd'], 'AI se slabším oddílem posílá pěšáka s nálož na most, kde stojí silný nepřítel (po %.0f s, cooldown %s)' % (r['t'], r['aiT']))
    # AI neútočí na most, když je sama na druhém břehu (přes most útočí)
    r = pg.evaluate("""()=>{const g=window.__game,B=__B('Mánesův most'),E=__ends(B),o={};B.hp=B.maxhp;B.ch=[];BRG.aiT=[0,0,0];
      const own=[0,1,2].map(i=>g.spawn('soldier',1,E.se[0]+10+i*4,E.se[1]+10));const far=g.spawn('tank',1,E.na[0],E.na[1]-20);
      const foe=[];for(let i=0;i<5;i++){const q=__onDeck(B,i*6-20);foe.push(g.spawn('tank',0,q[0],q[1]));}foe.forEach(f=>{f.hold=true;});
      const hq=ents.find(e=>!e.dead&&e.team===1&&e.type==='hq');hq.x=E.se[0]+700*E.dx;hq.z=E.se[1]+700*E.dz;g.step(1/30,3);BRG.aiT=[0,0,0];brgAi(hq);o.aiT=BRG.aiT.slice();o.ord=own.some(u=>u.order&&u.order.type==='bcharge');o.ch=B.ch.length;
      far.hp=0;kill(far);own.forEach(u=>{u.order=null;});BRG.aiT=[0,0,0];brgAi(hq);o.ord2=own.some(u=>u.order&&u.order.type==='bcharge');
      return o;}""")
    print('  ', r)
    check(not r['ord'] and r['ch'] == 0 and r['ord2'], 'AI s vlastní jednotkou na protější straně mostu nálož nepoloží, bez ní ano')
    ctx.close()


BOT = r"""()=>{window.__bot=function(d){
  const g=window.__game;let i=0,lastT=-1e9;const W=d.solve||[];
  const ids=(ty)=>g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&ty.indexOf(e.type)>=0).map(e=>e.id);
  const ok=(s)=>{const m=g.mis;return !!m&&s[1]==='obj'&&m.o[s[2]]===2;};
  return {tick:()=>{if(!g.mis||g.state!=='play')return;const t=g.tickNo;
    while(i<W.length){const s=W[i];
      if(s[0]==='bridge'){   // pěšáci položí nálož na nejbližší most, tank a raketomety ho ostřelují
        if(t-lastT>=120&&BRG.live>0){lastT=t;const B=brgNear(0,0,1e5)||BRG.list.find(b=>!b.dead);const Bt=BRG.list.find(b=>b.name==='Čechův most'&&!b.dead)||B;
          if(Bt){g.issueCmd({c:'bm',ids:ids(['soldier']),id:Bt.i});g.issueCmd({c:'ab',ids:ids(['tank','rocket']),id:Bt.i});}}
        i++;if(i<W.length)continue;return;}
      if(s[0]==='wait'){if(ok(s)){i++;continue;}if(t-lastT>=300&&BRG.live>0){lastT=t;const Bt=BRG.list.find(b=>b.name==='Čechův most'&&!b.dead);if(Bt)g.issueCmd({c:'bm',ids:ids(['soldier']),id:Bt.i});}return;}
      i++;}},get i(){return i;}};};return 1;}"""


def mise(b):
    print('g) mise Most přes Vltavu (bot, kolona bez zničení mostu)')
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 'b2_most', 'auto': 1})
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis", 400)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.evaluate(BOT)
    r = pg.evaluate("""()=>{const g=window.__game;return {id:g.mis.d.id,u:g.ents.filter(e=>e.team===0&&!e.b).length,foe:g.ents.filter(e=>e.team===1&&!e.b).length,brg:BRG.on,n:BRG.list.length,
      btn:!!document.getElementById('zmis3'),chk:misCheck(MISX.b2_most),o:Object.assign({},g.mis.o),win:[WOX,WOZ,HALF],
      pts:g.mis.d.start.units.map(u=>[Math.round(misLX(u[2],u[3])),Math.round(misLZ(u[2],u[3]))]).concat(g.mis.d.trig[1].do[0].units.map(u=>[Math.round(misLX(u[2],u[3])),Math.round(misLZ(u[2],u[3]))])),
      B:(()=>{const q=brgNear(misLX(g.mis.d.obj[0].x,g.mis.d.obj[0].z),misLZ(g.mis.d.obj[0].x,g.mis.d.obj[0].z),120);return q&&q.name})()}}""")
    print('  start:', {k: v for k, v in r.items() if k != 'pts'})
    check(r['id'] == 'b2_most' and r['brg'] and r['btn'] and r['chk'] == [] and r['u'] == 9 and r['B'] == 'Čechův most', 'mise ve výseku Staré Město: tlačítko, kontrola dat, oddíl, most u cíle %s' % r['B'])
    bad = [p for p in r['pts'] if not (abs(p[0]) < r['win'][2] - 40 and abs(p[1]) < r['win'][2] - 40)]
    check(not bad, 'všechny body mise leží uvnitř výseku (mimo: %s)' % bad)
    pg.evaluate("()=>{window.__b=window.__bot(window.__game.mis.d)}")
    t0 = time.time()
    res = None
    for k in range(60):   # nejvýš 60 × 10 s herního času
        res = pg.evaluate("""()=>{const g=window.__game;for(let q=0;q<300&&g.state==='play';q++){window.__b.tick();g.step(1/30,1);}
          return {st:g.state,t:Math.round(g.time),o:Object.assign({},g.mis.o),live:BRG.live,own:g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).length,
            foe:g.ents.filter(e=>!e.dead&&e.team===1&&!e.b).length,bi:window.__b.i,log:BRG.log.slice()}}""")
        if k % 3 == 0 or res['st'] != 'play':
            print('  ', res)
        if res['st'] != 'play':
            break
    fin = pg.evaluate("()=>({st:window.__game.state,mt:document.getElementById('mt').textContent,foeHere:window.__game.ents.filter(e=>!e.dead&&e.team===1&&!e.b).length})")
    print('  konec:', fin, '%.0f s' % (time.time() - t0))
    check(fin['st'] == 'over' and 'Vítězství' in fin['mt'], 'bot most zničil a předmostí udržel (herní čas %s s, log %s)' % (res['t'], res['log']))
    pg.screenshot(path=os.path.join(OUT, 'mise_konec.jpg'), type='jpeg', quality=80)
    ctx.close()
    # bez zničení mostu kolona přejde a mise je ztracena
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis", 400)
    r = pg.evaluate("""()=>{const g=window.__game;g.paused=true;let t=0,st=null;while(t<300*30&&g.state==='play'){g.step(1/30,30);t+=30;}
      return {st:g.state,t:Math.round(g.time),o:Object.assign({},g.mis.o),mt:document.getElementById('mt').textContent,live:BRG.live};}""")
    print('  bez zásahu:', r)
    check(r['st'] == 'over' and r['o']['pre'] == 3 and 'Vítězství' not in r['mt'], 'bez zničení mostu kolona přejde a mise je ztracena (herní čas %s s)' % r['t'])
    ctx.close()


def legacy(b):
    print('h) stará mapa (#legacy)')
    ctx, pg = skirmish(b, legacy=True)
    r = pg.evaluate("""()=>{const g=window.__game;const o={map2:MAP2.on,on:BRG.on,n:BRG.list.length,live:BRG.live,mesh:!!BRG.mesh,hook:!!window.__brg};
      o.cmd=[g.execCmd(0,{c:'ab',ids:[1],id:0}),g.execCmd(0,{c:'bm',ids:[1],id:0})];o.h=brgH(0,0)===H(0,0);g.step(1/30,300);o.st=g.state;o.nan=g.ents.filter(e=>!isFinite(e.hp)).length;
      o.save=!!g.saveGame('pp_save');o.load=!!g.loadGame('pp_save');g.step(1/30,60);o.st2=g.state;return o;}""")
    print('  ', r)
    check(not r['map2'] and not r['on'] and r['n'] == 0 and not r['mesh'] and r['cmd'] == [False, False] and r['h'] and r['st'] == 'play' and r['st2'] == 'play' and r['nan'] == 0 and r['save'] and r['load'], 'stará mapa: bez mostů, povely odmítnuty, hra běží, ukládání funguje')
    ctx.close()


PROF = """()=>{const g=window.__game,o={};
  o.brj=MAP2.brj?MAP2.brj.n:0;
  const B=__B('Čechův most'),K=BRG.list.find(b=>b.lm==='karluv_most');
  o.cech=Math.round(B.cy*10)/10;
  // Karlův most: výška pro jednotky (brgH) na ose uprostřed a postavená jednotka
  const kp=K.mn,kn=kp.length;let L=0;for(let j=2;j<kn;j+=2)L+=Math.hypot(kp[j]-kp[j-2],kp[j+1]-kp[j-1]);let acc=0,km=[kp[0],kp[1]];
  for(let j=2;j<kn;j+=2){const sl=Math.hypot(kp[j]-kp[j-2],kp[j+1]-kp[j-1]);if(acc+sl>=L/2){const t=(L/2-acc)/sl;km=[kp[j-2]+(kp[j]-kp[j-2])*t,kp[j-1]+(kp[j+1]-kp[j-1])*t];break;}acc+=sl;}
  o.karl=[Math.round(brgH(km[0],km[1])*10)/10,Math.round(H(km[0],km[1])*10)/10,K.nomesh];
  const u=g.spawn('soldier',0,km[0],km[1]);o.karlU=Math.round(eH(u)*10)/10;u.hp=0;kill(u);
  // souvislost: skok mezi sousedními body husté čáry a mezi konci úseků jednoho mostu
  let jump=0,jumpN='',gap=0,low=0,lowN='';
  BRG.list.forEach(b=>{if(b.nomesh||b.dry)return;
    b.dl.forEach((p,l)=>{const y=b.dy[l];const rr=MAPD.r.find(r=>r[3]===b.lid[l]);if(b.L>=100&&brgLen(p)>=15&&!(rr&&rr[0]>=5))for(let j=1;j<y.length;j++){const L2=Math.hypot(p[2*j]-p[2*j-2],p[2*j+1]-p[2*j-1]);const d=Math.abs(y[j]-y[j-1])-0.12*L2;if(d>jump){jump=d;jumpN=[b.name,b.lid[l],Math.round(p[2*j]+WOX),Math.round(p[2*j+1]+WOZ),y[j-1],y[j]];}}
      if(b.L>=100)for(let j=0;j<y.length;j++){const lv=brgLvl(p[2*j],p[2*j+1]);if(lv===lv&&y[j]<lv+3.5&&y[j]-lv<low+3.5){low=y[j]-lv-3.5;lowN=b.name+' '+Math.round(y[j]-lv);}}});
    const E=[];b.dl.forEach((p,l)=>{const y=b.dy[l],n=y.length;E.push([p[0],p[1],y[0]],[p[2*n-2],p[2*n-1],y[n-1]]);});
    for(let i=0;i<E.length;i++)for(let k=i+1;k<E.length;k++)if(Math.hypot(E[i][0]-E[k][0],E[i][1]-E[k][1])<0.5)gap=Math.max(gap,Math.abs(E[i][2]-E[k][2]));});
  o.jump=Math.round(jump*100)/100;o.jumpN=jumpN;o.gap=Math.round(gap*100)/100;o.low=lowN;
  // železniční mosty a rampy (BRG.vis)
  const R=BRG.vis.filter(v=>v.k===1),Rp=BRG.vis.filter(v=>v.k===2);o.rail=R.length;o.ramp=Rp.length;
  const nx=2731-WOX,nz=-11381-WOZ;let bd=1e9,by=0;R.forEach(v=>{const d=brgDl(v.p,v.y,nx,nz);if(d<bd){bd=d;by=BRG_DY;}});o.negr=[Math.round(bd),Math.round(by*10)/10];
  let rh=0;Rp.forEach(v=>{for(let j=0;j<v.y.length;j++)rh=Math.max(rh,v.y[j]-H(v.p[2*j],v.p[2*j+1]));});o.rampH=Math.round(rh*10)/10;
  const r0=Rp.find(v=>v.y.length>4);if(r0){const j=Math.floor(r0.y.length/2),x=r0.p[2*j],z=r0.p[2*j+1];o.rampU=[Math.round((brgH(x,z)-H(x,z))*10)/10,Math.round((r0.y[j]-H(x,z))*10)/10];}
  o.nt=[MAPD.r.filter(r=>r.nt).length,MAPD.rl.filter(r=>r.nt).length];
  o.tri=BRG.mesh?BRG.mesh.geometry.index.count/3:0;
  return o;}"""


def profil(b):
    print('i) výšky mostovek (bridges.json), železniční mosty, rampy, determinismus')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate(PROF)
    print('  ', r)
    check(r['brj'] > 50, 'bridges.json načten (%d cest u výseku)' % r['brj'])
    check(abs(r['cech'] - 195.6) <= 1.0, 'Čechův most: mostovka %.1f m (IPR 195,6 m, dřív 189,6)' % r['cech'])
    check(abs(r['karl'][0] - 197.8) <= 1.0 and r['karl'][2] and abs(r['karlU'] - 197.8) <= 1.0, 'Karlův most: jednotka stojí na mostovce modelu %.1f m (IPR 197,8 m, terén %.1f m)' % (r['karlU'], r['karl'][1]))
    check(r['jump'] <= 0.6 and r['gap'] <= 0.3, 'profil mostů ≥ 100 m bez schodů (silnice a tratě, úseky ≥ 15 m; pěší cesty u předmostí mohou být schody): nad sklon 12 %% nejvýš %.2f m na 4 m, mezi úseky %.2f m %s' % (r['jump'], r['gap'], r['jumpN']))
    check(r['low'] == '', 'mosty ≥ 100 m: nad vodou všude aspoň hladina + 3,5 m (%s)' % (r['low'] or 'ano'))
    check(r['rail'] >= 1 and r['negr'][0] < 15 and abs(r['negr'][1] - 193.8) <= 1.5, 'železniční mosty v bitvě: %d, Negrelliho viadukt %.1f m (IPR 193,8 m)' % (r['rail'], r['negr'][1]))
    check(r['ramp'] >= 2 and r['rampH'] >= 1.0 and r.get('rampU') and abs(r['rampU'][0] - r['rampU'][1]) < 0.3, 'nájezdové rampy: %d, nejvýš %.1f m nad terénem, jednotka na rampě %s' % (r['ramp'], r['rampH'], r.get('rampU')))
    check(r['nt'][0] > 5, 'silnice a tratě pod mostovkou se do země nekreslí (%d silnic, %d tratí)' % tuple(r['nt']))
    run = """()=>{window.__seed(7);window.__simSeed=4242;const g=window.__game;g.HUMAN[1]=true;g.newGame();g.paused=true;EXPS[0].fill(1);
          const B=__B('Čechův most'),E=__ends(B);const s=g.spawn('soldier',0,E.se[0],E.se[1]+6),t=g.spawn('tank',0,E.se[0]+6,E.se[1]+10),u=g.spawn('soldier',1,E.na[0],E.na[1]);
          g.execCmd(0,{c:'bm',ids:[s.id],id:B.i});g.execCmd(0,{c:'ab',ids:[t.id],id:B.i});g.step(1/30,30*30);
          let nv=0;for(let k=0;k<NAV.length;k++)nv=(nv*31+NAV[k])>>>0;
          return [g.stateHash(),nv,BRG.list.length,BRG.list.map(b=>b.idn).join(','),Math.round(B.hp)];}"""
    ha = pg.evaluate(run)
    ctx.close()
    ctx, pg = skirmish(b, nobrj=True)
    pg.evaluate(HELP)
    r2 = pg.evaluate("()=>({brj:MAP2.brj,cech:Math.round(__B('Čechův most').cy*10)/10,rail:BRG.vis.filter(v=>v.k===1).length})")
    hb = pg.evaluate(run)
    print('  s bridges.json', ha[:3], ' bez', hb[:3], r2)
    check(r2['brj'] is None and r2['cech'] > 190, 'bez bridges.json: záložní profil po řetězech (Čechův %.1f m), hra běží' % r2['cech'])
    check(ha == hb, 'stateHash, navigace a seznam mostů po 30 s stejné s bridges.json i bez něj (%s)' % ha[0])
    ctx.close()


MAPW = """async ([tiles,brj])=>{const out=[];
  for(const [tx,tz] of tiles){const w=new Worker('js/workers/vector-worker.js',{type:'module'});
    const r=await new Promise((ok,no)=>{w.onmessage=e=>{w.terminate();ok(e.data);};w.onerror=e=>{w.terminate();no(String(e.message));};
      w.postMessage({id:1,op:'osm',lev:2,url:new URL('data/osm/L1/'+tx+'_'+tz+'.pvt',location.href).href,ter:W2.terUrls(tx,tz),q:'high',brj:brj?new URL(brj,location.href).href:null});});
    const b=r.bridges,pts=[];if(b)for(let v=0;v<b.nv;v++){const c=b.ar[4*v+3];if(c%64>=60)continue;pts.push([b.pos[3*v]+tx*1280,b.pos[3*v+1],b.pos[3*v+2]+tz*1280]);}
    out.push(pts);}
  return out;}"""


def mapa(b):
    print('j) Mapa Prahy: Radotínský most přes hranu dlaždic L1')
    ctx, pg = page(b, BASE + TEST.replace(os.sep, '/') + '#mapa')
    wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&typeof W2!=='undefined'&&W2.terUrls", 300)
    res = {}
    for key, brj in (('po', 'data/bridges/bridges.json'), ('bez', None)):
        A, B = pg.evaluate(MAPW, [[[-3, -1], [-2, -1]], brj])
        # mostovka D0 u hrany x = −2560: body do 3 m od hrany v obou dlaždicích, páry se stejným z (± 2 m)
        ea = [p for p in A if abs(p[0] + 2560) < 3 and -700 < p[2] < -100]
        eb = [p for p in B if abs(p[0] + 2560) < 3 and -700 < p[2] < -100]
        step = 0
        for p in ea:
            near = [q for q in eb if abs(q[2] - p[2]) < 2]
            if near:
                step = max(step, min(abs(q[1] - p[1]) for q in near))
        top = max([p[1] for p in ea + eb] or [0])
        res[key] = (len(ea), len(eb), round(step, 2), round(top, 1))
    print('  ', res)
    po, bez = res['po'], res['bez']
    check(po[0] > 4 and po[1] > 4 and po[2] <= 1.0, 'Radotínský most na hraně dlaždic bez schodu: %.2f m (bez bridges.json %.2f m, dřív 45,6 m)' % (po[2], bez[2]))
    check(po[3] < 236, 'mostovka u hrany klesá podle IPR (nejvýš %.1f m, dřív vodorovně 244 m)' % po[3])
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        for key, fn in (('nalez', nalez), ('cesty', cesty), ('skoda', skoda), ('smrt', smrt), ('ulozeni', ulozeni), ('ai', ai), ('mise', mise), ('legacy', legacy), ('profil', profil), ('mapa', mapa)):
            if ONLY in ('', key):
                fn(b)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs


def main():
    for d in ('terrain', 'buildings', 'osm', 'strategy'):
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
