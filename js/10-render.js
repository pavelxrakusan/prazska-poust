'use strict';
// Pražská poušť (beta) – jádro hry, část 10-render: renderer, kvalita, barevný prostor a světla, atmosféra, částice, otisky, prach, postprocessing.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ================= renderer =================
var cv=$('c'),ov=$('ov'),octx=ov.getContext('2d'),mini=$('mini'),mctx=mini.getContext('2d');
var renderer=new THREE.WebGLRenderer({canvas:cv,antialias:true,powerPreference:'high-performance'});
// ---------- úroveň kvality (nízká / střední / vysoká) ----------
// Volba v nastavení (localStorage pp_q: auto|low|mid|high), v #bench přes &q=. Rozhoduje se při startu stránky; LOWQ = nízká úroveň (zachovaná stará zkratka).
// Automatika: dotyk nebo slabá GPU = low, neznámá GPU = mid, jinak high (a po ~30 snímcích hry, když je medián snímku > 25 ms, o stupeň níž, jednou; viz qAutoFrame).
var QSET='auto';try{var _qv=localStorage.getItem('pp_q');if(/^(low|mid|high)$/.test(_qv))QSET=_qv;}catch(_){}
var GPUINFO='';try{var _gl=renderer.getContext(),_dx=_gl.getExtension('WEBGL_debug_renderer_info');if(_dx)GPUINFO=String(_gl.getParameter(_dx.UNMASKED_RENDERER_WEBGL)||'');}catch(_){}
var GPUWEAK=/SwiftShader|llvmpipe|softpipe|Mali-4\d\d|Adreno \(TM\) [3-5]\d\d|PowerVR/i.test(GPUINFO);
var QB=BENCH?/[#&]q=(low|mid|high)(?:&|$)/.exec(location.hash):null;
var Q='high',QAUTO=false;
if(QB)Q=QB[1];
else if(QSET!=='auto')Q=QSET;
else if(TOUCH||GPUWEAK)Q='low';
else if(!GPUINFO)Q='mid';
else QAUTO=!BENCH;
var LOWQ=(Q==='low'),QPR={low:1,mid:1.25,high:1.75};
window.__q=function(){return {q:Q,set:QSET,auto:QAUTO,gpu:GPUINFO,weak:GPUWEAK,pr:renderer.getPixelRatio()};};
renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,QPR[Q]));
renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFShadowMap;
// ---------- barevný prostor a světla (r187: fyzikální jednotky) ----------
// Konstanty světel na jednom místě. Vynásobí původní (r128) intenzity tak, aby jas sedl na r128 bez postu (tests/compare.py, ladění tests/lightsweep.py).
// r128 počítal světlo v gamma prostoru (nižší kontrast), r187 v lineárním: slunce (sun) je proto silnější než pi a okolní světlo (hemi) slabší.
// Den: sun/hemi, noc: sunN/hemiN (původní .26 základ), pt = záblesky (PointLight bez zákona 1/r^2, decay 0, jako v r128), port* = náhled velitele.
var LIGHT_K={hemi:.9,sun:3.8,hemiN:2.2,sunN:2.4,pt:Math.PI,portHemi:5.4,portDir:5.4,portRim:5.4};
var SRGB_LUT=(function(){var l=new Uint8Array(256);for(var i=0;i<256;i++){var v=i/255;l[i]=Math.round(255*(v<=.0031308?v*12.92:1.055*Math.pow(v,1/2.4)-.055));}return l;})();
function sTex(t){t.colorSpace=THREE.SRGBColorSpace;return t;}   // barevné CanvasTexture jsou sRGB, datové (DataTexture) ne
var scene=new THREE.Scene();
var SKY=0xe8c9a0;
scene.background=new THREE.Color(SKY);
scene.fog=new THREE.Fog(SKY,2000,6000);
var camera=new THREE.PerspectiveCamera(48,1,1,14000);
var hemi=new THREE.HemisphereLight(0xdfe8f2,0x8a6b46,0.52*LIGHT_K.hemi);scene.add(hemi);
var sun=new THREE.DirectionalLight(0xffd7a0,1.05*LIGHT_K.sun);
sun.castShadow=true;
// velikost stínové mapy podle kvality: nízká 1024 (stíny jsou tam stejně vypnuté), střední 2048, vysoká 4096 (když to GPU dovolí)
function shadowMapSize(){return Q==='low'?1024:(Q==='high'&&renderer.capabilities.maxTextureSize>=4096?4096:2048);}
var SHM=shadowMapSize();sun.shadow.mapSize.set(SHM,SHM);sun.shadow.bias=-0.0003;sun.shadow.normalBias=1.4;   // bias a normalBias se každý snímek přepočítají podle velikosti texelu (viz updateCamera)
scene.add(sun);scene.add(sun.target);
var SUNDIR=new THREE.Vector3(-0.62,0.50,0.46).normalize();
// ================= atmosféra: nebe, částice, otisky, prach, postprocessing =================
var SKYH=new THREE.Color(SKY),SKYZ=new THREE.Color(0x6c8fb3);
var skyDome=new THREE.Mesh(new THREE.SphereGeometry(12500,24,16),new THREE.ShaderMaterial({
  side:THREE.BackSide,depthWrite:false,fog:false,
  uniforms:{uSun:{value:SUNDIR},uHor:{value:SKYH},uZen:{value:SKYZ}},
  vertexShader:'varying vec3 vD;void main(){vD=position;vec4 p=modelViewMatrix*vec4(position,1.0);gl_Position=projectionMatrix*p;gl_Position.z=gl_Position.w*0.99995;}',
  fragmentShader:'uniform vec3 uSun,uHor,uZen;varying vec3 vD;void main(){vec3 d=normalize(vD);float h=clamp(d.y,0.0,1.0);vec3 c=mix(uHor,uZen,pow(h,0.38));float s=max(dot(d,normalize(uSun)),0.0);c+=vec3(1.0,0.70,0.40)*(pow(s,5.0)*0.30+pow(s,60.0)*0.9+pow(s,900.0)*6.0);gl_FragColor=vec4(c,1.0);\n#include <colorspace_fragment>\n}'
}));
skyDome.frustumCulled=false;skyDome.renderOrder=-10;scene.add(skyDome);

