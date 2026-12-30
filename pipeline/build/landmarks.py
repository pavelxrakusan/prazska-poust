"""Věrné 3D modely pražských dominant -> beta2/data/landmarks/<id>.glb + manifest.json (+ README.md).

Zdroje (každá dominanta má jeden, licence se v jednom souboru nemíchají):
  A  IPR Praha „Budovy 3D“ a „Mosty 3D“ (I3S, Draco; fotogrammetrický model LOD2 se střechami, bez textur),
     data base © IPR Praha, CC BY 4.0. Stahuje pipeline/fetch/ipr_3d.py, dekóduje landmarks_ipr.py.
  B  OSM Simple 3D Buildings (building:part, height, min_height, roof:*), © přispěvatelé OpenStreetMap, ODbL 1.0.
     Extrakt a stavba geometrie: landmarks_osm.py.
Výběr zdroje: landmarks_list.py (src 'A' | 'B' | 'auto' = A, když A má model v místě a sedí výška, jinak B).

Postup pro každou dominantu: výběr budov ve výřezu (kruhy kolem referenčního bodu) -> čištění (orientace stěn podle
objemu, spodní plochy pryč, degenerované a zdvojené trojúhelníky) -> barvy (stěny/střechy podle sklonu, paleta
dominanty, u B tagy building:colour/roof:colour) -> zjednodušení na rozpočet (LOD0) a ~20 % (LOD1: nejvyšší
budovy si drží tvar, ostatní bloky) -> normály
s úhlem zlomu 35° -> GLB (uzly lod0, lod1; POSITION, NORMAL, COLOR_0, indexy). Souřadnice v GLB jsou lokální
k počátku `origin` z manifestu (x východ, y výška, z jih; metry), tj. svět = origin + vrchol.
Nahrazované budovy RÚIAN: budovy z dlaždic beta2/data/buildings (PBD1), jejichž půdorys je z ≥ 50 % pod modelem
(mostovky z vrstvy „Mosty 3D“ se nepočítají, budovy pod mostem zůstávají).

  python pipeline/build/landmarks.py                # všechny
  python pipeline/build/landmarks.py hrad tyn       # jen vybrané (manifest se doplní)
  python pipeline/build/landmarks.py --preview      # + náhledy .cache/beta2/landmarks_preview/*.png
  python pipeline/build/landmarks.py --compare      # náhledy obou zdrojů vedle sebe (výběr zdroje)

Vlastní modely (src 'C', tools/blender/dominanty, zabalené pack_lm.py do <id>.glbz): skript je NEPŘESTAVÍ ani
nesmaže. Dominanta, která má v manifestu src 'C' (nebo src='C' v landmarks_list.py), se přeskočí a její záznam
zůstane beze změny; přestavba z IPR/OSM jen výslovně s --replace-c (pak se GLB A/B zapíše vedle .glbz a záznam
se přepíše; vrátit vlastní model = znovu tools/blender/dominanty/pack_lm.py).
"""
import datetime
import hashlib
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
from pipeline.build import landmarks_list as LL  # noqa: E402
from pipeline.build import landmarks_geom as G  # noqa: E402
from pipeline.build import landmarks_look as LK  # noqa: E402
import numpy as np  # noqa: E402

OUT = os.environ.get('LM_OUT') or os.path.join(crs.ROOT, 'data', 'landmarks')   # LM_OUT = ladění mimo data/
PREVIEW = os.path.join(crs.ROOT, '.cache', 'beta2', 'landmarks_preview')
BLD_DIR = os.path.join(crs.ROOT, 'data', 'buildings')
LOD1_RATIO = 0.2
SRC_INFO = {
    'A': {'source': 'IPR Praha, Budovy 3D / Mosty 3D (I3S SceneServer Budovy_3D_WSL1/WSL2, stav 2020)',
          'license': 'CC BY 4.0', 'license_url': 'https://creativecommons.org/licenses/by/4.0/',
          'attribution': 'data base © IPR Praha, CC BY 4.0; upraveno (výřez, zjednodušení, barvy)'},
    'B': {'source': 'OpenStreetMap, Simple 3D Buildings (building, building:part, height, roof:*)',
          'license': 'ODbL 1.0', 'license_url': 'https://opendatacommons.org/licenses/odbl/1-0/',
          'attribution': '© přispěvatelé OpenStreetMap, ODbL 1.0; geometrie odvozena z tagů'},
}

