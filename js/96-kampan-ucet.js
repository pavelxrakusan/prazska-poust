'use strict';
// Pražská poušť (beta) – jádro hry, část 96-kampan-ucet: kampaň, kampaň 2, družina, mapa tažení, účet a cloud (Supabase).
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ================= KAMPAŇ + ÚČET HRÁČE =================
var CAMPD=[
 {n:'Jiskra v Chuchli',win:'chuchle',mode:4,need:4,nen:1,el:1,cr:200,
  b:'Začínáme na severu, mezi Chuchlí a Modřany. Nepřítel ještě nemá pevné pozice. Zaber a drž <b>4 sektory</b>, ať máme odkud těžit cukr.'},
 {n:'Obrana Modřan',win:'klasik',mode:1,T:600,nen:1,el:2,cr:0,
  b:'Nepřítel zjistil, kde sedíme, a jde po nás. Vydrž <b>10 minut</b> a nenech padnout velitelství. Velitel se na obraně naučí víc než kdekoli jinde.'},
 {n:'Písnické doly',win:'libus',mode:4,need:6,nen:1,el:3,cr:200,
  b:'Libuš a Písnice drží největší zásoby cukru na jihu. Ovládni <b>6 sektorů</b> a odřízni nepřítele od zdrojů.'},
 {n:'Letiště Točná',win:'brezany',mode:2,nen:1,el:4,cr:0,
  b:'Kdo drží Točnou, vládne nebi. Letiště je opevněné. Dobyj ho a udrž <b>90 sekund</b>.'},
 {n:'Bouře nad Zbraslaví',win:'zbraslav',mode:3,nen:1,el:5,cr:0,
  b:'U Zbraslavi se zvedá písečná bouře a červi jsou neklidní. Znič <b>nepřátelské velitelství</b>, než tě sežere poušť.'},
 {n:'Bitva o Prahu',win:'klasik',mode:0,nen:2,el:6,cr:400,
  b:'Poslední bitva. Proti tobě stojí obě zbylé frakce na mapě 6 × 6 km a nespolupracují. Znič <b>obě velitelství</b> nebo ovládni většinu Prahy.'}
];
var CAMPI=-1,CAMP=null,campView=false;
function campNew(fac){return {v:1,fac:fac,done:[],hero:{lvl:1,xp:0,pts:1,tree:[],gear:[0,0,0],kills:0},t:Date.now()};}
function isNum(v){return typeof v==='number'&&isFinite(v);}
function isTid(v){return typeof v==='string'&&/^[A-C][1-9]$/.test(v);}   // id uzlu stromu dovedností velitele ('A1'…'C5', viz HTREE v js/94); dřív se tree chybně filtrovalo jako čísla a vylepšení se při uložení zahodila
function campValid(c){
  if(!c||typeof c!=='object'||!Array.isArray(c.done)||!c.done.every(isNum))return false;
  if(c.fac!=='pra'&&c.fac!=='poust')return false;
  var h=c.hero;if(!h||typeof h!=='object'||!Array.isArray(h.tree)||!Array.isArray(h.gear))return false;
  if(!isNum(h.lvl)||h.lvl<1||h.lvl>10)return false;
  if(h.xp!==undefined&&!isNum(h.xp))return false;if(h.pts!==undefined&&!isNum(h.pts))return false;if(h.kills!==undefined&&!isNum(h.kills))return false;
  if(!h.tree.every(function(v){return isTid(v)||isNum(v);})||!h.gear.every(isNum))return false;
  return true;
}
function heroClean(q){
  if(!q||typeof q!=='object'||!isNum(q.lvl)||q.lvl<1||q.lvl>10)return null;
  var r={lvl:Math.floor(q.lvl),xp:isNum(q.xp)?q.xp:0,pts:isNum(q.pts)?q.pts:0,resp:isNum(q.resp)?q.resp:0,rec:!!q.rec,kills:isNum(q.kills)?q.kills:0};
  r.tree=Array.isArray(q.tree)?q.tree.filter(isTid):[];r.gear=Array.isArray(q.gear)?q.gear.filter(isNum).slice(0,3):[0,0,0];
  while(r.gear.length<3)r.gear.push(0);
  r.rk=Array.isArray(q.rk)&&q.rk.length===3&&q.rk.every(isNum)?q.rk.slice():[0,0,0];
  r.cd=Array.isArray(q.cd)&&q.cd.length===3&&q.cd.every(isNum)?q.cd.slice():[0,0,0];
  return r;
}
// ---------- kampaň 2 (beta2): pp2_camp2 (vlastní klíče, jednorázový import z pp_camp2), převod z pp_camp, cloud c2 ----------
// CAMP2={v:2, fac, done:['id',…], choice:{}, squad:[{t,xp,vet,hp}], hero:{lvl,xp,pts,tree,gear,kills}, t}. Beta pp_camp jen čte (CAMP1, převod při prvním spuštění).
// Staré mise CAMPD jsou v kampani 2 „klasické“ položky c0…c5 (CAMPCONV: starý index → id) a hrají se dnešní cestou campStart;
// CAMP je pro ně jen pohled na CAMP2 (campSync), campSave zapisuje zpět do CAMP2 a pp_camp2. Mise ze stavebnice (MISD) se spouští přes misLoad(d,true) (C2RUN).
// Cloud: progress.data = klasická kampaň (jak ji zná ostrá verze) + volitelné pole c2. Ostrá verze při uložení c2 zahodí → beta při sbPull bez c2 nechá lokální a nahraje ho znovu.
var CAMPCONV=['c0','c1','c2','c3','c4','c5'];
// dějství a mise z mise-N.js (misBuild); při chybě načtení nebo v datech (PP_MISERR) se postup kampaně neukládá (camp2Save, sbPush), aby se neztratil
var MISB=misBuild(window.PP_MIS),CAMP2ACTS=MISB.acts;MISD=MISB.mis;if(MISB.err)window.PP_MISERR=1;
var CAMP2=null,CAMP1=null,C2RUN=false,SBC2X=null;   // SBC2X: c2 z cloudu ve formátu v>2 (beta ho jen vrací beze změny)
function camp2Ids(){var o=[];CAMP2ACTS.forEach(function(A){o.push.apply(o,A.ids);});return o;}
function camp2Classic(id){return CAMPCONV.indexOf(id);}   // index v CAMPD, nebo -1 (mise ze stavebnice)
function camp2Def(id){var i=camp2Classic(id);if(i>=0)return CAMPD[i]?{n:CAMPD[i].n,b:CAMPD[i].b}:null;var d=MISD.find(function(m){return m.id===id;});return d?{n:d.n,b:d.b}:null;}
function camp2Html(s){return esc(s).replace(/&lt;(\/?)b&gt;/g,'<$1b>');}   // briefing: vše escapované, povolené jen <b>
function camp2Valid(c){
  var has=Object.prototype.hasOwnProperty;
  if(!c||typeof c!=='object'||Array.isArray(c)||c.v!==2||(c.fac!=='pra'&&c.fac!=='poust'))return false;
  if(c.t!==undefined&&!isNum(c.t))return false;
  var ids=camp2Ids();
  if(!Array.isArray(c.done)||c.done.length>ids.length)return false;
  for(var i=0;i<c.done.length;i++)if(typeof c.done[i]!=='string'||ids.indexOf(c.done[i])<0||c.done.indexOf(c.done[i])!==i)return false;
  if(c.choice!==undefined){if(!c.choice||typeof c.choice!=='object'||Array.isArray(c.choice))return false;var ks=Object.keys(c.choice);if(ks.length>32)return false;
    for(i=0;i<ks.length;i++){var v=c.choice[ks[i]];if(ks[i].length>24||!(isNum(v)||(typeof v==='string'&&v.length<=24)))return false;}}
  if(c.squad!==undefined&&(!Array.isArray(c.squad)||c.squad.length>40))return false;   // neplatní členové družiny a sq0 se jen vyfiltrují (camp2Clean), postup se kvůli nim neodmítá
  var h=c.hero;if(!campValid({done:[],fac:c.fac,hero:h}))return false;
  if(h.tree.length>64||h.gear.length>3)return false;
  return true;
}
function camp2SqOk(s){   // člen družiny: {t, xp, vet 0–3, hp podíl (0,1]}, jen jednotky (ne budovy, ne velitel)
  return !!s&&typeof s==='object'&&typeof s.t==='string'&&Object.prototype.hasOwnProperty.call(DEF,s.t)&&!DEF[s.t].b&&s.t!=='hero'&&isNum(s.xp)&&s.xp>=0&&isNum(s.vet)&&s.vet>=0&&s.vet<=3&&isNum(s.hp)&&s.hp>0&&s.hp<=1;
}
function camp2Sq(a){return a.filter(camp2SqOk).slice(0,40).map(function(q){return {t:q.t,xp:q.xp,vet:Math.floor(q.vet),hp:q.hp};});}   // čistá kopie, neznámé typy a vadné členy vynechá
function camp2Hero(h){var tr=h.tree.filter(isTid).slice(0,64),lv=Math.floor(h.lvl);return {lvl:lv,xp:isNum(h.xp)?h.xp:0,pts:Math.max(isNum(h.pts)?h.pts:0,Math.min(10,lv)-tr.length),tree:tr,gear:h.gear.filter(isNum).slice(0,3),kills:isNum(h.kills)?h.kills:0};}   // pts aspoň úroveň − naučené uzly: vrátí body hráčům, kterým stará chyba smazala strom
var C2BADK=['__proto__','constructor','prototype'];   // klíče, které se do čistého objektu nikdy nekopírují
// čistá kopie jen se známými poli (vstupy z localStorage a cloudu), null = neplatné
function camp2Clean(c){
  if(!camp2Valid(c))return null;
  var o={v:2,fac:c.fac,done:c.done.slice(),choice:{},squad:[],hero:camp2Hero(c.hero),t:isNum(c.t)?c.t:0};
  if(c.choice)Object.keys(c.choice).forEach(function(k){if(C2BADK.indexOf(k)<0)o.choice[k]=c.choice[k];});
  if(c.squad)o.squad=camp2Sq(c.squad);
  var z=c.sq0;if(z&&typeof z==='object'&&typeof z.id==='string'&&camp2Ids().indexOf(z.id)>=0&&Array.isArray(z.sq)&&z.sq.length<=40)o.sq0={id:z.id,sq:camp2Sq(z.sq)};   // jinak se sq0 tiše zahodí
  return o;
}
function camp1Clean(c){   // klasická kampaň (pp_camp / cloud) jen se známými poli
  if(!campValid(c))return null;var d=[];
  c.done.forEach(function(i){if(i>=0&&i<CAMPD.length&&Math.floor(i)===i&&d.indexOf(i)<0)d.push(i);});
  return {v:1,fac:c.fac,done:d,hero:camp2Hero(c.hero),t:isNum(c.t)?c.t:0};
}
function camp2Merge(a,b){   // dvě zařízení: hotové mise a volby se sjednotí (při sporu volba z novějšího t), velitel, frakce, družina a její stav ze začátku mise (sq0) z novějšího t
  var nw=(b.t||0)>(a.t||0)?b:a,od=nw===a?b:a,o={v:2,fac:nw.fac,done:[],choice:{},squad:camp2Sq(nw.squad),hero:camp2Hero(nw.hero),t:Math.max(a.t||0,b.t||0)};
  if(nw.sq0)o.sq0={id:nw.sq0.id,sq:camp2Sq(nw.sq0.sq)};
  camp2Ids().forEach(function(id){if(a.done.indexOf(id)>=0||b.done.indexOf(id)>=0)o.done.push(id);});
  [od,nw].forEach(function(c){Object.keys(c.choice).forEach(function(k){if(C2BADK.indexOf(k)<0)o.choice[k]=c.choice[k];});});
  return o;
}
function camp2Fill(){   // postup z ostré verze (CAMP1) po převodu: doplnit hotové c0…c5, velitele vzít, když má klasická kampaň lepší skóre
  if(!CAMP2||!CAMP1)return false;var ch=false;
  CAMP1.done.forEach(function(i){var id=CAMPCONV[i];if(id&&CAMP2.done.indexOf(id)<0){CAMP2.done.push(id);ch=true;}});
  if(ch){var L=camp2Ids();CAMP2.done.sort(function(x,y){return L.indexOf(x)-L.indexOf(y);});}
  if(campScore(CAMP1)>CAMP2.done.length*100+CAMP2.hero.lvl){CAMP2.hero=camp2Hero(CAMP1.hero);ch=true;}
  return ch;
}
function camp2New(fac){return {v:2,fac:fac,done:[],choice:{},squad:[],hero:{lvl:1,xp:0,pts:1,tree:[],gear:[0,0,0],kills:0},t:Date.now()};}
function camp2Conv(c1){   // starý postup (pp_camp) → kampaň 2: hotové staré mise podle CAMPCONV, velitel se přenese
  var c={v:2,fac:c1.fac,done:[],choice:{},squad:[],hero:camp2Hero(c1.hero),t:isNum(c1.t)?c1.t:0};
  c1.done.forEach(function(i){var id=CAMPCONV[i];if(id&&c.done.indexOf(id)<0)c.done.push(id);});
  return camp2Valid(c)?c:null;
}
function camp2Flag(){try{return localStorage.getItem('pp2_camp2x')==='1';}catch(e){return false;}}   // převod už proběhl (i po smazání postupu se neopakuje)
function camp2Save(sync,keepT){
  if(!CAMP2||window.PP_MISERR)return;   // mise se nenačetly celé: postup by ztratil neznámé mise
  if(!keepT)CAMP2.t=Date.now();
  try{localStorage.setItem('pp2_camp2',JSON.stringify(CAMP2));localStorage.setItem('pp2_camp2x','1');}catch(e){}
  if(sync!==false)sbPush();
}
function campSync(){   // klasický pohled CAMP (indexy CAMPD) pro dnešní mise c0…c5
  if(!CAMP2){CAMP=null;return;}
  var d=[];CAMP2.done.forEach(function(id){var i=camp2Classic(id);if(i>=0)d.push(i);});
  CAMP={v:1,fac:CAMP2.fac,done:d,hero:CAMP2.hero,t:CAMP2.t};
}
function camp2Load(){
  var raw=null,r=null,imp=false;try{raw=localStorage.getItem('pp2_camp2');r=raw?JSON.parse(raw):null;}catch(e){r=null;}
  // beta2 má vlastní klíče pp2_* (kořenová hra na stejném originu používá pp_camp2 a odmítla by mise d_*): jednorázový import z pp_camp2 (jen čtení)
  if(raw==null&&!camp2Flag()){try{var ir=localStorage.getItem('pp_camp2'),io=ir?camp2Clean(JSON.parse(ir)):null;if(io){r=io;raw=JSON.stringify(io);imp=true;}}catch(e){}}
  CAMP1=null;try{var s=localStorage.getItem('pp_camp');CAMP1=camp1Clean(s?JSON.parse(s):null);}catch(e){CAMP1=null;}
  CAMP2=camp2Clean(r);var bad=!CAMP2&&raw!=null;if(imp&&CAMP2)camp2Save(false,true);
  if(bad){console.warn('Kampaň 2: uložený postup (pp2_camp2) je poškozený, nepoužije se (záloha pp2_camp2_bad).');try{localStorage.setItem('pp2_camp2_bad',raw);}catch(e){}}
  if(!CAMP2&&CAMP1&&(bad||!camp2Flag())){CAMP2=camp2Conv(CAMP1);if(CAMP2&&!bad)camp2Save(false,true);}   // poškozený pp_camp2 se při načtení nepřepíše (převod jen v paměti)
  if(camp2Fill()&&!bad)camp2Save(false,true);   // postup z ostré verze po převodu
  campSync();
}
function campLoad(){camp2Load();}
function campSave(sync){   // dnešní mise (c0…c5) zapisují do kampaně 2, pp_camp zůstává beze změny
  if(!CAMP)return;if(!CAMP2)CAMP2=camp2New(CAMP.fac);
  CAMP2.hero=camp2Hero(CAMP.hero);
  CAMP.done.forEach(function(i){var id=CAMPCONV[i];if(id&&CAMP2.done.indexOf(id)<0)CAMP2.done.push(id);});
  camp2Save(sync);campSync();
}
// volba cesty (CAMP2ACTS[a].ch): skupina, do které mise patří; zvolená možnost (CAMP2.choice, u staršího postupu první hotová); krok splněný pro postup
function camp2Grp(id){for(var a=0;a<CAMP2ACTS.length;a++){var C=CAMP2ACTS[a].ch||[];for(var i=0;i<C.length;i++)if(C[i].ids.indexOf(id)>=0)return C[i];}return null;}
function camp2GrpK(k){for(var a=0;a<CAMP2ACTS.length;a++){var C=CAMP2ACTS[a].ch||[];for(var i=0;i<C.length;i++)if(C[i].key===k)return C[i];}return null;}
function camp2Choice(k){
  var g=camp2GrpK(k);if(!g||!CAMP2)return null;var v=CAMP2.choice[k];
  if(typeof v==='string'&&g.ids.indexOf(v)>=0)return v;
  for(var i=0;i<g.ids.length;i++)if(CAMP2.done.indexOf(g.ids[i])>=0)return g.ids[i];
  return null;
}
function camp2Sat(id){if(CAMP2.done.indexOf(id)>=0)return true;var g=camp2Grp(id);return !!g&&g.ids.some(function(q){return CAMP2.done.indexOf(q)>=0;});}
function camp2St(id){   // done | open (dostupná) | lock | alt (volba padla na jinou cestu); dostupná = první v dějství (po dokončení předchozího dějství) nebo hotová předchozí; dějství s free: viz níž
  if(!CAMP2)return 'lock';if(CAMP2.done.indexOf(id)>=0)return 'done';
  var g=camp2Grp(id),ch=g&&camp2Choice(g.key);if(ch&&ch!==id)return 'alt';
  var ci=camp2Classic(id);   // převedený postup (nějaká c* hotová): klasické mise podle starého pravidla, nové mise (Výsadek, Noc v rokli, …) souběžně podle pořadí dějství
  if(ci>=0&&CAMP2.done.some(function(q){return camp2Classic(q)>=0;}))return ci===0||CAMP2.done.indexOf(CAMPCONV[ci-1])>=0?'open':'lock';
  for(var a=0;a<CAMP2ACTS.length;a++){var L=CAMP2ACTS[a].ids,k=L.indexOf(id);if(k<0)continue;
    var F=CAMP2ACTS[a].free;   // volné pořadí: mise (kromě finále) otevřené najednou po předchozím dějství, finále po splnění F.need z nich
    if(F){if(a>0&&!CAMP2ACTS[a-1].ids.every(camp2Sat))return 'lock';
      if(id!==F.final)return 'open';
      return L.filter(function(q){return q!==F.final&&CAMP2.done.indexOf(q)>=0;}).length>=F.need?'open':'lock';}
    var p=k-1;if(g)while(p>=0&&g.ids.indexOf(L[p])>=0)p--;   // možnosti volby mají společného předchůdce
    if(p>=0)return camp2Sat(L[p])?'open':'lock';
    if(a===0)return 'open';
    return CAMP2ACTS[a-1].ids.every(camp2Sat)?'open':'lock';}
  return 'lock';
}
// start mise podle volby cesty: start.ifChoice[klíč][zvolená mise] = {cr, water, fuel (přičte se), units, r (hláška)}
function camp2IfChoice(d){
  var IC=d.start&&d.start.ifChoice;if(!IC)return;
  Object.keys(IC).forEach(function(k){var v=camp2Choice(k),P=v&&Object.prototype.hasOwnProperty.call(IC[k],v)?IC[k][v]:null;if(!P)return;
    if(isNum(P.cr))credits[0]=Math.max(0,credits[0]+P.cr);if(isNum(P.water))water[0]=Math.max(0,water[0]+P.water);if(isNum(P.fuel))fuel[0]=Math.max(0,fuel[0]+P.fuel);
    (P.units||[]).forEach(function(u){misSpawn(u[0],u[1],u[2],u[3],misKeyOk(u[4]),undefined,u[5]);});
    if(P.r&&!RSQUIET)misRadio(P.r);});   // po načtení uložené hry se hláška neopakuje
}
// ---------- trvalá družina (kampaň 2): velitel + až 6 jednotek s nejvíc XP přechází mezi misemi ze stavebnice ----------
// Výhra uloží přeživší (CAMP2.squad), padlí zmizí. Start mise je přidá u startu, jen když mise má naše jednotky nebo základnu
// (ne „velitel sám“) a jen typy, které mise nezamyká; ostatní se ponechají na další misi. CAMP2.sq0 = družina ze začátku
// poslední spuštěné mise: opakování téže mise začíná z ní (prohra nic neztratí, ani po výhře se veteráni nezdvojí).
var SQMAX=6;
function camp2SqUse(d){var S=d.start||{};if(S.squad===false)return false;
  return !!S.hq||(S.units||[]).some(function(u){return u[1]===0&&u[0]!=='hero'&&Object.prototype.hasOwnProperty.call(DEF,u[0])&&!DEF[u[0]].b;});}
