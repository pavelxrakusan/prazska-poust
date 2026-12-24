"""Snímky fasád a střech (B1): Mapa Prahy (W2) z výšky RTS i zblízka (Staré Město, sídliště, průmysl) a výsek bitvy, den a noc.
Běží v pp-dev: python tests/facade_shots.py [--q high|mid|low] [--only w2|bitva]. Výstup tests/out/facade/<q>_<pohled>_<den|noc>.jpg.
Kontroly: textury fasád načtené (window.__facTex.ok na mid/high, nic na low), v konzoli žádná chyba (kompilace shaderu apod.)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += "camSet:camSet,setFog:function(v){FOGOFF.value=v;},"
import models_beta as mb
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUT = os.path.join(ROOT, 'tests', 'out', 'facade')
os.makedirs(OUT, exist_ok=True)
QL = sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'high'
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
W2V = [  # jméno, x, z, výška kamery, náklon (°), yaw
    ('stare_mesto_rts', 900, -10700, 700, 55, 0.3),
    ('stare_mesto_blizko', 900, -10700, 120, 32, 0.8),
    ('stare_mesto_ulice', 900, -10700, 45, 22, 0.8),
    ('sidliste_rts', -1100, -1900, 600, 55, 0.4),
    ('sidliste_blizko', -1100, -1900, 110, 30, 0.9),
    ('prumysl_rts', -1400, -2550, 600, 55, 0.4),
    ('panelaky_blizko', 3000, -9000, 120, 30, 0.9),
    ('prumysl_blizko', -1400, -2550, 120, 30, 0.9),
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


def w2(b):
    pg = newpage(b)
    pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')
    wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer&&window.__w2v.osm", 180)
    pg.evaluate("()=>{document.getElementById('w2ui').style.visibility='hidden';window.__wx2.doy(172)}")
    if QL != 'low':
        wait_js(pg, "window.__facTex&&window.__facTex.ok", 120)
    for tn in ('den', 'noc'):
        if tn == 'noc':   # v Mapě Prahy update hry neběží: noc se nasimuluje přímo, TOD = 2 h po půlnoci
            pg.evaluate("()=>{TOD=.95;NIGHTU.value=1;sun.intensity=.12;hemi.intensity=.1;SKYH.setRGB(.012,.02,.04);SKYZ.setRGB(.004,.008,.022);scene.fog.color.copy(SKYH);}")
        for name, x, z, d, pt, yaw in W2V:
            pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, pt])
            frames(pg, 2)
            idle(pg)
            frames(pg, 4)
            f = os.path.join(OUT, '%s_%s_%s.jpg' % (QL, name, tn))
            pg.screenshot(path=f, type='jpeg', quality=88)
            print('snímek', f)
    pg.close()


def bitva(b):
    pg = newpage(b)
    mb.start_battle_fast(pg)
    pg.evaluate("()=>{window.__wx2.real(true);}")
    if QL != 'low':
        wait_js(pg, "window.__facTex&&window.__facTex.ok", 120)
    views = [('bitva_sidliste', -255, -437, 90, .7), ('bitva_domy', -200, -430, 45, .7), ('bitva_rts', -200, -430, 260, .3)]
    for tn, tod in (('den', .5), ('noc', .02)):
        pg.evaluate("t=>window.__wx2.tod(t)", tod)
        for name, x, z, d, yaw in views:
            pg.evaluate("([x,z,d,y])=>{const g=window.__game;g.setFog(1);g.cam.x=x;g.cam.z=z;g.cam.dist=d;g.cam.yaw=y;g.paused=false}", [x, z, d, yaw])
            pg.wait_for_timeout(1500)
            pg.evaluate("()=>{document.querySelectorAll('body > *:not(canvas)').forEach(e=>{e.dataset.d=e.style.display;e.style.display='none'});window.__game.paused=true}")
            pg.wait_for_timeout(500)
            f = os.path.join(OUT, '%s_%s_%s.jpg' % (QL, name, tn))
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
