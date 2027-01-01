'use strict';
// Pražská poušť (beta) – jádro hry, část 65-update-ovladani: update(dt), kamera, výběr a ovládání, povely issueCmd/execCmd, dotykové ovládání.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ---------- update ----------
var UPD_US=[];
function unitPush(a,b){
  var dx=a.x-b.x,dz=a.z-b.z;if(Math.abs(dx)>14||Math.abs(dz)>14||!a.def.air!==!b.def.air)return;var dd=Math.hypot(dx,dz),mn=a.r+b.r+.3;
  if(dd<mn&&dd>0.001){var ma=a.def.veh?(a.type==='scout'?3:7):1,mb=b.def.veh?(b.type==='scout'?3:7):1;if(a.team===b.team&&!a.path&&b.path)ma*=2;if(a.team===b.team&&!b.path&&a.path)mb*=2;var p=(mn-dd)*.85;a.x+=dx/dd*p*mb/(ma+mb);a.z+=dz/dd*p*mb/(ma+mb);b.x-=dx/dd*p*ma/(ma+mb);b.z-=dz/dd*p*ma/(ma+mb);}
  else if(dd<=0.001){a.x+=(SRND()-.5)*.2;a.z+=(SRND()-.5)*.2;}
}
function bldPush(a,c){var ex=a.x-c.x,ez=a.z-c.z,ed=Math.hypot(ex,ez),mm=c.r+a.r;if(ed<mm&&ed>0.001){a.x=c.x+ex/ed*mm;a.z=c.z+ez/ed*mm;}}
function update(dt){
  var i,j,e,list=ents.slice();
  if(WKRULE==='blesk'&&state==='play'&&time>1200){endGame(false,'time');return;}   // týdenní výzva Blesková válka: po 20 min porážka
  missionTick(dt);powerCalc();heroFrame(dt);
  sgBuild();processPaths();
  for(i=0;i<list.length;i++){
    e=list[i];if(e.dead)continue;
    if(e.b){
      if(e.prog<1){e.prog=Math.min(1,e.prog+dt/(e.def.bt||5));if(Math.random()<.03)auBuild(e.x,e.z);e.mesh.scale.y=.12+.88*e.prog;if(e.prog>=1)onBuilt(e);continue;}
      if(e.type==='pump'||e.type==='depot'){if(RULES.res2)e.yld=rsYieldE(e);else if(e.yld===undefined)e.yld=resYieldAt(e.type,e.x,e.z);var ryw=dt*e.yld*RES_Y*(!HUMAN[e.team]?DIFF[diff].inc:1);if(e.type==='pump')water[e.team]+=ryw;else fuel[e.team]+=ryw;}
      if(e.def.heal)healAround(e,dt);
      if(e.type==='silo')siloTick(e,dt);
      if(e.queue.length){
        var q=e.queue[0];if(reqOk(e.team,q.type)&&!(DEF[q.type].f&&!DEF[q.type].b&&rsDry(e.team,'f')))q.t+=dt*PW[e.team].k*(FACT[e.team]==='syn'?1.15:1)*heroTrainK(e.team,q.type)*zonTrainK(e.team,q.type);
        if(q.t>=DEF[q.type].bt){e.queue.shift();spawnFrom(e,q.type);}
      }
      if(e.def.wpn){
        e.cd-=dt*PW[e.team].k;
        if(e.target&&(e.target.dead||dist(e,e.target)-e.target.r>e.def.range||!fireLos(e,e.target)))e.target=null;
        if(!e.target&&(tickNo+e.id)%4===0)e.target=findEnemy(e,e.def.range);   // nečinná věž hledá cíl jen každý 4. tick (rozloženě podle id)
        if(e.target){
          e.mesh.userData.head.rotation.y=Math.atan2(e.target.x-e.x,e.target.z-e.z)-e.mesh.rotation.y;
          if(e.cd<=0){fire(e,e.target);e.cd=e.def.cd;}
        }
      }
    }else{
      if(e.team===NEUT)continue;   // neutrální: stojí, nestřílí (čekají na nábor)
      if(e.type==='harv')harvAI(e,dt);
      else if(e.order&&e.order.type==='board')boardAI(e,dt);
      else if(e.order&&e.order.type==='garr')garAI(e,dt);   // obsazení budovy (38-budovy-vyska)
      else if(e.order&&e.order.type==='bcharge')brgAI(e,dt);   // nálož na most (39-mosty)
      else if(e.order&&e.order.type==='metro')metAI(e,dt);   // přesun metrem (41-metro)
      else if(e.order&&e.order.type==='mine')metMineAI(e,dt);   // mina na vstupu do metra (41-metro)
      else if(e.def.airx)airAI(e,dt);   // pokročilé letectvo Ruzyně (60-simulace)
      else if(e.type==='mech'||e.type==='medic')supAI(e,dt);
      else if(e.type==='engi')engiAI(e,dt);
      else combatAI(e,dt);
    }
  }
  garSim(dt);   // posádky budov střílí (38-budovy-vyska)
  metSim();   // cestující metra, blokace vstupů (41-metro)
  var us=UPD_US;us.length=0;
  for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||e.b)continue;e.uix=us.length;us.push(e);}
  for(i=0;i<us.length;i++){us[i].px0=us[i].x;us[i].pz0=us[i].z;}
  // odpuzování jednotek a kolize s budovami přes mřížku (místo všech dvojic O(U²) a všech budov): dvojice (a,b) jen jednou, b s vyšším pořadím v us
  for(i=0;i<us.length;i++){
    var a=us[i],ox=a.px0,oz=a.pz0;
    sgRange(a.x,a.z,14+SG_RMAX);
    for(var gj=SGJ0;gj<=SGJ1;gj++)for(var gi=SGI0;gi<=SGI1;gi++){var gc=gj*SGN+gi;for(var gq=SGH[gc];gq<SGH[gc+1];gq++){var b=SGE[SGL[gq]];if(b.dead)continue;if(b.b){if(!a.def.air)bldPush(a,b);}else if(b.uix>i&&us[b.uix]===b)unitPush(a,b);}}
    for(var gn=0;gn<SGNEW.length;gn++){var b2=SGNEW[gn];if(b2.dead)continue;if(b2.b){if(!a.def.air)bldPush(a,b2);}else if(b2.uix>i&&us[b2.uix]===b2)unitPush(a,b2);}
    if(!a.def.air&&!walkable(a.x,a.z)){if(walkable(ox,oz)){a.x=ox;a.z=oz;}else{a.unT=(a.unT||0)+dt;if(a.unT>.4){a.unT=0;unstick(a,false);}}}else a.unT=0;
    if(a.def.veh&&(Math.abs(a.x-(a.lx||0))+Math.abs(a.z-(a.lz||0))>.01))crushTrees(a);
    a.x=cl(a.x,-HALF+8,HALF-8);a.z=cl(a.z,-HALF+8,HALF-8);
    if(a.wantFace!==null){
      var df=((a.wantFace-a.face+Math.PI*3)%(Math.PI*2))-Math.PI;a.face+=df*Math.min(1,dt*(a.def.veh?4:10));
      a.mesh.rotation.y=a.face;
    }
    var ud=a.mesh.userData,mv=Math.hypot(a.x-(a.lx===undefined?a.x:a.lx),a.z-(a.lz===undefined?a.z:a.lz));a.lx=a.x;a.lz=a.z;
    if(a.def.veh&&!a.def.air&&mv>0){a.trk=(a.trk||0)+mv;if(a.trk>1.7){a.trk=0;if(a.team===ME||visNow(a.x,a.z))trackMark(a);}}
    if(a.def.veh&&!a.def.air&&mv>dt*1.3&&(a.team===ME||visNow(a.x,a.z))){a.dust=(a.dust||0)-dt;if(a.dust<=0){a.dust=.07+Math.random()*.05;dustPuff(a.x-Math.sin(a.face)*a.r*.9,H(a.x,a.z)+.6,a.z-Math.cos(a.face)*a.r*.9,Math.min(2.2,a.r*.5+.5));}}
    if(ud.legL){if(mv>.002){a.walk=(a.walk||0)+mv*3.4;a.sw=Math.sin(a.walk)*.65;}else a.sw=(a.sw||0)*.8;ud.legL.rotation.x=a.sw;ud.legR.rotation.x=-a.sw;}
    else if(ud.anim)ugAnimTick(a,ud.anim,mv,dt);
    if(ud.head&&a.def.veh){if(!a.aiming)ud.head.rotation.y*=Math.max(0,1-dt*2);a.aiming=0;}
    if(a.def.air)a.alt=Math.min(a.def.alt,(a.alt||0)+dt*8);
    var gy=(a.def.air?H(a.x,a.z):brgH(a.x,a.z))+(a.def.air?a.alt+Math.sin(anim*1.5+a.id)*.6:0);a.mesh.position.set(a.x,gy,a.z);   // brgH: na mostě mostovka (39-mosty)
    a.ix1=a.x;a.iy1=gy;a.iz1=a.z;a.ir1=a.mesh.rotation.y;if(a.ix0===undefined){a.ix0=a.ix1;a.iy0=gy;a.iz0=a.z;a.ir0=a.ir1;}
    if(a.def.air){a.mesh.rotation.order='YXZ';a.mesh.rotation.x+=((mv>.05?.14:0)-a.mesh.rotation.x)*Math.min(1,dt*3);}
    if(a.def.veh){ // náklon podle svahu
      var fx2=Math.sin(a.face),fz2=Math.cos(a.face),L=a.r*1.1;
      var pitch=Math.atan2(brgH(a.x+fx2*L,a.z+fz2*L)-brgH(a.x-fx2*L,a.z-fz2*L),2*L);
      a.mesh.rotation.x=0;a.mesh.rotation.order='YXZ';a.mesh.rotation.x=-pitch;
    }
  }
  for(i=0;i<ents.length;i++){
    e=ents[i];if(e.dead)continue;var ud2=e.mesh.userData;
    if(ud2.blink)ud2.blink.visible=Math.sin(anim*7+e.id)>0;
    if(!shownP(e)||(e.team!==ME&&!visNow(e.x,e.z)))continue;
    if(e.hp<e.maxhp*.5){e.smk=(e.smk||0)-dt;if(e.smk<=0){e.smk=e.b?.16:.28;puff(e.x+(Math.random()-.5)*e.r,eH(e)+(e.b?e.r*.5+3:2),e.z+(Math.random()-.5)*e.r,0x2c2927,e.b?2.8:1.1,e.b?3:1.8,e.b?12:5);}}
    if(e.hp<e.maxhp*.3){e.fir=(e.fir||0)-dt;if(e.fir<=0){e.fir=e.b?.07:.14;fireLick(e.x+(Math.random()-.5)*e.r*.8,eH(e)+(e.b?e.r*.4+2:1.4),e.z+(Math.random()-.5)*e.r*.8,e.b?Math.min(5,e.r*.22+1.2):.9);}}
    if(e.type==='power'&&e.prog>=1){e.smk3=(e.smk3||0)-dt;if(e.smk3<=0){e.smk3=.35;puff(e.x+4,H(e.x,e.z)+14,e.z+3,0xf0f0f0,2.2,3.5,10);}}
    if(e.type==='refinery'&&e.prog>=1){e.smk2=(e.smk2||0)-dt;if(e.smk2<=0){e.smk2=.3;var ry=e.mesh.rotation.y,lx=-11,lz=-5;puff(e.x+lx*Math.cos(ry)+lz*Math.sin(ry),H(e.x,e.z)+25,e.z-lx*Math.sin(ry)+lz*Math.cos(ry),0xe8e2d6,1.6,3,12);}}
  }
  ents=ents.filter(function(x){return !x.dead;});
  wormUpdate(dt);
  updateShots(dt);
  updateCollapse(dt);
  sectorUpdate(dt);if(state!=='play')return;
  zonSim(dt);   // zóny dominant (beta2, 37-zony)
  brgSim(dt);   // nálože na mostech (39-mosty)
  aiT+=dt;if(aiT>=1.2){aiT=0;for(AIT=0;AIT<=NEN;AIT++)if(!HUMAN[AIT])aiTick();AIT=1;}
  for(i=0;i<fields.length;i++){
    var f=fields[i],r=Math.round(f.amt/f.max*20);
    if(r!==f.last){f.last=r;var s=f.amt<=0?0.01:.3+.7*f.amt/f.max;f.mesh.scale.set(1,s,1);f.mesh.visible=f.amt>0;}
  }
}

