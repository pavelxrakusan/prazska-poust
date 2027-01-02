'use strict';
// Pražská poušť (beta) – jádro hry, část 70-ui-mlha-sektory: SVG ikony, překryv, mlha války, sektory čtvrtí, průběh hry (newGame).
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ===== UI: vlastní SVG ikony =====
var ICO={
 metro:'<path d="M5 31V9h4l11 14L31 9h4v22h-4V17L20 31 9 17v14z"/>',
 hero:'<path d="M20 3l4.6 10.4L36 14.6l-8.6 7.6 2.6 11.2L20 27.6 10 33.4l2.6-11.2L4 14.6l11.4-1.2z"/>',
 hgren:'<circle cx="18" cy="24" r="10"/><path d="M22 10h6v5h-6z"/><path d="M27 8l6-4" stroke="currentColor" stroke-width="2.5" fill="none"/>',
 hrally:'<path d="M9 4v32h3V22h18l-4-6 4-6H12V4z"/>',
 hbarr:'<path d="M6 34h28v3H6z"/><path d="M10 30l18-18 4 4-18 18z"/><circle cx="31" cy="9" r="3"/><circle cx="22" cy="6" r="2"/>',
 hdash:'<path d="M4 30c8-2 12-10 16-18l4 4 6-10 2 14-4-3c-4 8-12 14-24 15z"/>',
 hvortex:'<path d="M20 6a14 14 0 1014 14h-4a10 10 0 11-10-10 6 6 0 016 6h-4a2 2 0 10-2 2v4a6 6 0 110-12z"/>',
 hworm:'<path d="M6 34c0-10 6-22 14-22s14 12 14 22h-6c0-7-4-14-8-14s-8 7-8 14z"/><circle cx="20" cy="18" r="2" fill="rgba(0,0,0,.5)"/>',
 power:'<path d="M23 3L9 22h9l-3 15 16-21h-9z"/>',
 dorm:'<path d="M4 20L20 6l16 14h-4v14H8V20z"/><path d="M16 34V24h8v10z" fill="rgba(0,0,0,.4)"/>',
 silo:'<path d="M20 3l5 9v14h-10V12z"/><path d="M13 26l-4 8h5zm14 0l4 8h-5z"/><path d="M6 36h28v2H6z"/>',
 drone:'<path d="M20 4l3 12 15 6v3l-15-2-1 9 5 3v2l-7-2-7 2v-2l5-3-1-9-15 2v-3l15-6z"/>',
 rain:'<path d="M12 22a8 8 0 0116-2 6 6 0 010 12H12a6 6 0 010-10z"/><path d="M14 34l-2 4M22 34l-2 4M30 34l-2 4" stroke="currentColor" stroke-width="2.5" fill="none"/>',
 dry:'<circle cx="20" cy="20" r="7"/><path d="M20 3v6M20 31v6M3 20h6M31 20h6M8 8l4 4M28 28l4 4M32 8l-4 4M12 28l-4 4" stroke="currentColor" stroke-width="2.5" fill="none"/>',
 move:'<path d="M20 4l12 14h-8v18h-8V18H8z"/>',
 atk:'<circle cx="20" cy="20" r="11" fill="none" stroke="currentColor" stroke-width="3"/><path d="M20 3v10M20 27v10M3 20h10M27 20h10" stroke="currentColor" stroke-width="3" fill="none"/>',
 hold:'<path d="M20 4l13 5v10c0 8-6 14-13 17C13 33 7 27 7 19V9z"/>',
 stop:'<rect x="9" y="9" width="22" height="22" rx="3"/>',
 nuke:'<circle cx="20" cy="20" r="4"/><path d="M20 4a16 16 0 0113.9 8L24 18a5 5 0 00-8 0L6.1 12A16 16 0 0120 4zM6.1 28L16 22a5 5 0 008 0l9.9 6A16 16 0 016.1 28z"/>',
 cr:'<path d="M20 3l11 11-11 23L9 14z"/><path d="M20 3v34M9 14h22" fill="none" stroke="rgba(0,0,0,.35)" stroke-width="1.4"/>',
 wa:'<path d="M20 3C14 12 8 19 8 26a12 12 0 0024 0c0-7-6-14-12-23z"/><path d="M14 27a6 6 0 006 6" fill="none" stroke="rgba(0,0,0,.35)" stroke-width="2"/>',
 fu:'<path d="M10 8h14l5 5v23H10z"/><rect x="13" y="3" width="8" height="5"/><path d="M26 6h8v6" fill="none" stroke="currentColor" stroke-width="2.6"/><path d="M20 17c-4 4-5 6-5 9a5 5 0 0010 0c0-3-1-5-5-9z" fill="#1a120b" opacity=".55"/>',
 pump:'<rect x="4" y="30" width="32" height="5" rx="1.5"/><rect x="7" y="17" width="12" height="13" rx="2"/><rect x="21" y="6" width="5" height="24"/><path d="M26 9h8v4h-4v5h-4z"/><path d="M31 20c-2.5 3-3 4.500-3 6a3 3 0 006 0c0-1.500-.5-3-3-6z"/>',
 depot:'<rect x="3" y="18" width="15" height="17" rx="4"/><rect x="21" y="11" width="16" height="24" rx="4"/><path d="M3 24h15M21 20h16M21 28h16" stroke="#1a120b" stroke-width="1.4" opacity=".5"/><path d="M10 18v-6h8M29 11V5" fill="none" stroke="currentColor" stroke-width="2.4"/>',
 pop:'<circle cx="20" cy="11" r="5"/><path d="M9 34v-7q0-8 11-8t11 8v7z"/>',
 flag:'<path d="M10 4v33h3V24h17l-4-8 4-8H13V4z"/>',
 sun:'<circle cx="20" cy="20" r="7"/><g stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M20 4v5M20 31v5M4 20h5M31 20h5M9 9l3.5 3.5M27.5 27.5L31 31M9 31l3.5-3.5M27.5 12.5L31 9"/></g>',
 moon:'<path d="M26 5a15 15 0 1 0 9 22A13 13 0 0 1 26 5z"/>',
 storm:'<path d="M5 13h22a4 4 0 1 0-4-4M5 21h28a4 4 0 1 1-4 4M5 29h16a3.5 3.5 0 1 1-3.5 3.5" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>',
 gear:'<path d="M17 3h6l1 4.5 3.6 1.5 4-2.4 4.2 4.2-2.4 4 1.5 3.6 4.5 1v6l-4.5 1-1.5 3.6 2.4 4-4.2 4.2-4-2.4-3.6 1.5-1 4.5h-6l-1-4.5-3.6-1.5-4 2.4-4.2-4.2 2.4-4L5.5 24 1 23v-6l4.5-1 1.5-3.6-2.4-4 4.2-4.2 4 2.4L12.4 7z" transform="translate(2 0) scale(.9)"/><circle cx="20" cy="20" r="5" fill="#1a120b"/>',
 harv:'<rect x="3" y="15" width="22" height="11" rx="1.5"/><path d="M25 19h7l4 5v6H25z"/><circle cx="11" cy="31" r="4.5"/><circle cx="30" cy="31" r="4.5"/><path d="M6 15l4-6h11l3 6z" opacity=".7"/>',
 soldier:'<circle cx="19" cy="9" r="5"/><path d="M10 35V24q0-8 9-8t9 8v11z"/><path d="M24 22l12-6v3l-12 7z"/>',
 rocket:'<circle cx="16" cy="10" r="5"/><path d="M7 35V25q0-8 9-8t9 8v10z"/><rect x="18" y="5" width="19" height="6" rx="2" transform="rotate(-14 18 8)"/><path d="M33 3l5 3-5 3z"/>',
 scout:'<path d="M3 26l4-9h13l5 4h10l3 5v4H3z"/><circle cx="10" cy="31" r="4.5"/><circle cx="31" cy="31" r="4.5"/><rect x="16" y="9" width="13" height="3" transform="rotate(-8 16 10)"/>',
 tank:'<rect x="3" y="26" width="34" height="8" rx="4"/><path d="M7 26l3-8h20l3 8z"/><rect x="14" y="10" width="14" height="8" rx="1.5"/><rect x="26" y="12" width="13" height="3"/>',
 htank:'<rect x="2" y="27" width="36" height="9" rx="4.5"/><path d="M5 27l3-8h24l3 8z"/><rect x="12" y="9" width="16" height="10" rx="2"/><rect x="26" y="10" width="13" height="2.6"/><rect x="26" y="15" width="13" height="2.6"/>',
 raider:'<path d="M3 27l3-9h9l4-4h8l3 6 7 3v4z"/><circle cx="10" cy="32" r="4.5"/><circle cx="31" cy="32" r="4.5"/><rect x="14" y="7" width="10" height="7" rx="1.5"/><path d="M24 8l12-3v4l-12 3z"/>',
 arty:'<rect x="3" y="24" width="29" height="8" rx="1.5"/><circle cx="9" cy="33" r="4"/><circle cx="26" cy="33" r="4"/><g transform="rotate(-38 14 24)"><rect x="12" y="4" width="4" height="22"/><rect x="18" y="4" width="4" height="22"/><rect x="24" y="4" width="4" height="22"/></g><rect x="30" y="18" width="8" height="10"/>',
 aav:'<rect x="3" y="26" width="34" height="8" rx="4"/><path d="M7 26l3-7h20l3 7z"/><g transform="rotate(-28 20 20)"><rect x="14" y="3" width="3.5" height="17"/><rect x="21" y="3" width="3.5" height="17"/></g>',
 mech:'<rect x="2" y="17" width="20" height="11" rx="1.5"/><path d="M22 20h7l4 5v5H22z"/><circle cx="9" cy="31" r="4.5"/><circle cx="27" cy="31" r="4.5"/><path d="M5 17L19 5l2 2.5L9 17z"/><path d="M19 5v9" stroke="currentColor" stroke-width="2" fill="none"/><path d="M17 14h4v3h-4z"/>',
 apc:'<path d="M2 28l4-11h24l7 6v5z"/><rect x="2" y="28" width="35" height="7" rx="3.5"/><rect x="14" y="10" width="9" height="7" rx="1.5"/><rect x="22" y="12" width="12" height="2.6"/><rect x="8" y="20" width="4" height="4" fill="#1a120b" opacity=".5"/><rect x="15" y="20" width="4" height="4" fill="#1a120b" opacity=".5"/>',
 medic:'<circle cx="15" cy="9" r="5"/><path d="M6 35V24q0-8 9-8t9 8v11z"/><rect x="22" y="18" width="16" height="16" rx="2"/><path d="M28.5 20.5h3v4.5h4.5v3h-4.5v4.5h-3V28H24v-3h4.5z" fill="#1a120b" opacity=".6"/>',
 engi:'<path d="M11 9a8 8 0 0116 0z"/><rect x="9" y="8" width="20" height="2.5" rx="1"/><path d="M8 35V24q0-8 11-8t11 8v11z"/><path d="M33 14a5 5 0 00-6 6l-6 6 2.5 2.5 6-6a5 5 0 006-6l-3 3-2.5-.5-.5-2.5z"/>',
 sniper:'<circle cx="12" cy="11" r="5"/><path d="M3 35V25q0-8 9-8t9 8v10z"/><rect x="12" y="17" width="27" height="2.6" transform="rotate(-10 12 18)"/><rect x="20" y="11" width="9" height="4" rx="1.5" transform="rotate(-10 20 13)"/>',
 apcin:'<path d="M3 27l4-10h22l7 6v4z"/><rect x="3" y="27" width="33" height="7" rx="3.5"/><path d="M20 3v9h-5l6 6 6-6h-5V3z"/>',
 apcout:'<path d="M3 27l4-10h22l7 6v4z"/><rect x="3" y="27" width="33" height="7" rx="3.5"/><path d="M20 18V9h-5l6-6 6 6h-5v9z"/>',
 heli:'<ellipse cx="18" cy="22" rx="11" ry="7"/><path d="M27 20l11-4v4l-11 5z"/><path d="M4 11h28M18 11v5" stroke="currentColor" stroke-width="2.6" fill="none"/><path d="M10 31h16" stroke="currentColor" stroke-width="2.4"/>',
 hq:'<path d="M4 34V16l8-6v-6l8 5 8-5v6l8 6v18z"/><rect x="16" y="22" width="8" height="12" fill="#1a120b" opacity=".55"/>',
 barracks:'<path d="M3 34V19l17-12 17 12v15z"/><path d="M17 34V25h6v9" fill="#1a120b" opacity=".55"/><path d="M20 7V2h8l-2 2.5 2 2.5h-8" opacity=".9"/>',
 refinery:'<rect x="4" y="20" width="14" height="14" rx="2"/><rect x="21" y="14" width="14" height="20" rx="2"/><rect x="26" y="4" width="4" height="10"/><path d="M4 20h14M21 20h14" stroke="#1a120b" stroke-width="1.4" opacity=".5"/>',
 factory:'<path d="M3 34V16l9 6v-6l9 6v-6l9 6V8h7v26z"/><rect x="27" y="26" width="6" height="8" fill="#1a120b" opacity=".55"/>',
 radar:'<path d="M6 18a15 15 0 0 1 28 0z"/><rect x="18" y="18" width="4" height="12"/><rect x="10" y="30" width="20" height="5" rx="1.5"/><circle cx="20" cy="7" r="2.4"/>',
 repair:'<path d="M31 4a8 8 0 0 0-9 11L6 31a3.5 3.5 0 0 0 5 5l16-16a8 8 0 0 0 11-9l-5 5-4-1-1-4z"/>',
 mg:'<rect x="6" y="26" width="28" height="9" rx="2"/><rect x="12" y="15" width="16" height="11" rx="2"/><rect x="26" y="18" width="12" height="3"/>',
 rturret:'<rect x="6" y="27" width="28" height="8" rx="2"/><rect x="11" y="16" width="18" height="11" rx="2"/><g transform="rotate(-20 20 16)"><rect x="9" y="6" width="22" height="4.5" rx="2"/><rect x="9" y="12" width="22" height="4.5" rx="2" opacity=".7"/></g>',
 aa:'<rect x="6" y="28" width="28" height="7" rx="2"/><rect x="12" y="19" width="16" height="9" rx="2"/><g transform="rotate(-24 20 19)"><rect x="13" y="3" width="4" height="17"/><rect x="22" y="3" width="4" height="17"/></g>',
 heliport:'<circle cx="20" cy="20" r="16" fill="none" stroke="currentColor" stroke-width="3"/><path d="M13 11h4v6h6v-6h4v18h-4v-7h-6v7h-4z"/>',
 airbase:'<path d="M3 30h34v4H3z"/><path d="M6 30V18l14-9 14 9v12h-5V20L20 14 11 20v10z"/><path d="M17 30v-7h6v7z"/>',
 strike:'<path d="M20 3l3 11 14 9v4l-14-3-1 9 4 3v2l-6-1-6 1v-2l4-3-1-9-14 3v-4l14-9z"/>',
 hcarrier:'<rect x="9" y="17" width="22" height="9" rx="4"/><path d="M31 19h8v3l-8 3zM3 11h34M20 11v6" stroke="currentColor" stroke-width="2.6" fill="none"/><path d="M12 31h16" stroke="currentColor" stroke-width="2.4"/>',
 recon:'<path d="M20 5l2 9 15 7v3l-15-3-1 8 4 3v2l-5-1-5 1v-2l4-3-1-8-15 3v-3l15-7z"/><circle cx="20" cy="17" r="2.5" fill="#1a1a1a"/>',
 army:'<circle cx="12" cy="11" r="4"/><circle cx="28" cy="11" r="4"/><path d="M4 32v-6q0-6 8-6t8 6v6zM20 32v-6q0-6 8-6t8 6v6z"/>',
 warn:'<path d="M20 4L37 34H3z" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/><path d="M18.5 15h3v10h-3z"/><circle cx="20" cy="29" r="2"/>',
 radio:'<path d="M6 16h28v18H6z" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/><path d="M12 16L30 5" stroke="currentColor" stroke-width="3" stroke-linecap="round"/><circle cx="15" cy="25" r="4"/><path d="M23 22h7M23 28h7" stroke="currentColor" stroke-width="2.4"/>',
 menu:'<path d="M6 10h28M6 20h28M6 30h28" stroke="currentColor" stroke-width="3.6" stroke-linecap="round"/>',
 none:'<circle cx="20" cy="20" r="14" fill="none" stroke="currentColor" stroke-width="2.5" stroke-dasharray="4 4"/>'
};
// barvy pro canvas (popisky, minimapa) se čtou z tokenů v css/ui.css; záložní hodnoty = tytéž hexy
var UIT=(function(){var cs=getComputedStyle(document.documentElement);function g(n,d){var v=(cs.getPropertyValue(n)||'').trim();return v||d;}
  return {sand:g('--sandstone','#E9DDC6'),dust:g('--dust','#A89B86'),patina:g('--patina','#6FB3A5'),gold:g('--gold','#D6AE55'),alarm:g('--alarm','#E2553F'),slate:g('--slate','#1F262A'),slate2:g('--slate2','#2B353A'),shade:'rgba(31,38,42,.85)'};})();
