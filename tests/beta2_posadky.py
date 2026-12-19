"""Beta2: obsazení budov pěchotou a výškový bonus z terénu (beta2/js/38-budovy-vyska.js). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_posadky.py [--only posadky|vyska|det|ai|legacy]

Kontroly:
  a) kapacita z RÚIAN (podlaží × zastavěná plocha / 250 m², 2–20), garáže a kůlny neobsaditelné, dominanty (Týn, věže Karlova mostu) obsaditelné;
     tři příklady budov (plocha, podlaží, kapacita);
  b) povel 'gb' přes issueCmd (cesta multiplayeru, mpOkCmd ho propustí): pěšáci dojdou ke vchodu a zmizí v budově, počítají se do populace;
  c) posádka z vysoké budovy střílí dál než pěšák na zemi (výška okapu), kryt sníží poškození, zásah budovy zraní posádku;
  d) vyklizení (povel 'gx'), vyběhnutí pod 25 % HP budovy, zřícení zabije polovinu posádky;
  e) uložení a načtení posádek, stateHash závisí na posádce, dva běhy se stejným semínkem a posádkami = stejný otisk po 60 s;
  f) AI obsadí budovu ve své zóně dominanty a cizí posádku u své zóny vyhání útokem na budovu;
  g) výškový bonus: pěšák na Vítkově vidí a střílí dál než dole (převýšení z DMR 5G), do kopce kratší dostřel; panel jednotky ukazuje výšku;
  h) čas simulace (ms/tick) s posádkami a bez nich, čas předpočtu;
  i) stará mapa (#legacy): posádky ani výškový bonus nejsou;
  j) snímky tests/out/beta2_posadky/*.jpg.
"""
import os, sys, json, time
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'beta2_posadky')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'beta2', 'data')
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
W, HH = 1280, 800
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)
STMESTO = [1192, -10992, 2000]
VITKOV = [3000, -10700, 2000]


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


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
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.goto(url)
    return ctx, pg


def skirmish(b, win, ws, legacy=False):
    """Rychlá bitva ve výseku win (svět W2), zastavená na ticku 0."""
    q = '?legacy' if legacy else ''
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    if win:
        bt.update({'win': win, 'ws': ws})
    else:
        bt['ws'] = ws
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


# pomocné funkce ve stránce (globální rozsah hry: BINFO, GARB, garPrep, findFree…)
HELP = """()=>{
window.__pick=function(minH,maxH,notIn){   // obsaditelná budova (ne dominanta) s okapem minH–maxH, s vchody, nejvyšší
  const g=window.__game;let best=null;
  for(const b of BINFO){if(b.dead||b.zlm!==undefined||b.gq||(notIn&&notIn.indexOf(b.bi)>=0))continue;garPrep(b);if(b.gc<6||b.h<minH||b.h>maxH)continue;
    if(Math.abs(b.x)>1500||Math.abs(b.z)>1500)continue;if(!best||b.h>best.h)best=b;}
  return best;};
window.__garIn=function(b,team,type,n){   // n pěšáků týmu u vchodu, povel gb přes issueCmd, simulace do obsazení
  const g=window.__game,P=garExits(b),ids=[];EXPS[team][fogIdx(b.x,b.z)]=1;   // lidský tým smí obsadit jen prozkoumanou budovu
  for(let k=0;k<n;k++){const p=P[k%P.length],q=findFree(p[0],p[1],1,40);const e=g.spawn(type||'soldier',team,q[0],q[1]);ids.push(e.id);}
  if(team===g.ME)g.issueCmd({c:'gb',ids:ids,tb:b.bi});else g.execCmd(team,{c:'gb',ids:ids,tb:b.bi});
  g.flushCmds();let t=0;while(t<1800&&(!b.gq||b.gq.length<n)){g.step(1/30,15);t+=15;}
  return {n:b.gq?b.gq.length:0,s:t/30,left:g.ents.filter(e=>ids.indexOf(e.id)>=0&&!e.dead).length};};
return 1;}"""


