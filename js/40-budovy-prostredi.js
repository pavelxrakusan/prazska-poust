'use strict';
// Pražská poušť (beta) – jádro hry, část 40-budovy-prostredi: budovy, zničitelné budovy, stromy, prostředí z glTF, podrost a skály, navigační mřížka.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ---------- budovy ----------
var BCOL={
  0:[[0xf1e6cf,0xe9dcc0,0xf3ecd8,0xe8d5a8,0xf4d98a,0xe8b88a,0xd9e2c0,0xcfe0ea,0xf2c9bd,0xf0d9b5]],
  1:[[0xe2ddd2,0xd8d3c6,0xe6dfcd,0xcfd4d2,0xe4d7bd]],
  2:[[0xb8b6ae,0xa9a9a2,0x9fa7ab,0xb4a28c,0xc2bcae]],
  3:[[0xa8a39a,0x9b968e,0xb0a690]],
  4:[[0xeee6d4,0xe0d6c0,0xdcd2bd]],
  5:[[0xf2eee4]],6:[[0xead592]]
};
var ROOFC=[0xa5482f,0x8c3c28,0x6b5f58,0x96543a,0x50504e,0xb05a36];
// palety fasád podle třídy: [barvy, síla přimíchání do původní barvy]
var FPAL={1:[[0xe9dfc2,0xd9e3d0,0xe6d3c4,0xd3dde6,0xefe4b8,0xdcd6e2],.6],2:[[0xeadcc0,0xe8c9a0,0xd9b8a0,0xf0e4cc,0xd8c8a8,0xe2d0b4],.5],3:[[0x9aa3a8,0x8d99a3,0xa8adb0,0x7f8c97],.7],4:[[0xd8d0c0,0xc9ccc8,0xdcd3b8],.4]};
// procedurální fasáda (jen mimo low): okna, spáry, lodžie, vrata, výlohy. uv = (buňky podél stěny, patra), td = vzdálenost od římsy (m), vab = výška nad terénem (m)
// v13.15 (FAC2ON, vypíná window.__noFacade2): sokl (kamenný u zdobných domů), hlavní římsa s profilem a stínem, kordonové římsy mezi patry
// (zdobný dům = bit 1 varianty stěny u třídy 2, vector-worker ornOf/sdOf; stejná patra jako římsy bldMods), barevné pruhy paneláků, stékající
// šmouhy pod parapety a římsou, zašlá spodní část stěny a navátý písek u paty (výška podle hashe budovy a polohy fWp, 0,3–1,5 m).
// Výška patra fhM = poměr derivací td a uv.y (obojí lineární ve výšce), vz = výška nad patou F v metrech (přesně v bitvě i v Mapě Prahy).
// fWp = světová poloha (nastaví volající před fFacade), fSand = podíl písku (volající podle něj tlumí kontaktní AO).
var FAC2ON=!window.__noFacade2;
function fac2Src(a){return FAC2ON?a.join('\n'):'';}
var FACADE_GLSL=[
'vec2 fUv=vec2(0.0);float fLit=1.0;vec3 fWp=vec3(0.0);float fSand=0.0;',
'float fVn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);return mix(mix(fract(sin(dot(i,vec2(127.1,311.7)))*43758.5453),fract(sin(dot(i+vec2(1.0,0.0),vec2(127.1,311.7)))*43758.5453),f.x),mix(fract(sin(dot(i+vec2(0.0,1.0),vec2(127.1,311.7)))*43758.5453),fract(sin(dot(i+vec2(1.0,1.0),vec2(127.1,311.7)))*43758.5453),f.x),f.y);}',
'vec3 fAcc(int k){k=k&7;return k==0?vec3(0.56,0.24,0.14):k==1?vec3(0.64,0.42,0.10):k==2?vec3(0.24,0.42,0.42):k==3?vec3(0.40,0.45,0.20):k==4?vec3(0.27,0.37,0.56):k==5?vec3(0.50,0.19,0.16):k==6?vec3(0.58,0.36,0.19):vec3(0.32,0.42,0.28);}',
'float fHs(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}',
'float fHi(vec2 fl,int s){uint h=uint(int(fl.x))*0x9E3779B1u+uint(int(fl.y))*0x85EBCA6Bu+uint(s)*0xC2B2AE35u;h^=h>>15u;h*=0x2C1B3C6Du;h^=h>>12u;h*=0x297A2D39u;h^=h>>15u;return float(h>>8u)/16777216.0;}',   // celočíselný hash buňky = fhi ve vector-workeru (dveře, vrata: 3D detaily sedí na stejné buňky)
'float fBx(vec2 f,vec4 r,vec2 aa){vec2 s=smoothstep(r.xy-aa,r.xy+aa,f)*(1.0-smoothstep(r.zw-aa,r.zw+aa,f));return s.x*s.y;}',
'vec3 fFacade(vec3 wall,vec2 uv,float td,float vab,int fc,int s5,out float lit){',
' float sd=float(s5&3)/4.0;',
' vec2 f=fract(uv),fl=floor(uv),aa=fwidth(uv)+vec2(1e-4);',
' float far=smoothstep(0.18,0.55,max(aa.x,aa.y));',
' float fwy=fwidth(uv.y);float fhM=fwy>1e-6?clamp(fwidth(td)/fwy,2.0,7.0):3.0;float vz=uv.y*fhM;float aaM=fwy*fhM+0.01;',
' int bvI=(s5>>2)&7;bool orn=fc==2&&(s5&2)!=0;float dm=0.0;',
' vec3 gD=vec3(0.07,0.10,0.13),gL=vec3(0.29,0.39,0.46);',
' float hc=fHs(fl+sd*91.0),hd=fHs(fl.yx+sd*37.0);',
' vec3 col=wall;float wm=0.0,avg=0.85;vec4 r=vec4(0.2,0.34,0.8,0.82);',
' bool shop=fl.y<0.5&&(fc==4||(fc==2&&((s5>>2)&3)==0));',   // výlohy: přízemí občanských budov a části domů (bv&3 = 0, worker je dává jen od 3 pater)
' bool lg=fc==1&&mod(fl.x+floor(sd*2.0),2.0)<1.0&&fl.y>0.5;',
' if(fc==1){',
'  float jx=1.0-smoothstep(0.010,0.010+aa.x*1.2,f.x),jy=1.0-smoothstep(0.012,0.012+aa.y*1.2,f.y);',
'  col=wall*(1.0-0.12*max(jx,jy))*(0.96+0.08*fHs(fl+sd*17.0));',
fac2Src(['  {vec3 ac=mix(wall,fAcc(bvI*3+1),0.72);int pv=bvI&3;',   // barevné pruhy paneláků: parapetní pásy, svislý pruh u schodiště, pás pod střechou
'   if(pv==1&&fl.y>0.5&&!lg)col=mix(col,ac*(0.96+0.08*fHs(fl+sd*17.0)),fBx(f,vec4(-0.1,0.05,1.1,0.31),aa));',
'   else if(pv==2&&mod(fl.x,4.0)<1.0&&fl.y>0.5)col=mix(col,ac,0.85);',
'   else if(pv==3&&td<1.2&&td>0.0)col=mix(col,ac,0.85);}']),
'  if(lg){col=mix(col,wall*0.78,fBx(f,vec4(0.08,0.34,0.92,0.94),aa));col=mix(col,wall*0.45,fBx(f,vec4(0.08,0.06,0.92,0.34),aa));}',
'  if(td<0.45)col=wall*1.1;',
'  r=vec4(0.2,0.36,0.8,0.84);avg=0.78;',
' }else if(fc==2&&!shop){',
'  r=vec4(0.36,0.34,0.64,0.78);avg=0.9;',
'  bool door=fl.y<0.5&&fHi(fl,s5)<0.22;',
'  if(door){dm=fBx(f,vec4(0.38,0.0,0.62,0.72),aa);col=mix(col,vec3(0.10,0.05,0.035),dm);r=vec4(2.0);}',
'  else{if(hd>0.7){vec3 sc=mix(vec3(0.16,0.26,0.19),vec3(0.35,0.17,0.12),hc);col=mix(col,sc,fBx(f,vec4(0.24,0.34,0.34,0.78),aa)+fBx(f,vec4(0.66,0.34,0.76,0.78),aa));}',
'   col=mix(col,wall*1.12,fBx(f,vec4(0.32,0.30,0.68,0.34),aa));}',
' }else if(fc==3){',
'  float m=uv.x*6.0,amp=0.07*(1.0-smoothstep(0.1,0.3,aa.x*6.0));',
'  col=wall*(1.0+amp*sin(m*12.566));',
'  if(td<0.35)col=wall*1.12;',
'  if(sd>0.2&&sd<0.35){float cb=smoothstep(0.5,0.5+aa.y*3.0,td)*(1.0-smoothstep(1.4,1.4+aa.y*3.0,td));col=mix(col,mix(wall.bgr*0.6,vec3(0.12,0.25,0.5),0.5),cb);}',   // barevný pruh pod římsou (firemní)
'  float yy=fl.y+f.y;',
'  if(sd>0.35){float band=smoothstep(0.8,0.8+aa.y*4.5,td)*(1.0-smoothstep(2.0,2.0+aa.y*4.5,td));wm=band*smoothstep(0.05,0.05+aa.x*6.0,fract(m*0.5));avg=0.8;}',
'  if(fl.y<0.5&&fHi(fl,s5+32)<0.12){float gt=fBx(f,vec4(0.2,0.0,0.8,0.8),aa);vec3 gc=vec3(0.10,0.12,0.14)*(0.85+0.15*step(0.5,fract(f.y*14.0)));col=mix(col,gc,gt);dm=gt;}',
'  r=vec4(0.0);',
' }else{',
'  if(shop){float sf=fBx(f,vec4(0.05,0.10,0.95,0.78),aa);float mu=smoothstep(0.012,0.012+aa.x,abs(f.x-0.5));wm=sf*mu;r=vec4(0.0);',
'   vec3 sg=mix(vec3(0.45,0.10,0.06),vec3(0.06,0.20,0.40),hc);col=mix(col,sg,fBx(f,vec4(0.0,0.80,1.0,0.97),aa)*0.75);avg=0.7;}',
'  else{r=vec4(0.0,0.30,1.0,0.76);wm=fBx(f,r,aa)*smoothstep(0.02,0.02+aa.x,f.x)*(1.0-smoothstep(0.98-aa.x,0.98,f.x));avg=0.72;}',
'  if(td<0.4)col=wall*1.12;',
' }',
' vec3 glass=mix(gD,gL,smoothstep(0.0,1.0,(f.y-0.3)/0.5))*(0.8+0.35*hc);',
' if(hc>0.8)glass=mix(glass,vec3(0.5,0.42,0.32)*(0.6+0.4*hd),0.7);',
' if(fc==1||(fc==2&&!shop)){wm=fBx(f,r,aa);vec3 frC=(fc==2&&hd>0.55)?wall*0.5:wall*1.15;col=mix(col,frC,fBx(f,r+vec4(-0.03,-0.035,0.03,0.035),aa));',
'  col=mix(col,wall*1.2,fBx(f,vec4(r.x-0.06,r.y-0.085,r.z+0.06,r.y-0.02),aa)*(1.0-far)*(lg?0.0:1.0));}', // parapet pod oknem
' if(shop)glass=mix(gL,gD,smoothstep(0.1,0.78,f.y))*0.9;',
(FAC2ON?'':' float sok=1.0-smoothstep(0.45,0.7,vab);'),
fac2Src([' float bh=fHs(vec2(float(bvI)*7.3+sd*3.1,float(fc)));',   // sokl: výška podle třídy a hashe, pod okny přízemí a výlohami nižší
' float sH=fc==1?0.5+0.3*bh:(fc==3?0.3+0.3*bh:(orn||fc==4?0.8+0.4*bh:0.55+0.4*bh));',
' if(shop)sH=min(sH,0.1*fhM-0.04);else if(fc==1||fc==2)sH=min(sH,r.y*fhM-0.12);',
' float sok=1.0-smoothstep(sH-aaM,sH+aaM,vz);',
' float cH=orn?0.6:0.36,cm=0.0,st=0.0;',
' if(fc==2||fc==4){cm=(1.0-smoothstep(cH-aaM,cH+aaM,td))*step(-0.02,td);float pr=td/cH;',   // hlavní římsa: světlá deska, tmavá drážka, zuby (zdobné), stín pod ní
'  float g1=smoothstep(0.33,0.36,pr)*(1.0-smoothstep(0.44,0.47,pr));float k=mix(1.16,1.05,smoothstep(0.3,0.36,pr))*(1.0-0.3*g1*(1.0-far));',
'  if(orn)k*=1.0-0.18*step(0.55,pr)*step(pr,0.85)*step(0.5,fract(uv.x*12.0))*(1.0-smoothstep(0.1,0.4,aa.x*12.0));',
'  col=mix(col,wall*k,cm);wm*=1.0-cm;',
'  col*=1.0-0.3*step(cH,td)*(1.0-smoothstep(cH,cH+0.3,td))*(1.0-far);}',
' if(fc==2){float my=f.y*fhM,mb=(1.0-f.y)*fhM;bool up=orn&&(bvI&6)!=6;',   // kordonové římsy: nad přízemím vždy, výš u zdobných domů (= bldMods)
'  bool cBe=fl.y>0.5&&(fl.y<1.5||up),cAb=(fl.y>-0.5&&fl.y<0.5)||(up&&fl.y>0.5);float lb=0.0,sb=0.0;',
'  if(cBe){float h1=fl.y<1.5?0.13:0.08;lb=max(lb,1.0-smoothstep(h1-aaM,h1+aaM,my));}',
'  if(cAb){float h0=fl.y<0.5?0.09:0.04;lb=max(lb,1.0-smoothstep(h0-aaM,h0+aaM,mb));sb=smoothstep(h0-aaM,h0,mb)*(1.0-smoothstep(h0,h0+0.25,mb));}',
'  lb*=1.0-cm;col=mix(col,wall*1.13,lb*(1.0-0.7*far));col*=1.0-0.22*sb*(1.0-far);wm*=1.0-lb;}',
' if((fc==1||(fc==2&&!shop))&&r.x<1.5){float dy=(r.y-0.085-f.y)*fhM;',   // šmouhy pod parapety (tenké pruhy, délka podle hashe)
'  if(dy>0.0){float n=fHs(vec2(floor((f.x+fl.x)*22.0),fl.y*7.0+sd*13.0));st=smoothstep(0.55,0.9,n)*(1.0-smoothstep(0.0,0.3+1.1*n,dy))*fBx(f,vec4(r.x-0.02,-1.0,r.z+0.02,2.0),aa)*(0.5+0.5*hc);}}',
' {float dc=td-((fc==2||fc==4)?cH:(fc==1?0.45:0.35));if(dc>0.0&&dc<3.0){float n=fHs(vec2(floor(uv.x*9.0),sd*31.0+float(bvI)));st=max(st,smoothstep(0.35,0.85,n)*(1.0-smoothstep(0.0,0.5+2.5*n*n,dc)));}}',   // šmouhy pod římsou
' col*=(1.0-0.2*st*(1.0-far))*(1.0-0.1*(1.0-smoothstep(0.0,2.2,vz)));']),   // zašlá spodní část stěny
' wm*=(1.0-sok)*step(-0.03,td);',
' if(fc!=3){float rvT=smoothstep(r.w-0.10,r.w,f.y)*step(0.01,r.w),rvL=(1.0-smoothstep(r.x,r.x+0.06,f.x))*((fc==4||shop)?0.0:1.0);glass*=1.0-(0.5*rvT+0.28*rvL)*(1.0-far);}',   // ostění: stín horního a levého ostění okna
' col=mix(col,glass,wm);',
(FAC2ON?'':' col*=mix(1.0,0.55,sok);'),
' col=mix(col,wall*avg,far);',
fac2Src([' {vec3 sC=(orn||fc==4)?mix(wall*0.6,vec3(0.30,0.29,0.27),0.55):((fc==1||fc==3)?wall*0.68:mix(wall*0.62,vec3(0.28,0.26,0.24),0.3));',   // sokl: kamenné kvádry u zdobných a občanských budov
'  if(orn||fc==4){float jx=1.0-smoothstep(0.02,0.02+aa.x*4.0,abs(fract(uv.x*4.0+0.5*step(sH*0.5,vz))-0.5));float jy=1.0-smoothstep(0.015,0.015+aaM,abs(vz-sH*0.5));sC*=1.0-0.35*max(jx,jy)*(1.0-far);}',
'  sC=mix(sC,wall*0.86,0.6*smoothstep(sH-0.07-aaM,sH-0.07,vz));col=mix(col,sC,sok*(1.0-dm));}',
' if(vz<2.2){float sn=fVn(fWp.xz*0.09+float(bvI)*3.7),sn2=fVn(fWp.xz*0.6+sd*5.0);',   // navátý písek u paty (duny podél stěny)
'  float sandH=mix(0.3,1.5,clamp(sn*1.2-0.05+0.25*(bh-0.5),0.0,1.0))+0.1*(sn2-0.5);',
'  float sm=1.0-smoothstep(sandH-0.05-aaM,sandH+0.03+aaM,vz);',
'  vec3 sC2=vec3(0.64,0.41,0.15)*(0.88+0.18*sn2)*(0.86+0.2*smoothstep(sandH-0.7,sandH-0.05,vz));',   // světlejší hřbet závěje
'  col*=1.0-0.28*smoothstep(sandH-aaM,sandH+0.02,vz)*(1.0-smoothstep(sandH+0.02,sandH+0.35,vz));',   // zašlý pruh nad pískem (vlhkost, prach)
'  col=mix(col,sC2,sm);fSand=sm;wm*=1.0-sm;}']),
' lit=wm*(1.0-0.6*far);',
(window.__fac2Dbg?' col=vec3(clamp(vz/3.0,0.0,1.0),fhM/7.0,fSand);':''),
' return col;}'
].join('\n')+'\n';
// ---------- povrchy bez textur (v13.7): barvy podle třídy z vrcholů + jemný procedurální vzor v shaderu ----------
// Dřív zde byly fotky fasád a střech (assets/textures/facades), které měly vlastní okna a spáry a nesedly na stěny. Nyní jen vzor ve světových metrech:
// střecha (fc 5 taška, 6 lepenka, 7 plech) = řady tašek, pásy lepenky, drážky plechu; stěna = jen makro variace (okna a spáry panelů dává fFacade podle uv buněk z workeru).
// Vzor se v dálce vyhlazuje (fwidth), takže nevzniká moaré.
var LITK={value:0};   // podíl rozsvícených oken (90-vizual-hud: litKNow podle denní doby)
var FACU={uLitK:LITK,uNight:null};
function facUniforms(u){   // sdílené uniformy do ShaderMaterial i onBeforeCompile
  if(!FACU.uNight)FACU.uNight=NIGHTU;
  for(var k in FACU)u[k]=FACU[k];return u;
}
var FACTEX_GLSL=[
'uniform float uLitK;',
// fc 1-4 stěny (panelák, dům, hala, občanská), 5-7 střecha (taška, lepenka, plech); s5 = varianta budovy (3 b) << 2 | varianta stěny
'vec3 fSurf(vec3 base,vec3 wp,vec3 n,int fc,int s5){',
' vec3 col=base;float bv=float(s5>>2);',
' {vec2 qm=wp.xz*0.06+vec2(wp.y*0.15,0.0),qi=floor(qm),qf=fract(qm);qf=qf*qf*(3.0-2.0*qf);float mv=mix(mix(fHs(qi),fHs(qi+vec2(1.0,0.0)),qf.x),mix(fHs(qi+vec2(0.0,1.0)),fHs(qi+vec2(1.0,1.0)),qf.x),qf.y);col*=fc>=5?(0.78+0.44*mv):(0.92+0.16*mv);}',   // makro variace (vyblednutí, špína, záplaty plechu)
' if(fc<5)return col;',
' vec3 T=abs(n.y)>0.99?vec3(1.0,0.0,0.0):normalize(cross(vec3(0.0,1.0,0.0),n));vec3 B=cross(n,T);',
' vec2 p=vec2(dot(wp,T),dot(wp,B));',
' if(fc==5){',   // taška: řady po 0,34 m, přesazené, stín pod okrajem tašky, rozdíly tónu mezi taškami
'  vec2 q=vec2(p.x/0.22,p.y/0.34);float rw=floor(q.y);q.x+=0.5*mod(rw,2.0);vec2 f=fract(q),id=floor(q);',
'  vec2 aa=fwidth(q)+1e-4;float k=1.0-smoothstep(0.3,0.75,max(aa.x,aa.y));',
'  float sh=mix(0.74,1.0,smoothstep(0.0,0.45,f.y))*(1.0-0.22*(1.0-smoothstep(0.0,0.07+aa.x,min(f.x,1.0-f.x))));',
'  float tn=0.9+0.2*fHs(id+bv*13.0);',
'  col*=mix(0.88,sh*tn,k);',
' }else if(fc==6){',   // lepenka: pásy 0,95 m po spádu, lehce různý tón a svařené spoje
'  float q=p.x/0.95,id=floor(q),f=fract(q),aa=fwidth(q)+1e-4;float k=1.0-smoothstep(0.3,0.75,aa);',
'  float sm=1.0-smoothstep(0.0,0.03+aa,min(f,1.0-f));',
'  col*=mix(0.95,(0.92+0.14*fHs(vec2(id,bv))+0.0)*(1.0-0.2*sm),k);',
' }else{',   // plech: stojaté drážky po 0,55 m, jemné vlny a rozdíly tónu tabulí
'  float q=p.x/0.55,id=floor(q),f=fract(q),aa=fwidth(q)+1e-4;float k=1.0-smoothstep(0.3,0.7,aa);',
'  float rb=0.5+0.5*cos(f*6.2832),seam=1.0-smoothstep(0.0,0.05+aa,min(f,1.0-f));',
'  col*=mix(0.96,(0.9+0.2*fHs(vec2(id,bv+3.0)))*(0.9+0.1*rb)*(1.0+0.25*seam),k);',
' }',
' return col;}',
// noční okna: rozsvícení podle bytu (dvojice oken), patra a budovy; podíl dává uLitK (denní doba), barva teplá / studená
'vec3 fNight(vec2 cell,float bs,int fc){',
' vec2 fq=vec2(floor(cell.x*0.5),cell.y);',
' float h=fHs(fq+bs*91.7),h2=fHs(fq.yx*1.3+bs*53.1),h3=fHs(cell+bs*7.7);',
' float bk=0.4+0.6*fHs(vec2(bs*37.1,11.3));',
' float fk=cell.y<0.5?(fc==4?1.0:0.6):1.0;',
' float on=step(h,uLitK*bk*fk);',
' vec3 c=h2>0.86?vec3(0.62,0.80,1.0):mix(vec3(1.0,0.70,0.36),vec3(1.0,0.88,0.62),min(1.0,h2*1.16));',
' return c*(0.55+0.45*h3)*on;}'
].join('\n')+'\n';
function buildBuildings(){
  if(MAPD.v2){var nb2=buildBuildings2();bdetInit();return nb2;}   // beta2: budovy RÚIAN se střechami z dat (36-mapa2) + 3D detaily fasád
  var P=[],N=[],C=[],U=[],NOAO=[],col=new THREE.Color(),rc=new THREE.Color(),noao=0;
  var SANDB=new THREE.Color(0xd9b67c),aoc=new THREE.Color(),snd=new THREE.Color(),WDX=.8,WDZ=.6;
  var mute=false,RST={gable:0,hip:0,flat:0,stan:0,props:{panelak:0,dum:0,hala:0,obcan:0}};window.__roofStats=RST;
  var FAC=[],fcl=0,fsd=0,ftop=0,FST={1:0,2:0,3:0,4:0,0:0};window.__facStats=FST; // fasády: třída (0 = textura, 1 panelák, 2 dům, 3 hala, 4 občanská), semínko stěny, výška římsy
  function tri(a,b,c,nx,ny,nz,cc,ua,ub,uc){
    if(mute)return;
    P.push(a[0],a[1],a[2],b[0],b[1],b[2],c[0],c[1],c[2]);
    var cs=cc.length?cc:[cc,cc,cc];
    for(var k=0;k<3;k++){N.push(nx,ny,nz);C.push(cs[k].r,cs[k].g,cs[k].b);}
    U.push(ua[0],ua[1],ub[0],ub[1],uc[0],uc[1]);
    if(DET)FAC.push(ftop-a[1],fcl,fsd,ftop-b[1],fcl,fsd,ftop-c[1],fcl,fsd);
    if(noao)NOAO.push(P.length/3-3);
  }
  var ZU=[.04,.04];
  function bxs(cx,cy,cz,sx,sy,sz,ry,cc){
    cc=new THREE.Color(cc);
    var c=Math.cos(ry),s=Math.sin(ry),hx=sx/2,hy=sy/2,hz=sz/2,V=[];
    for(var iy=-1;iy<=1;iy+=2)for(var iz=-1;iz<=1;iz+=2)for(var ix=-1;ix<=1;ix+=2){var lx=ix*hx,lz=iz*hz;V.push([cx+lx*c+lz*s,cy+iy*hy,cz-lx*s+lz*c]);}
    // V index = (iy+1)/2*4+(iz+1)/2*2+(ix+1)/2
    function q(a,b,c2,d,nx,ny,nz){tri(V[a],V[b],V[c2],nx,ny,nz,cc,ZU,ZU,ZU);tri(V[a],V[c2],V[d],nx,ny,nz,cc,ZU,ZU,ZU);}
    q(4,5,7,6,0,1,0);q(0,2,3,1,0,-1,0);
    q(2,3,7,6,s,0,c);q(0,4,5,1,-s,0,-c);
    q(1,3,7,5,c,0,-s);q(0,4,6,2,-c,0,s);
  }
  var DET=!LOWQ;
  function fq(p0,p1,p2,p3,ox,oz,cc){
    cc=cc.isColor?cc:new THREE.Color(cc);
    var e1=[p1[0]-p0[0],p1[1]-p0[1],p1[2]-p0[2]],e2=[p2[0]-p0[0],p2[1]-p0[1],p2[2]-p0[2]];
    var nxx=e1[1]*e2[2]-e1[2]*e2[1],nzz=e1[0]*e2[1]-e1[1]*e2[0];
    if(nxx*ox+nzz*oz<0){var t=p1;p1=p3;p3=t;}
    tri(p0,p1,p2,ox,0,oz,cc,ZU,ZU,ZU);tri(p0,p2,p3,ox,0,oz,cc,ZU,ZU,ZU);
  }
  var PASTEL=[0xf0dfa8,0xe8c9a0,0xd3e2cb,0xd6e0ea,0xf0d2c8,0xf3ecd2],ACC=[0xd9a441,0xc4553b,0x4f8f7a,0x4e7fa8,0xd98f93,0xa9b94f,0x7a5a9a];
  // nejmenší otočený obdélník (OBB) půdorysu: osa A = delší strana (hřeben), B = kolmá; cx,cz střed, hu/hv poloviční rozměry
  function obbOf(p){
    var n=p.length,best=null,i,j;
    for(i=0;i<n;i++){
      var a=p[i],c=p[(i+1)%n],dx=c[0]-a[0],dz=c[1]-a[1],L=Math.hypot(dx,dz);if(L<.3)continue;
      var ux=dx/L,uz=dz/L,u0=1e9,u1=-1e9,v0=1e9,v1=-1e9;
      for(j=0;j<n;j++){var u=p[j][0]*ux+p[j][1]*uz,v=-p[j][0]*uz+p[j][1]*ux;if(u<u0)u0=u;if(u>u1)u1=u;if(v<v0)v0=v;if(v>v1)v1=v;}
      var ar=(u1-u0)*(v1-v0);
      if(!best||ar<best.ar)best={ar:ar,ux:ux,uz:uz,u0:u0,u1:u1,v0:v0,v1:v1};
    }
    if(!best)return null;
    var eu=best.u1-best.u0,ev=best.v1-best.v0,cu=(best.u0+best.u1)/2,cv=(best.v0+best.v1)/2;
    var Ax=best.ux,Az=best.uz,Bx=-best.uz,Bz=best.ux;
    if(eu<ev){var t=Ax;Ax=Bx;Bx=-t;t=Az;Az=Bz;Bz=-t;var te=eu;eu=ev;ev=te;}
    return {Ax:Ax,Az:Az,Bx:Bx,Bz:Bz,cx:cu*best.ux-cv*best.uz,cz:cu*best.uz+cv*best.ux,hu:eu/2,hv:ev/2,ar:best.ar};
  }
  function bhash(x,z){var h=(Math.imul(Math.round(x*10)|0,73856093)^Math.imul(Math.round(z*10)|0,19349663))>>>0;h^=h>>>13;h=Math.imul(h,0x5bd1e995)>>>0;h^=h>>>15;return h>>>0;}
  var RTCOL=new THREE.Color();
  // střešní prvky (jen mimo low): slučují se do geometrie budov (0 draw callů navíc, při zřícení padají s budovou). Náhoda jen z hashe budovy (ne Math.random, ne SRND).
  function hr(hh,k){return (Math.imul((hh^Math.imul(k+1,0x9e3779b1))>>>0,0x85ebca6b)>>>16&255)/255;}
  function pOk(p,x,z,r){return pip(x,z,p)&&pip(x+r,z,p)&&pip(x-r,z,p)&&pip(x,z+r,p)&&pip(x,z-r,p);}
  function roofProps(o,p,top,typ,area,hh,cnt){
    if(window.__noRoofProps)return; // jen testy: stejná budova bez střešních prvků
    var ang=Math.atan2(-o.Az,o.Ax),k,x,z,n=0,placed=[];
    function at(a,b){return [o.cx+o.Ax*a+o.Bx*b,o.cz+o.Az*a+o.Bz*b];}
    // jednoduchá kolize prvků na jedné střeše: AABB otočeného obdélníku (délka L podél osy A, šířka W), nový prvek se přeskočí, když překryje dřívější
    function free(q,L,W){var hx=Math.abs(o.Ax)*L/2+Math.abs(o.Bx)*W/2,hz=Math.abs(o.Az)*L/2+Math.abs(o.Bz)*W/2;
      for(var i=0;i<placed.length;i++){var r=placed[i];if(Math.abs(q[0]-r[0])<hx+r[2]+.3&&Math.abs(q[1]-r[1])<hz+r[3]+.3)return false;}
      placed.push([q[0],q[1],hx,hz]);return true;}
    function vzt(k2,a,b){var q=at(a,b);if(!pOk(p,q[0],q[1],1.8)||!free(q,4,2))return;
      bxs(q[0],top+.8,q[1],2.6,1.6,1.8,ang,0xb9bcbe);bxs(q[0],top+1.65,q[1],1.0,.14,1.0,ang,0x44484a);bxs(q[0]+o.Ax*1.4,top+.6,q[1]+o.Az*1.4,.3,1.0,1.4,ang,0x7d8386);n++;}
    function strip(k2,a,b,len){var q=at(a,b),hl=len/2;if(!pOk(p,q[0],q[1],1)||!pOk(p,q[0]+o.Ax*hl,q[1]+o.Az*hl,1)||!pOk(p,q[0]-o.Ax*hl,q[1]-o.Az*hl,1)||!free(q,len,1.8))return;
      bxs(q[0],top+.25,q[1],len,.5,1.6,ang,0x9fb4be);bxs(q[0],top+.54,q[1],len*.92,.08,1.3,ang,0x56707e);n++;}
    function shaft(k2,a,b){var q=at(a,b);if(!pOk(p,q[0],q[1],.8)||!free(q,.9,.9))return;
      bxs(q[0],top+.7,q[1],.55,1.4,.55,ang,0xa8a49a);bxs(q[0],top+1.45,q[1],.8,.12,.8,ang,0x4a4640);n++;}
    if(typ===2){
      var nsk=Math.min(4,Math.round(area/450)),nvz=Math.min(6,1+Math.floor(area/320));
      for(k=0;k<nsk;k++)strip(k,(hr(hh,k)-.5)*o.hu*.9,(k%2?.5:-.5)*o.hv*(.5+.4*hr(hh,k+9)),Math.min(o.hu*.55,12));
      for(k=0;k<nvz;k++)vzt(k,(hr(hh,k+20)-.5)*o.hu*1.5,((k&1)?1:-1)*o.hv*(.15+.55*hr(hh,k+30)));
      RST.props.hala+=n;
    }else if(typ===1){
      var nsh=Math.min(5,2+Math.floor(area/300));
      for(k=0;k<nsh;k++)shaft(k,(k%2?1:-1)*o.hu*(.25+.55*hr(hh,k)),((k>>1)%2?1:-1)*o.hv*(.2+.4*hr(hh,k+7)));
      if(area>=250)vzt(0,(hr(hh,3)-.5)*o.hu*.5,o.hv*.55*(hr(hh,4)<.5?-1:1));
      RST.props.panelak+=n;
    }else if(typ===4){
      vzt(0,(hr(hh,1)-.5)*o.hu,o.hv*.4*(hr(hh,2)<.5?-1:1));
      if(area>=300)vzt(1,(hr(hh,5)-.5)*o.hu,-o.hv*.4);
      if(area>=250)strip(0,(hr(hh,6)-.5)*o.hu*.5,0,Math.min(o.hu*.5,9));
      RST.props.obcan+=n;
    }
  }
  function roofColor(hh,out){
    var r0=((hh&255)/255),r1=(((hh>>>8)&255)/255),r2=(((hh>>>16)&255)/255);
    if(r1<.05)out.setHex(0x6f9a86); // měděná zelená, vzácně
    else if(r0<.34)out.setHex([0xa5482f,0x8c3c28,0xb05a36][((hh>>>24)&255)%3]);
    else if(r0<.62)out.setHex([0x50504e,0x5a5a58][r2<.5?0:1]);
    else out.setHex([0x6b4a3a,0x7a5a44,0x96543a][((hh>>>24)&255)%3]);
    return out.lerp(SANDB,.08+.22*r2);
  }
  // sedlová/valbová střecha na OBB. hip=true valba. Okap je níž o převis*tan, takže střecha na obvodu fasády leží přesně ve výšce top.
  function gableRoof(o,top,hip,tn,rcc,fcol){
    var OV=.3,hu=o.hu,hv=o.hv,rh=Math.min(4.5,hv*tn),tt=rh/hv,ye=top-OV*tt,yr=top+rh,Lr=hip?Math.max(0,hu-hv):hu+OV;
    function W(a,b,y){return [o.cx+o.Ax*a+o.Bx*b,y,o.cz+o.Az*a+o.Bz*b];}
    function rt(p1,p2,p3,cc,mode){
      var e1=[p2[0]-p1[0],p2[1]-p1[1],p2[2]-p1[2]],e2=[p3[0]-p1[0],p3[1]-p1[1],p3[2]-p1[2]];
      var nx=e1[1]*e2[2]-e1[2]*e2[1],ny=e1[2]*e2[0]-e1[0]*e2[2],nz=e1[0]*e2[1]-e1[1]*e2[0],nl=Math.hypot(nx,ny,nz);if(nl<1e-4)return;
      nx/=nl;ny/=nl;nz/=nl;
      if(mode===0){if(ny<0){nx=-nx;ny=-ny;nz=-nz;}}
      else if((p1[0]-o.cx)*nx+(p1[2]-o.cz)*nz<0){nx=-nx;ny=-ny;nz=-nz;}
      tri(p1,p2,p3,nx,ny,nz,cc,ZU,ZU,ZU);
    }
    var b1=hv+OV,a1=hu+OV;
    [1,-1].forEach(function(sg){ // dvě šikmé plochy
      var E1=W(-a1,sg*b1,ye),E2=W(a1,sg*b1,ye),R2=W(Lr,0,yr),R1=W(-Lr,0,yr);
      rt(E1,E2,R2,rcc,0);rt(E1,R2,R1,rcc,0);
    });
    [1,-1].forEach(function(sg){ // čela
      if(hip){rt(W(sg*a1,-b1,ye),W(sg*a1,b1,ye),W(sg*Lr,0,yr),rcc,0);}
      else rt(W(sg*hu,-hv,top),W(sg*hu,hv,top),W(sg*hu,0,yr),fcol,1);
    });
    return W;
  }
  MAPD.b.forEach(function(b){
    var typ=b[0],h=b[1],p=pts(b[2],.5),n=p.length;if(n<3)return;
    if(b[3]&&(typ===0||typ===5||typ===6)&&n<=8){ // výška IPR u šikmé střechy je blízko hřebene: okap je níž o ~85 % převýšení, které střecha níže přidá
      var ar0=0,k0;for(k0=0;k0<n;k0++){var qa=p[k0],ra=p[(k0+1)%n];ar0+=qa[0]*ra[1]-ra[0]*qa[1];}ar0=Math.abs(ar0/2);
      if(ar0<420)h=Math.max(2.5,h-.85*Math.min(4.5,Math.sqrt(ar0)*.3));
    }
    var mn=1e9,mx=-1e9,i;
    for(i=0;i<n;i++){var hh=H(p[i][0],p[i][1]);mn=Math.min(mn,hh);mx=Math.max(mx,hh);}
    var base=mn-1.5,gr=mn,top=Math.max(mx,mn+.3)+h,vS=P.length/3;
    var pal=BCOL[typ][0];col.setHex(pal[(Math.random()*pal.length)|0]);
    if(typ===1&&Math.random()<.6)col.setHex(PASTEL[(Math.random()*PASTEL.length)|0]);
    var sh=.92+Math.random()*.12;col.multiplyScalar(sh);
    // třída fasády (jen mimo LOWQ) a paleta podle ní; bez Math.random, variace přes hash prvního bodu
    var bcl=0,bh0=bhash(p[0][0],p[0][1]);
    if(DET){
      bcl=typ===1?(h>=9?1:2):(typ===0?2:(typ===2?3:(typ===4?4:0)));
      if(bcl){var FP=FPAL[bcl];col.lerp(RTCOL.setHex(FP[0][(bh0>>>3)%FP[0].length]),FP[1]);}
      FST[bcl]++;
    }
    var accC=new THREE.Color(ACC[(Math.random()*ACC.length)|0]),plC=new THREE.Color(col).multiplyScalar(.5).lerp(new THREE.Color(0x6a5a48),.4),coC=new THREE.Color(col).lerp(new THREE.Color(0xffffff),.55),drC=new THREE.Color(0x3a2e24);
    var win=typ!==3,wsp=typ===2?6:(typ===0?3.4:3.0),fh=typ===2?4.5:2.9;
    if(bcl){wsp=[0,3.0,4.2,6,3.2][bcl];fh=[0,2.8,3.0,4.5,3.4][bcl];}
    var cx=0,cz=0;for(i=0;i<n;i++){cx+=p[i][0];cz+=p[i][1];}cx/=n;cz/=n;
    // stěny
    for(i=0;i<n;i++){
      var a=p[i],c=p[(i+1)%n],dx=c[0]-a[0],dz=c[1]-a[1],L=Math.hypot(dx,dz);if(L<.05)continue;
      var nx=dz/L,nz=-dx/L;
      var u1=win?L/wsp:0,v0=win?(base-gr)/fh:0,v1=win?(top-gr)/fh:0;
      if(bcl&&win){var nfl0=Math.max(1,Math.round((top-gr)/fh));u1=Math.max(1,Math.round(L/wsp));v1=nfl0;v0=-(gr-base)*nfl0/(top-gr);fcl=bcl;fsd=(bhash(a[0],a[1])&1023)/1024;ftop=top;} // celé okenní buňky, bez ořezu na rozích
      var A=[a[0],base,a[1]],B=[c[0],base,c[1]],Ct=[c[0],top,c[1]],D=[a[0],top,a[1]];
      aoc.copy(col).multiplyScalar(.8).lerp(SANDB,.12); // zbytek ztmavení u paty dělá kontaktní AO ve shaderu (aBase)
      if(win){tri(A,B,Ct,nx,0,nz,[aoc,aoc,col],[0,v0],[u1,v0],[u1,v1]);tri(A,Ct,D,nx,0,nz,[aoc,col,col],[0,v0],[u1,v1],[0,v1]);}
      else{tri(A,B,Ct,nx,0,nz,[aoc,aoc,col],ZU,ZU,ZU);tri(A,Ct,D,nx,0,nz,[aoc,col,col],ZU,ZU,ZU);}
      fcl=0;
      if(DET&&typ===1&&L>9&&h>7&&((i+((cx*7)|0))&1)){
        var bmx=(a[0]+c[0])/2,bmz=(a[1]+c[1])/2,bo=nx,bz=nz;if((bmx-cx)*bo+(bmz-cz)*bz<0){bo=-bo;bz=-bz;}
        var bry=Math.atan2(-dz,dx),nfl=Math.min(9,Math.floor((top-gr)/fh));
        for(var fl=1;fl<nfl;fl++){var by=gr+fl*fh+.5;
          bxs(bmx+bo*.55,by,bmz+bz*.55,L*.5,.16,1.1,bry,0xcfc9bb);bxs(bmx+bo*1.05,by+.55,bmz+bz*1.05,L*.5,1.0,.07,bry,0x8e8a80);}
        bxs(bmx+bo*.5,gr+1.1,bmz+bz*.5,3.4,.25,1.3,bry,0x4a4640);
      }
      if(DET&&typ!==3&&L>3){
        var fox=nx,foz=nz,fmx=(a[0]+c[0])/2-cx,fmz=(a[1]+c[1])/2-cz;if(fmx*fox+fmz*foz<0){fox=-fox;foz=-foz;}
        var ex=dx/L,ez=dz/L,gy0=H(a[0],a[1]);
        function wp(t,y,o){return [a[0]+dx*t+fox*o,y,a[1]+dz*t+foz*o];}
        // sokl a římsa
        fq(wp(0,gr-.3,.1),wp(1,gr-.3,.1),wp(1,gr+.9,.1),wp(0,gr+.9,.1),fox,foz,plC);
        if(h>5)fq(wp(0,top-.7,.14),wp(1,top-.7,.14),wp(1,top,.14),wp(0,top,.14),fox,foz,coC);
        if(typ===1&&h>7&&L>10){
          var ns=Math.max(1,Math.round(L/13));
          for(var si=0;si<ns;si++){var tc=(si+.5)/ns,hw=.9/L;
            fq(wp(tc-hw,gr+.9,.12),wp(tc+hw,gr+.9,.12),wp(tc+hw,top-.7,.12),wp(tc-hw,top-.7,.12),fox,foz,accC);
            fq(wp(tc-.55/L,gr,.16),wp(tc+.55/L,gr,.16),wp(tc+.55/L,gr+2.3,.16),wp(tc-.55/L,gr+2.3,.16),fox,foz,drC);
            bxs(a[0]+dx*tc+fox*.9,gr+2.5,a[1]+dz*tc+foz*.9,2.6,.18,1.6,Math.atan2(-dz,dx),accC);}
          var nb=Math.min(4,Math.floor((top-gr)/(fh*2.2)));
          for(var bi=1;bi<=nb;bi++){var yb=gr+bi*fh*2.2;fq(wp(.02,yb,.1),wp(.98,yb,.1),wp(.98,yb+.35,.1),wp(.02,yb+.35,.1),fox,foz,coC);}
        }else if(typ===0&&L>5&&Math.random()<.5){
          var td=.3+Math.random()*.4;
          fq(wp(td,gr,.12),wp(td+1.1/L,gr,.12),wp(td+1.1/L,gr+2.1,.12),wp(td,gr+2.1,.12),fox,foz,drC);
          bxs(a[0]+dx*(td+.55/L)+fox*.7,gr+2.2,a[1]+dz*(td+.55/L)+foz*.7,1.8,.14,1.2,Math.atan2(-dz,dx),0x7a3a2a);
        }else if(typ===2&&L>12){
          var tg=.25+Math.random()*.5;fq(wp(tg,gr,.12),wp(tg+5/L,gr,.12),wp(tg+5/L,gr+3.8,.12),wp(tg,gr+3.8,.12),fox,foz,0x4d5a63);
          fq(wp(0,gr+h*.6,.12),wp(1,gr+h*.6,.12),wp(1,gr+h*.6+.8,.12),wp(0,gr+h*.6+.8,.12),fox,foz,accC);
        }
      }
      // navátý písek na návětrné straně
      var mx2=(a[0]+c[0])/2-cx,mz2=(a[1]+c[1])/2-cz,ox=nx,oz=nz;if(mx2*ox+mz2*oz<0){ox=-ox;oz=-oz;}
      if(L>2.5&&ox*WDX+oz*WDZ>.3&&Math.random()<.85){
        var dh=Math.min(h*.4,.5+Math.random()*1.6),dd=dh*(2.2+Math.random()*1.4),t0=.08+Math.random()*.1,t1=.92-Math.random()*.1;
        var p0=[a[0]+dx*t0,a[1]+dz*t0],p1=[a[0]+dx*t1,a[1]+dz*t1],q0=[a[0]+dx*(t0+.12)+ox*dd,a[1]+dz*(t0+.12)+oz*dd],q1=[a[0]+dx*(t1-.12)+ox*dd,a[1]+dz*(t1-.12)+oz*dd];
        var W0=[p0[0],H(p0[0],p0[1])+dh,p0[1]],W1=[p1[0],H(p1[0],p1[1])+dh,p1[1]],G0=[q0[0],H(q0[0],q0[1])-.15,q0[1]],G1=[q1[0],H(q1[0],q1[1])-.15,q1[1]];
        var sl=Math.hypot(dh,dd),snx=ox*dh/sl,sny=dd/sl,snz=oz*dh/sl;snd.copy(SANDB).multiplyScalar(.92+Math.random()*.12);
        noao=1;tri(W0,G0,G1,snx,sny,snz,snd,ZU,ZU,ZU);tri(W0,G1,W1,snx,sny,snz,snd,ZU,ZU,ZU);noao=0;
      }
    }
    // střecha
    var area=0;for(i=0;i<n;i++){var q=p[i],r=p[(i+1)%n];area+=q[0]*r[1]-r[0]*q[1];}area=Math.abs(area/2);
    // sedlo/valba jen mimo LOWQ: skoro obdélníkový půdorys (>= 85 % OBB), <= 400 m², nízká budova
    var gab=null,rhh=bhash(cx,cz);
    if(DET&&(typ===0||typ===1||typ===5||typ===6)&&n<=10&&area<=400&&h<=12){var ob=obbOf(p);if(ob&&ob.hv>=1.8&&ob.hu<=40&&area>=.85*(ob.hu*ob.hv*4))gab=ob;}
    var chimOK=false;
    if((typ===0||typ===5||typ===6)&&n<=8&&area<420){
      rc.setHex(typ===6?0xa0462e:ROOFC[(Math.random()*ROOFC.length)|0]);if(Math.random()<.35)rc.lerp(SANDB,.2+Math.random()*.3);
      var rh=Math.min(5.5,Math.sqrt(area)*.38),T=[cx,top+rh,cz];
      mute=!!gab;
      for(i=0;i<n;i++){
        var a2=p[i],c2=p[(i+1)%n];
        var e1=[c2[0]-a2[0],0,c2[1]-a2[1]],e2=[cx-a2[0],rh,cz-a2[1]];
        var nnx=e1[1]*e2[2]-e1[2]*e2[1],nny=e1[2]*e2[0]-e1[0]*e2[2],nnz=e1[0]*e2[1]-e1[1]*e2[0],nl=Math.hypot(nnx,nny,nnz)||1;
        if(nny<0){nnx=-nnx;nny=-nny;nnz=-nnz;}
        tri([a2[0],top,a2[1]],T,[c2[0],top,c2[1]],nnx/nl,nny/nl,nnz/nl,rc,ZU,ZU,ZU);
      }
      if(DET&&Math.random()<.55){chimOK=true;if(!gab){var kx=cx+(p[0][0]-cx)*.42,kz=cz+(p[0][1]-cz)*.42;bxs(kx,top+rh*.58+.5,kz,.7,1.8,.7,0,0x8a6a58);bxs(kx,top+rh*.58+1.5,kz,.9,.18,.9,0,0x4a4440);}}
      mute=false;
      if(!gab)RST.stan++;
    }else{
      rc.setHex(typ===1?0x6f6b66:(typ===2?0x7e7d78:(typ===3?0x6e6a64:0x8a857c)));rc.multiplyScalar(.9+Math.random()*.15);rc.lerp(SANDB,Math.random()*.55);
      mute=!!gab;
      var v=p.map(function(q){return new THREE.Vector2(q[0],q[1]);});
      var tris;try{tris=THREE.ShapeUtils.triangulateShape(v,[]);}catch(e){tris=[];}
      tris.forEach(function(t){
        var a3=v[t[0]],b3=v[t[1]],c3=v[t[2]];
        // orientace nahoru
        var cr=(b3.x-a3.x)*(c3.y-a3.y)-(b3.y-a3.y)*(c3.x-a3.x);
        if(cr>0)tri([a3.x,top,a3.y],[c3.x,top,c3.y],[b3.x,top,b3.y],0,1,0,rc,ZU,ZU,ZU);
        else tri([a3.x,top,a3.y],[b3.x,top,b3.y],[c3.x,top,c3.y],0,1,0,rc,ZU,ZU,ZU);
      });
      if(DET&&(typ===1||typ===2)){
        var nr=typ===1?5:7,sq=Math.sqrt(area)*.34;
        for(var rk=0;rk<nr;rk++){var rx=cx+(Math.random()-.5)*sq*2,rz=cz+(Math.random()-.5)*sq*2;if(!pip(rx,rz,p))continue;var rt=Math.random();
          if(rt<.3)bxs(rx,top+.7,rz,2.4,1.4,2.4,Math.random()*3,0xb4b8bb);
          else if(rt<.5){bxs(rx,top+1.3,rz,3,2.6,3,Math.random()*3,0xd2cdbf);bxs(rx,top+1.3,rz,3.05,.5,3.05,0,0x8a8680);}
          else if(rt<.75){bxs(rx,top+2,rz,.1,4,.1,0,0x3a3a3a);bxs(rx,top+3.6,rz,1.6,.1,.1,Math.random()*3,0x3a3a3a);}
          else{bxs(rx,top+.4,rz,.15,.8,.15,0,0x555);var dg=Math.random()*6;bxs(rx,top+1.1,rz,1.1,.08,1.1,dg,0xe8e8e8);}}
        if(typ===1&&rk>0){bxs(cx,top+1.4,cz,4,2.8,4,0,0xcfc8b6);bxs(cx,top+2.9,cz,4.4,.3,4.4,0,0x6a6560);}
      }
      // technika na střeše bez Math.random (hash budovy): velké domy a veřejné budovy
      if(DET&&(typ===4||(typ===0&&area>=150))&&area>=150&&(rhh&3)!==0){
        var nt2=1+((rhh>>>4)&1),sq2=Math.sqrt(area)*.3;
        for(var tk=0;tk<nt2;tk++){var tx=cx+(((rhh>>>(8+tk*8))&255)/127.5-1)*sq2,tz=cz+(((rhh>>>(12+tk*8))&255)/127.5-1)*sq2;if(!pip(tx,tz,p))continue;
          if(((rhh>>>(5+tk))&1))bxs(tx,top+.7,tz,2.2,1.4,2.2,tk*1.3,0xb4b8bb);else bxs(tx,top+1.1,tz,3,2.2,2.4,tk*.9,0xd2cdbf);}
      }
      if(DET&&!gab&&(typ===1||typ===2||typ===4)&&area>=60){var obp=obbOf(p);if(obp&&obp.hu>2&&obp.hv>2)roofProps(obp,p,top,typ,area,bhash(cx+3.7,cz-1.9),0);}
      if(typ===1||typ===2||(DET&&(typ===4||typ===5||typ===6||(typ===0&&area>=150)))){ // atika
        var ah=(typ===1||typ===2)?.8:.5;
        for(i=0;i<n;i++){var a4=p[i],c4=p[(i+1)%n],dx4=c4[0]-a4[0],dz4=c4[1]-a4[1],L4=Math.hypot(dx4,dz4);if(L4<.05)continue;
          tri([a4[0],top,a4[1]],[c4[0],top,c4[1]],[c4[0],top+ah,c4[1]],dz4/L4,0,-dx4/L4,col,ZU,ZU,ZU);tri([a4[0],top,a4[1]],[c4[0],top+ah,c4[1]],[a4[0],top+ah,a4[1]],dz4/L4,0,-dx4/L4,col,ZU,ZU,ZU);}
      }
      mute=false;
      if(!gab)RST.flat++;
    }
    if(gab){
      var hip=((rhh>>>12)&3)<2||gab.hu<gab.hv*1.25; // valba ~50 %, u skoro čtverce vždy
      var tnr=.58+.26*(((rhh>>>20)&255)/255); // sklon 30-40 st.
      roofColor(rhh,rc);
      var W=gableRoof(gab,top,hip,tnr,rc,col);
      if(hip)RST.hip++;else RST.gable++;
      if(chimOK||(typ===1&&(rhh&7)===0)){var cu2=(((rhh>>>6)&255)/255-.5)*gab.hu*.9;var ch=W(cu2,gab.hv*.25,top+Math.min(4.5,gab.hv*tnr)*.78+.4);
        bxs(ch[0],ch[1],ch[2],.7,1.8,.7,0,0x8a6a58);bxs(ch[0],ch[1]+1,ch[2],.9,.18,.9,0,0x4a4440);}
      if(area>=110&&((rhh>>>9)&1)){var cu3=-(.15+.5*(((rhh>>>3)&255)/255))*gab.hu,ch3=W(cu3,-gab.hv*.25,top+Math.min(4.5,gab.hv*tnr)*.78+.4);
        bxs(ch3[0],ch3[1],ch3[2],.6,1.6,.6,0,0x93705c);bxs(ch3[0],ch3[1]+.9,ch3[2],.8,.16,.8,0,0x4a4440);RST.props.dum++;}
    }
    var hp=Math.round(cl(Math.sqrt(area*h)*12,typ===3?80:150,2600));
    BINFO.push({osm:true,type:'osm',b:true,team:-1,v0:vS,v1:P.length/3,x:cx,z:cz,r:Math.sqrt(area)/2+1,p:p,typ:typ,h:h,base:base,top:top,area:area,maxhp:hp,hp:hp,dead:false,def:{name:BTNAMES[typ]},prog:1});
  });
  var g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(N,3));
  g.setAttribute('color',new THREE.Float32BufferAttribute(C,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(U,2));
  // kontaktní AO u paty: aBase = výška vrcholu nad terénem (m), navátý písek ho nemá (9 = bez ztmavení). Statické, rozpad budov ho nemění.
  var aoT0=performance.now(),AB=new Float32Array(P.length/3),ak;
  for(ak=0;ak<AB.length;ak++)AB[ak]=Math.max(-3,Math.min(9,P[ak*3+1]-H(P[ak*3],P[ak*3+2])));
  for(ak=0;ak<NOAO.length;ak++){AB[NOAO[ak]]=AB[NOAO[ak]+1]=AB[NOAO[ak]+2]=9;}
  if(DET)g.setAttribute('aFac',new THREE.Float32BufferAttribute(FAC,3));
  g.setAttribute('aBase',new THREE.Float32BufferAttribute(AB,1));window.__aoMs=performance.now()-aoT0;
  var m=new THREE.Mesh(g,bldMaterial(DET));
  m.castShadow=true;m.receiveShadow=true;scene.add(m);BMESH=m;initBuildingData();
  return P.length/9;
}
// low (v13.15): jen navátý písek u paty stěn (vAB = výška nad patou, jen stěny: střechy a prvky mají vAB ≥ 9), duny podle polohy; bez oken a soklu
var FSAND_LOW="{vec2 q=vSW*0.09;vec2 i=floor(q),ff=fract(q);ff=ff*ff*(3.0-2.0*ff);float n=mix(mix(fract(sin(dot(i,vec2(127.1,311.7)))*43758.5453),fract(sin(dot(i+vec2(1.0,0.0),vec2(127.1,311.7)))*43758.5453),ff.x),mix(fract(sin(dot(i+vec2(0.0,1.0),vec2(127.1,311.7)))*43758.5453),fract(sin(dot(i+vec2(1.0,1.0),vec2(127.1,311.7)))*43758.5453),ff.x),ff.y);\n"+
  "float sH=mix(0.3,1.5,clamp(n*1.2-0.05,0.0,1.0));float aw=fwidth(vAB)+0.02;fSand=1.0-smoothstep(sH-0.05-aw,sH+0.03+aw,vAB);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(0.64,0.41,0.15)*(0.92+0.1*n),fSand);}\n";
