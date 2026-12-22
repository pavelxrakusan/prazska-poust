"""Beta: stavebnice misí (MISD, misTick, rádio, nábor, zamčené typy, uložení, determinismus, dohratelnost). Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/missions_beta.py          # vše, dohratelnost jen ukázkové mise
    ... python tests/missions_beta.py --all      # dohratelnost všech misí v MISD (bot podle solve)
    ... python tests/missions_beta.py --only-solve   # jen dohratelnost (s --all všech misí)
    ... python tests/missions_beta.py --only-solve --mis rokle,libus   # dohratelnost jen vybraných misí
    ... python tests/missions_beta.py --new-only     # jen nové prvky stavebnice a snímky startu misí

Kontroly:
  1. formát: testovací mise přes __game.misLoad(obj): úkol reach + spouštěč objDone → radio + obj(vedlejší) + win, konec endGame(true,'mission'),
     rádio zapsané v __game.radioLog, panel úkolů #obj,
  2. nábor: neutrální jednotky (tým NEUT=3) nikdo nebere za cíl, nedají se zranit, po přiblížení jednotky týmu 0 (r 25 m) přejdou k týmu 0 s hláškou,
  3. zamčené typy: execCmd odmítne stavbu zamčeného typu, tlačítko „Zatím nedostupné“, spouštěč unlock ho povolí,
  4. uložení uprostřed ukázkové mise (Výsadek u Chuchle): stav úkolů, spouštěčů a náboru se obnoví, neutrální jednotky i klíče jednotek zůstanou,
     hlášky už spuštěných spouštěčů se nezopakují; save načte i ostrá verze,
  5. determinismus: ukázková mise se stejnými povely bota při 60 fps (high) a 30 fps (low) = stejný stateHash v kontrolních ticích,
  6. dohratelnost: bot podle MISD[i].solve dohraje misi (vítězství) do limitu herního času.
Snímek: tests/out/hra/mis_vysadek.png (panel úkolů).
"""
import os, sys, json, time as _time
from urllib.parse import quote
ALL = '--all' in sys.argv
ONLY_SOLVE = '--only-solve' in sys.argv
NEW_ONLY = '--new-only' in sys.argv   # jen kontroly nových prvků stavebnice (7) a snímky misí
ONLY_MIS = sys.argv[sys.argv.index('--mis') + 1].split(',') if '--mis' in sys.argv else None   # jen vybrané mise (dohratelnost), např. --mis rokle,libus
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get water(){return water},get fuel(){return fuel},validSpot:validSpot,kill:kill,expAt:function(t,x,z){var k=fogIdx(x,z);return k<0?-1:EXPS[t][k];},")
# bot pro test (jen testovací kopie stránky): kroky solve se provádějí podle čísla ticku, povely jdou přes issueCmd jako z UI
smoke.EXTRA += r"""__misBotI:(window.__misBot=function(d){
  var g=window.__game,i=0,last=null,lastT=-1e9,W=d.solve||[],t0=g.tickNo;
  function ids(who){var o=[];g.ents.forEach(function(e){if(!e.dead&&e.team===0&&!e.b&&(who==='all'||e.mk===who||e.mg===who))o.push(e.id);});return o;}
  function send(s){var u=ids(s[1]),P=window.__g2l(s[2],s[3]);if(u.length)g.issueCmd({c:s[0]==='move'?'mv':'am',ids:u,x:P[0],z:P[1]});}
  var cmd=null,cmdT=0;function has(ty){return g.ents.some(function(e){return !e.dead&&e.team===0&&e.type===ty;});}
  function doCmd(s){if(s[0]==='bd'){if(!has(s[1])){var P=window.__g2l(s[2],s[3]);g.issueCmd({c:'bd',t:s[1],x:P[0],z:P[1]});}}
    else if(s[0]==='tr'){if(!has(s[1])&&!g.ents.some(function(e){return !e.dead&&e.team===0&&e.queue&&e.queue.length;}))g.issueCmd({c:'tr',t:s[1]});}
    else if(s[0]==='ht'){g.issueCmd({c:'ht',n:s[1]});}
    else if(s[0]==='hc'){var h=g.ents.find(function(e){return !e.dead&&e.team===0&&e.hero;});if(h)g.issueCmd({c:'hc',i:s[1],x:h.x+25,z:h.z});}}
  function ok(s){var m=g.mis;if(!m)return false;if(s[1]==='obj')return m.o[s[2]]===2;if(s[1]==='trig')return m.f[s[2]]===1;if(s[1]==='rec')return m.rec[s[2]]===1;if(s[1]==='time')return g.tickNo-t0>=s[2]*30;
    if(s[1]==='at')return g.ents.some(function(e){return !e.dead&&e.team===0&&(s[2]==='all'||e.mk===s[2]||e.mg===s[2])&&Math.hypot(e.x-window.__g2l(s[3],s[4])[0],e.z-window.__g2l(s[3],s[4])[1])<=s[5];});
    return false;}
  return {get i(){return i;},tick:function(){
    if(!g.mis||g.state!=='play')return;var t=g.tickNo;
    while(i<W.length){var s=W[i];
      if(s[0]==='bd'||s[0]==='tr'||s[0]==='ht'||s[0]==='hc'){cmd=s;cmdT=-1e9;i++;continue;}   // příkaz se opakuje po 60 ticích, dokud neprojde další wait
      if(s[0]==='move'||s[0]==='amove'){last=s;lastT=t;send(s);i++;continue;}
      if(s[0]==='wait'){if(ok(s)){cmd=null;i++;continue;}if(cmd&&t-cmdT>=60){cmdT=t;doCmd(cmd);}if(last&&t-lastT>=450){lastT=t;send(last);}return;}
      i++;}
  }};
},1),__misHookI:(window.__misHook=function(D){
  var os=simTick;simTick=function(dt){os(dt);if(D.fin)return;var t=tickNo;if(D.bot)D.bot.tick();
    if(D.check.indexOf(t)>=0)D.cp[t]=stateHash();if(state!=='play'||t>=D.end){D.cp.end=[t,state,stateHash()];D.fin=1;}};
},1),"""
smoke.EXTRA += "c2SaveTry:function(){CAMP2=camp2New('pra');camp2Save(false);var r=localStorage.getItem('pp_camp2');CAMP2=null;return r;},"
smoke.EXTRA += "__noRenderOpt:(window.__noRender=function(){renderFrame=function(){};},1),"
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click, SEED_JS
from playwright.sync_api import sync_playwright

errs = []
CLOCK = os.path.join(ROOT, 'tools', 'trailer', 'clock.js')


def on_console(m):
    if m.type == 'error' and 'Failed to load resource' not in m.text:
        errs.append('console.error: ' + m.text)


