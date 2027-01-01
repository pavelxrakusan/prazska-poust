"""Beta2: měření objížděk pozemních jednotek (jen měří, nic neopravuje). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_objizdky.py [--only stmesto|karlin] [--ncat 3,3,2,4] [--nogroup] [--types soldier,tank,apc] [--page index.html]

Pro každou trasu a typ (pěšák soldier, tank, transportér apc; jednotlivě a skupina 6) změří:
  D_opt  = nejkratší průchodná vzdálenost po mřížce hry (A* 8 sousedů, cena = čistá vzdálenost, diagonála bez řezání rohů;
           pěchota NAV>0, vozidla NAVV>0, když cesta po NAVV neexistuje, pak NAV a příznak optN),
  D_plan = délka cesty, kterou vrátila hra (u.path od pozice jednotky po vyřízení fronty),
  D_real = skutečně ujetá vzdálenost (součet |Δpozice| po ticích až do příjezdu),
plus příznaky (capped, redirect ASTAR_NEG, přesun cíle moved/navReach, narrow = úzká mřížka, doba s u.pending).
Trasy: kategorie long (600-1200 m), block (cíl za blokem domů), narrow (úzké ulice), short (150-400 m), bldg (cíl uvnitř budovy 300-900 m: přesun cíle navReach). Náhodný výběr tras se semínkem,
bez filtru na délku cesty hry (aby se objížďky neschovaly).
Výstup: tests/out/objizdky/{tabulka.txt,vysledky.json} a snímky objížděk (zelená = optimum, modrá = plán hry, červená = skutečná stopa).
"""
import os, sys, json, time, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
import beta2_pruchod_centrum as pc
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUTD = os.path.join(ROOT, 'tests', 'out', 'objizdky')
ARGV = sys.argv
ONLY = ARGV[ARGV.index('--only') + 1] if '--only' in ARGV else None
NCAT = [int(x) for x in ARGV[ARGV.index('--ncat') + 1].split(',')] if '--ncat' in ARGV else [3, 3, 2, 4, 4]
CATS = ['long', 'block', 'narrow', 'short', 'bldg']
NOGROUP = '--nogroup' in ARGV
TYPES = ARGV[ARGV.index('--types') + 1].split(',') if '--types' in ARGV else ['soldier', 'tank', 'apc']
GN = 6
results = []
lines = []

