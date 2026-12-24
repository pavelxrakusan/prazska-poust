'use strict';
// Pražská poušť (beta) – jádro hry, část 90-vizual-hud: vizuál v4/v5 (holo, stopy, světla, noc, minimapa, krystaly, vraky), Modřany, drobné prvky z glTF, v6 (energie, silo, počasí, ovládání), HUD.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ---------- načtení ----------
// ================= VIZUÁL v4: holo prvky, stopy, světla, noc, minimapa =================
function teamHolo(e){return e.team===NEUT?HOLO_N:TCS[e.team];}   // barva výběru a popisku: barva týmu (neutrální = nábor světlá); výběr je tak čitelný i z výšky
var HOLO_T='#6FB3A5',HOLO_E='#E2553F',HOLO_N='#E9DDC6',NIGHTU={value:0},FOGOFF={value:0},HZ={haze:0,ray:0,tilt:0,el:0};
var HFONT='"Archivo",system-ui,sans-serif';
// ---------- 2D holo kreslení ----------
function holoRing(x,y,r,col,spin){   // výběr (A4): výplň a pulzující lem + rohové oblouky; puls z úhlu `spin` (reálný čas), levné 2D kreslení (žádný draw call)
  var ry=r*.6,a0=(spin||0),pu=.5+.5*Math.sin(a0*3.2);
  octx.save();
  octx.globalAlpha=.10+.08*pu;octx.fillStyle=col;octx.beginPath();octx.ellipse(x,y,r,ry,0,0,6.3);octx.fill();
  octx.globalAlpha=.55+.35*pu;octx.strokeStyle=col;octx.lineWidth=1.6;octx.beginPath();octx.ellipse(x,y,r*(1+.05*pu),ry*(1+.05*pu),0,0,6.3);octx.stroke();
  octx.globalAlpha=1;octx.shadowColor=col;octx.shadowBlur=8;octx.lineWidth=2.6;
  for(var k=0;k<4;k++){var a=a0+k*Math.PI/2;octx.beginPath();octx.ellipse(x,y,r,ry,0,a+.18,a+Math.PI/2-.55);octx.stroke();}
  octx.shadowBlur=0;octx.globalAlpha=.3;octx.lineWidth=1;octx.beginPath();octx.ellipse(x,y,r*.78,ry*.78,0,0,6.3);octx.stroke();
  octx.globalAlpha=1;octx.lineWidth=1.4;
  for(k=0;k<4;k++){var b=k*Math.PI/2,cx=Math.cos(b),cy=Math.sin(b);octx.beginPath();octx.moveTo(x+cx*(r+2),y+cy*(ry+2));octx.lineTo(x+cx*(r+7),y+cy*(ry+4.5));octx.stroke();}
  octx.restore();
}
function segBar(x,y,w,f,colF){
  var n=Math.max(4,Math.min(16,Math.round(w/6))),gap=1,sw=(w-gap*(n-1))/n,col=colF||(f>.5?HOLO_T:(f>.25?'#ffb84a':'#ff5a40'));
  octx.fillStyle='rgba(28,14,5,.62)';octx.fillRect(x-1,y-1,w+2,5);
  var fill=f*n;
  for(var i=0;i<n;i++){var p=Math.max(0,Math.min(1,fill-i));if(p<=0){octx.fillStyle='rgba(255,236,200,.13)';octx.fillRect(x+i*(sw+gap),y,sw,3);continue;}
    octx.fillStyle=col;octx.fillRect(x+i*(sw+gap),y,sw*p,3);if(p<1){octx.fillStyle='rgba(255,236,200,.13)';octx.fillRect(x+i*(sw+gap)+sw*p,y,sw*(1-p),3);}}
}
function chevrons(x,y,n){
  octx.save();octx.strokeStyle='#ffd9a0';octx.shadowColor='#ffb84a';octx.shadowBlur=4;octx.lineWidth=2;
  for(var i=0;i<n;i++){var yy=y-i*4;octx.beginPath();octx.moveTo(x-5,yy+2);octx.lineTo(x,yy-1.5);octx.lineTo(x+5,yy+2);octx.stroke();}
  octx.restore();
}
function leaderLabel(sx,sy,title,sub,col){
  var W=innerWidth,dir=sx>W-260?-1:1,ex=sx+dir*46,ey=sy-56;
  octx.save();
  octx.font='600 12.5px '+HFONT;var tw=Math.max(octx.measureText(title).width,0);octx.font='500 10.5px '+HFONT;tw=Math.max(tw,octx.measureText(sub).width)+12;
  octx.strokeStyle='rgba(255,246,228,.78)';octx.lineWidth=1;octx.beginPath();octx.moveTo(sx,sy);octx.lineTo(ex,ey);octx.lineTo(ex+dir*tw,ey);octx.stroke();
  octx.fillStyle=col;octx.shadowColor=col;octx.shadowBlur=10;octx.beginPath();octx.arc(sx,sy,3.4,0,6.3);octx.fill();
  octx.shadowBlur=0;octx.fillStyle='rgba(255,246,228,.85)';octx.fillRect(ex-1.5,ey-1.5,3,3);
  octx.textAlign=dir>0?'left':'right';octx.shadowColor='rgba(0,0,0,.8)';octx.shadowBlur=4;
  octx.font='600 12.5px '+HFONT;octx.fillStyle='#fff';octx.fillText(title,ex+dir*6,ey-6);
  octx.font='500 10.5px '+HFONT;octx.fillStyle=col;octx.fillText(sub,ex+dir*6,ey+13);
  octx.restore();
}
function holoBox(x,y,w,h){
  octx.save();octx.fillStyle='rgba(61,230,211,.08)';octx.fillRect(x,y,w,h);
  octx.strokeStyle='rgba(61,230,211,.45)';octx.lineWidth=1;octx.strokeRect(x+.5,y+.5,w,h);
  octx.strokeStyle=HOLO_T;octx.lineWidth=2;octx.shadowColor=HOLO_T;octx.shadowBlur=6;var c=Math.min(14,w/3,h/3);
  [[x,y,1,1],[x+w,y,-1,1],[x,y+h,1,-1],[x+w,y+h,-1,-1]].forEach(function(q){octx.beginPath();octx.moveTo(q[0]+q[2]*c,q[1]);octx.lineTo(q[0],q[1]);octx.lineTo(q[0],q[1]+q[3]*c);octx.stroke();});
  octx.restore();
}
function drawOrders(){
  octx.save();octx.lineWidth=1.3;octx.setLineDash([5,6]);octx.lineDashOffset=-anim*24;
  for(var i=0;i<selection.length&&i<40;i++){
    var u=selection[i];if(u.dead||u.b||u.team!==ME)continue;
    var s=toScreen(u.x,eH(u)+.6,u.z);if(s.z>1)continue;
    var tg=null,col=HOLO_T;
    if(u.target&&!u.target.dead&&shownP(u.target)){tg=toScreen(u.target.x,eH(u.target)+1,u.target.z);col=HOLO_E;}
    else if(u.goal){tg=toScreen(u.goal.x,H(u.goal.x,u.goal.z)+.6,u.goal.z);}
    if(!tg||tg.z>1)continue;
    octx.strokeStyle=col;octx.globalAlpha=.55;octx.beginPath();octx.moveTo(s.x,s.y);octx.lineTo(tg.x,tg.y);octx.stroke();
    octx.globalAlpha=.9;octx.setLineDash([]);octx.beginPath();octx.moveTo(tg.x,tg.y-4);octx.lineTo(tg.x+4,tg.y);octx.lineTo(tg.x,tg.y+4);octx.lineTo(tg.x-4,tg.y);octx.closePath();octx.stroke();octx.setLineDash([5,6]);
  }
  octx.restore();
}
function drawSelLabel(){
  if(!selection.length)return;
  var e=selection[0];if(e.dead||!shownP(e))return;
  var y=e.osm?e.top+2:eH(e)+(e.b?4:1.2),s=toScreen(e.x,y,e.z);if(s.z>1||s.x<0||s.y<60||s.x>innerWidth||s.y>innerHeight)return;
  var col=e.osm?HOLO_N:teamHolo(e);
  var title=(selection.length>1?selection.length+' × ':'')+(e.def.name||'');
  var sub=Math.ceil(e.hp)+' / '+Math.round(e.maxhp)+' HP'+(e.hero?'  ·  úroveň '+HERO[e.team].lvl:'')+(e.vet?'  ·  veterán '+e.vet:'')+(e.carry?'  ·  '+Math.round(e.carry)+' cukru':'');
  leaderLabel(s.x,s.y,title,sub,col);
}
// ---------- 3D holo materiál (náhled stavby, značky) ----------
var HOLOMAT=new THREE.ShaderMaterial({transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,side:THREE.DoubleSide,forceSinglePass:true,
  uniforms:{uCol:{value:new THREE.Color(0x3de6d3)},uT:{value:0}},
  vertexShader:'varying vec3 vN;varying vec3 vV;varying float vY;void main(){vec4 w=modelMatrix*vec4(position,1.0);vY=w.y;vN=normalize(mat3(modelMatrix)*normal);vV=normalize(cameraPosition-w.xyz);gl_Position=projectionMatrix*viewMatrix*w;}',
  fragmentShader:'uniform vec3 uCol;uniform float uT;varying vec3 vN;varying vec3 vV;varying float vY;void main(){float f=pow(1.0-abs(dot(normalize(vN),vV)),1.6);float sl=0.55+0.45*step(0.5,fract(vY*1.6-uT*1.8));gl_FragColor=vec4(uCol*(0.06+f*0.75)*sl,0.8);\n#include <colorspace_fragment>\n}'});
