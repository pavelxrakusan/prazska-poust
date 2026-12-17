"""Beta: boj o vodu a benzín (kampaň, etapa 4): zdroje jako místa s vlastníkem. Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/resources_beta.py

Kontroly:
  1. nová hra má RULES.res2 a 3–4 vodní + 3–4 benzínové zdroje, ne blíž než 400 m k základnám, každý tým má vodu i benzín do 900 m,
     názvy jsou vyplněné a jedinečné; nová hra se stejným semínkem dá stejné zdroje (deterministicky);
  2. zabrání: 3 pěšáci zaberou zdroj, dva týmy v kruhu = sporný (nic se nemění), nepřítel zdroj přebere; vlastnictví mění stateHash;
  3. výnos: pumpa v kruhu drženého zdroje 1, mimo 0,25 (RES_EMERG), příjem vody odpovídá; u drženého zdroje se smí stavět;
  4. save má res2 a rs, load vrátí vlastníky; starý save bez příznaku = staré pravidlo (bez zdrojů, výkon 1 / 0,5 podle okolí);
     load s jiným semínkem = stejné zdroje; save bez poloh zdrojů = podle obnovených základen; po loadu se hláška nedostatku neopakuje;
     mise se start.rs mají pevné zdroje, mise se start.hq počítají zdroje od skutečné základny;
  5. nedostatek: bez benzínu tank a vrtulník ×0,6, výroba tanku stojí (hláška), po doplnění se obnoví; bez vody pěšák ×0,8 rychlost i poškození;
  6. AI bez vody a benzínu (a bez pump a skladů) se z nedostatku dostane a do 8 min herního času drží aspoň 1 zdroj;
  7. snímky tests/out/hra/res_map.png (zdroje na mapě + minimapa), res_overview.png (oddálená mapa), res_build.png (zvýraznění při stavbě pumpy).
"""
import os, sys, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get water(){return water},get fuel(){return fuel},get RSRC(){return RSRC},get RULES(){return RULES},get RSDRY(){return RSDRY},"
                "speedAt:speedAt,dmgOf:dmgOf,rsNear:rsNear,rsYield:rsYield,yieldAt:resYieldAt,get RSVIS(){return RSVIS},validSpot:validSpot,"
                "get placing(){return placing},kill:kill,")
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click, SEED_JS
from playwright.sync_api import sync_playwright

errs = []


def on_console(m):
    if m.type == 'error' and 'Failed to load resource' not in m.text:
        errs.append('console.error: ' + m.text)


def new_page(ctx):
    pg = ctx.new_page()
    pg.set_default_timeout(180000)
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


def check(name, cond, ok):
    print(('  OK  ' if cond else '  CHYBA ') + name)
    return ok and bool(cond)


RS_LIST = """()=>{const g=window.__game,B=g.BASEP;return {res2:g.RULES.res2,B:[B[0],B[1]].map(b=>[Math.round(b[0]),Math.round(b[1])]),
  L:g.RSRC.map(r=>({k:r.k,x:Math.round(r.x),z:Math.round(r.z),name:r.name,src:r.src,owner:r.owner}))}}"""

