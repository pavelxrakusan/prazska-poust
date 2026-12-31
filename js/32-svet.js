'use strict';
// Pražská poušť (beta2) – jádro hry, část 32-svet: svět beta2 – streamovaný terén celé Prahy z dlaždic DMR 5G (W2) a režim „Mapa Prahy“.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// Data: data/terrain/manifest.json + L{0,1,3}/{tx}_{tz}.dem (pipeline/build/terrain.py, formát v data/terrain/README.md). Nic z toho se nenačte,
// dokud se W2 nepoužije (režim Mapa Prahy nebo W2.ensure), takže bitva beta2 jede beze změny.
//
// Souřadnice: svět = S-JTSK (EPSG:5514) s počátkem E0/N0 z manifestu: x = E − E0 (východ), z = −(N − N0) (jih), y = m n. m.
// Osy S-JTSK jsou v Praze vůči zeměpisnému severu stočené asi o 7,9° (meridiánová konvergence): „sever“ světa (−z) není přesně sever.
//
// Quadtree uzlů (každá úroveň má poloviční velikost dlaždice, 4 potomci):
//   V2 10 240 m (krok 80 m)  ← složeno ve workeru ze 4 × V1
//   V1  5 120 m (krok 40 m)  ← složeno ze 4 × L0
//   L0  2 560 m (krok 20 m)  celá Praha, vždy v paměti
//   L1  1 280 m (krok 10 m)  celá Praha, LRU cache
//   L3    640 m (krok  2 m)  jen domácí výřez, LRU cache
// Životní cyklus uzlu: st 0 nic → 1 ve frontě → 2 ve workeru (fetch + DecompressionStream + dekodér + normály + chyby kroků) → 3 připraven
// (textury R16UI výšky + RG8 normály, materiál, mesh se sdílenou geometrií mřížky) → vystěhování LRU zpět na 0; 4 = chyba.
// Vykreslení: uzel se rozdělí, když chyba dat (edata) nebo velikost vzorku v pixelech na obrazovce přesáhne práh; připravení potomci
// kreslí svůj kvadrant, rodič zbytek (maska kvadrantů v shaderu). Krok mřížky (1, 2, 4… vzorky) podle promítnuté chyby, plynulé morfování
// výšek ke kroku 2s, sukně proti trhlinám. Výšky se čtou v shaderu (texelFetch), geometrie je sdílená, za běhu se žádná nestaví.
// Sdílené kusy shaderů Mapy Prahy (terén 32, budovy 33, silnice/voda/stromy 34):
// W2LU_GLSL: rastr ploch po dlaždicích L1 – přehled 20 m/px přes celou obálku (uLuO plochy+silnice, uLuU střechy budov), detail 2,5 m/px
//   v poli textur (uLuD, vrstva z indexu uLuI: R = vrstva+1, G = 255 když dlaždice kreslí budovy geometrií, pak se rastr střech nekreslí).
//   Hodnoty jsou lineární a premultiplikované (a = síla tónu), takže lineární filtrování nedělá tmavé lemy.
// W2SH_GLSL: vlastní stínová mapa (ortho kamera ve směru slunce, hloubka v DepthTexture), bilineární PCF ze 4 vzorků, okraj výřezu plynule bez stínu.
var W2LU_GLSL=['uniform sampler2D uLuO;uniform sampler2D uLuU;uniform sampler2D uLuI;uniform highp sampler2DArray uLuD;uniform vec4 uLuB;uniform vec4 uLuK;',
  'vec4 w2Lu(vec2 xz,float mpp,out vec4 ub){',
  ' vec2 ou=(xz-uLuB.xy)/uLuB.zw;float inb=uLuK.x*step(0.0,ou.x)*step(0.0,ou.y)*step(ou.x,1.0)*step(ou.y,1.0);',
  ' vec4 t=texture2D(uLuO,ou);vec4 u=texture2D(uLuU,ou);',
  ' vec2 tc=(xz-uLuB.xy)/1280.0;ivec2 ti=clamp(ivec2(floor(tc)),ivec2(0),ivec2(uLuK.zw)-1);vec2 ind=texelFetch(uLuI,ti,0).rg*255.0;',
  ' ub=u*min(1.9,0.95/max(u.a,0.01))*(1.0-step(127.0,ind.g))*inb;',   // pokrytí střechami zesílené (bloky domů z výšky čitelné)
  ' if(ind.r>0.5&&mpp<3.2&&inb>0.5){vec4 d=texture(uLuD,vec3(fract(tc),ind.r-1.0));t=mix(t,d,1.0-smoothstep(1.6,3.2,mpp));}',
  ' return t*inb;}'].join('\n');
// W2CUT_GLSL: v bitvě (36-mapa2) se svět kreslí jen za hranou bitevního výřezu: uCut = obdélník v souřadnicích scény (lokálně k bitvě), uvnitř discard.
// Okolí mimo výřez se od hrany plynule ztmaví a odbarví („neprozkoumané“): w2OutK = 0 u hrany, 1 od W2OUTW m; w2O čte w2FogH. Vypnuté výřezem uCut.x>=uCut.z (Mapa Prahy).
var W2OUTW='200.0';
var W2CUT_GLSL='uniform vec4 uCut;\nfloat w2OutK(vec2 p){if(uCut.x>=uCut.z)return 0.0;float d=max(max(uCut.x-p.x,p.x-uCut.z),max(uCut.y-p.y,p.y-uCut.w));float t=1.0-clamp((d+50.0)/'+W2OUTW+',0.0,1.0);return 1.0-t*t*t;}\n#define W2CUT(p) {if(p.x>uCut.x&&p.x<uCut.z&&p.y>uCut.y&&p.y<uCut.w)discard; w2O=w2OutK(p);}';
var W2SH_GLSL=[ATMO_CLOUD_GLSL,'uniform sampler2D uShT;uniform mat4 uShM;uniform vec4 uShP;',
  'float w2Sh0(vec3 wp,vec3 n,float nl){',
  ' if(uShP.x<0.5||nl<=0.0)return 1.0;',
  ' vec4 c=uShM*vec4(wp+n*uShP.y*1.3,1.0);vec3 s=c.xyz/c.w*0.5+0.5;',
  ' if(s.x<0.0||s.y<0.0||s.x>1.0||s.y>1.0||s.z>1.0)return 1.0;',
  ' float e=uShP.z;vec2 tc=s.xy/e-0.5;vec2 f=fract(tc);vec2 b=(floor(tc)+0.5)*e;float z=s.z-uShP.w;',
  ' float a=step(z,texture2D(uShT,b).r),bb=step(z,texture2D(uShT,b+vec2(e,0.0)).r),cc=step(z,texture2D(uShT,b+vec2(0.0,e)).r),dd=step(z,texture2D(uShT,b+vec2(e)).r);',
  ' float sh=mix(mix(a,bb,f.x),mix(cc,dd,f.x),f.y);vec2 q=abs(s.xy-0.5)*2.0;',
  ' return 0.2+0.8*mix(sh,1.0,smoothstep(0.8,1.0,max(q.x,q.y)));}',
  'float w2Sh(vec3 wp,vec3 n,float nl){return w2Sh0(wp,n,nl)*atCloud(wp.xz);}',   // stíny mraků (B4, 30-teren): jen přímé slunce, všude kde se w2Sh používá
  // výšková mlha (7b): uFogHK.x = hladina v m n. m., .y = hustota 0–1 (0 = vypnuto). Pod hladinou plná, nad ní plynule mizí; s vzdáleností houstne.
  // Volají ji terén, budovy, silnice, voda i dominanty (33–35): c=w2FogH(c,uFogC,vW.y,vDepth); uniform uFogHK je v W2.uniforms().
  'uniform vec2 uFogHK;float w2O=0.0;',
  'vec3 w2FogH(vec3 c,vec3 fc,float h,float d){',
  ' if(w2O>0.0){float l0=dot(fc,vec3(0.2126,0.7152,0.0722));float dk=0.012+0.03*clamp(l0*2.2,0.0,1.0);c=mix(c,vec3(min(dot(c,vec3(0.2126,0.7152,0.0722)),0.45))*vec3(0.92,0.97,1.06)*dk*1.3,min(1.0,w2O*1.15));}',
  ' if(uFogHK.y<=0.0)return c;',
  ' float lay=1.0-smoothstep(uFogHK.x-40.0,uFogHK.x+75.0,h);float f=uFogHK.y*lay*lay*(1.0-exp(-max(d,0.0)/420.0))*0.7;',   // pojistka max(d,0): u MSAA se okrajový vzorek na zešikmené sukni dlaždice extrapoluje na záporné vDepth, exp(+) = Inf -> bloom z jednoho pixelu rozsvítil půl snímku; houstne k dnu údolí a se vzdáleností, nikdy plně neprosvítá
  ' float l=dot(fc,vec3(0.2126,0.7152,0.0722));return mix(c,vec3(l)*vec3(0.74,0.86,1.04)*0.85,f);}'].join('\n');   // stín nikdy úplně bez slunce (rozptyl), shora zůstanou ulice čitelné