// materiál budov (fasády FACADE_GLSL, noční okna, kontaktní AO u paty): sdílí stará mapa i beta2 (buildBuildings2)
function bldMaterial(DET){
  // textura oken
  var wc=document.createElement('canvas');wc.width=wc.height=64;var w=wc.getContext('2d');
  w.fillStyle='#fff';w.fillRect(0,0,64,64);w.fillStyle='#4b5a66';w.fillRect(18,22,28,24);w.fillStyle='#93a7b5';w.fillRect(20,24,24,9);
  w.fillStyle='#ddd8cf';w.fillRect(0,0,64,4);
  var wt=sTex(new THREE.CanvasTexture(wc));wt.wrapS=wt.wrapT=THREE.RepeatWrapping;wt.anisotropy=4;
  var STD=DET&&Q==='high';   // high: Standard (odlesky oken a plechu z IBL), jinak Lambert
  var bmat=nightWindows(fogPatch(STD?new THREE.MeshStandardMaterial({vertexColors:true,map:wt,side:THREE.DoubleSide,roughness:.8,metalness:0}):new THREE.MeshLambertMaterial({vertexColors:true,map:wt,side:THREE.DoubleSide})));
  var bprev=bmat.onBeforeCompile;
  if(DET){facUniforms({});}
  bmat.onBeforeCompile=function(sh){bprev(sh);
    if(DET){facUniforms(sh.uniforms);}
    var LS=!DET&&FAC2ON;   // low: písek u paty (světová poloha xz)
    sh.vertexShader=chunkIns('attribute float aBase;varying float vAB;\n'+(LS?'varying vec2 vSW;\n':'')+(DET?'attribute vec3 aFac;varying vec3 vFac;varying vec3 vFWp;varying vec3 vFWn;\n':'')+sh.vertexShader,'begin_vertex','vAB=aBase;'+(LS?'vSW=(modelMatrix*vec4(transformed,1.0)).xz;':'')+(DET?'vFac=aFac;vFWp=(modelMatrix*vec4(transformed,1.0)).xyz;vFWn=mat3(modelMatrix)*normal;':''));
    // aFac = (výška římsy − y, třída + 8 × hash budovy, varianta stěny/budovy); třída 1-4 stěny, 5-7 střecha (textura taška/lepenka/plech)
    sh.fragmentShader=chunkIns('varying float vAB;\n'+(LS?'varying vec2 vSW;\n':'')+(DET?FACADE_GLSL+FACTEX_GLSL+'varying vec3 vFac;varying vec3 vFWp;varying vec3 vFWn;\n':'float fSand=0.0;\n')+sh.fragmentShader,'color_fragment',
      (DET?'fUv=vMapUv;fLit=1.0;float fGl=0.0;vec3 fNightC=vec3(0.0);int fcR=int(vFac.y+0.5);int fcI=fcR&7;int fS5=int(vFac.z*32.0+0.5);\n'+
        'vec3 fN=normalize(vFWn);vec3 fTc=fSurf(fcI>=5?diffuseColor.rgb:(fcI>0?vColor.rgb:diffuseColor.rgb),vFWp,fN,fcI,fS5);\n'+
        'if(fcI>=5){diffuseColor.rgb=fTc;}else if(fcI>0){float ltF=0.0;fWp=vFWp;diffuseColor.rgb=fFacade(fTc,vMapUv,vFac.x,vAB,fcI,fS5,ltF);fUv=floor(vMapUv)+vec2(0.5,0.52);fLit=ltF;fGl=ltF;fNightC=fNight(floor(vMapUv),float(fcR>>3)/8192.0,fcI);}\n'+
        '':(FAC2ON?FSAND_LOW:''))+'{float aoF=mix(0.4,1.0,smoothstep(0.0,4.0,vAB));diffuseColor.rgb*=mix(aoF,max(aoF,0.85),fSand);}');
    if(STD){   // plech (třída 7) polokov, okna (fLit) lesklé sklo, zbytek matný
      sh.fragmentShader=chunkIns(sh.fragmentShader,'roughnessmap_fragment','roughnessFactor=fcI==7?0.5:mix(0.8,0.14,fGl);');
      sh.fragmentShader=chunkIns(sh.fragmentShader,'metalnessmap_fragment','metalnessFactor=fcI==7?0.3:0.0;');
    }
    if(DET){ // noční svícení: okna podle bytu, patra a budovy (fNight), jen v oknech vzoru fasády (fLit z fFacade)
      var litSrc='texture2D(litTex,vMapUv*0.125).rgb',fs=sh.fragmentShader;
      if(fs.indexOf(litSrc)<0)console.error('fasády: výraz nočních oken nenalezen, svícení se nepřepsalo');
      else sh.fragmentShader=fs.replace(litSrc,'fNightC*fLit*0.6');
    }};
  if(DET)bmat.onBeforeRender=function(){litKNow();};
  bmat.customProgramCacheKey=function(){return 'nightwin_bao'+(DET?'_fac4'+(STD?'s':''):'')+(FAC2ON?'_f2':'');};
  if(STD&&typeof iblReg==='function')iblReg(bmat,.5);   // odraz oblohy (js/10)
  return bmat;
}
// ---------- 3D detaily fasád (v13.7): rámy oken, lodžie, vchody, římsy, výlohy, vrata, lizény ----------
// Moduly počítá vector-worker (bldMods, MAP2.B.mod, MODST hodnot na modul) na buňkách oken fFacade. Tady 4 instancované sítě se sdílenými geometriemi:
// kvádr plná LOD (≤ BDETR[0]), kvádr zjednodušená (≤ BDETR[1]: jen velké prvky, lodžie jako jeden blok), rám okna plný (ostění, nadpraží, parapet) a rám zjednodušený (parapet + nadpraží).
// LOD po dlaždicích BDET.TS (podle středu budovy, vzdálenost oka kamery k dlaždici + výhled kamery); přestavba jen při změně LOD některé dlaždice (posun nebo otočení kamery),
// nejvýš ~7× za s. Instance = iP (kotva na líci stěny), iN (vnější normála xz), iS (rozměr), iC (barva); vrchol = iP + R(position·iS + aOff).
// Zničená budova: moduly zmizí hned při začátku zřícení (bdetKill), poškozená ztmavne jako budova (bdetTint). Čistě vizuální (simulace je nečte). Low: nic.
// Stín vrhají jen kvádry plné LOD (balkony, římsy, stříšky do BDETR[0]); rámy oken a zjednodušená LOD ne: drobné, dál je stín pod rozlišením kaskády a každý vrhající mesh stojí draw call na kaskádu.
// Ladění: window.__bldDet() (počty instancí a trojúhelníků po sítích, dlaždice plná/zjednodušená, refresh, of(i) = instance budovy i), window.__noBldDet = 1 skryje detaily (A/B).
var BDET={on:false,off:false,TS:200,NT:0,ms:[],cnt:null,off0:null,src:[],sb:[],ty:null,lod:null,lx:1e9,ly:0,lz:1e9,lq:0,lt:-1e9,dirty:true,B0:0,nb:0,dead:-1,dt:0,rng:[],ms0:0,tri:[0,0,0,0],n:[0,0,0,0],tiles:[0,0]};
var BDETR=Q==='high'?[400,1200]:[150,800],BDS=11;
var BDET_VS='attribute vec3 iP;attribute vec2 iN;attribute vec3 iS;attribute vec3 iC;attribute vec3 aOff;\nvec3 bdR(vec3 v){return vec3(iN.y*v.x+iN.x*v.z,v.y,-iN.x*v.x+iN.y*v.z);}\n';
function bdetVS(sh,full){
  sh.vertexShader=chunkIns(BDET_VS+sh.vertexShader,'begin_vertex','transformed=iP+bdR(position*iS+aOff);');
  if(full){sh.vertexShader=chunkIns(sh.vertexShader,'beginnormal_vertex','objectNormal=bdR(objectNormal);');sh.vertexShader=chunkIns(sh.vertexShader,'color_vertex','vColor.rgb*=iC;');}
}
// parametrická geometrie: vrchol = sg·rozměr + off; kvádry z ploch f(ront) t(op) b(ottom) l(eft) r(ight), osa x podél stěny, y nahoru, z ven ze stěny
function bdetGeo(parts){
  var P=[],O=[],N=[],C=[],I=[];
  parts.forEach(function(pt){var X=pt[0],Y=pt[1],Z=pt[2],F=pt[3],sh=pt[4]||{};
    function v(ix,iy,iz){return [X[ix][0],Y[iy][0],Z[iz][0],X[ix][1],Y[iy][1],Z[iz][1]];}
    var FD={f:[[0,0,1],[1,0,1],[1,1,1],[0,1,1],[0,0,1]],t:[[0,1,1],[1,1,1],[1,1,0],[0,1,0],[0,1,0]],b:[[0,0,0],[1,0,0],[1,0,1],[0,0,1],[0,-1,0]],
            l:[[0,0,0],[0,0,1],[0,1,1],[0,1,0],[-1,0,0]],r:[[1,0,1],[1,0,0],[1,1,0],[1,1,1],[1,0,0]]};
    F.split('').forEach(function(fk){var d=FD[fk],nn=d[4],q=[0,1,2,3].map(function(k){return v(d[k][0],d[k][1],d[k][2]);});
      var nom=q.map(function(a){return [a[0]+a[3],a[1]+a[4],a[2]+a[5]];});   // nominální rozměr 1 m: kontrola vinutí proti normále
      var e1=[nom[1][0]-nom[0][0],nom[1][1]-nom[0][1],nom[1][2]-nom[0][2]],e2=[nom[2][0]-nom[0][0],nom[2][1]-nom[0][1],nom[2][2]-nom[0][2]];
      var cx=e1[1]*e2[2]-e1[2]*e2[1],cy=e1[2]*e2[0]-e1[0]*e2[2],cz=e1[0]*e2[1]-e1[1]*e2[0];if(cx*nn[0]+cy*nn[1]+cz*nn[2]<0)q.reverse();
      var b0=P.length/3,k2=sh[fk]!==undefined?sh[fk]:(fk==='b'?.72:1);
      q.forEach(function(a){P.push(a[0],a[1],a[2]);O.push(a[3],a[4],a[5]);N.push(nn[0],nn[1],nn[2]);C.push(k2,k2,k2);});
      I.push(b0,b0+1,b0+2,b0,b0+2,b0+3);});
  });
  var g=new THREE.InstancedBufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('aOff',new THREE.Float32BufferAttribute(O,3));
  g.setAttribute('normal',new THREE.Float32BufferAttribute(N,3));g.setAttribute('color',new THREE.Float32BufferAttribute(C,3));g.setIndex(I);
  g.userData.tri=I.length/3;return g;
}
function bdetGeos(){
  var t=.12,d=.14,A=[-.5,0],Bp=[.5,0],Z0=[0,0],Z1=[1,0],ZF=[0,0],ZD=[0,d],ZS=[0,d+.1];
  var box=bdetGeo([[[A,Bp],[A,Bp],[Z0,Z1],'ftblr']]);
  var frame=bdetGeo([
    [[[-.5,-t],[.5,t]],[[.5,0],[.5,t]],[ZF,ZD],'ftblr',{b:.62}],          // nadpraží (spodní plocha = horní ostění)
    [[[-.5,-t],[-.5,0]],[[-.5,0],[.5,0]],[ZF,ZD],'flr',{r:.8}],          // levé ostění
    [[[.5,0],[.5,t]],[[-.5,0],[.5,0]],[ZF,ZD],'flr',{l:.8}],             // pravé ostění
    [[[-.5,-t-.06],[.5,t+.06]],[[-.5,-.08],[-.5,0]],[ZF,ZS],'ftblr',{t:1.08}]]);   // parapet
  var frame1=bdetGeo([
    [[[-.5,-t],[.5,t]],[[.5,0],[.5,t]],[ZF,ZD],'fb',{b:.62}],
    [[[-.5,-t-.06],[.5,t+.06]],[[-.5,-.08],[-.5,0]],[ZF,[0,d+.14]],'ft',{t:1.08}]]);
  return [box,frame,frame1];
}
function bdetMat(){
  var STD=Q==='high',m=fogPatch(STD?new THREE.MeshStandardMaterial({vertexColors:true,roughness:.82,metalness:0}):new THREE.MeshLambertMaterial({vertexColors:true})),prev=m.onBeforeCompile;
  m.onBeforeCompile=function(sh){prev(sh);bdetVS(sh,true);};
  m.customProgramCacheKey=function(){return 'bdet1'+(STD?'s':'l');};
  if(STD&&typeof iblReg==='function')iblReg(m,.5);
  return m;
}
function bdetInit(){
  BDET.on=false;
  if(LOWQ||typeof MAP2==='undefined'||!MAP2.B||!MAP2.B.mod||!MAP2.B.mod.length)return;
  var t0=performance.now(),B=MAP2.B,M=B.mod,ST=B.modst||14,n=M.length/ST,TS=BDET.TS,NT=Math.ceil(2*HALF/TS),NN=NT*NT,i,m,k;
  BDET.B0=BINFO.length-B.n;BDET.nb=B.n;BDET.NT=NT;
  var tile=new Int32Array(n),cnt=[0,1,2,3].map(function(){return new Int32Array(NN+1);}),ty=new Float32Array(NN*2);
  for(i=0;i<NN;i++){ty[2*i]=1e9;ty[2*i+1]=-1e9;}
  function mOf(kind,mask,m2){return kind===1?(m2?-1:2):(kind===2?(m2?-1:3):(m2?((mask&2)?1:-1):((mask&1)?0:-1)));}   // kvádr může patřit do obou LOD (m2 = druhý průchod)
  for(i=0;i<n;i++){var o=i*ST,b=BINFO[BDET.B0+M[o+2]],tx=Math.max(0,Math.min(NT-1,Math.floor((b.x+HALF)/TS))),tz=Math.max(0,Math.min(NT-1,Math.floor((b.z+HALF)/TS))),ti=tz*NT+tx;tile[i]=ti;
    var y=M[o+4];if(y<ty[2*ti])ty[2*ti]=y;if(y>ty[2*ti+1])ty[2*ti+1]=y;
    for(k=0;k<2;k++){m=mOf(M[o],M[o+1],k);if(m>=0)cnt[m][ti+1]++;}}
  for(m=0;m<4;m++){for(i=0;i<NN;i++)cnt[m][i+1]+=cnt[m][i];BDET.src[m]=new Float32Array(cnt[m][NN]*BDS);BDET.sb[m]=new Int32Array(cnt[m][NN]);}
  var cur=cnt.map(function(c){return c.slice(0,NN);});
  for(i=0;i<n;i++){var o2=i*ST;for(k=0;k<2;k++){m=mOf(M[o2],M[o2+1],k);if(m<0)continue;var j=cur[m][tile[i]]++,a=BDET.src[m],q=j*BDS;
    a[q]=M[o2+3];a[q+1]=M[o2+4];a[q+2]=M[o2+5];a[q+3]=M[o2+6];a[q+4]=M[o2+7];a[q+5]=M[o2+8];a[q+6]=M[o2+9];a[q+7]=M[o2+10];a[q+8]=M[o2+11];a[q+9]=M[o2+12];a[q+10]=M[o2+13];
    BDET.sb[m][j]=M[o2+2];}}
  BDET.cnt=cnt;BDET.ty=ty;BDET.lod=new Uint8Array(NN);BDET.mods=n;
  if(!BDET.ms.length){
    var G=bdetGeos(),mat=bdetMat(),dm=new THREE.MeshDepthMaterial();
    dm.onBeforeCompile=function(sh){bdetVS(sh,false);};dm.customProgramCacheKey=function(){return 'bdetd';};
    [[0,true],[0,false],[1,false],[2,false]].forEach(function(c,mi){
      var g=new THREE.InstancedBufferGeometry();['position','aOff','normal','color'].forEach(function(nm){g.setAttribute(nm,G[c[0]].getAttribute(nm));});g.setIndex(G[c[0]].getIndex());g.userData.tri=G[c[0]].userData.tri;
      var me=new THREE.Mesh(g,mat);me.frustumCulled=false;me.castShadow=c[1];me.receiveShadow=true;me.customDepthMaterial=dm;me.raycast=function(){};me.visible=false;me.name='bdet'+mi;
      me.matrixAutoUpdate=false;BMESH.add(me);BDET.ms.push({me:me,g:g,cap:0,buf:null,n:0,st:null,en:null,ss:null});
    });
  }
  BDET.ms.forEach(function(o){o.st=new Int32Array(B.n).fill(-1);o.en=new Int32Array(B.n);o.ss=new Int32Array(B.n);});
  BDET.on=true;BDET.dirty=true;BDET.lx=1e9;BDET.dead=-1;BDET.ms0=Math.round(performance.now()-t0);
}
function bdetCap(o,n){
  if(o.buf&&n<=o.cap)return;
  var cap=Math.max(1024,Math.ceil(n*1.4)),ib=new THREE.InstancedInterleavedBuffer(new Float32Array(cap*BDS),BDS,1);ib.setUsage(THREE.DynamicDrawUsage);
  if(o.buf)o.g.dispose();   // starý buffer z GPU pryč (základní atributy se nahrají znovu, jsou malé)
  o.g.setAttribute('iP',new THREE.InterleavedBufferAttribute(ib,3,0));o.g.setAttribute('iN',new THREE.InterleavedBufferAttribute(ib,2,3));
  o.g.setAttribute('iS',new THREE.InterleavedBufferAttribute(ib,3,5));o.g.setAttribute('iC',new THREE.InterleavedBufferAttribute(ib,3,8));
  o.buf=ib;o.cap=cap;
}
function bdetFix(o,b,a,dst){   // stav budovy do instancí: zničená = nulový rozměr, poškozená = ztmavení jako budova (osmDamage)
  var bi=BINFO[BDET.B0+b];if(!bi)return;
  var f=bi.dead?0:(bi.hp<bi.maxhp?.42+.58*Math.max(0,bi.hp/bi.maxhp):1);if(f===1)return;
  if(bi.dead){a[dst+5]=a[dst+6]=a[dst+7]=0;}else{a[dst+8]*=f;a[dst+9]*=f;a[dst+10]*=f;}
}
function bdetBuild(L){
  var NN=BDET.NT*BDET.NT,tf=0,ts=0;
  for(var t=0;t<NN;t++){if(L[t]===2)tf++;else if(L[t]===1)ts++;}BDET.tiles=[tf,ts];
  BDET.ms.forEach(function(o,m){
    var want=(m===0||m===2)?2:1,c=BDET.cnt[m],src=BDET.src[m],sb=BDET.sb[m],n=0,t;
    for(t=0;t<NN;t++)if(L[t]===want)n+=c[t+1]-c[t];
    bdetCap(o,n);var a=o.buf.array,k=0;
    o.st.fill(-1);
    for(t=0;t<NN;t++){if(L[t]!==want)continue;var s0=c[t],s1=c[t+1];if(s1<=s0)continue;
      a.set(src.subarray(s0*BDS,s1*BDS),k*BDS);
      for(var j=s0;j<s1;j++,k++){var b=sb[j];if(o.st[b]<0){o.st[b]=k;o.ss[b]=j;}o.en[b]=k+1;}}
    for(var b2=0;b2<BDET.nb;b2++){if(o.st[b2]<0)continue;var bi=BINFO[BDET.B0+b2];if(!bi.dead&&!(bi.hp<bi.maxhp))continue;for(var q=o.st[b2];q<o.en[b2];q++)bdetFix(o,b2,a,q*BDS);}
    o.n=n;o.g.instanceCount=n;o.me.visible=n>0;
    o.buf.clearUpdateRanges();if(n){o.buf.addUpdateRange(0,n*BDS);o.buf.needsUpdate=true;}
    BDET.n[m]=n;BDET.tri[m]=n*o.g.userData.tri;
  });
}
function bdetUpd(b,fn){   // úprava instancí jedné budovy ve všech sítích
  if(!BDET.on||b.ru===undefined)return;
  BDET.ms.forEach(function(o){if(!o.st||o.st[b.ru]<0||!o.buf)return;var s=o.st[b.ru],e=o.en[b.ru];fn(o,s,e);o.buf.addUpdateRange(s*BDS,(e-s)*BDS);o.buf.needsUpdate=true;});
}
function bdetKill(b){bdetUpd(b,function(o,s,e){var a=o.buf.array;for(var q=s;q<e;q++)a[q*BDS+5]=a[q*BDS+6]=a[q*BDS+7]=0;});}
function bdetTint(b,f){bdetUpd(b,function(o,s,e){var a=o.buf.array,src=BDET.src[BDET.ms.indexOf(o)],j=o.ss[b.ru];for(var q=s;q<e;q++,j++){a[q*BDS+8]=src[j*BDS+8]*f;a[q*BDS+9]=src[j*BDS+9]*f;a[q*BDS+10]=src[j*BDS+10]*f;}});}
function bdetFrame(){
  if(!BDET.on)return;
  var now=performance.now(),off=!!window.__noBldDet;if(off!==BDET.off){BDET.off=off;BDET.dirty=true;}
  if(now-BDET.dt>1000){BDET.dt=now;var nd=0,dm=0;for(var i=0;i<BDET.nb;i++){var bi=BINFO[BDET.B0+i];if(bi.dead)nd++;else if(bi.hp<bi.maxhp)dm+=1-bi.hp/bi.maxhp;}if(nd<BDET.dead||dm<BDET.dmg-1e-3)BDET.dirty=true;BDET.dead=nd;BDET.dmg=dm;}   // nová hra (resetWorld): budovy zase stojí, ztmavení poškozených zmizí
  var cp=camera.position,cq=camera.quaternion,qk=cq.x*1.1+cq.y*2.3+cq.z*3.7+cq.w*5.9;
  var mv=Math.abs(cp.x-BDET.lx)+Math.abs(cp.y-BDET.ly)+Math.abs(cp.z-BDET.lz)>20||Math.abs(qk-BDET.lq)>.01;
  if(!(mv||BDET.dirty)||now-BDET.lt<150)return;
  BDET.lx=cp.x;BDET.ly=cp.y;BDET.lz=cp.z;BDET.lq=qk;BDET.lt=now;
  frustumUpdate();
  var NT=BDET.NT,TS=BDET.TS,ty=BDET.ty,c=BDET.cnt,L=new Uint8Array(NT*NT),ch=BDET.dirty,R0=BDETR[0]*BDETR[0],R1=BDETR[1]*BDETR[1];
  for(var tz=0;tz<NT;tz++)for(var tx=0;tx<NT;tx++){var t=tz*NT+tx;
    if(!off&&ty[2*t]<1e8){var x=-HALF+(tx+.5)*TS,z=-HALF+(tz+.5)*TS,dx=Math.max(0,Math.abs(cp.x-x)-TS/2),dz=Math.max(0,Math.abs(cp.z-z)-TS/2),y0=ty[2*t]-2,y1=ty[2*t+1]+2,dy=cp.y>y1?cp.y-y1:(cp.y<y0?y0-cp.y:0),d2=dx*dx+dz*dz+dy*dy;
      if(d2<R1&&inView(x,(y0+y1)/2,z,TS*.7072+(y1-y0)/2))L[t]=d2<R0?2:1;}
    if(L[t]!==BDET.lod[t])ch=true;}
  BDET.dirty=false;
  if(ch){BDET.lod=L;bdetBuild(L);}
}
window.__bldDet=function(){return {on:BDET.on,off:BDET.off,mods:BDET.mods||0,inst:BDET.n.slice(),tri:BDET.tri.slice(),tris:BDET.tri.reduce(function(a,b){return a+b;},0),tiles:BDET.tiles.slice(),range:BDETR.slice(),initMs:BDET.ms0,
  calls:BDET.ms.filter(function(o){return o.me.visible;}).length,
  refresh:function(){BDET.dirty=true;BDET.lt=-1e9;bdetFrame();},
  of:function(i){var b=BINFO[i],r={};if(!b||b.ru===undefined)return null;BDET.ms.forEach(function(o,m){var s=o.st?o.st[b.ru]:-1;if(s<0){r[m]=null;return;}var e=o.en[b.ru],z=0;for(var q=s;q<e;q++)if(o.buf.array[q*BDS+5]===0)z++;r[m]={n:e-s,zero:z};});return r;}};};
