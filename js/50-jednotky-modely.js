'use strict';
// Pražská poušť (beta) – jádro hry, část 50-jednotky-modely: jednotky DEF, modely MODELS, glTF modely, instancované jednotky, VAT, skinned pěchota.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ================= jednotky =================
var MULT={rifle:{inf:1,veh:.3,bld:.25,air:0},mg:{inf:1.15,veh:.35,bld:.25,air:0},rocket:{inf:.35,veh:1.5,bld:1.1,air:.6},cannon:{inf:.6,veh:1.1,bld:1,air:0},arty:{inf:1.1,veh:.8,bld:1.3,air:0},aa:{inf:0,veh:0,bld:0,air:1.6},hrocket:{inf:.75,veh:1.35,bld:.9,air:0},hero:{inf:1.15,veh:.55,bld:.45,air:.35},hero2:{inf:1.15,veh:1.15,bld:.8,air:.35},hero3:{inf:1.15,veh:1.1,bld:.7,air:1.2},snipe:{inf:1.5,veh:.15,bld:.1,air:0},pistol:{inf:.9,veh:.15,bld:.1,air:0}};
var DEF={
  hq:{b:1,hp:1500,r:19,name:'Velitelství',produces:['harv','hero'],sight:320,desc:'Srdce základny. Vyrábí sběrače.'},
  barracks:{b:1,hp:600,r:12,cost:300,name:'Kasárna',bt:10,use:10,pop:5,produces:['soldier','rocket','medic','engi','sniper'],sight:170,desc:'Výcvik pěchoty: pěšák, raketometník, zdravotník, ženista a odstřelovač.'},
  refinery:{b:1,hp:700,r:14,cost:400,name:'Cukrovar',bt:12,produces:['harv'],sight:170,desc:'Sběrači sem vykládají cukr – postav ho blízko pole. Přijede s ním jeden sběrač zdarma.'},
  factory:{b:1,hp:800,r:16,cost:500,name:'Továrna',bt:14,use:25,produces:['scout','tank','htank','raider','arty','aav','mech','apc'],req:'barracks',sight:170,desc:'Výroba vozidel: průzkumný vůz, tank, raketomet, PVO vůz, opravář a transportér.'},
  radar:{b:1,hp:400,r:7,cost:350,name:'Radar',bt:9,use:30,sight:700,produces:['drone'],desc:'Odkryje okolí do 700 m, vypouští průzkumné drony. Odemkne Raketovou věž a Raketomet.'},
  repair:{b:1,hp:450,r:10,cost:300,name:'Opravna',bt:9,use:15,sight:150,heal:10,desc:'Opravuje vozidla do 30 m, pěchotu pomaleji.'},
  mg:{b:1,hp:340,r:4,cost:200,name:'Kulometná věž',bt:6,use:5,wpn:'mg',dmg:6,range:200,cd:.25,sight:240,desc:'Rychlá palba na 200 m, silná proti pěchotě.'},
  rturret:{b:1,hp:380,r:4,cost:300,name:'Raketová věž',bt:8,use:10,wpn:'rocket',dmg:34,range:270,cd:2.6,req:'radar',sight:290,desc:'Rakety na 270 m, silné proti vozidlům.'},
  harv:{hp:130,r:3.2,speed:15,cost:100,name:'Sběrač',bt:6,carry:100,rate:12,veh:1,sight:110,desc:'Sbírá cukr a vozí ho do Velitelství nebo Cukrovaru.'},
  hero:{hp:500,r:1.1,speed:9,cost:500,name:'Velitel',w:60,bt:20,wpn:'hero',dmg:15,range:110,cd:.55,sight:230,hero:1,desc:'Jen jeden. Roste v úrovních (1–10), má 3 schopnosti a výbavu. Posiluje jednotky v okolí. Po smrti se sám vrátí u velitelství.'},
  soldier:{hp:55,r:.7,speed:7.5,cost:60,name:'Pěšák',w:15,bt:4,wpn:'rifle',dmg:7,range:90,cd:.7,sight:130,desc:'Levná pěchota, dobrá proti pěchotě.'},
  rocket:{hp:50,r:.7,speed:6.5,cost:90,name:'Raketometník',w:20,bt:5,wpn:'rocket',dmg:30,range:125,cd:2.8,sight:130,desc:'Pěšák s raketometem – ničí tanky a budovy.'},
  medic:{hp:45,r:.7,speed:7.5,cost:90,name:'Zdravotník',w:20,bt:5,heal:5,reach:25,seek:120,sight:130,say:'Zdravotník tady, držte se!',desc:'Bez zbraně. Léčí vlastní pěchotu do 25 m (5 HP/s), sám běží k raněným v okolí. Pravé tlačítko na vlastního raněného = ošetřit.'},
  engi:{hp:50,r:.7,speed:7,cost:100,name:'Ženista',w:15,bt:5,wpn:'pistol',dmg:4,range:70,cd:.8,heal:15,reach:8,seek:60,sight:130,say:'Ženista hlásí příchod. Co spravíme?',desc:'Opravuje vlastní budovy (15 HP/s): pravé tlačítko na poškozenou budovu. Poškozené budovy v okolí opraví i sám. Má jen slabou pistoli.'},
  sniper:{hp:45,r:.7,speed:6.5,cost:150,name:'Odstřelovač',w:25,bt:7,wpn:'snipe',dmg:40,range:260,cd:3.6,req:'radar',sight:290,say:'Odstřelovač na pozici. Cíl vidím.',desc:'Puška na 260 m: pěšáka skolí jednou ranou, proti vozidlům a budovám skoro nic. Střílí pomalu a je křehký. Vyžaduje Radar.'},
  scout:{hp:90,r:2.2,speed:24,cost:120,name:'Průzkumný vůz',f:20,bt:5,wpn:'mg',dmg:4,range:90,cd:.3,veh:1,sight:340,desc:'Rychlý, vidí na 340 m. Na boj slabý.'},
  tank:{hp:210,r:3.4,speed:13,cost:170,name:'Tank',f:40,bt:7,wpn:'cannon',dmg:26,range:170,cd:1.5,veh:1,sight:190,desc:'Univerzální obrněná síla.'},
  arty:{hp:110,r:3.2,speed:11,cost:250,name:'Raketomet',f:50,bt:9,wpn:'arty',dmg:16,salvo:3,splash:16,range:430,minr:70,cd:5.5,veh:1,req:'radar',sight:150,desc:'Salvy raket na 430 m do plochy. Cíl ale musí někdo vidět. Na blízko (pod 70 m) nestřílí.'},
  aav:{hp:140,r:3.2,speed:14,cost:220,name:'PVO vůz',f:40,bt:7,wpn:'aa',dmg:22,range:300,cd:1.5,veh:1,sight:270,desc:'Mobilní protiletadlové rakety. Střílí jen na vrtulníky.'},
  htank:{hp:420,r:4,speed:9.5,cost:340,name:'Těžký tank',f:70,bt:10,wpn:'cannon',dmg:40,range:185,cd:1.9,veh:1,req:'radar',sight:190,desc:'Pražský odboj: pomalý, houževnatý a silný. Vyžaduje Radar.'},
  raider:{hp:105,r:2.4,speed:31,cost:180,name:'Pouštní stíhač',f:30,bt:6,wpn:'rocket',dmg:15,range:140,cd:1.1,veh:1,sight:260,desc:'Pouštní klany: rychlý stíhač s raketami, ideální na nájezdy.'},
  mech:{hp:170,r:3.2,speed:15,cost:200,name:'Opravář',f:30,bt:7,veh:1,sight:160,heal:8,reach:30,seek:140,say:'Opravář na místě. Kdo potřebuje opravit?',desc:'Opravárenský vůz bez zbraně. Opravuje vlastní vozidla do 30 m (8 HP/s), sám jede k poškozeným v okolí. Pravé tlačítko na vlastní poškozené vozidlo = opravit.'},
  apc:{hp:280,r:3.4,speed:16,cost:240,name:'Transportér',f:40,bt:8,wpn:'mg',dmg:5,range:120,cd:.3,veh:1,cap:5,sight:190,say:'Transportér připraven, nastupovat!',desc:'Obrněný transportér s kulometem. Uveze až 5 pěšáků (Nastoupit / Vystoupit). Posádka je uvnitř v bezpečí, při zničení vozu vyskáče raněná.'},
  heli:{hp:170,r:6,speed:28,cost:350,name:'Vrtulník',f:60,bt:12,wpn:'hrocket',dmg:22,range:210,cd:1.9,air:1,alt:38,reqAir:1,sight:300,desc:'Bitevní vrtulník. Přelétá domy, ničí tanky. Výroba jen při držení Letiště Točná.'},
  airbase:{b:1,hp:800,r:17,cost:600,f:120,name:'Letecká základna',bt:16,use:30,produces:['strike','hcarrier','recon'],reqZone:'ruzyne',sight:240,desc:'Výroba pokročilého letectva: bitevního letounu, těžkého transportního vrtulníku a průzkumného letounu. Staví se jen uvnitř zóny Letiště Ruzyně, kterou držíš; bez zóny výroba stojí.'},
  strike:{hp:150,r:5,speed:46,cost:420,name:'Bitevní letoun',f:70,bt:16,wpn:'rocket',dmg:24,range:0,cd:.3,air:1,airx:1,alt:55,req:'airbase',reqZone:'ruzyne',sight:260,say:'Bitevní letoun připraven. Určete cíl náletu!',desc:'Nálet po přímce: letoun od své polohy proletí k cíli a rakety vypálí do pruhu kolem trasy (asi 300 m dlouhého, 65 m širokého). Pak se vrátí na základnu a 40 s se přezbrojuje. Sestřelí ho jen PVO, raketometník nebo velitel.'},
  hcarrier:{hp:260,r:7,speed:24,cost:500,name:'Těžký transportní vrtulník',f:60,bt:18,air:1,airx:1,alt:34,cap:10,req:'airbase',reqZone:'ruzyne',sight:240,say:'Transportní vrtulník připraven k nakládce.',desc:'Veze 10 pěšáků, nebo 1 vozidlo (Nastoupit / Vystoupit jako u transportéru). Bez zbraně, zranitelný proti PVO a raketometníkům.'},
  recon:{hp:80,r:3.5,speed:62,cost:250,name:'Průzkumný letoun',f:40,bt:10,air:1,airx:1,hi:1,alt:90,req:'airbase',reqZone:'ruzyne',sight:320,say:'Průzkumný letoun připraven.',desc:'Přelet na určené místo: pruh mapy podél trasy je vidět ještě asi 30 s po průletu, potom zůstane jen prozkoumaný. Pak se vrátí. Bez zbraně, sestřelí ho jen PVO.'},
  aa:{b:1,hp:360,r:4,cost:250,name:'PVO věž',bt:7,use:10,wpn:'aa',dmg:28,range:340,cd:1.4,sight:340,desc:'Protiletadlová věž, sestřelí vrtulníky na 340 m. Na pozemní cíle nestřílí.'},
  heliport:{b:1,hp:650,r:14,cost:500,name:'Heliport',f:80,bt:12,use:25,produces:['heli','drone'],reqAir:1,sight:220,desc:'Výroba vrtulníků a průzkumných dronů. Staví se jen v sektoru Letiště Točná, který držíš.'},
  drone:{hp:60,r:2.4,speed:38,cost:180,name:'Průzkumný dron',f:30,bt:8,air:1,hi:1,alt:95,sight:450,desc:'Vysoko letící bezpilotní průzkum z Radaru nebo Heliportu. Vidí na 450 m, nemá zbraň. Sestřelí ho jen PVO.'},
  power:{b:1,hp:500,r:11,cost:300,name:'Elektrárna',bt:11,power:100,sight:170,desc:'Vyrábí energii pro všechny budovy. Při nedostatku energie se zpomalí výroba, věže a radar. Základna sama dává 40.'},
  dorm:{b:1,hp:450,r:9,cost:200,name:'Ubikace',w:40,bt:8,pop:10,sight:150,desc:'Ubytuje další vojáky – zvyšuje limit jednotek.'},
  pump:{b:1,hp:450,r:8,cost:250,name:'Čerpací stanice',bt:9,use:1,sight:150,desc:'Pasivně čerpá vodu pro pěchotu a ubikace. Plný výkon v kruhu drženého vodního zdroje (modrá kapka na mapě), jinde jen nouzová studna.'},
  depot:{b:1,hp:500,r:10,cost:250,name:'Palivový sklad',bt:9,use:1,sight:150,desc:'Pasivně dodává benzín pro vozidla, letectvo, Heliport a silo. Plný výkon v kruhu drženého benzínového zdroje (oranžový kanystr na mapě), jinde jen nouzový.'},
  silo:{b:1,hp:900,r:16,cost:1800,name:'Raketové silo',f:300,bt:40,use:120,req:'radar',req2:'power',sight:260,desc:'Ultimátní zbraň. Atomový úder (poloměr 170 m, nabíjí se 3 min) a salva raket (poloměr 45 m). Nepřítel vidí červený kruh dopadu.'}
};
var FACT=['pra','poust'],menuFac='pra',mission=0,missionT=0,airHold=0,LOADING=false,wormK=1,GRP={},lastGrp=null,lastGrpT=0;
var FACN={pra:'Pražský odboj',poust:'Pouštní klany'};
function facOk(team,type){return type==='htank'?FACT[team]==='pra':(type==='raider'?FACT[team]!=='pra':true);}
function uniq(team){return FACT[team]==='pra'?'htank':'raider';}
var BUILDS=['barracks','refinery','pump','depot','factory','radar','repair','mg','rturret','aa','heliport','power','dorm','silo','airbase'],TRAINS=['harv','hero','soldier','rocket','medic','engi','sniper','scout','tank','htank','raider','arty','aav','mech','apc','heli','drone','strike','hcarrier','recon'];
function armOf(e){return e.b?'bld':(e.def.air?'air':(e.def.veh?'veh':'inf'));}
function eH(e){return (e.alt||BRG.live<=0?H(e.x,e.z):brgH(e.x,e.z))+(e.alt||0);}   // jednotka na mostě (39-mosty) stojí na mostovce
function canHit(u,e){var w=u.def.wpn;if(!w)return false;if(e.def.hi&&w!=='aa'&&w!=='hero3')return false;var m=MULT[w][armOf(e)];return m>0;}
function reqText(type){var d=DEF[type];if(WKRULE==='pechota'&&(d.veh||d.air)&&type!=='harv')return 'výzva týdne: jen pěchota';if(d.reqZone)return 'držet zónu Letiště Ruzyně'+(d.req?' + '+DEF[d.req].name:'');if(d.reqAir)return 'držet sektor Letiště Točná';return d.req?DEF[d.req].name+(d.req2?' + '+DEF[d.req2].name:''):'';}


function nameOf(e){if(e.osm)return e.def.name;if(e.type==='hq'){var sn=SECT?sectorAt(e.x,e.z):-1;return (e.team===ME?'Naše velitelství':'Nepřátelské velitelství')+(sn>=0?' ('+SECTORS[sn].name+')':'');}return e.def.name;}
var matCache={};
function M(c){return matCache[c]||(matCache[c]=new THREE.MeshLambertMaterial({color:c}));}
function put(p,geo,mat,x,y,z){var o=new THREE.Mesh(geo,mat);o.position.set(x||0,y||0,z||0);o.castShadow=true;o.receiveShadow=true;p.add(o);return o;}
function bx(p,w,h,d,x,y,z,c){return put(p,new THREE.BoxGeometry(w,h,d),M(c),x,y,z);}
function cy(p,rt,rb,h,x,y,z,c,s){return put(p,new THREE.CylinderGeometry(rt,rb,h,s||12),M(c),x,y,z);}
function pyr(p,r,h,x,y,z,c){var o=put(p,new THREE.ConeGeometry(r,h,4),M(c),x,y,z);o.rotation.y=Math.PI/4;return o;}
function sph(p,r,x,y,z,c){return put(p,new THREE.SphereGeometry(r,10,8),M(c),x,y,z);}
// ================= detailní modely =================
var UMAT=new THREE.MeshStandardMaterial({vertexColors:true,roughness:.64,metalness:.16,side:THREE.DoubleSide,envMapIntensity:.55});
var GMAT=new THREE.MeshBasicMaterial({vertexColors:true});
// Týmový lem a noční záře pěchoty (A4): vrcholový atribut aTm (Uint8): 1–4 = tým 0–3 + 1, +8 = svítící část (glow pěchoty), 0 = bez lemu. UMAT (i klon pro VAT) z něj
// v fragment shaderu přidá jemný fresnelový lem v barvě týmu (+ slabý nádech na plochách mířících vzhůru, ať je tým vidět z RTS kamery) a emisi svítících částí
// (v noci plná, ve dne slabá). Tělo se nepřebarvuje. Hodnoty uRimK/uTopK/uGlK nastavuje uiFrame (low = 0). Čistě vizuální.
var UTMR={uTmc:{value:[0,1,2,3,4].map(function(i){var c=new THREE.Color(i?TC[i-1]:0);return new THREE.Vector3(c.r,c.g,c.b);})},uRimK:{value:0},uTopK:{value:0},uGlK:{value:0}};
function ugTm(g,team,KD){   // doplní atribut aTm (team+1, glow +8) do geometrie; bez něj by atribut měl výchozí 0 (bez lemu a bez záře). Varying vTm je flat (celé číslo, neinterpoluje se přes trojúhelník), index uTmc je navíc ořezaný na 0–4
  var n=g.attributes.position.count,a=new Uint8Array(n),i,t=team+1;
  for(i=0;i<n;i++)a[i]=t+(KD&&KD[i]===8?8:0);
  g.setAttribute('aTm',new THREE.BufferAttribute(a,1));return g;
}
function umatPatch(sh){   // sdílí UMAT i klon pro VAT; rim (teplý, jako dřív) + týmový lem + emise glow
  for(var k in UTMR)sh.uniforms[k]=UTMR[k];
  sh.vertexShader='attribute float aTm;flat varying float vTm;\n'+sh.vertexShader;
  sh.vertexShader=chunkIns(sh.vertexShader,'color_vertex','vTm=aTm;');
  sh.fragmentShader='flat varying float vTm;uniform vec3 uTmc[5];uniform float uRimK;uniform float uTopK;uniform float uGlK;\n'+sh.fragmentShader;
  sh.fragmentShader=chunkIns(sh.fragmentShader,'emissivemap_fragment','float tmG=step(7.5,vTm);totalEmissiveRadiance+=vColor.rgb*tmG*uGlK;');
  sh.fragmentShader=chunkIns(sh.fragmentShader,'tonemapping_fragment','float rimf=pow(1.0-clamp(dot(normalize(vViewPosition),normal),0.0,1.0),2.6);gl_FragColor.rgb+=rimf*pow(vec3(1.0,0.74,0.42),vec3(2.2))*0.07;\n'+
    'vec3 tmC=uTmc[int(clamp(vTm-8.0*tmG+0.5,0.0,4.0))];float tmF=1.0-clamp(dot(normalize(vViewPosition),normal),0.0,1.0);float tmUp=max(dot(normal,viewMatrix[1].xyz),0.0);\n'+
    'gl_FragColor.rgb+=tmC*(pow(tmF,2.2)*uRimK+tmUp*tmUp*uTopK)*(1.0-tmG);',true);
}
var _m4=new THREE.Matrix4(),_eu=new THREE.Euler(),_qq=new THREE.Quaternion(),_sv=new THREE.Vector3(),_pv=new THREE.Vector3();
var C_={dark:0x2a2826,rub:0x1c1b1a,steel:0x6f7378,glass:0x2e4654,olive:0x5d6243,olv2:0x4e5338,skin:0xe0b48c,conc:0xb9b4a8,conc2:0x9e9a90,brick:0xa4553a,sand:0xb9a57a,white:0xe8e6e0,yel:0xe8c33d,lamp:0xfff1c2,red:0xff3020,ora:0xffa020};
function PB(){this.n={root:{s:[],g:[]}};this.piv={};this.par={};this.rot={};}
PB.prototype.node=function(name,x,y,z,parent,rot){this.n[name]={s:[],g:[]};this.piv[name]=[x,y,z];this.par[name]=parent||'root';if(rot)this.rot[name]=rot;return this;};
PB.prototype.add=function(node,geo,col,x,y,z,o){
  o=o||{};var n=this.n[node];
  _eu.set(o.rx||0,o.ry||0,o.rz||0);_qq.setFromEuler(_eu);_sv.set(o.sx||1,o.sy||1,o.sz||1);_pv.set(x||0,y||0,z||0);_m4.compose(_pv,_qq,_sv);
  var g=geo.index?geo.toNonIndexed():geo.clone();g.applyMatrix4(_m4);(o.glow?n.g:n.s).push({g:g,c:col});return this;
};
PB.prototype.B=function(nd,w,h,d,x,y,z,c,o){return this.add(nd,new THREE.BoxGeometry(w,h,d),c,x,y,z,o);};
PB.prototype.C=function(nd,rt,rb,h,x,y,z,c,o,seg){return this.add(nd,new THREE.CylinderGeometry(rt,rb,h,seg||12),c,x,y,z,o);};
PB.prototype.S=function(nd,r,x,y,z,c,o){return this.add(nd,new THREE.SphereGeometry(r,12,8),c,x,y,z,o);};
PB.prototype.K=function(nd,r,h,x,y,z,c,o,seg){return this.add(nd,new THREE.ConeGeometry(r,h,seg||12),c,x,y,z,o);};
// profil v rovině (z,y) vytažený do šířky w podél osy x
PB.prototype.X=function(nd,prof,w,x,y,z,c,o){
  var sh=new THREE.Shape();prof.forEach(function(p,i){i?sh.lineTo(p[0],p[1]):sh.moveTo(p[0],p[1]);});
  var g=new THREE.ExtrudeGeometry(sh,{depth:w,bevelEnabled:false});g.translate(0,0,-w/2);g.rotateY(-Math.PI/2);
  return this.add(nd,g,c,x,y,z,o);
};
// pomocné části
PB.prototype.wheel=function(nd,r,w,x,y,z){this.C(nd,r,r,w,x,y,z,C_.rub,{rz:Math.PI/2},14);this.C(nd,r*.55,r*.55,w+.04,x,y,z,C_.steel,{rz:Math.PI/2},10);this.C(nd,r*.18,r*.18,w+.08,x,y,z,C_.dark,{rz:Math.PI/2},8);return this;};
PB.prototype.win=function(nd,w,h,x,y,z,ry,glassC,frameC){var o={ry:ry||0};this.B(nd,w+.24,h+.24,.08,x,y,z,frameC||C_.white,o);var dz=.05;var ox=Math.sin(ry||0)*dz,oz=Math.cos(ry||0)*dz;this.B(nd,w,h,.08,x+ox,y,z+oz,glassC||C_.glass,o);return this;};
PB.prototype.bag=function(nd,x,y,z,ry){return this.B(nd,.62,.28,.34,x,y,z,C_.sand,{ry:ry,sx:1,sy:1});};
PB.prototype.rail=function(nd,pts,y,h,c){for(var i=0;i<pts.length;i++){var a=pts[i],b=pts[(i+1)%pts.length],dx=b[0]-a[0],dz=b[1]-a[1],L=Math.hypot(dx,dz),an=Math.atan2(dx,dz);this.B(nd,.06,.06,L,(a[0]+b[0])/2,y+h,(a[1]+b[1])/2,c,{ry:an});this.B(nd,.05,.05,L,(a[0]+b[0])/2,y+h*.5,(a[1]+b[1])/2,c,{ry:an});for(var t=0;t<=L;t+=1.2)this.B(nd,.06,h,.06,a[0]+dx*t/L,y+h/2,a[1]+dz*t/L,c);}return this;};
PB.prototype.hazard=function(nd,w,x,y,z,ry){var n=Math.max(2,Math.round(w/.6));for(var i=0;i<n;i++){var t=(i+.5)/n-.5;this.B(nd,w/n,.06,.35,x+Math.cos(ry||0)*t*w,y,z-Math.sin(ry||0)*t*w,i%2?C_.dark:C_.yel,{ry:ry||0});}return this;};

