'use strict';
// Pražská poušť (beta2) – jádro hry, část 43-povoden: povodeň podle skutečných záplavových území IPR Praha (krok 7a, docs/beta2/PLAN-KROK7.md).
// Klasický skript ve sdíleném globálním rozsahu (window.PPJS), viz CLAUDE.md „Orientace v betě“. Data: beta2/data/flood (PVT1, dlaždice L1; data base © IPR Praha, CC BY 4.0).
//
// DATA: při startu (99-start: fldLoad po mapStart) worker js/workers/flood-worker.js stáhne dlaždice výseku a rasterizuje vrstvy q5, q20, q100, rozliv2013 na mřížku NAV
//   (stejné rozlišení CS, stejný počátek): FLD.lv[buňka] = stupeň, od kterého buňka zaplavuje (1 Q5, 2 Q20, 3 Q100, 4 rozliv 2013; 0 nikdy). Bez dat nebo mimo Prahu je FLD.lv null a vše nic nedělá.
// STAV (jen herní čas, žádná náhoda): FLD.on (povodeň je v téhle hře připravená), tgt (cílový stupeň), cur (plynulá hladina 0–4, roste 1 stupeň za FLD_RAMP s), app (stupeň, který už přepsal NAV;
//   zaplavuje se od cur ≥ app + 0,5), plan (časový plán: [{t,l}]), weir (hráč smí otevřít jezy), cool (zbývá do dalšího otevření jezů), walls (protipovodňové stěny).
// ÚČINEK (fldApply): buňky stupně ≤ app mají NAV 0 (už zablokované zůstávají, mosty z 39-mosty ne: BRG.D), FLD.fl[buňka] = 1, ASTAR_NEG pryč, cesty přes vodu se přepočítají (brgRepath).
//   Jednotky v právě zaplavené buňce (fldWash) dostanou hned poškození (pěchota 15 %, vozidla 8 % maxHP), ztuhnou FLD_WASH s (u.fldW, speedAt0) a unstick je vyplaví na nejbližší suché místo; ve vodě jsou pomalé (u.fldS)
//   a jednou za FLD_DT s dostanou slabé poškození (damage). Kolem mostů (BRG.D) zůstává suchý pás 2 buněk (FLD.bm), aby byl most dosažitelný; budovy hráčů a RÚIAN budovy (osmDamage) v zóně se poškozují po FLD_BT s. Zničená budova v zóně (destroyOSM) se znovu zaplaví (fldFix). Povodeň neopadá.
// SPOUŠTĚNÍ: příznak mise flood:{lvl 1–4, at (s, výchozí 1), step (s mezi stupni; bez něj hned lvl), weir:true (hráč smí otevřít jezy), walls:[[x,z,r?],…]},
//   z tažení STGB.flood (stupeň 2–3, 6 s po startu, pak po 25 s), pro testy #boot {flood:{…}} (každá nová hra stránky; walls tam mohou mít 4. prvek 1 = místní souřadnice).
//   Povel 'fw' (issueCmd, platí i v MP a determinismu) „Otevřít jezy“: cílový stupeň +1, cooldown FLD_CD s. Spouští fldReset z misApply (80-mise) při každém newGame.
// STĚNY: [x,z,r] = protipovodňová stěna je nejbližší RÚIAN budova do 60 m od bodu, dokud stojí, zůstává kruh r m (výchozí 140) suchý; po zničení budovy se kruh zaplaví a zobrazí se voda.
//   (Zjednodušeno: stěna nemá vlastní model ani hp, je to existující budova mapy.)
// VIZUÁL: jedna průsvitná plocha (1 draw call) těsně nad terénem přes ohraničení zaplavitelných buněk, rastrová textura RGBA (kanál s = pokrytí kumulativně do stupně s, lineární filtr = měkký okraj),
//   shader míchá pokrytí podle plynulého cur; vzniká líně při prvním zaplavení. Panel #fldp (stupeň, tlačítko Otevřít jezy). Math.random se nepoužívá.
var FLD={ok:false,err:null,lv:null,nc:0,cx:0,cz:0,bb:null,cells:0,on:false,tgt:0,cur:0,app:0,t:0,plan:null,pi:0,weir:false,cool:0,ut:0,bt:0,wt:0,spec:null,fl:null,hd:null,bm:null,walls:[],
  mesh:null,tex:null,mat:null,uL:{value:0},uT:{value:0},uik:'',n:0,nd:0};
