"""Beta2 UI fáze U2 (HUD bitvy): snímky a kontroly rozvržení. Desktop 1440×900 a dotyk 640×900 a 900×420.
Stavy: nic nevybráno, pěchota (více jednotek), budova s výcvikem (záložky), velitel + strom dovedností, rádio, mise s cíli.
Výstup: tests/out/ui_u2/*.png. Kontroly: HUD dole ≤ 22 % výšky, minimapa se nepřekrývá s panelem, horní lišta se vejde, žádné chyby v konzoli.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/ui_u2_shots.py [--page beta2/index.html]
"""
import os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUT = os.path.join(ROOT, 'tests', 'out', 'ui_u2')
os.makedirs(OUT, exist_ok=True)
errs = []
ok = True


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def shot(pg, name):
    pg.wait_for_timeout(700)
    pg.screenshot(path=os.path.join(OUT, name))


GEOM = """()=>{const r=id=>{const e=document.getElementById(id);if(!e)return null;const b=e.getBoundingClientRect();return {l:b.left,t:b.top,r:b.right,b:b.bottom,w:b.width,h:b.height,vis:getComputedStyle(e).visibility!=='hidden'&&getComputedStyle(e).display!=='none'}};
  return {vw:innerWidth,vh:innerHeight,panel:r('panel'),mini:r('mini'),top:r('top'),res:document.querySelector('#top .hg').getBoundingClientRect().right,
    ow:document.documentElement.scrollWidth}}"""

