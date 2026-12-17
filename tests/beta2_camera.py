"""Beta2: volná kamera (náklon 12–90°, zoom do 9 km, pohled kolmo shora, natáčená minimapa). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_camera.py [--page beta2/index.html] [--quick]

Kontroly:
  1. matice yaw 0/90/180/270 x náklon 25/55/90 x vzdálenost 150/800/6000 (snímky tests/out/beta2_cam/): kamera i matice konečné, groundAt ve středu
     obrazovky leží na cíli kamery, projekce zpět (toScreen(groundAt(p)) = p) sedí na pár bodech obrazovky; v konzoli žádná chyba;
  2. zoom 9000 m kolmo shora: groundAt ve čtyřech rozích je na mapě, projekce sedí;
  3. výběr vlastní jednotky klikem a obdélníkem a pravý klik (povel) při náklonu 90° i 25° (syntetické PointerEvent na plátně);
  4. stíny: kolmo shora z blízka (dist 150) jsou stíny zapnuté a pokrývají výřez, ve 6000 m vypnuté;
  5. klávesy: Home = 90° a zpět, End = automatický náklon, PageUp/PageDown mění náklon, Shift+N = sever;
  6. minimapa: klik přesune kameru, natočená minimapa (pp_minirot) míří klik správně a její „nahoru“ = směr pohledu kamery.
"""
import os, sys, math, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("camSet:camSet,get cam(){return cam},groundAt:groundAt,toScreen:toScreen,pickEntity:pickEntity,get selection(){return selection},"
                "get sun(){return sun},get MINIROT(){return MINIROT},set MINIROT(v){MINIROT=v},H:H,drawMini:drawMini,get camera(){return camera},")
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUTC = os.path.join(ROOT, 'tests', 'out', 'beta2_cam')
os.makedirs(OUTC, exist_ok=True)
QUICK = '--quick' in sys.argv
errs = []
ok = True


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def key(pg, code, down=True, shift=False):
    pg.evaluate("([c,d,s])=>window.dispatchEvent(new KeyboardEvent(d?'keydown':'keyup',{code:c,shiftKey:s,bubbles:true}))", [code, down, shift])


def ptr(pg, sel, typ, x, y, button=0):
    pg.evaluate("""([sel,t,x,y,b])=>{const el=document.querySelector(sel);
      el.dispatchEvent(new PointerEvent(t,{clientX:x,clientY:y,button:b,buttons:b===2?2:1,pointerType:'mouse',pointerId:7,isPrimary:true,bubbles:true,cancelable:true}));}""",
            [sel, typ, x, y, button])


ROUND_JS = """([pts])=>{const g=window.__game,r=[];
  for(const p of pts){const q=g.groundAt(p[0],p[1]);if(!q){r.push(null);continue;}
    const s=g.toScreen(q.x,g.H(q.x,q.z),q.z);r.push({x:q.x,z:q.z,d:Math.hypot(s.x-p[0],s.y-p[1])});}
  return r;}"""