# výchozí barvy (RGB) stěn a střech; dominanta je může přepsat v PALETTE
DEF_WALL = (226, 214, 190)
DEF_ROOF = (150, 78, 60)
PALETTE = {
    'hrad': {'wall': (232, 226, 210), 'roof': (154, 84, 64), 'main_wall': (132, 126, 116), 'main_roof': (84, 104, 96),
             'spire': (86, 132, 112)},
    'strahov': {'wall': (236, 230, 214), 'roof': (150, 80, 62), 'spire': (88, 120, 104)},
    'loreta': {'wall': (236, 230, 214), 'roof': (150, 80, 62), 'spire': (92, 140, 120)},
    'mikulas_ms': {'wall': (232, 222, 200), 'roof': (150, 84, 64), 'spire': (86, 140, 118)},
    'petrin': {'wall': (110, 112, 108), 'roof': (92, 94, 90)},
    'karluv_most': {'wall': (128, 118, 104), 'roof': (78, 76, 74)},
    'tyn': {'wall': (176, 166, 150), 'roof': (64, 62, 62), 'main_wall': (150, 142, 128), 'main_roof': (52, 52, 56)},
    'radnice': {'wall': (214, 202, 180), 'roof': (150, 80, 62), 'main_wall': (156, 146, 128),
                'main_roof': (70, 70, 72)},
    'mikulas_so': {'wall': (238, 232, 216), 'roof': (150, 84, 64), 'spire': (86, 140, 118)},
    'prasna_brana': {'wall': (96, 88, 80), 'roof': (66, 64, 64)},
    'obecni_dum': {'wall': (226, 204, 150), 'roof': (86, 132, 112), 'spire': (86, 132, 112)},
    'rudolfinum': {'wall': (222, 210, 182), 'roof': (110, 110, 112)},
    'narodni_divadlo': {'wall': (218, 206, 182), 'roof': (64, 98, 140), 'spire': (64, 98, 140)},
    'tancici_dum': {'wall': (220, 222, 220), 'roof': (150, 156, 160)},
    'emauzy': {'wall': (220, 212, 196), 'roof': (150, 80, 62), 'spire': (200, 202, 204)},
    'narodni_muzeum': {'wall': (220, 204, 174), 'roof': (110, 120, 116), 'spire': (90, 128, 112)},
    'hlavni_nadrazi': {'wall': (226, 210, 170), 'roof': (110, 112, 110), 'spire': (90, 128, 112)},
    'ludmila': {'wall': (178, 164, 140), 'roof': (66, 70, 72)},
    'srdce_pane': {'wall': (110, 74, 60), 'roof': (110, 170, 130)},
    'vitkov': {'wall': (216, 214, 206), 'roof': (190, 190, 186)},
    'zizkov_vysilac': {'wall': (200, 204, 210), 'roof': (180, 184, 190)},
    'veletrzni': {'wall': (232, 232, 228), 'roof': (150, 152, 150)},
    'international': {'wall': (214, 200, 170), 'roof': (150, 140, 120), 'spire': (200, 170, 70)},
    'vysehrad': {'wall': (110, 108, 104), 'roof': (64, 66, 70)},
    'nuselsky_most': {'wall': (170, 170, 166), 'roof': (120, 120, 118)},
    'kongresove_centrum': {'wall': (200, 196, 186), 'roof': (140, 140, 136)},
    'city_tower': {'wall': (150, 180, 196), 'roof': (160, 166, 170)},
    'city_empiria': {'wall': (196, 196, 190), 'roof': (150, 152, 150)},
    'modrany_kostel': {'wall': (232, 214, 170), 'roof': (150, 78, 60)},
    'ruzyne': {'wall': (206, 210, 214), 'roof': (150, 158, 166), 'spire': (120, 150, 176)},
    'tocna_hangar': {'wall': (190, 192, 190), 'roof': (110, 112, 112)},
}