def new_page(ctx, clock=False, q='low'):
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    if clock:
        pg.add_init_script(path=CLOCK)
    pg.add_init_script("window.__simSeed=12345")
    pg.add_init_script("try{localStorage.setItem('pp_q','%s');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}" % q)
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', on_console)
    return pg


def check(name, cond, ok):
    print(('OK   ' if cond else 'CHYBA ') + name)
    return ok and cond


def boot_url(mid, win):
    b = {'win': win, 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': mid, 'auto': 1}
    return BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(b))


WINS = {'klasik': [0, 0], 'zbraslav': [-1100, 900], 'chuchle': [-1200, -1300], 'libus': [1500, -1200], 'brezany': [1500, 1500]}   # jako WINS ve hře
META = {}   # id mise → {win, nen, hw, solve}


def mis_win(mid):
    d = META[mid]
    w = WINS.get(d.get('win'), WINS['klasik'])
    hw = 3000 if d.get('hw') == 3000 or d.get('nen') == 2 else 2000
    L = 4000 - hw
    return [max(-L, min(L, w[0])), max(-L, min(L, w[1])), hw]


LIB = """()=>{const g=window.__game;window.__T={
  spot:function(x,z,r0){for(let k=0;k<400;k++){const a=k*2.39996,r=r0+k*.8,px=x+Math.cos(a)*r,pz=z+Math.sin(a)*r;
     if(g.walkable(px,pz)&&!g.ents.some(e=>!e.dead&&Math.hypot(e.x-px,e.z-pz)<e.r+6))return [px,pz];}return null;},
  run:function(n){for(let i=0;i<n;i+=10)g.step(1/30,Math.min(10,n-i));},
  key:function(k){return g.ents.filter(e=>!e.dead&&(e.mk===k||e.mg===k));}
};return true;}"""

# testovací mise v aktuálním výseku: body A (start), B (neutrální skupina), C (cíl); souřadnice mise = souřadnice celé mapy (+WOX/WOZ)
FORMAT = """()=>{const g=window.__game,T=window.__T,W=g.WOX,Z=g.WOZ;
  const hq=g.ents.find(e=>!e.dead&&e.team===0&&e.type==='hq');
  const A=T.spot(hq.x+70,hq.z+70,0),B=T.spot(A[0]+110,A[1],0),C=T.spot(A[0]+40,A[1]+170,0);
  const pB=g.findPath(A[0],A[1],B[0],B[1],true,4e6),pC=g.findPath(B[0],B[1],C[0],C[1],true,4e6);
  const G=(p,dx,dz)=>window.__l2g(p[0]+(dx||0),p[1]+(dz||0));
  const d={id:'tst',n:'Testovací mise',start:{base:false,foe:false,cr:500,
      units:[['soldier',0,...G(A),'a'],['soldier',0,...G(A,10,0)],['soldier',0,...G(A,0,10)]]},
    rec:[{id:'g1',k:'r_g1',units:[['soldier',...G(B)],['medic',...G(B,8,6)]]}],
    obj:[{id:'o1',t:'reach',n:'Dojdi k cíli',who:'a',x:G(C)[0],z:G(C)[1],r:30},{id:'s1',t:'survive',n:'Vedlejší: vydrž',side:1,hid:1,T:999}],
    trig:[{id:'t1',when:{t:'objDone',id:'o1'},do:[{a:'radio',k:'r1'},{a:'obj',id:'s1'},{a:'win'}]}],
    radio:{r_g1:'Hlídka se přidává.',r1:'Cíl splněn.'}};
  const r=g.misLoad(d);g.paused=true;
  const m=g.mis,out={load:r,paths:[!!(pB&&pB.found),!!(pC&&pC.found)],A:A,B:B,C:C};
  out.o0=Object.assign({},m.o);out.team0=g.ents.filter(e=>!e.dead&&e.team===0).map(e=>e.type);out.neut=g.ents.filter(e=>!e.dead&&e.team===3).length;
  // neutrální jednotky: nepřátelský voják vedle nich na ně nestřílí, zásah je nezraní
  const nb=T.key('g1'),hp0=nb.map(e=>e.hp),ep=T.spot(B[0]+14,B[1]-14,0),en=g.spawn('soldier',1,ep[0],ep[1]);
  T.run(120);out.enTarget=en.target?en.target.team:null;g.damage(nb[0],50,en);out.neutHp=[hp0,T.key('g1').map(e=>e.hp)];g.kill(en);
  out.recBefore=m.rec.g1;
  // povel útoku na neutrální jednotku = jen přesun (execCmd ji nepřijme jako cíl)
  const a0=T.key('a')[0];g.issueCmd({c:'at',ids:[a0.id],tid:nb[0].id,x:nb[0].x,z:nb[0].z});g.flushCmds();
  out.atNeut=[a0.order?a0.order.type:null,a0.target?a0.target.team:null];g.issueCmd({c:'st',ids:[a0.id]});g.flushCmds();
  // přiblížení jednotky týmu 0 → nábor
  const a=T.key('a')[0];g.issueCmd({c:'mv',ids:g.ents.filter(e=>!e.dead&&e.team===0).map(e=>e.id),x:B[0]-12,z:B[1]});
  let k=0;for(;k<3000&&m.rec.g1!==1;k+=10)T.run(10);
  out.recK=k;out.rec=m.rec.g1;out.recTeams=T.key('g1').map(e=>e.team);out.log1=g.radioLog.slice();
  out.minD=Math.min(...T.key('g1').map(e=>Math.hypot(e.x-a.x,e.z-a.z)));
  // cíl
  g.issueCmd({c:'mv',ids:[a.id],x:C[0],z:C[1]});
  for(k=0;k<4000&&g.state==='play';k+=10)T.run(10);
  out.k=k;out.state=g.state;out.o=Object.assign({},m.o);out.f=Object.assign({},m.f);out.log=g.radioLog.slice();
  out.mt=document.getElementById('mt').textContent;out.ms=document.getElementById('ms').textContent;
  return out;}"""

LOCK = """()=>{const g=window.__game,T=window.__T;
  const d={id:'tst_lock',n:'Test zámků',start:{cr:5000,water:500,fuel:500,lock:['barracks','refinery']},
    obj:[{id:'o1',t:'survive',n:'Vydrž',T:999}],trig:[{id:'u',when:{t:'time',T:3},do:[{a:'unlock',types:['barracks']}]}]};
  g.misLoad(d);g.paused=true;
  const hq=g.ents.find(e=>!e.dead&&e.team===0&&e.type==='hq');let sp=null;
  for(let k=0;k<60&&!sp;k++){const a=k*.7,r=70+k*3,x=hq.x+Math.cos(a)*r,z=hq.z+Math.sin(a)*r;if(g.validSpot(0,'barracks',x,z))sp=[x,z];}
  return {sp:sp,lock:Object.keys(g.mis.lock).sort()};}"""


