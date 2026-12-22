"""Beta2: průchodnost navigace (souvislé oblasti, spawny, povely do nedosažitelných míst, vozidla v centru, Ruzyně).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_pruchod.py [--only a|b|c|d|e] [--ids b2_staromak,d_krc]

(a) mise act 8 (mise-b2.js), Dějství IV (mise-4.js) a Dějství V (mise-5.js): po startu a po spawnech (do 200 s) je každá pozemní jednotka týmu 0 a 1
    na průchozí buňce v platné souvislé oblasti (navRegOk: největší nebo aspoň NREG_BIG buněk), ne v budově ani ve dvoře.
(b) b2_staromak: všechny naše jednotky (i tanky) dojdou do zóny staromestske_namesti (nepřítel odstraněn), měří se čas.
(c) 30 dvojic bodů na ulicích Starého Města (seedované): pěchota 100 % dojde, tanky (ulice s vozidlovou mřížkou, >= 8 m) >= 90 %.
(d) povel do budovy a do dvora (kapsa) -> jednotka dojde k nejbližšímu dosažitelnému bodu.
(e) b2_ruzyne: jednotky dojdou k věži, T1, T2 a na ranvej, žádná nezmizí (nepřítel odstraněn).
Snímky: tests/out/pruchod/.
"""
import os, sys, json, time, base64
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'pruchod')
os.makedirs(OUT, exist_ok=True)
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
IDS = sys.argv[sys.argv.index('--ids') + 1].split(',') if '--ids' in sys.argv else None
SEED_JS = ("(()=>{let a=%d>>>0;Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)
errs, fails = [], []


def check(ok, text):
    print(('  OK   ' if ok else '  CHYBA ') + text)
    sys.stdout.flush()
    if not ok:
        fails.append(text)


def page(b, mid):
    url = BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': mid, 'auto': 1}, separators=(',', ':')))
    for pokus in range(3):   # kontejner má malé /dev/shm: pád stránky se zkusí znovu
        ctx = b.new_context(viewport={'width': 1280, 'height': 800})
        pg = ctx.new_page()
        pg.set_default_timeout(300000)
        pg.add_init_script(SEED_JS + 'window.__simSeed=%d;' % smoke.SEED)
        pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}")
        pg.route(BASE + '**', smoke.serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        try:
            pg.goto(url)
            wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id===%s" % json.dumps(mid), 500)
            pg.evaluate("()=>{window.__game.paused=true}")
            return ctx, pg
        except Exception as e:  # noqa: BLE001
            print('  pokus %d o načtení %s selhal: %s' % (pokus + 1, mid, str(e)[:100]))
            ctx.close()
            time.sleep(20)
    raise RuntimeError('stránka %s se nenačetla' % mid)


def shot(pg, name, x, z, dist=160):
    pg.evaluate("(a)=>{const g=window.__game;g.cam.x=a[0];g.cam.z=a[1]+20;g.cam.dist=a[2];}", [x, z, dist])
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(OUT, name))


# společné pomocné funkce v prohlížeči
HELP = r"""
window.__pc=function(e){const veh=!!e.def.veh,c=navCell(e.x,e.z),i=Math.floor((e.x+HALF)/CS),j=Math.floor((e.z+HALF)/CS);
  return {id:e.id,type:e.type,team:e.team,mk:e.mk||'',x:Math.round(e.x),z:Math.round(e.z),walk:walkC(i,j),reg:c>=0?NREG[c]:0,size:c>=0?NREGS[NREG[c]]||0:0,ok:walkC(i,j)&&navRegOk(c,false),veh:veh,
    vok:!veh||(NAVV[c]>0&&navRegOk(c,true))};};
window.__clear=function(t){misClear(t);};
window.__run=function(n){const g=window.__game;for(let q=0;q<n&&g.state==='play';q++)g.step(1/30,1);};
"""

