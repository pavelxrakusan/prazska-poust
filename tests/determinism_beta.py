"""Beta: test determinismu simulace (lockstep multiplayer, fáze 8, úkol 1). Jen beta/index.html.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/determinism_beta.py
    ... python tests/determinism_beta.py --same        # kontrola testu: dva běhy se stejnou kadencí a kvalitou MUSÍ dát stejný otisk

Postup: stejné semínko, rychlá bitva, 300 s herního času, stejné povely i zásahy ve stejném ČÍSLE TICKU.
  běh A: snímky po 1000/60 ms (60 fps), pp_q=high
  běh B: snímky po 1000/30 ms (30 fps), pp_q=low
Čas řídí virtuální hodiny (tools/trailer/clock.js: requestAnimationFrame / performance.now / Date.now
řídí skript, jedno volání __pump(dt) = přesně jeden snímek hry). Playwright page.clock by při kroku
33 ms spustil 2 snímky rAF, proto stejná fronta rAF jako u trailerů.

Povely a kontrolní otisky se neprovádějí po snímku, ale uvnitř simulačního ticku: háček v testovací kopii
stránky (EXTRA, stejný mechanismus jako ve smoke.py) obalí globální simTick a po každém ticku zavolá
plán podle čísla ticku Math.round(time/TICK). Při 30 fps a 60 fps tak padnou na stejný tick.
Plán (herní čas): 5 s útok + kasárna, 8 s silo hráče, 10 s hrdina hráče a nepřítele (+ dovednosti, AI hrdiny),
od 8 s každých 30 s červ (nextWorm), od 15 s každých 20 s vynucené počasí (WX.next), od 15 s každých 30 s
schopnosti hrdiny hráče, od 20 s každých 25 s salva ze sila, ve 100 s atomovka, ve 40 s ústup + výroba.
Pokrytí (kolikrát se co skutečně stalo) se vypisuje; když některá oblast nebyla vyzkoušena, test je neplatný (kód 2).
Povely hráče jdou jako v UI přes issueCmd (provede je execCmd v dalším ticku): 5 s bd + am, 30 s neplatné povely (musí se zahodit),
40 s tr + mv, 60 s at + st + hd, schopnosti hrdiny hc, silo sl. Běh B v 50 s přepne pohled na ME=1 a ve 170 s zpět:
simulace na ME nesmí záviset, otisk musí zůstat stejný.

Otisk: entity (id, typ, tým, x, z, hp; 1e-3), suroviny, čas, zničené budovy, počasí (k, r, flood; 1e-4), množství v polích
cukru, vlastníci a kapacita sektorů, hrdinové všech týmů (lvl, xp, hp), počet raket a stav červa.
Kontrolní otisky ve zvolených časech ukážou, kdy se běhy poprvé rozejdou.
Návratový kód 0 = shoda, 1 = neshoda, 2 = neplatný test (chyba v konzoli, chybí pokrytí).
Běh C/D (1v1 dva lidé, HUMAN=[true,true,false], tým 1 bez AI, skriptované povely obou týmů; C 60 fps high ME=0, D 30 fps low ME=1, výchozí 300 s):
volby --mp-secs, --no-mp (jen A/B), --mp-only (jen C/D). Tým 0 jde přes issueCmd, tým 1 přes cmdPush(1, tick+1, povel).
Volby: --page (výchozí beta/index.html), --seed, --secs (výchozí 300), --same, --render (nevypínat vykreslování; v Dockeru velmi pomalé).
Vykreslení (renderFrame) se jinak vypíná, simulace na něm nezávisí a softwarové WebGL by tisíce snímků nestihlo.
Poznámka: virtuální performance.now je uvnitř snímku konstantní; reálný časový rozpočet cest už hra nepoužívá (PATHS_PER_TICK).
"""
import os, sys, json, hashlib, time as _time
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get water(){return water},get fuel(){return fuel},resPay:resPay,resDeny:resDeny,validSpot:validSpot,")
DRIVER = r"""__detInstall:(window.__detInstall=function(D,secs){
  var END=Math.round(secs*30),R3=function(x){return Math.round(x*1000)/1000},R4=function(x){return Math.round(x*10000)/10000};
  var cov=D.cov={salvo:0,nuke:0,hc0:0,hc1:0,hai:0,worm:0,wxS:0,wxR:0,wxD:0,flood:0,mis:0,heroes:0,bad:0,meSw:0,stow:0,unload:0,unloadKill:0,snipe:0},wasWorm=false;
  // povely hráče (tým 0) jdou přes issueCmd jako z UI; ME se na chvíli nastaví na 0, protože běh B během hry přepne pohled na ME=1 (simulace na ME nesmí záviset)
  var cmd0=function(c){var m=ME;ME=0;issueCmd(c);ME=m;};
  var oe=execCmd;execCmd=function(t,c){var ok=oe(t,c);if(ok){var k='c_'+(c&&c.c);cov[k]=(cov[k]||0)+1;k='t'+t+'_'+(c&&c.c);cov[k]=(cov[k]||0)+1;}else{cov.bad++;cov['bad'+t]=(cov['bad'+t]||0)+1;}return ok;};
  var oc=heroCast;heroCast=function(t,i,x,z){var ok=oc(t,i,x,z);if(ok){if(t===0)cov.hc0++;else cov.hc1++;}return ok;};
  var oa=heroAI;heroAI=function(t){cov.hai++;return oa(t);};
  var of=fireSilo;fireSilo=function(k,e,x,z){var ok=of(k,e,x,z);if(ok){if(k==='nuke')cov.nuke++;else cov.salvo++;}return ok;};
  var ost=apcStow;apcStow=function(a,u){cov.stow++;return ost(a,u);};
  var oun=apcUnload;apcUnload=function(a,h){var r=oun(a,h);if(r.length){cov.unload++;if(h>0)cov.unloadKill++;}return r;};
  var osh=supHeal;supHeal=function(u,t,dt){var k='heal_'+u.type+(t.b?'B':'U');cov[k]=(cov[k]||0)+1;return osh(u,t,dt);};
  var ofr=fire;fire=function(u,t){if(u&&u.type==='sniper')cov.snipe++;return ofr(u,t);};
  var fp=function(){var live=ents.filter(function(e){return !e.dead;});
    var rows=live.map(function(e){return [e.id,e.type,e.team,R3(e.x),R3(e.z),R3(e.hp),e.cargo?e.cargo.map(function(c){return c.t+':'+R3(c.h);}).join(','):''];});rows.sort(function(a,b){return a[0]-b[0];});
    return {rows:rows,credits:credits.map(R3),water:water.map(R3),fuel:fuel.map(R3),time:R3(time),
      deadEnts:ents.length-live.length,bdest:BINFO.filter(function(b){return b.dead;}).length,state:state,
      wx:[R4(WX.k),R4(WX.r),R4(WX.flood),WX.target,WX.rt,WX.dt],fields:fields.map(function(f){return R3(f.amt);}),
      sectors:SECTORS.map(function(s){return [s.owner,R3(s.cap)];}),
      hero:HERO.map(function(h){var e=h.ent&&!h.ent.dead?h.ent:null;return [h.lvl,R3(h.xp),e?R3(e.hp):-1,h.rk.join(''),h.tree.length];}),
      vis:[0,1,2].map(function(t){var v=0,x=0,h=0;for(var k=0;k<VISS[t].length;k++){if(VISS[t][k]){v++;h=(h*31+k)%1000003;}if(EXPS[t][k])x++;}return [v,x,h];}),
      mis:MIS.length,worm:[worm.on?1:0]};};
  var hq0=function(){return ents.find(function(e){return !e.dead&&e.team===0&&e.type==='hq';});};
  var hq1=function(){return ents.find(function(e){return !e.dead&&e.team===1&&e.type==='hq';});};
  var spot=function(type,hq,r0,r1,tm){tm=tm||0;for(var r=r0;r<=r1;r+=10)for(var k=0;k<12;k++){var a=k*Math.PI/6,x=hq.x+Math.cos(a)*r,z=hq.z+Math.sin(a)*r;if(validSpot(tm,type,x,z))return [x,z];}return null;};
  var ids0=function(f){return ents.filter(function(e){return !e.dead&&e.team===0&&f(e);}).map(function(e){return e.id;});};
  var cmd1=function(){var hq=hq0(),en=hq1(),sp=hq?spot('barracks',hq,50,140):null;
    if(sp)cmd0({c:'bd',t:'barracks',x:sp[0],z:sp[1]});
    var us=ids0(function(e){return !e.b&&e.type!=='harv'&&e.type!=='scout';});if(us.length&&en)cmd0({c:'am',ids:us,x:en.x,z:en.z});
    D.log.push('5 s: útok '+us.length+' jednotek, kasárna '+(sp?'postavena':'bez místa'));};
  var cmd2=function(){var hq=hq0();
    cmd0({c:'tr',t:'soldier'});cmd0({c:'tr',t:'soldier'});   // bez ids: budovu vybere execCmd deterministicky
    var us=ids0(function(e){return !e.b&&e.type!=='harv';});if(us.length&&hq)cmd0({c:'mv',ids:us,x:hq.x+60,z:hq.z+60});
    D.log.push('40 s: ústup '+us.length+' jednotek, výroba pěšáků');};
  var mkSilo=function(){var hq=hq0(),sp=hq?spot('silo',hq,40,160):null;
    if(sp){D.silo=spawn('silo',0,sp[0],sp[1]);D.silo.cdN=0;D.silo.cdS=0;}D.log.push('8 s: silo '+(sp?'postaveno':'bez místa'));};
  var mkHeroes=function(){var hq=hq0(),en=hq1();
    if(hq&&!HERO[0].rec){var q=findFree(hq.x+26,hq.z+30,4,80);spawn('hero',0,q[0],q[1]);}
    if(hq&&!HERO[1].rec){var q1=findFree(hq.x+90,hq.z+90,4,80);spawn('hero',1,q1[0],q1[1]);}
    heroXP(0,5000);heroXP(1,5000);heroAISpend(0);heroAISpend(1);cov.heroes=(heroOf(0)?1:0)+(heroOf(1)?2:0);
    D.log.push('10 s: hrdinové (hráč '+(heroOf(0)?'ano':'ne')+', nepřítel '+(heroOf(1)?'ano':'ne')+')');};
  var nearestFoe=function(e){var b=null,bd=1e18;ents.forEach(function(u){if(u.dead||u.team===e.team||u.osm)return;var d=Math.hypot(u.x-e.x,u.z-e.z);if(d<bd){bd=d;b=u;}});return b;};
  var castHero=function(){var e=heroOf(0);if(!e)return;var f=nearestFoe(e),x=f?f.x:e.x+25,z=f?f.z:e.z+25;for(var i=0;i<3;i++)cmd0({c:'hc',i:i,x:x,z:z});};
  var cmd3=function(){var sc=ents.find(function(e){return !e.dead&&e.team===0&&!e.b&&e.def.dmg&&e.type!=='soldier';}),f=sc?nearestFoe(sc):null;   // útok na cíl, stop, držet pozici
    if(sc&&f)cmd0({c:'at',ids:[sc.id],x:f.x,z:f.z,tid:f.id});
    var hv=ids0(function(e){return e.type==='soldier';}).slice(0,2);if(hv.length){cmd0({c:'st',ids:hv});cmd0({c:'hd',ids:hv});}
    D.log.push('60 s: '+(sc?sc.type:'nikdo')+' útočí na '+(f?f.type+'/'+f.team:'nic')+', '+hv.length+' pěšáci drží pozici');};
  var badCmds=function(){var en=hq1(),hq=hq0();   // neplatné povely se musí tiše zahodit (cizí jednotky, NaN, neznámý typ, mimo mapu, cizí silo)
    cmd0({c:'mv',ids:en?[en.id]:[],x:0,z:0});cmd0({c:'bd',t:'barracks',x:NaN,z:0});cmd0({c:'xx'});cmd0({c:'tr',t:'tank',ids:'a'});
    cmd0({c:'bd',t:'hq',x:hq?hq.x+80:0,z:hq?hq.z:0});cmd0({c:'mv',ids:[1,2],x:1e9,z:0});cmd0({c:'sl',id:en?en.id:0,k:'nuke',x:0,z:0});cmd0({c:'hg',n:7});cmd0({c:'ht',n:{}});cmd0(null);};
  var fireS=function(kind){var s=D.silo,en=hq1(),me=hq0();if(!s||s.dead||!en||!me)return;
    var dx=me.x-en.x,dz=me.z-en.z,d=Math.hypot(dx,dz)||1,off=kind==='nuke'?260:120;   // mimo velitelství nepřítele, ať bitva nekončí vítězstvím
    cmd0({c:'sl',id:s.id,k:kind,x:en.x+dx/d*off,z:en.z+dz/d*off});};
  var evr=function(tk,st,per){return tk>=st*30&&(tk-st*30)%(per*30)===0;};
  // ---- nové jednotky fáze 10 (mech, medic, engi, sniper, apc): spawn 70 s, povely 72-100 s; send(c) = povel týmu t (issueCmd / cmdPush) ----
  D.sup={};
  var supPlan=function(t,tk,send){var hq=ents.find(function(e){return !e.dead&&e.team===t&&e.type==='hq';});if(!hq)return;
    var sg=t?-1:1,S=D.sup[t]||(D.sup[t]={}),live=function(e){return e&&!e.dead;},put=function(ty,tm,x,z){var q=findFree(x,z,4,90);return q?spawn(ty,tm,q[0],q[1]):null;};
    if(tk===70*30){var bx=hq.x+sg*70,bz=hq.z+sg*30;
      S.mech=put('mech',t,bx,bz);S.medic=put('medic',t,bx+20,bz);S.engi=put('engi',t,bx+40,bz);S.sniper=put('sniper',t,bx,bz+30);S.apc=put('apc',t,bx+30,bz+40);
      S.tank=put('tank',t,bx-20,bz+20);if(S.tank){S.tank.hp=40;S.tank.hold=true;}
      S.inf=[];for(var i=0;i<4;i++){var u=put(i%2?'rocket':'soldier',t,bx+50+i*5,bz+60);if(u){u.hp=12+i*3;S.inf.push(u);}}
      var bl=ents.find(function(e){return !e.dead&&e.team===t&&e.b&&e.type!=='hq'&&e.type!=='silo';});if(bl){bl.hp=Math.max(10,bl.maxhp-400);S.bld=bl;}
      if(S.sniper){S.decoy=put('soldier',1-t,S.sniper.x+(sg>0?200:-200),S.sniper.z);if(S.decoy)S.decoy.hold=true;}
      D.log.push('70 s: nové jednotky týmu '+t+' ('+['mech','medic','engi','sniper','apc'].filter(function(k){return S[k];}).length+'/5)');}
    if(tk===72*30){if(live(S.engi)&&live(S.bld))send({c:'at',ids:[S.engi.id],tid:S.bld.id,x:S.bld.x,z:S.bld.z});
      if(live(S.mech)&&live(S.tank))send({c:'at',ids:[S.mech.id],tid:S.tank.id,x:S.tank.x,z:S.tank.z});
      if(live(S.sniper)&&live(S.decoy))send({c:'at',ids:[S.sniper.id],tid:S.decoy.id,x:S.decoy.x,z:S.decoy.z});
      if(live(S.apc)){var ii=(S.inf||[]).filter(live).map(function(e){return e.id;});if(ii.length)send({c:'ld',ids:ii,tid:S.apc.id});}
      send({c:'tr',t:'medic'});send({c:'tr',t:'engi'});}
    if(tk===85*30&&live(S.apc))send({c:'ul',ids:[S.apc.id]});
    if(tk===90*30&&live(S.apc)){var near=ents.filter(function(e){return !e.dead&&e.team===t&&!e.hero&&(e.type==='soldier'||e.type==='rocket')&&Math.hypot(e.x-S.apc.x,e.z-S.apc.z)<40;}).map(function(e){return e.id;}).slice(0,3);
      if(near.length)send({c:'ld',ids:near,tid:S.apc.id});}
    if(tk===105*30&&live(S.apc)&&S.apc.cargo.length){damage(S.apc,1e5,null);D.log.push('105 s: APC týmu '+t+' zničen s posádkou');}};
  var hook=function(){
    var tk=Math.round(time*30);
    if(tk===5*30)cmd1();if(tk===8*30)mkSilo();if(tk===10*30)mkHeroes();if(tk===40*30)cmd2();if(tk===60*30)cmd3();if(tk===30*30)badCmds();
    if(D.me&&!D.mp&&tk===50*30){setME(1);cov.meSw++;}if(D.me&&!D.mp&&tk===170*30){setME(0);cov.meSw++;}   // jen běh B: přepnutí pohledu nesmí změnit simulaci
    supPlan(0,tk,cmd0);
    envEv(tk);
    D.check.forEach(function(c){if(!(c in D.cp)&&tk>=Math.round(c*30))D.cp[c]=fp();});
    if(tk>=END)D.fin=1;
  };
  var envEv=function(tk){
    if(evr(tk,8,30)&&nextWorm>3)nextWorm=3;
    if(evr(tk,15,20)&&WX.target===0&&WX.rt===0&&WX.dt===0&&WX.next>1){var wk=D.wxN=(D.wxN||0)+1;   // střídavě: 1. vynucená bouře (dřív náhodný druh, bouře s pravděpodobností 0,45 → pokrytí záviselo na štěstí), vynucené sucho, vynucený déšť, dál náhodný druh
      if(wk%3===0){WX.rt=1;WX.left=70;WX.wx=.6;WX.wz=.8;}else if(wk%3===2){WX.dt=1;WX.left=40;WX.wx=.6;WX.wz=.8;}else if(wk===1){WX.target=1;WX.left=55;WX.wx=.6;WX.wz=.8;}else WX.next=1;}
    if(!D.mp){if(evr(tk,15,30))castHero();
    if(evr(tk,20,25))fireS('salvo');
    if(tk===100*30)fireS('nuke');}
    if(WX.target)cov.wxS++;if(WX.rt)cov.wxR++;if(WX.dt)cov.wxD++;cov.flood=Math.max(cov.flood,R4(WX.flood));cov.mis=Math.max(cov.mis,MIS.length);
    if(worm.on&&!wasWorm)cov.worm++;wasWorm=!!worm.on;
  };
  // ---- běh 1v1 dvou lidí (HUMAN=[true,true,false]): oba týmy dostávají skriptované povely; tým 0 přes issueCmd, tým 1 přes cmdPush(1,tick,cmd) ----
  var cmdT=function(t,c){if(t===0)cmd0(c);else cmdPush(t,tickNo+1,c);cov['p'+t]=(cov['p'+t]||0)+1;};
  var hqT=function(t){return ents.find(function(e){return !e.dead&&e.team===t&&e.type==='hq';});};
  var unitsT=function(t,f){return ents.filter(function(e){return !e.dead&&e.team===t&&!e.b&&f(e);}).map(function(e){return e.id;});};
  var foeOf=function(e){var b=null,bd=1e18;ents.forEach(function(u){if(u.dead||u.team===e.team||u.osm)return;var d=Math.hypot(u.x-e.x,u.z-e.z);if(d<bd){bd=d;b=u;}});return b;};
  var AIPREFT=['A1','B1','C1','A2','A3','A4','B2','C2','A5','B3','C3','B4','C4','B5','C5'];
  D.silos={};
  var mpPlan=function(tk){
    var t,h0=hqT(0),h1=hqT(1);if(!h0||!h1)return;
    var mx=(h0.x+h1.x)/2,mz=(h0.z+h1.z)/2;
    for(t=0;t<2;t++){var hq=hqT(t),fo=hqT(1-t);
      if(tk===5*30){var sp=spot('barracks',hq,50,140,t);if(sp){cmdT(t,{c:'bd',t:'barracks',x:sp[0],z:sp[1]});cov['bdSpot'+t]=1;}
        var us=unitsT(t,function(e){return e.type!=='harv'&&e.type!=='scout';});if(us.length)cmdT(t,{c:'am',ids:us,x:mx+(t?25:-25),z:mz});}
      if(tk===8*30){var ss=spot('silo',hq,40,160,t);if(ss){var s=spawn('silo',t,ss[0],ss[1]);s.cdN=0;s.cdS=0;D.silos[t]=s;cov['silo'+t]=1;}}
      if(tk===10*30){if(!HERO[t].rec){var q=findFree(hq.x+(t?-26:26),hq.z+30,4,80);spawn('hero',t,q[0],q[1]);}
        heroXP(t,5000);AIPREFT.forEach(function(id){cmdT(t,{c:'ht',n:id});});for(var g=0;g<3;g++)cmdT(t,{c:'hg',n:1+g});cov.heroes=(heroOf(0)?1:0)+(heroOf(1)?2:0);}
      if(tk===30*30){var f0=unitsT(1-t,function(){return true;});
        cmdT(t,{c:'mv',ids:f0.slice(0,3),x:0,z:0});cmdT(t,{c:'bd',t:'barracks',x:NaN,z:0});cmdT(t,{c:'xx'});cmdT(t,{c:'tr',t:'tank',ids:'a'});
        cmdT(t,{c:'bd',t:'hq',x:hq.x+80,z:hq.z});cmdT(t,{c:'mv',ids:[1,2],x:1e9,z:0});cmdT(t,{c:'sl',id:fo.id,k:'nuke',x:0,z:0});cmdT(t,{c:'hg',n:7});cmdT(t,{c:'ht',n:{}});cmdT(t,null);
        var ux=fo.x+(fo.x>hq.x?60:-60),uz=fo.z+60;   // stavba na místě, které tým t ještě nezná (mlha): musí se zahodit
        var ik=fogIdx(ux,uz);if(ik>=0&&!EXPS[t][ik]&&!validSpot(t,'barracks',ux,uz))cov['fogBad'+t]=1;cmdT(t,{c:'bd',t:'barracks',x:ux,z:uz});}
      if(tk===40*30){cmdT(t,{c:'tr',t:'soldier'});cmdT(t,{c:'tr',t:'soldier'});
        var ur=unitsT(t,function(e){return e.type!=='harv';});if(ur.length)cmdT(t,{c:'mv',ids:ur,x:hq.x+(t?-60:60),z:hq.z+60});}
      if(tk===60*30){var sc=ents.find(function(e){return !e.dead&&e.team===t&&!e.b&&e.def.dmg&&e.type!=='soldier';}),fe=sc?foeOf(sc):null;
        if(fe)cmdT(t,{c:'at',ids:[sc.id],x:fe.x,z:fe.z,tid:fe.id});
        var hv=unitsT(t,function(e){return e.type==='soldier';}).slice(0,2);if(hv.length){cmdT(t,{c:'st',ids:hv});cmdT(t,{c:'hd',ids:hv});}}
      if(evr(tk,15,30)){var he=heroOf(t);if(he){var ff=foeOf(he),hx=ff?ff.x:he.x+25,hz=ff?ff.z:he.z+25;for(var i=0;i<3;i++)cmdT(t,{c:'hc',i:i,x:hx,z:hz});}}
      var sl=D.silos[t];
      if(sl&&!sl.dead&&(evr(tk,20,25)||tk===(t?110:100)*30)){var nuke=tk===(t?110:100)*30,dx=hq.x-fo.x,dz=hq.z-fo.z,d=Math.hypot(dx,dz)||1,off=nuke?260:120;
        cmdT(t,{c:'sl',id:sl.id,k:nuke?'nuke':'salvo',x:fo.x+dx/d*off,z:fo.z+dz/d*off});}
    }
    if(tk%30===0&&tk>=30*3){var v1=0,v0=0;for(var k=0;k<VISS[1].length;k++){if(VISS[1][k])v1++;if(VISS[0][k])v0++;}
      cov.vis1max=Math.max(cov.vis1max||0,v1);cov.vis1min=Math.min(cov.vis1min===undefined?1e9:cov.vis1min,v1);cov.vis0min=Math.min(cov.vis0min===undefined?1e9:cov.vis0min,v0);}
  };
  var hookMP=function(){var tk=Math.round(time*30);mpPlan(tk);supPlan(0,tk,function(c){cmdT(0,c);});supPlan(1,tk,function(c){cmdT(1,c);});envEv(tk);
    D.check.forEach(function(c){if(!(c in D.cp)&&tk>=Math.round(c*30))D.cp[c]=fp();});
    if(tk>=END)D.fin=1;};
  if(D.mp){HUMAN[1]=true;if(D.me)setME(1);}
  var os=simTick;simTick=function(dt){os(dt);if(state!=='play'){if(!D.fin){D.check.forEach(function(c){if(!(c in D.cp))D.cp[c]=fp();});D.log.push('konec hry '+R3(time)+' s: '+state);D.fin=1;}return;}if(!D.fin)(D.mp?hookMP:hook)();};
},1),"""
smoke.EXTRA += DRIVER
if '--render' not in sys.argv:   # softwarové WebGL v Dockeru by 7 200 snímků nestihlo; vykreslení simulaci neovlivňuje
    smoke.EXTRA += "__noRender:(renderFrame=function(){},1),"
