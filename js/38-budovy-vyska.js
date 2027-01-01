'use strict';
// Pražská poušť (beta2) – jádro hry, část 38-budovy-vyska: obsazení budov pěchotou (krok 2) a výškový bonus z terénu (krok 3)
// návrhu docs/beta2/DESIGN-KAMPAN.md. Klasický skript ve sdíleném globálním rozsahu (window.PPJS), viz CLAUDE.md „Orientace v betě“.
// Jen s novými daty (MAP2.on a načtené záznamy RÚIAN). Ve staré mapě (#legacy) jsou GAR.on i VYS.on false a všechny háčky vrací 1 / nic.
//
// OBSAZENÍ BUDOV (posádky)
//   Kapacita z RÚIAN: podlaží × zastavěná plocha / GAR_M2 (1 voják na 250 m² podlahové plochy), 2–20; bez podlaží odhad z okapu (3,2 m na patro),
//   bez zastavěné plochy půdorys. Neobsaditelné: garáže a kůlny (typ 3), garáž, skleník, hráze a jezy (RÚIAN 18, 21, 22–29), půdorys < 40 m², okap < 2,6 m.
//   Budovy dominant (b.zlm z manifestu dominant, 37-zony) od 40 m² jsou obsaditelné vždy, aspoň pro 4 vojáky (věže Karlova mostu, Týn…).
//   Kryt b.gk = podíl poškození, který posádka dostane: panel / monolit 0,35, kostel a zámek 0,35, kámen nebo stavba před rokem 1920 0,4, cihly 0,5,
//   lehká hala 0,65, dřevo 0,8, jinak 0,55. Hra nemá oheň, takže starý kamenný dům je jen odolný.
//   Výška okapu (IPR): dostřel ×(1 + min(0,4; 0,008·h)) (+8 % za 10 m, strop +40 %), výhled ×(1 + min(0,8; 0,016·h)); s terénem nejvýš ×1,6.
//   Nemocnice (bod OSM „nemocnice/poliklinika“ v půdorysu nebo nejbližší větší budova do 60 m) léčí posádku 2 HP/s, zdravotník v posádce léčí ostatní.
//   Posádka = záznamy b.gq (jako náklad transportéru), entity zmizí. Záznam má tvar entity (x, z, team, def, hp…), takže ho fire/damage/findEnemy
//   berou jako pěšáka: nepřítel na něj střílí přímo (findEnemy → garFE) a dostane jen podíl b.gk; zásah budovy (osmDamage) zraní jednoho člena
//   (amt × GAR_BK × b.gk, po řadě). Pod GAR_LOW (25 %) HP budovy posádka vyběhne (−15 % HP), zřícení zabije polovinu (nejraněnější) a zbytek vyběhne s −40 % HP.
//   Povely: 'gb' {ids, tb} = obsadit (pěchota dojde ke vchodu = průchozí bod u půdorysu), 'gx' {tb} = vyklidit.
//   AI (garAi z aiTick, jednou za 6 s): obsadí nejvyšší budovu v zóně dominanty, kterou drží nebo dobývá, a u velitelství při vpádu;
//   cizí posádku, kterou vidí u základny nebo ve své zóně, vyhání útokem (raketometníci, tanky, dělostřelectvo) na budovu.
// VÝŠKOVÝ BONUS Z TERÉNU (DMR 5G, H)
//   Předpočítaná mřížka VYS.RM (32 m) = průměr 16 výšek v kruzích 120 a 260 m. Převýšení nad okolím p = H(buňka 8 m) − RM, u jednotky se
//   přepočítá jen při změně buňky 8 m (e.vyc). Bonus f(p) = clamp((p − 5)/50, 0, 1): výhled ×(1 + 0,5·f), dosah hledání cíle ×(1 + 0,3·f).
//   Dostřel na konkrétní cíl podle převýšení d = výška střelce − výška cíle (pata): d > 10 m: ×(1 + 0,2·min(1,(d−10)/50)) (strop ×1,2 při 60 m), d < −5 m (do kopce):
//   ×(1 − 0,1·min(1,(−d−5)/30)). Letectvo bez bonusu. Zákryt hřbetem (line of sight) se nepočítá.
var GAR={on:false,uik:-2,ms:0,f1:''},GARB=[],GAR_M2=250,GAR_MIN=2,GAR_MAX=20,GAR_LOW=.25,GAR_BK=.6,GAR_HEAL=2;
var VYS={on:false,n:0,c:32,RM:null,ms:0};
var VYS_S=Math.SQRT1_2,VYS_DX=[1,VYS_S,0,-VYS_S,-1,-VYS_S,0,VYS_S],VYS_DZ=[0,VYS_S,1,VYS_S,0,-VYS_S,-1,-VYS_S];
// ---------- výška z terénu ----------
function vysInit(){
  VYS.on=false;VYS.RM=null;VYS.n=0;
  if(!MAP2.on||!MAP2.ok)return;
  var t0=performance.now(),C=VYS.c,n=Math.ceil(2*HALF/C),RM=new Float32Array(n*n),i,j,k;
  for(j=0;j<n;j++)for(i=0;i<n;i++){var x=i*C-HALF+C/2,z=j*C-HALF+C/2,s=0;
    for(k=0;k<8;k++)s+=H(x+VYS_DX[k]*120,z+VYS_DZ[k]*120)+H(x+VYS_DX[k]*260,z+VYS_DZ[k]*260);
    RM[j*n+i]=s/16;}
  VYS.n=n;VYS.RM=RM;VYS.on=true;VYS.ms=performance.now()-t0;
}
function vysRM(x,z){var C=VYS.c,n=VYS.n,i=Math.floor((x+HALF)/C),j=Math.floor((z+HALF)/C);if(i<0)i=0;else if(i>=n)i=n-1;if(j<0)j=0;else if(j>=n)j=n-1;return VYS.RM[j*n+i];}
function vysUpd(e){   // převýšení jednotky nad okolím, přepočet jen při změně buňky 8 m
  var i=Math.floor((e.x+HALF)*.125),j=Math.floor((e.z+HALF)*.125),c=j*16384+i;
  if(e.vyc!==c){e.vyc=c;var x=i*8-HALF+4,z=j*8-HALF+4;e.vyg=H(x,z);e.vyp=e.vyg-vysRM(x,z);}
}
function vysF(p){return p>5?Math.min(1,(p-5)/50):0;}
function vysG(e){if(e.gm)return e.gy;if(e.osm)return e.base+1.2;vysUpd(e);return e.vyg;}   // výška paty (posádka: pata budovy)
function vysK(u,t){   // dostřel u na cíl t podle převýšení
  if(!VYS.on||!t||!t.def||u.def.air||t.def.air)return 1;
  var d=vysG(u)-vysG(t);
  if(d>10)return 1+.2*Math.min(1,(d-10)/50);   // strop +20 % při 60 m
  if(d<-5)return 1-.1*Math.min(1,(-d-5)/30);
  return 1;
}
function vysRS(u){if(!VYS.on||u.def.air||u.gm)return 1;vysUpd(u);return 1+.3*vysF(u.vyp);}   // dosah hledání cíle
function vysVK(e){if(!VYS.on||e.b||e.def.air)return 1;vysUpd(e);return 1+.5*vysF(e.vyp);}   // výhled (mlha)
function vysTxt(e){   // panel jednotky
  if(!VYS.on||!e||e.b||e.osm||e.dead||e.def.air)return '';vysUpd(e);var p=e.vyp;if(!(p>=5))return '';
  var f=vysF(p),kd=p>10?20*Math.min(1,(p-10)/50):0;   // dostřel na cíle v okolí (o p níž) jako vysK
  return ' · výška +'+Math.round(p)+' m: dostřel dolů +'+Math.round(kd)+' %, výhled +'+Math.round(50*f)+' %';
}
// ---------- budovy: kapacita, kryt, výška (statické z dat, počítá se jednou) ----------
function garPrep(b){
  if(b.gc!==undefined)return;
  b.gc=0;b.gk=1;b.grk=1;b.gvk=1;b.gfl=0;b.gpl=0;b.gmat='';
  if(!GAR.on||b.ru===undefined)return;
  var R=MAP2.B.rec,i=b.ru,vy=R.vyuziti[i],pod=R.podlazi[i],zs=R.zastavena[i],kon=R.konstrukce[i],rok=R.rok[i];
  var fl=pod>0?pod:Math.max(1,Math.round(b.h/3.2)),pl=zs>0?zs:R.area[i],dom=b.zlm!==undefined;
  b.gfl=fl;b.gpl=pl;
  if(pl>=40&&(dom||!(b.typ===3||vy===18||vy===21||(vy>=22&&vy<=29)||b.h<2.6)))b.gc=Math.max(dom?4:GAR_MIN,Math.min(GAR_MAX,Math.ceil(fl*pl/GAR_M2)));
  var pan=kon===4||kon===41||kon===43,mono=kon===11,sto=kon===2||kon===3||kon===10,old=rok>0&&rok<1920,wood=kon===6||kon===42||(kon>=61&&kon<=66),brick=kon===1||kon===5;
  if(b.typ===5||b.typ===6){b.gk=.35;b.gmat='silné kamenné zdivo';}
  else if(pan||mono){b.gk=.35;b.gmat=mono?'monolitický beton':'betonové panely';}
  else if(sto||(old&&!wood)){b.gk=.4;b.gmat=sto?'kámen':'staré zdivo (před 1920)';}
  else if(wood){b.gk=.8;b.gmat='dřevo';}
  else if(brick){b.gk=.5;b.gmat='cihly';}
  else if(b.typ===2){b.gk=.65;b.gmat='lehká hala';}
  else {b.gk=.55;b.gmat='smíšená konstrukce';}
  b.grk=1+Math.min(.4,.008*b.h);b.gvk=1+Math.min(.8,.016*b.h);
  b.gy0=b.base+1.2;b.gvt=1;if(VYS.on){var p=b.gy0-vysRM(b.x,b.z);b.gvt=1+.5*vysF(p);}
}
function garInit(){   // init (99-start), po zonInit: posádky a výška pro tento výsek
  GARB.length=0;GAR.uik=-2;
  GAR.on=!!(MAP2.on&&MAP2.ok&&MAP2.B&&MAP2.B.rec);
  vysInit();
  if(!GAR.on)return;
  var t0=performance.now();
  for(var i=0;i<BINFO.length;i++){var b=BINFO[i];b.bi=i;b.gq=null;b.gt=-1;garPrep(b);}
  // nemocnice: bod OSM v půdorysu, jinak nejbližší budova ≥ 200 m² do 60 m
  (MAP2.poi||[]).forEach(function(p){if(p[0]!==3||!(Math.abs(p[3])<HALF&&Math.abs(p[4])<HALF))return;var hit=null,nb=null,nd=60;
    bldNear(p[3],p[4],60,function(b){if(!hit&&pip(p[3],p[4],b.p))hit=b;var d=Math.hypot(b.x-p[3],b.z-p[4]);if(b.area>=200&&(d<nd||(d===nd&&nb&&b.bi<nb.bi))){nd=d;nb=b;}});
    var h=hit||nb;if(h)h.ghosp=1;});
  GAR.ms=performance.now()-t0;
}
function garReset(){   // newGame: žádné posádky
  for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]];if(b){b.gq=null;b.gt=-1;b.gi=0;}}
  GARB.length=0;GAR.uik=-2;
}
function garAdd(bi){var k=0;while(k<GARB.length&&GARB[k]<bi)k++;if(GARB[k]!==bi)GARB.splice(k,0,bi);}
function garDrop(b){b.gq=null;b.gt=-1;b.gi=0;var k=GARB.indexOf(b.bi);if(k>=0)GARB.splice(k,1);}
function garFree(b,team){   // volná místa pro tým (0 = nejde)
  if(!GAR.on||!b||!b.osm||b.dead)return 0;garPrep(b);
  if(b.gc<=0||b.hp<b.maxhp*GAR_LOW||(b.gt>=0&&b.gt!==team))return 0;
  return b.gc-(b.gq?b.gq.length:0);
}
function garPop(team){var n=0;for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]];if(b.gt===team)n+=b.gq.length;}return n;}
// průchozí body u půdorysu (vchody a místa výběhu), deterministicky z polygonu a navigační mřížky
function garExits(b){
  var P=[],p=b.p,n=p.length,k,d;
  for(k=0;k<n;k++){var vx=p[k][0],vz=p[k][1],dx=vx-b.x,dz=vz-b.z,l=Math.hypot(dx,dz)||1;
    for(d=3;d<=12;d+=3){var x=vx+dx/l*d,z=vz+dz/l*d;if(Math.abs(x)<HALF-10&&Math.abs(z)<HALF-10&&walkable(x,z)){P.push([x,z]);break;}}}
  if(!P.length){var f=nearestFree(Math.floor((b.x+HALF)/CS),Math.floor((b.z+HALF)/CS),20,walkC);P.push(f?[f[0]*CS-HALF+CS/2,f[1]*CS-HALF+CS/2]:[b.x,b.z]);}
  return P;
}
function garEntry(b,x,z){var P=garExits(b),best=P[0],bd=1e18;for(var k=0;k<P.length;k++){var d=Math.hypot(P[k][0]-x,P[k][1]-z);if(d<bd){bd=d;best=P[k];}}return best;}
// ---------- vstup a výstup ----------
function garStow(b,u){   // pěšák zmizí v budově, zůstane záznam (tvar entity pro fire/damage/findEnemy)
  if(!b.gq){b.gq=[];b.gt=u.team;b.gi=0;garAdd(b.bi);}
  var m={gm:1,id:u.id,type:u.type,team:u.team,def:u.def,x:b.x,z:b.z,r:Math.max(2,Math.min(14,b.r)*.8),hp:u.hp,maxhp:u.maxhp,xp:u.xp||0,vet:u.vet||0,cd:0,
    alt:b.h,gy:b.base+1.2,gb:b.bi,dead:false,target:null,b:false,lsT:null,lsV:true,lsN:0,nlN:0,nlX:0,nlZ:0,banT:null,banU:0};
  if(u.mk)m.mk=u.mk;if(u.mg)m.mg=u.mg;
  b.gq.push(m);
  u.dead=true;u.order=null;u.target=null;u.path=null;u.goal=null;scene.remove(u.mesh);ugFree(u.mesh);
  var i=selection.indexOf(u);if(i>=0){selection.splice(i,1);refreshPanel();}
  if(u.team===ME&&(b.gq.length===1||b.gq.length===b.gc))msg('🏠 '+b.def.name+': posádka '+b.gq.length+' / '+b.gc,1600);
}
function garOut(b,hurt,kill){   // posádka vyběhne ven (hurt = podíl ztracených HP), kill = kolik nejraněnějších zahyne
  var q=b.gq,out=[];if(!q){garDrop(b);return out;}
  var n=q.length,team=b.gt,dead={},k;
  if(kill>0){var ix=q.map(function(m,i){return i;}).sort(function(a,c){return q[a].hp-q[c].hp||a-c;});for(k=0;k<kill&&k<n;k++)dead[ix[k]]=1;}
  var P=garExits(b);
  for(k=0;k<n;k++){var m=q[k];m.dead=true;m.target=null;if(dead[k])continue;
    var pt=P[k%P.length],e=spawn(m.type,team,pt[0]+((k/P.length|0)%3-1)*1.2,pt[1]);
    e.maxhp=m.maxhp;e.hp=Math.max(1,m.hp*(1-(hurt||0)));e.xp=m.xp;e.vet=m.vet;if(m.mk)e.mk=m.mk;if(m.mg)e.mg=m.mg;out.push(e);}
  garDrop(b);return out;
}
function garCollapse(b){   // destroyOSM: zřícení zabije polovinu posádky
  var n=b.gq.length,tm=b.gt,o=garOut(b,.4,Math.ceil(n*.5));
  if(tm===ME)msg('⚠ Budova se zřítila: z posádky přežilo '+o.length+' z '+n,3500);
}
// ---------- zásahy ----------
function garDmg(m,amt,src){   // damage() na člena posádky: jen podíl krytu b.gk
  var b=BINFO[m.gb];if(m.dead||!b||!b.gq)return;
  m.hp-=amt*b.gk;
  if(src&&!m.target&&m.def.wpn&&src.team!==m.team&&!src.dead&&!src.osm&&canHit(m,src))m.target=src;
  if(m.hp>0)return;
  m.dead=true;m.target=null;gainXP(src,m);
  var i=b.gq.indexOf(m);if(i>=0)b.gq.splice(i,1);
  if(!b.gq.length){var tm=b.gt;garDrop(b);if(tm===ME)msg('⚠ Posádka budovy '+b.def.name+' padla',2500);}
}
function garBldHit(b,amt){   // osmDamage: zásah budovy zraní jednoho člena posádky (po řadě); vlastní palba ne
  if(!b.gq||!b.gq.length||b.hp<=0||(ZDMGT>=0&&ZDMGT===b.gt))return;   // hp ≤ 0: zřícení řeší garCollapse
  b.gi=((b.gi|0)+1)%b.gq.length;garDmg(b.gq[b.gi],amt*GAR_BK,null);
  if(b.gq&&b.gq.length&&b.hp>0&&b.hp<b.maxhp*GAR_LOW){var tm=b.gt,n=garOut(b,.15,0).length;if(tm===ME)msg('⚠ Budova se rozpadá – posádka ('+n+') vybíhá ven',3000);}
}
// findEnemy: první živý člen cizí posádky jako cíl (posádek je málo)
function garFE(u,range){
  for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]];if(b.gt===u.team||!b.gq.length)continue;
    if(Math.abs(b.x-u.x)>range+20||Math.abs(b.z-u.z)>range+20)continue;feCand(u,b.gq[0],range);}
}
// ---------- simulace (update, každý tick) ----------
function garRange(m,b,t){   // dostřel posádky od okraje budovy (m.r ≈ poloměr půdorysu)
  return m.def.range*Math.min(1.6,b.grk*vysK(m,t));}
