"""Trailer: skládání snímků. Běží v pp-dev (Pillow, Playwright).

Čtvercový master (--master, trailer 2026-12-31):

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/compose.py --shots tools/trailer/reels/trailer.json --master [--scale 0.25] [--only 9x16,4x5,16x9] [--frames 0:90]

Vstup frames/<reel>_1x1/f_NNNN.jpg (čtverec 1920², v náhledu 480²; capture.py --aspect 1x1 --no-titles), výstup frames/<reel>_{9x16,4x5,16x9}/f_NNNN.jpg:
středový ořez z masteru (9x16 = 1080×1920, 4x5 = 1536×1920 → 1080×1350, 16x9 = 1920×1080) a titulky zvlášť pro každý formát (tools/trailer/titles.py
v Chromiu s písmem hry, průhledný PNG, bezpečné zóny: 9:16 svisle 0,13–0,78). Střihy v traileru jsou natvrdo, prolínačky se v tomto režimu nedělají.

Starší režim (bez --master): přechody mezi záběry:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/compose.py --aspect 9x16 [--shots tools/trailer/reels/<jmeno>.json]

capture.py --render uloží finální snímky frames/<tag>/f_NNNN.jpg a překryvové snímky frames/<tag>_x/<záběr>_pre_N / _post_N.
Přechod do záběru určuje jeho klíč "cut" (výchozí 'fade'):
  fade  – prolínačka přes 6 snímků (3 před hranicí, 3 za ní), smíchá odcházející a příchozí záběr; "fade_frames": 1–3 (snímků na každou stranu)
  hard  – střih natvrdo, nic se nemění
  flash – krátký záblesk do bílé přes hranici (5 snímků: 0,35 0,8 | 0,7 0,35 0,12), nepotřebuje překryvové snímky
Originály přepsaných snímků zůstávají v _x/orig_NNNN.jpg, takže spuštění jde opakovat (capture.py při novém vykreslení smaže orig_ příslušných snímků).
"""
import os, sys, json, shutil, io
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelcfg


def _arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


FORMATS = {'9x16': (1080, 1920, 1080, 1920), '4x5': (1080, 1350, 1536, 1920), '16x9': (1920, 1080, 1920, 1080)}   # výstup w, h, ořez z masteru 1920² (w, h)


def master_main():
    import base64
    from playwright.sync_api import sync_playwright
    import titles as titles_mod
    scale = float(_arg('--scale', 1))
    only = _arg('--only', '9x16,4x5,16x9').split(',')
    cfg, name = reelcfg.load()
    if not name:
        raise SystemExit('--master potřebuje --shots <reel>.json')
    src = reelcfg.frames_dir(name, '1x1')
    n = reelcfg.total_frames(cfg)
    a, b = (int(x) for x in _arg('--frames', '0:%d' % n).split(':'))
    b = min(b, n)
    quality = int(_arg('--quality', 95))
    font = base64.b64encode(open(os.path.join(reelcfg.ROOT, 'assets', 'fonts', 'archivo-var.woff2'), 'rb').read()).decode()
    html = ('<style>@font-face{font-family:"Archivo";src:url(data:font/woff2;base64,%s) format("woff2");font-weight:100 900;font-stretch:62%% 125%%}'
            'html,body{margin:0;background:transparent}</style><body></body>') % font
    ev = lambda v: int(round(v / 2.0)) * 2
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        for fmt in only:
            w, h, cw, ch = FORMATS[fmt]
            ow, oh = ev(w * scale), ev(h * scale)
            u = ow / (1920.0 if fmt == '16x9' else 1080.0)
            od = reelcfg.frames_dir(name, fmt)
            os.makedirs(od, exist_ok=True)
            pg = br.new_page(viewport={'width': ow, 'height': oh}, device_scale_factor=1)
            pg.set_content(html)
            titles_mod.setup(pg, cfg.get('titles', []), fmt, u)
            k = 0
            for f in range(a, b):
                im = Image.open(os.path.join(src, 'f_%04d.jpg' % f)).convert('RGB')
                m = im.size[0]
                bw, bh = int(round(cw * m / 1920.0)), int(round(ch * m / 1920.0))
                l, t = (m - bw) // 2, (m - bh) // 2
                im = im.crop((l, t, l + bw, t + bh))
                if im.size != (ow, oh):
                    im = im.resize((ow, oh), Image.LANCZOS)
                if pg.evaluate('T=>window.__ttl(T)', f / 30.0):
                    ov = Image.open(io.BytesIO(pg.screenshot(type='png', omit_background=True))).convert('RGBA')
                    im = Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')
                im.save(os.path.join(od, 'f_%04d.jpg' % f), quality=quality, subsampling=0)
                k += 1
                if k % 300 == 0:
                    print('  %s: %d/%d' % (fmt, k, b - a)); sys.stdout.flush()
            pg.close()
            print('formát %s: %d snímků %dx%d -> %s' % (fmt, k, ow, oh, od))
        br.close()


