"""Snímky vody Vltavy v Mapě Prahy (34-svet-vrstvy, voda v2): Karlův most, jez u Slovanky, Vltava shora, bitevní výška; den a noc.
Běží v pp-dev: python tests/water_shots.py [--q high|mid|low]. Výstup tests/out/water/<q>_<pohled>_<den|noc>.jpg, kontrola: v konzoli žádná chyba."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += "camSet:camSet,"
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright

OUT = os.path.join(ROOT, 'tests', 'out', 'water')
os.makedirs(OUT, exist_ok=True)
QL = sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'high'
VIEWS = [  # jméno, x, z, výška kamery, náklon, yaw
    ('karluv_most', 470, -10975, 330, 32, 1.75),
    ('karluv_most_blizko', 470, -10975, 110, 30, 1.2),
    ('jez_slovanka', 410, -10200, 260, 30, 1.0),
    ('vltava_shora', 434, -9299, 900, 60, 0.2),
    ('vltava_modrany', -1500, -2100, 220, 28, 0.6),
]
errs = []


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def idle(pg):
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", 300)
    for _ in range(3):
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", 300)


def main():
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            pg = b.new_context(viewport={'width': 960, 'height': 600}).new_page()
            pg.set_default_timeout(300000)
            pg.add_init_script(smoke.SEED_JS)
            pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % QL)
            pg.route(BASE + '**', smoke.serve)
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
            pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')
            wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer&&window.__w2v.osm", 180)
            pg.evaluate("()=>{document.getElementById('w2ui').style.visibility='hidden';window.__wx2.doy(172)}")
            for tod, tn in ((.5, 'den'), (.02, 'noc')):
                # v Mapě Prahy se den/noc nepočítá (update hry neběží): noc se nasimuluje přímo (měsíční světlo, tmavé nebe, NIGHTU)
                if tn == 'noc':
                    pg.evaluate("()=>{NIGHTU.value=1;sun.intensity=.12;hemi.intensity=.1;SKYH.setRGB(.012,.02,.04);SKYZ.setRGB(.004,.008,.022);scene.fog.color.copy(SKYH);}")
                for name, x, z, d, pt, yaw in VIEWS:
                    pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, pt])
                    frames(pg, 2)
                    idle(pg)
                    frames(pg, 4)
                    f = os.path.join(OUT, '%s_%s_%s.jpg' % (QL, name, tn))
                    pg.screenshot(path=f, type='jpeg', quality=88)
                    print('snímek', f)
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby v konzoli:', errs[:8])
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    main()
