"""Trailer beta2: prolínačky mezi záběry. Běží v pp-dev (Pillow):

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/compose.py --aspect 9x16

capture.py --render uloží finální snímky frames/<aspect>/f_NNNN.jpg a překryvové snímky frames/<aspect>_x/<záběr>_pre_N / _post_N.
Tady se kolem každé hranice záběrů (6 snímků: 3 před, 3 za) smíchá odcházející a příchozí záběr. Originály přepsaných snímků
zůstávají v _x/orig_NNNN.jpg, takže spuštění jde opakovat (capture.py při novém vykreslení smaže orig_ příslušných snímků).
"""
import os, sys, json, shutil
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
a = sys.argv[sys.argv.index('--aspect') + 1] if '--aspect' in sys.argv else '9x16'
FD = os.path.join(ROOT, 'docs', 'marketing', 'trailer', 'frames', a)
XD = FD + '_x'
PRE = POST = 3
cfg = json.load(open(os.path.join(HERE, 'shots.json'), encoding='utf-8'))
sh = cfg['shots']
start, g = {}, 0
for s in sh:
    start[s['id']] = g
    g += int(round(s['dur'] * 30))
print('celkem snímků', g)
for k in range(len(sh) - 1):
    A, B = sh[k]['id'], sh[k + 1]['id']
    b = start[B]
    for j in range(-PRE, POST):
        f = b + j
        fp = os.path.join(FD, 'f_%04d.jpg' % f)
        op = os.path.join(XD, 'orig_%04d.jpg' % f)
        if not os.path.exists(op):
            shutil.copy(fp, op)
        u = (j + PRE + 0.5) / (PRE + POST)
        if j < 0:
            ia = Image.open(op).convert('RGB')
            ib = Image.open(os.path.join(XD, '%s_pre_%d.jpg' % (B, j + PRE))).convert('RGB')
        else:
            ia = Image.open(os.path.join(XD, '%s_post_%d.jpg' % (A, j))).convert('RGB')
            ib = Image.open(op).convert('RGB')
        Image.blend(ia, ib, u).save(fp, quality=95, subsampling=0)
    print('prolínačka %s -> %s u snímku %d hotova' % (A, B, b))
n = len([x for x in os.listdir(FD) if x.startswith('f_')])
print('snímků ve složce:', n)