HOLOMAT.color=HOLOMAT.uniforms.uCol.value;
function holoGhost(type){
  var g=buildModel(type,0,true);
  g.traverse(function(o){if(o.isMesh){o.material=HOLOMAT;o.castShadow=false;o.receiveShadow=false;o.renderOrder=7;}});
  var r=DEF[type].r,ring=new THREE.Mesh(new THREE.RingGeometry(r,r+.7,64),HOLOMAT);ring.rotation.x=-Math.PI/2;ring.position.y=.4;g.add(ring);
  var ring2=new THREE.Mesh(new THREE.RingGeometry(r+2,r+2.3,64,1,0,Math.PI*1.6),HOLOMAT);ring2.rotation.x=-Math.PI/2;ring2.position.y=.4;g.add(ring2);g.userData.spinR=ring2;
  g.material=HOLOMAT;return g;
}
var MKG=null;
function marker(x,z,col){
  if(col===0x7dff8a)col=0x3de6d3;
  if(!MKG){MKG={arc:new THREE.RingGeometry(.78,1,10,1,.2,Math.PI/2-.4),dot:new THREE.CircleGeometry(.16,12),beam:new THREE.CylinderGeometry(.05,.18,1,8,1,true).translate(0,.5,0)};for(var k in MKG)MKG[k].userData.shared=true;}
  var mat=fxMat('mk',function(){return new THREE.MeshBasicMaterial({color:col,transparent:true,depthTest:false,side:THREE.DoubleSide,forceSinglePass:true,blending:THREE.AdditiveBlending});});mat.color.setHex(col);mat.opacity=1;
  var g=new THREE.Group(),flat=new THREE.Group();flat.rotation.x=-Math.PI/2;g.add(flat);
  for(var i=0;i<4;i++){var a=new THREE.Mesh(MKG.arc,mat);a.rotation.z=i*Math.PI/2;a.renderOrder=6;flat.add(a);}
  var d=new THREE.Mesh(MKG.dot,mat);d.renderOrder=6;flat.add(d);
  var bm=new THREE.Mesh(MKG.beam,mat);bm.renderOrder=6;g.add(bm);
  g.position.set(x,H(x,z)+.5,z);g.material=mat;var s0=Math.max(4,cam.dist*.02);
  addFx(g,.75,function(o,p){var e=1-Math.pow(1-Math.min(1,p*2.4),3);flat.scale.setScalar(s0*(2.2-1.2*e));flat.rotation.z=p*1.6;bm.scale.set(s0*.6,s0*4*(1-p),s0*.6);mat.opacity=1-p*p;});
}
// ---------- světla výstřelů a výbuchů ----------
var LITES=[];
(function(){if(LOWQ)return;for(var i=0;i<(Q==="high"?6:4);i++){var l=new THREE.PointLight(0xffb060,0,30,0);l.userData.t=0;l.userData.d=1;l.userData.i0=0;scene.add(l);LITES.push(l);}})();
function flashLight(x,y,z,col,inten,dist,dur){
  if(!LITES.length)return;inten*=LIGHT_K.pt;var best=LITES[0];
  for(var i=1;i<LITES.length;i++)if(LITES[i].intensity<best.intensity)best=LITES[i];
  if(best.intensity>inten)return;
  best.position.set(x,y,z);best.color.setHex(col);best.distance=dist;best.intensity=inten;best.userData.i0=inten;best.userData.t=0;best.userData.d=dur;
}
function litesUpdate(dt){for(var i=0;i<LITES.length;i++){var l=LITES[i];if(l.intensity<=0)continue;l.userData.t+=dt;var p=l.userData.t/l.userData.d;l.intensity=p>=1?0:l.userData.i0*(1-p)*(1-p);}}
var SWG=null;
function shockwave(x,z,s){
  if(FB){fbAdd(x,H(x,z)+.6,z,s*5.5,0,.55+Math.min(.4,s*.03),2);return;}   // mid a high: kroužek v instancovaném billboardu efektů (10-render)
  if(!SWG){SWG=new THREE.RingGeometry(.82,1,48);SWG.rotateX(-Math.PI/2);SWG.userData.shared=true;}
  var m=new THREE.Mesh(SWG,fxMat('sw',function(){return new THREE.MeshBasicMaterial({color:0xffd9a0,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending});}));m.material.opacity=.75;
  m.position.set(x,H(x,z)+.7,z);m.renderOrder=4;var R=s*5.5;
  addFx(m,.5,function(o,p){var e=1-Math.pow(1-p,2.5);o.scale.setScalar(1+R*e);o.material.opacity=.75*(1-p);});
}
// ---------- stopy pásů ----------
var TRK={n:LOWQ?1500:5000,i:0,mesh:null,pos:null,rot:null,birth:null,TU:{value:0}};
(function(){
  var base=new THREE.PlaneGeometry(1,1);base.rotateX(-Math.PI/2);
  var g=new THREE.InstancedBufferGeometry();g.index=base.index;g.setAttribute('position',base.attributes.position);g.setAttribute('uv',base.attributes.uv);
  TRK.pos=new THREE.InstancedBufferAttribute(new Float32Array(TRK.n*4),4);TRK.rot=new THREE.InstancedBufferAttribute(new Float32Array(TRK.n*2),2);
  TRK.birth=new THREE.InstancedBufferAttribute(new Float32Array(TRK.n).fill(-1e6),1);
  [TRK.pos,TRK.rot,TRK.birth].forEach(function(a){a.setUsage(THREE.DynamicDrawUsage);});
  g.setAttribute('iPos',TRK.pos);g.setAttribute('iRot',TRK.rot);g.setAttribute('iBirth',TRK.birth);g.instanceCount=TRK.n;
  var m=new THREE.ShaderMaterial({transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2,
    uniforms:{uTime:TRK.TU,fogTex:{value:null},fogHalf:{value:0}},
    vertexShader:'attribute vec4 iPos;attribute vec2 iRot;attribute float iBirth;uniform float uTime;varying vec2 vUv;varying float vA;varying vec2 vW;void main(){vUv=uv;vec3 p=position;p.x*=iPos.w;p.z*=1.7;float c=iRot.x,s=iRot.y;vec3 r=vec3(p.x*c+p.z*s,p.y,-p.x*s+p.z*c)+iPos.xyz;vW=r.xz;float age=uTime-iBirth;vA=age<0.0?0.0:clamp(1.0-age/80.0,0.0,1.0);gl_Position=projectionMatrix*viewMatrix*vec4(r,1.0);}',
    fragmentShader:'uniform sampler2D fogTex;uniform float fogHalf;varying vec2 vUv;varying float vA;varying vec2 vW;void main(){if(vA<=0.0)discard;float tr=0.55+0.45*step(0.45,fract(vUv.y*3.0));float edge=smoothstep(0.0,0.2,vUv.x)*smoothstep(1.0,0.8,vUv.x);float fv=texture2D(fogTex,clamp((vW+fogHalf)/(2.0*fogHalf),0.0,1.0)).r;gl_FragColor=vec4(pow(vec3(0.17,0.11,0.06),vec3(2.2))*(0.4+0.6*fv),0.40*sqrt(vA)*tr*edge);\n#include <colorspace_fragment>\n}'});
  TRK.mesh=new THREE.Mesh(g,m);TRK.mesh.frustumCulled=false;TRK.mesh.renderOrder=1;scene.add(TRK.mesh);
})();
function trackMark(u){
  var c=Math.cos(u.face),s=Math.sin(u.face),off=u.r*.52,w=u.type==='harv'?1.1:.8;
  for(var k=-1;k<=1;k+=2){
    var x=u.x+c*off*k,z=u.z-s*off*k,i=TRK.i%TRK.n;TRK.i++;
    TRK.pos.setXYZW(i,x,H(x,z)+.14,z,w);TRK.rot.setXY(i,c,s);TRK.birth.setX(i,time);
  }
  TRK.pos.needsUpdate=TRK.rot.needsUpdate=TRK.birth.needsUpdate=true;
}
function trackReset(){TRK.birth.array.fill(-1e6);TRK.birth.needsUpdate=true;TRK.i=0;}
// ---------- noční okna a pouliční lampy ----------
var LITTEX=(function(){
  var c=document.createElement('canvas');c.width=c.height=512;var g=c.getContext('2d');g.fillStyle='#000';g.fillRect(0,0,512,512);
  var cols=['#ffc46a','#ffd38f','#ffb45a','#ffe2ae','#a9d6ff'];
  for(var i=0;i<8;i++)for(var j=0;j<8;j++){if(Math.random()>.34)continue;var x=i*64,y=j*64,cc=cols[Math.random()<.08?4:(Math.random()*4)|0];
    g.fillStyle=cc;g.globalAlpha=.65+Math.random()*.35;g.fillRect(x+19,y+23,26,22);g.globalAlpha=1;}
  var t=sTex(new THREE.CanvasTexture(c));t.wrapS=t.wrapT=THREE.RepeatWrapping;t.flipY=false;return t; // r187: bez flipY sedí svítící okna na okna ve fasádní textuře
})();
function nightWindows(mat){
  var prev=mat.onBeforeCompile;
  mat.onBeforeCompile=function(sh){prev(sh);sh.uniforms.litTex={value:LITTEX};sh.uniforms.uNight=NIGHTU;
    sh.fragmentShader=chunkIns('uniform sampler2D litTex;uniform float uNight;\n'+sh.fragmentShader,'emissivemap_fragment','totalEmissiveRadiance+=texture2D(litTex,vMapUv*0.125).rgb*uNight*1.5;');};
  mat.customProgramCacheKey=function(){return 'nightwin';};
  return mat;
}
// podíl rozsvícených oken podle denní doby (jen vizuál, TOD z envFrame): večer po západu nejvíc, kolem půlnoci ubývá, k ránu trochu přibývá; rozsvěcuje se postupně se soumrakem (NIGHTU).
// Volá se z material.onBeforeRender fasádních materiálů (bitva 40, Mapa Prahy 33): LITK je sdílený uniform uLitK.
function litKNow(){
  var n=NIGHTU.value;if(n<.01){LITK.value=0;return;}
  var s=((TOD-.75+1)%1)*24,k=s<3?.95:(s<8?.95-.55*(s-3)/5:.4+.2*Math.min(1,(s-8)/3.5));   // hodiny od západu slunce
  LITK.value=k*Math.min(1,n*1.3);
}
var LAMPS=null;
function lampsInit(){
  var P=[],cnt=0,MAX=LOWQ?700:1800;
  MAPD.r.forEach(function(r){
    if(r[1]===2||r[0]>3||cnt>=MAX)return;var p=pts(r[2],1),acc=Math.random()*40,side=1;
    for(var i=0;i<p.length-1&&cnt<MAX;i++){var a=p[i],b=p[i+1],L=Math.hypot(b[0]-a[0],b[1]-a[1]);if(L<.1)continue;var nx=-(b[1]-a[1])/L,nz=(b[0]-a[0])/L;
      for(;acc<L;acc+=44){var t=acc/L,o=RW[r[0]]/2+1.5,x=a[0]+(b[0]-a[0])*t+nx*o*side,z=a[1]+(b[1]-a[1])*t+nz*o*side;side=-side;if(Math.abs(x)>HALF-5||Math.abs(z)>HALF-5)continue;P.push(x,H(x,z),z);cnt++;}
      acc-=L;}
  });
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));
  var head=new THREE.Points(g,new THREE.ShaderMaterial({transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,uniforms:{uN:NIGHTU,uScale:PSCALE,fogTex:{value:fogTex},fogHalf:{value:HALF}},
    vertexShader:'uniform float uScale;varying vec2 vW;void main(){vec3 p=position+vec3(0.0,7.0,0.0);vW=p.xz;vec4 mv=modelViewMatrix*vec4(p,1.0);gl_Position=projectionMatrix*mv;gl_PointSize=clamp(2.6*uScale/max(-mv.z,1.0),1.5,26.0);}',
    fragmentShader:'uniform float uN;uniform sampler2D fogTex;uniform float fogHalf;varying vec2 vW;void main(){vec2 q=gl_PointCoord*2.0-1.0;float r=dot(q,q);if(r>1.0)discard;float fv=texture2D(fogTex,clamp((vW+fogHalf)/(2.0*fogHalf),0.0,1.0)).r;vec3 lc=pow(vec3(1.0,0.72,0.38),vec3(2.2));gl_FragColor=vec4(lc*2.2,uN*(1.0-r)*(0.25+0.75*fv));\n#include <colorspace_fragment>\n}'}));
  head.frustumCulled=false;head.renderOrder=5;scene.add(head);
  var pc=document.createElement('canvas');pc.width=pc.height=64;var pg=pc.getContext('2d'),gr=pg.createRadialGradient(32,32,0,32,32,32);gr.addColorStop(0,'rgba(255,190,110,.9)');gr.addColorStop(.5,'rgba(255,160,80,.3)');gr.addColorStop(1,'rgba(255,150,70,0)');pg.fillStyle=gr;pg.fillRect(0,0,64,64);
  var pool=new THREE.PlaneGeometry(1,1);pool.rotateX(-Math.PI/2);
  var pm=fogPatch(new THREE.MeshBasicMaterial({map:sTex(new THREE.CanvasTexture(pc)),transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,opacity:0,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2}));
  var n=P.length/3,im=new THREE.InstancedMesh(pool,pm,n),m4=new THREE.Matrix4(),q=new THREE.Quaternion(),v=new THREE.Vector3(),s=new THREE.Vector3(18,1,18);
  for(var i=0;i<n;i++){v.set(P[i*3],P[i*3+1]+.35,P[i*3+2]);m4.compose(v,q,s);im.setMatrixAt(i,m4);}
  im.frustumCulled=false;im.renderOrder=2;scene.add(im);
  LAMPS={head:head,pool:im};
}
// ---------- červ: vlnění písku ----------
var WBUL=null;
function wormFx(dt){
  if(!WBUL){WBUL=new THREE.Mesh(new THREE.SphereGeometry(1,24,12,0,Math.PI*2,0,Math.PI/2),fogPatch(new THREE.MeshLambertMaterial({color:0xcfa96f})));WBUL.visible=false;WBUL.receiveShadow=true;WBUL.castShadow=true;scene.add(WBUL);}
  var vis=visNow(worm.tx,worm.tz);
  if(worm.warn>0){
    var p=1-worm.warn/8,R=7*(.5+p);
    WBUL.visible=true;WBUL.position.set(worm.tx,H(worm.tx,worm.tz)-.6,worm.tz);WBUL.scale.set(R,(.8+p*3.6)*(1+.15*Math.sin(anim*11)),R);
    if(vis){var n=Math.floor(dt*(20+60*p)+Math.random());for(var i=0;i<n;i++){var a=Math.random()*6.28,rr=R*(.8+Math.random()*1.8)+ (1-p)*30;var x=worm.tx+Math.cos(a)*rr,z=worm.tz+Math.sin(a)*rr;SMK.add(x,H(x,z)+.4,z,-Math.cos(a)*4,1+Math.random()*2,-Math.sin(a)*4,1.4,2,6,.35,.84,.70,.50,.76,.62,.45,0,1.2);}}
  }else WBUL.visible=false;
  if(worm.on&&visNow(worm.hx,worm.hz)){
    var m=Math.floor(dt*45+Math.random());
    for(var j=0;j<m;j++){var sg=worm.segs[(Math.random()*worm.segs.length)|0],a2=Math.random()*6.28;SMK.add(sg.x+Math.cos(a2)*6,H(sg.x,sg.z)+.5,sg.z+Math.sin(a2)*6,Math.cos(a2)*3,1.5+Math.random()*3,Math.sin(a2)*3,1.8,3,9,.4,.84,.70,.50,.74,.6,.44,0,1);}
  }
}
// ---------- minimapa: sépiové mlhy ----------
var FOGMINI=null;
function miniFog(){
  if(!FOGMINI){FOGMINI=document.createElement('canvas');FOGMINI.width=FOGMINI.height=NF;}
  var g=FOGMINI.getContext('2d');g.globalCompositeOperation='copy';g.drawImage(fogCanvas,0,0);g.globalCompositeOperation='source-in';g.fillStyle='#4a2c14';g.fillRect(0,0,NF,NF);g.globalCompositeOperation='source-over';
  return FOGMINI;
}
// ---------- snímek: post-processing parametry, noc, menu průlet ----------
var _sp=new THREE.Vector3();
function visFrame(rdt){
  HOLOMAT.uniforms.uT.value=anim;TRK.TU.value=time;
  if(placing&&placing.ghost.userData.spinR)placing.ghost.userData.spinR.rotation.z+=rdt*.8;
  if(LAMPS)LAMPS.pool.material.opacity=NIGHTU.value*.55;
  FOGOFF.value=state==='menu'?1:0;
  if(state==='menu'){cam.yaw+=rdt*.035;cam.dist=TOUCH?560:480;var t=anim*.018;cam.x=cl(Math.sin(t)*HALF*.45,-HALF,HALF);cam.z=cl(Math.cos(t*.73)*HALF*.45,-HALF,HALF);}
  if(gradePass){
    var u=gradePass.uniforms,gd=1-NIGHTU.value;
    for(var gi=0;gi<GRK.length;gi++){var gk=GRK[gi],gu=u[GRU[gi]];if(gu)gu.value=GRN[gk]+(GRD[gk]-GRN[gk])*gd;}
    u.uHaze.value=HZ.haze;u.uTilt.value=state==='play'?(1-sstep(110,330,cam.dist))*.9:0;
    _sp.copy(camera.position).addScaledVector(SUNDIR,6000).project(camera);
    var on=_sp.z<1;u.uSun.value.set(_sp.x*.5+.5,_sp.y*.5+.5);u.uRay.value=on?HZ.ray:0;
    u.uRes.value.set(renderer.domElement.width,renderer.domElement.height);
  }
}

