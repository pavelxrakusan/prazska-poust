"""Menu a dialogy se vejdou do okna bez posuvníku (1280x720, 1366x768, 1440x900, 1920x1080, tablet 1024x768 naležato). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/menu_fit.py [--only 1280x720]

Pro každou velikost projde záložky menu (úvod, rychlá bitva, kampaň bez/s postupem, mapa Praha 12 / Celá Praha, hra pro dva, jak hrát, vzkazy,
nastavení), po spuštění bitvy pozastavené menu, obrazovku výsledku, kartu budovy a panel nastavení. Kontroluje:
  - panel #mpane, boční nabídka #mside a dokument nemají svislé posouvání (scrollHeight <= clientHeight + 1); vnitřní oblasti s data-scroll smí
    posouvat sami sebe (dlouhé seznamy), ale musí být celé v panelu;
  - všechna viditelná tlačítka a odkazy v panelu leží celá v okně i v panelu (mimo vnitřní oblasti data-scroll).
Snímky: tests/out/menu_fit/<velikost>_<záložka>.jpg. Na telefonu (výška < 600, portrét < 700) je posouvání panelu povolené, tam se netestuje.
"""
import os, sys, json, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'menu_fit')
os.makedirs(OUT, exist_ok=True)
VPS = [(1280, 720), (1366, 768), (1440, 900), (1920, 1080), (1024, 768)]
if '--only' in sys.argv:
    o = sys.argv[sys.argv.index('--only') + 1]
    VPS = [v for v in VPS if '%dx%d' % v == o]
errs = []
fails = []
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)

MEASURE = """()=>{
  const r=[],vw=innerWidth,vh=innerHeight,P=document.getElementById('mpane'),S=document.getElementById('mside');
  const out={};
  const se=document.scrollingElement;
  out.doc=[se.scrollHeight,se.clientHeight];
  out.docw=[se.scrollWidth,se.clientWidth];
  const vis=e=>{const c=getComputedStyle(e);if(c.display==='none'||c.visibility==='hidden')return false;const b=e.getBoundingClientRect();return b.width>0&&b.height>0;};
  const modal=document.getElementById('modal');
  const root=(modal&&!modal.classList.contains('hide'))?P:null;
  if(root){
    out.pane=[P.scrollHeight,P.clientHeight];out.panew=[P.scrollWidth,P.clientWidth];
    out.side=[S.scrollHeight,S.clientHeight];
    const pb=P.getBoundingClientRect(),bad=[];
    root.querySelectorAll('button,a[href],select,input,textarea,#go').forEach(e=>{
      if(!vis(e))return;if(e.closest('[data-scroll]'))return;
      const b=e.getBoundingClientRect(),n=(e.id?'#'+e.id:e.tagName.toLowerCase()+(e.dataset&&Object.keys(e.dataset)[0]?'['+Object.keys(e.dataset)[0]+']':''))+':'+(e.textContent||'').trim().slice(0,24);
      if(b.left<-1||b.top<-1||b.right>vw+1||b.bottom>vh+1||b.bottom>pb.bottom+1||b.top<pb.top-1)bad.push(n+' ['+Math.round(b.top)+'..'+Math.round(b.bottom)+']');});
    out.bad=bad.slice(0,6);
    const nb=[];document.querySelectorAll('#mnav .mn').forEach(e=>{if(!vis(e))return;const b=e.getBoundingClientRect();if(b.bottom>vh+1||b.bottom>S.getBoundingClientRect().bottom+1)nb.push(e.textContent.trim().slice(0,16));});
    out.navbad=nb;
    out.scr=[];P.querySelectorAll('[data-scroll]').forEach(e=>{const b=e.getBoundingClientRect();out.scr.push([e.id||e.className,Math.round(b.bottom-pb.bottom)]);});
  }
  return out;}"""

MEASURE_OV = """sel=>{
  const vw=innerWidth,vh=innerHeight,E=document.querySelector(sel);if(!E)return {missing:1};
  const out={},se=document.scrollingElement;out.doc=[se.scrollHeight,se.clientHeight];
  const b=E.getBoundingClientRect();out.box=[Math.round(b.top),Math.round(b.bottom),vh];out.pane=[E.scrollHeight,E.clientHeight];
  out.inview=b.left>=-1&&b.top>=-1&&b.right<=vw+1&&b.bottom<=vh+1;
  return out;}"""


def tag(w, h):
    return '%dx%d' % (w, h)


