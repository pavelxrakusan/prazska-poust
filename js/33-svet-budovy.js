'use strict';
// Pražská poušť (beta2) – jádro hry, část 33-svet-budovy: budovy RÚIAN v režimu „Mapa Prahy“ (vrstva W2 po dlaždicích L1), výběr budovy a panel s údaji.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// Data: data/buildings/manifest.json + L1/{tx}_{tz}.bin (formát PBD1, pipeline/build/buildings.py, popis v data/buildings/README.md).
// Geometrii staví js/workers/vector-worker.js (op 'bld'): extruze půdorysu (i s dvory) od paty po střechu, střecha = minimum rovin podle typu
// (plochá s atikou, sedlová, valbová, stanová, pultová; složitá = plochá v okapu), štíty vzniknou samy (stěna do výšky střechy).
// LOD podle vzdálenosti dlaždice: 2 = plná (fasádní shader FACADE_GLSL ze 40-budovy, atiky, střešní technika, komíny), 1 = zjednodušený blok
// (půdorys DP 0,9 m, bez detailů, jednoduchý materiál), 0 = jen rastr střech v terénu (W2LU_GLSL, přehled 20 m/px). Jedna dlaždice = 1 draw call.
// Barvy jen z hashe kódu budovy (žádné Math.random): paleta podle využití a období (rok dokončení), paneláky (konstrukce stěnové panely) šedé/pastelové.
// Výběr: klik → paprsek proti hranolům budov (stěny + střecha v půlce mezi okapem a hřebenem) v kreslených dlaždicích, nejbližší zásah; panel #w2info.
// střechy z 3D modelu budov IPR Praha (v13.14, data/buildings/ipr, PIR1): manifest jednou, jen mid/high (low ani s window.__noIpr nic nestahuje).
// Slib vrací mapu 'tx_tz' → sha dlaždice, nebo null (bez střech IPR: chybí manifest, low, vypnuto). Geometrii staví vector-worker (bldGeomIpr).
var IPRMP=null;
function iprMan(){
  if(LOWQ||window.__noIpr)return Promise.resolve(null);
  if(!IPRMP)IPRMP=fetch('data/buildings/ipr/manifest.json',{cache:'no-cache'}).then(function(r){return r.ok?r.json():null;}).then(function(m){
    if(!m||m.format!=='PIR1'||!Array.isArray(m.tiles))return null;var o={};m.tiles.forEach(function(t){o[t[0]+'_'+t[1]]=t[4];});return o;}).catch(function(){return null;});
  return IPRMP;
}
function iprUrl(M,tx,tz){var s=M&&!window.__noIpr&&M[tx+'_'+tz];return s?new URL('data/buildings/ipr/L1/'+tx+'_'+tz+'.bin?h='+String(s).slice(0,12),location.href).href:null;}
var W2B=(function(){
  var BASE='data/buildings/',IPRM=null,MAN=null,LAYER=null,MATF=null,MATS=null,SHMAT=null,SEL=null,loading=null;
  var QD={low:{full:0,simple:2600,sh:0},mid:{full:1100,simple:4200,sh:1500},high:{full:1700,simple:7000,sh:2600,bat:2000}}[Q]||{full:1100,simple:4200,sh:1500};QD.bat=QD.bat||(Q==='low'?1000:1600);
  var api={},IPRW={};api.ipr=IPRW;   // počty střech IPR po dlaždicích v plné LOD (ladění, tests/beta2_ipr.py)
  function lev(d){return QD.full&&d<QD.full?2:(d<QD.simple?1:0);}
  function levB(d){return d<QD.bat?1:0;}   // okolí bitvy: jen zjednodušené bloky blízko, dál rastr střech v terénu
  // ---------- materiály ----------
  var VS=['attribute vec4 aCol;','#ifdef W2_FAC','attribute vec4 aF;varying vec4 vF;','#endif',
    'varying vec3 vW;varying vec3 vN;varying vec4 vC;varying float vDepth;',
    'void main(){vec4 wp=modelMatrix*vec4(position,1.0);vW=wp.xyz;vN=normal;vC=aCol;',
    '#ifdef W2_FAC','vF=aF;','#endif',
    'vec4 mv=modelViewMatrix*vec4(position,1.0);vDepth=-mv.z;gl_Position=projectionMatrix*mv;}'].join('\n');
  function fs(){return ['uniform vec3 uSunD;uniform vec3 uSunC;uniform vec3 uHemiS;uniform vec3 uHemiG;uniform vec3 uFogC;uniform vec2 uFog;',W2SH_GLSL,W2CUT_GLSL,
    '#ifdef W2_FAC',FACADE_GLSL,FACTEX_GLSL,'uniform float uNight;varying vec4 vF;','#endif',
    'varying vec3 vW;varying vec3 vN;varying vec4 vC;varying float vDepth;',
    'void main(){W2CUT(vW.xz)',
    ' vec3 base=pow(vC.rgb,vec3(2.2));int code=int(vC.a*255.0+0.5);int fc=code>>5;int s5=code&31;float sd=float(s5&3)/4.0;',   // třída 3 b (1-4 stěna, 5-7 střecha) | varianta budovy 3 b | varianta stěny 2 b
    ' vec3 n=normalize(vN);vec3 col=base;vec3 emi=vec3(0.0);',
    '#ifdef W2_FAC',
    // textura fasády/střechy (světové metry, B1), okna procedurálně, noční okna podle bytu a patra (seed budovy z výšky paty)
    ' float vab=vW.y-vF.w;vec3 tC=fSurf(base,vW,n,fc,s5);',
    ' if(fc>=5){col=tC;}else if(fc>0){float lt=0.0;fWp=vW;col=fFacade(tC,vF.xy,vF.z-vW.y,vab,fc,s5,lt);emi=fNight(floor(vF.xy),fract(floor(vF.w*10.0+0.5)*0.0618),fc)*lt*uNight*0.9;}',
    ' {float aoF=mix(0.5,1.0,smoothstep(0.0,3.5,vab));col*=mix(aoF,max(aoF,0.85),fSand);}',   // písek u paty (fFacade fSand) bez kontaktního AO
    '#else',
    ' if(abs(n.y)<0.5)col*=0.84;',   // průměr fasády (okna) jako u plné LOD, ať přechod LOD neproblikne jasem
    '#endif',
    ' float nl=max(dot(n,uSunD),0.0);vec3 irr=uSunC*nl*w2Sh(vW,n,nl)+mix(uHemiG,uHemiS,0.5*n.y+0.5);',
    ' vec3 c=col*irr*0.3183099+emi;c=w2FogH(c,uFogC,vW.y,vDepth);c=mix(c,uFogC,smoothstep(uFog.x,uFog.y,vDepth));',
    ' gl_FragColor=vec4(c,1.0);',
    '#include <tonemapping_fragment>',
    '#include <colorspace_fragment>',
    '}'].join('\n');}
  function mats(){
    if(MATF)return;
    var U=W2.uniforms(),u={uSunD:U.uSunD,uSunC:U.uSunC,uHemiS:U.uHemiS,uHemiG:U.uHemiG,uFogC:U.uFogC,uFog:U.uFog,uFogHK:U.uFogHK,uCloud:U.uCloud,uShT:U.uShT,uShM:U.uShM,uShP:U.uShP,uCut:U.uCut};
    if(!LOWQ)facUniforms(u);   // uniformy fasád (40-budovy-prostredi), sdílené s bitvou
    MATF=new THREE.ShaderMaterial({uniforms:u,vertexShader:VS,fragmentShader:fs(),defines:{W2_FAC:''}});
    if(!LOWQ)MATF.onBeforeRender=function(){litKNow();};
    MATS=new THREE.ShaderMaterial({uniforms:u,vertexShader:VS,fragmentShader:fs()});
    SHMAT=new THREE.ShaderMaterial({vertexShader:'void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}',fragmentShader:'void main(){gl_FragColor=vec4(1.0);}',side:THREE.DoubleSide});
    api.shMat=SHMAT;
  }
  function mkGeo(g){
    var geo=new THREE.BufferGeometry();
    geo.setAttribute('position',new THREE.BufferAttribute(g.pos,3));geo.setAttribute('normal',new THREE.BufferAttribute(g.nrm,3,true));
    geo.setAttribute('aCol',new THREE.BufferAttribute(g.col,4,true));if(g.fac)geo.setAttribute('aF',new THREE.BufferAttribute(g.fac,4));
    geo.setIndex(new THREE.BufferAttribute(g.idx,1));geo.boundingSphere=new THREE.Sphere(new THREE.Vector3(640,300,640),1500);
    geo.userData.tris=g.idx.length/3;geo.userData.bytes=g.pos.byteLength+g.nrm.byteLength+g.col.byteLength+(g.fac?g.fac.byteLength:0)+g.idx.byteLength;
    return geo;
  }
  function mkMesh(t,geo,mat){var m=new THREE.Mesh(geo,mat);m.position.set(t.x0,0,t.z0);m.matrixAutoUpdate=false;m.updateMatrix();m.frustumCulled=false;m.visible=false;m.userData.shMat=SHMAT;W2.scene().add(m);return m;}
  // ---------- vrstva ----------
  function setup(){
    if(loading)return loading;
    loading=Promise.all([fetch(BASE+'manifest.json').then(function(r){if(!r.ok)throw new Error('manifest HTTP '+r.status);return r.json();}),iprMan()]).then(function(mm){
      var m=mm[0];IPRM=mm[1];
      if(m.format!=='PBD1'||m.version!==1)throw new Error('nepodporovaný manifest budov');
      MAN=m;var tiles={};m.tiles.forEach(function(t){tiles[t[0]+'_'+t[1]]={n:t[2],bytes:t[3],sha:t[4]};});
      mats();
      LAYER=W2.addLayer({id:'budovy',tiles:tiles,share:.55,ymax:120,margin:60,pre:600,w:1,attr:'Budovy: RÚIAN © ČÚZK, CC BY 4.0; výšky budov data base © IPR Praha, CC BY 4.0 (odvozeno); střechy v centru data base © IPR Praha, 3D model budov',
        lev:lev,levB:levB,ready:function(t,lv){return typeof W2LM==='undefined'||W2LM.tileReady(t,lv);},   // dlaždice LOD ≥ 1 až po dominantách, které do ní zasahují (worker musí znát jejich nahrazené budovy; 35 je načte přednostně)
        msg:function(t,l){return {op:'bld',lev:l,url:new URL(BASE+'L1/'+t.tx+'_'+t.tz+'.bin?h='+String(t.meta.sha).slice(0,12),location.href).href,q:Q,nofac2:!!window.__noFacade2,ipr:l>=2?iprUrl(IPRM,t.tx,t.tz):null};},
        result:result,show:show,drop:drop});
      api.layer=LAYER;return LAYER;
    }).catch(function(e){console.warn('W2 budovy: vrstva se nenačetla:',String(e&&e.message||e));loading=null;});
    return loading;
  }
  function result(t,m,l){
    W2.lu.put('ub',t.tx,t.tz,m.ov);
    if(l<1||(!m.g1&&!m.g2)){if(!t.o)return 0;return t.mem;}
    var o=t.o;if(o)disposeMeshes(o);
    if(m.ipr)IPRW[t.tx+'_'+t.tz]=m.ipr;else delete IPRW[t.tx+'_'+t.tz];
    o=t.o={n:m.n,rec:m.rec,tel:m.tel,xy:m.xy,bb:m.bb,ringLen:m.ringLen,ringEnd:m.ringEnd,skip:m.skip||null,ms:null,mf:null};   // skip: budovy nahrazené dominantou (nekreslí se, nevybírají)
    var mem=m.xy.byteLength+m.bb.byteLength+m.n*80;
    if(m.g1){o.ms=mkMesh(t,mkGeo(m.g1),MATS);mem+=o.ms.geometry.userData.bytes;}
    if(m.g2){o.mf=mkMesh(t,mkGeo(m.g2),MATF);mem+=o.mf.geometry.userData.bytes;}
    return mem;
  }
  function disposeMeshes(o){[o.ms,o.mf].forEach(function(m){if(m){W2.scene().remove(m);m.geometry.dispose();}});o.ms=o.mf=null;}
  function show(t,sl){
    var o=t.o;W2.lu.bld(t.tx,t.tz,!!o&&sl>=1);
    if(!o)return;
    var f=sl>=2&&o.mf?o.mf:null,s=!f&&sl>=1?o.ms||o.mf:null;
    if(o.mf)o.mf.visible=o.mf===f||o.mf===s;if(o.ms)o.ms.visible=o.ms===s;
    var v=f||s;if(v){LAYER.calls++;LAYER.tris+=v.geometry.userData.tris;if(t.d<QD.sh)W2.shCast(v);}
  }
  function drop(t){if(t.o)disposeMeshes(t.o);if(SEL&&SEL.t===t)select(null);}
  // ---------- výběr ----------
  var _ray=new THREE.Raycaster(),_ndc=new THREE.Vector2();
  function ringsOf(o,i){var R=o.rec,s=R.ring_start[i],out=[];for(var k=0;k<R.ring_count[i];k++)out.push([o.ringEnd[s+k],o.ringEnd[s+k+1]]);return out;}
  function hgt(o,i){var R=o.rec,F=150+R.foot[i]*.1;return {F:F,E:F+R.eave[i]*.1,R:F+R.ridge[i]*.1};}
  function inPoly(o,rs,x,z){var xy=o.xy,ins=false;for(var q=0;q<rs.length;q++){var a=rs[q][0],b=rs[q][1];for(var i=a,j=b-1;i<b;j=i++){var xi=xy[2*i],zi=xy[2*i+1],xj=xy[2*j],zj=xy[2*j+1];if((zi>z)!==(zj>z)&&x<(xj-xi)*(z-zi)/(zj-zi)+xi)ins=!ins;}}return ins;}
  // paprsek (lokálně k dlaždici) proti hranolu budovy: stěny od paty do střechy a vodorovná střecha (plochá v okapu, šikmá v půlce)
  function hitB(o,i,ox,oy,oz,dx,dy,dz){
    var h=hgt(o,i),sl=o.rec.roof[i]>=1&&o.rec.roof[i]<=4,top=sl?(h.E+h.R)/2:h.E,rs=ringsOf(o,i),best=1e18,xy=o.xy;
    if(Math.abs(dy)>1e-9){var t=(top-oy)/dy;if(t>0&&inPoly(o,rs,ox+dx*t,oz+dz*t))best=t;}
    for(var q=0;q<rs.length;q++){var a=rs[q][0],b=rs[q][1];
      for(var k=a,j=b-1;k<b;j=k++){var x0=xy[2*j],z0=xy[2*j+1],ex=xy[2*k]-x0,ez=xy[2*k+1]-z0,den=dx*ez-dz*ex;if(Math.abs(den)<1e-12)continue;
        var tt=((x0-ox)*ez-(z0-oz)*ex)/den,s=((x0-ox)*dz-(z0-oz)*dx)/den;if(tt<=0||tt>=best||s<0||s>1)continue;var y=oy+dy*tt;if(y>=h.F-1.2&&y<=top)best=tt;}}
    return best;
  }
  function pick(sx,sy){
    if(!LAYER)return null;
    _ndc.set(sx/innerWidth*2-1,-(sy/innerHeight)*2+1);_ray.setFromCamera(_ndc,camera);
    var O=_ray.ray.origin,D=_ray.ray.direction,best=null,bt=1e18;
    for(var k in LAYER.T){var t=LAYER.T[k],o=t.o;if(!o||t.sl<1)continue;
      var ox=O.x-t.x0,oy=O.y,oz=O.z-t.z0,bb=o.bb,ix=1/D.x,iy=1/D.y,iz=1/D.z;
      for(var i=0;i<o.n;i++){var b=6*i;if(o.skip&&o.skip[i])continue;
        var t1=(bb[b]-ox)*ix,t2=(bb[b+2]-ox)*ix,tn=Math.min(t1,t2),tf=Math.max(t1,t2);
        t1=(bb[b+4]-oy)*iy;t2=(bb[b+5]-oy)*iy;tn=Math.max(tn,Math.min(t1,t2));tf=Math.min(tf,Math.max(t1,t2));
        t1=(bb[b+1]-oz)*iz;t2=(bb[b+3]-oz)*iz;tn=Math.max(tn,Math.min(t1,t2));tf=Math.min(tf,Math.max(t1,t2));
        if(tf<Math.max(tn,0)||tn>=bt)continue;
        var th=hitB(o,i,ox,oy,oz,D.x,D.y,D.z);if(th<bt){bt=th;best={t:t,i:i,dist:th};}}
    }
    return best;
  }
  // ---------- panel s údaji ----------
  function cl1(name,v){var c=MAN&&MAN.codelists[name];return c&&c[String(v)]||null;}
  function num(v,d){return (Math.round(v*Math.pow(10,d||0))/Math.pow(10,d||0)).toLocaleString('cs-CZ');}
  function record(t,i){
    var o=t.o,R=o.rec,h=hgt(o,i),kon=R.konstrukce[i];
    return {tile:[t.tx,t.tz],index:i,kod:R.kod[i],iskn:R.iskn[i],tel:o.tel[i],typ_so:R.typ_so[i],vyuziti:R.vyuziti[i],podlazi:R.podlazi[i],konstrukce:kon,panel:kon===4||kon===41||kon===43,
      rok:R.rok[i],byty:R.byty[i]===65535?null:R.byty[i],vytah:R.vytah[i],zastavena:R.zastavena[i],area:R.area[i],foot:Math.round(h.F*10)/10,
      eave:R.eave[i]/10,ridge:R.ridge[i]/10,roof:R.roof[i],slope:R.slope[i],hsrc:R.hsrc[i],flags:R.flags[i],fit_rms:R.fit_rms[i]};
  }
  function panel(r){
    var tp=r.typ_so===1?'č. p.':r.typ_so===2?'č. ev.':'číslo',rows=[
      ['Číslo domovní',r.tel?tp+' '+r.tel:'bez čísla'],['Nadzemní podlaží',r.podlazi||'neuvedeno'],
      ['Panelový dům',r.panel?'ano':'ne'],['Konstrukce',cl1('konstrukce',r.konstrukce)||'neuvedeno'],['Rok dokončení',r.rok||'neuvedeno'],
      ['Počet bytů',r.byty===null?'neuvedeno':r.byty],['Výtah',cl1('vytah',r.vytah)||'neuvedeno'],
      ['Zastavěná plocha',r.zastavena?num(r.zastavena)+' m²':'neuvedeno (půdorys '+num(r.area)+' m²)'],
      ['Výška okapu',num(r.eave,1)+' m nad patou'],['Výška hřebene',num(r.ridge,1)+' m (pata '+num(r.foot,1)+' m n. m.)'],
      ['Střecha',(cl1('roof',r.roof)||'?')+(r.slope?', sklon '+r.slope+'°':'')],['Zdroj výšky',cl1('hsrc',r.hsrc)||'?'],['Kód RÚIAN',r.kod]];
    var h=inspHTML({ic:'house',name:cl1('vyuziti',r.vyuziti)||'Budova (využití neuvedeno)',type:'budova z RÚIAN',rows:rows,src:'RÚIAN © ČÚZK, CC BY 4.0; výšky data base © IPR Praha, CC BY 4.0, odvozeno; DMR 5G © ČÚZK'});
    $('w2infob').innerHTML=h;$('w2info').className='';
  }
  var OUTMAT=null;
  function outline(t,i){
    var o=t.o,h=hgt(o,i),rs=ringsOf(o,i),p=[],xy=o.xy;
    for(var q=0;q<rs.length;q++){var a=rs[q][0],b=rs[q][1];for(var k=a,j=b-1;k<b;j=k++){
      var x0=xy[2*j],z0=xy[2*j+1],x1=xy[2*k],z1=xy[2*k+1];
      p.push(x0,h.F,z0,x1,h.F,z1, x0,h.E,z0,x1,h.E,z1, x1,h.F,z1,x1,h.E,z1);}}
    if(!OUTMAT)OUTMAT=new THREE.LineBasicMaterial({color:0xffd24a,depthTest:false,transparent:true,opacity:.95});
    var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));
    var m=new THREE.LineSegments(g,OUTMAT);m.position.set(t.x0,0,t.z0);m.renderOrder=20;m.frustumCulled=false;W2.scene().add(m);return m;
  }
  function select(hit){
    if(SEL){W2.scene().remove(SEL.line);SEL.line.geometry.dispose();SEL=null;}
    if(!hit){$('w2info').className='hide';return null;}
    var r=record(hit.t,hit.i);SEL={t:hit.t,i:hit.i,line:outline(hit.t,hit.i),rec:r};panel(r);return r;
  }
  api.pickAt=function(sx,sy){   // bližší zásah vyhrává: budova RÚIAN, nebo model dominanty (35-svet-dominanty, vlastní panel)
    var h=pick(sx,sy),l=typeof W2LM!=='undefined'?W2LM.pick(sx,sy):null;
    if(l&&(!h||l.dist<h.dist)){select(null);return W2LM.select(l);}
    if(typeof W2LM!=='undefined')W2LM.select(null);return select(h);};
  api.selected=function(){return SEL?SEL.rec:null;};
  api.matSimple=function(){mats();return MATS;};api.setup=setup;api.lev=lev;api.QD=QD;api.select=select;
  // klik bez tažení = výběr (tažení posouvá kameru v 32-svet)
  var dn=null;
  cv.addEventListener('pointerdown',function(e){if(W2.on&&e.button===0)dn={x:e.clientX,y:e.clientY,t:performance.now(),id:e.pointerId};});
  cv.addEventListener('pointerup',function(e){if(!W2.on||!dn||e.pointerId!==dn.id)return;var q=dn;dn=null;
    if(Math.hypot(e.clientX-q.x,e.clientY-q.y)<6&&performance.now()-q.t<600)api.pickAt(e.clientX,e.clientY);});
  $('w2infox').addEventListener('click',function(){select(null);});
  W2.hooks.enter.push(function(){setup();});W2.hooks.battle.push(function(){setup();});
  W2.hooks.exit.push(function(){select(null);});
  return api;
})();
window.__w2b=W2B;
window.__ppLoaded.push('33-svet-budovy');