def posadky(b):
    print('a) kapacita z RÚIAN (výsek Staré Město)')
    ctx, pg = skirmish(b, STMESTO, 'stmesto')
    pg.evaluate(HELP)
    pg.evaluate("()=>{window.__game.HUMAN[1]=true}")   # bez AI soupeře (testy simulace řídí samy)
    r = pg.evaluate("""()=>{const R=MAP2.B.rec,o={on:window.__gar.on,vys:window.__gar.V.on,ms:window.__gar.ms(),n:BINFO.length,el:0,ex:[],dom:[],gar:[],bad:0,hosp:0};
      for(const b of BINFO){garPrep(b);if(b.gc>0)o.el++;if(b.ghosp)o.hosp++;
        if(b.gc>0&&b.zlm===undefined){const want=Math.max(2,Math.min(20,Math.ceil(b.gfl*b.gpl/250)));if(want!==b.gc)o.bad++;}
        if(b.gc>0&&(b.gc<2||b.gc>20))o.bad++;}
      const row=b=>({bi:b.bi,name:b.def.name,area:Math.round(b.gpl),pod:R.podlazi[b.ru],fl:b.gfl,h:+b.h.toFixed(1),cap:b.gc,kryt:b.gk,mat:b.gmat,dom:b.zlm!==undefined});
      const el=BINFO.filter(b=>b.gc>0&&b.zlm===undefined);
      const big=el.slice().sort((a,c)=>c.gfl*c.gpl-a.gfl*a.gpl||a.bi-c.bi)[0];
      const mid=el.filter(b=>b.gc>=5&&b.gc<=10).sort((a,c)=>a.bi-c.bi)[0];
      const sm=el.filter(b=>b.gc===2).sort((a,c)=>a.bi-c.bi)[0];
      o.ex=[big,mid,sm].filter(Boolean).map(row);
      o.dom=BINFO.filter(b=>b.zlm!==undefined).slice(0,400).map(row).filter((q,i,a)=>a.findIndex(z=>z.name===q.name)===i).slice(0,6);
      o.gar=BINFO.filter(b=>b.typ===3||R.vyuziti[b.ru]===18).slice(0,3).map(row);
      o.ngar=BINFO.filter(b=>(b.typ===3||R.vyuziti[b.ru]===18)&&b.zlm===undefined&&b.gc>0).length;
      return o;}""")
    print('  budov %d, obsaditelných %d, nemocnic %d, předpočet %s ms' % (r['n'], r['el'], r['hosp'], {k: round(v, 1) for k, v in r['ms'].items()}))
    for q in r['ex']:
        print('  příklad: %(name)s – zastavěná plocha %(area)s m², podlaží %(pod)s (počítá se %(fl)s), okap %(h)s m → kapacita %(cap)s, kryt %(kryt)s (%(mat)s)' % q)
    for q in r['dom']:
        print('  dominanta: %(name)s – %(area)s m², %(fl)s podl., okap %(h)s m → kapacita %(cap)s' % q)
    for q in r['gar']:
        print('  garáž/kůlna: %(name)s – %(area)s m² → kapacita %(cap)s' % q)
    check(r['on'] and r['vys'] and r['el'] > 500 and r['bad'] == 0, 'kapacita = podlaží × plocha / 250 m² v mezích 2–20 u všech %d obsaditelných budov' % r['el'])
    check(len(r['ex']) == 3, 'tři příklady budov (velká, střední, malá)')
    check(r['dom'] and all(q['cap'] >= 4 for q in r['dom'] if q['area'] >= 40), 'budovy dominant od 40 m² obsaditelné (aspoň 4 místa): %s' % ', '.join(sorted(set(q['name'] for q in r['dom'] if q['area'] >= 40))))
    check(r['ngar'] == 0, 'garáže a kůlny neobsaditelné')

    print('b) obsazení povelem přes issueCmd')
    mo = pg.evaluate("()=>[mpOkCmd({c:'gb',ids:[1,2],tb:5}),mpOkCmd({c:'gx',tb:5})]")
    check(mo == [True, True], 'povely gb a gx projdou kontrolou multiplayeru (mpOkCmd)')
    st = pg.evaluate("""()=>{const g=window.__game,b=window.__pick(18,60);window.__B=b;const p0=popOf(0);const r=window.__garIn(b,0,'soldier',3);
      return Object.assign(r,{bi:b.bi,h:b.h,cap:b.gc,gt:b.gt,pop:popOf(0)-p0,inG:GARB.indexOf(b.bi)>=0,hash:g.stateHash()});}""")
    print('  ', st)
    check(st['n'] == 3 and st['left'] == 0 and st['gt'] == 0 and st['inG'], '3 pěšáci obsadili budovu (okap %.0f m, kapacita %d) za %.1f s a zmizeli ze světa' % (st['h'], st['cap'], st['s']))
    check(st['pop'] == 3, 'posádka se dál počítá do populace')
    full = pg.evaluate("()=>{const b=window.__B;return window.__gar.free(b,1)}")
    check(full == 0, 'cizí tým do obsazené budovy nevstoupí')

    print('c) střelba z budovy, kryt')
    sh = pg.evaluate("""()=>{const g=window.__game,b=window.__B,m=b.gq[0];const rg=garRange(m,b,m),R0=m.def.range;
      // nepřítel (drží pozici) ve vzdálenosti mezi dostřelem pěšáka na zemi a dostřelem z budovy (od okraje budovy)
      let tg=null,dd=0;for(let a=0;a<24&&!tg;a++){const an=a/24*Math.PI*2;for(let d=R0+4;d<rg-2&&!tg;d+=2){const x=b.x+Math.cos(an)*(d+m.r+.7),z=b.z+Math.sin(an)*(d+m.r+.7);
        if(!walkable(x,z))continue;const e=g.spawn('soldier',1,x,z);e.hold=true;const k=garRange(m,b,e);if(Math.hypot(e.x-b.x,e.z-b.z)-e.r-m.r>R0+2&&Math.hypot(e.x-b.x,e.z-b.z)-e.r-m.r<k-1){tg=e;dd=Math.hypot(e.x-b.x,e.z-b.z)-e.r-m.r;}else g.damage(e,1e6);}}
      if(!tg)return {fail:1,rg:rg};const h0=tg.hp;g.step(1/30,300);
      return {rg:rg,R0:R0,d:dd,h0:h0,h1:tg.dead?0:tg.hp,dead:tg.dead,grk:b.grk,gk:b.gk};}""")
    print('  ', sh)
    check(not sh.get('fail') and sh['h1'] < sh['h0'] and sh['rg'] > sh['R0'], 'posádka zasáhla cíl ve vzdálenosti %.0f m od budovy (pěšák na zemi %d m, z budovy %.0f m)' % (sh.get('d', 0), sh.get('R0', 0), sh.get('rg', 0)))
    kr = pg.evaluate("""()=>{const g=window.__game,b=window.__B,m=b.gq[0],h0=m.hp,src=g.ents.find(e=>e.team===1&&!e.b&&!e.dead)||{team:1,x:0,z:0,def:DEF.soldier};
      g.damage(m,10,src);const h1=m.hp;const bh0=b.hp,hs=b.gq.map(q=>q.hp);g.damage(b,40,src);const hs2=b.gq.map(q=>q.hp);
      return {d:h0-h1,gk:b.gk,bd:bh0-b.hp,hd:hs.reduce((s,v,i)=>s+v-hs2[i],0)};}""")
    print('  ', kr)
    check(abs(kr['d'] - 10 * kr['gk']) < 1e-6 and kr['gk'] < 1, 'kryt: zásah 10 HP ubere členovi posádky %.1f HP (%s)' % (kr['d'], kr['gk']))
    check(kr['bd'] > 0 and kr['hd'] > 0, 'zásah budovy (%.0f HP) zraní i posádku (%.1f HP)' % (kr['bd'], kr['hd']))

    print('d) vyklizení, vyběhnutí, zřícení')
    vy = pg.evaluate("""()=>{const g=window.__game,b=window.__B,n0=b.gq.length,e0=g.ents.filter(e=>e.team===0&&!e.b).length;
      g.issueCmd({c:'gx',tb:b.bi});g.flushCmds();const e1=g.ents.filter(e=>e.team===0&&!e.b).length;
      const near=g.ents.filter(e=>e.team===0&&!e.b&&Math.hypot(e.x-b.x,e.z-b.z)<b.r+25).length;
      return {n0:n0,out:e1-e0,gq:b.gq,inG:GARB.indexOf(b.bi)>=0,near:near,walk:g.ents.filter(e=>e.team===0&&!e.b&&Math.hypot(e.x-b.x,e.z-b.z)<b.r+25).every(e=>walkable(e.x,e.z))};}""")
    print('  ', vy)
    check(vy['out'] == vy['n0'] and vy['gq'] is None and not vy['inG'] and vy['walk'], 'vyklizení: %d pěšáků vyběhlo na průchozí místa u budovy' % vy['out'])
    lo = pg.evaluate("""()=>{const g=window.__game,b=window.__pick(10,60,[window.__B.bi]);window.__B2=b;const r=window.__garIn(b,0,'soldier',4);
      const src={team:1,x:b.x+50,z:b.z,def:DEF.rocket,r:1,dead:false};const e0=g.ents.filter(e=>e.team===0&&!e.b).length;
      b.hp=b.maxhp*.26;g.damage(b,b.maxhp*.02,src);const e1=g.ents.filter(e=>e.team===0&&!e.b).length;return {r:r,out:e1-e0,gq:b.gq,hp:b.hp/b.maxhp};}""")
    print('  ', lo)
    check(lo['r']['n'] == 4 and lo['out'] == 4 and lo['gq'] is None, 'budova pod 25 %% HP: posádka (4) vyběhla ven')
    co = pg.evaluate("""()=>{const g=window.__game,b=window.__pick(10,60,[window.__B.bi,window.__B2.bi]);const r=window.__garIn(b,0,'soldier',4);
      const src={team:1,x:b.x+50,z:b.z,def:DEF.rocket,r:1,dead:false};const e0=g.ents.filter(e=>e.team===0&&!e.b);
      g.damage(b,1e7,src);const e1=g.ents.filter(e=>e.team===0&&!e.b&&e0.indexOf(e)<0);return {r:r,out:e1.length,dead:b.dead,hp:e1.map(e=>+(e.hp/e.maxhp).toFixed(2)),gq:b.gq};}""")
    print('  ', co)
    check(co['r']['n'] == 4 and co['dead'] and co['out'] == 2 and co['gq'] is None and all(h <= 0.61 for h in co['hp']), 'zřícení budovy: z posádky 4 přežili 2 s poškozením')

    print('e) uložení, otisk')
    sv = pg.evaluate("""()=>{const g=window.__game;g.newGame();g.paused=true;g.HUMAN[1]=true;const b=window.__pick(18,60);window.__garIn(b,0,'soldier',3);
      const b2=window.__pick(10,60,[b.bi]);window.__garIn(b2,1,'rocket',2);b.gq[1].hp-=7;
      const ser=()=>GARB.map(i=>[i,BINFO[i].gt,BINFO[i].gq.map(m=>[m.type,Math.round(m.hp),Math.round(m.maxhp)])]);
      const before=JSON.stringify(ser()),h0=g.stateHash();const m=b.gq[0],hp=m.hp;m.hp=hp-1;const h1=g.stateHash();m.hp=hp;
      const ok1=g.saveGame('pp_save');garOut(b,0,0);const mid=JSON.stringify(ser());const ok2=g.loadGame('pp_save');
      return {ok1,ok2,before,after:JSON.stringify(ser()),mid,hd:h0!==h1};}""")
    print('  před:', sv['before'], '\n  po načtení:', sv['after'])
    check(sv['ok1'] and sv['ok2'] and sv['before'] == sv['after'] and sv['mid'] != sv['before'], 'save/load zachová posádky (budova, tým, typy, HP)')
    check(sv['hd'], 'stateHash závisí na HP člena posádky')
    mi = pg.evaluate("""()=>{const b2=BINFO[GARB.find(i=>BINFO[i].gt===1)],b=BINFO[GARB.find(i=>BINFO[i].gt===0)],P=window.__l2g(b2.x,b2.z);
      const ents0=window.__game.ents.filter(e=>!e.dead&&!e.osm&&(e.team===1||e.team===2)&&Math.hypot(e.x-b2.x,e.z-b2.z)<=30).length;
      return {ents0:ents0,inFoe:misIn(-1,b2.x,b2.z,30),inOwn:misIn(0,b.x,b.z,30),kill:misObj({id:'tk',t:'kill',x:P[0],z:P[1],r:30},0),
        tyFoe:garTy(-1,'rocket'),tyOwn:garTy(0,'soldier'),n2:b2.gq.length,n:b.gq.length};}""")
    print('  mise:', mi)
    check(mi['ents0'] == 0 and mi['inFoe'] == mi['n2'] and mi['kill'] == 1, 'úkol kill v oblasti s obsazenou nepřátelskou budovou není splněný (posádka %d v misIn)' % mi['inFoe'])
    check(mi['inOwn'] >= mi['n'] and mi['tyFoe'] == mi['n2'] and mi['tyOwn'] == mi['n'], 'misIn a kill/have s typem počítají posádky (vlastní %d, nepřátelské %d)' % (mi['inOwn'], mi['tyFoe']))
    # oblastní kontrola jako v misi: nepřátelská posádka v kruhu bez nepřátelských entit se počítá, vlastní posádka se počítá do 'have'
    ar = pg.evaluate("""()=>{const b2=BINFO[GARB.find(i=>BINFO[i].gt===1)],b=BINFO[GARB.find(i=>BINFO[i].gt===0)],g=window.__game,P=window.__l2g(b2.x,b2.z),Q=window.__l2g(b.x,b.z),n2=b2.gq.length,n=b.gq.length;
      const foeEnts=g.ents.filter(e=>!e.dead&&!e.osm&&(e.team===1||e.team===2)&&Math.hypot(e.x-b2.x,e.z-b2.z)<=30).length;
      const own=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&e.type===b.gq[0].type).length;
      const o={foeEnts:foeEnts,inCircle:misIn(-1,b2.x,b2.z,30),kill:misObj({id:'ak',t:'kill',x:P[0],z:P[1],r:30},0),
        reach:misObj({id:'ar',t:'reach',x:Q[0],z:Q[1],r:30,cnt:n},0),
        haveOk:misObj({id:'ah',t:'have',type:b.gq[0].type,cnt:own+n},0),haveMore:misObj({id:'ah2',t:'have',type:b.gq[0].type,cnt:own+n+1},0),n2:n2,n:n};
      garDrop(b2);   // posádka zmizí (jako po vyklizení): oblast je prázdná, úkol splněn
      o.inAfter=misIn(-1,b2.x,b2.z,30);o.killAfter=misObj({id:'ak',t:'kill',x:P[0],z:P[1],r:30},0);return o;}""")
    print('  oblast mise:', ar)
    check(ar['foeEnts'] == 0 and ar['inCircle'] == ar['n2'] and ar['kill'] == 1, 'kill bez typu v kruhu: nepřátelská posádka (%d) je přítomna, úkol není splněn, i když v kruhu nejsou žádné nepřátelské entity' % ar['n2'])
    check(ar['reach'] == 2 and ar['haveOk'] == 2 and ar['haveMore'] == 1, 'reach v kruhu a have s typem počítají členy vlastní posádky (%d)' % ar['n'])
    check(ar['inAfter'] == 0 and ar['killAfter'] == 2, 'po zmizení posádky je kruh prázdný a kill splněn')
    shots(pg)
    ctx.close()


