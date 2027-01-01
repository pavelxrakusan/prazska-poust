"""Beta: nové jednotky fáze 10 (opravář, zdravotník, ženista, odstřelovač, transportér). Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/units_beta.py

Kontroly (rychlá bitva, simulace jen přes step, pevné semínko):
  1. výroba každé nové jednotky přes povel `tr` (odstřelovač bez Radaru odmítnut, s Radarem projde),
  2. opravář opravuje vozidlo v dosahu (~8 HP/s), sám dojede k poškozenému vozidlu v okolí, povel `at` na vlastní vozidlo = oprava,
  3. zdravotník léčí pěšáka (~5 HP/s), na vozidlo nesahá,
  4. ženista opraví vlastní budovu na povel `at` (~15 HP/s),
  5. odstřelovač: dosah 260 m, pěšáka skolí ranou, tanku ubere málo; s povelem útoku na 240 m střílí bez přibližování,
  6. transportér: povel `ld` naloží nejvýš 5 pěšáků (zmizí ze světa, počítají se do populace), `ul` je vysadí,
     zničení transportéru s posádkou ji vysadí s poškozením,
  7. save/load: nové typy a posádka v poli `eb`, fronta výroby s novými typy v `qx`; pole `e` a `q` jen se známými typy ostré verze;
     save se načte i v ostré verzi (index.html),
  8. AI do ~5 min herního času vyrobí opraváře i zdravotníka, `mpOkCmd` přijme `ld`/`ul`.
"""
import os, sys, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get water(){return water},get fuel(){return fuel},popOf:popOf,kill:kill,"
                "mpOkCmd:typeof mpOkCmd==='function'?mpOkCmd:null,get DEF(){return DEF},")
from smoke import BASE, ROOT, TEST, serve, wait_js, click, SEED_JS
from playwright.sync_api import sync_playwright

errs = []
NEW = ['mech', 'medic', 'engi', 'sniper', 'apc']
# typy, které zná ostrá verze (index.html): jen ty smí být v poli e a ve frontách q
OLD = ['hq', 'barracks', 'refinery', 'factory', 'radar', 'repair', 'mg', 'rturret', 'harv', 'hero', 'soldier', 'rocket', 'scout', 'tank',
       'arty', 'aav', 'htank', 'raider', 'heli', 'aa', 'heliport', 'drone', 'power', 'dorm', 'silo']


def on_console(m):
    if m.type == 'error' and 'Failed to load resource' not in m.text:
        errs.append('console.error: ' + m.text)


def new_page(ctx):
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("window.__simSeed=12345")
    pg.add_init_script("try{localStorage.setItem('pp_q','low')}catch(e){}")
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', on_console)
    return pg


def start_battle(pg):
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    # obě DOM kliknutí v jednom volání (při načítání hry čeká každé volání na pomalý snímek SwiftShaderu) a místo pevných 2,5 s čekání na stav play
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 180)
    pg.evaluate("()=>{window.__game.paused=true}")


def check(name, cond, ok):
    print(('OK   ' if cond else 'CHYBA ') + name)
    return ok and cond


# pomocné funkce v prohlížeči: volné místo v okolí, krokování po 10 ticích (fogSim po každém volání step)
LIB = """()=>{const g=window.__game;window.__T={
  spot:function(x,z,r0){for(let k=0;k<400;k++){const a=k*2.39996,r=r0+k*.8,px=x+Math.cos(a)*r,pz=z+Math.sin(a)*r;
     if(g.walkable(px,pz)&&!g.ents.some(e=>!e.dead&&Math.hypot(e.x-px,e.z-pz)<e.r+6))return [px,pz];}return null;},
  run:function(n){for(let i=0;i<n;i+=10)g.step(1/30,Math.min(10,n-i));},
  hq:function(){return g.ents.find(e=>!e.dead&&e.team===g.ME&&e.type==='hq');},
  put:function(t,team,x,z){const p=window.__T.spot(x,z,0);return p?g.spawn(t,team,p[0],p[1]):null;}
};return true;}"""

