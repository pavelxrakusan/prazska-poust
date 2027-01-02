"""Beta2: fasády v13.15 (paleta podle oblasti, sokl, římsy, zvětrání, písek u paty; vector-worker wallCol/ornOf, shader fFacade v js/40). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_fasady.py [--quick] [--no-shots] [--only centrum|jih|mapa]

Kontroly:
  a) výsek centrum (Staré Město, Malá Strana, Vinohrady, Karlín) a jih (Modřany a Točná), high i low: hra běží, bez chyb v konzoli;
  b) výkon snímku (high, centrum nad Staroměstským náměstím) s fasádami v13.15 a s window.__noFacade2: draw cally nejvýš +2, trojúhelníky do +5 %;
  c) stateHash po 600 tikách stejný s fasádami i s window.__noFacade2 (jih, high, stejné semínko);
  d) paleta: v historickém jádru jsou barvy stěn jiné (pastelové) než s window.__noFacade2;
  e) snímky tests/out/fasady/<pohled>_<q>_{po,pred}.jpg („pred“ = window.__noFacade2, stav v13.14): Staroměstské nám., Celetná, Malá Strana,
     Vinohrady, Karlín, sídliště a vilová čtvrť (hledané podle dat budov v jižním výseku), Mapa Prahy nad centrem.
--quick: jen jih (a, c) bez snímků; --no-shots: bez snímků; --q high (jen vybrané kvality, ladění snímků).
"""
import os, sys, json, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'fasady')
os.makedirs(OUT, exist_ok=True)
W, HH = 1280, 760
QUICK = '--quick' in sys.argv
NO_SHOTS = '--no-shots' in sys.argv or QUICK
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
QS = tuple(sys.argv[sys.argv.index('--q') + 1].split(',')) if '--q' in sys.argv else ('high', 'low')
CENTRUM = [1700, -10700, 2000]   # světové souřadnice W2 (S-JTSK − počátek), polovina výseku
SEED = 424242
ok = True
errs = []


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg, flush=True)
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def new_page(b, q, tag, nofac):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script(smoke.GL_COUNTER_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % q)
    pg.add_init_script("window.__simSeed=%d" % SEED)
    if nofac:
        pg.add_init_script("window.__noFacade2=true")
    pg.on('pageerror', lambda e: errs.append('%s pageerror: %s' % (tag, e)))
    pg.on('console', lambda m: errs.append('%s console.error: %s' % (tag, m.text)) if m.type == 'error' else None)
    pg.route(BASE + '**', smoke.serve)
    return ctx, pg


def open_battle(b, q, win, nofac):
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    if win:
        bt.update({'win': win, 'ws': 'vlastni'})
    tag = '%s/%s%s' % ('centrum' if win else 'jih', q, '/pred' if nofac else '')
    ctx, pg = new_page(b, q, tag, nofac)
    pg.goto(BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt, separators=(',', ':'))))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
    pg.evaluate("()=>{window.__game.paused=true}")
    wait_js(pg, "Object.values(window.__unitGlb||{}).every(v=>v!=='loading')&&Object.values(window.__envGlb||{}).every(v=>v!=='loading')", 180)
    return ctx, pg


def hide_ui(pg):
    pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")


# nejhustší buňka 160 m s budovami daného druhu (MAP2.B.rec): 'panel' = konstrukce stěnové panely, 'vila' = rodinné domy; souřadnice bitvy
CLUSTER_JS = """(kind)=>{const B=MAP2.B,R=B.rec,C=new Map(),S=160;for(let i=0;i<B.n;i++){const kon=R.konstrukce[i],vy=R.vyuziti[i];
  const hit=kind==='panel'?(kon===4||kon===41||kon===43):(vy===7);if(!hit)continue;const k=Math.floor(B.cx[i]/S)+','+Math.floor(B.cz[i]/S);C.set(k,(C.get(k)||0)+1);}
  let bk=null,bn=0;for(const [k,n] of C)if(n>bn){bn=n;bk=k;}if(!bk)return null;const a=bk.split(',').map(Number);return [(a[0]+0.5)*S,(a[1]+0.5)*S,bn];}"""
