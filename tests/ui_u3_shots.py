"""Beta2 UI fáze U3 (obrazovky): snímky a kontroly. Desktop 1440×900 a dotyk 640×900 (a 900×420 jen pro kampaň a inspektor).
Obsah: nastavení, jak hrát, hra pro dva, vzkazy, kampaň s detailem mise, inspektor (dominanta, zóna, most, budova s posádkou), jednotka s vlastnostmi,
výsledek bitvy (vítězství, porážka), pauza, Mapa Prahy (celek, s otevřeným info), nepodporovaný prohlížeč.
Výstup: tests/out/ui_u3/*.png. Kontroly: bez chyb v konzoli, bez vodorovného přetečení, inspektor se vejde do okna, texty v #cmd ≤ 70 znaků na řádek (max-width).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/ui_u3_shots.py [--page beta2/index.html] [--only menu|bitva|mapa|nogl]
"""
import os, sys, json
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUT = os.path.join(ROOT, 'tests', 'out', 'ui_u3')
os.makedirs(OUT, exist_ok=True)
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
VPO = sys.argv[sys.argv.index('--vp') + 1] if '--vp' in sys.argv else ''
errs = []
ok = True
VPS = (('d', (1440, 900), False), ('n', (640, 900), True))


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def shot(pg, name, wait=600):
    pg.wait_for_timeout(wait)
    pg.screenshot(path=os.path.join(OUT, name))


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def newpage(b, vp, touch, url, init=None):
    ctx = b.new_context(viewport={'width': vp[0], 'height': vp[1]}, has_touch=touch, is_mobile=touch)
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_vycvik','1')}catch(e){}")
    if init:
        pg.add_init_script(init)
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.goto(url)
    return ctx, pg


OVF = "()=>({ow:document.documentElement.scrollWidth,vw:innerWidth})"


