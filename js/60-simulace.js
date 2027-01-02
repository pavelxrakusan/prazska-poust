'use strict';
// Pražská poušť (beta) – jádro hry, část 60-simulace: stav, FX, mřížka entit, boj, pohyb, podpůrné jednotky, červ, AI, voda a palivo, zdroje.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ================= stav =================
var ents=[],fields=[],fx=[],selection=[],nextId=1;
var credits=[700,600],water=[150,150,150],fuel=[150,150,150],time=0,anim=0,paused=false,state='menu',speed=1;
var placing=null,mouse={x:0,y:0},drag=null,keys={},rot=null;
var nextWorm=240,aiT=0,aiWave=6,shake=0;
var cam={x:0,z:0,dist:420,yaw:0,pitch:.9,pt:.9,pa:true,top:false,sv:null};   // beta2: pa = automatický náklon podle zoomu, jinak ruční pitch/pt (viz 65-update-ovladani)
var BASEP=[[0,0],[0,0],[0,0]],enemyRally={x:0,z:0},ENR=[null,{x:0,z:0},{x:0,z:0}],NEN=1,AIT=1,AIWV=[0,6,6];
// „můj tým“: ME = tým, za který se díváme a hrajeme (jen pohled: HUD, výběr, mlha, hlášky, zvuk, kamera); HUMAN[t] = tým ovládá člověk (simulace: AI, viditelnost, bonusy obtížnosti).
// Simulace nesmí číst ME (v multiplayeru má každý klient jiné ME, ale stejný stav). Neukládá se (ve hře jednoho hráče ME=0).
var ME=0,HUMAN=[true,false,false],TNAME=['Modří','Červení','Žlutí'],TNAMEHQ=['Modré','Červené','Žluté'];
function dist(a,b){return Math.hypot(a.x-b.x,a.z-b.z);}
function popOf(team){var n=0;for(var i=0;i<ents.length;i++){var e=ents[i];if(!e.dead&&!e.b&&e.team===team){n++;if(e.cargo)n+=e.cargo.length;}}return n+garPop(team)+metPop(team);}   // + posádky budov (38-budovy-vyska)   // posádka transportéru se počítá

function markDyn(e,v){
  var r=e.r+1,i0=Math.floor((e.x-r+HALF)/CS),i1=Math.floor((e.x+r+HALF)/CS),j0=Math.floor((e.z-r+HALF)/CS),j1=Math.floor((e.z+r+HALF)/CS);
  for(var j=j0;j<=j1;j++)for(var i=i0;i<=i1;i++){
    if(i<0||j<0||i>=NC||j>=NC)continue;
    var x=i*CS-HALF+CS/2,z=j*CS-HALF+CS/2;if(Math.hypot(x-e.x,z-e.z)>r)continue;
    DYN[j*NC+i]=Math.max(0,DYN[j*NC+i]+v);
  }
}
function spawn(type,team,x,z,build){
  var d=DEF[type];
  var e={id:nextId++,type:type,team:team,def:d,x:x,z:z,hp:d.hp,maxhp:d.hp,r:d.r,b:!!d.b,order:null,target:null,cd:0,carry:0,queue:[],prog:build?0:1,field:null,returning:false,dead:false,rally:null,face:SRND()*6,wantFace:null,path:null,pi:0,pending:false,lsT:null,lsV:true,lsN:0,nlN:0,nlX:0,nlZ:0,banT:null,banU:0};
  var g=modelOf(type,team);g.position.set(x,H(x,z),z);g.rotation.y=e.face;scene.add(g);e.mesh=g;
  if(e.b){g.rotation.y=team?Math.PI:0;markDyn(e,1);}
  if(build)g.scale.y=.12;
  if(d.b&&FACT[team]==='pra'){e.maxhp=e.hp=Math.round(d.hp*1.15);}
  if(!d.b&&FACT[team]==='poust')e.fs=1.1;
  if(!d.b&&FACT[team]==='syn')e.maxhp=e.hp=Math.round(d.hp*1.1);
  if(type==='htank')g.scale.setScalar(1.22);
  if(type==='silo'){e.cdN=200;e.cdS=45;}
  if(type==='hero')heroBind(e);
  if(d.cap)e.cargo=[];   // transportér: posádka (záznamy, ne entity ve světě)
  ents.push(e);if(SGOK)SGNEW.push(e);return e;
}

// ---------- FX ----------
function addFx(o,dur,fn){scene.add(o);fx.push({o:o,t:0,dur:dur,fn:fn});}
var beamMat=[new THREE.LineBasicMaterial({color:0xa6dcff}),new THREE.LineBasicMaterial({color:0xffa07a}),new THREE.LineBasicMaterial({color:0xffffff})];
// stopy kulometů a děl: místo Line s vlastní geometrií na každý výstřel (draw call + nahrání bufferu) jeden LineSegments na tým s dynamickým bufferem (beamsFrame)
var BEAMQ=[],BEAML=[null,null,null];
// Vizuální počátek výstřelu tanku: ústí hlavně GLB modelu podle aktuálního natočení těla a věže ([x,y,z] ve světě), jinak null (procedurální model, jiný typ, budova).
// Čte jen mesh a model, nic nezapisuje: simulace (dráha, zásah, stateHash) se nemění, počátek se používá jen pro čáru výstřelu a záblesk (flash v 10-render).
// Armáda v3: model s uzly usti/usti2 (T.muzs) dává ústí přesně (střídá se podle ud.mzi, to posouvá flash v 10-render); bez věže (letoun) míří ústí podle trupu. Starý GLB tanku: odhad z vrcholů věže (T.muz).
function muzzleOf(u){
  var m=u.mesh,T=UGT[u.type];if(!m||!T||!m.userData.glb)return null;
  var ms=T.muzs,mz=ms?ms[(m.userData.mzi|0)%ms.length]:((T.muz&&(u.type==='tank'||u.type==='htank'))?T.muz:null);if(!mz)return null;
  var hd=m.userData.head;if(!hd&&!ms)return null;
  var pv=T.piv,dx=mz[0]-pv[0],dz=mz[2]-pv[2],hy=hd?hd.rotation.y:0,c=Math.cos(hy),s=Math.sin(hy),lx=pv[0]+c*dx+s*dz,lz=pv[2]-s*dx+c*dz,ly=mz[1],sc=m.scale.x,ry=m.rotation.y,cr=Math.cos(ry),sr=Math.sin(ry);
  return [u.x+sc*(cr*lx+sr*lz),eH(u)+sc*ly,u.z+sc*(-sr*lx+cr*lz),ry+hy];   // 4. prvek: azimut hlavně (směr osy z natočené věže)
}
function beam(a,b,y1,y2){
  if(a.team!==ME&&!visNow(a.x,a.z)&&!visNow(b.x,b.z))return;
  var mz=muzzleOf(a);
  BEAMQ.push({tm:a.team>=0&&a.team<3?a.team:2,t:0,p:[mz?mz[0]:a.x,mz?mz[1]:eH(a)+y1,mz?mz[2]:a.z,b.x,eH(b)+y2,b.z]});
}
function beamsAge(dt){for(var i=BEAMQ.length-1;i>=0;i--){if((BEAMQ[i].t+=dt)>=.12)BEAMQ.splice(i,1);}}
function beamsFrame(){
  var n=[0,0,0],i,q,L;
  for(i=0;i<BEAMQ.length;i++)n[BEAMQ[i].tm]++;
  for(var t=0;t<3;t++){
    L=BEAML[t];
    if(n[t]&&(!L||L.userData.cap<n[t])){var cap=Math.max(64,n[t]*2);if(L){scene.remove(L);L.geometry.dispose();}
      var g=new THREE.BufferGeometry(),at=new THREE.BufferAttribute(new Float32Array(cap*6),3);at.setUsage(THREE.DynamicDrawUsage);g.setAttribute('position',at);
      L=BEAML[t]=new THREE.LineSegments(g,beamMat[t]);L.frustumCulled=false;L.userData.cap=cap;scene.add(L);}
    if(L){L.visible=n[t]>0;L.userData.n=0;}
  }
  for(i=0;i<BEAMQ.length;i++){q=BEAMQ[i];L=BEAML[q.tm];L.geometry.attributes.position.array.set(q.p,L.userData.n*6);L.userData.n++;}
  for(t=0;t<3;t++){L=BEAML[t];if(L&&n[t]){var pa=L.geometry.attributes.position;pa.clearUpdateRanges();pa.addUpdateRange(0,n[t]*6);pa.needsUpdate=true;L.geometry.setDrawRange(0,n[t]*2);}}
}
// sdílené materiály efektů: materiál se po efektu vrací do zásobníku (FXPOOL), ne dispose(). Uvolnění posledního materiálu by zahodilo i shader program
// a další výbuch by ho kompiloval znovu (záseky v boji). Zásobník drží materiály (a tím programy) naživu, počet programů se v boji nemění.
var FXPOOL={};
function fxMat(key,make){var p=FXPOOL[key]||(FXPOOL[key]=[]),m=p.length?p.pop():make();m.userData.pool=key;return m;}
function fxEnd(o){
  scene.remove(o);if(o.geometry&&!o.geometry.userData.shared)o.geometry.dispose();
  var mt=o.material;if(!mt)return;
  if(mt.userData&&mt.userData.pool)FXPOOL[mt.userData.pool].push(mt);
  else if(mt.dispose&&beamMat.indexOf(mt)<0)mt.dispose();
}
function updateFx(dt){
  FIR.update(dt);SMK.update(dt);debrisUpdate(dt);fxQUpdate(dt);litesUpdate(dt);beamsAge(dt);
  for(var i=fx.length-1;i>=0;i--){
    var f=fx[i];f.t+=dt;var p=f.t/f.dur;
    if(p>=1){fxEnd(f.o);fx.splice(i,1);}
    else if(f.fn)f.fn(f.o,p);
  }
}
var banT=0,RADL=[];
// Hlášky: #banner drží poslední text (testy a čtečky) a je vizuálně skrytý; viditelné jsou zprávy v rádiu #radio (jen vizuál, mimo simulaci).
// Dlouhá hláška (pauza, ms >= 60 s) zůstane jako stavový pruh uprostřed (#banner.st).
function msg(t,ms){var b=$('banner');b.textContent=t;ms=ms||3500;b.className=ms>=60000?'on st':'on';clearTimeout(banT);banT=setTimeout(function(){b.className='';},ms);if(ms<60000)radioPush(t,ms);}
function radioPush(t,ms){
  var box=$('radio');if(!box)return;t=String(t);
  var kind='rad',who='Hlášení',m=/^([^:„“]{2,28}): „([\s\S]*)“$/.exec(t);
  if(t.indexOf('📻')===0){kind='rad';who='Velitelství';t=t.replace(/^📻\s*/,'');}
  else if(t.charAt(0)==='⚠'||t.charAt(0)==='⚔'||t.indexOf('🌊')===0){kind='alarm';who='Varování';t=t.replace(/^(⚠|⚔|🌊)\s*/,'');}
  else if(m){kind='rad';who=m[1];t=m[2];}
  else if(/^(Útok|Přesun|Zničit most|Nálet|Přelet):/.test(t)){kind='cmd';who='Povel';}
  for(var i=0;i<RADL.length;i++){var o=RADL[i];if(o.txt===t&&o.who===who){clearTimeout(o.tm);o.tm=setTimeout(function(q){return function(){radioDrop(q);};}(o),ms);return;}}
  var el=document.createElement('div');el.className='rm '+kind;
  var ic=document.createElement('span');ic.className='ri';ic.innerHTML=ico(kind==='alarm'?'warn':(kind==='cmd'?'flag':'radio'));
  var w=document.createElement('b');w.textContent=who;var x=document.createElement('span');x.className='rt';x.textContent=t;
  el.appendChild(ic);var bx=document.createElement('div');bx.className='rb';bx.appendChild(w);bx.appendChild(x);el.appendChild(bx);
  box.appendChild(el);var o2={el:el,txt:t,who:who,tm:0};o2.tm=setTimeout(function(){radioDrop(o2);},ms);RADL.push(o2);
  while(RADL.length>4)radioDrop(RADL[0]);
}
function radioDrop(o){var i=RADL.indexOf(o);if(i<0)return;RADL.splice(i,1);clearTimeout(o.tm);var el=o.el;el.classList.add('out');setTimeout(function(){if(el.parentNode)el.parentNode.removeChild(el);},260);}
function radioClear(){while(RADL.length)radioDrop(RADL[0]);}

// ---------- prostorová mřížka entit (simulace) ----------
// Buňky SGC m, přestavěná jednou za tick (sgBuild na začátku update) v pevném pořadí podle ents: v buňce jsou entity v pořadí ents.
// Entity vzniklé po přestavbě jsou v SGNEW (pořadí vzniku), mrtvé se přeskakují. Pozice v mřížce jsou ze začátku ticku,
// dotazy proto berou okolní buňky s rezervou (jednotka se za tick posune o < 1 m). Žádný čas ani náhoda: deterministické.
var SGC=64,SGN=0,SGH=null,SGP=null,SGL=new Int32Array(1024),SGCELL=new Int32Array(1024),SGE=[],SGNEW=[],SGOK=false,SGI0=0,SGI1=-1,SGJ0=0,SGJ1=-1;
function sgReset(){SGOK=false;SGE.length=0;SGNEW.length=0;}
function sgBuild(){
  var n=Math.ceil(2*HALF/SGC)+1,i,c,e,m;
  if(n!==SGN||!SGH){SGN=n;SGH=new Int32Array(n*n+1);SGP=new Int32Array(n*n);}
  SGH.fill(0);SGE.length=0;SGNEW.length=0;
  for(i=0;i<ents.length;i++){e=ents[i];if(!e.dead)SGE.push(e);}
  m=SGE.length;if(SGL.length<m){SGL=new Int32Array(m*2);SGCELL=new Int32Array(m*2);}
  for(i=0;i<m;i++){e=SGE[i];c=sgCellOf(e.x,e.z);SGCELL[i]=c;SGH[c+1]++;}
  for(c=1;c<=n*n;c++)SGH[c]+=SGH[c-1];
  SGP.set(SGH.subarray(0,n*n));
  for(i=0;i<m;i++)SGL[SGP[SGCELL[i]]++]=i;
  SGOK=true;
}
function sgCellOf(x,z){var i=Math.floor((x+HALF)/SGC),j=Math.floor((z+HALF)/SGC);if(!(i>=0))i=0;else if(i>=SGN)i=SGN-1;if(!(j>=0))j=0;else if(j>=SGN)j=SGN-1;return j*SGN+i;}
// rozsah buněk pro dotaz kolem (x,z) s poloměrem r (+ rezerva na posun během ticku) → SGI0..SGI1, SGJ0..SGJ1
function sgRange(x,z,r){if(!SGOK)sgBuild();r+=4;
  var i0=Math.floor((x-r+HALF)/SGC),i1=Math.floor((x+r+HALF)/SGC),j0=Math.floor((z-r+HALF)/SGC),j1=Math.floor((z+r+HALF)/SGC);
  SGI0=i0<0?0:(i0>=SGN?SGN-1:i0);SGI1=i1<0?0:(i1>=SGN?SGN-1:i1);SGJ0=j0<0?0:(j0>=SGN?SGN-1:j0);SGJ1=j1<0?0:(j1>=SGN?SGN-1:j1);}

