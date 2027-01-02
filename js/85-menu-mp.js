'use strict';
// Pražská poušť (beta) – jádro hry, část 85-menu-mp: vzkazy, nastavení, hlavní menu, multiplayer 1v1, pevný krok simulace (frame).
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
var DAILY={arm:false,run:false,day:'',p:null,rows:null,rank:null,err:'',busy:false,sub:null,share:'',bootUsed:false},WEEKLY={arm:false,run:false,ws:'',p:null,rows:null,rank:null,err:'',busy:false,sub:null,share:'',bootUsed:false};   // týdenní výzva (blok „TÝDENNÍ VÝZVA“), stejný tvar jako DAILY
// denní bitva (blok „denní bitva“ níž): arm = start čeká na newGame, run = běží denní bitva
// ---------- vzkazy (jednoduché fórum) ----------
var FORUM={rows:null,err:'',reply:null,busy:false,kind:'pripominka',mod:false,modU:null},FKIND={pripominka:'Připomínka',chyba:'Chyba',napad:'Nápad',jine:'Jiné'};
function fAgo(ts){var d=(Date.now()-new Date(ts).getTime())/1000;if(d<60)return 'teď';if(d<3600)return 'před '+Math.floor(d/60)+' min';if(d<86400)return 'před '+Math.floor(d/3600)+' h';var D=new Date(ts);return D.getDate()+'. '+(D.getMonth()+1)+'. '+D.getFullYear();}
function forumLoad(){FORUM.err='';forumMod();sbReq('/rest/v1/messages?select=id,user_id,nick,kind,body,reply_to,created_at,mod&order=created_at.desc&limit=150').then(function(r){FORUM.rows=r||[];if(MTAB==='forum')renderForum();}).catch(function(e){FORUM.err=/Failed to fetch|NetworkError|Load failed/i.test(e.message)?'Vzkazy se teď nedají načíst – server neodpovídá (nebo chybí internet). Zkus to později.':czErr(e.message);FORUM.rows=FORUM.rows||[];if(MTAB==='forum')renderForum();});}
// moderátor (autor hry, tabulka moderators): smí mazat cizí vzkazy; server to hlídá RLS, tady jen ukazujeme tlačítko
function forumMod(){var u=SB.s?SB.s.uid:null;if(u===FORUM.modU)return;FORUM.modU=u;FORUM.mod=false;if(!u)return;
  sbFresh().then(function(){return sbReq('/rest/v1/rpc/is_moderator',{m:'POST',auth:true,body:{}});}).then(function(r){FORUM.mod=r===true;if(FORUM.mod&&MTAB==='forum'&&FORUM.rows)renderForum();}).catch(function(){FORUM.mod=false;FORUM.modU=null;});}
function fMsg(m,isRep){var mine=SB.s&&(m.user_id===SB.s.uid||FORUM.mod);
  return '<div class="fm'+(isRep?' rep':'')+'"><div class="fmh"><b>'+esc(m.nick)+'</b>'+(m.mod===true?'<span class="fk mod">autor hry</span>':'')+(isRep?'':'<span class="fk k-'+esc(m.kind)+'">'+esc(FKIND[m.kind])+'</span>')+'<span class="ft">'+fAgo(m.created_at)+'</span>'+(mine?'<button class="lnk" data-fdel="'+esc(m.id)+'">smazat</button>':'')+'</div><p>'+esc(m.body).replace(/\n/g,'<br>')+'</p>'+(isRep?'':'<button class="lnk" data-frep="'+esc(m.id)+'">Odpovědět</button>')+'</div>';}
function renderForum(){
  var h='';
  if(SB.s){var rp=FORUM.reply&&FORUM.rows?FORUM.rows.find(function(r){return r.id===FORUM.reply;}):null;
    h+='<div class="fform">'+(rp?'<div class="frto">Odpověď pro <b>'+esc(rp.nick)+'</b> <button class="lnk" data-frep="0">zrušit</button></div>':'<div class="fkinds">'+Object.keys(FKIND).map(function(k){return '<button class="tb'+(FORUM.kind===k?' on':'')+'" data-fkind="'+k+'">'+FKIND[k]+'</button>';}).join('')+'</div>')+
    '<textarea id="ftext" maxlength="1500" rows="3" placeholder="'+(rp?'Tvoje odpověď…':'Co tě napadlo, co nefunguje, co by se hodilo…')+'"></textarea><div class="fsend"><span>Píšeš jako <b>'+esc(SB.s.nick||'Hráč')+'</b></span><button class="tb on" id="fpost">Odeslat</button></div><div class="ainf" id="finf"></div></div>';}
  else h+='<div class="acct" id="acct">'+acctHTML()+'</div><p class="note">Číst může každý, psát po přihlášení. Účet je stejný jako pro kampaň.</p>';
  if(FORUM.rows===null){h+='<p class="note">Načítám vzkazy…</p>';forumLoad();}
  else{
    if(FORUM.err)h+='<p class="note">'+esc(FORUM.err)+'</p>';
    h+='<div class="flist" data-scroll>';
    var top=FORUM.rows.filter(function(r){return !r.reply_to;});
    if(!top.length&&!FORUM.err)h+='<p class="note">Zatím tu nic není. Napiš první vzkaz.</p>';
    top.forEach(function(m){h+=fMsg(m,false);FORUM.rows.filter(function(r){return r.reply_to===m.id;}).reverse().forEach(function(r){h+=fMsg(r,true);});});
    h+='</div>';
  }
  $('mb').innerHTML=h;
}
function forumPost(){
  if(FORUM.busy||!SB.s)return;var t=($('ftext').value||'').trim();if(t.length<2){$('finf').textContent='Napiš aspoň pár slov.';return;}
  FORUM.busy=true;$('finf').textContent='Odesílám…';
  sbFresh().then(function(){return sbReq('/rest/v1/messages',{m:'POST',auth:true,h:{Prefer:'return=minimal'},body:{nick:(SB.s.nick||'Hráč').slice(0,24),kind:FORUM.kind,body:t.slice(0,1500),reply_to:FORUM.reply||null}});})
  .then(function(){FORUM.busy=false;FORUM.reply=null;forumLoad();}).catch(function(e){FORUM.busy=false;var m=/rate_limit/.test(e.message)?'Moc vzkazů za sebou, zkus to za pár minut.':/nick_reserved/.test(e.message)?'Tahle přezdívka je vyhrazená, zvol si jinou.':czErr(e.message);if($('finf'))$('finf').textContent=m;});
}
$('mb').addEventListener('click',function(ev){var b=ev.target.closest('button');if(!b||MTAB!=='forum')return;
  if(b.dataset.fkind){FORUM.kind=b.dataset.fkind;b.parentNode.querySelectorAll('.tb').forEach(function(x){x.classList.toggle('on',x===b);});return;}
  if(b.dataset.frep!=null){var keep=$('ftext')?$('ftext').value:'';FORUM.reply=+b.dataset.frep||null;renderForum();if($('ftext')){$('ftext').value=keep;$('ftext').focus();}if(!SB.s&&$('amail'))$('amail').focus();return;}
  if(b.dataset.fdel){if(!b.dataset.ok){b.dataset.ok=1;b.textContent='opravdu smazat?';return;}sbFresh().then(function(){return sbReq('/rest/v1/messages?id=eq.'+b.dataset.fdel,{m:'DELETE',auth:true});}).then(forumLoad).catch(function(e){FORUM.err=czErr(e.message);renderForum();});return;}
  if(b.id==='fpost'){forumPost();return;}
});
// ---------- nastavení: hlasitost a přepínače ----------
var VOLS=[['m','Celkem'],['s','Efekty'],['mu','Hudba'],['v','Hlas velitele']];
function volHTML(){return VOLS.map(function(q){var v=Math.round(AU.vol[q[0]]*100);return '<label class="vrow"><span>'+q[1]+'</span><input type="range" min="0" max="100" step="5" value="'+v+'" data-vol="'+q[0]+'"><b>'+v+'</b></label>';}).join('');}
var QNAMES=[['auto','Automaticky'],['low','Nízká'],['mid','Střední'],['high','Vysoká']];
function qualHTML(){
  return '<section class="sg"><h3>Grafika</h3><div class="sgb"><label id="qlab">Kvalita</label><div class="seg" role="group" aria-labelledby="qlab">'+QNAMES.map(function(q){return '<button class="tb'+(q[0]===QSET?' on':'')+'" data-q="'+q[0]+'" aria-pressed="'+(q[0]===QSET)+'">'+esc(q[1])+'</button>';}).join('')+'</div><p class="hint" id="qnote">Teď běží: '+esc((QNAMES.filter(function(q){return q[0]===Q;})[0]||QNAMES[0])[1].toLowerCase())+'. Změna se projeví po novém načtení stránky.</p></div></section>';
}
function swHTML(id,txt,on,attr){return '<button type="button" class="sw'+(on?' on':'')+'" role="switch" aria-checked="'+(on?'true':'false')+'" '+attr+'="'+id+'"><span>'+esc(txt)+'</span><i></i></button>';}
function setHTML(){
  var T=[['sndbtn','Zvukové efekty'],['musbtn','Hudba'],['voicebtn','Hlas velitele'],['shbtn','Stíny'],['fxbtn','Vizuální efekty'],['edgebtn','Posun myší u okraje']];
  return '<section class="sg"><h3>Zvuk</h3><div class="sgb vols">'+volHTML()+'</div></section>'+qualHTML()+
    '<section class="sg"><h3>Přepínače</h3><div class="sgb swl">'+T.map(function(q){var b=$(q[0]);return swHTML(q[0],q[1],!!(b&&/\bon\b/.test(b.className)),'data-tog');}).join('')+swHTML('1','Natáčet minimapu podle kamery',!!MINIROT,'data-minirot')+'</div></section>'+
    '<p class="note">Hlas velitele používá české hlasy prohlížeče. Když chybí mužský hlas, velitel mluví přes vysílačku. Mužský hlas Antonín má například prohlížeč Microsoft Edge.</p>';
}
document.addEventListener('input',function(ev){var r=ev.target;if(!r.dataset||!r.dataset.vol)return;var v=+r.value/100;auSetVol(r.dataset.vol,v);document.querySelectorAll('input[data-vol="'+r.dataset.vol+'"]').forEach(function(q){if(q!==r)q.value=r.value;var b=q.parentNode.querySelector('b');if(b)b.textContent=r.value;});});
document.addEventListener('change',function(ev){var r=ev.target;if(r.dataset&&r.dataset.vol){auInit();if(r.dataset.vol==='s'||r.dataset.vol==='m')auChime('ready');}});
$('optvol').innerHTML=volHTML();
// ---------- vrstevnice v pozadí menu (jednou, stylizované) ----------
// Skutečný výškopis DMR 5G tu zatím není: menu se ukáže dřív než terén (načítá se po mapě) a vrstevnice jsou motiv načítací obrazovky. Proto deterministické pole
// (hladký šum + údolí vlnící se jako Vltava), žádné Math.random ani SRND, vždy stejný obrázek. Kreslí se jednou na #mcont; odkrytí zleva řeší CSS (mreveal).
function mcHash(i,j){var h=(i*374761393+j*668265263)|0;h=Math.imul(h^(h>>>13),1274126177);return ((h^(h>>>16))>>>0)/4294967295;}
function mcVal(x,y){var i=Math.floor(x),j=Math.floor(y),fx=x-i,fy=y-j;fx=fx*fx*(3-2*fx);fy=fy*fy*(3-2*fy);
  var a=mcHash(i,j),b=mcHash(i+1,j),c=mcHash(i,j+1),d=mcHash(i+1,j+1);return (a*(1-fx)+b*fx)*(1-fy)+(c*(1-fx)+d*fx)*fy;}