OB = r"""()=>{
const g=window.__game;
const NN=NC*NC;
const OG=new Float32Array(NN),OS=new Uint32Array(NN),OP=new Int32Array(NN),OC=new Uint32Array(NN);let ost=0;
const HCAP=4000000,HNn=new Int32Array(HCAP),HFf=new Float32Array(HCAP);let hs=0;
function hpush(n,f){if(hs>=HCAP)return;let i=hs++;while(i>0){const p=(i-1)>>1;if(HFf[p]<=f)break;HNn[i]=HNn[p];HFf[i]=HFf[p];i=p;}HNn[i]=n;HFf[i]=f;}
function hpop(){const r=HNn[0];hs--;if(hs>0){const n=HNn[hs],f=HFf[hs];let i=0;for(;;){let l=2*i+1;if(l>=hs)break;if(l+1<hs&&HFf[l+1]<HFf[l])l++;if(HFf[l]>=f)break;HNn[i]=HNn[l];HFf[i]=HFf[l];i=l;}HNn[i]=n;HFf[i]=f;}return r;}
function opt(W,sx,sz,tx,tz){
  const si=Math.floor((sx+HALF)/CS),sj=Math.floor((sz+HALF)/CS),ti=Math.floor((tx+HALF)/CS),tj=Math.floor((tz+HALF)/CS);
  const s=nearestFree(si,sj,6,W)||nearestFree(si,sj,6),t=nearestFree(ti,tj,40,W);
  if(!s||!t||!W(s[0],s[1])||!W(t[0],t[1]))return {d:Infinity};
  ost++;hs=0;const S=s[1]*NC+s[0],T=t[1]*NC+t[0];
  OG[S]=0;OS[S]=ost;OP[S]=-1;hpush(S,0);let found=false;
  while(hs>0){const cur=hpop();if(OC[cur]===ost)continue;OC[cur]=ost;if(cur===T){found=true;break;}
    const ci=cur%NC,cj=(cur/NC)|0;
    for(let d=0;d<8;d++){const D=DIRS[d],ni=ci+D[0],nj=cj+D[1];if(!W(ni,nj))continue;
      if(D[2]>1&&(!W(ci+D[0],cj)||!W(ci,cj+D[1])))continue;
      const nk=nj*NC+ni;if(OC[nk]===ost)continue;const ng=OG[cur]+D[2];
      if(OS[nk]!==ost||ng<OG[nk]){OS[nk]=ost;OG[nk]=ng;OP[nk]=cur;const dx=Math.abs(ni-t[0]),dz=Math.abs(nj-t[1]);hpush(nk,ng+Math.max(dx,dz)+.4142*Math.min(dx,dz));}}}
  if(!found)return {d:Infinity};
  const pts=[];for(let c=T;c!==-1;c=OP[c])pts.push([(c%NC)*CS-HALF+CS/2,((c/NC)|0)*CS-HALF+CS/2]);pts.reverse();
  return {d:OG[T]*CS+Math.hypot(sx-pts[0][0],sz-pts[0][1])+Math.hypot(tx-pts[pts.length-1][0],tz-pts[pts.length-1][1]),pts:pts};
}
window.__opt=opt;
function blocked(ax,az,bx,bz){const D=Math.hypot(bx-ax,bz-az),n=Math.max(2,Math.round(D/4));let k=0;
  for(let q=0;q<=n;q++){const x=ax+(bx-ax)*q/n,z=az+(bz-az)*q/n,c=navCell(x,z);if(c<0||(NAVF[c]&2)||NAV[c]===0)k++;}return k/(n+1);}
function clearance(x,z){const i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS);
  for(let r=1;r<=6;r++){for(let a=-r;a<=r;a++){for(const [di,dj] of [[a,-r],[a,r],[-r,a],[r,a]]){
    const k=(j+dj)*NC+(i+di);if(i+di<0||j+dj<0||i+di>=NC||j+dj>=NC||NAV[k]===0||(NAVF[k]&2))return r;}}}return 7;}
window.__asLog=[];
if(!window.__asOrig){window.__asOrig=window.asFinish;
  window.asFinish=function(st,found){window.__asOrig(st,found);const o=st.out||[];
    const tc=[(st.T%NC)*CS-HALF+CS/2,((st.T/NC)|0)*CS-HALF+CS/2];
    window.__asLog.push({veh:st.veh?1:0,sx:st.sx,sz:st.sz,tx:st.tx,tz:st.tz,redir:!!st.redir,moved:!!st.moved,exp:st.exp,found:!!o.found,capped:!!o.capped,cap:st.cap||0,tshift:Math.round(Math.hypot(tc[0]-st.tx,tc[1]-st.tz))});};}
const RG={long:[600,1200,.12,0],block:[400,900,.35,0],narrow:[500,1100,.08,.4],short:[150,400,.10,0],bldg:[300,900,0,0]};
window.__obPick=function(cat,tries){
  const R=Math.min(HALF-150,1300),rg=RG[cat],rng=window.__rnd;
  for(let t=0;t<tries;t++){
    const a=[(rng()*2-1)*R,(rng()*2-1)*R],ang=rng()*6.283,D=rg[0]+rng()*(rg[1]-rg[0]);
    const b=[a[0]+Math.cos(ang)*D,a[1]+Math.sin(ang)*D];if(Math.abs(b[0])>R||Math.abs(b[1])>R)continue;
    if(cat==='bldg'){const fa=findFree(a[0],a[1],4,40,true);if(!walkableV(fa[0],fa[1]))continue;
      const c=navCell(b[0],b[1]);if(c<0||!(NAVF[c]&2)||NAV[c]!==0)continue;   // cíl uvnitř budovy
      return {cat:cat,a:fa,b:b,d:Math.hypot(fa[0]-b[0],fa[1]-b[1]),blk:0,optC:0,optV:0,nar:0,tries:t};}
    const fa=findFree(a[0],a[1],4,40,true),fb=findFree(b[0],b[1],4,40,true);
    if(!walkableV(fa[0],fa[1])||!walkableV(fb[0],fb[1]))continue;
    const D2=Math.hypot(fa[0]-fb[0],fa[1]-fb[1]);if(D2<rg[0]*.9||D2>rg[1]*1.1)continue;
    const bl=blocked(fa[0],fa[1],fb[0],fb[1]);if(bl<rg[2])continue;
    const oi=opt(walkC,fa[0],fa[1],fb[0],fb[1]);if(!isFinite(oi.d))continue;
    const ov=opt(walkV,fa[0],fa[1],fb[0],fb[1]);if(!isFinite(ov.d))continue;
    let nar=0;for(const p of oi.pts)if(clearance(p[0],p[1])<=3)nar++;nar/=oi.pts.length;
    if(rg[3]&&nar<rg[3])continue;
    return {cat:cat,a:fa,b:fb,d:D2,blk:bl,optC:oi.d,optV:ov.d,nar:nar,tries:t};
  }return null;};
window.__obStart=function(route,type,n){
  g.ents.slice().forEach(e=>{if(!e.b&&e.team===0&&!e.dead)g.damage(e,1e7,null);});
  window.__asLog.length=0;
  const veh=!!DEF[type].veh,us=[],jit=n>1?(veh?24:12):0;
  for(let k=0;k<n;k++){const q=findFree(route.a[0]+(window.__rnd()-.5)*jit,route.a[1]+(window.__rnd()-.5)*jit,DEF[type].r+1,80,veh);us.push(g.spawn(type,0,q[0],q[1]));}
  const sp=DEF[type].speed;
  g.issueCmd({c:'mv',ids:us.map(e=>e.id),x:route.b[0],z:route.b[1]});g.flushCmds();
  window.__ob={route:route,type:type,t:0,tk:0,units:us.map(e=>{
    const o=e.order,gx=o?o.x:route.b[0],gz=o?o.z:route.b[1];let op,optN=false,optC=null;
    if(veh){op=opt(walkV,e.x,e.z,gx,gz);optC=opt(walkC,e.x,e.z,gx,gz).d;if(!isFinite(op.d)){op=opt(walkC,e.x,e.z,gx,gz);optN=true;}}
    else op=opt(walkC,e.x,e.z,gx,gz);
    const straight=Math.hypot(gx-e.x,gz-e.z);
    const WNB=(i,j)=>{if(i<1||j<1||i>=NC-1||j>=NC-1)return false;const k=j*NC+i;return !(NAVF[k]&2)&&DYN[k]===0;};
    const opNB=opt(WNB,e.x,e.z,gx,gz);
    return {opNB:opNB,e:e,sp:sp,gx:gx,gz:gz,sx:e.x,sz:e.z,op:op,optN:optN,optC:optC,straight:straight,gshift:Math.hypot(gx-route.b[0],gz-route.b[1]),
      dreal:0,prev:[e.x,e.z],trace:[[e.x,e.z]],done:null,arrived:false,timeout:false,dead:false,pend:0,pendD:0,wasP:true,plan:null,planPts:null,replans:0,pinfo:null,
      lim:4*(isFinite(op.d)?op.d:straight*2)/sp+60};})};
  return {n:us.length,lim:Math.max(...window.__ob.units.map(u=>u.lim))};};
window.__obAdv=function(ticks){const R=window.__ob;let open=0;
  for(let s=0;s<ticks;s++){
    if(R.tk%15===0)g.setWorm(1e9);
    g.step(1/30,1);R.t+=1/30;R.tk++;open=0;
    for(const u of R.units){if(u.done!==null)continue;const e=u.e;
      if(e.dead){u.done=R.t;u.dead=true;continue;}
      const d=Math.hypot(e.x-u.prev[0],e.z-u.prev[1]);u.dreal+=d;u.prev=[e.x,e.z];
      if(e.pending){u.pend++;u.pendD+=d;if(!u.wasP){u.replans++;u.wasP=true;}}
      else if(u.wasP){u.wasP=false;
        if(u.plan===null){const p=e.path;
          if(p){const pts=[[e.x,e.z]].concat(p.slice(e.pi));let L=0;for(let q=1;q<pts.length;q++)L+=Math.hypot(pts[q][0]-pts[q-1][0],pts[q][1]-pts[q-1][1]);
            u.plan=L;u.planPts=pts;const lg=window.__asLog.filter(l=>l.tx===u.gx&&l.tz===u.gz).map(l=>({veh:l.veh,redir:l.redir,moved:l.moved,exp:l.exp,found:l.found,capped:l.capped,tshift:l.tshift}));
            u.pinfo={found:p.found,capped:p.capped,narrow:!!p.narrow,wp:p.length,endGap:Math.round(Math.hypot(p[p.length-1][0]-u.gx,p[p.length-1][1]-u.gz)),log:lg,shared:lg.length===0};}
          else u.plan=-1;}}
      if(R.tk%6===0)u.trace.push([e.x,e.z]);
      if(!e.order){u.done=R.t;u.arrived=Math.hypot(e.x-u.gx,e.z-u.gz)<25;u.trace.push([e.x,e.z]);}
      else if(R.t>u.lim){u.done=R.t;u.timeout=true;u.trace.push([e.x,e.z]);}
      if(u.done===null)open++;}
    if(!open)break;}
  return {t:R.t,open:open};};
window.__obRes=function(){const R=window.__ob;
  return R.units.map(u=>({type:R.type,sp:u.sp,straight:Math.round(u.straight),dopt:isFinite(u.op.d)?Math.round(u.op.d):null,optNB:isFinite(u.opNB.d)?Math.round(u.opNB.d):null,optN:u.optN,optC:u.optC!==null&&isFinite(u.optC)?Math.round(u.optC):null,
    plan:u.plan!==null&&u.plan>=0?Math.round(u.plan):null,real:Math.round(u.dreal),t:Math.round(u.done!==null?u.done:R.t),arrived:u.arrived,timeout:u.timeout,dead:u.dead,
    pendT:Math.round(u.pend/30*10)/10,pendD:Math.round(u.pendD),replans:u.replans,gshift:Math.round(u.gshift),pinfo:u.pinfo,lim:Math.round(u.lim)}));};
window.__obImg=function(i,title){const R=window.__ob,u=R.units[i];
  const all=[].concat(u.op.pts||[],u.planPts||[],u.trace,[[u.gx,u.gz],[u.sx,u.sz]]);
  let mnx=1e9,mxx=-1e9,mnz=1e9,mxz=-1e9;for(const p of all){mnx=Math.min(mnx,p[0]);mxx=Math.max(mxx,p[0]);mnz=Math.min(mnz,p[1]);mxz=Math.max(mxz,p[1]);}
  const m=10;let x0=Math.max(1,Math.floor((mnx+HALF)/CS)-m),x1=Math.min(NC-2,Math.floor((mxx+HALF)/CS)+m),y0=Math.max(1,Math.floor((mnz+HALF)/CS)-m),y1=Math.min(NC-2,Math.floor((mxz+HALF)/CS)+m);
  const w=x1-x0+1,h=y1-y0+1,px=Math.max(2,Math.min(8,Math.floor(1000/Math.max(w,h)))),hdr=40;
  const c=document.createElement('canvas');c.width=w*px;c.height=h*px+hdr;const x=c.getContext('2d');
  x.fillStyle='#000';x.fillRect(0,0,c.width,c.height);
  const veh=!!DEF[R.type].veh;
  for(let j=y0;j<=y1;j++)for(let i2=x0;i2<=x1;i2++){const k=j*NC+i2,nv=NAV[k];let col;
    if(DYN[k])col='#a040a0';else if(nv===0)col=(NAVF[k]&2)?'#7a3030':'#1c1c1c';else if(nv<=3)col='#d4d4d4';else if(nv<=4)col='#9c9a7a';else if(nv<=6)col='#5c8a5c';else col='#c8c84a';
    x.fillStyle=col;x.fillRect((i2-x0)*px,(j-y0)*px+hdr,px,px);
    if(veh&&nv>0&&NAVV[k]===0){x.fillStyle='rgba(30,30,220,.4)';x.fillRect((i2-x0)*px,(j-y0)*px+hdr,px,px);}}
  const X=v=>((v+HALF)/CS-x0)*px,Y=v=>((v+HALF)/CS-y0)*px+hdr;
  function line(pts,col,wd){if(!pts||pts.length<2)return;x.strokeStyle=col;x.lineWidth=wd;x.beginPath();x.moveTo(X(pts[0][0]),Y(pts[0][1]));for(let q=1;q<pts.length;q++)x.lineTo(X(pts[q][0]),Y(pts[q][1]));x.stroke();}
  line(u.opNB.pts,'#ff40ff',1.5);line(u.op.pts,'#00ff30',3);line(u.planPts,'#20b0ff',2);line(u.trace,'#ff2020',1.5);
  if(u.planPts){x.fillStyle='#20b0ff';for(const p of u.planPts){x.fillRect(X(p[0])-2,Y(p[1])-2,4,4);}}
  x.fillStyle='#ffff00';x.beginPath();x.arc(X(u.sx),Y(u.sz),5,0,6.3);x.fill();
  x.strokeStyle='#ffff00';x.lineWidth=3;x.beginPath();x.arc(X(u.gx),Y(u.gz),7,0,6.3);x.stroke();
  x.fillStyle='#fff';x.font='13px monospace';x.fillText(title,4,14);x.fillText('zelená = optimum po mřížce, fialová = optimum bez nestavebních překážek (jen budovy blokují), modrá = plán hry, červená = skutečná stopa; okno '+Math.round(w*CS)+' x '+Math.round(h*CS)+' m',4,32);
  return c.toDataURL('image/png');};
return 1;}"""


