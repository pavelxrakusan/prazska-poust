'use strict';
// Pražská poušť (beta2) – jádro hry, část 35-svet-dominanty: 3D modely pražských dominant (Hrad, Týn, Vítkov, Žižkovský vysílač…) v Mapě Prahy,
// v okolí bitvy (W2) a v bitvě (36-mapa2 přes W2LM.forWindow).
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// Data: data/landmarks/manifest.json + {id}.glbz (vlastní modely, tools/blender/dominanty/export_lm.py + pack_lm.py, popis v data/landmarks/README.md).
// Soubor: gzip (bez Content-Encoding, rozbalí DecompressionStream, pozná se podle 1f 8b) s GLB uvnitř: uzly lod0/lod1, KHR_mesh_quantization
// (POSITION i16 normalizovaný + translation/scale uzlu, NORMAL i8 normalizovaný, prokládané s byteStride), COLOR_0 u8 sRGB (RGB = barva se
// zapečeným zastíněním, A = 255 − lesk), indexy u16/u32, bez textur. Starý GLB (f32, bez gzipu; LM_OUT náhledy z .cache/lm_out) čte týž parser (lmGlb).
// Souřadnice: vrchol GLB je lokální k origin z manifestu (svět W2 = origin + vrchol, výšky absolutní m n. m.).
// Načítání je líné: manifest hned při vstupu do Mapy Prahy / bitvy, modely až podle potřeby, nejvýš LMPAR souběžně, podle priority:
//   bitva (forWindow: modely zasahující do výřezu, start bitvy na ně čeká) > dlaždice budov W2 v LOD ≥ 1 (tileReady: dlaždice se postaví
//   až po dominantách, které do ní zasahují) > okolí kamery do LMR m > dominanty viditelné na obzoru (vysílač, Hrad, Petřín, Pankrác; LMHZ m).
// Kódy RÚIAN budov, které nahrazují JEN úspěšně načtené modely, dostanou workery vrstev (W2.vcfg, op 'cfg') po každém načtení; dlaždice budov
// v LOD ≥ 1 se staví až po dominantách, které do ní zasahují, takže chybějící nebo pozdní model nikdy nenechá díru ani dvojí budovu. Manifest po
// limitu nebo vadný = jako ?nolm. Načtený model zůstává v paměti (sloučené sítě se jen doplňují, nic se nepřestavuje).
// Kreslení v W2: všechny modely jsou sloučené do dvou sítí (lod0 a lod1) se sdílenými materiály ve stylu budov W2 (slunce, obloha, mlha,
// vlastní stínová mapa W2SH_GLSL); který model se kreslí v které LOD, určuje maska uVis[id] ve vertex shaderu (2 draw cally celkem, + stíny).
// lod0 do NEAR m od kamery, dál lod1. Oboustranně: vinutí trojúhelníků IPR není jednotné, normála se otáčí ke kameře (gl_FrontFacing).
// V bitvě kreslí dominanty uvnitř výřezu bitva sama (36-mapa2: sloučená síť lod0, materiál bitvy se stíny a mlhou války), W2 jen ty venku.
// Vypnutí: ?nolm nebo #nolm (vše jako bez modelů; test stateHash s modely a bez nich).
var LMTO=12000,LMTOG=40000;   // limit na manifest (ms) a na jeden model (stažení + rozbalení, ms)
var LMSRGB=null;   // sRGB bajt → lineární
// gzip → ArrayBuffer (DecompressionStream); nezabalený GLB projde beze změny
function lmUnpack(buf){
  var u=new Uint8Array(buf);
  if(!(u.length>2&&u[0]===0x1f&&u[1]===0x8b))return Promise.resolve(buf);
  if(typeof DecompressionStream==='undefined')return Promise.reject(new Error('prohlížeč neumí DecompressionStream'));
  return new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}