function mcRiver(v){return .6+.12*Math.sin(v*5.4+.6)+.05*Math.sin(v*12.7+2.1);}   // osa údolí (podíl šířky) ve výšce v (0 nahoře, 1 dole)
function mcField(u,v){
  var n=mcVal(u*3.2+1.7,v*1.9+.3)*.55+mcVal(u*7+9.1,v*4.2+2.2)*.28+mcVal(u*15+4.4,v*8.5+7.7)*.12+mcVal(u*31,v*17)*.05;
  var d=(u-mcRiver(v))*1.78,s=Math.min(1,Math.abs(d)/.45);
  return n*.7+s*s*.34-Math.exp(-d*d/.011)*.26;
}
function mcDraw(){
  var cv=document.getElementById('mcont');if(!cv||!cv.getContext||cv.dataset.d)return;cv.dataset.d='1';
  var g=cv.getContext('2d');if(!g)return;
  var W=cv.width,Hh=cv.height,NX=200,NY=113,f=new Float32Array((NX+1)*(NY+1)),mn=1e9,mx=-1e9,i,j,t,k,px=[0,0,0,0],py=[0,0,0,0];
  for(j=0;j<=NY;j++)for(i=0;i<=NX;i++){var v=mcField(i/NX,j/NY);f[j*(NX+1)+i]=v;if(v<mn)mn=v;if(v>mx)mx=v;}
  var NL=24,sx=W/NX,sy=Hh/NY,lw=W/1600;g.lineCap='round';g.lineJoin='round';
  g.strokeStyle='rgba(111,179,165,.16)';g.lineWidth=7*lw;g.beginPath();   // údolí řeky jako široká stopa
  for(j=0;j<=60;j++){var rv=j/60;if(j)g.lineTo(mcRiver(rv)*W,rv*Hh);else g.moveTo(mcRiver(rv)*W,0);}
  g.stroke();
  for(var L=1;L<NL;L++){
    var lv=mn+(mx-mn)*L/NL,idx=L%5===0;g.beginPath();
    for(j=0;j<NY;j++)for(i=0;i<NX;i++){
      k=j*(NX+1)+i;var a=f[k]-lv,b=f[k+1]-lv,c=f[k+NX+2]-lv,d=f[k+NX+1]-lv,n=0;
      if((a>0)!==(b>0)){t=a/(a-b);px[n]=i+t;py[n]=j;n++;}
      if((b>0)!==(c>0)){t=b/(b-c);px[n]=i+1;py[n]=j+t;n++;}
      if((d>0)!==(c>0)){t=d/(d-c);px[n]=i+t;py[n]=j+1;n++;}
      if((a>0)!==(d>0)){t=a/(a-d);px[n]=i;py[n]=j+t;n++;}
      if(n===2){g.moveTo(px[0]*sx,py[0]*sy);g.lineTo(px[1]*sx,py[1]*sy);}
      else if(n===4){g.moveTo(px[0]*sx,py[0]*sy);g.lineTo(px[1]*sx,py[1]*sy);g.moveTo(px[2]*sx,py[2]*sy);g.lineTo(px[3]*sx,py[3]*sy);}
    }
    g.strokeStyle=idx?'rgba(111,179,165,.62)':'rgba(233,221,198,.2)';g.lineWidth=(idx?1.7:1)*lw;g.stroke();
  }
}
mcDraw();
// ================= HLAVNÍ MENU =================
function homeHTML(){
  var h='<p class="lead">Vltava se scvrkla a z Prahy zbyl vyprahlý písek. Jediné, co tu má cenu, je <b>cukr</b>, a o ten se bojuje v celém městě: o dominanty, o mosty přes nízkou řeku, o letiště Ruzyně. Syndikát chce Prahu celou. A pod zemí se budí obří červ.</p>';
  h+='<div class="tiles"><div class="tile"><b>1 : 1</b><span>skutečné domy, ulice a výškopis celé Prahy</span></div><div class="tile"><b>57</b><span>městských částí, dominanty, mosty a letiště Ruzyně</span></div><div class="tile"><b>Velitel</b><span>hrdina se stromem dovedností, výbavou a vlastním hlasem</span></div></div>';
  h+='<div class="ctas">';
  var vyn=misDef('vycvik')&&vycvikNew();   // nový hráč: Výcvik je první a zvýrazněný („Začni tady“), kampaň hned za ním
  if(vyn)h+=vycvikBtn(true);
  if(CAMP2){h+=camp2NextBtn(!vyn)||'<button class="cta'+(vyn?'':' pri')+'" data-t="camp">Kampaň dokončena<small>zahraj si mise znovu</small></button>';}
  else h+='<button class="cta'+(vyn?'':' pri')+'" data-t="camp">Začít kampaň<small>'+(vyn?'až budeš chtít':'doporučeno pro začátek')+'</small></button>';
  if(misDef('vycvik')&&!vyn)h+=vycvikBtn(false);
  h+='<button class="cta" data-t="skirm">Rychlá bitva<small>výsek 4 × 4 km kdekoli v Praze</small></button></div>';
  h+='<p class="mcopy">© 2026 <a href="https://www.airepublic.cz/" target="_blank" rel="noopener">Pavel X. Rakušan</a> · mapa © OpenStreetMap, výškopis a ortofoto © ČÚZK, výšky budov, střechy v centru (data base © IPR Praha, 3D model budov) a záplavová území © IPR Praha (CC BY 4.0) · hlas: Pocket TTS Czech (vvolhejn), data ParCzech4Speech, ÚFAL UK (CC BY 4.0) · modely: Quaternius, kazuma (CC0); <a href="https://poly.pizza/m/DNbUoMtG3H" target="_blank" rel="noopener">Drone</a> © NateGazzard (<a href="https://creativecommons.org/licenses/by/3.0/" target="_blank" rel="noopener">CC BY 3.0</a>) · <a href="https://github.com/pavelxrakusan/prazska-poust/blob/main/assets/LICENSES.md" target="_blank" rel="noopener">licence</a></p>';
  return h;
}
var HPAGE=0;   // stránka Jak hrát v menu
function helpHTML(){
  var km=Math.round(HALF/500),ns=SEEDS?SEEDS.length:14,nd=NEEDS;
  var B={};
  B['Cíl']='<div class="hb"><h3>Cíl</h3><p>Znič nepřátelské velitelství, nebo drž aspoň <b>'+nd+' z '+ns+'</b> sektorů po dobu 3 minut. V kampani má každá mise vlastní cíl.</p></div>';
  B['Ekonomika']='<div class="hb"><h3>Ekonomika</h3><p>Sběrače vozí <b>cukr</b> z polí. Elektrárna napájí budovy, Ubikace a Kasárna zvedají limit jednotek. Každý sektor přidává příjem a dohled.</p></div>';
  B['Sektory a výsek']='<div class="hb"><h3>Sektory a výsek</h3><p>Bitva se hraje ve výseku '+km+' × '+km+' km kdekoli v Praze (57 městských částí) a ten je rozdělený na '+ns+' sektorů s vlajkou. Postav k vlajce jednotky a zabereš ji. Stavět můžeš v celém svém sektoru.</p></div>';
  B['Dominanty']='<div class="hb"><h3>Dominanty</h3><p>Kolem dominant (Pražský hrad, Staroměstské náměstí, Vyšehrad, letiště Ruzyně a další) jsou zóny. Dobyješ je pozemními jednotkami: čím víc jich v zóně stojí, tím rychleji, a když tam jsou i nepřátelé, zóna stojí. Držitel dostává prestiž a bonus podle místa, třeba <b>radar</b> (celý výsek bez mlhy), <b>výšinu</b> (delší dostřel a výhled), <b>obchod</b> (cukr navíc), <b>pevnost</b> (menší poškození) nebo rychlejší výrobu. Kdo památku zničí, prestiž ztratí.</p></div>';
  B['Vltava a mosty']='<div class="hb"><h3>Vltava a mosty</h3><p>Řeka je nízká, ale přechody přes ni jsou úzká místa. Most zničí jen výbušné zbraně a nálož pěchoty a zničený most přechod uzavře. Mostovku hlídej a zvaž, jestli ji nechceš sám vyhodit.</p></div>';
  B['Metro']='<div class="hb"><h3>Metro</h3><p>V centru Prahy jsou vstupy do metra (ikona M, klávesa <kbd>`</kbd> vlevo od 1, na české klávesnici <kbd>;</kbd>, ukáže tunely a stanice). Pěchota vstoupí na jednom vstupu (<kbd>R</kbd> Metrem), zmizí a vynoří se u jiného, jízdní doba je z jízdního řádu PID. <kbd>V</kbd> vstup zaminuje: první nepřítel, který jím projde, utrpí těžké ztráty. Vstup, u kterého stojí jen nepřítel, je <b>zablokovaný</b> a vlak cestující vyloží jinde.</p></div>';
  B['Budovy a posádky']='<div class="hb"><h3>Budovy a posádky</h3><p>Pěchota obsadí budovu, střílí z oken a má kryt podle konstrukce. Nemocnice léčí. Když budovu zasáhne dělostřelectvo, posádka ji vyklidí nebo se s ní zřítí.</p></div>';
  B['Voda a benzín']='<div class="hb"><h3>Voda a benzín</h3><p>Na mapě jsou zdroje vody (modrá kapka) a benzínu (oranžový kanystr). Zaber je jednotkami jako sektory a postav k nim <b>Čerpací stanici</b> nebo <b>Palivový sklad</b>: v kruhu drženého zdroje jedou naplno, jinde jen jako nouzová studna (čtvrtina). Bez benzínu vozidla zpomalí a nejdou vyrábět, bez vody je pěchota pomalejší a slabší. Platí to i pro nepřítele.</p></div>';
  B['Letiště Točná a Ruzyně']='<div class="hb"><h3>Letiště Točná a Ruzyně</h3><p>Kdo drží sektor Točné, postaví Heliport a vyrábí bitevní vrtulníky. Na letišti Ruzyně se navíc staví letecká základna: bitevní letoun, těžký vrtulník a průzkumný letoun. Proti nim pomůže PVO a raketometníci.</p></div>';
  B['Velitel']='<div class="hb"><h3>Velitel</h3><p>Naverbuj ho ve velitelství. Sbírá zkušenosti, na každé úrovni dostane bod do stromu dovedností (<kbd>K</kbd>) a na úrovních 3, 6 a 9 výbavu.</p></div>';
  B['Hra pro dva']='<div class="hb"><h3>Hra pro dva</h3><p>V menu <b>Hra pro dva</b> založ hru a pošli soupeři odkaz. Až se připojí, spusť ji. Hrajete 1 proti 1 na stejné mapě, mezerník pozastaví hru pro oba (nejvýš 3× za hru). Odchod soupeře znamená tvoje vítězství.</p></div>';
  B['Podpora a speciální jednotky']='<div class="hb"><h3>Podpora a speciální jednotky</h3><p><b>Opravář</b> (Továrna) opravuje vozidla, <b>Zdravotník</b> (Kasárna) léčí pěchotu a <b>Ženista</b> opravuje budovy: pravé tlačítko na vlastní poškozený cíl (zelený kurzor), jinak pomáhají sami v okolí. <b>Transportér</b> uveze 5 pěšáků (<kbd>B</kbd> nastoupit, <kbd>V</kbd> vystoupit). <b>Odstřelovač</b> (s Radarem) kosí pěchotu na 260 m.</p></div>';
  B['Výzvy']='<div class="hb"><h3>Výzvy</h3><p><b>Denní bitva</b> je každý den nová a stejná pro všechny: stejné místo v Praze, frakce i semínko. <b>Týdenní výzva</b> platí od pondělí do neděle a má zvláštní pravidlo, třeba jen pěchota, málo cukru nebo časový limit. Vyhraj co nejrychleji s co nejmenšími ztrátami. Přihlášení hráči se zapíšou do žebříčku.</p></div>';
  B['Střelba a výhled']='<div class="hb"><h3>Střelba a výhled</h3><p>Jednotky střílí jen na cíl, který vidí. Budovy kryjí, takže v ulicích se bojuje na krátkou vzdálenost a o nároží. Přes domy dostřelí jen raketomety a letectvo. Pěchota v budově střílí z oken.</p></div>';
  B['Nebezpečí']='<div class="hb"><h3>Nebezpečí</h3><p>Mlha války skrývá nepřítele. Když se země zachvěje a objeví se červený kruh, ujížděj. Vozidla červovi utečou, pěchota ne.</p></div>';
  var P=[['Základy',['Cíl','Ekonomika','Sektory a výsek','Dominanty','Výzvy','Hra pro dva']],['Město',['Střelba a výhled','Vltava a mosty','Metro','Budovy a posádky','Voda a benzín']],['Jednotky',['Podpora a speciální jednotky','Letiště Točná a Ruzyně','Velitel','Nebezpečí']]],h='';
  h+='<div class="csub" role="tablist" aria-label="Jak hrát">'+P.map(function(q,i){return '<button type="button" role="tab" class="tb'+(i===HPAGE?' on':'')+'" aria-selected="'+(i===HPAGE)+'" data-help="'+i+'">'+q[0]+'</button>';}).join('')+'<button type="button" role="tab" class="tb'+(HPAGE===P.length?' on':'')+'" aria-selected="'+(HPAGE===P.length)+'" data-help="'+P.length+'">Ovládání</button></div>';
  if(HPAGE<P.length)h+='<div class="hgrid">'+P[HPAGE][1].map(function(n){return B[n];}).join('')+'</div>';
  else h+='<div class="hctl"><p class="donly"><b>Myš:</b> levé tlačítko vybírá (tažením víc jednotek), pravé dává rozkazy, <kbd>Shift</kbd>+pravé útočí na cestě. <kbd>WASD</kbd> posun, <kbd>Q</kbd>/<kbd>E</kbd> otáčení, <kbd>PgUp</kbd>/<kbd>PgDn</kbd> náklon, <kbd>Home</kbd> pohled shora, kolečko zoom.</p><p class="monly"><b>Dotyk:</b> klepnutím vybereš, dalším klepnutím dáš rozkaz, podržením útok na cestě. Jeden prst posouvá, dva přibližují a otáčejí. Hraj na šířku.</p><button class="tb" id="keys">Všechny klávesy</button></div>';
  return h;
}
function pauseHTML(){
  var o=$('obj'),ob=(o&&o.style.display!=='none'&&o.textContent)?o.textContent:(CAMPI>=0?CAMPD[CAMPI].n:'Boj o Prahu – znič velitelství nebo ovládni '+NEEDS+' sektorů');
  return '<div class="pst"><div><span>Cíl</span><b>'+esc(ob)+'</b></div><div><span>Čas</span><b>'+fmtT(time)+'</b></div><div><span>Sektory</span><b>'+ownedCount(ME)+' / '+SECTORS.length+'</b></div><div><span>Cukr</span><b>'+Math.floor(credits[ME])+'</b></div></div>'+
   (MP.on?'<div class="ctas"><button class="cta pri" data-act="cont">Pokračovat<small>Esc / M</small></button><button class="cta" data-act="mpquit">Opustit hru<small>soupeř vyhraje</small></button></div><p class="note">Hra pro dva běží dál i s otevřeným menu. Pauzu pro oba dáš mezerníkem (nejvýš 3× za hru, 60 s). Ukládání je v této hře vypnuté.</p>':
   '<div class="ctas"><button class="cta pri" data-act="cont">Pokračovat<small>Esc / M</small></button><button class="cta" data-act="save">Uložit hru<small>přepíše předchozí uložení</small></button></div><p class="note">Nová bitva nebo mise přes nabídku vlevo ukončí tuhle rozehranou hru.</p>');
}
function cityPark(){var z=$('zmisg'),p=$('mpane');if(z&&p&&z.parentNode!==p)p.appendChild(z);}   // živý uzel Mise ve městě (tlačítka z 37-zony) čeká skrytý na konci panelu; Kampaň ho vloží do podzáložky
// ---------- NOVINKY: deník změn a verze (changelog.json) ----------
var NEWS={rows:null,err:false,busy:false};
function verNum(v){var m=String(v==null?'':v).match(/^(\d+)(?:\.(\d+))?/);return m?(+m[1])*1000+(+(m[2]||0)):0;}   // „13.15“ → 13015
function newsSeen(){try{return localStorage.getItem('pp_seenver');}catch(e){return null;}}
function newsMark(){try{localStorage.setItem('pp_seenver',BUILD);}catch(e){}var b=$('newsBd');if(b)b.hidden=true;}
function newsBadge(){var b=$('newsBd');if(!b)return;var s=newsSeen();if(s==null){b.hidden=true;return;}b.hidden=!(verNum(s)<verNum(BUILD));if(!b.hidden)b.textContent='Nová verze '+BUILD;}
function newsDateStr(d){var m=/^(\d+)-(\d+)-(\d+)$/.exec(String(d||''));return m?(+m[3])+'. '+(+m[2])+'. '+m[1]:'';}
function newsFoot(){var b=$('verlk');if(!b)return;var d='';if(NEWS.rows)for(var i=0;i<NEWS.rows.length;i++)if(verNum(NEWS.rows[i].v)<=verNum(BUILD)){d=NEWS.rows[i].d;break;}b.textContent='Verze '+BUILD+(d?' · '+newsDateStr(d):'');}
function newsLoad(cb){
  if(NEWS.rows||NEWS.busy){if(cb&&NEWS.rows)cb();return;}
  NEWS.busy=true;
  fetch('changelog.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){
    if(!Array.isArray(j))throw 0;
    NEWS.rows=j.filter(function(x){return x&&typeof x.v==='string'&&Array.isArray(x.i);});NEWS.err=false;NEWS.busy=false;newsFoot();if(cb)cb();
  }).catch(function(){NEWS.err=true;NEWS.busy=false;if(cb)cb();});
}
function newsHTML(){
  if(NEWS.err)return '<p class="note">Deník změn se nepodařilo načíst.</p>';
  if(!NEWS.rows)return '<p class="note">Načítám deník změn…</p>';
  var h='<div class="newsl" id="newsl">';
  NEWS.rows.forEach(function(x){
    h+='<section class="nwv'+(x.v===BUILD?' cur':'')+'"><h3><b>v'+esc(x.v)+'</b>'+esc(x.t||'')+(x.d?'<time>'+esc(newsDateStr(x.d)||x.d)+'</time>':'')+'</h3><ul>'+x.i.map(function(t){return '<li>'+esc(t)+'</li>';}).join('')+'</ul></section>';
  });
  return h+'</div>';
}
function newsShow(){
  newsMark();if(NEWS.err)NEWS.err=false;$('mt').textContent='Novinky';$('ms').textContent='Deník změn a verze hry. Nainstalovaná verze: '+BUILD+'.';$('mb').innerHTML=newsHTML();
  newsLoad(function(){if(MTAB==='news')$('mb').innerHTML=newsHTML();});
}
function newsCur(){if(!NEWS.rows)return null;for(var i=0;i<NEWS.rows.length;i++)if(verNum(NEWS.rows[i].v)<=verNum(BUILD))return NEWS.rows[i];return null;}
function newsSub(){var e=$('newsS'),c=newsCur();if(e&&c)e.textContent='v'+c.v+': '+(c.t||'co je nového');}   // podtitulek tlačítka Novinky = aktuální verze
function newsPop(){   // po otevření stránky: karta s aktuální verzí a novinkami (jednou pro každou novou verzi, i při první návštěvě)
  var c=newsCur(),s=newsSeen();if(!c||(s!=null&&verNum(s)>=verNum(BUILD))||$('newsPop'))return;
  if(typeof BOOT==='object'&&BOOT&&(BOOT.auto||BOOT.load))return;   // přenačtení do rozehrané hry/mise: nerušit
  if(typeof state!=='undefined'&&state!=='menu')return;
  var d=document.createElement('div');d.id='newsPop';d.setAttribute('role','dialog');d.setAttribute('aria-label','Co je nového');
  d.innerHTML='<h3><b>Verze '+esc(c.v)+'</b>'+esc(c.t||'')+'</h3><ul>'+c.i.slice(0,5).map(function(t){return '<li>'+esc(t)+'</li>';}).join('')+'</ul><div class="npb"><button type="button" class="cta pri" data-np="ok">Rozumím</button><button type="button" class="cta" data-np="all">Celý deník změn</button></div>';
  d.addEventListener('click',function(ev){var b=ev.target.closest('[data-np]');if(!b)return;d.remove();newsMark();if(b.dataset.np==='all'&&typeof showMenu==='function')showMenu('news');});
  document.body.appendChild(d);
  var iv=setInterval(function(){if(!d.isConnected){clearInterval(iv);return;}if(typeof state!=='undefined'&&state!=='menu'){d.remove();clearInterval(iv);}},500);   // start bitvy kartu schová (bez zápisu, ukáže se příště)
}
(function(){var v=$('verlk');newsFoot();newsBadge();if(v)v.addEventListener('click',function(){if(typeof showMenu==='function')showMenu('news');});setTimeout(function(){newsLoad(function(){newsSub();setTimeout(newsPop,600);});},0);})();
function mtab(t){
  cityPark();MTAB=t;$('card').dataset.tab=t;if(t!=='res')delete $('card').dataset.res;campView=t==='camp';
  document.querySelectorAll('#mnav [data-tab]').forEach(function(b){b.classList.toggle('on',b.dataset.tab===t);});
  var sk=t==='skirm';$('skirm').style.display=sk?'':'none';$('mb').style.display=sk?'none':'';
  if(t==='home'){$('mt').textContent='Vítej, veliteli';$('ms').textContent='Realtime strategie ve vyprahlé Praze v měřítku 1 : 1';$('mb').innerHTML=homeHTML();}
  else if(t==='help'){$('mt').textContent='Jak hrát';$('ms').textContent='Pravidla v kostce';$('mb').innerHTML=helpHTML();}
  else if(t==='news'){newsShow();}
  else if(t==='camp'){$('mt').textContent='Kampaň';$('ms').textContent='Mise po celé Praze seřazené do dějství. Velitel si nese úroveň, strom dovedností a výbavu z mise do mise.';renderCamp();}
  else if(t==='forum'){$('mt').textContent='Vzkazy';$('ms').textContent='Napiš, co tě ve hře baví, štve nebo chybí. Autor hry to čte.';FORUM.rows=null;renderForum();}
  else if(t==='set'){$('mt').textContent='Nastavení';$('ms').textContent='Hlasitost, grafika a ovládání';$('mb').innerHTML=setHTML();}
  else if(t==='mp'){$('mt').textContent='Hra pro dva';$('ms').textContent='Hrát proti kamarádovi po internetu, každý ve svém prohlížeči.';$('mb').innerHTML=mpTabHTML();}
  else if(t==='daily'){$('mt').textContent='Výzvy';$('ms').textContent='Denní bitva a týdenní výzva, stejné pro všechny. Nejrychlejší vítězství vede žebříček.';$('mb').innerHTML=dailyTabHTML0();dailyLoad();weeklyLoad();}
  else if(t==='skirm'){$('mt').textContent='Rychlá bitva';$('ms').textContent='Vyber místo v Praze, stranu a soupeře.';}
  else if(t==='pause'){$('mt').textContent=MP.on?'Menu':'Pozastaveno';$('ms').textContent=MP.on?'Hra pro dva hráče':DAILY.run?'Denní bitva '+dailyFmtDate(DAILY.day):WEEKLY.run?'Týdenní výzva: '+WEEKLY.p.ruleName:CAMPI>=0?'Kampaň – mise '+(CAMPI+1)+': '+CAMPD[CAMPI].n:(C2RUN&&MSTATE?'Kampaň – '+MSTATE.d.n:'Rychlá bitva');$('mb').innerHTML=pauseHTML();}
  menuBtns();cdfSync();var p=$('mpane');if(p)p.scrollTop=0;
}
function showMenu(t){$('modal').className='';document.body.classList.add('inmenu');mtab(t);}
function hideMenu(){$('modal').className='hide';document.body.classList.remove('inmenu');campView=false;}
function menuBtns(){
  $('mpnav').style.display=(MP.on||state==='pause')?'none':'';
  var pz=state==='pause'||MP.menu;$('bcont').style.display=pz?'':'none';$('sv').style.display=pz&&!MP.on?'':'none';$('ld').style.display=hasSave()?'':'none';
  $('sv').disabled=!!STGB||DAILY.run||WEEKLY.run;$('sv').title=STGB?'Bitvu z tažení nelze uložit, výsledek se zapíše do tažení':(DAILY.run?'V denní bitvě se neukládá':WEEKLY.run?'V týdenní výzvě se neukládá':'');
  $('mstat').textContent=MREADY?'':($('go').textContent||'Načítám mapu…');
}
function resumeGame(){if(MP.menu){MP.menu=false;hideMenu();return;}if(state==='pause'){state='play';hideMenu();}}
(function(){var br=document.querySelector('#card .brand');function goHome(){if(state!=='play')mtab(state==='pause'?'pause':(state==='over'?'res':'home'));}br.addEventListener('click',goHome);br.addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();goHome();}});})();
$('mnav').addEventListener('click',function(ev){var b=ev.target.closest('button');if(!b)return;if(b.dataset.tab){mtab(b.dataset.tab);return;}if(b.id==='bcont')resumeGame();});
$('mb').addEventListener('click',function(ev){var b=ev.target.closest('button');if(!b)return;
  if(b.dataset.t){mtab(b.dataset.t);return;}
  if(b.dataset.act==='cont'){resumeGame();return;}
  if(b.dataset.act==='secoff'){if(state==='over'&&!MP.on){state='play';hideMenu();paused=false;if(EXPLBAK){EXPL.set(EXPLBAK);SEENBAK.forEach(function(e){if(!e.dead)e.seen=false;});EXPLBAK=null;SEENBAK=[];if(FOGD){FOGD.fill(0);fogVis(true);}}issueCmd({c:'secoff'});}return;}
  if(b.dataset.act==='save'){if(!MP.on)$('sv').click();return;}
  if(b.dataset.act==='mpquit'){mpQuit();return;}
  if(b.dataset.act==='mprm'){mpRematchClick();return;}
  if(b.dataset.act==='mpcreate'){mpCreate();return;}
  if(b.dataset.mpfc){menuFac=b.dataset.mpfc==='poust'?'poust':'pra';b.parentNode.querySelectorAll('[data-mpfc]').forEach(function(q){q.classList.toggle('on',q===b);});document.querySelectorAll('[data-fc]').forEach(function(q){q.className='fc'+(q.dataset.fc===menuFac?' on':'');});return;}
  if(b.dataset.act==='again'){$('go').click();return;}
  if(b.dataset.act==='misagain'){if(MSTATE)misLoad(MSTATE.d,C2RUN);return;}
  if(b.id==='keys'){toggleHelp();return;}
  if(b.dataset.help!=null&&MTAB==='help'){HPAGE=+b.dataset.help||0;$('mb').innerHTML=helpHTML();return;}
  if(b.dataset.q){var qv=b.dataset.q;if(!/^(auto|low|mid|high)$/.test(qv))return;try{localStorage.setItem('pp_q',qv);}catch(_){}QSET=qv;
    b.parentNode.querySelectorAll('[data-q]').forEach(function(q){q.classList.toggle('on',q===b);q.setAttribute('aria-pressed',q===b?'true':'false');});var qn=$('qnote');if(qn)qn.textContent='Uloženo. Projeví se po novém načtení stránky (F5), rozehraná bitva se tím ukončí.';return;}
  if(b.dataset.minirot){MINIROT=!MINIROT;try{localStorage.setItem('pp_minirot',MINIROT?'1':'0');}catch(e){}b.classList.toggle('on',MINIROT);b.setAttribute('aria-checked',MINIROT?'true':'false');return;}
  if(b.dataset.tog){var o=$(b.dataset.tog);if(o){o.click();var on1=/\bon\b/.test(o.className);b.classList.toggle('on',on1);b.setAttribute('aria-checked',on1?'true':'false');}return;}
});
$('sv').addEventListener('click',function(){if(WEEKLY.run){$('ms').textContent='V týdenní výzvě se nedá ukládat. Načtení uložené hry ji ukončí.';return;}if(DAILY.run){$('ms').textContent='V denní bitvě se nedá ukládat. Načtení uložené hry ji ukončí.';return;}var ok=saveGame('pp_save');$('ms').textContent=ok?'Hra uložena.':'Uložení se nepodařilo (úložiště prohlížeče je plné nebo zakázané).';menuBtns();});
$('ld').addEventListener('click',function(){if(MP.on)return;if(!MREADY){loadNote();return;}if(loadGame('pp_save')){state='play';hideMenu();paused=false;msg('Hra načtena',1800);}else $('ms').textContent='Žádná uložená hra.';});
document.querySelectorAll('[data-fc]').forEach(function(b){b.addEventListener('click',function(){menuFac=b.dataset.fc;document.querySelectorAll('[data-fc]').forEach(function(q){q.className='fc'+(q===b?' on':'');});});});
setInterval(function(){if(state==='play'&&!LOADING&&time>20&&!DAILY.run&&!WEEKLY.run)saveGame('pp_auto');},90000);
menuBtns();

