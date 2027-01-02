"""Beta: kampaň 2 (pp_camp2, převod starého pp_camp, cloud c2, menu kampaně se spuštěním mise ze stavebnice). Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/camp2_beta.py

Kontroly:
  1. převod: starý pp_camp (hotové mise 0–2, velitel úrovně 4) → pp_camp2 {v:2, done:['c0','c1','c2'], velitel}; pp_camp se nezmění,
  2. poškozený pp_camp2 (lokálně i z cloudu) se odmítne a nepřepíše dobrá data (ani pp_camp, ani syrový pp_camp2),
  3. cloud bez c2 (ostrá verze přepsala data) nic nesmaže: lokální pp_camp2 zůstane, doplní se hotové klasické mise, další nahrání ho vrátí (sbData().c2);
     c2 ze dvou zařízení se sloučí (done a volby sjednotit, velitel z novějšího t), c2 v novějším formátu (v>2) se nepřepíše,
     postup z ostré verze po převodu se doplní, převedený hráč není blokovaný Výsadkem, camp2Clean odstraní __proto__ a cizí klíče,
  4. menu kampaně ukazuje dějství a „Výsadek u Chuchle“, Hrát = přenačtení výseku s mis2 + c2, mise běží s velitelem z kampaně,
     výhra zapíše done a nabídne „Pokračovat v kampani“ (další mise c3); pp_camp pořád beze změny.
Snímek: tests/out/hra/camp2_menu.png.
"""
import os, sys, json, time as _time
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get CAMP2(){return CAMP2;},get CAMP1(){return CAMP1;},get C2RUN(){return C2RUN;},camp2Valid:camp2Valid,camp2Load:camp2Load,"
                "sbMerge:sbMerge,sbData:sbData,camp2Next:camp2Next,camp2Clean:camp2Clean,camp2St:camp2St,")
from smoke import BASE, TEST, OUT, serve, wait_js, click, SEED_JS
from playwright.sync_api import sync_playwright

errs = []
OLD = {'v': 1, 'fac': 'poust', 'done': [0, 1, 2], 'hero': {'lvl': 4, 'xp': 500, 'pts': 2, 'tree': ['A1', 'B2'], 'gear': [2, 0, 0], 'kills': 7}, 't': 1000}
OLD_S = json.dumps(OLD)
# localStorage se nastaví jen poprvé v této záložce (init skript běží i po přenačtení výseku)
INIT = ("try{if(!sessionStorage.getItem('t_c2')){sessionStorage.setItem('t_c2','1');localStorage.clear();"
        "localStorage.setItem('pp_camp',%s);localStorage.setItem('pp_q','low');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0');}}catch(e){}"
        % json.dumps(OLD_S))


def on_console(m):
    if m.type == 'error' and 'Failed to load resource' not in m.text:
        errs.append('console.error: ' + m.text)


def check(name, cond, ok):
    print(('OK   ' if cond else 'CHYBA ') + name)
    return ok and cond