if '--master' in sys.argv:
    master_main()
    sys.exit(0)


a = sys.argv[sys.argv.index('--aspect') + 1] if '--aspect' in sys.argv else '9x16'
cfg, name = reelcfg.load()
FD = reelcfg.frames_dir(name, a)
XD = FD + '_x'
PRE = POST = 3
FLASH = [(-2, .35), (-1, .8), (0, .7), (1, .35), (2, .12)]
sh = cfg['shots']
start, g = {}, 0
for s in sh:
    start[s['id']] = g
    g += int(round(s['dur'] * 30))
print('celkem snímků', g)


def orig(f):
    fp = os.path.join(FD, 'f_%04d.jpg' % f)
    op = os.path.join(XD, 'orig_%04d.jpg' % f)
    if not os.path.exists(op):
        shutil.copy(fp, op)
    return fp, op


# idempotence: snímky kolem hranic se nejdřív vrátí na originály z předchozího běhu
for k in range(len(sh) - 1):
    for j in range(-PRE, PRE):
        f = start[sh[k + 1]['id']] + j
        fp, op = os.path.join(FD, 'f_%04d.jpg' % f), os.path.join(XD, 'orig_%04d.jpg' % f)
        if os.path.exists(op) and os.path.exists(fp):
            shutil.copy(op, fp)
for k in range(len(sh) - 1):
    A, Bs = sh[k]['id'], sh[k + 1]
    B = Bs['id']
    b = start[B]
    cut = Bs.get('cut', 'fade')
    if cut == 'hard':
        print('střih %s -> %s u snímku %d (natvrdo)' % (A, B, b))
        continue
    if cut == 'flash':
        for j, al in FLASH:
            f = b + j
            if f < 0 or f >= g:
                continue
            fp, op = orig(f)
            im = Image.open(op).convert('RGB')
            Image.blend(im, Image.new('RGB', im.size, (255, 255, 255)), al).save(fp, quality=95, subsampling=0)
        print('záblesk %s -> %s u snímku %d hotov' % (A, B, b))
        continue
    n = max(1, min(PRE, int(Bs.get('fade_frames', PRE))))
    for j in range(-n, n):
        f = b + j
        fp, op = orig(f)
        u = (j + n + 0.5) / (2 * n)
        if j < 0:
            ia = Image.open(op).convert('RGB')
            ib = Image.open(os.path.join(XD, '%s_pre_%d.jpg' % (B, j + PRE))).convert('RGB')
        else:
            ia = Image.open(os.path.join(XD, '%s_post_%d.jpg' % (A, j))).convert('RGB')
            ib = Image.open(op).convert('RGB')
        Image.blend(ia, ib, u).save(fp, quality=95, subsampling=0)
    print('prolínačka %s -> %s u snímku %d hotova (%d+%d snímků)' % (A, B, b, n, n))
n = len([x for x in os.listdir(FD) if x.startswith('f_')])
print('snímků ve složce:', n)
