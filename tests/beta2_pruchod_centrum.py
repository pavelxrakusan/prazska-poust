"""Beta2: průchod jednotek hustou zástavbou centra (Staré Město, Karlín a Holešovice). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_pruchod_centrum.py [--routes N] [--only stmesto] [--page index.html]

Scénáře pro každý výsek:
  1) smíšená skupina (8 pěšáků, 4 tanky, 2 sběrači, 1 transportér) dostane povel mv na cíl 600-1200 m daleko, přímka vede přes bloky domů;
  2) N dalších tras (pevné semínko), stejná skupina;
  3) zácpa: 20 jednotek najednou úzkou ulicí (vybraná cesta s nejmenším průjezdem), dorazí >= 90 %.
Měří se v simulačním čase (step po 1/30 s): příchod do 40 m od cíle (limit 3x vzdálenost / rychlost + 30 s), zasekutí
(za 10 s posun < 2 m a ještě nedorazila), střed jednotky v buňce NAVF&2 (budova), přeskok přes buňky budov mezi vzorky po 0,5 s.
Snímek nejhoršího případu: tests/out/pruchod_centrum_nejhorsi.png
"""
import os, sys, json, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

WINS = {'stmesto': [1192, -10992, 2000], 'karlin': [3300, -12000, 2000]}
W, HH = 1280, 800
OUTD = os.path.join(ROOT, 'tests', 'out')
errs = []
ok = True
rows = []
worst = {'score': -1}
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)

NROUTES = int(sys.argv[sys.argv.index('--routes') + 1]) if '--routes' in sys.argv else 6
TRACE = '--trace' in sys.argv
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


