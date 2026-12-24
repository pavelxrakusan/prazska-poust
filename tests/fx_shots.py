"""Beta: sekvence snímků efektů boje (výbuch malý/velký, vrak, výstřel tanku, zřícení budovy). Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/fx_shots.py [--q mid|high|low] [--only boom_big,wreck,...]

Výstup: tests/out/fx/<scéna>_<čas>.png. Nic nehodnotí, selže jen na chybě v konzoli. Efekty se posouvají přímo (`fxStep` = updateFx + zřícení + vraky),
simulace je pozastavená, takže snímky jsou deterministické (Math.random na semínku).
"""
import os, sys
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, serve, wait_js, click
from playwright.sync_api import sync_playwright

smoke.EXTRA += ("fxBoom:boom,fxFlash:flash,fxMakeWreck:makeWreck,fxDestroy:destroyOSM,"
                "fxStep:function(dt){updateFx(dt);updateCollapse(dt);flushBuildings();wrecksUpdate(dt);var b=window.__fxBurn;if(b){b.a+=dt;while(b.a>.07){b.a-=.07;b.n++;if(b.n%2===0)fireLick(b.x+(Math.random()-.5)*3,H(b.x,b.z)+1.6,b.z+(Math.random()-.5)*3,.9);if(b.n%4===0)puff(b.x+(Math.random()-.5)*3,H(b.x,b.z)+2,b.z+(Math.random()-.5)*3,0x2c2927,1.1,1.8,5);}}},fxWx:function(r){WX.rt=r;WX.r=r;},get fxBINFO(){return BINFO;},fxShake:function(){return shake;},fxEnvOff:function(){ENVU.off=[];ENVU.offB=[];},fxVisAll:function(){visNow=function(){return true;};},")
OUT = os.path.join(ROOT, 'tests', 'out', 'fx')
os.makedirs(OUT, exist_ok=True)
Q = sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'high'
ONLY = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else None
errs = []

SCENEJS = ''
SCENES = {
    # jméno: (JS spuštění, kamera dist, časy snímků [s])
    'boom_small': ("(g)=>{g.fxBoom(B.x,B.z,1.5,3.5,0xffb060);}", 26, [0.05, 0.2, 0.5, 1.2]),
    'boom_big': ("(g)=>{g.fxBoom(B.x,B.z,1.5,12,0xff8a3a);}", 110, [0.06, 0.25, 0.7, 1.5, 3.0, 5.0]),
    'wreck': ("(g)=>{const e=g.spawn('tank',0,B.x,B.z);g.damage(e,99999,null);}", 90, [0.1, 0.4, 1.0, 3.0, 7.0, 14.0]),
    'tank_shot': ("(g)=>{const a=g.spawn('tank',0,B.x,B.z),t=g.spawn('tank',1,B.x+40,B.z-20);a.mesh.rotation.y=Math.atan2(40,-20);window.__fxU=[a,t];g.fxFlash(a,t);}", 22, [0.02, 0.06, 0.12, 0.3, 0.8]),
    'rocket_shot': ("(g)=>{const a=g.spawn('rocket',0,B.x,B.z),t=g.spawn('tank',1,B.x+30,B.z-10);a.mesh.rotation.y=Math.atan2(30,-10);g.fxFlash(a,t);}", 12, [0.02, 0.07, 0.15, 0.5]),
    'boom_veh': ("(g)=>{g.fxBoom(B.x,B.z,1.5,5,0xff8a3a);}", 45, [0.04, 0.12, 0.3, 0.6, 1.0, 1.8]),
    'damaged': ("(g)=>{const e=g.spawn('tank',0,B.x,B.z);e.hp=e.maxhp*.2;window.__fxBurn={x:B.x,z:B.z,a:0,n:0};}", 26, [0.5, 1.5, 3.0]),
    'collapse': ("(g)=>{g.fxDestroy(window.__fxBld);}", 120, [0.1, 0.6, 1.2, 2.0, 3.5, 6.0]),
    'sky_day': ("(g)=>{window.__fxBurn=null;g.cam.pitch=g.cam.pt=.1;g.time=300;}", 160, [0.1]),
    'sky_dusk': ("(g)=>{g.cam.pitch=g.cam.pt=.1;g.time=735;}", 160, [0.1]),
    'sky_overcast': ("(g)=>{g.cam.pitch=g.cam.pt=.1;g.time=300;g.fxWx(1);}", 160, [0.1]),
}