// ---------- boj ----------
var FE_B=null,FE_D=1e9,FE_B2=null,FE_D2=1e9,FE_N=0,FE_NMAX=8,SG_RMAX=24;   // SG_RMAX: rezerva na poloměr cíle (největší budova r=19)
function feCand(u,e,range){
  if(e.dead||e.team===u.team||e.team===NEUT||(e===u.banT&&tickNo<u.banU))return;   // neutrální jednotky (nábor v misích) nikdo nebere za cíl
  var d=dist(u,e)-e.r;
  if(d>range||!(d<FE_D))return;
  if(u.def.minr&&d<u.def.minr)return;
  if(HUMAN[u.team]&&!visT(u.team,e.x,e.z))return;   // lidský tým vidí jen ve své mlze (AI podvádí jako dřív)
  if(!canHit(u,e))return;
  if(FE_N<FE_NMAX){FE_N++;if(fireLosRaw(u,e)){FE_D=d;FE_B=e;return;}}   // cíl s přímou palbou má přednost; omezený počet LOS testů na hledání
  if(d<FE_D2){FE_D2=d;FE_B2=e;}   // bez LOS (nebo nad limit testů): záložní cíl, mobilní jednotka k němu dojde
}
function findEnemy(u,range){
  FE_B=null;FE_D=1e9;FE_B2=null;FE_D2=1e9;FE_N=0;FE_NMAX=(u.b||u.gm)?16:8;
  sgRange(u.x,u.z,range+SG_RMAX);
  for(var gj=SGJ0;gj<=SGJ1;gj++)for(var gi=SGI0;gi<=SGI1;gi++){var gc=gj*SGN+gi;for(var gq=SGH[gc];gq<SGH[gc+1];gq++)feCand(u,SGE[SGL[gq]],range);}
  for(var k=0;k<SGNEW.length;k++)feCand(u,SGNEW[k],range);
  if(GARB.length)garFE(u,range);   // posádky budov (38-budovy-vyska)
  var b=FE_B||((u.b||u.gm)?null:FE_B2);FE_B=FE_B2=null;return b;   // věže a posádky bez LOS cíl nevezmou
}
// Přímá viditelnost pro střelbu: DDA po buňkách NAV (CS) od střelce k cíli; blokuje buňka neporušené budovy (NAVF bit 2, po zřícení se maže v destroyOSM).
// Výjimky: letící střelec/cíl, nepřímá palba (arty), most. Buňky budovy, ve které střelec stojí (posádka, střecha), a budovy cíle (úvodní a závěrečná řada) se ignorují.
function inOwn(p,i,j){   // buňka patří polygonu budovy: střed uvnitř nebo do 1,2 buňky od obrysu (rastr a obrys RÚIAN se rozcházejí)
  if(!p)return false;var x=(i+.5)*CS-HALF,z=(j+.5)*CS-HALF;if(pip(x,z,p))return true;
  var m=1e18,L=CS*1.2;L*=L;
  for(var k=0,q=p.length-1;k<p.length;q=k++){var a=p[q],b=p[k],dx=b[0]-a[0],dz=b[1]-a[1],l2=dx*dx+dz*dz,t=l2>0?((x-a[0])*dx+(z-a[1])*dz)/l2:0;t=t<0?0:(t>1?1:t);
    var ex=a[0]+dx*t-x,ez=a[1]+dz*t-z,d2=ex*ex+ez*ez;if(d2<m)m=d2;}
  return m<=L;
}
function fireLosRaw(u,t){
  var ud=u.def,td=t.def;
  if(ud.air||(td&&td.air)||ud.wpn==='arty'||t.brg||!NAVF)return true;
  var fx=(u.x+HALF)/CS,fz=(u.z+HALF)/CS,tx=(t.x+HALF)/CS,tz=(t.z+HALF)/CS,i=Math.floor(fx),j=Math.floor(fz),ie=Math.floor(tx),je=Math.floor(tz);
  var dx=tx-fx,dz=tz-fz,si=dx>0?1:-1,sj=dz>0?1:-1,tDx=dx!==0?Math.abs(1/dx):1e9,tDz=dz!==0?Math.abs(1/dz):1e9;
  var tMx=dx>0?(i+1-fx)*tDx:(dx<0?(fx-i)*tDx:1e9),tMz=dz>0?(j+1-fz)*tDz:(dz<0?(fz-j)*tDz:1e9);
  var ob=u.gm?BINFO[u.gb]:null,tb=t.gm?BINFO[t.gb]:(t.osm?t:null),op=ob&&ob.p,tp=tb&&tb.p;   // budovy střelce (posádka) a cíle: jejich buňky neblokují (dvůr, střed mimo zeď)
  var lead=true,pend=0,n=Math.abs(ie-i)+Math.abs(je-j)+1;
  for(;n>0;n--){
    var bl=i>=0&&j>=0&&i<NC&&j<NC&&(NAVF[j*NC+i]&2)!==0;
    if(bl&&(op||tp)&&(inOwn(op,i,j)||inOwn(tp,i,j)))bl=false;
    if(bl){if(!lead)pend++;}else{lead=false;if(pend>0)return false;}   // budova mezi dvěma volnými buňkami = zeď v cestě; závěrečná řada (budova cíle) se toleruje
    if(i===ie&&j===je)break;
    if(tMx<tMz){tMx+=tDx;i+=si;}else{tMz+=tDz;j+=sj;}
  }
  return true;
}
function fireLos(u,t){   // s mezipamětí na jednotce: přepočet při změně cíle a každé 4 ticky (deterministické, tickNo)
  if(u.lsT===t&&tickNo<u.lsN)return u.lsV;
  var v=fireLosRaw(u,t);u.lsT=t;u.lsV=v;u.lsN=tickNo+4;return v;
}
function damage(e,amt,src){
  if(!(amt>0))return;
  if(e.brg){brgDmg(e,amt,src);return;}   // most (39-mosty): jen výbušné zbraně
  if(e.gm){garDmg(e,amt,src);return;}   // člen posádky budovy (38-budovy-vyska): kryt
  if(e.osm){ZDMGT=src&&src.team>=0?src.team:-1;try{osmDamage(e,amt);}finally{ZDMGT=-1;}return;}   // ZDMGT: kdo ničí budovu (prestiž dominant, 37-zony)
  if(e.team===NEUT)return;   // neutrální jednotky k náboru jsou nezranitelné (mise musí jít dohrát)
  if(e.zdr)amt*=e.zdr;   // zóna dominanty (37-zony): pevnost, most
  if(e.dead)return;
  if(!isFinite(e.hp))e.hp=isFinite(e.maxhp)?e.maxhp:e.def.hp;if(!isFinite(e.maxhp))e.maxhp=e.def.hp;
  if(e.team>=0&&!e.b){var HM=HMOD[e.team];
    if(HM&&HM.holdDR<1&&(e.hold||e.hero)&&heroNear(e,80))amt*=HM.holdDR;
    if(e.hero&&HM){if(HM.dodge&&SRND()<HM.dodge)return;amt*=HM.dr;
      if(e.shield>0){var ab=Math.min(e.shield,amt);e.shield-=ab;amt-=ab;e.lastHit=time;if(!(amt>0))return;}}}
  if(src&&src.hero&&!src.dead&&HMOD[src.team]&&HMOD[src.team].leech)src.hp=Math.min(src.maxhp,src.hp+amt*HMOD[src.team].leech);
  e.hp-=amt;if(e.hero)e.lastHit=time;if(e.b&&src&&src.team!==undefined&&src.team!==e.team&&!src.osm){e.aiHit=src;e.aiHitT=time;}   // AI ví, kdo jí střílí do budov (i z mlhy)
  if(e.team===ME&&src&&src.team>=0&&src.team!==ME)auAlert(e);
  if(e.hp<=0&&e.hero&&HMOD[e.team]&&HMOD[e.team].cheat&&time>=(e.cheatT||0)){e.hp=e.maxhp*.3;e.cheatT=time+120;boom(e.x,e.z,1.5,4,0xffd65a);if(e.team===ME)msg('★ '+hkit(ME).name+' odmítl padnout!',2000);return;}
  if(src&&!e.b&&e.def.wpn&&!e.order&&!e.target&&src.team!==e.team&&!src.dead&&!src.osm&&canHit(e,src))e.target=src;
  if(e.hp<=0){gainXP(src,e);kill(e);}
}
var RSTAT=[0,0,0,0];
function kill(e){
  if(e.dead)return;
  e.dead=true;
  if(!e.gm&&!e.osm){var sk=e.team===ME?0:1;if(e.b)RSTAT[2+sk]++;else RSTAT[sk]++;}   // statistika obrazovky výsledku (mimo simulaci a stateHash): [naše ztráty, zničení nepřátelé, naše stavby, zničené stavby]
  if(e.mesh.userData.anim&&!e.b&&(e.team===ME||visNow(e.x,e.z)))corpseAdd(e);else{scene.remove(e.mesh);ugFree(e.mesh);}   // glTF pěchota zůstane ležet (Death), ostatní zmizí hned
  if(e.b)markDyn(e,-1);
  if(e.cargo&&e.cargo.length)apcUnload(e,.4);   // zničený transportér: posádka vyskáče raněná
  var i=selection.indexOf(e);if(i>=0){selection.splice(i,1);refreshPanel();}
  if(e.b){for(var k=0;k<7;k++)boom(e.x+(Math.random()-.5)*e.r*1.4,e.z+(Math.random()-.5)*e.r*1.4,3+Math.random()*8,e.r*.6,0xff7a2a,1);}
  else boom(e.x,e.z,1.5,e.def.veh?7:2.5,0xffa040);
  if(!e.b&&(e.team===ME||visNow(e.x,e.z)))makeWreck(e);
  if(e.hero)heroDied(e);
  if(e.type==='hq')hqDown(e.team);
}
var shots=[],shotGeo=new THREE.SphereGeometry(1,8,6);shotGeo.userData.shared=true;
var SHOTM={arty:new THREE.MeshBasicMaterial({color:0xffd27a}),std:new THREE.MeshBasicMaterial({color:0xfff0c0})};   // sdílené materiály střel (žádné dispose po dopadu)
function launch(u,t,kind,delay,jit){
  var y0=u.def.air?(u.alt||0)+1:(u.b?6:(u.type==='arty'?4:1.6));
  var sx=u.x,sz=u.z,sy=H(sx,sz)+y0;
  var tx=t.x+(jit?(SRND()-.5)*jit:0),tz=t.z+(jit?(SRND()-.5)*jit:0),d=Math.hypot(tx-sx,tz-sz);
  var m=new THREE.Object3D();m.scale.setScalar(kind==='arty'?1:.55);m.visible=false;m.userData.arty=kind==='arty';   // jen poloha a viditelnost: střely kreslí uiFrame instancovaně (SHOTIM)
  shots.push({kind:kind,src:u,team:u.team,t:t,sx:sx,sy:sy,sz:sz,tx:tx,tz:tz,T:kind==='arty'?d/140+1.2:(kind==='aa'?d/230+.05:d/120+.1),arc:kind==='arty'?d*.3:Math.min(10,d*.05),p:-(delay||0),m:m,dmg:dmgOf(u),splash:u.def.splash||0,puff:0});
}
function updateShots(dt){
  for(var i=shots.length-1;i>=0;i--){
    var s=shots[i];s.p+=dt/s.T;
    if(s.p<0)continue;
    if(s.kind!=='arty'&&!s.t.dead){s.tx=s.t.x;s.tz=s.t.z;}
    var p=Math.min(1,s.p),x=s.sx+(s.tx-s.sx)*p,z=s.sz+(s.tz-s.sz)*p,ty=H(s.tx,s.tz)+(s.splash?0:(s.t.air?(s.t.alt||0)+1.5:(s.t.b?4:1.2))),y=s.sy+(ty-s.sy)*p+s.arc*4*p*(1-p);
    s.m.position.set(x,y,z);s.m.visible=s.team===ME||visNow(x,z);
    s.puff-=dt;if(s.puff<=0&&s.m.visible){s.puff=.05;puff(x,y,z);}
    if(s.p>=1){
      scene.remove(s.m);shots.splice(i,1);
      var vis=s.team===ME||visNow(s.tx,s.tz);
      if(s.splash){if(vis)boom(s.tx,s.tz,2,s.splash*.6,0xffa040);
        for(var k=0;k<ents.length;k++){var e=ents[k];if(e.dead||e.team===s.team||e.def.air)continue;var dd=Math.hypot(e.x-s.tx,e.z-s.tz)-e.r;if(dd<s.splash)damage(e,s.dmg*MULT.arty[armOf(e)]*(1-Math.max(0,dd)/s.splash*.6),s.src);}
        ZDMGT=s.team;try{areaDamage(s.tx,s.tz,s.splash,s.dmg*MULT.arty.bld);}finally{ZDMGT=-1;}
      }else{if(vis)boom(s.tx,s.tz,1.5,3,0xffb060);if(!s.t.dead&&Math.hypot(s.t.x-s.tx,s.t.z-s.tz)<s.t.r+5)damage(s.t,s.dmg*MULT[s.kind][armOf(s.t)],s.src);}
    }
  }
}
function fire(u,t){
  u.shootT=time;flash(u,t);auShot(u,u.def.wpn);
  var w=u.def.wpn,y=u.b?(u.type==='mg'?4.4:6):(u.def.veh?2.7:1.3);
  if(w==='rocket'||w==='aa'){launch(u,t,w);return;}
  if(w==='hrocket'){launch(u,t,w);launch(u,t,w,.12);return;}
  if(w==='arty'){for(var k=0;k<(u.def.salvo||1);k++)launch(u,t,'arty',k*.06,18);return;}
  damage(t,dmgOf(u)*MULT[w][armOf(t)],u);
  beam(u,t,y,t.b?4:1.2);
  if(w==='cannon'&&(u.team===ME||visNow(t.x,t.z)))boom(t.x+(Math.random()-.5)*2,t.z+(Math.random()-.5)*2,1.2,3.5,0xffe08a);
}

// ---------- pohyb ----------
// Žádost o cestu: jednotka si drží starou cestu (followPath ji nebo přímý směr k cíli použije, dokud nepřijde nová).
// Dvě fronty: povely hráčů (PATHPRI>0 během execCmd) mají přednost před automatickými přepočty (pronásledování, sběrači, zaseknutí).
// Zařazení hlídá razítko u.pq (místo pathQ.indexOf): položka fronty platí, jen když se razítko shoduje.
var pathQ=[],pathQs=[],pathQP=[],pathQPs=[],pathQH=0,pathQPH=0,pathQSeq=0,PATHPRI=0;
function requestPath(u,x,z){if(u.def.air){u.path=[[x,z]];u.pi=0;u.pending=false;u.goal={x:x,z:z};u.pathT=time;return;}
  u.pending=true;u.goal={x:x,z:z};u.pathT=time;u.lwT=0;var pri=PATHPRI>0;
  if(!u.pq||(pri&&!u.pqP)){u.pq=++pathQSeq;u.pqP=pri;if(pri){pathQP.push(u);pathQPs.push(u.pq);}else{pathQ.push(u);pathQs.push(u.pq);}}}
function pathQReset(){pathQ.length=pathQs.length=pathQP.length=pathQPs.length=0;pathQH=pathQPH=0;pathQSeq=0;PSRCH=null;ASTAR_NEG.clear();}
var PATH_NODES_PER_TICK=15000;   // deterministický rozpočet: součet expandovaných uzlů A* na tick (~5 ms), platí i uvnitř jedné cesty (dlouhé hledání pokračuje v dalším ticku)
var pathNodes=0;
var PSRCH=null;   // rozpracované hledání cesty {u, gx, gz, pri, ph (vozidlo: 0 = vozidlová mřížka, 1 = úzká), sx, sz, st}
function processPaths(){
  var used=0;pathNodes=0;navRegTick();   // souvislé oblasti po změně navigace (40-budovy-prostredi)
  for(;;){
    var P=PSRCH;
    if(P){
      var u=P.u;
      if(u.dead||!u.pending||!u.goal||u.goal.x!==P.gx||u.goal.z!==P.gz){if(!u.dead&&u.pending&&!u.goal&&!u.pq)u.pending=false;PSRCH=null;continue;}   // zrušeno (stop/hold/útok: goal=null → pending zrušit, jinak by jednotka čekala navždy) nebo nový cíl (jednotka je znovu ve frontě)
      if(!P.pri&&pathQPH<pathQP.length){   // povel hráče má přednost: automatický přepočet se odloží (začne znovu později)
        if(!u.pq){u.pq=++pathQSeq;u.pqP=false;pathQ.push(u);pathQs.push(u.pq);}PSRCH=null;continue;}
      if(!P.st.done){
        if(used>=PATH_NODES_PER_TICK)break;
        used+=asStep(P.st,PATH_NODES_PER_TICK-used);
        if(!P.st.done)break;   // rozpočet ticku vyčerpán, pokračuje se příště
      }
      var out=P.st.out;
      if(P.ph===0&&u.def.veh&&!(out&&out.found)){P.ph=1;P.st=asBegin(P.sx,P.sz,P.gx,P.gz,walkC,false,0);used+=200;continue;}   // vozidlo: zkusit úzkou mřížku
      if(out&&P.ph===1)out.narrow=true;
      u.pending=false;u.path=out||[];u.pi=0;pathSkip(u);PSRCH=null;
      continue;
    }
    if(used>=PATH_NODES_PER_TICK)break;
    var us;if(pathQPH<pathQP.length){u=pathQP[pathQPH];us=pathQPs[pathQPH++];}else if(pathQH<pathQ.length){u=pathQ[pathQH];us=pathQs[pathQH++];}else break;
    if(u.pq!==us)continue;var pri=u.pqP;u.pq=0;u.pqP=false;
    if(u.dead||!u.pending)continue;if(!u.goal){u.pending=false;continue;}
    // sdílení cesty s blízkou jednotkou se stejným cílem (stejná skupina povelu = stejné pathT): jedna cesta, cíl posunutý na vlastní místo ve formaci
    var shared=null;
    sgRange(u.x,u.z,60);
    for(var gj=SGJ0;gj<=SGJ1&&!shared;gj++)for(var gi=SGI0;gi<=SGI1&&!shared;gi++){var gc=gj*SGN+gi;for(var gq=SGH[gc];gq<SGH[gc+1];gq++){var o=SGE[SGL[gq]];if(pathShare(u,o)){shared=o;break;}}}
    for(var gn=0;gn<SGNEW.length&&!shared;gn++)if(pathShare(u,SGNEW[gn]))shared=SGNEW[gn];
    if(shared&&shared.pi<shared.path.length&&los(u.x,u.z,shared.path[shared.pi][0],shared.path[shared.pi][1],u.def.veh)){
      var p=shared.path.slice(shared.pi);p.narrow=shared.path.narrow;p.found=shared.path.found;if(p.length)p[p.length-1]=[u.goal.x,u.goal.z];
      u.pending=false;u.path=p;u.pi=0;used+=20;continue;}
    PSRCH={u:u,gx:u.goal.x,gz:u.goal.z,pri:pri,ph:0,sx:u.x,sz:u.z,st:asBegin(u.x,u.z,u.goal.x,u.goal.z,u.def.veh?walkV:walkC,!!u.def.veh,0)};used+=200;
  }
  if(pathQH>=pathQ.length){pathQ.length=pathQs.length=0;pathQH=0;}else if(pathQH>256){pathQ.splice(0,pathQH);pathQs.splice(0,pathQH);pathQH=0;}
  if(pathQPH>=pathQP.length){pathQP.length=pathQPs.length=0;pathQPH=0;}else if(pathQPH>256){pathQP.splice(0,pathQPH);pathQPs.splice(0,pathQPH);pathQPH=0;}
}
// po dlouhém hledání se jednotka mezitím posunula (jela přímo k cíli): pokračovat od nejbližšího bodu cesty (okno prvních 40 bodů)
// a z něj ještě přeskočit až 3 další body, na které je přímá viditelnost (jednotka necouvá na začátek cesty)
function pathSkip(u){var p=u.path;if(!p||p.length<2)return;var n=Math.min(p.length,40),kb=0,bd=1e18;
  for(var k=0;k<n;k++){var dx=p[k][0]-u.x,dz=p[k][1]-u.z,dd=dx*dx+dz*dz;if(dd<bd){bd=dd;kb=k;}}
  for(var k2=Math.min(p.length-1,kb+3);k2>kb;k2--){if(los(u.x,u.z,p[k2][0],p[k2][1],u.def.veh)){u.pi=k2;return;}}
  u.pi=kb;}
