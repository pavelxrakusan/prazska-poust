"""Pomocný náhled: python tools/trailer/crop_sheet.py <work-podsložka> <od> <do> <krok> [x0 y0 x1 y1]  -> .cache/trailer/probe/crop.png"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw
wd = os.path.join(ROOT, '.cache', 'trailer', 'work', sys.argv[1], 'frames')
a, b, st = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
box = tuple(int(x) for x in sys.argv[5:9]) if len(sys.argv) >= 9 else None
ims = []
for i in range(a, b + 1, st):
    im = Image.open(os.path.join(wd, '%05d.jpg' % i)).convert('RGB')
    if box: im = im.crop(box)
    ims.append((i, im))
tw = 360; th = int(tw * ims[0][1].height / ims[0][1].width); cols = 4; rows = (len(ims) + cols - 1) // cols
sh = Image.new('RGB', (cols * tw, rows * th))
for k, (i, im) in enumerate(ims):
    sh.paste(im.resize((tw, th)), ((k % cols) * tw, (k // cols) * th)); ImageDraw.Draw(sh).text(((k % cols) * tw + 4, (k // cols) * th + 4), str(i), fill=(255, 255, 0))
sh.save(os.path.join(ROOT, '.cache', 'trailer', 'probe', 'crop.png'))
