#!/usr/bin/env python3
"""Kontrola orientace ortofota: překryje silnice (červeně) a obrysy budov (žlutě) z map.json na assets/map/ortho_4096.jpg.
Výstup do .cache/sdd/faze5/A/ (celek + výřezy). Použití: python tools/ortho_overlay.py"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _mapgeo import ROOT, HALF
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = None

OUT = os.path.join(ROOT, '.cache', 'sdd', 'faze5', 'A')
os.makedirs(OUT, exist_ok=True)
j = json.load(open(os.path.join(ROOT, 'map.json'), encoding='utf-8'))
im = Image.open(os.path.join(ROOT, 'assets', 'map', 'ortho_4096.jpg')).convert('RGB')
N = im.size[0]
S = N / (2 * HALF)


def px(x, z):
    return ((x + HALF) * S, (z + HALF) * S)


def draw_on(img, scale, ox, oz, w_m):
    """Překryv na výřezu (ox,oz = levý horní roh v metrech, w_m = šířka); img už je zvětšený na scale px/m."""
    d = ImageDraw.Draw(img)
    for r in j['r']:
        if r[0] > 3:
            continue
        c = r[2]
        pts = [((c[k] - ox) * scale, (c[k + 1] - oz) * scale) for k in range(0, len(c), 2)]
        d.line(pts, fill=(255, 30, 30), width=2 if r[0] <= 1 else 1)
    for b in j['b']:
        c = b[2]
        pts = [((c[k] * 0.5 - ox) * scale, (c[k + 1] * 0.5 - oz) * scale) for k in range(0, len(c), 2)]
        if pts and 0 <= pts[0][0] <= img.size[0] and 0 <= pts[0][1] <= img.size[1]:
            d.line(pts + [pts[0]], fill=(255, 230, 0), width=1)


def crop(name, cx, cz, w_m, out_px=1600):
    ox, oz = cx - w_m / 2, cz - w_m / 2
    box = (int((ox + HALF) * S), int((oz + HALF) * S), int((ox + w_m + HALF) * S), int((oz + w_m + HALF) * S))
    sub = im.crop(box).resize((out_px, out_px), Image.LANCZOS)
    draw_on(sub, out_px / w_m, ox, oz, w_m)
    sub.save(os.path.join(OUT, name))
    print('uloženo', name)


crop('overlay_modrany.png', -700, -1000, 1000)     # Modřany: sídliště, cukrovar
crop('overlay_tocna.png', 0, 400, 1000)           # letiště Točná
crop('overlay_sw.png', -3300, 3300, 1000)          # okraj mapy (JZ)
crop('overlay_ne.png', 3300, -3300, 1000)          # okraj mapy (SV)
full = im.resize((2048, 2048), Image.LANCZOS)
draw_on(full, 2048 / (2 * HALF), -HALF, -HALF, 2 * HALF)
full.save(os.path.join(OUT, 'overlay_full.png'))
print('uloženo overlay_full.png')
