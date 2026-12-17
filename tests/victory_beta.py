"""Beta: po vítězství obsazením sektorů lze pokračovat do zničení nepřítele. Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/victory_beta.py

Kontroly (rychlá bitva):
  1. vynucené vlastnictví všech sektorů + kroky přes HOLD → obrazovka výsledku (state 'over') s tlačítkem „Pokračovat v boji“,
  2. klik → state 'play', SECOFF po provedení povelu, holdT nulové, další kroky přes HOLD hru neukončí,
  3. save/load zachová SECOFF; save bez pole `secoff` (starý) → false,
  4. pád nepřátelského velitelství → výsledek Vítězství s důvodem zničení a bez tlačítka pokračovat,
  5. bez pokračování (kontrola) se hra po HOLD dál ukončuje obsazením.
Kampaň (CAMPI=0 vynuceno háčkem): postup se zapíše při vítězství obsazením, po pokračování a porážce zůstane vítězný a nepřepíše se.
Cesty: jednotka s rozpracovaným dlouhým hledáním cesty (PSRCH) dostane stop a pak útok → do 60 ticků se rozjede (pending false, má cestu).
"""
import os, sys, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get SECOFF(){return SECOFF},campFake:function(){CAMP=campNew('pra');CAMPI=0;},"
                "get HOLD(){return HOLD},EXPLA:function(){return EXPL},"
                "get PSRCH(){return PSRCH},setPNPT:function(n){var o=PATH_NODES_PER_TICK;PATH_NODES_PER_TICK=n;return o;},")
from smoke import BASE, ROOT, TEST, serve, wait_js, click, SEED_JS
from playwright.sync_api import sync_playwright

errs = []


def on_console(m):
    if m.type == 'error' and 'Failed to load resource' not in m.text:
        errs.append('console.error: ' + m.text)


def new_page(ctx):
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("window.__simSeed=12345")
    pg.add_init_script("try{localStorage.setItem('pp_q','low')}catch(e){}")
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', on_console)
    return pg


def start_battle(pg):
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    # obě DOM kliknutí v jednom volání (při načítání hry čeká každé volání na pomalý snímek SwiftShaderu) a místo pevných 2,5 s čekání na stav play
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 180)
    pg.evaluate("()=>{window.__game.paused=true}")


OWN = "()=>{const g=window.__game;g.SECTORS.forEach(s=>{s.owner=0;s.cap=100;});}"
# kroky po 300 ticích, dokud neskončí hra (nebo max n kroků)
RUN = """(n)=>{const g=window.__game;let k=0;while(k<n&&g.state==='play'){g.step(1/30,100);k+=100;}return {k:k,state:g.state};}"""
EXPN = "()=>{const g=window.__game;const e=g.EXPLA();let n=0;for(let i=0;i<e.length;i++)if(e[i])n++;return [n,e.length];}"
MB = "()=>({ms:document.getElementById('ms').textContent,mt:document.getElementById('mt').textContent,btn:!!document.querySelector('#mb [data-act=secoff]'),html:document.getElementById('mb').textContent})"


def check(name, cond, ok):
    print(('OK   ' if cond else 'CHYBA ') + name)
    return ok and cond


def to_sector_win(pg):
    pg.evaluate(OWN)
    r = pg.evaluate(RUN, 7000)
    return r