from smoke import BASE, ROOT, TEST, serve
from playwright.sync_api import sync_playwright

SEED = smoke.SEED
SECS = float(sys.argv[sys.argv.index('--secs') + 1]) if '--secs' in sys.argv else 300.0
SAME = '--same' in sys.argv
CLOCK = os.path.join(ROOT, 'tools', 'trailer', 'clock.js')
CHECK = [1, 3, 10, 30, 60, 90, 150, 200, SECS]
CHECK = sorted(set(c for c in CHECK if c <= SECS))
MPSECS = float(sys.argv[sys.argv.index('--mp-secs') + 1]) if '--mp-secs' in sys.argv else 300.0
CHECK_MP = sorted(set(c for c in [1, 3, 10, 30, 60, 90, 120, 150, MPSECS] if c <= MPSECS))
NOMP = '--no-mp' in sys.argv
MPONLY = '--mp-only' in sys.argv
# náhrada Math.random ze semínka (stejná jako SEED_JS ve smoke) + window.__seed pro přenastavení těsně před startem hry
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % SEED)

errs = []
COV = {}
# co musí běh skutečně vyzkoušet (jinak je test neplatný); jen pro výchozí délku
COVNEED = {'salva': lambda c: c['salvo'] > 0, 'atomovka': lambda c: c['nuke'] > 0, 'schopnosti hrdiny hráče': lambda c: c['hc0'] > 0,
           'heroAI': lambda c: c['hai'] > 0, 'červ': lambda c: c['worm'] > 0, 'bouře': lambda c: c['wxS'] > 0, 'déšť': lambda c: c['wxR'] > 0, 'sucho': lambda c: c['wxD'] > 0, 'záplava': lambda c: c['flood'] > 0,
           'hrdinové': lambda c: c['heroes'] == 3, 'rakety': lambda c: c['mis'] > 0,
           # povely přes issueCmd → execCmd (fáze 8, úkol 4): každý typ aspoň jednou proveden, neplatné zahozeny
           'povely mv/am/at/st/hd/bd/tr/hc/sl': lambda c: all(c.get('c_' + k, 0) > 0 for k in ('mv', 'am', 'at', 'st', 'hd', 'bd', 'tr', 'hc', 'sl')),
           'nové jednotky (ld/ul, nástup, výsadek, zničení APC, opravy, léčení, odstřelovač)': lambda c: all(c.get('c_' + k, 0) > 0 for k in ('ld', 'ul')) and c['stow'] > 0 and c['unload'] > 0 and c['unloadKill'] > 0
                  and c.get('heal_mechU', 0) > 0 and c.get('heal_medicU', 0) > 0 and c.get('heal_engiB', 0) > 0 and c['snipe'] > 0,
           'zahozené neplatné povely': lambda c: c['bad'] >= 10}