// ---------- kamera ----------
var shadowsOn=true;
var _shS=0,_shM=0,_shT=new THREE.Vector3(),_shX=new THREE.Vector3(),_shY=new THREE.Vector3();
function pitchOf(d){return .52+.5*cl((d-40)/1600,0,1);}
// beta2: volná kamera. cam.pa = automatický náklon podle zoomu (pitchOf), jinak ruční cam.pt (cíl) a cam.pitch (plynule k cíli).
var PMIN=.21,PMAX=Math.PI/2,DMIN=35,DMAX=9000,BMAXK=1.1;   // BMAXK: nejvyšší oddálení v bitvě = BMAXK × polovina výseku
var _camUp=new THREE.Vector3();
function camSet(x,z,dist,yaw,pitch){   // okamžité nastavení kamery (testy, nástroje); pitch jen číslo = ruční náklon
  cam.x=x;cam.z=z;cam.dist=cl(dist,DMIN,DMAX);cam.yaw=yaw;
  if(typeof pitch==='number'){cam.pa=false;cam.top=false;cam.pt=cam.pitch=cl(pitch,PMIN,PMAX);}else{cam.pa=true;cam.top=false;}
}
function camTilt(dp){   // ručně změní náklon o dp rad (okamžitě), vypne automatiku
  if(cam.pa)cam.pitch=pitchOf(cam.dist);
  cam.pa=false;cam.top=false;cam.pt=cam.pitch=cl(cam.pitch+dp,PMIN,PMAX);
}
function camTop(){   // Home: pohled shora (90°) ↔ předchozí náklon
  if(cam.top){cam.top=false;cam.pa=cam.sv.pa;cam.pt=cam.sv.p;}
  else{cam.sv={pa:cam.pa,p:cam.pa?pitchOf(cam.dist):cam.pitch};if(cam.pa)cam.pitch=cam.sv.p;cam.top=true;cam.pa=false;cam.pt=PMAX;}
}
function camAuto(){cam.pa=true;cam.top=false;}
function camNorth(){cam.yaw=0;}
function updateCam(dt){
  var sp=(cam.dist<=2100?cam.dist*1.1:2310+(cam.dist-2100)*.5)*dt;
  var fx2=-Math.sin(cam.yaw),fz2=-Math.cos(cam.yaw),rx=Math.cos(cam.yaw),rz=-Math.sin(cam.yaw);
  var shf=keys.ShiftLeft||keys.ShiftRight;
  if(keys.KeyW||keys.ArrowUp){cam.x+=fx2*sp;cam.z+=fz2*sp;}
  if(keys.KeyS||keys.ArrowDown){cam.x-=fx2*sp;cam.z-=fz2*sp;}
  if(keys.KeyA||keys.ArrowLeft){cam.x-=rx*sp;cam.z-=rz*sp;}
  if(keys.KeyD||keys.ArrowRight){cam.x+=rx*sp;cam.z+=rz*sp;}
  if(shf){if(keys.KeyQ)camTilt(-1*dt);if(keys.KeyE)camTilt(1*dt);}
  else{if(keys.KeyQ)cam.yaw+=1.4*dt;if(keys.KeyE)cam.yaw-=1.4*dt;}
  if(keys.PageUp)camTilt(1*dt);if(keys.PageDown)camTilt(-1*dt);
  if(edgeOn&&state==='play'&&mouseIn&&!drag&&!rot&&!aim){var EM=18,ex=EDX<EM?-1:(EDX>innerWidth-EM?1:0),ez=EDY<EM?1:(EDY>innerHeight-EM?-1:0);if(helpOn||!document.hasFocus())ex=ez=0;
    if(ex||ez){cam.x+=(rx*ex+fx2*ez)*sp*.9;cam.z+=(rz*ex+fz2*ez)*sp*.9;}}
  if(W2.on)W2.clampCam();else{cam.x=cl(cam.x,-HALF,HALF);cam.z=cl(cam.z,-HALF,HALF);}   // režim Mapa Prahy (32-svet): obálka dat terénu
  if(!W2.on){var dmB=Math.max(900,HALF*BMAXK);if(cam.dist>dmB)cam.dist=dmB;}   // bitva: výsek má pořád vyplňovat většinu obrazu (okolí je jen tmavý kontext)
  if(cam.pa)cam.pitch=pitchOf(cam.dist);
  else if(cam.pitch!==cam.pt){var dp=cam.pt-cam.pitch;cam.pitch=Math.abs(dp)<.002?cam.pt:cam.pitch+dp*Math.min(1,dt*9);}
  shake=Math.max(0,shake-dt*.15);
  var sk=shake*Math.min(cam.dist,300)*.05,sx=(Math.random()-.5)*sk,sz=(Math.random()-.5)*sk;
  var HC=W2.on?W2.hCam:H,gy=HC(cam.x,cam.z),p=cam.pitch;
  var px=cam.x+Math.sin(cam.yaw)*Math.cos(p)*cam.dist,pz=cam.z+Math.cos(cam.yaw)*Math.cos(p)*cam.dist,py=gy+Math.sin(p)*cam.dist;
  py=Math.max(py,HC(px,pz)+8);
  camera.position.set(px+sx,py,pz+sz);
  camera.up.set(-Math.sin(cam.yaw),0,-Math.cos(cam.yaw));   // „nahoru“ na obrazovce = vpřed po zemi, takže pohled kolmo shora není degenerovaný
  camera.lookAt(cam.x+sx,gy,cam.z+sz);
  var nr=Math.max(1,Math.round(cam.dist*.012)),fr=Math.max(14000,Math.round(cam.dist*2.5/100)*100+9000);
  if(W2.on)return;   // mapa Prahy: hloubku scény, mlhu a stíny nastaví W2 (32-svet)
  if(camera.near!==nr||camera.far!==fr){camera.near=nr;camera.far=fr;camera.updateProjectionMatrix();}
  var wsf=1-.72*WX.k-.4*WX.r,fk=1+1.2*cl((p-.8)/.77,0,1);   // shora a z velké výšky je mlha slabší
  scene.fog.near=(cam.dist*2.2+600)*wsf*fk;scene.fog.far=(cam.dist*5+3500)*wsf*fk;
  if(!LOWQ){scene.fog.near*=.72;scene.fog.far*=.9;}   // C3: okolí výseku se dřív ztrácí ve světlém oparu místo tmavého hrubého terénu
  // změna kvality za běhu (qAutoFrame high -> mid): jiný druh slunce (kaskády / jedna mapa)
  if(csmOn()!==(SUNK==='csm'))sunBuild();
  if(SUNK==='csm'){
    // kaskádové stíny (SunLight): dosah R po skocích ×1,25 (velikost texelu se při plynulém zoomu nemění každý snímek), kaskády si dosadí
    // frustum kamery samy a přichytávají se na mřížku texelů, takže stíny neplavou při posunu ani otáčení
    var R=Math.min(1800,60*Math.pow(1.25,Math.ceil(Math.log(Math.max(1,(cam.dist*1.7+240)/60))/Math.log(1.25)-1e-6)));
    sun.shadow.camera.far=R;sun.position.copy(SUNDIR);
    sun.castShadow=shadowsOn&&cam.dist<1300;
    if(sun.castShadow)csmTreesSync();else csmTreesOff();
    return;
  }
  // stíny kolem středu pohledu
  // rozsah S po skocích (násobky 1,25), aby se velikost texelu neměnila každý snímek při plynulém zoomu
  var S=Math.min(1400,60*Math.pow(1.25,Math.ceil(Math.log(Math.max(1,(cam.dist*1.35+60)/60))/Math.log(1.25)-1e-6)));
  var sc=sun.shadow.camera;
  if(S!==_shS||SHM!==_shM){_shS=S;_shM=SHM;sc.left=-S;sc.right=S;sc.top=S;sc.bottom=-S;sc.near=1;sc.far=Math.min(4000,1500+S*1.6+400);sc.updateProjectionMatrix();
    var tex=2*S/SHM;sun.shadow.bias=-0.4/(sc.far-sc.near);sun.shadow.normalBias=Math.min(1.6,Math.max(0.12,tex*1.1));}
  var so=cam.pa?.15:.2*Math.cos(p),tx=cam.x-Math.sin(cam.yaw)*cam.dist*so,tz=cam.z-Math.cos(cam.yaw)*cam.dist*so;
  // přichycení cíle na mřížku texelů v osách stínové kamery (x = up × SUNDIR, y = SUNDIR × x), jinak stíny při posunu plavou
  _shT.set(tx,gy,tz);
  _shX.set(SUNDIR.z,0,-SUNDIR.x);var lx=_shX.length();if(lx>1e-4){_shX.multiplyScalar(1/lx);_shY.crossVectors(SUNDIR,_shX);
    var texl=2*S/SHM,dx=_shT.dot(_shX),dy=_shT.dot(_shY);
    _shT.addScaledVector(_shX,Math.round(dx/texl)*texl-dx).addScaledVector(_shY,Math.round(dy/texl)*texl-dy);}
  sun.target.position.copy(_shT);sun.position.set(_shT.x+SUNDIR.x*1500,_shT.y+SUNDIR.y*1500,_shT.z+SUNDIR.z*1500);
  sun.castShadow=shadowsOn&&cam.dist<1300;
}

