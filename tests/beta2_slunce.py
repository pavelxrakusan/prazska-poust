"""Beta2 7b: skutečná poloha slunce, noc, výšková mlha (beta2/js/75-pocasi-ai.js, 32-svet.js). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_slunce.py

Kontroly: sunPosPraha (21. 6. poledne ~63°, 21. 12. poledne ~16,5°, půlnoc pod obzorem, azimut východ ráno / jih v poledne),
převod do světa (sever = −z stočený o 7,8°), stateHash rychlé bitvy se po změně data a mlhy nemění (vizuál), snímky
tests/out/slunce/: den, soumrak, noc, zima, mlha v údolí (Smíchov) bez mlhy / s mlhou, Mapa Prahy bez ladicích hodnot.
"""
import os, sys, json, math
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'slunce')
os.makedirs(OUT, exist_ok=True)
W, HH = 1280, 800
NORMAL_HASH = ['ab5c4303', 21]
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def page(url):
    ctx = B.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.goto(url)
    return ctx, pg


def skirmish(win):
    bt = {'win': win, 'ws': 'vlastni', 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    ctx, pg = page(BASE + TEST.replace(os.sep, '/') + '#boot=' + quote(json.dumps(bt, separators=(',', ':'))))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % smoke.SEED)
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    return ctx, pg


def shot(pg, name):
    frames(pg, 6)
    pg.screenshot(path=os.path.join(OUT, name), type='jpeg', quality=85)