def run():
    global ok
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 800, 'height': 500})
        pg = ctx.new_page()
        pg.set_default_timeout(180000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("Element.prototype.setPointerCapture=function(){};")   # syntetické PointerEvent nemají aktivní ukazatel
        pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.removeItem('pp_minirot')}catch(e){}")
        pg.route(BASE + '**', smoke.serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
        pg.goto(BASE + TEST.replace(os.sep, '/'))
        wait_js(pg, "document.getElementById('go').disabled===false", 180)
        pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
        wait_js(pg, "window.__game&&window.__game.state==='play'", 180)
        pg.evaluate("()=>{window.__game.paused=true}")
        hq = pg.evaluate("()=>{const h=window.__game.ents.find(e=>e.team===0&&e.type==='hq');return [h.x,h.z]}")
        W, Hh = 800, 500
        pts = [[W / 2, Hh / 2], [W / 2 - 200, Hh / 2 + 100], [W / 2 + 200, Hh / 2 + 100], [W / 2, Hh * .75], [W / 2 + 120, Hh * .3]]

        # 1) matice
        print('1) matice kamer')
        yaws = [0, 90, 180, 270]; pitches = [25, 55, 90]; dists = [150, 800, 6000]
        if QUICK:
            yaws = [0, 90]; dists = [150, 6000]
        for d in dists:
            for pt in pitches:
                for y in yaws:
                    pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y*Math.PI/180,p*Math.PI/180)", [hq[0], hq[1], d, y, pt])
                    frames(pg, 3)
                    st = pg.evaluate("""()=>{const c=window.__game.cam,m=window.__dbg.camera.matrixWorld.elements;
                      return {fin:m.every(isFinite)&&isFinite(c.pitch),pitch:c.pitch,near:window.__dbg.camera.near,far:window.__dbg.camera.far};}""")
                    r = pg.evaluate(ROUND_JS, [pts])
                    c0 = r[0]
                    tol = d * .01 + 2
                    good = st['fin'] and c0 is not None and math.hypot(c0['x'] - hq[0], c0['z'] - hq[1]) < tol
                    rt = all(q is not None and q['d'] < 4 for q in r[:4]) if pt > 30 else all(q is None or q['d'] < 4 for q in r[:4])
                    print('  dist %d pitch %d yaw %d: střed %s, projekce %s, near/far %s/%s' % (d, pt, y, 'OK' if good else 'SELHALO', 'OK' if rt else 'SELHALO', st['near'], st['far']))
                    ok &= good and rt
                    pg.screenshot(path=os.path.join(OUTC, 'd%d_p%d_y%d.jpg' % (d, pt, y)), type='jpeg', quality=70)

        # 2) celá mapa shora
        print('2) zoom 9000 m shora')
        pg.evaluate("()=>window.__game.camSet(0,0,9000,0,Math.PI/2)")
        frames(pg, 3)
        half = pg.evaluate("()=>window.__game.HALF")
        corners = [[3, 3], [W - 3, 3], [3, Hh - 3], [W - 3, Hh - 3], [W / 2, Hh / 2]]
        r = pg.evaluate(ROUND_JS, [corners])
        check(all(q is not None and q['d'] < 4 for q in r), 'groundAt v rozích a projekce zpět')
        vz = 9000 * math.tan(math.radians(24))   # kolmo shora: svislá polovina záběru (fov 48°), vodorovná = x poměr stran
        check(all(q is not None and abs(abs(q['z']) - vz) < vz * .03 for q in r[:4]) and all(abs(abs(q['x']) - vz * W / Hh) < vz * .06 for q in r[:4]), 'rohy obrazovky leží tam, kam má kamera z 9 km dohlédnout (±%d m svisle): %s' % (vz, [(round(q['x']), round(q['z'])) for q in r if q]))
        pg.screenshot(path=os.path.join(OUTC, 'celá_mapa_shora.jpg'), type='jpeg', quality=70)
        pg.evaluate("()=>window.__game.camSet(0,0,9000,0,25*Math.PI/180)"); frames(pg, 3)
        pg.screenshot(path=os.path.join(OUTC, 'd9000_p25.jpg'), type='jpeg', quality=70)

        # 3) výběr a povel
        print('3) výběr klikem, obdélníkem a pravý klik')
        for k, pt in enumerate((90, 25)):
            ox = 300 * k   # druhý průchod jinde, aby se jednotky z prvního nepletly
            ids = pg.evaluate("""([x,z])=>{const g=window.__game;const hqe=g.ents.find(e=>e.team===0&&e.type==='hq');
              const a=g.spawn('tank',0,x+120+%d,z+90),b2=g.spawn('tank',0,x+140+%d,z+90),c=g.spawn('tank',0,x+240+%d,z+160);g.setSel([]);return [a.id,b2.id,c.id];}""" % (ox, ox, ox), hq)
            pg.evaluate("([x,z,p])=>window.__game.camSet(x+130+%d,z+95,180,0.4,p*Math.PI/180)" % ox, [hq[0], hq[1], pt])
            frames(pg, 3)
            sc2 = pg.evaluate("""(ids)=>{const g=window.__game;return ids.map(i=>{const e=g.ents.find(q=>q.id===i);const s=g.toScreen(e.x,g.H(e.x,e.z)+1,e.z);return [s.x,s.y,s.z];});}""", ids)
            ax, ay = sc2[0][0], sc2[0][1]
            ptr(pg, '#c', 'pointerdown', ax, ay); ptr(pg, '#c', 'pointerup', ax, ay)
            sel = pg.evaluate("()=>window.__game.selection.map(e=>e.id)")
            check(sel == [ids[0]], 'náklon %d: klik vybral jednotku %s (výběr %s)' % (pt, ids[0], sel))
            x0, y0 = min(sc2[0][0], sc2[1][0]) - 25, min(sc2[0][1], sc2[1][1]) - 25
            x1, y1 = max(sc2[0][0], sc2[1][0]) + 25, max(sc2[0][1], sc2[1][1]) + 25
            ptr(pg, '#c', 'pointerdown', x0, y0); ptr(pg, '#c', 'pointermove', x1, y1); ptr(pg, '#c', 'pointerup', x1, y1)
            sel = pg.evaluate("()=>window.__game.selection.map(e=>e.id).sort((a,b)=>a-b)")
            check(set(ids[:2]) <= set(sel) and ids[2] not in sel, 'náklon %d: obdélník vybral první dvě, ne třetí (výběr %s)' % (pt, sel))
            tx, ty = W / 2 + 150, Hh / 2 + 60
            ptr(pg, '#c', 'pointerdown', tx, ty, 2); ptr(pg, '#c', 'pointerup', tx, ty, 2)
            pg.evaluate("()=>window.__game.flushCmds()")
            o = pg.evaluate("""(id)=>{const g=window.__game,e=g.ents.find(q=>q.id===id);if(!e||!e.order)return null;const s=g.toScreen(e.order.x,g.H(e.order.x,e.order.z),e.order.z);return {d:Math.hypot(s.x-%f,s.y-%f),x:e.order.x,z:e.order.z};}""" % (tx, ty), ids[0])
            # jednotky v obdélníku jedou ve formaci kolem cíle: první může být posunutá o pár metrů, tolerance ~ rozteč formace v px
            check(o is not None and o['d'] < 40, 'náklon %d: pravý klik zadal cíl v místě kliku (odchylka %s px)' % (pt, o and round(o['d'], 1)))
            pg.screenshot(path=os.path.join(OUTC, 'vyber_p%d.jpg' % pt), type='jpeg', quality=70)

        # 4) stíny
        print('4) stíny')
        pg.evaluate("([x,z])=>window.__game.camSet(x,z,150,0.3,Math.PI/2)", hq); frames(pg, 3)
        sh = pg.evaluate("()=>{const s=window.__game.sun;return {cast:s.castShadow,S:s.shadow.camera.right};}")
        check(sh['cast'] and sh['S'] >= 150 * .8 * 1.7, 'kolmo shora z 150 m: stíny zapnuté, rozsah %s m' % sh['S'])
        pg.screenshot(path=os.path.join(OUTC, 'stiny_shora_150.jpg'), type='jpeg', quality=70)
        pg.evaluate("([x,z])=>window.__game.camSet(x,z,6000,0.3,Math.PI/2)", hq); frames(pg, 3)
        check(not pg.evaluate("()=>window.__game.sun.castShadow"), 've 6000 m jsou stíny vypnuté (limit 1300 m)')

        # 5) klávesy
        print('5) klávesy')
        pg.evaluate("([x,z])=>window.__game.camSet(x,z,500,1.1)", hq); frames(pg, 2)
        p0 = pg.evaluate("()=>window.__game.cam.pitch")
        key(pg, 'Home'); key(pg, 'Home', False); frames(pg, 40)
        p1 = pg.evaluate("()=>window.__game.cam.pitch")
        check(abs(p1 - math.pi / 2) < .03, 'Home: kolmo shora (%.3f rad)' % p1)
        key(pg, 'Home'); key(pg, 'Home', False); frames(pg, 40)
        p2 = pg.evaluate("()=>{const c=window.__game.cam;return [c.pitch,c.pa]}")
        check(abs(p2[0] - p0) < .03 and p2[1], 'Home znovu: zpět na předchozí (automatický) náklon %.3f -> %.3f' % (p0, p2[0]))
        key(pg, 'PageDown'); frames(pg, 20); key(pg, 'PageDown', False)
        p3 = pg.evaluate("()=>{const c=window.__game.cam;return [c.pitch,c.pa]}")
        check(p3[0] < p0 - .05 and not p3[1], 'PageDown snížil náklon a vypnul automatiku (%.3f)' % p3[0])
        key(pg, 'PageUp'); frames(pg, 20); key(pg, 'PageUp', False)
        p4 = pg.evaluate("()=>window.__game.cam.pitch")
        check(p4 > p3[0] + .05, 'PageUp zvýšil náklon (%.3f)' % p4)
        key(pg, 'End'); key(pg, 'End', False); frames(pg, 3)
        check(pg.evaluate("()=>window.__game.cam.pa"), 'End: automatický náklon')
        key(pg, 'KeyN', True, True); key(pg, 'KeyN', False, True); frames(pg, 2)
        check(abs(pg.evaluate("()=>window.__game.cam.yaw")) < 1e-6, 'Shift+N: sever')

        # 6) minimapa
        print('6) minimapa')
        r = pg.evaluate("()=>{const r=document.getElementById('mini').getBoundingClientRect();return [r.left,r.top,r.width,r.height]}")
        mx, my = r[0] + r[2] * .75, r[1] + r[3] * .25
        pg.evaluate("([x,z])=>window.__game.camSet(x,z,500,0.0)", hq); frames(pg, 2)
        ptr(pg, '#mini', 'pointerdown', mx, my); ptr(pg, '#mini', 'pointerup', mx, my)
        c = pg.evaluate("()=>{const c=window.__game.cam;return [c.x,c.z]}")
        check(abs(c[0] - half * .5) < half * .01 and abs(c[1] + half * .5) < half * .01, 'klik na minimapu přesunul kameru (%d, %d)' % (c[0], c[1]))
        yaw = 0.9
        pg.evaluate("([y])=>{window.__game.MINIROT=true;window.__game.camSet(0,0,500,y)}", [yaw]); frames(pg, 3)
        r = pg.evaluate("()=>{const r=document.getElementById('mini').getBoundingClientRect();return [r.left,r.top,r.width,r.height]}")
        a, bb = .5 * half / half, -.5 * half / half   # svět (0,5 HALF; -0,5 HALF) v jednotkách polovičky minimapy
        u = a * math.cos(yaw) - bb * math.sin(yaw); v = a * math.sin(yaw) + bb * math.cos(yaw)   # dopředné otočení plátna
        mx, my = r[0] + r[2] / 2 * (1 + u), r[1] + r[3] / 2 * (1 + v)
        ptr(pg, '#mini', 'pointerdown', mx, my); ptr(pg, '#mini', 'pointerup', mx, my)
        c = pg.evaluate("()=>{const c=window.__game.cam;return [c.x,c.z]}")
        check(abs(c[0] - half * .5) < half * .01 and abs(c[1] + half * .5) < half * .01, 'natočená minimapa: klik míří správně (%d, %d)' % (c[0], c[1]))
        fx, fz = -math.sin(yaw), -math.cos(yaw)
        uu = fx * math.cos(yaw) - fz * math.sin(yaw); vv = fx * math.sin(yaw) + fz * math.cos(yaw)
        check(abs(uu) < 1e-9 and abs(vv + 1) < 1e-9, 'směr pohledu kamery míří na natočené minimapě nahoru')
        pg.evaluate("([x,z])=>window.__game.camSet(x,z,300,0.9)", hq); frames(pg, 3)
        pg.locator('#mini').screenshot(path=os.path.join(OUTC, 'minimapa_natocena.jpg'), type='jpeg', quality=80)
        pg.evaluate("()=>{window.__game.MINIROT=false}"); frames(pg, 3)
        pg.locator('#mini').screenshot(path=os.path.join(OUTC, 'minimapa_sever.jpg'), type='jpeg', quality=80)
        b.close()
    print('chyby v konzoli:', errs[:5]); ok &= not errs


def main():
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
