"""Beta2: diagnostika uvíznutých jednotek na startu misí (act 8 z mise-b2.js a Dějství IV z mise-4.js). Jen měří a hlásí, nic neopravuje.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_uvizle.py [--only b2_staromak] [--nospawn]

Pro každou jednotku (naši i nepřítel) na startu a po spawnech (do 200 s simulace):
  - plánovaná poloha z dat mise (misLX/misLZ) a skutečná po misSpawn/findFree, posun,
  - buňka navigace (NAVF: 1 voda, 2 budova, 4 silnice, 8 les), průchodnost walkC (pěchota) a walkV (vozidla, zúžená o okraj),
  - souvislá oblast (flood fill 4-sousedů po stejné mřížce, kterou jednotka při hledání cesty používá), velikost, zda je to oblast cíle,
  - povel move k cíli (zóna dominanty, jinak první cíl mise) a po 20 s hry (step) posun a vzdálenost k cíli.
Snímky uvízlých jednotek: tests/out/uvizle/.
"""
import os, sys, json, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'uvizle')
os.makedirs(OUT, exist_ok=True)
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
NOSPAWN = '--nospawn' in sys.argv
IDS = ['b2_staromak', 'b2_ruzyne', 'b2_most', 'b2_metro', 'b2_povoden', 'd_pruzkum', 'd_krc', 'd_pankrac', 'd_nusle', 'd_vysehrad',
           's_vysilac', 's_vitkov', 's_muzeum', 's_orloj', 's_karluv', 's_hrad']
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)
W, HH = 1280, 800
errs = []


def page(b, url):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS + 'window.__simSeed=%d;' % smoke.SEED)
    pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(url)
    return ctx, pg