function garSim(dt){
  if(!GARB.length)return;
  var L=GARB.slice();
  for(var i=0;i<L.length;i++){var b=BINFO[L[i]];if(!b||b.dead||!b.gq)continue;var q=b.gq;
    for(var k=0;k<q.length;k++){var m=q[k];if(m.dead)continue;
      if(b.ghosp&&m.hp<m.maxhp)m.hp=Math.min(m.maxhp,m.hp+GAR_HEAL*dt);
      if(m.type==='medic'){for(var j=0;j<q.length;j++){var o=q[j];if(o!==m&&o.hp<o.maxhp)o.hp=Math.min(o.maxhp,o.hp+m.def.heal*dt/Math.max(1,q.length-1));}continue;}
      if(!m.def.wpn)continue;
      m.cd-=dt;var t=m.target;
      if(t&&(t.dead||t.team===m.team||(t.gm&&BINFO[t.gb]===b)))t=m.target=null;
      if(t&&(dist(m,t)-t.r-m.r>garRange(m,b,t)*1.15||!fireLos(m,t)))t=m.target=null;
      if(!t&&(tickNo+m.id)%4===0)t=m.target=findEnemy(m,m.def.range*Math.min(1.6,b.grk*1.3)+m.r);
      if(t&&m.cd<=0&&dist(m,t)-t.r-m.r<=garRange(m,b,t)){fire(m,t);m.cd=m.def.cd*(.9+SRND()*.2);if(!b.gq)break;}
    }
  }
}
// unit order 'garr': dojít ke vchodu a zmizet v budově
function garAI(u,dt){
  var o=u.order,b=BINFO[o.b];
  if(!b||garFree(b,u.team)<=0){u.order=null;u.path=null;u.goal=null;return;}
  if(!o.ep){o.ep=garEntry(b,u.x,u.z);o.n=0;}
  var dx=u.x-o.ep[0],dz=u.z-o.ep[1];
  if(dx*dx+dz*dz<16){garStow(b,u);return;}
  goTo(u,o.ep[0],o.ep[1]);
  if(followPath(u,dt,1.2)&&!u.pending){if(dx*dx+dz*dz<81){garStow(b,u);return;}
    if(++o.n>3){u.order=null;u.path=null;u.goal=null;}else requestPath(u,o.ep[0],o.ep[1]);}
}
// ---------- povely (execCmd) ----------
function garB(team,tb,expl){   // budova z povelu: celé číslo v rozsahu, živá, (lidský tým) prozkoumaná
  if(!GAR.on||typeof tb!=='number'||tb<0||tb>=BINFO.length||Math.floor(tb)!==tb)return null;
  var b=BINFO[tb];if(b.dead)return null;
  if(expl&&HUMAN[team]){var k=fogIdx(b.x,b.z);if(!(k>=0&&EXPS[team][k]))return null;}
  return b;
}
function garCmd(team,c){   // 'gb': pěchota z ids obsadí budovu tb, ostatní jednotky jdou ke vchodu
  var b=garB(team,c.tb,true);if(!b||garFree(b,team)<=0)return false;
  var us=cmdEnts(team,c.ids,false),inf=us.filter(function(u){return infOk(u.type)&&!u.hero;});if(!inf.length)return false;
  inf.forEach(function(u){u.order={type:'garr',b:b.bi};u.target=null;u.goal=null;u.path=null;u.hold=false;});
  var rest=us.filter(function(u){return inf.indexOf(u)<0;});
  if(rest.length){var ep=garEntry(b,rest[0].x,rest[0].z);formation(rest,ep[0],ep[1],'move');}
  return true;
}
function garCmdX(team,c){   // 'gx': vlastní posádka budovy tb vyběhne
  var b=garB(team,c.tb,false);if(!b||!b.gq||b.gt!==team)return false;
  garOut(b,0,0);return true;
}
// ---------- AI (aiTick, jednou za 6 s) ----------
function garBest(x,z,R,t,zi){   // zi ≥ 0: budova musí ležet v zóně dominanty (počítá se do přítomnosti v zóně)
  var best=null,bs=-1;
  bldNear(x,z,R,function(b){if(Math.hypot(b.x-x,b.z-z)>R||garFree(b,t)<2||(zi>=0&&zonAt(b.x,b.z)!==zi))return;var s=b.h+(b.gk<.5?3:0);if(s>bs||(s===bs&&b.bi<best.bi)){bs=s;best=b;}});
  return best;
}
function garAi(hq,fight,intr){
  if(!GAR.on)return;var PL=AIP[AIT],t=AIT,i,b;if((PL.garT||0)>time)return;PL.garT=time+6;
  // útok na budovu, kde už cizí posádka není: zrušit
  fight.forEach(function(u){var o=u.order;if(o&&o.gev&&!(o.target.gt>=0&&o.target.gt!==t&&!o.target.dead)){u.order=null;u.target=null;u.path=null;u.goal=null;}});
  // a) vyhnat cizí posádku, kterou AI vidí u základny nebo ve své zóně
  var atk=fight.filter(function(u){var w=u.def.wpn;return w&&!u.def.air&&MULT[w]&&MULT[w].bld>=.5;});
  for(i=0;i<GARB.length;i++){b=BINFO[GARB[i]];if(b.gt===t||!aiSeen(b.x,b.z))continue;
    var near=Math.hypot(b.x-hq.x,b.z-hq.z)<700,zi=ZON.on?zonAt(b.x,b.z):-1,zon=zi>=0&&(ZONES[zi].own===t||ZONES[zi].n[t]>0);
    if(!near&&!zon)continue;var n=0;
    for(var k=0;k<atk.length&&n<6;k++){var u=atk[k],o=u.order;if(o&&o.type==='attack'&&o.target===b){n++;continue;}
      if((u.aiop&&!near)||Math.hypot(u.x-b.x,u.z-b.z)>700)continue;u.order={type:'attack',target:b,gev:1};u.target=b;u.goal=null;n++;}}
  // b) obsadit: zóny dominant, které AI drží nebo dobývá, a okolí velitelství při vpádu
  var inf=fight.filter(function(u){var o=u.order;return infOk(u.type)&&!u.hero&&u.type!=='engi'&&!u.aiop&&(!o||o.type==='amove'||o.type==='move');});
  if(inf.length<2)return;
  var goals=[];
  if(intr&&Math.hypot(intr.x-hq.x,intr.z-hq.z)<600)goals.push([hq.x,hq.z,260,-1]);
  if(ZON.on)for(i=0;i<ZONES.length;i++){var Z=ZONES[i];if(Z.own===t||Z.n[t]>0)goals.push([Z.x,Z.z,Z.rm+40,i]);}
  goals.forEach(function(G){
    if(inf.length<2)return;
    for(var j=0;j<GARB.length;j++){var q=BINFO[GARB[j]];if(q.gt===t&&Math.hypot(q.x-G[0],q.z-G[1])<G[2])return;}
    for(var j2=0;j2<fight.length;j2++){var o2=fight[j2].order;if(o2&&o2.type==='garr'){var q2=BINFO[o2.b];if(q2&&Math.hypot(q2.x-G[0],q2.z-G[1])<G[2])return;}}
    var bb=garBest(G[0],G[1],G[2],t,G[3]);if(!bb)return;
    var c=inf.filter(function(u){return Math.hypot(u.x-bb.x,u.z-bb.z)<600;}).sort(function(a,c2){return Math.hypot(a.x-bb.x,a.z-bb.z)-Math.hypot(c2.x-bb.x,c2.z-bb.z)||a.id-c2.id;});
    c=c.slice(0,Math.min(4,garFree(bb,t)));if(c.length<2)return;
    c.forEach(function(u){u.order={type:'garr',b:bb.bi};u.target=null;u.goal=null;u.path=null;inf.splice(inf.indexOf(u),1);});
  });
}
// ---------- mlha, zóny, mise ----------
function garVis(t,V,vk){   // fogSim / aiVision: výhled posádky z výšky okapu
  for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]];if(b.gt!==t)continue;var s=0;
    for(var k=0;k<b.gq.length;k++)s=Math.max(s,b.gq[k].def.sight||0);
    if(s>0)stampVis(V,b.x,b.z,s*b.gvk*b.gvt*vk);}
}
function garZon(){   // zonCount (37-zony): posádka se počítá do přítomnosti týmu v zóně
  for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]],zi=zonAt(b.x,b.z);if(zi>=0)ZONES[zi].n[b.gt]+=b.gq.length;}
}
function garMis(k,x,z,r){   // misCount (80-mise): členové posádky s klíčem mise
  for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]];for(var j=0;j<b.gq.length;j++){var m=b.gq[j];if(m.mk===k||m.mg===k)misC1(b.gt,b.x,b.z,m.hp,m.maxhp,x,z,r);}}
}
function garTm(t,gt){return t<0?(gt===1||gt===2):gt===t;}   // tým jako misIn (t<0 = týmy 1 a 2)
function garIn(t,x,z,r){   // misIn (80-mise): členové posádek v kruhu
  var n=0;for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]];if(garTm(t,b.gt)&&Math.hypot(b.x-x,b.z-z)<=r)n+=b.gq.length;}return n;
}
function garTy(t,ty){   // misObj kill/have s typem: členové posádek daného typu
  var n=0;for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]];if(!garTm(t,b.gt))continue;for(var k=0;k<b.gq.length;k++)if(b.gq[k].type===ty)n++;}return n;
}
// ---------- otisk, uložení ----------
function garHash(h){
  h=hsW(h,GARB.length);
  for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]],q=b.gq;h=hsW(h,GARB[i]);h=hsW(h,b.gt);h=hsW(h,b.gi|0);h=hsW(h,q.length);
    for(var k=0;k<q.length;k++){var m=q[k],tg=m.target;h=hsW(h,m.id);h=hsS(h,m.type);h=hsN(h,m.hp);h=hsN(h,m.cd);h=hsN(h,m.xp);h=hsW(h,tg?(typeof tg.id==='number'?tg.id:-2):-1);}}
  return h;
}
function garSave(){
  if(!GARB.length)return undefined;
  return GARB.map(function(bi){var b=BINFO[bi];return [bi,b.gt,b.gq.map(function(m){var q=[m.type,Math.round(m.hp),Math.round(m.maxhp),+(+m.xp||0).toFixed(2),m.vet|0,+(m.cd>0?m.cd:0).toFixed(3)];if(m.mk||m.mg)q.push(m.mk||'',m.mg||'');return q;})];});
}
function garRestore(a){   // loadGame po obnovení entit; starý save bez pole gar = bez posádek
  if(!GAR.on||!Array.isArray(a))return;
  a.slice(0,2000).forEach(function(g){
    if(!Array.isArray(g)||!Array.isArray(g[2])||!(g[1]===0||g[1]===1||g[1]===2))return;
    var b=garB(g[1],g[0],false);if(!b||b.gq)return;garPrep(b);if(b.gc<=0)return;
    g[2].slice(0,b.gc).forEach(function(q){
      if(!Array.isArray(q)||!infOk(q[0])||q[0]==='hero'||!isNum(q[1])||q[1]<=0||!isNum(q[2])||q[2]<=0)return;
      var u={id:nextId++,type:q[0],team:g[1],def:DEF[q[0]],hp:Math.min(q[1],q[2]),maxhp:q[2],xp:isNum(q[3])?q[3]:0,vet:Math.max(0,Math.min(3,q[4]|0)),mesh:null};
      if(MISSEL){u.mk=misKeyOk(q[6]);u.mg=misKeyOk(q[7]);}
      if(!b.gq){b.gq=[];b.gt=g[1];b.gi=0;garAdd(b.bi);}
      var m={gm:1,id:u.id,type:u.type,team:u.team,def:u.def,x:b.x,z:b.z,r:Math.max(2,Math.min(14,b.r)*.8),hp:u.hp,maxhp:u.maxhp,xp:u.xp,vet:u.vet,cd:isNum(q[5])&&q[5]>0?q[5]:0,
        alt:b.h,gy:b.base+1.2,gb:b.bi,dead:false,target:null,b:false,lsT:null,lsV:true,lsN:0,nlN:0,nlX:0,nlZ:0,banT:null,banU:0};
      if(u.mk)m.mk=u.mk;if(u.mg)m.mg=u.mg;b.gq.push(m);});
  });
  GAR.uik=-2;
}
// ---------- UI (po snímku / na vstup hráče; stav simulace mění jen přes issueCmd) ----------
function garInfSel(own){return GAR.on&&own.some(function(u){return !u.b&&infOk(u.type)&&!u.hero;});}
function garSelB(){var e=selection.length===1?selection[0]:null;return e&&e.osm&&!e.dead&&GAR.on?e:null;}
function garTry(b,units){   // pravý klik / klepnutí na budovu s vybranou pěchotou: obsadit (cizí posádka = útok, řeší command)
  if(!GAR.on||!b||!b.osm||b.dead)return false;
  if(!units.some(function(u){return infOk(u.type)&&!u.hero;}))return false;
  garPrep(b);if(b.gc<=0||(b.gt>=0&&b.gt!==ME))return false;
  var fr=garFree(b,ME);
  if(fr<=0){msg(b.hp<b.maxhp*GAR_LOW?'Budova je příliš poškozená, obsadit nejde.':'Budova je plná ('+b.gc+' míst).',1600);auChime('deny');return true;}
  issueCmd({c:'gb',ids:idsOf(units),tb:b.bi});marker(b.x,b.z,0x7dff8a);auCmd();
  msg('Obsadit: '+b.def.name+' (volno '+fr+' z '+b.gc+')',1500);return true;
}
function garCmdUI(sx,sy,units){if(!GAR.on)return false;return garTry(pickBuilding(sx,sy),units);}
function garPick(sx,sy){   // režim „Obsadit budovu“: klik levým
  var us=selection.filter(function(u){return u.team===ME&&!u.dead&&!u.b;}),b=pickBuilding(sx,sy);
  if(b&&b.gt>=0&&b.gt!==ME){command(sx,sy,false);return;}
  if(!garTry(b,us)){msg(b?'Tuhle stavbu obsadit nejde (malá stavba nebo bez údajů RÚIAN).':'Klikni na budovu.',1800);auChime('deny');}
}
function garAct(id){
  if(id==='garr'){if(!GAR.on)return;setCmd(cmdMode==='garr'?null:'garr');if(cmdMode)msg('Obsazení: klikni na budovu, pěchota z ní bude střílet. Esc = zrušit.',2500);return;}
  if(id==='gexit'){var b=garSelB();if(!b||!b.gq||b.gt!==ME){msg('Budova nemá naši posádku',1200);return;}issueCmd({c:'gx',tb:b.bi});auCmd();msg('Posádka vyklízí budovu',1500);}
}
function garKey(c){if(c!=='KeyL')return false;var b=garSelB();if(!b||!b.gq||b.gt!==ME)return false;garAct('gexit');return true;}
function garRows(b){
  var R=[],q=b.gq,own=b.gt===ME,seen=own||!(b.gt>=0)||visNow(b.x,b.z);
  if(b.gc<=0)R.push(['Obsazení','nejde (malá stavba, garáž nebo bez údajů)']);
  else R.push(['Kapacita',b.gc+' vojáků ('+b.gfl+' podl. × '+Math.round(b.gpl)+' m²)']);
  if(q&&q.length){
    if(seen){var cnt={};q.forEach(function(m){cnt[m.def.name]=(cnt[m.def.name]||0)+1;});var hp=0,mh=0;q.forEach(function(m){hp+=m.hp;mh+=m.maxhp;});
      R.push(['Posádka',TNAME[b.gt]+' '+q.length+' / '+b.gc+': '+Object.keys(cnt).map(function(k){return cnt[k]+'× '+k;}).join(', ')+' · zdraví '+Math.round(100*hp/mh)+' %']);}
    else R.push(['Posádka',TNAME[b.gt]+' (počet neznámý)']);}
  else if(b.gc>0)R.push(['Posádka','prázdná – pravým tlačítkem s pěchotou obsadit']);
  if(b.gc>0){R.push(['Výška okapu',Math.round(b.h)+' m: dostřel +'+Math.round((b.grk-1)*100)+' %, výhled +'+Math.round((b.gvk*b.gvt-1)*100)+' %']);
    R.push(['Kryt',b.gmat+': posádka dostane '+Math.round(b.gk*100)+' % poškození']);
    if(b.ghosp)R.push(['Nemocnice','léčí posádku '+GAR_HEAL+' HP/s']);
    R.push(['Vyklizení','pod '+Math.round(GAR_LOW*100)+' % zdraví budovy posádka vyběhne, zřícení zabije polovinu']);}
  return R;
}
function garUI(){   // panel #w2gar ve výběru budovy (36-mapa2 #w2info); překresluje se jen při změně
  var w=$('w2gar');if(!w)return;var b=garSelB();
  if(!b){if(GAR.uik!==-1){GAR.uik=-1;w.hidden=true;}return;}
  garPrep(b);var q=b.gq,key=b.bi*131+(b.gt+2)*17+(q?q.length:0)*3+(q&&(b.gt===ME||visNow(b.x,b.z))?Math.round(q.reduce(function(s,m){return s+m.hp;},0)/5)*7919:0)+(b.hp<b.maxhp*GAR_LOW?1:0);
  if(key===GAR.uik)return;GAR.uik=key;
  w.hidden=false;
  var own=b.gt===ME,hp=b.hp/b.maxhp;
  w.innerHTML=inspHTML({ic:'house',name:'Obsazení budovy',type:b.def&&b.def.name?b.def.name:'budova s posádkou',bar:b.maxhp?{p:hp,cls:hp<GAR_LOW?'low':(hp<1?'mid':''),l:'zdraví budovy',r:Math.round(b.hp)+' / '+Math.round(b.maxhp)}:null,
    tag:b.gt>=0?{t:'Posádka: '+TNAME[b.gt],col:TCS[b.gt]}:null,rows:garRows(b),acts:q&&own?[{id:'garx',t:'Vyklidit (L)',cls:'danger'}]:[]});
  var gx=w.querySelector('#garx');if(gx)gx.addEventListener('click',function(){garAct('gexit');});
}
function garOverlay(W,Hh){   // ikona a počet nad budovou s posádkou
  if(!GARB.length)return;
  if(!GAR.f1)GAR.f1='700 12px '+HFONT;
  octx.save();octx.textAlign='center';octx.font=GAR.f1;octx.lineWidth=3;
  for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]];if(b.gt!==ME&&!visNow(b.x,b.z))continue;
    var s=toScreen(b.x,b.top+4,b.z);if(s.z>1||s.x<-40||s.x>W+40||s.y<-20||s.y>Hh+20)continue;
    var lab='🏠 '+b.gq.length+(b.gt===ME?' / '+b.gc:'');
    octx.strokeStyle='rgba(30,16,6,.85)';octx.fillStyle=TCS[b.gt];octx.strokeText(lab,s.x,s.y-12);octx.fillText(lab,s.x,s.y-12);}   // nad pruhem zdraví budovy (top+3)
  octx.restore();
}
function garMini(c,S){
  if(!GARB.length)return;var X=function(v){return(v+HALF)/(2*HALF)*S;};
  c.save();c.lineWidth=1.5;c.strokeStyle='#fff';
  for(var i=0;i<GARB.length;i++){var b=BINFO[GARB[i]];if(b.gt!==ME&&!visNow(b.x,b.z))continue;var x=X(b.x),y=X(b.z);
    c.fillStyle=TCS[b.gt];c.beginPath();c.moveTo(x,y-6);c.lineTo(x+5,y-1);c.lineTo(x+5,y+5);c.lineTo(x-5,y+5);c.lineTo(x-5,y-1);c.closePath();c.fill();c.stroke();}
  c.restore();
}
window.__gar={get on(){return GAR.on;},get B(){return GARB;},get V(){return VYS;},ms:function(){return {gar:GAR.ms,vys:VYS.ms};},
  prep:function(b){garPrep(b);return b;},free:function(b,t){return garFree(b,t);},vk:function(e){return vysVK(e);},rs:function(e){return vysRS(e);},k:function(u,t){return vysK(u,t);},
  exits:function(b){return garExits(b);}};
window.__ppLoaded.push('38-budovy-vyska');
