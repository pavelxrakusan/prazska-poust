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
var MAP2={on:!/(?:^|[?&#])legacy(?:[=&]|$)/.test(location.search+'&'+location.hash.replace(/^#/,'')),ok:false,err:null,sig:'',bounds:null,man:null,B:null,poi:[],stats:{},surr:false};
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
  return Promise.all([m2Json('data/terrain/manifest.json'),m2Json('data/buildings/manifest.json'),m2Json('data/osm/manifest.json'),m2Json('data/trees/manifest.json').catch(function(){return null;})]).then(function(a){
    var TM=a[0].j,BM=a[1].j,OM=a[2].j,RM=a[3]&&a[3].j;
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
    var bld=list(BM.tiles,0,function(t){return {tx:t[0],tz:t[1],url:m2Url('buildings/L1/'+t[0]+'_'+t[1]+'.bin',t[4])};});   // budova patří dlaždici podle těžiště: stačí dlaždice protínající výřez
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
     return new Promise(function(ok,no){
      var wk=new Worker('js/workers/vector-worker.js',{type:'module'});
      wk.onmessage=function(e){wk.terminate();if(e.data&&e.data.ok)ok({w:w,r:e.data});else no(new Error('worker: '+(e.data&&e.data.why)));};
      wk.onerror=function(e){wk.terminate();no(new Error('worker: '+(e.message||'chyba')));};
      wk.postMessage({id:1,op:'battle',cx:cx,cz:cz,half:hw,q:Q,ter:ter,bld:bld,osm:osm,trees:trees,skip:lm.skip});
     });});
  }).then(function(o){var d=m2Assemble(o.w,o.r);MAP2.stats.ms=Math.round(performance.now()-t0);MAP2.stats.workerMs=Math.round(o.r.ms||0);return d;});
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
  r.roads.forEach(function(q){var c=M2RC[q[0]];if(c===undefined)return;if(c===0&&q[1])c=1;d.r.push([c,q[3]===1||q[3]===3?2:(q[2]?1:0),q[4]]);});
  r.rails.forEach(function(q){if(q[2]||q[0]===4||q[0]===6||q[0]===7)return;d.rl.push([q[2]?0:(q[1]?1:0),q[4]]);});
  r.wways.forEach(function(q){if(q[1]||q[0]<2||q[0]>5)return;d.w.push([1,q[2]]);});
  r.areas.forEach(function(q){var c=M2AC[q[0]];if(!c)return;d.a.push([c].concat(q[1]));});
  r.water.forEach(function(q){if(q[0]===7)return;d.a.push(['water'].concat(q[1]));});
  // popisky: místa, vrchy, letiště a dominanty (kind: 1 čtvrť, 2 vrch, 3 objekt, 0 ostatní)
  var seen={};
  r.poi.forEach(function(p){var c=p[0],nm=p[1],kd;if(!nm||seen[nm])return;
    if(c===10)kd=/suburb|quarter|village|town/.test(p[2])?1:0;else if(c===14)kd=2;else if(c===8||c===2||c===1||c===16||c===15)kd=3;else return;
    seen[nm]=1;d.l.push([nm,p[3],p[4],kd]);});
  if(d.l.length>80)d.l=d.l.filter(function(L){return L[3]>0;}).slice(0,80);
  MAP2.B=B;MAP2.poi=r.poi;MAP2.ok=true;
  MAP2.stats.buildings=B.n;MAP2.stats.tris=B.idx.length/3;MAP2.stats.roads=d.r.length;MAP2.stats.areas=d.a.length;MAP2.stats.trees=r.trees.length/4;MAP2.stats.missH=r.miss;
  window.__heights={ok:true,sha:MAP2.sig,src:'v2',n:B.n,used:B.n};
  return d;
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
// střešní prvky na plochých střechách (VZT, světlíky, výlezy) a komíny rodinných domů, jen mimo low: jako stará mapa (40-budovy roofProps),
// slučují se do úseku vrcholů budovy (padají s ní). Náhoda jen z hashe půdorysu. Vrací počty pro __roofStats.props.
function m2RoofProps(B){
  var PR={hala:0,panelak:0,obcan:0,dum:0};if(LOWQ||window.__noRoofProps)return PR;
  var R=B.rec,bx=[],n,i,k;   // bx: krabice [budova, cx, cy, cz, sx, sy, sz, úhel, barva]
  function hh(x,z){var h=(Math.imul(Math.round(x*10)|0,73856093)^Math.imul(Math.round(z*10)|0,19349663))>>>0;h^=h>>>13;h=Math.imul(h,0x5bd1e995)>>>0;h^=h>>>15;return h>>>0;}
  function hr(h,q){return (Math.imul((h^Math.imul(q+1,0x9e3779b1))>>>0,0x85ebca6b)>>>16&255)/255;}
  function obb(p){var best=null,j;for(var a=0;a<p.length;a++){var c=p[(a+1)%p.length],dx=c[0]-p[a][0],dz=c[1]-p[a][1],L=Math.hypot(dx,dz);if(L<.3)continue;
      var ux=dx/L,uz=dz/L,u0=1e9,u1=-1e9,v0=1e9,v1=-1e9;for(j=0;j<p.length;j++){var u=p[j][0]*ux+p[j][1]*uz,v=-p[j][0]*uz+p[j][1]*ux;if(u<u0)u0=u;if(u>u1)u1=u;if(v<v0)v0=v;if(v>v1)v1=v;}
      if(!best||(u1-u0)*(v1-v0)<best.ar)best={ar:(u1-u0)*(v1-v0),ux:ux,uz:uz,u0:u0,u1:u1,v0:v0,v1:v1};}
    if(!best)return null;var eu=best.u1-best.u0,ev=best.v1-best.v0,cu=(best.u0+best.u1)/2,cv=(best.v0+best.v1)/2,Ax=best.ux,Az=best.uz,Bx=-best.uz,Bz=best.ux,t;
    if(eu<ev){t=Ax;Ax=Bx;Bx=-t;t=Az;Az=Bz;Bz=-t;t=eu;eu=ev;ev=t;}
    return {Ax:Ax,Az:Az,Bx:Bx,Bz:Bz,cx:cu*best.ux-cv*best.uz,cz:cu*best.uz+cv*best.ux,hu:eu/2,hv:ev/2};}
  function pOk(p,x,z,r){return pip(x,z,p)&&pip(x+r,z,p)&&pip(x-r,z,p)&&pip(x,z+r,p)&&pip(x,z-r,p);}
  for(i=0;i<B.n;i++){
    var ty=B.typ[i];if(ty!==0&&ty!==1&&ty!==2&&ty!==4)continue;
    if(B.syn&&B.syn[i])continue;   // syntetická sedlová/valbová střecha z workeru – bez technických prvků
    if(MAP2.lmSet&&MAP2.lmSet.has(R.kod[i]))continue;   // budova nahrazená modelem dominanty (nekreslí se)
    var fl=R.roof[i]===0,F=150+R.foot[i]*.1,top=F+R.eave[i]*.1,area=R.area[i];
    if(ty!==0&&!fl)continue;if(ty===0&&(fl||R.ridge[i]<=R.eave[i]+5))continue;
    var vo=0;for(k=0;k<B.rOff[i];k++)vo+=B.rLen[k];n=B.rLen[B.rOff[i]];
    var p=[];for(k=0;k<n;k++)p.push([B.xy[2*(vo+k)],B.xy[2*(vo+k)+1]]);
    var o=obb(p);if(!o||o.hv<1.2)continue;
    var h=hh(p[0][0],p[0][1]),ang=Math.atan2(-o.Az,o.Ax),placed=[],cnt=0;
    var at=function(a,b){return [o.cx+o.Ax*a+o.Bx*b,o.cz+o.Az*a+o.Bz*b];};
    var free=function(q,L,W){var hx=Math.abs(o.Ax)*L/2+Math.abs(o.Bx)*W/2,hz=Math.abs(o.Az)*L/2+Math.abs(o.Bz)*W/2;
      for(var z2=0;z2<placed.length;z2++){var r2=placed[z2];if(Math.abs(q[0]-r2[0])<hx+r2[2]+.3&&Math.abs(q[1]-r2[1])<hz+r2[3]+.3)return false;}placed.push([q[0],q[1],hx,hz]);return true;};
    var box=function(x,y,z,sx,sy,sz,c){bx.push(i,x,y,z,sx,sy,sz,ang,c);};
    var vzt=function(a,b){var q=at(a,b);if(!pOk(p,q[0],q[1],1.8)||!free(q,4,2))return;box(q[0],top+.8,q[1],2.6,1.6,1.8,0xb9bcbe);box(q[0],top+1.65,q[1],1,.14,1,0x44484a);cnt++;};
    var strip=function(a,b,len){var q=at(a,b),hl=len/2;if(!pOk(p,q[0],q[1],1)||!pOk(p,q[0]+o.Ax*hl,q[1]+o.Az*hl,1)||!pOk(p,q[0]-o.Ax*hl,q[1]-o.Az*hl,1)||!free(q,len,1.8))return;
      box(q[0],top+.25,q[1],len,.5,1.6,0x9fb4be);box(q[0],top+.54,q[1],len*.92,.08,1.3,0x56707e);cnt++;};
    var shaft=function(a,b){var q=at(a,b);if(!pOk(p,q[0],q[1],.8)||!free(q,.9,.9))return;box(q[0],top+.7,q[1],.55,1.4,.55,0xa8a49a);box(q[0],top+1.45,q[1],.8,.12,.8,0x4a4640);cnt++;};
    if(ty===2){var nsk=Math.min(4,Math.round(area/450)),nvz=Math.min(6,1+Math.floor(area/320));
      for(k=0;k<nsk;k++)strip((hr(h,k)-.5)*o.hu*.9,(k%2?.5:-.5)*o.hv*(.5+.4*hr(h,k+9)),Math.min(o.hu*.55,12));
      for(k=0;k<nvz;k++)vzt((hr(h,k+20)-.5)*o.hu*1.5,((k&1)?1:-1)*o.hv*(.15+.55*hr(h,k+30)));PR.hala+=cnt;}
    else if(ty===1){var nsh=Math.min(5,2+Math.floor(area/300));
      for(k=0;k<nsh;k++)shaft((k%2?1:-1)*o.hu*(.25+.55*hr(h,k)),((k>>1)%2?1:-1)*o.hv*(.2+.4*hr(h,k+7)));
      if(area>=250)vzt((hr(h,3)-.5)*o.hu*.5,o.hv*.55*(hr(h,4)<.5?-1:1));PR.panelak+=cnt;}
    else if(ty===4){vzt((hr(h,1)-.5)*o.hu,o.hv*.4*(hr(h,2)<.5?-1:1));if(area>=300)vzt((hr(h,5)-.5)*o.hu,-o.hv*.4);
      if(area>=250)strip((hr(h,6)-.5)*o.hu*.5,0,Math.min(o.hu*.5,9));PR.obcan+=cnt;}
    else if(hr(h,11)<.75){   // komín rodinného domu: u hřebene, čtvrtina délky od středu
      var rg=F+R.ridge[i]*.1,cq=at((hr(h,12)-.5)*o.hu*.8,(hr(h,13)-.5)*o.hv*.3);if(pOk(p,cq[0],cq[1],.6)){box(cq[0],rg-.4,cq[1],.6,2.2,.6,0x93705c);box(cq[0],rg+.75,cq[1],.8,.16,.8,0x4a4440);PR.dum++;}}
  }
  if(!bx.length)return PR;
  // sloučení: krabice (24 vrcholů, 12 trojúhelníků) za úsek své budovy, indexy a rozsahy (vr, tr) se posunou
  var nb=bx.length/9,addV=new Uint32Array(B.n),j;for(j=0;j<nb;j++)addV[bx[9*j]]+=24;
  var nv=B.nv+nb*24,nt=B.idx.length/3+nb*12,P2=new Float32Array(nv*3),N2=new Int8Array(nv*3),C2=new Float32Array(nv*3),U2=new Float32Array(nv*2),F2=new Float32Array(nv*3),A2=new Float32Array(nv),I2=new Uint32Array(nt*3);
  var vr=new Uint32Array(B.n*2),tr=new Uint32Array(B.n*2),wv=0,wt=0,bj=0,cc=new THREE.Color();
  var FACE=[[0,1,0,[4,5,7,6]],[0,-1,0,[0,2,3,1]],[0,0,1,[2,3,7,6]],[0,0,-1,[0,4,5,1]],[1,0,0,[1,3,7,5]],[-1,0,0,[0,4,6,2]]];
  for(i=0;i<B.n;i++){
    var v0=B.vr[2*i],v1=B.vr[2*i+1],t0=B.tr[2*i],t1=B.tr[2*i+1],d=wv-v0;
    P2.set(B.pos.subarray(v0*3,v1*3),wv*3);N2.set(B.nrm.subarray(v0*3,v1*3),wv*3);C2.set(B.col.subarray(v0*3,v1*3),wv*3);U2.set(B.uv.subarray(v0*2,v1*2),wv*2);
    F2.set(B.fac.subarray(v0*3,v1*3),wv*3);A2.set(B.base.subarray(v0,v1),wv);
    for(k=t0*3;k<t1*3;k++)I2[wt*3+k-t0*3]=B.idx[k]+d;
    vr[2*i]=wv;tr[2*i]=wt;wv+=v1-v0;wt+=t1-t0;
    while(bj<nb&&bx[9*bj]===i){
      var q=bx.slice(9*bj,9*bj+9),c=Math.cos(q[7]),s=Math.sin(q[7]),V=[];cc.setHex(q[8]);
      for(var iy=-1;iy<=1;iy+=2)for(var iz=-1;iz<=1;iz+=2)for(var ix=-1;ix<=1;ix+=2){var lx=ix*q[4]/2,lz=iz*q[6]/2;V.push([q[1]+lx*c+lz*s,q[2]+iy*q[5]/2,q[3]-lx*s+lz*c]);}
      FACE.forEach(function(f){var nx=f[0]*c+f[2]*s,nz=-f[0]*s+f[2]*c,b0=wv;
        f[3].forEach(function(vi){var w=V[vi];P2[3*wv]=w[0];P2[3*wv+1]=w[1];P2[3*wv+2]=w[2];N2[3*wv]=Math.round(nx*127);N2[3*wv+1]=f[1]*127;N2[3*wv+2]=Math.round(nz*127);
          C2[3*wv]=cc.r;C2[3*wv+1]=cc.g;C2[3*wv+2]=cc.b;U2[2*wv]=U2[2*wv+1]=.04;A2[wv]=9;wv++;});
        I2[3*wt]=b0;I2[3*wt+1]=b0+1;I2[3*wt+2]=b0+2;I2[3*wt+3]=b0;I2[3*wt+4]=b0+2;I2[3*wt+5]=b0+3;wt+=2;});
      bj++;}
    vr[2*i+1]=wv;tr[2*i+1]=wt;
  }
  B.pos=P2;B.nrm=N2;B.col=C2;B.uv=U2;B.fac=F2;B.base=A2;B.idx=I2;B.vr=vr;B.tr=tr;B.nv=wv;
  return PR;
}
function buildBuildings2(){
  var B=MAP2.B,DET=!LOWQ,PR=MAP2.props||(MAP2.props=m2RoofProps(B)),g=new THREE.BufferGeometry();   // prvky jen jednou (B se přepíše)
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
// ---------- dominanty ve výřezu (35-svet-dominanty): jedna sloučená síť lod0, materiál bitvy (stíny, mlha války), jen vizuál ----------
// Budovy RÚIAN, které model nahrazuje, zůstávají v BINFO (navigace, HP, výběr, stateHash beze změny), jen nemají geometrii (b.lm = index dominanty).
// Výběr: paprsek proti modelu → budova dominanty pod zásahem (m2LmPick, volá pickBuilding ve 40).
function m2LmBuild(){
  var lm=MAP2.lm,el=$('lmsrc');MAP2.lmB={};MAP2.lmMesh=null;
  if(el)el.hidden=!(lm&&lm.list.length);
  if(!lm||!lm.list.length)return;
  var byK={},R=MAP2.B.rec;lm.list.forEach(function(L){L.rep.forEach(function(k){byK[k]=L.i;});});
  BINFO.forEach(function(b,i){if(b.ru===undefined)return;var li=byK[R.kod[b.ru]];if(li===undefined)return;b.lm=li;(MAP2.lmB[li]||(MAP2.lmB[li]=[])).push(i);});
  var nv=0,ni=0;lm.list.forEach(function(L){nv+=L.g.lod0.nv;ni+=L.g.lod0.idx.length;});
  var P=new Float32Array(nv*3),Nn=new Float32Array(nv*3),C=new Float32Array(nv*3),A=new Float32Array(nv),I=new Uint32Array(ni),v0=0,i0=0;
  lm.list.forEach(function(L){var g=L.g.lod0,dx=L.o[0]-WOX,dy=L.o[1],dz=L.o[2]-WOZ,k;
    for(k=0;k<g.nv;k++){P[3*(v0+k)]=g.pos[3*k]+dx;P[3*(v0+k)+1]=g.pos[3*k+1]+dy;P[3*(v0+k)+2]=g.pos[3*k+2]+dz;A[v0+k]=L.i;}
    Nn.set(g.nrm,3*v0);for(k=0;k<g.nv;k++){var wk=Math.abs(g.nrm[3*k+1])<.5?.8:.92;C[3*(v0+k)]=g.col[3*k]*wk;C[3*(v0+k)+1]=g.col[3*k+1]*wk*.96;C[3*(v0+k)+2]=g.col[3*k+2]*wk*.9;}   // jako budovy bitvy: stěny tlumené na průměr fasády s okny, teplejší tón; barvy už lineární (lmGlb, jediný převod sRGB)
    for(k=0;k<g.idx.length;k++)I[i0+k]=g.idx[k]+v0;v0+=g.nv;i0+=g.idx.length;});
  var gg=new THREE.BufferGeometry();gg.setAttribute('position',new THREE.BufferAttribute(P,3));gg.setAttribute('normal',new THREE.BufferAttribute(Nn,3));
  gg.setAttribute('color',new THREE.BufferAttribute(C,3).onUpload(function(){this.array=null;}));gg.setAttribute('aId',new THREE.BufferAttribute(A,1));gg.setIndex(new THREE.BufferAttribute(I,1));
  gg.computeBoundingSphere();gg.computeBoundingBox();
  var m=new THREE.Mesh(gg,fogPatch(new THREE.MeshLambertMaterial({vertexColors:true,side:THREE.DoubleSide})));m.name='dominanty';   // oboustranně: vinutí IPR není jednotné, Lambert otočí normálu ke kameře
  m.castShadow=true;m.receiveShadow=true;m.matrixAutoUpdate=false;m.updateMatrix();scene.add(m);MAP2.lmMesh=m;
  MAP2.stats.lmTris=ni/3;
}
function m2LmPick(r){
  var m=MAP2.lmMesh;if(!m)return null;
  var hs=r.intersectObject(m,false);if(!hs.length)return null;
  var h=hs[0],li=m.geometry.attributes.aId.getX(h.face.a),ids=MAP2.lmB[li];if(!ids)return null;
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
