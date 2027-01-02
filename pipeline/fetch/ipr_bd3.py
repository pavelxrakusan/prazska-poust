"""IPR Praha „3D model budov“ (BD3, LOD2, 3D shapefile po mapových listech SM5) -> .cache/beta2/ipr_bd3/ (pro pipeline/build/ipr_roofs.py).

Zdroj: položky ArcGIS Online vlastníka `opendatapraha` (`BD3_Prah_X-Y_shp`, ZIP s .shp/.dbf v S-JTSK EPSG:5514, výšky Bpv).
Licence CC BY 4.0 podle podmínek otevřených dat IPR Praha, atribuce „data base © IPR Praha“ (položky samotné mají licenseInfo prázdné,
katalog „Budovy 3D“ uvádí „CC BY“; před vydáním ověřit u IPR, že platí i pro BD3 shapefile).
Nic z toho nepatří do gitu (.cache/).

List Praha X-Y: X = sloupec, roste na ZÁPAD (6 = E -742 500…-740 000, 7 = -745 000…-742 500, 8 = -747 500…-745 000),
Y = řada, roste na jih (1 = N -1 042 000…-1 044 000, 2 = -1 044 000…-1 046 000). Centrum = 7-1, 7-2, 6-1, 6-2.

Postup pro každý list (funkce ensure):
  1. rozbalené .shp/.dbf už leží v .cache/beta2/ipr_bd3/sXY/ nebo ve starší složce demo .cache/ipr/centrum/raw/sXY/ -> použije se (nic se nestahuje),
  2. ZIP už leží (cache nebo demo složka) -> ověří se sha256 (u známých listů) a rozbalí se jen .shp a .dbf,
  3. jinak se ZIP stáhne (slušně, jeden proud, User-Agent jako ostatní fetch skripty), ověří se sha256 a rozbalí se.
sha256 se ukládá do source.json v cache (u listů mimo tabulku KNOWN se jen zapíše, není s čím porovnat).

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/fetch/ipr_bd3.py [--sheets 7-1,7-2,6-1,6-2]
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net as N  # noqa: E402

ROOT = N.ROOT
CACHE = N.layer_dir('ipr_bd3')
LEGACY = os.path.join(ROOT, '.cache', 'ipr', 'centrum', 'raw')      # demo 2026-12-30 (zip i rozbalené sXY)
DEFAULT_SHEETS = '7-1,7-2,6-1,6-2'
ITEM_URL = 'https://www.arcgis.com/sharing/rest/content/items/%s/data'
SEARCH_URL = 'https://www.arcgis.com/sharing/rest/search?q=owner:opendatapraha%%20title:BD3_Prah_%s_shp&num=10&f=json'

# list -> (id položky ArcGIS, velikost ZIP v B, sha256 ZIP nebo None). Čtyři listy centra jsou zapsané v .cache/ipr/centrum/raw/ZDROJ.txt.
KNOWN = {
    '7-1': ('bd7430489e404729b49b1f549fc3a323', 120245371, '27d3a01358d346523d7884b7d11063a923ab10f6445baf9ce5dae1c27a7c682f'),
    '7-2': ('3e50ef0f460e4ee7a0e86b62af303875', 89428411, '34ea64d1dc194ed692a59bfc7f3bc46f63d84b35d0d75c9edee25393a141c292'),
    '6-1': ('70975fc2999e4af7a0584b23be2c8e4d', 107525378, '7686a1be632e55b5da12366d3edbb12021483ce2e0ec761222edf2867d0df106'),
    '6-2': ('06d5d09af2d040249bba6b38c4813c3c', 138340828, '39263bb2471c940f33f6d5bab6f710ccf3b7e1fe6af7908bedc029753cc73732'),
    # rozšíření (id z hledání v katalogu, velikosti z metadat položek, sha256 se zapíše při prvním stažení)
    '5-1': ('b511f7d05c06423a8df4f6aab7e54a33', None, None),
    '5-2': ('f1d97ffc48314c7eb41bd1f65adfc16e', None, None),
    '6-0': ('6cb8ea4959334b27848420b2bc97aff3', None, None),
    '7-0': ('189497535778464db9db4e8903f5422e', None, None),
    '8-2': ('a8978dd720fb4d6f91892083b5af9fcc', None, None),
    '8-3': ('7dd336c1bf51436ab7ec5b4ca5f53ef7', None, None),
}


def sheet_list(s):
    out = []
    for p in s.split(','):
        p = p.strip()
        if not p:
            continue
        a, b = p.split('-')
        out.append('%d-%d' % (int(a), int(b)))
    return out


def sheet_world_bbox(sheet):
    """Svět W2 (x východ, z jih): (x0, z0, x1, z1) listu SM5 Praha X-Y."""
    c, r = (int(v) for v in sheet.split('-'))
    e0 = -740000.0 - 2500.0 * (c - 5)
    n_hi = -1042000.0 - 2000.0 * (r - 1)
    return (e0 + 744000.0, -(n_hi + 1054000.0), e0 + 2500.0 + 744000.0, -(n_hi - 2000.0 + 1054000.0))


def base_name(sheet):
    return 'BD3_Prah' + sheet.replace('-', '')


def has_shp(d, sheet):
    b = os.path.join(d, base_name(sheet))
    return os.path.exists(b + '.shp') and os.path.exists(b + '.dbf')


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def item_id(sheet):
    if sheet in KNOWN:
        return KNOWN[sheet][0]
    d = json.loads(N.http(SEARCH_URL % sheet))
    for r in d.get('results', []):
        if r.get('title') == 'BD3_Prah_%s_shp' % sheet:
            return r['id']
    raise SystemExit('list %s: položka BD3_Prah_%s_shp nenalezena v katalogu' % (sheet, sheet))


def download(url, dst):
    """Streamované stažení do dst (přes .part), slušné hlavičky, retry."""
    last = None
    for k in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': N.UA})
            with urllib.request.urlopen(req, timeout=N.TIMEOUT) as r, open(dst + '.part', 'wb') as f:
                while True:
                    blk = r.read(1 << 20)
                    if not blk:
                        break
                    f.write(blk)
            os.replace(dst + '.part', dst)
            return
        except Exception as ex:  # noqa: BLE001
            last = ex
            print('  stažení selhalo (%s), pokus %d' % (ex, k + 1), flush=True)
            time.sleep(4 * (2 ** k))
    raise SystemExit('stažení %s selhalo: %s' % (url, last))


def ensure(sheet):
    """Vrátí složku s BD3_PrahXY.shp/.dbf (a zapíše sha256 do source.json). Nestahuje, co už leží."""
    sd = 's' + sheet.replace('-', '')
    for root in (CACHE, LEGACY):
        d = os.path.join(root, sd)
        if has_shp(d, sheet):
            return d
    name = 'BD3_Prah_%s.zip' % sheet
    zp = None
    for root in (CACHE, LEGACY):
        if os.path.exists(os.path.join(root, name)):
            zp = os.path.join(root, name)
            break
    known = KNOWN.get(sheet)
    if zp is None:
        zp = os.path.join(CACHE, name)
        print('stahuji list %s ...' % sheet, flush=True)
        download(ITEM_URL % item_id(sheet), zp)
    sha = sha256_file(zp)
    if known and known[2] and sha != known[2]:
        raise SystemExit('list %s: sha256 %s nesedí s očekávaným %s (%s)' % (sheet, sha, known[2], zp))
    if known and known[1] and os.path.getsize(zp) != known[1]:
        raise SystemExit('list %s: velikost %d nesedí s očekávanou %d' % (sheet, os.path.getsize(zp), known[1]))
    d = os.path.join(CACHE, sd)
    os.makedirs(d, exist_ok=True)
    try:
        z = zipfile.ZipFile(zp)
    except zipfile.BadZipFile:
        os.remove(zp)   # poškozené stažení smazat, příště se stáhne znovu
        raise SystemExit('list %s: poškozený ZIP (smazán, spusť znovu)' % sheet)
    with z:
        for nm in z.namelist():
            if nm.lower().endswith(('.shp', '.dbf', '.prj', '.cpg')) and os.path.basename(nm) == nm:
                z.extract(nm, d)
    if not has_shp(d, sheet):
        raise SystemExit('list %s: ZIP neobsahuje %s.shp/.dbf' % (sheet, base_name(sheet)))
    src = os.path.join(CACHE, 'source.json')
    j = {}
    if os.path.exists(src):
        with open(src) as f:
            j = json.load(f)
    j[sheet] = {'item': item_id(sheet), 'zip_bytes': os.path.getsize(zp), 'zip_sha256': sha}
    with open(src, 'w') as f:
        json.dump(j, f, indent=1)
    return d


def sheet_info(sheet):
    """Záznam o listu pro manifest: id položky, velikost a sha256 ZIPu (známé z tabulky, jinak ze source.json)."""
    k = KNOWN.get(sheet)
    out = {'sheet': sheet, 'item': k[0] if k else None}
    if k and k[1]:
        out['zip_bytes'] = k[1]
    if k and k[2]:
        out['zip_sha256'] = k[2]
    src = os.path.join(CACHE, 'source.json')
    if os.path.exists(src):
        j = json.load(open(src)).get(sheet)
        if j:
            out.setdefault('zip_bytes', j['zip_bytes'])
            out.setdefault('zip_sha256', j['zip_sha256'])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--sheets', default=DEFAULT_SHEETS, help='listy SM5 X-Y oddělené čárkou (výchozí centrum %s)' % DEFAULT_SHEETS)
    a = ap.parse_args()
    for s in sheet_list(a.sheets):
        d = ensure(s)
        b = os.path.join(d, base_name(s))
        print('list %s: %s (%.1f MB shp, %.1f MB dbf)' % (s, d, os.path.getsize(b + '.shp') / 1e6, os.path.getsize(b + '.dbf') / 1e6), flush=True)


if __name__ == '__main__':
    main()