HELP = """()=>{
const g=window.__game;
let rs=12345;window.__rnd=function(){rs=(Math.imul(rs,1664525)+1013904223)>>>0;return rs/4294967296;};
window.__rseed=function(s){rs=s>>>0;};
const fv=(x,z)=>{const i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS);return walkV(i,j);};
window.__isB=function(x,z){const c=navCell(x,z);return c>=0&&(NAVF[c]&2)!==0;};
// podíl čáry A-B vedoucí přes budovy / neprůchozí buňky
function blocked(ax,az,bx,bz){const D=Math.hypot(bx-ax,bz-az),n=Math.max(2,Math.round(D/4));let k=0;
  for(let q=0;q<=n;q++){const x=ax+(bx-ax)*q/n,z=az+(bz-az)*q/n,c=navCell(x,z);if(c<0||(NAVF[c]&2)||NAV[c]===0)k++;}return k/(n+1);}
// nejmenší průjezd podél cesty (v buňkách, poloměr hledání 6) – menší = užší ulice
function clearance(x,z){const i=Math.floor((x+HALF)/CS),j=Math.floor((z+HALF)/CS);
  for(let r=1;r<=6;r++){for(let a=-r;a<=r;a++){for(const [di,dj] of [[a,-r],[a,r],[-r,a],[r,a]]){
    const k=(j+dj)*NC+(i+di);if(i+di<0||j+dj<0||i+di>=NC||j+dj>=NC||NAV[k]===0||(NAVF[k]&2))return r;}}}return 7;}
function pathInfo(a,b){const p=findPath(a[0],a[1],b[0],b[1],true,60000);if(!p||!p.found)return null;
  let L=0,cx=a[0],cz=a[1],cl=[];for(const w of p){const d=Math.hypot(w[0]-cx,w[1]-cz),n=Math.max(1,Math.round(d/4));
    for(let q=1;q<=n;q++)cl.push(clearance(cx+(w[0]-cx)*q/n,cz+(w[1]-cz)*q/n));L+=d;cx=w[0];cz=w[1];}
  cl.sort((x,y)=>x-y);return {len:L,wp:p.length,narrow:cl.filter(c=>c<=3).length/Math.max(1,cl.length),p10:cl[Math.floor(cl.length*.1)]||0};}
window.__pickRoute=function(minD,maxD,minBlk,narrow,tries){
  const R=1500;
  for(let t=0;t<tries;t++){
    const a=[(window.__rnd()*2-1)*R,(window.__rnd()*2-1)*R],ang=window.__rnd()*6.283,D=minD+window.__rnd()*(maxD-minD);
    const b=[a[0]+Math.cos(ang)*D,a[1]+Math.sin(ang)*D];
    if(Math.abs(b[0])>R||Math.abs(b[1])>R)continue;
    const fa=findFree(a[0],a[1],4,40,true),fb=findFree(b[0],b[1],4,40,true);
    if(!fv(fa[0],fa[1])||!fv(fb[0],fb[1]))continue;
    const a2=fa,b2=fb,D2=Math.hypot(a2[0]-b2[0],a2[1]-b2[1]);if(D2<minD*.9||D2>maxD*1.1)continue;
    const bl=blocked(a2[0],a2[1],b2[0],b2[1]);if(bl<minBlk)continue;
    const pi=pathInfo(a2,b2);if(!pi||pi.len>D2*2.2)continue;
    if(narrow&&pi.narrow<narrow)continue;
    return {a:a2,b:b2,d:D2,blk:bl,plen:pi.len,narrow:pi.narrow,wp:pi.wp};
  }
  return null;};
const GROUP=[['soldier',8],['tank',4],['harv',2],['apc',1]];
window.__start=function(route,groups){
  // vyčistit vše z dřívějších tras
  g.ents.slice().forEach(e=>{if(!e.b&&e.team===0&&!e.dead)g.damage(e,1e7,null);});
  const us=[];
  for(const [t,n] of groups){for(let k=0;k<n;k++){
    const veh=!!DEF[t].veh,q=findFree(route.a[0]+(window.__rnd()-.5)*30,route.a[1]+(window.__rnd()-.5)*30,DEF[t].r+1,80,veh);
    const e=g.spawn(t,0,q[0],q[1]);us.push(e);}}
  g.issueCmd({c:'mv',ids:us.map(e=>e.id),x:route.b[0],z:route.b[1]});g.flushCmds();
  window.__rt={route:route,t:0,units:us.map(e=>({e:e,type:e.type,sp:DEF[e.type].speed,lim:3*route.d/DEF[e.type].speed+30,arr:null,
    last:[e.x,e.z],chk:[e.x,e.z],chkT:0,stuck:0,stuckPos:null,inb:0,skip:0,dmin:1e9,flags:null,sx:e.x,sz:e.z}))};
  return us.length;};
function segB(ax,az,bx,bz){const D=Math.hypot(bx-ax,bz-az),n=Math.max(1,Math.ceil(D/2));let k=0;
  for(let q=1;q<n;q++){const c=navCell(ax+(bx-ax)*q/n,az+(bz-az)*q/n);if(c>=0&&(NAVF[c]&2))k++;}return k;}
window.__adv=function(ticks){
  const R=window.__rt,tg=R.route.b;
  for(let s=0;s<ticks;s+=15){
    g.setWorm(1e9);   // červ (nextWorm) by skupinu pozřel a zkreslil měření
    for(let q=0;q<15;q++){g.step(1/30,1);   // po jednom ticku: střed jednotky v buňce budovy se nesmí objevit ani na okamžik
      for(const u of R.units){if(!u.e.dead&&window.__isB(u.e.x,u.e.z))u.inb++;}}
    R.t+=0.5;
    for(const u of R.units){const e=u.e;if(e.dead){if(!u.dead){u.dead=true;u.deadT=R.t;u.deadPos=[Math.round(e.x),Math.round(e.z)];const c=navCell(e.x,e.z);u.deadF=c>=0?{nav:NAV[c],navv:NAVV[c],f:NAVF[c],h:Math.round(H(e.x,e.z)*10)/10}:null;
      u.deadNear=g.ents.filter(o=>!o.dead&&o.team!==0&&Math.hypot(o.x-e.x,o.z-e.z)<300).map(o=>o.type+'/t'+o.team+'/'+Math.round(Math.hypot(o.x-e.x,o.z-e.z))+'m').slice(0,6);}continue;}
      const d=Math.hypot(e.x-tg[0],e.z-tg[1]);u.dmin=Math.min(u.dmin,d);if(u.arr===null&&d<=40)u.arr=R.t;
      if(R.t-u.chkT>=10){const mv=Math.hypot(e.x-u.chk[0],e.z-u.chk[1]);
        if(mv<2&&d>40&&u.arr===null){   // po příchodu jednotka smí odejít (automatický boj), zasekl = ještě nedorazila
        u.stuck++;if(!u.stuckPos){u.stuckPos=[e.x,e.z];
          const c=navCell(e.x,e.z);u.flags={nav:NAV[c],navv:NAVV[c],f:NAVF[c],dyn:DYN[c],path:e.path?e.path.length:null,pi:e.pi,order:e.order&&e.order.type,goal:e.goal&&[Math.round(e.goal[0]),Math.round(e.goal[1])],t:R.t,d:Math.round(d)};}}
        u.chk=[e.x,e.z];u.chkT=R.t;}}
  }
  const open=R.units.filter(u=>!u.dead&&u.arr===null&&R.t<u.lim).length;
  return {t:R.t,open:open};};
window.__res=function(){const R=window.__rt;
  return {t:R.t,d:R.route.d,units:R.units.map(u=>({type:u.type,arr:u.arr,lim:u.lim,dead:!!u.dead,dmin:Math.round(u.dmin),stuck:u.stuck,stuckPos:u.stuckPos&&u.stuckPos.map(Math.round),
    inb:u.inb,skip:u.skip,flags:u.flags,deadT:u.deadT,deadPos:u.deadPos,deadF:u.deadF,deadNear:u.deadNear,pos:[Math.round(u.e.x),Math.round(u.e.z)]}))};};
window.__tr=function(){const R=window.__rt;return R.units.filter(u=>!u.dead&&u.arr===null).slice(0,3).map(u=>{const e=u.e;
  return [u.type,Math.round(e.x),Math.round(e.z),e.order&&e.order.type,e.path?e.path.length+'@'+e.pi:null,e.goal&&[Math.round(e.goal[0]),Math.round(e.goal[1])],e.target&&e.target.type,e.hold,Math.round(e.hp)];});};
window.__focus=function(pts){let x=0,z=0;for(const p of pts){x+=p[0];z+=p[1];}x/=pts.length;z/=pts.length;
  g.cam.x=x;g.cam.z=z;g.cam.dist=260;g.cam.top=true;g.cam.pa=false;g.cam.pitch=1.2;g.cam.pt=1.2;};
return 1;}"""