var MINI_CONV=-7.9*Math.PI/180;   // S-JTSK je v Praze stočený o ~7,9° (meridiánová konvergence): zeměpisný sever je vůči „nahoře“ na mapě o tolik doleva
ICO.house='<path d="M20 5L5 19h4v14h8v-9h6v9h8V19h4z"/>';
ICO.landmark='<path d="M20 3l3 5h-6zM18 10h4v4h-4zM14 14h12l2 4H12zM13 19h3v12h-3zM18.5 19h3v12h-3zM24 19h3v12h-3zM9 32h22v4H9z"/>';
ICO.bridge='<path d="M3 24h34v3H3zM6 24c4-12 8-12 14-12s10 0 14 12h-3C28 16 24 15 20 15s-8 1-11 9zM9 27h3v7H9zM28 27h3v7h-3zM18.5 15h3v9h-3z"/>';
function ico(k,cls){return '<svg class="'+(cls||'ic')+'" viewBox="0 0 40 40" fill="currentColor" aria-hidden="true">'+(ICO[k]||ICO.none)+'</svg>';}

function coHTML(type){var d=DEF[type],h='';if(d.cost)h+='<span class="pr">'+ico('cr')+d.cost+'</span>';if(d.w)h+='<span class="pr pw">'+ico('wa')+d.w+'</span>';if(d.f)h+='<span class="pr pf">'+ico('fu')+d.f+'</span>';return h;}
var SHNM={pump:'Čerpadlo',depot:'Palivo',mg:'Kulomet',rturret:'Rak. věž',airbase:'Let. základna',refinery:'Cukrovar',hcarrier:'Těžký vrtulník',scout:'Průzk. vůz',raider:'Stíhač',aav:'PVO vůz',drone:'Dron',strike:'Letoun',recon:'Průzk. letoun',sniper:'Odstřelovač',rocket:'Raketometník',heliport:'Heliport'};   // krátké názvy na tlačítkách (celý je v bublině)
function mkBtn(type,act){var b=document.createElement('button');b.className='b'+(act==='build'?' build':'');b.dataset.act=act;b.dataset.type=type;b.innerHTML=ico(type)+'<span class="nm">'+(SHNM[type]||DEF[type].name)+'</span><span class="co">'+coHTML(type)+'</span><span class="hk"></span>';b.setAttribute('aria-label',DEF[type].name);return b;}
$('pwi').innerHTML=ico('power');document.querySelector('#herocard .hci').innerHTML=ico('hero');$('herocard').addEventListener('click',function(){heroSelect();});$('herocard').addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();heroSelect();}});$('cri').innerHTML=ico('cr');$('wati').innerHTML=ico('wa');$('fuei').innerHTML=ico('fu');$('popi').innerHTML=ico('pop');$('seci').innerHTML=ico('flag');$('gear').innerHTML=ico('gear');$('menuBtn').innerHTML=ico('menu');$('todi').innerHTML=ico('sun');var lastTi='sun';
$('gear').addEventListener('click',function(e){e.stopPropagation();$('optp').classList.toggle('open');});
window.addEventListener('pointerdown',function(e){if(!e.target.closest('#optp')&&!e.target.closest('#gear'))$('optp').classList.remove('open');});
TRAINS.forEach(function(t){$('trainRow').appendChild(mkBtn(t,'train'));});
BUILDS.forEach(function(t){$('buildRow').appendChild(mkBtn(t,'build'));});
$('btns').addEventListener('click',function(e){
  var b=e.target.closest('button');if(!b||b.disabled||state!=='play')return;
  if(b.dataset.act==='act')doAct(b.dataset.id);else if(b.dataset.act==='train')train(b.dataset.type);else buildPick(b.dataset.type);
});
// ---------- popisky tlačítek staveb a výroby: vlastní bublina (najetí, fokus, dotyk = první ťuknutí ukáže kartu, druhé provede), jen vizuál ----------
var PTIP={el:null,t:0,b:null,iv:0,type:'',pass:false,h:''};
function ptRow(k,v){return '<span>'+esc(k)+'<b>'+esc(String(v))+'</b></span>';}
function ptNames(a){return a.map(function(t){return DEF[t].name;}).join(', ');}
function ptCats(w){
  var m=MULT[w];if(!m)return '';var N={inf:'pěchotě',veh:'vozidlům',bld:'budovám',air:'letectvu'},g=[],x=[],z=[];
  for(var k in N){if(m[k]>=1.1)g.push(N[k]);else if(m[k]<=0)z.push(N[k]);else if(m[k]<=.35)x.push(N[k]);}
  return (g.length?'<div class="pl g">Silná proti: <b>'+esc(g.join(', '))+'</b></div>':'')+(x.length?'<div class="pl x">Slabá proti: <b>'+esc(x.join(', '))+'</b></div>':'')+(z.length?'<div class="pl x">Nezasáhne: <b>'+esc(z.join(', '))+'</b></div>':'');
}
function ptipHTML(type,touch,hk){
  var d=DEF[type],n1=function(v){return String(Math.round(v*10)/10).replace('.',',');},st='',ls='';
  st+=ptRow('Zdraví',Math.round(d.hp));
  if(d.dmg)st+=ptRow('Útok',n1(d.dmg*(d.salvo||1))+(d.cd?' / '+n1(d.cd)+' s':''));
  if(d.range)st+=ptRow('Dostřel',Math.round(d.range)+' m');
  if(d.speed)st+=ptRow('Rychlost',n1(d.speed)+' m/s');
  if(d.sight)st+=ptRow('Dohled',Math.round(d.sight)+' m');
  if(d.heal&&!d.b)st+=ptRow('Léčí / opravuje',n1(d.heal)+' HP/s');
  if(d.cap)st+=ptRow('Posádka',d.cap);
  if(d.carry)st+=ptRow('Náklad',d.carry);
  if(d.bt)st+=ptRow(d.b?'Stavba':'Výroba',d.bt+' s');
  if(d.b){if(d.use)st+=ptRow('Energie','−'+d.use);if(d.power)st+=ptRow('Energie','+'+d.power);if(d.pop)st+=ptRow('Limit jednotek','+'+d.pop);}
  else st+=ptRow('Limit jednotek','zabere 1');
  if(d.wpn)ls+=ptCats(d.wpn);
  if(d.produces&&d.produces.length)ls+='<div class="pl">Vyrábí: <b>'+esc(ptNames(d.produces))+'</b></div>';
  var un=BUILDS.concat(TRAINS).filter(function(t){return DEF[t].req===type||DEF[t].req2===type;});
  if(un.length)ls+='<div class="pl">Odemyká: <b>'+esc(ptNames(un))+'</b></div>';
  if(!d.b){var fr=BUILDS.filter(function(t){return DEF[t].produces&&DEF[t].produces.indexOf(type)>=0;});if(type==='hero'||type==='harv')fr=fr.concat(['hq']);if(fr.length)ls+='<div class="pl">Vyrábí se v: <b>'+esc(ptNames(fr))+'</b></div>';}
  var rq=reqText(type),ok=reqOk(ME,type),sh=ok?resShort(ME,type):'',w='';
  if(misLocked(ME,type))w='Zatím nedostupné v této misi.';else if(!ok)w='Zamčeno – vyžaduje: '+(rq||'splnit podmínku');else if(sh)w='Chybí '+sh+'.';
  else if(rq)ls+='<div class="pl">Vyžaduje: <b>'+esc(rq)+'</b> ✓</div>';
  var tc=costText(type);
  return '<div class="pth"><b>'+esc(d.name)+'</b>'+(hk?'<kbd>'+esc(hk)+'</kbd>':'')+'</div><p>'+esc(d.desc)+'</p><div class="pts">'+st+'</div>'+ls+
    '<div class="ptc">Cena: <b>'+esc(tc||'zdarma')+'</b></div>'+(w?'<div class="ptw">'+esc(w)+'</div>':'')+
    (touch?'<button class="ptgo" type="button">'+(d.b?'Postavit':'Vyrobit')+'</button>':'');
}
function ptipPlace(b){
  var el=PTIP.el,r=b.getBoundingClientRect(),w=el.offsetWidth,h=el.offsetHeight,x=Math.max(6,Math.min(innerWidth-w-6,r.left+r.width/2-w/2)),y=r.top-h-8;
  if(y<6)y=Math.min(innerHeight-h-6,r.bottom+8);el.style.left=x+'px';el.style.top=Math.max(6,y)+'px';
}
function ptipDraw(){
  var b=PTIP.b;if(!b||!b.offsetParent||b.style.display==='none'){ptipHide();return;}
  // obsah jen při změně (cena, zámek): přepis innerHTML každých 400 ms by odpojoval tlačítko Postavit a ťuknutí by se ztratilo
  var k=b.querySelector('.hk'),h=ptipHTML(PTIP.type,PTIP.touch,k?k.textContent:'');if(h!==PTIP.h){PTIP.el.innerHTML=h;PTIP.h=h;}ptipPlace(b);
}
function ptipShow(b,touch){
  if(!b||!b.offsetParent||!DEF[b.dataset.type])return;
  if(!PTIP.el){var d=document.createElement('div');d.id='ptip';d.setAttribute('role','tooltip');document.body.appendChild(d);PTIP.el=d;
    d.addEventListener('click',function(e){if(e.target.closest('.ptgo')&&PTIP.b){var bb=PTIP.b;PTIP.pass=true;ptipHide();bb.click();PTIP.pass=false;}});}
  PTIP.b=b;PTIP.type=b.dataset.type;PTIP.touch=!!touch;PTIP.el.classList.toggle('touch',!!touch);PTIP.el.style.display='block';ptipDraw();
  if(!PTIP.iv)PTIP.iv=setInterval(function(){if(PTIP.b)ptipDraw();},400);
}
function ptipHide(){
  clearTimeout(PTIP.t);PTIP.t=0;if(PTIP.iv){clearInterval(PTIP.iv);PTIP.iv=0;}PTIP.b=null;PTIP.type='';PTIP.h='';if(PTIP.el)PTIP.el.style.display='none';
}
function ptipArm(b,delay,touch){clearTimeout(PTIP.t);PTIP.t=setTimeout(function(){ptipShow(b,touch);},delay);}
(function(){
  var bt=$('btns'),tb=function(e){var b=e.target.closest&&e.target.closest('button.b');return b&&!b.classList.contains('act')&&b.dataset.type?b:null;};
  bt.addEventListener('pointerover',function(e){if(e.pointerType==='touch')return;var b=tb(e);if(b&&b!==PTIP.b)ptipArm(b,250,false);});
  bt.addEventListener('pointerout',function(e){if(e.pointerType==='touch')return;var b=tb(e);if(b&&!(e.relatedTarget&&b.contains(e.relatedTarget)))ptipHide();});
  bt.addEventListener('focusin',function(e){var b=tb(e);if(b&&b.matches(':focus-visible'))ptipArm(b,250,false);});
  bt.addEventListener('focusout',function(e){var r=e.relatedTarget;if(PTIP.touch||(r&&r.closest&&r.closest('#ptip')))return;ptipHide();});   // fokus přešel do bubliny (ťuknutí na Postavit) = nezavírat
  bt.addEventListener('scroll',function(){ptipHide();});
  bt.addEventListener('pointerdown',function(e){if(e.pointerType!=='touch')ptipHide();});
  // dotyk: první ťuknutí jen ukáže kartu (bez hoveru by šlo stavět a vyrábět naslepo), druhé na totéž tlačítko nebo „Postavit/Vyrobit“ v kartě provede
  bt.addEventListener('click',function(e){
    var b=tb(e);if(!b||PTIP.pass||!TOUCH)return;
    if(PTIP.b===b){ptipHide();return;}
    e.stopPropagation();ptipShow(b,true);
  },true);
  // zamčené (disabled) tlačítko na dotyk událost nedostane: na dotyku mu vypneme pointer-events, ťuknutí dopadne na kontejner a tlačítko najdeme podle polohy
  if(TOUCH){
    var tst=document.createElement('style');tst.textContent='#btns button.b:disabled{pointer-events:none}';document.head.appendChild(tst);
    bt.addEventListener('click',function(e){
      if(PTIP.pass||e.target.closest('button.b'))return;
      var ds=bt.querySelectorAll('button.b:disabled');
      for(var i=0;i<ds.length;i++){var b=ds[i];if(b.classList.contains('act')||!b.dataset.type||!b.offsetParent)continue;
        var r=b.getBoundingClientRect();
        if(e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom){if(PTIP.b===b)ptipHide();else ptipShow(b,true);return;}}
    });
  }
  window.addEventListener('pointerdown',function(e){if(PTIP.b&&PTIP.touch&&!e.target.closest('#ptip')&&!e.target.closest('#btns'))ptipHide();});
  window.addEventListener('keydown',function(e){if(e.key==='Escape'&&PTIP.b)ptipHide();});
})();
// záložky Výroba / Stavby: když je vybraná budova s výrobou, mřížka 5×3 by pojala jen jedno z toho (jen vizuál, řádky zůstávají v DOM)
var BTAB='train',BTK='';
function btabsSync(){
  var tr=$('trainRow').style.display!=='none'&&visRow('trainRow').length>0,bl=$('buildRow').style.display!=='none',both=tr&&bl&&!TOUCH;
  var key=selection.length?selection[0].type:'';
  if(both&&key!==BTK){BTK=key;BTAB=key==='hq'?'build':'train';}
  if(!both)BTK='';
  $('panel').classList.toggle('tabs',both);$('btns').className=both?'t-'+BTAB:'';
  var tb=$('btabs').children;for(var i=0;i<tb.length;i++)tb[i].classList.toggle('on',tb[i].dataset.bt===BTAB);
}
$('btabs').addEventListener('click',function(e){var b=e.target.closest('[data-bt]');if(!b)return;BTAB=b.dataset.bt;btabsSync();});
function refreshPanel(){
  refreshPanel0();
  if(selection.length===1&&selection[0].hero&&!selection[0].dead){$('portrait').innerHTML=portraitHTML(selection[0].team);$('portrait').classList.add('hero');}else $('portrait').classList.remove('hero');
  var own=selection.filter(function(e){return e.team===ME&&!e.dead;});
  var hasU=own.some(function(e){return !e.b;}),silo=!hasU&&own.some(function(e){return e.type==='silo'&&e.prog>=1;});
  var nob=misNoBase();$('buildRow').style.display=(hasU||silo||nob)?'none':'';
  var nb=$('nobld');if(nob&&!hasU&&!silo){if(!nb){nb=document.createElement('div');nb.id='nobld';nb.className='nobld';nb.textContent='Stavba zatím nedostupná – mise bez základny';$('btns').appendChild(nb);}nb.style.display='';}else if(nb)nb.style.display='none';
  $('trainRow').style.display=(hasU||silo)?'none':'';
  $('actRow').style.display=(hasU||silo)?'':'none';
  btabsSync();
  var apc=own.some(function(e){return e.def.cap;}),inf=apc&&own.some(function(e){return !e.def.cap&&cargoUnit(e);}),stk=own.some(function(e){return e.type==='strike';}),rcn=own.some(function(e){return e.type==='recon';});   // transportér: Nastoupit (s pěšáky ve výběru), Vystoupit
  document.querySelectorAll('#actRow button').forEach(function(b){var g=b.dataset.grp;b.style.display=((g==='u'&&hasU)||(g==='o'&&hasU&&garInfSel(own))||(g==='s'&&silo)||(g==='a'&&inf)||(g==='b'&&apc)||(g==='n'&&stk)||(g==='m'&&rcn)||(g==='p'&&brgArmSel(own))||(g==='q'&&brgInfSel(own))||(g==='r'&&metInfSel(own))||(g==='t'&&metMineSel(own)))?'':'none';});
  if(pendingBuild)showPending();
  bcardSync();
  if(MAP2.ok)m2SelInfo();   // beta2: vybraná budova mapy → údaje RÚIAN (36-mapa2)
}
function refreshPanel0(){
  var bt=document.querySelectorAll('#trainRow button'),own=selection.filter(function(e){return e.team===ME;});
  var prod={};own.forEach(function(b){if(b.b&&b.prog>=1&&b.def.produces)b.def.produces.forEach(function(t){prod[t]=1;});});
  for(var i=0;i<bt.length;i++){
    var b=bt[i];
    if(b.dataset.act==='train')b.style.display=prod[b.dataset.type]&&facOk(ME,b.dataset.type)?'':'none';
  }
  var nm=$('selname'),sb=$('selsub');
  if(!selection.length){nm.textContent='Nic nevybráno';sb.textContent='Vyber jednotku nebo budovu';nm.className='';$('portrait').className='';$('portrait').innerHTML=ico('none');return;}
  var types={};selection.forEach(function(e){types[e.type]=(types[e.type]||0)+1;});
  var keysT=Object.keys(types);
  nm.textContent=keysT.length===1?(selection.length>1?selection.length+'× '+DEF[keysT[0]].name:nameOf(selection[0])):selection.length+' objektů';
  nm.className=selection[0].team===ME?'':(selection[0].osm||selection[0].team===NEUT?'neu':'foe');
  var pt=$('portrait');pt.className=selection[0].team===ME?'':(selection[0].osm||selection[0].team===NEUT?'neu':'foe');pt.innerHTML=ico(keysT.length===1&&!selection[0].osm?keysT[0]:(selection[0].osm?'hq':'army'));
}
// ---------- karta budovy města vlevo: co je to za budovu (RÚIAN, IPR) a co z toho plyne ve hře; dominanta s vlastním popisem. Jen vizuál, nic nemění ----------
var LMTXT={   // popisy dominant (id zóny z landmarks_zones.json), vlastními slovy
  zizkov_vysilac:'Televizní věž na Žižkově, dokončená na počátku devadesátých let. Svou výškou přes dvě stě metrů vyčnívá nad celé město.',
  vitkov:'Funkcionalistický památník na vrchu Vítkov s velkou jezdeckou sochou Jana Žižky. Kopec nad Karlínem a Žižkovem má výhled do širokého okolí.',
  staromestske_namesti:'Historické náměstí s radnicí a astronomickým orlojem, vedle něj tyčí dvě věže Týnského chrámu. Je to obchodní a turistické srdce Starého Města.',
  prazsky_hrad:'Rozsáhlý hradní areál nad Vltavou se sídlem prezidenta a chrámem svatého Víta. Po staletí je symbolem moci v zemi.',
  narodni_muzeum:'Neorenesanční budova na horním konci Václavského náměstí se sbírkami z přírodních věd i historie. Před ní se tradičně scházejí davy.',
  vysehrad:'Hradiště na skále nad řekou s bazilikou svatého Petra a Pavla a hřbitovem významných osobností. Zbytky bastionového opevnění hlídají údolí pod ním.',
  petrin:'Rozhledna na vrchu Petřín, připomínající menší Eiffelovu věž, dokončená v roce 1891. Vidět je z velké části města.',
  karluv_most:'Gotický kamenný most z druhé poloviny čtrnáctého století se sochami po obou stranách. Na obou březích ho střeží mostecké věže.',
  nuselsky_most:'Dálniční a metrový most vysoko nad Nuselským údolím, otevřený v sedmdesátých letech. Vede po něm i linka metra C.',
  pankracke_veze:'Skupina výškových budov na Pankráci, které tvoří nezaměnitelnou siluetu jižního okraje centra. Horní patra vidí daleko přes střechy okolí.',
  hlavni_nadrazi:'Největší železniční uzel v zemi, jehož secesní nádražní budova pochází z počátku dvacátého století. Pod ní se pro cestující otevírá moderní hala.',
  tancici_dum:'Moderní budova na nábřeží, jejíž dvě věže připomínají tančící pár. Dokončena byla v devadesátých letech.',
  narodni_divadlo:'Divadlo na nábřeží Vltavy, postavené v osmdesátých letech devatenáctého století z národní sbírky. Je jedním z nejvýznamnějších kulturních symbolů města.',
  rudolfinum:'Neorenesanční koncertní budova u Vltavy, sídlo České filharmonie. Stojí na náměstí Jana Palacha poblíž Starého Města.',
  obecni_dum:'Secesní společenský dům z počátku dvacátého století s koncertním sálem, vedle něj stojí gotická Prašná brána. Spolu uzavírají jeden z hlavních vstupů do Starého Města.',
  letiste_tocna:'Malé sportovní letiště na jižním okraji Prahy. Je domovskou základnou vrtulníků.',
  ruzyne:'Mezinárodní letiště na západním okraji Prahy, které nese jméno Václava Havla. Je hlavní vzdušnou bránou města.'
};
var VYZN={3:'Obytná budova',5:'Budova občanské vybavenosti',9:'Budova pro shromažďování osob',10:'Obchod',11:'Ubytovací zařízení',12:'Výroba nebo sklad',13:'Zemědělská stavba',14:'Administrativní budova',15:'Budova občanské vybavenosti',16:'Technická stavba',17:'Dopravní stavba',20:'Víceúčelová budova',19:'Jiná stavba'};
var BC={el:null,e:null,hidden:null,hp:-1,sig:''};
function bcPoi(e){   // škola / nemocnice: bod OSM v půdorysu nebo do 25 m; část obce: nejbližší místo OSM
  var P=MAP2.poi||[],kind=null,part=null,bd=1e18,pd=1e18,i;
  for(i=0;i<P.length;i++){var q=P[i],c=q[0];if(c!==3&&c!==4&&!(c===10&&/suburb|quarter|village|town/.test(q[2])))continue;
    var d=Math.hypot(q[3]-e.x,q[4]-e.z);
    if(c===10){if(d<pd&&d<3500&&q[1]){pd=d;part=q[1];}}
    else if(d<e.r+60&&(pip(q[3],q[4],e.p)||d<25)&&d<bd){bd=d;kind=q;}}
  return {kind:kind,part:part};
}
function bcInfo(e){
  var i=e.ru,r=m2Rec(i),z=null,zi=e.zlm!==undefined?e.zlm:(e.lm!==undefined&&typeof ZLM!=='undefined'&&ZLM[e.lm]!==undefined?ZLM[e.lm]:-1);
  if(zi>=0&&typeof ZONES!=='undefined'&&ZONES[zi])z=ZONES[zi];
  var lmL=e.lm!==undefined&&MAP2.lm?MAP2.lm.list.find(function(L){return L.i===e.lm;}):null;
  var po=bcPoi(e),title,kind,sub=[];
  kind=po.kind&&po.kind[0]===4?'Škola':(po.kind&&po.kind[0]===3?'Nemocnice':(VYZN[r.vyuziti]||m2BName(i)));
  title=z?z.name:(lmL?lmL.name:kind);
  var tp=r.typ_so===1?'č. p. ':r.typ_so===2?'č. ev. ':'č. ';
  var tl=[];if(r.tel)tl.push(tp+r.tel);if(po.part)tl.push(po.part);
  var rows='',row=function(k,v){rows+='<span>'+esc(k)+'<b>'+esc(String(v))+'</b></span>';};
  if(r.rok)row('Rok výstavby',r.rok);
  if(r.podlazi)row('Podlaží',r.podlazi);
  row('Výška',Math.round(e.h)+' m');
  var kon=m2Cl('konstrukce',r.konstrukce);if(kon&&r.konstrukce!==8&&r.konstrukce!==9)row('Konstrukce',kon);
  if(r.byty!==null&&r.byty>0)row('Počet bytů',r.byty);
  // popis: nejdřív co to je (z dat), pak co z toho plyne ve hře (obsazení a krytí z 38-budovy-vyska, nic navíc)
  var txt='';
  if(z&&LMTXT[z.id])txt=LMTXT[z.id];
  else if(lmL)txt='Významná dominanta Prahy.';
  else{
    var nm=po.kind?(po.kind[1]?kind+' '+po.kind[1]:kind):(r.panel&&/dům|obytná/i.test(kind)?'Panelový dům':kind);
    txt=nm+(r.rok?' z roku '+r.rok:'')+(r.podlazi?', '+r.podlazi+' podlaží':'')+(r.byty>0?', '+r.byty+' '+(r.byty===1?'byt':(r.byty<5?'byty':'bytů')):'')+'.';
  }
  if(typeof garPrep==='function'&&typeof GAR!=='undefined'&&GAR.on){garPrep(e);
    if(e.gc>0){txt+=' Pěchota ji může obsadit (až '+e.gc+' vojáků) a střílet zevnitř; materiál ('+e.gmat+') jí dává kryt, posádka dostane jen '+Math.round(e.gk*100)+' % poškození.';
      var gr=Math.round((e.grk-1)*100),gv=Math.round((e.gvk-1)*100);if(gr>=3)txt+=' Z výšky dosáhne posádka dál (dostřel +'+gr+' %, výhled +'+gv+' %).';}
    else txt+=' Obsadit ji nejde, ale jde ji zničit palbou.';}
  var zb='';
  if(z&&z.code&&ZCODES[z.code])zb='<div class="bcz"><b>Zóna: '+esc(ZCODES[z.code].n)+'</b> '+esc(ZCODES[z.code].d(z.st))+(z.pr?' Držení dává '+esc(String(z.pr))+' prestiže za minutu.':'')+'</div>';
  return {head:'<div class="bch"><span class="bcic">'+ico(z||lmL?'landmark':'house')+'</span><div class="bct"><b>'+esc(title)+'</b>'+(z||lmL?'<em>'+esc(kind)+'</em>':'')+'<span>'+esc(tl.join(' · '))+'</span></div><button class="bcx" type="button" title="Zavřít (Esc)">×</button></div>',
    body:'<div class="bcs">'+rows+'</div><div class="bchp" title="Zdraví budovy"><i id="bchpi"></i></div><p>'+esc(txt)+'</p>'+zb};
}
function bcardSync(){
  var e=selection.length===1?selection[0]:null;
  if(!(e&&e.osm&&e.ru!==undefined&&MAP2.ok&&MAP2.B&&!e.dead)){BC.e=null;BC.hidden=null;if(BC.el)BC.el.style.display='none';return;}
  if(BC.e===e&&BC.el&&BC.el.style.display==='block')return;
  if(BC.hidden===e)return;
  if(!BC.el){var d=document.createElement('div');d.id='bcard';document.body.appendChild(d);BC.el=d;
    d.addEventListener('click',function(ev){if(ev.target.closest('.bcx')){BC.hidden=BC.e;bcardHide();}});
    window.addEventListener('keydown',function(ev){if(ev.key==='Escape'&&BC.e&&BC.el.style.display==='block'){BC.hidden=BC.e;bcardHide();}});}
  BC.e=e;BC.hp=-1;var f=bcInfo(e);BC.el.innerHTML=f.head+f.body;BC.el.style.display='block';bcardHp();
}
function bcardHide(){if(BC.el)BC.el.style.display='none';BC.e=null;}
function bcardHp(){
  var e=BC.e;if(!e||!BC.el||BC.el.style.display!=='block')return;
  var hp=Math.round(100*e.hp/e.maxhp);if(hp===BC.hp)return;BC.hp=hp;
  var i=BC.el.querySelector('#bchpi');if(i){i.style.width=cl(hp,0,100)+'%';i.className=hp>60?'':(hp>30?'mid':'low');}
}
var lastSelSt='';
function selStHTML(d){   // vlastnosti jedné vybrané jednotky pod pruhem zdraví (jen čtení z DEF)
  var n1=function(v){return String(Math.round(v*10)/10).replace('.',',');},c=function(k,v){return '<span>'+k+'<b>'+esc(String(v))+'</b></span>';};
  return (d.dmg?c('útok',n1(d.dmg)+(d.cd?' / '+n1(d.cd)+' s':'')):'')+(d.range?c('dostřel',Math.round(d.range)+' m'):'')+c('rychlost',n1(d.speed||0)+' m/s')+(d.sight?c('dohled',Math.round(d.sight)+' m'):'')+(d.cap?c('posádka',d.cap):'')+(d.carry?c('náklad',d.carry):'');
}
function updateUI(){
  bcardHp();
  var tn=NIGHTU.value>.5?'moon':'sun';if(tn!==lastTi){lastTi=tn;$('todi').innerHTML=ico(tn);}
  var wxo=$('wxi'),wk=WX.k>.3?'storm':(WX.r>.3?'rain':(WX.dr>.3?'dry':''));if(wk){if(lastWxI!==wk){lastWxI=wk;wxo.innerHTML=ico(wk);}wxo.style.display='inline-flex';}else wxo.style.display='none';
  $('ore').textContent=Math.floor(credits[ME]);
  var rr=resRates(ME),wv=Math.floor(water[ME]),fv=Math.floor(fuel[ME]);
  if(wv!==lastWat){lastWat=wv;$('watv').textContent=wv;}if(fv!==lastFue){lastFue=fv;$('fuev').textContent=fv;}
  var nw=0,mw=0,nf=0,mf=0,dw=rsDry(ME,'w'),df=rsDry(ME,'f');
  for(var ri=0;ri<RSRC.length;ri++){var RQ=RSRC[ri];if(RQ.k==='w'){mw++;if(RQ.owner===ME)nw++;}else{mf++;if(RQ.owner===ME)nf++;}}
  var rsk=rr[0].toFixed(1)+','+rr[1].toFixed(1)+','+nw+','+mw+','+nf+','+mf+','+dw+','+df;
  if(rsk!==lastRsK){lastRsK=rsk;   // titulky a barva jen při změně
    $('watbox').title='Voda: +'+rr[0].toFixed(1)+' / s (čerpací stanice'+(mw?', držíš '+nw+' z '+mw+' zdrojů':'')+')'+(dw?' – DOŠLA: pěchota slábne':'');
    $('fuebox').title='Benzín: +'+rr[1].toFixed(1)+' / s (palivové sklady'+(mf?', držíš '+nf+' z '+mf+' zdrojů':'')+')'+(df?' – DOŠEL: vozidla zpomalí, výroba vozidel stojí':'');
    $('watbox').classList.toggle('lo',!!dw);$('fuebox').classList.toggle('lo',!!df);}
  $('pop').textContent=misNoBase()?String(popOf(ME)):popOf(ME)+' / '+popCap(ME);
  $('pop').parentNode.classList.toggle('lo',!misNoBase()&&popOf(ME)>=popCap(ME));   // limit jednotek vyčerpán: výroba stojí
  hudRates();selGridUI();   // mise bez základny: limit jednotek se neukazuje (síly dává mise, výroba není)
  aiAnnounce();
  var FT=ME?0:1;   // soupeř v počítadle sektorů (ve hře jednoho hráče tým 1, v 1v1 ten druhý)
  if(SECTORS.length){$('sec').textContent=ownedCount(ME)+' / '+SECTORS.length+(ownedCount(FT)&&!(TOUCH||innerWidth<640)?' (nepř. '+ownedCount(FT)+')':'');
    var fm=function(t){t=Math.max(0,Math.ceil(t));return Math.floor(t/60)+':'+(t%60<10?'0':'')+t%60;},hs=$('hold');
    var hF=0;for(var ht=0;ht<3;ht++)if(ht!==ME)hF=Math.max(hF,holdT[ht]||0);
    if(holdT[ME]>0){hs.textContent='Nadvláda za '+fm(HOLD-holdT[ME]);hs.className='mine';}else if(hF>0){hs.textContent='Nepřítel vyhraje za '+fm(HOLD-hF);hs.className='foe';}else hs.textContent='';}
  misUI();zonUI();garUI();brgUI();metUI();
  var m=Math.floor(time/60),s=Math.floor(time%60);$('clock').textContent=m+':'+(s<10?'0':'')+s;
  if(WKRULE==='blesk'&&state==='play'){var hb=$('hold');if(!hb.textContent||hb.textContent.indexOf('Blesk')===0){hb.textContent='Blesk: zbývá '+dailyFmtT(Math.max(0,1200-time));hb.className=1200-time<120?'foe':'mine';}}
  var bt=document.querySelectorAll('#btns button');
  for(var i=0;i<bt.length;i++){
    var b=bt[i];if(b.style.display==='none'||b.dataset.act==='act')continue;var ty=b.dataset.type,ok=reqOk(ME,ty);
    b.disabled=!!resShort(ME,ty)||!ok;    b.classList.toggle('mlock',!ok&&misLocked(ME,ty));
  }
  if(selection.length){
    var hp=0,mx=0;selection.forEach(function(e){hp+=e.hp;mx+=e.maxhp;});
    $('hp').firstChild.style.width=(100*hp/mx)+'%';var hr=hp/mx;$('hp').firstChild.className=hr>.6?'':(hr>.3?'mid':'low');
    var sub='';
    if(selection.length===1){
      var e=selection[0];
      if(e.b&&e.prog<1)sub='Stavba '+Math.round(e.prog*100)+' %';
      else if(e.queue&&e.queue.length)sub='Výroba: '+DEF[e.queue[0].type].name+' '+Math.round(e.queue[0].t/DEF[e.queue[0].type].bt*100)+' % (+'+(e.queue.length-1)+')';
      else if(e.type==='harv')sub='Náklad: '+Math.round(e.carry)+' / '+e.def.carry+(e.pending?' · plánuje trasu':'');
      else sub=Math.round(e.hp)+' / '+Math.round(e.maxhp)+' HP'+(e.cargo?' · posádka '+e.cargo.length+' / '+e.def.cap:'')+vysTxt(e);
      if(e.av&&e.type==='strike')sub+=' · '+(e.av.ph===0?(e.av.rdy?'připraven k náletu':'čeká'):(e.av.ph===3?'přezbrojení '+Math.ceil(e.av.rt)+' s':'ve vzduchu'));
      else if(e.av&&e.type==='recon'&&e.av.ph)sub+=' · ve vzduchu';
      if(e.vet)sub=new Array(e.vet+1).join('★')+' '+sub;
    }else sub=Math.round(hp)+' / '+mx+' HP celkem';
    if(!pendingBuild)$('selsub').textContent=sub;
    var e1=selection.length===1?selection[0]:null,st1=e1&&!e1.osm&&!e1.b&&DEF[e1.type]?e1.type:'';
    if(st1!==lastSelSt){lastSelSt=st1;$('selst').innerHTML=st1?selStHTML(DEF[st1]):'';}
  }else{$('hp').firstChild.style.width='0';if(lastSelSt){lastSelSt='';$('selst').innerHTML='';}}
}