# fasáda činžáku zblízka: nejbližší starý bytový dům (3+ patra) k bodu, jeho nejdelší hrana s volným prostorem před ní (10 m od líce mimo budovy);
# vrací [x, z, yaw] v souřadnicích bitvy (kamera před fasádou, pohled proti vnější normále)
WALL_JS = """(p)=>{const x0=p[0]-WOX,z0=p[1]-WOZ,B=MAP2.B,R=B.rec,D=MAPD.b;const ring=i=>{const q=D[i][2],o=[];for(let k=0;k<q.length;k+=2)o.push([q[k]/2,q[k+1]/2]);return o;};
  const pip=(P,x,z)=>{let c=false;for(let a=0,b=P.length-1;a<P.length;b=a++){const xi=P[a][0],zi=P[a][1],xj=P[b][0],zj=P[b][1];if((zi>z)!==(zj>z)&&x<(xj-xi)*(z-zi)/(zj-zi)+xi)c=!c;}return c;};
  const C=[];for(let i=0;i<B.n;i++){const vy=R.vyuziti[i],rok=R.rok[i];if((vy!==6&&vy!==3)||R.podlazi[i]<3||(rok&&rok>=1919))continue;const d=Math.hypot(B.cx[i]-x0,B.cz[i]-z0);if(d<500)C.push([d,i]);}
  C.sort((a,b)=>a[0]-b[0]);let sx=0,sz=1;try{const v=sun.position.clone();if(sun.target)v.sub(sun.target.position);const l=Math.hypot(v.x,v.z)||1;sx=v.x/l;sz=v.z/l;}catch(e){}   // přednost osluněné fasádě
  for(const [d,i] of C.slice(0,40)){const P=ring(i);let cx=0,cz=0;P.forEach(q=>{cx+=q[0];cz+=q[1];});cx/=P.length;cz/=P.length;
    let best=null,bl=0;for(let k=0;k<P.length;k++){const a=P[k],b=P[(k+1)%P.length],L=Math.hypot(b[0]-a[0],b[1]-a[1]);if(L<12)continue;
      let nx=(b[1]-a[1])/L,nz=-(b[0]-a[0])/L;const mx=(a[0]+b[0])/2,mz=(a[1]+b[1])/2;if(pip(P,mx+nx*0.5,mz+nz*0.5)){nx=-nx;nz=-nz;}
      const sc=L*(nx*sx+nz*sz>0.15?1:0.25);if(sc<bl)continue;
      let free=true;for(const o of [6,12,20,30,42]){const sx=mx+nx*o,sz=mz+nz*o;for(let j=0;j<B.n&&free;j++){if(Math.abs(B.cx[j]-sx)>90||Math.abs(B.cz[j]-sz)>90)continue;if(pip(ring(j),sx,sz))free=false;}}
      if(free){bl=sc;best=[mx,mz,Math.atan2(nx,nz),i];}}
    if(best)return best;}
  return null;}"""
PERF_JS = "()=>{const l=window.__fi&&window.__fi.last;return l?{calls:l.calls,tris:l.tris}:{calls:0,tris:0};}"
# průměrná barva stěn (B.col, jen vrcholy stěn s normálou vodorovnou) budov v historickém jádru kolem Staroměstského náměstí
COL_JS = """()=>{const B=MAP2.B,c=B.col,n=B.nrm,x0=1194-WOX,z0=-10990-WOZ;let s=[0,0,0],k=0,sat=0;
  for(let i=0;i<B.n;i++){if(Math.hypot(B.cx[i]-x0,B.cz[i]-z0)>300)continue;const v=B.vr[2*i];if(B.vr[2*i+1]<=v||Math.abs(n[3*v+1])>20)continue;
    const r=c[3*v],g=c[3*v+1],b=c[3*v+2];s[0]+=r;s[1]+=g;s[2]+=b;k++;sat+=Math.max(r,g,b)-Math.min(r,g,b);}
  return {n:k,avg:s.map(v=>+(v/Math.max(1,k)).toFixed(4)),sat:+(sat/Math.max(1,k)).toFixed(4)};}"""