def shots(pg):
    print('j) snímky')
    pg.evaluate("""()=>{const g=window.__game;g.newGame();g.paused=true;g.HUMAN[1]=true;const b=window.__pick(18,60);window.__garIn(b,0,'soldier',5);
      const b2=window.__pick(10,60,[b.bi]);window.__garIn(b2,1,'soldier',3);EXPL.fill(1);VIS.fill(1);fogVis(true);g.setSel([b]);window.__SB=b;
      for(let k=0;k<3;k++){const q=findFree(b.x+60+k*5,b.z+40,1,40);const e=g.spawn('soldier',1,q[0],q[1]);e.hold=true;}g.step(1/30,20);}""")
    bx = pg.evaluate("()=>[window.__SB.x,window.__SB.z,window.__SB.top]")
    pg.evaluate("([x,z])=>window.__game.camSet(x,z,260,-0.6,0.75)", bx)
    frames(pg, 8)
    pg.screenshot(path=os.path.join(OUT, 'posadka_panel.jpg'), type='jpeg', quality=85)
    t = pg.evaluate("()=>document.getElementById('w2gar').innerText")
    print('  panel:', t.replace('\n', ' | ')[:400])
    check('Posádka' in t and 'Kapacita' in t and 'vyklidit' in t.lower(), 'panel budovy ukazuje posádku, kapacitu a tlačítko Vyklidit')
    pg.evaluate("([x,z])=>window.__game.camSet(x,z,900,0.3,0.95)", bx)
    frames(pg, 6)
    pg.screenshot(path=os.path.join(OUT, 'posadky_prehled.jpg'), type='jpeg', quality=85)