// ---------- výběr a ovládání ----------
var _v=new THREE.Vector3();
function toScreen(x,y,z){_v.set(x,y,z).project(camera);return{x:(_v.x*.5+.5)*innerWidth,y:(-_v.y*.5+.5)*innerHeight,z:_v.z};}
function ppuAt(x,y,z){var d=camera.position.distanceTo(_v.set(x,y,z));return innerHeight/(2*Math.tan(camera.fov*Math.PI/360)*d);}
var _o=new THREE.Vector3(),_d=new THREE.Vector3();
function groundAt(sx,sy){
  ray.setFromCamera({x:sx/innerWidth*2-1,y:-(sy/innerHeight)*2+1},camera);
  _o.copy(ray.ray.origin);_d.copy(ray.ray.direction);
  var t=0,step=Math.max(2,cam.dist/150),smax=Math.max(step,cam.dist/15),prev=0,maxT=cam.dist*8+4000;
  if(_o.y-H(_o.x,_o.z)<0)return null;
  while(t<maxT){
    t+=step;var x=_o.x+_d.x*t,y=_o.y+_d.y*t,z=_o.z+_d.z*t;
    if(y<H(x,z)){
      var lo=prev,hi=t;
      for(var k=0;k<14;k++){var m=(lo+hi)/2;if(_o.y+_d.y*m<H(_o.x+_d.x*m,_o.z+_d.z*m))hi=m;else lo=m;}
      return new THREE.Vector3(_o.x+_d.x*hi,0,_o.z+_d.z*hi);
    }
    prev=t;step=Math.min(step*1.02,smax);
  }
  return null;
}
var ray=new THREE.Raycaster();
function screenR(e){var y=eH(e),s=toScreen(e.x,y+(e.b?6:1),e.z);s.r=Math.max(e.b?(TOUCH?22:14):(TOUCH?17:9),e.r*ppuAt(e.x,y,e.z)*1.25);return s;}
function pickEntity(sx,sy,filter){
  var best=null,bd=1e9;
  for(var i=0;i<ents.length;i++){
    var e=ents[i];if(e.dead||(filter&&!filter(e))||!shownP(e))continue;
    var s=screenR(e);if(s.z>1)continue;
    var d=Math.hypot(s.x-sx,s.y-sy)/s.r;
    if(d<=1&&d<bd){bd=d;best=e;}
  }
  return best;
}
function setSel(list){selection=list;if(list&&list.length)BRG.sel=-1;if(list&&list.length){var f0=list.find(function(x){return x.team===ME;});if(f0)auSel(f0.b?'b':(f0.def.veh||f0.def.air?'v':'i'));}if(list&&list.some(function(x){return x.hero&&x.team===ME;}))heroSay(ME,'sel');subAll=null;subI=-1;clearPending();refreshPanel();hcT=0;hoverCur(mouse.x,mouse.y);}
function finishSelect(d){
  var x0=Math.min(d.x0,d.x1),x1=Math.max(d.x0,d.x1),y0=Math.min(d.y0,d.y1),y1=Math.max(d.y0,d.y1),i;
  if(x1-x0<6&&y1-y0<6){
    var p=pickEntity(d.x1,d.y1,null);
    if(p){
      if(d.shift&&p.team===ME&&selection.length&&selection[0].team===ME){
        var idx=selection.indexOf(p);var ns=selection.slice();if(idx>=0)ns.splice(idx,1);else ns.push(p);setSel(ns);
      }else setSel([p]);
    }else{var bq=pickBuilding(d.x1,d.y1);if(bq&&!d.shift)setSel([bq]);else if(!d.shift&&!brgSelPick(d.x1,d.y1)&&!metSelPick(d.x1,d.y1))setSel([]);}
    return;
  }
  var us=[],bs=[];
  for(i=0;i<ents.length;i++){
    var e=ents[i];if(e.dead||e.team!==ME)continue;
    var s=toScreen(e.x,eH(e)+1,e.z);
    if(s.z<=1&&s.x>=x0&&s.x<=x1&&s.y>=y0&&s.y<=y1)(e.b?bs:us).push(e);
  }
  var res=us.length?us:bs;
  if(d.shift){res=selection.filter(function(q){return q.team===ME;}).concat(res.filter(function(q){return selection.indexOf(q)<0;}));}
  setSel(res);
}
var FSTAMP=0;
function formation(units,x,z,type){
  var n=units.length,cols=Math.ceil(Math.sqrt(n)),rows=Math.ceil(n/cols);
  var sp=units.some(function(u){return u.def.veh;})?11:3;
  var stamp=time+(++FSTAMP)*1e-7;   // jedinečná značka skupiny (deterministicky, bez náhody)
  var used=new Set();   // formace jen do dosažitelných buněk: místo v budově nebo v jiné souvislé oblasti → nejbližší volná buňka oblasti jednotky
  units.forEach(function(u,i){
    var cx=i%cols,cy2=Math.floor(i/cols);
    u.order={type:type,x:cl(x+(cx-(cols-1)/2)*sp,-HALF+20,HALF-20),z:cl(z+(cy2-(rows-1)/2)*sp,-HALF+20,HALF-20)};
    if(!u.def.air){var lab=navRegOf(u.x,u.z),oc=navCell(u.order.x,u.order.z);
      if(lab>0&&!(oc>=0&&NREG[oc]===lab&&DYN[oc]===0)){var rq=navReach(u.order.x,u.order.z,lab,used);if(rq){u.order.x=rq[0];u.order.z=rq[1];oc=rq[2];}}
      if(oc>=0)used.add(oc);}
    u.target=null;u.goal=null;
    requestPath(u,u.order.x,u.order.z);u.pathT=stamp;
  });
}
// Vstup hráče se nemění přímo: UI udělá rychlou kontrolu (hlášky pro ME) a pošle povel přes issueCmd, simulace ho provede v dalším ticku (execCmd).
function idsOf(list){return list.map(function(e){return e.id;});}
function command(sx,sy,shift,forceMove){
  var sel=selection.filter(function(e){return e.team===ME&&!e.dead;});
  if(!sel.length)return;
  var g=groundAt(sx,sy);if(!g)return;auCmd();
  var units=sel.filter(function(e){return !e.b;});
  if(units.some(function(u){return u.hero&&u.team===ME;}))heroSay(ME,(shift&&!forceMove)?'atk':'move');
  if(!units.length){
    issueCmd({c:'rl',ids:idsOf(sel.filter(function(b){return b.def.produces&&b.def.produces.length;})),x:g.x,z:g.z});
    marker(g.x,g.z,0x7dff8a);msg('Shromaždiště nastaveno',1500);return;
  }
  var ids=idsOf(units);
  if(!forceMove){   // vlastní cíl: transportér = nastoupit (pěšáci), poškozená jednotka / budova = opravit, ošetřit (opravář, zdravotník, ženista)
    var ow=pickEntity(sx,sy,function(e){return e.team===ME&&!e.osm;});
    if(ow&&ow.def.cap&&units.indexOf(ow)<0&&units.some(function(u){return cargoOk(ow,u);})){issueCmd({c:'ld',ids:ids,tid:ow.id});marker(ow.x,ow.z,0x7dff8a);return;}
    if(ow&&units.some(function(u){return SUPK[u.type]&&supOk(u,ow);})){issueCmd({c:'at',ids:ids,tid:ow.id,x:g.x,z:g.z});marker(ow.x,ow.z,0x7dff8a);return;}
  }
  var en=forceMove?null:pickEntity(sx,sy,function(e){return e.team!==ME&&e.team!==NEUT;});   // neutrální (nábor) se neútočí: klik = přesun k nim
  if(!forceMove&&!en&&!shift&&metCmdUI(sx,sy,units))return;   // pravý klik na vstup do metra: nástup zde (41-metro)
  if(shift&&!forceMove&&!en&&brgCmdUI(sx,sy,units))return;   // režim Zaútočit + most = útok na most (39-mosty)
  if(!forceMove&&!en&&garCmdUI(sx,sy,units))return;   // pěchota + budova = obsadit (38-budovy-vyska)
  if(!forceMove&&!en&&units.some(function(u){return u.def.wpn;})){var bt=pickBuilding(sx,sy);if(bt){en=bt;msg('Útok na budovu: '+bt.def.name,1500);}}
  if(en){
    var ca={c:'at',ids:ids,x:g.x,z:g.z};if(en.osm)ca.tb=BINFO.indexOf(en);else ca.tid=en.id;
    issueCmd(ca);marker(en.x,en.z,0xff5a4a);return;
  }
  var f=fieldAt(g.x,g.z);
  issueCmd({c:shift?'am':'mv',ids:ids,x:g.x,z:g.z});
  if(f)marker(f.x,f.z,0xbfe3ff);else marker(g.x,g.z,shift?0xff9a3a:0x7dff8a);
}
function fieldAt(x,z){for(var i=0;i<fields.length;i++){if(fields[i].amt>0&&Math.hypot(fields[i].x-x,fields[i].z-z)<fields[i].r+8)return fields[i];}return null;}
function startPlace(type){
  if(!reqOk(ME,type)){msg('Podmínka: '+reqText(type),2000);return;}
  if(resDeny(ME,type))return;
  cancelPlace();
  var ghost=holoGhost(type);scene.add(ghost);
  placing={type:type,ghost:ghost,ok:false,x:0,z:0};
  msg(type==='airbase'?'Klikni na prozkoumané volné místo uvnitř zóny Letiště Ruzyně (Letecká základna). Esc / pravé tlačítko = zrušit.':'Klikni na prozkoumané volné místo do 350 m od svých budov ('+DEF[type].name+'). Esc / pravé tlačítko = zrušit.',3000);
}
function cancelPlace(){if(placing){scene.remove(placing.ghost);placing=null;}if(pendingBuild&&typeof clearPending==='function'){clearPending();refreshPanel();}}
function tryPlace(sx,sy){
  if(!placing)return;
  var g=groundAt(sx,sy);if(!g)return;
  if(placing.type==='airbase'&&!zonAirOk(ME,g.x,g.z,DEF.airbase.r)){msg('Letecká základna se staví jen uvnitř zóny Letiště Ruzyně, kterou držíš.',3000);return;}
  if(!validSpot(ME,placing.type,g.x,g.z)){msg('Sem stavět nejde (domy, cesty a voda překáží, nebo je to daleko od základny)',2200);return;}
  var t=placing.type;
  if(resDeny(ME,t)){cancelPlace();return;}
  issueCmd({c:'bd',t:t,x:g.x,z:g.z});auChime('place');cancelPlace();
}
function trainBest(cands,type){   // budova s nejkratší frontou (při shodě první v pořadí), společné pro UI i execCmd
  var best=null;
  cands.forEach(function(b){
    if(!b.b||b.dead||b.prog<1||!b.def.produces||b.def.produces.indexOf(type)<0)return;
    if(!best||b.queue.length<best.queue.length)best=b;
  });
  return best;
}
function train(type){
  if(type==='hero'&&heroQueued(ME)){msg('Velitel už se verbuje.',1500);auChime('deny');return;}
  var cands=selection.filter(function(b){return b.team===ME&&b.b&&!b.dead&&b.prog>=1&&b.def.produces&&b.def.produces.indexOf(type)>=0;});
  var best=trainBest(cands,type);
  if(!best)return;
  if(!reqOk(ME,type)){msg('Podmínka: '+reqText(type),2000);return;}
  if(best.queue.length>=5){msg('Fronta je plná',1200);return;}
  if(popOf(ME)+best.queue.length>=popCap(ME)){msg('Dosažen limit jednotek',1500);return;}
  if(resDeny(ME,type))return;
  issueCmd({c:'tr',t:type,ids:idsOf(cands)});
}

