"""Beta2: střelba jen s přímým výhledem (js/60-simulace.js fireLos/fireLosRaw). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_strelba_los.py [--page index.html]

Kontroly:
  a) dvě nepřátelské pěchoty v dostřelu na opačných stranách budovy: první 3 s žádné poškození, aspoň jedna se pohne (hledá výhled);
  b) stejná vzdálenost na volném prostranství: boj proběhne (poškození);
  c) dělostřelectvo (arty) a letecké jednotky střílejí přes budovu (fireLosRaw = true), arty skutečně zasáhne;
  d) po zničení budovy (destroyOSM) už neblokuje: fireLosRaw = true, pěchota střílí.
"""
import os, sys, json, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

STMESTO = [1192, -10992, 2000]
W, HH = 1280, 800
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


HELP = """()=>{
const g=window.__game;
window.__fl=function(ax,az,ta,bx,bz,tb){return fireLosRaw({x:ax,z:az,def:DEF[ta]},{x:bx,z:bz,def:DEF[tb]});};
// budova s r v rozmezí, body A a B na opačných stranách (vzdálenost ≤ maxD) bez výhledu, a kontrolní dvojice stejné vzdálenosti na volném místě s výhledem
window.__findPair=function(rmin,rmax,maxD,minD,ta,tb,skip){
  const fr=(x,z)=>walkC(Math.floor((x+HALF)/CS),Math.floor((z+HALF)/CS));
  // budovy s průjezdem (OSM building_passage, r.bp) přeskočit: průjezdem je výhled i průchod, jednotka by střílela skrz
  const bpP=[];MAPD.r.forEach(r=>{if(r.bp)pts(r[2],1).forEach(q=>bpP.push(q));});
  const hasBp=b=>bpP.some(q=>Math.hypot(q[0]-b.x,q[1]-b.z)<b.r+8);
  for(const b of BINFO){
    if(b.dead||b.zlm!==undefined||b.r<rmin||b.r>rmax||Math.abs(b.x)>1500||Math.abs(b.z)>1500||(skip&&skip.indexOf(b.bi)>=0)||hasBp(b))continue;
    for(let k=0;k<8;k++){const a=k*Math.PI/4,c=Math.cos(a),s=Math.sin(a),o=b.r+10;
      const ax=b.x+c*o,az=b.z+s*o,bx=b.x-c*o,bz=b.z-s*o,D=Math.hypot(ax-bx,az-bz);
      if(D>maxD||D<minD||!fr(ax,az)||!fr(bx,bz)||window.__fl(ax,az,ta,bx,bz,tb))continue;
      // budova musí zakrývat i souběžné přímky 6 m vedle (jinak ji jednotka hned obejde nebo vykoukne za roh)
      if([-6,6].some(w=>window.__fl(ax-s*w,az+c*w,ta,bx-s*w,bz+c*w,tb)))continue;
      // kontrola: stejná vzdálenost volným prostorem od A
      for(let q=0;q<16;q++){const a2=q*Math.PI/8,cx=ax+Math.cos(a2)*D,cz=az+Math.sin(a2)*D;
        if(fr(cx,cz)&&window.__fl(ax,az,ta,cx,cz,tb)&&window.__fl(cx,cz,tb,ax,az,ta))return {bi:b.bi,a:[ax,az],b:[bx,bz],c:[cx,cz],d:D,r:b.r};}}
  }
  return null;};
window.__run=function(p,q,ta,tb,sec){   // tým 0 v p, tým 1 v q; po sec s vrátí hp a posun
  const e0=g.spawn(ta,0,p[0],p[1]),e1=g.spawn(tb,1,q[0],q[1]),x0=[e0.x,e0.z],x1=[e1.x,e1.z];
  g.step(1/30,Math.round(sec*30));
  const r={h0:e0.hp/e0.maxhp,h1:e1.hp/e1.maxhp,m0:Math.hypot(e0.x-x0[0],e0.z-x0[1]),m1:Math.hypot(e1.x-x1[0],e1.z-x1[1])};
  g.damage(e0,1e7,null);g.damage(e1,1e7,null);return r;};
window.__garIn=function(b,team,type,n){
  const P=garExits(b),ids=[];EXPS[team][fogIdx(b.x,b.z)]=1;
  for(let k=0;k<n;k++){const p=P[k%P.length],q=findFree(p[0],p[1],1,40);ids.push(g.spawn(type,team,q[0],q[1]).id);}
  g.issueCmd({c:'gb',ids:ids,tb:b.bi});g.flushCmds();let t=0;while(t<1800&&(!b.gq||b.gq.length<n)){g.step(1/30,15);t+=15;}
  return b.gq?b.gq.length:0;};
// obsaditelná budova se dvorem: střed není v NAVF zdi, ale přímka ven vede přes vlastní zeď
window.__findCourt=function(){
  const fr=(x,z)=>walkC(Math.floor((x+HALF)/CS),Math.floor((z+HALF)/CS));
  for(const b of BINFO){
    if(b.dead||b.zlm!==undefined||b.gq||b.r<8||b.r>40||Math.abs(b.x)>1500||Math.abs(b.z)>1500)continue;
    garPrep(b);if(b.gc<2)continue;const c=navCell(b.x,b.z);if(c<0||(NAVF[c]&2))continue;
    for(let k=0;k<8;k++){const a=k*Math.PI/4,px=b.x+Math.cos(a)*(b.r+12),pz=b.z+Math.sin(a)*(b.r+12);
      if(fr(px,pz)&&!window.__fl(b.x,b.z,'soldier',px,pz,'soldier'))return {bi:b.bi,pt:[px,pz],r:b.r};}
  }
  return null;};
return 1;}"""


