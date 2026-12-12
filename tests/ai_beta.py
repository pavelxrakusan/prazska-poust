"""Beta: velitel AI (kampaň, etapa 5): taktiky, směry útoku, rozpínání a nájezdy na zásobování. Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/ai_beta.py

Kontroly (rychlá bitva, střední obtížnost, semínko 12345, hráč nic nedělá; má pumpu a sklad u svých nejbližších zdrojů):
  1. za 15 min herního času AI použije aspoň 3 různé taktiky a útočí aspoň 2 různými směry (trasami);
  2. AI nikdy nevydá útočný rozkaz na cíl, který neviděla ani neprozkoumala (při vydání i podle EXPS AI na konci);
  3. za 10 min AI drží aspoň 2 zdroje a aspoň 1× napadne hráčovo zásobování (sběrač, pumpa, sklad, cukrovar, zdroj hráče);
  4. 6 věží hráče v dohledu AI → nejbližší plán je siege (dělostřelectvo), AI chce raketomety;
  5. determinismus: stejný začátek na dvou stránkách = stejný otisk stavu a stejný záznam plánů po 5 min;
  6. lehká obtížnost používá jen expand / defend / assault;
  7. HUD: v rychlé bitvě populace s limitem, v misi bez základny jen počet jednotek.
"""
import os, sys, json
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get AIP(){return AIP},get RSRC(){return RSRC},get EXPS(){return EXPS},fogIdx:fogIdx,kill:kill,get DIFF(){return DIFF},")
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click, SEED_JS
from playwright.sync_api import sync_playwright

errs = []


def on_console(m):
    if m.type == 'error' and 'Failed to load resource' not in m.text:
        errs.append('console.error: ' + m.text)


def new_page(ctx):
    pg = ctx.new_page()
    pg.set_default_timeout(600000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("window.__simSeed=12345")
    pg.add_init_script("try{localStorage.setItem('pp_q','low')}catch(e){}")
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', on_console)
    return pg


def start_battle(pg, hero_t=None):
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    # obě DOM kliknutí v jednom volání (při načítání hry čeká každé volání na pomalý snímek SwiftShaderu) a místo pevných 2,5 s čekání na stav play
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 180)
    # start přes menu nechá hru chvíli běžet v reálném čase (počet ticků závisí na zátěži); nová hra se zastavením ve stejném volání začne na ticku 0
    # hero_t: rozjetý časovač velitele z doby před newGame (dřív se nenuloval a otisk pak závisel na zátěži stroje)
    if hero_t is not None:
        pg.evaluate("(v)=>{window.heroT=v}", hero_t)
    pg.evaluate("()=>{window.__game.newGame();window.__game.paused=true}")


def check(name, cond, ok):
    print(('  OK  ' if cond else '  CHYBA ') + name)
    return ok and bool(cond)


# hráčovo zásobování: pumpa a sklad u nejbližšího vodního a benzínového zdroje, zdroje drží hráč
SETUP = """()=>{const g=window.__game,B=g.BASEP[0];const out=[];
  for(const k of ['w','f']){let bi=-1,bd=1e9;g.RSRC.forEach((r,i)=>{if(r.k!==k)return;const d=Math.hypot(r.x-B[0],r.z-B[1]);if(d<bd){bd=d;bi=i;}});
    if(bi<0)continue;const R=g.RSRC[bi];R.owner=0;R.cap=100;R.who=0;
    const b=g.spawn(k==='w'?'pump':'depot',0,R.x+18,R.z+12);out.push([k,Math.round(R.x),Math.round(R.z),b.type]);}
  return out;}"""

LOG = "()=>window.__game.AIP[1].log.map(l=>Object.assign({},l))"

