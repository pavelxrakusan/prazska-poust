'use strict';
// Pražská poušť (beta) – jádro hry, část 20-zvuk: zvuk (WebAudio: syntéza za běhu + jednorázové CC0 vzorky z assets/sounds).
// Klasický skript ve sdíleném globálním rozsahu: spouští ho zavaděč v index.html v pevném pořadí (window.PPJS). Viz CLAUDE.md, „Orientace v betě“.
// ================= zvuk (WebAudio – syntéza; jednorázové zvuky navíc z CC0 vzorků, bez nich zůstává syntéza) =================
var AU={ctx:null,on:true,mus:true,last:{},inten:0,alertT:0,musOn:false,drums:false,beat:0,nextBeat:0,chord:0,chordT:0,melT:0,prev:{}};
AU.vol={m:.85,s:1,mu:.55,v:.9};
try{if(localStorage.getItem('pp_snd')==='0')AU.on=false;if(localStorage.getItem('pp_mus')==='0')AU.mus=false;var _volCfg=JSON.parse(localStorage.getItem('pp_vol')||'null');if(_volCfg)for(var _k in AU.vol)if(typeof _volCfg[_k]==='number')AU.vol[_k]=Math.max(0,Math.min(1,_volCfg[_k]));}catch(_){}
function auApplyVol(){if(!AU.ctx)return;var t=AU.ctx.currentTime;AU.master.gain.setTargetAtTime(AU.vol.m,t,.05);AU.sfx.gain.setTargetAtTime(AU.on?AU.vol.s:0,t,.05);}
function auSetVol(k,v){AU.vol[k]=v;try{localStorage.setItem('pp_vol',JSON.stringify(AU.vol));}catch(_){}auApplyVol();}
function auNoise(sec,brown){
  var c=AU.ctx,n=Math.floor(c.sampleRate*sec),b=c.createBuffer(1,n,c.sampleRate),d=b.getChannelData(0),l=0;
  for(var i=0;i<n;i++){var w=Math.random()*2-1;if(brown){l=(l+.02*w)/1.02;d[i]=l*3.5;}else d[i]=w;}
  return b;
}
function auImpulse(sec,decay,dark,pre){
  var c=AU.ctx,n=Math.floor(c.sampleRate*sec),b=c.createBuffer(2,n,c.sampleRate),p0=Math.floor(c.sampleRate*(pre||0));
  for(var ch=0;ch<2;ch++){var d=b.getChannelData(ch),l=0;for(var i=0;i<n;i++){if(i<p0){d[i]=0;continue;}var w=Math.random()*2-1,k=dark?Math.max(.04,.6-dark*(i/n)):1;l+=k*(w-l);d[i]=l*Math.pow(1-i/n,decay)*(dark?1.8:1);}
    }
  return b;
}
function auInit(){
  if(AU.ctx){if(AU.ctx.state==='suspended')AU.ctx.resume();return;}
  var C=window.AudioContext||window.webkitAudioContext;if(!C)return;
  var c;try{c=AU.ctx=new C();}catch(e){return;}
  AU.comp=c.createDynamicsCompressor();AU.comp.threshold.value=-16;AU.comp.ratio.value=5;AU.comp.attack.value=.004;AU.comp.release.value=.2;AU.comp.connect(c.destination);
  AU.lim=c.createDynamicsCompressor();AU.lim.threshold.value=-3;AU.lim.knee.value=0;AU.lim.ratio.value=20;AU.lim.attack.value=.001;AU.lim.release.value=.08;
  AU.comp.disconnect();AU.comp.connect(AU.lim);AU.lim.connect(c.destination);
  AU.master=c.createGain();AU.master.gain.value=AU.vol.m;AU.master.connect(AU.comp);
  AU.sfx=c.createGain();AU.sfx.gain.value=AU.on?AU.vol.s:0;AU.sfx.connect(AU.master);
  AU.duck=c.createGain();AU.duck.gain.value=1;AU.duck.connect(AU.master);
  AU.musG=c.createGain();AU.musG.gain.value=0;AU.musG.connect(AU.duck);
  AU.nz=auNoise(2,false);AU.br=auNoise(5,true);
  AU.rev=c.createConvolver();AU.rev.buffer=auImpulse(3.2,2.2,.5,.02);AU.revG=c.createGain();AU.revG.gain.value=.45;AU.rev.connect(AU.revG);AU.revG.connect(AU.duck);
  AU.srev=c.createConvolver();AU.srev.buffer=auImpulse(1.4,3.4,.9,.035);AU.srevG=c.createGain();AU.srevG.gain.value=.6;AU.srev.connect(AU.srevG);AU.srevG.connect(AU.sfx);
  AU.sfxRev=c.createGain();AU.sfxRev.gain.value=.55;AU.sfxRev.connect(AU.srev);
  AU.musRev=c.createGain();AU.musRev.gain.value=1;AU.musRev.connect(AU.rev);
  auAmbient();ausLoad();
  document.addEventListener('visibilitychange',function(){if(!AU.ctx)return;if(document.hidden)AU.ctx.suspend();else AU.ctx.resume();});
}
function auSrc(buf,loop){var s=AU.ctx.createBufferSource();s.buffer=buf;s.loop=!!loop;return s;}
function auOut(sp,vol,rev){
  var c=AU.ctx,g=c.createGain();g.gain.value=vol;var node=g;
  if(sp){var lp=c.createBiquadFilter();lp.type='lowpass';lp.Q.value=.5;lp.frequency.value=700+17000*Math.pow(sp.v,1.3);node.connect(lp);node=lp;if(sp.v<.5)rev=Math.max(rev||0,.12+.35*(1-sp.v));}
  if(c.createStereoPanner&&sp){var p=c.createStereoPanner();p.pan.value=sp.p;node.connect(p);node=p;}
  node.connect(AU.sfx);if(rev){var r=c.createGain();r.gain.value=rev;node.connect(r);r.connect(AU.sfxRev);}
  return g;
}
function auEnv(g,t,a,d,peak){g.gain.cancelScheduledValues(t);g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(Math.max(.0002,peak),t+a);g.gain.exponentialRampToValueAtTime(.0001,t+a+d);}
function auBurst(out,t,dur,ftype,f0,f1,q,peak,att,brown){
  var c=AU.ctx,s=auSrc(brown?AU.br:AU.nz,false),f=c.createBiquadFilter(),g=c.createGain();
  f.type=ftype;f.Q.value=q||.7;f.frequency.setValueAtTime(f0,t);if(f1&&f1!==f0)f.frequency.exponentialRampToValueAtTime(f1,t+dur);
  auEnv(g,t,att||.004,dur,peak);s.connect(f);f.connect(g);g.connect(out);s.start(t,Math.random()*1.2);s.stop(t+dur+(att||.004)+.05);
}
function auTone(out,t,f0,f1,dur,peak,type,att){
  var c=AU.ctx,o=c.createOscillator(),g=c.createGain();
  o.type=type||'sine';o.frequency.setValueAtTime(f0,t);if(f1&&f1!==f0)o.frequency.exponentialRampToValueAtTime(f1,t+dur);
  auEnv(g,t,att||.003,dur,peak);o.connect(g);g.connect(out);o.start(t);o.stop(t+dur+(att||.003)+.05);
}
function auSpat(x,z){
  var dx=x-cam.x,dz=z-cam.z,d=Math.hypot(dx,dz),ref=90+cam.dist*.7,v=1/(1+Math.pow(d/ref,1.6));
  if(v<.035)return null;
  return {v:v,p:cl((dx*Math.cos(cam.yaw)-dz*Math.sin(cam.yaw))/(ref*1.5),-1,1)};
}
function rv(a){return 1-a+Math.random()*2*a;}
function auCool(k,ms){var n=performance.now();if(n-(AU.last[k]||0)<ms)return false;AU.last[k]=n;return true;}
function auReady(){return AU.ctx&&AU.on&&AU.ctx.state==='running';}
function auHeat(v){AU.inten=Math.min(1,AU.inten+v);}