SCENEJS = ",".join("%s:()=>{(%s)(g)}" % (k, v[0]) for k, v in SCENES.items())


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 960, 'height': 540})
        pg = ctx.new_page()
        pg.set_default_timeout(180000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % Q)
        pg.route(BASE + '**', serve)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
        pg.goto(BASE + TEST.replace(os.sep, '/'))
        wait_js(pg, "document.getElementById('go').disabled===false", 240)
        click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go')
        wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
        wait_js(pg, "Object.values(window.__unitGlb).every(v=>v!=='loading')", 180)
        pg.evaluate("()=>{window.__game.paused=true;window.__game.time=300}")   # poledne
        pg.evaluate("""()=>{const cv=document.querySelector('canvas');[...document.body.children].forEach(el=>{if(el!==cv&&!el.contains(cv)&&el.tagName!=='SCRIPT')el.style.display='none';});}""")
        if '--nosoft' in sys.argv: pg.evaluate("()=>{Object.defineProperty(SOFTU.uSoft,'value',{get:()=>0,set:()=>{}})}")
        pg.evaluate("()=>{window.__game.fxEnvOff();window.__game.fxVisAll();}")   # bez stromů a podrostu v kameře (jinak zakrývají efekty)
        # místo: u základny týmu 0 (volný prostor), zřícená budova: nejbližší OSM budova s r 9–14 u základny
        pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const free=(x,z)=>{for(const b of g.fxBINFO){if(!b.dead&&Math.hypot(b.x-x,b.z-z)<b.r+45)return false;}return true;};
          window.B={x:hq.x+34,z:hq.z+34};
          out:for(let R=30;R<400;R+=30)for(let a=0;a<12;a++){const x=hq.x+Math.cos(a*.5236)*R,z=hq.z+Math.sin(a*.5236)*R;if(free(x,z)&&free(x+70,z-60)&&free(x-70,z+60)){window.B={x:x,z:z};break out;}}
          let best=null,bd=1e9;for(const b of g.fxBINFO){if(b.dead||b.r<6||b.r>16)continue;const d=Math.hypot(b.x-hq.x,b.z-hq.z);if(d>10&&d<bd){bd=d;best=b;}}
          window.__fxBld=best;}""")
        if '--dbg' in sys.argv:
            print(pg.evaluate("""()=>{
              const t=SDRT;if(!t)return 'no sdrt';const w=t.width,h=t.height;
              const rt=new THREE.WebGLRenderTarget(w,h,{type:THREE.FloatType});
              const m=new THREE.ShaderMaterial({uniforms:{t:{value:t.depthTexture}},vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy*2.0,0.0,1.0);}',fragmentShader:'uniform highp sampler2D t;varying vec2 vUv;void main(){gl_FragColor=vec4(texture2D(t,vUv).r,0.,0.,1.);}'});
              const sc=new THREE.Scene();sc.add(new THREE.Mesh(new THREE.PlaneGeometry(1,1),m));
              const old=renderer.getRenderTarget();renderer.setRenderTarget(rt);renderer.render(sc,new THREE.Camera());renderer.setRenderTarget(old);
              const b=new Float32Array(4),o=[];for(const [fx,fy] of [[.5,.5],[.5,.2],[.5,.8],[.1,.1]]){renderer.readRenderTargetPixels(rt,Math.floor(w*fx),Math.floor(h*fy),1,1,b);o.push(b[0]);}
              return {o,w,h,soft:SOFTU.uSoft.value,dt:t.depthTexture.type,df:t.depthTexture.format};}"""))
            b.close(); return True
        print('budova:', pg.evaluate("()=>window.__fxBld&&{r:window.__fxBld.r,h:window.__fxBld.h}"))
        for name, (js, dist, times) in SCENES.items():
            if ONLY and name not in ONLY:
                continue
            pg.evaluate("(a)=>{const g=window.__game;let B=window.B;if(a.n==='collapse'&&window.__fxBld)B={x:window.__fxBld.x,z:window.__fxBld.z};if(a.n==='tank_shot')B={x:B.x+70,z:B.z-60};if(a.n==='rocket_shot')B={x:B.x-70,z:B.z+60};window.B=B;"
                        "g.cam.x=B.x;g.cam.z=B.z;g.cam.dist=a.d;g.cam.pa=false;g.cam.pitch=g.cam.pt=0.42;g.step(0.01,1);}", {'n': name, 'd': dist})
            pg.evaluate("()=>{for(let i=0;i<60;i++)window.__game.fxStep(0.05);}")   # doběhne předchozí efekty
            pg.wait_for_timeout(400)
            pg.evaluate("([n])=>{const g=window.__game,B=window.B;window.__fxBurn=null;const S={" + SCENEJS + "};S[n]();}", [name])
            t = 0.0
            for tt in times:
                n = max(1, int(round((tt - t) / 0.025)))
                pg.evaluate("([n])=>{for(let i=0;i<n;i++)window.__game.fxStep(0.025);}", [n])
                t += n * 0.025
                pg.wait_for_timeout(350)
                pg.screenshot(path=os.path.join(OUT, '%s_%04.0fms.png' % (name, tt * 1000)))
                print('  měkké částice:', pg.evaluate("()=>({soft:SOFTU.uSoft.value,fb:FB&&FB.geometry.instanceCount,heat:HEATN.value,smk:SMK.n,fir:FIR.n})"))
            print('scéna', name, 'hotovo')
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