# rozpracované hledání (malý rozpočet uzlů na tick) → stop → útok na blízkého nepřítele: jednotka nesmí zůstat viset s pending
PEND = """()=>{const g=window.__game,ME=g.ME,HALF=g.HALF;
  const u=g.ents.find(e=>!e.dead&&!e.b&&e.team===ME&&e.def.dmg&&!e.def.air&&!e.def.veh&&e.type!=='hero');
  if(!u)return {err:'bez jednotky'};
  const old=g.setPNPT(300);
  const fx=Math.max(-HALF+60,Math.min(HALF-60,-u.x*0.9)),fz=Math.max(-HALF+60,Math.min(HALF-60,-u.z*0.9));
  g.issueCmd({c:'mv',ids:[u.id],x:fx,z:fz});g.flushCmds();g.step(1/30,3);
  const ps=g.PSRCH,long=!!(ps&&ps.u===u&&!ps.st.done&&u.pending);
  g.issueCmd({c:'st',ids:[u.id]});g.flushCmds();g.step(1/30,2);g.setPNPT(old);
  let en=null;for(let a=0;a<16&&!en;a++){const x=u.x+Math.cos(a*0.4)*160,z=u.z+Math.sin(a*0.4)*160;if(g.walkable(x,z))en=g.spawn('soldier',1-ME,x,z);}
  if(!en)return {err:'bez místa pro nepřítele'};
  en.hold=true;
  const x0=u.x,z0=u.z;g.issueCmd({c:'at',ids:[u.id],tid:en.id,x:en.x,z:en.z});g.flushCmds();
  let k=0;for(;k<60;k++){g.step(1/30,1);if(!u.pending&&u.path&&u.path.length&&Math.hypot(u.x-x0,u.z-z0)>1)break;}
  return {long:long,k:k,pending:u.pending,path:u.path?u.path.length:-1,moved:Math.hypot(u.x-x0,u.z-z0),order:u.order&&u.order.type};}"""


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})

        pg = new_page(ctx)
        start_battle(pg)
        r = to_sector_win(pg)
        m = pg.evaluate(MB)
        print('1:', r, m)
        ok = check('konec obsazením: over, Vítězství, tlačítko Pokračovat', r['state'] == 'over' and m['mt'] == 'Vítězství!' and m['btn'] and 'většinu čtvrtí' in m['ms'], ok)
        ex1 = pg.evaluate(EXPN)
        ok = check('na obrazovce výsledku je mapa odhalená (EXPL celá 1)', ex1[0] == ex1[1], ok)
        # klik a čtení v jednom volání (mezi tím neproběhne snímek): holdT[ME] je po endGame >= HOLD, povel ještě neběžel
        s0 = pg.evaluate("""()=>{const g=window.__game,h=g.holdT.slice();document.querySelector('#mb [data-act=secoff]').click();
          return {hold:h,off:g.SECOFF,q:g.CMDQ.length,state:g.state,H:g.HOLD};}""")
        print('s0:', s0)
        ok = check('po kliku čeká povel ve frontě, holdT[ME] >= HOLD, hra je v play', s0['hold'][0] >= s0['H'] and s0['q'] == 1 and not s0['off'] and s0['state'] == 'play', ok)
        pg.evaluate("()=>window.__game.step(1/30,3)")
        s = pg.evaluate("()=>({state:window.__game.state,off:window.__game.SECOFF,hold:window.__game.holdT.slice(),paused:window.__game.paused,hidden:document.getElementById('modal').className})")
        print('2:', s)
        ok = check('po prvním ticku: hra neskončila (holdT[ME] >= HOLD ji znovu neukončí), SECOFF, holdT 0, menu skryté', s['state'] == 'play' and s['off'] and sum(s['hold']) == 0 and not s['paused'] and 'hide' in s['hidden'], ok)
        ex2 = pg.evaluate(EXPN)
        print('mlha:', ex1, ex2)
        ok = check('po pokračování je EXPL obnovená (ne celá 1)', 0 < ex2[0] < ex2[1], ok)
        r = pg.evaluate(RUN, 6500)
        s = pg.evaluate("()=>({state:window.__game.state,hold:window.__game.holdT.slice(),n:window.__game.SECTORS.filter(s=>s.owner===0).length,tot:window.__game.SECTORS.length})")
        print('2b:', r, s)
        ok = check('6500 ticků přes HOLD hru neukončí, většina sektorů zůstává', r['state'] == 'play' and sum(s['hold']) == 0 and s['n'] >= 7, ok)
        # save / load
        pg.evaluate("()=>window.__game.saveGame('pp_save')")
        raw = pg.evaluate(smoke.skjs("()=>JSON.parse(localStorage.getItem('pp_save'))"))
        ok = check('save má secoff:true', raw.get('secoff') is True, ok)
        ok = check('před loadem SECOFF je true', pg.evaluate("()=>window.__game.SECOFF") is True, ok)
        pg.evaluate(smoke.skjs("()=>{const o=JSON.parse(localStorage.getItem('pp_save'));o.secoff=false;localStorage.setItem('pp_save',JSON.stringify(o));document.getElementById('ld').click();}"))
        s = pg.evaluate("()=>({off:window.__game.SECOFF,state:window.__game.state})")
        ok = check('load bez secoff:true → false', s['off'] is False and s['state'] == 'play', ok)
        pg.evaluate(smoke.skjs("()=>{const o=JSON.parse(localStorage.getItem('pp_save'));delete o.secoff;localStorage.setItem('pp_save',JSON.stringify(o));document.getElementById('ld').click();}"))
        ok = check('starý save bez pole → false', pg.evaluate("()=>window.__game.SECOFF") is False, ok)
        # načtení se secoff true
        pg.evaluate(smoke.skjs("()=>{const o=JSON.parse(localStorage.getItem('pp_save'));o.secoff=true;localStorage.setItem('pp_save',JSON.stringify(o));document.getElementById('ld').click();}"))
        ok = check('load se secoff:true → true', pg.evaluate("()=>window.__game.SECOFF") is True, ok)
        # newGame() ve stejné stránce po SECOFF=true
        pg.evaluate(smoke.skjs("()=>{const o=JSON.parse(localStorage.getItem('pp_save'));o.secoff=true;localStorage.setItem('pp_save',JSON.stringify(o));document.getElementById('ld').click();}"))
        pg.evaluate("()=>window.__game.newGame()")
        ok = check('newGame() po SECOFF=true → false', pg.evaluate("()=>window.__game.SECOFF") is False, ok)
        pg.evaluate(smoke.skjs("()=>{const o=JSON.parse(localStorage.getItem('pp_save'));o.secoff=true;localStorage.setItem('pp_save',JSON.stringify(o));document.getElementById('ld').click();}"))
        # zničení velitelství nepřítele
        pg.evaluate("()=>window.__game.mpTestEnd(1)")
        m = pg.evaluate(MB)
        print('4:', m)
        ok = check('zničení HQ: Vítězství, důvod zničení, bez tlačítka', m['mt'] == 'Vítězství!' and 'v troskách' in m['ms'] and not m['btn'], ok)
        pg.close()

        # rychlá bitva: porážka po pokračování
        pg = new_page(ctx)
        start_battle(pg)
        to_sector_win(pg)
        click(pg, '#mb [data-act=secoff]')
        pg.evaluate("()=>window.__game.step(1/30,3)")
        pg.evaluate("()=>window.__game.endGame(false)")
        m = pg.evaluate(MB)
        ok = check('porážka po pokračování: Porážka, Naše velitelství padlo, bez tlačítka', m['mt'] == 'Porážka' and 'padlo' in m['ms'] and not m['btn'], ok)
        pg.close()

        # kontrola: bez pokračování se hra po HOLD ukončuje obsazením (a pak lze znovu volit)
        pg = new_page(ctx)
        start_battle(pg)
        r = to_sector_win(pg)
        m = pg.evaluate(MB)
        ok = check('nový start: SECOFF je po newGame false a obsazení opět končí hru', r['state'] == 'over' and m['btn'] and pg.evaluate("()=>window.__game.SECOFF") is False, ok)
        pg.close()

        # kampaň
        pg = new_page(ctx)
        start_battle(pg)
        pg.evaluate("()=>window.__game.campFake()")
        r = to_sector_win(pg)
        c1 = pg.evaluate("()=>JSON.stringify(window.__game.CAMP)")
        raw1 = pg.evaluate("()=>localStorage.getItem('pp_camp')")
        m = pg.evaluate(MB)
        print('K1:', r, c1, m)
        ok = check('kampaň: obsazení zapsalo postup, tlačítko Pokračovat je', r['state'] == 'over' and '"done":[0]' in c1 and m['btn'], ok)
        click(pg, '#mb [data-act=secoff]')
        pg.evaluate("()=>window.__game.step(1/30,3)")
        pg.evaluate("()=>window.__game.mpTestEnd(0)")   # porážka po pokračování
        m = pg.evaluate(MB)
        raw2 = pg.evaluate("()=>localStorage.getItem('pp_camp')")
        c2 = pg.evaluate("()=>JSON.stringify(window.__game.CAMP)")
        print('K2:', m, raw2 == raw1)
        ok = check('kampaň: po porážce Porážka, postup zůstal (done [0]), nic nepřepsáno', m['mt'] == 'Porážka' and '"done":[0]' in c2 and raw2 == raw1 and 'zůstává' in m['html'], ok)
        pg.close()

        # kampaň: pozdější vítězství zničením uloží hrdinu (xp), postup misí (done) se nemění
        pg = new_page(ctx)
        start_battle(pg)
        pg.evaluate("()=>window.__game.campFake()")
        to_sector_win(pg)
        click(pg, '#mb [data-act=secoff]')
        pg.evaluate("()=>{window.__game.step(1/30,3);window.__game.HERO[0].xp=777;}")
        pg.evaluate("()=>window.__game.mpTestEnd(1)")
        cc = pg.evaluate("()=>window.__game.CAMP")
        print('K3:', cc)
        ok = check('kampaň: vítězství zničením uložilo hrdinu a nezměnilo done', cc['done'] == [0] and cc['hero']['xp'] == 777, ok)
        pg.close()
        # cesty: stop během dlouhého hledání a pak útok
        pg = new_page(ctx)
        start_battle(pg)
        r = pg.evaluate(PEND)
        print('P:', r)
        ok = check('cesta: hledání bylo rozpracované při stopu', r.get('long') is True, ok)
        ok = check('cesta: po stopu a útoku se jednotka do 60 ticků rozjede (pending false, má cestu)', not r.get('err') and r['pending'] is False and r['path'] > 0 and r['moved'] > 1 and r['k'] < 60, ok)
        pg.close()
        b.close()
    ok = check('žádné chyby v konzoli', not errs, ok)
    for e in errs:
        print(e)
    print('VÍTĚZSTVÍ:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