BATCH_JS = """([dt,cps])=>{
  const g=window.__game,D=window.__det;
  for(let i=0;i<cps&&!D.fin;i++)window.__pump(dt);
  return {t:g.time,fin:!!D.fin,state:g.state};
}"""


def pump(pg, n=1, dt=1000 / 30):
    pg.evaluate('([n,dt])=>{for(let i=0;i<n;i++)window.__pump(dt)}', [n, dt])


def wait_pump(pg, expr, max_s=240, dt=1000 / 30):
    end = _time.time() + max_s
    while _time.time() < end:
        pump(pg, 1, dt)
        try:
            if pg.evaluate('()=>!!(' + expr + ')'):
                return
        except Exception:
            pass
        pg.wait_for_timeout(300)
        if any('pageerror' in x for x in errs):
            break
    print('chyby v konzoli:', errs[:5])
    raise TimeoutError(expr)


def play(b, name, dt, q, me=0, mp=False):
    ctx = b.new_context(viewport={'width': 480, 'height': 300}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script(path=CLOCK)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}" % q)
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('%s pageerror: %s %s' % (name, e, (getattr(e, 'stack', '') or '')[:400])))
    pg.on('console', lambda m: errs.append('%s console.error: %s' % (name, m.text)) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    t0 = _time.time()
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_pump(pg, "document.getElementById('go')&&document.getElementById('go').disabled===false")
    # asynchronní glTF modely a textury se načtou před startem (jinak by se vzhled a výška budov mezi běhy lišily)
    wait_pump(pg, "Object.keys(window.__unitGlb||{}).length>0&&Object.values(window.__unitGlb||{}).every(v=>v!=='loading')&&Object.values(window.__natGlb||{}).every(v=>v!=='loading')&&Object.values(window.__envGlb||{}).every(v=>v!=='loading')&&Object.values(window.__propsGlb||{}).every(v=>v!=='loading')", 400)
    pump(pg, 30, 1000 / 30)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;window.__det={cp:{},check:%s,log:[],fin:0,me:%d,mp:%s};window.__detInstall(window.__det,%s);document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}" % (SEED, SEED, json.dumps(CHECK_MP if mp else CHECK), me, 'true' if mp else 'false', MPSECS if mp else SECS))
    wait_pump(pg, "window.__game&&window.__game.state==='play'&&window.__game.ents.length>5", 120)
    if mp:
        print('  [%s] HUMAN=%s ME=%s' % (name, pg.evaluate('()=>JSON.stringify(window.__game.HUMAN)'), pg.evaluate('()=>window.__game.ME')))
    print('  [%s] start hry po %.0f s, q=%s, dt=%.2f ms' % (name, _time.time() - t0, q, dt))
    t1 = _time.time(); last = -1  # last: poslední vypsaný 20s úsek (jen průběh)
    while True:
        r = pg.evaluate(BATCH_JS, [dt, 600])
        if int(r['t']) // 20 != last:
            last = int(r['t']) // 20
            print('  [%s] herní čas %.1f s (%.0f s reálně)' % (name, r['t'], _time.time() - t1))
        if r['fin']:
            break
    out = pg.evaluate("()=>({cp:window.__det.cp,log:window.__det.log,cov:window.__det.cov})")
    COV[name] = out['cov']
    print('  [%s] hotovo za %.0f s reálně, herní čas %.3f, stav %s; %s' % (name, _time.time() - t0, r['t'], r['state'], '; '.join(out['log'])))
    ctx.close()
    return out['cp']


