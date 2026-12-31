"""Detektor problikávání snímků traileru (jednotlivé světlejší/tmavší snímky uprostřed záběru).

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/flicker_check.py [--frames složka] [--shots reel.json] [--thresh 18] [--jump 25]

--frames  složka s f_NNNN.jpg (výchozí docs/marketing/trailer/frames/trailer_1x1)
--shots   json scénáře (hranice záběrů = povolené skoky jasu a jména záběrů ve výpisu); bez něj se hlásí všechny skoky
--thresh  práh špičky: snímek se liší od předchozího i následujícího o víc než N (střední jas 0–255) stejným směrem (výchozí 18)
--jump    práh trvalého skoku uprostřed záběru (výchozí 25)
--lo/--hi jen snímky v rozsahu čísel (např. po částečném renderu)
Návratový kód 0 = bez nálezů, 1 = nálezy. Příčina nálezů, která tohle dřív způsobovala: Inf z w2FogH (js/32) u MSAA, viz CLAUDE.md.
"""
import os, sys, json
from PIL import Image, ImageStat

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


def main():
    d = arg('--frames', os.path.join(ROOT, 'docs', 'marketing', 'trailer', 'frames', 'trailer_1x1'))
    th = float(arg('--thresh', 18))
    jp = float(arg('--jump', 25))
    lo, hi = int(arg('--lo', 0)), int(arg('--hi', 10 ** 9))
    fs = sorted(f for f in os.listdir(d) if f.startswith('f_') and f.endswith('.jpg'))
    num = {}
    for f in fs:
        n = int(f[2:-4])
        if lo <= n <= hi:
            num[n] = os.path.join(d, f)
    starts, names = set(), []
    sp = arg('--shots')
    if sp:
        cfg = json.load(open(sp, encoding='utf-8'))
        fps, t = cfg.get('fps', 30), 0.0
        for s in cfg['shots']:
            g = int(round(t * fps))
            starts.add(g)
            names.append((g, s['id']))
            t += s['dur']

    def sid(i):
        r = None
        for g, n in names:
            if g <= i:
                r = n
        return r

    L = {}
    for n, p in num.items():
        L[n] = ImageStat.Stat(Image.open(p).convert('L').resize((64, 64))).mean[0]
    bad = 0
    ks = sorted(L)
    for n in ks:
        if n - 1 not in L or n + 1 not in L:
            continue
        a, c, e = L[n - 1], L[n], L[n + 1]
        if abs(c - a) > th and abs(c - e) > th and (c - a) * (c - e) > 0:
            print('špička  f_%04d %-6s %4.0f -> %4.0f -> %4.0f' % (n, sid(n) or '', a, c, e)); bad += 1
        elif abs(c - a) > jp and n not in starts and (n + 1) not in starts and (n - 1) not in starts:
            print('skok    f_%04d %-6s %4.0f -> %4.0f' % (n, sid(n) or '', a, c)); bad += 1
    print('snímků %d, nálezů %d' % (len(L), bad))
    sys.exit(1 if bad else 0)


main()