// ================= zničitelné budovy mapy =================
var BINFO=[],BMESH,BPOS0,BCOL0,TRI2B,BGRID={},BG=50,collapsing=[],bDirty={pos:[1e9,-1],col:[1e9,-1]},rubbleMat,DMGB=[];
var BTNAMES=['Rodinný dům','Bytový dům','Hala / sklad','Garáž / kůlna','Veřejná budova','Kostel','Zámek'];
function initBuildingData(){
  var g=BMESH.geometry;g.attributes.position.setUsage(THREE.DynamicDrawUsage);g.attributes.color.setUsage(THREE.DynamicDrawUsage);
  BPOS0=new Float32Array(g.attributes.position.array);BCOL0=new Float32Array(g.attributes.color.array);
  TRI2B=new Int32Array(g.index?g.index.count/3:g.attributes.position.count/3);   // beta2: indexovaná geometrie, trojúhelníky budovy t0..t1
  BINFO.forEach(function(b,i){
    for(var t=b.t0!==undefined?b.t0:b.v0/3;t<(b.t1!==undefined?b.t1:b.v1/3);t++)TRI2B[t]=i;
    var k=Math.floor((b.x+HALF)/BG)+'_'+Math.floor((b.z+HALF)/BG);(BGRID[k]||(BGRID[k]=[])).push(i);
  });
  rubbleMat=fogPatch(new THREE.MeshLambertMaterial({vertexColors:true}));
}
function bldNear(x,z,R,cb){
  var i0=Math.floor((x-R-40+HALF)/BG),i1=Math.floor((x+R+40+HALF)/BG),j0=Math.floor((z-R-40+HALF)/BG),j1=Math.floor((z+R+40+HALF)/BG);
  for(var i=i0;i<=i1;i++)for(var j=j0;j<=j1;j++){var a=BGRID[i+'_'+j];if(!a)continue;for(var k=0;k<a.length;k++){var b=BINFO[a[k]];if(!b.dead&&Math.hypot(b.x-x,b.z-z)<R+b.r)cb(b);}}
}
function markRange(rng,a,b){rng[0]=Math.min(rng[0],a);rng[1]=Math.max(rng[1],b);}
function osmDamage(b,amt){
  if(b.dead||!(amt>0))return;if(!isFinite(b.hp))b.hp=b.maxhp;
  b.hp-=amt;b.hitT=time;if(!LOADING)auHitB(b.x,b.z);   // zvuk zásahu budovy (jen zvuk)
  if(b.gq)garBldHit(b,amt);   // posádka budovy (38-budovy-vyska)
  if(DMGB.indexOf(b)<0)DMGB.push(b);
  var f=.42+.58*Math.max(0,b.hp/b.maxhp),ca=BMESH.geometry.attributes.color.array;
  for(var v=b.v0*3;v<b.v1*3;v++)ca[v]=BCOL0[v]*f;
  markRange(bDirty.col,b.v0*3,b.v1*3);bdetTint(b,f);
  if(b.hp<=0)destroyOSM(b);
}
function destroyOSM(b){
  b.dead=true;b.hp=0;PROPDIRTY=true;bdetKill(b);
  if(b.gq)garCollapse(b);   // zřícení s posádkou (38-budovy-vyska)
  if(!LOADING&&b.zlm!==undefined&&ZDMGT>=0)zonLmDead(b,ZDMGT);   // budova památky (kód RÚIAN z manifestu dominant) zničená týmem: prestiž (37-zony)
  var i=selection.indexOf(b);if(i>=0){selection.splice(i,1);refreshPanel();}
  i=DMGB.indexOf(b);if(i>=0)DMGB.splice(i,1);
  collapsing.push({b:b,t:0,pf:0,lmK:(b.lm!==undefined&&typeof m2LmAllDead==='function'&&m2LmAllDead(b.lm))?b.lm:-1});
  var vis=!LOADING&&visNow(b.x,b.z);if(vis)auCollapse(b.x,b.z,b.r);
  if(vis){var nb=Math.min(8,2+b.r/3);for(var k=0;k<nb;k++)(function(k){var f=function(){boom(b.x+(Math.random()-.5)*b.r,b.z+(Math.random()-.5)*b.r,b.h*.5*Math.random()+2,Math.min(14,b.r*.6+3)*(k<2?1:.6),0xff8a3a,1);};if(k<2)f();else fxLater(.2+(k-2)*.28+Math.random()*.2,f);})(k);shake=Math.max(shake,Math.min(.25,b.r/80));
    dustRing(b.x,b.z,Math.min(22,b.r*.9+5),Math.min(9,b.r*.35+3),Math.min(34,10+b.r|0),false);   // valivý mrak prachu do stran
    var nD=LOWQ?3:Math.min(26,6+(b.r|0));for(var q=0;q<nD;q++){var aa=Math.random()*6.283,sp=3+Math.random()*9;debrisAdd(b.x+Math.cos(aa)*b.r*.4,b.base+b.h*(.3+Math.random()*.6),b.z+Math.sin(aa)*b.r*.4,Math.cos(aa)*sp,2+Math.random()*7,Math.sin(aa)*sp,.3+Math.random()*.7,1,Math.random()<.3?1:0);}}
  // navigace: trosky jsou průchozí, ale pomalé
  var bb=bbox(b.p),i0=Math.floor((bb[0]+HALF)/CS)-1,i1=Math.floor((bb[2]+HALF)/CS)+1,j0=Math.floor((bb[1]+HALF)/CS)-1,j1=Math.floor((bb[3]+HALF)/CS)+1;
  for(var j=j0;j<=j1;j++)for(var ii=i0;ii<=i1;ii++){if(ii<1||j<1||ii>=NC-1||j>=NC-1)continue;var kk=j*NC+ii;if(NAVF[kk]&2){var cx=ii*CS-HALF+CS/2,cz=j*CS-HALF+CS/2;if(pip(cx,cz,b.p)||!NAV[kk]){NAVF[kk]=(NAVF[kk]&~2)|8;if(!(NAVF[kk]&1))NAV[kk]=6;}}}
  fldFix(i0,j0,i1,j1);   // povodeň (43-povoden): zbořeniště v zaplavené zóně zůstává pod vodou
  calcNAVV(i0-1,j0-1,i1+1,j1+1);
}
function makeRubble(b){
  var parts=[],n=Math.round(cl(b.area/22,4,26)),bb=bbox(b.p),hmax=Math.min(4.5,b.h*.3+1);
  var cols=b.typ===2||b.typ===3?[0x8e8b84,0x77746e,0x6a5e52]:(b.typ===1?[0xbab4a6,0x9e988a,0x837d70]:[0xc4b8a0,0x9a5a40,0x8a7e6c,0xa8452f]);
  var base=new THREE.CylinderGeometry(1,1.2,1,7);
  parts.push({g:base.clone().applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(b.x,b.base+1.5+hmax*.3,b.z),new THREE.Quaternion(),new THREE.Vector3(b.r*.85,hmax*.7,b.r*.85))),c:cols[0]});
  for(var k=0,t=0;k<n&&t<n*6;t++){
    var x=bb[0]+Math.random()*(bb[2]-bb[0]),z=bb[1]+Math.random()*(bb[3]-bb[1]);if(!pip(x,z,b.p))continue;k++;
    var s=1+Math.random()*2.6,g=Math.random()<.5?new THREE.BoxGeometry(s,s*.5,s*.8):new THREE.DodecahedronGeometry(s*.5,0);
    var q=new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.random()*.8,Math.random()*6,Math.random()*.8));
    parts.push({g:g.applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(x,H(x,z)+hmax*.35*Math.random()+.3,z),q,new THREE.Vector3(1,1,1))),c:cols[(Math.random()*cols.length)|0]});
  }
  for(k=0;k<Math.min(6,n/3);k++){var a=Math.random()*6.28,L=2+Math.random()*4;parts.push({g:new THREE.BoxGeometry(.25,.25,L).applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(b.x+Math.cos(a)*b.r*.4,b.base+2+hmax*.5,b.z+Math.sin(a)*b.r*.4),new THREE.Quaternion().setFromEuler(new THREE.Euler(.5,a,.2)),new THREE.Vector3(1,1,1))),c:0x4a3f36});}
  var m=new THREE.Mesh(mergeGeos(parts),rubbleMat);m.castShadow=true;m.receiveShadow=true;scene.add(m);b.rubble=m;
}
function updateCollapse(dt){
  if(!collapsing.length)return;
  var pa=BMESH.geometry.attributes.position.array;
  for(var i=collapsing.length-1;i>=0;i--){
    var c=collapsing[i],b=c.b;c.t+=dt/1.8;var k=Math.max(0,1-c.t*c.t),tilt=c.t*.08;
    for(var v=b.v0;v<b.v1;v++){var y0=BPOS0[v*3+1],x0=BPOS0[v*3],z0=BPOS0[v*3+2];var hh=y0-b.base;pa[v*3+1]=c.t>=1?b.base-6:b.base+hh*k;pa[v*3]=x0+(c.t<1?hh*tilt*(x0-b.x>0?1:-1)*.1:0);pa[v*3+2]=z0;}
    markRange(bDirty.pos,b.v0*3,b.v1*3);
    if(c.lmK>=0)m2LmScale(c.lmK,c.t>=1?0:k);   // model dominanty (36-mapa2) padá s budovou, jen vizuál
    c.pf-=dt;if(c.pf<=0&&visNow(b.x,b.z)){c.pf=.12;puff(b.x+(Math.random()-.5)*b.r*1.4,b.base+2+Math.random()*b.h*k,b.z+(Math.random()-.5)*b.r*1.4,0xc9b896,Math.min(6,b.r*.25+1.5),2.4,6);}
    if(c.t>=1){collapsing.splice(i,1);makeRubble(b);if(visNow(b.x,b.z)){addDecal(b.x,b.z,b.r*1.2+4);dustRing(b.x,b.z,Math.min(26,b.r+6),Math.min(10,b.r*.4+3),Math.min(26,8+b.r|0),true);}for(var q=0;q<6;q++)if(visNow(b.x,b.z))puff(b.x+(Math.random()-.5)*b.r,b.base+2,b.z+(Math.random()-.5)*b.r,0xb8a888,Math.min(8,b.r*.35+2),3.5,8);}
  }
}
function flushBuildings(){
  var g=BMESH.geometry;
  if(bDirty.pos[1]>=0){var a=g.attributes.position;a.clearUpdateRanges();a.addUpdateRange(bDirty.pos[0],bDirty.pos[1]-bDirty.pos[0]);a.needsUpdate=true;bDirty.pos=[1e9,-1];}
  if(bDirty.col[1]>=0){var c=g.attributes.color;c.clearUpdateRanges();c.addUpdateRange(bDirty.col[0],bDirty.col[1]-bDirty.col[0]);c.needsUpdate=true;bDirty.col=[1e9,-1];}
}
function pickBuilding(sx,sy){
  ray.setFromCamera({x:sx/innerWidth*2-1,y:-(sy/innerHeight)*2+1},camera);
  var hits=ray.intersectObject(BMESH,false),lm=typeof m2LmPick==='function'?m2LmPick(ray):null,k;   // beta2: model dominanty (36-mapa2) zastupuje své budovy RÚIAN
  if(lm){k=fogIdx(lm.b.x,lm.b.z);if(k<0||!EXPL[k])lm=null;}
  for(var i=0;i<hits.length;i++){if(lm&&hits[i].distance>lm.dist)break;var b=BINFO[TRI2B[hits[i].faceIndex]];if(b&&!b.dead){k=fogIdx(b.x,b.z);if(k>=0&&EXPL[k])return b;}}
  return lm?lm.b:null;
}
function areaDamage(x,z,R,amt){brgArea(x,z,R,amt);bldNear(x,z,R,function(b){var d=Math.max(0,Math.hypot(b.x-x,b.z-z)-b.r*.6);if(d<R)osmDamage(b,amt*(1-d/R*.6));});}
// lámání stromů vozidly
var TREE0=[],NAV0,NAVF0,TREES=[],TGRID={},TG=20,tDirty=[[1e9,-1],[1e9,-1],[1e9,-1]];
function crushTrees(u){
  var R=u.r*.85+.5,i0=Math.floor((u.x-R+HALF)/TG),i1=Math.floor((u.x+R+HALF)/TG),j0=Math.floor((u.z-R+HALF)/TG),j1=Math.floor((u.z+R+HALF)/TG);
  for(var i=i0;i<=i1;i++)for(var j=j0;j<=j1;j++){var a=TGRID[i+'_'+j];if(!a)continue;
    for(var k=0;k<a.length;k++){var t=a[k];if(t.down||Math.hypot(t.x-u.x,t.z-u.z)>R)continue;t.down=1;
      var im=TREES[t.kind],m=new THREE.Matrix4(),q=new THREE.Quaternion().setFromEuler(new THREE.Euler(1.45,u.face+(Math.random()-.5)*.6,0,'YXZ'));
      m.compose(new THREE.Vector3(t.x,H(t.x,t.z)+.4,t.z),q,new THREE.Vector3(t.s,t.s,t.s));im.setMatrixAt(t.i,m);markRange(tDirty[t.kind],t.i*16,t.i*16+16);if(t.hid)NATDIRTY=true;
      if(u.team===ME||visNow(t.x,t.z))puff(t.x,H(t.x,t.z)+2,t.z,0x8a8a5a,1.2,1,2);
    }}
}
function flushTrees(){for(var k=0;k<3;k++){if(tDirty[k][1]<0||!TREES[k])continue;var a=TREES[k].instanceMatrix;a.clearUpdateRanges();a.addUpdateRange(tDirty[k][0],tDirty[k][1]-tDirty[k][0]);a.needsUpdate=true;tDirty[k]=[1e9,-1];}}