function openMenu(){if(state!=='play')return;if(MP.on){MP.menu=true;showMenu('pause');return;}state='pause';showMenu('pause');}   // MP: menu hru nezastaví (simulace běží dál u obou)
$('menuBtn').addEventListener('click',openMenu);
$('go').addEventListener('click',function(){
  if(!MREADY||MP.on)return;CAMPI=-1;MISSEL=null;C2RUN=false;STGB=null;STGP=null;var ww=wantWin();if(!sameWin(ww)){rebootTo(ww,{auto:1});return;}newGame();state='play';hideMenu();
});
document.querySelectorAll('[data-df]').forEach(function(b){b.addEventListener('click',function(){diff=b.dataset.df;document.querySelectorAll('[data-df]').forEach(function(q){q.className='tb'+(q===b?' on':'');});cdfSync();});});
// obtížnost misí v záložce Kampaň (mise ze stavebnice s příznakem dif ji berou z globálního diff, stejná volba jako v Rychlé bitvě)
function cdfSync(){var c=$('cdiff');if(!c)return;c.style.display=MTAB==='camp'?'flex':'none';c.querySelectorAll('[data-cdf]').forEach(function(q){q.className='tb'+(q.dataset.cdf===diff?' on':'');});}
(function(){var h=$('mhd');if(!h)return;var c=document.createElement('div');c.id='cdiff';c.style.cssText='display:none;gap:6px;align-items:center;margin-top:8px;flex-wrap:wrap';
  c.innerHTML='<span style="font-size:12px;opacity:.8">Obtížnost misí:</span><button class="tb" data-cdf="easy">Lehká</button><button class="tb" data-cdf="normal">Normální</button><button class="tb" data-cdf="hard">Těžká</button>';
  c.addEventListener('click',function(ev){var q=ev.target.closest('[data-cdf]');if(!q)return;diff=q.dataset.cdf;document.querySelectorAll('[data-df]').forEach(function(z){z.className='tb'+(z.dataset.df===diff?' on':'');});cdfSync();});
  h.appendChild(c);})();

function resize(){
  renderer.setSize(innerWidth,innerHeight);camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();
  if(composer){composer.setPixelRatio(renderer.getPixelRatio());composer.setSize(innerWidth,innerHeight);}
  var d=Math.min(window.devicePixelRatio||1,2);ov.width=innerWidth*d;ov.height=innerHeight*d;octx.setTransform(d,0,0,d,0,0);
}
window.addEventListener('resize',resize);resize();

// Automatická kvalita: po ~20 snímcích hry se změří 30 snímků a při mediánu > 25 ms se jednou sníží vysoká na střední (to, co jde za běhu: pixelRatio, MSAA, bloom).
var QF={n:0,d:[]};
function qAutoFrame(rdt){
  if(!QAUTO||state!=='play'||paused||document.hidden)return;
  if(++QF.n<=20)return;
  QF.d.push(rdt*1000);if(QF.d.length<30)return;
  QAUTO=false;var s=QF.d.slice().sort(function(a,b){return a-b;});
  if(s[15]>25){
    Q='mid';renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,QPR.mid));
    sunBuild();   // jiný druh slunce (kaskády -> jedna mapa) hned, nové stínové mapy vznikají znovu
    if(composer){disposePost();initPost();setPost(postOn);}
    resize();msg('Pomalé snímky: grafika snížena na střední',4000);
  }
}
var last=performance.now(),uiT=0,miniT=0,fps=0,fpsN=0,fpsT=0;
// ---------- multiplayer 1v1: síť, handshake, lockstep (fáze 8, úkol 5) ----------
// Transport (BroadcastChannel / Supabase Realtime / WebRTC) je v mp-net.js (window.PPNET), deterministická Math v mp-math.js (window.PPMATH).
// Lockstep: tah = MPTURN ticků (100 ms), povely z tahu E se provedou v prvním ticku tahu E (posílají se MPDELAY tahů předem).
// Simulace nevstoupí do tahu, dokud nemá tahové zprávy obou hráčů. Simulace z tohoto bloku nic nečte: povely jdou přes cmdPush,
// pauza platí od hranice tahu podle tahových zpráv (stejně u obou). Vše ostatní (čas, síť, ping) je jen UI.
// Zprávy (pole t): hello, deny, cfg, ready, start, turn {n,c,p?}, rq {n}, hash {n,h}, up {n}, ping/pong {k}, leave. Tým odesílatele určuje role, nikdy tělo zprávy.
function mpSend(o,to){if(!MP.net)return;MP.lastTx=performance.now();MP.txN++;try{MP.net.send(o,to);}catch(e){console.warn('mp send',e);}}
// zpráva navíc i přes server (p2p transport: obě cesty; duplicity příjemce zahodí). Jen když se čeká na soupeře.
function mpSendRelay(o){if(!MP.net||!MP.net.sendRelay||MP.path!=='p2p')return;MP.txN++;try{MP.net.sendRelay(o);}catch(e){console.warn('mp relay',e);}}
// relay = zprávy jdou přes Supabase (kvóta): méně zpráv (dávky prázdných tahů, ping 5 s, otisk po 60 tazích). relaySim = test (bc se chová jako relay).
function mpRelay(){return MP.relaySim||MP.path==='rt';}
function mpLink(){return location.origin+location.pathname+'#mp='+MP.code+(MPP&&MPP.trx?'&tr='+MP.tr:'');}
function mpPathName(){return MP.path==='p2p'?'napřímo (P2P)':MP.path==='rt'?'přes server':MP.path==='bc'?'v tomto prohlížeči':'…';}
function mpPanel(){
  var t=$('mpsttx');if(!t)return;var L=MP.L,s,wt=false,now=performance.now();
  if(MP.play&&L){
    s='Hra pro dva'+(MP.foe?' · soupeř '+MP.foe:'')+' · '+(MP.host?'hostitel':'host')+' · '+mpPathName()+(MP.ping>=0?' · ping '+MP.ping+' ms':'');
    if(paused)s+='\nPauza ('+(L.pauseBy===ME?'ty':'soupeř')+'), zbývá '+Math.max(0,Math.ceil((MPPAUSEMS-(now-L.pauseAt))/1000))+' s';
    else wt=!!(L.waitSince&&now-L.waitSince>1000&&!MP.over);
  }else if(MP.phase==='over')s='Hra pro dva skončila.';
  else{
    s=(MP.phase==='fail'?'':'Hra pro dva hráče · místnost '+MP.code+'\n')+(MP.info||'');
    if(MP.phase!=='fail'&&(MP.peer||MP.cand||MP.hostId))s+='\nSpojení: '+mpPathName()+(MP.ping>=0?' · ping '+MP.ping+' ms':'');
    var fo=$('mpfoe'),ft=(MP.cand||MP.hostId)?(MP.foe||'(bez přezdívky)'):'–';if(fo&&fo.textContent!==ft)fo.textContent=ft;
    var lr=$('mplinkrow'),lk=$('mplink'),show=MP.host&&MP.phase!=='fail';
    if(lr&&lr.style.display!==(show?'flex':'none'))lr.style.display=show?'flex':'none';
    if(lk&&show&&lk.value!==mpLink())lk.value=mpLink();
    var go=$('mpgo');if(go){var gs=MP.host&&!MPP.as&&MP.phase!=='fail'?'':'none';if(go.style.display!==gs)go.style.display=gs;var gd=!MP.ready;if(go.disabled!==gd)go.disabled=gd;}
    var xb=$('mpstx'),xt=MP.phase==='fail'?'Zpět do menu':'Zrušit';if(xb&&xb.textContent!==xt)xb.textContent=xt;
  }
  if(t.textContent!==s)t.textContent=s;
  var w=$('mpwait');if(w){var d=wt?'block':'none';if(w.style.display!==d)w.style.display=d;}
}
function mpInfo(s){MP.info=s;mpPanel();}
function mpFail(s){MP.phase='fail';mpInfo(s);}
function mpHello(){var hg=window.__heights||{};return {t:'hello',v:MPPROTO,b:BUILD,m:hg.sha||'',h:!!hg.ok,host:MP.host,n:MP.nick};}
// kontrola soupeřova hello: '' = v pořádku, jinak důvod (ver|map|hgt|role)
function mpCompat(d){var hg=window.__heights||{};
  if(d.v!==MPPROTO||d.b!==BUILD)return 'ver';
  if(d.h!==true)return 'hgt';
  if(typeof d.m!=='string'||d.m!==hg.sha)return 'map';
  if(!!d.host===MP.host)return 'role';
  return '';}
