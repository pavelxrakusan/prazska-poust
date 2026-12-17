"""Beta: druhá a třetí surovina, voda a palivo (fáze 6). Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/economy_beta.py

Kontroly:
  1. výkon čerpadla / skladu podle okolí (staré pravidlo, resYieldAt) je 1 nebo .5, u vody je plný;
     (nové hry mají RULES.res2: výkon podle drženého zdroje 1 / 0,25, to hlídá tests/resources_beta.py; náhled stavby v bodě 8 jede po staru)
  2. dokončená Čerpací stanice a Palivový sklad zvyšují vodu a palivo (přírůstek odpovídá výkonu);
  3. výroba tanku odečte palivo i cukr, bez paliva se tank nezařadí; pěšák totéž s vodou;
  4. save/load zachová vodu a palivo i obě budovy, budovy jdou do pole `eb` (ostrá verze ho nečte);
  5. starý save bez nových polí (a s poškozenými) se načte s výchozími 150 / 150;
  6. save s čerpadlem a skladem se načte v ostré verzi (index.html);
  7. AI do 4 minut postaví čerpadlo i sklad a neuvázne (po 10 minutách má armádu, suroviny nejsou NaN);
  8. snímky HUD (desktop, mobil) a obou budov do tests/out/hra/economy_*.png (a kopie do .cache/sdd/suroviny/).
"""
import os, sys, json, shutil
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get water(){return water},get fuel(){return fuel},setRes:function(w,f){water[0]=w;fuel[0]=f},"
                "yieldAt:resYieldAt,get RESC(){return RESC},pipR:pipR,validSpot:validSpot,get placing(){return placing},"
                "oldRules:function(){RULES.res2=false;RSRC=[];rsVisBuild();},"   # staré pravidlo (save bez res2): výkon 1 / 0,5 podle okolí, bez zdrojů na mapě
                "aiSpot:function(type){AIT=1;var h=ents.find(function(e){return e.team===1&&e.type==='hq'});var r=aiResSpot(type,h,0);return r&&{x:r[0],z:r[1],y:resYieldAt(type,r[0],r[1])}},")
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click, SEED_JS
from playwright.sync_api import sync_playwright

errs = []
COPY = os.path.join(ROOT, '.cache', 'sdd', 'suroviny')


def on_console(m):
    if m.type == 'error' and 'Failed to load resource' not in m.text:
        errs.append('console.error: ' + m.text)


def new_page(ctx, url_route=serve, mobile=False):
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("window.__simSeed=12345")   # semínko simulace připnuté před newGame (jinak závisí na počtu snímků v menu)
    pg.add_init_script("try{localStorage.setItem('pp_q','low')}catch(e){}")
    pg.route(BASE + '**', url_route)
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


