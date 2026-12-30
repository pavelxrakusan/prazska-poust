"""Podklady pro novou dominantu vaclavske_namesti (celé Václavské náměstí od Můstku k Národnímu muzeu).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/blender/dominanty/fp_vaclavak.py

Vzor footprints.py (new_landmark). Náměstí nemá v extraktu .cache/beta2/ipr3d/osm_lm.json.gz pojmenovanou plochu, proto
se jeho obrys odvodí z budov RÚIAN: dvě přímky uličních čar (průčelí do náměstí) proložené hranami budov rovnoběžnými
s osou náměstí (osa Můstek → pomník sv. Václava podle OSM). Budova RÚIAN patří k náměstí, když má aspoň FRONT_MIN m
obvodu na uliční čáře (do FRONT_D m, rovnoběžně). Malé stavby v ploše náměstí (kiosky, vstupy do metra) se přidají
také. Budovy jiných dominant (narodni_muzeum) a vše pod pomníkem (svaty_vaclav, OSM w/172997075) se vynechá.

Zapíše tools/blender/dominanty/data/vaclavske_namesti.json:
  origin (střed plochy náměstí na DMR), axis (počátek a úhel osy s, t v lokálních x, z), lines (uliční čáry
  t = a + b·s pro západní a východní stranu), square (obrys plochy), monument (obrys pomníku, nechat prázdné),
  ruian (budovy: prstence, pata, okap, hřeben, průčelí, terén pod budovou), terrain (mřížka DMR v osách s, t, m nad
  origin), osm_parts (pojmenované OSM budovy uvnitř vybraných budov), replaces_ruian, manifest_entry.
Zdroj: © přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN (ČÚZK) z data/buildings, terén DMR 5G (ČÚZK, CC BY 4.0).
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, '.cache', 'pylib'))
from pipeline.common import crs  # noqa: E402
from pipeline.build import landmarks_osm as LO  # noqa: E402
from pipeline.build import landmarks as LM  # noqa: E402
import numpy as np  # noqa: E402
from footprints import _pip, _ring_world, manifest  # noqa: E402

LID = 'vaclavske_namesti'
MONUMENT = 172997075                     # OSM w/ Pomník svatého Václava (podstavec), dominanta svaty_vaclav
MON_NODE = (14.4297217, 50.0797809)      # OSM n/4785809411 socha sv. Václava
AX_A = (1295.0, -10612.0)                # svět: dolní konec osy (Můstek, křižovatka Na Příkopě / 28. října)
AX_B = (1690.0, -10057.0)                # svět: horní konec osy (pod pomníkem)
S_RANGE = (-8.0, 728.0)                  # rozsah náměstí podél osy (m od AX_A): Můstek … nároží Wilsonovy (č. 66)
S_KINK = 292.0                           # zlom uličních čar na křižovatce Vodičkova / Jindřišská (horní část je širší
                                         # a posunutá k západu, viz osy vozovek OSM: dole t ≈ −5 / +8, nahoře −4 / +22)
END_S = (-8.0, 3.0)                      # domy na dolním konci (Na Můstku), průčelím k náměstí (hrana kolmo k ose)
FRONT_D = 3.0
FRONT_MIN = 4.0
# nárožní domy s průčelím ustoupeným od uliční čáry (zkosené nároží u Vodičkovy, č. 32; č. 66 u Wilsonovy): větší tolerance
FRONT_FORCE = {21654280: 9.0, 21654425: 8.0, 21654581: 7.0}   # 21654581 = č. 7, ustoupené průčelí u Jindřišské
# domy na dolním konci mimo uliční čáry náměstí (audit 2026-12-30: z náměstí je vidět, bez nich díra v zástavbě):
# západní strana Na Můstku (protějšek 21644918/21644926) a nároží 28. října. Hodnota = (strana, výběr hran průčelí):
# 'n' hrany podél osy nejblíž ose, 's+' / 's-' hrany kolmo k ose na horním / dolním konci půdorysu.
END_FORCE = {21644837: (1, 'n'), 21644845: (1, 'n'), 21644811: (1, 's+'), 21654131: (1, 's-')}


def fit_line(S, T, W):
    """Vážená přímka t = a + b s s odstraněním odlehlých (3 kola)."""
    S, T, W = map(np.asarray, (S, T, W))
    k = np.ones(len(S), bool)
    for _ in range(3):
        A = np.stack([np.ones(k.sum()), S[k]], 1) * np.sqrt(W[k])[:, None]
        a, b = np.linalg.lstsq(A, T[k] * np.sqrt(W[k]), rcond=None)[0]
        r = np.abs(T - (a + b * S))
        k = r < max(1.5, np.median(r[k]) * 3)
    return float(a), float(b)


def main():
    from pipeline.build import landmarks_geom as LG
    man = manifest()
    D = LO.load()
    terr = LG.Terrain()
    A = np.array(AX_A)
    d = (np.array(AX_B) - A)
    d /= np.linalg.norm(d)
    n = np.array([-d[1], d[0]])          # +t = západ (strana se sudými čísly: ČKD, Baťa, Lucerna, Melantrich…)

    def st(P):
        q = np.asarray(P, float) - A
        return np.stack([q @ d, q @ n], -1)

    used = {}
    for e in man['landmarks']:
        for k in e['replaces_ruian']:
            used[k] = e['id']
    mon = next(r for r in D['areas'] if r['id'] == MONUMENT)
    MON = _ring_world(mon['polys'][0][0])
    allr = list(LM.ruian_near(*(A + d * 350)))
    # 1) uliční čáry: hrany rovnoběžné s osou, |t| 10–45 m
    side = {+1: ([], [], []), -1: ([], [], [])}
    for kod, rings, foot, eave, ridge in allr:
        if kod in used:
            continue
        q = st(rings[0])
        if q[:, 0].max() < S_RANGE[0] or q[:, 0].min() > S_RANGE[1]:
            continue
        for i in range(len(q)):
            a, b = q[i], q[(i + 1) % len(q)]
            e = b - a
            L = float(np.linalg.norm(e))
            m = (a + b) / 2
            if L < 3 or abs(e[0] / L) < 0.97 or not (10 < abs(m[1]) < 45) or not (S_RANGE[0] < m[0] < S_RANGE[1]):
                continue
            sg = 1 if m[1] > 0 else -1
            side[sg][0].append(m[0])
            side[sg][1].append(m[1])
            side[sg][2].append(L)
    lines = {}
    for sg in (1, -1):
        S, T, W = side[sg]
        # nejbližší hrana k ose v každém úseku 10 m (průčelí, ne zadní trakty)
        best = {}
        for s, t, w in zip(S, T, W):
            k = int(s // 10)
            if k not in best or abs(t) < abs(best[k][1]):
                best[k] = (s, t, w)
        B = list(best.values())
        for half, f in ((0, lambda s: s < S_KINK), (1, lambda s: s >= S_KINK)):
            Bh = [b for b in B if f(b[0])]
            lines[(sg, half)] = fit_line([b[0] for b in Bh], [b[1] for b in Bh], [b[2] for b in Bh])
    for k, v in sorted(lines.items()):
        print('uliční čára %s %s: t = %.2f + %.4f s' % ('západ' if k[0] > 0 else 'východ', 'dole' if k[1] == 0 else 'nahoře', *v))

    def line_t(sg, s):
        a, b = lines[(sg, 0 if s < S_KINK else 1)]
        return a + b * s
    s0, s1 = S_RANGE
    sk = S_KINK
    SQ_st = [(s0, line_t(-1, s0)), (sk, line_t(-1, sk - 1e-6)), (sk, line_t(-1, sk)), (s1, line_t(-1, s1)),
             (s1, line_t(1, s1)), (sk, line_t(1, sk)), (sk, line_t(1, sk - 1e-6)), (s0, line_t(1, s0))]
    SQ = np.array([A + d * s + n * t for s, t in SQ_st])
    c = SQ.mean(0)
    cx, cz = round(float(c[0]), 1), round(float(c[1]), 1)
    cy = round(float(terr.sample([cx], [cz])[0]), 2)
    org = [cx, cy, cz]
    O = np.array([cx, cz])

    def loc(P):
        return [[round(float(p[0] - cx), 2), round(float(p[1] - cz), 2)] for p in np.asarray(P, float)]

    def tsample(P):
        P = np.asarray(P, float)
        return np.asarray(terr.sample(P[:, 0], P[:, 1]), float) - cy

    # 2) výběr budov
    sel, shared, skipped = [], [], []
    for kod, rings, foot, eave, ridge in allr:
        o = np.asarray(rings[0], float)
        q = st(o)
        if kod in END_FORCE:
            pass
        elif q[:, 0].max() < s0 - 1 and not (q[:, 0].max() > END_S[0] and np.abs(q[:, 1]).min() < 32):
            continue
        elif q[:, 0].max() < END_S[0] or q[:, 0].min() > s1 + 5 or np.abs(q[:, 1]).min() > 60:
            continue
        cen = o.mean(0)
        if _pip(cen, MON.tolist()) or any(_pip(p, o.tolist()) for p in MON):
            skipped.append((kod, 'pomník'))
            continue
        front, fr_edges = 0.0, []
        for i in range(len(q)):
            a, b = q[i], q[(i + 1) % len(q)]
            e = b - a
            L = float(np.linalg.norm(e))
            if L < 0.5:
                continue
            m = (a + b) / 2
            if not (s0 - 2 < m[0] < s1 + 2):
                continue
            sg = 1 if m[1] > 0 else -1
            if abs(e[0] / L) > 0.9 and abs(m[1] - line_t(sg, m[0])) < FRONT_FORCE.get(kod, FRONT_D):
                front += L
                fr_edges.append(i)
            elif (abs(e[0] / L) < 0.35 and END_S[0] < m[0] < END_S[1] and abs(m[1]) < 32 and
                  m[0] > q[:, 0].max() - 2.0):     # dům na dolním konci, hrana do náměstí (k +s)
                front += L
                fr_edges.append(i)
        if kod in END_FORCE:
            mode = END_FORCE[kod][1]
            front, fr_edges = 0.0, []
            ed = []
            for i in range(len(q)):
                a, b = q[i], q[(i + 1) % len(q)]
                L = float(np.linalg.norm(b - a))
                if L >= 0.5:
                    ed.append((i, a, b, L, (a + b) / 2, abs((b - a)[0] / L)))
            if mode == 'n':
                c = [x for x in ed if x[5] > 0.9]
                tmin = min(abs(x[4][1]) for x in c)
                pick = [x for x in c if abs(x[4][1]) < tmin + 1.5]
            else:
                c = [x for x in ed if x[5] < 0.35]
                if mode == 's+':
                    pick = [x for x in c if x[4][0] > q[:, 0].max() - 2.0 and abs(x[4][1]) < 55]
                else:
                    pick = [x for x in c if x[4][0] < q[:, 0].min() + 2.0 and abs(x[4][1]) < 50]
            fr_edges = [x[0] for x in pick]
            front = sum(x[3] for x in pick)
        cq = st([cen])[0]
        inside = (s0 < cq[0] < s1) and (line_t(-1, cq[0]) + 2 < cq[1] < line_t(1, cq[0]) - 2)
        if front < FRONT_MIN and not inside and kod not in END_FORCE:
            continue
        P = np.concatenate([np.asarray(r, float) for r in rings])
        ts = tsample(np.concatenate([P, o.mean(0)[None]]))
        rec = {'kod': int(kod), 'rings': [loc(r) for r in rings], 'foot': round(float(foot - cy), 2), 'eave': float(eave),
               'ridge': float(ridge), 'front': round(front, 1), 'front_edges': fr_edges, 'pavilion': bool(inside),
               'side': END_FORCE[kod][0] if kod in END_FORCE else 0 if inside else (2 if q[:, 0].max() < END_S[1] else (1 if cq[1] > 0 else -1)), 's': [round(float(q[:, 0].min()), 1), round(float(q[:, 0].max()), 1)],
               'terrain_min': round(float(ts.min()), 2), 'terrain_max': round(float(ts.max()), 2)}
        if kod in used:
            rec['landmark'] = used[kod]
            shared.append(rec)
        else:
            sel.append(rec)
    sel.sort(key=lambda r: (r['side'], r['s'][0]))
    # 3) OSM budovy a části uvnitř vybraných budov (jména, podlaží, barvy)
    parts = []
    for rec in D['areas']:
        key = ('r/%d' if rec['rel'] else 'w/%d') % rec['id']
        P = _ring_world(rec['polys'][0][0]) - O
        pc = P.mean(0)
        hit = [r['kod'] for r in sel if _pip(pc, r['rings'][0])]
        if not hit:
            continue
        parts.append({'id': key, 'tags': rec['tags'], 'polys': [[loc(_ring_world(r)) for r in p] for p in rec['polys']],
                      'ruian': hit[0]})
    # 4) mřížka terénu v osách náměstí (s po 5 m, t po 4 m přes celou šířku a kus do bočních ulic)
    gs = np.arange(s0 - 20, s1 + 60.1, 5.0)
    gt = np.arange(-44.0, 52.1, 4.0)
    SS, TT = np.meshgrid(gs, gt, indexing='ij')
    W = A[None, None, :] + SS[..., None] * d + TT[..., None] * n
    Hg = tsample(W.reshape(-1, 2)).reshape(SS.shape)
    ax_o = A - O
    ax_deg = math.degrees(math.atan2(d[1], d[0]))
    monn = np.array(crs.lonlat_to_world(np.array([MON_NODE[0]]), np.array([MON_NODE[1]]))).reshape(2)
    allp = np.array([p for r in sel for p in r['rings'][0]] + loc(SQ))
    top = max([r['foot'] + r['ridge'] for r in sel] + [1.0])
    lo, hi = allp.min(0), allp.max(0)
    lon, lat = crs.world_to_lonlat(cx, cz)
    entry = {'id': LID, 'name': 'Václavské náměstí', 'group': 'centrum', 'file': LID + '.glb', 'src': 'C',
             'source': 'vlastní model', 'license': 'ODbL-1.0', 'license_url': 'https://opendatacommons.org/licenses/odbl/1-0/',
             'attribution': '© přispěvatelé OpenStreetMap; budovy RÚIAN (ČÚZK); terén DMR 5G (ČÚZK, CC BY 4.0)',
             'ref_lonlat': [round(float(lon), 5), round(float(lat), 5)],
             'origin': org, 'tileL1': [int(v) for v in crs.tile_index(1, cx, cz)],
             'bbox_local': [[round(float(lo[0]), 2), round(float(Hg.min()), 2), round(float(lo[1]), 2)],
                            [round(float(hi[0]), 2), round(float(top), 2), round(float(hi[1]), 2)]],
             'foot_dmr': cy, 'base_model': cy, 'top': round(cy + top, 2), 'height': round(float(top), 2), 'height_expected': None,
             'dist_ref': 0.0, 'tris': {'source': 0, 'lod0': 0, 'lod1': 0}, 'budget': 60000,
             'replaces_ruian': [r['kod'] for r in sel], 'replaces_cover': {}, 'source_ids': [p['id'] for p in parts],
             'bytes': 0, 'sha256': ''}
    out = {'id': LID, 'origin': org, 'bbox_local': entry['bbox_local'], 'height': entry['height'], 'foot_dmr': cy, 'base_model': cy,
           'source': '© přispěvatelé OpenStreetMap (ODbL 1.0), budovy RÚIAN, DMR 5G',
           'axis': {'o': [round(float(ax_o[0]), 2), round(float(ax_o[1]), 2)], 'deg': round(ax_deg, 4)},
           'lines': {'west': list(lines[(1, 0)]), 'west_up': list(lines[(1, 1)]), 'east': list(lines[(-1, 0)]),
                     'east_up': list(lines[(-1, 1)]), 's_kink': S_KINK}, 's_range': list(S_RANGE),
           'square': loc(SQ), 'monument': loc(MON), 'monument_statue': loc([monn])[0],
           'terrain': {'s': gs.tolist(), 't': gt.tolist(), 'h': np.round(Hg, 2).tolist()},
           'replaces_ruian': entry['replaces_ruian'],
           'shared_ruian': [{'kod': r['kod'], 'landmark': r['landmark']} for r in shared], 'skipped': skipped,
           'osm_parts': parts, 'ruian': sel, 'manifest_entry': entry}
    # dvě dominanty (limit souboru 1,5 MiB): vaclavske_namesti = plocha náměstí, východní fronta, dolní konec a kiosky;
    # vaclavske_namesti_z = západní fronta (sudá čísla). Stejný origin, osy a terén.
    def subset(lid, name, rs, with_square):
        e = dict(entry, id=lid, name=name, file=lid + '.glb', replaces_ruian=[r['kod'] for r in rs],
                 source_ids=[q['id'] for q in parts if q['ruian'] in {r['kod'] for r in rs}])
        pts = np.array([q for r in rs for q in r['rings'][0]] + (loc(SQ) if with_square else []))
        tp = max([r['foot'] + r['ridge'] for r in rs] + [1.0])
        bl, bh = pts.min(0), pts.max(0)
        e['bbox_local'] = [[round(float(bl[0]), 2), round(float(Hg.min()), 2), round(float(bl[1]), 2)],
                           [round(float(bh[0]), 2), round(float(tp), 2), round(float(bh[1]), 2)]]
        e['top'], e['height'] = round(cy + tp, 2), round(float(tp), 2)
        o2 = dict(out, id=lid, ruian=rs, replaces_ruian=e['replaces_ruian'], manifest_entry=e, bbox_local=e['bbox_local'],
                  height=e['height'], osm_parts=[q for q in parts if q['ruian'] in set(e['replaces_ruian'])])
        q = os.path.join(HERE, 'data', lid + '.json')
        with open(q, 'w', encoding='utf8') as f:
            json.dump(o2, f, ensure_ascii=False)
        print('  -> %s: %d budov, %s' % (lid, len(rs), os.path.relpath(q, ROOT)))
        return q
    p = subset(LID, 'Václavské náměstí', [r for r in sel if r['side'] != 1], True)
    subset(LID + '_z', 'Václavské náměstí – západní strana', [r for r in sel if r['side'] == 1], False)
    print('%s: origin %s, osa %.2f°, %d budov RÚIAN (+%d jiných dominant, %d pod pomníkem), %d částí OSM -> %s' % (
        LID, org, ax_deg, len(sel), len(shared), len(skipped), len(parts), os.path.relpath(p, ROOT)))
    print('terén: %.1f … %.1f m nad origin' % (Hg.min(), Hg.max()))
    for r in sel:
        nm = [q['tags'].get('name') for q in parts if q['ruian'] == r['kod'] and q['tags'].get('name')]
        lv = [q['tags'].get('building:levels') for q in parts if q['ruian'] == r['kod'] and q['tags'].get('building:levels')]
        print('  %+d %9d s %5.0f–%5.0f průčelí %5.1f okap %4.1f hřeben %4.1f pata %+.2f terén %+.1f…%+.1f %s %s %s' % (
            r['side'], r['kod'], r['s'][0], r['s'][1], r['front'], r['eave'], r['ridge'], r['foot'], r['terrain_min'],
            r['terrain_max'], 'kiosek' if r['pavilion'] else '', ', '.join(nm), ('podl. ' + '/'.join(lv)) if lv else ''))


if __name__ == '__main__':
    main()