// ----- vzorky (assets/sounds, CC0): načtou se asynchronně po auInit; varianty, pitch ±6 %, omezení souběhu -----
// Jen Math.random (zvuk nesmí sahat na SRND). Bez vzorků (chyba sítě/dekódování) ausPlay vrátí false a hraje dnešní syntéza.
var AUS={buf:{},v:{},started:false,cc:{},lastI:{}};
window.__snd={loaded:0,total:0,failed:0,done:false};
function ausLoad(){
  if(AUS.started||!AU.ctx)return;AUS.started=true;
  var base=new URL('assets/sounds/',location.href).href,S=window.__snd;
  function fin(){if(S.loaded+S.failed>=S.total)S.done=true;}
  ppGate().then(function(){return fetch(base+'MANIFEST.json',{cache:'no-cache'});}).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.json();}).then(function(m){
    var fs=(m&&m.files)||[];S.total=fs.length;if(!fs.length)S.done=true;
    fs.forEach(function(f){
      if(!/^[a-z0-9_]+\.ogg$/.test(f.file)){S.failed++;fin();return;}
      fetch(base+f.file,{cache:'no-cache',priority:'low'}).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.arrayBuffer();})
        .then(function(ab){return new Promise(function(ok,ko){var p=AU.ctx.decodeAudioData(ab,ok,ko);if(p&&p.catch)p.catch(ko);});})
        .then(function(buf){var id=f.file.slice(0,-4),k=id.replace(/\d+$/,'');AUS.buf[id]=buf;(AUS.v[k]||(AUS.v[k]=[])).push(buf);S.loaded++;fin();})
        .catch(function(){S.failed++;fin();});
    });
  }).catch(function(){S.failed=-1;S.done=true;});
}
// přehraje náhodnou variantu skupiny k (např. 'rifle' = rifle1..N); sp = výstup auSpat nebo null; vrací true, když zvuk zazněl nebo ho omezil souběh
function ausPlay(k,sp,vol,rev,rate,maxN){
  var L=AUS.v[k];if(!L||!L.length||!AU.ctx)return false;
  var n=performance.now(),q=AUS.cc[k]||(AUS.cc[k]={t:0,n:0});
  if(n-q.t>100){q.t=n;q.n=0;}
  if(q.n>=(maxN||3))return true;q.n++;
  var i=L.length>1?(Math.random()*L.length)|0:0;if(L.length>1&&i===AUS.lastI[k])i=(i+1)%L.length;AUS.lastI[k]=i;
  var o=auOut(sp,vol,rev),s=AU.ctx.createBufferSource();s.buffer=L[i];s.playbackRate.value=(rate||1)*(.94+Math.random()*.12);
  s.connect(o);s.start(AU.ctx.currentTime+.005);return true;
}