// ---------- povely (vstup hráče pro simulaci, základ lockstep multiplayeru) ----------
// issueCmd(cmd) → fronta CMDQ s plánovaným tickem → simTick na začátku provede povely aktuálního ticku přes execCmd(tým, povel) ve stabilním pořadí (tick, tým, pořadí přidání).
// NETHOOK: úkol 5 (síť) sem dá funkci, která povel převezme a naplánuje sama (vrátí true). Bez ní (hra jednoho hráče) cmdLocal = další tick.
var CMDQ=[],tickNo=0,cmdSeq=0,NETHOOK=null;
function issueCmd(cmd){if(!cmd||typeof cmd!=='object')return;if(NETHOOK&&NETHOOK(cmd))return;cmdLocal(cmd);}
function cmdLocal(cmd){if(paused&&!NETHOOK){PATHPRI++;try{execCmd(ME,cmd);}catch(er){console.warn('Povel selhal:',er);}PATHPRI--;return;}cmdPush(ME,tickNo+1,cmd);}   // SP pauza: hned (jinak by se povel provedl až po pauze a UI by počítalo se starými surovinami)
function cmdPush(team,tk,cmd){CMDQ.push({tk:tk,team:team,seq:cmdSeq++,c:cmd});}
function cmdRun(){   // volá simTick po zvýšení tickNo
  if(!CMDQ.length)return;
  var due=[],rest=[],i;
  for(i=0;i<CMDQ.length;i++)(CMDQ[i].tk<=tickNo?due:rest).push(CMDQ[i]);
  if(!due.length)return;
  CMDQ=rest;
  due.sort(function(a,b){return a.tk-b.tk||a.team-b.team||a.seq-b.seq;});
  PATHPRI++;   // cesty z povelů hráčů mají ve frontě přednost (requestPath)
  for(i=0;i<due.length;i++){try{execCmd(due[i].team,due[i].c);}catch(err){console.warn('povel zahozen',due[i].c,err);}}
  PATHPRI--;
}
function flushCmds(){var t=tickNo;tickNo=1e9;cmdRun();tickNo=t;}   // jen testy: provede všechny čekající povely hned
function cmdXZ(c){return typeof c.x==='number'&&typeof c.z==='number'&&isFinite(c.x)&&isFinite(c.z)&&Math.abs(c.x)<=HALF&&Math.abs(c.z)<=HALF;}
function entById(id){for(var i=0;i<ents.length;i++)if(ents[i].id===id)return ents[i];return null;}
// jednotky / budovy týmu podle id (cizí, mrtvé, neexistující a duplicitní se tiše vynechají); wantB: true = jen budovy, false = jen jednotky
// index id → entita se staví jednou na povel (O(N + ids), ne O(N × ids) jako entById pro každé id); ENTIX/ENTSEEN se znovu používají
var ENTIX=new Map(),ENTSEEN=new Set();
function cmdEnts(team,ids,wantB){
  var out=[];if(!Array.isArray(ids)||!ids.length)return out;
  ENTIX.clear();ENTSEEN.clear();for(var k=0;k<ents.length;k++)ENTIX.set(ents[k].id,ents[k]);
  for(var i=0;i<ids.length&&i<400;i++){var id=ids[i];if(typeof id!=='number'||ENTSEEN.has(id))continue;var e=ENTIX.get(id);
    if(!e||e.dead||e.team!==team)continue;if(wantB!==undefined&&!!e.b!==wantB)continue;ENTSEEN.add(id);out.push(e);}
  ENTIX.clear();
  return out;
}
function execCmd(team,c){
  if(!c||typeof c!=='object'||typeof c.c!=='string'||!(team===0||team===1||team===2))return false;
  var us,i;
  switch(c.c){
  case 'mv':case 'am':case 'at':{
    if(!cmdXZ(c))return false;us=cmdEnts(team,c.ids,false);if(!us.length)return false;
    us.forEach(function(u){u.hold=false;});
    if(c.c==='at'){
      var en=null;
      if(typeof c.tid==='number'){en=entById(c.tid);if(en&&(en.dead||en.team===NEUT))en=null;   // neutrální nejde napadnout: jen přesun
        if(en&&en.team===team){   // vlastní cíl: opravář / zdravotník / ženista ho opraví (ošetří), ostatní se jen přesunou
          var hl=us.filter(function(u){return SUPK[u.type]&&supOk(u,en);});
          hl.forEach(function(u){u.order={type:'repair',target:en};u.target=null;u.goal=null;u.path=null;u.heal=en;u.supP=null;});
          var rs0=us.filter(function(u){return hl.indexOf(u)<0;});if(rs0.length)formation(rs0,c.x,c.z,'move');
          return true;}}
      else if(typeof c.tb==='number'&&c.tb>=0&&c.tb<BINFO.length&&Math.floor(c.tb)===c.tb){en=BINFO[c.tb];var bk=fogIdx(en.x,en.z);if(en.dead||!us.some(function(u){return u.def.wpn;})||(HUMAN[team]&&!(bk>=0&&EXPS[team][bk])))en=null;}
      if(!en){formation(us,c.x,c.z,'move');return true;}   // cíl mezitím zanikl
      var fighters=us.filter(function(u){return u.def.dmg&&canHit(u,en);});
      fighters.forEach(function(u){u.order={type:'attack',target:en};u.target=en;u.goal=null;});
      var rest=us.filter(function(u){return fighters.indexOf(u)<0;});
      if(rest.length)formation(rest,c.x,c.z,'move');
      return true;
    }
    var f=fieldAt(c.x,c.z);
    if(f){
      us.forEach(function(u){if(u.type==='harv'){u.field=f;u.order=null;u.returning=false;u.path=null;u.goal=null;}});
      var oth=us.filter(function(u){return u.type!=='harv';});
      if(oth.length)formation(oth,c.x,c.z,'move');
      return true;
    }
    formation(us,c.x,c.z,c.c==='am'?'amove':'move');return true;}
  case 'ld':{   // pěšáci (ids) nastoupí do vlastního transportéru tid
    if(typeof c.tid!=='number')return false;var ap=entById(c.tid);if(!ap||ap.dead||ap.team!==team||!ap.cargo)return false;
    us=cmdEnts(team,c.ids,false).filter(function(u){return cargoOk(ap,u);});if(!us.length)return false;
    us.forEach(function(u){u.order={type:'board',target:ap};u.target=null;u.goal=null;u.path=null;u.hold=false;});return true;}
  case 'sr':case 'rc':{   // nálet bitevního letounu / přelet průzkumného letounu na bod (jen připravené jednotky v klidu)
    if(!cmdXZ(c))return false;var aty=c.c==='sr'?'strike':'recon',an=0;
    cmdEnts(team,c.ids,false).forEach(function(u){if(u.type!==aty)return;var v=u.av||(u.av=avNew(u));if(v.ph!==0||(aty==='strike'&&!v.rdy))return;
      u.hold=false;u.target=null;u.order={type:aty==='strike'?'strike':'recon',x:airClamp(c.x),z:airClamp(c.z)};an++;});
    return an>0;}
  case 'ab':return brgCmdAtk(team,c);   // útok na most (39-mosty)
  case 'bm':return brgCmdChg(team,c);   // nálož na most
  case 'mt':return metCmdGo(team,c);   // přesun pěchoty metrem (41-metro)
  case 'fw':return fldCmdWeir(team,c);   // otevřít jezy (43-povoden)
  case 'mn':return metCmdMine(team,c);   // mina na vstupu do metra
  case 'gb':return garCmd(team,c);   // obsadit budovu (38-budovy-vyska)
  case 'gx':return garCmdX(team,c);   // vyklidit budovu
  case 'ul':{   // posádka vybraných transportérů vystoupí
    var nu=0;cmdEnts(team,c.ids,false).forEach(function(a){if(a.cargo&&a.cargo.length){apcUnload(a,0);nu++;}});return nu>0;}
  case 'st':
    cmdEnts(team,c.ids,false).forEach(function(u){u.order=null;u.target=null;u.path=null;u.goal=null;u.hold=false;});return true;
  case 'hd':
    cmdEnts(team,c.ids,false).forEach(function(u){u.hold=true;u.order=null;u.path=null;u.goal=null;});return true;
  case 'rl':
    if(!cmdXZ(c))return false;
    cmdEnts(team,c.ids,true).forEach(function(b){if(b.def.produces&&b.def.produces.length)b.rally={x:c.x,z:c.z};});return true;
  case 'bd':
    if(typeof c.t!=='string'||BUILDS.indexOf(c.t)<0||!cmdXZ(c))return false;
    if(!reqOk(team,c.t)||!canPay(team,c.t)||!validSpot(team,c.t,c.x,c.z))return false;
    resPay(team,c.t);spawn(c.t,team,c.x,c.z,true);return true;
  case 'tr':{
    var t=c.t;if(typeof t!=='string'||TRAINS.indexOf(t)<0||!facOk(team,t)||(WKRULE&&wkBanned(team,t)))return false;
    if(t==='hero'&&heroQueued(team))return false;
    var best=trainBest(Array.isArray(c.ids)?cmdEnts(team,c.ids,true):ents.filter(function(b){return b.team===team;}),t);
    if(!best||!reqOk(team,t)||best.queue.length>=5||popOf(team)+best.queue.length>=popCap(team)||!canPay(team,t))return false;
    resPay(team,t);best.queue.push({type:t,t:0});return true;}
  case 'hc':{
    i=c.i;if(i!==0&&i!==1&&i!==2)return false;
    var ab=hkit(team).ab[i];
    if(ab.type==='ground'){if(!cmdXZ(c))return false;return heroCast(team,i,c.x,c.z);}
    return heroCast(team,i);}
  case 'sl':{
    if((c.k!=='nuke'&&c.k!=='salvo')||!cmdXZ(c)||typeof c.id!=='number')return false;
    var si=entById(c.id);if(!si||si.team!==team||si.type!=='silo')return false;
    return fireSilo(c.k,si,c.x,c.z);}
  case 'ht':
    if(typeof c.n!=='string'||c.n.length>4||!tnode(team,c.n))return false;
    return treeLearn(team,c.n);
  case 'hg':
    if(c.n!==1&&c.n!==2&&c.n!==3&&c.n!==4)return false;
    return heroGear(team,c.n);
  case 'secoff':   // po vítězství obsazením pokračovat do zničení nepřítele (jen SP, MP ho nenabízí)
    if(MP.on)return false;
    SECOFF=true;holdT=[0,0,0];msg('Pokračuješ v boji – zvítězíš zničením nepřátelského velitelství.',5000);return true;
  case 'ps':   // pauza pro všechny (připraveno pro multiplayer; ve hře jednoho hráče jde pauza dál okamžitě lokálně přes togglePause)
    paused=!!c.on;if(paused)msg('Pauza',600000);else $('banner').className='';return true;
  }
  return false;
}

