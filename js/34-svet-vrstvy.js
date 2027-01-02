'use strict';
// Pražská poušť (beta2) – jádro hry, část 34-svet-vrstvy: vrstvy OSM a stromy v režimu „Mapa Prahy“ (vrstvy W2 po dlaždicích L1).
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// OSM (data/osm, PVT1, ODbL): plochy a voda jako rastr do terénu (přehled 20 m/px vždy, detail 2,5 m/px blízko; W2LU_GLSL v 32-svet),
//   silnice/tratě/potoky jako pásy na terénu (výška z dlaždic terénu ve workeru, posun hloubky ke kameře místo polygonOffset, bez zápisu hloubky,
//   pořadí z dat = hlavní a mosty navrch), mosty zvlášť (mostovka lineárně mezi konci řetězce, boky, zábradlí, pilíře), vodní plochy s hladinou
//   z terénu uvnitř polygonu (řeky po pásech 64 m), OSM budovy navíc jako jednoduché bloky. Tunely se nekreslí.
// Stromy (data/trees: IPR CC BY a OSM ODbL v oddělených souborech, spojují se až v paměti workeru) + procedurální výplň lesů a křovin z OSM ploch
//   (semínko = dlaždice a buňka). Instancování: na dlaždici 4 druhy (listnatý, jehličnatý, ovocný, keř) blízko, dál jeden zjednodušený tvar, nejdál nic.
// Vzor pásu silnice a tratě (sdílí Mapa Prahy, rfs níže, a bitva, js/44-silnice): barva podle třídy OSM, povrchu, pruhů a jednosměrky, čáry (síla lk),
// koleje. Vstupy: cl třída, lanes, surf, ow, hw polovina šířky, ac vzdálenost od osy, de od kraje, s délka, fw šířka filtru, mf útlum drobností, dn šum,
// sand barva písku, wxz světová poloha; a = krytí (inout).
var W2RD_GLSL=['float rdLn(float x,float w,float fw){return 1.0-smoothstep(w-fw,w+fw,x);}',
  'vec3 rdRoad(float cl,float lanes,float surf,float ow,float hw,float ac,float de,float s,float fw,float mf,vec3 dn,vec3 sand,vec2 wxz,float lk,inout float a){',
  ' vec3 col;bool major=cl<5.5||cl==17.0;bool path=cl>=11.0&&cl<=16.0;',
  ' if(cl==10.0||cl==12.0||cl==15.0){col=vec3(0.34,0.31,0.27);col*=0.9+0.2*step(0.5,fract(wxz.x*1.4))*step(0.5,fract(wxz.y*1.4))*mf;}',   // dlažba pěší zóny, chodníky, cyklostezky
  ' else if(cl==11.0||cl==13.0||cl==16.0){col=sand*vec3(0.72,0.68,0.6);a=0.85;}',   // pěšiny a polní cesty: udusaný písek
  ' else if(cl==14.0){col=vec3(0.30,0.28,0.25)*(0.8+0.25*step(0.5,fract(s/0.35))*mf);}',   // schody
  ' else if(cl>=20.0){col=vec3(0.15,0.145,0.14);}',
  ' else col=major?vec3(0.075,0.072,0.068):cl<=8.0?vec3(0.11,0.104,0.095):vec3(0.14,0.13,0.118);',
  ' if(surf==3.0){col=vec3(0.20,0.18,0.155)*(0.85+0.3*fract(sin(dot(floor(wxz*5.0),vec2(12.9898,78.233)))*43758.5)*mf);}',   // kočičí hlavy
  ' else if(surf==4.0||surf==5.0){col=sand*vec3(0.66,0.6,0.52);}else if(surf==6.0){col=vec3(0.16,0.18,0.09);a=0.7;}',
  ' col=mix(col,sand*0.7,0.28*(1.0-smoothstep(0.0,1.3,de))+0.18*(dn.r-0.3));',   // navátý písek u krajů a skvrny
  ' if(!path&&cl<10.0&&hw>2.2){',
  '  float m=0.0;if(major||cl==4.0||cl==5.0)m=rdLn(abs(de-0.35),0.075,fw);',   // krajní čáry
  '  float lw=lanes>1.5?hw*2.0/lanes:0.0;',
  '  if(ow<0.5)m=max(m,rdLn(ac,0.07,fw)*(major?1.0:step(0.5,fract(s/9.0))));',   // osa: hlavní plná, ostatní přerušovaná
  '  if(lw>2.4&&major){float o=mod(ac+(ow<0.5?0.0:lw*0.5*mod(lanes,2.0)),lw);m=max(m,rdLn(min(o,lw-o),0.065,fw)*step(0.5,fract(s/12.0))*step(0.8,de));}',   // pruhy
  '  if(cl>=20.0)m=max(m,rdLn(ac,0.5,fw)*step(0.5,fract(s/30.0)));',
  '  col=mix(col,vec3(0.6,0.58,0.53),m*mf*lk);}',
  ' return col;}',
  'vec3 rdRail(float cl,float ac,float s,float mpp,float fw,float mf,vec3 dn,inout float a){',
  ' vec3 col;float gauge=0.7175,rl=rdLn(abs(ac-gauge),0.04,fw);',
  ' if(cl==32.0){col=vec3(0.13,0.12,0.11);a=0.5;}',   // tramvajový pás v ulici
  ' else{col=vec3(0.21,0.185,0.16)*(0.9+0.2*dn.g);float sl=step(0.55,fract(s/0.62))*step(ac,1.25)*mf;col=mix(col,vec3(0.12,0.09,0.065),sl*0.8);}',   // štěrkové lože a pražce
  ' float rf=smoothstep(0.08,0.5,mpp);col=mix(col,vec3(0.42,0.41,0.4),rl*(1.0-rf));a=max(a,rl*(1.0-rf));',
  ' if(cl==32.0)a=max(a*mix(1.0,0.6,rf),0.0);',
  ' return col;}'].join('\n');