// ---------- HUD: změna surovin za minutu, mřížka výběru (jen vizuál, čte stav, nic nemění) ----------
var HRN=61,HRT=new Float32Array(HRN),HRV=[new Float32Array(HRN),new Float32Array(HRN),new Float32Array(HRN)],HRI=0,HRC=0,HRL=-9,HRTX=['','',''],HRID=['crr','war','fur'];
function hudRates(){
  if(time<HRL){HRI=0;HRC=0;HRL=-9;HRTX[0]=HRTX[1]=HRTX[2]='\u0000';}
  if(time-HRL>=1){HRL=time;HRT[HRI]=time;HRV[0][HRI]=credits[ME];HRV[1][HRI]=water[ME];HRV[2][HRI]=fuel[ME];HRI=(HRI+1)%HRN;if(HRC<HRN)HRC++;}
  var k,txt,oi=(HRI-HRC+HRN)%HRN,li=(HRI-1+HRN)%HRN,dt=HRC>1?HRT[li]-HRT[oi]:0;
  for(k=0;k<3;k++){
    if(dt<8)txt='';else{var d=Math.round((HRV[k][li]-HRV[k][oi])/dt*60);txt=(d>=0?'+':'−')+Math.abs(d)+'/min';}
    if(txt!==HRTX[k]){HRTX[k]=txt;var el=$(HRID[k]);el.textContent=txt;el.className='rt'+(txt.charAt(0)==='+'&&txt!=='+0/min'?' up':'');}
  }
}
var SGSIG='',SELE=[];
function selGridUI(){
  var g=$('selgrid');if(!g)return;
  var n=selection.length,i;
  if(n<2){if(SGSIG!==''){SGSIG='';SELE.length=0;g.textContent='';}return;}
  var lim=Math.min(n,18),sig=n+':';for(i=0;i<lim;i++)sig+=selection[i].id+',';
  if(sig!==SGSIG){SGSIG=sig;SELE.length=0;var h='';
    for(i=0;i<lim;i++){var e=selection[i];SELE.push(e);h+='<button type="button" class="sc'+(e.team===ME?'':(e.osm||e.team===NEUT?' neu':' foe'))+'" data-i="'+i+'" title="'+esc(nameOf(e))+'">'+ico(e.osm?'hq':e.type)+'<i></i></button>';}
    if(n>lim)h+='<span class="scm">+'+(n-lim)+'</span>';
    g.innerHTML=h;}
  for(i=0;i<SELE.length;i++){var q=SELE[i],c=g.children[i];if(!c)break;var r=q.maxhp>0?q.hp/q.maxhp:0;c.firstElementChild.nextElementSibling.style.width=Math.max(0,Math.min(100,r*100))+'%';c.classList.toggle('lowhp',r<=.3);}
}
$('selgrid').addEventListener('click',function(ev){var b=ev.target.closest('.sc');if(!b||state!=='play')return;var e=SELE[+b.dataset.i];if(e&&!e.dead)setSel([e]);});
// ---------- překryv ----------
function drawOverlay(){
  var W=innerWidth,Hh=innerHeight;octx.clearRect(0,0,W,Hh);
  var i;
  octx.textAlign='center';octx.lineJoin='round';
  // popisky míst (v hlavním menu a pauze se neukazují, prosvítaly by za menu)
  var inMenu=document.body.classList.contains('inmenu');
  for(i=0;i<(inMenu?0:MAPD.l.length);i++){
    var L=MAPD.l[i],major=L[3]===1||L[3]===2;
    if(!major&&cam.dist>950)continue;
    var gx=L[1],gz=L[2],gh=H(gx,gz);
    var s0=toScreen(gx,gh+(major?25:12),gz);if(s0.z>1||s0.x<-80||s0.x>W+80||s0.y<-20||s0.y>Hh+20)continue;
    var t=L[0]+(L[3]===2?' '+Math.round(gh)+' m':'');
    octx.font=(L[3]===1?'700 14px ':(L[3]===2?'600 12px ':'500 11px '))+HFONT;
    octx.lineWidth=3.5;octx.strokeStyle=UIT.shade;octx.fillStyle=L[3]===1?UIT.sand:(L[3]===2?UIT.gold:UIT.dust);
    octx.strokeText(t,s0.x,s0.y);octx.fillText(t,s0.x,s0.y);
  }
  // jednotky – ikony, výběr, HP
  for(i=0;i<ents.length;i++){
    var e=ents[i];if(e.dead||!shownP(e))continue;
    var gy=eH(e),s=toScreen(e.x,gy+(e.b?2:.8),e.z);if(s.z>1||s.x<-30||s.x>W+30||s.y<-30||s.y>Hh+30)continue;
    var ppu=ppuAt(e.x,gy,e.z),px=e.r*ppu,sel=selection.indexOf(e)>=0;
    if(!e.b&&px<4){
      octx.fillStyle=TCS[e.team];octx.strokeStyle='rgba(0,0,0,.75)';octx.lineWidth=1.2;octx.beginPath();
      if(infOk(e.type))octx.arc(s.x,s.y,3,0,6.3);
      else if(e.def.air){octx.moveTo(s.x,s.y-7);octx.lineTo(s.x+6,s.y+4);octx.lineTo(s.x-6,s.y+4);octx.closePath();}
      else if(e.type==='harv'){octx.moveTo(s.x,s.y-5);octx.lineTo(s.x+5,s.y);octx.lineTo(s.x,s.y+5);octx.lineTo(s.x-5,s.y);octx.closePath();}
      else octx.rect(s.x-4,s.y-4,8,8);
      octx.fill();octx.stroke();
    }
    if(e.b&&px<10){octx.strokeStyle=TCS[e.team];octx.lineWidth=2;octx.strokeRect(s.x-7,s.y-7,14,14);}
    if(sel){
      var rr=Math.max(px*1.3,8);
      holoRing(s.x,s.y,rr,teamHolo(e),anim*.9+e.id);
    }
    if(e.vet&&!e.b)chevrons(s.x,s.y-Math.max(px*1.1,9)-12,e.vet);
    var hurt=e.hp<e.maxhp,prod=e.b&&(e.prog<1||e.queue.length);
    if(sel||hurt||prod){
      var w=e.b?Math.max(36,Math.min(110,px*2)):Math.max(18,Math.min(50,px*2.4)),y=s.y-Math.max(px*1.1,8)-(e.b?8:4);
      if(hurt||sel)segBar(s.x-w/2,y,w,e.hp/e.maxhp,e.team===NEUT?HOLO_N:(e.team!==ME?(e.hp/e.maxhp>.25?HOLO_E:'#ff3a2a'):null));
      if(prod){var pr=e.prog<1?e.prog:e.queue[0].t/DEF[e.queue[0].type].bt;octx.fillStyle='rgba(28,14,5,.62)';octx.fillRect(s.x-w/2-1,y+5,w+2,3);octx.fillStyle='rgba(255,246,228,.9)';octx.fillRect(s.x-w/2,y+5.5,w*pr,2);}
    }
  }
  // poškozené / vybrané budovy mapy
  var obl=DMGB.slice();selection.forEach(function(q){if(q.osm&&obl.indexOf(q)<0)obl.push(q);});
  for(i=0;i<obl.length;i++){var ob=obl[i];if(ob.dead)continue;if(time-(ob.hitT||-99)>8&&selection.indexOf(ob)<0)continue;
    var so=toScreen(ob.x,ob.top+3,ob.z);if(so.z>1||so.x<-40||so.x>W+40||so.y<-20||so.y>Hh+20)continue;
    var pw=Math.max(30,Math.min(110,ob.r*ppuAt(ob.x,ob.top,ob.z)*1.6)),fo=ob.hp/ob.maxhp;
    segBar(so.x-pw/2,so.y,pw,fo,fo>.5?HOLO_N:(fo>.25?'#ffb84a':'#ff5a40'));
  }
  // vlajky sektorů
  for(i=0;i<SECTORS.length;i++){var S=SECTORS[i],sy=toScreen(S.x,H(S.x,S.z)+17,S.z);if(sy.z>1||sy.x<-80||sy.x>W+80||sy.y<-30||sy.y>Hh+30)continue;
    var fcol=S.owner<0?HOLO_N:TCS[S.owner];octx.font='600 12px '+HFONT;octx.textAlign='center';octx.lineWidth=3;octx.strokeStyle=UIT.shade;octx.fillStyle=UIT.sand;
    var lab=S.name,lw=octx.measureText(lab).width;octx.strokeText(lab,sy.x+7,sy.y);octx.fillText(lab,sy.x+7,sy.y);
    octx.save();octx.fillStyle=fcol;octx.shadowColor=fcol;octx.shadowBlur=8;octx.beginPath();var dxq=sy.x-lw/2-4,dyq=sy.y-4;octx.moveTo(dxq,dyq-5);octx.lineTo(dxq+5,dyq);octx.lineTo(dxq,dyq+5);octx.lineTo(dxq-5,dyq);octx.closePath();octx.fill();octx.restore();
    if(Math.abs(S.cap)<100&&(S.cap!==0||S.contest)){var bw=70,f2=(S.cap+100)/200;segBar(sy.x-bw/2,sy.y+5,bw,f2,TCS[0]);}
  }
  if(RSRC.length)rsOverlay(W,Hh);   // zdroje vody a benzínu
  zonOverlay(W,Hh);   // zóny dominant (37-zony)
  garOverlay(W,Hh);   // posádky budov (38-budovy-vyska)
  brgOverlay(W,Hh);   // mosty (39-mosty)
  metOverlay(W,Hh);   // vstupy do metra (41-metro)
  if(MSTATE)misOverlay(W,Hh);   // značky úkolů mise a odpočet nálože
  // cukr – ikony při oddálení
  if(cam.dist>700)for(i=0;i<fields.length;i++){var fd=fields[i];if(fd.amt<=0||!fd.known)continue;var sf=toScreen(fd.x,H(fd.x,fd.z)+2,fd.z);if(sf.z>1)continue;octx.fillStyle=UIT.gold;octx.strokeStyle=UIT.slate;octx.lineWidth=2;octx.beginPath();octx.arc(sf.x,sf.y,5,0,6.3);octx.fill();octx.stroke();}
  if(drag&&(Math.abs(drag.x1-drag.x0)>5||Math.abs(drag.y1-drag.y0)>5)){
    holoBox(Math.min(drag.x0,drag.x1),Math.min(drag.y0,drag.y1),Math.abs(drag.x1-drag.x0),Math.abs(drag.y1-drag.y0));
  }
  drawOrders();drawSelLabel();
  // měřítko
  var g1=TOUCH?null:groundAt(W/2-50,Hh-60),g2=TOUCH?null:groundAt(W/2+50,Hh-60);
  if(g1&&g2){var mpp=Math.hypot(g2.x-g1.x,g2.z-g1.z)/100,nice=[5,10,20,50,100,200,500,1000],L2=nice[0];for(i=0;i<nice.length;i++)if(nice[i]/mpp<160)L2=nice[i];var pxl=L2/mpp;
    octx.fillStyle=UIT.shade;octx.fillRect(W-260-pxl,Hh-34,pxl+16,22);octx.fillStyle=UIT.sand;octx.fillRect(W-252-pxl,Hh-20,pxl,3);octx.font='600 11px '+HFONT;octx.textAlign='left';octx.fillText(L2+' m',W-252-pxl,Hh-24);}
}
var miniBg;
function buildMiniBg(){
  miniBg=document.createElement('canvas');miniBg.width=miniBg.height=mini.width;var c=miniBg.getContext('2d');
  c.drawImage(groundCanvas,0,0,mini.width,mini.width);
  var S=mini.width,X=function(v){return(v+HALF)/(2*HALF)*S;};
  c.globalCompositeOperation='multiply';c.fillStyle='#f3cf98';c.fillRect(0,0,S,S);c.globalCompositeOperation='source-over';
  c.strokeStyle='rgba(255,236,200,.13)';c.lineWidth=1;for(var gi=1;gi<8;gi++){var gp=Math.round(gi*S/8)+.5;c.beginPath();c.moveTo(gp,0);c.lineTo(gp,S);c.moveTo(0,gp);c.lineTo(S,gp);c.stroke();}
  c.font='600 22px '+HFONT;c.textAlign='center';c.lineWidth=4;c.strokeStyle=UIT.shade;c.fillStyle=UIT.sand;
  MAPD.l.forEach(function(L){if(L[3]!==1)return;c.strokeText(L[0],X(L[1]),X(L[2]));c.fillText(L[0],X(L[1]),X(L[2]));});
}
var MINIROT=false;try{MINIROT=localStorage.getItem('pp_minirot')==='1';}catch(e){}   // beta2: minimapa se natáčí podle yaw kamery (Nastavení)
function drawMini(){
  var S=mini.width,c=mctx;
  c.setTransform(1,0,0,1,0,0);c.fillStyle=UIT.slate;c.fillRect(0,0,S,S);
  if(MINIROT){c.save();c.translate(S/2,S/2);c.rotate(cam.yaw);c.translate(-S/2,-S/2);}
  c.drawImage(miniBg,0,0);c.imageSmoothingEnabled=true;c.globalAlpha=.8;c.drawImage(miniFog(),0,0,S,S);c.globalAlpha=1;if(ownCanvas){c.globalAlpha=.55;c.drawImage(ownCanvas,0,0,S,S);c.globalAlpha=1;}
  SECTORS.forEach(function(Q){var qx=(Q.x+HALF)/(2*HALF)*S,qz=(Q.z+HALF)/(2*HALF)*S;c.fillStyle=Q.owner<0?UIT.sand:TCS[Q.owner];c.strokeStyle=UIT.slate;c.lineWidth=1.5;c.fillRect(qx-1,qz-12,2.5,13);c.beginPath();c.moveTo(qx+1,qz-12);c.lineTo(qx+11,qz-8);c.lineTo(qx+1,qz-4);c.closePath();c.fill();c.stroke();});
  var X=function(v){return(v+HALF)/(2*HALF)*S;},i;
  if(RSRC.length)rsMini(c,S);
  zonMini(c,S);garMini(c,S);brgMini(c,S);metMini(c,S);
  if(MSTATE)misMini(c,S);
  for(i=0;i<fields.length;i++){var f=fields[i];if(f.amt<=0||!f.known)continue;c.fillStyle=UIT.gold;c.strokeStyle=UIT.slate;c.lineWidth=2;c.beginPath();c.arc(X(f.x),X(f.z),5,0,6.3);c.fill();c.stroke();}
  for(i=0;i<ents.length;i++){
    var e=ents[i];if(e.dead||!shownP(e))continue;
    c.fillStyle=TCS[e.team];var sz=e.b?9:4;c.strokeStyle='#000';c.lineWidth=1;c.fillRect(X(e.x)-sz/2,X(e.z)-sz/2,sz,sz);if(e.b)c.strokeRect(X(e.x)-sz/2,X(e.z)-sz/2,sz,sz);
  }
  if(worm.on){c.fillStyle='#7a2a8a';c.beginPath();c.arc(X(worm.hx),X(worm.hz),7,0,6.3);c.fill();}
  if(worm.warn>0){c.strokeStyle='rgba(255,40,30,'+(.5+.5*Math.sin(anim*8))+')';c.lineWidth=3;c.beginPath();c.arc(X(worm.tx),X(worm.tz),12,0,6.3);c.stroke();}
  // výhled kamery
  var W=innerWidth,Hh=innerHeight,cs=[[0,Hh*.08],[W,Hh*.08],[W,Hh],[0,Hh]].map(function(p){return groundAt(p[0],p[1]);});
  c.shadowColor=UIT.patina;c.shadowBlur=6;
  if(cs.every(function(p){return p;})){c.strokeStyle=UIT.patina;c.lineWidth=2;c.beginPath();cs.forEach(function(p,k){k?c.lineTo(X(p.x),X(p.z)):c.moveTo(X(p.x),X(p.z));});c.closePath();c.stroke();}
  else{c.strokeStyle=UIT.patina;c.lineWidth=2;c.beginPath();c.arc(X(cam.x),X(cam.z),6,0,6.3);c.stroke();}
  c.shadowBlur=0;
  if(MINIROT)c.restore();
  // šipka severu (zeměpisný sever = sever mapy otočený o konvergenci S-JTSK, s natočením minimapy podle kamery)
  c.save();c.translate(36,38);c.fillStyle=UIT.shade;c.beginPath();c.arc(0,0,27,0,6.3);c.fill();c.rotate((MINIROT?cam.yaw:0)+MINI_CONV);
  c.fillStyle=UIT.sand;c.beginPath();c.moveTo(0,-20);c.lineTo(7,4);c.lineTo(0,0);c.lineTo(-7,4);c.closePath();c.fill();c.fillStyle=UIT.dust;c.beginPath();c.moveTo(0,0);c.lineTo(7,4);c.lineTo(0,12);c.lineTo(-7,4);c.closePath();c.fill();
  c.font='700 15px '+HFONT;c.textAlign='center';c.fillStyle=UIT.sand;c.fillText('S',0,-22);c.restore();
}
var miniDown=false,_mp={x:0,z:0};
function miniXZ(e){   // souřadnice na mapě z kliku na minimapu (s natočením podle yaw, když je zapnuté)
  var r=mini.getBoundingClientRect(),u=(e.clientX-r.left)/r.width*2-1,v=(e.clientY-r.top)/r.height*2-1;
  if(MINIROT){var cs=Math.cos(cam.yaw),sn=Math.sin(cam.yaw),a=u*cs+v*sn;v=-u*sn+v*cs;u=a;}
  _mp.x=cl(u*HALF,-HALF,HALF);_mp.z=cl(v*HALF,-HALF,HALF);return _mp;
}
function miniGo(e){var m=miniXZ(e);cam.x=m.x;cam.z=m.z;}
mini.addEventListener('pointerdown',function(e){
  if(state!=='play')return;
  var right=e.button===2||(e.button===0&&e.ctrlKey);
  if(right){
    var mq=miniXZ(e),x=mq.x,z=mq.z;
    var sel=selection.filter(function(q){return q.team===ME&&!q.b&&!q.dead;});
    if(sel.length){issueCmd({c:e.shiftKey?'am':'mv',ids:idsOf(sel),x:x,z:z});marker(x,z,0x7dff8a);}
    return;
  }
  miniDown=true;mini.setPointerCapture(e.pointerId);miniGo(e);
});
mini.addEventListener('pointermove',function(e){if(miniDown)miniGo(e);});
mini.addEventListener('pointerup',function(){miniDown=false;});

