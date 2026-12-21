"""Beta2: popisky tlačítek staveb a výroby (bublina #ptip, viditelný název) a karta budovy města vlevo (#bcard, 70-ui-mlha-sektory). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_popisky.py

  a) tlačítko stavby má viditelný název, po najetí se objeví bublina s popisem, cenou a klávesou; bublina neruší mřížku 5 sloupců;
  b) výběr panelového domu RÚIAN otevře kartu s rokem, podlažími a popisem; křížek a Esc kartu zavřou;
  c) výběr budovy dominanty ukáže jméno a popis dominanty;
  d) dotyk 800×600: první ťuknutí jen ukáže kartu (nic se nestaví), „Postavit“ stavbu spustí.
Snímky: tests/out/popisky/.
"""
import os, sys, json, time
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'popisky')
os.makedirs(OUT, exist_ok=True)
STMESTO = [1192, -10992, 2000]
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


def start(b, w, h, touch):
    ctx = b.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': STMESTO, 'ws': 'stmesto'}
    pg.goto(BASE + TEST.replace(os.sep, '/') + boot(bt))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true;window.__game.HUMAN[1]=true}")
    return ctx, pg


FIND = """()=>{
  const R=MAP2.B.rec,o={};
  let best=null;
  for(const b of BINFO){if(b.dead||b.ru===undefined||b.zlm!==undefined||b.lm!==undefined)continue;const r=m2Rec(b.ru);
    if(r.panel&&r.rok>1950&&r.podlazi>=6&&Math.abs(b.x)<1200&&Math.abs(b.z)<1200&&(!best||r.podlazi>m2Rec(best.ru).podlazi))best=b;}
  o.panel=best?best.bi:-1;
  const d=BINFO.find(b=>!b.dead&&b.zlm!==undefined&&ZONES[b.zlm].id==='staromestske_namesti');
  o.dom=d?d.bi:-1;
  return o;}"""


def shot(pg, name):
    for _ in range(3):
        try:
            pg.screenshot(path=os.path.join(OUT, name), timeout=60000)
            return
        except Exception as e:   # SwiftShader občas snímek nezvládne, test na něm nestojí
            print('  (snímek %s se nepovedl: %s)' % (name, str(e)[:60]))
            time.sleep(1.5)


def card(pg):
    return pg.evaluate("()=>{const c=document.getElementById('bcard');return c&&getComputedStyle(c).display!=='none'?c.innerText:null}")