STEP = """(n)=>{const g=window.__game;for(let k=0;k<n&&g.state==='play';k++)g.step(0.1,100);
  return {t:Math.round(g.time),state:g.state,own:g.RSRC.filter(r=>r.owner===1).length,hash:g.stateHash()};}"""


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1280, 'height': 720})
        pg = new_page(ctx)
        start_battle(pg)

        # 1–3) 15 min hry
        print('zásobování hráče:', pg.evaluate(SETUP))
        s5 = pg.evaluate(STEP, 30)
        log5 = pg.evaluate(LOG)
        s10 = pg.evaluate(STEP, 30)
        log10 = pg.evaluate(LOG)
        print('10 min:', s10)
        s15 = pg.evaluate(STEP, 30)
        log = pg.evaluate(LOG)
        print('15 min:', s15)
        for l in log:
            print('   %4d s %-8s trasa %2d  n=%2d  cíl %-8s tým %2d  zásob.%d  viděla %d  prozk. %d' % (l['t'], l['tac'], l['ri'], l['n'], l['tt'], l['tm'], l['sup'], l['seen'], l['expl']))
        tacs = sorted(set(l['tac'] for l in log if l['kind'] != 'scout'))
        routes = sorted(set(l['ri'] for l in log if l['kind'] == 'atk' and l['ri'] >= 0))
        print('taktiky:', tacs, 'trasy:', routes)
        ok = check('za 15 min aspoň 3 různé taktiky (%s)' % ', '.join(tacs), len(tacs) >= 3, ok)
        ok = check('za 15 min aspoň 2 různé směry útoku (%s)' % routes, len(routes) >= 2, ok)
        atk = [l for l in log if l['kind'] == 'atk']
        expl_end = pg.evaluate("(L)=>{const g=window.__game,X=g.EXPS[1];return L.map(p=>{const k=g.fogIdx(p[0],p[1]);return k>=0&&X[k]===1?1:0;});}", [[l['x'], l['z']] for l in atk])
        bad = [l for l, e in zip(atk, expl_end) if not (l['seen'] or l['expl']) or not e]
        ok = check('útočné rozkazy (%d) jen na viděné nebo prozkoumané cíle' % len(atk), atk and not bad, ok)
        if bad:
            print('   neviděné cíle:', bad[:5])
        sup10 = [l for l in log10 if l['sup'] and l['tac'] != 'scout']
        ok = check('za 10 min AI drží aspoň 2 zdroje (%d)' % s10['own'], s10['own'] >= 2, ok)
        ok = check('za 10 min AI aspoň 1× napadne zásobování hráče (%d×: %s)' % (len(sup10), sorted(set(l['tac'] + ':' + (l['tt'] or 'zdroj') for l in sup10))), len(sup10) >= 1, ok)
        pg.close()

        # 5) determinismus: stejný začátek dvakrát
        pg = new_page(ctx)
        start_battle(pg, hero_t=0.17)
        pg.evaluate(SETUP)
        a, la = s5, log5
        b2 = pg.evaluate(STEP, 30)
        lb = pg.evaluate(LOG)
        print('determinismus:', a['hash'], b2['hash'], len(la), len(lb))
        ok = check('stejný začátek = stejný otisk stavu i plány AI (5 min)', a['hash'] == b2['hash'] and la == lb and len(la) > 0, ok)

        # 4) obléhání: 6 věží v dohledu AI (bez počasí: bouře snižuje dohled o 35 % a v t≈250 s podle semínka zrovna je)
        pg.evaluate("()=>{window.__game.newGame();window.__game.paused=true}")
        r = pg.evaluate("""()=>{const g=window.__game;g.step(0.1,2500);
          Object.assign(g.WX,{k:0,target:0,rt:0,dt:0,next:1e9});
          const hq=g.ents.find(e=>e.team===1&&e.type==='hq'),B=g.BASEP[0],dx=B[0]-hq.x,dz=B[1]-hq.z,l=Math.hypot(dx,dz),cx=hq.x+dx/l*650,cz=hq.z+dz/l*650,tw=[];
          const t0=['mg','rturret','mg','rturret','mg','rturret'];
          for(let k=0;k<6;k++){const a=k*1.05,x=cx+Math.cos(a)*45,z=cz+Math.sin(a)*45;tw.push(g.spawn(t0[k],0,x,z));}
          for(let k=0;k<12;k++)g.spawn('tank',1,hq.x+Math.cos(k*.52)*45,hq.z+Math.sin(k*.52)*45);
          g.spawn("scout",1,cx-dx/l*310,cz-dz/l*310).order={type:"hold"};
          const n0=g.AIP[1].log.length;g.AIP[1].next=0;g.step(0.1,15);
          const L=g.AIP[1].log.slice(n0),main=L.filter(x=>['siege','assault','feint'].includes(x.tac));
          return {wx:Math.round(g.WX.k*100)/100,t:Math.round(g.time),tw:tw.filter(e=>!e.dead).length,known:tw.filter(e=>(e.aisn|0)&2).length,L:L.map(x=>x.t+':'+x.tac),main:main.map(x=>x.tac),want:g.AIP[1].wantArty,
            ops:g.AIP[1].ops.filter(o=>o.tac==='siege').map(o=>o.u.map(u=>u.type))};}""")
        print('obléhání:', r)
        ok = check('AI zná aspoň 4 z 6 věží hráče (vidí je průzkumník)', r['known'] >= 4, ok)
        ok = check('nejbližší plán po zahlédnutí 6 věží je siege', r['main'][:1] == ['siege'], ok)
        ok = check('obléhání: skupina s raketomety nebo AI raketomety vyrábí', any('arty' in o for o in r['ops']) or r['want'] > 0, ok)

        # 6) lehká obtížnost
        pg.evaluate("()=>{const g=window.__game;g.setDiff('easy');g.newGame();g.paused=true}")
        pg.evaluate(SETUP)
        pg.evaluate(STEP, 60)
        le = pg.evaluate(LOG)
        te = sorted(set(l['tac'] for l in le if l['kind'] != 'scout'))
        print('lehká:', te)
        ok = check('lehká obtížnost: jen expand / defend / assault', set(te) <= {'expand', 'defend', 'assault'} and te, ok)
        pg.evaluate("()=>{window.__game.setDiff('normal')}")
        pop = pg.evaluate("()=>document.getElementById('pop').textContent")
        ok = check('rychlá bitva: HUD ukazuje populaci s limitem (%s)' % pop, '/' in pop, ok)
        pg.close()

        # 7) HUD v misi bez základny: populace bez limitu (síly dává mise)
        pg = new_page(ctx)
        bt = {'win': [-1200, -1300, 2000], 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 'vysadek', 'auto': 1}
        pg.goto(BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt)))
        wait_js(pg, "!!(window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id==='vysadek')", 300)
        pg.wait_for_timeout(1200)
        pop = pg.evaluate("()=>document.getElementById('pop').textContent")
        ok = check('mise bez základny: HUD ukazuje jen počet jednotek (%s)' % pop, pop.strip().isdigit(), ok)
        pg.close()
        b.close()
    print('chyby v konzoli:', errs[:5]); ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