A_JS = r"""()=>{
  const g=window.__game,seen=new Set(),R=[],S=[];
  g.ents.forEach(e=>{seen.add(e.id);if(e.dead||e.b||e.def.air||e.team>1)return;R.push(window.__pc(e));});
  for(let s=0;s<200&&g.state==='play';s++){window.__run(30);
    g.ents.forEach(e=>{if(seen.has(e.id))return;seen.add(e.id);if(e.dead||e.b||e.def.air||e.team>1)return;const o=window.__pc(e);o.t=Math.round(g.time);S.push(o);});}
  // všechny spawny ze spouštěčů mise (i ty, které čekají na splněné úkoly): misSpawn na zkoušku, pak pryč
  const T=[];if(g.state==='play')(g.mis.d.trig||[]).forEach(tr=>(tr.do||[]).forEach(a=>{if(a.a!=='spawn')return;(a.units||[]).forEach(u=>{
    if(!DEF[u[0]]||DEF[u[0]].air||DEF[u[0]].b||u[1]>1)return;const e=misSpawn(u[0],u[1],u[2],u[3]);if(!e)return;const o=window.__pc(e);o.trig=tr.id;T.push(o);
    scene.remove(e.mesh);ugFree(e.mesh);e.dead=true;});}));
  g.ents.splice(0,g.ents.length,...g.ents.filter(e=>!e.dead));sgReset();
  S.push(...T);
  return {R:R,S:S,nT:T.length,regions:NREGS.length-1,main:NREGS[NREGM],big:NREGS.filter(n=>n>=NREG_BIG).length};}"""


def part_a(b, ids):
    print('\n=== (a) spawny v platných oblastech')
    tot = [0, 0]
    for mid in ids:
        ctx, pg = page(b, mid)
        pg.evaluate(HELP)
        r = pg.evaluate(A_JS)
        bad = [u for u in r['R'] + r['S'] if not u['ok'] or not u['vok']]
        tot[0] += len(r['R']) + len(r['S'])
        tot[1] += len(bad)
        check(not bad, '%-12s start %d, spawny %d (ze spouštěčů %d), mimo platnou oblast %d (oblastí %d, hlavní %d buněk, velkých %d)%s' % (
            mid, len(r['R']), len(r['S']), r['nT'], len(bad), r['regions'], r['main'], r['big'], (' ' + str(bad[:4])) if bad else ''))
        ctx.close()
    print('  celkem pozemních jednotek %d, mimo platnou oblast %d' % tuple(tot))


B_JS = r"""()=>{
  const g=window.__game,Z=zonById('staromestske_namesti');window.__clear(1);
  const own=g.ents.filter(e=>!e.dead&&!e.b&&!e.def.air&&e.team===0),ids=own.map(e=>e.id),t0=g.time;
  execCmd(0,{c:'mv',ids:ids,x:Z.x,z:Z.z});
  const arr={};let s=0;
  for(;s<300&&g.state==='play';s++){window.__run(30);if(s%5===0){window.__clear(1);g.setWorm(1e9);}
    own.forEach(e=>{if(!arr[e.id]&&!e.dead&&zonAt(e.x,e.z)===Z.i)arr[e.id]=Math.round(g.time-t0);});
    if(own.every(e=>arr[e.id]||e.dead))break;}
  return {n:own.length,types:own.map(e=>e.type),arr:own.map(e=>arr[e.id]||-1),dead:own.filter(e=>e.dead).length,zone:[Z.x,Z.z],
    pos:own.map(e=>[Math.round(e.x),Math.round(e.z)]),state:g.state,
    info:own.filter(e=>!arr[e.id]).map(e=>({type:e.type,x:Math.round(e.x),z:Math.round(e.z),ok:window.__pc(e),order:e.order&&[e.order.type,Math.round(e.order.x),Math.round(e.order.z)],
      goal:e.goal&&[Math.round(e.goal.x),Math.round(e.goal.z)],pend:e.pending,pl:e.path&&e.path.length,pi:e.pi,found:e.path&&e.path.found,narrow:e.path&&e.path.narrow,zi:zonAt(e.x,e.z),
      ordZ:e.order?zonAt(e.order.x,e.order.z):-2,path:e.path&&e.path.map(q=>q.map(Math.round)),stuck:e.stuck,
      grid:(()=>{const L=[];const i0=Math.floor((e.x+HALF)/CS),j0=Math.floor((e.z+HALF)/CS);for(let j=j0-6;j<=j0+6;j++){let row='';for(let i=i0-10;i<=i0+10;i++){const k=j*NC+i;row+=(i===i0&&j===j0)?'@':(NAV[k]===0?'#':(DYN[k]?'D':(NAVV[k]===1?'.':(NAVV[k]===2?',':':'))));}L.push(row);}return L;})()}))};}"""


