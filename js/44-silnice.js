'use strict';
// Pražská poušť (beta2) – jádro hry, část 44-silnice: silnice, chodníky a tratě v bitvě jako skutečné pásy (v13.13, etapa 1 plánu TOP TIER vzhled).
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
//
// GEOMETRIE staví vector-worker (battleRoads v op 'battle', stejný styl pásu jako Mapa Prahy): vozovky (šířky tříd bitvy RW, sloupce po ≤ 4 m,
//   ať pás sleduje terén i napříč), chodníky s obrubníkem 0,13 m u hlavních a místních ulic v zástavbě (budova do 25 m od osy; přerušené na křižovatkách,
//   ne tam, kde OSM má chodník zvlášť), tratě a tramvaje. Vše jen z dat a hashů polohy, žádný Math.random ani SRND. Simulace ani navigace pásy nečtou.
// VÝŠKA: worker dává jen posun nad terénem; rdBuild ji doplní z VYKRESLENÉ sítě terénu (buildTerrainMesh: mřížka MAP2RS m, trojúhelníky jako PlaneGeometry),
//   ne z H (2 m), jinak by pás mezi vrcholy sítě zajížděl pod terén. + RDLIFT a posun hloubky ke kameře ve vertex shaderu (uRdB), bez zápisu hloubky.
//   Mosty přes vodu s mostovkou (r.nt, 39-mosty) a průchody budovou (r[1] = 2) se nekreslí: části pásu skryje index prvku (r.ri / r.li z m2Assemble).
// KRESLENÍ: dlaždice ≈ 1 km (ořez pohledem), průhledné (měkké a rozežrané okraje pískem), renderOrder −1 = před otisky a stopami.
//   Materiál: MeshStandardMaterial (mid/high; high navíc reliéf kočičích hlav, spár a prasklin) s fogPatch (mlha války, mraky), barva ze sdíleného
//   vzoru W2RD_GLSL (34-svet-vrstvy) + bitevní vrstva: kočičí hlavy do oblouků, praskliny a záplaty asfaltu, vybledlé čáry, přechody, navátý písek
//   (šum ve světových souřadnicích protažený po větru, silnější na menších ulicích), dlažba chodníků (dlaždice, pražská mozaika v centru, asfalt).
// LOW (mobily): nic navíc (jen podklad groundCanvas jako dřív), viz RDLOW.
// Ladění: window.__roads() (počty), window.__noRoads = true před načtením (bez pásů, pro A/B a test stateHash).
var RDS={on:false,meshes:[],mat:null,nv:0,tris:0,parts:0,tiles:0,ms:0,wms:0,sw:0,swLen:0,why:'',attrs:null};
var RDLIFT=.05,RDBIAS=.0004,RDLOW=false;
function rdWant(){   // pásy se staví: nová data (MAP2), worker je vyrobil, kvalita mid/high (low jen s RDLOW)
  if(window.__noRoads)return false;
  if(typeof MAP2==='undefined'||!MAP2.on||!MAP2.rd||!MAPD||!MAPD.v2)return false;
  return Q!=='low'||RDLOW||!!window.__rdLow;   // __rdLow: jen měření levné varianty na low (test beta2_silnice)
}
// ---------- výška a normála vykreslené sítě terénu (30-teren buildTerrainMesh) ----------
var RDT=null;
function rdTerInit(){var kk=MAPD.v2?Math.max(1,Math.round(MAP2RS/G)):1;RDT={kk:kk,S:kk*G,seg:Math.round((NG-1)/kk)};}
function rdHv(i,j){var T=RDT;i=i<0?0:(i>T.seg?T.seg:i);j=j<0?0:(j>T.seg?T.seg:j);return HT[j*T.kk*NG+i*T.kk];}
function rdMeshY(x,z){   // PlaneGeometry: buňka a=(i,j) b=(i,j+1) c=(i+1,j+1) d=(i+1,j), trojúhelníky abd a bcd (úhlopříčka b–d)
  var T=RDT,gx=(x+HALF)/T.S,gz=(z+HALF)/T.S,mx=T.seg-1e-6;gx=gx<0?0:(gx>mx?mx:gx);gz=gz<0?0:(gz>mx?mx:gz);
  var i=gx|0,j=gz|0,fx=gx-i,fz=gz-j;
  if(fx+fz<=1){var ha=rdHv(i,j);return ha+(rdHv(i+1,j)-ha)*fx+(rdHv(i,j+1)-ha)*fz;}
  var hc=rdHv(i+1,j+1);return hc+(rdHv(i,j+1)-hc)*(1-fx)+(rdHv(i+1,j)-hc)*(1-fz);
}
function rdVN(i,j,o){var S2=2*RDT.S;o[0]=(rdHv(i-1,j)-rdHv(i+1,j))/S2*1.7;o[1]=1;o[2]=(rdHv(i,j-1)-rdHv(i,j+1))/S2*1.7;}   // jako terén: xz normály × 1,7
var RDN=[[0,0,0],[0,0,0],[0,0,0],[0,0,0]];
function rdNorm(x,z,out){
  var T=RDT,gx=(x+HALF)/T.S,gz=(z+HALF)/T.S,mx=T.seg-1e-6;gx=gx<0?0:(gx>mx?mx:gx);gz=gz<0?0:(gz>mx?mx:gz);
  var i=gx|0,j=gz|0,fx=gx-i,fz=gz-j;rdVN(i,j,RDN[0]);rdVN(i+1,j,RDN[1]);rdVN(i,j+1,RDN[2]);rdVN(i+1,j+1,RDN[3]);
  for(var k=0;k<3;k++)out[k]=(RDN[0][k]*(1-fx)+RDN[1][k]*fx)*(1-fz)+(RDN[2][k]*(1-fx)+RDN[3][k]*fx)*fz;
  var l=Math.hypot(out[0],out[1],out[2])||1;out[0]/=l;out[1]/=l;out[2]/=l;
}
// ---------- materiál ----------
var RD_GLSL=['uniform sampler2D detTex;varying vec4 vR;varying float vJ;',
  'const vec3 RDSAND=vec3(0.50,0.43,0.31);',   // písek terénu (lineárně), tón podkladu bitvy
  'float rdH(vec2 p){vec3 q=fract(vec3(p.xyx)*0.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}',
  // navátý písek: protažené jazyky po větru (směr jako dunky v groundCanvas, atan2(0,6; 0,8)), skvrny a drobná zrnitost
  // detTex (30-teren makeDetailTex): r jemný, g střední, b hrubý šum; dlaždice textury se nesmí opakovat viditelně (různá měřítka, posuny)
  'float rdSandN(vec2 w){vec2 q=vec2(dot(w,vec2(0.8,0.6)),dot(w,vec2(-0.6,0.8)));',
  ' return texture2D(detTex,q*vec2(1.0/270.0,1.0/115.0)).b*0.52+texture2D(detTex,w/97.0+vec2(0.31,0.67)).g*0.3+texture2D(detTex,q*vec2(1.0/33.0,1.0/14.0)+vec2(0.5,0.13)).g*0.18;}',
  '#ifndef RD_LOW',
  'float rdVor(vec2 p){vec2 i=floor(p),f=fract(p);float d1=8.0,d2=8.0;',   // hrana Voroného buněk (praskliny asfaltu)
  ' for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec2 gg=vec2(float(x),float(y));vec2 o=vec2(rdH(i+gg),rdH(i+gg+17.31))*0.8+0.1;vec2 r=gg+o-f;float d=dot(r,r);if(d<d1){d2=d1;d1=d;}else if(d<d2)d2=d;}',
  ' return sqrt(d2)-sqrt(d1);}',
  '#endif'].join('\n');