var MPWHY={ver:'Soupeř má jinou verzi hry. Obnovte oba stránku (Ctrl+F5), ať máte stejnou verzi.',map:'Soupeř má jiná mapová data. Obnovte oba stránku (Ctrl+F5).',
  hgt:'Soupeři se nenačetly výšky budov, hru pro dva nelze spustit. Ať obnoví stránku.',role:MPP&&MPP.host?'V místnosti už je jiný hostitel. Založ novou hru s jiným kódem.':'Druhý hráč není hostitel. Jeden z vás musí hru založit (odkaz s &host=1).',
  full:'Místnost je obsazená, hra už běží.',gone:'Hostitel tě odpojil kvůli výpadku spojení. Připojuji se znovu…',win:'Výsek mapy se nepodařilo nastavit stejně jako u hostitele.'};
function mpBoot(){
  document.body.classList.add('mp');hideMenu();
  var xb=$('mpstx');if(xb)xb.onclick=mpQuit;
  MP.nick=mpNickGet();var ni=$('mpnick'),nt=0;if(ni){ni.value=MP.nick;ni.oninput=function(){MP.nick=mpNickClean(ni.value);try{localStorage.setItem('pp_mpnick',MP.nick);}catch(_){}
    clearTimeout(nt);nt=setTimeout(function(){if(MP.net&&!MP.play)mpSend({t:'nk',n:MP.nick});},300);};}
  var cb=$('mpcopy');if(cb)cb.onclick=mpCopyLink;
  var gb=$('mpgo');if(gb)gb.onclick=mpStart;
  if(MPP.bad){mpFail('Neplatný kód místnosti v odkazu. Kód musí mít 8 až 40 znaků (písmena, číslice, - nebo _). Požádej hostitele o nový odkaz.');return;}
  if(!window.PPNET||!window.PPMATH||!window.PPMATH.on){mpFail('Chybí součást hry pro více hráčů (mp-net.js / mp-math.js). Obnov stránku.');return;}
  var hg=window.__heights;
  if(!hg||!hg.ok||!hg.sha){mpFail('Výšky budov se nenačetly ('+String(hg&&hg.why||'neznámá chyba').slice(0,60)+'), hru pro dva nelze spustit. Zkus obnovit stránku.');return;}
  if(MP.tr!=='bc'&&!(typeof WebSocket!=='undefined')){mpFail('Prohlížeč nepodporuje WebSocket.');return;}
  if(MP.tr==='bc'&&typeof BroadcastChannel==='undefined'){mpFail('Prohlížeč nepodporuje BroadcastChannel.');return;}
  MP.phase=MP.host?'host':'hello';
  mpInfo(MP.host?'Připojuji…':'Připojuji se k hostiteli…');
  try{MP.net=window.PPNET.open(MP.tr,MP.code,{url:SB.url,key:SB.key});}catch(e){mpFail('Spojení se nepodařilo otevřít ('+String(e&&e.message).slice(0,60)+').');return;}
  MP.path=MP.net.path;
  MP.net.onstate=function(st,inf){MP.path=MP.net.path;
    if(st==='open'&&!MP.play&&(MP.phase==='host'||MP.phase==='hello')&&!MP.cand&&!MP.hostId)mpInfo(MP.host?'Čekám na soupeře…':'Hledám hostitele…');
    if(st==='connecting'&&inf&&inf.reconnect&&!MP.play)mpInfo('Spojení se serverem spadlo, připojuji znovu…');
    if(st==='error'&&!MP.play)mpInfo('Server odmítl připojení ('+String(inf&&inf.reason||inf&&inf.why||'chyba').slice(0,60)+'), zkouším znovu…');
    mpPanel();};
  MP.net.onmsg=mpOnMsg;
  window.addEventListener('pagehide',mpLeave);window.addEventListener('beforeunload',mpLeave);
  setInterval(mpTimer,250);
  if(!MP.host)mpSend(mpHello());
}
function mpNickClean(v){if(typeof v!=='string')return '';   // bez řídicích a neviditelných znaků (U+200B–200F, 2028–202E, 2066–2069, FEFF), nejvýš 20 znaků (kódových bodů)
  var a=Array.from(v).filter(function(c){var k=c.codePointAt(0);return !(k<32||(k>=127&&k<=159)||(k>=0x200b&&k<=0x200f)||(k>=0x2028&&k<=0x202e)||(k>=0x2066&&k<=0x2069)||k===0xfeff);});
  return Array.from(a.join('').trim()).slice(0,20).join('');}
function mpNickGet(){try{return mpNickClean(localStorage.getItem('pp_mpnick')||'');}catch(_){return '';}}
function mpStart(){if(!MP.host||MP.play||!MP.ready||!MP.peer||!MP.cfg)return;mpSend({t:'start',seed:MP.cfg.seed});mpBegin();}
function mpGuestGone(){   // hostitel v lobby: soupeř odešel nebo zmizel
  MP.cand=null;MP.candT=0;MP.ready=false;MP.foe='';
  if(MP.peer){MP.peer=null;try{MP.net.peer(null,false);}catch(_){}}
  mpInfo('Soupeř odešel. Čekám na dalšího…');}
function mpCopyLink(){
  var lk=$('mplink'),b=$('mpcopy'),url=mpLink(),done=function(ok){if(!b)return;b.textContent=ok?'Zkopírováno':'Označeno, zkopíruj (Ctrl+C)';setTimeout(function(){b.textContent='Kopírovat odkaz';},2000);};
  var fb=function(){try{lk.focus();lk.select();done(!!document.execCommand('copy'));}catch(_){done(false);}};
  if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(url).then(function(){done(true);},fb);else fb();
}
// odveta: oba kliknou, pak se obě stránky přenačtou do nové místnosti (kód + '-rN', stejný výsek a frakce); hostitel má novou hru bez čekání na Start (&as=1)
function mpRmUI(){var b=document.getElementById('mprm');if(!b)return;var sm=b.querySelector('small');
  var t=MP.rmGone?'soupeř odešel':MP.rmMine?(MP.rmTheirs?'startuji…':'čekám na soupeře'):MP.rmTheirs?'soupeř chce odvetu':'stejný výsek, nové semínko';
  if(sm&&sm.textContent!==t)sm.textContent=t;var d=MP.rmGone||MP.rmMine;if(b.disabled!==d)b.disabled=d;}
function mpRematchClick(){if(!MP.over||MP.rmMine||MP.rmGone||!MP.net)return;MP.rmMine=true;MP.rmT=performance.now();mpSend({t:'rm'});mpRmCheck();mpRmUI();}
function mpRmCheck(){if(MP.over&&MP.rmMine&&MP.rmTheirs&&!MP.rmGo){MP.rmGo=true;setTimeout(mpRematch,400);}}
function mpRematch(){
  var m=/-r(\d+)$/.exec(MP.code),base=m?MP.code.slice(0,m.index):MP.code,code=base.slice(0,30)+'-r'+(m?+m[1]+1:2);
  var boot={win:[WOX,WOZ,HALF],fac:menuFac,mis:'0',nen:'1',diff:diff};
  MP.left=true;try{if(MP.net)MP.net.close();}catch(_){}MP.net=null;
  location.hash='boot='+encodeURIComponent(JSON.stringify(boot))+'&mp='+code+(MP.host?'&host=1&as=1':'')+(MPP.trx?'&tr='+MP.tr:'');location.reload();
}
// záložka „Hra pro dva“: hostitel zvolí frakci a výsek, hra se přenačte na tento výsek s náhodným kódem místnosti
var MPUI={win:'klasik'};
function mpRandCode(){var A='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789',o='',a=new Uint8Array(32),i;
  while(o.length<12){crypto.getRandomValues(a);for(i=0;i<a.length&&o.length<12;i++)if(a[i]<248)o+=A.charAt(a[i]%62);}   // 248 = 4 × 62: bez zkreslení
  return o;}
function mpWantWin(){var hw=2000;if(MPUI.win==='nahodny')return randWin(hw);return winOf(WINS[MPUI.win]||WINS.klasik,hw);}
function mpCreate(){
  if(MP.on||state==='pause')return;var code=mpRandCode(),boot={win:mpWantWin(),fac:menuFac,mis:'0',nen:'1',diff:diff};MREADY=false;
  location.hash='boot='+encodeURIComponent(JSON.stringify(boot))+'&mp='+code+'&host=1'+(MPTR0?'&tr='+MPTR0:'');location.reload();
}
function mpTabHTML(){
  var opts=['klasik','nahodny','zbraslav','chuchle','libus','brezany'].map(function(k){return '<option value="'+k+'"'+(MPUI.win===k?' selected':'')+'>'+esc(k==='nahodny'?'Náhodný (vždy s letištěm Točná)':WINS[k][0])+'<'+'/option>';}).join('');
  return '<p class="lead">Dva hráči, jedna mapa, každý ve svém prohlížeči. Založ hru, pošli kamarádovi odkaz a po jeho připojení ji spusť. Hra se spojí napřímo (P2P), nebo přes server.</p>'+
   '<section class="sg"><h3>Ty</h3><div class="sgb"><label for="mpnick0">Přezdívka</label><input id="mpnick0" class="inp" maxlength="20" autocomplete="off" value="'+esc(mpNickGet())+'"><p class="hint">nepovinné, nejvýš 20 znaků</p></div></section>'+
   '<section class="sg"><h3>Za koho</h3><div class="sgb"><div class="facs"><button class="fc'+(menuFac==='pra'?' on':'')+'" data-mpfc="pra"><b>Pražský odboj</b><span>Budovy o 15 % odolnější · Těžký tank</span></button><button class="fc'+(menuFac==='poust'?' on':'')+'" data-mpfc="poust"><b>Pouštní klany</b><span>Jednotky o 10 % rychlejší · Pouštní stíhač</span></button></div></div></section>'+
   '<section class="sg"><h3>Kde</h3><div class="sgb"><label for="mpwin">Výsek mapy</label><select id="mpwin" class="inp">'+opts+'</select><p class="hint">4 × 4 km, soupeř dostane stejný</p></div></section>'+
   '<div class="ctas"><button class="cta pri" data-act="mpcreate">Založit hru<small>vytvoří odkaz pro soupeře</small></button></div>'+
   '<p class="note">Soupeř odkaz jen otevře, nic nezadává. Obě hry musí mít stejnou verzi (obnov stránku, Ctrl+F5). Rozehranou hru a uložení hra pro dva nepoužívá.</p>';
}
document.addEventListener('input',function(ev){var r=ev.target;if(r&&r.id==='mpnick0'){try{localStorage.setItem('pp_mpnick',mpNickClean(r.value));}catch(_){}}});
document.addEventListener('change',function(ev){var r=ev.target;if(r&&r.id==='mpwin'&&/^(klasik|nahodny|zbraslav|chuchle|libus|brezany)$/.test(r.value))MPUI.win=r.value;});
function mpLeave(){if(MP.net&&!MP.left){MP.left=true;mpSend({t:'leave'});}}
function mpQuit(){mpLeave();try{if(MP.net)MP.net.close();}catch(e){}MP.net=null;try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}location.reload();}
// časovač v reálném čase: když je karta skrytá, rAF stojí – simulace a ping běží odsud (prohlížeč ho zpomalí nejvýš na 1×/s)
function mpTimer(){
  if(!MP.on)return;
  if(MP.play&&document.hidden&&state==='play'&&!paused){var n=performance.now(),d=Math.max(0,(n-(MP.hidT||n))/1000);MP.hidT=n;simAdvance(Math.min(.1,d),d,40);}
  mpPoll();
}
function mpPoll(){
  if(!MP.on||!MP.net)return;var now=performance.now(),L=MP.L;
  if(now-MP.lastPing>(mpRelay()?5000:2000)){MP.lastPing=now;mpSend({t:'ping',k:Math.round(now)});}
  if(MP.phase==='hello'&&now-MP.lastHello>1000){MP.lastHello=now;mpSend(mpHello());}
  if(MP.phase==='ready'&&!MP.play&&now-MP.lastHello>1000){MP.lastHello=now;mpSend({t:'ready'});}   // ready se mohl ztratit (výpadek serveru)
  if(!MP.play&&MP.peer&&now-MP.lastRx>MPLOBBY){   // lobby (delší limit, karta může být v pozadí): soupeř zmizel bez zprávy
    if(MP.host&&MP.phase==='host')mpGuestGone();else if(!MP.host&&MP.phase==='ready')mpFail('Hostitel přestal odpovídat. Zkus to znovu z odkazu.');}
  if(MP.over&&!MP.rmGo&&!MP.rmGone&&now-MP.lastRx>MPDROP){MP.rmGone=true;mpRmUI();}   // soupeř po konci hry mlčky zmizel
  if(MP.over&&MP.rmMine&&!MP.rmGo&&now-MP.rmT>1000){MP.rmT=now;mpSend({t:'rm'});}
  if(MP.play&&L&&!MP.over){
    if(now-MP.lastRx>MPDROP){mpEnd('disc');return;}
    if(paused&&now-L.pauseAt>MPPAUSEMS)mpUnpause(true);
    if(L.waitSince&&now-L.waitSince>1000&&now-L.lastRq>1000){
      // čekám na soupeře: žádost o chybějící tahy a moje poslední tahy znovu, při P2P i přes server (DataChannel mohl spadnout jen na jedné straně)
      L.lastRq=now;var rq={t:'rq',n:L.rNext};mpSend(rq);mpSendRelay(rq);
      var last=null;for(var k=Math.max(MPDELAY,L.entered+1);k<=L.sent;k++){var hm=L.hist[k];if(hm&&hm!==last){last=hm;mpSendRelay(hm);}}
    }
  }
  mpPanel();
}
function mpInt(v){return typeof v==='number'&&v===Math.floor(v)&&isFinite(v);}
// tolerance výseku z cfg: stejná podmínka jako výběr výseku (randWin/wantWin): okénko v mapě 8 × 8 km a letiště Točná uvnitř (+ zaokrouhlení cropMap)
function mpWinOk(w){
  if(!Array.isArray(w)||w.length!==3||!w.every(function(v){return typeof v==='number'&&isFinite(v);}))return false;
  var hw=w[2];if(hw!==2000&&hw!==3000)return false;
  if(MAP2.on){var c=winClamp(w[0],w[1],hw),ap=winXZ([0,268,173]);   // beta2: střed v datech na 8 m, letiště Točná uvnitř výseku
    return c[0]===w[0]&&c[1]===w[1]&&Math.abs(w[0]-ap[0])<=hw-200&&Math.abs(w[1]-ap[1])<=hw-200;}
  if(Math.abs(w[0])>4000-hw||Math.abs(w[1])>4000-hw)return false;
  return Math.abs(w[0]-268)<=hw-500+20&&Math.abs(w[1]-173)<=hw-500+20;
}
// omezení odpovědí 1×/s na klíč; tabulka je omezená (záznamy starší 10 s se mažou, nejvýš 64 položek)
function mpRate(k,now){var T=MP.helloT;if(T[k]!==undefined&&T[k]>now-1000)return false;
  var n=0,q;for(q in T)n++;
  if(n>=64){for(q in T)if(T[q]<now-10000)delete T[q];n=0;for(q in T)n++;if(n>=64){MP.helloT=T={};}}
  T[k]=now;return true;}