def lm_xy(d):
    x, z = crs.lonlat_to_world(d['lon'], d['lat'])
    return float(x), float(z)


def circles_world(d):
    out = []
    for lo, la, r in LL.circles(d):
        x, z = crs.lonlat_to_world(lo, la)
        out.append((float(x), float(z), float(r)))
    return out


def in_circles(xz, circ):
    m = np.zeros(len(xz), bool)
    for x, z, r in circ:
        m |= np.hypot(xz[:, 0] - x, xz[:, 1] - z) <= r
    return m


# ------------------------------------------------------------------------------------------ zdroj A

def orient_feature(tri):
    """Otočí trojúhelníky budovy tak, aby normály mířily ven (podle znaménka objemu), a vyhodí spodní plochy."""
    v = np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()
    if v < 0:
        tri = tri[:, ::-1]
    n = G.face_normals(tri)
    ymin = tri[:, :, 1].min()
    bottom = (n[:, 1] < -0.9) & (tri[:, :, 1].max(1) < ymin + 1.0)
    return tri[~bottom]


def excluded_zone(d):
    """Půdorys zóny, kterou má zdroj A vynechat (klíč exclude_zone), nebo None."""
    return zone_polygon(d['exclude_zone']) if d.get('exclude_zone') else None


def zone_polygon(zid):
    """Půdorys (světové x, z) zóny z data/strategy/landmarks_zones.json podle id zóny."""
    with open(os.path.join(crs.ROOT, 'data', 'strategy', 'landmarks_zones.json'), encoding='utf8') as f:
        j = json.load(f)
    for L in j['landmarks']:
        for z in L.get('zones', []):
            if z['id'] == zid:
                return np.array(z['polygon'], float).reshape(-1, 2)
    raise KeyError(zid)


def source_a(d):
    """Trojúhelníky (N,3,3) a id prvků budov z IPR pro dominantu. Budova patří k dominantě, když ≥ 50 % jejích
    vrcholů leží ve výřezu, nebo když referenční bod leží v jejím půdorysném obdélníku a není výrazně větší než výřez."""
    from pipeline.build import landmarks_ipr as LI
    circ = circles_world(d)
    x0, z0 = lm_xy(d)
    rmax = max(c[2] for c in circ)
    feats = {}
    for layer in d.get('ipr_layers') or (['budovy', 'mosty'] if d.get('bridge') else ['budovy']):
        feats.update(LI.features_for(d['id'], layer))
    tris, ids, tri_fid, ground = [], [], [], []
    ex = excluded_zone(d)
    for fid, (t, _res) in feats.items():
        xz = t[:, [0, 2]]
        if ex is not None:     # budova (např. katedrála), která je jako samostatná dominanta: půdorys ≥ 50 % v zóně
            cen = t.reshape(-1, 3, 3).mean(1)[:, [0, 2]]
            if G.pip(cen, ex).mean() >= 0.5:
                continue
        frac = in_circles(xz, circ).mean()
        lo, hi = xz.min(0), xz.max(0)
        has_ref = lo[0] <= x0 <= hi[0] and lo[1] <= z0 <= hi[1] and max(hi - lo) < 4 * rmax + 40
        if frac >= 0.5 or has_ref:
            tri = orient_feature(t.reshape(-1, 3, 3))
            tris.append(tri)
            ids.append(fid)
            tri_fid.append(np.full(len(tri), len(ids) - 1))
            ground.append(np.full(len(tri), not isinstance(fid, tuple)))   # mostovka nestojí na zemi
    if not tris:
        return None
    return {'tri': np.concatenate(tris), 'fid': np.concatenate(tri_fid), 'ids': ids, 'ground': np.concatenate(ground)}


