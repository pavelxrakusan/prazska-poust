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
  var DRAWN=[],SCN=null,GRP=null,SKY2=null,PLANE=null,SHU=null,GEO={},tau=QC.tau,save=null,dbgT=0;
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
  var FS=['uniform sampler2D uNt;uniform float uMask;uniform vec3 uSunD;uniform vec3 uSunC;uniform vec3 uHemiS;uniform vec3 uHemiG;uniform vec3 uFogC;uniform vec2 uFog;uniform vec3 uRiv;uniform float uRivL[64];uniform vec3 uSkyC;',
    'uniform sampler2D detTex;uniform highp sampler2DArray tDiff;uniform vec3 tMean[6];uniform float uTexOn;',
    'varying vec3 vW;varying vec2 vUv;varying vec2 vL;varying float vOk;varying float vDepth;',
    'const vec3 LW=vec3(0.2126,0.7152,0.0722);',
    '#ifdef W2_TEX',
    'float lumR(int L,vec2 uv,vec2 gx,vec2 gy){vec3 c=pow(textureGrad(tDiff,vec3(uv,float(L)),gx,gy).rgb,vec3(2.2));return clamp(1.0+(dot(c,LW)/dot(tMean[L],LW)-1.0)*1.15,0.3,1.9);}',
    'const mat2 TR0=mat2(0.8678,0.4969,-0.4969,0.8678);const mat2 TR1=mat2(0.6216,-0.7833,0.7833,0.6216);',   // natočení UV proti viditelné mřížce dlaždic (jako terrainDetail)
    'float lay(vec2 uv,vec2 gx,vec2 gy,float ws){float r=ws<0.97?lumR(0,uv,gx,gy)*(1.0-ws):0.0;if(ws>0.03)r+=lumR(1,uv*0.7,gx*0.7,gy*0.7)*ws;return r;}',
    '#endif',
    'void main(){',
    ' if(vOk<0.999)discard;',
    ' int qd=(vL.x>=0.5?1:0)+(vL.y>=0.5?2:0);if(((int(uMask+0.5)>>qd)&1)!=0)discard;',   // kvadrant kreslí připravený potomek
    ' vec2 ne=texture2D(uNt,vUv).rg*(255.0/127.5)-1.0;vec3 n0=vec3(ne.x,sqrt(max(0.0,1.0-dot(ne,ne))),ne.y);',   // normála z výškového pole (plné rozlišení dat i při hrubé síti)
    ' vec3 n=normalize(vec3(n0.x*mix(1.0,2.4,smoothstep(1500.0,25000.0,vDepth)),n0.y,n0.z*mix(1.0,2.4,smoothstep(1500.0,25000.0,vDepth))));',   // z dálky zvýrazněný reliéf (jinak město shora splývá)
    ' float sl=1.0-n0.y,h=vW.y;float fnear=1.0-smoothstep(5000.0,22000.0,vDepth);float mpp=length(fwidth(vW.xz));',   // metry na pixel
    ' vec3 dl=texture2D(detTex,vW.xz/330.0+vec2(0.71)).rgb;vec3 dm=texture2D(detTex,vW.xz/47.0+vec2(0.37)).rgb;vec3 dk=texture2D(detTex,vW.xz/2600.0+vec2(0.13)).rgb;',
    ' vec3 sand=vec3(0.64,0.535,0.39);',
    ' vec3 col=mix(sand*vec3(0.94,0.90,0.85),sand*vec3(1.06,1.05,1.04),smoothstep(185.0,420.0,h));',   // níž tepleji a tmavěji, výš světleji
    ' col*=1.0+(dk.r-0.5)*0.42+((dl.b-0.5)*0.32+(dm.g-0.5)*0.2*(1.0-smoothstep(1.5,5.0,mpp)))*fnear;',
    ' float mud=smoothstep(0.56,0.78,dk.g+(dl.r-0.5)*0.35*fnear);col=mix(col,col*vec3(0.86,0.79,0.70),mud*0.5);',   // velké skvrny hlíny a polí
    ' float rk=smoothstep(0.06,0.28,sl);col=mix(col,col*vec3(0.6121,0.5156,0.4281),rk*0.5);',   // svahy: štěrk a skála
    '#ifdef W2_TEX',
    ' vec3 P=vW*0.25;vec3 dPx=dFdx(P),dPy=dFdy(P);',
    ' float fd=(1.0-smoothstep(0.35,1.1,mpp))*uTexOn;',   // textura jen tam, kde má perioda (4 m) dost pixelů: jinak zrní a dělá pravidelnou mřížku

    ' if(fd>0.001){vec3 tw=pow(abs(n0),vec3(4.0));tw/=tw.x+tw.y+tw.z;float acc=0.0;',   // triplanárně: svahy bez natažení
    '  if(tw.y>0.02){float a1=lay(TR0*P.xz,TR0*dPx.xz,TR0*dPy.xz,rk);',
    '#ifdef W2_HI',
    '   a1=mix(a1,lay(TR1*P.xz*0.17+vec2(0.37,0.11),TR1*dPx.xz*0.17,TR1*dPy.xz*0.17,rk),clamp(0.35+(texture2D(detTex,vW.xz/97.0+vec2(0.13)).g-0.5)*1.2+smoothstep(0.12,0.4,mpp),0.0,1.0));',   // druhé měřítko (~23 m) šumem a vzdáleností
    '#endif',
    '   acc+=tw.y*a1;}',
    '  if(tw.x>0.02)acc+=tw.x*lay(P.zy,dPx.zy,dPy.zy,rk);',
    '  if(tw.z>0.02)acc+=tw.z*lay(P.xy,dPx.xy,dPy.xy,rk);',
    '  col*=mix(1.0,acc,fd);}',
    '#endif',
    ' float wv=0.0;if(uRiv.z>0.5){float fi=clamp((vW.z-uRiv.x)/uRiv.y,0.0,62.999);int ri=int(fi);float lv=max(uRivL[ri],uRivL[ri+1]);wv=(1.0-smoothstep(lv+0.3,lv+1.4,h))*(1.0-smoothstep(0.03,0.12,sl));}',   // Vltava zatím jen podle výšky: hladina z profilu (W2 ji měří z L0), pod ní voda
    ' vec3 vd=normalize(cameraPosition-vW);float fr=0.04+0.96*pow(1.0-max(vd.y,0.0),5.0);',
    ' float nl=max(dot(n,uSunD),0.0);vec3 irr=uSunC*nl+mix(uHemiG,uHemiS,0.5*n.y+0.5);',
    ' vec3 c=col*irr*0.3183099;if(wv>0.0)c=mix(c,mix(vec3(0.020,0.038,0.045)*(uHemiS.g+uSunC.g*0.25),uSkyC,fr*0.85),wv*0.92);',
    ' c=mix(c,uFogC,smoothstep(uFog.x,uFog.y,vDepth));',
    ' gl_FragColor=vec4(c,1.0);',
    '#include <tonemapping_fragment>',
    '#include <colorspace_fragment>',
    '}'].join('\n');
  function setupGPU(){
    if(!DET)DET=makeDetailTex();
    SHU={uSunD:{value:new THREE.Vector3()},uSunC:{value:new THREE.Vector3()},uHemiS:{value:new THREE.Vector3()},uHemiG:{value:new THREE.Vector3()},
      uFogC:{value:new THREE.Vector3()},uFog:{value:new THREE.Vector2(1e5,2e5)},uRiv:{value:new THREE.Vector3(-25600,640,0)},uRivL:{value:new Float32Array(64)},uSkyC:{value:new THREE.Vector3()},
      detTex:{value:DET},tDiff:TERU.tDiff,tMean:TERU.tMean,uTexOn:TERU.uTexOn};
    SCN=new THREE.Scene();SCN.background=scene.background;GRP=new THREE.Group();SCN.add(GRP);
    SKY2=new THREE.Mesh(skyDome.geometry,skyDome.material);SKY2.frustumCulled=false;SKY2.renderOrder=-10;SCN.add(SKY2);
    // okolí za obálkou dat: písečná rovina pod terénem (díry NODATA a okraj dat)
    PLANE=new THREE.Mesh(new THREE.PlaneGeometry(400000,400000),new THREE.MeshBasicMaterial({color:0x8f7450,fog:false}));PLANE.rotation.x=-Math.PI/2;PLANE.position.y=140;PLANE.renderOrder=-5;SCN.add(PLANE);
  }
  // ---------- výběr uzlů (každý snímek) ----------
  var K=1,tris=0,calls=0,CNT=[[0,0],[0,0],[0,0],[0,0],[0,0]];
  function inView(nd){_bx.min.set(nd.x0,nd.minH-nd.skirt-5,nd.z0);_bx.max.set(nd.x0+nd.T,nd.maxH+5,nd.z0+nd.T);return _fr.intersectsBox(_bx);}
  function dist(nd,p){var dx=Math.max(nd.x0-p.x,0,p.x-nd.x0-nd.T),dy=Math.max(nd.minH-p.y,0,p.y-nd.maxH),dz=Math.max(nd.z0-p.z,0,p.z-nd.z0-nd.T);return Math.max(1,Math.sqrt(dx*dx+dy*dy+dz*dz));}
  function wantSplit(nd,d){return nd.edata*K/d>tau||nd.step*K/d>QC.nres*tau/QC.tau;}
  function sel(nd,p){
    if(!inView(nd))return;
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
  function select(){
    for(var i=0;i<DRAWN.length;i++)DRAWN[i].visible=false;DRAWN.length=0;
    tris=0;calls=0;for(i=0;i<5;i++)CNT[i][0]=CNT[i][1]=0;
    K=innerHeight/(2*Math.tan(camera.fov*Math.PI/360));
    camera.updateMatrixWorld();_pm.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);_fr.setFromProjectionMatrix(_pm);
    var p=camera.position;
    for(i=0;i<ROOTS.length;i++)sel(ROOTS[i],p);
    // rozpočet: při překročení zhrubnout práh, při velké rezervě vrátit
    if(tris>QC.tris||calls>QC.calls)tau=Math.min(QC.tau*16,tau*1.2);
    else if(tris<QC.tris*.6&&calls<QC.calls*.7&&tau>QC.tau)tau=Math.max(QC.tau,tau/1.05);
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
  // ---------- režim Mapa Prahy ----------
  var CAM0={x:-500,z:-150,dist:3200,yaw:0,pitch:.8};   // nad Modřany a Točnou
  function enter(){
    if(api.on||MP.on)return;
    api.on=true;document.body.classList.add('w2on');document.body.classList.add('inmenu');$('modal').className='hide';
    save={x:cam.x,z:cam.z,dist:cam.dist,yaw:cam.yaw,pitch:cam.pitch,pt:cam.pt,pa:cam.pa,top:cam.top,sv:cam.sv,DMAX:DMAX};
    DMAX=40000;camSet(CAM0.x,CAM0.z,CAM0.dist,CAM0.yaw,CAM0.pitch);
    try{history.replaceState(null,'',location.pathname+location.search+'#mapa');}catch(_){}
    init().then(function(){if(api.on)requestAnimationFrame(loop);}).catch(function(){msg('Terén Prahy se nepodařilo načíst (chybí data/terrain, vyrob je pipeline).',6000);});
  }
  function exit(){
    if(!api.on)return;api.on=false;
    document.body.classList.remove('w2on');
    if(save){DMAX=save.DMAX;cam.x=save.x;cam.z=save.z;cam.dist=save.dist;cam.yaw=save.yaw;cam.pitch=save.pitch;cam.pt=save.pt;cam.pa=save.pa;cam.top=save.top;cam.sv=save.sv;}
    camera.near=1;camera.far=14000;camera.updateProjectionMatrix();
    octx.clearRect(0,0,innerWidth,innerHeight);
    try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}
    showMenu('home');
  }
  var lastT=0;
  function loop(now){
    if(!api.on)return;requestAnimationFrame(loop);
    var dt=Math.min(.1,Math.max(0,(now-(lastT||now))/1000));lastT=now;
    frame2(dt);
  }
  function hCam(x,z){var h=heightAt(x,z);return h===h?h:250;}
  function clampCam(){var b=api.bounds;if(!b)return;cam.x=cl(cam.x,b[0],b[2]);cam.z=cl(cam.z,b[1],b[3]);}
  var _c=new THREE.Color();
  function frame2(dt){
    var f0=performance.now();FR++;
    updateCam(dt);
    // mlha a hloubka scény podle výšky a náklonu kamery (shora slabší); far až za konec mlhy
    var p=cam.pitch,fk=1+1.4*cl((p-.6)/.9,0,1),fn=(cam.dist*2.2+1500)*fk,ff=(cam.dist*5+9000)*fk;
    var nr=Math.max(1,Math.round(cam.dist*.01)),fr=Math.min(400000,Math.max(20000,ff*1.15));
    if(camera.near!==nr||camera.far!==fr){camera.near=nr;camera.far=fr;camera.updateProjectionMatrix();}
    var U=SHU;U.uFog.value.set(fn,ff);_c.copy(scene.fog.color);U.uFogC.value.set(_c.r,_c.g,_c.b);
    U.uSunD.value.copy(SUNDIR);U.uSunC.value.set(sun.color.r,sun.color.g,sun.color.b).multiplyScalar(sun.intensity);
    U.uHemiS.value.set(hemi.color.r,hemi.color.g,hemi.color.b).multiplyScalar(hemi.intensity);U.uHemiG.value.set(hemi.groundColor.r,hemi.groundColor.g,hemi.groundColor.b).multiplyScalar(hemi.intensity);
    U.uSkyC.value.set(SKYH.r,SKYH.g,SKYH.b);
    PLANE.material.color.copy(scene.fog.color).lerp(_c.setRGB(.42,.30,.16),.55);
    select();dispatch();activate();if(FR%30===0)evictLRU();
    SKY2.position.copy(camera.position);
    var info=renderer.info;info.autoReset=false;info.reset();
    if(postOn&&composer){var rp=composer.passes[0],s0=rp.scene;rp.scene=SCN;try{composer.render();}finally{rp.scene=s0;}}
    else renderer.render(SCN,camera);
    var st=api.stats;st.glCalls=info.render.calls;st.glTris=info.render.triangles;info.autoReset=true;
    st.calls=calls;st.tris=Math.round(tris);st.tau=Math.round(tau*100)/100;st.ms=performance.now()-f0;
    labels();
    dbgT+=dt;if(dbgT>.25){dbgT=0;debugPanel();}
  }
  function labels(){
    var W=innerWidth,Hh=innerHeight;octx.clearRect(0,0,W,Hh);octx.textAlign='center';octx.lineJoin='round';octx.font='600 14px system-ui,sans-serif';
    for(var i=0;i<LBL.length;i++){var L=LBL[i],h=heightAt(L[1],L[2]);if(h!==h)continue;
      var s=toScreen(L[1],h+20,L[2]);if(s.z>1||s.x<-50||s.x>W+50||s.y<-20||s.y>Hh+20)continue;
      octx.fillStyle='rgba(255,236,200,.95)';octx.strokeStyle='rgba(30,18,8,.85)';octx.lineWidth=3.5;
      octx.beginPath();octx.arc(s.x,s.y+8,3,0,6.3);octx.fill();octx.strokeText(L[0],s.x,s.y);octx.fillText(L[0],s.x,s.y);}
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
    if(c==='Escape'){exit();return;}
    if(c==='Home'){camTop();return;}
    if(c==='End'){camAuto();return;}
    if(c==='KeyN'&&e.shiftKey){camNorth();return;}
  });
  $('mapnav').addEventListener('click',function(){enter();});
  $('w2back').addEventListener('click',function(){exit();});
  $('w2dbgb').addEventListener('click',function(){document.body.classList.toggle('w2dbg');dbgT=1;});
  // ladění a testy: vypnout oblohu a rovinu, pozadí jednou barvou (kontrola trhlin)
  function debugBg(hex){if(!SCN)return;var on=hex===undefined||hex===null;SKY2.visible=on;PLANE.visible=on;SCN.background=on?scene.background:new THREE.Color(hex);}
  api.init=init;api.ensure=ensure;api.unpin=unpin;api.heightAt=heightAt;api.heightAtLod=heightAtLod;api.enter=enter;api.exit=exit;
  api.hCam=hCam;api.clampCam=clampCam;api.debugBg=debugBg;api.nodeCount=function(){return Object.keys(N).length;};
  api.toWorld=function(E,Nn){return {x:E-api.E0,z:-(Nn-api.N0)};};api.toSJTSK=function(x,z){return {E:x+api.E0,N:api.N0-z};};
  api.idle=function(){return PQ.length===0&&inflight===0&&RES.length===0;};
  api.drawn=function(){return DRAWN.length;};
  return api;
})();
window.__w2=W2;
window.__ppLoaded.push('32-svet');
