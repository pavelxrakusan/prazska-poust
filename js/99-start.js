'use strict';
// Pražská poušť (beta) – jádro hry, část 99-start: předehřátí, init(data), výšky budov z IPR, načtení mapy a start.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ---------- předehřátí: modely a shadery před bitvou (výkon, vlna 2) ----------
// assetsWait: „Začít bitvu“ (a automatický start po přenačtení) se povolí, až jsou modely jednotek a prostředí načtené, nejdéle ale po ASSETWAIT ms
// (pak jako dřív: modely se dosadí za běhu). warmUp jednou vykreslí (normální cestou, se stíny a postprocessingem, takže vzniknou přesně ty varianty
// programů, které hra použije) drobné vzorky všeho, co se v boji objeví poprvé: instancované a skinned jednotky, střely, rázové vlny, značky, rakety,
// vraky, velitel, déšť a povodeň. Vzorky jsou zmenšené na milimetry a hned zmizí; materiály zůstávají (sdílené), takže programy se už neuvolní.
// ---------- ukazatel průběhu načítání (jen vzhled menu, nic z toho se nedotýká simulace) ----------
// loadProg(podíl 0..1, text): pruh pod nabídkou (#lbar), text v #mstat a na tlačítku Začít bitvu. Podíl nikdy neklesá. Etapy: kód 0–8 %, stahování mapy
// 8–50 %, příprava mapy 55–60 %, modely 60–93 %, překlad shaderů 95 %, hotovo. paintThen nechá prohlížeč nejdřív vykreslit nový text (init a warmUp
// blokují vlákno na vteřiny), a když je karta na pozadí a rAF neběží, spustí se po 150 ms stejně.
var LPROG=0,LPT=0;
function loadProg(f,t,force){
  if(MREADY)return;var now=performance.now();if(!force&&now-LPT<60)return;LPT=now;
  if(f>LPROG)LPROG=f;
  var b=$('lbar');if(b){b.classList.remove('ind');b.firstChild.style.width=Math.round(LPROG*100)+'%';b.setAttribute('aria-valuenow',Math.round(LPROG*100));}
  var md=$('modal');if(md)md.style.setProperty('--lp',LPROG);   // vrstevnice v pozadí menu sílí s načítáním
  $('go').textContent=t+'… '+Math.round(LPROG*100)+' %';menuBtns();
}
function paintThen(fn){var d=false;function go(){if(d)return;d=true;fn();}requestAnimationFrame(function(){setTimeout(go,0);});setTimeout(go,150);}
function loadNote(){msg('Hra se ještě načítá ('+Math.round(LPROG*100)+' %), chvilku strpení.',2200);}
function loadDone(){var b=$('lbar');if(b)b.classList.add('off');var md=$('modal');if(md)md.style.setProperty('--lp',1);}
var ASSETWAIT=8000,ASSETMAX=120000,WARMNEED=false;   // ASSETMAX: horní mez kontroly v assetsWait
function warmPending(){if(WARMNEED&&assetsDone()){WARMNEED=false;try{warmUp();}catch(err){console.warn('Předehřátí shaderů selhalo:',err&&err.message);}}}   // volá newGame (start bitvy)
// afterModels(fn): spustí fn, až jsou modely jednotek a prostředí načtené (nebo selhaly), nejpozději po 20 s. Pro stahování, které start bitvy nepotřebuje.
function afterModels(fn){var t0=performance.now();(function chk(){if(assetsDone()||performance.now()-t0>20000){fn();return;}setTimeout(chk,150);})();}
function assetsFrac(){var L=[window.__unitGlb,window.__envGlb],k,i,n=0,d=0;for(i=0;i<L.length;i++)for(k in L[i]){n++;if(L[i][k]!=='loading')d++;}return n?d/n:1;}
function assetsDone(){var L=[window.__unitGlb,window.__envGlb],k,i;for(i=0;i<L.length;i++)for(k in L[i])if(L[i][k]==='loading')return false;return true;}
function assetsWait(cb,ms){
  var t0=performance.now(),fired=false;
  function go(){fired=true;loadProg(.95,'Překládám shadery',true);paintThen(function(){try{warmUp();}catch(err){console.warn('Předehřátí shaderů selhalo:',err&&err.message);}if(assetsDone())WARMNEED=false;cb();});}   // warmUp i start menu až po vykreslení textu
  if(!(ms>0)){cb();fired=true;}
  setTimeout(function chk(){
    var done=assetsDone(),el=performance.now()-t0;
    if(!fired&&!done)loadProg(.6+.33*assetsFrac(),'Načítám modely');
    if(!fired&&(done||el>ms))go();
    else if(fired&&done){WARMNEED=true;return;}   // modely dorazily po limitu (nebo MP bez čekání): dohřeje se na začátku příští bitvy (newGame), ne hned (synchronní kompilace uprostřed menu nebo boje = zásek)
    if(!done&&el>ASSETMAX){WARMNEED=true;console.warn('Modely se nenačetly do '+ASSETMAX/1000+' s, kontrola končí (dosadí se, až dorazí).');return;}   // něco visí (síť): časovač končí; stavy se nepřepisují na fail (pozdní model se dál dosadí, warmPending ho dohřeje v newGame, jen když je vše hotové)
    if(!done)setTimeout(chk,100);
  },0);   // první kontrola až po init (initPost): předehřátí musí jít přes composer
}
var WARMKEEP=[];   // materiály vzorku velitele z posledního warmUp: drží programy hvězdy a prstence (bez nich by je dispose uvolnil), při dalším warmUp se nahradí
function warmUp(){
  if(!renderer||!camera||!scene)return;
  var G=new THREE.Group(),geo=new THREE.BoxGeometry(1,1,1),lg=new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0,0,0),new THREE.Vector3(0,1,0)]),f0=fx.length,tmp=[],hd=null,sk=null,i;
  try{
    var mesh=function(m,cast){if(!m)return;var o=new THREE.Mesh(geo,m);o.castShadow=o.receiveShadow=!!cast;G.add(o);};
    mesh(UMAT,true);mesh(GMAT);mesh(WRECKM,true);mesh(HOLOMAT);mesh(SHOTM.arty);mesh(SHOTM.std);if(worm.ring)mesh(worm.ring.material);
    [UMAT,GMAT,WRECKM,SHOTM.arty].forEach(function(m){var im=new THREE.InstancedMesh(geo,m,1);im.castShadow=im.receiveShadow=m===UMAT||m===WRECKM;   // instancované varianty: jednotky, majáky, vraky, střely
     im.setMatrixAt(0,new THREE.Matrix4());G.add(im);tmp.push(im);});
    G.add(new THREE.Line(lg,beamMat[0]));
    if(!RAIN)rainInit();G.add(new THREE.LineSegments(lg,RAIN.material));
    if(!FLOODM)floodFrame(0);if(FLOODM)mesh(FLOODM.material,true);
    var MR=missileRes();G.add(missileMesh(true),missileMesh(false));G.add(new THREE.Mesh(MR.ring[0],MR.mr));
    hd=new THREE.Group();heroDeco({mesh:hd});hd.scale.setScalar(1);hd.children.forEach(function(c){c.scale.multiplyScalar(1e-3);});G.add(hd);
    if(UGT.soldier&&UGT.soldier.skin&&UGSU){sk=ugSkinModel('soldier',0);G.add(sk);}
    ['soldier','rocket'].forEach(function(t){var V=vatOf(t);if(!V||t!=='soldier')return;   // VAT: předpéct snímky pěchoty z DEF a přeložit program (sdílený všemi typy)
      var s=UGC[t+'_0_'],g=new THREE.BufferGeometry();if(!s)return;g.setAttribute('position',s.attributes.position);g.setAttribute('normal',s.attributes.normal);g.setAttribute('color',s.attributes.color);g.setIndex(s.index);
      g.setAttribute('aVat',new THREE.InstancedBufferAttribute(new Float32Array(3),3));var im=new THREE.InstancedMesh(g,V.mat,1);im.customDepthMaterial=V.dm;im.castShadow=im.receiveShadow=true;im.setMatrixAt(0,new THREE.Matrix4());G.add(im);tmp.push(im);});
    shockwave(cam.x,cam.z,1);marker(cam.x,cam.z,0x3de6d3);ringFx(cam.x,cam.z,1,0xffc94a);
    for(i=f0;i<fx.length;i++)fx[i].o.scale.setScalar(1e-3);
    G.scale.setScalar(1e-3);G.position.set(cam.x,H(cam.x,cam.z)+2,cam.z);
    G.traverse(function(o){o.frustumCulled=false;});scene.add(G);
    var p0=renderer.info.programs?renderer.info.programs.length:-1;
    renderFrame();
    window.__warm={programs:renderer.info.programs?renderer.info.programs.length:-1,added:renderer.info.programs?renderer.info.programs.length-p0:-1};
  }finally{   // úklid i po výjimce: vzorky nesmí zůstat ve scéně ani v fx
    scene.remove(G);
    for(i=fx.length-1;i>=f0;i--){fxEnd(fx[i].o);fx.splice(i,1);}
    if(hd){var keep=[];hd.children.forEach(function(c){if(c.geometry)c.geometry.dispose();if(c.material)keep.push(c.material);});   // textura hvězdy (HSTAR) je sdílená, neuvolňuje se
      WARMKEEP.forEach(function(m){m.dispose();});WARMKEEP=keep;}
    if(sk)ugFree(sk);tmp.forEach(function(im){im.dispose();});geo.dispose();lg.dispose();
  }
}
function init(data){
  readBoot();
  var w0=BOOT.win||[0,0,2000];data=cropMap(data,w0[0],w0[1],w0[2]||2000);
  TEX=LOWQ?2048:(data.half>2000?6144:4096);
  MAPD=data;HALF=data.half;G=data.grid;NG=data.n;
  decodeHeights();carveWater();fogInit();decalInit();
  buildGroundCanvas();buildTerrainMesh();buildWater();carsInit();
  buildNav();NAV0=NAV.slice();NAVF0=NAVF.slice();
  var nb=buildBuildings(),nt=buildTrees();treeLodInit();
  sectorInit();lampsInit();landmarksInit();zonInit();garInit();brgInit();rdBuild();metInit();fldInit();TRK.mesh.material.uniforms.fogTex.value=fogTex;TRK.mesh.material.uniforms.fogHalf.value=HALF;
  buildMiniBg();
  if(MAPD.v2)m2Surround();   // okolí výřezu (W2) se dočítá na pozadí, bitva na něm nezávisí
  if(BOOT.camp!=null&&CAMP){CAMPI=+BOOT.camp;menuFac=CAMP.fac;}
  if(typeof BOOT.mis2==='string'&&misDef(BOOT.mis2)&&sameWin(misWin(misDef(BOOT.mis2)))){MISSEL=misDef(BOOT.mis2);CAMPI=-1;C2RUN=BOOT.c2===1&&!!CAMP2&&camp2Ids().indexOf(BOOT.mis2)>=0;if(C2RUN)menuFac=CAMP2.fac;}   // jiný výsek než mise: ignorovat   // mise ze stavebnice po přenačtení výseku
  newGame();refreshPanel();
  if(BOOT.ws&&$('win'))$('win').value=BOOT.ws;
  if(BOOT.mis!=null)$('mis').value=BOOT.mis;if(BOOT.nen&&$('nen'))$('nen').value=BOOT.nen;
  if(BOOT.diff){diff=BOOT.diff;document.querySelectorAll('[data-df]').forEach(function(q){q.className='tb'+(q.dataset.df===diff?' on':'');});}
  if(BOOT.fac){menuFac=BOOT.fac;document.querySelectorAll('[data-fc]').forEach(function(q){q.className='fc'+(q.dataset.fc===menuFac?' on':'');});}
  try{history.replaceState(null,'',location.pathname+location.search+(W2.on?'#mapa':''));}catch(_){}
  // bitva jde spustit až po načtení modelů jednotek a prostředí (nejvýš ASSETWAIT ms, pak jako dřív) a po předehřátí shaderů (warmUp): první boj nic nekompiluje
  var boot=BOOT;$('go').textContent='Načítám modely…';
  assetsWait(function(){
    MREADY=true;loadDone();$('go').disabled=false;$('go').textContent='Spustit bitvu';if(state==='menu'&&!boot.auto&&!boot.load)mtab(MTAB);
    if(boot.load&&!MP.on){setTimeout(function(){if(loadGame(boot.load)){state='play';hideMenu();}},50);}
    else if(boot.auto&&!MP.on){setTimeout(function(){STGP=boot.stg?STRG.btBoot(boot.stg):null;newGame();state='play';hideMenu();if(boot.stg&&!STGB)msg('Bitva z tažení: parametry nesedí s uloženým tažením, spuštěna běžná bitva.',7000);},50);}
  },MP.on?0:ASSETWAIT);
  if(MP.on){hideMenu();setTimeout(mpBoot,0);}
  window.__stats={tris:nb,trees:nt};
  initPost();setPost(postOn);
  requestAnimationFrame(frame);
}
// ---------- výšky budov z IPR (fáze 5) ----------
// assets/map/heights.json (CC BY 4.0, IPR Praha) je vázaný na pořadí budov v map.json (hlavička: počet a sha256). Načítá se souběžně s mapou, čeká se na něj nejvýš HGT_WAIT ms.
// Chybí-li, má jiný počet budov nebo se nestihne, zůstává dnešní odhad výšky. U odlehlých hodnot se výška IPR nepoužije (viz hgtApply).
var HGT_WAIT=MPP?30000:3000;   // v multiplayeru jsou výšky povinné (ovlivňují HP budov), čeká se déle
function hgtLoad(){   // vrací Promise, která se vždy splní: JSON, nebo null
  var t0=performance.now();
  return (window.__ppPre&&window.__ppPre.hgt||fetch('./assets/map/heights.json',{priority:'high'})).then(function(r){if(!r.ok)throw new Error(r.status);return r.json();}).then(function(v){v.__ms=Math.round(performance.now()-t0);return v;})
    .catch(function(e){window.__heights={ok:false,why:String(e&&e.message)};console.warn('Výšky budov se nenačetly, zůstává odhad:',e&&e.message);return null;});
}
function hgtWait(hp){   // po dokončení mapy se na výšky čeká nejvýš HGT_WAIT ms
  var tmo=new Promise(function(ok){setTimeout(function(){ok('timeout');},HGT_WAIT);});
  return Promise.race([hp,tmo]).then(function(v){if(v==='timeout'){window.__heights={ok:false,why:'timeout'};console.warn('Výšky budov se nestihly načíst, zůstává odhad.');return null;}return v;});
}
// Přepíše b[1] (výška) tam, kde IPR dává výšku > 0 a rozumnou hodnotu; b[3]=1 značí výšku z IPR (šikmé střechy mají v IPR výšku blízko hřebene).
function hgtApply(d,hd){
  if(!hd)return;
  if(hd.v!==1||!Array.isArray(hd.h)||hd.count!==d.b.length||hd.h.length!==d.b.length||!(hd.unit_m>0)){window.__heights={ok:false,why:'nesedí hlavička'};console.warn('heights.json neodpovídá map.json, zůstává odhad.');return;}
  var st={ok:true,n:d.b.length,used:0,none:0,outl:0,min:1e9,max:0,ms:hd.__ms,sha:typeof hd.map_sha256==='string'?hd.map_sha256.slice(0,64):''};
  for(var i=0;i<d.b.length;i++){
    var b=d.b[i],v=hd.h[i]*hd.unit_m,est=b[1];
    if(!(v>0)||!isFinite(v)){st.none++;continue;}
    if(Math.abs(v-est)>20&&(v>3*est||est>3*v)){st.outl++;continue;}   // IPR se liší > 3x a > 20 m (komín, jeřáb, most nad budovou): ber odhad
    v=Math.max(2.5,Math.min(100,v));
    b[1]=Math.round(v*10)/10;b[3]=1;st.used++;if(v<st.min)st.min=v;if(v>st.max)st.max=v;
  }
  window.__heights=st;
}
var hgtP=MAP2.on?null:hgtLoad();   // v beta2 jsou výšky v datech budov (RÚIAN + IPR), heights.json jen pro starou mapu
// mapa se začala stahovat už v hlavičce stránky (window.__ppPre, index.html); čte se po částech kvůli ukazateli průběhu (MAPRAW = velikost po rozbalení, jen odhad pro procenta)
var MAPRAW=3560000;
function mapFetch(){
  return (window.__ppPre&&window.__ppPre.map||fetch('./map.json',{priority:'high'})).then(function(r){
    if(!r.ok)throw new Error(r.status);
    if(!r.body||!r.body.getReader||typeof TextDecoder==='undefined')return r.json().then(function(d){if(window.__ppGateOpen)window.__ppGateOpen();return d;});
    var rd=r.body.getReader(),ch=[],n=0;
    return (function pump(){return rd.read().then(function(x){
      if(x.done){if(window.__ppGateOpen)window.__ppGateOpen();var all=new Uint8Array(n),o=0,q;for(q=0;q<ch.length;q++){all.set(ch[q],o);o+=ch[q].length;}return JSON.parse(new TextDecoder().decode(all));}
      ch.push(x.value);n+=x.value.length;loadProg(.08+.42*Math.min(1,n/MAPRAW),'Stahuji mapu');return pump();});})();
  });
}
loadProg(.08,'Načítám mapu',true);
// beta2: výřez z nových dat (36-mapa2, střed z #boot win, jinak domácí); když data chybí, stará mapa jako dřív (#legacy)
function mapLegacy(){return mapFetch().then(function(d){loadProg(.5,'Načítám výšky budov',true);return hgtWait(hgtP).then(function(hd){hgtApply(d,hd);return d;});});}
function mapStart(){
  if(!MAP2.on)return mapLegacy();
  readBoot();var bw=BOOT.win;if(!(Array.isArray(bw)&&bw.length===3&&bw.every(function(v){return typeof v==='number'&&isFinite(v);})))bw=null;
  var bm=typeof BOOT.mis2==='string'?misDef(BOOT.mis2):null;if(bm&&bm.win)bw=misWin(bm);   // mise ze stavebnice určuje výsek sama (#boot může nést výsek ve starých souřadnicích)
  loadProg(.2,'Stavím výřez mapy z dat DMR 5G, RÚIAN a OSM',true);
  if(window.__ppGateOpen)window.__ppGateOpen();
  return m2Load(bw).catch(function(e){MAP2.on=false;MAP2.err=String(e&&e.message||e);console.warn('Nová data mapy se nenačetla, hraje se na staré mapě:',MAP2.err);hgtP=hgtLoad();
    document.querySelectorAll('#win .v2o').forEach(function(o){o.remove();});Object.keys(MAP2PL).forEach(function(k){delete WINS[k];});   // místa jen z nových dat
    var w=BOOT.win;if(w&&!(Array.isArray(w)&&w.length>=2&&Math.abs(w[0])<=4000-(w[2]||2000)&&Math.abs(w[1])<=4000-(w[2]||2000)))delete BOOT.win;   // svět W2 mimo rozsah staré mapy
    return mapLegacy();});
}
zonMisReg();   // mise jen pro beta2 (mise-b2.js) do MISX, před mapStart (výsek mise)
mapStart().then(function(d){return ZONP.then(function(t){zonData(t);return d;});}).then(function(d){return metLoad().then(function(a){metData(a);return d;});}).then(function(d){return fldLoad(d).then(function(){return d;});}).then(function(d){loadProg(.55,'Připravuji mapu',true);return new Promise(function(ok){paintThen(function(){ok(d);});});}).then(init)
  .catch(function(err){if(window.__ppGateOpen)window.__ppGateOpen();loadDone();$('go').textContent='Mapu se nepodařilo načíst ('+err.message+')';menuBtns();});