# vše v jednom průchodu stránkou: analýza mřížky, povely, simulace, sběr spawnů
JS = r"""(nospawn)=>{
  const g=window.__game,d=g.mis.d;
  // --- souvislé oblasti (4-sousedé) pro pěchotu (walkC) a vozidla (walkV)
  function label(W){
    const L=new Int32Array(NC*NC),sz=[0];let n=0;const st=new Int32Array(NC*NC);
    for(let j=0;j<NC;j++)for(let i=0;i<NC;i++){const k=j*NC+i;if(L[k]||!W(i,j))continue;
      n++;let sp=0,c=0;st[sp++]=k;L[k]=n;
      while(sp){const q=st[--sp];c++;const qi=q%NC,qj=(q-qi)/NC;
        if(qi>0){const r=q-1;if(!L[r]&&W(qi-1,qj)){L[r]=n;st[sp++]=r;}}
        if(qi<NC-1){const r=q+1;if(!L[r]&&W(qi+1,qj)){L[r]=n;st[sp++]=r;}}
        if(qj>0){const r=q-NC;if(!L[r]&&W(qi,qj-1)){L[r]=n;st[sp++]=r;}}
        if(qj<NC-1){const r=q+NC;if(!L[r]&&W(qi,qj+1)){L[r]=n;st[sp++]=r;}}}
      sz.push(c);}
    return {L:L,sz:sz};}
  const LC=label(walkC),LV=label(walkV);
  // cíl: střed zóny dominanty, jinak první cíl s x,z, jinak střed našich jednotek
  let goal=null,gname='';
  const zo=(d.obj||[]).find(o=>o.t==='zone');
  if(zo&&typeof zonById==='function'&&zonById(zo.z)){const Z=zonById(zo.z);goal=[Z.x,Z.z];gname='zóna '+zo.z;}
  if(!goal){const o=(d.obj||[]).find(o=>typeof o.x==='number'&&typeof o.z==='number');if(o){goal=[misLX(o.x,o.z),misLZ(o.x,o.z)];gname='cíl '+o.id;}}
  if(!goal){const own=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b);goal=[own[0].x,own[0].z];gname='první jednotka';}
  const cellOf=(x,z)=>navCell(x,z);
  // oblast cíle: nejbližší průchozí buňka k cíli
  function compAt(x,z,veh){const L=veh?LV:LC,W=veh?walkV:walkC;const i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS);
    if(W(i,j))return L.L[j*NC+i];const q=nearestFree(i,j,40,W);return q?L.L[q[1]*NC+q[0]]:0;}
  const gC=compAt(goal[0],goal[1],false),gV=compAt(goal[0],goal[1],true);
  function mainC(veh){const L=veh?LV:LC;let b=0;for(let i=1;i<L.sz.length;i++)if(L.sz[i]>L.sz[b])b=i;return b;}
  const bigC=mainC(false),bigV=mainC(true);
  // plán z dat mise: (typ,tým,gx,gz) -> shoda s entitou podle pořadí spawnu
  const planned=[];(d.start.hero?[['hero',0,d.start.hero[0],d.start.hero[1]]]:[]).concat(d.start.units||[]).forEach(u=>planned.push(u));
  function rec(e,pl,tag){
    const veh=!!e.def.veh,i=Math.floor((e.x+HALF)/CS),j=Math.floor((e.z+HALF)/CS),k=j*NC+i;
    const L=veh?LV:LC,W=veh?walkV:walkC,comp=(i>=0&&j>=0&&i<NC&&j<NC)?L.L[k]:0;
    const o={id:e.id,type:e.type,team:e.team,mk:e.mk||'',x:e.x,z:e.z,veh:veh,air:!!e.def.air,tag:tag,
      cell:[i,j],navf:NAVF[k],nav:NAV[k],walk:W(i,j),comp:comp,csize:L.sz[comp]||0,main:comp===(veh?bigV:bigC),
      goalComp:comp!==0&&comp===(veh?gV:gC)};
    if(pl){const px=misLX(pl[2],pl[3]),pz=misLZ(pl[2],pl[3]);o.px=px;o.pz=pz;o.shift=Math.hypot(e.x-px,e.z-pz);
      const pi=Math.floor((px+HALF)/CS),pj=Math.floor((pz+HALF)/CS);o.pnavf=(pi>=0&&pj>=0&&pi<NC&&pj<NC)?NAVF[pj*NC+pi]:-1;o.pwalk=walkC(pi,pj);
      o.clamped=Math.abs(px)>HALF-40||Math.abs(pz)>HALF-40;}
    // vzdálenost k nejbližší buňce hlavní oblasti cíle (m) a co by dnes vrátil findFree
    {const gc=veh?gV:gC;let best=1e9;const R0=60;for(let dj=-R0;dj<=R0;dj++)for(let di=-R0;di<=R0;di++){const ii=i+di,jj=j+dj;if(ii<0||jj<0||ii>=NC||jj>=NC)continue;if(L.L[jj*NC+ii]===gc){const dd=Math.hypot(di,dj)*CS;if(dd<best)best=dd;}}
      o.nmain=best>=1e9?-1:best;
      if(!e.def.air){const q=findFree(e.x,e.z,(e.def.r||3)+1,80);o.ffd=Math.hypot(q[0]-e.x,q[1]-e.z);o.ffok=areaFree(q[0],q[1],(e.def.r||3)+1);}}
    return o;}
  // přiřazení entit k plánu: nejbližší entita stejného typu a týmu, každá jen jednou
  const ents=g.ents.filter(e=>!e.dead&&!e.b&&e.team<2),used=new Set(),R=[];
  planned.forEach(u=>{const px=misLX(u[2],u[3]),pz=misLZ(u[2],u[3]);let best=null,bd=1e18;
    ents.forEach(e=>{if(used.has(e.id)||e.type!==u[0]||e.team!==u[1])return;const dd=Math.hypot(e.x-px,e.z-pz);if(dd<bd){bd=dd;best=e;}});
    if(best){used.add(best.id);R.push(rec(best,u,'start'));}});
  ents.forEach(e=>{if(!used.has(e.id))R.push(rec(e,null,'start-extra'));});
  const seen=new Set(g.ents.map(e=>e.id));
  const x0={};R.forEach(r=>{x0[r.id]=[r.x,r.z];});
  // povel move k cíli (naši přes issueCmd, nepřítel přímo přes execCmd týmu 1)
  const ids0=R.filter(r=>!r.air).map(r=>r.id);
  const mine=ids0.filter(id=>R.find(r=>r.id===id).team===0),foe=ids0.filter(id=>R.find(r=>r.id===id).team===1);
  if(mine.length)execCmd(0,{c:'mv',ids:mine,x:goal[0],z:goal[1]});
  if(foe.length)execCmd(1,{c:'mv',ids:foe,x:goal[0],z:goal[1]});
  for(let q=0;q<600;q++)g.step(1/30,1);
  R.forEach(r=>{const e=g.ents.find(q=>q.id===r.id);if(!e||e.dead){r.dead=true;return;}
    r.moved=Math.hypot(e.x-x0[r.id][0],e.z-x0[r.id][1]);r.dg0=Math.hypot(x0[r.id][0]-goal[0],x0[r.id][1]-goal[1]);r.dg1=Math.hypot(e.x-goal[0],e.z-goal[1]);
    r.x1=e.x;r.z1=e.z;});
  // spawny po startu: sleduj nové entity do 200 s hry
  const S=[];
  if(!nospawn){for(let s=0;s<180&&g.state==='play';s++){for(let q=0;q<30;q++)g.step(1/30,1);
    g.ents.forEach(e=>{if(seen.has(e.id))return;seen.add(e.id);if(e.b||e.dead||e.team>1)return;S.push(Object.assign(rec(e,null,'spawn'),{t:Math.round(g.time)}));});}}
  return {goal:goal,gname:gname,gC:[gC,LC.sz[gC],bigC,LC.sz[bigC],LC.sz.length-1],gV:[gV,LV.sz[gV],bigV,LV.sz[bigV],LV.sz.length-1],R:R,S:S,
    win:[WOX,WOZ,HALF],pocket:{pgoalMain:gC===bigC}};}"""