// ---------- stromy ----------
function mergeGeos(list,wx){
  var P=[],N=[],C=[];
  list.forEach(function(it){
    var g=it.g.index?it.g.toNonIndexed():it.g,p=g.attributes.position,n=g.attributes.normal,c=new THREE.Color(it.c);
    for(var i=0;i<p.count;i++){P.push(p.getX(i),p.getY(i),p.getZ(i));N.push(n.getX(i),n.getY(i),n.getZ(i));C.push(c.r,c.g,c.b);}
  });
  if(wx){
    var mn=1e9,mx=-1e9,i,nv=P.length/3;for(i=1;i<P.length;i+=3){if(P[i]<mn)mn=P[i];if(P[i]>mx)mx=P[i];}
    var hh=Math.max(.6,mx-mn);
    for(i=0;i<nv;i++){
      var fi=i-i%3,sd=Math.sin(P[fi*3]*12.9898+P[fi*3+1]*78.233+P[fi*3+2]*37.719)*43758.5453,jj=.93+.14*(sd-Math.floor(sd));
      var y=(P[i*3+1]-mn)/hh,ny=N[i*3+1],vert=1-Math.min(1,Math.abs(ny)),f=jj*(1+.08*Math.max(0,ny)),d=0;
      if(wx===2){var low=Math.max(0,1-y/.3);f*=1-.24*low*vert;d=low*vert*.3;}
      C[i*3]=C[i*3]*f*(1-d)+.62*d*f;C[i*3+1]=C[i*3+1]*f*(1-d)+.54*d*f;C[i*3+2]=C[i*3+2]*f*(1-d)+.40*d*f;
    }
  }
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(N,3));g.setAttribute('color',new THREE.Float32BufferAttribute(C,3));
  return g;
}
// Primitivní stromy (daleko a mimo okruh modelů) mají siluetu, velikost a barvu Quaternius modelů, které je v okruhu LOD nahrazují:
// jehličnan = štíhlý trojitý kužel 14 m (borovice/smrk 13–17 m), listnáč = nepravidelná koruna ze tří koulí, kmen 3,4 m, výška 10 m, koruna ±3,3 m (dub 11 m, bříza 13 m).
// Barvy: TTONE = střední barva koruny z vrcholů GLB (lineárně, ×1,3 jako instanceColor modelů, ×1,35 na ztrátu přechodu a ploché stínování), kmen = barva kmene GLB; instanceColor nese jen tón koruny.
var TTONE=[[.11,.19,.011],[.24,.33,.019]],TTRUNK=[.2,.09,.05];
function treeJit(g,amp,seed){var p=g.attributes.position;for(var i=0;i<p.count;i++){var x=p.getX(i),y=p.getY(i),z=p.getZ(i),h=Math.sin(x*91.7+y*53.3+z*17.1+seed)*43758.5;h-=Math.floor(h);var f=1-amp+2*amp*h;p.setXYZ(i,x*f,y*f,z*f);}p.needsUpdate=true;return g;}
function treeTone(g,kind,y0,y1){   // kmen (část s barvou < 0,9) dostane barvu kmene vydělenou tónem koruny (instanceColor ho násobí zpět), koruna svislý přechod tmavší dole
  var c=g.attributes.color,p=g.attributes.position,T=TTONE[kind];
  for(var i=0;i<c.count;i++){
    if(c.getX(i)<.9)c.setXYZ(i,TTRUNK[0]/T[0],TTRUNK[1]/T[1],TTRUNK[2]/T[2]);
    else{var f=.68+.4*cl((p.getY(i)-y0)/(y1-y0),0,1);c.setXYZ(i,f,f,f);}
  }
  c.needsUpdate=true;return g;
}
function buildTrees(){
  var con=treeTone(mergeGeos([{g:new THREE.CylinderGeometry(.25,.36,3.8,5).translate(0,1.9,0),c:0x5a4330},
    {g:new THREE.ConeGeometry(3.2,7,7,1,true).translate(0,6,0),c:0xffffff},{g:new THREE.ConeGeometry(2.4,6.5,7,1,true).translate(0,8.75,0),c:0xffffff},{g:new THREE.ConeGeometry(1.5,5.5,7,1,true).translate(0,11.75,0),c:0xffffff}]),0,2.5,14.5);
  var dec=treeTone(mergeGeos([{g:new THREE.CylinderGeometry(.28,.4,3.6,5).translate(0,1.8,0),c:0x5a4330},
    {g:treeJit(new THREE.IcosahedronGeometry(2.4,0),.14,1).translate(0,6.8,0),c:0xffffff},{g:treeJit(new THREE.IcosahedronGeometry(1.9,0),.14,2).translate(1.1,8.1,.6),c:0xffffff},{g:treeJit(new THREE.IcosahedronGeometry(1.8,0),.14,3).translate(-1.0,6.3,-.8),c:0xffffff}]),1,4,10.5);
  var br=[{g:new THREE.CylinderGeometry(.2,.34,7,5).translate(0,3.5,0),c:0xffffff}];
  [[4.2,.7,0],[5.3,-.8,2.1],[6.2,.6,4.0],[3.4,-.55,3.1],[6.8,-.4,1.0]].forEach(function(q){br.push({g:new THREE.CylinderGeometry(.05,.13,3.4,4).translate(0,1.7,0).rotateZ(q[1]).rotateY(q[2]).translate(0,q[0],0),c:0xffffff});});
  var dead=mergeGeos(br);
  var MAXN=Math.round((LOWQ?9000:26000)*Math.min(2.2,(HALF/2000)*(HALF/2000)));
  var list=[[],[],[]];
  function add(x,z,kind){
    if(Math.abs(x)>HALF-3||Math.abs(z)>HALF-3)return;
    var c=navCell(x,z);if(c<0)return;var f=NAVF[c];
    if(f&1||f&2||f&4)return; // voda, budova, silnice
    if(kind===1&&Math.random()<.4)kind=2;else if(kind===0&&Math.random()<.14)kind=2;
    list[kind].push(x,z);
  }
  var total=0;
  if(MAPD.tr){   // beta2: skutečné stromy IPR + OSM a výplň lesů z dat (vector-worker), keře se v bitvě nekreslí
    for(var tq=0;tq<MAPD.tr.length;tq+=4){var tk2=MAPD.tr[tq+2];if(tk2!==3)add(MAPD.tr[tq],MAPD.tr[tq+1],tk2===1?0:1);}
  }else MAPD.a.forEach(function(a){
    var dens={forest:1/70,scrub:1/170,park:1/320,cemet:1/260,orchard:1/110,allot:1/450,resid:1/900}[a[0]];if(!dens)return;
    var rs=ringsOf(a),b=bboxR(rs),hit=0;
    b=[Math.max(b[0],-HALF),Math.max(b[1],-HALF),Math.min(b[2],HALF),Math.min(b[3],HALF)];if(b[2]<=b[0]||b[3]<=b[1])return;
    for(var i=0;i<200;i++)if(pipR(b[0]+Math.random()*(b[2]-b[0]),b[1]+Math.random()*(b[3]-b[1]),rs))hit++;
    var area=(b[2]-b[0])*(b[3]-b[1])*hit/200;
    var cnt=Math.min(14000,Math.round(area*dens));
    for(var k=0,t=0;k<cnt&&t<cnt*4;t++){
      var x=b[0]+Math.random()*(b[2]-b[0]),z=b[1]+Math.random()*(b[3]-b[1]);
      if(!pipR(x,z,rs))continue;k++;
      add(x,z,a[0]==='forest'?(Math.random()<.45?0:1):(a[0]==='orchard'?1:(Math.random()<.25?0:1)));
    }
  });
  // stromy podél potoků
  if(!MAPD.tr)MAPD.w.forEach(function(w){var p=pts(w[1],1);for(var i=0;i<p.length-1;i++){var a=p[i],b=p[i+1],L=Math.hypot(b[0]-a[0],b[1]-a[1]);for(var s=0;s<L;s+=9){if(Math.random()<.6){var t=s/L,o=(Math.random()*2-1)*7;add(a[0]+(b[0]-a[0])*t+o,a[1]+(b[1]-a[1])*t+(Math.random()*2-1)*7,1);}}}});
  list.forEach(function(L){for(var i=L.length/2-1;i>0;i--){var j=Math.floor(Math.random()*(i+1)),tx=L[i*2],tz=L[i*2+1];L[i*2]=L[j*2];L[i*2+1]=L[j*2+1];L[j*2]=tx;L[j*2+1]=tz;}});
  var m4=new THREE.Matrix4(),q=new THREE.Quaternion(),s=new THREE.Vector3(),p3=new THREE.Vector3(),c=new THREE.Color(),ax=new THREE.Vector3(0,1,0);
  [con,dec,dead].forEach(function(geo,kind){
    var L=list[kind],n=Math.min(L.length/2,MAXN*[.35,.42,.3][kind])|0;
    var im=new THREE.InstancedMesh(geo,fogPatch(new THREE.MeshLambertMaterial({vertexColors:true})),n);
    for(var i=0;i<n;i++){
      var x=L[i*2],z=L[i*2+1],sc=.7+Math.random()*.7;
      q.setFromAxisAngle(ax,Math.random()*6.28);p3.set(x,H(x,z)-.3,z);s.set(sc,sc*(.85+Math.random()*.35),sc);
      m4.compose(p3,q,s);im.setMatrixAt(i,m4);var tr={x:x,z:z,s:sc,i:i,kind:kind};var tk=Math.floor((x+HALF)/TG)+'_'+Math.floor((z+HALF)/TG);(TGRID[tk]||(TGRID[tk]=[])).push(tr);
      if(kind<2){var tv=.85+Math.random()*.3,td=kind?Math.random()*.4:Math.random()*.15,tt=TTONE[kind];c.setRGB(tt[0]*tv*(1+td*.9),tt[1]*tv*(1-td*.25),tt[2]*tv*(1+td));}else c.setHSL(.07+Math.random()*.03,.16,.34+Math.random()*.12,THREE.SRGBColorSpace);   // koruna: tón GLB, jen mírně proschlá (td), bez jasně zelených fleků
      im.setColorAt(i,c);
    }
    im.instanceMatrix.needsUpdate=true;if(im.instanceColor)im.instanceColor.needsUpdate=true;
    im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);TREES[kind]=im;TREE0[kind]=new Float32Array(im.instanceMatrix.array);
    im.castShadow=true;im.receiveShadow=false;scene.add(im);total+=n;
  });
  return total;
}

