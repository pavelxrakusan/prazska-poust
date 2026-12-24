'use strict';
// Pražská poušť (beta) – jádro hry, část 75-pocasi-ai: den/noc, písečná bouře, provoz, voda; chytřejší AI; velitel AI.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ================= stage 3: den/noc, písečná bouře, provoz, voda =================
var DAYLEN=1500,WX={k:0,target:0,next:170,left:0,wx:.8,wz:.35,rt:0,dt:0,r:0,dr:0,flood:0};
var SKC={dH:new THREE.Color(0xe2cfae),dZ:new THREE.Color(0x5f8fc4),sH:new THREE.Color(0xe88c55),sZ:new THREE.Color(0x5a4a6a),nH:new THREE.Color(0x2a2236),nZ:new THREE.Color(0x0c0a16),st:new THREE.Color(0xc0905a)};
var SUNC={d:new THREE.Color(0xfff1dc),s:new THREE.Color(0xff9048),n:new THREE.Color(0x8c9ed8)};   // n = měsíc (chladný, slabý)
var HEMS={d:new THREE.Color(0xeee8d8),n:new THREE.Color(0x6e6488)},HEMG={d:new THREE.Color(0x9a8c64),n:new THREE.Color(0x3a3044)};
var _ca=new THREE.Color(),_cb=new THREE.Color(),TOD=.3;
// ---- skutečná poloha slunce nad Prahou (7b) ----
// SUNDOY = den v roce 1–365 (výchozí 172 = 21. 6.), čas = TOD (0–1 den) v SEČ (UTC+1, letní čas se neřeší). Mimo hru (menu, Mapa Prahy) zůstává dnešní vzhled, dokud SUNFORCE není true.
var SUNDOY=172,SUNFORCE=false,WXFOG={h:0,k:0},SJNORTH=7.8356*Math.PI/180;   // WXFOG: výšková mlha (hladina m n. m., hustota 0–1); SJNORTH: o kolik je zeměpisný sever stočený od −z světa (S-JTSK)
function sunPosPraha(doy,tod){   // NOAA zjednodušeně; 50,08° N, 14,42° E → {el, az} v radiánech (az od severu po směru hodin)
  var g=2*Math.PI/365*(doy-1+(tod*24-12)/24),lat=50.08*Math.PI/180,lon=14.42;
  var eqt=229.18*(.000075+.001868*Math.cos(g)-.032077*Math.sin(g)-.014615*Math.cos(2*g)-.040849*Math.sin(2*g));
  var dec=.006918-.399912*Math.cos(g)+.070257*Math.sin(g)-.006758*Math.cos(2*g)+.000907*Math.sin(2*g)-.002697*Math.cos(3*g)+.00148*Math.sin(3*g);
  var ha=((tod*1440+eqt+4*lon-60)/4-180)*Math.PI/180;
  var sz=Math.sin(lat)*Math.sin(dec)+Math.cos(lat)*Math.cos(dec)*Math.cos(ha);
  return {el:Math.asin(Math.max(-1,Math.min(1,sz))),az:Math.atan2(Math.sin(ha),Math.cos(ha)*Math.sin(lat)-Math.tan(dec)*Math.cos(lat))+Math.PI};
}
function sunWorldDir(az,el,out){   // azimut od zeměpisného severu → směr ve světě (sever = −z, stočený o SJNORTH)
  var a=az+SJNORTH,c=Math.cos(el);return out.set(Math.sin(a)*c,Math.sin(el),-Math.cos(a)*c);
}
var WXTODF=null,SUNLEG=false,DOYOVR=false,FOGOVR=false;
// ---- prostředí pro simulaci (7b): datum, denní doba a mlha z mise (date, fog) nebo z tažení (STGB.doy); simulace nikdy nečte vizuál (HZ, NIGHTU, SUNDIR, WXFOG) ----
// V rychlé bitvě je vše vypnuté (nk = 1 přesně, fogK = 0, do stateHash nic nepřibude). dt = mise/tažení udává datum (noc snižuje dohled), on = cokoli z toho.
var SIMD={on:false,dt:false,doy:172,tod0:.30,fogH:0,fogK:0,nk:1,lo:null};
function simEnvReset(){SIMD.on=false;SIMD.dt=false;SIMD.doy=172;SIMD.tod0=.30;SIMD.fogH=0;SIMD.fogK=0;SIMD.nk=1;SIMD.lo=null;}
function simEnvApply(){   // volá misApply při každé nové hře (MISSEL a STGB už platí)
  simEnvReset();
  var d=MISSEL,dd=d&&d.date,fg=d&&d.fog;
  if(dd&&isNum(dd.doy)&&isNum(dd.tod)){SIMD.dt=true;SIMD.doy=Math.max(1,Math.min(365,Math.round(dd.doy)));SIMD.tod0=Math.max(0,Math.min(.9999,dd.tod));}
  else if(STGB&&isNum(STGB.doy)){SIMD.dt=true;SIMD.doy=Math.max(1,Math.min(365,Math.round(STGB.doy)));SIMD.tod0=isNum(STGB.tod)?Math.max(0,Math.min(.9999,STGB.tod)):.40;}
  if(fg&&isNum(fg.h)&&isNum(fg.k)){SIMD.fogH=fg.h;SIMD.fogK=Math.max(0,Math.min(1,fg.k));}
  SIMD.on=SIMD.dt||SIMD.fogK>0;
  simEnvTick();
}
function simEnvTick(){   // dohled podle výšky slunce: den 1, hluboká noc 0,6, soumrak plynule; jen z herního času (time) a data, ne z vizuálu
  if(!SIMD.dt){SIMD.nk=1;return;}
  var el=Math.sin(sunPosPraha(SIMD.doy,(SIMD.tod0+time/DAYLEN)%1).el);
  SIMD.nk=.6+.4*sstep(-.10,.22,el);
}
function simFogMask(){   // buňky mřížky mlhy, jejichž terén leží pod hladinou mlhy
  var n=NF*NF,m=new Uint8Array(n),i,j;
  for(j=0;j<NF;j++)for(i=0;i<NF;i++)m[j*NF+i]=H(-HALF+(i+.5)*FC,-HALF+(j+.5)*FC)<SIMD.fogH?1:0;
  SIMD.lo=m;return m;
}
function stampVisF(V,x,z,r){   // jako stampVis, ale v mlze (terén pod SIMD.fogH): pozorovatel pod hladinou vidí ×(1−0,4k) a cíle pod hladinou jsou vidět jen na ×(1−0,4k)
  if(!(SIMD.fogK>0)){stampVis(V,x,z,r);return;}
  var lo=SIMD.lo||simFogMask(),f=1-.4*SIMD.fogK,below=H(x,z)<SIMD.fogH;
  var ci=(x+HALF)/FC,cj=(z+HALF)/FC,rr=r/FC,rf=rr*f,i0=Math.max(0,Math.floor(ci-rr)),i1=Math.min(NF-1,Math.ceil(ci+rr)),j0=Math.max(0,Math.floor(cj-rr)),j1=Math.min(NF-1,Math.ceil(cj+rr));
  for(var j=j0;j<=j1;j++){var dz=j+.5-cj;for(var i=i0;i<=i1;i++){var dx=i+.5-ci,lim=(below||lo[j*NF+i])?rf:rr;if(dx*dx+dz*dz<=lim*lim)V[j*NF+i]=1;}}
}
function simdHash(h){h=hsN(h,SIMD.dt?SIMD.doy:0);h=hsN(h,SIMD.tod0);h=hsN(h,SIMD.fogH);h=hsN(h,SIMD.fogK);return h;}
var _sdS=new THREE.Vector3(),_sdM=new THREE.Vector3();
function sstep(a,b,x){var t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t);}
function weatherReset(){WX.k=0;WX.target=0;WX.rt=0;WX.dt=0;WX.r=0;WX.dr=0;WX.flood=0;WX.next=mission===3?45:150+SRND()*80;WX.left=0;}
function envSim(gdt){   // počasí: simulace v pevném kroku
  if(SIMD.dt)simEnvTick();
  if(state==='play'){
    if(WX.target===0&&WX.rt===0&&WX.dt===0){WX.next-=gdt;if(WX.next<=0){var ty=mission===3?0:SRND();WX.left=55+SRND()*50;var a=SRND()*6.28;WX.wx=Math.cos(a);WX.wz=Math.sin(a);
      if(ty<.45){WX.target=1;msg('Blíží se písečná bouře – viditelnost klesá!',4500);}
      else if(ty<.75){WX.rt=1;WX.left+=45;msg('Začíná vydatný déšť – řeky stoupají a hrozí záplavy. Sběr cukru je pomalejší.',5500);}
      else{WX.dt=1;msg('Nastává sucho a vedro – cukr krystalizuje, sběr je výdatnější a voda opadá.',5000);}}}
    else{WX.left-=gdt;if(WX.left<=0){var wasS=WX.target;WX.target=0;WX.rt=0;WX.dt=0;WX.next=(mission===3?90:200)+SRND()*200;msg(wasS?'Písečná bouře slábne.':'Počasí se uklidňuje.',2500);}}
  }
  WX.k+=Math.max(-gdt/10,Math.min(gdt/10,WX.target-WX.k));
  WX.r+=Math.max(-gdt/7,Math.min(gdt/7,WX.rt-WX.r));WX.dr+=Math.max(-gdt/8,Math.min(gdt/8,WX.dt-WX.dr));
}
// ---- atmosféra (B4): stíny mraků, výšková mlha, prachový opar; jen vizuál (skutečný čas snímků, žádný SRND), uniformy v ATMOU (30-teren) ----
var ATW={x:.8,z:.35},ATO={x:0,z:0};
function atmoHK(){return (ATQ>0&&!(WXFOG.k>0))?ATMOU.hk:_atWX.set(WXFOG.h,WXFOG.k);}   // mise s mlhou má přednost, jinak okolní mlha údolí
var _atWX=new THREE.Vector2(),_atC=new THREE.Color();
var ATOVR=null;   // testy: {day,dusk,ov,dry,night} přepíše vstupy atmosféry (window.__wx2.atmo)
function atmoFrame(rdt,day,dusk){
  if(ATQ<=0)return;
  var dt=Math.min(rdt,.1),wx=WX.wx,wz=WX.wz,wl=Math.hypot(wx,wz)||1;
  ATW.x+=(wx/wl-ATW.x)*Math.min(1,dt*.15);ATW.z+=(wz/wl-ATW.z)*Math.min(1,dt*.15);   // vítr se mění plynule, ne skokem při nové události
  ATO.x=(ATO.x+ATW.x*14*dt)%1e6;ATO.z=(ATO.z+ATW.z*14*dt)%1e6;
  var ov=Math.max(WX.r,Math.min(1,WX.k*.8)),dry=WX.dr,night=NIGHTU.value;
  if(ATOVR){day=ATOVR.day;dusk=ATOVR.dusk;ov=ATOVR.ov;dry=ATOVR.dry||0;night=1-day;}
  var cs=(.13+.18*ov)*(1-.55*dry)*day*(1-night);   // jasno slabě, oblačno/déšť výrazně, v noci 0
  var cu=ATMOU.uCloud.value;cu.set(ATO.x,ATO.z,cs>.01?cs:0,ov*.1-dry*.04);
  // výšková mlha: ráno a večer (dusk) silnější, v poledne slabá, v noci namodralá; bouře a sucho ji ztenčí
  var dens=.6*(.06+.38*dusk+.14*night+.12*WX.r)*(1-.85*WX.k)*(1-.7*dry);
  var hk=ATMOU.hk;hk.set(205,Math.max(0,Math.min(.8,dens)));ATMOU.uAtF.value.x=205;ATMOU.uAtF.value.y=hk.y;
  var fc=scene.fog.color,l=.2126*fc.r+.7152*fc.g+.0722*fc.b;
  ATMOU.uAtC.value.set(l*(.74+.0*night),l*(.86+.14*night),l*(1.04+.2*night)).multiplyScalar(.85+.3*night);
  // prachový opar nad pouští: teplý, ve střední vzdálenosti, jen z nízkého pohledu; víc při suchu a za soumraku
  ATMOU.uAtF.value.z=.5*(.05+.10*dry+.05*dusk)*day*(1-night)*(1-.9*WX.k)*(1-Math.min(1,Math.max(0,(cam.dist-500)/2200)));
  _atC.copy(fc);ATMOU.uAtD.value.set(_atC.r*1.08,_atC.g*.93,_atC.b*.72);
}
function envFrame(rdt){   // vizuál oblohy, světel a prachu po snímku; mimo hru (menu, konec) dobíhá i počasí
  if(state==='menu')WX.target=0;
  if(state!=='play'){
    WX.k+=Math.max(-rdt/10,Math.min(rdt/10,WX.target-WX.k));
    WX.r+=Math.max(-rdt/7,Math.min(rdt/7,WX.rt-WX.r));WX.dr+=Math.max(-rdt/8,Math.min(rdt/8,WX.dt-WX.dr));
  }
  var k=WX.k;
  // den a noc
  TOD=WXTODF!==null?WXTODF:(((SIMD.dt?SIMD.tod0:(MSTATE&&isNum(MSTATE.d.tod)?MSTATE.d.tod:0.30))+time/DAYLEN)%1);   // mise může začít v noci (d.tod, date.tod), jen vizuál
  if(!FOGOVR){if(state!=='menu'){WXFOG.h=SIMD.fogH;WXFOG.k=SIMD.fogK;}else{WXFOG.h=0;WXFOG.k=0;}}   // výšková mlha ze stavu simulace (mise fog)
  var el,day,dusk,sdip=1,real=(state!=='menu'||SUNFORCE)&&!SUNLEG;
  if(real){   // skutečné slunce: pod obzorem svítí měsíc (opačná strana oblohy), v přechodu se směr plynule prolíná
    var sp=sunPosPraha((SIMD.dt&&!DOYOVR)?SIMD.doy:SUNDOY,TOD);el=Math.sin(sp.el);day=sstep(-.10,.22,el);dusk=Math.max(0,1-Math.abs(el)/.38);
    sunWorldDir(sp.az,Math.max(.15,sp.el),_sdS);sunWorldDir(sp.az+Math.PI,.75,_sdM);
    var sw=sstep(-.13,-.09,el);SUNDIR.copy(_sdM).lerp(_sdS,sw).normalize();sdip=1-.65*(1-Math.abs(2*sw-1));   // směr slunce ↔ měsíce se přepne rychle pod obzorem a světlo se při přepnutí ztlumí, stín nepřeskočí přes zenit
  }else{
    el=Math.sin((TOD-.25)*6.2832);day=sstep(-.10,.22,el);dusk=Math.max(0,1-Math.abs(el)/.38);
    var e=Math.max(.15,Math.abs(el)*1.15),az=-.9+(TOD-.25)*2.2;
    SUNDIR.set(Math.cos(az)*Math.cos(e),Math.sin(e),Math.sin(az)*Math.cos(e)).normalize();
  }
  _ca.copy(SKC.nH).lerp(SKC.dH,day).lerp(SKC.sH,dusk*.75).lerp(SKC.st,k*.85);SKYH.copy(_ca);if(WX.r>.01)SKYH.lerp(RAINC,WX.r*.75);if(WX.dr>.01)SKYH.lerp(DRYC,WX.dr*.25);
  _ca.copy(SKC.nZ).lerp(SKC.dZ,day).lerp(SKC.sZ,dusk*.6).lerp(SKC.st,k*.7);SKYZ.copy(_ca);
  scene.background.copy(SKYH);scene.fog.color.copy(SKYH).lerp(SKYZ,.16);
  _ca.copy(SUNC.n).lerp(SUNC.d,day).lerp(SUNC.s,dusk*.7);sun.color.copy(_ca);
  sun.intensity=(LIGHT_K.sunN*.26+LIGHT_K.sun*1.02*day)*(1-.55*k)*(1-.45*WX.r)*(1+.12*WX.dr)*sdip;
  hemi.color.copy(HEMS.n).lerp(HEMS.d,day);hemi.groundColor.copy(HEMG.n).lerp(HEMG.d,day);hemi.intensity=LIGHT_K.hemiN*.26+LIGHT_K.hemi*.17*day;
  if(real){var nt=1-day;sun.intensity*=1+1.2*nt;hemi.intensity=hemi.intensity*(1+4*nt)+LIGHT_K.hemi*.12*day;hemi.groundColor.lerp(hemi.color,.5);}   // noc musí být čitelná (měsíc a modravý rozptyl nebe), ne černá
  // (denní příspěvek .12 drží strmé stínové svahy nad černou; původní .4 zvedal denní ambient ~3,3× proti vzhledu před 7b)
  NIGHTU.value=1-sstep(-.12,.10,el);HZ.el=el;HZ.haze=day*sstep(.25,.7,el)*(1-k)+WX.dr*.5*day;HZ.ray=Math.max(k*.9,dusk*.45)*Math.max(.25,day);
  atmoFrame(rdt,day,dusk);
  // prach bouře
  if(k>.04&&state==='play'){
    var n=Math.floor(k*rdt*70+Math.random());
    for(var i=0;i<n;i++){var R=cam.dist*.9+60,x=cam.x+(Math.random()-.5)*2*R,z=cam.z+(Math.random()-.5)*2*R;
      SMK.add(x,H(x,z)+2+Math.random()*30,z,WX.wx*55,Math.random()*3,WX.wz*55,2.6,16,32,.09*k,.80,.64,.42,.78,.62,.40,0,.1);}
  }
}
// ---- provoz ve městě ----
var CARS=null,CARR=[];
var CARGEO=null;
// jedna sdílená low-poly geometrie auta (~120 trojúhelníků): karoserie (vertex color bílá = barva instance), kabina se skosenými okny, 4 kola dole zapuštěná o 5 cm; y=0 je terén, přední strana +z
function carGeo(){
  if(CARGEO)return CARGEO;
  var parts=[];
  function add(g,fn){g=g.index?g.toNonIndexed():g;g.computeVertexNormals();var n=g.attributes.position.count,c=new Float32Array(n*3);
    for(var i=0;i<n;i+=3){var ny=(g.attributes.normal.getY(i)+g.attributes.normal.getY(i+1)+g.attributes.normal.getY(i+2))/3,col=fn(ny);for(var k=0;k<3;k++){c[(i+k)*3]=col[0];c[(i+k)*3+1]=col[1];c[(i+k)*3+2]=col[2];}}
    g.setAttribute('color',new THREE.BufferAttribute(c,3));g.deleteAttribute('uv');parts.push(g);}
  var body=new THREE.BoxGeometry(1.8,.65,4.1);body.translate(0,.675,0);add(body,function(){return [1,1,1];});
  var cab=new THREE.BoxGeometry(1.5,.55,2.3),cp=cab.attributes.position;
  for(var i=0;i<cp.count;i++)if(cp.getY(i)>0){cp.setZ(i,cp.getZ(i)*(cp.getZ(i)>0?.62:.78));cp.setX(i,cp.getX(i)*.9);}
  cab.translate(0,1.275,-.15);add(cab,function(ny){return Math.abs(ny)>.7?[1,1,1]:[.03,.045,.06];});
  for(var sx=-1;sx<=1;sx+=2)for(var sz=-1;sz<=1;sz+=2){var w=new THREE.CylinderGeometry(.32,.32,.26,6);w.rotateZ(Math.PI/2);w.translate(sx*.8,.27,sz*1.3);add(w,function(){return [.02,.02,.02];});}
  CARGEO=mergeGeometries(parts,false);CARGEO.computeBoundingSphere();
  return CARGEO;
}
var CAR_HX=.9,CAR_HZ=2.05;
// kotva auta: nejnižší výška terénu v rozích a středech stran půdorysu (terén je trojúhelníková síť, H je bilineární; na svahu by kola visela)
function carBaseY(x,z,ang){
  var c=Math.cos(ang),sn=Math.sin(ang),y=1e9;
  for(var a=-1;a<=1;a+=2)for(var b=-1;b<=1;b++){var lx=a*CAR_HX,lz=b*CAR_HZ,hh=H(x+lx*c+lz*sn,z-lx*sn+lz*c);if(hh<y)y=hh;}   // 4 rohy + středy dlouhých stran
  return y;
}
function carsInit(){
  var rs=[];
  MAPD.r.forEach(function(r){if(r[1]===2||r[0]>3)return;var p=pts(r[2],1);if(p.length<2)return;var L=[0];for(var i=1;i<p.length;i++)L.push(L[i-1]+Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]));if(L[L.length-1]>160)rs.push({p:p,L:L});});
  if(!rs.length)return;
  var N=LOWQ?30:70,geo=carGeo();
  CARS=new THREE.InstancedMesh(geo,new THREE.MeshLambertMaterial({vertexColors:true}),N);
  var cols=[0xc9c9c9,0x2d2f33,0x8c2b24,0x2c4a78,0xd6d0c0,0x4d5b45,0xb08a2e];
  for(var i=0;i<N;i++){var r=rs[(Math.random()*rs.length)|0];CARR.push({r:r,s:Math.random()*r.L[r.L.length-1],d:Math.random()<.5?1:-1,v:8+Math.random()*7,off:(Math.random()<.5?1:-1)*2.2});CARS.setColorAt(i,new THREE.Color(cols[i%cols.length]));}
  CARS.frustumCulled=false;CARS.castShadow=false;scene.add(CARS);
}
var _cm=new THREE.Matrix4(),_cq=new THREE.Quaternion(),_cp=new THREE.Vector3(),_cs=new THREE.Vector3(1,1,1),_cy=new THREE.Vector3(0,1,0);
function carsFrame(dt){
  if(!CARS)return;
  var night=NIGHTU.value>.5;   // světla aut podle skutečného slunce (envFrame)
  for(var i=0;i<CARR.length;i++){
    var c=CARR[i],r=c.r,T=r.L[r.L.length-1];
    if(state==='play'&&!paused)c.s+=c.d*c.v*dt*speed;
    if(c.s<0){c.s=0;c.d=1;}else if(c.s>T){c.s=T;c.d=-1;}
    var j=1;while(j<r.L.length-1&&r.L[j]<c.s)j++;
    var t=(c.s-r.L[j-1])/Math.max(.01,r.L[j]-r.L[j-1]),a=r.p[j-1],b=r.p[j],dx=b[0]-a[0],dz=b[1]-a[1],dl=Math.hypot(dx,dz)||1;
    var x=a[0]+dx*t-dz/dl*c.off,z=a[1]+dz*t+dx/dl*c.off,k=fogIdx(x,z),show=k>=0&&EXPL[k]&&Math.hypot(x-cam.x,z-cam.z)<cam.dist*3+400;
    var yaw=Math.atan2(dx*c.d,dz*c.d);_cq.setFromAxisAngle(_cy,yaw);
    _cp.set(x,carBaseY(x,z,yaw),z);_cs.setScalar(show?1:0.0001);
    _cm.compose(_cp,_cq,_cs);CARS.setMatrixAt(i,_cm);
  }
  CARS.instanceMatrix.needsUpdate=true;
}
// ---- voda: vlnění a odlesk ----
var WT={value:0};
function waterPatch(m){
  var prev=m.onBeforeCompile;
  m.onBeforeCompile=function(sh){
    prev(sh);sh.uniforms.uWT=WT;
    sh.vertexShader=chunkIns(chunkIns(sh.vertexShader,'common','varying vec3 vWp;'),'begin_vertex','vWp=(modelMatrix*vec4(transformed,1.0)).xyz;');
    sh.fragmentShader=chunkIns(chunkIns(chunkIns(sh.fragmentShader,'common','varying vec3 vWp;uniform float uWT;'),'normal_fragment_maps','vec2 wq=vWp.xz;float wa=wq.x*.21+uWT*1.3,wb=wq.y*.17-uWT*1.1,wc=(wq.x+wq.y)*.33+uWT*1.9;vec3 wn=vec3(cos(wa)*.05+cos(wc)*.07,0.0,cos(wb)*.05+cos(wc)*.07);normal=normalize(normal+(viewMatrix*vec4(wn,0.0)).xyz*1.4);'),'color_fragment','diffuseColor.rgb*=0.92+0.07*(sin(vWp.x*.5+uWT*2.0)*sin(vWp.z*.43-uWT*1.6));');
  };
  return m;
}