HOME = """(k)=>{const g=window.__game,B=g.BASEP[0];let bi=-1,bd=1e9;g.RSRC.forEach((r,i)=>{if(r.k!==k)return;const d=Math.hypot(r.x-B[0],r.z-B[1]);if(d<bd){bd=d;bi=i;}});return bi;}"""


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1280, 'height': 720})
        pg = new_page(ctx)
        start_battle(pg)

        # 1) vznik zdrojů
        r = pg.evaluate(RS_LIST)
        L, B = r['L'], r['B']
        print('zdroje:', json.dumps(L, ensure_ascii=False))
        nw = sum(1 for q in L if q['k'] == 'w'); nf = sum(1 for q in L if q['k'] == 'f')
        dist = lambda q, b: ((q['x'] - b[0]) ** 2 + (q['z'] - b[1]) ** 2) ** .5
        near = [{k: min([dist(q, B[t]) for q in L if q['k'] == k] or [1e9]) for k in 'wf'} for t in (0, 1)]
        minb = min(min(dist(q, B[0]), dist(q, B[1])) for q in L) if L else 0
        print('počet voda/benzín:', nw, nf, 'nejbližší k základnám:', near, 'nejblíž k základně:', round(minb))
        ok = check('nová hra má RULES.res2', r['res2'] is True, ok)
        ok = check('3–4 vodní a 3–4 benzínové zdroje', 3 <= nw <= 4 and 3 <= nf <= 4, ok)
        ok = check('žádný zdroj blíž než 400 m k základně', minb >= 399, ok)
        ok = check('oba týmy mají vodu i benzín do 900 m', all(v <= 901 for n in near for v in n.values()), ok)
        names = [q['name'] for q in L]
        ok = check('názvy vyplněné a jedinečné', all(names) and len(set(names)) == len(names), ok)
        pg.evaluate("()=>{window.__game.newGame();window.__game.paused=true}")
        r2 = pg.evaluate(RS_LIST)
        ok = check('nová hra se stejným semínkem = stejné zdroje', r2['L'] == L and r2['B'] == B, ok)

        # 2) zabrání, spor, převzetí, hash
        iw = pg.evaluate(HOME, 'w')
        c = pg.evaluate("""(i)=>{const g=window.__game,R=g.RSRC[i],us=[];for(let k=0;k<3;k++)us.push(g.spawn('soldier',0,R.x+k*3-3,R.z+2));
          g.step(0.1,40);const a={owner:R.owner,cap:R.cap};g.step(0.1,80);return {a,owner:R.owner,cap:R.cap,ids:us.map(u=>u.id)};}""", iw)
        print('zabrání:', c)
        ok = check('3 pěšáci zaberou vodní zdroj (do 12 s)', c['owner'] == 0 and c['cap'] >= 100, ok)
        far = pg.evaluate("""()=>{const g=window.__game,B=g.BASEP;let bi=-1,bd=-1;g.RSRC.forEach((r,i)=>{if(r.owner!==-1)return;const d=Math.min(Math.hypot(r.x-B[0][0],r.z-B[0][1]),Math.hypot(r.x-B[1][0],r.z-B[1][1]));if(d>bd){bd=d;bi=i;}});return bi;}""")
        c = pg.evaluate("""(i)=>{const g=window.__game,R=g.RSRC[i];const a=g.spawn('soldier',0,R.x-4,R.z),b=g.spawn('soldier',1,R.x+4,R.z);
          a.order={type:'hold'};b.order={type:'hold'};g.step(0.1,20);const o={contest:R.contest,cap:R.cap,owner:R.owner};g.kill(a);g.kill(b);g.step(0.1,1);return o;}""", far)
        print('spor:', c)
        ok = check('dva týmy v kruhu = sporný zdroj, nikdo nezabírá', c['contest'] == 1 and c['cap'] == 0 and c['owner'] == -1, ok)
        h = pg.evaluate("""(i)=>{const g=window.__game,R=g.RSRC[i],h1=g.stateHash();R.owner=1;const h2=g.stateHash();R.owner=0;const h3=g.stateHash();return [h1,h2,h3];}""", iw)
        ok = check('vlastnictví zdroje mění stateHash', h[0] != h[1] and h[0] == h[2], ok)

        # 3) výnos 1 / 0,25 a stavba u drženého zdroje
        y = pg.evaluate("""(i)=>{const g=window.__game,R=g.RSRC[i],hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          let sp=null;for(let k=0;k<80&&!sp;k++){const a=k*2.4,rr=20+k,x=R.x+Math.cos(a)*rr,z=R.z+Math.sin(a)*rr;if(rr<R.r-12&&g.validSpot(0,'pump',x,z))sp=[x,z];}
          if(!sp)return {sp:null};
          const pu=g.spawn('pump',0,sp[0],sp[1]),ph=g.spawn('pump',0,hq.x+70,hq.z+10);
          g.water[0]=100;g.step(0.1,100);
          return {sp,yIn:pu.yld,yOut:ph.yld,gain:g.water[0]-100,rsY:g.rsYield(0,'pump',sp[0],sp[1]),rsYfoe:g.rsYield(1,'pump',sp[0],sp[1])};}""", iw)
        print('výnos:', y)
        ok = check('u drženého zdroje se smí stavět pumpa', y.get('sp') is not None, ok)
        if y.get('sp'):
            ok = check('výnos v kruhu drženého zdroje 1, mimo 0,25', y['yIn'] == 1 and y['yOut'] == .25 and y['rsYfoe'] == .25, ok)
            ok = check('příjem vody za 10 s = (1 + 0,25) × 2 × 10', abs(y['gain'] - 25) < 1, ok)

        # převzetí nepřítelem (naše pěšáky u zdroje odebereme, zdroj ztratíme, pumpa spadne na nouzový výkon)
        cap_ids = pg.evaluate("(i)=>{const g=window.__game,R=g.RSRC[i];return g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&Math.hypot(e.x-R.x,e.z-R.z)<80).map(e=>e.id)}", iw)
        c = pg.evaluate("""([i,ids])=>{const g=window.__game,R=g.RSRC[i];g.ents.filter(e=>ids.includes(e.id)).forEach(e=>g.kill(e));
          const foe=[];for(let k=0;k<3;k++){const u=g.spawn('soldier',1,R.x+k*3-3,R.z-2);u.order={type:'hold'};foe.push(u);}
          let lost=-1;for(let s=0;s<60;s++){g.step(0.1,5);if(lost<0&&R.owner===-1)lost=s;if(R.owner===1)break;}
          const pu=g.ents.find(e=>e.type==='pump'&&e.team===0&&e.rsi===i);return {owner:R.owner,lost,yld:pu?pu.yld:null};}""", [iw, cap_ids])
        print('převzetí:', c)
        ok = check('nepřítel zdroj přebere a naše pumpa spadne na 0,25', c['owner'] == 1 and c['lost'] >= 0 and c['yld'] == .25, ok)

        # 4) save / load, starý save bez příznaku
        s = pg.evaluate("""()=>{const g=window.__game;g.saveGame('pp_rs');const o=JSON.parse(localStorage.getItem('pp_rs'));
          const own=g.RSRC.map(r=>r.owner);delete o.res2;delete o.rs;localStorage.setItem('pp_rs_old',JSON.stringify(o));
          const n=JSON.parse(localStorage.getItem('pp_rs'));return {res2:n.res2,rs:n.rs,own};}""")
        print('save:', s)
        ok = check('save má res2 a rs se všemi zdroji', s['res2'] == 1 and isinstance(s['rs'], list) and len(s['rs']) == len(L), ok)
        o = pg.evaluate("""()=>{const g=window.__game;const okL=g.loadGame('pp_rs_old');g.step(0.1,2);
          const P=g.ents.filter(e=>!e.dead&&e.type==='pump');return {okL,res2:g.RULES.res2,n:g.RSRC.length,vis:!!g.RSVIS,
            y:P.map(e=>[e.yld,g.yieldAt('pump',e.x,e.z)])};}""")
        print('starý save:', o)
        ok = check('starý save bez příznaku = staré pravidlo (bez zdrojů, výkon podle okolí 1 / 0,5)',
                   o['okL'] and o['res2'] is False and o['n'] == 0 and not o['vis'] and len(o['y']) >= 2 and all(a == b and a in (1, .5) for a, b in o['y']), ok)
        o = pg.evaluate("""()=>{const g=window.__game;const okL=g.loadGame('pp_rs');g.step(0.1,1);return {okL,res2:g.RULES.res2,own:g.RSRC.map(r=>r.owner)};}""")
        print('load:', o)
        ok = check('load vrátí vlastníky zdrojů', o['okL'] and o['res2'] is True and o['own'] == s['own'], ok)
        # načtení s jiným semínkem (newGame při loadu vybere jiné základny): zdroje ze save na stejném místě a se stejným vlastníkem;
        # save bez poloh zdrojů (jen [owner,cap,who]) je vygeneruje podle obnovených základen = stejně; po načtení se hláška nedostatku neopakuje
        o = pg.evaluate("""()=>{const g=window.__game,L=()=>g.RSRC.map(r=>[r.k,Math.round(r.x),Math.round(r.z),r.name,r.owner]);const before=L();
          const raw=JSON.parse(localStorage.getItem('pp_rs'));raw.wat=[0,150,150];localStorage.setItem('pp_rs',JSON.stringify(raw));
          window.__simSeed=999;const a=g.loadGame('pp_rs');const A=L(),dry=g.RSDRY[0].slice(),ban=document.getElementById('banner').textContent;
          raw.rs=raw.rs.map(q=>q.slice(0,3));localStorage.setItem('pp_rs_np',JSON.stringify(raw));window.__simSeed=4242;const b=g.loadGame('pp_rs_np');const B=L();
          window.__simSeed=12345;localStorage.removeItem('pp_rs_np');return {a,b,before,A,B,dry,ban,rs0:raw.rs[0]};}""")
        print('load s jiným semínkem:', o)
        ok = check('load s jiným semínkem: stejné zdroje (poloha, název, vlastník)', o['a'] and o['A'] == o['before'], ok)
        ok = check('save bez poloh zdrojů: zdroje podle obnovených základen (stejné, vlastník zachován)', o['b'] and [q[:4] for q in o['B']] == [q[:4] for q in o['before']] and o['B'][0][4] == o['before'][0][4], ok)
        ok = check('po načtení bez vody: RSDRY nastavené ze stavu, hláška se neopakuje', o['dry'][0] == 1 and 'Došl' not in o['ban'], ok)
        # mise: pevné zdroje start.rs; bez nich se zdroje počítají od skutečné základny mise (start.hq)
        m = pg.evaluate("""()=>{const g=window.__game,W=[g.WOX,g.WOZ],o={};
          g.misLoad({id:'rs_t1',n:'T1',start:{foe:false,hq:[-480,-1250,[]],rs:[{k:'w',x:1110,z:-860,name:'Testovací vodárna'},{k:'f',x:-250,z:-1400}]},obj:[{id:'o1',t:'survive',T:999}]});g.paused=true;
          o.fix=g.RSRC.map(r=>({k:r.k,dx:Math.round(r.x-window.__g2l(1110,-860)[0]),dz:Math.round(r.z-window.__g2l(1110,-860)[1]),name:r.name}));o.chk=g.misCheck({id:'x',start:{rs:[{k:'q',x:0}]},obj:[{id:'o1',t:'survive'}]});
          g.misLoad({id:'rs_t2',n:'T2',start:{hq:[1300,1300,[]]},obj:[{id:'o1',t:'survive',T:999}]});g.paused=true;const B=g.BASEP[0];
          o.near={w:Math.min(...g.RSRC.filter(r=>r.k==='w').map(r=>Math.hypot(r.x-B[0],r.z-B[1]))),f:Math.min(...g.RSRC.filter(r=>r.k==='f').map(r=>Math.hypot(r.x-B[0],r.z-B[1])))};
          const BG=window.__l2g(B[0],B[1]);o.base=[Math.round(BG[0]),Math.round(BG[1])];return o;}""")
        print('mise:', m)
        ok = check('mise start.rs: pevné zdroje na místě (název, poloha ±60 m)', len(m['fix']) == 2 and m['fix'][0]['name'] == 'Testovací vodárna' and abs(m['fix'][0]['dx']) <= 60 and abs(m['fix'][0]['dz']) <= 60 and m['fix'][1]['name'], ok)
        ok = check('misCheck odhalí špatné start.rs', any('start.rs' in e for e in m['chk']), ok)
        ok = check('mise se start.hq: voda i benzín 400–900 m od skutečné základny', all(399 <= v <= 901 for v in m['near'].values()), ok)
        pg.evaluate(smoke.skjs("()=>{['pp_rs','pp_rs_old','pp_save','pp_auto'].forEach(k=>localStorage.removeItem(k))}"))

        # 5) nedostatek benzínu a vody
        d = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),o={};
          const t=g.spawn('tank',0,hq.x+40,hq.z+40),s=g.spawn('soldier',0,hq.x+44,hq.z+40),he=g.spawn('heli',0,hq.x+30,hq.z+50);
          g.fuel[0]=500;g.water[0]=500;o.t1=g.speedAt(t);o.s1=g.speedAt(s);o.h1=g.speedAt(he);o.d1=g.dmgOf(s);
          g.fuel[0]=0;g.water[0]=0;o.t0=g.speedAt(t);o.s0=g.speedAt(s);o.h0=g.speedAt(he);o.d0=g.dmgOf(s);o.dt0=g.dmgOf(t);
          const fa=g.spawn('factory',0,hq.x-80,hq.z+20);fa.queue.push({type:'tank',t:0});
          const nT=()=>g.ents.filter(e=>!e.dead&&e.team===0&&e.type==='tank').length,n0=nT();
          g.step(0.1,8);o.banner=document.getElementById('banner').textContent;g.step(0.1,92);
          o.q0={len:fa.queue.length,t:fa.queue.length?fa.queue[0].t:-1,tanks:nT()-n0};
          g.fuel[0]=200;g.water[0]=200;g.step(0.1,200);o.q1={len:fa.queue.length,tanks:nT()-n0};
          g.kill(t);g.kill(s);g.kill(he);return o;}""")
        print('nedostatek:', d)
        ok = check('bez benzínu tank a vrtulník ×0,6', abs(d['t0'] / d['t1'] - .6) < 1e-6 and abs(d['h0'] / d['h1'] - .6) < 1e-6, ok)
        ok = check('bez vody pěšák ×0,8 rychlost i poškození (tank poškození beze změny)', abs(d['s0'] / d['s1'] - .8) < 1e-6 and abs(d['d0'] / d['d1'] - .8) < 1e-6 and d['dt0'] > 0, ok)
        ok = check('bez benzínu výroba tanku stojí (s hláškou)', d['q0'] == {'len': 1, 't': 0, 'tanks': 0} and 'benzín' in d['banner'], ok)
        ok = check('po doplnění benzínu se výroba obnoví', d['q1'] == {'len': 0, 'tanks': 1}, ok)
        pg.close()

        # 6) AI: bez vody a benzínu, bez pump a skladů → dostane se z toho, drží zdroj
        pg = new_page(ctx)
        start_battle(pg)
        a = pg.evaluate("""()=>{const g=window.__game;g.credits[1]=1500;g.water[1]=0;g.fuel[1]=0;let mw=0,mf=0;
          for(let k=0;k<12;k++){g.step(0.1,100);if(k>=3){mw=Math.max(mw,g.water[1]);mf=Math.max(mf,g.fuel[1]);}}
          const m=g.ents.filter(e=>!e.dead&&e.team===1);return {t:Math.round(g.time),w:g.water[1],f:g.fuel[1],mw,mf,pump:m.filter(e=>e.type==='pump').length,depot:m.filter(e=>e.type==='depot').length,
            own:g.RSRC.filter(r=>r.owner===1).length,state:g.state};}""")
        print('AI po 2 min bez vody a benzínu:', a)
        ok = check('AI se z nedostatku dostane (voda i benzín ≥ 1 na konci, od 30 s nad rezervou 3, kterou AI při nákupu drží; má pumpu i sklad)',
                   a['w'] >= 1 and a['f'] >= 1 and a['mw'] >= 3 and a['mf'] >= 3 and a['pump'] >= 1 and a['depot'] >= 1, ok)
        first = 120 if a['own'] >= 1 else None
        for k in range(6):
            c = pg.evaluate("""()=>{const g=window.__game;g.step(0.1,600);return {t:Math.round(g.time),own:g.RSRC.filter(r=>r.owner===1).length,
              ownP:g.RSRC.filter(r=>r.owner===0).length,w:Math.round(g.water[1]),f:Math.round(g.fuel[1]),state:g.state}}""")
            print('AI', c)
            if first is None and c['own'] >= 1:
                first = c['t']
            if c['t'] >= 480:
                break
        ok = check('AI do 8 min drží aspoň 1 zdroj (poprvé v %s s, na konci %d)' % (first, c['own']), first is not None and first <= 480 and c['own'] >= 1, ok)
        pg.close()

        # 7) snímky
        pg = new_page(ctx)
        start_battle(pg)
        iw = pg.evaluate(HOME, 'w')
        pg.evaluate("""(i)=>{const g=window.__game,R=g.RSRC[i];for(let k=0;k<3;k++)g.spawn('soldier',0,R.x+k*3-3,R.z+2);g.step(0.1,120);
          g.cam.x=R.x;g.cam.z=R.z+60;g.cam.dist=300;}""", iw)
        pg.wait_for_timeout(1500)
        pg.screenshot(path=os.path.join(OUT, 'res_map.png'))
        pg.evaluate("()=>{const g=window.__game,h=g.ents.find(e=>e.team===0&&e.type==='hq');g.cam.x=h.x;g.cam.z=h.z;g.cam.dist=1400;}")
        pg.wait_for_timeout(1500)
        pg.screenshot(path=os.path.join(OUT, 'res_overview.png'))
        pg.evaluate("""(i)=>{const g=window.__game,R=g.RSRC[i];g.cam.x=R.x;g.cam.z=R.z+90;g.cam.dist=330;g.setSel([g.ents.find(e=>e.team===0&&e.type==='hq')]);}""", iw)
        pg.wait_for_timeout(800)
        click(pg, '#buildRow [data-type=pump]')
        pt = pg.evaluate("(i)=>{const R=window.__game.RSRC[i];return [R.x+25,R.z+10]}", iw)
        sp = pg.evaluate("([x,z])=>window.__dbg.toS({x,z})", pt)
        pg.mouse.move(sp['x'] if isinstance(sp, dict) else sp[0], sp['y'] if isinstance(sp, dict) else sp[1])
        pg.wait_for_timeout(1500)
        z = pg.evaluate("""()=>{const g=window.__game,V=g.RSVIS;return {zw:!!(V&&V[1]&&V[1].visible),zf:!!(V&&V[2]&&V[2].visible),yl:g.placing&&g.placing.yl,
          ok:g.placing&&g.placing.ok,desc:document.getElementById('bdesc').textContent}}""")
        print('stavba pumpy:', z)
        ok = check('s pumpou v ruce jsou vidět vodní zóny (ne benzínové), náhled hlásí výkon', z['zw'] and not z['zf'] and 'Tady:' in z['desc'], ok)
        ok = check('u drženého zdroje náhled hlásí plný výkon', z['yl'] == 1 and 'PLNÝ' in z['desc'], ok)
        pg.screenshot(path=os.path.join(OUT, 'res_build.png'))
        pg.keyboard.press('Escape'); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        z = pg.evaluate("()=>{const V=window.__game.RSVIS;return !!(V&&((V[1]&&V[1].visible)||(V[2]&&V[2].visible)))}")
        ok = check('po zrušení stavby zóny zmizí', not z, ok)
        pg.close()
        b.close()
    print('chyby v konzoli:', errs[:5]); ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