// ---------- stromy z glTF (Kenney Nature Kit, CC0): LOD kolem kamery (fáze 4, úkol 3) ----------
// Dnešní instancované primitivní stromy zůstávají (daleko, na low a jako fallback). Blízké stromy kind 0/1 (do NATR m od středu pohledu, nejvýš NATCAP kusů, nejbližší první)
// se v primitivním InstancedMesh skryjí (matice s nulovým měřítkem) a nakreslí je InstancedMesh s modelem (jedna varianta = jeden mesh, matice a instanceColor převzaté z primitiva).
// Přepočet jen při posunu kamery o NATHYS m, při zničení stromu a po resetu světa. Bez Math.random (varianta podle hashe indexu). Barvy: koruna šedobílá × instanceColor, kmen hnědý.
var NATV=[{f:'conifer_tall',kind:0,w:60,h:14,r:2.7},{f:'conifer_round',kind:0,w:40,h:13,r:3.2},{f:'leaf_default',kind:1,w:45,h:11,r:3.4},{f:'leaf_oak',kind:1,w:35,h:11,r:3.8},{f:'leaf_fat',kind:1,w:20,h:10,r:3.6}];
var NATR=Q==='mid'?140:220,NATCAP=Q==='mid'?1500:2500,NATHYS=25,NATG={},NATM=[],NATSET=[],NATLX=1e9,NATLZ=1e9,NATLY=0,NATLD=1,NATDIRTY=true,NATOFF=null,NATPK=[null,null,null],NATSTAMP=0,NATLT=-1e9;
function natDispose(gltf){gltf.scene.traverse(function(o){if(o.geometry)o.geometry.dispose();var ms=o.material?(Array.isArray(o.material)?o.material:[o.material]):[];ms.forEach(function(m){for(var k in m){if(m[k]&&m[k].isTexture)m[k].dispose();}m.dispose();});});}
window.__natGlb={};NATV.forEach(function(v){window.__natGlb[v.f]=LOWQ?'skip':'loading';});
// Pohledový jehlan kamery (fáze 9): modely stromů a podrost se vybírají jen z toho, co je ve výhledu (instance se jinak kreslí všechny, i mimo obraz). Rezerva FRM m proti probliknutí při posunu.
var EFR=new THREE.Frustum(),EFM=new THREE.Matrix4(),FRM=14;
function frustumUpdate(){camera.updateMatrixWorld();EFM.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);EFR.setFromProjectionMatrix(EFM);}
function inView(x,y,z,r){var p=EFR.planes;for(var i=0;i<6;i++){var n=p[i].normal;if(n.x*x+n.y*y+n.z*z+p[i].constant<-r)return false;}return true;}
// ---------- prostředí z glTF (fáze 9: Quaternius Stylized Nature MegaKit, CC0) ----------
// ENVF: t='tree' = strom s LOD (kind 0 jehličnan, 1 listnáč, 2 suchý; w = váha varianty), t='u' = podrost/skály po dlaždicích (g: 0 keř, 1 tráva, 2 drobný kámen, 3 velká skála).
// Rozmístění podrostu je čistě vizuální a deterministické (hash dlaždice, žádné Math.random ani SRND, žádný vliv na simulaci a navigaci).
var ENVF=[
  {f:'tree_pine_a',t:'tree',kind:0,w:50},{f:'tree_spruce_a',t:'tree',kind:0,w:50},
  {f:'tree_round_a',t:'tree',kind:1,w:60},{f:'tree_birch_a',t:'tree',kind:1,w:40},
  {f:'bush_a',t:'u',g:0,w:100},{f:'grass_b',t:'u',g:1,w:100,up:1},
  {f:'rock_big_a',t:'u',g:3,w:100,low:1}
];
var ENVG={},ENVDONE=false,ENVHAVE=[0,0,0];
window.__envGlb={};ENVF.forEach(function(v){window.__envGlb[v.f]=(LOWQ&&!v.low)?'skip':'loading';});
var NATTRI=Q==='mid'?110000:200000;   // rozpočet trojúhelníků modelů stromů (nejbližší první)
// Nulová nebo nekonečná normála (degenerovaný trojúhelník) dá ve fragment shaderu NaN, bloom ho rozmaže do černého blikání.
// Vrchol s délkou normály < 1e-4 dostane normálu svého trojúhelníku, při degenerovaném trojúhelníku (0,1,0). N, P: pole xyz, I: index nebo null (neindexovaná geometrie).
function fixNormalArr(N,P,I){
  var n=N.length/3,tri=null,fixed=0;
  for(var i=0;i<n;i++){
    var x=N[i*3],y=N[i*3+1],z=N[i*3+2],l=x*x+y*y+z*z;
    if(l>=1e-8&&l<Infinity)continue;
    if(I&&!tri){tri=new Int32Array(n).fill(-1);for(var t=0;t<I.length;t++)if(tri[I[t]]<0)tri[I[t]]=t-t%3;}
    var t0=I?tri[i]:i-i%3,nx=0,ny=1,nz=0;
    if(t0>=0){
      var a=(I?I[t0]:t0)*3,b=(I?I[t0+1]:t0+1)*3,c=(I?I[t0+2]:t0+2)*3,
          ex=P[b]-P[a],ey=P[b+1]-P[a+1],ez=P[b+2]-P[a+2],fx=P[c]-P[a],fy=P[c+1]-P[a+1],fz=P[c+2]-P[a+2],
          cx=ey*fz-ez*fy,cy=ez*fx-ex*fz,cz=ex*fy-ey*fx,cl=Math.sqrt(cx*cx+cy*cy+cz*cz);
      if(cl>1e-12){nx=cx/cl;ny=cy/cl;nz=cz/cl;}
    }
    N[i*3]=nx;N[i*3+1]=ny;N[i*3+2]=nz;fixed++;
  }
  return fixed;
}
function fixNormals(g){
  var na=g.attributes.normal,pa=g.attributes.position;if(!na||!pa)return 0;
  var f=fixNormalArr(na.array,pa.array,g.index?g.index.array:null);if(f)na.needsUpdate=true;return f;
}
function natPrep(gltf,cfg){
  var root=gltf.scene,P=[],N=[],T=[],I=[],v=new THREE.Vector3(),nm3=new THREE.Matrix3(),mnY=1e9,mxY=-1e9,mxR=0,base=0;
  root.updateMatrixWorld(true);
  root.traverse(function(o){
    if(!o.isMesh||!o.geometry.attributes.position)return;
    var g=o.geometry,pos=g.attributes.position,nor=g.attributes.normal,m0=Array.isArray(o.material)?o.material[0]:o.material,trunk=/wood|bark|trunk/i.test(m0.name||'');
    nm3.getNormalMatrix(o.matrixWorld);
    for(var i=0;i<pos.count;i++){
      v.fromBufferAttribute(pos,i).applyMatrix4(o.matrixWorld);P.push(v.x,v.y,v.z);T.push(trunk?1:0);
      if(v.y<mnY)mnY=v.y;if(v.y>mxY)mxY=v.y;mxR=Math.max(mxR,Math.hypot(v.x,v.z));
      if(nor){v.fromBufferAttribute(nor,i).applyMatrix3(nm3).normalize();N.push(v.x,v.y,v.z);}else N.push(0,1,0);
    }
    if(g.index)for(i=0;i<g.index.count;i++)I.push(g.index.getX(i)+base);else for(i=0;i<pos.count;i++)I.push(i+base);
    base+=pos.count;
  });
  if(!P.length||mxY-mnY<1e-4||mxR<1e-4)throw new Error('prázdný model');
  var sy=cfg.h/(mxY-mnY),sx=cfg.r/mxR,n=P.length/3,C=new Float32Array(n*3),tc=new THREE.Color(0x5a4330);
  for(var k=0;k<n;k++){
    var y=(P[k*3+1]-mnY)*sy;P[k*3]*=sx;P[k*3+1]=y;P[k*3+2]*=sx;
    var nx=N[k*3]/sx,ny=N[k*3+1]/sy,nz=N[k*3+2]/sx,nl=Math.hypot(nx,ny,nz)||1;N[k*3]=nx/nl;N[k*3+1]=ny/nl;N[k*3+2]=nz/nl;
    if(T[k]){C[k*3]=tc.r;C[k*3+1]=tc.g;C[k*3+2]=tc.b;}
    else{var sh=.74+.26*Math.min(1,y/cfg.h);C[k*3]=C[k*3+1]=C[k*3+2]=sh;}
  }
  fixNormalArr(N,P,I);
  var g2=new THREE.BufferGeometry();g2.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g2.setAttribute('normal',new THREE.Float32BufferAttribute(N,3));g2.setAttribute('color',new THREE.BufferAttribute(C,3));g2.setIndex(I);
  return g2;
}
// Model prostředí (neindexované POSITION + COLOR_0, bez normál): slije meshe, spočítá ploché normály (tráva: svislé), barvy zůstanou z vrcholů.
function envPrep(gltf,cfg){
  var root=gltf.scene,P=[],C=[],v=new THREE.Vector3();root.updateMatrixWorld(true);
  root.traverse(function(o){
    if(!o.isMesh||!o.geometry.attributes.position)return;
    var g=o.geometry,pos=g.attributes.position,col=g.attributes.color,idx=g.index,n=idx?idx.count:pos.count;
    for(var k=0;k<n;k++){
      var i=idx?idx.getX(k):k;v.fromBufferAttribute(pos,i).applyMatrix4(o.matrixWorld);P.push(v.x,v.y,v.z);
      if(col)C.push(col.getX(i),col.getY(i),col.getZ(i));else C.push(.6,.6,.6);
    }
  });
  if(!P.length||P.length%9)throw new Error('prázdný model');
  var N=new Float32Array(P.length);
  for(var t=0;t<P.length;t+=9){
    var ex=P[t+3]-P[t],ey=P[t+4]-P[t+1],ez=P[t+5]-P[t+2],fx=P[t+6]-P[t],fy=P[t+7]-P[t+1],fz=P[t+8]-P[t+2],
        nx=ey*fz-ez*fy,ny=ez*fx-ex*fz,nz=ex*fy-ey*fx,nl=Math.sqrt(nx*nx+ny*ny+nz*nz);
    if(cfg.up||nl<1e-12){nx=0;ny=1;nz=0;}else{nx/=nl;ny/=nl;nz/=nl;}
    for(var q=0;q<3;q++){N[t+q*3]=nx;N[t+q*3+1]=ny;N[t+q*3+2]=nz;}
  }
  var g2=new THREE.BufferGeometry();g2.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g2.setAttribute('normal',new THREE.BufferAttribute(N,3));g2.setAttribute('color',new THREE.Float32BufferAttribute(C,3));
  g2.userData.tris=P.length/9;return g2;
}
async function envLoad(loader){   // souběžně (ne po jednom souboru)
  await Promise.all(ENVF.map(async function(cfg){
    if(window.__envGlb[cfg.f]!=='loading')return;
    try{
      await ppGate();var res=await fetch(new URL('./assets/models/env/'+cfg.f+'.glb',location.href).href,{priority:'low'});if(!res.ok)throw new Error('HTTP '+res.status);
      var ab=await res.arrayBuffer();await ugCpu(async function(){var gl=await loader.parseAsync(ab,'');await ugYield();ENVG[cfg.f]=envPrep(gl,cfg);natDispose(gl);});window.__envGlb[cfg.f]='ok';if(cfg.t==='tree')ENVHAVE[cfg.kind]++;
    }catch(err){window.__envGlb[cfg.f]='fail';console.warn('glTF prostředí '+cfg.f+' se nenačetlo, zůstává dnešní vzhled:',err&&err.message);}
  }));
  ENVDONE=true;
}
async function natLoad(){
  var mod;
  try{mod=await import('three/addons/loaders/GLTFLoader.js');}catch(err){console.warn('GLTFLoader se nenačetl, zůstávají primitivní stromy:',err&&err.message);NATV.forEach(function(v){window.__natGlb[v.f]=LOWQ?'skip':'fail';});ENVF.forEach(function(v){if(window.__envGlb[v.f]==='loading')window.__envGlb[v.f]='fail';});ENVDONE=true;return;}
  var loader=new mod.GLTFLoader();
  await envLoad(loader);
  if(LOWQ)return;   // na low zůstávají primitivní stromy (načítají se jen velké skály)
  await Promise.all(NATV.map(async function(cfg){
    if(ENVHAVE[cfg.kind]){window.__natGlb[cfg.f]='skip';return;}   // nové modely stromů tohoto druhu mají přednost, Kenney je záloha
    try{
      await ppGate();var res=await fetch(new URL('./assets/models/nature/'+cfg.f+'.glb',location.href).href,{priority:'low'});if(!res.ok)throw new Error('HTTP '+res.status);
      var ab=await res.arrayBuffer();await ugCpu(async function(){var gl=await loader.parseAsync(ab,'');await ugYield();NATG[cfg.f]=natPrep(gl,cfg);natDispose(gl);});window.__natGlb[cfg.f]='ok';
    }catch(err2){window.__natGlb[cfg.f]='fail';console.warn('glTF strom '+cfg.f+' se nenačetl, zůstávají primitivní stromy:',err2&&err2.message);}
  }));
  treeLodInit();
}
function treeLodInit(){
  if(NATM.length||!TREES[0]||!TREES[1])return;   // modely i buildTrees musí být hotové, volá se z obou míst
  if(!ENVDONE||!NATV.every(function(v){var q=window.__natGlb[v.f];return q==='ok'||q==='fail'||q==='skip';}))return;
  treeFarInit();
  var mat=null;
  NATV.concat(ENVF.filter(function(v){return v.t==='tree';})).forEach(function(cfg,vi){
    var env=cfg.t==='tree',geo=env?ENVG[cfg.f]:NATG[cfg.f];
    if(!geo)return;
    var mt;if(env){mt=envMat();}else{if(!mat)mat=fogPatch(new THREE.MeshLambertMaterial({vertexColors:true}));mt=mat;}
    var im=new THREE.InstancedMesh(geo,mt,NATCAP);im.count=0;im.visible=false;im.frustumCulled=false;im.castShadow=true;im.receiveShadow=false;
    im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);im.setColorAt(0,new THREE.Color(1,1,1));im.instanceColor.setUsage(THREE.DynamicDrawUsage);
    scene.add(im);NATM.push({cfg:cfg,vi:vi,im:im,n:0,tris:env?geo.userData.tris:0});
  });
  if(!NATM.length)return;
  for(var pk=0;pk<3;pk++){var pl=NATM.filter(function(m){return m.cfg.kind===pk;}),cum=[],ac=0;var pe=pl.filter(function(m){return m.cfg.t==='tree';});if(pe.length)pl=pe;pl.forEach(function(m){ac+=m.cfg.w;cum.push(ac);});NATPK[pk]=pl.length?{list:pl,cum:cum,tot:ac}:null;}
  var rc=Math.ceil(NATR/TG),o=[];for(var di=-rc;di<=rc;di++)for(var dj=-rc;dj<=rc;dj++){var d=Math.hypot(di,dj);if(d<=rc+.5)o.push([di,dj,d]);}
  o.sort(function(a,b){return a[2]-b[2];});NATOFF=o;NATDIRTY=true;
}
// Daleký LOD stromů (C1, v13.6): primitivní InstancedMesh (celá mapa, kreslí se vždy všechny instance) dostane místo kuželů a koulí zjednodušenou geometrii stejného modelu,
// jakým jsou stromy v okruhu NATR, takže předěl blízký model / daleký strom zmizí (stejná silueta, barvy z vrcholů a stejný odstín instance). Zjednodušení = shlukování vrcholů
// do mřížky (průměr polohy, barvy a normál), mřížka se zhrubuje, dokud trojúhelníků není nejvýš cíl. Bez nových závislostí, bez Math.random. Kind 2 (suché) zůstává primitivem.
function envLod1(geo,maxTri){
  var P=geo.attributes.position.array,N=geo.attributes.normal.array,C=geo.attributes.color.array,n=P.length/3,i,mn=[1e9,1e9,1e9],mx=[-1e9,-1e9,-1e9];
  for(i=0;i<n;i++)for(var a=0;a<3;a++){var v=P[i*3+a];if(v<mn[a])mn[a]=v;if(v>mx[a])mx[a]=v;}
  var ext=Math.max(mx[0]-mn[0],mx[1]-mn[1],mx[2]-mn[2]),best=null;
  for(var div=18;div>=3;div-=1){   // od jemné mřížky po hrubou; bere se první, která se vejde do cíle
    var cs=ext/div,map=new Map(),vid=new Int32Array(n),cnt=[],sp=[],sn=[],sc=[],k=0;
    for(i=0;i<n;i++){
      var key=(Math.floor((P[i*3]-mn[0])/cs)*64+Math.floor((P[i*3+1]-mn[1])/cs))*64+Math.floor((P[i*3+2]-mn[2])/cs),id=map.get(key);
      if(id===undefined){id=k++;map.set(key,id);cnt.push(0);sp.push(0,0,0);sn.push(0,0,0);sc.push(0,0,0);}
      vid[i]=id;cnt[id]++;for(var b=0;b<3;b++){sp[id*3+b]+=P[i*3+b];sn[id*3+b]+=N[i*3+b];sc[id*3+b]+=C[i*3+b];}
    }
    var seen=new Set(),ix=[];
    for(i=0;i<n;i+=3){
      var a0=vid[i],a1=vid[i+1],a2=vid[i+2];if(a0===a1||a1===a2||a0===a2)continue;
      var tk=[a0,a1,a2].sort(function(x,y){return x-y;}),kk=(tk[0]*8192+tk[1])*8192+tk[2];   // do 8192 shluků
      if(seen.has(kk))continue;seen.add(kk);ix.push(a0,a1,a2);
    }
    if(ix.length/3>maxTri&&div>3)continue;
    best={k:k,cnt:cnt,sp:sp,sn:sn,sc:sc,ix:ix};break;
  }
  var K=best.k,pp=new Float32Array(K*3),nn=new Float32Array(K*3),cc=new Float32Array(K*3);
  for(i=0;i<K;i++){var c=best.cnt[i],nl=Math.hypot(best.sn[i*3],best.sn[i*3+1],best.sn[i*3+2])||1;
    for(var d=0;d<3;d++){pp[i*3+d]=best.sp[i*3+d]/c;nn[i*3+d]=best.sn[i*3+d]/nl;cc[i*3+d]=best.sc[i*3+d]/c;}}
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(pp,3));g.setAttribute('normal',new THREE.BufferAttribute(nn,3));g.setAttribute('color',new THREE.BufferAttribute(cc,3));
  g.setIndex(new THREE.BufferAttribute(new Uint16Array(best.ix),1));g.userData.tris=best.ix.length/3;return g;
}
var TFAR=false;
function treeFarInit(){
  if(TFAR||LOWQ||!ENVDONE||window.__noTreeFar||typeof TREES==='undefined')return;
  var any=false,kind,tri=Q==='mid'?80:140;
  for(kind=0;kind<2;kind++){
    var T=TREES[kind],cfg=ENVF.filter(function(v){return v.t==='tree'&&v.kind===kind&&ENVG[v.f];})[0];
    if(!T||!cfg||!T.instanceColor)continue;
    var g=envLod1(ENVG[cfg.f],tri),old=T.geometry;T.geometry=g;T.material=envMat();
    if(typeof CSMT!=='undefined'&&CSMT[kind])CSMT[kind].im.forEach(function(m){m.geometry=g;m.material=T.material;});   // stínové proxy (js/10) sdílejí geometrii
    old.dispose();
    var ca=T.instanceColor.array;   // odstín stejně jako u modelu v okruhu LOD (treeLodRefresh)
    for(var i=0;i<T.count;i++){var th=((Math.imul(i+7,2246822519)>>>8&255)/255*.34+.84)*1.3;ca[i*3]=th;ca[i*3+1]=th*.98;ca[i*3+2]=th*.9;}
    T.instanceColor.needsUpdate=true;any=true;window.__treeFar=window.__treeFar||{};window.__treeFar[kind]=g.userData.tris;
  }
  TFAR=any;
}
function natPick(t,kind){   // deterministická varianta podle indexu stromu (předpočítané kumulativní váhy)
  var pk=NATPK[kind];if(!pk)return null;
  var x=((Math.imul(t.i+1,2654435761)>>>16)%100)/100*pk.tot;
  for(var i=0;i<pk.cum.length;i++)if(x<pk.cum[i])return pk.list[i];
  return pk.list[pk.list.length-1];
}
function treeLodRefresh(fr){   // fr: vybírat jen stromy v pohledu (automatika); ladicí refresh() bere všechny kolem kamery
  var i,t,k,old=NATSET,stamp=++NATSTAMP;if(fr)frustumUpdate();
  NATSET=[];NATM.forEach(function(m){m.n=0;});
  var ci=Math.floor((cam.x+HALF)/TG),cj=Math.floor((cam.z+HALF)/TG),tot=0,triN=0;
  outer:for(var oi=0;oi<NATOFF.length;oi++){
    var a=TGRID[(ci+NATOFF[oi][0])+'_'+(cj+NATOFF[oi][1])];if(!a)continue;
    for(k=0;k<a.length;k++){
      t=a[k];if(!NATPK[t.kind]||t.down)continue;   // druh bez modelu (suchý strom) zůstává primitivem
      if(fr&&!inView(TREE0[t.kind][t.i*16+12],TREE0[t.kind][t.i*16+13]+6,TREE0[t.kind][t.i*16+14],FRM+8+cam.dist*.08))continue;
      if(tot>=NATCAP||triN>=NATTRI)break outer;
      var m=natPick(t,t.kind);if(!m)continue;
      var src=TREE0[t.kind],so=t.i*16,ca=TREES[t.kind].instanceColor.array,e=m.im.instanceMatrix.array,col=m.im.instanceColor.array,q;
      for(q=0;q<16;q++)e[m.n*16+q]=src[so+q];
      if(m.cfg.t==='tree'){var th=((Math.imul(t.i+7,2246822519)>>>8&255)/255*.34+.84)*1.3;col[m.n*3]=th;col[m.n*3+1]=th*.98;col[m.n*3+2]=th*.9;triN+=m.tris;}   // modely mají barvy ve vrcholech: jen jemný odstín podle hashe
      else{col[m.n*3]=ca[t.i*3];col[m.n*3+1]=ca[t.i*3+1];col[m.n*3+2]=ca[t.i*3+2];}
      m.n++;tot++;t.hs=stamp;
      if(!t.hid){var pa=TREES[t.kind].instanceMatrix.array;for(q=0;q<16;q++)pa[so+q]=0;pa[so+12]=src[so+12];pa[so+13]=src[so+13];pa[so+14]=src[so+14];pa[so+15]=1;   // skryto: nulové měřítko
        markRange(tDirty[t.kind],so,so+16);t.hid=1;}
      NATSET.push(t);
    }
  }
  for(i=0;i<old.length;i++){t=old[i];if(t.hs===stamp)continue;t.hid=0;if(t.down)continue;   // padlý strom má v primitivu matici pádu, tu nepřepisovat
    TREES[t.kind].instanceMatrix.array.set(TREE0[t.kind].subarray(t.i*16,t.i*16+16),t.i*16);markRange(tDirty[t.kind],t.i*16,t.i*16+16);}
  NATM.forEach(function(m){m.im.count=m.n;m.im.visible=m.n>0;m.im.instanceMatrix.clearUpdateRanges();m.im.instanceMatrix.needsUpdate=true;m.im.instanceColor.clearUpdateRanges();m.im.instanceColor.needsUpdate=true;});
  NATLX=cam.x;NATLZ=cam.z;NATLY=cam.yaw;NATLD=cam.dist;NATDIRTY=false;NATLT=performance.now();
}
function treeLodFrame(){
  bdetFrame();   // 3D detaily fasád (stejné místo ve snímku)
  if(!NATM.length||!NATOFF)return;
  var vm=Math.abs(cam.yaw-NATLY)>.06||Math.abs(cam.dist-NATLD)>.1*NATLD;   // otočení a zoom mění, co je ve výhledu
  if(Math.hypot(cam.x-NATLX,cam.z-NATLZ)>NATHYS*.6||((NATDIRTY||vm)&&performance.now()-NATLT>250))treeLodRefresh(true);   // drcení stromů: nejvýš 4× za s
}
function treeLodReset(){NATSET.forEach(function(t){t.hid=0;t.hs=0;});NATSET=[];NATLT=-1e9;NATLX=1e9;NATDIRTY=true;NATM.forEach(function(m){m.n=0;m.im.count=0;m.im.visible=false;});}
window.__treeLod=function(){var per={};NATM.forEach(function(m){per[m.cfg.f]=m.n;});var s=null;for(var key in TGRID){var a=TGRID[key];for(var i=0;i<a.length;i++)if(a[i].kind===0&&!a[i].down){s=a[i];break;}if(s)break;}
  return {meshes:NATM.length,total:NATSET.length,per:per,cap:NATCAP,sample:s&&{x:s.x,z:s.z,i:s.i},
    inSet:function(x,z){return NATSET.some(function(t){return t.x===x&&t.z===z;});},refresh:function(fr){if(NATOFF)treeLodRefresh(fr);},crush:function(x,z){crushTrees({x:x,z:z,r:1,team:0,face:0});}};};