// ================= VIZUÁL v5: C&C3 look (krystaly, vraky, kouř, rim) + Modřany landmarky =================
// ---------- rim světlo na jednotkách ----------
(function(){
  UMAT.onBeforeCompile=function(sh){umatPatch(sh);};   // teplý rim + týmový lem + záře pěchoty (js/50, A4)
  UMAT.roughness=.5;UMAT.metalness=.26;UMAT.needsUpdate=true;
})();
// ---------- cukr jako zářící krystaly ----------
var CRYM=new THREE.MeshStandardMaterial({color:0xcfefff,emissive:0x4fd8ff,emissiveIntensity:1.1,roughness:.25,metalness:.2,flatShading:true});
var CRYM2=new THREE.MeshStandardMaterial({color:0xfff6e0,emissive:0xffd89a,emissiveIntensity:.8,roughness:.3,metalness:.2,flatShading:true});
var GLOWTEX=(function(){var c=document.createElement('canvas');c.width=c.height=128;var g=c.getContext('2d'),gr=g.createRadialGradient(64,64,0,64,64,64);gr.addColorStop(0,'rgba(120,225,255,.85)');gr.addColorStop(.35,'rgba(70,190,255,.30)');gr.addColorStop(1,'rgba(40,150,255,0)');g.fillStyle=gr;g.fillRect(0,0,128,128);return sTex(new THREE.CanvasTexture(c));})();
var GLOWM=new THREE.MeshBasicMaterial({map:GLOWTEX,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,opacity:.9,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2});
var CRYG=new THREE.CylinderGeometry(0,1,1,5);CRYG.translate(0,.5,0);
var CRYG2=new THREE.CylinderGeometry(.55,1,1,5);CRYG2.translate(0,.5,0);
function disposeField(f){scene.remove(f.mesh);f.mesh.traverse(function(o){if(o.geometry&&o.geometry!==CRYG&&o.geometry!==CRYG2)o.geometry.dispose();});}   // vlastní geometrie pole (disk, sloučené krystaly) uvolnit, materiály jsou sdílené
var CRYT=new THREE.Object3D(),CRYV=new THREE.Vector3(),CRYN=new THREE.Matrix3();   // pomocné objekty pro slévání krystalů v makeField
function makeField(x,z,amt){
  var g=new THREE.Group(),i,gy=H(x,z);
  var disc=new THREE.Mesh(new THREE.CircleGeometry(30,32),GLOWM);disc.rotation.x=-Math.PI/2;disc.position.y=.7;g.add(disc);
  // 46 krystalů se slévá do dvou sítí (podle materiálu): místo 46 draw callů (a 46 ve stínové mapě) jsou 2; pořadí Math.random zůstává jako dřív
  var cm=[{p:[],n:[],ix:[],v:0},{p:[],n:[],ix:[],v:0}];
  for(i=0;i<46;i++){
    var a=Math.random()*6.28,rr=Math.pow(Math.random(),.7)*21,px=x+Math.cos(a)*rr,pz=z+Math.sin(a)*rr;
    var big=rr<9&&Math.random()<.5,hh=(big?4+Math.random()*7:1.1+Math.random()*3.2),w=hh*(.16+Math.random()*.12);
    var sg=Math.random()<.55?CRYG:CRYG2,o=CRYT;
    o.scale.set(w,hh,w);o.position.set(Math.cos(a)*rr,H(px,pz)-gy-.3,Math.sin(a)*rr);o.rotation.set((Math.random()-.5)*.55,Math.random()*3,(Math.random()-.5)*.55);o.updateMatrix();
    var q=cm[i%5===0?1:0],sp=sg.attributes.position,sn=sg.attributes.normal,sx=sg.index,k;
    CRYN.getNormalMatrix(o.matrix);
    for(k=0;k<sp.count;k++){CRYV.set(sp.getX(k),sp.getY(k),sp.getZ(k)).applyMatrix4(o.matrix);q.p.push(CRYV.x,CRYV.y,CRYV.z);CRYV.set(sn.getX(k),sn.getY(k),sn.getZ(k)).applyMatrix3(CRYN).normalize();q.n.push(CRYV.x,CRYV.y,CRYV.z);}
    for(k=0;k<sx.count;k++)q.ix.push(sx.getX(k)+q.v);
    q.v+=sp.count;
  }
  cm.forEach(function(q,qi){var cg=new THREE.BufferGeometry();cg.setAttribute('position',new THREE.Float32BufferAttribute(q.p,3));cg.setAttribute('normal',new THREE.Float32BufferAttribute(q.n,3));cg.setIndex(q.ix);cg.computeBoundingSphere();var m=new THREE.Mesh(cg,qi?CRYM2:CRYM);m.castShadow=true;g.add(m);});
  g.position.set(x,gy,z);scene.add(g);
  fields.push({x:x,z:z,r:22,amt:amt,max:amt,mesh:g,last:-1,sp:0});
}
// ---------- vraky a kouřící poškozené jednotky ----------
var WRECKM=new THREE.MeshLambertMaterial({color:0x1d1b19}),WRECKS=[];
function makeWreck(e){
  if(!e.def.veh||e.def.air||e.type==='hq')return;
  var g=buildModel(e.type,e.team);g.traverse(function(o){if(o.isMesh)o.material=WRECKM;});   // glTF: proxy jako jednotka, ale vlastní instance s WRECKM (klíč 'W…', uiFrame); procedurální: skutečné meshe
  if(g.userData.ui)g.userData.ui.forEach(function(it){it.k='W'+it.k;});
  g.position.set(e.x,H(e.x,e.z)-.2,e.z);g.rotation.set((Math.random()-.5)*.18,e.mesh.rotation.y,(Math.random()-.5)*.2);g.scale.setScalar(e.type==='htank'?1.22:1);
  if(g.userData.head)g.userData.head.rotation.y+=(Math.random()-.5)*1.6;
  scene.add(g);if(WRECKS.length>26){var o=WRECKS.shift();scene.remove(o.m);}
  WRECKS.push({m:g,x:e.x,z:e.z,t:0,life:50+Math.random()*30,e:e});
}
function wrecksClear(){WRECKS.forEach(function(w){scene.remove(w.m);});WRECKS=[];}
function wrecksUpdate(dt){
  for(var i=WRECKS.length-1;i>=0;i--){
    var w=WRECKS[i];w.t+=dt;if(w.t>w.life){scene.remove(w.m);WRECKS.splice(i,1);continue;}
    w.k=(w.k||0)-dt;
    if(w.k<=0&&visNow(w.x,w.z)){
      w.k=(LOWQ?.3:.16)+Math.random()*.1;var f=1-w.t/w.life,gy=H(w.x,w.z)+1.6,nSm=LOWQ?1:2;
      for(var q=0;q<nSm;q++)SMK.add(w.x+rnd(1.8),gy,w.z+rnd(1.8),rnd(1.6)+.5,6+Math.random()*4,rnd(1.6),4.5+Math.random()*1.8,2.2,8+Math.random()*3.5,.38*f+.16,.075,.07,.065,.27,.26,.25,-.9,.45);   // vysoký tmavý sloup, v dolní části oranžově prosvícený
      if(w.t<38&&Math.random()<.85*(1-w.t/38)+.1)FIR.add(w.x+rnd(2),gy-.8,w.z+rnd(2),rnd(.5),2.5+Math.random()*3.5,rnd(.5),.6+Math.random()*.3,2.6,.5,.85,2.8,1.4,.4,.6,.09,.02,-4,1);
      if(!LOWQ&&Math.random()<.6*f+.1)FIR.add(w.x+rnd(2.4),gy-.5,w.z+rnd(2.4),rnd(3),2.5+Math.random()*4,rnd(3),1.1+Math.random()*.8,.22,.07,1,3.2,1.2,.25,.6,.08,.01,2,.5);   // žhnoucí uhlíky
    }
  }
}
function damageSmoke(rdt){
  var vc=0;
  for(var i=0;i<ents.length;i++){
    var e=ents[i];if(e.dead||e.hp>=e.maxhp*.45||e.prog<1&&e.b||!shownP(e))continue;
    e.sm=(e.sm||0)-rdt;if(e.sm>0)continue;
    var sev=1-e.hp/(e.maxhp*.45);e.sm=.2+(1-sev)*.3+Math.random()*.1;
    var gy=eH(e)+(e.b?e.r*.5+3:2);
    SMK.add(e.x+rnd(e.r),gy,e.z+rnd(e.r),rnd(1),3+Math.random()*2,rnd(1),2.4,e.b?2:1,e.b?8:4,.3+.2*sev,.12,.11,.10,.32,.30,.28,-.5,.6);
    if(sev>.45)FIR.add(e.x+rnd(e.r*.8),gy-1,e.z+rnd(e.r*.8),rnd(.4),2+Math.random()*3,rnd(.4),.55,e.b?2.2:1.1,.4,.85,2.4,1.3,.45,.5,.08,.02,-4,1);
    if(++vc>40)break;
  }
}
// ---------- Modřany: pomocný stavitel ----------
function LB(){this.l=[];}
LB.prototype.box=function(w,h,d,x,y,z,c,ry,rz){var g=new THREE.BoxGeometry(w,h,d);if(rz)g.rotateZ(rz);if(ry)g.rotateY(ry);g.translate(x,y,z);this.l.push({g:g,c:c});return this;};
LB.prototype.cyl=function(rt,rb,h,x,y,z,c,seg){var g=new THREE.CylinderGeometry(rt,rb,h,seg||10);g.translate(x,y+h/2,z);this.l.push({g:g,c:c});return this;};
LB.prototype.cone=function(r,h,x,y,z,c,seg){var g=new THREE.ConeGeometry(r,h,seg||4);g.translate(x,y+h/2,z);if((seg||4)===4)g.rotateY(Math.PI/4);this.l.push({g:g,c:c});return this;};
LB.prototype.sph=function(r,x,y,z,c){var g=new THREE.SphereGeometry(r,10,8);g.translate(x,y,z);this.l.push({g:g,c:c});return this;};
LB.prototype.mesh=function(wx){var m=new THREE.Mesh(mergeGeos(this.l,wx),fogPatch(new THREE.MeshLambertMaterial({vertexColors:true})));m.castShadow=true;m.receiveShadow=true;return m;};
function freeSpot(x,z,r,maxR){
  for(var rr=0;rr<=maxR;rr+=6)for(var k=0;k<(rr?10:1);k++){var a=k*.628+rr*.3,px=x+Math.cos(a)*rr,pz=z+Math.sin(a)*rr;
    var ok=true;for(var q=0;q<8&&ok;q++){var c=navCell(px+Math.cos(q*.785)*r,pz+Math.sin(q*.785)*r);if(c<0||(NAVF[c]&(1|2|4)))ok=false;}
    if(ok)return [px,pz];}
  return null;
}
function nearestBld(x,z,maxD,minA){
  var best=null,bd=1e9;
  for(var i=0;i<BINFO.length;i++){var b=BINFO[i];if(b.area<minA)continue;var d=Math.hypot(b.x-x,b.z-z);if(d<maxD&&d<bd){bd=d;best=b;}}
  return best;
}
var LMK=[],LMBLINK=[],LMSIGN=[];
function onRoof(b,fn){ // přídavek na střeše budovy – zmizí s budovou
  var lb=new LB();fn(lb,b);var m=lb.mesh();m.position.set(b.x,b.top,b.z);scene.add(m);LMK.push({m:m,b:b,y:b.top});return m;
}
function signTex(txt,col,bg){
  var c=document.createElement('canvas');c.width=512;c.height=128;var g=c.getContext('2d');g.fillStyle=bg;g.fillRect(0,0,512,128);g.strokeStyle=col;g.lineWidth=6;g.strokeRect(6,6,500,116);
  g.fillStyle=col;g.font='800 64px "Archivo",system-ui,sans-serif';g.textAlign='center';g.textBaseline='middle';g.fillText(txt,256,68);return sTex(new THREE.CanvasTexture(c));
}
var GLOWMATS=[];
function emissiveMat(col){var m=new THREE.MeshBasicMaterial({color:col,transparent:true,opacity:.3});GLOWMATS.push(m);return m;}
function landmarksInit(){
  var i,b,sp;
  // --- Modřanský cukrovar: komín + sila + nádrže ---
  b=nearestBld(legLX(-1302,-1259),legLZ(-1302,-1259),160,300);
  if(b){var cx=b.x,cz=b.z;
  sp=freeSpot(cx+36,cz-20,10,60)||[cx+40,cz];
  var lb=new LB(),gy=H(sp[0],sp[1]);
  for(i=0;i<12;i++)lb.cyl(2.6-i*.1,2.8-i*.1,5.6,0,-2+i*5.2,0,i%2?0xe8e2d4:0xb5472f,12);
  lb.cyl(3.3,2.6,1.4,0,-2+12*5.2,0,0x3d3a36,12);
  var cm=lb.mesh();cm.position.set(sp[0],gy,sp[1]);scene.add(cm);
  var lamp=new THREE.Mesh(new THREE.SphereGeometry(.9,8,6),emissiveMat(0xff3a2a));lamp.position.set(sp[0],gy+61.5,sp[1]);scene.add(lamp);LMBLINK.push(lamp);
  window.__chim={x:sp[0],y:gy+62,z:sp[1]};
  var s2=freeSpot(cx-40,cz+30,14,70);
  if(s2){var l2=new LB(),g2=H(s2[0],s2[1]);for(i=0;i<3;i++){l2.cyl(7,7,26,i*15-15,-2,0,0xd8d4c8,16);l2.cyl(7.3,7.3,1,i*15-15,24,0,0x8a8680,16);l2.cone(7.2,4,i*15-15,25,0,0xa5a29a,16);}
    l2.box(50,1.2,2.2,0,24,0,0x6e6a63);l2.cyl(1.2,1.2,12,-30,-2,6,0x9a948a,8);
    var sm=l2.mesh();sm.position.set(s2[0],g2,s2[1]);sm.rotation.y=.4;scene.add(sm);}
  var s3=freeSpot(cx+10,cz+55,12,60);
  if(s3){var l3=new LB(),g3=H(s3[0],s3[1]);for(i=0;i<4;i++)l3.cyl(6,6,9,(i%2)*14-7,-1,Math.floor(i/2)*14-7,i%2?0xcdd3d6:0xb9c1c5,14).cone(6.1,2.2,(i%2)*14-7,8,Math.floor(i/2)*14-7,0x8e979c,14);
    var tm=l3.mesh();tm.position.set(s3[0],g3,s3[1]);scene.add(tm);}
  }
  // --- kostel Nanebevzetí P. Marie: věž s věží ---
  b=nearestBld(legLX(-1126,-1841),legLZ(-1126,-1841),80,60);
  if(b)onRoof(b,function(l,bb){var r=Math.min(5,bb.r*.4);l.box(r*1.5,12,r*1.5,0,6,0,0xe9e0cc).box(r*1.6,.5,r*1.6,0,12,0,0x8a8070);l.cone(r*1.2,22,0,12,0,0x4b6b63,8);l.cyl(.12,.12,3.4,0,34,0,0xe0b84a,4);l.box(1.4,.18,.18,0,35.4,0,0xe0b84a);
    [[-1,-1],[1,-1],[-1,1],[1,1]].forEach(function(q){l.cyl(.7,.7,6,q[0]*r*.9,0,q[1]*r*.9,0xe9e0cc,6).cone(.95,3.6,q[0]*r*.9,6,q[1]*r*.9,0x4b6b63,6);});});
  // --- zvonice ---
  sp=freeSpot(legLX(-1084,-1808),legLZ(-1084,-1808),6,40);
  if(sp){var lz=new LB();lz.box(5.6,17,5.6,0,6.5,0,0xd9cfb8).box(6.4,.6,6.4,0,15,0,0x8a8070).box(4,3.4,4,0,17.5,0,0xcdc2a8).cone(3.6,8,0,19.2,0,0x6b3e2a,4).sph(.9,0,16.8,0,0xb08a2e);
    [[1,0],[-1,0],[0,1],[0,-1]].forEach(function(q){lz.box(q[0]?.2:1.6,2.6,q[1]?.2:1.6,q[0]*2.85,16.8,q[1]*2.85,0x2a2420);});
    var zm=lz.mesh();zm.position.set(sp[0],H(sp[0],sp[1])-1,sp[1]);scene.add(zm);}
  // --- radnice: hodinová věž ---
  b=nearestBld(legLX(-597,-1671),legLZ(-597,-1671),90,80);
  if(b){onRoof(b,function(l,bb){l.box(5.6,10,5.6,0,5,0,0xe4d8bc).box(6.4,.6,6.4,0,10.2,0,0x8a8070);l.cone(4,9,0,10.5,0,0x4f8a76,4);l.cyl(.1,.1,2.6,0,19.3,0,0xe0b84a,4);
      [[1,0],[-1,0],[0,1],[0,-1]].forEach(function(q){l.cyl(1.6,1.6,.22,q[0]*2.85,8.2,q[1]*2.85,0xf7f3e6,16);var g=l.l[l.l.length-1].g;g.rotateZ(Math.PI/2);if(q[1])g.rotateY(Math.PI/2);});});}
  // --- SK Modřany: stožáry osvětlení ---
  var sc=[legLX(-1105,-1127),legLZ(-1105,-1127)],pitch=null,pa=1e9;
  MAPD.a.forEach(function(a){if(a[0]!=='pitch')return;var rs=ringsOf(a),bb=bboxR(rs),mx=(bb[0]+bb[2])/2,mz=(bb[1]+bb[3])/2,d=Math.hypot(mx-sc[0],mz-sc[1]);if(d<pa){pa=d;pitch={x:mx,z:mz,w:bb[2]-bb[0],h:bb[3]-bb[1]};}});
  if(pitch&&pa<200){var ls=new LB(),hw=Math.min(40,pitch.w/2+8),hh=Math.min(30,pitch.h/2+8),gp=H(pitch.x,pitch.z);
    [[-1,-1],[1,-1],[-1,1],[1,1]].forEach(function(q){var x=q[0]*hw,z=q[1]*hh;ls.cyl(.5,.8,27,x,H(pitch.x+x,pitch.z+z)-gp-1,z,0x7f8286,6).box(5.4,3,.8,x,H(pitch.x+x,pitch.z+z)-gp+27,z,0x3a3d40);});
    ls.box(pitch.w*.8,5,5,0,2.5,-hh-9,0xcfc9bb).box(pitch.w*.8,.5,6.4,0,5.2,-hh-9,0x8a3a2a);
    var lm=ls.mesh();lm.position.set(pitch.x,gp,pitch.z);scene.add(lm);
    var lg=new THREE.Group();[[-1,-1],[1,-1],[-1,1],[1,1]].forEach(function(q){var x=q[0]*hw,z=q[1]*hh,m=new THREE.Mesh(new THREE.BoxGeometry(4.6,2.4,.3),emissiveMat(0xfff0c0));m.position.set(x,H(pitch.x+x,pitch.z+z)-gp+27,z+(q[1]>0?-.5:.5));lg.add(m);});lg.position.set(pitch.x,gp,pitch.z);scene.add(lg);}
  // --- OC Vltava: světelná cedule ---
  b=nearestBld(legLX(-1239,-1971),legLZ(-1239,-1971),90,300);
  if(b){var tx=signTex('OC VLTAVA','#fff6e0','#7a2d22'),sg=new THREE.Mesh(new THREE.PlaneGeometry(16,4),new THREE.MeshBasicMaterial({map:tx,side:THREE.DoubleSide,color:0xcccccc}));
    var pole=new LB();pole.box(.7,24,.7,-6,0,0,0x3a3a3a).box(.7,24,.7,6,0,0,0x3a3a3a);var pm=pole.mesh();pm.position.set(b.x,b.top-1,b.z);scene.add(pm);sg.position.set(b.x,b.top+21,b.z);scene.add(sg);LMSIGN.push(sg);LMK.push({m:pm,b:b,y:b.top});LMK.push({m:sg,b:b,y:b.top+21});}
  // --- Modřanské strojírny: dva komíny ---
  b=nearestBld(legLX(-539,-509),legLZ(-539,-509),140,300);
  if(b)onRoof(b,function(l,bb){for(var k=0;k<2;k++){for(var j=0;j<8;j++)l.cyl(2.1-j*.1,2.3-j*.1,4.6,k*13-6,j*4.4,(k?4:-4),j%2?0xece6d8:0xb5472f,10);}l.box(14,1.2,1.2,0,8,0,0x55524c);});
  // --- ČHMÚ: radarová kupole ---
  b=nearestBld(legLX(-1124,-104),legLZ(-1124,-104),90,60);
  if(b)onRoof(b,function(l,bb){l.cyl(.6,.9,14,0,0,0,0xe6e6e6,8).sph(3.2,0,15.5,0,0xf4f4f4);l.cyl(.15,.15,6,2,17,0,0xc03a30,4);});
  // --- zámek Komořany: nárožní věže ---
  b=nearestBld(legLX(-1318,-99),legLZ(-1318,-99),80,100);
  if(b){var bb2=bbox(b.p);onRoof(b,function(l){[[bb2[0],bb2[1]],[bb2[2],bb2[1]],[bb2[0],bb2[3]],[bb2[2],bb2[3]]].forEach(function(q){var x=q[0]-b.x,z=q[1]-b.z;l.cyl(2.4,2.6,8,x,-b.h,z,0xe2d6b8,10).cone(3.2,7,x,8-b.h,z,0x8a3a2a,10);});});}
  // --- pouliční prvky: zaparkovaná auta a zastávky ---
  parkedInit();PROPW=true;propsInit();
}
var PARK=null,_pnear=false;
function pnearCb(){_pnear=true;}
function parkedInit(){
  var spots=[],MAX=LOWQ?200:700;
  MAPD.r.forEach(function(r){if(r[1]===2||r[0]<2||r[0]>4||spots.length>=MAX*3)return;var p=pts(r[2],1),acc=Math.random()*30;
    for(var i=0;i<p.length-1;i++){var a=p[i],b=p[i+1],L=Math.hypot(b[0]-a[0],b[1]-a[1]);if(L<.1)continue;var nx=-(b[1]-a[1])/L,nz=(b[0]-a[0])/L,ang=Math.atan2(b[0]-a[0],b[1]-a[1]);
      for(;acc<L;acc+=14+Math.random()*34){if(Math.random()<.45)continue;var t=acc/L,o=RW[r[0]]/2+1.1,s=Math.random()<.5?1:-1,x=a[0]+(b[0]-a[0])*t+nx*o*s,z=a[1]+(b[1]-a[1])*t+nz*o*s;
        if(Math.abs(x)>HALF-10||Math.abs(z)>HALF-10)continue;var c=navCell(x,z);if(c<0||(NAVF[c]&(1|2)))continue;
        var sc=sectorAt(x,z);spots.push(x,z,ang,sc);}
      acc-=L;}
  });
  var n=Math.min(MAX,spots.length/4|0);if(!n)return;
  var geo=carGeo();
  PARK=new THREE.InstancedMesh(geo,fogPatch(new THREE.MeshLambertMaterial({vertexColors:true})),n);
  var cols=[0xc9c9c9,0x2d2f33,0x8c2b24,0x2c4a78,0xd6d0c0,0x4d5b45,0xb08a2e,0x7a7e82],m4=new THREE.Matrix4(),q=new THREE.Quaternion(),v=new THREE.Vector3(),s=new THREE.Vector3(1,1,1),ay=new THREE.Vector3(0,1,0),col=new THREE.Color();
  var pick=[];for(var i=0;i<spots.length/4;i++)pick.push(i);for(i=pick.length-1;i>0;i--){var j=(Math.random()*(i+1))|0,t=pick[i];pick[i]=pick[j];pick[j]=t;}
  // parkuje se jen u zástavby (budova do 60 m od okraje); volání Math.random zůstávají pro všech n míst, filtr se aplikuje až po nich
  var kept=0;
  for(i=0;i<n;i++){var k=pick[i]*4,yw=spots[k+2]+(Math.random()<.5?0:Math.PI)+(Math.random()-.5)*.08,hx=cols[(Math.random()*cols.length)|0];
    _pnear=false;bldNear(spots[k],spots[k+1],60,pnearCb);if(!_pnear)continue;
    q.setFromAxisAngle(ay,yw);v.set(spots[k],carBaseY(spots[k],spots[k+1],yw),spots[k+1]);m4.compose(v,q,s);PARK.setMatrixAt(kept,m4);col.setHex(hx);PARK.setColorAt(kept,col);kept++;}
  PARK.count=kept;
  PARK.castShadow=true;PARK.frustumCulled=false;scene.add(PARK);
}
// ---------- drobné prvky z glTF (Kenney Car Kit a City Kit, CC0): auta, lampy, ploty (fáze 4, úkol 4) ----------
// Auta (3 typy, ~280 tri) nahradí procedurální carGeo(): CARS dostane hatchback, PARK se rozdělí na dva InstancedMesh (sedan a SUV, podle hashe indexu).
// Lak je ve vertex colors bílý (obarví ho instanceColor), okna a kola tmavá. Lampy a ploty (jen mid/high) jsou instancované kolem kamery (přepočet při posunu o PROPHYS m),
// v noci svítí hlava lampy (vertex color > 1 = značka, emise podle NIGHTU, žádné nové světlo). Bez Math.random (hash pozice a indexu). Když se GLB nenačte, zůstává carGeo().
var PROPV=[{f:'car_sedan',kind:'car',len:4.3},{f:'car_hatch',kind:'car',len:3.9},{f:'car_suv',kind:'car',len:4.6},{f:'lamp',kind:'lamp',s:10},{f:'fence',kind:'fence',s:4.2},
  {f:'yard_container',kind:'yard',dir:'yard',s:1},{f:'yard_dumpster',kind:'yard',dir:'yard',s:1},{f:'yard_pallets',kind:'yard',dir:'yard',s:1},{f:'yard_barrels',kind:'yard',dir:'yard',s:1},{f:'yard_bench',kind:'yard',dir:'yard',s:1}];   // yard = kontejnery, popelnice, palety, sudy, lavičky u budov (assets/models/yard, tools/make_yard.py)
