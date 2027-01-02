'use strict';
// Pražská poušť (beta) – jádro hry, část 30-teren: terén H(x,z), textura terénu, skutečné textury povrchů, ortofoto.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ================= terrain =================
function H(x,z){
  var gx=cl((x+HALF)/G,0,NG-1.001),gz=cl((z+HALF)/G,0,NG-1.001);
  var i=gx|0,j=gz|0,fx=gx-i,fz=gz-j,k=j*NG+i;
  return (HT[k]*(1-fx)+HT[k+1]*fx)*(1-fz)+(HT[k+NG]*(1-fx)+HT[k+NG+1]*fx)*fz;
}
function decodeHeights(){
  if(MAPD.hF){HT=MAPD.hF;return;}
  var bin=atob(MAPD.h),n=bin.length,u8=new Uint8Array(n);
  for(var i=0;i<n;i++)u8[i]=bin.charCodeAt(i);
  var u16=new Uint16Array(u8.buffer);HT=new Float32Array(u16.length);
  for(i=0;i<u16.length;i++)HT[i]=u16[i]/50+150;
}
function pts(a,res){var o=[];for(var i=0;i<a.length;i+=2)o.push([a[i]*res,a[i+1]*res]);return o;}
function pip(x,z,p){var c=false;for(var i=0,j=p.length-1;i<p.length;j=i++){var a=p[i],b=p[j];if(((a[1]>z)!==(b[1]>z))&&(x<(b[0]-a[0])*(z-a[1])/(b[1]-a[1])+a[0]))c=!c;}return c;}
function ringsOf(a){var r=[];for(var i=1;i<a.length;i++)r.push(pts(a[i],1));return r;}
function pipR(x,z,rs){var c=false;for(var i=0;i<rs.length;i++)if(pip(x,z,rs[i]))c=!c;return c;}
function bboxR(rs){var b=[1e9,1e9,-1e9,-1e9];rs.forEach(function(p){var q=bbox(p);b[0]=Math.min(b[0],q[0]);b[1]=Math.min(b[1],q[1]);b[2]=Math.max(b[2],q[2]);b[3]=Math.max(b[3],q[3]);});return b;}
function pathR(g,rs){g.beginPath();rs.forEach(function(p){p.forEach(function(q,i){i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.closePath();});}
function classify(rs){ // vrátí [{o:outer,h:[holes]}]
  var out=[];rs.forEach(function(r,i){var hole=rs.some(function(o,j){return j!==i&&o.length>2&&pip(r[0][0],r[0][1],o)&&Math.abs(area2(o))>Math.abs(area2(r));});if(!hole)out.push({o:r,h:[]});});
  rs.forEach(function(r){out.forEach(function(o){if(o.o!==r&&pip(r[0][0],r[0][1],o.o))o.h.push(r);});});
  return out;
}
function area2(p){var s=0;for(var i=0;i<p.length;i++){var q=p[i],r=p[(i+1)%p.length];s+=q[0]*r[1]-r[0]*q[1];}return s/2;}
function bbox(p){var b=[1e9,1e9,-1e9,-1e9];p.forEach(function(q){b[0]=Math.min(b[0],q[0]);b[1]=Math.min(b[1],q[1]);b[2]=Math.max(b[2],q[0]);b[3]=Math.max(b[3],q[1]);});return b;}

var WATERS=[];
function carveWater(){
  if(MAPD.v2){carveWater2();return;}   // beta2: mřížka 2 m, řádkové vyplnění (36-mapa2)
  // spustí terén pod vodními plochami, aby voda nebyla přikrytá hrubým DEM
  MAPD.a.forEach(function(a){
    if(a[0]!=='water')return;
    var rs=ringsOf(a),b=bboxR(rs),p=[].concat.apply([],rs);
    if(b[2]<-HALF||b[0]>HALF||b[3]<-HALF||b[1]>HALF)return;
    var area=(b[2]-b[0])*(b[3]-b[1]);
    var lvl=1e9,k;
    for(k=0;k<p.length;k++)if(Math.abs(p[k][0])<HALF&&Math.abs(p[k][1])<HALF)lvl=Math.min(lvl,H(p[k][0],p[k][1]));
    var big=area>200000;
    if(big){ // řeka: hladina podle nejnižších bodů po délce
      var hs=p.filter(function(q){return Math.abs(q[0])<HALF&&Math.abs(q[1])<HALF;}).map(function(q){return H(q[0],q[1]);}).sort(function(a,b){return a-b;});lvl=hs[Math.floor(hs.length*.08)];
    }
    WATERS.push({rs:rs,b:b,lvl:lvl+0.2});
    var i0=Math.max(0,Math.floor((b[0]+HALF)/G)-1),i1=Math.min(NG-1,Math.ceil((b[2]+HALF)/G)+1);
    var j0=Math.max(0,Math.floor((b[1]+HALF)/G)-1),j1=Math.min(NG-1,Math.ceil((b[3]+HALF)/G)+1);
    for(var j=j0;j<=j1;j++)for(var i=i0;i<=i1;i++){
      var x=-HALF+i*G,z=-HALF+j*G;
      if(pipR(x,z,rs))HT[j*NG+i]=Math.min(HT[j*NG+i],lvl-1.5);
    }
  });
}

// ---------- textura terénu ----------
var TEX=LOWQ?2048:4096,groundCanvas;
// V1 „vyprahlá Praha“: tráva slámová až olivová, pole světlá hlína, les tmavě olivový, zástavba a beton neutrálně šedé (ne béžové), voda zelenohnědomodrá
var ACOL={farm:'#c4ae7c',meadow:'#a39c56',resid:'#999a62',indus:'#85857d',allot:'#a2985a',orchard:'#8e9448',cemet:'#9a9a60',park:'#8f9249',scrub:'#868848',forest:'#4f6234',pitch:'#8e9a4c',runway:'#a8a499',water:'#3d6660'};
var RW=[22,12,7,4.5,3.2,1.6,20],RC=['#5c5953','#6b675f','#7c776d','#8b8579','#a58f66','#cfbf96','#9ea866'],RC2=['#8a8270','#908876','#979079','#9d957c','#a58f66','#cfbf96','#9ea866'];
function buildGroundCanvas(){
  if(typeof brgPre==='function')brgPre();   // 39-mosty: silnice a tratě pod mostovkou (r.nt) se do země nekreslí
  var c=document.createElement('canvas');c.width=c.height=TEX;var g=c.getContext('2d');
  var s=TEX/(2*HALF);
  g.setTransform(s,0,0,s,HALF*s,HALF*s);
  g.fillStyle='#9c9758';g.fillRect(-HALF-50,-HALF-50,2*HALF+100,2*HALF+100);
  // šum
  var n=document.createElement('canvas');n.width=n.height=256;var ng=n.getContext('2d'),id=ng.createImageData(256,256);
  for(var i=0;i<id.data.length;i+=4){var v=Math.random()*255;id.data[i]=id.data[i+1]=id.data[i+2]=v;id.data[i+3]=26;}
  ng.putImageData(id,0,0);
  g.save();g.setTransform(1,0,0,1,0,0);g.fillStyle=g.createPattern(n,'repeat');g.fillRect(0,0,TEX,TEX);g.restore();
  // velké skvrny (pole různých odstínů)
  for(i=0;i<500;i++){g.fillStyle='rgba('+(Math.random()<.5?'92,88,42':'222,208,146')+','+(.06+Math.random()*.08)+')';g.beginPath();g.ellipse((Math.random()*2-1)*HALF,(Math.random()*2-1)*HALF,40+Math.random()*160,30+Math.random()*120,Math.random()*3,0,6.3);g.fill();}
  // plochy
  var stripe=document.createElement('canvas');stripe.width=stripe.height=16;var sg=stripe.getContext('2d');sg.fillStyle='rgba(90,70,30,.16)';sg.fillRect(0,0,16,3);
  MAPD.a.forEach(function(a){
    pathR(g,ringsOf(a));
    g.fillStyle=ACOL[a[0]]||'#c00';g.globalAlpha=a[0]==='water'?1:.92;g.fill('evenodd');g.globalAlpha=1;
    if(a[0]==='forest'||a[0]==='scrub'){g.fillStyle='rgba(18,34,10,.26)';g.fill('evenodd');}
    if(a[0]==='farm'){g.save();g.clip('evenodd');g.setTransform(1,0,0,1,0,0);g.fillStyle=g.createPattern(stripe,'repeat');g.fillRect(0,0,TEX,TEX);g.restore();}
  });
  // obnažené náplavy: světlý pruh štěrku kolem vody (hladina v extrémním suchu nízko), voda se přes vnitřní půlku přemaluje
  MAPD.a.forEach(function(a){if(a[0]!=='water')return;var rr=ringsOf(a);
    pathR(g,rr);g.strokeStyle='rgba(172,162,126,.6)';g.lineWidth=11;g.stroke();
    pathR(g,rr);g.strokeStyle='rgba(146,134,100,.5)';g.lineWidth=5;g.stroke();
    pathR(g,rr);g.fillStyle=ACOL.water;g.fill('evenodd');});
  // potoky
  g.lineCap='round';g.lineJoin='round';
  MAPD.w.forEach(function(w){var p=pts(w[1],1);g.beginPath();p.forEach(function(q,i){i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.strokeStyle=w[0]?'#486f66':'#8a8466';g.lineWidth=w[0]?3:2;g.stroke();});
  // železnice
  MAPD.rl.forEach(function(r){if(r.nt)return;var p=pts(r[1],1);g.beginPath();p.forEach(function(q,i){i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.strokeStyle='#8a8078';g.lineWidth=4;g.stroke();g.strokeStyle='#4d4640';g.lineWidth=1.6;g.setLineDash([.6,1.4]);g.stroke();g.setLineDash([]);});
  // silnice (od nejmenších); s pásy silnic (44-silnice, mid/high) jen světlejší zaprášené těleso cesty: pod rozežranými okraji pásu je vidět písek, ne asfalt
  var rs=MAPD.r.slice().sort(function(a,b){return b[0]-a[0];}),rdon=typeof rdWant==='function'&&rdWant()&&!!(typeof MAP2!=='undefined'&&MAP2.rd&&MAP2.rd.nv>0),RCX=rdon?RC2:RC;
  [0,1].forEach(function(pass){
    rs.forEach(function(r){
      if(r[1]===2||r.nt)return;var cls=r[0],p=pts(r[2],1);
      g.beginPath();p.forEach(function(q,i){i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});
      if(cls===4){if(pass)return;g.strokeStyle='rgba(140,110,70,.75)';g.lineWidth=RW[4];g.setLineDash([5,3]);g.stroke();g.setLineDash([]);return;}
      if(cls===5){if(pass)return;g.strokeStyle='rgba(225,210,170,.85)';g.lineWidth=RW[5];g.stroke();return;}
      if(pass===0){g.strokeStyle=rdon?'rgba(96,88,70,.35)':'rgba(60,55,48,.55)';g.lineWidth=RW[cls]+2.4;g.stroke();}
      else{g.strokeStyle=RCX[cls];g.lineWidth=RW[cls];g.stroke();
        if(cls<=1&&!rdon){g.strokeStyle='rgba(235,230,215,.7)';g.lineWidth=.35;g.setLineDash(cls?[3,6]:[]);g.stroke();g.setLineDash([]);}}
    });
  });
  // navátý písek: dlouhé vlnky dun a jazyky přes silnice
  var WA=Math.atan2(.6,.8);
  for(i=0;i<700;i++){var dx0=(Math.random()*2-1)*HALF,dz0=(Math.random()*2-1)*HALF,rr0=30+Math.random()*120;g.save();g.translate(dx0,dz0);g.rotate(WA+(Math.random()-.5)*.3);g.scale(1,.16+Math.random()*.12);
    var gd=g.createRadialGradient(0,0,0,0,0,rr0);gd.addColorStop(0,Math.random()<.5?'rgba(216,206,150,.12)':'rgba(88,84,44,.12)');gd.addColorStop(1,'rgba(200,190,130,0)');g.fillStyle=gd;g.beginPath();g.arc(0,0,rr0,0,6.3);g.fill();g.restore();}
  MAPD.r.forEach(function(r){if(r[1]===2||r[0]>4||r.nt)return;var p=pts(r[2],1);for(var k=0;k<p.length-1;k++){if(Math.random()>.05)continue;var a=p[k],b=p[k+1],t=Math.random(),x=a[0]+(b[0]-a[0])*t,z=a[1]+(b[1]-a[1])*t,rr=6+Math.random()*18;
    g.save();g.translate(x,z);g.rotate(WA+(Math.random()-.5)*.5);g.scale(1,.38+Math.random()*.25);var gd2=g.createRadialGradient(0,0,0,0,0,rr);gd2.addColorStop(0,'rgba(196,182,134,.6)');gd2.addColorStop(.55,'rgba(196,182,134,.35)');gd2.addColorStop(1,'rgba(196,182,134,0)');g.fillStyle=gd2;g.beginPath();g.arc(0,0,rr,0,6.3);g.fill();g.restore();}});
  // měkké halo kolem půdorysů (kontaktní stín na zemi, pod stopou)
  var aoT1=performance.now();
  var OFS=TEX*1.5,OFSW=OFS/s;g.save();g.shadowColor='rgba(28,20,12,.6)';g.shadowBlur=28*TEX/4096;g.shadowOffsetX=-OFS;g.fillStyle='#000';g.beginPath();   // tvar mimo plátno, jen stín dopadá na místo; shadowOffset je v pixelech (transformace na něj nepůsobí), proto se tvar posouvá ve světě o OFS/s
  MAPD.b.forEach(function(b){var p=pts(b[2],.5);p.forEach(function(q,i){i?g.lineTo(q[0]+OFSW,q[1]):g.moveTo(q[0]+OFSW,q[1]);});g.closePath();});
  g.fill();g.restore();window.__aoMs2=performance.now()-aoT1;
  // stopy budov
  g.save();g.shadowColor='rgba(28,20,12,.75)';g.shadowBlur=11*TEX/4096;g.fillStyle='rgba(70,60,50,.85)';g.beginPath();
  MAPD.b.forEach(function(b){var p=pts(b[2],.5);p.forEach(function(q,i){i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.closePath();});
  g.fill();g.restore();
  groundCanvas=c;
  return c;
}
// ---------- skutečné textury povrchů terénu (fáze 2) ----------
// Šest sad (assets/textures, CC0 Poly Haven) jako dvě pole textur (diffuse sRGB, normály datové): tDiff, tNor.
// Vážená maska povrchů: tMask (R hlína/pole, G tráva, B asfalt; základ je písek) a tMask2 (R beton), obě rozmazané.
// Vzhled hry zůstává v barvě groundCanvas, textura dodává jen poměr k vlastnímu průměru (tMean, počítá se po načtení).
var TERSETS=['sand_01','gravelly_sand','grass_ground','dry_mud_field_001','asphalt_02','concrete_floor_worn_001','rock_face_03','gravel_stones'];   // vrstvy 0..5 plošné povrchy, 6 skála (strmé svahy), 7 suť; low načítá jen 0..5
var TERU={tMask:{value:null},tMask2:{value:null},tDiff:{value:null},tNor:{value:null},tMean:{value:[0,1,2,3,4,5,6,7].map(function(){return new THREE.Vector3(1,1,1);})},uTexOn:{value:0},tOrtho:{value:null},uOrtho:{value:new THREE.Vector3(4000,4000,1/8000)},uOrthoOn:{value:0},uOrthoK:{value:.75},uOrthoD:{value:.25}};
function buildTerrainMasks(){
  var S1=LOWQ?1024:2048,S2=S1/2;
  function mk(sz){var c=document.createElement('canvas');c.width=c.height=sz;var g=c.getContext('2d',{alpha:false});g.fillStyle='#000';g.fillRect(0,0,sz,sz);var s=sz/(2*HALF);g.setTransform(s,0,0,s,HALF*s,HALF*s);g.lineCap='round';g.lineJoin='round';return {c:c,g:g};}
  var A=mk(S1),B=mk(S2);
  var GR={meadow:255,park:255,allot:255,orchard:255,pitch:255,cemet:200,scrub:170,forest:255},CN={resid:64,indus:235,runway:255};
  MAPD.a.forEach(function(a){
    var k=a[0],v=GR[k],cn=CN[k];
    if(k==='farm'||k==='water'||v){pathR(A.g,ringsOf(a));A.g.fillStyle=k==='farm'?'#f00':v?'rgb(0,'+v+',0)':'#000';A.g.fill('evenodd');}
    if(cn||k==='water'){pathR(B.g,ringsOf(a));B.g.fillStyle=cn?'rgb('+cn+','+cn+','+cn+')':'#000';B.g.fill('evenodd');}
  });
  B.g.strokeStyle='#fff';B.g.fillStyle='#fff';B.g.lineWidth=6;B.g.beginPath();   // zástavba a její okolí = beton
  MAPD.b.forEach(function(b){var p=pts(b[2],.5);p.forEach(function(q,i){i?B.g.lineTo(q[0],q[1]):B.g.moveTo(q[0],q[1]);});B.g.closePath();});
  B.g.fill();B.g.stroke();
  B.g.strokeStyle='#888';B.g.lineWidth=4;
  MAPD.rl.forEach(function(r){if(r.nt)return;var p=pts(r[1],1);B.g.beginPath();p.forEach(function(q,i){i?B.g.lineTo(q[0],q[1]):B.g.moveTo(q[0],q[1]);});B.g.stroke();});
  MAPD.r.slice().sort(function(a,b){return b[0]-a[0];}).forEach(function(r){   // silnice (od nejmenších): asfalt v A, v betonu vymazat
    if(r[1]===2||r[0]>3||r.nt)return;var p=pts(r[2],1);
    [[A,'#00f',2],[B,'#000',3]].forEach(function(o){o[0].g.strokeStyle=o[1];o[0].g.lineWidth=RW[r[0]]+o[2];o[0].g.beginPath();p.forEach(function(q,i){i?o[0].g.lineTo(q[0],q[1]):o[0].g.moveTo(q[0],q[1]);});o[0].g.stroke();});
  });
  function soft(o,px){var c=document.createElement('canvas');c.width=c.height=o.c.width;var g=c.getContext('2d',{alpha:false});g.filter='blur('+px+'px)';g.drawImage(o.c,0,0);return c;}
  function mtex(c){var t=new THREE.CanvasTexture(c);t.generateMipmaps=true;t.minFilter=THREE.LinearMipmapLinearFilter;t.anisotropy=4;return t;}
  TERU.tMask.value=mtex(soft(A,LOWQ?1:1.6));TERU.tMask2.value=mtex(soft(B,LOWQ?.6:1));
}
function loadTerrainTextures(){
  var t0=performance.now(),nor=(Q==='high'),ns=LOWQ?6:8,SETS=TERSETS.slice(0,ns);
  // high: 1024 px (soubory *_1k), mid/low 512; chybí-li 1k soubor původních 6 vrstev, celé se zopakuje v 512 (záloha)
  function run(N,sf){
    function url(s,k){return './assets/textures/'+s+'_'+k+sf+(s==='concrete_floor_worn_001'?'.webp':'.jpg');}
    function img(u){return new Promise(function(ok,no){var im=new Image();im.fetchPriority='low';im.onload=function(){ok(im);};im.onerror=function(){no(new Error(u));};im.src=u;});}
    var lut=new Float32Array(256);for(var i=0;i<256;i++){lut[i]=Math.pow(i/255,2.2);}   // stejné dekódování jako ve shaderu (pow 2,2), nespoléháme na hardwarové sRGB pole textur
    var cv=document.createElement('canvas');cv.width=cv.height=N;var cg=cv.getContext('2d',{willReadFrequently:true});
    function pix(im){cg.clearRect(0,0,N,N);cg.drawImage(im,0,0,N,N);return cg.getImageData(0,0,N,N).data;}
    function arr(ims,srgb,means){
      var d=new Uint8Array(N*N*4*ims.length);
      ims.forEach(function(im,L){var p=pix(im);d.set(p,L*N*N*4);
        if(means){var s=[0,0,0];for(var k=0;k<p.length;k+=16){s[0]+=lut[p[k]];s[1]+=lut[p[k+1]];s[2]+=lut[p[k+2]];}var n=p.length/16;means[L].set(s[0]/n,s[1]/n,s[2]/n);}});   // průměr z každého 4. pixelu (stačí, 1k je 4× větší)
      var t=new THREE.DataArrayTexture(d,N,N,ims.length);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.magFilter=THREE.LinearFilter;t.minFilter=THREE.LinearMipmapLinearFilter;t.generateMipmaps=true;
      t.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());t.needsUpdate=true;return t;
    }
    // vrstvy 6–7 (skála, suť) jsou volitelné: při selhání (404) nahradí vrstvu 0 (písek), míchání skály je pak neutrální; původních 6 musí projít vždy
    function lay(s,k,L){return L<6?img(url(s,k)):img(url(s,k)).catch(function(){window.__terOptMiss=(window.__terOptMiss||0)+1;return null;});}
    return Promise.all(SETS.map(function(s,L){return lay(s,'diff',L);}).concat(nor?SETS.map(function(s,L){return lay(s,'nor',L);}):[])).then(function(ims){
      for(var L=0;L<ims.length;L++)if(!ims[L])ims[L]=ims[L<ns?0:ns];
      TERU.tDiff.value=arr(ims.slice(0,ns),true,TERU.tMean.value);
      if(nor)TERU.tNor.value=arr(ims.slice(ns,2*ns),false,null);
      var tf0=performance.now(),f=function(){TERU.uTexOn.value=Math.min(1,(performance.now()-tf0)/600);if(TERU.uTexOn.value<1)requestAnimationFrame(f);};f();   // náběh 0,6 s podle času (ne podle snímků, ať jsou snímky v testech stejné)
      window.__terTex={ok:true,ms:Math.round(performance.now()-t0),opt:window.__terOptMiss||0,size:N};
    });
  }
  var hi=(Q==='high');
  (hi?run(1024,'_1k').catch(function(e){window.__terOptMiss=0;console.warn('Textury terénu 1k se nenačetly, zkouším 512:',e&&e.message);return run(512,'');}):run(512,''))
    .catch(function(e){window.__terTex={ok:false};console.warn('Textury terénu se nenačetly, zůstává základní vzhled:',e&&e.message);});
}
// Ortofoto ČÚZK (assets/map): high 4096², jinak 2048² (tint čte jen hrubé mipy, 4096 = ~85 MB GPU). Souřadnice: řádek 0 = sever (z = -4000), sloupec 0 = západ (x = -4000) v lokálních osách mapy; výsek mapy se posouvá o WOX/WOZ.
function loadOrtho(){
  var t0=performance.now(),N=Q==='high'?4096:2048;
  var im=new Image();im.fetchPriority='low';   // ortofoto jen zjemňuje barvu terénu: nesmí brzdit mapu a modely, bez kterých nejde začít
  im.onload=function(){
    var t=new THREE.Texture(im);t.colorSpace=THREE.SRGBColorSpace;t.flipY=false;t.generateMipmaps=true;t.minFilter=THREE.LinearMipmapLinearFilter;t.magFilter=THREE.LinearFilter;
    t.wrapS=t.wrapT=THREE.ClampToEdgeWrapping;t.anisotropy=2;t.needsUpdate=true;
    TERU.tOrtho.value=t;TERU.uOrtho.value.set(WOX+4000,WOZ+4000,1/8000);
    var tf0=performance.now(),f=function(){TERU.uOrthoOn.value=Math.min(1,(performance.now()-tf0)/900);if(TERU.uOrthoOn.value<1)requestAnimationFrame(f);};f();   // plynulý náběh podle času
    window.__ortho={ok:true,size:N,ms:Math.round(performance.now()-t0)};
  };
  im.onerror=function(){window.__ortho={ok:false,why:'load',size:N};console.warn('Ortofoto se nenačetlo, zůstává základní vzhled terénu.');};
  im.src='./assets/map/ortho_'+N+'.jpg';
}
var DET=null;
function makeDetailTex(){
  var N=256,data=new Uint8Array(N*N*4);
  function lat(sz){var a=new Float32Array(sz*sz);for(var i=0;i<a.length;i++)a[i]=Math.random();return a;}
  function vn(l,sz,x,y){var fx=x/N*sz,fy=y/N*sz,ix=Math.floor(fx),iy=Math.floor(fy),tx=fx-ix,ty=fy-iy;tx=tx*tx*(3-2*tx);ty=ty*ty*(3-2*ty);var i0=ix%sz,i1=(ix+1)%sz,j0=iy%sz,j1=(iy+1)%sz;return (l[j0*sz+i0]*(1-tx)+l[j0*sz+i1]*tx)*(1-ty)+(l[j1*sz+i0]*(1-tx)+l[j1*sz+i1]*tx)*ty;}
  var cfg=[[32,64,128],[8,16,32],[4,8,16]],L=cfg.map(function(c){return c.map(lat);}),W=[.5,.3,.2];
  for(var y=0;y<N;y++)for(var x=0;x<N;x++){
    var o=(y*N+x)*4;
    for(var ch=0;ch<3;ch++){var v=0;for(var k=0;k<3;k++)v+=vn(L[ch][k],cfg[ch][k],x,y)*W[k];data[o+ch]=Math.max(0,Math.min(255,Math.round((v-.5)*1.9*255+128)));}
    data[o+3]=255;
  }
  var t=new THREE.DataTexture(data,N,N,THREE.RGBAFormat);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.magFilter=THREE.LinearFilter;t.minFilter=THREE.LinearMipmapLinearFilter;t.generateMipmaps=true;t.anisotropy=4;t.needsUpdate=true;
  return t;
}
// Vložení kódu za (nebo před) chunk Three.js; když chunk v r187 neexistuje nebo se nenahradí, console.error (test to zachytí).
function chunkIns(src,name,code,before){
  var inc='#include <'+name+'>';
  if(!THREE.ShaderChunk[name]){console.error('chunk',name,'v Three.js neexistuje');return src;}
  if(src.indexOf(inc)<0){console.error('chunk',name,'není ve shaderu, nahrazení se nepovedlo');return src;}
  return src.replace(inc,function(){return before?code+'\n'+inc:inc+'\n'+code;});
}
// ---------- atmosféra (B4): stíny mraků, výšková mlha a prachový opar; jeden sdílený GLSL a uniformy pro bitvu (fogPatch v 70) i Mapu Prahy (w2Sh v 32) ----------
// Jen vizuál: čas z reálných snímků (atmoFrame v 75), žádný SRND ani vliv na simulaci. Low = beze změny (nic se nekompiluje).
var ATQ=(typeof Q!=='undefined'&&Q==='low')?0:(Q==='mid'?2:3);   // počet oktáv šumu mraků (0 = vypnuto)
var ATMOU={uCloud:{value:new THREE.Vector4(0,0,0,0)},uAtF:{value:new THREE.Vector4(205,0,0,0)},uAtC:{value:new THREE.Vector3(.5,.6,.7)},uAtD:{value:new THREE.Vector3(.7,.6,.45)},hk:new THREE.Vector2(205,0)};
// uCloud: xy = posun mraků (m), z = síla stínu 0–0,6 (0 = žádný), w = pokrytí (posun prahu)
var ATMO_CLOUD_GLSL=ATQ>0?['#define AT_OCT '+ATQ,'uniform vec4 uCloud;',
  'float atH(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}',
  'float atN(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);return mix(mix(atH(i),atH(i+vec2(1.0,0.0)),f.x),mix(atH(i+vec2(0.0,1.0)),atH(i+vec2(1.0,1.0)),f.x),f.y);}',
  'float atCloud(vec2 p){',
  ' if(uCloud.z<=0.0)return 1.0;',
  ' vec2 q=(p-uCloud.xy)/2000.0;float n=atN(q)*0.6+atN(q*2.3+vec2(7.1,3.7))*0.28;',
  '#if AT_OCT>2','n+=atN(q*5.1+vec2(2.3,9.2))*0.12;','#else','n+=0.06;','#endif',
  ' return 1.0-uCloud.z*smoothstep(0.38-uCloud.w,0.86-uCloud.w,n);}'].join('\n'):'float atCloud(vec2 p){return 1.0;}';
var ATMO_FOG_GLSL=['uniform vec4 uAtF;uniform vec3 uAtC;uniform vec3 uAtD;',
  // výšková mlha (hladina uAtF.x, hustota uAtF.y; stejný tvar jako w2FogH) a teplý prachový opar uAtF.z ve střední vzdálenosti (dál přebírá scene.fog)
  'vec3 atFog(vec3 c,vec3 wp){float d=distance(wp,cameraPosition);',
  ' float lay=1.0-smoothstep(uAtF.x-40.0,uAtF.x+75.0,wp.y);c=mix(c,uAtC,uAtF.y*lay*lay*(1.0-exp(-d/420.0))*0.7);',
  ' return mix(c,uAtD,uAtF.z*smoothstep(500.0,2600.0,d)*(1.0-smoothstep(3200.0,9000.0,d)));}'].join('\n');
function terrainDetail(mat){
  if(!DET)DET=makeDetailTex();
  fogPatch(mat,true);var prev=mat.onBeforeCompile;
  mat.onBeforeCompile=function(sh){
    prev(sh);sh.uniforms.detTex={value:DET};sh.uniforms.terSat=TERSAT;for(var k in TERU)sh.uniforms[k]=TERU[k];
    sh.vertexShader=chunkIns(chunkIns('varying float vDd;varying float vSl;varying vec3 vTn;varying float vTy;\n'+sh.vertexShader,'begin_vertex','vSl=1.0-normal.y;vTn=normal;'),'project_vertex','vDd=-mvPosition.z;vTy=(modelMatrix*vec4(transformed,1.0)).y;');
    var pre=[(LOWQ?'#define TER_LOW\n':'')+(Q!=='high'?'#define TER_NONOR\n':'#define TER_TRI\n'),'uniform sampler2D detTex;uniform vec2 terSat;varying float vDd;varying float vSl;\n#ifndef TER_LOW\nvarying vec3 vTn;varying float vTy;\n#endif',
      'uniform sampler2D tMask;uniform sampler2D tMask2;uniform sampler2DArray tDiff;uniform vec3 tMean[8];uniform float uTexOn;',
      'uniform sampler2D tOrtho;uniform vec3 uOrtho;uniform float uOrthoOn;uniform float uOrthoK;uniform float uOrthoD;',
      '#ifndef TER_NONOR','uniform sampler2DArray tNor;','#endif',
      'const mat2 TR0=mat2(0.8678,0.4969,-0.4969,0.8678);const mat2 TR1=mat2(0.6216,-0.7833,0.7833,0.6216);',   // natočení UV (~29° a ~-52°), proti viditelné mřížce dlaždic
      // poměr barvy textury k jejímu průměru (průměr vrstvy = 1), kontrast 1,6; textureGrad kvůli větvení podle vah (mipmapy)
      'vec3 terR(int L,vec2 pa,vec2 pb,vec4 da,vec4 db,float mx){',
      ' vec3 c=mx>0.999?vec3(0.0):textureGrad(tDiff,vec3(pa,float(L)),da.xy,da.zw).rgb*(1.0-mx);',
      ' if(mx>0.001)c+=textureGrad(tDiff,vec3(pb,float(L)),db.xy,db.zw).rgb*mx;',
      ' c=pow(c,vec3(2.2));float rl=dot(c,vec3(0.2126,0.7152,0.0722))/dot(tMean[L],vec3(0.2126,0.7152,0.0722));return vec3(max(1.0+(rl-1.0)*1.6,0.12));}',   // jen poměr svítivosti k průměru vrstvy: textura nebere sytost ani odstín paletě
      '#ifndef TER_NONOR',
      // normála OpenGL: obrázek je nahrán bez převrácení (v roste dolů), takže světové z = -G; zpět do světa otočením (g*R = R^T g)
      'vec2 terN(int L,vec2 pa,vec2 pb,vec4 da,vec4 db,float mx){',
      ' vec3 a=textureGrad(tNor,vec3(pa,float(L)),da.xy,da.zw).xyz*2.0-1.0;vec2 g=vec2(a.x,-a.y)*TR0*0.9*(1.0-mx);',
      ' if(mx>0.001){vec3 b=textureGrad(tNor,vec3(pb,float(L)),db.xy,db.zw).xyz*2.0-1.0;g+=vec2(b.x,-b.y)*TR1*0.5*mx;}',
      ' return g;}','#endif',
      // skála ve strmých svazích: triplanárně (jen high), jinak planárně jako ostatní vrstvy (smyčka níže)
      '#ifndef TER_LOW','const vec3 LWT=vec3(0.2126,0.7152,0.0722);','#endif',
      '#ifdef TER_TRI',
      'vec3 terC(int L,vec2 p,vec2 gx,vec2 gy){return pow(textureGrad(tDiff,vec3(p,float(L)),gx,gy).rgb,vec3(2.2));}',
      'vec3 terNt(int L,vec2 p,vec2 gx,vec2 gy){return textureGrad(tNor,vec3(p,float(L)),gx,gy).xyz*2.0-1.0;}',
      // P = světová poloha v měřítku textury, dX/dY její derivace (počítají se mimo větvení), w3 = váhy projekcí (x: rovina zy, y: shora, z: rovina xy); g = odchylka normály ve světě
      'float terT(int L,vec3 P,vec3 dX,vec3 dY,vec3 w3,out vec3 g){',
      ' vec3 c=vec3(0.0);g=vec3(0.0);float sw=0.0;',
      ' if(w3.y>0.02){vec2 q=TR0*P.xz,gx=TR0*dX.xz,gy=TR0*dY.xz;c+=w3.y*terC(L,q,gx,gy);vec3 a=terNt(L,q,gx,gy);vec2 t=vec2(a.x,-a.y)*TR0;g+=w3.y*vec3(t.x,0.0,t.y);sw+=w3.y;}',
      ' if(w3.x>0.02){c+=w3.x*terC(L,P.zy,dX.zy,dY.zy);vec3 a=terNt(L,P.zy,dX.zy,dY.zy);g+=w3.x*vec3(0.0,-a.y,a.x);sw+=w3.x;}',
      ' if(w3.z>0.02){c+=w3.z*terC(L,P.xy,dX.xy,dY.xy);vec3 a=terNt(L,P.xy,dX.xy,dY.xy);g+=w3.z*vec3(a.x,-a.y,0.0);sw+=w3.z;}',
      ' sw=max(sw,0.001);c/=sw;g/=sw;',
      ' return max(1.0+(dot(c,LWT)/dot(tMean[L],LWT)-1.0)*1.6,0.12);}',
      '#endif',sh.fragmentShader].join('\n');
    var det=['float dd=max(vDd,0.0);',
      'float f1=1.0-smoothstep(120.0,650.0,dd);float f2=1.0-smoothstep(500.0,3200.0,dd);',
      'vec3 dn=texture2D(detTex,vFogW/6.5).rgb;vec3 dm=texture2D(detTex,vFogW/47.0+vec2(0.37)).rgb;vec3 dl=texture2D(detTex,vFogW/330.0+vec2(0.71)).rgb;',
      // jemný a střední procedurální šum nahrazují textury (po načtení uTexOn=1), velkoplošný zůstává
      'float lum=(dn.r-0.5)*0.38*f1*(1.0-uTexOn)+(dm.g-0.5)*0.46*f2*(1.0-0.5*uTexOn)+(dl.b-0.5)*0.50;',
      'diffuseColor.rgb*=pow(max(1.0+lum,0.0),2.2);',
      // makro variace barvy a jasu (C4): velké skvrny ~30–130 m a ~10–40 m, teplejší/chladnější a světlejší/tmavší, proti opakování dlaždic
      '#ifndef TER_LOW',
      'float mcA=texture2D(detTex,vFogW/520.0+vec2(0.21,0.83)).b;float mcB=texture2D(detTex,vFogW/150.0+vec2(0.57,0.29)).g;',
      'diffuseColor.rgb*=mix(vec3(1.0),vec3(1.0+(mcA-0.5)*0.30+(mcB-0.5)*0.12,1.0+(mcA-0.5)*0.10,1.0-(mcA-0.5)*0.28-(mcB-0.5)*0.10)*(1.0+(mcB-0.5)*0.34),f2);',
      '#endif',   // r128 násobilo v gamma prostoru; r187 je lineární => stejný vzhled dá mocnina 2,2
      'vec3 tgW=vec3(0.0);float wrAll=0.0;',
      'if(uTexOn>0.001){',
      ' vec4 m1=texture2D(tMask,vMapUv);float wm=m1.r,wg=m1.g,wa=m1.b,wc=texture2D(tMask2,vMapUv).r;',
      ' float tt=wm+wg+wa+wc;if(tt>1.0){float kk=1.0/tt;wm*=kk;wg*=kk;wa*=kk;wc*=kk;tt=1.0;}',
      ' float wsl=smoothstep(0.07,0.26,vSl)*0.85*(1.0-wa);float k1=1.0-wsl;',   // svah: štěrkopísek
      ' float tw[8];tw[0]=(1.0-tt)*k1;tw[1]=wsl;tw[2]=wg*k1;tw[3]=wm*k1;tw[4]=wa;tw[5]=wc*k1;tw[6]=0.0;tw[7]=0.0;',
      // vyšlapaná hlína a blátivé okraje (C4): pásmo kolem rozmazaných okrajů asfaltu a zástavby (z masek) + šumové skvrny hlíny na zemi; hlína bere váhu písku a trávě
      ' float dirt=0.0;',
      '#ifndef TER_LOW',
      ' {float nA=texture2D(detTex,vFogW/160.0+vec2(0.41,0.07)).g,nB=texture2D(detTex,vFogW/52.0+vec2(0.8,0.33)).g;',
      '  float hl=max(texture2D(tMask,vMapUv,2.0).b-wa*0.8,0.0)+max(texture2D(tMask2,vMapUv,2.0).r-wc*0.8,0.0);float ed=smoothstep(0.03,0.2,hl)*(1.0-wa);',   // halo = rozmazaná maska minus ostrá: jen okraj kolem cesty a zástavby, ne jejich střed
      '  float pt=smoothstep(0.60,0.74,nA+(nB-0.5)*0.30)*(1.0-wa)*(1.0-wc);',
      '  dirt=clamp(ed*(0.45+1.1*nB)+pt*0.85,0.0,0.92)*(1.0-smoothstep(900.0,2200.0,dd));',
      '  float mvv=dirt*(tw[0]+tw[2]);tw[3]+=mvv;tw[0]*=1.0-dirt;tw[2]*=1.0-dirt;}',
      '#endif',
      // skála (6) a suť (7) podle sklonu s šumem a mírným posunem podle nadmořské výšky (hřbety jsou obnaženější); ne na asfaltu a betonu
      '#ifndef TER_LOW',
      ' float rn=texture2D(detTex,vFogW/41.0+vec2(0.52,0.19)).g;float slr=vSl+(rn-0.5)*0.12+smoothstep(240.0,380.0,vTy)*0.03;',
      ' float wrk=smoothstep(0.18,0.40,slr)*(1.0-wa)*(1.0-wc);float wsc=smoothstep(0.08,0.29,slr)*0.9*(1.0-wa)*(1.0-0.7*wc)*(1.0-wrk);',
      ' float kr=(1.0-wrk)*(1.0-0.85*wsc);for(int i=0;i<6;i++)tw[i]*=kr;tw[6]=wrk;tw[7]=wsc;',
      '#endif',
      '#ifdef TER_LOW',' vec2 pa=TR0*vFogW*0.125;vec2 pb=pa;float mx=0.0;','#else',
      ' vec2 pa=TR0*vFogW*0.25;vec2 pb=TR1*vFogW*(1.0/23.0)+vec2(0.37,0.11);',   // dvě měřítka UV: ~4 m a ~23 m
      ' float tn=texture2D(detTex,vFogW/97.0+vec2(0.13)).g;float mx=clamp(mix(0.30+(tn-0.5)*1.2,1.0,smoothstep(50.0,220.0,dd)),0.0,1.0);',   // šumem a vzdáleností přechod na hrubé měřítko
      '#endif',
      ' vec4 da=vec4(dFdx(pa),dFdy(pa)),db=vec4(dFdx(pb),dFdy(pb));',
      ' vec3 acc=vec3(0.0);float ws=0.0;vec3 tg=vec3(0.0);',
      '#ifdef TER_TRI',
      ' vec3 Pw=vec3(vFogW.x,vTy,vFogW.y);vec3 dXw=dFdx(Pw),dYw=dFdy(Pw);',
      '#endif',
      ' for(int L=0;L<8;L++){float w=tw[L];',
      '#ifdef TER_TRI','  if(L==6)continue;','#endif',
      '  if(w>0.03){acc+=w*terR(L,pa,pb,da,db,mx);ws+=w;',
      '#ifndef TER_NONOR','   vec2 gg=terN(L,pa,pb,da,db,mx);tg+=w*vec3(gg.x,0.0,gg.y);','#endif','  }}',
      '#ifdef TER_TRI',
      // skála triplanárně, dvě měřítka (~4,5 m a ~21 m) jako ostatní vrstvy; váhy projekcí z (natažené) normály sítě
      ' if(tw[6]>0.03){vec3 tn3=pow(abs(normalize(vTn)),vec3(4.0));tn3/=tn3.x+tn3.y+tn3.z;',
      '  vec3 ga=vec3(0.0),gb=vec3(0.0);float ra=1.0,rb=1.0;',
      '  if(mx<0.999)ra=terT(6,Pw*0.22,dXw*0.22,dYw*0.22,tn3,ga);',
      '  if(mx>0.001)rb=terT(6,Pw*0.047+vec3(0.37,0.11,0.23),dXw*0.047,dYw*0.047,tn3,gb);',
      '  acc+=tw[6]*vec3(mix(ra,rb,mx));ws+=tw[6];tg+=tw[6]*mix(ga*0.9,gb*0.5,mx);}',
      '#endif',
      ' if(ws>0.0){diffuseColor.rgb*=mix(vec3(1.0),acc/ws*1.12,uTexOn);diffuseColor.rgb*=mix(vec3(1.0),vec3(0.86,0.74,0.60),dirt*uTexOn);tgW=tg/ws*(1.0-smoothstep(150.0,700.0,dd))*uTexOn;',
      '#ifndef TER_LOW',
      // skála a suť mají vlastní odstín: svítivost základu zůstává, chroma se míchá k průměrné barvě skály
      '  float wsr=tw[6]+tw[7];wrAll=clamp(wsr/ws,0.0,1.0);',
      '  if(wsr>0.001){vec3 rcm=(tMean[6]*tw[6]+tMean[7]*tw[7])/wsr;vec3 cr=mix(vec3(1.0),rcm/dot(rcm,LWT),0.5);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(dot(diffuseColor.rgb,LWT))*cr,wrAll*0.85*uTexOn);}',
      '#endif',
      ' }',
      '}',
      // ortofoto jako nízkofrekvenční tint (jen odstín a sytost, jas zůstává): rozmazané mipmapou (bias), tlumené k písku, násobí barvu podkladu
      'if(uOrthoOn>0.001){',
      ' vec3 oc=max(texture2D(tOrtho,(vFogW+uOrtho.xy)*uOrtho.z,3.0).rgb,vec3(0.004));float ol=dot(oc,vec3(0.2126,0.7152,0.0722));',
      ' vec3 ch=clamp(oc/ol,vec3(0.45),vec3(1.7));ch=mix(ch,vec3(1.18,1.0,0.78),uOrthoD);ch=mix(vec3(1.0),ch,uOrthoK);',
      ' vec3 tt0=diffuseColor.rgb*ch;tt0*=dot(diffuseColor.rgb,vec3(0.2126,0.7152,0.0722))/max(dot(tt0,vec3(0.2126,0.7152,0.0722)),1e-4);',
      ' diffuseColor.rgb=mix(diffuseColor.rgb,tt0,uOrthoOn);}',
      'float ldf=dot(diffuseColor.rgb,vec3(0.2126,0.7152,0.0722));diffuseColor.rgb=max(mix(vec3(ldf),diffuseColor.rgb,1.0+(fogPost>0.5?terSat.x:0.0)*(1.0-smoothstep(0.10,terSat.y,ldf))),vec3(0.0));',   // s postem: tmavá půda (les) je v r128 sytější (ACES na surových hodnotách), r187 ji po sRGB kódování odbarvuje do bílomodra
      'float rk=smoothstep(0.09,0.30,vSl);diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*vec3(0.6121,0.5156,0.4281),rk*0.65*(1.0-0.8*wrAll));'].join('\n');
    var bump='{vec3 nw=inverseTransformDirection(normal,viewMatrix);nw=normalize(nw+tgW);normal=normalize(transformDirection(nw,viewMatrix));}';
    sh.fragmentShader=chunkIns(pre,'map_fragment',det);
    if(Q==='high')sh.fragmentShader=chunkIns(sh.fragmentShader,'normal_fragment_maps',bump);
  };
  return mat;
}
function buildTerrainMesh(){
  // beta2 (MAPD.v2): H má 2 m, síť se kreslí po MAP2RS m (každý k-tý vzorek, vrcholy přesně na vzorcích DMR)
  var kk=MAPD.v2?Math.max(1,Math.round(MAP2RS/G)):1,seg=Math.round((NG-1)/kk),gg=new THREE.PlaneGeometry(2*HALF,2*HALF,seg,seg);gg.rotateX(-Math.PI/2);
  var pos=gg.attributes.position;
  for(var i=0;i<pos.count;i++)pos.setY(i,kk===1?HT[i]:HT[Math.floor(i/(seg+1))*kk*NG+(i%(seg+1))*kk]);
  gg.computeVertexNormals();
  var nrm=gg.attributes.normal;for(i=0;i<nrm.count;i++){var nx=nrm.getX(i)*1.7,ny=nrm.getY(i),nz=nrm.getZ(i)*1.7,nl=Math.hypot(nx,ny,nz);nrm.setXYZ(i,nx/nl,ny/nl,nz/nl);}
  buildTerrainMasks();afterModels(function(){loadTerrainTextures();if(!MAPD.v2)loadOrtho();else window.__ortho={ok:false,why:'v2'};});   // ortofoto je ve starých osách mapy: v beta2 se nepoužívá   // textury a ortofoto (až 3,7 MB) se stahují až po modelech jednotek: začátek bitvy na nich nezávisí
  var tex=sTex(new THREE.CanvasTexture(groundCanvas));
  tex.anisotropy=renderer.capabilities.getMaxAnisotropy();tex.minFilter=THREE.LinearMipmapLinearFilter;
  var m=new THREE.Mesh(gg,terrainDetail(LOWQ?new THREE.MeshLambertMaterial({map:tex}):new THREE.MeshStandardMaterial({map:tex,roughness:1,metalness:0})));
  m.receiveShadow=true;scene.add(m);
  if(MAPD.v2){   // sukně po obvodu výřezu (svislý pás 40 m dolů), ať okraj nad okolím z W2 nemá škvíru
    var sp=[],si=[],E=[[-1,-1,1,-1],[1,-1,1,1],[1,1,-1,1],[-1,1,-1,-1]];
    E.forEach(function(e){var n0=sp.length/3;for(var t=0;t<=seg;t++){var x=HALF*(e[0]+(e[2]-e[0])*t/seg),z=HALF*(e[1]+(e[3]-e[1])*t/seg),y=H(x,z);sp.push(x,y,z,x,y-40,z);if(t){var b0=n0+2*(t-1);si.push(b0,b0+1,b0+2,b0+2,b0+1,b0+3);}}});
    var sg=new THREE.BufferGeometry();sg.setAttribute('position',new THREE.Float32BufferAttribute(sp,3));sg.setIndex(si);sg.computeVertexNormals();
    scene.add(new THREE.Mesh(sg,fogPatch(new THREE.MeshLambertMaterial({color:0x7b6f4a,side:THREE.DoubleSide}))));
  }
  // okolí mimo mapu
  var sk=new THREE.Mesh(new THREE.PlaneGeometry(30000,30000),fogPatch(new THREE.MeshLambertMaterial({color:0x9a9660})));
  sk.rotation.x=-Math.PI/2;sk.position.y=150;scene.add(sk);
  if(MAPD.v2){var hmn=1e9;for(var hq=0;hq<HT.length;hq+=7)if(HT[hq]<hmn)hmn=HT[hq];sk.position.y=hmn-30;}   // beta2: pod nejnižším místem výseku (okolí z W2 leží nad ní)
  // okraj – tmavý val
  var edge=new THREE.Mesh(new THREE.BoxGeometry(2*HALF+40,1,2*HALF+40),new THREE.MeshBasicMaterial({color:0x5a4630,wireframe:true}));
  edge.position.y=150;edge.visible=false;scene.add(edge);
}
function buildWater(){
  var mat=waterPatch(fogPatch(new THREE.MeshStandardMaterial({color:0x42685c,roughness:.22,metalness:.2,transparent:true,opacity:.92})));
  iblReg(mat,.8);   // odraz oblohy (js/10, IBL; na low nic)
  WATERS.forEach(function(w){
   classify(w.rs).forEach(function(sh){
    var v=sh.o.map(function(q){return new THREE.Vector2(q[0],q[1]);});
    if(THREE.ShapeUtils.isClockWise(v))v.reverse();
    var holes=sh.h.map(function(h){var hv=h.map(function(q){return new THREE.Vector2(q[0],q[1]);});if(!THREE.ShapeUtils.isClockWise(hv))hv.reverse();return hv;});
    var all=v.concat.apply(v,holes);
    var tris;try{tris=THREE.ShapeUtils.triangulateShape(v,holes);}catch(e){tris=[];}
    var P=[];tris.forEach(function(t){for(var k=0;k<3;k++){var q=all[t[k]];P.push(q.x,w.lvl,q.y);}});
    var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.computeVertexNormals();fixNormals(g);   // slivery triangulace vody dávají nulovou normálu
    var m=new THREE.Mesh(g,mat);m.receiveShadow=true;scene.add(m);
   });
  });
}
window.__ppLoaded.push('30-teren');