def main(b):
    print('a) tlačítka staveb: název a bublina')
    ctx, pg = start(b, 1280, 800, False)
    r = pg.evaluate("""()=>[...document.querySelectorAll('#buildRow button')].map(b=>{const n=b.querySelector('.nm'),r=n.getBoundingClientRect(),br=b.getBoundingClientRect();
      return {t:b.dataset.type,nm:n.textContent,w:r.width,h:r.height,over:n.scrollWidth>n.clientWidth,bw:br.width,x:br.left}})""")
    check(len(r) >= 10 and all(q['w'] > 8 and q['h'] > 5 for q in r), 'všech %d tlačítek staveb má viditelný název (např. %s)' % (len(r), ', '.join(q['nm'] for q in r[:4])))
    cols = len(set(round(q['x']) for q in r))
    check(cols == 5, 'mřížka má pořád 5 sloupců (%d)' % cols)
    pg.hover('#buildRow button[data-type=barracks]')
    pg.wait_for_timeout(600)
    t = pg.evaluate("()=>{const e=document.getElementById('ptip');return e&&getComputedStyle(e).display!=='none'?e.innerText:null}")
    print('   bublina:', (t or '').replace('\n', ' | ')[:300])
    check(t and 'Kasárna' in t and '300' in t and 'Cena' in t and 'Zdraví' in t, 'bublina ukáže název, popis, parametry a cenu')
    shot(pg, 'panel_staveb_tooltip.png')
    pg.mouse.move(600, 300)
    pg.wait_for_timeout(300)
    check(pg.evaluate("()=>getComputedStyle(document.getElementById('ptip')).display")=='none', 'po odjetí bublina zmizí')
    # zamčené: radar vyžaduje? tank vyžaduje Kasárna – bublina vysvětlí
    pg.hover('#buildRow button[data-type=factory]')
    pg.wait_for_timeout(600)
    t2 = pg.evaluate("()=>document.getElementById('ptip').innerText")
    check('Zamčeno' in t2 or 'Chybí' in t2 or 'Vyžaduje' in t2, 'bublina u stavby s požadavkem vysvětlí podmínku: %s' % t2.replace('\n', ' | ')[-120:])
    pg.mouse.move(600, 300)

    print('b) karta budovy města')
    ids = pg.evaluate(FIND)
    print('   ', ids)
    check(ids['panel'] >= 0 and ids['dom'] >= 0, 'nalezen panelový dům i budova dominanty')
    pg.evaluate("i=>{window.__game.setSel([BINFO[i]])}", ids['panel'])
    pg.wait_for_timeout(300)
    c = card(pg)
    print('   karta:', (c or '').replace('\n', ' | '))
    check(c and 'Rok výstavby' in c and 'Podlaží' in c and 'Panelový' in c, 'karta panelového domu má rok, podlaží a popis')
    check('Pěchota' in (c or '') or 'Obsadit' in (c or ''), 'popis obsahuje herní dopad (obsazení)')
    shot(pg, 'karta_panelak.png')
    pg.click('#bcard .bcx')
    check(card(pg) is None, 'křížek kartu zavře')
    pg.evaluate("i=>{window.__game.setSel([]);window.__game.setSel([BINFO[i]])}", ids['panel'])
    pg.wait_for_timeout(200)
    check(card(pg) is not None, 'nový výběr kartu znovu otevře')
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(200)
    check(card(pg) is None, 'Esc kartu zavře')

    print('c) dominanta')
    pg.evaluate("i=>{window.__game.setSel([BINFO[i]])}", ids['dom'])
    pg.wait_for_timeout(300)
    c = card(pg)
    print('   karta:', (c or '').replace('\n', ' | '))
    check(c and 'Staroměstské náměstí' in c and 'orloj' in c.lower() and 'Zóna' in c, 'karta dominanty: jméno, popis a bonus zóny')
    shot(pg, 'karta_dominanta.png')
    pg.evaluate("()=>{window.__game.setSel([])}")
    pg.wait_for_timeout(200)
    check(card(pg) is None, 'zrušení výběru kartu schová')
    ctx.close()

    print('d) dotyk 800×600')
    ctx, pg = start(b, 800, 600, True)
    sel = '#buildRow button[data-type=barracks]'
    if not pg.is_visible(sel):
        pg.tap('#tbBuild')   # na dotyku je řada staveb schovaná za tlačítkem Stavět
        pg.wait_for_timeout(300)
    pg.tap(sel)
    pg.wait_for_timeout(400)
    t = pg.evaluate("()=>{const e=document.getElementById('ptip');return e&&getComputedStyle(e).display!=='none'?e.innerText:null}")
    check(t and 'Postavit' in t, 'první ťuknutí ukáže kartu s tlačítkem Postavit (%s)' % (t or '')[:60].replace('\n', ' '))
    check(not pg.evaluate("()=>typeof placing!=='undefined'&&!!placing"), 'první ťuknutí nic nezačalo stavět')
    shot(pg, 'mobil_800x600.png')
    pg.tap('#ptip .ptgo')
    pg.wait_for_timeout(400)
    check(pg.evaluate("()=>typeof placing!=='undefined'&&!!placing"), 'tlačítko Postavit spustí umístění stavby')
    ids = pg.evaluate(FIND)
    pg.evaluate("()=>{clearPending();cancelPlace()}")
    pg.evaluate("i=>{window.__game.setSel([BINFO[i]])}", ids['panel'])
    pg.wait_for_timeout(300)
    shot(pg, 'mobil_karta.png')
    check(card(pg) is not None, 'na dotyku se karta budovy otevře')
    ctx.close()


def run():
    global ok
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        main(b)
        b.close()
    check(not errs, 'žádné chyby v konzoli' + (': ' + '; '.join(errs[:4]) if errs else ''))


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)
