'use strict';
// Pražská poušť (beta2) – jádro hry, část 42-strateg: strategické tažení „Bitva o Prahu“ na Mapě Prahy (57 městských částí = sektory).
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// Plán: docs/beta2/PLAN-STRATEG.md (6a), data: data/strategy/{sectors,links,landmarks_zones}.json (beta2/data/strategy/README.md).
//
// Stav tažení (CAMP v tomto souboru = STRG.camp, ne kampaň misí z 96) je čistá data: {v, seed, rs (stav mulberry32), turn, nid, owner[57], armies[{id,fac,sec,str,max,moved}],
// res[3]{cukr,nabor,benzin,voda}, hired[], bridgesDown[], log[], end}. Frakce 0 = Pražský odboj (hráč), 1 = Syndikát, 2 = Pouštní klany. Sektor = index v sectors.json
// (seřazeno podle kódu MČ). Žádný Math.random: všechna náhoda (kostky bitev) jde z mulberry32 ve stavu (rs), takže stejné semínko + stejné povely = stejný průběh.
// Armáda stojí jen ve vlastním sektoru (přijde-li sektor o vlastníka, armáda v něm zanikla), v sektoru je nejvýš jedna armáda frakce (další se slévají).
// Hra tažení se nedotýká simulace bitvy (60/65) ani stateHash. Rozhraní pro část 6b: resolveAttack(atk, sec, 'auto'|'battle') + applyResult(atk, sec, r),
// setBridge(id, down), edgeInfo(fac, a, b) (silnice a mosty; mezi nesousedy ve vlastním území i metro a vzduch, příznak tram u tramvajové trati), vlastní příjem a bonusy v income().
// Stav 6b1 navíc: mu[3] a au[3] (kolikrát frakce v tahu použila metro a letecký přesun), out[] (vypadlé frakce), startSec (volný režim), armáda smí mít tr (po tramvaji ještě jeden tramvajový pohyb);
// bridgesDown se dá vyhodit akcí (blowBridge), dohled hráče visible(), bonusy dominant lmFx().
// Vizuál: barvy vlastníků jako jedna rastrová textura přes terén (W2.setTint, 1 uniform a 1 vzorek ve fragment shaderu terénu), hranice jako jedno LineSegments,
// značky a popisky na 2D plátně (hook W2.hooks.label), panel sektoru přes inspHTML (32-svet). Nic z toho se nekreslí mimo režim Tažení.
var STG_URL=/[#&]tazeni(?:&|$)/.test(location.hash);   // #mapa&tazeni: Mapa Prahy rovnou v režimu Tažení (init v 99-start hash maže, proto se čte hned)
var STRG=(function(){
  var api={ready:false,err:null,on:false,camp:null,loading:null};
  var FID=['odboj','syndikat','klany'],FN=['Pražský odboj','Syndikát','Pouštní klany'],FSH=['Odboj','Syndikát','Klany'],FCOL=[TCS[0],TCS[1],TCS[2]];
  var RK=['cukr','nabor','benzin','voda'],RN={cukr:'cukr',nabor:'nábor',benzin:'benzín',voda:'voda'},RIC={cukr:'cr',nabor:'pop',benzin:'fu',voda:'wa'};
  // herní čísla (ladění): příjem sektoru = score z dat, najmutí, útok, údržba, boj
  var RULES={
    incMul:{cukr:2,nabor:1,benzin:.5,voda:.5},   // příjem sektoru za tah: cukr = 2 × score, nábor = score, benzín a voda = ⌈score / 2⌉
    // dominanta v držení: + ⌊prestiž / 2⌋ cukru za tah (bonusy dominant podle kódu přidá 6b)
    hire:{cukr:14,nabor:6,voda:3},hireStr:8,armyMax:100,   // najmutí oddílu: +8 síly (nejvýš jednou za tah v sektoru, armáda do 100)
    atk:{benzin:3},                              // útok stojí benzín
    upBenzin:30,upVoda:50,upLoss:.1,             // údržba: ⌊síla / 30⌋ benzínu a ⌊síla / 50⌋ vody za tah; při nedostatku armády ztratí 10 %
    garBase:5,defPer:.03,defLm:.25,riverMal:.85, // posádka sektoru 5 + ⌊obrana / 2⌋ + ⌊0,4 × součet prestiže dominant⌋, násobek obrany 1 + 0,03 × obrana (+0,25 Vyšehrad), útok přes řeku ×0,85
    dice:.1,                                     // kostky ±10 % na každé straně
    weir:{benzin:6},weirMin:.05,floodTurns:3,floodInc:.5,floodAtk:.85,   // povodeň: otevřít jezy 6 benzínu, sektor s Q100 nad 5 %, 3 tahy pod vodou, příjem ×0,5, útok do vody ×0,85
    blow:{benzin:8},aiBlowRatio:1.5,             // vyhození mostu: 8 benzínu a akce armády v sektoru; AI ho vyhodí, když soused přes řeku má 1,5× její obranu
    metroCap:20,airRange:12000,                  // metro: armáda do 20 × kapacita linky (1–5); vrtulník z letiště do 12 km
    // AI: prvních 5 tahů jen mobilizace (najímá, neútočí), pak nejvýš 2 útoky za tah a frakci, útočí od odhadu 1,6
    btCred:20,btDist:1400,winLm:15,winSec:0,lmGar:.4,aiGrace:6,aiAtkMax:2,startRes:{cukr:40,nabor:20,benzin:6,voda:6},aiHires:3,aiRatio:1.6,logMax:40
  };
  api.RULES=RULES;api.FN=FN;api.FCOL=FCOL;
  var D=null,SEC=[],IDX={},BR={},MS={},LM=[],NS=0,HRAD=-1,BB=null;   // data
  var CAMP=null,ver=0;   // CAMP = stav; ver = čítač změn (překreslení UI a rastru)
  // ---------- generátor ----------
  function rndOf(C){var a=(C.rs=(C.rs+0x6D2B79F5)>>>0),t=a;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;}
  function rnd(){return rndOf(CAMP);}
  // ---------- data ----------
  function load(){
    if(api.loading)return api.loading;
    var B='data/strategy/';
    api.loading=Promise.all(['sectors','links','landmarks_zones'].map(function(n){return fetch(B+n+'.json').then(function(r){if(!r.ok)throw new Error(n+' HTTP '+r.status);return r.json();});}))
      .then(function(a){prep(a[0],a[1],a[2]);api.ready=true;return api;})
      .catch(function(e){api.err=String(e&&e.message||e);api.loading=null;console.warn('Tažení: data se nenačetla:',api.err);throw e;});
    return api.loading;
  }
  function prep(sd,ld,md){
    D={sectors:sd,links:ld,landmarks:md};SEC=sd.sectors;NS=SEC.length;IDX={};
    var i,k;
    for(i=0;i<NS;i++){IDX[SEC[i].id]=i;SEC[i].nb=[];SEC[i].lm=[];SEC[i].y=250;}
    var rk={};ld.roads.forEach(function(r){rk[r.a+'_'+r.b]=r;});
    for(i=0;i<NS;i++){var S=SEC[i];S.neighbors.forEach(function(n){var j=IDX[n.code];if(j===undefined)return;var a=Math.min(S.id,n.code),b=Math.max(S.id,n.code);S.nb.push({i:j,r:rk[a+'_'+b]||null,b:n.border_m});});S.nb.sort(function(p,q){return p.i-q.i;});}
    BR={};ld.bridges.forEach(function(b){BR[b.id]=b;});
    LM=md.landmarks.map(function(l){var j=IDX[l.sector];return {id:l.id,name:l.name,sec:j===undefined?-1:j,prestige:l.prestige,bonus:l.bonus};}).filter(function(l){return l.sec>=0;});
    LM.forEach(function(l){SEC[l.sec].lm.push(l);if(l.id==='prazsky_hrad')HRAD=l.sec;});
    // metro: stanice a úseky (zavřené úseky vynechány), úsek C přes Nuselský most patří k mostu; tramvaj: hrany mezi sousedy
    MS={};for(i=0;i<NS;i++){SEC[i].ms=[];SEC[i].tram=[];SEC[i].br=[];}
    ld.metro.stations.forEach(function(st){var j=IDX[st.sector];if(j===undefined||st.closed)return;var o={id:st.id,name:st.name,sec:j,adj:[]};MS[st.id]=o;SEC[j].ms.push(o);});
    ld.metro.links.forEach(function(q){if(q.closed)return;var a=MS[q.from_station],b=MS[q.to_station];if(!a||!b)return;
      var br=q.line==='C'&&((q.from_name==='Vyšehrad'&&q.to_name==='Pražského povstání')||(q.to_name==='Vyšehrad'&&q.from_name==='Pražského povstání'))?'nuselsky_most':null;
      a.adj.push({s:b,line:q.line,t:q.time_s,cap:q.capacity,br:br});b.adj.push({s:a,line:q.line,t:q.time_s,cap:q.capacity,br:br});});
    ld.tram.forEach(function(q){var a=IDX[q.a],b=IDX[q.b];if(a===undefined||b===undefined)return;SEC[a].tram.push({i:b,lines:q.lines});SEC[b].tram.push({i:a,lines:q.lines});});
    for(k in BR)BR[k].sectors.forEach(function(c){var j=IDX[c];if(j!==undefined&&SEC[j].br.indexOf(k)<0)SEC[j].br.push(k);});
    for(i=0;i<NS;i++)SEC[i].br.sort();
    var x0=1e9,z0=1e9,x1=-1e9,z1=-1e9;
    for(i=0;i<NS;i++){k=SEC[i].bbox;x0=Math.min(x0,k[0]);z0=Math.min(z0,k[1]);x1=Math.max(x1,k[2]);z1=Math.max(z1,k[3]);}
    BB=[x0-300,z0-300,x1+300,z1+300];
    api.sectors=SEC;api.landmarks=LM;api.bridges=BR;api.hrad=HRAD;api.bbox=BB;api.roads=ld.roads;api.attribution=sd.attribution;
  }
  function secOf(x,z){   // sektor, v jehož polygonu leží bod (−1 mimo)
    for(var i=0;i<NS;i++){var S=SEC[i],b=S.bbox;if(x<b[0]||x>b[2]||z<b[1]||z>b[3])continue;
      for(var p=0;p<S.polygons.length;p++){var rs=S.polygons[p],c=false;
        for(var r=0;r<rs.length;r++){var q=rs[r],n=q.length>>1;for(var a=0,bq=n-1;a<n;bq=a++){var xa=q[2*a],za=q[2*a+1],xb=q[2*bq],zb=q[2*bq+1];if((za>z)!==(zb>z)&&x<(xb-xa)*(z-za)/(zb-za)+xa)c=!c;}}
        if(c)return i;}}
    return -1;
  }
  // ---------- stav ----------
  function newState(seed,opt){
    opt=opt||{};seed=seed>>>0;
    var C={v:1,seed:seed,rs:seed,turn:1,nid:1,owner:[],armies:[],res:[],hired:[],bridgesDown:[],flood:[],mu:[0,0,0],au:[0,0,0],out:[],pending:null,log:[],end:null,mode:opt.free?'free':'camp'};
    var own=null;
    if(opt.free){var f=D.sectors.start.free[String(opt.free)];if(f&&f.owners&&f.owners.length===NS)own=f.owners;C.free=opt.free;}
    for(var i=0;i<NS;i++){var o=own?own[i]:D.sectors.start.campaign[String(SEC[i].id)];var f2=FID.indexOf(o);C.owner.push(f2<0?2:f2);}
    for(i=0;i<NS;i++){var s0=6+(SEC[i].score.nabor>>1);C.armies.push({id:C.nid++,fac:C.owner[i],sec:i,str:s0,max:s0,moved:false});}
    for(i=0;i<3;i++)C.res.push({cukr:RULES.startRes.cukr,nabor:RULES.startRes.nabor,benzin:RULES.startRes.benzin,voda:RULES.startRes.voda});
    if(opt.free){var mine=[];for(i=0;i<NS;i++)if(C.owner[i]===0)mine.push(i);   // výchozí sektor hráče ve volném režimu: náhodně ze semínka mezi sektory Odboje
      if(mine.length){C.startSec=mine[Math.floor(rndOf(C)*mine.length)];C.armies[C.startSec].str+=4;C.armies[C.startSec].max+=4;}}
    C.log.push('Tah 1: tažení začíná. Pražský odboj drží '+count(C,0)+' ze '+NS+' sektorů.');
    return C;
  }
  function newGame(seed,opt){CAMP=newState(seed,opt);api.camp=CAMP;say('Syndikát a klany se první tahy opevňují.');ver++;save();return CAMP;}
  function count(C,f){var n=0;for(var i=0;i<NS;i++)if(C.owner[i]===f)n++;return n;}
  function armyAt(sec,fac){for(var i=0;i<CAMP.armies.length;i++){var a=CAMP.armies[i];if(a.sec===sec&&(fac===undefined||a.fac===fac))return a;}return null;}
  function armyById(id){for(var i=0;i<CAMP.armies.length;i++)if(CAMP.armies[i].id===id)return CAMP.armies[i];return null;}
  function say(t){CAMP.log.push(t);if(CAMP.log.length>RULES.logMax)CAMP.log.splice(0,CAMP.log.length-RULES.logMax);}
  function totalStr(f){var n=0;for(var i=0;i<CAMP.armies.length;i++)if(CAMP.armies[i].fac===f)n+=CAMP.armies[i].str;return n;}
  // ---------- ekonomika ----------
  function floodOf(i){if(!CAMP||!CAMP.flood)return null;for(var k=0;k<CAMP.flood.length;k++)if(CAMP.flood[k].sec===i)return CAMP.flood[k];return null;}   // sektor pod vodou po otevření jezů
  function secIncome(i){var s=SEC[i].score,m=RULES.incMul,f=floodOf(i)?RULES.floodInc:1;return {cukr:Math.ceil(s.cukr*m.cukr*f),nabor:Math.ceil(s.nabor*m.nabor*f),benzin:Math.ceil(s.benzin*m.benzin*f),voda:Math.ceil(s.voda*m.voda*f)};}
  function lmHeld(f){var n=0;for(var i=0;i<LM.length;i++)if(CAMP.owner[LM[i].sec]===f)n++;return n;}
  // bonusy dominant podle bonus.code (držitel = vlastník sektoru dominanty)
  var BONT={radar:'odkryje celou mapu: vidíš síly armád všude',artillery:'+3 nábor za tah (Vítkov)',sugar_center:'+{c} cukru za tah (obchod v centru)',legitimacy:'+6 cukru za tah a všem armádám +1 obnova síly',
    research_recruit:'+2 nábor za tah (Václavské náměstí)',defense:'obrana sektoru +25 %',spotter:'dohled na sektory do 2 kroků od dominanty',bridge_ped:'pěchota přejde Vltavu u Karlova mostu i bez dalšího mostu',
    metro_c_link:'drží metro C přes údolí; po zničení Nuselského mostu linka C mezi Vyšehradem a Pražského povstání stojí',sniper:'dohled na sektory do 2 kroků od dominanty',
    logistics:'+1 přesun metrem za tah',morale:'+1 cukr za tah',heli:'armáda odsud se přesune vrtulníkem do vlastního sektoru do 12 km (1× za tah)',airbase:'armáda odsud se přesune letecky do vlastního sektoru do 12 km (1× za tah)'};
  function bonText(l){var c=l.bonus&&l.bonus.code;return (BONT[c]||l.bonus&&l.bonus.text||'').replace('{c}',2*(l.bonus&&l.bonus.strength||1));}
  function lmFx(f){
    var r={cukr:0,nabor:0,heal:0,metro:0,air:0,radar:false,spot:[],ped:false};
    for(var i=0;i<LM.length;i++){var l=LM[i];if(CAMP.owner[l.sec]!==f)continue;var c=l.bonus&&l.bonus.code,st=l.bonus&&l.bonus.strength||1;
      if(c==='radar')r.radar=true;else if(c==='artillery')r.nabor+=3;else if(c==='sugar_center')r.cukr+=2*st;else if(c==='legitimacy'){r.cukr+=6;r.heal+=1;}
      else if(c==='research_recruit')r.nabor+=2;else if(c==='spotter'||c==='sniper')r.spot.push(l.sec);else if(c==='logistics')r.metro+=1;else if(c==='morale')r.cukr+=1;
      else if(c==='heli'||c==='airbase')r.air+=1;else if(c==='bridge_ped')r.ped=true;}
    return r;
  }
  function income(f){
    var r={cukr:0,nabor:0,benzin:0,voda:0};
    for(var i=0;i<NS;i++)if(CAMP.owner[i]===f){var q=secIncome(i);for(var k=0;k<4;k++)r[RK[k]]+=q[RK[k]];}
    for(i=0;i<LM.length;i++)if(CAMP.owner[LM[i].sec]===f)r.cukr+=Math.floor(LM[i].prestige/2);
    var fx=lmFx(f);r.cukr+=fx.cukr;r.nabor+=fx.nabor;
    return r;
  }
  function upkeep(f){var t=totalStr(f);return {benzin:Math.floor(t/RULES.upBenzin),voda:Math.floor(t/RULES.upVoda)};}
  function addRes(f,q){for(var k=0;k<4;k++)CAMP.res[f][RK[k]]+=q[RK[k]]||0;}
  function afford(f,c){for(var k in c)if(CAMP.res[f][k]<c[k])return false;return true;}
  function pay(f,c){for(var k in c)CAMP.res[f][k]-=c[k];}
  function tramSupply(f,sec){for(var k=0;k<SEC[sec].tram.length;k++)if(CAMP.owner[SEC[sec].tram[k].i]===f)return true;return false;}   // tramvajová trať k vlastnímu sektoru = zásobování (+1 obnova)
  function heal(f){var h=0,fx=lmFx(f);for(var i=0;i<CAMP.armies.length;i++){var a=CAMP.armies[i];if(a.fac!==f||a.str>=a.max)continue;var l=SEC[a.sec].score.lecba,g=((l+1)>>1)+fx.heal+(tramSupply(f,a.sec)?1:0);a.str=Math.min(a.max,a.str+g);h++;}return h;}
  function payUpkeep(f){   // údržba na konci tahu frakce; nedostatek = armády slábnou
    var u=upkeep(f),short=false;
    ['benzin','voda'].forEach(function(k){if(CAMP.res[f][k]>=u[k])CAMP.res[f][k]-=u[k];else{CAMP.res[f][k]=0;short=true;}});
    if(short){for(var i=0;i<CAMP.armies.length;i++){var a=CAMP.armies[i];if(a.fac===f)a.str=Math.max(1,a.str-Math.ceil(a.str*RULES.upLoss));}say(FN[f]+': nedostatek benzínu nebo vody, armády slábnou.');}
  }
  // ---------- najmutí ----------
  function canHire(f,sec){
    if(CAMP.end)return {ok:false,reason:'Tažení skončilo.'};
    if(CAMP.pending)return {ok:false,reason:'Nedohraná bitva čeká na vyřízení.'};
    if(sec<0||sec>=NS||CAMP.owner[sec]!==f)return {ok:false,reason:'Najímat lze jen ve vlastním sektoru.'};
    if(CAMP.hired.indexOf(sec)>=0)return {ok:false,reason:'V tomto sektoru se už tento tah najímalo.'};
    var a=armyAt(sec,f);if(a&&a.str>=RULES.armyMax)return {ok:false,reason:'Armáda je na maximu síly.'};
    if(!afford(f,RULES.hire))return {ok:false,reason:'Nedostatek surovin (cukr '+RULES.hire.cukr+', nábor '+RULES.hire.nabor+', voda '+RULES.hire.voda+').'};
    return {ok:true};
  }
  function hire(f,sec){
    var c=canHire(f,sec);if(!c.ok)return c;
    pay(f,RULES.hire);CAMP.hired.push(sec);var a=armyAt(sec,f);
    if(a){a.str=Math.min(RULES.armyMax,a.str+RULES.hireStr);a.max=Math.min(RULES.armyMax,a.max+RULES.hireStr);}
    else{a={id:CAMP.nid++,fac:f,sec:sec,str:RULES.hireStr,max:RULES.hireStr,moved:false};CAMP.armies.push(a);}
    ver++;if(f===0)save();return {ok:true,army:a};
  }
  // ---------- pohyb ----------
  function bridgeUsable(f,id){var b=BR[id];if(!b||CAMP.bridgesDown.indexOf(id)>=0)return false;
    for(var i=0;i<b.sectors.length;i++){var j=IDX[b.sectors[i]];if(j!==undefined&&CAMP.owner[j]===f)return true;}return false;}
  // metro: nejkratší trasa mezi stanicemi sektorů a, b po úsecích, jejichž oba konce frakce drží (podzemí řeku neřeší); úsek C přes Nuselský most stojí se zničeným mostem
  function metroRoute(f,a,b){
    var A=SEC[a].ms,B=SEC[b].ms,i,k;if(!A.length||!B.length)return null;
    var dist={},prev={},done={};for(i=0;i<A.length;i++)dist[A[i].id]=0;
    for(;;){
      var u=null,ud=1e18;for(k in dist)if(!done[k]&&dist[k]<ud){ud=dist[k];u=k;}
      if(u===null)break;done[u]=1;var U=MS[u];
      for(i=0;i<U.adj.length;i++){var e=U.adj[i],v=e.s;
        if(CAMP.owner[v.sec]!==f||(e.br&&CAMP.bridgesDown.indexOf(e.br)>=0))continue;
        var nd=ud+e.t;if(dist[v.id]===undefined||nd<dist[v.id]){dist[v.id]=nd;prev[v.id]={u:u,e:e};}}
    }
    var best=null,bd=1e18;for(i=0;i<B.length;i++){var d=dist[B[i].id];if(d!==undefined&&d<bd){bd=d;best=B[i];}}
    if(!best)return null;
    var lines=[],cap=9,stops=0,cur=best.id,first=best.name;
    while(prev[cur]){var p=prev[cur];if(lines.indexOf(p.e.line)<0)lines.unshift(p.e.line);cap=Math.min(cap,p.e.cap||1);stops++;cur=p.u;first=MS[cur].name;}
    if(!stops)return null;
    return {lines:lines,from:first,to:best.name,stops:stops,time:bd,cap:cap,text:'metrem: '+lines.join('→')+' '+first+' → '+best.name};
  }
  function airSrc(sec){for(var i=0;i<SEC[sec].lm.length;i++){var c=SEC[sec].lm[i].bonus&&SEC[sec].lm[i].bonus.code;if(c==='heli'||c==='airbase')return true;}return false;}
  function tramEdge(a,b){for(var i=0;i<SEC[a].tram.length;i++)if(SEC[a].tram[i].i===b)return SEC[a].tram[i];return null;}
  function metroLimit(f){return 1+lmFx(f).metro;}
  function airLimit(f){return Math.min(1,lmFx(f).air);}
  // hrana mezi sektory a, b pro frakci f: {ok, reason, river, via (most), mode 'metro'|'air' (jen do vlastního sektoru), metro, tram}; silnice sousedům, přes Vltavu jen po mostě
  function edgeInfo(f,a,b){
    var nb=null,i,e=null;for(i=0;i<SEC[a].nb.length;i++)if(SEC[a].nb[i].i===b){nb=SEC[a].nb[i];break;}
    if(nb){
      var r=nb.r;
      if(!r||!r.river)e={ok:true,river:false};
      else{
        var list=(r.via_bridges||[]).concat(r.via_other||[]);
        if(lmFx(f).ped&&(SEC[a].lm.concat(SEC[b].lm)).some(function(l){return l.bonus&&l.bonus.code==='bridge_ped';}))list.push('karluv_most');
        for(i=0;i<list.length;i++)if(bridgeUsable(f,list[i])){e={ok:true,river:true,via:list[i]};break;}
        if(!e)e={ok:false,river:true,reason:list.length?'Přes Vltavu vede jen zničený nebo nedržený most.':'Mezi těmito sektory není přes Vltavu žádný most.'};
      }
      if(e.ok){e.tram=!!tramEdge(a,b);return e;}
    }
    if(CAMP.owner[a]===f&&CAMP.owner[b]===f){
      var m=metroRoute(f,a,b);if(m)return {ok:true,river:false,mode:'metro',metro:m};
      if(airSrc(a)&&Math.hypot(SEC[a].centroid[0]-SEC[b].centroid[0],SEC[a].centroid[1]-SEC[b].centroid[1])<=RULES.airRange)return {ok:true,river:false,mode:'air',km:Math.round(Math.hypot(SEC[a].centroid[0]-SEC[b].centroid[0],SEC[a].centroid[1]-SEC[b].centroid[1])/100)/10};
    }
    return nb?e:{ok:false,reason:'Sektory spolu nesousedí a nespojuje je metro ani letecká cesta.'};
  }
  function routeText(c){return c.mode==='metro'?c.metro.text:c.mode==='air'?'letecky ('+c.km+' km)':c.mode==='tram'?'tramvají (+1 pohyb)':'';}
  function canMove(armyId,to){
    var a=typeof armyId==='object'?armyId:armyById(armyId);
    if(!a)return {ok:false,reason:'Armáda neexistuje.'};
    if(CAMP.end)return {ok:false,reason:'Tažení skončilo.'};
    if(CAMP.pending)return {ok:false,reason:'Nedohraná bitva čeká na vyřízení.'};
    if(a.moved)return {ok:false,reason:'Armáda se už v tomto tahu hýbala.'};
    if(to<0||to>=NS||to===a.sec)return {ok:false,reason:'Neplatný cíl.'};
    var e=edgeInfo(a.fac,a.sec,to);if(!e.ok)return e;
    var att=CAMP.owner[to]!==a.fac;
    if(a.tr&&(att||!e.tram||e.mode))return {ok:false,reason:'Po tramvaji lze pokračovat jen další tramvajovou tratí do vlastního sektoru.'};
    if(att&&!afford(a.fac,RULES.atk))return {ok:false,reason:'Na útok chybí benzín ('+RULES.atk.benzin+').',attack:true,river:e.river};
    if(e.mode==='metro'){
      if(CAMP.mu[a.fac]>=metroLimit(a.fac))return {ok:false,reason:'Tento tah už frakce jednou použila metro.',mode:'metro'};
      if(a.str>e.metro.cap*RULES.metroCap)return {ok:false,reason:'Metro unese jen armádu do '+e.metro.cap*RULES.metroCap+' síly (kapacita linky '+e.metro.cap+').',mode:'metro'};
    }
    if(e.mode==='air'&&CAMP.au[a.fac]>=airLimit(a.fac))return {ok:false,reason:'Tento tah už frakce použila letecký přesun.',mode:'air'};
    return {ok:true,attack:att,river:e.river,via:e.via,mode:e.mode||(e.tram&&!att?'tram':'road'),metro:e.metro,km:e.km,tram:e.tram};
  }
  function move(armyId,to){
    var a=typeof armyId==='object'?armyId:armyById(armyId),c=canMove(a,to);if(!c.ok||c.attack)return c.ok?{ok:false,reason:'Cíl patří nepříteli: použij útok.'}:c;
    var from=a.sec,b=armyAt(to,a.fac),f=a.fac;
    var lost=0;
    if(c.mode==='metro')CAMP.mu[f]++;else if(c.mode==='air')CAMP.au[f]++;
    var tramFirst=c.mode==='tram'&&!a.tr;
    if(b){lost=Math.max(0,b.str+a.str-RULES.armyMax);b.str=Math.min(RULES.armyMax,b.str+a.str);b.max=Math.min(RULES.armyMax,b.max+a.max);b.moved=true;delete b.tr;CAMP.armies.splice(CAMP.armies.indexOf(a),1);a=b;}
    else{a.sec=to;if(tramFirst)a.tr=true;else{a.moved=true;delete a.tr;}}   // první přesun po tramvaji nechá armádě jeden další (tramvajový)
    ver++;if(f===0)save();return {ok:true,army:a,from:from,to:to,lost:lost,mode:c.mode,route:routeText(c)};
  }
  // ---------- mosty: vyhození ----------
  function canBlow(f,sec,id){
    if(CAMP.end)return {ok:false,reason:'Tažení skončilo.'};
    if(CAMP.pending)return {ok:false,reason:'Nedohraná bitva čeká na vyřízení.'};
    var b=BR[id];if(!b||SEC[sec].br.indexOf(id)<0)return {ok:false,reason:'Tento most k sektoru nepatří.'};
    if(CAMP.owner[sec]!==f)return {ok:false,reason:'Most lze vyhodit jen z vlastního sektoru.'};
    if(b.heritage)return {ok:false,reason:'Památku (Karlův most) nikdo nevyhazuje.'};
    if(CAMP.bridgesDown.indexOf(id)>=0)return {ok:false,reason:'Most je už zničený.'};
    var a=armyAt(sec,f);if(!a)return {ok:false,reason:'V sektoru není armáda, která by nálož položila.'};
    if(a.moved)return {ok:false,reason:'Armáda se už v tomto tahu hýbala.'};
    if(!afford(f,RULES.blow))return {ok:false,reason:'Na nálože chybí benzín ('+RULES.blow.benzin+').'};
    return {ok:true};
  }
  function blowBridge(f,sec,id){
    var c=canBlow(f,sec,id);if(!c.ok)return c;
    pay(f,RULES.blow);armyAt(sec,f).moved=true;CAMP.bridgesDown.push(id);CAMP.bridgesDown.sort();
    say('Tah '+CAMP.turn+': '+FN[f]+' vyhodil most '+BR[id].name+' ('+(SEC[sec].short||SEC[sec].name)+').');
    ver++;if(f===0)save();return {ok:true,id:id};
  }
  // ---------- povodeň: otevřít jezy ----------
  function weirSrc(f){   // nepoužitá armáda ve vlastním sektoru s říční nivou (Q20 nad 2 %): hlídá jezy nad městem
    for(var i=0;i<CAMP.armies.length;i++){var a=CAMP.armies[i];if(a.fac===f&&!a.moved&&CAMP.owner[a.sec]===f&&SEC[a.sec].fl&&SEC[a.sec].fl.q20>.02)return a;}
    return null;
  }
  function canWeir(f,sec){
    if(CAMP.end)return {ok:false,reason:'Tažení skončilo.'};
    if(CAMP.pending)return {ok:false,reason:'Nedohraná bitva čeká na vyřízení.'};
    var S=SEC[sec];if(!S||!S.fl||!(S.fl.q100>RULES.weirMin))return {ok:false,reason:'Sektor neleží v záplavovém území (Q100 nad '+Math.round(RULES.weirMin*100)+' % plochy).'};
    if(CAMP.owner[sec]===f)return {ok:false,reason:'Vlastní sektor nezaplavíš.'};
    if(floodOf(sec))return {ok:false,reason:'Sektor je už pod vodou.'};
    if(!afford(f,RULES.weir))return {ok:false,reason:'Na jezy chybí benzín ('+RULES.weir.benzin+').'};
    if(!weirSrc(f))return {ok:false,reason:'Chybí nepoužitá armáda ve vlastním sektoru u řeky, která jezy otevře.'};
    return {ok:true};
  }
  function openWeirs(f,sec){
    var c=canWeir(f,sec);if(!c.ok)return c;
    pay(f,RULES.weir);weirSrc(f).moved=true;var lvl=SEC[sec].fl.q100>.15?3:2;CAMP.flood.push({sec:sec,t:RULES.floodTurns+(f===0?0:1),lvl:lvl});   // AI se otevírá před odečtem v endTurn, proto +1: stejně dlouho jako od hráče
    CAMP.flood.sort(function(p,q){return p.sec-q.sec;});
    say('Tah '+CAMP.turn+': '+FN[f]+' otevřel jezy, '+(SEC[sec].short||SEC[sec].name)+' je pod vodou ('+RULES.floodTurns+' tahy).');
    ver++;if(f===0)save();return {ok:true,lvl:lvl};
  }
  function aiWeir(f){   // jen Syndikát, každý 4. tah po počáteční lhůtě, jen proti hráči s 20+ sektory (vyrovnávání) a jen s benzínem navíc k údržbě; zaplaví sektor hráče s největší nivou
    if(f!==1||CAMP.end||CAMP.turn<RULES.aiGrace+2||CAMP.turn%4!==0||count(CAMP,0)<20)return 0;
    if(CAMP.res[f].benzin-RULES.weir.benzin<upkeep(f).benzin)return 0;
    var best=-1,bv=0;
    for(var i=0;i<NS;i++){if(CAMP.owner[i]!==0||!canWeir(f,i).ok)continue;if(SEC[i].fl.q100>bv){bv=SEC[i].fl.q100;best=i;}}
    return best>=0&&openWeirs(f,best).ok?1:0;
  }
  // ---------- dohled hráče: vlastní sektory a sousedé, radar (Žižkov) vše, vyhlídky (Petřín, Pankrácké věže) do 2 kroků od dominanty ----------
  var VISV=-1,VIS=null;
  function visible(i){
    if(VISV!==ver||!VIS){VISV=ver;VIS=new Uint8Array(NS);var fx=lmFx(0),k,j;
      for(k=0;k<NS;k++){if(fx.radar||CAMP.owner[k]===0){VIS[k]=1;for(j=0;j<SEC[k].nb.length;j++)VIS[SEC[k].nb[j].i]=VIS[SEC[k].nb[j].i]||(CAMP.owner[k]===0||fx.radar?1:0);}}
      fx.spot.forEach(function(sc){VIS[sc]=1;SEC[sc].nb.forEach(function(n){VIS[n.i]=1;SEC[n.i].nb.forEach(function(m){VIS[m.i]=1;});});});}
    return VIS[i]===1;
  }
  function setBridge(id,down){var i=CAMP.bridgesDown.indexOf(id);if(!BR[id])return false;if(down&&i<0){CAMP.bridgesDown.push(id);CAMP.bridgesDown.sort();}else if(!down&&i>=0)CAMP.bridgesDown.splice(i,1);ver++;return true;}
  // ---------- boj ----------
  function lmDef(sec){for(var i=0;i<SEC[sec].lm.length;i++)if(SEC[sec].lm[i].bonus&&SEC[sec].lm[i].bonus.code==='defense')return true;return false;}
  function defOf(sec){
    var S=SEC[sec],a=armyAt(sec,CAMP.owner[sec]),g=RULES.garBase+(S.score.obrana>>1)+Math.floor(S.lm.reduce(function(t,l){return t+l.prestige;},0)*RULES.lmGar),m=1+RULES.defPer*S.score.obrana+(lmDef(sec)?RULES.defLm:0);
    return {army:a,str:a?a.str:0,garrison:g,mult:m,eff:((a?a.str:0)+g)*m};
  }
  function estimate(a,sec){var e=edgeInfo(a.fac,a.sec,sec),d=defOf(sec),p=a.str*(e.river?RULES.riverMal:1)*(floodOf(sec)?RULES.floodAtk:1);return {atk:p,def:d.eff,ratio:p/d.eff,river:!!e.river,d:d};}
  // resolveAttack(atk, sec, mode): mode 'auto' vyhodnotí hned (kostky z generátoru stavu) a použije výsledek; 'battle' jen připraví popis bitvy (část 6b ji spustí a výsledek vrátí
  // přes applyResult). Vrací {ok, won, ...} nebo {ok:false, reason}.
  function resolveAttack(atk,sec,mode){
    var a=typeof atk==='object'?atk:armyById(atk);if(!a)return {ok:false,reason:'Armáda neexistuje.'};
    var c=canMove(a,sec);if(!c.ok)return c;if(!c.attack)return {ok:false,reason:'Cíl je vlastní sektor.'};
    mode=mode||'auto';var est=estimate(a,sec);
    if(mode==='battle')return {ok:true,pending:true,mode:'battle',atk:a.id,fac:a.fac,from:a.sec,sec:sec,cx:SEC[sec].centroid[0],cz:SEC[sec].centroid[1],atkStr:a.str,defStr:est.d.str,garrison:est.d.garrison,defMult:est.d.mult,river:est.river,defFac:CAMP.owner[sec]};
    pay(a.fac,RULES.atk);
    var A=est.atk*(1-RULES.dice+2*RULES.dice*rnd()),Dd=est.def*(1-RULES.dice+2*RULES.dice*rnd()),won=A>Dd,q=won?A/Dd:Dd/A;
    var fW=Math.min(.5,Math.max(.05,.55/q+.05)),fL=Math.min(.95,.5+.35*(q-1));
    var r={ok:true,mode:'auto',won:won,q:q,a:A,d:Dd,sec:sec,fac:a.fac,defFac:CAMP.owner[sec],from:a.sec};
    if(won){r.atkStr=Math.max(1,Math.round(a.str*(1-fW)));r.defStr=0;}
    else{r.atkStr=Math.round(a.str*(1-fL));var dd=est.d;r.defStr=dd.army?Math.max(1,Math.round(dd.army.str*(1-fW))):0;}
    r.atkLoss=a.str-r.atkStr;r.defLoss=est.d.str-r.defStr;
    return applyResult(a,sec,r);
  }
  // applyResult(atk, sec, r): r = {won, atkStr (síla útočníka po boji), defStr (síla obránce po boji; 0 = zničen)}: použije výsledek (z auto i z taktické bitvy)
  function applyResult(atk,sec,r){
    var a=typeof atk==='object'?atk:armyById(atk);if(!a)return {ok:false,reason:'Armáda neexistuje.'};
    var df=CAMP.owner[sec],d=armyAt(sec,df),from=a.sec,nm=SEC[sec].short||SEC[sec].name;
    r.fac=a.fac;r.defFac=df;r.sec=sec;r.from=from;r.ok=true;a.moved=true;
    if(r.won){
      if(d)CAMP.armies.splice(CAMP.armies.indexOf(d),1);
      a.str=Math.max(1,Math.round(r.atkStr));a.sec=sec;CAMP.owner[sec]=a.fac;
      say('Tah '+CAMP.turn+': '+FN[a.fac]+' dobyl '+nm+' ('+FN[df]+', ztráty '+Math.round(r.atkLoss||0)+' a '+Math.round(r.defLoss||0)+').');
    }else{
      if(d){if(r.defStr>=1)d.str=Math.max(1,Math.round(r.defStr));else CAMP.armies.splice(CAMP.armies.indexOf(d),1);}
      if(r.atkStr>=1)a.str=Math.round(r.atkStr);else CAMP.armies.splice(CAMP.armies.indexOf(a),1);
      say('Tah '+CAMP.turn+': útok '+FN[a.fac]+' na '+nm+' se nezdařil.');
    }
    ver++;checkEnd();if(a.fac===0)save();
    return r;
  }
  // ---------- konec tažení ----------
  function checkEnd(){
    for(var f=1;f<3;f++)if(count(CAMP,f)===0&&CAMP.out.indexOf(f)<0){CAMP.out.push(f);say(FN[f]+': všechny sektory ztraceny, frakce vypadla z tažení.');}
    if(CAMP.end)return;
    if(HRAD>=0&&CAMP.owner[HRAD]===0&&lmHeld(0)>=RULES.winLm&&count(CAMP,0)>=RULES.winSec){CAMP.end={r:'win',f:0};say('Pražský odboj ovládl Pražský hrad a '+lmHeld(0)+' dominant: vítězství.');return;}
    if(count(CAMP,0)===0){CAMP.end={r:'lose',f:-1};say('Pražský odboj ztratil všechny sektory.');}
  }
  // ---------- AI frakcí ----------
  function enemyNb(f,i){var n=0;for(var k=0;k<SEC[i].nb.length;k++)if(CAMP.owner[SEC[i].nb[k].i]!==f&&edgeInfo(f,i,SEC[i].nb[k].i).ok)n++;return n;}
  function threat(f,i){var t=0;for(var k=0;k<SEC[i].nb.length;k++){var j=SEC[i].nb[k].i;if(CAMP.owner[j]!==f&&edgeInfo(f,i,j).ok){var e=armyAt(j,CAMP.owner[j]);t+=10+(e?e.str:0);}}return t+SEC[i].lm.length*3;}
  function aiBridge(f){
    for(var i=0;i<NS;i++){if(CAMP.owner[i]!==f)continue;var a=armyAt(i,f);if(!a||a.moved)continue;
      for(var k=0;k<SEC[i].nb.length;k++){var n=SEC[i].nb[k],j=n.i,r=n.r;if(!r||!r.river||CAMP.owner[j]===f)continue;
        var e=armyAt(j,CAMP.owner[j]);if(!e||e.str<=RULES.aiBlowRatio*defOf(i).eff)continue;
        var list=(r.via_bridges||[]).concat(r.via_other||[]);
        for(var m=0;m<list.length;m++)if(bridgeUsable(CAMP.owner[j],list[m])&&canBlow(f,i,list[m]).ok&&CAMP.res[f].benzin-RULES.blow.benzin>=upkeep(f).benzin)return blowBridge(f,i,list[m]).ok?1:0;}}
    return 0;
  }
  function aiTurn(f){
    var acts=0,i,k;
    addRes(f,income(f));
    // 1. najmout v ohrožených sektorech (nejvýš aiHires za tah)
    var cand=[];for(i=0;i<NS;i++)if(CAMP.owner[i]===f)cand.push({i:i,t:threat(f,i)});
    cand.sort(function(p,q){return q.t-p.t||p.i-q.i;});
    var h=0;for(k=0;k<cand.length&&h<RULES.aiHires;k++)if(hire(f,cand[k].i).ok){h++;acts++;}
    // 2. útok na nejslabšího souseda s převahou (armády od nejsilnější)
    var arm=CAMP.armies.filter(function(a){return a.fac===f;}).sort(function(p,q){return q.str-p.str||p.id-q.id;});
    var atkN=0;
    for(k=0;k<arm.length&&!CAMP.end&&CAMP.turn>=RULES.aiGrace&&atkN<RULES.aiAtkMax;k++){
      var a=arm[k];if(a.moved||CAMP.armies.indexOf(a)<0||CAMP.owner[a.sec]!==f||!afford(f,RULES.atk))continue;
      var best=-1,br=0;
      for(i=0;i<SEC[a.sec].nb.length;i++){var j=SEC[a.sec].nb[i].i;if(CAMP.owner[j]===f)continue;var c=canMove(a,j);if(!c.ok)continue;
        var e=estimate(a,j),sc=e.ratio*(1+.1*SEC[j].lm.length);if(e.ratio>=RULES.aiRatio&&sc>br){br=sc;best=j;}}
      if(best>=0){resolveAttack(a,best,'auto');acts++;atkN++;}
    }
    if(!CAMP.end)acts+=aiBridge(f);   // 2b. vyhodit most, když je obránce u řeky v silné nevýhodě
    if(!CAMP.end)acts+=aiWeir(f);   // 2c. Syndikát občas otevře jezy
    // 3. nevyužité armády z vnitrozemí se posunou k hranici (nejkratší cesta po vlastních sektorech)
    var dist=[],q=[];for(i=0;i<NS;i++){dist.push(-1);if(CAMP.owner[i]===f&&enemyNb(f,i)>0){dist[i]=0;q.push(i);}}
    for(var qi=0;qi<q.length;qi++){var u=q[qi];for(k=0;k<SEC[u].nb.length;k++){var v=SEC[u].nb[k].i;if(dist[v]<0&&CAMP.owner[v]===f&&edgeInfo(f,u,v).ok){dist[v]=dist[u]+1;q.push(v);}}}
    arm=CAMP.armies.filter(function(a2){return a2.fac===f&&!a2.moved;}).sort(function(p,q2){return p.id-q2.id;});
    for(k=0;k<arm.length;k++){var a3=arm[k];if(CAMP.armies.indexOf(a3)<0||dist[a3.sec]<=0)continue;
      for(i=0;i<SEC[a3.sec].nb.length;i++){var j2=SEC[a3.sec].nb[i].i;if(dist[j2]===dist[a3.sec]-1&&CAMP.owner[j2]===f&&move(a3,j2).ok){acts++;break;}}}
    payUpkeep(f);
    return acts;
  }
  // ---------- tah ----------
  function endTurn(){
    if(!CAMP||CAMP.end)return {ok:false};
    if(CAMP.pending)return {ok:false,reason:'Nedohraná bitva čeká na vyřízení.'};
    payUpkeep(0);
    var acts=0;
    for(var f=1;f<3&&!CAMP.end;f++){if(count(CAMP,f)===0)continue;acts+=aiTurn(f);heal(f);}
    for(var i=0;i<CAMP.armies.length;i++){CAMP.armies[i].moved=false;delete CAMP.armies[i].tr;}CAMP.hired.length=0;CAMP.mu=[0,0,0];CAMP.au=[0,0,0];
    CAMP.turn++;
    CAMP.flood.forEach(function(q){q.t--;});var wasF=CAMP.flood.length;CAMP.flood=CAMP.flood.filter(function(q){return q.t>0;});if(CAMP.flood.length<wasF)say('Tah '+CAMP.turn+': voda v zaplavených sektorech opadla.');
    if(!CAMP.end){addRes(0,income(0));heal(0);checkEnd();}
    checkEnd();
    say('Tah '+CAMP.turn+': Odboj '+count(CAMP,0)+', Syndikát '+count(CAMP,1)+', Klany '+count(CAMP,2)+' sektorů.');
    ver++;save();
    return {ok:true,acts:acts,turn:CAMP.turn};
  }
  // ---------- ukládání a kontrola tvaru ----------
  function isInt(v){return typeof v==='number'&&isFinite(v)&&Math.floor(v)===v;}
  function valid(c){
    if(!c||typeof c!=='object'||c.v!==1||!api.ready)return false;
    if(!isInt(c.seed)||!isInt(c.rs)||c.rs<0||c.rs>4294967295||!isInt(c.turn)||c.turn<1||!isInt(c.nid)||c.nid<1)return false;
    if(!Array.isArray(c.owner)||c.owner.length!==NS||!c.owner.every(function(o){return o===0||o===1||o===2;}))return false;
    if(!Array.isArray(c.res)||c.res.length!==3)return false;
    for(var i=0;i<3;i++){var r=c.res[i];if(!r||typeof r!=='object')return false;for(var k=0;k<4;k++){var v=r[RK[k]];if(typeof v!=='number'||!isFinite(v)||v<0||v>1e7)return false;}}
    if(!Array.isArray(c.armies)||c.armies.length>NS*3)return false;
    var ids={},seen={};
    for(i=0;i<c.armies.length;i++){var a=c.armies[i];
      if(!a||typeof a!=='object'||!isInt(a.id)||a.id<1||a.id>=c.nid||ids[a.id]||!(a.fac===0||a.fac===1||a.fac===2)||!isInt(a.sec)||a.sec<0||a.sec>=NS)return false;
      if(typeof a.str!=='number'||!isFinite(a.str)||a.str<1||a.str>RULES.armyMax||typeof a.max!=='number'||!isFinite(a.max)||a.max<1||a.max>RULES.armyMax||typeof a.moved!=='boolean'||(a.tr!==undefined&&typeof a.tr!=='boolean'))return false;
      if(c.owner[a.sec]!==a.fac||seen[a.sec])return false;ids[a.id]=1;seen[a.sec]=1;}
    if(!Array.isArray(c.hired)||!c.hired.every(function(h){return isInt(h)&&h>=0&&h<NS;}))return false;
    if(!Array.isArray(c.bridgesDown)||!c.bridgesDown.every(function(b){return typeof b==='string'&&!!BR[b];}))return false;
    if(!Array.isArray(c.log)||c.log.length>200||!c.log.every(function(s){return typeof s==='string'&&s.length<400;}))return false;
    if(c.end!==null&&!(c.end&&typeof c.end==='object'&&(c.end.r==='win'||c.end.r==='lose')&&isInt(c.end.f)&&c.end.f>=-1&&c.end.f<=2))return false;
    if(c.flood!==undefined&&(!Array.isArray(c.flood)||c.flood.length>NS||!c.flood.every(function(q){return q&&typeof q==='object'&&isInt(q.sec)&&q.sec>=0&&q.sec<NS&&isInt(q.t)&&q.t>=1&&q.t<=9&&isInt(q.lvl)&&q.lvl>=1&&q.lvl<=4;})||c.flood.some(function(q,i){return c.flood.some(function(o,j){return j>i&&o.sec===q.sec;});})))return false;
    if(c.mode!=='camp'&&c.mode!=='free')return false;
    if(!Array.isArray(c.mu)||c.mu.length!==3||!c.mu.every(function(v){return isInt(v)&&v>=0&&v<100;})||!Array.isArray(c.au)||c.au.length!==3||!c.au.every(function(v){return isInt(v)&&v>=0&&v<100;}))return false;
    if(!Array.isArray(c.out)||!c.out.every(function(v){return v===1||v===2;}))return false;
    if(c.startSec!==undefined&&!(isInt(c.startSec)&&c.startSec>=0&&c.startSec<NS))return false;
    var p=c.pending;
    if(p!==null){   // rozehraná taktická bitva: útočná armáda Odboje v sousedním sektoru, cíl cizí
      if(!p||typeof p!=='object'||!isInt(p.atk)||!ids[p.atk]||!isInt(p.sec)||p.sec<0||p.sec>=NS||!isInt(p.from)||p.from<0||p.from>=NS||c.owner[p.sec]===0||c.owner[p.from]!==0)return false;
      if(!isInt(p.seed)||p.seed<0||p.seed>4294967295||!isInt(p.defFac)||p.defFac!==c.owner[p.sec]||(p.fl!==undefined&&!(isInt(p.fl)&&p.fl>=0&&p.fl<=4)))return false;
      if(typeof p.atkStr!=='number'||!(p.atkStr>=1&&p.atkStr<=RULES.armyMax*2)||typeof p.defStr!=='number'||!(p.defStr>=1&&p.defStr<=RULES.armyMax*4)||typeof p.defMult!=='number'||!(p.defMult>=.3&&p.defMult<=6)||typeof p.defArmy!=='number'||!(p.defArmy>=0&&p.defArmy<=RULES.armyMax&&p.defArmy<=p.defStr))return false;
      var pa=null;for(var q=0;q<c.armies.length;q++)if(c.armies[q].id===p.atk)pa=c.armies[q];if(!pa||pa.sec!==p.from||pa.fac!==0)return false;
    }
    return true;
  }
  function save(){try{localStorage.setItem('pp2_camp',JSON.stringify(CAMP));}catch(_){}}
  function readSaved(){var t=null;try{t=localStorage.getItem('pp2_camp');}catch(_){}if(!t)return null;var c=null;try{c=JSON.parse(t);}catch(_){return null;}norm(c);return valid(c)?c:null;}
  function norm(c){if(!c||typeof c!=='object')return;if(c.mu===undefined)c.mu=[0,0,0];if(c.au===undefined)c.au=[0,0,0];if(c.out===undefined)c.out=[];if(c.pending===undefined)c.pending=null;if(c.flood===undefined)c.flood=[];}   // stav z 6a bez těchto polí
  function loadSaved(){var c=readSaved();if(!c)return false;CAMP=c;api.camp=CAMP;ver++;return true;}
  function hash(){   // otisk stavu (testy: stejné semínko a povely = stejný otisk)
    var s=JSON.stringify([CAMP.turn,CAMP.rs,CAMP.owner,CAMP.armies,CAMP.res,CAMP.hired,CAMP.bridgesDown,CAMP.flood&&CAMP.flood.length?CAMP.flood:0,CAMP.mu,CAMP.au,CAMP.out,CAMP.end,CAMP.pending||0]),h=2166136261;
    for(var i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619);}
    return (h>>>0).toString(16);
  }
  // ---------- API ----------
  api.load=load;api.newGame=newGame;api.loadSaved=loadSaved;api.readSaved=readSaved;api.save=save;api.valid=valid;api.hash=hash;api.endTurn=endTurn;
  api.income=income;api.upkeep=upkeep;api.secIncome=secIncome;api.hire=hire;api.canHire=canHire;api.move=move;api.canMove=canMove;api.edgeInfo=edgeInfo;
  api.btDoy=btDoy;api.resolveAttack=resolveAttack;api.applyResult=applyResult;api.estimate=estimate;api.defOf=defOf;api.setBridge=setBridge;api.metroRoute=metroRoute;api.blowBridge=blowBridge;api.canBlow=canBlow;api.bridgesAt=function(i){return SEC[i].br;};api.lmFx=lmFx;api.visible=visible;api.routeText=routeText;api.bonText=bonText;api.metroLimit=metroLimit;api.airLimit=airLimit;api.tramEdge=tramEdge;api.aiBridge=aiBridge;api.canWeir=canWeir;api.openWeirs=openWeirs;api.aiWeir=aiWeir;api.floodOf=floodOf;api.aiTurn=aiTurn;api.heal=heal;
  api.armyAt=armyAt;api.armyById=armyById;api.lmHeld=lmHeld;api.count=function(f){return count(CAMP,f);};api.secOf=secOf;api.checkEnd=checkEnd;
  api.setState=function(c){CAMP=c;api.camp=c;ver++;};api.idx=function(code){return IDX[code];};api.secs=function(){return SEC;};api.rnd=rnd;api.ver=function(){return ver;};

  // ========================================================================
  // UI: režim Tažení na Mapě Prahy
  // ========================================================================
  var STG_FRESH=false,OWK='',SELH={sel:-2,h:[]},endShown=false,SEL=-1,TEX=null,CVT=null,LINES=null,LV=-1,hint0='',hintT=0,sayT=null,lastPanel='',lastBar='',lastLog='',fr=0,newAsk=0,resetT=null;
  var _p=new THREE.Vector3(),_o=new THREE.Vector3(),_d=new THREE.Vector3(),PX=0,PY=0;
  var HINT='Klikni na městskou část: příjem, obrana a akce. Armády chodí po silnicích do sousedních sektorů, přes Vltavu jen po nezničeném mostě. Tah ukončíš tlačítkem nahoře.';
  function fmt(n,d){var m=Math.pow(10,d||0);return (Math.round(n*m)/m).toLocaleString('cs-CZ');}
  function proj(x,y,z){_p.set(x,y,z).project(camera);PX=(_p.x*.5+.5)*innerWidth;PY=(-_p.y*.5+.5)*innerHeight;return _p.z;}
  function flash(t){var h=$('stghint');if(!h)return;h.textContent=t;h.classList.add('hot');clearTimeout(sayT);sayT=setTimeout(function(){h.textContent=HINT;h.classList.remove('hot');},4500);}
  // --- barvy vlastníků: jedna rastrová textura (sRGB) přes bounding box všech sektorů ---
  function buildTex(){
    var w=Q==='low'?1024:2048,bw=BB[2]-BB[0],bh=BB[3]-BB[1],h=Math.max(2,Math.round(w*bh/bw));
    if(!CVT){CVT=document.createElement('canvas');}
    if(CVT.width!==w||CVT.height!==h){CVT.width=w;CVT.height=h;if(TEX){TEX.dispose();TEX=null;}}
    var c=CVT.getContext('2d'),kx=w/bw,kz=h/bh;c.clearRect(0,0,w,h);c.lineJoin='round';c.lineWidth=2;
    for(var i=0;i<NS;i++){var S=SEC[i],col=FCOL[CAMP.owner[i]];c.fillStyle=col;c.strokeStyle=col;
      for(var p=0;p<S.polygons.length;p++){c.beginPath();var rs=S.polygons[p];
        for(var r=0;r<rs.length;r++){var q=rs[r],n=q.length>>1;for(var a=0;a<n;a++){var x=(q[2*a]-BB[0])*kx,y=(q[2*a+1]-BB[1])*kz;a?c.lineTo(x,y):c.moveTo(x,y);}c.closePath();}
        c.fill('evenodd');c.stroke();}}
    if(!TEX){TEX=new THREE.CanvasTexture(CVT);TEX.flipY=false;TEX.colorSpace=THREE.SRGBColorSpace;TEX.minFilter=THREE.LinearFilter;TEX.magFilter=THREE.LinearFilter;TEX.generateMipmaps=false;TEX.wrapS=TEX.wrapT=THREE.ClampToEdgeWrapping;}
    TEX.needsUpdate=true;W2.setTint(TEX,BB[0],BB[1],bw,bh,.4);
  }
  // --- hranice sektorů: jedno LineSegments, vrcholy po ~120 m se zdvihem nad terénem (L0) ---
  function buildLines(){
    var pos=[],i,p,r,n,a;
    function hy(x,z){var h=W2.heightAtLod(x,z,0);if(h!==h)h=W2.heightAt(x,z);return (h===h?h:250)+6;}
    for(i=0;i<NS;i++){var S=SEC[i];for(p=0;p<S.polygons.length;p++)for(r=0;r<S.polygons[p].length;r++){var q=S.polygons[p][r];n=q.length>>1;
      for(a=0;a<n;a++){var b=(a+1)%n,x0=q[2*a],z0=q[2*a+1],x1=q[2*b],z1=q[2*b+1],L=Math.hypot(x1-x0,z1-z0),m=Math.max(1,Math.ceil(L/120));
        for(var k=0;k<m;k++){var t0=k/m,t1=(k+1)/m,xa=x0+(x1-x0)*t0,za=z0+(z1-z0)*t0,xb=x0+(x1-x0)*t1,zb=z0+(z1-z0)*t1;pos.push(xa,hy(xa,za),za,xb,hy(xb,zb),zb);}}}}
    var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
    var m2=new THREE.LineSegments(g,new THREE.LineBasicMaterial({color:0xE9DDC6,transparent:true,opacity:.55,depthTest:false,depthWrite:false,fog:false}));
    m2.renderOrder=15;m2.frustumCulled=false;m2.name='tazeni_hranice';W2.scene().add(m2);LINES=m2;
  }
  function dropLines(){if(!LINES)return;W2.scene().remove(LINES);LINES.geometry.dispose();LINES.material.dispose();LINES=null;}
  // --- výběr sektoru klikem: paprsek proti terénu, pak bod v polygonu ---
  function pickSector(sx,sy){
    _o.copy(camera.position);_d.set(sx/innerWidth*2-1,-(sy/innerHeight)*2+1,.5).unproject(camera).sub(_o).normalize();
    var step=Math.max(25,cam.dist/60),maxT=cam.dist*10+8000,t=0,pt=0,hit=-1;
    function under(tt){var x=_o.x+_d.x*tt,z=_o.z+_d.z*tt,h=W2.heightAt(x,z);return _o.y+_d.y*tt<(h===h?h:190);}
    while(t<maxT){t+=step;if(under(t)){hit=t;break;}pt=t;}
    if(hit<0)return -1;
    var lo=pt,hi=hit;for(var i=0;i<12;i++){var mid=(lo+hi)/2;if(under(mid))hi=mid;else lo=mid;}
    return secOf(_o.x+_d.x*hi,_o.z+_d.z*hi);
  }
  function select(i){SEL=i;lastPanel='';panel();}
  // --- panel sektoru (inspHTML) ---
  function ownTag(f){return {t:FN[f],col:FCOL[f]};}
  function panel(){
    var w=$('stgp');if(!w||!api.on||!CAMP)return;
    if(SEL<0){var k0='-';if(lastPanel!==k0){lastPanel=k0;w.hidden=true;w.innerHTML='';}return;}
    var key=SEL+'|'+ver+'|'+(CAMP.end?1:0);if(key===lastPanel)return;lastPanel=key;
    var S=SEC[SEL],o=CAMP.owner[SEL],raw=S.raw,sc=S.score,inc=secIncome(SEL),rows=[],acts=[],i,a;
    rows.push(['Příjem za tah','+'+inc.cukr+' cukr, +'+inc.nabor+' nábor, +'+inc.benzin+' benzín, +'+inc.voda+' voda']);
    rows.push(['Cukr ('+sc.cukr+'/10)',fmt(raw.shops)+' obchodů a '+fmt(raw.services)+' služeb (OSM, RÚIAN)']);
    rows.push(['Nábor ('+sc.nabor+'/10)',fmt(raw.byty_bd)+' bytů v bytových domech (RÚIAN)']);
    rows.push(['Benzín ('+sc.benzin+'/10)',fmt(raw.ind_m2/1e4,1)+' ha průmyslu, '+raw.fuel+' čerpacích stanic (OSM, RÚIAN)']);
    rows.push(['Voda ('+sc.voda+'/10)',fmt(raw.river_m/1000,1)+' km řeky a kanálů, '+fmt(raw.water_m2/1e4,1)+' ha vodních ploch, vodárny (OSM)']);
    rows.push(['Léčba ('+sc.lecba+'/10)',raw.hospitals+' nemocnic (OSM): armády tu obnoví +'+((sc.lecba+1)>>1)+' síly za tah']);
    var d=defOf(SEL);
    rows.push(['Obrana ('+sc.obrana+'/10)','převýšení '+fmt(raw.relief_m)+' m, sklon '+fmt(raw.slope_deg,1)+'° (DMR 5G): posádka '+d.garrison+', násobek ×'+fmt(d.mult,2)]);
    S.lm.forEach(function(l){rows.push([l.name,'Drží: '+FN[o]+' – '+bonText(l)]);});
    var ml=[],mn=[];S.ms.forEach(function(st){mn.push(st.name);st.adj.forEach(function(e){if(ml.indexOf(e.line)<0)ml.push(e.line);});});ml.sort();
    var dop=[];if(ml.length)dop.push('metro '+ml.join(', ')+' ('+mn.slice(0,4).join(', ')+(mn.length>4?'…':'')+')');
    if(S.tram.length)dop.push('tramvaj do '+S.tram.map(function(t){return SEC[t.i].short||SEC[t.i].name;}).join(', ')+' (+1 pohyb po trati, +1 obnova)');
    if(airSrc(SEL))dop.push('letecky do vlastních sektorů do 12 km');
    if(dop.length)rows.push(['Doprava',dop.join('; ')]);
    if(S.fl){var fq=floodOf(SEL),pc=function(v){return fmt(v*100,1)+' %';};
      rows.push(['Povodeň','záplavové území: Q5 '+pc(S.fl.q5)+', Q20 '+pc(S.fl.q20)+', Q100 '+pc(S.fl.q100)+' plochy, rozliv 2013 '+pc(S.fl.r13)+' (IPR Praha, CC BY 4.0)'+(fq?'. POD VODOU ještě '+fq.t+' tahy: příjem −50 %, útok jen do vody (bitva se zaplaveným územím)':'')]);}
    if(S.br.length)rows.push(['Mosty',S.br.map(function(id){return BR[id].name+(CAMP.bridgesDown.indexOf(id)>=0?' (zničen)':' (celý)');}).join(', ')]);
    rows.push(['Sousedé',S.nb.map(function(n){return (SEC[n.i].short||SEC[n.i].name)+' ('+FSH[CAMP.owner[n.i]]+')';}).join(', ')]);
    var ar=armyAt(SEL),seen=o===0||visible(SEL);
    rows.push(['Armáda',ar?FSH[ar.fac]+', '+(seen?'síla '+Math.round(ar.str)+' z '+Math.round(ar.max)+(ar.moved&&o===0?' (už se hýbala)':''):'síla ? (mimo dohled; radar a vyhlídky ji odkryjí)'):'žádná']);
    if(!CAMP.end){
      if(o===0){var ch=canHire(0,SEL);acts.push({id:'stgh',t:'Najmout (+'+RULES.hireStr+' síly)',off:!ch.ok,why:ch.reason});
        S.br.forEach(function(id){if(CAMP.bridgesDown.indexOf(id)>=0||BR[id].heritage)return;var cb=canBlow(0,SEL,id);acts.push({id:'stgd_'+id,t:'Vyhodit most: '+BR[id].name+' ('+RULES.blow.benzin+' benzín)',off:!cb.ok,why:cb.reason,cls:'danger'});});}
      if(o!==0&&S.fl&&S.fl.q100>RULES.weirMin&&!floodOf(SEL)){var cw=canWeir(0,SEL);acts.push({id:'stgw',t:'Otevřít jezy ('+RULES.weir.benzin+' benzín)',off:!cw.ok,why:cw.reason,cls:'danger'});}
      var srcs=[],seenA={};for(i=0;i<S.nb.length;i++){a=armyAt(S.nb[i].i,0);if(a){srcs.push(a);seenA[a.id]=1;}}
      if(o===0)for(i=0;i<CAMP.armies.length;i++){a=CAMP.armies[i];if(a.fac===0&&!seenA[a.id]&&a.sec!==SEL)srcs.push(a);}   // dál než sousedé: metro a letecky
      for(i=0;i<srcs.length&&acts.length<13;i++){a=srcs[i];var j=a.sec,nbr=seenA[a.id]===1;if(j===SEL)continue;
        var c=canMove(a,SEL),nm=SEC[j].short||SEC[j].name;if(!nbr&&!c.ok)continue;
        if(o===0&&c.ok&&!c.attack)acts.push({id:'stgm'+a.id,t:'Přesunout sem z '+nm+' ('+Math.round(a.str)+')'+(c.mode!=='road'?' – '+routeText(c):'')});
        else if(o!==0&&nbr){var e=estimate(a,SEL);acts.push({id:'stga'+a.id,t:'Zaútočit z '+nm+' ('+Math.round(a.str)+' proti '+Math.round(e.def)+')',off:!c.ok,why:c.reason,cls:'danger'});
          acts.push({id:'stgbt'+a.id,t:'Hrát bitvu z '+nm,off:!c.ok,why:c.reason||'Taktická bitva ve výseku 4 × 4 km'});}
        else if(o===0&&nbr&&!c.ok&&c.reason)acts.push({id:'stgm'+a.id,t:'Přesunout sem z '+nm+' ('+Math.round(a.str)+')',off:true,why:c.reason});}
    }
    var tag=ownTag(o);
    w.hidden=false;
    w.innerHTML=inspHTML({ic:S.lm.length?'landmark':'flag',name:S.name,type:'sektor · městská část',close:'stgx',tag:tag,rows:rows,acts:acts,
      src:'Hranice a záplavová území: IPR Praha (CC BY 4.0); budovy a byty RÚIAN © ČÚZK; obchody, nemocnice, mosty, vodárny © přispěvatelé OpenStreetMap (ODbL); terén DMR 5G © ČÚZK.'});
    var x=w.querySelector('#stgx');if(x)x.addEventListener('click',function(){select(-1);});
    var bs=w.querySelectorAll('.ia button');for(i=0;i<bs.length;i++){(function(b){var ac=null;for(var q=0;q<acts.length;q++)if(acts[q].id===b.id)ac=acts[q];if(ac&&ac.why&&ac.off)b.title=ac.why;b.addEventListener('click',function(){act(b.id);});})(bs[i]);}
  }
  function act(id){
    if(!CAMP||CAMP.end)return;var r;
    if(id==='stgw'){r=openWeirs(0,SEL);flash(r.ok?'Jezy otevřeny: '+SEC[SEL].name+' je pod vodou ('+RULES.floodTurns+' tahy).':r.reason);return;}
    if(id==='stgh'){r=hire(0,SEL);flash(r.ok?'Najato: +'+RULES.hireStr+' síly v sektoru '+SEC[SEL].name+'.':r.reason);return;}
    if(id.indexOf('stgd_')===0){r=blowBridge(0,SEL,id.slice(5));flash(r.ok?'Most vyhozen do vzduchu: '+BR[id.slice(5)].name+'.':r.reason);return;}
    if(id.indexOf('stgm')===0){r=move(+id.slice(4),SEL);flash(r.ok?'Armáda přesunuta do '+SEC[SEL].name+(r.route?' ('+r.route+')':'')+'.'+(r.lost>0?' '+Math.round(r.lost)+' síly propadlo (limit armády '+RULES.armyMax+').':''):r.reason);return;}
    if(id.indexOf('stgbt')===0){r=btStart(+id.slice(5),SEL);if(!r.ok){flash(r.reason);return;}flash('Připravuji bitvu…');btLaunch();return;}
    if(id.indexOf('stga')===0){var a=armyById(+id.slice(4)),nm=SEC[SEL].name;if(!a)return;r=resolveAttack(a,SEL,'auto');
      flash(!r.ok?r.reason:r.won?'Vítězství! '+nm+' je dobyt (ztráty útočníka '+Math.round(r.atkLoss)+', obránce '+Math.round(r.defLoss)+').':'Útok na '+nm+' selhal (ztráty útočníka '+Math.round(r.atkLoss)+').');}
  }
  // --- horní lišta tahu ---
  function bar(){
    var w=$('stgbar');if(!w||!CAMP)return;
    var inc=income(0),up=upkeep(0),R=CAMP.res[0],key=CAMP.turn+'|'+ver+'|'+newAsk;if(key===lastBar)return;lastBar=key;
    var h='<span class="hi stgt"><b>Tah '+CAMP.turn+'</b></span>';
    RK.forEach(function(k){var net=inc[k]-(up[k]||0);h+='<span class="hi stgr" title="'+esc(RN[k])+': příjem za tah '+inc[k]+(up[k]?', údržba armád '+up[k]:'')+'">'+ico(RIC[k])+'<b>'+Math.floor(R[k])+'</b><em class="'+(net<0?'neg':'')+'">'+(net>=0?'+':'')+net+'</em></span>';});
    var n=[count(CAMP,0),count(CAMP,1),count(CAMP,2)];
    h+='<span class="hi stgf">';for(var f=0;f<3;f++)h+='<i style="background:'+FCOL[f]+'"></i>'+esc(FSH[f])+' <b>'+n[f]+'</b>';h+='</span>';
    h+='<span class="hi" title="Ke Hradu a dominantám">'+ico('landmark')+'<b>'+lmHeld(0)+'/'+LM.length+'</b></span>';
    h+='<button type="button" class="tb pri" id="stgend"'+(CAMP.pending?' disabled title="Nejdřív vyřeš nedohranou bitvu"':'')+'>Konec tahu</button><button type="button" class="tb" id="stgnew" title="Smaže uložené tažení a začne nové">'+(newAsk?'Opravdu? Smazat postup':'Nové tažení')+'</button>';
    w.innerHTML=h;
    var lg=$('stglog');if(lg){var L=CAMP.log.slice(-5).map(function(s){return '<div>'+esc(s)+'</div>';}).join('');if(L!==lastLog){lastLog=L;lg.innerHTML=L;}}
    if(CAMP.end)endScreen();else if(CAMP.pending)pendScreen();else if(pendShown){pendShown=0;var pe=$('stgendw');if(pe)pe.hidden=true;}
  }
  var pendShown=0;
  function pendScreen(){   // rozehraná bitva (hráč odešel do menu nebo zavřel stránku): vyhodnotit automaticky, nebo hrát znovu
    var e=$('stgendw'),p=CAMP.pending;if(!e||!p||pendShown===p.seed+1)return;pendShown=p.seed+1;
    e.hidden=false;e.innerHTML='<div class="stgc"><b>Bitva nedohrána</b><p>'+esc('Bitva u sektoru '+(SEC[p.sec].short||SEC[p.sec].name)+' nebyla dohrána (síla útoku '+Math.round(p.atkStr)+' proti '+Math.round(p.defStr)+'). Dokud se nevyřeší, tah skončit nejde.')+'</p><div><button type="button" class="tb pri" id="stgpa">Vyhodnotit automaticky</button><button type="button" class="tb" id="stgpr">Hrát znovu</button></div></div>';
  }
  function endScreen(){
    var e=$('stgendw');if(!e)return;
    if(endShown)return;endShown=true;
    var win=CAMP.end.r==='win',t=win?'Praha je naše':'Praha padla',nl=lmHeld(0),dn=nl===1?'dominantu':nl>=2&&nl<=4?'dominanty':'dominant';
    var p=win?'Pražský odboj drží Pražský hrad a '+nl+' '+dn+'. Tažení končí vítězstvím po '+CAMP.turn+' tazích.':
      'Pražský odboj přišel o všechny sektory. Tažení je prohrané.';
    e.hidden=false;e.innerHTML='<div class="stgc"><b>'+esc(t)+'</b><p>'+esc(p)+'</p><div><button type="button" class="tb pri" id="stgagain">Nové tažení</button><button type="button" class="tb" id="stgcl2">Zavřít</button></div></div>';
  }
  function newCampaign(){
    CAMP=null;endShown=false;try{localStorage.removeItem('pp2_camp');}catch(_){}
    newGame((Date.now()&0x7fffffff)>>>0);$('stgendw').hidden=true;SEL=-1;newAsk=0;lastBar='';refresh();flash('Nové tažení začalo.');
  }
  document.addEventListener('click',function(e){
    if(!api.on)return;var b=e.target.closest&&e.target.closest('#stgbar button,#stgendw button');if(!b)return;
    if(b.id==='stgend'){if(CAMP&&CAMP.pending){flash('Nejdřív vyřeš nedohranou bitvu.');}else if(CAMP&&!CAMP.end){var r=endTurn();SEL=SEL>=0&&SEL<NS?SEL:-1;flash('Tah '+(r.turn||CAMP.turn)+': Syndikát a klany se přesunuly ('+r.acts+' akcí).');refresh();}}
    else if(b.id==='stgnew'){if(!newAsk){newAsk=1;clearTimeout(resetT);resetT=setTimeout(function(){newAsk=0;lastBar='';bar();},4000);bar();}else newCampaign();}
    else if(b.id==='stgagain')newCampaign();
    else if(b.id==='stgcl2'){$('stgendw').hidden=true;}
    else if(b.id==='stgpa'){var pr=btAuto();flash(pr.ok?(pr.won?'Vyhodnoceno automaticky: sektor dobyt.':'Vyhodnoceno automaticky: útok se nezdařil.'):pr.reason);refresh();}
    else if(b.id==='stgpr')btLaunch();
  });
  // klik bez tažení = výběr sektoru (tažení posouvá kameru v 32-svet); panel budovy z 33 hned zavřu
  var dn=null,dn0=-1;   // dn0 = druhý prst: dvojdotyk výběr neprovede
  cv.addEventListener('pointerdown',function(e){if(!api.on)return;if(dn&&dn.id!==e.pointerId){dn=null;dn0=e.pointerId;return;}if(e.button===0&&dn0!==e.pointerId)dn={x:e.clientX,y:e.clientY,t:performance.now(),id:e.pointerId};});
  cv.addEventListener('pointercancel',function(e){dn=null;if(e.pointerId===dn0)dn0=-1;});
  cv.addEventListener('pointerup',function(e){if(e.pointerId===dn0)dn0=-1;});
  cv.addEventListener('pointerup',function(e){
    if(!api.on||!dn||e.pointerId!==dn.id)return;var q=dn;dn=null;
    if(Math.hypot(e.clientX-q.x,e.clientY-q.y)<6&&performance.now()-q.t<600){
      if(typeof W2B!=='undefined')W2B.select(null);if(typeof W2LM!=='undefined')W2LM.select(null);
      select(pickSector(e.clientX,e.clientY));}
  });
  window.addEventListener('keydown',function(e){
    if(!api.on||e.code!=='Escape')return;
    if(SEL>=0){e.stopImmediatePropagation();select(-1);}
  },true);
  // --- popisky a značky na plátně (hook po vykreslení snímku) ---
  function frameLabels(W,Hh){
    if(!api.on||!CAMP)return;
    fr++;var far=cam.dist>16000,i;
    octx.save();octx.textAlign='center';octx.lineJoin='round';octx.lineWidth=3;octx.font='600 11px '+HFONT;
    for(i=0;i<NS;i++){var S=SEC[i];
      if(i%40===fr%40){var hh=W2.heightAt(S.centroid[0],S.centroid[1]);S.y=(hh===hh?hh:S.y);}
      if(proj(S.centroid[0],S.y+30,S.centroid[1])>1)continue;
      var sx=PX,sy=PY;if(sx<-60||sx>W+60||sy<-30||sy>Hh+30)continue;
      var o=CAMP.owner[i],a=armyAt(i),sel=i===SEL;
      if(!far||sel){octx.strokeStyle='rgba(31,38,42,.9)';octx.fillStyle=sel?'#D6AE55':'#E9DDC6';var nm=S.short||S.name;nm=nm.replace('Praha-','').replace('Praha ','P');octx.strokeText(nm,sx,sy+22);octx.fillText(nm,sx,sy+22);}
      if(a){var t=a.fac!==0&&!visible(i)?'?':''+Math.round(a.str),bw=12+7*t.length;
        octx.globalAlpha=a.fac===0&&a.moved?.55:1;octx.fillStyle=FCOL[a.fac];octx.fillRect(sx-bw/2,sy-9,bw,16);
        octx.strokeStyle=sel?'#D6AE55':'rgba(31,38,42,.95)';octx.lineWidth=sel?2.5:1.5;octx.strokeRect(sx-bw/2,sy-9,bw,16);octx.lineWidth=3;
        octx.fillStyle='#1F262A';octx.font='700 11px '+HFONT;octx.fillText(t,sx,sy+3);octx.font='600 11px '+HFONT;octx.globalAlpha=1;}
      else{octx.fillStyle=FCOL[o];octx.strokeStyle='rgba(31,38,42,.95)';octx.beginPath();octx.moveTo(sx,sy-6);octx.lineTo(sx+6,sy);octx.lineTo(sx,sy+6);octx.lineTo(sx-6,sy);octx.closePath();octx.fill();octx.stroke();}
      if(S.lm.length){octx.fillStyle='#D6AE55';octx.fillText('★',sx+(a?18:12),sy+3);}
    }
    for(i=0;i<CAMP.bridgesDown.length;i++){   // zničené mosty: přeškrtnutá značka
      var B0=BR[CAMP.bridgesDown[i]];if(!B0)continue;if(B0.y===undefined){var hb=W2.heightAt(B0.x,B0.z);if(hb!==hb)continue;B0.y=hb;}
      if(proj(B0.x,B0.y+12,B0.z)>1||PX<-40||PX>W+40||PY<-30||PY>Hh+30)continue;
      octx.lineWidth=2.5;octx.strokeStyle='#E2553F';octx.fillStyle='rgba(31,38,42,.85)';octx.beginPath();octx.arc(PX,PY,8,0,6.3);octx.fill();octx.stroke();
      octx.beginPath();octx.moveTo(PX-5,PY-5);octx.lineTo(PX+5,PY+5);octx.moveTo(PX+5,PY-5);octx.lineTo(PX-5,PY+5);octx.stroke();
      if(!far){octx.lineWidth=3;octx.strokeStyle='rgba(31,38,42,.9)';octx.fillStyle='#F2806C';octx.font='600 11px '+HFONT;octx.strokeText(B0.name,PX,PY+22);octx.fillText(B0.name,PX,PY+22);}}
    octx.lineWidth=3;
    if(SEL>=0){   // obrys vybraného sektoru
      var SS=SEC[SEL];octx.lineWidth=3;octx.strokeStyle='#D6AE55';
      if(SELH.sel!==SEL){SELH.sel=SEL;SELH.h=[];   // výšky obrysu se počítají jednou při změně výběru
        for(var p0=0;p0<SS.polygons.length;p0++)for(var r0=0;r0<SS.polygons[p0].length;r0++){var q0=SS.polygons[p0][r0],n0=q0.length>>1,ha=new Float32Array(n0);
          for(var k0=0;k0<n0;k0++){var h1=W2.heightAtLod(q0[2*k0],q0[2*k0+1],0);ha[k0]=(h1===h1?h1:SS.y)+8;}SELH.h.push(ha);}}
      var ri=0;
      for(var p=0;p<SS.polygons.length;p++)for(var r=0;r<SS.polygons[p].length;r++){var q=SS.polygons[p][r],n=q.length>>1,pen=false,hs=SELH.h[ri++];octx.beginPath();
        for(var k=0;k<=n;k++){var kk=k%n;
          if(proj(q[2*kk],hs[kk],q[2*kk+1])>1){pen=false;continue;}pen?octx.lineTo(PX,PY):octx.moveTo(PX,PY);pen=true;}
        octx.stroke();}
    }
    octx.restore();
  }
  function frameHook(){
    if(!api.on||!CAMP)return;
    if(!LINES&&W2.ready){var h0=W2.heightAtLod(SEC[0].centroid[0],SEC[0].centroid[1],0);if(h0===h0)buildLines();}
    if(LV!==ver){LV=ver;var ok=CAMP.owner.join('');if(ok!==OWK){OWK=ok;buildTex();}bar();panel();}
  }
  function refresh(){LV=-1;OWK='';lastBar='';lastPanel='';frameHook();bar();panel();}
  // --- vstup a výstup z režimu ---
  function open(){
    if(api.on)return Promise.resolve(api);
    if(!W2.on)return Promise.reject(new Error('Tažení běží jen na Mapě Prahy.'));
    return load().then(function(){
      if(api.on||!W2.on)return api;
      var bad=false;
      if(STG_FRESH){STG_FRESH=false;CAMP=null;newGame((Date.now()&0x7fffffff)>>>0);}
      else if(!CAMP&&!loadSaved()){var had=null;try{had=localStorage.getItem('pp2_camp');}catch(_){}bad=!!had;newGame((Date.now()&0x7fffffff)>>>0);if(bad)say('Uložené tažení bylo poškozené, začíná nové.');}
      endShown=false;W2.noLbl=true;api.on=true;SEL=-1;newAsk=0;lastBar='';document.body.classList.add('stgon');
      $('stgui').hidden=false;$('stghint').textContent=HINT;
      W2.attrX('stg','Tažení: hranice MČ a záplavová území IPR Praha; byty RÚIAN; obchody, mosty OSM (ODbL); metro PID © ROPID');
      var cx=(BB[0]+BB[2])/2,cz=(BB[1]+BB[3])/2;camSet(cx,cz+1500,Math.min(34000,DMAX),0,1.15);
      refresh();
      if(CAMP.mode==='free'&&CAMP.startSec!==undefined&&CAMP.turn===1){var ss=SEC[CAMP.startSec];camSet(ss.centroid[0],ss.centroid[1]+1500,14000,0,1.1);select(CAMP.startSec);}   // volný režim: pohled na výchozí sektor hráče
      return api;
    });
  }
  function close(){
    if(!api.on)return;api.on=false;document.body.classList.remove('stgon');
    var u=$('stgui');if(u)u.hidden=true;var p=$('stgp');if(p){p.hidden=true;p.innerHTML='';}var e=$('stgendw');if(e)e.hidden=true;
    W2.setTint(null);W2.noLbl=false;if(TEX){TEX.dispose();TEX=null;}dropLines();W2.attrX('stg',null);SEL=-1;lastPanel='';save();
  }
  // ---------- bitva z tažení (6b2) ----------
  // Odboj útočí: btStart zapíše CAMP.pending (a zaplatí útok), btLaunch přenačte stránku s výsekem u sektoru (rebootTo, #boot.stg). Na stránce bitvy (70-ui newGame/endGame) čtou
  // STRG.btBoot/btBases/btForces/btEnd parametry z globální STGB; výsledek se zapíše přímo do uloženého tažení (pp2_camp) a hráč se vrací přes #mapa&tazeni.
  function btStart(armyId,sec){
    var a=typeof armyId==='object'?armyId:armyById(armyId);if(!a)return {ok:false,reason:'Armáda neexistuje.'};
    if(a.fac!==0)return {ok:false,reason:'Taktickou bitvu hraje jen Pražský odboj.'};
    var r=resolveAttack(a,sec,'battle');if(!r.ok||!r.pending)return r;
    pay(a.fac,RULES.atk);
    CAMP.pending={atk:a.id,sec:sec,from:a.sec,seed:Math.floor(rnd()*4294967295),atkStr:Math.round(r.atkStr*10)/10,defArmy:Math.round(r.defStr*10)/10,defStr:Math.round(Math.max(1,r.defStr+r.garrison)*10)/10,defMult:Math.round(r.defMult*100)/100,defFac:r.defFac};
    var fq=floodOf(sec);if(fq)CAMP.pending.fl=Math.max(2,Math.min(3,fq.lvl));   // bitva v zaplaveném sektoru: povodeň stupně 2–3 (43-povoden)
    ver++;save();return {ok:true,pending:CAMP.pending};
  }
  function btParams(p){   // parametry pro stránku bitvy: sektor, semínko, síly a směr, odkud útočník přichází
    var S=SEC[p.sec],F=SEC[p.from],d=Math.hypot(F.centroid[0]-S.centroid[0],F.centroid[1]-S.centroid[1])||1;
    return {sec:p.sec,seed:p.seed,cx:Math.round(S.centroid[0]),cz:Math.round(S.centroid[1]),dx:Math.round((F.centroid[0]-S.centroid[0])/d*1000)/1000,dz:Math.round((F.centroid[1]-S.centroid[1])/d*1000)/1000};
  }
  function btLaunch(){
    var p=CAMP&&CAMP.pending;if(!p)return false;var b=btParams(p);
    if(typeof rebootTo!=='function'||typeof winClamp!=='function')return false;
    rebootTo(winClamp(b.cx,b.cz,2000),{ws:'mapa',mis:'0',nen:'1',auto:1,fac:'pra',diff:'normal',stg:b});return true;
  }
  function btAuto(){   // nedohraná bitva: automatické vyhodnocení se semínkem bitvy (útok je zaplacený, vrátí se a zaplatí znovu uvnitř resolveAttack)
    var p=CAMP&&CAMP.pending;if(!p)return {ok:false,reason:'Žádná nedohraná bitva.'};
    var a=armyById(p.atk);CAMP.pending=null;
    if(!a||CAMP.owner[p.sec]===a.fac){ver++;save();return {ok:false,reason:'Bitva už nemá smysl, zrušena.'};}
    addRes(a.fac,RULES.atk);var rs=CAMP.rs;CAMP.rs=p.seed;
    var r=resolveAttack(a,p.sec,'auto');CAMP.rs=rs;ver++;save();return r;
  }
  // --- stránka bitvy ---
  function btDoy(turn){var t=typeof turn==='number'&&isFinite(turn)?Math.max(1,Math.min(9999,Math.floor(turn))):1;return (100+(t-1)*7-1)%365+1;}   // den v roce bitvy z tažení: start na jaře (den 100), 1 tah = 7 dní (7b)
  function btBoot(o){   // #boot je nedůvěryhodný: slouží jen jako ukazatel (sektor, semínko) a pro geometrii; síly se berou z uloženého pending (pp2_camp), nesedí-li, žádná bitva z tažení
    if(!o||typeof o!=='object')return null;var k=['sec','seed','cx','cz','dx','dz'],i,raw=null,p;
    for(i=0;i<k.length;i++)if(typeof o[k[i]]!=='number'||!isFinite(o[k[i]]))return null;
    try{raw=JSON.parse(localStorage.getItem('pp2_camp')||'null');}catch(_){raw=null;}
    p=raw&&typeof raw==='object'?raw.pending:null;if(!p||typeof p!=='object')return null;
    k=['sec','seed','atkStr','defStr','defArmy','defMult'];for(i=0;i<k.length;i++)if(typeof p[k[i]]!=='number'||!isFinite(p[k[i]]))return null;
    if(p.sec!==o.sec||p.seed!==o.seed)return null;
    var dl=Math.hypot(o.dx,o.dz)||1;
    return {sec:Math.max(0,Math.min(500,p.sec|0)),seed:p.seed>>>0,atkStr:Math.max(1,Math.min(200,p.atkStr)),defStr:Math.max(1,Math.min(400,p.defStr)),defArmy:Math.max(0,Math.min(RULES.armyMax,p.defArmy)),defMult:Math.max(.3,Math.min(6,p.defMult)),cx:o.cx,cz:o.cz,dx:o.dx/dl,dz:o.dz/dl,v0:[0,0],doy:btDoy(raw.turn),tod:.40,flood:(typeof p.fl==='number'&&p.fl>=1&&p.fl<=4&&Math.floor(p.fl)===p.fl)?p.fl:0};
  }
  function btBases(){   // obránce uprostřed sektoru (výsek je jím vystředěný), útočník na straně, odkud přichází, 900–1400 m od něj; cesta se hledá nejvýš 12× s menším rozpočtem, jinak první vhodné místo
    var b=STGB,M=HALF-380,E=findFree(Math.max(-M,Math.min(M,b.cx-WOX)),Math.max(-M,Math.min(M,b.cz-WOZ)),30,140),offs=[0,.5,-.5,1,-1,1.6,-1.6,3.14],P=null,first=null,tries=0,i,d,ang;
    for(i=0;i<offs.length&&!P&&tries<12;i++){ang=Math.atan2(b.dz,b.dx)+offs[i];
      for(d=RULES.btDist;d>=900&&!P&&tries<12;d-=125){var px=E[0]+Math.cos(ang)*d,pz=E[1]+Math.sin(ang)*d;if(Math.abs(px)>M||Math.abs(pz)>M)continue;
        var q=findFree(px,pz,30,140);if(!areaFree(q[0],q[1],30)||Math.hypot(q[0]-E[0],q[1]-E[1])<800)continue;
        if(!first)first=q;tries++;var pth=findPath(q[0],q[1],E[0],E[1],true,150000*(HALF/2000)*(HALF/2000));if(pth&&pth.found)P=q;}}
    return [P||first||findFree(Math.max(-M,Math.min(M,E[0]-b.dx*1200)),Math.max(-M,Math.min(M,E[1]-b.dz*1200)),30,200),E];
  }
  function btValue(tm){   // hodnota živých bojových jednotek týmu (cena × zdraví), bez sběračů a velitele
    var v=0;for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.team!==tm||e.b||e.type==='harv'||e.type==='hero'||!DEF[e.type])continue;v+=DEF[e.type].cost*Math.max(0,Math.min(1,e.hp/DEF[e.type].hp));}
    return v;
  }
  function btForces(P,E){   // síla tažení → počáteční jednotky: 1 síla = btCred kreditů v jednotkách (tank, pěšák, raketometník, pěšák), obránci navíc ×obranný násobek sektoru
    var cyc=['tank','soldier','rocket','soldier'];
    function fill(B,tm,str){var cred=str*RULES.btCred,k=0;
      while(k<40){var t=null,j;for(j=0;j<4;j++){var tj=cyc[(k+j)%4];if(DEF[tj].cost<=cred){t=tj;break;}}if(!t)break;cred-=DEF[t].cost;var a=k*1.1+tm*.7,r=48+(k>>3)*16,q=findFree(B[0]+Math.cos(a)*r,B[1]+Math.sin(a)*r,4,80);spawn(t,tm,q[0],q[1]);k++;}
      return k;}
    var na=fill(P,0,STGB.atkStr),nd=fill(E,1,STGB.defStr*STGB.defMult);
    STGB.v0=[btValue(0),btValue(1)];STGB.n=[na,nd];
  }
  function btEnd(win){   // konec bitvy: zbylá síla z přeživších jednotek vůči začátku (z pending v uložení, ne z URL), oříznutá na původní síly a limit armády; zápis do pp2_camp asynchronně
    var b=STGB,ra=b.v0[0]>0?Math.min(1,btValue(0)/b.v0[0]):0,rd=b.v0[1]>0?Math.min(1,btValue(1)/b.v0[1]):0;
    b.done=load().then(function(){
      var c=readSaved();if(!c||!c.pending)return null;var p=c.pending;if(p.sec!==b.sec||p.seed!==b.seed)return null;
      var atk=win?Math.max(1,Math.round(p.atkStr*Math.max(.15,ra))):Math.round(p.atkStr*Math.min(.6,ra));atk=Math.max(0,Math.min(atk,Math.round(p.atkStr),RULES.armyMax));
      var def=win?0:Math.max(1,Math.round(p.defStr*Math.max(.25,rd)));def=win?0:Math.max(p.defArmy>=1?1:0,Math.min(def,Math.round(p.defArmy),RULES.armyMax));
      var r={won:!!win,atkStr:atk,defStr:def,atkLoss:p.atkStr-atk,defLoss:p.defArmy-def};b.res=r;
      CAMP=c;api.camp=c;ver++;
      var a=armyById(p.atk);CAMP.pending=null;if(a)applyResult(a,p.sec,r);else{ver++;save();}
      return CAMP.log.length?CAMP.log[CAMP.log.length-1]:'';
    }).catch(function(e){console.warn('Výsledek bitvy se nezapsal do tažení:',e&&e.message);return null;});
    return b.done;
  }
  function btBind(done){   // obrazovka výsledku: tlačítko Zpět do tažení čeká na zápis výsledku (nejvýš 8 s)
    var bt=$('stgbback');if(!bt)return;
    function ready(msg){var r=$('stgbres');if(r&&msg)r.textContent=msg;bt.disabled=false;var sm=bt.querySelector('small');if(sm)sm.textContent='otevře Mapu Prahy s výsledkem v deníku';}
    bt.addEventListener('click',function(){try{location.hash='#mapa&tazeni';}catch(_){}location.reload();});
    var tm=setTimeout(function(){ready('Zápis výsledku do tažení trvá dlouho. Tažení si bitvu případně nabídne k vyhodnocení.');},8000);
    done.then(function(m){clearTimeout(tm);ready(m===null?'Výsledek se nepodařilo zapsat do tažení. Bitva zůstává nedohraná, tažení nabídne automatické vyhodnocení.':m);},function(){clearTimeout(tm);ready('Výsledek se nepodařilo zapsat do tažení.');});
  }
  api.btStart=btStart;api.btLaunch=btLaunch;api.btAuto=btAuto;api.btParams=btParams;api.btBoot=btBoot;api.btBases=btBases;api.btForces=btForces;api.btEnd=btEnd;api.btBind=btBind;api.btValue=btValue;
  // vstup z menu Kampaň (96-kampan-ucet): karta „Bitva o Prahu“ a spuštění (Pokračovat / Nové) přes Mapu Prahy
  function savedInfo(){var t=null,c=null;try{t=localStorage.getItem('pp2_camp');}catch(_){}if(!t)return null;try{c=JSON.parse(t);}catch(_){return null;}
    if(!c||typeof c!=='object')return null;if(api.ready){norm(c);if(!valid(c))return null;}
    return isInt(c.turn)&&c.turn>=1?{turn:c.turn,end:c.end&&c.end.r||null}:null;}
  function menuHTML(){
    if(typeof W2==='undefined'||typeof MAP2!=='undefined'&&!MAP2.on)return '';
    var sv=savedInfo(),h='<section class="stgm"><div><b>Bitva o Prahu</b><span>Tahové tažení o 57 městských částí: příjem z reálných dat, metro a tramvaje, mosty přes Vltavu, dominanty. Boj o Pražský hrad.</span></div><div class="stgb">';
    if(sv&&!sv.end)h+='<button class="tb pri" data-stg="go">Pokračovat (tah '+sv.turn+')</button><button class="tb" data-stg="new">Nové tažení</button>';
    else if(sv)h+='<button class="tb pri" data-stg="go">Prohlédnout konec ('+(sv.end==='win'?'vítězství':'prohra')+')</button><button class="tb" data-stg="new">Nové tažení</button>';
    else h+='<button class="tb pri" data-stg="new">Začít tažení</button>';
    return h+'</div></section>';
  }
  var menuAsk=null;
  function fromMenu(fresh,btn){
    var sv=savedInfo();
    if(fresh&&sv&&!sv.end&&!menuAsk){   // rozehrané tažení se nesmaže bez potvrzení (dvoustupňové tlačítko jako na liště)
      menuAsk=setTimeout(function(){menuAsk=null;if(btn&&btn.isConnected)btn.textContent='Nové tažení';},4000);
      if(btn){btn.textContent='Opravdu? Tažení v tahu '+sv.turn+' se smaže';btn.classList.add('danger');}
      return;
    }
    clearTimeout(menuAsk);menuAsk=null;
    STG_FRESH=!!fresh;STG_URL=true;W2.enter();   // staré uložení přepíše až open() novou hrou
  }
  api.menuHTML=menuHTML;api.fromMenu=fromMenu;api.savedInfo=savedInfo;
  api.open=open;api.close=close;api.select=select;api.pick=pickSector;api.refresh=refresh;api.act=act;api.sel=function(){return SEL;};api.labels=frameLabels;
  api.tex=function(){return TEX;};api.lines=function(){return LINES;};
  var tb=$('w2taz');if(tb)tb.addEventListener('click',function(){if(api.on)close();else open().catch(function(e){console.warn('Tažení:',e&&e.message||e);});});
  W2.hooks.enter.push(function(){if(STG_URL){STG_URL=false;open().catch(function(e){console.warn('Tažení:',e&&e.message||e);});}});
  W2.hooks.exit.push(function(){close();});
  W2.hooks.frame.push(function(){frameHook();});
  W2.hooks.label.push(function(W,Hh){frameLabels(W,Hh);});
  return api;
})();
window.__strateg=STRG;
window.__ppLoaded.push('42-strateg');