// ----- hlas (assets/sounds/voice, Pocket TTS Czech, CC BY 4.0; tools/tts/gen_voice.py) -----
// Předgenerované hlášky: velitelé (klíče pra/poust/syn) a herní hlas (radio: rádio misí + události). MANIFEST.json mapuje text → soubor.
// Jen audio: žádná simulace, jen Math.random. Priorita: 2 rádio misí a konec hry (fronta), 1 velitel, 0 události (zahodí se, když něco hraje).
// Když manifest nebo soubor chybí, volající dostane fb() (dnešní Web Speech); události bez zálohy zůstanou tiché.
var AUV={man:null,st:0,wait:null,base:'',buf:{},order:[],pend:{},cur:null,prio:-1,end:0,q:[],evT:{},n:{played:0,loaded:0,failed:0,fallback:0,events:0}};
window.__voice=AUV;
var AUVCD={built:4000,unit:6000,attack:25000,short_cukru:8000,short_vody:8000,short_paliva:8000,dry_w:20000,dry_f:20000,dry_wf:20000,capture:5000,lost:8000,worm:20000,win_m:0,lose_m:0,win:0,lose:0};
var AUVRE=/^[a-z]{1,8}\/[0-9a-f]{10}\.ogg$/;
function auvManifest(cb){   // cb(manifest | null); stahuje se líně při první hlášce
  if(AUV.st===2){cb(AUV.man);return;}
  (AUV.wait||(AUV.wait=[])).push(cb);
  if(AUV.st===1)return;AUV.st=1;AUV.base=new URL('assets/sounds/voice/',location.href).href;
  fetch(AUV.base+'MANIFEST.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.json();})
    .then(function(m){if(!m||!m.texts||!m.events)throw new Error('manifest');AUV.man=m;}).catch(function(){AUV.man=null;AUV.n.failed++;})
    .then(function(){AUV.st=2;var w=AUV.wait;AUV.wait=null;if(w)w.forEach(function(f){f(AUV.man);});});
}
function auvBuf(rel,cb){   // cb(AudioBuffer | null); dekódované hlášky drží max. 24 (nejstarší se zahodí)
  if(AUV.buf[rel]){cb(AUV.buf[rel]);return;}
  if(AUV.nodec){cb(null);return;}   // prohlížeč Ogg Opus nedekóduje: nestahovat znovu
  if(AUV.pend[rel]){AUV.pend[rel].push(cb);return;}
  AUV.pend[rel]=[cb];
  function done(b){var w=AUV.pend[rel];delete AUV.pend[rel];
    if(b){AUV.buf[rel]=b;AUV.order.push(rel);AUV.n.loaded++;if(AUV.order.length>24)delete AUV.buf[AUV.order.shift()];}else AUV.n.failed++;
    if(w)w.forEach(function(f){f(b);});}
  fetch(AUV.base+rel,{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.arrayBuffer();})
    .then(function(ab){return new Promise(function(ok,ko){var p=AU.ctx.decodeAudioData(ab,ok,ko);if(p&&p.catch)p.catch(ko);}).catch(function(e){AUV.nodec=true;throw e;});})
    .then(done,function(){done(null);});
}
function auvStop(){if(AUV.cur){try{AUV.cur.onended=null;AUV.cur.stop();}catch(_){}AUV.cur=null;}AUV.end=0;AUV.prio=-1;AUV.q.length=0;}
function auvStart(buf,prio){
  var c=AU.ctx,s=c.createBufferSource(),g=c.createGain();
  s.buffer=buf;g.gain.value=AU.vol.v;s.connect(g);g.connect(AU.master);
  AUV.cur=s;AUV.prio=prio;AUV.end=performance.now()+buf.duration*1000;AU.duckT=Math.max(AU.duckT||0,AUV.end+250);
  s.onended=function(){if(AUV.cur===s){AUV.cur=null;AUV.end=0;AUV.prio=-1;if(AUV.q.length)auvStart(AUV.q.shift(),2);}};
  s.start(c.currentTime+.01);AUV.n.played++;
}
function auvGive(buf,prio){   // hrát hned / do fronty / zahodit
  if(!AU.ctx||!AU.on||!voiceOn)return;
  if(AUV.cur&&performance.now()<AUV.end){
    if(prio<AUV.prio||(prio===0&&AUV.prio===0))return;
    if(prio===2&&AUV.prio===2){if(AUV.q.length>=3)AUV.q.shift();AUV.q.push(buf);return;}
    auvStop();
  }
  auvStart(buf,prio);
}
// přehraje hlášku hlasu v (pra/poust/syn/radio) podle textu; false = hlasový systém nejde (volající použije vlastní zálohu hned),
// true = zpracováno (zahrálo se, zahodilo, nebo se po chybě zavolá fb)
function auvSay(v,text,prio,fb){
  if(!AU.ctx||AU.ctx.state!=='running')return false;
  if(!AU.on)return true;
  auvManifest(function(m){var t=m&&m.texts&&m.texts[v],rel=t&&t[text];
    if(!rel||!AUVRE.test(rel)){AUV.n.fallback++;if(fb)fb();return;}
    auvBuf(rel,function(b){if(!b){AUV.n.fallback++;if(fb)fb();return;}auvGive(b,prio);});});
  return true;
}
// událost herním hlasem (jen pro hráče ME, volat jen za ME); odstup podle AUVCD, první sekundy hry ticho (stav z načtení mise)
function voiceEvt(k){
  var cd=AUVCD[k];if(cd===undefined||!voiceOn||!auReady()||state==='menu')return;
  var n=performance.now(),win=k==='win'||k==='lose'||k==='win_m'||k==='lose_m';
  if(!win&&typeof time==='number'&&time<3)return;
  if(n-(AUV.evT[k]||-1e9)<cd)return;AUV.evT[k]=n;AUV.n.events++;
  auvManifest(function(m){var rel=m&&m.events&&m.events[k];if(!rel||!AUVRE.test(rel))return;auvBuf(rel,function(b){if(b)auvGive(b,win?2:0);});});
}

function auShot(u,w){
  if(w==='hero'||w==='hero2'||w==='hero3')w=w==='hero3'?'rocket':'rifle';
  if(w==='snipe'||w==='pistol')w='rifle';
  if(!auReady()||(u.team!==ME&&!visNow(u.x,u.z)))return;
  var s=auSpat(u.x,u.z);if(!s)return;auHeat(w==='arty'||w==='cannon'?.03:.008);
  var c=AU.ctx,t=c.currentTime+.005,o,v=s.v,p=rv(.08),q=rv(.15);
  var sk=w==='rifle'?['rifle',.5*v*q,.18,1]:w==='mg'?['mg',.45*v*q,.15,1]:w==='cannon'?['cannon',.85*v,.35,.85]:w==='arty'?['cannon',v,.55,.55]:w==='aa'?null:['rocket',.55*v,.25,1];
  if(sk&&AUS.v[sk[0]]){if(!auCool('s_'+w,w==='mg'||w==='rifle'?30:60))return;if(ausPlay(sk[0],s,sk[1],sk[2],sk[3],2))return;}
  if(w==='rifle'){if(!auCool('rf',38))return;o=auOut(s,1,.18);
    auBurst(o,t,.018,'highpass',4200*p,4200*p,.7,.22*v*q,.0008);          // prásknutí
    auBurst(o,t+.002,.09,'bandpass',1900*p,900*p,1.1,.24*v*q,.002);       // tělo výstřelu
    auTone(o,t,170*p,70,.07,.13*v*q,'triangle');}                          // úder
  else if(w==='mg'){if(!auCool('mg',30))return;o=auOut(s,1,.15);
    auBurst(o,t,.014,'highpass',3200*p,3200*p,.7,.18*v*q,.0008);
    auBurst(o,t+.002,.07,'bandpass',1300*p,750*p,1,.25*v*q,.002);auTone(o,t,120*p,55,.06,.16*v*q,'square');}
  else if(w==='cannon'){if(!auCool('cn',60))return;o=auOut(s,1,.35);
    auBurst(o,t,.03,'highpass',2600,2600,.7,.3*v,.0008);
    auTone(o,t,110*p,32,.4,.7*v,'sine');auBurst(o,t,.45,'lowpass',2000*p,180,.7,.45*v,.002);
    auTone(o,t+.01,640*p,600*p,.25,.025*v,'triangle',.002);}               // kovový dozvuk hlavně
  else if(w==='arty'){if(!auCool('ar',90))return;o=auOut(s,1,.55);
    auTone(o,t,72*p,22,.7,.85*v,'sine');auBurst(o,t,.8,'lowpass',1000*p,110,.6,.55*v,.003,true);auBurst(o,t,.04,'highpass',2000,2000,.7,.25*v,.001);}
  else if(w==='aa'){if(!auCool('aa',70))return;o=auOut(s,1,.2);
    auBurst(o,t,.02,'highpass',3500,3500,.7,.18*v,.001);auBurst(o,t,.4,'bandpass',800*p,3400*p,1.3,.22*v,.012);auTone(o,t,300*p,110,.22,.07*v,'sawtooth');}
  else{if(!auCool('rk',80))return;o=auOut(s,1,.25);                        // raketa: odpal + syčení motoru
    auBurst(o,t,.05,'lowpass',900,300,.7,.3*v,.002);auBurst(o,t+.02,.6,'bandpass',600*p,3000*p,.9,.28*v,.03);auTone(o,t,140*p,60,.35,.18*v,'sawtooth');}
}
function auBoom(x,z,size,sand){
  if(!auReady())return;
  if(sand){auWorm(true);return;}
  var s=auSpat(x,z);if(!s)return;
  var f=cl(size/12,.12,1.6);if(!auCool('bm'+(f>.5?1:0),f>.5?50:55))return;
  auHeat(.02+f*.05);
  if(ausPlay(f>.45?'boom_l':'boom_s',s,(.4+.35*f)*s.v,f>.4?.5:.15,f>.45?1:1.1,2))return;
  var c=AU.ctx,t=c.currentTime+.005,v=s.v,dur=.45+f*1.3,o=auOut(s,1,f>.4?.5:.15);
  var p=rv(.1);
  auBurst(o,t,.03,'highpass',2800*p,2800*p,.7,.34*v,.0008);
  auBurst(o,t,dur,'lowpass',(700+f*1900)*p,80,.8,(.3+f*.5)*v,.003);
  auTone(o,t,90*p,24,dur*.9,(.28+f*.65)*v,'sine');
  if(f>.45){auBurst(o,t+.12,dur*1.3,'lowpass',380,60,.6,.42*v,.1,true);
    for(var k=0;k<5+f*6;k++)auBurst(o,t+.15+Math.random()*dur*.9,.05,'bandpass',900+Math.random()*2200,700,1.4,.07*v*Math.random(),.002);} // padající trosky
}
function auCollapse(x,z,r){
  if(!auReady())return;var s=auSpat(x,z);if(!s)return;
  var f=cl(r/14,.4,1.4);if(ausPlay('collapse',s,.9*s.v*f,.45,1,2)){auHeat(.12);return;}
  var c=AU.ctx,t=c.currentTime+.02,o=auOut(s,1,.45);
  auBurst(o,t,1.9,'lowpass',320,90,.7,.8*s.v*f,.12,true);
  for(var i=0;i<9;i++)auBurst(o,t+.1+Math.random()*1.6,.09,'bandpass',500+Math.random()*1400,500,1.2,.14*s.v,.002);
  auHeat(.12);
}
function auWorm(erupt){
  if(!auReady())return;var c=AU.ctx,t=c.currentTime+.02,o=auOut(null,1,.6);
  auBurst(o,t,erupt?2.6:1.6,'lowpass',240,50,.7,erupt?.95:.55,.15,true);auTone(o,t,erupt?48:36,erupt?22:26,erupt?2.4:1.4,erupt?.7:.4,'sine',.1);
  if(erupt)auBurst(o,t+.05,1.2,'bandpass',900,200,.8,.35,.02);
}
function auClick(){if(!auReady()||!auCool('ck',25))return;if(ausPlay('ui_click',null,.45,0,1,1))return;var o=auOut(null,1);auTone(o,AU.ctx.currentTime,1250,900,.035,.035,'sine',.002);auBurst(o,AU.ctx.currentTime,.012,'highpass',5000,5000,.7,.02,.001);}
function auSel(kind){if(!auReady()||!auCool('sl',60))return;if(ausPlay('ui_sel',null,.5,0,kind==='b'?.75:(kind==='v'?.9:1.1),1))return;var c=AU.ctx,t=c.currentTime,o=auOut(null,1);
  if(kind==='b'){auTone(o,t,180,120,.12,.12,'sine',.003);auBurst(o,t,.05,'lowpass',900,300,.7,.06,.002);}
  else if(kind==='v'){auTone(o,t,62,90,.18,.13,'sawtooth',.01);auBurst(o,t,.16,'lowpass',400,180,.7,.07,.01);auRadio(.06);}
  else{auRadio(.05);auTone(o,t+.02,820,980,.03,.03,'triangle');}}
function auRadio(len,chat){ // vysílačka: šum otevření, případně „hovor“, cvaknutí
  if(!auReady())return 0;var c=AU.ctx,t=c.currentTime+.005,o=auOut(null,1);
  auBurst(o,t,.05,'bandpass',2400,1800,2.5,.05,.002);
  var end=t+(len||.05);
  if(chat){var n=Math.max(3,Math.round(chat*7)),tt=t+.06;
    for(var i=0;i<n;i++){var d=.07+Math.random()*.16,f=520+Math.random()*700;
      auBurst(o,tt,d,'bandpass',f,f*rv(.25),5,.09+Math.random()*.05,.015);auTone(o,tt,f*.24,f*.2*rv(.1),d,.03,'sawtooth',.015);tt+=d+(Math.random()<.25?.12:.02);}
    end=tt;}
  auBurst(o,end,.04,'highpass',3000,3000,.7,.035,.001);auTone(o,end,1900,1900,.02,.02,'square',.001);
  return end-t;}
function auCmd(){if(!auReady()||!auCool('cm',90))return;if(ausPlay('ui_cmd',null,.5,0,1,1))return;var c=AU.ctx,t=c.currentTime,o=auOut(null,1);auBurst(o,t,.06,'bandpass',2200,1500,2.5,.06,.002);auTone(o,t+.04,1000,1250,.05,.03,'square',.002);auTone(o,t+.1,1250,1250,.04,.02,'square',.002);}
function auChime(k,mute){   // mute = bez hlášky (např. zničený most kohokoli)
  if(!auReady())return;
  if(!mute&&(k==='built'||k==='capture'||k==='lost'))voiceEvt(k);else if(k==='win'||k==='lose')voiceEvt(typeof MSTATE!=='undefined'&&MSTATE?k+'_m':k);   // herní hlas (jen audio)
  if(k==='built'&&ausPlay('ui_ok',null,.55,.3,1,1))return;
  if(k==='ready'&&ausPlay('ui_ready',null,.55,.3,1,1))return;
  if(k==='deny'&&ausPlay('ui_err',null,.5,0,1,1))return;
  var c=AU.ctx,t=c.currentTime+.01,o=auOut(null,1,.4);
  function n(f,dt,d,p,ty){auTone(o,t+dt,f,f,d,p,ty||'triangle',.008);}
  if(k==='built'){n(523,0,.18,.12);n(784,.1,.3,.12);}
  else if(k==='ready'){n(660,0,.14,.09);n(990,.07,.22,.08);}
  else if(k==='place'){auTone(o,t,150,60,.18,.35,'sine');auBurst(o,t,.12,'lowpass',900,200,.8,.25,.002);}
  else if(k==='capture'){n(392,0,.35,.13);n(494,.1,.35,.13);n(587,.2,.5,.14);n(784,.32,.7,.12);}
  else if(k==='lost'){n(392,0,.35,.12,'sawtooth');n(311,.2,.6,.12,'sawtooth');}
  else if(k==='win'){[392,494,587,784,988,784,988,1175].forEach(function(f,i){n(f,i*.14,.5,.14);});}
  else if(k==='lose'){[294,277,262,220].forEach(function(f,i){n(f,i*.35,1.1,.14,'sawtooth');});auTone(o,t,55,40,3,.3,'sine',.3);}
  else if(k==='deny'){n(180,0,.12,.12,'square');n(150,.1,.18,.12,'square');}
}
function auAlert(e){
  if(!auReady())return;var n=performance.now();if(n-AU.alertT<9000)return;AU.alertT=n;
  voiceEvt('attack');auHeat(.1);if(ausPlay('alarm',null,.6,.3,1,1))return;
  var c=AU.ctx,t=c.currentTime+.01,o=auOut(null,1,.3);
  for(var i=0;i<4;i++){auTone(o,t+i*.24,i%2?587:784,i%2?587:784,.2,.07,'triangle',.01);auTone(o,t+i*.24,i%2?1174:1568,i%2?1174:1568,.15,.02,'square',.01);}
}

// kroky, stavba, zásah budovy (zatím bez volajícího; vzorky jsou připravené, bez nich nic nehraje)
function auStep(x,z){if(!auReady())return;var s=auSpat(x,z);if(!s||!auCool('st',70))return;ausPlay('step',s,.5*s.v,.1,1,2);}
function auBuild(x,z){if(!auReady())return;var s=auSpat(x,z);if(!s||!auCool('bd',120))return;ausPlay('build',s,.7*s.v,.2,1,2);}
function auHitB(x,z){if(!auReady())return;var s=auSpat(x,z);if(!s||!auCool('hb',80))return;ausPlay('hit_b',s,.7*s.v,.3,1,2);}

// ----- ambient a motory -----
function auAmbient(){
  var c=AU.ctx,w=auSrc(AU.br,true),wf=c.createBiquadFilter(),wg=c.createGain(),lf=c.createOscillator(),lg=c.createGain();
  wf.type='lowpass';wf.frequency.value=480;wg.gain.value=.045;AU.wndG=wg;AU.wndF=wf;lf.frequency.value=.07;lg.gain.value=.035;lf.connect(lg);lg.connect(wg.gain);
  w.connect(wf);wf.connect(wg);wg.connect(AU.sfx);w.start();lf.start();
  // motory vozidel
  AU.engG=c.createGain();AU.engG.gain.value=0;var ef=c.createBiquadFilter();ef.type='lowpass';ef.frequency.value=190;
  AU.engO=[];[46,47.6,92.5].forEach(function(f,i){var o=c.createOscillator();o.type=i<2?'sawtooth':'square';o.frequency.value=f;var g=c.createGain();g.gain.value=i<2?.5:.12;o.connect(g);g.connect(ef);o.start();AU.engO.push([o,f]);});AU.engF=ef;
  // pásy tanků – kovové chrastění
  AU.trkG=c.createGain();AU.trkG.gain.value=0;var ts=auSrc(AU.nz,true),tf=c.createBiquadFilter();tf.type='bandpass';tf.frequency.value=1400;tf.Q.value=3;var tam=c.createGain();tam.gain.value=.4;var tlo=c.createOscillator(),tlg=c.createGain();tlo.type='square';tlo.frequency.value=11;tlg.gain.value=.4;tlo.connect(tlg);tlg.connect(tam.gain);ts.connect(tf);tf.connect(tam);tam.connect(AU.trkG);AU.trkG.connect(AU.sfx);ts.start();tlo.start();
  var tl=c.createOscillator(),tg=c.createGain();tl.frequency.value=8.5;tg.gain.value=.25;tl.connect(tg);tg.connect(AU.engG.gain);tl.start();
  ef.connect(AU.engG);AU.engG.connect(AU.sfx);
  // rotory vrtulníků
  AU.rotG=c.createGain();AU.rotG.gain.value=0;var rs=auSrc(AU.br,true),rf=c.createBiquadFilter();rf.type='bandpass';rf.frequency.value=210;rf.Q.value=.9;
  var am=c.createGain();am.gain.value=.5;var rl=c.createOscillator(),rlg=c.createGain();rl.frequency.value=13;rlg.gain.value=.5;rl.connect(rlg);rlg.connect(am.gain);
  rs.connect(rf);rf.connect(am);am.connect(AU.rotG);AU.rotG.connect(AU.sfx);rs.start();rl.start();
  // červ
  AU.wormG=c.createGain();AU.wormG.gain.value=0;var ws=auSrc(AU.br,true),wlf=c.createBiquadFilter();wlf.type='lowpass';wlf.frequency.value=140;ws.connect(wlf);wlf.connect(AU.wormG);AU.wormG.connect(AU.sfx);ws.start();
}

// ----- hudba: generativní ambient v D frygické + bicí v boji -----
var MSC=[293.66,311.13,349.23,392,440,466.16,523.25,587.33],MROOT=[73.42,58.27,65.41,55];
function musStart(){
  if(AU.musOn||!AU.ctx)return;AU.musOn=true;var c=AU.ctx;
  AU.padF=c.createBiquadFilter();AU.padF.type='lowpass';AU.padF.frequency.value=380;AU.padF.Q.value=.4;
  var pg=c.createGain();pg.gain.value=.16;AU.padF.connect(pg);pg.connect(AU.musG);pg.connect(AU.musRev);
  AU.pads=[];[1,1.5,2,3.01].forEach(function(m,i){[-6,6].forEach(function(dt){var o=c.createOscillator();o.type=i<3?'sawtooth':'sine';o.detune.value=dt;o.frequency.value=MROOT[0]*m;var g=c.createGain();g.gain.value=i===3?.15:.5;o.connect(g);g.connect(AU.padF);o.start();AU.pads.push([o,m]);});});
  var lf=c.createOscillator(),lg=c.createGain();lf.frequency.value=.05;lg.gain.value=170;lf.connect(lg);lg.connect(AU.padF.frequency);lf.start();
  AU.nextBeat=c.currentTime+.6;AU.melT=c.currentTime+3;AU.chordT=c.currentTime+18;
  AU.tick=setInterval(musTick,150);
}
function musNote(t,f,d,p){
  var c=AU.ctx,o=c.createOscillator(),o2=c.createOscillator(),g=c.createGain();
  o.type='triangle';o2.type='sine';o.frequency.value=f;o2.frequency.value=f*2.005;
  g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(p,t+.7);g.gain.exponentialRampToValueAtTime(.0001,t+d);
  o.connect(g);o2.connect(g);g.connect(AU.musG);g.connect(AU.musRev);o.start(t);o2.start(t);o.stop(t+d+.1);o2.stop(t+d+.1);
}
function musTick(){
  var c=AU.ctx;if(!c||c.state!=='running')return;var now=c.currentTime;
  if(now>AU.chordT){AU.chord=(AU.chord+1)%MROOT.length;AU.chordT=now+16+Math.random()*6;AU.pads.forEach(function(p){p[0].frequency.setTargetAtTime(MROOT[AU.chord]*p[1],now,2.5);});}
  if(now>AU.melT){var n=2+(Math.random()*3|0),i=3+(Math.random()*3|0),tt=now+.1;for(var k=0;k<n;k++){i=cl(i+(Math.random()*5|0)-2,0,7);musNote(tt,MSC[i]*(Math.random()<.2?.5:1),3.5,.05);tt+=1.1+Math.random()*1.3;}AU.melT=tt+4+Math.random()*7;}
  if(!AU.drums&&AU.inten>.35)AU.drums=true;else if(AU.drums&&AU.inten<.12)AU.drums=false;
  while(AU.nextBeat<now+.5){
    var b=AU.beat++,t=AU.nextBeat;AU.nextBeat+=.3;
    if(AU.drums&&AU.mus){
      var step=b%16,o=c.createGain();o.gain.value=1;o.connect(AU.musG);o.connect(AU.musRev);
      if(step%8===0||step===10||step===14){auTone(o,t,95,38,.42,.55,'sine',.004);auBurst(o,t,.12,'lowpass',500,200,.8,.2,.002);}
      else if(step%4===2){auTone(o,t,150,70,.3,.28,'sine',.004);}
      if(step%2===1)auBurst(o,t,.05,'highpass',6000,6000,.7,.05,.002);
    }
  }
}

// ----- frame: hlasitost motorů podle blízkých jednotek -----
function auFrame(dt){
  if(!AU.ctx||AU.ctx.state!=='running')return;
  AU.inten=Math.max(0,AU.inten-dt*.06);
  if(AUV.cur&&!voiceOn)auvStop();   // tlačítko hlasu vypnuto za běhu hlášky
  if(AU.mus)musStart();
  if(AU.musG){var tg=AU.mus?AU.vol.mu*(state==='play'?.55:.5):0;AU.musG.gain.setTargetAtTime(tg,AU.ctx.currentTime,.4);}
  if(AU.duck){var dk=performance.now()<(AU.duckT||0)?.45:1;AU.duck.gain.setTargetAtTime(dk,AU.ctx.currentTime,dk<1?.08:.6);}
  var ev=0,hv=0,i,e;
  if(state==='play'&&!paused&&dt>0){
    for(i=0;i<ents.length;i++){
      e=ents[i];if(e.dead||e.b||!e.def.veh)continue;
      var px=AU.prev[e.id];AU.prev[e.id]=e.x*1e5+e.z;
      var d=Math.hypot(e.x-cam.x,e.z-cam.z);if(d>700||(e.team!==ME&&!visNow(e.x,e.z)))continue;
      if(e.def.air){hv+=1/(1+d/160);continue;}
      if(px!==undefined&&px!==e.x*1e5+e.z)ev+=1/(1+d/160);
    }
  }
  var t=AU.ctx.currentTime;
  AU.engG.gain.setTargetAtTime(AU.on?Math.min(.3,ev*.045):0,t,.3);AU.trkG.gain.setTargetAtTime(AU.on?Math.min(.05,ev*.008):0,t,.3);
  var ek=1+.12*Math.min(4,ev);AU.engO.forEach(function(q){q[0].frequency.setTargetAtTime(q[1]*ek,t,.6);});AU.engF.frequency.setTargetAtTime(170+60*Math.min(4,ev),t,.6);
  AU.rotG.gain.setTargetAtTime(AU.on?Math.min(.5,hv*.14):0,t,.3);
  AU.wormG.gain.setTargetAtTime(AU.on&&(worm.on||worm.warn>0)?(worm.on?.55:.25):0,t,.4);
  if(AU.wndG){AU.wndG.gain.setTargetAtTime(.045+.2*WX.k,t,.8);AU.wndF.frequency.setTargetAtTime(520+700*WX.k,t,.8);}
}
function auToggle(which){
  auInit();if(!AU.ctx)return;
  if(which==='snd'){AU.on=!AU.on;auApplyVol();try{localStorage.setItem('pp_snd',AU.on?'1':'0');}catch(_){}}
  else{AU.mus=!AU.mus;try{localStorage.setItem('pp_mus',AU.mus?'1':'0');}catch(_){}}
  auButtons();
}
function auButtons(){$('sndbtn').className='tb'+(AU.on?' on':'');$('musbtn').className='tb'+(AU.mus?' on':'');}
['pointerdown','keydown','touchstart'].forEach(function(ev){window.addEventListener(ev,function(){auInit();},{capture:true});});
document.addEventListener('click',function(ev){var t=ev.target;if(t&&t.closest&&t.closest('button')&&!(t.closest('#sndbtn')||t.closest('#musbtn')))auClick();},true);
window.__au=AU;
window.__ppLoaded.push('20-zvuk');