def solve_run(pg, mid, max_s):
    """Bot podle solve v pozastavené hře (step po ticích). Vrací výsledek a herní čas."""
    return pg.evaluate("""([id,maxT])=>{const g=window.__game,d=g.MISD.find(m=>m.id===id),bot=window.__misBot(d);g.paused=true;
      let k=0;for(;k<maxT&&g.state==='play';k++){bot.tick();g.step(1/30,1);}
      const m=g.mis;return {state:g.state,t:k/30,step:bot.i,o:m?Object.assign({},m.o):null,f:m?Object.keys(m.f):null,rec:m?Object.assign({},m.rec):null,
        main:m?d.obj.filter(o=>!o.side).map(o=>m.o[o.id]):[],log:g.radioLog.slice(),mt:document.getElementById('mt').textContent,ms:document.getElementById('ms').textContent,
        alive:g.ents.filter(e=>!e.dead&&e.team===0).length,al:m?m.al:null,p:m?Object.assign({},m.p):null,
        own:[...new Set(g.ents.filter(e=>!e.dead&&e.team===0&&e.b).map(e=>e.type))].sort(),lock:m?Object.keys(m.lock).sort():[]};}""", [mid, int(max_s * 30)])


def open_mission(ctx, mid, clock=False, q='low'):
    """Stránka s misí mid spuštěnou přes #boot {mis2, auto} (výsek podle mise). S virtuálními hodinami se před každým snímkem
    nejdřív zkontroluje start, takže hook v testu se nainstaluje přesně na ticku 0."""
    pg = new_page(ctx, clock, q)
    pg.goto(boot_url(mid, smoke.page_win(mis_win(mid))))
    t_end = _time.time() + 400
    while _time.time() < t_end:
        try:
            if pg.evaluate("()=>!!(window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id===%s)" % json.dumps(mid)):
                return pg
            if clock:
                pg.evaluate("()=>window.__pump(1000/30)")
        except Exception:
            pass
        pg.wait_for_timeout(250)
    raise TimeoutError('mise %s se nespustila' % mid)


def mis_shot(pg, mid):
    """Snímek startu mise s panelem úkolů: kamera u našeho velitele (nebo první jednotky)."""
    pg.evaluate("""()=>{const g=window.__game,u=g.ents.find(e=>!e.dead&&e.team===0&&e.type==='hero')||g.ents.find(e=>!e.dead&&e.team===0&&!e.b)||g.ents.find(e=>!e.dead&&e.team===0);
      if(u){g.cam.x=u.x;g.cam.z=u.z+20;g.cam.dist=280;}}""")
    pg.wait_for_timeout(900)
    pg.screenshot(path=os.path.join(OUT, 'mis_%s.png' % mid))


BAD_NEW = """()=>{const g=window.__game;
  const bad={id:'zla2',start:{hero:[0],hq:[0,0,['hq','xyz']],units:[['soldier',1,0,0,'p1']]},tod:2,
    pat:[{who:'nikdo',pts:[[0,0]]},{who:'p1',pts:[[0,0],[1,1]],r:-5}],
    obj:[{id:'o1',t:'reach',x:0,z:0},{id:'s1',t:'stealth',until:'o9',side:1},{id:'s2',t:'keep',who:'p1',until:'o1',side:1},{id:'o2',t:'charge'}],
    trig:[{id:'t1',when:{t:'alarm'},do:[{a:'amove',who:'p1',tgt:'zzz'},{a:'base',x:0,z:0,b:['tank']}]}],
    solve:[['wait','at','qq',0,0,10]]};
  return g.misCheck(bad);}"""

ROKLE = """()=>{const g=window.__game,T=window.__T,m=g.mis,v=T.key('velitel')[0];g.paused=true;
  const p1=T.key('p1'),pos0=p1.map(e=>[e.x,e.z]),pts=p1.map(()=>new Set());
  for(let k=0;k<30*150;k+=30){T.run(30);p1.forEach((e,i)=>{if(e.pt!==undefined)pts[i].add(e.pt);});if(k===30*40)break;}
  for(let k=0;k<30*110;k+=30){T.run(30);p1.forEach((e,i)=>{if(e.pt!==undefined)pts[i].add(e.pt);});}
  const nPts=pts.map(q=>q.size);T.run(0);
  const o={hero:!!v&&v.type==='hero',team0:g.ents.filter(e=>!e.dead&&e.team===0).map(e=>e.type),base:m.base,tod:m.d.tod,
    moved:p1.map((e,i)=>Math.hypot(e.x-pos0[i][0],e.z-pos0[i][1])),ord:p1.map(e=>e.order?e.order.type+(e.order.pat?':pat':''):null),al0:m.al,s10:m.o.s1,nPts:nPts};
  // velitel vejde přímo do cesty hlídce p1 → poplach, vedlejší úkol selže, posily jdou po veliteli
  const a=T.key('p1')[0],sp=T.spot(a.x+25,a.z,0);v.x=sp[0];v.z=sp[1];T.run(30);
  o.al=m.al;o.s1=m.o.s1;o.log=g.radioLog.slice();o.posily=T.key('posily').map(e=>e.order?e.order.type:null);
  o.patAm=T.key('p1').concat(T.key('p2'),T.key('p3')).map(e=>e.order?e.order.type:null);
  o.saved=g.saveGame('pp_save');return o;}"""

ROKLE_LD = """()=>{const g=window.__game;g.paused=false;document.getElementById('ld').click();g.paused=true;const m=g.mis;
  const o={mis:!!m,al:m&&m.al,s1:m&&m.o.s1,hash:!!g.stateHash()};window.__T.run(30);o.al2=m&&m.al;o.state=g.state;
  localStorage.removeItem('pp_save');localStorage.removeItem('pp_auto');return o;}"""