def fl(f):
    return ''.join(c for b_, c in ((1, 'V'), (2, 'B'), (4, 'S'), (8, 'L')) if f & b_) or '-'


def run_mise(b, mid):
    url = BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': mid, 'auto': 1}, separators=(',', ':')))
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id===%s" % json.dumps(mid), 500)
    pg.evaluate("()=>{window.__game.paused=true}")
    r = pg.evaluate(JS, NOSPAWN)
    print('\n=== %s  cíl %s [%.0f, %.0f]  výsek %s' % (mid, r['gname'], r['goal'][0], r['goal'][1], r['win']))
    print('  oblasti pěchota: cíl=#%d (%d buněk), největší #%d (%d), celkem %d | vozidla: cíl=#%d (%d), největší #%d (%d), celkem %d' % tuple(r['gC'] + r['gV']) if False else
          '  oblasti pěchota: cíl=#%d (%d buněk), největší #%d (%d), celkem %d | vozidla: cíl=#%d (%d), největší #%d (%d), celkem %d' % (tuple(r['gC']) + tuple(r['gV'])))
    print('  %-4s %-8s %2s %-6s %9s %9s %6s %-4s %-5s %-4s %6s %-4s %7s %7s %s' % ('id', 'typ', 'tm', 'klíč', 'x', 'z', 'posun', 'navf', 'walk', 'obl', 'velik', 'cíl?', 'posun20', 'k cíli', 'poznámka'))
    stuck = []
    for u in r['R'] + r['S']:
        if u.get('air'):
            continue
        bad = (not u['goalComp']) or (not u['walk'])
        note = []
        if not u['walk']:
            note.append('NEPRUCHODNA BUNKA')
        if not u['goalComp']:
            note.append('JINA OBLAST NEZ CIL')
        if not u['main'] and u['goalComp']:
            note.append('(cíl sám v kapse)')
        if u.get('pnavf', 0) > 0 and u.get('pnavf', 0) & 3:
            note.append('plán v %s' % fl(u['pnavf']))
        if u.get('clamped'):
            note.append('plán mimo výsek')
        if u.get('shift', 0) > 30:
            note.append('findFree %.0f m' % u['shift'])
        if u.get('nmain', 0) > 0:
            note.append('do hl. oblasti %.0f m' % u['nmain'])
        if u.get('nmain') == -1:
            note.append('hl. oblast >240 m')
        if 'ffok' in u and not u['ffok']:
            note.append('findFree selže')
        mv = u.get('moved')
        if mv is not None and mv < 8 and u.get('dg0', 0) > 30:
            note.append('NEPOHNULA SE')
            bad = True
        if bad and u['team'] == 0 or bad:
            stuck.append(u)
        print('  %-4d %-8s %2d %-6s %9.0f %9.0f %6s %-4s %-5s %-4d %6d %-4s %7s %7s %s' % (
            u['id'], u['type'], u['team'], (u['mk'] or u['tag'])[:6], u['x'], u['z'], ('%.0f' % u['shift']) if 'shift' in u else '', fl(u['navf']),
            'ano' if u['walk'] else 'NE', u['comp'], u['csize'], 'ano' if u['goalComp'] else 'NE', ('%.0f' % mv) if mv is not None else ('t=%s' % u.get('t', '')),
            ('%.0f→%.0f' % (u['dg0'], u['dg1'])) if 'dg0' in u else '', ' '.join(note)))
    n0 = [u for u in r['R'] if not u.get('air')]
    s_bad = [u for u in n0 if (not u['goalComp']) or (not u['walk'])]
    s_nomv = [u for u in n0 if u.get('moved') is not None and u['moved'] < 8 and u.get('dg0', 0) > 30]
    sp = [u for u in r['S'] if not u.get('air')]
    sp_bad = [u for u in sp if (not u['goalComp']) or (not u['walk'])]
    print('  SOUHRN %s: start %d pozemních jednotek, mimo oblast cíle/neprůchozí %d (naši %d, nepřítel %d), nepohnuly se %d | spawny %d, v kapse %d' % (
        mid, len(n0), len(s_bad), sum(1 for u in s_bad if u['team'] == 0), sum(1 for u in s_bad if u['team'] == 1), len(s_nomv), len(sp), len(sp_bad)))
    sys.stdout.flush()
    # snímky: nejvýš 3 uvízlé jednotky
    for k, u in enumerate((s_bad + [x for x in s_nomv if x not in s_bad])[:3]):
        pg.evaluate("""(u)=>{const g=window.__game;g.paused=true;g.cam.x=u.x1===undefined?u.x:u.x1;g.cam.z=(u.z1===undefined?u.z:u.z1)+20;g.cam.dist=90;}""", u)
        pg.wait_for_timeout(1200)
        pg.screenshot(path=os.path.join(OUT, '%s_%d_%s.png' % (mid, k, u['type'])))
    ctx.close()
    return {'id': mid, 'n': len(n0), 'bad': len(s_bad), 'nomv': len(s_nomv), 'sp': len(sp), 'spbad': len(sp_bad), 'goalMain': r['pocket']['pgoalMain']}


