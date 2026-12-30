"""Doplňkové díly pro Vyšehrad (skála, hradby) a Podolskou vodárnu. kit.py jen pro čtení.

- DMR: výšky DMR 5G (data/<id>_dmr.npz z fp_vysehrad.py) v lokálních souřadnicích modelu (posun origin).
- rock(): skalní stěna jako síť těsně nad DMR (0,2–2,5 m po normále): vrstvy břidlice s převisy a římsami,
  zeleň na plošinách, rezavé skvrny. Simulace hry běží na DMR, model je jen vizuální.
- fort_wall(): barokní hradba po obrysu (líc na čáře OSM): výška ze schodu v DMR (vnější pata, vnitřní terén),
  eskarpa se sklonem, kamenný sokl a kordonová římsa, cihlový parapet, kvádrová nároží na výběžcích bastionů.
Konvence jako kit: x východ, y nahoru, z jih; CCW při pohledu zvenku.
"""
import math

import numpy as np

import kit
from kit import Frame

EXTRA_MATS = {
    'skala_bridlice': ((66, 63, 58), 0.04, 'tmavě šedohnědá algonkická břidlice (Vyšehradská skála)'),
    'skala_bridlice_svetla': ((88, 84, 76), 0.03, 'zvětralá světlejší břidlice (hrany vrstev)'),
    'skala_rez': ((88, 74, 60), 0.0, 'rezavé skvrny a výplavy na břidlici'),
    'zelen_skala': ((84, 96, 56), 0.0, 'tráva a křoví na římsách skály'),
    'zelen_tmava': ((58, 72, 44), 0.0, 'křoví, tmavá zeleň'),
    'piskovec_cerveny': ((150, 98, 82), 0.0, 'červenohnědý pískovec (portál Cihelné brány)'),
    'cihla_hradby': ((146, 90, 70), 0.0, 'režné cihly barokních hradeb (zvětralé)'),
    'cihla_hradby_tmava': ((118, 74, 60), 0.0, 'tmavší cihly, parapet hradeb'),
    'kamen_hradby': ((182, 168, 140), 0.0, 'pískovcové kvádry: nároží bastionů, sokl, kordonová římsa'),
    'omitka_hradby': ((204, 188, 152), 0.0, 'světlá okrová omítka / kámen jižních hradeb'),
    'kamen_nabrezi': ((92, 90, 86), 0.0, 'tmavé kyklopské zdivo nábřežní zdi'),
    'kamen_lazen': ((150, 136, 112), 0.0, 'lomový kámen zříceniny (Libušina lázeň)'),
    'omitka_vodarna': ((232, 222, 204), 0.0, 'krémová omítka Podolské vodárny'),
    'omitka_vodarna_stin': ((210, 198, 178), 0.0, 'krémová omítka v pozadí (vpadlé plochy)'),
    'med_vodarna': ((118, 170, 150), 0.35, 'světlá patinovaná měď (střechy vodárny)'),
    'pisek_sokl': ((150, 146, 138), 0.0, 'šedý žulový sokl'),
}


def add_mats():
    for k, v in EXTRA_MATS.items():
        kit.MATS.setdefault(k, v)


add_mats()


def fract(v):
    return v - np.floor(v)


def vnoise(x, z, f=1.0, seed=0.0):
    """Hladký pseudo-šum −1..1 (součet sinů), deterministický."""
    x, z = np.asarray(x, float) * f, np.asarray(z, float) * f
    return (np.sin(x * 1.7 + seed) * np.sin(z * 1.3 + 2.1 * seed) * 0.5 +
            np.sin(x * 0.63 + z * 0.91 + 3.7 + seed) * 0.3 + np.sin(x * 3.1 - z * 2.3 + seed * 5.0) * 0.2)


class DMR:
    """DMR v lokálních souřadnicích modelu: npz má mřížku k jinému počátku (off = posun počátku modelu od počátku
    mřížky (dx, dy, dz)); sample(x, z) vrací výšku y modelu."""

    def __init__(self, path, off=(0.0, 0.0, 0.0)):
        z = np.load(path)
        self.h = z['q'].astype(float) * float(z['quant']) + float(z['off'])
        self.x0, self.z0, self.st = float(z['x0']) - off[0], float(z['z0']) - off[2], float(z['step'])
        self.dy = off[1]

    def sample(self, x, z):
        x = np.asarray(x, float)
        z = np.asarray(z, float)
        c = (x - self.x0) / self.st
        r = (z - self.z0) / self.st
        c0 = np.clip(np.floor(c).astype(int), 0, self.h.shape[1] - 2)
        r0 = np.clip(np.floor(r).astype(int), 0, self.h.shape[0] - 2)
        fc = np.clip(c - c0, 0, 1)
        fr = np.clip(r - r0, 0, 1)
        g = self.h
        v = (g[r0, c0] * (1 - fc) * (1 - fr) + g[r0, c0 + 1] * fc * (1 - fr) + g[r0 + 1, c0] * (1 - fc) * fr +
             g[r0 + 1, c0 + 1] * fc * fr)
        return v - self.dy

    def grad(self, x, z, e=1.0):
        gx = (self.sample(np.asarray(x) + e, z) - self.sample(np.asarray(x) - e, z)) / (2 * e)
        gz = (self.sample(x, np.asarray(z) + e) - self.sample(x, np.asarray(z) - e)) / (2 * e)
        return gx, gz


