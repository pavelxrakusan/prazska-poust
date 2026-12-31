"""Kontrolní list ořezů traileru: střední snímek každého záběru se všemi třemi ořezy. Běží v pp-dev (Pillow):

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/crop_check.py --shots tools/trailer/reels/trailer.json [--cols 3] [--cell 260]

Zdroj: frames/<reel>_1x1 (master) a frames/<reel>_{9x16,4x5,16x9} (po compose.py --master, s titulky). Buňka záběru = master s vyznačenými ořezy
(žlutě 9:16, azurově 4:5, růžově 16:9) + hotové ořezy 9:16, 4:5, 16:9. Výstup docs/marketing/trailer/out/trailer_orezy.jpg.
"""
import os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelcfg

CFG, NAME = reelcfg.load()
CELL = int(reelcfg.arg('--cell', 260))
COLS = int(reelcfg.arg('--cols', 3))
OUT = os.path.join(reelcfg.T, 'out', 'trailer_orezy.jpg')
RECT = {'9x16': (1080, 1920, (255, 214, 0)), '4x5': (1536, 1920, (0, 220, 255)), '16x9': (1920, 1080, (255, 80, 200))}
FM = ['9x16', '4x5', '16x9']

shots = CFG['shots']
start, g = {}, 0
for s in shots:
    start[s['id']] = g
    g += int(round(s['dur'] * 30))


def load(tag, f, h):
    im = Image.open(os.path.join(reelcfg.frames_dir(NAME, tag), 'f_%04d.jpg' % f)).convert('RGB')
    return im.resize((int(round(im.width * h / float(im.height))), h), Image.LANCZOS)


cells = []
for s in shots:
    n = int(round(s['dur'] * 30))
    f = start[s['id']] + n // 2
    ims = []
    m = load('1x1', f, CELL)
    d = ImageDraw.Draw(m)
    for fm in FM:
        cw, ch, col = RECT[fm]
        bw, bh = cw * CELL / 1920.0, ch * CELL / 1920.0
        l, t = (CELL - bw) / 2.0, (CELL - bh) / 2.0
        d.rectangle([l, t, l + bw - 1, t + bh - 1], outline=col, width=2)
    ims.append(m)
    for fm in FM:
        ims.append(load(fm, f, CELL))
    cells.append((s['id'], ims))
gap = 6
cw_ = sum(i.width for i in cells[0][1]) + gap * 5
rows = (len(cells) + COLS - 1) // COLS
sheet = Image.new('RGB', (COLS * cw_, rows * (CELL + 18)), (20, 20, 20))
dr = ImageDraw.Draw(sheet)
for k, (sid, ims) in enumerate(cells):
    x0, y0 = (k % COLS) * cw_, (k // COLS) * (CELL + 18)
    dr.text((x0 + 4, y0 + 3), '%s  %s' % (sid, shots[k].get('title', '')[:60]), fill=(255, 255, 0))
    x = x0
    for im in ims:
        sheet.paste(im, (x, y0 + 16))
        x += im.width + gap
os.makedirs(os.path.dirname(OUT), exist_ok=True)
sheet.save(OUT, quality=88)
print('kontrolní list', OUT, sheet.size)