function pathShare(u,o){return o!==u&&!o.dead&&!o.b&&o.path&&!o.pending&&o.team===u.team&&!o.def.veh===!u.def.veh&&o.goal&&o.pathT===u.pathT&&dist(o,u)<60&&Math.hypot(o.goal.x-u.goal.x,o.goal.z-u.goal.z)<60;}
function speedAt(u){
  if(u.def.air)return u.def.speed*(rsDry(u.team,'f')?.6:1);
  if(u.zsp)return speedAt0(u)*u.zsp;   // most dominanty (37-zony)
  return speedAt0(u);
}
function speedAt0(u){
  var dk=RULES.res2?(u.def.veh?(rsDry(u.team,'f')?.6:1):(rsDry(u.team,'w')?.8:1)):1;   // nedostatek benzínu (vozidla) / vody (pěchota)
  var c=navCell(u.x,u.z);if(c<0)return u.def.speed*(u.fs||1)*dk;var f=NAVF[c],s=u.def.speed*(u.fs||1)*dk;
  if(u.def.veh){if(f&4)s*=1.25;else if(f&8)s*=.55;}
  else if(f&8)s*=.85;
  s*=1-.12*WX.r;if(FLOODY>-900&&H(u.x,u.z)<FLOODY)s*=.55;
  if(u.buffT>time)s*=u.buffK||1;if(u.slowT>time)s*=.5;if(u.spdK)s*=u.spdK;if(u.fldS)s*=u.fldS;if(u.fldW>0)s=0;   // povodeň (43-povoden)
  return s;
}
var ST_AX=0,ST_AZ=0;
function stepAvoid(u,o,ux,uz){
  if(o===u||o.dead||o.b||!o.def.air!==!u.def.air)return;var ox=o.x-u.x,oz=o.z-u.z;if(Math.abs(ox)>12||Math.abs(oz)>12)return;
  var fwd=ox*ux+oz*uz;if(fwd<=0||fwd>u.r+o.r+4)return;var lat=ox*-uz+oz*ux,need=u.r+o.r+.6;if(Math.abs(lat)>need)return;
  var idle=!o.path||o.pending||o.team!==u.team;if(!idle&&o.def.speed>=u.def.speed*.8)return;var sd=lat>0?-1:1;var w=(need-Math.abs(lat))/need;ST_AX+=-uz*sd*w;ST_AZ+=ux*sd*w;
}
function stepTo(u,tx,tz,dt,stop){
  var dx=tx-u.x,dz=tz-u.z,d=Math.hypot(dx,dz);
  if(d<=stop)return true;
  var s=Math.min(speedAt(u)*dt,d-stop),ux=dx/d,uz=dz/d;
  // vyhýbání stojícím jednotkám před sebou
  var ax=0,az=0;
  ST_AX=0;ST_AZ=0;sgRange(u.x,u.z,12);
  for(var gj=SGJ0;gj<=SGJ1;gj++)for(var gi=SGI0;gi<=SGI1;gi++){var gc=gj*SGN+gi;for(var gq=SGH[gc];gq<SGH[gc+1];gq++)stepAvoid(u,SGE[SGL[gq]],ux,uz);}
  for(var gn=0;gn<SGNEW.length;gn++)stepAvoid(u,SGNEW[gn],ux,uz);
  ax=ST_AX;az=ST_AZ;
  if(ax||az){var vx=ux+ax*.9,vz=uz+az*.9,vl=Math.hypot(vx,vz)||1;ux=vx/vl;uz=vz/vl;}
  var nx=u.x+ux*s,nz=u.z+uz*s;
  if(!u.def.veh&&!u.def.air&&Math.random()<.015)auStep(u.x,u.z);   // občas kroky pěchoty (jen zvuk, Math.random mimo simulaci)
  if(freeFor(u,nx,nz)){u.x=nx;u.z=nz;}
  else if(freeFor(u,nx,u.z)){u.x=nx;}
  else if(freeFor(u,u.x,nz)){u.z=nz;}
  u.wantFace=Math.atan2(dx,dz);
  return false;
}
// vrací true po dojezdu
function followPath(u,dt,stop){
  if(u.pending){   // nová cesta se teprve počítá: jet dál po staré (vede-li k novému cíli), jinak přímo k cíli
    var g=u.goal;if(!g)return false;var op=u.path;
    if(op&&u.pi<op.length){var le=op[op.length-1];if(Math.abs(le[0]-g.x)+Math.abs(le[1]-g.z)<40){var w0=op[u.pi],l0=u.pi===op.length-1;if(stepTo(u,w0[0],w0[1],dt,l0?stop:Math.max(2.5,u.r*1.2)))u.pi++;return false;}}
    stepTo(u,g.x,g.z,dt,stop);return false;
  }
  if(!u.path)return true;
  if(u.pi>=u.path.length)return true;
  var w=u.path[u.pi],last=u.pi===u.path.length-1;
  var arrive=last?stop:Math.max(2.5,u.r*1.2);
  if(!last){var d0=Math.hypot(u.x-w[0],u.z-w[1]);if(d0<=arrive&&d0>.6){var nw=u.path[u.pi+1];if(!los(u.x,u.z,nw[0],nw[1],u.def.veh))arrive=.6;}}   // z místa, kde by bod uznal, není na další bod vidět (roh budovy): dojít až k němu
  var bx0=u.x,bz0=u.z;
  if(stepTo(u,w[0],w[1],dt,arrive)){u.pi++;u.lwT=0;return u.pi>=u.path.length;}
  // cíl obsazený vlastní stojící jednotkou (skupina v úzké ulici): kdo krouží kolem posledního bodu, po 4 s uzná příjezd (po 12 s vždy), jinak objíždí donekonečna a za zaseknutí se to nepočítá
  if(last&&!u.def.air){var dg=Math.hypot(u.x-w[0],u.z-w[1]);
    if(dg<20){u.lwT=(u.lwT||0)+dt;
      if(u.lwT>12||(u.lwT>4&&occAt(u,w[0],w[1]))){u.lwT=0;u.stuck=0;u.stT=0;u.path=null;u.goal=null;return true;}}   // path/goal=null: příští goTo naplánuje znovu (sběrač u obsazeného pole nesmí zamrznout)
    else u.lwT=0;}
  // zaseknutí
  u.stT=(u.stT||0)+dt;
  if(u.stT>1.5){if(Math.hypot(u.x-(u.stX||1e9),u.z-(u.stZ||1e9))<1.5){var dl=Math.hypot(u.x-w[0],u.z-w[1]);
    if(last&&dl<Math.max(6,u.r*2.5)){u.stuck=0;u.stT=0;u.lwT=0;u.pi=u.path.length;return true;}
    if(!last&&dl<arrive+4){u.pi++;u.stT=0;return false;}
    var lp=u.path[u.path.length-1],_ax=w[0]-u.x,_az=w[1]-u.z,_al=Math.hypot(_ax,_az)||1;if(!u.def.air&&Math.hypot(u.x-lp[0],u.z-lp[1])<30&&occAt(u,u.x+_ax/_al*(u.r+3),u.z+_az/_al*(u.r+3),2)){u.stuck=0;u.stT=0;u.lwT=0;u.path=null;u.goal=null;return true;}   // do cíle blízko a vpředu stojí vlastní jednotka (úzký průjezd): zastavit za ní, ne přeplánovávat donekonečna
    u.stuck=(u.stuck||0)+1;if(u.stuck===2)unstick(u,true);if(u.stuck>4){u.stuck=0;if(window.__DBGS){var _dx=w[0]-u.x,_dz=w[1]-u.z,_l=Math.hypot(_dx,_dz)||1;window.__DBGS.push(['giveup',u.type,Math.round(u.x),Math.round(u.z),u.goal&&Math.round(u.goal.x),u.goal&&Math.round(u.goal.z),Math.round(w[0]),Math.round(w[1]),'here',walkable(u.x,u.z)?1:0,walkableV(u.x,u.z)?1:0,'ahead',[2,4,6].map(function(s){var x=u.x+_dx/_l*s,z=u.z+_dz/_l*s;return (walkable(x,z)?1:0)+''+(walkableV(x,z)?1:0)+(navCell(x,z)>=0&&DYN[navCell(x,z)]?'D':'');}).join(' '),'near',ents.filter(function(o){return o!==u&&!o.dead&&Math.hypot(o.x-u.x,o.z-u.z)<o.r+u.r+6;}).map(function(o){return o.type+o.team+'@'+Math.round(Math.hypot(o.x-u.x,o.z-u.z));}).join(' '),u.path&&u.path.narrow?'N':'',u.returning?'RET':'FLD'])}return true;}requestPath(u,u.goal?u.goal.x:w[0],u.goal?u.goal.z:w[1]);}else u.stuck=0;u.stX=u.x;u.stZ=u.z;u.stT=0;}
  return false;
}
function occAt(u,x,z,m){m=m||4;for(var i=0;i<ents.length;i++){var o=ents[i];if(o!==u&&o.team===u.team&&!o.dead&&!o.b&&!o.def.air&&!o.order&&Math.abs(o.x-x)<o.r+u.r+m&&Math.hypot(o.x-x,o.z-z)<o.r+u.r+m)return true;}return false;}   // místo zabrané vlastní stojící pozemní jednotkou
// vysvobození jednotky z neprůchodného místa (do nejbližší volné buňky)
function unstick(u,veh){
  if(u.def.air)return false;
  var W=(veh&&u.def.veh)?walkV:walkC,i=Math.floor((u.x+HALF)/CS),j=Math.floor((u.z+HALF)/CS);
  if(W(i,j))return false;
  var f=nearestFree(i,j,14,W)||(W!==walkC?nearestFree(i,j,14,walkC):null);if(!f)return false;
  u.x=f[0]*CS-HALF+CS/2;u.z=f[1]*CS-HALF+CS/2;return true;
}
function goTo(u,x,z){
  if(!u.goal||Math.hypot(u.goal.x-x,u.goal.z-z)>8||(!u.path&&!u.pending))requestPath(u,x,z);
}
function nearestOf(u,type){
  var best=null,bd=1e9;
  for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.team!==u.team||e.type!==type||e.prog<1)continue;var d=dist(u,e);if(d<bd){bd=d;best=e;}}
  return best;
}
function nearestDrop(u){
  var best=null,bd=1e9;
  for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.team!==u.team||(e.type!=='hq'&&e.type!=='refinery')||e.prog<1)continue;var d=dist(u,e);if(d<bd){bd=d;best=e;}}
  return best;
}
function onBuilt(e){
  if(e.team===ME)auChime('built');
  if(e.type==='refinery')spawnFrom(e,'harv');
  if(e.team===ME)msg(e.def.name+' dokončen'+(e.type==='refinery'||e.type==='radar'||e.type==='depot'?'':(e.type==='silo'?'o':'a')).replace('dokončena','dokončena'),2000);
  if((e.type==='pump'||e.type==='depot')&&RULES.res2){e.yld=rsYieldE(e);if(e.team===ME)msg(e.def.name+(e.yld>=1?': plný výkon ('+RSRC[e.rsi].name+')':(e.rsi>=0?': nouzový výkon – zdroj '+RSRC[e.rsi].name+' zatím nedržíme':': nouzová studna (čtvrtinový výkon) – stav u drženého zdroje')),3500);}
  else if(e.type==='pump'||e.type==='depot'){e.yld=resYieldAt(e.type,e.x,e.z);if(e.team===ME)msg(e.def.name+(e.yld>=1?': plný výkon':': poloviční výkon (daleko od '+(e.type==='pump'?'vody':'průmyslu')+')'),3000);}
}
function healAround(b,dt){
  for(var i=0;i<ents.length;i++){var u=ents[i];if(u.dead||u.b||u.team!==b.team||u.hp>=u.maxhp)continue;if(dist(u,b)<b.r+20)u.hp=Math.min(u.maxhp,u.hp+(u.def.veh?b.def.heal:b.def.heal*.4)*dt);}
}
// ---------- podpůrné jednotky (fáze 10): opravář, zdravotník, ženista, transportér ----------
// Jen simulace: žádný čas snímků, kamera ani ME (kromě vizuálních jisker v supHeal). SUPK = co jednotka opravuje: veh vozidla, inf pěchota, bld budovy.
// Povel 'repair' (at na vlastní cíl) má přednost; bez povelu opravář/zdravotník hledá poškozené v okruhu def.seek (při přesunu nebo držení pozice jen v dosahu def.reach).
var SUPK={mech:'veh',medic:'inf',engi:'bld'},INFB={soldier:1,rocket:1,medic:1,engi:1,sniper:1};   // INFB = pěchota, která smí do transportéru
function infOk(t){return typeof t==='string'&&Object.prototype.hasOwnProperty.call(INFB,t);}
function supOk(u,e){
  if(!e||e===u||e.dead||e.osm||e.team!==u.team||!(e.hp<e.maxhp))return false;
  var k=SUPK[u.type];if(k==='bld')return !!e.b&&e.prog>=1;
  if(e.b||e.def.air)return false;return k==='veh'?!!e.def.veh:!e.def.veh;
}
var SUP_B=null,SUP_D=1e9;
var SUP_HM=null;   // domovská pozice (omezuje hledání medika/opraváře bez povelu na def.seek od ní)
function supCand(u,e,R){if(!supOk(u,e))return;var d=dist(u,e)-e.r;if(d>R||!(d<SUP_D))return;if(SUP_HM&&Math.hypot(e.x-SUP_HM.x,e.z-SUP_HM.z)>Math.max(60,u.def.seek||0))return;SUP_D=d;SUP_B=e;}
function supFind(u,R,hm){   // nejbližší poškozený vlastní cíl do R (mřížka entit, pořadí deterministické)
  SUP_B=null;SUP_HM=hm||null;SUP_D=1e9;sgRange(u.x,u.z,R+SG_RMAX);
  for(var gj=SGJ0;gj<=SGJ1;gj++)for(var gi=SGI0;gi<=SGI1;gi++){var gc=gj*SGN+gi;for(var gq=SGH[gc];gq<SGH[gc+1];gq++)supCand(u,SGE[SGL[gq]],R);}
  for(var k=0;k<SGNEW.length;k++)supCand(u,SGNEW[k],R);
  var b=SUP_B;SUP_B=null;SUP_HM=null;return b;
}
function supHeal(u,t,dt){
  t.hp=Math.min(t.maxhp,t.hp+u.def.heal*dt);u.wantFace=Math.atan2(t.x-u.x,t.z-u.z);
  u.hfx=(u.hfx||0)-dt;if(u.hfx<=0){u.hfx=.45;if(u.team===ME||visNow(t.x,t.z))puff(t.x+(Math.random()-.5)*t.r,eH(t)+(t.b?4:1.6),t.z+(Math.random()-.5)*t.r,0x7dff8a,t.b?1.6:.7,.8,3);}   // zelené jiskry (jen vizuál)
}
function supWork(u,t,dt){   // dojet k cíli a v dosahu opravovat; k budově na bod u jejího okraje (střed je neprůchozí)
  if(dist(u,t)-t.r<=u.def.reach){u.path=null;u.goal=null;supHeal(u,t,dt);return;}
  if(u.hold)return;
  if(t.b){if(u.supT!==t||!u.supP){var l=dist(u,t)||1;u.supT=t;u.supP=[t.x+(u.x-t.x)/l*(t.r+u.r+2),t.z+(u.z-t.z)/l*(t.r+u.r+2)];}goTo(u,u.supP[0],u.supP[1]);followPath(u,dt,1.5);return;}
  goTo(u,t.x,t.z);followPath(u,dt,t.r+u.def.reach*.6);
}
function supAI(u,dt){   // opravář a zdravotník (bez zbraně)
  var o=u.order,d=u.def;
  if(!d.wpn&&o&&o.type!=='repair'&&o.type!=='move'&&o.type!=='amove'){u.order=o=null;u.path=null;u.goal=null;}   // bez zbraně nelze útočit
  if(o&&o.type==='repair'){if(supOk(u,o.target)){u.heal=o.target;supWork(u,o.target,dt);return;}u.order=o=null;u.path=null;u.goal=null;}
  var mv=!!(o&&(o.type==='move'||o.type==='amove')),h=u.heal;
  if(mv)u.home=null;else if(!u.home)u.home={x:u.x,z:u.z};
  if(h&&!supOk(u,h))h=u.heal=null;
  if((tickNo+u.id)%4===0)h=u.heal=supFind(u,(mv||u.hold)?d.reach:d.seek,mv?null:u.home);   // hledání rozloženě podle id
  if(h){
    if(dist(u,h)-h.r<=d.reach){supHeal(u,h,dt);if(!mv){u.path=null;u.goal=null;return;}}
    else if(!mv){supWork(u,h,dt);return;}
  }
  if(mv){goTo(u,o.x,o.z);if(followPath(u,dt,1.5)&&!u.pending){u.order=null;u.path=null;u.goal=null;}}
  else if(!h&&!u.hold&&u.home&&dist(u,u.home)>12){goTo(u,u.home.x,u.home.z);followPath(u,dt,4);}   // vrátit se na domovskou pozici
}
function engiAI(u,dt){   // ženista: oprava budov na povel nebo poblíž, jinak boj pistolí
  var o=u.order;
  if(o&&o.type==='repair'){if(supOk(u,o.target)){u.cd-=dt;supWork(u,o.target,dt);return;}u.order=null;u.path=null;u.goal=null;u.supP=null;}
  if(!u.order&&!u.target){var h=u.heal;if(h&&!supOk(u,h))h=u.heal=null;
    if(!h&&(tickNo+u.id)%8===0)h=u.heal=supFind(u,u.hold?u.def.reach:u.def.seek);
    if(h){u.cd-=dt;supWork(u,h,dt);return;}}
  combatAI(u,dt);
}
function boardAI(u,dt){   // pěšák jde k transportéru a nastoupí
  var a=u.order.target;
  if(!u.order.t0){u.order.t0=tickNo;u.order.x0=a?a.x:0;u.order.z0=a?a.z:0;}
  if(!a||tickNo-u.order.t0>600||(a&&Math.hypot(a.x-u.order.x0,a.z-u.order.z0)>150)||a.dead||a.team!==u.team||!cargoOk(a,u)){u.order=null;u.path=null;u.goal=null;return;}
  var bs=a.def.air?22:0;   // vrtulník visí nad budovou či stromy: nastupuje se v okruhu pod ním
  if(dist(u,a)<=a.r+u.r+4+bs){apcStow(a,u);return;}
  goTo(u,a.x,a.z);if(followPath(u,dt,a.r+u.r+2+bs))stepTo(u,a.x,a.z,dt,a.r+u.r+2+bs);   // cíl cesty se přichytí na volnou buňku (vůz může stát na neprůchozí): zbytek rovnou k vozu
}
function apcStow(a,u){   // pěšák zmizí ze světa (bez efektů, bez zkušeností pro nepřítele), v transportéru zůstane jen záznam
  var cq={t:u.type,h:u.hp,mh:u.maxhp,xp:u.xp||0,v:u.vet||0};if(u.mk)cq.mk=u.mk;if(u.mg)cq.mg=u.mg;a.cargo.push(cq);   // mk/mg: klíče mise (úkoly počítají i posádku)
  u.dead=true;u.order=null;u.target=null;u.path=null;u.goal=null;scene.remove(u.mesh);ugFree(u.mesh);
  var i=selection.indexOf(u);if(i>=0){selection.splice(i,1);refreshPanel();}
}
function apcUnload(a,hurt){   // posádka vystoupí za vozem (hurt = podíl ztracených HP)
  var c=a.cargo,n=c.length,out=[];a.cargo=[];
  for(var k=0;k<n;k++){
    var q=c[k],an=a.face+Math.PI+(k-(n-1)/2)*.55,rr=a.r+2.5,x=a.x+Math.sin(an)*rr,z=a.z+Math.cos(an)*rr;
    if(a.def.air){var fp=findFree(x,z,(DEF[q.t].r||1)+1,60);x=fp[0];z=fp[1];}   // vrtulník vysazuje na nejbližší volné místo pod sebou
    else if(!walkable(x,z)){x=a.x;z=a.z;}
    var e=spawn(q.t,a.team,x,z);e.maxhp=q.mh;e.hp=Math.max(1,q.h*(1-(hurt||0)));e.xp=q.xp;e.vet=q.v;if(q.mk)e.mk=q.mk;if(q.mg)e.mg=q.mg;out.push(e);
  }
  return out;
}
// ---------- pokročilé letectvo (Letiště Ruzyně): bitevní letoun, těžký transportní vrtulník, průzkumný letoun ----------
// DEF.airx = řízeno airAI (ne combatAI). Stav letu je v e.av (ph: 0 klid / připraven, 1 nálet nebo přelet, 2 návrat na základnu, 3 přezbrojení), jen simulace
// (čas `time`, SRND se nepoužívá). Povely: 'sr' nálet {ids,x,z}, 'rc' přelet {ids,x,z}, 'ld'/'ul' nakládka (jako transportér), 'mv' přesun; 'am' / 'at' bitevního
// letounu = nálet na bod / cíl. Nálet: od polohy letounu k cíli (směr dx,dz), proletí úsek A→B (STR_PRE před cílem až STR_RUN−STR_PRE za ním), rakety jdou do pruhu
// ±STR_HW před letounem po 0,3 s; potom návrat k nejbližší Letecké základně (jinak na místo vzniku) a STR_RELOAD s přezbrojení.
var STR_RELOAD=40,STR_RUN=330,STR_PRE=120,STR_HW=32,STR_AHEAD=150,RECON_TR=30,RECON_R=170,AV_H={x:0,z:0},AIAIR=[];
function vehCargoOk(t){var d=DEF[t];return !!(d&&d.veh&&!d.air&&!d.cap&&!d.b&&t!=='harv');}
function cargoFor(a,t){   // smí typ t do nosiče a: pěšák do transportéru i vrtulníku, 1 vozidlo jen do těžkého vrtulníku (jedna posádka = buď pěchota, nebo vozidlo)
  if(!a||a.dead||!a.cargo)return false;
  if(infOk(t))return a.cargo.length<a.def.cap&&!(a.cargo.length&&vehCargoOk(a.cargo[0].t));
  return !!a.def.air&&vehCargoOk(t)&&a.cargo.length===0;
}
function cargoOk(a,u){return !!u&&!u.hero&&!u.b&&u!==a&&cargoFor(a,u.type);}
function cargoUnit(u){return !u.hero&&!u.b&&(infOk(u.type)||vehCargoOk(u.type));}
function avNew(u){return {ph:0,rdy:1,rt:0,hx:u.x,hz:u.z,ax:0,az:0,bx:0,bz:0,dx:0,dz:1,on:0,ft:0,k:0,tx:0,tz:0,ts:0,tr:[]};}
function airHome(u){   // nejbližší hotová Letecká základna týmu, jinak místo vzniku
  var b=null,bd=1e18;for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.team!==u.team||e.type!=='airbase'||e.prog<1)continue;var d=dist(u,e);if(d<bd){bd=d;b=e;}}
  if(b){AV_H.x=b.x;AV_H.z=b.z;}else{AV_H.x=u.av.hx;AV_H.z=u.av.hz;}return AV_H;
}
function airTo(u,x,z,dt,stop){   // let k bodu: dosaženo do stop m (stepTo sám by se k přesné hranici blížil donekonečna); když letoun u okraje mapy nemůže dál, je to také dosažení
  var x0=u.x,z0=u.z;stepTo(u,x,z,dt,stop*.5);var d=Math.hypot(x-u.x,z-u.z);
  return d<=stop||(Math.abs(u.x-x0)+Math.abs(u.z-z0)<1e-4&&d>stop*.5);
}
function airClamp(v){return cl(v,-HALF+30,HALF-30);}   // body letu leží uvnitř mapy
function airAI(u,dt){
  var v=u.av||(u.av=avNew(u)),o=u.order;
  while(v.tr.length&&v.tr[2]<=time)v.tr.splice(0,3);
  if(u.type==='strike')strikeAI(u,v,o,dt);
  else if(u.type==='recon')reconAI(u,v,o,dt);
  else if(o){if((o.type==='move'||o.type==='amove')&&isFinite(o.x)){if(airTo(u,o.x,o.z,dt,4))u.order=null;}else u.order=null;}   // těžký vrtulník: let přímo, bez cesty
}
function strikeIn(u,v,e){   // cíl e v pruhu před letounem (jen pozemní, viděný lidským týmem)
  if(e.dead||e.team===u.team||e.team===NEUT||e.def.air||e.osm)return false;
  var rx=e.x-u.x,rz=e.z-u.z,sa=rx*v.dx+rz*v.dz;if(sa<-e.r||sa>STR_AHEAD)return false;if(Math.abs(-rx*v.dz+rz*v.dx)>STR_HW+e.r)return false;
  return !HUMAN[u.team]||visT(u.team,e.x,e.z);
}
function strikeFire(u,v){   // jeden výstřel do pruhu: cíle se střídají v pořadí ents (deterministicky)
  var n=0,i,c,sel=null;
  if(BRG.live>0)brgStrike(u,v);   // most v pruhu (39-mosty)
  for(i=0;i<ents.length;i++)if(strikeIn(u,v,ents[i]))n++;
  if(!n)return;
  var want=v.k%n;c=0;v.k++;
  for(i=0;i<ents.length;i++)if(strikeIn(u,v,ents[i])){if(c===want){sel=ents[i];break;}c++;}
  if(sel)fire(u,sel);
}
function strikeAI(u,v,o,dt){
  if(o&&o.type==='attack'&&o.target&&!o.target.dead)o=u.order={type:'strike',x:o.target.x,z:o.target.z};
  else if(o&&o.type==='amove')o=u.order={type:'strike',x:o.x,z:o.z};
  if(v.ph===0){
    if(!o)return;
    if(o.type==='strike'){
      if(!v.rdy||!isFinite(o.x)){u.order=null;return;}
      var dx=o.x-u.x,dz=o.z-u.z,l=Math.hypot(dx,dz);if(l<40){dx=Math.sin(u.face);dz=Math.cos(u.face);l=1;}
      dx/=l;dz/=l;v.dx=dx;v.dz=dz;v.ax=airClamp(o.x-dx*STR_PRE);v.az=airClamp(o.z-dz*STR_PRE);v.bx=airClamp(o.x+dx*(STR_RUN-STR_PRE));v.bz=airClamp(o.z+dz*(STR_RUN-STR_PRE));
      v.ph=1;v.on=0;v.ft=0;v.k=0;u.order=null;return;}
    if(o.type==='move'&&isFinite(o.x)){if(airTo(u,o.x,o.z,dt,6))u.order=null;}else u.order=null;
    return;
  }
  if(o)u.order=null;   // za letu se nové povely ignorují (nálet se nepřerušuje)
  if(v.ph===1){
    if(!v.on){if(airTo(u,v.ax,v.az,dt,8)){v.on=1;v.ft=0;}return;}
    v.ft-=dt;if(v.ft<=0){v.ft=.3;strikeFire(u,v);}
    if(airTo(u,v.bx,v.bz,dt,6)){v.ph=2;v.rdy=0;}
    return;}
  if(v.ph===2){var h=airHome(u);if(airTo(u,h.x,h.z,dt,20)){v.ph=3;v.rt=STR_RELOAD;}return;}
  v.rt-=dt;if(v.rt<=0){v.rt=0;v.ph=0;v.rdy=1;if(u.team===ME&&state==='play')msg('Bitevní letoun je znovu připraven.',1800);}
}
function reconAI(u,v,o,dt){
  if(v.ph===0){
    if(!o)return;
    if(o.type==='recon'&&isFinite(o.x)){v.ph=1;v.tx=airClamp(o.x);v.tz=airClamp(o.z);v.ts=0;u.order=null;}
    else if(o.type==='move'&&isFinite(o.x)){if(airTo(u,o.x,o.z,dt,6))u.order=null;return;}
    else{u.order=null;return;}
  }
  if(o)u.order=null;
  v.ts-=dt;if(v.ts<=0){v.ts=1;v.tr.push(u.x,u.z,time+RECON_TR);}   // stopa pro mlhu: bod co sekundu, platí 30 s
  if(v.ph===1){if(airTo(u,v.tx,v.tz,dt,10))v.ph=2;return;}
  var h=airHome(u);if(airTo(u,h.x,h.z,dt,20)){v.ph=0;}
}
function avSave(v){return {p:v.ph,r:v.rdy?1:0,t:+v.rt.toFixed(2),h:[Math.round(v.hx),Math.round(v.hz)],a:[v.ax,v.az,v.bx,v.bz,v.dx,v.dz].map(function(q){return +q.toFixed(3);}),o:v.on?1:0,k:v.k,f:+v.ft.toFixed(2),q:[Math.round(v.tx),Math.round(v.tz)],s:+v.ts.toFixed(2),
  tr:v.tr.map(function(q,i){return +q.toFixed(i%3===2?2:1);})};}