// ---------- částice (bodové sprity, dvě fronty: kouř = normální míchání, oheň = aditivní/HDR) ----------
var PSCALE={value:700};
function mkPool(max,additive){
  var pos=new Float32Array(max*3),col=new Float32Array(max*4),siz=new Float32Array(max),sed=new Float32Array(max),st=new Float32Array(max*16);
  var g=new THREE.BufferGeometry(),aP=new THREE.BufferAttribute(pos,3),aC=new THREE.BufferAttribute(col,4),aS=new THREE.BufferAttribute(siz,1),aD=new THREE.BufferAttribute(sed,1);
  [aP,aC,aS,aD].forEach(function(a){a.setUsage(THREE.DynamicDrawUsage);});
  g.setAttribute('position',aP);g.setAttribute('pcol',aC);g.setAttribute('psize',aS);g.setAttribute('pseed',aD);g.setDrawRange(0,0);
  var m=new THREE.ShaderMaterial({
    uniforms:{uScale:PSCALE},transparent:true,depthWrite:false,blending:additive?THREE.AdditiveBlending:THREE.NormalBlending,
    vertexShader:'attribute vec4 pcol;attribute float psize;attribute float pseed;varying vec4 vC;varying float vS;uniform float uScale;void main(){vC=pcol;vS=pseed;vec4 mv=modelViewMatrix*vec4(position,1.0);gl_Position=projectionMatrix*mv;gl_PointSize=clamp(psize*uScale/max(-mv.z,1.0),0.0,360.0);}',
    fragmentShader:'varying vec4 vC;varying float vS;void main(){vec2 p=gl_PointCoord*2.0-1.0;float r=dot(p,p);if(r>1.0)discard;float c=cos(vS*6.283),s=sin(vS*6.283);vec2 q=mat2(c,-s,s,c)*p;float n=0.55+0.30*sin(q.x*3.1+vS*17.0)*sin(q.y*2.7+vS*9.0)+0.18*sin(q.x*7.3+q.y*5.1+vS*31.0);float d=1.0-sqrt(r);float al=smoothstep(0.0,0.55,d*(0.6+0.8*n));vec3 pc=vC.rgb;pc=mix(pow(pc,vec3(2.2)),pc,step(vec3(1.0),pc));gl_FragColor=vec4(pc,vC.a*al);\n#include <colorspace_fragment>\n}'
  });
  var pts=new THREE.Points(g,m);pts.frustumCulled=false;pts.renderOrder=additive?4:3;scene.add(pts);
  var P={n:0,max:max};
  P.add=function(x,y,z,vx,vy,vz,life,s0,s1,a0,r0,g0,b0,r1,g1,b1,grav,drag){
    if(P.n>=max)return;
    var i=P.n++,k=i*3,o=i*16;
    pos[k]=x;pos[k+1]=y;pos[k+2]=z;sed[i]=Math.random();
    st[o]=vx;st[o+1]=vy;st[o+2]=vz;st[o+3]=0;st[o+4]=life;st[o+5]=s0;st[o+6]=s1;st[o+7]=a0;
    st[o+8]=r0;st[o+9]=g0;st[o+10]=b0;st[o+11]=r1;st[o+12]=g1;st[o+13]=b1;st[o+14]=grav||0;st[o+15]=drag||0;
  };
  P.update=function(dt){
    for(var i=0;i<P.n;){
      var o=i*16,k=i*3;
      st[o+3]+=dt;
      if(st[o+3]>=st[o+4]){
        var l=--P.n;
        if(i!==l){var lk=l*3,lo=l*16;pos[k]=pos[lk];pos[k+1]=pos[lk+1];pos[k+2]=pos[lk+2];sed[i]=sed[l];for(var q=0;q<16;q++)st[o+q]=st[lo+q];}
        continue;
      }
      var t=st[o+3]/st[o+4],dr=Math.max(0,1-st[o+15]*dt);
      st[o]*=dr;st[o+1]=st[o+1]*dr-st[o+14]*dt;st[o+2]*=dr;
      pos[k]+=st[o]*dt;pos[k+1]+=st[o+1]*dt;pos[k+2]+=st[o+2]*dt;
      var tt=Math.sqrt(t);
      siz[i]=st[o+5]+(st[o+6]-st[o+5])*tt;
      var c=i*4,a=st[o+7]*Math.min(1,t*9)*Math.pow(1-t,1.3);
      col[c]=st[o+8]+(st[o+11]-st[o+8])*t;col[c+1]=st[o+9]+(st[o+12]-st[o+9])*t;col[c+2]=st[o+10]+(st[o+13]-st[o+10])*t;col[c+3]=a;
      i++;
    }
    aP.needsUpdate=aC.needsUpdate=aS.needsUpdate=aD.needsUpdate=true;
    g.setDrawRange(0,P.n);
  };
  P.clear=function(){P.n=0;g.setDrawRange(0,0);};
  return P;
}
var SMK=mkPool(LOWQ?1400:4500,false),FIR=mkPool(LOWQ?1200:3500,true);
function hexRGB(h){return [(h>>16&255)/255,(h>>8&255)/255,(h&255)/255];}
function rnd(a){return (Math.random()-.5)*a;}
var SANDC=0xd9b27c;
function puff(x,y,z,col,size,dur,rise){
  var c=hexRGB(col||0xd8d0c2),s=size||1,d=dur||.9,r=rise||0,sh=.92+Math.random()*.14;
  SMK.add(x,y,z,rnd(s*.5),r/d+rnd(.5),rnd(s*.5),d*(.8+Math.random()*.5),s*1.3,s*4.6,.55,c[0]*sh,c[1]*sh,c[2]*sh,c[0]*.8,c[1]*.8,c[2]*.8,-.4,.7);
}
function dustPuff(x,y,z,s){
  SMK.add(x+rnd(s),y,z+rnd(s),rnd(s*1.4),.6+Math.random()*1.2,rnd(s*1.4),1.1+Math.random()*.8,s*.9,s*3.6,.34,.80,.68,.50,.72,.62,.47,-.2,1.3);
}
function fireLick(x,y,z,s){
  FIR.add(x+rnd(s),y,z+rnd(s),rnd(s*.6),2.2+Math.random()*3,rnd(s*.6),.5+Math.random()*.45,s*1.4,s*.4,.9,2.4,1.35,.45,.55,.08,.02,-5,1.1);
}
// ---------- létající trosky (jeden InstancedMesh, balistika, jen vizuál: žádný přístup ze simulace) ----------
var DEBN=LOWQ?24:(Q==='mid'?90:180),DEB=null,DEBA=[],DEBD=new THREE.Object3D(),DEBPAL=[[0x2b2825,0x3a3632,0x5a3d2a,0x1c1a18,0x6b6760],[0xb9b09c,0x8f8a7e,0x7a756b,0xa8452f,0xc9bea4]].map(function(p){return p.map(function(h){return new THREE.Color(h);});}),FXQ=[];
(function(){
  var g=new THREE.BoxGeometry(1,1,1);g.userData.shared=true;
  DEB=new THREE.InstancedMesh(g,new THREE.MeshLambertMaterial({color:0xffffff}),DEBN);
  DEB.setColorAt(0,DEBPAL[0][0]);DEB.instanceMatrix.setUsage(THREE.DynamicDrawUsage);DEB.instanceColor.setUsage(THREE.DynamicDrawUsage);
  DEB.frustumCulled=false;DEB.count=0;DEB.castShadow=false;scene.add(DEB);
})();
function debrisAdd(x,y,z,vx,vy,vz,sz,kind,trail){
  if(DEBA.length>=DEBN)return;
  var pl=DEBPAL[kind||0];
  DEBA.push({x:x,y:y,z:z,vx:vx,vy:vy,vz:vz,rx:Math.random()*6,ry:Math.random()*6,rz:Math.random()*6,wx:rnd(14),wy:rnd(14),wz:rnd(14),
    sx:sz*(.6+Math.random()*.8),sy:sz*(.4+Math.random()*.7),sz:sz*(.6+Math.random()*.8),c:pl[(Math.random()*pl.length)|0],t:0,life:1.5+Math.random()*.7,tr:trail||0,tk:Math.random()*.05,rest:false,gy:0});
}
function debrisBurst(x,y,z,s,kind){
  var n=s>=4?2+((s*1.3)|0):0;if(LOWQ)n=Math.min(n,3);else n=Math.min(n,24);
  var v=Math.min(1.6,.65+s*.06),sz=Math.min(.7,(.12+s*.02));
  for(var i=0;i<n;i++){
    var a=Math.random()*6.283,sp=(4+Math.random()*10)*v;
    debrisAdd(x+rnd(s*.4),y,z+rnd(s*.4),Math.cos(a)*sp,(7+Math.random()*13)*v,Math.sin(a)*sp,sz*(.5+Math.random()),kind,Math.random()<.35?(Math.random()<.5?1:2):0);
  }
}
function debrisUpdate(dt){
  var n=DEBA.length,i,d,c=0;
  if(!n&&!DEB.count)return;
  for(i=n-1;i>=0;i--){
    d=DEBA[i];d.t+=dt;
    if(d.t>=d.life){DEBA[i]=DEBA[DEBA.length-1];DEBA.pop();continue;}
    if(!d.rest){
      d.vy-=24*dt;d.x+=d.vx*dt;d.y+=d.vy*dt;d.z+=d.vz*dt;d.rx+=d.wx*dt;d.ry+=d.wy*dt;d.rz+=d.wz*dt;
      var gy=H(d.x,d.z)+d.sy*.4;
      if(d.y<gy&&d.vy<0){
        if(d.vy<-5&&!d.bnc){d.bnc=1;d.y=gy;d.vy*=-.28;d.vx*=.45;d.vz*=.45;d.wx*=.4;d.wy*=.4;d.wz*=.4;dustPuff(d.x,gy,d.z,.35+d.sx);}
        else{d.y=gy;d.rest=true;d.life=Math.min(d.life,d.t+.5);dustPuff(d.x,gy,d.z,.3);}
      }
      d.tk-=dt;
      if(d.tr&&d.tk<=0){d.tk=.05;var f=1-d.t/d.life;
        if(d.tr===1)SMK.add(d.x,d.y,d.z,rnd(.6),.5,rnd(.6),.9,.35+d.sx*.6,1.6+d.sx*1.5,.35*f,.12,.11,.10,.26,.25,.24,-.4,.8);
        else FIR.add(d.x,d.y,d.z,rnd(.4),.3,rnd(.4),.28,.55+d.sx,.12,.9,3.0,1.4,.35,.7,.1,.02,0,.5);}
    }
    var k=Math.min(1,(d.life-d.t)*4);
    DEBD.position.set(d.x,d.y,d.z);DEBD.rotation.set(d.rx,d.ry,d.rz);DEBD.scale.set(d.sx*k,d.sy*k,d.sz*k);DEBD.updateMatrix();
    DEB.setMatrixAt(c,DEBD.matrix);DEB.setColorAt(c,d.c);c++;
  }
  DEB.count=c;DEB.instanceMatrix.needsUpdate=true;if(DEB.instanceColor)DEB.instanceColor.needsUpdate=true;
}
function fxLater(dt,f){FXQ.push({t:dt,f:f});}
function fxQUpdate(dt){for(var i=FXQ.length-1;i>=0;i--){var q=FXQ[i];if((q.t-=dt)<=0){FXQ.splice(i,1);q.f();}}}
function fxReset(){FXQ.length=0;DEBA.length=0;if(DEB)DEB.count=0;}
// valivý mrak prachu po zemi (zřícení budov, velké výbuchy)
function dustRing(x,z,r,sz,n,warm){
  var gy=H(x,z)+1;if(LOWQ)n=n>>1;
  for(var i=0;i<n;i++){var a=Math.random()*6.283,sp=r*(.5+Math.random()*.7),rr=r*.35*Math.random();
    SMK.add(x+Math.cos(a)*rr,gy+Math.random()*1.5,z+Math.sin(a)*rr,Math.cos(a)*sp,.4+Math.random()*1.4,Math.sin(a)*sp,3+Math.random()*2.8,sz*.7,sz*(2.2+Math.random()*1.2),.5,
      warm?.80:.74,warm?.69:.70,warm?.55:.64,.58,.55,.49,-.15,.7);}
}
function boom(x,z,y,size,col,kind){
  var gy=H(x,z)+(y||1),s=Math.max(1.5,size),i,a,sp,lo=LOWQ,bld=kind===1;
  auBoom(x,z,s,col===SANDC);
  if(col===SANDC){ // červ – písečný gejzír
    for(i=0;i<26;i++){a=Math.random()*6.28;sp=s*(.4+Math.random()*1.1);SMK.add(x+rnd(s*.6),gy-1,z+rnd(s*.6),Math.cos(a)*sp*.55,sp*(.5+Math.random()*.9),Math.sin(a)*sp*.55,1.8+Math.random()*1.8,s*.5,s*1.6,.6,.84,.70,.50,.72,.60,.44,6,.5);}
    return;
  }
  var c=hexRGB(col||0xffb347);
  // záblesk a horké jádro (HDR bílo-žlutá, rychle chladne do oranžové a rudé)
  FIR.add(x,gy,z,0,0,0,.12,s*1.1,s*2.3,.75,2.6,2.2,1.5,1.5,.8,.25,0,0);
  var nCore=lo?2:Math.min(bld?3:6,2+(s*.35|0));
  for(i=0;i<nCore;i++){a=Math.random()*6.28;sp=s*(.1+Math.random()*.45);
    FIR.add(x+rnd(s*.3),gy+Math.random()*s*.2,z+rnd(s*.3),Math.cos(a)*sp*.5,sp*(.15+Math.random()*.6),Math.sin(a)*sp*.5,.5+Math.random()*.4+s*.02,s*(1.1+Math.random()*.4),s*(2.2+Math.random()*.8),.65,2.4,1.3,.35,.8,.16,.02,-2.2,1.7);}
  var nF=Math.min(16,2+(s*.8|0));
  for(i=0;i<nF;i++){a=Math.random()*6.28;sp=s*(.3+Math.random()*1.3);
    FIR.add(x+rnd(s*.4),gy+Math.random()*s*.3,z+rnd(s*.4),Math.cos(a)*sp*.45,(.3+Math.random()*1.0)*sp*.55,Math.sin(a)*sp*.45,.45+Math.random()*.6,s*(.7+Math.random()*.4),s*(1.2+Math.random()*.8),.75,c[0]*2.0,c[1]*1.0,c[2]*.3,.55,.08,.012,-1.8,1.2);}
  // tmavý kouř (po ohni): rychle vyletí a stoupá
  var nS=Math.min(14,2+(s*.7|0));
  for(i=0;i<nS;i++){a=Math.random()*6.28;sp=s*(.1+Math.random()*.4);
    SMK.add(x+rnd(s*.6),gy+Math.random()*s*.4,z+rnd(s*.6),Math.cos(a)*sp,2+Math.random()*s*.5,Math.sin(a)*sp,2.4+Math.random()*2.4,s*.9,s*3.6,.6,.10,.09,.075,.30,.28,.26,-1.2,.7);}
  // hřib: sloup a hlava (velké výbuchy), delší život
  if(s>=4){
    var nSt=Math.min(lo?4:16,(s*1.2)|0),ns=Math.min(1.7,.6+s*.06);
    for(i=0;i<nSt;i++){SMK.add(x+rnd(s*.3),gy+Math.random()*s*.5,z+rnd(s*.3),rnd(s*.25),(7+Math.random()*6)*ns,rnd(s*.25),5+Math.random()*3.5,s*.7,s*2.6,.7,.16,.12,.09,.27,.26,.25,-.5,.55);}
    var nCap=Math.min(lo?4:10,(s*.7)|0);
    for(i=0;i<nCap;i++){a=Math.random()*6.28;sp=s*(.35+Math.random()*.4);
      SMK.add(x,gy+s*.8,z,Math.cos(a)*sp,(11+Math.random()*5)*ns,Math.sin(a)*sp,5+Math.random()*3,s*.9,s*3.4,.65,.14,.12,.10,.32,.30,.28,.9,1.15);}
  }
  var nSp=Math.min(lo?6:20,3+(s*1.5|0));
  for(i=0;i<nSp;i++){a=Math.random()*6.28;sp=10+Math.random()*20;
    FIR.add(x,gy,z,Math.cos(a)*sp*.7,sp*(.6+Math.random()*.8),Math.sin(a)*sp*.7,.7+Math.random()*.8,.4,.1,1,3.4,2.0,.7,1.1,.18,.02,22,.15);}
  // prachový prstenec po zemi
  var nD=Math.min(lo?4:18,3+(s*.8|0));
  for(i=0;i<nD;i++){a=Math.random()*6.28;sp=s*(1.0+Math.random()*.9);
    SMK.add(x,H(x,z)+.8,z,Math.cos(a)*sp,.4+Math.random()*.8,Math.sin(a)*sp,1.5+Math.random()*1.2,s*.6,s*2.6,.42,bld?.76:.78,bld?.72:.66,bld?.64:.5,.7,.62,.5,0,1.5);}
  // létající trosky
  debrisBurst(x,gy,z,s,bld?1:0);
  if(lo&&s>=3){for(i=0;i<Math.min(4,(s*.5)|0);i++){a=Math.random()*6.28;sp=7+Math.random()*13;SMK.add(x,gy+1,z,Math.cos(a)*sp,sp*(.7+Math.random()*.8),Math.sin(a)*sp,1.1+Math.random()*.8,.55,.4,.98,.10,.09,.08,.14,.12,.10,22,.15);}}
  if(s>=2.2)addDecal(x,z,s*(.9+Math.random()*.5)+1.5);
  if(visNow(x,z)||cam.dist<2000){flashLight(x,gy+3,z,0xff8a3a,Math.min(3.5,1+s*.3),s*6+10,.5);if(s>=2.4)shockwave(x,z,s);if(s>=6&&Math.hypot(x-cam.x,z-cam.z)<cam.dist*1.2)shake=Math.max(shake,Math.min(.1,s/90));}
}
function flash(u,t){
  if(u.team!==ME&&!visNow(u.x,u.z))return;
  var a=Math.atan2(t.x-u.x,t.z-u.z),L=u.b?(u.type==='mg'?3.4:3):(u.type==='tank'?6.8:(u.type==='htank'?7.4:(u.def.veh?2.6:.95))),y=u.b?(u.type==='mg'?3.4:5.3):(u.type==='tank'?2.35:(u.type==='htank'?4:(u.def.veh?2.4:1.3)));   // htank: ústí hlavně modelu tank_v2 (7,4 m od středu, 4 m nad zemí)
  if(u.mesh&&u.mesh.userData.glb)u.mesh.userData.mzi=(u.mesh.userData.mzi|0)+1;   // dvouhlavňová věž (mg): ústí se střídají (jen vizuál)
  var mzl=muzzleOf(u);if(mzl){a=mzl[3];L=Math.hypot(mzl[0]-u.x,mzl[2]-u.z);y=mzl[1]-eH(u);}   // tank z GLB: záblesk z ústí hlavně podle natočení věže (muzzleOf v 60-simulace)
  var px=mzl?mzl[0]:u.x+Math.sin(a)*L,py=eH(u)+y,pz=mzl?mzl[2]:u.z+Math.cos(a)*L,sa=Math.sin(a),ca=Math.cos(a);
  var heavy=u.type==='htank'||u.type==='arty',tk=heavy||u.type==='tank',rk=u.type==='rocket',s0=(u.def.veh||u.b?1.7:.65)*(heavy?1.7:(tk?1.35:(rk?2:1)));
  FIR.add(px,py,pz,sa*4,0,ca*4,.11,s0*1.2,s0*2.0,1,4.0,3.2,1.5,1.8,.9,.2,0,0);
  if(tk||rk){   // kužel hlavňového plamene vpřed
    for(var i=0;i<3;i++)FIR.add(px+sa*i*.5,py,pz+ca*i*.5,sa*(14+i*7)+rnd(1.5),rnd(1.2),ca*(14+i*7)+rnd(1.5),.1+i*.03,s0*(.5-i*.06),s0*(.9+i*.2),.95,3.6,2.4,.9,1.4,.5,.1,0,2);
    if(rk){SMK.add(px-sa*1.6,py,pz-ca*1.6,-sa*8+rnd(2),.6,-ca*8+rnd(2),.9,.8,3.6,.4,.82,.78,.72,.7,.7,.7,0,1.8);FIR.add(px-sa*1.2,py,pz-ca*1.2,-sa*9,0,-ca*9,.1,s0*.6,s0*1.0,.8,3.2,1.8,.6,1.2,.4,.08,0,2);}
  }
  if(u.def.veh||u.b||rk){SMK.add(px,py,pz,sa*2+rnd(1),.8,ca*2+rnd(1),tk?1.3:.9,.5,tk?3.2:2.2,tk?.32:.22,.8,.78,.74,.7,.7,.7,-.5,1.2);
    if(tk){dustPuff(px,eH(u)+.3,pz,1.1+(heavy?.5:0));dustPuff(u.x+sa*L*.6,eH(u)+.3,u.z+ca*L*.6,.9);}
    flashLight(px,py+.5,pz,0xffb060,tk?5.5:(rk?3.6:2.6),tk?46:26,tk?.18:.11);}
}