var MODELS={
heli:function(p,k){
  var B=0x5a6345;
  p.S('root',1.6,0,1.7,.4,B,{sz:2.3});p.S('root',1.05,0,2.05,2.5,C_.glass,{sx:.92,sy:.8,sz:1.35});
  p.C('root',.5,.22,7.2,0,2.0,-4.9,B,{rx:Math.PI/2},10);p.B('root',.16,2.4,1.5,0,3.2,-8.3,B,{rx:-.35});p.B('root',2.8,.12,.8,0,2.1,-7.8,B);
  p.B('root',1.5,.9,2.6,0,3.15,-.3,B);[-1,1].forEach(function(s){p.C('root',.26,.26,.7,s*.55,3.2,-1.9,C_.dark,{rx:Math.PI/2},8);});
  p.B('root',4.6,.18,.9,0,1.4,.2,B);[-1,1].forEach(function(s){p.C('root',.34,.34,1.9,s*2.1,1.1,.4,0x3f4630,{rx:Math.PI/2},10);p.C('root',.36,.36,.06,s*2.1,1.1,1.36,C_.dark,{rx:Math.PI/2},10);});
  [-1,1].forEach(function(s){p.B('root',.12,.12,4.8,s*1.15,-.05,.3,C_.dark);p.B('root',.1,1.0,.1,s*1.05,.45,1.4,C_.dark,{rz:s*.25});p.B('root',.1,1.0,.1,s*1.05,.45,-.9,C_.dark,{rz:s*.25});});
  p.C('root',.07,.07,1.5,0,1.05,4.3,C_.dark,{rx:Math.PI/2},6);p.S('root',.22,0,1.1,3.6,C_.dark);
  p.C('root',1.63,1.63,.5,0,1.7,-.9,k,{rx:Math.PI/2},18);p.C('root',.45,.45,.03,.1,3.3,-8.3,k,{rz:Math.PI/2},14);p.C('root',.45,.45,.03,-.1,3.3,-8.3,k,{rz:Math.PI/2},14);
  p.S('root',.12,0,.4,-1.5,C_.red,{glow:1});
  p.node('spin',0,3.75,-.3);p.C('spin',.4,.4,.5,0,0,0,C_.dark,{},10);
  for(var a=0;a<4;a++){var an=a*Math.PI/2;p.B('spin',.45,.06,7.6,Math.sin(an)*3.8,.2,Math.cos(an)*3.8,0x2a2a2a,{ry:an});}
  p.node('spin2',.32,3.3,-8.5);p.B('spin2',.05,2.3,.28,0,0,0,C_.dark);p.B('spin2',.05,.28,2.3,0,0,0,C_.dark);
},
heliport:function(p,k){
  p.B('root',28,.5,28,0,.25,0,C_.conc2);
  p.C('root',8.5,8.5,.1,-3,.55,-3,0x3a3c3e,{},36);p.add('root',new THREE.TorusGeometry(7.4,.25,4,48),C_.white,-3,.62,-3,{rx:Math.PI/2});
  p.B('root',.8,.06,5,-5,.63,-3,C_.white);p.B('root',.8,.06,5,-1,.63,-3,C_.white);p.B('root',3.2,.06,.8,-3,.63,-3,C_.white);
  for(var i=0;i<10;i++){var a=i/10*Math.PI*2;p.S('root',.22,-3+Math.cos(a)*9.2,.7,-3+Math.sin(a)*9.2,i%2?C_.lamp:0x60ff70,{glow:1});}
  p.add('root',new THREE.CylinderGeometry(5.5,5.5,11,18,1,false,0,Math.PI),0x8a9296,8,.5,8.5,{rz:Math.PI/2});
  p.B('root',.3,4.6,9,13.6,2.6,8.5,0x4a4640);p.hazard('root',9,13.8,5.2,8.5,Math.PI/2);p.B('root',11.2,.5,.3,8,5.6,14,k);
  p.B('root',3,10,3,-10,5,9,C_.conc);p.B('root',4.2,2.4,4.2,-10,11.2,9,C_.glass);p.B('root',4.6,.4,4.6,-10,12.6,9,k);p.C('root',.06,.06,4,-10,14.8,9,C_.dark,{},4);p.S('root',.18,-10,16.8,9,C_.red,{glow:1});
  p.C('root',.06,.06,6,10,3,-11,C_.steel,{},6);p.K('root',.5,2.4,10,5.7,-9.8,C_.ora,{rx:Math.PI/2},8);
  p.B('root',28,.08,.7,0,.54,13.6,k);p.B('root',28,.08,.7,0,.54,-13.6,k);
},
aa:function(p,k){
  for(var a=0;a<18;a++){var an=a/18*Math.PI*2;p.bag('root',Math.sin(an)*4.1,.17,Math.cos(an)*4.1,an+Math.PI/2);p.bag('root',Math.sin(an+.17)*4.05,.45,Math.cos(an+.17)*4.05,an+Math.PI/2);}
  p.C('root',3.2,3.5,1.4,0,.7,0,C_.conc2,{},12);
  p.node('head',0,1.5,0);p.C('head',1.4,1.6,1,0,.5,0,C_.dark,{},12);p.B('head',1.4,1.6,1.3,0,1.7,-.7,k);
  p.C('head',.06,.06,2,0,3,-.9,C_.dark,{},4);p.B('head',1.8,1.1,.08,0,3.6,-.9,0x8a8c8d,{rx:.3});
  p.node('rack',0,2.1,.3,'head',[-.6,0,0]);
  [-1,1].forEach(function(s){p.B('rack',.95,.95,3.2,s*1.35,0,0,0x5d6646);p.B('rack',.97,.1,3.22,s*1.35,.48,0,k);
    for(var t=0;t<2;t++){p.C('rack',.2,.2,.08,s*1.35+(t?.22:-.22),0,1.62,C_.dark,{rx:Math.PI/2},8);p.K('rack',.17,.4,s*1.35+(t?.22:-.22),0,1.8,C_.white,{rx:Math.PI/2},8);}});
},
aav:function(p,k){
  MODELS.truckCab(p,0x5d6646,k);p.B('root',2.5,.3,5,0,1.2,-1.5,C_.olv2);
  p.node('head',0,1.4,-1.8);p.C('head',.95,1.05,.4,0,.2,0,C_.dark,{},14);p.B('head',1.5,1.1,1.1,0,.9,-.7,0x5d6646);
  p.B('head',1.9,.9,.06,0,2.3,-1.2,0x8a8c8d,{rx:.3});p.C('head',.05,.05,1.2,0,1.7,-1.2,C_.dark,{},4);
  p.node('rack',0,1.3,.2,'head',[-.6,0,0]);
  [-1,1].forEach(function(s){p.B('rack',.7,.7,2.8,s*1.0,0,0,k);p.C('rack',.18,.18,.06,s*1.0,0,1.42,C_.dark,{rx:Math.PI/2},8);p.K('rack',.16,.35,s*1.0,0,1.6,C_.white,{rx:Math.PI/2},8);});
},
soldier:function(p,k){
  p.node('legL',-.11,.95,0).node('legR',.11,.95,0);
  ['legL','legR'].forEach(function(l){p.B(l,.15,.5,.17,0,-.25,0,C_.olv2);p.B(l,.14,.42,.15,0,-.68,.02,C_.olv2);p.B(l,.16,.13,.28,0,-.9,.05,C_.dark);});
  p.B('root',.36,.16,.22,0,.98,0,C_.olv2);p.B('root',.42,.07,.26,0,1.04,0,C_.dark);
  p.B('root',.4,.52,.24,0,1.3,0,C_.olive);p.B('root',.44,.4,.3,0,1.3,.01,0x4a4f36);
  for(var i=-1;i<=1;i++)p.B('root',.11,.12,.06,i*.13,1.2,.17,0x3f4430);
  p.B('root',.32,.38,.16,0,1.32,-.22,C_.olv2);p.C('root',.08,.08,.32,0,1.55,-.24,0x7a7058,{rz:Math.PI/2},8);
  p.B('root',.11,.36,.12,-.25,1.32,.08,C_.olive,{rx:-.7});p.B('root',.11,.36,.12,.25,1.32,.08,C_.olive,{rx:-.9});
  p.S('root',.06,-.2,1.18,.32,C_.skin);p.S('root',.06,.2,1.2,.36,C_.skin);
  p.C('root',.06,.07,.1,0,1.58,0,C_.skin);p.S('root',.11,0,1.68,.01,C_.skin);
  p.S('root',.14,0,1.73,0,0x4a5236,{sy:.72});p.C('root',.142,.142,.04,0,1.7,0,k,{},14);p.B('root',.18,.04,.05,0,1.64,.11,C_.dark);
  p.S('root',.018,-.04,1.69,.105,C_.dark);p.S('root',.018,.04,1.69,.105,C_.dark);
},
soldierGun:function(p){p.B('root',.05,.09,.7,.14,1.26,.42,C_.dark);p.B('root',.045,.16,.06,.14,1.16,.48,C_.dark,{rx:.2});p.B('root',.05,.11,.22,.14,1.24,.02,0x4a3a28);p.C('root',.016,.016,.28,.14,1.28,.88,C_.dark,{rx:Math.PI/2},6);p.B('root',.03,.05,.12,.14,1.33,.4,C_.dark);},
rocketGun:function(p,k){p.C('root',.065,.065,1.15,.17,1.5,.12,0x55603e,{rx:Math.PI/2},10);p.K('root',.1,.32,.17,1.5,.86,0x3c4430,{rx:Math.PI/2},10);p.C('root',.07,.07,.12,.17,1.5,-.46,C_.dark,{rx:Math.PI/2},10);p.B('root',.04,.14,.05,.17,1.38,.25,C_.dark);p.B('root',.08,.06,.1,.17,1.6,.0,C_.dark);p.B('root',.3,.4,.18,-.0,1.32,-.24,0x5a4a36);p.C('root',.06,.06,.42,-.12,1.45,-.26,0x4a5236,{},8);},
scout:function(p,k){
  p.B('root',1.7,.25,3.9,0,.6,0,C_.dark);p.B('root',1.9,.55,3.6,0,.98,-.1,C_.olive);
  p.B('root',1.82,.32,1.25,0,1.36,1.15,C_.olive,{rx:.06});p.B('root',1.3,.36,.06,0,1.2,1.79,C_.dark);
  for(var i=0;i<5;i++)p.B('root',.04,.28,.07,-.5+i*.25,1.2,1.82,C_.steel);
  p.S('root',.1,-.68,1.28,1.78,C_.lamp,{glow:1});p.S('root',.1,.68,1.28,1.78,C_.lamp,{glow:1});
  p.B('root',2.3,.12,.22,0,.85,1.85,C_.steel);p.B('root',2.0,.12,.2,0,.85,-1.95,C_.steel);
  [[-1,1.35],[1,1.35],[-1,-1.35],[1,-1.35]].forEach(function(w){p.B('root',.36,.1,1.1,w[0]*.98,1.14,w[1],C_.olv2);p.wheel('root',.42,.34,w[0]*.98,.42,w[1]);});
  p.B('root',1.8,.06,.06,0,1.62,.45,C_.dark);p.B('root',1.7,.55,.04,0,1.85,.45,C_.glass,{rx:-.25});p.B('root',.06,.6,.06,-.88,1.85,.45,C_.dark);p.B('root',.06,.6,.06,.88,1.85,.45,C_.dark);
  p.B('root',.55,.5,.5,-.42,1.45,-.15,0x3f3a30);p.B('root',.55,.5,.5,.42,1.45,-.15,0x3f3a30);p.B('root',.55,.55,.12,-.42,1.75,-.42,0x3f3a30);p.B('root',.55,.55,.12,.42,1.75,-.42,0x3f3a30);
  p.C('root',.04,.04,1.1,-.85,1.8,-.9,C_.dark,{},6);p.C('root',.04,.04,1.1,.85,1.8,-.9,C_.dark,{},6);p.C('root',.04,.04,1.74,0,2.35,-.9,C_.dark,{rz:Math.PI/2},6);
  p.wheel('root',.4,.25,0,1.25,-2.05);p.B('root',1.6,.35,.6,0,1.35,-1.45,C_.olv2);p.B('root',.4,.3,.2,.5,1.65,-1.45,0x4e5538);
  p.C('root',.26,.26,.02,0,1.53,1.15,k,{rx:.06},16);p.C('root',.12,.12,.03,0,1.535,1.15,C_.white,{rx:.06},12);
  p.B('root',.02,.14,2.6,-.96,1.12,-.1,k);p.B('root',.02,.14,2.6,.96,1.12,-.1,k);
  p.C('root',.012,.012,2.2,.75,2.6,-1.7,C_.dark,{},4);
  p.node('head',0,1.9,-.75);
  p.C('head',.045,.045,.6,0,-.25,0,C_.dark,{},6);p.B('head',.1,.12,1.05,0,.1,.35,C_.dark);p.C('head',.025,.025,.35,0,.12,1.0,C_.dark,{rx:Math.PI/2},6);
  p.B('head',.16,.14,.22,.13,.05,.1,C_.olive);p.B('head',.55,.36,.03,0,.18,.18,C_.olive);
},
tank:function(p,k){
  var T=0x6b6a4e,T2=0x575741;
  [-1,1].forEach(function(s){
    p.X('root',[[-3.55,.12],[3.3,.12],[3.75,.62],[3.45,1.08],[-3.5,1.08],[-3.85,.6]],.62,s*1.5,0,0,C_.rub);
    for(var i=0;i<6;i++)p.C('root',.38,.38,.66,s*1.5,.48,-2.5+i*1.0,0x3a3934,{rz:Math.PI/2},12);
    p.C('root',.42,.42,.66,s*1.5,.68,3.2,0x3a3934,{rz:Math.PI/2},12);p.C('root',.4,.4,.66,s*1.5,.66,-3.35,0x3a3934,{rz:Math.PI/2},12);
    p.B('root',.08,.48,6.3,s*1.83,1.02,.05,T2);p.B('root',.09,.12,6.0,s*1.86,1.12,.05,k);
    p.B('root',.3,.3,1.2,s*1.55,1.42,-.6,T2);p.B('root',.32,.18,.5,s*1.55,1.4,1.4,0x46463a);
  });
  p.X('root',[[-3.5,.78],[3.0,.78],[3.62,1.38],[3.3,1.9],[-3.3,1.9],[-3.62,1.5]],2.9,0,0,0,T);
  p.B('root',3.75,.06,6.9,0,1.3,0,T2);
  for(var i=0;i<5;i++)p.B('root',2.0,.05,.14,0,1.93,-1.8-i*.32,C_.dark);
  p.B('root',2.3,.05,.9,0,1.93,-3.0,C_.dark);
  p.S('root',.12,-1.15,1.62,3.38,C_.lamp,{glow:1});p.S('root',.12,1.15,1.62,3.38,C_.lamp,{glow:1});
  p.B('root',.3,.12,.15,-.8,1.0,3.65,C_.dark);p.B('root',.3,.12,.15,.8,1.0,3.65,C_.dark);
  p.C('root',.2,.2,.18,-1.2,1.95,-3.1,C_.dark,{},8);p.C('root',.2,.2,.18,1.2,1.95,-3.1,C_.dark,{},8);
  p.node('head',0,1.9,-.3);
  p.X('head',[[-1.85,0],[1.3,0],[2.05,.35],[1.6,.88],[-1.6,.88],[-1.95,.4]],2.5,0,0,0,T);
  p.B('head',2.3,.4,.6,0,.42,-2.15,C_.dark);for(var j=0;j<4;j++)p.B('head',.06,.45,.06,-1.05+j*.7,.45,-2.45,C_.dark);
  p.B('head',1.0,.62,.45,0,.42,2.05,T2);
  p.C('head',.12,.14,4.6,0,.45,4.4,0x3b3a33,{rx:Math.PI/2},10);p.C('head',.18,.18,.45,0,.45,6.6,C_.dark,{rx:Math.PI/2},10);p.C('head',.16,.16,.9,0,.45,3.0,0x45443b,{rx:Math.PI/2},10);
  p.C('head',.38,.42,.32,-.55,1.04,-.45,T,{},12);p.C('head',.34,.34,.06,-.55,1.22,-.45,T2,{},12);
  p.B('head',.06,.08,.7,.55,1.08,-.2,C_.dark);p.B('head',.18,.14,.2,.55,.98,-.55,C_.olv2);
  for(var s=-1;s<=1;s+=2)for(var q=0;q<3;q++)p.C('head',.07,.07,.3,s*1.15,.6+q*.12,1.25,C_.dark,{rx:-1.1,rz:s*.4},6);
  p.C('head',.012,.012,2.6,.85,2.0,-1.5,C_.dark,{},4);
  p.C('head',.3,.3,.02,-1.27,.45,0,k,{rz:Math.PI/2},16);p.C('head',.3,.3,.02,1.27,.45,0,k,{rz:Math.PI/2},16);
  p.C('head',.13,.13,.03,-1.28,.45,0,C_.white,{rz:Math.PI/2},12);p.C('head',.13,.13,.03,1.28,.45,0,C_.white,{rz:Math.PI/2},12);
  p.B('head',2.52,.1,1.6,0,.9,-.3,k);
},
truckCab:function(p,cabC,trim){
  p.B('root',1.6,.35,8,0,.85,0,C_.dark);
  p.X('root',[[0,0],[2.15,0],[2.4,1.25],[2.05,2.3],[0,2.4]],2.5,0,1.02,2.0,cabC);
  p.B('root',2.22,.78,.05,0,2.68,4.28,C_.glass,{rx:-.33});p.B('root',.04,.62,1.0,-1.26,2.85,3.1,C_.glass);p.B('root',.04,.62,1.0,1.26,2.85,3.1,C_.glass);
  p.B('root',1.7,.62,.05,0,1.65,4.42,C_.dark);for(var i=0;i<6;i++)p.B('root',1.6,.04,.06,0,1.4+i*.1,4.44,C_.steel);
  p.B('root',2.55,.26,.22,0,1.08,4.46,C_.steel);
  p.B('root',.32,.2,.06,-.98,1.55,4.44,C_.lamp,{glow:1});p.B('root',.32,.2,.06,.98,1.55,4.44,C_.lamp,{glow:1});
  p.B('root',.08,.3,.2,-1.32,2.6,3.9,C_.dark);p.B('root',.08,.3,.2,1.32,2.6,3.9,C_.dark);
  p.B('root',.5,.08,.5,-1.0,1.25,2.05,C_.steel);p.B('root',.5,.08,.5,1.0,1.25,2.05,C_.steel);
  p.B('root',2.52,.1,2.45,0,3.44,3.2,trim);
  [[2.8],[-1.6],[-3.0]].forEach(function(z){p.wheel('root',.55,.42,-1.15,.55,z[0]);p.wheel('root',.55,.42,1.15,.55,z[0]);p.B('root',.5,.1,1.3,-1.15,1.18,z[0],C_.dark);p.B('root',.5,.1,1.3,1.15,1.18,z[0],C_.dark);});
},
harv:function(p,k){
  MODELS.truckCab(p,k,0xd8d4c8);
  p.C('root',1.32,1.32,5.0,0,2.45,-1.35,0xeeebe2,{rx:Math.PI/2},18);
  p.S('root',1.32,0,2.45,1.15,0xe2dfd6,{sz:.35});p.S('root',1.32,0,2.45,-3.85,0xe2dfd6,{sz:.35});
  for(var i=0;i<4;i++)p.C('root',1.38,1.38,.12,0,2.45,-3.2+i*1.25,C_.steel,{rx:Math.PI/2},18);
  p.C('root',1.345,1.345,.6,0,2.45,-1.35,k,{rx:Math.PI/2},18);
  p.C('root',.4,.4,.2,0,3.82,-1.0,C_.steel,{},12);p.C('root',.12,.12,1.6,.9,3.2,-3.6,C_.steel,{rz:.5},8);
  for(var r=0;r<5;r++)p.B('root',.5,.04,.04,-1.25,1.4+r*.35,-3.8,C_.steel);p.B('root',.04,1.8,.04,-1.5,2.2,-3.8,C_.steel);p.B('root',.04,1.8,.04,-1.0,2.2,-3.8,C_.steel);
  p.node('blink',0,3.62,3.2);p.C('blink',.13,.13,.18,0,0,0,C_.ora,{glow:1},10);
},
arty:function(p,k){
  MODELS.truckCab(p,0x5d6646,k);
  p.B('root',2.5,.2,5.2,0,1.12,-1.5,C_.olv2);p.B('root',.1,.4,5.2,-1.25,1.32,-1.5,C_.olv2);p.B('root',.1,.4,5.2,1.25,1.32,-1.5,C_.olv2);
  [-1,1].forEach(function(s){p.B('root',.18,1.1,.18,s*1.35,.75,-3.6,C_.dark);p.B('root',.5,.08,.5,s*1.35,.2,-3.6,C_.steel);});
  p.node('head',0,1.45,-1.9);
  p.C('head',1.05,1.15,.35,0,.18,0,C_.dark,{},16);p.B('head',.5,1.0,.5,0,.8,.2,C_.olv2);
  p.node('rack',0,1.2,.1,'head',[-.5,0,0]);
  p.B('rack',2.3,1.15,4.2,0,.55,-.2,0x5d6646);p.B('rack',2.32,.12,4.22,0,.6,-.2,k);
  for(var i=0;i<12;i++)p.C('rack',.14,.14,.06,-.85+(i%6)*.34,(i<6?.85:.3),1.92,C_.dark,{rx:Math.PI/2},8);
  p.B('rack',.06,1.2,.06,-1.17,.55,1.9,C_.dark);p.B('rack',.06,1.2,.06,1.17,.55,1.9,C_.dark);
},
hq0:function(p,k){
  p.B('root',31,.6,23,0,.3,0,C_.conc2);
  p.B('root',29.6,9.4,21.6,0,5.2,0,0x5f8fa8);
  for(var f=0;f<4;f++)p.B('root',30.4,.4,22.4,0,.6+f*3.15,0,0xdadcd8);
  for(var i=0;i<16;i++){var x=-14.8+i*1.97;p.B('root',.18,9.5,.18,x,5.3,10.85,0xcfd2d0);p.B('root',.18,9.5,.18,x,5.3,-10.85,0xcfd2d0);}
  for(i=0;i<12;i++){var z=-10.8+i*1.96;p.B('root',.18,9.5,.18,14.85,5.3,z,0xcfd2d0);p.B('root',.18,9.5,.18,-14.85,5.3,z,0xcfd2d0);}
  p.B('root',8,.35,3.4,4,3.4,12.6,0xdadcd8);p.C('root',.18,.18,3.2,1,1.8,13.9,C_.steel,{},8);p.C('root',.18,.18,3.2,7,1.8,13.9,C_.steel,{},8);
  p.B('root',3.2,2.6,.1,4,1.6,10.92,0x2a3a44);
  p.B('root',9,25,9,-9,12.5,-4,0xd8dcde);
  for(f=0;f<7;f++){p.B('root',9.08,1.4,9.08,-9,3+f*3.1,-4,0x5f8fa8);}
  p.B('root',9.6,1.6,9.6,-9,25.6,-4,k);p.B('root',4,2,3,-9,27.4,-4,0xb8bcbe);
  p.C('root',.12,.12,9,-7.4,31,-5.4,C_.steel,{},6);p.C('root',.08,.08,6,-10.6,29.5,-2.8,C_.steel,{},6);
  p.S('root',.9,-10.4,27.6,-6.6,C_.white,{sz:.35,rx:-.6});
  p.S('root',.15,-7.4,35.5,-5.4,C_.red,{glow:1});
  for(i=0;i<4;i++)p.B('root',2,1.4,1.6,6+i*2.6,11.5,-7,0xa9adad);
  p.C('root',4.2,4.2,.1,7,10.85,3,0x3a3c3e,{},24);p.B('root',.5,.05,3,5.9,10.92,3,C_.white);p.B('root',.5,.05,3,8.1,10.92,3,C_.white);p.B('root',1.7,.05,.5,7,10.92,3,C_.white);
  p.B('root',10,4,.4,6,13.2,10.6,k);p.B('root',9,.6,.42,6,12.4,10.62,C_.white);
  for(i=0;i<3;i++){p.C('root',.07,.07,10,-14+i*2,5,15.6,C_.steel,{},6);p.B('root',1.6,1,.04,-13.2+i*2,9.3,15.6,i===1?C_.white:k);}
  for(i=0;i<4;i++){p.C('root',.08,.08,5,14+i*0,2.5,14-i*6,C_.dark,{},6);p.S('root',.25,14,5.1,14-i*6,C_.lamp,{glow:1});}
  for(i=0;i<6;i++)p.B('root',2.3,.03,4.6,-13+i*3,0.62,16.5,C_.white);
},
hq1:function(p,k){
  p.B('root',27,.8,15,0,.4,0,0x8a7e6c);
  p.B('root',26,7.6,14,0,4.4,0,0xdccdaa);
  p.X('root',[[-7.6,0],[7.6,0],[0,6]],26.8,0,8.2,0,0x8e3b28);
  for(var i=0;i<4;i++){p.B('root',1.6,1.8,1.4,-9+i*6,9.6,4.9,0xdccdaa);p.X('root',[[-.9,0],[.9,0],[0,.9]],1.8,-9+i*6,10.5,4.9,0x8e3b28,{ry:Math.PI/2});p.win('root',.8,.9,-9+i*6,9.6,5.62,0);}
  for(i=0;i<6;i++){p.win('root',1.2,1.6,-10+i*4,3.2,7.04,0);p.win('root',1.2,1.6,-10+i*4,6.4,7.04,0);p.win('root',1.2,1.6,-10+i*4,3.2,-7.04,Math.PI);}
  p.B('root',2.6,3.4,.3,0,1.9,7.1,0x5a3c26);p.X('root',[[-1.6,0],[1.6,0],[0,1.2]],.4,0,3.6,7.1,0xdccdaa,{ry:Math.PI/2});
  p.B('root',1.2,3,1.2,-8,13,-2,0x9a8a70);p.B('root',1.2,3,1.2,8,13,2,0x9a8a70);
  p.B('root',12,7,10,19,3.5,-1,0x7a5236);p.X('root',[[-5.4,0],[5.4,0],[0,4]],12.4,19,7,-1,0x5e4a3a);
  p.B('root',5,5.5,.2,19,2.75,4.05,0x5e3e26);p.B('root',.2,5.6,.25,19,2.8,4.1,0x3e2a1a);p.B('root',5,.2,.25,19,2.8,4.1,0x3e2a1a,{rz:.85});
  p.C('root',3.6,3.6,16,-17,8,-5,0xbfc2c2,{},18);p.S('root',3.6,-17,16,-5,0x9ea2a2,{sy:.55});
  p.C('root',3.0,3.0,13,-17,6.5,3,0xbfc2c2,{},18);p.S('root',3.0,-17,13,3,0x9ea2a2,{sy:.55});
  for(i=0;i<4;i++)p.C('root',3.7,3.7,.2,-17,2+i*3.6,-5,C_.steel,{},18);
  p.B('root',.4,16,.4,-14.2,8,-1,C_.steel);
  for(i=0;i<4;i++)p.B('root',1.4,4,.1,-9+i*6,4.2,7.06,k);
  p.C('root',.08,.08,6,0,14.5,0,C_.steel,{},6);p.B('root',2,1.2,.05,1,16.6,0,k);
  for(i=0;i<5;i++)p.C('root',.75,.75,1.4,8+i*1.6,.75,10,0xd9b85a,{rz:Math.PI/2},12);
  for(i=0;i<14;i++){p.B('root',.12,1.2,.12,-14+i*2.2,.6,11,0x6e5236);}p.B('root',30,.1,.06,-0,1,11,0x6e5236);
},
barracks:function(p,k){
  p.B('root',24,.5,16,0,.25,0,C_.conc2);
  p.B('root',22,4.4,10,0,2.6,-1.5,0xc4ba9a);
  p.X('root',[[-5.8,0],[5.8,0],[0,3.2]],22.6,0,4.8,-1.5,0x55604c);
  p.B('root',22.7,.25,.3,0,4.85,4.25,k);p.B('root',22.7,.25,.3,0,4.85,-7.25,k);
  for(var i=0;i<7;i++){if(i!==3)p.win('root',1.3,1.1,-9+i*3,3.0,3.54,0);p.win('root',1.3,1.1,-9+i*3,3.0,-6.54,Math.PI);}
  p.B('root',2,2.8,.2,0,1.9,3.6,0x3f4a3a);p.B('root',3.2,.2,1.6,0,3.5,4.2,0x55604c);p.B('root',2.4,.6,.1,0,4.15,3.56,k);
  p.B('root',1,2,1,7,6.4,-3,0x9a8a70);
  for(var a=0;a<18;a++){var an=a/17*Math.PI,x=Math.cos(an)*9,z=5+Math.sin(an)*2.4;p.bag('root',x,.7,z+1.2,an);p.bag('root',x*.98,.98,z+1.2,an+.3);}
  p.C('root',.08,.08,11,-10.5,6,5.5,C_.steel,{},6);p.B('root',2.6,1.6,.05,-9.2,10.6,5.5,k);
  [[9,-6.5]].forEach(function(t){for(var l=0;l<4;l++)p.B('root',.25,7,.25,t[0]+(l%2?1.2:-1.2),3.8,t[1]+(l<2?1.2:-1.2),0x6e5236);p.B('root',3.2,.2,3.2,t[0],7.3,t[1],0x6e5236);p.rail('root',[[t[0]-1.5,t[1]-1.5],[t[0]+1.5,t[1]-1.5],[t[0]+1.5,t[1]+1.5],[t[0]-1.5,t[1]+1.5]],7.4,1,0x6e5236);p.K('root',2.6,1.4,t[0],9.6,t[1],0x55604c,{ry:Math.PI/4},4);p.S('root',.18,t[0],8.4,t[1]+1.4,C_.lamp,{glow:1});});
  for(i=0;i<3;i++){p.B('root',.1,1.4,.1,-6+i*2,.7+.5,7.5,C_.dark);}p.B('root',4.2,.1,.1,-4,1.9,7.5,C_.dark);
},
refinery:function(p,k){
  p.B('root',27,.5,26,0,.25,0,C_.conc2);
  p.B('root',16,1,11,-4,.9,-1,0x7e6a58);p.B('root',16,7.5,11,-4,5.1,-1,C_.brick);
  for(var i=0;i<4;i++){p.X('root',[[0,0],[2.75,0],[0,1.8]],16,-4,8.85,-6.5+i*2.75,0x6e5a4a);p.B('root',16,1.6,.06,-4,9.7,-6.5+i*2.75+.02,0x8fb0bd,{rx:0});}
  for(i=0;i<6;i++){p.win('root',1.1,2.6,-10.5+i*2.6,4.6,4.54,0,0x3a5260,0xe0d6c4);p.win('root',1.1,1.2,-10.5+i*2.6,7.4,4.54,0,0x3a5260,0xe0d6c4);}
  p.B('root',3.2,3.6,.2,-4,2.2,4.6,0x4a3a2c);p.B('root',6,1.2,.12,-4,8.6,4.6,k);
  p.C('root',.95,1.4,24,-11,12,-5,C_.brick,{},12);for(i=0;i<3;i++)p.C('root',1.15-i*.08,1.18-i*.08,.5,-11,8+i*6,-5,C_.white,{},12);p.C('root',1.05,1.05,.8,-11,24.2,-5,0x5a4a40,{},12);
  for(i=0;i<3;i++){var z=-6+i*5.4;p.C('root',2.5,2.5,14,8.5,7.5,z,0xe9e4d8,{},18);p.K('root',2.6,2,8.5,15.5,z,0xbdb7aa,{},18);for(var r=0;r<3;r++)p.C('root',2.55,2.55,.2,8.5,3+r*4.5,z,C_.steel,{},18);p.B('root',.08,13,.08,6.0,7.5,z+.4,C_.steel);p.B('root',.08,13,.08,6.0,7.5,z-.4,C_.steel);}
  p.B('root',1.2,.2,12,8.5,15.6,-.6,C_.steel);p.rail('root',[[7.9,-6.6],[9.1,-6.6],[9.1,5.4],[7.9,5.4]],15.7,.9,C_.steel);
  p.B('root',1.2,1,11.5,6,9,7.5,C_.steel,{rx:-.72});p.B('root',1.4,.3,11.5,6,9.6,7.5,C_.dark,{rx:-.72});
  p.B('root',10,.4,7.5,4,.45,10,0x6e6a64);p.hazard('root',10,4,.7,13.6,0);p.hazard('root',10,4,.7,6.4,0);
  for(i=0;i<3;i++)p.C('root',.25,.25,10,-12.4,2+i*.8,-1,C_.steel,{rx:Math.PI/2},8);
  p.S('root',.25,4,4,13,C_.lamp,{glow:1});p.C('root',.08,.08,4,4,2,13.2,C_.dark,{},6);
},
factory:function(p,k){
  p.B('root',32,.5,22,0,.25,0,C_.conc2);
  p.B('root',28,6,18,0,3.2,0,0x9da3a6);
  p.add('root',new THREE.CylinderGeometry(9,9,28,24,1,false,0,Math.PI),0x7f8a8f,0,6.2,0,{rz:Math.PI/2});
  for(var i=0;i<8;i++)p.add('root',new THREE.CylinderGeometry(9.12,9.12,.3,24,1,true,0,Math.PI),0x5f686c,-13.5+i*3.85,6.2,0,{rz:Math.PI/2});
  for(i=0;i<4;i++)p.B('root',2,.25,14,-10.5+i*7,14.8,0,0x8fb0bd,{rx:0});
  p.B('root',.4,7.5,12,14.1,3.95,0,0x4a4640);for(i=0;i<8;i++)p.B('root',.42,.06,11.8,14.12,.6+i*.9,0,0x3a3630);
  for(i=0;i<14;i++){p.B('root',.45,.5,.45,14.2,.45+i*.6,6.3,i%2?C_.dark:C_.yel);p.B('root',.45,.5,.45,14.2,.45+i*.6,-6.3,i%2?C_.dark:C_.yel);}
  p.B('root',.5,1,13,14.2,8.4,0,k);p.S('root',.3,14.6,9.3,0,C_.lamp,{glow:1});
  p.B('root',28.3,.9,18.3,0,5.6,0,k);
  p.B('root',7,5.5,7,-10,3,12,0xc8c6be);p.B('root',7.3,.4,7.3,-10,5.9,12,0x6e6a64);for(i=0;i<3;i++)p.win('root',1.4,1.2,-12.3+i*2.3,3.6,15.54,0);
  for(i=0;i<3;i++){p.C('root',.6,.6,3,-9+i*6,15.5,-4.5,C_.steel,{},10);p.K('root',.9,.6,-9+i*6,17.2,-4.5,C_.steel,{},10);}
  p.C('root',.2,.2,9,-14.5,4.5,-9.6,C_.dark,{},6);
},
radar:function(p,k){
  p.B('root',11,.4,11,0,.2,0,C_.conc2);
  var L=[[-2.6,-2.6],[2.6,-2.6],[2.6,2.6],[-2.6,2.6]],top=1.6,h=16;
  var tl=Math.atan((2.6-top)/h);L.forEach(function(a){p.C('root',.17,.25,h+.3,(a[0]+a[0]*top/2.6)/2,h/2,(a[1]+a[1]*top/2.6)/2,0x7d7f80,{rz:(a[0]>0?1:-1)*tl,rx:(a[1]>0?-1:1)*tl},6);});
  for(var lv=0;lv<4;lv++){var y0=lv*4+.5,y1=y0+4,s0=2.6-(2.6-top)*(y0/h),s1=2.6-(2.6-top)*(y1/h);
    for(var f=0;f<4;f++){var ax=f%2===0,sg=f<2?-1:1;
      var L0=Math.hypot(2*s0,4),ang=Math.atan2(2*(s0+s1)/2,4);
      if(ax){p.B('root',.08,L0,.08,0,(y0+y1)/2,sg*(s0+s1)/2,0x8a8c8d,{rz:ang});p.B('root',.08,L0,.08,0,(y0+y1)/2,sg*(s0+s1)/2,0x8a8c8d,{rz:-ang});}
      else{p.B('root',.08,L0,.08,sg*(s0+s1)/2,(y0+y1)/2,0,0x8a8c8d,{rx:ang});p.B('root',.08,L0,.08,sg*(s0+s1)/2,(y0+y1)/2,0,0x8a8c8d,{rx:-ang});}
    }
    p.B('root',2*s1,.1,.1,0,y1,s1,0x8a8c8d);p.B('root',2*s1,.1,.1,0,y1,-s1,0x8a8c8d);p.B('root',.1,.1,2*s1,s1,y1,0,0x8a8c8d);p.B('root',.1,.1,2*s1,-s1,y1,0,0x8a8c8d);
  }
  p.B('root',5.6,.3,5.6,0,16.2,0,0x6d7071);p.rail('root',[[-2.7,-2.7],[2.7,-2.7],[2.7,2.7],[-2.7,2.7]],16.3,1,C_.yel);
  p.B('root',3,2.4,3,0,17.6,0,k);p.B('root',.9,1.8,.06,0,17.3,1.53,C_.dark);p.win('root',1,.6,1.53,17.9,0,Math.PI/2);
  p.B('root',3.6,1.6,2.4,4,1,3,0xc8c6be);p.B('root',3.8,.2,2.6,4,1.9,3,k);
  p.node('spin',0,18.8,0);
  p.C('spin',.22,.22,2.4,0,1.2,0,C_.steel,{},8);
  p.add('spin',new THREE.SphereGeometry(4.2,20,10,0,6.3,0,1.0),0xe8eaea,0,4.2,-1.8,{rx:-1.85});
  p.C('spin',.04,.04,3.2,0,3.4,.6,C_.dark,{rx:-.35},4);p.C('spin',.04,.04,3.2,0,3.4,.6,C_.dark,{rx:-.35,rz:.6},4);p.S('spin',.25,0,4.8,1.6,C_.steel);
  p.node('blink',0,22.6,0);p.S('blink',.2,0,0,0,C_.red,{glow:1});p.C('root',.05,.05,4,0,20.6,0,C_.dark,{},4);
},
repair:function(p,k){
  p.B('root',20,.6,20,0,.3,0,0x77736c);
  p.hazard('root',20,0,.64,9.6,0);p.hazard('root',20,0,.64,-9.6,0);p.hazard('root',20,9.6,.64,0,Math.PI/2);p.hazard('root',20,-9.6,.64,0,Math.PI/2);
  for(var i=0;i<6;i++)p.B('root',.25,.04,3,-4+i*1.6+(i>2?1.6:0),.62,0,C_.white);
  [-1,1].forEach(function(s){p.B('root',.5,10,.5,-7,5,s*6,k);p.B('root',.5,10,.5,7,5,s*6,k);p.B('root',14.5,.6,.6,0,10,s*6,k);p.B('root',.4,.4,12,-7,9.6,0,k);p.B('root',.4,.4,12,7,9.6,0,k);});
  p.B('root',1.2,.8,12.4,1,10.6,0,C_.yel);p.B('root',1.4,1,1.4,1,9.9,0,C_.dark);p.C('root',.04,.04,4,1,7.4,0,C_.dark,{},4);p.B('root',.6,.4,.4,1,5.3,0,C_.steel);
  p.B('root',5,4,4,7,2.6,-7.5,0xbdb6a6);p.B('root',5.3,.4,4.3,7,4.8,-7.5,0x55604c);p.B('root',3.4,2.8,.1,7,1.9,-5.45,0x8a8884);for(i=0;i<7;i++)p.B('root',3.4,.05,.12,7,.7+i*.38,-5.4,0x6e6c68);
  for(i=0;i<4;i++)p.add('root',new THREE.TorusGeometry(.45,.2,8,14),C_.rub,-8,.85+i*.38,-8,{rx:Math.PI/2});
  for(i=0;i<3;i++)p.B('root',.35,.5,.2,-6+i*.45,.85,-8.6,i===1?0xc0392b:0x4e5538);
  p.C('root',.08,.08,6,-9.4,3.6,9.4,C_.dark,{},6);p.S('root',.3,-9.4,6.7,9.4,C_.lamp,{glow:1});p.C('root',.08,.08,6,9.4,3.6,9.4,C_.dark,{},6);p.S('root',.3,9.4,6.7,9.4,C_.lamp,{glow:1});
},
mg:function(p,k){
  for(var l=0;l<3;l++)for(var a=0;a<20;a++){var an=(a+l*.5)/20*Math.PI*2;if(Math.abs(an-Math.PI/2)<.45&&l<2)continue;p.bag('root',Math.sin(an)*(3.7-l*.08),.17+l*.29,Math.cos(an)*(3.7-l*.08),an+Math.PI/2);}
  p.C('root',2.6,3.0,2.4,0,1.2,0,0xa8a397,{},10);p.B('root',2.4,.25,.4,0,1.8,2.55,C_.dark,{});p.C('root',2.7,2.7,.25,0,2.45,0,0x8a8578,{},10);
  for(var r=0;r<4;r++)p.B('root',.6,.08,.08,0,.4+r*.45,-3.1,C_.steel);
  p.node('head',0,2.6,0);
  p.C('head',1.35,1.55,1.1,0,.5,0,k,{},10);p.B('head',2.2,.9,.12,0,.75,1.35,0x4e5538);
  [-.3,.3].forEach(function(x){p.B('head',.14,.16,1.2,x,.75,1.5,C_.dark);p.C('head',.05,.05,1.6,x,.78,2.6,C_.dark,{rx:Math.PI/2},6);p.C('head',.08,.08,.3,x,.78,3.35,C_.dark,{rx:Math.PI/2},6);});
  p.B('head',.4,.35,.5,.75,.7,.6,C_.olive);p.B('head',.4,.35,.5,-.75,.7,.6,C_.olive);p.C('head',.012,.012,2,-.9,1.9,-.6,C_.dark,{},4);
},
rturret:function(p,k){
  p.X('root',[[-3.2,0],[3.2,0],[2.9,1.3],[-2.9,1.3]],6.4,0,0,0,C_.conc2);
  for(var i=0;i<4;i++)p.B('root',1.2,.3,.45,-3.8,.15+i*.3,1.2-i*.45,C_.conc);
  p.rail('root',[[-3,-3],[3,-3],[3,3],[-3,3]],1.3,.9,C_.yel);
  p.C('root',1.2,1.6,2.6,0,2.6,0,0x7d8284,{},12);
  p.node('head',0,3.9,0);
  p.C('head',1.9,1.9,.5,0,.25,0,C_.dark,{},16);p.B('head',.8,1.4,1.0,0,1.0,-.2,0x6d7071);
  p.C('head',.05,.05,2.4,0,2.0,-1.6,C_.dark,{},4);p.B('head',1.4,.9,.08,0,3.0,-1.6,0x8a8c8d);
  p.node('rack',0,1.4,0,'head',[-.35,0,0]);
  [-1.25,1.25].forEach(function(x){p.B('rack',1.2,1.3,3.2,x,0,0,k);p.B('rack',1.22,.1,3.22,x,.66,0,C_.white);for(var t=0;t<4;t++)p.C('rack',.22,.22,.08,x+(t%2?.28:-.28),(t<2?.3:-.3),1.62,C_.dark,{rx:Math.PI/2},10);});
  p.B('rack',1.3,.3,.4,0,0,0,C_.steel);
}
};
var _tank=MODELS.tank;
MODELS.tank=function(p,k){
  _tank(p,k);
  [-1,1].forEach(function(s){
    p.B('root',.07,.52,5.6,s*1.97,.86,.1,0x5d5c44);
    for(var q=0;q<6;q++)p.B('root',.09,.5,.04,s*2.0,.86,-2.4+q*.95,0x45453a);
    for(var i=0;i<24;i++)p.B('root',.62,.05,.14,s*1.5,1.1,-3.3+i*.28,0x2d2c28);
  });
  for(var j=0;j<7;j++)p.B('head',.36,.26,.16,-1.0+j*.33,.52,1.55,0x50503b,{rx:-.5});
  [-1,1].forEach(function(s){for(var j=0;j<3;j++)p.B('head',.14,.34,.5,s*1.32,.5,-.2+j*.62,0x50503b);});
  p.B('head',.9,.5,.5,0,.5,-2.55,0x4a4a37);
};
var MCACHE={};
function buildModel(type,team,real){
  if(UGT&&UGT[type])return ugModel(type,team,real);   // glTF šablona je načtená (UGT je var, před přiřazením undefined)
  var key=type+'_'+team+(type==='hero'?FACT[team]:''),c=MCACHE[key];
  if(!c){
    var p=new PB(),k=TC[team];
    if(type==='hq')MODELS[team?'hq1':'hq0'](p,k);
    else if(type==='soldier'){MODELS.soldier(p,k);MODELS.soldierGun(p,k);}
    else if(type==='rocket'){MODELS.soldier(p,k);MODELS.rocketGun(p,k);}
    else if(type==='hero'){var fc=FACT[team];(fc==='poust'?MODELS.heroPoust:(fc==='syn'?MODELS.heroSyn:MODELS.heroPra))(p,k);}
    else if(type==='sniper'||type==='engi'||type==='medic'){MODELS.soldier(p,k);MODELS.soldierGun(p,k);}   // fáze 10: bez GLB jako pěšák
    else if(type==='mech')MODELS.harv(p,k);else if(type==='apc')MODELS.tank(p,k);   // bez units2 (nemají starý GLB): sběrač / tank z primitiv
    else MODELS[type](p,k);
    c=MCACHE[key]={};
    for(var nd in p.n){var q=p.n[nd];c[nd]={s:q.s.length?mergeGeos(q.s,nd==='root'?2:1):null,g:q.g.length?mergeGeos(q.g):null,piv:p.piv[nd]||[0,0,0],par:p.par[nd],rot:p.rot[nd]};}
  }
  var root=new THREE.Group(),grp={root:root},order=Object.keys(c).sort(function(a,b){return (c[a].par==='root'?0:1)-(c[b].par==='root'?0:1);});
  order.forEach(function(nd){
    var d=c[nd],gq=nd==='root'?root:new THREE.Group();
    if(nd!=='root'){gq.position.set(d.piv[0],d.piv[1],d.piv[2]);if(d.rot)gq.rotation.set(d.rot[0],d.rot[1],d.rot[2]);(grp[d.par]||root).add(gq);}
    grp[nd]=gq;
    if(d.s){if(!d.s.attributes.aTm)ugTm(d.s,team);var m=new THREE.Mesh(d.s,UMAT);m.castShadow=true;m.receiveShadow=true;gq.add(m);}
    if(d.g){gq.add(new THREE.Mesh(d.g,GMAT));}
  });
  root.userData.head=grp.head;root.userData.spin=grp.spin;root.userData.spin2=grp.spin2;root.userData.blink=grp.blink;root.userData.legL=grp.legL;root.userData.legR=grp.legR;
  return root;
}
MODELS.power=function(p,k){
  p.B('root',24,.6,20,0,.3,0,C_.conc2);
  p.B('root',13,8,9,-4,4.6,-3,C_.conc);p.B('root',13.4,.6,9.4,-4,8.9,-3,k);p.B('root',13.2,1.2,.2,-4,3,1.6,C_.dark);
  for(var i=0;i<5;i++)p.B('root',1.2,2.2,.15,-9+i*2.4,5.6,1.6,C_.glass);
  [0,1].forEach(function(j){p.C('root',3.1,4.6,12,6.4,6.6,-5+j*9.5,C_.white,{},16);p.C('root',3.2,3.2,.6,6.4,12.8,-5+j*9.5,C_.steel,{},16);});
  p.C('root',.9,1.2,18,-10,9,5,C_.conc2,{},10);p.C('root',1.0,1.0,2,-10,18.2,5,k,{},10);
  p.node('blink',-10,19.6,5);p.S('blink',.45,0,0,0,C_.red,{glow:1});
  p.B('root',3,3,2.6,2,1.9,6,C_.steel);p.B('root',.2,4,.2,2,4,6,C_.dark);
  for(var q=0;q<3;q++)p.B('root',.4,6,.4,-12+q*.01,8.2,-6.5+q*.01,C_.dark);
};
MODELS.dorm=function(p,k){
  p.B('root',18,.5,11,0,.25,0,C_.conc2);
  p.B('root',16,5,8,0,3,0,C_.sand);p.B('root',16.6,.6,8.6,0,5.8,0,k);p.B('root',16.2,.15,8.2,0,5.5,0,C_.conc2);
  for(var i=0;i<6;i++){p.win('root',1,1.2,-6.5+i*2.6,3.6,4.05,0);p.win('root',1,1.2,-6.5+i*2.6,3.6,-4.05,Math.PI);}
  p.B('root',1.8,2.6,.2,0,1.6,4.1,C_.dark);p.B('root',3,.2,1.6,0,3,4.7,k);
  p.C('root',.06,.06,6,7.5,3,-5,C_.steel,{},6);p.B('root',1.6,.9,.05,8.3,8.5,-5,k);
};
MODELS.silo=function(p,k){
  p.B('root',34,1.2,34,0,.6,0,C_.conc2);p.hazard('root',30,0,1.25,-15.5,0);p.hazard('root',30,0,1.25,15.5,0);
  p.C('root',9,9,.2,0,1.3,0,C_.dark,{},24);p.add('root',new THREE.TorusGeometry(9,.4,6,32),C_.steel,0,1.4,0,{rx:Math.PI/2});
  p.B('root',9,.7,18.4,-5.2,1.6,0,0x5a5e62,{rz:.35});p.B('root',9,.7,18.4,5.2,1.6,0,0x5a5e62,{rz:-.35});
  p.C('root',2.3,2.3,22,0,12,0,0xdedbd3,{},14);p.C('root',2.35,2.35,2.4,0,8,0,k,{},14);p.C('root',2.35,2.35,1.2,0,17,0,C_.red,{},14);
  p.K('root',2.3,7,0,26.5,0,0xc9362a,{},14);
  for(var i=0;i<4;i++){var an=i*Math.PI/2;p.B('root',.35,5,3.2,Math.cos(an)*2.5,3.8,Math.sin(an)*2.5,0xb8b4aa,{ry:-an});}
  [[-1,-1],[1,-1],[-1,1],[1,1]].forEach(function(q){p.B('root',1.3,24,1.3,q[0]*12.6,12.6,q[1]*12.6,C_.steel);p.B('root',1.3,1.3,1.3,q[0]*12.6,25,q[1]*12.6,k);});
  p.B('root',24,.5,.5,0,17,-12.6,C_.steel);p.B('root',24,.5,.5,0,17,12.6,C_.steel);p.B('root',.5,.5,24,-12.6,17,0,C_.steel);p.B('root',.5,.5,24,12.6,17,0,C_.steel);
  p.node('blink',0,28,0);p.S('blink',.6,0,0,0,C_.red,{glow:1});
  for(var j=0;j<8;j++){var a=j/8*Math.PI*2;p.S('root',.28,Math.cos(a)*15.2,1.5,Math.sin(a)*15.2,j%2?C_.lamp:C_.ora,{glow:1});}
};
MODELS.pump=function(p,k){
  p.B('root',17,.5,17,0,.25,0,C_.conc2);
  p.B('root',6.4,3.6,5.2,-4.6,2.3,-4,0xc4ba9a);p.B('root',6.9,.4,5.7,-4.6,4.3,-4,0x6e5a4a);p.B('root',6.5,.5,5.3,-4.6,3.4,-4,k);
  p.B('root',1.5,2.6,.15,-4.6,1.8,-1.3,0x3a2c20);p.win('root',1.1,1,-6.8,2.9,-1.36,0);
  [[-1,-1],[1,-1],[-1,1],[1,1]].forEach(function(q){p.B('root',.35,6,.35,4.6+q[0]*1.9,3.3,-3+q[1]*1.9,C_.steel);});
  p.B('root',4.6,.3,4.6,4.6,6.4,-3,0x5a5e62);
  p.C('root',2.7,2.7,4.2,4.6,8.7,-3,0xa9c4cf,{},20);p.K('root',2.8,1.6,4.6,11.6,-3,C_.steel,{},20);p.C('root',2.75,2.75,.5,4.6,8.7,-3,k,{},20);
  p.B('root',.18,7.8,.5,7.4,4.2,-3,C_.steel);for(var i=0;i<6;i++)p.B('root',.7,.1,.1,7.4,1.2+i*1.2,-3,C_.steel);
  p.C('root',.7,1.1,12,-6,6.5,4.5,C_.steel,{},10);p.B('root',5.6,.5,.7,-6,12.6,4.5,0x4a4640,{rz:.14});p.S('root',.5,-8.7,12.2,4.5,C_.dark);
  p.B('root',.6,.6,2.6,-6,.45,4.5,0x4a4640);p.C('root',.55,.55,13,-1,.9,4.5,C_.steel,{rz:Math.PI/2},8);
  p.C('root',.5,.5,8,2.4,4.8,4.5,C_.steel,{},8);p.C('root',.5,.5,7.4,4.6,.9,.8,C_.steel,{rx:Math.PI/2},8);
  p.C('root',.45,.45,5,4.6,4.5,-3,C_.steel,{},8);
  p.B('root',5,.25,2.6,5.8,.6,6.4,0x6e6a64);p.B('root',4.6,.12,2.2,5.8,.75,6.4,0x3e6d79);
  p.S('root',.25,-1.4,5.4,-1.4,C_.lamp,{glow:1});p.C('root',.08,.08,5,-1.4,2.9,-1.4,C_.dark,{},6);
};
MODELS.depot=function(p,k){
  p.B('root',21,.5,21,0,.25,0,C_.conc2);
  [[-5.4,-4.6,3.4,8],[1.8,-4.8,3.1,7],[7,-4,2.5,6]].forEach(function(t,i){
    p.C('root',t[2],t[2],t[3],t[0],t[3]/2+.6,t[1],0xe9e4d8,{},22);p.K('root',t[2]+.1,1.6,t[0],t[3]+1.4,t[1],0xbdb7aa,{},22);
    p.C('root',t[2]+.05,t[2]+.05,.9,t[0],t[3]*.55,t[1],i%2?C_.red:k,{},22);
    for(var r=0;r<3;r++)p.C('root',t[2]+.08,t[2]+.08,.2,t[0],1.2+r*(t[3]/3.2),t[1],C_.steel,{},22);
    p.B('root',.2,t[3]+1,.5,t[0]+t[2]+.15,t[3]/2+.6,t[1]+.4,C_.steel);
  });
  p.B('root',18,.2,.5,-1.5,9.6,-4,C_.steel);p.rail('root',[[-8,-1.4],[10,-1.4],[10,.6],[-8,.6]],4.2,.9,C_.steel);
  p.C('root',.5,.5,17,-1,1.1,.4,C_.steel,{rz:Math.PI/2},8);p.C('root',.5,.5,17,-1,1.9,.4,0x9a5a2a,{rz:Math.PI/2},8);
  p.B('root',5.4,3.4,4.4,-6,2.2,6.4,0xb8b4aa);p.B('root',5.8,.4,4.8,-6,4.1,6.4,0x5a5e62);p.B('root',5.5,.5,4.5,-6,3.3,6.4,k);
  p.win('root',1.2,1,-7.4,2.6,8.62,0);p.win('root',1.2,1,-4.6,2.6,8.62,0);
  p.B('root',9,.15,6,4.5,.58,6.6,0x4a4640);for(var j=0;j<9;j++)p.B('root',.9,.06,6,.5+j*1,.62,6.6,j%2?C_.yel:C_.dark);
  p.B('root',3.4,2.2,.3,6.5,1.8,4.2,0x4a4640);p.C('root',.35,.35,3.2,10,3,2.8,C_.steel,{rx:Math.PI/2},8);
  p.C('root',.12,.12,9,9.8,5,-8.8,C_.steel,{},6);p.S('root',.4,9.8,9.8,-8.8,C_.ora,{glow:1});
  p.S('root',.25,-9.4,.7,8.5,C_.lamp,{glow:1});
};
MODELS.drone=function(p,k){
  p.C('root',.42,.28,7,0,0,0,0xdad7cf,{rx:Math.PI/2},10);p.K('root',.42,1.6,0,0,4.2,0x3a3d40,{rx:Math.PI/2},10);
  p.B('root',15,.1,1.5,0,.05,.3,0xcfcbc2);p.B('root',3.4,.12,1.52,0,.06,.3,k);p.B('root',2.6,.1,.9,0,.1,-3.1,0xcfcbc2);p.B('root',.1,1.2,1,0,.6,-3.2,0xcfcbc2);
  p.S('root',.5,0,.25,1.6,C_.glass,{sy:.7,sz:1.4});p.S('root',.14,-7.2,.1,.3,C_.red,{glow:1});p.S('root',.14,7.2,.1,.3,0x60ff70,{glow:1});
  p.node('spin',0,0,4.9);p.B('spin',1.6,.07,.1,0,0,0,C_.dark);p.B('spin',.1,.07,1.6,0,0,0,C_.dark);
};
MODELS.htank=MODELS.tank;MODELS.raider=MODELS.scout;
// pokročilé letectvo (Letiště Ruzyně): procedurální modely, +z vpředu, žádné GLB
MODELS.strike=function(p,k){
  var B=0x7a8088;
  p.C('root',.62,.38,9.2,0,0,0,B,{rx:Math.PI/2},10);p.K('root',.38,2.6,0,0,5.8,0x2f3236,{rx:Math.PI/2},10);
  p.S('root',.55,0,.5,2.2,C_.glass,{sy:.7,sz:1.9});
  p.B('root',9.4,.14,2.6,0,-.05,-.3,B,{});p.B('root',3.2,.16,1.7,0,0,-4,B);p.B('root',9.4,.15,.5,0,-.02,-.1,k);
  p.B('root',.14,1.8,1.5,0,.9,-4.2,B);p.B('root',.12,.9,1.1,0,1.1,-3.7,k);
  [-1,1].forEach(function(s){p.C('root',.2,.2,1.6,s*2.6,-.35,.6,0x3b3f44,{rx:Math.PI/2},6);p.K('root',.2,.7,s*2.6,-.35,1.7,0xc9362a,{rx:Math.PI/2},6);p.C('root',.2,.2,1.6,s*4,-.3,.4,0x3b3f44,{rx:Math.PI/2},6);p.K('root',.2,.7,s*4,-.3,1.5,0xc9362a,{rx:Math.PI/2},6);});
  p.S('root',.12,-4.6,.25,0,C_.red,{glow:1});p.S('root',.12,4.6,.25,0,0x60ff70,{glow:1});
};
MODELS.hcarrier=function(p,k){
  var B=0x56604a;
  p.B('root',3.6,3.2,11.5,0,2.4,.4,B);p.S('root',1.8,0,2.5,5.8,B,{sy:.9,sz:1.1});p.S('root',1.2,0,2.7,6.9,C_.glass,{sx:.9,sy:.7,sz:1.1});
  p.C('root',.6,.3,9,0,3.1,-9.2,B,{rx:Math.PI/2},10);p.B('root',.2,3.4,2,0,4.8,-13.2,B,{rx:-.3});p.B('root',3.6,.14,1,0,3.4,-12.4,B);
  p.B('root',1.2,.12,7,0,.7,.4,0x2c2e2a);[-1,1].forEach(function(s){p.C('root',.5,.5,2.6,s*2.1,1.15,-2.2,C_.dark,{rx:Math.PI/2},8);p.C('root',.5,.5,2.6,s*2.1,1.15,3.4,C_.dark,{rx:Math.PI/2},8);p.B('root',.1,1.5,.1,s*2.1,1.8,-2.2,C_.dark);p.B('root',.1,1.5,.1,s*2.1,1.8,3.4,C_.dark);p.B('root',.1,.12,1.4,s*1.8,3.1,.4,k);});
  p.B('root',3.7,.12,2.4,0,3.2,2,k);
  p.S('root',.14,0,1,6,C_.red,{glow:1});
  p.node('spin',0,4.5,4.4);p.C('spin',.5,.5,.5,0,0,0,C_.dark,{},10);
  for(var a=0;a<4;a++){var an=a*Math.PI/2;p.B('spin',.5,.06,9,Math.sin(an)*4.5,.2,Math.cos(an)*4.5,0x2a2a2a,{ry:an});}
  p.node('spin2',0,4.5,-3.2);p.C('spin2',.5,.5,.5,0,0,0,C_.dark,{},10);
  for(var b=0;b<4;b++){var bn=b*Math.PI/2+.4;p.B('spin2',.5,.06,9,Math.sin(bn)*4.5,.2,Math.cos(bn)*4.5,0x2a2a2a,{ry:bn});}
};
MODELS.recon=function(p,k){
  var B=0xcfd2d6;
  p.C('root',.5,.3,6.4,0,0,0,B,{rx:Math.PI/2},10);p.K('root',.5,1.8,0,0,4.1,0x3a3d40,{rx:Math.PI/2},10);
  p.S('root',.42,0,.35,1.6,C_.glass,{sy:.7,sz:1.5});
  p.B('root',14,.1,1.4,0,.15,-.2,B);p.B('root',3,.1,1.4,0,.15,-.2,k);p.B('root',3.2,.1,.9,0,.1,-3,B);p.B('root',.1,1.3,1,0,.7,-3.1,B);
  p.C('root',.3,.3,1.2,0,.55,-.4,0x3a3d40,{},8);
  p.S('root',.12,-7,.2,-.1,C_.red,{glow:1});p.S('root',.12,7,.2,-.1,0x60ff70,{glow:1});
  p.node('spin',0,0,-3.4);p.B('spin',2.2,.07,.1,0,0,0,C_.dark);p.B('spin',.1,.07,2.2,0,0,0,C_.dark);
};
MODELS.airbase=function(p,k){
  p.B('root',44,.5,36,0,.25,0,C_.conc2);p.hazard('root',40,0,.56,17,0);p.hazard('root',40,0,.56,-17,0);
  p.add('root',new THREE.CylinderGeometry(9,9,18,20,1,false,0,Math.PI),0xb8b4aa,-8,.5,-6,{rz:Math.PI/2,ry:Math.PI/2});
  p.B('root',18.4,.4,18,-8,9.2,-6,k,{sy:.1});
  p.B('root',3.6,5,.3,-8,2.6,3.1,C_.dark);p.B('root',12,.8,6,10,.9,-10,0x6d6f72);p.B('root',12.4,.5,6.4,10,3.2,-10,k);p.B('root',10,2.2,5,10,2,-10,C_.sand);
  p.win('root',1.4,1,6,2.2,-7.4,0);p.win('root',1.4,1,10,2.2,-7.4,0);p.win('root',1.4,1,14,2.2,-7.4,0);
  p.C('root',1.2,1.8,14,14,7.2,6,C_.conc,{},12);p.B('root',4.2,2.4,4.2,14,15.6,6,C_.glass);p.B('root',4.8,.4,4.8,14,17,6,k);
  p.C('root',.06,.06,4,14,19,6,C_.dark,{},4);p.S('root',.2,14,21.2,6,C_.red,{glow:1});
  p.C('root',6,6,.1,-12,.55,10,0x3a3c3e,{},30);p.B('root',.7,.06,5,-13.6,.62,10,C_.white);p.B('root',.7,.06,5,-10.4,.62,10,C_.white);p.B('root',3.2,.06,.7,-12,.62,10,C_.white);
  for(var i=0;i<10;i++)p.S('root',.2,-20+i*4.4,.6,-18,i%2?C_.lamp:0x60ff70,{glow:1});
};
function modelOf(type,t){return buildModel(type,t);}