def run(b):
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': STMESTO, 'ws': 'stmesto'})
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true;window.__game.HUMAN[1]=true}")
    pg.evaluate(HELP)

    print('a, b) pěchota přes budovu a na volném prostranství')
    pr = pg.evaluate("()=>window.__findPair(14,30,70,30,'soldier','soldier')")
    check(pr is not None, 'nalezena budova s dvojicí bodů bez výhledu: %s' % (pr and {k: (round(v) if isinstance(v, float) else v) for k, v in pr.items() if k in ('bi', 'd', 'r')}))
    if not pr:
        return
    rg = pg.evaluate("()=>DEF.soldier.range")
    print('  dostřel pěšáka %s m, vzdálenost %.0f m' % (rg, pr['d']))
    short = pg.evaluate("([p,q])=>window.__run(p,q,'soldier','soldier',3)", [pr['a'], pr['b']])
    check(short['h0'] == 1 and short['h1'] == 1, 'přes budovu: v prvních 3 s žádné poškození (%s)' % short)
    long = pg.evaluate("([p,q])=>window.__run(p,q,'soldier','soldier',14)", [pr['a'], pr['b']])
    check(long['m0'] > 2 or long['m1'] > 2, 'aspoň jedna jednotka se pohnula hledat výhled (%.1f / %.1f m)' % (long['m0'], long['m1']))
    op = pg.evaluate("([p,q])=>window.__run(p,q,'soldier','soldier',6)", [pr['a'], pr['c']])
    check(op['h0'] < 1 or op['h1'] < 1, 'stejná vzdálenost na volném prostranství: boj proběhl (%s)' % op)

    print('c) nepřímá palba a letectvo')
    check(pg.evaluate("([p,q])=>window.__fl(p[0],p[1],'arty',q[0],q[1],'soldier')", [pr['a'], pr['b']]), 'arty: fireLosRaw přes budovu = true')
    check(pg.evaluate("([p,q])=>window.__fl(p[0],p[1],'soldier',q[0],q[1],'heli')", [pr['a'], pr['b']]), 'pěchota na vrtulník (letící cíl) přes budovu = true')
    check(pg.evaluate("([p,q])=>window.__fl(p[0],p[1],'heli',q[0],q[1],'soldier')", [pr['a'], pr['b']]), 'vrtulník (letící střelec) přes budovu = true')
    pa = pg.evaluate("()=>window.__findPair(22,80,300,75,'soldier','soldier')")
    check(pa is not None, 'nalezena velká budova pro arty (vzdálenost ≥ 75 m)')
    if pa:
        r = pg.evaluate("([p,q])=>window.__run(p,q,'arty','soldier',8)", [pa['a'], pa['b']])
        check(r['h1'] < 1, 'arty zasáhne cíl za budovou (%s)' % r)

    print('d) po zničení budovy už neblokuje')
    pg.evaluate("bi=>{destroyOSM(BINFO.find(b=>b.bi===bi));}", pr['bi'])
    check(pg.evaluate("([p,q])=>window.__fl(p[0],p[1],'soldier',q[0],q[1],'soldier')", [pr['a'], pr['b']]), 'zničená budova: fireLosRaw = true')
    z = pg.evaluate("([p,q])=>window.__run(p,q,'soldier','soldier',6)", [pr['a'], pr['b']])
    check(z['h0'] < 1 or z['h1'] < 1, 'zničená budova: pěchota střílí (%s)' % z)

    print('e) budova se dvorem: posádka a střelba na budovu')
    cb = pg.evaluate("()=>window.__findCourt()")
    check(cb is not None, 'nalezena obsaditelná budova se dvorem (střed mimo zeď, vlastní zeď v cestě): %s' % cb)
    if cb:
        n = pg.evaluate("bi=>window.__garIn(BINFO.find(b=>b.bi===bi),0,'soldier',2)", cb['bi'])
        check(n >= 1, 'posádka obsadila budovu (%s)' % n)
        raw = pg.evaluate("""([bi,pt])=>{const b=BINFO.find(x=>x.bi===bi),m=b.gq[0],e={x:pt[0],z:pt[1],def:DEF.soldier};
          return [fireLosRaw(m,e),fireLosRaw(e,m),fireLosRaw(e,b)];}""", [cb['bi'], cb['pt']])
        check(raw == [True, True, True], 'posádka -> ven, ulice -> posádka, ulice -> budova: výhled je (%s)' % raw)
        r = pg.evaluate("""([bi,pt])=>{const b=BINFO.find(x=>x.bi===bi),g=window.__game,e=g.spawn('soldier',1,pt[0],pt[1]);
          g.step(1/30,240);return {e:e.hp/e.maxhp,m:b.gq?b.gq.reduce((a,m)=>Math.min(a,m.hp/m.maxhp),1):0};}""", [cb['bi'], cb['pt']])
        check(r['e'] < 1 or r['m'] < 1, 'posádka a střelec na ulici se navzájem zasáhnou (%s)' % r)
    ctx.close()


def main():
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            t0 = time.time()
            run(b)
            print('  celkem %.0f s' % (time.time() - t0))
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
