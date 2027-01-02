'use strict';
// Pražská poušť (beta2) – jádro hry, část 39-mosty: mosty jako úzká místa a zničitelné objekty, krok 4 návrhu docs/beta2/DESIGN-KAMPAN.md.
// Klasický skript ve sdíleném globálním rozsahu (window.PPJS, viz CLAUDE.md „Orientace v betě“). Jen s novými daty (MAP2.on); ve staré mapě (#legacy)
// je BRG.on false a všechny háčky vracejí původní hodnotu / nic nedělají.
//
// MOSTY (BRG.list)
//   Při startu (brgInit po buildNav) se z MAPD.r vezmou silnice s příznakem mostu (typ 1, třída 0–5), které vedou přes vodu (buňka NAV, kterou stav
//   „voda + silnice“ dělá průchozí): úseky se sloučí do jednoho mostu (navazující konce ≤ 3 m, souběžné vozovky i chodníky ≤ 24 m) a zahodí se mosty s < 3 buňkami
//   přes vodu. Navíc „suchý“ most u dominanty Nuselský most (údolí, bez vody; zničení nemění navigaci). Pořadí podle (x, z), id = 'm<x>_<z>'.
//   Jméno: dominanta v blízkosti (Karlův / Nuselský most), jinak nejbližší bod OSM „most“ do 220 m (MAP2.poi, cls 9), jinak „Most“.
//   hp = 1200 + 6 × délka (m); dominanta ×2,5, pěší lávka ×0,6. Stav: hp, dead, ch (rozpracované nálože). Nic z toho nezávisí na GLB ani na kameře.
//   Mřížky BRG.C (kolik živých mostů drží buňku NAV přes vodu) a BRG.D (půdorys mostu → index + 1, jen pro výšku jednotek).
// ZNIČENÍ
//   Poškozují jen výbušné zbraně (BRGW: raketa, těžká raketa, kanón, dělostřelectvo) × BRG_WK 2 a plošné výbuchy (areaDamage → brgArea),
//   puška a kulomet ne. Hlavní způsob je nálož: pěšák (soldier / engi / hero) po povelu 'bm' dojde na most, ~15 s (BRG_WORK) pracuje na místě a most
//   dostane 60 % maximálních hp (BRG_CHG), dvě nálože ho tedy zničí. Nálož má místo (x, z) a čas, ne jednotku: po načtení hry práci převezme
//   nejbližší pěšák týmu do 5 m. Povel 'ab' (útok na most): jednotky s výbušnou zbraní útočí na pseudocíl (stejný tvar jako entita, viz BRG.list[i]).
//   Při hp ≤ 0 (brgDie): buňky mostu přes vodu bez dalšího živého mostu → NAV 0 (calcNAVV, ASTAR_NEG pryč), pozemní jednotky na mostě zahynou,
//   rozpracované cesty přes most se přepočítají, mesh mostu se skryje (index trojúhelníků ← 0) a ukáže se ruina, hláška „Most … zničen“.
//   Letectvo terén ignoruje, vrtulník a letoun tedy létají dál.
// VÝŠKA NA MOSTĚ (jen vizuál): jednotky a ovládací prvky stojí na mostovce (brgH = max(H, mostovka)), simulace (dostřel, výškový bonus, střely) dál bere H.
// VIZUÁL: jediný sloučený mesh všech mostů (1 draw call): mostovka, boky, zábradlí, pilíře. Most s modelem dominanty (Karlův, Nuselský) vlastní mesh nemá.
// AI (brgAi z aiTick): AI pošle pěšáka s nálož, když na mostě nebo za ním (na protější straně než její velitelství) stojí viděný nepřítel s převahou
//   nad jejími jednotkami u mostu a ona sama přes most neútočí; cooldown 45 s.
var BRG={on:false,list:[],live:0,wet:0,D:null,C:null,sel:-1,hov:-1,hT:0,aiT:[0,0,0],ms:0,mesh:null,idxA:null,idx0:null,fx:[],f1:'',uik:'',log:[],vis:[],V:null};
var BRGW={rocket:1,hrocket:1,cannon:1,arty:1},BRGE={soldier:1,engi:1,hero:1},BRG_DEF={name:'Most',hp:1,r:10};
var BRG_WORK=15,BRG_CHG=.6,BRG_WK=2,BRG_AIT=45,BRG_MAXW=4;
// ---------- pomocné: geometrie čar ----------
function brgLen(p){var L=0;for(var j=2;j<p.length;j+=2)L+=Math.hypot(p[j]-p[j-2],p[j+1]-p[j-1]);return L;}
function brgSmp(p,step){   // vzorky podél čáry po ≤ step metrech (včetně konců): [x0,z0,x1,z1,…]
  var o=[p[0],p[1]];
  for(var j=2;j<p.length;j+=2){var x0=p[j-2],z0=p[j-1],x1=p[j],z1=p[j+1],L=Math.hypot(x1-x0,z1-z0),n=Math.max(1,Math.ceil(L/step));for(var k=1;k<=n;k++)o.push(x0+(x1-x0)*k/n,z0+(z1-z0)*k/n);}
  return o;
}
function brgSegD(px,pz,ax,az,bx,bz,out){   // vzdálenost bodu od úsečky; out[0..1] = nejbližší bod, out[2] = parametr 0..1
  var dx=bx-ax,dz=bz-az,l2=dx*dx+dz*dz,t=l2>0?((px-ax)*dx+(pz-az)*dz)/l2:0;t=t<0?0:(t>1?1:t);
  var qx=ax+dx*t,qz=az+dz*t;if(out){out[0]=qx;out[1]=qz;out[2]=t;}return Math.hypot(px-qx,pz-qz);
}
var BRG_Q=[0,0,0];
function brgDist(B,x,z){   // vzdálenost bodu od nejbližší čáry mostu, nejbližší bod v BRG_Q (x, z), BRG_Q[2] = výška mostovky tam
  var best=1e18,l,j,p,ys;
  for(l=0;l<B.lines.length;l++){p=B.lines[l];ys=B.ly[l];
    for(j=2;j<p.length;j+=2){var d=brgSegD(x,z,p[j-2],p[j-1],p[j],p[j+1],BRG_T);if(d<best){best=d;BRG_Q[0]=BRG_T[0];BRG_Q[1]=BRG_T[1];BRG_Q[2]=ys[j/2-1]+(ys[j/2]-ys[j/2-1])*BRG_T[2];}}}
  return best;
}
var BRG_T=[0,0,0];
function brgLvl(x,z){for(var i=0;i<WATERS.length;i++){var w=WATERS[i];if(x<w.b[0]||x>w.b[2]||z<w.b[1]||z>w.b[3])continue;if(pipR(x,z,w.rs))return w.lvl;}return NaN;}
// ---------- výšky z data/bridges/bridges.json (36-mapa2 m2Brj → MAP2.brj, jen vizuál) ----------
var BRG_P=[0,0,0];   // průmět na lomenou čáru [x,z,y,…]: vzdálenost, výška, 1 = průmět za koncem
function brgProj(P,x,z){
  var n=P.length/3,best=1e18,y=NaN,e=0;
  if(n===1){BRG_P[0]=Math.hypot(x-P[0],z-P[1]);BRG_P[1]=P[2];BRG_P[2]=1;return BRG_P;}
  for(var k=0;k<n-1;k++){var ax=P[3*k],az=P[3*k+1],dx=P[3*k+3]-ax,dz=P[3*k+4]-az,l2=dx*dx+dz*dz,t=l2>0?((x-ax)*dx+(z-az)*dz)/l2:0,b=0;
    if(t<0){t=0;b=k===0?1:0;}else if(t>1){t=1;b=k===n-2?1:0;}
    var d=Math.hypot(x-ax-dx*t,z-az-dz*t);if(d<best){best=d;y=P[3*k+2]+(P[3*k+5]-P[3*k+2])*t;e=b;}}
  BRG_P[0]=best;BRG_P[1]=y;BRG_P[2]=e;return BRG_P;
}
function brgWayY(id,x,z){var J=MAP2.brj,W=J&&id?J.w[id]:null;if(!W)return NaN;brgProj(W.p,x,z);return BRG_P[0]<6?BRG_P[1]:NaN;}
function brgRampY(a,x,z){var y=NaN;for(var i=0;i<a.length;i++){brgProj(a[i],x,z);if(BRG_P[0]<4&&!BRG_P[2]&&!(BRG_P[1]<=y))y=BRG_P[1];}return y;}
function brgWet(x,z){var l=brgLvl(x,z);return l===l;}
function brgRailOn(r){   // železniční most s mostovkou v bitvě: přes vodu nebo aspoň 3 m nad terénem (výška z bridges.json)
  var s=brgSmp(r[1],4),n=0,hi=0;
  for(var m=0;m<s.length;m+=2){var x=s[m],z=s[m+1];if(brgWet(x,z))n++;if(brgWayY(r[2],x,z)-H(x,z)>3)hi++;}
  return n>=2||hi>=2;
}
function brgPre(){   // před texturou terénu (30-teren): silnice mostů přes vodu a železniční mosty s mostovkou se do země nekreslí (r.nt = 1)
  if(!MAP2.on||!MAP2.ok||!MAPD||!MAPD.r)return;
  MAPD.r.forEach(function(r){if(r[1]!==1||r[0]>5||r[2].length<4)return;var s=brgSmp(r[2],4),n=0;for(var m=0;m<s.length;m+=2)if(brgWet(s[m],s[m+1]))n++;if(n>=2)r.nt=1;});
  var NT=MAPD.r.filter(function(r){return r.nt;});
  var onRoad=function(p){var s=brgSmp(p,8),n=0;for(var m=0;m<s.length;m+=2){var hit=false;
      for(var i=0;i<NT.length&&!hit;i++){var q=NT[i][2];for(var j=2;j<q.length;j+=2)if(brgSegD(s[m],s[m+1],q[j-2],q[j-1],q[j],q[j+1],null)<7){hit=true;break;}}if(hit)n++;}
    return n*2>s.length/2;};
  (MAPD.rl||[]).forEach(function(r){if(r[0]===1&&r[1].length>=4&&brgRailOn(r)){r.nt=1;if(onRoad(r[1]))r.nv=1;}});   // tramvaj na silničním mostě: mostovku kreslí most silnice (nv)
}
// profil bez bridges.json: úseky spojené do řetězů (sdílený konec ≤ 1 m, i přes hranu dlaždice), lineárně mezi konci řetězu,
// nejméně H + 0,5, nad vodou nejméně hladina + 4,2 m s náběhem 6 %; konec u úseku s výškou z bridges.json převezme jeho výšku
function brgChains(lines,ids,g){
  var used=lines.map(function(){return false;}),out=[],i,k;
  function d2(a,b,c,e){return Math.hypot(a-c,b-e);}
  for(i=0;i<lines.length;i++){if(used[i])continue;used[i]=true;var q=lines[i].slice(),grow=true;
    while(grow){grow=false;
      for(k=0;k<lines.length;k++){if(used[k])continue;var p=lines[k],n=p.length,m=q.length,rv=null;
        if(d2(q[m-2],q[m-1],p[0],p[1])<=1)q=q.concat(p.slice(2));
        else if(d2(q[m-2],q[m-1],p[n-2],p[n-1])<=1){rv=[];for(var j=n-4;j>=0;j-=2)rv.push(p[j],p[j+1]);q=q.concat(rv);}
        else if(d2(q[0],q[1],p[n-2],p[n-1])<=1)q=p.slice(0,n-2).concat(q);
        else if(d2(q[0],q[1],p[0],p[1])<=1){rv=[];for(var j2=n-2;j2>=2;j2-=2)rv.push(p[j2],p[j2+1]);q=rv.concat(q);}
        else continue;
        used[k]=true;grow=true;}}
    out.push(q);}
  return out.map(function(q){
    var s=brgSmp(q,4),n=s.length/2,P=new Float64Array(3*n),L=0,S=new Float64Array(n),y=new Float64Array(n),j;
    for(j=1;j<n;j++){L+=Math.hypot(s[2*j]-s[2*j-2],s[2*j+1]-s[2*j-1]);S[j]=L;}
    var end=function(x,z){for(var l=0;l<ids.length;l++){var v=brgWayY(ids[l],x,z);if(v===v)return v;}return H(x,z);};
    var yA=end(s[0],s[1]),yB=end(s[2*n-2],s[2*n-1]);
    for(j=0;j<n;j++)y[j]=Math.max(L>0?yA+(yB-yA)*S[j]/L:yA,H(s[2*j],s[2*j+1])+.5);
    var c=new Float64Array(n).fill(-1e9);for(j=0;j<n;j++){var lv=brgLvl(s[2*j],s[2*j+1]);if(lv===lv)c[j]=lv+4.2;}
    for(j=1;j<n;j++)c[j]=Math.max(c[j],c[j-1]-g*(S[j]-S[j-1]));for(j=n-2;j>=0;j--)c[j]=Math.max(c[j],c[j+1]-g*(S[j+1]-S[j]));
    for(j=0;j<n;j++)y[j]=Math.max(y[j],c[j]);
    for(var it=0;it<2;it++)for(j=1;j<n-1;j++)y[j]=Math.max(y[j]*.5+(y[j-1]+y[j+1])*.25,H(s[2*j],s[2*j+1])+.5,c[j]);
    for(j=0;j<n;j++){P[3*j]=s[2*j];P[3*j+1]=s[2*j+1];P[3*j+2]=y[j];}
    return P;});
}
function brgYFn(lines,ids,g){   // výška mostovky v bodě úseku l: bridges.json podle OSM id, jinak profil řetězu
  var miss=[],mid=[];lines.forEach(function(p,l){var s=brgSmp(p,8),ok=true;for(var m=0;m<s.length;m+=2)if(!(brgWayY(ids[l],s[m],s[m+1])===brgWayY(ids[l],s[m],s[m+1]))){ok=false;break;}if(!ok){miss.push(p);}else mid.push(ids[l]);});
  var CH=miss.length?brgChains(miss,mid,g):[];
  return function(l,x,z){var y=brgWayY(ids[l],x,z);if(y===y)return Math.max(y,H(x,z)+.2);
    var bd=1e18;for(var c=0;c<CH.length;c++){brgProj(CH[c],x,z);if(BRG_P[0]<bd){bd=BRG_P[0];y=BRG_P[1];}}
    return y===y?y:H(x,z)+.5;};
}
var BRG_DY=0;
function brgDl(p,ys,x,z){   // vzdálenost od husté čáry, výška v BRG_DY
  var best=1e18;for(var j=2;j<p.length;j+=2){var d=brgSegD(x,z,p[j-2],p[j-1],p[j],p[j+1],BRG_T);if(d<best){best=d;BRG_DY=ys[j/2-1]+(ys[j/2]-ys[j/2-1])*BRG_T[2];}}return best;
}
function brgDistD(B,x,z){var best=1e18,y=0;for(var l=0;l<B.dl.length;l++){var d=brgDl(B.dl[l],B.dy[l],x,z);if(d<best){best=d;y=BRG_DY;}}BRG_DY=y;return best;}
// ---------- sestavení mostů ----------
function brgCells(lines,hw,cb){   // buňky NAV pod pásem šířky 2·hw kolem čar
  var st=CS*.6,off=hw+CS*.75;
  for(var l=0;l<lines.length;l++){var p=lines[l];
    for(var j=2;j<p.length;j+=2){var x0=p[j-2],z0=p[j-1],dx=p[j]-x0,dz=p[j+1]-z0,L=Math.hypot(dx,dz);if(L<1e-6)continue;
      var n=Math.ceil(L/st),nx=-dz/L,nz=dx/L;
      for(var i=0;i<=n;i++){var x=x0+dx*i/n,z=z0+dz*i/n;for(var o=-off;o<=off+1e-6;o+=st){var k=navCell(x+nx*o,z+nz*o);if(k>=0)cb(k);}}}}
}
function brgInit(){
  brgDispose();BRG.list=[];BRG.vis=[];BRG.V=null;BRG.live=0;BRG.wet=0;BRG.on=false;BRG.sel=-1;BRG.hov=-1;BRG.fx=[];BRG.log=[];BRG.aiT=[0,0,0];
  if(!MAP2.on||!MAP2.ok||!MAPD||!NAV||!NAV0||!MAPD.r)return;
  var t0=performance.now(),cand=[],i,j,k,a,b;
  MAPD.r.forEach(function(r){if(r[1]!==1||r[0]>5||r[2].length<4)return;var p=r[2],hwn=Math.max(RW[r[0]],5)/2,wet=new Set();
    brgCells([p],hwn,function(q){if(NAV0[q]>0&&brgLvl((q%NC)*CS-HALF+CS/2,((q/NC)|0)*CS-HALF+CS/2)===brgLvl((q%NC)*CS-HALF+CS/2,((q/NC)|0)*CS-HALF+CS/2))wet.add(q);});
    cand.push({p:p,id:r[3]||0,cls:r[0],g:r[0]<=3?0:1,wet:wet,s:brgSmp(p,12),L:brgLen(p),u:-1});});
  // dominanty ve výseku (suchý Nuselský most; jména Karlův / Nuselský)
  var LM=[];if(typeof ZMAN!=='undefined'&&ZMAN)ZMAN.forEach(function(L){if(L.id==='karluv_most'||L.id==='nuselsky_most')LM.push({id:L.id,x:L.x-WOX,z:L.z-WOZ});});
  var lmNear=function(c,id,R){for(var q=0;q<LM.length;q++)if(LM[q].id===id)for(var m=0;m<c.s.length;m+=2)if(Math.hypot(c.s[m]-LM[q].x,c.s[m+1]-LM[q].z)<=R)return LM[q];return null;};
  cand.forEach(function(c){c.dry=!c.wet.size&&c.cls<=3&&c.L>=50&&!!lmNear(c,'nuselsky_most',60);});
  var use=cand.filter(function(c){return c.wet.size>0||c.dry;});
  // sloučení: sdílený konec (≤ 3 m) nebo souběžná vozvka (≤ 24 m) stejné skupiny (silnice / lávky)
  var par=use.map(function(_,q){return q;});
  var find=function(q){while(par[q]!==q){par[q]=par[par[q]];q=par[q];}return q;};
  var uni=function(p,q){p=find(p);q=find(q);if(p!==q)par[Math.max(p,q)]=Math.min(p,q);};
  for(a=0;a<use.length;a++)for(b=a+1;b<use.length;b++){var A=use[a],Bc=use[b];if(A.dry!==Bc.dry)continue;
    var ea=[A.p[0],A.p[1],A.p[A.p.length-2],A.p[A.p.length-1]],eb=[Bc.p[0],Bc.p[1],Bc.p[Bc.p.length-2],Bc.p[Bc.p.length-1]],m=false;
    for(i=0;i<4&&!m;i+=2)for(j=0;j<4&&!m;j+=2)if(Math.hypot(ea[i]-eb[j],ea[i+1]-eb[j+1])<=3)m=true;
    if(!m&&!A.dry&&A.L>=30&&Bc.L>=30&&(A.g===Bc.g||Math.min(A.L,Bc.L)>=30))for(i=0;i<A.s.length&&!m;i+=2)for(j=0;j<Bc.s.length;j+=2)if(Math.hypot(A.s[i]-Bc.s[j],A.s[i+1]-Bc.s[j+1])<=24){m=true;break;}
    if(m)uni(a,b);}
  var groups={};use.forEach(function(c,q){var r=find(q);(groups[r]||(groups[r]=[])).push(c);});
  var out=[];
  Object.keys(groups).forEach(function(key){
    var G=groups[key],lines=G.map(function(c){return c.p;}),ids=G.map(function(c){return c.id;}),cls=Math.min.apply(null,G.map(function(c){return c.cls;})),dry=G[0].dry,cells=new Set();
    G.forEach(function(c){c.wet.forEach(function(q){cells.add(q);});});
    var lg=G.reduce(function(m,c){return c.L>m.L?c:m;},G[0]);
    if(!dry&&cells.size<3)return;if(lg.L<10)return;
    var half=lg.L/2,acc=0,cx=lg.p[0],cz=lg.p[1];
    for(var q=2;q<lg.p.length;q+=2){var sl=Math.hypot(lg.p[q]-lg.p[q-2],lg.p[q+1]-lg.p[q-1]);if(acc+sl>=half){var t=sl>0?(half-acc)/sl:0;cx=lg.p[q-2]+(lg.p[q]-lg.p[q-2])*t;cz=lg.p[q-1]+(lg.p[q+1]-lg.p[q-1])*t;break;}acc+=sl;}
    var all=[];G.forEach(function(c){for(var m=0;m<c.s.length;m+=2)all.push(c.s[m],c.s[m+1]);});
    var lm=null;for(var m2=0;m2<LM.length;m2++){for(var m3=0;m3<all.length;m3+=2)if(Math.hypot(all[m3]-LM[m2].x,all[m3+1]-LM[m2].z)<=(LM[m2].id==='nuselsky_most'?60:160)){lm=LM[m2].id;break;}if(lm)break;}
    out.push({x:Math.round(cx*10)/10,z:Math.round(cz*10)/10,lines:lines,ids:ids,cls:cls,dry:dry,cells:cells,L:lg.L,all:all,lm:lm});});
  var lmO={};out=out.filter(function(o){if(!o.lm)return true;var f=lmO[o.lm];if(!f){lmO[o.lm]=o;return true;}   // části dominanty (Karlův most) = jeden most
    f.lines=f.lines.concat(o.lines);f.ids=f.ids.concat(o.ids);o.cells.forEach(function(q){f.cells.add(q);});f.all=f.all.concat(o.all);f.L=Math.max(f.L,o.L);f.cls=Math.min(f.cls,o.cls);return false;});
  out.sort(function(p,q){return p.x-q.x||p.z-q.z;});
  if(out.length>60)out.length=60;
  // jména: nejbližší bod OSM „most“ (cls 9) do 220 m, každý bod jen jednomu mostu
  var best=out.map(function(){return null;}),poi=(MAP2.poi||[]).filter(function(q){return q[0]===9&&q[1];});
  poi.forEach(function(q){var bi=-1,bd=220;
    out.forEach(function(o,oi){var d=1e18;for(var m=0;m<o.all.length;m+=2){var dd=Math.hypot(o.all[m]-q[3],o.all[m+1]-q[4]);if(dd<d)d=dd;}if(d<bd){bd=d;bi=oi;}});
    if(bi>=0&&(!best[bi]||bd<best[bi].d))best[bi]={n:q[1],d:bd};});
  var lmN={karluv_most:'Karlův most',nuselsky_most:'Nuselský most'},lmOn=!!(MAP2.lm&&MAP2.lm.list),lmIds={};
  if(lmOn)MAP2.lm.list.forEach(function(L){lmIds[L.id]=1;});
  out.forEach(function(o,oi){
    var hw=Math.max(RW[o.cls]+1.2,3.2)/2,L=Math.round(o.L),name=o.lm?lmN[o.lm]:(best[oi]?best[oi].n:'Most');
    var mh=Math.round((1200+6*L)*(o.lm?2.5:(o.cls>=4?.6:1)));
    var B={i:oi,idn:'m'+Math.round(o.x)+'_'+Math.round(o.z),name:name,lm:o.lm,dry:o.dry,wet:o.cells.size>0,x:o.x,z:o.z,cy:0,L:L,hw:hw,cls:o.cls,lines:o.lines,lid:o.ids,ly:null,dl:null,dy:null,
      smp:o.lines.map(function(p){return brgSmp(p,20);}),cellA:Int32Array.from(o.cells),cellS:o.cells,fp:null,hp:mh,maxhp:mh,dead:false,ch:[],fx:0,i0:0,i1:0,ruin:null,nomesh:!!(o.lm&&lmIds[o.lm]),
      brg:1,id:-100-oi,team:-1,def:BRG_DEF,b:true,seen:true,r:10,alt:0,cd:0,order:null,target:null,osm:false};
    B.mn=o.lines.reduce(function(m,q){return brgLen(q)>brgLen(m)?q:m;},o.lines[0]);
    brgProfile(B);out[oi]=B;});
  BRG.list=out;
  var NN=NC*NC;BRG.C=new Uint8Array(NN);BRG.D=new Int16Array(NN);
  BRG.list.forEach(function(B){
    var fp=new Set();brgCells(B.lines,B.hw+1.5,function(q){fp.add(q);});B.fp=Int32Array.from(fp);
    brgDeckY(B);});
  BRG.on=BRG.list.length>0;
  brgVisInit();
  brgMesh();brgReset();
  BRG.ms=performance.now()-t0;
}
function brgDeckY(B){   // výška středu mostu (nejbližší bod husté čáry ke středu)
  var d=brgDistD(B,B.x,B.z);B.cy=BRG_DY;B.alt=B.cy-H(B.x,B.z);return d;
}
function brgProfile(B){   // výška mostovky (jen vizuál): ve vrcholech čar (ly) a na hustých čarách po ≤ 4 m (dl/dy) pro mesh a brgH
  var f=brgYFn(B.lines,B.lid,.06);
  B.ly=B.lines.map(function(p,l){var n=p.length/2,ys=new Float32Array(n);for(var j=0;j<n;j++)ys[j]=f(l,p[2*j],p[2*j+1]);return ys;});
  B.dl=B.lines.map(function(p){return brgSmp(p,4);});
  B.dy=B.dl.map(function(p,l){var n=p.length/2,ys=new Float32Array(n);for(var j=0;j<n;j++)ys[j]=f(l,p[2*j],p[2*j+1]);return ys;});
}
// železniční mosty a nájezdové rampy (jen vizuál, v BRG.vis): mostovka tratí přes vodu nebo nad údolím, rampy z bridges.json u konců mostů s meshem.
// Nejsou v BRG.list (seznam, hash, navigace a uložení se nemění); jednotky stojí na rampě přes mřížku BRG.V (brgH).
function brgVisInit(){
  BRG.vis=[];BRG.V=null;if(!MAPD.rl)return;var J=MAP2.brj;
  MAPD.rl.forEach(function(r){if(!r.nt||r.nv)return;var f=brgYFn([r[1]],[r[2]||0],.025),d=brgSmp(r[1],4),n=d.length/2,y=new Float32Array(n);
    for(var j=0;j<n;j++)y[j]=f(0,d[2*j],d[2*j+1]);BRG.vis.push({k:1,p:d,y:y,hw:2.4});});
  if(!J)return;
  var E=[];BRG.list.forEach(function(B){if(B.nomesh||B.dry)return;B.lines.forEach(function(p){E.push(p[0],p[1],p[p.length-2],p[p.length-1]);});});
  BRG.vis.forEach(function(R){var p=R.p;E.push(p[0],p[1],p[p.length-2],p[p.length-1]);});
  var nearE=function(x,z){for(var i=0;i<E.length;i+=2)if(Math.abs(E[i]-x)<3&&Math.abs(E[i+1]-z)<3)return true;return false;};
  var ramp=function(p,id,hw,k){var a=J.r[id];if(!a)return;a=a.filter(function(P){return nearE(P[0],P[1]);});if(!a.length)return;
    var d=brgSmp(p,3),n=d.length/2,y=new Float32Array(n),j,j0=-1;
    for(j=0;j<n;j++){var v=brgRampY(a,d[2*j],d[2*j+1]),h=H(d[2*j],d[2*j+1]);y[j]=v===v&&v>h?v:h;}
    for(j=0;j<=n;j++){var up=j<n&&y[j]-H(d[2*j],d[2*j+1])>.15;
      if(up&&j0<0)j0=Math.max(0,j-1);
      if(!up&&j0>=0){var j1=Math.min(n-1,j);if(j1>j0)BRG.vis.push({k:k,p:d.slice(2*j0,2*j1+2),y:y.slice(j0,j1+1),hw:hw});j0=-1;}}};
  var nr=BRG.vis.length;
  MAPD.r.forEach(function(r){if(r[1]===0&&r[0]<=5&&r[3])ramp(r[2],r[3],Math.max(RW[r[0]],3)/2,2);});
  MAPD.rl.forEach(function(r){if(r[0]===0&&r[2])ramp(r[1],r[2],2.4,3);});
  if(BRG.vis.length>nr){BRG.V=new Uint16Array(NC*NC);for(var i=nr;i<BRG.vis.length&&i<65535;i++){var R=BRG.vis[i];if(R.k!==2)continue;brgCells([R.p],R.hw+1,function(q){if(!BRG.V[q])BRG.V[q]=i+1;});}}
}
// ---------- mesh (jeden sloučený pro všechny mosty) ----------
function brgMesh(){
  var P=[],N=[],C=[],I=[],nv=0,col=new THREE.Color();
  function quad(a,b,c,d,hex,sh){   // a→b→c→d proti směru hodinových ručiček při pohledu na přední stranu
    // normála z úhlopříček (c−a)×(d−b): platí i pro čtyřúhelník se zdegenerovanou hranou (zeď rampy nulové výšky na kraji); úplně plochý se vynechá
    var ux=c[0]-a[0],uy=c[1]-a[1],uz=c[2]-a[2],vx=d[0]-b[0],vy=d[1]-b[1],vz=d[2]-b[2],nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx,l=Math.hypot(nx,ny,nz);
    if(!(l>1e-9))return;
    col.setHex(hex);var r=col.r*sh,g=col.g*sh,bl=col.b*sh;
    [a,b,c,d].forEach(function(v){P.push(v[0],v[1],v[2]);N.push(nx/l,ny/l,nz/l);C.push(r,g,bl);});
    I.push(nv,nv+1,nv+2,nv,nv+2,nv+3);nv+=4;
  }
  function pier(px,pz,yt,yb,dx,dz,w){   // sloupek 3,4 × 2w m od yb do yt (čtyři boky)
    var nx=-dz,nz=dx,t=1.7,q=[[px-dx*t-nx*w,pz-dz*t-nz*w],[px+dx*t-nx*w,pz+dz*t-nz*w],[px+dx*t+nx*w,pz+dz*t+nz*w],[px-dx*t+nx*w,pz-dz*t+nz*w]];
    for(var m=0;m<4;m++){var u=q[m],v=q[(m+1)%4];quad([u[0],yb,u[1]],[v[0],yb,v[1]],[v[0],yt,v[1]],[u[0],yt,u[1]],0x85817a,m%2?.9:.8);}
  }
  function deck(p,ys,hw,T,RH,dc,sc,rail){   // hustá čára: mostovka, boky, spodek, zábradlí (RH > 0), pilíře po ~28 m, kde je pod mostem víc než 4 m
    var n=p.length/2,acc=0,nextP=14;
    for(var j=0;j<n-1;j++){var x0=p[2*j],z0=p[2*j+1],x1=p[2*j+2],z1=p[2*j+3],L=Math.hypot(x1-x0,z1-z0);if(L<.05)continue;
      var dx=(x1-x0)/L,dz=(z1-z0)/L,nx=-dz,nz=dx,y0=ys[j],y1=ys[j+1];
      var a0=[x0-nx*hw,y0,z0-nz*hw],a1=[x1-nx*hw,y1,z1-nz*hw],b0=[x0+nx*hw,y0,z0+nz*hw],b1=[x1+nx*hw,y1,z1+nz*hw];
      quad(a0,b0,b1,a1,dc,1);   // mostovka (normála nahoru)
      if(T>0){var d0=[a0[0],y0-T,a0[2]],d1=[a1[0],y1-T,a1[2]],e0=[b0[0],y0-T,b0[2]],e1=[b1[0],y1-T,b1[2]];
        quad(d0,d1,a1,a0,sc,.9);quad(b0,b1,e1,e0,sc,.9);   // boky (vnější strana ven)
        quad(e0,e1,d1,d0,0x6c6962,.75);}                     // spodek
      else{var ga=H(a0[0],a0[2])-.5,gb=H(a1[0],a1[2])-.5,gc=H(b0[0],b0[2])-.5,gd=H(b1[0],b1[2])-.5;   // rampa: opěrné zdi až do terénu
        quad([a0[0],Math.min(ga,y0),a0[2]],[a1[0],Math.min(gb,y1),a1[2]],a1,a0,sc,.9);quad(b0,b1,[b1[0],Math.min(gd,y1),b1[2]],[b0[0],Math.min(gc,y0),b0[2]],sc,.9);}
      if(RH>0){quad(a0,a1,[a1[0],y1+RH,a1[2]],[a0[0],y0+RH,a0[2]],0xa7a193,1);quad([b0[0],y0+RH,b0[2]],[b1[0],y1+RH,b1[2]],b1,b0,0xa7a193,1);   // zábradlí (jen vnější plocha, nahoře se neřeší)
        quad([a0[0],y0+RH,a0[2]],[a1[0],y1+RH,a1[2]],[b1[0],y1+RH,b1[2]],[b0[0],y0+RH,b0[2]],0x8d887c,.7);}
      if(rail){var rr=.75;[-rr,rr].forEach(function(o){quad([x0+nx*(o-.06),y0+.18,z0+nz*(o-.06)],[x0+nx*(o+.06),y0+.18,z0+nz*(o+.06)],[x1+nx*(o+.06),y1+.18,z1+nz*(o+.06)],[x1+nx*(o-.06),y1+.18,z1+nz*(o-.06)],0x9a958c,1);});}   // kolejnice
      if(T>0)while(nextP<acc+L){var s=nextP-acc,px=x0+dx*s,pz=z0+dz*s,py=y0+(y1-y0)*s/L,gy=H(px,pz);if(py-T-gy>4)pier(px,pz,py-T,gy-1.5,dx,dz,hw*.8);nextP+=28;}
      acc+=L;}
  }
  BRG.list.forEach(function(B){
    B.i0=I.length;
    if(!B.nomesh&&!B.dry)B.dl.forEach(function(p,l){deck(p,B.dy[l],B.hw,1.1,.9,0x4f4c47,0x8f8b82,false);});
    B.i1=I.length;});
  BRG.vis.forEach(function(R){   // železniční mosty (k 1) a nájezdové rampy silnic (2) a tratí (3)
    if(R.k===1)deck(R.p,R.y,R.hw,1.4,.6,0x56514a,0x8a857b,true);else deck(R.p,R.y,R.hw,0,0,R.k===2?0x4f4c47:0x56514a,0x8f8b82,R.k===3);});
  if(!I.length)return;
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(N,3));g.setAttribute('color',new THREE.Float32BufferAttribute(C,3));
  var idx=new THREE.BufferAttribute(new Uint32Array(I),1);g.setIndex(idx);g.computeBoundingSphere();
  var m=new THREE.Mesh(g,fogPatch(new THREE.MeshLambertMaterial({vertexColors:true,side:THREE.DoubleSide})));m.name='mosty';m.castShadow=true;m.receiveShadow=true;m.matrixAutoUpdate=false;m.updateMatrix();scene.add(m);
  BRG.mesh=m;BRG.idxA=idx.array;BRG.idx0=idx.array.slice();
}
function brgDispose(){
  if(BRG.mesh){scene.remove(BRG.mesh);BRG.mesh.geometry.dispose();BRG.mesh.material.dispose();BRG.mesh=null;BRG.idxA=null;BRG.idx0=null;}
  BRG.list.forEach(function(B){brgRuinOff(B);});
}
function brgRuinOff(B){if(B.ruin){scene.remove(B.ruin);B.ruin.geometry.dispose();B.ruin.material.dispose();B.ruin=null;}}
// nová hra / načtení: všechny mosty celé (NAV obnovuje resetWorld před tím)
function brgReset(){
  if(!BRG.list.length)return;
  BRG.C.fill(0);BRG.D.fill(0);BRG.live=0;BRG.wet=0;BRG.sel=-1;BRG.hov=-1;BRG.fx=[];BRG.log=[];BRG.aiT=[0,0,0];
  BRG.list.forEach(function(B){B.hp=B.maxhp;B.dead=false;B.ch=[];B.fx=0;brgRuinOff(B);
    for(var k=0;k<B.cellA.length;k++)BRG.C[B.cellA[k]]++;
    for(k=0;k<B.fp.length;k++)if(!BRG.D[B.fp[k]])BRG.D[B.fp[k]]=B.i+1;
    BRG.live++;if(B.wet)BRG.wet++;});
  if(BRG.idxA){BRG.idxA.set(BRG.idx0);BRG.mesh.geometry.index.needsUpdate=true;}
}
// ---------- výška mostovky (vizuál) ----------
function brgH(x,z){
  var h=H(x,z);if(BRG.live<=0)return h;
  var k=navCell(x,z);if(k<0)return h;var q=BRG.D[k];
  if(q){var B=BRG.list[q-1];if(brgDistD(B,x,z)<=B.hw+1.5)return BRG_DY>h?BRG_DY:h;}
  if(BRG.V&&(q=BRG.V[k])){var R=BRG.vis[q-1];if(brgDl(R.p,R.y,x,z)<=R.hw+1)return BRG_DY>h?BRG_DY:h;}   // nájezdová rampa
  return h;
}
// ---------- poškození a zničení ----------
function brgHurt(B,amt,team,spare){
  if(B.dead||!(amt>0))return;
  B.hp-=amt;
  if(B.hp<=0)brgDie(B,team,false,spare);
}
function brgDmg(B,amt,src){   // damage(): jen výbušné zbraně (kulomet a puška nic)
  if(!src||!src.def||!BRGW[src.def.wpn])return;
  brgHurt(B,amt*BRG_WK,src.team);
}
function brgArea(x,z,R,amt){   // areaDamage: výbuch poblíž mostu (dělostřelectvo, schopnosti, jiné plošné výbuchy)
  if(BRG.live<=0)return;
  for(var i=0;i<BRG.list.length;i++){var B=BRG.list[i];if(B.dead)continue;
    var bx=B.x-x,bz=B.z-z;if(Math.abs(bx)>B.L+R||Math.abs(bz)>B.L+R)continue;
    var d=Math.max(0,brgDist(B,x,z)-B.hw*.5);if(d<R)brgHurt(B,amt*BRG_WK*(1-d/R*.6),ZDMGT);}
}
function brgStrike(u,v){   // bitevní letoun: rakety dopadají i na most, který leží v pruhu před letounem (strikeFire)
  for(var i=0;i<BRG.list.length;i++){var B=BRG.list[i];if(B.dead)continue;
    for(var l=0;l<B.smp.length;l++){var p=B.smp[l];
      for(var j=0;j<p.length;j+=2){var rx=p[j]-u.x,rz=p[j+1]-u.z,sa=rx*v.dx+rz*v.dz;
        if(sa>=0&&sa<=STR_AHEAD&&Math.abs(-rx*v.dz+rz*v.dx)<=STR_HW){brgHurt(B,dmgOf(u)*MULT.rocket.bld*BRG_WK,u.team);l=B.smp.length;break;}}}}
}
function brgDie(B,team,quiet,spare){   // spare = pěšák, který nálož položil (stihl odběhnout, jen ho přeneseme na břeh)
  if(B.dead)return;
  B.dead=true;B.hp=0;B.ch=[];B.fx=quiet?0:25;BRG.live--;if(B.wet)BRG.wet--;
  var k,x0=1e9,z0=1e9,x1=-1e9,z1=-1e9;
  for(k=0;k<B.fp.length;k++)if(BRG.D[B.fp[k]]===B.i+1)BRG.D[B.fp[k]]=0;
  for(k=0;k<B.cellA.length;k++){var c=B.cellA[k];if(BRG.C[c]>0&&--BRG.C[c]===0)NAV[c]=0;var ci=c%NC,cj=(c/NC)|0;if(ci<x0)x0=ci;if(ci>x1)x1=ci;if(cj<z0)z0=cj;if(cj>z1)z1=cj;}
  if(B.cellA.length){calcNAVV(x0-2,z0-2,x1+2,z1+2);ASTAR_NEG.clear();}
  if(BRG.idxA){BRG.idxA.fill(0,B.i0,B.i1);BRG.mesh.geometry.index.needsUpdate=true;}
  var i,e,n=0;
  if(!quiet){
    for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||e.b||e.def.air||e.gm||e===spare)continue;
      var kc=navCell(e.x,e.z);if(kc>=0&&((B.cellS.has(kc)&&NAV[kc]===0)||(NAV[kc]===0&&brgDist(B,e.x,e.z)<=B.hw+2))){e.hp=0;kill(e);n++;}}
    if(spare&&!spare.dead){var fq=nearestFree(Math.floor((spare.x+HALF)/CS),Math.floor((spare.z+HALF)/CS),14);if(fq){spare.x=fq[0]*CS-HALF+CS/2;spare.z=fq[1]*CS-HALF+CS/2;}spare.path=null;spare.goal=null;}
    brgRepath();
    BRG.log.push([B.idn,Math.round(time),team,n]);
    if(!LOADING){
      msg('💥 Most '+B.name+' byl zničen'+(n?' ('+n+' jednotek spadlo do řeky)':''),4500);auChime('lost',true);
      var pts=brgSmp(B.mn,22),mx=Math.min(10,pts.length/2|0);
      for(i=0;i<mx;i++){var px=pts[2*i],pz=pts[2*i+1];boom(px,pz,Math.max(1,B.cy-H(px,pz)),Math.min(12,B.hw*1.3+4),0xff8a3a);}
      auCollapse(B.x,B.z,Math.min(60,B.L*.3));shake=Math.max(shake,.25);
    }
  }
  brgRuin(B);
}
function brgRepath(){   // jednotky, jejichž zbývající cesta vede přes nyní neprůchodnou buňku, si ji vyžádají znovu
  for(var i=0;i<ents.length;i++){var u=ents[i];if(u.dead||u.b||u.def.air||u.gm||!u.goal)continue;
    var p=u.path,bad=false;
    if(p&&u.pi<p.length){var px=u.x,pz=u.z;
      for(var j=u.pi;j<p.length&&!bad;j++){var L=Math.hypot(p[j][0]-px,p[j][1]-pz),n=Math.max(1,Math.ceil(L/CS));
        for(var q=1;q<=n;q++)if(!walkable(px+(p[j][0]-px)*q/n,pz+(p[j][1]-pz)*q/n)){bad=true;break;}
        px=p[j][0];pz=p[j][1];}}
    else if(!u.pending)continue;
    if(bad||u.pending){u.path=null;requestPath(u,u.goal.x,u.goal.z);}}
}
function brgRuin(B){   // trosky: zbytky mostovky u břehů a spadlé desky u dna (vizuál, Math.random se nepoužívá, tvar z indexu)
  brgRuinOff(B);if(B.dry||B.nomesh)return;
  var geos=[],M=new THREE.Matrix4(),Q=new THREE.Quaternion(),E=new THREE.Euler(),Sc=new THREE.Vector3(1,1,1),Pp=new THREE.Vector3(),k=0;
  B.lines.forEach(function(p,l){var ys=B.ly[l],n=p.length/2,L=brgLen(p),dxe=p[2]-p[0],dze=p[3]-p[1],dxs=p[2*n-2]-p[2*n-4],dzs=p[2*n-1]-p[2*n-3];
    function piece(x,z,y,len,yaw,tx,tz){var g=new THREE.BoxGeometry(len,1.2,B.hw*1.8);E.set(tx,yaw,tz,'YXZ');Q.setFromEuler(E);Pp.set(x,y,z);M.compose(Pp,Q,Sc);g.applyMatrix4(M);geos.push(g);}
    piece(p[0]+dxe/Math.hypot(dxe,dze)*5,p[1]+dze/Math.hypot(dxe,dze)*5,ys[0]-.4,10,-Math.atan2(dze,dxe),0,0);
    var el=Math.hypot(dxs,dzs)||1;piece(p[2*n-2]-dxs/el*5,p[2*n-1]-dzs/el*5,ys[n-1]-.4,10,-Math.atan2(dzs,dxs),0,0);
    for(var f=.3;f<.75;f+=.2){var s=L*f,acc=0;
      for(var j=1;j<n;j++){var sl=Math.hypot(p[2*j]-p[2*j-2],p[2*j+1]-p[2*j-1]);if(acc+sl>=s){var t=sl>0?(s-acc)/sl:0,x=p[2*j-2]+(p[2*j]-p[2*j-2])*t,z=p[2*j-1]+(p[2*j+1]-p[2*j-1])*t,h=Math.sin((B.i+1)*12.9898+(++k)*78.233);
          piece(x,z,H(x,z)+.9,9+4*(h-Math.floor(h)),-Math.atan2(p[2*j+1]-p[2*j-1],p[2*j]-p[2*j-2])+h,.25*Math.sin(k*3.1),.3*Math.cos(k*2.3));break;}acc+=sl;}}});
  if(!geos.length)return;
  var g=mergeGeometries(geos);geos.forEach(function(q){q.dispose();});
  var m=new THREE.Mesh(g,fogPatch(new THREE.MeshLambertMaterial({color:0x78746a})));m.name='most-ruina';m.castShadow=true;m.receiveShadow=true;m.matrixAutoUpdate=false;m.updateMatrix();scene.add(m);B.ruin=m;
}
// ---------- nálož a práce pěchoty (simulace) ----------
function brgSpot(B,u){   // nejbližší bod mostovky k jednotce
  var d=brgDist(B,u.x,u.z);return d<1e17?[BRG_Q[0],BRG_Q[1]]:[B.x,B.z];
}
function brgWorker(c){   // pěšák, který právě pracuje na nálož c: původní, nebo po načtení nejbližší vlastní do 5 m
  var w=c.u;if(w&&!w.dead&&w.team===c.team&&Math.hypot(w.x-c.x,w.z-c.z)<=5)return w;
  for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.b||e.team!==c.team||!BRGE[e.type]||Math.hypot(e.x-c.x,e.z-c.z)>5)continue;
    if(!e.order||e.order.type==='bcharge'){c.u=e;return e;}}
  c.u=null;return null;
}
function brgSim(dt){
  if(BRG.live<=0)return;
  for(var i=0;i<BRG.list.length;i++){var B=BRG.list[i];if(B.dead||!B.ch.length)continue;
    for(var k=B.ch.length-1;k>=0;k--){var c=B.ch[k],w=brgWorker(c);
      if(w){c.t+=dt;c.idle=0;}else if((c.idle=(c.idle||0)+dt)>20){B.ch.splice(k,1);continue;}
      if(c.t>=BRG_WORK){B.ch.splice(k,1);if(w){w.order=null;w.path=null;w.goal=null;}
        if(!LOADING)boom(c.x,c.z,Math.max(1.5,B.cy-H(c.x,c.z)+1),9,0xffa040);
        brgHurt(B,B.maxhp*BRG_CHG,c.team,w);if(B.dead)break;}}}
}
function brgAI(u,dt){   // pěšák s rozkazem 'bcharge': dojde na místo a pracuje
  var o=u.order,B=BRG.list[o.br];
  if(!B||B.dead||!BRGE[u.type]){u.order=null;u.path=null;u.goal=null;return;}
  if(Math.hypot(o.x-u.x,o.z-u.z)>3.5){goTo(u,o.x,o.z);followPath(u,dt,2.5);return;}
  u.path=null;u.goal=null;u.pending=false;u.target=null;
  for(var k=0;k<B.ch.length;k++)if(B.ch[k].u===u)return;
  if(B.ch.length>=BRG_MAXW)return;
  B.ch.push({u:u,team:u.team,t:0,x:u.x,z:u.z,idle:0});
}
function brgExpl(team,B){   // lidský tým smí rozkazovat jen u mostu, který zná (střed nebo konec prozkoumán)
  if(!HUMAN[team])return true;var E=EXPS[team],p=B.mn,n=p.length,ks=[fogIdx(B.x,B.z),fogIdx(p[0],p[1]),fogIdx(p[n-2],p[n-1])];
  for(var i=0;i<3;i++)if(ks[i]>=0&&E[ks[i]])return true;return false;
}
function brgOf(team,c){
  var i=c.id;if(typeof i!=='number'||Math.floor(i)!==i||i<0||i>=BRG.list.length)return null;
  var B=BRG.list[i];return (B.dead||!brgExpl(team,B))?null:B;
}
function brgCmdAtk(team,c){   // 'ab': útok na most, jen jednotky s výbušnou zbraní
  if(!BRG.on)return false;var B=brgOf(team,c);if(!B)return false;
  var us=cmdEnts(team,c.ids,false).filter(function(u){return u.def.dmg&&BRGW[u.def.wpn]&&!u.def.airx;});if(!us.length)return false;
  us.forEach(function(u){u.hold=false;u.order={type:'attack',target:B};u.target=B;u.goal=null;});
  return true;
}
function brgCmdChg(team,c){   // 'bm': pěšáci (soldier / engi / hero) položí nálož; nejvýš BRG_MAXW pracovníků na most
  if(!BRG.on)return false;var B=brgOf(team,c);if(!B||B.dry)return false;
  var us=cmdEnts(team,c.ids,false).filter(function(u){return BRGE[u.type];}),n=0;
  us.sort(function(p,q){return brgDist(B,p.x,p.z)-brgDist(B,q.x,q.z)||p.id-q.id;});
  for(var i=0;i<us.length&&n<BRG_MAXW;i++){var u=us[i],s=brgSpot(B,u);
    u.order={type:'bcharge',br:B.i,x:s[0],z:s[1]};u.target=null;u.goal=null;u.path=null;u.hold=false;n++;}
  return n>0;
}
// ---------- AI ----------
function brgAi(hq){   // volá aiTick; rozhoduje jen podle toho, co AI vidí (aiSeen)
  if(BRG.wet<=0||BRG.aiT[AIT]>time)return;
  var T=AIT,best=null,bf=-1;
  for(var bi=0;bi<BRG.list.length;bi++){var B=BRG.list[bi];if(B.dead||!B.wet||B.ch.length)continue;
    var p=B.mn,n=p.length,ax=p[0],az=p[1],ex=p[n-2],ez=p[n-1],dh0=Math.hypot(ax-hq.x,az-hq.z),dh1=Math.hypot(ex-hq.x,ez-hq.z);
    var nx=dh0<=dh1?ax:ex,nz=dh0<=dh1?az:ez,fx=dh0<=dh1?ex:ax,fz=dh0<=dh1?ez:az;   // blízký a vzdálený konec (od velitelství AI)
    if(Math.min(dh0,dh1)>1800)continue;
    var foe=0,own=0,mine=null,md=1e18,farOwn=false,i,e;
    for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||e.b||e.def.air||e.gm||e.team===NEUT)continue;
      var d=brgDist(B,e.x,e.z),far=Math.hypot(e.x-fx,e.z-fz)<Math.hypot(e.x-nx,e.z-nz);
      if(e.team===T){
        if(d<=B.hw+250&&!farOwn&&far&&d<=B.L)farOwn=true;
        if(Math.hypot(e.x-nx,e.z-nz)<=220)own+=e.def.veh?3:1;
        if(!e.aiop&&(e.type==='soldier'||e.type==='engi')&&(!e.order||e.order.type!=='attack')){var dd=Math.hypot(e.x-nx,e.z-nz);if(dd<=450&&dd<md){md=dd;mine=e;}}
      }else if(d<=B.hw+110&&aiSeen(e.x,e.z)&&far)foe+=e.def.veh?3:1;}
    if(farOwn||foe<4||foe<own*1.3+2||!mine)continue;
    if(foe>bf){bf=foe;best={B:B,u:mine};}
  }
  if(!best)return;
  var s=brgSpot(best.B,best.u);best.u.order={type:'bcharge',br:best.B.i,x:s[0],z:s[1]};best.u.target=null;best.u.goal=null;best.u.path=null;
  BRG.aiT[T]=time+BRG_AIT;
}
// ---------- mise: nejbližší most k bodu, počet nepřátel u protějšího břehu ----------
function brgMisOk(d){   // mise s úkolem bridge / cross: most u bodu musí ve výseku existovat, jinak se nespustí (hláška)
  var bad=(d&&Array.isArray(d.obj)?d.obj:[]).filter(function(o){return o&&(o.t==='bridge'||o.t==='cross')&&!(BRG.on&&brgNear(misLXd(d,o.x,o.z),misLZd(d,o.x,o.z),o.r||120));});
  if(!bad.length)return true;
  msg('Misi nejde spustit: ve výseku chybí most.',6000);console.warn('Mise '+(d&&d.id)+': chybí most u cíle '+bad.map(function(o){return o.id;}).join(', '));return false;
}
function brgNear(x,z,R){var bi=-1,bd=R||150;for(var i=0;i<BRG.list.length;i++){var d=brgDist(BRG.list[i],x,z);if(d<bd){bd=d;bi=i;}}return bi>=0?BRG.list[bi]:null;}
function brgFoes(x,z,r){var n=0;for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.b||e.def.air||e.gm||(e.team!==1&&e.team!==2))continue;if(Math.hypot(e.x-x,e.z-z)<=r)n++;}return n;}
// ---------- otisk, uložení ----------
function brgHash(h){
  h=hsW(h,BRG.list.length);
  for(var i=0;i<BRG.list.length;i++){var B=BRG.list[i];if(!B.dead&&B.hp===B.maxhp&&!B.ch.length)continue;
    h=hsW(h,i);h=hsW(h,B.dead?1:0);h=hsN(h,B.hp);h=hsW(h,B.ch.length);
    for(var k=0;k<B.ch.length;k++){var c=B.ch[k];h=hsW(h,c.team);h=hsN(h,c.t);h=hsN(h,c.x);h=hsN(h,c.z);}}
  return h;
}
function brgSave(){
  if(!BRG.on)return undefined;var o=[];
  BRG.list.forEach(function(B){if(!B.dead&&B.hp===B.maxhp&&!B.ch.length)return;
    o.push([B.idn,+B.hp.toFixed(2),B.dead?1:0,B.ch.map(function(c){return [c.team,+c.t.toFixed(2),+c.x.toFixed(1),+c.z.toFixed(1)];})]);});
  return o.length?o:undefined;
}
function brgRestore(a){   // loadGame po obnovení entit; starý save bez pole = všechny mosty celé
  if(!BRG.on||!Array.isArray(a))return;
  a.slice(0,80).forEach(function(q){
    if(!Array.isArray(q)||typeof q[0]!=='string'||!isNum(q[1]))return;
    var B=null;for(var i=0;i<BRG.list.length;i++)if(BRG.list[i].idn===q[0])B=BRG.list[i];if(!B||B.dead)return;
    if(q[2]===1){brgDie(B,-1,true);return;}
    B.hp=Math.max(1,Math.min(B.maxhp,q[1]));B.ch=[];
    if(Array.isArray(q[3]))q[3].slice(0,BRG_MAXW).forEach(function(c){if(Array.isArray(c)&&(c[0]===0||c[0]===1||c[0]===2)&&isNum(c[1])&&c[1]>=0&&c[1]<BRG_WORK&&isNum(c[2])&&isNum(c[3])&&Math.abs(c[2])<=HALF&&Math.abs(c[3])<=HALF)
      B.ch.push({u:null,team:c[0],t:c[1],x:c[2],z:c[3],idle:0});});});
}
// ---------- UI (po snímku / na vstup hráče; stav simulace mění jen přes issueCmd) ----------
function brgSeen(B){var p=B.mn,n=p.length,ks=[fogIdx(B.x,B.z),fogIdx(p[0],p[1]),fogIdx(p[n-2],p[n-1])];for(var i=0;i<3;i++)if(ks[i]>=0&&EXPL[ks[i]])return true;return false;}
function brgSegPx(px,py,ax,ay,bx,by){var dx=bx-ax,dy=by-ay,l2=dx*dx+dy*dy,t=l2>0?((px-ax)*dx+(py-ay)*dy)/l2:0;t=t<0?0:(t>1?1:t);return Math.hypot(px-ax-dx*t,py-ay-dy*t);}
function brgPick(sx,sy,px){   // most pod ukazatelem (obrazovková vzdálenost od mostovky ≤ px), -1 = žádný
  var best=-1,bd=px;if(!BRG.on)return -1;
  for(var i=0;i<BRG.list.length;i++){var B=BRG.list[i];if(!brgSeen(B))continue;
    for(var l=0;l<B.lines.length;l++){var p=B.lines[l],ys=B.ly[l],n=p.length/2,a=toScreen(p[0],ys[0]+1,p[1]);
      for(var j=1;j<n;j++){var b=toScreen(p[2*j],ys[j]+1,p[2*j+1]);
        if(a.z<=1&&b.z<=1){var d=brgSegPx(sx,sy,a.x,a.y,b.x,b.y);if(d<bd){bd=d;best=i;}}a=b;}}}
  return best;
}
function brgHover(x,y){if(!BRG.on)return;var now=performance.now();if(now-BRG.hT<90)return;BRG.hT=now;BRG.hov=brgPick(x,y,14);}
function brgSelPick(sx,sy){   // levý klik do prázdna: vybrat most (panel #brgp), jednotky se odznačí
  var i=brgPick(sx,sy,16);if(i<0)return false;setSel([]);BRG.sel=i;BRG.uik='';return true;
}
function brgArmSel(own){return BRG.on&&BRG.live>0&&own.some(function(u){return !u.b&&u.def.dmg&&BRGW[u.def.wpn]&&!u.def.airx;});}
function brgInfSel(own){return BRG.on&&BRG.wet>0&&own.some(function(u){return !u.b&&BRGE[u.type];});}
function brgCmdUI(sx,sy,units){   // režim Zaútočit: klik na most = útok na most výbušnými jednotkami
  if(!BRG.on||BRG.live<=0)return false;
  var i=brgPick(sx,sy,18);if(i<0||BRG.list[i].dead)return false;var B=BRG.list[i];
  var arm=units.filter(function(u){return u.def.dmg&&BRGW[u.def.wpn]&&!u.def.airx;});
  if(!arm.length){msg('Most poškodí jen výbušné zbraně (tank, raketometník, dělostřelectvo, vrtulník) nebo nálož pěchoty.',3200);auChime('deny');return true;}
  issueCmd({c:'ab',ids:idsOf(arm),id:i});marker(B.x,B.z,0xff5a4a);msg('Útok na most: '+B.name,1800);return true;
}
function brgPickAtk(sx,sy){   // režim „Zničit most“: klik levým
  var us=selection.filter(function(u){return u.team===ME&&!u.dead&&!u.b;});
  if(!brgCmdUI(sx,sy,us)){msg('Klikni na most.',1800);auChime('deny');}
}
function brgAct(id){
  var own=selection.filter(function(e){return e.team===ME&&!e.dead&&!e.b;});
  if(id==='brga'){if(!brgArmSel(own)){msg('Zničit most umí jednotky s výbušnou zbraní.',2000);return;}setCmd(cmdMode==='brga'?null:'brga');return;}
  if(id==='brgb'){   // nálož: nejbližší živý most k vybraným pěšákům do 500 m
    var inf=own.filter(function(u){return BRGE[u.type];});if(!inf.length||BRG.wet<=0)return;
    var cx=0,cz=0;inf.forEach(function(u){cx+=u.x;cz+=u.z;});cx/=inf.length;cz/=inf.length;
    var bi=-1,bd=500;for(var i=0;i<BRG.list.length;i++){var B=BRG.list[i];if(B.dead||B.dry||!brgSeen(B))continue;var d=brgDist(B,cx,cz);if(d<bd){bd=d;bi=i;}}
    if(bi<0){msg('Nálož: žádný most do 500 m od vybraných pěšáků.',2200);auChime('deny');return;}
    issueCmd({c:'bm',ids:idsOf(inf),id:bi});auCmd();marker(BRG.list[bi].x,BRG.list[bi].z,0xffc83c);msg('Nálož na most '+BRG.list[bi].name+': pěšáci ji položí za '+BRG_WORK+' s',2500);}
}
function brgKey(c,own){
  if(c==='KeyZ'&&brgArmSel(own)){brgAct('brga');return true;}
  if(c==='KeyN'&&brgInfSel(own)){brgAct('brgb');return true;}
  return false;
}
function brgRows(B){
  var R=[],pc=Math.round(100*B.hp/B.maxhp);
  R.push(['Stav',B.dead?'zničen':B.hp>=B.maxhp?'celý ('+B.maxhp+' hp)':Math.round(B.hp)+' / '+B.maxhp+' hp ('+pc+' %)']);
  R.push(['Délka',B.L+' m'+(B.dry?' (přes údolí, zničení nemění průchod)':'')]);
  if(!B.dead){
    R.push(['Zničení','výbušné zbraně (tank, raketometník, dělostřelectvo, vrtulník, nálet); puška a kulomet ne']);
    if(!B.dry)R.push(['Nálož','pěšák položí za '+BRG_WORK+' s, ubere '+Math.round(BRG_CHG*100)+' % hp']);
    if(B.ch.length)R.push(['Nálože',B.ch.map(function(c){return '💣 '+Math.max(0,Math.ceil(BRG_WORK-c.t))+' s ('+TNAME[c.team]+')';}).join(', ')]);
  }else R.push(['Důsledek','přes řeku se dá jen vzduchem']);
  return R;
}
function brgSelFlags(){   // bez alokace: 1 = výbušná zbraň, 2 = pěchota s náloží (klíč překreslení inspektoru)
  var f=0;for(var i=0;i<selection.length;i++){var u=selection[i];if(u.team!==ME||u.dead||u.b)continue;
    if(BRG.on&&BRG.live>0&&u.def.dmg&&BRGW[u.def.wpn]&&!u.def.airx)f|=1;if(BRG.on&&BRG.wet>0&&BRGE[u.type])f|=2;}
  return f;
}
function brgUI(){
  var w=$('brgp');if(!w)return;var B=BRG.sel>=0?BRG.list[BRG.sel]:null;
  if(!B){if(BRG.uik!==-1){BRG.uik=-1;w.hidden=true;}return;}
  var key=B.i*131+Math.round(B.hp/8)*7+(B.dead?1:0)+B.ch.length*3+(B.ch.length?Math.floor(B.ch[0].t):0)*977+brgSelFlags()*100003;
  if(key===BRG.uik)return;BRG.uik=key;
  w.hidden=false;
  var own=selection.filter(function(e){return e.team===ME&&!e.dead&&!e.b;}),rows=brgRows(B).slice(1),pc=B.hp/B.maxhp;
  var acts=B.dead?[]:[{id:'brga',t:'Zničit most',k:'Z',off:!brgArmSel(own)}].concat(B.dry?[]:[{id:'brgb',t:'Nálož',k:'N',off:!brgInfSel(own)||BRG.wet<=0}]);
  w.innerHTML=inspHTML({ic:'bridge',name:B.name,type:B.dead?'most · zničen':'most přes Vltavu',close:'brgx',
    bar:B.dead?{p:0,l:'zničen',r:'0 %'}:{p:pc,cls:pc<.35?'low':(pc<1?'mid':''),l:'pevnost',r:B.hp>=B.maxhp?'celý':Math.round(B.hp)+' / '+B.maxhp},rows:rows,acts:acts});
  w.querySelector('#brgx').addEventListener('click',function(){BRG.sel=-1;BRG.uik='';});
  var ba=w.querySelector('#brga'),bb=w.querySelector('#brgb');if(ba)ba.addEventListener('click',function(){brgAct('brga');});if(bb)bb.addEventListener('click',function(){brgAct('brgb');});
}
function brgOverlay(W,Hh){
  if(!BRG.on)return;
  if(!BRG.f1)BRG.f1='600 11px '+HFONT;
  octx.save();octx.textAlign='center';octx.font=BRG.f1;octx.lineWidth=3;var near=cam.dist<1400;
  for(var i=0;i<BRG.list.length;i++){var B=BRG.list[i];if(!brgSeen(B))continue;
    var act=BRG.hov===i||BRG.sel===i,dmg=B.hp<B.maxhp||B.ch.length>0||B.dead;if(!near&&!act&&!dmg)continue;
    var s=toScreen(B.x,B.cy+4,B.z);if(s.z>1||s.x<-80||s.x>W+80||s.y<-30||s.y>Hh+30)continue;
    var lab=(B.dead?'💥 ':'🌉 ')+B.name+(B.dead?' – zničen':'');
    octx.strokeStyle='rgba(30,16,6,.85)';octx.fillStyle=B.dead?'#ff8a6a':'#e8ddc4';octx.strokeText(lab,s.x,s.y);octx.fillText(lab,s.x,s.y);
    if(!B.dead&&(act||dmg)){var bw=80;segBar(s.x-bw/2,s.y+5,bw,B.hp/B.maxhp,B.hp<B.maxhp*.35?'#ff5a40':'#ffb040');
      if(act){var t2=Math.round(B.hp)+' / '+B.maxhp;octx.strokeText(t2,s.x,s.y+24);octx.fillStyle='#ffe7a8';octx.fillText(t2,s.x,s.y+24);}}
    for(var k=0;k<B.ch.length;k++){var c=B.ch[k],sc=toScreen(c.x,brgH(c.x,c.z)+4,c.z);if(sc.z>1)continue;
      var t3='💣 '+Math.max(0,Math.ceil(BRG_WORK-c.t))+' s';octx.strokeStyle='rgba(30,16,6,.9)';octx.fillStyle='#ffc83c';octx.strokeText(t3,sc.x,sc.y-24);octx.fillText(t3,sc.x,sc.y-24);}
  }
  octx.restore();
}
function brgMini(c,S){
  if(!BRG.on)return;var X=function(v){return(v+HALF)/(2*HALF)*S;};
  c.save();c.lineCap='round';
  for(var i=0;i<BRG.list.length;i++){var B=BRG.list[i];if(!B.dead&&!brgSeen(B))continue;
    c.lineWidth=B.dead?2:3.2;c.strokeStyle=B.dead?'#ff5a40':'#f4ead0';c.setLineDash(B.dead?[3,3]:[]);
    B.lines.forEach(function(p){c.beginPath();for(var j=0;j<p.length;j+=2){j?c.lineTo(X(p[j]),X(p[j+1])):c.moveTo(X(p[j]),X(p[j+1]));}c.stroke();});
    if(B.dead){c.setLineDash([]);var x=X(B.x),y=X(B.z);c.lineWidth=2;c.beginPath();c.moveTo(x-4,y-4);c.lineTo(x+4,y+4);c.moveTo(x+4,y-4);c.lineTo(x-4,y+4);c.stroke();}}
  c.restore();
}
function brgFrame(rdt){   // kouř a plameny nad zničeným mostem (jen vizuál)
  if(!BRG.on||LOADING)return;
  for(var i=0;i<BRG.list.length;i++){var B=BRG.list[i];if(!B.dead||B.fx<=0)continue;
    B.fx-=rdt;if(!visNow(B.x,B.z))continue;
    B.fxt=(B.fxt||0)-rdt;if(B.fxt>0)continue;B.fxt=.35;
    var p=B.mn,n=p.length/2,j=Math.min(n-1,Math.floor(Math.random()*n)),x=p[2*j]+rnd(8),z=p[2*j+1]+rnd(8);
    puff(x,B.cy-1,z,0x2c2927,3,3.2,9);if(B.fx>12)fireLick(x,B.cy-1,z,2);}
}
window.__brg={get on(){return BRG.on;},get list(){return BRG.list;},get live(){return BRG.live;},get wet(){return BRG.wet;},get log(){return BRG.log;},get ms(){return BRG.ms;},get mesh(){return BRG.mesh;},
  die:function(i){brgDie(BRG.list[i],-1,false);},hurt:function(i,a,t){brgHurt(BRG.list[i],a,t);},h:function(x,z){return brgH(x,z);},dist:function(i,x,z){return brgDist(BRG.list[i],x,z);},
  near:function(x,z,R){return brgNear(x,z,R);},get sel(){return BRG.sel;},set sel(v){BRG.sel=v;},pick:function(x,y,p){return brgPick(x,y,p||14);}};
window.__ppLoaded.push('39-mosty');