def colorize_a(d, tri, fid, ids):
    """Barvy: střecha (normála nahoru > 0,35) / stěna; „hlavní“ budova (obsahuje referenční bod) vlastní paleta;
    vrchní části vysokých věží (nad 75 % výšky hlavní budovy, štíhlé) barva spire."""
    pal = PALETTE.get(d['id'], {})
    wall = np.array(pal.get('wall', DEF_WALL))
    roof = np.array(pal.get('roof', DEF_ROOF))
    n = G.face_normals(tri)
    isroof = n[:, 1] > 0.35
    col = np.where(isroof[:, None], roof, wall).astype(np.uint8)
    x0, z0 = lm_xy(d)
    # hlavní budova = ta, jejíž trojúhelníky jsou nejblíž referenčnímu bodu
    c = tri.mean(1)
    dist = np.hypot(c[:, 0] - x0, c[:, 2] - z0)
    main = fid[np.argmin(dist)] if len(dist) else -1
    m = fid == main
    if 'main_wall' in pal:
        col[m & ~isroof] = pal['main_wall']
    if 'main_roof' in pal:
        col[m & isroof] = pal['main_roof']
    if 'spire' in pal:
        ymin, ymax = tri[:, :, 1].min(), tri[:, :, 1].max()
        top = tri[:, :, 1].min(1) > ymin + 0.72 * (ymax - ymin)
        col[top & isroof] = pal['spire']
    return col


# ------------------------------------------------------------------------------------------ RÚIAN

_BLD = {}


def ruian_near(x, z):
    """Budovy z dlaždic PBD1 (3 x 3 dlaždice L1 kolem bodu): seznam (kod, prstence, foot, eave, ridge)."""
    from pipeline.build import bld_io
    tx, tz = crs.tile_index(1, x, z)
    out = []
    for a in (tx - 1, tx, tx + 1):
        for b in (tz - 1, tz, tz + 1):
            if (a, b) not in _BLD:
                p = os.path.join(BLD_DIR, 'L1', '%d_%d.bin' % (a, b))
                _BLD[(a, b)] = bld_io.decode_tile(open(p, 'rb').read()) if os.path.exists(p) else None
            t = _BLD[(a, b)]
            if t is None:
                continue
            for i, r in enumerate(t['rec']):
                out.append((int(r['kod']), t['rings'][i], 150 + r['foot'] * 0.1, r['eave'] * 0.1, r['ridge'] * 0.1))
    return out


def footprint_mask(tri, res=0.5):
    """Rastr půdorysu modelu (projekce trojúhelníků do roviny x, z). Vrací (maska bool, x0, z0, res)."""
    from PIL import Image, ImageDraw
    xz = tri[:, :, [0, 2]]
    lo = xz.reshape(-1, 2).min(0) - 2
    hi = xz.reshape(-1, 2).max(0) + 2
    W, Hh = int((hi[0] - lo[0]) / res) + 1, int((hi[1] - lo[1]) / res) + 1
    img = Image.new('1', (W, Hh), 0)
    dr = ImageDraw.Draw(img)
    for t in (xz - lo) / res:
        dr.polygon([tuple(p) for p in t], fill=1, outline=1)
    return np.array(img, dtype=bool), lo[0], lo[1], res


def replaced_ruian(tri, min_cover=0.5):
    """Kódy RÚIAN budov, jejichž půdorys je z ≥ min_cover pod modelem. Vrací seznam (kod, pokrytí)."""
    mask, mx, mz, res = footprint_mask(tri)
    c = tri.reshape(-1, 3).mean(0)
    out = []
    for kod, rings, _foot, _e, _r in ruian_near(c[0], c[2]):
        outer = rings[0]
        lo, hi = outer.min(0), outer.max(0)
        if hi[0] < mx or hi[1] < mz or lo[0] > mx + mask.shape[1] * res or lo[1] > mz + mask.shape[0] * res:
            continue
        # vzorky půdorysu po 0,5 m
        gx = np.arange(lo[0] + res / 2, hi[0], res)
        gz = np.arange(lo[1] + res / 2, hi[1], res)
        if not len(gx) or not len(gz):
            continue
        X, Z = np.meshgrid(gx, gz)
        P = np.stack([X.ravel(), Z.ravel()], 1)
        P = P[G.in_poly(P, outer, rings[1:])]
        if len(P) < 4:
            continue
        i = ((P[:, 0] - mx) / res).astype(int)
        j = ((P[:, 1] - mz) / res).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < mask.shape[1]) & (j < mask.shape[0])
        cov = np.zeros(len(P), bool)
        cov[ok] = mask[j[ok], i[ok]]
        f = cov.mean()
        if f >= min_cover:
            out.append((kod, round(float(f), 3)))
    return sorted(out)


