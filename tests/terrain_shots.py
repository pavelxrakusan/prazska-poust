"""Snímky terénu (B3): svahy se skálou a sutí, rovina; Mapa Prahy (W2: Vltavské údolí, Barrandov, Prokopské údolí, Divoká Šárka, rovina na jihu) a výsek bitvy
(automaticky nalezené nejstrmější svahy výseku), z výšky RTS i zblízka, den (a s --noc i noc).
Běží v pp-dev: python tests/terrain_shots.py [--q high|mid|low] [--only w2|bitva] [--noc]. Výstup tests/out/terrain/<q>_<pohled>_<den|noc>.jpg.
Kontroly: textury terénu (8 vrstev na mid/high, 6 na low) načtené, v konzoli žádná chyba (kompilace shaderu apod.)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += "camSet:camSet,setFog:function(v){FOGOFF.value=v;},"
import models_beta as mb
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUT = os.path.join(ROOT, 'tests', 'out', 'terrain')
os.makedirs(OUT, exist_ok=True)
QL = sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'high'
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
NOC = '--noc' in sys.argv
SEL = sys.argv[sys.argv.index('--sel') + 1].split(',') if '--sel' in sys.argv else None
W2V = [  # jméno, x, z, výška kamery, náklon (°), yaw
    ('prokopske_udoli_rts', -3300, -6300, 500, 50, 0.4),
    ('prokopske_udoli_blizko', -3300, -6300, 130, 28, 0.9),
    ('rock_a', -3300, -6450, 80, 30, 0.4),
    ('rock_b', -3180, -6300, 80, 30, 0.4),
    ('rock_c', -3420, -6300, 80, 30, 0.4),
    ('rock_d', -3300, -6150, 80, 30, 0.4),
    ('barrandov_rts', -940, -4370, 500, 50, 0.4),
    ('barrandov_blizko', -940, -4370, 120, 28, 1.2),
    ('vltava_zlichov_rts', -250, -6000, 650, 50, 2.0),
    ('vltava_zlichov_blizko', -450, -5950, 140, 35, 2.0),
    ('divoka_sarka_blizko', -6280, -12800, 140, 28, 0.5),
    ('jih_rovina_rts', 800, 3000, 500, 50, 0.4),
    ('jih_rovina_blizko', 800, 3000, 60, 25, 0.4),
]
errs = []


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def idle(pg):
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", 300)
    for _ in range(3):
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", 300)


def newpage(b):
    pg = b.new_context(viewport={'width': 1100, 'height': 650}).new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % QL)
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
    return pg


def tex_ok(pg):
    wait_js(pg, "window.__terTex&&window.__terTex.ok!==undefined", 120)
    r = pg.evaluate("()=>window.__terTex")
    print('textury terénu:', r)
    if not r.get('ok'):
        errs.append('textury terénu se nenačetly')


def night(pg):
    pg.evaluate("()=>{TOD=.95;NIGHTU.value=1;sun.intensity=.12;hemi.intensity=.1;SKYH.setRGB(.012,.02,.04);SKYZ.setRGB(.004,.008,.022);scene.fog.color.copy(SKYH);}")


def w2(b):
    pg = newpage(b)
    pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')
    wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer&&window.__w2v.osm", 180)
    pg.evaluate("()=>{document.getElementById('w2ui').style.visibility='hidden';window.__wx2.doy(172)}")
    tex_ok(pg)
    for tn in (('den', 'noc') if NOC else ('den',)):
        if tn == 'noc':
            night(pg)
        for name, x, z, d, pt, yaw in W2V:
            if SEL and name not in SEL:
                continue
            pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, pt])
            frames(pg, 2)
            idle(pg)
            frames(pg, 4)
            f = os.path.join(OUT, '%s_w2_%s_%s.jpg' % (QL, name, tn))
            pg.screenshot(path=f, type='jpeg', quality=88)
            print('snímek', f)
    pg.close()


STEEP_JS = """()=>{ // nejstrmější místa výseku bitvy: sklon z H(x,z) po 10 m, hrubá mřížka 120 m, vybere největší sklon v ≥ 2 vzdálených místech
  const hs=HALF-200,c=[];
  for(let x=-hs;x<hs;x+=40)for(let z=-hs;z<hs;z+=40){
    let s=0;for(let dx=-60;dx<=60;dx+=30)for(let dz=-60;dz<=60;dz+=30){const a=H(x+dx+6,z+dz),b2=H(x+dx-6,z+dz),d=H(x+dx,z+dz+6),e=H(x+dx,z+dz-6);s+=Math.atan(Math.hypot(a-b2,d-e)/12);}
    c.push([s/25,x,z]);}
  c.sort((p,q)=>q[0]-p[0]);const out=[];
  for(const p of c){if(out.every(o=>Math.hypot(o[1]-p[1],o[2]-p[2])>500))out.push(p);if(out.length>=3)break;}
  return out.map(p=>[p[0]*180/Math.PI,p[1],p[2],H(p[1],p[2])]);}"""


BLD_JS = """()=>{ // nejbližší budova k (0,0) a bod na nejbližší silnici (zdroj: MAPD, stejné jako masky terénu)
  let best=null,bd=1e18;for(const b of MAPD.b){const p=pts(b[2],.5)[0];const d=Math.hypot(p[0],p[1]);if(d<bd&&d>20){bd=d;best=p;}}
  let rb=null,rd=1e18;for(const r of MAPD.r){if(r[0]>3||r[1]===2)continue;for(const q of pts(r[2],1)){const d=Math.hypot(q[0],q[1]);if(d<rd&&d>10){rd=d;rb=q;}}}
  return best&&rb?[best[0],best[1],rb[0],rb[1]]:null;}"""


def bitva(b):
    pg = newpage(b)
    try:
        mb.start_battle_fast(pg)
    except Exception:
        print('chyby v konzoli před selháním:', errs[:8])
        raise
    pg.evaluate("()=>{window.__wx2.real(true);window.__wx2.doy(172);}")
    tex_ok(pg)
    sp = pg.evaluate(STEEP_JS)
    print('strmá místa výseku (sklon °, x, z, y):', sp)
    views = []
    for i, (sl, x, z, y) in enumerate(sp[:2]):
        views += [('svah%d_rts' % i, x, z, 260, 0.4), ('svah%d_blizko' % i, x, z, 70, 1.1)]
    views += [('rovina_rts', 0, 0, 260, 0.4), ('rovina_blizko', 0, 0, 60, 0.4)]
    bp = pg.evaluate(BLD_JS)   # okolí budovy a cesty (C4: hlína, blátivé okraje)
    if bp:
        views += [('budova_blizko', bp[0], bp[1], 90, 0.7), ('budova_stred', bp[0], bp[1], 200, 0.7), ('cesta_blizko', bp[2], bp[3], 70, 0.3)]
    for tn, tod in (('den', .5), ('noc', .02)) if NOC else (('den', .5),):
        pg.evaluate("t=>window.__wx2.tod(t)", tod)
        for name, x, z, d, yaw in views:
            if SEL and name not in SEL:
                continue
            pg.evaluate("([x,z,d,y])=>{const g=window.__game;g.setFog(1);g.cam.x=x;g.cam.z=z;g.cam.dist=d;g.cam.yaw=y;g.paused=false}", [x, z, d, yaw])
            pg.wait_for_timeout(1500)
            pg.evaluate("()=>{document.querySelectorAll('body > *:not(canvas)').forEach(e=>{e.dataset.d=e.style.display;e.style.display='none'});window.__game.paused=true;GRADE.uniforms.uExp.value=3.2;}")
            pg.wait_for_timeout(700)
            f = os.path.join(OUT, '%s_bitva_%s_%s.jpg' % (QL, name, tn))
            pg.screenshot(path=f, type='jpeg', quality=88)
            pg.evaluate("()=>document.querySelectorAll('body > *:not(canvas)').forEach(e=>{e.style.display=e.dataset.d||''})")
            print('snímek', f)
    pg.close()


def main():
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            if ONLY in ('', 'w2'):
                w2(b)
            if ONLY in ('', 'bitva'):
                bitva(b)
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby v konzoli:', errs[:8])
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    main()
