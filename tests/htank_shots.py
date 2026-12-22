"""Beta: těžký tank z vlastního modelu tank_v2 (assets/models/tank_v2/tank_v2.glb). Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/htank_shots.py

Snímky tests/out/htank/: zblízka a z výšky RTS kamery, den a noc, oba týmy, výstřel s otočenou věží (záblesk z ústí hlavně).
Výkon: 50 htanků (25 + 25) před kamerou, draw cally a trojúhelníky na snímek s novým modelem (tank_v2) a se zálohou (units2/htank.glb, 404 na tank_v2).
Kontroly: src = tank_v2, tank má věž `head` a instancované proxy, bez console.error.
"""
import os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click
from playwright.sync_api import sync_playwright

HT = os.path.join(os.path.dirname(OUT), 'htank')
os.makedirs(HT, exist_ok=True)
errs = []


def page(ctx, route_fn):
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script(smoke.GL_COUNTER_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', route_fn)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go'); pg.wait_for_timeout(2500)
    wait_js(pg, "Object.values(window.__unitGlb).every(v=>v!=='loading')", 120)
    return pg


def hide_ui(pg):
    pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")


def setup(pg, n):
    """n htanků v řadách před základnou týmu 0 (první polovina tým 0, druhá tým 1), kamera nad nimi. Vrací id."""
    return pg.evaluate("""([n])=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
      const bx=hq.x+60,bz=hq.z+60,ids=[];
      for(let i=0;i<n;i++){const tm=i%2,c=Math.floor(i/2),x=bx+(c%10)*16-72,z=bz+Math.floor(c/10)*16+(tm?8:0);
        const u=g.spawn('htank',tm,x,z);u.hp=u.maxhp=1e9;u.mesh.rotation.y=u.face=.6+tm*.5;ids.push(u.id);}
      window.__bx=bx;window.__bz=bz;return ids;}""", [n])


def cam(pg, dist, tod, yaw=0, dx=0, dz=0):
    pg.evaluate("""([d,t,yaw,dx,dz])=>{const g=window.__game;g.paused=true;window.__wx2.tod(t);g.cam.x=window.__bx+dx;g.cam.z=window.__bz+dz;g.cam.dist=d;g.cam.yaw=yaw;g.step(0.05,3);}""", [dist, tod, yaw, dx, dz])
    pg.wait_for_timeout(1200)


def perf(pg):
    r = pg.evaluate(smoke.FRAME_SAMPLES_JS.replace('async ()=>', 'async ()=>') )
    s = r['samples']
    ui = pg.evaluate('()=>window.__ui()')
    return {'calls': min(x['calls'] for x in s), 'tris': min(x['tris'] for x in s), 'ht': r['types'].get('htank', 0), 'buckets': ui['buckets'], 'inst': ui['inst']}