def verdict(vp, name, m, extra_ok=True):
    problems = []
    if m.get('missing'):
        problems.append('prvek chybí')
    d = m.get('doc')
    if d and d[0] > d[1] + 1:
        problems.append('dokument %d>%d' % tuple(d))
    dw = m.get('docw')
    if dw and dw[0] > dw[1] + 1:
        problems.append('dokument vodorovně %d>%d' % tuple(dw))
    p = m.get('pane')
    if p and p[0] > p[1] + 1:
        problems.append('panel %d>%d' % tuple(p))
    pw = m.get('panew')
    if pw and pw[0] > pw[1] + 1:
        problems.append('panel vodorovně %d>%d' % tuple(pw))
    s = m.get('side')
    if s and s[0] > s[1] + 1:
        problems.append('nabídka %d>%d' % tuple(s))
    if m.get('bad'):
        problems.append('tlačítka mimo: ' + ', '.join(m['bad']))
    if m.get('navbad'):
        problems.append('nabídka mimo: ' + ', '.join(m['navbad']))
    if m.get('scr'):
        for n, over in m['scr']:
            if over > 1:
                problems.append('vnitřní oblast %s přesahuje panel o %d' % (n, over))
    if m.get('inview') is False:
        problems.append('mimo okno %s' % (m.get('box'),))
    if not extra_ok:
        problems.append('chybí očekávaný prvek')
    print(('  OK      ' if not problems else '  SELHALO ') + '%s %s%s' % (vp, name, '' if not problems else ': ' + '; '.join(problems)))
    sys.stdout.flush()
    if problems:
        fails.append((vp, name, '; '.join(problems)))


def shot(pg, vp, name):
    for _ in range(3):
        try:
            pg.screenshot(path=os.path.join(OUT, '%s_%s.jpg' % (vp, name)), type='jpeg', quality=70, timeout=60000)
            return
        except Exception as e:
            print('  (snímek %s_%s se nepovedl: %s)' % (vp, name, str(e)[:60]))
            time.sleep(1.5)


def settle(pg):
    pg.wait_for_timeout(250)


def check_menu(pg, vp, name, js=None):
    if js:
        pg.evaluate(js)
        settle(pg)
    m = pg.evaluate(MEASURE)
    verdict(vp, name, m)
    shot(pg, vp, name)


FAKE_ROWS = "()=>{FORUM.rows=[];for(let i=0;i<14;i++)FORUM.rows.push({id:'m'+i,user_id:'u'+i,nick:'Hráč '+i,kind:['pripominka','chyba','napad','jine'][i%4],body:'Testovací vzkaz číslo '+i+'. '.repeat(1)+'Dlouhý text, který se zalomí na víc řádků, aby seznam vzkazů nešel vměstnat do panelu.',reply_to:null,created_at:new Date(Date.now()-i*3600000).toISOString()});renderForum();}"


def menu_phase(pg):
    for (w, h) in VPS:
        vp = tag(w, h)
        pg.set_viewport_size({'width': w, 'height': h})
        pg.evaluate("()=>{try{localStorage.removeItem('pp2_camp2');}catch(e){};CAMP2=null;campSync();SB.s=null;}")
        settle(pg)
        pg.evaluate("()=>mtab('home')"); settle(pg)
        check_menu(pg, vp, 'home')
        check_menu(pg, vp, 'skirm', "()=>document.querySelector('#mnav [data-tab=skirm]').click()")
        check_menu(pg, vp, 'camp_nova', "()=>{C2SUB='map';document.querySelector('#mnav [data-tab=camp]').click()}")
        check_menu(pg, vp, 'camp_nova_mise', "()=>{C2SUB='city';renderCamp();}")
        check_menu(pg, vp, 'camp_nova_ucet', "()=>{C2SUB='hero';renderCamp();C2SUB='map';}")
        pg.evaluate("()=>{CAMP2=camp2New('pra');camp2Save();campSync();C2SUB='map';mtab('camp')}"); settle(pg)
        check_menu(pg, vp, 'camp_praha12', "()=>{C2VIEW='o';C2SEL=null;renderCamp();}")
        check_menu(pg, vp, 'camp_cela', "()=>{C2VIEW='w';C2SEL=null;renderCamp();}")
        for sub in ('city', 'hero', 'list'):
            check_menu(pg, vp, 'camp_' + sub, "()=>{C2SUB='%s';renderCamp();}" % sub)
        pg.evaluate("()=>{C2SUB='map';}")
        check_menu(pg, vp, 'mp', "()=>document.getElementById('mpnav').click()")
        check_menu(pg, vp, 'help', "()=>document.querySelector('#mnav [data-tab=help]').click()")
        hn = pg.evaluate("()=>document.querySelectorAll('#mb [data-help]').length")
        if hn:   # Jak hrát rozdělené na stránky: projde všechny
            for i in range(hn):
                check_menu(pg, vp, 'help_%d' % (i + 1), "()=>document.querySelectorAll('#mb [data-help]')[%d].click()" % i)
        check_menu(pg, vp, 'forum', "()=>document.querySelector('#mnav [data-tab=forum]').click()")
        check_menu(pg, vp, 'forum_vzkazy', FAKE_ROWS)
        check_menu(pg, vp, 'forum_prihlaseny', "()=>{SB.s={access_token:'x',refresh_token:'x',exp:Date.now()+1e7,uid:'u1',email:'a@b.cz',nick:'Test'};renderForum();}")
        pg.evaluate("()=>{SB.s=null}")
        check_menu(pg, vp, 'set', "()=>document.querySelector('#mnav [data-tab=set]').click()")


