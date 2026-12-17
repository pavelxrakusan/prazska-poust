"""Výška, okap, hřeben, typ a orientace střechy budovy z rastru relativních výšek IPR a terénu DMR 5G.

Postup (analyze):
 1. Půdorys (prstence ve světových souřadnicích x východ, z jih) -> maska v mřížce rastru 1 m, eroze o 1 px
    (ořez šumu u hran: okapy, stěny, přesah stromů).
 2. Absolutní povrch střechy = relativní výška (IPR) + terén DMR 5G v pixelu (svah pod domem se tak neprojeví
    jako sklon střechy). Pata = 5. percentil terénu pod půdorysem; výšky se udávají nad patou.
 3. Orientovaný obdélník (minimální plocha). Proložení modelů střechy (robustní oříznuté čtverce):
    plochá, pultová (rovina), sedlová (hřeben podél delší nebo kratší osy, posun hřebene), valbová/stanová
    (stejný sklon, hřeben zkrácený o 2e). Výběr nejlepšího modelu podle reziduí, složitá = žádný nesedí.
 4. Bez signálu v rastru (novostavba, mimo pokrytí) záloha z počtu podlaží (3 m na patro + 1 m) a typu podle využití.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import bld_geom, bld_io, bld_raster  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from scipy import ndimage  # noqa: E402

USE_TERRAIN = True      # přičíst terén k relativní výšce (viz modul)
MAX_PTS = 3000          # nejvíc bodů na budovu (u velkých se bere pravidelný výběr)
CLIP2 = 1.5 ** 2        # ořez čtverce rezidua (robustní ztráta), m2
HMAX = 250.0

# Typické počty podlaží, když RÚIAN počet neuvádí a není signál v rastru (jen pro zálohu)
DEFAULT_FLOORS = {1: 2, 2: 2, 3: 2, 4: 1, 5: 2, 6: 4, 7: 2, 8: 1, 9: 2, 10: 2, 11: 3, 12: 2, 13: 1, 14: 3, 15: 2,
                  16: 1, 17: 2, 18: 1, 19: 1, 20: 3, 21: 1}
PITCHED_USE = {2, 3, 4, 7, 8}      # zemědělská usedlost, objekt k bydlení, lesního hosp., rodinný dům, rekreace
FALLBACK_SLOPE = math.radians(35)
CLIPPED = lambda r: np.sqrt(np.mean(np.minimum(r * r, CLIP2), axis=-1))   # noqa: E731


def _fit_g(h, G):
    """h ≈ H - s * G pro řádky G (K x n). Vrací H, s, robustní rms (K)."""
    hm = h.mean()
    gm = G.mean(axis=1)
    gc = G - gm[:, None]
    hc = h - hm
    var = (gc * gc).mean(axis=1) + 1e-12
    cov = (gc * hc).mean(axis=1)
    s = -cov / var
    H = hm + s * gm
    res = hc[None, :] + s[:, None] * gc
    return H, s, CLIPPED(res)


def _fit_plane(u, v, h):
    A = np.column_stack([np.ones_like(u), u, v])
    keep = np.ones(len(h), dtype=bool)
    c = None
    for _ in range(2):
        c, *_r = np.linalg.lstsq(A[keep], h[keep], rcond=None)
        res = h - A @ c
        thr = np.quantile(np.abs(res), 0.85)
        keep = np.abs(res) <= max(thr, 0.3)
        if keep.sum() < 4:
            break
    res = h - A @ c
    return c, float(CLIPPED(res))


def fit_roof(u, v, h, a, b):
    """u (delší osa), v (kratší) a h: souřadnice bodů a výška; a >= b poloviční rozměry. Vrací dict výsledku."""
    n = len(h)
    med = float(np.median(h))
    rms_flat = float(CLIPPED(h - med))
    out = {'type': bld_io.ROOF_FLAT, 'rms': rms_flat, 'rms_flat': rms_flat, 'H': med, 'eave': med, 'ridge': med,
           'slope': 0.0, 'ridge_axis': 0, 'off': 0.0, 'ridge_len': 0.0, 'up_angle': 0.0}
    if n < 12 or a < 1.5:
        return out
    cands = []
    # --- pultová
    c, rms = _fit_plane(u, v, h)
    gr = math.hypot(c[1], c[2])
    pe = [c[0] + sx * c[1] * a + sy * c[2] * b for sx in (-1, 1) for sy in (-1, 1)]
    cands.append(('mono', rms, dict(slope=math.atan(gr), eave=min(pe), ridge=max(pe), up_angle=math.atan2(c[2], c[1]), H=max(pe))))
    # --- sedlová: hřeben podél delší osy (g = |v - vc|) a podél kratší (g = |u - uc|)
    vcs = np.linspace(-0.3 * b, 0.3 * b, 13)
    H, s, rm = _fit_g(h, np.abs(v[None, :] - vcs[:, None]))
    k = int(np.argmin(rm))
    cands.append(('gable_l', float(rm[k]), dict(slope=math.atan(s[k]), H=float(H[k]), off=float(vcs[k]), ridge_axis=0,
                                                eave=float(H[k] - s[k] * b), ridge=float(H[k]), ridge_len=2 * a)))
    if b > 2.0:
        ucs = np.linspace(-0.3 * a, 0.3 * a, 13)
        H, s, rm = _fit_g(h, np.abs(u[None, :] - ucs[:, None]))
        k = int(np.argmin(rm))
        cands.append(('gable_s', float(rm[k]), dict(slope=math.atan(s[k]), H=float(H[k]), off=float(-ucs[k]), ridge_axis=1,
                                                    eave=float(H[k] - s[k] * a), ridge=float(H[k]), ridge_len=2 * b)))
    # --- valbová / stanová: g = max(|v - vc|, (|u| - e)+), e od 0 do a
    es = np.unique(np.concatenate([a * np.array([0.0, 0.15, 0.3, 0.45, 0.6, 0.75]), [max(a - b, 0.0)]]))
    vcs = np.array([-0.15 * b, 0.0, 0.15 * b])
    G = np.maximum(np.abs(v[None, None, :] - vcs[:, None, None]),
                   np.maximum(np.abs(u)[None, None, :] - es[None, :, None], 0)).reshape(-1, n)
    H, s, rm = _fit_g(h, G)
    k = int(np.argmin(rm))
    ivc, ie = divmod(k, len(es))
    e = float(es[ie])
    cands.append(('hip', float(rm[k]) * 1.15, dict(slope=math.atan(s[k]), H=float(H[k]), off=float(vcs[ivc]), ridge_axis=0,
                                                   eave=float(H[k] - s[k] * b), ridge=float(H[k]), ridge_len=2 * e,
                                                   true_rms=float(rm[k]))))
    best = min(cands, key=lambda t: t[1])
    kind, rms, p = best
    if kind == 'gable_s' and 'gable_l' in [c[0] for c in cands]:
        gl = [c for c in cands if c[0] == 'gable_l'][0]
        if gl[1] <= rms / 0.85:
            kind, rms, p = gl
            best = gl
    rms = p.pop('true_rms', rms)
    deg = math.degrees(p['slope'])
    relief = p['ridge'] - p['eave']
    ok_slope = (3.0 <= deg <= 50.0) if kind == 'mono' else (6.0 <= deg <= 65.0)
    better = rms < 0.8 * rms_flat and (rms_flat - rms) > 0.12 and relief > 0.7
    if ok_slope and better:
        if rms > 1.0:
            out.update(type=bld_io.ROOF_COMPLEX, rms=rms, ridge=float(np.quantile(h, 0.95)), eave=float(np.quantile(h, 0.5)))
            return out
        if kind == 'mono':
            t = bld_io.ROOF_MONO
        elif kind.startswith('gable'):
            t = bld_io.ROOF_GABLE
        else:
            t = bld_io.ROOF_PYR if (p['ridge_len'] < max(0.2 * a, 1.5) or b > 0.82 * a) else bld_io.ROOF_HIP
        out.update(p)
        out.update(type=t, rms=rms)
        return out
    if rms_flat > 0.7 + 0.02 * med:
        out.update(type=bld_io.ROOF_COMPLEX, ridge=float(np.quantile(h, 0.95)), eave=float(np.quantile(h, 0.5)))
        out['H'] = out['ridge']
        return out
    return out


def _decode_use(attrs):
    return int(attrs.get('zpusobvyuzitikod') or 0)


def fallback_height(attrs, area, b):
    """(eave, ridge, typ střechy, zdroj výšky) bez rastru: 3 m na podlaží + 1 m; sklon 35° pro sedlovou."""
    use = _decode_use(attrs)
    fl = int(attrs.get('pocetpodlazi') or 0)
    src = 1
    if fl <= 0:
        fl = DEFAULT_FLOORS.get(use, 1)
        src = 2
    pitched = use in PITCHED_USE or (use == 6 and fl <= 3)
    if area < 10:
        pitched = False
    if not pitched:
        h = fl * 3.0 + 1.0
        return h, h, bld_io.ROOF_FLAT, src
    eave = fl * 3.0
    return eave, eave + min(math.tan(FALLBACK_SLOPE) * b, 6.0), bld_io.ROOF_GABLE, src


def analyze(rings, attrs, area, rast, terr):
    """rings: seznam prstenců N x 2 (světové x,z; vnější kladná plocha, díry záporná). Vrací dict polí záznamu
    (bez id a řetězců) a pomocné údaje."""
    outers = [r for r in rings if bld_geom.signed_area(r) > 0] or rings[:1]
    allpts = np.vstack(outers)
    cx, cz, ux, uz, a, b = bld_geom.min_area_rect(allpts)
    vx, vz = -uz, ux
    xmin, zmin = allpts.min(axis=0)
    xmax, zmax = allpts.max(axis=0)
    i0 = int(math.floor(xmin + bld_raster.PX_X)) - 1
    j0 = int(math.floor(zmin + bld_raster.PX_Z)) - 1
    i1 = int(math.floor(xmax + bld_raster.PX_X)) + 2
    j1 = int(math.floor(zmax + bld_raster.PX_Z)) + 2
    w, hh = i1 - i0, j1 - j0
    img = Image.new('L', (w, hh), 0)
    dr = ImageDraw.Draw(img)
    for r in rings:
        pts = [(float(x + bld_raster.PX_X - i0 - 0.5), float(z + bld_raster.PX_Z - j0 - 0.5)) for x, z in r]
        dr.polygon(pts, fill=1 if bld_geom.signed_area(r) > 0 else 0)
    mask = np.asarray(img, dtype=bool)
    win, covered = rast.window(i0, j0, i1, hh + j0)
    er = ndimage.binary_erosion(mask, structure=ndimage.generate_binary_structure(2, 1), border_value=0)
    use_er = er.sum() >= 8
    sel = er if use_er else mask
    rr, cc = np.nonzero(mask)
    if len(rr) == 0:
        rr = np.array([hh // 2]); cc = np.array([w // 2])
        mask[hh // 2, w // 2] = True
    if len(rr) > MAX_PTS:
        st = int(math.ceil(len(rr) / MAX_PTS))
        rr, cc = rr[::st], cc[::st]
    px = cc + i0 + 0.5 - bld_raster.PX_X       # světové x středů pixelů
    pz = rr + j0 + 0.5 - bld_raster.PX_Z
    terrain = terr.sample(px, pz)
    foot = float(np.quantile(terrain, 0.05))
    trange = float(np.quantile(terrain, 0.95) - foot)
    nd = win[rr, cc].astype(np.float64) * 0.1
    ine = sel[rr, cc]
    res = {'foot': foot, 'terr_range': trange, 'cx': cx, 'cz': cz, 'covered': covered}
    nds = nd[ine] if ine.any() else nd
    signal = len(nds) > 0 and float(np.quantile(nds, 0.75)) >= 1.0
    roof_fallback = False
    if signal:
        sg = ine if ine.any() else np.ones(len(nd), dtype=bool)
        hrel = nd[sg] + (terrain[sg] if USE_TERRAIN else foot) - foot
        # outliery nízko (nezastavěné mezery v masce) a vysoko (komíny, přesah stromů se nebere – eroze)
        med = float(np.median(hrel))
        keepm = hrel > (0.5 * med if med >= 3 else 0.0)
        if keepm.sum() < 6:
            keepm[:] = True
        dx = px[sg][keepm] - cx
        dz = pz[sg][keepm] - cz
        u = dx * ux + dz * uz
        v = dx * vx + dz * vz
        fr = fit_roof(u, v, hrel[keepm], a, b)
        t = fr['type']
        res.update(hsrc=0, rms=fr['rms'], type=t, slope=fr['slope'])
        if t in (bld_io.ROOF_FLAT, bld_io.ROOF_COMPLEX):
            # plochá: výška = medián; složitá: okap = medián, hřeben = p95
            eave, ridge = fr['eave'], fr['ridge']
            if t == bld_io.ROOF_COMPLEX:
                eave, ridge = float(np.quantile(hrel, 0.5)), float(np.quantile(hrel, 0.95))
            res.update(eave=eave, ridge=ridge, ang=math.atan2(uz, ux), ra=a, rb=b, ridge_len=0.0, off=0.0)
        elif t == bld_io.ROOF_MONO:
            wx = math.cos(fr['up_angle']) * ux + math.sin(fr['up_angle']) * vx     # směr vzestupu v (u,v) -> svět
            wz = math.cos(fr['up_angle']) * uz + math.sin(fr['up_angle']) * vz
            res.update(eave=fr['eave'], ridge=fr['ridge'], ang=math.atan2(wz, wx), ra=a, rb=b, ridge_len=0.0, off=0.0)
        else:
            if fr['ridge_axis'] == 0:
                ang = math.atan2(uz, ux); ra, rb = a, b
            else:
                ang = math.atan2(vz, vx); ra, rb = b, a
            res.update(eave=fr['eave'], ridge=fr['ridge'], ang=ang, ra=ra, rb=rb, ridge_len=fr['ridge_len'], off=fr['off'])
    else:
        eave, ridge, t, src = fallback_height(attrs, area, b)
        res.update(hsrc=src, rms=0.0, type=t, eave=eave, ridge=ridge, ang=math.atan2(uz, ux), ra=a, rb=b,
                   ridge_len=2 * a if t == bld_io.ROOF_GABLE else 0.0, off=0.0,
                   slope=FALLBACK_SLOPE if t == bld_io.ROOF_GABLE else 0.0)
        roof_fallback = True
    res['roof_fallback'] = roof_fallback
    res['eave'] = float(min(max(res['eave'], 0.0), HMAX))
    res['ridge'] = float(min(max(res['ridge'], res['eave']), HMAX))
    return res