TRAIN = """()=>{const g=window.__game,T=window.__T,ME=g.ME,hq=T.hq();const out={};
  g.credits[ME]=1e5;g.water[ME]=1e5;g.fuel[ME]=1e5;
  const bar=T.put('barracks',ME,hq.x+90,hq.z),fac=T.put('factory',ME,hq.x-90,hq.z),pw=T.put('power',ME,hq.x,hq.z+90),pw2=T.put('power',ME,hq.x,hq.z-90);
  out.noRadar=g.execCmd(ME,{c:'tr',t:'sniper',ids:[bar.id]});
  const rad=T.put('radar',ME,hq.x+60,hq.z+60);
  const want={medic:bar,engi:bar,sniper:bar,mech:fac,apc:fac};
  for(const t in want){g.issueCmd({c:'tr',t:t,ids:[want[t].id]});}
  g.flushCmds();
  out.q=[bar.queue.map(q=>q.type),fac.queue.map(q=>q.type)];
  const before={};g.ents.forEach(e=>{if(!e.dead)before[e.id]=1;});
  let k=0;const got={};
  for(;k<3000;k+=30){g.step(1/30,30);g.ents.forEach(e=>{if(!e.dead&&!before[e.id]&&e.team===ME&&want[e.type])got[e.type]=1;});if(Object.keys(got).length===5)break;}
  out.got=Object.keys(got).sort();out.k=k;out.bar=bar.id;out.fac=fac.id;
  return out;}"""

MECH = """()=>{const g=window.__game,T=window.__T,ME=g.ME,hq=T.hq(),D=g.DEF;
  const tk=T.put('tank',ME,hq.x+40,hq.z+160);tk.hold=true;tk.hp=60;
  const p=T.spot(tk.x+18,tk.z,0);const m=g.spawn('mech',ME,p[0],p[1]);
  const h0=tk.hp;T.run(60);const h1=tk.hp;
  // samostatný dojezd: druhé vozidlo 100 m daleko
  const tk2=T.put('tank',ME,m.x+100,m.z+20);tk2.hold=true;tk2.hp=40;tk.hp=tk.maxhp;
  const d0=Math.hypot(m.x-tk2.x,m.z-tk2.z);T.run(600);const d1=Math.hypot(m.x-tk2.x,m.z-tk2.z);
  // povel at na vlastní vozidlo
  const tk3=T.put('tank',ME,m.x-60,m.z);tk3.hold=true;tk3.hp=50;tk2.hp=tk2.maxhp;
  g.issueCmd({c:'at',ids:[m.id],tid:tk3.id,x:tk3.x,z:tk3.z});g.flushCmds();
  const ord=m.order&&m.order.type;T.run(450);
  return {h0:h0,h1:h1,d0:d0,d1:d1,hp2:tk2.hp,ord:ord,hp3:tk3.hp,rate:D.mech.heal};}"""

MEDIC = """()=>{const g=window.__game,T=window.__T,ME=g.ME,hq=T.hq();
  g.ents.forEach(e=>{if(!e.dead&&e.team===ME&&(e.type==='mech'||e.type==='medic'))g.kill(e);});
  const s=T.put('soldier',ME,hq.x-60,hq.z+150);s.hold=true;s.hp=10;
  const tk=T.put('tank',ME,s.x+30,s.z);tk.hold=true;tk.hp=50;
  const p=T.spot(s.x+12,s.z+6,0);const md=g.spawn('medic',ME,p[0],p[1]);
  T.run(60);const s1=s.hp,t1=tk.hp;
  return {s1:s1,t1:t1};}"""

ENGI = """()=>{const g=window.__game,T=window.__T,ME=g.ME,hq=T.hq();
  const b=g.ents.find(e=>!e.dead&&e.team===ME&&e.type==='barracks');b.hp=b.maxhp-300;
  const p=T.spot(b.x+60,b.z+30,0);const en=g.spawn('engi',ME,p[0],p[1]);
  g.issueCmd({c:'at',ids:[en.id],tid:b.id,x:b.x,z:b.z});g.flushCmds();const ord=en.order&&en.order.type;
  const h0=b.hp;T.run(600);
  return {ord:ord,h0:h0,h1:b.hp,max:b.maxhp,wpn:en.def.wpn};}"""