var PROPG={},PARK2=null,PROPW=false,PROPDONE=false,PROPDIRTY=true,PROPLM=null,PROPFM=null,PROPMAT=null,PROPLS=[],PROPFH=[],PROPLX=1e9,PROPLZ=1e9,PROPLN=0,PROPFN=0;
var PROPR=Q==='mid'?170:240,PROPLCAP=400,PROPFCAP=Q==='mid'?900:1400,PROPHYS=35,PROPFLEN=1.995;
var _prm=new THREE.Matrix4(),_prq=new THREE.Quaternion(),_prp=new THREE.Vector3(),_prs=new THREE.Vector3(1,1,1);
window.__propsGlb={};PROPV.forEach(function(v){window.__propsGlb[v.f]=(LOWQ&&v.kind!=='car')?'skip':'loading';});
function propPrep(gltf,cfg){
  var root=gltf.scene,P=[],C=[],v=new THREE.Vector3(),mn=[1e9,1e9,1e9],mx=[-1e9,-1e9,-1e9];
  root.updateMatrixWorld(true);
  root.traverse(function(o){
    if(!o.isMesh||!o.geometry.attributes.position)return;
    var g=o.geometry,pos=g.attributes.position,col=g.attributes.color,ix=g.index,n=ix?ix.count:pos.count;
    if(!col)throw new Error('chybí COLOR_0');
    for(var k=0;k<n;k++){var i=ix?ix.getX(k):k;v.fromBufferAttribute(pos,i).applyMatrix4(o.matrixWorld);P.push(v.x,v.y,v.z);C.push(col.getX(i),col.getY(i),col.getZ(i));
      mn[0]=Math.min(mn[0],v.x);mn[1]=Math.min(mn[1],v.y);mn[2]=Math.min(mn[2],v.z);mx[0]=Math.max(mx[0],v.x);mx[1]=Math.max(mx[1],v.y);mx[2]=Math.max(mx[2],v.z);}
  });
  if(!P.length||mx[2]-mn[2]<1e-4)throw new Error('prázdný model');
  var s=cfg.len?cfg.len/(mx[2]-mn[2]):cfg.s,car=cfg.kind==='car',cx=(mn[0]+mx[0])/2,cz=(mn[2]+mx[2])/2,dy=car?-.05:0;
  for(var q=0;q<P.length;q+=3){P[q]=(P[q]-cx)*s;P[q+1]=(P[q+1]-mn[1])*s+dy;P[q+2]=cfg.kind==='lamp'?P[q+2]*s:(P[q+2]-cz)*s;}
  if(cfg.kind==='fence')for(var fc=0;fc<C.length;fc+=3){var fl=.35+.5*(.3*C[fc]+.55*C[fc+1]+.15*C[fc+2]);C[fc]=fl*.82;C[fc+1]=fl*.74;C[fc+2]=fl*.62;}   // Kenney plot je sytě oranžový: tlumené šedohnědé dřevo
  var g2=new THREE.BufferGeometry();g2.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g2.setAttribute('color',new THREE.Float32BufferAttribute(C,3));
  g2.computeVertexNormals();fixNormals(g2);g2.computeBoundingSphere();   // neindexovaná geometrie: ploché stínování low-poly
  return g2;
}
async function propsLoad(){
  var mod;
  try{mod=await import('three/addons/loaders/GLTFLoader.js');}catch(err){console.warn('GLTFLoader se nenačetl, zůstávají procedurální auta:',err&&err.message);PROPV.forEach(function(v){if(window.__propsGlb[v.f]==='loading')window.__propsGlb[v.f]='fail';});propsInit();return;}
  var loader=new mod.GLTFLoader();
  await Promise.all(PROPV.map(async function(cfg){   // souběžně
    if(window.__propsGlb[cfg.f]==='skip')return;
    try{
      await ppGate();var res=await fetch(new URL('./assets/models/'+(cfg.dir||'props')+'/'+cfg.f+'.glb',location.href).href,{priority:'low'});if(!res.ok)throw new Error('HTTP '+res.status);
      var ab=await res.arrayBuffer();await ugCpu(async function(){var gl=await loader.parseAsync(ab,'');await ugYield();PROPG[cfg.f]=propPrep(gl,cfg);natDispose(gl);});window.__propsGlb[cfg.f]='ok';
    }catch(err2){window.__propsGlb[cfg.f]='fail';console.warn('glTF prvek '+cfg.f+' se nenačetl, zůstává procedurální vzhled:',err2&&err2.message);}
  }));
  propsInit();
}
function propsLampSpots(){
  var out=[];
  MAPD.r.forEach(function(r,ri){
    if(r[1]===2||r[0]<2||r[0]>4)return;
    var p=pts(r[2],1),acc=(Math.imul(ri+1,2654435761)>>>12)%30,step=r[0]===4?55:32,par=ri&1;
    for(var i=0;i<p.length-1;i++){
      var a=p[i],b=p[i+1],L=Math.hypot(b[0]-a[0],b[1]-a[1]);if(L<.1)continue;
      var nx=-(b[1]-a[1])/L,nz=(b[0]-a[0])/L;
      for(;acc<L;acc+=step){
        par^=1;var s=par?1:-1,t=acc/L,o=RW[r[0]]/2+1.0,x=a[0]+(b[0]-a[0])*t+nx*o*s,z=a[1]+(b[1]-a[1])*t+nz*o*s;
        if(Math.abs(x)>HALF-10||Math.abs(z)>HALF-10)continue;var c=navCell(x,z);if(c<0||(NAVF[c]&(1|2)))continue;
        _pnear=false;bldNear(x,z,45,pnearCb);if(!_pnear)continue;
        out.push(x,z,Math.atan2(s*nx,s*nz));   // rameno lampy (-z modelu) míří k vozovce
      }
      acc-=L;
    }
  });
  return Float32Array.from(out);
}
function propsFenceHouses(){   // rodinné domy s oplocenou zahradou (hash indexu budovy): obdélník orientovaný podle nejdelší hrany, 4,5 m od domu
  var out=[];
  for(var bi=0;bi<BINFO.length;bi++){
    var b=BINFO[bi];if(b.typ!==0||!(b.area>=45&&b.area<=320)||((Math.imul(bi+1,2246822519)>>>13)%100)>=40)continue;
    var p=b.p,n=p.length,bl=0,ux=1,uz=0,i;
    for(i=0;i<n;i++){var a=p[i],c=p[(i+1)%n],l=Math.hypot(c[0]-a[0],c[1]-a[1]);if(l>bl){bl=l;ux=(c[0]-a[0])/l;uz=(c[1]-a[1])/l;}}
    if(bl<2)continue;
    var u0=1e9,u1=-1e9,v0=1e9,v1=-1e9;
    for(i=0;i<n;i++){var u=p[i][0]*ux+p[i][1]*uz,v=-p[i][0]*uz+p[i][1]*ux;if(u<u0)u0=u;if(u>u1)u1=u;if(v<v0)v0=v;if(v>v1)v1=v;}
    var mg=4.5,hu=(u1-u0)/2+mg,hv=(v1-v0)/2+mg,cu=(u0+u1)/2,cv=(v0+v1)/2,cx=cu*ux-cv*uz,cz=cu*uz+cv*ux,segs=[],gate=(Math.imul(bi+7,2654435761)>>>14)&3;
    for(var sd=0;sd<4;sd++){
      var alongU=sd<2,half=alongU?hu:hv,off=((sd&1)?-1:1)*(alongU?hv:hu),cnt=Math.max(1,Math.round(half)),stp=2*half/cnt;
      for(var j=0;j<cnt;j++){
        if(sd===gate&&cnt>=3&&j===(cnt>>1))continue;   // branka
        var t=-half+stp*(j+.5),lu=alongU?t:off,lv=alongU?off:t,x=cx+lu*ux-lv*uz,z=cz+lu*uz+lv*ux;
        if(Math.abs(x)>HALF-5||Math.abs(z)>HALF-5)continue;var c2=navCell(x,z);if(c2<0||(NAVF[c2]&(1|2|4)))continue;
        var dx=alongU?ux:-uz,dz=alongU?uz:ux;
        segs.push(x,z,Math.atan2(-dz,dx),stp/PROPFLEN);
      }
    }
    if(segs.length)out.push({b:b,x:cx,z:cz,s:Float32Array.from(segs)});
  }
  return out;
}
function propsInit(){
  if(PROPDONE||!PROPW)return;
  if(!PROPV.every(function(v){var s=window.__propsGlb[v.f];return s==='ok'||s==='fail'||s==='skip';}))return;
  PROPDONE=true;
  var gS=PROPG.car_sedan,gH=PROPG.car_hatch,gU=PROPG.car_suv,list=[gS,gU,gH].filter(Boolean),swapped=0,total=0,i,j;
  if(CARS){total++;var gc=gH||list[0];if(gc){CARS.geometry=gc;swapped++;}}
  if(PARK&&PARK.count>0){
    total++;
    if(list.length===1){PARK.geometry=list[0];swapped++;}
    else if(list.length>1){
      var n=PARK.count,ma=PARK.instanceMatrix.array,ca=PARK.instanceColor.array,sel=[[],[]];
      for(i=0;i<n;i++)sel[(Math.imul(i+1,2654435761)>>>15)&1].push(i);
      if(sel[1].length){
        PARK2=new THREE.InstancedMesh(list[1],PARK.material,sel[1].length);
        PARK2.instanceColor=new THREE.InstancedBufferAttribute(new Float32Array(sel[1].length*3),3);
        for(j=0;j<sel[1].length;j++){i=sel[1][j];PARK2.instanceMatrix.array.set(ma.subarray(i*16,i*16+16),j*16);PARK2.instanceColor.array.set(ca.subarray(i*3,i*3+3),j*3);}
        PARK2.instanceMatrix.needsUpdate=true;PARK2.instanceColor.needsUpdate=true;PARK2.castShadow=true;PARK2.frustumCulled=false;scene.add(PARK2);
      }
      for(j=0;j<sel[0].length;j++){i=sel[0][j];if(i!==j){ma.copyWithin(j*16,i*16,i*16+16);ca.copyWithin(j*3,i*3,i*3+3);}}
      PARK.geometry=list[0];PARK.count=sel[0].length;PARK.instanceMatrix.needsUpdate=true;PARK.instanceColor.needsUpdate=true;swapped++;
    }
  }
  if(CARGEO&&swapped===total&&total>0){CARGEO.dispose();}   // procedurální auto už nic nepoužívá
  if(LOWQ||(!PROPG.lamp&&!PROPG.fence&&!PROPG.yard_container))return;
  PROPMAT=fogPatch(new THREE.MeshLambertMaterial({vertexColors:true}));
  var prev=PROPMAT.onBeforeCompile;
  PROPMAT.onBeforeCompile=function(sh){   // hlava lampy (vertex color > 1): ve dne matná, v noci svítí podle NIGHTU
    prev(sh);sh.uniforms.uLampN=NIGHTU;
    sh.fragmentShader='uniform float uLampN;\n'+sh.fragmentShader;
    sh.fragmentShader=chunkIns(sh.fragmentShader,'color_fragment','if(vColor.r>1.5)diffuseColor.rgb=vec3(.82,.8,.74);');
    sh.fragmentShader=chunkIns(sh.fragmentShader,'emissivemap_fragment','if(vColor.r>1.5)totalEmissiveRadiance+=vec3(1.0,.8,.45)*uLampN*2.2;');
  };
  if(PROPG.lamp){PROPLS=propsLampSpots();PROPLM=new THREE.InstancedMesh(PROPG.lamp,PROPMAT,PROPLCAP);PROPLM.count=0;PROPLM.frustumCulled=false;PROPLM.castShadow=false;PROPLM.instanceMatrix.setUsage(THREE.DynamicDrawUsage);scene.add(PROPLM);}
  if(PROPG.fence){PROPFH=propsFenceHouses();PROPFM=new THREE.InstancedMesh(PROPG.fence,PROPMAT,PROPFCAP);PROPFM.count=0;PROPFM.frustumCulled=false;PROPFM.castShadow=false;PROPFM.instanceMatrix.setUsage(THREE.DynamicDrawUsage);scene.add(PROPFM);}
  yardInit();
  PROPDIRTY=true;
}
var PROPCI=[],PROPCD=new Float32Array(4096);
function propCmp(a,b){return PROPCD[a]-PROPCD[b];}
function propsRefresh(){
  if(PROPCD.length<PROPFH.length)PROPCD=new Float32Array(PROPFH.length);
  var i,R2=PROPR*PROPR,n=0,x,z,dx,dz;
  if(PROPLM){
    for(i=0;i<PROPLS.length&&n<PROPLCAP;i+=3){x=PROPLS[i];z=PROPLS[i+1];dx=x-cam.x;dz=z-cam.z;if(dx*dx+dz*dz>R2)continue;
      _prq.setFromAxisAngle(_cy,PROPLS[i+2]);_prp.set(x,H(x,z),z);_prs.set(1,1,1);_prm.compose(_prp,_prq,_prs);PROPLM.setMatrixAt(n++,_prm);}
    PROPLM.count=n;PROPLM.visible=n>0;PROPLM.instanceMatrix.needsUpdate=true;PROPLN=n;
  }
  if(PROPFM){
    var cand=PROPCI,R3=(PROPR+30)*(PROPR+30),nc=0;n=0;cand.length=0;
    for(i=0;i<PROPFH.length;i++){var h=PROPFH[i];if(h.b.dead)continue;dx=h.x-cam.x;dz=h.z-cam.z;var d=dx*dx+dz*dz;if(d<R3){PROPCD[i]=d;cand[nc++]=i;}}
    cand.sort(propCmp);
    for(var k=0;k<cand.length;k++){
      var s=PROPFH[cand[k]].s,cn=s.length/4;if(n+cn>PROPFCAP)break;
      for(var q=0;q<s.length;q+=4){x=s[q];z=s[q+1];_prq.setFromAxisAngle(_cy,s[q+2]);var hl=s[q+3]*PROPFLEN*.5,ca2=Math.cos(s[q+2])*hl,sa2=Math.sin(s[q+2])*hl;_prp.set(x,Math.min(H(x,z),H(x+ca2,z-sa2),H(x-ca2,z+sa2))-.02,z);_prs.set(s[q+3],1,1);_prm.compose(_prp,_prq,_prs);PROPFM.setMatrixAt(n++,_prm);}
    }
    PROPFM.count=n;PROPFM.visible=n>0;PROPFM.instanceMatrix.needsUpdate=true;PROPFN=n;
  }
  yardRefresh();
  PROPLX=cam.x;PROPLZ=cam.z;PROPDIRTY=false;
}
function propsFrame(){
  if(!PROPDONE||!(PROPLM||PROPFM||YARDM.length))return;
  if(YARDM.length&&typeof ENVU!=='undefined'&&YSAFE!==null&&YSAFE!==undefined&&YSAFE!==ENVU.safe){YSAFE=null;PROPDIRTY=true;}   // nová hra: základny jsou jinde
  var nowT=performance.now();if(YARDM.length&&nowT-YARDT>2000)PROPDIRTY=true;   // zřícená budova bere drobnosti s sebou
  if(PROPDIRTY||Math.hypot(cam.x-PROPLX,cam.z-PROPLZ)>PROPHYS)propsRefresh();
}
// ---------- dvory a haly: kontejnery, popelnice, palety, sudy, lavičky (C5) ----------
// Čistě vizuální: pevná místa podle hashe indexu budovy (eh z js/40) u obvodu budov, jen mid/high, instancovaně po typech (5 draw callů), bez stínů.
// Místo musí být mimo vodu, cesty a budovy (statická NAVF0), mimo bezpečné zóny základen, vlajek a polí (envSafe) a na rovině. Zřícená budova bere své drobnosti s sebou.
// Simulaci ani stateHash se netýká (nic nečte SRND ani nezapisuje do NAV).
var YARDM=[],YARDS=null,YSAFE=null,YARDT=0,YARDSF=null,YCNT=[0,0,0,0,0],YCAP=Q==='mid'?[90,70,70,70,90]:[160,130,130,130,160],YR=Q==='mid'?230:350,YCI=[],YCD=null;
var YPAL=null;
function yardPoly(p,x,z){var n=p.length,in_=false;for(var i=0,j=n-1;i<n;j=i++){var a=p[i],b=p[j];if((a[1]>z)!==(b[1]>z)&&x<(b[0]-a[0])*(z-a[1])/(b[1]-a[1])+a[0])in_=!in_;}return in_;}
function yardOK(x,z,ux,uz,hl){
  if(Math.abs(x)>HALF-12||Math.abs(z)>HALF-12)return false;
  for(var k=-1;k<=1;k++){var px=x+ux*hl*k,pz=z+uz*hl*k,c=navCell(px,pz);if(c<0||(NAVF0[c]&7))return false;
    if(NAVF0[c-1]&5||NAVF0[c+1]&5||NAVF0[c-NC]&5||NAVF0[c+NC]&5)return false;}   // voda a cesty ani v sousedních buňkách
  var y=H(x,z);return Math.abs(H(x+ux*hl,z+uz*hl)-y)<1.2&&Math.abs(H(x-ux*hl,z-uz*hl)-y)<1.2;
}
var YHL=[3.1,1,.8,.7,.9];
function yardSpots(){
  var out=[],i;
  function add(bi,b,k,e,t,off,jit){   // k druh, e hrana, t 0..1 podél hrany, off odstup od zdi (m)
    var p=b.p,a=p[e],c=p[(e+1)%p.length],dx=c[0]-a[0],dz=c[1]-a[1],L=Math.hypot(dx,dz);if(L<4)return;
    var ux=dx/L,uz=dz/L,nx=uz,nz=-ux,mx=a[0]+dx*t,mz=a[1]+dz*t;
    if(yardPoly(p,mx+nx*.6,mz+nz*.6)){nx=-nx;nz=-nz;}
    var x=mx+nx*off,z=mz+nz*off;
    if(!yardOK(x,z,ux,uz,YHL[k]))return;
    out.push({k:k,x:x,z:z,rot:Math.atan2(-uz,ux)+jit,ci:Math.floor(eh(bi,k,91)*8),b:b});
  }
  function longest(p){var bl=0,be=0;for(var q=0;q<p.length;q++){var a=p[q],c=p[(q+1)%p.length],l=Math.hypot(c[0]-a[0],c[1]-a[1]);if(l>bl){bl=l;be=q;}}return [be,bl];}
  for(var bi=0;bi<BINFO.length;bi++){
    var b=BINFO[bi],typ=b.typ,ar=b.area,p=b.p;if(!p||p.length<3)continue;
    var h0=eh(bi,1,1),h1=eh(bi,2,2),h2=eh(bi,3,3),h3=eh(bi,4,4),lg=longest(p),e0=lg[0],L0=lg[1],e1=(e0+1+Math.floor(h3*(p.length-1)))%p.length;
    if(typ===2&&ar>=150){
      var nc=Math.min(1+Math.floor(h0*3),Math.floor(L0/7.5));
      for(i=0;i<nc;i++)add(bi,b,0,e0,(i+.5)/Math.max(nc,1)*.8+.1+h1*.05,4.3,(h2-.5)*.08);
      if(h1<.65)add(bi,b,2,e0,.15+h3*.2,3.2,(h0-.5)*.3);
      if(h2<.55)add(bi,b,3,e0,.8-h1*.15,2.4,h3*3);
      if(h3<.35)add(bi,b,1,e1,.5,2.4,0);
    }else if(typ===1&&ar>=100){
      add(bi,b,1,e0,.2+h0*.5,2.4,(h1-.5)*.1);
      if(h1>.55)add(bi,b,1,e1,.3+h2*.4,2.4,(h2-.5)*.1);
      if(h2<.4)add(bi,b,4,e1,.5,2.2,0);
    }else if(typ===0&&ar>=45){
      if(h0<.12)add(bi,b,1,e0,.5,2.2,0);
      else if(h1<.14)add(bi,b,4,e0,.5,2.6,0);
    }else if(typ===3){
      if(h0<.3)add(bi,b,3,e0,.5,1.9,h1*3);
    }else if(typ>=4&&ar>=120){
      if(h0<.75){add(bi,b,4,e0,.28,2.4,0);add(bi,b,4,e0,.72,2.4,0);}
    }
  }
  return out;
}
function yardInit(){
  if(YARDM.length||typeof NAVF0==='undefined'||!NAVF0)return;
  var names=['yard_container','yard_dumpster','yard_pallets','yard_barrels','yard_bench'];
  if(!names.every(function(n){return PROPG[n];}))return;
  YARDS=yardSpots();YARDSF=new Uint8Array(YARDS.length);YCD=new Float32Array(YARDS.length);
  function pal(a){return a.map(function(h){var c=new THREE.Color().setHex(h);return [c.r,c.g,c.b];});}
  YPAL=[pal([0xa8322a,0x2d5a8c,0x3f6b3a,0xd08a1f,0xb4b9bd,0xa8322a,0x2d5a8c,0xd9a52a]),pal([0x3f6b3a,0x7a7e82,0x3f6b3a,0x5d6266,0x2f5a38,0x7a7e82,0x3f6b3a,0x4a4f53]),[[1,1,1]],pal([0x2d5a8c,0xa8322a,0x8a4a22,0x2d5a8c,0xa8322a,0x8a4a22,0x3b6aa0,0x9a3c2a]),[[1,1,1]]];
  names.forEach(function(n,k){
    var im=new THREE.InstancedMesh(PROPG[n],PROPMAT,YCAP[k]);im.count=0;im.visible=false;im.frustumCulled=false;im.castShadow=false;im.receiveShadow=false;
    im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);im.instanceColor=new THREE.InstancedBufferAttribute(new Float32Array(YCAP[k]*3),3);im.instanceColor.setUsage(THREE.DynamicDrawUsage);
    scene.add(im);YARDM.push(im);
  });
}
function yardCmp(a,b){return YCD[a]-YCD[b];}
function yardRefresh(){
  YARDT=performance.now();
  if(!YARDM.length)return;
  var S=YARDS,R2=YR*YR,cand=YCI,nc=0,i,k,dx,dz;cand.length=0;
  if(YSAFE===null){YARDSF.fill(0);try{if(typeof envSafe==='function'){envSafe(0,0,0);YSAFE=ENVU.safe;}}catch(e){YSAFE=undefined;}}   // envSafe sestaví body při prvním volání po envReset
  for(i=0;i<S.length;i++){var o=S[i];if(o.b.dead)continue;dx=o.x-cam.x;dz=o.z-cam.z;var d=dx*dx+dz*dz;if(d>R2)continue;
    if(YARDSF[i]===0){var bl=false;try{bl=YSAFE?envSafe(o.x,o.z,20):false;}catch(e2){}YARDSF[i]=bl?2:1;}
    if(YARDSF[i]===2)continue;YCD[i]=d;cand[nc++]=i;}
  cand.sort(yardCmp);
  var cn=[0,0,0,0,0];
  for(k=0;k<cand.length;k++){
    var s=S[cand[k]],kd=s.k;if(cn[kd]>=YCAP[kd])continue;
    var im=YARDM[kd],hl=YHL[kd],ca=Math.cos(s.rot),sa=Math.sin(s.rot),y=Math.min(H(s.x,s.z),H(s.x+ca*hl,s.z-sa*hl),H(s.x-ca*hl,s.z+sa*hl))-.03;
    _prq.setFromAxisAngle(_cy,s.rot);_prp.set(s.x,y,s.z);_prs.set(1,1,1);_prm.compose(_prp,_prq,_prs);im.setMatrixAt(cn[kd],_prm);
    var pc=YPAL[kd][s.ci%YPAL[kd].length],ia=im.instanceColor.array,q=cn[kd]*3;var jb=.9+.2*((s.ci*5)%7)/6;ia[q]=pc[0]*jb;ia[q+1]=pc[1]*jb;ia[q+2]=pc[2]*jb;cn[kd]++;   // jemná změna jasu, barva je ve vrcholech a paletě
  }
  for(k=0;k<5;k++){var m=YARDM[k];m.count=cn[k];m.visible=cn[k]>0;m.instanceMatrix.needsUpdate=true;m.instanceColor.needsUpdate=true;YCNT[k]=cn[k];}
}
window.__yard=function(){return {glb:YARDM.length>0,spots:YARDS?YARDS.length:0,counts:YCNT.slice(),list:function(){return YARDS||[];},colors:function(){var o=[];if(YARDM[0])for(var i=0;i<Math.min(8,YARDM[0].count);i++)o.push(Array.from(YARDM[0].instanceColor.array.subarray(i*3,i*3+3)).map(function(v){return +v.toFixed(2);}));return o;},refresh:function(){PROPDIRTY=true;propsFrame();}};};
window.__props=function(){return {glb:window.__propsGlb,park:PARK?PARK.count:0,park2:PARK2?PARK2.count:0,carsTri:CARS?CARS.geometry.attributes.position.count/3:0,parkTri:PARK?PARK.geometry.attributes.position.count/3:0,park2Tri:PARK2?PARK2.geometry.attributes.position.count/3:0,procedural:!!(CARS&&CARGEO&&CARS.geometry===CARGEO),lampSpots:PROPLS.length/3,lamps:PROPLN,fenceHouses:PROPFH.length,fences:PROPFN,near:function(x,z){var r={},bd=1e18,i,d;for(i=0;i<PROPLS.length;i+=3){d=Math.hypot(PROPLS[i]-x,PROPLS[i+1]-z);if(d<bd){bd=d;r.lamp=[PROPLS[i],PROPLS[i+1]];}}bd=1e18;for(i=0;i<PROPFH.length;i++){d=Math.hypot(PROPFH[i].x-x,PROPFH[i].z-z);if(d<bd){bd=d;r.fence=[PROPFH[i].x,PROPFH[i].z];}}bd=1e18;if(PARK)for(i=0;i<PARK.count;i++){var ax=PARK.instanceMatrix.array[i*16+12],az=PARK.instanceMatrix.array[i*16+14];d=Math.hypot(ax-x,az-z);if(d<bd){bd=d;r.park=[ax,az];}}return r;},lampAt:PROPLS.length?[PROPLS[0],PROPLS[1]]:null,fenceAt:PROPFH.length?[PROPFH[0].x,PROPFH[0].z]:null,parkAt:PARK&&PARK.count?[PARK.instanceMatrix.array[12],PARK.instanceMatrix.array[14]]:null,refresh:function(){PROPDIRTY=true;propsFrame();}};};
var LMT=0,CHT=0;
function landmarksFrame(rdt){
  var k;
  for(k=0;k<GLOWMATS.length;k++)GLOWMATS[k].opacity=.22+.78*NIGHTU.value;
  for(k=0;k<LMBLINK.length;k++)LMBLINK[k].material.opacity=(.25+.75*NIGHTU.value)*(.4+.6*Math.max(0,Math.sin(anim*2.2)));
  for(k=0;k<LMSIGN.length;k++)LMSIGN[k].material.color.setScalar(.7+.5*NIGHTU.value);
  LMT-=rdt;
  if(LMT<=0){LMT=.4;
    for(k=LMK.length-1;k>=0;k--){var o=LMK[k];if(o.b.dead&&!o.fall){o.fall=1;}
      if(o.fall){o.m.position.y-=3.5;o.m.rotation.z+=.04;if(o.m.position.y<o.y-60){scene.remove(o.m);LMK.splice(k,1);}}}
  }
  // kouř z komína cukrovaru
  CHT-=rdt;
  if(CHT<=0&&window.__chim){CHT=.28;var c=window.__chim;if(visNow(c.x,c.z)||state==='menu')SMK.add(c.x+rnd(1),c.y,c.z+rnd(1),WX.wx*3+rnd(.6),2.4+Math.random(),WX.wz*3+rnd(.6),7,2.2,13,.42,.9,.88,.84,.75,.72,.68,-.15,.25);}
  // sugar krystaly: pulz + jiskřičky
  CRYM.emissiveIntensity=.95+.4*Math.sin(anim*1.8);CRYM2.emissiveIntensity=.7+.3*Math.sin(anim*2.3+1);GLOWM.opacity=.75+.2*Math.sin(anim*1.5);
  for(k=0;k<fields.length;k++){var f=fields[k];if(f.amt<=0||!f.mesh.visible)continue;f.sp-=rdt;if(f.sp<=0&&Math.hypot(f.x-cam.x,f.z-cam.z)<cam.dist*1.6+120){f.sp=.25+Math.random()*.4;var a=Math.random()*6.28,rr=Math.random()*18;FIR.add(f.x+Math.cos(a)*rr,H(f.x,f.z)+2+Math.random()*4,f.z+Math.sin(a)*rr,rnd(.5),1.2+Math.random()*1.5,rnd(.5),1.4,.7,.1,.8,.5,1.6,2.2,.3,.9,1.6,0,1);}}
  wrecksUpdate(rdt);corpsesUpdate(rdt);if(state==='play'&&!paused)damageSmoke(rdt);
}

