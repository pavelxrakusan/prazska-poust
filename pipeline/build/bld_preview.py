"""Kontrolní obrázky střech z dlaždic budov: mapa shora (barva = typ střechy, čára = hřeben, orámování = záložní výška)
a detail se třemi panely (typy střech | výška hřebene | rastr IPR).

  python pipeline/build/bld_preview.py --src .cache/beta2/bld_home --out .cache/beta2/bld_preview [--cx 0 --cz 0 --size 500]
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import bld_io, bld_raster  # noqa: E402
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

COL = {0: (120, 150, 190), 1: (240, 150, 40), 2: (210, 60, 50), 3: (60, 170, 90), 4: (150, 90, 200), 5: (235, 215, 60)}


def load_all(src, box=None):
    man = json.load(open(os.path.join(src, 'manifest.json'), encoding='utf8'))
    out = []
    for tx, tz, *_ in man['tiles']:
        T = crs.tile_size(1)
        if box and (tx * T > box[2] or (tx + 1) * T < box[0] or tz * T > box[3] or (tz + 1) * T < box[1]):
            continue
        d = bld_io.decode_tile(open(os.path.join(src, 'L1', '%d_%d.bin' % (tx, tz)), 'rb').read())
        out.append(d)
    return out


def draw(d_list, box, scale, panel='type', rast=None):
    x0, z0, x1, z1 = box
    w, h = int((x1 - x0) * scale), int((z1 - z0) * scale)
    img = Image.new('RGB', (w, h), (28, 30, 34))
    if panel == 'raster':
        i0 = int(math.floor(x0 + bld_raster.PX_X)); j0 = int(math.floor(z0 + bld_raster.PX_Z))
        i1 = int(math.ceil(x1 + bld_raster.PX_X)); j1 = int(math.ceil(z1 + bld_raster.PX_Z))
        win, _ = rast.window(i0, j0, i1, j1)
        a = np.clip(win.astype(np.float64) * 0.1 / 40.0, 0, 1)
        g = (a ** 0.7 * 255).astype(np.uint8)
        im = Image.fromarray(g, 'L').resize((w, h), Image.NEAREST).convert('RGB')
        img = im
    dr = ImageDraw.Draw(img)
    for d in d_list:
        for rec, rings in zip(d['rec'], d['rings']):
            xs = np.concatenate([r[:, 0] for r in rings]); zs = np.concatenate([r[:, 1] for r in rings])
            if xs.max() < x0 or xs.min() > x1 or zs.max() < z0 or zs.min() > z1:
                continue
            t = int(rec['roof'])
            if panel == 'height':
                v = int(min(255, 40 + rec['ridge'] * 0.1 * 6))
                fill = (v, v, v)
            elif panel == 'type':
                fill = COL[t]
            else:
                fill = None
            for r in rings:
                pts = [((x - x0) * scale, (z - z0) * scale) for x, z in r]
                if fill:
                    dr.polygon(pts, fill=fill, outline=(0, 0, 0) if rec['hsrc'] == 0 else (255, 255, 255))
                else:
                    dr.polygon(pts, outline=COL[t])
            if panel != 'height' and t in (1, 2, 3, 4):
                ang = rec['azim'] / 256 * 2 * math.pi
                cx = rec['cx'] * 0.1 + d['tx'] * crs.tile_size(1); cz = rec['cz'] * 0.1 + d['tz'] * crs.tile_size(1)
                ra = rec['ridge_len'] * 0.05 if t != 1 else rec['rect_a'] * 0.1
                ra = max(ra, 0.5)
                dxv, dzv = math.cos(ang), math.sin(ang)
                if t == 1:   # šipka vzestupu
                    p1 = (cx - dxv * ra * 0.5, cz - dzv * ra * 0.5); p2 = (cx + dxv * ra * 0.5, cz + dzv * ra * 0.5)
                else:
                    off = rec['ridge_off'] * 0.1
                    nx, nz = -dzv, dxv
                    mx, mz = cx + nx * off, cz + nz * off
                    p1 = (mx - dxv * ra, mz - dzv * ra); p2 = (mx + dxv * ra, mz + dzv * ra)
                dr.line([((p1[0] - x0) * scale, (p1[1] - z0) * scale), ((p2[0] - x0) * scale, (p2[1] - z0) * scale)], fill=(0, 0, 0), width=max(1, int(scale)))
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='.cache/beta2/bld_home')
    ap.add_argument('--out', default='.cache/beta2/bld_preview')
    ap.add_argument('--cx', type=float, default=0.0)
    ap.add_argument('--cz', type=float, default=0.0)
    ap.add_argument('--size', type=float, default=500.0)
    ap.add_argument('--name', default='detail')
    ap.add_argument('--home', action='store_true', help='celý domácí výřez 8 x 8 km')
    args = ap.parse_args()
    src = os.path.join(crs.ROOT, args.src) if not os.path.isabs(args.src) else args.src
    out = os.path.join(crs.ROOT, args.out) if not os.path.isabs(args.out) else args.out
    os.makedirs(out, exist_ok=True)
    if args.home:
        box = (-4000.0, -4000.0, 4000.0, 4000.0)
        dl = load_all(src, box)
        draw(dl, box, 0.5).save(os.path.join(out, 'home_roofs.png'))
        print('home_roofs.png')
    h = args.size / 2
    box = (args.cx - h, args.cz - h, args.cx + h, args.cz + h)
    dl = load_all(src, box)
    rast = bld_raster.RasterStore()
    sc = 1000.0 / args.size
    a = draw(dl, box, sc, 'type')
    b = draw(dl, box, sc, 'height')
    c = draw(dl, box, sc, 'raster', rast)
    W = a.width
    im = Image.new('RGB', (W * 3 + 20, a.height), (0, 0, 0))
    im.paste(a, (0, 0)); im.paste(b, (W + 10, 0)); im.paste(c, (2 * W + 20, 0))
    im.save(os.path.join(out, args.name + '.png'))
    print(args.name + '.png', im.size)


if __name__ == '__main__':
    main()