// ---------- glTF modely jednotek (fáze 3, úkoly 0b a 1) ----------
// Soubory z assets/models se načtou asynchronně po startu (dynamický import GLTFLoaderu, takže jeho chyba hru nerozbije). Model se jednou
// „upeče“ do sloučených indexovaných geometrií (tělo, věž, maják) s barvami ve vrcholech a sdíleným UMAT: stejné světlo i look jako procedurální
// jednotky a 2 draw cally na jednotku, ne 17 (jeden na materiál a mesh). Pásy jsou skinned, ale nehýbou se, proto se vezme jejich klidová póza
// (skeleton.pose) a skelet se zahodí (žádný SkeletonUtils.clone, žádné bone textury, žádný mixer). Věž je Group v pivotu (userData.head).
// Textury (truck: Atlas) se nenačítají přes GLTFLoader (blob: URL by narazily na CSP connect-src): ugFetch z GLB vyřízne obrázky, dekóduje je
// přes createImageBitmap a ugPrep je navzorkuje do barev vrcholů. Doplňky z primitiv (cfg.extra, builder PB v metrech hotového modelu) se
// přidají do téže geometrie: uzel 'head' (a jeho potomci) = věž, 'blink' = maják, vše ostatní tělo; barva k = tým.
// UNITGLB: file, len = délka modelu v metrech (osa z po otočení), rotY = otočení tak, aby předek mířil na +z,
// head = jména uzlů věže v GLB (první určuje pivot), team = jména materiálů, které se přebarví na TC[team], remap = {materiál: hex},
// extra = function(p,k) doplňky z primitiv.
var UGTK=1.35;   // zesílení odstínu týmové plochy (odstín 0,5–1 z COLOR_0 by týmovou barvu ztmavil)
var UGOLV=new THREE.Color(0x4f5a3c),UGHSL={h:0,s:0,l:0};
function ugTeamCol(col,team){   // vojenská týmová barva: sytost × 0,75 a 35 % k tmavé olivě (vozidla i pěchota); tým 0/1/2 zůstanou rozlišitelné odstínem
  col.setHex(TC[team]);col.getHSL(UGHSL);col.setHSL(UGHSL.h,UGHSL.s*.75,UGHSL.l);return col.lerp(UGOLV,.35);
}
var UGTEAM=0xfe01fe;   // zástupná barva týmu v doplňcích (v ugGeo se nahradí TC[team])
function ugTeamBox(p,k){p.B('root',.1,.9,3.8,1.68,2.2,-1.1,k);p.B('root',.1,.9,3.8,-1.68,2.2,-1.1,k);p.B('root',2.6,.08,3.9,0,3.43,-1.2,k);}   // týmové pruhy po bocích a panel na střeše skříňového vozu (shora je vidět, čí je)
var UGPALM=[-.205,.945,.075];   // střed pravé dlaně v pozici Idle_Gun (m, souřadnice hotového modelu)
function ugHold(p,phi,L){   // zbraň v pravé ruce (kost WristR, váha 1): osa hlavně míří dopředu a o phi dolů v Idle_Gun; q = ['B',š,v,délka,a,v,barva] | ['C',r,délka,a,v,barva] | ['K',r,v,a,v,barva] (a = podél hlavně od dlaně, v = nahoru kolmo na hlaveň)
  var s=Math.sin(phi),c=Math.cos(phi);p.node('WristR',0,0,0);
  L.forEach(function(q){var a=q[q[0]==='B'?4:(q[0]==='C'?3:3)],v=q[q[0]==='B'?5:4],col=q[q[0]==='B'?6:5],x=UGPALM[0],y=UGPALM[1]-s*a+c*v,z=UGPALM[2]+c*a+s*v;
    if(q[0]==='B')p.B('WristR',q[1],q[2],q[3],x,y,z,col,{rx:phi});
    else if(q[0]==='C')p.C('WristR',q[1],q[1],q[2],x,y,z,col,{rx:Math.PI/2+phi},8);
    else p.K('WristR',q[1],q[2],x,y,z,col,{rx:Math.PI/2+phi},8);});
}
var UNITGLB={
  tank:{file:'tank.glb',len:10,rotY:Math.PI/2,head:['Tank_Turret','Tank_Gun'],team:['Main']},   // procedurální tank má i s hlavní 10,4 m; glTF je v ose x, proto rotY
  htank:{file:'htank.glb',len:10,rotY:Math.PI/2,head:['Tank_Turret','Tank_Gun'],team:['Main']},   // spawn ho dál zvětšuje ×1,22 jako procedurální
  scout:{file:'scout.glb',len:4.2,rotY:0,head:[],team:['White'],extra:function(p,k){   // SUV + kulomet na střeše (head)
    p.node('head',0,1.5,-.35);
    p.C('head',.1,.12,.26,0,.13,0,C_.dark,{},8);p.B('head',.14,.16,.9,0,.34,.3,C_.dark);p.C('head',.03,.03,.7,0,.34,.95,C_.dark,{rx:Math.PI/2},6);
    p.B('head',.7,.42,.04,0,.5,.62,k);p.B('head',.16,.14,.24,.14,.2,.08,C_.olive);
    p.C('root',.015,.015,2.2,.85,1.9,-1.75,C_.dark,{},4);
  }},
  raider:{file:'scout.glb',len:4.6,rotY:0,head:[],team:['White'],remap:{Grey:0x8a7448,Black:0x2f2a22},extra:function(p,k){   // stejný vůz, ale pískový, s mříží, rezervou a raketnicí na střeše
    p.B('root',2.0,.08,.1,0,.62,2.4,C_.steel);for(var i=0;i<5;i++)p.B('root',.08,.5,.08,-.8+i*.4,.88,2.4,C_.steel);
    p.B('root',2.0,.08,.1,0,1.12,2.4,C_.steel);
    p.C('root',.5,.5,.2,0,1.0,-2.4,C_.rub,{rx:Math.PI/2},10);p.C('root',.26,.26,.22,0,1.0,-2.4,C_.steel,{rx:Math.PI/2},8);
    p.B('root',.1,.5,.1,-1.0,1.78,.9,C_.dark);p.B('root',.1,.5,.1,1.0,1.78,.9,C_.dark);p.B('root',2.1,.08,.1,0,2.06,.9,C_.dark);
    p.node('head',0,1.72,-.2);
    p.C('head',.28,.34,.2,0,.1,0,C_.dark,{},8);
    [-1,1].forEach(function(s){p.B('head',.5,.5,1.5,s*.5,.55,.2,0x6a6a48);p.B('head',.52,.1,1.52,s*.5,.84,.2,k);for(var t=0;t<2;t++)p.C('head',.1,.1,.06,s*.5+(t?.14:-.14),.55,.97,C_.dark,{rx:Math.PI/2},6);});
  }},
  harv:{file:'truck.glb',len:6.6,rotY:0,head:[],team:[],extra:function(p,k){   // skříňový nákladní vůz + násypka na střeše, tým = pruhy po bocích a panel na střeše
    ugTeamBox(p,k);
    p.C('root',1.5,.9,1.0,0,3.9,-1.4,0xd8c070,{},10);p.C('root',1.55,1.55,.16,0,4.4,-1.4,k,{},10);p.C('root',1.1,1.1,.1,0,4.5,-1.4,C_.dark,{},10);p.C('root',.28,.28,1.3,.95,3.9,-2.9,C_.steel,{rx:.9},6);
    p.node('blink',0,3.0,2.25);p.C('blink',.13,.13,.18,0,0,0,C_.ora,{glow:1},8);
  }},
  arty:{file:'truck.glb',len:6.6,rotY:0,head:[],team:[],extra:function(p,k){   // raketnice na otočném věnci na střeše skříně
    ugTeamBox(p,k);
    p.node('head',0,3.45,-1.3);
    p.C('head',1.0,1.1,.3,0,.15,0,C_.dark,{},10);p.B('head',.7,.7,.5,0,.65,.2,C_.olv2);
    p.node('rack',0,.9,.1,'head',[-.45,0,0]);
    p.B('rack',2.0,1.0,3.4,0,.5,-.1,0x5d6646);p.B('rack',2.02,.1,3.42,0,.56,-.1,k);
    for(var i=0;i<12;i++)p.C('rack',.15,.15,.06,-.8+(i%6)*.32,(i<6?.72:.28),1.62,C_.dark,{rx:Math.PI/2},6);
  }},
  heli:{file:'heli.glb',len:12,rotY:0,head:[],team:['Material.003'],drop:['Material.002'],remap:{'Material.001':0x4f5a3c,'Material.004':0x2e4654},extra:function(p,k,T){   // rotor z glb se zahodí a nahradí vlastním (spin, spin2)
    var h=T(0,1.4,-.495),t=T(0,.95,-3.0);
    p.node('spin',h[0],h[1],h[2]);p.C('spin',.4,.4,.5,0,0,0,C_.dark,{},10);
    for(var a=0;a<4;a++){var an=a*Math.PI/2;p.B('spin',.45,.06,4.6,Math.sin(an)*2.3,.2,Math.cos(an)*2.3,0x2a2a2a,{ry:an});p.B('spin',.5,.075,1.1,Math.sin(an)*4.05,.2,Math.cos(an)*4.05,k,{ry:an});}   // konce listů v barvě týmu: točící se rotor z výšky dá barevný kruh
    p.node('spin2',t[0]+.3,t[1],t[2]);p.B('spin2',.05,2.0,.26,0,0,0,C_.dark);p.B('spin2',.05,.26,2.0,0,0,0,C_.dark);
  }},
  drone:{file:'drone.glb',len:7,rotY:0,head:[],team:[],spinNodes:['Rotor_FL','Rotor_BR','Rotor_FR','Rotor_BL'],extra:function(p,k,T){   // tým = pásek na hřbetě a kotouče pod rotory (shora i z dálky je vidět barva)
    var c=T(0,.052,-.13);p.B('root',1.0,.12,3.6,c[0],c[1]+.02,c[2],k);
    [[.25,.126],[-.25,.126],[.25,-.395],[-.25,-.395]].forEach(function(q){var r=T(q[0],.0,q[1]);p.C('root',.8,.8,.07,r[0],r[1],r[2],k,{},12);});
  }},   // 4 rotory = skupiny spin + spinM1…3 (točí je update), paleta ColourPalette se vypeče do barev vrcholů
  aav:{file:'truck.glb',len:6.6,rotY:0,head:[],team:[],extra:function(p,k){   // PVO věž se dvěma raketami a radarem
    ugTeamBox(p,k);
    p.node('head',0,3.45,-1.3);
    p.C('head',.95,1.05,.3,0,.15,0,C_.dark,{},10);p.B('head',1.4,.9,1.0,0,.65,-.3,0x5d6646);
    p.C('head',.05,.05,1.0,0,1.5,-.6,C_.dark,{},4);p.C('head',.9,.1,.12,0,2.05,-.6,0x8a8c8d,{rx:-1.1},10);
    p.node('rack',0,.95,.3,'head',[-.55,0,0]);
    [-1,1].forEach(function(s){p.B('rack',.55,.55,2.2,s*.9,0,0,k);p.C('rack',.15,.15,.06,s*.9,0,1.13,C_.dark,{rx:Math.PI/2},6);p.K('rack',.13,.3,s*.9,0,1.3,C_.white,{rx:Math.PI/2},6);});
  }},
  // pěchota: skinned (skeletální animace), jeden soubor soldier.glb. skinned=true: ugPrepSkin/ugSkinModel, h = výška v metrech, rotY = otočení tak, aby předek mířil na +z,
  // team = materiály, které se přebarví na TC[team], uni = barvy uniformy (Swat, Swat_Black) podle varianty (frakce velitele), extra(p,k,varianta) = doplňky z primitiv
  // v metrech hotového modelu a v pozici Idle_Gun; uzel 'root' = kost rootBone, ostatní uzly se jmenují podle kosti ('Head', 'Hips'…) a drží se jí pevně.
  soldier:{file:'soldier.glb',skinned:true,h:1.78,rotY:0,rootBone:'Chest',team:['Swat'],extra:function(p){ugHold(p,.7,[['B',.05,.09,.62,.12,.03,0x44484e],['B',.045,.1,.2,-.28,.0,0x4a3a28],['B',.04,.16,.06,.1,-.1,0x44484e],['B',.03,.05,.14,.1,.09,0x44484e],['C',.016,.3,.56,.03,0x44484e]]);}},   // puška v pravé ruce (kost WristR, v Idle_Gun míří šikmo dolů, při střelbě šikmo nahoru)
  rocket:{file:'soldier.glb',skinned:true,h:1.78,rotY:0,rootBone:'Chest',team:['Swat'],extra:function(p){ugHold(p,.5,[['C',.065,1.0,.1,.07,0x55603e],['K',.1,.3,.72,.07,0x3c4430],['C',.07,.12,-.42,.07,C_.dark],['B',.04,.14,.05,.0,-.03,C_.dark],['B',.08,.06,.1,.12,.16,C_.dark]]);p.B('root',.3,.4,.18,0,1.32,-.24,0x5a4a36);}},   // raketomet v pravé ruce + batoh na zádech
  // fáze 10, role pro úkol 3 (jednotky zatím nejsou ve hře, jen se upečou a čekají na DEF): sniper (dlouhá puška s optikou a maskovací pláštěnka), engi (přilba, brašna s nářadím, klíč v ruce),
  // medic (bílá brašna a přilba s červeným křížem, pistole). Doplňky jsou v téže skinned geometrii (váha 1 na kost), takže bez dalších draw callů.
  sniper:{file:'soldier.glb',skinned:true,h:1.78,rotY:0,rootBone:'Chest',team:['Swat'],extra:function(p,k){ugHold(p,.55,[['B',.05,.1,.5,.06,.03,0x3a3e34],['B',.04,.07,.5,-.3,.0,0x3a3e34],['C',.013,.95,.85,.04,0x2a2c2a],['C',.03,.24,.28,.1,0x1e1e20],['B',.02,.03,.1,.34,-.08,0x2a2c2a]]);
    p.node('Head',0,0,0);p.B('root',.5,.55,.05,0,1.2,-.26,0x4a5636);p.B('root',.18,.04,.3,0,1.58,-.2,0x4a5636);p.S('Head',.17,0,1.79,-.02,0x4a5636,{sy:.45});p.B('root',.12,.04,.03,.12,1.4,.15,k);}},   // pláštěnka, kapuce, týmový pásek na rameni
  engi:{file:'soldier.glb',skinned:true,h:1.78,rotY:0,rootBone:'Chest',team:['Swat'],extra:function(p,k){ugHold(p,.4,[['B',.035,.05,.55,.06,0,0x8a8c8d],['B',.13,.06,.07,.38,0,0x8a8c8d],['B',.05,.06,.1,.5,0,0x6a6c6d]]);
    p.node('Head',0,0,0);p.S('Head',.19,0,1.8,-.01,0xe0b020,{sy:.6});p.B('Head',.2,.03,.2,0,1.78,.1,0xe0b020);   // žlutá ochranná přilba s kšiltem
    p.B('root',.4,.34,.2,0,1.2,-.25,0xb06a1c);p.B('root',.44,.06,.24,0,1.38,-.25,k);p.C('root',.02,.02,.5,.2,1.12,-.3,0x8a8c8d,{rz:.2},4);}},   // brašna s nářadím (víko v týmové barvě)
  medic:{file:'soldier.glb',skinned:true,h:1.78,rotY:0,rootBone:'Chest',team:['Swat'],extra:function(p,k){ugHold(p,.7,[['B',.04,.1,.2,.06,0,0x44484e],['B',.035,.06,.1,.08,.06,0x44484e]]);
    p.node('Head',0,0,0);p.S('Head',.19,0,1.8,-.01,0xe6e6e6,{sy:.6});p.B('Head',.07,.03,.015,0,1.88,.185,0xc0201c);p.B('Head',.025,.07,.015,0,1.88,.186,0xc0201c);   // bílá přilba s červeným křížem
    p.B('root',.42,.46,.2,0,1.26,-.25,0xe6e6e6);p.B('root',.26,.07,.02,0,1.3,-.36,0xc0201c);p.B('root',.07,.26,.02,0,1.3,-.361,0xc0201c);p.B('root',.44,.05,.22,0,1.5,-.25,k);}},   // bílá brašna s křížem (víko v týmové barvě)
  hero:{file:'soldier.glb',skinned:true,h:1.86,rotY:0,rootBone:'Chest',team:[],variants:['pra','poust','syn'],uni:{pra:[0x5a6244,0x2a2116],poust:[0xb08a52,0x6b5a40],syn:[0x23232a,0x111114]},extra:function(p,k,vr){
    p.node('Head',0,0,0);p.node('Hips',0,0,0);
    p.B('root',.2,.3,.1,.08,1.3,-.2,0x2a2f26);p.C('root',.012,.012,1.1,.14,1.75,-.22,C_.dark,{},4);p.B('root',.22,.14,.02,.25,2.05,-.22,k);   // vysílačka na zádech s anténou a týmovým praporkem (všechny frakce)
    if(vr==='pra'){p.B('root',.14,.05,.16,-.19,1.42,.08,0xd9b44a,{rz:-.3});p.B('root',.14,.05,.16,.19,1.42,.08,0xd9b44a,{rz:.3});p.B('Hips',.46,.07,.3,0,1.0,0,0x2a2116);p.B('Hips',.1,.07,.04,0,1.0,.17,0xd9b44a);p.S('Head',.17,0,1.79,-.02,0x7a1d1d,{sy:.35});}   // poručík: zlaté nárameníky, opasek, rudý baret
    else if(vr==='poust'){p.B('root',.34,.78,.03,0,1.12,-.24,0xc9a46a);p.B('root',.4,.08,.26,0,1.5,0,k);p.S('Head',.17,0,1.76,-.07,0xc9a46a,{sy:1,sz:1.1});p.B('Head',.2,.05,.03,0,1.72,.12,0x2a2a2a);p.B('Head',.05,.04,.03,-.045,1.72,.13,0x3de6d3,{glow:1});p.B('Head',.05,.04,.03,.045,1.72,.13,0x3de6d3,{glow:1});}   // vůdkyně klanu: plášť, šátek v barvě týmu, kapuce, brýle
    else{p.B('root',.05,.34,.02,0,1.3,.15,k);p.B('Head',.2,.05,.03,0,1.72,.12,0x050505);p.B('Hips',.46,.07,.3,0,1.0,0,0x050505);}   // šéf syndikátu: kravata v barvě týmu, tmavé brýle
  }}
};
// fáze 10: detailnější vozidla (assets/models/units2, COLOR_0 sRGB, materiály team/vc, uzly head/spin*, +z vpředu, metry). Každá nová konfigurace má fb = dnešní model
// (assets/models/*.glb), ten se zkusí, když units2 selže; když selže i on, zůstává procedurální MODELS. mech a apc jsou připravené pro úkol 3 (jednotky zatím nejsou).
(function(){
  var o=UNITGLB,U2='units2/',base={rotY:0,team:['team'],nodePiv:true,vcol:true};
  function mk(t,f,len,x){var c={file:U2+f+'.glb',len:len,head:[],fb:o[t]};for(var k in base)c[k]=base[k];for(k in x)c[k]=x[k];return c;}
  var HD=['head'];
  UNITGLB={
    tank:mk('tank','tank',10,{head:HD}),
    // těžký tank: vlastní model autora (assets/models/tank_v2, 11,43 m s hlavní, uzly body/head, pivot věže = uzel head) → fb řetěz: units2/htank.glb → starý htank.glb → procedurální. Délka ve hře dál 12,2 m (spawn ho navíc zvětšuje ×1,22), ústí hlavně je pak 7,4 m od středu a 4,0 m nad zemí (flash v 10-render)
    htank:mk('htank','htank',12.2,{head:HD,file:'tank_v2/tank_v2.glb',vcK:.6,vcTeam:.5,fb:mk('htank','htank',12.2,{head:HD})}),   // vcK: barvy vrcholů ×0,6 (písková v Blenderu, ve hře by přepálila), vcTeam: z poloviny přimíchaná týmová barva (poznat tým z RTS kamery)
    harv:mk('harv','harv',6.6,{}),
    scout:mk('scout','scout',4.2,{extra:o.scout.extra}),   // kruhový držák kulometu zůstává z primitiv (scout.glb nemá head)
    raider:mk('raider','raider',4.6,{head:HD}),
    arty:mk('arty','arty',6.6,{head:HD}),aav:mk('aav','aav',6.6,{head:HD}),
    heli:mk('heli','heli',12,{spinNodes:['spin','spin2'],spinDirect:true}),
    drone:mk('drone','drone',7,{spinNodes:['spin','spinM1','spinM2','spinM3'],spinDirect:true}),
    soldier:o.soldier,rocket:o.rocket,sniper:o.sniper,engi:o.engi,medic:o.medic,hero:o.hero,
    mech:mk(null,'mech',6.6,{fb:null}),apc:mk(null,'apc',7,{head:HD,fb:null}),   // úkol 3: nové jednotky mech (odtahovka) a apc (pásový transportér)
    // budova Velitelství (vlastní model autora, Blender): bez COLOR_0 a textur, jen baseColorFactor materiálů v_2*, které se slijí do barev vrcholů; materiál 'team' = barva týmu,
    // průzory a červená světla (emisivní materiály, glow) jdou do skupiny 'g' s GMAT (svítí i v noci). 16,2 × 11,8 × 7,2 m, pivot u paty, předek na +z (jako procedurální hq0),
    // budova se při spawnu otáčí podle týmu (rotation.y = tým ? π : 0) jako dřív. Bez fb: když se soubor nenačte, zůstává procedurální MODELS.hq0/hq1.
    hq:{file:'hq/velitelstvi.glb',len:11.8,rotY:0,head:[],team:['team'],glow:['v2_pruzor','v2_cervena']}
  };
})();
// Armáda v3 (assets/models/armada, vlastní modely autora z Blenderu, export tools/blender/armada/export_glb.py): vozidla, letectvo a budovy. Formát jako tank_v2: uzly body/head/spin*/usti*
// na kořeni s translation = pivot, materiály team (COLOR_0 = šedý odstín × barva týmu), vc (skutečné barvy) a glow (světla a optika, COLOR_0 = barva světla, kreslí GMAT). Barvy jako u htank (vcK, vcTeam).
// Řetěz fb: armada → units2 → starý GLB → procedurální (budovy: dnešní hq GLB / procedurální). len = délka modelu v ose z; vozidla drží dnešní herní délky, budovy len = vlastní délka (měřítko 1:
// půdorysy jsou do 1,6 × DEF.r, kolize a rozestupy staveb se nemění). muzNodes = uzly ústí (záblesk, muzzleOf), spinDef = {uzel: [osa, rad/s]} (točí spinFrame v 85, jen vizuál).
(function(){
  var o=UNITGLB,AR='armada/',HD=['head'],SN=['spin','spin2','spinM1','spinM2','spinM3'];
  function ar(t,len,x){var c={file:AR+t+'.glb',len:len,head:[],team:['team'],rotY:0,nodePiv:true,vcol:true,vcK:.6,vcTeam:.5,glow:['glow'],muzNodes:['usti','usti2'],spinNodes:SN,spinDirect:true,fb:o[t]};for(var k in x)c[k]=x[k];return c;}
  var Y=function(a,b){return [a,b];};
  var V={tank:10,apc:7,arty:6.6,aav:6.6,scout:4.2,raider:4.6,mech:6.6,harv:6.6,heli:12,drone:7,hcarrier:22,strike:12,recon:10.5};   // len vozidel a letectva (hcarrier, strike, recon: rozměr dnešního procedurálního modelu bez rotorů/křídel navíc)
  var HV=['tank','apc','arty','aav','scout','raider','mech'];
  for(var t in V)o[t]=ar(t,V[t],HV.indexOf(t)>=0||t==='heli'||t==='aa'?{head:HD}:{});
  o.heli.spinDef={spin:Y('y',28),spin2:Y('y',-28)};
  o.hcarrier.spinDef={spin:Y('y',28),spin2:Y('y',-28),spinM1:Y('y',28),spinM2:Y('y',-28)};
  o.strike.spinDef={spin:Y('y',40),spin2:Y('y',-40)};   // dmychadla pod křídly
  o.drone.spinDef={spin:Y('y',28),spinM1:Y('y',-28),spinM2:Y('y',28),spinM3:Y('y',-28)};
  o.recon.spinDef={spin:Y('z',60)};   // tlačná vrtule vzadu, osa ve směru letu
  var B={hq:19.98,barracks:18.98,refinery:21.98,factory:24.15,radar:11,repair:16,mg:6.42,rturret:6.4,aa:6.4,heliport:22,airbase:27.35,power:17.98,dorm:13.98,pump:13.13,depot:15.98,silo:25};
  for(t in B)o[t]=ar(t,B[t],t==='mg'||t==='rturret'||t==='aa'||t==='silo'?{head:HD}:{});
  o.hq.spinDef={spin:Y('y',1.2)};o.radar.spinDef={spin:Y('y',1.2)};o.power.spinDef={spin:Y('y',2.4)};
})();
// Armáda v3, pěchota (assets/models/armada/inf_<typ>.glb, export tools/blender/armada/export_inf.py): kostra, klipy a rootBone jako soldier.glb, zbraň, výstroj, vysílačka a vlajka jsou v modelu.
// COLOR_0 (sRGB): materiál team = šedý odstín × barva týmu, vc = skutečná barva, glow = barva světla, hero navíc uni1/uni2 = odstín × uni[varianta][0/1] (ugPrepSkin, ugSkinGeo). h = výška ve hře (manifest game_h_m),
// mz = ústí zbraně v Idle_Gun (m, manifest muzzle_idle_gun_m; záblesk a čára výstřelu přes muzzleOf). Řetěz fb: armada → dnešní soldier.glb s doplňky z primitiv → procedurální. Hero: extra jen prvky varianty velitele (nárameníky,
// plášť, kravata…), souřadnice odvozené z dnešních (model je ~1,1× vyšší).
(function(){
  var o=UNITGLB,HT={soldier:1.84,rocket:1.84,medic:1.84,engi:1.825,sniper:1.849,hero:2.061};
  var MZ={soldier:[-.199,.804,.909],rocket:[-.199,.849,.744],medic:[-.199,.904,.313],engi:[-.199,.825,.523],sniper:[-.199,.756,1.329],hero:[-.216,.856,1.155]};
  for(var t in HT){
    var c={file:'armada/inf_'+t+'.glb',skinned:true,h:HT[t],rotY:0,rootBone:'Chest',team:['team'],vcol:true,mz:MZ[t],fb:o[t]};
    if(t==='hero'){c.variants=o.hero.variants;c.uni=o.hero.uni;c.extra=function(p,k,vr){
      p.node('Head',0,0,0);p.node('Hips',0,0,0);
      if(vr==='pra'){p.B('root',.15,.055,.17,-.21,1.56,.09,0xd9b44a,{rz:-.3});p.B('root',.15,.055,.17,.21,1.56,.09,0xd9b44a,{rz:.3});p.B('Hips',.5,.075,.33,0,1.1,0,0x2a2116);p.B('Hips',.11,.075,.045,0,1.1,.19,0xd9b44a);p.S('Head',.18,0,1.97,-.02,0x7a1d1d,{sy:.35});}   // poručík: zlaté nárameníky, opasek, rudý baret
      else if(vr==='poust'){p.B('root',.37,.86,.03,0,1.24,-.27,0xc9a46a);p.B('root',.44,.09,.28,0,1.65,0,k);p.S('Head',.18,0,1.94,-.07,0xc9a46a,{sy:1,sz:1.1});p.B('Head',.22,.055,.03,0,1.9,.13,0x2a2a2a);p.B('Head',.055,.045,.03,-.05,1.9,.14,0x3de6d3,{glow:1});p.B('Head',.055,.045,.03,.05,1.9,.14,0x3de6d3,{glow:1});}   // vůdkyně klanu: plášť, šátek v barvě týmu, kapuce, brýle
      else{p.B('root',.055,.37,.02,0,1.43,.17,k);p.B('Head',.22,.055,.03,0,1.9,.13,0x050505);p.B('Hips',.5,.075,.33,0,1.1,0,0x050505);}   // šéf syndikátu: kravata v barvě týmu, tmavé brýle
    };}
    o[t]=c;
  }
})();
// Pěchota v4 (assets/models/inf2/inf_<typ>.glb, tools/blender/inf2/export_inf2.py): lidští vojáci. Tělo Quaternius UBC v uniformě, kostra a 6 klipů soldier.glb přecílené tak,
// že puška drží v obou rukou; výstroj a zbraň jsou v modelu (COLOR_0, materiály team/vc/glow, žádné extra). Velitel: tři sítě inf_hero@pra/@poust/@syn se společnou kostrou
// (vmesh: ugPrepSkin bere jen síť varianty frakce), o 8 % větší kvůli čitelnosti. h = manifest game_h_m, mz = ústí v Idle_Gun_Shoot (muzzle_shoot_m). Řetěz fb: inf2 → Armáda v3 → soldier.glb → procedurální.
(function(){
  var o=UNITGLB,HT={soldier:1.836,rocket:1.833,medic:1.833,engi:1.833,sniper:1.848,hero:1.848};
  var MZ={soldier:[-.109,1.462,.876],rocket:[-.184,1.536,.985],medic:[-.109,1.459,.876],engi:[-.109,1.462,.795],sniper:[-.109,1.486,1.18],hero:[-.109,1.459,.876]};
  for(var t in HT){
    var c={file:'inf2/inf_'+t+'.glb',skinned:true,h:HT[t]*(t==='hero'?1.08:1),rotY:0,rootBone:'Chest',team:['team'],vcol:true,mz:MZ[t],fb:o[t]};
    if(t==='hero'){c.variants=['pra','poust','syn'];c.vmesh=true;}
    o[t]=c;
  }
})();
var UGT={},UGC={},UGF={},UGSU=null,CORPSES=[],UGSEQ=7;   // UGSU = SkeletonUtils (dynamický import), CORPSES = padlí vojáci, kteří dohrávají Death
window.__unitGlbSrc={};window.__unitGlb={};for(var _ut in UNITGLB)window.__unitGlb[_ut]='loading';   // všechny typy hned na „loading“: smoke čeká, až žádný nezbude
// TESTOVACÍ HÁČKY (jen pro tests/units_shots.py a snímky, hra je nepoužívá): __THREE a __ugModel
window.__THREE=THREE;window.__ugModel=function(t,team){return UGT[t]?ugModel(t,team,true):null;};
window.__ugInfo=function(t){var T=UGT[t];if(!T)return null;if(T.skin)return {dims:T.dims,piv:[0,0,0],scale:T.s,parts:1,tris:T.tris};var tr=0;T.parts.forEach(function(q){tr+=(q.idx?q.idx.length:q.n)/3;});return {dims:T.dims,piv:T.piv,scale:T.scale,parts:T.parts.length,tris:Math.round(tr)};};   // ladění/testy
// GLB -> {buf: GLB bez textur, tex: {jméno materiálu: {w,h,d}}}; textury dekóduje sám (createImageBitmap), aby GLTFLoader nesahal na blob: URL
async function ugFetch(url){
  await ppGate();var res=await fetch(url);if(!res.ok)throw new Error('HTTP '+res.status);
  var buf=await res.arrayBuffer(),dv=new DataView(buf);
  if(dv.getUint32(0,true)!==0x46546C67)throw new Error('není GLB');
  var jl=dv.getUint32(12,true),js=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,20,jl)));
  if(!js.images||!js.images.length)return {buf:buf,tex:{}};
  var bo=20+jl,bl=dv.getUint32(bo,true),bin=new Uint8Array(buf,bo+8,bl),tex={},imgs=[];
  for(var i=0;i<js.images.length;i++){
    var im=js.images[i],bv=js.bufferViews[im.bufferView],b0=bv.byteOffset||0;
    var bm=await createImageBitmap(new Blob([bin.subarray(b0,b0+bv.byteLength)],{type:im.mimeType||'image/png'}),{colorSpaceConversion:'none',premultiplyAlpha:'none'});
    var cv=document.createElement('canvas');cv.width=bm.width;cv.height=bm.height;var cx=cv.getContext('2d',{willReadFrequently:true});cx.drawImage(bm,0,0);
    imgs[i]={w:bm.width,h:bm.height,d:cx.getImageData(0,0,bm.width,bm.height).data};if(bm.close)bm.close();
  }
  (js.materials||[]).forEach(function(m){
    var bt=m.pbrMetallicRoughness&&m.pbrMetallicRoughness.baseColorTexture;
    if(bt&&js.textures&&js.textures[bt.index]&&imgs[js.textures[bt.index].source])tex[m.name]=imgs[js.textures[bt.index].source];
    if(m.pbrMetallicRoughness){delete m.pbrMetallicRoughness.baseColorTexture;delete m.pbrMetallicRoughness.metallicRoughnessTexture;}
    delete m.normalTexture;delete m.occlusionTexture;delete m.emissiveTexture;
  });
  delete js.textures;delete js.images;delete js.samplers;
  var jb=new TextEncoder().encode(JSON.stringify(js)),jp=(jb.length+3)&~3,out=new Uint8Array(28+jp+bl),dv2=new DataView(out.buffer);
  out.fill(32,20,20+jp);out.set(jb,20);dv2.setUint32(0,0x46546C67,true);dv2.setUint32(4,2,true);dv2.setUint32(8,out.length,true);dv2.setUint32(12,jp,true);dv2.setUint32(16,0x4E4F534A,true);
  dv2.setUint32(20+jp,bl,true);dv2.setUint32(24+jp,0x004E4942,true);out.set(bin,28+jp);
  return {buf:out.buffer,tex:tex};
}
function ugPrep(type,cfg,gltf,tex){
  var root=gltf.scene,parts=[],v=new THREE.Vector3(),nm3=new THREE.Matrix3(),sk=[],tc=new THREE.Color();
  root.traverse(function(o){if(o.isSkinnedMesh&&o.skeleton){o.skeleton.pose();sk.push(o);}});   // klidová póza podle bind matic
  root.updateMatrixWorld(true);
  root.traverse(function(o){
    if(!o.isMesh||!o.geometry.attributes.position)return;
    var path='',a=o;while(a){path+=a.name+'|';a=a.parent;}
    var m0=Array.isArray(o.material)?o.material[0]:o.material;
    if(cfg.drop&&cfg.drop.indexOf(m0.name)>=0)return;   // část modelu, kterou nahrazují doplňky z primitiv (např. rotor vrtulníku)
    var pos=o.geometry.attributes.position,nor=o.geometry.attributes.normal,uv=o.geometry.attributes.uv,n=pos.count,P=new Float32Array(n*3),N=new Float32Array(n*3);
    nm3.getNormalMatrix(o.matrixWorld);
    for(var i=0;i<n;i++){
      if(o.isSkinnedMesh)o.getVertexPosition(i,v);else v.fromBufferAttribute(pos,i);
      v.applyMatrix4(o.matrixWorld);P[i*3]=v.x;P[i*3+1]=v.y;P[i*3+2]=v.z;
      if(nor){v.fromBufferAttribute(nor,i).applyMatrix3(nm3).normalize();N[i*3]=v.x;N[i*3+1]=v.y;N[i*3+2]=v.z;}
    }
    var idx=o.geometry.index?Array.from(o.geometry.index.array):null;
    var mats=Array.isArray(o.material)?o.material[0]:o.material,col=mats.color?mats.color.clone():new THREE.Color(0x888888),vc=null,tx=tex&&tex[mats.name];
    if(cfg.remap&&cfg.remap[mats.name]!==undefined)col.setHex(cfg.remap[mats.name]);
    if(tx&&uv){   // textura -> barva vrcholu (nejbližší texel, barva materiálu se násobí)
      vc=new Float32Array(n*3);
      for(i=0;i<n;i++){
        var u=uv.getX(i),w=uv.getY(i);u-=Math.floor(u);w-=Math.floor(w);
        var tx0=Math.min(tx.w-1,Math.floor(u*tx.w)),ty0=Math.min(tx.h-1,Math.floor(w*tx.h)),q=(ty0*tx.w+tx0)*4;
        tc.setRGB(tx.d[q]/255,tx.d[q+1]/255,tx.d[q+2]/255,THREE.SRGBColorSpace);vc[i*3]=tc.r*col.r;vc[i*3+1]=tc.g*col.g;vc[i*3+2]=tc.b*col.b;
      }
    }
    var ca=o.geometry.attributes.color;
    if(cfg.vcol&&ca&&!vc){   // units2: COLOR_0 je v sRGB (uint8 normalized), do vrcholů jde lineárně; u materiálu 'team' je to šedý odstín, který ugGeo vynásobí barvou týmu
      vc=new Float32Array(n*3);
      for(i=0;i<n;i++){tc.setRGB(ca.getX(i),ca.getY(i),ca.getZ(i),THREE.SRGBColorSpace);vc[i*3]=tc.r;vc[i*3+1]=tc.g;vc[i*3+2]=tc.b;}
    }
    var hd=cfg.head.some(function(h){return path.indexOf(h)>=0;}),si=-1,gl=!!cfg.glow&&cfg.glow.indexOf(mats.name)>=0;
    var glv=gl&&cfg.vcol&&!!vc;   // armada: světla mají barvu v COLOR_0 (materiál glow)
    if(gl&&!glv&&mats.emissive){col=mats.emissive.clone().multiplyScalar(Math.min(1.25,mats.emissiveIntensity||1));vc=null;}   // emisivní materiál: barva světla místo difuzní (GMAT je nasvícený sám)
    if(cfg.spinNodes)for(var sj=0;sj<cfg.spinNodes.length;sj++)if(path.indexOf(cfg.spinNodes[sj]+'|')>=0)si=sj;   // samostatné rotory: skupina 'spin' (první) a 'spinM1…' (ostatní), každá s vlastním pivotem
    var bs=si>=0?(cfg.spinDirect?cfg.spinNodes[si]:(si?'spinM'+si:'spin')):(hd?'h':'b');   // skupina uzlu (tělo b, věž h, rotor spin…)
    parts.push({P:P,N:N,idx:idx,n:n,col:col,vc:vc,team:cfg.team.indexOf(mats.name)>=0,tk:!!cfg.vcol,vk:glv?1:(cfg.vcK||1),vt:glv?0:(cfg.vcTeam||0),grp:glv&&bs!=='b'?bs+'~g':(gl?'g':bs),piv:cfg.head.length>0&&path.indexOf(cfg.head[0])>=0});   // glow ve věži/rotoru = skupina 'h~g'/'spin~g' (GMAT, ale točí se s uzlem)
  });
  if(!parts.length)throw new Error('model bez geometrie');
  var cr=Math.cos(cfg.rotY),sr=Math.sin(cfg.rotY),mn=[1e9,1e9,1e9],mx=[-1e9,-1e9,-1e9],pv=[1e9,1e9,1e9,-1e9,-1e9,-1e9];
  function rot(p,i,r){var x=p[i*3],z=p[i*3+2];r[0]=cr*x+sr*z;r[1]=p[i*3+1];r[2]=-sr*x+cr*z;}   // otočení kolem y (stejně jako Object3D.rotation.y)
  var r=[0,0,0];
  parts.forEach(function(pt){for(var i=0;i<pt.n;i++){rot(pt.P,i,r);for(var k=0;k<3;k++){if(r[k]<mn[k])mn[k]=r[k];if(r[k]>mx[k])mx[k]=r[k];if(pt.piv){if(r[k]<pv[k])pv[k]=r[k];if(r[k]>pv[k+3])pv[k+3]=r[k];}}}});
  var s=cfg.len/(mx[2]-mn[2]),cx=(mn[0]+mx[0])/2,cz=(mn[2]+mx[2])/2;
  parts.forEach(function(pt){for(var i=0;i<pt.n;i++){rot(pt.P,i,r);pt.P[i*3]=(r[0]-cx)*s;pt.P[i*3+1]=(r[1]-mn[1])*s;pt.P[i*3+2]=(r[2]-cz)*s;rot(pt.N,i,r);pt.N[i*3]=r[0];pt.N[i*3+1]=r[1];pt.N[i*3+2]=r[2];}});
  var hasPiv=pv[0]<1e8,pivs={h:hasPiv?[((pv[0]+pv[3])/2-cx)*s,((pv[1]+pv[4])/2-mn[1])*s,((pv[2]+pv[5])/2-cz)*s]:[0,0,0],k:[0,0,0]};
  function nodePiv(nm){var nd=null;root.traverse(function(o){if(!nd&&o.name===nm)nd=o;});if(!nd)return null;nd.getWorldPosition(v);rot([v.x,v.y,v.z],0,r);return [(r[0]-cx)*s,(r[1]-mn[1])*s,(r[2]-cz)*s];}   // pivot = poloha uzlu (units2: translation uzlu je osa věže/rotoru, obalový kvádr by u věže s hlavní seděl vedle)
  if(cfg.nodePiv&&cfg.head.length){var hp=nodePiv(cfg.head[0]);if(hp)pivs.h=hp;}
  var dims=[(mx[0]-mn[0])*s,(mx[1]-mn[1])*s,(mx[2]-mn[2])*s];
  parts.forEach(function(pt){   // pivot rotoru = střed jeho obalového kvádru
    if(pt.grp.indexOf('spin')!==0)return;
    var gn=pt.grp.replace('~g','');if(gn!==pt.grp&&pivs[gn])return;   // glow část rotoru: pivot už určila tělesná část
    if(cfg.nodePiv){var np=nodePiv(gn);if(np){pivs[gn]=np;return;}}
    var b=[1e9,1e9,1e9,-1e9,-1e9,-1e9];
    for(var i=0;i<pt.n;i++)for(var k=0;k<3;k++){var q=pt.P[i*3+k];if(q<b[k])b[k]=q;if(q>b[k+3])b[k+3]=q;}
    pivs[gn]=[(b[0]+b[3])/2,(b[1]+b[4])/2,(b[2]+b[5])/2];
  });
  var muzs=[];if(cfg.muzNodes)cfg.muzNodes.forEach(function(nm){var q=nodePiv(nm);if(q)muzs.push(q);});   // ústí z uzlů usti/usti2 (metry hotového modelu, pro záblesk a čáru výstřelu)
  if(cfg.extra)ugExtra(cfg,parts,pivs,function(x,y,z){return [(x-cx)*s,(y-mn[1])*s,(z-cz)*s];});   // 4. argument: souřadnice z původního modelu (po transformaci uzlů, bez rotY) -> metry hotového modelu
  var groups=[];parts.forEach(function(pt){if(groups.indexOf(pt.grp)<0)groups.push(pt.grp);});
  var mzM=-1e9,mzA=[0,0,0,0];   // ústí hlavně = konec skupiny věže 'h' (nejvyšší z, průměr x a y vrcholů do 0,6 m od konce), v metrech hotového modelu; používá muzzleOf (js/60, jen vizuální počátek výstřelu)
  parts.forEach(function(pt){if(pt.grp==='h')for(var i=0;i<pt.n;i++)if(pt.P[i*3+2]>mzM)mzM=pt.P[i*3+2];});
  if(mzM>-1e8)parts.forEach(function(pt){if(pt.grp==='h')for(var i=0;i<pt.n;i++)if(pt.P[i*3+2]>mzM-.6){mzA[0]+=pt.P[i*3];mzA[1]+=pt.P[i*3+1];mzA[3]++;}});
  UGT[type]={parts:parts,piv:pivs.h,pivs:pivs,groups:groups,dims:dims,scale:s,muz:mzA[3]?[mzA[0]/mzA[3],mzA[1]/mzA[3],mzM]:null,muzs:muzs.length?muzs:null,spinDef:cfg.spinDef||null};
  sk.forEach(function(o){o.skeleton.dispose();});
}
// doplňky z primitiv -> části ve stejném tvaru jako z glTF (souřadnice hotového modelu); řetěz uzlů (pivot, rotace) se vloží přímo do vrcholů
function ugExtra(cfg,parts,pivs,T){
  var p=new PB();cfg.extra(p,UGTEAM,T);
  function chain(nd){
    if(nd==='root')return new THREE.Matrix4();
    var pr=p.piv[nd],ro=p.rot[nd]||[0,0,0],m=new THREE.Matrix4().compose(new THREE.Vector3(pr[0],pr[1],pr[2]),new THREE.Quaternion().setFromEuler(new THREE.Euler(ro[0],ro[1],ro[2])),new THREE.Vector3(1,1,1));
    return chain(p.par[nd]).multiply(m);
  }
  function grpOf(nd){while(nd!=='root'){if(nd==='head')return 'h';if(nd==='blink')return 'k';if(nd==='spin'||nd==='spin2')return nd;nd=p.par[nd];}return 'b';}
  for(var nd in p.n){
    var M=chain(nd),G=grpOf(nd);
    if(nd==='head'||nd==='blink'||nd==='spin'||nd==='spin2')pivs[G]=[M.elements[12],M.elements[13],M.elements[14]];
    p.n[nd].s.concat(p.n[nd].g).forEach(function(it){
      var g=it.g.clone().applyMatrix4(M),pos=g.attributes.position,nr=g.attributes.normal;
      parts.push({P:new Float32Array(pos.array),N:new Float32Array(nr.array),idx:null,n:pos.count,col:new THREE.Color(it.c),vc:null,team:it.c===UGTEAM,tk:!!cfg.vcol,grp:G,piv:false});
      g.dispose();
    });
  }
}
function ugGeo(parts,grp,team,piv){
  var nv=0,ni=0,col=new THREE.Color();
  parts.forEach(function(pt){if(pt.grp===grp){nv+=pt.n;ni+=pt.idx?pt.idx.length:pt.n;}});
  if(!nv)return null;
  var P=new Float32Array(nv*3),N=new Float32Array(nv*3),C=new Float32Array(nv*3),I=nv>65535?new Uint32Array(ni):new Uint16Array(ni),vo=0,io=0,px=piv[0],py=piv[1],pz=piv[2];
  if(grp==='b'){px=py=pz=0;}
  parts.forEach(function(pt){
    if(pt.grp!==grp)return;
    if(pt.team)ugTeamCol(col,team);else col.copy(pt.col);
    var vn=null;if(pt.vc&&!pt.team&&pt.vt){ugTeamCol(col,team);var vm=Math.max(col.r,col.g,col.b)||1;vn=[1-pt.vt+pt.vt*col.r/vm,1-pt.vt+pt.vt*col.g/vm,1-pt.vt+pt.vt*col.b/vm];}   // cfg.vcTeam: barvy ve vrcholech (materiál vc) se přimíchají k barvě týmu (poměr, ne jas), cfg.vcK je ztmaví
    var tk=pt.tk?UGTK:1,tv=pt.team&&pt.vc&&pt.tk;   // units2: materiál 'team' = odstín z COLOR_0 × barva týmu × UGTK; týmové doplňky z primitiv (bez vc) mají stejné UGTK jako trup
    if(pt.team&&!tv)col.multiplyScalar(tk);
    for(var i=0;i<pt.n;i++){
      var o=(vo+i)*3;P[o]=pt.P[i*3]-px;P[o+1]=pt.P[i*3+1]-py;P[o+2]=pt.P[i*3+2]-pz;N[o]=pt.N[i*3];N[o+1]=pt.N[i*3+1];N[o+2]=pt.N[i*3+2];
      if(tv){C[o]=col.r*pt.vc[i*3]*tk;C[o+1]=col.g*pt.vc[i*3+1]*tk;C[o+2]=col.b*pt.vc[i*3+2]*tk;}
      else if(pt.vc){var vk=pt.vk;C[o]=pt.vc[i*3]*vk*(vn?vn[0]:1);C[o+1]=pt.vc[i*3+1]*vk*(vn?vn[1]:1);C[o+2]=pt.vc[i*3+2]*vk*(vn?vn[2]:1);}else{C[o]=col.r;C[o+1]=col.g;C[o+2]=col.b;}
    }
    if(pt.idx)for(var j=0;j<pt.idx.length;j++)I[io++]=vo+pt.idx[j];else for(j=0;j<pt.n;j++)I[io++]=vo+j;
    vo+=pt.n;
  });
  fixNormalArr(N,P,I);
  var g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.BufferAttribute(P,3));g.setAttribute('normal',new THREE.BufferAttribute(N,3));g.setAttribute('color',new THREE.BufferAttribute(C,3));g.setIndex(new THREE.BufferAttribute(I,1));
  if(grp!=='g'&&grp.slice(-2)!=='~g')ugTm(g,team);
  g.computeBoundingSphere();return g;
}
function ugModel(type,team,real){   // real = skutečné meshe (vraky, náhledy, testovací háček); jinak meshe jen jako neviditelné proxy pro instancing (uiFrame)
  if(UGT[type].skin)return ugSkinModel(type,team);
  var key=type+'_'+team,c=UGC[key],T=UGT[type];
  if(!c){c=UGC[key]={};T.groups.forEach(function(g){c[g]=ugGeo(T.parts,g,team,T.pivs[g.replace('~g','')]||[0,0,0]);});}   // geometrie jsou sdílené mezi všemi jednotkami typu a týmu
  var root=new THREE.Group(),m,inst=UION&&!real,ui=inst?[]:null;
  function px(m,g,vis){if(inst){m.visible=false;ui.push({k:key+'_'+g,g:g,o:m,v:vis});}return m;}   // proxy: matice z m.matrixWorld, viditelnost z vis (root nebo skupina majáku)
  var gps={};
  function gpOf(g){   // skupina (věž, rotor, maják) = Group v pivotu; glow skupiny 'h~g'/'spin~g' se přidají do téže
    var gp=gps[g];if(gp)return gp;
    var pv=T.pivs[g]||[0,0,0];gp=gps[g]=new THREE.Group();gp.position.set(pv[0],pv[1],pv[2]);root.add(gp);
    if(g==='k')root.userData.blink=gp;
    else if(g==='h')root.userData.head=gp;
    else if(g==='spin')root.userData.spin=gp;
    else if(g==='spin2')root.userData.spin2=gp;
    else if(g.indexOf('spin')===0)(root.userData.spinMore||(root.userData.spinMore=[])).push(gp);
    var sd=T.spinDef&&T.spinDef[g];if(sd)(root.userData.spins||(root.userData.spins=[])).push({o:gp,ax:sd[0],k:sd[1]});   // armada: osa a rychlost rotoru (spinFrame)
    return gp;
  }
  T.groups.forEach(function(g){
    var ge=c[g];if(!ge)return;
    if(g==='b'){m=new THREE.Mesh(ge,UMAT);m.castShadow=true;m.receiveShadow=true;root.add(px(m,g,root));return;}
    if(g==='g'){root.add(px(new THREE.Mesh(ge,GMAT),g,root));return;}   // svítící části (glow): GMAT, bez stínu, pevně na trupu
    if(g.slice(-2)==='~g'){gpOf(g.slice(0,-2)).add(px(new THREE.Mesh(ge,GMAT),g,root));return;}   // svítící část věže/rotoru: GMAT, otáčí se s ní
    var gp=gpOf(g);
    if(g==='k'){gp.add(px(new THREE.Mesh(ge,GMAT),g,gp));return;}
    m=new THREE.Mesh(ge,UMAT);m.castShadow=g==='h';m.receiveShadow=g==='h';gp.add(px(m,g,root));   // rotory (spin…) stín nevrhají: točí se příliš rychle a ušetří se stínový průchod
  });
  root.userData.glb=true;if(inst)root.userData.ui=ui;
  return root;
}
function ugSwap(type){   // jednotky vzniklé před načtením přepnout na glTF model (pozice, rotace, měřítko, viditelnost, natočení věže zůstanou)
  for(var i=0;i<ents.length;i++){
    var e=ents[i];if(e.type!==type||e.dead||!e.mesh||e.mesh.userData.glb)continue;
    var o=e.mesh,g=ugModel(type,e.team);
    g.position.copy(o.position);g.rotation.copy(o.rotation);g.scale.copy(o.scale);g.visible=o.visible;
    if(o.userData.head&&g.userData.head)g.userData.head.rotation.y=o.userData.head.rotation.y;
    if(e.hero)o.children.slice().forEach(function(ch){if(ch.isSprite||(ch.isMesh&&ch.geometry.type==='RingGeometry'))g.add(ch);});   // hvězda a prstenec velitele (heroDeco) patří k jednotce, ne k modelu
    scene.remove(o);scene.add(g);e.mesh=g;
  }
}
// ---------- instancované jednotky (výkon, vlna 2) ----------
// glTF vozidla a letadla se nekreslí po jednotkách. ugModel jim dává stejnou hierarchii jako dřív (root, věž head, rotory spin…, maják blink v pivotech),
// ale meshe jsou neviditelné proxy (visible=false). uiFrame před vykreslením projde ents a matice proxy (matrixWorld po interpolaci, náklonu, natočení věže
// a rotorů) zapíše do InstancedMesh po (typ, tým, skupina): jeden draw call na skupinu místo jednoho na jednotku, ve stínech stejně. Týmové barvy zůstávají
// ve vrcholech (geometrie typu a týmu je sdílená), vzhled se nemění. Viditelnost: e.mesh.visible (mlha) a u majáku viditelnost jeho skupiny.
// Ořez: koule jednotky (s rezervou na stín) proti frustu kamery. Stín: jednotky blíž než uiShd() od středu pohledu jsou na začátku bufferu a stínový
// průchod kreslí jen je (onBeforeShadow: count = ns); na low jednotky stín nevrhají. Pěchota (skinned) zůstává po jednotkách, stín jen blízko.
// Čistě vizuální: nic tu nečte ani nemění simulaci.
var UION=true,UIB={},UIFR=new THREE.Frustum(),UIPM=new THREE.Matrix4(),UISPH=new THREE.Sphere(),UIFAR=[],UIFARV=[],UIFARC=[];
window.__vatCheck=function(t){   // testy (vat_beta): VAT snímky se liší a snímek 0 Idle_Gun = CPU skinning šablony (applyBoneTransform × host.matrixWorld)
  var V=vatOf(t),T=UGT[t];if(!V)return null;var D=V.mat.userData.vat.P.image.data,nv=V.nv,host=null,o={nv:nv,cl:{},err:0,bad:0,ext:0};
  T.tpl.traverse(function(q){if(q.isSkinnedMesh)host=q;});
  for(var k in V.cl){var c=V.cl[k],dm=0,b0=c.s*nv*4,b1=(c.s+c.n-1)*nv*4;for(var i=0;i<nv;i++){var dx=D[b0+i*4]-D[b1+i*4],dy=D[b0+i*4+1]-D[b1+i*4+1],dz=D[b0+i*4+2]-D[b1+i*4+2],d=Math.sqrt(dx*dx+dy*dy+dz*dz);if(d>dm)dm=d;}o.cl[k]=dm;}
  for(i=0;i<D.length;i++)if(!isFinite(D[i]))o.bad++;
  var mx=new THREE.AnimationMixer(T.tpl);mx.clipAction(T.clips.Idle_Gun).reset().play();mx.update(0);T.tpl.updateMatrixWorld(true);   // póza snímku 0 Idle_Gun
  var pa=host.geometry.attributes.position,v=new THREE.Vector3(),c0=V.cl.Idle_Gun.s*nv*4,st=Math.max(1,Math.floor(nv/400)),mnY=1e9,mxY=-1e9;
  for(i=0;i<nv;i+=st){v.fromBufferAttribute(pa,i);host.applyBoneTransform(i,v);v.applyMatrix4(host.matrixWorld);
    var e2=Math.hypot(v.x-D[c0+i*4],v.y-D[c0+i*4+1],v.z-D[c0+i*4+2]);if(e2>o.err)o.err=e2;}
  for(i=0;i<nv;i++){var y=D[c0+i*4+1];if(y<mnY)mnY=y;if(y>mxY)mxY=y;}o.ext=mxY-mnY;o.bindId=host.bindMatrix.equals(new THREE.Matrix4());
  mx.stopAllAction();mx.uncacheRoot(T.tpl);T.tpl.updateMatrixWorld(true);return o;};