// ================= v6: energie, populace, silo, drony, počasí, ovládání =================
var PW=[{sup:40,use:0,k:1},{sup:40,use:0,k:1},{sup:40,use:0,k:1}];
function powerCalc(){
  var t,i,e,p;
  for(t=0;t<3;t++){PW[t].sup=0;PW[t].use=0;}
  for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||!e.b||e.prog<1)continue;p=PW[e.team];if(e.type==='hq')p.sup+=40;p.sup+=e.def.power||0;p.use+=e.def.use||0;}
  for(t=0;t<3;t++){p=PW[t];p.k=p.use<=p.sup?1:Math.max(.2,p.sup/p.use);}
}
function popCap(team){
  var n=10;
  for(var i=0;i<ents.length;i++){var e=ents[i];if(!e.dead&&e.b&&e.team===team&&e.prog>=1)n+=e.def.pop||0;}
  return Math.min(120,n);
}
// ---------- barvy počasí ----------
var RAINC=new THREE.Color(0x8a929c),DRYC=new THREE.Color(0xffd7a0),FLOODY=-999,FLOODM=null,WLV=null;
// ---------- silo: střely ----------
var MIS=[],RADS=[],CLOUDS=[],AIMR=null,aim=null,NUKE_R=170,SALVO_R=45,_dv=new THREE.Vector3();
function siloTick(e,dt){var k=PW[e.team].k;if(e.cdN>0)e.cdN-=dt*k;if(e.cdS>0)e.cdS-=dt*k;}
function siloReady(e,kind){return !!e&&e.type==='silo'&&!e.dead&&e.prog>=1&&(kind==='nuke'?e.cdN<=0:e.cdS<=0);}
var MSH=null;   // sdílené geometrie a materiály raket (vytvoří se jednou, předehřeje je warmUp; žádné nové programy ani nahrávání geometrie při odpalu)
function missileRes(){
  if(MSH)return MSH;
  MSH={body:new THREE.CylinderGeometry(.7,.7,7,10),nose:new THREE.ConeGeometry(.7,2.4,10),fl:new THREE.ConeGeometry(.6,3.6,8),
    mb:new THREE.MeshStandardMaterial({color:0xd9d6cf,roughness:.5,metalness:.3,emissive:0x222222}),
    mn:[new THREE.MeshStandardMaterial({color:0xcc3a2a,roughness:.4,emissive:0x330a05}),new THREE.MeshStandardMaterial({color:0xffd23a,roughness:.4,emissive:0x553300})],
    mf:new THREE.MeshBasicMaterial({color:0xffa040,blending:THREE.AdditiveBlending,transparent:true,opacity:.9,depthWrite:false}),
    ring:[new THREE.RingGeometry(SALVO_R-2,SALVO_R,64),new THREE.RingGeometry(NUKE_R-2,NUKE_R,64)],
    mr:new THREE.MeshBasicMaterial({color:0xff3b2a,transparent:true,opacity:.8,side:THREE.DoubleSide,forceSinglePass:true,depthTest:false})};
  return MSH;
}
function missileMesh(big){
  var R=missileRes(),g=new THREE.Group(),body=new THREE.Mesh(R.body,R.mb);
  var nose=new THREE.Mesh(R.nose,R.mn[big?1:0]);nose.position.y=4.7;
  var fl=new THREE.Mesh(R.fl,R.mf);fl.position.y=-5;fl.rotation.x=Math.PI;
  g.add(body,nose,fl);g.scale.setScalar(big?2.2:1.2);return g;
}
function launchMissile(e,kind,x,z,delay,withRing){
  var big=kind==='nuke',m={kind:kind,team:e.team,x0:e.x,y0:H(e.x,e.z)+14,z0:e.z,x1:x,z1:z,t:-(delay||0),T:big?9:4.5,mesh:missileMesh(big),ring:null,apex:big?300:110};
  m.mesh.visible=false;scene.add(m.mesh);
  if(withRing){
    var MR=missileRes(),ring=new THREE.Mesh(MR.ring[big?1:0],MR.mr);   // sdílený materiál: opacitu všech kruhů nastavuje missilesUpdate stejně (anim)
    ring.rotation.x=-Math.PI/2;ring.position.set(x,H(x,z)+1.5,z);ring.renderOrder=6;scene.add(ring);m.ring=ring;
  }
  MIS.push(m);
}
function fireSilo(kind,e,x,z){
  if(!siloReady(e,kind))return false;
  if(kind==='nuke')e.cdN=300;else e.cdS=60;
  var n=kind==='nuke'?1:4;
  for(var i=0;i<n;i++)launchMissile(e,kind,x+(n>1?(SRND()-.5)*50:0),z+(n>1?(SRND()-.5)*50:0),i*.5,i===0);
  try{auWorm(false);}catch(_){}
  var R0=kind==='nuke'?NUKE_R:SALVO_R,mine0=e.team===ME||ents.some(function(q){return !q.dead&&q.team===ME&&Math.hypot(q.x-x,q.z-z)<R0+60;});
  if(!mine0){if(visNow(x,z))msg(kind==='nuke'?'☢ Soupeři po sobě pálí atomovku – drž se dál od kruhu!':'Soupeři si posílají salvu raket.',3000);return true;}
  if(kind==='nuke'){
    if(e.team!==ME)msg('☢ NEPŘÍTEL VYPUSTIL ATOMOVOU RAKETU! Dopad za 9 s u červeného kruhu – ujížděj!',6000);
    else msg('☢ Atomová raketa vypuštěna. Dopad za 9 s.',3500);
  }else if(e.team!==ME)msg('⚠ Nepřátelská salva raket letí na červený kruh!',3500);
  return true;
}
function blastDamage(x,z,R,maxD,pw,src,bMul){
  var i,e,d,f;
  for(i=0;i<ents.length;i++){e=ents[i];if(e.dead)continue;d=Math.hypot(e.x-x,e.z-z)-e.r;if(d>=R)continue;f=1-Math.max(0,d)/R;damage(e,maxD*Math.pow(f,pw)*(e.b?bMul:1),src);}
  for(i=0;i<BINFO.length;i++){var b=BINFO[i];if(b.dead)continue;d=Math.hypot(b.x-x,b.z-z)-b.r;if(d>=R)continue;f=1-Math.max(0,d)/R;damage(b,maxD*Math.pow(f,pw),src);}
}
function nukeBoom(x,z){
  blastDamage(x,z,NUKE_R,3000,.8,null,1);
  RADS.push({x:x,z:z,r:NUKE_R*.7,t:45});CLOUDS.push({x:x,z:z,t:0});
  shake=Math.max(shake,6);
  var fl=document.getElementById('nflash');if(fl){fl.style.transition='none';fl.style.opacity=.95;void fl.offsetWidth;fl.style.transition='opacity 3s ease-out';fl.style.opacity=0;}
  shockwave(x,z,NUKE_R*.9);boom(x,z,2,80,0xfff0c0);
  addDecal(x,z,NUKE_R*.55);addDecal(x,z,NUKE_R*.9);
  try{auWorm(true);}catch(_){}
  msg('☢ ATOMOVÝ VÝBUCH',4000);
}
function salvoBoom(x,z){blastDamage(x,z,SALVO_R,260,1,null,1);boom(x,z,2,18,0xffa040);shockwave(x,z,SALVO_R*.35);shake=Math.max(shake,.6);}
function missilesUpdate(dt){
  for(var i=MIS.length-1;i>=0;i--){
    var m=MIS[i];m.t+=dt;if(m.t<0)continue;
    var p=m.t/m.T;m.mesh.visible=true;
    if(p>=1){scene.remove(m.mesh);if(m.ring)scene.remove(m.ring);MIS.splice(i,1);if(m.kind==='nuke')nukeBoom(m.x1,m.z1);else salvoBoom(m.x1,m.z1);continue;}
    var pos=function(q){return [m.x0+(m.x1-m.x0)*q,m.y0+(H(m.x1,m.z1)-m.y0)*q+Math.sin(Math.PI*q)*m.apex,m.z0+(m.z1-m.z0)*q];};
    var a=pos(p),b=pos(Math.min(1,p+.02));
    m.mesh.position.set(a[0],a[1],a[2]);_dv.set(b[0]-a[0],b[1]-a[1],b[2]-a[2]).normalize();m.mesh.quaternion.setFromUnitVectors(UPV,_dv);
    var big=m.kind==='nuke';
    SMK.add(a[0]+rnd(1),a[1]+rnd(1),a[2]+rnd(1),rnd(1),rnd(1),rnd(1),big?4:2.2,big?3:1.6,big?14:7,.55,.92,.9,.86,.7,.7,.7,0,.5);
    FIR.add(a[0],a[1]-3,a[2],rnd(1),rnd(1),rnd(1),.35,big?6:3,.5,.9,1,.7,.3,.6,.15,.02,0,1);
    if(m.ring)m.ring.material.opacity=.45+.35*Math.sin(anim*10);
  }
}
function cloudsUpdate(dt){
  for(var i=CLOUDS.length-1;i>=0;i--){
    var c=CLOUDS[i];c.t+=dt;var t=c.t,gy=H(c.x,c.z),n,k,a;
    if(t>9){CLOUDS.splice(i,1);continue;}
    if(t<3){ // ohnivá koule
      var R=8+t*15;n=Math.ceil(dt*300);
      for(k=0;k<n;k++){a=Math.random()*6.28;var el=Math.acos(2*Math.random()-1),rr=R*Math.cbrt(Math.random());
        FIR.add(c.x+Math.sin(el)*Math.cos(a)*rr,gy+R*.8+Math.cos(el)*rr,c.z+Math.sin(el)*Math.sin(a)*rr,rnd(8),rnd(8)+6,rnd(8),1.5,14,42,.9,1,.85,.5,.85,.28,.05,-.8,1.2);}
    }
    var sh=Math.min(150,t*40);
    if(t<7){n=Math.ceil(dt*170);for(k=0;k<n;k++){SMK.add(c.x+rnd(10),gy+Math.random()*sh,c.z+rnd(10),rnd(3),7+Math.random()*7,rnd(3),4.5,10,26,.65,.5,.4,.32,.22,.2,.19,-.1,.4);}}
    if(t>1.2&&t<8){n=Math.ceil(dt*220);for(k=0;k<n;k++){a=Math.random()*6.28;var sp=10+Math.random()*10;
      SMK.add(c.x+Math.cos(a)*7,gy+sh+8+Math.random()*10,c.z+Math.sin(a)*7,Math.cos(a)*sp,Math.random()*6-1,Math.sin(a)*sp,5,16,42,.7,.52,.43,.36,.22,.2,.19,-.4,.8);}}
  }
}
function radsUpdate(dt){
  for(var i=RADS.length-1;i>=0;i--){
    var r=RADS[i];r.t-=dt;if(r.t<=0){RADS.splice(i,1);continue;}
    for(var j=0;j<ents.length;j++){var e=ents[j];if(e.dead||e.def.air)continue;if(Math.hypot(e.x-r.x,e.z-r.z)<r.r)damage(e,(e.b?1.5:5)*dt,null);}
    var n=Math.random()<.7?2:1;
    for(var k=0;k<n;k++){var a=Math.random()*6.28,rr=Math.sqrt(Math.random())*r.r,px=r.x+Math.cos(a)*rr,pz=r.z+Math.sin(a)*rr,py=H(px,pz);
      if(Math.random()<.5)FIR.add(px,py+1,pz,rnd(.6),2+Math.random()*3,rnd(.6),1.1,2.5,.6,.8,1,.6,.2,.5,.1,.02,-2,1);
      else SMK.add(px,py+2,pz,rnd(1),3+Math.random()*3,rnd(1),3.5,2.5,8,.4,.12,.11,.1,.3,.28,.26,-.3,.5);}
  }
}
// ---------- zaměřování ----------
function startAim(kind,silo){
  cancelPlace();setCmd(null);aim={kind:kind,silo:silo};
  msg(kind==='nuke'?'Klikni na cíl atomového úderu (poloměr '+NUKE_R+' m). Esc / pravé tlačítko = zrušit.':'Klikni na cíl salvy raket. Esc / pravé tlačítko = zrušit.',3500);
}
function cancelAim(){aim=null;if(AIMR)AIMR.visible=false;}
function aimFrame(){
  if(!aim){if(AIMR)AIMR.visible=false;return;}
  if(!siloReady(aim.silo,aim.kind)){cancelAim();return;}
  var R=aim.kind==='nuke'?NUKE_R:SALVO_R;
  if(!AIMR||AIMR.userData.kind!==aim.kind){if(AIMR)scene.remove(AIMR);AIMR=new THREE.Mesh(new THREE.RingGeometry(R-2.5,R,64),new THREE.MeshBasicMaterial({color:0xff5a3a,transparent:true,opacity:.85,side:THREE.DoubleSide,forceSinglePass:true,depthTest:false}));AIMR.rotation.x=-Math.PI/2;AIMR.renderOrder=6;AIMR.userData.kind=aim.kind;scene.add(AIMR);}
  var g=groundAt(mouse.x,mouse.y);AIMR.visible=!!g;if(g){AIMR.position.set(g.x,H(g.x,g.z)+1.5,g.z);}
}
// ---------- déšť, povodeň ----------
var RAIN=null,RAINN=3000,RAINF=0;
function rainCnt(){return Q==='low'?1500:(Q==='mid'?2400:3000);}   // počet kapek podle aktuální kvality (změna Q za běhu = nový buffer)
function rainInit(){
  RAINN=rainCnt();
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(new Float32Array(RAINN*6),3));
  RAIN=new THREE.LineSegments(g,new THREE.LineBasicMaterial({color:0xbcd0e4,transparent:true,opacity:0,depthWrite:false}));
  RAIN.frustumCulled=false;RAIN.visible=false;scene.add(RAIN);
  RAIN.userData.p=[];for(var i=0;i<RAINN;i++)RAIN.userData.p.push([Math.random()*2-1,Math.random(),Math.random()*2-1,0,false]);
}
// Déšť kryje celý viditelný výsek: čtverec kolem bodu před středem pohledu roste s oddálením (span úměrný dist), počet kapek roste s dist (hustota na obrazovce zhruba stálá),
// délka kapky a výška sloupce deště také (kapka zůstává na obrazovce stejně dlouhá), výška každé kapky se odvíjí od terénu H v jejím místě.
function rainFrame(rdt){
  if(RAIN&&RAINN!==rainCnt()){scene.remove(RAIN);RAIN.geometry.dispose();RAIN.material.dispose();RAIN=null;}
  if(!RAIN)rainInit();
  var r=WX.r;RAIN.visible=r>.02;if(!RAIN.visible)return;
  var dist=cam.dist,span=Math.min(3200,dist*1.05+110),top=60+dist*.12,len=Math.max(7,Math.min(90,dist*.026)),
    n=Math.min(RAINN,Math.round(RAINN*cl(dist/1400,.3,1))),ahead=dist*.3*Math.cos(cam.pitch),
    cx=cam.x-Math.sin(cam.yaw)*ahead,cz=cam.z-Math.cos(cam.yaw)*ahead;
  RAIN.material.opacity=(.5-.15*cl(dist/2000,0,1))*r;
  var pos=RAIN.geometry.attributes.position.array,P=RAIN.userData.p,wl=len/8,fk=(++RAINF)&7;
  for(var i=0;i<n;i++){
    var q=P[i],rs=false;q[1]-=rdt*1.7;if(q[1]<0){q[1]+=1;rs=true;}
    var x=cx+q[0]*span,z=cz+q[2]*span;
    if(rs||!q[4]||(i&7)===fk){q[3]=H(x,z);q[4]=true;}   // výška terénu jen při respawnu kapky a obnovou 1/8 kapek za snímek (kamera se posouvá)
    var y=q[3]+q[1]*top;
    pos[i*6]=x;pos[i*6+1]=y;pos[i*6+2]=z;pos[i*6+3]=x+WX.wx*1.4*wl;pos[i*6+4]=y+len;pos[i*6+5]=z+WX.wz*1.4*wl;
  }
  RAIN.geometry.setDrawRange(0,n*2);
  RAIN.geometry.attributes.position.needsUpdate=true;
}
var floodT=0,floodMsg=false;
function floodSim(gdt){   // záplava: simulace v pevném kroku
  if(WLV===null){WLV=1e9;WATERS.forEach(function(w){WLV=Math.min(WLV,w.lvl);});if(WLV>1e8)WLV=0;}
  if(WX.rt>0){if(WX.r>.55)WX.flood=Math.min(1,WX.flood+gdt/55);}
  else WX.flood=Math.max(0,WX.flood-gdt/(WX.dr>.5?35:80));
  FLOODY=WX.flood>.03?WLV+WX.flood*4.5:-999;
  if(FLOODY>-900){
    floodT-=gdt;
    if(floodT<=0){floodT=1.5;
      var i,e,gy;
      for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||!e.b)continue;gy=H(e.x,e.z);if(gy<FLOODY-.4)damage(e,(FLOODY-gy)*5+6,null);}
      for(i=0;i<BINFO.length;i++){var b=BINFO[i];if(b.dead)continue;gy=H(b.x,b.z);if(gy<FLOODY-.6)damage(b,(FLOODY-gy)*6+8,null);}
    }
  }
}
function floodFrame(rdt){   // vizuál hladiny po snímku
  if(!FLOODM){
    var mt=waterPatch(fogPatch(new THREE.MeshStandardMaterial({color:0x7d6a47,roughness:.25,metalness:.15,transparent:true,opacity:.82})));
    if(typeof iblReg==='function')iblReg(mt,.8);
    FLOODM=new THREE.Mesh(new THREE.PlaneGeometry(2*HALF,2*HALF),mt);FLOODM.rotation.x=-Math.PI/2;FLOODM.visible=false;scene.add(FLOODM);
  }
  FLOODM.visible=WX.flood>.03;
  if(FLOODM.visible){FLOODM.position.y=WLV+WX.flood*4.5;}
  if(WX.flood>.3&&!floodMsg&&state==='play'){floodMsg=true;msg('🌊 Vltava se vylila z břehů – zaplavuje nízko položené budovy!',5000);}
  if(WX.flood<.05)floodMsg=false;
}
// ---------- ovládání: akce, stavění, skupiny ----------
var cmdMode=null,pendingBuild=null,subAll=null,subI=-1,edgeOn=true,mouseIn=false;
var TKEYS=['KeyR','KeyT','KeyY','KeyU','KeyI','KeyO','KeyG'],TKL=['R','T','Y','U','I','O','G'];   // G: 7. jednotka továrny (opravář, transportér)
var BKEYS=['KeyZ','KeyC','KeyV','KeyB','KeyN','KeyJ','KeyK','KeyL','Comma','Period','Slash','Semicolon','Quote','BracketLeft','Backslash'],BKL=['Z','C','V','B','N','J','K','L',',','.','/',';',"'",'[','\\'];
function helpText(t){
  var d=DEF[t],s=d.desc+' Cena '+costText(t)+', stavba '+d.bt+' s.';
  if(d.use)s+=' Spotřeba energie '+d.use+'.';
  if(d.power)s+=' Vyrábí '+d.power+' energie.';
  if(d.pop)s+=' Zvyšuje limit jednotek o '+d.pop+'.';
  var r=reqText(t);if(r)s+=' Vyžaduje: '+r+'.';
  return s;
}
function showPending(){
  var t=pendingBuild,d=DEF[t];if(!d)return;
  $('selname').textContent=d.name;$('selname').className='';
  $('selsub').textContent='Cena '+costText(t)+' · stavba '+d.bt+' s';
  $('bdesc').style.display='block';$('bdesc').textContent=helpText(t);$('bgo').style.display='none';
  $('portrait').className='';$('portrait').innerHTML=ico(t);
}
function clearPending(){pendingBuild=null;$('bdesc').style.display='none';$('bgo').style.display='none';}
function buildPick(t){
  if(placing&&placing.type===t){cancelPlace();return;}
  clearPending();startPlace(t);
  if(placing){pendingBuild=t;showPending();}
}
function setCmd(m){
  cmdMode=m;cv.style.cursor=m?'crosshair':'';
  document.querySelectorAll('#actRow button').forEach(function(b){b.classList.toggle('on',b.dataset.id===m);});
  if(m==='attack')msg('Útok: klikni na místo (jednotky cestou útočí). Esc = zrušit.',2500);
  else if(m==='move')msg('Přesun: klikni na cíl. Esc = zrušit.',2000);
  else if(m==='srun')msg('Nálet: klikni na cíl. Letoun k němu poletí po přímce od své polohy a rakety vypálí do pruhu kolem trasy. Esc = zrušit.',4000);
  else if(m==='brga')msg('Zničit most: klikni na most. Škodí jen výbušné zbraně (tank, raketometník, dělostřelectvo, vrtulník). Esc = zrušit.',4000);
  else if(m==='met'||m==='mine'||m===null)metMode(m);
  else if(m==='rfly')msg('Přelet: klikni na místo. Letoun ho přeletí, odkryje pruh mapy asi na 30 s a vrátí se. Esc = zrušit.',4000);
}
function mkAct(id,icon,label,key,grp){
  var b=document.createElement('button');b.className='b act';b.dataset.act='act';b.dataset.id=id;b.dataset.grp=grp;
  b.innerHTML=ico(icon)+'<span class="nm">'+label+'</span><span class="co">'+key+'</span>';return b;
}
function stopSel(){var us=selection.filter(function(u){return u.team===ME&&!u.b&&!u.dead;});if(us.length)issueCmd({c:'st',ids:idsOf(us)});}
function apcAct(load,own){   // Nastoupit: vybraní pěšáci (u těžkého vrtulníku i 1 vozidlo) do nosiče ve výběru, který má místo, nejbližšího jejich středu; Vystoupit: posádka všech vybraných
  var aps=own.filter(function(e){return e.def.cap&&!e.dead;});if(!aps.length)return;
  if(!load){if(!aps.some(function(a){return a.cargo&&a.cargo.length;})){msg('Nosič je prázdný',1200);return;}issueCmd({c:'ul',ids:idsOf(aps)});auCmd();return;}
  var pas=own.filter(function(e){return !e.def.cap&&cargoUnit(e);});if(!pas.length){msg('Vyber i pěšáky (nebo vozidlo pro těžký vrtulník), kteří mají nastoupit',2000);return;}
  var cx=0,cz=0;pas.forEach(function(u){cx+=u.x;cz+=u.z;});cx/=pas.length;cz/=pas.length;
  var ap=null,bd=1e9;aps.forEach(function(a){var d=Math.hypot(a.x-cx,a.z-cz);if(d<bd&&pas.some(function(u){return cargoOk(a,u);})){bd=d;ap=a;}});
  if(!ap){msg('Nosič je plný nebo sem vybraný druh nepatří',1800);auChime('deny');return;}
  var ids=pas.filter(function(u){return cargoOk(ap,u);});
  if(ap.def.air&&!ap.cargo.length&&ids.some(function(u){return infOk(u.type);}))ids=ids.filter(function(u){return infOk(u.type);}).slice(0,ap.def.cap);
  else if(ap.def.air&&!ap.cargo.length){ids.sort(function(p,q){return Math.hypot(p.x-ap.x,p.z-ap.z)-Math.hypot(q.x-ap.x,q.z-ap.z);});ids=ids.slice(0,1);}   // do vrtulníku jen jedno vozidlo (nejbližší)
  issueCmd({c:'ld',ids:idsOf(ids),tid:ap.id});auCmd();
}
function airPick(mode,sx,sy){   // klik na zem po volbě Nálet / Přelet: povel všem vybraným letounům daného druhu (UI jen odešle povel, ready kontrola je v execCmd)
  var ty=mode==='srun'?'strike':'recon',us=selection.filter(function(e){return e.team===ME&&!e.dead&&e.type===ty;});if(!us.length)return;
  var g=groundAt(sx,sy);if(!g)return;
  var rd=us.filter(function(u){return !u.av||(u.av.ph===0&&(ty!=='strike'||u.av.rdy));});
  if(!rd.length){msg(ty==='strike'?'Letoun se přezbrojuje nebo je ve vzduchu':'Průzkumný letoun je ve vzduchu',2000);auChime('deny');return;}
  issueCmd({c:mode==='srun'?'sr':'rc',ids:idsOf(rd),x:g.x,z:g.z});marker(g.x,g.z,mode==='srun'?0xff5a4a:0x7dd0ff);auCmd();
}
function doAct(id){
  var own=selection.filter(function(e){return e.team===ME&&!e.dead;});
  if(id==='move'||id==='attack'){setCmd(cmdMode===id?null:id);return;}
  if(id==='stop'){stopSel();msg('Jednotky zastaveny',1000);return;}
  if(id==='hold'){var hu=own.filter(function(u){return !u.b;});if(hu.length)issueCmd({c:'hd',ids:idsOf(hu)});msg('Jednotky drží pozici – střílejí jen v dostřelu',1800);return;}
  if(id==='ha0'||id==='ha1'||id==='ha2'){heroAct(+id.charAt(2));return;}
  if(id==='load'||id==='unload'){apcAct(id==='load',own);return;}
  if(id==='srun'||id==='rfly'){var ak=id==='srun'?'strike':'recon';if(!own.some(function(e){return e.type===ak;}))return;setCmd(cmdMode===id?null:id);return;}
  if(id==='garr'){garAct(id);return;}   // obsadit budovu (38-budovy-vyska)
  if(id==='brga'||id==='brgb'){brgAct(id);return;}   // zničit most / nálož (39-mosty)
  if(id==='metg'||id==='metm'){metAct(id);return;}   // metrem / zaminovat vstup (41-metro)
  if(id==='htree'){toggleTree();return;}
  if(id==='nuke'||id==='salvo'){
    var s=own.filter(function(e){return siloReady(e,id);})[0];
    if(!s){msg('Silo se ještě nabíjí',1500);auChime('deny');return;}
    startAim(id,s);
  }
}
var ACT=[['move','move','Přesunout','C','u'],['attack','atk','Zaútočit','T','u'],['hold','hold','Stát','G','u'],['stop','stop','Zastavit','X','u'],['nuke','nuke','Atomový úder','G','s'],['salvo','silo','Salva raket','T','s'],['ha0','hgren','Schopnost 1','Y','h'],['ha1','hrally','Schopnost 2','U','h'],['ha2','hbarr','Schopnost 3','I','h'],['htree','gear','Strom dovedností','K','g'],['garr','hq','Obsadit budovu','O','o'],['load','apcin','Nastoupit','B','a'],['unload','apcout','Vystoupit','V','b'],['srun','atk','Nálet','J','n'],['rfly','move','Přelet','L','m'],['brga','atk','Zničit most','Z','p'],['brgb','hq','Nálož na most','N','q'],['metg','metro','Metrem','R','r'],['metm','hq','Zaminovat vstup','V','t']];
ACT.forEach(function(a){$('actRow').appendChild(mkAct(a[0],a[1],a[2],a[3],a[4]));});
$('htree').addEventListener('click',function(ev){
  if(ev.target===$('htree')||ev.target.closest('.tx')){toggleTree(false);return;}
  var n=ev.target.closest('.tnd');if(n){issueCmd({c:'ht',n:n.dataset.n});return;}
  var g=ev.target.closest('.tgi');if(g){var p=g.dataset.g.split(':'),k=+p[0];if(k!==gearTier(ME)){msg(HERO[ME].gear[k]?'Výbavu této úrovně už máš.':'Výbava se odemkne na úrovni '+HGL[k]+'.',1600);auChime('deny');return;}issueCmd({c:'hg',n:+p[1]});}
});
$('bgo').addEventListener('click',function(){if(pendingBuild){var t=pendingBuild;clearPending();startPlace(t);refreshPanel();}});
function visRow(id){return Array.prototype.filter.call($(id).querySelectorAll('button.b'),function(b){return b.style.display!=='none';});}
var lastHK='';
function hotkeyLabels(){
  var i,t=visRow('trainRow'),b=$('buildRow').style.display==='none'?[]:visRow('buildRow');
  var sig=t.map(function(x){return x.dataset.type;}).join()+'|'+b.length;if(sig===lastHK)return;lastHK=sig;
  $('trainRow').querySelectorAll('.hk').forEach(function(h){h.textContent='';});$('buildRow').querySelectorAll('.hk').forEach(function(h){h.textContent='';});
  for(i=0;i<t.length&&i<TKL.length;i++)t[i].querySelector('.hk').textContent=TKL[i];
  for(i=0;i<b.length&&i<BKL.length;i++)b[i].querySelector('.hk').textContent=BKL[i];
}
function cycleSub(){
  var cur=selection.filter(function(x){return !x.dead;});
  if(!subAll||subAll.length<cur.length){subAll=cur.slice();subI=-1;}
  var ts=[];subAll.forEach(function(x){if(ts.indexOf(x.type)<0)ts.push(x.type);});
  if(ts.length<2)return;
  subI++;if(subI>=ts.length)subI=-1;
  selection=subI<0?subAll.filter(function(x){return !x.dead;}):subAll.filter(function(x){return x.type===ts[subI]&&!x.dead;});
  var keep=subAll,ki=subI;refreshPanel();subAll=keep;subI=ki;
  msg(subI<0?'Vybrány všechny typy':'Podskupina: '+DEF[ts[subI]].name,1200);
}
function fsDeny(){msg('Celá obrazovka tady není povolená (hra běží v náhledu). Otevři offline verzi nebo GitHub stránku samostatně.',4500);}
function toggleFS(){
  var el=document.documentElement,d=document;
  if(!d.fullscreenElement&&!d.webkitFullscreenElement){
    var rq=el.requestFullscreen||el.webkitRequestFullscreen;
    if(!rq||d.fullscreenEnabled===false){fsDeny();return;}
    try{var pr=rq.call(el);if(pr&&pr.catch)pr.catch(fsDeny);}catch(_){fsDeny();}
  }else{(d.exitFullscreen||d.webkitExitFullscreen||function(){}).call(d);}
}
['fullscreenchange','webkitfullscreenchange'].forEach(function(ev){document.addEventListener(ev,function(){var on=!!(document.fullscreenElement||document.webkitFullscreenElement);$('fsbtn').className='tb'+(on?' on':'');});});
var helpOn=false;
function toggleHelp(){helpOn=!helpOn;$('help').className=helpOn?'on':'';}
var lastGrpStr='';
function grpUI(){
  var s=[],h='';
  Object.keys(GRP).forEach(function(k){var n=0;GRP[k].forEach(function(id){for(var i=0;i<ents.length;i++){if(ents[i].id===id&&!ents[i].dead){n++;break;}}});if(n){s.push(k+':'+n);h+='<button data-g="'+k+'">'+k+' · '+n+'</button>';}});
  var str=s.join(',');if(str!==lastGrpStr){lastGrpStr=str;$('grpbar').innerHTML=h;}
}
$('grpbar').addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;recallGroup(b.dataset.g,false);});
function recallGroup(gn,center){
  var gi=GRP[gn];if(!gi||!gi.length)return;
  var gl=ents.filter(function(x){return !x.dead&&gi.indexOf(x.id)>=0;});
  if(!gl.length)return;
  if(center){var cx=0,cz=0;gl.forEach(function(x){cx+=x.x;cz+=x.z;});cam.x=cx/gl.length;cam.z=cz/gl.length+30;}
  setSel(gl);
}
cv.addEventListener('dblclick',function(e){
  if(state!=='play')return;
  var p=pickEntity(e.clientX,e.clientY,function(x){return x.team===ME&&!x.b;});if(!p)return;
  var same=ents.filter(function(x){if(x.dead||x.team!==ME||x.b||x.type!==p.type)return false;var s=toScreen(x.x,eH(x)+1,x.z);return s.z<1&&s.x>0&&s.x<innerWidth&&s.y>0&&s.y<innerHeight;});
  setSel(same);
});
var EDX=-1,EDY=-1;
window.addEventListener('pointermove',function(e){mouseIn=true;EDX=e.clientX;EDY=e.clientY;if(e.target===cv){mouse.x=e.clientX;mouse.y=e.clientY;}});
document.addEventListener('mouseleave',function(){mouseIn=false;});
$('fsbtn').addEventListener('click',toggleFS);
$('voicebtn').addEventListener('click',function(){voiceOn=!voiceOn;this.className='tb'+(voiceOn?' on':'');try{if(!voiceOn)speechSynthesis.cancel();}catch(_){}});
$('helpbtn').addEventListener('click',toggleHelp);
$('help').addEventListener('click',function(e){if(e.target.id==='help'||e.target.id==='helpx')toggleHelp();});
$('edgebtn').addEventListener('click',function(){edgeOn=!edgeOn;this.className='tb'+(edgeOn?' on':'');});
// ---------- HUD ----------
var lastPw='',lastWxI='',lastWat=-1,lastFue=-1;
function hudPW(){
  var p=PW[ME],s=Math.round(p.use)+' / '+Math.round(p.sup);
  if(s!==lastPw){lastPw=s;$('pwv').textContent=s;$('pwbox').className='hi pw'+(p.k<1?' low':'');}
}
function updateAct(){
  var own=selection.filter(function(e){return e.team===ME&&!e.dead;});
  document.querySelectorAll('#actRow button').forEach(function(b){
    var id=b.dataset.id;
    if(id==='nuke'||id==='salvo'){
      var best=0,rd=false;own.forEach(function(e){if(e.type!=='silo'||e.prog<1)return;var c=id==='nuke'?e.cdN:e.cdS;if(c<=0)rd=true;else if(!best||c<best)best=c;});
      b.disabled=!rd;b.querySelector('.co').textContent=rd?(id==='nuke'?'G':'T'):Math.ceil(best)+' s';
    }
  });
}
function g6Reset(){
  heroReset();
  MIS.forEach(function(m){scene.remove(m.mesh);if(m.ring)scene.remove(m.ring);});MIS=[];RADS=[];CLOUDS=[];
  aim=null;if(AIMR)AIMR.visible=false;cmdMode=null;if(cv)cv.style.cursor='';pendingBuild=null;subAll=null;subI=-1;
  FLOODY=-999;floodT=0;floodMsg=false;lastPw='';lastGrpStr='';lastHK='';
}
function game6Frame(rdt){
  rainFrame(rdt);floodFrame(rdt);wormVisFrame(rdt*speed);
  hAimFrame();heroUI();bubFrame();
  aimFrame();hudPW();updateAct();grpUI();hotkeyLabels();
}
function aiSilo(mine){
  var s=mine.filter(function(e){return e.type==='silo'&&e.prog>=1;});if(!s.length)return;
  var pl=ents.filter(function(e){return !e.dead&&e.team!==AIT&&!e.osm&&e.team!==NEUT&&(e.b||!e.def.air);});if(!pl.length)return;
  s.forEach(function(e){
    var kind=siloReady(e,'nuke')?'nuke':(siloReady(e,'salvo')?'salvo':null);if(!kind)return;
    var R=kind==='nuke'?NUKE_R*.7:SALVO_R*.8,best=null,bs=0;
    var own=mine.filter(function(m){return !m.dead;});
    pl.forEach(function(a){var sc=0;pl.forEach(function(b){if(Math.hypot(a.x-b.x,a.z-b.z)<R)sc+=b.b?3:1;});if(a.type==='hq')sc+=10;if(own.some(function(m){return Math.hypot(a.x-m.x,a.z-m.z)<(kind==='nuke'?NUKE_R:SALVO_R)+30;}))sc=0;if(sc>bs){bs=sc;best=a;}});
    if(best&&bs>=(kind==='nuke'?14:5))fireSilo(kind,e,best.x,best.z);
  });
}

