'use strict';
// Pražská poušť (beta2) – jádro hry, část 41-metro: metro (podzemní vrstva ve výřezu, vstupy do stanic, přesun pěchoty metrem), krok 5
// návrhu docs/beta2/DESIGN-KAMPAN.md. Klasický skript ve sdíleném globálním rozsahu (window.PPJS), viz CLAUDE.md „Orientace v betě“.
// Jen s novými daty (MAP2.on) a načteným data/transit/metro.json; bez nich (nebo ve staré mapě #legacy) je MET.on false a všechny háčky nic nedělají.
//
// DATA: data/transit/metro.json (linky A/B/C: osa [x,z,y,m], úseky s time_s, intervaly, stanice s hloubkou, dwell_s a vstupy; PID © ROPID, CC BY 4.0, upraveno)
//   a jen s příznakem mise metroD:true (nebo #boot {metroD:1} pro testy) data/transit/osm/metro_d.json (rozestavěná trasa D, OSM ODbL; stanice ve stavbě nemají
//   vstupy, každá má jeden zástupný vstup „výstavba“ v místě stanice, doby z time_s_estimated; Náměstí Míru a Pankrác splývají s existující stanicí podle jména).
//   Souřadnice v datech = svět W2, v bitvě − (WOX, WOZ). Data se čtou při startu (99-start: mapStart → metLoad → metData), otisk se přidá k window.__heights.sha.
// SÍŤ (metBuild): uzly = všechny stanice sítě (i mimo výřez, ty jen vedou čas), hrany = úseky linek (time_s). Použitelné jsou vstupy ležící ve výřezu (MET.E),
//   uzavřená stanice (Flora, GTFS bez provozu) je jen průjezdná. Trasa metRoute(a,b) = Dijkstra přes stavy (stanice, linka), deterministicky:
//   chůze k nástupišti 25 s + 2,4 s na metr hloubky, čekání ½ intervalu první linky (pracovní den, sedlo), součet time_s + zdržení ve stanicích po cestě,
//   přestup 120 s, chůze z nástupiště ven (jako na vstupu). Herní čas = reálný × MET_K (0,25): dojet jinak 4 minuty by byly pro bitvu zbytečně dlouhé,
//   se čtvrtinou je metro asi 2,5× rychlejší než chůze (pěšák 7,5 m/s), ale pořád má cenu (čekání, hloubka a přestupy). Minimum MET_MIN 6 s.
// PŘESUN: povel 'mt' {ids, a, b} (a = vstup nástupu, b = vstup cíle, jiná stanice): pěchota dojde ke vstupu a zmizí (metStow, záznam skupiny MET.G jako posádka
//   budovy), skupina = jednotky, které vstoupí do 15 s stejným vstupem do stejného cíle (jeden vlak, společný čas příjezdu). Po čase se vynoří u vstupu b (nové entity,
//   klíče mise se zachovají). Cestující se počítají do populace a (hlídaná výjimka v misTick) mezi živé jednotky týmu 0.
// BLOKACE: vstup je pro tým zablokovaný, když je do 25 m nepřátelská bojová jednotka (pozemní, se zbraní) a žádná vlastní (stav se přepočítá každých 0,5 s herního času).
//   Pěchota ke zablokovanému vstupu nenastoupí (rozkaz se zruší). Zablokuje-li se cíl za jízdy, vlak jede dál na nejbližší nezablokovaný vstup (nejdřív jiný vstup téže
//   stanice, jinak nejbližší stanice po trati, čas železnice × MET_K navíc) a vystoupí tam; není-li nezablokovaný vstup nikde, čekají v tunelu a každých 5 s to zkusí znovu.
// MINY: povel 'mn' {ids, en}: nejbližší pěšák (pěšák, ženista) dojde ke vstupu a ~10 s (MET_MW) pracuje, pak vstup zaminuje (nejvýš jedna mina na vstup). První cizí skupina,
//   která tímto vstupem projde (nastoupí nebo vystoupí), dostane 70 % maxhp každému (MET_MD), mina zmizí. Mina je vidět jen vlastnímu týmu.
// AI (metAi z aiTick): jednou za 60 s zaminuje nejbližší vstup u svého velitelství (jedním pěšákem) a pošle metrem skupinu pěchoty (≥ 2), která má před sebou daleký rozkaz
//   (amove / move ≥ 900 m) a metro (chůze ke vstupu + čas) by ji dovezlo do 60 % pěšího času. Jen simulace, žádná náhoda (SRND se nepoužívá).
// VIZUÁL (jen po snímku): jedna InstancedMesh portálů (konstrukce) + jedna značek M v barvě linky (2 draw cally), podzemní vrstva = tunely a stanice průsvitně (jedna síť
//   + jedna LineSegments spojnic, depthTest vypnutý) viditelná klávesou ` (Backquote), tlačítkem „Podzemí“ a automaticky při povelu Metrem.
//   Stavba sítě je mimo update, žádné alokace ve smyčce snímku.
var MET={alt:false,on:false,raw:null,rawD:null,wantD:false,dOn:false,L:[],S:[],E:[],G:[],adj:[],rt:{},nl:0,gid:0,mv:[0,0,0],sel:-1,org:-1,hov:-1,hT:0,ug:false,ugA:false,grp:null,ugM:null,cnM:null,pM:null,sM:null,ms:0,aiT:[0,0,0],uik:'',f1:'',attr:'',blkT:-1,lst:null,ux:null,uxT:'',cur:false,pu:false,pb:null,tipM:null};
var MET_K=.25,MET_MIN=6,MET_W0=25,MET_WD=2.4,MET_TR=120,MET_BR=25,MET_MW=10,MET_MD=.7,MET_JOIN=15,MET_IV=240,MET_AIT=60,MET_ENT=4,METMIN={soldier:1,engi:1};
// ---------- načtení dat ----------
function metFetch(u,what){return fetch(u,{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.text();})
  .catch(function(e){console.warn(what+' se nenačetlo, bitva bez metra:',e&&e.message);return null;});}
