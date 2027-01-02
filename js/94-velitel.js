'use strict';
// Pražská poušť (beta) – jádro hry, část 94-velitel: VELITEL: vzhled, portrét, hlášky, strom dovedností, schopnosti, UI.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ================= VELITEL: vzhled, portrét, hlášky =================
MODELS.heroPra=function(p,k){ // poručík – důstojnický kabát, baret, dalekohled
  p.node('legL',-.11,.95,0).node('legR',.11,.95,0);
  ['legL','legR'].forEach(function(l){p.B(l,.15,.5,.17,0,-.25,0,0x3a3f2c);p.B(l,.15,.42,.16,0,-.68,.02,0x2a2a22);p.B(l,.17,.14,.3,0,-.9,.05,0x15130f);});
  p.B('root',.46,.62,.3,0,.86,-.01,0x50573c);p.B('root',.48,.08,.32,0,1.06,0,0x2a2116);p.B('root',.1,.07,.04,0,1.06,.17,0xd9b44a);
  p.B('root',.42,.5,.26,0,1.34,0,0x5a6244);p.B('root',.03,.5,.02,0,1.34,.135,0x30331f);
  for(var i=0;i<3;i++){p.S('root',.018,-.07,1.2+i*.11,.14,0xd9b44a);p.S('root',.018,.07,1.2+i*.11,.14,0xd9b44a);}
  p.B('root',.16,.05,.18,-.27,1.56,0,0xd9b44a);p.B('root',.16,.05,.18,.27,1.56,0,0xd9b44a);
  p.B('root',.12,.38,.13,-.27,1.32,.06,0x5a6244,{rx:-.6});p.B('root',.12,.38,.13,.27,1.32,.06,0x5a6244,{rx:-.9});
  p.B('root',.13,.08,.14,-.27,1.45,.0,k);
  p.S('root',.06,-.22,1.18,.3,C_.skin);p.S('root',.06,.2,1.2,.36,C_.skin);
  p.C('root',.065,.075,.1,0,1.6,0,C_.skin);p.S('root',.115,0,1.7,.01,C_.skin);
  p.S('root',.155,.035,1.79,0,0x7a1d1d,{sy:.42});p.S('root',.03,-.08,1.8,.11,0xd9b44a);
  p.B('root',.16,.02,.03,0,1.74,.1,0x2a1d10);p.S('root',.018,-.04,1.7,.105,C_.dark);p.S('root',.018,.04,1.7,.105,C_.dark);p.B('root',.12,.03,.02,0,1.63,.11,0x4a3220);
  p.C('root',.035,.035,.1,-.04,1.42,.17,0x222222,{rx:Math.PI/2},8);p.C('root',.035,.035,.1,.04,1.42,.17,0x222222,{rx:Math.PI/2},8);
  p.B('root',.05,.08,.55,.14,1.26,.38,C_.dark);p.B('root',.045,.16,.06,.14,1.16,.44,C_.dark,{rx:.2});p.C('root',.05,.05,.12,.14,1.2,.3,0x3a3a3a,{},10);p.C('root',.016,.016,.22,.14,1.28,.72,C_.dark,{rx:Math.PI/2},6);
};
MODELS.heroPoust=function(p,k){ // vůdkyně klanu – plášť, kapuce, šátek, brýle, dlouhá puška
  p.node('legL',-.1,.95,0).node('legR',.1,.95,0);
  ['legL','legR'].forEach(function(l){p.B(l,.14,.5,.16,0,-.25,0,0x8a7552);p.B(l,.14,.42,.15,0,-.68,.02,0x6b5a40);p.B(l,.16,.14,.28,0,-.9,.05,0x3a2c1c);});
  p.K('root',.36,1.05,0,.95,-.02,0xc9a46a,{},10);p.K('root',.37,.6,0,.82,-.05,0xb08a52,{},10);
  p.B('root',.38,.46,.24,0,1.34,0,0xc9a46a);p.B('root',.08,.6,.03,-.08,1.3,.13,k,{rz:.55});
  for(var i=0;i<5;i++)p.C('root',.025,.025,.07,-.12+i*.06,1.36+i*.04,.14,0xb87333,{},6);
  p.B('root',.11,.38,.12,-.24,1.32,.06,0xb08a52,{rx:-.6});p.B('root',.11,.38,.12,.24,1.32,.06,0xb08a52,{rx:-.9});
  p.S('root',.055,-.2,1.18,.3,0x6b4a2a);p.S('root',.055,.19,1.2,.36,0x6b4a2a);
  p.C('root',.065,.075,.1,0,1.6,0,0x8a6a48);p.S('root',.11,0,1.7,.01,0x9c7650);
  p.S('root',.17,0,1.73,-.02,0xc9a46a,{sy:1.0,sz:1.05});p.K('root',.12,.22,0,1.82,-.12,0xc9a46a,{rx:-.9},8);
  p.B('root',.22,.1,.06,0,1.64,.1,0x5a4632);
  p.B('root',.2,.05,.03,0,1.72,.12,0x2a2a2a);p.S('root',.028,-.045,1.72,.13,0x3de6d3,{glow:1});p.S('root',.028,.045,1.72,.13,0x3de6d3,{glow:1});
  p.B('root',.045,.07,.95,.15,1.28,.36,0x3a2c1c);p.C('root',.014,.014,.4,.15,1.3,1.02,C_.dark,{rx:Math.PI/2},6);p.C('root',.03,.03,.22,.15,1.36,.3,0x222222,{rx:Math.PI/2},8);
};
MODELS.heroSyn=function(p,k){ // šéf syndikátu – oblek, brýle, kravata, samopal s bubnem
  p.node('legL',-.1,.95,0).node('legR',.1,.95,0);
  ['legL','legR'].forEach(function(l){p.B(l,.15,.5,.17,0,-.25,0,0x1c1c20);p.B(l,.14,.42,.15,0,-.68,.02,0x1c1c20);p.B(l,.16,.12,.28,0,-.9,.05,0x0c0c0c);});
  p.B('root',.42,.22,.26,0,1.0,0,0x1c1c20);p.B('root',.44,.56,.28,0,1.32,0,0x23232a);
  p.B('root',.12,.42,.02,0,1.36,.145,0xeeeeee);p.B('root',.05,.34,.02,0,1.32,.155,k);
  p.B('root',.12,.38,.13,-.26,1.32,.06,0x23232a,{rx:-.6});p.B('root',.12,.38,.13,.26,1.32,.06,0x23232a,{rx:-.9});p.B('root',.05,.03,.05,-.26,1.16,.2,0xd9b44a);
  p.S('root',.055,-.2,1.18,.3,C_.skin);p.S('root',.055,.2,1.2,.36,C_.skin);
  p.C('root',.065,.075,.1,0,1.6,0,C_.skin);p.S('root',.115,0,1.7,.01,C_.skin);p.S('root',.12,0,1.76,-.02,0x15110c,{sy:.6});
  p.B('root',.2,.05,.03,0,1.71,.1,0x050505);p.B('root',.1,.025,.02,0,1.63,.11,0x6a4a38);
  p.B('root',.06,.1,.5,.15,1.24,.36,0x111111);p.C('root',.09,.09,.06,.15,1.16,.38,0x111111,{rz:Math.PI/2},12);p.B('root',.05,.1,.16,.15,1.22,.06,0x5a3a20);p.C('root',.022,.022,.2,.15,1.26,.7,0x222222,{rx:Math.PI/2},6);
};
// ---------- portrét (render 3D modelu do obrázku) ----------
var PORTR={};
function heroPortrait(t){
  var key=FACT[t]+'_'+t;if(PORTR[key])return PORTR[key];
  try{
    var S=128,rt=new THREE.WebGLRenderTarget(S,S),sc=new THREE.Scene(),cam=new THREE.PerspectiveCamera(24,1,.1,20);
    var bg=new THREE.Color(0x2a1a0c);sc.background=bg;
    sc.add(new THREE.HemisphereLight(0xffe8c8,0x3a2a18,1.1*LIGHT_K.portHemi));var dl=new THREE.DirectionalLight(0xffd8a0,1.4*LIGHT_K.portDir);dl.position.set(1.2,2.4,2);sc.add(dl);
    var rim=new THREE.DirectionalLight(TC[t],.9*LIGHT_K.portRim);rim.position.set(-1.5,1.8,-1);sc.add(rim);
    var m=buildModel('hero',t);m.position.set(0,0,0);m.rotation.y=-.35;sc.add(m);
    var bb=new THREE.Box3().setFromObject(m),hh=bb.max.y-bb.min.y,ty=bb.min.y+hh*.84;
    if(m.userData.anim){hh=(UNITGLB.hero&&UNITGLB.hero.h)||1.86;ty=hh*.82;}   // skinned GLB: Box3 z kostí je nesmyslně velký (měřítko 100 na uzlu), výška modelu je v UNITGLB.hero.h, nohy v y=0
    cam.position.set(hh*.12,ty+hh*.03,hh*1.02);cam.lookAt(0,ty,0);
    var prevT=renderer.getRenderTarget();renderer.setRenderTarget(rt);renderer.render(sc,cam);
    var px=new Uint8Array(S*S*4);renderer.readRenderTargetPixels(rt,0,0,S,S,px);renderer.setRenderTarget(prevT);rt.dispose();
    for(var pi=0;pi<px.length;pi++)if((pi&3)!==3)px[pi]=SRGB_LUT[px[pi]];   // RT je lineární (r187 do něj nekóduje sRGB), 2D canvas čeká sRGB
    var c=document.createElement('canvas');c.width=c.height=S;var x=c.getContext('2d'),id=x.createImageData(S,S);
    for(var y=0;y<S;y++)id.data.set(px.subarray((S-1-y)*S*4,(S-y)*S*4),y*S*4);
    x.putImageData(id,0,0);
    var g=x.createRadialGradient(S/2,S/2,S*.3,S/2,S/2,S*.72);g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(1,'rgba(0,0,0,.55)');x.fillStyle=g;x.fillRect(0,0,S,S);
    PORTR[key]=c.toDataURL();
  }catch(err){PORTR[key]='';}
  return PORTR[key];
}
function heroPortraitReset(){PORTR={};lastPK='';if(typeof selection!=='undefined'&&selection.length===1&&selection[0].hero)refreshPanel();}   // po načtení GLB velitele: portrét z procedurálního modelu se vykreslí znovu
function portraitHTML(t){var u=heroPortrait(t);return u?'<img src="'+u+'" alt="" style="width:100%;height:100%;object-fit:cover;border-radius:inherit">':ico('hero');}
// ---------- hlášky ----------
var HLINES={
 pra:{sel:['Poručík Horák, slyším.','Rozkaz?','Modřany se nevzdávají.','Jsem připravený.','Co potřebujete, veliteli?'],
      move:['Rozumím, přesun.','Jdeme.','Za mnou, chlapi!','Na pozici.','Provedu.'],atk:['Palte!','Do nich!','Za Prahu!','Cíl vidím.','Útok!'],
      ab:[['Granát!','Kryjte se – granát!'],['Za mnou, ke mně!','Kupředu, Modřany!'],['Dělostřelectvo, palte na moje souřadnice!','Navádím dělostřelectvo!']],
      lvl:['Zase o něco chytřejší.','Zkušenost se počítá.','Jsem připraven na víc.'],die:['Ještě se vrátím…','Kryjte ústup…'],back:['Zpátky ve službě.','Poručík Horák hlásí návrat.'],kill:['Jejich velitel padl!']},
 poust:{sel:['Písek šeptá.','Jarmila poslouchá.','Duna je trpělivá.','Mluv.','Cítím vítr.'],
      move:['Jako vítr.','Písek ukáže cestu.','Jdu.','Tiše a rychle.','Kudy vede duna…'],atk:['Pohřbím je.','Pro klan!','Písek si je vezme.','Úder!','Teď!'],
      ab:[['Skok!','Přes dunu!'],['Vstaň, píseční víre!','Oslepte je!'],['Pane pouště, přijď!','Červe, probuď se!']],
      lvl:['Poušť mě učí.','Silnější s každou bouří.','Klan roste se mnou.'],die:['Písek… mě… přijme…','Vrátím se s bouří…'],back:['Duna se vrací.','Písek mě vrátil.'],kill:['Jejich vůdce je prach!']},
 syn:{sel:['Co je?','Čas jsou peníze.','Mluvte rychle.'],move:['Jasně, šéfe.','Jdu.'],atk:['Vyřiďte je.','Zaplatí.'],
      ab:[['Nálož!'],['Prémie pro všechny!'],['Volám nálet!']],lvl:['Byznys roste.'],die:['Tohle… si… zapíšu…'],back:['Šéf je zpátky.'],kill:['Konkurence skončila.']}
};
var voiceOn=true,lastLine=0,BUB=null,bubT=0,bubE=null,CZV=null;
var CZM=null,CZF=null;
function czPick(){try{var vs=speechSynthesis.getVoices().filter(function(v){return /^cs/i.test(v.lang);});
  var M=/anton[ií]n|jakub|ond[řr]ej|tom[áa][šs]|petr|pavel|ji[řr][ií]|martin|\bmale\b|mu[žz]/i,F=/vlasta|zuzana|iveta|jana|eli[šs]ka|tereza|female|[žz]ena/i;
  CZM=vs.find(function(v){return M.test(v.name)&&!F.test(v.name);})||null;CZF=vs.find(function(v){return F.test(v.name);})||null;
  CZV=vs.find(function(v){return v.localService;})||vs[0]||false;}catch(_){CZV=false;}}