def cam(pg, x, z, d, yaw, pitch, local=False):
    pg.evaluate("a=>{const g=window.__game;g.time=400;g.camSet(a[5]?a[0]:a[0]-WOX,a[5]?a[1]:a[1]-WOZ,a[2],a[3],a[4]);g.step(0.05,2);}", [x, z, d, yaw, pitch, local])
    pg.wait_for_timeout(800)
    frames(pg, 4)


def shot(pg, name, q, nofac):
    pg.screenshot(path=os.path.join(OUT, '%s_%s_%s.jpg' % (name, q, 'pred' if nofac else 'po')), type='jpeg', quality=88)
    print('  snímek', name, q, 'pred' if nofac else 'po', flush=True)


# pohledy v centru (světové body W2): náměstí a ulice z výšky ~30–40 m, ať kamera nekončí v domě
VIEWS_C = [('staromestske', 1174, -10993, 260, 0.35, 0.55), ('staromestske_blizko', 1174, -10993, 110, 2.2, 0.32),
           ('mala_strana', -60, -11219, 320, 2.6, 0.6), ('mala_strana_blizko', -60, -11219, 120, 0.8, 0.35),
           ('vinohrady', 2182, -9507, 150, 0.8, 0.38), ('vinohrady_vyska', 2182, -9507, 320, 0.6, 0.6),
           ('karlin', 3426, -11357, 140, 2.5, 0.38), ('celetna', 1420, -10935, 120, 1.2, 0.42)]


def centrum(b):
    perf = {}
    cols = {}
    for q in (QS if not NO_SHOTS else ('high',)):
        for nofac in (False, True):
            ctx, pg = open_battle(b, q, CENTRUM, nofac)
            st = pg.evaluate("()=>window.__game.state")
            check(st == 'play', 'centrum %s%s: bitva běží' % (q, ' (__noFacade2)' if nofac else ''))
            if q == 'high':
                cols[nofac] = pg.evaluate(COL_JS)
                cam(pg, 1174, -10993, 420, 0.35, 0.9)
                best = None
                for _ in range(3):
                    frames(pg, 1)
                    c = pg.evaluate(PERF_JS)
                    if best is None or c['tris'] < best['tris']:
                        best = c
                perf[nofac] = best
                print('   výkon centrum high %s:' % ('pred' if nofac else 'po'), json.dumps(best), 'stěny jádra:', json.dumps(cols[nofac]), flush=True)
            if not NO_SHOTS:
                hide_ui(pg)
                for name, x, z, d, yaw, pit in VIEWS_C:
                    cam(pg, x, z, d, yaw, pit)
                    shot(pg, name, q, nofac)
                for name, p in (('fasada_mala_strana', [-60, -11219]), ('fasada_stare_mesto', [1420, -10935]), ('fasada_vinohrady', [2182, -9507]), ('fasada_karlin', [3426, -11357])):
                    w = pg.evaluate(WALL_JS, p)
                    if not w:
                        print('  fasáda u', name, 'nenalezena', flush=True)
                        continue
                    cam(pg, w[0], w[1], 40, w[2], 0.2, True)
                    shot(pg, name, q, nofac)
            ctx.close()
    if perf:
        a, c = perf[True], perf[False]
        dt = 100.0 * (c['tris'] - a['tris']) / max(1, a['tris'])
        print('   výkon: draw cally %d → %d, trojúhelníky %d → %d (%+.1f %%)' % (a['calls'], c['calls'], a['tris'], c['tris'], dt), flush=True)
        check(c['calls'] <= a['calls'] + 2, 'draw cally nejvýš +2 (%d → %d)' % (a['calls'], c['calls']))
        check(dt <= 5.0, 'trojúhelníky do +5 %% (%+.1f %%)' % dt)
    if cols:
        check(cols[False]['n'] > 100 and cols[False]['avg'] != cols[True]['avg'], 'paleta jádra se liší od v13.14 (%s → %s, sytost %.3f → %.3f)'
              % (cols[True]['avg'], cols[False]['avg'], cols[True]['sat'], cols[False]['sat']))


