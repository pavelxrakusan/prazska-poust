"""Snímky dominant zblízka v Mapě Prahy (kamera 60-400 m) pro porovnání před/po úpravě modelů.
Běží v pp-dev:  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/landmark_shots.py TAG [id ...]
Výstup tests/out/landmarks/TAG_<id>_<pohled>.jpg (Q = high)."""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'landmarks')
os.makedirs(OUT, exist_ok=True)
MAN = json.load(open(os.path.join(ROOT, 'data', 'landmarks', 'manifest.json'), encoding='utf-8'))
LM = {d['id']: d for d in MAN['landmarks']}
W, HH = 960, 600
# id: [(pohled, dx, dz vůči origin, vzdálenost, náklon °, yaw rad)]
V = {
    'hrad': [('hrad_malastrana', 0, 0, 720, 22, 0.8), ('hrad_nadvori', 60, -10, 400, 26, 2.4)],
    'hrad_katedrala': [('katedrala', 0, 0, 300, 14, 0.6)],
    'tyn': [('tyn', 0, 0, 270, 11, -1.3)],
    'radnice': [('radnice', 0, 0, 210, 12, -1.3)],
    'narodni_muzeum': [('muzeum', 0, 0, 320, 16, 0.8)],
    'vitkov': [('vitkov', 0, 0, 340, 14, 0.5)],
    'zizkov_vysilac': [('vysilac', 0, 0, 520, 8, 0.4)],
    'vysehrad': [('vysehrad', 0, 0, 240, 12, 0.4)],
    'karluv_most': [('karluv', 0, 0, 450, 18, -0.9)],
    'city_tower': [('pankrac', 90, 0, 480, 10, 1.0)],
}


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def wait_idle(pg, timeout=300):
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", timeout)
    for _ in range(3):
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", timeout)


def main():
    tag = sys.argv[1]
    ids = sys.argv[2:] or list(V)
    errs = []
    smoke.EXTRA += "camSet:camSet,"
    smoke.build_test_copy()
    with sync_playwright() as p:
        b = p.chromium.launch(args=os.environ.get('CHROME_ARGS', '').split() or None)
        pg = b.new_context(viewport={'width': W, 'height': HH}).new_page()
        pg.set_default_timeout(300000)
        pg.add_init_script(smoke.SEED_JS)
        pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
        pg.route(BASE + '**', smoke.serve)
        lm = os.environ.get('LM_DIR')      # modely z jiné složky (data/landmarks se nemění), např. LM_DIR=/work/.cache/lm_new
        if lm:
            def lm_route(route):
                f = os.path.join(lm, route.request.url.split('data/landmarks/')[1].split('?')[0])
                route.fulfill(status=200, body=open(f, 'rb').read(), headers={'Content-Type': 'application/octet-stream', 'Cache-Control': 'no-store'})
            pg.route(BASE + 'data/landmarks/**', lm_route)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')
        wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer&&window.__w2lm&&window.__w2lm.settled()", 240)
        wait_idle(pg)
        for i in ids:
            o = LM[i]['origin']
            for name, dx, dz, d, pitch, yaw in V[i]:
                pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [o[0] + dx, o[2] + dz, d, yaw, pitch])
                frames(pg, 2)
                wait_js(pg, "window.__w2lm.byId(%s).st>=2" % json.dumps(i), 120)
                frames(pg, 3)
                wait_idle(pg)
                pg.screenshot(path=os.path.join(OUT, '%s_%s.jpg' % (tag, name)), type='jpeg', quality=88)
                print('  snímek', tag, name, flush=True)
        b.close()
    t = os.path.join(ROOT, TEST)
    if os.path.exists(t):
        os.remove(t)
    if errs:
        print('chyby v konzoli:', errs[:5])


if __name__ == '__main__':
    main()