function czVoice(){if(CZV===null)czPick();return CZV;}
function czFor(fac){czVoice();var male=fac!=='poust';var v=male?CZM:CZF;return {v:v||CZV,real:!!v,male:male};}
try{if(window.speechSynthesis)speechSynthesis.onvoiceschanged=function(){CZV=null;CZM=null;CZF=null;};}catch(_){}
function heroSay(t,kind,i,force){
  var e=heroOf(t);if(t!==ME&&kind!=='die'&&kind!=='kill')return;
  var now=performance.now();if(!force&&now-lastLine<3500)return;lastLine=now;
  var L=(HLINES[FACT[t]]||HLINES.pra)[kind];if(!L)return;if(kind==='ab')L=L[i]||L[0];
  var s=L[Math.floor(Math.random()*L.length)];
  if(e){bubE=e;bubT=now+2800;if(!BUB){BUB=document.createElement('div');BUB.id='hbub';document.body.appendChild(BUB);}BUB.textContent=s;BUB.style.display='block';BUB.className=t===ME?'':'foe';}
  else msg(hkit(t).name+': „'+s+'“',2500);
  if(voiceOn&&t===ME){AU.duckT=performance.now()+2600;
    if(auvSay(FACT[ME],s,1,function(){heroSayWS(s);}))auRadio(.05);   // předgenerovaný hlas velitele (js/20), při chybě Web Speech
    else heroSayWS(s);}
}
function heroSayWS(s){
  {var VV=window.speechSynthesis&&czVoice()?czFor(FACT[ME]):null;
    if(VV&&(VV.real||!VV.male)){try{speechSynthesis.cancel();var u=new SpeechSynthesisUtterance(s);u.voice=VV.v;u.lang=VV.v.lang;u.pitch=VV.male?.92:1.05;u.rate=VV.male?1.02:.97;u.volume=AU.on?AU.vol.v*AU.vol.m:0;auRadio(.05);speechSynthesis.speak(u);}catch(_){}}
    else auRadio(.05,Math.min(2.2,s.length*.045));}
}
function bubFrame(){
  if(!BUB||BUB.style.display==='none')return;
  if(performance.now()>bubT||!bubE||bubE.dead){BUB.style.display='none';return;}
  var p=toScreen(bubE.x,eH(bubE)+8.5,bubE.z);if(p.z>1){BUB.style.display='none';return;}
  BUB.style.transform='translate('+Math.round(p.x)+'px,'+Math.round(p.y)+'px) translate(-50%,-100%)';
}

