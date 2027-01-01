"""Denní bitva (v13.10): kód js/85-menu-mp.js blok „DENNÍ BITVA“, větve v js/70 (newGame/endGame), záložka data-tab="daily". Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_denni.py

Kontroly:
  1) dailyParams: deterministické, 60 po sobě jdoucích dní platné (výsek z pevného seznamu, fac pra/poust, seed 32 bit), aspoň 4 různé výseky;
  2) záložka Denní bitva se vykreslí (dnešní místo v textu i v malém popisku tlačítka v nav);
  3) start přes reboot (jiný výsek) i bez něj: DAILY.run, semínko simulace (srndSeed) = seed, frakce a výsek podle params;
  4) vynucená výhra: obrazovka s časem, pp_daily uložen (jen při lepším výsledku), text sdílení „Denní bitva“ + utm_campaign=daily; porážka nezapisuje;
  5) Supabase: 404 → „Žebříček zatím není k dispozici“ bez chyb JS; varianta s řádky: jména přes esc (žádné HTML);
  6) uložit hru v denní bitvě je zakázané.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, TEST, wait_js, click
from playwright.sync_api import sync_playwright   # noqa: E402

W, HH = 1280, 800
DLYKEYS = ['klasik', 'zbraslav', 'chuchle', 'libus', 'brezany', 'stmesto', 'kacerov', 'barrandov', 'letnany', 'ruzyne']
SB_HOST = 'supabase.co'
errs = []
ok = True
T0 = time.time()
SEED_JS = ("(()=>{let a=%d>>>0;Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)
# zachytí volání srndSeed (semínko simulace); po reloadu se instaluje znovu, jakmile funkce po načtení jádra existuje
SRL_JS = ("window.__srl=[];window.__dailyDay=%r;(function w(){if(typeof window.srndSeed==='function'&&!window.srndSeed.__w){"
          "var o=window.srndSeed;var f=function(n){window.__srl.push(n>>>0);return o(n);};f.__w=1;window.srndSeed=f;}else if(!(window.srndSeed&&window.srndSeed.__w))setTimeout(w,2);})();")


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def sb_404(route):
    req = route.request
    h = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'}
    if req.method == 'OPTIONS':
        return route.fulfill(status=204, headers=h)
    route.fulfill(status=404, headers=dict(h, **{'Content-Type': 'application/json'}),
                  body='{"code":"PGRST205","message":"Could not find the table public.daily_scores"}')


SB_ROWS = '[{"nick":"<b>x</b>","time_s":245,"losses":3,"kills":20,"user_id":"u1"},{"nick":"Ema","time_s":300,"losses":1,"kills":18,"user_id":"u2"}]'


def sb_rows(route):
    req = route.request
    h = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'}
    if req.method == 'OPTIONS':
        return route.fulfill(status=204, headers=h)
    if 'daily_scores' in req.url and req.method == 'GET':
        return route.fulfill(status=200, headers=dict(h, **{'Content-Type': 'application/json'}), body=SB_ROWS)
    route.fulfill(status=404, headers=dict(h, **{'Content-Type': 'application/json'}), body='{"message":"x"}')


def new_page(b, day, sbroute):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script(SRL_JS % day)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.route('**/*.' + SB_HOST + '/**', sbroute)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text))
          if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false&&typeof MREADY!=='undefined'&&MREADY", 300)
    return ctx, pg


def start_daily(pg):
    pg.evaluate("()=>mtab('daily')")
    click(pg, '[data-dly=play]')
    wait_js(pg, "window.__game&&window.__game.state==='play'&&DAILY.run", 300)
    pg.evaluate("()=>{window.__game.paused=true}")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        # ---------- 1) parametry ----------
        print('1) dailyParams')
        ctx, pg = new_page(b, '2027-01-01', sb_404)
        days = []
        import datetime
        d0 = datetime.date(2027, 1, 1)
        for i in range(60):
            days.append((d0 + datetime.timedelta(days=i)).isoformat())
        r = pg.evaluate("""days=>{const f=window.__daily.params,out=[];for(const d of days){const a=f(d),c=f(d);out.push({a:a,same:JSON.stringify(a)===JSON.stringify(c)});}return out;}""", days)
        check(all(x['same'] for x in r), 'params deterministické (2× stejný výsledek)')
        check(all(x['a']['win'] in DLYKEYS for x in r), 'výsek z pevného seznamu pro všech 60 dní')
        check(all(x['a']['fac'] in ('pra', 'poust') for x in r), 'fac pra/poust')
        check(all(isinstance(x['a']['seed'], int) and 0 <= x['a']['seed'] < 2 ** 32 for x in r), 'seed 32bit celé číslo')
        wins = set(x['a']['win'] for x in r)
        check(len(wins) >= 4, 'aspoň 4 různé výseky za 60 dní: %d (%s)' % (len(wins), sorted(wins)))
        facs = set(x['a']['fac'] for x in r)
        check(len(facs) == 2, 'obě frakce se objeví')
        p1 = r[0]['a']
        p2 = pg.evaluate("()=>window.__daily.params('2027-01-02')")
        print('  ', p1, p2)
        check((p1['win'], p1['fac'], p1['seed']) == ('ruzyne', 'poust', 3616893267), '2027-01-01 = ruzyne/poust 3616893267')
        check((p2['win'], p2['fac'], p2['seed']) == ('brezany', 'poust', 881402413), '2027-01-02 = brezany/poust 881402413')
        check(pg.evaluate("()=>window.__daily.day()") == '2027-01-01', 'dailyDay respektuje window.__dailyDay')

        # ---------- 2) záložka ----------
        print('2) záložka Denní bitva')
        pg.evaluate("()=>document.querySelector('#mnav [data-tab=daily]').click()")
        t = pg.evaluate("()=>({mb:document.getElementById('mb').innerText,mt:document.getElementById('mt').textContent,dlyS:document.getElementById('dlyS').textContent,navTxt:document.querySelector('#mnav [data-tab=daily]').textContent,play:!!document.querySelector('[data-dly=play]'),day:document.body.innerHTML.length>0})")
        check('Letiště Ruzyně' in t['mb'] and '1. 1. 2027' in t['mb'], 'text záložky obsahuje dnešní místo a datum')
        check('Pouštní klany' in t['mb'], 'text záložky obsahuje stranu')
        check('Letiště Ruzyně' in t['dlyS'] and 'Letiště Ruzyně' in t['navTxt'], 'nav <small> obsahuje místo: %r' % t['dlyS'])
        check(t['play'] and t['mt'] == 'Denní bitva', 'tlačítko Hrát a nadpis')
        pg.wait_for_timeout(800)
        brd = pg.evaluate("()=>({txt:document.getElementById('dlyb').innerText,err:DAILY.err})")
        # ---------- 5a) 404 ----------
        print('5a) Supabase 404')
        check('Žebříček zatím není k dispozici' in brd['txt'], 'hláška při 404: %r' % brd['txt'])
        pg.screenshot(path=os.path.join(smoke.ROOT, 'tests', 'out', 'beta2_denni_tab.png'))
        # ---------- 3) start přes reboot ----------
        print('3) start (reboot do výseku Ruzyně)')
        pg.evaluate("()=>{localStorage.removeItem('pp_daily');}")
        before = pg.evaluate("()=>({sw:sameWin(winOf(WINS.ruzyne,2000))})")
        check(before['sw'] is False, 'výchozí výsek není Ruzyně (start musí přenačíst stránku)')
        click(pg, '[data-dly=play]')
        reb = True
        try:
            wait_js(pg, "window.__game&&window.__game.state==='play'&&DAILY.run", 240)
        except TimeoutError:
            reb = False
            d = pg.evaluate("()=>({st:window.__game&&window.__game.state,run:DAILY.run,bu:DAILY.bootUsed,BOOT:JSON.stringify(BOOT).slice(0,200)})")
            print('  DIAG', d)
        check(reb, 'po reloadu přes boot (jiný výsek) je DAILY.run===true')
        if reb:
            pg.evaluate("()=>{window.__game.paused=true}")
            s = pg.evaluate("""()=>({run:DAILY.run,day:DAILY.day,p:DAILY.p,fac:menuFac,ws:$('win').value,sw:sameWin(winOf(WINS.ruzyne,2000)),
                srl:window.__srl,mis:$('mis').value,nen:$('nen').value,diff:diff,ours:FACT[0],mission:mission,NEN:NEN,campi:CAMPI})""")
            check(s['sw'] and s['ws'] == 'ruzyne', 'výsek Ruzyně (sameWin, #win)')
            check(s['fac'] == 'poust' and s['ours'] == 'poust', 'frakce hráče Pouštní klany')
            check(3616893267 in s['srl'], 'srndSeed zavolán se semínkem dne (volání: %s)' % s['srl'][:6])
            check(s['mis'] == '0' and s['nen'] == '1' and s['mission'] == 0 and s['NEN'] == 1 and s['campi'] == -1 and s['diff'] == 'normal', 'Boj o Prahu, 1 soupeř, střední obtížnost')
        else:
            s = pg.evaluate("()=>({srl:window.__srl,st:state})")
            print('  (po reloadu hra běží jako běžná bitva, srl=%s)' % s['srl'][:4])
        # zbytek na dni, jehož výsek je výchozí (bez reloadu)
        ctx.close()
        kd = next(x for x in r if x['a']['win'] == 'klasik')['a']
        DAY = kd['day']
        print('  zbytek testu na dni %s (%s, %s, %d)' % (DAY, kd['win'], kd['fac'], kd['seed']))
        ctx, pg = new_page(b, DAY, sb_404)
        pg.evaluate("()=>{localStorage.removeItem('pp_daily');}")
        click(pg, '[data-dly=play]') if pg.evaluate("()=>{mtab('daily');return 1}") else None
        wait_js(pg, "window.__game&&window.__game.state==='play'&&DAILY.run&&window.__srl.length>0", 240)
        pg.evaluate("()=>{window.__game.paused=true}")
        s0 = pg.evaluate("()=>({srl:window.__srl,fac:menuFac,ours:FACT[0],ws:$('win').value,mis:$('mis').value,nen:$('nen').value,diff:diff})")
        check(kd['seed'] in s0['srl'] and s0['fac'] == kd['fac'] and s0['ours'] == kd['fac'] and s0['ws'] == 'klasik', 'start bez reloadu: semínko, frakce, výsek: %s' % s0)
        check(s0['mis'] == '0' and s0['nen'] == '1' and s0['diff'] == 'normal', 'Boj o Prahu, 1 soupeř, střední obtížnost')
        # ---------- 6) uložit ----------
        print('6) ukládání')
        sv = pg.evaluate("""()=>{const st0=state;state='pause';menuBtns();const o={dis:$('sv').disabled,title:$('sv').title};
            $('sv').disabled=false;$('sv').click();o.ms=$('ms').textContent;o.saved=!!localStorage.getItem('pp2_save');state=st0;hideMenu();menuBtns();return o;}""")
        check(sv['dis'] is True and 'neukládá' in sv['title'], 'tlačítko Uložit hru je v denní bitvě zakázané: %r' % sv['title'])
        check('nedá ukládat' in sv['ms'] and not sv['saved'], 'i vynucený klik hru neuloží: %r' % sv['ms'])
        # ---------- 4) výhra / porážka ----------
        print('4) výsledek')
        pg.evaluate("()=>{localStorage.removeItem('pp_daily');}")
        res = pg.evaluate("""()=>{time=300;RSTAT[0]=3;RSTAT[1]=12;window.__game.endGame(false,'');
            const lose={txt:$('mb').innerText,ls:localStorage.getItem('pp_daily'),st:state};
            state='play';time=300;RSTAT[0]=3;RSTAT[1]=12;window.__game.endGame(true,'');
            return {lose:lose,win:$('mb').innerText,ls:localStorage.getItem('pp_daily'),share:DAILY.share,st:state,sub:$('dlysub')&&$('dlysub').textContent};}""")
        print('  ', res)
        check('neukládá' in res['lose']['txt'] or 'nezapisuje' in res['lose']['txt'], 'porážka: text bez zápisu')
        check(res['lose']['ls'] is None, 'porážka nezapíše pp_daily')
        check('5:00' in res['win'] and 'Vítězství v denní bitvě' in res['win'], 'výhra: obrazovka s časem 5:00')
        import json
        ls = json.loads(res['ls']) if res['ls'] else None
        check(ls == {'day': DAY, 'time': 300, 'losses': 3}, 'pp_daily uložen: %s' % res['ls'])
        check('Denní bitva' in res['share'] and '5:00' in res['share'], 'text sdílení: %r' % res['share'])
        check('Nový osobní rekord' in res['win'], 'hlášení o osobním rekordu')
        check('přihlášení' in (res['sub'] or ''), 'bez účtu: zápis do žebříčku vysvětlen: %r' % res['sub'])
        # horší výsledek nepřepíše; lepší ano
        r2 = pg.evaluate("""()=>{const g=window.__game,o={};state='play';time=400;RSTAT[0]=1;g.endGame(true,'');o.worse=localStorage.getItem('pp_daily');
            state='play';time=200;RSTAT[0]=5;g.endGame(true,'');o.better=localStorage.getItem('pp_daily');return o;}""")
        check(json.loads(r2['worse'])['time'] == 300, 'horší čas nepřepíše rekord')
        check(json.loads(r2['better'])['time'] == 200, 'lepší čas přepíše rekord')
        # odkaz ve sdílení (schránka / navigator.share): zachytit
        sh = pg.evaluate("""async()=>{let got='';Object.defineProperty(navigator,'share',{value:function(o){got=o.text;return Promise.resolve();},configurable:true});
            document.querySelector('#mb [data-dly=share]').click();await new Promise(r=>setTimeout(r,300));return got;}""")
        check('Denní bitva' in sh and 'utm_campaign=daily' in sh, 'sdílený text obsahuje odkaz s utm_campaign=daily: %r' % sh)
        pg.screenshot(path=os.path.join(smoke.ROOT, 'tests', 'out', 'beta2_denni_vysledek.png'))
        print('3b) opakovaný start téhož dne')
        pg.evaluate("()=>{window.__srl.length=0;state='over';mtab('daily');}")
        click(pg, '[data-dly=play]')
        wait_js(pg, "window.__game.state==='play'&&DAILY.run&&window.__srl.length>0&&tickNo===0", 200)
        pg.evaluate("()=>{window.__game.paused=true}")
        s2 = pg.evaluate("()=>({srl:window.__srl,run:DAILY.run,fac:menuFac})")
        check(kd['seed'] in s2['srl'] and s2['run'] and s2['fac'] == kd['fac'], 'znovu hrát: semínko %s' % s2['srl'][:4])
        # jiná než denní bitva příznak zruší
        r3 = pg.evaluate("()=>{state='over';DAILY.arm=false;newGame();return DAILY.run;}")
        check(r3 is False, 'běžné newGame zruší příznak denní bitvy')
        ctx.close()

        # ---------- druhý den: reboot do Břežan ----------
        print('3c) 2027-01-02 (reboot do Dolních Břežan)')
        ctx, pg = new_page(b, '2027-01-02', sb_404)
        pg.evaluate("()=>mtab('daily')")
        click(pg, '[data-dly=play]')
        okb = True
        try:
            wait_js(pg, "window.__game&&window.__game.state==='play'&&DAILY.run", 240)
        except TimeoutError:
            okb = False
        check(okb, 'reboot do Břežan: DAILY.run po reloadu')
        s3 = pg.evaluate("""()=>({srl:window.__srl,ws:$('win').value,sw:sameWin(winOf(WINS.brezany,2000)),fac:menuFac})""")
        check(881402413 in s3['srl'] and s3['ws'] == 'brezany' and s3['sw'] and s3['fac'] == 'poust', 'Břežany/poust/881402413: %s' % s3)
        ctx.close()

        # ---------- 5b) žebříček s řádky ----------
        print('5b) Supabase s řádky (esc)')
        ctx, pg = new_page(b, '2027-01-01', sb_rows)
        pg.evaluate("()=>mtab('daily')")
        wait_js(pg, "document.querySelectorAll('#dlyb li').length===2", 30)
        rr = pg.evaluate("""()=>({names:[...document.querySelectorAll('#dlyb li b')].map(e=>e.textContent),inner:document.getElementById('dlyb').innerHTML,
            tags:document.querySelectorAll('#dlyb li b b').length,txt:document.getElementById('dlyb').innerText})""")
        print('  ', rr['names'])
        check(rr['names'] == ['<b>x</b>', 'Ema'], 'jména vykreslena jako text (ne HTML): %s' % rr['names'])
        check(rr['tags'] == 0 and '&lt;b&gt;x&lt;/b&gt;' in rr['inner'], 'HTML ve jménu escapované')
        check('4:05' in rr['txt'] and '5:00' in rr['txt'], 'časy v žebříčku')
        pg.screenshot(path=os.path.join(smoke.ROOT, 'tests', 'out', 'beta2_denni_zebricek.png'))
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