def ls(pg, k):
    return pg.evaluate("(k)=>localStorage.getItem(k)", k)


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})
        pg = ctx.new_page()
        pg.set_default_timeout(300000)
        pg.add_init_script(SEED_JS)
        pg.add_init_script("window.__simSeed=12345")
        pg.add_init_script(INIT)
        pg.route(BASE + '**', serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', on_console)
        pg.goto(BASE + TEST.replace(os.sep, '/'))
        wait_js(pg, "document.getElementById('go').disabled===false", 240)

        # 1: převod
        c2 = pg.evaluate("()=>window.__game.CAMP2")
        raw = ls(pg, 'pp_camp2')
        print('převod:', c2)
        ok = check('převod: CAMP2 v2, frakce, done c0–c2, velitel úr. 4 se stromem a výbavou',
                   bool(c2) and c2['v'] == 2 and c2['fac'] == 'poust' and sorted(c2['done']) == ['c0', 'c1', 'c2']
                   and c2['hero']['lvl'] == 4 and c2['hero']['tree'] == ['A1', 'B2'] and c2['hero']['gear'] == [2, 0, 0] and c2['hero']['kills'] == 7, ok)
        ok = check('převod: zapsaný do pp_camp2', bool(raw) and json.loads(raw)['done'] == c2['done'], ok)
        ok = check('převod: pp_camp beze změny', ls(pg, 'pp_camp') == OLD_S, ok)
        ok = check('převod: klasický pohled CAMP (done 0–2) pro dnešní mise', pg.evaluate("()=>JSON.stringify(window.__game.CAMP.done.slice().sort())") == '[0,1,2]', ok)

        # 2: poškozená data
        bad = pg.evaluate("""()=>{const g=window.__game,ok=JSON.parse(JSON.stringify(g.CAMP2));
          const B=[null,[],{},'x',Object.assign({},ok,{v:1}),Object.assign({},ok,{fac:'syn'}),Object.assign({},ok,{done:['zzz']}),Object.assign({},ok,{done:['c0','c0']}),
            Object.assign({},ok,{done:'c0'}),Object.assign({},ok,{hero:{lvl:11,tree:[],gear:[0,0,0]}}),Object.assign({},ok,{hero:null}),Object.assign({},ok,{squad:'tank'}),
            Object.assign({},ok,{squad:new Array(41).fill({t:'tank',xp:0,vet:0,hp:1})}),Object.assign({},ok,{choice:[]}),Object.assign({},ok,{t:'zitra'}),Object.assign({},ok,{hero:Object.assign({},ok.hero,{tree:new Array(200).fill(1)})})];
          return {good:g.camp2Valid(ok),bad:B.map(x=>g.camp2Valid(x))};}""")
        ok = check('camp2Valid: dobrý přijme, %d poškozených odmítne' % len(bad['bad']), bad['good'] is True and not any(bad['bad']), ok)
        good_raw = ls(pg, 'pp_camp2')
        r = pg.evaluate("""()=>{const g=window.__game,bad='{"v":2,"fac":"pra","done":["hack"]}';localStorage.setItem('pp_camp2',bad);g.camp2Load();
          const o={raw:localStorage.getItem('pp_camp2')===bad,bak:localStorage.getItem('pp_camp2_bad')===bad,c2:g.CAMP2};return o;}""")
        ok = check('poškozený lokální pp_camp2: odmítnut (CAMP2 z převodu jen v paměti), syrová data nepřepsána, záloha pp_camp2_bad',
                   r['raw'] and r['bak'] and r['c2'] and sorted(r['c2']['done']) == ['c0', 'c1', 'c2'], ok)
        r = pg.evaluate("""()=>{const g=window.__game,s='{"v":2,"fac":"pra","done":["c0"],"choice":{"__proto__":"x","a":1},"squad":[{"t":"tank","xp":1,"vet":1,"hp":1,"zz":1}],"hero":{"lvl":2,"xp":120,"tree":[],"gear":[0,0,0],"evil":1},"evil":1,"__proto__":{"y":2}}';
          const c=g.camp2Clean(JSON.parse(s)),own=o=>Object.keys(o).sort().join(',');
          return {keys:own(c),choice:own(c.choice),hero:own(c.hero),squad:own(c.squad[0]),proto:Object.getPrototypeOf(c)===Object.prototype&&Object.getPrototypeOf(c.choice)===Object.prototype,y:c.y===undefined&&({}).y===undefined};}""")
        print('čistý objekt:', r)
        ok = check('camp2Clean: jen známá pole, bez __proto__ a cizích klíčů',
                   r['keys'] == 'choice,done,fac,hero,squad,t,v' and r['choice'] == 'a' and r['hero'] == 'gear,kills,lvl,pts,tree,xp' and r['squad'] == 'hp,t,vet,xp' and r['proto'] and r['y'], ok)
        pg.evaluate("(s)=>{localStorage.setItem('pp_camp2',s);window.__game.camp2Load();}", good_raw)
        r = pg.evaluate("""()=>{const g=window.__game,b=JSON.parse(localStorage.getItem('pp_camp2'));b.done=['hack'];b.t=9e15;g.sbMerge({c2:b});
          return {same:JSON.stringify(g.CAMP2)===localStorage.getItem('pp_camp2'),done:g.CAMP2.done};}""")
        ok = check('poškozený c2 z cloudu (i s novějším t) nic nepřepíše', r['same'] and 'hack' not in r['done'], ok)
        ok = check('pp_camp pořád beze změny', ls(pg, 'pp_camp') == OLD_S, ok)

        # 3: cloud
        RESTORE = "(s)=>{localStorage.setItem('pp_camp',%s);localStorage.setItem('pp_camp2',s);window.__game.camp2Load();}" % json.dumps(OLD_S)
        r = pg.evaluate("""()=>{const g=window.__game,before=JSON.parse(localStorage.getItem('pp_camp2'));
          const cloud={v:1,fac:'pra',done:[0,1,2,3,4],hero:{lvl:9,xp:3000,pts:0,tree:['A1','A2','A3'],gear:[1,1,0],kills:50},t:9e12};
          g.sbMerge(cloud);const d=g.sbData(),now=JSON.parse(localStorage.getItem('pp_camp2'));
          return {kept:before.done.every(id=>now.done.includes(id)),done:now.done,lvl:now.hero.lvl,c2:JSON.stringify(d.c2)===JSON.stringify(g.CAMP2),c1:JSON.stringify(d.done)==='[0,1,2,3,4]'&&d.fac==='pra',
            nested:d.c2&&d.c2.c2===undefined,ppc:localStorage.getItem('pp_camp')};}""")
        print('cloud bez c2:', r)
        ok = check('cloud bez c2: lokální pp_camp2 nic neztratil', r['kept'], ok)
        ok = check('cloud bez c2: doplněny c3, c4 z klasické kampaně v účtu, lepší velitel (úr. 9)', 'c3' in r['done'] and 'c4' in r['done'] and r['lvl'] == 9, ok)
        ok = check('cloud bez c2: další nahrání vrátí c2 a zachová klasickou kampaň z cloudu', r['c2'] and r['c1'] and r['nested'], ok)
        ok = check('cloud: pp_camp (beta jen čte) se nezměnil', r['ppc'] == OLD_S, ok)
        pg.evaluate(RESTORE, good_raw)
        r = pg.evaluate("""()=>{const g=window.__game,n=JSON.parse(localStorage.getItem('pp_camp2'));n.done=['vysadek','c0'];n.t=Date.now()+1e6;n.hero={lvl:6,xp:1000,pts:0,tree:['A2'],gear:[0,0,0],kills:3};n.choice={x:1};
          g.sbMerge({c2:n});const a={done:g.CAMP2.done.slice(),lvl:g.CAMP2.hero.lvl};
          const o=JSON.parse(localStorage.getItem('pp_camp2'));o.done=['c0','c1','c2','c3'];o.t=1;o.hero={lvl:2,xp:100,pts:0,tree:[],gear:[0,0,0],kills:0};o.choice={y:2};g.sbMerge({c2:o});
          return {a:a,done:g.CAMP2.done.slice(),lvl:g.CAMP2.hero.lvl,choice:g.CAMP2.choice};}""")
        print('dvě zařízení:', r)
        ok = check('cloud: novější c2 se sloučí (done sjednocené, velitel z novějšího)', sorted(r['a']['done']) == ['c0', 'c1', 'c2', 'vysadek'] and r['a']['lvl'] == 6, ok)
        ok = check('cloud: starší c2 doplní jen hotové mise a volby, velitel zůstane', sorted(r['done']) == ['c0', 'c1', 'c2', 'c3', 'vysadek'] and r['lvl'] == 6 and r['choice'] == {'x': 1, 'y': 2}, ok)
        pg.evaluate(RESTORE, good_raw)
        r = pg.evaluate("""()=>{const g=window.__game,before=localStorage.getItem('pp_camp2');g.sbMerge({c2:{v:3,novy:'format',done:['x']}});
          const d=g.sbData(),o={same:localStorage.getItem('pp_camp2')===before,v3:d.c2&&d.c2.v===3&&d.c2.novy==='format'};g.sbMerge({});o.back=g.sbData().c2.v===2;return o;}""")
        ok = check('cloud: c2 novějšího formátu (v3) se nepřepíše a lokální postup zůstane', r['same'] and r['v3'] and r['back'], ok)
        pg.evaluate(RESTORE, good_raw)
        # postup z ostré verze po převodu (c3 dohraná v ostré verzi)
        r = pg.evaluate("""(o)=>{const g=window.__game;o.done=[0,1,2,3];localStorage.setItem('pp_camp',JSON.stringify(o));g.camp2Load();
          return {mem:g.CAMP2.done.slice(),ls:JSON.parse(localStorage.getItem('pp_camp2')).done};}""", OLD)
        ok = check('ostrá verze dohrála c3 po převodu: doplněno do CAMP2 i pp_camp2', 'c3' in r['mem'] and 'c3' in r['ls'], ok)
        pg.evaluate(RESTORE, good_raw)
        # odemykání: převedený hráč (c0 hotová) má c1 i Výsadek, nový hráč začíná Výsadkem
        r = pg.evaluate("""()=>{const g=window.__game,C=g.CAMP2,keep=C.done.slice(),st=ids=>ids.map(i=>g.camp2St(i));
          C.done.length=0;C.done.push('c0');const conv=st(['vysadek','c1','c2']);C.done.length=0;const fresh=st(['vysadek','c0']);
          C.done.length=0;C.done.push(...keep);return {conv:conv,fresh:fresh};}""")
        ok = check('odemykání: převedený hráč má c1 i Výsadek, c2 zamčená (%s)' % r['conv'], r['conv'] == ['open', 'open', 'lock'], ok)
        ok = check('odemykání: nový hráč začíná Výsadkem, c0 zamčená (%s)' % r['fresh'], r['fresh'] == ['open', 'lock'], ok)
        ok = check('pp_camp po testech cloudu obnovený na původní', ls(pg, 'pp_camp') == OLD_S, ok)

        # 4: menu kampaně, spuštění mise, výhra
        click(pg, '#mnav [data-tab=camp]')
        wait_js(pg, "document.querySelector('#mb [data-c2=vysadek]')", 30)
        m = pg.evaluate("""()=>{C2SUB='list';renderCamp();const mb=document.getElementById('mb');const r={txt:mb.textContent,
          st:[...mb.querySelectorAll('.cml li')].map(li=>li.className),btn:[...mb.querySelectorAll('[data-c2]')].map(b=>b.dataset.c2)};C2SUB='map';renderCamp();return r;}""")   # seznam misí je v podzáložce Seznam misí
        print('menu:', m['st'], m['btn'])
        ok = check('menu: dějství I, Výsadek u Chuchle a klasické mise', 'Dějství I' in m['txt'] and 'Výsadek u Chuchle' in m['txt'] and 'Jiskra v Chuchli' in m['txt'], ok)
        # pořadí dějství I: vysadek, rokle, c0, hlidka, vodarna, c1, libus, c2, c3, c4, c5 (převedený hráč: nové mise souběžně podle pořadí, klasické po staru)
        OPN = ('next', 'open')
        ok = check('menu: stav (c0–c2 hotové, Výsadek, Ztracená hlídka, Spojení na Libuši a c3 dostupné, Noc v rokli, Vodárna a c4+ zamčené)',
                   len(m['st']) == (28 if smoke.B2 else 17) and [m['st'][i] for i in (2, 5, 7)] == ['done'] * 3 and all(m['st'][i] in OPN for i in (0, 3, 6, 8))
                   and m['st'][1] == 'lock' and m['st'][4] == 'lock' and m['st'][9:11] == ['lock', 'lock'], ok)
        ok = check('menu: nové mise dějství I v menu', all(t in m['txt'] for t in ('Noc v rokli', 'Ztracená hlídka', 'Vodárna', 'Spojení na Libuši')), ok)
        ok = check('menu: Dějství II – Benzín (Písnické doly, Komořanský průmysl, Konvoj přes Cholupice), zamčené do dohrání dějství I (%s)' % m['st'][11:14],
                   all(t in m['txt'] for t in ('Dějství II – Benzín', 'Písnické doly', 'Komořanský průmysl', 'Konvoj přes Cholupice')) and m['st'][11:14] == ['lock'] * 3, ok)
        ok = check('menu: Dějství III – Bitva o Prahu (Ztracená posádka, Přerušené zásobování, Bitva o Prahu), zamčené (%s)' % m['st'][14:17],
                   all(t in m['txt'] for t in ('Dějství III – Bitva o Prahu', 'Ztracená posádka', 'Přerušené zásobování', 'Bitva o Prahu')) and m['st'][14:17] == ['lock'] * 3, ok)
        pg.screenshot(path=os.path.join(OUT, 'camp2_menu.png'))
        click(pg, '#mb [data-c2=vysadek]')
        t_end = _time.time() + 400
        started = False
        while _time.time() < t_end:
            try:
                if pg.evaluate("()=>!!(window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id==='vysadek')"):
                    started = True
                    break
            except Exception:
                pass
            pg.wait_for_timeout(250)
        ok = check('Hrát: mise Výsadek u Chuchle běží po přenačtení výseku', started, ok)
        if started:
            r = pg.evaluate("""()=>{const g=window.__game;g.paused=true;const h=g.ents.find(e=>!e.dead&&e.team===0&&e.type==='hero');
              return {c2:g.C2RUN,lvl:g.HERO[0].lvl,tree:g.HERO[0].tree.slice(),hero:!!h,fac:g.FACT[0]};}""")
            print('mise:', r)
            ok = check('mise v kampani: C2RUN, velitel z kampaně (úr. 4, strom), frakce kampaně', r['c2'] and r['lvl'] == 4 and r['tree'] == ['A1', 'B2'] and r['hero'] and r['fac'] == 'poust', ok)
            pg.evaluate("()=>window.__game.endGame(true,'mission')")
            r = pg.evaluate("""()=>{const g=window.__game,mb=document.getElementById('mb'),b=mb.querySelector('[data-c2].pri');
              return {done:g.CAMP2.done.slice(),ls:JSON.parse(localStorage.getItem('pp_camp2')).done,btn:b?b.dataset.c2:null,txt:b?b.textContent:''};}""")
            print('výhra:', r)
            ok = check('výhra: done obsahuje vysadek (paměť i pp_camp2)', 'vysadek' in r['done'] and 'vysadek' in r['ls'], ok)
            ok = check('výhra: tlačítko „Pokračovat v kampani“ na další misi (Noc v rokli)', r['btn'] == 'rokle' and 'Pokračovat v kampani' in r['txt'], ok)
        ok = check('pp_camp na konci beze změny', ls(pg, 'pp_camp') == OLD_S, ok)
        b.close()
    ok = check('žádné chyby v konzoli', not errs, ok)
    for e in errs[:20]:
        print(e)
    print('KAMPAŇ 2:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(smoke.ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
