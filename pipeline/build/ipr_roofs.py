"""Střechy z 3D modelu budov IPR Praha (BD3, LOD2) pro budovy RÚIAN (PBD1) -> data/buildings/ipr/L1/{tx}_{tz}.bin (formát PIR1) + manifest.json.

Postup: hra si nechává stěny z půdorysu RÚIAN, střecha a detaily (komíny, vikýře, nástavby)
se berou z IPR, oříznuté na půdorys RÚIAN. Vršek každé stěny sleduje výšku střechy IPR těsně uvnitř půdorysu (profil po hranách).

Vstup:  .shp/.dbf listů SM5 (pipeline/fetch/ipr_bd3.py, v .cache/), dlaždice budov data/buildings/L1 (PBD1).
Výstup: data/buildings/ipr/L1/{tx}_{tz}.bin (gzip jako PBD1, mtime 0), data/buildings/ipr/manifest.json. Stejná mřížka L1 (1280 m),
        budova patří dlaždici svého těžiště (jako PBD1). Stejný výstup při každém běhu (deterministické).

Párování: podíl plochy půdorysu RÚIAN, který kryjí průměty střech IPR (bez ohledu na ID_BUD, IPR má celé bloky jako jednu budovu),
          alespoň --cover (0,75). Nespárované budovy (novostavby po 2009, dvorní přístavky) nechají dnešní střechu.
Stáří:    data IPR jsou převážně z roku 2009. Když výška střechy IPR (největší kusy nad 3 m²) nesedí s hřebenem PBD1 o víc než
          --max-ridge-diff (4 m), budova se vynechá (přestavba, nástavba, stržení).
Dominanty (replaces_ruian): kusy se generují normálně, vynechání pod modelem dominanty řeší hra za běhu (seznam dominant se mění).
Úspory:   kusy střech v jedné rovině (tolerance 8 cm) se sloučí do jednoho polygonu před triangulací, detaily (komíny, vikýře)
          s celkovým povrchem pod 1 m² se vynechají, profil stěn se zjednodušuje s tolerancí 15 cm.

V pp-dev (shapely je jen v .cache/pylib_shp, skript si ho přidá sám):
  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/ipr_roofs.py [--sheets 7-1,7-2,6-1,6-2] [--bbox centrum|sheets|x0,z0,x1,z1] [--out data/buildings/ipr]

Formát PIR1 viz data/buildings/ipr/README.md, dekodér pipeline/js/ipr_roofs_decode.js, Python dekodér `decode_tile` níže.
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import struct
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
try:
    import shapely  # noqa: F401
except ImportError:      # shapely v kontejneru pp-dev není v základu, leží v .cache/pylib_shp (pip install --target)
    sys.path.insert(0, os.path.join(ROOT, '.cache', 'pylib_shp'))
    import shapely  # noqa: F401
import numpy as np  # noqa: E402
from shapely.geometry import LineString, Point, Polygon  # noqa: E402
from shapely.ops import unary_union  # noqa: E402
from shapely.strtree import STRtree  # noqa: E402
from pipeline.build import bld_io  # noqa: E402
from pipeline.common import crs  # noqa: E402
from pipeline.fetch import ipr_bd3  # noqa: E402

E0, N0 = crs.E0, crs.N0
T = crs.tile_size(1)                       # 1280 m
# centrum: Staré Město, Josefov, Malá Strana, Hradčany, Nové Město po Václavské a Karlovo náměstí (svět W2: x východ, z jih)
CENTRUM = (-1000.0, -11750.0, 2300.0, -9250.0)
MAGIC = b'PIR1'
Q = 0.05                                   # kvantizace (m) vrcholů i profilu
Y_OFF = 150.0                              # výšky u16 = (y - 150) / 0,05
COVER = 0.75                               # minimální pokrytí půdorysu RÚIAN střechami IPR
MAX_RIDGE_DIFF = 4.0                       # m, kontrola stáří proti hřebeni PBD1
PLANE_TOL = 0.08                           # m, kusy střechy v jedné rovině se slučují (největší odchylka v rozsahu kusu)
DET_MIN_AREA = 1.0                         # m2, detail (shluk ploch) s menším povrchem se vynechá
PROF_EPS = 0.15                            # m, zjednodušení profilu vršku stěn
CLS = {0: 'šikmá střecha', 1: 'plochá střecha', 2: 'bok detailu', 3: 'vršek detailu'}
ATTRIBUTION = 'data base © IPR Praha, 3D model budov, CC BY 4.0'


# ---------------------------------------------------------------- čtení shapefile (jen standardní knihovna + numpy)
def read_dbf(path):
    b = open(path, 'rb').read()
    n, hl, rl = struct.unpack('<IHH', b[4:12])
    fields, p = [], 32
    while b[p] != 0x0D:
        nm = b[p:p + 11].split(b'\0')[0].decode('ascii')
        fields.append((nm, b[p + 16]))
        p += 32
    want = {'ID_BUD', 'TYP'}
    rows = []
    for i in range(n):
        r = b[hl + i * rl: hl + (i + 1) * rl]
        o, d = 1, {}
        for nm, ln in fields:
            if nm in want:
                d[nm] = r[o:o + ln].decode('cp1250').strip()
            o += ln
        rows.append(d)
    return rows


def read_shp(path):
    """PolygonZ -> seznam (prstence, bajty) ; prstenec = pole (x východ, y výška, z jih) ve světě W2."""
    b = open(path, 'rb').read()
    p, out = 100, []
    while p < len(b):
        _num, cl = struct.unpack('>ii', b[p:p + 8])
        c = b[p + 8: p + 8 + cl * 2]
        p += 8 + cl * 2
        st = struct.unpack('<i', c[:4])[0]
        if st == 0:
            out.append((None, 0))
            continue
        npart, npt = struct.unpack('<ii', c[36:44])
        parts = list(struct.unpack('<%di' % npart, c[44:44 + 4 * npart]))
        o = 44 + 4 * npart
        xy = np.frombuffer(c, '<f8', 2 * npt, o).reshape(npt, 2)
        o += 16 * npt + 16
        z = np.frombuffer(c, '<f8', npt, o)
        parts.append(npt)
        rings = []
        for k in range(npart):
            a, e = parts[k], parts[k + 1]
            r = np.column_stack([xy[a:e, 0] - E0, z[a:e], -(xy[a:e, 1] - N0)])
            if len(r) > 1 and np.allclose(r[0], r[-1]):
                r = r[:-1]
            if len(r) >= 3:
                rings.append(r)
        out.append((rings, cl * 2 + 8))
    return out


# ---------------------------------------------------------------- geometrie
def newell(r):
    """Normála a plocha 3D polygonu (Newell)."""
    n = np.zeros(3)
    for i in range(len(r)):
        a, b = r[i], r[(i + 1) % len(r)]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    ln = np.linalg.norm(n)
    return (n / ln if ln > 0 else n), 0.5 * ln


def poly2d(rings, keep):
    """rings -> shapely (multi)polygon v rovině (osy keep), největší prstenec vnější, ostatní uvnitř díry, jinak další vnější."""
    rs = [r[:, keep] for r in rings]
    ps = [Polygon(r) for r in rs if len(r) >= 3]
    ps = [shapely.make_valid(p) for p in ps]
    ps = [p for p in ps if not p.is_empty and p.area > 1e-4]
    if not ps:
        return None
    ps.sort(key=lambda p: -p.area)
    acc = None
    for p in ps:
        if acc is None:
            acc = p
        elif acc.contains(p.representative_point()):
            acc = acc.difference(p)
        else:
            acc = acc.union(p)
    return acc


def polys_of(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == 'Polygon':
        return [g]
    if hasattr(g, 'geoms'):
        out = []
        for q in g.geoms:
            out += polys_of(q)
        return out
    return []


def cdt(poly):
    """Polygon -> trojúhelníky [(3x2)] (vázaná Delaunayova triangulace GEOS)."""
    out = []
    for p in polys_of(poly):
        if p.area < 0.05:
            continue
        t = shapely.constrained_delaunay_triangles(p)
        for tr in t.geoms:
            c = np.asarray(tr.exterior.coords)[:3]
            if abs((c[1, 0] - c[0, 0]) * (c[2, 1] - c[0, 1]) - (c[1, 1] - c[0, 1]) * (c[2, 0] - c[0, 0])) > 1e-4:
                out.append(c)
    return out


def dp1(e, eps):
    """Douglas-Peucker profilu [(t, h)] v ose t (h v m), krajní body zůstávají."""
    if len(e) <= 2:
        return e
    (t0, h0), (t1, h1) = e[0], e[-1]
    best, bi = -1.0, -1
    for k in range(1, len(e) - 1):
        t, h = e[k]
        d = abs(h - (h0 + (h1 - h0) * (t - t0) / (t1 - t0 if t1 > t0 else 1)))
        if d > best:
            best, bi = d, k
    if best <= eps:
        return [e[0], e[-1]]
    return dp1(e[:bi + 1], eps)[:-1] + dp1(e[bi:], eps)


def ring_area(r):
    x, z = r[:, 0], r[:, 1]
    return 0.5 * float(np.sum(x * np.roll(z, -1) - np.roll(x, -1) * z))


def merge_coplanar(pieces):
    """[(polygon, (a, b, c))] -> sloučené kusy ve stejné rovině. Kus se přidá do skupiny, když jeho rozsah
    leží od roviny skupiny nejvýš PLANE_TOL (kontrola v rozích obálky kusu). Rovina skupiny = rovina největšího kusu."""
    groups = []
    for pp, pl in sorted(pieces, key=lambda t: -t[0].area):
        x0, z0, x1, z1 = pp.bounds
        cx = np.array([x0, x1, x0, x1])
        cz = np.array([z0, z0, z1, z1])
        hv = pl[0] + pl[1] * cx + pl[2] * cz
        for g in groups:
            q = g[0]
            if np.max(np.abs(hv - (q[0] + q[1] * cx + q[2] * cz))) <= PLANE_TOL:
                g[1].append(pp)
                break
        else:
            groups.append([pl, [pp]])
    return [(unary_union(g[1]) if len(g[1]) > 1 else g[1][0], g[0]) for g in groups]


# ---------------------------------------------------------------- načtení IPR a RÚIAN
def load_ipr(sheets, bbox, log=print):
    """Střechy (šikmé i ploché, ne svislé) a detaily z listů SM5 se středem v bbox. Duplicity na hranách listů se zahodí."""
    bx0, bz0, bx1, bz1 = bbox
    roofs, dets = [], []       # roofs: (polygon xz, rovina (a,b,c): y = a + b x + c z) ; dets: prstence 3D
    seen = set()
    st = {'features_in_bbox': {}, 'duplicates_on_sheet_edges': 0, 'sheets': {}}
    t0 = time.time()
    for s in sheets:
        d = ipr_bd3.ensure(s)
        base = os.path.join(d, ipr_bd3.base_name(s))
        rows = read_dbf(base + '.dbf')
        shp = read_shp(base + '.shp')
        st['sheets'][s] = len(rows)
        for r, (rg, _nb) in zip(rows, shp):
            if not rg:
                continue
            allp = np.vstack(rg)
            cx, cz = allp[:, 0].mean(), allp[:, 2].mean()
            if not (bx0 <= cx <= bx1 and bz0 <= cz <= bz1):
                continue
            key = (r['ID_BUD'], r['TYP'], round(cx, 2), round(cz, 2), len(allp))
            if key in seen:
                st['duplicates_on_sheet_edges'] += 1
                continue
            seen.add(key)
            typ = r['TYP']
            st['features_in_bbox'][typ] = st['features_in_bbox'].get(typ, 0) + 1
            if typ == 'Strecha':
                n, _ar = newell(rg[0])
                if abs(n[1]) < 0.17:          # skoro svislé
                    continue
                g = poly2d(rg, [0, 2])
                if g is None:
                    continue
                A = np.column_stack([np.ones(len(allp)), allp[:, 0], allp[:, 2]])
                pl, *_ = np.linalg.lstsq(A, allp[:, 1], rcond=None)
                roofs.append((g, pl))
            elif typ == 'Detail':
                dets.append(rg)
        log('list %s hotovo %.0f s' % (s, time.time() - t0))
    st['roof_polys_used'] = len(roofs)
    st['detail_polys'] = len(dets)
    return roofs, dets, st


def load_ruian(bbox):
    bx0, bz0, bx1, bz1 = bbox
    tiles = {}
    for tx in range(int(math.floor(bx0 / T)) - 1, int(math.floor(bx1 / T)) + 2):
        for tz in range(int(math.floor(bz0 / T)) - 1, int(math.floor(bz1 / T)) + 2):
            p = os.path.join(ROOT, 'data', 'buildings', 'L1', '%d_%d.bin' % (tx, tz))
            if os.path.exists(p):
                tiles[(tx, tz)] = bld_io.decode_tile(open(p, 'rb').read())
    return tiles


def landmark_kods():
    man = json.load(open(os.path.join(ROOT, 'data', 'landmarks', 'manifest.json'), encoding='utf8'))
    out = set()
    for L in man['landmarks']:
        out.update(int(k) for k in L.get('replaces_ruian', []))
    return out


# ---------------------------------------------------------------- jedna budova
def footprint(rings_w):
    """Půdorys RÚIAN: vnější prstence kladná plocha, díry záporná (PBD1)."""
    fp = None
    for r in rings_w:
        p = shapely.make_valid(Polygon(r))
        if ring_area(r) > 0:
            fp = p if fp is None else fp.union(p)
        elif fp is not None:
            fp = fp.difference(p)
    return fp


def detail_tris(fp, dtree, dcent, dets, stats):
    """Trojúhelníky detailů (komíny, vikýře, nástavby) s těžištěm v půdorysu. Shluky ploch (společné vrcholy) s povrchem pod DET_MIN_AREA se vynechají."""
    faces = []     # (ring, n3, plocha, klíče vrcholů)
    for di in sorted(dtree.query(fp)):
        if not fp.contains(Point(dcent[di])):
            continue
        rg = dets[di]
        cen = np.vstack(rg).mean(0)
        for ring in rg:
            n3, ar = newell(ring)
            if not n3.any():
                continue
            keys = [(int(round(p[0] / Q)), int(round(p[1] / Q)), int(round(p[2] / Q))) for p in ring]
            faces.append((ring, n3, ar, keys, cen))
    if not faces:
        return []
    par = list(range(len(faces)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i

    owner = {}
    for i, f in enumerate(faces):
        for k in f[3]:
            if k in owner:
                a, b = find(i), find(owner[k])
                if a != b:
                    par[a] = b
            else:
                owner[k] = i
    area = {}
    for i, f in enumerate(faces):
        area[find(i)] = area.get(find(i), 0.0) + f[2]
    out = []
    for i, (ring, n3, ar, _k, cen) in enumerate(faces):
        if area[find(i)] < DET_MIN_AREA:
            stats['detail_faces_dropped'] += 1
            continue
        ax = int(np.argmax(np.abs(n3)))
        keep = [k for k in range(3) if k != ax]
        g2 = poly2d([ring], keep)
        for c in cdt(g2):
            p0 = ring[0]
            dz = (np.dot(n3, p0) - c[:, 0] * n3[keep[0]] - c[:, 1] * n3[keep[1]]) / n3[ax]
            v = np.zeros((3, 3))
            v[:, keep[0]] = c[:, 0]
            v[:, keep[1]] = c[:, 1]
            v[:, ax] = dz
            out.append((v, 3 if abs(n3[1]) > 0.5 else 2, cen))   # nahoru = vršek, jinak svislé ven od těžiště detailu
    return out


def wall_profile(fp, rings_l, ox, oz, groups):
    """Profil vršku stěn: pro každou hranu půdorysu body (t 0..1, výška střechy těsně uvnitř), zlomy na hranách kusů střechy."""
    bnd = unary_union([pp.boundary for pp, _ in groups])
    bufs = [(pp.buffer(0.02), pl) for pp, pl in groups]
    prof = []
    for r in rings_l:
        rp = []
        n = len(r)
        for k in range(n):
            a = r[k] + (ox, oz)
            b = r[(k + 1) % n] + (ox, oz)
            d = b - a
            L = math.hypot(*d)
            if L < 0.05:
                rp.append([])
                continue
            ts = {0.0, 1.0}
            for s in np.arange(2.0, L, 2.0):
                ts.add(s / L)
            it = LineString([a, b]).intersection(bnd)
            for g in (getattr(it, 'geoms', None) or [it]):
                if g.is_empty:
                    continue
                for c in np.asarray(g.coords if g.geom_type != 'Polygon' else []):
                    ts.add(float(np.clip(np.dot(c - a, d) / (L * L), 0, 1)))
            ts = sorted(ts)
            ts2 = [ts[0]]
            for v in ts[1:]:
                if v - ts2[-1] > 0.05 / L:
                    ts2.append(v)
            if ts2[-1] != 1.0:
                ts2[-1] = 1.0
            nrm = np.array([d[1], -d[0]]) / L
            pts = np.array([a + d * v for v in ts2])
            best = np.full(len(pts), np.nan)
            for sgn in (1, -1):
                # těsně uvnitř podél hrany (ne přes roh)
                tc = np.clip(np.array(ts2), 0.15 / L, 1 - 0.15 / L)
                q = np.array([a + d * v for v in tc]) + sgn * 0.15 * nrm
                inn = shapely.contains_xy(fp, q[:, 0], q[:, 1])
                if not inn.any():
                    continue
                for bf, pl in bufs:
                    m = inn & shapely.contains_xy(bf, q[:, 0], q[:, 1])
                    if m.any():
                        best[m] = np.fmax(best[m], pl[0] + pl[1] * q[m, 0] + pl[2] * q[m, 1])
            rp.append([(float(v), float(h)) for v, h in zip(ts2, best)])
        prof.append(rp)
    return prof


def build_building(R, rings_w, tx, tz, rtree, roofs, dtree, dcent, dets, cover_min, max_ridge_diff, stats):
    """Vrací (eave, tris, prof) nebo None (důvod se zapíše do stats['skip'])."""
    ox, oz = tx * T, tz * T
    fp = footprint(rings_w)
    if fp is None or fp.is_empty or fp.area < 4:
        stats['skip']['maly_pudorys'] += 1
        return None
    F = Y_OFF + R['foot'] * 0.1
    Rr = F + R['ridge'] * 0.1
    pieces = []
    for ci in sorted(rtree.query(fp)):
        g, pl = roofs[ci]
        if not g.intersects(fp):
            continue
        for pp in polys_of(g.intersection(fp)):
            if pp.area < 0.5 or pp.area / max(pp.length, 1e-6) < 0.12:     # drobky a tenké proužky (posun půdorysů o desítky cm)
                continue
            pieces.append((pp, pl))
    if not pieces:
        stats['skip']['bez_strechy'] += 1
        return None
    uni = unary_union([p for p, _ in pieces])
    cov = uni.intersection(fp).area / fp.area
    stats['cov'].append(cov)
    if cov < cover_min:
        stats['skip']['male_pokryti'] += 1
        return None
    # kontrola stáří: největší výška střech IPR (kusy nad 3 m2) proti hřebeni PBD1
    x0, z0, x1, z1 = fp.bounds
    gx, gz = np.meshgrid(np.arange(x0 + 0.5, x1, 1.0), np.arange(z0 + 0.5, z1, 1.0))
    gx, gz = gx.ravel(), gz.ravel()
    ins = shapely.contains_xy(fp, gx, gz)
    gx, gz = gx[ins], gz[ins]
    hmax = -1e9
    for pp, pl in pieces:
        if pp.area < 3:
            continue
        m = shapely.contains_xy(pp, gx, gz)
        if m.any():
            hmax = max(hmax, float(np.max(pl[0] + pl[1] * gx[m] + pl[2] * gz[m])))
    if hmax < -1e8:
        hmax = max(float(np.max(pl[0] + pl[1] * pp.centroid.x + pl[2] * pp.centroid.y)) for pp, pl in pieces)
    stats['ridge_diff'].append(hmax - Rr)
    if max_ridge_diff and abs(hmax - Rr) > max_ridge_diff:
        stats['skip']['stari_hrebene'] += 1
        return None
    groups = merge_coplanar(pieces)
    stats['pieces'] += len(pieces)
    stats['groups'] += len(groups)
    tris = []
    for pp, pl in groups:
        cls = 0 if math.hypot(pl[1], pl[2]) > 0.18 else 1
        for c in cdt(pp):
            y = pl[0] + pl[1] * c[:, 0] + pl[2] * c[:, 1]
            tris.append((np.column_stack([c[:, 0], y, c[:, 1]]), cls))
    rings_l = [np.column_stack([r[:, 0] - ox, r[:, 1] - oz]) for r in rings_w]
    prof = wall_profile(fp, rings_l, ox, oz, groups)
    hs = [h for rp in prof for e in rp for _, h in e if h == h]
    eave = float(np.percentile(hs, 10)) if hs else F + R['eave'] * 0.1
    for rp in prof:
        for e in rp:
            for j, (v, h) in enumerate(e):
                if h != h:
                    e[j] = (v, eave)
    for rp in prof:
        for j, e in enumerate(rp):
            if len(e) > 2:
                rp[j] = dp1(e, PROF_EPS)
    # mezery (část půdorysu bez střechy IPR) se zavřou plochou střechou v okapu
    for c in cdt(fp.difference(uni)):
        if Polygon(c).area < 0.3:
            continue
        tris.append((np.column_stack([c[:, 0], np.full(3, eave), c[:, 1]]), 1))
    dts = detail_tris(fp, dtree, dcent, dets, stats)
    # orientace normál (cross v (x,y,z)): střechy nahoru, boky detailů ven od těžiště detailu
    fixed = []
    for v, cls in tris:
        nn = np.cross(v[1] - v[0], v[2] - v[0])
        if nn[1] < 0:
            v = v[[0, 2, 1]]
        fixed.append((v, cls))
    for v, cls, cen in dts:
        nn = np.cross(v[1] - v[0], v[2] - v[0])
        if cls == 3:
            if nn[1] < 0:
                v = v[[0, 2, 1]]
        else:
            mid = v.mean(0)
            if np.dot(nn[[0, 2]], (mid - cen)[[0, 2]]) < 0:
                v = v[[0, 2, 1]]
        fixed.append((v, cls))
    return eave, fixed, prof


# ---------------------------------------------------------------- PIR1 (zápis a čtení)
def encode_tile(tx, tz, lst, ntri):
    """lst = [(kod, eave, [(trojúhelník 3x3 svět (x, y, z), třída)], profil)] -> gzip bytes PIR1. ntri: počítadlo trojúhelníků podle tříd."""
    ox, oz = tx * T, tz * T
    body = bytearray()
    nprof = 0
    for kod, eave, tris, prof in lst:
        vid, verts, idx, cl = {}, [], [], []
        for v, cls in tris:
            ii = []
            for p in v:
                key = (int(round((p[0] - ox) / Q)), int(round((p[2] - oz) / Q)), int(round((p[1] - Y_OFF) / Q)))
                if key not in vid:
                    vid[key] = len(verts)
                    verts.append(key)
                ii.append(vid[key])
            if len(set(ii)) < 3:
                continue
            if cls != 2:
                # po kvantizaci na 5 cm se u tenkých trojúhelníků může otočit vinutí: střechy a vršky detailů musí hledět nahoru
                a, b, c = (verts[j] for j in ii)
                ny = (b[1] - a[1]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[1] - a[1])
                if ny == 0:
                    continue
                if ny < 0:
                    ii = [ii[0], ii[2], ii[1]]
            idx += ii
            cl.append(cls)
            ntri[cls] += 1
        if len(verts) >= 65536:
            raise ValueError('budova %d má %d vrcholů (limit u16 indexů)' % (kod, len(verts)))
        pb = bytearray()
        for rp in prof:
            for e in rp:
                pb += struct.pack('<B', len(e))
                for v, h in e:
                    pb += struct.pack('<HH', int(round(v * 65535)), int(round((h - Y_OFF) / Q)))
                    nprof += 1
        body += struct.pack('<IHIII', kod, int(round((eave - Y_OFF) / Q)), len(verts), len(cl), len(pb))
        for x, z, y in verts:
            body += struct.pack('<hhH', x, z, y)
        body += struct.pack('<%dH' % len(idx), *idx)
        body += bytes(cl) + bytes(pb)
    raw = MAGIC + struct.pack('<iiI', tx, tz, len(lst)) + bytes(body)
    return gzip.compress(raw, 9, mtime=0), len(raw), nprof


def decode_tile(blob):
    """Python dekodér PIR1. Vrací {'tx','tz','b': [ {kod, eave (m n. m.), verts (nv x 3: x z dlaždice + y n. m.), idx (nt x 3),
    cls (nt), edges [[(t, h m n. m.)]] (profil po hranách, v pořadí prstenců a hran půdorysu PBD1)} ]}."""
    raw = gzip.decompress(blob) if blob[:2] == b'\x1f\x8b' else blob
    assert raw[:4] == MAGIC, 'špatný magic'
    tx, tz, n = struct.unpack('<iiI', raw[4:16])
    o = 16
    out = []
    for _ in range(n):
        kod, eave, nv, nt, npb = struct.unpack('<IHIII', raw[o:o + 18])
        o += 18
        v = np.frombuffer(raw, np.dtype([('x', '<i2'), ('z', '<i2'), ('y', '<u2')]), nv, o)
        o += 6 * nv
        idx = np.frombuffer(raw, '<u2', 3 * nt, o).reshape(nt, 3)
        o += 6 * nt
        cls = np.frombuffer(raw, 'u1', nt, o)
        o += nt
        pb = raw[o:o + npb]
        o += npb
        edges, p = [], 0
        while p < npb:
            c = pb[p]
            p += 1
            e = []
            for _k in range(c):
                t, h = struct.unpack('<HH', pb[p:p + 4])
                p += 4
                e.append((t / 65535.0, Y_OFF + h * Q))
            edges.append(e)
        out.append({'kod': kod, 'eave': Y_OFF + eave * Q,
                    'verts': np.column_stack([v['x'] * Q, v['z'] * Q, Y_OFF + v['y'] * Q]), 'idx': idx, 'cls': cls, 'edges': edges})
    assert o == len(raw), 'nesedí délka dlaždice'
    return {'tx': tx, 'tz': tz, 'b': out}


# ---------------------------------------------------------------- hlavní běh
def parse_bbox(s, sheets):
    if s == 'centrum':
        return CENTRUM
    if s == 'sheets':
        bb = [ipr_bd3.sheet_world_bbox(x) for x in sheets]
        return (min(b[0] for b in bb), min(b[1] for b in bb), max(b[2] for b in bb), max(b[3] for b in bb))
    v = [float(x) for x in s.split(',')]
    if len(v) != 4:
        raise SystemExit('--bbox: centrum | sheets | x0,z0,x1,z1')
    return tuple(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--sheets', default=ipr_bd3.DEFAULT_SHEETS)
    ap.add_argument('--bbox', default='centrum', help='centrum (výchozí) | sheets (sjednocení listů) | x0,z0,x1,z1 ve světě W2')
    ap.add_argument('--out', default=os.path.join('data', 'buildings', 'ipr'))
    ap.add_argument('--cover', type=float, default=COVER)
    ap.add_argument('--max-ridge-diff', type=float, default=MAX_RIDGE_DIFF, help='0 = kontrola stáří vypnutá')
    a = ap.parse_args()
    t0 = time.time()
    sheets = ipr_bd3.sheet_list(a.sheets)
    bbox = parse_bbox(a.bbox, sheets)
    out = a.out if os.path.isabs(a.out) else os.path.join(ROOT, a.out)
    os.makedirs(os.path.join(out, 'L1'), exist_ok=True)
    roofs, dets, ist = load_ipr(sheets, bbox)
    rtree = STRtree([g for g, _ in roofs])
    dcent = np.array([[np.vstack(rg)[:, 0].mean(), np.vstack(rg)[:, 2].mean()] for rg in dets]) if dets else np.zeros((0, 2))
    dtree = STRtree([Point(p) for p in dcent])
    tiles = load_ruian(bbox)
    lm = landmark_kods()
    stats = {'skip': {'maly_pudorys': 0, 'bez_strechy': 0, 'male_pokryti': 0, 'stari_hrebene': 0}, 'cov': [], 'ridge_diff': [], 'pieces': 0, 'groups': 0, 'detail_faces_dropped': 0}
    out_tiles = {}
    n_in = n_lm = n_lm_out = 0
    for (tx, tz), t in sorted(tiles.items()):
        for i, R in enumerate(t['rec']):
            rings_w = t['rings'][i]
            if not rings_w:
                continue
            o = rings_w[0]
            sx, sz = o[:, 0].mean(), o[:, 1].mean()
            if not (bbox[0] <= sx <= bbox[2] and bbox[1] <= sz <= bbox[3]):
                continue
            n_in += 1
            kod = int(R['kod'])
            res = build_building(R, rings_w, tx, tz, rtree, roofs, dtree, dcent, dets, a.cover, a.max_ridge_diff, stats)
            if kod in lm:
                n_lm += 1
            if res is None:
                continue
            if kod in lm:
                n_lm_out += 1
            out_tiles.setdefault((tx, tz), []).append((kod, res[0], res[1], res[2]))
    print('budovy RÚIAN v bbox %d, s IPR střechou %d (%.0f s)' % (n_in, sum(len(v) for v in out_tiles.values()), time.time() - t0), flush=True)
    # zápis (staré dlaždice, které už nevznikají, se smažou)
    ldir = os.path.join(out, 'L1')
    for f in os.listdir(ldir):
        if f.endswith('.bin'):
            os.remove(os.path.join(ldir, f))
    ntri = {0: 0, 1: 0, 2: 0, 3: 0}
    tl, tot_raw, tot_gz, nprof = [], 0, 0, 0
    for (tx, tz), lst in sorted(out_tiles.items()):
        gz, nraw, npf = encode_tile(tx, tz, lst, ntri)
        open(os.path.join(ldir, '%d_%d.bin' % (tx, tz)), 'wb').write(gz)
        tl.append([tx, tz, len(lst), len(gz), hashlib.sha256(gz).hexdigest()])
        tot_raw += nraw
        tot_gz += len(gz)
        nprof += npf
    cov = stats['cov']
    man = {
        'format': 'PIR1', 'version': 1, 'level': 'L1', 'tileSize': T,
        'tileGrid': 'stejná mřížka a pojmenování jako data/buildings (PBD1) a terén L1; budova patří dlaždici podle těžiště půdorysu RÚIAN',
        'file': 'L1/{tx}_{tz}.bin (gzip, mtime 0, viz README.md)',
        'crs': {'world': 'x východ, z jih, 1 jednotka = 1 m; E0 %s, N0 %s (S-JTSK EPSG:5514)' % (E0, N0), 'vertices': 'x, z lokálně k počátku dlaždice (tx*1280, tz*1280), y n. m.'},
        'quantization': {'xyz_m': Q, 'y_offset_m': Y_OFF, 'profile_t': 65535},
        'triangleClasses': {str(k): v for k, v in CLS.items()},
        'tiles': tl,
        'buildings': sum(t[2] for t in tl), 'bytes': tot_gz,
        'bbox_world': list(bbox), 'sheets': [ipr_bd3.sheet_info(s) for s in sheets],
        'source': 'IPR Praha, 3D model budov (LOD2, BD3_Prah_X-Y_shp, ArcGIS Online, vlastník opendatapraha), stav převážně 2009; RÚIAN © ČÚZK (půdorysy)',
        'license': 'CC BY 4.0', 'license_url': 'https://creativecommons.org/licenses/by/4.0/', 'attribution': ATTRIBUTION,
        'license_note': 'Položky ArcGIS mají licenseInfo prázdné, katalog „Budovy 3D“ uvádí „CC BY“. Před vydáním ověřit u IPR, že CC BY 4.0 platí i pro BD3 shapefile.',
        'params': {'cover_min': a.cover, 'max_ridge_diff_m': a.max_ridge_diff, 'plane_tol_m': PLANE_TOL, 'detail_min_area_m2': DET_MIN_AREA, 'profile_eps_m': PROF_EPS},
        'stats': {'ruian_in_bbox': n_in, 'paired': sum(t[2] for t in tl), 'skipped': stats['skip'],
                  'landmark_replaced_in_bbox': n_lm, 'landmark_replaced_with_ipr': n_lm_out,
                  'ipr_features_in_bbox': ist['features_in_bbox'], 'ipr_duplicates_on_sheet_edges': ist['duplicates_on_sheet_edges'],
                  'roof_pieces': stats['pieces'], 'roof_planes_after_merge': stats['groups'], 'detail_faces_dropped': stats['detail_faces_dropped'],
                  'triangles': {CLS[k]: v for k, v in ntri.items()}, 'triangles_total': sum(ntri.values()), 'profile_points': nprof,
                  'raw_bytes': tot_raw, 'gzip_bytes': tot_gz,
                  'ridge_diff_m_percentiles': {str(q): round(float(np.percentile(stats['ridge_diff'], q)), 2) for q in (1, 5, 25, 50, 75, 95, 99)} if stats['ridge_diff'] else {},
                  'ridge_diff_positive_over_limit': sum(1 for d in stats['ridge_diff'] if d > a.max_ridge_diff),
                  'ridge_diff_negative_over_limit': sum(1 for d in stats['ridge_diff'] if d < -a.max_ridge_diff),
                  'coverage_hist': {k: sum(1 for c in cov if lo <= c < hi) for k, lo, hi in
                                    [('0-0.5', 0, 0.5), ('0.5-0.75', 0.5, 0.75), ('0.75-0.9', 0.75, 0.9), ('0.9-1', 0.9, 1.01)]}},
    }
    json.dump(man, open(os.path.join(out, 'manifest.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print(json.dumps(man['stats'], ensure_ascii=False, indent=1))
    print('hotovo %.0f s: %d dlaždic, %d budov, %.2f MB gzip' % (time.time() - t0, len(tl), man['buildings'], tot_gz / 1e6))


if __name__ == '__main__':
    main()