// GLB → {lod0:{pos,nrm (f32),c8 (u8 RGBA sRGB),col (lineární RGB f32, líně),sp (lesk f32 nebo null, líně),idx,nv,nt}, lod1:…}; při jakékoli nesrovnalosti výjimka
function lmGlb(buf){
  if(!(buf instanceof ArrayBuffer)||buf.byteLength<28)throw new Error('krátký GLB');
  var dv=new DataView(buf),L=buf.byteLength;
  if(dv.getUint32(0,true)!==0x46546C67||dv.getUint32(4,true)!==2||dv.getUint32(8,true)>L)throw new Error('není GLB 2.0');
  var jl=dv.getUint32(12,true);if(dv.getUint32(16,true)!==0x4E4F534A||20+jl+8>L)throw new Error('GLB bez JSON');
  var js=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,20,jl))),bl=dv.getUint32(20+jl,true),bo=20+jl+8;
  if(dv.getUint32(20+jl+4,true)!==0x004E4942||bo+bl>L)throw new Error('GLB bez BIN');
  if(!js||!Array.isArray(js.accessors)||!Array.isArray(js.bufferViews)||!Array.isArray(js.meshes)||!Array.isArray(js.nodes))throw new Error('GLB bez sítí');
  var ext=js.extensionsRequired||[];for(var e=0;e<ext.length;e++)if(ext[e]!=='KHR_mesh_quantization')throw new Error('nepodporované rozšíření '+ext[e]);
  var CT={5126:Float32Array,5121:Uint8Array,5123:Uint16Array,5125:Uint32Array,5120:Int8Array,5122:Int16Array},NC={SCALAR:1,VEC3:3,VEC4:4};
  function acc(i){var a=js.accessors[i],bv=a&&js.bufferViews[a.bufferView],C=a&&CT[a.componentType],nc=a&&NC[a.type];
    if(!bv||!C||!nc||!(a.count>0))throw new Error('nepodporovaný accessor');
    var es=nc*C.BYTES_PER_ELEMENT,st=bv.byteStride||es;if(st<es||st%C.BYTES_PER_ELEMENT)throw new Error('vadný byteStride');
    var o=(bv.byteOffset||0)+(a.byteOffset||0),n=(a.count-1)*st+es;
    if(o+n>bl||o+n>(bv.byteOffset||0)+bv.byteLength||(bo+o)%C.BYTES_PER_ELEMENT)throw new Error('accessor mimo buffer');
    if(st===es)return {a:a,v:new C(buf.slice(bo+o,bo+o+n))};
    var src=new C(buf,bo+o,(n/C.BYTES_PER_ELEMENT)|0),out=new C(a.count*nc),sk=st/C.BYTES_PER_ELEMENT;   // prokládané (kvantizace: zarovnání na 4 B)
    for(var k=0;k<a.count;k++)for(var c=0;c<nc;c++)out[k*nc+c]=src[k*sk+c];
    return {a:a,v:out};}
  function f32(r,t,s){   // accessor → Float32Array (normalizované i8/i16 podle glTF: max(c / (2^(b−1) − 1), −1)), volitelně · s + t
    var v=r.v,q=1;if(r.a.normalized){if(v instanceof Int8Array)q=127;else if(v instanceof Int16Array)q=32767;else if(!(v instanceof Float32Array))throw new Error('nečekaná normalizace');}
    else if(!(v instanceof Float32Array))throw new Error('celočíselná poloha bez normalizace');
    var o=new Float32Array(v.length),k;for(k=0;k<v.length;k++){var x=v[k]/q;o[k]=x<-1?-1:x;}
    if(s)for(k=0;k<o.length;k+=3){o[k]=o[k]*s[0]+t[0];o[k+1]=o[k+1]*s[1]+t[1];o[k+2]=o[k+2]*s[2]+t[2];}
    return o;}
  if(!LMSRGB){LMSRGB=new Float32Array(256);for(var k=0;k<256;k++){var v=k/255;LMSRGB[k]=v<=.04045?v/12.92:Math.pow((v+.055)/1.055,2.4);}}
  var out={};
  js.nodes.forEach(function(n){
    if((n.name!=='lod0'&&n.name!=='lod1')||!js.meshes[n.mesh])return;
    if(n.rotation||n.matrix)throw new Error('uzel s rotací');
    var p=js.meshes[n.mesh].primitives&&js.meshes[n.mesh].primitives[0];if(!p||!p.attributes||p.indices===undefined)throw new Error('síť bez indexů');
    if(p.mode!==undefined&&p.mode!==4)throw new Error('jen trojúhelníky (mode 4)');
    var A=p.attributes,sc=n.scale||(n.translation?[1,1,1]:null),tr=n.translation||[0,0,0];
    if(sc&&!(lmNum3(sc)&&lmNum3(tr)))throw new Error('vadná transformace uzlu');
    var pos=f32(acc(A.POSITION),tr,sc),nrm=f32(acc(A.NORMAL)),cr=acc(A.COLOR_0),c=cr.v,ir=acc(p.indices),idx=ir.v,nv=pos.length/3;
    if(!(c instanceof Uint8Array)||idx instanceof Float32Array||idx instanceof Int8Array||idx instanceof Int16Array||ir.a.type!=='SCALAR')throw new Error('nečekané typy atributů');
    var cs=cr.a.type==='VEC4'?4:3;
    if(nrm.length!==nv*3||c.length!==nv*cs||idx.length%3)throw new Error('nesouhlasí počty vrcholů');
    var mx=0,i;for(i=0;i<idx.length;i++)if(idx[i]>mx)mx=idx[i];if(mx>=nv)throw new Error('index mimo vrcholy');
    for(i=0;i<pos.length;i++)if(!isFinite(pos[i]))throw new Error('neplatná poloha');
    for(i=0;i<nv;i++){var x=nrm[3*i],y=nrm[3*i+1],z=nrm[3*i+2],l=Math.sqrt(x*x+y*y+z*z)||1;nrm[3*i]=x/l;nrm[3*i+1]=y/l;nrm[3*i+2]=z/l;}   // i8: po dekvantizaci délka ≠ 1
    var c8=c;if(cs===3){c8=new Uint8Array(nv*4);for(i=0;i<nv;i++){c8[4*i]=c[3*i];c8[4*i+1]=c[3*i+1];c8[4*i+2]=c[3*i+2];c8[4*i+3]=255;}}
    out[n.name]=lmLazy({pos:pos,nrm:nrm,c8:c8,idx:idx,nv:nv,nt:idx.length/3});
  });
  if(!out.lod0)throw new Error('GLB bez uzlu lod0');
  if(!out.lod1)out.lod1=out.lod0;
  return out;
}
function lmNum3(a){return Array.isArray(a)&&a.length===3&&a.every(function(v){return typeof v==='number'&&isFinite(v);});}
// lineární barvy (col) a lesk (sp) až na požádání: W2 kreslí přímo bajty sRGB (převod ve shaderu), bitva (36) čte col/sp
function lmLazy(g){
  var col=null,sp,spd=false;
  Object.defineProperty(g,'col',{enumerable:true,get:function(){if(!col){var c=g.c8;col=new Float32Array(g.nv*3);for(var i=0;i<g.nv;i++){col[3*i]=LMSRGB[c[4*i]];col[3*i+1]=LMSRGB[c[4*i+1]];col[3*i+2]=LMSRGB[c[4*i+2]];}}return col;}});
  Object.defineProperty(g,'sp',{enumerable:true,get:function(){   // alfa COLOR_0 = 255 − lesk·255 (sklo, patina mědi); alfa 255 všude = null (matné)
    if(!spd){spd=true;sp=null;var c=g.c8,any=0,s=new Float32Array(g.nv);for(var i=0;i<g.nv;i++){var q=(255-c[4*i+3])/255;s[i]=q;if(q>.01)any=1;}if(any)sp=s;}return sp;}});
  return g;
}
function lmTimeout(p,ms,what){return Promise.race([p,new Promise(function(ok,no){setTimeout(function(){no(new Error(what+': nic do '+ms/1000+' s'));},ms);})]);}
var W2LM=(function(){
  var BASE='data/landmarks/',OFF=/(?:^|[?&#])nolm(?:[=&]|$)/.test(location.search+'&'+location.hash.replace(/^#/,''));
  var NEAR=1500,RBMS=400;
  var LQ={low:{par:2,r:2200,hz:0},mid:{par:3,r:3500,hz:9000},high:{par:4,r:5000,hz:16000}}[Q]||{par:3,r:3500,hz:9000};   // souběžná stahování, okolí kamery, obzor (0 = bez)
  var HZID={hrad:1,hrad_katedrala:1,petrin:1,zizkov_vysilac:1,city_tower:1,city_empiria:1};   // vidět z dálky (obzor)
  var ATT={A:'data base © IPR Praha, CC BY 4.0',B:'© přispěvatelé OpenStreetMap, ODbL',
    C:'vlastní 3D modely; půdorysy a výšky © přispěvatelé OpenStreetMap, ODbL; RÚIAN © ČÚZK, CC BY 4.0; data base © IPR Praha, CC BY 4.0'};
  var api={off:OFF,man:null,list:[],skip:[],err:null,stats:{loaded:0,fail:0,loading:0,queued:0,bytes:0,v0:0,v1:0,tris:0,calls:0}};
  var manP=null,done=OFF,dirty=false,lastRb=-1e9,ANC=new THREE.Vector3(),M=[null,null],MAT=[null,null],SHM=[null,null],UV=[null,null],SPU=null,SEL=null,attrKey='';
  var Qd=[],act=0,TL={},FR=0,GB=[null,null];
  var _b=new THREE.Box3(),_ray=new THREE.Raycaster(),_ndc=new THREE.Vector2();
  // ---------- manifest a modely ----------
  function parseMan(m){   // → nový seznam (api se nemění, dokud není vše v pořádku)
    if(!m||m.version!==1||!Array.isArray(m.landmarks)||!m.landmarks.length)throw new Error('nepodporovaný manifest dominant');
    var out=[];
    m.landmarks.forEach(function(d){
      var o=d&&d.origin,b=d&&d.bbox_local;
      if(!lmNum3(o)||!Array.isArray(b)||b.length!==2||!lmNum3(b[0])||!lmNum3(b[1])||typeof d.file!=='string'||!/^[a-z0-9_]+\.glbz?$/.test(d.file))throw new Error('vadný záznam dominanty '+(d&&d.id));
      var tl=Array.isArray(d.tileL1)&&d.tileL1.length===2&&d.tileL1.every(isFinite)?d.tileL1:[Math.floor(o[0]/1280),Math.floor(o[2]/1280)];
      var src=d.src==='B'||d.src==='C'?d.src:'A';
      out.push({i:out.length,id:String(d.id),name:String(d.name||d.id),src:src,file:d.file,sha:String(d.sha256||''),o:o,bytes:+d.bytes||0,
        bb:[o[0]+b[0][0],o[1]+b[0][1],o[2]+b[0][2],o[0]+b[1][0],o[1]+b[1][1],o[2]+b[1][2]],tile:tl,
        rep:(Array.isArray(d.replaces_ruian)?d.replaces_ruian:[]).filter(function(k){return typeof k==='number'&&isFinite(k);}),license:String(d.license||''),source:String(d.source||''),
        attribution:String(d.attribution||ATT[src]||''),height:+d.height||0,hz:!!HZID[d.id],st:0,g:null,p:null,pri:-1e18,inG:[false,false]});
    });
    return out;
  }
  // manifest (malý) hned, modely až podle potřeby (want); W2LM.settled() = manifest zpracovaný (nebo nedostupný)
  function loadMan(){
    if(OFF)return Promise.resolve(null);
    if(manP)return manP;
    manP=lmTimeout(fetch(BASE+'manifest.json').then(function(r){if(!r.ok)throw new Error('manifest HTTP '+r.status);return r.json();}),LMTO,'manifest dominant').then(function(m){
      var list=parseMan(m),sx=0,sz=0;
      list.forEach(function(L){sx+=L.o[0];sz+=L.o[2];});
      ANC.set(Math.round(sx/list.length/100)*100,0,Math.round(sz/list.length/100)*100);   // pevná kotva sloučených sítí (float32 nechvěje)
      api.man=m;api.list=list;api.skip=[];
      return m;
    }).catch(function(e){api.err=String(e&&e.message||e);api.list=[];api.skip=[];console.warn('Dominanty: manifest se nenačetl, budovy zůstanou z RÚIAN:',api.err);return null;})
      .then(function(m){done=true;return m;});
    return manP;
  }
  // požadavek na model s prioritou (větší dřív); vrací slib, který se splní po načtení nebo chybě (nikdy neselže)
  function want(L,pri){
    if(L.st>=2)return L.p||Promise.resolve(L);
    if(pri>L.pri)L.pri=pri;
    if(!L.p){L.p=new Promise(function(ok){L.ok=ok;});Qd.push(L);}
    pump();
    return L.p;
  }
  function pump(){
    if(Qd.length>1)Qd.sort(function(a,b){return b.pri-a.pri;});
    while(act<LQ.par&&Qd.length){var L=Qd.shift();if(L.st===0)start(L);}
    api.stats.loading=act;api.stats.queued=Qd.length;
  }
  function start(L){
    L.st=1;act++;
    lmTimeout(fetch(BASE+L.file+(L.sha?'?h='+L.sha.slice(0,12):'')).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.arrayBuffer();}).then(function(buf){api.stats.bytes+=buf.byteLength;return lmUnpack(buf);}),LMTOG,L.file).then(function(buf){
      L.g=lmGlb(buf);L.st=2;api.stats.loaded++;
      L.rep.forEach(function(k){api.skip.push(k);});
      W2.vcfg({skip:api.skip});dirty=true;   // jen budovy načtených modelů; dlaždice, do kterých model zasahuje, čekaly na něj (tileReady)
    }).catch(function(e){L.st=3;L.g=null;api.stats.fail++;console.warn('Dominanty: model',L.id,'se nenačetl, jeho budovy zůstanou z RÚIAN:',String(e&&e.message||e));})
      .then(function(){act--;var ok=L.ok;L.ok=null;if(ok)ok(L);pump();});
  }
  // vrstva budov W2 (33): dlaždici v LOD ≥ 1 postavit až po dominantách, které do ní zasahují (worker už zná jejich nahrazené budovy)
  function tileReady(t,lev){
    if(!done)return false;
    if(lev<1||!api.list.length)return true;
    var k=t.tx+'_'+t.tz,ls=TL[k];
    if(!ls){ls=TL[k]=[];var x0=t.tx*1280-200,z0=t.tz*1280-200,x1=x0+1680,z1=z0+1680;   // okraj: budova patří dlaždici podle těžiště, přesahuje ji
      api.list.forEach(function(L){if(L.bb[0]<x1&&L.bb[3]>x0&&L.bb[2]<z1&&L.bb[5]>z0)ls.push(L);});}
    var ok=true;for(var i=0;i<ls.length;i++)if(ls[i].st===0||ls[i].st===1){ok=false;want(ls[i],2e6-(t.d||0));}
    return ok;
  }
  // bitva (36-mapa2): dominanty, jejichž obálka zasahuje do výřezu [x0, z0, x1, z1] (svět), se načtou (přednostně) a vrátí jen úspěšně načtené;
  // skip = kódy RÚIAN, které nahrazují. Nikdy neselže.
  function forWindow(x0,z0,x1,z1){
    return loadMan().then(function(){
      var ls=api.list.filter(function(L){return L.bb[0]<x1&&L.bb[3]>x0&&L.bb[2]<z1&&L.bb[5]>z0;});
      return Promise.all(ls.map(function(L){return want(L,3e6);})).then(function(){
        ls=ls.filter(function(L){return L.st===2;});var sk=[];
        ls.forEach(function(L){L.rep.forEach(function(k){sk.push(k);});});return {list:ls,skip:sk};});
    }).catch(function(e){console.warn('Dominanty v bitvě:',String(e&&e.message||e));return {list:[],skip:[]};});
  }
  // okolí kamery a obzor (každých 15 snímků): požadavky s prioritou podle vzdálenosti
  function near(p){
    for(var i=0;i<api.list.length;i++){var L=api.list[i];if(L.st)continue;
      var d=dist(p,L.bb);
      if(d<LQ.r)want(L,1e6-d);else if(L.hz&&d<LQ.hz)want(L,1e6-LQ.r-d/4);}
  }
  // ---------- materiály W2 (osvětlení a mlha jako budovy 33; barva = bajty sRGB, převod na lineární ve shaderu) ----------
  function mats(){
    if(MAT[0])return;
    var U=W2.uniforms(),n=Math.max(1,api.list.length);SPU={value:1};
    var VS=['uniform float uVis[LMN];attribute vec4 aC;attribute float aId;','varying vec3 vW;varying vec3 vN;varying vec3 vC;varying float vDepth;varying float vSp;',
      'void main(){vW=vec3(0.0);vN=vec3(0.0,1.0,0.0);vC=vec3(0.0);vDepth=0.0;vSp=0.0;',
      ' if(uVis[int(aId+0.5)]<0.5){gl_Position=vec4(2.0,2.0,2.0,1.0);return;}',   // model v jiné LOD nebo v bitvě (kreslí ho bitva): mimo ořez
      ' vec3 c=aC.rgb;vC=mix(c/12.92,pow((c+0.055)/1.055,vec3(2.4)),step(vec3(0.04045),c));vSp=1.0-aC.a;',   // sRGB → lineární (jako dřív v lmGlb), alfa = 1 − lesk
      ' vec4 wp=modelMatrix*vec4(position,1.0);vW=wp.xyz;vN=normal;',
      ' vec4 mv=modelViewMatrix*vec4(position,1.0);vDepth=-mv.z;gl_Position=projectionMatrix*mv;}'].join('\n');
    var FS=['uniform vec3 uSunD;uniform vec3 uSunC;uniform vec3 uHemiS;uniform vec3 uHemiG;uniform vec3 uFogC;uniform vec2 uFog;uniform float uSpec;',W2SH_GLSL,
      'varying vec3 vW;varying vec3 vN;varying vec3 vC;varying float vDepth;varying float vSp;',
      'void main(){vec3 n=normalize(vN);if(!gl_FrontFacing)n=-n;vec3 col=vC;if(abs(n.y)<0.5)col*=0.84;',   // jako stěny budov LOD 1 (33)
      ' float nl=max(dot(n,uSunD),0.0);float sh=w2Sh(vW,n,nl);vec3 irr=uSunC*nl*sh+mix(uHemiG,uHemiS,0.5*n.y+0.5);',
      ' vec3 c=col*irr*0.3183099;',
      ' float sp=vSp*uSpec;',   // lesk (sklo, patina mědi): odlesk slunce a odraz oblohy při pohledu pod malým úhlem; na LOWQ vypnuto (uSpec 0)
      ' if(sp>0.01){vec3 V=normalize(cameraPosition-vW);vec3 Hh=normalize(uSunD+V);float shin=mix(12.0,110.0,smoothstep(0.3,0.8,sp));',
      '  float fr=pow(1.0-clamp(dot(n,V),0.0,1.0),4.0);',
      '  c+=uSunC*(sp*nl*sh*pow(max(dot(n,Hh),0.0),shin)*(shin+8.0)*0.01)+uHemiS*0.3183099*sp*(0.22+0.6*fr);}',
      ' c=w2FogH(c,uFogC,vW.y,vDepth);c=mix(c,uFogC,smoothstep(uFog.x,uFog.y,vDepth));',
      ' gl_FragColor=vec4(c,1.0);',
      '#include <tonemapping_fragment>',
      '#include <colorspace_fragment>',
      '}'].join('\n');
    for(var l=0;l<2;l++){
      UV[l]={value:new Float32Array(n)};
      MAT[l]=new THREE.ShaderMaterial({uniforms:{uVis:UV[l],uSunD:U.uSunD,uSunC:U.uSunC,uHemiS:U.uHemiS,uHemiG:U.uHemiG,uFogC:U.uFogC,uFog:U.uFog,uFogHK:U.uFogHK,uCloud:U.uCloud,uShT:U.uShT,uShM:U.uShM,uShP:U.uShP,uSpec:SPU},
        vertexShader:VS,fragmentShader:FS,defines:{LMN:n},side:THREE.DoubleSide});
      SHM[l]=new THREE.ShaderMaterial({uniforms:{uVis:UV[l]},defines:{LMN:n},side:THREE.DoubleSide,
        vertexShader:'uniform float uVis[LMN];attribute float aId;void main(){if(uVis[int(aId+0.5)]<0.5){gl_Position=vec4(2.0,2.0,2.0,1.0);return;}gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
        fragmentShader:'void main(){gl_FragColor=vec4(1.0);}'});
    }
  }
  // ---------- sloučené sítě (lod0, lod1): přírůstkově, načtené modely se jen připisují na konec (poloha vůči kotvě ANC, ať float32 nechvěje) ----------
  // Vrchol 21 B na GPU: poloha f32, normála i8, barva u8 sRGB + lesk v alfě, aId u16. Kapacita roste 2×, jinak se nahrává jen nový úsek (addUpdateRange).
  function gbAlloc(cv,ci,old){
    var b={cv:cv,ci:ci,nv:0,ni:0,P:new Float32Array(cv*3),N:new Int8Array(cv*3),C:new Uint8Array(cv*4),A:new Uint16Array(cv),I:new Uint32Array(ci)};
    for(var q=1;q<b.N.length;q+=3)b.N[q]=127;   // nevyužitá kapacita: platná normála (nahoru), ať kontroly sítí nehlásí nulové normály
    if(old){b.nv=old.nv;b.ni=old.ni;b.P.set(old.P.subarray(0,old.nv*3));b.N.set(old.N.subarray(0,old.nv*3));b.C.set(old.C.subarray(0,old.nv*4));b.A.set(old.A.subarray(0,old.nv));b.I.set(old.I.subarray(0,old.ni));}
    var gg=new THREE.BufferGeometry();
    gg.setAttribute('position',new THREE.BufferAttribute(b.P,3));gg.setAttribute('normal',new THREE.BufferAttribute(b.N,3,true));
    gg.setAttribute('aC',new THREE.BufferAttribute(b.C,4,true));gg.setAttribute('aId',new THREE.BufferAttribute(b.A,1));gg.setIndex(new THREE.BufferAttribute(b.I,1));
    gg.setDrawRange(0,b.ni);b.geo=gg;return b;
  }
  function gbAdd(l,L){
    var g=L.g[l?'lod1':'lod0'],b=GB[l];
    if(!b||b.nv+g.nv>b.cv||b.ni+g.idx.length>b.ci){var nb=gbAlloc(Math.max(65536,2*(b?b.cv:0),(b?b.nv:0)+g.nv),Math.max(196608,2*(b?b.ci:0),(b?b.ni:0)+g.idx.length),b);
      if(b)b.geo.dispose();GB[l]=b=nb;b.fresh=true;}
    var v0=b.nv,i0=b.ni,dx=L.o[0]-ANC.x,dy=L.o[1],dz=L.o[2]-ANC.z,k,P=b.P,N=b.N;
    for(k=0;k<g.nv;k++){var q=3*(v0+k);P[q]=g.pos[3*k]+dx;P[q+1]=g.pos[3*k+1]+dy;P[q+2]=g.pos[3*k+2]+dz;
      N[q]=Math.round(g.nrm[3*k]*127);N[q+1]=Math.round(g.nrm[3*k+1]*127);N[q+2]=Math.round(g.nrm[3*k+2]*127);b.A[v0+k]=L.i;}
    b.C.set(g.c8,4*v0);
    for(k=0;k<g.idx.length;k++)b.I[i0+k]=g.idx[k]+v0;
    b.nv+=g.nv;b.ni+=g.idx.length;
    if(!b.fresh){var at=b.geo.attributes;   // jen nový úsek na GPU
      [['position',3],['normal',3],['aC',4],['aId',1]].forEach(function(a){var x=at[a[0]];x.addUpdateRange(v0*a[1],g.nv*a[1]);x.needsUpdate=true;});
      b.geo.index.addUpdateRange(i0,g.idx.length);b.geo.index.needsUpdate=true;}
    b.geo.setDrawRange(0,b.ni);b.geo.boundingSphere=null;b.geo.boundingBox=null;   // paprsek (výběr) si obálku dopočítá
    L.inG[l]=true;
  }
  function rebuild(){
    dirty=false;lastRb=performance.now();var S=W2.scene();if(!S||!MAT[0])return;
    for(var l=0;l<2;l++){
      for(var i=0;i<api.list.length;i++){var L=api.list[i];if(L.st===2&&!L.inG[l])gbAdd(l,L);}
      var b=GB[l];if(!b)continue;
      if(!M[l]){M[l]=new THREE.Mesh(b.geo,MAT[l]);M[l].position.copy(ANC);M[l].matrixAutoUpdate=false;M[l].updateMatrix();M[l].frustumCulled=false;M[l].userData.shMat=SHM[l];M[l].visible=false;M[l].name='dominanty_lod'+l;S.add(M[l]);}
      else if(M[l].geometry!==b.geo)M[l].geometry=b.geo;
      b.fresh=false;
    }
  }
  // ---------- každý snímek (Mapa Prahy i okolí bitvy) ----------
  function dist(p,b){var dx=Math.max(b[0]-p.x,0,p.x-b[3]),dy=Math.max(b[1]-p.y,0,p.y-b[4]),dz=Math.max(b[2]-p.z,0,p.z-b[5]);return Math.sqrt(dx*dx+dy*dy+dz*dz);}
  function frame(){
    if(!done||!api.list.length||!W2.uniforms())return;
    var p=W2.camPos();
    if((FR++)%15===0)near(p);
    if(!MAT[0])mats();   // až po W2.init (uniformy světla a stínů)
    if(dirty&&performance.now()-lastRb>=RBMS)rebuild();
    if(!M[0])return;
    SPU.value=(typeof LOWQ!=='undefined'&&LOWQ)?0:1;
    var win=W2.batWin(),fr=W2.frustum,n0=0,n1=0,t=0,sr={},i,L;
    for(i=0;i<api.list.length;i++){L=api.list[i];
      var v0=0,v1=0;
      if(L.inG[0]&&!(win&&L.bb[0]<win[2]&&L.bb[3]>win[0]&&L.bb[2]<win[3]&&L.bb[5]>win[1])){   // v bitvě kreslí dominanty ve výřezu bitva
        _b.min.set(L.bb[0],L.bb[1],L.bb[2]);_b.max.set(L.bb[3],L.bb[4],L.bb[5]);
        if(fr.intersectsBox(_b)){if(dist(p,L.bb)<NEAR||!L.inG[1]){v0=1;n0++;t+=L.g.lod0.nt;}else{v1=1;n1++;t+=L.g.lod1.nt;}sr[L.src]=1;}
      }
      UV[0].value[i]=v0;UV[1].value[i]=v1;
    }
    M[0].visible=n0>0;if(M[1])M[1].visible=n1>0;if(n0)W2.shCast(M[0]);if(n1)W2.shCast(M[1]);
    var s=api.stats;s.v0=n0;s.v1=n1;s.tris=t;s.calls=(n0?1:0)+(n1?1:0);
    var k=['A','B','C'].filter(function(q){return sr[q];}).join('');
    if(k!==attrKey){attrKey=k;W2.attrX('lm',k?'Dominanty: '+k.split('').map(function(q){return ATT[q];}).join('; '):null);}
  }
  // ---------- výběr (Mapa Prahy): paprsek proti viditelné LOD modelů ----------
  function pick(sx,sy){
    if(!M[0])return null;
    _ndc.set(sx/innerWidth*2-1,-(sy/innerHeight)*2+1);_ray.setFromCamera(_ndc,camera);
    var best=null;
    for(var l=0;l<2;l++){var m=M[l];if(!m||!m.visible)continue;
      var hs=_ray.intersectObject(m,false),ida=m.geometry.attributes.aId;
      for(var j=0;j<hs.length;j++){var id=ida.getX(hs[j].face.a);if(UV[l].value[id]<0.5)continue;if(!best||hs[j].distance<best.dist)best={L:api.list[id],dist:hs[j].distance,point:hs[j].point.clone()};break;}}
    return best;
  }
  function record(L){return {landmark:true,id:L.id,name:L.name,src:L.src,source:L.source,license:L.license,attribution:L.attribution,height:L.height,replaces:L.rep.length};}
  function select(hit){
    if(SEL){if(SEL.line){W2.scene().remove(SEL.line);SEL.line.geometry.dispose();SEL.line.material.dispose();}SEL=null;}
    if(!hit)return null;
    var L=hit.L,r=record(L);
    var bx=new THREE.Box3(new THREE.Vector3(L.bb[0],L.bb[1],L.bb[2]),new THREE.Vector3(L.bb[3],L.bb[4],L.bb[5])),line=new THREE.Box3Helper(bx,0xffd24a);
    line.material.depthTest=false;line.material.transparent=true;line.renderOrder=20;line.frustumCulled=false;W2.scene().add(line);
    SEL={L:L,rec:r,line:line};
    var rows=[['Typ','Dominanta (3D model)'],['Výška','asi '+Math.round(L.height)+' m nad terénem'],['Nahrazuje',L.rep.length?L.rep.length+' budov RÚIAN':'žádnou budovu RÚIAN'],['Zdroj',L.source],['Licence',L.license]];
    var h=inspHTML({ic:'landmark',name:L.name,type:'dominanta (3D model)',tag:{t:'asi '+Math.round(L.height)+' m nad terénem'},rows:rows.slice(2),src:L.attribution});
    $('w2infob').innerHTML=h;$('w2info').className='';
    return r;
  }
  api.loadMan=loadMan;api.forWindow=forWindow;api.settled=function(){return done;};api.tileReady=tileReady;api.pick=pick;api.select=select;
  api.want=function(ids,pri){return loadMan().then(function(){return Promise.all(ids.map(function(id){var L=api.byId(id);return L?want(L,pri||2.5e6):null;}));});};   // testy a náhledy
  api.selected=function(){return SEL?SEL.rec:null;};api.meshes=function(){return M;};api.vis=function(l){return UV[l]?Array.prototype.slice.call(UV[l].value):[];};
  api.byId=function(id){for(var i=0;i<api.list.length;i++)if(api.list[i].id===id)return api.list[i];return null;};
  api.ATT=ATT;
  if(!OFF){
    W2.hooks.enter.push(function(){loadMan();});W2.hooks.battle.push(function(){loadMan();});
    W2.hooks.frame.push(function(){frame();});W2.hooks.bframe.push(function(){frame();});
    W2.hooks.exit.push(function(){select(null);});
    $('w2infox').addEventListener('click',function(){select(null);});
  }
  return api;
})();
window.__w2lm=W2LM;
window.__ppLoaded.push('35-svet-dominanty');