// ================= VELITEL (hrdina, roste s hrou) =================
var HXP=[0,100,250,450,700,1000,1400,1900,2500,3200];
var HKIT={
 pra:{name:'Poručík Horák',base:{hp:520,dmg:15,range:110,speed:8.5,cd:.55,sight:230},ab:[
   {id:'gren',name:'Granát',ico:'hgren',type:'ground',range:[130,130,130],cd:[18,16,14],R:[10,12,14],dmg:[110,170,240],ul:1,desc:'Hodí granát: plošné poškození v cíli.'},
   {id:'rally',name:'Za mnou!',ico:'hrally',type:'self',cd:[45,40,35],R:[70,85,100],k:[1.25,1.35,1.45],dur:[8,10,12],ul:1,desc:'Jednotky v okolí jsou rychlejší a dávají větší poškození.'},
   {id:'barr',name:'Dělostřelectvo',ico:'hbarr',type:'ground',range:[450,450,450],cd:[120,105,90],n:[6,9,12],R:[30,32,34],dmg:[90,100,110],ul:6,desc:'Za 2,5 s dopadne na oblast palba děl. Ultimátní schopnost od úrovně 6.'}]},
 poust:{name:'Jarmila „Duna“',base:{hp:460,dmg:14,range:105,speed:10.5,cd:.5,sight:240},ab:[
   {id:'dash',name:'Skok dunou',ico:'hdash',type:'ground',range:[110,135,160],cd:[16,14,12],R:[12,13,14],dmg:[70,110,160],ul:1,desc:'Přeskočí na cíl a udeří kolem místa dopadu.'},
   {id:'vortex',name:'Písečný vír',ico:'hvortex',type:'self',cd:[40,36,32],R:[55,65,75],dur:[6,8,10],ul:1,desc:'Nepřátelé v okolí jsou zpomalení na polovinu a dávají o 40 % menší poškození.'},
   {id:'worm',name:'Volání červa',ico:'hworm',type:'ground',range:[500,500,500],cd:[150,130,110],R:[22,26,30],dmg:[320,460,620],ul:6,desc:'Za 3 s vyrazí v cíli ze země červ. Ultimátní schopnost od úrovně 6.'}]}
};
HKIT.syn={name:'Šéf Syndikátu',base:{hp:500,dmg:15,range:110,speed:9,cd:.55,sight:230},ab:HKIT.pra.ab.map(function(a,i){var b=Object.assign({},a);b.name=['Nálož','Prémie','Nálet'][i];return b;})};
var HGEAR=[
 [{n:'Pancéřová vesta',d:'+30 % životů',m:{hp:1.3}},{n:'Odstřelovačka',d:'+35 % dostřel, +10 % poškození',m:{rng:1.35,dmg:1.1}},{n:'Rychlopalná puška',d:'Střílí o 35 % rychleji',m:{fire:1.35}},{n:'Taktické rádio',d:'Schopnosti se nabíjí o 20 % rychleji',m:{cdr:.2}}],
 [{n:'Polní medik',d:'Rychlá regenerace a léčení pěchoty v okolí',m:{med:1}},{n:'Prototyp pušky',d:'+40 % poškození, účinná i proti tankům',m:{dmg:1.4,at:1}},{n:'Raketomet na zádech',d:'Plnou silou zasahuje i vrtulníky, +10 % poškození',m:{air:1,dmg:1.1}},{n:'Průzkumný dron',d:'+60 % dohled velitele',m:{sight:1.6}}],
 [{n:'Velitelský prapor',d:'Dvojnásobná síla a dosah aury',m:{aura2:1}},{n:'Exoskelet',d:'+30 % rychlost, +25 % životů',m:{spd:1.3,hp:1.25}},{n:'Osobní štít',d:'Štít pohltí 250 poškození, po 5 s klidu se dobíjí',m:{shield:250}},{n:'Medaile hrdiny',d:'+15 % poškození, jednotky v okolí rychleji získávají zkušenosti',m:{dmg:1.15,xpAura:1.3}}]];
