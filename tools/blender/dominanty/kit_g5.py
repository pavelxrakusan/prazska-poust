"""Doplňky stavebnice pro skupinu G5 (Staroměstské náměstí): měšťanské domy do náměstí (fasáda po osách a patrech,
podloubí, štíty, vikýře), dlažba kopírující terén, ořez mnohoúhelníků a trojúhelníkování. kit.py jen čte.

Konvence jako kit.py: rámec stěny (s podél stěny zleva doprava při pohledu zvenku, y nahoru, n ven), plochy CCW při
pohledu zvenku.
"""
import math

import numpy as np

import kit
from kit import wall_box, ngon

# ------------------------------------------------------------------------------------------------ materiály G5
# Barvy podle fotek z Wikimedia Commons (.cache/ref/dominanty/staromestske_namesti/, jen lokálně), odhad mediánu plochy.
G5_MATS = {
    'g5_kinsky': ((236, 214, 204), 0.0, 'palác Kinských: světle růžová omítka (fotka 03_kinsky)'),
    'g5_kinsky_stuk': ((206, 120, 104), 0.0, 'palác Kinských: cihlově růžové rokokové štuky'),
    'g5_ruzova_syta': ((214, 160, 150), 0.0, 'sytě růžová omítka (Sixtův dům, růžový dům na severní straně)'),
    'g5_losos': ((222, 170, 140), 0.0, 'lososová omítka (U Kamenného stolu, fotka 06_jih)'),
    'g5_zelenkava': ((214, 222, 178), 0.0, 'světle žlutozelená omítka (U Lazara, fotka 06_jih)'),
    'g5_zluta_secese': ((228, 204, 120), 0.0, 'žlutá secesní omítka Městské pojišťovny (fotka 01_sever)'),
    'g5_okr_syty': ((214, 170, 102), 0.0, 'sytě okrová omítka'),
    'g5_cervena_liska': ((204, 104, 76), 0.0, 'oranžovočervená omítka domu U Červené lišky (fotka 08_jihozapad)'),
    'g5_modra_hvezda': ((96, 122, 186), 0.0, 'modrá omítka domu U Modré hvězdy (fotka 08_jihozapad)'),
    'g5_storch': ((230, 216, 186), 0.0, 'Štorchův dům: krémový podklad malby (fotka 09_storch)'),
    'g5_malba_okr': ((186, 140, 86), 0.0, 'malba Štorchova domu: okrové a hnědé plochy'),
    'g5_malba_zelena': ((134, 150, 104), 0.0, 'malba: zelené úponky'),
    'g5_sgrafito_tmave': ((92, 92, 90), 0.0, 'tmavá kresba sgrafit (U Minuty)'),
    'g5_sgrafito_svetle': ((226, 222, 210), 0.0, 'světlý podklad sgrafit (U Minuty)'),
    'g5_zvon_kamen': ((214, 198, 166), 0.0, 'dům U Kamenného zvonu: světlý pískovcový kvádr (fotka 04_zvon)'),
    'g5_zvon_kamen_tmavy': ((170, 150, 118), 0.0, 'U Kamenného zvonu: tmavší kvádry, sokl'),
    'g5_dlazba': ((112, 110, 107), 0.0, 'žulová dlažba náměstí (kostky, fotka 00_aerial)'),
    'g5_dlazba_svetla': ((128, 125, 119), 0.0, 'světlejší pruhy dlažby'),
    'g5_zula_tmava': ((84, 82, 80), 0.05, 'tmavá leštěná žula podstavce Husova pomníku'),
    'g5_bronz': ((52, 50, 42), 0.3, 'tmavý bronz s patinou (Husův pomník, fotka 10_hus)'),
    'g5_mosaz': ((200, 168, 92), 0.7, 'mosazný pás pražského poledníku'),
    'g5_mozaika': ((176, 150, 96), 0.4, 'mozaika ve štítu Městské pojišťovny (zlatavě zelená, fotka 01_sever)'),
    'g5_patina': ((70, 104, 86), 0.3, 'zelená patina bronzu (Husův pomník, fotka 10_hus)'),
    'g5_zelen': ((74, 88, 48), 0.0, 'záhon a živý plot kolem Husova pomníku (fotka 00_aerial)'),
    'g5_lavicka': ((96, 80, 62), 0.0, 'dřevěné lavice'),
    'g5_terasa': ((170, 168, 160), 0.0, 'kamenné stupně a obruby'),
}
for _k, _v in G5_MATS.items():
    kit.MATS.setdefault(_k, _v)