def out(s=''):
    print(s)
    sys.stdout.flush()
    lines.append(s)


def ratio(a, b):
    return None if (a is None or not b) else a / b


def fmt(v, f='%.2f'):
    return '  -  ' if v is None else f % v


def run_case(pg, key, route, rid, typ, n):
    t0 = time.time()
    info = pg.evaluate("([r,t,n])=>window.__obStart(r,t,n)", [route, typ, n])
    while True:
        st = pg.evaluate("()=>window.__obAdv(300)")
        if st['open'] == 0 or time.time() - t0 > 600:
            break
    us = pg.evaluate("()=>window.__obRes()")
    mode = 'skup%d' % n if n > 1 else 'jedn'
    rp, rr = [], []
    for u in us:
        u['rp'] = ratio(u['plan'], u['dopt'])
        u['rr'] = ratio(u['real'], u['dopt'])
        if u['rp'] is not None: rp.append(u['rp'])
        if u['rr'] is not None: rr.append(u['rr'])
    worst_i = max(range(len(us)), key=lambda i: max(us[i]['rp'] or 0, us[i]['rr'] or 0))
    w = us[worst_i]
    mx = max(max(rp or [0]), max(rr or [0]))
    cls = 'HRUBÁ OBJÍŽĎKA' if mx > 1.6 else ('OBJÍŽĎKA' if mx > 1.25 else '')
    st_avg = sum(u['straight'] for u in us) / len(us)
    ov = (w_opt := (sum(u['dopt'] or 0 for u in us) / len(us))) / st_avg if st_avg else 0
    nb = [u['optNB'] for u in us if u['optNB']]
    nbr = (sum(nb) / len(nb)) / w_opt if nb and w_opt else None
    mcls = 'HRUBÁ-MAPA' if (ov > 2.0 and st_avg > 100) else ('MAPA-OBJÍŽĎKA' if (ov > 1.6 and st_avg > 100) else '')
    arr = sum(1 for u in us if u['arrived'])
    fl = []
    pi = [u['pinfo'] for u in us if u['pinfo']]
    if any(p['capped'] for p in pi): fl.append('capped')
    if any(any(l['redir'] for l in p['log']) for p in pi): fl.append('NEG-redirect')
    if any(any(l['moved'] for l in p['log']) for p in pi): fl.append('moved(%s m)' % max([l['tshift'] for p in pi for l in p['log'] if l['moved']] or [0]))
    if any(p['narrow'] for p in pi): fl.append('narrow')
    if any(not p['found'] for p in pi): fl.append('!found')
    if any(p['shared'] for p in pi) and n > 1: fl.append('shared%d' % sum(1 for p in pi if p['shared']))
    if any(u['optN'] for u in us): fl.append('optN')
    if max(u['gshift'] for u in us) > 15: fl.append('navReach+%dm' % max(u['gshift'] for u in us))
    pt = max(u['pendT'] for u in us); pdd = max(u['pendD'] for u in us)
    if pt > 0.5: fl.append('pending %.1fs/%dm' % (pt, pdd))
    if max(u['replans'] for u in us) > 0: fl.append('replan%d' % max(u['replans'] for u in us))
    if arr < len(us): fl.append('NEDORAZIL %d/%d' % (arr, len(us)))
    def avg(v): return sum(v) / len(v) if v else None
    row = dict(area=key, rid=rid, cat=route['cat'], type=typ, mode=mode, straight=round(sum(u['straight'] for u in us) / len(us)),
               dopt=round(avg([u['dopt'] for u in us if u['dopt']]) or 0), dplan=round(avg([u['plan'] for u in us if u['plan'] is not None]) or 0),
               dreal=round(avg([u['real'] for u in us])), rp_avg=avg(rp), rp_max=max(rp or [0]), rr_avg=avg(rr), rr_max=max(rr or [0]),
               cls=cls, mcls=mcls, ov=ov, nbr=nbr, flags=fl, arrived='%d/%d' % (arr, len(us)), t=max(u['t'] for u in us), units=us, route=route, worst=worst_i, pinfo=pi[:2])
    out('%-6s %-5s %-7s %-6s %-5s vzd %4d  opt %4d  plan %4d  real %4d  P/O %s (max %s)  R/O %s (max %s)  O/V %.2f  NB/O %s  %3ds %s %s %s'
        % (key, rid, route['cat'], typ, mode, row['straight'], row['dopt'], row['dplan'], row['dreal'], fmt(row['rp_avg']), fmt(row['rp_max']),
           fmt(row['rr_avg']), fmt(row['rr_max']), ov, fmt(nbr), row['t'], cls, mcls, ' '.join(fl)))
    if cls or (mcls and n == 1):
        os.makedirs(OUTD, exist_ok=True)
        title = '%s %s %s %s %s  vzd %d opt %d plan %d real %d  %s %s' % (key, rid, typ, mode, route['cat'], w['straight'], w['dopt'] or 0, w['plan'] or 0, w['real'], cls, mcls)
        try:
            d = pg.evaluate("([i,t])=>window.__obImg(i,t)", [worst_i, title])
            fn = '%s_%s_%s_%s.png' % (key, rid, typ, mode)
            with open(os.path.join(OUTD, fn), 'wb') as f:
                f.write(base64.b64decode(d.split(',', 1)[1]))
            row['img'] = 'tests/out/objizdky/' + fn
            out('       snímek: ' + row['img'])
        except Exception as ex:
            out('       (snímek selhal: %s)' % ex)
    results.append(row)
    return row