def part_b(b):
    print('\n=== (b) b2_staromak: všichni do zóny Staroměstského náměstí')
    ctx, pg = page(b, 'b2_staromak')
    pg.evaluate(HELP)
    r = pg.evaluate(B_JS)
    late = [(t, a) for t, a in zip(r['types'], r['arr']) if a < 0]
    print('  časy dojezdu (s):', list(zip(r['types'], r['arr'])))
    for q in r['info']:
        g = q.pop('grid', [])
        print('   nedošla:', q)
        for row in g:
            print('      ' + row)
    check(not late and r['dead'] == 0, 'b2_staromak: do zóny došlo %d/%d jednotek, nejpomalejší %s s (tanky %s), mrtvých %d' % (
        r['n'] - len(late), r['n'], max(r['arr']) if r['arr'] else '-', [a for t, a in zip(r['types'], r['arr']) if t == 'tank'], r['dead']))
    shot(pg, 'staromak_cil.png', r['zone'][0], r['zone'][1], 200)
    ctx.close()


C_JS = r"""(kind)=>{
  const g=window.__game,Z=zonById('staromestske_namesti');window.__clear(1);window.__clear(0);
  // body na ulicích (třídy 0–3) do 550 m od náměstí: pěchota = průchozí buňka platné oblasti, tank = vozidlová buňka (volné okolí 3×3 = ulice >= 8–12 m)
  const P=[];MAPD.r.forEach(r=>{if(r[1]===2||r[0]>3)return;const p=pts(r[2],1);for(let i=0;i+1<p.length;i++){const a=p[i],b2=p[i+1],L=Math.hypot(b2[0]-a[0],b2[1]-a[1]),m=Math.max(1,Math.floor(L/12));
    for(let k=0;k<m;k++){const x=a[0]+(b2[0]-a[0])*k/m,z=a[1]+(b2[1]-a[1])*k/m;if(Math.hypot(x-Z.x,z-Z.z)>550)continue;const c=navCell(x,z);if(c<0)continue;
      if(kind==='tank'?(NAVV[c]===1&&navRegOk(c,true)&&r[0]<=2):(walkable(x,z)&&navRegOk(c,false)))P.push([x,z]);}}});
  let seed=12345;const rnd=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296;};
  const pairs=[];for(let t=0;t<5000&&pairs.length<30;t++){const a=P[Math.floor(rnd()*P.length)],b2=P[Math.floor(rnd()*P.length)],d=Math.hypot(a[0]-b2[0],a[1]-b2[1]);if(d>=150&&d<=700)pairs.push([a,b2]);}
  const res=[],B=kind==='tank'?6:10;let nDead=0;window.__DBGS=[];g.setWorm(1e9);
  for(let q0=0;q0<pairs.length;q0+=B){
    const U=[];for(let q=q0;q<Math.min(pairs.length,q0+B);q++){const a=pairs[q][0],e=g.spawn(kind,0,a[0],a[1]);U.push([e,pairs[q]]);}
    U.forEach(u=>execCmd(0,{c:'mv',ids:[u[0].id],x:u[1][1][0],z:u[1][1][1]}));
    const arr=U.map(()=>-1),t0=g.time;
    for(let s=0;s<240&&g.state==='play';s++){window.__run(30);if(s%5===0){window.__clear(1);g.setWorm(1e9);}U.forEach((u,k)=>{if(arr[k]<0&&Math.hypot(u[0].x-u[1][1][0],u[0].z-u[1][1][1])<8)arr[k]=Math.round(g.time-t0);});if(arr.every(a=>a>=0))break;}
    U.forEach((u,k)=>{const e=u[0];if(e.dead)nDead++;res.push({a:u[1][0].map(Math.round),b:u[1][1].map(Math.round),t:arr[k],end:[Math.round(e.x),Math.round(e.z)],d:Math.round(Math.hypot(e.x-u[1][1][0],e.z-u[1][1][1])),narrow:!!(e.path&&e.path.narrow),o:e.order&&[e.order.type,Math.round(e.order.x),Math.round(e.order.z)],pend:e.pending,pl:e.path&&e.path.length,pi:e.pi,found:e.path&&e.path.found,goal:e.goal&&[Math.round(e.goal.x),Math.round(e.goal.z)],dead:e.dead,tg:e.target&&e.target.type,pq:e.pq});});
    window.__clear(0);}
  const dbg=window.__DBGS.filter(q=>q[0]==='giveup');window.__DBGS=null;
  return {pts:P.length,res:res,dead:nDead,giveup:dbg.length,gv:dbg.slice(0,6)};}"""


