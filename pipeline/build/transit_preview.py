"""Náhled dopravy: .cache/beta2/transit_preview/metro.png (hranice MČ, tramvaje, linky A/B/C, trasa D čárkovaně, stanice).

  python pipeline/build/transit_preview.py
"""
import json
import math
import unicodedata
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

DATA = os.path.join(crs.ROOT, 'beta2', 'data')
OUT = os.path.join(crs.ROOT, '.cache', 'beta2', 'transit_preview')
W = 2600
PAD = 40


def asc(t):
    """Výchozí písmo PIL nemá diakritiku: v náhledu se popisky převedou na ASCII."""
    return unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode()


def main():
    sec = json.load(open(os.path.join(DATA, 'sectors', 'sectors.json'), encoding='utf8'))
    metro = json.load(open(os.path.join(DATA, 'transit', 'metro.json'), encoding='utf8'))
    d = json.load(open(os.path.join(DATA, 'transit', 'osm', 'metro_d.json'), encoding='utf8'))
    tram = json.load(open(os.path.join(DATA, 'transit', 'tram.json'), encoding='utf8'))
    x0 = min(s['bbox'][0] for s in sec['sectors'])
    z0 = min(s['bbox'][1] for s in sec['sectors'])
    x1 = max(s['bbox'][2] for s in sec['sectors'])
    z1 = max(s['bbox'][3] for s in sec['sectors'])
    k = (W - 2 * PAD) / (x1 - x0)
    H = int((z1 - z0) * k) + 2 * PAD
    im = Image.new('RGB', (W, H), (246, 244, 238))
    dr = ImageDraw.Draw(im)
    try:
        font = ImageFont.load_default(size=14)
        fsm = ImageFont.load_default(size=11)
    except TypeError:
        font = fsm = ImageFont.load_default()

    def P(x, z):
        return (PAD + (x - x0) * k, PAD + (z - z0) * k)

    for s in sec['sectors']:
        for poly in s['polygons']:
            for ring in poly:
                pts = [P(ring[i], ring[i + 1]) for i in range(0, len(ring), 2)]
                dr.line(pts + [pts[0]], fill=(170, 170, 165), width=2)
        cx, cz = P(*s['centroid'])
        dr.text((cx, cz), asc(s['short'].replace('Praha-', '').replace('Praha ', 'P')), fill=(150, 150, 145), font=fsm, anchor='mm')
    for ln in tram['lines']:
        if ln['night']:
            continue
        dr.line([P(x, z) for x, z in ln['shape']], fill=(205, 175, 175), width=2)
    for L in metro['lines']:
        col = L['color']
        dr.line([P(a[0], a[1]) for a in L['axis']], fill=col, width=7)
    # D čárkovaně
    ax = d['axis']
    pts = [P(a[0], a[1]) for a in ax]
    acc = 0.0
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if int(acc // 14) % 2 == 0:
            dr.line([a, b], fill=(0, 114, 188), width=7)
        acc += L
    for dep in d['depot']:
        dr.line([P(a, b) for a, b in dep['xz']], fill=(0, 114, 188), width=2)
    for s in metro['stations']:
        x, y = P(s['x'], s['z'])
        r = 9 if s['transfer'] else 6
        dr.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255), outline=(20, 20, 20), width=3)
        if s['closed_in_gtfs']:
            dr.line([x - r, y - r, x + r, y + r], fill=(200, 0, 0), width=3)
        dr.text((x + r + 3, y - 8), asc(s['name']), fill=(20, 20, 20), font=fsm)
    for s in d['stations']:
        x, y = P(s['x'], s['z'])
        dr.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(255, 255, 255), outline=(0, 114, 188), width=3)
        dr.text((x + 10, y - 8), asc(s['name']) + ' (D)', fill=(0, 80, 150), font=fsm)
    dr.rectangle([PAD, PAD, PAD + 560, PAD + 150], fill=(255, 255, 255), outline=(120, 120, 120))
    ty = PAD + 10
    for text, col in (('Linka A', '#00A562'), ('Linka B', '#F8B322'), ('Linka C', '#CF003D'), ('Linka D (ve vystavbe, carkovane)', '#0072BC')):
        dr.line([PAD + 12, ty + 8, PAD + 60, ty + 8], fill=col, width=7)
        dr.text((PAD + 72, ty), text, fill=(20, 20, 20), font=font)
        ty += 24
    dr.text((PAD + 12, ty), 'Zdroje: PID/ROPID CC BY 4.0; OSM ODbL; IPR Praha CC BY 4.0', fill=(90, 90, 90), font=fsm)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, 'metro.png')
    im.save(path)
    print(path, im.size)


if __name__ == '__main__':
    main()
