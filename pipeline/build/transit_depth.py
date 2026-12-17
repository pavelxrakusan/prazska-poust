"""Hloubky a typ stanic metra z cs.wikipedia (infobox „Infobox - stanice metra“, pole typ, hloubka).

Stáhne seznam stanic a články jednotlivých stanic do .cache/beta2/transit_src/wiki/ (mimo git) a zapíše
.cache/beta2/transit_src/depths.json: { název stanice: {typ, hloubka_m, clanek} }.
Hodnoty jsou fakta (jednotlivá čísla), zdroj se uvádí v README; text článků se nepřebírá.
Slušnost: pauza 1,2 s, User-Agent bez osobních údajů, cache.

  python pipeline/build/transit_depth.py
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402

SRC = os.path.join(crs.ROOT, '.cache', 'beta2', 'transit_src')
WIKI = os.path.join(SRC, 'wiki')
UA = 'prazska-poust-pipeline/1.0 (open data hobby game)'
LIST_TITLE = 'Seznam stanic pražského metra'
OVERRIDE = {'Budějovická': 9.0}   # v článku jen v textu („hluboko je 9 metrů“)


def get_raw(title):
    os.makedirs(WIKI, exist_ok=True)
    fn = os.path.join(WIKI, re.sub(r'[^\w.-]+', '_', title) + '.wiki')
    if os.path.exists(fn):
        return open(fn, encoding='utf8').read()
    url = 'https://cs.wikipedia.org/w/index.php?title=%s&action=raw' % urllib.parse.quote(title.replace(' ', '_'))
    last = None
    for wait in (0, 6, 15, 40):
        time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            body = urllib.request.urlopen(req, timeout=60).read().decode('utf8')
            open(fn, 'w', encoding='utf8').write(body)
            time.sleep(1.2)
            return body
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError('wiki %s: %s' % (title, last))


def infobox_field(txt, key):
    m = re.search(r'^\s*\|\s*%s\s*=\s*([^\n|]*)' % re.escape(key), txt, re.M)
    return m.group(1).strip() if m else ''


def load():
    lst = get_raw(LIST_TITLE)
    titles = sorted(set(re.findall(r'\[\[([^\]|]+ \(stanice metra\))\|', lst)))
    out = {}
    for t in titles:
        txt = get_raw(t)
        name = infobox_field(txt, 'název') or t.split(' (')[0]
        typ = infobox_field(txt, 'typ')
        h = infobox_field(txt, 'hloubka').replace('&nbsp;', ' ').replace(',', '.')
        rec = {'clanek': t, 'typ': typ}
        if 'Linka' in h:   # přestupní stanice: hloubka zvlášť pro každou linku
            per = {l: float(n) for l, n in re.findall(r"Linka ([ABC]):'''\s*([\d.]+)", h)}
            rec['hloubka_linky_m'] = per
            rec['typ_linky'] = {l: ty.strip() for l, ty in re.findall(r"Linka ([ABC]):'''\s*([^<']+)", typ)}
            rec['hloubka_m'] = max(per.values()) if per else None
        else:
            m = re.match(r'[\d.]+', h)
            rec['hloubka_m'] = float(m.group(0)) if m else None
        if rec['hloubka_m'] is None and name in OVERRIDE:
            rec['hloubka_m'] = OVERRIDE[name]
            rec['hloubka_zdroj'] = 'text článku (infobox bez hloubky)'
        out[name] = rec
    return out


if __name__ == '__main__':
    d = load()
    os.makedirs(SRC, exist_ok=True)
    json.dump(d, open(os.path.join(SRC, 'depths.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1, sort_keys=True)
    miss = [k for k, v in d.items() if v['hloubka_m'] is None]
    print('stanic:', len(d), 'bez hloubky:', miss)