function mpOnMsg(d,from){
  if(typeof d.t!=='string')return;
  var now=performance.now(),L=MP.L;
  if(MP.host&&d.t==='hello'&&(MP.play||MP.peer)&&from!==MP.peer){   // místo je obsazené: třetí příchozí se dozví proč (nejvýš 1× za sekundu na odesílatele)
    if(mpRate('h'+from,now))mpSend({t:'deny',why:'full'},from);
    return;}
  if(MP.peer&&from!==MP.peer)return;
  if(MP.peer||(MP.hostId&&from===MP.hostId))MP.lastRx=now;
  if(MP.host&&from===MP.cand)MP.candT=now;
  switch(d.t){
  case 'ping':if(mpInt(d.k))mpSend({t:'pong',k:d.k});return;
  case 'pong':if(mpInt(d.k)&&d.k<=now&&now-d.k<60000)MP.ping=Math.round(now-d.k);return;
  case 'hello':{
    if(!MP.host){   // host: odpověď hostitele; od té chvíle přijímá cfg a deny jen od něj (MP.hostId)
      if(d.host!==true||MP.phase!=='hello'||(MP.hostId&&from!==MP.hostId))return;
      var wg=mpCompat(d);if(wg){mpSend({t:'deny',why:wg},from);mpInfo(MPWHY[wg]+'\nČekám dál…');return;}   // ne mpFail: cizí hello nesmí hru shodit
      MP.hostId=from;MP.foe=mpNickClean(d.n);MP.lastRx=now;mpPanel();return;}
    if(!mpRate('h'+from,now))return;   // nejvýš jedna odpověď za sekundu na odesílatele
    if(MP.play||MP.phase!=='host'){if(from!==MP.peer)mpSend({t:'deny',why:'full'},from);return;}
    if(MP.cand&&from!==MP.cand&&now-MP.candT<10000){mpSend({t:'deny',why:'full'},from);return;}   // už se připojuje jiný hráč (po 10 s ticha se uvolní)
    var why=mpCompat(d);
    if(why){mpSend({t:'deny',why:why},from);mpInfo(MPWHY[why]+'\nČekám dál na soupeře.');return;}
    MP.cand=from;MP.candT=now;MP.foe=mpNickClean(d.n);mpSend(mpHello(),from);
    if(!MP.cfg)MP.cfg={win:[WOX,WOZ,HALF],fac:menuFac,seed:(typeof window.__simSeed==='number'?window.__simSeed:crypto.getRandomValues(new Uint32Array(1))[0])>>>0,diff:diff};
    mpSend({t:'cfg',win:MP.cfg.win,fac:MP.cfg.fac,seed:MP.cfg.seed,diff:MP.cfg.diff},from);
    mpInfo('Soupeř se připojuje…');return;}
  case 'deny':
    if(MP.play||typeof d.why!=='string'||!Object.prototype.hasOwnProperty.call(MPWHY,d.why))return;
    if(MP.host){if(from===MP.cand&&MP.phase==='host')mpInfo(MPWHY[d.why]+'\nČekám dál na soupeře.');return;}
    if(d.why==='full'&&!MP.hostId&&MP.phase==='hello'){mpInfo('Hra je plná. Čekám, až se místo uvolní…');return;}   // nefatální: hostitele ještě neznáme
    if(from!==MP.hostId)return;   // deny jen od hostitele
    if(d.why==='gone'){   // hostitel nás po falešném timeoutu zahodil: začít znovu hello
      if(MP.phase==='ready'){MP.peer=null;try{MP.net.peer(null,false);}catch(_){}MP.hostId=null;MP.cfg=null;MP.foe='';MP.phase='hello';MP.lastHello=performance.now();MP.lastRx=MP.lastHello;mpInfo(MPWHY.gone);mpSend(mpHello());}
      return;}
    if(MP.phase==='hello'||MP.phase==='ready')mpFail(MPWHY[d.why]);
    return;
  case 'cfg':{
    if(MP.host||MP.play||(MP.phase!=='hello'&&MP.phase!=='ready')||!MP.hostId||from!==MP.hostId)return;   // cfg jen od hostitele, který prošel kontrolou hello
    var w=d.win;
    if((d.fac!=='pra'&&d.fac!=='poust')||!mpInt(d.seed)||d.seed<0||d.seed>4294967295||!Object.prototype.hasOwnProperty.call(DIFF,d.diff))return;
    if(!mpWinOk(w)){mpFail('Hostitel poslal neplatný výsek mapy, hru nelze spustit.');return;}
    MP.cfg={win:w.slice(),fac:d.fac,seed:d.seed>>>0,diff:d.diff};
    if(!sameWin(w)){
      if(MPP.rb){mpFail(MPWHY.win);return;}
      mpInfo('Nastavuji výsek mapy podle hostitele…');mpLeave();
      MREADY=false;location.hash='boot='+encodeURIComponent(JSON.stringify({win:w,fac:d.fac,mis:'0',nen:'1',diff:d.diff}))+'&mp='+MP.code+(MPP.trx?'&tr='+MP.tr:'')+'&rb=1';location.reload();return;}
    MP.peer=from;MP.net.peer(from,false);MP.phase='ready';MP.lastRx=now;
    mpSend({t:'ready'});mpInfo('Připojeno k hostiteli. Čekám, až spustí hru…');return;}
  case 'ready':
    if(!MP.host||MP.play)return;
    if(from!==MP.cand||!MP.cfg){   // neznámý odesílatel (např. zahozený host po falešném timeoutu): ať začne znovu hello
      if(mpRate('r'+from,now))mpSend({t:'deny',why:'gone'},from);
      return;}
    if(!MP.ready){MP.ready=true;MP.peer=from;MP.net.peer(from,true);}   // WebRTC začne už v lobby; hra až po kliknutí hostitele (nebo hned při &as=1)
    MP.lastRx=now;
    if(MPP.as)mpStart();else mpInfo('Soupeř je připraven. Spusť hru.');
    return;
  case 'nk':
    if((MP.host&&from===MP.cand)||(!MP.host&&from===MP.hostId)){MP.foe=mpNickClean(d.n);mpPanel();}
    return;
  case 'rm':
    if(MP.play){MP.rmTheirs=true;if(MP.over){mpRmCheck();mpRmUI();}}   // soupeř mohl skončit o tick dřív: zapamatovat, vyhodnotit až po konci u mě
    return;
  case 'start':
    if(MP.host||MP.play||MP.phase!=='ready')return;
    mpBegin();return;
  case 'turn':
    if(!MP.host&&!MP.play&&MP.phase==='ready')mpBegin();   // start se mohl ztratit, tah od hostitele ho nahradí
    if(MP.play)mpRecvTurn(d);return;
  case 'rq':
    if(MP.play&&L&&mpInt(d.n)){   // opakované odeslání; dávka prázdných tahů je v hist pod více čísly, pošle se jednou
      var last=null;for(var k=Math.max(d.n,MPDELAY),m=0;k<=L.sent&&m<30;k++){var hm=L.hist[k];if(hm&&hm!==last){last=hm;m++;mpSend(hm);mpSendRelay(hm);}}}
    return;
  case 'hash':
    if(MP.play&&L&&mpInt(d.n)&&d.n>0&&d.n%MPHASHN===0&&d.n>=L.entered-60&&d.n<=L.entered+60&&typeof d.h==='string'&&d.h.length<=16){L.theirs[d.n]=d.h;mpHashCmp(d.n);}
    return;
  case 'up':
    if(MP.play&&L&&mpInt(d.n)&&d.n<=L.entered+MPDELAY+8){L.upTo=Math.max(L.upTo,d.n);if(paused&&L.pauseT<=d.n)mpUnpause(false);}
    return;
  case 'leave':
    if(MP.play){if(!MP.over)mpEnd('disc');else if(!MP.rmGo){MP.rmGone=true;mpRmUI();}return;}
    if(MP.host&&from===MP.cand){mpGuestGone();}
    else if(!MP.host&&MP.hostId&&from===MP.hostId){MP.hostId=null;MP.foe='';if(MP.peer)mpFail('Hostitel hru zavřel.');}
    return;
  }
}
function mpBegin(){
  if(MP.play||!MP.cfg)return;var c=MP.cfg;
  MP.play=true;MP.phase='play';MP.over=false;MP.lastRx=performance.now();
  MP.L={entered:-1,sent:MPDELAY-1,rT:{},rNext:MPDELAY,buf:[],bufN:0,hist:{},wantP:0,pauses:[0,0],pauseBy:-1,pauseAt:0,pauseT:-1,upTo:-1,waitSince:0,lastRq:0,hashes:{},theirs:{},hashN:0,hashOk:-1};
  CAMPI=-1;MISSEL=null;C2RUN=false;diff=c.diff;menuFac=c.fac;$('mis').value='0';if($('nen'))$('nen').value='1';
  HUMAN[0]=true;HUMAN[1]=true;HUMAN[2]=false;setME(MP.host?0:1);
  SIMSEED=c.seed;NETHOOK=mpHook;
  newGame();state='play';hideMenu();simAcc=0;
  document.body.classList.add('mpplay');
  msg(MP.host?'Hra začíná – hraješ za '+TNAME[0]+' (hostitel).':'Hra začíná – hraješ za '+TNAME[1]+'.',4000);
  mpPanel();
}
// NETHOOK: povel z UI se nezahraje hned, ale pošle se v další tahové zprávě (JSON tvar = přesně to, co dostane soupeř, i -0/NaN)
function mpHook(cmd){
  if(!MP.play||MP.over||state!=='play')return true;
  if(cmd.c==='ps'){mpPauseReq();return true;}
  var s;try{s=JSON.stringify(cmd);}catch(e){return true;}
  if(!s||s.length>3000||MP.L.buf.length>=MPMAXC*4)return true;   // nesmyslně velký povel nebo zahlcení: zahodit
  var o=JSON.parse(s);if(!mpOkCmd(o))return true;   // tvar, který by soupeř odmítl jako neplatná data, se ani neposílá
  MP.L.buf.push({c:o,n:s.length,ids:mpIdsN(o)});return true;
}
// tahová zpráva: {t:'turn', n:E, c:[povely], p?:1} nebo dávka prázdných tahů {t:'turn', n:E, e:k, c:[]} = tahy E..E+k-1 (jen relay, šetří kvótu)
var MPMAXIDS=800;
function mpIdsN(c){return Array.isArray(c.ids)?c.ids.length:0;}
function mpSendTurn(E){
  var L=MP.L,cs=[],tot=0,ids=0,k=1,i;
  while(L.buf.length&&cs.length<MPMAXC&&tot+L.buf[0].n<=MPMAXCH&&ids+L.buf[0].ids<=MPMAXIDS){var b=L.buf.shift();tot+=b.n;ids+=b.ids;cs.push(b.c);}
  var m={t:'turn',n:E,c:cs};if(L.wantP){m.p=1;L.wantP=0;}
  if(!cs.length&&!m.p&&mpRelay()){k=3;m.e=k;}
  for(i=0;i<k;i++){L.hist[E+i]=m;delete L.hist[E+i-300];}
  L.sent=E+k-1;
  for(i=0;i<cs.length;i++)cmdPush(ME,E*MPTURN+1,cs[i]);
  mpSend(m);
}
function mpOkCmd(c){
  if(!c||typeof c!=='object'||Array.isArray(c)||typeof c.c!=='string'||c.c.length>3||c.c==='ps')return false;
  if(c.ids!==undefined&&(!Array.isArray(c.ids)||c.ids.length>400))return false;
  return true;
}
// tah jako celek: počet povelů, součet ids a délka (to samé hlídá odesílatel, takže legitimní klient to nikdy nepřekročí)
function mpOkTurn(cs){
  if(!Array.isArray(cs)||cs.length>MPMAXC||!cs.every(mpOkCmd))return false;
  var ids=0;for(var i=0;i<cs.length;i++)ids+=mpIdsN(cs[i]);
  if(ids>MPMAXIDS)return false;
  return JSON.stringify(cs).length<=MPMAXCH+MPMAXC*2+2;
}
function mpBad(why){console.warn('mp: neplatná zpráva od soupeře:',why);if(!MP.over)mpEnd('bad');}
function mpRecvTurn(d){
  var L=MP.L,n=d.n,e=d.e===undefined?1:d.e,i;
  if(!mpInt(n)||n<MPDELAY){mpBad('číslo tahu');return;}
  if(!mpInt(e)||e<1||e>4||(e>1&&(!Array.isArray(d.c)||d.c.length||d.p!==undefined))){mpBad('dávka tahů');return;}
  if(n+e-1<L.rNext)return;   // celé už mám (opakované odeslání)
  if(n+e-1>Math.max(L.entered,0)+2*MPDELAY+8){mpBad('tah daleko v budoucnosti');return;}
  if(!mpOkTurn(d.c)||(d.p!==undefined&&d.p!==1)){mpBad('obsah tahu');return;}
  for(i=0;i<e;i++){var k=n+i;if(k>=L.rNext&&!L.rT[k])L.rT[k]=i?{c:[],p:0}:{c:d.c,p:d.p===1?1:0};}
  while(L.rT[L.rNext])L.rNext++;
}
function mpBehind(){var L=MP.L;return L?(L.rNext-1-MPDELAY)-L.entered:0;}
// hranice tahu: vrací true, když smí proběhnout další tick. Volá se jen v MP, před každým simTick.
function mpGate(){
  var L=MP.L,k=tickNo+1;if(MP.over)return false;
  if((k-1)%MPTURN)return !paused;
  var T=(k-1)/MPTURN;
  while(L.sent<T+MPDELAY)mpSendTurn(L.sent+1);
  if(L.entered<T){
    if(T>=MPDELAY&&!L.rT[T]){if(!L.waitSince)L.waitSince=performance.now();return false;}
    L.waitSince=0;L.entered=T;
    var r=L.rT[T],opp=1-ME,i;delete L.rT[T];
    if(r)for(i=0;i<r.c.length;i++)cmdPush(opp,T*MPTURN+1,r.c[i]);
    if(T>0&&T%MPHASHN===0){var h=stateHash();L.hashes[T]=h;delete L.hashes[T-MPHASHN*20];delete L.theirs[T-MPHASHN*20];if(!mpRelay()||T%(MPHASHN*2)===0)mpSend({t:'hash',n:T,h:h});mpHashCmp(T);if(MP.over)return false;}
    // pauza od tohoto tahu: rozhodnou tahové zprávy obou hráčů (tým 0 před týmem 1, každý nejvýš MPPAUSES×), stejně u obou klientů
    var mine=L.hist[T],pz=-1;
    for(var t=0;t<2;t++){var w=t===ME?mine:r;if(w&&w.p===1&&L.pauses[t]<MPPAUSES){L.pauses[t]++;if(pz<0)pz=t;}}
    if(pz>=0){L.pauseBy=pz;L.pauseT=T;L.pauseAt=performance.now();
      if(L.upTo<T){paused=true;msg(pz===ME?'Pauza (mezerník pokračuje, nejvýš 60 s)':'Soupeř pozastavil hru (mezerník pokračuje, nejvýš 60 s)',MPPAUSEMS);}}
  }
  return !paused;
}
function mpPauseReq(){
  var L=MP.L;if(!L||!MP.play||MP.over||state!=='play')return;
  if(paused){mpUnpause(true);return;}
  if(L.wantP)return;
  if(L.pauses[ME]>=MPPAUSES){msg('Pauzu už nemůžeš použít (nejvýš '+MPPAUSES+'× za hru).',2500);return;}
  L.wantP=1;msg('Pozastavuji hru…',1200);
}
function mpUnpause(send){
  var L=MP.L;if(!L||!paused)return;
  paused=false;$('banner').className='';L.upTo=Math.max(L.upTo,L.pauseT);
  if(send)mpSend({t:'up',n:L.pauseT});
}
// otisk stavu simulace pro kontrolu shody (bity čísel, ne zaokrouhlení): entity podle id (typ, tým, x, z, hp, cíl), suroviny, tickNo, SR.s
// otisk stavu simulace pro kontrolu shody (bity čísel, ne zaokrouhlení): tickNo, SR.s, suroviny, entity podle id (typ, tým, x, z, hp, cíl, stavba, fronta),
// budovy mapy (hp, zničené), vlastníci sektorů, velitelé (úroveň, xp, cooldowny) a součet prozkoumaných polí obou týmů. NaN má jednu hodnotu.
var HSB=new Float64Array(1),HSU=new Uint32Array(HSB.buffer);
function hsW(h,v){v=Math.imul(v|0,0xcc9e2d51);v=(v<<15)|(v>>>17);v=Math.imul(v,0x1b873593);h^=v;h=(h<<13)|(h>>>19);return (Math.imul(h,5)+0xe6546b64)|0;}
function hsN(h,x){if(typeof x!=='number')x=x===undefined?-7.25e300:+x;if(x!==x)return hsW(hsW(h,0x7ff80000),0x5a5a5a5a);HSB[0]=x;return hsW(hsW(h,HSU[0]),HSU[1]);}
function hsS(h,s){s=String(s);for(var i=0;i<s.length;i++)h=hsW(h,s.charCodeAt(i));return hsW(h,s.length);}
function stateHash(){
  var h=0x9747b28c|0,a=ents.slice().sort(function(p,q){return p.id-q.id;}),i,j,e,tg,t;
  h=hsW(h,tickNo);h=hsW(h,SR.s);
  for(i=0;i<3;i++){h=hsN(h,credits[i]||0);h=hsN(h,water[i]||0);h=hsN(h,fuel[i]||0);}
  h=hsW(h,a.length);
  for(i=0;i<a.length;i++){e=a[i];tg=e.target;
    h=hsW(h,e.id);h=hsS(h,e.type);h=hsW(h,e.team);h=hsW(h,e.dead?1:0);h=hsN(h,e.x);h=hsN(h,e.z);h=hsN(h,e.hp);
    h=hsW(h,tg?(typeof tg.id==='number'?tg.id:-2):-1);if(e.cargo)h=hsW(h,e.cargo.length);
    if(e.av){h=hsW(h,e.av.ph);h=hsW(h,e.av.rdy);h=hsN(h,e.av.rt);h=hsW(h,e.av.tr.length);h=hsW(h,e.av.k);}   // stav letu pokročilého letectva (60-simulace)
    if(e.b){h=hsN(h,e.prog);if(e.queue){h=hsW(h,e.queue.length);for(j=0;j<e.queue.length;j++){h=hsS(h,e.queue[j].type);h=hsN(h,e.queue[j].t);}}}}
  h=hsW(h,BINFO.length);
  for(i=0;i<BINFO.length;i++){e=BINFO[i];if(e.dead||e.hp!==e.maxhp){h=hsW(h,i);h=hsW(h,e.dead?1:0);h=hsN(h,e.hp);}}
  for(i=0;i<SECTORS.length;i++){h=hsW(h,SECTORS[i].owner);h=hsN(h,SECTORS[i].cap);}
  if(RULES.res2){h=hsW(h,RSRC.length);for(i=0;i<RSRC.length;i++){h=hsW(h,RSRC[i].owner);h=hsW(h,RSRC[i].who);h=hsN(h,RSRC[i].cap);}}
  for(t=0;t<2;t++){var hr=HERO[t];if(hr){h=hsN(h,hr.lvl);h=hsN(h,hr.xp);if(hr.cd)for(j=0;j<hr.cd.length;j++)h=hsN(h,hr.cd[j]);}
    var ex=EXPS[t],c=0;if(ex)for(j=0;j<ex.length;j++)if(ex[j])c=(Math.imul(c,31)+j)|0;h=hsW(h,c);}
  if(MSTATE)h=misHash(h);   // stav mise: úkoly, spouštěče, čas
  if(ZON.on)h=zonHash(h);   // zóny dominant (37-zony)
  if(GARB.length)h=garHash(h);   // posádky budov (38-budovy-vyska)
  if(BRG.list.length)h=brgHash(h);   // mosty (39-mosty)
  if(MET.on)h=metHash(h);   // metro (41-metro)
  if(SIMD.on)h=simdHash(h);   // datum a mlha z mise / tažení (75-pocasi-ai), v rychlé bitvě nic
  if(FLD.on&&FLD.tgt>0)h=fldHash(h);   // povodeň (43-povoden), jen když už stoupá
  return (h>>>0).toString(16);
}
function mpHashCmp(n){
  var L=MP.L,a=L.hashes[n],b=L.theirs[n];if(a===undefined||b===undefined)return;
  if(a===b){L.hashN++;L.hashOk=n;delete L.hashes[n];delete L.theirs[n];return;}
  var d={turn:n,tick:n*MPTURN,mine:a,theirs:b,me:ME,build:BUILD,time:time};
  window.__mpDesync=d;
  console.error('Hra se rozešla (desync) v tahu '+n+' (tick '+d.tick+'): můj otisk '+a+', soupeřův '+b);
  mpEnd('desync');
}
// konec hry v MP: disc = soupeř se odpojil (výhra), desync / bad = konec bez vítěze
function mpEnd(kind){
  if(MP.over)return;
  MP.over=true;paused=false;MP.menu=false;
  if(kind==='disc'){if(state==='play')endGame(true,'disc');MP.phase='over';mpPanel();return;}
  if(state!=='play'){MP.phase='over';mpPanel();return;}
  state='over';MP.phase='over';auChime('lose');
  showMenu('res');
  $('mt').textContent=kind==='desync'?'Hra se rozešla (desync)':'Spojení ukončeno';
  $('ms').textContent=kind==='desync'?'Simulace u tebe a u soupeře se rozešla, hra končí bez vítěze.':'Soupeř poslal neplatná data, hra končí bez vítěze.';
  $('mb').innerHTML='<p>Omlouváme se, tohle je chyba hry. '+(kind==='desync'?'Podrobnosti jsou v konzoli prohlížeče (F12).':'')+'</p><div class="ctas"><button class="cta pri" data-act="mpquit">Zpět do menu<small>nová hra</small></button></div>';
  mpPanel();
}
// ---------- pevný krok simulace ----------
// Simulace běží po krocích TICK (30 Hz herního času) nezávisle na snímcích a kvalitě grafiky. Zobrazení jednotek se interpoluje mezi posledními dvěma kroky.
var TICK=1/30,simAcc=0,interpDirty=false,fogTk=0;
function simTick(dt){
  var i,e;
  for(i=0;i<ents.length;i++){e=ents[i];if(e.b||e.dead||e.ix1===undefined)continue;   // zpět na stav simulace (snímek mohl mesh posunout interpolací)
    e.ix0=e.ix1;e.iy0=e.iy1;e.iz0=e.iz1;e.ir0=e.ir1;e.mesh.position.set(e.ix1,e.iy1,e.iz1);e.mesh.rotation.y=e.ir1;}
  tickNo++;cmdRun();   // povely hráčů naplánované na tento tick
  time+=dt;update(dt);
  if(state!=='play')return;
  if(MSTATE){misTick(dt);if(state!=='play')return;}   // stavebnice misí (po AI a pohybu; bez mise nic)
  fldSim(dt);   // povodeň (43-povoden)
  envSim(dt);floodSim(dt);missilesUpdate(dt);cloudsUpdate(dt);radsUpdate(dt);
  if(++fogTk>=6)fogSim();   // viditelnost pro simulaci každých 6 ticků (0,2 s herního času)
}
// vizuální točení (rotory vrtulníků, radar) a mixer pěchoty po snímku, ne v ticku (30 Hz by rotor při 28 rad/s ukazoval zpětný chod); při pauze stojí
function spinRun(sp,sdt){for(var i=0;i<sp.length;i++)sp[i].o.rotation[sp[i].ax]+=sdt*sp[i].k;}
function spinFrame(sdt){
  for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead)continue;var ud=e.mesh.userData;
    if(e.b){if(e.prog>=1){if(ud.spins)spinRun(ud.spins,sdt);else if(ud.spin)ud.spin.rotation.y+=sdt*1.2;}continue;}   // ud.spins = armada (osa a rychlost z UNITGLB.spinDef), jinak starý model
    if(e.def.air){if(ud.spins)spinRun(ud.spins,sdt);else{if(ud.spin)ud.spin.rotation.y+=sdt*28;if(ud.spin2)ud.spin2.rotation.x+=sdt*40;if(ud.spinMore)for(var sm=0;sm<ud.spinMore.length;sm++)ud.spinMore[sm].rotation.y+=sdt*(sm?-28:28);}}
    else if(ud.anim)ugMixFrame(e,ud.anim,sdt);
  }
}
function interpFrame(al){
  for(var i=0;i<ents.length;i++){var e=ents[i];if(e.b||e.dead||e.ix0===undefined)continue;
    e.mesh.position.set(e.ix0+(e.ix1-e.ix0)*al,e.iy0+(e.iy1-e.iy0)*al,e.iz0+(e.iz1-e.iz0)*al);
    e.mesh.rotation.y=e.ir0+(e.ir1-e.ir0)*al;}
}
// simulace v pevném kroku TICK (nezávisí na snímcích), zbytek akumulátoru slouží k interpolaci zobrazení.
// Multiplayer: rychlost 1×, reálný čas (rdt0, ne oříznutý), zaostávající klient dohání (víc ticků), před každým tahem rozhoduje mpGate (čekání na soupeře, pauza).
// Časový rozpočet: po SIMBUDGET ms simulace v jednom snímku se přestane (jinak by pomalé ticky vedly ke spirále: delší snímek → víc ticků → ještě delší snímek).
// Čas se měří jen tady, mimo simTick (simulace na něm nezávisí, jen kolik ticků proběhne v tomto snímku).
var SIMBUDGET=20;
function simAdvance(rdt,rdt0,maxT){
  if(MP.play){simAcc+=Math.min(maxT*TICK,rdt0);var bh=mpBehind();if(bh>=2)simAcc+=TICK*Math.min(5,bh);}else simAcc+=rdt*speed;
  var nt=0,st0=performance.now();
  while(simAcc>=TICK&&nt<maxT){if(MP.play&&!mpGate()){simAcc=Math.min(simAcc,TICK);break;}simAcc-=TICK;nt++;simTick(TICK);if(state!=='play')break;if(performance.now()-st0>SIMBUDGET)break;}
  if(simAcc>=TICK)simAcc=MP.play?Math.min(simAcc,maxT*TICK):0;   // víc než maxT ticků nebo vyčerpaný rozpočet: v SP se zbytek zahodí (hra se krátce zpomalí), v MP se dožene v dalších snímcích
}
function frame(now){
  requestAnimationFrame(frame);
  var rdt0=Math.max(0,(now-last)/1000),rdt=Math.min(.1,rdt0);last=now;anim+=rdt;if(QAUTO)qAutoFrame(rdt);
  fpsN++;fpsT+=rdt;if(fpsT>1){fps=fpsN/fpsT;fpsN=0;fpsT=0;}
  if(W2.on)return;   // režim Mapa Prahy má vlastní smyčku (W2, 32-svet)
  if(MP.on){MP.hidT=now;mpPoll();}
  if(state==='play'&&!paused){
    simAdvance(rdt,rdt0,8);
    var fxT=rdt*speed;while(fxT>1e-4){var fdt=Math.min(.05,fxT);fxT-=fdt;updateFx(fdt);}
    spinFrame(rdt*speed);interpFrame(Math.min(1,simAcc/TICK));interpDirty=true;
  }else{
    simAcc=0;if(interpDirty){interpDirty=false;interpFrame(1);}
  }
  if(state==='play'||state==='over'){fogT+=rdt;if(fogT>.2){fogT=0;fogVis(false);}}
  WT.value+=rdt;envFrame(rdt);carsFrame(rdt);
  updateCam(rdt);
  if(placing){
    var g=groundAt(mouse.x,mouse.y);
    if(g){
      placing.x=g.x;placing.z=g.z;placing.ok=validSpot(ME,placing.type,g.x,g.z);
      placing.ghost.position.set(g.x,H(g.x,g.z)+.15,g.z);
      var ptyp=placing.type;
      if(ptyp==='pump'||ptyp==='depot'){
        var pck=Math.round(g.x/6)+','+Math.round(g.z/6);
        if(RULES.res2){var pri=rsNear(ptyp==='pump'?'w':'f',g.x,g.z);pck+=','+pri+','+(pri>=0?RSRC[pri].owner:'');}
        if(placing.ck!==pck){placing.ck=pck;
          if(RULES.res2){placing.yl=rsYield(ME,ptyp,g.x,g.z);if(pendingBuild)$('bdesc').textContent=helpText(ptyp)+(pri<0?' Tady: NOUZOVÁ STUDNA (čtvrtinový výkon). Plný výkon jen v kruhu drženého zdroje.':(placing.yl>=1?' Tady: PLNÝ výkon ('+RSRC[pri].name+').':' Tady: '+RSRC[pri].name+' – zdroj zatím nedržíš, jen nouzový výkon. Zaber ho jednotkami.'));}
          else{placing.yl=resYieldAt(ptyp,g.x,g.z);if(pendingBuild)$('bdesc').textContent=helpText(ptyp)+(placing.yl>=1?' Tady: PLNÝ výkon.':' Tady: poloviční výkon.');}}
      }
      placing.ghost.material.color.setHex(placing.ok?(placing.yl<1?0xffc040:0x3de6d3):0xff5a4a);
    }
  }
  rsZoneFrame();zonFrame();brgFrame(rdt);metFrame();fldFrame(rdt);visFrame(rdt);landmarksFrame(rdt);game6Frame(rdt);flushBuildings();treeLodFrame();envUFrame();propsFrame();flushTrees();fxFrame();auFrame(rdt);
  // během načítání modelů v menu na velmi pomalém zařízení (snímek > 100 ms) se nevykresluje každý snímek: parsování a pečení (ugCpu) se střídá se snímky
  // a každý vykreslený snímek by ho zdržel o celou svou dobu. Za bitvy a na běžném stroji (snímek pod 100 ms) se vykresluje vždy.
  // Při přeskočení odhad doby snímku klesá, takže jeden pomalý snímek nevypne vykreslování na celou dobu načítání.
  // na nízké kvalitě (telefon, slabý notebook) se kulisa za hlavním menu vykresluje nejvýš ~11× za vteřinu: menu je skoro celé zakryté a baterie i GPU patří načítání
  if(state==='menu'&&LOWQ&&now-RFAT<90){/* přeskočit */}else if(state!=='play'&&UGQ.n>0&&RFMS>100&&now-RFAT<RFMS*2){RFMS*=.85;}else{var rf0=performance.now();renderFrame();RFMS=performance.now()-rf0;RFAT=now;}
  drawOverlay();
  miniT+=rdt;if(miniT>.15){miniT=0;drawMini();}
  uiT+=rdt;if(uiT>.2){uiT=0;updateUI();}
}
// ================= DENNÍ BITVA =================
// Každý den jedna rychlá bitva určená datem (Europe/Prague), stejná pro všechny. Parametry čistou funkcí z hashe data (vlastní FNV + mulberry, ne SRND ani Math.random).
// Start nastaví výsek, frakci, soupeře, režim a SIMSEED; přes reload (jiný výsek) nese příznak `daily` v #boot. newGame volá dailyBegin(), ten příznak vyhodnotí.
var DLYKEYS=['klasik','zbraslav','chuchle','libus','brezany','stmesto','kacerov','barrandov','letnany','ruzyne'];
var DLYNAME={klasik:'Modřany a Točná',zbraslav:'Zbraslav a Točná',chuchle:'Chuchle a Modřany',libus:'Libuš a Písnice',brezany:'Dolní Břežany a Točná',stmesto:'Staré Město',kacerov:'Kačerov',barrandov:'Barrandov',letnany:'Letňany',ruzyne:'Letiště Ruzyně'};
var DLYFAC={pra:'Pražský odboj',poust:'Pouštní klany'},DLYURL='https://pavelxrakusan.github.io/prazska-poust/?utm_campaign=daily',DLYFMT=null;
function dailyDay(){
  var o=window.__dailyDay;if(typeof o==='string'&&/^\d{4}-\d\d-\d\d$/.test(o))return o;   // jen pro testy
  try{if(!DLYFMT)DLYFMT=new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Prague',year:'numeric',month:'2-digit',day:'2-digit'});var d=DLYFMT.format(new Date());if(/^\d{4}-\d\d-\d\d$/.test(d))return d;}catch(_){}
  var n=new Date();return n.getFullYear()+'-'+('0'+(n.getMonth()+1)).slice(-2)+'-'+('0'+n.getDate()).slice(-2);
}
function dailyHash(str){var h=0x811c9dc5,i;for(i=0;i<str.length;i++){h^=str.charCodeAt(i);h=Math.imul(h,0x01000193);}return h>>>0;}
function dailyParams(day){
  var a=dailyHash('pp-daily-'+day)|0;
  function r(){a=(a+0x6D2B79F5)|0;var t=Math.imul(a^(a>>>15),1|a);t=(t+Math.imul(t^(t>>>7),61|t))^t;return ((t^(t>>>14))>>>0)/4294967296;}
  var win=DLYKEYS[Math.floor(r()*DLYKEYS.length)],fac=r()<.5?'pra':'poust',seed=Math.floor(r()*4294967296)>>>0;
  return {day:day,win:win,winName:DLYNAME[win],fac:fac,seed:seed,diff:'normal',nen:1,mis:0};
}
function dailyFmtDate(day){return (+day.slice(8,10))+'. '+(+day.slice(5,7))+'. '+day.slice(0,4);}
function dailyFmtT(s){s=Math.max(0,Math.round(s));var m=Math.floor(s/60),q=s%60;return m+':'+(q<10?'0':'')+q;}
function dailyLossTxt(n){return n+' '+(n===1?'jednotka':n>=2&&n<=4?'jednotky':'jednotek');}
// nejlepší vítězství dne v localStorage (pp_daily = {day,time,losses}), tvar se při čtení ověřuje
function dailyBestGet(){try{var o=JSON.parse(localStorage.getItem('pp_daily')||'null');if(o&&typeof o==='object'&&typeof o.day==='string'&&/^\d{4}-\d\d-\d\d$/.test(o.day)&&typeof o.time==='number'&&isFinite(o.time)&&o.time>=0&&o.time<=86400&&typeof o.losses==='number'&&isFinite(o.losses)&&o.losses>=0&&o.losses<=100000)return {day:o.day,time:Math.round(o.time),losses:Math.round(o.losses)};}catch(_){}return null;}
function dailyBestToday(){var b=dailyBestGet();return b&&b.day===dailyDay()?b:null;}
function dailyBetter(t,l,b){return !b||t<b.time||(t===b.time&&l<b.losses);}
function dailyBestSet(day,t,l){try{localStorage.setItem('pp_daily',JSON.stringify({day:day,time:t,losses:l}));}catch(_){}}
function dailyShareTxt(day,name,t,l){return 'Pražská poušť · Denní bitva '+dailyFmtDate(day)+' ('+name+'): vítězství za '+dailyFmtT(t)+', ztráty '+l;}
function dailyBegin(){   // z newGame (70): vyhodnotí příznak denní bitvy (z dailyStart, nebo z #boot po reloadu výseku)
  var P=null;
  if(DAILY.arm)P=DAILY.p;
  // #boot: až auto start po načtení (MREADY); úvodní scéna menu (první newGame v 99-start) příznak nespotřebuje
  else if(MREADY&&!DAILY.bootUsed&&BOOT&&BOOT.auto&&BOOT.daily&&typeof BOOT.daily.day==='string'&&BOOT.daily.day===dailyDay()){P=dailyParams(BOOT.daily.day);if(!sameWin(winOf(WINS[P.win]||WINS.klasik,2000)))P=null;}   // výsek z #boot musí sedět s dnešním (ručně upravený odkaz = běžná bitva)
  if(MREADY)DAILY.bootUsed=true;
  DAILY.arm=false;DAILY.run=!!P;
  if(!P)return;
  DAILY.p=P;DAILY.day=P.day;DAILY.sub=null;DAILY.share='';
  SIMSEED=P.seed;MISSEL=null;CAMPI=-1;C2RUN=false;STGB=null;menuFac=P.fac;diff=P.diff;$('mis').value='0';if($('nen'))$('nen').value='1';
}
function dailyStart(){
  if(MP.on)return;if(!MREADY){loadNote();return;}
  var P=dailyParams(dailyDay());DAILY.p=P;DAILY.arm=true;
  CAMPI=-1;MISSEL=null;C2RUN=false;STGB=null;STGP=null;menuFac=P.fac;diff=P.diff;
  if($('win'))$('win').value=P.win;$('mis').value='0';if($('nen'))$('nen').value='1';
  document.querySelectorAll('[data-fc]').forEach(function(q){q.className='fc'+(q.dataset.fc===menuFac?' on':'');});
  document.querySelectorAll('[data-df]').forEach(function(q){q.className='tb'+(q.dataset.df===diff?' on':'');});
  var ww=winOf(WINS[P.win]||WINS.klasik,2000);
  if(!sameWin(ww)){rebootTo(ww,{auto:1,daily:{day:P.day}});return;}
  newGame();state='play';hideMenu();
}
function dailyErrTxt(){return 'Žebříček zatím není k dispozici.';}
function dailyLoad(){
  if(DAILY.busy)return;var day=dailyDay();DAILY.busy=true;DAILY.err='';DAILY.rank=null;
  sbReq('/rest/v1/daily_scores?select=nick,time_s,losses,kills,user_id&day=eq.'+encodeURIComponent(day)+'&order=time_s.asc,losses.asc&limit=20').then(function(rows){
    DAILY.rows=Array.isArray(rows)?rows:[];
    if(!SB.s)return null;
    return sbFresh().then(function(){return sbReq('/rest/v1/rpc/daily_rank',{m:'POST',auth:true,body:{p_day:day}});}).then(function(r){DAILY.rank=typeof r==='number'?r:null;}).catch(function(){DAILY.rank=null;});
  }).catch(function(){DAILY.rows=null;DAILY.err=dailyErrTxt();}).then(function(){DAILY.busy=false;dailyBoardPaint();});
}
function dailyBoardHTML(){
  if(DAILY.err)return '<p class="note">'+esc(DAILY.err)+'</p>';
  if(DAILY.rows===null)return '<p class="note">Načítám žebříček…</p>';
  if(!DAILY.rows.length)return '<p class="note">Dnes zatím nikdo nevyhrál. Buď první.</p>';
  var me=SB.s?SB.s.uid:null,h='<ol class="dlyl">',rk=0,pv=null;
  DAILY.rows.forEach(function(r,i){if(!r||typeof r.time_s!=='number')return;if(!pv||pv.time_s!==r.time_s||pv.losses!==r.losses)rk=i+1;pv=r;h+='<li'+(me&&r.user_id===me?' class="me"':'')+'><span>'+rk+'.</span><b>'+esc(String(r.nick||'Hráč'))+'</b><span>'+dailyFmtT(r.time_s)+'</span><span>ztráty '+(+r.losses||0)+'</span></li>';});
  h+='</ol>';
  if(DAILY.rank)h+='<p class="note">Tvoje pořadí dnes: <b>'+(+DAILY.rank)+'.</b></p>';
  return h;
}
function dailyBoardPaint(){if(MTAB!=='daily')return;var el=$('dlyb');if(el)el.innerHTML=dailyBoardHTML();}
function dailyTabHTML0(){return dailyTabHTML1()+weeklyTabHTML();}
function dailyTabHTML1(){
  var P=dailyParams(dailyDay()),b=dailyBestToday(),h='<p class="lead">Jedna bitva denně, stejná pro všechny hráče: stejné místo, strana i semínko. Vyhraj co nejrychleji a s co nejmenšími ztrátami, hrát můžeš kolikrát chceš a do žebříčku se počítá tvůj nejlepší čas dne.</p>';
  h+='<div class="tiles"><div class="tile"><b>'+esc(dailyFmtDate(P.day))+'</b><span>dnešní bitva</span></div><div class="tile"><b>'+esc(P.winName)+'</b><span>místo bitvy</span></div><div class="tile"><b>'+esc(DLYFAC[P.fac])+'</b><span>hraješ za tuto stranu, 1 soupeř, střední obtížnost</span></div></div>';
  h+='<div class="ctas"><button class="cta pri" data-dly="play">Hrát dnešní bitvu<small>'+esc(P.winName)+' · '+esc(DLYFAC[P.fac])+'</small></button>'+(b?'<button class="cta" data-dly="share">Sdílet výsledek<small id="dlyshm">nejlepší dnes: '+dailyFmtT(b.time)+'</small></button>':'')+'</div>';
  h+='<p class="note">'+(b?'Tvoje nejlepší vítězství dnes: <b>'+dailyFmtT(b.time)+'</b>, ztráty '+b.losses+'.':'Dnes jsi ještě nevyhrál.')+'</p>';
  if(!SB.s)h+='<p class="note">Do žebříčku se zapisují jen přihlášení hráči (účet je stejný jako pro kampaň). <button class="tb" data-t="forum">Přihlásit se</button></p>';
  h+='<h3>Žebříček dne</h3><div id="dlyb">'+dailyBoardHTML()+'</div>';
  return h;
}
function dailyShare(){
  var txt=DAILY.share||'',el=$('dlyshm')||$('dlyshm2');
  if(!txt){var b=dailyBestToday();if(!b)return;var P=dailyParams(b.day);txt=dailyShareTxt(b.day,P.winName,b.time,b.losses);}
  var say=function(m){var e=$('dlyshm')||$('dlyshm2');if(e)e.textContent=m;};
  var full=txt+' '+DLYURL;
  if(typeof navigator.share==='function'){navigator.share({text:full}).then(function(){say('Sdíleno');}).catch(function(e){if(e&&e.name==='AbortError')return;dailyCopy(full,say);});}
  else dailyCopy(full,say);
}
function dailyCopy(full,say){
  if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(full).then(function(){say('Zkopírováno');}).catch(function(){say('Zkopírování se nepodařilo.');});
  else say('Zkopírování se nepodařilo.');
}
function dailyErrSub(e){var m=String(e&&e.message||'');if(/rate_limit/.test(m))return 'Zápis do žebříčku je příliš brzy po předchozím, zkus to později.';if(/not_authenticated|nepřihlášen|JWT/i.test(m))return 'Přihlášení vypršelo, přihlas se znovu (záložka Vzkazy nebo Kampaň).';return dailyErrTxt()+' Výsledek zůstává uložený jen u tebe.';}
function dailySubmit(day,t,l,k){
  var say=function(m){DAILY.sub=m;var el=$('dlysub');if(el&&state==='over'&&DAILY.run&&DAILY.day===day)el.textContent=m;};
  if(!SB.s)return 'Do žebříčku se zapisují jen přihlášení hráči. Přihlásit se můžeš v záložce Vzkazy nebo Kampaň.';
  if(t<60)return 'Tak rychlé vítězství se do žebříčku nezapisuje.';
  if(t>7200)return 'Bitvy delší než dvě hodiny se do žebříčku nezapisují.';
  var hs='';try{hs=(stateHash()>>>0).toString(16);}catch(_){}
  sbFresh().then(function(){return sbReq('/rest/v1/rpc/daily_submit',{m:'POST',auth:true,body:{p_day:day,p_time:t,p_losses:l,p_kills:k,p_hash:hs}});}).then(function(r){DAILY.rows=null;say('Zapsáno do žebříčku'+(typeof r==='number'?': dnes jsi '+r+'.':'.'));}).catch(function(e){say(dailyErrSub(e));});
  return 'Zapisuji do žebříčku…';
}
function dailyEnd(win,reason,st){   // HTML obrazovky výsledku (z endGame v 70)
  var P=DAILY.p||dailyParams(DAILY.day),t=Math.round(time),l=RSTAT[0],k=RSTAT[1],h;
  if(!win){
    return '<p>Denní bitva se tentokrát nepovedla'+(reason==='disc'?'':'. Zkus to znovu, pokusů je neomezeně')+'. Porážka se do žebříčku nezapisuje.</p>'+st+'<div class="ctas"><button class="cta pri" data-dly="play">Hrát znovu<small>stejná denní bitva</small></button><button class="cta" data-t="daily">Žebříček</button><button class="cta" data-t="home">Hlavní menu</button></div>';
  }
  var prev=dailyBestGet();if(prev&&prev.day!==DAILY.day)prev=null;var rec=dailyBetter(t,l,prev);
  if(rec)dailyBestSet(DAILY.day,t,l);
  DAILY.share=dailyShareTxt(DAILY.day,P.winName,t,l);
  var sub=dailySubmit(DAILY.day,t,l,k);
  h='<p>Vítězství v denní bitvě ('+esc(dailyFmtDate(DAILY.day))+', '+esc(P.winName)+') za <b>'+dailyFmtT(t)+'</b>, ztráty '+esc(dailyLossTxt(l))+'.</p>'+st;
  h+='<p class="note">'+(rec?'Nový osobní rekord dne!':'Tvůj nejlepší čas dne: '+dailyFmtT(prev.time)+', ztráty '+prev.losses+'.')+'</p><p class="note" id="dlysub">'+esc(sub)+'</p>';
  h+='<div class="ctas"><button class="cta pri" data-dly="share">Sdílet výsledek<small id="dlyshm2">pošli to kamarádům</small></button><button class="cta" data-dly="play">Hrát znovu<small>stejná denní bitva</small></button><button class="cta" data-t="daily">Žebříček</button><button class="cta" data-t="home">Hlavní menu</button></div>';
  return h;
}
$('mb').addEventListener('click',function(ev){var b=ev.target.closest('button');if(!b||!b.dataset.dly)return;
  if(b.dataset.dly==='play')dailyStart();else if(b.dataset.dly==='share')dailyShare();
});
window.__daily={params:dailyParams,day:dailyDay,state:DAILY,start:dailyStart};
// ================= TÝDENNÍ VÝZVA =================
// Každý týden (pondělí–neděle, Europe/Prague) jedna bitva se zvláštním pravidlem, stejná pro všechny. Parametry čistou funkcí z data pondělí (sůl 'pp-weekly-'+ws, vlastní hash, ne SRND ani Math.random).
// Pravidlo platí přes globální WKRULE (00-zaklad): pechota (reqOk/execCmd), tezka (diff), dva (nen=2), chudoba (kredity v newGame 70), blesk (update 65: po 1200 s porážka). Mimo výzvu je WKRULE vždy null.
var WKRULES={
  pechota:{n:'Jen pěchota',d:'Nesmíš vyrábět vozidla ani letectvo, jen pěchotu a sběrače.'},
  tezka:{n:'Těžká obtížnost',d:'Soupeř hraje na těžkou obtížnost.'},
  dva:{n:'Dva soupeři',d:'Proti sobě jsou tři strany, musíš zničit oba soupeře.'},
  chudoba:{n:'Skromný začátek',d:'Začínáš jen s 350 cukru místo 700.'},
  blesk:{n:'Blesková válka',d:'Vyhraj do 20 minut, jinak je to porážka.'}
},WKKEYS=['pechota','tezka','dva','chudoba','blesk'],WKURL='https://pavelxrakusan.github.io/prazska-poust/?utm_campaign=weekly';
function weeklyAddDays(ws,n){var d=new Date(Date.UTC(+ws.slice(0,4),+ws.slice(5,7)-1,+ws.slice(8,10)+n));return d.getUTCFullYear()+'-'+('0'+(d.getUTCMonth()+1)).slice(-2)+'-'+('0'+d.getUTCDate()).slice(-2);}
function weeklyMonday(day){var d=new Date(Date.UTC(+day.slice(0,4),+day.slice(5,7)-1,+day.slice(8,10))),dow=(d.getUTCDay()+6)%7;return weeklyAddDays(day,-dow);}
function weeklyWs(){
  var o=window.__weeklyWs;if(typeof o==='string'&&/^\d{4}-\d\d-\d\d$/.test(o))return o;   // jen pro testy
  return weeklyMonday(dailyDay());
}
function weeklyParams(ws){
  var a=dailyHash('pp-weekly-'+ws)|0;
  function r(){a=(a+0x6D2B79F5)|0;var t=Math.imul(a^(a>>>15),1|a);t=(t+Math.imul(t^(t>>>7),61|t))^t;return ((t^(t>>>14))>>>0)/4294967296;}
  var rule=WKKEYS[Math.floor(r()*WKKEYS.length)],win=DLYKEYS[Math.floor(r()*DLYKEYS.length)],fac=r()<.5?'pra':'poust',seed=Math.floor(r()*4294967296)>>>0;
  return {ws:ws,win:win,winName:DLYNAME[win],fac:fac,seed:seed,rule:rule,ruleName:WKRULES[rule].n,ruleDesc:WKRULES[rule].d,diff:rule==='tezka'?'hard':'normal',nen:rule==='dva'?2:1};
}
function weeklyEndTxt(ws){var e=weeklyAddDays(ws,6);return 'do neděle '+dailyFmtDate(e);}
function weeklyBestGet(){try{var o=JSON.parse(localStorage.getItem('pp_weekly')||'null');if(o&&typeof o==='object'&&typeof o.ws==='string'&&/^\d{4}-\d\d-\d\d$/.test(o.ws)&&typeof o.time==='number'&&isFinite(o.time)&&o.time>=0&&o.time<=86400&&typeof o.losses==='number'&&isFinite(o.losses)&&o.losses>=0&&o.losses<=100000)return {ws:o.ws,time:Math.round(o.time),losses:Math.round(o.losses)};}catch(_){}return null;}
function weeklyBestNow(){var b=weeklyBestGet();return b&&b.ws===weeklyWs()?b:null;}
function weeklyBestSet(ws,t,l){try{localStorage.setItem('pp_weekly',JSON.stringify({ws:ws,time:t,losses:l}));}catch(_){}}
function weeklyShareTxt(P,t,l){return 'Pražská poušť · Týdenní výzva „'+P.ruleName+'“ ('+P.winName+'): vítězství za '+dailyFmtT(t)+', ztráty '+l;}
function weeklyBegin(){   // z newGame (70): vyhodnotí příznak týdenní výzvy (z weeklyStart, nebo z #boot po reloadu výseku), jinak WKRULE=null
  var P=null;
  if(WEEKLY.arm)P=WEEKLY.p;
  else if(MREADY&&!WEEKLY.bootUsed&&BOOT&&BOOT.auto&&BOOT.weekly&&typeof BOOT.weekly.ws==='string'&&BOOT.weekly.ws===weeklyWs()){P=weeklyParams(BOOT.weekly.ws);if(!sameWin(winOf(WINS[P.win]||WINS.klasik,P.nen===2?3000:2000)))P=null;}
  if(MREADY)WEEKLY.bootUsed=true;
  WEEKLY.arm=false;
  if(MP.on||(DAILY.run&&!P))P=null;
  WEEKLY.run=!!P;WKRULE=P?P.rule:null;
  if(!P)return;
  DAILY.run=false;   // denní a týdenní se vylučují
  WEEKLY.p=P;WEEKLY.ws=P.ws;WEEKLY.sub=null;WEEKLY.share='';
  SIMSEED=P.seed;MISSEL=null;CAMPI=-1;C2RUN=false;STGB=null;menuFac=P.fac;diff=P.diff;$('mis').value='0';if($('nen'))$('nen').value=String(P.nen);
}
function weeklyStart(){
  if(MP.on)return;if(!MREADY){loadNote();return;}
  var P=weeklyParams(weeklyWs());WEEKLY.p=P;WEEKLY.arm=true;DAILY.arm=false;
  CAMPI=-1;MISSEL=null;C2RUN=false;STGB=null;STGP=null;menuFac=P.fac;diff=P.diff;
  if($('win'))$('win').value=P.win;$('mis').value='0';if($('nen'))$('nen').value=String(P.nen);
  document.querySelectorAll('[data-fc]').forEach(function(q){q.className='fc'+(q.dataset.fc===menuFac?' on':'');});
  document.querySelectorAll('[data-df]').forEach(function(q){q.className='tb'+(q.dataset.df===diff?' on':'');});
  var ww=winOf(WINS[P.win]||WINS.klasik,P.nen===2?3000:2000);
  if(!sameWin(ww)){rebootTo(ww,{auto:1,weekly:{ws:P.ws}});return;}
  newGame();state='play';hideMenu();
}
function weeklyLoad(){
  if(WEEKLY.busy)return;var ws=weeklyWs();WEEKLY.busy=true;WEEKLY.err='';WEEKLY.rank=null;
  sbReq('/rest/v1/weekly_scores?select=nick,time_s,losses,kills,user_id&ws=eq.'+encodeURIComponent(ws)+'&order=time_s.asc,losses.asc&limit=20').then(function(rows){
    WEEKLY.rows=Array.isArray(rows)?rows:[];
    if(!SB.s)return null;
    return sbFresh().then(function(){return sbReq('/rest/v1/rpc/weekly_rank',{m:'POST',auth:true,body:{p_ws:ws}});}).then(function(r){WEEKLY.rank=typeof r==='number'?r:null;}).catch(function(){WEEKLY.rank=null;});
  }).catch(function(){WEEKLY.rows=null;WEEKLY.err=dailyErrTxt();}).then(function(){WEEKLY.busy=false;weeklyBoardPaint();});
}
function weeklyBoardHTML(){
  if(WEEKLY.err)return '<p class="note">'+esc(WEEKLY.err)+'</p>';
  if(WEEKLY.rows===null)return '<p class="note">Načítám žebříček…</p>';
  if(!WEEKLY.rows.length)return '<p class="note">Tento týden zatím nikdo nevyhrál. Buď první.</p>';
  var me=SB.s?SB.s.uid:null,h='<ol class="dlyl">',rk=0,pv=null;
  WEEKLY.rows.forEach(function(r,i){if(!r||typeof r.time_s!=='number')return;if(!pv||pv.time_s!==r.time_s||pv.losses!==r.losses)rk=i+1;pv=r;h+='<li'+(me&&r.user_id===me?' class="me"':'')+'><span>'+rk+'.</span><b>'+esc(String(r.nick||'Hráč'))+'</b><span>'+dailyFmtT(r.time_s)+'</span><span>ztráty '+(+r.losses||0)+'</span></li>';});
  h+='</ol>';
  if(WEEKLY.rank)h+='<p class="note">Tvoje pořadí tento týden: <b>'+(+WEEKLY.rank)+'.</b></p>';
  return h;
}
function weeklyBoardPaint(){if(MTAB!=='daily')return;var el=$('wkb');if(el)el.innerHTML=weeklyBoardHTML();}
function weeklyTabHTML(){
  var ws=weeklyWs(),P=weeklyParams(ws),b=weeklyBestNow(),h='<h3>Týdenní výzva</h3><p class="lead">Jednou týdně jedna bitva se zvláštním pravidlem, stejná pro všechny. Platí '+esc(weeklyEndTxt(ws))+'.</p>';
  h+='<div class="tiles"><div class="tile"><b>'+esc(P.ruleName)+'</b><span>pravidlo týdne: '+esc(P.ruleDesc)+'</span></div><div class="tile"><b>'+esc(P.winName)+'</b><span>místo bitvy</span></div><div class="tile"><b>'+esc(DLYFAC[P.fac])+'</b><span>hraješ za tuto stranu, '+(P.nen===2?'2 soupeři':'1 soupeř')+', '+(P.diff==='hard'?'těžká':'střední')+' obtížnost</span></div></div>';
  h+='<div class="ctas"><button class="cta pri" data-wk="play">Hrát týdenní výzvu<small>'+esc(P.ruleName)+' · '+esc(P.winName)+'</small></button>'+(b?'<button class="cta" data-wk="share">Sdílet výsledek<small id="wkshm">nejlepší týdne: '+dailyFmtT(b.time)+'</small></button>':'')+'</div>';
  h+='<p class="note">'+(b?'Tvoje nejlepší vítězství týdne: <b>'+dailyFmtT(b.time)+'</b>, ztráty '+b.losses+'.':'Tento týden jsi ještě nevyhrál.')+'</p>';
  h+='<h3>Žebříček týdne</h3><div id="wkb">'+weeklyBoardHTML()+'</div>';
  return h;
}
function weeklyShare(){
  var txt=WEEKLY.share||'';
  if(!txt){var b=weeklyBestNow();if(!b)return;txt=weeklyShareTxt(weeklyParams(b.ws),b.time,b.losses);}
  var say=function(m){var e=$('wkshm')||$('wkshm2');if(e)e.textContent=m;};
  var full=txt+' '+WKURL;
  if(typeof navigator.share==='function'){navigator.share({text:full}).then(function(){say('Sdíleno');}).catch(function(e){if(e&&e.name==='AbortError')return;dailyCopy(full,say);});}
  else dailyCopy(full,say);
}
function weeklySubmit(ws,t,l,k){
  var say=function(m){WEEKLY.sub=m;var el=$('wksub');if(el&&state==='over'&&WEEKLY.run&&WEEKLY.ws===ws)el.textContent=m;};
  if(!SB.s)return 'Do žebříčku se zapisují jen přihlášení hráči. Přihlásit se můžeš v záložce Vzkazy nebo Kampaň.';
  if(t<60)return 'Tak rychlé vítězství se do žebříčku nezapisuje.';
  if(t>7200)return 'Bitvy delší než dvě hodiny se do žebříčku nezapisují.';
  var hs='';try{hs=(stateHash()>>>0).toString(16);}catch(_){}
  sbFresh().then(function(){return sbReq('/rest/v1/rpc/weekly_submit',{m:'POST',auth:true,body:{p_ws:ws,p_time:t,p_losses:l,p_kills:k,p_hash:hs}});}).then(function(r){WEEKLY.rows=null;say('Zapsáno do žebříčku'+(typeof r==='number'?': tento týden jsi '+r+'.':'.'));}).catch(function(e){say(dailyErrSub(e));});
  return 'Zapisuji do žebříčku…';
}
function weeklyEnd(win,reason,st){   // HTML obrazovky výsledku (z endGame v 70)
  var P=WEEKLY.p||weeklyParams(WEEKLY.ws),t=Math.round(time),l=RSTAT[0],k=RSTAT[1],h;
  if(!win){
    return '<p>'+(reason==='time'?'Čas vypršel, blesková válka se musí vyhrát do 20 minut':'Týdenní výzva se tentokrát nepovedla'+(reason==='disc'?'':'. Zkus to znovu, pokusů je neomezeně'))+'. Porážka se do žebříčku nezapisuje.</p>'+st+'<div class="ctas"><button class="cta pri" data-wk="play">Hrát znovu<small>stejná týdenní výzva</small></button><button class="cta" data-t="daily">Žebříček</button><button class="cta" data-t="home">Hlavní menu</button></div>';
  }
  var prev=weeklyBestGet();if(prev&&prev.ws!==WEEKLY.ws)prev=null;var rec=dailyBetter(t,l,prev);
  if(rec)weeklyBestSet(WEEKLY.ws,t,l);
  WEEKLY.share=weeklyShareTxt(P,t,l);
  var sub=weeklySubmit(WEEKLY.ws,t,l,k);
  h='<p>Vítězství v týdenní výzvě „'+esc(P.ruleName)+'“ ('+esc(P.winName)+') za <b>'+dailyFmtT(t)+'</b>, ztráty '+esc(dailyLossTxt(l))+'.</p>'+st;
  h+='<p class="note">'+(rec?'Nový osobní rekord týdne!':'Tvůj nejlepší čas týdne: '+dailyFmtT(prev.time)+', ztráty '+prev.losses+'.')+'</p><p class="note" id="wksub">'+esc(sub)+'</p>';
  h+='<div class="ctas"><button class="cta pri" data-wk="share">Sdílet výsledek<small id="wkshm2">pošli to kamarádům</small></button><button class="cta" data-wk="play">Hrát znovu<small>stejná týdenní výzva</small></button><button class="cta" data-t="daily">Žebříček</button><button class="cta" data-t="home">Hlavní menu</button></div>';
  return h;
}
$('mb').addEventListener('click',function(ev){var b=ev.target.closest('button');if(!b||!b.dataset.wk)return;
  if(b.dataset.wk==='play')weeklyStart();else if(b.dataset.wk==='share')weeklyShare();
});
(function(){var s=$('dlyS');if(s){var P=dailyParams(dailyDay()),W=weeklyParams(weeklyWs());s.textContent='dnes: '+P.winName+' · týden: '+W.ruleName;}})();
window.__weekly={params:weeklyParams,ws:weeklyWs,state:WEEKLY,start:weeklyStart};
window.__ppLoaded.push('85-menu-mp');
