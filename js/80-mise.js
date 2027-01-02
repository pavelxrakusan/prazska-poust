'use strict';
// Pražská poušť (beta) – jádro hry, část 80-mise: povýšení, skupiny, mise, ukládání; stavebnice misí MISD.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ================= stage 1: povýšení, skupiny, mise, ukládání =================
var VETXP=[10,26,50];
function gainXP(u,v){
  if(u&&v&&!u.osm&&u.team!==v.team&&u.team>=0){var hv=xpVal(v);if(v.hero){heroXP(u.team,hv*.5);if(u.team===ME)heroSay(ME,'kill',0,true);}
    if(u.hero){heroXP(u.team,hv);HERO[u.team].kills++;return;}
    var he=heroOf(u.team);if(he&&Math.hypot(he.x-u.x,he.z-u.z)<160)heroXP(u.team,hv*.35);}
  if(!u||u.b||u.dead||u.osm||!v)return;
  u.xp=(u.xp||0)+(v.b?(v.def.cost||300)/60:(v.def.cost||60)/18)*xpMul(u);
  var nv=u.xp>=VETXP[2]?3:(u.xp>=VETXP[1]?2:(u.xp>=VETXP[0]?1:0));
  if(nv>(u.vet||0)){u.vet=nv;var add=u.maxhp*.12;u.maxhp+=add;u.hp+=add;
    if(u.team===ME&&visNow(u.x,u.z)){msg(u.def.name+' povýšen: '+new Array(nv+1).join('★'),1800);auChime('ready');}}
}
function fmtT(s){s=Math.max(0,Math.floor(s));return Math.floor(s/60)+':'+('0'+(s%60)).slice(-2);}
var MISN=['Boj o Prahu','Mise 1 – Obrana Modřan','Mise 2 – Dobytí letiště','Mise 3 – Bouřková válka','Ovládni čtvrti'];
function missionTick(dt){
  if(MSTATE)return;   // mise ze stavebnice (MISD): úkoly kreslí misUI
  var o=$('obj');if(!o)return;
  if((!mission&&CAMPI<0)||state!=='play'){o.style.display='none';return;}
  o.style.display='block';missionT+=dt;   // '' by vrátilo display:none ze stylu #obj (lišta úkolů by nebyla vidět)
  var CMD=CAMPI>=0?CAMPD[CAMPI]:null;
  if(mission===1){var left=(CMD&&CMD.T||720)-missionT;o.textContent=(CMD?CMD.n:'Obrana Modřan')+' – vydrž '+fmtT(left)+' a nenech padnout velitelství';if(left<=0)endGame(true,'mission');}
  else if(mission===4){var nd=CMD&&CMD.need||5,ow=ownedCount(0);o.textContent=(CMD?CMD.n:'Ovládni čtvrti')+' – drž '+ow+' / '+nd+' sektorů';if(ow>=nd)endGame(true,'mission');}
  else if(mission===2){var S=SECTORS[AIRS];if(S.owner===0)airHold+=dt;else airHold=Math.max(0,airHold-dt*.5);
    o.textContent='Dobytí letiště – drž Letiště Točná: '+Math.floor(airHold)+' / 90 s';if(airHold>=90)endGame(true,'mission');}
  else if(mission===3){o.textContent=(CMD?CMD.n:'Bouřková válka')+' – zničte nepřátelské velitelství. Červi útočí často!';}
  else if(mission===0&&CMD){o.textContent=CMD.n+' – znič všechna nepřátelská velitelství nebo ovládni '+NEEDS+' sektorů';}
}
function applyMission(){
  var P=BASEP[0],E=BASEP[1],k,q;
  if(mission===1){
    credits[0]+=300;credits[1]+=700;
    water[0]+=100;fuel[0]+=150;water[1]+=100;fuel[1]+=150;
    ['mg','mg','rturret','rturret'].forEach(function(t,i){var a=i*1.57+.7;q=findFree(P[0]+Math.cos(a)*62,P[1]+Math.sin(a)*62,6,80);spawn(t,0,q[0],q[1]);});
    for(k=0;k<3;k++){q=findFree(P[0]+30+k*8,P[1]+40,5,80);spawn('tank',0,q[0],q[1]);}
    if(CAMPI<0)msg('Mise 1: Obrana Modřan – vydrž 12 minut',6000);
  }else if(mission===2){
    credits[0]+=600;var S=SECTORS[AIRS];S.owner=1;S.cap=-100;
    water[0]+=100;fuel[0]+=250;
    ['aa','aa','mg','mg','rturret'].forEach(function(t,i){var a=i*1.25;q=findFree(S.x+Math.cos(a)*70,S.z+Math.sin(a)*70,6,90);spawn(t,1,q[0],q[1]);});
    for(k=0;k<4;k++){q=findFree(S.x+k*10,S.z+120,5,80);spawn('tank',1,q[0],q[1]);}
    for(k=0;k<4;k++){q=findFree(P[0]+30+k*8,P[1]+40,5,80);spawn('tank',0,q[0],q[1]);}
    paintOwn();msg('Mise 2: Dobyj Letiště Točná a udrž ho 90 s',6000);
  }else if(mission===3){
    water[0]+=100;fuel[0]+=150;credits[0]+=400;nextWorm=50;msg('Mise 3: Bouřková válka – červ útočí často!',6000);
  }
}
// ---------- stavebnice misí (kampaň 2): data MISD, interpret misTick, rádio, nábor neutrálů, zamčené typy ----------
// Mise = data: {id, n, act, win, hw, b (briefing html), nen, el, sec (vítězství sektory), worm (s do prvního červa, jinak žádný), tod (denní doba na startu 0–1, např. .84 = noc; jen vizuál),
//   start:{units:[[typ,tým,x,z,klíč,podílHP]], hero:[x,z] (velitel s klíčem 'velitel'), hq:[x,z,['typ',…]] (naše malá základna na daném místě), base:false = bez naší základny, foe:false = bez nepřátelské, cr, water, fuel, lock:['typ']},
//   rec:[{id, r (m, výchozí 25), k (hláška), units:[[typ,x,z,klíč,podílHP]]}]  = neutrální skupiny k náboru (tým NEUT, přiblížením se přidají),
//   pat:[{who, pts:[[x,z],…], r (m, výchozí 60)}] = hlídky: nepřátelské jednotky s klíčem who chodí dokola po trase; spatří-li jednotku týmu 0 blíž než r (nebo na ni střílí), vyhlásí poplach (MSTATE.al),
//   obj:[{id, t, n (text), side, hid (skryté do akce obj), …}], trig:[{id, when:{t,…}, do:[akce]}], radio:{klíč:'text'}, solve:[…] (bot pro test)}.
// Souřadnice jsou v souřadnicích celé mapy 8 × 8 km (jako SEEDS), přepočet na výsek přes WOX/WOZ.
// Obtížnost: dif:true | [lehká,normální,těžká] (násobky počtu nepřátel, výchozí [1,2,3]; těžká navíc spouští vlny ×0,75 dřív). Položka spawnu má volitelně [… ,podílHP (0 = celé), posádka 1 (pěšák do nejbližší budovy do 70 m), od obtížnosti 0–2].
// Úkoly t: reach {x,z,r,who?,cnt?} | kill {who | x,z,r} | destroy {who | type} | hold {x,z,r,T} | escort {who,x,z,r} | rescue {who,x,z,r,cnt?} | heal {who,pct,all?} | survive {T} | collect {res:'cr'|'water'|'fuel',amt}
//   | charge {who,r,T} (nálož: jednotka týmu 0 do r m od cíle who T sekund → cíl vybuchne) | stealth {until} (bez poplachu do splnění úkolu until) | keep {who,cnt,until} (aspoň cnt jednotek who naživu do splnění until).
//   | have {type,cnt?} (tým 0 má aspoň cnt dokončených budov / jednotek typu type) | hero {st:'learn'|'cast'} (velitel se naučil první dovednost / použil schopnost; výukové mise).
//   who = klíč jednotky (e.mk) nebo skupiny náboru (e.mg); počítá se i posádka transportérů. Stav MSTATE.o[id]: 0 skryté, 1 aktivní, 2 splněné, 3 selhané.
// Spouštěče when.t: objDone/objFail {id} | area {x,z,r,who?} | time {T} | unitDead {id} | own {s: jméno sektoru} | recruited {id} | trig {id} | alarm | bridgeDown {x,z,r?} (most zničen, bridges:true) | all {w:[…]}; každý jen jednou (MSTATE.f).
// Akce a: obj {id} | radio {k} | spawn {units} | recruit {ids} | unlock/lock {types} | base {x,z,b:['typ',…]} | res {cr,water,fuel} | amove {who, x,z | tgt: klíč (poloha jednotky)} | win | lose.
// Simulace: misTick v pevném kroku (simTick po update), jen deterministický stav; rádio jen zapíše do RADQ, hlášku a řeč dělá misUI po snímku.
// Pozn.: stav mise je MSTATE (ne MIS: tak se jmenují rakety sila).
var NEUT=3,MISX={},MISSEL=null,MSTATE=null,RADQ=[],RADLOG=[],MISKEYRE=/^[a-z0-9_]{1,24}$/i;
var MISD=[];   // mise ze stavebnice: data jsou v mise-N.js (jedno dějství = jeden soubor, window.PP_MIS), naplní je misBuild níž
function misDef(id){if(typeof id!=='string')return null;for(var i=0;i<MISD.length;i++)if(MISD[i].id===id)return MISD[i];return Object.prototype.hasOwnProperty.call(MISX,id)?MISX[id]:null;}
function misWin(d){var hw=d.hw===3000||d.nen===2?3000:2000,w=winOf(WINS[d.win]||WINS.klasik,hw);if(d.w2===true&&MAP2.on&&Array.isArray(d.wc)&&isNum(d.wc[0])&&isNum(d.wc[1]))w=winClamp(d.wc[0],d.wc[1],hw);return MAP2.on?m2MisFit(d,w):w;}   // beta2: výsek posunutý tak, aby obsáhl body mise
// spuštění mise (id z MISD nebo objekt pro testy); jiný výsek = přenačtení stránky přes #boot {mis2:id}
function misLoad(m,c2){
  var d=typeof m==='string'?misDef(m):m;
  if(!d||typeof d!=='object'||typeof d.id!=='string'||MP.on)return false;
  if(typeof m==='object'&&MISD.indexOf(d)<0)MISX[d.id]=d;
  if(d.w2===true&&!MAP2.on){msg('Tato mise potřebuje nová mapová data (ne režim #legacy).',6000);return false;}   // souřadnice ve světě W2
  C2RUN=c2===true&&!!CAMP2&&MISD.indexOf(d)>=0&&camp2Ids().indexOf(d.id)>=0;   // mise kampaně 2 (velitel z CAMP2, výhra zapíše postup)
  if(d.win&&(MISD.indexOf(d)>=0||((d.zones||d.bridges||d.metro||d.flood)&&MISX[d.id]===d))){var w=misWin(d);if(!sameWin(w)||(d.metroD&&MET.rawD===null&&BOOT.mis2!==d.id)){menuFac=menuFac||'pra';rebootTo(w,C2RUN?{mis2:d.id,c2:1,auto:1}:{mis2:d.id,auto:1});return 'reboot';}}
  if(d.bridges&&!brgMisOk(d))return false;   // úkol bridge / cross bez mostu ve výseku: nespouštět (39-mosty)
  if(d.flood&&!fldMisOk(d))return false;   // povodeň bez dat záplav ve výseku: nespouštět (43-povoden)
  if(d.metro&&!metMisOk(d))return false;   // úkol metro bez stanic ve výseku: nespouštět (41-metro)
  if(d.zones&&!zonMisOk(d))return false;   // úkol zone bez zóny ve výseku: nespouštět (hláška v zonMisOk, 37-zony)
  CAMPI=-1;MISSEL=d;newGame();state='play';hideMenu();return true;
}
function misKeyOk(k){return typeof k==='string'&&MISKEYRE.test(k)?k:undefined;}
function misLocked(team,type){return team===0&&!!MSTATE&&MSTATE.lock[type]===1;}
// souřadnice mise → výsek: celá stará mapa; beta2 (MAP2.on): přes svět W2 (LEGX, 36-mapa2), proto oba argumenty; mise s w2:true: svět W2 přímo
// mise s w2:true (dějství IV a dál, mise-4.js) mají souřadnice rovnou ve světě W2 (S-JTSK, world_x = E − E0, world_z = −(N − N0)), bez převodu LEGX
function misLXd(d,x,z){return (d&&d.w2===true?x:(MAP2.on?legP(LEGX.x,x,z||0):x))-WOX;}function misLZd(d,x,z){return (d&&d.w2===true?z:(MAP2.on?legP(LEGX.z,x||0,z):z))-WOZ;}
function misLX(x,z){return misLXd(MISSEL,x,z);}function misLZ(x,z){return misLZd(MISSEL,x,z);}
// převod staré mapy → výsek bez ohledu na misi (jména míst SEEDS, pevné prvky Modřan): jen ten starý převod
function legLX(x,z){return (MAP2.on?legP(LEGX.x,x,z||0):x)-WOX;}function legLZ(x,z){return (MAP2.on?legP(LEGX.z,x||0,z):z)-WOZ;}
function misClear(t){   // odstraní všechny entity týmu t (mise bez základny)
  ents.forEach(function(e){if(e.team!==t||e.dead)return;scene.remove(e.mesh);ugFree(e.mesh);if(e.b)markDyn(e,-1);e.dead=true;});
  ents=ents.filter(function(e){return !e.dead;});sgReset();
  GARB.slice().forEach(function(bi){var b=BINFO[bi];if(b&&b.gq&&b.gt===t)garDrop(b);});   // i posádky budov týmu t (38-budovy-vyska)
}
function misSpawn(type,team,gx,gz,mk,mg,hpf,gar){
  if(!Object.prototype.hasOwnProperty.call(DEF,type)||!(team>=0&&team<=NEUT)||!isNum(gx)||!isNum(gz))return null;
  if(team===NEUT&&(type==='hero'||DEF[type].b))return null;
  var x=cl(misLX(gx,gz),-HALF+40,HALF-40),z=cl(misLZ(gx,gz),-HALF+40,HALF-40),q=DEF[type].air?[x,z]:findFree(x,z,(DEF[type].r||3)+1,80,!!DEF[type].veh);
  if(!DEF[type].air&&!DEF[type].b&&!DEF[type].veh){var qi=Math.floor((q[0]+HALF)/CS),qj=Math.floor((q[1]+HALF)/CS);   // pěchota na buňce, kterou hledání cesty nepovažuje za průchozí (po odebrání sousedů): nejbližší průchozí buňka
    if(!walkC(qi,qj)){var qf=nearestFree(qi,qj,20,walkC);if(qf)q=[qf[0]*CS-HALF+CS/2,qf[1]*CS-HALF+CS/2];}}
  var e=spawn(type,team,q[0],q[1]);
  if(mk)e.mk=mk;if(mg)e.mg=mg;if(isNum(hpf)&&hpf>0&&hpf<1)e.hp=Math.max(1,e.maxhp*hpf);
  if(MSTATE){if(mk)MSTATE.k[mk]=1;if(mg)MSTATE.k[mg]=1;}
  if(gar)misGarr(e);   // posádka budovy: pěšák zmizí v nejbližší vhodné budově (38-budovy-vyska)
  return e;
}
// posádka z mise (položka spawnu s příznakem gar): pěšák (ne velitel) do nejbližší budovy do 70 m, která má volné místo pro jeho tým; bez ní zůstane venku. Deterministické (nejbližší, při shodě nižší bi)
function misGarr(e){
  if(!GAR.on||e.b||e.hero||!infOk(e.type))return false;
  var best=null,bd=1e18;
  bldNear(e.x,e.z,70,function(b){if(garFree(b,e.team)<1)return;var dd=Math.hypot(b.x-e.x,b.z-e.z);if(dd<bd||(dd===bd&&b.bi<best.bi)){bd=dd;best=b;}});
  if(!best)return false;
  garStow(best,e);return true;
}
// obtížnost misí: mise s příznakem dif (true = násobky [1,2,3], nebo pole tří čísel 0,4–6; pod 1 jednotky ubere) násobí počet nepřátel (týmy 1 a 2, jen pozemní jednotky) ve startu a ve vlnách podle diff (easy/normal/hard);
// těžká obtížnost spouští vlny dřív (×0,75 u spouštěčů se spawnem). Položka spawnu [typ,tým,x,z,klíč,podílHP,posádka,od obtížnosti 0–2]. Jen data a pevné pořadí, žádná náhoda.
function misDifLv(){return diff==='hard'?2:(diff==='normal'?1:0);}
function misDifM(d){var v=d&&d.dif;if(!v)return 1;var a=Array.isArray(v)?v:[1,2,3];return a[misDifLv()];}
function misXp(L,d){
  var lv=misDifLv(),m=misDifM(d),out=[],c=0,i,j,u,q,k;
  for(i=0;i<L.length;i++){u=L[i];if(isNum(u[7])&&u[7]>lv)continue;
    if(m!==1&&(u[1]===1||u[1]===2)&&Object.prototype.hasOwnProperty.call(DEF,u[0])&&!DEF[u[0]].b&&!DEF[u[0]].air){
      k=Math.floor(m*(c+1)+.5)-Math.floor(m*c+.5);c++;   // m < 1: část jednotek se vynechá (rovnoměrně), m > 1: přibudou kopie
      if(k<1)continue;
      out.push(u);
      for(j=1;j<k;j++){q=u.slice();q[2]=u[2]+(j%2?1:-1)*(5+2*j);q[3]=u[3]+(j%3-1)*5+3;out.push(q);}continue;}
    out.push(u);}
  if(d&&d.dif){var bl=out.filter(function(q){return Object.prototype.hasOwnProperty.call(DEF,q[0])&&DEF[q[0]].b;});if(bl.length)out=bl.concat(out.filter(function(q){return bl.indexOf(q)<0;}));}   // věže se postaví první: pěchota se jim při hledání volného místa vyhne
  return out;
}
// naše základna na místě mise: velitelství (x,z celé mapy) a budovy ze seznamu kolem něj (akce base, start.hq)
function misBase(gx,gz,list){
  if(!isNum(gx)||!isNum(gz))return;
  var q=findFree(cl(misLX(gx,gz),-HALF+60,HALF-60),cl(misLZ(gx,gz),-HALF+60,HALF-60),30,200);spawn('hq',0,q[0],q[1]);BASEP[0]=[q[0],q[1]];
  (Array.isArray(list)?list:[]).slice(0,8).forEach(function(t,k){
    if(!Object.prototype.hasOwnProperty.call(DEF,t)||!DEF[t].b||t==='hq')return;
    var a=k*2.2+.6,p=findFree(q[0]+Math.cos(a)*58,q[1]+Math.sin(a)*58,DEF[t].r+3,160);spawn(t,0,p[0],p[1]);});
  if(MSTATE)MSTATE.base=true;refreshPanel();
}
// voláno z newGame po campApply: připraví mapu podle MISSEL.start
function misApply(){
  simEnvApply();   // datum, noc a mlha pro simulaci (75-pocasi-ai)
  fldReset();   // povodeň (43-povoden): nová hra = bez povodně, spuštění podle mise / tažení
  MSTATE=null;RADQ.length=0;RADLOG.length=0;
  var d=MISSEL;if(!d){refreshPanel();return;}
  var S=d.start||{},M=MSTATE={d:d,o:{},f:{},t:0,p:{},k:{},lock:{},rec:{},base:S.base!==false,al:0,ax:0,az:0};
  if(S.base===false||S.hq)misClear(0);
  if(S.foe===false){misClear(1);misClear(2);}
  if(S.base===false||S.foe===false){SECTORS.forEach(function(Q){Q.owner=-1;Q.cap=0;Q.contest=0;Q.who=1;});paintOwn();}
  if(isNum(S.cr))credits[0]=S.cr;if(isNum(S.water))water[0]=S.water;if(isNum(S.fuel))fuel[0]=S.fuel;
  (S.lock||[]).forEach(function(t){if(Object.prototype.hasOwnProperty.call(DEF,t))M.lock[t]=1;});
  (d.obj||[]).forEach(function(o){M.o[o.id]=o.hid?0:1;});
  if(C2RUN&&CAMP2)camp2HeroApply();   // kampaň 2: velitel s úrovní, stromem a výbavou z postupu (před spawnem)
  if(Array.isArray(S.hq))misBase(S.hq[0],S.hq[1],S.hq[2]);   // malá základna na místě mise (místo náhodné)
  if(Array.isArray(S.hero))misSpawn('hero',0,S.hero[0],S.hero[1],'velitel');   // velitel sám (klíč 'velitel')
  misXp(S.units||[],d).forEach(function(u){misSpawn(u[0],u[1],u[2],u[3],misKeyOk(u[4]),undefined,u[5],u[6]);});
  M.tk={};if(d.dif&&misDifLv()===2)(d.trig||[]).forEach(function(g){if((g.do||[]).some(function(a){return a&&a.a==='spawn';}))M.tk[g.id]=.75;});   // těžká: vlny dřív
  if(C2RUN&&CAMP2){camp2IfChoice(d);camp2SqSpawn(d);}   // kampaň 2: start podle volby cesty a družina veteránů (jen z uloženého postupu, deterministicky)
  (d.rec||[]).forEach(function(g){M.rec[g.id]=0;(g.units||[]).forEach(function(u){misSpawn(u[0],NEUT,u[1],u[2],misKeyOk(u[3]),g.id,u[4]);});});
  SECOFF=!d.sec;holdT=[0,0,0];nextWorm=isNum(d.worm)?d.worm:1e9;
  // předehřátí: modely naverbovaných typů v barvě týmu 0 se upečou teď (start mise), ne až při náboru uprostřed hry; modely týmu 3 vznikly spawnem výš
  (d.rec||[]).forEach(function(g){(g.units||[]).forEach(function(u){if(Object.prototype.hasOwnProperty.call(DEF,u[0]))ugFree(modelOf(u[0],0));});});
  // mlha: bez původní základny se začíná neprozkoumaně (jen to, co vidí jednotky mise)
  VISS.forEach(function(v){v.fill(0);});EXPS.forEach(function(v){v.fill(0);});FOGD.fill(0);ents.forEach(function(e){if(e.b)e.seen=false;});fogUpdate(true);
  var f=ents.find(function(e){return e.team===0&&!e.dead;});if(f){cam.x=f.x;cam.z=f.z+30;}
  refreshPanel();
}
function misNoBase(){return !!MSTATE&&!MSTATE.base;}   // mise bez základny (do akce base): stavební lišta se nenabízí
// kontrola dat mise: každý odkaz (who, id, k, rec, obj, typy jednotek, kroky solve) existuje; vrací seznam chyb (prázdný = v pořádku)
var MISOT={reach:1,kill:1,destroy:1,hold:1,escort:1,rescue:1,heal:1,survive:1,collect:1,charge:1,stealth:1,keep:1,have:1,hero:1,zone:1,bridge:1,cross:1,metro:1},MISWT={objDone:1,objFail:1,area:1,time:1,unitDead:1,own:1,recruited:1,trig:1,alarm:1,all:1,zthr:1,zlost:1,bridgeDown:1},MISAT={obj:1,radio:1,spawn:1,recruit:1,unlock:1,lock:1,base:1,res:1,amove:1,win:1,lose:1};
function misCheck(d){
  var E=[],has=Object.prototype.hasOwnProperty;
  if(!d||typeof d!=='object')return ['mise není objekt'];
  if(typeof d.id!=='string'||!d.id)E.push('chybí id');
  if(d.w2!==undefined&&typeof d.w2!=='boolean')E.push('w2: čekám true / false');
  if(d.wc!==undefined&&(d.w2!==true||!Array.isArray(d.wc)||!isNum(d.wc[0])||!isNum(d.wc[1])))E.push('wc: čekám [x,z] (střed výseku) a w2:true');
  if(d.zo!==undefined){var ZO=d.zo;if(!ZO||typeof ZO!=='object'||Array.isArray(ZO)||!d.zones||Object.keys(ZO).some(function(k){return ['odboj','klany','syndikat'].indexOf(ZO[k])<0;}))E.push('zo: čekám {id zóny: odboj|klany|syndikat} a zones:true');
    else if(typeof ZDATA!=='undefined'&&ZDATA&&Object.keys(ZO).some(function(k){return !ZDATA.some(function(q){return q.id===k;});}))E.push('zo: neznámé id zóny ('+Object.keys(ZO).filter(function(k){return !ZDATA.some(function(q){return q.id===k;});}).join(', ')+')');}   // seznam zón z 37-zony; než se data zón načtou, se id nekontroluje
  var obj={},trg={},rec={},keys={},rad=d.radio&&typeof d.radio==='object'?d.radio:{};
  function unit(u,where,neu){if(!Array.isArray(u)||!has.call(DEF,u[0])){E.push(where+': neznámý typ '+(u&&u[0]));return;}
    if(!neu&&((u[6]!==undefined&&u[6]!==0&&u[6]!==1&&typeof u[6]!=='boolean')||(u[7]!==undefined&&!(u[7]===0||u[7]===1||u[7]===2))))E.push(where+': špatná posádka (6) nebo obtížnost (7) u '+u[0]);var k=neu?u[3]:u[4];if(k!==undefined){if(!misKeyOk(k))E.push(where+': špatný klíč '+k);else keys[k]=1;}}
  var S=d.start||{};(S.units||[]).forEach(function(u){unit(u,'start');});
  if(S.squad!==undefined&&typeof S.squad!=='boolean')E.push('start.squad: čekám true / false');
  // start.ifChoice:{klíč volby:{id zvolené mise:{cr,water,fuel (přičte se), units:[…] (jako start.units), r: klíč hlášky}}} – jen v kampani 2 podle CAMP2.choice
  if(S.ifChoice!==undefined){var IC=S.ifChoice;
    if(!IC||typeof IC!=='object'||Array.isArray(IC))E.push('start.ifChoice: čekám objekt');
    else Object.keys(IC).forEach(function(k){var V=IC[k];if(!misKeyOk(k))E.push('start.ifChoice: špatný klíč '+k);
      if(!V||typeof V!=='object'||Array.isArray(V)){E.push('start.ifChoice '+k+': čekám objekt');return;}
      Object.keys(V).forEach(function(o){var P=V[o],w='start.ifChoice '+k+'.'+o;
        if(!misKeyOk(o)||!P||typeof P!=='object'||Array.isArray(P)){E.push(w+': čekám objekt');return;}
        ['cr','water','fuel'].forEach(function(r){if(P[r]!==undefined&&!isNum(P[r]))E.push(w+': '+r+' není číslo');});
        if(P.units!==undefined&&!Array.isArray(P.units))E.push(w+': units není pole');else (P.units||[]).forEach(function(u){unit(u,w);});
        if(P.r!==undefined&&!has.call(rad,P.r))E.push(w+': chybí hláška '+P.r);});});}
  (S.lock||[]).forEach(function(t){if(!has.call(DEF,t))E.push('start.lock: neznámý typ '+t);});
  if(S.res2!==undefined&&typeof S.res2!=='boolean')E.push('start.res2: čekám true / false');
  if(S.rs!==undefined){if(!Array.isArray(S.rs)||S.rs.length>12)E.push('start.rs: čekám pole nejvýš 12 zdrojů');
    else S.rs.forEach(function(q,i){if(!q||(q.k!=='w'&&q.k!=='f')||!isNum(q.x)||!isNum(q.z)||(q.name!==undefined&&(typeof q.name!=='string'||q.name.length>40)))E.push('start.rs '+i+': čekám {k:"w"|"f", x, z, name}');});}
  function pt(p){return Array.isArray(p)&&isNum(p[0])&&isNum(p[1]);}
  function blds(l,where){if(l!==undefined&&!Array.isArray(l)){E.push(where+': seznam budov není pole');return;}(l||[]).forEach(function(t){if(!has.call(DEF,t)||!DEF[t].b||t==='hq')E.push(where+': neznámá budova '+t);});}
  if(S.hero!==undefined){if(!pt(S.hero))E.push('start.hero: čekám [x,z]');keys.velitel=1;}
  if(S.hq!==undefined){if(!Array.isArray(S.hq)||!pt(S.hq))E.push('start.hq: čekám [x,z,[budovy]]');else blds(S.hq[2],'start.hq');}
  if(d.tod!==undefined&&!(isNum(d.tod)&&d.tod>=0&&d.tod<1))E.push('tod: čekám číslo 0–1');
  if(d.date!==undefined){var DT=d.date;if(!DT||typeof DT!=='object'||Array.isArray(DT)||!(isNum(DT.doy)&&DT.doy>=1&&DT.doy<=365&&Math.floor(DT.doy)===DT.doy)||!(isNum(DT.tod)&&DT.tod>=0&&DT.tod<1))E.push('date: čekám {doy: 1–365, tod: 0–1}');}
  if(d.fog!==undefined){var FG=d.fog;if(!FG||typeof FG!=='object'||Array.isArray(FG)||!isNum(FG.h)||FG.h<-100||FG.h>2000||!isNum(FG.k)||FG.k<0||FG.k>1)E.push('fog: čekám {h: výška v m n. m., k: 0–1}');}
  if(d.flood!==undefined){var FL=d.flood;
    if(!FL||typeof FL!=='object'||Array.isArray(FL)||!(isNum(FL.lvl)&&FL.lvl>=1&&FL.lvl<=4&&Math.floor(FL.lvl)===FL.lvl))E.push('flood: čekám {lvl: 1–4, at?, step?, weir?, walls?}');
    else{if(FL.at!==undefined&&!(isNum(FL.at)&&FL.at>=0&&FL.at<=3600))E.push('flood.at: čekám sekundy 0–3600');
      if(FL.step!==undefined&&!(isNum(FL.step)&&FL.step>=0&&FL.step<=600))E.push('flood.step: čekám sekundy 0–600');
      if(FL.weir!==undefined&&typeof FL.weir!=='boolean')E.push('flood.weir: čekám true / false');
      if(FL.walls!==undefined&&(!Array.isArray(FL.walls)||FL.walls.length>6||!FL.walls.every(function(w){return Array.isArray(w)&&isNum(w[0])&&isNum(w[1])&&(w[2]===undefined||isNum(w[2]));})))E.push('flood.walls: čekám nejvýš 6 bodů [x,z,r?]');}}
  (d.rec||[]).forEach(function(g){if(!misKeyOk(g.id))E.push('rec: špatné id '+g.id);rec[g.id]=1;keys[g.id]=1;if(g.k!==undefined&&!has.call(rad,g.k))E.push('rec '+g.id+': chybí hláška '+g.k);(g.units||[]).forEach(function(u){unit(u,'rec '+g.id,true);});});
  (d.trig||[]).forEach(function(t){(t.do||[]).forEach(function(a){if(a&&a.a==='spawn')(a.units||[]).forEach(function(u){unit(u,'trig '+t.id+' spawn');});});});
  (d.obj||[]).forEach(function(o){if(has.call(obj,o.id))E.push('obj: duplicitní '+o.id);obj[o.id]=1;});
  (d.trig||[]).forEach(function(t){if(has.call(trg,t.id))E.push('trig: duplicitní '+t.id);trg[t.id]=1;});
  if(!(d.obj||[]).some(function(o){return !o.side;}))E.push('žádný hlavní úkol');
  (d.obj||[]).forEach(function(o){if(!MISOT[o.t])E.push('obj '+o.id+': neznámý typ '+o.t);if(o.who!==undefined&&!keys[o.who])E.push('obj '+o.id+': neznámé who '+o.who);
    if((o.t==='charge'||o.t==='keep')&&o.who===undefined)E.push('obj '+o.id+': chybí who');
    if((o.t==='stealth'||o.t==='keep')&&!obj[o.until])E.push('obj '+o.id+': neznámý úkol until '+o.until);
    if(o.t==='keep'&&!(o.cnt>0))E.push('obj '+o.id+': chybí cnt');
    if(o.t==='have'&&!has.call(DEF,o.type))E.push('obj '+o.id+': neznámý typ '+o.type);
    if(o.t==='hero'&&o.st!=='learn'&&o.st!=='cast')E.push('obj '+o.id+': st má být learn / cast');
    if(o.t==='zone'&&(typeof o.z!=='string'||!d.zones))E.push('obj '+o.id+': zone potřebuje z (id dominanty) a zones:true');
    if(o.t==='metro'&&(!d.metro||!(o.cnt>0)))E.push('obj '+o.id+': metro potřebuje cnt a metro:true');
    if((o.t==='bridge'||o.t==='cross')&&(!d.bridges||!isNum(o.x)||!isNum(o.z)))E.push('obj '+o.id+': '+o.t+' potřebuje x, z (bod u mostu) a bridges:true');
    if(o.t==='cross'&&(!isNum(o.x2)||!isNum(o.z2)||!(o.cnt>0)))E.push('obj '+o.id+': cross potřebuje x2, z2 (náš břeh) a cnt');});
  if(d.dif!==undefined&&d.dif!==true&&!(Array.isArray(d.dif)&&d.dif.length===3&&d.dif.every(function(v){return isNum(v)&&v>=.4&&v<=6;})))E.push('dif: čekám true nebo pole tří čísel 0,4–6 (lehká, normální, těžká)');
  if(d.pat!==undefined&&!Array.isArray(d.pat))E.push('pat: není pole');
  (Array.isArray(d.pat)?d.pat:[]).forEach(function(p,i){if(!p||!keys[p.who])E.push('pat '+i+': neznámé who '+(p&&p.who));
    if(!p||!Array.isArray(p.pts)||p.pts.length<2||!p.pts.every(pt))E.push('pat '+i+': trasa potřebuje aspoň 2 body [x,z]');
    if(p&&p.r!==undefined&&!(p.r>0))E.push('pat '+i+': špatné r');});
  function when(w,id){if(!w||!MISWT[w.t]){E.push('trig '+id+': neznámá podmínka '+(w&&w.t));return;}
    if((w.t==='objDone'||w.t==='objFail')&&!obj[w.id])E.push('trig '+id+': neznámý úkol '+w.id);
    if(w.t==='recruited'&&!rec[w.id])E.push('trig '+id+': neznámá skupina '+w.id);
    if(w.t==='trig'&&!trg[w.id])E.push('trig '+id+': neznámý spouštěč '+w.id);
    if(w.t==='unitDead'&&!keys[w.id])E.push('trig '+id+': neznámý klíč '+w.id);
    if(w.t==='area'&&w.who!==undefined&&!keys[w.who])E.push('trig '+id+': neznámé who '+w.who);
    if(w.t==='bridgeDown'&&(!d.bridges||!isNum(w.x)||!isNum(w.z)))E.push('trig '+id+': bridgeDown potřebuje x, z (bod u mostu) a bridges:true');
    if(w.t==='all')(w.w||[]).forEach(function(q){when(q,id);});}
  (d.trig||[]).forEach(function(t){when(t.when,t.id);(t.do||[]).forEach(function(a){
    if(!a||!MISAT[a.a]){E.push('trig '+t.id+': neznámá akce '+(a&&a.a));return;}
    if(a.a==='obj'&&!obj[a.id])E.push('trig '+t.id+': akce obj na neznámý úkol '+a.id);
    if(a.a==='radio'&&!has.call(rad,a.k))E.push('trig '+t.id+': chybí hláška '+a.k);
    if(a.a==='recruit')(a.ids||[]).forEach(function(g){if(!rec[g])E.push('trig '+t.id+': neznámá skupina '+g);});
    if((a.a==='unlock'||a.a==='lock'))(a.types||[]).forEach(function(q){if(!has.call(DEF,q))E.push('trig '+t.id+': neznámý typ '+q);});
    if(a.a==='amove'&&!keys[a.who])E.push('trig '+t.id+': neznámé who '+a.who);
    if(a.a==='amove'&&a.tgt!==undefined&&!keys[a.tgt])E.push('trig '+t.id+': neznámý cíl tgt '+a.tgt);
    if(a.a==='base'){if(!isNum(a.x)||!isNum(a.z))E.push('trig '+t.id+' base: chybí x,z');blds(a.b,'trig '+t.id+' base');}});});
  (d.solve||[]).forEach(function(st,i){if(!Array.isArray(st))return;
    if((st[0]==='move'||st[0]==='amove')&&st[1]!=='all'&&!keys[st[1]])E.push('solve '+i+': neznámé who '+st[1]);
    if(st[0]==='wait'&&st[1]==='at'&&st[2]!=='all'&&!keys[st[2]])E.push('solve '+i+': neznámé who '+st[2]);
    if(st[0]==='wait'&&st[1]==='obj'&&!obj[st[2]])E.push('solve '+i+': neznámý úkol '+st[2]);
    if(st[0]==='wait'&&st[1]==='rec'&&!rec[st[2]])E.push('solve '+i+': neznámá skupina '+st[2]);});
  return E;
}
// sestavení misí a dějství z datových souborů mise-N.js: P = window.PP_MIS = [{act, n, ids:[pořadí v menu vč. c0–c5], mis:[mise]}]
// vrací {mis, acts, err}; neplatné dějství, neplatná mise (misCheck), duplicitní id a neznámá položka v ids se vynechá (console.warn, err++),
// dějství bez položek se nezobrazí. Volá se jednou při načtení (CAMP2ACTS), CAMPCONV musí být už definované.
function misBuild(P){
  var mis=[],acts=[],seen={},used={},err=0,has=Object.prototype.hasOwnProperty;
  function warn(s){console.warn('Mise: '+s);err++;}
  var L=(Array.isArray(P)?P:[]).filter(function(A){
    if(A&&typeof A==='object'&&isNum(A.act)&&typeof A.n==='string'&&Array.isArray(A.ids)&&Array.isArray(A.mis))return true;
    warn('neplatné dějství ve window.PP_MIS, vynechávám');return false;});
  L=L.map(function(A,i){return [A,i];}).sort(function(a,b){return a[0].act-b[0].act||a[1]-b[1];}).map(function(q){return q[0];});
  L.forEach(function(A){A.mis.forEach(function(d){
    var id=d&&typeof d==='object'&&typeof d.id==='string'?d.id:'?';
    if(has.call(seen,id)){warn('duplicitní id '+id+' (dějství '+A.act+'), vynechávám');return;}
    var E=misCheck(d);if(E.length){warn('mise '+id+' neprošla kontrolou, vynechávám: '+E.join('; '));return;}
    seen[id]=1;mis.push(d);});});
  var chk={},inch={};   // volby cesty: klíč → id možností
  L.forEach(function(A){var ids=[],ch=[];
    A.ids.forEach(function(id){
      if(typeof id!=='string'||(!has.call(seen,id)&&CAMPCONV.indexOf(id)<0)){warn('dějství '+A.act+': neznámá mise '+id+', vynechávám');return;}
      if(has.call(used,id)){warn('dějství '+A.act+': mise '+id+' už je v menu, vynechávám');return;}
      used[id]=1;ids.push(id);});
    // volba cesty A.choice:[{key, n, ids:[≥2 mise ze stavebnice za sebou v ids]}]: hraje se jedna, výhra ji zapíše do CAMP2.choice[key], ostatní se zavřou
    if(A.choice!==undefined&&!Array.isArray(A.choice))warn('dějství '+A.act+': choice není pole, vynechávám');
    (Array.isArray(A.choice)?A.choice:[]).forEach(function(g){
      var k=g&&misKeyOk(g.key),gi=g&&Array.isArray(g.ids)?g.ids:[],pos=gi.map(function(id){return ids.indexOf(id);});
      if(!k||has.call(chk,k)||gi.length<2||gi.length>4){warn('dějství '+A.act+': neplatná volba '+(g&&g.key)+', vynechávám');return;}
      if(pos.some(function(p,i){return p<0||CAMPCONV.indexOf(gi[i])>=0||has.call(inch,gi[i])||(i>0&&p!==pos[i-1]+1);})){warn('volba '+k+': možnosti musí být mise ze stavebnice za sebou v dějství, vynechávám');return;}
      chk[k]=gi.slice();gi.forEach(function(id){inch[id]=1;});ch.push({key:k,n:typeof g.n==='string'?g.n.slice(0,80):'',ids:gi.slice()});});
    // volné pořadí A.free:{need:N, final:'id'}: všechny mise dějství kromě finále jsou otevřené najednou, finále po splnění N z nich (bez voleb cesty)
    var fr=null;
    if(A.free!==undefined){var F=A.free;
      if(!F||typeof F!=='object'||Array.isArray(F)||typeof F.final!=='string'||ids.indexOf(F.final)<0||!isNum(F.need)||F.need<1||Math.floor(F.need)!==F.need||F.need>ids.length-1||ch.length)warn('dějství '+A.act+': neplatné free (čekám {need: 1…počet misí − 1, final: id mise v dějství}, bez choice), vynechávám');
      else fr={need:F.need,final:F.final};}
    if(ids.length)acts.push({n:A.n,ids:ids,ch:ch,free:fr});});
  mis.forEach(function(d){var IC=d.start&&d.start.ifChoice;if(!IC)return;   // odkazy start.ifChoice na existující volby a jejich možnosti
    Object.keys(IC).forEach(function(k){if(!has.call(chk,k)){warn('mise '+d.id+': ifChoice na neznámou volbu '+k);return;}
      Object.keys(IC[k]).forEach(function(o){if(chk[k].indexOf(o)<0)warn('mise '+d.id+': ifChoice '+k+' na neznámou možnost '+o);});});});
  return {mis:mis,acts:acts,err:err};
}
// počty jednotek s klíčem k (mk nebo skupina mg, i posádka transportérů): MC.all živé, MC.own týmu 0, MC.inA týmu 0 v kruhu (x,z,r), MC.hp nejvyšší podíl HP u týmu 0
var MC={all:0,own:0,inA:0,hp:0,lo:1};   // lo = nejnižší podíl HP u týmu 0
function misC1(t,ex,ez,hp,mh,x,z,r){MC.all++;if(t!==0)return;MC.own++;if(r>0&&Math.hypot(ex-x,ez-z)<=r)MC.inA++;var f=mh>0?hp/mh:0;if(f>MC.hp)MC.hp=f;if(f<MC.lo)MC.lo=f;}
function misCount(k,x,z,r){
  MC.all=0;MC.own=0;MC.inA=0;MC.hp=0;MC.lo=1;
  for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead)continue;
    if(e.mk===k||e.mg===k)misC1(e.team,e.x,e.z,e.hp,e.maxhp,x,z,r);
    if(e.cargo)for(var j=0;j<e.cargo.length;j++){var c=e.cargo[j];if(c.mk===k||c.mg===k)misC1(e.team,e.x,e.z,c.h,c.mh,x,z,r);}}
  if(GARB.length)garMis(k,x,z,r);   // posádky budov (38-budovy-vyska)
  if(MET.G.length)metMis(k,x,z,r);   // cestující metra (41-metro)
  return MC;
}
// jednotky týmu t (t<0 = nepřátelé týmu 0: týmy 1 a 2) v kruhu; budovy jen u nepřátel
function misIn(t,x,z,r){var n=0;for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.osm)continue;
  if(t<0?(e.team!==1&&e.team!==2):(e.team!==t||e.b))continue;if(Math.hypot(e.x-x,e.z-z)<=r)n++;}
  if(GARB.length)n+=garIn(t,x,z,r);   // posádky budov (38-budovy-vyska)
  return n;}