// ---------- otisky výbuchů na zemi (instancované kruhy) ----------
var DECN=LOWQ?90:360,decals=null,decI=0,UPV=new THREE.Vector3(0,1,0);
function decalInit(){
  var c=document.createElement('canvas');c.width=c.height=128;var g=c.getContext('2d');
  var gr=g.createRadialGradient(64,64,3,64,64,62);gr.addColorStop(0,'rgba(8,5,3,.9)');gr.addColorStop(.35,'rgba(14,9,5,.7)');gr.addColorStop(.7,'rgba(40,28,16,.28)');gr.addColorStop(1,'rgba(40,28,16,0)');
  g.fillStyle=gr;g.fillRect(0,0,128,128);
  g.strokeStyle='rgba(205,170,115,.32)';g.lineWidth=7;g.beginPath();g.arc(64,64,47,0,6.3);g.stroke();g.strokeStyle='rgba(235,205,150,.18)';g.lineWidth=4;g.beginPath();g.arc(64,64,55,0,6.3);g.stroke();
  for(var i=0;i<60;i++){var a=Math.random()*6.28,rr=14+Math.random()*44;g.fillStyle='rgba(10,6,3,'+(.1+Math.random()*.2)+')';g.beginPath();g.arc(64+Math.cos(a)*rr,64+Math.sin(a)*rr,2+Math.random()*7,0,6.3);g.fill();}
  var tex=sTex(new THREE.CanvasTexture(c));
  var geo=new THREE.PlaneGeometry(1,1);geo.rotateX(-Math.PI/2);
  var mat=fogPatch(new THREE.MeshBasicMaterial({map:tex,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-3,polygonOffsetUnits:-3}));
  decals=new THREE.InstancedMesh(geo,mat,DECN);decals.frustumCulled=false;decals.count=0;decals.renderOrder=1;scene.add(decals);
}
var _dm=new THREE.Matrix4(),_dq=new THREE.Quaternion(),_dp=new THREE.Vector3(),_ds=new THREE.Vector3();
function addDecal(x,z,r){
  if(!decals)return;
  var hy=Math.max(H(x,z),H(x+r*.7,z),H(x-r*.7,z),H(x,z+r*.7),H(x,z-r*.7));
  _dq.setFromAxisAngle(UPV,Math.random()*6.28);_dp.set(x,hy+.3,z);_ds.set(r*2,1,r*2);_dm.compose(_dp,_dq,_ds);
  decals.setMatrixAt(decI%DECN,_dm);decI++;decals.count=Math.min(decI,DECN);decals.instanceMatrix.needsUpdate=true;
}
function clearDecals(){decI=0;if(decals){decals.count=0;decals.instanceMatrix.needsUpdate=true;}}