def det(b):
    print('e) determinismus: dva běhy s posádkami, 60 s')
    ctx, pg = skirmish(b, STMESTO, 'stmesto')
    pg.evaluate(HELP)

    def run_once():
        pg.evaluate("""()=>{window.__seed(7);window.__simSeed=4242;const g=window.__game;g.HUMAN[1]=false;g.newGame();g.paused=true;
          const hq=g.ents.find(e=>e.type==='hq'&&e.team===0),ex=g.ents.find(e=>e.type==='hq'&&e.team===1);
          // posádky obou týmů u jejich základen, AI soupeře běží
          const pick=(x,z)=>{let best=null;for(const b of BINFO){if(b.dead||b.zlm!==undefined)continue;garPrep(b);if(b.gc<4)continue;const d=Math.hypot(b.x-x,b.z-z);if(d<300&&(!best||b.h>best.h))best=b;}return best;};
          const b0=pick(hq.x,hq.z),b1=pick(ex.x,ex.z);if(b0)window.__garIn(b0,0,'soldier',3);if(b1)window.__garIn(b1,1,'rocket',2);
          window.__dt0=[b0&&b0.bi,b1&&b1.bi];}""")
        step(pg, 60)
        return pg.evaluate("()=>[window.__game.stateHash(),GARB.map(i=>i+':'+BINFO[i].gt+':'+BINFO[i].gq.length).join(','),window.__dt0]")
    ra, rb = run_once(), run_once()
    print('  běh A', ra, '\n  běh B', rb)
    check(ra == rb and ra[1] != '', 'stateHash po 60 s s posádkami shodný ve dvou bězích (%s)' % ra[0])
    ctx.close()


