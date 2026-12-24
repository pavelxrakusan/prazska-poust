"""Beta: snímky všech jednotek zblízka v týmu 0 a 1 (fáze 10) + přehled bitvy. Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/units_shots.py

Výstup: tests/out/hra/units_<typ>.png (tým 0 vlevo, tým 1 vpravo), units_inf.png (pěchota a role), units_battle.png (přehled).
Nic nehodnotí, jen selže na chybě v konzoli nebo na nenačteném modelu.
"""
import os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click
from playwright.sync_api import sync_playwright

VEH = ['tank', 'htank', 'harv', 'scout', 'raider', 'arty', 'aav', 'heli', 'drone', 'mech', 'apc', 'hcarrier', 'strike', 'recon']
BLD = ['hq', 'barracks', 'refinery', 'factory', 'radar', 'repair', 'mg', 'rturret', 'aa', 'heliport', 'airbase', 'power', 'dorm', 'pump', 'depot', 'silo']   # Armáda v3: budovy (jedna sada snímků jako vozidla)
INF = ['soldier', 'rocket', 'sniper', 'engi', 'medic', 'hero']
errs = []


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 800, 'height': 480})
        pg = ctx.new_page()
        pg.set_default_timeout(120000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','mid')}catch(e){}")
        pg.route(BASE + '**', serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
        pg.goto(BASE + TEST.replace(os.sep, '/'))
        wait_js(pg, "document.getElementById('go').disabled===false", 180)
        click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go'); pg.wait_for_timeout(2500)
        pg.evaluate("()=>{window.__game.paused=true;window.__game.time=300}")   # poledne
        pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")   # bez HUD
        wait_js(pg, "Object.values(window.__unitGlb).every(v=>v!=='loading')", 120)
        print('zdroj modelů:', pg.evaluate("()=>window.__unitGlbSrc"))
        ok &= pg.evaluate("()=>Object.values(window.__unitGlb).every(v=>v==='ok')")
        # prázdné místo za základnou týmu 0: jednotky se staví do řady přes __ugModel (bez simulace), kamera shora šikmo jako ve hře
        pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),sc=window.__dbg.scene;window.__shotBase={x:hq.x+300,z:hq.z+300};
          const gr=new __THREE.Mesh(new __THREE.PlaneGeometry(400,400),new __THREE.MeshStandardMaterial({color:0x9a8a6a,roughness:1}));gr.rotation.x=-Math.PI/2;gr.position.set(window.__shotBase.x,g.H(window.__shotBase.x,window.__shotBase.z)-.02,window.__shotBase.z);gr.receiveShadow=true;sc.add(gr);window.__shotGround=gr;
          window.__shotHide=()=>sc.children.forEach(c=>{if(!c.isLight&&c!==gr&&!(window.__shotObjs||[]).includes(c)&&!c.isCamera)c.visible=false;});window.__shotHide();}""")
        for t in ([] if '--battle' in sys.argv else VEH + BLD + INF):
            r = pg.evaluate("""([t,inf])=>{const g=window.__game,B=window.__shotBase,sc=window.__dbg.scene,out=[];
              [0,1].forEach(team=>{const m=window.__ugModel(t,team);if(!m)return;const bd=!!DEF[t].b,off=bd?DEF[t].r*.95+2:(inf?1.1:4),x=B.x+(team?off:-off),z=B.z,y=g.H(B.x,B.z)+(['heli','hcarrier','strike','recon'].includes(t)?3:t==='drone'?5:0);
                m.position.set(x,y,z);m.rotation.y=bd?(team?Math.PI:0):2.4;sc.add(m);out.push(m);});
              window.__shotObjs=(window.__shotObjs||[]).concat(out);
              g.cam.x=B.x;g.cam.z=B.z;g.cam.dist=inf?5.5:DEF[t].b?Math.max(40,DEF[t].r*4.2):(t==='drone'?14:(t==='scout'||t==='raider'?22:(['hcarrier','strike','recon'].includes(t)?40:30)));g.step(0.01,1);return out.length;}""", [t, t in INF])
            pg.evaluate("()=>window.__shotHide()"); pg.wait_for_timeout(700)
            pg.screenshot(path=os.path.join(OUT, 'units_%s.png' % t))
            pg.evaluate("()=>{const sc=window.__dbg.scene;(window.__shotObjs||[]).forEach(o=>sc.remove(o));window.__shotObjs=[];}")
            ok &= r == 2
        # pěchota a role: 6 typů × 2 týmy v řadě
        if '--battle' not in sys.argv: pg.evaluate("""(types)=>{const g=window.__game,B=window.__shotBase,sc=window.__dbg.scene;window.__shotObjs=[];
          types.forEach((t,i)=>[0,1].forEach(team=>{const m=window.__ugModel(t,team);if(!m)return;const x=B.x+(i-2.5)*2.2,z=B.z+team*2.4,y=g.H(B.x,B.z);m.position.set(x,y,z);m.rotation.y=2.9;sc.add(m);window.__shotObjs.push(m);}));
          g.cam.x=B.x;g.cam.z=B.z+1;g.cam.dist=9;g.step(0.01,1);}""", INF)
        if '--battle' not in sys.argv:
            pg.evaluate("()=>window.__shotHide()"); pg.wait_for_timeout(900)
            pg.screenshot(path=os.path.join(OUT, 'units_inf.png'))
            pg.evaluate("()=>{window.WXTODF=.02}"); pg.wait_for_timeout(1800)   # A4: noc, pěchota svítí jen na glow částech
            pg.screenshot(path=os.path.join(OUT, 'units_inf_night.png'))
            pg.evaluate("()=>{window.WXTODF=null}")
        pg.close()
        # přehled bitvy: normální hra, kamera nad základnou
        pg = ctx.new_page()
        pg.set_default_timeout(120000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','mid')}catch(e){}")
        pg.route(BASE + '**', serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.goto(BASE + TEST.replace(os.sep, '/'))
        wait_js(pg, "document.getElementById('go').disabled===false", 180)
        click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go'); pg.wait_for_timeout(2500)
        wait_js(pg, "Object.values(window.__unitGlb).every(v=>v!=='loading')", 120)
        pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")
        pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),hq1=g.ents.find(e=>e.team===1&&e.type==='hq');
          const mx=(hq.x+hq1.x)/2,mz=(hq.z+hq1.z)/2;const ts=['tank','htank','scout','raider','arty','aav','heli','harv','soldier','rocket'];
          ts.forEach((t,i)=>[0,1].forEach(tm=>{try{g.spawn(t,tm,mx+(i-5)*9,mz+tm*14)}catch(e){}}));g.cam.x=mx;g.cam.z=mz+7;g.cam.dist=70;g.time=300;g.paused=true;g.step(0.1,3);}""")
        pg.wait_for_timeout(1500)
        pg.screenshot(path=os.path.join(OUT, 'units_battle.png'))
        # A4: pohled z RTS výšky ~250 m, týmy vedle sebe (den, noc), potom vybraná skupina s kruhy výběru (HUD a překryv zapnuté)
        pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),hq1=g.ents.find(e=>e.team===1&&e.type==='hq');
          const mx=(hq.x+hq1.x)/2,mz=(hq.z+hq1.z)/2;window.__rtsOwn=[];const ts=['tank','htank','scout','raider','arty','aav','heli','soldier','rocket','soldier'];
          ts.forEach((t,i)=>[0,1,2].forEach(tm=>{try{const e=g.spawn(t,tm,mx+(i-5)*14,mz-30+tm*30);if(tm===0)window.__rtsOwn.push(e)}catch(e){}}));g.cam.x=mx;g.cam.z=mz;g.cam.dist=250;g.step(0.1,3);}""")
        pg.wait_for_timeout(1500); pg.screenshot(path=os.path.join(OUT, 'units_rts.png'))
        pg.evaluate("()=>{window.WXTODF=.02}"); pg.wait_for_timeout(1800); pg.screenshot(path=os.path.join(OUT, 'units_rts_night.png'))
        pg.evaluate("()=>{window.WXTODF=null;const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{el.style.display=''});window.__game.setSel(window.__rtsOwn.filter(e=>!e.dead));window.__game.cam.dist=120}")
        pg.wait_for_timeout(1800); pg.screenshot(path=os.path.join(OUT, 'units_rts_sel.png'))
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