// ---------- mlha války ----------
// VISS[t]/EXPS[t]: viditelnost a prozkoumání pro simulaci, počítá se pro lidské týmy (HUMAN[t]); VIS/EXPL = pohled týmu ME (vykreslení mlhy, výběr, zvuk)
var FC=16,NF,VIS,EXPL,VISS=[],EXPS=[],FOGD,fogTex,fogCanvas,fogT=0;
function fogInit(){
  NF=Math.ceil(2*HALF/FC);VISS=[0,1,2].map(function(){return new Uint8Array(NF*NF);});EXPS=[0,1,2].map(function(){return new Uint8Array(NF*NF);});VIS=VISS[ME];EXPL=EXPS[ME];FOGD=new Uint8Array(NF*NF);
  fogTex=new THREE.DataTexture(FOGD,NF,NF,THREE.RedFormat,THREE.UnsignedByteType);
  fogTex.magFilter=THREE.LinearFilter;fogTex.minFilter=THREE.LinearFilter;fogTex.needsUpdate=true;
  fogCanvas=document.createElement('canvas');fogCanvas.width=fogCanvas.height=NF;
}
// Mlha války a barva sektorů se vkládá před colorspace_fragment. Ztmavení mlhou se s postem násobí lineárně (změřeno compare.py --post-ref: odpovídá r128), barva sektorů (ownTex, bajty = zobrazené hodnoty) se s postem ve dne míchá v zobrazovacím prostoru (v lineárním zvedala tmavou lesní půdu do bílomodra: scéna „les“ v compare.py) a k noci plynule přechází na lineární míchání (r128 ho v noci propaluje exponováním, změřeno scénou noc), bez postu v zobrazovacím (gama) prostoru, protože r128 tam míchá až po sRGB kódování. ownTex zůstává bez colorSpace (bajty = zobrazené hodnoty).
var FOGMULP={value:new THREE.Vector3(0.105,0.068,0.034)},FOGTINT={value:new THREE.Vector4(0,0.3,0.8,1)},TERSAT={value:new THREE.Vector2(0.45,0.35)};   // post: ztmavení neprozkoumaného terénu (lineárně) a váha lineárního míchání barvy sektorů při mlze 0 (den, noc)
// Neprozkoumaný terén: low jako dřív (ztmavení), mid/high odbarvená čitelná krajina (~50 % jasu, studený šedomodrý nádech, lehký opar), v noci tmavší (uNightF). Barva sektorů a míchání s viditelným zůstávají.
var FOGUN=LOWQ?'gd*(fogPost>0.5?fogMulP:vec3(0.19,0.19,0.27))':'(fogPost>0.5?(mix(vec3(dot(gd,vec3(0.2126,0.7152,0.0722))),gd,0.38)*vec3(0.84,0.94,1.1)*mix(0.42,0.17,uNightF)+vec3(0.010,0.013,0.018)*(1.0-uNightF)):gd*vec3(0.19,0.19,0.27))';
function fogPatch(mat,own){
  mat.onBeforeCompile=function(sh){
    sh.uniforms.fogTex={value:fogTex};sh.uniforms.fogHalf={value:HALF};sh.uniforms.fogOff=FOGOFF;sh.uniforms.fogPost=FOGPOST;sh.uniforms.uNightF=NIGHTU;sh.uniforms.fogMulP=FOGMULP;sh.uniforms.fogTint=FOGTINT;if(own)sh.uniforms.ownTex={value:ownTex};
    var atm=ATQ>0;   // atmosféra (30-teren): stíny mraků a výšková mlha, na low nic
    if(atm){sh.uniforms.uCloud=ATMOU.uCloud;sh.uniforms.uAtF=ATMOU.uAtF;sh.uniforms.uAtC=ATMOU.uAtC;sh.uniforms.uAtD=ATMOU.uAtD;}
    sh.vertexShader=chunkIns((atm?'varying float vFogY;\n':'')+'varying vec2 vFogW;\n'+sh.vertexShader,'project_vertex','vec4 fwp=vec4(transformed,1.0);\n#ifdef USE_INSTANCING\nfwp=instanceMatrix*fwp;\n#endif\nfwp=modelMatrix*fwp;vFogW=fwp.xz;'+(atm?'vFogY=fwp.y;':''));
    sh.fragmentShader=chunkIns('uniform sampler2D fogTex;uniform float fogHalf;uniform float fogOff;uniform float fogPost;uniform float uNightF;uniform vec3 fogMulP;uniform vec4 fogTint;varying vec2 vFogW;\n'+(own?'uniform sampler2D ownTex;\n':'')+sh.fragmentShader,'colorspace_fragment','float fogv=max(fogOff,texture2D(fogTex,clamp((vFogW+fogHalf)/(2.0*fogHalf),0.0,1.0)).r);\nvec3 gd=fogPost>0.5?gl_FragColor.rgb:pow(max(gl_FragColor.rgb,vec3(0.0)),vec3(1.0/2.2));\ngd=mix('+FOGUN+',gd,fogv);\n'+(own?'vec4 owc=texture2D(ownTex,clamp((vFogW+fogHalf)/(2.0*fogHalf),0.0,1.0));\nvec3 tw=owc.rgb*(0.45+0.55*fogv);float ta=owc.a*.85;\nif(fogPost>0.5){vec3 lm=mix(gd,tw,ta);vec3 dm=pow(mix(pow(max(gd,vec3(0.0)),vec3(1.0/2.2)),tw,ta),vec3(2.2));gd=mix(dm,lm,max(mix(fogTint.x,fogTint.y,uNightF),fogv*mix(fogTint.z,fogTint.w,uNightF)));}else gd=mix(gd,tw,ta);\n':'')+'gl_FragColor.rgb=fogPost>0.5?gd:pow(gd,vec3(2.2));\n',true);
    if(atm){
      sh.fragmentShader=(ATMO_CLOUD_GLSL+'\n'+ATMO_FOG_GLSL+'\nvarying float vFogY;\n')+sh.fragmentShader;
      if(!mat.isMeshBasicMaterial){   // Basic (otisky, aditivní částice) bez mlhy a stínů mraků
        sh.fragmentShader=chunkIns(sh.fragmentShader,'opaque_fragment','gl_FragColor.rgb=atFog(gl_FragColor.rgb,vec3(vFogW.x,vFogY,vFogW.y));');
        sh.fragmentShader=chunkIns(sh.fragmentShader,'lights_fragment_end','{float atc=atCloud(vFogW);reflectedLight.directDiffuse*=atc;reflectedLight.directSpecular*=atc;}');}   // jen přímé světlo (slunce), ne ambient
    }
  };
  return mat;
}
function fogIdx(x,z){var i=Math.floor((x+HALF)/FC),j=Math.floor((z+HALF)/FC);if(i<0||j<0||i>=NF||j>=NF)return -1;return j*NF+i;}
function visNow(x,z){var k=fogIdx(x,z);return k>=0&&VIS[k]===1;}   // pohled ME (jen vizuál a UI)
function visT(t,x,z){var k=fogIdx(x,z);return k>=0&&VISS[t][k]===1;}   // simulace: vidí lidský tým t
function setME(t){ME=t;VIS=VISS[t];EXPL=EXPS[t];ents.forEach(function(e){if(e.b)e.seen=false;if(e.team===t)e.mesh.visible=true;});if(FOGD){FOGD.fill(0);fogVis(true);}}   // přepnutí pohledu (MP, testy); simulaci nemění
function shownP(e){return e.osm||e.team===ME||(e.b?!!e.seen:visNow(e.x,e.z));}
function stampVis(V,x,z,r){
  var ci=(x+HALF)/FC,cj=(z+HALF)/FC,rr=r/FC,r2=rr*rr;
  var i0=Math.max(0,Math.floor(ci-rr)),i1=Math.min(NF-1,Math.ceil(ci+rr)),j0=Math.max(0,Math.floor(cj-rr)),j1=Math.min(NF-1,Math.ceil(cj+rr));
  for(var j=j0;j<=j1;j++){var dz=j+.5-cj;for(var i=i0;i<=i1;i++){var dx=i+.5-ci;if(dx*dx+dz*dz<=r2)V[j*NF+i]=1;}}
}
function fogUpdate(instant){fogSim();fogVis(instant);}
function fogSim(){   // viditelnost pro simulaci (VISS, EXPS) pro každý lidský tým, volá se z pevného kroku
  fogTk=0;
  var vk=(1-.35*WX.k)*SIMD.nk;
  for(var t=0;t<3;t++){if(!HUMAN[t])continue;var V=VISS[t],X=EXPS[t],pk=PW[t].k;
    V.fill(0);
    for(var i=0;i<ents.length;i++){var e=ents[i];if(!e.dead&&e.team===t){stampVisF(V,e.x,e.z,(e.prog<1?e.def.sight*.5:e.def.sight)*vk*(e.type==='radar'&&pk<1?Math.max(.25,pk):1)*(e.zvk||1)*vysVK(e));
      if(e.av&&e.av.tr.length)for(var rk=0;rk<e.av.tr.length;rk+=3)if(e.av.tr[rk+2]>time)stampVis(V,e.av.tr[rk],e.av.tr[rk+1],RECON_R);}}   // stopa průzkumného letounu (60-simulace)
    garVis(t,V,vk);   // posádky budov (38-budovy-vyska)
    for(var si=0;si<SECTORS.length;si++){var S=SECTORS[si];if(S.owner===t)stampVis(V,S.x,S.z,200);}
    zonVis(t,V);   // zóny dominant (37-zony): pozorovatelny
    for(var k=0;k<V.length;k++)if(V[k])X[k]=1;
    zonRadar(t,V);}   // radar: jen aktuální viditelnost, ne prozkoumání
}
function fogVis(instant){   // vykreslení mlhy a viditelnost modelů po snímku
  var i,e,fc=fogCanvas.getContext('2d'),img=fc.createImageData(NF,NF),d=img.data;
  for(var k=0;k<VIS.length;k++){
    var tg=VIS[k]?255:(EXPL[k]?100:0),v=FOGD[k];
    FOGD[k]=instant?tg:(v<tg?Math.min(tg,v+80):Math.max(tg,v-40));
    d[k*4+3]=VIS[k]?0:(EXPL[k]?112:220);
  }
  fc.putImageData(img,0,0);
  fogTex.needsUpdate=true;
  for(i=0;i<ents.length;i++){
    e=ents[i];if(e.dead||e.team===ME)continue;
    var v2=visNow(e.x,e.z);
    if(e.b){if(v2)e.seen=true;e.mesh.visible=!!e.seen;}else e.mesh.visible=v2;
  }
  for(i=0;i<fields.length;i++){var f=fields[i],fk=fogIdx(f.x,f.z);f.known=fk>=0&&EXPL[fk]===1;if(f.amt>0)f.mesh.visible=f.known;}
  for(i=selection.length-1;i>=0;i--)if(!shownP(selection[i])){selection.splice(i,1);refreshPanel();}
}