window.__ui=function(){var o={buckets:0,inst:0,shadow:0,vatB:0,vat:0,vatSh:0},k,b;for(k in UIB){b=UIB[k];if(b.n){o.buckets++;o.inst+=b.n;o.shadow+=b.m.castShadow?b.ns:0;}}for(k in VATB){b=VATB[k];if(b.n){o.vatB++;o.vat+=b.n;o.vatSh+=b.ns;}}return o;};   // ladění/testy
function uiShd(){return LOWQ||!shadowsOn?0:(Q==='high'?Math.max(250,cam.dist*.9):250);}   // poloměr (m) kolem středu pohledu, ve kterém jednotky vrhají stín
function uiShadowBefore(){this.count=this.userData.b.ns;}
function uiShadowAfter(){this.count=this.userData.b.n;}
function uiBucket(it,cap){
  var src=it.o,im=new THREE.InstancedMesh(src.geometry,src.material,cap);
  im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);im.frustumCulled=false;im.count=0;im.visible=false;
  im.castShadow=src.castShadow;im.receiveShadow=src.receiveShadow;im.onBeforeShadow=uiShadowBefore;im.onAfterShadow=uiShadowAfter;
  var b=UIB[it.k];if(!b)b=UIB[it.k]={m:null,n:0,ns:0,cap:0};
  if(b.m){im.instanceMatrix.array.set(b.m.instanceMatrix.array.subarray(0,b.n*16));scene.remove(b.m);b.m.dispose();}   // zvětšení: dosud zapsané instance se přenesou
  im.userData.b=b;b.m=im;b.cap=cap;scene.add(im);return b;
}
function uiSlot(it){var b=UIB[it.k];if(!b||!b.m)b=uiBucket(it,16);else if(b.n>=b.cap)b=uiBucket(it,b.cap*2);return b;}
function uiPut(ud){
  for(var j=0;j<ud.ui.length;j++){
    var it=ud.ui[j];if(it.v!==ud.root&&!it.v.visible)continue;
    var b=uiSlot(it);it.o.matrixWorld.toArray(b.m.instanceMatrix.array,b.n*16);b.n++;
  }
}
var SHOTIT=null;   // střely (launch): proxy Object3D, kreslí se jako instance (2 draw cally: dělostřelectvo a ostatní), bez stínu
function uiShots(){
  if(!SHOTIT)SHOTIT=[{k:'shot_a',o:{geometry:shotGeo,material:SHOTM.arty,castShadow:false,receiveShadow:false}},{k:'shot_s',o:{geometry:shotGeo,material:SHOTM.std,castShadow:false,receiveShadow:false}}];
  for(var i=0;i<shots.length;i++){var m=shots[i].m;if(!m.visible||m.isMesh)continue;m.updateMatrix();var b=uiSlot(SHOTIT[m.userData.arty?0:1]);m.matrix.toArray(b.m.instanceMatrix.array,b.n*16);b.n++;}
}
function uiFrame(){
  var k,b,i,e,m,ud,an,shd=uiShd(),sh2=shd*shd,inf2=Math.min(shd,180),far=UIFAR,farV=UIFARV,vd=vatDist(),cp=camera.position;far.length=0;farV.length=0;inf2*=inf2;vd*=vd;
  UTMR.uRimK.value=LOWQ?0:.22+.3*sstep(70,260,cam.dist);UTMR.uTopK.value=LOWQ?0:.05+.07*sstep(70,260,cam.dist);UTMR.uGlK.value=LOWQ?0:.12+1.3*NIGHTU.value;   // lem a záře (A4), low beze změny
  for(k in UIB){UIB[k].n=0;UIB[k].ns=0;}
  for(k in VATB){VATB[k].n=0;VATB[k].ns=0;}
  camera.updateMatrixWorld();UIPM.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);UIFR.setFromProjectionMatrix(UIPM);
  for(i=0;i<ents.length;i++){
    e=ents[i];if(e.dead)continue;m=e.mesh;if(!m||!m.parent||!m.visible)continue;ud=m.userData;
    var dx=e.x-cam.x,dz=e.z-cam.z,d2=dx*dx+dz*dz;
    if(ud.anim){   // pěchota: blízko kamery skinned (stín jen blízko středu pohledu), dál instancovaně z předpečených snímků (vatPut)
      an=ud.anim;var V=vd>0&&!e.hero?vatOf(e.type):null,cx=m.position.x-cp.x,cy=m.position.y-cp.y,cz=m.position.z-cp.z,lod=!!V&&cx*cx+cy*cy+cz*cz>vd;
      if(lod!==!!an.lod){an.lod=lod;an.root.visible=!lod;}
      if(!lod){if(an.host)an.host.castShadow=d2<inf2;continue;}
      UISPH.center.copy(m.position);UISPH.radius=3;if(!UIFR.intersectsSphere(UISPH))continue;
      m.updateMatrixWorld();
      if(d2<inf2)vatPut(V,e,an,m);else farV.push(e);
      continue;
    }
    if(!ud.ui)continue;
    UISPH.center.copy(m.position);UISPH.radius=(e.r||3)*m.scale.x*1.5+(d2<sh2?14:4);   // rezerva: stín jednotky těsně mimo záběr do něj může padat
    if(!UIFR.intersectsSphere(UISPH))continue;
    ud.root=m;m.updateMatrixWorld();
    if(d2<sh2)uiPut(ud);else far.push(ud);
  }
  for(i=0;i<WRECKS.length;i++){   // vraky glTF vozidel: stejné proxy jako jednotky, vlastní instance s WRECKM
    m=WRECKS[i].m;ud=m.userData;if(!ud.ui||!m.parent)continue;
    dx=m.position.x-cam.x;dz=m.position.z-cam.z;d2=dx*dx+dz*dz;
    UISPH.center.copy(m.position);UISPH.radius=8+(d2<sh2?14:0);if(!UIFR.intersectsSphere(UISPH))continue;
    ud.root=m;m.updateMatrixWorld();if(d2<sh2)uiPut(ud);else far.push(ud);
  }
  var FC=UIFARC;FC.length=0;
  for(i=0;i<CORPSES.length;i++){   // padlí vojáci z dálky: předpečený Death (drží poslední snímek), zblízka skinned
    var c=CORPSES[i];an=c.an;m=c.m;if(!m.parent)continue;
    var VC=vd>0&&!c.hero?vatOf(c.ty):null;
    if(VC){var qx=m.position.x-cp.x,qy=m.position.y-cp.y,qz=m.position.z-cp.z;if(qx*qx+qy*qy+qz*qz<=vd)VC=null;}
    if(!!VC!==!!an.lod){an.lod=!!VC;an.root.visible=!VC;if(!VC)an.mixer.setTime(Math.min(c.t,2.5));}
    if(!VC)continue;
    UISPH.center.copy(m.position);UISPH.radius=3;if(!UIFR.intersectsSphere(UISPH))continue;
    m.updateMatrixWorld();dx=m.position.x-cam.x;dz=m.position.z-cam.z;
    if(dx*dx+dz*dz<inf2)vatPutT(VC,c.ty,c.tm,m,'Death',c.t,false);else FC.push(c);
  }
  for(k in UIB)UIB[k].ns=UIB[k].n;   // instance blízko středu pohledu jsou na začátku: stínový průchod kreslí jen je
  for(k in VATB)VATB[k].ns=VATB[k].n;
  for(i=0;i<far.length;i++)uiPut(far[i]);
  for(i=0;i<farV.length;i++){e=farV[i];vatPut(vatOf(e.type),e,e.mesh.userData.anim,e.mesh);}
  for(i=0;i<FC.length;i++){c=FC[i];vatPutT(vatOf(c.ty),c.ty,c.tm,c.m,'Death',c.t,false);}
  uiShots();beamsFrame();
  far.length=0;farV.length=0;FC.length=0;
  for(k in UIB){
    b=UIB[k];var im=b.m;im.count=b.n;im.visible=b.n>0;
    if(b.n){var at=im.instanceMatrix;at.clearUpdateRanges();at.addUpdateRange(0,b.n*16);at.needsUpdate=true;}
  }
  for(k in VATB){
    b=VATB[k];im=b.m;im.count=b.n;im.visible=b.n>0;
    if(b.n){at=im.instanceMatrix;at.clearUpdateRanges();at.addUpdateRange(0,b.n*16);at.needsUpdate=true;at=b.va;at.clearUpdateRanges();at.addUpdateRange(0,b.n*3);at.needsUpdate=true;}
  }
}
// ---------- pěchota z dálky: předpečené snímky animace (VAT) ----------
// Skinned voják = 1 draw call (a 1 ve stínu) na postavu. Dál než vatDist() od kamery se místo něj kreslí instance: poloha a normály vrcholů jsou
// předpočítané pro snímky klipů (Idle_Gun, Walk, Run, Run_Shoot, Idle_Gun_Shoot, Death; ~10 snímků/s) do float textur (vatBake), vertex shader si podle
// gl_VertexID a atributu instance aVat = (snímek A, snímek B, váha) vybere a smíchá dva snímky. Jeden draw call na (typ, tým). Klip a rychlost
// se berou ze stavu mixeru jednotky (an.cur, timeScale), fáze z reálného času a id (jednotky nejdou synchronně). Mixer vzdálené postavy stojí (ugMixFrame).
// Velitel (varianty uniformy, doplňky na modelu) zůstává vždy skinned. Čistě vizuální.
var VATB={},VATW=2048,VATCL=['Idle_Gun','Walk','Run','Run_Shoot','Idle_Gun_Shoot','Death'];
function vatDist(){if(typeof window.__vatDist==='number')return window.__vatDist;return UION?(LOWQ?55:(Q==='mid'?85:120)):0;}   // m od kamery (0 = vypnuto); window.__vatDist = ladění/snímky (1 = vše z VAT, 0 = vše skinned)
var VAT_VS='uniform sampler2D vatP;uniform sampler2D vatN;uniform int vatNV;attribute vec3 aVat;\n'+
  'ivec2 vatUV(float f){int i=int(f)*vatNV+gl_VertexID;return ivec2(i%'+VATW+',i/'+VATW+');}\n';
