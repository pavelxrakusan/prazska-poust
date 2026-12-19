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
  solve:[['amove','all',-126,-11069],['wait','obj','dobyt']]},
 {id:'b2_ruzyne',n:'Letiště Ruzyně',act:8,win:'ruzyne',nen:1,el:1,zones:true,
  b:'Syndikát drží <b>Letiště Václava Havla</b>. Z Točné vás vysadili u jeho okraje bez základny, jen s výsadkáři a velitelem. <b>Obsaďte řídicí věž a oba terminály</b>, udržte zónu letiště, pak <b>ubraňte ranveje</b> proti silnému protiútoku Syndikátu, včetně jeho bitevních letounů (sestřelí je raketometníci a PVO vozy posil). <b>Odměna:</b> Letiště je vaše – v bitvě na Letišti Ruzyně a v kampani teď můžete stavět Leteckou základnu.',
  start:{base:false,foe:false,res2:false,cr:0,water:150,fuel:150,hero:[-10849,-13225],
   units:[['soldier',0,-10834,-13219],['soldier',0,-10861,-13214],['soldier',0,-10828,-13238],['soldier',0,-10871,-13228],['soldier',0,-10838,-13205],['soldier',0,-10859,-13244],['soldier',0,-10819,-13217],['rocket',0,-10876,-13206],['rocket',0,-10821,-13247],['rocket',0,-10844,-13192],['rocket',0,-10857,-13258],['medic',0,-10857,-13196],
    ['soldier',1,-11125,-13143,'straz'],['soldier',1,-11154,-13127,'straz'],['soldier',1,-11144,-13158,'straz'],['rocket',1,-11119,-13153,'straz'],['soldier',1,-11083,-13325,'straz'],['soldier',1,-11112,-13309,'straz'],['soldier',1,-11102,-13341,'straz'],['soldier',1,-11088,-13310,'straz'],['rocket',1,-11070,-13321,'straz'],['soldier',1,-11178,-13045,'straz'],['soldier',1,-11207,-13029,'straz'],['soldier',1,-11197,-13061,'straz'],['rocket',1,-11217,-13048,'straz']]},
  obj:[
   {id:'vez',t:'hold',n:'Obsaď řídicí věž',x:-11143,z:-13140,r:60,T:10},
   {id:'t1',t:'hold',n:'Obsaď Terminál 1',x:-11101,z:-13323,r:90,T:10},
   {id:'t2',t:'hold',n:'Obsaď Terminál 2',x:-11196,z:-13043,r:90,T:10},
   {id:'dobyt',t:'zone',n:'Udrž zónu letiště 20 s',z:'ruzyne',T:20,hid:true},
   {id:'ranv',t:'hold',n:'Ubraň ranveje před protiútokem (60 s)',x:-12651,z:-13310,r:130,T:60,hid:true}],
  trig:[
   {id:'t0',when:{t:'time',T:1},do:[{a:'radio',k:'start'}]},
   {id:'t1',when:{t:'all',w:[{t:'objDone',id:'vez'},{t:'objDone',id:'t1'},{t:'objDone',id:'t2'}]},do:[{a:'obj',id:'dobyt'},{a:'radio',k:'veze'}]},
   {id:'t2',when:{t:'objDone',id:'dobyt'},do:[{a:'obj',id:'ranv'},
    {a:'spawn',units:[['aav',0,-11109,-13115,'garn'],['aav',0,-11126,-13289,'garn'],['soldier',0,-11136,-13161,'garn'],['soldier',0,-11128,-13163,'garn'],['soldier',0,-11120,-13164,'garn'],['soldier',0,-11183,-13024,'garn'],['soldier',0,-11175,-13026,'garn'],['soldier',0,-11167,-13027,'garn']]},
    {a:'spawn',units:[['soldier',1,-13727,-13217,'vlna'],['soldier',1,-13717,-13218,'vlna'],['soldier',1,-13707,-13220,'vlna'],['soldier',1,-13697,-13221,'vlna'],['soldier',1,-13687,-13222,'vlna'],['soldier',1,-13677,-13224,'vlna'],['soldier',1,-13687,-13224,'vlna'],['soldier',1,-13697,-13224,'vlna'],['rocket',1,-13734,-13198,'vlna'],['rocket',1,-13738,-13194,'vlna'],['rocket',1,-13743,-13199,'vlna'],['tank',1,-13759,-13232,'vlna'],
     ['strike',1,-14257,-13394,'letoun'],['strike',1,-14253,-13366,'letoun'],['strike',1,-14447,-13307,'letoun3'],['strike',1,-14443,-13280,'letoun3']]},
    {a:'amove',who:'vlna',x:-12651,z:-13310},{a:'amove',who:'letoun',x:-12651,z:-13310},{a:'amove',who:'letoun3',x:-12651,z:-13310},{a:'radio',k:'proti'}]},
   {id:'t3',when:{t:'all',w:[{t:'objDone',id:'dobyt'},{t:'area',x:-12651,z:-13310,r:260}]},do:[{a:'spawn',units:[['soldier',1,-13464,-13504,'vlna2'],['soldier',1,-13454,-13506,'vlna2'],['soldier',1,-13445,-13507,'vlna2'],['rocket',1,-13487,-13521,'vlna2']]},{a:'amove',who:'vlna2',x:-12651,z:-13310},{a:'radio',k:'nalet'}]},
   {id:'t5',when:{t:'all',w:[{t:'objDone',id:'dobyt'},{t:'zthr',z:'ruzyne'}]},do:[{a:'radio',k:'zhroz'}]},
   {id:'t6',when:{t:'all',w:[{t:'objDone',id:'dobyt'},{t:'zlost',z:'ruzyne'}]},do:[{a:'radio',k:'ztrata'}]},
   {id:'t4',when:{t:'objDone',id:'ranv'},do:[{a:'radio',k:'vyhra'},{a:'win'}]}],
  radio:{start:'Tady velení. Vysadili jsme vás u Ruzyně. Nejdřív řídicí věž a oba terminály, Syndikát tam má stráže.',
   veze:'Věž i terminály jsou naše. Udržte zónu letiště, Syndikát to nenechá jen tak. Posily s PVO vozy zaujmou terminály.',
   proti:'Syndikát útočí od západu na ranveje, s ním jdou čtyři bitevní letouny! Raketometníci a PVO vozy je dokážou sestřelit.',
   nalet:'Další pěchota Syndikátu s raketometem míří na ranveje. Držte je!',
   zhroz:'Pozor, nepřítel vstoupil do zóny letiště! Pošlete posily k terminálům.',
   ztrata:'Zónu letiště jsme ztratili! Syndikát se zase vrací do budov. Znovu obsaďte věž a terminály.',
   vyhra:'Letiště je vaše – v bitvě na Letišti Ruzyně a v kampani teď můžete stavět Leteckou základnu.'},
  solve:[['amove','all',-11143,-13140],['wait','obj','vez'],['amove','all',-11101,-13323],['wait','obj','t1'],['amove','all',-11196,-13043],['wait','obj','t2'],['wait','obj','dobyt'],['amove','all',-12651,-13310],['wait','obj','ranv']]}
);
})();