// barva, krytí, drsnost a výška reliéfu pásu; vstupem vR (aR), vJ (vzdálenost k přechodu), vFogW (světové xz z fogPatch)
var RD_MAIN=['float rdRo=0.9;float rdHb=0.0;',
  '{vec4 R=vR;float cw=floor(R.w+0.5),cl=mod(cw,64.0),lanes=mod(floor(cw/64.0),16.0),surf=mod(floor(cw/1024.0),16.0),ow=floor(cw/16384.0);',
  ' vec2 wp=vFogW;float mpp=max(length(fwidth(wp)),0.02),fw=mpp*0.7,mf=1.0-smoothstep(0.18,0.7,mpp),mf2=1.0-smoothstep(0.03,0.16,mpp);',
  ' vec3 dn=texture2D(detTex,wp/23.0).rgb;float sd=rdSandN(wp);vec3 sandC=RDSAND*(0.9+0.2*dn.g);',
  ' float a=1.0;vec3 col=vec3(0.1);float amt=0.0;',
  ' if(cl<29.5){',
  '  float hw=max(R.z,0.01),ac=abs(R.x)*hw,de=hw-ac,s=R.y;',
  '  float lk=0.6*smoothstep(0.22,0.58,texture2D(detTex,vec2(s/41.0,R.x*0.37)+wp/173.0).g)*(1.0-smoothstep(0.42,0.66,sd));',   // vybledlé, místy odřené čáry, pod pískem nejsou
  '  col=rdRoad(cl,lanes,surf,ow,hw,ac,de,s,fw,mf,dn,sandC,wp,lk,a);',
  '  bool soft=cl==11.0||cl==13.0||cl==16.0||surf==4.0||surf==5.0||surf==6.0;',
  '  bool asph=!soft&&surf!=3.0&&cl!=10.0&&cl!=12.0&&cl!=14.0&&cl!=15.0&&cl<20.0;',
  '  if(surf==3.0&&!soft){',   // kočičí hlavy: řádky oblouků napříč ulicí (segmentové dláždění), kameny ~14 cm, spáry s pískem
  '   float u=R.x*hw,pu=mod(u+0.8,1.6)-0.8,v=s+0.38*(pu*pu)/0.64;vec2 cc=vec2(pu,v)/0.14;cc.x+=0.5*mod(floor(cc.y),2.0);',
  '   vec2 ci=floor(cc),cf=fract(cc)-0.5;float hs=rdH(ci+floor(u/1.6+0.5)*31.0);',
  '   float dm=max(abs(cf.x),abs(cf.y)),gap=smoothstep(0.34,0.47,dm+0.06*(hs-0.5));',
  '   vec3 st=vec3(0.19,0.175,0.155)*(0.78+0.42*hs)*vec3(1.0+0.08*(rdH(ci+7.0)-0.5),1.0,1.0-0.08*(rdH(ci+3.0)-0.5));',
  '   vec3 cm=vec3(0.205,0.186,0.16);col=mix(cm,mix(st,sandC*0.78,gap),mf2);',
  '   col*=1.0-0.18*rdLn(abs(pu),0.03,fw+0.02)*mf;',   // švy oblouků
  '   rdHb=(1.0-gap)*(0.014-0.02*dot(cf,cf))*mf2;rdRo=0.72;amt+=0.12*gap*mf2;}',
  '  if(asph){',
  '   float pt=texture2D(detTex,wp/9.0+vec2(0.2)).b;col*=0.93+0.16*smoothstep(0.38,0.74,pt);',   // odstín: opravy a vyjeté stopy
  '   float ps=floor(s/6.5),ph=rdH(vec2(ps,floor(R.x*1.5)+cl));if(ph<0.12&&de>0.6){vec2 pr=vec2(fract(s/6.5),fract(R.x*0.75+0.5));float inr=step(0.18,pr.x)*step(pr.x,0.82)*step(0.15,pr.y)*step(pr.y,0.85);col*=1.0-0.22*inr;}',   // záplaty
  '#ifndef RD_LOW',
  '   float cz=smoothstep(0.45,0.7,texture2D(detTex,wp/53.0+vec2(0.6,0.1)).b+(cl>=6.0?0.1:0.0));',   // síťové praskliny po skvrnách, víc na menších ulicích
  '   float cr=rdVor(wp*0.5+0.35*vec2(texture2D(detTex,wp/11.0).g,texture2D(detTex,wp/11.0+0.5).g));float ck=(1.0-smoothstep(0.0,0.03+fw*0.5,cr))*cz*mf*smoothstep(0.4,0.62,texture2D(detTex,wp/6.0+vec2(0.2,0.8)).g);',   // pokřivené, místy přerušené
  '   float lc=rdLn(abs(de-0.55-0.25*(texture2D(detTex,vec2(s/17.0,0.3)).g-0.5)),0.025,fw)*mf*step(2.5,hw);',   // podélná prasklina u kraje
  '   col=mix(col,col*0.5,clamp(ck+lc,0.0,1.0)*0.75);rdHb=-(ck+lc)*0.008;',
  '#endif',
  '   if(vJ>-3.4&&vJ<-0.6&&de>0.45&&cl<=8.0){float zb=rdLn(abs(fract(R.x*hw/1.1+0.25)-0.5),0.25,fw*0.9+0.02);col=mix(col,vec3(0.5,0.48,0.44),zb*0.7*(1.0-smoothstep(0.45,0.7,sd)));}',   // přechod pro chodce
  '   rdRo=0.9;}',
  // písek: prach přes všechno, u krajů (širší u širokých), jazyky napříč po větru; menší třídy víc
  '  float minor=cl>=11.0?0.55:(cl>=9.0?0.42:(cl>=6.0?0.28:(cl>=5.0?0.12:0.0)));',
  '  float ed=1.0-smoothstep(0.0,0.7+min(hw,6.0)*0.32,de-(sd-0.5)*1.6);',
  '  float dr=smoothstep(0.6-minor*0.42,0.84-minor*0.34,sd+0.1*(dn.b-0.5));',
  '  amt=clamp(max(amt,max(ed*0.9,dr))+0.05,0.0,1.0);',
  '  if(!soft){a*=smoothstep(0.0,max(mpp*0.9,0.12)+0.3,de+0.25-clamp((sd-0.45)*1.8,0.0,0.95));}',   // okraj rozežraný pískem
  '  else a*=smoothstep(0.0,max(mpp*0.9,0.12)+0.4,de-clamp((sd-0.5)*1.2,0.0,0.6));',
  ' }else if(cl<40.0){',   // tratě (sdílený vzor), štěrk zasypaný pískem, kolejnice ne
  '  float hw=max(R.z,0.01),ac=abs(R.x)*hw,de=hw-ac;col=rdRail(cl,ac,R.y,mpp,fw,mf,dn,a);',
  '  if(cl!=32.0){amt=smoothstep(0.55,0.85,sd)*0.75*(1.0-rdLn(abs(ac-0.7175),0.05,fw)*mf);a*=smoothstep(0.0,max(mpp*0.9,0.12)+0.3,de-clamp((sd-0.5)*1.4,0.0,0.7));}',
  '  rdRo=0.95;',
  ' }else if(cl==62.0){',   // chodník: obrubník (první 0,2 m), dlažba podle varianty, písek k domům a po skvrnách
  '  float vv=mod(floor(cw/64.0),16.0),vr=mod(vv,4.0);bool fl=vv>3.5;',   // fl: samostatný chodník z OSM (plochý pás, aR.x −1..1, bez obrubníku)
  '  float sw=fl?2.0*max(R.z,0.3)+0.25:max(R.z,0.5),ua=fl?R.x*0.5+0.5:clamp(R.x,0.0,1.0),acr=fl?0.25+ua*(sw-0.25):ua*sw,s=R.y;vec2 q=vec2(s,acr);',
  '  if(fl)a*=smoothstep(0.0,max(mpp*0.9,0.1)+0.1,(1.0-abs(R.x))*(sw-0.25)*0.5);',
  '  if(acr<0.2){float jn=rdLn(abs(fract(s/0.9)-0.5)*0.9,0.43,fw+0.01);col=vec3(0.33,0.32,0.30)*(0.88+0.2*rdH(vec2(floor(s/0.9),3.0)))*(1.0-0.35*(1.0-jn)*mf2);col*=1.0-0.3*rdLn(0.2-acr,0.02,fw)*mf;rdHb=0.004*(1.0-smoothstep(0.14,0.2,acr));rdRo=0.75;}',
  '  else if(vr==1.0){',   // pražská mozaika: drobné kostky, tmavý vzor kosočtverců
  '   vec2 cc=q/0.1,ci=floor(cc),cf=fract(cc)-0.5;float hs=rdH(ci);vec2 pp=vec2(mod(s,1.8)-0.9,(acr-0.2)-(sw-0.2)*0.5);float dia=abs(pp.x)+abs(pp.y);',
  '   float pat=step(fract(dia/0.42),0.36)*step(dia,0.8);vec3 lt=vec3(0.42,0.40,0.36),dk=vec3(0.085,0.085,0.09);',
  '   vec3 st=mix(lt,dk,pat)*(0.86+0.24*hs);float gp=smoothstep(0.32,0.48,max(abs(cf.x),abs(cf.y)));',
  '   col=mix(mix(lt,dk,pat*0.9),mix(st,sandC*0.7,gp),mf2);rdHb=(1.0-gp)*0.004*mf2;rdRo=0.8;}',
  '  else if(vr==2.0){col=vec3(0.135,0.128,0.118)*(0.92+0.16*dn.r);rdRo=0.9;}',   // asfaltový chodník (sídliště)
  '  else{vec2 t=q/vec2(0.3,0.3);vec2 ti=floor(t),tf=fract(t);float hs=rdH(ti+5.0);float jn=min(min(tf.x,1.0-tf.x),min(tf.y,1.0-tf.y));float gp=1.0-smoothstep(0.02,0.07+fw*1.5,jn);',   // betonové dlaždice 30 cm
  '   col=vec3(0.30,0.285,0.26)*(0.9+0.16*hs);col=mix(vec3(0.29,0.275,0.25),mix(col,sandC*0.72,gp*0.8),mf2);rdHb=-gp*0.003*mf2;rdRo=0.85;}',
  '  amt=clamp(smoothstep(0.5,1.0,fl?abs(R.x):ua)*0.55*(0.5+sd)+smoothstep(0.62,0.86,sd)*0.8,0.0,1.0)*step(0.2,acr)+0.06;',
  ' }else{col=R.x<0.5?vec3(0.30,0.29,0.27):vec3(0.2,0.18,0.15);rdRo=0.8;}',   // obrubník (svislá plocha) / vnější hrana a čela chodníku
  ' float rp=sin(dot(wp,vec2(0.8,0.6))*7.0+dn.r*5.0+dn.g*3.0)*0.5+0.5;',   // vlnky v písku (kolmo na vítr), jen zblízka
  ' col=mix(col,sandC*(0.93+0.1*rp*mf),amt);rdRo=mix(rdRo,1.0,amt);rdHb*=1.0-amt;',
  '#ifdef RD_DBG',   // ladění (window.__rdDbg před načtením): vozovka červeně, tratě žlutě, dlažba chodníku zeleně, obrubník a hrany modře
  ' col=cl<29.5?vec3(0.5,0.02,0.02):(cl<40.0?vec3(0.5,0.5,0.0):(cl==62.0?vec3(0.02,0.5,0.02):vec3(0.02,0.02,0.6)));a=1.0;',
  '#endif',
  ' diffuseColor.rgb=col;diffuseColor.a*=a;}'].join('\n');