# ------------------------------------------------------------------------------------------------ 2D geometrie
def pip(pt, ring):
    xq, zq = pt
    ins = False
    n = len(ring)
    for i in range(n):
        x1, z1 = ring[i]
        x2, z2 = ring[(i + 1) % n]
        if (z1 > zq) != (z2 > zq) and xq < (x2 - x1) * (zq - z1) / ((z2 - z1) or 1e-12) + x1:
            ins = not ins
    return ins


def seg_dist(p, a, b):
    p, a, b = (np.asarray(v, float) for v in (p, a, b))
    ab = b - a
    t = float(np.clip(np.dot(p - a, ab) / max(1e-9, float(np.dot(ab, ab))), 0, 1))
    return float(np.linalg.norm(p - (a + t * ab)))


def ring_dist(p, ring):
    n = len(ring)
    return min(seg_dist(p, ring[i], ring[(i + 1) % n]) for i in range(n))


def clip_convex(subject, clip):
    """Sutherland–Hodgman: mnohoúhelník subject (libovolný) oříznutý konvexním clip (CCW). Seznam bodů (x, z)."""
    out = list(subject)
    n = len(clip)
    for i in range(n):
        a, b = clip[i], clip[(i + 1) % n]
        inp = out
        out = []
        if not inp:
            break

        def inside(p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= -1e-9

        def isect(p, q):
            dx, dz = q[0] - p[0], q[1] - p[1]
            ex, ez = b[0] - a[0], b[1] - a[1]
            den = dx * ez - dz * ex
            if abs(den) < 1e-12:
                return q
            t = ((a[0] - p[0]) * ez - (a[1] - p[1]) * ex) / den
            return (p[0] + dx * t, p[1] + dz * t)
        for j in range(len(inp)):
            p, q = inp[j - 1], inp[j]
            if inside(q):
                if not inside(p):
                    out.append(isect(p, q))
                out.append(q)
            elif inside(p):
                out.append(isect(p, q))
    return out


def ear_clip(poly):
    """Trojúhelníky 2D mnohoúhelníku (indexy). Orientace libovolná, degenerované kusy se zahodí."""
    P = [tuple(p) for p in poly]
    n = len(P)
    if n < 3:
        return []
    idx = list(range(n))
    if kit.area2(P) < 0:
        idx = idx[::-1]

    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 20 * n:
        guard += 1
        m = len(idx)
        cut = False
        for k in range(m):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % m]
            a, b, c = P[i0], P[i1], P[i2]
            if cr(a, b, c) <= 1e-10:
                continue
            ok = True
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                p = P[j]
                if cr(a, b, p) >= -1e-10 and cr(b, c, p) >= -1e-10 and cr(c, a, p) >= -1e-10:
                    ok = False
                    break
            if ok:
                tris.append((i0, i1, i2))
                idx.pop(k)
                cut = True
                break
        if not cut:
            # zbytek je degenerovaný (mosty z ořezu): odstranit kolineární vrchol a zkusit dál
            for k in range(len(idx)):
                i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
                if abs(cr(P[i0], P[i1], P[i2])) < 1e-8:
                    idx.pop(k)
                    cut = True
                    break
            if not cut:
                break
    if len(idx) == 3 and cr(P[idx[0]], P[idx[1]], P[idx[2]]) > 1e-10:
        tris.append(tuple(idx))
    return tris


class DMR:
    """Bilineární výška z mřížky square_dmr (footprints.py), vyhlazená 3 × 3 (lokálně, m nad origin)."""

    def __init__(self, d):
        h = np.array(d['h'], float)
        hp = np.pad(h, 1, mode='edge')
        self.h = sum(hp[1 + a:hp.shape[0] - 1 + a, 1 + b:hp.shape[1] - 1 + b] for a in (-1, 0, 1) for b in (-1, 0, 1)) / 9.0
        self.x0, self.z0, self.st = d['x0'], d['z0'], d['step']

    def __call__(self, x, z):
        fx = np.clip((x - self.x0) / self.st, 0, self.h.shape[1] - 1.001)
        fz = np.clip((z - self.z0) / self.st, 0, self.h.shape[0] - 1.001)
        i, j = int(fx), int(fz)
        tx, tz = fx - i, fz - j
        h = self.h
        return float(h[j, i] * (1 - tx) * (1 - tz) + h[j, i + 1] * tx * (1 - tz) + h[j + 1, i] * (1 - tx) * tz +
                     h[j + 1, i + 1] * tx * tz)


