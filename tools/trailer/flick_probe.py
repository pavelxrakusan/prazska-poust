"""Sonda příčiny problikávání: vykreslí prvních N snímků záběru a pak zapíná/vypíná průchody na posledním (vadném) snímku.
   python tools/trailer/flick_probe.py --render --shots tools/trailer/reels/trailer.json --only T01 --aspect 1x1 --scale 0.35 --limit 3
"""
import sys, os, io, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capture as C
from PIL import ImageStat

def lum(im):
    return round(ImageStat.Stat(im.convert('L').resize((64, 64))).mean[0], 1)

def snap(pg, tag):
    pg.evaluate("()=>window.__vt.step()")
    im = C.grab(pg, 90)
    print('  %-40s %s' % (tag, lum(im))); sys.stdout.flush()
    return im

def main():
    C.XDIR = '.cache/fp_x'
    os.makedirs(C.XDIR, exist_ok=True)
    cfg = C.CFG
    s = [x for x in cfg['shots'] if x['id'] in C.ONLY][0]
    sc = cfg['scenes'][s['scene']]
    with C.sync_playwright() as p:
        br = p.chromium.launch(headless=True, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx, pg = C.open_scene(br, sc)
        battle = sc['kind'] in ('mission', 'skirmish')
        C.apply_env(pg, s.get('env', {}), s.get('hide_star', cfg.get('hide_star', False)))
        pg.evaluate(C.VT_ON)
        if cfg.get('titles'):
            C.reel_title_setup(pg, cfg['titles'])
        os.makedirs('.cache/fp', exist_ok=True)
        C.render_shot(pg, s, battle, 0, int(C.arg('--limit', 3)), '.cache/fp', 0, 0, 90, False, False)
        snap(pg, 'znovu (stejný stav, dt=0)')
        for expr in sys.argv[sys.argv.index('--probe') + 1:] if '--probe' in sys.argv else []:
            if expr.startswith('@'):
                expr = open(expr[1:], encoding='utf-8').read().strip()
            r = pg.evaluate("()=>{%s}" % expr)
            snap(pg, expr[:60] + ' -> ' + str(r)[:900])
        br.close()
main()
