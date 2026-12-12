"""Beta: pěchota z dálky z předpečených snímků animace (VAT). Jen beta/index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/vat_beta.py

Kontroly (vojáci soldier a rocket, kvalita high):
  1. data VAT (window.__vatCheck): žádné NaN; snímky klipů se liší (Walk, Run, Death: první a poslední snímek se posunou o > 5 cm),
     postava má výšku > 1 m a snímek 0 klipu Idle_Gun sedí s CPU skinningem šablony (SkinnedMesh.applyBoneTransform × host.matrixWorld)
     na < 2 cm. To hlídá chybu, kdy se při pečení nepřepočítaly matice kostí (všechny snímky = bind póza / nesmysl) i chybnou
     práci s bindMatrix / bindMatrixInverse;
  2. snímek: stejní vojáci vykreslení skinned (window.__vatDist=0) a z VAT (=1) mají nenulový obrys a podobnou plochu (poměr 0,6–1,6);
     z dálky (kamera 160 m, výchozí vzdálenost VAT) jsou instance VAT vidět. Snímky tests/out/beta/vatt_*.png.
"""
import io, os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += 'get VISS(){return VISS},get EXPS(){return EXPS},'
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops

errs = []
BOX = (220, 130, 420, 270)   # výřez kolem vojáků uprostřed záběru z dálky (mimo něj se vzdálené prvky mapy v SwiftShaderu občas liší)


def on_console(m):
    if m.type == 'error':
        errs.append('console.error: ' + m.text)
    elif m.type == 'warning' and 'THREE.' in m.text:
        errs.append('console.warning: ' + m.text)


def shot(pg, name):
    b = pg.screenshot()
    with open(os.path.join(OUT, 'vatt_%s.png' % name), 'wb') as f:
        f.write(b)
    return Image.open(io.BytesIO(b)).convert('RGB')


def cover(img, base, box=None):
    """Počet pixelů, které se proti prázdné scéně liší o víc než 40 (součet kanálů); box = jen výřez (x0, y0, x1, y1)."""
    d = ImageChops.difference(img, base)
    if box:
        d = d.crop(box)
    return sum(1 for p in (d.get_flattened_data() if hasattr(d, "get_flattened_data") else d.getdata()) if p[0] + p[1] + p[2] > 40)


def frames(pg, n=12):
    """Počká na n vykreslených snímků (počítadlo v hl()); pevný čas při zátěži nestačí, snímek v SwiftShaderu trvá i sekundy."""
    f0 = pg.evaluate("()=>window.__vf|0")
    wait_js(pg, "(window.__vf|0)>=%d" % (f0 + n), 180)