def shot(pg, name):
    p = os.path.join(OUT, name)
    pg.screenshot(path=p)
    if os.path.isdir(COPY):
        shutil.copy(p, os.path.join(COPY, name))


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1280, 'height': 720})
        pg = new_page(ctx)
        start_battle(pg)

        # 1) výkon podle okolí
        r = pg.evaluate("""()=>{const g=window.__game,R=g.RESC;let full=0,half=0,bad=0,dfull=0,dhalf=0;
          for(let x=-1900;x<=1900;x+=190)for(let z=-1900;z<=1900;z+=190){const a=g.yieldAt('pump',x,z),d=g.yieldAt('depot',x,z);
            if(a===1)full++;else if(a===.5)half++;else bad++;if(d===1)dfull++;else if(d===.5)dhalf++;else bad++;}
          let onWater=null;if(R.water.length){const v=R.water[0].rs[0][0];onWater=g.yieldAt('pump',v[0],v[1]);}
          let onInd=null;if(R.indus.length){const v=R.indus[0].rs[0][0];onInd=g.yieldAt('depot',v[0],v[1]);}
          return {full,half,bad,dfull,dhalf,onWater,onInd,nw:R.water.length,ni:R.indus.length,nf:R.flow.length};}""")
        print('výkon podle okolí:', r)
        ok &= r['bad'] == 0 and r['half'] > 0 and (r['onWater'] in (None, 1)) and (r['onInd'] in (None, 1))

        # 2) příjem
        r = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const pu=g.spawn('pump',0,hq.x+70,hq.z+10),de=g.spawn('depot',0,hq.x+70,hq.z+50);
          g.setRes(100,100);g.step(0.1,100);
          return {w:g.water[0]-100,f:g.fuel[0]-100,yp:pu.yld,yd:de.yld,id:[pu.id,de.id]};}""")
        print('příjem za 10 s:', r)
        ok &= abs(r['w'] - r['yp'] * 20) < 1 and abs(r['f'] - r['yd'] * 20) < 1 and r['yp'] > 0 and r['yd'] > 0

        # 3) odečet a blokace (train jen pošle povel přes issueCmd, flushCmds ho v testu provede hned, jinak až v dalším ticku)
        r = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),o={};
          const fa=g.spawn('factory',0,hq.x-70,hq.z+10),ba=g.spawn('barracks',0,hq.x-70,hq.z+60);
          g.credits[0]=2000;
          g.setSel([fa]);g.setRes(500,100);g.train('tank');g.flushCmds();
          o.tank={fuel:g.fuel[0],cr:g.credits[0],q:fa.queue.length};
          g.setRes(500,10);g.train('tank');g.flushCmds();
          o.tankNo={fuel:g.fuel[0],cr:g.credits[0],q:fa.queue.length};
          g.setSel([ba]);g.setRes(30,500);g.train('soldier');g.flushCmds();
          o.sol={water:g.water[0],q:ba.queue.length};
          g.setRes(10,500);g.train('soldier');g.flushCmds();
          o.solNo={water:g.water[0],q:ba.queue.length};
          return o;}""")
        print('odečet:', r)
        ok &= r['tank'] == {'fuel': 60, 'cr': 1830, 'q': 1} and r['tankNo'] == {'fuel': 10, 'cr': 1830, 'q': 1}
        ok &= r['sol'] == {'water': 15, 'q': 1} and r['solNo'] == {'water': 10, 'q': 1}

        # 4) save / load
        r = pg.evaluate("""()=>{const g=window.__game;g.setRes(77.5,33.25);
          const cnt=()=>g.ents.filter(e=>!e.dead&&e.team===0&&(e.type==='pump'||e.type==='depot')).length;
          const before=cnt();g.saveGame('pp_ec');const o=JSON.parse(localStorage.getItem('pp_ec'));
          const types=o.e.map(s=>s.t);
          return {before,wat:o.wat,fuel:o.fuel,inE:types.filter(t=>t==='pump'||t==='depot').length,eb:(o.eb||[]).map(s=>s.t).sort(),hasEb:Array.isArray(o.eb)};}""")
        print('save:', r)
        ok &= r['wat'][0] == 77.5 and r['fuel'][0] == 33.25 and r['inE'] == 0 and r['eb'] == ['depot', 'pump'] and r['before'] == 2
        pg.evaluate(smoke.skjs("()=>{localStorage.setItem('pp_save',localStorage.getItem('pp_ec'))}"))
        r2 = pg.evaluate("""()=>{const g=window.__game;g.setRes(1,2);const okL=g.loadGame('pp_ec');
          return {okL,w:g.water[0],f:g.fuel[0],n:g.ents.filter(e=>!e.dead&&e.team===0&&(e.type==='pump'||e.type==='depot')).length};}""")
        print('load:', r2)
        ok &= r2['okL'] and r2['w'] == 77.5 and r2['f'] == 33.25 and r2['n'] == 2

        # 5) starý save bez polí a poškozený
        r3 = pg.evaluate("""()=>{const g=window.__game,o=JSON.parse(localStorage.getItem('pp_ec'));
          delete o.wat;delete o.fuel;delete o.eb;localStorage.setItem('pp_old',JSON.stringify(o));
          g.setRes(1,2);const a=g.loadGame('pp_old');const A={ok:a,w:g.water.slice(),f:g.fuel.slice(),n:g.ents.filter(e=>!e.dead&&(e.type==='pump'||e.type==='depot')).length};
          o.wat=['x',-5,null];o.fuel='abc';const hq=o.e.find(s=>s.t==='hq'&&s.m===0);o.eb=[{t:'neexistuje',m:0,x:0,z:0,p:1,q:[]},{t:'pump',m:0,p:1},null,5,{t:'pump',m:0,x:'a',z:0,p:1,q:[]},{t:'depot',m:0,x:hq.x+60,z:hq.z+60,p:1,q:[]}];localStorage.setItem('pp_bad',JSON.stringify(o));
          g.setRes(1,2);const c=g.loadGame('pp_bad');return {A,B:{ok:c,w:g.water.slice(),f:g.fuel.slice(),n:g.ents.filter(e=>!e.dead&&(e.type==='pump'||e.type==='depot')).length}};}""")
        print('starý / poškozený save:', r3)
        ok &= r3['A']['ok'] and r3['A']['w'] == [150, 150, 150] and r3['A']['f'] == [150, 150, 150] and r3['A']['n'] == 0
        ok &= r3['B']['n'] == 1   # poškozené prvky eb se přeskočí, jediný platný zůstane
        ok &= r3['B']['ok'] and r3['B']['w'] == [150, 150, 150] and r3['B']['f'] == [150, 150, 150]
        pg.evaluate("()=>{['pp_old','pp_bad'].forEach(k=>localStorage.removeItem(k))}")

        # 6b) AI bez vody a průmyslu: místo se najde i tak (poloviční výkon)
        r = pg.evaluate("""()=>{const g=window.__game,R=g.RESC;R.water=[];R.flow=[];R.indus=[];return g.aiSpot('pump')}""")
        print('AI místo bez vody:', r)
        ok &= bool(r) and r['y'] == .5
        # 6) save s budovami v ostré verzi
        pg.goto('about:blank')
        p4 = new_page(ctx)
        p4.on('pageerror', lambda e: errs.append('ostrá verze: ' + str(e)))
        p4.goto(BASE + smoke.SAVE_PAGE)
        wait_js(p4, "document.getElementById('go').disabled===false", 180)
        click(p4, '#ld')
        wait_js(p4, "window.__game&&window.__game.state==='play'", 120)
        n = p4.evaluate("window.__game.ents.filter(e=>!e.dead).length")
        print('ostrá verze načetla save s čerpadlem a skladem, entit:', n); ok &= n > 5
        p4.evaluate(smoke.skjs("localStorage.removeItem('pp_save');localStorage.removeItem('pp_auto');localStorage.removeItem('pp_ec')"))
        p4.close()

        # 7) AI
        pg = new_page(ctx)
        start_battle(pg)
        found = None
        for chunk in range(1, 21):
            c = pg.evaluate("""()=>{const g=window.__game;g.step(0.1,300);const m=g.ents.filter(e=>!e.dead&&e.team===1);
              return {t:Math.round(g.time),pump:m.filter(e=>e.type==='pump').length,depot:m.filter(e=>e.type==='depot').length,
                army:m.filter(e=>!e.b&&e.type!=='harv').length,w:Math.round(g.water[1]),f:Math.round(g.fuel[1]),cr:Math.round(g.credits[1])};}""")
            if chunk % 2 == 0:
                print('AI', c)
            if found is None and c['pump'] >= 1 and c['depot'] >= 1:
                found = c['t']
        # limit s rezervou: smysl je, že AI vodu a palivo staví a neuvázne, ne přesný čas (se semínkem je 270 s)
        ok &= found is not None and found <= 360 and c['army'] >= 4 and all(x == x for x in (c['w'], c['f'], c['cr']))
        print('AI postavila čerpadlo i sklad v čase:', found, 's')

        pg.close()   # po 10 min simulace může být naše HQ zničené, snímky na čerstvé hře
        pg = new_page(ctx)
        start_battle(pg)
        # 8) snímky
        pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const a=g.spawn('pump',0,hq.x+50,hq.z+40),d=g.spawn('depot',0,hq.x+90,hq.z+40);
          g.setRes(120,95);g.cam.x=hq.x+70;g.cam.z=hq.z+50;g.cam.dist=75;g.setSel([hq]);g.step(0.1,2)}""")
        pg.wait_for_timeout(1200)
        shot(pg, 'economy_hud_desktop.png')
        pg.evaluate("""()=>{const g=window.__game,e=g.ents.filter(x=>x.type==='pump'&&x.team===0).pop();g.cam.x=e.x+22;g.cam.z=e.z+22;g.cam.dist=36;g.setSel([e])}""")
        pg.wait_for_timeout(1200); shot(pg, 'economy_pump.png')
        pg.evaluate("""()=>{const g=window.__game,e=g.ents.filter(x=>x.type==='depot'&&x.team===0).pop();g.cam.x=e.x+26;g.cam.z=e.z+26;g.cam.dist=42;g.setSel([e])}""")
        pg.wait_for_timeout(1200); shot(pg, 'economy_depot.png')
        # náhled stavby: barva ducha při plném a polovičním výkonu (staré pravidlo; nové hry s RULES.res2 hlídá tests/resources_beta.py)
        pg.evaluate("()=>window.__game.oldRules()")
        gh = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),R=g.RESC;
          const out={};
          if(R.water.length){const v=R.water[0].rs[0][0];const b=g.spawn('barracks',0,v[0]+25,v[1]+25);out.b=b.id;}
          return out;}""")
        pg.wait_for_timeout(1500)
        pg.evaluate("()=>{window.__game.step(0.1,2)}")
        pg.wait_for_timeout(1500)
        # místa vybíráme tak, aby výtěžnost byla stejná i v okolí ±12 m (myš nikdy nezasáhne střed přesně)
        spots = pg.evaluate("""()=>{const g=window.__game,R=g.RESC,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const src=[[hq.x,hq.z]];if(R.water.length){const v=R.water[0].rs[0][0];src.push([v[0]+25,v[1]+25]);}
          const full=[],half=[],O=[[0,0],[12,0],[-12,0],[0,12],[0,-12],[12,12],[-12,-12],[12,-12],[-12,12]];
          for(const c of src)for(let dx=-300;dx<=300;dx+=15)for(let dz=-300;dz<=300;dz+=15){const x=c[0]+dx,z=c[1]+dz;
            const y=g.yieldAt('pump',x,z);if(y!==1&&y!==.5)continue;
            if(!O.every(o=>g.validSpot(0,'pump',x+o[0],z+o[1])&&g.yieldAt('pump',x+o[0],z+o[1])===y))continue;
            (y===1?full:half).push([x,z]);}
          return {full:full.slice(0,6),half:half.slice(0,6)};}""")
        print('místa pro náhled:', {k: len(v) for k, v in spots.items()})
        for key in ('full', 'half'):
            col = None
            if not spots[key]:
                print('náhled', key, ': žádné vhodné místo'); ok &= key == 'full'; continue
            for pt in spots[key]:
                pg.evaluate("([x,z])=>{const g=window.__game;g.cam.x=x;g.cam.z=z+30;g.cam.dist=90;g.setSel([g.ents.find(e=>e.team===0&&e.type==='hq')])}", pt)
                pg.wait_for_timeout(600)
                click(pg, '#buildRow [data-type=pump]')
                sp = pg.evaluate("([x,z])=>window.__dbg.toS({x,z})", pt)
                pg.mouse.move(sp['x'] if isinstance(sp, dict) else sp[0], sp['y'] if isinstance(sp, dict) else sp[1])
                pg.wait_for_timeout(1500)
                # duch je pod myší, takže očekávání bereme z výtěžnosti pod duchem (hra ji počítá z téže pozice)
                col = pg.evaluate("""()=>{const g=window.__game,p=g.placing;return p&&{c:p.ghost.material.color.getHex(),ok:p.ok,yl:p.yl,x:p.x,z:p.z,ye:g.yieldAt('pump',p.x,p.z)}}""")
                if col and col['ok'] and col['ye'] == (1 if key == 'full' else .5):
                    break
                pg.keyboard.press('Escape'); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
            print('náhled', key, ':', col)
            ok &= bool(col) and col['ok'] and col['c'] == (0x3de6d3 if key == 'full' else 0xffc040)
            shot(pg, 'economy_ghost_%s.png' % key)
            pg.keyboard.press('Escape'); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
            ok &= pg.evaluate('()=>!window.__game.placing')
        pg.close()
        # mobil: 390 a 360 px
        for w in (390, 360):
            mctx = b.new_context(viewport={'width': w, 'height': 780}, has_touch=True, is_mobile=True, device_scale_factor=2)
            pm = new_page(mctx)
            start_battle(pm)
            pm.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
              g.spawn('pump',0,hq.x+50,hq.z+40);g.setRes(1234,987);g.credits[0]=12345;g.SECTORS.slice(0,3).forEach(S=>{S.owner=1;S.cap=-100});g.step(0.1,1);g.cam.x=hq.x;g.cam.z=hq.z;g.cam.dist=120;g.setSel([hq]);
              document.body.classList.add('showBuild')}""")
            pm.wait_for_timeout(1500)
            m = pm.evaluate("()=>{const hg=document.querySelector('#top .hg').getBoundingClientRect();return {right:Math.round(hg.right),vw:innerWidth,touch:document.body.classList.contains('touch'),sec:document.getElementById('sec').textContent}}")
            print('mobil', w, m)
            ok &= m['right'] <= m['vw']
            shot(pm, 'economy_hud_mobile_%d.png' % w)
            pm.close(); mctx.close()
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
