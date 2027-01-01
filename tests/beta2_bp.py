"""Sonda: průchody budovou (MAPD.r .bp) v okně stmesto a okolí startu G4 (-328,633)->(277,431). Jen měří.
    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_bp.py
"""
import os, sys, json, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
import beta2_pruchod_centrum as pc
import beta2_objizdky as ob
from smoke import BASE, TEST, ROOT, wait_js
from playwright.sync_api import sync_playwright

PROBE = r"""(S)=>{
const G=window.__game;
const res={};
const bps=MAPD.r.filter(r=>r.bp);
res.nBP=bps.length;res.nRoads=MAPD.r.length;res.HALF=HALF;
function line(r){return pts(r[2],1);}
// NAV podél každé bp silnice
let inWin=0,cellsAll=0,cellsOk=0,full=0,partial=0,none=0;const cls={};
const detail=[];
bps.forEach((r,i)=>{const p=line(r);let n=0,ok=0,bld=0;
  for(let q=1;q<p.length;q++){const D=Math.hypot(p[q][0]-p[q-1][0],p[q][1]-p[q-1][1]),m=Math.max(1,Math.ceil(D/2));
    for(let t=0;t<m;t++){const x=p[q-1][0]+(p[q][0]-p[q-1][0])*t/m,z=p[q-1][1]+(p[q][1]-p[q-1][1])*t/m,c=navCell(x,z);if(c<0)continue;n++;if(NAV[c]>0)ok++;if(NAVF[c]&2)bld++;}}
  if(!n)return;inWin++;cellsAll+=n;cellsOk+=ok;cls[r[0]]=(cls[r[0]]||0)+1;
  if(ok===n)full++;else if(ok>0)partial++;else none++;
  if(ok<n)detail.push({i:i,cls:r[0],pts:p.length,n:n,ok:ok,bld:bld,at:[Math.round(p[0][0]),Math.round(p[0][1])]});});
res.inWin=inWin;res.samples=cellsAll;res.samplesNAVpos=cellsOk;res.fullOK=full;res.partial=partial;res.none=none;res.cls=cls;res.notOk=detail.slice(0,12);
// okolí startu
const sx=S.a[0],sz=S.a[1],si=Math.floor((sx+HALF)/CS),sj=Math.floor((sz+HALF)/CS);
const sc=sj*NC+si;res.start={NAV:NAV[sc],NAVF:NAVF[sc],NAVV:NAVV[sc]};
// paprsky do 8 směrů: vzdálenost k budově / vodě / silnici (NAV=3)
res.rays={};for(let a=0;a<8;a++){const dx=Math.cos(a*Math.PI/4),dz=Math.sin(a*Math.PI/4);let d1=null,d3=null,d4=null;
  for(let d=2;d<=200&&(d1===null||d3===null);d+=2){const c=navCell(sx+dx*d,sz+dz*d);if(c<0)break;if(d1===null&&(NAVF[c]&2))d1=d;if(d3===null&&NAV[c]===3)d3=d;}
  res.rays[a*45]={budova:d1,silnice:d3};}
// BFS po walkC z startu: nejbližší silnice (NAV=3) a velikost dosažitelné plochy bez silnice
const seen=new Map();const q=[[si,sj,0]];seen.set(sc,0);let head=0,firstRoad=null,cnt=0,maxd=0;
while(head<q.length){const [ci,cj,d]=q[head++];cnt++;const k=cj*NC+ci;if(firstRoad===null&&NAV[k]===3&&d>0)firstRoad={d:Math.round(d*CS),cell:[Math.round(ci*CS-HALF),Math.round(cj*CS-HALF)]};
  if(NAV[k]===3)continue;   // na silnici končíme rozšiřování
  for(const D of DIRS){const ni=ci+D[0],nj=cj+D[1];if(!walkC(ni,nj))continue;if(D[2]>1&&(!walkC(ci+D[0],cj)||!walkC(ci,cj+D[1])))continue;const nk=nj*NC+ni;if(seen.has(nk))continue;seen.set(nk,d+D[2]);q.push([ni,nj,d+D[2]]);if(q.length>400000)break;}}
res.bfsNoRoad={cells:cnt,areaM2:cnt*CS*CS,firstRoad:firstRoad};
// bp silnice do 150 m od startu
const near=[];bps.forEach((r,i)=>{const p=line(r);let md=1e9;for(let t=0;t<p.length-1;t++){const L=Math.hypot(p[t+1][0]-p[t][0],p[t+1][1]-p[t][1]),m=Math.max(1,Math.ceil(L/2));for(let u=0;u<=m;u++){const x=p[t][0]+(p[t+1][0]-p[t][0])*u/m,z=p[t][1]+(p[t+1][1]-p[t][1])*u/m;md=Math.min(md,Math.hypot(x-sx,z-sz));}}
  if(md<=150){let n=0,ok=0,str='';for(let t=0;t<p.length-1;t++){const L=Math.hypot(p[t+1][0]-p[t][0],p[t+1][1]-p[t][1]),m=Math.max(1,Math.ceil(L/2));for(let u=0;u<m;u++){const x=p[t][0]+(p[t+1][0]-p[t][0])*u/m,z=p[t][1]+(p[t+1][1]-p[t][1])*u/m,c=navCell(x,z);n++;const v=c<0?'?':(NAV[c]>0?(NAV[c]===3?'r':'o'):((NAVF[c]&2)?'B':'#'));if(v!=='#'&&v!=='B'&&v!=='?')ok++;if(str.length<60)str+=v;}}
    near.push({i:i,cls:r[0],dist:Math.round(md),from:[Math.round(p[0][0]),Math.round(p[0][1])],to:[Math.round(p[p.length-1][0]),Math.round(p[p.length-1][1])],n:n,ok:ok,navAlong:str});}});
near.sort((a,b)=>a.dist-b.dist);res.nearBP=near;
// obrázek 300x300 m
// spojitost každé bp silnice: koncové body propojené průchozími buňkami v koridoru 2 buněk kolem čáry
let conn=0,disc=0;const discL=[];
bps.forEach((r,i)=>{const p=line(r);const cells=new Set();let first=null,last=null;
  for(let t=0;t<p.length-1;t++){const L=Math.hypot(p[t+1][0]-p[t][0],p[t+1][1]-p[t][1]),m=Math.max(1,Math.ceil(L/1.5));for(let u=0;u<=m;u++){const x=p[t][0]+(p[t+1][0]-p[t][0])*u/m,z=p[t][1]+(p[t+1][1]-p[t][1])*u/m,ci=Math.floor((x+HALF)/CS),cj=Math.floor((z+HALF)/CS);if(ci<2||cj<2||ci>=NC-2||cj>=NC-2)continue;
    if(!first)first=[ci,cj];last=[ci,cj];for(let a=-2;a<=2;a++)for(let b2=-2;b2<=2;b2++)cells.add((cj+b2)*NC+ci+a);}}
  if(!first)return;const fs=nearestFree(first[0],first[1],2,walkC),ls=nearestFree(last[0],last[1],2,walkC);if(!fs||!ls){disc++;discL.push([r[0],Math.round(p[0][0]),Math.round(p[0][1]),'konec mimo']);return;}
  const seen2=new Set([fs[1]*NC+fs[0]]),qq=[fs];let hd=0,ok=false;
  while(hd<qq.length){const [ci,cj]=qq[hd++];if(ci===ls[0]&&cj===ls[1]){ok=true;break;}for(const D of DIRS){const ni=ci+D[0],nj=cj+D[1],nk=nj*NC+ni;if(!cells.has(nk)||seen2.has(nk)||!walkC(ni,nj))continue;if(D[2]>1&&(!walkC(ci+D[0],cj)||!walkC(ci,cj+D[1])))continue;seen2.add(nk);qq.push([ni,nj]);}}
  if(ok)conn++;else{disc++;if(discL.length<8)discL.push([r[0],Math.round(p[0][0]),Math.round(p[0][1]),Math.round(Math.hypot(p[p.length-1][0]-p[0][0],p[p.length-1][1]-p[0][1]))]);}});
res.bpConnected=conn;res.bpBroken=disc;res.brokenEx=discL;
// optimum start-cíl: skutečná mřížka vs. mřížka, kde jsou bp buňky vynuceně průchozí
const BPF=new Uint8Array(NC*NC);bps.forEach(r=>{const p=line(r);for(let t=0;t<p.length-1;t++){const L=Math.hypot(p[t+1][0]-p[t][0],p[t+1][1]-p[t][1]),m=Math.max(1,Math.ceil(L/1));for(let u=0;u<=m;u++){const x=p[t][0]+(p[t+1][0]-p[t][0])*u/m,z=p[t][1]+(p[t+1][1]-p[t][1])*u/m,c=navCell(x,z);if(c>=0&&!(NAVF[c]&1&&!(NAVF[c]&4)))BPF[c]=1;}}});
const Wbp=(i,j)=>{if(i<1||j<1||i>=NC-1||j>=NC-1)return false;const k=j*NC+i;return DYN[k]===0&&(NAV[k]>0||BPF[k]===1);};
const o1=window.__opt(walkC,sx,sz,S.b[0],S.b[1]),o2=window.__opt(Wbp,sx,sz,S.b[0],S.b[1]),o3=window.__opt((i,j)=>{if(i<1||j<1||i>=NC-1||j>=NC-1)return false;const k=j*NC+i;return DYN[k]===0&&(!(NAVF[k]&2)||BPF[k]===1)&&!(NAV[k]===0&&!(NAVF[k]&2));},sx,sz,S.b[0],S.b[1]);
res.optG4={real:Math.round(o1.d),bpForcedOpen:Math.round(o2.d),straight:Math.round(Math.hypot(S.b[0]-sx,S.b[1]-sz))};
// cíl
const ti=Math.floor((S.b[0]+HALF)/CS),tj=Math.floor((S.b[1]+HALF)/CS),tc=tj*NC+ti,fg=nearestFree(ti,tj,40,walkC);
res.goal={NAV:NAV[tc],NAVF:NAVF[tc],nearestFreeCells:fg?Math.round(Math.hypot(fg[0]-ti,fg[1]-tj)*CS):null,nearestFree:fg&&[Math.round(fg[0]*CS-HALF),Math.round(fg[1]*CS-HALF)],nearestFreeNAV:fg?NAV[fg[1]*NC+fg[0]]:null};
res.goalRays={};for(let a=0;a<8;a++){const dx=Math.cos(a*Math.PI/4),dz=Math.sin(a*Math.PI/4);let d3=null;for(let d=2;d<=200;d+=2){const c=navCell(S.b[0]+dx*d,S.b[1]+dz*d);if(c<0)break;if(NAV[c]===3){d3=d;break;}}res.goalRays[a*45]=d3;}
if(fg){const sn=new Set([fg[1]*NC+fg[0]]),q3=[[fg[0],fg[1],0]];let h3=0,c3=0,fr=null,mx=[1e9,1e9,-1e9,-1e9];
  while(h3<q3.length){const [ci,cj,d]=q3[h3++];const k=cj*NC+ci;if(NAV[k]===3){if(fr===null)fr=Math.round(d*CS);continue;}c3++;mx=[Math.min(mx[0],ci),Math.min(mx[1],cj),Math.max(mx[2],ci),Math.max(mx[3],cj)];
    for(const D of DIRS){const ni=ci+D[0],nj=cj+D[1];if(!walkC(ni,nj))continue;if(D[2]>1&&(!walkC(ci+D[0],cj)||!walkC(ci,cj+D[1])))continue;const nk=nj*NC+ni;if(sn.has(nk))continue;sn.add(nk);q3.push([ni,nj,d+D[2]]);}}
  res.goalYard={cellsNoRoad:c3,areaM2:c3*CS*CS,bboxM:[(mx[2]-mx[0]+1)*CS,(mx[3]-mx[1]+1)*CS],pathToFirstRoad:fr};}
const R=120,x0=Math.max(1,si-R/CS*1),y0=Math.max(1,sj-R/CS*1),w=2*R/CS*1,px=8,c=document.createElement('canvas');c.width=c.height=w*px;const x=c.getContext('2d');
for(let j=0;j<w;j++)for(let i=0;i<w;i++){const k=(y0+j)*NC+(x0+i),nv=NAV[k];let col;if(nv===0)col=(NAVF[k]&2)?'#7a3030':((NAVF[k]&1)?'#2a4a8a':'#1c1c1c');else if(nv<=3)col='#d4d4d4';else if(nv<=4)col='#9c9a7a';else col='#5c8a5c';x.fillStyle=col;x.fillRect(i*px,j*px,px,px);}
const X=v=>((v+HALF)/CS-x0)*px,Y=v=>((v+HALF)/CS-y0)*px;
x.strokeStyle='#ff40ff';x.lineWidth=3;bps.forEach(r=>{const p=line(r);x.beginPath();p.forEach((q2,t)=>t?x.lineTo(X(q2[0]),Y(q2[1])):x.moveTo(X(q2[0]),Y(q2[1])));x.stroke();});
x.fillStyle='#ffff00';x.beginPath();x.arc(X(sx),Y(sz),7,0,6.3);x.fill();
x.fillStyle='#fff';x.font='13px monospace';x.fillText('start G4 (-328,633); fialově bp silnice; 240 m okno',4,14);
res.img=c.toDataURL('image/png');
return res;}"""

def main():
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            url = BASE + TEST.replace(os.sep, '/') + pc.boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': pc.WINS['stmesto'], 'ws': 'vlastni'})
            ctx = b.new_context(viewport={'width': 1280, 'height': 800}); pg = ctx.new_page(); pg.set_default_timeout(600000)
            pg.add_init_script(pc.SEED_JS); pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
            pg.route(BASE + '**', smoke.serve); pg.goto(url)
            wait_js(pg, "document.getElementById('go').disabled===false", 300)
            pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
            wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
            pg.evaluate("()=>{window.requestAnimationFrame=function(){return 0;};}")
            pg.evaluate(pc.HELP); pg.evaluate(ob.OB)
            r = pg.evaluate(PROBE, {'a': [-328, 633], 'b': [277, 431]})
            img = r.pop('img')
            os.makedirs(os.path.join(ROOT, 'tests', 'out', 'objizdky'), exist_ok=True)
            open(os.path.join(ROOT, 'tests', 'out', 'objizdky', 'stmesto_G4_start_bp.png'), 'wb').write(base64.b64decode(img.split(',', 1)[1]))
            print(json.dumps(r, ensure_ascii=False))
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t): os.remove(t)
main()
