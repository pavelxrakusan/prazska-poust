"""Záběry pro náhledy dominanty z Mapy Prahy (tools/trailer/capture.py, scéna mapa, --stills).

    python3 tools/blender/dominanty/shots.py tyn pred      # -> .cache/dominanty/tyn_pred.json
    docker compose -f docker/compose.yml -p pp-dev exec -T -e CHROME_ARGS=--disable-dev-shm-usage pp-dev python tools/trailer/capture.py \
        --stills --st a --aspect 16x9 --scale 0.6667 --shots .cache/dominanty/tyn_pred.json --out docs/marketing/dominanty

Snímky: <id>_<tag>_<pohled>_a.jpg. Pohledy jsou v metrech od origin dominanty (manifest), výška nad terénem (AGL).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))

# pohled: (posun kamery dx, dz od cíle, výška kamery AGL, cíl dx, dz od origin, výška cíle AGL, fov)
# Pozor: výška cíle je nad hCam (Mapa Prahy počítá i budovy a dominanty), cíl proto dávej na volné místo (náměstí).
VIEWS = {
    'tyn': {
        '300': (-250, 62, 95, -45, 6, 0, 32),        # od západu (nad Starým Městem), ~300 m; cíl nad náměstím (hCam = terén)
        '600': (-520, 270, 190, -2, -2, 34, 26),      # ~600 m od jihozápadu
        '120': (-116, 22, 24, -10, -2, 40, 52),       # nízko z náměstí, ~120 m
        '300v': (250, -150, 110, 10, -4, 30, 32),     # od severovýchodu (loď, opěráky, presbytář)
    },
}
ENV = {'doy': 172, 'tod': 0.63, 'sand': 0.0}


def main():
    lid, tag = sys.argv[1], sys.argv[2]
    only = sys.argv[3].split(',') if len(sys.argv) > 3 else None
    man = json.load(open(os.path.join(ROOT, 'data', 'landmarks', 'manifest.json'), encoding='utf8'))
    e = next(x for x in man['landmarks'] if x['id'] == lid)
    ox, oz = e['origin'][0], e['origin'][2]
    shots = []
    for k, (dx, dz, h, tx, tz, th, fov) in VIEWS[lid].items():
        if only and k not in only:
            continue
        t = [round(ox + tx, 1), round(oz + tz, 1), th]
        p = [round(t[0] + dx, 1), round(t[1] + dz, 1), h]
        shots.append({'id': '%s_%s_%s' % (lid, tag, k), 'title': '%s %s %s' % (lid, tag, k), 'scene': 'mapa', 'dur': 0.1,
                      'cut': 'hard', 'env': ENV, 'cam': [{'t': 0.0, 'p': p, 'l': t, 'fov': fov}]})
    cfg = {'fps': 30, 'ss': 1, 'mb': 1, 'hide_star': True, 'scenes': {'mapa': {'kind': 'mapa'}}, 'shots': shots}
    out = os.path.join(ROOT, '.cache', 'dominanty')
    os.makedirs(out, exist_ok=True)
    p = os.path.join(out, '%s_%s.json' % (lid, tag))
    json.dump(cfg, open(p, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print(p)


if __name__ == '__main__':
    main()