var WOX=0,WOZ=0,BOOT={};
var WINS={klasik:['Klasický – Modřany a Točná',0,0],zbraslav:['Zbraslav a Točná',-1100,900],chuchle:['Chuchle a Modřany',-1200,-1300],libus:['Libuš a Písnice',1500,-1200],brezany:['Dolní Břežany a Točná',1500,1500]};
if(MAP2.on)Object.keys(MAP2PL).forEach(function(k){WINS[k]=MAP2PL[k];});else document.querySelectorAll('#win .v2o').forEach(function(o){o.remove();});   // místa mimo starou mapu jen v beta2
// výsek z položky WINS (staré souřadnice nebo svět W2, winXZ) omezený na data (winClamp)
function winOf(w,hw){var c=winXZ(w);return winClamp(c[0],c[1],hw);}
function randWin(hw){if(MAP2.on){var ap=winXZ([0,268,173]),R=hw-500;return winClamp(ap[0]+(Math.random()*2-1)*R,ap[1]+(Math.random()*2-1)*R,hw);}   // beta2: náhodně kolem letiště Točná
  var ax=268,az=173,M=hw-500,L=4000-hw;var x0=Math.max(-L,ax-M),x1=Math.min(L,ax+M),z0=Math.max(-L,az-M),z1=Math.min(L,az+M);return [Math.round((x0+Math.random()*(x1-x0))/10)*10,Math.round((z0+Math.random()*(z1-z0))/10)*10,hw];}
