"""Novinky a deník změn (v13.15): blok „NOVINKY“ v js/85-menu-mp.js, changelog.json, odznak pp_seenver. Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_novinky.py

Kontroly: changelog.json platný a seřazený, první položka <= BUILD; panel Novinky z nav i z patičky; odznak po změně pp_seenver
(první spuštění jen uloží, stará verze ukáže, po otevření zmizí); text přes esc(); selhání načtení = hláška; mobil; konzole bez chyb.
"""
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

ok = True
errs = []
T0 = time.time()
OUT = os.path.join(smoke.ROOT, 'tests', 'out', 'novinky')
os.makedirs(OUT, exist_ok=True)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def new_page(b, seen, w=1280, h=800, cl=None):
    ctx = b.new_context(viewport={'width': w, 'height': h})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    init = "try{localStorage.setItem('pp_q','high')}catch(e){}"
    if seen == 'none':
        init += "try{localStorage.removeItem('pp_seenver')}catch(e){}"
    elif seen:
        init += "try{if(!sessionStorage.getItem('pp_t')){localStorage.setItem('pp_seenver','%s');sessionStorage.setItem('pp_t','1')}}catch(e){}" % seen
    pg.add_init_script(init)
    pg.route(BASE + '**', smoke.serve)
    if cl is not None:
        pg.route('**/changelog.json', cl)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text))
          if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false&&typeof MREADY!=='undefined'&&MREADY", 300)
    return ctx, pg


def vn(v):
    import re
    m = re.match(r'(\d+)(?:\.(\d+))?', v)
    return int(m.group(1)) * 1000 + int(m.group(2) or 0) if m else 0


def main():
    data = json.load(open(os.path.join(smoke.ROOT, 'changelog.json'), encoding='utf-8'))
    print('1) changelog.json')
    check(isinstance(data, list) and len(data) >= 15, 'seznam verzí (%d)' % len(data))
    check(all(isinstance(x.get('v'), str) and isinstance(x.get('t'), str) and x.get('d') and 2 <= len(x['i']) <= 6 for x in data), 'každá verze má v, d, t a 2-6 bodů')
    check(all(vn(data[k]['v']) > vn(data[k + 1]['v']) for k in range(len(data) - 1)), 'od nejnovější')
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        print('2) první spuštění a panel')
        ctx, pg = new_page(b, 'none')
        build = pg.evaluate('()=>BUILD')
        check(vn(data[0]['v']) <= vn(build), 'nejnovější položka %s <= BUILD %s' % (data[0]['v'], build))
        pg.wait_for_timeout(2500)
        check(pg.evaluate("()=>!!document.getElementById('newsPop')&&document.getElementById('newsPop').textContent.indexOf('Verze')>=0"), 'první spuštění ukáže kartu s aktuální verzí')
        check(pg.evaluate("()=>document.getElementById('newsS').textContent.indexOf('v')===0"), 'podtitulek Novinky = aktuální verze')
        pg.evaluate("()=>document.querySelector('#newsPop [data-np=ok]').click()")
        check(pg.evaluate("()=>!document.getElementById('newsPop')&&localStorage.getItem('pp_seenver')") == build, 'po zavření karty uloženo pp_seenver')
        check(pg.evaluate("()=>document.getElementById('newsBd').hidden") is True, 'první spuštění bez odznaku')
        foot = pg.evaluate("()=>document.getElementById('verlk').textContent")
        check(foot.startswith('Verze ' + build) and '·' in foot, 'patička: %r' % foot)
        pg.evaluate("()=>document.getElementById('verlk').click()")
        pg.wait_for_timeout(600)
        t = pg.evaluate("()=>({mt:document.getElementById('mt').textContent,mb:document.getElementById('mb').innerText,n:document.querySelectorAll('#mb .nwv').length})")
        check(t['mt'] == 'Novinky' and t['n'] == len(data), 'klik na patičku otevře panel (%d verzí)' % t['n'])
        check(data[0]['t'] in t['mb'] and 'v12.0' in t['mb'], 'obsahuje texty verzí')
        pg.screenshot(path=os.path.join(OUT, 'novinky.png'))
        ctx.close()

        print('3) odznak po aktualizaci')
        ctx, pg = new_page(b, '13.0')
        bd = pg.evaluate("()=>({h:document.getElementById('newsBd').hidden,t:document.getElementById('newsBd').textContent})")
        check(bd['h'] is False and build in bd['t'], 'odznak: %r' % bd['t'])
        pg.screenshot(path=os.path.join(OUT, 'odznak.png'))
        pg.evaluate("()=>document.querySelector('#mnav [data-tab=news]').click()")
        pg.wait_for_timeout(600)
        check(pg.evaluate("()=>document.getElementById('newsBd').hidden") is True, 'po otevření odznak zmizí')
        check(pg.evaluate("()=>localStorage.getItem('pp_seenver')") == build, 'pp_seenver = BUILD')
        check(pg.evaluate("()=>document.querySelectorAll('#mb .nwv.cur').length") <= 1, 'aktuální verze zvýrazněna jen jednou')
        ctx.close()

        print('4) text přes esc()')
        evil = json.dumps([{'v': '13.0', 'd': '2027-01-01', 't': '<img src=x onerror=alert(1)>', 'i': ['<b>tučně</b>', 'b']}])
        ctx, pg = new_page(b, None, cl=lambda r: r.fulfill(status=200, content_type='application/json', body=evil))
        pg.evaluate("()=>showMenu('news')")
        pg.wait_for_timeout(600)
        check(pg.evaluate("()=>document.querySelectorAll('#mb img,#mb li b').length") == 0 and '<b>tučně</b>' in pg.evaluate("()=>document.getElementById('mb').innerText"), 'HTML z dat se neinterpretuje')
        ctx.close()

        print('5) selhání načtení a mobil')
        ctx, pg = new_page(b, None, w=390, h=780, cl=lambda r: r.fulfill(status=404, body='x'))
        pg.evaluate("()=>showMenu('news')")
        pg.wait_for_timeout(600)
        check('Deník změn se nepodařilo načíst.' in pg.evaluate("()=>document.getElementById('mb').innerText"), 'hláška při 404')
        ctx.close()
        ctx, pg = new_page(b, None, w=390, h=780)
        pg.evaluate("()=>showMenu('news')")
        pg.wait_for_timeout(600)
        m = pg.evaluate("()=>{let s=document.getElementById('mb'),best=0,els=[];while(s){els.push(s);s=s.parentElement;}for(const e of els){const o=e.scrollTop;e.scrollTop=o+200;if(e.scrollTop>o){best=1;e.scrollTop=o;break;}}return {sc:best,d:els.map(e=>(e.id||e.tagName)+':'+e.scrollHeight+'/'+e.clientHeight+'/'+getComputedStyle(e).overflowY).join(' '),w:document.documentElement.scrollWidth,iw:innerWidth}}")
        check(m['sc'] == 1, 'panel na mobilu je posuvný ' + m['d'])
        check(m['w'] <= m['iw'] + 1, 'bez vodorovného přetékání')
        pg.screenshot(path=os.path.join(OUT, 'mobil.png'))
        ctx.close()
        b.close()


def run():
    smoke.build_test_copy()
    try:
        main()
    finally:
        t = os.path.join(smoke.ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)


run()
print('chyby v konzoli: %d' % len(errs))
for e in errs[:20]:
    print('   ', e[:300])
check(not errs, 'žádné chyby JS v konzoli')
print('doba běhu: %.0f s' % (time.time() - T0))
print('OK' if ok else 'SELHALO')
sys.exit(0 if ok else 1)