function camp2SqStart(d){   // družina pro start mise d (a zápis snímku sq0 při první spuštění; při načtení uložené hry se nezapisuje)
  if(CAMP2.sq0&&CAMP2.sq0.id===d.id)return CAMP2.sq0.sq;
  if(RSQUIET||CAMP2.done.indexOf(d.id)>=0)return camp2Sq(CAMP2.squad);   // loadGame (entity přijdou z uložené hry) nebo opakování hotové mise: snímek se nemění
  CAMP2.sq0={id:d.id,sq:camp2Sq(CAMP2.squad)};camp2Save(false,true);
  return CAMP2.sq0.sq;
}
function camp2SqSplit(d,sq){var use=camp2SqUse(d),lk=(d.start&&d.start.lock)||[],u=[],k=[];sq.forEach(function(q){(use&&lk.indexOf(q.t)<0&&u.length<SQMAX?u:k).push(q);});return {use:u,keep:k};}
function camp2SqSpawn(d){
  var S=d.start||{},P=camp2SqSplit(d,camp2SqStart(d)).use;if(!P.length)return;
  var a=Array.isArray(S.hero)?S.hero:null;
  if(!a)(S.units||[]).some(function(u){if(u[1]===0&&Object.prototype.hasOwnProperty.call(DEF,u[0])&&!DEF[u[0]].b){a=[u[2],u[3]];return true;}return false;});
  if(!a&&Array.isArray(S.hq))a=S.hq;
  var ax=a?misLX(a[0],a[1]):BASEP[0][0],az=a?misLZ(a[0],a[1]):BASEP[0][1];
  P.forEach(function(q,i){var an=i*1.05+.4,x=cl(ax+Math.cos(an)*34,-HALF+40,HALF-40),z=cl(az+Math.sin(an)*34,-HALF+40,HALF-40);
    var p=DEF[q.t].air?[x,z]:findFree(x,z,(DEF[q.t].r||3)+1,80),e=spawn(q.t,0,p[0],p[1]);
    e.xp=q.xp;e.vet=q.vet;for(var v=0;v<q.vet;v++)e.maxhp+=e.maxhp*.12;e.hp=Math.max(1,e.maxhp*q.hp);e.mk='druzina';});
}
function camp2SqWin(d){   // nová družina po výhře: přeživší (i posádky transportérů) s XP, naverbovaní a členové družiny + nenasazení, seřazeno podle XP
  var L=[],has=Object.prototype.hasOwnProperty,sq=CAMP2.sq0&&CAMP2.sq0.id===d.id?CAMP2.sq0.sq:CAMP2.squad;
  function add(t,xp,vet,hf,keep){if(!has.call(DEF,t)||DEF[t].b||t==='hero')return;xp=isNum(xp)&&xp>0?xp:0;if(!(xp>0||keep))return;
    L.push({t:t,xp:Math.round(xp*10)/10,vet:Math.max(0,Math.min(3,Math.floor(vet||0))),hp:Math.round(Math.max(.05,Math.min(1,isNum(hf)?hf:1))*100)/100});}
  ents.forEach(function(e){if(e.dead||e.team!==0||e.b||e.osm)return;add(e.type,e.xp,e.vet,e.hp/e.maxhp,!!e.mg||e.mk==='druzina');
    if(e.cargo)e.cargo.forEach(function(c){add(c.t,c.xp,c.v,c.mh>0?c.h/c.mh:1,!!c.mg||c.mk==='druzina');});});
  camp2SqSplit(d,sq).keep.forEach(function(q){L.push({t:q.t,xp:q.xp,vet:q.vet,hp:q.hp});});
  return L.map(function(q,i){return [q,i];}).sort(function(x,y){return y[0].xp-x[0].xp||x[1]-y[1];}).slice(0,SQMAX).map(function(q){return q[0];});
}
function camp2Next(){var L=camp2Ids();for(var i=0;i<L.length;i++){if(!MAP2.on&&camp2W2(L[i]))continue;if(camp2St(L[i])==='open')return L[i];}return null;}   // #legacy: mise w2 (nová mapa) se nenabízí
function camp2Play(id){   // tlačítko Hrát (menu, výsledek mise)
  var st=camp2St(id);if(!CAMP2||!MREADY||MP.on||st==='lock'||st==='alt')return;
  var i=camp2Classic(id);if(i>=0){campStart(i);return;}
  var d=MISD.find(function(m){return m.id===id;});if(!d)return;
  menuFac=CAMP2.fac;campView=false;misLoad(d,true);
}
function camp2HeroApply(){   // start mise ze stavebnice v kampani: velitel z CAMP2 (jako campApply)
  var HS=HERO[0],H0=CAMP2.hero;HS.lvl=H0.lvl;HS.xp=H0.xp;HS.pts=H0.pts;HS.tree=H0.tree.slice();HS.gear=H0.gear.slice();HS.kills=H0.kills||0;HS.cd=[0,0,0];HS.resp=0;
}
function camp2End(win){   // konec mise ze stavebnice v kampani (voláno z endGame)
  if(!C2RUN||!CAMP2||!MSTATE)return '';
  var id=MSTATE.d.id;
  if(!win)return '<p>Mise se nepovedla. Velitel se vrací se zkušenostmi z doby před misí. Zkus to znovu.</p>';
  var rep=CAMP2.done.indexOf(id)>=0;   // opakování hotové mise: družina se nemění (nejde ztratit veterány ani sbírat XP)
  if(camp2Ids().indexOf(id)>=0&&!rep)CAMP2.done.push(id);
  C2SEL=null;   // mapa tažení vybere další dostupnou misi
  var g=camp2Grp(id),cn='',cv=g&&CAMP2.choice[g.key];if(g&&!(typeof cv==='string'&&g.ids.indexOf(cv)>=0))CAMP2.choice[g.key]=id;   // volba cesty: první výhra ji zapíše
  if(g&&camp2Choice(g.key)===id)cn=g.ids.filter(function(q){return q!==id&&CAMP2.done.indexOf(q)<0;}).map(function(q){var x=camp2Def(q);return x?x.n:q;}).join(', ');
  if(!rep)CAMP2.squad=camp2SqWin(MSTATE.d);
  CAMP2.hero=camp2Hero(HERO[0]);camp2Save();campSync();
  var nx=camp2Next(),nd=nx&&camp2Def(nx);
  return '<p><b>'+esc(MSTATE.d.n)+' – splněno.</b> '+esc(hkit(0).name)+' postupuje dál na úrovni <b>'+HERO[0].lvl+'</b>'+(HERO[0].pts?' a má <b>'+bodu(HERO[0].pts)+'</b> do stromu (K)':'')+'.</p>'+
    (CAMP2.squad.length?'<p>Družina: '+camp2SqTxt(CAMP2.squad)+(rep?' (opakovaná mise, družina beze změny)':'')+'</p>':'')+(cn?'<p>Zvolená cesta: <b>'+esc(MSTATE.d.n)+'</b>. Jiná cesta ('+esc(cn)+') se zavírá natrvalo.</p>':'')+(nd?'<p>Další: <b>'+esc(nd.n)+'</b></p>':'<p><b>Kampaň dokončena!</b> Praha je tvoje.</p>')+'<p class="csync">'+syncLine()+'</p>';
}
function camp2SqTxt(a){return a.map(function(q){return esc(DEF[q.t].name)+(q.vet?' '+new Array(q.vet+1).join('★'):'');}).join(', ');}
function camp2NextBtn(pri){var nx=camp2Next(),nd=nx&&camp2Def(nx);return nd?'<button class="cta'+(pri?' pri':'')+'" data-c2="'+esc(nx)+'">Pokračovat v kampani<small>'+esc(nd.n)+'</small></button>':'';}
function campNext(){if(!CAMP)return 0;for(var i=0;i<CAMPD.length;i++)if(CAMP.done.indexOf(i)<0)return i;return CAMPD.length;}
function campWin(i){return winOf(WINS[CAMPD[i].win]||WINS.klasik,CAMPD[i].nen>1?3000:2000);}
campLoad();
// spuštění mise
function campStart(i){
  if(!CAMP||!MREADY||MP.on)return;CAMPI=i;MISSEL=null;C2RUN=false;menuFac=CAMP.fac;campView=false;
  var w=campWin(i);if(!sameWin(w)){rebootTo(w,{camp:i,fac:CAMP.fac,auto:1});return;}
  newGame();state='play';hideMenu();
}
// voláno z newGame po applyMission
function campApply(){
  if(CAMPI<0||!CAMP)return;
  var M=CAMPD[CAMPI],HS=HERO[0],H0=CAMP.hero,P=BASEP[0];
  credits[0]+=M.cr||0;
  water[0]+=Math.round((M.cr||0)*.2);fuel[0]+=Math.round((M.cr||0)*.3);
  HS.lvl=H0.lvl;HS.xp=H0.xp;HS.pts=H0.pts;HS.tree=H0.tree.slice();HS.gear=H0.gear.slice();HS.kills=H0.kills||0;HS.cd=[0,0,0];HS.resp=0;
  var q=findFree(P[0]+26,P[1]+30,4,80);spawn('hero',0,q[0],q[1]);
  for(var t=1;t<=NEN;t++){var E=HERO[t];E.lvl=Math.min(10,M.el);E.xp=HXP[E.lvl-1];E.pts=E.lvl;E.tree=[];E.gear=[0,0,0];}
  if(diff==='easy'){credits[0]+=200;water[0]+=50;fuel[0]+=50;}
  msg('Kampaň '+(CAMPI+1)+'/'+CAMPD.length+': '+M.n,6000);
}
function campStoreHero(){var HS=HERO[0];CAMP.hero={lvl:HS.lvl,xp:HS.xp,pts:HS.pts,tree:HS.tree.slice(),gear:HS.gear.slice(),kills:HS.kills||0};}
// konec mise (voláno z endGame)
function campEnd(win){
  if(CAMPI<0||!CAMP)return '';
  var i=CAMPI,M=CAMPD[i],h='';
  if(SECOFF){if(win){campStoreHero();campSave();}return '<p>Postup kampaně už byl zapsán při vítězství obsazením sektorů'+(win?'.':' a zůstává.')+'</p>';}   // pokračování po vítězství: nic nepřepisovat
  if(win){if(CAMP.done.indexOf(i)<0)CAMP.done.push(i);campStoreHero();campSave();
    var nx2=camp2Next(),nd2=nx2&&camp2Def(nx2);   // další položka kampaně 2 (může být i mise ze stavebnice)
    h='<p><b>Mise '+(i+1)+' – '+M.n+' splněna.</b> '+hkit(0).name+' postupuje dál na úrovni <b>'+HERO[0].lvl+'</b>'+(HERO[0].pts?' a má <b>'+bodu(HERO[0].pts)+'</b> do stromu (K)':'')+'.</p>'+(nd2?'<p>Další: <b>'+esc(nd2.n)+'</b></p>':'<p><b>Kampaň dokončena!</b> Praha je tvoje.</p>');
  }else h='<p>Mise <b>'+M.n+'</b> se nepovedla. Velitel se vrací se zkušenostmi z doby před misí. Zkus to znovu.</p>';
  return h+'<p class="csync">'+syncLine()+'</p>';
}
// ---------- mapa tažení (kampaň 2): ortofoto jižní Prahy, body misí, čáry pořadí a volby cesty ----------
var C2SEL=null,C2COL=['var(--gold)','var(--patina)','var(--alarm)','var(--blue)'],C2ORTHO='./assets/map/ortho_2048.jpg';   // podklad mapy tažení (lokální osy mapy, řádek 0 = sever)
function camp2StTxt(st,id){if(st==='done')return '✔ splněno';if(st==='lock')return 'zamčeno';if(st==='alt')return 'jiná cesta';return camp2Grp(id)?'volba cesty':'připraveno';}
function camp2Pos(id){   // poloha mise v souřadnicích celé mapy: start velitele / první naší jednotky / základny, jinak střed výseku
  var i=camp2Classic(id),w;if(i>=0){w=WINS[CAMPD[i]&&CAMPD[i].win]||WINS.klasik;return [w[1],w[2]];}
  var d=misDef(id),S=d&&d.start||{},p=null;if(!d)return [0,0];
  if(Array.isArray(S.hero))p=S.hero;
  if(!p)(S.units||[]).some(function(u){if(u[1]===0&&isNum(u[2])&&isNum(u[3])){p=[u[2],u[3]];return true;}return false;});
  if(!p&&Array.isArray(S.hq))p=S.hq;
  if(!p){w=WINS[d.win]||WINS.klasik;p=[w[1],w[2]];}
  return [p[0],p[1]];
}
function camp2W2(id){var d=camp2Classic(id)<0?misDef(id):null;return !!d&&d.w2===true;}   // mise v souřadnicích světa W2 (mise-4.js a dál): mimo ortofoto Prahy 12
function camp2MapPts(){   // body všech misí (stejné místo se rozestoupí po spirále v rámci téhož podkladu), dějství, pořadové číslo, w = mapa celé Prahy
  var P=[],n=0;
  CAMP2ACTS.forEach(function(A,a){A.ids.forEach(function(id){n++;var b=camp2Pos(id),w=camp2W2(id),x=b[0],z=b[1],k=0,th=w?500:380,sp=w?500:400;
    while(k<24&&P.some(function(q){return q.w===w&&Math.hypot(q.x-x,q.z-z)<th;})){k++;x=b[0]+Math.cos(k*2.4)*sp*Math.sqrt(k);z=b[1]+Math.sin(k*2.4)*sp*Math.sqrt(k);}
    P.push({id:id,a:a,n:n,x:x,z:z,w:w});});});
  return P;
}
// schématická mapa Prahy pro mise ve světě W2: obrysy sektorů Tažení (data se načtou na pozadí, STRG.secs) a body misí; bez obrysů je pořád použitelná
var C2VIEW=null,C2VB=null;   // C2VIEW: 'o' ortofoto Prahy 12 / 'w' celá Praha; C2VB: výřez schématu {bx,bz,sz}
function camp2SecSvg(){
  if(!C2VB||typeof STRG==='undefined'||!STRG.ready||!STRG.secs)return '';
  var B=C2VB,SE=STRG.secs(),h='',i,p,r,k;
  for(i=0;i<SE.length;i++){var S=SE[i],bb=S.bbox;if(!bb||bb[2]<B.bx||bb[0]>B.bx+B.sz||bb[3]<B.bz||bb[1]>B.bz+B.sz)continue;
    var d='';for(p=0;p<S.polygons.length;p++)for(r=0;r<S.polygons[p].length;r++){var q=S.polygons[p][r];
      for(k=0;k+1<q.length;k+=2)d+=(k?'L':'M')+((q[k]-B.bx)/B.sz*100).toFixed(1)+' '+((q[k+1]-B.bz)/B.sz*100).toFixed(1);d+='Z';}
    if(d)h+='<path class="sec" d="'+d+'"/>';}
  return h;
}
function camp2MapHTML(){
  var P=camp2MapPts();if(!P.length)return '';
  var hasW=P.some(function(q){return q.w;}),hasO=P.some(function(q){return !q.w;}),nx=camp2Next(),by0={};P.forEach(function(q){by0[q.id]=q;});
  if(!C2SEL||!by0[C2SEL])C2SEL=nx||P[P.length-1].id;
  if(C2VIEW!=='o'&&C2VIEW!=='w')C2VIEW=by0[C2SEL].w?'w':'o';
  if((C2VIEW==='w'&&!hasW)||(C2VIEW==='o'&&!hasO))C2VIEW=hasW?'w':'o';
  var sch=C2VIEW==='w',V=P.filter(function(q){return q.w===sch;});
  if(by0[C2SEL].w!==sch)C2SEL=(nx&&by0[nx].w===sch?nx:V[V.length-1].id);   // vybraná mise musí být na zobrazené mapě
  var x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;V.forEach(function(q){x0=Math.min(x0,q.x);x1=Math.max(x1,q.x);z0=Math.min(z0,q.z);z1=Math.max(z1,q.z);});
  var sz,cx,cz,bx,bz;
  if(sch){sz=Math.max(6000,Math.max(x1-x0,z1-z0)+2400);cx=(x0+x1)/2;cz=(z0+z1)/2;bx=cx-sz/2;bz=cz-sz/2;C2VB={bx:bx,bz:bz,sz:sz};}
  else{sz=Math.min(8000,Math.max(x1-x0,z1-z0)+1400);cx=cl((x0+x1)/2,-4000+sz/2,4000-sz/2);cz=cl((z0+z1)/2,-4000+sz/2,4000-sz/2);bx=cx-sz/2;bz=cz-sz/2;}
  function px(v){return ((v-bx)/sz*100).toFixed(2);}function pz(v){return ((v-bz)/sz*100).toFixed(2);}
  var by={},L='',M='';V.forEach(function(q){by[q.id]=q;});
  function cls(id){var s=camp2St(id);return s==='done'?'dn':(s==='alt'?'al':(s==='lock'?'lk':'op'));}
  function ln(a,b){var A=by[a],B=by[b];if(!A||!B)return;var c=cls(b);if(cls(a)==='al')c='al';
    L+='<line x1="'+px(A.x)+'" y1="'+pz(A.z)+'" x2="'+px(B.x)+'" y2="'+pz(B.z)+'" class="'+c+'" style="stroke:'+C2COL[B.a%C2COL.length]+'"/>';}
  var prev=[];   // čáry pořadí: možnosti volby mají společného předchůdce i následníka; volné dějství: z předchozího do všech, finále z ostatních
  CAMP2ACTS.forEach(function(A){var F=A.free;
    if(F){A.ids.forEach(function(id){if(id!==F.final)prev.forEach(function(p){ln(p,id);});});
      A.ids.forEach(function(id){if(id!==F.final)ln(id,F.final);});prev=[F.final];return;}
    A.ids.forEach(function(id){var g=camp2Grp(id);
      prev.forEach(function(p){ln(p,id);});
      if(!g)prev=[id];else if(g.ids[g.ids.length-1]===id)prev=g.ids.slice();});});
  V.forEach(function(q){var s=camp2St(q.id),M0=camp2Def(q.id),nm=esc(M0?M0.n:q.id);if(q.id===nx)s='next';
    M+='<button class="cmk '+s+(q.id===C2SEL?' sel':'')+'" data-cmk="'+esc(q.id)+'" style="left:'+px(q.x)+'%;top:'+pz(q.z)+'%;--ac:'+C2COL[q.a%C2COL.length]+'" title="'+nm+'" aria-label="'+nm+'">'+(s==='done'?'✔':q.n)+'</button>';});
  var h,tabs='';
  if(sch){h='<div class="cmap sch" id="cmap"><svg viewBox="0 0 100 100" preserveAspectRatio="none"><g id="cmsec">'+camp2SecSvg()+'</g>'+L+'</svg>'+M+'</div>';
    if(typeof STRG!=='undefined'&&!STRG.ready&&STRG.load)STRG.load().then(function(){var g=$('cmsec');if(g&&C2VIEW==='w')g.innerHTML=camp2SecSvg();}).catch(function(e){console.warn('Mapa tažení: data strategické vrstvy se nenačetla ('+(e&&e.message||e)+')');});}
  else{var bs=(800000/sz).toFixed(2),bpx=(sz>=8000?0:(bx+4000)/(8000-sz)*100).toFixed(2),bpz=(sz>=8000?0:(bz+4000)/(8000-sz)*100).toFixed(2);
    h='<div class="cmap" id="cmap"><div class="cmimg" style="background-image:url('+C2ORTHO+');background-size:'+bs+'% '+bs+'%;background-position:'+bpx+'% '+bpz+'%"></div>';
    h+='<svg viewBox="0 0 100 100" preserveAspectRatio="none">'+L+'</svg>'+M+'</div>';}
  if(hasW&&hasO)tabs='<div class="cmtab"><button class="tb'+(sch?'':' on')+'" data-cmv="o">Praha 12</button><button class="tb'+(sch?' on':'')+'" data-cmv="w">Celá Praha</button></div>';
  h+='<div class="cmleg">';
  CAMP2ACTS.forEach(function(A,a){h+='<span><i style="--ac:'+C2COL[a%C2COL.length]+'"></i>'+esc(A.n)+'</span>';});
  return '<div class="cmw"><div class="cmm">'+tabs+h+'</div></div><aside class="cmd" id="cmd" aria-live="polite">'+camp2Detail(C2SEL)+'</aside></div>';
}
function camp2Detail(id){   // detail mise na mapě (vpravo): dějství, stav, název, briefing, odměna, Spustit misi
  var M=camp2Def(id);if(!M)return '';var st=camp2St(id),g=camp2Grp(id),an='';
  CAMP2ACTS.forEach(function(A){if(A.ids.indexOf(id)>=0)an=A.n;});
  var h='<div class="cmh"><span class="cma">'+esc(an)+'</span><span class="cms '+st+'">'+camp2StTxt(st,id)+'</span></div><h3 class="cmt">'+esc(M.n)+'</h3>';
  if(g){var ch=camp2Choice(g.key),oth=g.ids.filter(function(q){return q!==id;}).map(function(q){var x=camp2Def(q);return x?x.n:q;}).join(', ');
    if(st==='alt'){var cd=camp2Def(ch);h+='<p class="cmc">Zvolil jsi jinou cestu: <b>'+esc(cd?cd.n:ch)+'</b>.</p>';}
    else if(!ch)h+='<p class="cmc">'+esc(g.n||'Volba cesty.')+' Splněním této mise se druhá cesta ('+esc(oth)+') <b>zavře natrvalo</b> a další mise začne podle tvé volby.</p>';}
  if(st==='lock')return h+'<p class="cmb">Mise je zatím zamčená. Nejdřív dokonči předchozí.</p>';
  if(st==='alt')return h;
  return h+'<p class="cmb">'+camp2Html(M.b)+'</p><p class="cmr"><span>odměna</span>zkušenosti velitele, přeživší družina a odemčení dalších misí</p><button class="cta pri" data-c2="'+esc(id)+'">'+(st==='done'?'Spustit znovu':'Spustit misi')+'</button>';
}
// ---------- výuková mise Výcvik (mise-0.js): mimo postup kampaně, nic neodemyká ani nezamyká ----------
// Nový hráč = bez splněné mise kampaně a bez dohraného výcviku (pp_vycvik) → zvýrazněná položka „Začni tady“. Nikdy povinná.
function vycvikNew(){try{if(localStorage.getItem('pp_vycvik')==='1')return false;}catch(e){}return !(CAMP2&&CAMP2.done&&CAMP2.done.length);}
function vycvikBtn(pri){var n=vycvikNew();return '<button class="cta'+(n?' pri vyc':(pri?' pri':''))+'" data-vy="1">Výcvik<small>'+(n?'5 až 8 minut, vysvětlí ovládání krok za krokem':'krátká výuková mise, kdykoli si ji můžeš zopakovat')+'</small></button>';}
function vycvikPlay(){if(!MREADY||MP.on||!misDef('vycvik'))return;menuFac=(CAMP2&&CAMP2.fac)||menuFac||'pra';campView=false;misLoad('vycvik');}
function vycvikDone(){try{localStorage.setItem('pp_vycvik','1');}catch(e){}}
// ---------- obrazovka kampaně ----------
function openCamp(){showMenu('camp');}
var C2SUB='map';   // podzáložka Kampaně: map (mapa tažení / výběr frakce), city (mise ve městě), hero (velitel a účet), list (seznam misí)
function renderCamp(){
  cityPark();   // sekce Mise ve městě je jediný živý uzel (obsluhy v 37-zony), před přepsáním #mb ji vyjmout
  var acc='<div class="acct" id="acct">'+acctHTML()+'</div>',h='',top='',sv=STRG.menuHTML();
  var subs=CAMP?[['map','Mapa kampaně'],['city','Mise ve městě'],['hero','Velitel a účet'],['list','Seznam misí']]:[['map','Nová kampaň'],['city','Mise ve městě'],['hero','Účet']];
  if(!subs.some(function(q){return q[0]===C2SUB;}))C2SUB='map';
  var vy=misDef('vycvik')?'<div class="ctas">'+vycvikBtn(false)+'</div>':'';
  if(sv||vy)top='<div class="ctop'+(sv&&vy?' two':'')+'">'+sv+vy+'</div>';   // karta „Bitva o Prahu“ (42-strateg) a Výcvik vedle sebe
  top+='<div class="csub" role="tablist" aria-label="Kampaň">'+subs.map(function(q){return '<button type="button" role="tab" class="tb'+(q[0]===C2SUB?' on':'')+'" aria-selected="'+(q[0]===C2SUB)+'" data-csub="'+q[0]+'">'+q[1]+'</button>';}).join('')+'</div>';
  if(C2SUB==='city')h='<div id="cityslot"></div>';
  else if(C2SUB==='hero'){
    if(CAMP){var H0=CAMP2.hero;
      h+='<div class="chero"><div class="chp">'+campPortrait()+'</div><div><b>'+(HKIT[CAMP2.fac]||HKIT.pra).name+'</b> · '+FACN[CAMP2.fac]+'<br>Úroveň '+H0.lvl+' · dovednosti '+H0.tree.length+' · výbava '+H0.gear.filter(function(g){return g;}).length+'/3'+(H0.pts?' · <em>'+bodu(H0.pts)+'</em>':'')+'</div></div>';
      if(CAMP2.squad.length)h+='<p class="csq">Družina: '+camp2SqTxt(CAMP2.squad)+'</p>';}
    h+=acc;if(CAMP)h+='<p class="cres"><button class="lnk" id="creset">Nová kampaň (smaže dosavadní postup)</button></p>';
  }else if(!CAMP){
    h+='<p>Vyber frakci pro novou kampaň. Později ji nejde změnit.</p><div class="facs cfac"><button class="fc" data-cn="pra"><b>Pražský odboj</b><span>Poručík Horák · odolné budovy · těžký tank</span></button><button class="fc" data-cn="poust"><b>Pouštní klany</b><span>Jarmila „Duna“ · rychlé jednotky · pouštní stíhač</span></button></div>';
  }else if(C2SUB==='list'){
    var nx=camp2Next();h='<div class="cmlist" data-scroll>';
    CAMP2ACTS.forEach(function(A){
      h+='<h3 class="cact">'+esc(A.n)+'</h3><ol class="cml">';
      A.ids.forEach(function(id){var M=camp2Def(id);if(!M)return;var st=camp2St(id);if(id===nx)st='next';
        h+='<li class="'+st+'"><div class="cmh"><b>'+esc(M.n)+'</b><span>'+camp2StTxt(st,id)+'</span></div>'+(st!=='lock'&&st!=='alt'?'<p>'+camp2Html(M.b)+'</p><button class="tb" data-c2="'+esc(id)+'">'+(st==='done'?'Hrát znovu':'Hrát')+'</button>':'')+'</li>';});
      h+='</ol>';});
    h+='</div>';
  }else h+=camp2MapHTML();
  $('mb').innerHTML=top+h;
  var cs=$('cityslot');if(cs&&$('zmisg'))cs.appendChild($('zmisg'));
}
$('mb').addEventListener('click',function(ev){
  var b=ev.target.closest('button');if(!b)return;
  if(b.dataset.stg){STRG.fromMenu(b.dataset.stg==='new',b);return;}
  if(b.dataset.csub){C2SUB=b.dataset.csub;renderCamp();return;}
  if(b.dataset.cmv){C2VIEW=b.dataset.cmv==='w'?'w':'o';C2SEL=null;renderCamp();return;}
  if(b.dataset.cmk){C2SEL=b.dataset.cmk;var d=$('cmd');if(d)d.innerHTML=camp2Detail(C2SEL);document.querySelectorAll('#mb .cmk').forEach(function(m){m.classList.toggle('sel',m.dataset.cmk===C2SEL);});if(d&&d.scrollIntoView)d.scrollIntoView({block:'nearest',behavior:'smooth'});return;}
  if(b.dataset.cn){CAMP2=camp2New(b.dataset.cn==='poust'?'poust':'pra');camp2Save();campSync();renderCamp();return;}
  if(!MREADY&&!MP.on&&(b.dataset.vy||b.dataset.c2||b.dataset.cm!=null)){loadNote();return;}   // mapa a modely se ještě načítají: ať tlačítko neprojde bez odezvy
  if(b.dataset.vy){vycvikPlay();return;}
  if(b.dataset.c2){camp2Play(b.dataset.c2);return;}
  if(b.dataset.cm!=null){campStart(+b.dataset.cm);return;}
  if(b.id==='creset'){if(b.dataset.ok){CAMP2=null;campSync();try{localStorage.removeItem('pp2_camp2');localStorage.setItem('pp2_camp2x','1');}catch(e){}sbPush(true);renderCamp();}else{b.dataset.ok=1;b.textContent='Opravdu smazat postup? Klikni znovu';}return;}
  if(b.id==='alog'||b.id==='areg'){acctSubmit(b.id==='areg');return;}
  if(b.id==='aout'){sbSignOut();return;}
  if(b.id==='arec'){acctRecover();return;}
  if(b.id==='atog'){acctMode=acctMode==='reg'?'log':'reg';$('acct').innerHTML=acctHTML();return;}
});
// ---------- účet (Supabase) ----------
var SB={url:'https://ryfhbzotchnirkbtslzf.supabase.co',key:'sb_publishable_iEDV2otq-sizgaKf6ybegA_iwGRYBd3',s:null,busy:false,info:'',last:0};
try{SB.s=JSON.parse(localStorage.getItem('pp_sb')||'null');}catch(e){}
var acctMode='log';
function sbStore(){try{if(SB.s)localStorage.setItem('pp_sb',JSON.stringify(SB.s));else localStorage.removeItem('pp_sb');}catch(e){}}
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function sbReq(path,opt){
  opt=opt||{};var h={apikey:SB.key,'Content-Type':'application/json'};if(opt.auth&&SB.s)h.Authorization='Bearer '+SB.s.access_token;for(var k in opt.h)h[k]=opt.h[k];
  return fetch(SB.url+path,{method:opt.m||'GET',headers:h,body:opt.body?JSON.stringify(opt.body):undefined}).then(function(r){return r.text().then(function(t){var j=null;try{j=t?JSON.parse(t):null;}catch(e){}if(!r.ok){var m=(j&&(j.msg||j.error_description||j.message||j.error))||('HTTP '+r.status);throw new Error(m);}return j;});});
}
function sbSess(j){SB.s={access_token:j.access_token,refresh_token:j.refresh_token,exp:Date.now()+(j.expires_in||3600)*1000,uid:j.user&&j.user.id,email:j.user&&j.user.email,nick:(j.user&&j.user.user_metadata&&j.user.user_metadata.nick)||(SB.s&&SB.s.nick)||''};sbStore();}
function sbFresh(){
  if(!SB.s)return Promise.reject(new Error('nepřihlášen'));
  if(Date.now()<SB.s.exp-60000)return Promise.resolve();
  return sbReq('/auth/v1/token?grant_type=refresh_token',{m:'POST',body:{refresh_token:SB.s.refresh_token}}).then(sbSess).catch(function(e){SB.s=null;sbStore();throw e;});
}
function czErr(m){m=String(m||'');if(/Invalid login/i.test(m))return 'Špatný e-mail nebo heslo.';if(/not confirmed/i.test(m))return 'E-mail ještě není potvrzený – klikni na odkaz v poště.';if(/already registered|already been registered/i.test(m))return 'Tento e-mail už má účet – přihlas se.';if(/at least 6|Password should/i.test(m))return 'Heslo musí mít aspoň 6 znaků.';if(/rate limit|security purposes/i.test(m))return 'Příliš mnoho pokusů, zkus to za chvíli.';if(/Failed to fetch|NetworkError|Load failed/i.test(m))return 'Bez připojení k internetu – postup se ukládá jen v tomto prohlížeči.';return m;}
function acctHTML(){
  if(SB.s)return '<div class="arow"><span>Přihlášen: <b>'+esc(SB.s.nick||SB.s.email)+'</b>'+(SB.s.nick?' <small>('+esc(SB.s.email)+')</small>':'')+'</span><button class="tb" id="aout">Odhlásit</button></div><div class="ainf">'+esc(SB.info||syncLine())+'</div>';
  var reg=acctMode==='reg';
  return '<div class="ahd"><b>'+(reg?'Registrace':'Přihlášení')+'</b> <span>– s účtem se postup kampaně uloží do cloudu a můžeš psát vzkazy. Hrát jde i bez účtu.</span></div><div class="af">'+(reg?'<input id="anick" maxlength="24" placeholder="Přezdívka" autocomplete="nickname">':'')+'<input id="amail" type="email" placeholder="E-mail" autocomplete="email"><input id="apass" type="password" placeholder="Heslo (min. 6 znaků)" autocomplete="'+(reg?'new-password':'current-password')+'"><button class="tb on" id="'+(reg?'areg':'alog')+'">'+(reg?'Vytvořit účet':'Přihlásit')+'</button></div><div class="ainf">'+esc(SB.info)+'</div><div class="alinks"><button class="lnk" id="atog">'+(reg?'Už mám účet – přihlásit':'Nemám účet – registrovat')+'</button>'+(reg?'':' · <button class="lnk" id="arec">Zapomenuté heslo</button>')+'</div>';
}
function acctInfo(t){SB.info=t;var a=$('acct');if(a)a.innerHTML=acctHTML();}
function acctSubmit(reg){
  if(SB.busy)return;var em=($('amail').value||'').trim(),pw=$('apass').value||'',nk=reg?($('anick').value||'').trim().slice(0,24):'';
  if(!/^\S+@\S+\.\S+$/.test(em)){acctInfo('Zadej platný e-mail.');return;}if(pw.length<6){acctInfo('Heslo musí mít aspoň 6 znaků.');return;}
  SB.busy=true;SB.info='Moment…';var keep=[em,nk];acctInfo('Moment…');
  var p=reg?sbReq('/auth/v1/signup?redirect_to='+encodeURIComponent(location.protocol.indexOf('http')===0?location.origin+location.pathname:'https://pavelxrakusan.github.io/prazska-poust/'),{m:'POST',body:{email:em,password:pw,data:{nick:nk}}}):sbReq('/auth/v1/token?grant_type=password',{m:'POST',body:{email:em,password:pw}});
  p.then(function(j){SB.busy=false;
    if(j&&j.access_token){sbSess(j);SB.info='';acctInfo('Přihlášeno. Synchronizuji postup…');return sbPull();}
    acctMode='log';acctInfo('Účet vytvořen. Poslali jsme ti potvrzovací e-mail – klikni na odkaz a pak se tady přihlas.');
    setTimeout(function(){if($('amail'))$('amail').value=keep[0];},0);
  }).catch(function(e){SB.busy=false;acctInfo(czErr(e.message));setTimeout(function(){if($('amail'))$('amail').value=keep[0];},0);});
}
function acctRecover(){
  var em=($('amail').value||'').trim();if(!/^\S+@\S+\.\S+$/.test(em)){acctInfo('Napiš svůj e-mail a klikni znovu na „Zapomenuté heslo“.');return;}
  sbReq('/auth/v1/recover',{m:'POST',body:{email:em}}).then(function(){acctInfo('Poslali jsme ti e-mail s odkazem pro nové heslo.');}).catch(function(e){acctInfo(czErr(e.message));});
}
function sbSignOut(){var s=SB.s;SB.s=null;sbStore();SB.info='Odhlášeno. Postup zůstává i v tomto prohlížeči.';if(s)fetch(SB.url+'/auth/v1/logout',{method:'POST',headers:{apikey:SB.key,Authorization:'Bearer '+s.access_token}}).catch(function(){});if(campView)renderCamp();if(MTAB==='forum')renderForum();}
function campScore(c){return c?c.done.length*100+(c.hero?c.hero.lvl:0):-1;}
function sbPull(){
  return sbFresh().then(function(){return sbReq('/rest/v1/progress?select=nick,data,updated_at&user_id=eq.'+SB.s.uid,{auth:true});}).then(function(rows){
    var R=rows&&rows[0];
    if(R&&R.nick&&!SB.s.nick){SB.s.nick=R.nick;sbStore();}
    return sbMerge(R&&R.data);
  }).then(function(){if(campView)renderCamp();if(MTAB==='forum')renderForum();}).catch(function(e){SB.info=czErr(e.message);if(campView)renderCamp();if(MTAB==='forum')renderForum();});
}
// data z účtu (progress.data): klasická kampaň (ostrá verze) jen do paměti CAMP1 (pp_camp beta nemění), kampaň 2 z pole c2 (novější t vyhrává).
// Bez c2 (ostrá verze data přepsala) zůstane lokální pp_camp2 a nahraje se znovu. Poškozená data se ignorují.
function sbMerge(D){
  D=D&&typeof D==='object'&&!Array.isArray(D)?D:null;
  var rc=D&&Array.isArray(D.done)?camp1Clean(D):null;   // čistá kopie, cizí pole (i c2) se nepřenesou
  if(rc&&(!CAMP1||campScore(rc)>campScore(CAMP1)||(campScore(rc)===campScore(CAMP1)&&(rc.t||0)>(CAMP1.t||0))))CAMP1=rc;
  var r2=D?D.c2:undefined;
  SBC2X=r2&&typeof r2==='object'&&!Array.isArray(r2)&&isNum(r2.v)&&r2.v>2?JSON.parse(JSON.stringify(r2)):null;   // novější formát z novější bety: nepřepisovat, hrát lokálně
  var c2=SBC2X?null:camp2Clean(r2),before=CAMP2?JSON.stringify(CAMP2):'';
  if(c2)CAMP2=CAMP2?camp2Merge(CAMP2,c2):c2;   // dvě zařízení: sloučit
  else if(!CAMP2&&!SBC2X&&CAMP1&&!camp2Flag())CAMP2=camp2Conv(CAMP1);   // nové zařízení: převod klasické kampaně z účtu
  camp2Fill();
  var after=CAMP2?JSON.stringify(CAMP2):'',got=after!==before;
  if(got){camp2Save(false,true);campSync();}
  if((!SBC2X&&CAMP2&&after!==(c2?JSON.stringify(c2):''))||(CAMP1&&CAMP1!==rc)){if(SB.s)SB.info='Postup uložen do účtu.';return sbPush();}
  if(SB.s)SB.info=got?'Postup načten z účtu.':(CAMP2?'Postup je v účtu aktuální.':'Účet je připravený. Začni kampaň.');
}
function sbData(clear){   // co se nahraje: klasická kampaň beze změny + c2 (clear = smazat jen kampaň 2); c2 novějšího formátu (SBC2X) se vrací beze změny
  var d=CAMP1?JSON.parse(JSON.stringify(CAMP1)):{};delete d.c2;
  if(SBC2X)d.c2=SBC2X;else if(!clear&&CAMP2)d.c2=JSON.parse(JSON.stringify(CAMP2));
  return d;
}
function sbPush(clear){
  if(window.__benchOn||window.PP_MISERR)return Promise.resolve();   // PP_MISERR: mise se nenačetly celé, cloud nepřepisovat
  if(!SB.s)return Promise.resolve();
  return sbFresh().then(function(){return sbReq('/rest/v1/progress?on_conflict=user_id',{m:'POST',auth:true,h:{Prefer:'resolution=merge-duplicates,return=minimal'},body:{user_id:SB.s.uid,nick:SB.s.nick||null,data:sbData(clear),updated_at:new Date().toISOString()}});})
    .then(function(){SB.last=Date.now();SB.info='';}).catch(function(e){SB.info='Uložení do účtu selhalo: '+czErr(e.message);});
}
function syncLine(){return SB.s?(SB.last?'Postup je uložený v účtu '+esc(SB.s.nick||SB.s.email)+'.':'Přihlášen jako '+esc(SB.s.nick||SB.s.email)+'.'):'Postup je uložený jen v tomto prohlížeči. Přihlas se v Kampani, ať ho neztratíš.';}
if(SB.s)setTimeout(sbPull,1500);
mtab('home');
function bodu(n){return n+(n===1?' volný bod':(n<5?' volné body':' volných bodů'));}
function campPortrait(){var f=FACT[0];FACT[0]=CAMP.fac;var h=portraitHTML(0);FACT[0]=f;return h;}
window.__ppLoaded.push('96-kampan-ucet');
