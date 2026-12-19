"""Beta2 UI fáze U1: snímky menu (všechny záložky), načítací obrazovky a bitvy, desktop 1440×900 a úzký dotykový 640×900.
Výstup: tests/out/ui_u1/*.png. Kontroly: viditelný focus, klávesnice, žádné chyby v konzoli, font Archivo načtený.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/ui_u1_shots.py [--page beta2/index.html]
"""
import os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUT = os.path.join(ROOT, 'tests', 'out', 'ui_u1')
os.makedirs(OUT, exist_ok=True)
errs = []
ok = True


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def run():
    global ok
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        for tag, vp, touch in (('d', (1440, 900), False), ('n', (640, 900), True)):
            ctx = b.new_context(viewport={'width': vp[0], 'height': vp[1]}, has_touch=touch, is_mobile=touch)
            pg = ctx.new_page()
            pg.set_default_timeout(300000)
            pg.add_init_script(smoke.SEED_JS)
            pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_vycvik','1')}catch(e){}")
            pg.route(BASE + '**', smoke.serve)
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
            pg.goto(BASE + TEST.replace(os.sep, '/'))
            pg.wait_for_selector('#mnav', state='attached')
            pg.wait_for_timeout(700)
            pg.screenshot(path=os.path.join(OUT, '%s_01_nacitani_a.png' % tag))
            pg.wait_for_timeout(2600)
            pg.screenshot(path=os.path.join(OUT, '%s_02_nacitani_b.png' % tag))
            wait_js(pg, "document.getElementById('go').disabled===false", 300)
            pg.wait_for_timeout(600)
            fam = pg.evaluate("()=>({f:document.fonts.check('800 20px Archivo'),h:getComputedStyle(document.querySelector('.brand h1')).fontFamily,"
                              "b:getComputedStyle(document.body).fontFamily,fs:document.fonts.size})")
            check(fam['f'] and 'Archivo' in fam['h'], '%s: písmo Archivo načtené (%s)' % (tag, fam))
            pg.screenshot(path=os.path.join(OUT, '%s_03_menu_home.png' % tag))
            for i, (name, sel) in enumerate((('camp', '#mnav [data-tab=camp]'), ('skirm', '#mnav [data-tab=skirm]'), ('mp', '#mnav [data-tab=mp]'),
                                             ('help', '#mnav [data-tab=help]'), ('set', '#mnav [data-tab=set]'), ('forum', '#mnav [data-tab=forum]'))):
                smoke.click(pg, sel)
                pg.wait_for_timeout(500)
                pg.screenshot(path=os.path.join(OUT, '%s_%02d_menu_%s.png' % (tag, 4 + i, name)))
            # klávesnice: Tab dojde na tlačítko a má viditelný obrys
            smoke.click(pg, '#mnav [data-tab=skirm]')
            pg.focus('#mnav [data-tab=camp]')
            pg.keyboard.press('Tab')
            fo = pg.evaluate("()=>{var a=document.activeElement,s=getComputedStyle(a);return {id:a.id||a.className,tag:a.tagName,vis:s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>0}}")
            check(fo['vis'], '%s: focus z klávesnice je viditelný (%s)' % (tag, fo))
            pg.screenshot(path=os.path.join(OUT, '%s_10_focus.png' % tag))
            # bitva
            pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
            wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
            pg.wait_for_timeout(2500)
            pg.screenshot(path=os.path.join(OUT, '%s_11_bitva.png' % tag))
            # pauza
            pg.evaluate("()=>{document.getElementById('menuBtn').click()}")
            pg.wait_for_timeout(600)
            pg.screenshot(path=os.path.join(OUT, '%s_12_pauza.png' % tag))
            ov = pg.evaluate("()=>({w:document.documentElement.scrollWidth,iw:innerWidth})")
            check(ov['w'] <= ov['iw'] + 1, '%s: bez vodorovného přetečení stránky (%s)' % (tag, ov))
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
    print('UI U1 snímky:', 'OK' if r else 'SELHALO')
    sys.exit(0 if r else 1)
