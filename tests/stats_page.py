"""Stránka statistik stats/index.html (GoatCounter, bez knihoven). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/stats_page.py

Soubory servíruje Playwright (page.route) na fiktivní adrese, síť do goatcounter je namockovaná (tvary podle https://www.goatcounter.com/api.json).
Pokrývá: bez klíče jen formulář a žádné požadavky, 401 = česká chyba a smazaný klíč, klíč jen v hlavičce Authorization (ne v URL, jen na
prazskapoust.goatcounter.com), výpadek sítě, prázdná data, vykreslení grafu (SVG sloupce) a tabulek, text z API jen jako text (žádné HTML),
Zapomenout klíč, žádné chyby v konzoli. Snímek: tests/out/stats/stats.png (+ stats_mobil.png).
"""
import os, sys, json, mimetypes
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tests', 'out', 'stats')
os.makedirs(OUT, exist_ok=True)
BASE = 'http://pp.test/'
GC = 'prazskapoust.goatcounter.com'
KEY = 'tajnyklic1234567890abcdef'
fails = []


def check(cond, msg):
    print(('OK     ' if cond else 'SELHALO ') + msg)
    if not cond:
        fails.append(msg)


def serve(route):
    u = route.request.url
    if GC in u:
        return None
    path = u[len(BASE):].split('?')[0].split('#')[0] or 'index.html'
    f = os.path.normpath(os.path.join(ROOT, path))
    if not f.startswith(ROOT) or not os.path.isfile(f):
        return route.fulfill(status=404, body='nenalezeno')
    route.fulfill(status=200, body=open(f, 'rb').read(), content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')


def days_mock():
    st = []
    for i in range(30):
        d = '2026-12-%02d' % (i + 1)
        n = [0, 3, 12, 7, 25, 18, 9][i % 7] + (i // 7) * 2
        st.append({'day': d, 'hourly': [0] * 24, 'daily': n})
    return st


MOCK = {
    'stats/total': {'total': 321, 'total_events': 0, 'total_utc': 321, 'stats': days_mock()},
    'stats/hits': {'total': 400, 'more': False, 'hits': [
        {'path_id': 1, 'path': '/prazska-poust/', 'title': 'Pražská poušť', 'event': False, 'count': 300, 'max': 20, 'stats': []},
        {'path_id': 2, 'path': '/prazska-poust/stats/', 'title': '<b>x</b>', 'event': False, 'count': 100, 'max': 9, 'stats': []}]},
    'stats/toprefs': {'more': False, 'stats': [
        {'id': 'a', 'name': 'Facebook', 'count': 120, 'ref_scheme': 'g'},
        {'id': 'b', 'name': '<img src=x onerror=window.__xss=1>', 'count': 40, 'ref_scheme': 'h'},
        {'id': 'c', 'name': '', 'count': 90, 'ref_scheme': 'o'}]},
    'stats/campaigns': {'more': False, 'stats': [
        {'id': 'd', 'name': 'fb', 'count': 60}, {'id': 'e', 'name': 'ig', 'count': 30}, {'id': 'f', 'name': 'linkedin', 'count': 12}]},
    'stats/locations': {'more': False, 'stats': [
        {'id': 'CZ', 'name': 'Czech Republic', 'count': 250}, {'id': 'SK', 'name': 'Slovakia', 'count': 40}, {'id': 'DE', 'name': 'Germany', 'count': 20}]},
    'stats/browsers': {'more': False, 'stats': [
        {'id': 'Chrome', 'name': 'Chrome', 'count': 200}, {'id': 'Safari', 'name': 'Safari', 'count': 90}, {'id': 'Firefox', 'name': 'Firefox', 'count': 31}]},
    'stats/systems': {'more': False, 'stats': [
        {'id': 'Windows', 'name': 'Windows', 'count': 150}, {'id': 'Android', 'name': 'Android', 'count': 100}, {'id': 'macOS', 'name': 'macOS', 'count': 71}]},
    'stats/sizes': {'more': False, 'stats': [
        {'id': 'phone', 'name': 'Phones', 'count': 130}, {'id': 'tablet', 'name': 'Tablets and small laptops', 'count': 41},
        {'id': 'comp', 'name': 'Computer monitors', 'count': 150}]},
}


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get('CHROME') or None,
                              args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1100, 'height': 1000})
        pg = ctx.new_page()
        errs, reqs, mode = [], [], {'m': 'ok'}
        pg.on('console', lambda m: errs.append(m.text) if m.type in ('error', 'warning') else None)
        pg.on('pageerror', lambda e: errs.append(str(e)))

        def gc(route):
            r = route.request
            reqs.append({'url': r.url, 'auth': r.headers.get('authorization')})
            if r.method == 'OPTIONS':
                return route.fulfill(status=200, headers={'access-control-allow-origin': '*', 'access-control-allow-headers': 'authorization'})
            cors = {'access-control-allow-origin': '*'}
            m = mode['m']
            if m == 'net':
                return route.abort()
            if m == 'auth' or r.headers.get('authorization') != 'Bearer ' + KEY:
                return route.fulfill(status=401, headers=cors, content_type='application/json', body='{"error":"unauthorized"}')
            ep = r.url.split('/api/v0/')[1].split('?')[0]
            body = MOCK[ep]
            if m == 'empty':
                body = {'total': 0, 'stats': [], 'hits': [], 'more': False}
            route.fulfill(status=200, headers=cors, content_type='application/json', body=json.dumps(body))

        pg.route('**/*', serve)
        pg.route('https://' + GC + '/**', gc)

        # 1) bez klíče
        pg.goto(BASE + 'stats/index.html')
        pg.wait_for_selector('#keyform', state='visible')
        check(pg.is_hidden('#board'), 'bez klíče se nezobrazí přehled')
        check(not reqs, 'bez klíče žádný požadavek na GoatCounter')
        check('API klíč z GoatCounteru' in pg.inner_text('#keybox'), 'formulář klíče česky')
        check('Read statistics' in pg.text_content('#keybox'), 'návod k vytvoření klíče')
        check(pg.evaluate("document.querySelector('meta[name=robots]').content") == 'noindex', 'robots noindex')
        check(not errs, 'konzole čistá bez klíče: %s' % errs)

        # 2) neplatný klíč -> 401
        pg.fill('#keyin', 'spatnyklic1234567890')
        pg.click('#keyform button[type=submit]')
        pg.wait_for_selector('#keyerr:not([hidden])')
        check('401' in pg.inner_text('#keyerr') and 'neplatný' in pg.inner_text('#keyerr'), 'chyba 401 česky: %s' % pg.inner_text('#keyerr'))
        check(pg.evaluate("localStorage.getItem('pp_stats_key')") is None, 'špatný klíč se zapomene')
        check(reqs and reqs[0]['auth'] == 'Bearer spatnyklic1234567890', 'klíč jde v hlavičce Authorization')
        check(all('spatnyklic' not in r['url'] for r in reqs), 'klíč není v URL')

        # 3) výpadek sítě
        reqs.clear(); mode['m'] = 'net'
        pg.fill('#keyin', KEY)
        pg.click('#keyform button[type=submit]')
        pg.wait_for_selector('#msg.bad')
        check('spojit' in pg.inner_text('#msg'), 'výpadek sítě česky: %s' % pg.inner_text('#msg'))
        check(pg.is_visible('#msg button'), 'tlačítko Zkusit znovu')

        # 4) prázdná data
        mode['m'] = 'empty'
        pg.click('#msg button')
        pg.wait_for_selector('#msg:not(.bad)')
        pg.wait_for_timeout(300)
        for _ in range(60):
            if 'žádná data' in pg.inner_text('#msg'):
                break
            pg.wait_for_timeout(250)
        check('žádná data' in pg.inner_text('#msg'), 'prázdná data česky: %s' % pg.inner_text('#msg'))

        # 5) data
        mode['m'] = 'ok'; reqs.clear(); errs.clear()   # chyby 401 a výpadek výše jsou očekávané
        pg.click('#periods button[data-p="30"]')
        pg.wait_for_selector('#content:not([hidden])', timeout=20000)
        eps = [r['url'].split('/api/v0/')[1].split('?')[0] for r in reqs]
        want = ['stats/total', 'stats/hits', 'stats/toprefs', 'stats/campaigns', 'stats/locations', 'stats/browsers', 'stats/systems', 'stats/sizes']
        check(eps == want, 'endpointy za sebou: %s' % eps)
        check(all(r['url'].startswith('https://' + GC + '/api/v0/') and 'start=' in r['url'] and 'end=' in r['url'] for r in reqs), 'jen GoatCounter, parametry start/end')
        check(all(KEY not in r['url'] for r in reqs), 'klíč není v URL')
        check(pg.inner_text('#k-vis').replace('\xa0', '') == '321', 'souhrn: návštěvníci')
        check(pg.inner_text('#k-views').replace('\xa0', '') == '400', 'souhrn: zobrazení stránek')
        check(pg.locator('#chart svg rect.bar1').count() == 30, 'graf má 30 sloupců (%d)' % pg.locator('#chart svg rect.bar1').count())
        for tid, n in (('t-hits', 2), ('t-refs', 3), ('t-camp', 3), ('t-loc', 3), ('t-br', 3), ('t-sys', 3), ('t-size', 3)):
            c = pg.locator('#%s .r' % tid).count()
            check(c == n, 'tabulka %s: %d řádků' % (tid, c))
        check('Česko' in pg.inner_text('#t-loc'), 'země česky')
        check('Mobily' in pg.inner_text('#t-size'), 'velikosti obrazovek česky')
        check('(přímý vstup)' in pg.inner_text('#t-refs'), 'prázdný referrer = přímý vstup')
        check('<img src=x' in pg.inner_text('#t-refs') and pg.locator('#t-refs img').count() == 0 and not pg.evaluate('window.__xss'),
              'text z API se nevkládá jako HTML')
        check('<b>x</b>' in pg.inner_text('#t-hits') and pg.locator('#t-hits b').count() == 0, 'titulek stránky jen jako text')
        check(not errs, 'konzole čistá s daty: %s' % errs)
        pg.screenshot(path=os.path.join(OUT, 'stats.png'), full_page=True)

        # 6) Zapomenout klíč
        pg.click('#forget')
        check(pg.is_visible('#keyform') and pg.evaluate("localStorage.getItem('pp_stats_key')") is None, 'Zapomenout klíč smaže klíč a ukáže formulář')

        # 7) klíč v localStorage -> načte se sám; mobil
        pg.fill('#keyin', KEY); pg.click('#keyform button[type=submit]')
        pg.wait_for_selector('#content:not([hidden])', timeout=20000)
        ctx2 = b.new_context(viewport={'width': 390, 'height': 800})
        pg2 = ctx2.new_page()
        pg2.route('**/*', serve); pg2.route('https://' + GC + '/**', gc)
        pg2.goto(BASE + 'stats/index.html')
        pg2.evaluate("k=>localStorage.setItem('pp_stats_key',k)", KEY)
        pg2.reload()
        pg2.wait_for_selector('#content:not([hidden])', timeout=20000)
        check(pg2.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), 'mobil: bez vodorovného posuvníku')
        pg2.screenshot(path=os.path.join(OUT, 'stats_mobil.png'), full_page=True)
        b.close()
    print('\n' + ('STATS: OK' if not fails else 'STATS: SELHALO (%d)' % len(fails)))
    sys.exit(1 if fails else 0)


run()