function avLoad(e,s){   // z uložené hry: neplatné hodnoty se zahodí (jednotka zůstane v klidu)
  if(!DEF[e.type]||!DEF[e.type].airx)return;
  if(!s||typeof s!=='object'||!(s.p===0||s.p===1||s.p===2||s.p===3))return;
  var v=avNew(e),ok=function(q,n){return Array.isArray(q)&&q.length===n&&q.every(function(x){return typeof x==='number'&&isFinite(x);});};
  v.ph=s.p;v.rdy=s.p===0?1:(s.p>=2?0:(s.r===1?1:0));v.rt=typeof s.t==='number'&&isFinite(s.t)?Math.max(0,Math.min(600,s.t)):0;
  var cH=function(q){return cl(q,-HALF,HALF);};
  if(ok(s.h,2)){v.hx=cH(s.h[0]);v.hz=cH(s.h[1]);}
  var aOk=ok(s.a,6);if(aOk){v.ax=cH(s.a[0]);v.az=cH(s.a[1]);v.bx=cH(s.a[2]);v.bz=cH(s.a[3]);v.dx=s.a[4];v.dz=s.a[5];}
  v.on=s.o===1?1:0;v.k=typeof s.k==='number'&&s.k>=0&&s.k<1e6?s.k|0:0;if(typeof s.f==='number'&&isFinite(s.f))v.ft=s.f;
  var qOk=ok(s.q,2);if(qOk){v.tx=cH(s.q[0]);v.tz=cH(s.q[1]);}if(typeof s.s==='number'&&isFinite(s.s))v.ts=s.s;
  if(Array.isArray(s.tr)&&s.tr.length%3===0&&s.tr.length<=300&&s.tr.every(function(x){return typeof x==='number'&&isFinite(x);}))v.tr=s.tr.slice();
  if(v.ph===1&&((e.type==='strike'&&!aOk)||(e.type==='recon'&&!qOk))){v.ph=2;v.rdy=0;}   // neplatný cíl letu: návrat na základnu
  e.av=v;
}
// AI týmu, který drží Ruzyni: bitevní letouny na nejhustší shluk viděných cílů (≥ 4 bodů; budova = 3), průzkumný letoun na neprozkoumané místo
function aiAir(mine){
  for(var i=0;i<mine.length;i++){var u=mine[i];if(u.dead||!u.def.airx||u.order||u.type==='hcarrier')continue;
    var v=u.av||(u.av=avNew(u));if(v.ph!==0)continue;
    if(u.type==='strike'){
      if(!v.rdy)continue;
      var C=AIAIR,j,k,e,best=null,bs=0;C.length=0;
      for(j=0;j<ents.length&&C.length<140;j++){e=ents[j];if(e.dead||e.team===AIT||e.team===NEUT||e.osm||e.def.air||!aiSeen(e.x,e.z))continue;C.push(e);}
      for(j=0;j<C.length;j++){var sc=0;for(k=0;k<C.length;k++)if(Math.hypot(C[j].x-C[k].x,C[j].z-C[k].z)<70)sc+=C[k].b?3:1;if(sc>bs){bs=sc;best=C[j];}}
      if(best&&bs>=4)u.order={type:'strike',x:best.x,z:best.z};
    }else if(u.type==='recon'){
      if(AINS[AIT+'rc']>time)continue;
      for(var q=0;q<8;q++){var rx=(SRND()*2-1)*(HALF-300),rz=(SRND()*2-1)*(HALF-300),fi=fogIdx(rx,rz);
        if(fi>=0&&!EXPS[AIT][fi]){u.order={type:'recon',x:rx,z:rz};AINS[AIT+'rc']=time+60;break;}}
    }
  }
}
function nearestField(u){
  var best=null,bd=1e9;
  for(var i=0;i<fields.length;i++){var f=fields[i];if(f.amt<=0)continue;var d=dist(u,f);if(d<bd){bd=d;best=f;}}
  return best;
}
function combatAI(u,dt){
  var d=u.def,o=u.order,rg=d.range*(u.zrk||1);   // rg: dostřel s bonusem zóny dominanty (37-zony)
  u.cd-=dt;
  if(u.target&&u.target.dead)u.target=null;
  if(o&&o.type==='attack'){if(o.target.dead){u.order=o=null;u.path=null;}else u.target=o.target;}
  else{
    if(u.target&&dist(u,u.target)>rg*vysRS(u)+120)u.target=null;   // práh pouštění cíle jako hledání (vysRS)
    if(!u.target&&(!o||o.type==='amove')&&(tickNo+u.id)%4===0)u.target=findEnemy(u,rg*vysRS(u)+40);   // vysRS: výška nad okolím (38-budovy-vyska)   // hledání cíle rozloženě: každý 4. tick podle id (na útok reaguje hned damage())
    if(o&&o.type==='move')u.target=null;
  }
  var t=u.target;
  if(u.hold&&!(o&&o.type==='attack')){if(t&&(dist(u,t)-t.r>rg*vysK(u,t)||!fireLos(u,t)))u.target=t=null;if(!t){u.path=null;u.goal=null;return;}}
  if(t){
    var dd=dist(u,t)-t.r,los=fireLos(u,t);
    if(los)u.nlN=0;
    else{
      if(!(o&&o.type==='attack')&&(tickNo+u.id)%4===0){var t2=findEnemy(u,rg*vysRS(u)+40);if(t2&&t2!==t&&fireLosRaw(u,t2)){u.target=t=t2;dd=dist(u,t)-t.r;los=fireLos(u,t);u.nlN=0;}}   // bez výhledu: přepni jen na cíl, na který je vidět
      if(!los){
        if(++u.nlN===1){u.nlX=u.x;u.nlZ=u.z;}
        else if(u.nlN>=150){   // ~5 s bez výhledu: když se jednotka nepohnula, cíl je nedosažitelný → pustit (povel attack zrušit), 10 s ho znovu nebrat
          if(Math.hypot(u.x-u.nlX,u.z-u.nlZ)<8){u.banT=t;u.banU=tickNo+300;u.target=null;if(o&&o.type==='attack')u.order=null;u.path=null;u.goal=null;u.nlN=0;return;}
          u.nlN=0;
        }
      }
    }
    if(d.minr&&dd<d.minr){u.target=null;var aw=Math.atan2(u.z-t.z,u.x-t.x);stepTo(u,u.x+Math.cos(aw)*20,u.z+Math.sin(aw)*20,dt,0);return;}
    if(los&&dd<=rg*vysK(u,t)){   // vysK: převýšení nad cílem (38-budovy-vyska)
      var aim=Math.atan2(t.x-u.x,t.z-u.z),hd=u.mesh.userData.head;
      if(hd&&u.def.veh){var dfa=((aim-u.face-hd.rotation.y+Math.PI*3)%(Math.PI*2))-Math.PI;hd.rotation.y+=dfa*Math.min(1,dt*5);u.aiming=1;}else u.wantFace=aim;
      if(u.cd<=0){fire(u,t);u.cd=d.cd*(.9+SRND()*.2);}
      return;
    }
    // pronásledování: nová cesta, jen když cíl utekl od konce cesty (vzdálený cíl s větší tolerancí), nebo stará cesta došla / je po 4 s (a cíl se pohnul)
    if(!u.pending){var gm=u.goal?Math.hypot(u.goal.x-t.x,u.goal.z-t.z):1e9,pe=!u.path||u.pi>=u.path.length;
      if(gm>Math.max(25,dd*.25)||(gm>6&&(pe||time-u.pathT>4))||(pe&&time-u.pathT>4))requestPath(u,t.x,t.z);}
    followPath(u,dt,los?rg*.8:2);   // bez LOS dojít až k výhledu (zeď v cestě)
    return;
  }
  if(o&&(o.type==='move'||o.type==='amove')){
    goTo(u,o.x,o.z);
    if(followPath(u,dt,1.5)&&!u.pending){u.order=null;u.path=null;u.goal=null;}
  }
}
function harvAI(u,dt){
  var o=u.order,d=u.def;
  if(o&&o.type==='move'){goTo(u,o.x,o.z);if(followPath(u,dt,2)&&!u.pending){u.order=null;u.path=null;u.goal=null;}return;}
  if(u.carry>=d.carry)u.returning=true;
  if(u.returning){
    var hq=nearestDrop(u);if(!hq)return;
    if(dist(u,hq)<=hq.r+u.r+9){credits[u.team]+=Math.round(u.carry*(!HUMAN[u.team]?DIFF[diff].inc:1)*(FACT[u.team]==='syn'?1.15:1));u.carry=0;u.returning=false;u.path=null;u.goal=null;u.dropP=null;}
    else{
      if(u.dropB!==hq||!u.dropP){u.dropB=hq;var a0=Math.atan2(u.z-hq.z,u.x-hq.x),RR=hq.r+u.r+5,bp=null;
        for(var k=0;k<16&&!bp;k++){var aa=a0+(k%2?1:-1)*Math.ceil(k/2)*Math.PI/8,px=hq.x+Math.cos(aa)*RR,pz=hq.z+Math.sin(aa)*RR;if(walkableV(px,pz))bp=[px,pz];}
        u.dropP=bp||[hq.x+Math.cos(a0)*RR,hq.z+Math.sin(a0)*RR];}
      goTo(u,u.dropP[0],u.dropP[1]);if(followPath(u,dt,3)&&!u.pending&&dist(u,hq)>hq.r+u.r+9){u.dropP=null;u.path=null;u.goal=null;}
    }
    return;
  }
  var f=u.field;
  if(!f||f.amt<=0){f=u.field=nearestField(u);u.path=null;u.goal=null;}
  if(!f){if(u.carry>0)u.returning=true;return;}
  if(dist(u,f)<=f.r){
    var take=Math.min(d.rate*dt*(1-.25*WX.r+.2*WX.dr),f.amt,d.carry-u.carry);f.amt-=take;u.carry+=take;u.path=null;u.goal=null;
  }else{goTo(u,f.x,f.z);followPath(u,dt,f.r*.6);}
}
function spawnFrom(b,type){
  if(b.team===ME&&state==='play'&&time>1){auChime('ready');voiceEvt('unit');if(DEF[type].say)msg(DEF[type].say,1800);}   // hláška nových jednotek (fáze 10)
  var fbp=foeBase(b.team),a0=Math.atan2(fbp[1]-b.z,fbp[0]-b.x),x=b.x,z=b.z;
  for(var i=0;i<40;i++){
    var a=a0+(i%2?1:-1)*Math.ceil(i/2)*0.3,rr=b.r+5+(i>20?8:0);
    x=b.x+Math.cos(a)*rr;z=b.z+Math.sin(a)*rr;
    if(walkable(x,z))break;
  }
  var u=spawn(type,b.team,x,z);
  var rl=b.rally||(!HUMAN[b.team]?ENR[b.team]:null);
  if(rl&&type!=='harv')u.order={type:'move',x:rl.x+(SRND()-.5)*20,z:rl.z+(SRND()-.5)*20};
  return u;
}