def drive(pg, route, groups, label):
    """Spustí skupinu, simuluje po 30 s dokud nejsou všechny u cíle nebo nevyprší limit; vrátí shrnutí a vypíše řádek."""
    n = pg.evaluate("([r,gr])=>window.__start(r,gr)", [route, groups])
    t0 = time.time()
    st = {'open': 1}
    simmax = 0
    while st['open'] > 0:
        st = pg.evaluate("()=>window.__adv(900)")
        if TRACE:
            print('    t=%.0f open=%d %s' % (st['t'], st['open'], pg.evaluate("()=>window.__tr()")))
        simmax = st['t']
        if time.time() - t0 > 900:
            print('  (přerušeno limitem reálného času 900 s při sim. čase %.0f s)' % simmax)
            break
    res = pg.evaluate("()=>window.__res()")
    us = res['units']
    arr = [u for u in us if u['arr'] is not None]
    stuck = [u for u in us if u['stuck'] > 0]
    inb = [u for u in us if u['inb'] > 0]
    skip = [u for u in us if u['skip'] > 0]
    late = [u for u in arr if u['arr'] > u['lim']]
    dead = [u for u in us if u['dead']]
    tmax = max([u['arr'] for u in arr] or [0])
    a, b = route['a'], route['b']
    row = dict(dead=len(dead), label=label, a=a, b=b, d=route['d'], n=len(us), arr=len(arr), late=len(late), t=tmax, stuck=len(stuck), inb=len(inb), skip=len(skip), res=res)
    rows.append(row)
    print('  %-22s (%5.0f,%5.0f)->(%5.0f,%5.0f) %4.0f m  plen %4.0f blk %2.0f%%  dorazilo %2d/%2d (pozdě %d, zničeno %d)  čas %4.0f s  zasekl %d  v budově %d  přes budovu %d'
          % (label, a[0], a[1], b[0], b[1], route['d'], route['plen'], route['blk'] * 100, len(arr), len(us), len(late), len(dead), tmax, len(stuck), len(inb), len(skip)))
    sys.stdout.flush()
    for u in us:
        if u['dead']:
            print('      %-8s ZNIČEN v %.0f s na %s, buňka %s, poblíž nepřátel: %s' % (u['type'], u['deadT'], u['deadPos'], u['deadF'], u['deadNear']))
        elif u['arr'] is None or u['stuck'] or u['inb'] or u['skip']:
            print('      %-8s %s dmin %4d m, zasekl %dx %s, v budově %d vz., přes budovu %d, konec %s, %s'
                  % (u['type'], ('dorazil %.0f s' % u['arr']) if u['arr'] is not None else 'NEDORAZIL', u['dmin'], u['stuck'], u['stuckPos'], u['inb'], u['skip'], u['pos'], u['flags']))
    score = (len(us) - len(arr)) * 3 + len(dead) + len(stuck) * 2 + len(inb) * 2 + len(skip) * 2 + len(late)
    return row, score, [u['pos'] for u in us if u['arr'] is None] or [route['b']]