def run():
    # a) matematika slunce
    print('a) sunPosPraha')
    ctx, pg = skirmish([1800, -9800, 2000])
    P = lambda d, t: pg.evaluate("([d,t])=>{const q=window.__wx2.pos(d,t);return [q.el*180/Math.PI,q.az*180/Math.PI]}", [d, t])
    el, az = P(172, .5)
    check(abs(el - 63.2) < 1.0 and abs(az - 180) < 6, '21. 6. poledne: výška %.1f° (čekám ~63), azimut %.0f° (jih)' % (el, az))
    el, az = P(355, .5)
    check(abs(el - 16.5) < 1.0 and abs(az - 180) < 6, '21. 12. poledne: výška %.1f° (čekám ~16,5)' % el)
    el, az = P(172, 0)
    check(el < -10, '21. 6. půlnoc: výška %.1f° pod obzorem' % el)
    azm, azv = P(172, .3)[1], P(172, .75)[1]
    check(60 < azm < 100, 'ráno slunce na východě (azimut %.0f°)' % azm)
    check(260 < azv < 310, 'večer slunce na západě (azimut %.0f°)' % azv)
    check(P(80, .75)[0] > 0, '20. 3. v 18 h je slunce ještě nad obzorem')
    check(P(80, 0.99)[0] < 0, '20. 3. krátce před půlnocí je slunce pod obzorem')
    d = pg.evaluate("()=>window.__wx2.dir(172,.5)")
    check(d[2] > 0 and d[1] > .85, 'směr ve světě v poledne: %s (jih = +z, slunce vysoko)' % [round(v, 2) for v in d])
    check(d[0] < 0, 'slunce je stočené o 7,8° k −x (sever je v S-JTSK stočený od −z), x = %.3f' % d[0])
    # b) stateHash se vizuálem nemění
    pg.evaluate("()=>{window.__wx2.doy(355);window.__wx2.tod(.02);window.__wx2.fog(190,1)}")
    frames(pg, 4)   # vizuální kód (envFrame, mlha) opravdu proběhne před hashem
    vz = pg.evaluate("()=>({sd:window.__wx2.simd()})")
    check(vz['sd']['on'] is False and vz['sd']['nk'] == 1, 'simulační stav prostředí v rychlé bitvě je vypnutý (nk = 1)')
    h = pg.evaluate("()=>{const g=window.__game;g.paused=true;g.step(1/30,30*60);return [g.stateHash(),g.ents.length]}")
    check(h == NORMAL_HASH, 'rychlá bitva se semínkem: stateHash beze změny po nastavení data, noci a mlhy (%s, %s entit)' % (h[0], h[1]))
    ctx.close()

    # f) hratelnost: noc a mlha snižují dohled (mise s date / fog), rychlá bitva beze změny
    print('f) dohled v noci a v mlze')
    ctx, pg = skirmish([1800, -9800, 2000])
    pg.evaluate("()=>{window.__wx2.doy(null);window.__wx2.tod(null);window.__wx2.fog(null)}")
    pos = pg.evaluate("()=>{const h=window.__game.ents.find(e=>!e.dead&&e.team===0&&e.type==='hq');return [h.x,h.z]}")
    MIS = """([x,z,extra])=>{const g=window.__game,P=window.__l2g(x,z);
      const d=Object.assign({id:'tn',n:'Test dohledu',start:{base:false,foe:false,cr:0,units:[['soldier',0,P[0],P[1],'a']]},
        obj:[{id:'o1',t:'survive',n:'Vydrž',T:99999}],trig:[],radio:{}},extra);
      const chk=g.misCheck(d);const r=g.misLoad(d);g.paused=true;g.step(1/30,3);
      return {chk:chk,load:r,n:g.visN(0),hash:g.stateHash(),sd:window.__wx2.simd()}}"""
    run = lambda extra: pg.evaluate(MIS, [pos[0], pos[1], extra])
    r0 = run({})
    check(r0['chk'] == [] and r0['load'] is True and r0['sd']['on'] is False and r0['sd']['nk'] == 1, 'mise bez date a fog: simulace prostředí vypnutá, nk = 1 (%s)' % r0['sd'])
    rd = run({'date': {'doy': 172, 'tod': .5}})
    check(rd['chk'] == [] and rd['sd']['dt'] and rd['sd']['nk'] == 1 and rd['n'] == r0['n'], 'poledne v červnu: dohled beze změny (%d buněk = %d), nk = %.3f' % (rd['n'], r0['n'], rd['sd']['nk']))
    rn = run({'date': {'doy': 172, 'tod': .02}})
    ratio = rn['n'] / max(1, r0['n'])
    check(.55 <= rn['sd']['nk'] <= .65 and .25 <= ratio <= .5, 'hluboká noc (tod 0,02): nk = %.3f, plocha dohledu %.2f× (čekám 0,36 = 0,6²)' % (rn['sd']['nk'], ratio))
    rn2 = run({'date': {'doy': 172, 'tod': .02}})
    check(rn2['hash'] == rn['hash'] and rn2['n'] == rn['n'], 'stejná mise se stejným datem dá stejný stateHash a dohled (%s)' % rn['hash'])
    check(rn['hash'] != r0['hash'], 'datum v misi je ve stateHash (%s ≠ %s)' % (rn['hash'], r0['hash']))
    rs = run({'date': {'doy': 172, 'tod': .30}})
    rt = run({'date': {'doy': 172, 'tod': .20}})   # 4:48 SEČ: začátek svítání
    check(rn['sd']['nk'] <= rt['sd']['nk'] <= rs['sd']['nk'] <= 1, 'soumrak plynule: nk %.3f (tod 0,02) ≤ %.3f (0,20) ≤ %.3f (0,30) ≤ 1' % (rn['sd']['nk'], rt['sd']['nk'], rs['sd']['nk']))
    rf = run({'fog': {'h': 1500, 'k': 1}})
    ratio = rf['n'] / max(1, r0['n'])
    check(rf['chk'] == [] and rf['sd']['fogK'] == 1 and .25 <= ratio <= .5, 'mlha nad celým terénem (k = 1): plocha dohledu %.2f× (čekám 0,36)' % ratio)
    frames(pg, 3)
    vf = pg.evaluate("()=>window.__wx2.simd().wf")
    check(vf == [1500, 1], 'vizuální WXFOG si bere mlhu ze stavu simulace: %s' % vf)
    rh = run({'fog': {'h': -100, 'k': 1}})
    check(rh['n'] == r0['n'], 'mlha pod terénem (h = −100 m) dohled nemění (%d = %d)' % (rh['n'], r0['n']))
    rh2 = run({'fog': {'h': 1500, 'k': .5}})
    check(rf['n'] < rh2['n'] < r0['n'], 'slabší mlha (k = 0,5) zkracuje dohled méně: %d < %d < %d' % (rf['n'], rh2['n'], r0['n']))
    bad = pg.evaluate("()=>{const g=window.__game;return [{date:{doy:400,tod:.5}},{date:{doy:5}},{date:5},{fog:{h:'a',k:1}},{fog:{h:100,k:2}}].map(x=>g.misCheck(Object.assign({id:'t',start:{},obj:[],trig:[]},x)).length)}")
    check(all(n > 0 for n in bad), 'misCheck odmítne neplatné date a fog (počty chyb %s)' % bad)
    ctx.close()
    # rychlá bitva: stateHash beze změny, prostředí simulace vypnuté
    ctx, pg = skirmish([1800, -9800, 2000])
    h = pg.evaluate("()=>{const g=window.__game;g.paused=true;g.step(1/30,30*60);return [g.stateHash(),g.ents.length,window.__wx2.simd().on]}")
    check(h[:2] == NORMAL_HASH and h[2] is False, 'rychlá bitva: stateHash %s beze změny, prostředí simulace vypnuté' % h[:2])
    ctx.close()

    # c) snímky bitvy: stejná kamera, nový vzorec a starý (legacy = vzorec před 7b) pro srovnání
    print('c) snímky bitvy')
    ctx, pg = skirmish([1800, -9800, 2000])
    u = pg.evaluate("()=>{const e=window.__game.ents.filter(e=>e.team===0&&!e.b&&!e.dead);let x=0,z=0;e.forEach(q=>{x+=q.x;z+=q.z});return [x/e.length,z/e.length,e.length]}")
    print('  jednotky hráče:', u)
    cams = {'reka': [1800, -9800, 260, -0.4, 0.62], 'jednotky': [u[0], u[1], 120, -0.4, 0.75]}
    shots = {'den': (172, .30, 0), 'den_stary': (172, .30, 1), 'soumrak': (172, .84, 0), 'noc': (172, .04, 0), 'zima_poledne': (355, .5, 0), 'zima_noc': (355, .0, 0)}
    for cn, cam in cams.items():
        pg.evaluate("c=>window.__game.camSet(...c)", cam)
        for name, (doy, tod, leg) in shots.items():
            if cn == 'jednotky' and name in ('zima_poledne', 'zima_noc'):
                continue
            pg.evaluate("([d,t,l])=>{window.__wx2.doy(d);window.__wx2.tod(t);window.__wx2.legacy(!!l)}", [doy, tod, leg])
            frames(pg, 12)
            shot(pg, '%s_%s.jpg' % (name, cn))
            print('  ', cn, name, doy, tod, leg)
    pg.evaluate("()=>window.__wx2.legacy(false)")
    ctx.close()

    # d) mlha v údolí (Smíchov)
    print('d) mlha v údolí')
    ctx, pg = skirmish([1800, -9800, 2000])
    pg.evaluate("()=>{window.__game.camSet(1800,-9800,500,-0.4,0.55);window.__wx2.doy(172);window.__wx2.tod(.28)}")
    shot(pg, 'udoli_bez_mlhy.jpg')
    pg.evaluate("()=>window.__wx2.fog(200,0.95)")
    shot(pg, 'udoli_mlha.jpg')
    pg.evaluate("()=>{window.__game.camSet(1800,-9800,2200,-0.4,0.9)}")
    shot(pg, 'udoli_mlha_shora.jpg')
    ctx.close()

    # e) Mapa Prahy beze změny
    print('e) Mapa Prahy')
    ctx, pg = page(BASE + TEST.replace(os.sep, '/') + '#mapa')
    try:
        wait_js(pg, "document.body.classList.contains('w2on')", 300)
    except Exception:
        pass
    pg.wait_for_timeout(15000)
    shot(pg, 'mapa_praha.jpg')
    ctx.close()


B = None


def main():
    global B
    smoke.EXTRA += "camSet:camSet,visN:function(t){var V=VISS[t],c=0;for(var i=0;i<V.length;i++)c+=V[i];return c;},"
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            B = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            run()
            B.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