SNIPER = """()=>{const g=window.__game,T=window.__T,ME=g.ME,hq=T.hq(),D=g.DEF,FOE=1-ME;
  g.ents.forEach(e=>{if(!e.dead&&e.team===ME&&!e.b&&e.type!=='hq')g.kill(e);});
  let sn=T.put('sniper',ME,hq.x+20,hq.z-200);sn.hold=true;
  const v=T.put('soldier',FOE,sn.x+200,sn.z);v.hold=true;
  const tk=T.put('tank',FOE,sn.x,sn.z+150);tk.hold=true;
  const vh=v.hp;g.fire(sn,v);const dInf=vh-v.hp;
  const th=tk.hp;g.fire(sn,tk);const dVeh=th-tk.hp;
  g.kill(tk);
  // dálkový souboj: nepřítel 240 m, povel útoku, odstřelovač se nepřibližuje
  // ve městě budovy blokují výhled (fireLosRaw): najdi stanoviště a cíl 240 m s volným výhledem
  let sp=[sn.x,sn.z],v2p=[sn.x+240,sn.z+20];
  if(typeof fireLosRaw==='function'){let ok=false;for(let r=0;r<8&&!ok;r++)for(let j=0;j<8&&!ok;j++){const s0=T.spot(hq.x+20+Math.cos(j*0.785)*(150+r*120),hq.z+Math.sin(j*0.785)*(150+r*120),0);if(!s0)continue;
    for(let k=0;k<16;k++){const an=k*Math.PI/8,q=T.spot(s0[0]+240*Math.cos(an),s0[1]+240*Math.sin(an),0);
      if(q&&Math.abs(Math.hypot(q[0]-s0[0],q[1]-s0[1])-240)<15&&fireLosRaw({x:s0[0],z:s0[1],def:D.sniper},{x:q[0],z:q[1],def:D.soldier})){sp=s0;v2p=q;ok=true;break;}}}
    if(ok&&(sp[0]!==sn.x||sp[1]!==sn.z)){g.kill(sn);sn=g.spawn('sniper',ME,sp[0],sp[1]);}}
  const v2=T.put('soldier',FOE,v2p[0],v2p[1]);v2.hold=true;sn.hold=false;sn.cd=0;
  const x0=sn.x,z0=sn.z,d0=Math.hypot(v2.x-sn.x,v2.z-sn.z);
  g.issueCmd({c:'at',ids:[sn.id],tid:v2.id,x:v2.x,z:v2.z});g.flushCmds();
  T.run(240);
  return {range:D.sniper.range,dInf:dInf,dVeh:dVeh,vDead:v.dead||v.hp<=0,d0:d0,moved:Math.hypot(sn.x-x0,sn.z-z0),v2:v2.dead||v2.hp<v2.maxhp,req:D.sniper.req};}"""