function rdMaterial(){
  if(!DET)DET=makeDetailTex();
  var lo=Q==='low',hi=Q==='high';
  var mat=lo?new THREE.MeshLambertMaterial({transparent:true,depthWrite:false}):new THREE.MeshStandardMaterial({roughness:.9,metalness:0,transparent:true,depthWrite:false});
  mat.polygonOffset=true;mat.polygonOffsetFactor=-1;mat.polygonOffsetUnits=-2;
  fogPatch(mat,false);var prev=mat.onBeforeCompile,U={value:RDBIAS};
  mat.onBeforeCompile=function(sh){
    prev(sh);sh.uniforms.detTex={value:DET};sh.uniforms.uRdB=U;
    sh.vertexShader='attribute vec4 aR;attribute float aJ;varying vec4 vR;varying float vJ;uniform float uRdB;\n'+sh.vertexShader;
    sh.vertexShader=chunkIns(sh.vertexShader,'begin_vertex','vR=aR;vJ=aJ;');
    sh.vertexShader=chunkIns(sh.vertexShader,'project_vertex','mvPosition.xyz*=1.0-uRdB;gl_Position=projectionMatrix*mvPosition;');   // posun hloubky ke kameře (poloha na obrazovce stejná)
    sh.fragmentShader=(lo?'#define RD_LOW\n':'')+(window.__rdDbg?'#define RD_DBG\n':'')+RD_GLSL+'\n'+W2RD_GLSL+'\n'+sh.fragmentShader;
    sh.fragmentShader=chunkIns(sh.fragmentShader,'color_fragment',RD_MAIN);
    if(!lo)sh.fragmentShader=chunkIns(sh.fragmentShader,'roughnessmap_fragment','roughnessFactor=rdRo;');
    if(hi)sh.fragmentShader=chunkIns(sh.fragmentShader,'normal_fragment_maps',   // reliéf z výšky rdHb (jako bumpmap: derivace polohy a výšky)
      '{vec3 dpx=dFdx(-vViewPosition),dpy=dFdy(-vViewPosition);vec2 dh=vec2(dFdx(rdHb),dFdy(rdHb));vec3 r1=cross(dpy,normal),r2=cross(normal,dpx);float det=dot(dpx,r1);vec3 gr=sign(det)*(dh.x*r1+dh.y*r2);normal=normalize(abs(det)*normal-gr);}');
  };
  mat.customProgramCacheKey=function(){return 'rd-'+Q;};
  return mat;
}
// ---------- dlažba modelů dominant (náměstí, stadiony): vodorovné plochy modelu těsně nad terénem → maska 2 m, pásy tam nekreslit ----------
function rdLmMask(){
  var lm=MAP2.lm;if(!lm||!lm.list||!lm.list.length)return null;
  var S=2,N=Math.ceil(2*HALF/S),M=null,cnt=0;
  lm.list.forEach(function(L){var g=L.g&&L.g.lod0;if(!g||!g.pos||!g.idx)return;
    var dx=L.o[0]-WOX,dy=L.o[1],dz=L.o[2]-WOZ,P=g.pos,Nr=g.nrm,I=g.idx;
    for(var t=0;t<I.length;t+=3){var a=I[t],b=I[t+1],c=I[t+2];
      if(Nr&&(Math.abs(Nr[3*a+1])<.9||Math.abs(Nr[3*b+1])<.9||Math.abs(Nr[3*c+1])<.9))continue;
      var ax=P[3*a]+dx,az=P[3*a+2]+dz,bx=P[3*b]+dx,bz=P[3*b+2]+dz,cx=P[3*c]+dx,cz=P[3*c+2]+dz,mx=(ax+bx+cx)/3,mz=(az+bz+cz)/3;
      if(Math.abs(mx)>HALF||Math.abs(mz)>HALF)continue;
      var my=(P[3*a+1]+P[3*b+1]+P[3*c+1])/3+dy;if(Math.abs(my-H(mx,mz))>1.2)continue;
      var d=(bz-cz)*(ax-cx)+(cx-bx)*(az-cz);if(Math.abs(d)<1e-6)continue;
      var i0=Math.max(0,Math.floor((Math.min(ax,bx,cx)+HALF)/S)),i1=Math.min(N-1,Math.floor((Math.max(ax,bx,cx)+HALF)/S)),j0=Math.max(0,Math.floor((Math.min(az,bz,cz)+HALF)/S)),j1=Math.min(N-1,Math.floor((Math.max(az,bz,cz)+HALF)/S));
      for(var j=j0;j<=j1;j++)for(var i=i0;i<=i1;i++){var px=-HALF+(i+.5)*S,pz=-HALF+(j+.5)*S,l1=((bz-cz)*(px-cx)+(cx-bx)*(pz-cz))/d,l2=((cz-az)*(px-cx)+(ax-cx)*(pz-cz))/d;
        if(l1>=-.05&&l2>=-.05&&l1+l2<=1.05){if(!M)M=new Uint8Array(N*N);if(!M[j*N+i]){M[j*N+i]=1;cnt++;}}}
    }});
  return M?{M:M,N:N,S:S,n:cnt}:null;
}
// ---------- stavba (init v 99-start, po brgInit: r.nt je známé) ----------
function rdDispose(){
  RDS.meshes.forEach(function(m){scene.remove(m);m.geometry.dispose();});RDS.meshes=[];
  if(RDS.mat){RDS.mat.dispose();RDS.mat=null;}RDS.on=false;RDS.attrs=null;
}
function rdBuild(){
  var R=MAP2.rd;if(R&&R.done)return;   // pásy už postavené (pole předaná GPU)
  rdDispose();RDS.why='';
  if(!rdWant()){RDS.why=window.__noRoads?'vypnuto':'kvalita/data';MAP2.rd=null;return;}
  if(!R||!R.nv){RDS.why='worker bez pásů';MAP2.rd=null;return;}
  var t0=performance.now();rdTerInit();
  var vis=new Uint8Array(R.nr+R.nl);
  MAPD.r.forEach(function(r){if(r.ri===undefined||r[1]===2||r.nt)return;vis[r.ri]=1;});
  (MAPD.rl||[]).forEach(function(r){if(r.li===undefined||r.nt)return;vis[R.nr+r.li]=1;});
  var P=R.pos,N=R.nrm,nv=R.nv,nn=[0,1,0],v;
  for(v=0;v<nv;v++){var x=P[3*v],z=P[3*v+2];P[3*v+1]+=rdMeshY(x,z)+RDLIFT;
    if(N[3*v+1]>100){rdNorm(x,z,nn);N[3*v]=Math.round(nn[0]*127);N[3*v+1]=Math.round(nn[1]*127);N[3*v+2]=Math.round(nn[2]*127);}}
  var aP=new THREE.BufferAttribute(P,3),aN=new THREE.BufferAttribute(N,3,true),aR=new THREE.BufferAttribute(R.ar,4),aJ=new THREE.BufferAttribute(R.jd,1);
  var Pt=R.parts,NT=R.nt,TL=[],k,np=Pt.length/6;
  for(k=0;k<np;k++){var ref=Pt[6*k];if(!vis[ref])continue;var t=Pt[6*k+5];(TL[t]||(TL[t]={p:[],n:0})).p.push(k);TL[t].n+=Pt[6*k+2]-Pt[6*k+1];}
  var mat=rdMaterial(),tris=0,nparts=0,LM=rdLmMask(),lmCut=0;
  for(var ti=0;ti<TL.length;ti++)(function(T,ti){if(!T||!T.n)return;
    var idx=new Uint32Array(T.n),o=0,bx0=1e9,by0=1e9,bz0=1e9,bx1=-1e9,by1=-1e9,bz1=-1e9;
    T.p.forEach(function(q){var i0=Pt[6*q+1],i1=Pt[6*q+2],I=R.idx;
      if(!LM)idx.set(I.subarray(i0,i1),o),o+=i1-i0;
      else for(var e=i0;e<i1;e+=3){var a=I[e],b=I[e+1],c=I[e+2],ci=Math.floor(((P[3*a]+P[3*b]+P[3*c])/3+HALF)/LM.S),cj=Math.floor(((P[3*a+2]+P[3*b+2]+P[3*c+2])/3+HALF)/LM.S);
        if(ci>=0&&cj>=0&&ci<LM.N&&cj<LM.N&&LM.M[cj*LM.N+ci]){lmCut++;continue;}idx[o++]=a;idx[o++]=b;idx[o++]=c;}
      for(var w=Pt[6*q+3];w<Pt[6*q+4];w++){var px=P[3*w],py=P[3*w+1],pz=P[3*w+2];if(px<bx0)bx0=px;if(px>bx1)bx1=px;if(py<by0)by0=py;if(py>by1)by1=py;if(pz<bz0)bz0=pz;if(pz>bz1)bz1=pz;}});
    if(!o)return;if(o<idx.length)idx=idx.slice(0,o);
    var g=new THREE.BufferGeometry();g.setAttribute('position',aP);g.setAttribute('normal',aN);g.setAttribute('aR',aR);g.setAttribute('aJ',aJ);g.setIndex(new THREE.BufferAttribute(idx,1));
    g.boundingBox=new THREE.Box3(new THREE.Vector3(bx0,by0,bz0),new THREE.Vector3(bx1,by1,bz1));g.boundingSphere=g.boundingBox.getBoundingSphere(new THREE.Sphere());
    var m=new THREE.Mesh(g,mat);m.name='silnice_'+ti;m.renderOrder=-1;m.receiveShadow=true;m.castShadow=false;m.matrixAutoUpdate=false;m.updateMatrix();
    scene.add(m);RDS.meshes.push(m);tris+=o/3;nparts+=T.p.length;})(TL[ti],ti);
  RDS.lmCells=LM?LM.n:0;RDS.lmCut=lmCut;
  RDS.mat=mat;RDS.on=RDS.meshes.length>0;RDS.nv=nv;RDS.tris=tris;RDS.parts=nparts;RDS.tiles=RDS.meshes.length;RDS.sw=R.sw;RDS.swLen=R.swLen;RDS.wms=R.ms;RDS.attrs=[aP,aN,aR,aJ];
  MAP2.rd={nv:nv,done:true};   // typovaná pole drží atributy, záznam workeru už není potřeba
  if(RDS.on)try{renderer.compile(RDS.meshes[0],camera,scene);}catch(e){console.warn('silnice: předkompilace shaderu selhala',e&&e.message);}
  RDS.ms=Math.round(performance.now()-t0);
}
window.__rdCost=function(){   // draw cally a trojúhelníky pásů v jednom snímku z aktuální kamery (jen hlavní průchod; stíny pásy nevrhají)
  var c=0,t=0;RDS.meshes.forEach(function(m){m.onAfterRender=function(){c++;t+=m.geometry.index.count/3;};});
  renderFrame();RDS.meshes.forEach(function(m){m.onAfterRender=function(){};});return {calls:c,tris:t};};
window.__roads=function(){return {lmCells:RDS.lmCells||0,lmCut:RDS.lmCut||0,on:RDS.on,nv:RDS.nv,tris:RDS.tris,parts:RDS.parts,tiles:RDS.tiles,sw:RDS.sw,swLen:RDS.swLen,ms:RDS.ms,wms:RDS.wms,why:RDS.why,
  vis:RDS.meshes.filter(function(m){return m.visible;}).length};};
window.__ppLoaded.push('44-silnice');
