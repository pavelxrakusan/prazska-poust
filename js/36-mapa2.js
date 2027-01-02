'use strict';
// Pražská poušť (beta2) – jádro hry, část 36-mapa2: bitva na nových datech (výřez kdekoli v Praze), převod starých souřadnic, okolí výřezu.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
//
// Souřadnice bitvy: lokální = svět W2 (S-JTSK, 32-svet) − střed výřezu (WOX, WOZ). Střed i polovina výřezu jsou násobky 8 m, takže mřížka výšek H (2 m)
// leží přesně na vzorcích DMR 5G (L3) a vykreslovací síť terénu (MAP2RS m) na každém MAP2RS/2-tém vzorku.
// Stará data (mise, SEEDS, WINS, místa ve 90-vizual-hud) mají souřadnice staré mapy 8 × 8 km (tools/build8.py). Převádí je kvadratický polynom LEGX
// (pipeline/build/legacy_xform.py → data/legacy_xform.json, reziduum < 1 mm; afinní by mělo až 3 m): misLX/misLZ(x,z) = LEGX − (WOX, WOZ).
// Režim: MAP2.on = nová data (výchozí); #legacy nebo ?legacy = stará mapa ./map.json (jako dřív), totéž automaticky, když data data chybí.
//
// Data výřezu staví vector-worker (op 'battle') jedním voláním: výšky 2 m, budovy RÚIAN + IPR (záznamy, půdorysy a geometrie jako v Mapě Prahy),
// OSM silnice/tratě/potoky/plochy/voda/POI, stromy IPR + OSM. m2Load je převede do tvaru, který čeká init (half, grid, n, hF, b, r, a, w, rl, l)
// + tr (stromy) a B (budovy RÚIAN pro buildBuildings2). Simulace z nich čte jen deterministicky (žádný Math.random v datech).
var LEGX={   // staré souřadnice celé mapy → svět W2 (x, z) a zpět (ix, iz): v = c0 + c1·a + c2·b + c3·a² + c4·a·b + c5·b², a, b v metrech
  x:[-224.35019038880563,0.9924898589497954,-0.1371017285613742,1.2783238919753822e-08,1.8591612444790868e-07,7.578621694843184e-11],
  z:[57.142354245384126,0.13655848455310024,0.996437881055264,-9.258974199201654e-08,2.5668166578379043e-08,-8.704373435608841e-10],
  ix:[214.07677433841954,0.9888681082343521,0.1360199354477743,2.506272440365185e-08,-1.790226675736798e-07,-2.506274653443797e-08],
  iz:[-86.68037221532369,-0.1354787207717483,0.9849336754611264,9.089272525449498e-08,2.469056592269033e-08,2.550292970011223e-09]};