def run_win(b, key, win):
    out('\n=== výsek %s %s ===' % (key, win))
    url = BASE + TEST.replace(os.sep, '/') + pc.boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': win, 'ws': 'vlastni'})
    ctx = b.new_context(viewport={'width': 1280, 'height': 800})
    pg = ctx.new_page()
    pg.set_default_timeout(600000)
    pg.add_init_script(pc.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: pc.errs.append('pageerror: ' + str(e)))
    pg.goto(url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
    pg.evaluate("()=>{window.__game.paused=true;window.__game.HUMAN[1]=true}")
    # vykreslování se nepotřebuje (softwarové WebGL žere CPU): smyčka snímků se zastaví, simulaci řídí jen __game.step
    pg.evaluate("()=>{window.requestAnimationFrame=function(){return 0;};}")
    pg.wait_for_timeout(1500)
    pg.evaluate(pc.HELP)
    pg.evaluate("s=>window.__rseed(s)", smoke.SEED + (7 if key == 'karlin' else 0))
    out('  okno: WOX/WOZ = %s, HALF %s, CS %s' % (pg.evaluate("()=>[window.__game.WOX,window.__game.WOZ]"), pg.evaluate("()=>HALF"), pg.evaluate("()=>CS")))
    pg.evaluate(OB)
    routes = []
    for ci, (cat, cnt) in enumerate(zip(CATS, NCAT)):
        pg.evaluate("s=>window.__rseed(s)", smoke.SEED + (7 if key == 'karlin' else 0) + 101 * ci)
        for k in range(cnt):
            r = pg.evaluate("c=>window.__obPick(c,600)", cat)
            if not r:
                out('  trasa %s %d: nenalezena' % (cat, k + 1))
                continue
            r['rid'] = '%s%d' % ('G' if cat == 'bldg' else cat[0].upper(), k + 1)
            routes.append(r)
            out('  trasa %s (%5.0f,%5.0f)->(%5.0f,%5.0f) vzd %4.0f blk %2.0f%% úzkých %2.0f%%  optC %4.0f optV %4.0f (pokusů %d)'
                % (r['rid'], r['a'][0], r['a'][1], r['b'][0], r['b'][1], r['d'], r['blk'] * 100, r['nar'] * 100, r['optC'], r['optV'], r['tries']))
    for r in routes:
        for typ in TYPES:
            run_case(pg, key, r, r['rid'], typ, 1)
            if not NOGROUP:
                run_case(pg, key, r, r['rid'], typ, GN)
    ctx.close()


def main():
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            t0 = time.time()
            for k, w in pc.WINS.items():
                if ONLY and ONLY != k:
                    continue
                run_win(b, k, w)
            out('\n  celkem %.0f s' % (time.time() - t0))
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
        os.makedirs(OUTD, exist_ok=True)
        with open(os.path.join(OUTD, 'vysledky_%s.json' % (ONLY or 'vse')), 'w') as f:
            json.dump(results, f, ensure_ascii=False)
        with open(os.path.join(OUTD, 'tabulka_%s.txt' % (ONLY or 'vse')), 'w') as f:
            f.write('\n'.join(lines))
    bad = [r for r in results if r['cls']]
    out('\nOBJÍŽĎKY hry (plán/real vs optimum po mřížce > 1,25): %d z %d případů (hrubých %d)' % (len(bad), len(results), sum(1 for r in bad if r['cls'].startswith('HRUBÁ'))))
    mb = [r for r in results if r['mcls'] and r['mode'] == 'jedn']
    out('DLOUHÉ TRASY PODLE MAPY (optimum / vzdušná > 1,6, jednotlivě): %d z %d' % (len(mb), sum(1 for r in results if r['mode'] == 'jedn')))
    out('chyby v konzoli: %s' % pc.errs[:8])


if __name__ == '__main__':
    main()