// ================= stage 2: chytřejší AI =================
var aiPVeh=0;
function aiSees(x,z,mine){for(var i=0;i<mine.length;i++){var m=mine[i];if(Math.hypot(m.x-x,m.z-z)<(m.def.sight||150)*SIMD.nk+20)return true;}return false;}
function aiSmart(army,free,hq,mine){
  var i,u,pl=[];
  var bit=1<<AIT;for(i=0;i<ents.length;i++){var e=ents[i];if(aiFoe(e)&&(e.b?((e.aisn|0)&bit):aiSeen(e.x,e.z)))pl.push(e);}   // jen viděné jednotky a známé budovy
  var pv=pl.filter(function(x){return !x.b&&x.def.veh&&x.type!=='harv';}).length;aiPVeh=Math.max(pv,Math.floor(aiPVeh*.9));   // vozidla soupeře: viděná, paměť pomalu slábne
  // 1) ustupování raněných vozidel k opravně / velitelství
  var rep=mine.filter(function(m){return m.type==='repair'&&m.prog>=1;})[0]||hq;
  army.forEach(function(u){
    if(u.def.air||!u.def.veh)return;
    if(u.hp<u.maxhp*.3&&!(u.retreat&&time<u.retreat)){u.retreat=time+30;u.target=null;u.order={type:'move',x:rep.x+(SRND()-.5)*30,z:rep.z+(SRND()-.5)*30};}
  });
  // 2) nájezdy na sběrače – jen na ty, které nepřítel skutečně vidí
  var raiders=free.filter(function(m){return m.type==='raider'||m.type==='scout';});
  var seen=pl.filter(function(x){return x.type==='harv'&&aiSees(x.x,x.z,mine);});
  if(!seen.length){var hs=pl.filter(function(x){return x.type==='harv'||x.b;});
    // bez vidění: průzkum k nejbližšímu poli cukru
    raiders.forEach(function(u){if(u.order||u.target)return;var bf=null,bd=1e9;fields.forEach(function(f){var d=Math.hypot(f.x-u.x,f.z-u.z)+(Math.hypot(f.x-BASEP[AIT][0],f.z-BASEP[AIT][1])<500?900:0);if(d<bd){bd=d;bf=f;}});if(bf&&SRND()<.5)u.order={type:'amove',x:bf.x+(SRND()-.5)*60,z:bf.z+(SRND()-.5)*60};});
  }else{
    raiders.forEach(function(u){
      if(u.hp<u.maxhp*.35||(u.order&&u.order.type==='attack'&&!u.order.target.dead))return;
      var best=null,bd=1e9;seen.forEach(function(h){var d=Math.hypot(h.x-u.x,h.z-u.z);if(d<bd){bd=d;best=h;}});
      if(best)u.order={type:'attack',target:best};
    });
  }
  // 3) obrana vlastních sběračů
  mine.forEach(function(h){
    if(h.type!=='harv'||h.hp>=h.maxhp*.9)return;
    var foe=null,fd=260;pl.forEach(function(p){if(p.b)return;var d=Math.hypot(p.x-h.x,p.z-h.z);if(d<fd){fd=d;foe=p;}});
    if(!foe)return;
    var def=free.filter(function(a){return !a.def.air&&!(a.retreat&&time<a.retreat)&&(!a.order||a.order.type!=='attack');}).sort(function(a,b){return Math.hypot(a.x-h.x,a.z-h.z)-Math.hypot(b.x-h.x,b.z-h.z);}).slice(0,5);
    def.forEach(function(a){a.order={type:'amove',x:foe.x,z:foe.z};});
  });
  // 4) vrtulníky: lovit ty, na které není PVO
  army.forEach(function(u){
    if(!u.def.air||u.order)return;
    var best=null,bd=1e9;pl.forEach(function(p){if(p.dead||p.def.air||!aiSees(p.x,p.z,mine))return;var aa=pl.some(function(q){return (q.def.wpn==='aa')&&Math.hypot(q.x-p.x,q.z-p.z)<330;});var d=Math.hypot(p.x-u.x,p.z-u.z)+(aa?2500:0)+(p.b?400:0);if(d<bd){bd=d;best=p;}});
    if(best&&bd<2400)u.order={type:'attack',target:best};
  });
}