var HTREE={
 pra:[{n:'Útok',k:[{id:'A1',L:1,ab:0},{id:'A2',L:2,n:'Ostrostřelec',d:'+20 % poškození a +10 % dostřel velitele',m:{dmg:1.2,rng:1.1}},{id:'A3',L:3,ab:0,n:'Tříštivé granáty',d:'Schopnost 1 o úroveň výš (větší výbuch i poškození)'},{id:'A4',L:6,ab:2},{id:'A5',L:8,abs:[0,2],n:'Soustředěná palba',d:'Schopnost 1 i ultimátní schopnost o úroveň výš'}]},
      {n:'Velení',k:[{id:'B1',L:1,ab:1},{id:'B2',L:2,n:'Inspirace',d:'Aura velitele +6 % poškození a dosah +30 m',m:{auraAdd:.06,auraR:30}},{id:'B3',L:4,n:'Veteránský výcvik',d:'Jednotky v okolí velitele získávají o 50 % víc zkušeností',m:{xpAura:1.5}},{id:'B4',L:5,ab:1,n:'Bojová porada',d:'Schopnost 2 o úroveň výš a všechny schopnosti se nabíjí o 15 % rychleji',m:{cdr:.15}},{id:'B5',L:7,n:'Mobilizace',d:'Dokud velitel žije, výroba všech jednotek je o 20 % rychlejší',m:{trainInf:1.2,trainVeh:1.2}}]},
      {n:'Obrana',k:[{id:'C1',L:1,n:'Pevná vůle',d:'+25 % životů velitele',m:{hp:1.25}},{id:'C2',L:3,n:'Zákop',d:'Velitel a jednotky do 80 m, které drží pozici (G), dostávají o 25 % menší poškození',m:{holdDR:.75}},{id:'C3',L:4,n:'Polní nemocnice',d:'Jednotky v okolí velitele se léčí 1,5 HP/s',m:{regenAura:1.5}},{id:'C4',L:6,n:'Neprůstřelná vesta',d:'Velitel dostává o 20 % menší poškození',m:{dr:.8}},{id:'C5',L:8,n:'Nezlomný',d:'Jednou za 2 minuty přežije smrtelný zásah s 30 % životů',m:{cheat:1}}]}],
 poust:[{n:'Lov',k:[{id:'A1',L:1,ab:0},{id:'A2',L:2,n:'Pouštní oko',d:'+25 % dostřel a +20 % dohled velitele',m:{rng:1.25,sight:1.2}},{id:'A3',L:3,ab:0,n:'Smrtící skok',d:'Schopnost 1 o úroveň výš (delší skok, silnější úder)'},{id:'A4',L:6,ab:2},{id:'A5',L:8,abs:[0,2],n:'Hlad červa',d:'Schopnost 1 i ultimátní schopnost o úroveň výš'}]},
      {n:'Bouře',k:[{id:'B1',L:1,ab:1},{id:'B2',L:2,n:'Pouštní vítr',d:'Jednotky v okolí velitele jsou o 15 % rychlejší',m:{spdAura:1.15}},{id:'B3',L:4,ab:1,n:'Oslepení',d:'Schopnost 2 o úroveň výš (větší dosah, delší účinek)'},{id:'B4',L:5,n:'Duch pouště',d:'Velitel je o 25 % rychlejší a schopnosti se nabíjí o 15 % rychleji',m:{spd:1.25,cdr:.15}},{id:'B5',L:7,n:'Nájezdníci',d:'Dokud velitel žije, vozidla se vyrábějí o 25 % rychleji',m:{trainVeh:1.25}}]},
      {n:'Přežití',k:[{id:'C1',L:1,n:'Tvrdá kůže',d:'+25 % životů velitele',m:{hp:1.25}},{id:'C2',L:3,n:'Pijavice',d:'Velitel se léčí o 15 % poškození, které způsobí',m:{leech:.15}},{id:'C3',L:4,n:'Úhyb',d:'20% šance, že se velitel zásahu vyhne',m:{dodge:.2}},{id:'C4',L:6,n:'Krystalová zbroj',d:'Velitel dostává o 20 % menší poškození',m:{dr:.8}},{id:'C5',L:8,n:'Znovuzrození',d:'Jednou za 2 minuty přežije smrtelný zásah s 30 % životů',m:{cheat:1}}]}]
};
HTREE.syn=HTREE.pra;
var HMOD=[null,null,null],HMULK=['hp','dmg','rng','spd','sight','fire','dr','xpAura','trainInf','trainVeh','holdDR','spdAura'];
function htree(t){return HTREE[FACT[t]]||HTREE.pra;}
function tnode(t,id){var T=htree(t);for(var b=0;b<3;b++)for(var k=0;k<T[b].k.length;k++)if(T[b].k[k].id===id)return T[b].k[k];return null;}
function nodeName(t,nd){return nd.n||(nd.ab!=null?hkit(t).ab[nd.ab].name:'?');}
function nodeDesc(t,nd){return nd.d||(nd.ab!=null?hkit(t).ab[nd.ab].desc:'');}
function heroRecalc(t){
  var HS=HERO[t],o={hp:1,dmg:1,rng:1,spd:1,sight:1,fire:1,cdr:0,auraAdd:0,auraR:0,dr:1,leech:0,dodge:0,cheat:0,regenAura:0,xpAura:1,trainInf:1,trainVeh:1,holdDR:1,spdAura:1,at:0,air:0,shield:0,med:0,aura2:0};
  function addM(m){if(!m)return;for(var k in m){if(HMULK.indexOf(k)>=0)o[k]*=m[k];else o[k]+=m[k];}}
  HS.rk=[0,0,0];
  HS.tree.forEach(function(id){var nd=tnode(t,id);if(!nd)return;if(nd.ab!=null)HS.rk[nd.ab]++;if(nd.abs)nd.abs.forEach(function(a){HS.rk[a]++;});addM(nd.m);});
  HS.rk=HS.rk.map(function(r){return Math.min(3,r);});
  HS.gear.forEach(function(g,i){if(g)addM(HGEAR[i][g-1].m);});
  o.cdr=Math.min(.5,o.cdr);HMOD[t]=o;return o;
}
function heroTrainK(t,type){var M=HMOD[t];if(!M||!heroOf(t))return 1;var d=DEF[type];if(!d||d.b||type==='hero')return 1;return (d.veh||d.air)?M.trainVeh:M.trainInf;}
function heroNear(u,R){var h=heroOf(u.team);return !!h&&Math.hypot(h.x-u.x,h.z-u.z)<=R;}
function xpMul(u){var M=HMOD[u.team];return (M&&M.xpAura>1&&heroNear(u,160))?M.xpAura:1;}
var HGL=[3,6,9],HERO=[],HFX=[],hAim=null,HAIMR=null,heroT=0,lastHC='',lastPK='';
function heroReset(){HERO=[0,1,2].map(function(){return {lvl:1,xp:0,pts:1,rk:[0,0,0],tree:[],gear:[0,0,0],cd:[0,0,0],resp:0,rec:false,ent:null,kills:0};});HMOD=[null,null,null];HFX=[];heroT=0;/* rytmus aur a AI velitele (SRND) od nuly, jinak záleží na tom, jak dlouho hra běžela před newGame: desync, neopakovatelné testy */hAim=null;if(HAIMR)HAIMR.visible=false;lastHC='';treeSig='';}
var treeSig='',treeOn=false;
heroReset();
function hkit(t){return HKIT[FACT[t]]||HKIT.pra;}
function heroQueued(t){return ents.some(function(b){return !b.dead&&b.team===t&&b.queue&&b.queue.some(function(q){return q.type==='hero';});});}
function heroOf(t){var h=HERO[t];return h&&h.ent&&!h.ent.dead?h.ent:null;}
function gearFx(t){return HMOD[t]||heroRecalc(t);}
function heroApply(e){
  var HS=HERO[e.team],K=hkit(e.team),B=K.base,G=heroRecalc(e.team),L=HS.lvl;
  e.def=Object.assign({},DEF.hero,{name:K.name,dmg:B.dmg*(1+.1*(L-1))*G.dmg,range:B.range*G.rng,speed:B.speed*G.spd,cd:B.cd/G.fire,sight:B.sight*(1+.03*(L-1))*G.sight,wpn:G.air?'hero3':(G.at?'hero2':'hero')});
  if(G.shield&&!(e.shield>=0))e.shield=G.shield;
  var mh=B.hp*(1+.12*(L-1))*G.hp*(FACT[e.team]==='syn'?1.1:1),ratio=(e.maxhp>0&&isFinite(e.hp))?e.hp/e.maxhp:1;
  e.maxhp=Math.round(mh);e.hp=Math.max(1,e.maxhp*ratio);e.hero=true;e.r=1.1;
}
var HSTAR=null;
function heroDeco(e){
  e.mesh.scale.setScalar(1.9);
  if(!HSTAR){var c=document.createElement('canvas');c.width=c.height=64;var x=c.getContext('2d');x.fillStyle='#ffd65a';x.strokeStyle='#5a3a00';x.lineWidth=3;x.beginPath();
    for(var i=0;i<10;i++){var a=-Math.PI/2+i*Math.PI/5,r=i%2?12:28;x.lineTo(32+Math.cos(a)*r,32+Math.sin(a)*r);}x.closePath();x.fill();x.stroke();HSTAR=sTex(new THREE.CanvasTexture(c));}
  var sp=new THREE.Sprite(new THREE.SpriteMaterial({map:HSTAR,depthTest:false,transparent:true,sizeAttenuation:false}));sp.scale.set(.028,.028,1);sp.position.y=2.7;sp.renderOrder=5;e.mesh.add(sp);
  var ring=new THREE.Mesh(new THREE.RingGeometry(1.5,1.85,32),new THREE.MeshBasicMaterial({color:0xffc94a,transparent:true,opacity:.75,depthWrite:false,blending:THREE.AdditiveBlending,side:THREE.DoubleSide,forceSinglePass:true}));
  ring.rotation.x=-Math.PI/2;ring.position.y=.12;e.mesh.add(ring);
}
function heroBind(e){var HS=HERO[e.team];HS.rec=true;HS.ent=e;heroApply(e);heroDeco(e);if(!HUMAN[e.team]&&!LOADING)heroAISpend(e.team);}
function xpVal(v){return v.hero?150+40*HERO[v.team].lvl:(v.b?(v.def.cost||300)/4:(v.def.cost||60)/4);}
function heroXP(t,v){
  var HS=HERO[t];if(!HS||!HS.rec||HS.lvl>=10||!(v>0))return;
  HS.xp+=v;
  while(HS.lvl<10&&HS.xp>=HXP[HS.lvl]){
    HS.lvl++;HS.pts++;var e=heroOf(t);
    if(e){heroApply(e);e.hp=Math.min(e.maxhp,e.hp+e.maxhp*.25);ringFx(e.x,e.z,25,0xffd65a);}
    if(t===ME){heroSay(ME,'lvl',0,true);msg('★ '+hkit(ME).name+' dosáhl úrovně '+HS.lvl+'! Máš bod do stromu dovedností'+(HGL.indexOf(HS.lvl)>=0?' a novou výbavu':'')+' (K).',3500);auChime('ready');}
    if(!HUMAN[t])heroAISpend(t);
  }
}
function heroDied(e){
  var HS=HERO[e.team];HS.ent=null;HS.resp=25+6*HS.lvl;
  if(e.team===ME){heroSay(ME,'die',0,true);}
  if(e.team===ME)msg('✖ '+hkit(ME).name+' padl! Vrátí se u velitelství za '+Math.round(HS.resp)+' s.',4000);
  else if(visNow(e.x,e.z))msg('Nepřátelský velitel padl!',2500);
}
var RFXG=null;
function ringFx(x,z,R,col){
  if(!visNow(x,z))return;
  if(!RFXG){RFXG=new THREE.RingGeometry(.8,1,48);RFXG.userData.shared=true;}
  var m=new THREE.Mesh(RFXG,fxMat('rfx',function(){return new THREE.MeshBasicMaterial({color:col,transparent:true,opacity:.9,depthWrite:false,blending:THREE.AdditiveBlending,side:THREE.DoubleSide,forceSinglePass:true});}));m.material.color.setHex(col);m.material.opacity=.9;
  m.rotation.x=-Math.PI/2;m.position.set(x,H(x,z)+1.2,z);
  addFx(m,.7,function(o,p){var s=1+p*R;o.scale.set(s,s,s);o.material.opacity=.9*(1-p);});
}
function armK(en){return en.b?.6:(en.def.veh?.75:1);}
function heroBlast(t,x,z,R,dmg,src){
  for(var i=0;i<ents.length;i++){var en=ents[i];if(en.dead||en.team===t||en.def.air)continue;var d=Math.hypot(en.x-x,en.z-z)-en.r;if(d>R)continue;
    damage(en,dmg*(1-.5*Math.max(0,d)/R)*armK(en),src&&!src.dead?src:null);}
  if(BINFO&&dmg>=60)for(var j=0;j<BINFO.length;j++){var b=BINFO[j];if(b.dead)continue;if(Math.hypot(b.x-x,b.z-z)<R+b.r*.6)osmDamage(b,dmg*.5);}
  if(t===ME||visNow(x,z)){boom(x,z,1.5,Math.min(14,R*.6),0xffa040);shake=Math.max(shake,R>20?.6:.2);}
}
function abR(ab,r,k){var v=ab[k];return Array.isArray(v)?v[r-1]:v;}
function heroCast(t,i,x,z){
  var HS=HERO[t],e=heroOf(t),ab=hkit(t).ab[i],r=HS.rk[i];
  if(!e||r<1||HS.cd[i]>0)return false;
  if(ab.type==='ground'){var rg=abR(ab,r,'range');if(Math.hypot(x-e.x,z-e.z)>rg){if(t===ME){msg('Cíl je mimo dosah ('+rg+' m)',1500);auChime('deny');}return false;}}
  HS.cd[i]=abR(ab,r,'cd')*(1-gearFx(t).cdr);var R=abR(ab,r,'R'),dm=abR(ab,r,'dmg');
  if(ab.id==='gren'){HFX.push({t:.6,f:function(){heroBlast(t,x,z,R,dm,heroOf(t));}});if(t===ME||visNow(e.x,e.z))puff(e.x,H(e.x,e.z)+3,e.z,0xd0c0a0,1.5,.6,4);}
  else if(ab.id==='rally'){var k=abR(ab,r,'k'),du=abR(ab,r,'dur');ents.forEach(function(u){if(u.dead||u.team!==t||u.b)return;if(Math.hypot(u.x-e.x,u.z-e.z)<=R){u.buffT=time+du;u.buffK=k;}});ringFx(e.x,e.z,R,0x7cf0ff);if(t===ME)msg('Za mnou! Jednotky v okolí jsou posílené na '+du+' s.',1800);}
  else if(ab.id==='barr'){var n=abR(ab,r,'n');ringFx(x,z,R,0xff5a3a);for(var q=0;q<n;q++)(function(q){var a=SRND()*6.28,rr=Math.sqrt(SRND())*R,px=x+Math.cos(a)*rr,pz=z+Math.sin(a)*rr;HFX.push({t:2.5+q*.22,f:function(){heroBlast(t,px,pz,9,dm,heroOf(t));}});})(q);
    if(t===ME)msg('Dělostřelectvo pálí – dopad za 2,5 s.',1800);else if(ents.some(function(u){return !u.dead&&u.team===ME&&Math.hypot(u.x-x,u.z-z)<R+20;}))msg('⚠ Nepřátelské dělostřelectvo míří na naše jednotky!',2500);}
  else if(ab.id==='dash'){var f=nearestFree(Math.floor((x+HALF)/CS),Math.floor((z+HALF)/CS),6,walkC);if(f){x=f[0]*CS-HALF+CS/2;z=f[1]*CS-HALF+CS/2;}
    e.jump={sx:e.x,sz:e.z,tx:x,tz:z,p:0};e.path=null;e.goal=null;e.order=null;e.target=null;}
  else if(ab.id==='vortex'){var du2=abR(ab,r,'dur');ents.forEach(function(u){if(u.dead||u.team===t||u.b)return;if(Math.hypot(u.x-e.x,u.z-e.z)<=R){u.slowT=time+du2;u.weakT=time+du2;}});
    if(t===ME||visNow(e.x,e.z))for(var s=0;s<14;s++){var a2=Math.random()*6.28,r2=Math.random()*R;puff(e.x+Math.cos(a2)*r2,H(e.x,e.z)+2,e.z+Math.sin(a2)*r2,0xc9a46a,4,2.5,6);}
    ringFx(e.x,e.z,R,0xe0b070);if(t===ME)msg('Písečný vír oslabil nepřátele v okolí.',1600);}
  else if(ab.id==='worm'){ringFx(x,z,R,0xe0b070);HFX.push({t:3,f:function(){heroBlast(t,x,z,R,dm,heroOf(t));if(t===ME||visNow(x,z)){for(var s=0;s<20;s++){var a3=Math.random()*6.28,r3=Math.random()*R;puff(x+Math.cos(a3)*r3,H(x,z)+3,z+Math.sin(a3)*r3,0xb89060,6,3,14);}shake=Math.max(shake,1);}}});
    if(t===ME)msg('Červ se blíží – vyrazí za 3 s.',1800);else if(ents.some(function(u){return !u.dead&&u.team===ME&&Math.hypot(u.x-x,u.z-z)<R+20;}))msg('⚠ Země se chvěje – blíží se přivolaný červ!',2500);}
  if(t===ME){auCmd();heroSay(ME,'ab',i,true);}
  return true;
}
function heroLearn(t,i){if(t===ME)toggleTree(true);return false;}
function nodeState(t,id){var HS=HERO[t];if(HS.tree.indexOf(id)>=0)return 'own';var T=htree(t);for(var b=0;b<3;b++){var ks=T[b].k;for(var k=0;k<ks.length;k++)if(ks[k].id===id){if(k>0&&HS.tree.indexOf(ks[k-1].id)<0)return 'lock';if(HS.lvl<ks[k].L)return 'lvl';return HS.pts>0?'avail':'nopts';}}return 'lock';}
function treeLearn(t,id){
  var HS=HERO[t],st=nodeState(t,id),nd=tnode(t,id);if(!nd)return false;
  if(st!=='avail'){if(t===ME){msg(st==='own'?'Už naučeno.':(st==='lock'?'Nejdřív se nauč předchozí dovednost ve větvi.':(st==='lvl'?'Odemkne se na úrovni '+nd.L+'.':'Nemáš volný bod – získáš ho další úrovní.')),1800);auChime('deny');}return false;}
  HS.pts--;HS.tree.push(id);var e=heroOf(t);if(e)heroApply(e);else heroRecalc(t);
  if(t===ME){msg('★ '+nodeName(t,nd),1500);auChime('ready');}lastHC='';treeSig='';return true;
}
function gearTier(t){var HS=HERO[t];for(var k=0;k<3;k++)if(!HS.gear[k])return HS.lvl>=HGL[k]?k:-1;return -1;}
function heroGear(t,c){var k=gearTier(t);if(k<0)return false;var HS=HERO[t];HS.gear[k]=c;var e=heroOf(t);if(e)heroApply(e);else heroRecalc(t);if(t===ME){msg('Výbava: '+HGEAR[k][c-1].n,1800);auChime('ready');}lastHC='';treeSig='';return true;}
var AIPREF=['A1','B1','C1','A2','A3','A4','B2','C2','A5','B3','C3','B4','C4','B5','C5'];
function heroAISpend(t){
  var HS=HERO[t],guard=16;
  while(HS.pts>0&&guard--){var nx=AIPREF.filter(function(id){return nodeState(t,id)==='avail';})[0];if(!nx||!treeLearn(t,nx))break;}
  var k,g2=3;while((k=gearTier(t))>=0&&g2--)heroGear(t,1+Math.floor(SRND()*4));
}
function heroAI(t){
  var e=heroOf(t);if(!e)return;var HS=HERO[t],kit=hkit(t);
  var foes=ents.filter(function(u){return !u.dead&&u.team!==t&&!u.osm&&u.team!==NEUT&&!u.def.air&&Math.hypot(u.x-e.x,u.z-e.z)<520;});if(!foes.length)return;
  function bestSpot(rng,R){var bs=0,bp=null;foes.forEach(function(f){if(Math.hypot(f.x-e.x,f.z-e.z)>rng)return;var sc=0;foes.forEach(function(g){if(Math.hypot(g.x-f.x,g.z-f.z)<R)sc+=g.b?3:(g.hero?4:1);});if(sc>bs){bs=sc;bp=f;}});return [bs,bp];}
  for(var i=0;i<3;i++){var ab=kit.ab[i],r=HS.rk[i];if(r<1||HS.cd[i]>0)continue;
    if(ab.type==='ground'){var o=bestSpot(abR(ab,r,'range'),abR(ab,r,'R'));if(o[1]&&o[0]>=(i===2?4:2)){heroCast(t,i,o[1].x,o[1].z);return;}}
    else{var R=abR(ab,r,'R'),nf=foes.filter(function(f){return !f.b&&Math.hypot(f.x-e.x,f.z-e.z)<R;}).length;
      if(ab.id==='rally'){var na=ents.filter(function(u){return !u.dead&&u.team===t&&!u.b&&Math.hypot(u.x-e.x,u.z-e.z)<R;}).length;if(na>=3&&nf>=1){heroCast(t,i);return;}}
      else if(nf>=2){heroCast(t,i);return;}}
  }
}
function heroFrame(gdt){
  if(gdt<=0)return;
  for(var i=HFX.length-1;i>=0;i--){HFX[i].t-=gdt;if(HFX[i].t<=0){var f=HFX[i].f;HFX.splice(i,1);f();}}
  heroT-=gdt;var tick=heroT<=0;if(tick)heroT=.3;
  if(tick)ents.forEach(function(u){u.auraK=1;u.spdK=1;});
  for(var t=0;t<=NEN;t++){
    var HS=HERO[t];if(!HS)continue;
    for(var k=0;k<3;k++)if(HS.cd[k]>0)HS.cd[k]=Math.max(0,HS.cd[k]-gdt);
    var e=heroOf(t);
    if(e){
      heroXP(t,.5*gdt);
      var G=gearFx(t);
      if(time-(e.lastHit||-99)>6||G.med)e.hp=Math.min(e.maxhp,e.hp+e.maxhp*(G.med?.02:.01)*gdt);
      if(G.shield&&time-(e.lastHit||-99)>5)e.shield=Math.min(G.shield,(e.shield||0)+15*gdt);
      if(e.jump){var j=e.jump;j.p+=gdt/.45;var p=Math.min(1,j.p);e.x=j.sx+(j.tx-j.sx)*p;e.z=j.sz+(j.tz-j.sz)*p;e.alt=Math.sin(p*Math.PI)*18;
        if(p>=1){e.jump=null;e.alt=0;var ab=hkit(t).ab[0],r=Math.max(1,HS.rk[0]);heroBlast(t,e.x,e.z,abR(ab,r,'R'),abR(ab,r,'dmg'),e);}}
      if(tick){var AR=(60+G.auraR)*(G.aura2?1.5:1),AK=1+(.08+.02*HS.lvl+G.auraAdd)*(G.aura2?2:1);
        if(G.regenAura)e.hp=Math.min(e.maxhp,e.hp+G.regenAura*.3);
        ents.forEach(function(u){if(u.dead||u.team!==t||u.b||u===e)return;if(Math.hypot(u.x-e.x,u.z-e.z)<=AR){u.auraK=Math.max(u.auraK||1,AK);if(G.spdAura>1)u.spdK=G.spdAura;if(G.med&&!u.def.veh)u.hp=Math.min(u.maxhp,u.hp+2*.3*4);if(G.regenAura)u.hp=Math.min(u.maxhp,u.hp+G.regenAura*.3);}});}
    }else if(HS.rec&&HS.resp>0){
      HS.resp-=gdt;
      if(HS.resp<=0){var hq=ents.find(function(b){return !b.dead&&b.team===t&&b.type==='hq';});
        if(hq){var a=SRND()*6.28,q=findFree(hq.x+Math.cos(a)*(hq.r+8),hq.z+Math.sin(a)*(hq.r+8),3,60);spawn('hero',t,q[0],q[1]);if(t===ME){msg('★ '+hkit(ME).name+' je zpět u velitelství.',2500);heroSay(ME,'back',0,true);}}
        else HS.resp=5;}
    }
  }
  if(tick&&SRND()<.4)for(var t2=0;t2<=NEN;t2++)if(!HUMAN[t2])heroAI(t2);
}
function dmgOf(u){var m=u.def.dmg*(1+.12*(u.vet||0));if(!u.b&&!u.def.veh&&!u.def.air&&rsDry(u.team,'w'))m*=.8;if(u.buffT>time)m*=u.buffK||1;if(u.weakT>time)m*=.6;if(u.auraK)m*=u.auraK;if(u.team>=0&&u.team<3)m*=ZDK[u.team];return m;}
// ---------- cílení schopností ----------
function startHAim(i){
  var HS=HERO[ME],ab=hkit(ME).ab[i];cancelPlace();setCmd(null);cancelAim();hAim={i:i,R:abR(ab,HS.rk[i],'R'),rng:abR(ab,HS.rk[i],'range')};
  msg(ab.name+': klikni na cíl (dosah '+hAim.rng+' m). Esc / pravé tlačítko = zrušit.',3000);
}
function cancelHAim(){hAim=null;if(HAIMR)HAIMR.visible=false;}
function heroAimOk(x,z){var e=heroOf(ME);if(!e)return false;if(Math.hypot(x-e.x,z-e.z)>hAim.rng){msg('Cíl je mimo dosah ('+hAim.rng+' m)',1500);auChime('deny');return false;}return true;}
function hAimFrame(){
  if(!hAim){if(HAIMR)HAIMR.visible=false;return;}
  var e=heroOf(ME);if(!e||HERO[ME].cd[hAim.i]>0){cancelHAim();return;}
  if(!HAIMR){HAIMR=new THREE.Mesh(new THREE.RingGeometry(.92,1,48),new THREE.MeshBasicMaterial({color:0xffd65a,transparent:true,opacity:.9,side:THREE.DoubleSide,forceSinglePass:true,depthTest:false}));HAIMR.rotation.x=-Math.PI/2;HAIMR.renderOrder=6;scene.add(HAIMR);}
  var g=groundAt(mouse.x,mouse.y);HAIMR.visible=!!g;
  if(g){var ok=Math.hypot(g.x-e.x,g.z-e.z)<=hAim.rng;HAIMR.material.color.setHex(ok?0xffd65a:0xff5a3a);HAIMR.scale.set(hAim.R,hAim.R,hAim.R);HAIMR.position.set(g.x,H(g.x,g.z)+1.5,g.z);}
}
function heroAct(i){
  var HS=HERO[ME],ab=hkit(ME).ab[i];
  if(!heroOf(ME))return;
  if(HS.rk[i]<1){msg(ab.name+' se naučíš ve stromu dovedností (K).',1800);toggleTree(true);return;}
  if(HS.cd[i]>0){msg(ab.name+' se nabíjí ('+Math.ceil(HS.cd[i])+' s)',1200);auChime('deny');return;}
  if(ab.type==='ground')startHAim(i);else issueCmd({c:'hc',i:i});
}
function heroSelect(){var e=heroOf(ME);if(!e){var HS=HERO[ME];msg(HS.rec?'Velitel se vrátí za '+Math.ceil(HS.resp)+' s.':'Velitele naverbuješ ve velitelství.',1800);return;}
  if(selection.length===1&&selection[0]===e){cam.x=e.x;cam.z=e.z+30;}setSel([e]);}