// ---------- sektory čtvrtí ----------
var SEEDS=[['Staré Modřany',-980,-1760],['Modřany-sídliště',-430,-1320],['Modřanská rokle',560,-1660],['Písnice',1380,-1450],['Modřany-jih',-650,-680],['Komořany',-1150,-80],['Komořanský les',-560,520],['Letiště Točná',268,173],['Cholupice',1450,-150],['Čihadlo',20,1250],['Šance',-850,1600],['Točná',760,1650],
 ['Zbraslav',-2094,1257],['Lahovice',-1816,-136],['Radotín-přístav',-2219,-717],['Velká Chuchle',-2702,-2651],['Hodkovičky',-883,-3550],['Kamýk',1104,-3086],
 ['Jalový Dvůr',2604,-3224],['Libuš',2917,-2104],['Písnice-východ',3150,-650],['Kamínek',3300,2475],['Dolní Břežany',2350,2650],['Lhota',699,3350],
 ['Hradiště',-1370,2895],['Jarov',-1950,3450],['Lipence',-3400,1450],['Baně',-3150,3400],['Cholupický vrch',1050,-700],['Lipiny',-200,-2700],['Kalibárna',2671,-1140],['Borový rybník',1154,-2333],['Spartak Modřany',146,-1943]];
var SECT=null,SECTORS=[],AIRS=7,secT=0,holdT=[0,0,0],ownTex,ownData,ownCanvas,NEEDS=7,HOLD=180,SECOFF=false,EXPLBAK=null,SEENBAK=[];
function sectorAtRaw(x,z){var wx=x+70*Math.sin(z*.0045)+40*Math.sin(x*.011),wz=z+70*Math.sin(x*.004)+40*Math.cos(z*.012),b=0,bd=1e18;for(var i=0;i<SEEDS.length;i++){var dx=wx-SEEDS[i][1],dz=wz-SEEDS[i][2],d=dx*dx+dz*dz;if(d<bd){bd=d;b=i;}}return b;}
function sectorAt(x,z){var k=fogIdx(x,z);return k<0?-1:SECT[k];}
function sectorOwnerAt(x,z){var s=sectorAt(x,z);return s<0?-2:SECTORS[s].owner;}
function drapedRing(x,z,R,w,col,op){
  var P=[],idx=[],n=72;
  for(var i=0;i<=n;i++){var a=i/n*Math.PI*2,c=Math.cos(a),s=Math.sin(a);
    P.push(x+c*(R-w/2),H(x+c*(R-w/2),z+s*(R-w/2))+.6,z+s*(R-w/2),x+c*(R+w/2),H(x+c*(R+w/2),z+s*(R+w/2))+.6,z+s*(R+w/2));
    if(i>0){var k=(i-1)*2;idx.push(k,k+2,k+1,k+1,k+2,k+3);}}
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setIndex(idx);
  var m=new THREE.Mesh(g,new THREE.MeshBasicMaterial({color:col,transparent:true,opacity:op,depthWrite:false,side:THREE.DoubleSide,forceSinglePass:true}));m.renderOrder=3;scene.add(m);return m;
}
function sectorInit(){
  if(!SEEDS.local){SEEDS=m2Seeds(SEEDS.map(function(s){return [s[0],legLX(s[1],s[2]),legLZ(s[1],s[2]),s[0]==='Letiště Točná'?'air':''];}).filter(function(s){return Math.abs(s[1])<HALF-160&&Math.abs(s[2])<HALF-160;}));SEEDS.local=true;}   // beta2: převod LEGX a doplnění jmen z dat mimo domácí výsek
  NEEDS=Math.floor(SEEDS.length/2)+1;
  var km=Math.round(HALF/500);document.querySelectorAll('.nkm').forEach(function(e){e.textContent=km+' × '+km;});document.querySelectorAll('.nsec').forEach(function(e){e.textContent=SEEDS.length;});document.querySelectorAll('.nneed').forEach(function(e){e.textContent=NEEDS;});
  SECT=new Uint8Array(NF*NF);
  for(var j=0;j<NF;j++)for(var i=0;i<NF;i++)SECT[j*NF+i]=sectorAtRaw(i*FC-HALF+FC/2,j*FC-HALF+FC/2);
  ownData=new Uint8Array(NF*NF*4);
  ownTex=new THREE.DataTexture(ownData,NF,NF,THREE.RGBAFormat,THREE.UnsignedByteType);ownTex.magFilter=ownTex.minFilter=THREE.LinearFilter;
  ownCanvas=document.createElement('canvas');ownCanvas.width=ownCanvas.height=NF;
  SECTORS=SEEDS.map(function(s,i){
    var q=findFree(s[1],s[2],8,260);if(sectorAt(q[0],q[1])!==i)q=[s[1],s[2]];
    var g=new THREE.Group(),y=H(q[0],q[1]);
    var pole=new THREE.Mesh(new THREE.CylinderGeometry(.18,.22,14,8),new THREE.MeshLambertMaterial({color:0xd8d8d0}));pole.position.y=7;pole.castShadow=true;g.add(pole);
    var clothM=new THREE.MeshLambertMaterial({color:0xf0e8d8,side:THREE.DoubleSide});
    var cloth=new THREE.Mesh(new THREE.PlaneGeometry(6,3.6,6,1),clothM);cloth.position.set(3.1,12,0);g.add(cloth);
    var base=new THREE.Mesh(new THREE.CylinderGeometry(1.6,2,1,10),new THREE.MeshLambertMaterial({color:0x9e9a90}));base.position.y=.5;g.add(base);
    g.position.set(q[0],y,q[1]);scene.add(g);
    var ring=drapedRing(q[0],q[1],60,1.6,0xf0e8d8,.55);
    return {id:i,name:s[0],x:q[0],z:q[1],owner:-1,cap:0,flag:g,cloth:cloth,clothM:clothM,ring:ring,contest:0};
  });
  AIRS=MAP2.on?m2AirIdx(SEEDS):SEEDS.findIndex(function(s){return s[0]==='Letiště Točná';});
}
var OWNC=[[63,164,255],[230,80,56],[240,194,60],[245,236,214]];
function paintOwn(){
  var c=ownCanvas.getContext('2d'),img=c.createImageData(NF,NF),d=img.data;
  for(var j=0;j<NF;j++)for(var i=0;i<NF;i++){
    var k=j*NF+i,s=SECT[k],o=SECTORS[s].owner,col=OWNC[o<0?3:o];
    var bd=(i>0&&SECT[k-1]!==s)||(i<NF-1&&SECT[k+1]!==s)||(j>0&&SECT[k-NF]!==s)||(j<NF-1&&SECT[k+NF]!==s);
    var a=bd?(o<0?60:90):(o<0?0:14);   // V1: hranice sektoru 215→90 a vnitřek 40→14 (na světlé zemi dělaly sněhobílomodrý závoj)
    ownData[k*4]=col[0];ownData[k*4+1]=col[1];ownData[k*4+2]=col[2];ownData[k*4+3]=a;
    d[k*4]=col[0];d[k*4+1]=col[1];d[k*4+2]=col[2];d[k*4+3]=bd?(o<0?110:230):(o<0?0:70);
  }
  c.putImageData(img,0,0);ownTex.needsUpdate=true;
  SECTORS.forEach(function(S){var hex=S.owner<0?0xf0e8d8:TC[S.owner];S.clothM.color.setHex(hex);S.ring.material.color.setHex(hex);S.ring.material.opacity=S.owner<0?.5:.75;});
}
function ownedCount(t){var n=0;SECTORS.forEach(function(S){if(S.owner===t)n++;});return n;}
function sectorUpdate(dt){
  secT+=dt;
  SECTORS.forEach(function(S,i){S.cloth.rotation.y=Math.sin(anim*2+i)*.25;});
  if(secT<.5)return;
  var step=secT;secT=0;var changed=false;
  SECTORS.forEach(function(S){
    var n0=0,n1=0,w1=0,w2=0;
    for(var i=0;i<ents.length;i++){var e=ents[i];if(e.dead||e.b||e.def.air||e.team===NEUT)continue;if(Math.abs(e.x-S.x)>60||Math.abs(e.z-S.z)>60)continue;if(Math.hypot(e.x-S.x,e.z-S.z)<=60){if(e.team===0)n0++;else if(e.team===1)w1++;else w2++;}}
    var rate=100/24,old=S.owner,who=S.who||1;
    // útočící AI strana: pokud je jen jedna AI přítomna, ta se stává „who“
    n1=w1+w2;var lone=(w1&&!w2)?1:((w2&&!w1)?2:0);
    S.contest=((n0?1:0)+(w1?1:0)+(w2?1:0))>=2?1:0;
    if(n1&&!lone&&!n0){/* dvě AI se perou o sektor – nic se nemění */}
    else if(n0&&!n1)S.cap=Math.min(100,S.cap+rate*Math.min(3,n0)*step);
    else if(lone&&!n0){
      if(S.cap>0)S.cap=Math.max(0,S.cap-rate*Math.min(3,n1)*step);
      else if(who!==lone&&S.cap<0){S.cap=Math.min(0,S.cap+rate*Math.min(3,n1)*step);if(S.cap>=0)S.who=lone;}
      else{S.who=lone;S.cap=Math.max(-100,S.cap-rate*Math.min(3,n1)*step);}
    }
    else if(!n0&&!n1){var tg=S.owner===0?100:(S.owner>0?-100:0);S.cap+=cl(tg-S.cap,-rate*.5*step,rate*.5*step);}
    who=S.who||1;
    if(S.cap>=100)S.owner=0;else if(S.cap<=-100)S.owner=who;else if((S.owner===0&&S.cap<=0)||(S.owner>0&&S.cap>=0))S.owner=-1;
    if(S.owner!==old){changed=true;if(S.owner>=0)heroXP(S.owner,60);
      if(S.owner===ME)auChime('capture');else if(old===ME)auChime('lost');
      if(S.owner===ME)msg('🚩 Zabrali jsme sektor '+S.name+(S.id===AIRS?' – můžeš postavit Heliport!':''),3000);
      else if(old===ME)msg('⚠ Ztratili jsme sektor '+S.name,3000);
      else if(S.owner>=0&&visNow(S.x,S.z))msg(TNAME[S.owner]+' zabrali sektor '+S.name,2500);
    }
    if(S.owner>=0)credits[S.owner]+=1.2*step*(!HUMAN[S.owner]?DIFF[diff].inc:1);
  });
  if(changed)paintOwn();
  if(RULES.res2&&RSRC.length)rsSim(step);   // zdroje vody a benzínu: zabírání stejně jako sektory
  for(var t=0;t<=NEN&&!SECOFF;t++){
    if(ownedCount(t)>=NEEDS){if(holdT[t]===0)msg(t===ME?'Držíš většinu sektorů! Vydrž '+Math.round(HOLD/60)+' minuty a vyhraješ.':'⚠ Soupeř drží většinu sektorů – za '+Math.round(HOLD/60)+' minuty vyhraje!',4500);holdT[t]+=step;if(holdT[t]>=HOLD){endGame(t===ME,'sectors');return;}}
    else holdT[t]=0;
  }
}