// ---------- velitel AI (kampaň, etapa 5): taktiky, směry útoku, paměť toho, co AI viděla ----------
// Simulace (volá se z aiTick): jen SRND, rozhoduje jen podle toho, co AI vidí (VISS[AIT]) nebo prozkoumala (EXPS[AIT]) a podle veřejných míst mapy
// (sektory, zdroje). Budovy, které AI zahlédla, si pamatuje (e.aisn = bity týmů). Operace (AIP[t].ops) vedou skupinu přes průchozí bod trasy k cíli.
// Taktiky: expand (zabírá zdroje / sektory), defend (drží ohrožené místo), raid (rychlé jednotky na zásobování), feint (malý útok jednou trasou,
// hlavní úder jinou o 20–40 s později), siege (dělostřelectvo proti shluku věží), drop (vrtulníky do týlu mimo PVO), assault (přímý útok).
var AIP=[null,null,null],AIANN={},AISUP={harv:1,pump:1,depot:1,refinery:1};
function aipNew(){return {next:30,last:'',lastR:-1,rc:[0,0,0],seq:0,ops:[],log:[],wantArty:0,wantT:0,wantS:0,phN:0,phT:-1e9,scoutT:0,scu:null,vis:{},hs:[]};}
function aipReset(){AIP=[aipNew(),aipNew(),aipNew()];AIANN={};aiPVeh=0;}
aipReset();
function aiSeen(x,z){var k=fogIdx(x,z);return k>=0&&VISS[AIT][k]===1;}
function aiExpl(x,z){var k=fogIdx(x,z);return k>=0&&EXPS[AIT][k]===1;}
function aiFoe(e){return !e.dead&&e.team!==AIT&&e.team!==NEUT&&!e.osm;}
// viditelnost AI týmu (jako fogSim pro lidi, ale jen jednou za aiTick) + paměť zahlédnutých budov
function aiVision(mine){
  var V=VISS[AIT],X=EXPS[AIT],vk=(1-.35*WX.k)*SIMD.nk,pk=PW[AIT].k,bit=1<<AIT,i,e,k;
  if(!V)return;
  V.fill(0);
  for(i=0;i<mine.length;i++){e=mine[i];stampVisF(V,e.x,e.z,(e.prog<1?e.def.sight*.5:e.def.sight)*vk*(e.type==='radar'&&pk<1?Math.max(.25,pk):1)*(e.zvk||1)*vysVK(e));}
  garVis(AIT,V,vk);   // posádky budov (38-budovy-vyska)
  for(i=0;i<SECTORS.length;i++){var S=SECTORS[i];if(S.owner===AIT)stampVis(V,S.x,S.z,200);}
  zonVis(AIT,V);   // zóny dominant (37-zony)
  for(i=0;i<V.length;i++)if(V[i])X[i]=1;
  zonRadar(AIT,V);   // radar jen do aktuální viditelnosti
  for(i=0;i<ents.length;i++){e=ents[i];if(!aiFoe(e))continue;
    if(e.type==='harv'){k=fogIdx(e.x,e.z);if(k>=0&&V[k])aiHarvSeen(AIP[AIT],e);continue;}
    if(!e.b||((e.aisn|0)&bit))continue;k=fogIdx(e.x,e.z);if(k>=0&&V[k])e.aisn=(e.aisn|0)|bit;}
}
// kde AI naposledy viděla sběrače soupeře (místo je prozkoumané): cíl nájezdu, i když sběrač zrovna nevidí
function aiHarvSeen(P,e){var H2=P.hs,i;for(i=0;i<H2.length;i++)if(Math.hypot(H2[i].x-e.x,H2[i].z-e.z)<150){H2[i].x=e.x;H2[i].z=e.z;H2[i].t=time;H2[i].tm=e.team;return;}
  if(H2.length>=4){var o=0;for(i=1;i<H2.length;i++)if(H2[i].t<H2[o].t)o=i;H2.splice(o,1);}H2.push({x:e.x,z:e.z,t:time,tm:e.team});}