cv.addEventListener('pointerdown',function(e){
  if(e.pointerType==='touch')return;
  if(state!=='play')return;
  if(e.altKey||e.button===1){rot={x:e.clientX,y:e.clientY,yaw:cam.yaw,p:cam.pa?pitchOf(cam.dist):cam.pitch,pm:false};try{cv.setPointerCapture(e.pointerId);}catch(_){}return;}
  var right=e.button===2||(e.button===0&&e.ctrlKey);
  if(right){if(hAim){cancelHAim();return;}if(aim){cancelAim();return;}if(cmdMode){setCmd(null);return;}if(placing){cancelPlace();return;}MET.alt=true;command(e.clientX,e.clientY,e.shiftKey);MET.alt=false;return;}
  if(e.button!==0)return;
  if(hAim){var hg=groundAt(e.clientX,e.clientY);if(hg&&heroAimOk(hg.x,hg.z)){issueCmd({c:'hc',i:hAim.i,x:hg.x,z:hg.z});cancelHAim();}return;}
  if(aim){var ag=groundAt(e.clientX,e.clientY);if(ag&&siloReady(aim.silo,aim.kind)){issueCmd({c:'sl',id:aim.silo.id,k:aim.kind,x:ag.x,z:ag.z});auCmd();cancelAim();}return;}
  if(cmdMode){var cm=cmdMode,mo=MET.org;if(!e.shiftKey)setCmd(null);if(cm==='garr'){garPick(e.clientX,e.clientY);return;}if(cm==='brga'){brgPickAtk(e.clientX,e.clientY);return;}if(cm==='met'||cm==='mine'){metPickCmd(cm,mo,e.clientX,e.clientY);return;}if(cm==='srun'||cm==='rfly'){airPick(cm,e.clientX,e.clientY);return;}command(e.clientX,e.clientY,cm==='attack',cm==='move');return;}
  if(placing){tryPlace(e.clientX,e.clientY);return;}
  drag={x0:e.clientX,y0:e.clientY,x1:e.clientX,y1:e.clientY,shift:e.shiftKey};
  try{cv.setPointerCapture(e.pointerId);}catch(_){}
});
cv.addEventListener('pointermove',function(e){if(e.pointerType==='touch')return;mouse.x=e.clientX;mouse.y=e.clientY;if(drag){drag.x1=e.clientX;drag.y1=e.clientY;}if(rot){cam.yaw=rot.yaw-(e.clientX-rot.x)*.006;var rdy=e.clientY-rot.y;if(rot.pm||Math.abs(rdy)>4){rot.pm=true;cam.pa=false;cam.top=false;cam.pt=cam.pitch=cl(rot.p-rdy*.005,PMIN,PMAX);}}hoverCur(e.clientX,e.clientY);});
// zelený kurzor „opravit / ošetřit / nastoupit“ nad vlastním cílem, se kterým vybrané jednotky umějí pracovat (jen UI)
var HEALCUR='url("data:image/svg+xml,'+encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' width='24' height='24'><path d='M9 2h6v7h7v6h-7v7H9v-7H2V9h7z' fill='#7dff8a' stroke='#0f3a14' stroke-width='1.6'/></svg>")+'") 12 12, pointer',hcT=0,hcOn=false;
function hoverCur(x,y){
  brgHover(x,y);   // jméno a hp mostu pod ukazatelem (39-mosty)
  metHover(x,y);   // vstup do metra pod ukazatelem (41-metro)
  if(state!=='play'||cmdMode||placing||aim||hAim||drag||rot)return;
  var now=performance.now();if(now-hcT<80)return;hcT=now;
  var sel=selection.filter(function(u){return u.team===ME&&!u.dead&&!u.b;}),on=false;
  if(sel.length){var ow=pickEntity(x,y,function(e){return e.team===ME&&!e.osm;});
    on=!!ow&&(sel.some(function(u){return SUPK[u.type]&&supOk(u,ow);})||(ow.def.cap&&sel.indexOf(ow)<0&&sel.some(function(u){return cargoOk(ow,u);})));}
  if(on!==hcOn){hcOn=on;cv.style.cursor=on?HEALCUR:'';}
}
cv.addEventListener('pointerup',function(e){
  if(e.pointerType==='touch')return;
  if(rot){rot=null;return;}
  if(!drag)return;drag.x1=e.clientX;drag.y1=e.clientY;
  var d=drag;drag=null;finishSelect(d);
});
cv.addEventListener('wheel',function(e){e.preventDefault();var k=e.ctrlKey?.012:.0022;cam.dist=cl(cam.dist*Math.exp(e.deltaY*k),DMIN,DMAX);},{passive:false});
window.addEventListener('contextmenu',function(e){e.preventDefault();});
window.addEventListener('keydown',function(e){
  keys[e.code]=true;
  if(['Space','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Tab','PageUp','PageDown','Home','End'].indexOf(e.code)>=0)e.preventDefault();
  if(e.ctrlKey||e.metaKey)return;
  var c=e.code;
  if(c==='F1'||(c==='Slash'&&e.shiftKey&&state==='play')){e.preventDefault();toggleHelp();return;}
  if(c==='KeyF'){toggleFS();return;}
  if((state==='pause'||MP.menu)&&(c==='Escape'||c==='KeyM')&&!helpOn&&!treeOn){resumeGame();return;}
  if(state!=='play'||MP.menu)return;
  if(treeOn&&(c==='Escape'||c==='KeyK')){toggleTree(false);return;}
  if(c==='Escape'){if(helpOn){toggleHelp();return;}if(hAim){cancelHAim();return;}if(aim){cancelAim();return;}if(cmdMode){setCmd(null);return;}if(pendingBuild){clearPending();refreshPanel();return;}if(placing)cancelPlace();else if(BRG.sel>=0){BRG.sel=-1;BRG.uik='';}else if(MET.sel>=0){MET.sel=-1;MET.uik='';}else if(ZON.sel>=0){ZON.sel=-1;ZON.ik='';zonUI();}else setSel([]);return;}
  if(c==='Space'){togglePause();return;}
  if(c==='Home'){camTop();return;}
  if(c==='End'){camAuto();return;}
  if(c==='KeyN'&&e.shiftKey){camNorth();return;}
  if(c==='KeyH'){var hq=ents.find(function(x){return x.team===ME&&x.type==='hq';});if(hq){cam.x=hq.x;cam.z=hq.z+40;}return;}
  if(c==='KeyM'){openMenu();return;}
  if(c==='Tab'){cycleSub();return;}
  if(c==='KeyP'){heroSelect();return;}
  if(c==='Enter'&&pendingBuild){var pt=pendingBuild;clearPending();startPlace(pt);refreshPanel();return;}
  if(c==='Minus'||c==='NumpadSubtract'){setSpeed(speed>=4?2:1);return;}
  if(c==='Equal'||c==='NumpadAdd'){setSpeed(speed<2?2:4);return;}
  var dm=/^Digit([0-9])$/.exec(c);
  if(dm){var gn=dm[1];
    if(e.shiftKey){GRP[gn]=selection.filter(function(x){return x.team===ME&&!x.dead&&!x.osm;}).map(function(x){return x.id;});msg('Skupina '+gn+': '+GRP[gn].length+' obj.',1200);return;}
    var gi=GRP[gn];
    if(gi&&gi.length){var nw=performance.now();recallGroup(gn,lastGrp===gn&&nw-lastGrpT<500);lastGrp=gn;lastGrpT=nw;}
    return;
  }
  var own=selection.filter(function(x){return x.team===ME&&!x.dead;});
  var hasU=own.some(function(x){return !x.b;}),silo=!hasU&&own.some(function(x){return x.type==='silo'&&x.prog>=1;});
  if(c==='Backquote'&&metKey(c,own))return;   // podzemní vrstva (41-metro)
  if(!hasU&&garKey(c))return;   // vyklidit vybranou budovu (38-budovy-vyska)
  if(hasU){
    if(c==='KeyO'&&garInfSel(own)){garAct('garr');return;}
    if(brgKey(c,own))return;   // Z = zničit most, N = nálož (39-mosty)
    if(metKey(c,own))return;   // R = metrem, V = zaminovat vstup (41-metro)
    var hi=['KeyY','KeyU','KeyI'].indexOf(c);var hh=own.some(function(x){return x.hero;});if(hi>=0&&hh){if(e.shiftKey)toggleTree(true);else heroAct(hi);return;}
    if(c==='KeyK'&&hh){toggleTree(true);return;}
    if(c==='KeyC')doAct('move');else if(c==='KeyT')doAct('attack');else if(c==='KeyG')doAct('hold');else if(c==='KeyX')doAct('stop');
    else if(c==='KeyB'||c==='KeyV'){var hasA=own.some(function(x){return x.def.cap;});if(hasA)doAct(c==='KeyB'?'load':'unload');}
    else if(c==='KeyJ'&&own.some(function(x){return x.type==='strike';}))doAct('srun');else if(c==='KeyL'&&own.some(function(x){return x.type==='recon';}))doAct('rfly');
    return;
  }
  if(silo){if(c==='KeyG')doAct('nuke');else if(c==='KeyT')doAct('salvo');return;}
  var ti=TKEYS.indexOf(c);
  if(ti>=0){var tb=visRow('trainRow')[ti];if(tb)train(tb.dataset.type);return;}
  var bi=misNoBase()?-1:BKEYS.indexOf(c);
  if(bi>=0){var bb=visRow('buildRow')[bi];if(bb)buildPick(bb.dataset.type);}
});
window.addEventListener('keyup',function(e){keys[e.code]=false;});
window.addEventListener('blur',function(){keys={};});
function togglePause(){if(MP.on){if(MP.play)mpPauseReq();return;}paused=!paused;if(paused)msg('Pauza (mezerník pokračuje)',600000);else $('banner').className='';}
function setSpeed(s){if(MP.on)s=1;speed=s;document.querySelectorAll('[data-sp]').forEach(function(b){b.className='tb'+(+b.dataset.sp===s?' on':'');});}
document.querySelectorAll('[data-sp]').forEach(function(b){b.addEventListener('click',function(){setSpeed(+b.dataset.sp);});});
$('sndbtn').addEventListener('click',function(){auToggle('snd');});$('musbtn').addEventListener('click',function(){auToggle('mus');});auButtons();
var SUN_DIRECT=4.4,HEMI_DIRECT=1.2,HEMI_POST=LIGHT_K.hemi; // přímý režim (bez postu): silnější světla, jinak ACES v rendereru zešedne den
function setPost(on){postOn=on&&!!composer;FOGPOST.value=postOn?1:0;renderer.toneMapping=postOn?THREE.NoToneMapping:THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.25;LIGHT_K.sun=postOn?SUN_POST:SUN_DIRECT;LIGHT_K.hemi=postOn?HEMI_POST:HEMI_DIRECT;$('fxbtn').className='tb'+(postOn?' on':'');}
$('fxbtn').addEventListener('click',function(){if(!composer)initPost();setPost(!postOn);resize();});
$('shbtn').addEventListener('click',function(){shadowsOn=!shadowsOn;this.className='tb'+(shadowsOn?' on':'');});
if(LOWQ){shadowsOn=false;$('shbtn').className='tb';$('fxbtn').style.display='none';}
// ---------- dotykové ovládání ----------
var tp={},single=null,gest=null,boxMode=false,amoveMode=false,lpT=null;
function tList(){return Object.keys(tp).map(function(k){return tp[k];});}
function tMid(a){return {x:(a[0].x+a[1].x)/2,y:(a[0].y+a[1].y)/2};}
function panBy(x0,y0,x1,y1){var g1=groundAt(x0,y0),g2=groundAt(x1,y1);if(g1&&g2){cam.x=cl(cam.x+g1.x-g2.x,-HALF,HALF);cam.z=cl(cam.z+g1.z-g2.z,-HALF,HALF);}}
function tap(x,y){
  if(cmdMode==='brga'){setCmd(null);brgPickAtk(x,y);return;}
  if(cmdMode==='met'||cmdMode==='mine'){var cm1=cmdMode,mo1=MET.org;setCmd(null);metPickCmd(cm1,mo1,x,y);return;}
  if(cmdMode==='srun'||cmdMode==='rfly'){var cm0=cmdMode;setCmd(null);airPick(cm0,x,y);return;}   // nálet / přelet klepnutím
  if(placing){mouse.x=x;mouse.y=y;tryPlace(x,y);return;}
  var p=pickEntity(x,y,null),own=selection.filter(function(q){return q.team===ME&&!q.dead;});
  if(p&&p.team===ME&&own.indexOf(p)<0&&(own.some(function(u){return SUPK[u.type]&&supOk(u,p);})||(p.def.cap&&own.some(function(u){return cargoOk(p,u);})))){command(x,y,false);return;}   // oprava / nastoupení klepnutím
  if(p&&p.team===ME){setSel([p]);return;}
  if(own.length){command(x,y,amoveMode);return;}
  if(p){setSel([p]);return;}
  var bq=pickBuilding(x,y);setSel(bq?[bq]:[]);
}
function longPress(){
  if(!single||single.moved)return;single.lp=true;
  var own=selection.filter(function(q){return q.team===ME&&!q.dead&&!q.b;});
  if(own.length){command(single.x,single.y,true);msg('Útok na cestě',1200);try{navigator.vibrate&&navigator.vibrate(25);}catch(_){}}
}
cv.addEventListener('pointerdown',function(e){
  if(e.pointerType!=='touch'||state!=='play')return;
  tp[e.pointerId]={x:e.clientX,y:e.clientY};try{cv.setPointerCapture(e.pointerId);}catch(_){}
  var a=tList();mouse.x=e.clientX;mouse.y=e.clientY;
  if(a.length===1){single={id:e.pointerId,x0:e.clientX,y0:e.clientY,x:e.clientX,y:e.clientY,moved:false,lp:false};
    if(boxMode)drag={x0:e.clientX,y0:e.clientY,x1:e.clientX,y1:e.clientY,shift:false};
    clearTimeout(lpT);lpT=setTimeout(longPress,550);}
  else if(a.length===2){clearTimeout(lpT);single=null;drag=null;var m=tMid(a);gest={d0:Math.hypot(a[0].x-a[1].x,a[0].y-a[1].y),a0:Math.atan2(a[1].y-a[0].y,a[1].x-a[0].x),dist0:cam.dist,yaw0:cam.yaw,mx:m.x,my:m.y};}
});
cv.addEventListener('pointermove',function(e){
  if(e.pointerType!=='touch'||!tp[e.pointerId])return;
  var pv=tp[e.pointerId];tp[e.pointerId]={x:e.clientX,y:e.clientY};mouse.x=e.clientX;mouse.y=e.clientY;
  var a=tList();
  if(gest&&a.length>=2){
    var d=Math.hypot(a[0].x-a[1].x,a[0].y-a[1].y),an=Math.atan2(a[1].y-a[0].y,a[1].x-a[0].x),m=tMid(a);
    cam.dist=cl(gest.dist0*gest.d0/Math.max(10,d),DMIN,DMAX);cam.yaw=gest.yaw0+(an-gest.a0);
    if(Math.abs(m.y-gest.my)>0)camTilt(-(m.y-gest.my)*.005);   // dva prsty nahoru/dolů = náklon
    panBy(gest.mx,m.y,m.x,m.y);gest.mx=m.x;gest.my=m.y;return;
  }
  if(single&&single.id===e.pointerId){
    if(!single.moved&&Math.hypot(e.clientX-single.x0,e.clientY-single.y0)>12){single.moved=true;clearTimeout(lpT);}
    if(single.moved){if(drag){drag.x1=e.clientX;drag.y1=e.clientY;}else panBy(pv.x,pv.y,e.clientX,e.clientY);}
    single.x=e.clientX;single.y=e.clientY;
  }
});
function tEnd(e,cancel){
  if(e.pointerType!=='touch'||!tp[e.pointerId])return;
  delete tp[e.pointerId];
  if(gest){if(tList().length<2)gest=null;single=null;drag=null;return;}
  if(single&&single.id===e.pointerId){
    clearTimeout(lpT);
    if(drag){var d=drag;drag=null;if(!cancel){d.x1=e.clientX;d.y1=e.clientY;finishSelect(d);}}
    else if(!cancel&&!single.moved&&!single.lp)tap(e.clientX,e.clientY);
    single=null;
  }
}
cv.addEventListener('pointerup',function(e){tEnd(e,false);});
cv.addEventListener('pointercancel',function(e){tEnd(e,true);});
function tbtn(id,fn){$(id).addEventListener('click',function(ev){ev.preventDefault();if(state!=='play')return;fn(this);});}
tbtn('tbBox',function(b){boxMode=!boxMode;b.classList.toggle('on',boxMode);msg(boxMode?'Tažením prstu vyber více jednotek':'Tažení posouvá mapu',1500);});
tbtn('tbAtk',function(b){amoveMode=!amoveMode;b.classList.toggle('on',amoveMode);msg(amoveMode?'Příkazy: útok na cestě':'Příkazy: pohyb',1300);});
tbtn('tbAll',function(){
  var W=innerWidth,Hh=innerHeight,on=ents.filter(function(e){if(e.dead||e.team!==ME||e.b||e.type==='harv')return false;var s=toScreen(e.x,eH(e),e.z);return s.z<=1&&s.x>=0&&s.x<=W&&s.y>=0&&s.y<=Hh;});
  if(!on.length)on=ents.filter(function(e){return !e.dead&&e.team===ME&&!e.b&&e.type!=='harv';});
  setSel(on);msg('Vybráno: '+on.length,1000);
});
tbtn('tbBuild',function(b){var sh=document.body.classList.toggle('showBuild');b.classList.toggle('on',sh);});
tbtn('tbNone',function(){setSel([]);cancelPlace();});
tbtn('tbHome',function(){var hq=ents.find(function(x){return x.team===ME&&x.type==='hq';});if(hq){cam.x=hq.x;cam.z=hq.z+40;}});
window.__ppLoaded.push('65-update-ovladani');