// menu je použitelné hned (Jak hrát, Nastavení, Vzkazy…): úvodní stránka se vykreslí, ještě než dorazí mapa; start hry čeká na MREADY
if(!MPP&&!/(?:^|[#&])(?:boot|bench|mp)=?/.test(location.hash)&&state==='menu')mtab(MTAB);
if(W2MAPA&&!MPP)W2.enter();   // #mapa: rovnou režim Mapa Prahy (32-svet)

// ---------- dotykové rozložení HUD: výšky pro CSS (jen vzhled; viz index.html, „dotykové rozložení HUD“) ----------
function hudVars(){
  if(!TOUCH)return;
  var t=$('tbar'),p=$('panel'),st=document.documentElement.style;
  if(t){var b=t.getBoundingClientRect();if(b.height>0)st.setProperty('--tbb',Math.round(b.bottom+6)+'px');}
  if(p){var q=p.getBoundingClientRect();if(q.height>0)st.setProperty('--pnb',Math.round(innerHeight-q.top+8)+'px');}
}
window.addEventListener('resize',hudVars);
if(typeof ResizeObserver!=='undefined'){var HUDRO=new ResizeObserver(hudVars);if($('panel'))HUDRO.observe($('panel'));if($('tbar'))HUDRO.observe($('tbar'));}
hudVars();

if(window.__ppHooks)window.__ppHooks();   // ladicí háčky window.__dbg / window.__game (index.html, testy do nich vkládají vlastní)
window.__ppLoaded.push('99-start');
