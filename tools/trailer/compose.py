"""Trailer beta2: přechody mezi záběry. Běží v pp-dev (Pillow):

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/compose.py --aspect 9x16 [--shots tools/trailer/reels/<jmeno>.json]

capture.py --render uloží finální snímky frames/<tag>/f_NNNN.jpg a překryvové snímky frames/<tag>_x/<záběr>_pre_N / _post_N.
Přechod do záběru určuje jeho klíč "cut" (výchozí 'fade'):
  fade  – prolínačka přes 6 snímků (3 před hranicí, 3 za ní), smíchá odcházející a příchozí záběr; "fade_frames": 1–3 (snímků na každou stranu)
  hard  – střih natvrdo, nic se nemění
  flash – krátký záblesk do bílé přes hranici (5 snímků: 0,35 0,8 | 0,7 0,35 0,12), nepotřebuje překryvové snímky
Originály přepsaných snímků zůstávají v _x/orig_NNNN.jpg, takže spuštění jde opakovat (capture.py při novém vykreslení smaže orig_ příslušných snímků).
"""
import os, sys, json, shutil
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelcfg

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