var W2MAPA=/(?:^|[#&])mapa(?:&|$)/.test(location.hash);   // režim Mapa Prahy z adresy (init v 99-start hash maže, proto se čte hned)
var W2=(function(){
  var ND=65535,BASE='data/terrain/';
  // rozpočty podle kvality (Q z 10-render): práh chyby v px, rozlišení normál v px na vzorek, trojúhelníky, draw cally, paměť dlaždic, workery, souběžné úlohy
  var QC={low:{tau:4,nres:6,tris:2e6,calls:125,mem:48<<20,wk:1,par:4},mid:{tau:2.5,nres:4,tris:3e6,calls:190,mem:128<<20,wk:2,par:6},high:{tau:1.6,nres:3,tris:4e6,calls:250,mem:256<<20,wk:2,par:8}}[Q]||{tau:2.5,nres:4,tris:3e6,calls:190,mem:128<<20,wk:2,par:6};
  var LV=[{id:'V2',T:10240,step:80,n:129},{id:'V1',T:5120,step:40,n:129},{id:'L0',lod:0},{id:'L1',lod:1},{id:'L3',lod:3}];
  // popisky míst: WGS84 zastávek z PID GTFS (data.pid.cz, CC BY 4.0, stops.txt 2026-12-17) převedené přes pyproj EPSG:4326 → 5514 (pipeline/common/crs.py, lonlat_to_world)
  var LBL=[['Točná',201,1750],['Modřany',-1341,-2030],['Pražský hrad',-372,-11859],['Václavské náměstí',1388,-10309],['Zličín',-8593,-8611],['Petřín',-642,-10624]];
  var api={on:false,ready:false,man:null,stats:{},cfg:QC,err:null,labels:LBL};
  var N={},ROOTS=[],PQ=[],JOBS={},RES=[],WK=[],wkI=0,jobId=0,inflight=0,FR=0,bytes=0,initP=null;
  var TZ0=null,DRAWN=[],SCN=null,GRP=null,SKY2=null,PLANE=null,SHU=null,GEO={},tau=QC.tau,save=null,dbgT=0;
  var STB={built:0,wms:0,wmax:0,ums:0,umax:0,fail:0,ev:0};
  var _fr=new THREE.Frustum(),_pm=new THREE.Matrix4(),_bx=new THREE.Box3();
  function key(li,tx,tz){return li+':'+tx+':'+tz;}
  // ---------- manifest a quadtree ----------
  function init(){
    if(initP)return initP;
    initP=fetch(BASE+'manifest.json').then(function(r){if(!r.ok)throw new Error('manifest HTTP '+r.status);return r.json();}).then(function(m){
      if(m.format!=='PDT1'||m.version!==1)throw new Error('nepodporovaný manifest');
      api.man=m;api.E0=m.crs.E0;api.N0=m.crs.N0;
      var qo=m.quantization.offset,qq=m.quantization.quant;
      [2,3,4].forEach(function(li){var L=m.levels['L'+LV[li].lod];LV[li].T=L.tileSize;LV[li].step=L.step;LV[li].n=L.samples;
        L.tiles.forEach(function(t){var nd=mk(li,t[0],t[1]);nd.sha=t[5];nd.minH=qo+t[3]*qq;nd.maxH=qo+t[4]*qq;nd.fbytes=t[2];});});
      // virtuální úrovně V1, V2 nad L0
      [1,0].forEach(function(li){for(var k in N){var c=N[k];if(c.li!==li+1)continue;var p=N[key(li,Math.floor(c.tx/2),Math.floor(c.tz/2))]||mk(li,Math.floor(c.tx/2),Math.floor(c.tz/2));p.minH=Math.min(p.minH,c.minH);p.maxH=Math.max(p.maxH,c.maxH);}});
      var bx=[1e9,1e9,-1e9,-1e9];
      for(var k in N){var nd=N[k];
        if(nd.li<4){nd.kids=[];var any=false;for(var j=0;j<4;j++){var c=N[key(nd.li+1,2*nd.tx+(j&1),2*nd.tz+(j>>1))]||null;nd.kids.push(c);if(c){c.parent=nd;any=true;}}if(!any)nd.kids=null;}
        if(nd.li===0)ROOTS.push(nd);
        if(nd.li===3){bx[0]=Math.min(bx[0],nd.x0);bx[1]=Math.min(bx[1],nd.z0);bx[2]=Math.max(bx[2],nd.x0+nd.T);bx[3]=Math.max(bx[3],nd.z0+nd.T);}
      }
      api.bounds=bx;
      setupGPU();
      for(k in N){nd=N[k];if(nd.li<=2){nd.pin=true;if(nd.li===2)request(nd,1e6);}}   // L0 a virtuální úrovně trvale v paměti
      api.ready=true;return api;
    }).catch(function(e){api.err=String(e&&e.message||e);console.warn('W2: terén se nenačetl:',api.err);throw e;});
    return initP;
  }
  function mk(li,tx,tz){var L=LV[li],nd={li:li,tx:tx,tz:tz,T:L.T,step:L.step,n:L.n,x0:tx*L.T,z0:tz*L.T,minH:1e9,maxH:-1e9,st:0,kids:null,parent:null,pin:false,last:0,pri:0,rq:0,q:null,err:null,edata:0,mesh:null,mat:null,ht:null,nt:null,mem:0,skirt:0};N[key(li,tx,tz)]=nd;return nd;}
  // ---------- workery a fronta ----------
  function worker(){
    if(!WK.length){for(var i=0;i<QC.wk;i++){var w=new Worker('js/workers/terrain-worker.js');w.onmessage=onMsg;w.onerror=function(e){console.warn('W2 worker:',e.message);};WK.push(w);}}
    return WK[(wkI++)%WK.length];
  }
  function request(nd,pri){
    if(nd.st===3||nd.st===4||nd.st===2){return;}
    nd.rq=FR;
    if(nd.st===1){if(pri>nd.pri)nd.pri=pri;return;}
    nd.st=1;nd.pri=pri;PQ.push(nd);
  }
  function byPri(a,b){return b.pri-a.pri;}
  function dispatch(){
    if(PQ.length>1)PQ.sort(byPri);
    for(var i=0;i<PQ.length&&inflight<QC.par;){
      var nd=PQ[i];
      if(!nd.pin&&FR-nd.rq>90){PQ.splice(i,1);nd.st=0;continue;}   // už ho nikdo nechce
      if(nd.li<2){   // virtuální úroveň: složit z potomků, až jsou všichni hotoví
        var ok=true,kq=[];for(var j=0;j<4;j++){var c=nd.kids&&nd.kids[j];if(c&&c.st!==3&&c.st!==4){ok=false;request(c,nd.pri);}kq.push(c&&c.st===3?c.q.slice():null);}
        if(!ok){i++;continue;}
        nd.edata=0;for(j=0;j<4;j++){c=nd.kids[j];if(c&&c.st===3)nd.edata=Math.max(nd.edata,c.err.length>1?c.err[1]:0);}
        PQ.splice(i,1);nd.st=2;inflight++;var id=++jobId;JOBS[id]=nd;
        worker().postMessage({id:id,op:'synth',kids:kq,n:nd.n,step:nd.step},kq.filter(function(x){return x;}).map(function(x){return x.buffer;}));
        continue;
      }
      PQ.splice(i,1);nd.st=2;inflight++;id=++jobId;JOBS[id]=nd;
      worker().postMessage({id:id,op:'tile',url:new URL(BASE+'L'+LV[nd.li].lod+'/'+nd.tx+'_'+nd.tz+'.dem?h='+(nd.sha||'').slice(0,12),location.href).href,n:nd.n,step:nd.step});
    }
  }
  function onMsg(e){var m=e.data,nd=JOBS[m.id];delete JOBS[m.id];inflight--;if(!nd)return;RES.push([nd,m]);}
  // výsledky z workeru: textury a materiál, po částech (nejvýš ~4 ms za snímek), ať nevznikají záseky
  function activate(){
    var t0=performance.now();
    while(RES.length&&performance.now()-t0<4){
      var r=RES.shift(),nd=r[0],m=r[1];
      if(!m.ok){nd.st=4;STB.fail++;console.warn('W2: dlaždice',LV[nd.li].id,nd.tx,nd.tz,'se nenačetla:',m.why);continue;}
      var u0=performance.now();
      nd.q=m.q;nd.err=m.err;if(m.maxH>=m.minH){nd.minH=m.minH;nd.maxH=m.maxH;}
      if(nd.li>=2)nd.edata=Math.max(.5*(m.err.length>1?m.err[1]:0),.05*nd.step);
      nd.skirt=Math.max.apply(null,m.err)+.02*nd.T+2;
      var ht=new THREE.DataTexture(m.q,nd.n,nd.n,THREE.RedIntegerFormat,THREE.UnsignedShortType);ht.internalFormat='R16UI';ht.minFilter=ht.magFilter=THREE.NearestFilter;ht.generateMipmaps=false;ht.unpackAlignment=1;ht.needsUpdate=true;
      var nt=new THREE.DataTexture(m.nrm,nd.n,nd.n,THREE.RGFormat,THREE.UnsignedByteType);nt.minFilter=THREE.LinearMipmapLinearFilter;nt.magFilter=THREE.LinearFilter;nt.generateMipmaps=true;nt.unpackAlignment=1;nt.wrapS=nt.wrapT=THREE.ClampToEdgeWrapping;nt.needsUpdate=true;
      var mat=new THREE.ShaderMaterial({uniforms:Object.assign({uHt:{value:ht},uNt:{value:nt},uInfo:{value:new THREE.Vector4(nd.step,nd.n,nd.skirt,1)},uMorph:{value:new THREE.Vector2(1e9,0)},uMask:{value:0}},SHU),
        vertexShader:VS,fragmentShader:FS,defines:Q==='low'?{}:Q==='high'?{W2_TEX:'',W2_HI:''}:{W2_TEX:''}});
      var me=new THREE.Mesh(geo(nd.n,1),mat);me.position.set(nd.x0,0,nd.z0);me.matrixAutoUpdate=false;me.updateMatrix();me.frustumCulled=false;me.visible=false;GRP.add(me);
      try{renderer.initTexture(ht);renderer.initTexture(nt);}catch(_){}
      nd.ht=ht;nd.nt=nt;nd.mat=mat;nd.mesh=me;nd.st=3;nd.last=FR;nd.mem=nd.n*nd.n*6;bytes+=nd.mem;
      var um=performance.now()-u0;STB.built++;STB.wms+=m.ms;STB.wmax=Math.max(STB.wmax,m.ms);STB.ums+=um;STB.umax=Math.max(STB.umax,um);
      if(nd.parent&&nd.parent.li<2&&nd.parent.st===0)request(nd.parent,1e6);   // složit nadřazenou virtuální úroveň
      if(nd.li===2&&!SHU.uRiv.value.z)riverProfile();
    }
  }
  // Hladina Vltavy (dočasně, než přijde voda z OSM): v každém pásu z po 640 m nejnižší vzorek L0 v koridoru řeky (x −5 až +6 km),
  // od pásu u počátku na sever hladina nesmí stoupat ani skočit o víc než 6 m (jámy, zářezy), na jih naopak; jinak platí předchozí pás.
  function riverProfile(){
    for(var k in N)if(N[k].li===2&&N[k].st!==3&&N[k].st!==4)return;
    var U=SHU.uRiv.value,L=SHU.uRivL.value,raw=new Float32Array(64).fill(1e9),i,r,c;
    for(k in N){var nd=N[k];if(nd.li!==2||nd.st!==3)continue;
      for(r=0;r<nd.n;r+=2){var z=nd.z0+r*nd.step,bi=Math.floor((z-U.x)/U.y);if(bi<0||bi>63)continue;
        for(c=0;c<nd.n;c+=2){var x=nd.x0+c*nd.step;if(x<-5000||x>6000)continue;var v=nd.q[r*nd.n+c];if(v!==ND&&150+.05*v<raw[bi])raw[bi]=150+.05*v;}}}
    var a=Math.floor(-U.x/U.y),h,prev;   // kotva: pás u počátku světa (Modřany), tam řeka v koridoru určitě je
    L[a]=raw[a]<1e8?raw[a]:190;
    for(prev=L[a],i=a-1;i>=0;i--){h=raw[i];if(h>prev+.3||h<prev-6)h=prev;L[i]=prev=h;}   // k severu hladina klesá (jezy do ~4 m na pás); výš = řeka mimo koridor, o víc níž = jáma
    for(prev=L[a],i=a+1;i<64;i++){h=raw[i];if(h<prev-.3||h>prev+6)h=prev;L[i]=prev=h;}
    U.z=1;api.river=Array.prototype.slice.call(L);
  }
  function evict(nd){
    if(nd.st!==3)return;
    GRP.remove(nd.mesh);nd.mat.dispose();nd.ht.dispose();nd.nt.dispose();
    bytes-=nd.mem;nd.mesh=nd.mat=nd.ht=nd.nt=nd.q=null;nd.st=0;STB.ev++;
  }
  function evictLRU(){
    if(bytes<=QC.mem)return;
    var c=[];for(var k in N){var nd=N[k];if(nd.st===3&&!nd.pin&&FR-nd.last>30)c.push(nd);}
    c.sort(function(a,b){return a.last-b.last;});
    for(var i=0;i<c.length&&bytes>QC.mem*.85;i++)evict(c[i]);
  }
  // ---------- sdílená geometrie mřížky (n vzorků, krok s): atribut aGrid = (sloupec, řádek, sukně) ----------
  function geo(n,s){
    var k=n+'_'+s;if(GEO[k])return GEO[k];
    var m=(n-1)/s,nv=(m+1)*(m+1),ns=4*(m+1),a=new Float32Array((nv+ns)*3),o=0,i,j,t;
    for(j=0;j<=m;j++)for(i=0;i<=m;i++){a[o++]=i*s;a[o++]=j*s;a[o++]=0;}
    var side=function(t,sd){return sd===0?[t,0]:sd===1?[t,m]:sd===2?[0,t]:[m,t];};
    for(var sd=0;sd<4;sd++)for(t=0;t<=m;t++){var p=side(t,sd);a[o++]=p[0]*s;a[o++]=p[1]*s;a[o++]=1;}
    var idx=[];
    for(j=0;j<m;j++)for(i=0;i<m;i++){var A=j*(m+1)+i,B=A+1,C=A+m+1,D=C+1;idx.push(A,C,D,A,D,B);}   // úhlopříčka (i,j)-(i+1,j+1), shodně s workerem a morfováním
    for(sd=0;sd<4;sd++)for(t=0;t<m;t++){var p0=side(t,sd),p1=side(t+1,sd),e0=p0[1]*(m+1)+p0[0],e1=p1[1]*(m+1)+p1[0],s0=nv+sd*(m+1)+t,s1=s0+1;
      idx.push(e0,e1,s1,e0,s1,s0,e0,s1,e1,e0,s0,s1);}   // sukně z obou stran (z kterékoli strany trhliny je vidět)
    var g=new THREE.BufferGeometry();g.setAttribute('aGrid',new THREE.BufferAttribute(a,3));
    g.setIndex(new THREE.BufferAttribute(nv+ns>65535?new Uint32Array(idx):new Uint16Array(idx),1));
    g.boundingSphere=new THREE.Sphere(new THREE.Vector3(0,0,0),1);   // kreslí se bez frustum cullingu Three.js (vlastní výběr), koule jen pro řazení
    g.userData.tris=idx.length/3;GEO[k]=g;return g;
  }
  // ---------- shadery ----------
  var VS=['uniform highp usampler2D uHt;uniform vec4 uInfo;uniform vec2 uMorph;attribute vec3 aGrid;',
    'varying vec3 vW;varying vec2 vUv;varying vec2 vL;varying float vOk;varying float vDepth;',
    'float hAt(ivec2 p){uint v=texelFetch(uHt,p,0).r;return v==65535u?-9999.0:150.0+float(v)*0.05;}',
    'void main(){',
    ' ivec2 g=ivec2(aGrid.xy+0.5);float h=hAt(g);',
    ' vec4 wp=modelMatrix*vec4(aGrid.x*uInfo.x,0.0,aGrid.y*uInfo.x,1.0);',
    ' if(uMorph.y>0.5&&h>-9000.0){int s2=2*int(uInfo.w+0.5);ivec2 m=g-(g/s2)*s2;',   // morfování: lichý vrchol (vůči kroku 2s) se s rostoucí vzdáleností posouvá na hranu hrubší sítě
    '  if(m.x!=0||m.y!=0){ivec2 a=g-m;ivec2 b=a+ivec2(m.x!=0?s2:0,m.y!=0?s2:0);float ha=hAt(a),hb=hAt(b);',
    '   if(ha>-9000.0&&hb>-9000.0){float dv=distance(vec3(wp.x,h,wp.z),cameraPosition);h=mix(h,0.5*(ha+hb),clamp((dv/uMorph.x-0.7)/0.3,0.0,1.0));}}}',
    ' vOk=h>-9000.0?1.0:0.0;float y=h>-9000.0?h:150.0;if(aGrid.z>0.5)y-=uInfo.z;',
    ' wp.y=y;vW=wp.xyz;vUv=(aGrid.xy+0.5)/uInfo.y;vL=aGrid.xy/(uInfo.y-1.0);',
    ' vec4 mv=modelViewMatrix*vec4(aGrid.x*uInfo.x,y,aGrid.y*uInfo.x,1.0);',   // poloha relativně k dlaždici, modelView v dvojité přesnosti z CPU: bez chvění
    ' vDepth=-mv.z;gl_Position=projectionMatrix*mv;}'].join('\n');
  var FS=['uniform vec2 uOrg;',W2CUT_GLSL,'uniform sampler2D uNt;uniform float uMask;uniform vec3 uSunD;uniform vec3 uSunC;uniform vec3 uHemiS;uniform vec3 uHemiG;uniform vec3 uFogC;uniform vec2 uFog;uniform vec3 uRiv;uniform float uRivL[64];uniform vec3 uSkyC;uniform sampler2D uTz;uniform vec4 uTzB;uniform vec4 uTzK;',
    'uniform sampler2D detTex;uniform highp sampler2DArray tDiff;uniform vec3 tMean[8];uniform float uTexOn;uniform float uRivK;',
    W2LU_GLSL,W2SH_GLSL,
    'varying vec3 vW;varying vec2 vUv;varying vec2 vL;varying float vOk;varying float vDepth;',
    'const vec3 LW=vec3(0.2126,0.7152,0.0722);',
    '#ifdef W2_TEX',
    'float lumR(int L,vec2 uv,vec2 gx,vec2 gy){vec3 c=pow(textureGrad(tDiff,vec3(uv,float(L)),gx,gy).rgb,vec3(2.2));return clamp(1.0+(dot(c,LW)/dot(tMean[L],LW)-1.0)*1.15,0.3,1.9);}',
    'const mat2 TR0=mat2(0.8678,0.4969,-0.4969,0.8678);const mat2 TR1=mat2(0.6216,-0.7833,0.7833,0.6216);',   // natočení UV proti viditelné mřížce dlaždic (jako terrainDetail)
    // svítivost povrchu: základ (0), štěrk na svahu (1, váha ws) a skála (6, váha wr) – stejné váhy jako terrainDetail (30-teren)
    'float lay(vec2 uv,vec2 gx,vec2 gy,float ws,float wr){float w0=(1.0-ws)*(1.0-wr),w1=ws*(1.0-wr),r=0.0,sw=0.0;',
    ' if(w0>0.03){r+=lumR(0,uv,gx,gy)*w0;sw+=w0;}if(w1>0.03){r+=lumR(1,uv*0.7,gx*0.7,gy*0.7)*w1;sw+=w1;}if(wr>0.03){r+=lumR(6,uv*0.8,gx*0.8,gy*0.8)*wr;sw+=wr;}',
    ' return r/max(sw,0.05);}',
    '#ifdef W2_HI','uniform highp sampler2DArray tNor;vec3 nrT(int L,vec2 uv,vec2 gx,vec2 gy){return textureGrad(tNor,vec3(uv,float(L)),gx,gy).xyz*2.0-1.0;}','#endif',
    '#endif',
    'void main(){',
    ' if(vOk<0.999)discard;W2CUT(vW.xz)',
    ' int qd=(vL.x>=0.5?1:0)+(vL.y>=0.5?2:0);if(((int(uMask+0.5)>>qd)&1)!=0)discard;',   // kvadrant kreslí připravený potomek
    ' vec2 ne=texture2D(uNt,vUv).rg*(255.0/127.5)-1.0;vec3 n0=vec3(ne.x,sqrt(max(0.0,1.0-dot(ne,ne))),ne.y);',   // normála z výškového pole (plné rozlišení dat i při hrubé síti)
    ' vec3 n=normalize(vec3(n0.x*mix(1.0,2.4,smoothstep(1500.0,25000.0,vDepth)),n0.y,n0.z*mix(1.0,2.4,smoothstep(1500.0,25000.0,vDepth))));',   // z dálky zvýrazněný reliéf (jinak město shora splývá)
    ' float sl=1.0-n0.y,h=vW.y;float fnear=1.0-smoothstep(5000.0,22000.0,vDepth);float mpp=length(fwidth(vW.xz));',   // metry na pixel
    ' vec3 dl=texture2D(detTex,vW.xz/330.0+vec2(0.71)).rgb;vec3 dm=texture2D(detTex,vW.xz/47.0+vec2(0.37)).rgb;vec3 dk=texture2D(detTex,vW.xz/2600.0+vec2(0.13)).rgb;',
    ' vec3 sand=vec3(0.40,0.40,0.25);',   // V1: vyschlá tráva (slámová), ne písek
    ' vec3 col=mix(sand*vec3(0.95,0.94,0.88),sand*vec3(0.98,1.06,0.95),smoothstep(185.0,420.0,h));',   // níž tepleji a tmavěji, výš světleji
    ' col*=1.0+(dk.r-0.5)*0.42+((dl.b-0.5)*0.32+(dm.g-0.5)*0.2*(1.0-smoothstep(1.5,5.0,mpp)))*fnear;',
    ' float mud=smoothstep(0.56,0.78,dk.g+(dl.r-0.5)*0.35*fnear);col=mix(col,col*vec3(0.86,0.79,0.70),mud*0.5);',   // velké skvrny hlíny a polí
    ' float rk=smoothstep(0.06,0.28,sl);',
    // skála (strmé svahy, ~22–38°) a suť (~14–30°) podle sklonu s šumem a výškou: stejné prahy jako terrainDetail, odstín se míchá k průměru textury a svítivost zůstává
    ' float wr=smoothstep(0.075,0.21,sl+(dm.g-0.5)*0.05+(dl.r-0.5)*0.04+smoothstep(240.0,380.0,h)*0.012);float wsc=smoothstep(0.03,0.134,sl)*0.9*(1.0-wr);float wsr=min(wr+wsc,1.0);',
    '#ifdef W2_TEX',
    ' if(wsr>0.001){vec3 rcm=(tMean[6]*wr+tMean[7]*wsc)/(wr+wsc);col=mix(col,vec3(dot(col,LW))*mix(vec3(1.0),rcm/dot(rcm,LW),0.5),wsr*0.85*uTexOn);}',
    ' col=mix(col,col*vec3(0.6121,0.5156,0.4281),rk*0.5*(1.0-0.8*wsr));',
    '#else',
    ' col=mix(col,col*vec3(0.6121,0.5156,0.4281),rk*0.5);',
    '#endif',   // svahy: štěrk a skála
    '#ifdef W2_TEX',
    ' vec3 P=vW*0.25;vec3 dPx=dFdx(P),dPy=dFdy(P);',
    ' float fd=(1.0-smoothstep(0.35,1.1,mpp))*uTexOn;',   // textura jen tam, kde má perioda (4 m) dost pixelů: jinak zrní a dělá pravidelnou mřížku

    ' vec3 bmp=vec3(0.0);',
    ' if(fd>0.001){vec3 tw=pow(abs(n0),vec3(4.0));tw/=tw.x+tw.y+tw.z;float acc=0.0;',   // triplanárně: svahy bez natažení
    '  if(tw.y>0.02){float a1=lay(TR0*P.xz,TR0*dPx.xz,TR0*dPy.xz,rk,wr);',
    '#ifdef W2_HI',
    '   a1=mix(a1,lay(TR1*P.xz*0.17+vec2(0.37,0.11),TR1*dPx.xz*0.17,TR1*dPy.xz*0.17,rk,wr),clamp(0.35+(texture2D(detTex,vW.xz/97.0+vec2(0.13)).g-0.5)*1.2+smoothstep(0.12,0.4,mpp),0.0,1.0));',   // druhé měřítko (~23 m) šumem a vzdáleností
    '#endif',
    '   acc+=tw.y*a1;}',
    '  if(tw.x>0.02)acc+=tw.x*lay(P.zy,dPx.zy,dPy.zy,rk,wr);',
    '  if(tw.z>0.02)acc+=tw.z*lay(P.xy,dPx.xy,dPy.xy,rk,wr);',
    '  col*=mix(1.0,acc,fd);',
    '#ifdef W2_HI',
    // detailní normály zblízka: rovina = písek shora, skála triplanárně (jen kde je skála); odchylka se přičte k normále osvětlení
    '  if(wr<0.97&&tw.y>0.02){vec3 a=nrT(0,TR0*P.xz,TR0*dPx.xz,TR0*dPy.xz);vec2 t=vec2(a.x,-a.y)*TR0;bmp+=(1.0-wr)*tw.y*0.9*vec3(t.x,0.0,t.y);}',
    '  if(wr>0.03){vec3 b=vec3(0.0);',
    '   if(tw.y>0.02){vec3 a=nrT(6,TR0*P.xz,TR0*dPx.xz,TR0*dPy.xz);vec2 t=vec2(a.x,-a.y)*TR0;b+=tw.y*vec3(t.x,0.0,t.y);}',
    '   if(tw.x>0.02){vec3 a=nrT(6,P.zy,dPx.zy,dPy.zy);b+=tw.x*vec3(0.0,-a.y,a.x);}',
    '   if(tw.z>0.02){vec3 a=nrT(6,P.xy,dPx.xy,dPy.xy);b+=tw.z*vec3(a.x,-a.y,0.0);}',
    '   bmp+=wr*b;}',
    '  n=normalize(n+bmp*fd);',
    '#endif',
    ' }',
    '#endif',
    ' {vec4 ub;vec4 lt=w2Lu(vW.xz+uOrg,mpp,ub);\n#ifdef W2_TEX\nlt.a*=1.0-0.55*wr*uTexOn;\n#endif\nfloat lv=clamp(dot(col,LW)/dot(sand,LW),0.55,1.6);col=col*(1.0-lt.a)+lt.rgb*lv;col=col*(1.0-ub.a)+ub.rgb*lv;}',   // plochy z OSM (les, park, pole…) a v dálce střechy budov (rastr přehledu)
    ' float wv=0.0;if(uRiv.z*uRivK>0.5){float fi=clamp((vW.z+uOrg.y-uRiv.x)/uRiv.y,0.0,62.999);int ri=int(fi);float lv=max(uRivL[ri],uRivL[ri+1]);wv=(1.0-smoothstep(lv+0.3,lv+1.4,h))*(1.0-smoothstep(0.03,0.12,sl));float sb=(1.0-smoothstep(lv+1.4,lv+1.6+1.6*dk.g+1.0*dl.r,h))*(1.0-wv)*(1.0-smoothstep(0.05,0.22,sl));col=mix(col,vec3(0.42,0.385,0.30)*(0.85+0.3*dm.g),sb*0.78);}',   // pruh obnaženého náplavu (štěrk) nad hladinou, šířka šumem   // Vltava zatím jen podle výšky: hladina z profilu (W2 ji měří z L0), pod ní voda
    ' vec3 vd=normalize(cameraPosition-vW);float fr=0.04+0.96*pow(1.0-max(vd.y,0.0),5.0);',
    ' float nl=max(dot(n,uSunD),0.0);vec3 irr=uSunC*nl*w2Sh(vW,n0,nl)+mix(uHemiG,uHemiS,0.5*n.y+0.5);',
    ' vec3 c=col*irr*0.3183099;if(wv>0.0)c=mix(c,mix(vec3(0.048,0.076,0.062)*(uHemiS.g+uSunC.g*0.25),uSkyC,fr*0.8),wv*0.92);',
    ' if(uTzK.x>0.5){vec2 tu=(vW.xz+uOrg-uTzB.xy)/uTzB.zw;if(tu.x>=0.0&&tu.y>=0.0&&tu.x<=1.0&&tu.y<=1.0){vec4 tz=texture2D(uTz,tu);c=mix(c,tz.rgb*clamp(dot(c,LW)*5.0,0.35,1.25),uTzK.y*tz.a);}}',   // tažení (42-strateg): barva vlastníka sektoru přes terén, reliéf zůstává
 ' c=w2FogH(c,uFogC,h,vDepth);c=mix(c,uFogC,smoothstep(uFog.x,uFog.y,vDepth));',
    ' gl_FragColor=vec4(c,1.0);',
    '#include <tonemapping_fragment>',
    '#include <colorspace_fragment>',
    '}'].join('\n');
  function setupGPU(){
    if(!DET)DET=makeDetailTex();
    SHU={uSunD:{value:new THREE.Vector3()},uSunC:{value:new THREE.Vector3()},uHemiS:{value:new THREE.Vector3()},uHemiG:{value:new THREE.Vector3()},
      uFogC:{value:new THREE.Vector3()},uFog:{value:new THREE.Vector2(1e5,2e5)},uRiv:{value:new THREE.Vector3(-25600,640,0)},uRivL:{value:new Float32Array(64)},uSkyC:{value:new THREE.Vector3()},
      detTex:{value:DET},tDiff:TERU.tDiff,tNor:TERU.tNor,tMean:TERU.tMean,uTexOn:TERU.uTexOn,uRivK:{value:1},uTime:{value:0},
      uLuO:{value:null},uLuU:{value:null},uLuI:{value:null},uLuD:{value:null},uLuB:{value:new THREE.Vector4(0,0,1,1)},uLuK:{value:new THREE.Vector4(0,0,0,0)},
      uFogHK:{value:new THREE.Vector2(0,0)},uCloud:ATMOU.uCloud,uTz:{value:null},uTzB:{value:new THREE.Vector4(0,0,1,1)},uTzK:{value:new THREE.Vector4(0,.5,0,0)},
      uShT:{value:null},uShM:{value:new THREE.Matrix4()},uShP:{value:new THREE.Vector4(0,0,1,0)},
      uCut:{value:new THREE.Vector4(1e9,1e9,-1e9,-1e9)},uOrg:{value:new THREE.Vector2(0,0)}};
    luBlank();TZ0=new THREE.DataTexture(new Uint8Array(4),1,1,THREE.RGBAFormat,THREE.UnsignedByteType);TZ0.needsUpdate=true;SHU.uTz.value=TZ0;
    SCN=new THREE.Scene();SCN.background=scene.background;GRP=new THREE.Group();SCN.add(GRP);
    SKY2=new THREE.Mesh(skyDome.geometry,skyDome.material);SKY2.frustumCulled=false;SKY2.renderOrder=-10;SCN.add(SKY2);
    // okolí za obálkou dat: písečná rovina pod terénem (díry NODATA a okraj dat)
    PLANE=new THREE.Mesh(new THREE.PlaneGeometry(400000,400000),new THREE.MeshBasicMaterial({color:0x857a52,fog:false}));PLANE.rotation.x=-Math.PI/2;PLANE.position.y=140;PLANE.renderOrder=-5;SCN.add(PLANE);
  }
  // ---------- výběr uzlů (každý snímek) ----------
  var K=1,tris=0,calls=0,CNT=[[0,0],[0,0],[0,0],[0,0],[0,0]];
  // okolí bitvy (BAT): svět = scéna bitvy + org; uzly a dlaždice celé uvnitř výřezu se nekreslí, rozpočet menší
  var BAT={on:false,cfg:null,org:new THREE.Vector3(),cw:[0,0,0,0],T:new THREE.Matrix4(),q:{tris:9e5,calls:30}},_cp=new THREE.Vector3();
  function inCut(x0,z0,x1,z1){var c=BAT.cw;return BAT.on&&x0>=c[0]&&z0>=c[1]&&x1<=c[2]&&z1<=c[3];}
  function inView(nd){_bx.min.set(nd.x0,nd.minH-nd.skirt-5,nd.z0);_bx.max.set(nd.x0+nd.T,nd.maxH+5,nd.z0+nd.T);return _fr.intersectsBox(_bx);}
  function dist(nd,p){var dx=Math.max(nd.x0-p.x,0,p.x-nd.x0-nd.T),dy=Math.max(nd.minH-p.y,0,p.y-nd.maxH),dz=Math.max(nd.z0-p.z,0,p.z-nd.z0-nd.T);return Math.max(1,Math.sqrt(dx*dx+dy*dy+dz*dz));}
  function wantSplit(nd,d){return nd.edata*K/d>tau||nd.step*K/d>QC.nres*tau/QC.tau;}
  function sel(nd,p){
    if(!inView(nd)||inCut(nd.x0,nd.z0,nd.x0+nd.T,nd.z0+nd.T))return;
    var ready=nd.st===3,d=dist(nd,p);
    if(ready)nd.last=FR;else if(nd.st<2&&(nd.pin||(nd.parent&&nd.parent.st===3)))request(nd,1e6-d);
    var split=!!nd.kids&&(!ready||wantSplit(nd,d)),mask=0;
    if(split)for(var j=0;j<4;j++){var c=nd.kids[j];if(!c)continue;
      if(c.st===3){mask|=1<<j;sel(c,p);}
      else if(!ready&&c.li<=2)sel(c,p);   // virtuální úrovně a L0 ještě nesložené: kreslit, co už je
      else if(ready&&c.st!==4)request(c,nd.edata*K/dist(c,p)+(c.li===4?0:1));
    }
    if(ready&&mask!==15)draw(nd,mask,d);
  }
  function draw(nd,mask,d){
    var e=nd.err,k=e.length-1;while(k>0&&e[k]*K/d>tau)k--;
    var s=1<<k,me=nd.mesh,u=nd.mat.uniforms,g=geo(nd.n,s);
    me.geometry=g;u.uInfo.value.w=s;u.uMask.value=mask;
    if(k+1<e.length&&e[k+1]>0){u.uMorph.value.set(e[k+1]*K/tau,1);}else u.uMorph.value.set(1e9,0);
    me.visible=true;DRAWN.push(me);tris+=g.userData.tris*(mask?.75:1);calls++;CNT[nd.li][0]++;
  }
  function camPos(){return BAT.on?_cp.copy(camera.position).add(BAT.org):camera.position;}
  function select(){
    for(var i=0;i<DRAWN.length;i++)DRAWN[i].visible=false;DRAWN.length=0;
    tris=0;calls=0;for(i=0;i<5;i++)CNT[i][0]=CNT[i][1]=0;
    K=innerHeight/(2*Math.tan(camera.fov*Math.PI/360));
    camera.updateMatrixWorld();_pm.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);if(BAT.on)_pm.multiply(BAT.T);_fr.setFromProjectionMatrix(_pm);
    var p=camPos();
    for(i=0;i<ROOTS.length;i++)sel(ROOTS[i],p);
    // rozpočet: při překročení zhrubnout práh, při velké rezervě vrátit (v bitvě menší rozpočet okolí)
    var QB=BAT.on?BAT.q:QC;
    if(tris>QB.tris||calls>QB.calls)tau=Math.min(QC.tau*16,tau*1.2);
    else if(tris<QB.tris*.6&&calls<QB.calls*.7&&tau>QC.tau)tau=Math.max(QC.tau,tau/1.05);
  }
  // ---------- výška terénu ----------
  // heightAt: nejjemnější načtená úroveň (L3 → L1 → L0 → V1 → V2), bilineárně; NaN mimo data. heightAtLod: jen daná úroveň (0, 1, 3).
  function hIn(nd,x,z){
    if(!nd||nd.st!==3)return NaN;
    var gx=(x-nd.x0)/nd.step,gz=(z-nd.z0)/nd.step,c=nd.n-1;if(gx<0||gz<0||gx>c||gz>c)return NaN;
    var i=Math.min(c-1,Math.floor(gx)),j=Math.min(c-1,Math.floor(gz)),fx=gx-i,fz=gz-j,q=nd.q,n=nd.n,o=j*n+i;
    var a=q[o],b=q[o+1],cc=q[o+n],dd=q[o+n+1];if(a===ND||b===ND||cc===ND||dd===ND)return NaN;
    return 150+.05*((a*(1-fx)+b*fx)*(1-fz)+(cc*(1-fx)+dd*fx)*fz);
  }
  function at(li,x,z){var T=LV[li].T;return N[key(li,Math.floor(x/T),Math.floor(z/T))];}
  function heightAt(x,z){if(!api.ready)return NaN;for(var li=4;li>=0;li--){var h=hIn(at(li,x,z),x,z);if(h===h)return h;}return NaN;}
  function heightAtLod(x,z,lod){var li={0:2,1:3,3:4}[lod];return li===undefined||!api.ready?NaN:hIn(at(li,x,z),x,z);}
  // ensure(bbox [x0,z0,x1,z1], lod 0|1|3) → Promise: načte (a připne proti LRU) dlaždice dané úrovně ve výřezu; pro budoucí bitvu na nových datech
  function ensure(bb,lod){
    return init().then(function(){
      var li={0:2,1:3,3:4}[lod===undefined?3:lod],L=LV[li],list=[];
      if(li===undefined)throw new Error('neznámá úroveň '+lod);
      for(var tz=Math.floor(bb[1]/L.T);tz<=Math.floor((bb[3]-1e-6)/L.T);tz++)for(var tx=Math.floor(bb[0]/L.T);tx<=Math.floor((bb[2]-1e-6)/L.T);tx++){var nd=N[key(li,tx,tz)];if(nd){nd.pin=true;list.push(nd);if(nd.st===0||nd.st===1)request(nd,2e6);}}
      return new Promise(function(ok){
        (function chk(){var done=list.every(function(nd){return nd.st===3||nd.st===4;});
          if(done){ok({tiles:list.length,failed:list.filter(function(nd){return nd.st===4;}).length});return;}
          for(var i=0;i<list.length;i++)if(list[i].st<2){list[i].rq=FR;request(list[i],2e6);}
          if(!api.on){FR++;dispatch();activate();}   // mimo režim mapy běží fronta odsud
          setTimeout(chk,50);})();
      });
    });
  }
  function unpin(){for(var k in N){var nd=N[k];if(nd.li>2)nd.pin=false;}}
  // ---------- rastr ploch (přehled a detail) ----------
  var LU={b:null,ov:null,ub:null,ind:null,arr:null,NL:0,free:[],own:[],pend:[],indDirty:false};
  function luBlank(){
    function t1(fmt,n){var t=new THREE.DataTexture(new Uint8Array(n),1,1,fmt,THREE.UnsignedByteType);t.needsUpdate=true;return t;}
    SHU.uLuO.value=SHU.uLuU.value=t1(THREE.RGBAFormat,4);SHU.uLuI.value=t1(THREE.RGFormat,2);SHU.uShT.value=t1(THREE.RGBAFormat,4);
    var a=new THREE.DataArrayTexture(new Uint8Array(4),1,1,1);a.needsUpdate=true;SHU.uLuD.value=a;
  }
  function luInit(){
    if(LU.b)return;
    var x0=1e9,z0=1e9,x1=-1e9,z1=-1e9;for(var k in N){var nd=N[k];if(nd.li!==3)continue;x0=Math.min(x0,nd.tx);z0=Math.min(z0,nd.tz);x1=Math.max(x1,nd.tx);z1=Math.max(z1,nd.tz);}
    var nx=x1-x0+1,nz=z1-z0+1,W=nx*64,Hh=nz*64;LU.b={tx0:x0,tz0:z0,nx:nx,nz:nz};
    function big(){var t=new THREE.DataTexture(new Uint8Array(W*Hh*4),W,Hh,THREE.RGBAFormat,THREE.UnsignedByteType);t.minFilter=THREE.LinearMipmapLinearFilter;t.magFilter=THREE.LinearFilter;t.generateMipmaps=true;t.mipmapsAutoUpdate=false;t.wrapS=t.wrapT=THREE.ClampToEdgeWrapping;t.anisotropy=Q==='low'?1:4;t.needsUpdate=true;return t;}
    LU.ov=big();LU.ub=big();
    LU.ind=new THREE.DataTexture(new Uint8Array(nx*nz*2),nx,nz,THREE.RGFormat,THREE.UnsignedByteType);LU.ind.minFilter=LU.ind.magFilter=THREE.NearestFilter;LU.ind.generateMipmaps=false;LU.ind.unpackAlignment=1;LU.ind.needsUpdate=true;
    LU.NL=LQ.detail;LU.arr=new THREE.DataArrayTexture(new Uint8Array(512*512*4*LU.NL),512,512,LU.NL);LU.arr.minFilter=LU.arr.magFilter=THREE.LinearFilter;LU.arr.generateMipmaps=false;LU.arr.wrapS=LU.arr.wrapT=THREE.ClampToEdgeWrapping;LU.arr.needsUpdate=true;
    for(var i=LU.NL-1;i>=0;i--)LU.free.push(i);
    [LU.ov,LU.ub,LU.ind,LU.arr].forEach(function(t){try{renderer.initTexture(t);}catch(_){}});
    LU.ov.image.data=null;LU.ub.image.data=null;LU.arr.image.data=null;   // obsah žije na GPU, dál jen dílčí kopie (copyTextureToTexture)
    SHU.uLuO.value=LU.ov;SHU.uLuU.value=LU.ub;SHU.uLuI.value=LU.ind;SHU.uLuD.value=LU.arr;
    SHU.uLuB.value.set(x0*1280,z0*1280,nx*1280,nz*1280);SHU.uLuK.value.set(1,0,nx,nz);
  }
  function luIdx(tx,tz){if(!LU.b)return -1;var i=tx-LU.b.tx0,j=tz-LU.b.tz0;return i<0||j<0||i>=LU.b.nx||j>=LU.b.nz?-1:j*LU.b.nx+i;}
  // přehled (64×64 RGBA na dlaždici): kind 'ov' plochy a silnice, 'ub' střechy budov
  function luPut(kind,tx,tz,data){if(luIdx(tx,tz)<0||!data)return;LU.pend.push([kind==='ub'?LU.ub:LU.ov,tx-LU.b.tx0,tz-LU.b.tz0,data]);}
  var _pv=new THREE.Vector2(),_pv3=new THREE.Vector3();
  function luFlush(){
    if(LU.indDirty){LU.ind.needsUpdate=true;LU.indDirty=false;}
    if(!LU.pend.length)return;
    var last={};for(var i=0;i<LU.pend.length;i++)last[LU.pend[i][0].uuid]=i;
    for(i=0;i<LU.pend.length;i++){var q=LU.pend[i],src=new THREE.DataTexture(q[3],64,64,THREE.RGBAFormat,THREE.UnsignedByteType);
      q[0].mipmapsAutoUpdate=last[q[0].uuid]===i;   // mipmapy jen po poslední kopii do dané textury v tomto snímku
      renderer.copyTextureToTexture(src,q[0],null,_pv.set(q[1]*64,q[2]*64));q[0].mipmapsAutoUpdate=false;}
    LU.pend.length=0;
  }
  // detail (512×512 RGBA) do volné vrstvy pole; plno = vystěhovat vrstvu s nejstarším „viděno“ (owner.seen), jen když je starší než nový
  function luDet(t,data){
    if(luIdx(t.tx,t.tz)<0||!LU.arr)return false;
    if(t.det>=0)return true;
    var L=LU.free.pop();
    if(L===undefined){var bi=-1,bs=1e18;for(var i=0;i<LU.NL;i++){var o=LU.own[i];if(o&&o.seen<bs){bs=o.seen;bi=i;}}if(bi<0||bs>=FR-2)return false;luDetFree(LU.own[bi]);L=LU.free.pop();}
    var src=new THREE.DataTexture(data,512,512,THREE.RGBAFormat,THREE.UnsignedByteType);
    renderer.copyTextureToTexture(src,LU.arr,null,_pv3.set(0,0,L));
    LU.own[L]=t;t.det=L;LU.ind.image.data[luIdx(t.tx,t.tz)*2]=L+1;LU.indDirty=true;return true;
  }
  function luDetFree(t){if(!t||t.det===undefined||t.det<0)return;var L=t.det;LU.own[L]=null;LU.free.push(L);t.det=-1;var k=luIdx(t.tx,t.tz);if(k>=0){LU.ind.image.data[k*2]=0;LU.indDirty=true;}}
  function luBld(tx,tz,on){var k=luIdx(tx,tz);if(k<0)return;var v=on?255:0;if(LU.ind.image.data[k*2+1]!==v){LU.ind.image.data[k*2+1]=v;LU.indDirty=true;}}
  // ---------- vektorové vrstvy po dlaždicích L1 (33-svet-budovy, 34-svet-vrstvy) ----------
  // Sdílený mechanismus: vrstva = {id, tiles:{'tx_tz':meta}, share (podíl rozpočtu paměti), ymax (m nad terénem pro obálku), pre (m, předčítání mimo pohled),
  //   lev(d) → −1 nic | 0 jen rastr přehledu | 1 střední LOD | 2 blízká LOD, msg(t,lev) → zpráva pro vector-worker (bez id),
  //   result(t,res) → postaví objekty a vrátí paměť dlaždice v B, show(t,lev) (lev −1 = skrýt), drop(t) uvolní objekty, attr = atribuce}.
  // Dlaždice: st 0 nic, 1 ve frontě, 2 ve workeru, 3 hotová (bl = postavená LOD, rd = rastr přehledu už je v textuře), 4 chyba; seen = snímek, kdy byla v pohledu.
  // Požadavek podle vzdálenosti (3D k obálce dlaždice) a viditelnosti, priorita blízké a detailnější první; výsledky se zpracují po kouscích (rozpočet ms
  // na snímek společný s terénem), paměť nad rozpočet uvolní nejdéle neviděné dlaždice (LRU). Rastr přehledu zůstává (je malý).
  var LQ={low:{vwk:1,vpar:2,mem:160<<20,detail:12,sh:0},mid:{vwk:2,vpar:3,mem:420<<20,detail:24,sh:1024},high:{vwk:2,vpar:4,mem:900<<20,detail:48,sh:2048}}[Q]||{vwk:2,vpar:3,mem:420<<20,detail:24,sh:1024};
  var LAYS=[],VW=[],vwI=0,VJ={},VQ=[],VRES=[],vin=0,vid=0,VST={jobs:0,wms:0,wmax:0,ams:0,amax:0,fail:0};
  var VCFG=null;   // nastavení workerů vrstev (op 'cfg', bez odpovědi): např. kódy RÚIAN budov nahrazených dominantami (35-svet-dominanty); nový worker ho dostane jako první zprávu
  function vworker(){if(!VW.length)for(var i=0;i<LQ.vwk;i++){var w=new Worker('js/workers/vector-worker.js',{type:'module'});w.onmessage=vMsg;w.onerror=function(e){console.warn('W2 vrstvy: worker',e.message);};if(VCFG)w.postMessage(VCFG);VW.push(w);}return VW[(vwI++)%VW.length];}
  function vMsg(e){var m=e.data,j=VJ[m.id];delete VJ[m.id];vin--;if(j)VRES.push([j,m]);}
  function addLayer(L){
    L.T={};L.mem=0;L.calls=0;L.tris=0;L.on=L.on!==false;
    for(var k in L.tiles){var p=k.split('_');L.T[k]={k:k,tx:+p[0],tz:+p[1],x0:+p[0]*1280,z0:+p[1]*1280,meta:L.tiles[k],st:0,bl:-1,rd:false,want:-1,ql:-1,rq:0,pri:0,seen:-1e9,mem:0,o:null,sl:-1,vis:false,d:1e9,det:-1};}
    LAYS.push(L);luInit();attrib();return L;
  }
  var _lb=new THREE.Box3();
  function tileBox(L,t){
    var nd=N[key(3,t.tx,t.tz)]||N[key(2,Math.floor(t.tx/2),Math.floor(t.tz/2))],y0=nd&&nd.maxH>=nd.minH?nd.minH:150,y1=nd&&nd.maxH>=nd.minH?nd.maxH:400;
    var m=L.margin||0;_lb.min.set(t.x0-m,y0-10,t.z0-m);_lb.max.set(t.x0+1280+m,y1+(L.ymax||10),t.z0+1280+m);return _lb;
  }
  function layersFrame(){
    var p=camPos();SHL.length=0;
    for(var li=0;li<LAYS.length;li++){var L=LAYS[li];L.calls=0;L.tris=0;
      for(var k in L.T){var t=L.T[k];
        if(!L.on){if(t.sl>=0){L.show(t,-1);t.sl=-1;}continue;}
        var b=tileBox(L,t),dx=Math.max(b.min.x-p.x,0,p.x-b.max.x),dy=Math.max(b.min.y-p.y,0,p.y-b.max.y),dz=Math.max(b.min.z-p.z,0,p.z-b.max.z),d=Math.sqrt(dx*dx+dy*dy+dz*dz);
        var cut=inCut(t.x0,t.z0,t.x0+1280,t.z0+1280),inv=!cut&&_fr.intersectsBox(b),lw=cut?-1:BAT.on&&L.levB?L.levB(d):L.lev(d),want=inv||d<(L.pre||0)?lw:-1;
        t.d=d;t.want=want;t.vis=inv;
        if(want>=0&&t.st!==4&&!(want===0&&t.rd)&&t.bl<want){
          if(t.st===1){t.rq=FR;if(want>t.ql&&(!L.ready||L.ready(t,want)))t.ql=want;t.pri=(want>=1?1e6:0)-d*(L.w||1);}
          else if(t.st!==2&&(!L.ready||L.ready(t,want))){t.st=1;t.ql=want;t.rq=FR;t.pri=(want>=1?1e6:0)-d*(L.w||1);VQ.push(t);t.L=L;}
        }
        var sl=inv&&t.o?Math.min(want<0?t.bl:want,t.bl):-1;
        if(want<0&&inv&&t.o&&L.keepFar===false)sl=-1;
        L.show(t,sl);t.sl=sl;
        if(inv&&t.o)t.seen=FR;
      }
    }
  }
  function vDispatch(){
    if(!VQ.length)return;
    if(VQ.length>1)VQ.sort(function(a,b){return b.pri-a.pri;});
    for(var i=0;i<VQ.length&&vin<LQ.vpar;){
      var t=VQ[i];
      if(FR-t.rq>60){VQ.splice(i,1);t.st=t.bl>=0||t.rd?3:0;continue;}   // už ji nikdo nechce
      VQ.splice(i,1);t.st=2;vin++;var id=++vid;VJ[id]={t:t,L:t.L,lev:t.ql};
      var m=t.L.msg(t,t.ql);m.id=id;vworker().postMessage(m);
    }
  }
  function vActivate(t0,budget){
    while(VRES.length&&performance.now()-t0<budget){
      var r=VRES.shift(),j=r[0],m=r[1],t=j.t,L=j.L,a0=performance.now();
      if(!m.ok){t.st=4;VST.fail++;console.warn('W2 vrstva',L.id,t.k,'se nepostavila:',m.why);continue;}
      var mem=L.result(t,m,j.lev)||0;L.mem+=mem-t.mem;t.mem=mem;t.rd=true;if(t.o)t.bl=Math.max(t.bl,j.lev);t.st=3;
      var am=performance.now()-a0;VST.jobs++;VST.wms+=m.ms||0;VST.wmax=Math.max(VST.wmax,m.ms||0);VST.ams+=am;VST.amax=Math.max(VST.amax,am);
    }
    luFlush();
  }
  function vEvict(){
    for(var li=0;li<LAYS.length;li++){var L=LAYS[li],B=LQ.mem*(L.share||.3);if(L.mem<=B)continue;
      var c=[];for(var k in L.T){var t=L.T[k];if(t.o&&t.st===3&&!t.vis&&FR-t.seen>30)c.push(t);}
      c.sort(function(a,b){return a.seen-b.seen||b.d-a.d;});
      for(var i=0;i<c.length&&L.mem>B*.85;i++){var t2=c[i];L.drop(t2);luDetFree(t2);L.mem-=t2.mem;t2.mem=0;t2.o=null;t2.bl=-1;t2.st=0;t2.sl=-1;}
    }
  }
  var ATTR0='Výškopis: DMR 5G © ČÚZK, CC BY 4.0 (převzorkováno)';
  var XATTR={};   // atribuce mimo vrstvy (dominanty): klíč → text, jen když je obsah vidět
  function attrib(){var a=[ATTR0];LAYS.forEach(function(L){if(L.on&&L.attr&&a.indexOf(L.attr)<0)a.push(L.attr);});for(var k in XATTR)if(XATTR[k]&&a.indexOf(XATTR[k])<0)a.push(XATTR[k]);var el=$('w2src');if(el)el.textContent=a.join(' · ');}
  // ---------- stíny budov a stromů (vlastní stínová mapa, jen mid/high a blízké pohledy) ----------
  var SHL=[],SHD={rt:null,cam:null,S:0,n:0};
  var _sT=new THREE.Vector3(),_sX=new THREE.Vector3(),_sY=new THREE.Vector3();
  function shadowPass(){
    var U=SHU.uShP.value,lim=Q==='high'?2600:1500;
    if(!LQ.sh||cam.dist>lim||!SHL.length){U.x=0;return;}
    if(!SHD.rt){var n=LQ.sh;if(renderer.capabilities.maxTextureSize<n)n=1024;var dt=new THREE.DepthTexture(n,n);dt.type=THREE.UnsignedIntType;dt.minFilter=dt.magFilter=THREE.NearestFilter;
      SHD.rt=new THREE.WebGLRenderTarget(n,n,{depthTexture:dt,depthBuffer:true,format:THREE.RedFormat,type:THREE.UnsignedByteType,minFilter:THREE.NearestFilter,magFilter:THREE.NearestFilter,generateMipmaps:false});
      SHD.cam=new THREE.OrthographicCamera(-1,1,1,-1,10,9000);SHD.cam.layers.set(2);SHD.n=n;}
    var S=Math.min(2400,180*Math.pow(1.25,Math.ceil(Math.log(Math.max(1,(cam.dist*1.25+200)/180))/Math.log(1.25)-1e-6)));
    var sc=SHD.cam;if(S!==SHD.S){SHD.S=S;sc.left=-S;sc.right=S;sc.top=S;sc.bottom=-S;sc.updateProjectionMatrix();}
    var gy=hCam(cam.x,cam.z),fx=-Math.sin(cam.yaw),fz=-Math.cos(cam.yaw),fwd=S*.35*Math.cos(cam.pitch);
    _sT.set(cam.x+fx*fwd,gy,cam.z+fz*fwd);
    _sX.set(SUNDIR.z,0,-SUNDIR.x);var lx=_sX.length();
    if(lx>1e-4){_sX.multiplyScalar(1/lx);_sY.crossVectors(SUNDIR,_sX);var tl=2*S/SHD.n,ddx=_sT.dot(_sX),ddy=_sT.dot(_sY);_sT.addScaledVector(_sX,Math.round(ddx/tl)*tl-ddx).addScaledVector(_sY,Math.round(ddy/tl)*tl-ddy);}
    sc.position.set(_sT.x+SUNDIR.x*4000,_sT.y+SUNDIR.y*4000,_sT.z+SUNDIR.z*4000);sc.up.set(0,1,0);if(Math.abs(SUNDIR.y)>.99)sc.up.set(0,0,-1);sc.lookAt(_sT);sc.updateMatrixWorld();
    var sw=[];for(var i=0;i<SHL.length;i++){var m=SHL[i];if(!m.visible||!m.userData.shMat)continue;sw.push([m,m.material]);m.material=m.userData.shMat;m.layers.enable(2);}
    var bg=SCN.background;SCN.background=null;
    renderer.setRenderTarget(SHD.rt);renderer.clear();renderer.render(SCN,sc);renderer.setRenderTarget(null);
    SCN.background=bg;for(i=0;i<sw.length;i++){sw[i][0].material=sw[i][1];sw[i][0].layers.disable(2);}
    SHU.uShT.value=SHD.rt.depthTexture;SHU.uShM.value.multiplyMatrices(sc.projectionMatrix,sc.matrixWorldInverse);
    U.set(1,2*S/SHD.n,1/SHD.n,.8/(9000-10));
  }
  // ---------- režim Mapa Prahy ----------
  var CAM0={x:-500,z:-150,dist:3200,yaw:0,pitch:.8};   // nad Modřany a Točnou
  function enter(){
    if(api.on||MP.on)return;
    batDetach();api.on=true;document.body.classList.add('w2on');document.body.classList.add('inmenu');$('modal').className='hide';
    save={x:cam.x,z:cam.z,dist:cam.dist,yaw:cam.yaw,pitch:cam.pitch,pt:cam.pt,pa:cam.pa,top:cam.top,sv:cam.sv,DMAX:DMAX};
    DMAX=40000;camSet(CAM0.x,CAM0.z,CAM0.dist,CAM0.yaw,CAM0.pitch);
    try{history.replaceState(null,'',location.pathname+location.search+'#mapa');}catch(_){}
    init().then(function(){if(api.on){api.hooks.enter.forEach(function(f){try{f();}catch(e){console.error('W2 vrstvy:',e);}});requestAnimationFrame(loop);}}).catch(function(){msg('Terén Prahy se nepodařilo načíst (chybí data/terrain, vyrob je pipeline).',6000);});
  }
  function exit(){
    if(!api.on)return;api.on=false;
    document.body.classList.remove('w2on');
    if(save){DMAX=save.DMAX;cam.x=save.x;cam.z=save.z;cam.dist=save.dist;cam.yaw=save.yaw;cam.pitch=save.pitch;cam.pt=save.pt;cam.pa=save.pa;cam.top=save.top;cam.sv=save.sv;}
    camera.near=1;camera.far=14000;camera.updateProjectionMatrix();
    api.hooks.exit.forEach(function(f){f();});
    if(BAT.cfg&&SCN)batAttach();   // zpět do menu bitvy: okolí výřezu znovu
    octx.clearRect(0,0,innerWidth,innerHeight);
    try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}
    showMenu('home');
  }
  var lastT=0;
  function loop(now){
    if(!api.on)return;requestAnimationFrame(loop);
    var dt=Math.min(.1,Math.max(0,(now-(lastT||now))/1000));lastT=now;
    frame2(dt,now);
  }
  function hCam(x,z){var h=heightAt(x,z);return h===h?h:250;}
  function clampCam(){var b=api.bounds;if(!b)return;cam.x=cl(cam.x,b[0],b[2]);cam.z=cl(cam.z,b[1],b[3]);}
  var _c=new THREE.Color();
  function frame2(dt,now2){
    var f0=performance.now();FR++;
    updateCam(dt);
    // mlha a hloubka scény podle výšky a náklonu kamery (shora slabší); far až za konec mlhy
    var p=cam.pitch,fk=1+1.4*cl((p-.6)/.9,0,1),fn=(cam.dist*2.2+1500)*fk,ff=(cam.dist*5+9000)*fk;
    var nr=Math.max(1,Math.round(cam.dist*.01)),fr=Math.min(400000,Math.max(20000,ff*1.15));
    if(camera.near!==nr||camera.far!==fr){camera.near=nr;camera.far=fr;camera.updateProjectionMatrix();}
    atmoFrame(dt,1-NIGHTU.value,0);   // oblaka a mlha údolí (B4); Mapa Prahy nemá vlastní den a noc
    var U=SHU;U.uFog.value.set(fn,ff);U.uFogHK.value.copy(atmoHK());_c.copy(scene.fog.color);U.uFogC.value.set(_c.r,_c.g,_c.b);
    U.uSunD.value.copy(SUNDIR);U.uSunC.value.set(sun.color.r,sun.color.g,sun.color.b).multiplyScalar(sun.intensity);
    U.uHemiS.value.set(hemi.color.r,hemi.color.g,hemi.color.b).multiplyScalar(hemi.intensity);U.uHemiG.value.set(hemi.groundColor.r,hemi.groundColor.g,hemi.groundColor.b).multiplyScalar(hemi.intensity);
    U.uSkyC.value.set(SKYH.r+(SKYZ.r-SKYH.r)*.4,SKYH.g+(SKYZ.g-SKYH.g)*.4,SKYH.b+(SKYZ.b-SKYH.b)*.4);
    PLANE.material.color.copy(scene.fog.color).lerp(_c.setRGB(.30,.26,.13),.55);
    U.uTime.value=now2/1000;
    select();layersFrame();dispatch();vDispatch();var a0=performance.now();activate();vActivate(a0,4);if(FR%30===0){evictLRU();vEvict();}
    api.hooks.frame.forEach(function(f){f(dt);});
    SKY2.position.copy(camera.position);
    var info=renderer.info;info.autoReset=false;info.reset();
    shadowPass();
    if(postOn&&composer){var rp=composer.passes[0],s0=rp.scene;rp.scene=SCN;try{composer.render();}finally{rp.scene=s0;}}
    else renderer.render(SCN,camera);
    var st=api.stats;st.glCalls=info.render.calls;st.glTris=info.render.triangles;info.autoReset=true;
    st.calls=calls;st.tris=Math.round(tris);st.tau=Math.round(tau*100)/100;st.ms=performance.now()-f0;
    labels();
    dbgT+=dt;if(dbgT>.25){dbgT=0;debugPanel();}
  }
  function labels(){
    var W=innerWidth,Hh=innerHeight;octx.clearRect(0,0,W,Hh);octx.textAlign='center';octx.lineJoin='round';octx.font='600 14px system-ui,sans-serif';
    for(var i=0;i<LBL.length&&!api.noLbl;i++){var L=LBL[i],h=heightAt(L[1],L[2]);if(h!==h)continue;
      var s=toScreen(L[1],h+20,L[2]);if(s.z>1||s.x<-50||s.x>W+50||s.y<-20||s.y>Hh+20)continue;
      octx.fillStyle='rgba(255,236,200,.95)';octx.strokeStyle='rgba(30,18,8,.85)';octx.lineWidth=3.5;
      octx.beginPath();octx.arc(s.x,s.y+8,3,0,6.3);octx.fill();octx.strokeText(L[0],s.x,s.y);octx.fillText(L[0],s.x,s.y);}
    for(i=0;i<api.hooks.label.length;i++)api.hooks.label[i](W,Hh);
  }
  function counts(){
    for(var i=0;i<5;i++)CNT[i][1]=0;var q=0;
    for(var k in N){var nd=N[k];if(nd.st===3)CNT[nd.li][1]++;}
    for(i=0;i<PQ.length;i++)if(PQ[i].st===1)q++;
    return q;
  }
  function debugPanel(){
    var q=counts(),st=api.stats;
    st.lod={};LV.forEach(function(L,i){st.lod[L.id]={vis:CNT[i][0],loaded:CNT[i][1]};});
    st.cacheMB=Math.round(bytes/1048576*10)/10;st.queue=q;st.inflight=inflight;st.built=STB.built;st.fail=STB.fail;st.evicted=STB.ev;
    st.workerMsAvg=STB.built?Math.round(STB.wms/STB.built*10)/10:0;st.workerMsMax=Math.round(STB.wmax*10)/10;st.uploadMsAvg=STB.built?Math.round(STB.ums/STB.built*100)/100:0;st.uploadMsMax=Math.round(STB.umax*100)/100;
    if(!document.body.classList.contains('w2dbg'))return;
    var t='LOD   vidět  v paměti\n';LV.forEach(function(L,i){t+=(L.id+'    ').slice(0,6)+('     '+CNT[i][0]).slice(-5)+('         '+CNT[i][1]).slice(-9)+'\n';});
    t+='cache   '+st.cacheMB+' MB / '+(QC.mem>>20)+' MB\nfronta  '+q+'  ve workeru '+inflight+'\n';
    t+='terén   '+calls+' draw callů, '+(tris/1e6).toFixed(2)+' M trojúhelníků\ncelkem  '+st.glCalls+' draw callů, '+(st.glTris/1e6).toFixed(2)+' M trojúh.\n';
    LAYS.forEach(function(L){var b=0,n=0,v=0;for(var k in L.T){n++;if(L.T[k].o)b++;if(L.T[k].sl>=0)v++;}t+=(L.id+'       ').slice(0,8)+b+'/'+n+' dlaždic, kreslí '+v+', '+L.calls+' dc, '+(L.tris/1e6).toFixed(2)+' M, '+(L.mem/1048576).toFixed(0)+' MB\n';});
    t+='vrstvy  fronta '+VQ.length+', ve workeru '+vin+', worker ø '+(VST.jobs?Math.round(VST.wms/VST.jobs):0)+' ms, stavba ø '+(VST.jobs?(VST.ams/VST.jobs).toFixed(2):0)+' / max '+VST.amax.toFixed(1)+' ms\n';
    t+='práh    '+st.tau+' px (kvalita '+Q+')\ndlaždice worker ø '+st.workerMsAvg+' / max '+st.workerMsMax+' ms, nahrání ø '+st.uploadMsAvg+' / max '+st.uploadMsMax+' ms\n';
    t+='kamera  x '+Math.round(cam.x)+' z '+Math.round(cam.z)+' výška '+Math.round(cam.dist)+' m, náklon '+Math.round(cam.pitch*57.3)+'°\nsnímek  '+st.ms.toFixed(1)+' ms (CPU)';
    $('w2dbg').textContent=t;
  }
  // ---------- ovládání v režimu mapy (myš a dotyk; klávesy WASD/QE/PgUp/PgDn obsluhuje updateCam) ----------
  var pan={p:{},d0:0,dist0:0};
  function ptrs(){var a=[];for(var k in pan.p)a.push(pan.p[k]);return a;}
  cv.addEventListener('pointerdown',function(e){
    if(!api.on)return;pan.p[e.pointerId]={x:e.clientX,y:e.clientY,b:e.button,alt:e.altKey};try{cv.setPointerCapture(e.pointerId);}catch(_){}
    var a=ptrs();if(a.length===2){pan.d0=Math.hypot(a[0].x-a[1].x,a[0].y-a[1].y);pan.dist0=cam.dist;}
  });
  cv.addEventListener('pointermove',function(e){
    if(!api.on)return;var q=pan.p[e.pointerId];if(!q)return;
    var dx=e.clientX-q.x,dy=e.clientY-q.y;q.x=e.clientX;q.y=e.clientY;var a=ptrs();
    if(a.length>=2){var d=Math.hypot(a[0].x-a[1].x,a[0].y-a[1].y);if(pan.d0>10)cam.dist=cl(pan.dist0*pan.d0/Math.max(10,d),DMIN,DMAX);return;}
    if(q.b===1||q.b===2||q.alt){cam.yaw-=dx*.006;if(Math.abs(dy)>0){camTilt(-dy*.005);}return;}
    var mpp=cam.dist*2*Math.tan(camera.fov*Math.PI/360)/innerHeight,sy=1/Math.max(.35,Math.sin(cam.pitch));   // metry na pixel v cíli kamery
    var fx=-Math.sin(cam.yaw),fz=-Math.cos(cam.yaw),rx=Math.cos(cam.yaw),rz=-Math.sin(cam.yaw);
    cam.x+=(-dx*rx+dy*fx*sy)*mpp;cam.z+=(-dx*rz+dy*fz*sy)*mpp;
  });
  function pup(e){if(pan.p[e.pointerId])delete pan.p[e.pointerId];}
  cv.addEventListener('pointerup',pup);cv.addEventListener('pointercancel',pup);
  window.addEventListener('keydown',function(e){
    if(!api.on||e.ctrlKey||e.metaKey)return;var c=e.code;
    if(c==='Backquote'){document.body.classList.toggle('w2dbg');dbgT=1;return;}
    if(c==='Escape'){if(typeof W2B!=='undefined'&&(W2B.selected()||(typeof W2LM!=='undefined'&&W2LM.selected()))){W2B.select(null);if(typeof W2LM!=='undefined')W2LM.select(null);return;}exit();return;}
    if(c==='Home'){camTop();return;}
    if(c==='End'){camAuto();return;}
    if(c==='KeyN'&&e.shiftKey){camNorth();return;}
  });
  $('mapnav').addEventListener('click',function(){enter();});
  $('w2back').addEventListener('click',function(){exit();});
  $('w2dbgb').addEventListener('click',function(){document.body.classList.toggle('w2dbg');dbgT=1;});
  // ladění a testy: vypnout oblohu a rovinu, pozadí jednou barvou (kontrola trhlin)
  function debugBg(hex){if(!SCN)return;var on=hex===undefined||hex===null;SKY2.visible=on;PLANE.visible=on;SCN.background=on?scene.background:new THREE.Color(hex);}
  // ---------- okolí bitvy (36-mapa2): terén a vrstvy W2 za hranou bitevního výřezu, čistě vizuálně ----------
  // Scéna W2 (SCN) se vloží do scény bitvy posunutá o −(cx, cz): vW ve shaderech je lokální k bitvě, světové dotazy (rastr ploch, profil řeky)
  // dostanou uOrg. Uvnitř výřezu (uCut) kreslí jen bitva. Stíny W2 se v bitvě nepočítají, obloha a rovina W2 jsou skryté (má je bitva).
  // Režim Mapa Prahy (enter) okolí dočasně odpojí a po návratu (exit) zase připojí.
  function batAttach(){
    var c=BAT.cfg;if(!c||!SCN)return;
    BAT.on=true;BAT.org.set(c.cx,0,c.cz);BAT.T.makeTranslation(-c.cx,0,-c.cz);BAT.cw=[c.cx-c.hw,c.cz-c.hw,c.cx+c.hw,c.cz+c.hw];
    SHU.uOrg.value.set(c.cx,c.cz);SHU.uCut.value.set(-c.hw,-c.hw,c.hw,c.hw);SHU.uShP.value.x=0;
    SKY2.visible=false;PLANE.visible=false;SCN.position.set(-c.cx,0,-c.cz);SCN.updateMatrixWorld(true);if(SCN.parent!==scene)scene.add(SCN);
  }
  function batDetach(){
    if(!BAT.on)return;BAT.on=false;
    if(SCN.parent)SCN.parent.remove(SCN);SCN.position.set(0,0,0);SCN.updateMatrixWorld(true);SKY2.visible=true;PLANE.visible=true;
    SHU.uOrg.value.set(0,0);SHU.uCut.value.set(1e9,1e9,-1e9,-1e9);
  }
  api.battle=function(cx,cz,hw){
    BAT.cfg={cx:cx,cz:cz,hw:hw};
    return init().then(function(){api.hooks.battle.forEach(function(f){try{f();}catch(e){console.error('W2 okolí:',e);}});if(!api.on)batAttach();return true;});
  };
  api.battleOff=function(){BAT.cfg=null;batDetach();};
  var _fc=new THREE.Color(),BK_S=Q==='low'?1:1.3,BK_H=Q==='low'?1:1.55;   // okolí bitvy (C3): světlejší než výsek v běžném světle, ať není za hranou tma
  api.battleFrame=function(){
    if(!BAT.on||api.on||!api.ready)return;
    FR++;var U=SHU,f=scene.fog;
    U.uFog.value.set(f.near,f.far);U.uFogHK.value.copy(atmoHK());_fc.copy(f.color);U.uFogC.value.set(_fc.r,_fc.g,_fc.b);
    U.uSunD.value.copy(SUNDIR);U.uSunC.value.set(sun.color.r,sun.color.g,sun.color.b).multiplyScalar(sun.intensity*BK_S);
    U.uHemiS.value.set(hemi.color.r,hemi.color.g,hemi.color.b).multiplyScalar(hemi.intensity*BK_H);U.uHemiG.value.set(hemi.groundColor.r,hemi.groundColor.g,hemi.groundColor.b).multiplyScalar(hemi.intensity*BK_H);
    U.uSkyC.value.set(SKYH.r+(SKYZ.r-SKYH.r)*.4,SKYH.g+(SKYZ.g-SKYH.g)*.4,SKYH.b+(SKYZ.b-SKYH.b)*.4);U.uTime.value=performance.now()/1000;
    select();layersFrame();dispatch();vDispatch();var a0=performance.now();activate();vActivate(a0,3);if(FR%30===0){evictLRU();vEvict();}
    api.hooks.bframe.forEach(function(f){f();});
    var st=api.stats;st.calls=calls;st.tris=Math.round(tris);st.tau=Math.round(tau*100)/100;
  };
  api.batStats=function(){var o={on:BAT.on,terCalls:calls,terTris:Math.round(tris),layers:{}},n=calls;LAYS.forEach(function(L){o.layers[L.id]={calls:L.calls,tris:L.tris};n+=L.calls;});o.calls=n;return o;};
  api.init=init;api.ensure=ensure;api.unpin=unpin;api.heightAt=heightAt;api.heightAtLod=heightAtLod;api.enter=enter;api.exit=exit;
  api.hCam=hCam;api.clampCam=clampCam;api.debugBg=debugBg;api.nodeCount=function(){return Object.keys(N).length;};
  api.toWorld=function(E,Nn){return {x:E-api.E0,z:-(Nn-api.N0)};};api.toSJTSK=function(x,z){return {E:x+api.E0,N:api.N0-z};};
  api.idle=function(){return PQ.length===0&&inflight===0&&RES.length===0&&VQ.length===0&&vin===0&&VRES.length===0;};
  api.hooks={enter:[],exit:[],frame:[],battle:[],bframe:[],label:[]};api.addLayer=addLayer;api.layers=LAYS;api.shCast=function(m){SHL.push(m);};api.attrib=attrib;
  api.attrX=function(k,t){t=t||null;if(XATTR[k]===t)return;XATTR[k]=t;attrib();};
  api.vcfg=function(m){VCFG=Object.assign({op:'cfg'},m);VW.forEach(function(w){w.postMessage(VCFG);});};
  api.lu={put:luPut,det:luDet,free:luDetFree,bld:luBld};api.lq=LQ;api.vstats=VST;
  api.scene=function(){return SCN;};api.uniforms=function(){return SHU;};api.frustum=_fr;api.frame=function(){return FR;};
  api.tileNode=function(tx,tz){return N[key(3,tx,tz)]||null;};
  // URL dlaždic terénu pro výšky ve workeru vrstev: L1 a 4 potomci L3 (kde jsou)
  api.terUrls=function(tx,tz){var u=function(li,x,z){var nd=N[key(li,x,z)];return nd?new URL(BASE+'L'+LV[li].lod+'/'+x+'_'+z+'.dem?h='+(nd.sha||'').slice(0,12),location.href).href:null;};
    return {l1:u(3,tx,tz),l3:[0,1,2,3].map(function(j){return u(4,2*tx+(j&1),2*tz+(j>>1));})};};
  api.layerStats=function(){var o={};LAYS.forEach(function(L){var s={tiles:0,built:0,rd:0,shown:0,inView:0,want:0,mem:Math.round(L.mem/1048576),calls:L.calls,tris:L.tris};
    for(var k in L.T){var t=L.T[k];s.tiles++;if(t.o)s.built++;if(t.rd)s.rd++;if(t.sl>=0)s.shown++;if(t.vis)s.inView++;if(t.want>=1)s.want++;}o[L.id]=s;});return o;};
  api.drawn=function(){return DRAWN.length;};
  api.setTint=function(tex,x0,z0,w,h,k){SHU.uTz.value=tex||TZ0;SHU.uTzB.value.set(x0||0,z0||0,w||1,h||1);SHU.uTzK.value.x=tex?1:0;if(k!==undefined)SHU.uTzK.value.y=k;};   // 42-strateg: průsvitná rastrová barva přes terén (sRGB textura, souřadnice světa)
  api.camPos=camPos;api.batWin=function(){return BAT.on?BAT.cw:null;};   // poloha kamery ve světě; okno bitvy ve světě [x0,z0,x1,z1] (jen když je okolí bitvy připojené)
  return api;
})();
window.__w2=W2;
// ---------- inspektor (U3): jeden vzhled pro dominanty (35, 36), budovy (33, 36), zóny (37), mosty (39) a posádky (38) ----------
// Vrací HTML (vše přes esc). o: {ic, name, type, close (id zavíracího tlačítka), bar:{p 0–1, cls 'mid'|'low', col (týmová barva), l, r}, tag:{t, col},
// rows:[[klíč, hodnota]], text, acts:[{id, t, k (klávesa), cls, off}], src}. Funkce se volá až za běhu, ico() a esc() jsou z pozdějších souborů.
function inspHTML(o){
  var h='<div class="ins"><div class="ih"><span class="ii" aria-hidden="true">'+(o.ic?ico(o.ic):'')+'</span><div class="it"><b>'+esc(o.name)+'</b>'+(o.type?'<span>'+esc(o.type)+'</span>':'')+'</div>'+
    (o.close?'<button class="ix" type="button" id="'+o.close+'" title="Zavřít (Esc)" aria-label="Zavřít">×</button>':'')+'</div>';
  if(o.bar){var p=Math.max(0,Math.min(1,o.bar.p));
    h+='<div class="is"><div class="ibar'+(o.bar.cls?' '+o.bar.cls:'')+'"><i style="width:'+Math.round(p*100)+'%'+(o.bar.col?';background:'+o.bar.col:'')+'"></i></div><div class="il"><span>'+esc(o.bar.l||'')+'</span><b>'+esc(o.bar.r||'')+'</b></div></div>';}
  if(o.tag)h+='<div class="itag"><i'+(o.tag.col?' style="background:'+o.tag.col+'"':'')+'></i>'+esc(o.tag.t)+'</div>';
  if(o.text)h+='<p class="ip">'+esc(o.text)+'</p>';
  if(o.rows&&o.rows.length){h+='<dl class="ir">';o.rows.forEach(function(q){h+='<dt>'+esc(q[0])+'</dt><dd>'+esc(String(q[1]))+'</dd>';});h+='</dl>';}
  if(o.acts&&o.acts.length){h+='<div class="ia">';o.acts.forEach(function(a){h+='<button type="button" class="b2'+(a.cls?' '+a.cls:'')+'"'+(a.id?' id="'+a.id+'"':'')+(a.off?' disabled':'')+'>'+esc(a.t)+(a.k?'<kbd>'+esc(a.k)+'</kbd>':'')+'</button>';});h+='</div>';}
  if(o.src)h+='<div class="isrc">'+esc(o.src)+'</div>';
  return h+'</div>';
}
window.__ppLoaded.push('32-svet');