def settled(pg, name, box, tries=30):
    """Snímá, dokud se dva snímky po sobě neshodují (kamera dojela); vrací poslední snímek a zbylý šum."""
    prev = shot(pg, name)
    noise = 10 ** 9
    for _ in range(tries):
        frames(pg, 8)
        cur = shot(pg, name)
        noise = cover(cur, prev, box)
        if noise < 20:
            return cur, noise
        prev = cur
    return prev, noise


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 640, 'height': 400})
        pg = ctx.new_page()
        pg.set_default_timeout(180000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
        pg.route(BASE + '**', serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', on_console)
        pg.goto(BASE + TEST.replace(os.sep, '/'))
        wait_js(pg, "document.getElementById('go').disabled===false", 240)
        click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go'); pg.wait_for_timeout(2500)
        pg.evaluate("()=>{window.__game.paused=true}")
        wait_js(pg, "Object.values(window.__unitGlb).every(v=>v!=='loading')", 240)

        # 1) data
        for t in ('soldier', 'rocket'):
            r = pg.evaluate("(t)=>window.__vatCheck(t)", t)
            print('VAT %s:' % t, r)
            good = bool(r) and r['bad'] == 0 and r['err'] < 0.02 and r['ext'] > 1.0 and all(r['cl'].get(k, 0) > 0.05 for k in ('Walk', 'Run', 'Death'))
            print('  data %s: %s' % (t, 'OK' if good else 'CHYBA'))
            ok &= good

        # 2) snímky: rovná plocha, 8 vojáků, vše ostatní skryté
        pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")
        pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),sc=window.__dbg.scene,T=__THREE;const B={x:hq.x+300,z:hq.z+300};window.__vb=B;
          g.EXPS.forEach(v=>v.fill(1));g.VISS.forEach(v=>v.fill(1));
          const gr=new T.Mesh(new T.PlaneGeometry(600,600),new T.MeshBasicMaterial({color:0x7a8a9a}));gr.rotation.x=-Math.PI/2;gr.position.set(B.x,g.H(B.x,B.z)-.02,B.z);sc.add(gr);
          const ids=[],objs=[gr];for(let i=0;i<8;i++){const t=i%2?'rocket':'soldier',tm=i<4?0:1;const e=g.spawn(t,tm,B.x+(i%4-1.5)*2.4,B.z+(tm?1.6:-1.6));e.face=2.9;e.mesh.rotation.y=2.9;e.ix0=undefined;ids.push(e.id);objs.push(e.mesh);}
          window.__vobjs=objs;window.__vids=ids;
          window.__vhide=()=>sc.children.forEach(c=>{if(!c.isLight&&!objs.includes(c)&&!(c.isInstancedMesh&&c.userData.b&&c.userData.b.m===c)&&!c.isCamera)c.visible=false;});
          const hl=()=>{window.__vhide();window.__vf=(window.__vf|0)+1;requestAnimationFrame(hl);};hl();   // prostředí přidává dlaždice za běhu: skrývat každý snímek
          window.__vsc=s=>ids.forEach(id=>{const e=g.ents.find(x=>x.id===id);if(e)e.mesh.scale.setScalar(s);});
          g.cam.x=B.x;g.cam.z=B.z;g.cam.dist=30;g.time=300;g.step(0.01,1);window.__vhide();}""")
        res = {}
        for nm, v, sc in (('base', 1, 0), ('skin', 0, 1), ('vat', 1, 1)):
            pg.evaluate("([v,s])=>{window.__vatDist=v;window.__vsc(s);window.__vhide()}", [v, sc])
            frames(pg)
            res[nm] = shot(pg, nm)
            print(nm, pg.evaluate("()=>window.__ui()"))
        cs, cv = cover(res['skin'], res['base']), cover(res['vat'], res['base'])
        ratio = cv / cs if cs else 0
        good = cs > 200 and cv > 200 and 0.6 <= ratio <= 1.6
        print('obrys: skinned %d px, VAT %d px, poměr %.2f: %s' % (cs, cv, ratio, 'OK' if good else 'CHYBA'))
        ok &= good

        # z dálky: výchozí vzdálenost VAT, kamera 160 m
        pg.evaluate("()=>{window.__vatDist=undefined;window.__vsc(0);window.__game.cam.dist=160;window.__vhide()}")
        fb, noise = settled(pg, 'far_base', BOX)   # kamera k nové vzdálenosti dojíždí plynule: snímat, dokud se dva prázdné snímky po sobě neshodují
        pg.evaluate("()=>{window.__vsc(1);window.__vhide()}")
        frames(pg)
        ff = shot(pg, 'far')
        u = pg.evaluate("()=>window.__ui()")
        cf = cover(ff, fb, BOX)
        good = u['vat'] >= 8 and noise < 20 and cf > noise + 20
        print('z dálky: %s, obrys %d px (šum %d px): %s' % (u, cf, noise, 'OK' if good else 'CHYBA'))
        ok &= good
        b.close()
    if errs:
        print('chyby v konzoli:', errs[:5])
        ok = False
    print('VAT beta:', 'OK' if ok else 'SELHALO')
    return ok


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        ok = run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    sys.exit(0 if ok else 1)