function metLoad(){   // 99-start: stahuje se jen s novými daty; trasa D jen s příznakem mise metroD (nebo #boot metroD:1)
  if(!MAP2.on)return Promise.resolve([null,null]);
  readBoot();var bm=typeof BOOT.mis2==='string'?misDef(BOOT.mis2):null;MET.wantD=!!(BOOT.metroD===1||(bm&&bm.metroD));
  return Promise.all([metFetch('data/transit/metro.json','Metro'),MET.wantD?metFetch('data/transit/osm/metro_d.json','Trasa D'):Promise.resolve(null)]);
}
function metNum(v,a,b){return typeof v==='number'&&isFinite(v)&&v>=a&&v<=b;}
function metAxis(a){var o=[];if(!Array.isArray(a))return o;for(var i=0;i<a.length&&i<4000;i++){var p=a[i];if(Array.isArray(p)&&metNum(p[0],-1e5,1e5)&&metNum(p[1],-1e5,1e5)&&metNum(p[2],-100,2000))o.push([p[0],p[1],p[2],p[3]|0]);}return o;}
function metLine(L,col,iv,segs){
  var sa=Array.isArray(L.station_axis)?L.station_axis.filter(function(v){return Number.isInteger(v);}):[];
  return {id:String(L.id||L.line).slice(0,3),col:/^#[0-9a-f]{6}$/i.test(col)?col:'#8899aa',iv:metNum(iv,30,1800)?iv:MET_IV,axis:metAxis(L.axis),sa:sa,
    stIds:(L.stations||[]).filter(function(s){return typeof s==='string';}),segs:segs};
}
function metData(a){
  var t=a&&a[0],td=a&&a[1],j;MET.raw=null;MET.rawD=null;
  if(MAP2.on&&MAP2.ok&&window.__heights&&typeof window.__heights.sha==='string')window.__heights.sha+='+m'+(t?m2Fnv(t).toString(16):'0')+'.'+(td?m2Fnv(td).toString(16):'0');   // MP: shoda dat metra
  if(!t||!MAP2.on)return;
  try{j=JSON.parse(t);}catch(e){console.warn('Metro: neplatný JSON');return;}
  if(!j||typeof j.format!=='string'||!Array.isArray(j.lines)||!Array.isArray(j.stations)){console.warn('Metro: nepodporovaný formát');return;}
  var R={lines:[],st:{}};
  j.lines.slice(0,6).forEach(function(L){
    if(!L||typeof L.id!=='string'||!Array.isArray(L.segments)||!Array.isArray(L.axis))return;
    var hw=L.headways&&L.headways.dny&&L.headways.dny.pracovni&&L.headways.dny.pracovni.sedlo,
      segs=L.segments.filter(function(s){return s&&typeof s.from==='string'&&typeof s.to==='string'&&metNum(s.time_s,5,1800);}).map(function(s){return {a:s.from,b:s.to,t:s.time_s};});
    var ln=metLine(L,L.color,hw&&hw.interval_s,segs);ln.id=L.id.slice(0,3);ln.name=typeof L.name==='string'?L.name.slice(0,30):'Linka '+L.id;R.lines.push(ln);});
  var lid={};R.lines.forEach(function(L){lid[L.id]=1;});
  j.stations.slice(0,200).forEach(function(s){
    if(!s||typeof s.id!=='string'||typeof s.name!=='string'||!metNum(s.x,-1e5,1e5)||!metNum(s.z,-1e5,1e5)||!Array.isArray(s.lines))return;
    var py={};if(s.by_line&&typeof s.by_line==='object')for(var k in s.by_line)if(lid[k]&&s.by_line[k]&&metNum(s.by_line[k].y,-100,2000))py[k]=s.by_line[k].y;
    R.st[s.id]={id:s.id,name:s.name.slice(0,40),x:s.x,z:s.z,depth:metNum(s.depth_m,0,150)?s.depth_m:15,dwell:metNum(s.dwell_s,0,300)?s.dwell_s:25,closed:!!s.closed_in_gtfs,
      lines:s.lines.filter(function(q){return lid[q];}),py:py,ents:(Array.isArray(s.entrances)?s.entrances:[]).slice(0,40).filter(function(e){return e&&typeof e.name==='string'&&metNum(e.x,-1e5,1e5)&&metNum(e.z,-1e5,1e5);}).map(function(e){return {n:e.name.slice(0,8),x:e.x,z:e.z};})};});
  if(!R.lines.length||!Object.keys(R.st).length){console.warn('Metro: žádné linky nebo stanice');return;}
  MET.raw=R;
  if(td)try{var d=JSON.parse(td);
    if(d&&d.line==='D'&&Array.isArray(d.stations)&&Array.isArray(d.segments)){
      var segD=d.segments.filter(function(s){return s&&typeof s.from==='string'&&typeof s.to==='string'&&metNum(s.time_s_estimated,5,1800);}).map(function(s){return {a:s.from,b:s.to,t:s.time_s_estimated};});
      var ln2=metLine(d,d.color,300,segD);ln2.id='D';ln2.name='Linka D (ve stavbě)';ln2.stIds=d.stations.map(function(s){return s&&s.id;}).filter(function(s){return typeof s==='string';});
      var sts=d.stations.slice(0,20).filter(function(s){return s&&typeof s.id==='string'&&typeof s.name==='string'&&metNum(s.x,-1e5,1e5)&&metNum(s.z,-1e5,1e5);}).map(function(s){
        return {id:s.id,name:s.name.slice(0,40),x:s.x,z:s.z,depth:metNum(s.depth_m,0,150)?Math.max(0,s.depth_m):20,y:metNum(s.y,-100,2000)?s.y:null,status:typeof s.status==='string'?s.status.slice(0,12):''};});
      if(sts.length&&ln2.axis.length&&segD.length)MET.rawD={line:ln2,st:sts};}}catch(e2){console.warn('Metro: neplatný JSON trasy D');}
}
// ---------- stavba sítě ----------
function metWalk(S){return MET_W0+MET_WD*Math.max(3,S.depth);}
function metL0(S){return MET.L[S.lines.length?S.lines[0]:0]||MET.L[0];}   // první linka stanice (záloha při prázdném seznamu linek)
function metCol(S){var L=metL0(S);return L?L.col:'#2fbf8f';}
function metBuild(){   // síť podle aktivních linek (A, B, C a podle MET.dOn trasa D); volá metInit a metReset (jen když se D změnilo)
  metDispose();
  MET.S=[];MET.E=[];MET.adj=[];MET.L=[];MET.rt={};MET.on=false;MET.nl=0;MET.G=[];MET.sel=-1;MET.org=-1;MET.lst=null;MET.uik='';
  var R=MET.raw;if(!R||!MAP2.on||!MAP2.ok||!MAPD)return;
  var t0=performance.now(),SI={},byName={};
  R.lines.forEach(function(L){MET.L.push(L);});
  var useD=!!(MET.rawD&&MET.dOn);if(useD)MET.L.push(MET.rawD.line);
  MET.nl=MET.L.length;
  var lix={};MET.L.forEach(function(L,li){lix[L.id]=li;});
  Object.keys(R.st).sort().forEach(function(id){var s=R.st[id],S={i:MET.S.length,id:id,name:s.name,x:s.x-WOX,z:s.z-WOZ,depth:s.depth,dwell:s.closed?0:s.dwell,closed:s.closed,lines:s.lines.map(function(q){return lix[q];}).filter(function(q){return q!==undefined;}),
    eis:[],py:s.py,wx:s.x,wz:s.z,ents:s.ents,d:false};SI[id]=S.i;byName[s.name]=S.i;MET.S.push(S);MET.adj.push([]);});
  if(useD){var dl=lix.D;MET.rawD.st.forEach(function(s){
    var ex=byName[s.name];
    if(ex!==undefined){SI[s.id]=ex;MET.S[ex].lines.push(dl);MET.S[ex].pyD=s.y;return;}
    var S={i:MET.S.length,id:s.id,name:s.name,x:s.x-WOX,z:s.z-WOZ,depth:s.depth,dwell:25,closed:false,lines:[dl],eis:[],py:{D:s.y===null?0:s.y},wx:s.x,wz:s.z,ents:[{n:'výstavba',x:s.x,z:s.z}],d:true};
    SI[s.id]=S.i;MET.S.push(S);MET.adj.push([]);});}
  MET.L.forEach(function(L,li){L.segs.forEach(function(g){var a=SI[g.a],b=SI[g.b];if(a===undefined||b===undefined||a===b)return;
    MET.adj[a].push({to:b,li:li,t:g.t});MET.adj[b].push({to:a,li:li,t:g.t});});});
  // vstupy ve výřezu (jen otevřené stanice), bod pro chůzi = nejbližší volné místo
  MET.S.forEach(function(S){if(S.closed)return;S.ents.forEach(function(e,ek){
    var x=e.x-WOX,z=e.z-WOZ;if(Math.abs(x)>HALF-45||Math.abs(z)>HALF-45)return;
    var q=findFree(x,z,1.5,40);
    var E={i:MET.E.length,s:S.i,n:e.n,id:S.id+'.'+ek,x:x,z:z,ex:q[0],ez:q[1],y:H(q[0],q[1]),mine:-1,cnt:[0,0,0],d:S.d};
    MET.E.push(E);S.eis.push(E.i);});});
  MET.S.forEach(function(S){var n=S.eis.length,sx=0,sz=0,sy=0;S.cx=0;S.cz=0;S.cy=0;if(!n)return;S.eis.forEach(function(ei){var E=MET.E[ei];sx+=E.ex;sz+=E.ez;sy=Math.max(sy,E.y);});S.cx=sx/n;S.cz=sz/n;S.cy=sy;});   // těžiště vstupů ve výřezu: kotva jediného popisku stanice
  MET.on=MET.E.length>0;
  metMeshes();
  if(MET.on){var a=['Jízdní řády PID © ROPID, CC BY 4.0 (upraveno)'];if(useD)a.push('trasa D: © přispěvatelé OpenStreetMap, ODbL');MET.attr='Metro: '+a.join('; ');}else MET.attr='';
  if(typeof W2!=='undefined'&&W2.attrX)W2.attrX('metro',MET.on?MET.attr:null);
  var bt=$('metbtn');if(bt)bt.hidden=!MET.on;
  MET.ms=performance.now()-t0;
}
function metInit(){   // init (99-start) po buildNav: základní síť A/B/C (D jen když ji chce mise z #boot)
  MET.dOn=!!(MET.rawD&&MET.wantD);
  metBuild();
}
function metReset(){   // newGame: žádní cestující a miny, trasa D podle mise
  var d=!!(MET.rawD&&MISSEL&&MISSEL.metroD)||!!(MET.rawD&&BOOT.metroD===1);
  if(d!==MET.dOn){MET.dOn=d;metBuild();}
  if(MISSEL&&MISSEL.metroD&&!MET.rawD&&!LOADING)msg('Data trasy D se nenačetla, mise běží bez ní.',5000);
  MET.G=[];MET.gid=0;MET.mv=[0,0,0];MET.sel=-1;MET.org=-1;MET.aiT=[0,0,0];MET.uik='';MET.lst=null;MET.blkT=-1;
  MET.E.forEach(function(E){E.mine=-1;E.cnt[0]=E.cnt[1]=E.cnt[2]=0;});
}
// ---------- trasa (Dijkstra přes stavy stanice × linka) ----------
function metRoute(sa,sb){
  var key=sa*512+sb,c=MET.rt[key];if(c!==undefined)return c;
  var NL=MET.nl,NS=MET.S.length,N=NS*NL,d=new Float64Array(N).fill(1e18),pv=new Int32Array(N).fill(-1),dn=new Uint8Array(N),A=MET.S[sa],B=MET.S[sb],i,q,res=null;
  A.lines.forEach(function(li){d[sa*NL+li]=metWalk(A)+MET.L[li].iv/2;});
  for(;;){
    var bi=-1,bd=1e17;for(i=0;i<N;i++)if(!dn[i]&&d[i]<bd){bd=d[i];bi=i;}
    if(bi<0)break;dn[bi]=1;
    var s=(bi/NL)|0,li=bi%NL,S=MET.S[s],ad=MET.adj[s];
    for(i=0;i<ad.length;i++){var e=ad[i];if(e.li!==li)continue;var nq=e.to*NL+li,nd=bd+e.t+MET.S[e.to].dwell;if(nd<d[nq]-1e-9){d[nq]=nd;pv[nq]=bi;}}
    for(q=0;q<S.lines.length;q++){var l2=S.lines[q];if(l2===li)continue;var n2=s*NL+l2,nd2=bd+MET_TR;if(nd2<d[n2]-1e-9){d[n2]=nd2;pv[n2]=bi;}}
  }
  var best=-1,bv=1e17;
  B.lines.forEach(function(l){var st=sb*NL+l;if(d[st]<bv-1e-9){bv=d[st];best=st;}});
  if(best>=0){
    var path=[],cur=best;while(cur>=0){path.push([(cur/NL)|0,cur%NL]);cur=pv[cur];}path.reverse();
    var tr=0;for(i=1;i<path.length;i++)if(path[i][1]!==path[i-1][1])tr++;
    var t=bv-B.dwell+metWalk(B),iv0=MET.L[path[0][1]].iv;
    res={t:t,path:path,tr:tr,rail:Math.max(0,t-metWalk(A)-iv0/2-metWalk(B)),stops:path.length-1};}
  MET.rt[key]=res;return res;
}
function metGT(sa,sb){var r=sa===sb?null:metRoute(sa,sb);return r?Math.max(MET_MIN,r.t*MET_K):-1;}   // herní čas přesunu (s), −1 = bez trasy
// ---------- blokace a miny ----------
function metBlkUpd(){   // počty bojových jednotek týmů do MET_BR od vstupu (jen pozemní se zbraní), voláno z metSim jednou za 15 ticků
  var E=MET.E,n=E.length,i,j,e,q;
  for(i=0;i<n;i++){q=E[i].cnt;q[0]=q[1]=q[2]=0;}
  for(j=0;j<ents.length;j++){e=ents[j];if(e.dead||e.b||e.osm||e.team>2||e.team<0||!e.def.dmg||e.def.air)continue;
    for(i=0;i<n;i++){q=E[i];var dx=e.x-q.ex,dz=e.z-q.ez;if(dx<=MET_BR&&dx>=-MET_BR&&dz<=MET_BR&&dz>=-MET_BR&&dx*dx+dz*dz<=MET_BR*MET_BR)q.cnt[e.team]++;}}
}
function metBlocked(E,team){var c=E.cnt;if(c[team]>0)return false;for(var t=0;t<3;t++)if(t!==team&&c[t]>0)return true;return false;}
function metFoes(E,team){var n=0;for(var t=0;t<3;t++)if(t!==team)n+=E.cnt[t];return n;}
function metMine(E,G){   // cizí skupina G prošla zaminovaným vstupem E
  var mt=E.mine,n=G.recs.length,dead=0,i;E.mine=-1;G.hit=true;
  for(i=G.recs.length-1;i>=0;i--){var r=G.recs[i];r.hp-=r.maxhp*MET_MD;if(r.hp<=0){G.recs.splice(i,1);dead++;RSTAT[G.team===ME?0:1]++;}}
  if(!LOADING){boom(E.ex,E.ez,1.5,9,0xff8a3a);boom(E.ex+2,E.ez-1,3,6,0xffc060);shake=Math.max(shake,.2);auCollapse(E.ex,E.ez,18);
    if(G.team===ME)msg('💥 Skupina narazila u vstupu '+MET.S[E.s].name+' na minu: '+n+' jednotek zraněno, '+dead+' padlo',4000);
    else if(mt===ME)msg('💥 Mina u vstupu '+MET.S[E.s].name+' zasáhla nepřátelskou skupinu ('+n+' jednotek, '+dead+' padlo)',4000);}
  MET.uik='';
}
function metFall(E,team){   // nejbližší nezablokovaný vstup: stejná stanice, jinak nejmenší čas železnice (potom vzdálenost, potom pořadí)
  var best=-1,bs=1e18;
  for(var i=0;i<MET.E.length;i++){var q=MET.E[i];if(i===E.i||metBlocked(q,team))continue;
    var rail=0;if(q.s!==E.s){var r=metRoute(E.s,q.s);if(!r)continue;rail=r.rail;}
    var sc=rail*1e4+Math.hypot(q.x-E.x,q.z-E.z);if(sc<bs-1e-9){bs=sc;best=i;}}
  return best;
}
// ---------- vstup a výstup ----------
function metDrop(u){u.order=null;u.path=null;u.goal=null;u.pending=false;}
function metStow(u,Ea,Eb,goal){   // pěšák zmizí v síti
  var tm=u.team,G=null,i;
  for(i=MET.G.length-1;i>=0;i--){var g=MET.G[i];if(g.team===tm&&g.a===Ea.i&&g.b===Eb.i&&time-g.t0<=MET_JOIN){G=g;break;}}
  if(!G){var T=metGT(Ea.s,Eb.s);if(T<0){metDrop(u);return;}
    G={id:MET.gid++,team:tm,a:Ea.i,b:Eb.i,t0:time,t1:time+T,recs:[],hit:false,rr:0,goal:goal||null};MET.G.push(G);}
  var rec={type:u.type,hp:u.hp,maxhp:u.maxhp,xp:u.xp||0,vet:u.vet||0,id:u.id,sel:selection.indexOf(u)>=0};if(u.mk)rec.mk=u.mk;if(u.mg)rec.mg=u.mg;
  u.dead=true;u.id=-u.id;u.order=null;u.target=null;u.path=null;u.goal=null;scene.remove(u.mesh);ugFree(u.mesh);   // záporné id mrtvé entity uvolní číslo pro návrat z metra (skupiny GRP, výběr)
  i=selection.indexOf(u);if(i>=0){selection.splice(i,1);refreshPanel();}
  if(G.hit){rec.hp-=rec.maxhp*MET_MD;if(rec.hp<=0)RSTAT[tm===ME?0:1]++;else G.recs.push(rec);}
  else{G.recs.push(rec);if(Ea.mine>=0&&Ea.mine!==tm)metMine(Ea,G);}
  if(!G.recs.length){i=MET.G.indexOf(G);if(i>=0)MET.G.splice(i,1);}
  else if(tm===ME&&G.recs.length===1&&!LOADING)msg('🚇 '+MET.S[Ea.s].name+' → '+MET.S[Eb.s].name+': přesun asi '+Math.round(G.t1-G.t0)+' s',2200);
}
function metExit(G){
  var E=MET.E[G.b],tm=G.team,i;
  if(!E){MET.G.splice(MET.G.indexOf(G),1);return;}
  if(metBlocked(E,tm)){
    var f=metFall(E,tm);
    if(f<0){G.t1=time+5;return;}   // všude zablokováno: čekají v tunelu
    var E2=MET.E[f];G.rr++;
    if(E2.s!==E.s){var r=metRoute(E.s,E2.s);G.b=f;G.t1=time+Math.max(3,(r?r.rail:20)*MET_K);if(tm===ME&&!LOADING)msg('🚇 Vstup '+MET.S[E.s].name+' je zablokovaný, vlak jede dál do stanice '+MET.S[E2.s].name,3500);return;}
    G.b=f;E=E2;
  }
  if(E.mine>=0&&E.mine!==tm)metMine(E,G);
  var k=0,n=G.recs.length,rs=false;
  for(i=0;i<n;i++){var rc=G.recs[i],a=k*2.399+i,rr=1.6+1.15*Math.sqrt(k++),q=findFree(E.ex+Math.cos(a)*rr,E.ez+Math.sin(a)*rr,1,24);
    var e=spawn(rc.type,tm,q[0],q[1]);if(rc.id>0)e.id=rc.id;e.maxhp=rc.maxhp;e.hp=Math.max(1,rc.hp);e.xp=rc.xp;e.vet=rc.vet;if(rc.mk)e.mk=rc.mk;if(rc.mg)e.mg=rc.mg;
    if(G.goal)e.order={type:'amove',x:G.goal[0],z:G.goal[1]};
    if(tm===ME&&rc.sel&&selection.indexOf(e)<0){selection.push(e);rs=true;}
    MET.mv[tm]++;}
  if(rs)refreshPanel();
  if(n&&tm===ME&&!LOADING){msg('🚇 Metro '+MET.S[E.s].name+': vystoupilo '+n+' jednotek',2500);auChime('ready');}
  MET.G.splice(MET.G.indexOf(G),1);MET.uik='';
}
function metSim(){   // update (65), každý tick
  if(!MET.on)return;
  if(tickNo%15===0)metBlkUpd();
  if(!MET.G.length)return;
  var L=MET.G.slice();
  for(var i=0;i<L.length;i++){var G=L[i];if(time>=G.t1)metExit(G);}
}
function metPop(team){var n=0;for(var i=0;i<MET.G.length;i++)if(MET.G[i].team===team)n+=MET.G[i].recs.length;return n;}
function metMis(k,x,z,r){   // misCount (80-mise): cestující s klíčem mise
  for(var i=0;i<MET.G.length;i++){var G=MET.G[i],E=MET.E[G.b];for(var j=0;j<G.recs.length;j++){var c=G.recs[j];if(c.mk===k||c.mg===k)misC1(G.team,E?E.ex:0,E?E.ez:0,c.hp,c.maxhp,x,z,r);}}
}
// rozkazy jednotek (update): 'metro' dojít ke vstupu a zmizet, 'mine' dojít a ~10 s pracovat
function metAI(u,dt){
  var o=u.order,Ea=MET.E[o.a],Eb=MET.E[o.b];
  if(!MET.on||!Ea||!Eb||u.type==='hero'){metDrop(u);return;}
  if(metBlocked(Ea,u.team)){if(u.team===ME&&!LOADING){msg('Vstup '+MET.S[Ea.s].name+' je zablokovaný nepřítelem.',2500);auChime('deny');}metDrop(u);return;}
  var dx=u.x-Ea.ex,dz=u.z-Ea.ez;
  if(dx*dx+dz*dz<MET_ENT*MET_ENT){metStow(u,Ea,Eb,o.goal);return;}
  goTo(u,Ea.ex,Ea.ez);
  if(followPath(u,dt,1.2)&&!u.pending){if(dx*dx+dz*dz<81){metStow(u,Ea,Eb,o.goal);return;}
    if(++o.n>3)metDrop(u);else requestPath(u,Ea.ex,Ea.ez);}
}
function metMineAI(u,dt){
  var o=u.order,E=MET.E[o.en];
  if(!MET.on||!E||E.mine>=0||!METMIN[u.type]){metDrop(u);return;}
  var dx=u.x-E.ex,dz=u.z-E.ez;
  if(dx*dx+dz*dz>MET_ENT*MET_ENT*2.2){goTo(u,E.ex,E.ez);if(followPath(u,dt,1.2)&&!u.pending&&dx*dx+dz*dz>64){if(++o.n>3)metDrop(u);else requestPath(u,E.ex,E.ez);}return;}
  u.path=null;u.goal=null;u.pending=false;u.target=null;
  u.mw=(u.mw||0)+dt;
  if(u.mw>=MET_MW){E.mine=u.team;u.mw=0;u.order=null;MET.uik='';if(u.team===ME&&!LOADING){msg('💣 Vstup '+MET.S[E.s].name+' ('+E.n+') je zaminovaný',2500);auChime('ready');}}
}
// ---------- povely (execCmd) ----------
function metEnt(c,k){var i=c[k];return (typeof i==='number'&&Math.floor(i)===i&&i>=0&&i<MET.E.length)?MET.E[i]:null;}
function metCmdGo(team,c){   // 'mt': pěchota ids dojde ke vstupu a, vystoupí u vstupu b
  if(!MET.on)return false;var A=metEnt(c,'a'),B=metEnt(c,'b');if(!A||!B||A.s===B.s)return false;
  var us=cmdEnts(team,c.ids,false).filter(function(u){return infOk(u.type)&&!u.hero;});if(!us.length)return false;
  if(metGT(A.s,B.s)<0||metBlocked(A,team))return false;
  var goal=(isNum(c.x)&&isNum(c.z)&&Math.abs(c.x)<=HALF&&Math.abs(c.z)<=HALF&&!HUMAN[team])?[c.x,c.z]:null;
  us.forEach(function(u){u.order={type:'metro',a:A.i,b:B.i,n:0,goal:goal};u.target=null;u.goal=null;u.path=null;u.hold=false;});
  return true;
}
function metCmdMine(team,c){   // 'mn': nejbližší ženista nebo pěšák ids zaminuje vstup en
  if(!MET.on)return false;var E=metEnt(c,'en');if(!E||E.mine>=0)return false;
  var us=cmdEnts(team,c.ids,false).filter(function(u){return METMIN[u.type];});if(!us.length)return false;
  var bu=null,bd=1e18;us.forEach(function(u){var d=Math.hypot(u.x-E.ex,u.z-E.ez);if(d<bd-1e-9||(Math.abs(d-bd)<=1e-9&&u.id<bu.id)){bd=d;bu=u;}});
  bu.order={type:'mine',en:E.i,n:0};bu.mw=0;bu.target=null;bu.goal=null;bu.path=null;bu.hold=false;return true;
}
// ---------- AI (aiTick) ----------
function metAi(hq,fight){
  if(!MET.on||MET.aiT[AIT]>time)return;
  var T=AIT,i,j,u,E;MET.aiT[T]=time+MET_AIT;
  // a) mina u vstupu poblíž velitelství (jednou za cooldown, nejvýš 2 vlastní miny, jen když už se někdo blíží nebo po 4 minutách)
  var own=0;for(i=0;i<MET.E.length;i++)if(MET.E[i].mine===T)own++;
  if(own<2&&time>120){
    var be=null,bd=700;for(i=0;i<MET.E.length;i++){E=MET.E[i];if(E.mine>=0)continue;var d=Math.hypot(E.ex-hq.x,E.ez-hq.z);if(d<bd){bd=d;be=E;}}
    if(be){var pend=false;for(i=0;i<fight.length;i++)if(fight[i].order&&fight[i].order.type==='mine')pend=true;
      if(!pend){var bu=null,ud=1e18;for(i=0;i<fight.length;i++){u=fight[i];if(!METMIN[u.type]||u.aiop||(u.order&&u.order.type!=='amove'&&u.order.type!=='move'))continue;var d2=Math.hypot(u.x-be.ex,u.z-be.ez);if(d2<ud&&d2<500){ud=d2;bu=u;}}
        if(bu){bu.order={type:'mine',en:be.i,n:0};bu.aisc=time+120;bu.mw=0;bu.target=null;bu.goal=null;bu.path=null;return;}}}}
  // b) metro: skupina pěchoty s daleký rozkazem
  var cand=[];
  for(i=0;i<fight.length;i++){u=fight[i];if(!infOk(u.type)||u.aiop||!u.order||(u.order.type!=='amove'&&u.order.type!=='move')||!isNum(u.order.x))continue;
    if(Math.hypot(u.order.x-u.x,u.order.z-u.z)>=900)cand.push(u);}
  if(cand.length<2)return;
  var c0=cand[0],tx=c0.order.x,tz=c0.order.z,grp=cand.filter(function(q){return Math.hypot(q.order.x-tx,q.order.z-tz)<80&&Math.hypot(q.x-c0.x,q.z-c0.z)<140;});
  if(grp.length<2)return;
  var cx=0,cz=0;grp.forEach(function(q){cx+=q.x;cz+=q.z;});cx/=grp.length;cz/=grp.length;
  var ea=null,ed=500;for(i=0;i<MET.E.length;i++){E=MET.E[i];if(metBlocked(E,T))continue;var da=Math.hypot(E.ex-cx,E.ez-cz);if(da<ed){ed=da;ea=E;}}
  if(!ea)return;
  var eb=null,gd=600;for(i=0;i<MET.E.length;i++){E=MET.E[i];if(E.s===ea.s||metBlocked(E,T))continue;var dg=Math.hypot(E.ex-tx,E.ez-tz);if(dg<gd){gd=dg;eb=E;}}
  if(!eb)return;
  var gt=metGT(ea.s,eb.s);if(gt<0)return;
  var spd=grp[0].def.speed||7.5,walk=Math.hypot(tx-cx,tz-cz)/spd,metro=ed/spd+gt+gd/spd;
  if(metro>walk*.6)return;
  for(j=0;j<grp.length;j++){u=grp[j];u.order={type:'metro',a:ea.i,b:eb.i,n:0,goal:[tx,tz]};u.aisc=time+120;   // aisc: aiPlan jim cestou ke vstupu rozkaz nepřepíše
  u.target=null;u.goal=null;u.path=null;}
}
// ---------- otisk a uložení ----------
function metHash(h){
  var i,j,G;h=hsW(h,MET.G.length);
  for(i=0;i<MET.G.length;i++){G=MET.G[i];h=hsW(h,G.team);h=hsW(h,G.a);h=hsW(h,G.b);h=hsN(h,G.t1);h=hsW(h,G.hit?1:0);h=hsW(h,G.recs.length);
    for(j=0;j<G.recs.length;j++){h=hsS(h,G.recs[j].type);h=hsN(h,G.recs[j].hp);}}
  for(i=0;i<MET.E.length;i++)if(MET.E[i].mine>=0){h=hsW(h,i);h=hsW(h,MET.E[i].mine);}
  h=hsW(h,MET.mv[0]);h=hsW(h,MET.mv[1]);h=hsW(h,MET.mv[2]);
  for(i=0;i<ents.length;i++){var e=ents[i],o=e.order;if(e.dead||!o||(o.type!=='metro'&&o.type!=='mine'))continue;h=hsW(h,e.id);h=hsW(h,o.a|0);h=hsW(h,o.en|0);h=hsN(h,e.mw||0);}
  return h;
}
function metSave(){
  if(!MET.on)return undefined;
  var g=MET.G.map(function(G){return [G.team,MET.E[G.a].id,MET.E[G.b].id,+(G.t1-time).toFixed(2),+(time-G.t0).toFixed(2),G.hit?1:0,
    G.recs.map(function(r){return [r.type,Math.max(1,Math.round(r.hp)),Math.round(r.maxhp),+(+r.xp||0).toFixed(2),r.vet|0,r.mk||'',r.mg||''];}),G.goal?[+G.goal[0].toFixed(1),+G.goal[1].toFixed(1)]:0];}),m=[];
  MET.E.forEach(function(E){if(E.mine>=0)m.push([E.id,E.mine]);});
  if(!g.length&&!m.length&&!MET.mv[0]&&!MET.mv[1]&&!MET.mv[2])return undefined;
  return {g:g,m:m,mv:MET.mv.slice()};
}
function metRestore(o){   // loadGame po obnovení entit; starý save bez pole met = bez cestujících a min
  if(!MET.on||!o||typeof o!=='object')return;
  var byId={};MET.E.forEach(function(E){byId[E.id]=E;});
  if(Array.isArray(o.mv))for(var t=0;t<3;t++)MET.mv[t]=isNum(o.mv[t])&&o.mv[t]>=0?Math.floor(o.mv[t]):0;
  if(Array.isArray(o.m))o.m.slice(0,400).forEach(function(q){if(Array.isArray(q)&&Object.prototype.hasOwnProperty.call(byId,q[0])&&(q[1]===0||q[1]===1||q[1]===2))byId[q[0]].mine=q[1];});
  if(Array.isArray(o.g))o.g.slice(0,200).forEach(function(q){
    if(!Array.isArray(q)||!(q[0]===0||q[0]===1||q[0]===2)||!Object.prototype.hasOwnProperty.call(byId,q[1])||!Object.prototype.hasOwnProperty.call(byId,q[2])||!isNum(q[3])||!isNum(q[4])||!Array.isArray(q[6]))return;
    var recs=[];q[6].slice(0,60).forEach(function(r){
      if(!Array.isArray(r)||!infOk(r[0])||!isNum(r[1])||r[1]<=0||!isNum(r[2])||r[2]<=0)return;
      var c={type:r[0],hp:Math.min(r[1],r[2]),maxhp:r[2],xp:isNum(r[3])?r[3]:0,vet:Math.max(0,Math.min(3,r[4]|0))};if(MISSEL){var k1=misKeyOk(r[5]),k2=misKeyOk(r[6]);if(k1)c.mk=k1;if(k2)c.mg=k2;}recs.push(c);});
    if(!recs.length)return;
    MET.G.push({id:MET.gid++,team:q[0],a:byId[q[1]].i,b:byId[q[2]].i,t0:time-Math.max(0,q[4]),t1:time+Math.max(0,q[3]),recs:recs,hit:q[5]===1,rr:0,goal:(Array.isArray(q[7])&&isNum(q[7][0])&&isNum(q[7][1])&&Math.abs(q[7][0])<9e3&&Math.abs(q[7][1])<9e3)?[q[7][0],q[7][1]]:null});});
  MET.uik='';
}
// ---------- vizuál: portály, podzemní vrstva (stavba sítě, po startu / při změně linky D) ----------
var _MPos=new THREE.Vector3(),_MQ=new THREE.Quaternion(),_MS=new THREE.Vector3(1.7,1.7,1.7),_MM=new THREE.Matrix4(),_MEu=new THREE.Euler(),_MCol=new THREE.Color();
function metBox(parts,w,h,d,x,y,z,hex){
  var g=new THREE.BoxGeometry(w,h,d);g.translate(x,y,z);var c=new THREE.Color(hex),a=new Float32Array(g.attributes.position.count*3);
  for(var i=0;i<a.length;i+=3){a[i]=c.r;a[i+1]=c.g;a[i+2]=c.b;}g.setAttribute('color',new THREE.BufferAttribute(a,3));parts.push(g);
}
function metMeshes(){
  var n=MET.E.length,i;
  if(!n)return;
  MET.grp=new THREE.Group();MET.grp.name='metro';scene.add(MET.grp);
  // portály: konstrukce (šedá, osvětlená) a značka M v barvě linky (instanceColor)
  var parts=[];
  metBox(parts,3.6,.5,4.6,0,.25,0,0x6e6a63);metBox(parts,3.2,2.6,.35,0,1.8,-2,0x8d887c);metBox(parts,.3,2.6,4,-1.55,1.8,0,0x8d887c);metBox(parts,.3,2.6,4,1.55,1.8,0,0x8d887c);
  metBox(parts,3.9,.3,5.1,0,3.25,0,0x4a4741);metBox(parts,.3,7.6,.3,2.1,3.8,2.2,0x55524c);
  var sg=mergeGeometries(parts);parts.forEach(function(g){g.dispose();});
  var sm=fogPatch(new THREE.MeshLambertMaterial({vertexColors:true}));
  var pm=new THREE.InstancedMesh(sg,sm,n);pm.name='metro-portaly';pm.castShadow=false;pm.receiveShadow=true;
  var sgA=new THREE.BoxGeometry(2.4,2.4,.25),sgB=new THREE.BoxGeometry(.25,2.4,2.4);sgA.translate(2.1,7.4,2.2);sgB.translate(2.1,7.4,2.2);   // totem s M: dvě desky do kříže, vidět ze všech stran
  var sgn=mergeGeometries([sgA,sgB]);sgA.dispose();sgB.dispose();
  var sn=new THREE.InstancedMesh(sgn,fogPatch(new THREE.MeshLambertMaterial({color:0xffffff})),n);sn.name='metro-znacky';sn.castShadow=false;
  for(i=0;i<n;i++){var E=MET.E[i],S=MET.S[E.s];_MPos.set(E.ex,E.y,E.ez);_MEu.set(0,((E.i*37)%8)*Math.PI/4,0);_MQ.setFromEuler(_MEu);_MM.compose(_MPos,_MQ,_MS);pm.setMatrixAt(i,_MM);sn.setMatrixAt(i,_MM);
    _MCol.set(metCol(S));sn.setColorAt(i,_MCol);}
  pm.instanceMatrix.needsUpdate=true;sn.instanceMatrix.needsUpdate=true;if(sn.instanceColor)sn.instanceColor.needsUpdate=true;
  MET.grp.add(pm);MET.grp.add(sn);MET.pM=pm;MET.sM=sn;
  // podzemní vrstva: tunely (stuha po ose) a stanice (kvádry) v jedné síti, spojnice vstup → stanice v jedné LineSegments
  var P=[],C=[],I=[],nv=0,col=new THREE.Color();
  function quad(a,b,c,d,hex){col.set(hex);[a,b,c,d].forEach(function(v){P.push(v[0],v[1],v[2]);C.push(col.r,col.g,col.b);});I.push(nv,nv+1,nv+2,nv,nv+2,nv+3);nv+=4;}
  var lim=HALF+60;
  MET.L.forEach(function(L){
    var ax=L.axis,m=ax.length;
    for(var j=0;j+1<m;j++){var a0=ax[j],a1=ax[j+1],x0=a0[0]-WOX,z0=a0[1]-WOZ,x1=a1[0]-WOX,z1=a1[1]-WOZ;
      if((Math.abs(x0)>lim&&Math.abs(x1)>lim)||(Math.abs(z0)>lim&&Math.abs(z1)>lim))continue;
      var dx=x1-x0,dz=z1-z0,l=Math.hypot(dx,dz);if(l<.05)continue;var nx=-dz/l*2.8,nz=dx/l*2.8;
      quad([x0-nx,a0[2],z0-nz],[x0+nx,a0[2],z0+nz],[x1+nx,a1[2],z1+nz],[x1-nx,a1[2],z1-nz],L.col);}
  });
  MET.S.forEach(function(S){
    if(Math.abs(S.x)>lim||Math.abs(S.z)>lim)return;
    S.lines.forEach(function(li){var L=MET.L[li],k=L.stIds.indexOf(S.id),y=S.py[L.id],tx=1,tz=0;
      if(y===undefined){var q=S.pyD;y=q===undefined||q===null?H(S.x,S.z)-S.depth:q;}
      if(k>=0&&L.sa[k]!==undefined&&L.axis.length){var ia=L.sa[k],p0=L.axis[Math.max(0,ia-1)],p1=L.axis[Math.min(L.axis.length-1,ia+1)];if(p0&&p1){var ex=p1[0]-p0[0],ez=p1[1]-p0[1],el=Math.hypot(ex,ez);if(el>.1){tx=ex/el;tz=ez/el;}}}
      var nx=-tz,nz=tx,hl=55,hw=6,top=y+4.2,bot=y-3,xx=S.x,zz=S.z;
      var c0=[xx-tx*hl-nx*hw,xx-tx*hl+nx*hw,xx+tx*hl+nx*hw,xx+tx*hl-nx*hw],c1=[zz-tz*hl-nz*hw,zz-tz*hl+nz*hw,zz+tz*hl+nz*hw,zz+tz*hl-nz*hw];
      quad([c0[0],top,c1[0]],[c0[1],top,c1[1]],[c0[2],top,c1[2]],[c0[3],top,c1[3]],0xe8e2d0);
      for(var s=0;s<4;s++){var s2=(s+1)%4;quad([c0[s],bot,c1[s]],[c0[s2],bot,c1[s2]],[c0[s2],top,c1[s2]],[c0[s],top,c1[s]],L.col);}});
  });
  if(I.length){
    var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('color',new THREE.Float32BufferAttribute(C,3));g.setIndex(I);g.computeBoundingSphere();
    var m=new THREE.Mesh(g,new THREE.MeshBasicMaterial({vertexColors:true,transparent:true,opacity:.62,depthTest:false,depthWrite:false,side:THREE.DoubleSide}));
    m.name='metro-podzemi';m.renderOrder=9;m.frustumCulled=false;m.visible=false;MET.grp.add(m);MET.ugM=m;}
  var lp=[];
  MET.E.forEach(function(E){var S=MET.S[E.s],L=metL0(S),y=S.py[L.id];if(y===undefined)y=S.pyD!==undefined&&S.pyD!==null?S.pyD:E.y-S.depth;lp.push(E.ex,E.y+.5,E.ez,S.x,y,S.z);});
  var lg=new THREE.BufferGeometry();lg.setAttribute('position',new THREE.Float32BufferAttribute(lp,3));lg.computeBoundingSphere();
  var ln=new THREE.LineSegments(lg,new THREE.LineBasicMaterial({color:0xbfeaff,transparent:true,opacity:.55,depthTest:false,depthWrite:false}));
  ln.name='metro-spojnice';ln.renderOrder=10;ln.frustumCulled=false;ln.visible=false;MET.grp.add(ln);MET.cnM=ln;
}
function metDispose(){
  if(MET.grp){scene.remove(MET.grp);MET.grp.traverse(function(o){if(o.geometry)o.geometry.dispose();if(o.material)o.material.dispose();if(o.dispose&&o.isInstancedMesh)o.dispose();});}
  MET.grp=null;MET.ugM=null;MET.cnM=null;MET.pM=null;MET.sM=null;
}
function metUgOn(){return MET.on&&(MET.ug||cmdMode==='met'||cmdMode==='mine');}
function metSelInf(){for(var i=0;i<selection.length;i++){var u=selection[i];if(u.team===ME&&!u.dead&&!u.b&&infOk(u.type)&&!u.hero)return true;}return false;}
function metUx(){   // jen vizuál a DOM: kurzor a nápověda nad vstupem, puls tlačítka Metrem v misi s metrem, tip na začátku mise
  if(!MET.ux){MET.ux=document.createElement('div');MET.ux.id='mettip';MET.ux.hidden=true;MET.ux.setAttribute('style','position:fixed;z-index:30;pointer-events:none;padding:4px 9px;background:rgba(20,18,16,.92);border:1px solid #3de6d3;border-radius:6px;color:#f1e6c8;font:600 12px/1.3 sans-serif;white-space:nowrap');document.body.appendChild(MET.ux);
    var st=document.createElement('style');st.textContent='@keyframes metpulse{0%,100%{box-shadow:0 0 0 0 rgba(61,230,211,.0)}50%{box-shadow:0 0 0 5px rgba(61,230,211,.75)}}#actRow button.metpulse{animation:metpulse 1.3s ease-in-out infinite;border-color:#3de6d3}@media (prefers-reduced-motion:reduce){#actRow button.metpulse{animation:none;box-shadow:0 0 0 3px rgba(61,230,211,.75)}}';document.head.appendChild(st);}
  var inf=state==='play'&&metSelInf(),sh=inf&&MET.hov>=0&&!drag&&(!cmdMode||cmdMode==='met'),E=sh?MET.E[MET.hov]:null;
  if(E){var t='🚇 '+MET.S[E.s].name+(cmdMode==='met'?' – klikni pro cíl':' – pravým klikem nastoupit');if(MET.uxT!==t){MET.uxT=t;MET.ux.textContent=t;}
    MET.ux.style.left=Math.min(mouse.x+16,innerWidth-260)+'px';MET.ux.style.top=(mouse.y+18)+'px';cv.style.cursor='pointer';MET.cur=true;}
  if(MET.ux.hidden===!!E)MET.ux.hidden=!E;
  if(!E&&MET.cur){MET.cur=false;cv.style.cursor=cmdMode?'crosshair':'';}
  var pu=false,M=MSTATE;if(inf&&M&&M.d&&M.d.metro&&M.d.obj)for(var i=0;i<M.d.obj.length;i++)if(M.d.obj[i].t==='metro'&&M.o[M.d.obj[i].id]!==2)pu=true;
  if(pu&&(!MET.pb||!MET.pb.isConnected)){MET.pb=document.querySelector('#actRow button[data-id="metg"]');}
  if(MET.pb)MET.pb.classList.toggle('metpulse',pu&&cmdMode!=='met');
  if(M&&M.d&&M.d.metro){if(MET.tipM!==M&&M.t>=1){MET.tipM=M;setTimeout(function(){if(MSTATE===M&&state==='play')msg('Tip: vyber pěchotu a klikni pravým tlačítkem na vstup do metra (ikona M), nebo stiskni R.',6000);},7300);}}
}
function metFrame(){   // po snímku: viditelnost podzemní vrstvy
  if(!MET.on||!MET.grp){if(MET.ux&&!MET.ux.hidden)MET.ux.hidden=true;if(MET.cur){MET.cur=false;cv.style.cursor='';}return;}metUx();   // bez metra (nová hra, jiný výsek) nápovědu a kurzor schovat
  var on=metUgOn();if(MET.ugM&&MET.ugM.visible!==on)MET.ugM.visible=on;if(MET.cnM&&MET.cnM.visible!==on)MET.cnM.visible=on;
  var b=$('metbtn');if(b){var c=MET.ug?'tb on':'tb';if(b.className!==c)b.className=c;}
}
function metToggleUg(){if(!MET.on)return;MET.ug=!MET.ug;msg(MET.ug?'Podzemí: tunely a stanice metra (klávesa ` vypne)':'Podzemí vypnuto',1500);}
// ---------- UI (po snímku / na vstup hráče; stav simulace mění jen přes issueCmd) ----------
function metInfSel(own){return MET.on&&MET.E.length>1&&own.some(function(u){return !u.b&&infOk(u.type)&&!u.hero;});}
function metMineSel(own){return MET.on&&own.some(function(u){return !u.b&&METMIN[u.type];});}
function metPickE(sx,sy,px){   // nejbližší vstup k ukazateli (obrazovková vzdálenost ≤ px), −1 = žádný
  var best=-1,bd=px;if(!MET.on)return -1;
  for(var i=0;i<MET.E.length;i++){var E=MET.E[i],s=toScreen(E.ex,E.y+3,E.ez);if(s.z>1)continue;var d=Math.hypot(s.x-sx,s.y-sy);if(d<bd){bd=d;best=i;}}
  return best;
}
function metHover(x,y){if(!MET.on)return;var now=performance.now();if(now-MET.hT<90)return;MET.hT=now;MET.hov=metPickE(x,y,16);}
function metSelPick(sx,sy){var i=metPickE(sx,sy,16);if(i<0)return false;setSel([]);MET.sel=i;MET.uik='';return true;}
function metOwnInf(){return selection.filter(function(u){return u.team===ME&&!u.dead&&!u.b&&infOk(u.type)&&!u.hero;});}
function metNearEnt(us,notS){   // nezablokovaný vstup nejblíž středu jednotek (mimo stanici notS), −1 = žádný
  var cx=0,cz=0,i;us.forEach(function(u){cx+=u.x;cz+=u.z;});cx/=us.length;cz/=us.length;
  var best=-1,bd=1e18;for(i=0;i<MET.E.length;i++){var E=MET.E[i];if(E.s===notS||metBlocked(E,ME))continue;var d=Math.hypot(E.ex-cx,E.ez-cz);if(d<bd){bd=d;best=i;}}
  return best;
}
function metGo(bi,org0){   // cíl = vstup bi (z kliknutí na vstup nebo ze seznamu stanic); začátek MET.org nebo nejbližší vstup k jednotkám
  var us=metOwnInf(),B=MET.E[bi];if(!us.length||!B){msg('Vyber pěchotu.',1500);return false;}
  var org=org0===undefined?MET.org:org0,ai=org>=0?org:metNearEnt(us,B.s),A=MET.E[ai];
  if(!A){msg('Metro: žádný volný vstup k nástupu.',2200);auChime('deny');return false;}
  if(A.s===B.s){msg('Nástup a cíl jsou ve stejné stanici – vyber jinou.',2200);auChime('deny');return false;}
  if(metBlocked(A,ME)){msg('Vstup k nástupu je zablokovaný nepřítelem.',2200);auChime('deny');return false;}
  var T=metGT(A.s,B.s);if(T<0){msg('Mezi těmito stanicemi metro nejede.',2200);auChime('deny');return false;}
  issueCmd({c:'mt',ids:idsOf(us),a:A.i,b:B.i});auCmd();marker(A.ex,A.ez,0x3de6d3);marker(B.ex,B.ez,0xffc83c);
  msg('🚇 Metrem: '+MET.S[A.s].name+' → '+MET.S[B.s].name+' (asi '+Math.round(T)+' s)',2500);
  MET.org=-1;setCmd(null);return true;
}
function metMineDo(ei){
  var us=selection.filter(function(u){return u.team===ME&&!u.dead&&!u.b&&METMIN[u.type];}),E=MET.E[ei];if(!us.length||!E)return false;
  if(E.mine>=0){msg('Vstup už je zaminovaný.',1800);auChime('deny');return true;}
  issueCmd({c:'mn',ids:idsOf(us),en:E.i});auCmd();marker(E.ex,E.ez,0xff5a4a);msg('💣 Min u vstupu '+MET.S[E.s].name+': pěšák ho zaminuje za '+MET_MW+' s',2500);setCmd(null);return true;
}
function metPickCmd(cm,org,sx,sy){   // klik v režimu Metrem / Zaminovat (režim a začátek zachytí volající, setCmd(null) je před voláním vynuloval)
  var i=metPickE(sx,sy,24);
  if(cm==='mine'){if(i<0){msg('Klikni na vstup do metra.',1800);auChime('deny');return;}metMineDo(i);return;}
  if(i<0){msg('Klikni na vstup do metra, nebo vyber stanici v seznamu vpravo.',2500);auChime('deny');return;}
  metGo(i,org);
}
function metCmdUI(sx,sy,units){   // pravý klik na vstup s vybranou pěchotou: nástup zde, pak výběr cíle
  if(!MET.on||!MET.alt||MET.E.length<2||!units.some(function(u){return u.team===ME&&infOk(u.type)&&!u.hero;}))return false;   // pravý klik (i s Ctrl) s vlastní pěchotou; jen vozidla = běžný pohyb
  var i=metPickE(sx,sy,16);if(i<0)return false;
  MET.org=i;setCmd('met');marker(MET.E[i].ex,MET.E[i].ez,0x3de6d3);return true;
}
function metAct(id){
  var own=selection.filter(function(e){return e.team===ME&&!e.dead&&!e.b;});
  if(id==='metg'){if(!metInfSel(own)){msg('Metrem jede jen pěchota, ve výřezu jsou potřeba aspoň dvě stanice.',2200);return;}MET.org=-1;setCmd(cmdMode==='met'?null:'met');return;}
  if(id==='metm'){if(!metMineSel(own)){msg('Vstup zaminuje jen pěšák nebo ženista.',2200);return;}
    if(MET.sel>=0&&cmdMode!=='mine'){metMineDo(MET.sel);return;}setCmd(cmdMode==='mine'?null:'mine');}
}
function metMode(m){   // setCmd: hlášky režimů
  if(m!=='met')MET.org=-1;
  if(m==='met')msg('Vyber cílovou stanici vpravo nebo klikni na jiný vstup. Esc = zrušit.',4500);
  else if(m==='mine')msg('Zaminovat: klikni na vstup do metra. Pěšák ho zaminuje za '+MET_MW+' s. Esc = zrušit.',4000);
  MET.uik='';
}
function metMisOk(d){   // mise s úkolem metro: ve výseku musí být aspoň dvě stanice se vstupem, jinak se nespustí (hláška)
  var n=0;MET.S.forEach(function(S){if(S.eis.length)n++;});
  if(!d||!d.metro||(MET.on&&n>=2))return true;
  msg('Misi nejde spustit: ve výseku chybí stanice metra.',6000);console.warn('Mise '+(d&&d.id)+': ve výseku chybí stanice metra');return false;
}
function metKey(c,own){
  if(c==='Backquote'){metToggleUg();return true;}
  if(c==='KeyR'&&metInfSel(own)){metAct('metg');return true;}
  if(c==='KeyV'&&metMineSel(own)&&!own.some(function(x){return x.def.cap;})){metAct('metm');return true;}
  return false;
}
function metLines(S){return S.lines.map(function(l){return MET.L[l].id;}).join(' · ');}
function metRows(E){
  var S=MET.S[E.s],R=[],own=E.mine===ME,fo=metFoes(E,ME);
  R.push(['Stanice',S.name+' ('+metLines(S)+')']);
  R.push(['Hloubka',S.depth>=1?Math.round(S.depth)+' m (chůze na nástupiště asi '+Math.round(metWalk(S))+' s)':'povrchová stanice']);
  R.push(['Stav',metBlocked(E,ME)?'zablokovaný nepřítelem ('+fo+' jednotek do '+MET_BR+' m)':(fo?'volný (nepřítel poblíž, ale máme zde jednotky)':'volný')]);
  if(own)R.push(['Mina','naše mina: první nepřátelská skupina utrpí těžké poškození']);
  var pax=0,tx=[];MET.G.forEach(function(G){var ea=MET.E[G.a],eb=MET.E[G.b];if(ea.s!==E.s&&eb.s!==E.s)return;if(G.team===ME){pax+=G.recs.length;tx.push(G.recs.length+'× '+MET.S[ea.s].name+' → '+MET.S[eb.s].name+' (za '+Math.max(0,Math.ceil(G.t1-time))+' s)');}});
  R.push(['Cestující na cestě',pax?pax+': '+tx.join(', '):'žádní naši']);
  R.push(['Vstupy stanice',S.eis.length+' ve výřezu']);
  R.push(['Jízdní řád',S.lines.map(function(l){var L=MET.L[l];return L.id+': interval '+Math.round(L.iv/6)/10+' min';}).join(', ')+(S.d?' (odhad, trasa ve stavbě)':' (pracovní den, sedlo)')]);
  R.push(['Čas v bitvě','jízdní doba × '+MET_K+' (čtvrtinová stupnice)']);
  return R;
}
function metMisSt(){   // stanice nejblíž cílům aktivní mise (úkoly s x,z), jen UI
  var r=[];if(!MSTATE||!MSTATE.d||!MSTATE.d.obj)return r;
  MSTATE.d.obj.forEach(function(o){if(!isNum(o.x)||!isNum(o.z))return;var x=misLXd(MSTATE.d,o.x,o.z),z=misLZd(MSTATE.d,o.x,o.z),b=-1,bd=1e18;
    MET.S.forEach(function(S){if(!S.eis.length)return;var d=Math.hypot(S.x-x,S.z-z);if(d<bd){bd=d;b=S.i;}});if(b>=0&&r.indexOf(b)<0)r.push(b);});
  return r;
}
function metList(){   // seznam stanic ve výřezu s odhadem doby jízdy z nástupního vstupu (režim Metrem)
  var us=metOwnInf(),ai=us.length?(MET.org>=0?MET.org:metNearEnt(us,-1)):-1,A=ai>=0?MET.E[ai]:null,out=[];
  MET.S.forEach(function(S){if(!S.eis.length)return;
    var from=null;if(A&&A.s!==S.i)from=metGT(A.s,S.i);
    out.push({s:S.i,t:from,ok:A&&A.s!==S.i&&from>=0});});
  return {A:A,L:out};
}
function metUI(){
  var w=$('metp');if(!w)return;
  var lm=cmdMode==='met'&&MET.on,E=!lm&&MET.sel>=0?MET.E[MET.sel]:null;
  if(!lm&&!E){if(MET.uik!==-1){MET.uik=-1;w.hidden=true;}return;}
  var key;
  if(lm){var us0=metOwnInf(),bk=0,i;for(i=0;i<MET.E.length;i++)if(metBlocked(MET.E[i],ME))bk+=1<<(i%24);key='L'+MET.org+'|'+us0.length+'|'+bk;}
  else{var pg=0;MET.G.forEach(function(G){if(G.team===ME)pg+=G.recs.length*131+Math.ceil(G.t1-time);});key='E'+E.i+'|'+E.mine+'|'+metFoes(E,ME)+'|'+pg+'|'+selection.length;}
  if(key===MET.uik)return;MET.uik=key;
  w.hidden=false;
  if(lm){
    var li=metList(),ms=metMisSt(),acts=li.L.map(function(q){var S=MET.S[q.s];return {id:'metst'+q.s,t:(ms.indexOf(q.s)>=0?'★ cíl mise · ':'')+S.name+' ('+metLines(S)+')'+(q.ok?' · '+Math.round(q.t)+' s':''),off:!q.ok};});
    w.innerHTML=inspHTML({ic:'metro',name:'Metrem: cíl cesty',type:li.A?'nástup: '+MET.S[li.A.s].name+(MET.org>=0?'':' (nejbližší vstup)'):'nástup neznámý',close:'metx',
      text:'Vyber stanici v seznamu, nebo klikni na vstup do metra v mapě. Doba je herní čas (jízdní doba × '+MET_K+').',acts:acts,src:MET.attr});
    var bs=w.querySelectorAll('[id^="metst"]');
    for(i=0;i<bs.length;i++)(function(b){b.addEventListener('click',function(){var si=+b.id.slice(5),S=MET.S[si],A=li.A;if(!S||!A)return;
      var bi=-1,bd=1e18;for(var k=0;k<S.eis.length;k++){var q=MET.E[S.eis[k]],d=Math.hypot(q.ex-A.ex,q.ez-A.ez);if(d<bd){bd=d;bi=q.i;}}if(bi>=0)metGo(bi);});})(bs[i]);
  }else{
    var S=MET.S[E.s],own=selection.filter(function(e){return e.team===ME&&!e.dead&&!e.b;}),
      acts2=[{id:'metg',t:'Jet metrem',k:'R',off:!metInfSel(own)},{id:'metm',t:'Zaminovat',k:'V',off:!metMineSel(own)||E.mine>=0}];
    w.innerHTML=inspHTML({ic:'metro',name:S.name,type:'vstup do metra · '+E.n+(S.d?' (ve výstavbě)':''),close:'metx',tag:{t:'Linky: '+metLines(S),col:metCol(S)},rows:metRows(E),acts:acts2,
      src:'Jízdní řády PID © ROPID, CC BY 4.0 (upraveno)'+(S.d?'; trasa D © přispěvatelé OpenStreetMap, ODbL':'')});
    var bg=w.querySelector('#metg'),bm=w.querySelector('#metm');if(bg)bg.addEventListener('click',function(){metAct('metg');});if(bm)bm.addEventListener('click',function(){metAct('metm');});
  }
  var bx=w.querySelector('#metx');if(bx)bx.addEventListener('click',function(){MET.sel=-1;MET.org=-1;MET.uik='';if(cmdMode==='met'||cmdMode==='mine')setCmd(null);});
}
function metOverlay(W,Hh){
  if(!MET.on||!MET.E.length)return;
  if(!MET.f1)MET.f1='700 12px '+HFONT;
  octx.save();octx.textAlign='center';octx.font=MET.f1;octx.lineWidth=3;var near=cam.dist<900,ug=metUgOn(),i,E,S;
  for(i=0;i<MET.E.length;i++){E=MET.E[i];S=MET.S[E.s];   // vstup = jen malá ikona M (jméno stanice je jeden popisek níž, text vstupu v inspektoru)
    var act=MET.hov===i||MET.sel===i||MET.org===i;
    if(!near&&!act&&!ug)continue;
    var s=toScreen(E.ex,E.y+9.5,E.ez);if(s.z>1||s.x<-60||s.x>W+60||s.y<-30||s.y>Hh+30)continue;
    var blk=metBlocked(E,ME),r=act?8:6;
    octx.fillStyle=metCol(S);octx.beginPath();octx.arc(s.x,s.y,r,0,6.3);octx.fill();octx.strokeStyle=act?'#ffd84a':'#fff';octx.lineWidth=act?2.2:1.3;octx.stroke();
    octx.fillStyle='#fff';octx.font='800 '+(act?11:9)+'px '+HFONT;octx.fillText('M',s.x,s.y+(act?4:3.2));
    if(blk||E.mine===ME){octx.font='11px '+HFONT;octx.fillText((blk?'⛔':'')+(E.mine===ME?'💣':''),s.x,s.y-r-3);}}
  if(near||ug){   // jeden popisek na stanici u těžiště jejích vstupů, barevné kroužky linek za jménem
    octx.font=MET.f1;octx.lineWidth=3;
    for(i=0;i<MET.S.length;i++){S=MET.S[i];if(!S.eis.length)continue;
      var q=toScreen(S.cx,S.cy+17,S.cz);if(q.z>1||q.x<-80||q.x>W+80||q.y<-30||q.y>Hh+30)continue;
      var nm=S.name,w=octx.measureText(nm).width,nl=S.lines.length,tw=w+nl*17,x0=q.x-tw/2;
      octx.textAlign='left';octx.strokeStyle='rgba(20,18,16,.85)';octx.fillStyle='#e8ddc4';octx.strokeText(nm,x0,q.y);octx.fillText(nm,x0,q.y);
      for(var k=0;k<nl;k++){var L=MET.L[S.lines[k]],cx=x0+w+9+k*17;octx.fillStyle=L.col;octx.beginPath();octx.arc(cx,q.y-4,7,0,6.3);octx.fill();octx.fillStyle='#fff';octx.font='800 10px '+HFONT;octx.textAlign='center';octx.fillText(L.id,cx,q.y-.8);octx.font=MET.f1;}
      octx.textAlign='center';}}
  for(i=0;i<MET.G.length;i++){var G=MET.G[i];if(G.team!==ME)continue;E=MET.E[G.b];if(!E)continue;var s2=toScreen(E.ex,E.y+3,E.ez);if(s2.z>1)continue;
    var t3='🚇 '+G.recs.length+' · '+Math.max(0,Math.ceil(G.t1-time))+' s';octx.strokeStyle='rgba(20,18,16,.9)';octx.fillStyle='#ffc83c';octx.font=MET.f1;octx.textAlign='center';octx.strokeText(t3,s2.x,s2.y-30);octx.fillText(t3,s2.x,s2.y-30);}
  octx.restore();
}
function metMini(c,S){
  if(!MET.on)return;var X=function(v){return(v+HALF)/(2*HALF)*S;};
  c.save();c.lineWidth=1;c.strokeStyle='#fff';
  for(var i=0;i<MET.E.length;i++){var E=MET.E[i];c.fillStyle=metCol(MET.S[E.s]);c.beginPath();c.arc(X(E.ex),X(E.ez),3,0,6.3);c.fill();c.stroke();}
  c.restore();
}
window.__met={get on(){return MET.on;},get S(){return MET.S;},get E(){return MET.E;},get G(){return MET.G;},get L(){return MET.L;},get mv(){return MET.mv;},get ms(){return MET.ms;},get dOn(){return MET.dOn;},
  route:function(a,b){return metRoute(a,b);},gt:function(a,b){return metGT(a,b);},blocked:function(i,t){return metBlocked(MET.E[i],t);},blk:function(){metBlkUpd();},
  get sel(){return MET.sel;},set sel(v){MET.sel=v;MET.uik='';},get ug(){return MET.ug;},set ug(v){MET.ug=!!v;},get grp(){return MET.grp;},get ugM(){return MET.ugM;},pick:function(x,y,p){return metPickE(x,y,p||16);},
  get attr(){return MET.attr;},get K(){return MET_K;},get raw(){return MET.raw;},get rawD(){return MET.rawD;},ugOn:function(){return metUgOn();},go:function(i){return metGo(i);}};
window.__ppLoaded.push('41-metro');