var FLD_WASH=3,FLD_RAMP=20,FLD_DT=1,FLD_BT=3,FLD_CD=75,FLD_MAX=4,FLD_WR=140;
var FLDN=['bez povodně','Q5 (pětiletá voda)','Q20 (dvacetiletá voda)','Q100 (stoletá voda)','rozliv 2013'];
var FLD_ATTR='Záplavová území: data base © IPR Praha, CC BY 4.0 (zjednodušeno)';
// ---------- načtení ----------
function fldLoad(d){   // 99-start po mapStart: maska stupňů na mřížce NAV (4 m); chyba = povodeň se vypne, hra běží dál
  FLD.ok=false;FLD.lv=null;FLD.err=null;FLD.cells=0;
  if(!MAP2.on||!MAP2.ok||!d||!(d.half>0))return Promise.resolve();
  var hw=d.half,nc=Math.round(2*hw/CS),cx=WOX,cz=WOZ;
  return m2Json('data/flood/manifest.json').then(function(a){
    var M=a.j;if(M.format!=='PVT1'||M.dataset!=='flood'||!Array.isArray(M.tiles))throw new Error('nepodporovaný formát');
    var X0=cx-hw,X1=cx+hw,Z0=cz-hw,Z1=cz+hw,urls=[];
    M.tiles.forEach(function(t){var x0=t[0]*1280,z0=t[1]*1280;if(x0<X1&&x0+1280>X0&&z0<Z1&&z0+1280>Z0)urls.push(m2Url('flood/L1/'+t[0]+'_'+t[1]+'.pvt',t[3]));});
    if(!urls.length)return null;
    return new Promise(function(ok,no){
      var wk=new Worker('js/workers/flood-worker.js',{type:'module'});
      wk.onmessage=function(e){wk.terminate();if(e.data&&e.data.ok)ok(e.data.lv);else no(new Error('worker: '+(e.data&&e.data.why)));};
      wk.onerror=function(e){wk.terminate();no(new Error('worker: '+(e.message||'chyba')));};
      wk.postMessage({urls:urls,cx:cx,cz:cz,half:hw,nc:nc,cs:CS});
    });
  }).then(function(lv){
    FLD.ok=true;if(!lv)return;
    var n=0,i0=1e9,j0=1e9,i1=-1,j1=-1;
    for(var k=0;k<lv.length;k++)if(lv[k]){n++;var i=k%nc,j=(k/nc)|0;if(i<i0)i0=i;if(i>i1)i1=i;if(j<j0)j0=j;if(j>j1)j1=j;}
    if(!n)return;
    FLD.lv=lv;FLD.nc=nc;FLD.cx=cx;FLD.cz=cz;FLD.cells=n;FLD.bb=[Math.max(0,i0-2),Math.max(0,j0-2),Math.min(nc-1,i1+2),Math.min(nc-1,j1+2)];
  }).catch(function(e){FLD.err=String(e&&e.message||e);FLD.lv=null;console.warn('Povodeň: data se nenačetla, bitva bez povodně:',FLD.err);});
}
function fldInit(){   // init po buildNav: maska musí sedět na mřížku NAV a výřez
  fldDispose();FLD.fl=null;FLD.hd=null;FLD.bm=null;FLD.on=false;
  if(FLD.lv&&(FLD.nc!==NC||FLD.cx!==WOX||FLD.cz!==WOZ)){console.warn('Povodeň: maska nesedí na výřez, vypnuto.');FLD.lv=null;}
  if(!FLD.lv)return;
  FLD.fl=new Uint8Array(NC*NC);FLD.hd=new Uint8Array(NC*NC);FLD.bm=new Uint8Array(NC*NC);
}
function fldDispose(){
  if(FLD.mesh){scene.remove(FLD.mesh);FLD.mesh.geometry.dispose();FLD.mesh=null;}
  if(FLD.mat){FLD.mat.dispose();FLD.mat=null;}
  if(FLD.tex){FLD.tex.dispose();FLD.tex=null;}
}
function fldMisOk(d){   // mise s příznakem flood: bez dat záplav ve výseku se nespustí
  if(FLD.lv)return true;
  msg('Mise potřebuje data záplavových území ve výseku'+(FLD.err?' ('+FLD.err+')':'')+'.',6000);return false;
}
// ---------- nová hra, spuštění ----------
function fldSpec(s){   // zkontroluje popis povodně (mise, tažení, test); vrací čistou kopii nebo null
  if(!s||typeof s!=='object'||Array.isArray(s))return null;
  var l=s.lvl;if(!(isNum(l)&&Math.floor(l)===l&&l>=1&&l<=FLD_MAX))return null;
  var o={lvl:l,at:isNum(s.at)&&s.at>=0&&s.at<=3600?s.at:1,step:isNum(s.step)&&s.step>=0&&s.step<=600?s.step:0,weir:s.weir===true,walls:[]};
  if(Array.isArray(s.walls))s.walls.slice(0,6).forEach(function(w){if(Array.isArray(w)&&isNum(w[0])&&isNum(w[1]))o.walls.push([w[0],w[1],isNum(w[2])&&w[2]>=20&&w[2]<=400?w[2]:FLD_WR,w[3]===1?1:0]);});
  return o;
}
function fldReset(){   // z misApply při každém newGame (NAV už obnovil resetWorld)
  FLD.on=false;FLD.tgt=0;FLD.cur=0;FLD.app=0;FLD.t=0;FLD.plan=null;FLD.pi=0;FLD.weir=false;FLD.cool=0;FLD.ut=0;FLD.bt=0;FLD.wt=0;FLD.spec=null;FLD.walls=[];FLD.uik='';FLD.uL.value=0;
  if(FLD.fl)FLD.fl.fill(0);if(FLD.hd)FLD.hd.fill(0);if(FLD.bm)FLD.bm.fill(0);
  if(FLD.mesh)FLD.mesh.visible=false;
  if(!FLD.lv)return;
  var s=null;
  if(MISSEL&&MISSEL.flood)s=MISSEL.flood;
  else if(typeof STGB!=='undefined'&&STGB&&STGB.flood>0)s={lvl:STGB.flood,at:6,step:25};
  else if(!MP.on&&BOOT&&BOOT.flood)s=BOOT.flood;   // jen testy: #boot {flood:{…}} platí pro každou novou hru stránky
  s=fldSpec(s);if(s)fldArm(s);
}
function fldArm(s){
  FLD.spec=s;FLD.on=true;FLD.weir=s.weir;FLD.plan=[];FLD.pi=0;FLD.n++;
  if(s.step>0)for(var q=1;q<=s.lvl;q++)FLD.plan.push({t:s.at+(q-1)*s.step,l:q});else FLD.plan.push({t:s.at,l:s.lvl});
  FLD.walls=[];FLD.hd.fill(0);FLD.bm.fill(0);
  if(BRG.on&&BRG.D){var bb=FLD.bb,bi,bj,di,dj,ii,jj;   // suché buňky do 2 buněk kolem mostů: most v zaplavené nivě zůstane dosažitelný
    for(bj=bb[1];bj<=bb[3];bj++)for(bi=bb[0];bi<=bb[2];bi++)if(BRG.D[bj*NC+bi]>0)for(dj=-2;dj<=2;dj++)for(di=-2;di<=2;di++){ii=bi+di;jj=bj+dj;if(ii>=0&&jj>=0&&ii<NC&&jj<NC)FLD.bm[jj*NC+ii]=1;}}
  s.walls.forEach(function(w,wi){
    var x=w[3]===1?w[0]:misLX(w[0],w[1]),z=w[3]===1?w[1]:misLZ(w[0],w[1]),b=null,bd=60;
    bldNear(x,z,60,function(q){var d=Math.hypot(q.x-x,q.z-z)-q.r;if(d<bd){bd=d;b=q;}});
    var W={x:x,z:z,r:w[2],b:b,fell:!b};FLD.walls.push(W);if(!b)return;
    var i0=Math.max(0,Math.floor((x-w[2]+HALF)/CS)),i1=Math.min(NC-1,Math.floor((x+w[2]+HALF)/CS)),j0=Math.max(0,Math.floor((z-w[2]+HALF)/CS)),j1=Math.min(NC-1,Math.floor((z+w[2]+HALF)/CS));
    for(var j=j0;j<=j1;j++)for(var i=i0;i<=i1;i++){var k=j*NC+i;if(FLD.lv[k]&&!FLD.hd[k]&&Math.hypot(i*CS-HALF+CS/2-x,j*CS-HALF+CS/2-z)<=w[2])FLD.hd[k]=wi+1;}
  });
  fldTex();
}
function fldRaise(l){   // nový cílový stupeň (plán, jezy)
  l=Math.min(FLD_MAX,l);if(l<=FLD.tgt)return false;
  FLD.tgt=l;if(!LOADING)msg('🌊 Hladina Vltavy stoupá: '+FLDN[l]+'.',5000);return true;
}
function fldCmdWeir(team,c){   // 'fw': otevřít jezy (jen když to mise povolí, cooldown)
  if(!FLD.on||!FLD.weir||FLD.cool>0||FLD.tgt>=FLD_MAX||FLD.cur<FLD.tgt-.001)return false;
  FLD.cool=FLD_CD;fldRaise(FLD.tgt+1);return true;
}
// ---------- simulace ----------
function fldApply(ap,quiet){   // zaplavit buňky stupně app+1 … ap
  var lv=FLD.lv,fl=FLD.fl,hd=FLD.hd,b=FLD.bb,i,j,k,v,x0=1e9,z0=1e9,x1=-1,z1=-1,ch=false;
  for(j=b[1];j<=b[3];j++)for(i=b[0];i<=b[2];i++){
    k=j*NC+i;v=lv[k];if(v<=FLD.app||v>ap)continue;
    if(hd[k]&&!FLD.walls[hd[k]-1].fell)continue;
    if(FLD.bm[k])continue;
    fl[k]=1;
    if(NAV[k]>0){NAV[k]=0;ch=true;if(i<x0)x0=i;if(i>x1)x1=i;if(j<z0)z0=j;if(j>z1)z1=j;}
  }
  var lo=FLD.app;FLD.app=ap;
  if(ch){calcNAVV(x0-2,z0-2,x1+2,z1+2);ASTAR_NEG.clear();brgRepath();}
  if(!quiet)fldWash(lo,ap,0);
}
function fldWash(lo,hi,wi){   // jednotky v právě zaplavené buňce: okamžité poškození (pěchota 15 %, vozidla 8 %), zastavení asi 3 s a voda je vyplaví na nejbližší suché místo (deterministicky)
  var i,e,k,fl=FLD.fl,lv=FLD.lv;
  for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||e.b||e.gm||(e.def&&e.def.air))continue;
    k=navCell(e.x,e.z);if(k<0||fl[k]!==1)continue;
    if(wi?FLD.hd[k]!==wi:!(lv[k]>lo&&lv[k]<=hi))continue;
    damage(e,e.maxhp*(e.def.veh?.08:.15),null);
    if(e.dead)continue;
    unstick(e,true);e.path=null;e.fldW=FLD_WASH;
  }
}
function fldFix(i0,j0,i1,j1){   // destroyOSM: zbořeniště v zóně je zaplavené
  if(FLD.app<=0||!FLD.fl)return;
  for(var j=Math.max(0,j0);j<=Math.min(NC-1,j1);j++)for(var i=Math.max(0,i0);i<=Math.min(NC-1,i1);i++){var k=j*NC+i;if(FLD.fl[k]&&NAV[k]>0)NAV[k]=0;}
}
function fldWall(wi){   // stěna padla: kruh se zaplaví, kam voda už dosáhla
  var W=FLD.walls[wi];W.fell=true;
  var lv=FLD.lv,fl=FLD.fl,hd=FLD.hd,b=FLD.bb,i,j,k,x0=1e9,z0=1e9,x1=-1,z1=-1,ch=false;
  for(j=b[1];j<=b[3];j++)for(i=b[0];i<=b[2];i++){k=j*NC+i;if(hd[k]!==wi+1||lv[k]>FLD.app||FLD.bm[k])continue;
    fl[k]=1;if(NAV[k]>0){NAV[k]=0;ch=true;if(i<x0)x0=i;if(i>x1)x1=i;if(j<z0)z0=j;if(j>z1)z1=j;}}
  if(ch){calcNAVV(x0-2,z0-2,x1+2,z1+2);ASTAR_NEG.clear();brgRepath();}
  fldWash(0,FLD.app,wi+1);
  if(!LOADING)msg('🌊 Protipovodňová stěna padla, voda vtéká za ni!',5000);
  fldTex();
}
function fldHurt(bld){   // 1× za FLD_DT jednotky, 1× za FLD_BT budovy
  var i,e,k,w,fl=FLD.fl;
  for(i=0;i<ents.length;i++){e=ents[i];if(e.dead||e.gm||(e.def&&e.def.air))continue;
    k=navCell(e.x,e.z);w=k>=0&&fl[k]===1;
    if(e.b){if(bld&&w&&e.prog>=1)damage(e,e.maxhp*.02,null);continue;}
    e.fldS=w?(e.def.veh?.55:.5):0;if(e.fldW>0)e.fldW=Math.max(0,e.fldW-FLD_DT);
    if(w)damage(e,e.maxhp*(e.def.veh?.006:.012),null);
  }
  if(bld)for(i=0;i<BINFO.length;i++){var b=BINFO[i];if(b.dead)continue;k=navCell(b.x,b.z);if(k>=0&&fl[k]===1)osmDamage(b,b.maxhp*.025);}
}
function fldSim(dt){   // simTick po misTick
  if(!FLD.on)return;
  FLD.t+=dt;
  while(FLD.pi<FLD.plan.length&&FLD.t>=FLD.plan[FLD.pi].t){fldRaise(FLD.plan[FLD.pi].l);FLD.pi++;}
  if(FLD.cur<FLD.tgt)FLD.cur=Math.min(FLD.tgt,FLD.cur+dt/FLD_RAMP);
  var ap=Math.floor(FLD.cur+.5);if(ap>FLD.app)fldApply(ap);
  if(FLD.cool>0)FLD.cool=Math.max(0,FLD.cool-dt);
  if(FLD.walls.length){FLD.wt+=dt;if(FLD.wt>=.5){FLD.wt=0;for(var w=0;w<FLD.walls.length;w++){var W=FLD.walls[w];if(!W.fell&&W.b.dead)fldWall(w);}}}
  if(FLD.app>0){
    FLD.ut+=dt;FLD.bt+=dt;
    if(FLD.ut>=FLD_DT){FLD.ut-=FLD_DT;var bl=FLD.bt>=FLD_BT;if(bl)FLD.bt-=FLD_BT;fldHurt(bl);}
  }
}
function fldHash(h){
  h=hsW(h,FLD.tgt);h=hsW(h,FLD.app);h=hsN(h,FLD.cur);h=hsN(h,FLD.t);h=hsN(h,FLD.cool);
  for(var i=0;i<FLD.walls.length;i++)h=hsW(h,FLD.walls[i].fell?1:0);
  return h;
}
function fldSave(){
  if(!FLD.on||!FLD.spec)return undefined;
  return {s:FLD.spec,t:+FLD.t.toFixed(3),tg:FLD.tgt,c:+FLD.cur.toFixed(4),cd:+FLD.cool.toFixed(3),pi:FLD.pi,ut:+FLD.ut.toFixed(3),bt:+FLD.bt.toFixed(3),f:FLD.walls.map(function(w){return w.fell?1:0;})};
}
function fldRestore(o){   // loadGame po obnovení budov: volitelné pole, starý save bez něj = bez povodně
  if(!o||typeof o!=='object'||!FLD.lv)return;
  var s=fldSpec(o.s);if(!s||!isNum(o.t)||!isNum(o.c)||!isNum(o.tg))return;
  fldReset();fldArm(s);
  FLD.t=Math.max(0,o.t);FLD.tgt=Math.max(0,Math.min(FLD_MAX,o.tg|0));FLD.cur=Math.max(0,Math.min(FLD.tgt,o.c));FLD.cool=isNum(o.cd)?Math.max(0,Math.min(FLD_CD,o.cd)):0;
  FLD.pi=Math.max(0,Math.min(FLD.plan.length,o.pi|0));
  if(isNum(o.ut))FLD.ut=Math.max(0,Math.min(FLD_DT,o.ut));if(isNum(o.bt))FLD.bt=Math.max(0,Math.min(FLD_BT,o.bt));
  if(Array.isArray(o.f))FLD.walls.forEach(function(w,i){if(o.f[i]===1)w.fell=true;});
  fldTex();
  var ap=Math.floor(FLD.cur+.5);if(ap>0)fldApply(ap,true);
}
// ---------- vizuál (po snímku) ----------
function fldTex(){   // textura pokrytí (kanál s = buňky stupně ≤ s+1, bez kruhů držených stěnou)
  if(!FLD.mesh&&!FLD.on)return;
  var b=FLD.bb,w=b[2]-b[0]+1,h=b[3]-b[1]+1,lv=FLD.lv,hd=FLD.hd,d;
  if(!FLD.tex||FLD.tex.image.width!==w||FLD.tex.image.height!==h){
    if(FLD.tex)FLD.tex.dispose();
    d=new Uint8Array(w*h*4);FLD.tex=new THREE.DataTexture(d,w,h,THREE.RGBAFormat);FLD.tex.magFilter=THREE.LinearFilter;FLD.tex.minFilter=THREE.LinearFilter;FLD.tex.generateMipmaps=false;
    FLD.tex.wrapS=FLD.tex.wrapT=THREE.ClampToEdgeWrapping;if(FLD.mat){FLD.mat.map=FLD.tex;FLD.mat.needsUpdate=true;}
  }
  d=FLD.tex.image.data;
  for(var j=0;j<h;j++)for(var i=0;i<w;i++){var k=(b[1]+j)*NC+b[0]+i,v=lv[k],o=(j*w+i)*4,hold=FLD.bm[k]||(v&&hd[k]&&!FLD.walls[hd[k]-1].fell);
    d[o]=!hold&&v>=1&&v<=1?255:0;d[o+1]=!hold&&v>=1&&v<=2?255:0;d[o+2]=!hold&&v>=1&&v<=3?255:0;d[o+3]=!hold&&v>=1&&v<=4?255:0;}
  FLD.tex.needsUpdate=true;
}
function fldMesh(){
  var b=FLD.bb;fldTex();
  var X0=b[0]*CS-HALF,Z0=b[1]*CS-HALF,W=(b[2]-b[0]+1)*CS,Hh=(b[3]-b[1]+1)*CS,st=Math.max(8,Math.ceil(Math.max(W,Hh)/160/4)*4),nx=Math.ceil(W/st),nz=Math.ceil(Hh/st),i,j;
  var pos=new Float32Array((nx+1)*(nz+1)*3),uv=new Float32Array((nx+1)*(nz+1)*2),idx=new Uint32Array(nx*nz*6),p=0,q=0;
  for(j=0;j<=nz;j++)for(i=0;i<=nx;i++){var x=X0+Math.min(W,i*st),z=Z0+Math.min(Hh,j*st);
    pos[p++]=x;pos[p++]=H(x,z)+.55;pos[p++]=z;uv[q++]=(x-X0)/W;uv[q++]=(z-Z0)/Hh;}
  for(j=0,p=0;j<nz;j++)for(i=0;i<nx;i++){var a=j*(nx+1)+i,c=a+nx+1;idx[p++]=a;idx[p++]=c;idx[p++]=a+1;idx[p++]=a+1;idx[p++]=c;idx[p++]=c+1;}
  var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(pos,3));g.setAttribute('uv',new THREE.BufferAttribute(uv,2));g.setIndex(new THREE.BufferAttribute(idx,1));
  var m=new THREE.MeshBasicMaterial({map:FLD.tex,color:0x6b7650,transparent:true,opacity:.6,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2});
  m.onBeforeCompile=function(sh){
    sh.uniforms.uL=FLD.uL;sh.uniforms.uT=FLD.uT;
    sh.vertexShader='uniform float uL;\n'+sh.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\ntransformed.y+=uL*.22;');
    if(sh.fragmentShader.indexOf('#include <map_fragment>')<0||sh.vertexShader.indexOf('#include <begin_vertex>')<0)console.warn('Povodeň: shader materiálu nemá očekávané vložky, voda se nevykreslí správně.');
    sh.fragmentShader='uniform float uL;\nuniform float uT;\n'+sh.fragmentShader.replace('#include <map_fragment>',
      'vec4 fm=texture2D(map,vMapUv);float cov=mix(0.,fm.r,clamp(uL,0.,1.));cov=mix(cov,fm.g,clamp(uL-1.,0.,1.));cov=mix(cov,fm.b,clamp(uL-2.,0.,1.));cov=mix(cov,fm.a,clamp(uL-3.,0.,1.));'+
      'float rip=.88+.12*sin(vMapUv.x*260.+uT*1.6)*sin(vMapUv.y*210.-uT*1.3);diffuseColor.a*=cov*rip;');
  };
  FLD.mat=m;FLD.mesh=new THREE.Mesh(g,m);FLD.mesh.frustumCulled=false;FLD.mesh.renderOrder=3;FLD.mesh.name='povoden';scene.add(FLD.mesh);
}
function fldFrame(rdt){
  if(FLD.on&&FLD.cur>.001){
    if(!FLD.mesh)fldMesh();
    FLD.mesh.visible=true;FLD.uL.value=FLD.cur;FLD.uT.value=performance.now()/1000;
  }else if(FLD.mesh&&FLD.mesh.visible)FLD.mesh.visible=false;
  fldUI();
}
function fldUI(){
  var w=$('fldp');if(!w)return;
  if(!FLD.on||state!=='play'||(FLD.tgt<=0&&!FLD.weir)){if(FLD.uik!==-1){FLD.uik=-1;w.hidden=true;}return;}
  var key=FLD.tgt*100000+FLD.app*10000+Math.round(FLD.cur*10)*100+Math.ceil(FLD.cool)+(FLD.weir?7:0);if(key===FLD.uik)return;FLD.uik=key;
  w.hidden=false;
  var rows=[['Hladina',FLDN[FLD.tgt]+(FLD.cur<FLD.tgt-.01?' (stoupá)':'')],['Zaplaveno','záplavové území IPR: jednotky v nově zaplavené buňce utrpí (pěchota víc než vozidla), na pár sekund ztuhnou a voda je vyplaví na suché místo; ve vodě zpomalí, budovy se poškozují']];
  if(FLD.walls.length)rows.push(['Stěny',FLD.walls.filter(function(q){return !q.fell;}).length+' z '+FLD.walls.length+' drží']);
  var acts=FLD.weir?[{id:'fldw',t:FLD.cool>0?'Otevřít jezy (za '+Math.ceil(FLD.cool)+' s)':'Otevřít jezy',off:FLD.cool>0||FLD.tgt>=FLD_MAX||FLD.cur<FLD.tgt-.01}]:[];
  w.innerHTML=inspHTML({ic:'wa',name:'Povodeň',type:FLD.tgt>0?'stupeň '+FLD.tgt+' ze '+FLD_MAX:'jezy připraveny',rows:rows,acts:acts,src:FLD_ATTR});
  var bt=w.querySelector('#fldw');if(bt)bt.addEventListener('click',function(){issueCmd({c:'fw'});FLD.uik='';});
}
window.__fld=function(){return {FLD:FLD,apply:fldApply,raise:fldRaise,sim:fldSim,hurt:fldHurt,spec:fldSpec,arm:fldArm,reset:fldReset};};
window.__ppLoaded.push('43-povoden');