HLIDKA = """()=>{const g=window.__game,T=window.__T,m=g.mis,W=g.WOX,Z=g.WOZ;g.paused=true;
  const HQ=window.__g2l(-480,-1250),TG=window.__g2l(330,-830),hq=g.ents.find(e=>!e.dead&&e.team===0&&e.type==='hq'),own=g.ents.filter(e=>!e.dead&&e.team===0&&e.b).map(e=>e.type).sort();
  const o={own:own,hqD:hq?Math.hypot(hq.x-HQ[0],hq.z-HQ[1]):-1,base:m.base,foe:g.ents.filter(e=>!e.dead&&(e.team===1||e.team===2)).length,
    row:document.getElementById('buildRow').style.display};
  const all=()=>g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).map(e=>e.id);
  g.issueCmd({c:'am',ids:all(),x:TG[0],z:TG[1]});let k=0,scr=0;
  for(;k<30*260&&m.o.o2!==2&&g.state==='play';k+=30){T.run(30);
    // SCR (beta2, výškový bonus z terénu): po nalezení hlídky jdou bojové jednotky naproti vlně na hřeben na východě, ranění zůstanou u zdravotníka.
    // Důvod: průzkumník vlny stojí na hřebeni 22 m nad raněnými, vysK 1,04 mu prodlouží dostřel z 90 na 94 m a ranění stojí na hraně; naše skupina
    // do kopce (×0,9) neodpoví. Bez bonusu padne 1 raněný, s bonusem 2 – pasivní bot je na hraně, hráč skupinu na hřeben pošle.
    if(SCR&&!scr&&m.o.o1===2){scr=1;g.issueCmd({c:'am',ids:g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&e.mk!=='ranen'&&e.mg!=='ranen'&&e.type!=='medic'&&e.type!=='apc').map(e=>e.id),x:TG[0]+120,z:TG[1]});}}
  o.k1=k/30;o.o=Object.assign({},m.o);
  // ranění nastoupí do transportéru a ten je odveze na základnu (posádka se počítá v oblasti s vozem)
  const apc=g.ents.find(e=>!e.dead&&e.team===0&&e.type==='apc'),ran=T.key('ranen');o.ran=ran.map(e=>e.team);
  g.issueCmd({c:'ld',ids:ran.map(e=>e.id),tid:apc.id});
  for(k=0;k<30*60&&apc.cargo.length<ran.length&&g.state==='play';k+=30){T.run(30);if(k%(30*10)===0&&apc.cargo.length<ran.length){g.issueCmd({c:'mv',ids:[apc.id],x:apc.x,z:apc.z});g.issueCmd({c:'ld',ids:T.key('ranen').map(e=>e.id),tid:apc.id});}}
  o.cargo=apc.cargo.map(c=>c.mk||'');o.kLd=k/30;
  g.issueCmd({c:'mv',ids:[apc.id],x:HQ[0]+60,z:HQ[1]+40});
  for(k=0;k<30*200&&m.o.o3!==2&&g.state==='play';k+=30){T.run(30);if(k%(30*20)===0)g.issueCmd({c:'mv',ids:[apc.id],x:HQ[0]+60,z:HQ[1]+40});}
  o.o3=m.o.o3;o.state=g.state;o.inWorld=T.key('ranen').length;o.cargo2=apc.dead?-1:apc.cargo.length;o.mt=document.getElementById('mt').textContent;return o;}"""

LIBUS = """()=>{const g=window.__game,T=window.__T,m=g.mis,v=T.key('velitel')[0];g.paused=true;
  return {lock:Object.keys(m.lock).sort(),base:m.base,row:document.getElementById('buildRow').style.display,hero:!!v,
    bd:g.execCmd(0,{c:'bd',t:'factory',x:v.x+60,z:v.z}),own:g.ents.filter(e=>!e.dead&&e.team===0).length,
    foeB:g.ents.filter(e=>!e.dead&&e.team===1&&e.b).map(e=>e.type+':'+e.mk).sort(),neut:T.key('lib').length};}"""


def new_features(ctx, ok, r):
    """r = výsledek misCheck(BAD_NEW) z úvodní stránky pg0 (stejné volání jako dřív, jen bez zvláštního načtení stránky)."""
    print('misCheck (nové prvky):', len(r), r)
    ok = check('misCheck: chyby v nových prvcích odhaleny (hero, hq, tod, pat, stealth, keep, charge, tgt, base, wait at; %d chyb)' % len(r), len(r) >= 12, ok)

    # Noc v rokli: velitel sám, noc, hlídky, poplach, uložení stavu poplachu
    pg = open_mission(ctx, 'rokle', q='high')
    pg.evaluate(LIB)
    pg.evaluate("()=>{window.__game.paused=true}")
    mis_shot(pg, 'rokle')
    r = pg.evaluate(ROKLE)
    print('rokle:', r)
    ok = check('rokle: jen velitel (klíč velitel), bez základny, noc (tod %.2f)' % (r['tod'] or 0), r['hero'] and r['team0'] == ['hero'] and r['base'] is False and r['tod'] >= .75, ok)
    ok = check('rokle: hlídka p1 chodí po trase (move, bez poplachu) %s %s' % (r['moved'], r['ord']), min(r['moved']) > 40 and all(o in ('move:pat',) for o in r['ord']) and r['al0'] == 0 and r['s10'] == 1, ok)
    ok = check('rokle: hlídka p1 prošla aspoň 2 různé body trasy (e.pt: %s)' % r['nPts'], len(r['nPts']) == 2 and min(r['nPts']) >= 2, ok)
    ok = check('rokle: spatření → poplach, vedlejší úkol selhal, hláška, posily jdou na velitele', r['al'] == 1 and r['s1'] == 3 and 'alarm' in r['log']
               and len(r['posily']) == 4 and all(o == 'amove' for o in r['posily']) and all(o == 'amove' for o in r['patAm']), ok)
    r = pg.evaluate(smoke.skjs(ROKLE_LD))
    print('rokle po načtení:', r)
    ok = check('rokle: poplach se uloží a obnoví (al, s1)', r['mis'] and r['al'] == 1 and r['s1'] == 3 and r['al2'] == 1 and r['state'] == 'play', ok)
    pg.close()

    # Ztracená hlídka: malá základna na místě mise, léčení, záchrana transportérem
    pg = open_mission(ctx, 'hlidka', q='high')
    pg.evaluate(LIB)
    pg.evaluate("()=>{window.__game.paused=true}")
    mis_shot(pg, 'hlidka')
    r = pg.evaluate(HLIDKA.replace('SCR&&', 'true&&' if smoke.B2 else 'false&&'))
    print('hlídka:', r)
    ok = check('hlidka: malá základna (velitelství + kasárna) na místě mise, bez nepřítele, stavební lišta', r['own'] == ['barracks', 'hq'] and 0 <= r['hqD'] < 120 and r['base'] is True and r['foe'] == 0 and r['row'] != 'none', ok)
    ok = check('hlidka: hlídka naverbována, zdravotník vyléčil raněné (o2)', len(r['ran']) >= 2 and all(t == 0 for t in r['ran']) and r['o'].get('o1') == 2 and r['o'].get('o2') == 2, ok)
    ok = check('hlidka: ranění v transportéru (%s), vůz na základně = záchrana splněna, výhra' % r['cargo'], r['cargo'] == ['ranen'] * len(r['ran']) and r['inWorld'] == 0 and r['o3'] == 2
               and r['state'] == 'over' and r['mt'] == 'Vítězství!', ok)
    pg.close()

    # Spojení na Libuši: omezený start, zamčená výroba
    pg = open_mission(ctx, 'libus', q='high')
    pg.evaluate(LIB)
    pg.evaluate("()=>{window.__game.paused=true}")
    mis_shot(pg, 'libus')
    r = pg.evaluate(LIBUS)
    print('libuš:', r)
    ok = check('libus: start bez základny, továrna a vozidla zamčené, stavba odmítnuta', r['base'] is False and r['row'] == 'none' and r['bd'] is False
               and all(t in r['lock'] for t in ('factory', 'tank', 'apc', 'radar')) and 'barracks' not in r['lock'] and 'soldier' not in r['lock'], ok)
    ok = check('libus: nepřátelská předsunutá základna a spojenci k náboru', len(r['foeB']) == 3 and all(x.endswith(':predsun') for x in r['foeB']) and r['neut'] == 6, ok)
    pg.close()

    # Dějství II – Benzín: snímky startu (panel úkolů) a klíčové jednotky na místě
    for mid, key, n in (('doly', 'dul', 3), ('komorany', 'areal', 4), ('konvoj', 'konvoj', 3),
                        ('posadka', 'pos', 6), ('zasobovani', 'stab', 4), ('bitva', 'pvo', 5)):   # + Dějství III
        if mid not in META:
            ok = check('mise %s v MISD' % mid, False, ok)
            continue
        pg = open_mission(ctx, mid, q='low')   # jen start mise a panel úkolů, kvalita na kontroly nemá vliv (nižší kvalita = rychlejší načtení i snímek)
        pg.evaluate(LIB)
        pg.evaluate("()=>{window.__game.paused=true}")
        mis_shot(pg, mid)
        r = pg.evaluate("(k)=>{const g=window.__game;return {key:window.__T.key(k).length,hero:window.__T.key('velitel').length,panel:document.getElementById('obj').textContent}}", key)
        print('%s:' % mid, r)
        ok = check('%s: start (%d× %s, velitel, panel úkolů)' % (mid, n, key), r['key'] == n and r['hero'] == 1 and len(r['panel']) > 10, ok)
        pg.close()
    return ok