def part_c(b):
    print('\n=== (c) dvojice bodů na ulicích Starého Města')
    ctx, pg = page(b, 'b2_staromak')
    pg.evaluate(HELP)
    for kind, need in (('soldier', 1.0), ('tank', 0.9)):
        r = pg.evaluate(C_JS, kind)
        ok = [x for x in r['res'] if x['t'] >= 0]
        n = len(r['res'])
        ts = sorted(x['t'] for x in ok)
        check(n >= 25 and len(ok) >= need * n, '%-7s: %d/%d došlo (%.0f %%), medián %s s, max %s s, bodů ulic %d%s' % (
            kind, len(ok), n, 100.0 * len(ok) / max(1, n), ts[len(ts) // 2] if ts else '-', ts[-1] if ts else '-', r['pts'],
            ('  nedošly: ' + str([x for x in r['res'] if x['t'] < 0][:4])) if len(ok) < n else ''))
        print('    vzdané cesty (zaseknutí): %d %s, padlých %d' % (r['giveup'], r['gv'], r['dead']))
    # mapa mřížky po opravě (pěchota zelená, vozidla světlejší, kapsy žlutě)
    png = pg.evaluate(r"""()=>{const Z=zonById('staromestske_namesti'),HW=500,x0=Z.x-HW,z0=Z.z-HW,cv=document.createElement('canvas');cv.width=cv.height=1000;const g=cv.getContext('2d'),px=1000/(2*HW);
      g.fillStyle='#222';g.fillRect(0,0,1000,1000);
      for(let z=z0;z<z0+2*HW;z+=CS)for(let x=x0;x<x0+2*HW;x+=CS){const c=navCell(x,z);if(c<0)continue;let col='rgba(200,40,40,.85)';
        if(NAV[c]>0)col=navRegOk(c,false)?(NAVV[c]===1?'rgb(120,230,120)':(NAVV[c]===2?'rgb(60,180,80)':'rgb(30,120,50)')):'rgb(230,210,40)';g.fillStyle=col;g.fillRect((x-x0)*px,(z-z0)*px,CS*px,CS*px);}
      g.setTransform(px,0,0,px,-x0*px,-z0*px);g.strokeStyle='rgba(60,120,255,.9)';g.lineWidth=1;
      MAPD.r.forEach(r=>{if(r[0]>3)return;const p=pts(r[2],1);g.beginPath();p.forEach((q,i)=>{i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]);});g.stroke();});
      return cv.toDataURL('image/png');}""")
    open(os.path.join(OUT, 'nav_centrum_po.png'), 'wb').write(base64.b64decode(png.split(',', 1)[1]))
    ctx.close()


D_JS = r"""()=>{
  const g=window.__game,Z=zonById('staromestske_namesti');window.__clear(1);window.__clear(0);
  // start: průchozí buňka hlavní oblasti u náměstí; cíle: střed budovy a buňka malé kapsy (dvůr) do 400 m
  const st=findFree(Z.x,Z.z,3,80);let bld=null,pocket=null;
  for(let r=8;r<400&&(!bld||!pocket);r+=4)for(let a=0;a<64&&(!bld||!pocket);a++){const x=Z.x+Math.cos(a/64*6.283)*r,z=Z.z+Math.sin(a/64*6.283)*r,c=navCell(x,z);if(c<0)continue;
    if(!bld&&(NAVF[c]&2)&&NAV[c]===0&&r>60)bld=[x,z];
    if(!pocket&&NAV[c]>0&&!navRegOk(c,false)&&NREGS[NREG[c]]>4)pocket=[x,z];}
  const out={};
  [['budova',bld],['dvur',pocket]].forEach(T=>{if(!T[1]){out[T[0]]=null;return;}
    const e=g.spawn('soldier',0,st[0],st[1]),lab=navRegOf(e.x,e.z),nr=navReach(T[1][0],T[1][1],lab,null);
    execCmd(0,{c:'mv',ids:[e.id],x:T[1][0],z:T[1][1]});let t=-1;const t0=g.time;
    for(let s=0;s<180&&g.state==='play';s++){window.__run(30);if(Math.hypot(e.x-nr[0],e.z-nr[1])<6){t=Math.round(g.time-t0);break;}}
    out[T[0]]={cil:T[1].map(Math.round),nejbl:nr.slice(0,2).map(Math.round),dCil:Math.round(Math.hypot(nr[0]-T[1][0],nr[1]-T[1][1])),t:t,end:[Math.round(e.x),Math.round(e.z)],dEnd:Math.round(Math.hypot(e.x-nr[0],e.z-nr[1]))};
    window.__clear(0);});
  return out;}"""


def part_d(b):
    print('\n=== (d) povel do budovy a do dvora')
    ctx, pg = page(b, 'b2_staromak')
    pg.evaluate(HELP)
    r = pg.evaluate(D_JS)
    for k, v in r.items():
        check(bool(v) and v['t'] >= 0, 'povel do %s: %s' % (k, v))
    ctx.close()


E_JS = r"""()=>{
  const g=window.__game,d=g.mis.d;window.__clear(1);
  const goals=['vez','t1','t2','ranv'].map(id=>{const o=d.obj.find(q=>q.id===id);return {id:id,x:misLX(o.x,o.z),z:misLZ(o.x,o.z),r:o.r};});
  const own=g.ents.filter(e=>!e.dead&&!e.b&&!e.def.air&&e.team===0),ids=own.map(e=>e.id),N0=own.length,res=[];
  goals.forEach(q=>{execCmd(0,{c:'mv',ids:ids,x:q.x,z:q.z});const t0=g.time;let t=-1,inn=0;
    for(let s=0;s<(q.id==='ranv'?500:200)&&g.state==='play';s++){window.__run(30);if(s%5===0){window.__clear(1);g.setWorm(1e9);}
      inn=own.filter(e=>!e.dead&&Math.hypot(e.x-q.x,e.z-q.z)<q.r).length;if(inn>=Math.ceil(N0*.8)){t=Math.round(g.time-t0);break;}}
    res.push({id:q.id,r:q.r,t:t,inside:inn,cnav:NAVF[navCell(q.x,q.z)]});});
  const alive=own.filter(e=>!e.dead&&g.ents.indexOf(e)>=0).length;
  return {N0:N0,alive:alive,res:res,last:own.map(e=>[Math.round(e.x),Math.round(e.z)])};}"""


def part_e(b):
    print('\n=== (e) b2_ruzyne: věž, T1, T2, ranvej')
    ctx, pg = page(b, 'b2_ruzyne')
    pg.evaluate(HELP)
    r = pg.evaluate(E_JS)
    for q in r['res']:
        check(q['t'] >= 0, 'Ruzyně %s (r %d m, buňka cíle %s): 80 %% jednotek v kruhu za %s s (%d)' % (q['id'], q['r'], q['cnav'], q['t'], q['inside']))
    check(r['alive'] == r['N0'], 'Ruzyně: bez nepřítele žádná jednotka nezmizela (%d/%d)' % (r['alive'], r['N0']))
    if r['last']:
        shot(pg, 'ruzyne_ranvej.png', r['last'][0][0], r['last'][0][1], 220)
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=(os.environ.get('CHROME_ARGS', '').split() or []) + ['--disable-dev-shm-usage'])
        ids = IDS
        if ids is None and (not ONLY or ONLY == 'a'):
            ctx, pg = page(b, 'b2_staromak')
            ids = pg.evaluate("()=>(window.PP_MISB2||[]).filter(m=>m.act===8).map(m=>m.id).concat(((window.PP_MIS||[]).find(a=>a.act===4)||{ids:[]}).ids).concat(((window.PP_MIS||[]).find(a=>a.act===5)||{ids:[]}).ids)")
            ctx.close()
        for k, fn in (('a', lambda: part_a(b, ids)), ('b', lambda: part_b(b)), ('c', lambda: part_c(b)), ('d', lambda: part_d(b)), ('e', lambda: part_e(b))):
            if ONLY and ONLY != k:
                continue
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                check(False, 'část %s spadla: %s' % (k, str(e)[:300]))
        b.close()
    if errs:
        check(False, 'chyby stránky: %s' % errs[:5])


def main():
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('\nPRŮCHOD: ' + ('OK' if not fails else 'SELHALO (%d)' % len(fails)))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