def run_win(b, key, win):
    print('\n=== výsek %s %s ===' % (key, win))
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': win, 'ws': 'vlastni'})
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(600000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
    pg.evaluate("()=>{window.__game.paused=true;window.__game.HUMAN[1]=true}")
    pg.evaluate(HELP)
    pg.evaluate("s=>window.__rseed(s)", smoke.SEED + (7 if key == 'karlin' else 0))
    print('  okno: WOX/WOZ = %s' % pg.evaluate("()=>[window.__game.WOX,window.__game.WOZ]"))
    groups = [['soldier', 8], ['tank', 4], ['harv', 2], ['apc', 1]]
    local = {'score': -1}
    global worst

    def consider(row, score, focus, route):
        global worst
        if score > local['score']:
            local.update(score=score, row=row, focus=focus)
        if score > worst['score']:
            # snímek hned (stav světa je po běhu ještě platný)
            pg.evaluate("f=>window.__focus(f)", focus)
            pg.wait_for_timeout(1500)
            os.makedirs(OUTD, exist_ok=True)
            pth = os.path.join(OUTD, 'pruchod_centrum_nejhorsi.png')
            try:
                pg.screenshot(path=pth, timeout=120000)
            except Exception as ex:
                print('  (snímek selhal: %s)' % ex)
            worst = {'score': score, 'row': row, 'key': key}

    print('1) trasa skrz bloky domů')
    r1 = pg.evaluate("()=>window.__pickRoute(600,1200,0.25,0,4000)")
    check(r1 is not None, 'nalezena trasa 600-1200 m přes bloky domů')
    if r1:
        row, sc, fo = drive(pg, r1, groups, 'S1 hlavní')
        consider(row, sc, fo, r1)
    print('2) další trasy (%d)' % NROUTES)
    for k in range(NROUTES):
        r = pg.evaluate("()=>window.__pickRoute(600,1200,0.12,0,4000)")
        if not r:
            check(False, 'trasa %d: nenalezena' % (k + 2))
            continue
        row, sc, fo = drive(pg, r, groups, 'S2 trasa %d' % (k + 1))
        consider(row, sc, fo, r)
    print('3) zácpa: 20 jednotek úzkou ulicí')
    big = [['soldier', 12], ['tank', 5], ['apc', 2], ['harv', 1]]
    r3 = pg.evaluate("()=>window.__pickRoute(400,800,0.05,0.5,6000)") or pg.evaluate("()=>window.__pickRoute(400,800,0.05,0.3,6000)")
    check(r3 is not None, 'nalezena trasa úzkou ulicí (podíl úzkých míst %s)' % (r3 and round(r3['narrow'], 2)))
    if r3:
        row, sc, fo = drive(pg, r3, big, 'S3 zácpa 20')
        consider(row, sc, fo, r3)
        check(row['arr'] >= 0.9 * row['n'], 'zácpa: dorazilo %d z %d (>= 90 %%)' % (row['arr'], row['n']))
    ctx.close()


def main():
    smoke.build_test_copy()
    global ok
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            t0 = time.time()
            for k, w in WINS.items():
                if ONLY and ONLY != k:
                    continue
                run_win(b, k, w)
            print('\n  celkem %.0f s' % (time.time() - t0))
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('\nSOUHRN: trasa | dorazilo | zasekl | v budově | přes budovu')
    for r in rows:
        print('  %-14s %2d/%2d  %d  %d  %d' % (r['label'], r['arr'], r['n'], r['stuck'], r['inb'], r['skip']))
    bad = [r for r in rows if r['arr'] < r['n'] or r['dead'] or r['stuck'] or r['inb'] or r['skip'] or r['late']]
    check(not bad, 'všechny trasy bez problému (%d z %d tras s problémem)' % (len(bad), len(rows)))
    if worst['score'] > 0:
        print('nejhorší případ: %s, snímek tests/out/pruchod_centrum_nejhorsi.png' % worst['row']['label'])
    print('chyby v konzoli:', errs[:8])
    ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