TRACE = r"""()=>{
  const g=window.__game,d=g.mis.d;
  const goals=['vez','t1','t2','ranv'].map(id=>{const o=d.obj.find(q=>q.id===id);return {id:id,x:misLX(o.x,o.z),z:misLZ(o.x,o.z),r:o.r};});
  const fl=(x,z)=>{const c=navCell(x,z);return c<0?-1:NAVF[c];};
  // statistika příznaků mřížky v obdélníku letiště (od startu k poslednímu cíli + 150 m)
  const xs=goals.map(q=>q.x).concat([g.ents.find(e=>e.team===0&&!e.b).x]),zs=goals.map(q=>q.z).concat([g.ents.find(e=>e.team===0&&!e.b).z]);
  const x0=Math.min.apply(0,xs)-150,x1=Math.max.apply(0,xs)+150,z0=Math.min.apply(0,zs)-150,z1=Math.max.apply(0,zs)+150;
  const st={V:0,B:0,S:0,L:0,free:0,blockedNAV:0,total:0,cost:{}};
  for(let z=z0;z<z1;z+=CS)for(let x=x0;x<x1;x+=CS){const c=navCell(x,z);if(c<0)continue;const f=NAVF[c];st.total++;if(f&1)st.V++;if(f&2)st.B++;if(f&4)st.S++;if(f&8)st.L++;if(!f)st.free++;if(!NAV[c])st.blockedNAV++;st.cost[NAV[c]]=(st.cost[NAV[c]]||0)+1;}
  // oblast: dosažitelnost cílů pro pěchotu
  const goalInfo=goals.map(q=>{const i=Math.floor((q.x+HALF)/CS),j=Math.floor((q.z+HALF)/CS);return {id:q.id,x:Math.round(q.x),z:Math.round(q.z),navf:NAVF[j*NC+i],walk:walkC(i,j),near:nearestFree(i,j,30,walkC)};});
  const mine=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&e.type==='soldier');const u=mine[0];
  const N0=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).length;
  const T=[];let gi=0,reached=[],t0=g.tickNo,ids=mine.map(e=>e.id);
  const ally=()=>g.ents.filter(e=>!e.dead&&e.team===0&&!e.b);
  function sample(tag){const e=g.ents.find(q=>q.id===u.id);const o={t:Math.round(g.time),gi:gi,own:ally().length};
    if(!e||e.dead){o.dead=true;o.hp=e&&e.hp;}else{o.x=Math.round(e.x);o.z=Math.round(e.z);o.hp=Math.round(e.hp);o.f=fl(e.x,e.z);o.w=walkC(Math.floor((e.x+HALF)/CS),Math.floor((e.z+HALF)/CS));o.y=e.y!==undefined?Math.round(e.y*10)/10:null;o.h=Math.round(H(e.x,e.z)*10)/10;o.dg=Math.round(Math.hypot(e.x-goals[gi].x,e.z-goals[gi].z));o.ord=e.order&&e.order.type;o.path=e.path?e.path.length:0;}
    return o;}
  const send=()=>{const q=goals[gi];execCmd(0,{c:'mv',ids:ids,x:q.x,z:q.z});};
  send();let stuckT=0,last=null;
  for(let s=0;s<240&&gi<goals.length;s++){for(let q=0;q<30;q++)g.step(1/30,1);
    const o=sample();T.push(o);
    if(o.dead)break;
    if(o.dg<goals[gi].r*0.6||s-stuckT>60){if(o.dg<goals[gi].r*0.6)reached.push(goals[gi].id);gi++;stuckT=s;if(gi<goals.length)send();}}
  return {goals:goalInfo,st:st,T:T,reached:reached,N0:N0,N1:ally().length,hasPath:typeof u.path,
    ex:{keys:Object.keys(u).slice(0,60)}};}"""