def _blur(m, n=2):
    out = m.astype(float)
    for _ in range(n):
        p = np.pad(out, 1, mode='edge')
        out = (p[1:-1, 1:-1] * 4 + p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 8.0
    return out


def rock(G, D, box, step, region=None, slope_min=34.0, relief=1.0, dip=(0.30, 0.62, 0.72), bed=3.2, lift=0.22,
         veg=True, keep=None, patch=7.0, joint=(0.93, 0.36), joint_sp=7.5):
    """Skalní stěna nad DMR v obdélníku box = (x0, z0, x1, z1) s krokem step. Buňky se sklonem DMR > slope_min
    (a region(x, z) -> True). Posun po normále DMR: lift (min. odstup, aby síť nezapadla pod terén) + reliéf:
    vrstvy břidlice (pilovitý profil po 'bed' m, normála vrstev dip: pomalý náběh a ostrý zlom = převis), svislé
    pukliny (joint, rozestup joint_sp) a velké boule; na okraji masky plynule k lift, max. 2,6 m.
    Barvy po plochách patch × patch m (sdílené vrcholy = menší soubor): tmavá břidlice v několika odstínech, rezavé
    výplavy, světlé hrany vrstev, zeleň na mírnějších místech a římsách. keep(x, z) -> False = buňku vynechat."""
    x0, z0, x1, z1 = box
    xs = np.arange(x0, x1 + 1e-6, step)
    zs = np.arange(z0, z1 + 1e-6, step)
    X, Z = np.meshgrid(xs, zs)
    Y = D.sample(X, Z)
    gx, gz = D.grad(X, Z, max(1.5, step))
    sl = np.degrees(np.arctan(np.hypot(gx, gz)))
    m = sl > slope_min
    if region is not None:
        m &= region(X, Z)
    mp = np.pad(m, 1)
    md = mp[1:-1, 1:-1] | mp[:-2, 1:-1] | mp[2:, 1:-1] | mp[1:-1, :-2] | mp[1:-1, 2:]
    if region is not None:
        md &= region(X, Z)
    w = np.clip(_blur(m, 3) * 1.7 - 0.2, 0, 1)
    N = np.stack([-gx, np.ones_like(gx), -gz], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    dv = np.asarray(dip, float)
    dv /= np.linalg.norm(dv)
    P = np.stack([X, Y, Z], -1)
    lo = vnoise(X, Z, 0.045, 0.7)
    t = (P @ dv) / (bed * (1.0 + 0.18 * lo))
    s = fract(t)
    prof = np.where(s < 0.8, (s / 0.8) ** 1.4, (1 - s) / 0.2)
    tj = (X * joint[0] + Z * joint[1]) / joint_sp + 0.35 * vnoise(X, Z, 0.08, 2.0)
    fj = np.abs(2 * fract(tj) - 1)                     # 0 v puklině
    fiss = np.clip(1 - fj / 0.18, 0, 1)
    lump = 0.5 * (vnoise(X, Z, 0.07, 3.1) + 1)
    d = lift + w * relief * (0.75 * prof + 0.7 * lump - 0.55 * fiss)
    d = np.clip(d, lift, 2.6)
    V = P + N * d[..., None]
    nz, nx = V.shape[:2]
    pk = {}

    def patch_key(cx, cz, cy, sv, ledge):
        k = (int(math.floor(cx / patch)), int(math.floor(cz / patch)), int(math.floor(cy / patch)))
        hsh = (k[0] * 73856093 ^ k[1] * 19349663 ^ k[2] * 83492791) & 0xffff
        u = hsh / 65535.0
        if veg and (sv < slope_min + 5 or (ledge and u > 0.55)):
            return ('zelen_skala', 0.92 + 0.12 * u) if u > 0.45 else ('zelen_tmava', 1.0)
        if u > 0.95:
            return ('skala_rez', 0.95 + 0.1 * u)
        if u > 0.84:
            return ('skala_bridlice_svetla', 0.92)
        return ('skala_bridlice', (0.84, 0.94, 1.04, 1.12)[int(u * 5.7) % 4])
    tri = 0
    for i in range(nz - 1):
        for j in range(nx - 1):
            if not (md[i, j] and md[i + 1, j + 1] and md[i, j + 1] and md[i + 1, j]):
                continue
            cx, cz = X[i, j] + step / 2, Z[i, j] + step / 2
            if keep is not None and not keep(cx, cz):
                continue
            a, b, c, e = V[i, j], V[i, j + 1], V[i + 1, j + 1], V[i + 1, j]
            ledge = bool(prof[i, j] > 0.9 and N[i, j, 1] > 0.25)
            key = patch_key(cx, cz, float(Y[i, j]), float(sl[i, j]), ledge)
            for q in ((a, e, c), (a, c, b)):
                n = np.cross(q[1] - q[0], q[2] - q[0])
                kk = key
                if n[1] < -0.25 * (float(np.linalg.norm(n)) or 1):     # spodní plocha převisu
                    kk = ('skala_bridlice', 0.6)
                elif fiss[i, j] > 0.6 and kk[0].startswith('skala'):
                    kk = ('skala_bridlice', 0.7)
                G.poly(list(q), kk)
                tri += 1
    return tri


def polyline_samples(pts, step, closed=False):
    """Body po lomené čáře s krokem ≤ step: [(p, směr, i_vrcholu nebo None)]."""
    P = [np.asarray(p, float) for p in pts]
    if closed and np.allclose(P[0], P[-1]):
        P = P[:-1]
    n = len(P)
    segs = range(n if closed else n - 1)
    out = []
    for i in segs:
        a, b = P[i], P[(i + 1) % n]
        L = float(np.linalg.norm(b - a))
        if L < 1e-6:
            continue
        k = max(1, int(math.ceil(L / step)))
        for j in range(k):
            out.append((a + (b - a) * j / k, (b - a) / L, i if j == 0 else None))
    if not closed:
        out.append((P[-1], (P[-1] - P[-2]) / (np.linalg.norm(P[-1] - P[-2]) or 1), n - 1))
    return out


def wall_profile(D, p, nrm, inner=(3.0, 7.0), outer=(2.0, 9.0), hmax=16.0):
    """Výška vnitřního terénu a vnější paty hradby v bodě p (normála nrm ven)."""
    ii = [p - nrm * t for t in np.linspace(inner[0], inner[1], 4)]
    oo = [p + nrm * t for t in np.linspace(outer[0], outer[1], 5)]
    y_in = float(np.max(D.sample([q[0] for q in ii], [q[1] for q in ii])))
    y_out = float(np.min(D.sample([q[0] for q in oo], [q[1] for q in oo])))
    y_out = max(y_out, y_in - hmax)
    return y_in, y_out


def fort_wall(G, D, pts, closed=True, inside=None, step=8.0, para=1.15, batter=0.07, mat_fn=None, hmax=16.0,
              min_h=0.0, quoins=True, thick=1.3, y_top_fn=None, outside=None, smooth=2, cordon=True, skip=None):
    """Hradba po lomené čáře pts [(x, z)…] (líc na čáře, normála ven podle orientace obrysu, u otevřené čáry
    k bodu outside). Výška ze schodu DMR (wall_profile), koruna vyhlazená klouzavým maximem přes ±smooth vzorků,
    aby nezubatila. mat_fn(p_xz, n_xz) -> (zdivo, parapet). Na lod0 kamenný sokl a kordonová římsa, kvádrová nároží
    na výběžcích (konvexní vrcholy vyšší než 4 m). Vrací počet úseků."""
    P = [np.asarray(p, float) for p in pts]
    if closed and np.allclose(P[0], P[-1]):
        P = P[:-1]
    n = len(P)
    area = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n)) * 0.5 if closed else 0
    sign = 1.0 if area > 0 else -1.0
    if not closed and outside is not None:
        k = (n - 1) // 2
        d = P[k + 1] - P[k]
        v = np.array([d[1], -d[0]])
        sign = 1.0 if float(v @ (np.asarray(outside, float) - (P[k] + P[k + 1]) / 2)) > 0 else -1.0

    def out_n(d):
        v = np.array([d[1], -d[0]]) * sign
        return v / (np.linalg.norm(v) or 1)
    # vzorky po celé čáře: (bod, normála úseku, index úseku)
    S = []
    segs = list(range(n if closed else n - 1))
    for i in segs:
        a, b = P[i], P[(i + 1) % n]
        L = float(np.linalg.norm(b - a))
        if L < 0.3:
            continue
        nn = out_n((b - a) / L)
        k = max(1, int(math.ceil(L / step)))
        for j in range(k + 1):
            S.append((a + (b - a) * j / k, nn, i, j == k))
    yin = np.array([wall_profile(D, q, nn, hmax=hmax)[0] for q, nn, _i, _e in S])
    yout = np.array([wall_profile(D, q, nn, hmax=hmax)[1] for q, nn, _i, _e in S])
    if smooth:
        m = len(S)
        yin = np.array([np.max(yin[max(0, i - smooth):i + smooth + 1]) for i in range(m)])
        yo2 = np.array([np.min(yout[max(0, i - smooth):i + smooth + 1]) for i in range(m)])
        yout = np.minimum(yout, 0.5 * (yout + yo2))
    if y_top_fn is not None:
        yin = np.array([y_top_fn(q, y) for (q, _n, _i, _e), y in zip(S, yin)])
    yout = np.maximum(yout, yin - hmax)
    cnt = 0
    for t in range(len(S) - 1):
        q0, nn, i0, end0 = S[t]
        q1, _n1, i1, _e1 = S[t + 1]
        if i0 != i1 or end0:
            continue
        if skip is not None and skip((q0 + q1) / 2):
            continue
        m_w, m_p = mat_fn((q0 + q1) / 2, nn) if mat_fn else ('cihla_hradby', 'cihla_hradby_tmava')
        no = np.array([nn[0], 0, nn[1]])
        h0, h1 = max(min_h, yin[t] - yout[t]), max(min_h, yin[t + 1] - yout[t + 1])
        top0, top1 = yin[t] + 0.1, yin[t + 1] + 0.1
        bot0, bot1 = top0 - h0 - 0.6, top1 - h1 - 0.6
        A0 = np.array((q0[0] + nn[0] * batter * h0, bot0, q0[1] + nn[1] * batter * h0))
        A1 = np.array((q1[0] + nn[0] * batter * h1, bot1, q1[1] + nn[1] * batter * h1))
        B0 = np.array((q0[0], top0, q0[1]))
        B1 = np.array((q1[0], top1, q1[1]))

        def lerp(Pa, Pb, y):
            tt = (y - Pa[1]) / ((Pb[1] - Pa[1]) or 1)
            return Pa + (Pb - Pa) * tt
        if h0 + h1 > 0.8:
            if G.lod == 0 and cordon and min(h0, h1) > 3.0:
                C0, C1 = lerp(A0, B0, bot0 + 2.2), lerp(A1, B1, bot1 + 2.2)
                E0, E1 = lerp(A0, B0, top0 - 0.5), lerp(A1, B1, top1 - 0.5)
                _quad_out(G, A0, A1, C1, C0, no, ('kamen_hradby', 0.88))      # kamenný sokl
                _quad_out(G, C0, C1, E1, E0, no, m_w)
                off = no * 0.25                                                # kordonová římsa (oblý pás)
                _quad_out(G, E0, E1, B1 + off, B0 + off, no - [0, 0.6, 0], 'kamen_hradby')
                _quad_out(G, B0 + off, B1 + off, B1, B0, np.array([0, 1.0, 0]) + no * 0.3, 'kamen_hradby')
            else:
                _quad_out(G, A0, A1, B1, B0, no, m_w)
        ti = -no * thick
        Pt0, Pt1 = B0 + [0, para, 0], B1 + [0, para, 0]
        _quad_out(G, B0, B1, Pt1, Pt0, no, m_p)                                 # parapet: líc
        Ci0, Ci1 = Pt0 + ti * 0.5 + [0, 0.2, 0], Pt1 + ti * 0.5 + [0, 0.2, 0]
        if G.lod == 0:
            mc = m_p if isinstance(m_p, tuple) else (m_p, 0.92)
            _quad_out(G, Pt0, Pt1, Ci1, Ci0, no + [0, 1.2, 0], mc)                                # oblá koruna
            Ii0, Ii1 = B0 + ti + [0, para, 0], B1 + ti + [0, para, 0]
            _quad_out(G, Ci0, Ci1, Ii1, Ii0, -no + [0, 1.2, 0], mc)
            _quad_out(G, Ii0, Ii1, B1 + ti + [0, -0.3, 0], B0 + ti + [0, -0.3, 0], -no, m_p)     # vnitřní líc
        else:
            _quad_out(G, Pt0, Pt1, Pt1 + ti, Pt0 + ti, np.array([0, 1.0, 0]), m_p)
        cnt += 1
    if quoins and G.lod == 0:
        for i in range(n):
            if not closed and i in (0, n - 1):
                continue
            dprev = P[i] - P[i - 1]
            dnext = P[(i + 1) % n] - P[i]
            if np.linalg.norm(dprev) < 2.0 or np.linalg.norm(dnext) < 2.0:
                continue
            dprev = dprev / np.linalg.norm(dprev)
            dnext = dnext / np.linalg.norm(dnext)
            conv = float(dprev[0] * dnext[1] - dprev[1] * dnext[0]) * sign
            if conv <= 0.25:                 # jen výrazné výběžky (nároží bastionů)
                continue
            na, nb = out_n(dprev), out_n(dnext)
            vn = (na + nb) / (np.linalg.norm(na + nb) or 1)
            q = P[i]
            yi, yo = wall_profile(D, q, vn, hmax=hmax)
            h = yi - max(yo, yi - hmax)
            if h < 4.0:
                continue
            nblk = max(2, int(h / 1.2))
            for k in range(nblk):
                y1 = yi - 0.45 - (h - 0.5) * k / nblk
                y0 = yi - 0.45 - (h - 0.5) * (k + 1) / nblk
                ln = 1.5 if k % 2 == 0 else 0.8
                for d, nrm, l2 in ((-dprev, na, ln), (dnext, nb, 2.3 - ln)):
                    o = 0.1
                    p0 = q + nrm * (batter * (yi - y0) + o)
                    p3 = q + nrm * (batter * (yi - y1) + o)
                    _quad_out(G, (p0[0], y0, p0[1]), (p0[0] + d[0] * l2, y0, p0[1] + d[1] * l2),
                              (p3[0] + d[0] * l2, y1, p3[1] + d[1] * l2), (p3[0], y1, p3[1]),
                              np.array([nrm[0], 0, nrm[1]]), ('kamen_hradby', 1.04 if k % 2 else 0.96))
    return cnt