A4 = ['d_pruzkum', 'd_krc', 'd_pankrac', 'd_nusle', 'd_vysehrad']   # Dějství IV – Podzemí (jen beta2: beta2/mise-4.js)
A4N = ['d_pruzkum:Průzkum trasy D', 'd_krc:Výpad na Nové Dvory a Krč', 'd_pankrac:Úder z tunelu pod Pankrácí', 'd_nusle:Boj o Nuselský most', 'd_vysehrad:Vyšehrad']
A5 = ['s_vysilac', 's_vitkov', 's_muzeum', 's_orloj', 's_karluv', 's_hrad']   # Dějství V – Srdce Prahy (jen beta2: mise-5.js, volné pořadí)
A5N = ['s_vysilac:Žižkovský vysílač', 's_vitkov:Vítkov', 's_muzeum:Národní muzeum a Václavské náměstí', 's_orloj:Staroměstské náměstí – Orloj', 's_karluv:Karlův most', 's_hrad:Pražský hrad']
B2 = smoke.B2


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})

        pg0 = new_page(ctx)
        pg0.goto(BASE + TEST.replace(os.sep, '/'))
        wait_js(pg0, "window.__game&&window.__game.MISD", 180)
        for m in pg0.evaluate("()=>window.__game.MISD.map(m=>({id:m.id,win:m.win,nen:m.nen,hw:m.hw,solve:!!(m.solve&&m.solve.length)}))"):
            META[m['id']] = m
        # mise ze souborů mise-*.js (window.PP_MIS): všechny prošly misCheck, pořadí dějství v menu jako dřív
        r = pg0.evaluate("""()=>{const g=window.__game,P=window.PP_MIS||[];
          const fake=P.concat([{act:2,n:'Test II',ids:['x1','x2','vysadek','c0','nic'],mis:[{id:'x1',n:'X',obj:[{id:'o1',t:'survive',T:5}]},{id:'x2',n:'Zlá',obj:[]},{id:'x1',n:'Dup',obj:[{id:'o1',t:'survive',T:5}]}]},
            {act:3,n:'Prázdné',ids:[],mis:[]},'nesmysl',{act:'x',ids:5}]);
          const B=g.misBuild(fake);
          return {packs:P.map(p=>[p.act,p.mis.length,p.ids.length]),ids:[].concat(...P.map(p=>p.mis.map(m=>m.id))),misd:g.MISD.map(m=>m.id),
            chk:g.MISD.map(m=>[m.id,g.misCheck(m)]).filter(e=>e[1].length),acts:g.CAMP2ACTS.map(A=>[A.n,A.ids.slice()]),err:!!window.PP_MISERR,
            b:{mis:B.mis.map(m=>m.id+':'+m.n),acts:B.acts.map(A=>[A.n,A.ids.slice()]),err:B.err}};}""")
        print('PP_MIS:', r)
        ok = check('PP_MIS: dějství I–III načtená + pseudo-dějství 9 s výcvikem (I = 5 misí, II = 3 mise, III = 3 mise), všechny mise v MISD, žádná chyba načtení',
                   r['packs'] == [[9, 1, 0], [1, 5, 11], [2, 3, 3], [3, 3, 3]] + ([[4, 5, 5], [5, 6, 6]] if B2 else []) and r['ids'][0] == 'vycvik' and r['ids'][1:] + ['vycvik'] == r['misd'] and not r['err'], ok)
        ok = check('PP_MIS: všechny mise prošly misCheck', not r['chk'], ok)
        ok = check('PP_MIS: menu kampaně má Dějství I (pořadí jako dřív), Dějství II – Benzín a Dějství III – Bitva o Prahu',
                   r['acts'] == [['Dějství I – Jižní fronta', ['vysadek', 'rokle', 'c0', 'hlidka', 'vodarna', 'c1', 'libus', 'c2', 'c3', 'c4', 'c5']],
                                 ['Dějství II – Benzín', ['doly', 'komorany', 'konvoj']],
                                 ['Dějství III – Bitva o Prahu', ['posadka', 'zasobovani', 'bitva']]] + ([['Dějství IV – Podzemí', A4], ['Dějství V – Srdce Prahy', A5]] if B2 else []), ok)
        ok = check('misBuild: neplatná mise, duplicitní id a neznámé položky vynechá, prázdné dějství skryje, chyby spočítá',
                   r['b']['mis'] == ['vysadek:Výsadek u Chuchle', 'rokle:Noc v rokli', 'hlidka:Ztracená hlídka', 'vodarna:Vodárna', 'libus:Spojení na Libuši',
                                       'doly:Písnické doly', 'komorany:Komořanský průmysl', 'konvoj:Konvoj přes Cholupice', 'x1:X',
                                       'posadka:Ztracená posádka', 'zasobovani:Přerušené zásobování', 'bitva:Bitva o Prahu'] + (A4N + A5N if B2 else []) + ['vycvik:Výcvik']
                   and r['b']['acts'] == r['acts'][:2] + [['Test II', ['x1']]] + r['acts'][2:] and r['b']['err'] >= 6, ok)
        bad_new = pg0.evaluate(BAD_NEW)   # čistá kontrola dat misí, stránka pg0 se pak znovu použije (bez dalšího načtení)
        if NEW_ONLY or ONLY_SOLVE:
            pg0.close()
        # chybějící soubor s misemi: hra naběhne bez dějství, postup kampaně se nepřepíše
        pgm = new_page(ctx)
        pgm.route('**/mise-1.js', lambda rt: rt.abort())
        pgm.goto(BASE + TEST.replace(os.sep, '/'))
        wait_js(pgm, "window.__game&&window.__game.MISD", 180)
        r = pgm.evaluate("()=>{const g=window.__game;const c2=g.c2SaveTry();return {n:g.MISD.length,acts:g.CAMP2ACTS.length,err:!!window.PP_MISERR,state:g.state,c2:c2};}")
        print('bez mise-1.js:', r)
        ok = check('bez mise-1.js: hra běží, mise dějství I chybí (zbylá dějství zůstanou), chyba zapsaná, postup se neukládá',
                   r['n'] == (18 if B2 else 7) and r['acts'] == (4 if B2 else 2) and r['err'] and r['c2'] is None, ok)
        pgm.close()
        print('mise v MISD:', list(META))
        ok = check('každá mise v MISD má solve', all(m['solve'] for m in META.values()), ok)

        if NEW_ONLY:
            ok = new_features(ctx, ok, bad_new)
        elif not ONLY_SOLVE:
            # 1–3: formát, nábor, zámky (rychlá bitva, výsek klasik)
            pg = pg0   # úvodní stránka (čerstvě načtená, jen s čistými kontrolami dat) se znovu použije, ušetří jedno načtení
            wait_js(pg, "document.getElementById('go').disabled===false", 180)
            # obě DOM kliknutí v jednom volání (při načítání hry každé volání čeká na pomalý snímek), místo pevných 1,5 s čekání na stav play
            pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
            wait_js(pg, "window.__game.state==='play'", 120)
            pg.evaluate("()=>{window.__game.paused=true}")
            ok = check('rychlá bitva: žádná mise ze stavebnice (MSTATE null)', pg.evaluate("()=>window.__game.mis===null"), ok)
            pg.evaluate(LIB)
            r = pg.evaluate(FORMAT)
            print('formát:', {k: r[k] for k in r if k not in ('log1',)})
            ok = check('testovací mise: cesty mezi body existují', r['paths'] == [True, True], ok)
            ok = check('misLoad: start bez základen (jen 3 vojáci), 2 neutrální, o1 aktivní, s1 skrytý',
                       r['load'] is True and sorted(r['team0']) == ['soldier'] * 3 and r['neut'] == 2 and r['o0'] == {'o1': 1, 's1': 0}, ok)
            ok = check('neutrální: povel útoku na ně = přesun (%s)' % r['atNeut'], r['atNeut'][0] == 'move' and r['atNeut'][1] != 3, ok)
            ok = check('neutrální: nepřítel na ně nestřílí, zásah je nezraní', r['enTarget'] != 3 and r['neutHp'][0] == r['neutHp'][1], ok)
            ok = check('nábor po přiblížení (≤ 25 m): tým 0 + hláška r_g1', r['recBefore'] == 0 and r['rec'] == 1 and r['recTeams'] == [0, 0] and 'r_g1' in r['log1'], ok)
            ok = check('reach splněn → rádio r1, vedlejší úkol zpřístupněn, výhra', r['o'] == {'o1': 2, 's1': 1} and r['f'] == {'t1': 1} and r['log'][-1] == 'r1'
                       and r['state'] == 'over' and r['mt'] == 'Vítězství!' and 'Mise splněna' in r['ms'] and 'Testovací mise' in r['ms'], ok)
            # zamčené typy
            pg.evaluate("()=>{const g=window.__game;g.paused=false;}")
            r = pg.evaluate(LOCK)
            print('zámky:', r)
            ok = check('zámky: start.lock', r['lock'] == ['barracks', 'refinery'] and r['sp'] is not None, ok)
            try:   # updateUI (po 0,2 s reálného času) překreslí tlačítka; softwarové WebGL může mít snímek i několik sekund
                wait_js(pg, "document.querySelector('#buildRow [data-type=barracks]').classList.contains('mlock')", 60)
            except TimeoutError:
                pass
            bt = pg.evaluate("()=>{const b=document.querySelector('#buildRow [data-type=barracks]');return [(typeof ptipHTML==='function'?ptipHTML('barracks'):'')+b.title,b.classList.contains('mlock'),b.disabled]}")
            print('tlačítko kasáren:', bt)
            ok = check('zámky: tlačítko „Zatím nedostupné“, šedé', 'Zatím nedostupné' in bt[0] and bt[1] and bt[2], ok)
            sp = r['sp']
            r = pg.evaluate("""(sp)=>{const g=window.__game;g.paused=true;const t0=g.mis.t;
              const a=g.execCmd(0,{c:'bd',t:'barracks',x:sp[0],z:sp[1]}),b2=g.execCmd(0,{c:'bd',t:'refinery',x:sp[0],z:sp[1]+60});
              window.__T.run(120);const c=g.execCmd(0,{c:'bd',t:'barracks',x:sp[0],z:sp[1]});
              return {t0:t0,locked:a,ref:b2,after:c,lock:Object.keys(g.mis.lock)};}""", sp)
            print('zámky:', r)
            ok = check('zámky: execCmd odmítne zamčený typ, unlock ho povolí, ostatní zůstává zamčené', r['locked'] is False and r['ref'] is False and r['after'] is True and r['lock'] == ['refinery'], ok)
            # v misi pád nepřátelského velitelství hru neukončí (konec řeší úkoly)
            r = pg.evaluate("()=>{const g=window.__game;const hq=g.ents.find(e=>!e.dead&&e.team===1&&e.type==='hq');g.damage(hq,1e7,null);g.step(1/30,5);return [!!hq,g.state];}")
            ok = check('mise: pád nepřátelského velitelství hru neukončí (%s)' % r, r == [True, 'play'], ok)
            # validátor dat misí
            r = pg.evaluate("""()=>{const g=window.__game;const all=g.MISD.map(d=>[d.id,g.misCheck(d)]);
              const bad={id:'zla',start:{units:[['soldier',0,0,0,'a'],['xyz',0,0,0]]},rec:[{id:'g1',k:'nic',units:[['soldier',0,0]]}],radio:{r:'x'},
                obj:[{id:'o1',t:'reach',who:'b',x:0,z:0},{id:'o1',t:'letat'}],
                trig:[{id:'t1',when:{t:'objDone',id:'o9'},do:[{a:'obj',id:'o7'},{a:'radio',k:'chybi'},{a:'recruit',ids:['g5']},{a:'unlock',types:['raketa']},{a:'tanec'}]},{id:'t2',when:{t:'unitDead',id:'q'},do:[]}],
                solve:[['amove','zz',0,0],['wait','obj','o8']]};
              return {all:all,bad:g.misCheck(bad)};}""")
            print('misCheck:', r['all'], len(r['bad']), r['bad'])
            ok = check('misCheck: všechny mise v MISD bez chyb', all(not e for _, e in r['all']), ok)
            ok = check('misCheck: chybná mise odhalena (%d chyb)' % len(r['bad']), len(r['bad']) >= 12, ok)
            # nová rychlá bitva: mise zmizí
            pg.evaluate("()=>{document.getElementById('go').click();window.__game.paused=true;}")
            pg.evaluate("()=>{document.getElementById('mis').value='1';document.getElementById('go').click();}")
            wait_js(pg, "window.__game.state==='play'", 120)   # start bitvy může pod zátěží proběhnout až v dalším snímku; lištu kreslí missionTick jen ve stavu play
            r = pg.evaluate("()=>{const g=window.__game;g.paused=true;g.step(1/30,5);const o=document.getElementById('obj');return [g.mission,o.style.display,o.className,o.textContent];}")
            print('mise 1 (stará):', r)
            ok = check('lišta úkolů staré mise 1 je vidět (display block, bez třídy mis)', r[0] == 1 and r[1] == 'block' and 'mis' not in r[2] and 'Obrana' in r[3], ok)
            pg.evaluate("()=>{document.getElementById('mis').value='0';document.getElementById('go').click();window.__game.paused=true;}")
            ok = check('Začít bitvu po misi: bez mise, panel úkolů skrytý', pg.evaluate("()=>window.__game.mis===null&&window.__game.ents.filter(e=>e.team===3).length===0"), ok)
            pg.close()

            # 4: uložení uprostřed ukázkové mise
            pg = open_mission(ctx, 'vysadek', q='high')
            pg.evaluate(LIB)
            r = pg.evaluate("""()=>{const g=window.__game,B=g.BASEP[0],v=g.ents.find(e=>e.mk==='velitel');
              return {dist:Math.hypot(B[0]-v.x,B[1]-v.z),expBase:g.expAt(0,B[0],B[1]),expHero:g.expAt(0,v.x,v.z),
                row:document.getElementById('buildRow').style.display,nob:(document.getElementById('nobld')||{}).textContent||'',nobD:(document.getElementById('nobld')||{style:{}}).style.display};}""")
            print('start mise:', r)
            ok = check('start mise: původní základna neprozkoumaná, okolí velitele ano', (r['dist'] < 400 or r['expBase'] == 0) and r['expHero'] == 1, ok)
            ok = check('mise bez základny: stavební lišta skrytá, „Stavba zatím nedostupná“', r['row'] == 'none' and 'Stavba zatím nedostupná' in r['nob'] and r['nobD'] == '', ok)
            r = pg.evaluate("""()=>{const g=window.__game,d=g.MISD.find(m=>m.id==='vysadek'),bot=window.__misBot(d);g.paused=true;let k=0;
              for(;k<30*240&&g.state==='play'&&g.mis.o.o2!==1;k++){bot.tick();g.step(1/30,1);}
              for(let j=0;j<60;j++){bot.tick();g.step(1/30,1);}   // kousek dál: jednotky na cestě
              const hv=g.ents.find(e=>!e.dead&&e.mk==='velitel');if(hv){g.cam.x=hv.x;g.cam.z=hv.z+20;g.cam.dist=260;}   // snímek: kamera u velitele
              const m=g.mis;return {k:k,o:Object.assign({},m.o),f:Object.assign({},m.f),rec:Object.assign({},m.rec),t:m.t,log:g.radioLog.slice(),
                neut:g.ents.filter(e=>!e.dead&&e.team===3).map(e=>e.mg+':'+(e.mk||'')).sort(),keys:g.ents.filter(e=>!e.dead&&e.mk).map(e=>e.mk+':'+e.team).sort(),
                team0:g.ents.filter(e=>!e.dead&&e.team===0).length,saved:g.saveGame('pp_save')};}""")
            print('před uložením:', r)
            pg.wait_for_timeout(700)
            pg.screenshot(path=os.path.join(OUT, 'mis_vysadek.png'))
            ok = check('ukázková mise: o1 splněn, o2 aktivní, g1 naverbována, rádio start/g1/o1', r['o'].get('o1') == 2 and r['o'].get('o2') == 1 and r['rec'].get('g1') == 1
                       and all(k in r['log'] for k in ('start', 'g1', 'o1')) and r['saved'] is True, ok)
            panel = pg.evaluate("()=>{const o=document.getElementById('obj');return [o.className,o.style.display,o.textContent]}")
            print('panel úkolů:', panel)
            ok = check('panel úkolů #obj: název mise, splněný a aktivní úkol', 'mis' in panel[0] and panel[1] == 'block' and 'Výsadek u Chuchle' in panel[2] and 'stájí' in panel[2], ok)
            raw = pg.evaluate(smoke.skjs("()=>JSON.parse(localStorage.getItem('pp_save'))"))
            ok = check('save: pole mis (id, o, f, rec, nu) a žádný tým 3 v e/eb', raw.get('mis', {}).get('id') == 'vysadek' and len(raw['mis'].get('nu', [])) == len(r['neut'])
                       and all(s['m'] != 3 for s in raw['e'] + raw.get('eb', [])), ok)
            r2 = pg.evaluate("""()=>{const g=window.__game;g.paused=false;document.getElementById('ld').click();g.paused=true;
              const m=g.mis;const o={state:g.state,mis:!!m,o:m?Object.assign({},m.o):null,f:m?Object.assign({},m.f):null,rec:m?Object.assign({},m.rec):null,t:m?m.t:null,log0:g.radioLog.slice(),
                neut:g.ents.filter(e=>!e.dead&&e.team===3).map(e=>e.mg+':'+(e.mk||'')).sort(),keys:g.ents.filter(e=>!e.dead&&e.mk).map(e=>e.mk+':'+e.team).sort(),team0:g.ents.filter(e=>!e.dead&&e.team===0).length};
              window.__T.run(150);o.log=g.radioLog.slice();o.f2=Object.keys(g.mis.f).sort();return o;}""")
            print('po načtení:', r2)
            ok = check('load: stav úkolů, spouštěčů a náboru obnoven', r2['mis'] and r2['o'] == r['o'] and r2['f'] == r['f'] and r2['rec'] == r['rec'] and abs(r2['t'] - r['t']) < 1e-6, ok)
            ok = check('load: neutrální jednotky a klíče jednotek obnoveny', r2['neut'] == r['neut'] and r2['keys'] == r['keys'] and r2['team0'] == r['team0'], ok)
            ok = check('load: hlášky spuštěných spouštěčů se neopakují', not any(k in r2['log'] for k in ('start', 'g1', 'o1')), ok)
            pg.close()
            # ostrá verze načte save z mise (bez pole mis a bez neutrálních jednotek). Ostrá se spustí rovnou ve výseku mise:
            # loadGame (obě verze) kontroluje počet sektorů dřív než výsek, save z výseku s menším počtem sektorů by z jiného výseku odmítla.
            p4 = new_page(ctx)
            p4.on('pageerror', lambda e: errs.append('ostrá verze: ' + str(e)))
            bp = {'win': smoke.page_win(mis_win('vysadek')), 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
            if smoke.newmap():
                bp['mis2'] = 'vysadek'   # beta2: výsek mise počítá hra (převod + posun, aby obsáhl body mise), save ho přepíše vlastní misí
            p4.goto(BASE + smoke.SAVE_PAGE + '#boot=' + quote(json.dumps(bp)))
            wait_js(p4, "document.getElementById('go').disabled===false", 180)
            p4.evaluate("()=>document.getElementById('ld').click()")   # DOM klik bez čekání na snímek
            wait_js(p4, "window.__game&&window.__game.state==='play'", 120)
            p4.evaluate("()=>{window.__game.step(1/30,90)}")
            n = p4.evaluate("window.__game.ents.filter(e=>!e.dead).length")
            ok = check('ostrá verze načte save z mise (entit %d)' % n, n >= 5, ok)
            p4.evaluate(smoke.skjs("localStorage.removeItem('pp_save');localStorage.removeItem('pp_auto')"))
            p4.close()

            # 5: determinismus dvou kadencí (virtuální hodiny, bot uvnitř ticku): ukázková mise a mise s hlídkami (Noc v rokli)
            END = 30 * 200
            CHK = [30, 300, 900, 1800, 3000, 4500, END]
            for mid, need, need_txt in (('vysadek', 'g1', 'náboru g1'), ('rokle', 'start', 'první hlášce')):
                res = {}
                for name, fps, q in (('A', 60, 'high'), ('B', 30, 'low')):
                    t0 = _time.time()
                    c2 = b.new_context(viewport={'width': 480, 'height': 300}, device_scale_factor=1)
                    pg = open_mission(c2, mid, clock=True, q=q)
                    pg.evaluate("""([chk,end,id])=>{const g=window.__game;window.__noRender();window.__D={cp:{},check:chk,end:end,fin:0,bot:window.__misBot(g.MISD.find(m=>m.id===id))};window.__misHook(window.__D);}""", [CHK, END, mid])
                    tk0 = pg.evaluate("()=>window.__game.tickNo")
                    while not pg.evaluate("([dt])=>{for(let i=0;i<600&&!window.__D.fin;i++)window.__pump(dt);return window.__D.fin}", [1000 / fps]):
                        pass
                    res[name] = pg.evaluate("""()=>{const g=window.__game,m=g.mis;return {cp:window.__D.cp,log:g.radioLog.slice(),o:m?Object.assign({},m.o):null,
                      pat:m&&m.d.pat?g.ents.filter(e=>!e.dead&&e.team===1&&e.order&&e.order.pat).length:0};}""")
                    print('  %s běh %s (%d fps, %s): start tick %d, %.0f s reálně, konec %s, úkoly %s, hlídek na trase %d' % (mid, name, fps, q, tk0, _time.time() - t0, res[name]['cp'].get('end'), res[name]['o'], res[name]['pat']))
                    c2.close()
                same = res['A']['cp'] == res['B']['cp']
                for k in sorted(set(res['A']['cp']) | set(res['B']['cp']), key=str):
                    print('  tick %s: A %s  B %s' % (k, res['A']['cp'].get(k), res['B']['cp'].get(k)))
                ok = check('determinismus mise %s: 60 fps high = 30 fps low (stateHash v %d kontrolních bodech)' % (mid, len(CHK)), same and len(res['A']['cp']) >= 3, ok)
                ok = check('determinismus mise %s: běh došel aspoň k %s' % (mid, need_txt), need in res['A']['log'], ok)
                if mid == 'rokle':
                    ok = check('determinismus mise rokle: hlídky chodí po trase (%d)' % res['A']['pat'], res['A']['pat'] >= 4, ok)

            # 7: nové prvky stavebnice (hlídky a poplach, nálož, velitel sám, noc, malá základna, záchrana transportérem, zámky) + snímky startu misí
            ok = new_features(ctx, ok, bad_new)

        # 6: dohratelnost (bot podle solve)
        mids = list(META)
        for mid in ([] if NEW_ONLY else ONLY_MIS if ONLY_MIS else (mids if ALL else [m for m in ('vysadek', 'vycvik') if m in mids])):
            t0 = _time.time()
            pg = open_mission(ctx, mid)
            r = solve_run(pg, mid, 25 * 60)
            print('dohratelnost %s: %s (%.0f s reálně)' % (mid, r, _time.time() - t0))
            ok = check('mise %s: bot ji dohraje (vítězství za %.0f s herního času)' % (mid, r['t']), r['state'] == 'over' and r['mt'] == 'Vítězství!'
                       and all(v == 2 for v in r['main']), ok)
            if mid == 'libus':
                ok = check('mise libus: po spojení naše základna s továrnou, továrna odemčená (%s, zámky %s)' % (r['own'], r['lock']),
                           'hq' in r['own'] and 'factory' in r['own'] and 'factory' not in r['lock'] and 'tank' not in r['lock'] and 'radar' in r['lock'], ok)
            pg.close()
        b.close()
    ok = check('žádné chyby v konzoli', not errs, ok)
    for e in errs[:20]:
        print(e)
    print('MISE:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