# ------------------------------------------------------------------------------------------ stavba

def build_source(d, src, terr):
    """Vrací dict(tri, col, ids) nebo None."""
    if src == 'A':
        a = source_a(d)
        if a is None:
            return None
        col = colorize_a(d, a['tri'], a['fid'], a['ids'])
        return {'tri': a['tri'], 'col': col, 'ground': a['ground'], 'fid': a['fid'],
                'ids': [str(i) if not isinstance(i, tuple) else 'most:%d' % i[1] for i in a['ids']]}
    from pipeline.build import landmarks_osm as LO
    b = LO.build(d, terr, PALETTE.get(d['id'], {}), DEF_WALL, DEF_ROOF)
    if b is None:
        return None
    return b


def metrics(d, tri, terr):
    """Výška nejvyššího bodu nad terénem (DMR v jeho půdorysné poloze), vzdálenost modelu od ref. bodu."""
    P = tri.reshape(-1, 3)
    top = float(P[:, 1].max())
    kk = P[:, 1] >= top - 0.1          # všechny vrcholy na vrcholu (u ploché střechy celá střecha)
    ground_top = float(terr.sample(P[kk, 0], P[kk, 2]).mean())
    x0, z0 = lm_xy(d)
    xz = P[:, [0, 2]]
    dist_ref = float(np.hypot(xz[:, 0] - x0, xz[:, 1] - z0).min())
    mask, mx, mz, res = footprint_mask(tri)
    i, j = int((x0 - mx) / res), int((z0 - mz) / res)
    ref_inside = 0 <= j < mask.shape[0] and 0 <= i < mask.shape[1] and bool(mask[j, i])
    # pata: 5. percentil DMR pod půdorysem modelu
    jj, ii = np.nonzero(mask[::4, ::4])
    gx = mx + (ii * 4 + 0.5) * res
    gz = mz + (jj * 4 + 0.5) * res
    gh = terr.sample(gx, gz) if len(gx) else terr.sample([x0], [z0])
    return {'top': top, 'height': top - ground_top, 'dist_ref': 0.0 if ref_inside else dist_ref,
            'foot_dmr': float(np.percentile(gh, 5)), 'base_model': float(P[:, 1].min())}


def build_one(d, terr, src):
    s = build_source(d, src, terr)
    if s is None:
        return None
    tri, col, fid = G.clean(s['tri'], s['col'], s.get('fid'))
    m = metrics(d, tri, terr)
    t0 = len(tri)
    tri0, col0, fid0 = G.simplify_groups(tri, col, fid, d['budget'] / len(tri))
    tri1, col1 = G.lod_blocks(tri0, col0, fid0, LOD1_RATIO)
    occ = tri0                                    # zakrývající síť pro AO (geometrie se zjemněním nemění)
    ref = lm_xy(d)
    if d['id'] in LK.RULES:                       # dominanty s pravidly vzhledu: zjemnění sítě pro zastínění ve vrcholech
        tri0, col0 = LK.subdivide(tri0, col0, d['budget'])
        m = metrics(d, tri0, terr)                # výška nad terénem se bere z vrcholů výsledné sítě (jako test z GLB)
    col0, spec0 = LK.style(d, tri0, col0, ref)
    col1, spec1 = LK.style(d, tri1, col1, ref)
    gm = s.get('ground')
    tri_mask = s['tri'] if gm is None else s['tri'][gm]
    return dict(src=src, tri_full=tri, tri_mask=tri_mask, col_full=col, tri0=tri0, col0=col0, tri1=tri1, col1=col1, ids=s['ids'],
                raw_tris=t0, occ=occ, spec0=spec0, spec1=spec1, **m)