function aiKnowsHQ(){var bit=1<<AIT;for(var i=0;i<ents.length;i++){var e=ents[i];if(e.type==='hq'&&aiFoe(e)&&((e.aisn|0)&bit))return true;}return false;}
function aiKnownB(){var bit=1<<AIT,r=[];for(var i=0;i<ents.length;i++){var e=ents[i];if(e.b&&aiFoe(e)&&((e.aisn|0)&bit))r.push(e);}return r;}
// tři kandidátní koridory útoku: přímo, levým a pravým obloukem (průchozí bod na pevné zemi)
function aiRoutes(sx,sz,tx,tz){
  var dx=tx-sx,dz=tz-sz,d=Math.hypot(dx,dz)||1,px=-dz/d,pz=dx/d,off=Math.min(650,d*.42),q0=findFree(sx+dx*.5,sz+dz*.5,4,120),R=[{x:q0[0],z:q0[1]}];   // přímá trasa: sraz v půli cesty
  for(var s=-1;s<=1;s+=2){var wx=cl(sx+dx*.55+px*off*s,-HALF+120,HALF-120),wz=cl(sz+dz*.55+pz*off*s,-HALF+120,HALF-120),q=findFree(wx,wz,4,120);R.push({x:q[0],z:q[1]});}
  return R;
}
// riziko trasy: známé věže u trasy (obrana přímo u cíle je na všech trasách, nepočítá se)
function aiRisk(sx,sz,w,tx,tz,tw){
  var r=0;for(var i=0;i<tw.length;i++){var b=tw[i];if(Math.hypot(b.x-tx,b.z-tz)<250)continue;
    var d2=w?Math.min(segD2(b.x,b.z,sx,sz,w.x,w.z),segD2(b.x,b.z,w.x,w.z,tx,tz)):segD2(b.x,b.z,sx,sz,tx,tz),rr=(b.def.range||200)+80;
    r+=Math.max(0,1-Math.sqrt(d2)/rr)*(b.type==='rturret'?1.5:1);}
  return r;
}
// volba trasy: nejmenší riziko, historie (méně použité dřív), nikdy stejná dvakrát po sobě
function aiPickRoute(P,sx,sz,tx,tz,tw){
  var R=aiRoutes(sx,sz,tx,tz),best=0,bs=1e9;
  for(var i=0;i<3;i++){var s=aiRisk(sx,sz,R[i],tx,tz,tw)*3+P.rc[i]*.5+(i===P.lastR?1e6:0)+SRND()*1.5;if(s<bs){bs=s;best=i;}}
  P.lastR=best;P.rc[best]++;return {i:best,w:R[best]};
}
function aiJit(){return Math.round((SRND()-.5)*2)*16;}   // rozptyl na mřížce 16 m (−16/0/16): stejné cílové buňky, negativní cache A* (ASTAR_NEG) pak funguje
function aiOrder(u,op){   // rozkaz člena operace podle fáze
  u.aiot=time;
  if(op.st===2){u.order={type:'move',x:op.rx+aiJit(),z:op.rz+aiJit()};return;}
  if(op.st===0&&op.wp){u.order={type:'amove',x:op.wp.x+aiJit(),z:op.wp.z+aiJit()};return;}
  if(op.tgt&&!op.tgt.dead&&op.tac!=='siege'&&(op.tgt.b||u.def.air))u.order={type:'attack',target:op.tgt};
  else u.order={type:'amove',x:op.tx+aiJit(),z:op.tz+aiJit()};
}
// nečinný člen dostane rozkaz znovu nejdřív po 5 s; mnoho opakování = cíl nejspíš nedosažitelný (vrací true)
function aiReorder(op,al){var n=0,px=op.st===0&&op.wp?op.wp.x:op.tx,pz=op.st===0&&op.wp?op.wp.z:op.tz;for(var i=0;i<al.length;i++){var u=al[i],dx=u.x-px,dz=u.z-pz;if(u.order||u.target||(u.retreat&&time<u.retreat)||time-(u.aiot||0)<5||(dx*dx+dz*dz<3600&&!(op.tgt&&!op.tgt.dead&&op.tgt.b)))continue;aiOrder(u,op);n++;}   // kdo už stojí u cíle (do 60 m), nedostává nic
  op.reo=(op.reo||0)+n;return op.reo>3*Math.max(1,al.length)+3;}