// ---------- poletující prach (celé v GPU) ----------
var motes=null;
(function(){
  var N=LOWQ?90:340,P=new Float32Array(N*3);for(var i=0;i<N*3;i++)P[i]=Math.random();
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(P,3));
  var m=new THREE.ShaderMaterial({uniforms:{uC:{value:new THREE.Vector3()},uBox:{value:new THREE.Vector3(300,80,300)},uT:{value:0},uScale:PSCALE},transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,
    vertexShader:'uniform vec3 uC;uniform vec3 uBox;uniform float uT;uniform float uScale;varying float vA;void main(){vec3 w=fract(position+vec3(uT*0.018,uT*0.004,uT*0.011)*(0.6+position.zxy*0.8));vec3 wp=vec3(uC.x+(w.x-0.5)*uBox.x,uC.y+1.0+w.y*uBox.y,uC.z+(w.z-0.5)*uBox.z);vec4 mv=viewMatrix*vec4(wp,1.0);gl_Position=projectionMatrix*mv;float e=smoothstep(0.0,0.12,w.x)*smoothstep(1.0,0.88,w.x)*smoothstep(0.0,0.12,w.z)*smoothstep(1.0,0.88,w.z)*smoothstep(0.0,0.1,w.y)*smoothstep(1.0,0.7,w.y);vA=e;gl_PointSize=clamp((0.14+uBox.x*0.0022)*uScale/max(-mv.z,1.0),1.0,14.0);}',
    fragmentShader:'varying float vA;void main(){vec2 p=gl_PointCoord*2.0-1.0;float r=dot(p,p);if(r>1.0)discard;gl_FragColor=vec4(pow(vec3(1.0,0.82,0.55)*0.9,vec3(2.2)),vA*0.14*(1.0-r));\n#include <colorspace_fragment>\n}'
  });
  motes=new THREE.Points(g,m);motes.frustumCulled=false;motes.renderOrder=5;scene.add(motes);
})();
function fxFrame(){
  PSCALE.value=renderer.domElement.height/(2*Math.tan(camera.fov*Math.PI/360));
  skyDome.position.copy(camera.position);
  var u=motes.material.uniforms,bx=cl(cam.dist*1.1,120,900);
  u.uC.value.set(cam.x,H(cam.x,cam.z),cam.z);u.uBox.value.set(bx,bx*.28,bx);u.uT.value=anim;
}

