"""Týdenní výzva (v13.11): blok „TÝDENNÍ VÝZVA“ v js/85-menu-mp.js, WKRULE (js/00, 50, 60, 65), kredity a výsledek v js/70. Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_tydenni.py

Kontroly:
  1) weeklyParams deterministické, pondělí (weeklyWs), všechna pravidla se objeví, pevné hodnoty pro 2027-01-04;
  2) záložka Výzvy (pravidlo, místo, tlačítko) a malý popisek v nav;
  3) každé pravidlo po startu (výsek klasik, bez reloadu): pechota odmítne tank/vrtulník a pustí pěšáka a sběrače, chudoba 350,
     tezka = hard, dva = 3 týmy, blesk = odpočet v HUD a porážka po 1200 s s textem „Čas vypršel“;
  4) výsledek: pp_weekly, text sdílení s utm_campaign=weekly, porážka nezapisuje;
  5) běžné newGame po výzvě: WKRULE=null, WEEKLY.run=false; výzva zruší denní příznak;
  6) žebříček Supabase: 404 → hláška, řádky jen jako text (esc);
  7) žádné chyby v konzoli.
"""
import os, sys, time, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, TEST, wait_js, click
from playwright.sync_api import sync_playwright   # noqa: E402

W, HH = 1280, 800
errs = []
ok = True
T0 = time.time()
SEED_JS = ("(()=>{let a=%d>>>0;Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)
H = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'}
SB_ROWS = '[{"nick":"<b>x</b>","time_s":245,"losses":3,"kills":20,"user_id":"u1"},{"nick":"Ema","time_s":300,"losses":1,"kills":18,"user_id":"u2"}]'


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def sb_404(route):
    if route.request.method == 'OPTIONS':
        return route.fulfill(status=204, headers=H)
    route.fulfill(status=404, headers=dict(H, **{'Content-Type': 'application/json'}), body='{"code":"PGRST205","message":"x"}')


def sb_rows(route):
    if route.request.method == 'OPTIONS':
        return route.fulfill(status=204, headers=H)
    if 'weekly_scores' in route.request.url and route.request.method == 'GET':
        return route.fulfill(status=200, headers=dict(H, **{'Content-Type': 'application/json'}), body=SB_ROWS)
    route.fulfill(status=404, headers=dict(H, **{'Content-Type': 'application/json'}), body='{"message":"x"}')


def new_page(b, ws, sbroute):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    if ws:
        pg.add_init_script("window.__weeklyWs=%r;" % ws)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.route('**/*.supabase.co/**', sbroute)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text))
          if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false&&typeof MREADY!=='undefined'&&MREADY", 300)
    return ctx, pg