function legP(c,a,b){return c[0]+c[1]*a+c[2]*b+c[3]*a*a+c[4]*a*b+c[5]*b*b;}
var MAP2={on:!/(?:^|[?&#])legacy(?:[=&]|$)/.test(location.search+'&'+location.hash.replace(/^#/,'')),ok:false,err:null,sig:'',bounds:null,man:null,B:null,poi:[],stats:{},surr:false,brj:null};
var MAP2RS=8;   // krok vykreslovací sítě terénu bitvy (m); H má 2 m
// místa bitvy mimo starou mapu (svět W2, převod z WGS84 přes pyproj, pipeline/common/crs.py); 4. prvek = souřadnice už ve světě
var MAP2PL={stmesto:['Staré Město',1194,-10990,1],kacerov:['Kačerov',3198,-5585,1],barrandov:['Barrandov',-3014,-5216,1],letnany:['Letňany',9199,-14778,1],ruzyne:['Letiště Ruzyně',-10100,-14700,1],karlin:['Karlín a Holešovice',3300,-12000,1]};
function winXZ(w){if(!w)w=WINS.klasik;if(w[3])return [w[1],w[2]];return MAP2.on?[legP(LEGX.x,w[1],w[2]),legP(LEGX.z,w[1],w[2])]:[w[1],w[2]];}
// výřez v mezích dat: stará mapa ±(4000 − hw); nová data = obálka dlaždic L3 bez okraje hw, střed na 8 m
function winClamp(x,z,hw){
  if(!MAP2.on){var L=4000-hw;return [Math.max(-L,Math.min(L,x)),Math.max(-L,Math.min(L,z)),hw];}
  var b=MAP2.bounds||[-1e6,-1e6,1e6,1e6];x=Math.max(b[0]+hw+40,Math.min(b[2]-hw-40,x));z=Math.max(b[1]+hw+40,Math.min(b[3]-hw-40,z));
  return [Math.round(x/8)*8,Math.round(z/8)*8,hw];
}
// výsek mise v beta2: středem je převod výseku mise (WINS), posunutý tak, aby se do něj vešly všechny body mise (start, cíle, spouštěče, trasy).
// Výsek je ve světě W2 osově rovnoběžný, stará mapa je vůči němu natočená o 7,8°, takže body u rohu starého výseku by jinak vypadly ven.
function m2MisFit(d,w){
  var P=[],hw=w[2]-80,x0=1e9,z0=1e9,x1=-1e9,z1=-1e9;
  (function walk(v,k){if(!v||typeof v!=='object')return;
    if(Array.isArray(v)){if((k==='hq'||k==='hero')&&typeof v[0]==='number')P.push(v);else if(k==='pts')v.forEach(function(q){if(Array.isArray(q))P.push(q);});
      else if(k==='units')v.forEach(function(u){if(Array.isArray(u))P.push([u[2],u[3]]);});else v.forEach(function(q){walk(q,'');});return;}
    if(typeof v.x==='number')P.push([v.x,typeof v.z==='number'?v.z:0]);for(var kk in v)if(Object.prototype.hasOwnProperty.call(v,kk))walk(v[kk],kk);})(d,'');
  P.forEach(function(q){if(typeof q[0]!=='number'||typeof q[1]!=='number')return;var x=d.w2===true?q[0]:legP(LEGX.x,q[0],q[1]),z=d.w2===true?q[1]:legP(LEGX.z,q[0],q[1]);x0=Math.min(x0,x);x1=Math.max(x1,x);z0=Math.min(z0,z);z1=Math.max(z1,z);});
  if(x0>x1)return w;
  var cx=w[0],cz=w[1];
  if(x1-x0<=2*hw){if(x0<cx-hw)cx=x0+hw;if(x1>cx+hw)cx=x1-hw;}else cx=(x0+x1)/2;
  if(z1-z0<=2*hw){if(z0<cz-hw)cz=z0+hw;if(z1>cz+hw)cz=z1-hw;}else cz=(z0+z1)/2;
  return winClamp(cx,cz,w[2]);
}
// ---------- načtení výřezu ----------
function m2Json(u){return fetch(u,{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error(u+' HTTP '+r.status);return r.text();}).then(function(t){return {t:t,j:JSON.parse(t)};});}
function m2Fnv(s,h){h=h>>>0||2166136261;for(var i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)>>>0;}return h>>>0;}
function m2Url(p,sha){return new URL('data/'+p+(sha?'?h='+String(sha).slice(0,12):''),location.href).href;}
function m2Load(win){
  var hw=win&&win[2]===3000?3000:2000,t0=performance.now();
  return Promise.all([m2Json('data/terrain/manifest.json'),m2Json('data/buildings/manifest.json'),m2Json('data/osm/manifest.json'),m2Json('data/trees/manifest.json').catch(function(){return null;}),iprMan()]).then(function(a){
    var TM=a[0].j,BM=a[1].j,OM=a[2].j,RM=a[3]&&a[3].j,IM=a[4];a=a.slice(0,4);   // IM: dlaždice střech IPR (33-svet-budovy iprMan, jen mid/high)
    if(TM.format!=='PDT1'||BM.format!=='PBD1'||OM.format!=='PVT1')throw new Error('nepodporovaný formát dat');
    var h=0;a.forEach(function(q){if(q)h=m2Fnv(q.t,h);});MAP2.sig='v2-'+h.toString(16);MAP2.man={ter:TM,bld:BM,osm:OM,trees:RM};
    var L3=TM.levels.L3,T3=L3.tileSize,bx=[1e9,1e9,-1e9,-1e9],k3={};
    L3.tiles.forEach(function(t){k3[t[0]+'_'+t[1]]=t[5];bx[0]=Math.min(bx[0],t[0]*T3);bx[1]=Math.min(bx[1],t[1]*T3);bx[2]=Math.max(bx[2],(t[0]+1)*T3);bx[3]=Math.max(bx[3],(t[1]+1)*T3);});
    MAP2.bounds=bx;
    var w=win||[].concat(winXZ(WINS.klasik),[hw]);w=winClamp(w[0],w[1],hw);
    var cx=w[0],cz=w[1],X0=cx-hw,Z0=cz-hw,X1=cx+hw,Z1=cz+hw,i,j;
    var ter=[];for(j=Math.floor(Z0/T3);j<=Math.floor((Z1-1e-6)/T3);j++)for(i=Math.floor(X0/T3);i<=Math.floor((X1-1e-6)/T3);i++)if(k3[i+'_'+j])ter.push({tx:i,tz:j,url:m2Url('terrain/L3/'+i+'_'+j+'.dem',k3[i+'_'+j])});
    var l1={};TM.levels.L1.tiles.forEach(function(t){l1[t[0]+'_'+t[1]]=t[5];});
    function terU(tx,tz){var u=function(lv,x,z,s){return s?m2Url('terrain/L'+lv+'/'+x+'_'+z+'.dem',s):null;};return {l1:u(1,tx,tz,l1[tx+'_'+tz]),l3:[0,1,2,3].map(function(q){var x=2*tx+(q&1),z=2*tz+(q>>1);return u(3,x,z,k3[x+'_'+z]);})};}
    function list(tiles,mg,f){var o=[];tiles.forEach(function(t){var x0=t[0]*1280,z0=t[1]*1280;if(x0<X1+mg&&x0+1280>X0-mg&&z0<Z1+mg&&z0+1280>Z0-mg)o.push(f(t));});return o;}
    var bld=list(BM.tiles,0,function(t){return {tx:t[0],tz:t[1],url:m2Url('buildings/L1/'+t[0]+'_'+t[1]+'.bin',t[4]),ipr:iprUrl(IM,t[0],t[1])};});   // budova patří dlaždici podle těžiště: stačí dlaždice protínající výřez
    var osm=list(OM.tiles,300,function(t){return {tx:t[0],tz:t[1],url:m2Url('osm/L1/'+t[0]+'_'+t[1]+'.pvt',t[3])};});
    var trees=[];
    if(RM){var ipr={},osq={},ar={},all={};RM.sets.ipr.tiles.forEach(function(t){ipr[t[0]+'_'+t[1]]=t[3];all[t[0]+'_'+t[1]]=t;});RM.sets.osm.tiles.forEach(function(t){osq[t[0]+'_'+t[1]]=t[3];all[t[0]+'_'+t[1]]=t;});
      OM.tiles.forEach(function(t){ar[t[0]+'_'+t[1]]=t[3];all[t[0]+'_'+t[1]]=t;});
      trees=list(Object.keys(all).map(function(k){return all[k];}),0,function(t){var k=t[0]+'_'+t[1];return {tx:t[0],tz:t[1],q:Q,ter:terU(t[0],t[1]),
        urls:[ipr[k]?m2Url('trees/ipr/L1/'+k+'.pvt',ipr[k]):null,osq[k]?m2Url('trees/osm/L1/'+k+'.pvt',osq[k]):null],osm:ar[k]?m2Url('osm/L1/'+k+'.pvt',ar[k]):null};});
      trees.sort(function(p,q){return p.tz-q.tz||p.tx-q.tx;});}
    MAP2.stats.tiles={ter:ter.length,bld:bld.length,osm:osm.length,trees:trees.length};
    // dominanty (35-svet-dominanty) ve výřezu: modely se načtou předem, jejich budovy RÚIAN worker nepostaví (záznamy pro simulaci zůstanou)
    return W2LM.forWindow(X0,Z0,X1,Z1).then(function(lm){MAP2.lm=lm;MAP2.lmSet=new Set(lm.skip);MAP2.stats.landmarks=lm.list.map(function(L){return L.id;});
     return Promise.all([m2Json('data/bridges/bridges.json').then(function(q){return q.j&&q.j.format==='PBR1'?q.j:null;}).catch(function(){return null;}),new Promise(function(ok,no){
      var wk=new Worker('js/workers/vector-worker.js',{type:'module'});
      wk.onmessage=function(e){wk.terminate();if(e.data&&e.data.ok)ok({w:w,r:e.data});else no(new Error('worker: '+(e.data&&e.data.why)));};
      wk.onerror=function(e){wk.terminate();no(new Error('worker: '+(e.message||'chyba')));};
      wk.postMessage({id:1,op:'battle',cx:cx,cz:cz,half:hw,q:Q,noprops:!!window.__noRoofProps,nofac2:!!window.__noFacade2,nodet:Q==='low',roads:!window.__noRoads&&(Q!=='low'||!!window.__rdLow||(typeof RDLOW!=='undefined'&&RDLOW)),ter:ter,bld:bld,osm:osm,trees:trees,skip:lm.skip});
     })]).then(function(q){q[1].brj=q[0];return q[1];});});
  }).then(function(o){var d=m2Assemble(o.w,o.r);MAP2.brj=m2Brj(o.brj,o.w);MAP2.stats.ms=Math.round(performance.now()-t0);MAP2.stats.workerMs=Math.round(o.r.ms||0);MAP2.stats.ipr=o.r.B.ipr||null;return d;});
}
// RÚIAN využití → typ budovy hry (BTNAMES: 0 rodinný dům, 1 bytový dům, 2 hala, 3 garáž/kůlna, 4 veřejná budova, 5 kostel, 6 zámek)
function m2Typ(vy,pod,area){
  if(vy===7||vy===8||vy===2)return area<40?3:0;
  if(vy===3)return pod>=4||area>600?1:0;
  if(vy===6||vy===11)return 1;
  if(vy===1||vy===12||vy===13||vy===4||vy===16||vy===21||vy===29||vy===28)return area<40?3:2;
  if(vy===18)return 3;
  if(vy===19||vy===0)return area<40?3:(pod>=4?1:(vy===0?0:4));
  return 4;
}
// silnice OSM → třídy RCL staré mapy (0 dálnice … 5 pěšina, 6 dráha letiště); tunel = 2 (nekreslí se, neprůchozí), most = 1
var M2RC={1:0,2:0,3:1,4:1,5:2,6:2,7:2,8:2,9:3,10:3,17:3,11:4,12:5,13:5,14:5,15:5,16:5,20:6,21:6};
var M2AC={1:'forest',2:'park',3:'park',4:'meadow',5:'farm',6:'orchard',7:'orchard',8:'allot',9:'cemet',10:'indus',11:'indus',12:'indus',13:'resid',14:'pitch',15:'scrub',16:'meadow',19:'indus',20:'indus',21:'meadow',22:'runway',23:'resid'};
function m2Assemble(w,r){
  var hw=w[2],d={half:hw,grid:2,n:r.n,hF:r.hF,b:[],r:[],a:[],w:[],rl:[],l:[],tr:r.trees,v2:true},B=r.B,i,k;
  WOX=w[0];WOZ=w[1];
  // budovy: [typ, okap nad patou, vnější prstenec v půlmetrech, 1, díry]
  B.typ=new Uint8Array(B.n);
  for(i=0;i<B.n;i++){
    var R=B.rec,a=R.area[i],ty=m2Typ(R.vyuziti[i],R.podlazi[i],a);B.typ[i]=ty;
    var r0=B.rOff[i],r1=B.rOff[i+1],vo=0;for(k=0;k<r0;k++)vo+=B.rLen[k];
    var rings=[];for(k=r0;k<r1;k++){var n=B.rLen[k],q=new Array(2*n);for(var v=0;v<n;v++){q[2*v]=B.xy[2*(vo+v)]*2;q[2*v+1]=B.xy[2*(vo+v)+1]*2;}vo+=n;rings.push(q);}
    d.b.push([ty,Math.max(2.5,R.eave[i]*.1),rings[0],1,rings.slice(1)]);
  }
  // kostely a zámky podle bodů OSM (POI kostel / památka zámek) uvnitř půdorysu
  r.poi.forEach(function(p){if(p[0]!==5&&!(p[0]===6&&/castle|zámek/i.test(p[2]+' '+p[1])))return;
    for(var b2=0;b2<d.b.length;b2++){var q=d.b[b2][2],x=p[3]*2,z=p[4]*2,ins=false;for(var u=0,m=q.length/2,vv=m-1;u<m;vv=u++){var xi=q[2*u],zi=q[2*u+1],xj=q[2*vv],zj=q[2*vv+1];if((zi>z)!==(zj>z)&&x<(xj-xi)*(z-zi)/(zj-zi)+xi)ins=!ins;}
      if(ins){d.b[b2][0]=B.typ[b2]=p[0]===5?5:6;break;}}});
  r.roads.forEach(function(q,k){var c=M2RC[q[0]];if(c===undefined)return;if(c===0&&q[1])c=1;var e=[c,q[3]===1||q[3]===3?2:(q[2]?1:0),q[4],q[5]||0];if(q[3]===3)e.bp=1;e.ri=k;d.r.push(e);});   // bp = průchod budovou (OSM tunnel=building_passage): kreslí se jako tunel, ale je průchozí (buildNav)   // 4. prvek = OSM id (výšky mostů a ramp, 39-mosty)
  r.rails.forEach(function(q,k){if(q[2]||q[0]===4||q[0]===6||q[0]===7)return;var e=[q[2]?0:(q[1]?1:0),q[4],q[5]||0];e.li=k;d.rl.push(e);});   // ri/li = index prvku ve workeru (pásy silnic a tratí, 44-silnice)
  r.wways.forEach(function(q){if(q[1]||q[0]<2||q[0]>5)return;d.w.push([1,q[2]]);});
  r.areas.forEach(function(q){var c=M2AC[q[0]];if(!c)return;d.a.push([c].concat(q[1]));});
  r.water.forEach(function(q){if(q[0]===7)return;d.a.push(['water'].concat(q[1]));});
  // popisky: místa, vrchy, letiště a dominanty (kind: 1 čtvrť, 2 vrch, 3 objekt, 0 ostatní)
  var seen={};
  r.poi.forEach(function(p){var c=p[0],nm=p[1],kd;if(!nm||seen[nm])return;
    if(c===10)kd=/suburb|quarter|village|town/.test(p[2])?1:0;else if(c===14)kd=2;else if(c===8||c===2||c===1||c===16||c===15)kd=3;else return;
    seen[nm]=1;d.l.push([nm,p[3],p[4],kd]);});
  if(d.l.length>80)d.l=d.l.filter(function(L){return L[3]>0;}).slice(0,80);
  MAP2.B=B;MAP2.poi=r.poi;MAP2.ok=true;MAP2.rd=r.rd||null;
  MAP2.stats.buildings=B.n;MAP2.stats.tris=B.idx.length/3;MAP2.stats.roads=d.r.length;MAP2.stats.areas=d.a.length;MAP2.stats.trees=r.trees.length/4;MAP2.stats.missH=r.miss;
  window.__heights={ok:true,sha:MAP2.sig,src:'v2',n:B.n,used:B.n};
  return d;
}
// ---------- výšky mostů a ramp (data/bridges/bridges.json, pipeline/build/bridges.py): jen cesty u výřezu, souřadnice bitvy ----------
// {w:{id:{f,p}}, r:{id:[p…]}}, p = Float64Array [x,z,y,…] lokálně (svět − WOX/WOZ). Čte 39-mosty (brgWayY, brgRampY), jen vizuál.
function m2Brj(j,w){
  if(!j||!Array.isArray(j.ways))return null;
  var hw=w[2]+300,ox=w[0],oz=w[1],o={w:{},r:{},n:0};
  function dec(a){if(!Array.isArray(a)||a.length<3||a.length%3)return null;var P=new Float64Array(a.length),x=0,z=0,y=0,inb=false;
    for(var i=0;i<a.length;i+=3){x+=a[i];z+=a[i+1];y+=a[i+2];P[i]=x/10-ox;P[i+1]=z/10-oz;P[i+2]=y/10;if(Math.abs(P[i])<hw&&Math.abs(P[i+1])<hw)inb=true;}
    return inb&&P.every(isFinite)?P:null;}
  j.ways.forEach(function(q){if(!Array.isArray(q))return;var P=dec(q[2]);if(P){o.w[q[0]]={f:q[1]|0,p:P};o.n++;}});
  (j.ramps||[]).forEach(function(q){if(!Array.isArray(q))return;var P=dec(q[2]);if(P)(o.r[q[0]]||(o.r[q[0]]=[])).push(P);});
  return o;
}
// ---------- terén: voda (řádkové vyplnění místo bodu v polygonu na každé buňce 2 m) ----------
function carveWater2(){
  MAPD.a.forEach(function(a){
    if(a[0]!=='water')return;
    var rs=ringsOf(a),b=bboxR(rs),k;
    if(b[2]<-HALF||b[0]>HALF||b[3]<-HALF||b[1]>HALF)return;
    var hs=[];rs.forEach(function(p){for(k=0;k<p.length;k++)if(Math.abs(p[k][0])<HALF&&Math.abs(p[k][1])<HALF)hs.push(H(p[k][0],p[k][1]));});
    if(!hs.length)return;hs.sort(function(x,y){return x-y;});
    var big=(b[2]-b[0])*(b[3]-b[1])>200000,lvl=big?hs[Math.floor(hs.length*.08)]:hs[0];
    WATERS.push({rs:rs,b:b,lvl:lvl+.2});
    var j0=Math.max(0,Math.floor((b[1]+HALF)/G)),j1=Math.min(NG-1,Math.ceil((b[3]+HALF)/G)),xs=[];
    for(var j=j0;j<=j1;j++){var z=-HALF+j*G;xs.length=0;
      rs.forEach(function(p){for(var u=0,n=p.length,v=n-1;u<n;v=u++){var z0=p[u][1],z1=p[v][1];if((z0>z)!==(z1>z))xs.push(p[u][0]+(z-z0)*(p[v][0]-p[u][0])/(z1-z0));}});
      if(xs.length<2)continue;xs.sort(function(x,y){return x-y;});
      for(k=0;k+1<xs.length;k+=2){var i0=Math.max(0,Math.ceil((xs[k]+HALF)/G)),i1=Math.min(NG-1,Math.floor((xs[k+1]+HALF)/G));for(var i=i0;i<=i1;i++){var o=j*NG+i;if(HT[o]>lvl-1.5)HT[o]=lvl-1.5;}}
    }
  });
}
// ---------- budovy RÚIAN v bitvě: geometrie z vector-workeru (stejná jako Mapa Prahy), zničitelnost jako dřív ----------
// Geometrie je indexovaná, vrcholy a trojúhelníky každé budovy jsou souvislý úsek (BINFO v0..v1, t0..t1), takže poškození (barvy), zřícení (polohy)
// a výběr (TRI2B) fungují beze změny. HP z plochy (RÚIAN) a výšky okapu, deterministicky.
// střešní prvky (VZT, světlíky, šachty, komíny) staví vector-worker (roofProps) přímo do geometrie budovy; počty podle třídy chodí v B.props.
function buildBuildings2(){
  var B=MAP2.B,DET=!LOWQ,PR=B.props||{hala:0,panelak:0,obcan:0,dum:0},g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.BufferAttribute(B.pos,3));g.setAttribute('normal',new THREE.BufferAttribute(B.nrm,3,true));
  g.setAttribute('color',new THREE.BufferAttribute(B.col,3));g.setAttribute('uv',new THREE.BufferAttribute(B.uv,2));
  if(DET)g.setAttribute('aFac',new THREE.BufferAttribute(B.fac,3));
  g.setAttribute('aBase',new THREE.BufferAttribute(B.base,1));g.setIndex(new THREE.BufferAttribute(B.idx,1));
  g.computeBoundingSphere();g.computeBoundingBox();
  var RST={gable:0,hip:0,flat:0,stan:0,props:PR},R=B.rec;window.__roofStats=RST;window.__facStats={};
  for(var i=0;i<B.n;i++){
    var b=MAPD.b[i],p=pts(b[2],.5),F=150+R.foot[i]*.1,eave=R.eave[i]*.1,ridge=R.ridge[i]*.1,ty=b[0],area=Math.max(4,R.area[i]),h=Math.max(2.5,eave);
    var rf=R.roof[i];if(rf===2)RST.gable++;else if(rf===3)RST.hip++;else if(rf===4)RST.stan++;else RST.flat++;
    var hp=Math.round(cl(Math.sqrt(area*h)*12,ty===3?80:150,2600));
    BINFO.push({osm:true,type:'osm',b:true,team:-1,v0:B.vr[2*i],v1:B.vr[2*i+1],t0:B.tr[2*i],t1:B.tr[2*i+1],x:B.cx[i],z:B.cz[i],r:Math.sqrt(area)/2+1,p:p,typ:ty,h:h,base:F-1.2,top:F+Math.max(eave,ridge),area:area,
      maxhp:hp,hp:hp,dead:false,def:{name:m2BName(i)},prog:1,ru:i});
  }
  var m=new THREE.Mesh(g,bldMaterial(DET));
  m.castShadow=true;m.receiveShadow=true;scene.add(m);BMESH=m;initBuildingData();
  m2LmBuild();
  return B.idx.length/3;
}
// ---------- dominanty ve výřezu (35-svet-dominanty): BatchedMesh (1 draw call, materiál bitvy se stíny a mlhou války), jen vizuál ----------
// Každý model má dvě instance: lod0 do M2LMNEAR m od kamery, dál lod1 (přepíná m2LmFrame z W2.hooks.bframe); BatchedMesh ořezává instance
// i podle pohledu a stínové kamery. Polohy jsou ve světě bitvy přímo ve vrcholech (matice instancí jednotkové, mlha války fogPatch je nepotřebuje).
// Budovy RÚIAN, které model nahrazuje, zůstávají v BINFO (navigace, HP, výběr, stateHash beze změny), jen nemají geometrii (b.lm = index dominanty).
// Výběr: paprsek proti modelu → budova dominanty pod zásahem (m2LmPick, volá pickBuilding ve 40).
var M2LMNEAR=1200;
function m2LmGeo(L,g){   // geometrie jedné LOD modelu v souřadnicích bitvy
  var dx=L.o[0]-WOX,dy=L.o[1],dz=L.o[2]-WOZ,P=new Float32Array(g.nv*3),C=new Float32Array(g.nv*3),k,col=g.col,n=g.nrm;
  for(k=0;k<g.nv;k++){P[3*k]=g.pos[3*k]+dx;P[3*k+1]=g.pos[3*k+1]+dy;P[3*k+2]=g.pos[3*k+2]+dz;
    var wk=Math.abs(n[3*k+1])<.5?.8:.92;C[3*k]=col[3*k]*wk;C[3*k+1]=col[3*k+1]*wk*.96;C[3*k+2]=col[3*k+2]*wk*.9;}   // jako budovy bitvy: stěny tlumené na průměr fasády s okny, teplejší tón; barvy lineární (lmGlb)
  var gg=new THREE.BufferGeometry();gg.setAttribute('position',new THREE.BufferAttribute(P,3));gg.setAttribute('normal',new THREE.BufferAttribute(n,3));
  gg.setAttribute('color',new THREE.BufferAttribute(C,3));gg.setIndex(new THREE.BufferAttribute(g.idx,1));return gg;
}
function m2LmBuild(){
  var lm=MAP2.lm,el=$('lmsrc');MAP2.lmB={};MAP2.lmGone={};if(MAP2.lmMesh){scene.remove(MAP2.lmMesh);if(MAP2.lmMesh.dispose)MAP2.lmMesh.dispose();}MAP2.lmMesh=null;MAP2.lmInst=null;
  if(el)el.hidden=!(lm&&lm.list.length);
  if(!lm||!lm.list.length)return;
  var byK={},R=MAP2.B.rec;lm.list.forEach(function(L){L.rep.forEach(function(k){byK[k]=L.i;});});
  BINFO.forEach(function(b,i){if(b.ru===undefined)return;var li=byK[R.kod[b.ru]];if(li===undefined)return;b.lm=li;(MAP2.lmB[li]||(MAP2.lmB[li]=[])).push(i);});
  var gs=[],nv=0,ni=0,t0=0;
  lm.list.forEach(function(L){var two=L.g.lod1!==L.g.lod0;[L.g.lod0].concat(two?[L.g.lod1]:[]).forEach(function(g,l){var gg=m2LmGeo(L,g);gs.push({L:L,l:l,two:two,g:gg});nv+=g.nv;ni+=g.idx.length;});t0+=L.g.lod0.nt;});
  var m=new THREE.BatchedMesh(gs.length,nv,ni,fogPatch(new THREE.MeshLambertMaterial({vertexColors:true,side:THREE.DoubleSide})));m.name='dominanty';   // oboustranně: vinutí není jednotné, Lambert otočí normálu ke kameře
  var inst=[];
  gs.forEach(function(q){var gid=m.addGeometry(q.g),id=m.addInstance(gid);q.g.dispose();inst[id]={L:q.L,l:q.l,two:q.two,id:id};});
  m.castShadow=true;m.receiveShadow=true;m.matrixAutoUpdate=false;m.updateMatrix();scene.add(m);MAP2.lmMesh=m;MAP2.lmInst=inst;
  MAP2.stats.lmTris=t0;
  m2LmFrame();
}
// Zřícení modelu dominanty: budovy RÚIAN pod modelem nemají geometrii, takže updateCollapse (40) by nic neukázal. Když jsou zničené všechny budovy modelu,
// model se (jen vizuálně) smrští ve výšce k patě (stejná křivka jako budovy bitvy) a po dokončení zmizí; trosky a prach dělá updateCollapse jako u ostatních budov.
var M2LMTMP=null;
function m2LmAllDead(li){var ids=MAP2.lmB&&MAP2.lmB[li];if(!ids)return false;for(var k=0;k<ids.length;k++)if(!BINFO[ids[k]].dead)return false;return true;}
function m2LmScale(li,k){
  var m=MAP2.lmMesh,inst=MAP2.lmInst;if(!m||!inst)return;
  if(!MAP2.lmGone)MAP2.lmGone={};if(!M2LMTMP)M2LMTMP=new THREE.Matrix4();
  var gone=k<=0;if(gone)MAP2.lmGone[li]=1;
  for(var i=0;i<inst.length;i++){var q=inst[i];if(!q||q.L.i!==li)continue;
    var y0=q.L.bb[1];M2LMTMP.makeTranslation(0,y0,0).multiply(new THREE.Matrix4().makeScale(1,Math.max(k,.02),1)).multiply(new THREE.Matrix4().makeTranslation(0,-y0,0));
    m.setMatrixAt(q.id,M2LMTMP);if(gone&&m.getVisibleAt(q.id))m.setVisibleAt(q.id,false);}
}
function m2LmReset(){   // nová hra: modely zpět (resetWorld v 70)
  var m=MAP2.lmMesh,inst=MAP2.lmInst;if(!m||!inst)return;
  var I=new THREE.Matrix4();inst.forEach(function(q){if(q)m.setMatrixAt(q.id,I);});
  MAP2.lmGone={};m2LmFrame();
}
function m2LmFrame(){   // lod0 / lod1 podle vzdálenosti kamery bitvy k obálce modelu (jen vizuál)
  var m=MAP2.lmMesh,inst=MAP2.lmInst;if(!m||!inst||typeof camera==='undefined')return;
  var p=camera.position,n0=0;
  for(var i=0;i<inst.length;i++){var q=inst[i];if(!q)continue;var b=q.L.bb,x0=b[0]-WOX,z0=b[2]-WOZ,x1=b[3]-WOX,z1=b[5]-WOZ;
    var dx=Math.max(x0-p.x,0,p.x-x1),dy=Math.max(b[1]-p.y,0,p.y-b[4]),dz=Math.max(z0-p.z,0,p.z-z1),near=!q.two||Math.sqrt(dx*dx+dy*dy+dz*dz)<M2LMNEAR,v=q.l===0?near:!near;
    if(MAP2.lmGone&&MAP2.lmGone[q.L.i])v=false;
    if(m.getVisibleAt(q.id)!==v)m.setVisibleAt(q.id,v);if(v&&q.l===0)n0++;}
  MAP2.stats.lmNear=n0;
}
if(typeof W2!=='undefined')W2.hooks.bframe.push(function(){m2LmFrame();});
function m2LmPick(r){
  var m=MAP2.lmMesh;if(!m)return null;
  var hs=r.intersectObject(m,false);if(!hs.length)return null;
  var h=hs[0],q=MAP2.lmInst&&MAP2.lmInst[h.batchId],li=q?q.L.i:-1,ids=MAP2.lmB[li];if(!ids)return null;
  var x=h.point.x,z=h.point.z,best=null,bd=1e18;
  for(var k=0;k<ids.length;k++){var b=BINFO[ids[k]];if(b.dead)continue;if(pip(x,z,b.p))return {b:b,dist:h.distance};var d=Math.hypot(b.x-x,b.z-z);if(d<bd){bd=d;best=b;}}
  return best?{b:best,dist:h.distance}:null;
}
function m2Cl(name,v){var c=MAP2.man&&MAP2.man.bld.codelists[name];return c&&c[String(v)]||null;}
function m2BName(i){var R=MAP2.B.rec,t=MAP2.B.typ[i];return t===5?'Kostel':t===6?'Zámek':(m2Cl('vyuziti',R.vyuziti[i])||BTNAMES[t]).replace(/^./,function(c){return c.toUpperCase();});}
// údaje RÚIAN vybrané budovy (panel #w2info, stejné řádky jako Mapa Prahy)
function m2Rec(i){var R=MAP2.B.rec,kon=R.konstrukce[i];
  return {kod:R.kod[i],tel:MAP2.B.tel[i],typ_so:R.typ_so[i],vyuziti:R.vyuziti[i],vyuzitiText:m2Cl('vyuziti',R.vyuziti[i]),podlazi:R.podlazi[i],konstrukce:kon,panel:kon===4||kon===41||kon===43,rok:R.rok[i],byty:R.byty[i]===65535?null:R.byty[i],
    vytah:R.vytah[i],zastavena:R.zastavena[i],area:R.area[i],foot:Math.round((150+R.foot[i]*.1)*10)/10,eave:R.eave[i]/10,ridge:R.ridge[i]/10,roof:R.roof[i],slope:R.slope[i],hsrc:R.hsrc[i]};}
var M2SEL=-1;
function m2SelInfo(){
  var e=selection.length===1?selection[0]:null,i=e&&e.osm&&e.ru!==undefined&&MAP2.B?e.ru:-1;
  if(i===M2SEL)return;M2SEL=i;
  var box=$('w2info');if(!box)return;
  if(i<0){document.body.classList.remove('w2bsel');box.className='hide';return;}
  var r=m2Rec(i),num=function(v,dd){return (Math.round(v*Math.pow(10,dd||0))/Math.pow(10,dd||0)).toLocaleString('cs-CZ');},tp=r.typ_so===1?'č. p.':r.typ_so===2?'č. ev.':'číslo';
  var lmL=e&&e.lm!==undefined&&MAP2.lm?MAP2.lm.list.find(function(L){return L.i===e.lm;}):null;
  var rows=(lmL?[['Dominanta',lmL.name]]:[]).concat([['Číslo domovní',r.tel?tp+' '+r.tel:'bez čísla'],['Nadzemní podlaží',r.podlazi||'neuvedeno'],['Panelový dům',r.panel?'ano':'ne'],['Konstrukce',m2Cl('konstrukce',r.konstrukce)||'neuvedeno'],
    ['Rok dokončení',r.rok||'neuvedeno'],['Počet bytů',r.byty===null?'neuvedeno':r.byty],['Zastavěná plocha',r.zastavena?num(r.zastavena)+' m²':'neuvedeno (půdorys '+num(r.area)+' m²)'],
    ['Výška okapu',num(r.eave,1)+' m nad patou'],['Střecha',(m2Cl('roof',r.roof)||'?')+(r.slope?', sklon '+r.slope+'°':'')],['Kód RÚIAN',r.kod]]);
  var h=inspHTML({ic:lmL?'landmark':'house',name:r.vyuzitiText||'Budova (využití neuvedeno)',type:lmL?'budova dominanty '+lmL.name:'budova z RÚIAN',rows:rows.slice(lmL?1:0),src:'RÚIAN © ČÚZK, CC BY 4.0; výšky data base © IPR Praha, CC BY 4.0, odvozeno; DMR 5G © ČÚZK'+(lmL?'; model: '+lmL.attribution:'')});
  $('w2infob').innerHTML=h;box.className='';document.body.classList.add('w2bsel');
}
// ---------- sektory mimo domácí výřez: doplnit z popisků dat (deterministicky) ----------
// Domácí výřez má jména SEEDS (převedená LEGX). Kde jich je málo (jinde v Praze), doplní se místa z OSM (čtvrti, vrchy, letiště, stanice…)
// s odstupem ≥ 550 m, pak mřížka 1 km s nejbližším jménem. Letiště: Letiště Točná, jinak POI letiště ve výřezu, jinak nejvolnější sektor (AIRS v 70).
function m2Seeds(seeds){
  if(!MAP2.on||seeds.length>=9)return seeds;
  var out=seeds.slice(),M=HALF-160,far=function(x,z,dd){return out.every(function(s){return Math.hypot(s[1]-x,s[2]-z)>=dd;});};
  var pr={8:0,10:1,14:2,2:3,1:4,16:5,15:6,11:7,5:8},cand=MAP2.poi.filter(function(p){return pr[p[0]]!==undefined&&p[1]&&p[1].length<=28&&!/^(Praha \d|Bývalý)/.test(p[1])&&Math.abs(p[3])<M&&Math.abs(p[4])<M;});   // bez obvodů „Praha 2“ a zaniklých míst
  cand.sort(function(p,q){return pr[p[0]]-pr[q[0]]||(p[3]-q[3])||(p[4]-q[4]);});
  var used={};out.forEach(function(s){used[s[0]]=1;});
  cand.forEach(function(p){if(out.length>=15||used[p[1]]||!far(p[3],p[4],550))return;used[p[1]]=1;out.push([p[0]===8?'Letiště '+p[1].replace(/^Letiště\s*/i,''):p[1],p[3],p[4],p[0]===8?'air':'']);});
  for(var z=-M+300;z<=M-300&&out.length<12;z+=1000)for(var x=-M+300;x<=M-300&&out.length<12;x+=1000){if(!far(x,z,650))continue;
    var bn='Sektor',bd=1e18;MAP2.poi.forEach(function(p){var dd=Math.hypot(p[3]-x,p[4]-z);if(p[1]&&dd<bd&&(p[0]===10||p[0]===14)){bd=dd;bn=p[1];}});
    var nm=bn;for(var c=2;used[nm];c++)nm=bn+' '+c;used[nm]=1;out.push([nm,x,z,'']);}
  return out;
}
function m2AirIdx(seeds){
  var i=seeds.findIndex(function(s){return s[3]==='air';});if(i>=0)return i;
  var best=0,bs=-1;seeds.forEach(function(s,k){var n=0;for(var dz=-150;dz<=150;dz+=15)for(var dx=-150;dx<=150;dx+=15)if(walkable(s[1]+dx,s[2]+dz))n++;if(n>bs){bs=n;best=k;}});
  return best;
}
// ---------- okolí výřezu (W2 terén, budovy a vrstvy za hranou, jen vizuálně) ----------
function m2Surround(){
  if(!MAP2.on||!MAP2.ok||typeof W2==='undefined')return;
  MAP2.surr=true;W2.battle(WOX,WOZ,HALF).catch(function(e){MAP2.surr=false;console.warn('Okolí výřezu se nenačetlo:',e&&e.message);});
}
// „Bitva zde“ v Mapě Prahy: rychlá bitva 4 × 4 km se středem v cíli kamery (svět W2), přes #boot jako ostatní výseky
function m2BattleHere(){
  if(!MAP2.on||!MAP2.ok||MP.on)return;var w=winClamp(cam.x,cam.z,2000);
  if($('mis'))$('mis').value='0';if($('nen'))$('nen').value='1';rebootTo(w,{ws:'mapa',mis:'0',nen:'1',auto:1});
}
if(MAP2.on){$('w2bat').addEventListener('click',function(){m2BattleHere();});
  $('w2infox').addEventListener('click',function(){document.body.classList.remove('w2bsel');});
  W2.hooks.enter.push(function(){document.body.classList.remove('w2bsel');M2SEL=-1;});}
else $('w2bat').remove();
window.__map2=MAP2;
window.__ppLoaded.push('36-mapa2');
