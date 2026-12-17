'use strict';
// Pražská poušť (beta2) – jádro hry, část 35-svet-dominanty: 3D modely pražských dominant (Hrad, Týn, Vítkov, Žižkovský vysílač…) v Mapě Prahy,
// v okolí bitvy (W2) a v bitvě (36-mapa2 přes W2LM.forWindow).
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// Data: data/landmarks/manifest.json + {id}.glb (pipeline/build/landmarks.py, popis v data/landmarks/README.md). GLB je jednoduchý (uzly lod0/lod1,
// POSITION f32, NORMAL f32, COLOR_0 u8 sRGB, indexy u16/u32, bez textur a komprese), čte ho vlastní malý parser (lmGlb) bez GLTFLoaderu.
// Souřadnice: vrchol GLB je lokální k origin z manifestu (svět W2 = origin + vrchol, výšky absolutní m n. m.).
// Kreslení v W2: všechny načtené modely jsou sloučené do dvou sítí (lod0 a lod1) se sdílenými materiály ve stylu budov W2 (slunce, obloha, mlha,
// vlastní stínová mapa W2SH_GLSL); který model se kreslí v které LOD, určuje maska uVis[id] ve vertex shaderu (2 draw cally celkem, + stíny).
// lod0 do NEAR m od kamery, dál lod1. GLB se stahuje, když je dlaždice L1 dominanty v pohledu nebo kamera blíž než PRE m.
// Budovy RÚIAN z replaces_ruian se ve workeru vrstev nestaví (W2.vcfg, op 'cfg'); vrstva budov čeká na manifest (W2LM.settled).
// V bitvě kreslí dominanty uvnitř výřezu bitva sama (36-mapa2: sloučená síť lod0, materiál bitvy se stíny a mlhou války), W2 jen ty venku.
// Vypnutí: ?nolm nebo #nolm (vše jako bez modelů; test stateHash s modely a bez nich).
function lmGlb(buf){   // GLB → {lod0:{pos,nrm,col (lineární RGB f32),idx}, lod1:…}
  var dv=new DataView(buf);if(dv.getUint32(0,true)!==0x46546C67)throw new Error('není GLB');
  var jl=dv.getUint32(12,true),js=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,20,jl))),bo=20+jl+8;
  if(dv.getUint32(20+jl+4,true)!==0x004E4942)throw new Error('GLB bez BIN');
  var CT={5126:Float32Array,5121:Uint8Array,5123:Uint16Array,5125:Uint32Array},NC={SCALAR:1,VEC3:3,VEC4:4};
  function acc(i){var a=js.accessors[i],bv=js.bufferViews[a.bufferView],C=CT[a.componentType],nc=NC[a.type];
    if(!C||!nc)throw new Error('nepodporovaný accessor');
    if(bv.byteStride&&bv.byteStride!==nc*C.BYTES_PER_ELEMENT)throw new Error('prokládaný buffer');
    var o=bo+(bv.byteOffset||0)+(a.byteOffset||0);return new C(buf.slice(o,o+a.count*nc*C.BYTES_PER_ELEMENT));}
  var LIN=new Float32Array(256);for(var k=0;k<256;k++){var v=k/255;LIN[k]=v<=.04045?v/12.92:Math.pow((v+.055)/1.055,2.4);}
  var out={};
  (js.nodes||[]).forEach(function(n){
    if((n.name!=='lod0'&&n.name!=='lod1')||n.mesh===undefined)return;
    var p=js.meshes[n.mesh].primitives[0],A=p.attributes,pos=acc(A.POSITION),nrm=acc(A.NORMAL),c=acc(A.COLOR_0),idx=acc(p.indices),nv=pos.length/3,cs=c.length/nv,col=new Float32Array(nv*3);
    if(!(pos instanceof Float32Array)||!(nrm instanceof Float32Array)||!(c instanceof Uint8Array))throw new Error('nečekané typy atributů');
    for(var i=0;i<nv;i++){col[3*i]=LIN[c[cs*i]];col[3*i+1]=LIN[c[cs*i+1]];col[3*i+2]=LIN[c[cs*i+2]];}
    out[n.name]={pos:pos,nrm:nrm,col:col,idx:idx,nv:nv,nt:idx.length/3};
  });
  if(!out.lod0)throw new Error('GLB bez uzlu lod0');
  if(!out.lod1)out.lod1=out.lod0;
  return out;
}
var W2LM=(function(){
  var BASE='data/landmarks/',OFF=/(?:^|[?&#])nolm(?:[=&]|$)/.test(location.search+'&'+location.hash.replace(/^#/,''));
  var NEAR=1500,PRE=6000,PAR=3;
  var ATT={A:'data base © IPR Praha, CC BY 4.0',B:'© přispěvatelé OpenStreetMap, ODbL'};
  var api={off:OFF,man:null,list:[],skip:[],err:null,stats:{loaded:0,fail:0,v0:0,v1:0,tris:0,calls:0}};
  var manP=null,done=OFF,inflight=0,dirty=false,ANC=new THREE.Vector3(),M=[null,null],MAT=[null,null],SHM=[null,null],UV=[null,null],SEL=null,attrKey='';
  var _b=new THREE.Box3(),_ray=new THREE.Raycaster(),_ndc=new THREE.Vector2();
  // ---------- manifest a GLB ----------
  function loadMan(){
    if(OFF)return Promise.resolve(null);
    if(manP)return manP;
    manP=fetch(BASE+'manifest.json').then(function(r){if(!r.ok)throw new Error('manifest HTTP '+r.status);return r.json();}).then(function(m){
      if(!m||m.version!==1||!Array.isArray(m.landmarks))throw new Error('nepodporovaný manifest dominant');
      var sk=[],sx=0,sz=0;
      m.landmarks.forEach(function(d){
        var o=d.origin,b=d.bbox_local;
        if(!Array.isArray(o)||o.length!==3||!o.every(isFinite)||!Array.isArray(b)||typeof d.file!=='string'||!/^[a-z0-9_]+\.glb$/.test(d.file))return;
        var L={i:api.list.length,id:String(d.id),name:String(d.name||d.id),src:d.src==='B'?'B':'A',file:d.file,sha:String(d.sha256||''),o:o,
          bb:[o[0]+b[0][0],o[1]+b[0][1],o[2]+b[0][2],o[0]+b[1][0],o[1]+b[1][1],o[2]+b[1][2]],tile:d.tileL1||[Math.floor(o[0]/1280),Math.floor(o[2]/1280)],
          rep:(d.replaces_ruian||[]).filter(function(k){return typeof k==='number';}),license:String(d.license||''),source:String(d.source||''),attribution:String(d.attribution||ATT[d.src]||''),
          height:+d.height||0,st:0,g:null,p:null};
        api.list.push(L);sx+=o[0];sz+=o[2];L.rep.forEach(function(k){sk.push(k);});
      });
      if(!api.list.length)throw new Error('manifest dominant je prázdný');
      ANC.set(Math.round(sx/api.list.length/100)*100,0,Math.round(sz/api.list.length/100)*100);
      api.man=m;api.skip=sk;W2.vcfg({skip:sk});
      return m;
    }).catch(function(e){api.err=String(e&&e.message||e);console.warn('Dominanty: manifest se nenačetl, budovy zůstanou z RÚIAN:',api.err);return null;})
      .then(function(m){done=true;return m;});
    return manP;
  }
  function load(L){
    if(L.p)return L.p;
    L.st=1;inflight++;
    L.p=fetch(BASE+L.file+(L.sha?'?h='+L.sha.slice(0,12):'')).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.arrayBuffer();}).then(function(buf){
      L.g=lmGlb(buf);L.st=2;api.stats.loaded++;dirty=true;
    }).catch(function(e){L.st=3;api.stats.fail++;console.warn('Dominanty: model',L.id,'se nenačetl:',String(e&&e.message||e));})
      .then(function(){inflight--;return L;});
    return L.p;
  }
  // bitva (36-mapa2): dominanty, jejichž obálka zasahuje do výřezu [x0, z0, x1, z1] (svět), načtené; skip = kódy RÚIAN, které nahrazují. Nikdy neselže.
  function forWindow(x0,z0,x1,z1){
    return loadMan().then(function(){
      var sel=api.list.filter(function(L){return L.bb[0]<x1&&L.bb[3]>x0&&L.bb[2]<z1&&L.bb[5]>z0;});
      return Promise.all(sel.map(load)).then(function(a){var ls=a.filter(function(L){return L.st===2;}),sk=[];ls.forEach(function(L){L.rep.forEach(function(k){sk.push(k);});});return {list:ls,skip:sk};});
    }).catch(function(e){console.warn('Dominanty v bitvě:',String(e&&e.message||e));return {list:[],skip:[]};});
  }
  // ---------- materiály W2 (osvětlení a mlha jako budovy 33, barvy už lineární) ----------
  function mats(){
    if(MAT[0])return;
    var U=W2.uniforms(),n=Math.max(1,api.list.length);
    var VS=['uniform float uVis[LMN];attribute vec3 aLc;attribute float aId;','varying vec3 vW;varying vec3 vN;varying vec3 vC;varying float vDepth;',
      'void main(){vW=vec3(0.0);vN=vec3(0.0,1.0,0.0);vC=vec3(0.0);vDepth=0.0;',
      ' if(uVis[int(aId+0.5)]<0.5){gl_Position=vec4(2.0,2.0,2.0,1.0);return;}',   // model v jiné LOD nebo v bitvě (kreslí ho bitva): mimo ořez
      ' vec4 wp=modelMatrix*vec4(position,1.0);vW=wp.xyz;vN=normal;vC=aLc;',
      ' vec4 mv=modelViewMatrix*vec4(position,1.0);vDepth=-mv.z;gl_Position=projectionMatrix*mv;}'].join('\n');
    var FS=['uniform vec3 uSunD;uniform vec3 uSunC;uniform vec3 uHemiS;uniform vec3 uHemiG;uniform vec3 uFogC;uniform vec2 uFog;',W2SH_GLSL,
      'varying vec3 vW;varying vec3 vN;varying vec3 vC;varying float vDepth;',
      'void main(){vec3 n=normalize(vN);vec3 col=vC;if(abs(n.y)<0.5)col*=0.92;',
      ' float nl=max(dot(n,uSunD),0.0);vec3 irr=uSunC*nl*w2Sh(vW,n,nl)+mix(uHemiG,uHemiS,0.5*n.y+0.5);',
      ' vec3 c=col*irr*0.3183099;c=mix(c,uFogC,smoothstep(uFog.x,uFog.y,vDepth));',
      ' gl_FragColor=vec4(c,1.0);',
      '#include <tonemapping_fragment>',
      '#include <colorspace_fragment>',
      '}'].join('\n');
    for(var l=0;l<2;l++){
      UV[l]={value:new Float32Array(n)};
      MAT[l]=new THREE.ShaderMaterial({uniforms:{uVis:UV[l],uSunD:U.uSunD,uSunC:U.uSunC,uHemiS:U.uHemiS,uHemiG:U.uHemiG,uFogC:U.uFogC,uFog:U.uFog,uShT:U.uShT,uShM:U.uShM,uShP:U.uShP},
        vertexShader:VS,fragmentShader:FS,defines:{LMN:n}});
      SHM[l]=new THREE.ShaderMaterial({uniforms:{uVis:UV[l]},defines:{LMN:n},side:THREE.DoubleSide,
        vertexShader:'uniform float uVis[LMN];attribute float aId;void main(){if(uVis[int(aId+0.5)]<0.5){gl_Position=vec4(2.0,2.0,2.0,1.0);return;}gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
        fragmentShader:'void main(){gl_FragColor=vec4(1.0);}'});
    }
  }
  // sloučená síť jedné LOD ze všech načtených modelů (poloha vůči kotvě ANC, ať float32 nechvěje)
  function geo(lod){
    var ls=api.list.filter(function(L){return L.st===2;}),nv=0,ni=0;
    ls.forEach(function(L){var g=L.g[lod];nv+=g.nv;ni+=g.idx.length;});
    var P=new Float32Array(nv*3),Nn=new Float32Array(nv*3),C=new Float32Array(nv*3),A=new Float32Array(nv),I=new Uint32Array(ni),v0=0,i0=0;
    ls.forEach(function(L){var g=L.g[lod],dx=L.o[0]-ANC.x,dy=L.o[1],dz=L.o[2]-ANC.z,k;
      for(k=0;k<g.nv;k++){P[3*(v0+k)]=g.pos[3*k]+dx;P[3*(v0+k)+1]=g.pos[3*k+1]+dy;P[3*(v0+k)+2]=g.pos[3*k+2]+dz;A[v0+k]=L.i;}
      Nn.set(g.nrm,3*v0);C.set(g.col,3*v0);for(k=0;k<g.idx.length;k++)I[i0+k]=g.idx[k]+v0;v0+=g.nv;i0+=g.idx.length;});
    var gg=new THREE.BufferGeometry();gg.setAttribute('position',new THREE.BufferAttribute(P,3));gg.setAttribute('normal',new THREE.BufferAttribute(Nn,3));
    gg.setAttribute('aLc',new THREE.BufferAttribute(C,3));gg.setAttribute('aId',new THREE.BufferAttribute(A,1));gg.setIndex(new THREE.BufferAttribute(I,1));
    gg.computeBoundingSphere();gg.computeBoundingBox();return gg;
  }
  function rebuild(){
    dirty=false;var S=W2.scene();if(!S||!MAT[0])return;
    for(var l=0;l<2;l++){var g=geo(l?'lod1':'lod0');
      if(!M[l]){M[l]=new THREE.Mesh(g,MAT[l]);M[l].position.copy(ANC);M[l].matrixAutoUpdate=false;M[l].updateMatrix();M[l].frustumCulled=false;M[l].userData.shMat=SHM[l];M[l].visible=false;M[l].name='dominanty_lod'+l;S.add(M[l]);}
      else{M[l].geometry.dispose();M[l].geometry=g;}}
  }
  // ---------- každý snímek (Mapa Prahy i okolí bitvy) ----------
  function dist(p,b){var dx=Math.max(b[0]-p.x,0,p.x-b[3]),dy=Math.max(b[1]-p.y,0,p.y-b[4]),dz=Math.max(b[2]-p.z,0,p.z-b[5]);return Math.sqrt(dx*dx+dy*dy+dz*dz);}
  function frame(){
    if(!api.list.length||!W2.uniforms())return;
    if(!MAT[0])mats();   // až po W2.init (uniformy světla a stínů)
    var p=W2.camPos(),win=W2.batWin(),fr=W2.frustum,n0=0,n1=0,t=0,srcs={},i,L;
    for(i=0;i<api.list.length;i++){L=api.list[i];
      var d=dist(p,L.bb),v0=0,v1=0;
      if(L.st===0&&inflight<PAR){var x0=Math.min(L.tile[0]*1280,L.bb[0]),z0=Math.min(L.tile[1]*1280,L.bb[2]);
        _b.min.set(x0,L.bb[1]-10,z0);_b.max.set(Math.max(L.tile[0]*1280+1280,L.bb[3]),L.bb[4]+10,Math.max(L.tile[1]*1280+1280,L.bb[5]));
        if(d<PRE||fr.intersectsBox(_b))load(L);}
      if(L.st===2&&!(win&&L.bb[0]<win[2]&&L.bb[3]>win[0]&&L.bb[2]<win[3]&&L.bb[5]>win[1])){   // v bitvě kreslí dominanty ve výřezu bitva
        _b.min.set(L.bb[0],L.bb[1],L.bb[2]);_b.max.set(L.bb[3],L.bb[4],L.bb[5]);
        if(fr.intersectsBox(_b)){if(d<NEAR){v0=1;n0++;t+=L.g.lod0.nt;}else{v1=1;n1++;t+=L.g.lod1.nt;}srcs[L.src]=1;}
      }
      UV[0].value[i]=v0;UV[1].value[i]=v1;
    }
    if(dirty)rebuild();
    if(M[0]){M[0].visible=n0>0;M[1].visible=n1>0;if(n0)W2.shCast(M[0]);if(n1)W2.shCast(M[1]);}
    var s=api.stats;s.v0=n0;s.v1=n1;s.tris=t;s.calls=(n0?1:0)+(n1?1:0);
    var k=(srcs.A?'A':'')+(srcs.B?'B':'');
    if(k!==attrKey){attrKey=k;W2.attrX('lm',k?'Dominanty: '+(srcs.A?ATT.A:'')+(k==='AB'?'; ':'')+(srcs.B?ATT.B:''):null);}
  }
  // ---------- výběr (Mapa Prahy): paprsek proti viditelné LOD modelů ----------
  function pick(sx,sy){
    if(!M[0])return null;
    _ndc.set(sx/innerWidth*2-1,-(sy/innerHeight)*2+1);_ray.setFromCamera(_ndc,camera);
    var best=null;
    for(var l=0;l<2;l++){var m=M[l];if(!m.visible)continue;
      var hs=_ray.intersectObject(m,false),ida=m.geometry.attributes.aId;
      for(var j=0;j<hs.length;j++){var id=ida.getX(hs[j].face.a);if(UV[l].value[id]<0.5)continue;if(!best||hs[j].distance<best.dist)best={L:api.list[id],dist:hs[j].distance,point:hs[j].point.clone()};break;}}
    return best;
  }
  function record(L){return {landmark:true,id:L.id,name:L.name,src:L.src,source:L.source,license:L.license,attribution:L.attribution,height:L.height,replaces:L.rep.length};}
  function select(hit){
    if(SEL){if(SEL.line){W2.scene().remove(SEL.line);SEL.line.geometry.dispose();}SEL=null;}
    if(!hit)return null;
    var L=hit.L,r=record(L);
    var bx=new THREE.Box3(new THREE.Vector3(L.bb[0],L.bb[1],L.bb[2]),new THREE.Vector3(L.bb[3],L.bb[4],L.bb[5])),line=new THREE.Box3Helper(bx,0xffd24a);
    line.material.depthTest=false;line.material.transparent=true;line.renderOrder=20;line.frustumCulled=false;W2.scene().add(line);
    SEL={L:L,rec:r,line:line};
    var rows=[['Typ','Dominanta (3D model)'],['Výška','asi '+Math.round(L.height)+' m nad terénem'],['Nahrazuje',L.rep.length?L.rep.length+' budov RÚIAN':'žádnou budovu RÚIAN'],['Zdroj',L.source],['Licence',L.license]];
    var h='<b>'+esc(L.name)+'</b><table>';rows.forEach(function(q){h+='<tr><td>'+esc(q[0])+'</td><td>'+esc(String(q[1]))+'</td></tr>';});
    h+='</table><div class="src">'+esc(L.attribution)+'</div>';
    $('w2infob').innerHTML=h;$('w2info').className='';
    return r;
  }
  api.loadMan=loadMan;api.load=load;api.forWindow=forWindow;api.settled=function(){return done;};api.pick=pick;api.select=select;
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