// ---------- postprocessing: bloom + filmové ladění ----------
var FOGPOST={value:1};   // 1 = s postem (míchá se lineárně), 0 = bez postu (míchá se v zobrazovacím prostoru jako r128; viz setPost)
var composer=null,postOn=!LOWQ,gradePass=null,bloomPass=null;
// ladění gradingu: den (GRD) a noc (GRN) se plynule prolíná podle NIGHTU; hodnoty doladěny proti r128 s postem (tests/compare.py --post-ref)
var GRD={sat:.72,gam:.9,exp:1,con:.26,lift:0,warm:0,satd:.3,cool:.1,chr:.2,hue:0},GRN={sat:1.2,gam:1.1,exp:1,con:.2,lift:0,warm:.18,satd:0,cool:1,chr:0,hue:0};   // satd = přidaná sytost ve stínech a středních tónech (střechy, koruny), cool = chladný nádech stínů, hue = otočení odstínu v YIQ (rad, záporné = k žluté), chr = sytost jen u už sytých barev (koruny, střechy; terén zůstává)
var GRK=Object.keys(GRD),GRU=GRK.map(function(k){return 'u'+k.charAt(0).toUpperCase()+k.slice(1);});
var SUN_POST=4.9; // v postu je slunce silnější než v přímém režimu (LIGHT_K.sun), aby den seděl na r128 s postem
var GRADE={uniforms:{tDiffuse:{value:null},uExp:{value:1.0},uSat:{value:1.34},uGam:{value:1},uCon:{value:.2},uLift:{value:0},uWarm:{value:.18},uSatd:{value:0},uChr:{value:0},uHue:{value:0},uCool:{value:1},uVig:{value:1.2},uT:{value:0},uHaze:{value:0},uRay:{value:0},uSun:{value:new THREE.Vector2(.5,1.2)},uTilt:{value:0},uRes:{value:new THREE.Vector2(1,1)}},
  vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
  fragmentShader:['uniform sampler2D tDiffuse;uniform float uExp,uSat,uGam,uCon,uLift,uWarm,uSatd,uChr,uHue,uCool,uVig,uT,uHaze,uRay,uTilt;uniform vec2 uSun,uRes;varying vec2 vUv;',
    'vec3 aces(vec3 x){return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.0,1.0);}',
    'float hash(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}',
    'void main(){vec2 uv=vUv;',
    ' float hz=uHaze*smoothstep(0.35,1.0,vUv.y);',
    ' uv+=vec2(sin(vUv.y*150.0+uT*6.0)+0.6*sin(vUv.y*61.0-uT*3.7+vUv.x*25.0),cos(vUv.x*95.0+uT*4.6))*0.0009*hz;',
    ' vec3 c=texture2D(tDiffuse,uv).rgb;',
    ' if(uTilt>0.01){float b=uTilt*pow(clamp(abs(vUv.y-0.5)*2.0-0.35,0.0,1.0),2.0)*2.2;if(b>0.02){vec2 px=b/uRes;vec3 s=c;',
    '  s+=texture2D(tDiffuse,uv+vec2(px.x,0.0)).rgb;s+=texture2D(tDiffuse,uv-vec2(px.x,0.0)).rgb;s+=texture2D(tDiffuse,uv+vec2(0.0,px.y)).rgb;s+=texture2D(tDiffuse,uv-vec2(0.0,px.y)).rgb;',
    '  s+=texture2D(tDiffuse,uv+px*0.7).rgb;s+=texture2D(tDiffuse,uv-px*0.7).rgb;s+=texture2D(tDiffuse,uv+vec2(px.x,-px.y)*0.7).rgb;s+=texture2D(tDiffuse,uv+vec2(-px.x,px.y)*0.7).rgb;c=s/9.0;}}',
    ' if(uRay>0.01){vec2 d=(uSun-vUv)/28.0;vec2 p=vUv+d*hash(vUv+uT);float w=1.0;vec3 acc=vec3(0.0);',
    '  for(int i=0;i<28;i++){p+=d;vec3 sm=texture2D(tDiffuse,clamp(p,0.001,0.999)).rgb;acc+=sm*max(dot(sm,vec3(0.333))-0.6,0.0)*w;w*=0.94;}',
    '  c+=acc*uRay*0.11*vec3(1.0,0.78,0.48);}',
    ' c*=uExp;c=aces(c);c=mix(c*12.92,1.055*pow(c,vec3(1.0/2.4))-0.055,step(0.0031308,c));float l=dot(c,vec3(0.299,0.587,0.114));',
    ' c=mix(vec3(l),c,uSat);{float cs=(max(c.r,max(c.g,c.b))-min(c.r,min(c.g,c.b)))/max(max(c.r,max(c.g,c.b)),0.001);c=mix(vec3(l),c,1.0+uSatd*smoothstep(0.07,0.22,l)*(1.0-smoothstep(0.3,0.7,l))+uChr*smoothstep(0.3,0.65,cs));float yy=dot(c,vec3(0.299,0.587,0.114)),ii=dot(c,vec3(0.596,-0.274,-0.322)),qq=dot(c,vec3(0.211,-0.523,0.312));float ci=ii*cos(uHue)-qq*sin(uHue),cq=ii*sin(uHue)+qq*cos(uHue);c=vec3(yy+0.956*ci+0.621*cq,yy-0.272*ci-0.647*cq,yy-1.106*ci+1.703*cq);}c=pow(c,vec3(uGam));c=mix(c*mix(vec3(1.0),vec3(0.88,0.98,1.08),uCool),c*vec3(1.06,1.0,0.92),smoothstep(0.10,0.75,l));c=c*c*(3.0-2.0*c)*uCon+c*(1.0-uCon);c=c*(1.0-uLift)+uLift;',
    ' c=mix(c,c*vec3(1.04,0.98,0.9),uWarm);',
    ' vec2 q=vUv-0.5;c*=1.0-dot(q,q)*uVig;c=mix(c,c*vec3(1.0,0.92,0.82),clamp(dot(q,q)*1.3,0.0,0.3));',
    ' c+=(hash(vUv*vec2(1731.0,977.0)+uT)-0.5)*0.014;c=clamp(c,0.0,1.0);gl_FragColor=vec4(c,1.0);}'].join('\n')};
