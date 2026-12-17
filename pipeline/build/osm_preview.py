"""Náhled vektorových vrstev beta2 (OSM, stromy, záplavy) do .cache/beta2/osm_preview/{home,center}.png.

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/osm_preview.py [home|center|all]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import osm_vec as V  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
import numpy as np  # noqa: E402

DATA = os.path.join(crs.ROOT, 'beta2', 'data')
OUT = os.path.join(crs.ROOT, '.cache', 'beta2', 'osm_preview')

AREA_COL = {1: (178, 208, 160), 2: (196, 224, 176), 3: (206, 226, 186), 4: (214, 230, 190), 5: (238, 232, 196),
            6: (220, 226, 180), 7: (214, 222, 170), 8: (226, 224, 190), 9: (196, 214, 190), 10: (222, 218, 226),
            11: (214, 204, 196), 12: (240, 214, 210), 13: (240, 236, 226), 14: (200, 230, 210), 15: (190, 214, 170),
            16: (190, 220, 210), 17: (240, 232, 190), 18: (228, 226, 232), 19: (230, 200, 200), 20: (226, 222, 226),
            21: (236, 232, 240), 22: (214, 214, 220), 23: (240, 232, 214), 24: (246, 242, 230), 25: (234, 226, 226)}
ROAD_COL = {1: (232, 120, 90), 2: (240, 150, 100), 3: (250, 190, 110), 4: (252, 220, 130), 5: (255, 245, 170),
            6: (255, 255, 255), 7: (250, 250, 250), 8: (250, 250, 250), 9: (240, 240, 240), 10: (232, 226, 232),
            11: (190, 150, 90), 12: (230, 150, 150), 13: (200, 120, 90), 14: (230, 120, 120), 15: (110, 130, 240),
            16: (190, 150, 90), 17: (200, 200, 200), 20: (170, 170, 190), 21: (190, 190, 205)}
WATER = (165, 200, 232)


def load_tiles(dataset_dir, tx0, tz0, tx1, tz1):
    out = []
    for tz in range(tz0, tz1 + 1):
        for tx in range(tx0, tx1 + 1):
            p = os.path.join(dataset_dir, 'L1', '%d_%d.pvt' % (tx, tz))
            if os.path.exists(p):
                out.append(V.decode_tile(open(p, 'rb').read()))
    return out


def feats(tile, name):
    """Generátor (rings_world[list of (n,2)], attrs dict) pro vrstvu dlaždice."""
    L = tile['layers'].get(name)
    if not L:
        return
    q = L['quant']
    cols = {k: v for k, v in L['cols'].items()}
    for i, parts in enumerate(V.iter_features(L)):
        w = [np.stack([tile['x0'] + p[:, 0] * q, tile['z0'] + p[:, 1] * q], axis=1) for p in parts]
        yield w, {k: (L['strings'][int(v[i]) - 1] if L['coltypes'][k] == 'str' and v[i] > 0 else
                      (None if L['coltypes'][k] == 'str' else v[i])) for k, v in cols.items()}


def render(cx, cz, half, mpp, out, labels=False, flood=True):
    W = int(2 * half / mpp)
    ox, oz = cx - half, cz - half
    img = Image.new('RGB', (W, W), (232, 228, 218))
    d = ImageDraw.Draw(img, 'RGBA')
    tx0, tz0 = int((ox) // V.TILE), int((oz) // V.TILE)
    tx1, tz1 = int((cx + half) // V.TILE), int((cz + half) // V.TILE)
    osm = load_tiles(os.path.join(DATA, 'osm'), tx0, tz0, tx1, tz1)
    ipr = load_tiles(os.path.join(DATA, 'trees', 'ipr'), tx0, tz0, tx1, tz1)
    tos = load_tiles(os.path.join(DATA, 'trees', 'osm'), tx0, tz0, tx1, tz1)
    fl = load_tiles(os.path.join(DATA, 'flood'), tx0, tz0, tx1, tz1) if flood else []

    def px(p):
        return [((float(a) - ox) / mpp, (float(b) - oz) / mpp) for a, b in p]

    def poly(rings, col):
        pts = px(rings[0])
        xs = [a for a, _ in pts]
        zs = [b for _, b in pts]
        if max(xs) < 0 or max(zs) < 0 or min(xs) > W or min(zs) > W:
            return
        if len(rings) == 1:
            d.polygon(pts, fill=col)
            return
        x0, z0, x1, z1 = int(min(xs)) - 1, int(min(zs)) - 1, int(max(xs)) + 2, int(max(zs)) + 2
        x0c, z0c, x1c, z1c = max(x0, 0), max(z0, 0), min(x1, W), min(z1, W)
        if x1c <= x0c or z1c <= z0c:
            return
        m = Image.new('L', (x1c - x0c, z1c - z0c), 0)
        md = ImageDraw.Draw(m)
        md.polygon([(a - x0c, b - z0c) for a, b in pts], fill=255)
        for h in rings[1:]:
            md.polygon([(a - x0c, b - z0c) for a, b in px(h)], fill=0)
        a = col[3] if len(col) > 3 else 255
        if a < 255:
            m = m.point(lambda v: v * a // 255)
        img.paste(Image.new('RGB', m.size, col[:3]), (x0c, z0c), m)

    for t in osm:
        for rings, a in feats(t, 'areas'):
            poly(rings, AREA_COL.get(int(a['cls']), (225, 225, 225)))
    for t in osm:
        for rings, a in feats(t, 'water'):
            poly(rings, WATER)
    if flood:
        for t in fl:
            for rings, a in feats(t, 'q100'):
                poly(rings, (60, 120, 220, 70))
            for rings, a in feats(t, 'rozliv2013'):
                poly(rings, (220, 60, 60, 45))
    for t in osm:
        for rings, a in feats(t, 'waterways'):
            w = max(1.0, int(a['w']) / 10 / mpp)
            if int(a['tunnel']):
                continue
            d.line(px(rings[0]), fill=WATER, width=int(round(w)))
    # budovy navíc
    for t in osm:
        for rings, a in feats(t, 'buildings_extra'):
            poly(rings, (170, 150, 140))
    # železnice
    for t in osm:
        for rings, a in feats(t, 'rails'):
            if int(a['tunnel']) and not int(a['bridge']):
                d.line(px(rings[0]), fill=(150, 150, 150, 80), width=1)
                continue
            col = (90, 90, 90) if int(a['cls']) != 2 else (150, 60, 150)
            d.line(px(rings[0]), fill=col, width=max(1, int(1.5 / mpp)))
    # silnice: obrys, výplň; tunely světle, mosty oranžově
    roads = [(rings, a) for t in osm for rings, a in feats(t, 'roads')]
    for casing in (True, False):
        for rings, a in roads:
            c = int(a['cls'])
            w = max(1.0, int(a['w']) / 10 / mpp)
            pts = px(rings[0])
            if int(a['tunnel']) and not int(a['bridge']):
                if not casing:
                    d.line(pts, fill=(120, 120, 120, 90), width=1)
                continue
            br = int(a['bridge'])
            if casing:
                d.line(pts, fill=(200, 60, 20) if br else (150, 150, 150), width=int(round(w + (3 if br else 1.5))))
            else:
                d.line(pts, fill=(255, 190, 90) if br else ROAD_COL.get(c, (240, 240, 240)), width=int(round(w)))
    # stromy
    for t in ipr:
        L = t['layers']['trees']
        q = L['quant']
        for x, z, k in zip(L['qx'], L['qz'], L['cols']['kind']):
            X, Z = (t['x0'] + x * q - ox) / mpp, (t['z0'] + z * q - oz) / mpp
            if 0 <= X < W and 0 <= Z < W:
                col = (30, 110, 40, 200) if k == 1 else (90, 150, 40, 200)
                r = 1.0 if mpp >= 1.5 else 2.0
                d.ellipse((X - r, Z - r, X + r, Z + r), fill=col)
    for t in tos:
        L = t['layers'].get('trees')
        if L:
            q = L['quant']
            for x, z in zip(L['qx'], L['qz']):
                X, Z = (t['x0'] + x * q - ox) / mpp, (t['z0'] + z * q - oz) / mpp
                if 0 <= X < W and 0 <= Z < W:
                    d.ellipse((X - 1.5, Z - 1.5, X + 1.5, Z + 1.5), fill=(0, 80, 160, 220))
        for rings, a in feats(t, 'tree_rows'):
            d.line(px(rings[0]), fill=(0, 100, 30, 200), width=2)
    # POI
    font = ImageFont.load_default(size=22 if labels else 12)
    for t in osm:
        for rings, a in feats(t, 'poi'):
            X, Z = px(rings[0])[0]
            if not (0 <= X < W and 0 <= Z < W):
                continue
            c = int(a['cls'])
            col = {9: (200, 30, 30), 1: (20, 20, 160), 2: (160, 20, 160), 3: (200, 0, 0)}.get(c, (80, 80, 80))
            d.ellipse((X - 4, Z - 4, X + 4, Z + 4), fill=col)
            if labels and a['name'] and c in (1, 2, 3, 6, 7, 9, 10, 11, 15):
                d.text((X + 6, Z - 8), a['name'], fill=col, font=font)
    img.save(out)
    print('  ', out, img.size, os.path.getsize(out) // 1024, 'kB')


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else 'all'
    os.makedirs(OUT, exist_ok=True)
    if which in ('home', 'all'):
        render(0.0, 0.0, 4000.0, 2.0, os.path.join(OUT, 'home.png'))
    if which in ('center', 'all'):
        x, z = crs.lonlat_to_world(14.4208, 50.0875)
        render(float(x), float(z), 1000.0, 0.5, os.path.join(OUT, 'center.png'), labels=True)


if __name__ == '__main__':
    main()
