"""Kontaktní arch z náhledových snímků (render.py --preview): python tools/trailer/preview_sheet.py <work-podsložka> [sloupce] [šířka]
Uloží .cache/trailer/probe/preview_<n>.png (po 9 snímcích)."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw
wd = os.path.join(ROOT, '.cache', 'trailer', 'work', sys.argv[1], 'frames')
cols = int(sys.argv[2]) if len(sys.argv) > 2 else 3
tw = int(sys.argv[3]) if len(sys.argv) > 3 else 640
files = sorted(os.listdir(wd))
out = os.path.join(ROOT, '.cache', 'trailer', 'probe'); os.makedirs(out, exist_ok=True)
per = cols * 3
for k in range(0, len(files), per):
    chunk = files[k:k + per]
    ims = []
    for f in chunk:
        im = Image.open(os.path.join(wd, f)).convert('RGB')
        ov = os.path.join(os.path.dirname(wd), 'overlay', '%05d.png' % (2 * int(f[:5])))   # titulky ve 30 fps, náhled je v 15 fps
        if os.path.exists(ov):
            o = Image.open(ov).convert('RGBA')
            im = Image.alpha_composite(im.convert('RGBA'), o.resize(im.size)).convert('RGB')
        ims.append(im)
    th = int(tw * ims[0].height / ims[0].width)
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new('RGB', (cols * tw, rows * th), (0, 0, 0))
    for i, (f, im) in enumerate(zip(chunk, ims)):
        sh.paste(im.resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
        ImageDraw.Draw(sh).text(((i % cols) * tw + 6, (i // cols) * th + 4), f, fill=(255, 255, 0))
    p = os.path.join(out, 'preview_%d.png' % (k // per))
    sh.save(p); print(p)