function initEnv(){
  if(LOWQ)return;
  try{
    var pm=new THREE.PMREMGenerator(renderer),es=new THREE.Scene();
    es.add(new THREE.Mesh(new THREE.SphereGeometry(100,24,16),skyDome.material));
    UMAT.envMap=pm.fromScene(es).texture;UMAT.needsUpdate=true;pm.dispose();
  }catch(err){if(window.console)console.warn('env off',err);}
}
function disposePost(){if(!composer)return;composer.passes.forEach(function(p){if(p.dispose)p.dispose();});composer.dispose();composer=null;gradePass=null;bloomPass=null;}   // EffectComposer.dispose() pasy neuvolní (bloom má vlastní RT)
function initPost(){
  if(composer)return false;
  var rt=null;
  try{
    var pr=renderer.getPixelRatio(),w=innerWidth,h=innerHeight;
    rt=new THREE.WebGLRenderTarget(Math.floor(w*pr),Math.floor(h*pr),{type:THREE.HalfFloatType,samples:Q==='high'?4:0});   // střední: bez MSAA
    composer=new EffectComposer(renderer,rt);composer.setPixelRatio(pr);composer.setSize(w,h);
    composer.addPass(new RenderPass(scene,camera));
    bloomPass=new UnrealBloomPass(new THREE.Vector2(w,h),.78,.7,.9);
    if(Q!=='high'){var bsz=bloomPass.setSize;bloomPass.setSize=function(bw,bh){bsz.call(this,Math.max(2,bw>>1),Math.max(2,bh>>1));};bloomPass.setSize(w*pr,h*pr);}   // střední: bloom v polovičním rozlišení (čtvrtina obrazovky)
    composer.addPass(bloomPass);
    gradePass=new ShaderPass(GRADE);composer.addPass(gradePass);
    return true;
  }catch(err){if(composer)disposePost();else if(rt)rt.dispose();composer=null;gradePass=null;bloomPass=null;postOn=false;if(window.console)console.warn('postprocessing off',err);return false;}
}
function renderFrame(){
  uiFrame();   // instance jednotek z poloh proxy (po interpolaci a mlze)
  W2.battleFrame();   // okolí výseku (beta2, 36-mapa2): výběr dlaždic W2 a uniformy podle světla a mlhy bitvy; bez okolí nic nedělá
  if(postOn&&composer){gradePass.uniforms.uT.value=anim%10;composer.render();}
  else renderer.render(scene,camera);
}
window.__ppLoaded.push('10-render');