def ai(b):
    print('f) AI: obsazení budovy v zóně a vyhánění posádky')
    ctx, pg = skirmish(b, STMESTO, 'stmesto')
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game;g.HUMAN[1]=false;const Z=window.__zon.Z.find(z=>z.id==='staromestske_namesti');Z.own=1;Z.who=1;Z.p=1;
      const ids=[];for(let k=0;k<6;k++){const q=findFree(Z.x+k*5-12,Z.z+8,1,60);ids.push(g.spawn('soldier',1,q[0],q[1]).id);}
      AIP[1].garT=0;g.step(1/30,40);
      let t=0;const inZ=()=>GARB.filter(i=>BINFO[i].gt===1&&zonAt(BINFO[i].x,BINFO[i].z)===window.__zon.Z.indexOf(Z));
      while(t<1800&&!inZ().length){g.step(1/30,30);t+=30;}
      const L=inZ().map(i=>({bi:i,n:BINFO[i].gq.length,h:BINFO[i].h,name:BINFO[i].def.name}));return {t:t/30,L:L,orders:g.ents.filter(e=>ids.indexOf(e.id)>=0&&e.order).map(e=>e.order.type)};}""")
    print('  ', r)
    check(len(r['L']) >= 1 and r['L'][0]['n'] >= 2, 'AI obsadila budovu v zóně Staroměstské náměstí (%s)' % (r['L'] and r['L'][0]['name']))
    ev = pg.evaluate("""()=>{const g=window.__game,Z=window.__zon.Z.find(z=>z.id==='staromestske_namesti'),zi=window.__zon.Z.indexOf(Z);
      let best=null;for(const b of BINFO){if(b.dead||b.gq||zonAt(b.x,b.z)!==zi)continue;garPrep(b);if(b.gc>=3&&window.__gar.free(b,0)>=3&&garExits(b).length>=2){best=b;break;}}
      if(!best)return {fail:1};const r=window.__garIn(best,0,'soldier',3);
      const ids=[];for(let k=0;k<4;k++){const q=findFree(best.x+60+k*4,best.z+30,2,80);ids.push(g.spawn('rocket',1,q[0],q[1]).id);}
      AIP[1].garT=0;g.step(1/30,80);
      const att=g.ents.filter(e=>ids.indexOf(e.id)>=0&&e.order&&e.order.type==='attack'&&e.order.target===best).length;
      const hp0=best.hp;g.step(1/30,300);
      return {r:r,att:att,hpd:hp0-best.hp,gq:best.gq?best.gq.length:0,dead:best.dead};}""")
    print('  ', ev)
    check(not ev.get('fail') and ev['att'] >= 2 and ev['hpd'] > 0, 'AI vyhání cizí posádku ze své zóny útokem na budovu (%s útočníků)' % ev.get('att'))
    ctx.close()


def vyska(b):
    print('g) výškový bonus: Vítkov')
    ctx, pg = skirmish(b, VITKOV, 'mapa')
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game;g.HUMAN[1]=true;const W2=[3252.6,-10825.5],x0=W2[0]-WOX,z0=W2[1]-WOZ;
      // nejvyšší průchozí bod hřbetu do 150 m od památníku a nejnižší průchozí bod do 700 m (Karlín, Žižkov)
      let top=null,low=null;for(let a=0;a<48;a++)for(let r=0;r<=150;r+=10){const x=x0+Math.cos(a/48*6.283)*r,z=z0+Math.sin(a/48*6.283)*r;if(!walkable(x,z))continue;const h=H(x,z);if(!top||h>top[2])top=[x,z,h];}
      for(let a=0;a<48;a++)for(let r=400;r<=700;r+=25){const x=x0+Math.cos(a/48*6.283)*r,z=z0+Math.sin(a/48*6.283)*r;if(!walkable(x,z))continue;const h=H(x,z);if(!low||h<low[2])low=[x,z,h];}
      const u=g.spawn('soldier',0,top[0],top[1]),d=g.spawn('soldier',0,low[0],low[1]);
      const o={top:top.map(v=>+v.toFixed(1)),low:low.map(v=>+v.toFixed(1)),vkT:window.__gar.vk(u),vkL:window.__gar.vk(d),rsT:window.__gar.rs(u),rsL:window.__gar.rs(d),pT:u.vyp,pL:d.vyp};
      g.setSel([u]);refreshPanel();updateUI();o.sub=document.getElementById('selsub').textContent;
      // viditelnost: jen jedna jednotka hráče (ostatní pryč), počet viditelných polí v kruhu 400 m
      const cnt=(e)=>{const V=VISS[0];let n=0;for(let j=0;j<NF;j++)for(let i=0;i<NF;i++){const x=(i+.5)*FC-HALF,z=(j+.5)*FC-HALF;if(Math.hypot(x-e.x,z-e.z)<400&&V[j*NF+i])n++;}return n;};
      g.ents.filter(e=>e.team===0&&e!==u&&e!==d).forEach(e=>{e.dead=true;});SECTORS.forEach(S=>{if(S.owner===0)S.owner=-1;});
      fogSim();o.visT=cnt(u);o.visL=cnt(d);window.__U=u;window.__D=d;return o;}""")
    print('  ', r)
    check(r['pT'] > 30 and r['vkT'] > 1.25 and r['rsT'] > 1.15 and r['vkL'] == 1 and r['rsL'] == 1, 'Vítkov: převýšení +%.0f m nad okolím, výhled ×%.2f a dosah hledání ×%.2f, dole ×1' % (r['pT'], r['vkT'], r['rsT']))
    check(r['visT'] > r['visL'] * 1.3, 'mlha: pěšák na Vítkově vidí %d polí, dole %d' % (r['visT'], r['visL']))
    check('výška +' in r['sub'] and 'dostřel dolů +' in r['sub'], 'panel jednotky: „%s“' % r['sub'])
    fi = pg.evaluate("""()=>{const g=window.__game,u=window.__U;u.hold=true;
      // cíl pod hřebenem: vzdálenost mezi dostřelem na rovině (90 m) a dostřelem z výšky
      let best=null;for(let a=0;a<72;a++)for(let dd=94;dd<=118;dd+=2){const x=u.x+Math.cos(a/72*6.283)*dd,z=u.z+Math.sin(a/72*6.283)*dd;if(!walkable(x,z))continue;
        const k=window.__gar.k(u,{x:x,z:z,def:DEF.soldier}),m=90*k-(dd-.7);if(dd-.7>92&&m>1&&(!best||m>best[4]))best=[x,z,dd,H(u.x,u.z)-H(x,z),m];}
      const t=g.spawn('soldier',1,best[0],best[1]);t.hold=true;const k=window.__gar.k(u,t),k2=window.__gar.k(t,u),dist=Math.hypot(t.x-u.x,t.z-u.z)-t.r;
      const ok=dist>90&&dist<=90*k;const h0=t.hp,hu0=u.hp;VISS[0].fill(1);VISS[1].fill(1);g.step(1/30,150);
      return {d:+dist.toFixed(1),drop:+best[3].toFixed(1),k:k,k2:k2,ok:ok,hit:h0-(t.dead?0:t.hp),back:hu0-u.hp};}""")
    print('  ', fi)
    check(fi['ok'] and fi['hit'] > 0, 'z Vítkova pěšák zasáhne cíl %.0f m daleko a %.0f m níž (dostřel ×%.2f)' % (fi['d'], fi['drop'], fi['k']))
    check(fi['k2'] < 1 and fi['back'] == 0, 'do kopce kratší dostřel (×%.2f): cíl dole na pěšáka na hřebeni nedostřelí' % fi['k2'])
    pg.evaluate("()=>{EXPL.fill(1);VIS.fill(1);fogVis(true);}")
    pg.evaluate("()=>{const u=window.__U;window.__game.camSet(u.x,u.z,700,2.2,0.55);}")
    frames(pg, 6)
    pg.screenshot(path=os.path.join(OUT, 'vitkov.jpg'), type='jpeg', quality=85)

    print('h) čas simulace s posádkami a bez nich')
    pf = pg.evaluate("""()=>{const g=window.__game;const run=()=>{let best=1e9;for(let r=0;r<3;r++){const t0=performance.now();g.step(1/30,150);best=Math.min(best,(performance.now()-t0)/150);}return best;};
      const army=()=>{for(let t=0;t<2;t++)for(let k=0;k<30;k++){const q=findFree((t?300:-300)+(k%6)*8,(k/6|0)*8,1,60);const e=g.spawn(k%3?'soldier':'rocket',t,q[0],q[1]);e.hold=true;}};
      window.__seed(3);window.__simSeed=99;g.HUMAN[1]=false;g.newGame();g.paused=true;army();g.step(1/30,30);const a=run();
      window.__seed(3);window.__simSeed=99;g.newGame();g.paused=true;army();
      const L=BINFO.filter(b=>{garPrep(b);return b.gc>=4&&b.zlm===undefined&&Math.abs(b.x)<1200&&Math.abs(b.z)<1200;}).sort((p,q)=>q.h-p.h||p.bi-q.bi).slice(0,12);
      L.forEach((b,i)=>window.__garIn(b,i%2,'soldier',3));g.step(1/30,30-0);
      // nepřátelé kolem posádek, ať posádky hledají a střílí
      L.forEach((b,i)=>{const q=findFree(b.x+40,b.z+40,1,60);const e=g.spawn('soldier',1-i%2,q[0],q[1]);e.hold=true;});
      const c=run();return {bez:+a.toFixed(2),s:+c.toFixed(2),n:GARB.length,ms:window.__gar.ms()};}""")
    print('  ', pf)
    check(pf['n'] >= 8 and pf['s'] < pf['bez'] * 1.5 + 2, 'simulace: bez posádek %.2f ms/tick, s %d posádkami %.2f ms/tick; předpočet výšek %.0f ms, budov %.0f ms' % (pf['bez'], pf['n'], pf['s'], pf['ms']['vys'], pf['ms']['gar']))
    ctx.close()