def choose(d, terr):
    """Výběr zdroje: src z listu, u 'auto' A (pokud je v místě a výška sedí ±10 %), jinak B, jinak A."""
    want = d.get('src', 'auto')
    if want in ('A', 'B'):
        r = build_one(d, terr, want)
        if r is not None:
            return r
        want = 'auto'
    a = build_one(d, terr, 'A')
    ok_a = a is not None and a['dist_ref'] <= 30 and (d.get('height') is None or
                                                      abs(a['height'] - d['height']) <= 0.1 * d['height'])
    if ok_a:
        return a
    b = None if d.get('bridge') else build_one(d, terr, 'B')
    if b is not None and b['dist_ref'] <= 30:
        return b
    return a or b


def export(d, r, terr):
    """Zapíše GLB, vrátí záznam manifestu."""
    x0, z0 = lm_xy(d)
    ox, oz = round(x0, 1), round(z0, 1)
    oy = round(r['base_model'], 2)
    org = np.array([ox, oy, oz])
    meshes = []
    H_ = max(float(r['occ'][:, :, 1].max() - r['occ'][:, :, 1].min()), 1.0)
    for name, t, c, sp, nd in (('lod0', r['tri0'], r['col0'], r['spec0'], 64), ('lod1', r['tri1'], r['col1'], r['spec1'], 24)):
        alpha = (255 - np.round(np.clip(sp, 0, 1) * 255)).astype(np.uint8)
        pos, nrm, cc, idx = G.indexed(t - org, np.concatenate([c.astype(np.uint8), alpha[:, None]], 1))
        t1 = time.time()
        pw = pos.astype(np.float64) + org
        gy = terr.sample(pw[:, 0], pw[:, 2])
        gy = np.where(np.isfinite(gy), gy, pw[:, 1] - 10.0)     # bez terénu bez zašpinění
        cc, _ao = LK.shade_vertices(d, pw, nrm.astype(np.float64), cc, r['occ'],
                                    float(r['occ'][:, :, 1].min()), H_, ground_y=gy, ndirs=nd)
        print('    %s %s: %d vrcholů, zastínění %.0f s, průměr %.2f' % (d['id'], name, len(pos), time.time() - t1, _ao.mean()),
              flush=True)
        meshes.append((name, pos, nrm, cc, idx))
    os.makedirs(OUT, exist_ok=True)
    fn = '%s.glb' % d['id']
    info = SRC_INFO[r['src']]
    blob = G.write_glb(os.path.join(OUT, fn), meshes,
                       extras={'id': d['id'], 'name': d['name'], 'source': info['source'], 'license': info['license'],
                               'attribution': info['attribution'], 'origin': [ox, oy, oz]})
    rep = replaced_ruian(r['tri_mask'], d.get('min_cover', 0.5)) if len(r['tri_mask']) else []
    P0 = r['tri0'].reshape(-1, 3)
    lo, hi = (P0 - org).min(0), (P0 - org).max(0)
    tx, tz = crs.tile_index(1, ox, oz)
    return {
        'id': d['id'], 'name': d['name'], 'group': d['group'], 'file': fn, 'src': r['src'],
        'source': info['source'], 'license': info['license'], 'license_url': info['license_url'],
        'attribution': info['attribution'],
        'ref_lonlat': [d['lon'], d['lat']], 'origin': [ox, oy, oz], 'tileL1': [tx, tz],
        'bbox_local': [[round(float(v), 2) for v in lo], [round(float(v), 2) for v in hi]],
        'foot_dmr': round(r['foot_dmr'], 2), 'base_model': round(r['base_model'], 2),
        'top': round(r['top'], 2), 'height': round(r['height'], 2), 'height_expected': d.get('height'),
        'dist_ref': round(r['dist_ref'], 2),
        'tris': {'source': int(r['raw_tris']), 'lod0': int(len(r['tri0'])), 'lod1': int(len(r['tri1']))},
        'budget': d['budget'],
        'replaces_ruian': [k for k, _f in rep], 'replaces_cover': {str(k): f for k, f in rep},
        'source_ids': r['ids'][:500],
        'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest(),
    }