// ---------- UI ----------
function heroUI(){
  var HS=HERO[ME],e=heroOf(ME),card=$('herocard');
  if(!HS.rec){if(card.style.display!=='none')card.style.display='none';return;}
  card.style.display='';
  if(lastPK!==FACT[ME]+ME){lastPK=FACT[ME]+ME;card.querySelector('.hci').innerHTML=portraitHTML(ME);}
  var K=hkit(ME),nxt=HS.lvl<10?HXP[HS.lvl]:HS.xp,prv=HXP[HS.lvl-1],xpP=HS.lvl<10?(HS.xp-prv)/(nxt-prv):1;
  var hpP=e?e.hp/e.maxhp:0,gt=gearTier(ME);
  $('hcX').style.width=Math.round(xpP*100)+'%';$('hcH').style.width=Math.round(hpP*100)+'%';
  var sig=K.name+HS.lvl+'|'+HS.pts+'|'+(gt>=0)+'|'+(e?1:Math.ceil(HS.resp));
  if(sig!==lastHC){lastHC=sig;
    $('hcN').textContent=K.name;$('hcL').textContent='Úroveň '+HS.lvl+(HS.lvl>=10?' (max)':'');
    $('hcS').textContent=!e?'Vrátí se za '+Math.ceil(HS.resp)+' s':((HS.pts?HS.pts+' bod'+(HS.pts>1&&HS.pts<5?'y':(HS.pts>4?'ů':''))+' do stromu (K)':'')+(gt>=0?(HS.pts?' · ':'')+'nová výbava':''));
    card.classList.toggle('dead',!e);card.classList.toggle('pts',HS.pts>0||gt>=0);
  }
  // tlačítka schopností
  var sel=selection.some(function(x){return x.hero&&x.team===ME&&!x.dead;});
  document.querySelectorAll('#actRow button').forEach(function(b){
    var id=b.dataset.id;if(!id)return;
    if(id.charAt(0)==='h'&&id.charAt(1)==='a'){var i=+id.charAt(2),ab=K.ab[i],r=HS.rk[i];
      b.style.display=sel?'':'none';if(!sel)return;
      var nmE=b.querySelector('.nm');if(nmE.textContent!==ab.name)nmE.textContent=ab.name;
      if(b.dataset.ic!==ab.ico){b.dataset.ic=ab.ico;b.querySelector('svg')&&(b.querySelector('svg').outerHTML=ico(ab.ico));}
      var cd=HS.cd[i],co=b.querySelector('.co'),txt=r<1?'strom':(cd>0?Math.ceil(cd)+' s':['Y','U','I'][i]);if(co.textContent!==txt)co.textContent=txt;
      b.disabled=false;b.classList.toggle('dim',r<1);
      var pip=b.querySelector('.pip');if(!pip){pip=document.createElement('span');pip.className='pip';b.appendChild(pip);}var ps='●●●'.slice(0,r)+'○○○'.slice(0,3-r);if(pip.textContent!==ps)pip.textContent=ps;
      b.title=ab.name+' – '+ab.desc+(r?' (úroveň '+r+'/3)':'');
    }
    if(id==='htree'){b.style.display=sel?'':'none';var pl2=b.querySelector('.plus'),need=HS.pts>0||gt>=0;if(need&&!pl2){pl2=document.createElement('span');pl2.className='plus';pl2.textContent='!';b.appendChild(pl2);}else if(!need&&pl2)pl2.remove();}
  });
  if(treeOn)treeRender();
}

