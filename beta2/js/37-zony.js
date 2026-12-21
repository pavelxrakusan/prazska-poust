'use strict';
// Pražská poušť (beta2) – jádro hry, část 37-zony: zóny dominant v bitvě (obsazení, držení, bonusy, prestiž), krok 1 návrhu docs/beta2/DESIGN-KAMPAN.md.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
//
// Data: beta2/data/strategy/landmarks_zones.json (dominanty, střed ve světě W2, poloměr, vlastník, prestiž, doba dobytí, bonus, podzóny).
// Načítá se jen s novými daty (MAP2.on); start bitvy na JSON čeká (99-start: mapStart → ZONP → init), takže stav simulace nezávisí na tom,
// kdy fetch doběhne. Chybí-li JSON, hraje se bez zón. Otisk JSON se přidá k window.__heights.sha (kontrola shody dat v multiplayeru).
// Souřadnice bitvy = svět − (WOX, WOZ). Zóna = dominanta; obsazuje se jednotkami v kterékoli podzóně (kruhy), bez podzón v kruhu dominanty.
//
// Simulace (zonSim z update, krok 0,5 s jako sektory, jen deterministický stav, žádný Math.random):
//   vlastník own (−1 neutrální, 0–2 tým), postup p (0–1) týmu who. Pozemní jednotky (bez budov, letadel a neutrálů) v zóně:
//   jen jeden tým = postup min(3, počet)/capture_s za s (s jednou jednotkou z neutrálu za capture_s), cizí postup se nejdřív sníží na 0 (ztráta),
//   víc týmů = sporná zóna stojí, nikdo = postup se pomalu vrací k vlastníkovi.
//   Držení: prestiž (prestige bodů za minutu), bonus podle kódu a síly (ZB[tým][kód] = síla), jen pro držitele a jen v tomto výseku.
//   Zničení budovy památky (BINFO s b.zlm/b.zlb podle kódů RÚIAN z manifestu dominant, bez ohledu na GLB) palbou týmu: prestiž −2× prestige,
//   ostatním týmům +½× (morálka); jednou za památku (bit v Z.raz).
// Vliv na simulaci: e.zrk (dostřel), e.zvk (výhled), e.zdr (přijaté poškození), e.zsp (rychlost) jednotek v držené zóně, ZDK[t] (poškození týmu),
//   zonTrainK (rychlost výroby), zonVis (mlha), příjem cukru. Hodnoty se počítají jen v zonStep / zonRefresh ze stavu zón.
// Zóny jsou zapnuté v rychlé bitvě (i MP) a v misích s příznakem zones:true; v kampani c0–c5 a v ostatních misích ne.
// Budovy památek pro prestiž: kódy RÚIAN z manifestu dominant (beta2/data/landmarks/manifest.json, replaces_ruian), načtené stejně jako zóny
// (před init, v otisku dat), nezávisle na tom, jestli se GLB modely načetly (b.lm z 36-mapa2 slouží jen vizuálu a výběru).
function zonFetch(u,what){return fetch(u,{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.text();})
  .catch(function(e){console.warn(what+' se nenačetl(y), bitva bez nich:',e&&e.message);return null;});}