// nová operace: tac, jednotky, trasa (nebo null), cílový bod a případně cíl (entita), zpoždění (hlavní úder po klamu)
function aiOp(P,hq,tac,us,route,tx,tz,tgt,wait,main,sup){
  if(!us.length)return null;
  var spd=1e9,i;for(i=0;i<us.length;i++)spd=Math.min(spd,us[i].def.speed||8);
  var w0=route?route.w:null,l1=w0?Math.hypot(w0.x-hq.x,w0.z-hq.z):0,L=w0?l1+Math.hypot(tx-w0.x,tz-w0.z):Math.hypot(tx-hq.x,tz-hq.z);   // délka trasy a nejpomalejší člen: kdy čekat na sraz a kdy operaci vzdát
  var op={id:++P.seq,tac:tac,u:us,n0:us.length,st:wait>0?2:0,wp:w0,ri:route?route.i:-1,tx:tx,tz:tz,tgt:tgt||null,t0:time,go:time+(wait||0),gt:time+(wait||0)+l1/spd*1.4+30,
    ttl:Math.min(480,(wait||0)+L/spd*(tac==='expand'||tac==='defend'?1.5:1.6)+(tac==='siege'?220:(tac==='expand'||tac==='defend'?60:100))),main:!!main,foe:tgt?tgt.team:-1,rx:0,rz:0};
  if(op.st===2){var w=op.wp||{x:tx,z:tz},dx=w.x-hq.x,dz=w.z-hq.z,l=Math.hypot(dx,dz)||1;op.rx=hq.x+dx/l*Math.min(160,l*.5);op.rz=hq.z+dz/l*Math.min(160,l*.5);}
  for(i=0;i<us.length;i++){us[i].aiop=op.id;us[i].target=null;aiOrder(us[i],op);}
  P.ops.push(op);
  P.log.push({t:Math.round(time),tac:tac,ri:op.ri,x:Math.round(tx),z:Math.round(tz),n:us.length,sup:!!sup,tt:tgt?tgt.type:'',tm:tgt?tgt.team:-1,
    kind:(tac==='expand'||tac==='defend')?'pos':'atk',seen:aiSeen(tx,tz)?1:0,expl:aiExpl(tx,tz)?1:0});
  if(P.log.length>300)P.log.shift();
  return op;
}
function aiOpEnd(op){for(var i=0;i<op.u.length;i++){var u=op.u[i];if(u.aiop===op.id)u.aiop=0;}op.done=true;}
// průběh operací (každý aiTick): sraz u průchozího bodu, pak útok; nový cíl po zničení starého, konec po splnění nebo vypršení
function aiOps(P){
  var kb=null;
  for(var oi=0;oi<P.ops.length;oi++){var op=P.ops[oi],al=[],i,u;
    for(i=0;i<op.u.length;i++){u=op.u[i];if(!u.dead&&u.aiop===op.id)al.push(u);}
    op.u=al;
    if(!al.length||time>op.t0+op.ttl||(op.st===1&&al.length<Math.max(1,op.n0*.25))){aiOpEnd(op);continue;}
    if(op.tac==='siege'&&P.wantArty)P.wantT=Math.max(P.wantT,time+30);   // dokud obléhání trvá, továrna dál dává přednost raketometům (kasárna šetří jen první minutu)
    if(op.st===2){if(time<op.go)continue;op.st=0;for(i=0;i<al.length;i++)aiOrder(al[i],op);continue;}
    if(op.st===0){
      var near=0;if(op.wp)for(i=0;i<al.length;i++)if(Math.hypot(al[i].x-op.wp.x,al[i].z-op.wp.z)<90)near++;
      if(!op.wp||near>=Math.ceil(al.length*.6)||time>op.gt){op.st=1;op.arr=time;op.reo=0;for(i=0;i<al.length;i++)if(!al[i].target)aiOrder(al[i],op);}
      else if(aiReorder(op,al)){op.st=1;op.arr=time;op.reo=0;for(i=0;i<al.length;i++)if(!al[i].target)aiOrder(al[i],op);}   // průchozí bod nedosažitelný: rovnou na cíl
      continue;
    }
    // fáze útoku
    if(op.tac==='expand'){var done=false;for(i=0;i<RSRC.length;i++){var R=RSRC[i];if(R.x===op.tx&&R.z===op.tz&&R.owner===AIT&&R.cap>=100)done=true;}
      var sx=sectorAt(op.tx,op.tz);if(op.sec&&sx>=0&&SECTORS[sx].owner===AIT)done=true;if(op.zon>=0&&ZONES[op.zon]&&ZONES[op.zon].own===AIT)done=true;if(done){aiOpEnd(op);continue;}}
    if(op.tac==='siege'){var tl=0,nt=null,ntd=1e9,ha=false;if(!kb)kb=aiKnownB();for(i=0;i<kb.length;i++){var b=kb[i];if(b.def.wpn&&Math.hypot(b.x-op.cx,b.z-op.cz)<320){tl++;var bd2=Math.hypot(b.x-op.tx,b.z-op.tz);if(bd2<ntd){ntd=bd2;nt=b;}}}if(!tl){aiOpEnd(op);continue;}
      for(i=0;i<al.length;i++)if(al[i].type==='arty')ha=true;
      if(!ha&&time>op.arr+90){op.tac='assault';op.tgt=nt;op.tx=nt.x;op.tz=nt.z;for(i=0;i<al.length;i++)aiOrder(al[i],op);continue;}}   // raketomety nedorazily: útok na nejbližší věž
    if(op.tgt&&op.tgt.dead&&op.tac==='defend')op.tgt=null;   // obrana: vetřelec padl, skupina drží místo do konce
    if(op.tgt&&op.tgt.dead){   // cíl padl: nejbližší známá nepřátelská budova u místa útoku, jinak konec
      if(!kb)kb=aiKnownB();var nb=null,nd=500;for(i=0;i<kb.length;i++){var c=kb[i],d=Math.hypot(c.x-op.tx,c.z-op.tz);if(d<nd&&(op.tac!=='drop'||!c.def.wpn)){nd=d;nb=c;}}
      if(!nb||op.tac==='raid'){aiOpEnd(op);continue;}
      op.tgt=nb;op.tx=nb.x;op.tz=nb.z;for(i=0;i<al.length;i++)if(!al[i].target)aiOrder(al[i],op);continue;}
    if(aiReorder(op,al))aiOpEnd(op);   // cíl nedosažitelný: operace končí, příští plán zvolí jiný cíl / trasu
  }
  for(oi=P.ops.length-1;oi>=0;oi--)if(P.ops[oi].done)P.ops.splice(oi,1);
}
// nejbližší jednotky k bodu (deterministicky: vzdálenost, pak id)
function aiNearest(L,x,z,n){var a=L.slice();a.sort(function(p,q){return Math.hypot(p.x-x,p.z-z)-Math.hypot(q.x-x,q.z-z)||p.id-q.id;});return a.slice(0,n);}
function aiTake(pool,us){for(var i=0;i<us.length;i++){var k=pool.indexOf(us[i]);if(k>=0)pool.splice(k,1);}}
// průzkum: bez známé nepřátelské základny pošle jednu rychlou jednotku k nejbližšímu neprozkoumanému sektoru
function aiScout(P,hq,pool,kb){
  if(time<P.scoutT)return;
  var su=P.scu;if(su&&su.dead){P.scu=null;P.scoutT=time+60;return;}   // průzkumník padl: další až za minutu
  if(su&&su.aisc>time&&su.order&&su.order.type==='move')return;   // průzkumník ještě jede
  var hqK=false,i;for(i=0;i<kb.length;i++)if(kb[i].type==='hq')hqK=true;
  var c=pool.filter(function(u){return u.type==='scout'||u.type==='raider';});if(!c.length&&!hqK)c=pool.filter(function(u){return !u.def.air;});if(!c.length)return;
  // bez známého velitelství: sektor soupeře (barva sektorů je veřejná), pak nejvzdálenější neprozkoumaný (základny bývají daleko od sebe);
  // se známým velitelstvím: neprozkoumané zdroje (nejdřív soupeřovy, vlastník je na mapě vidět), rychlým vozem každých 60 s
  var best=null,bd=1e9;
  if(su&&!su.dead&&su.aisd>=0&&Math.hypot(su.x-SECTORS[su.aisd].x,su.z-SECTORS[su.aisd].z)<70)P.vis[su.aisd]=1;   // průzkumník dojel do středu sektoru
  if(!hqK)for(i=0;i<SECTORS.length;i++){var S=SECTORS[i],foe=S.owner>=0&&S.owner!==NEUT&&S.owner!==AIT;
    if(S.owner===AIT||P.vis[i]||(!foe&&aiExpl(S.x,S.z)))continue;   // sektor soupeře se prozkoumává, dokud tam AI nezná jeho budovu nebo průzkumník nedojel
    if(foe){var kn=false;for(var j=0;j<kb.length;j++)if(kb[j].team===S.owner&&sectorAt(kb[j].x,kb[j].z)===i)kn=true;if(kn)continue;}
    var d=-Math.hypot(S.x-hq.x,S.z-hq.z)-(foe?5000:0);if(d<bd){bd=d;best=S;}}
  else for(i=0;i<RSRC.length;i++){var R=RSRC[i];if(R.owner===AIT||aiExpl(R.x,R.z))continue;d=Math.hypot(R.x-hq.x,R.z-hq.z)-(R.owner>=0&&R.owner!==NEUT?3000:0);if(d<bd){bd=d;best=R;}}
  if(!best)return;
  var u=aiNearest(c,best.x,best.z,1)[0];u.order={type:'move',x:best.x,z:best.z};u.target=null;u.aisd=hqK?-1:SECTORS.indexOf(best);u.aisc=time+30+1.5*Math.hypot(best.x-u.x,best.z-u.z)/(u.def.speed||8);P.scu=u;P.scoutT=time+(hqK?60:40);
  aiTake(pool,[u]);P.log.push({t:Math.round(time),tac:'scout',ri:-1,x:Math.round(best.x),z:Math.round(best.z),n:1,sup:false,tt:'',tm:-1,kind:'scout',seen:0,expl:0});
}
function aiWeighted(W){var s=0,k,last='';for(k in W)s+=W[k];if(s<=0)return '';var r=SRND()*s;for(k in W){if(W[k]>0)last=k;r-=W[k];if(r<=0&&W[k]>0)return k;}return last;}
// plán: každých DIFF[diff].ai.plan s vyhodnotí, co AI ví, a zvolí taktiku (váženě přes SRND)
function aiPlan(hq,pool,mine,cnt){
  var P=AIP[AIT],A=DIFF[diff].ai,i,e,k;
  if(time<P.next)return;P.next=time+A.plan;
  var kb=aiKnownB(),tw=[],aa=[],sup=[],vu=[],eco=[];
  for(i=0;i<kb.length;i++){e=kb[i];if(e.def.wpn==='aa')aa.push(e);else if(e.def.wpn)tw.push(e);else eco.push(e);if(AISUP[e.type])sup.push(e);}
  for(i=0;i<ents.length;i++){e=ents[i];if(e.b||!aiFoe(e)||!aiSeen(e.x,e.z))continue;vu.push(e);if(e.type==='harv')sup.push(e);else if(e.def.wpn==='aa')aa.push(e);}
  var rsT=[];if(RULES.res2)for(i=0;i<RSRC.length;i++){var R=RSRC[i];if(R.owner>=0&&R.owner!==AIT&&R.owner!==NEUT&&aiExpl(R.x,R.z))rsT.push(R);}
  for(i=0;i<P.hs.length;i++){var hs=P.hs[i];if(hs.t>time-150&&!DEAD[hs.tm])rsT.push({x:hs.x,z:hs.z,owner:hs.tm,hv:1});}   // místa, kde AI nedávno viděla sběrače
  aiScout(P,hq,pool,kb);
  var mainOn=false;for(i=0;i<P.ops.length;i++){var o2=P.ops[i];if(o2.main)mainOn=true;
    if(o2.tac==='siege')for(k=pool.length-1;k>=0;k--){e=pool[k];if(e.type!=='arty')continue;e.aiop=o2.id;e.target=null;o2.u.push(e);aiOrder(e,o2);pool.splice(k,1);}}   // nové raketomety jedou k obléhání
  var gnd=pool.filter(function(u){return !u.def.air;}),big=gnd.slice(),fast=gnd.filter(function(u){return u.type==='scout'||u.type==='raider';}),heli=pool.filter(function(u){return u.type==='heli';});
  if(fast.length<2)fast=fast.concat(gnd.filter(function(u){return u.def.veh&&fast.indexOf(u)<0;})).slice(0,4);
  if(fast.length<2)fast=fast.concat(gnd.filter(function(u){return u.type==='rocket'||u.type==='soldier';}).slice(0,3-fast.length));   // bez vozů: nájezd pěchotou
  // hlavní úder si vezme i jednotky z rozpínání a obrany (ty se ukončí), jinak by se armáda rozptýlila po mapě
  for(i=0;i<P.ops.length;i++){var po=P.ops[i];if(po.tac!=='expand'&&po.tac!=='defend')continue;for(k=0;k<po.u.length;k++){e=po.u[k];if(!e.dead&&e.aiop===po.id&&!e.def.air)big.push(e);}}
  var arty=big.filter(function(u){return u.type==='arty';}).length;
  // hlavní cíl: známé velitelství, jinak nejbližší známá budova
  var T=null,td=1e9;for(i=0;i<kb.length;i++){e=kb[i];var dd=Math.hypot(e.x-hq.x,e.z-hq.z)-(e.type==='hq'?2000:0);if(dd<td){td=dd;T=e;}}
  // ohrožení: viditelné nepřátelské bojové jednotky do 700 m od vlastních budov
  var thr=null;for(i=0;i<vu.length&&!thr;i++){e=vu[i];if(!e.def.wpn)continue;for(k=0;k<mine.length;k++){var tdx=mine[k].x-e.x,tdz=mine[k].z-e.z;if(mine[k].b&&tdx*tdx+tdz*tdz<490000){thr=e;break;}}}
  var W={},ok=function(t){return A.tactics.indexOf(t)>=0;};
  var expT=aiExpandTarget(hq);
  if(ok('expand')&&expT&&gnd.length>=2)W.expand=time<300?4:2;
  var zt=zonAiThreat(AIT);if(zt)zt=zonPt(zt,hq.x,hq.z);   // zóna dominanty AI, o kterou se bojuje (37-zony): nejbližší podzóna
  if(ok('defend')&&gnd.length>=3)W.defend=thr||zt?3:(P.last!=='defend'&&time>200?.4:0);
  if(ok('raid')&&time>120&&fast.length>=2&&(sup.length||rsT.length))W.raid=3;
  if(ok('feint')&&!mainOn&&time>270&&T&&big.length>=AIWV[AIT]+3)W.feint=2.5;
  if(ok('assault')&&!mainOn&&time>270&&T&&big.length>=AIWV[AIT])W.assault=3;
  var sgOk=ok('siege')&&!mainOn&&time>240&&tw.length>=2&&big.length>=4;
  if(sgOk)W.siege=1.5+tw.length*.3;
  var dropT=heli.length?aiDropTarget(hq,sup.concat(eco),aa):null;
  if(ok('drop')&&dropT)W.drop=2+(A.react&&aa.length<=1?3:0);
  for(k in W)if(k===P.last)W[k]*=.35;   // neopakovat stejnou taktiku pořád dokola
  var tac=aiWeighted(W);P.lw={t:Math.round(time),W:W,tw:tw.length,big:big.length,fast:fast.length,sup:sup.length,rs:rsT.length,main:mainOn};   // ladění (testy): poslední váhy
  if(A.react&&sgOk&&tw.length>=4&&(arty||P.last!=='siege'))tac='siege';   // reakce: shluk věží = dělostřelectvo
  else if(A.react&&W.drop&&aa.length===0&&P.last!=='drop'&&SRND()<.5)tac='drop';   // reakce: bez PVO = vrtulníky
  if(!tac)return;
  P.last=tac;
  if(tac==='feint'||tac==='assault'||tac==='siege'){   // svolání: ukončit rozpínání a obranu, jejich jednotky jdou do hlavního úderu
    for(i=0;i<P.ops.length;i++){po=P.ops[i];if(po.tac==='expand'||po.tac==='defend')aiOpEnd(po);}
    for(i=P.ops.length-1;i>=0;i--)if(P.ops[i].done)P.ops.splice(i,1);
    gnd=big;}
  var us,rt;
  if(tac==='expand'){us=aiNearest(gnd,expT.x,expT.z,Math.min(6,Math.max(3,Math.floor(gnd.length/3))));var eo=aiOp(P,hq,'expand',us,null,expT.x,expT.z,null,0,false,expT.foe);if(eo){eo.sec=!!expT.sec;eo.zon=expT.zon>=0?expT.zon:-1;}}
  else if(tac==='defend'){var px=thr?thr.x:zt?zt.x:expT?expT.x:hq.x,pz=thr?thr.z:zt?zt.z:expT?expT.z:hq.z;us=aiNearest(gnd,px,pz,Math.min(8,Math.max(3,Math.floor(gnd.length/2))));aiOp(P,hq,'defend',us,null,px,pz,thr,0,false,false);}
  else if(tac==='raid'){
    var bt=null,bs=1e9,isR=false;
    for(i=0;i<sup.length;i++){e=sup[i];var s=Math.hypot(e.x-hq.x,e.z-hq.z)+aiRisk(hq.x,hq.z,null,e.x,e.z,tw)*300-(e.type==='harv'?250:0)+SRND()*150;if(s<bs){bs=s;bt=e;isR=false;}}
    for(i=0;i<rsT.length;i++){R=rsT[i];s=Math.hypot(R.x-hq.x,R.z-hq.z)+aiRisk(hq.x,hq.z,null,R.x,R.z,tw)*300+SRND()*150;if(s<bs){bs=s;bt=R;isR=true;}}
    us=aiNearest(fast,bt.x,bt.z,Math.min(5,fast.length));rt=aiPickRoute(P,hq.x,hq.z,bt.x,bt.z,tw);
    var ro=aiOp(P,hq,'raid',us,rt,bt.x,bt.z,isR?null:bt,0,false,true);if(ro&&isR)ro.foe=bt.owner;}
  else if(tac==='feint'){
    var lite=gnd.slice().sort(function(p,q){return (p.def.cost||0)-(q.def.cost||0)||p.id-q.id;}).slice(0,3);aiTake(gnd,lite);
    rt=aiPickRoute(P,hq.x,hq.z,T.x,T.z,tw);aiOp(P,hq,'feint',lite,rt,T.x,T.z,T,0,false,AISUP[T.type]);
    var rt2=aiPickRoute(P,hq.x,hq.z,T.x,T.z,tw);aiOp(P,hq,'assault',gnd,rt2,T.x,T.z,T,20+SRND()*20,true,AISUP[T.type]);
    AIWV[AIT]=Math.min(22,AIWV[AIT]+2);}
  else if(tac==='assault'){rt=aiPickRoute(P,hq.x,hq.z,T.x,T.z,tw);aiOp(P,hq,'assault',gnd,rt,T.x,T.z,T,0,true,AISUP[T.type]);AIWV[AIT]=Math.min(22,AIWV[AIT]+2);}
  else if(tac==='siege'){
    var cb=null,cn=-1;for(i=0;i<tw.length;i++){var n=0;for(k=0;k<tw.length;k++)if(Math.hypot(tw[k].x-tw[i].x,tw[k].z-tw[i].z)<250)n++;if(n>cn){cn=n;cb=tw[i];}}
    var cx=0,cz=0,m=0;for(i=0;i<tw.length;i++)if(Math.hypot(tw[i].x-cb.x,tw[i].z-cb.z)<250){cx+=tw[i].x;cz+=tw[i].z;m++;}cx/=m;cz/=m;
    rt=aiPickRoute(P,hq.x,hq.z,cx,cz,[]);
    var ax=rt.w?rt.w.x:hq.x,az=rt.w?rt.w.z:hq.z,dl=Math.hypot(ax-cx,az-cz)||1,stx=cx+(ax-cx)/dl*380,stz=cz+(az-cz)/dl*380,q=findFree(stx,stz,4,80);
    var art=gnd.filter(function(u){return u.type==='arty';}),esc2=gnd.filter(function(u){return u.type!=='arty';});   // doprovod = celá volná armáda (čeká mimo dostřel věží, bez raketometů pak útočí)
    if(art.length<2){P.wantArty=3;P.wantT=time+120;P.wantS=time+60;}
    var so=aiOp(P,hq,'siege',art.concat(esc2),rt,q[0],q[1],cb,0,true,false);if(so){so.cx=cx;so.cz=cz;so.foe=cb.team;so.tgt=null;}}
  else if(tac==='drop'){rt=aiPickRoute(P,hq.x,hq.z,dropT.x,dropT.z,aa);aiOp(P,hq,'drop',heli,rt,dropT.x,dropT.z,dropT,0,false,AISUP[dropT.type]);}
}
// cíl rozpínání: zdroj, který AI nedrží (s res2 přednost), jinak sektor; cizí zdroj = napadení zásobování soupeře
function aiExpandTarget(hq){
  var best=null,bs=1e9,i;
  var P=AIP[AIT],busy=function(x,z){for(var k=0;k<P.ops.length;k++){var o=P.ops[k];if(o.tac==='expand'&&o.tx===x&&o.tz===z)return true;}return false;};
  for(i=0;i<RSRC.length;i++){var R=RSRC[i];if(R.owner===AIT||busy(R.x,R.z))continue;var s=Math.hypot(R.x-hq.x,R.z-hq.z)+(R.owner>=0?200:0);if(s<bs){bs=s;best={x:R.x,z:R.z,foe:R.owner>=0&&R.owner!==NEUT};}}
  for(i=0;i<SECTORS.length;i++){var S=SECTORS[i];if(S.owner===AIT||busy(S.x,S.z))continue;s=Math.hypot(S.x-hq.x,S.z-hq.z)+(S.owner>=0?250:0)+(RULES.res2?300:0)+(S.id===AIRS?-200:0);if(s<bs){bs=s;best={x:S.x,z:S.z,foe:false,sec:true};}}
  if(ZON.on)for(i=0;i<ZONES.length;i++){var Z=ZONES[i],za=zonPt(Z,hq.x,hq.z);if(Z.own===AIT||busy(za.x,za.z))continue;   // zóny dominant (37-zony): přednost podle prestiže, cizí držené jsou cíl útoku; cíl = nejbližší podzóna (leží v zóně)
    s=Math.hypot(za.x-hq.x,za.z-hq.z)-Z.pr*80+(Z.own>=0?150:0);if(s<bs){bs=s;best={x:za.x,z:za.z,foe:Z.own>=0&&Z.own!==NEUT,zon:i};}}
  return best;
}
// cíl výsadku: známá hospodářská budova nebo sběrač daleko od známé PVO
function aiDropTarget(hq,L,aa){
  var best=null,bs=1e9;
  for(var i=0;i<L.length;i++){var e=L[i],pv=0;if(e.dead)continue;for(var k=0;k<aa.length;k++)if(Math.hypot(aa[k].x-e.x,aa[k].z-e.z)<(aa[k].def.range||300)+60)pv++;if(pv)continue;
    var s=Math.hypot(e.x-hq.x,e.z-hq.z)*.5-(AISUP[e.type]?300:0);if(s<bs){bs=s;best=e;}}
  return best;
}
// hlášení manévru, který hráč vidí (pohled ME, mimo simulaci, z updateUI)
function aiAnnounce(){
  if(state!=='play'||MP.on)return;
  for(var t=0;t<3;t++){var P=AIP[t];if(!P||HUMAN[t])continue;
    for(var i=0;i<P.ops.length;i++){var o=P.ops[i];if(o.done||o.foe!==ME||o.st===2||o.tac==='expand'||o.tac==='defend'||AIANN[t*1e6+o.id])continue;
      var su=null;for(var k=0;k<o.u.length&&!su;k++){var u=o.u[k];if(!u.dead&&visNow(u.x,u.z))su=u;}
      if(!su)continue;AIANN[t*1e6+o.id]=1;
      var nm=rsSecName(su.x,su.z);
      msg(o.tac==='raid'?'⚠ Nájezd na naše zásobování ze směru '+nm+'!':o.tac==='drop'?'⚠ Nepřátelské vrtulníky v týlu – '+nm+'!':o.tac==='siege'?'⚠ Nepřátelské dělostřelectvo obléhá naše věže ('+nm+')!':'⚔ Nepřítel útočí ze směru '+nm+'!',4500);
      auChime('deny');return;}}
}
// ladicí API 7b (testy, snímky): __wx2.fog(h,k) výšková mlha, .doy(d) den v roce, .tod(t) pevná denní doba (null = zpět na hodiny hry), .real(true/false) skutečné slunce i v menu
window.__wx2={atmo:function(o){ATOVR=o||null;},pos:function(d,t){return sunPosPraha(d,t);},dir:function(d,t){var q=sunPosPraha(d,t);return sunWorldDir(q.az,q.el,new THREE.Vector3()).toArray();},fog:function(h,k){if(h===null){FOGOVR=false;return;}if(isNum(h)&&isNum(k)){WXFOG.h=h;WXFOG.k=Math.max(0,Math.min(1,k));FOGOVR=true;}},doy:function(d){if(d===null){DOYOVR=false;return;}if(isNum(d)){SUNDOY=Math.max(1,Math.min(365,d));DOYOVR=true;SUNFORCE=true;}},tod:function(t){if(t===null){WXTODF=null;return;}if(isNum(t)){WXTODF=((t%1)+1)%1;SUNFORCE=true;}},real:function(b){SUNFORCE=!!b;},legacy:function(b){SUNLEG=!!b;},simd:function(){return {on:SIMD.on,dt:SIMD.dt,doy:SIMD.doy,tod0:SIMD.tod0,fogH:SIMD.fogH,fogK:SIMD.fogK,nk:SIMD.nk,wf:[WXFOG.h,WXFOG.k]};}};
window.__ppLoaded.push('75-pocasi-ai');