// ---------- okno stromu dovedností ----------
function toggleTree(on){
  var HS=HERO[ME];if(on===undefined)on=!treeOn;
  if(on&&!HS.rec){msg('Nejdřív naverbuj velitele ve velitelství.',1800);return;}
  treeOn=on;$('htree').className=on?'on':'';treeSig='';if(on)treeRender();
}
function treeRender(){
  var HS=HERO[ME],t=ME,T=htree(ME),gt=gearTier(ME);
  var sig=ME+FACT[ME]+HS.lvl+'|'+HS.pts+'|'+HS.tree.join()+'|'+HS.gear.join();if(sig===treeSig)return;treeSig=sig;
  var h='<button class="tx">×</button><div class="thd"><div class="tpo">'+portraitHTML(ME)+'</div><div><b>'+hkit(ME).name+'</b><span>Úroveň '+HS.lvl+' · volné body: <em>'+HS.pts+'</em></span><small>Body získáš každou úrovní (max. 10). Všechno se naučit nedá – vyber si styl.</small></div></div><div class="tcols">';
  T.forEach(function(br){
    h+='<div class="tcol"><h3>'+br.n+'</h3>';
    br.k.forEach(function(nd){var st=nodeState(t,nd.id),nm=nodeName(t,nd);
      h+='<div class="tnd '+st+'" data-n="'+nd.id+'"><div class="tnh"><b>'+nm+'</b><span>'+(st==='own'?'✔':'úr. '+nd.L)+'</span></div><p>'+nodeDesc(t,nd)+'</p>'+(nd.ab!=null&&nd.ab===2?'<i>ultimátní</i>':'')+'</div>';});
    h+='</div>';});
  h+='</div><h3 class="tgh">Výbava</h3>';
  HGEAR.forEach(function(row,k){
    h+='<div class="tgr"><span>Úroveň '+HGL[k]+'</span>';
    row.forEach(function(G,c){var st=HS.gear[k]?(HS.gear[k]===c+1?'own':'off'):(k===gt?'avail':'lock');
      h+='<div class="tgi '+st+'" data-g="'+k+':'+(c+1)+'"><b>'+G.n+'</b><p>'+G.d+'</p></div>';});
    h+='</div>';});
  $('htree').querySelector('.tbox').innerHTML=h;
}
window.__ppLoaded.push('94-velitel');