def jih(b):
    hs = {}
    for q in (('high',) if NO_SHOTS else QS):
        for nofac in (False, True):
            ctx, pg = open_battle(b, q, None, nofac)
            if q == 'high':
                hs[nofac] = pg.evaluate("()=>{window.__game.step(0.1,600);return {h:String(window.__game.stateHash()),t:window.__game.tickNo}}")
                print('   stateHash jih high %s:' % ('pred' if nofac else 'po'), hs[nofac], flush=True)
            st = pg.evaluate("()=>window.__game.state")
            check(st == 'play', 'jih %s%s: bitva běží' % (q, ' (__noFacade2)' if nofac else ''))
            if not NO_SHOTS:
                hide_ui(pg)
                for kind, name in (('panel', 'sidliste'), ('vila', 'vily')):
                    c = pg.evaluate(CLUSTER_JS, kind)
                    if not c:
                        print('  shluk', kind, 'nenalezen', flush=True)
                        continue
                    if nofac is False and q == 'high':
                        print('   %s: buňka %s (%d budov)' % (name, [round(v) for v in c[:2]], c[2]), flush=True)
                    cam(pg, c[0], c[1], 240 if kind == 'panel' else 150, 0.6, 0.55, True)
                    shot(pg, name, q, nofac)
                    cam(pg, c[0], c[1], 70 if kind == 'panel' else 50, 1.9, 0.3, True)
                    shot(pg, name + '_blizko', q, nofac)
            ctx.close()
    check(hs[False]['h'] == hs[True]['h'] and hs[False]['t'] == hs[True]['t'], 'stateHash stejný s fasádami v13.15 i s window.__noFacade2 (%s)' % hs[False]['h'])


def wait_w2(pg, timeout=300):
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", timeout)
    for _ in range(3):
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", timeout)


def mapa(b):
    for nofac in (False, True):
        ctx, pg = new_page(b, 'high', 'mapa' + ('/pred' if nofac else ''), nofac)
        pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')
        wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b&&window.__w2b.layer", 300)
        wait_w2(pg)
        hide_ui(pg)
        for name, x, z, d, pitch, yaw in (('mapa_staromestske', 1174, -10993, 380, 28, 0.9), ('mapa_vinohrady', 2182, -9507, 300, 30, 0.8)):
            for _ in range(2):
                pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, pitch])
                frames(pg, 2)
                wait_w2(pg)
            shot(pg, name, 'high', nofac)
        ctx.close()


def main():
    smoke.EXTRA += "camSet:camSet,set time(v){time=v;},"
    smoke.build_test_copy()
    t0 = time.time()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=os.environ.get('CHROME_ARGS', '').split() or None)
            if ONLY in ('', 'jih'):
                print('Jih (Modřany a Točná): stateHash, sídliště, vily')
                jih(b)
            if ONLY in ('', 'centrum') and not QUICK:
                print('Centrum: Staré Město, Malá Strana, Vinohrady, Karlín')
                centrum(b)
            if ONLY in ('', 'mapa') and not NO_SHOTS:
                print('Mapa Prahy nad centrem')
                mapa(b)
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    bad = [e for e in errs if 'favicon' not in e]
    print('chyby v konzoli:', bad[:8])
    check(not bad, 'žádné chyby v konzoli')
    print('  celkem %.0f s' % (time.time() - t0))
    print('CELKEM:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