SETUP = """()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
  g.credits[0]=3000;g.cam.x=hq.x;g.cam.z=hq.z+40;g.cam.dist=170;
  window.__u2={hq:hq,sol:[],bar:null};
  for(let i=0;i<9;i++){const u=g.spawn(i<6?'soldier':(i<8?'rocket':'medic'),0,hq.x+30+(i%5)*5,hq.z+34+Math.floor(i/5)*5);window.__u2.sol.push(u);}
  const b=g.spawn('barracks',0,hq.x-50,hq.z+30);b.prog=1;window.__u2.bar=b;g.step(0.1,1);}"""


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        for tag, vp, touch in (('d', (1440, 900), False), ('n', (640, 900), True), ('l', (900, 420), True)):
            ctx = b.new_context(viewport={'width': vp[0], 'height': vp[1]}, has_touch=touch, is_mobile=touch)
            pg = ctx.new_page()
            pg.set_default_timeout(300000)
            pg.add_init_script(smoke.SEED_JS)
            pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_vycvik','1')}catch(e){}")
            pg.route(BASE + '**', smoke.serve)
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
            pg.goto(BASE + TEST.replace(os.sep, '/'))
            wait_js(pg, "document.getElementById('go').disabled===false", 300)
            pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
            wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
            pg.evaluate("()=>{window.__game.paused=true}")
            pg.evaluate(SETUP)
            pg.wait_for_timeout(1500)
            # 1. nic nevybráno
            shot(pg, '%s_01_nic.png' % tag)
            g = pg.evaluate(GEOM)
            hud_top = min(g['panel']['t'], g['mini']['t']) if not touch else g['panel']['t']
            frac = (g['vh'] - hud_top) / g['vh']
            check(touch or frac <= 0.22, '%s: HUD dole zabírá %.1f %% výšky (limit 22 %% na desktopu)' % (tag, frac * 100))
            check(g['res'] <= g['vw'] + 1, '%s: první skupina horní lišty se vejde (right %d, šířka %d)' % (tag, g['res'], g['vw']))
            check(g['ow'] <= g['vw'] + 1, '%s: bez vodorovného přetečení (%d)' % (tag, g['ow']))
            if not touch:
                check(g['mini']['r'] <= g['panel']['l'] + 1, '%s: minimapa se nepřekrývá s panelem' % tag)
                check(abs(g['mini']['h'] - g['mini']['w']) < 1.5, '%s: minimapa je čtverec' % tag)
            else:
                check(not (g['mini']['b'] > g['panel']['t'] and g['mini']['r'] > g['panel']['l'] and g['mini']['t'] < g['panel']['b']), '%s: minimapa se nepřekrývá s panelem' % tag)
            # 2. pěchota
            pg.evaluate("()=>{const g=window.__game;g.setSel(window.__u2.sol)}")
            pg.wait_for_timeout(500)
            shot(pg, '%s_02_pechota.png' % tag)
            n = pg.evaluate("()=>document.querySelectorAll('#selgrid .sc').length")
            check(n == 9, '%s: mřížka výběru má 9 ikon (%s)' % (tag, n))
            # 3. budovy s výcvikem
            pg.evaluate("()=>{const g=window.__game;g.setSel([window.__u2.bar])}")
            pg.wait_for_timeout(500)
            shot(pg, '%s_03_kasarna.png' % tag)
            pg.evaluate("()=>{const g=window.__game;g.setSel([window.__u2.hq])}")
            pg.wait_for_timeout(500)
            shot(pg, '%s_04_velitelstvi.png' % tag)
            if not touch:
                tabs = pg.evaluate("()=>({on:document.getElementById('panel').classList.contains('tabs'),cls:document.getElementById('btns').className})")
                check(tabs['on'], '%s: u velitelství jsou záložky Výroba/Stavby (%s)' % (tag, tabs))
                pg.evaluate("()=>document.querySelector('#btabs [data-bt=train]').click()")
                pg.wait_for_timeout(400)
                shot(pg, '%s_05_velitelstvi_vyroba.png' % tag)
            # 4. velitel + strom
            pg.evaluate("""()=>{const g=window.__game,hq=window.__u2.hq,HS=g.HERO[0];HS.rec=true;const h=g.spawn('hero',0,hq.x+30,hq.z+25);g.setSel([h]);
              g.heroXP(0,1500);['A1','B1','C1'].forEach(id=>g.treeLearn(0,id));g.step(0.1,1);}""")
            pg.wait_for_timeout(600)
            shot(pg, '%s_06_velitel.png' % tag)
            if not touch:
                pg.evaluate("()=>window.__game.toggleTree(true)")
                pg.wait_for_timeout(600)
                shot(pg, '%s_07_strom.png' % tag)
                pg.evaluate("()=>window.__game.toggleTree(false)")
            # 5. rádio
            pg.evaluate("""()=>{msg('📻 Velitelství: dorazily posily, drž pozice u mostu.',9000);msg('Poručík Horák: „Za mnou, pohyb!“',9000);
              msg('⚠ Nepřítel útočí ze směru Modřany!',9000);msg('Přesun: klikni na cíl. Esc = zrušit.',9000);}""")
            pg.wait_for_timeout(500)
            shot(pg, '%s_08_radio.png' % tag)
            nrm = pg.evaluate("()=>document.querySelectorAll('#radio .rm').length")
            check(nrm == 4, '%s: rádio ukazuje 4 zprávy (%s)' % (tag, nrm))
            bt = pg.evaluate("()=>document.getElementById('banner').textContent")
            check('Přesun' in bt, '%s: #banner drží poslední hlášku (%s)' % (tag, bt))
            ctx.close() if tag != 'd' else None
            if tag == 'd':
                # 6. mise s cíli (výuková mise)
                pg.evaluate("()=>{const g=window.__game;g.misLoad(g.MISD.find(m=>m.id==='vycvik'))}")
                pg.wait_for_timeout(1500)
                shot(pg, 'd_09_mise.png')
                o = pg.evaluate("()=>({t:document.getElementById('obj').textContent.slice(0,80),g:document.getElementById('goal').textContent})")
                check(len(o['t']) > 5 and o['g'], 'd: cíle mise a cíl v horní liště (%s)' % o)
                pg.evaluate("()=>document.querySelector('#obj .mt').click()")
                pg.wait_for_timeout(500)
                shot(pg, 'd_10_mise_sbalena.png')
                col = pg.evaluate("()=>document.getElementById('obj').classList.contains('col')")
                check(col, 'd: cíle mise se sbalí klikem na záhlaví')
                ctx.close()
        b.close()
    check(not errs, 'bez chyb v konzoli (%s)' % errs[:3])
    return ok


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        r = run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('UI U2 snímky:', 'OK' if r else 'SELHALO')
    sys.exit(0 if r else 1)