// ---------- červ ----------
var worm={warn:0,on:false,life:0,tx:0,tz:0,hx:0,hz:0,segs:[],grp:new THREE.Group(),ring:null,eaten:0,face:0,age:0};
// Vzhled červa (vlastní návrh): jedna trubice po Catmull-Romově splinu přes simulační segmenty (jen čte worm.segs, simulaci nemění),
// prstence a hřbetní hřeben, čtyři laloky tlamy (parametr otevření), 3 řady zubů (InstancedMesh), tělo pod terénem ořezané ve fragmentu.
// Vizuál používá jen Math.random a anim (nikdy SRND). wormVisOn=false = jen test (stateHash musí vyjít stejně).
var wormVisOn=true,WORMSP=14,WORMLOB=4;
var WV={mesh:null,teeth:null,mat:null,tmat:null,N:0,RS:0,LT:0,LA:0,qq:'',open:0,face:0,eat:0,pulse:0,tm:0,glowU:{value:0},timeU:{value:0},cross:[],
  cx:new Float32Array(WORMSP+1),cy:new Float32Array(WORMSP+1),cz:new Float32Array(WORMSP+1),rr:new Float32Array(WORMSP+1),
  ax:null,ay:null,az:null,tx:null,ty:null,tz:null,at:null,rad:null,
  cSand:new THREE.Color(0xa68e68),cDark:new THREE.Color(0x3a2d22),cBelly:new THREE.Color(0xd0b98f),cPlate:new THREE.Color(0x6a553f),cLip:new THREE.Color(0x7d4b37)};
(function(){
  for(var i=0;i<14;i++){
    var r=i===0?6.5:6.2-i*.3;
    worm.segs.push({x:0,z:0,r:r});
  }
  WV.mat=new THREE.MeshLambertMaterial({vertexColors:true,side:THREE.DoubleSide});
  WV.mat.customProgramCacheKey=function(){return 'wormbody1';};
  WV.tmat=new THREE.MeshLambertMaterial({color:0xe6d9bd});
  var tg=new THREE.ConeGeometry(.5,2.1,6,3);tg.translate(0,1.05,0);
  var tp=tg.attributes.position;for(var q=0;q<tp.count;q++){var ty0=tp.getY(q);tp.setX(q,tp.getX(q)+.16*ty0*ty0);}
  WV.teeth=new THREE.InstancedMesh(tg,WV.tmat,36);WV.teeth.frustumCulled=false;WV.teeth.castShadow=false;WV.teeth.visible=false;
  worm.grp.add(WV.teeth);
  worm.grp.visible=false;scene.add(worm.grp);
  worm.ring=new THREE.Mesh(new THREE.RingGeometry(28,34,48),new THREE.MeshBasicMaterial({color:0xff3b2a,transparent:true,opacity:.7,side:THREE.DoubleSide,forceSinglePass:true,depthTest:false}));
  worm.ring.rotation.x=-Math.PI/2;worm.ring.visible=false;worm.ring.renderOrder=6;scene.add(worm.ring);
  wormMake();
  // mlha války (fogPatch je až v 70): až po načtení všech souborů, před prvním vykreslením
  setTimeout(function(){
    fogPatch(WV.mat);var f0=WV.mat.onBeforeCompile;WV.mat.onBeforeCompile=function(sh){f0(sh);wormShader(sh);};
    fogPatch(WV.tmat);
  },0);
})();
// záplata materiálu těla: ořez pod terénem (aWT.x = výška nad terénem ve vrcholu), zrnitá kůže, žhnutí hrdla na rubu ploch
function wormShader(sh){
  sh.uniforms.uWGlow=WV.glowU;sh.uniforms.uWT=WV.timeU;
  sh.vertexShader=chunkIns('attribute vec2 aWT;varying vec2 vWT;varying vec3 vWP;\n'+sh.vertexShader,'project_vertex','vWT=aWT;vWP=(modelMatrix*vec4(transformed,1.0)).xyz;');
  var nz='uniform float uWGlow;uniform float uWT;varying vec2 vWT;varying vec3 vWP;\n'+
    'float wh3(vec3 p){p=fract(p*0.3183099+0.1);p*=17.0;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}\n'+
    'float wn3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.0-2.0*f);return mix(mix(mix(wh3(i),wh3(i+vec3(1,0,0)),f.x),mix(wh3(i+vec3(0,1,0)),wh3(i+vec3(1,1,0)),f.x),f.y),mix(mix(wh3(i+vec3(0,0,1)),wh3(i+vec3(1,0,1)),f.x),mix(wh3(i+vec3(0,1,1)),wh3(i+vec3(1,1,1)),f.x),f.y),f.z);}\n';
  sh.fragmentShader=chunkIns(nz+sh.fragmentShader,'color_fragment',
    'if(vWT.x<-0.08)discard;\nfloat wnz=wn3(vWP*1.3)*.5+wn3(vWP*4.1)*.32+wn3(vWP*11.0)*.18;\ndiffuseColor.rgb*=.66+.62*wnz;\nif(!gl_FrontFacing)diffuseColor.rgb=vec3(.13,.05,.035);\n');
  sh.fragmentShader=chunkIns(sh.fragmentShader,'emissivemap_fragment',
    'if(!gl_FrontFacing){float wg=smoothstep(.0,.16,vWT.y)*(.55+.45*wn3(vWP*.8+vec3(0.,uWT*.7,0.)));totalEmissiveRadiance+=vec3(.62,.17,.05)*uWGlow*wg;}\n');
}
function wormMake(){
  var lowq=Q==='low',N=lowq?44:(Q==='mid'?68:96),RS=lowq?10:(Q==='mid'?14:18),LT=lowq?4:6,LA=lowq?4:6,L=WORMLOB,j,k,t,a,l;
  if(WV.mesh){worm.grp.remove(WV.mesh);WV.mesh.geometry.dispose();WV.mesh=null;}
  var nv=N*RS+L*(LT+1)*(LA+1),idx=[];
  for(j=0;j<N-1;j++)for(k=0;k<RS;k++){var a0=j*RS+k,b0=j*RS+(k+1)%RS,c0=(j+1)*RS+k,d0=(j+1)*RS+(k+1)%RS;idx.push(a0,b0,c0,b0,d0,c0);}
  for(l=0;l<L;l++){var vb=N*RS+l*(LT+1)*(LA+1);for(t=0;t<LT;t++)for(a=0;a<LA;a++){var p0=vb+t*(LA+1)+a,p1=p0+1,p2=p0+LA+1,p3=p2+1;idx.push(p0,p2,p1,p1,p2,p3);}}
  var g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.BufferAttribute(new Float32Array(nv*3),3).setUsage(THREE.DynamicDrawUsage));
  g.setAttribute('normal',new THREE.BufferAttribute(new Float32Array(nv*3),3).setUsage(THREE.DynamicDrawUsage));
  g.setAttribute('color',new THREE.BufferAttribute(new Float32Array(nv*3),3).setUsage(THREE.DynamicDrawUsage));
  g.setAttribute('aWT',new THREE.BufferAttribute(new Float32Array(nv*2),2).setUsage(THREE.DynamicDrawUsage));
  var nn0=g.attributes.normal.array;for(j=0;j<nv;j++)nn0[j*3+1]=1;   // výchozí normály (do prvního výpočtu ve wormVis)
  g.setIndex(idx);
  WV.mesh=new THREE.Mesh(g,WV.mat);WV.mesh.frustumCulled=false;WV.mesh.castShadow=true;WV.mesh.receiveShadow=true;
  worm.grp.add(WV.mesh);
  WV.N=N;WV.RS=RS;WV.LT=LT;WV.LA=LA;WV.qq=Q;
  WV.ax=new Float32Array(N);WV.ay=new Float32Array(N);WV.az=new Float32Array(N);WV.tx=new Float32Array(N);WV.ty=new Float32Array(N);WV.tz=new Float32Array(N);WV.at=new Float32Array(N);WV.rad=new Float32Array(N);
}
function wormSm(a,b,x){x=cl((x-a)/(b-a),0,1);return x*x*(3-2*x);}
function wcr(a,i0,i1,i2,i3,f){var p0=a[i0],p1=a[i1],p2=a[i2],p3=a[i3],f2=f*f;return .5*(2*p1+(p2-p0)*f+(2*p0-5*p1+4*p2-p3)*f2+(3*p1-p0-3*p2+p3)*f2*f);}
function wcd(a,i0,i1,i2,i3,f){var p0=a[i0],p1=a[i1],p2=a[i2],p3=a[i3];return .5*((p2-p0)+2*(2*p0-5*p1+4*p2-p3)*f+3*(3*p1-p0-3*p2+p3)*f*f);}
var WTOOTH=[[16,.9,.5,.55],[12,.62,2.3,.7],[8,.34,4.1,.85]];   // řady zubů: počet, poloměr (násobek ústí), hloubka, sklon dopředu
function wormVisFrame(dt){if(worm.on&&state==='play'&&!paused&&dt>0)wormVis(dt,WV.bd===undefined?1e9:WV.bd);}
function wormVis(dt,bd){
  if(!wormVisOn||!WV.mesh)return;
  if(WV.qq!==Q)wormMake();
  var N=WV.N,RS=WV.RS,LT=WV.LT,LA=WV.LA,SP=WORMSP,seg=worm.segs,i,j,k,l,t,a;
  var grow=cl(Math.min(worm.age,worm.life)/1.6,0,1),cx=WV.cx,cy=WV.cy,cz=WV.cz,rr=WV.rr;
  // otevření tlamy: vynoření, blízká kořist, právě sežraná jednotka; jinak jen pomalé dýchání
  var want=.16+.1*Math.sin(anim*1.6);
  if(worm.age<3)want=1;
  if(bd<46)want=Math.max(want,cl(1.15-bd/46,.35,1));
  if(worm.eaten!==WV.eat){WV.eat=worm.eaten;WV.pulse=1.3;}
  WV.pulse=Math.max(0,WV.pulse-dt);if(WV.pulse>0)want=1;
  WV.open+=(want-WV.open)*Math.min(1,dt*(want>WV.open?5:2.2));
  var dfc=worm.face-WV.face;dfc=Math.atan2(Math.sin(dfc),Math.cos(dfc));
  WV.face=worm.age<.1?worm.face:WV.face+dfc*Math.min(1,dt*2.2);
  var fx=Math.sin(WV.face),fz=Math.cos(WV.face);
  WV.glowU.value=(.25+.75*WV.open)*(.85+.15*Math.sin(anim*3.1));WV.timeU.value=anim;
  // řídicí body: 0 = ústí před hlavou, 1..14 = segmenty (kde se tělo nesmí vynořit, je zanořené)
  var vx=seg[0].x,vz=seg[0].z,dbx=-fx,dbz=-fz,e=1,pvx=vx,pvz=vz;
  for(i=0;i<SP;i++){
    var sg=seg[i];
    if(i>0){
      var sx=sg.x-seg[i-1].x,sz=sg.z-seg[i-1].z,ln=Math.hypot(sx,sz);
      if(ln>.5){dbx=sx/ln;dbz=sz/ln;vx=sg.x;vz=sg.z;}else{vx=pvx+dbx*3.5;vz=pvz+dbz*3.5;}
      e*=wormSm(.5,6.5,ln);
    }
    var hs=Math.sin(anim*.8-i*.7),hump=cl(hs*1.2+.15,0,1),wh=Math.exp(-i*i/5),rd=sg.r;
    var lift=rd*(-.8+1.9*hump);lift+=(rd*1+2.5-lift)*wh;
    if(i>9)lift-=(i-9)*.8;
    var bury=Math.max(1-e,1-grow);
    cx[i+1]=vx;cz[i+1]=vz;cy[i+1]=H(vx,vz)+lift*(.4+.6*grow)-bury*(rd+5);
    rr[i+1]=rd;pvx=vx;pvz=vz;
  }
  rr[0]=5;cx[0]=cx[1]+fx*5.5;cz[0]=cz[1]+fz*5.5;cy[0]=Math.max(H(cx[0],cz[0])+3.2,cy[1]+.6+1.8*WV.open);
  var geo=WV.mesh.geometry,P=geo.attributes.position.array,C=geo.attributes.color.array,AT=geo.attributes.aWT.array;
  var cS=WV.cSand,cD=WV.cDark,cB=WV.cBelly,cP=WV.cPlate,cL=WV.cLip,nf=N/4.6,gs=.4+.6*grow;
  var ax=WV.ax,ay=WV.ay,az=WV.az,tx=WV.tx,ty=WV.ty,tz=WV.tz,at=WV.at,rad=WV.rad,cr=WV.cross;cr.length=0;
  var n0x=0,n0y=1,n0z=0,b0x=0,b0y=0,b0z=0,ui=1;
  for(j=0;j<N;j++){
    var u=j*SP/(N-1),kk=u>=SP?SP-1:u|0,f=u-kk,i0=kk>0?kk-1:0,i2=kk+1,i3=kk+2>SP?SP:kk+2;
    var fs=f*f*(3-2*f);
    var px=wcr(cx,i0,kk,i2,i3,f),py=wcr(cy,i0,kk,i2,i3,f),pz=wcr(cz,i0,kk,i2,i3,f);
    var dx=wcd(cx,i0,kk,i2,i3,f),dy=wcd(cy,i0,kk,i2,i3,f),dz=wcd(cz,i0,kk,i2,i3,f),dl=Math.hypot(dx,dy,dz)||1;dx/=dl;dy/=dl;dz/=dl;
    ax[j]=px;ay[j]=py;az[j]=pz;tx[j]=dx;ty[j]=dy;tz[j]=dz;
    var rj=(rr[kk]+(rr[kk+1>SP?SP:kk+1]-rr[kk])*fs)*gs;
    var cs=Math.cos(6.2832*u/SP*nf),gro=Math.pow(Math.max(0,cs),5),ff=wormSm(.6,2.8,u);
    var rj2=rj*(1-.12*gro*ff);if(u<.6)rj2*=1+.1*(1-u/.6);
    rad[j]=rj2;at[j]=py-H(px,pz);
    // rám: N = „nahoru“ kolmé na tečnu (hřbet), B = T × N
    n0x=-dy*dx;n0y=1-dy*dy;n0z=-dy*dz;var nl=Math.hypot(n0x,n0y,n0z)||1;n0x/=nl;n0y/=nl;n0z/=nl;
    b0x=dy*n0z-dz*n0y;b0y=dz*n0x-dx*n0z;b0z=dx*n0y-dy*n0x;
    if(j===0){WV.n0=[n0x,n0y,n0z];WV.b0=[b0x,b0y,b0z];}
    for(k=0;k<RS;k++){
      var ph=6.2832*k/RS,c=Math.cos(ph),s=Math.sin(ph),ex=c*n0x+s*b0x,ey=c*n0y+s*b0y,ez=c*n0z+s*b0z;
      var pw=ph>3.1416?ph-6.2832:ph,crest=Math.exp(-pw*pw/.09)*(1-gro)*wormSm(1.2,3.5,u)*(1-.5*wormSm(10,14,u));
      var rv=rj2*(1+.03*Math.sin(ph*5+u*1.9))+.55*crest;
      var vi=(j*RS+k)*3,wx=px+ex*rv,wy=py+ey*rv,wz=pz+ez*rv;
      P[vi]=wx;P[vi+1]=wy;P[vi+2]=wz;
      var ai=(j*RS+k)*2;AT[ai]=wy-H(wx,wz);AT[ai+1]=u/SP;
      var bel=wormSm(.05,-.55,ey),cre=Math.min(1,crest*1.6),vr=1+.07*Math.sin(u*3.1+ph*2.3),gd=Math.min(.85,gro*ff*.8);
      var r0=cS.r*(1-cre)+cP.r*cre,g0=cS.g*(1-cre)+cP.g*cre,b1=cS.b*(1-cre)+cP.b*cre;
      r0+=(cB.r-r0)*bel;g0+=(cB.g-g0)*bel;b1+=(cB.b-b1)*bel;
      r0+=(cD.r-r0)*gd;g0+=(cD.g-g0)*gd;b1+=(cD.b-b1)*gd;
      if(u<.5){var lp=1-u*2;r0+=(cL.r-r0)*lp*.8;g0+=(cL.g-g0)*lp*.8;b1+=(cL.b-b1)*lp*.8;}
      C[vi]=r0*vr;C[vi+1]=g0*vr;C[vi+2]=b1*vr;
    }
  }
  // místa, kde osa těla protíná terén (sypající se písek)
  for(j=0;j<N-1&&cr.length<4;j++)if((at[j]>0)!==(at[j+1]>0))cr.push(j);
  // laloky tlamy v rámu prvního prstence
  var Rf=rad[0],fwx=-tx[0],fwy=-ty[0],fwz=-tz[0],nx0=WV.n0[0],ny0=WV.n0[1],nz0=WV.n0[2],bx0=WV.b0[0],by0=WV.b0[1],bz0=WV.b0[2];
  var al=WV.open*1.05,ca=Math.cos(al),sa=Math.sin(al),Lm=Rf*.95,vb0=N*RS;
  for(l=0;l<WORMLOB;l++){
    var phk=(l+.5)*6.2832/WORMLOB;
    for(t=0;t<=LT;t++){
      var tt=t/LT,hw=.8*(1-.38*tt),rc=Rf*Math.cos(tt*1.45),fc=Lm*Math.sin(tt*1.4),dr=rc-Rf,r2=Rf+dr*ca+fc*sa,f2=-dr*sa+fc*ca;
      for(a=0;a<=LA;a++){
        var aa=a/LA*2-1,ph2=phk+aa*hw,c2=Math.cos(ph2),s2=Math.sin(ph2),keel=(1-aa*aa)*Math.sin(tt*3.1416)*.5;
        var ex2=c2*nx0+s2*bx0,ey2=c2*ny0+s2*by0,ez2=c2*nz0+s2*bz0,vi2=(vb0+l*(LT+1)*(LA+1)+t*(LA+1)+a)*3,rv2=r2+keel;
        var wx2=ax[0]+ex2*rv2+fwx*f2,wy2=ay[0]+ey2*rv2+fwy*f2,wz2=az[0]+ez2*rv2+fwz*f2;
        P[vi2]=wx2;P[vi2+1]=wy2;P[vi2+2]=wz2;
        var ai2=(vb0+l*(LT+1)*(LA+1)+t*(LA+1)+a)*2;AT[ai2]=wy2-H(wx2,wz2);AT[ai2+1]=0;
        var rib=.5+.5*Math.cos(aa*6.2832*1.5),lw=1-tt*.3,cm=.55+.45*rib,ed=Math.abs(aa)>.85?.5:0;
        C[vi2]=(cP.r*(1-cm*.5)+cS.r*cm*.5)*lw*(1-ed)+cL.r*ed;C[vi2+1]=(cP.g*(1-cm*.5)+cS.g*cm*.5)*lw*(1-ed)+cL.g*ed;C[vi2+2]=(cP.b*(1-cm*.5)+cS.b*cm*.5)*lw*(1-ed)+cL.b*ed;
      }
    }
  }
  geo.computeVertexNormals();
  geo.attributes.position.needsUpdate=geo.attributes.normal.needsUpdate=geo.attributes.color.needsUpdate=geo.attributes.aWT.needsUpdate=true;
  // zuby: tři řady uvnitř ústí, vidět jen při otevřené tlamě
  var tm=WV.teeth;tm.visible=WV.open>.12;
  if(tm.visible){
    var m4=WV.m4||(WV.m4=new THREE.Matrix4()),vX=WV.vX||(WV.vX=new THREE.Vector3()),vY=WV.vY||(WV.vY=new THREE.Vector3()),vZ=WV.vZ||(WV.vZ=new THREE.Vector3()),vP=WV.vP||(WV.vP=new THREE.Vector3()),ix=0;
    for(var r=0;r<WTOOTH.length;r++){
      var row=WTOOTH[r];
      for(var q=0;q<row[0];q++){
        var ph3=(q+.5*(r%2))*6.2832/row[0],c3=Math.cos(ph3),s3=Math.sin(ph3),ex3=c3*nx0+s3*bx0,ey3=c3*ny0+s3*by0,ez3=c3*nz0+s3*bz0;
        var rho=Rf*row[1],dep=row[2],tsz=(.85+.3*((q*7+r*3)%5)/4)*(1.15-r*.18)*(.55+.45*WV.open);
        vP.set(ax[0]-fwx*dep+ex3*rho,ay[0]-fwy*dep+ey3*rho,az[0]-fwz*dep+ez3*rho);
        vY.set(fwx*row[3]*1.4-ex3*.55,fwy*row[3]*1.4-ey3*.55,fwz*row[3]*1.4-ez3*.55).normalize();
        vX.set(ex3,ey3,ez3);vZ.crossVectors(vX,vY).normalize();vX.crossVectors(vY,vZ).normalize();
        m4.makeBasis(vX,vY,vZ);m4.scale(vZ.set(tsz,tsz,tsz));m4.setPosition(vP);tm.setMatrixAt(ix++,m4);
      }
    }
    tm.instanceMatrix.needsUpdate=true;
  }
  // písek sypající se v místech, kde tělo vystupuje ze země (jen vizuál: Math.random, stávající částice SMK)
  for(i=0;i<cr.length;i++){
    j=cr[i];var qx=ax[j],qz=az[j],rq=rad[j];
    if(!visNow(qx,qz))continue;
    var nn=Math.floor(dt*34+Math.random());
    for(var m=0;m<nn;m++){var a2=Math.random()*6.28,rd2=rq*(.9+Math.random()*.5),xx=qx+Math.cos(a2)*rd2,zz=qz+Math.sin(a2)*rd2;SMK.add(xx,H(xx,zz)+.4,zz,Math.cos(a2)*2.6,1+Math.random()*2.6,Math.sin(a2)*2.6,1.7,3,8,.38,.84,.70,.50,.74,.6,.44,0,1);}
  }
}
function farFromHQ(x,z,R){for(var i=0;i<ents.length;i++){var e=ents[i];if(!e.dead&&e.type==='hq'&&Math.hypot(e.x-x,e.z-z)<R)return false;}return true;}
function wormUpdate(dt){
  var i,e;wormFx(dt);
  if(!worm.on&&worm.warn<=0){
    nextWorm-=dt;
    if(nextWorm<=0){
      var pool=ents.filter(function(x){return !x.dead&&!x.b&&!x.def.air&&x.team!==NEUT&&farFromHQ(x.x,x.z,320);});
      if(!pool.length){nextWorm=15;return;}
      var c=pool[Math.floor(SRND()*pool.length)];
      worm.tx=c.x+(SRND()-.5)*30;worm.tz=c.z+(SRND()-.5)*30;worm.warn=8;
      worm.ring.visible=true;worm.ring.position.set(worm.tx,H(worm.tx,worm.tz)+1,worm.tz);
      msg('⚠ Zem se chvěje! Červ se vynoří u červeného kruhu – ujížděj!',5000);auWorm(false);voiceEvt('worm');
    }
  }
  if(worm.warn>0){
    worm.warn-=dt;shake=Math.max(shake,worm.warn<3?.2:.06);
    var sc=1+.15*Math.sin(anim*8);worm.ring.scale.setScalar(sc);worm.ring.material.opacity=.45+.3*Math.sin(anim*8);
    if(worm.warn<=0){
      worm.ring.visible=false;worm.on=true;worm.life=20;worm.grp.visible=true;worm.eaten=0;
      for(i=0;i<worm.segs.length;i++){worm.segs[i].x=worm.tx;worm.segs[i].z=worm.tz;}
      worm.hx=worm.tx;worm.hz=worm.tz;worm.age=0;
      boom(worm.tx,worm.tz,2,22,0xd9b27c);
    }
  }
  if(worm.on){
    worm.life-=dt;worm.age+=dt;
    var best=null,bd=1e9;
    for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||e.b||e.def.air||e.team===NEUT||!farFromHQ(e.x,e.z,220))continue;var d=Math.hypot(e.x-worm.hx,e.z-worm.hz);if(d<bd){bd=d;best=e;}}
    if(best&&bd<300){
      var dx=best.x-worm.hx,dz=best.z-worm.hz,dd=Math.hypot(dx,dz)||1;
      worm.hx+=dx/dd*8.5*dt;worm.hz+=dz/dd*8.5*dt;worm.face=Math.atan2(dx,dz);
    }
    worm.hx=cl(worm.hx,-HALF+20,HALF-20);worm.hz=cl(worm.hz,-HALF+20,HALF-20);
    for(i=0;i<ents.length;i++){
      e=ents[i];if(e.dead)continue;
      var dist2=Math.hypot(e.x-worm.hx,e.z-worm.hz);
      if(!e.b&&!e.def.air&&e.team!==NEUT&&dist2<7+e.r){kill(e);worm.eaten++;}
      else if(e.b&&e.prog>=1&&dist2<8+e.r)damage(e,40*dt,null);
    }
    {areaDamage(worm.hx,worm.hz,9,90*dt);
    }
    var s0=worm.segs[0];s0.x=worm.hx;s0.z=worm.hz;
    for(i=1;i<worm.segs.length;i++){
      var a=worm.segs[i-1],b=worm.segs[i],vx=a.x-b.x,vz=a.z-b.z,vd=Math.hypot(vx,vz)||1,want=7;
      if(vd>want){b.x=a.x-vx/vd*want;b.z=a.z-vz/vd*want;}
    }
    WV.bd=best&&bd<300?bd:1e9;   // vzdálenost kořisti pro vizuál; samotný vizuál se kreslí jednou za snímek (wormVisFrame z game6Frame), simulaci nemění
    if(worm.life<=0){
      worm.on=false;worm.grp.visible=false;nextWorm=(110+SRND()*60)*wormK;
      msg(worm.eaten?'Červ zalezl zpět pod zem. Sežral '+worm.eaten+' jednotek.':'Červ zalezl zpět pod zem.',3500);
    }
  }
}