// ---------- podrost a skály (fáze 9, úkol 2) ----------
// Keře, tráva, drobné kameny a velké skály po dlaždicích (ET m; skály EBT m). Dlaždice se generují líně podle kamery a drží se v cache; vše je čistě vizuální:
// žádná kolize, žádný zásah do NAV ani simulace, náhoda = hash dlaždice (eh), nikdy Math.random ani SRND. Rastr tříd území (les/louka/pole/ostatní) je 8m mřížka z MAPD.a.
// Nikdy na vodě, cestách a budovách (NAVF, s odstupem). Tráva a drobné kameny do ENVR[1..2] m, keře do ENVR[0], velké skály dál; low: jen velké skály.
var ENVMATX=null;
function envMat(){if(!ENVMATX)ENVMATX=fogPatch(new THREE.MeshLambertMaterial({vertexColors:true,side:THREE.DoubleSide}));return ENVMATX;}
var ET=24,EBT=96,ENVU={ms:[],ready:false,C:null,EC:8,NE:0,NT:0,NB:0,tiles:new Map(),big:new Map(),lx:1e9,lz:1e9,ly:0,ld:1,lt:0,off:null,offB:null,cnt:[0,0,0,0]};
var ENVR=[Q==='mid'?95:130,Q==='mid'?65:90,Q==='mid'?65:90,LOWQ?220:(Q==='mid'?260:320)];
var ENVR2=ENVR.map(function(r){return r*r;});
var ENVCAP=[Q==='mid'?130:240,Q==='mid'?450:800,Q==='mid'?90:160,LOWQ?24:(Q==='mid'?32:50)];
function eh(a,b,c){var h=Math.imul(a|0,374761393)+Math.imul(b|0,668265263)+Math.imul(c|0,1274126177);h=Math.imul(h^(h>>>15),2246822519);h=Math.imul(h^(h>>>13),3266489917);return((h^(h>>>16))>>>0)/4294967296;}
function envRaster(){
  var EC=ENVU.EC,n=Math.ceil(2*HALF/EC),c=document.createElement('canvas');c.width=c.height=n;var g=c.getContext('2d');
  g.fillStyle='#000';g.fillRect(0,0,n,n);g.globalCompositeOperation='lighter';var sc=n/(2*HALF);g.setTransform(sc,0,0,sc,HALF*sc,HALF*sc);
  MAPD.a.forEach(function(a){var k=a[0],col;
    if(k==='forest'||k==='scrub')col='rgb(255,0,0)';else if(k==='meadow'||k==='park'||k==='allot'||k==='pitch')col='rgb(0,255,0)';else if(k==='farm')col='rgb(0,255,255)';else if(k==='water')return;else col='rgb(0,0,255)';
    pathR(g,ringsOf(a));g.fillStyle=col;g.fill('evenodd');});
  var d=g.getImageData(0,0,n,n).data,C=new Uint8Array(n*n);
  for(var k2=0;k2<n*n;k2++)C[k2]=(d[k2*4]>128?1:0)|(d[k2*4+1]>128?2:0)|(d[k2*4+2]>128?4:0);
  ENVU.C=C;ENVU.NE=n;
}
function envCls(x,z){var n=ENVU.NE,i=Math.floor((x+HALF)/ENVU.EC),j=Math.floor((z+HALF)/ENVU.EC);if(i<0)i=0;else if(i>=n)i=n-1;if(j<0)j=0;else if(j>=n)j=n-1;return ENVU.C[j*n+i];}
var ES={y:0,sl:0,pb:0,pg:0,pr:0,dry:0,edge:0};
// Bezpečná zóna: kolem základen, vlajek sektorů a polí suroviny nic nestojí (keře a skály 50 m, tráva 20 m). Body se sestaví při prvním použití po envReset().
function envSafeInit(){var a=[];for(var t=0;t<(NEN>1?3:2);t++)if(BASEP[t])a.push(BASEP[t][0],BASEP[t][1],0);SECTORS.forEach(function(q){a.push(q.x,q.z,0);});fields.forEach(function(f){a.push(f.x,f.z,f.r||22);});RSRC.forEach(function(R){a.push(R.x,R.z,RS_CAPR);});ENVU.safe=a;}
function envSafe(x,z,R){var a=ENVU.safe;if(!a)envSafeInit(),a=ENVU.safe;for(var i=0;i<a.length;i+=3){var dx=x-a[i],dz=z-a[i+1],r=R+a[i+2];if(dx*dx+dz*dz<r*r)return true;}return false;}
function envReset(){ENVU.tiles.clear();ENVU.big.clear();ENVU.safe=null;ENVU.lx=1e9;}   // nová hra, načtení uložené hry: základny a pole jsou jinde
function envSpot(x,z,m,rs){   // m: odstup od vody, cest a budov v buňkách navigace (4 m), rs: poloměr bezpečné zóny (m)
  var c=navCell(x,z);if(c<0)return false;
  var ci=c%NC,cj=(c/NC)|0;if(ci<m||cj<m||ci>=NC-m||cj>=NC-m)return false;
  for(var dj=-m;dj<=m;dj++)for(var di=-m;di<=m;di++)if(NAVF0[c+dj*NC+di]&7)return false;   // statická mřížka (cache dlaždic nezastará)
  if(rs>0&&envSafe(x,z,rs))return false;
  var y=H(x,z),sl=Math.hypot(H(x+3,z)-y,H(x,z+3)-y)/3,cl=envCls(x,z),edge=0;
  if(cl&&((cl&1)||(cl&6)===2||(cl&6)===6)){   // okraj lesa, louky nebo pole: v okolí 10 m je jiná třída
    var a=envCls(x+10,z),b=envCls(x-10,z),c2=envCls(x,z+10),d2=envCls(x,z-10);
    if(cl&1)edge=((a&b&c2&d2&1)===0)?1:0;else edge=(a!==cl||b!==cl||c2!==cl||d2!==cl)?1:0;
  }
  var f=Math.min(1,sl*2.5);
  if(cl&1){ES.dry=.1;ES.pb=edge?.6:.32;ES.pr=.04+sl*.8;ES.pg=.55;}
  else if((cl&6)===6){ES.dry=.7;ES.pb=edge?.25:0;ES.pr=.02;ES.pg=edge?.5:.06;}
  else if((cl&6)===2){ES.dry=.55;ES.pb=edge?.5:.03;ES.pr=.03+sl*.8;ES.pg=edge?.8:.9;}
  else if(cl&4){ES.dry=.45;ES.pb=.1;ES.pr=.01+sl*.5;ES.pg=.45;}
  else{ES.dry=.85;ES.pb=.1+sl*.5;ES.pr=Math.min(.6,.14+sl*1.6);ES.pg=.4*(1-f);}
  ES.y=y;ES.sl=sl;ES.edge=edge;ES.cl=cl;return true;
}
function envPush(t,g,x,z,a,b,c){   // a,b,c: indexy hashe dlaždice; vybere variantu skupiny g a zapíše [mesh,x,y,z,rot,měřítko,r,g,b]
  var vs=ENVU.grp[g];if(!vs||!vs.length)return;
  var h0=eh(a,b,c+1),h1=eh(a,b,c+2),h2=eh(a,b,c+3),h3=eh(a,b,c+4),h4=eh(a,b,c+5),mi=vs[Math.min(vs.length-1,Math.floor(h0*vs.length))];
  var sc=g===0?.8+h1*.7:(g===1?.7+h1*.7:(g===2?.13+h1*.2:.6+h1*.75)),br=(.86+h2*.28)*1.25,y=ES.y-(g>=2?ES.sl*sc*.9:0),dr=ES.dry,sy=sc*(g===3?.55+h4*.8:(g===2?.6+h4*.8:.75+h4*.5));   // jedna varianta na skupinu (úspora draw callů): rozmanitost dá poměr os, otočení a odstín
  if(g===1){var dd=.55+.45*dr;t.push(mi+g*100,x,y,z,h3*6.2832,sc,sy,br*(1+.6*dd),br*(1-.5*dd),br*(1+3*dd));}   // tráva: vyprahlá (barva terénu a ortofota), ne jasně zelená
  else if(g<2)t.push(mi+g*100,x,y,z,h3*6.2832,sc,sy,br*(1+.14*dr),br*(1-.06*dr),br*(1-.42*dr));
  else t.push(mi+g*100,x,y,z,h3*6.2832,sc,sy,br,br*.98,br*.93);
}
function envEvict(m,n){var it=m.keys();for(var i=0;i<n;i++){var k=it.next();if(k.done)break;m.delete(k.value);}}   // maže nejstarší dlaždice (pořadí vložení), ne celou cache
function envTile(ti,tj){
  var key=tj*4096+ti,t=ENVU.tiles.get(key);if(t)return t;
  t=[];ENVU.tiles.set(key,t);if(ENVU.tiles.size>1800)envEvict(ENVU.tiles,300);
  if(ti<0||tj<0||ti>=ENVU.NT||tj>=ENVU.NT)return t;
  var x0=-HALF+ti*ET,z0=-HALF+tj*ET,s;
  for(s=0;s<14;s++){
    var x=x0+eh(ti,tj,s*8)*ET,z=z0+eh(ti,tj,s*8+1)*ET;
    if(!envSpot(x,z,2,50))continue;
    var r=eh(ti,tj,s*8+2);
    if(r<ES.pb)envPush(t,0,x,z,ti,tj,s*8+3);else if(r<ES.pb+ES.pr)envPush(t,2,x,z,ti,tj,s*8+3);
  }
  for(s=0;s<40;s++){
    var gx=x0+eh(ti,tj,300+s*8)*ET,gz=z0+eh(ti,tj,301+s*8)*ET;
    if(!envSpot(gx,gz,1,20))continue;
    if(eh(ti,tj,302+s*8)<ES.pg)envPush(t,1,gx,gz,ti,tj,303+s*8);
  }
  return t;
}
function envBigTile(ti,tj){
  var key=tj*4096+ti,t=ENVU.big.get(key);if(t)return t;
  t=[];ENVU.big.set(key,t);if(ENVU.big.size>400)envEvict(ENVU.big,100);
  if(ti<0||tj<0||ti>=ENVU.NB||tj>=ENVU.NB)return t;
  var x0=-HALF+ti*EBT,z0=-HALF+tj*EBT;
  for(var s=0;s<8;s++){
    var x=x0+eh(ti,tj,900+s*8)*EBT,z=z0+eh(ti,tj,901+s*8)*EBT;
    if(!envSpot(x,z,3,50))continue;
    var p=((ES.cl&1)?(ES.edge?.2:.03):(ES.cl?.03:.15))+Math.min(.45,ES.sl*2.5);
    if(eh(ti,tj,902+s*8)<p)envPush(t,3,x,z,ti,tj,903+s*8);
  }
  return t;
}
function envInit(){
  if(!ENVDONE||typeof NAVF0==='undefined'||!NAVF0||typeof MAPD==='undefined'||!MAPD||!scene)return false;
  ENVU.ready=true;ENVU.grp=[[],[],[],[]];
  if(!ENVF.some(function(c){return c.t==='u'&&ENVG[c.f];}))return false;   // žádné GLB (404): nic se negeneruje
  envRaster();ENVU.NT=Math.ceil(2*HALF/ET);ENVU.NB=Math.ceil(2*HALF/EBT);
  ENVF.forEach(function(cfg){
    if(cfg.t!=='u'||!ENVG[cfg.f])return;
    var im=new THREE.InstancedMesh(ENVG[cfg.f],envMat(),ENVCAP[cfg.g]+(cfg.g===3?ENVCAP[2]:0));im.count=0;im.visible=false;im.frustumCulled=false;im.castShadow=false;im.receiveShadow=false;
    im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);im.setColorAt(0,new THREE.Color(1,1,1));im.instanceColor.setUsage(THREE.DynamicDrawUsage);
    scene.add(im);ENVU.grp[cfg.g].push(ENVU.ms.length);ENVU.ms.push({cfg:cfg,im:im,n:0});
  });
  ENVU.grp[2]=ENVU.grp[3];   // drobné kameny = zmenšená velká skála (jedna geometrie = o draw call méně)
  function offs(R,T){var rc=Math.ceil(R/T),o=[];for(var di=-rc;di<=rc;di++)for(var dj=-rc;dj<=rc;dj++){var d=Math.hypot(di,dj);if(d<=rc+.7)o.push([di,dj,d*T]);}o.sort(function(a,b){return a[2]-b[2];});return o;}
  ENVU.off=LOWQ?[]:offs(Math.max(ENVR[0],ENVR[1],ENVR[2]),ET);ENVU.offB=offs(ENVR[3],EBT);
  return ENVU.ms.length>0;
}
function envRefresh(fr){
  if(fr)frustumUpdate();
  var U=ENVU,ms=U.ms,gn=[0,0,0,0],o,i,k,m,tl,R2=ENVR2,fm=FRM+cam.dist*.08;   // rezerva jehlanu roste se zoomem
  ms.forEach(function(q){q.n=0;});
  function put(tl,k){
    var gi=tl[k],g=Math.floor(gi/100),m=ms[gi%100];if(gn[g]>=ENVCAP[g])return;
    var dx=tl[k+1]-cam.x,dz=tl[k+3]-cam.z;if(dx*dx+dz*dz>R2[g])return;
    if(fr&&!inView(tl[k+1],tl[k+2]+1,tl[k+3],fm))return;
    var rot=tl[k+4],s=tl[k+5],sy=tl[k+6],sn=Math.sin(rot)*s,cs=Math.cos(rot)*s,a=m.im.instanceMatrix.array,q=m.n*16,ca=m.im.instanceColor.array,r=m.n*3;
    a[q]=cs;a[q+1]=0;a[q+2]=-sn;a[q+3]=0;a[q+4]=0;a[q+5]=sy;a[q+6]=0;a[q+7]=0;a[q+8]=sn;a[q+9]=0;a[q+10]=cs;a[q+11]=0;a[q+12]=tl[k+1];a[q+13]=tl[k+2];a[q+14]=tl[k+3];a[q+15]=1;
    ca[r]=tl[k+7];ca[r+1]=tl[k+8];ca[r+2]=tl[k+9];m.n++;gn[g]++;
  }
  var ci=Math.floor((cam.x+HALF)/ET),cj=Math.floor((cam.z+HALF)/ET);
  for(o=0;o<U.off.length;o++){tl=envTile(ci+U.off[o][0],cj+U.off[o][1]);for(k=0;k<tl.length;k+=10)put(tl,k);}
  ci=Math.floor((cam.x+HALF)/EBT);cj=Math.floor((cam.z+HALF)/EBT);
  for(o=0;o<U.offB.length;o++){tl=envBigTile(ci+U.offB[o][0],cj+U.offB[o][1]);for(k=0;k<tl.length;k+=10)put(tl,k);}
  for(i=0;i<ms.length;i++){m=ms[i];m.im.count=m.n;m.im.visible=m.n>0;m.im.instanceMatrix.clearUpdateRanges();m.im.instanceMatrix.needsUpdate=true;m.im.instanceColor.clearUpdateRanges();m.im.instanceColor.needsUpdate=true;}
  U.cnt=gn;U.lx=cam.x;U.lz=cam.z;U.ly=cam.yaw;U.ld=cam.dist;U.lt=performance.now();
}
function envUFrame(){
  if(!ENVU.ready&&!envInit())return;
  if(!ENVU.ms.length)return;
  var vm=Math.abs(cam.yaw-ENVU.ly)>.06||Math.abs(cam.dist-ENVU.ld)>.1*ENVU.ld;
  if(Math.hypot(cam.x-ENVU.lx,cam.z-ENVU.lz)>14||(vm&&performance.now()-ENVU.lt>250))envRefresh(true);
}
function envFind(kind,skip){   // ladicí: najde místo pro snímek (okraj lesa u pole, svah bez porostu, hluboký les); skip = kolikátý nález od středu mapy (po 150 m odstupu)
  if(!ENVU.C)return null;var all=[];
  for(var x=-HALF+60;x<HALF-60;x+=24)for(var z=-HALF+60;z<HALF-60;z+=24){
    var c=envCls(x,z),ok=false;
    if(kind==='edge')ok=(c&1)&&((envCls(x+20,z)&6)||(envCls(x-20,z)&6)||(envCls(x,z+20)&6)||(envCls(x,z-20)&6));
    else if(kind==='forest')ok=(c&1)&&(envCls(x+50,z)&1)&&(envCls(x-50,z)&1)&&(envCls(x,z+50)&1)&&(envCls(x,z-50)&1);
    else if(kind==='slope')ok=c===0&&Math.hypot(H(x+6,z)-H(x,z),H(x,z+6)-H(x,z))/6>.22;
    if(ok&&envSpot(x,z,2))all.push({x:x,z:z,d:Math.hypot(x,z)});
  }
  all.sort(function(a,b){return a.d-b.d;});var res=[];
  for(var i=0;i<all.length;i++){var q=all[i],far=true;for(var k=0;k<res.length;k++)if(Math.hypot(res[k].x-q.x,res[k].z-q.z)<150){far=false;break;}if(far)res.push({x:q.x,z:q.z});}
  return res[skip||0]||null;
}
window.__env=function(){var per={};ENVU.ms.forEach(function(m){per[m.cfg.f]=m.n;});return {find:envFind,pos:function(){var r=[];ENVU.ms.forEach(function(m){var a=m.im.instanceMatrix.array;for(var i=0;i<m.n;i++)r.push([a[i*16+12],a[i*16+14],m.cfg.g]);});return r;},ready:ENVU.ready,meshes:ENVU.ms.length,groups:ENVU.cnt.slice(),per:per,tiles:ENVU.tiles.size,cap:ENVCAP,r:ENVR,refresh:function(fr){envRefresh(fr);},glb:window.__envGlb};};