function misObj(o,dt){   // nový stav aktivního úkolu (1 = trvá, 2 = splněn, 3 = selhal)
  var M=MSTATE,x=misLX(o.x||0,o.z||0),z=misLZ(o.x||0,o.z||0),r=o.r||40,c;
  switch(o.t){
  case 'reach':if(o.who){c=misCount(o.who,x,z,r);return c.inA>=(o.cnt||1)?2:(M.k[o.who]&&!c.all?3:1);}return misIn(0,x,z,r)>=(o.cnt||1)?2:1;
  case 'kill':case 'destroy':
    if(o.who){c=misCount(o.who,0,0,0);return M.k[o.who]&&!c.all?2:1;}
    if(o.type){for(var i=0;i<ents.length;i++){var e=ents[i];if(!e.dead&&(e.team===1||e.team===2)&&e.type===o.type)return 1;}return GARB.length&&garTy(-1,o.type)?1:2;}
    return misIn(-1,x,z,r)?1:2;
  case 'hold':
    var mine=misIn(0,x,z,r),foe=misIn(-1,x,z,r);
    if(mine&&!foe)M.p[o.id]=(M.p[o.id]||0)+dt;else if(foe&&!mine)M.p[o.id]=Math.max(0,(M.p[o.id]||0)-dt);
    return M.p[o.id]>=(o.T||30)?2:1;
  case 'escort':case 'rescue':c=misCount(o.who,x,z,r);if(c.inA>=(o.cnt||1))return 2;return M.k[o.who]&&c.all<(o.cnt||1)?3:1;
  case 'heal':c=misCount(o.who,0,0,0);if(!c.all)return M.k[o.who]?3:1;if(o.all)return c.own===c.all&&c.lo*100>=(o.pct||90)?2:1;return c.own&&c.hp*100>=(o.pct||90)?2:1;
  case 'charge':return misCharge(o,dt);
  case 'have':var hn=0;for(var hi=0;hi<ents.length;hi++){var he=ents[hi];if(!he.dead&&he.team===0&&he.type===o.type&&(!he.b||he.prog>=1))hn++;}if(GARB.length)hn+=garTy(0,o.type);return hn>=(o.cnt||1)?2:1;
  case 'hero':var HS0=HERO[0];if(o.st==='learn')return HS0.tree.length>0?2:1;return (HS0.cd[0]>0||HS0.cd[1]>0||HS0.cd[2]>0)?2:1;
  case 'stealth':return M.o[o.until]===2?2:(M.al?3:1);   // splnění má přednost (poplach po náloži úkol neshodí)
  case 'keep':c=misCount(o.who,0,0,0);if(M.k[o.who]&&c.all<o.cnt)return 3;return M.o[o.until]===2?2:1;
  case 'survive':M.p[o.id]=(M.p[o.id]||0)+dt;return M.p[o.id]>=(o.T||60)?2:1;
  case 'collect':var v=o.res==='water'?water[0]:(o.res==='fuel'?fuel[0]:credits[0]);return v>=(o.amt||0)?2:1;
  case 'metro':return MET.mv[0]>=(o.cnt||1)?2:1;   // počet jednotek přepravených metrem (41-metro)
  case 'bridge':var bq=brgNear(x,z,r===40?120:r);return bq&&bq.dead?2:1;   // zničený most poblíž bodu (39-mosty)
  case 'cross':var bc=brgNear(x,z,120);if(bc&&bc.dead)return 2;return brgFoes(misLX(o.x2,o.z2),misLZ(o.x2,o.z2),o.r2||120)>=o.cnt?3:1;   // nepřátelé na našem břehu dřív než padl most
  case 'zone':var zq=zonById(o.z);if(zq&&ZON.on&&zq.own===zonMisT())M.p[o.id]=(M.p[o.id]||0)+dt;else M.p[o.id]=0;return M.p[o.id]>=(o.T||180)?2:1;   // zóna dominanty (beta2, 37-zony): držet T s v kuse
  }
  return 1;
}
// nálož: jednotka týmu 0 (ne budova) do r m od okraje cíle who přidává čas; po T s všechny cíle s klíčem vybuchnou. Cíl zničený jinak = splněno.
function misCharge(o,dt){
  var M=MSTATE,r=o.r||20,any=false,near=false,i,j;
  for(i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.team===0||(e.mk!==o.who&&e.mg!==o.who))continue;any=true;
    if(near)continue;
    for(j=0;j<ents.length;j++){var u=ents[j];if(u.dead||u.team!==0||u.b)continue;var rr=r+(e.r||0);if(Math.abs(u.x-e.x)<=rr&&Math.abs(u.z-e.z)<=rr&&Math.hypot(u.x-e.x,u.z-e.z)<=rr){near=true;break;}}}
  if(!any)return M.k[o.who]?2:1;
  if(near)M.p[o.id]=(M.p[o.id]||0)+dt;
  if((M.p[o.id]||0)<(o.T||10))return 1;
  for(i=0;i<ents.length;i++){var t=ents[i];if(!t.dead&&t.team!==0&&(t.mk===o.who||t.mg===o.who))kill(t);}
  return 2;
}
// hlídky (d.pat): chůze dokola po trase (move, bez střelby), poplach při spatření jednotky týmu 0 (vzdálenost r) nebo když na ni hlídka střílí.
// Po poplachu jdou hlídky na místo spatření (amove) a pak pokračují v trase s amove (bojují). Jen stav simulace, žádný výhled ME.
function misPatrol(){
  var M=MSTATE,P=M.d.pat,g,i,j,e,u;if(!Array.isArray(P))return;
  for(g=0;g<P.length;g++){var p=P[g],pts=p.pts,n=pts.length,r=p.r||60;
    for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||e.b||e.team===0||e.team===NEUT||(e.mk!==p.who&&e.mg!==p.who))continue;
      if(!M.al){var sp=null;
        if(e.target&&!e.target.dead&&e.target.team===0)sp=e.target;
        else for(j=0;j<ents.length;j++){u=ents[j];if(u.dead||u.team!==0||u.b)continue;if(Math.abs(u.x-e.x)<=r&&Math.abs(u.z-e.z)<=r&&Math.hypot(u.x-e.x,u.z-e.z)<=r){sp=u;break;}}
        if(sp){misAlarm(sp.x,sp.z);continue;}}
      if(e.target&&!e.target.dead)continue;   // bojuje
      var o=e.order,k=e.pt;
      if(k===undefined||k>=n){var bd=1e18;k=0;for(j=0;j<n;j++){var dd=Math.hypot(misLX(pts[j][0],pts[j][1])-e.x,misLZ(pts[j][0],pts[j][1])-e.z);if(dd<bd){bd=dd;k=j;}}}
      var tx=misLX(pts[k][0],pts[k][1]),tz=misLZ(pts[k][0],pts[k][1]);
      var arr=e.pt!==undefined&&(o?(o.pat&&Math.hypot(tx-e.x,tz-e.z)<8):true);   // bod dosažen, nebo rozkaz skončil (followPath u cíle, konec amove po poplachu) → další bod trasy
      if(arr){k=(k+1)%n;tx=misLX(pts[k][0],pts[k][1]);tz=misLZ(pts[k][0],pts[k][1]);o=null;}
      e.pt=k;
      if(!o||(o.pat&&(o.type==='amove')!==!!M.al)){e.order={type:M.al?'amove':'move',x:tx,z:tz,pat:1};e.path=null;e.goal=null;}
    }
  }
}
function misAlarm(x,z){   // poplach: hlídky jdou na místo spatření
  var M=MSTATE,P=M.d.pat||[];M.al=1;M.ax=x;M.az=z;
  for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.b||e.team===0||e.team===NEUT)continue;
    for(var g=0;g<P.length;g++)if(e.mk===P[g].who||e.mg===P[g].who){e.order={type:'amove',x:x,z:z};e.path=null;e.goal=null;break;}}
}
var MISTK=1;   // násobek času spouštěče (těžká obtížnost: vlny dřív), nastavuje misTick
function misWhen(w){
  var M=MSTATE;if(!w)return false;
  switch(w.t){
  case 'objDone':return M.o[w.id]===2;
  case 'objFail':return M.o[w.id]===3;
  case 'area':var x=misLX(w.x||0,w.z||0),z=misLZ(w.x||0,w.z||0),r=w.r||40;return w.who?misCount(w.who,x,z,r).inA>0:misIn(0,x,z,r)>0;
  case 'time':return M.t>=(w.T||0)*MISTK;
  case 'unitDead':return !!M.k[w.id]&&!misCount(w.id,0,0,0).all;
  case 'own':for(var i=0;i<SECTORS.length;i++)if(SECTORS[i].name===w.s)return SECTORS[i].owner===0;return false;
  case 'recruited':return M.rec[w.id]===1;
  case 'trig':return M.f[w.id]===1;
  case 'alarm':return M.al===1;
  case 'bridgeDown':var bw=BRG.on?brgNear(misLX(w.x,w.z),misLZ(w.x,w.z),w.r||120):null;return !!bw&&bw.dead;   // most u bodu zničen (39-mosty)
  case 'zthr':case 'zlost':var zq0=zonById(w.z);if(!zq0||!ZON.on)return false;   // zóna dominanty (37-zony): zthr = hráč ji drží a cizí jednotka je uvnitř, zlost = hráč ji nedrží
    return w.t==='zlost'?zq0.own!==zonMisT():(zq0.own===zonMisT()&&zq0.n[1]+zq0.n[2]>0);
  case 'all':if(!Array.isArray(w.w))return false;for(var k=0;k<w.w.length;k++)if(!misWhen(w.w[k]))return false;return true;
  }
  return false;
}
function misRadio(k){RADQ.push({k:k,tick:tickNo});if(RADQ.length>40)RADQ.shift();RADLOG.push(k);}
function misTeam(e,t){   // předání jednotky jinému týmu (nábor): nový model v barvě týmu, bez rozkazů
  scene.remove(e.mesh);ugFree(e.mesh);
  e.team=t;e.order=null;e.target=null;e.path=null;e.goal=null;e.hold=false;
  delete e.fs;if(FACT[t]==='poust')e.fs=1.1;   // frakční bonusy nového týmu (jako ve spawn)
  if(FACT[t]==='syn'){var hr=e.hp/e.maxhp;e.maxhp=Math.round(e.maxhp*1.1);e.hp=e.maxhp*hr;}
  var g=modelOf(e.type,t);g.position.set(e.x,H(e.x,e.z),e.z);g.rotation.y=e.face;scene.add(g);e.mesh=g;
  e.ix0=e.ix1=e.x;e.iy0=e.iy1=g.position.y;e.iz0=e.iz1=e.z;e.ir0=e.ir1=e.face;
  if(selection.indexOf(e)>=0)refreshPanel();
}
function misRecruit(gid){
  var M=MSTATE,R=M.d.rec||[],g=null,i;for(i=0;i<R.length;i++)if(R[i].id===gid)g=R[i];
  if(!g||M.rec[gid]===1)return;
  M.rec[gid]=1;
  for(i=0;i<ents.length;i++){var e=ents[i];if(!e.dead&&e.team===NEUT&&e.mg===gid)misTeam(e,0);}
  if(g.k)misRadio(g.k);
}
function misNear(gid,r){   // je některá jednotka týmu 0 blíž než r k neutrální jednotce skupiny?
  for(var i=0;i<ents.length;i++){var a=ents[i];if(a.dead||a.team!==NEUT||a.mg!==gid)continue;
    for(var j=0;j<ents.length;j++){var b=ents[j];if(b.dead||b.team!==0||b.b)continue;if(Math.abs(b.x-a.x)<=r&&Math.abs(b.z-a.z)<=r&&Math.hypot(b.x-a.x,b.z-a.z)<=r)return true;}}
  return false;
}
function misDo(list){
  if(!Array.isArray(list))return;
  var M=MSTATE;
  for(var i=0;i<list.length&&state==='play';i++){var a=list[i];if(!a)continue;
    switch(a.a){
    case 'obj':if(M.o[a.id]===0)M.o[a.id]=1;break;
    case 'radio':misRadio(a.k);break;
    case 'spawn':misXp(a.units||[],M.d).forEach(function(u){misSpawn(u[0],u[1],u[2],u[3],misKeyOk(u[4]),u[1]===NEUT?misKeyOk(u[4]):undefined,u[5],u[6]);});break;
    case 'recruit':(a.ids||[]).forEach(misRecruit);break;
    case 'unlock':(a.types||[]).forEach(function(t){delete M.lock[t];});break;
    case 'lock':(a.types||[]).forEach(function(t){if(Object.prototype.hasOwnProperty.call(DEF,t))M.lock[t]=1;});break;
    case 'base':misBase(a.x||0,a.z||0,a.b);break;
    case 'res':if(isNum(a.cr))credits[0]+=a.cr;if(isNum(a.water))water[0]+=a.water;if(isNum(a.fuel))fuel[0]+=a.fuel;break;
    case 'amove':var ax=misLX(a.x||0,a.z||0),az=misLZ(a.x||0,a.z||0),j,u;
      if(a.tgt!==undefined){var tg=null;for(j=0;j<ents.length&&!tg;j++){u=ents[j];if(!u.dead&&(u.mk===a.tgt||u.mg===a.tgt))tg=u;}if(!tg)break;ax=tg.x;az=tg.z;}   // cíl = poloha jednotky s klíčem tgt
      for(j=0;j<ents.length;j++){u=ents[j];if(!u.dead&&!u.b&&(u.mk===a.who||u.mg===a.who)&&u.team!==NEUT){u.order={type:'amove',x:ax,z:az};u.path=null;u.goal=null;}}break;
    case 'win':endGame(true,'mission');return;
    case 'lose':endGame(false,'mission');return;
    }
  }
}
// interpret mise: nábor → úkoly → spouštěče (v pořadí dat) → prohra. Volá simTick (pevný krok) jen při MSTATE.
function misTick(dt){
  var M=MSTATE,d=M.d,i,o,st;
  M.t+=dt;
  var R=d.rec||[];
  for(i=0;i<R.length;i++)if(M.rec[R[i].id]===0&&misNear(R[i].id,R[i].r||25))misRecruit(R[i].id);
  if(d.pat)misPatrol();
  var O=d.obj||[];
  for(i=0;i<O.length;i++){o=O[i];if(M.o[o.id]!==1)continue;st=misObj(o,dt);if(st!==1)M.o[o.id]=st;}
  var T=d.trig||[];
  for(i=0;i<T.length;i++){var g=T[i];if(M.f[g.id])continue;MISTK=M.tk&&M.tk[g.id]||1;if(misWhen(g.when)){M.f[g.id]=1;misDo(g.do);if(state!=='play')return;}}
  for(i=0;i<O.length;i++)if(!O[i].side&&M.o[O[i].id]===3){endGame(false,'mission');return;}
  for(i=0;i<ents.length;i++)if(!ents[i].dead&&ents[i].team===0)return;
  if(metPop(0)>0)return;   // cestující v metru (41-metro) jsou pořád naši
  endGame(false,'mission');   // tým 0 nemá nic
}
function misHash(h){
  var M=MSTATE,d=M.d,i;h=hsN(h,M.t);
  (d.obj||[]).forEach(function(o){h=hsW(h,M.o[o.id]|0);h=hsN(h,M.p[o.id]||0);});
  (d.trig||[]).forEach(function(g){h=hsW(h,M.f[g.id]?1:0);});
  (d.rec||[]).forEach(function(g){h=hsW(h,M.rec[g.id]|0);});
  for(i in M.lock)h=hsS(h,i);
  h=hsW(h,M.al|0);
  return h;
}
// uložení: volitelné pole mis (ostrá verze ho ignoruje); nu = neutrální jednotky (tým 3 ostrá verze nezná)
function misSave(nu){var M=MSTATE;return {id:M.d.id,o:M.o,f:M.f,t:M.t,p:M.p,k:M.k,lock:Object.keys(M.lock),rec:M.rec,base:M.base,al:M.al,ax:+M.ax.toFixed(1),az:+M.az.toFixed(1),nu:nu};}
function misFromSave(m){return m&&typeof m==='object'&&typeof m.id==='string'?misDef(m.id):null;}
function misRestore(m){
  var M=MSTATE;if(!M||!m||typeof m!=='object')return;
  var d=M.d,ob=m.o&&typeof m.o==='object'?m.o:{},fl=m.f&&typeof m.f==='object'?m.f:{},pr=m.p&&typeof m.p==='object'?m.p:{},kk=m.k&&typeof m.k==='object'?m.k:{},rc=m.rec&&typeof m.rec==='object'?m.rec:{};
  M.t=isNum(m.t)&&m.t>=0?m.t:0;
  (d.obj||[]).forEach(function(o){var v=ob[o.id];if(v===0||v===1||v===2||v===3)M.o[o.id]=v;if(isNum(pr[o.id])&&pr[o.id]>=0)M.p[o.id]=pr[o.id];});
  M.f={};(d.trig||[]).forEach(function(g){if(fl[g.id]===1)M.f[g.id]=1;});
  M.k={};for(var key in kk)if(kk[key]===1&&misKeyOk(key))M.k[key]=1;
  (d.rec||[]).forEach(function(g){M.rec[g.id]=rc[g.id]===1?1:0;});
  M.lock={};if(Array.isArray(m.lock))m.lock.forEach(function(t){if(typeof t==='string'&&Object.prototype.hasOwnProperty.call(DEF,t))M.lock[t]=1;});
  M.base=m.base!==false;
  M.al=m.al===1?1:0;M.ax=isNum(m.ax)?m.ax:0;M.az=isNum(m.az)?m.az:0;
  if(Array.isArray(m.nu))m.nu.slice(0,200).forEach(function(s){
    if(!s||typeof s!=='object'||Array.isArray(s)||typeof s.t!=='string'||!Object.prototype.hasOwnProperty.call(DEF,s.t)||DEF[s.t].b||s.t==='hero'||!isNum(s.x)||!isNum(s.z)||Math.abs(s.x)>HALF||Math.abs(s.z)>HALF)return;
    var g=misKeyOk(s.mg);if(!g||M.rec[g]===1)return;
    var e=spawn(s.t,NEUT,s.x,s.z);if(isNum(s.mh)&&s.mh>0)e.maxhp=s.mh;if(isNum(s.h)&&s.h>0)e.hp=Math.min(s.h,e.maxhp);if(isNum(s.f))e.face=s.f;e.mk=misKeyOk(s.mk);e.mg=g;});
  RADQ.length=0;   // hlášky už spuštěných spouštěčů se po načtení neopakují
  refreshPanel();   // stavební lišta podle M.base
}
// ---- UI mise (po snímku, mimo simulaci): panel úkolů #obj, rádio z RADQ (hláška + řeč / vysílačka) ----
var MUIK='',MUIO={},MUID=null;
function misObjTxt(o){var M=MSTATE,s=o.n||o.id;if(o.t==='metro'&&M.o[o.id]===1)s+=' ('+Math.min(o.cnt,MET.mv[0])+' / '+o.cnt+')';if(o.t==='cross'&&M.o[o.id]===1)s+=' (na našem břehu '+brgFoes(misLX(o.x2,o.z2),misLZ(o.x2,o.z2),o.r2||120)+' / '+o.cnt+' nepřátel)';if((o.t==='hold'||o.t==='survive'||o.t==='charge'||o.t==='zone')&&M.o[o.id]===1&&(M.p[o.id]>0||(o.t==='charge'&&misMarkOk(o))))s+=' ('+Math.floor(M.p[o.id]||0)+' / '+(o.T||(o.t==='hold'?30:(o.t==='charge'?10:(o.t==='zone'?180:60))))+' s)';return s;}
function misResHTML(){var M=MSTATE;if(!M)return '';var h='<ul class="mres">';(M.d.obj||[]).forEach(function(o){var v=M.o[o.id];if(!v)return;h+='<li>'+(v===2?'✔ ':(v===3?'✖ ':'… '))+esc(o.n||o.id)+'</li>';});return h+'</ul>';}
function misSpeak(s){
  AU.duckT=performance.now()+2600;
  if(voiceOn&&auvSay('radio',s,2,function(){misSpeakWS(s);}))return;   // předgenerovaný herní hlas (js/20), při chybě Web Speech
  misSpeakWS(s);
}
function misSpeakWS(s){
  var v=voiceOn&&window.speechSynthesis?czVoice():null;
  if(v){try{speechSynthesis.cancel();var u=new SpeechSynthesisUtterance(s);u.voice=v;u.lang=v.lang;u.rate=1.05;u.volume=AU.on?AU.vol.v*AU.vol.m:0;auRadio(.05);speechSynthesis.speak(u);}catch(_){}}
  else auRadio(.05,Math.min(2.2,s.length*.045));
}
$('obj').addEventListener('click',function(e){if(e.target.closest('.mt'))this.classList.toggle('col');});   // cíle mise: klik na záhlaví sbalí / rozbalí
function misUI(){
  var el=$('obj'),M=MSTATE;if(!el)return;
  if(!M){if(el.classList.contains('mis')){el.classList.remove('mis');el.innerHTML='';el.style.display='none';var g0=$('goal');if(g0)g0.textContent='';}MUIK='';MUID=null;RADQ.length=0;return;}
  if(MUID!==M){MUID=M;MUIK='';MUIO={};(M.d.obj||[]).forEach(function(o){MUIO[o.id]=M.o[o.id];});}
  while(RADQ.length){var q=RADQ.shift(),tx=M.d.radio&&M.d.radio[q.k];if(typeof tx==='string'&&state!=='menu'){msg('📻 '+tx,7000);misSpeak(tx);}}
  var h='<div class="mt">'+esc(M.d.n)+'</div>',key='',goal='';
  (M.d.obj||[]).forEach(function(o){var v=M.o[o.id];key+=v+(o.t==='hold'||o.t==='survive'||o.t==='charge'||o.t==='zone'?Math.floor(M.p[o.id]||0):(o.t==='cross'?brgFoes(misLX(o.x2,o.z2),misLZ(o.x2,o.z2),o.r2||120):(o.t==='metro'?MET.mv[0]:'')))+',';
    if(v!==MUIO[o.id]){if(v===2&&state==='play')auChime('ready');MUIO[o.id]=v;}
    if(!v)return;h+='<div class="mo'+(o.side?' sd':'')+(v===2?' ok':(v===3?' ko':''))+'"><i>'+(v===2?'✔ ':(v===3?'✖ ':'▸ '))+'</i>'+esc(misObjTxt(o))+'</div>';if(v===1&&!o.side&&!goal)goal=misObjTxt(o);});
  if(key!==MUIK){MUIK=key;el.innerHTML=h;var gl=$('goal');if(gl)gl.textContent=goal;}
  el.classList.add('mis');el.style.display=state==='play'||state==='pause'?'block':'none';   // '' by vrátilo display:none ze stylu #obj
}
// ---- značky aktivních úkolů (jen vizuál po snímku, nic nemění ve stavu) ----
// reach = kroužek CÍL na místě, charge/destroy = značka nad cíli, nálož = odpočet nad naší jednotkou, která ji pokládá.
function misMarkOk(o){return o.t!=='charge'||(o.r||20)<=500;}   // charge s obřím r je skrytý trik mise (bez značky)
var MISMK=[],MISMKA=-1;
function misMarks(){   // [{x,z,k:'cil'|'nal'|'zni'}] pro aktivní hlavní úkoly; ZNIČ jen u cílů, které hráč vidí (mlha války), NÁLOŽ je místo z briefingu
  var M=MSTATE,out=[];if(!M)return out;if(MISMKA===anim)return MISMK;MISMKA=anim;MISMK=out;
  (M.d.obj||[]).forEach(function(o){if(M.o[o.id]!==1||o.side||!misMarkOk(o))return;
    if(o.t==='zone'){var zq=zonById(o.z);if(zq)out.push({x:zq.x,z:zq.z,k:'cil',r:zq.rm});return;}
    if(o.t==='bridge'){var bq=brgNear(misLX(o.x,o.z),misLZ(o.x,o.z),o.r||120);if(bq&&!bq.dead)out.push({x:bq.x,z:bq.z,k:'zni'});return;}
    if(o.t==='reach'||o.t==='escort'||o.t==='rescue'||o.t==='hold'){if(o.x!==undefined)out.push({x:misLX(o.x,o.z||0),z:misLZ(o.x,o.z||0),k:'cil',r:o.r||40});return;}
    if((o.t==='charge'||o.t==='destroy'||o.t==='kill')&&o.who){var n=0;
      for(var i=0;i<ents.length&&n<6;i++){var e=ents[i];if(e.dead||e.team===0||e.team===NEUT||(e.mk!==o.who&&e.mg!==o.who)||(o.t!=='charge'&&!shownP(e)))continue;n++;out.push({x:e.x,z:e.z,k:o.t==='charge'?'nal':'zni',e:e,o:o});}}});
  return out;
}
function misOverlay(W,Hh){
  var M=MSTATE,mk=misMarks(),i,pul=.5+.5*Math.sin(anim*4);
  octx.save();octx.textAlign='center';octx.font='700 12px '+HFONT;octx.lineWidth=3;
  for(i=0;i<mk.length;i++){var m=mk[i],gy=m.e?eH(m.e)+(m.e.b?14:4):H(m.x,m.z)+6,s=toScreen(m.x,gy,m.z);
    var off=s.z>1||s.x<-20||s.x>W+20||s.y<-20||s.y>Hh+20;
    if(off){if(m.k==='nal'||m.k==='cil'){   // mimo obrazovku: šipka u okraje
      var cx=W/2,cy=Hh/2,dx=s.x-cx,dy=s.y-cy;if(s.z>1){dx=-dx;dy=-dy;}var k=Math.min((W/2-36)/Math.max(1,Math.abs(dx)),(Hh/2-36)/Math.max(1,Math.abs(dy)));
      var ax=cx+dx*k,ay=cy+dy*k,an=Math.atan2(dy,dx);octx.fillStyle='rgba(255,200,60,'+(.6+.4*pul)+')';octx.beginPath();octx.moveTo(ax+Math.cos(an)*14,ay+Math.sin(an)*14);octx.lineTo(ax+Math.cos(an+2.4)*10,ay+Math.sin(an+2.4)*10);octx.lineTo(ax+Math.cos(an-2.4)*10,ay+Math.sin(an-2.4)*10);octx.closePath();octx.fill();}
      continue;}
    var col=m.k==='zni'?'#ff6a40':'#ffc83c',rr=m.k==='cil'?Math.max(14,Math.min(90,m.r*ppuAt(m.x,gy,m.z))):12+3*pul;
    holoRing(s.x,s.y+(m.k==='cil'?0:6),rr,col,anim*.7);
    var lab=m.k==='cil'?'Cíl':(m.k==='nal'?'Nálož sem':'Zničit');octx.strokeStyle='rgba(30,16,6,.85)';octx.fillStyle=col;
    octx.strokeText('▼ '+lab,s.x,s.y-rr*.6-8-4*pul);octx.fillText('▼ '+lab,s.x,s.y-rr*.6-8-4*pul);
  }
  // odpočet nálože nad jednotkou, která stojí u cíle
  (M.d.obj||[]).forEach(function(o){if(o.t!=='charge'||M.o[o.id]!==1||!misMarkOk(o)||!(M.p[o.id]>0))return;
    var r=o.r||20,u=null,j,q;for(j=0;j<ents.length&&!u;j++){var e=ents[j];if(e.dead||e.team===0||(e.mk!==o.who&&e.mg!==o.who))continue;
      for(var k=0;k<ents.length;k++){q=ents[k];if(q.dead||q.team!==0||q.b)continue;if(Math.hypot(q.x-e.x,q.z-e.z)<=r+(e.r||0)){u=q;break;}}}
    if(!u)return;var T=o.T||10,p=Math.min(1,M.p[o.id]/T),su=toScreen(u.x,eH(u)+3,u.z);if(su.z>1)return;
    var y=su.y-34,w=64;segBar(su.x-w/2,y,w,p,'#ffc83c');var t='💣 '+Math.max(0,Math.ceil(T-M.p[o.id]))+' s';
    octx.strokeStyle='rgba(30,16,6,.9)';octx.fillStyle='#ffe7a8';octx.strokeText(t,su.x,y-6);octx.fillText(t,su.x,y-6);});
  octx.restore();
}
function misMini(c,S){
  var mk=misMarks(),X=function(v){return(v+HALF)/(2*HALF)*S;},pul=.5+.5*Math.sin(anim*4);
  c.save();c.lineWidth=2.5;
  mk.forEach(function(m){c.strokeStyle=m.k==='zni'?'#ff6a40':'#ffc83c';c.beginPath();c.arc(X(m.x),X(m.z),6+4*pul,0,6.3);c.stroke();});
  c.restore();
}
// ---- ukládání ----
function rleEnc(a){var s=[],v=a[0],n=0;for(var i=0;i<a.length;i++){if(a[i]===v&&n<65000)n++;else{s.push(v+':'+n);v=a[i];n=1;}}s.push(v+':'+n);return s.join(',');}
function rleDec(str,out){var p=0;str.split(',').forEach(function(t){var a=t.split(':'),v=+a[0],n=+a[1];for(var i=0;i<n;i++)out[p++]=v;});}
function SK(k){return k==='pp_auto'?'pp2_auto':k==='pp_save'?'pp2_save':k;}   // beta2 ukládá pod vlastní klíče, kořenová hra (pp_save/pp_auto, jiné souřadnice) zůstane nedotčená
function hasSave(){try{return !!(localStorage.getItem(SK('pp_save'))||localStorage.getItem(SK('pp_auto')));}catch(e){return false;}}
function snapshot(){
  var o={v:1,wm:MAP2.on?2:1,camp:CAMPI,diff:diff,fac:FACT,mission:mission,missionT:missionT,airHold:airHold,credits:credits,wat:water,fuel:fuel,time:time,nextWorm:nextWorm,aiT:aiT,aiWave:aiWave,aiw:AIWV,nen:NEN,win:[WOX,WOZ,HALF],tdead:DEAD,hero:HERO.map(function(q){return {lvl:q.lvl,xp:q.xp,pts:q.pts,rk:q.rk,tree:q.tree,gear:q.gear,cd:q.cd,resp:q.resp,rec:q.rec,kills:q.kills};}),base:BASEP,rally:enemyRally,enr:ENR,holdT:holdT,secoff:SECOFF,
    cam:[cam.x,cam.z,cam.dist,cam.yaw],
    sec:SECTORS.map(function(S){return [S.owner,S.cap];}),res2:RULES.res2?1:undefined,rs:RULES.res2?rsSave():undefined,
    f:fields.map(function(f){return [f.x,f.z,f.max,f.amt];}),zon:zonSave(),gar:garSave(),brg:brgSave(),met:metSave(),fld:fldSave(),mD:MET.dOn?1:undefined,
    dead:[],e:[],eb:[],expl:rleEnc(EXPL)},nu=[];
  BINFO.forEach(function(b,i){if(b.dead)o.dead.push(i);});
  ents.forEach(function(e){if(e.dead||e.osm)return;
    // budovy fáze 6 a jednotky fáze 10 jdou do samostatného pole eb, ostrá verze ho nečte a neznámý typ by jí spadl;
    // fronta výroby: q jen s typy ostré verze, celá fronta (i s novými typy) v qx
    var qa=e.queue.map(function(q){return [q.type,q.t];}),qo=qa.filter(function(q){return !EBNEW[q[0]];});
    var r={t:e.type,m:e.team,x:+e.x.toFixed(1),z:+e.z.toFixed(1),h:Math.round(e.hp),mh:Math.round(e.maxhp),xp:e.xp||0,v:e.vet||0,p:e.prog,c:e.carry||0,q:qo,f:+e.face.toFixed(2),n:e.cdN,s:e.cdS};
    if(qo.length<qa.length)r.qx=qa;
    if(e.cargo&&e.cargo.length)r.ld=e.cargo.map(function(c){var q=[c.t,Math.round(c.h),Math.round(c.mh),+(+c.xp||0).toFixed(2),c.v|0];if(c.mk||c.mg)q.push(c.mk||'',c.mg||'');return q;});   // posádka transportéru (+ klíče mise)
    if(e.av)r.av=avSave(e.av);   // stav letu (60-simulace)
    if(e.mk)r.mk=e.mk;if(e.mg)r.mg=e.mg;   // klíče mise (stavebnice misí), ostrá verze je ignoruje
    if(e.team===NEUT){if(MSTATE)nu.push(r);return;}   // neutrální jednotky jen v poli mis.nu (ostrá verze tým 3 nezná)
    (SAVEEB[e.type]?o.eb:o.e).push(r);});
  if(MSTATE)o.mis=misSave(nu);if(MSTATE&&C2RUN)o.c2=1;   // mise kampaně 2 (volitelné pole)
  return o;
}
var EBNEW={mech:1,medic:1,engi:1,sniper:1,apc:1,strike:1,hcarrier:1,recon:1,airbase:1},SAVEEB={pump:1,depot:1,mech:1,medic:1,engi:1,sniper:1,apc:1,strike:1,hcarrier:1,recon:1,airbase:1};   // typy, které ostrá verze nezná (ukládají se do eb, fronty do qx)
function resLoad(a){var r=[150,150,150];if(Array.isArray(a))for(var i=0;i<3;i++)if(isNum(a[i])&&a[i]>=0)r[i]=a[i];return r;}
function saveGame(key){
  if(window.__benchOn||MP.on||STGB)return false;   // v multiplayeru se neukládá; bitva z tažení nepřepíše uložené hry (výsledek jde do pp2_camp)
  try{localStorage.setItem(SK(key||'pp_save'),JSON.stringify(snapshot()));return true;}catch(e){return false;}
}
function loadGame(key){
  envReset();
  var raw=null,o;try{raw=localStorage.getItem(SK(key||'pp_save'))||localStorage.getItem(SK('pp_auto'));}catch(e){}
  if(!raw)return false;
  try{o=JSON.parse(raw);}catch(e){o=null;}
  if(!o||typeof o!=='object'||!Array.isArray(o.fac)||o.fac.length<1||!Array.isArray(o.f)||!Array.isArray(o.sec)||o.sec.length<SECTORS.length||!Array.isArray(o.e)||!Array.isArray(o.dead)||!Array.isArray(o.base)||!Array.isArray(o.cam)||o.cam.length<4||typeof o.expl!=='string'||!isNum(o.credits&&o.credits[0])||!isNum(o.time)||(o.hero!==undefined&&!Array.isArray(o.hero))){msg('Uložená hra je poškozená',4500);return false;}
  if(o.win&&(o.wm===2)!==MAP2.on){msg(MAP2.on?'Uložená hra je ze staré mapy, na nové mapě ji nelze načíst.':'Uložená hra je z nové mapy, na staré mapě ji nelze načíst.',5000);return false;}   // wm: souřadnice výseku (2 = svět S-JTSK z data/, jinak stará mapa)
  if(o.win&&!sameWin(o.win)){rebootTo(o.win,{load:key||'pp_save',ws:'vlastni'});return false;}
  if(o.mD===1&&!MET.dOn&&BOOT.metroD!==1){rebootTo(o.win||[WOX,WOZ,HALF],{load:key||'pp_save',ws:'vlastni',metroD:1});return false;}   // save s trasou D: znovu načíst stránku s daty trasy D (BOOT.metroD brání smyčce)
  MISSEL=misFromSave(o.mis);if(MISSEL)CAMPI=-1;C2RUN=!!(MISSEL&&o.c2===1&&CAMP2&&MISD.indexOf(MISSEL)>=0);   // mise ze stavebnice: newGame ji připraví, stav úkolů se obnoví níž (misRestore)
  diff=o.diff||diff;menuFac=o.fac[0];RSQUIET=true;newGame();RSQUIET=false;
  FACT=o.fac;mission=o.mission||0;CAMPI=(o.camp!=null&&o.camp>=0&&CAMP&&!MISSEL)?o.camp:-1;missionT=o.missionT||0;airHold=o.airHold||0;wormK=mission===3?.45:1;
  ents.forEach(function(e){scene.remove(e.mesh);ugFree(e.mesh);if(e.b)markDyn(e,-1);});corpsesClear();ents=[];selection=[];pathQReset();sgReset();
  fields.forEach(disposeField);fields=[];
  o.f.forEach(function(f){makeField(f[0],f[1],f[2]);fields[fields.length-1].amt=f[3];});
  credits=o.credits;water=resLoad(o.wat);fuel=resLoad(o.fuel);time=o.time;nextWorm=o.nextWorm;aiT=o.aiT;aiWave=o.aiWave;NEN=o.nen||1;DEAD=Array.isArray(o.tdead)?o.tdead:[false,false,false];if(o.hero)o.hero.forEach(function(q,i){var hc=heroClean(q);if(HERO[i]&&hc){Object.assign(HERO[i],hc);HERO[i].ent=null;if(!Array.isArray(HERO[i].tree)){HERO[i].tree=[];HERO[i].pts=Math.min(10,HERO[i].lvl);}heroRecalc(i);}});AIWV=o.aiw||[0,o.aiWave,o.aiWave];BASEP[0]=o.base[0];BASEP[1]=o.base[1];if(o.base[2])BASEP[2]=o.base[2];enemyRally=o.rally;ENR=o.enr||[null,o.rally,{x:0,z:0}];while(credits.length<3)credits.push(0);holdT=o.holdT||[0,0,0];SECOFF=o.secoff===true;
  SECTORS.forEach(function(S,i){S.owner=o.sec[i][0];S.cap=o.sec[i][1];S.contest=0;});paintOwn();
  RULES.res2=o.res2===1;   // starý save bez příznaku: dnešní pravidlo (výkon 1 / 0,5 podle okolí, bez zdrojů na mapě)
  if(!RULES.res2||!rsRestore(o.rs)){rsSetup();   // zdroje ze save (poloha i vlastník); bez poloh podle obnovených základen a vlastníci ze save, sedí-li počet
    if(RULES.res2&&Array.isArray(o.rs)&&o.rs.length===RSRC.length){var tmOk=function(v){return v===-1||v===0||v===1||v===2;};
      o.rs.forEach(function(q,i){if(Array.isArray(q)&&tmOk(q[0])&&isNum(q[1])&&tmOk(q[2])){var R=RSRC[i];R.owner=q[0];R.cap=Math.max(0,Math.min(100,q[1]));R.who=q[2];}});rsPaint();}}
  for(var rt=0;rt<3;rt++)RSDRY[rt]=[rsDry(rt,'w')?1:0,rsDry(rt,'f')?1:0];   // hláška o nedostatku se po načtení neopakuje
  LOADING=true;
  o.dead.forEach(function(i){if(BINFO[i]&&!BINFO[i].dead)destroyOSM(BINFO[i]);});
  var n=0;while(collapsing.length&&n++<12)updateCollapse(5);flushBuildings();
  LOADING=false;
  var ebOk=Array.isArray(o.eb)?o.eb.filter(function(s){return s&&typeof s==='object'&&typeof s.t==='string'&&Object.prototype.hasOwnProperty.call(SAVEEB,s.t)&&(s.m===0||s.m===1||s.m===2)&&isNum(s.x)&&isNum(s.z)&&isNum(s.p)&&Array.isArray(s.q);}):[];
  o.e.concat(ebOk).forEach(function(s){
    if(!Object.prototype.hasOwnProperty.call(DEF,s.t))return;
    if(s.t==='hero'&&!(o.hero&&o.hero[s.m]))return;
    var e=spawn(s.t,s.m,s.x,s.z,s.p<1);e.maxhp=Number.isFinite(s.mh)?s.mh:e.maxhp;e.hp=Number.isFinite(s.h)?s.h:e.maxhp;e.xp=s.xp;e.vet=s.v;e.prog=s.p;e.carry=s.c;e.face=s.f;
    if(e.b){e.mesh.scale.y=s.p<1?.12+.88*s.p:1;}else e.mesh.rotation.y=s.f;
    var qq=Array.isArray(s.qx)?s.qx.filter(function(q){return Array.isArray(q)&&TRAINS.indexOf(q[0])>=0&&isNum(q[1]);}):s.q;
    e.queue=qq.map(function(q){return {type:q[0],t:q[1]};});
    if(e.cargo&&Array.isArray(s.ld))s.ld.forEach(function(q){if(e.cargo.length<e.def.cap&&Array.isArray(q)&&cargoFor(e,q[0])&&isNum(q[1])&&q[1]>0&&isNum(q[2])&&q[2]>0){var cq={t:q[0],h:Math.min(q[1],q[2]),mh:q[2],xp:isNum(q[3])?q[3]:0,v:Math.max(0,Math.min(3,q[4]|0))};if(MISSEL){cq.mk=misKeyOk(q[5]);cq.mg=misKeyOk(q[6]);}e.cargo.push(cq);}});
    if(s.n!==undefined){e.cdN=s.n;e.cdS=s.s;}
    if(s.av)avLoad(e,s.av);
    if(MISSEL){e.mk=misKeyOk(s.mk);e.mg=misKeyOk(s.mg);}
  });
  if(MISSEL)misRestore(o.mis);
  garRestore(o.gar);   // posádky budov (38-budovy-vyska): volitelné pole, starý save bez něj = bez posádek
  brgRestore(o.brg);   // mosty (39-mosty): volitelné pole, starý save bez něj = všechny celé
  fldRestore(o.fld);   // povodeň (43-povoden): volitelné pole, starý save bez něj = bez povodně
  metRestore(o.met);   // metro (41-metro): volitelné pole, starý save bez něj = bez cestujících a min
  zonRestore(o.zon);   // zóny dominant (beta2, 37-zony): volitelné pole, starý save bez něj = počáteční stav
  VISS.forEach(function(v){v.fill(0);});EXPS.forEach(function(v){v.fill(0);});FOGD.fill(0);rleDec(o.expl,EXPL);fogUpdate(true);
  cam.x=o.cam[0];cam.z=o.cam[1];cam.dist=o.cam[2];cam.yaw=o.cam[3];
  setSel([]);return true;
}
window.__ppLoaded.push('80-mise');