def paving(G, ring, dmr, cell=4.0, lift=0.15, m='g5_dlazba', m_light='g5_dlazba_svetla', light=None):
    """Dlažba nad plochou ring (x, z) po buňkách cell m, výšky z DMR + lift. Buňky na okraji ořezané přesně podle
    obrysu. light(x, z) -> True: světlejší dlažba (pásy podél průčelí a kolem pomníků, fotka 00_aerial); jinak
    středně šedé kostky s jemnou nepravidelnou změnou odstínu (bez pravidelné mřížky)."""
    R = kit.ring_pos(ring)
    lo = np.min(np.asarray(R), 0)
    hi = np.max(np.asarray(R), 0)
    nx = int(math.ceil((hi[0] - lo[0]) / cell))
    nz = int(math.ceil((hi[1] - lo[1]) / cell))
    for i in range(nx):
        for j in range(nz):
            x0, z0 = lo[0] + i * cell, lo[1] + j * cell
            q = [(x0, z0), (x0 + cell, z0), (x0 + cell, z0 + cell), (x0, z0 + cell)]
            q = kit.ring_pos(q)
            corners_in = [pip(p, R) for p in q]
            if all(corners_in) and ring_dist((x0 + cell / 2, z0 + cell / 2), R) > cell:
                pc = q
            else:
                pc = clip_convex(R, q)
                if len(pc) < 3 or abs(kit.area2(pc)) < 0.05:
                    continue
            cx, cz = x0 + cell / 2, z0 + cell / 2
            sh = 1.0 + 0.025 * math.sin(cx * 0.37 + cz * 0.23) * math.sin(cz * 0.29 - cx * 0.11)
            mm = (m_light if (light and light(cx, cz)) else m, sh)
            for t in ear_clip(pc):
                pts = [pc[k] for k in t]
                P3 = [(p[0], dmr(p[0], p[1]) + lift, p[1]) for p in pts]
                G.poly_away(P3, mm, (pts[0][0], -100.0, pts[0][1]))


# ------------------------------------------------------------------------------------------------ fasády domů
def axes_pos(L, n, margin=None):
    """Středy n okenních os rovnoměrně po délce L."""
    sp = L / max(1, n)
    return [sp * (i + 0.5) for i in range(n)]


def roof_dormers(G, L, eave, ridge, depth, n, m_roof='tasky', m_front='omitka_bila', w=1.3):
    """Vikýře v přední ploše střechy (rámec stěny průčelí: s 0..L, n ven). depth = vzdálenost hřebene od líce."""
    if G.lod >= 1 or n <= 0:
        return
    slope = (ridge - eave) / max(1.0, depth)
    for s in axes_pos(L, n):
        d0 = 1.6
        y_at = eave + slope * d0
        with G.at(kit.Frame.make((0, 0, -d0))):
            kit.lucarne(G, s, y_at - 0.5, w, 1.4, 0.6, 2.2, m_roof=m_roof, m_front=m_front, m_win='sklo')