def run():
    ok = True
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})

        def nf(route):
            if route.request.url.endswith('/tank_v2/tank_v2.glb'):
                return route.fulfill(status=404, body='not found')
            return serve(route)

        for name, fn in (('nový', serve), ('záloha', nf)):
            pg = page(ctx, fn)
            hide_ui(pg)
            src = pg.evaluate("()=>window.__unitGlbSrc.htank")
            print(name, 'src htank:', src, pg.evaluate("()=>window.__ugInfo('htank')"))
            ok &= src == ('tank_v2' if fn is serve else 'units2')
            setup(pg, 50)
            cam(pg, 140, .5)
            res[name] = perf(pg)
            print(name, '50 htanků, výkon:', res[name])
            if fn is serve:
                u = pg.evaluate("""()=>{const g=window.__game,e=g.ents.find(x=>x.type==='htank');return {glb:!!e.mesh.userData.glb,head:!!e.mesh.userData.head,ui:!!e.mesh.userData.ui};}""")
                print('htank mesh:', u); ok &= u['glb'] and u['head'] and u['ui']
                # snímky: staticky na rovné zemi bez ostatních objektů (jako units_shots), modely přes __ugModel jako při spawnu (měřítko 1,22)
                pg.evaluate("""()=>{const g=window.__game,sc=window.__dbg.scene,T=window.__THREE,B={x:window.__bx+300,z:window.__bz+300},objs=[];
                  const gr=new T.Mesh(new T.PlaneGeometry(500,500),new T.MeshStandardMaterial({color:0x9a8a6a,roughness:1}));gr.rotation.x=-Math.PI/2;gr.position.set(B.x,g.H(B.x,B.z)-.02,B.z);gr.receiveShadow=true;sc.add(gr);
                  const mk=(tm,x,z,ry,hy)=>{const m=window.__ugModel('htank',tm);m.scale.setScalar(1.22);m.position.set(x,g.H(B.x,B.z),z);m.rotation.y=ry;if(m.userData.head)m.userData.head.rotation.y=hy;sc.add(m);objs.push(m);return m;};
                  for(let i=0;i<6;i++)for(let tm=0;tm<2;tm++)mk(tm,B.x+(i-2.5)*12,B.z+tm*16,.5+tm*.4,.3*i-.5);
                  const one=mk(0,B.x+90,B.z,.9,.7);const sp=new T.Mesh(new T.SphereGeometry(.45,12,8),new T.MeshBasicMaterial({color:0xff00ff}));   // značka = místo, odkud vychází záblesk a čára výstřelu (muzzleOf v 60-simulace)
                  const fu={type:'htank',mesh:one,x:B.x+90,z:B.z,team:0},mz=window.muzzleOf(fu);sp.position.set(mz[0],one.position.y+(mz[1]-window.eH(fu)),mz[2]);sc.add(sp);objs.push(sp);
                  one.updateMatrixWorld(true);const U=window.UGT.htank,w=one.userData.head.localToWorld(new T.Vector3(U.muz[0]-U.piv[0],U.muz[1]-U.piv[1],U.muz[2]-U.piv[2]));   // špička hlavně přímo z hierarchie modelu
                  window.__muzErr=Math.hypot(w.x-mz[0],(w.y-one.position.y)-(mz[1]-window.eH(fu)),w.z-mz[2]);   // výška relativně k zemi (eH entity vs. y modelu)
                  window.__B=B;window.__keep=[gr].concat(objs);
                  sc.children.forEach(c=>{if(!c.isLight&&!window.__keep.includes(c)&&!c.isCamera)c.visible=false;});}""")
                for tod, nm in ((.5, 'den'), (.02, 'noc')):
                    for dist, nn, bx in ((110, 'rts', 0), (42, 'blizko', 0)):
                        pg.evaluate("""([d,t,nm])=>{const g=window.__game,B=window.__B;g.paused=true;window.__wx2.tod(t);g.cam.x=B.x;g.cam.z=B.z+8;g.cam.dist=d;g.cam.yaw=0;g.step(0.05,80);window.__dbg.scene.children.forEach(c=>{if(!c.isLight&&!window.__keep.includes(c)&&!c.isCamera)c.visible=false;});}""", [dist, tod, nm])
                        pg.wait_for_timeout(1000); pg.screenshot(path=os.path.join(HT, 'htank_%s_%s.png' % (nn, nm)))
                me = pg.evaluate("()=>window.__muzErr")
                print('ústí hlavně: odchylka muzzleOf od špičky hlavně v hierarchii modelu (m):', me)
                ok &= me < .05
                # ústí hlavně: značka (magenta) na místě záblesku musí ležet na konci hlavně druhého tanku zleva (věž otočena o 0,7 rad)
                pg.evaluate("""()=>{const g=window.__game,B=window.__B;g.paused=true;window.__wx2.tod(.5);g.cam.x=B.x+90+3;g.cam.z=B.z+3;g.cam.dist=24;g.cam.yaw=0;g.step(0.05,80);window.__dbg.scene.children.forEach(c=>{if(!c.isLight&&!window.__keep.includes(c)&&!c.isCamera)c.visible=false;});}""")
                pg.wait_for_timeout(1000); pg.screenshot(path=os.path.join(HT, 'htank_usti_znacka.png'))
            pg.close()
        b.close()
    n, o = res['nový'], res['záloha']
    print('PŘED (units2/htank): calls %d, tris %d | PO (tank_v2): calls %d, tris %d, ht %d' % (o['calls'], o['tris'], n['calls'], n['tris'], n['ht']))
    ok &= n['buckets'] == o['buckets'] and n['inst'] == o['inst']   # tentýž počet instancovaných skupin = stejný počet draw callů vozidel; celkové calls kolísají mezi běhy o desítky (stromy, efekty)
    ok &= n['calls'] <= o['calls'] + 40   # šum mezi běhy je ±25 draw callů (stromy, efekty, vraky); model má stejné skupiny b+h, tj. stejný počet draw callů na tým
    if errs:
        print('CHYBY:'); [print(' ', e) for e in errs]
    print('htank_shots:', 'OK' if ok and not errs else 'SELHALO')
    return ok and not errs


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        good = run()
    finally:
        try:
            os.remove(os.path.join(ROOT, TEST))
        except OSError:
            pass
    sys.exit(0 if good else 1)