def preview(d, r, path=None, title=None):
    tri, col = r['tri0'], r['col0']
    gp = os.path.join(OUT, '%s.glb' % d['id'])
    if path is None and os.path.exists(gp):       # náhled z hotového GLB: vidět barvy ve vrcholech (zastínění, šum)
        nodes, _gl = G.read_glb(gp)
        pos, idx, vc = nodes['lod0']
        f = idx.reshape(-1, 3).astype(np.int64)
        tri = pos.astype(np.float64)[f]
        col = vc[f][:, :, :3].astype(np.float64).mean(1)
    img = G.render(tri, col, title=title or '%s  [%s]  %d tri, %.1f m' % (
        d['name'][:60], r['src'], len(r['tri0']), r['height']))
    os.makedirs(PREVIEW, exist_ok=True)
    img.save(path or os.path.join(PREVIEW, '%s.png' % d['id']))
    return img


def overview(ids):
    from PIL import Image
    ims = [Image.open(os.path.join(PREVIEW, '%s.png' % i)) for i in ids
           if os.path.exists(os.path.join(PREVIEW, '%s.png' % i))]
    if not ims:
        return
    cols = 5
    w, h = 320, 240
    rows = int(math.ceil(len(ims) / cols))
    sheet = Image.new('RGB', (cols * w, rows * h), (255, 255, 255))
    for k, im in enumerate(ims):
        sheet.paste(im.resize((w, h)), ((k % cols) * w, (k // cols) * h))
    sheet.save(os.path.join(PREVIEW, '_prehled.png'))


def write_manifest(entries):
    p = os.path.join(OUT, 'manifest.json')
    old = {}
    if os.path.exists(p):
        with open(p, encoding='utf8') as f:
            old = {e['id']: e for e in json.load(f).get('landmarks', [])}
    old.update({e['id']: e for e in entries})
    order = [d['id'] for d in LL.LANDMARKS]
    lst = [old[i] for i in order if i in old]
    prev = json.load(open(p, encoding='utf8')) if os.path.exists(p) else {}
    has_c = any(e.get('src') == 'C' for e in lst)
    man = {
        'format': prev.get('format') if has_c else
        'GLB (glTF 2.0), bez textur; uzly lod0 a lod1; POSITION f32, NORMAL f32, COLOR_0 u8 RGBA, indexy u16/u32',
        'version': 1,
        'built': datetime.date.today().isoformat(),
        'crs': {'epsg': 5514, 'E0': crs.E0, 'N0': crs.N0,
                'world': 'world_x = E - E0, world_z = -(N - N0), výška m n. m. (Bpv)',
                'local': 'vrchol GLB (x, y, z) -> svět (origin[0] + x, origin[1] + y, origin[2] + z); y nahoru, z na jih'},
        'tileL1': 'dlaždice terénu/budov L1 1280 m obsahující origin (tx, tz)',
        'attribution': dict({k: v['attribution'] for k, v in SRC_INFO.items()},
                            **({'C': prev['attribution']['C']} if has_c and 'C' in prev.get('attribution', {}) else {})),
        'licenses': dict({k: {'license': v['license'], 'url': v['license_url'], 'source': v['source']}
                          for k, v in SRC_INFO.items()},
                         **({'C': prev['licenses']['C']} if has_c and 'C' in prev.get('licenses', {}) else {})),
        'runtime': prev.get('runtime') if has_c else ('Načíst GLB (GLTFLoader), uzel lod0 blízko, lod1 daleko; MeshStandardMaterial s vertexColors. '
                    'Posun na origin. Budovy z replaces_ruian (kód RÚIAN = pole kod v PBD1) generátor nekreslí.'),
        'totals': {'count': len(lst), 'bytes': sum(e['bytes'] for e in lst),
                   'tris_lod0': sum(e['tris']['lod0'] for e in lst), 'tris_lod1': sum(e['tris']['lod1'] for e in lst),
                   'by_src': {s: sum(1 for e in lst if e['src'] == s) for s in ('A', 'B', 'C')
                              if any(e['src'] == s for e in lst)}},
        'landmarks': lst,
    }
    with open(p, 'w', encoding='utf8') as f:
        json.dump(man, f, ensure_ascii=False, indent=1)
    return man


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    do_prev = '--preview' in sys.argv
    compare = '--compare' in sys.argv
    terr = G.Terrain()
    t0 = time.time()
    entries = []
    mp = os.path.join(OUT, 'manifest.json')
    cur = {e['id']: e for e in json.load(open(mp, encoding='utf8')).get('landmarks', [])} if os.path.exists(mp) else {}
    for d in LL.LANDMARKS:
        if args and d['id'] not in args:
            continue
        if (d.get('src') == 'C' or cur.get(d['id'], {}).get('src') == 'C') and '--replace-c' not in sys.argv:
            print('%-18s vlastní model (src C), přeskočeno (--replace-c = přestavět z IPR/OSM)' % d['id'], flush=True)
            continue
        if compare:
            ims = []
            for s in ('A', 'B'):
                if s == 'B' and d.get('bridge'):
                    continue
                r = build_one(d, terr, s)
                if r is not None:
                    p = os.path.join(PREVIEW, 'cmp_%s_%s.png' % (d['id'], s))
                    preview(d, r, p, title='%s [%s] %d tri, výška %.1f m, od bodu %.0f m' % (
                        d['id'], s, len(r['tri0']), r['height'], r['dist_ref']))
                    ims.append(p)
                    print('%-18s %s tri=%6d výška=%6.1f (čekáno %s) od bodu %.1f m' % (
                        d['id'], s, r['raw_tris'], r['height'], d.get('height'), r['dist_ref']), flush=True)
                else:
                    print('%-18s %s nic' % (d['id'], s), flush=True)
            continue
        r = choose(d, terr)
        if r is None:
            print('%-18s CHYBÍ model' % d['id'], flush=True)
            continue
        e = export(d, r, terr)
        entries.append(e)
        if do_prev:
            preview(d, r)
        print('%-18s %s tri %6d -> %6d / %5d, výška %6.1f m (čekáno %s), od bodu %4.1f m, RÚIAN %d, %6.1f kB' % (
            d['id'], r['src'], e['tris']['source'], e['tris']['lod0'], e['tris']['lod1'], e['height'],
            d.get('height'), e['dist_ref'], len(e['replaces_ruian']), e['bytes'] / 1024), flush=True)
    if compare:
        return
    seen = {k for i, e in cur.items() if e.get('src') == 'C' and i not in {x['id'] for x in entries}
            for k in e.get('replaces_ruian', [])}   # kódy vlastních modelů mají přednost
    for e in sorted(entries, key=lambda e: [d['id'] for d in LL.LANDMARKS].index(e['id'])):    # budova RÚIAN jen u jedné dominanty
        e['replaces_ruian'] = [k for k in e['replaces_ruian'] if k not in seen]
        e['replaces_cover'] = {str(k): e['replaces_cover'][str(k)] for k in e['replaces_ruian']}
        seen.update(e['replaces_ruian'])
    man = write_manifest(entries)
    if do_prev:
        overview([e['id'] for e in man['landmarks']])
    print('celkem %d dominant, %.2f MB, LOD0 %d tri, %.0f s' % (
        man['totals']['count'], man['totals']['bytes'] / 1e6, man['totals']['tris_lod0'], time.time() - t0))


if __name__ == '__main__':
    main()