def _quad_out(G, a, b, c, d, n, m, sub=None):
    """Čtyřúhelník s normálou ve směru n (pořadí bodů se otočí podle potřeby)."""
    A, B, C, Dd = (np.asarray(p, float) for p in (a, b, c, d))
    nn = np.cross(B - A, C - A) + np.cross(C - A, Dd - A)
    if float(nn @ np.asarray(n, float)) < 0:
        A, B, C, Dd = A, Dd, C, B
    if sub:
        G.quad(tuple(A), tuple(B), tuple(C), tuple(Dd), m, sub)
    else:
        G.poly([tuple(A), tuple(B), tuple(C), tuple(Dd)], m)


def crenel(G, L, y, h=0.9, w=1.0, gap=0.8, d=0.6, m='kamen'):
    """Cimbuří v rámci stěny (s 0..L, nad y): zuby šířky w s mezerami gap, hloubka d dovnitř (n 0 → −d)."""
    n = max(1, int((L + gap) / (w + gap)))
    pad = (L - (n * w + (n - 1) * gap)) / 2
    for i in range(n):
        s0 = pad + i * (w + gap)
        kit.wall_box(G, s0, s0 + w, y, y + h, -d, 0.0, m, bottom=False)


def ring_orient_ccw_view(ring):
    """Prstenec (u, v) v orientaci, se kterou kit.prism kreslí stěny ven (podle znaménka plochy)."""
    return kit.ring_pos(ring)


def min_rect(ring):
    """Nejmenší otočený obdélník kolem prstence: (střed, úhel osy u (°, od +x k +z), délka u, šířka v)."""
    P = np.asarray(ring, float)
    if np.allclose(P[0], P[-1]):
        P = P[:-1]
    best = None
    for i in range(len(P)):
        d = P[(i + 1) % len(P)] - P[i]
        if np.hypot(*d) < 0.5:
            continue
        a = math.atan2(d[1], d[0])
        R = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
        Q = P @ R.T
        lo, hi = Q.min(0), Q.max(0)
        A = (hi - lo).prod()
        if best is None or A < best[0]:
            c = (lo + hi) / 2
            cw = R.T @ c
            best = (A, (float(cw[0]), float(cw[1])), math.degrees(a), float(hi[0] - lo[0]), float(hi[1] - lo[1]))
    _, c, deg, lu, lv = best
    if lv > lu:     # osa u = delší strana
        deg += 90.0
        lu, lv = lv, lu
    return c, deg, lu, lv