APC = """()=>{const g=window.__game,T=window.__T,ME=g.ME,hq=T.hq();
  const a=T.put('apc',ME,hq.x+80,hq.z+120);a.hold=true;
  const inf=[];for(let i=0;i<7;i++){const p=T.spot(a.x+14+i*3,a.z+10,0);inf.push(g.spawn(i%2?'rocket':'soldier',ME,p[0],p[1]));}
  inf[0].hp=20;inf[0].xp=30;inf[0].vet=1;
  const pop0=g.popOf(ME);
  g.issueCmd({c:'ld',ids:inf.map(u=>u.id),tid:a.id});g.flushCmds();
  let k=0;for(;k<600;k+=10){T.run(10);if(a.cargo.length>=5&&inf.filter(u=>u.order&&u.order.type==='board').length===0)break;}
  const n1=a.cargo.length,gone=inf.filter(u=>u.dead||g.ents.indexOf(u)<0).length,pop1=g.popOf(ME);
  const c0=JSON.parse(JSON.stringify(a.cargo));
  g.issueCmd({c:'ul',ids:[a.id]});g.flushCmds();
  const near=g.ents.filter(e=>!e.dead&&e.team===ME&&(e.type==='soldier'||e.type==='rocket')&&Math.hypot(e.x-a.x,e.z-a.z)<30).length;
  const n2=a.cargo.length;
  // znovu naložit 3 a zničit
  const inf2=g.ents.filter(e=>!e.dead&&e.team===ME&&(e.type==='soldier'||e.type==='rocket')&&Math.hypot(e.x-a.x,e.z-a.z)<40).slice(0,3);
  g.issueCmd({c:'ld',ids:inf2.map(u=>u.id),tid:a.id});g.flushCmds();
  for(k=0;k<600;k+=10){T.run(10);if(a.cargo.length>=3)break;}
  const n3=a.cargo.length,hpIn=a.cargo.map(c=>c.h),st2=inf2.map(u=>[u.dead?'mrtvý':g.ents.indexOf(u)<0?'uvnitř':u.order&&u.order.type,g.walkable(u.x,u.z),Math.round(Math.hypot(u.x-a.x,u.z-a.z))]);
  const cnt0=g.ents.filter(e=>!e.dead&&e.team===ME&&(e.type==='soldier'||e.type==='rocket')).length;
  g.damage(a,1e5,null);
  const out=g.ents.filter(e=>!e.dead&&e.team===ME&&(e.type==='soldier'||e.type==='rocket')&&Math.hypot(e.x-a.x,e.z-a.z)<30);
  const cnt1=g.ents.filter(e=>!e.dead&&e.team===ME&&(e.type==='soldier'||e.type==='rocket')).length;
  return {n1:n1,gone:gone,pop0:pop0,pop1:pop1,c0:c0,n2:n2,near:near,n3:n3,hpIn:hpIn,dead:a.dead,cnt0:cnt0,cnt1:cnt1,st2:st2,apcW:g.walkable(a.x,a.z),outHp:out.map(e=>[e.hp,e.maxhp])};}"""

SAVE = """()=>{const g=window.__game,T=window.__T,ME=g.ME,hq=T.hq();
  ['mech','medic','engi','sniper'].forEach((t,i)=>T.put(t,ME,hq.x-120+i*12,hq.z+60));
  const a=T.put('apc',ME,hq.x-120,hq.z+100);a.hold=true;
  const s1=T.put('soldier',ME,a.x+8,a.z+4),s2=T.put('sniper',ME,a.x+8,a.z-4);
  g.issueCmd({c:'ld',ids:[s1.id,s2.id],tid:a.id});g.flushCmds();
  for(let k=0;k<600&&a.cargo.length<2;k+=10)T.run(10);
  T.put('dorm',ME,hq.x+150,hq.z-60);T.put('dorm',ME,hq.x+150,hq.z+60);   // místo v limitu jednotek pro frontu
  const bar=g.ents.find(e=>!e.dead&&e.team===ME&&e.type==='barracks');bar.queue=[];
  g.issueCmd({c:'tr',t:'soldier',ids:[bar.id]});g.issueCmd({c:'tr',t:'medic',ids:[bar.id]});g.flushCmds();
  const cnt={};g.ents.forEach(e=>{if(!e.dead&&e.team===ME)cnt[e.type]=(cnt[e.type]||0)+1;});
  g.saveGame('pp_save');
  return {cargo:a.cargo.length,cnt:cnt,q:bar.queue.map(q=>q.type)};}"""

LOADED = """()=>{const g=window.__game,ME=g.ME;const cnt={};g.ents.forEach(e=>{if(!e.dead&&e.team===ME)cnt[e.type]=(cnt[e.type]||0)+1;});
  const a=g.ents.find(e=>!e.dead&&e.team===ME&&e.type==='apc');const bar=g.ents.find(e=>!e.dead&&e.team===ME&&e.type==='barracks'&&e.queue.length);
  return {cnt:cnt,cargo:a?a.cargo.map(c=>c.t):null,q:bar?bar.queue.map(q=>q.type):null,state:g.state};}"""