var ZONP=MAP2.on?Promise.all([zonFetch('data/strategy/landmarks_zones.json','Zóny dominant'),zonFetch('data/landmarks/manifest.json','Manifest dominant (zóny)')]):Promise.resolve([null,null]);
ZONP.catch(function(){});
var ZDATA=null,ZMAN=null,ZONES=[],ZON={on:false,t:0,sel:-1,mesh:null,col:null,dirty:true,uik:'',ik:'',w2k:'',msgK:''},PRESTIGE=[0,0,0],ZDK=[1,1,1],ZDMGT=-1,ZLM={};
// bonusy: popis a hodnoty podle síly s (čisté funkce, stejné pro všechny týmy)
var ZCODES={
  radar:{n:'Radar',d:function(){return 'Celý výsek bez mlhy války pro držitele.';}},
  artillery:{n:'Výšina',d:function(s){return 'Jednotky v zóně: dostřel +'+Math.round(10*s)+' %, výhled +'+Math.round(15*s)+' %, výhled do '+150*s+' m kolem.';}},
  sugar_center:{n:'Obchod',d:function(s){return '+'+Math.round(48*s)+' cukru za minutu.';}},
  legitimacy:{n:'Legitimita',d:function(s){return 'Všechny jednotky držitele: poškození +'+Math.round(5*s)+' %, regenerace '+(.2*s).toFixed(1).replace('.',',')+' % zdraví za s.';}},
  research_recruit:{n:'Archiv a nábor',d:function(s){return 'Pěchota se cvičí o '+Math.round(15*s)+' % rychleji.';}},
  defense:{n:'Pevnost',d:function(s){return 'Jednotky a budovy v zóně: poškození −'+Math.round(8*s)+' %.';}},
  spotter:{n:'Pozorovatelna',d:function(s){return 'Výhled do '+250*s+' m kolem, jednotky v zóně výhled +'+Math.round(15*s)+' %.';}},
  bridge_ped:{n:'Přechod Vltavy',d:function(s){return 'Jednotky v zóně: rychlost +'+Math.round(10*s)+' %, poškození −'+Math.round(5*s)+' %.';}},
  metro_c_link:{n:'Linka C',d:function(s){return 'Vozidla se vyrábějí o '+Math.round(10*s)+' % rychleji.';}},
  sniper:{n:'Výšková stanoviště',d:function(s){return 'Výhled do '+250*s+' m kolem, pěchota v zóně dostřel +'+Math.round(10*s)+' %.';}},
  logistics:{n:'Logistika',d:function(s){return 'Veškerá výroba o '+Math.round(10*s)+' % rychlejší.';}},
  morale:{n:'Morálka',d:function(s){return 'Všechny jednotky držitele: poškození +'+Math.round(3*s)+' %.';}},
  heli:{n:'Letiště',d:function(s){return 'Letectvo se vyrábí o '+Math.round(15*s)+' % rychleji.';}},
  airbase:{n:'Letecká základna',d:function(){return 'V zóně smí držitel postavit Leteckou základnu a vyrábět bitevní letouny, těžké transportní vrtulníky a průzkumné letouny. Bez zóny výroba stojí.';}}
};
var ZB=[{},{},{}];(function(){for(var t=0;t<3;t++)for(var k in ZCODES)ZB[t][k]=0;})();
var ZFAC={odboj:'pra',klany:'poust',syndikat:'syn'};
// ---------- data ----------
function zonNum(v,a,b){return typeof v==='number'&&isFinite(v)&&v>=a&&v<=b;}
function zonStr(v,n){return typeof v==='string'&&v.length>0&&v.length<=n;}
function zonData(a){
  var t=a&&a[0],mt=a&&a[1];ZDATA=null;ZMAN=null;
  if(MAP2.on&&MAP2.ok&&window.__heights&&typeof window.__heights.sha==='string')window.__heights.sha+='+z'+(t?m2Fnv(t).toString(16):'0')+'.'+(mt?m2Fnv(mt).toString(16):'0');   // MP: shoda dat zón a manifestu dominant
  if(!t||!MAP2.on)return;
  if(mt)try{var mj=JSON.parse(mt);if(mj&&Array.isArray(mj.landmarks))ZMAN=mj.landmarks.slice(0,128).filter(function(d){return d&&zonStr(d.id,40)&&Array.isArray(d.origin)&&zonNum(d.origin[0],-1e5,1e5)&&zonNum(d.origin[2],-1e5,1e5)&&Array.isArray(d.replaces_ruian);})
    .map(function(d){return {id:d.id,x:d.origin[0],z:d.origin[2],rep:d.replaces_ruian.filter(function(k){return typeof k==='number'&&isFinite(k);})};});}catch(e){console.warn('Manifest dominant (zóny): neplatný JSON');}
  var j;try{j=JSON.parse(t);}catch(e){console.warn('Zóny dominant: neplatný JSON');return;}
  if(!j||j.format!=='strategy-landmarks'||!Array.isArray(j.landmarks)){console.warn('Zóny dominant: nepodporovaný formát');return;}
  var out=[],seen={};
  j.landmarks.slice(0,64).forEach(function(L){
    if(!L||!zonStr(L.id,40)||seen[L.id]||!zonStr(L.name,80)||!Array.isArray(L.center)||!zonNum(L.center[0],-1e5,1e5)||!zonNum(L.center[1],-1e5,1e5)||!zonNum(L.radius,5,2000))return;
    var B=L.bonus&&typeof L.bonus==='object'?L.bonus:{},code=typeof B.code==='string'&&Object.prototype.hasOwnProperty.call(ZCODES,B.code)?B.code:'';
    var A=[];(Array.isArray(L.zones)?L.zones:[]).slice(0,8).forEach(function(q){if(q&&Array.isArray(q.center)&&zonNum(q.center[0],-1e5,1e5)&&zonNum(q.center[1],-1e5,1e5)&&zonNum(q.radius,5,600))
      A.push({n:zonStr(q.name,80)?q.name:L.name,x:q.center[0],z:q.center[1],r:q.radius});});
    if(!A.length)A.push({n:L.name,x:L.center[0],z:L.center[1],r:Math.min(600,L.radius)});
    seen[L.id]=1;
    out.push({id:L.id,name:L.name,cx:L.center[0],cz:L.center[1],r:L.radius,owner:typeof L.owner==='string'?L.owner:'',pr:zonNum(L.prestige,0,20)?L.prestige:0,
      cs:zonNum(L.capture_s,10,600)?L.capture_s:60,code:code,st:code&&zonNum(B.strength,0,5)?B.strength:0,text:zonStr(B.text,300)?B.text:'',areas:A});
  });
  ZDATA=out;
}
// ---------- výsek: zóny ve výseku, vizuál, vazba modelů dominant (b.lm) na zóny ----------
function zonInit(){
  zonDispose();ZONES=[];ZLM={};
  if(!ZDATA||!MAP2.on)return;
  ZDATA.forEach(function(D){
    var A=D.areas.map(function(a){return {n:a.n,x:a.x-WOX,z:a.z-WOZ,r:a.r,r2:a.r*a.r};}).filter(function(a){return Math.abs(a.x)<HALF-20&&Math.abs(a.z)<HALF-20;});
    if(!A.length)return;
    var x0=1e9,z0=1e9,x1=-1e9,z1=-1e9,rm=0;A.forEach(function(a){x0=Math.min(x0,a.x-a.r);x1=Math.max(x1,a.x+a.r);z0=Math.min(z0,a.z-a.r);z1=Math.max(z1,a.z+a.r);rm=Math.max(rm,a.r);});
    var cx=D.cx-WOX,cz=D.cz-WOZ;if(!(Math.abs(cx)<HALF-20&&Math.abs(cz)<HALF-20)){cx=A[0].x;cz=A[0].z;}
    ZONES.push({i:ZONES.length,id:D.id,name:D.name,x:cx,z:cz,r0:D.r,areas:A,bx:[x0,z0,x1,z1],rm:rm,pr:D.pr,cs:D.cs,code:D.code,st:D.st,text:D.text,owner:D.owner,
      own:-1,who:-1,p:0,con:0,raz:0,nlm:0,n:[0,0,0],vk:'',lab:D.name,vo:-9,vw:-9,vc:-9,vp:-9});
  });
  // dominanta (počátek modelu ve světě) → zóna: počátek v podzóně, jinak nejbližší střed do 2× poloměru
  function zoneOf(wx,wz){var x=wx-WOX,z=wz-WOZ,bi=-1,bd=1e18;
    ZONES.forEach(function(Z){Z.areas.forEach(function(a){var d=Math.hypot(a.x-x,a.z-z);if(d<=a.r+20&&d<bd){bd=d;bi=Z.i;}});});
    if(bi<0)ZONES.forEach(function(Z){var d=Math.hypot(Z.x-x,Z.z-z);if(d<=2*Z.rm&&d<bd){bd=d;bi=Z.i;}});
    return bi;}
  // simulace: budova BINFO → zóna podle kódů RÚIAN z manifestu (b.zlm), deterministicky bez GLB
  var byK={};if(ZMAN)ZMAN.forEach(function(L){var zi=zoneOf(L.x,L.z);if(zi<0)return;var Z=ZONES[zi],bit=1<<Math.min(30,Z.nlm++);L.rep.forEach(function(k){byK[k]=[zi,bit];});});
  var RK=MAP2.B&&MAP2.B.rec&&MAP2.B.rec.kod;
  BINFO.forEach(function(b){if(b.ru===undefined||!RK)return;var q=byK[RK[b.ru]];if(q){b.zlm=q[0];b.zlb=q[1];}});
  // vizuál a výběr: index modelu (b.lm, 36-mapa2) → zóna
  if(MAP2.lm&&MAP2.lm.list)MAP2.lm.list.forEach(function(L){if(!L||!L.o)return;var bi=zoneOf(L.o[0],L.o[2]);if(bi>=0)ZLM[L.i]=bi;});
  zonBuildMesh();zonBuildUI();
}
function zonDispose(){
  if(ZON.mesh){scene.remove(ZON.mesh);ZON.mesh.geometry.dispose();ZON.mesh.material.dispose();ZON.mesh=null;ZON.col=null;}
}
// kruhy zón: jedna sloučená síť (1 draw call), dva pásy na podzónu: vnější = vlastník, vnitřní = postup dobývání (výseč); barvy RGBA se mění jen při změně stavu
function zonBuildMesh(){
  if(!ZONES.length)return;
  var P=[],I=[],nv=0;
  ZONES.forEach(function(Z){Z.segs=[];Z.areas.forEach(function(a){
    var N=LOWQ?32:Math.max(48,Math.min(128,Math.round(a.r/2.5))),w=cl(a.r*.035,1.5,6),seg={N:N,o:nv,q:0};
    function band(r0,r1){var b0=nv;for(var k=0;k<=N;k++){var an=k/N*Math.PI*2-Math.PI/2,c=Math.cos(an),s=Math.sin(an),xa=a.x+c*r0,za=a.z+s*r0,xb=a.x+c*r1,zb=a.z+s*r1;
        P.push(xa,H(xa,za)+.7,za,xb,H(xb,zb)+.7,zb);nv+=2;if(k>0){var q=b0+(k-1)*2;I.push(q,q+2,q+1,q+1,q+2,q+3);}}}
    band(a.r-w,a.r);seg.q=nv;band(a.r-2.7*w,a.r-1.5*w);Z.segs.push(seg);});});
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));
  ZON.col=new Float32Array(nv*4);g.setAttribute('color',new THREE.BufferAttribute(ZON.col,4));g.setIndex(I);g.computeBoundingSphere();
  var m=new THREE.Mesh(g,new THREE.MeshBasicMaterial({vertexColors:true,transparent:true,depthWrite:false,side:THREE.DoubleSide,forceSinglePass:true,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2}));
  m.name='zony';m.renderOrder=3;m.matrixAutoUpdate=false;m.updateMatrix();scene.add(m);ZON.mesh=m;ZON.dirty=true;
}
var ZCOLN=[.94,.91,.85],ZTMP=new THREE.Color();
function zonTeamCol(t){if(t<0||t>2){ZTMP.setRGB(ZCOLN[0],ZCOLN[1],ZCOLN[2]);return ZTMP;}ZTMP.setHex(TC[t]);return ZTMP;}
function zonPaint(Z){
  var C=ZON.col,k,j,s,o,r,g,b,a;if(!C)return;
  for(j=0;j<Z.segs.length;j++){s=Z.segs[j];
    var c=Z.con?ZTMP.setHex(0xffb040):zonTeamCol(Z.own);r=c.r;g=c.g;b=c.b;a=!ZON.on?0:(Z.own>=0||Z.con?.85:.5);
    for(k=0;k<=s.N;k++){o=(s.o+2*k)*4;C[o]=C[o+4]=r;C[o+1]=C[o+5]=g;C[o+2]=C[o+6]=b;C[o+3]=C[o+7]=a;}
    var full=Z.p>=1&&Z.who===Z.own,cw=zonTeamCol(Z.who),cr=cw.r,cg=cw.g,cb=cw.b,lim=Z.p*s.N;
    for(k=0;k<=s.N;k++){o=(s.q+2*k)*4;var on=k<=lim&&Z.p>0;
      var aa=!ZON.on?0:(on?(full?.35:.9):(Z.p>0||Z.con?.35:0));
      C[o]=C[o+4]=on?cr:.12;C[o+1]=C[o+5]=on?cg:.09;C[o+2]=C[o+6]=on?cb:.06;C[o+3]=C[o+7]=aa;}}
}
// po snímku (jen vizuál): přebarvení kruhů, když se změnil stav zóny
function zonFrame(){
  if(!ZON.mesh)return;var ch=ZON.dirty;ZON.dirty=false;
  for(var i=0;i<ZONES.length;i++){var Z=ZONES[i],vp=ZON.on?Math.round(Z.p*Z.segs[0].N):-1;
    if(ch||vp!==Z.vp||Z.own!==Z.vo||Z.who!==Z.vw||Z.con!==Z.vc){Z.vp=vp;Z.vo=Z.own;Z.vw=Z.who;Z.vc=Z.con;zonPaint(Z);ch=true;}}
  ZON.mesh.visible=ZON.on;
  if(ch){var at=ZON.mesh.geometry.attributes.color;at.needsUpdate=true;}
}
// ---------- simulace ----------
function zonTeam(o){   // vlastník z dat → tým: podle frakce (odboj = Pražský odboj, klany = Pouštní klany, syndikat = Syndikát), frakce mimo hru = první AI soupeř
  var f=ZFAC[o];if(!f)return -1;
  for(var t=0;t<=NEN;t++)if(FACT[t]===f)return t;
  return 1;
}
function zonReset(){   // newGame (po misApply): počáteční vlastníci, nulování časovačů a prestiže
  ZON.on=ZONES.length>0&&CAMPI<0&&(!MISSEL||!!MISSEL.zones);ZON.t=0;ZON.sel=-1;ZON.dirty=true;ZON.msgK='';
  PRESTIGE=[0,0,0];   // mise může přepsat vlastníka zóny (zo); Syndikát = tým podle FACT (v kampani hraje pra/poust, tedy tým 1), jinak tým 1
  ZONES.forEach(function(Z){var zo=MISSEL&&MISSEL.zo,t=ZON.on?zonTeam(zo&&Object.prototype.hasOwnProperty.call(zo,Z.id)?zo[Z.id]:Z.owner):-1;Z.own=t;Z.who=t;Z.p=t>=0?1:0;Z.con=0;Z.raz=0;Z.n[0]=Z.n[1]=Z.n[2]=0;});
  zonCount();zonApply();   // i bez zón: vynuluje ZB, ZDK a účinky na jednotkách z minulé hry
}
function zonById(id){for(var i=0;i<ZONES.length;i++)if(ZONES[i].id===id)return ZONES[i];return null;}
function zonAt(x,z){
  for(var i=0;i<ZONES.length;i++){var Z=ZONES[i],b=Z.bx;if(x<b[0]||x>b[2]||z<b[1]||z>b[3])continue;
    for(var k=0;k<Z.areas.length;k++){var a=Z.areas[k],dx=x-a.x,dz=z-a.z;if(dx*dx+dz*dz<=a.r2)return i;}}
  return -1;
}
// polohy jednotek → zóna a počty pozemních jednotek týmů v zónách
function zonCount(){
  var i,e;for(i=0;i<ZONES.length;i++){var n=ZONES[i].n;n[0]=n[1]=n[2]=0;}
  for(i=0;i<ents.length;i++){e=ents[i];e.zi=-1;if(e.dead||!(e.team>=0&&e.team<=2))continue;
    var zi=zonAt(e.x,e.z);e.zi=zi;if(zi>=0&&!e.b&&!e.def.air)ZONES[zi].n[e.team]++;}
  if(GARB.length)garZon();   // posádky budov (38-budovy-vyska)
}
// bonusy držitelů (ZB, ZDK) a účinky na jednotky v zónách (e.zrk/zvk/zdr/zsp) ze stavu zón
function zonApply(){
  var t,k,i,e;
  for(t=0;t<3;t++){for(k in ZCODES)ZB[t][k]=0;}
  for(i=0;i<ZONES.length;i++){var Z=ZONES[i];if(Z.own>=0&&Z.code&&Z.st>ZB[Z.own][Z.code])ZB[Z.own][Z.code]=Z.st;}
  for(t=0;t<3;t++)ZDK[t]=1+.05*ZB[t].legitimacy+.03*ZB[t].morale;
  for(i=0;i<ents.length;i++){e=ents[i];e.zrk=0;e.zvk=0;e.zdr=0;e.zsp=0;if(e.dead||!(e.zi>=0))continue;
    var Q=ZONES[e.zi];if(Q.own!==e.team||!Q.code)continue;var s=Q.st,inf=!e.b&&!e.def.veh&&!e.def.air;
    switch(Q.code){
    case 'artillery':if(!e.b){e.zrk=1+.1*s;e.zvk=1+.15*s;}break;
    case 'spotter':if(!e.b)e.zvk=1+.15*s;break;
    case 'sniper':if(inf){e.zrk=1+.1*s;e.zvk=1+.15*s;}break;
    case 'defense':e.zdr=1-.08*s;break;
    case 'bridge_ped':e.zdr=1-.05*s;if(!e.b)e.zsp=1+.1*s;break;
    }
  }
}
// letecká základna (Letiště Ruzyně): držitel zóny smí stavět Leteckou základnu uvnitř poloměru zóny a vyrábět pokročilé letectvo (reqOk: DEF.reqZone)
function zonHeld(team,id){if(!ZON.on||!(team>=0&&team<3))return false;var Z=zonById(id);return !!Z&&Z.own===team;}
function zonAirOk(team,x,z,r){var Z=zonById('ruzyne');return !!Z&&zonHeld(team,'ruzyne')&&Math.hypot(x-Z.x,z-Z.z)<=Z.r0-(r||0);}
function zonRefresh(){if(!ZON.on)return;zonCount();zonApply();}
function zonSim(dt){
  if(!ZON.on)return;
  ZON.t+=dt;if(ZON.t<.5)return;
  var step=ZON.t;ZON.t=0;zonCount();
  for(var i=0;i<ZONES.length;i++){var Z=ZONES[i],n=Z.n,pres=0,tm=-1,old=Z.own;
    for(var t=0;t<3;t++)if(n[t]>0){pres++;tm=t;}
    Z.con=pres>=2?1:0;
    if(pres===1){var k=Math.min(3,n[tm])*step/Z.cs;
      if(Z.who===tm||Z.p<=0){Z.who=tm;Z.p=Math.min(1,Z.p+k);if(Z.p>=1&&Z.own!==tm)Z.own=tm;}
      else{Z.p=Math.max(0,Z.p-k);if(Z.p<=0){Z.p=0;Z.who=-1;if(Z.own>=0&&Z.own!==tm)Z.own=-1;}}}
    else if(!pres){var kb=.5*step/Z.cs;
      if(Z.own>=0){if(Z.who!==Z.own){Z.p=Math.max(0,Z.p-kb);if(Z.p<=0)Z.who=Z.own;}else Z.p=Math.min(1,Z.p+kb);}
      else if(Z.p>0){Z.p=Math.max(0,Z.p-kb);if(Z.p<=0)Z.who=-1;}}
    if(Z.own!==old)zonEvent(Z,old);
    if(Z.own>=0){PRESTIGE[Z.own]+=Z.pr*step/60;
      if(Z.code==='sugar_center')credits[Z.own]+=.8*Z.st*step;}
  }
  zonApply();
  for(var t2=0;t2<3;t2++){var lg=ZB[t2].legitimacy;if(!lg)continue;   // legitimita: pomalá regenerace jednotek držitele
    for(var j=0;j<ents.length;j++){var e=ents[j];if(e.dead||e.b||e.team!==t2||!(e.hp<e.maxhp))continue;e.hp=Math.min(e.maxhp,e.hp+e.maxhp*.002*lg*step);}}
}
function zonEvent(Z,old){   // změna vlastníka: zkušenosti velitele (simulace), hláška a zvuk jen pro pohled ME
  if(Z.own>=0)heroXP(Z.own,80);
  var bn=Z.code?ZCODES[Z.code].n:'';
  if(Z.own===ME){auChime('capture');msg('🏛 Dobyli jsme dominantu '+Z.name+(bn?' – bonus: '+bn:''),4500);}
  else if(old===ME){auChime('lost');msg('⚠ Ztratili jsme dominantu '+Z.name,4000);}
  else if(Z.own>=0)msg(TNAME[Z.own]+' obsadili dominantu '+Z.name,3000);
}
// zničení budovy dominanty týmem t (destroyOSM, ne při načítání hry)
function zonLmDead(b,t){   // b.zlm = zóna podle kódů RÚIAN z manifestu (zonInit); postih jen za první zničenou budovu každé památky (bit b.zlb v Z.raz)
  if(!ZON.on||!(t>=0&&t<=2)||b.zlm===undefined)return;
  var Z=ZONES[b.zlm];if(!Z||(Z.raz&b.zlb))return;Z.raz|=b.zlb;var pen=Z.pr*2;
  PRESTIGE[t]-=pen;for(var o=0;o<=NEN&&o<3;o++)if(o!==t)PRESTIGE[o]+=Z.pr*.5;
  if(t===ME)msg('⚠ Ničíš památku '+Z.name+': prestiž −'+pen,4000);
}
// výroba: rychlost podle bonusů týmu
function zonTrainK(t,type){
  if(!ZON.on||!(t>=0&&t<=2))return 1;var d=DEF[type],B=ZB[t];if(!d||d.b)return 1;
  var k=1+.1*B.logistics;
  if(d.air)k*=1+.15*B.heli;else if(d.veh)k*=1+.1*B.metro_c_link;else if(type!=='hero')k*=1+.15*B.research_recruit;
  return k;
}
// mlha: radar = celý výsek; pozorovatelny a výšiny = kruh kolem zóny; každá držená zóna je vidět jako sektor
function zonVis(t,V){
  if(!ZON.on||!(t>=0&&t<=2))return;
  for(var i=0;i<ZONES.length;i++){var Z=ZONES[i];if(Z.own!==t)continue;var r=Z.rm+40;
    if(Z.code==='spotter'||Z.code==='sniper')r=Math.max(r,250*Z.st);else if(Z.code==='artillery')r=Math.max(r,150*Z.st);
    stampVis(V,Z.x,Z.z,r);}
}
// radar: až po zápisu prozkoumaných polí (EXPS) – jen aktuální viditelnost, po ztrátě zóny se mapa znovu zakryje
function zonRadar(t,V){if(ZON.on&&t>=0&&t<=2&&ZB[t].radar>0)V.fill(1);}
// AI a značky: nejbližší podzóna k bodu (cíl, který opravdu leží v zóně)
function zonPt(Z,x,z){var b=Z.areas[0],bd=1e18;for(var k=0;k<Z.areas.length;k++){var a=Z.areas[k],d=Math.hypot(a.x-x,a.z-z);if(d<bd){bd=d;b=a;}}return b;}
// otisk stavu (stateHash), uložení a obnovení
function zonHash(h){
  h=hsW(h,ZON.on?ZONES.length:0);if(!ZON.on)return h;
  for(var i=0;i<ZONES.length;i++){var Z=ZONES[i];h=hsW(h,Z.own);h=hsW(h,Z.who);h=hsN(h,Z.p);h=hsW(h,Z.raz);}
  for(var t=0;t<3;t++)h=hsN(h,PRESTIGE[t]);
  return hsN(h,ZON.t);
}
function zonSave(){if(!ZON.on)return undefined;return {t:ZON.t,pr:PRESTIGE.slice(),z:ZONES.map(function(Z){return [Z.id,Z.own,Z.who,Z.p,Z.raz];})};}
function zonRestore(o){   // loadGame po obnovení entit; starý save bez zón = počáteční stav z newGame
  if(ZON.on&&o&&typeof o==='object'&&!Array.isArray(o)){
    var tm=function(v){return v===-1||v===0||v===1||v===2;};
    if(zonNum(o.t,0,1))ZON.t=o.t;
    if(Array.isArray(o.pr))for(var t=0;t<3;t++)if(zonNum(o.pr[t],-1e6,1e6))PRESTIGE[t]=o.pr[t];
    if(Array.isArray(o.z))o.z.slice(0,64).forEach(function(q){if(!Array.isArray(q)||typeof q[0]!=='string'||!tm(q[1])||!tm(q[2])||!zonNum(q[3],0,1))return;
      for(var i=0;i<ZONES.length;i++)if(ZONES[i].id===q[0]){var Z=ZONES[i];Z.own=q[1];Z.who=q[2];Z.p=q[3];Z.con=0;Z.raz=typeof q[4]==='number'&&q[4]>=0&&q[4]<2147483648?q[4]|0:0;}});
  }
  ZON.dirty=true;zonRefresh();
}
// AI (75-pocasi-ai): držená zóna AI týmu t, o kterou se bojuje nebo kterou dobývá cizí tým → místo obrany
function zonAiThreat(t){
  if(!ZON.on)return null;var best=null,bp=-1;
  for(var i=0;i<ZONES.length;i++){var Z=ZONES[i];if(Z.own!==t)continue;var foe=0;for(var k=0;k<3;k++)if(k!==t)foe+=Z.n[k];
    if((foe>0||Z.who!==t)&&Z.pr>bp){bp=Z.pr;best=Z;}}
  return best;
}
// ---------- UI (po snímku, nic nemění ve stavu simulace) ----------
function zonOwnName(t){return t>=0&&t<3?TNAME[t]:'neutrální';}
function zonBuildUI(){
  var w=$('zonl');if(!w)return;w.textContent='';
  if(!ZONES.length){w.hidden=true;return;}
  var hd=document.createElement('div');hd.className='zh';hd.id='zonh';w.appendChild(hd);
  var inf=document.createElement('div');inf.id='zinfo';inf.hidden=true;w.appendChild(inf);   // panel vybrané zóny hned pod nadpisem (seznam pod ním se posouvá)
  ZONES.forEach(function(Z,i){var r=document.createElement('button');r.className='zr';r.type='button';r.dataset.zi=String(i);
    var d=document.createElement('i');r.appendChild(d);var s=document.createElement('span');s.textContent=Z.name;r.appendChild(s);var p=document.createElement('em');r.appendChild(p);
    r.title=Z.code?ZCODES[Z.code].n+': '+ZCODES[Z.code].d(Z.st):Z.name;
    r.addEventListener('click',function(){if(ZON.sel===i){cam.x=Z.x;cam.z=Z.z;}else ZON.sel=i;ZON.ik='';zonUI();});w.appendChild(r);});
  ZON.uik='';ZON.ik='';
}
function zonInfoRows(Z){   // řádky panelu zóny (text přes textContent)
  var R=[['Držitel',zonOwnName(Z.own)+(Z.con?' · sporná zóna':'')]];
  if(Z.p<1&&Z.who>=0)R.push(['Postup',zonOwnName(Z.who)+' '+Math.round(Z.p*100)+' %']);
  if(Z.code)R.push(['Bonus',ZCODES[Z.code].n+' (síla '+Z.st+'): '+ZCODES[Z.code].d(Z.st)]);
  R.push(['Prestiž',Z.pr+' za minutu držení · zničení památky −'+Z.pr*2]);
  R.push(['Dobytí','jedna jednotka '+Math.round(Z.cs)+' s, nejvýš 3× rychleji']);
  return R;
}
function zonFill(el,Z,x){   // inspektor zóny (inspHTML z 32-svet); zavírací tlačítko jen v seznamu
  var rows=zonInfoRows(Z).slice(1),hold=Z.own>=0?TCS[Z.own]:null,adv=Z.p<1&&Z.who>=0;
  el.innerHTML=inspHTML({ic:'flag',name:Z.name,type:'dominanta · zóna',close:x?'zinx':null,
    bar:adv?{p:Z.p,col:TCS[Z.who],l:'dobývá '+zonOwnName(Z.who),r:Math.round(Z.p*100)+' %'}:{p:1,col:hold||'var(--dust)',l:'drží',r:zonOwnName(Z.own)},
    tag:{t:'Držitel: '+zonOwnName(Z.own)+(Z.con?' · sporná zóna':''),col:hold||'var(--dust)'},text:Z.text,rows:rows});
  var b0=el.querySelector('#zinx');if(b0)b0.addEventListener('click',function(){ZON.sel=-1;ZON.ik='';zonUI();});
}
function zonUI(){
  var w=$('zonl');if(!w)return;
  var show=ZON.on&&ZONES.length>0&&(state==='play'||state==='pause');w.hidden=!show;
  var w2=$('w2zon');
  if(!show){if(w2)w2.hidden=true;return;}
  var key=Math.round(PRESTIGE[ME])|0;for(var zi0=0;zi0<ZONES.length;zi0++){var Zk=ZONES[zi0];key=(Math.imul(key,31)+(Zk.own+2)*1009+(Zk.who+2)*101+Zk.con*7+Math.round(Zk.p*100)*3)|0;}   // číselný klíč (bez řetězců za snímek)
  if(key!==ZON.uik){ZON.uik=key;
    $('zonh').textContent='Dominanty · prestiž '+Math.round(PRESTIGE[ME]);
    var rows=w.querySelectorAll('.zr');   // pořadí řádků = ZONES
    for(var i=0;i<rows.length;i++){var Z=ZONES[i],r=rows[i];r.firstChild.style.background=Z.own>=0?TCS[Z.own]:'#e8ddc4';
      r.lastChild.textContent=Z.con?'spor':(Z.p<1&&Z.who>=0?Math.round(Z.p*100)+' %':'');r.classList.toggle('me',Z.own===ME);}}
  var inf=$('zinfo'),S=ZON.sel>=0?ZONES[ZON.sel]:null;
  if(inf){var ik=S?(Math.imul(key,64)+S.i+1)|0:-1;if(ik!==ZON.ik){ZON.ik=ik;inf.hidden=!S;if(S)zonFill(inf,S,true);}}
  // vybraná budova dominanty (panel #w2info z 36-mapa2): doplnit zónu, do které patří
  if(w2){var e=selection.length===1?selection[0]:null,zi=-1;
    if(e&&e.osm){zi=e.lm!==undefined&&ZLM[e.lm]!==undefined?ZLM[e.lm]:zonAt(e.x,e.z);}
    var k2=zi>=0?(Math.imul(key,64)+zi+1)|0:-1;if(k2!==ZON.w2k){ZON.w2k=k2;w2.hidden=zi<0;if(zi>=0)zonFill(w2,ZONES[zi],false);}}
}
function zonOverlay(W,Hh){
  if(!ZON.on)return;
  if(!ZON.f1){ZON.f1='700 12px '+HFONT;ZON.f2='600 11px '+HFONT;}   // písma jen jednou
  octx.save();octx.textAlign='center';octx.font=ZON.f1;octx.lineWidth=3;
  for(var i=0;i<ZONES.length;i++){var Z=ZONES[i],gy=H(Z.x,Z.z)+(Z.code==='radar'?60:30),s=toScreen(Z.x,gy,Z.z);
    if(s.z>1||s.x<-120||s.x>W+120||s.y<-40||s.y>Hh+40)continue;
    var col=Z.own>=0?TCS[Z.own]:'#f3e2bd',lab=Z.lab;
    octx.strokeStyle='rgba(30,16,6,.85)';octx.fillStyle=col;octx.strokeText(lab,s.x,s.y);octx.fillText(lab,s.x,s.y);
    if(ZON.sel===i)holoRing(s.x,s.y+14,16,col,anim*.7);
    if(Z.con||(Z.p<1&&Z.p>0)){var bw=90;segBar(s.x-bw/2,s.y+5,bw,Z.p,Z.who>=0?TCS[Z.who]:HOLO_N);
      if(Z.con){octx.font=ZON.f2;octx.fillStyle='#ffb040';octx.strokeText('SPORNÁ ZÓNA',s.x,s.y+22);octx.fillText('SPORNÁ ZÓNA',s.x,s.y+22);octx.font=ZON.f1;}}
  }
  octx.restore();
}
function zonMini(c,S){
  if(!ZON.on)return;var X=function(v){return(v+HALF)/(2*HALF)*S;};
  c.save();
  for(var i=0;i<ZONES.length;i++){var Z=ZONES[i],x=X(Z.x),y=X(Z.z),rr=Math.max(7,Z.rm/(2*HALF)*S);
    c.fillStyle=Z.own>=0?TCS[Z.own]:'#f3e2bd';c.strokeStyle='#000';c.lineWidth=1.5;
    c.beginPath();c.moveTo(x,y-8);c.lineTo(x+7,y);c.lineTo(x,y+8);c.lineTo(x-7,y);c.closePath();c.fill();c.stroke();
    if(Z.p>0&&Z.p<1&&Z.who>=0){c.strokeStyle=TCS[Z.who];c.lineWidth=3;c.beginPath();c.arc(x,y,rr+3,-Math.PI/2,-Math.PI/2+Z.p*Math.PI*2);c.stroke();}
    if(ZON.sel===i){c.strokeStyle='#3de6d3';c.lineWidth=2;c.beginPath();c.arc(x,y,rr+6,0,6.3);c.stroke();}}
  c.restore();
}
// hráč mise (úkol zone): první lidský tým, jinak 0 (konvence stavebnice: hráč = tým 0)
function zonMisT(){for(var t=0;t<3;t++)if(HUMAN[t])return t;return 0;}
// mise s úkolem zone: všechny zóny musí ve výseku existovat, jinak se mise nespustí (hláška)
function zonMisOk(d){
  var bad=(d&&Array.isArray(d.obj)?d.obj:[]).filter(function(o){return o&&o.t==='zone'&&!zonById(o.z);});
  if(!bad.length)return true;
  msg('Misi nejde spustit: ve výseku chybí zóna dominanty ('+bad.map(function(o){return o.z;}).join(', ')+').',6000);
  console.warn('Mise '+(d&&d.id)+': chybí zóna dominanty '+bad.map(function(o){return o.z;}).join(', '));return false;
}
// ---------- mise ze stavebnice jen pro beta2 (beta2/mise-b2.js, window.PP_MISB2): do MISX (mimo MISD a menu kampaně) ----------
function zonMisReg(){
  var L=Array.isArray(window.PP_MISB2)?window.PP_MISB2:[];
  L.forEach(function(d){if(!d||typeof d!=='object'||typeof d.id!=='string')return;var E=misCheck(d);if(E.length){console.warn('Mise '+d.id+' neprošla kontrolou: '+E.join('; '));return;}MISX[d.id]=d;});
  var b=$('zmis');if(b){b.hidden=!MAP2.on||!MISX.b2_staromak;b.addEventListener('click',function(){if(!MREADY){loadNote();return;}menuFac='pra';misLoad('b2_staromak');});}
  var b3=$('zmis3');if(b3){b3.hidden=!MAP2.on||!MISX.b2_most;b3.addEventListener('click',function(){if(!MREADY){loadNote();return;}menuFac='pra';misLoad('b2_most');});}
  var b4=$('zmis4');if(b4){b4.hidden=!MAP2.on||!MISX.b2_metro;b4.addEventListener('click',function(){if(!MREADY){loadNote();return;}menuFac='pra';misLoad('b2_metro');});}
  var b5=$('zmis5');if(b5){b5.hidden=!MAP2.on||!MISX.b2_povoden;b5.addEventListener('click',function(){if(!MREADY){loadNote();return;}menuFac='pra';misLoad('b2_povoden');});}
  var b2=$('zmis2');if(b2){b2.hidden=!MAP2.on||!MISX.b2_ruzyne;b2.addEventListener('click',function(){if(!MREADY){loadNote();return;}menuFac='pra';misLoad('b2_ruzyne');});}
}
window.__zon={get on(){return ZON.on;},get Z(){return ZONES;},get PR(){return PRESTIGE;},get ZB(){return ZB;},get ZDK(){return ZDK;},get data(){return ZDATA;},get ZLM(){return ZLM;},get man(){return ZMAN;},
  at:function(x,z){return zonAt(x,z);},trainK:function(t,ty){return zonTrainK(t,ty);},set sel(v){ZON.sel=v;},get sel(){return ZON.sel;},get mesh(){return ZON.mesh;}};
window.__ppLoaded.push('37-zony');
