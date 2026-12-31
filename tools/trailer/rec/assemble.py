"""Složí snímky ze záznamníku v Chromu (<složka>/<id>/f_00000.webp + meta.json) do sekvence pro compose.py --master:
docs/marketing/trailer/frames/<reel>_1x1/f_NNNN.jpg (1920², pořadí záběrů podle reelu).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/rec/assemble.py --src <složka> --shots tools/trailer/reels/trailer.json
"""
import json, os, shutil, sys
from PIL import Image

def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d

src = arg('--src'); shots = arg('--shots', 'tools/trailer/reels/trailer.json')
reel = os.path.splitext(os.path.basename(shots))[0]
out = os.path.join('docs', 'marketing', 'trailer', 'frames', reel + '_1x1')
cfg = json.load(open(shots)); fps = cfg.get('fps', 30)
miss = []
for s in cfg['shots']:
    m = os.path.join(src, s['id'], 'meta.json')
    if not os.path.exists(m) or not json.load(open(m)).get('done'):
        miss.append(s['id'])
if miss:
    raise SystemExit('chybí nebo nedokončené záběry: ' + ', '.join(miss))
if os.path.isdir(out):
    shutil.rmtree(out)
os.makedirs(out)
k = 0
for s in cfg['shots']:
    m = json.load(open(os.path.join(src, s['id'], 'meta.json')))
    need = int(round(s['dur'] * fps))
    if m['n'] != need:
        print('pozor: %s má %d snímků, reel čeká %d' % (s['id'], m['n'], need))
    for i in range(m['pre'], m['pre'] + m['n']):
        im = Image.open(os.path.join(src, s['id'], 'f_%05d.webp' % i)).convert('RGB')
        if im.size != (1920, 1920):
            raise SystemExit('%s f_%05d má %s' % (s['id'], i, im.size))
        im.save(os.path.join(out, 'f_%04d.jpg' % k), quality=94)
        k += 1
print('%s: %d snímků (%.1f s)' % (out, k, k / float(fps)))