function vatPatch(sh,mat,nor){
  var U=mat.userData.vat;sh.uniforms.vatP={value:U.P};sh.uniforms.vatN={value:U.N};sh.uniforms.vatNV={value:U.nv};
  sh.vertexShader=VAT_VS+sh.vertexShader;
  if(nor)sh.vertexShader=chunkIns(sh.vertexShader,'beginnormal_vertex','objectNormal=normalize(mix(texelFetch(vatN,vatUV(aVat.x),0).xyz,texelFetch(vatN,vatUV(aVat.y),0).xyz,aVat.z));');
  sh.vertexShader=chunkIns(sh.vertexShader,'begin_vertex','transformed=mix(texelFetch(vatP,vatUV(aVat.x),0).xyz,texelFetch(vatP,vatUV(aVat.y),0).xyz,aVat.z);');
}
function vatCompile(sh){vatPatch(sh,this,true);umatPatch(sh);}   // rim a týmový lem jako UMAT
function vatCompileDepth(sh){vatPatch(sh,this,false);}
function vatOf(type){var T=UGT[type];if(!T||!T.skin)return null;if(T.vat===undefined)vatBake(type);return T.vat;}
function vatBake(type){
  var T=UGT[type];T.vat=null;var V=T.vars[''];if(!V)return;   // jen typy bez variant (velitel ne)
  var host=null;T.tpl.traverse(function(o){if(o.isSkinnedMesh)host=o;});if(!host)return;
  var cl={},nf=0;VATCL.forEach(function(nm){var c=T.clips[nm];if(!c)return;var n=Math.max(2,Math.min(12,Math.round(c.duration*10)));cl[nm]={s:nf,n:n,d:c.duration};nf+=n;});
  var nv=V.n,H2=Math.ceil(nf*nv/VATW),PD=new Float32Array(VATW*H2*4),ND=new Float32Array(VATW*H2*4);
  var mx=new THREE.AnimationMixer(T.tpl),sk=host.skeleton,BM=sk.boneMatrices,bind=host.bindMatrix.elements,M=new Float32Array(16),j,q,w,bi,o;
  // jako skinning_vertex: Σ(w × kost) × bindMatrix, ale BEZ bindMatrixInverse: v režimu 'attached' je bindMatrixInverse = inverze host.matrixWorld (přepočítá ho
  // updateMatrixWorld) a shader pak násobí host.matrixWorld, takže se oba zruší. Výsledek je ve světě šablony (měřítko, natočení, y0 i lokální matice hostu)
  // a instance pak násobí jen matrixWorld kořene jednotky – stejně jako skinned postava. Ověřuje tests/vat_beta.py (window.__vatCheck proti applyBoneTransform).
  for(var nm in cl){
    var a=mx.clipAction(T.clips[nm]),once=nm==='Death';if(once){a.setLoop(THREE.LoopOnce,1);a.clampWhenFinished=true;}a.reset().play();
    for(var f=0;f<cl[nm].n;f++){
      a.time=once?cl[nm].d*.999*f/(cl[nm].n-1):cl[nm].d*f/cl[nm].n;mx.update(0);T.tpl.updateMatrixWorld(true);sk.update();   // smyčky: n snímků v periodě; Death: od začátku do konce (drží se poslední)
      var base=(cl[nm].s+f)*nv*4;
      for(var v=0;v<nv;v++){
        for(j=0;j<16;j++)M[j]=0;
        for(q=0;q<4;q++){w=V.SW[v*4+q];if(!w)continue;bi=V.SI[v*4+q]*16;for(j=0;j<16;j++)M[j]+=w*BM[bi+j];}   // vážená matice kostí (jako skinning_vertex)
        var px=V.P[v*3],py=V.P[v*3+1],pz=V.P[v*3+2],nx=V.N[v*3],ny=V.N[v*3+1],nz=V.N[v*3+2],e=bind;
        var bx=e[0]*px+e[4]*py+e[8]*pz+e[12],by=e[1]*px+e[5]*py+e[9]*pz+e[13],bz=e[2]*px+e[6]*py+e[10]*pz+e[14];   // bindMatrix
        var cx=e[0]*nx+e[4]*ny+e[8]*nz,cy=e[1]*nx+e[5]*ny+e[9]*nz,cz=e[2]*nx+e[6]*ny+e[10]*nz;
        o=base+v*4;
        PD[o]=M[0]*bx+M[4]*by+M[8]*bz+M[12];PD[o+1]=M[1]*bx+M[5]*by+M[9]*bz+M[13];PD[o+2]=M[2]*bx+M[6]*by+M[10]*bz+M[14];PD[o+3]=1;
        ND[o]=M[0]*cx+M[4]*cy+M[8]*cz;ND[o+1]=M[1]*cx+M[5]*cy+M[9]*cz;ND[o+2]=M[2]*cx+M[6]*cy+M[10]*cz;ND[o+3]=0;
      }
    }
    a.stop();
  }
  var ia=mx.clipAction(T.clips.Idle_Gun);ia.reset().play();mx.update(0);T.tpl.updateMatrixWorld(true);mx.stopAllAction();mx.uncacheRoot(T.tpl);   // šablona zpět v pozici Idle_Gun (z ní se klonuje)
  function tex(D){var t=new THREE.DataTexture(D,VATW,H2,THREE.RGBAFormat,THREE.FloatType);t.minFilter=t.magFilter=THREE.NearestFilter;t.generateMipmaps=false;t.needsUpdate=true;return t;}
  var U={P:tex(PD),N:tex(ND),nv:nv},mat=UMAT.clone();mat.userData.vat=U;mat.onBeforeCompile=vatCompile;
  var dm=new THREE.MeshDepthMaterial();dm.userData.vat=U;dm.onBeforeCompile=vatCompileDepth;
  T.vat={cl:cl,mat:mat,dm:dm,nv:nv};
}
function vatBucket(V,type,team,cap){
  var k=type+'_'+team,b=VATB[k];if(!b)b=VATB[k]={m:null,va:null,n:0,ns:0,cap:0};
  var src=UGC[type+'_'+team+'_']||(UGC[type+'_'+team+'_']=ugSkinGeo(UGT[type],team,'')),g=new THREE.BufferGeometry();
  g.setAttribute('position',src.attributes.position);g.setAttribute('normal',src.attributes.normal);g.setAttribute('color',src.attributes.color);g.setAttribute('aTm',src.attributes.aTm);g.setIndex(src.index);
  var va=new THREE.InstancedBufferAttribute(new Float32Array(cap*3),3);va.setUsage(THREE.DynamicDrawUsage);g.setAttribute('aVat',va);
  var im=new THREE.InstancedMesh(g,V.mat,cap);im.customDepthMaterial=V.dm;
  im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);im.frustumCulled=false;im.count=0;im.visible=false;im.castShadow=im.receiveShadow=true;
  im.onBeforeShadow=uiShadowBefore;im.onAfterShadow=uiShadowAfter;im.userData.b=b;
  if(b.m){im.instanceMatrix.array.set(b.m.instanceMatrix.array.subarray(0,b.n*16));va.array.set(b.va.array.subarray(0,b.n*3));scene.remove(b.m);b.m.dispose();
    var og=b.m.geometry;['position','normal','color','aTm'].forEach(function(n){og.deleteAttribute(n);});og.setIndex(null);og.dispose();}   // stará geometrie: nejdřív odpojit atributy sdílené se skinned postavami (dispose by smazal jejich buffery), uvolní se jen starý aVat
  b.m=im;b.va=va;b.cap=cap;scene.add(im);return b;
}
function vatPut(V,e,an,m){var ts=an.cp?an.cp.timeScale:1;vatPutT(V,e.type,e.team,m,an.cur,anim*ts+e.id*.618,true);}
function vatPutT(V,type,team,m,clip,t,loop){   // t = čas v klipu (s); loop: smyčka, jinak se drží poslední snímek (Death)
  var b=VATB[type+'_'+team];if(!b||!b.m)b=vatBucket(V,type,team,32);else if(b.n>=b.cap)b=vatBucket(V,type,team,b.cap*2);
  var c=V.cl[clip]||V.cl.Idle_Gun,A=b.va.array,o=b.n*3,ph,f0,f1,w;
  if(loop){ph=(((t%c.d)+c.d)%c.d)/c.d*c.n;f0=Math.min(c.n-1,Math.floor(ph));w=ph-f0;f1=(f0+1)%c.n;}
  else{ph=Math.max(0,Math.min(1,t/c.d))*(c.n-1);f0=Math.min(c.n-1,Math.floor(ph));w=ph-f0;f1=Math.min(f0+1,c.n-1);}   // jednorázový klip: snímky včetně konce (vatBake), drží poslední
  A[o]=c.s+f0;A[o+1]=c.s+f1;A[o+2]=w;
  m.matrixWorld.toArray(b.m.instanceMatrix.array,b.n*16);b.n++;
}
// Stahování je souběžné, ale parsování a pečení (CPU na hlavním vlákně) jde nejvýš po UGCPU najednou a každé ve vlastní úloze (ugCpu): mezi nimi
// proběhnou snímky a vstup. Bez omezení by souběžné načítání vytvořilo dávku dlouhých úloh a menu by na pomalém zařízení dlouho nereagovalo.
function ugYield(){return new Promise(function(r){setTimeout(r,0);});}
var UGQ={n:0,w:[]},UGCPU=3,RFMS=0,RFAT=0;   // RFMS/RFAT: doba a čas posledního vykreslení (frame)
async function ugCpu(fn){
  if(UGQ.n>=UGCPU)await new Promise(function(r){UGQ.w.push(r);});else UGQ.n++;
  try{await ugYield();return await fn();}
  finally{var nx=UGQ.w.shift();if(nx)nx();else UGQ.n--;}
}
async function ugLoad(){
  var mod;
  try{mod=await import('three/addons/loaders/GLTFLoader.js');}catch(err){console.warn('GLTFLoader se nenačetl, zůstávají procedurální modely:',err&&err.message);for(var t in UNITGLB)window.__unitGlb[t]='fail';return;}
  try{
  var loader=new mod.GLTFLoader();
  try{UGSU=await import('three/addons/utils/SkeletonUtils.js');}catch(err2){console.warn('SkeletonUtils se nenačetl, pěchota zůstává procedurální:',err2&&err2.message);}
  // všechny typy souběžně (stahování i parsování), ne po jednom: modely jsou hotové dřív, než hráč spustí bitvu (assetsWait)
  await Promise.all(Object.keys(UNITGLB).map(async function(type){
    var cfg0=UNITGLB[type],tries=[],c0=cfg0;while(c0){tries.push(c0);c0=c0.fb;}   // řetěz záloh (fb → fb …)
    for(var ti=0;ti<tries.length;ti++){
      var cfg=tries[ti];
      try{
        if(cfg.skinned&&!UGSU)throw new Error('SkeletonUtils chybí');
        if(!UGF[cfg.file])UGF[cfg.file]=(async function(f){var d=await ugFetch(new URL('./assets/models/'+f,location.href).href);return await ugCpu(async function(){return {gltf:await loader.parseAsync(d.buf,''),tex:d.tex};});})(cfg.file);   // jeden soubor = jedno načtení (scout/raider, truck/harv/arty/aav)
        var gf=await UGF[cfg.file];
        await ugCpu(function(){if(cfg.skinned)ugPrepSkin(type,cfg,gf.gltf);else ugPrep(type,cfg,gf.gltf,gf.tex);});
        window.__unitGlb[type]='ok';window.__unitGlbSrc[type]=cfg.file.indexOf('inf2/')===0?'inf2':cfg.file.indexOf('armada/')===0?'armada':cfg.file.indexOf('units2/')===0?'units2':(cfg.file.indexOf('hq/')===0?'hq':(cfg.file.indexOf('tank_v2/')===0?'tank_v2':'old'));ugSwap(type);if(type==='hero'&&typeof heroPortraitReset==='function')heroPortraitReset();break;
      }catch(err){
        UGT[type]=undefined;   // UGF[soubor] zůstává (i odmítnutý): ostatní typy ze stejného souboru ho nestahují znovu
        if(ti===tries.length-1){window.__unitGlb[type]='fail';console.warn('glTF model '+type+' se nenačetl, zůstává procedurální:',err&&err.message);}
        else console.warn('glTF model '+type+' ('+cfg.file+') se nenačetl, zkouším dřívější:',err&&err.message);
      }
    }
  }));
  }finally{
    UGF={};   // načtené scény a dekódované textury už nejsou potřeba (vše je upečené v UGT)
    for(var t2 in UNITGLB)if(window.__unitGlb[t2]==='loading')window.__unitGlb[t2]='fail';
  }
}

