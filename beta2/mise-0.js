// Pražská poušť (beta): výuková mise „Výcvik“ (mimo dějství kampaně). Jen data pro stavebnici misí (MISD), formát jako mise-1.js.
// Pseudo-dějství act:9 (řazení na konec MISD) s prázdným ids: mise se načte do MISD (spustí ji tlačítko Výcvik v menu), ale v menu kampaně a v postupu (camp2Ids) není,
// takže nic neodemyká ani nezamyká. Úkoly čekají na akci hráče (žádný čas), nepřítel je slabý, bez podmínky prohry.
// Úkoly t:'have' (postav / vyrob) a t:'hero' (velitel se naučil dovednost / použil schopnost) jsou jen pro tuto misi, viz js/80-mise.js.
(function () {
'use strict';
(window.PP_MIS = window.PP_MIS || []).push({act:9,n:'Výcvik',ids:[],mis:[
 {id:'vycvik',n:'Výcvik',act:9,win:'klasik',nen:1,el:1,
  b:'Krátký výcvik pro nováčky (5 až 8 minut). Naučíš se <b>vybírat a posílat jednotky</b>, <b>bojovat</b>, <b>stavět a vyrábět</b>, hlídat <b>cukr, vodu a benzín</b> a použít <b>velitele</b>. Nikam nespěcháš, nepřítel je slabý a nic z kampaně se tím nezmění.',
  start:{foe:false,cr:300,water:150,fuel:150,hq:[-480,-1250,[]],
   rs:[{k:'w',x:-420,z:-1370,name:'Studna Modřany'},{k:'f',x:-250,z:-1400,name:'Sklad PHM Modřany'}],
   units:[['hero',0,-420,-1170,'velitel'],['soldier',0,-405,-1160],['soldier',0,-395,-1175],['soldier',0,-410,-1190],['rocket',0,-390,-1150],['harv',0,-500,-1200],
    ['soldier',1,-200,-1150,'n1',.5],['soldier',1,-185,-1140,'n1',.5],['soldier',1,-210,-1135,'n1',.5]]},
  obj:[
   {id:'o1',t:'reach',n:'Pohyb: klikni levým tlačítkem na vojáka, pak pravým na označené místo CÍL (dotyk: klepni na vojáka a pak na cíl)',x:-330,z:-1180,r:25},
   {id:'o2',t:'kill',n:'Boj: tažením myši vyber víc jednotek a pravým klikem na nepřítele zaútoč (Shift + pravé = útok na cestě; dotyk: Armáda). Znič tři nepřátele na východě',who:'n1',hid:1},
   {id:'o3',t:'have',n:'Stavba: nic nevybírej, dole klikni na Kasárna a pak na volnou zem u základny (dotyk: Stavět)',type:'barracks',hid:1},
   {id:'o4',t:'have',n:'Výroba: klikni na hotová Kasárna a dole vyber Zdravotníka',type:'medic',hid:1},
   {id:'o5',t:'hold',n:'Voda: pošli jednotky k modré kapce jižně od základny a chvíli tam vydrž, zdroj se zabírá stáním',x:-420,z:-1370,r:55,T:12,hid:1},
   {id:'o6',t:'have',n:'Voda: postav Čerpací stanici u modré kapky (dole Čerpací stanice, klik na zem)',type:'pump',hid:1},
   {id:'o7',t:'have',n:'Benzín: postav Palivový sklad, nejlépe u oranžového kanystru na jihovýchodě',type:'depot',hid:1},
   {id:'o8',t:'hero',st:'learn',n:'Velitel: vyber ho (klávesa P nebo klik), stiskni K a vyber první dovednost ve stromu',hid:1},
   {id:'o9',t:'hero',st:'cast',n:'Velitel: vyber ho, stiskni Y (nebo tlačítko schopnosti dole) a klikni na cíl v dosahu',hid:1},
   {id:'o10',t:'kill',n:'Závěr: odraž malý oddíl, který míří na základnu',who:'f1',hid:1}],
  trig:[
   {id:'t0',when:{t:'time',T:1},do:[{a:'radio',k:'start'}]},
   {id:'t1',when:{t:'objDone',id:'o1'},do:[{a:'obj',id:'o2'},{a:'radio',k:'o1'}]},
   {id:'t2',when:{t:'objDone',id:'o2'},do:[{a:'obj',id:'o3'},{a:'radio',k:'o2'},{a:'res',cr:150}]},
   {id:'t3',when:{t:'objDone',id:'o3'},do:[{a:'obj',id:'o4'},{a:'radio',k:'o3'},{a:'res',cr:100}]},
   {id:'t4',when:{t:'objDone',id:'o4'},do:[{a:'obj',id:'o5'},{a:'radio',k:'o4'}]},
   {id:'t5',when:{t:'objDone',id:'o5'},do:[{a:'obj',id:'o6'},{a:'radio',k:'o5'},{a:'res',cr:300}]},
   {id:'t6',when:{t:'objDone',id:'o6'},do:[{a:'obj',id:'o7'},{a:'radio',k:'o6'},{a:'res',cr:300}]},
   {id:'t7',when:{t:'objDone',id:'o7'},do:[{a:'obj',id:'o8'},{a:'radio',k:'o7'}]},
   {id:'t8',when:{t:'objDone',id:'o8'},do:[{a:'obj',id:'o9'},{a:'radio',k:'o8'}]},
   {id:'t9',when:{t:'objDone',id:'o9'},do:[{a:'obj',id:'o10'},{a:'radio',k:'o9'},
     {a:'spawn',units:[['soldier',1,-120,-1100,'f1',.6],['soldier',1,-105,-1090,'f1',.6],['soldier',1,-135,-1090,'f1',.6],['soldier',1,-110,-1070,'f1',.6],['rocket',1,-125,-1075,'f1',.6]]},{a:'amove',who:'f1',x:-480,z:-1250}]},
   {id:'t10',when:{t:'objDone',id:'o10'},do:[{a:'radio',k:'win'},{a:'win'}]}],
  radio:{start:'Vítej na výcviku, veliteli. Nikam nespěcháme. Nejdřív pohyb: vyber vojáka a pošli ho na označené místo.',
   o1:'Dobře. Na východě stojí tři slabí nepřátelé. Vyber víc jednotek najednou a zaútoč na ně.',
   o2:'Čistá práce. Teď stavba: kasárna ti dají pěchotu a stojí cukr. Štáb posílá další.',
   o3:'Kasárna stojí. Vyber je a vyrob zdravotníka, ten léčí zraněnou pěchotu.',
   o4:'Nahoře máš cukr (peníze, vozí ho sběrač), vodu a benzín. Ty dávají zdroje na mapě: zaber vodu u modré kapky.',
   o5:'Zdroj je tvůj. Čerpací stanice u něj čerpá naplno, jinde jen čtvrtinu. Štáb posílá cukr.',
   o6:'Bez vody je pěchota slabší, bez benzínu vozidla zpomalí. Postav sklad na benzín, štáb posílá cukr.',
   o7:'Benzín je zajištěný. Teď velitel: strom dovedností (K), máš jeden bod.',
   o8:'Dovednost máš. Použij ji: klávesa Y a klik na cíl. Pak se chvíli nabíjí.',
   o9:'Poslední zkouška: od východu míří na základnu malý oddíl. Odraž ho.',
   win:'Výcvik je hotový. Zvládáš pohyb, boj, stavbu, suroviny i velitele. V menu čeká kampaň.'},
  solve:[['amove','all',-330,-1180],['wait','obj','o1'],['amove','all',-200,-1140],['wait','obj','o2'],
   ['bd','barracks',-375,-1269],['wait','obj','o3'],['tr','medic'],['wait','obj','o4'],
   ['move','all',-420,-1370],['wait','obj','o5'],['bd','pump',-419,-1320],['wait','obj','o6'],['bd','depot',-300,-1399],['wait','obj','o7'],
   ['ht','A1'],['wait','obj','o8'],['hc',0],['wait','obj','o9'],['amove','all',-300,-1180],['wait','end']]}
]});
})();