def h(fp):
    return hashlib.sha256(json.dumps(fp, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def compare(ca, cb):
    """Vrátí True při shodě; vypíše první rozdíly."""
    same = True
    keys = sorted(set(ca) | set(cb), key=lambda k: float(k))
    for k in keys:
        a, b = ca.get(k), cb.get(k)
        if a is None or b is None:
            print('kontrolní bod %s s: chybí v běhu %s' % (k, 'A' if a is None else 'B')); same = False; continue
        ha, hb = h(a), h(b)
        print('kontrolní bod %5s s: A %s  B %s  %s' % (k, ha[:16], hb[:16], 'SHODA' if ha == hb else 'ROZDÍL'))
        if ha != hb:
            same = False
    first = next((k for k in keys if ca.get(k) is not None and cb.get(k) is not None and h(ca[k]) != h(cb[k])), None)
    if first is None:
        return same
    a, b = ca[first], cb[first]
    print('\nPrvní rozdíl při kontrolním bodu %s s (herní čas A %s, B %s):' % (first, a['time'], b['time']))
    for key in ('time', 'credits', 'water', 'fuel', 'bdest', 'deadEnts', 'state', 'wx', 'fields', 'sectors', 'hero', 'mis', 'worm', 'vis'):
        if a[key] != b[key]:
            print('  %-9s A=%s  B=%s' % (key, a[key], b[key]))
    ra, rb = a['rows'], b['rows']
    print('  počet živých entit: A=%d  B=%d' % (len(ra), len(rb)))
    from collections import Counter
    sa, sb = Counter(tuple(r) for r in ra), Counter(tuple(r) for r in rb)
    only_a, only_b = sa - sb, sb - sa
    print('  entit s jiným otiskem: jen v A %d, jen v B %d (z %d)' % (sum(only_a.values()), sum(only_b.values()), max(len(ra), len(rb))))
    tc = Counter(r[1] + '/' + str(r[2]) for r in ra); tb = Counter(r[1] + '/' + str(r[2]) for r in rb)
    dt = {k: (tc.get(k, 0), tb.get(k, 0)) for k in set(tc) | set(tb) if tc.get(k, 0) != tb.get(k, 0)}
    if dt:
        print('  počty podle typ/tým (A, B):', dt)
    shown = 0
    for i in range(min(len(ra), len(rb))):
        if ra[i] != rb[i]:
            print('  první rozdílná entita v seřazeném seznamu, index %d:\n    A %s\n    B %s' % (i, ra[i], rb[i])); shown += 1
            if shown >= 3:
                break
    # největší odchylka polohy u entit stejného typu a týmu (seřazené podle x, z se nepáruje spolehlivě, proto nejbližší soused)
    mx = 0.0
    for r in only_a:
        c = [x for x in only_b if x[1] == r[1] and x[2] == r[2]]
        if c:
            mx = max(mx, min(((r[3] - x[3]) ** 2 + (r[4] - x[4]) ** 2) ** .5 for x in c))
    print('  největší vzdálenost entity A od nejbližší stejného typu v B (jen rozdílné entity): %.2f m' % mx)
    last = keys[-1]
    if last != first and ca.get(last) and cb.get(last):
        a, b = ca[last], cb[last]
        print('\nKonečný stav (%s s): živých entit A=%d B=%d, credits A=%s B=%s, water A=%s B=%s, fuel A=%s B=%s, zničených budov A=%s B=%s'
              % (last, len(a['rows']), len(b['rows']), a['credits'], b['credits'], a['water'], b['water'], a['fuel'], b['fuel'], a['bdest'], b['bdest']))
        ta = Counter(r[1] + '/' + str(r[2]) for r in a['rows']); tb2 = Counter(r[1] + '/' + str(r[2]) for r in b['rows'])
        print('  počty typ/tým A:', dict(sorted(ta.items())))
        print('  počty typ/tým B:', dict(sorted(tb2.items())))
    return False


def mp_missing():
    """Co běhy C/D nevyzkoušely (test 1v1 dvou lidí je jinak neplatný)."""
    miss = []
    for n in ('C', 'D'):
        c = COV.get(n)
        if c is None:
            continue
        for t in (0, 1):
            for k in ('mv', 'am', 'at', 'st', 'hd', 'bd', 'tr', 'hc', 'sl', 'ht', 'hg'):
                if c.get('t%d_%s' % (t, k), 0) <= 0:
                    miss.append('%s: tým %d povel %s neprovedl' % (n, t, k))
            if c.get('bad%d' % t, 0) < 8:
                miss.append('%s: tým %d zahodil jen %d neplatných povelů' % (n, t, c.get('bad%d' % t, 0)))
            if not c.get('bdSpot%d' % t):
                miss.append('%s: tým %d nenašel místo pro kasárna (validSpot/EXPS)' % (n, t))
            if not c.get('silo%d' % t):
                miss.append('%s: tým %d nepostavil silo' % (n, t))
            if not c.get('fogBad%d' % t):
                miss.append('%s: stavba v neprozkoumaném místě pro tým %d nebyla odmítnuta' % (n, t))
        for k in ('ld', 'ul'):
            if c.get('t%d_%s' % (0, k), 0) <= 0 or c.get('t%d_%s' % (1, k), 0) <= 0:
                miss.append('%s: povel %s nebyl proveden oběma týmy' % (n, k))
        for k in ('stow', 'unload', 'unloadKill', 'snipe', 'heal_mechU', 'heal_medicU', 'heal_engiB'):
            if not c.get(k, 0) > 0:
                miss.append('%s: nové jednotky bez pokrytí %s' % (n, k))
        if c.get('heroes') != 3:
            miss.append('%s: hrdinové %s' % (n, c.get('heroes')))
        if not c.get('vis1min', 0) > 0 or not c.get('vis0min', 0) > 0:
            miss.append('%s: VISS prázdné (tým 1 min %s, tým 0 min %s)' % (n, c.get('vis1min'), c.get('vis0min')))
        if not (c.get('salvo', 0) > 0 and c.get('nuke', 0) > 0):
            miss.append('%s: silo (salvo %s, nuke %s)' % (n, c.get('salvo'), c.get('nuke')))
    return miss


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ca = cb = cc = cd = None
        if not MPONLY:
            if SAME:
                print('Režim --same: dva běhy se stejnou kadencí (60 fps) a kvalitou (high), semínko %d, %.0f s' % (SEED, SECS))
                ca = play(b, 'A', 1000 / 60, 'high')
                cb = play(b, 'A2', 1000 / 60, 'high')
            else:
                print('A: 60 fps, q=high  x  B: 30 fps, q=low, semínko %d, %.0f s' % (SEED, SECS))
                ca = play(b, 'A', 1000 / 60, 'high')
                cb = play(b, 'B', 1000 / 30, 'low', me=1)   # B navíc přepne pohled ME=1 (50 s) a zpět (170 s)
        if not NOMP:
            print('C: 1v1 dva lidé HUMAN=[true,true,false], 60 fps, q=high, ME=0  x  D: 30 fps, q=low, ME=1, %.0f s' % MPSECS)
            cc = play(b, 'C', 1000 / 60, 'high', me=0, mp=True)
            cd = play(b, 'D', 1000 / 30, 'low', me=1, mp=True)
        b.close()
    print()
    for n, c in COV.items():
        print('pokrytí [%s]: %s' % (n, ', '.join('%s=%s' % kv for kv in sorted(c.items()))))
    ab = {k: v for k, v in COV.items() if k in ('A', 'B', 'A2')}
    miss = sorted(set(k for c in ab.values() for k, need in COVNEED.items() if not need(c)))
    if not SAME and not MPONLY and SECS >= 250 and COV.get('B', {}).get('meSw') != 2:
        miss.append('přepnutí ME v běhu B')
    same = True
    if ca is not None:
        same = compare(ca, cb)
    mmiss = mp_missing() if not NOMP else []
    same2 = True
    if cc is not None:
        print('\n--- 1v1 dva lidé: C (ME=0, 60 fps, high) x D (ME=1, 30 fps, low); v tabulce A=C, B=D ---')
        same2 = compare(cc, cd)
    print('chyby v konzoli:', errs[:5])
    if errs:
        print('VÝSLEDEK: SELHALO (chyba v konzoli, test je neplatný)'); sys.exit(2)
    if miss and SECS >= 250 and not MPONLY:
        print('VÝSLEDEK: SELHALO (test je neplatný, nevynuceno: %s)' % ', '.join(miss)); sys.exit(2)
    if mmiss and MPSECS >= 110:
        print('VÝSLEDEK: SELHALO (běhy C/D neplatné: %s)' % '; '.join(mmiss)); sys.exit(2)
    ok = same and same2
    print('VÝSLEDEK:', 'OK, stavy se shodují (A/B%s)' % ('' if NOMP else ' i C/D') if ok else 'SELHALO, stavy se rozcházejí (A/B %s, C/D %s)' % ('ano' if same else 'NE', 'ano' if same2 else 'NE'))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