function readBoot(){try{var m=/boot=([^&]+)/.exec(location.hash);if(m)BOOT=JSON.parse(decodeURIComponent(m[1]));if(!BOOT||typeof BOOT!=='object'||Array.isArray(BOOT))BOOT={};if(BOOT.load!==undefined&&BOOT.load!=='pp_save'&&BOOT.load!=='pp_auto')delete BOOT.load;}catch(_){BOOT={};}}
function cropMap(d,cx,cz,HW){
  HW=HW||2000;if(d.half<=HW)return d;
  var G=d.grid,n8=d.n,c0=Math.round((cx+d.half-HW)/G),r0=Math.round((cz+d.half-HW)/G);
  c0=Math.max(0,Math.min(n8-1-2*HW/G,c0));r0=Math.max(0,Math.min(n8-1-2*HW/G,r0));
  WOX=-d.half+HW+c0*G;WOZ=-d.half+HW+r0*G;
  var bin=atob(d.hd||d.h),i,all;
  if(d.hd){all=new Float32Array(n8*n8);var p=0;for(var rr=0;rr<n8;rr++){var v=bin.charCodeAt(p)|(bin.charCodeAt(p+1)<<8);p+=2;all[rr*n8]=v/10+150;
      for(var cc=1;cc<n8;cc++){var by=bin.charCodeAt(p++);if(by===128){v=bin.charCodeAt(p)|(bin.charCodeAt(p+1)<<8);p+=2;}else v+=(by>127?by-256:by);all[rr*n8+cc]=v/10+150;}}}
  else{var u8=new Uint8Array(bin.length);for(i=0;i<bin.length;i++)u8[i]=bin.charCodeAt(i);var a16=new Uint16Array(u8.buffer);all=new Float32Array(a16.length);for(i=0;i<a16.length;i++)all[i]=a16[i]/50+150;}
  var n=Math.round(2*HW/G)+1,hU=new Float32Array(n*n);
  for(var r=0;r<n;r++)for(var c=0;c<n;c++)hU[r*n+c]=all[(r0+r)*n8+(c0+c)];
  function sh(a,res,mg){var dx=Math.round(WOX/res),dz=Math.round(WOZ/res),o=new Array(a.length),L=(HW+mg)/res,x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;
    for(var k=0;k<a.length;k+=2){var x=a[k]-dx,z=a[k+1]-dz;o[k]=x;o[k+1]=z;if(x<x0)x0=x;if(x>x1)x1=x;if(z<z0)z0=z;if(z>z1)z1=z;}return (x1>-L&&x0<L&&z1>-L&&z0<L)?o:null;}
  var out={half:HW,grid:G,n:n,hF:hU,b:[],r:[],a:[],w:[],rl:[],l:[]};
  d.b.forEach(function(b){var p=sh(b[2],.5,30);if(p)out.b.push([b[0],b[1],p,b[3]]);});
  d.r.forEach(function(r){var p=sh(r[2],1,80);if(p)out.r.push([r[0],r[1],p]);});
  d.a.forEach(function(a){var rs=[],ok=false;for(var k=1;k<a.length;k++){var p=sh(a[k],1,300);if(p)ok=true;rs.push(p||a[k].map(function(v,ii){return v-(ii%2?WOZ:WOX);}));}if(ok)out.a.push([a[0]].concat(rs));});
  d.w.forEach(function(w){var p=sh(w[1],1,80);if(p)out.w.push([w[0],p]);});
  d.rl.forEach(function(w){var p=sh(w[1],1,80);if(p)out.rl.push([w[0],p]);});
  d.l.forEach(function(l){var x=l[1]-WOX,z=l[2]-WOZ;if(Math.abs(x)<HW-20&&Math.abs(z)<HW-20)out.l.push([l[0],x,z,l[3]]);});
  return out;
}
function wantHW(){var mis=+($('mis')||{value:0}).value,nen=+($('nen')||{value:1}).value;return (!mis&&nen===2)?3000:2000;}
function wantWin(){var v=($('win')||{value:'klasik'}).value,mis=+($('mis')||{value:0}).value,hw=wantHW();if(mis)v='klasik';if(v==='nahodny')return randWin(hw);if((v==='vlastni'||v==='mapa')&&hw===HALF)return [WOX,WOZ,hw];if(v==='mapa'&&MAP2.on)return winClamp(WOX,WOZ,hw);return winOf(WINS[v]||WINS.klasik,hw);}
function rebootTo(win,extra){
  var b={win:win,fac:menuFac,mis:$('mis').value,nen:($('nen')||{value:1}).value,diff:diff,ws:($('win')||{value:'klasik'}).value};for(var k in extra)b[k]=extra[k];
  $('go').disabled=true;$('go').textContent='Připravuji výsek mapy…';MREADY=false;$('modal').className='';document.body.classList.add('inmenu');menuBtns();
  location.hash='boot='+encodeURIComponent(JSON.stringify(b));location.reload();
}
function sameWin(w){return Math.abs(w[0]-WOX)<11&&Math.abs(w[1]-WOZ)<11&&(w[2]||2000)===HALF;}
window.__ppLoaded.push('90-vizual-hud');
