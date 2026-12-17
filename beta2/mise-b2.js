// Pražská poušť (beta2): mise jen pro beta2 (zóny dominant, beta2/js/37-zony.js). Jen data pro stavebnici misí, formát jako mise-1.js.
// Nejde do window.PP_MIS (MISD a menu kampaně sdílené s kořenovou hrou), ale do window.PP_MISB2: hra je po kontrole (misCheck) vloží do MISX.
// Spouští je tlačítko v Rychlé bitvě (#zmis) nebo #boot {mis2:id}. Souřadnice jsou v souřadnicích celé staré mapy (převod LEGX, 36-mapa2),
// zóny se ale hledají podle id z beta2/data/strategy/landmarks_zones.json. Úkol t:'zone' {z: id dominanty, T: s držení} je jen v beta2.
(function () {
'use strict';
(window.PP_MISB2 = window.PP_MISB2 || []).push(
 {id:'b2_staromak',n:'Staroměstské náměstí',act:8,win:'stmesto',nen:1,el:1,zones:true,
  b:'Syndikát drží <b>Staroměstské náměstí</b> s radnicí a Týnem. Kdo drží náměstí, drží obchod celého centra. Přijdeš od Můstku s malým oddílem: <b>obsaď zónu dominanty</b> (jednotky uvnitř kruhu, nikdo cizí) a <b>udrž ji 3 minuty</b>. Syndikát pošle posily od Rudolfina.',
  start:{base:false,foe:false,res2:false,cr:0,water:150,fuel:150,
   units:[['tank',0,212,-10684],['tank',0,224,-10692],['scout',0,200,-10676],
    ['soldier',0,190,-10700],['soldier',0,198,-10708],['soldier',0,206,-10716],['soldier',0,214,-10724],['soldier',0,182,-10692],['soldier',0,174,-10684],
    ['rocket',0,222,-10712],['rocket',0,230,-10720],['medic',0,186,-10716],
    ['soldier',1,-126,-11069,'straz'],['soldier',1,-112,-11060,'straz'],['soldier',1,-140,-11078,'straz'],['rocket',1,-120,-11082,'straz'],
    ['soldier',1,-175,-11015,'straz'],['soldier',1,1,-11097,'straz']]},
  obj:[
   {id:'dobyt',t:'zone',n:'Dobyj Staroměstské náměstí a drž ho 3 minuty',z:'staromestske_namesti',T:180},
   {id:'straz',t:'kill',n:'Vedlejší: vyžeň stráž Syndikátu z náměstí',who:'straz',side:1}],
  trig:[
   {id:'t0',when:{t:'time',T:1},do:[{a:'radio',k:'start'}]},
   {id:'t1',when:{t:'time',T:150},do:[{a:'spawn',units:[['soldier',1,-533,-11325,'vlna'],['soldier',1,-521,-11315,'vlna'],['soldier',1,-545,-11335,'vlna'],['rocket',1,-530,-11340,'vlna']]},
    {a:'amove',who:'vlna',x:-126,z:-11069},{a:'radio',k:'vlna'}]},
   {id:'t2',when:{t:'objDone',id:'dobyt'},do:[{a:'radio',k:'vyhra'},{a:'win'}]}],
  radio:{start:'Tady velení. Staroměstské náměstí drží Syndikát. Obsaďte ho a vydržte tři minuty, orloj vám bude odpočítávat.',
   vlna:'Posily Syndikátu jdou od Rudolfina k náměstí. Držte pozice!',
   vyhra:'Náměstí je naše. Obchod centra teď poslouchá Pražský odboj.'},
  solve:[['amove','all',-126,-11069],['wait','obj','dobyt']]}
);
})();