def facade(G, L, y0, eave, st):
    """Průčelí měšťanského domu v rámci stěny (s 0..L, y od paty y0 do okapu eave, n ven).
    st: m (omítka), trim (šambrány, římsy), floors (vč. přízemí), axes (okenní osy), gf (výška přízemí),
    ground ('shop' výlohy, 'arcade' podloubí, 'portal', 'plain'), arc (počet oblouků), arc_kind ('round', 'pointed',
    'segment'), win (šířka okna), head (None, 'cornice', 'tri', 'seg': nadokenní římsy), bands (kordony),
    pilasters (lizény na krajích), gable (None, 'tri', 'curved', 'stepped', 'venetian', 'attic'), grise (výška štítu),
    gw (šířka štítu / L), oculus (okulus ve štítu), gwin (okna ve štítu)."""
    lod0 = G.lod == 0
    m = st['m']
    trim = st.get('trim', 'stuk')
    floors = st.get('floors', 4)
    axes = st.get('axes', max(1, int(round(L / 3.2))))
    gf = y0 + st.get('gf', 4.6)
    ground = st.get('ground', 'shop')
    S = axes_pos(L, axes)
    sp = L / axes
    # --- přízemí
    if ground == 'arcade':
        n = st.get('arc', axes)
        h = gf - y0 - 0.6
        kind = st.get('arc_kind', 'round')
        pier = st.get('pier', max(0.8, min(1.4, L / n * 0.22)))
        if lod0:
            outs = kit.arcade(G, 0.0, L, n, y0, h, kind, st.get('arc_k', 0.8), pier=pier, depth=3.2, m_wall=m, m_in='cerna',
                              m_pier=st.get('m_pier', m))
            G.wall_with_openings(L, y0, gf, outs, m, sub=50.0)
        else:
            G.quad((0, y0, 0), (L, y0, 0), (L, gf, 0), (0, gf, 0), m)
            kit.arcade(G, 0.0, L, n, y0, h, kind, st.get('arc_k', 0.8), pier=pier, m_in='cerna')
    else:
        G.quad((0, y0, 0), (L, y0, 0), (L, gf, 0), (0, gf, 0), m, 5.0)
        if ground == 'shop' and lod0:
            for i, s in enumerate(S):
                w = min(2.4, sp * 0.62)
                if True:
                    G.poly([(s - w / 2, y0 + 0.5, 0.05), (s + w / 2, y0 + 0.5, 0.05), (s + w / 2, gf - 1.0, 0.05),
                            (s - w / 2, gf - 1.0, 0.05)], 'sklo')
        elif ground == 'portal':
            ps = st.get('portal_s', L / 2)
            o = kit.window_outline(ps, y0, 2.4, gf - y0 - 0.5, st.get('arc_kind', 'round'), 0.8)
            G.poly([(p[0], p[1], 0.05) for p in o], 'drevo' if lod0 else 'cerna')
            if lod0:
                kit._band(G, kit.shrink_sy(o, -0.35), o, 0.15, trim, side=True)
            for s in S:
                if abs(s - ps) > 1.8 and lod0:
                    kit.rect_window(G, s, y0 + 1.4, min(1.2, sp * 0.42), 1.9, depth=0.15, m_trim=trim, sill=lod0)
    if lod0 and st.get('plinth', True):
        wall_box(G, 0.0, L, gf - 0.45, gf, 0.0, 0.22, trim, ends=False)      # kordonová římsa nad přízemím
    # --- patra
    G.quad((0, gf, 0), (L, gf, 0), (L, eave, 0), (0, eave, 0), m, st.get('sub', 6.0))
    nf = max(1, floors - 1)
    fh = (eave - 0.9 - gf) / nf
    ww = st.get('win', min(1.3, sp * 0.42))
    for f in range(nf if lod0 else 0):
        yb = gf + f * fh + fh * 0.28
        wh = min(2.5, fh * 0.56) * (1.08 if f == 0 and st.get('piano', False) else 1.0)
        for s in S:
            kit.rect_window(G, s, yb, ww, wh, depth=0.16, m_trim=trim, sill=lod0, lintel=lod0 and st.get('head') == 'cornice',
                            frame_w=0.12 if (lod0 and st.get('frame', False)) else 0.0)
            if lod0 and st.get('head') in ('tri', 'seg') and f < nf - 1:
                y1 = yb + wh + 0.12
                if st['head'] == 'tri':
                    G.poly([(s - ww / 2 - 0.25, y1, 0.14), (s + ww / 2 + 0.25, y1, 0.14), (s, y1 + 0.5, 0.14)], trim)
                else:
                    wall_box(G, s - ww / 2 - 0.2, s + ww / 2 + 0.2, y1, y1 + 0.28, 0.0, 0.16, trim, ends=False)
        if lod0 and st.get('bands', True) and f > 0:
            wall_box(G, 0.0, L, gf + f * fh - 0.08, gf + f * fh + 0.14, 0.0, 0.12, trim, ends=False, bottom=False)
    if lod0 and st.get('pilasters', True):
        for s in (0.35, L - 0.35):
            wall_box(G, s - 0.3, s + 0.3, gf, eave - 0.5, 0.0, 0.14, trim, bottom=False)
    # --- korunní římsa
    wall_box(G, -0.05, L + 0.05, eave - 0.55, eave, 0.0, 0.5 if lod0 else 0.3, trim, ends=lod0)
    # --- štít / atika nad římsou
    gk = st.get('gable')
    if gk:
        gw = min(L, L * st.get('gw', 0.75))
        gr = st.get('grise', 5.0)
        s0 = (L - gw) / 2
        with G.at(kit.Frame.make((s0, 0, 0))):
            if gk == 'attic':
                wall_box(G, -s0, L - s0, eave, eave + gr * 0.35, -0.3, 0.12, m, ends=True)
                if lod0:
                    wall_box(G, -s0 - 0.05, L - s0 + 0.05, eave + gr * 0.35, eave + gr * 0.35 + 0.18, -0.3, 0.25, trim)
                    for k in range(int(L / 0.9)):           # balustráda: kuželky jako svislé lišty
                        ss = -s0 + 0.45 + k * 0.9
                        if ss < L - s0 - 0.3:
                            wall_box(G, ss - 0.1, ss + 0.1, eave + 0.1, eave + gr * 0.33, 0.12, 0.2, trim, top=False,
                                     bottom=False)
            else:
                kit.gable(G, gw, eave - 0.05, gr, n0=-min(3.0, gr * 0.6), n1=0.12, m=m, kind=gk, steps=st.get('steps', 3),
                          m_trim=trim if lod0 else None, pinnacles=lod0 and st.get('pinn', False))
                if st.get('oculus', True):
                    yo = eave + gr * 0.5
                    G.poly([(gw / 2 + 0.5 * math.cos(2 * math.pi * k / (8 if lod0 else 4)), yo + 0.5 * math.sin(2 * math.pi * k / (8 if lod0 else 4)), 0.16)
                            for k in range(8 if lod0 else 4)], 'sklo')
                gwin = st.get('gwin', 0)
                if gwin and lod0:
                    for s in axes_pos(gw * 0.7, gwin):
                        kit.rect_window(G, gw * 0.15 + s, eave + 0.6, 0.9, 1.4, depth=0.12, m_trim=trim)
                if lod0 and st.get('gtop'):     # socha / váza na vrcholu
                    G.box((gw / 2, eave + gr - 0.1, 0.0), (0.5, 0.25, 0.5), trim)
                    kit.statue(G, (gw / 2, 0.0), eave + gr + 0.1, st['gtop'], m='socha', facing=(0, 1))