function ugSkinBase(sm,cfg){   // skinned sítě -> jedna indexovaná geometrie (poloha, normála, skin, druh barvy KD, barva LT)
  var i;
  var n=0;sm.forEach(function(o){n+=o.geometry.attributes.position.count;});
  var P=new Float32Array(n*3),N=new Float32Array(n*3),SI=new Uint16Array(n*4),SW=new Float32Array(n*4),KD=new Uint8Array(n),LT=new Float32Array(n*3),IX=[],vo=0;
  sm.forEach(function(o){
    var g=o.geometry,pa=g.attributes.position,na=g.attributes.normal,ia=g.attributes.skinIndex,wa=g.attributes.skinWeight,mt=Array.isArray(o.material)?o.material[0]:o.material,col=mt.color.clone();
    if(cfg.remap&&cfg.remap[mt.name]!==undefined)col.setHex(cfg.remap[mt.name]);
    var ca=cfg.vcol?g.attributes.color:null,tc=new THREE.Color();
    if(cfg.vcol&&!ca)throw new Error('chybí COLOR_0 ('+mt.name+')');
    var kd=cfg.vcol?(mt.name==='glow'?8:cfg.team.indexOf(mt.name)>=0?5:(mt.name==='uni1'?6:(mt.name==='uni2'?7:0))):(cfg.team.indexOf(mt.name)>=0?4:(mt.name==='Swat'?2:(mt.name==='Swat_Black'?3:0)));   // 4 = uniforma v barvě týmu (ztlumená), 2/3 = uniforma velitele podle frakce, 1 = týmový doplněk; armáda (COLOR_0): 5 = odstín × barva týmu, 6/7 = odstín × uni[vr][0/1], 0 = skutečná barva
    for(i=0;i<pa.count;i++){
      var o3=(vo+i)*3,o4=(vo+i)*4;
      P[o3]=pa.getX(i);P[o3+1]=pa.getY(i);P[o3+2]=pa.getZ(i);N[o3]=na.getX(i);N[o3+1]=na.getY(i);N[o3+2]=na.getZ(i);
      SI[o4]=ia.getX(i);SI[o4+1]=ia.getY(i);SI[o4+2]=ia.getZ(i);SI[o4+3]=ia.getW(i);SW[o4]=wa.getX(i);SW[o4+1]=wa.getY(i);SW[o4+2]=wa.getZ(i);SW[o4+3]=wa.getW(i);
      if(ca){tc.setRGB(ca.getX(i),ca.getY(i),ca.getZ(i),THREE.SRGBColorSpace);LT[o3]=tc.r;LT[o3+1]=tc.g;LT[o3+2]=tc.b;}else{LT[o3]=col.r;LT[o3+1]=col.g;LT[o3+2]=col.b;}   // COLOR_0 je sRGB uint8 → lineárně
      KD[vo+i]=kd;
    }
    if(g.index){for(i=0;i<g.index.count;i++)IX.push(vo+g.index.getX(i));}else for(i=0;i<pa.count;i++)IX.push(vo+i);
    vo+=pa.count;
  });
  return {P:P,N:N,SI:SI,SW:SW,KD:KD,LT:LT,IX:IX,n:n};
}
// ---------- glTF pěchota se skeletální animací (fáze 3, úkol 3) ----------
// soldier.glb má 4 skinned meshe (nohy, boty, tělo, hlava) po 2–3 materiálech a 62 kostí. ugPrepSkin je slije do JEDNÉ indexované geometrie (barvy materiálů do vrcholů,
// UMAT jako u ostatních jednotek, tedy 1 draw call na postavu a 1 ve stínu), doplňky z primitiv (puška, raketomet, plášť, anténa) se do ní přidají s váhou 1 na kost (drží se jí
// pevně) a jejich pozice je zadaná v pozici Idle_Gun. Klipy (AnimationClip) a šablona skeletu jsou jednou na typ, každá jednotka má SkeletonUtils.clone šablony a vlastní AnimationMixer.
// Mixer se neaktualizuje ve mlze války ani daleko od kamery a vzdálené jednotky jedou s nižší frekvencí (ugAnimTick). Při smrti hraje Death a mrtvola chvíli leží (CORPSES).
function ugPrepSkin(type,cfg,gltf){
  var src=gltf.scene,sm=[],i,k;
  src.updateMatrixWorld(true);
  src.traverse(function(o){if(o.isSkinnedMesh&&o.geometry.attributes.skinIndex)sm.push(o);});
  if(!sm.length)throw new Error('model bez skinned meshe');
  var sig=sm[0].skeleton.bones.map(function(b){return b.name;}).join();
  sm.forEach(function(o){if(o.skeleton.bones.map(function(b){return b.name;}).join()!==sig)throw new Error('meshe mají různé skelety');});
  var tpl=UGSU.clone(src),host=null,drop=[];
  tpl.traverse(function(o){if(o.isSkinnedMesh){if(!host)host=o;else drop.push(o);}});
  drop.forEach(function(o){o.parent.remove(o);});
  var vmOf=function(o){for(var q=o;q;q=q.parent){var mm=/@([a-z]+)/.exec(q.name||'');if(mm)return mm[1];}return '';};   // pěchota v4: síť varianty velitele inf_hero@<frakce>
  var B0=ugSkinBase(sm,cfg),P=B0.P,n=B0.n;   // obálka a měřítko ze všech sítí
  // výška v bind póze -> měřítko a posun nohou na y = 0
  var v=new THREE.Vector3(),mnY=1e9,mxY=-1e9,mnX=1e9,mxX=-1e9,mnZ=1e9,mxZ=-1e9;
  for(i=0;i<n;i++){v.set(P[i*3],P[i*3+1],P[i*3+2]).applyMatrix4(host.matrixWorld);if(v.y<mnY)mnY=v.y;if(v.y>mxY)mxY=v.y;if(v.x<mnX)mnX=v.x;if(v.x>mxX)mxX=v.x;if(v.z<mnZ)mnZ=v.z;if(v.z>mxZ)mxZ=v.z;}
  var s=cfg.h/(mxY-mnY),y0=-mnY*s;
  var clips={};gltf.animations.forEach(function(c){var nm=c.name.replace(/^.*\|/,'');if(UGANIM.indexOf(nm)>=0){   // odlehčené klipy: stopy škálování, které se od 1 nijak neliší, se zahodí (míň stop = levnější mixer); pozice kostí zůstávají (nohy je potřebují)
    clips[nm]=new THREE.AnimationClip(nm,c.duration,c.tracks.filter(function(tr){if(!/\.scale$/.test(tr.name))return true;for(var q=0;q<tr.values.length;q++)if(Math.abs(tr.values[q]-1)>.02)return true;return false;}));}});
  UGANIM.forEach(function(nm){if(!clips[nm])throw new Error('chybí klip '+nm);});
  tpl.scale.setScalar(s);tpl.rotation.y=cfg.rotY;tpl.position.y=y0;tpl.updateMatrixWorld(true);
  // pozice Idle_Gun: z ní se počítají doplňky
  var mx=new THREE.AnimationMixer(tpl);mx.clipAction(clips.Idle_Gun).play();mx.update(0);tpl.updateMatrixWorld(true);
  var vars={},V=cfg.variants||[''],bones=host.skeleton.bones;
  V.forEach(function(vr){
    var BS=B0;
    if(cfg.vmesh){var sv=sm.filter(function(o){return vmOf(o)===vr;});if(!sv.length)throw new Error('chybí síť varianty '+vr);BS=ugSkinBase(sv,cfg);}
    var n=BS.n,IX=BS.IX;
    var p=new PB(),xP=[],xN=[],xS=[],xW=[],xK=[],xL=[],tri=0;
    if(cfg.extra)cfg.extra(p,UGTEAM,vr);
    for(var nd in p.n){
      var bn=nd==='root'?cfg.rootBone:nd,bi=-1;
      for(i=0;i<bones.length;i++)if(bones[i].name===bn){bi=i;break;}
      if(bi<0){console.error('ugPrepSkin: kost '+bn+' neexistuje');continue;}
      var B=bones[bi].matrixWorld,Mx=host.bindMatrix.clone().invert().multiply(host.skeleton.boneInverses[bi].clone().invert()).multiply(B.clone().invert()),nm=new THREE.Matrix3().getNormalMatrix(Mx);   // authorované (m, póza) -> souřadnice geometrie v bind póze
      p.n[nd].s.concat(p.n[nd].g).forEach(function(it){
        var g=it.g,pa=g.attributes.position,na=g.attributes.normal,c=new THREE.Color(it.c),tm=it.c===UGTEAM;
        for(var q=0;q<pa.count;q++){
          v.set(pa.getX(q),pa.getY(q),pa.getZ(q)).applyMatrix4(Mx);xP.push(v.x,v.y,v.z);v.set(na.getX(q),na.getY(q),na.getZ(q)).applyMatrix3(nm).normalize();xN.push(v.x,v.y,v.z);
          xS.push(bi,0,0,0);xW.push(1,0,0,0);xK.push(tm?1:0);xL.push(c.r,c.g,c.b);
        }
      });
    }
    var nx=xK.length,nt=n+nx,pp=new Float32Array(nt*3),nn=new Float32Array(nt*3),ss=new Uint16Array(nt*4),ww=new Float32Array(nt*4),kk=new Uint8Array(nt),ll=new Float32Array(nt*3),ix=nt>65535?new Uint32Array(IX.length+nx):new Uint16Array(IX.length+nx);
    pp.set(BS.P);nn.set(BS.N);ss.set(BS.SI);ww.set(BS.SW);kk.set(BS.KD);ll.set(BS.LT);ix.set(IX);
    pp.set(xP,n*3);nn.set(xN,n*3);ss.set(xS,n*4);ww.set(xW,n*4);kk.set(xK,n);ll.set(xL,n*3);
    for(i=0;i<nx;i++)ix[IX.length+i]=n+i;
    fixNormalArr(nn,pp,ix);
    vars[vr]={P:pp,N:nn,SI:ss,SW:ww,KD:kk,LT:ll,IX:ix,n:nt,A:null};
    tri=ix.length/3;vars[vr].tris=tri;
  });
  // obalka pro frustum culling (jednou na šablonu, klony ji zdědí)
  var vr0=V[0];host.geometry=ugSkinGeo({vars:vars,uni:cfg.uni},0,vr0);host.computeBoundingBox();host.computeBoundingSphere();host.boundingSphere.radius*=1.3;host.boundingBox.expandByScalar(.12/s);
  mx.stopAllAction();mx.uncacheRoot(tpl);
  UGT[type]={skin:true,muzs:cfg.mz?[cfg.mz]:null,tpl:tpl,clips:clips,s:s,y0:y0,rotY:cfg.rotY,vars:vars,uni:cfg.uni,parts:[],groups:[],pivs:{},piv:[0,0,0],dims:[(mxX-mnX)*s,cfg.h,(mxZ-mnZ)*s],tris:vars[vr0].tris};
}
var UGANIM=['Idle_Gun','Walk','Run','Run_Shoot','Idle_Gun_Shoot','Death'];
function ugSkinGeo(T,team,vr){   // sdílené atributy (poloha, normály, skin) + barvy podle týmu a varianty (uniforma velitele podle frakce)
  var V=T.vars[vr];
  if(!V.A)V.A={position:new THREE.BufferAttribute(V.P,3),normal:new THREE.BufferAttribute(V.N,3),skinIndex:new THREE.BufferAttribute(V.SI,4),skinWeight:new THREE.BufferAttribute(V.SW,4),index:new THREE.BufferAttribute(V.IX,1)};
  var C=new Float32Array(V.n*3),col=new THREE.Color(),u=T.uni&&T.uni[vr],cT=ugTeamCol(new THREE.Color(),team),cT8=cT.clone().multiplyScalar(.8);   // týmové barvy předem, ne na každý vrchol
  for(var i=0;i<V.n;i++){
    var kd=V.KD[i];
    if(kd===8)col.setRGB(V.LT[i*3],V.LT[i*3+1],V.LT[i*3+2]);   // glow pěchoty: skutečná barva světla, svítí přes aTm (umatPatch)
    else if(kd>=5){var lr=V.LT[i*3]*UGTK,lg=V.LT[i*3+1]*UGTK,lb=V.LT[i*3+2]*UGTK,bc=kd===5?cT:(u?col.setHex(u[kd-6]):cT);col.setRGB(bc.r*lr,bc.g*lg,bc.b*lb);}   // armáda: šedý odstín z COLOR_0 × barva týmu / uniformy
    else if(kd===1)col.copy(cT);else if(kd===4)col.copy(cT8);else if(kd===2){if(u)col.setHex(u[0]);else col.copy(cT);}else if(kd===3&&u)col.setHex(u[1]);else col.setRGB(V.LT[i*3],V.LT[i*3+1],V.LT[i*3+2]);
    C[i*3]=col.r;C[i*3+1]=col.g;C[i*3+2]=col.b;
  }
  var g=new THREE.BufferGeometry();g.setAttribute('position',V.A.position);g.setAttribute('normal',V.A.normal);g.setAttribute('skinIndex',V.A.skinIndex);g.setAttribute('skinWeight',V.A.skinWeight);g.setAttribute('color',new THREE.BufferAttribute(C,3));g.setIndex(V.A.index);
  return ugTm(g,team,V.KD);
}
function ugSkinModel(type,team){
  var T=UGT[type],vr=type==='hero'?FACT[team]:'';if(!T.vars[vr])vr=Object.keys(T.vars)[0];
  var key=type+'_'+team+'_'+vr,geo=UGC[key]||(UGC[key]=ugSkinGeo(T,team,vr));
  var sc=UGSU.clone(T.tpl),host=null;sc.traverse(function(o){if(o.isSkinnedMesh)host=o;});
  host.geometry=geo;host.material=UMAT;host.castShadow=true;host.receiveShadow=true;
  var root=new THREE.Group(),mixer=new THREE.AnimationMixer(sc);root.add(sc);
  var an={mixer:mixer,root:sc,clips:T.clips,act:{},cp:null,cur:'',skel:host.skeleton,acc:0,host:host};
  root.userData.anim=an;root.userData.glb=true;
  ugAnimSet(an,'Idle_Gun',1);an.cp.time=((UGSEQ=(Math.imul(UGSEQ,1103515245)+12345)>>>0)/4294967296)*an.cp.getClip().duration;mixer.update(0);   // jednotky neběží synchronně
  return root;
}
function ugAnimSet(an,name,ts){
  if(an.cur!==name){
    var a=an.act[name];if(!a){var cl=an.clips[name];if(!cl)return;a=an.act[name]=an.mixer.clipAction(cl);if(name==='Death'){a.setLoop(THREE.LoopOnce,1);a.clampWhenFinished=true;}}
    a.reset();a.setEffectiveWeight(1);a.play();
    if(an.cp)an.cp.crossFadeTo(a,name==='Death'?.08:.18,false);
    an.cp=a;an.cur=name;
  }
  if(ts&&an.cp.timeScale!==ts)an.cp.timeScale=ts;
}
// stav animace podle pohybu a střelby; mixer jen u viditelných jednotek poblíž kamery (jinak by 80 vojáků stálo CPU), vzdálené s nižší frekvencí
function ugAnimTick(a,an,mv,dt){
  if(!a.mesh.visible)return;
  var dx=a.x-cam.x,dz=a.z-cam.z,d2=dx*dx+dz*dz,R=cam.dist*1.7+150;
  if(d2>R*R)return;
  var spd=dt>0?mv/dt:0,shooting=time-(a.shootT===undefined?-9:a.shootT)<.45,nm,ts=1;
  if(spd>.8){if(shooting)nm='Run_Shoot';else if(spd<3.2){nm='Walk';ts=Math.min(1.8,Math.max(.6,spd/1.5));}else{nm='Run';ts=Math.min(1.8,Math.max(.7,spd/5));}}
  else nm=shooting?'Idle_Gun_Shoot':'Idle_Gun';
  ugAnimSet(an,nm,ts);
}
// čistě vizuální posun mixeru po snímku (sdt = snímkový čas * rychlost hry), stav animace nastavuje ugAnimTick v ticku
function ugMixFrame(a,an,sdt){
  if(!a.mesh.visible||an.lod)return;   // an.lod: z dálky se kreslí předpečené snímky (vatPut), mixer stojí
  var dx=a.x-cam.x,dz=a.z-cam.z,d2=dx*dx+dz*dz,R=cam.dist*1.7+150;
  if(d2>R*R)return;
  var nr=cam.dist*.7+60,iv=d2<nr*nr?.03:(d2<(nr*1.6)*(nr*1.6)?.06:.12);   // blízko ~30 Hz, dál 16 Hz, daleko 8 Hz (soldáti jsou malí)
  if(LOWQ)iv*=2;
  an.acc+=sdt;if(an.acc>=iv){an.mixer.update(Math.min(an.acc,.25));an.acc=0;}
}
function ugFree(m){var an=m&&m.userData&&m.userData.anim;if(an){an.mixer.stopAllAction();an.mixer.uncacheRoot(an.root);an.skel.dispose();}}   // kostní textura skeletu a mixer padlé/odstraněné jednotky
function corpseAdd(e){   // padlý voják: dohraje Death, chvíli leží, zapadne do země a zmizí
  var m=e.mesh,an=m.userData.anim;
  if(an.lod){an.lod=false;an.root.visible=true;}   // padlý voják dohraje Death skinned i z dálky
  m.children.forEach(function(c){if(c!==an.root)c.visible=false;});   // hvězda a prstenec velitele
  ugAnimSet(an,'Death',1);an.mixer.update(0);
  CORPSES.push({m:m,an:an,ty:e.type,tm:e.team,hero:!!e.hero,t:0,y:m.position.y,life:9+((UGSEQ=(Math.imul(UGSEQ,1103515245)+12345)>>>0)/4294967296)*3});   // vlastní PRNG: vizuální náhoda nesmí posouvat Math.random (semínko simulace)
  if(CORPSES.length>30){var o=CORPSES.shift();scene.remove(o.m);ugFree(o.m);}
}
function corpsesUpdate(dt){
  for(var i=CORPSES.length-1;i>=0;i--){
    var c=CORPSES[i];c.t+=dt;
    if(c.t>c.life){scene.remove(c.m);ugFree(c.m);CORPSES.splice(i,1);continue;}
    if(c.t<2.5&&!c.an.lod)c.an.mixer.update(dt);   // Death je ~1 s, poslední snímek zůstává (clampWhenFinished); z dálky (an.lod) se kreslí předpečený Death (uiFrame)
    if(c.t>c.life-2)c.m.position.y=c.y-(c.t-(c.life-2))*.5*c.m.scale.y;
  }
}
function corpsesClear(){CORPSES.forEach(function(c){scene.remove(c.m);ugFree(c.m);});CORPSES=[];}
setTimeout(ugLoad,0);setTimeout(natLoad,0);setTimeout(function(){propsLoad();},0);   // propsLoad je v pozdějším souboru jádra (js), při načtení ještě neexistuje
window.__ppLoaded.push('50-jednotky-modely');