def battle_phase(b):
    ctx = b.new_context(viewport={'width': 1280, 'height': 720})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': [1192, -10992, 2000], 'ws': 'stmesto'}
    pg.goto(BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt, separators=(',', ':'))))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    menu_phase_pg = pg
    menu_phase(menu_phase_pg)
    # po spuštění bitvy: pozastavené menu, výsledek, karta budovy, panel nastavení
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    for (w, h) in VPS:
        vp = tag(w, h)
        pg.set_viewport_size({'width': w, 'height': h})
        pg.evaluate("()=>{if(document.getElementById('modal').className!=='hide'){hideMenu();state='play';}}")
        pg.evaluate("()=>{openMenu()}"); settle(pg)
        check_menu(pg, vp, 'pause')
        pg.evaluate("()=>{resumeGame()}")
        settle(pg)
        pg.evaluate("()=>{document.getElementById('optp').classList.add('open');}")
        settle(pg)
        m = pg.evaluate(MEASURE_OV, '#optp')
        verdict(vp, 'optp', m)
        shot(pg, vp, 'optp')
        pg.evaluate("()=>{document.getElementById('optp').classList.remove('open');}")
        pg.evaluate("()=>{const g=window.__game;g.setSel([BINFO.find(b=>!b.dead&&b.ru!==undefined)]);}")
        settle(pg)
        m = pg.evaluate(MEASURE_OV, '#bcard')
        if not m.get('missing') and pg.evaluate("()=>getComputedStyle(document.getElementById('bcard')).display!=='none'"):
            verdict(vp, 'bcard', m)
            shot(pg, vp, 'bcard')
        pg.evaluate("()=>{window.__game.setSel([])}")
        pg.evaluate("()=>{document.body.classList.add('mp');document.body.classList.remove('mpplay');document.getElementById('mpsttx').textContent='Hra založena. Pošli soupeři odkaz.';document.getElementById('mpgo').disabled=false;}")
        settle(pg)
        verdict(vp, 'mp_lobby', pg.evaluate(MEASURE_OV, '#mpst'))
        shot(pg, vp, 'mp_lobby')
        pg.evaluate("()=>{document.body.classList.remove('mp')}")
        pg.evaluate("()=>{toggleHelp()}")
        settle(pg)
        verdict(vp, 'help_hud', pg.evaluate(MEASURE_OV, '#help .hc'))
        shot(pg, vp, 'help_hud')
        pg.evaluate("()=>{toggleHelp()}")
    for (w, h) in VPS:
        vp = tag(w, h)
        pg.set_viewport_size({'width': w, 'height': h})
        pg.evaluate("()=>{state='play';window.__game.endGame(true,'sectors')}"); settle(pg)
        check_menu(pg, vp, 'res_vitezstvi')
        pg.evaluate("()=>{state='play';window.__game.endGame(false,'x')}"); settle(pg)
        check_menu(pg, vp, 'res_porazka')
    ctx.close()


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        battle_phase(b)
        b.close()


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        main()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print()
    if errs:
        print('Chyby v konzoli:', '; '.join(errs[:5]))
    if fails:
        print('SELHÁNÍ (%d):' % len(fails))
        for f in fails:
            print('  %-10s %-18s %s' % f)
    print('VÝSLEDEK:', 'OK' if not fails and not errs else 'SELHALO')
    sys.exit(0 if not fails and not errs else 1)