// ---------- průběh hry ----------
// volné místo pro jednotku nebo budovu: kruh r průchozí (areaFree) a střed v platné souvislé oblasti (navRegOk, ne dvůr ani kapsa; veh = i vozidlová
// mřížka). Když do maxR nic, nejbližší průchozí buňka platné oblasti bez omezení vzdálenosti (navSpawnCell) – nikdy bod v budově.
function findFree(x,z,r,maxR,veh){
  for(var rr=0;rr<=maxR;rr+=8){
    var n=Math.max(1,Math.round(rr/6));
    for(var k=0;k<n;k++){var a=k/n*6.283+rr*.1,px=x+Math.cos(a)*rr,pz=z+Math.sin(a)*rr;if(Math.abs(px)<HALF-r-30&&Math.abs(pz)<HALF-r-30&&areaFree(px,pz,r)){
      var c=navCell(px,pz);if(navRegOk(c,false)&&(!veh||(NAVV[c]>0&&navRegOk(c,true))))return [px,pz];}}
  }
  var q=navSpawnCell(x,z,veh);
  return q?[q[0]*CS-HALF+CS/2,q[1]*CS-HALF+CS/2]:[x,z];
}
function resetWorld(){
  BINFO.forEach(function(b){b.dead=false;b.hp=b.maxhp;b.hitT=0;if(b.rubble){scene.remove(b.rubble);b.rubble.geometry.dispose();b.rubble=null;}});
  var g=BMESH.geometry,pa=g.attributes.position,ca=g.attributes.color;pa.array.set(BPOS0);ca.array.set(BCOL0);pa.clearUpdateRanges();ca.clearUpdateRanges();pa.needsUpdate=true;ca.needsUpdate=true;bDirty={pos:[1e9,-1],col:[1e9,-1]};
  collapsing=[];DMGB=[];if(typeof m2LmReset==='function')m2LmReset();
  NAV.set(NAV0);NAVF.set(NAVF0);calcNAVV(0,0,NC-1,NC-1);
  for(var k=0;k<3;k++)if(TREES[k]){var im=TREES[k].instanceMatrix;im.array.set(TREE0[k]);im.clearUpdateRanges();im.needsUpdate=true;}
  tDirty=[[1e9,-1],[1e9,-1],[1e9,-1]];trackReset();for(var key in TGRID)TGRID[key].forEach(function(t){t.down=0;t.hid=0;});treeLodReset();PROPDIRTY=true;
}
function pickBases(){
  var M2=HALF-380,need=NEN>1?3:2;
  for(var t=0;t<900;t++){
    var pts=[];
    for(var k=0;k<need;k++)pts.push([(SRND()*2-1)*M2,(SRND()*2-1)*M2]);
    var minD=need>2?(HALF>2000?2300:1500):2300,maxD=1e9,bad=false,i,j;
    for(i=0;i<need&&!bad;i++){var sa=sectorAt(pts[i][0],pts[i][1]);if(sa===AIRS)bad=true;for(j=0;j<i;j++){var dij=Math.hypot(pts[i][0]-pts[j][0],pts[i][1]-pts[j][1]);if(dij<minD||dij>maxD||sectorAt(pts[j][0],pts[j][1])===sa)bad=true;}}
    if(bad)continue;
    var fs=pts.map(function(q){return findFree(q[0],q[1],30,140);});
    for(i=0;i<need&&!bad;i++){if(!areaFree(fs[i][0],fs[i][1],30)||sectorAt(fs[i][0],fs[i][1])===AIRS)bad=true;for(j=0;j<i;j++)if(Math.hypot(fs[i][0]-fs[j][0],fs[i][1]-fs[j][1])<minD-100)bad=true;}
    if(bad)continue;
    var ok=true;for(i=1;i<need;i++){var pth=findPath(fs[0][0],fs[0][1],fs[i][0],fs[i][1],true,400000*(HALF/2000)*(HALF/2000));if(!pth||!pth.found)ok=false;}
    if(!ok)continue;
    return fs;
  }
  var fb=[findFree(-520,-1560,30,400),findFree(470,1430,28,400)];if(need>2)fb.push(findFree(1350,-950,28,400));
  return fb;
}
function placeFields(P,E,X){
  var list=[],BS=X?[P,E,X]:[P,E];
  function ok(x,z){return list.every(function(f){return Math.hypot(f[0]-x,f[1]-z)>330;})&&BS.every(function(B){return Math.hypot(x-B[0],z-B[1])>170;});}
  BS.forEach(function(B){var n=0;for(var t=0;t<80&&n<2;t++){var a=SRND()*6.283,r=220+SRND()*200,q=findFree(B[0]+Math.cos(a)*r,B[1]+Math.sin(a)*r,26,120);if(areaFree(q[0],q[1],26)&&ok(q[0],q[1])){list.push([q[0],q[1],3200]);n++;}}});
  for(var t=0;t<500&&list.length<Math.round((X?17:13)*Math.max(1,(HALF/2000)*(HALF/2000)*.75));t++){var x=(SRND()*2-1)*(HALF-160),z=(SRND()*2-1)*(HALF-160),q=findFree(x,z,26,100);
    if(areaFree(q[0],q[1],26)&&ok(q[0],q[1])&&BS.every(function(B){return Math.hypot(q[0]-B[0],q[1]-B[1])>480;}))list.push([q[0],q[1],2600+SRND()*1200]);}
  list.forEach(function(f){makeField(f[0],f[1],Math.round(f[2]));});
}
// bitva z tažení (42-strateg, STRG.bt*): STGP = parametry z #boot čekající na další newGame (jen auto start po přenačtení), STGB = parametry běžící bitvy; každé jiné newGame je vynuluje
var STGB=null,STGP=null;
function newGame(){
  STGB=STGP;STGP=null;if(STGB){SIMSEED=STGB.seed;MISSEL=null;CAMPI=-1;C2RUN=false;$('mis').value='0';if($('nen'))$('nen').value='1';}   // bitva z tažení je vždy rychlá 1v1 bez mise
  dailyBegin();   // denní bitva (85-menu-mp): nastaví semínko, frakci, výsek; jiné newGame příznak zruší
  weeklyBegin();   // týdenní výzva (85-menu-mp), vylučuje se s denní bitvou; nastaví WKRULE (jinak null)
  warmPending();   // modely došly až po limitu čekání: shadery se přeloží teď (start bitvy), ne v prvním boji
  envReset();nextId=1;FSTAMP=0;tickNo=0;CMDQ=[];cmdSeq=0;RSTAT[0]=RSTAT[1]=RSTAT[2]=RSTAT[3]=0;
  srndSeed(SIMSEED!==null?SIMSEED:(typeof window.__simSeed==='number'?window.__simSeed:(Math.random()*4294967296)>>>0));SIMSEED=null;   // MP/testy: window.__simSeed (nebo SIMSEED) před newGame
  if(gamesN++>0)resetWorld();
  FACT=[menuFac,menuFac==='pra'?'poust':'pra','syn'];if(MISSEL){mission=0;NEN=MISSEL.nen===2?2:1;}else if(CAMPI>=0&&CAMPD[CAMPI]){mission=CAMPD[CAMPI].mode;NEN=CAMPD[CAMPI].nen;}else{mission=+$('mis').value||0;NEN=(mission===0&&+($('nen')||{value:1}).value===2)?2:1;}DEAD=[false,false,false];missionT=0;airHold=0;wormK=mission===3?.45:1;GRP={};weatherReset();time=0;if(typeof g6Reset==='function')g6Reset();
  ents.forEach(function(e){scene.remove(e.mesh);ugFree(e.mesh);if(e.b)markDyn(e,-1);});
  fields.forEach(disposeField);
  fx.forEach(function(f){fxEnd(f.o);});BEAMQ.length=0;FIR.clear();SMK.clear();fxReset();clearDecals();wrecksClear();corpsesClear();
  shots.forEach(function(s){scene.remove(s.m);});shots=[];
  ents=[];fields=[];fx=[];selection=[];pathQReset();sgReset();cancelPlace();
  worm.on=false;worm.warn=0;worm.grp.visible=false;worm.ring.visible=false;
  var D=DIFF[diff];
  credits=[0,1,2].map(function(t){return HUMAN[t]?(WKRULE==='chudoba'?350:700):D.cred;});water=[150,150,150];fuel=[150,150,150];AINS={};time=0;nextWorm=240;aiT=0;aiWave=D.wave;AIWV=[0,D.wave,D.wave];aipReset();paused=false;shake=0;holdT=[0,0,0];secT=0;SECOFF=false;
  garReset();   // posádky budov (38-budovy-vyska)
  brgReset();   // mosty (39-mosty): všechny celé, nálože pryč (NAV obnovil resetWorld)
  metReset();   // metro (41-metro): bez cestujících a min
  zonReset();   // zóny dominant (37-zony): vlastníci podle dat dřív než první fogUpdate (zonVis nesmí vidět stav minulé hry)
  var bp=STGB?STRG.btBases():pickBases();BASEP[0]=bp[0];BASEP[1]=bp[1];if(NEN>1)BASEP[2]=bp[2];
  RULES.res2=!(MISSEL&&MISSEL.start&&MISSEL.start.res2===false);RSDRY=[[0,0],[0,0],[0,0]];RSRC=[];   // boj o vodu a benzín: nové hry (mise může vypnout start.res2:false); zdroje až po misApply
  var P=BASEP[0],E=BASEP[1],X=NEN>1?BASEP[2]:null;
  spawn('hq',0,P[0],P[1]);spawn('hq',1,E[0],E[1]);if(X)spawn('hq',2,X[0],X[1]);
  placeFields(P,E,X);
  SECTORS.forEach(function(S){S.owner=-1;S.cap=0;S.contest=0;S.who=1;});
  var s0=sectorAt(P[0],P[1]),s1=sectorAt(E[0],E[1]);if(s0>=0){SECTORS[s0].owner=0;SECTORS[s0].cap=100;}if(s1>=0){SECTORS[s1].owner=1;SECTORS[s1].cap=-100;SECTORS[s1].who=1;}if(X){var s2=sectorAt(X[0],X[1]);if(s2>=0){SECTORS[s2].owner=2;SECTORS[s2].cap=-100;SECTORS[s2].who=2;}}paintOwn();
  function near(e,type,n){for(var k=0;k<n;k++){var a=k*1.3+.5,q=findFree(e[0]+Math.cos(a)*35,e[1]+Math.sin(a)*35,4,80);spawn(type,e===P?0:(e===E?1:2),q[0],q[1]);}}
  [P,E,X].forEach(function(B,tm){if(!B)return;near(B,'harv',2);near(B,'soldier',HUMAN[tm]?4:3);if(HUMAN[tm]||!MISSEL)near(B,'scout',1);});   // lidský tým: 4 pěšáci a průzkumník, AI: 3 pěšáci a průzkumník (velitel AI vidí jen to, co prozkoumá); mise ze stavebnice si síly určují samy
  if(STGB){SECOFF=true;STRG.btForces(P,E);msg('⚔ Tažení: zničte nepřátelské velitelství uprostřed sektoru.',7000);}   // síly z armád tažení
  enemyRally={x:E[0]-(E[0]-P[0])*.08,z:E[1]-(E[1]-P[1])*.08};ENR[1]=enemyRally;ENR[2]=X?{x:X[0]-(X[0]-P[0])*.08,z:X[1]-(X[1]-P[1])*.08}:{x:0,z:0};
  VISS.forEach(function(v){v.fill(0);});EXPS.forEach(function(v){v.fill(0);});FOGD.fill(0);fogUpdate(true);
  if(!(typeof W2!=='undefined'&&W2.on)){cam.x=BASEP[ME][0];cam.z=BASEP[ME][1]+30;cam.dist=TOUCH?380:320;cam.yaw=0;cam.pa=true;cam.top=false;}   // na Mapě Prahy (otevřené dřív než doběhl init, např. #mapa&tazeni) kameru nepřebíjet
  boxMode=false;amoveMode=false;['tbBox','tbAtk'].forEach(function(id){$(id).classList.remove('on');});
  setSel([]);$('banner').className='';radioClear();setSpeed(1);
  applyMission();campApply();misApply();
  zonRefresh();   // zóny dominant (37-zony): účinky na jednotkách po rozmístění startu (mise)
  if(!RSQUIET)rsSetup();else{RSRC=[];rsVisBuild();}   // podle skutečné základny (mise s start.hq ji přesouvá); načtení hry je nastaví samo
  if(RULES.res2&&RSRC.length&&!RSQUIET&&!(MSTATE&&!MSTATE.base))msg('💧⛽ Voda a benzín jsou na mapě – drž zdroje, jinak jedeš z nouzových studní.',7000);
}
function hqDown(t){
  // konec hry: padne-li velitelství lidského týmu, nebo zbude jen jeden tým; výsledek (výhra / prohra) se zobrazí podle ME
  DEAD[t]=true;
  if(MSTATE){if(t!==ME)msg('💥 '+TNAMEHQ[t]+' velitelství padlo!',4000);return;}   // mise ze stavebnice: konec řeší úkoly a spouštěče (destroy, win/lose)
  var left=0;for(var k=0;k<=NEN;k++)if(!DEAD[k])left++;
  if(HUMAN[t]||left<=1){endGame(!DEAD[ME]);return;}
  msg('💥 '+TNAMEHQ[t]+' velitelství padlo! Zbývá ještě jeden soupeř.',5000);
}
function endGame(win,reason){
  if(state==='over')return;
  state='over';if(MP.on){MP.over=true;MP.phase='over';MP.menu=false;paused=false;}auChime(win?'win':'lose');
  EXPLBAK=null;SEENBAK=[];
  if(win&&reason==='sectors'&&!MP.on&&!SECOFF){EXPLBAK=EXPL.slice();ents.forEach(function(e){if(e.b&&!e.seen)SEENBAK.push(e);});}   // mapa se odhalí jen na obrazovce výsledku; při „Pokračovat“ se vrátí
  EXPL.fill(1);ents.forEach(function(e){if(e.b)e.seen=true;});
  showMenu('res');
  $('mt').textContent=win?'Vítězství!':'Porážka';
  $('ms').textContent=reason==='mission'?(win?'Mise splněna – ':'Mise selhala – ')+(MSTATE?MSTATE.d.n:(CAMPI>=0?CAMPD[CAMPI].n:MISN[mission]))+'.':reason==='sectors'?(win?'Ovládl jsi většinu čtvrtí ve výseku Prahy.':'Nepřítel ovládl většinu čtvrtí.'):reason==='disc'?'Soupeř se odpojil.':reason==='time'?'Čas vypršel – blesková válka se musí vyhrát do 20 minut.':(win?'Nepřátelské velitelství leží v troskách.':'Naše velitelství padlo.');
  $('card').dataset.res=win?'win':'lose';
  var sc1=function(k,v){return '<div><span>'+esc(k)+'</span><b>'+esc(String(v))+'</b></div>';};
  var st='<div class="pst rst">'+sc1('Čas',$('clock').textContent)+sc1('Ztráty',RSTAT[0]+' '+(RSTAT[0]===1?'jednotka':RSTAT[0]>=2&&RSTAT[0]<=4?'jednotky':'jednotek'))+sc1('Zničeno',RSTAT[1]+' nepřátel'+(RSTAT[3]?' a '+RSTAT[3]+' staveb':''))+sc1('Sektory',ownedCount(ME)+' / '+SECTORS.length)+(ZON.on?sc1('Prestiž',Math.round(PRESTIGE[ME])):'')+(HERO[ME].rec?sc1(hkit(ME).name,'úroveň '+HERO[ME].lvl):'')+'</div>',h;
  if(STGB){var bt=STRG.btEnd(win);h='<p id="stgbres">'+esc(win?'Sektor je dobytý. Armáda se vrací do tažení se zbylou silou.':'Útok se nezdařil. Zbytky armády se stahují.')+'</p>'+st+'<div class="ctas"><button class="cta pri" id="stgbback" disabled>Zpět do tažení<small>výsledek se zapisuje…</small></button></div>';}
  else if(DAILY.run)h=dailyEnd(win,reason,st);
  else if(WEEKLY.run)h=weeklyEnd(win,reason,st);
  else if(CAMPI>=0){var ce=campEnd(win);var sc=win&&reason==='sectors'&&!SECOFF;h=ce+st+'<div class="ctas">'+(sc?'<button class="cta pri" data-act="secoff">Pokračovat v boji<small>do zničení nepřítele</small></button>':'')+(win?camp2NextBtn(!sc):'')+'<button class="cta'+(win?'':' pri')+'" data-cm="'+CAMPI+'">Hrát misi znovu</button><button class="cta" data-t="camp">Přehled kampaně</button></div>';}
  else if(MSTATE&&C2RUN)h=camp2End(win)+misResHTML()+st+'<div class="ctas">'+(win?camp2NextBtn(true):'')+'<button class="cta'+(win&&camp2Next()?'':' pri')+'" data-act="misagain">Hrát misi znovu</button><button class="cta" data-t="camp">Přehled kampaně</button></div>';
  else if(MSTATE&&MSTATE.d.id==='vycvik'){if(win)vycvikDone();h='<p>'+(win?'Výcvik je hotový. Teď už víš, jak se hýbat, bojovat, stavět, hlídat suroviny a používat velitele. Kampaň na tebe čeká, ale nikam nespěchá.':'Tentokrát to nevyšlo, výcvik můžeš kdykoli zopakovat.')+'</p>'+misResHTML()+st+'<div class="ctas">'+(win?'<button class="cta pri" data-t="camp">Začít kampaň<small>první mise je Výsadek u Chuchle</small></button>':'')+'<button class="cta'+(win?'':' pri')+'" data-act="misagain">Hrát výcvik znovu</button><button class="cta" data-t="home">Hlavní menu</button></div>';}
  else if(MSTATE)h='<p>'+(win?'Úkol splněn. ':'Tentokrát to nevyšlo. ')+esc(MSTATE.d.n)+'</p>'+misResHTML()+st+'<div class="ctas"><button class="cta pri" data-act="misagain">Hrát misi znovu</button><button class="cta" data-t="home">Hlavní menu</button></div>';
  else if(MP.on)h='<p>'+(reason==='disc'?'Soupeř opustil hru nebo ztratil spojení, vítězství je tvoje.':win?'Porazil jsi soupeře. Praha je tvoje.':'Soupeř tě porazil. Příště zabírej sektory včas a chraň sběrače.')+'</p>'+st+'<div class="ctas">'+(reason==='disc'?'':'<button class="cta pri" id="mprm" data-act="mprm">Odveta<small>stejný výsek, nové semínko</small></button>')+'<button class="cta'+(reason==='disc'?' pri':'')+'" data-act="mpquit">Zpět do menu<small>nová hra</small></button></div>';
  else if(win&&reason==='sectors'&&!SECOFF)h='<p>Praha je tvoje. Můžeš skončit, nebo dál bojovat o zničení nepřátelského velitelství.</p>'+st+'<div class="ctas"><button class="cta pri" data-act="secoff">Pokračovat v boji<small>do zničení nepřítele</small></button><button class="cta" data-act="again">Hrát znovu<small>stejné nastavení</small></button><button class="cta" data-t="skirm">Změnit nastavení</button><button class="cta" data-t="home">Hlavní menu</button></div>';
  else h='<p>'+(win?'Praha je tvoje a červ se zahrabal zpět do písku.':'Zkus to znovu: zabírej sektory včas, chraň sběrače a postav PVO, pokud má nepřítel letiště.')+'</p>'+st+'<div class="ctas"><button class="cta pri" data-act="again">Hrát znovu<small>stejné nastavení</small></button><button class="cta" data-t="skirm">Změnit nastavení</button><button class="cta" data-t="home">Hlavní menu</button></div>';
  $('mb').innerHTML=h;if(MP.on)mpRmUI();
  if(STGB)STRG.btBind(bt);
}
var introHTML=null,MTAB='home',MREADY=false;
window.__ppLoaded.push('70-ui-mlha-sektory');