def dominant_axis(rp):
    """Převládající směr hran (mod 90°, váha délka) a obdélník v těchto osách: (deg, u0, u1, v0, v1, zaplnění)."""
    acc = np.zeros(2)
    n = len(rp)
    for i in range(n):
        a, b = np.asarray(rp[i]), np.asarray(rp[(i + 1) % n])
        d = b - a
        L = np.linalg.norm(d)
        t = math.atan2(d[1], d[0])
        acc += L * np.array([math.cos(4 * t), math.sin(4 * t)])
    th = math.atan2(acc[1], acc[0]) / 4
    eu = np.array([math.cos(th), math.sin(th)])
    ev = np.array([-math.sin(th), math.cos(th)])
    P = np.asarray(rp)
    u, v = P @ eu, P @ ev
    du, dv = u.max() - u.min(), v.max() - v.min()
    if dv > du:          # osa u = delší strana
        th += math.pi / 2
        eu, ev = ev, -eu
        u, v = P @ eu, P @ ev
    fill = abs(kit.area2([tuple(p) for p in P])) / 2 / max(1e-6, (u.max() - u.min()) * (v.max() - v.min()))
    return math.degrees(th), u.min(), u.max(), v.min(), v.max(), fill


def block(G, rp, y0, eave, ridge, m_wall, m_roof, skip=None, nowin=None, back_win=False, cornice_m='stuk',
          gable_roof=True, fill_min=0.88):
    """Dům bloku (jako kit.house_block): stěny po obvodu (bez hran skip), římsa, okna na volných hranách (back_win),
    střecha: sedlová podél delší osy, když je půdorys skoro obdélník (zaplnění ≥ fill_min), jinak valba (roof_ring)."""
    n = len(rp)
    for i in range(n):
        a, b = rp[i], rp[(i + 1) % n]
        if skip and skip(i):
            continue
        G.quad((b[0], y0, b[1]), (a[0], y0, a[1]), (a[0], eave, a[1]), (b[0], eave, b[1]), m_wall, 6.0)
        if back_win and G.lod == 0 and not (nowin and nowin(i)):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L >= 5.0:
                with G.wall(a, b, 0.0, inside=kit.inside_pt(a, b)):
                    nf = max(1, int((eave - y0 - 1.0) / 3.6))
                    kit.facade_grid(G, L, y0 + 0.4, nf, (eave - y0 - 0.8) / nf, win_w=1.1, win_h=1.6, spacing=3.6,
                                    sill=False)
    if G.lod == 0:
        kit.cornice(G, rp, eave + 0.05, 0.4, 0.3, cornice_m, steps=1)
    rise = max(0.5, ridge - eave)
    deg, u0, u1, v0, v1, fill = dominant_axis(rp)
    if gable_roof and fill >= fill_min and n <= 10:
        with G.at(kit.Frame.axis((0.0, 0.0), deg)):
            kit.roof_gable(G, u0, u1, v0, v1, eave, ridge, m=m_roof, overhang=0.3, courses=6 if G.lod == 0 else 1,
                           sub=8.0, m_gable=m_wall, step=0.08)
        return 'gable', deg
    kit.roof_ring(G, rp, eave, rise, m_roof, inset=min(6.0, rise * 1.2))
    return 'ring', deg


def plain_wall(G, a, b, y0, y1, inside, m, sub=6.0):
    with G.wall(a, b, 0.0, inside=inside):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), m, sub)