var W2V=(function(){
  var BRJURL=new URL('data/bridges/bridges.json',location.href).href;
  var OSMB='data/osm/',TRB='data/trees/',api={},OSM=null,TRM=null,LO=null,LT=null,loading=null;
  var QO={low:{a:700,b:2000},mid:{a:1200,b:3000},high:{a:1800,b:4500}}[Q]||{a:1200,b:3000};
  var QT={low:{a:450,b:0,sh:0},mid:{a:800,b:2000,sh:700},high:{a:1300,b:3200,sh:1000}}[Q]||{a:800,b:2000,sh:700};
  function url(base,tx,tz,ext,sha){return new URL(base+'L1/'+tx+'_'+tz+'.'+ext+'?h='+String(sha||'').slice(0,12),location.href).href;}
  // ---------- materiály ----------
  var LIGHT='uniform vec3 uSunD;uniform vec3 uSunC;uniform vec3 uHemiS;uniform vec3 uHemiG;uniform vec3 uFogC;uniform vec2 uFog;uniform vec3 uSkyC;uniform sampler2D detTex;uniform float uTime;';
  var RVS=['attribute vec4 aR;uniform vec2 uBias;','varying vec3 vW;varying vec3 vN;varying vec4 vR;varying float vDepth;',
    'void main(){vec4 wp=modelMatrix*vec4(position,1.0);vW=wp.xyz;vN=normal;vR=aR;vec4 mv=modelViewMatrix*vec4(position,1.0);',
    ' float cl=mod(aR.w,64.0);float b=uBias.x+(cl>30.5&&cl<40.0?uBias.y:0.0);',   // posun hloubky ke kameře (obrazovková poloha se nemění): proti z-fightingu s terénem v hrubší LOD
    ' mv.xyz*=1.0-b;vDepth=-mv.z;gl_Position=projectionMatrix*mv;}'].join('\n');
  function rfs(opaque){return [LIGHT,W2SH_GLSL,W2CUT_GLSL,W2RD_GLSL,'varying vec3 vW;varying vec3 vN;varying vec4 vR;varying float vDepth;',
    'void main(){W2CUT(vW.xz)',
    ' float cw=floor(vR.w+0.5),cl=mod(cw,64.0),lanes=mod(floor(cw/64.0),16.0),surf=mod(floor(cw/1024.0),16.0),ow=floor(cw/16384.0);',
    ' float hw=max(vR.z,0.01),ac=abs(vR.x)*hw,de=hw-ac,s=vR.y,mpp=max(length(fwidth(vW.xz)),0.02),fw=mpp*0.7;',
    ' vec3 n=normalize(vN);vec3 dn=texture2D(detTex,vW.xz/23.0).rgb;vec3 sand=vec3(0.64,0.535,0.39);',
    ' vec3 col=vec3(0.12,0.112,0.10);float a=1.0;float wet=0.0;float mf=1.0-smoothstep(0.18,0.7,mpp);',
    ' if(cl<29.5){col=rdRoad(cl,lanes,surf,ow,hw,ac,de,s,fw,mf,dn,sand,vW.xz,0.85,a);',
    ' }else if(cl<40.0){col=rdRail(cl,ac,s,mpp,fw,mf,dn,a);',
    ' }else if(cl>=50.0&&cl<60.0){',   // potoky
    '  vec3 V=normalize(cameraPosition-vW);float fr=0.04+0.96*pow(1.0-max(V.y,0.0),5.0);col=mix(vec3(0.02,0.045,0.05)*(uHemiS.g+uSunC.g*0.25)*3.0,uSkyC,fr*0.8);wet=1.0;',
    ' }else if(cl==60.0){col=vec3(0.36,0.345,0.315);}else if(cl==61.0){col=vec3(0.09,0.085,0.08);}',
    ' a*=smoothstep(0.0,max(mpp*0.9,0.12),de+(cl>=60.0?1.0:0.0));',
    opaque?' if(cl==32.0&&a<0.45)discard;':'',
    ' float nl=max(dot(n,uSunD),0.0);float shw=w2Sh(vW+(cl>=60.0?n*0.35:vec3(0.0)),n,nl);vec3 irr=uSunC*nl*shw+mix(uHemiG,uHemiS,0.5*n.y+0.5);',
    ' vec3 c=wet>0.5?col*(0.35+0.65*shw):col*irr*0.3183099;',
    ' c=w2FogH(c,uFogC,vW.y,vDepth);c=mix(c,uFogC,smoothstep(uFog.x,uFog.y,vDepth));',
    ' gl_FragColor=vec4(c,'+(opaque?'1.0':'a')+');',
    '#include <tonemapping_fragment>','#include <colorspace_fragment>','}'].join('\n');}
  var WVS0=['uniform vec2 uBias;varying vec3 vW;varying float vDepth;',
    'void main(){vec4 wp=modelMatrix*vec4(position,1.0);vW=wp.xyz;vec4 mv=modelViewMatrix*vec4(position,1.0);mv.xyz*=1.0-uBias.x;vDepth=-mv.z;gl_Position=projectionMatrix*mv;}'].join('\n');
  // vlastní tok: normála vodního vrcholu nese v xz směr toku (tangenta břehu, viz vector-worker), jezera ji mají nulovou
  var WVS=['uniform vec2 uBias;varying vec3 vW;varying float vDepth;varying vec3 vFl;',
    'void main(){vec4 wp=modelMatrix*vec4(position,1.0);vW=wp.xyz;vFl=normal;vec4 mv=modelViewMatrix*vec4(position,1.0);mv.xyz*=1.0-uBias.x;vDepth=-mv.z;gl_Position=projectionMatrix*mv;}'].join('\n');
  var WFS0=[LIGHT,W2SH_GLSL,W2CUT_GLSL,'varying vec3 vW;varying float vDepth;',
    'void main(){W2CUT(vW.xz)',
    ' float mpp=length(fwidth(vW.xz));float wk=1.0-smoothstep(0.2,1.2,mpp);float t=uTime;',
    ' vec3 d1=texture2D(detTex,vW.xz/41.0+vec2(t*0.011,t*0.006)).rgb,d2=texture2D(detTex,vW.xz/14.0-vec2(t*0.016,-t*0.010)).rgb;',
    ' vec3 n=normalize(vec3((d1.r+d2.g-1.0)*0.22*wk,1.0,(d1.g+d2.r-1.0)*0.22*wk));',   // vlny jen blízko (z dálky by zrnily)
    ' vec3 V=normalize(cameraPosition-vW);float fr=0.03+0.97*pow(1.0-max(dot(V,n),0.0),5.0);',
    ' float nl=max(dot(n,uSunD),0.0),sh=w2Sh(vW,vec3(0.0,1.0,0.0),nl);',
    ' vec3 deep=vec3(0.048,0.076,0.062)*(uHemiS.g+uSunC.g*0.25)*(0.85+0.3*d1.b);',
    ' vec3 c=mix(deep,uSkyC*(0.75+0.25*sh),fr*0.85);',
    ' vec3 hv=normalize(uSunD+V);c+=uSunC*pow(max(dot(n,hv),0.0),160.0)*0.18*sh;',   // odlesk slunce
    ' c=w2FogH(c,uFogC,vW.y,vDepth);c=mix(c,uFogC,smoothstep(uFog.x,uFog.y,vDepth));gl_FragColor=vec4(c,0.95);',
    '#include <tonemapping_fragment>','#include <colorspace_fragment>','}'].join('\n');
  // Voda v2 (mid/high): plynoucí normály ve směru toku, odraz oblohy (barvy z mlhy a nebe) a slunce, hloubka a pěna u břehu z rastru ploch (třída 40),
  // v noci teplé pruhy světel města (jen high). Břeh: pokrytí vodou kolem fragmentu z rastru OSM (uLuO/uLuD), jen zblízka (mpp < 1,8).
  var WFS=[LIGHT,W2LU_GLSL,W2SH_GLSL,W2CUT_GLSL,'uniform float uNk;varying vec3 vW;varying float vDepth;varying vec3 vFl;',
    'float wMask(vec2 xz){',   // 1 = voda v rastru ploch, 0 = souš; mimo rastr bráno jako voda (bez pěny)
    ' vec2 ou=(xz-uLuB.xy)/uLuB.zw;if(uLuK.x<0.5||ou.x<0.0||ou.y<0.0||ou.x>1.0||ou.y>1.0)return 1.0;',
    ' vec4 t=textureLod(uLuO,ou,0.0);vec2 tc=(xz-uLuB.xy)/1280.0;ivec2 ti=clamp(ivec2(floor(tc)),ivec2(0),ivec2(uLuK.zw)-1);vec2 ind=texelFetch(uLuI,ti,0).rg*255.0;',
    ' if(ind.r>0.5)t=textureLod(uLuD,vec3(fract(tc),ind.r-1.0),0.0);',
    ' float m=(t.b-t.r)/(t.r+t.g+t.b+0.0001);return smoothstep(0.1,0.24,m)*step(0.4,t.a);}',
    'void main(){W2CUT(vW.xz)',
    ' float mpp=length(fwidth(vW.xz));float wk=1.0-smoothstep(0.2,1.2,mpp),wk2=1.0-smoothstep(0.06,0.5,mpp);float t=uTime;',
    ' float fln=length(vFl.xz);vec2 dir=fln>0.03?vFl.xz/fln:vec2(0.0,-1.0);float fs=smoothstep(0.12,0.5,fln);',   // fs: tok jen v řekách, jezera jen líně driftují
    ' vec2 vel=mix(vec2(-0.45,-0.25),dir*1.25,fs);vec2 pp=vW.xz;float al=dot(pp,dir),ac=dot(pp,vec2(-dir.y,dir.x));',
    ' vec2 ps=mix(pp,dir*(al/1.9)+vec2(-dir.y,dir.x)*ac,fs);vec2 vs=vec2(dot(vel,dir)/1.9,dot(vel,vec2(-dir.y,dir.x)));vec2 vl=mix(vel,dir*vs.x+vec2(-dir.y,dir.x)*vs.y,fs);',
    ' vec3 d1=texture2D(detTex,(ps-vl*t)/41.0).rgb,d2=texture2D(detTex,(ps-vl*t*1.7)/14.0+vec2(0.37,0.11)).rgb;',
    ' float ax=(d1.r+d2.g-1.0)*0.26*wk,az=(d1.g+d2.r-1.0)*0.26*wk;',
    '#ifdef W2_WHI',
    ' vec3 d3=texture2D(detTex,(ps-vl*t*2.6)/5.3+vec2(0.61,0.23)).rgb;ax+=(d3.r-0.5)*0.14*wk2;az+=(d3.g-0.5)*0.14*wk2;',   // jemná zvlnění
    '#endif',
    ' vec3 n=normalize(vec3(ax,1.0,az));',
    ' vec3 V=normalize(cameraPosition-vW);vec3 R=reflect(-V,n);R.y=abs(R.y);float fr=0.025+0.975*pow(1.0-max(dot(V,n),0.0),5.0);',
    ' float nl=max(dot(n,uSunD),0.0),sh=w2Sh(vW,vec3(0.0,1.0,0.0),nl);',
    // břeh a hloubka
    ' float dp=1.0,foam=0.0;',
    '#ifdef W2_WMID',
    ' if(mpp<1.8){float fk=1.0-smoothstep(0.9,1.8,mpp);',
    '  float c1=(wMask(vW.xz+vec2(3.0,0.0))+wMask(vW.xz-vec2(3.0,0.0))+wMask(vW.xz+vec2(0.0,3.0))+wMask(vW.xz-vec2(0.0,3.0)))*0.25;',
    '#ifdef W2_WHI',
    '  float c2=(wMask(vW.xz+vec2(8.0,5.0))+wMask(vW.xz-vec2(8.0,5.0))+wMask(vW.xz+vec2(-5.0,8.0))+wMask(vW.xz-vec2(-5.0,8.0)))*0.25;',
    '  float c3=(wMask(vW.xz+vec2(1.3,1.3))+wMask(vW.xz-vec2(1.3,1.3))+wMask(vW.xz+vec2(1.3,-1.3))+wMask(vW.xz-vec2(1.3,-1.3)))*0.25;',
    '  dp=mix(1.0,0.35+0.65*c2,fk);foam=fk*clamp((1.0-c1)*1.15+(1.0-c3)*0.7+(1.0-c2)*0.2,0.0,1.0);',
    '#else',
    '  dp=mix(1.0,0.4+0.6*c1,fk);foam=fk*clamp((1.0-c1)*1.5,0.0,1.0);',
    '#endif',
    ' }',
    '#endif',
    ' float fnz=smoothstep(0.38,0.72,d2.b*0.55+d1.r*0.5+(d1.g-0.5)*0.35);foam=clamp(foam*(0.35+1.1*fnz)-0.12,0.0,1.0)*(0.55+0.45*fs);',
    // barvy: odraz oblohy z mlhy (obzor) a nebe (zenit), hloubkové zbarvení
    ' vec3 zen=mix(uSkyC,uSkyC+(uSkyC-uFogC)*1.3,0.5);float re=clamp(R.y,0.0,1.0);',
    ' vec3 sky=mix(uFogC,zen,smoothstep(0.02,0.55,re))*(0.72+0.28*sh);sky+=uSunC*pow(max(dot(R,uSunD),0.0),14.0)*0.01;',
    ' float L=uHemiS.g+uSunC.g*0.25;vec3 deep=mix(vec3(0.034,0.056,0.05),vec3(0.085,0.1,0.07),(1.0-dp)*0.9)*L*(0.85+0.3*d1.b);',
    ' vec3 c=mix(deep,sky,clamp(fr*0.9+0.02,0.0,1.0));',
    ' float sg=pow(max(dot(R,uSunD),0.0),240.0)*(0.5+1.4*smoothstep(0.55,0.85,d2.b+d1.g*0.35));c+=uSunC*(sg*0.32+pow(max(dot(R,uSunD),0.0),40.0)*0.012)*sh;',   // odlesk slunce: ostrý s jiskrami a široký lesk
    '#ifdef W2_WHI',
    ' if(uNk>0.02){vec2 cs=vec2(15.0);vec2 cid=floor(vW.xz/cs);vec2 hh=fract(sin(vec2(dot(cid,vec2(127.1,311.7)),dot(cid,vec2(269.5,183.3))))*43758.5453);',
    '  if(hh.x>0.3){vec2 lp=(cid+0.25+0.5*hh)*cs;vec2 vd=normalize(V.xz+vec2(0.0001));vec2 dd=vW.xz-lp;float along=dot(dd,vd),across=dot(dd,vec2(-vd.y,vd.x))+(d2.r-0.5)*2.4*wk;',
    '   float sk=exp(-across*across/(0.25+0.25*hh.y))*smoothstep(-1.0,1.5,along)*(1.0-smoothstep(4.0,14.0+8.0*hh.y,along))*(0.5+0.5*fnz)*mix(0.35,1.0,smoothstep(0.1,0.5,1.0-V.y));',
    '   c+=mix(vec3(1.0,0.62,0.28),vec3(0.75,0.85,1.0),step(0.82,hh.y))*sk*uNk*0.32*wk*(0.05+0.95*clamp((1.0-dp)*2.2,0.0,1.0));}}',   // lampy a okna města: teplé, občas studené pruhy ve směru pohledu
    '#endif',
    ' vec3 fc=vec3(0.86,0.88,0.87)*(uSunC*max(uSunD.y,0.0)*sh+mix(uHemiG,uHemiS,0.8))*0.3183;c=mix(c,fc,foam*0.85);',
    ' c=w2FogH(c,uFogC,vW.y,vDepth);c=mix(c,uFogC,smoothstep(uFog.x,uFog.y,vDepth));gl_FragColor=vec4(c,mix(0.95,0.78,(1.0-dp)*0.8*(1.0-foam))+foam*0.05);',
    '#include <tonemapping_fragment>','#include <colorspace_fragment>','}'].join('\n');
  var TVS=['attribute vec4 aP;attribute vec4 aQ;attribute float aK;','varying vec3 vW;varying vec3 vN;varying vec3 vC;varying float vDepth;varying float vK;varying float vY;',
    'void main(){',
    ' float k=floor(aP.w/1000.0),h=aP.w-k*1000.0,r=aQ.a*6.2831853,c=cos(r),s=sin(r);vec3 p=position;',
    '#ifdef W2_SIMPLE',
    ' if(k>0.5&&k<1.5)p.xz*=0.62;else if(k>2.5){p.y*=0.8;p.xz*=1.5;}',
    '#endif',
    ' p.xz*=0.82+0.36*fract(aQ.a*7.13+aP.x*0.173);',
    ' vec3 q=vec3(c*p.x-s*p.z,p.y,s*p.x+c*p.z)*h+aP.xyz;',
    ' vN=vec3(c*normal.x-s*normal.z,normal.y,s*normal.x+c*normal.z);vC=aQ.rgb;vK=aK;vY=position.y;',
    ' vec4 wp=modelMatrix*vec4(q,1.0);vW=wp.xyz;vec4 mv=modelViewMatrix*vec4(q,1.0);vDepth=-mv.z;gl_Position=projectionMatrix*mv;}'].join('\n');
  var TFS=[LIGHT,W2SH_GLSL,W2CUT_GLSL,'varying vec3 vW;varying vec3 vN;varying vec3 vC;varying float vDepth;varying float vK;varying float vY;',
    'void main(){W2CUT(vW.xz)',
    ' vec3 n=normalize(vN);vec3 col=vK>0.5?pow(vC,vec3(2.2))*mix(0.62,1.08,smoothstep(0.25,0.95,vY)):vec3(0.085,0.062,0.042);',
    ' float nl=max(dot(n,uSunD)*0.75+0.25,0.0);vec3 irr=uSunC*nl*w2Sh(vW,n,nl)+mix(uHemiG,uHemiS,0.5*n.y+0.5);',
    ' vec3 c=col*irr*0.3183099;c=w2FogH(c,uFogC,vW.y,vDepth);c=mix(c,uFogC,smoothstep(uFog.x,uFog.y,vDepth));gl_FragColor=vec4(c,1.0);',
    '#include <tonemapping_fragment>','#include <colorspace_fragment>','}'].join('\n');
  var M={};
  function uni(extra){var U=W2.uniforms(),u={};['uSunD','uSunC','uHemiS','uHemiG','uFogC','uFog','uFogHK','uCloud','uSkyC','detTex','uTime','uShT','uShM','uShP','uCut','uLuO','uLuU','uLuI','uLuD','uLuB','uLuK'].forEach(function(k){u[k]=U[k];});for(var k in extra)u[k]=extra[k];return u;}
  function mats(){
    if(M.road)return;
    M.road=new THREE.ShaderMaterial({uniforms:uni({uBias:{value:new THREE.Vector2(.0024,.0003)}}),vertexShader:RVS,fragmentShader:rfs(false),transparent:true,depthWrite:false});
    M.bridge=new THREE.ShaderMaterial({uniforms:uni({uBias:{value:new THREE.Vector2(.00012,.0002)}}),vertexShader:RVS,fragmentShader:rfs(true)});
    var wdef={};if(Q==='high')wdef.W2_WHI='';if(Q!=='low')wdef.W2_WMID='';
    M.water=new THREE.ShaderMaterial({uniforms:uni({uBias:{value:new THREE.Vector2(.0022,0)},uNk:typeof NIGHTU!=='undefined'?NIGHTU:{value:0}}),vertexShader:Q==='low'?WVS0:WVS,fragmentShader:Q==='low'?WFS0:WFS,defines:wdef,transparent:true,depthWrite:false});
    M.tree=new THREE.ShaderMaterial({uniforms:uni({}),vertexShader:TVS,fragmentShader:TFS});
    M.treeS=new THREE.ShaderMaterial({uniforms:uni({}),vertexShader:TVS,fragmentShader:TFS,defines:{W2_SIMPLE:''}});
    M.treeSh=new THREE.ShaderMaterial({vertexShader:TVS,fragmentShader:'void main(){gl_FragColor=vec4(1.0);}'});
  }
  function geoOf(g,ar){
    var geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.BufferAttribute(g.pos,3));geo.setAttribute('normal',new THREE.BufferAttribute(g.nrm,3,true));
    if(ar)geo.setAttribute('aR',new THREE.BufferAttribute(g.ar,4));if(g.col)geo.setAttribute('aCol',new THREE.BufferAttribute(g.col,4,true));
    geo.setIndex(new THREE.BufferAttribute(g.idx,1));geo.boundingSphere=new THREE.Sphere(new THREE.Vector3(640,300,640),1500);
    geo.userData.tris=g.idx.length/3;geo.userData.bytes=g.pos.byteLength+g.nrm.byteLength+(g.ar?g.ar.byteLength:0)+(g.col?g.col.byteLength:0)+g.idx.byteLength;return geo;
  }
  function mesh(t,geo,mat,ro,cast){var m=new THREE.Mesh(geo,mat);m.position.set(t.x0,0,t.z0);m.matrixAutoUpdate=false;m.updateMatrix();m.frustumCulled=false;m.visible=false;m.renderOrder=ro||0;
    if(cast)m.userData.shMat=cast;W2.scene().add(m);return m;}
  function kill(m){if(m){W2.scene().remove(m);m.geometry.dispose();}}
  // ---------- OSM ----------
  function osmLev(d){return d<QO.a?2:(d<QO.b?1:0);}
  function osmLevB(d){return d<QO.a*.7?1:0;}   // okolí bitvy: silnice a voda blízko, dál jen rastr ploch
  function osmResult(t,m,l){
    W2.lu.put('ov',t.tx,t.tz,m.ov);
    if(l<1)return t.mem||0;
    if(m.det&&t.det<0)W2.lu.det(t,m.det);
    var o=t.o;if(o)osmKill(o);
    o=t.o={lev:l};var mem=m.det?512*512*4:0;
    if(m.roads){o.r=mesh(t,geoOf(m.roads,true),M.road,1);mem+=o.r.geometry.userData.bytes;}
    if(m.bridges){o.b=mesh(t,geoOf(m.bridges,true),M.bridge,0,W2B.shMat);mem+=o.b.geometry.userData.bytes;}
    if(m.water){o.w=mesh(t,geoOf(m.water,false),M.water,2);mem+=o.w.geometry.userData.bytes;}
    if(m.xb&&W2B.matSimple()){o.x=mesh(t,geoOf(m.xb,false),W2B.matSimple(),0,W2B.shMat);mem+=o.x.geometry.userData.bytes;}
    return mem;
  }
  function osmKill(o){kill(o.r);kill(o.b);kill(o.w);kill(o.x);o.r=o.b=o.w=o.x=null;}
  function osmShow(t,sl){
    var o=t.o;if(!o)return;
    var on=sl>=1;
    [o.r,o.b,o.w].forEach(function(m){if(m){m.visible=on;if(on){LO.calls++;LO.tris+=m.geometry.userData.tris;}}});
    if(o.x){o.x.visible=sl>=2;if(sl>=2){LO.calls++;LO.tris+=o.x.geometry.userData.tris;}}
    if(on&&t.d<QT.sh*1.6){if(o.b)W2.shCast(o.b);if(o.x&&sl>=2)W2.shCast(o.x);}
  }
  // ---------- stromy ----------
  var TG=null;
  function treeGeos(){
    if(TG)return TG;
    function prep(g,k){g=g.index?g.toNonIndexed():g;g.deleteAttribute('uv');g.computeVertexNormals();var n=g.attributes.position.count,a=new Float32Array(n).fill(k);g.setAttribute('aK',new THREE.BufferAttribute(a,1));return g;}
    function ico(r,y,sy,det,seed){var g=new THREE.IcosahedronGeometry(r,det),p=g.attributes.position;
      for(var i=0;i<p.count;i++){var x=p.getX(i),yy=p.getY(i),z=p.getZ(i),h=Math.sin(x*91.7+yy*53.3+z*17.1+seed)*43758.5;h-=Math.floor(h);var f=.86+.24*h;p.setXYZ(i,x*f,yy*f*sy+y,z*f);}return prep(g,1);}
    function trunk(r,h){var g=new THREE.CylinderGeometry(r*.7,r,h,4,1,true);g.translate(0,h/2,0);return prep(g,0);}
    function cone(r,y0,y1){var g=new THREE.ConeGeometry(r,y1-y0,7,1,true);g.translate(0,(y0+y1)/2,0);return prep(g,1);}
    // stejná silueta jako primitivy bitvy (40-budovy-prostredi buildTrees, ×1/10,5 a ×1/14,5): listnáč = nepravidelná koruna ze tří koulí, jehličnan = trojitý kužel
    function icoAt(r,x,y,z,seed){var g=ico(r,y,1,0,seed);g.translate(x,0,z);return g;}
    var dec=mergeGeometries([trunk(.035,.34),icoAt(.23,0,.65,0,1),icoAt(.18,.105,.77,.057,2),icoAt(.17,-.095,.6,-.076,3)]),con=mergeGeometries([trunk(.025,.26),cone(.22,.17,.655),cone(.165,.38,.83),cone(.1,.62,1.0)]);
    var fru=mergeGeometries([trunk(.045,.35),ico(.4,.56,.78,0,3)]),shr=ico(.5,.38,.72,0,5);
    var sim=new THREE.OctahedronGeometry(.32,0);sim.scale(1,1.25,1);sim.translate(0,.6,0);sim=prep(sim,1);
    TG={k:[dec,con,fru,shr],s:sim};return TG;
  }
  function inst(base,p,c,n){
    var g=new THREE.InstancedBufferGeometry();g.index=base.index;for(var k in base.attributes)g.setAttribute(k,base.attributes[k]);
    g.setAttribute('aP',new THREE.InstancedBufferAttribute(p,4));g.setAttribute('aQ',new THREE.InstancedBufferAttribute(c,4,true));g.instanceCount=n;
    g.boundingSphere=new THREE.Sphere(new THREE.Vector3(640,300,640),1500);g.userData.tris=n*base.attributes.position.count/3;return g;
  }
  function treeLev(d){return d<QT.a?2:(QT.b&&d<QT.b?1:-1);}
  function treeLevB(d){return d<QT.a*.35?2:-1;}   // okolí bitvy: stromy jen u kamery (rozpočet draw callů bitvy)
  function treeResult(t,m){
    var G=treeGeos(),o=t.o;if(o)treeKill(o);
    o=t.o={f:[],s:null,n:0};var mem=0,tot=0;
    m.kinds.forEach(function(K,k){if(!K.n)return;var p=new Float32Array(K.p);for(var i=0;i<K.n;i++)p[4*i+3]+=k*1000;   // druh do w (zjednodušená LOD)
      K.p2=p;tot+=K.n;var g=inst(G.k[k],p,K.c,K.n);o.f.push(mesh(t,g,M.tree,0,M.treeSh));mem+=K.n*20;});
    if(tot){var P=new Float32Array(tot*4),C=new Uint8Array(tot*4),off=0;
      m.kinds.forEach(function(K){if(!K.n)return;P.set(K.p2,off*4);C.set(K.c,off*4);off+=K.n;});
      o.s=mesh(t,inst(G.s,P,C,tot),M.treeS,0);mem+=tot*20;}
    o.n=tot;o.st={ipr:m.nIpr,osm:m.nOsm,fill:m.nFill};
    return mem+4096;
  }
  function treeKill(o){o.f.forEach(function(m){W2.scene().remove(m);m.geometry.dispose();});if(o.s){W2.scene().remove(o.s);o.s.geometry.dispose();}o.f=[];o.s=null;}
  function treeShow(t,sl){
    var o=t.o;if(!o)return;
    o.f.forEach(function(m){m.visible=sl>=2;if(sl>=2){LT.calls++;LT.tris+=m.geometry.userData.tris;if(t.d<QT.sh)W2.shCast(m);}});
    if(o.s){o.s.visible=sl===1;if(sl===1){LT.calls++;LT.tris+=o.s.geometry.userData.tris;}}
  }
  // ---------- zapojení ----------
  function setup(){
    if(loading)return loading;
    var j=function(u){return fetch(u).then(function(r){if(!r.ok)throw new Error(u+' HTTP '+r.status);return r.json();});};
    loading=Promise.all([j(OSMB+'manifest.json'),j(TRB+'manifest.json').catch(function(){return null;})]).then(function(a){
      OSM=a[0];TRM=a[1];if(OSM.format!=='PVT1')throw new Error('nepodporovaný manifest OSM');
      mats();
      var tiles={};OSM.tiles.forEach(function(t){tiles[t[0]+'_'+t[1]]={sha:t[3],f:t[4]};});
      LO=W2.addLayer({id:'osm',tiles:tiles,share:.25,ymax:60,margin:10,pre:500,w:1.1,attr:'Mapová data © přispěvatelé OpenStreetMap, ODbL; výšky mostů © IPR Praha, CC BY 4.0; DMR 5G © ČÚZK, CC BY 4.0',lev:osmLev,levB:osmLevB,
        msg:function(t,l){return {op:'osm',lev:l,url:url(OSMB,t.tx,t.tz,'pvt',t.meta.sha),ter:W2.terUrls(t.tx,t.tz),q:Q,brj:BRJURL};},   // brj: výšky mostů a ramp (data/bridges, worker)
        result:osmResult,show:osmShow,drop:function(t){if(t.o)osmKill(t.o);}});
      W2.uniforms().uRivK.value=0;   // provizorní Vltava podle výšky končí, vodu kreslí vrstva OSM
      if(TRM){
        var tt={},ipr={},osm={};
        TRM.sets.ipr.tiles.forEach(function(t){ipr[t[0]+'_'+t[1]]=t[3];tt[t[0]+'_'+t[1]]=1;});
        TRM.sets.osm.tiles.forEach(function(t){osm[t[0]+'_'+t[1]]=t[3];tt[t[0]+'_'+t[1]]=1;});
        for(var k in tiles)tt[k]=1;
        for(k in tt)tt[k]={ipr:ipr[k]||null,osm:osm[k]||null,areas:tiles[k]?tiles[k].sha:null};
        LT=W2.addLayer({id:'stromy',tiles:tt,share:.2,ymax:40,margin:15,pre:300,w:1.4,keepFar:false,
          attr:'Stromy: data base © IPR Praha, CC BY 4.0; © přispěvatelé OpenStreetMap, ODbL',lev:treeLev,levB:treeLevB,
          msg:function(t){var mm=t.meta,p=t.tx+'_'+t.tz;return {op:'trees',tx:t.tx,tz:t.tz,q:Q,ter:W2.terUrls(t.tx,t.tz),
            urls:[mm.ipr?url(TRB+'ipr/',t.tx,t.tz,'pvt',mm.ipr):null,mm.osm?url(TRB+'osm/',t.tx,t.tz,'pvt',mm.osm):null],osm:mm.areas?url(OSMB,t.tx,t.tz,'pvt',mm.areas):null,k:p};},
          result:treeResult,show:treeShow,drop:function(t){if(t.o)treeKill(t.o);}});
      }
      api.osm=LO;api.trees=LT;return true;
    }).catch(function(e){console.warn('W2 vrstvy: OSM/stromy se nenačetly:',String(e&&e.message||e));loading=null;});
    return loading;
  }
  api.setup=setup;api.QO=QO;api.QT=QT;
  W2.hooks.enter.push(function(){setup();});W2.hooks.battle.push(function(){setup();});
  return api;
})();
window.__w2v=W2V;
window.__ppLoaded.push('34-svet-vrstvy');