# Zdravotník: běžná hra, AI ho vyrábí z Kasáren sama. Opravář: AI dnes staví Továrnu až kolem 7. minuty (Docker, výchozí obtížnost)
# a první vozidlo má kolem 10. minuty, proto druhá hra (newGame) dostane Továrnu, elektrárnu a suroviny hned na startu.
AI = """(n)=>{const g=window.__game,ME=g.ME,FOE=1-ME,T=window.__T,seen={},seen2={};let k=0;
  const look=(S)=>g.ents.forEach(e=>{if(!e.dead&&e.team===FOE&&!S[e.type])S[e.type]=Math.round(g.time);});
  for(;k<n&&!seen.medic;k+=300){g.step(1/30,300);look(seen);}
  g.newGame();g.paused=true;
  const hq=g.ents.find(e=>!e.dead&&e.team===FOE&&e.type==='hq');T.put('factory',FOE,hq.x+70,hq.z+40);T.put('power',FOE,hq.x-70,hq.z+40);
  g.credits[FOE]+=3000;g.fuel[FOE]+=1500;g.water[FOE]+=500;
  for(k=0;k<n&&!seen2.mech;k+=300){g.step(1/30,300);look(seen2);}
  return {medic:seen.medic||null,mech:seen2.mech||null,seen:seen,seen2:seen2};}"""


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})

        pg = new_page(ctx)
        start_battle(pg)
        pg.evaluate(LIB)
        mp = pg.evaluate("()=>{const f=window.__game.mpOkCmd;return f?[f({c:'ld',ids:[1,2],tid:3}),f({c:'ul',ids:[3]})]:null}")
        ok = check('mpOkCmd přijme ld a ul: %s' % mp, mp == [True, True], ok)

        r = pg.evaluate(TRAIN)
        print('výroba:', r)
        ok = check('odstřelovač bez Radaru odmítnut', r['noRadar'] is False, ok)
        ok = check('povely tr zařadí nové jednotky do front', sorted(r['q'][0]) == ['engi', 'medic', 'sniper'] and sorted(r['q'][1]) == ['apc', 'mech'], ok)
        ok = check('všech 5 nových jednotek se vyrobí', r['got'] == sorted(NEW), ok)

        r = pg.evaluate(MECH)
        print('opravář:', r)
        ok = check('opravář opraví vozidlo v dosahu (~8 HP/s za 2 s)', 12 <= r['h1'] - r['h0'] <= 20, ok)
        ok = check('opravář sám dojede k poškozenému vozidlu a opraví ho', r['d1'] < r['d0'] - 40 and r['hp2'] > 40, ok)
        ok = check('povel at na vlastní vozidlo = oprava', r['ord'] == 'repair' and r['hp3'] > 50 + 40, ok)

        r = pg.evaluate(MEDIC)
        print('zdravotník:', r)
        ok = check('zdravotník léčí pěšáka (~5 HP/s za 2 s)', 7 <= r['s1'] - 10 <= 13, ok)
        ok = check('zdravotník nesahá na vozidla', r['t1'] == 50, ok)

        r = pg.evaluate(ENGI)
        print('ženista:', r)
        ok = check('ženista: povel at na budovu = oprava, budova přibývá HP', r['ord'] == 'repair' and r['h1'] > r['h0'] + 60, ok)
        ok = check('ženista má zbraň (pistole)', bool(r['wpn']), ok)

        r = pg.evaluate(SNIPER)
        print('odstřelovač:', r)
        ok = check('odstřelovač: dosah 260 m, vyžaduje Radar', r['range'] == 260 and r['req'] == 'radar', ok)
        ok = check('odstřelovač: pěšák jednou ranou, tank jen škrábnutí', r['dInf'] >= 50 and r['vDead'] and 0 < r['dVeh'] < 10, ok)
        ok = check('odstřelovač: na 240 m střílí bez přibližování', r['v2'] and r['moved'] < 10, ok)

        r = pg.evaluate(APC)
        print('transportér:', r)
        ok = check('ld naloží nejvýš 5 pěšáků, zmizí ze světa', r['n1'] == 5 and r['gone'] == 5, ok)
        ok = check('posádka se počítá do populace', r['pop1'] == r['pop0'], ok)
        ok = check('posádka si drží HP a zkušenosti', any(c['h'] == 20 and c['v'] == 1 for c in r['c0']), ok)
        ok = check('ul vysadí posádku u transportéru', r['n2'] == 0 and r['near'] >= 5, ok)
        ok = check('zničený transportér vysadí posádku s poškozením', r['n3'] == 3 and r['dead'] and r['cnt1'] == r['cnt0'] + 3 and
                   len(r['outHp']) >= 3 and all(h <= m for h, m in r['outHp']) and any(h < m * 0.9 for h, m in r['outHp']), ok)

        r = pg.evaluate(SAVE)
        print('save:', r)
        raw = pg.evaluate(smoke.skjs("()=>JSON.parse(localStorage.getItem('pp_save'))"))
        et = sorted(set(s['t'] for s in raw['e']))
        qt = sorted(set(q[0] for s in raw['e'] for q in s['q']))
        ebt = sorted(set(s['t'] for s in raw.get('eb', [])))
        print('e:', et, 'q:', qt, 'eb:', ebt)
        ok = check('pole e jen se známými typy ostré verze', all(t in OLD for t in et), ok)
        ok = check('fronty q jen se známými typy ostré verze', all(t in OLD for t in qt), ok)
        ok = check('nové typy jsou v eb', all(t in ebt for t in NEW), ok)
        apcs = [s for s in raw['eb'] if s['t'] == 'apc' and s.get('ld')]
        ok = check('posádka transportéru je v save (ld)', len(apcs) == 1 and len(apcs[0]['ld']) == 2, ok)
        pg.evaluate("()=>document.getElementById('ld').click()")
        r2 = pg.evaluate(LOADED)
        print('po načtení:', r2)
        ok = check('load: nové typy se obnoví', all(r2['cnt'].get(t, 0) == r['cnt'].get(t, 0) for t in NEW), ok)
        ok = check('load: posádka transportéru', r2['cargo'] is not None and sorted(r2['cargo']) == ['sniper', 'soldier'], ok)
        ok = check('load: fronta výroby s novým typem', r2['q'] == ['soldier', 'medic'], ok)
        pg.close()

        # ostrá verze načte save s novými jednotkami
        p4 = new_page(ctx)
        p4.on('pageerror', lambda e: errs.append('ostrá verze: ' + str(e)))
        p4.goto(BASE + smoke.SAVE_PAGE)
        wait_js(p4, "document.getElementById('go').disabled===false", 180)
        click(p4, '#ld')
        wait_js(p4, "window.__game&&window.__game.state==='play'", 120)
        n = p4.evaluate("window.__game.ents.filter(e=>!e.dead).length")
        p4.evaluate("()=>{window.__game.step(1/30,300)}")
        print('ostrá verze načetla save, entit:', n)
        ok = check('ostrá verze načte save s novými jednotkami', n > 5, ok)
        p4.evaluate(smoke.skjs("localStorage.removeItem('pp_save');localStorage.removeItem('pp_auto')"))
        p4.close()

        # AI
        pg = new_page(ctx)
        start_battle(pg)
        pg.evaluate(LIB)
        r = pg.evaluate(AI, 9000)
        print('AI:', r)
        ok = check('AI do 5 min vyrobí zdravotníka (běžná hra) a opraváře (s Továrnou od startu)', bool(r['medic']) and bool(r['mech']), ok)
        pg.close()
        b.close()
    ok = check('žádné chyby v konzoli', not errs, ok)
    for e in errs:
        print(e)
    print('NOVÉ JEDNOTKY:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