def legacy(b):
    print('i) stará mapa (#legacy)')
    ctx, pg = skirmish(b, None, 'klasik', legacy=True)
    r = pg.evaluate("""()=>{const g=window.__game;const o={map2:MAP2.on,on:window.__gar.on,vys:window.__gar.V.on};const u=g.ents.find(e=>e.team===0&&e.type==='soldier');
      o.k=window.__gar.vk(u);o.cmd=g.execCmd(0,{c:'gb',ids:[u.id],tb:0});g.step(1/30,300);o.st=g.state;o.nan=g.ents.filter(e=>!isFinite(e.hp)).length;return o;}""")
    print('  ', r)
    check(not r['map2'] and not r['on'] and not r['vys'] and r['k'] == 1 and r['cmd'] is False and r['st'] == 'play' and r['nan'] == 0, 'stará mapa: bez posádek a bez výškového bonusu, hra běží')
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        if ONLY in ('', 'posadky'):
            posadky(b)
        if ONLY in ('', 'det'):
            det(b)
        if ONLY in ('', 'ai'):
            ai(b)
        if ONLY in ('', 'vyska'):
            vyska(b)
        if ONLY in ('', 'legacy'):
            legacy(b)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs


def main():
    for d in ('terrain', 'buildings', 'osm', 'strategy'):
        if not os.path.isdir(os.path.join(DATA, d)):
            print('chybí beta2/data/%s' % d)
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