def menu_and_battle(b, tag, vp, touch):
    print('%s: menu a bitva' % tag)
    url = BASE + TEST.replace(os.sep, '/') + boot({'win': [1192, -10992, 2000], 'ws': 'stmesto', 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'})
    ctx, pg = newpage(b, vp, touch, url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    if ONLY in ('', 'menu'):
        for t, nm in (('set', 'nastaveni'), ('help', 'jak_hrat'), ('mp', 'hra_pro_dva'), ('forum', 'vzkazy')):
            pg.evaluate("t=>document.querySelector('#mnav [data-tab='+t+']').click()", t)
            shot(pg, '%s_%s.png' % (tag, nm))
            o = pg.evaluate(OVF)
            check(o['ow'] <= o['vw'] + 1, '%s: %s bez vodorovného přetečení (%d / %d)' % (tag, nm, o['ow'], o['vw']))
        # kampaň: nová kampaň s dvěma splněnými misemi, detail další mise
        pg.evaluate("""()=>{CAMP2=camp2New('pra');const ids=camp2Ids();CAMP2.done=ids.slice(0,2);CAMP2.hero.lvl=3;C2SEL=null;campSync();document.querySelector('#mnav [data-tab=camp]').click();}""")
        shot(pg, '%s_kampan.png' % tag, 1200)
        d = pg.evaluate("""()=>{const c=document.getElementById('cmd'),p=c.querySelector('.cmb');const cs=p?getComputedStyle(p):null;
          return {t:c.textContent.length,btn:!!c.querySelector('[data-c2]'),lh:cs?parseFloat(cs.lineHeight):0,w:p?p.getBoundingClientRect().width:0,fs:cs?parseFloat(cs.fontSize):0,ow:document.documentElement.scrollWidth,vw:innerWidth}}""")
        check(d['btn'] and d['t'] > 20, '%s: detail mise má briefing a tlačítko Spustit misi' % tag)
        check(d['fs'] and d['w'] / (d['fs'] * 0.5) <= 80, '%s: briefing max ~70 znaků na řádek (šířka %.0f px při %.0f px)' % (tag, d['w'], d['fs']))
        check(d['ow'] <= d['vw'] + 1, '%s: kampaň bez vodorovného přetečení' % tag)
        pg.evaluate("()=>{const k=document.querySelectorAll('#mb .cmk');k[k.length-1].click();}")
        shot(pg, '%s_kampan_zamcena.png' % tag, 800)
    # bitva
    pg.evaluate("()=>{window.__simSeed=12345;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.wait_for_timeout(1500)
    if ONLY in ('', 'bitva'):
        # jednotka s vlastnostmi
        pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');g.cam.x=hq.x;g.cam.z=hq.z+40;g.cam.dist=170;
          const u=g.spawn('soldier',0,hq.x+20,hq.z+30);const t=g.spawn('tank',0,hq.x+30,hq.z+30);g.credits[0]=3000;window.__u3={u:u,t:t};g.setSel([u]);g.step(0.1,1);}""")
        frames(pg, 4)
        shot(pg, '%s_01_jednotka.png' % tag)
        st = pg.evaluate("()=>document.getElementById('selst').textContent")
        check('dostřel' in st and 'rychlost' in st, '%s: vlastnosti jednotky pod pruhem zdraví (%s)' % (tag, st))
        pg.evaluate("()=>{window.__game.setSel([window.__u3.t]);window.__game.step(0.1,1)}")
        shot(pg, '%s_02_tank.png' % tag, 400)
        # dominanta: budova s modelem + zóna
        print('  BINFO:', pg.evaluate("()=>({n:BINFO.length,zlm:BINFO.filter(b=>b.zlm!==undefined).length,lm:BINFO.filter(b=>b.lm!==undefined).length,zon:window.__zon.on})"))
        r = pg.evaluate("""()=>{const g=window.__game,e=BINFO.find(b=>b.zlm!==undefined&&!b.dead);if(!e)return null;
          g.cam.x=e.x;g.cam.z=e.z;g.cam.dist=260;g.setSel([e]);g.step(0.1,1);return {x:e.x,z:e.z}}""")
        frames(pg, 6)
        shot(pg, '%s_03_inspektor_dominanta.png' % tag, 900)
        if r:
            g = pg.evaluate("""()=>{const r=id=>{const e=document.getElementById(id).getBoundingClientRect();return [e.left,e.top,e.right,e.bottom]};return {i:r('w2info'),w:[innerWidth,innerHeight],ins:!!document.querySelector('#w2info .ins'),z:!document.getElementById('w2zon').hidden}}""")
            check(g['ins'] and g['i'][3] <= g['w'][1] and g['i'][2] <= g['w'][0] + 1, '%s: inspektor dominanty se vejde do okna %s' % (tag, g['i']))
        # zóna z seznamu
        pg.evaluate("""()=>{const g=window.__game;g.setSel([]);const Z=window.__zon.Z[0];g.cam.x=Z.x;g.cam.z=Z.z;g.cam.dist=300;window.__zon.sel=0;g.step(0.1,1);}""")
        frames(pg, 6)
        shot(pg, '%s_04_inspektor_zona.png' % tag, 900)
        check(pg.evaluate("()=>!!document.querySelector('#zinfo .ins')"), '%s: inspektor zóny' % tag)
        pg.keyboard.press('Escape')
        frames(pg, 3)
        check(pg.evaluate("()=>window.__zon.sel===-1"), '%s: Esc zavře inspektor zóny' % tag)
        # most
        r = pg.evaluate("""()=>{const g=window.__game,B=window.__brg.list[0];if(!B)return null;g.setSel([]);g.cam.x=B.x;g.cam.z=B.z;g.cam.dist=300;window.__brg.sel=0;g.step(0.1,1);return B.name}""")
        frames(pg, 6)
        if r:
            shot(pg, '%s_05_inspektor_most.png' % tag, 900)
            check(pg.evaluate("()=>!!document.querySelector('#brgp .ins')&&document.querySelector('#brgp .ia')!==null"), '%s: inspektor mostu (%s) s akcemi' % (tag, r))
            pg.keyboard.press('Escape')
            frames(pg, 3)
            check(pg.evaluate("()=>window.__brg.sel===-1"), '%s: Esc zavře inspektor mostu' % tag)
        # budova s posádkou
        r = pg.evaluate("""()=>{const g=window.__game;let b=null;
          for(const q of BINFO){if(q.dead||q.zlm!==undefined||q.gq)continue;garPrep(q);if(q.gc<6||q.h<12||q.h>60)continue;if(Math.abs(q.x)>1500||Math.abs(q.z)>1500)continue;if(!b||q.h>b.h)b=q;}
          if(!b)return null;const P=garExits(b),ids=[];EXPS[0][fogIdx(b.x,b.z)]=1;
          for(let k=0;k<4;k++){const p=P[k%P.length],f=findFree(p[0],p[1],1,40);ids.push(g.spawn('soldier',0,f[0],f[1]).id);}
          g.issueCmd({c:'gb',ids:ids,tb:b.bi});g.flushCmds();let t=0;while(t<900&&(!b.gq||b.gq.length<4)){g.step(1/30,15);t+=15;}
          g.cam.x=b.x;g.cam.z=b.z;g.cam.dist=220;g.setSel([b]);g.step(0.1,1);return {gc:b.gc,n:b.gq?b.gq.length:0}}""")
        frames(pg, 6)
        shot(pg, '%s_06_inspektor_budova.png' % tag, 900)
        print('  budova s posádkou:', r)
        check(pg.evaluate("()=>!!document.querySelector('#w2gar .ins')"), '%s: inspektor budovy s posádkou' % tag)
        o = pg.evaluate(OVF)
        check(o['ow'] <= o['vw'] + 1, '%s: bitva bez vodorovného přetečení' % tag)
        # pauza
        pg.evaluate("()=>{window.__game.setSel([]);openMenu();}")
        shot(pg, '%s_07_pauza.png' % tag)
        pg.evaluate("()=>resumeGame()")
        # výsledek: vítězství i porážka
        pg.evaluate("()=>{RSTAT[0]=7;RSTAT[1]=23;RSTAT[3]=4;endGame(true,'')}")
        shot(pg, '%s_08_vitezstvi.png' % tag, 900)
        check(pg.evaluate("()=>document.getElementById('mt').textContent==='Vítězství!'&&document.querySelectorAll('#mb .rst > div').length>=4&&!!document.querySelector('#mb [data-act=again]')"), '%s: výsledek vítězství se statistikami a akcemi' % tag)
        pg.evaluate("()=>{state='play';RSTAT[0]=31;RSTAT[1]=5;RSTAT[3]=0;endGame(false,'')}")
        shot(pg, '%s_09_porazka.png' % tag, 900)
        check(pg.evaluate("()=>document.getElementById('mt').textContent==='Porážka'&&document.getElementById('card').dataset.res==='lose'"), '%s: výsledek porážky' % tag)
    ctx.close()


def mapa(b, tag, vp, touch):
    print('%s: Mapa Prahy' % tag)
    ctx, pg = newpage(b, vp, touch, BASE + TEST.replace(os.sep, '/') + '#mapa')
    wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready", 180)
    pg.evaluate("()=>window.__game.camSet(2500,-7500,9000,0.2,60*Math.PI/180)")
    frames(pg, 20)
    pg.wait_for_timeout(5000)
    shot(pg, '%s_10_mapa_celek.png' % tag, 1500)
    pg.evaluate("()=>window.__game.camSet(1192,-10992,1200,0.3,50*Math.PI/180)")
    frames(pg, 10)
    pg.wait_for_timeout(5000)
    pg.evaluate("()=>{const A=window.__w2lm;const L=A.list.find(l=>l.st===2)||A.list[0];if(L)A.select({L:L});}")
    frames(pg, 4)
    shot(pg, '%s_11_mapa_info.png' % tag, 1500)
    check(pg.evaluate("()=>document.getElementById('w2info').className!=='hide'&&!!document.querySelector('#w2info .ins')"), '%s: Mapa Prahy: inspektor dominanty' % tag)
    check(pg.evaluate("()=>getComputedStyle(document.getElementById('w2bat')).display!=='none'&&document.getElementById('w2back').getBoundingClientRect().right<=innerWidth"), '%s: Mapa Prahy: lišta režimu se vejde' % tag)
    pg.keyboard.press('Escape')
    frames(pg, 3)
    check(pg.evaluate("()=>window.__w2.on&&document.getElementById('w2info').className==='hide'"), '%s: Esc zavře info a nechá mapu' % tag)
    if tag == 'd':
        pg.evaluate("()=>window.dispatchEvent(new KeyboardEvent('keydown',{code:'Backquote',bubbles:true}))")
        frames(pg, 10)
        try:
            shot(pg, 'd_12_mapa_ladeni.png', 1500)
        except Exception as e:
            print('  (snímek ladění se nepodařil: %s)' % str(e)[:60])
    ctx.close()


def nogl(b, tag, vp, touch):
    ctx, pg = newpage(b, vp, touch, BASE + TEST.replace(os.sep, '/'), init=smoke.NOGL2_JS)
    wait_js(pg, "document.getElementById('nogl2')", 60)
    try:
        shot(pg, '%s_13_nogl2.png' % tag, 300)
    except Exception as e:   # bez WebGL2 (getContext vrací null) někdy Chromium v kontejneru snímek nevyrobí
        print('  (snímek nogl2 se nepodařil: %s)' % str(e)[:60])
    check(pg.evaluate("()=>{const e=document.getElementById('nogl2'),b=e.querySelector('p').getBoundingClientRect();return b.right<=innerWidth&&b.left>=0&&getComputedStyle(e).position==='fixed'}"), '%s: nogl2 se vejde do okna' % tag)
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        for tag, vp, touch in VPS:
            if VPO and tag != VPO:
                continue
            if ONLY in ('', 'menu', 'bitva'):
                menu_and_battle(b, tag, vp, touch)
            if ONLY in ('', 'mapa'):
                mapa(b, tag, vp, touch)
            if ONLY in ('', 'nogl'):
                nogl(b, tag, vp, touch)
        b.close()
    check(not errs, 'bez chyb v konzoli (%s)' % errs[:3])
    return ok


if __name__ == '__main__':
    smoke.EXTRA += "camSet:camSet,get cam(){return cam},"
    smoke.build_test_copy()
    r = False
    try:
        r = run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('CELKEM:', 'OK' if r else 'SELHALO')
    sys.exit(0 if r else 1)
