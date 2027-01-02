'use strict';
// Pražská poušť (beta) – jádro hry, část 00-zaklad: základ: $, cl, multiplayer z adresy, verze BUILD, seedovaná náhoda SRND, benchmark #bench.
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
const THREE=window.PPLIB.THREE,mergeGeometries=window.PPLIB.mergeGeometries,EffectComposer=window.PPLIB.EffectComposer,RenderPass=window.PPLIB.RenderPass,ShaderPass=window.PPLIB.ShaderPass,UnrealBloomPass=window.PPLIB.UnrealBloomPass,GTAOPass=window.PPLIB.GTAOPass,SMAAPass=window.PPLIB.SMAAPass,SunLight=window.PPLIB.SunLight,SunLightShadow=window.PPLIB.SunLightShadow;   // Three.js a addony z modulu zavaděče
var $=function(id){return document.getElementById(id);};
var cl=function(v,a,b){return Math.max(a,Math.min(b,v));};
// Multiplayer z adresy: #mp=<kód>[&host=1][&tr=bc|rt|p2p] (po přenačtení výseku navíc boot=… a rb=1). Deterministická Math (mp-math.js)
// se zapne hned při startu stránky, aby i příprava mapy (navigace, budovy) počítala stejně ve všech prohlížečích. Ve hře jednoho hráče se nic nemění.
var MPTR0=(/[#&]tr=(bc|rt|p2p)(?:&|$)/.exec(location.hash)||[])[1]||'';   // vynucený transport z adresy i bez #mp (menu ho předá do nové hry; hlavně pro testy)
var MPP=(function(){var h=location.hash,m=/[#&]mp=([^&]*)/.exec(h);if(!m)return null;var t=/[#&]tr=(bc|rt|p2p)(?:&|$)/.exec(h);
  var ok=/^[A-Za-z0-9_-]{8,40}$/.test(m[1]);   // kód místnosti 8–40 znaků (kratší by šel uhodnout), jinak jen chybová hláška
  return {code:ok?m[1]:'',bad:!ok,host:/[#&]host=1(?:&|$)/.test(h),tr:t?t[1]:'p2p',trx:!!t,rb:/[#&]rb=1(?:&|$)/.test(h),as:/[#&]as=1(?:&|$)/.test(h)};})();
if(MPP&&!MPP.bad&&window.PPMATH)window.PPMATH.install();
// verze bety a stav multiplayeru (logika v sekci „multiplayer 1v1“; tady kvůli pořadí inicializace, menu je čte už při startu)
var WKRULE=null;   // pravidlo týdenní výzvy (85-menu-mp: weeklyBegin z newGame), mimo ni vždy null
var BUILD='13.15',MPPROTO=1,MPTURN=3,MPDELAY=2,MPHASHN=30,MPMAXC=32,MPMAXCH=48000,MPPAUSES=3,MPPAUSEMS=60000,MPDROP=20000,MPLOBBY=60000;
var MP={on:!!MPP,play:false,phase:'',code:MPP?MPP.code:'',host:!!(MPP&&MPP.host),tr:MPP?MPP.tr:'',net:null,peer:null,cand:null,cfg:null,
  lastRx:0,lastTx:0,lastHello:0,lastPing:0,ping:-1,path:'',info:'',menu:false,hidT:0,L:null,over:false,hostId:null,candT:0,helloT:{},txN:0,relaySim:false,nick:'',foe:'',ready:false,rmMine:false,rmTheirs:false,rmGone:false,rmT:0};
// ---------- benchmark #bench ----------
// Náhoda simulace: SRND() je seedovaný generátor (mulberry32, čistě celočíselný), smí ho volat jen simulace (stav entit, suroviny, počasí, AI). Vizuál a zvuk dál používají Math.random, nikdy SRND.
function ppGate(){return window.__ppGate||Promise.resolve();}   // stahování modelů čeká, až je mapa stažená (viz index.html, 99-start mapFetch)
var SR={s:1},SIMSEED=null;
function srndSeed(n){SR.s=n>>>0;}
function SRND(){var t=SR.s=(SR.s+0x6D2B79F5)>>>0;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;}
// Režim #bench (nebo #bench=sekundy): rychlá bitva bez menu, pevné semínko, pevná trasa kamery, měření snímků. Nic se neukládá.
var BENCHM=/(?:^|[#&])bench(?:=(\d+))?(?:&|$)/.exec(location.hash),BENCH=!!BENCHM,BENCHSEC=BENCHM&&+BENCHM[1]>0?+BENCHM[1]:30;
if(BENCH){
  window.__benchOn=true;SIMSEED=12345;
  (function(){
    var a=12345;Math.random=function(){a=(a+0x6D2B79F5)>>>0;var t=a;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};
    var WARM=3,started=false,t0=0,tm=0,prev=0,acc={c:0,t:0,p:{}},dts=[],cs=0,ts=0,ps={},cur='main',done=false,hud=null;   // cur = průchod, kterému se právě počítají volání (rozpis passes)
    function wrapGL(gl){
      var de=gl.drawElements,da=gl.drawArrays,dei=gl.drawElementsInstanced,dai=gl.drawArraysInstanced;
      function tri(m,n,k){if(m===4)acc.t+=Math.floor(n/3)*(k||1);else if(m===5||m===6)acc.t+=Math.max(0,n-2)*(k||1);}
      gl.drawElements=function(m,n,t,o){acc.c++;acc.p[cur]=(acc.p[cur]||0)+1;tri(m,n);return de.call(gl,m,n,t,o);};
      gl.drawArrays=function(m,f,n){acc.c++;acc.p[cur]=(acc.p[cur]||0)+1;tri(m,n);return da.call(gl,m,f,n);};
      if(dei)gl.drawElementsInstanced=function(m,n,t,o,k){acc.c++;acc.p[cur]=(acc.p[cur]||0)+1;tri(m,n,k);return dei.call(gl,m,n,t,o,k);};
      if(dai)gl.drawArraysInstanced=function(m,f,n,k){acc.c++;acc.p[cur]=(acc.p[cur]||0)+1;tri(m,n,k);return dai.call(gl,m,f,n,k);};
    }
    // rozpis průchodů: stíny (shadowMap.render) a jednotlivé passy composeru (main/bloom/grade/output; r128 i r187)
    var PN={RenderPass:'main',UnrealBloomPass:'bloom',GTAOPass:'ao',SMAAPass:'smaa',ShaderPass:'grade',OutputPass:'output'};
    function wrapFn(o,k,label){var f=o[k];o[k]=function(){var pv=cur;cur=label;try{return f.apply(this,arguments);}finally{cur=pv;}};}
    function wrapPasses(){
      if(!renderer.shadowMap.__bw){renderer.shadowMap.__bw=1;wrapFn(renderer.shadowMap,'render','shadow');}
      if(typeof composer!=='undefined'&&composer&&composer.passes)composer.passes.forEach(function(p){if(p.__bw)return;p.__bw=1;wrapFn(p,'render',PN[p.constructor.name]||p.constructor.name);});
    }
    function pct(arr,p){var s=arr.slice().sort(function(x,y){return x-y;});return s[Math.min(s.length-1,Math.max(0,Math.floor(p*(s.length-1))))];}
    function r2(v){return Math.round(v*100)/100;}
    function panel(r){
      var d=document.createElement('div');
      d.style.cssText='position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);z-index:99999;background:rgba(14,10,6,.94);color:#f6e6c8;border:1px solid #3de6d3;border-radius:8px;padding:18px 22px;font:14px/1.5 system-ui,sans-serif;min-width:300px;box-shadow:0 0 40px #000';
      var h=document.createElement('div');h.textContent='Měření výkonu hotovo';h.style.cssText='font-size:17px;font-weight:700;margin-bottom:8px;color:#3de6d3';d.appendChild(h);
      var rows=[['Verze Three.js',r.version],['Průměrné FPS',r.fps_avg],['FPS (5. percentil)',r.fps_p5],['Doba snímku (95. percentil)',r.frame_ms_p95+' ms'],['Draw cally na snímek',r.draw_calls],['Trojúhelníky na snímek',r.triangles],['Rozpis volání',JSON.stringify(r.passes)],['Kvalita',r.q],['Postprocessing',r.post?'ano':'ne'],['Rozlišení',r.w+' × '+r.h+' (DPR '+r.dpr+')'],['Naměřeno snímků',r.frames]];
      rows.forEach(function(x){var l=document.createElement('div');l.style.cssText='display:flex;justify-content:space-between;gap:24px';var s1=document.createElement('span'),s2=document.createElement('b');s1.textContent=x[0];s2.textContent=String(x[1]);l.appendChild(s1);l.appendChild(s2);d.appendChild(l);});
      var txt=JSON.stringify(r);
      var pre=document.createElement('textarea');pre.readOnly=true;pre.value=txt;pre.rows=3;pre.style.cssText='display:block;width:100%;box-sizing:border-box;margin-top:10px;background:#000;color:#f6e6c8;border:1px solid #555;font:12px monospace';d.appendChild(pre);
      var b=document.createElement('button');b.textContent='Kopírovat';b.style.cssText='margin-top:8px;padding:6px 16px;cursor:pointer;background:#3de6d3;border:0;border-radius:4px;font-weight:700';
      b.addEventListener('click',function(){
        var ok=function(){b.textContent='Zkopírováno';};
        var fb=function(){pre.focus();pre.select();try{document.execCommand('copy');ok();}catch(e){b.textContent='Označeno, zkopíruj ručně (Ctrl+C)';}};
        if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(txt).then(ok,fb);}else fb();
      });
      d.appendChild(b);document.body.appendChild(d);
    }
    function psr(n){var o={};for(var k in ps)o[k]=Math.round(ps[k]/Math.max(1,n)*10)/10;return o;}
    function finish(){
      done=true;var n=dts.length,tot=0;for(var i=0;i<n;i++)tot+=dts[i];
      var fp=[];for(i=0;i<n;i++)fp.push(1000/dts[i]);
      var r={fps_avg:r2(n*1000/Math.max(1,tot)),fps_p5:r2(pct(fp,.05)),frame_ms_p95:r2(pct(dts,.95)),draw_calls:Math.round(cs/Math.max(1,n)),triangles:Math.round(ts/Math.max(1,n)),passes:psr(n),version:'r'+THREE.REVISION,q:(window.__q?window.__q().q:'r128'),post:!!(postOn&&composer),dpr:r2(renderer.getPixelRatio()),w:innerWidth,h:innerHeight,frames:n,seconds:r2(tot/1000)};
      window.__bench=r;if(hud)hud.remove();panel(r);
    }
    function tick(now){
      if(done)return;requestAnimationFrame(tick);
      if(!started){
        if(typeof MREADY!=='undefined'&&MREADY&&state==='menu'){a=12345;newGame();   // stejné semínko před výběrem základen = stejná scéna v obou verzích
        state='play';hideMenu();started=true;t0=now;wrapGL(renderer.getContext());
          hud=document.createElement('div');hud.style.cssText='position:fixed;left:50%;top:8px;transform:translateX(-50%);z-index:99999;background:rgba(0,0,0,.7);color:#f6e6c8;padding:4px 12px;border-radius:4px;font:13px system-ui,sans-serif';document.body.appendChild(hud);}
        return;
      }
      var t=(now-t0)/1000;
      // pevná trasa: kruh kolem základny hráče, plynulá změna vzdálenosti a směru pohledu
      var P=BASEP[0],ang=t*.35;
      cam.x=P[0]+Math.cos(ang)*260;cam.z=P[1]+Math.sin(ang)*260;cam.yaw=ang+Math.PI/2;cam.dist=260+90*Math.sin(t*.5);
      wrapPasses();
      if(t<WARM){hud.textContent='Benchmark: zahřívání…';acc.c=0;acc.t=0;acc.p={};prev=now;return;}
      if(!tm)tm=now;
      var el=(now-tm)/1000;
      if(prev&&!document.hidden){dts.push(now-prev);cs+=acc.c;ts+=acc.t;for(var k in acc.p)ps[k]=(ps[k]||0)+acc.p[k];}
      acc.c=0;acc.t=0;acc.p={};prev=now;
      hud.textContent='Benchmark: '+Math.max(0,Math.ceil(BENCHSEC-el))+' s';
      if(el>=BENCHSEC&&dts.length>0)finish();
    }
    document.addEventListener('visibilitychange',function(){prev=0;});   // po návratu ze skryté záložky nezapočítat obří dt
    requestAnimationFrame(tick);
  })();
}
var TC=[0x2f9bff,0xe0452f,0xe6b830,0xd2c8b0],TCS=['#3fa4ff','#ff5a40','#f0c23c','#e8ddc4'];   // [3] = neutrální jednotky k náboru (mise, NEUT)
var POPCAP=40;
var TOUCH=(window.matchMedia&&matchMedia('(pointer: coarse)').matches)||('ontouchstart' in window);
if(TOUCH)document.body.classList.add('touch');
var DIFF={easy:{inc:.7,cap:.7,wave:9,cred:450,ai:{plan:30,tactics:['expand','defend','assault'],react:false}},normal:{inc:1,cap:1,wave:6,cred:600,ai:{plan:20,tactics:['expand','defend','assault','raid','feint','siege'],react:true}},hard:{inc:1.4,cap:1.3,wave:5,cred:900,ai:{plan:15,tactics:['expand','defend','assault','raid','feint','siege','drop'],react:true}}},diff='normal',gamesN=0;
var MAPD,HALF,G,NG,HT;
window.__ppLoaded.push('00-zaklad');