def start_weekly(pg):
    pg.evaluate("()=>mtab('daily')")
    click(pg, '[data-wk=play]')
    wait_js(pg, "window.__game&&window.__game.state==='play'&&WEEKLY.run", 300)
    pg.evaluate("()=>{window.__game.paused=true}")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        print('1) weeklyParams')
        ctx, pg = new_page(b, None, sb_404)
        mons = [(datetime.date(2027, 1, 4) + datetime.timedelta(days=7 * i)).isoformat() for i in range(400)]
        r = pg.evaluate("""m=>{const f=window.__weekly.params;return m.map(d=>({a:f(d),same:JSON.stringify(f(d))===JSON.stringify(f(d))}));}""", mons)
        check(all(x['same'] for x in r), 'params deterministické')
        check(all(x['a']['rule'] in ('pechota', 'tezka', 'dva', 'chudoba', 'blesk') for x in r), 'pravidlo z pevného seznamu')
        check(len(set(x['a']['rule'] for x in r)) == 5, 'všech 5 pravidel se objeví')
        check(all(x['a']['fac'] in ('pra', 'poust') and 0 <= x['a']['seed'] < 2 ** 32 for x in r), 'fac a seed platné')
        check(all(x['a']['diff'] == ('hard' if x['a']['rule'] == 'tezka' else 'normal') and x['a']['nen'] == (2 if x['a']['rule'] == 'dva' else 1) for x in r), 'diff a nen podle pravidla')
        mon = pg.evaluate("""()=>{window.__dailyDay='2027-01-01';const a=window.__weekly.ws();window.__dailyDay='2027-01-03';const b=window.__weekly.ws();window.__dailyDay='2027-01-04';const c=window.__weekly.ws();window.__dailyDay='2027-03-28';const d=window.__weekly.ws();delete window.__dailyDay;return [a,b,c,d];}""")
        check(mon == ['2026-12-28', '2026-12-28', '2027-01-04', '2027-03-22'], 'weeklyWs = pondělí týdne: %s' % mon)
        ov = pg.evaluate("()=>{window.__weeklyWs='2027-02-01';const v=window.__weekly.ws();delete window.__weeklyWs;return v;}")
        check(ov == '2027-02-01', '__weeklyWs přepíše týden')
        pick = {}
        for x in r:
            if x['a']['win'] == 'klasik' and x['a']['rule'] not in pick:
                pick[x['a']['rule']] = x['a']
        check(len(pick) == 5, 'pro každé pravidlo existuje týden s výsekem klasik (testy bez reloadu)')
        ctx.close()

        print('2) záložka Výzvy')
        ws0 = pick['blesk']['ws']
        ctx, pg = new_page(b, ws0, sb_404)
        pg.evaluate("()=>document.querySelector('#mnav [data-tab=daily]').click()")
        t = pg.evaluate("()=>({mb:document.getElementById('mb').innerText,mt:document.getElementById('mt').textContent,nav:document.querySelector('#mnav [data-tab=daily]').textContent})")
        check(t['mt'] == 'Výzvy' and 'Výzvy' in t['nav'], 'nadpis a nav Výzvy')
        check('Blesková válka' in t['mb'] and 'Týdenní výzva' in t['mb'] and 'Žebříček týdne' in t['mb'] and 'Hrát týdenní výzvu' in t['mb'] and 'neděle' in t['mb'], 'tab obsahuje pravidlo, platnost, tlačítko')
        check('Hrát dnešní bitvu' in t['mb'], 'denní bitva zůstává nahoře')
        pg.wait_for_timeout(800)
        brd = pg.evaluate("()=>document.getElementById('wkb').innerText")
        check('Žebříček zatím není k dispozici' in brd, 'žebříček při 404: %r' % brd)
        pg.screenshot(path=os.path.join(smoke.ROOT, 'tests', 'out', 'beta2_tydenni_tab.png'))
        ctx.close()

        print('3) pravidla')
        for rule in ('pechota', 'chudoba', 'tezka', 'dva', 'blesk'):
            P = pick[rule]
            ctx, pg = new_page(b, P['ws'], sb_404)
            pg.evaluate("()=>{localStorage.removeItem('pp_weekly');}")
            start_weekly(pg)
            s = pg.evaluate("()=>({rule:WKRULE,diff:diff,NEN:NEN,cr:credits[0],ws:$('win').value,fac:FACT[0],teams:[0,1,2].map(t=>ents.filter(e=>e.team===t&&e.type==='hq').length),mission:mission})")
            check(s['rule'] == rule and s['ws'] == 'klasik' and s['fac'] == P['fac'] and s['mission'] == 0, '%s: WKRULE, výsek, frakce (%s)' % (rule, s))
            if rule == 'pechota':
                q = pg.evaluate("""()=>({tank:reqOk(0,'tank'),heli:reqOk(0,'heli'),scout:reqOk(0,'scout'),soldier:reqOk(0,'soldier'),harv:reqOk(0,'harv'),strike:reqOk(0,'strike'),txt:reqText('tank'),
                    ai:reqOk(1,'scout')===reqOk(1,'scout'),cmd:execCmd(0,{c:'tr',t:'scout'})})""")
                check(not q['tank'] and not q['heli'] and not q['scout'] and not q['strike'] and q['soldier'] and q['harv'], 'pechota: vozidla a letectvo zakázané, pěchota a sběrač ne: %s' % q)
                check(q['cmd'] is False and 'pěchota' in q['txt'], 'execCmd tr odmítne vozidlo, popisek: %r' % q['txt'])
                pg.evaluate("()=>{WKRULE=null;}")
                q2 = pg.evaluate("()=>reqOk(0,'scout')")
                check(q2 is True, 'kontrola: bez pravidla by scout šel (zákaz dělá výzva)')
                pg.evaluate("()=>{WKRULE='pechota';}")
            elif rule == 'chudoba':
                check(340 <= s['cr'] <= 350, 'chudoba: počáteční kredity 350 (%s)' % s['cr'])
            elif rule == 'tezka':
                check(s['diff'] == 'hard', 'tezka: obtížnost hard')
                # výsledek
                pg.evaluate("()=>{window.__dailyDay='2027-01-01';}")
                res = pg.evaluate("""()=>{time=300;RSTAT[0]=3;RSTAT[1]=12;window.__game.endGame(false,'');
                    const lose={txt:$('mb').innerText,ls:localStorage.getItem('pp_weekly')};
                    state='play';time=300;RSTAT[0]=3;RSTAT[1]=12;window.__game.endGame(true,'');
                    return {lose:lose,win:$('mb').innerText,ls:localStorage.getItem('pp_weekly'),share:WEEKLY.share,sub:$('wksub')&&$('wksub').textContent};}""")
                check(res['lose']['ls'] is None and 'nezapisuje' in res['lose']['txt'], 'porážka nezapisuje')
                check('5:00' in res['win'] and 'Vítězství v týdenní výzvě' in res['win'] and 'Nový osobní rekord' in res['win'], 'výhra: obrazovka s časem')
                check(json.loads(res['ls']) == {'ws': P['ws'], 'time': 300, 'losses': 3}, 'pp_weekly uložen: %s' % res['ls'])
                check('Týdenní výzva' in res['share'] and 'Těžká obtížnost' in res['share'] and '5:00' in res['share'], 'text sdílení: %r' % res['share'])
                check('přihlášení' in (res['sub'] or ''), 'bez účtu: vysvětlení zápisu')
                sh = pg.evaluate("""async()=>{let got='';Object.defineProperty(navigator,'share',{value:function(o){got=o.text;return Promise.resolve();},configurable:true});
                    document.querySelector('#mb [data-wk=share]').click();await new Promise(r=>setTimeout(r,300));return got;}""")
                check('utm_campaign=weekly' in sh, 'sdílený odkaz s utm_campaign=weekly')
                r2 = pg.evaluate("""()=>{state='play';time=400;RSTAT[0]=1;window.__game.endGame(true,'');return localStorage.getItem('pp_weekly');}""")
                check(json.loads(r2)['time'] == 300, 'horší čas nepřepíše rekord')
                sv = pg.evaluate("""()=>{const st0=state;state='pause';menuBtns();const o={dis:$('sv').disabled,title:$('sv').title};state=st0;return o;}""")
                check(sv['dis'] is True and 'týdenní' in sv['title'], 'ukládání je v týdenní výzvě zakázané')
            elif rule == 'dva':
                check(s['NEN'] == 2 and s['teams'] == [1, 1, 1], 'dva: tři týmy s velitelstvím (%s)' % s['teams'])
            elif rule == 'blesk':
                h1 = pg.evaluate("()=>{time=100;updateUI();return $('hold').textContent;}")
                check('Blesk' in h1 and '18:20' in h1, 'blesk: odpočet v HUD: %r' % h1)
                e = pg.evaluate("""()=>{time=1201;paused=false;update(0.01);return {st:state,ms:$('ms').textContent,mb:$('mb').innerText};}""")
                check(e['st'] == 'over' and 'Čas vypršel' in e['ms'] and 'Čas vypršel' in e['mb'], 'blesk: po 1200 s porážka: %s' % e['ms'])
                e2 = pg.evaluate("""()=>{state='play';time=1199;update(0.01);const a=state;WKRULE=null;time=1300;update(0.01);return [a,state];}""")
                check(e2 == ['play', 'play'], 'před limitem a bez pravidla hra běží')
                pg.evaluate("()=>{WKRULE='blesk';}")
            # ---------- 5) běžné newGame ----------
            n = pg.evaluate("()=>{state='over';WEEKLY.arm=false;newGame();return [WKRULE,WEEKLY.run,NEN,diff];}")
            check(n[0] is None and n[1] is False, '%s: běžné newGame zruší pravidlo (WKRULE=%s)' % (rule, n[0]))
            if rule == 'chudoba':
                pg.evaluate("()=>{state='over';DAILY.arm=true;DAILY.p=dailyParams(dailyDay());newGame();}")
                d = pg.evaluate("()=>[DAILY.run,WEEKLY.run,WKRULE]")
                check(d[0] is True and d[1] is False and d[2] is None, 'denní bitva vypne týdenní: %s' % d)
                pg.evaluate("()=>{state='over';WEEKLY.p=weeklyParams(weeklyWs());WEEKLY.arm=true;newGame();}")
                d = pg.evaluate("()=>[DAILY.run,WEEKLY.run,WKRULE]")
                check(d[0] is False and d[1] is True and d[2] == 'chudoba', 'týdenní vypne denní: %s' % d)
            ctx.close()

        print('6) žebříček s řádky')
        ctx, pg = new_page(b, pick['blesk']['ws'], sb_rows)
        pg.evaluate("()=>mtab('daily')")
        wait_js(pg, "document.querySelectorAll('#wkb li').length===2", 30)
        rr = pg.evaluate("()=>({names:[...document.querySelectorAll('#wkb li b')].map(e=>e.textContent),inner:document.getElementById('wkb').innerHTML,tags:document.querySelectorAll('#wkb li b b').length})")
        check(rr['names'] == ['<b>x</b>', 'Ema'] and rr['tags'] == 0 and '&lt;b&gt;' in rr['inner'], 'jména jako text: %s' % rr['names'])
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


os.makedirs(os.path.join(smoke.ROOT, 'tests', 'out'), exist_ok=True)
run()
print('chyby v konzoli: %d' % len(errs))
for e in errs[:20]:
    print('   ', e[:300])
check(not errs, 'žádné chyby JS v konzoli')
print('doba běhu: %.0f s' % (time.time() - T0))
print('OK' if ok else 'SELHALO')
sys.exit(0 if ok else 1)