def trace(b, mid):
    url = BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': mid, 'auto': 1}, separators=(',', ':')))
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id===%s" % json.dumps(mid), 500)
    pg.evaluate("()=>{window.__game.paused=true}")
    r = pg.evaluate(TRACE)
    print('\n--- TRASA %s: příznaky buněk v obdélníku letiště %s' % (mid, {k: v for k, v in r['st'].items()}))
    print('  cíle:', r['goals'])
    print('  naši pozemní na začátku %d, na konci %d, dosaženo: %s' % (r['N0'], r['N1'], r['reached']))
    for o in r['T']:
        print('   ', o)
    sys.stdout.flush()
    # snímky
    for k, o in enumerate(r['T'][::max(1, len(r['T']) // 4)][:5]):
        if 'x' not in o:
            continue
        pg.evaluate("(o)=>{const g=window.__game;g.cam.x=o.x;g.cam.z=o.z+20;g.cam.dist=160;}", o)
        pg.wait_for_timeout(1000)
        pg.screenshot(path=os.path.join(OUT, 'ruzyne_trasa_%d.png' % k))
    ctx.close()


NAVJS = r"""(zid)=>{
  const Z=zonById(zid),cx=Z.x,cz=Z.z,HW=500,x0=cx-HW,z0=cz-HW;
  const out={zone:[Math.round(cx),Math.round(cz)],CS:CS,NC:NC,HALF:HALF};
  // 1) skutečná mřížka hry v okně 1x1 km
  let n=0,w=0,wv=0,fl={V:0,B:0,S:0,L:0,free:0};
  for(let z=z0;z<z0+2*HW;z+=CS)for(let x=x0;x<x0+2*HW;x+=CS){const c=navCell(x,z);if(c<0)continue;n++;const f=NAVF[c];if(walkC(Math.floor((x+HALF)/CS),Math.floor((z+HALF)/CS)))w++;if(walkV(Math.floor((x+HALF)/CS),Math.floor((z+HALF)/CS)))wv++;
    if(f&1)fl.V++;if(f&2)fl.B++;if(f&4)fl.S++;if(f&8)fl.L++;if(!f)fl.free++;}
  out.game={cells:n,walkC:w/n,walkV:wv/n,flags:fl};
  // 2) silnice v okně: vzorky po 3 m, kolik je průchozích (pěchota) a čím jsou zablokované
  const roads=MAPD.r.filter(r=>r[1]!==2&&r[0]<=3).map(r=>({cls:r[0],p:pts(r[2],1)}));
  const samp=[];
  roads.forEach(r=>{for(let i=0;i+1<r.p.length;i++){const a=r.p[i],b=r.p[i+1],L=Math.hypot(b[0]-a[0],b[1]-a[1]),m=Math.max(1,Math.floor(L/3));
    for(let k=0;k<m;k++){const x=a[0]+(b[0]-a[0])*k/m,z=a[1]+(b[1]-a[1])*k/m;if(x>x0&&x<x0+2*HW&&z>z0&&z<z0+2*HW)samp.push([x,z,r.cls]);}}});
  const bycls={};samp.forEach(q=>{const c=navCell(q[0],q[1]);const f=NAVF[c];const o=bycls[q[2]]||(bycls[q[2]]={n:0,walk:0,bld:0,veh:0});o.n++;if(walkC(Math.floor((q[0]+HALF)/CS),Math.floor((q[1]+HALF)/CS)))o.walk++;if(f&2)o.bld++;if(walkableV(q[0],q[1]))o.veh++;});
  out.roads=bycls;out.nroadsamp=samp.length;
  // 3) varianty rastru jen pro okno: cs (m), silnice přes budovy
  function rast(cs,over,thrG,inset){
    const N=Math.round(2*HW/cs),c=document.createElement('canvas');c.width=c.height=N;const g=c.getContext('2d');const sc=N/(2*HW);
    g.setTransform(sc,0,0,sc,-x0*sc,-z0*sc);g.fillStyle='#000';g.fillRect(x0,z0,2*HW,2*HW);
    const ring=(p,col)=>{g.beginPath();p.forEach((q,i)=>{i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.closePath();g.fillStyle=col;g.fill();};
    function roadsD(){g.lineCap='round';g.lineJoin='round';MAPD.r.forEach(r=>{if(r[1]===2)return;const cls=r[0];if(cls>=4&&!r[1])return;if(cls===6)return;const p=pts(r[2],1);g.beginPath();p.forEach((q,i)=>{i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.strokeStyle='rgb(0,0,255)';g.lineWidth=Math.max(RW[cls],5);g.stroke();});}
    function bldD(){MAPD.b.forEach(b=>{if(b[0]===3&&b[1]<2)return;if(b[4]&&b[4].length){pathR(g,[pts(b[2],.5)].concat(b[4].map(h=>pts(h,.5))));g.fillStyle='rgb(0,255,0)';g.fill('evenodd');return;}ring(pts(b[2],.5),'rgb(0,255,0)');
      if(inset){g.lineWidth=inset*2;g.strokeStyle='rgb(0,0,0)';g.stroke();}});}
    if(over){bldD();roadsD();}else{roadsD();bldD();}
    const d=g.getImageData(0,0,N,N).data,W=new Uint8Array(N*N);
    for(let k=0;k<N*N;k++){const R=d[k*4],G=d[k*4+1],B=d[k*4+2];W[k]=((G>thrG)||(R>170&&!(B>120)))?0:1;}
    // komponenty
    const L=new Int32Array(N*N),sz=[0],st=new Int32Array(N*N);let nc=0;
    for(let k0=0;k0<N*N;k0++){if(!W[k0]||L[k0])continue;nc++;let sp=0,cnt=0;st[sp++]=k0;L[k0]=nc;while(sp){const q=st[--sp];cnt++;const qi=q%N,qj=(q-qi)/N;
      if(qi>0&&W[q-1]&&!L[q-1]){L[q-1]=nc;st[sp++]=q-1;}if(qi<N-1&&W[q+1]&&!L[q+1]){L[q+1]=nc;st[sp++]=q+1;}if(qj>0&&W[q-N]&&!L[q-N]){L[q-N]=nc;st[sp++]=q-N;}if(qj<N-1&&W[q+N]&&!L[q+N]){L[q+N]=nc;st[sp++]=q+N;}}sz.push(cnt);}
    let big=1;for(let i=1;i<sz.length;i++)if(sz[i]>sz[big])big=i;
    let tot=0;W.forEach(v=>tot+=v);
    // silnice: podíl vzorků v průchozí buňce a v hlavní oblasti
    let rw=0,rm=0;samp.forEach(q=>{const i=Math.floor((q[0]-x0)/cs),j=Math.floor((q[1]-z0)/cs);if(i<0||j<0||i>=N||j>=N)return;const k=j*N+i;if(W[k]){rw++;if(L[k]===big)rm++;}});
    return {cs:cs,over:over,thr:thrG,inset:inset||0,walk:tot/(N*N),comps:nc,main:sz[big]/tot,roadWalk:rw/samp.length,roadMain:rm/samp.length,W:W,N:N,L:L,big:big};}
  const V=[rast(4,false,110),rast(4,true,110),rast(2,false,110),rast(2,true,110),rast(2,false,110,0.7),rast(2,false,200,0)];
  out.var=V.map(v=>({cs:v.cs,roadsOverBuildings:v.over,thrG:v.thr,inset:v.inset,walk:+v.walk.toFixed(3),comps:v.comps,mainShareOfWalk:+v.main.toFixed(3),roadSamplesWalk:+v.roadWalk.toFixed(3),roadSamplesInMain:+v.roadMain.toFixed(3)}));
  // 4) A* v hře: 40 párů náhodných bodů silnic (deterministicky), podíl nalezených cest
  let seed=7;const rnd=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296;};
  const sc2=samp.filter(q=>q[2]<=3);let ok=0,tot2=0,exps=0,failed=[];
  for(let k=0;k<40&&sc2.length>1;k++){const a=sc2[Math.floor(rnd()*sc2.length)],b=sc2[Math.floor(rnd()*sc2.length)];if(Math.hypot(a[0]-b[0],a[1]-b[1])<200)continue;
    const r=findPath(a[0],a[1],b[0],b[1],false,200000);tot2++;if(r&&r.found)ok++;else failed.push([Math.round(a[0]),Math.round(a[1]),Math.round(b[0]),Math.round(b[1]),!!(r&&r.capped)]);}
  out.astar={pairs:tot2,found:ok,failed:failed.slice(0,6)};
  // 5) ranveje (areas runway)
  const rw=MAPD.a.filter(a=>a[0]==='runway');out.runways=rw.length;
  if(rw.length){let nn=0,ww=0,cs={};const cv=document.createElement('canvas');}
  // 6) obrázek: pěchotní mřížka hry, budovy (obrysy), silnice
  const S=4,cv=document.createElement('canvas');cv.width=cv.height=2*HW*S/ CS*CS/ 1;cv.width=cv.height=1000;const g=cv.getContext('2d');
  g.fillStyle='#222';g.fillRect(0,0,1000,1000);
  const px=1000/(2*HW);
  for(let z=z0;z<z0+2*HW;z+=CS)for(let x=x0;x<x0+2*HW;x+=CS){const i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS);g.fillStyle=walkC(i,j)?'rgba(40,200,60,.75)':'rgba(220,40,40,.8)';g.fillRect((x-x0)*px,(z-z0)*px,CS*px,CS*px);}
  g.setTransform(px,0,0,px,-x0*px,-z0*px);g.strokeStyle='#000';g.lineWidth=.6;
  MAPD.b.forEach(b=>{const p=pts(b[2],.5);g.beginPath();p.forEach((q,i)=>{i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.closePath();g.stroke();});
  g.strokeStyle='rgba(60,120,255,.9)';g.lineWidth=1;roads.forEach(r=>{g.beginPath();r.p.forEach((q,i)=>{i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.stroke();});
  out.png=cv.toDataURL('image/png');
  return out;}"""


def navdiag(b, mid, zid, name):
    url = BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': mid, 'auto': 1}, separators=(',', ':')))
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id===%s" % json.dumps(mid), 500)
    pg.evaluate("()=>{window.__game.paused=true}")
    r = pg.evaluate(NAVJS, zid)
    png = r.pop('png')
    import base64
    open(os.path.join(OUT, name), 'wb').write(base64.b64decode(png.split(',', 1)[1]))
    print('\n--- NAVIGACE okolí zóny %s (okno 1x1 km)' % zid)
    for k, v in r.items():
        if k == 'var':
            for q in v:
                print('   var', q)
        else:
            print('  ', k, v)
    sys.stdout.flush()
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        if '--nav' in sys.argv:
            for args in (('b2_staromak', 'staromestske_namesti', 'nav_centrum.png'), ('b2_ruzyne', 'ruzyne', 'nav_ruzyne.png')):
                if ONLY and args[0] != ONLY:
                    continue
                for pokus in range(4):   # kontejner sdílí paměť s jinými testy: pád stránky (OOM) se zkusí znovu
                    try:
                        navdiag(b, *args)
                        break
                    except Exception as e:  # noqa: BLE001
                        print('pokus %d selhal: %s' % (pokus + 1, str(e)[:80]))
                        time.sleep(40)
            b.close()
            return
        res = []
        for mid in ([ONLY] if ONLY else (sys.argv[sys.argv.index('--ids') + 1].split(',') if '--ids' in sys.argv else IDS)):
            try:
                res.append(run_mise(b, mid))
                if mid == 'b2_ruzyne':
                    trace(b, mid)
            except Exception as e:  # noqa: BLE001
                print('CHYBA %s: %s' % (mid, e))
        print('\n=== PŘEHLED')
        for r in res:
            print('  %-12s jednotek %3d, v kapse/neprůchozí %3d, nepohnuly se %3d, spawnů %3d (v kapse %d), cíl v hlavní oblasti: %s' % (r['id'], r['n'], r['bad'], r['nomv'], r['sp'], r['spbad'], r['goalMain']))
        if errs:
            print('chyby stránky:', errs[:5])
        b.close()


def main():
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)


if __name__ == '__main__':
    main()