// ---------- AI ----------
function foeBase(t){var bd=1e9,r=BASEP[0];for(var k=0;k<=NEN;k++){if(k===t||(k>0&&DEAD[k]))continue;var d=Math.hypot(BASEP[k][0]-BASEP[t][0],BASEP[k][1]-BASEP[t][1]);if(d<bd){bd=d;r=BASEP[k];}}return r;}
var DEAD=[false,false,false];
function aiTrain(b,type){resPay(AIT,type);b.queue.push({type:type,t:0});}
function areaFree(x,z,r){
  var i0=Math.floor((x-r+HALF)/CS),i1=Math.floor((x+r+HALF)/CS),j0=Math.floor((z-r+HALF)/CS),j1=Math.floor((z+r+HALF)/CS),mn=1e9,mx=-1e9;
  for(var j=j0;j<=j1;j++)for(var i=i0;i<=i1;i++){
    var cx=i*CS-HALF+CS/2,cz=j*CS-HALF+CS/2;if(Math.hypot(cx-x,cz-z)>r)continue;
    if(!walkC(i,j))return false;var h=H(cx,cz);mn=Math.min(mn,h);mx=Math.max(mx,h);
  }
  return mx-mn<Math.max(3,r*.35);
}
// ---------- suroviny: voda a palivo (fáze 6) ----------
var RES_Y=2,RES_NEAR=60;
function resShort(team,type){var d=DEF[type];if(credits[team]<(d.cost||0))return 'cukru';if(d.w&&water[team]<d.w)return 'vody';if(d.f&&fuel[team]<d.f)return 'paliva';return '';}
function canPay(team,type,extra){var d=DEF[type],c=(d.cost||0)+(extra||0);return credits[team]>=c&&water[team]>=(d.w||0)&&fuel[team]>=(d.f||0);}
function resPay(team,type){var d=DEF[type];credits[team]-=d.cost||0;water[team]-=d.w||0;fuel[team]-=d.f||0;}
function resDeny(team,type){var s=resShort(team,type);if(!s)return false;msg('Nedostatek '+s,1500);auChime('deny');if(team===ME)voiceEvt('short_'+s);return true;}
function costText(type){var d=DEF[type],a=[];if(d.cost)a.push(d.cost+' cukru');if(d.w)a.push(d.w+' vody');if(d.f)a.push(d.f+' paliva');return a.join(', ');}
var RESC={src:null,water:[],indus:[],flow:[]};
function resInit(){
  if(RESC.src===MAPD)return;
  RESC.src=MAPD;RESC.water=[];RESC.indus=[];RESC.flow=[];
  MAPD.a.forEach(function(a){if(a[0]!=='water'&&a[0]!=='indus')return;var rs=ringsOf(a);RESC[a[0]].push({rs:rs,b:bboxR(rs),cl:true});});
  MAPD.w.forEach(function(w){if(!w[0])return;var p=pts(w[1],1);RESC.flow.push({rs:[p],b:bbox(p),cl:false});});
}
function segD2(x,z,ax,az,bx,bz){var dx=bx-ax,dz=bz-az,l=dx*dx+dz*dz,t=l>0?((x-ax)*dx+(z-az)*dz)/l:0;t=t<0?0:(t>1?1:t);var px=ax+dx*t-x,pz=az+dz*t-z;return px*px+pz*pz;}
function nearList(x,z,L,R,inside){
  var R2=R*R;
  for(var i=0;i<L.length;i++){
    var it=L[i],b=it.b;if(x<b[0]-R||x>b[2]+R||z<b[1]-R||z>b[3]+R)continue;
    if(inside&&it.cl&&pipR(x,z,it.rs))return true;
    for(var r=0;r<it.rs.length;r++){var p=it.rs[r],n=p.length;for(var k=0;k<n-1+(it.cl?1:0);k++){var a=p[k],c=p[(k+1)%n];if(segD2(x,z,a[0],a[1],c[0],c[1])<=R2)return true;}}
  }
  return false;
}
// výkon čerpadla / skladu na daném místě: 1 plný, .5 poloviční
function resYieldAt(type,x,z){
  resInit();
  if(type==='pump')return (nearList(x,z,RESC.water,RES_NEAR,true)||nearList(x,z,RESC.flow,RES_NEAR,false))?1:.5;
  if(type==='depot')return nearList(x,z,RESC.indus,RES_NEAR,true)?1:.5;
  return 0;
}
// ---------- zdroje vody a benzínu (kampaň, etapa 4): místa s vlastníkem ----------
// Platí jen v hrách s RULES.res2 (nové hry v rychlé bitvě i kampani); uložená hra bez příznaku res2 jede po staru (výkon 1 / 0,5 podle okolí, resYieldAt).
// RSRC = [{k:'w'|'f', x, z, r (zóna pro pumpu / sklad), src, name, owner (-1 nikdo), who (kdo zabírá), cap (0–100), contest}].
// Vznik: rsGen v newGame, deterministicky z mapy (RESC) a základen (žádné SRND): 4 + 4 zdroje (se 2 soupeři 5 + 5), ne blíž než RS_BASE k základnám,
// každý tým má po jednom vodním a benzínovém zdroji do RS_NEAR (férový start), zbytek rovnoměrně (nejvzdálenější výběr).
// Zabírání jako sektory (rsSim každých 0,5 s ze sectorUpdate, stejná rychlost), vlastnictví ve stateHash a v save (rs, res2).
// Výnos: pumpa / sklad do r od zdroje, který tým drží = 1, jinak RES_EMERG (nouzová studna). Nedostatek (zásoba pod 1): rsDry.
var lastRsK='',RSQUIET=false,RULES={res2:false},RES_EMERG=.25,RSRC=[],RS_R=110,RS_CAPR=60,RS_NEAR=900,RS_BASE=400,RSCAND=null,RSDRY=[[0,0],[0,0],[0,0]],RSVIS=null,RSCOL=null;
function rsDry(t,k){return RULES.res2&&t>=0&&t<3&&(k==='f'?fuel[t]:water[t])<1;}
function rsSecName(x,z){var s=SECT?sectorAt(x,z):-1;return s>=0&&SECTORS[s]?SECTORS[s].name:'jižní Praha';}
// kandidátní místa (jen z mapy, mezi hrami na stejném výseku se nemění): pevná zem u vody / průmyslu, kde by pumpa / sklad dával plný výkon i podle starého pravidla.
// Volá se jen přes rsSetup, kdy je NAV statická (NAV0, před zřícením budov) a DYN prázdná (budovy hráčů jsou dočasně odebrané), takže cache nezávisí na stavu hry.
function rsCand(){
  if(RSCAND&&RSCAND.src===MAPD)return RSCAND;
  resInit();
  var out={src:MAPD,w:[],f:[]},M=HALF-180;
  function scan(L,kind,src){
    var seen={};
    L.forEach(function(it){it.rs.forEach(function(p){
      var acc=1e9;
      for(var k=0;k<p.length;k++){
        if(k>0)acc+=Math.hypot(p[k][0]-p[k-1][0],p[k][1]-p[k-1][1]);
        if(acc<120)continue;acc=0;
        var x=p[k][0],z=p[k][1];if(Math.abs(x)>M||Math.abs(z)>M)continue;
        var key=Math.floor(x/150)+','+Math.floor(z/150);if(seen[key])continue;seen[key]=1;
        var q=findFree(x,z,12,140);
        if(Math.abs(q[0])>M||Math.abs(q[1])>M||!areaFree(q[0],q[1],12))continue;
        if(resYieldAt(kind==='w'?'pump':'depot',q[0],q[1])<1)continue;
        out[kind].push({x:q[0],z:q[1],src:src});
      }
    });});
  }
  scan(RESC.water,'w','water');scan(RESC.flow,'w','flow');scan(RESC.indus,'f','indus');
  RSCAND=out;return out;
}
// náhradní zdroj, když u základny žádná voda / průmysl není (férový start): studna / benzinka 560–740 m od základny
function rsSynth(kind,B,t,farB,sepOk){
  var a0=Math.atan2(-B[t][1],-B[t][0])+(kind==='f'?1.2:-1.2);
  for(var k=0;k<24;k++){var a=a0+(k%2?1:-1)*Math.floor((k+1)/2)*.45,rr=560+(k%3)*90,x=B[t][0]+Math.cos(a)*rr,z=B[t][1]+Math.sin(a)*rr;
    if(Math.abs(x)>HALF-200||Math.abs(z)>HALF-200)continue;
    var q=findFree(x,z,12,100);
    if(!areaFree(q[0],q[1],12)||!farB(q[0],q[1])||!sepOk(q[0],q[1],kind)||Math.hypot(q[0]-B[t][0],q[1]-B[t][1])>RS_NEAR)continue;
    return {x:q[0],z:q[1],src:'synth'};}
  return null;
}
function rsGen(){
  RSRC=[];
  if(RULES.res2){
    var C=rsCand(),nb=NEN>1?3:2,nPer=NEN>1?5:4,B=[],t;
    for(t=0;t<nb;t++)B.push(BASEP[t]);
    var dB=function(x,z,i){return Math.hypot(x-B[i][0],z-B[i][1]);};
    var farB=function(x,z){for(var i=0;i<nb;i++)if(dB(x,z,i)<RS_BASE)return false;return true;};
    var sepOk=function(x,z,kind){for(var i=0;i<RSRC.length;i++){var R=RSRC[i];if(Math.hypot(R.x-x,R.z-z)<(R.k===kind?350:2*RS_CAPR+20))return false;}return true;};
    var add=function(kind,c){RSRC.push({k:kind,x:c.x,z:c.z,r:RS_R,src:c.src,name:'',owner:-1,who:-1,cap:0,contest:0});};
    ['w','f'].forEach(function(kind){
      var L=C[kind].filter(function(c){return farB(c.x,c.z);}),i,n0=RSRC.length;
      for(t=0;t<nb;t++){   // férový start: nejbližší dosažitelný zdroj do RS_NEAR, blíž vlastní základně než cizí
        var cand=[];
        for(i=0;i<L.length;i++){var c=L[i],d=dB(c.x,c.z,t),ok=d<=RS_NEAR&&sepOk(c.x,c.z,kind);
          for(var u=0;u<nb&&ok;u++)if(u!==t&&dB(c.x,c.z,u)<d+150)ok=false;
          if(ok)cand.push([d,i]);}
        cand.sort(function(p,q){return p[0]-q[0]||p[1]-q[1];});
        var best=null;
        for(i=0;i<cand.length&&i<4&&!best;i++){var cc=L[cand[i][1]],pth=findPath(B[t][0],B[t][1],cc.x,cc.z,true,120000);if(pth&&pth.found)best=cc;}
        if(!best)best=rsSynth(kind,B,t,farB,sepOk);
        if(best)add(kind,best);
      }
      while(RSRC.length-n0<nPer){var bb=null,bs=-1;   // zbytek rovnoměrně: nejdál od už vybraných zdrojů stejného druhu
        for(i=0;i<L.length;i++){var c2=L[i];if(!sepOk(c2.x,c2.z,kind))continue;var m=1e9;for(var j=n0;j<RSRC.length;j++)m=Math.min(m,Math.hypot(RSRC[j].x-c2.x,RSRC[j].z-c2.z));if(m>bs){bs=m;bb=c2;}}
        if(!bb)break;add(kind,bb);}
    });
    RSRC.forEach(function(R){var base=R.k==='w'?(R.src==='flow'?'Čerpadlo':(R.src==='water'?'Vodárna':'Studna')):(R.src==='indus'?'Sklad PHM':'Benzinka'),sn=rsSecName(R.x,R.z),nm=base+' – '+sn,k=2;
      while(RSRC.some(function(Q){return Q!==R&&Q.name===nm;}))nm=base+' – '+sn+' '+['II','III','IV','V'][Math.min(3,(k++)-2)];R.name=nm;});
  }
  rsVisBuild();
}
// pevné zdroje mise (start.rs: [{k:'w'|'f', x, z (celá mapa), name}]): přesně na daném místě, jen mírně posunuté na pevnou zem
function rsFixed(L){
  RSRC=[];
  L.forEach(function(q){var x=cl(misLX(q.x,q.z),-HALF+60,HALF-60),z=cl(misLZ(q.x,q.z),-HALF+60,HALF-60),f=walkable(x,z)?[x,z]:findFree(x,z,6,60);
    RSRC.push({k:q.k,x:f[0],z:f[1],r:RS_R,src:'mis',name:typeof q.name==='string'&&q.name?q.name.slice(0,40):((q.k==='w'?'Vodárna':'Sklad PHM')+' – '+rsSecName(f[0],f[1])),owner:-1,who:-1,cap:0,contest:0});});
}
// vytvoří zdroje pro nově začatou / načtenou hru podle skutečných základen (po misApply / po obnovení BASEP ze save).
// Budovy dočasně zmizí z DYN (areaFree, findPath), aby výběr nezávisel na tom, co už stojí, a cache kandidátů zůstala čistá.
function rsSetup(){
  if(!RULES.res2){RSRC=[];rsVisBuild();return;}
  var S=MISSEL&&MISSEL.start,i;
  for(i=0;i<ents.length;i++)if(ents[i].b&&!ents[i].dead)markDyn(ents[i],-1);
  if(S&&Array.isArray(S.rs)&&S.rs.length){rsFixed(S.rs);rsVisBuild();}else rsGen();
  for(i=0;i<ents.length;i++)if(ents[i].b&&!ents[i].dead)markDyn(ents[i],1);
}
// save: rs = [[owner, cap, who, k, x, z, r, name]]; load je ověří (bez poloh = starší save → rsSetup)
function rsSave(){return RSRC.map(function(R){return [R.owner,R.cap,R.who,R.k,+R.x.toFixed(1),+R.z.toFixed(1),R.r,R.name];});}
function rsRestore(a){
  var tm=function(v){return v===-1||v===0||v===1||v===2;},L=[];
  if(!Array.isArray(a)||!a.length||a.length>16)return false;
  for(var i=0;i<a.length;i++){var q=a[i];
    if(!Array.isArray(q)||!tm(q[0])||!isNum(q[1])||!tm(q[2])||(q[3]!=='w'&&q[3]!=='f')||!isNum(q[4])||!isNum(q[5])||Math.abs(q[4])>HALF||Math.abs(q[5])>HALF||!isNum(q[6])||q[6]<30||q[6]>300||typeof q[7]!=='string'||q[7].length>60)return false;
    L.push({k:q[3],x:q[4],z:q[5],r:q[6],src:'save',name:q[7],owner:q[0],who:q[2],cap:Math.max(0,Math.min(100,q[1])),contest:0});}
  RSRC=L;rsVisBuild();return true;
}
// zdroj druhu k, v jehož zóně (r) leží bod; -1 = žádný (zóny stejného druhu se nepřekrývají)
function rsNear(k,x,z){for(var i=0;i<RSRC.length;i++){var R=RSRC[i];if(R.k===k&&Math.abs(R.x-x)<=R.r&&Math.abs(R.z-z)<=R.r&&Math.hypot(R.x-x,R.z-z)<=R.r)return i;}return -1;}
function rsYield(team,type,x,z){var i=rsNear(type==='pump'?'w':'f',x,z);return i>=0&&RSRC[i].owner===team?1:RES_EMERG;}
// aktuální výkon pumpy / skladu (index zdroje se spočítá jednou, poloha budovy se nemění)
function rsYieldE(e){if(e.rsi===undefined)e.rsi=rsNear(e.type==='pump'?'w':'f',e.x,e.z);return e.rsi>=0&&RSRC[e.rsi]&&RSRC[e.rsi].owner===e.team?1:RES_EMERG;}
function rsSim(step){
  var changed=false,rate=100/24,i,j,e,R;
  for(i=0;i<RSRC.length;i++){R=RSRC[i];
    var n0=0,n1=0,n2=0,old=R.owner;
    for(j=0;j<ents.length;j++){e=ents[j];if(e.dead||e.b||e.def.air||e.team<0||e.team>2)continue;if(Math.abs(e.x-R.x)>RS_CAPR||Math.abs(e.z-R.z)>RS_CAPR)continue;
      if(Math.hypot(e.x-R.x,e.z-R.z)<=RS_CAPR){if(e.team===0)n0++;else if(e.team===1)n1++;else n2++;}}
    var pres=(n0?1:0)+(n1?1:0)+(n2?1:0);R.contest=pres>=2?1:0;
    if(pres===1){var t=n0?0:(n1?1:2),k=Math.min(3,n0+n1+n2);
      if(R.who===t||R.cap<=0){R.who=t;R.cap=Math.min(100,R.cap+rate*k*step);}
      else{R.cap=Math.max(0,R.cap-rate*k*step);if(R.cap<=0){R.owner=-1;R.who=t;}}}
    else if(!pres){if(R.owner>=0&&R.who===R.owner)R.cap=Math.min(100,R.cap+rate*.5*step);else if(R.owner<0)R.cap=Math.max(0,R.cap-rate*.5*step);}
    if(R.cap>=100&&R.who>=0)R.owner=R.who;
    if(R.owner!==old){changed=true;
      if(R.owner===ME){auChime('capture');msg((R.k==='w'?'💧 ':'⛽ ')+'Zabrali jsme zdroj '+R.name+'. '+(R.k==='w'?'Čerpací stanice':'Palivové sklady')+' u něj jedou naplno.',3500);}
      else if(old===ME){auChime('lost');msg('⚠ Ztratili jsme zdroj '+R.name,3500);}}
  }
  if(changed)rsPaint();
  for(var tm=0;tm<3;tm++){   // nedostatek: jedna hláška při každém vyschnutí (jen pohled ME)
    var df=rsDry(tm,'f'),dw=rsDry(tm,'w');
    var nf=df&&!RSDRY[tm][1],nw=dw&&!RSDRY[tm][0];
    if(tm===ME&&nf&&nw){msg('⚠ Došel benzín i voda: vozidla zpomalí a nejdou vyrábět, pěchota slábne. Zaber zdroje nebo postav sklad a pumpu.',6000);voiceEvt('dry_wf');}
    else if(tm===ME&&nf){msg('⚠ Došel benzín: vozidla a letectvo jedou pomaleji a výroba vozidel stojí. Zaber benzínový zdroj nebo postav Palivový sklad.',6000);voiceEvt('dry_f');}
    else if(tm===ME&&nw){msg('⚠ Došla voda: pěchota je pomalejší a slabší. Zaber vodní zdroj nebo postav Čerpací stanici.',6000);voiceEvt('dry_w');}
    RSDRY[tm][0]=dw?1:0;RSDRY[tm][1]=df?1:0;
  }
}
// ---- zobrazení zdrojů: kruhy na zemi (jeden sloučený mesh, barva vlastníka), zóny pro stavbu (jen při stavbě pumpy / skladu), ikony v překryvu a na minimapě
var RSKC={w:'#4aa8ff',f:'#ff9a2a'};
function rsRingGeo(list,R,w,cols){
  var P=[],C=[],idx=[],n=56;
  list.forEach(function(Q,qi){var b=P.length/3,c0=cols[qi];
    for(var i=0;i<=n;i++){var a=i/n*Math.PI*2,c=Math.cos(a),s=Math.sin(a),x0=Q.x+c*(R-w/2),z0=Q.z+s*(R-w/2),x1=Q.x+c*(R+w/2),z1=Q.z+s*(R+w/2);
      P.push(x0,H(x0,z0)+.7,z0,x1,H(x1,z1)+.7,z1);C.push(c0.r,c0.g,c0.b,c0.r,c0.g,c0.b);
      if(i>0){var k=b+(i-1)*2;idx.push(k,k+2,k+1,k+1,k+2,k+3);}}});
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('color',new THREE.Float32BufferAttribute(C,3));g.setIndex(idx);
  var m=new THREE.Mesh(g,new THREE.MeshBasicMaterial({vertexColors:true,transparent:true,opacity:.7,depthWrite:false,side:THREE.DoubleSide,forceSinglePass:true}));m.renderOrder=3;m.frustumCulled=false;scene.add(m);return m;
}
function rsVisBuild(){
  if(typeof envReset==='function')envReset();   // podrost a skály: bezpečná zóna i kolem zdrojů (čistě vizuální)
  if(RSVIS){RSVIS.forEach(function(m){if(!m)return;scene.remove(m);m.geometry.dispose();m.material.dispose();});RSVIS=null;}
  if(!RSRC.length)return;
  if(!RSCOL)RSCOL=new THREE.Color();
  var cols=RSRC.map(function(){return new THREE.Color(0xf0e8d8);});
  var zone=function(k){var L=RSRC.filter(function(R){return R.k===k;});if(!L.length)return null;var cz=L.map(function(){return new THREE.Color(k==='w'?0x4aa8ff:0xff9a2a);});var m=rsRingGeo(L,RS_R,3.2,cz);m.visible=false;m.material.opacity=.85;return m;};
  RSVIS=[rsRingGeo(RSRC,RS_CAPR,2.2,cols),zone('w'),zone('f')];
  rsPaint();
}
function rsPaint(){
  if(!RSVIS||!RSVIS[0])return;
  var a=RSVIS[0].geometry.attributes.color,per=a.count/RSRC.length;
  RSRC.forEach(function(R,i){RSCOL.setHex(R.owner<0?0xf0e8d8:TC[R.owner]);for(var k=0;k<per;k++)a.setXYZ(i*per+k,RSCOL.r,RSCOL.g,RSCOL.b);});
  a.needsUpdate=true;
}
// zóny pro stavbu: vidět jen s pumpou / skladem v ruce (po snímku, jen vizuál)
function rsZoneFrame(){
  if(!RSVIS)return;var k=placing?(placing.type==='pump'?'w':(placing.type==='depot'?'f':'')):'';
  if(RSVIS[1])RSVIS[1].visible=k==='w';if(RSVIS[2])RSVIS[2].visible=k==='f';
}
function rsIcon(c,x,y,s,k,fill,edge){
  c.beginPath();
  if(k==='w'){c.moveTo(x,y-s);c.bezierCurveTo(x+s*.2,y-s*.5,x+s*.75,y-s*.1,x+s*.75,y+s*.3);c.arc(x,y+s*.3,s*.75,0,Math.PI,false);c.bezierCurveTo(x-s*.75,y-s*.1,x-s*.2,y-s*.5,x,y-s);}
  else{c.moveTo(x-s*.7,y-s*.45);c.lineTo(x-s*.35,y-s*.85);c.lineTo(x+s*.7,y-s*.85);c.lineTo(x+s*.7,y+s);c.lineTo(x-s*.7,y+s);c.closePath();c.moveTo(x+s*.05,y-s*.85);c.lineTo(x+s*.05,y-s*1.15);c.lineTo(x+s*.5,y-s*1.15);c.lineTo(x+s*.5,y-s*.85);}
  c.fillStyle=fill;c.fill();c.lineWidth=Math.max(1.5,s*.22);c.strokeStyle=edge;c.stroke();
  if(k==='f'){c.beginPath();c.moveTo(x-s*.4,y-s*.2);c.lineTo(x+s*.4,y+s*.6);c.moveTo(x+s*.4,y-s*.2);c.lineTo(x-s*.4,y+s*.6);c.lineWidth=Math.max(1,s*.15);c.stroke();}
}
function rsOverlay(W,Hh){
  for(var i=0;i<RSRC.length;i++){var R=RSRC[i],gy=H(R.x,R.z),s=toScreen(R.x,gy+12,R.z);if(s.z>1||s.x<-80||s.x>W+80||s.y<-40||s.y>Hh+40)continue;
    var fill=R.owner<0?'#f3e2bd':TCS[R.owner];
    octx.save();octx.shadowColor=RSKC[R.k];octx.shadowBlur=8;rsIcon(octx,s.x,s.y,10,R.k,fill,RSKC[R.k]);octx.restore();
    if(cam.dist<1500){octx.font='600 10px '+HFONT;octx.textAlign='center';octx.lineWidth=3;octx.strokeStyle='rgba(30,16,6,.8)';octx.fillStyle=R.k==='w'?'#cfe6ff':'#ffe0bd';
      octx.strokeText(R.name,s.x,s.y+24);octx.fillText(R.name,s.x,s.y+24);}
    if(R.who>=0&&R.cap>0&&(R.cap<100||R.owner!==R.who))segBar(s.x-30,s.y+29,60,R.cap/100,TCS[R.who]);
  }
}
function rsMini(c,S){
  for(var i=0;i<RSRC.length;i++){var R=RSRC[i];rsIcon(c,(R.x+HALF)/(2*HALF)*S,(R.z+HALF)/(2*HALF)*S,12,R.k,R.owner<0?'#f3e2bd':TCS[R.owner],R.k==='w'?'#1d5fa8':'#a85a10');}
}
function resRates(team){var w=0,f=0,k=!HUMAN[team]?DIFF[diff].inc:1;for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.team!==team||e.prog<1||!e.yld)continue;if(e.type==='pump')w+=e.yld*RES_Y*k;else f+=e.yld*RES_Y*k;}return [w,f];}
function hasBuiltN(team,type){var n=0;for(var i=0;i<ents.length;i++){var e=ents[i];if(!e.dead&&e.team===team&&e.type===type)n++;}return n;}
function hasBuilt(team,type){for(var i=0;i<ents.length;i++){var e=ents[i];if(!e.dead&&e.team===team&&e.type===type&&e.prog>=1)return true;}return false;}
function wkBanned(team,type){var d=DEF[type];return WKRULE==='pechota'&&!!HUMAN[team]&&type!=='harv'&&!!(d.veh||d.air);}   // týdenní výzva „Jen pěchota“: lidský tým nesmí vozidla ani letectvo (sběrač ano)
function reqOk(team,type){var d=DEF[type];if(misLocked(team,type))return false;if(WKRULE&&wkBanned(team,type))return false;if(type==='hero'){var HS=HERO[team];if(!HS||HS.rec)return false;}if(d.reqAir&&(!SECTORS.length||SECTORS[AIRS].owner!==team))return false;if(d.reqZone&&!zonHeld(team,d.reqZone))return false;var r=d.req;return (!r||hasBuilt(team,r))&&(!d.req2||hasBuilt(team,d.req2));}
function validSpot(team,type,x,z){
  var r=DEF[type].r,i;
  if(Math.abs(x)>HALF-60||Math.abs(z)>HALF-60)return false;
  if(!areaFree(x,z,r+2))return false;
  for(i=0;i<ents.length;i++){var e=ents[i];if(!e.dead&&!e.b&&Math.hypot(e.x-x,e.z-z)<e.r+r)return false;}
  for(i=0;i<fields.length;i++){var f=fields[i];if(Math.hypot(f.x-x,f.z-z)<f.r+r+6)return false;}
  if(HUMAN[team]&&!EXPS[team][fogIdx(x,z)])return false;
  if(type==='heliport')return sectorAt(x,z)===AIRS&&SECTORS[AIRS].owner===team;
  if(type==='airbase')return zonAirOk(team,x,z,r);   // jen uvnitř zóny Letiště Ruzyně, kterou tým drží (37-zony)
  if(sectorOwnerAt(x,z)===team)return true;
  if(RULES.res2&&(type==='pump'||type==='depot')){var ri=rsNear(type==='pump'?'w':'f',x,z);if(ri>=0&&RSRC[ri].owner===team)return true;}   // u drženého zdroje se smí stavět pumpa / sklad i mimo vlastní sektor
  for(i=0;i<ents.length;i++){var q=ents[i];if(!q.dead&&q.b&&q.team===team&&Math.hypot(q.x-x,q.z-z)<350)return true;}
  return false;
}
var AINS={};
// deterministické hledání místa pro čerpadlo / sklad: spirála od základny, přednost má plný výkon
function aiResSpot(type,hq,n){
  var best=null;
  if(RULES.res2){var k0=type==='pump'?'w':'f';for(var ri=0;ri<RSRC.length;ri++){var R=RSRC[ri];if(R.k!==k0||R.owner!==AIT)continue;var sp=rsSpotNear(type,R);if(sp)return sp;}}   // nové hry: u drženého zdroje (plný výkon)
  for(var k=0;k<160;k++){
    var a=(k+n*37)*2.39996,rr=45+k*2,x=hq.x+Math.cos(a)*rr,z=hq.z+Math.sin(a)*rr;
    if(!validSpot(AIT,type,x,z))continue;
    if(resYieldAt(type,x,z)>=1)return [x,z];
    if(!best)best=[x,z];
  }
  if(best)return best;
  // výsek bez vody a průmyslu: kamkoli u základny, výkon bude poloviční
  for(k=0;k<240;k++){var a2=(k+n*37)*2.39996,r2=30+k*1.3,x2=hq.x+Math.cos(a2)*r2,z2=hq.z+Math.sin(a2)*r2;if(validSpot(AIT,type,x2,z2))return [x2,z2];}
  return null;
}
function aiBuild(type,hq){
  if(!canPay(AIT,type))return false;
  if(type==='pump'||type==='depot'){var rs=aiResSpot(type,hq,hasBuiltN(AIT,type));if(!rs)return false;resPay(AIT,type);spawn(type,AIT,rs[0],rs[1],true);return true;}
  if(type==='heliport'){var SA=SECTORS[AIRS];for(var k2=0;k2<70;k2++){var a2=SRND()*6.283,r2=30+SRND()*260,x2=SA.x+Math.cos(a2)*r2,z2=SA.z+Math.sin(a2)*r2;if(validSpot(AIT,type,x2,z2)){resPay(AIT,type);spawn(type,AIT,x2,z2,true);return true;}}return false;}
  if(type==='airbase'){var ZR=zonById('ruzyne');if(!ZR)return false;for(var k3=0;k3<160;k3++){var a3=SRND()*6.283,r3=40+SRND()*(60+k3*3),x3=ZR.x+Math.cos(a3)*r3,z3=ZR.z+Math.sin(a3)*r3;if(validSpot(AIT,type,x3,z3)){resPay(AIT,type);spawn(type,AIT,x3,z3,true);return true;}}return false;}
  var cx=hq.x,cz=hq.z,fb=foeBase(AIT),ap=Math.atan2(fb[1]-hq.z,fb[0]-hq.x);
  if(type==='refinery'){var f=null,bd=1e9;fields.forEach(function(fl){var d=Math.hypot(fl.x-hq.x,fl.z-hq.z);if(fl.amt>0&&d<bd&&d<600){bd=d;f=fl;}});if(f){cx=(hq.x+f.x)/2;cz=(hq.z+f.z)/2;}}
  for(var k=0;k<50;k++){
    var a=SRND()*6.283,rr=(type==='refinery'?10:50)+SRND()*130;
    if(type==='mg'||type==='rturret'||type==='aa'){a=ap+(SRND()-.5)*1.8;rr=70+SRND()*120;}
    var x=cx+Math.cos(a)*rr,z=cz+Math.sin(a)*rr;
    if(validSpot(AIT,type,x,z)){resPay(AIT,type);spawn(type,AIT,x,z,true);return true;}
  }
  return false;
}
// místo pro pumpu / sklad v zóně zdroje R (spirála od středu, deterministicky)
function rsSpotNear(type,R){
  for(var k=0;k<70;k++){var a=k*2.39996,rr=14+k*1.3,x=R.x+Math.cos(a)*rr,z=R.z+Math.sin(a)*rr;
    if(rr>R.r-DEF[type].r-2)break;
    if(validSpot(AIT,type,x,z))return [x,z];}
  return null;
}
// AI a zdroje (RULES.res2): nečinné jednotky jdou zabrat nejbližší zdroj, který AI nedrží (přednost má druh, kterého má málo),
// u drženého zdroje bez pumpy / skladu ho postaví, a bez benzínu / vody bez jediné pumpy / skladu postaví nouzový (vyleze z nedostatku).
function aiRes(fight,hq,mine,cnt){
  if(!RULES.res2||!RSRC.length)return;
  var lowW=water[AIT]<60,lowF=fuel[AIT]<60,best=-1,bs=1e9,i,R;
  for(i=0;i<RSRC.length;i++){R=RSRC[i];if(R.owner===AIT&&R.cap>=100)continue;
    var sc=Math.hypot(R.x-hq.x,R.z-hq.z)+(R.owner>=0&&R.owner!==AIT?350:0)-((R.k==='w'?lowW:lowF)?300:0);
    if(sc<bs){bs=sc;best=i;}}
  if(best>=0){R=RSRC[best];
    var near=0,go=0,want=R.owner>=0&&R.owner!==AIT?5:2;   // cizí zdroj: větší oddíl
    for(i=0;i<fight.length;i++){var u=fight[i];if(u.def.air)continue;if(Math.hypot(u.x-R.x,u.z-R.z)<RS_CAPR)near++;else if(u.order&&Math.hypot(u.order.x-R.x,u.order.z-R.z)<40)go++;}
    if(near+go<want){
      var idle=fight.filter(function(q){return !q.def.air&&!q.order&&!q.target;});
      idle.sort(function(p,q){return Math.hypot(p.x-R.x,p.z-R.z)-Math.hypot(q.x-R.x,q.z-R.z)||p.id-q.id;});
      for(i=0;i<idle.length&&near+go<want;i++){idle[i].order={type:'amove',x:R.x,z:R.z};go++;}
    }
  }
  for(i=0;i<RSRC.length;i++){R=RSRC[i];if(R.owner!==AIT)continue;var ty=R.k==='w'?'pump':'depot';
    if((cnt[ty]||0)>=5||AINS[AIT+ty+'r']>time||!canPay(AIT,ty,60))continue;
    var rr=R,has=mine.some(function(e){return e.type===ty&&Math.hypot(e.x-rr.x,e.z-rr.z)<=rr.r;});
    if(has)continue;
    var sp=rsSpotNear(ty,R);
    if(!sp){AINS[AIT+ty+'r']=time+30;continue;}
    resPay(AIT,ty);spawn(ty,AIT,sp[0],sp[1],true);cnt[ty]=(cnt[ty]||0)+1;break;
  }
  if(fuel[AIT]<DEF.scout.f+3&&!cnt.depot&&canPay(AIT,'depot')&&!(AINS[AIT+'depot']>time)){if(!aiBuild('depot',hq))AINS[AIT+'depot']=time+20;}
  if(water[AIT]<DEF.soldier.w+3&&!cnt.pump&&canPay(AIT,'pump')&&!(AINS[AIT+'pump']>time)){if(!aiBuild('pump',hq))AINS[AIT+'pump']=time+20;}
}
var AIRESV={refinery:1,power:1,factory:1,radar:1,repair:1,dorm:1};   // na tyto stavby AI odkládá cukr (věže a silo ne)
var AIORDER=[['barracks',0],['refinery',40],['power',70],['factory',110],['mg',140],['pump',150],['depot',160],['dorm',180],['mg',210],['radar',270],['pump',300],['rturret',330],['depot',340],['power',360],['repair',380],['barracks',430],['rturret',480],['dorm',500],['mg',540],['factory',620],['rturret',700],['power',760],['silo',900]];
function aiTick(){
  var hq=null,i,e,cnt={},mine=[];
  for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||e.team!==AIT)continue;mine.push(e);cnt[e.type]=(cnt[e.type]||0)+1;if(e.type==='hq')hq=e;if(e.b&&e.queue)for(var qi=0;qi<e.queue.length;qi++){var qt=e.queue[qi].type;if(qt==='mech'||qt==='medic')cnt[qt]=(cnt[qt]||0)+1;}}
  if(!hq)return;
  aiVision(mine);   // co AI teď vidí a které budovy soupeře zná (velitel AI)
  var army=mine.filter(function(m){return !m.b&&m.type!=='harv'&&!m.def.airx&&!(m.retreat&&time<m.retreat);}),pop=mine.filter(function(m){return !m.b;}).length;
  var harv=cnt.harv||0,want=time>240?6:4;
  var drops=mine.filter(function(m){return (m.type==='hq'||m.type==='refinery')&&m.prog>=1;});
  if(harv<want&&credits[AIT]>=100&&pop<popCap(AIT)){var d0=drops.sort(function(a,b){return a.queue.length-b.queue.length;})[0];if(d0&&d0.queue.length<1)aiTrain(d0,'harv');}
  // stavby podle pořadí
  var need={};
  for(i=0;i<AIORDER.length;i++){if(AIORDER[i][1]>time)break;need[AIORDER[i][0]]=(need[AIORDER[i][0]]||0)+1;}
  var resv=0; // cukr odložený na čerpadlo / sklad, ať ho nespolknou jednotky
  for(var t in need){if((cnt[t]||0)<need[t]&&reqOk(AIT,t)){
    var sh=resShort(AIT,t);if(sh==='cukru'){if(t==='pump'||t==='depot'){resv=DEF[t].cost;continue;}if(army.length>=4&&AIRESV[t])resv=Math.max(resv,DEF[t].cost);break;}if(sh)continue;   // cukr na další stavbu se odkládá (s aspoň 4 jednotkami), jinak ho spolkne pěchota a továrna přijde až v 8. minutě
    if(AINS[AIT+t]>time)continue;
    if(!aiBuild(t,hq)&&(t==='pump'||t==='depot')){AINS[AIT+t]=time+40;continue;}
    break;}}
  if(time>240&&water[AIT]<40&&(cnt.pump||0)<4&&(cnt.pump||0)>=1&&credits[AIT]>=DEF.pump.cost+150&&!mine.some(function(x){return x.type==='pump'&&x.prog<1;})&&!(AINS[AIT+'pump']>time)){if(!aiBuild('pump',hq))AINS[AIT+'pump']=time+40;}
  if(time>240&&fuel[AIT]<60&&(cnt.depot||0)<4&&(cnt.depot||0)>=1&&credits[AIT]>=DEF.depot.cost+150&&!mine.some(function(x){return x.type==='depot'&&x.prog<1;})&&!(AINS[AIT+'depot']>time)){if(!aiBuild('depot',hq))AINS[AIT+'depot']=time+40;}
  var pHeli=ents.filter(function(x){return !x.dead&&x.team!==AIT&&x.team!==NEUT&&x.def.air&&aiSeen(x.x,x.z);}).length,PA=AIP[AIT];   // letectvo soupeře: jen viděné, paměť 120 s
  if(pHeli>=(PA.phN||0)||time-PA.phT>120){if(pHeli)PA.phT=time;PA.phN=pHeli;}else pHeli=PA.phN;
  if(pHeli>0&&(cnt.aa||0)<Math.min(4,1+pHeli)&&credits[AIT]>=250)aiBuild('aa',hq);
  if(SECTORS[AIRS].owner===AIT&&!cnt.heliport&&canPay(AIT,'heliport',100))aiBuild('heliport',hq);
  if(time>120&&!cnt.airbase&&!mine.some(function(x){return x.type==='airbase';})&&reqOk(AIT,'airbase')&&canPay(AIT,'airbase',100)&&!(AINS[AIT+'airbase']>time)){if(!aiBuild('airbase',hq))AINS[AIT+'airbase']=time+30;}   // Letecká základna při držení zóny Ruzyně
  if(pop>=popCap(AIT)-2&&(cnt.dorm||0)<8){
    if(canPay(AIT,'dorm',100))aiBuild('dorm',hq);
    else if(water[AIT]<DEF.dorm.w&&(cnt.pump||0)<4&&canPay(AIT,'pump')&&!(AINS[AIT+'pump']>time)&&!mine.some(function(x){return x.type==='pump'&&x.prog<1;})){if(!aiBuild('pump',hq))AINS[AIT+'pump']=time+40;}
  }
  if(PW[AIT].k<.8&&(cnt.power||0)<5&&credits[AIT]>=DEF.power.cost+50&&!mine.some(function(x){return x.type==='power'&&x.prog<1;}))aiBuild('power',hq);
  // výroba
  var cap=Math.round(Math.min(28,5+Math.floor(time/30))*DIFF[diff].cap),queued=0,PLW=AIP[AIT].wantArty;
  if(PLW&&((cnt.arty||0)>=PLW||!cnt.factory||time>AIP[AIT].wantT))AIP[AIT].wantArty=PLW=0;   // splněno, bez továrny nebo po 120 s se na raketomety přestane čekat (výroba nezamrzne)
  if(PLW&&!cnt.radar&&canPay(AIT,'radar',100)&&!(AINS[AIT+'radar']>time)){if(!aiBuild('radar',hq))AINS[AIT+'radar']=time+30;}
  var sup=army.filter(function(m){return m.type==='mech'||m.type==='medic';}),fight=army.filter(function(m){return sup.indexOf(m)<0;});
  var nVeh=fight.filter(function(m){return m.def.veh;}).length,nInf=fight.filter(function(m){return infOk(m.type);}).length;
  mine.forEach(function(b){if(b.b&&b.type!=='hq'&&b.type!=='refinery')queued+=b.queue.length;});
  mine.forEach(function(b){
    if(!b.b||b.prog<1||b.queue.length>=1||pop>=popCap(AIT)||(b.type!=='airbase'&&army.length+queued>=cap+(PLW&&b.type==='factory'?3:0)))return;   // raketomety na obléhání i nad strop armády
    var t=null,r=SRND();
    if(b.type==='barracks'){   // zdravotník: 1 na ~8 pěšáků (první od 3), občas odstřelovač
      if(PLW&&time<AIP[AIT].wantS&&reqOk(AIT,'arty')&&cnt.factory&&credits[AIT]<DEF.arty.cost+150&&water[AIT]>=(DEF.arty.w||0)&&fuel[AIT]>=(DEF.arty.f||0)+3)return;   // šetří se jen, když raketomet jde zaplatit benzínem   // obléhání: cukr se šetří na raketomety
      if(nInf>=3&&(cnt.medic||0)<1+Math.floor(nInf/8))t='medic';
      else if(r<.1&&reqOk(AIT,'sniper'))t='sniper';
      else t=r<(aiPVeh>5?.6:.35)?'rocket':'soldier';}
    else if(b.type==='factory'){   // opravář: 1 na ~8 vozidel (první od 1), občas transportér (AI ho používá jen jako bojové vozidlo); obléhání si žádá raketomety
      if(nVeh>=1&&(cnt.mech||0)<1+Math.floor(nVeh/8))t='mech';   // první opravář hned jako druhé vozidlo (dřív až kolem 10. minuty)
      else if(PLW&&reqOk(AIT,'arty')&&(cnt.arty||0)<PLW)t='arty';
      else if(army.length+queued>=cap)return;
      else if(!cnt.scout&&!cnt.raider&&!aiKnowsHQ())t='scout';   // průzkum: bez známého velitelství soupeře rychlý vůz
      else if((cnt.scout||0)+(cnt.raider||0)<3&&DIFF[diff].ai.tactics.indexOf('raid')>=0&&r<.6)t=uniq(AIT)==='raider'?'raider':'scout';   // rychlé vozy na nájezdy
      else t=(r<.2&&reqOk(AIT,uniq(AIT)))?uniq(AIT):(pHeli>0&&r<.3)?'aav':((r<.3&&reqOk(AIT,'arty'))?'arty':(r<.45?'scout':(r<.55?'apc':'tank')));}
    else if(b.type==='heliport'&&(cnt.heli||0)<3*DIFF[diff].cap&&reqOk(AIT,'heli'))t='heli';
    else if(b.type==='airbase'&&reqOk(AIT,'strike')){if(!(cnt.recon||0)&&time>150)t='recon';else if((cnt.strike||0)<2*DIFF[diff].cap)t='strike';}   // letectvo Ruzyně: 1 průzkumný, bitevní letouny podle obtížnosti
    if(!t)return;
    // nemá-li na vybranou jednotku suroviny, zkusí levnější náhradu (výroba se nezasekne)
    var alts=b.type==='barracks'?[t,'soldier']:(b.type==='factory'?[t,'tank','scout']:[t]);
    for(var ai=0;ai<alts.length;ai++){var ad=DEF[alts[ai]];if(RULES.res2&&((ad.w&&water[AIT]-ad.w<3)||(ad.f&&fuel[AIT]-ad.f<3)))continue;   // res2: rezerva, ať AI nákupem nevyschne (pomalá pěchota a vozidla)
      if(canPay(AIT,alts[ai],(alts[ai]==='arty'&&PLW)||alts[ai]==='mech'?0:40+resv)){aiTrain(b,alts[ai]);queued++;break;}}
  });
  var intr=null;
  for(i=0;i<ents.length;i++){
    e=ents[i];if(e.dead||e.team===AIT||e.osm||e.team===NEUT)continue;
    if(!intr&&Math.hypot(e.x-hq.x,e.z-hq.z)<450&&aiSeen(e.x,e.z))intr=e;   // vetřelec: jen ten, koho AI vidí
  }
  if(!intr)for(i=0;i<mine.length;i++){e=mine[i];if(e.b&&e.aiHitT>time-5&&e.aiHit&&!e.aiHit.dead&&Math.hypot(e.x-hq.x,e.z-hq.z)<600){intr=e.aiHit;break;}}   // nebo ten, kdo právě střílí do budovy u základny
  if(intr){fight.forEach(function(u){if(u.aiop&&Math.hypot(u.x-hq.x,u.z-hq.z)>600)return;if(!u.order||(u.order.type!=='attack'&&u.order.type!=='metro'&&u.order.type!=='mine')){if(!u.order||u.order.type!=='amove'||Math.hypot(u.order.x-intr.x,u.order.z-intr.z)>60)u.order={type:'amove',x:intr.x,z:intr.z};}});}
  // velitel AI: průběh operací a nový plán (útoky jen na to, co AI viděla; dřívější vlna na velitelství soupeře je teď taktika assault / feint)
  var PL=AIP[AIT];aiOps(PL);
  var free=fight.filter(function(m){return !m.aiop&&!(m.aisc>time&&m.order);});   // členové operací a průzkumník mají svůj úkol
  if(!intr)aiPlan(hq,free,mine,cnt);
  free=free.filter(function(m){return !m.aiop;});
  // opravář a zdravotník jedou za nejbližší vlastní bojovou jednotkou svého druhu, 30 m za ní směrem k základně (ne do první linie)
  sup.forEach(function(u){
    if((u.order&&u.order.type==='repair')||u.heal)return;
    var best=null,bd=1e9;
    for(var k=0;k<2&&!best;k++)fight.forEach(function(m){if(m.def.air||(!k&&(u.type==='mech')!==!!m.def.veh))return;var dd=dist(u,m);if(dd<bd){bd=dd;best=m;}});
    if(!best)return;
    var dx=hq.x-best.x,dz=hq.z-best.z,l=Math.hypot(dx,dz)||1,fx=best.x+dx/l*30,fz=best.z+dz/l*30;
    if(Math.hypot(fx-u.x,fz-u.z)>45&&(!u.order||Math.hypot(u.order.x-fx,u.order.z-fz)>45))u.order={type:'move',x:fx,z:fz};
  });
  aiRes(free,hq,mine,cnt);   // zdroje vody a benzínu (jen RULES.res2)
  garAi(hq,fight,intr);   // posádky budov (38-budovy-vyska)
  brgAi(hq);   // nálož na most (39-mosty)
  metAi(hq,fight);   // miny a metro (41-metro)
  // zabírání sektorů nečinnými jednotkami
  free.forEach(function(u){
    if(u.order||u.target||u.def.air)return;
    var best=null,bd=1e9;
    SECTORS.forEach(function(S){if(S.owner===AIT)return;var d=Math.hypot(S.x-u.x,S.z-u.z)+(S.owner>=0&&S.owner!==AIT?250:0)+(S.id===AIRS?-200:0);if(d<bd){bd=d;best=S;}});
    if(best)u.order={type:'amove',x:best.x+(SRND()-.5)*40,z:best.z+(SRND()-.5)*40};
  });
  if(time>150&&reqOk(AIT,'hero')&&!heroQueued(AIT)&&canPay(AIT,'hero',100)&&hq.queue.length<1)aiTrain(hq,'hero');
  aiSilo(mine);
  aiAir(mine);   // letectvo Ruzyně: nálety a průzkum
  aiSmart(fight,free,hq,mine);
}
window.__ppLoaded.push('60-simulace');
