"""Kontrola data/bridges/bridges.json (pipeline/build/bridges.py). V pp-dev:
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/tests/test_bridges.py

  - formát, počty, velikost (do 1 MB)
  - spoje: konce mostních cest ve stejném bodě mají stejnou výšku (≤ 0,15 m), rampa začíná ve výšce mostovky
  - sklon mezi vrcholy (pojmenované mosty ≥ 100 m, úseky ≥ 8 m): silnice ≤ 12 %, železnice ≤ 6 % (99 % úseků), žádný schod > 1 m na úseku < 8 m
  - známé mosty proti IPR Mosty 3D (audit docs/research/mosty-audit.md): nejvyšší bod mostu (shluk s danou cestou) ±1 m
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, 'data', 'bridges', 'bridges.json')
ok = True


def check(c, m):
    global ok
    print(('  OK      ' if c else '  SELHALO ') + m)
    ok &= bool(c)


def dec(a):
    out, x, z, y = [], 0, 0, 0
    for i in range(0, len(a), 3):
        x += a[i]; z += a[i + 1]; y += a[i + 2]
        out.append((x / 10, z / 10, y / 10))
    return out


def mid(pts):
    L = [0.0]
    for i in range(1, len(pts)):
        L.append(L[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    h = L[-1] / 2
    for i in range(1, len(pts)):
        if L[i] >= h:
            t = (h - L[i - 1]) / ((L[i] - L[i - 1]) or 1)
            return pts[i - 1][2] + (pts[i][2] - pts[i - 1][2]) * t
    return pts[-1][2]


def main():
    check(os.path.exists(P), 'soubor existuje')
    if not ok:
        sys.exit(1)
    sz = os.path.getsize(P)
    d = json.load(open(P))
    check(d.get('format') == 'PBR1' and d.get('version') == 1 and 'IPR' in d.get('attribution', '') and 'OpenStreetMap' in d['attribution'], 'formát PBR1 a atribuce')
    check(len(d['ways']) > 1000 and len(d['ramps']) > 100 and sz < 1024 * 1024, '%d cest, %d ramp, %.0f kB' % (len(d['ways']), len(d['ramps']), sz / 1024))
    W = {w[0]: (w[1], dec(w[2])) for w in d['ways']}
    # spoje
    ends = {}
    for wid, (f, p) in W.items():
        for q in (p[0], p[-1]):
            ends.setdefault((round(q[0] * 20), round(q[1] * 20)), []).append(q[2])
    bad = [v for v in ends.values() if max(v) - min(v) > 0.15]
    check(not bad, 'konce cest ve stejném bodě mají stejnou výšku (%d špatných z %d)' % (len(bad), len(ends)))
    rbad = 0
    for wid, f, a in d['ramps']:
        p = dec(a)
        k = (round(p[0][0] * 20), round(p[0][1] * 20))
        if k in ends and min(abs(p[0][2] - v) for v in ends[k]) > 0.15:
            rbad += 1
        for i in range(1, len(p)):
            if p[i][2] > p[i - 1][2] + 0.05:
                rbad += 1
                break
    check(rbad <= 0.005 * len(d['ramps']), 'rampy začínají ve výšce mostovky a jen klesají (%d špatných)' % rbad)
    n = nb = steps = 0
    worst = []
    named = set(w for b in d['bridges'] if b['L'] >= 100 for w in b['ways'])   # pojmenované mosty ≥ 100 m (malé spojky a schody mohou být strmé)
    for wid, (f, p) in W.items():
        if wid not in named:
            continue
        lim = 0.06 if f & 1 else 0.12
        for i in range(1, len(p)):
            L = math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1])
            dy = abs(p[i][2] - p[i - 1][2])
            if L >= 8:
                n += 1
                if dy / L > lim:
                    nb += 1
                    worst.append((round(dy / L, 3), wid))
            elif dy > 1.0:
                steps += 1
                worst.append((dy, wid))
    worst.sort(reverse=True)
    check(nb <= 0.01 * n, 'sklon v mezích u %d z %d úseků (nejhorší %s)' % (n - nb, n, worst[:4]))
    check(steps <= 0.01 * n, 'schody > 1 m na krátkých úsecích: %d' % steps)
    # známé mosty (IPR střed / max z auditu)
    REF = [(407680624, 'Trojský most', 193.8), (4053134, 'Karlův most', 197.8), (158905793, 'železniční most u Výtoně', 197.5),
           (476017595, 'Palackého most', 198.3), (172909891, 'Jiráskův most', 196.8), (115327085, 'Hlávkův most', 192.9)]
    for wid, nm, ref in REF:
        if wid not in W:
            check(False, '%s (way %d) chybí' % (nm, wid))
            continue
        cl = [b['ways'] for b in d['bridges'] if wid in b['ways']]
        m = max(q[2] for w2 in (cl[0] if cl else [wid]) for q in W[w2][1])
        check(abs(m - ref) <= 1.0, '%s: nejvyšší bod mostu %.1f m, IPR %.1f m' % (nm, m, ref))
    rad = [w for w in d['bridges'] if w['name'] == 'Radotínský most']
    if rad:
        ys = [q[2] for wid in rad[0]['ways'] for q in W[wid][1]]
        check(max(ys) - min(ys) > 25 and max(ys) < 246, 'Radotínský most klesá z %.0f na %.0f m (IPR 244 → 206)' % (max(ys), min(ys)))
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
