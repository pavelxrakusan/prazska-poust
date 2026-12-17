"""Náhled strategické mapy -> .cache/beta2/strategy_preview.png (sektory podle vlastníka, Vltava, mosty, metro, dominanty).

  docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/build/strategy_preview.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import strategy_lib as L  # noqa: E402
from pipeline.build import strategy_osm as O  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
import numpy as np  # noqa: E402

OUT = os.path.join(crs.ROOT, '.cache', 'beta2', 'strategy_preview.png')
COL = {'odboj': (70, 130, 220), 'syndikat': (205, 70, 70), 'klany': (225, 170, 60)}
MCOL = {'A': (0, 165, 98), 'B': (250, 200, 0), 'C': (230, 30, 30), 'D': (120, 60, 200)}
PX = 1 / 25.0


def main():
    sd = L.jload('strategy', 'sectors.json')
    ld = L.jload('strategy', 'links.json')
    lm = L.jload('strategy', 'landmarks_zones.json')
    en = L.jload('strategy', 'metro_entrances.json')
    metro = L.jload('transit', 'metro.json')
    osm = O.load()
    bb = np.array([s['bbox'] for s in sd['sectors']])
    x0, z0, x1, z1 = bb[:, 0].min() - 200, bb[:, 1].min() - 200, bb[:, 2].max() + 200, bb[:, 3].max() + 200
    W, H = int((x1 - x0) * PX), int((z1 - z0) * PX)
    img = Image.new('RGB', (W, H), (24, 28, 36))
    dr = ImageDraw.Draw(img, 'RGBA')
    font = ImageFont.load_default()

    def P(x, z):
        return ((x - x0) * PX, (z - z0) * PX)

    for s in sd['sectors']:
        c = COL[s['start_owner']]
        for poly in s['polygons']:
            for k, r in enumerate(poly):
                pts = [P(r[i], r[i + 1]) for i in range(0, len(r), 2)]
                if k == 0:
                    dr.polygon(pts, fill=c + (110,), outline=(240, 240, 240, 255))
                else:
                    dr.polygon(pts, fill=(24, 28, 36, 255), outline=(240, 240, 240, 255))
    for w in osm['vltava']:
        dr.line([P(x, z) for x, z in w['pts']], fill=(90, 170, 255, 255), width=3)
    for ln in metro['lines']:
        c = MCOL[ln['id']]
        dr.line([P(a[0], a[1]) for a in ln['axis']], fill=c + (255,), width=3)
    seg = {s['id']: s for s in ld['metro_d']['stations']}
    dd = [P(s['x'], s['z']) for s in ld['metro_d']['stations']]
    dr.line(dd, fill=MCOL['D'] + (255,), width=2)
    for p in dd:
        dr.ellipse([p[0] - 3, p[1] - 3, p[0] + 3, p[1] + 3], outline=MCOL['D'] + (255,))
    for e in en['entrances']:
        p = P(e['x'], e['z'])
        dr.rectangle([p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1], fill=(255, 255, 255, 255))
    for b in ld['bridges']:
        p = P(b['x'], b['z'])
        col = (255, 255, 255, 255) if b['crosses'] == 'vltava' else (255, 120, 255, 255)
        dr.rectangle([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], outline=col, width=2)
    for t in ld['tram']:
        a = next(s for s in sd['sectors'] if s['id'] == t['a'])
        b = next(s for s in sd['sectors'] if s['id'] == t['b'])
        dr.line([P(*a['centroid']), P(*b['centroid'])], fill=(180, 180, 180, 90), width=1)
    for s in sd['sectors']:
        p = P(*s['centroid'])
        dr.text((p[0] - 24, p[1] - 5), s['short'], fill=(255, 255, 255, 255), font=font)
    for m in lm['landmarks']:
        p = P(*m['center'])
        r = 9
        dr.polygon([(p[0], p[1] - r), (p[0] + r, p[1]), (p[0], p[1] + r), (p[0] - r, p[1])], fill=COL[m['owner']] + (255,),
                   outline=(255, 255, 255, 255))
        dr.text((p[0] + 11, p[1] - 5), m['name'], fill=(255, 255, 160, 255), font=font)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT)
    print('uloženo', OUT, img.size)


if __name__ == '__main__':
    main()