// ================= navigační mřížka (4 m) =================
var CS=4,NC=1000,NAV,NAVF,DYN;
function navCell(x,z){var i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS);if(i<0||j<0||i>=NC||j>=NC)return -1;return j*NC+i;}
function buildNav(){
  NC=Math.round(2*HALF/CS);
  var c=document.createElement('canvas');c.width=c.height=NC;var g=c.getContext('2d');
  var s=NC/(2*HALF);g.setTransform(s,0,0,s,HALF*s,HALF*s);
  g.fillStyle='#000';g.fillRect(-HALF,-HALF,2*HALF,2*HALF);
  function poly(p,col){g.beginPath();p.forEach(function(q,i){i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.closePath();g.fillStyle=col;g.fill();}
  MAPD.a.forEach(function(a){if(a[0]==='forest'||a[0]==='scrub'){pathR(g,ringsOf(a));g.fillStyle='rgb(100,0,0)';g.fill('evenodd');}});
  WATERS.forEach(function(w){pathR(g,w.rs);g.fillStyle='rgb(255,0,0)';g.fill('evenodd');});
  g.lineCap='round';g.lineJoin='round';
  MAPD.r.forEach(function(r){
    if(r[1]===2)return;var cls=r[0];if(cls>=4&&cls<6&&!r[1])return;   // třída 6 = ranveje a pojezdové dráhy: průchozí jako silnice
    var p=pts(r[2],1);g.beginPath();p.forEach(function(q,i){i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});
    g.strokeStyle='rgb(0,0,255)';g.lineWidth=Math.max(RW[cls],5);g.stroke();
  });
  MAPD.b.forEach(function(b){if(b[0]===3&&b[1]<2)return;if(b[4]&&b[4].length){pathR(g,[pts(b[2],.5)].concat(b[4].map(function(h){return pts(h,.5);})));g.fillStyle='rgb(0,255,0)';g.fill('evenodd');return;}poly(pts(b[2],.5),'rgb(0,255,0)');});   // beta2: dvory (díry RÚIAN) průchozí
  // osa silnic a pěších ulic (třídy 0–3, ne tunely) má přednost před budovami: pruh 6 m = aspoň 1 buňka osy průchozí (nepřesné obrysy v centru jinak zazdí ulici)
  MAPD.r.forEach(function(r){
    if(r[1]===2||r[0]>3)return;
    var p=pts(r[2],1);g.beginPath();p.forEach(function(q,i){i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});
    g.strokeStyle='rgb(0,0,255)';g.lineWidth=6;g.stroke();
  });
  // průchody budovou (pasáže, brány do dvorů; v datech tunel s bp): přes budovu průchozí, silnice 6 m, pěší 4 m (jen pěchota, NAVV je zúží)
  MAPD.r.forEach(function(r){
    if(!r.bp||r[0]>5)return;
    var p=pts(r[2],1);g.beginPath();p.forEach(function(q,i){i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});
    g.strokeStyle='rgb(0,0,255)';g.lineWidth=r[0]<=3?6:4;g.stroke();
  });
  var d=g.getImageData(0,0,NC,NC).data;
  NAV=new Uint8Array(NC*NC);NAVF=new Uint8Array(NC*NC);DYN=new Uint8Array(NC*NC);
  for(var k=0;k<NC*NC;k++){
    var R=d[k*4],Gc=d[k*4+1],B=d[k*4+2],f=0;
    if(R>170)f|=1;if(Gc>110)f|=2;if(B>120)f|=4;if(R>50&&R<=170)f|=8;
    NAVF[k]=f;
    NAV[k]=(f&2)?0:((f&1)&&!(f&4)?0:((f&4)?3:((f&8)?6:4)));
  }
  // průchody budovou přímo do mřížky: vyhlazená čára 4 m na buňce 4 m budovu často nepřebije (G>110) a průchod má mezery; krok 1 m, při změně i j naráz i rohová buňka (4-souvislý řetěz, A* neřeže rohy)
  MAPD.r.forEach(function(r){
    if(!r.bp||r[0]>5)return;var p=pts(r[2],1),pc=-1;
    for(var m=0;m<p.length-1;m++){var ax=p[m][0],az=p[m][1],dx=p[m+1][0]-ax,dz=p[m+1][1]-az,L=Math.hypot(dx,dz),n=Math.max(1,Math.ceil(L));
      for(var q=0;q<=n;q++){var c=navCell(ax+dx*q/n,az+dz*q/n);if(c<0||c===pc)continue;
        if(pc>=0&&c%NC!==pc%NC&&((c/NC)|0)!==((pc/NC)|0)){var cc=((pc/NC)|0)*NC+c%NC;NAVF[cc]=(NAVF[cc]&~2)|4;NAV[cc]=(NAVF[cc]&1)?NAV[cc]:3;}
        NAVF[c]=(NAVF[c]&~2)|4;NAV[c]=(NAVF[c]&1)?NAV[c]:3;pc=c;}}
  });
  // okraje mapy neprůchodné
  for(k=0;k<NC;k++){NAV[k]=NAV[(NC-1)*NC+k]=NAV[k*NC]=NAV[k*NC+NC-1]=0;}
  calcNAVV(0,0,NC-1,NC-1);
}
// Vozidlová mřížka NAVV: 1 = volné celé okolí 3×3, 2 = u překážky, ale buňka leží v některém volném bloku 2×2 (ulice široká aspoň 2 buňky = 8 m projede,
// A* za ni vozidlu přičte cenu, aby jelo středem), 0 = neprůchozí nebo jednobuňkový průchod (< ~5 m, tank se nevejde).
var NAVV;
function calcNAVV(i0,j0,i1,j1){if(!NAVV||NAVV.length!==NC*NC)NAVV=new Uint8Array(NC*NC);i0=Math.max(1,i0);j0=Math.max(1,j0);i1=Math.min(NC-2,i1);j1=Math.min(NC-2,j1);
  if(i0<=1&&j0<=1&&i1>=NC-2&&j1>=NC-2)NREGF=true;else NREGD=true;   // souvislé oblasti: celá mřížka (start, nová hra) = přepočet hned, jinak v příštím pevném ticku
  for(var j=j0;j<=j1;j++)for(var i=i0;i<=i1;i++){var k=j*NC+i,v=0;
    if(NAV[k]>0){
      var n=NAV[k-NC-1]>0,nn=NAV[k-NC]>0,ne=NAV[k-NC+1]>0,w=NAV[k-1]>0,e=NAV[k+1]>0,sw=NAV[k+NC-1]>0,s=NAV[k+NC]>0,se=NAV[k+NC+1]>0;
      if(n&&nn&&ne&&w&&e&&sw&&s&&se)v=1;else if((n&&nn&&w)||(nn&&ne&&e)||(w&&sw&&s)||(e&&s&&se))v=2;}
    NAVV[k]=v;}}
function walkV(i,j){if(i<1||j<1||i>=NC-1||j>=NC-1)return false;var k=j*NC+i;return NAVV[k]>0&&DYN[k]===0;}
// ---------- souvislé oblasti navigace (flood fill 4-sousedů, deterministicky v pořadí buněk) ----------
// NREG = oblasti pěchotní mřížky (NAV > 0), NREGV = vozidlové (NAVV > 0); dynamické překážky (DYN, budovy hráčů) se nepočítají.
// Platná oblast = největší nebo aspoň NREG_BIG buněk (dvory a uzavřené kapsy ne; břehy řeky bez mostu ano). Spawny jdou jen do platných oblastí,
// povel do jiné oblasti se přesměruje na nejbližší dosažitelnou buňku. Přepočet: celá mřížka (buildNav, resetWorld) hned při prvním dotazu,
// dílčí změna (zřícení budovy, most, povodeň) jen v ticku dělitelném NREG_TK (pevný rozvrh = stejné oblasti ve všech klientech MP).
var NREG=null,NREGV=null,NREGQ=null,NREGS=[0],NREGVS=[0],NREGM=0,NREGVM=0,NREGD=false,NREGF=true,NREG_BIG=3000,NREG_TK=30;
function navLabel(L,A,Q){   // okraj NAV je nulový (buildNav), NAVV se okraje nedotkne: sousedé q±1 nepřetečou přes hranu řádku
  L.fill(0);var S=[0],n=0,NN=NC*NC;
  for(var k0=NC;k0<NN-NC;k0++){if(L[k0]||!A[k0])continue;
    n++;var sp=0,c=0;Q[sp++]=k0;L[k0]=n;
    while(sp){var q=Q[--sp];c++;
      if(A[q-1]&&!L[q-1]){L[q-1]=n;Q[sp++]=q-1;}if(A[q+1]&&!L[q+1]){L[q+1]=n;Q[sp++]=q+1;}
      if(A[q-NC]&&!L[q-NC]){L[q-NC]=n;Q[sp++]=q-NC;}if(A[q+NC]&&!L[q+NC]){L[q+NC]=n;Q[sp++]=q+NC;}}
    S.push(c);}
  return S;
}
// Rozložený přepočet (dílčí změna): kopie NAV/NAVV s nulovým okrajem (sousedé q±1 nepřetečou přes hranu řádku), flood fill po částech
// s pevným rozpočtem práce na tick (NRJ_BUD), výsledek se přepne až po dokončení. Rozvrh závisí jen na tickNo a stavu simulace.
var NRJ=null,NRJ_BUD=120000,NRSP=null,NRA=null;
function navRegStart(){
  var NN=NC*NC;if(!NREG||NREG.length!==NN){navRegCalc();return;}
  if(!NRSP||NRSP[0].length!==NN){NRSP=[new Int32Array(NN),new Int32Array(NN)];NRA=[new Uint8Array(NN),new Uint8Array(NN)];}
  NREGD=false;NRA[0].set(NAV);NRA[1].set(NAVV);NRSP[0].fill(0);NRSP[1].fill(0);
  for(var m=0;m<2;m++){var A=NRA[m];for(var k=0;k<NC;k++){A[k]=A[(NC-1)*NC+k]=A[k*NC]=A[k*NC+NC-1]=0;}}
  NRJ={S:[[0],[0]],ph:0,k0:NC,n:0,sp:0,c:0,done:false};
}
function navRegStep(){
  var J=NRJ,NN=NC*NC,w=NRJ_BUD,A=NRA[J.ph],L=NRSP[J.ph],Q=NREGQ,k0=J.k0,n=J.n,sp=J.sp,c=J.c;
  while(w>0&&!J.done){
    if(sp===0){
      while(k0<NN-NC&&(L[k0]||!A[k0])){k0++;w--;if(w<=0)break;}
      if(k0>=NN-NC){
        if(J.ph===0){J.ph=1;A=NRA[1];L=NRSP[1];k0=NC;n=0;continue;}
        J.done=true;break;}
      if(w<=0)break;
      n++;c=0;Q[sp++]=k0;L[k0]=n;
    }
    while(sp&&w>0){var q=Q[--sp];c++;w--;
      if(A[q-1]&&!L[q-1]){L[q-1]=n;Q[sp++]=q-1;}if(A[q+1]&&!L[q+1]){L[q+1]=n;Q[sp++]=q+1;}
      if(A[q-NC]&&!L[q-NC]){L[q-NC]=n;Q[sp++]=q-NC;}if(A[q+NC]&&!L[q+NC]){L[q+NC]=n;Q[sp++]=q+NC;}}
    if(sp===0)J.S[J.ph].push(c);
  }
  J.k0=k0;J.n=n;J.sp=sp;J.c=c;
  if(J.done){   // hotovo: přepnutí (staré pole se vrátí jako náhradní)
    var o0=NREG,o1=NREGV;NREG=NRSP[0];NREGV=NRSP[1];NRSP=[o0,o1];
    NREGS=J.S[0];NREGVS=J.S[1];NREGM=navRegMain(NREGS);NREGVM=navRegMain(NREGVS);NRJ=null;
  }
}
function navRegMain(S){var b=0;for(var i=1;i<S.length;i++)if(b===0||S[i]>S[b])b=i;return b;}
function navRegCalc(){
  var NN=NC*NC;if(!NREG||NREG.length!==NN){NREG=new Int32Array(NN);NREGV=new Int32Array(NN);NREGQ=new Int32Array(NN);}
  NREGS=navLabel(NREG,NAV,NREGQ);NREGVS=navLabel(NREGV,NAVV,NREGQ);NREGM=navRegMain(NREGS);NREGVM=navRegMain(NREGVS);NREGD=false;NREGF=false;NRJ=null;
}
function navReg(){if(NREGF||!NREG)navRegCalc();}   // dotaz: přepočet jen po změně celé mřížky
function navRegTick(){if(NREGF||!NREG){navRegCalc();return;}if(NRJ){navRegStep();return;}if(NREGD&&tickNo%NREG_TK===0){navRegStart();navRegStep();}}   // ze simulace (processPaths) každý tick
function navRegOk(k,veh){navReg();var L=veh?NREGV:NREG,S=veh?NREGVS:NREGS,l=k>=0?L[k]:0;return l>0&&(S[l]>=NREG_BIG||l===(veh?NREGVM:NREGM));}
// nejbližší buňka (eukleidovsky, při shodě první v pořadí prohledávání) s podmínkou ok(k) do maxR buněk; null = žádná
function navNear(i,j,maxR,ok){
  i=Math.max(0,Math.min(NC-1,i));j=Math.max(0,Math.min(NC-1,j));
  if(ok(j*NC+i))return [i,j];
  var best=null,bd=1e18,lim=maxR;
  for(var r=1;r<=lim;r++){
    for(var a=-r;a<=r;a++)for(var sd=0;sd<4;sd++){
      var ii,jj;if(sd===0){ii=i+a;jj=j-r;}else if(sd===1){ii=i+a;jj=j+r;}else if(sd===2){if(a===-r||a===r)continue;ii=i-r;jj=j+a;}else{if(a===-r||a===r)continue;ii=i+r;jj=j+a;}
      if(ii<0||jj<0||ii>=NC||jj>=NC)continue;var d=(ii-i)*(ii-i)+(jj-j)*(jj-j);if(d>=bd)continue;
      if(ok(jj*NC+ii)){bd=d;best=[ii,jj];}}
    if(best&&lim===maxR)lim=Math.min(maxR,Math.ceil(r*1.415));   // dohledat bližší buňky v dalších prstencích (rohy čtverce jsou dál než strany)
  }
  return best;
}
// po stupních (24, 96, maxR buněk): nejbližší buňka uvnitř kruhu poloměru R je i nejbližší celkově, takže výsledek je stejný jako při plném hledání, jen levnější
function navNearS(i,j,maxR,ok){
  var R=24;
  while(R<maxR){var q=navNear(i,j,R,ok);if(q&&(q[0]-i)*(q[0]-i)+(q[1]-j)*(q[1]-j)<=R*R)return q;R*=4;}
  return navNear(i,j,maxR,ok);
}
// nejbližší průchozí buňka v platné oblasti (spawn): veh = vozidlová mřížka (bez ní pěchotní)
function navSpawnCell(x,z,veh){
  navReg();var i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS);
  var q=veh?navNearS(i,j,NC,function(k){return NAVV[k]>0&&DYN[k]===0&&navRegOk(k,true)&&navRegOk(k,false);}):null;
  return q||navNearS(i,j,NC,function(k){return NAV[k]>0&&DYN[k]===0&&navRegOk(k,false);});
}
// oblast jednotky: pěchotní oblast buňky, kde stojí (nebo nejbližší průchozí do 6 buněk)
function navRegOf(x,z){navReg();var i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS),q=nearestFree(i,j,6);return q?NREG[q[1]*NC+q[0]]:0;}
// nejbližší dosažitelný bod k (x,z) v pěchotní oblasti lab, různý od buněk v used (formace); vrací [x,z] středu buňky nebo null
function navReach(x,z,lab,used){
  if(!(lab>0))return null;var i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS);
  var q=navNearS(i,j,250,function(k){return NREG[k]===lab&&DYN[k]===0&&!(used&&used.has(k));});
  return q?[q[0]*CS-HALF+CS/2,q[1]*CS-HALF+CS/2,q[1]*NC+q[0]]:null;
}
function walkableV(x,z){return walkV(Math.floor((x+HALF)/CS),Math.floor((z+HALF)/CS));}
function freeFor(u,x,z){if(u.def.air)return Math.abs(x)<HALF-10&&Math.abs(z)<HALF-10;if(!u.def.veh)return walkable(x,z);return walkable(x,z);}
function walkC(i,j){if(i<0||j<0||i>=NC||j>=NC)return false;var k=j*NC+i;return NAV[k]>0&&DYN[k]===0;}
function walkable(x,z){var i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS);return walkC(i,j);}
function nearestFree(i,j,maxR,W){
  W=W||walkC;
  if(W(i,j))return [i,j];
  for(var r=1;r<=maxR;r++)for(var a=-r;a<=r;a++){
    if(W(i+a,j-r))return [i+a,j-r];if(W(i+a,j+r))return [i+a,j+r];
    if(W(i-r,j+a))return [i-r,j+a];if(W(i+r,j+a))return [i+r,j+a];
  }
  return null;
}
var AG,APAR,ASTAMP,ACLOSED,HN,HF,hsz=0,stampV=0;
function heapPush(n,f){var i=hsz++;HN[i]=n;HF[i]=f;while(i>0){var p=(i-1)>>1;if(HF[p]<=HF[i])break;var tn=HN[p],tf=HF[p];HN[p]=HN[i];HF[p]=HF[i];HN[i]=tn;HF[i]=tf;i=p;}}
function heapPop(){var r=HN[0];hsz--;if(hsz>0){HN[0]=HN[hsz];HF[0]=HF[hsz];var i=0;for(;;){var l=i*2+1,rr=l+1,m=i;if(l<hsz&&HF[l]<HF[m])m=l;if(rr<hsz&&HF[rr]<HF[m])m=rr;if(m===i)break;var tn=HN[m],tf=HF[m];HN[m]=HN[i];HF[m]=HF[i];HN[i]=tn;HF[i]=tf;i=m;}}return r;}
var DIRS=[[1,0,1],[-1,0,1],[0,1,1],[0,-1,1],[1,1,1.4142],[1,-1,1.4142],[-1,1,1.4142],[-1,-1,1.4142]];
function los(ax,az,bx,bz,veh){
  // přímá viditelnost s bočním odstupem (pěchota 1 m, vozidlo 1,5 m po obou stranách osy): úsek cesty nesmí jít těsně podél rohu budovy,
  // jinak jednotka při vyhýbání narazí do zdi a zasekne se (úzké ulice centra)
  var dx=bx-ax,dz=bz-az,L=Math.hypot(dx,dz),n=Math.ceil(L/1.5),WF=veh?walkableV:walkable,cw=veh?1.5:1,px=L>0?-dz/L*cw:0,pz=L>0?dx/L*cw:0;
  for(var i=1;i<=n;i++){var t=i/n,x=ax+dx*t,z=az+dz*t;if(!WF(x,z)||!walkable(x+px,z+pz)||!walkable(x-px,z-pz))return false;}
  return true;
}
function findPath(sx,sz,tx,tz,veh,cap){   // synchronně (rozmístění základen při startu, testy); cap: vlastní strop expanzí bez negativní cache
  if(veh){var pv=findPathW(sx,sz,tx,tz,walkV,true,cap);if(pv&&pv.found)return pv;}
  var pc=findPathW(sx,sz,tx,tz,walkC,false,cap);if(pc&&veh)pc.narrow=true;return pc;
}
// A* je přerušitelné: asBegin připraví hledání, asStep ho posune nejvýš o daný počet expanzí (processPaths tak drží rozpočet uzlů na tick
// i uvnitř jedné dlouhé cesty), po dokončení je výsledek v st.out. Pracovní pole jsou jen jedna: rozpracované hledání platí, dokud se nezmění stampV.
// ASTAR_CAP: strop expanzí jedné cesty (konstanta, nezávisle na HALF): nedosažitelný cíl by jinak prohledal celou mapu; při vyčerpání
// se vrátí částečná cesta k nejbližšímu dosaženému bodu (best, out.capped).
var ASTAR_CAP=1000000,ASTAR_HW=1;
// Negativní cache: cílová buňka, ke které cesta nevedla → po ASTAR_NEGT ticků se další hledání míří rovnou na nejbližší dosažený bod
// (klíč = (buňka*2 + vozidlová mřížka) × dlaždice zdroje ASTAR_NEGS×ASTAR_NEGS buněk: nejbližší bod platí jen pro hledající z okolí,
// jednotka uvězněná jinde ho ostatním nevnutí; jen get/set, nikdy se neiteruje, takže je deterministická). Maže se v newGame a když přeroste.
var ASTAR_NEG=new Map(),ASTAR_NEGT=150,ASTAR_NEGS=64;
function findPathW(sx,sz,tx,tz,W,veh,cap){var st=asBegin(sx,sz,tx,tz,W,veh,cap);while(!st.done)asStep(st,1e9);return st.out;}
function asBegin(sx,sz,tx,tz,W,veh,cap){
  if(!AG){var NN=NC*NC;AG=new Float32Array(NN);APAR=new Int32Array(NN);ASTAMP=new Uint32Array(NN);ACLOSED=new Uint32Array(NN);HN=new Int32Array(NN);HF=new Float32Array(NN);}
  var st={sx:sx,sz:sz,tx:tx,tz:tz,W:W,veh:veh,cap:cap,done:false,out:null};
  var si=Math.floor((sx+HALF)/CS),sj=Math.floor((sz+HALF)/CS),ti=Math.floor((tx+HALF)/CS),tj=Math.floor((tz+HALF)/CS);
  var s=nearestFree(si,sj,6,W)||nearestFree(si,sj,6),t=null,moved=false;
  if(s){   // cíl v jiné souvislé oblasti nebo v neprůchozí buňce: nejbližší dosažitelná buňka v oblasti jednotky (A* pak neprohledává celou mapu)
    navReg();var LB=W===walkV?NREGV:NREG,ls=LB[s[1]*NC+s[0]];
    if(ls>0){
      var tin=ti>=0&&tj>=0&&ti<NC&&tj<NC;
      if(tin&&W(ti,tj)&&LB[tj*NC+ti]===ls)t=[ti,tj];
      else{
        if(W===walkV){st.done=true;return st;}   // vozidlo: cíl mimo vozidlovou oblast → rovnou úzká (pěchotní) mřížka
        t=navNear(ti,tj,250,function(k){return LB[k]===ls&&DYN[k]===0;});moved=!!t;
      }
    }
  }
  if(!t)t=nearestFree(ti,tj,40,W);
  if(!s||!t){if(window.__DBGS)window.__DBGS.push(['nullend',veh?1:0,Math.round(sx),Math.round(sz),Math.round(tx),Math.round(tz),s?1:0,t?1:0]);st.done=true;return st;}
  si=s[0];sj=s[1];ti=t[0];tj=t[1];
  var NTW=Math.ceil(NC/ASTAR_NEGS),S=sj*NC+si,T=tj*NC+ti,negK=(T*2+(W===walkV?1:0))*NTW*NTW+((sj/ASTAR_NEGS)|0)*NTW+((si/ASTAR_NEGS)|0),neg=cap?null:ASTAR_NEG.get(negK),redir=false;
  if(neg&&neg.until>=tickNo){   // známý nedosažitelný cíl
    if(W===walkV){st.done=true;return st;}   // vozidlo rovnou zkusí úzkou mřížku
    if(neg.best===S){st.out=[];st.out.found=false;st.done=true;return st;}   // už stojí v nejbližším dosažitelném bodě
    T=neg.best;ti=T%NC;tj=(T/NC)|0;redir=true;   // mířit k nejbližšímu dosaženému bodu
  }
  st.S=S;st.T=T;st.ti=ti;st.tj=tj;st.negK=negK;st.redir=redir;st.moved=moved;st.lim=cap||ASTAR_CAP;st.best=S;st.bestH=1e9;st.exp=0;st.found=false;
  asInit(st);
  return st;
}
function asInit(st){stampV++;st.stamp=stampV;hsz=0;st.best=st.S;st.bestH=1e9;st.exp=0;AG[st.S]=0;ASTAMP[st.S]=stampV;APAR[st.S]=-1;heapPush(st.S,asH(st.S%NC,(st.S/NC)|0,st.ti,st.tj));}
function asH(i,j,ti,tj){var dx=Math.abs(i-ti),dz=Math.abs(j-tj);return 3*1.3*ASTAR_HW*(Math.max(dx,dz)+.4142*Math.min(dx,dz));}
// posune hledání nejvýš o n expanzí, vrací počet provedených
function asStep(st,n){
  if(st.done)return 0;
  if(st.stamp!==stampV)asInit(st);   // pracovní pole mezitím použilo jiné hledání (jen synchronní volání mimo simulaci): znovu od začátku
  var W=st.W,T=st.T,ti=st.ti,tj=st.tj,lim=st.lim,best=st.best,bestH=st.bestH,exp=st.exp,e0=exp,found=false,stop=Math.min(lim,exp+n);
  while(hsz>0&&exp<stop){
    var cur=heapPop();if(ACLOSED[cur]===stampV)continue;ACLOSED[cur]=stampV;exp++;
    if(cur===T){found=true;break;}
    var ci=cur%NC,cj=(cur/NC)|0,h0=asH(ci,cj,ti,tj);if(h0<bestH){bestH=h0;best=cur;}
    for(var d=0;d<8;d++){
      var D=DIRS[d],ni=ci+D[0],nj=cj+D[1];
      if(!W(ni,nj))continue;
      if(D[2]>1&&(!W(ci+D[0],cj)||!W(ci,cj+D[1])))continue;
      var nk=nj*NC+ni;if(ACLOSED[nk]===stampV)continue;
      var ng=AG[cur]+(NAV[nk]+(st.veh&&NAVV[nk]===2?3:0))*D[2];   // vozidlo u zdi: vyšší cena (jede středem ulice)
      if(ASTAMP[nk]!==stampV||ng<AG[nk]){ASTAMP[nk]=stampV;AG[nk]=ng;APAR[nk]=cur;heapPush(nk,ng+asH(ni,nj,ti,tj));}
    }
  }
  st.best=best;st.bestH=bestH;st.exp=exp;pathNodes+=exp-e0;
  if(found||hsz===0||exp>=lim)asFinish(st,found);
  return exp-e0;
}
function asFinish(st,found){
  var sx=st.sx,sz=st.sz,tx=st.tx,tz=st.tz,veh=st.veh,best=st.best,T=st.T;
  var capped=!found&&hsz>0;
  if(!found&&window.__DBGS)window.__DBGS.push(['nopath',veh?1:0,Math.round(sx),Math.round(sz),Math.round(tx),Math.round(tz),st.exp]);
  if(!found&&!st.cap&&!st.redir&&!st.moved){if(ASTAR_NEG.size>512)ASTAR_NEG.clear();ASTAR_NEG.set(st.negK,{until:tickNo+ASTAR_NEGT,best:best});}
  var end=found?T:best,cells=[];
  if(st.redir||st.moved)found=false;   // cesta vede jen k náhradnímu (nejbližšímu dosažitelnému) bodu, ne k cíli
  for(var c=end;c!==-1;c=APAR[c])cells.push(c);
  cells.reverse();
  var raw=cells.map(function(k){return [(k%NC)*CS-HALF+CS/2,((k/NC)|0)*CS-HALF+CS/2];});
  if(found&&(veh?walkableV:walkable)(tx,tz))raw.push([tx,tz]);
  // vyhlazení
  var out=[],i=0,cx=sx,cz=sz;
  while(i<raw.length-1){
    var j=Math.min(raw.length-1,i+50);
    while(j>i+1&&!los(cx,cz,raw[j][0],raw[j][1],veh))j--;
    out.push(raw[j]);cx=raw[j][0];cz=raw[j][1];i=j;
  }
  if(!out.length&&raw.length)out.push(raw[raw.length-1]);
  out.found=found;out.capped=capped;
  st.out=out;st.done=true;hsz=0;
}
window.__ppLoaded.push('40-budovy-prostredi');
