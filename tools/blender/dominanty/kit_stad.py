"""Díly skupiny stadiony (fotbalové stadiony a Metronom na Letné). Používá jen kit.py (READ-ONLY) a kit_g4.py (terén).
Konvence jako kit: (u, y, v), prstence a lomené čáry v (u, v) aktuálního rámce, metry.

- tier(): tribuna jako schody (řady sedadel = barevné pásy: stupnice v barvě sedadel, podstupnice tmavší), bez
  jednotlivých sedadel; lod1 = jedna šikmá plocha na úsek. Uličky a vstupy (vomitoria) jen na lod0.
- roof_band(): střecha nad tribunou mezi dvěma odsazeními čáry tribuny (horní plocha, podhled, čelo), vazníky na lod0.
- mast(): osvětlovací stožár s rampou reflektorů natočenou ke středu hřiště.
- pitch(): hřiště s pruhovaným trávníkem (pruhy po sekáčce), čarami, brankami; track(): atletický ovál z tartanu.
- skirt(): sokl nebo stěna od terénu (DMR 5G) do zadané výšky, aby nic nevisělo a nepropadalo se.
"""
import math

import numpy as np

import kit
import kit_g4 as g4
from kit import Frame, ngon, ring_pos

kit.MATS.update({
    'sedadla_cervena': ((172, 30, 38), 0.15, 'sedadla červená (Slavia, Sparta)'),
    'sedadla_ruda': ((128, 22, 34), 0.15, 'sedadla rudá / vínová (Sparta)'),
    'sedadla_ruzova': ((206, 118, 124), 0.15, 'sedadla vybledle růžová (Letná dole)'),
    'sedadla_bila': ((224, 224, 220), 0.15, 'sedadla bílá'),
    'sedadla_zelena': ((28, 116, 64), 0.15, 'sedadla zelená (Bohemians)'),
    'sedadla_modra': ((36, 72, 150), 0.15, 'sedadla modrá'),
    'sedadla_zluta': ((220, 180, 40), 0.15, 'sedadla žlutá (Dukla)'),
    'sedadla_seda': ((118, 122, 126), 0.15, 'sedadla šedá'),
    'sedadla_cerna': ((44, 44, 48), 0.15, 'sedadla černá'),
    'travnik': ((72, 130, 56), 0.05, 'trávník hřiště (světlý pruh po sekačce)'),
    'travnik_pruh': ((58, 112, 46), 0.05, 'trávník hřiště (tmavší pruh po sekačce)'),
    'travnik_okoli': ((86, 124, 66), 0.0, 'tráva mimo hřiště, svahy'),
    'umela_trava': ((64, 120, 70), 0.05, 'umělá tráva tréninkových hřišť'),
    'tartan': ((170, 70, 54), 0.05, 'atletická dráha (tartan)'),
    'membrana': ((228, 228, 224), 0.25, 'bílá střešní membrána, světlý plech'),
    'polykarbonat': ((190, 198, 204), 0.45, 'průsvitná střešní krytina'),
    'reflektor': ((250, 246, 226), 0.6, 'svítidla reflektorů'),
    'obrazovka': ((22, 26, 38), 0.6, 'velkoplošná obrazovka'),
    'beton_svetly': ((198, 194, 186), 0.0, 'světlý beton (tribuny, schody)'),
    'cervena': ((172, 34, 40), 0.1, 'červený plech / panel fasády'),
    'zelena': ((30, 110, 62), 0.1, 'zelený plech / panel fasády'),
    'zluta': ((214, 176, 46), 0.1, 'žlutý plech / panel'),
    'zula_tmava': ((104, 102, 100), 0.05, 'tmavá žula, obklad podstavce'),
    'dlazba': ((172, 166, 156), 0.0, 'dlažba, pochozí plochy'),
    'ocel_modra': ((44, 74, 136), 0.35, 'modře natřená ocel (konstrukce střech, Letná)'),
    'ocel_tmava': ((46, 52, 64), 0.3, 'tmavá ocel ve stínu (zadní strana tribun)'),
    'ocel_cervena': ((150, 32, 40), 0.35, 'červeně natřená ocel (Metronom, Eden)'),
    'sklo_tmave': ((30, 38, 50), 0.6, 'tmavé sklo skyboxů'),
    'panel_bordo': ((104, 30, 34), 0.15, 'tmavě červené fasádní panely'),
    'plachta': ((196, 198, 200), 0.0, 'světlá potištěná plachta'),
})


# ------------------------------------------------------------------------------------------------ čáry a odsazení
def offset_path(P, d, center, closed=False):
    """Body lomené čáry P [(u, v)…] posunuté o d od bodu center (ven, d > 0), na vrcholech pokos (miter)."""
    P = np.asarray(P, float)
    c = np.asarray(center, float)
    n = len(P)
    segs = n if closed else n - 1
    N = []
    for i in range(segs):
        a, b = P[i], P[(i + 1) % n]
        t = b - a
        L = float(np.hypot(*t)) or 1.0
        nn = np.array([t[1], -t[0]]) / L
        if float(nn @ ((a + b) / 2 - c)) < 0:
            nn = -nn
        N.append(nn)
    out = []
    for i in range(n):
        if closed:
            n0, n1 = N[i - 1], N[i % segs]
        else:
            n0 = N[max(0, i - 1)]
            n1 = N[min(segs - 1, i)]
        m = n0 + n1
        lm = float(np.hypot(*m))
        if lm < 1e-6:
            m = n1
            k = 1.0
        else:
            m = m / lm
            k = 1.0 / max(0.35, float(m @ n1))
        out.append(P[i] + m * d * k)
    return np.array(out)


def rrect(L, W, r, n=4, c=(0.0, 0.0)):
    """Obdélník L × W se zaoblenými rohy (poloměr r, n úseků na roh), CCW, střed c."""
    pts = []
    for (cx, cz, a0) in ((L / 2 - r, W / 2 - r, 0), (-L / 2 + r, W / 2 - r, 90), (-L / 2 + r, -W / 2 + r, 180),
                         (L / 2 - r, -W / 2 + r, 270)):
        for j in range(n + 1):
            a = math.radians(a0 + 90 * j / n)
            pts.append((c[0] + cx + r * math.cos(a), c[1] + cz + r * math.sin(a)))
    return pts


def _q(G, a, b, c, d, m, inside):
    G.poly_away([a, b, c, d], m, inside)


# ------------------------------------------------------------------------------------------------ tribuna
def tier(G, path, center, y0, n, depth=0.8, rise=0.4, mat=None, off0=0.0, closed=False, base=None, front=1.0,
         m_front='beton_svetly', m_tread=None, back_h=1.1, m_back='beton', aisles=None, m_aisle='beton_svetly',
         vom=None, row_group=1):
    """Tribuna se schody podél čáry path (přední hrana u hřiště, odsazení off0 od path, směrem od center).
    n řad hloubky depth a převýšení rise, první stupeň ve výšce y0. mat(i_úsek, k_řada) -> materiál (barva sedadel).
    Stupnice (vodorovné) = barva sedadel ×0,8 (seshora vidět sedáky i podlahu), podstupnice = barva sedadel (opěradla
    při pohledu od hřiště). row_group = kolik řad sloučit do jednoho schodu (levnější, z dálky stejné).
    base = výška paty přední zdi (None = y0 − 1,2), front = výška zábradlí/parapetu nad y0.
    aisles = [(i_úsek, t 0..1)] uličky (šikmé pásy přes schody, lod0), vom = [(i_úsek, t, k_řada)] vstupy (tmavé otvory).
    Vrací (vnitřní čára, vnější čára, výška horní řady)."""
    mat = mat or (lambda i, k: 'sedadla_seda')
    P = np.asarray(path, float)
    nseg = len(P) if closed else len(P) - 1
    g = max(1, int(row_group))
    steps = int(math.ceil(n / g))
    dd, rr = depth * g, rise * g
    lines = [offset_path(P, off0 + k * dd, center, closed) for k in range(steps + 1)]
    ytop = y0 + (steps - 1) * rr
    cpt = np.asarray(center, float)
    yb = (y0 - 1.2) if base is None else base

    def seg(k, i):
        A, B = lines[k][i], lines[k][(i + 1) % len(P)]
        return A, B
    for i in range(nseg):
        A0, B0 = seg(0, i)
        mid0 = (A0 + B0) / 2
        # přední zeď (parapet) od paty do y0 + front
        _q(G, (A0[0], yb, A0[1]), (B0[0], yb, B0[1]), (B0[0], y0 + front, B0[1]), (A0[0], y0 + front, A0[1]), m_front,
           (mid0[0] + (mid0[0] - cpt[0]) * 0.01 + 0.0, y0, mid0[1] + (mid0[1] - cpt[1]) * 0.01))
        if G.lod >= 1:
            An, Bn = seg(steps, i)
            _q(G, (A0[0], y0, A0[1]), (B0[0], y0, B0[1]), (Bn[0], ytop + rr, Bn[1]), (An[0], ytop + rr, An[1]),
               (mat(i, n // 2)[0] if isinstance(mat(i, n // 2), tuple) else mat(i, n // 2), 0.85),
               ((A0[0] + Bn[0]) / 2, y0 - 50, (A0[1] + Bn[1]) / 2))
            _q(G, (An[0], ytop + rr, An[1]), (Bn[0], ytop + rr, Bn[1]), (Bn[0], ytop + rr + back_h, Bn[1]),
               (An[0], ytop + rr + back_h, An[1]), m_back, (cpt[0], ytop, cpt[1]))
            continue
        for k in range(steps):
            A, B = seg(k, i)
            C, D = seg(k + 1, i)
            h = y0 + k * rr
            m = mat(i, k * g)
            key, f = (m if isinstance(m, tuple) else (m, 1.0))
            ft = f * (0.80 if (k % 2 == 0) else 0.74)
            tm = m_tread or (key, ft)
            # stupnice (vodorovně, normála nahoru)
            _q(G, (A[0], h, A[1]), (B[0], h, B[1]), (D[0], h, D[1]), (C[0], h, C[1]), tm, ((A[0] + D[0]) / 2, h - 5, (A[1] + D[1]) / 2))
            # podstupnice (svislá, normála k hřišti) na zadní hraně stupně
            if k < steps - 1:
                _q(G, (C[0], h, C[1]), (D[0], h, D[1]), (D[0], h + rr, D[1]), (C[0], h + rr, C[1]), (key, f),
                   (C[0] + (C[0] - cpt[0]) * 0.05, h + rr / 2, C[1] + (C[1] - cpt[1]) * 0.05))
        # zadní zeď s madlem
        An, Bn = seg(steps, i)
        _q(G, (An[0], ytop, An[1]), (Bn[0], ytop, Bn[1]), (Bn[0], ytop + back_h, Bn[1]), (An[0], ytop + back_h, An[1]), m_back,
           (An[0] + (An[0] - cpt[0]) * 0.05, ytop, An[1] + (An[1] - cpt[1]) * 0.05))
    if G.lod == 0 and aisles:
        for i, t in aisles:
            A0, B0 = seg(0, i)
            An, Bn = seg(steps, i)
            w = 1.2 / max(0.5, float(np.hypot(*(B0 - A0))))
            p0, p1 = A0 + (B0 - A0) * (t - w / 2), A0 + (B0 - A0) * (t + w / 2)
            q0, q1 = An + (Bn - An) * (t - w / 2), An + (Bn - An) * (t + w / 2)
            lift = rr * 0.5 + 0.04
            _q(G, (p0[0], y0 + 0.03, p0[1]), (p1[0], y0 + 0.03, p1[1]), (q1[0], ytop + lift, q1[1]), (q0[0], ytop + lift, q0[1]),
               m_aisle, ((p0[0] + q1[0]) / 2, y0 - 50, (p0[1] + q1[1]) / 2))
    if G.lod == 0 and vom:
        for i, t, k in vom:
            k = min(steps - 1, max(1, k // g))
            C, D = seg(k, i)
            c = C + (D - C) * t
            tt = (D - C) / (float(np.hypot(*(D - C))) or 1.0)
            a, b = c - tt * 1.6, c + tt * 1.6
            h = y0 + (k - 1) * rr
            nn = c - cpt
            nn = nn / (float(np.hypot(*nn)) or 1.0) * 0.04
            _q(G, (a[0] - nn[0], h, a[1] - nn[1]), (b[0] - nn[0], h, b[1] - nn[1]), (b[0] - nn[0], h + 2.3, b[1] - nn[1]),
               (a[0] - nn[0], h + 2.3, a[1] - nn[1]), 'cerna', (c[0] + nn[0] * 20, h + 1, c[1] + nn[1] * 20))
    return lines[0], lines[-1], ytop


def plain(name='sedadla_seda', var=0.06):
    """mat pro tier: jedna barva s jemným kolísáním po úsecích (sedadla nejsou všechna stejně vybledlá)."""
    return lambda i, k: (name, 1.0 + var * math.sin(i * 2.3 + 0.4))


# ------------------------------------------------------------------------------------------------ střecha
def roof_band(G, path, center, d_front, d_back, y_front, y_back, thick=1.2, closed=False, m_top='membrana',
              m_under='ocel_svetla', m_fascia='ocel_svetla', trusses=0, m_truss='ocel', fascia_h=None, sub=None):
    """Střecha mezi odsazeními d_front (čelo nad tribunou/hřištěm) a d_back (zadní hrana) čáry path. Horní plocha
    (m_top), podhled (m_under), čelo (fascia_h, výchozí thick) a zadní líc. trusses = vazník po tolika m (lod0, tyče
    pod podhledem od zadní hrany k čelu)."""
    P = np.asarray(path, float)
    F = offset_path(P, d_front, center, closed)
    B = offset_path(P, d_back, center, closed)
    cpt = np.asarray(center, float)
    nseg = len(P) if closed else len(P) - 1
    fh = thick if fascia_h is None else fascia_h
    for i in range(nseg):
        j = (i + 1) % len(P)
        a, b, c, d = F[i], F[j], B[j], B[i]
        mid = (a + c) / 2
        G.poly_away([(a[0], y_front, a[1]), (b[0], y_front, b[1]), (c[0], y_back, c[1]), (d[0], y_back, d[1])], m_top,
                    (mid[0], (y_front + y_back) / 2 - 30, mid[1]))
        G.poly_away([(a[0], y_front - thick, a[1]), (b[0], y_front - thick, b[1]), (c[0], y_back - thick, c[1]),
                     (d[0], y_back - thick, d[1])], m_under, (mid[0], (y_front + y_back) / 2 + 30, mid[1]))
        _q(G, (a[0], y_front - fh, a[1]), (b[0], y_front - fh, b[1]), (b[0], y_front, b[1]), (a[0], y_front, a[1]), m_fascia,
           (a[0] + (a[0] - cpt[0]) * 0.1, y_front, a[1] + (a[1] - cpt[1]) * 0.1))
        _q(G, (d[0], y_back - thick, d[1]), (c[0], y_back - thick, c[1]), (c[0], y_back, c[1]), (d[0], y_back, d[1]), m_fascia,
           (d[0] - (d[0] - cpt[0]) * 0.02, y_back, d[1] - (d[1] - cpt[1]) * 0.02))
        if not closed:
            pass
        if trusses and G.lod == 0:
            L = float(np.hypot(*(b - a)))
            k = max(1, int(L / trusses))
            for s in range(k + 1):
                t = s / k
                p = a + (b - a) * t
                q = d + (c - d) * t
                G.rod((p[0], y_front - thick, p[1]), (q[0], y_back - thick, q[1]), 0.18, m_truss, seg=3)
    if not closed:      # boční čela
        for i0, i1 in ((0, 0), (len(P) - 1, len(P) - 1)):
            a, d = F[i0], B[i1]
            G.poly_away([(a[0], y_front - thick, a[1]), (d[0], y_back - thick, d[1]), (d[0], y_back, d[1]), (a[0], y_front, a[1])],
                        m_fascia, (P.mean(0)[0], (y_front + y_back) / 2, P.mean(0)[1]))
    return F, B


def columns(G, pts, y0, y1, r=0.35, m='ocel_svetla', seg=6):
    """Sloupy (podpěry střechy) v bodech pts [(u, v)…]."""
    for p in pts:
        G.prism(ngon(p, r, seg), y0, y1, m, top=False)


# ------------------------------------------------------------------------------------------------ osvětlení
def mast(G, base, y0, h, center, head_w=9.0, head_h=4.5, m='ocel_svetla', lean=0.0, seg=6, rows=4, cols=6):
    """Osvětlovací stožár: kuželový dřík (pata base (u, v) ve výšce y0, výška h), nahoře rampa reflektorů head_w × head_h
    natočená ke středu hřiště (center) a skloněná o 20° dolů; lod0: mřížka svítidel na čele rampy."""
    b = np.asarray(base, float)
    c = np.asarray(center, float)
    d = c - b
    d = d / (float(np.hypot(*d)) or 1.0)
    G.lathe(tuple(b), [(0.9, y0), (0.55, y0 + h * 0.5), (0.38, y0 + h - head_h * 0.5)], m, seg=seg, cap=True)
    yc = y0 + h
    ang = math.degrees(math.atan2(d[1], d[0]))
    with G.at(Frame.axis(tuple(b + d * lean), ang, yc)):
        # rampa: deska kolmá na směr ke hřišti (u = ke hřišti), nakloněná
        tilt = math.radians(20)
        hu, hv = head_h / 2, head_w / 2
        ft = (math.sin(tilt) * hu, math.cos(tilt) * hu)
        P = [(-ft[0] + 0.25, -ft[1], -hv), (-ft[0] + 0.25, -ft[1], hv), (ft[0] + 0.25, ft[1], hv), (ft[0] + 0.25, ft[1], -hv)]
        Q = [(p[0] - 0.6, p[1], p[2]) for p in P]
        g4.poly_out(G, P, 'reflektor' if G.lod >= 1 else 'ocel', (-1.0, 0, 0))
        g4.poly_out(G, Q, m, (1.0, 0, 0))
        for k in range(4):
            a, bb = P[k], P[(k + 1) % 4]
            qa, qb = Q[k], Q[(k + 1) % 4]
            g4.poly_out(G, [a, bb, qb, qa], m, (-0.05, 0, 0))
        if G.lod == 0:
            for r_ in range(rows):
                for c_ in range(cols):
                    s0 = -hv + (c_ + 0.12) * head_w / cols
                    s1 = -hv + (c_ + 0.88) * head_w / cols
                    t0 = -1 + 2 * (r_ + 0.12) / rows
                    t1 = -1 + 2 * (r_ + 0.88) / rows
                    pts = [(0.25 + ft[0] * t + 0.04, ft[1] * t, s) for t, s in ((t0, s0), (t0, s1), (t1, s1), (t1, s0))]
                    g4.poly_out(G, pts, 'reflektor', (-1.0, 0, 0))


def light_bar(G, a, b, y, center, n, w=1.0, h=0.6, m='reflektor'):
    """Řada reflektorů na hraně střechy (n kusů mezi a, b), čelem ke středu hřiště."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    c = np.asarray(center, float)
    for i in range(n):
        p = a + (b - a) * (i + 0.5) / n
        d = c - p
        d = d / (float(np.hypot(*d)) or 1.0)
        G.box((p[0] + d[0] * 0.2, y, p[1] + d[1] * 0.2), (w, h, w), ('ocel', 0.9), mtop='ocel')
        t = np.array([-d[1], d[0]]) * w / 2
        q = p + d * (0.2 + w / 2 + 0.02)
        g4.poly_out(G, [(q[0] - t[0], y + 0.08, q[1] - t[1]), (q[0] + t[0], y + 0.08, q[1] + t[1]),
                        (q[0] + t[0], y + h - 0.08, q[1] + t[1]), (q[0] - t[0], y + h - 0.08, q[1] - t[1])], m,
                   (p[0], y + h / 2, p[1]))


# ------------------------------------------------------------------------------------------------ hřiště
def pitch(G, c, deg, y, L=105.0, W=68.0, stripes=18, margin=(5.0, 4.0), m='travnik', m_surround=None, lines=True,
          goals=True, lw=0.24, shade=0.86, m2='travnik_pruh'):
    """Fotbalové hřiště se středem c (u, v) natočené o deg (osa u = podélně), ve výšce y. Pruhy po sekačce napříč
    (stripes, střídavě odstín shade), okolí do margin (u, v) v m_surround (výchozí tmavší tráva), čáry šířky lw
    (o kousek širší než skutečných 12 cm, aby byly čitelné z výšky), branky 7,32 × 2,44 m (lod0)."""
    ms = m_surround or (m2, 0.97)
    with G.at(Frame.axis(c, deg, y)):
        mu, mv = margin
        hu, hv = L / 2, W / 2
        # okolí hřiště (4 pásy)
        for r in ((-hu - mu, -hv - mv, hu + mu, -hv), (-hu - mu, hv, hu + mu, hv + mv), (-hu - mu, -hv, -hu, hv),
                  (hu, -hv, hu + mu, hv)):
            G.poly([(r[0], 0, r[3]), (r[2], 0, r[3]), (r[2], 0, r[1]), (r[0], 0, r[1])], ms)
        ns = stripes if G.lod == 0 else 2
        for i in range(ns):
            u0 = -hu + L * i / ns
            u1 = -hu + L * (i + 1) / ns
            G.poly([(u0, 0, hv), (u1, 0, hv), (u1, 0, -hv), (u0, 0, -hv)], m if i % 2 == 0 else m2)
        if G.lod >= 1 or not lines:
            return
        e = 0.03
        w = lw / 2

        def seg(a, b):
            a, b = np.asarray(a, float), np.asarray(b, float)
            d = b - a
            n = np.array([-d[1], d[0]]) / (float(np.hypot(*d)) or 1.0) * w
            P = [a - n, b - n, b + n, a + n]
            G.poly_away([(p[0], e, p[1]) for p in P], 'bila_znacka', (a[0], -1, a[1]))

        def arc(cu, cv, r, a0, a1, n):
            pts = [(cu + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cv + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
                   for i in range(n + 1)]
            for i in range(n):
                seg(pts[i], pts[i + 1])
        for a, b in (((-hu, -hv), (hu, -hv)), ((-hu, hv), (hu, hv)), ((-hu, -hv), (-hu, hv)), ((hu, -hv), (hu, hv)),
                     ((0, -hv), (0, hv))):
            seg(a, b)
        arc(0, 0, 9.15, 0, 360, 20)
        for sg in (-1, 1):
            x0 = sg * hu
            x1 = sg * (hu - 16.5)
            seg((x0, -20.16), (x1, -20.16))
            seg((x0, 20.16), (x1, 20.16))
            seg((x1, -20.16), (x1, 20.16))
            x2 = sg * (hu - 5.5)
            seg((x0, -9.16), (x2, -9.16))
            seg((x0, 9.16), (x2, 9.16))
            seg((x2, -9.16), (x2, 9.16))
            # penaltový oblouk
            a = math.degrees(math.acos(5.5 / 9.15))
            if sg > 0:
                arc(hu - 11.0, 0, 9.15, 180 - a, 180 + a, 5)
            else:
                arc(-hu + 11.0, 0, 9.15, -a, a, 5)
            G.box((sg * (hu - 11.0), e, 0), (0.4, 0.001, 0.4), 'bila_znacka')
            if goals:
                for s in (-3.66, 3.66):
                    G.rod((x0, 0, s), (x0, 2.44, s), 0.07, 'bila_znacka', seg=4)
                G.rod((x0, 2.44, -3.66), (x0, 2.44, 3.66), 0.07, 'bila_znacka', seg=4)
                xb = x0 + sg * 2.0
                G.poly_away([(xb, 0.0, -3.66), (xb, 0.0, 3.66), (xb, 2.0, 3.66), (xb, 2.0, -3.66)], ('bila_znacka', 0.85),
                            (x0, 1, 0))
                G.poly_away([(x0, 2.44, -3.66), (x0, 2.44, 3.66), (xb, 2.0, 3.66), (xb, 2.0, -3.66)], ('bila_znacka', 0.9),
                            (x0, 0, 0))
        G.box((0, e, 0), (0.5, 0.001, 0.5), 'bila_znacka')


def track(G, c, deg, y, R=36.5, straight=84.39, lanes=8, lane_w=1.22, m='tartan', infield='travnik', lines=3):
    """Atletický ovál: dvě rovinky (straight) a oblouky o poloměru R (vnitřní hrana), lanes drah po lane_w; vnitřek
    (infield) zelený (jen segmenty D mimo hřiště, hřiště se kreslí zvlášť). lines = počet bílých čar drah (lod0)."""
    W = lanes * lane_w
    n = 10 if G.lod == 0 else 4

    def oval(r):
        pts = []
        for sgn, a0 in ((1, -90), (-1, 90)):
            cu = sgn * straight / 2
            for j in range(n + 1):
                a = math.radians(a0 + 180 * j / n)
                pts.append((cu + r * math.cos(a), r * math.sin(a)))
        return pts
    with G.at(Frame.axis(c, deg, y)):
        A, B = oval(R), oval(R + W)
        for i in range(len(A)):
            j = (i + 1) % len(A)
            G.poly_away([(A[i][0], 0.0, A[i][1]), (B[i][0], 0.0, B[i][1]), (B[j][0], 0.0, B[j][1]), (A[j][0], 0.0, A[j][1])], m,
                        (A[i][0], -5.0, A[i][1]))
        # D-segmenty (tráva za brankami)
        for sgn in (1, -1):
            cu = sgn * straight / 2
            pts = [(cu, -R)] + [(cu + sgn * R * math.cos(math.radians(-90 + 180 * j / n)) * 1.0,
                                 R * math.sin(math.radians(-90 + 180 * j / n)) * sgn) for j in range(n + 1)]
            pts = ring_pos([(p[0], p[1]) for p in pts])
            G.poly([(p[0], 0.0, p[1]) for p in pts[::-1]], (infield, 0.92))
        if G.lod == 0 and lines:
            for k in range(1, lanes, max(1, lanes // lines)):
                Pp = oval(R + k * lane_w)
                for i in range(len(Pp)):
                    a, b = np.asarray(Pp[i]), np.asarray(Pp[(i + 1) % len(Pp)])
                    d = b - a
                    nn = np.array([-d[1], d[0]]) / (float(np.hypot(*d)) or 1.0) * 0.06
                    G.poly_away([(q[0], 0.02, q[1]) for q in (a - nn, b - nn, b + nn, a + nn)], 'bila_znacka', (a[0], -1, a[1]))
    return W


# ------------------------------------------------------------------------------------------------ terén a sokl
class Ter:
    """Výška terénu DMR 5G (data/terrain/L3) v lokálních souřadnicích dominanty (m nad origin), s cache."""

    def __init__(self, origin, default=0.0):
        self.o = origin
        self.c = {}
        self.default = default

    def __call__(self, x, z):
        k = (round(float(x), 1), round(float(z), 1))
        if k not in self.c:
            h = g4.terrain_h(self.o[0] + x, self.o[2] + z)
            self.c[k] = (h - self.o[1]) if h is not None else self.default
        return self.c[k]

    def ring_minmax(self, ring, step=6.0):
        P = kit.densify(ring_pos(ring), step)
        hs = [self(p[0], p[1]) for p in P]
        return min(hs), max(hs)


def skirt(G, ring, y_top, ter, m, step=6.0, below=0.6, frame=None, sub_top=None, skip=None):
    """Svislá stěna kolem prstence (normála ven) od terénu − below do y_top (y_top může být funkce (u, v)).
    ter(x, z) bere souřadnice dominanty; frame = rámec, ve kterém je ring (pro převod do terénu).
    m = materiál nebo funkce m(i) podle indexu hrany prstence ring_pos(ring); skip(i) = True hranu vynechá."""
    r = ring_pos(ring)
    T = frame.M if frame is not None else np.eye(4)

    def tw(p):
        w = T[:3, :3] @ np.array([p[0], 0.0, p[1]]) + T[:3, 3]
        return ter(w[0], w[2]) - T[1, 3]
    c = np.mean(np.asarray(r), 0)
    for e in range(len(r)):
        if skip is not None and skip(e):
            continue
        me = m(e) if callable(m) else m
        P = kit.densify([r[e], r[(e + 1) % len(r)]], step, closed=False)
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]
            ya = y_top(*a) if callable(y_top) else y_top
            yb_ = y_top(*b) if callable(y_top) else y_top
            ba, bb = tw(a) - below, tw(b) - below
            if min(ya - ba, yb_ - bb) < 0.05:
                continue
            G.poly_away([(a[0], ba, a[1]), (b[0], bb, b[1]), (b[0], yb_, b[1]), (a[0], ya, a[1])], me, (c[0], (ya + ba) / 2, c[1]))


def facing(ring, c=(0.0, 0.0)):
    """skip pro skirt/band/mullions: vynechá hrany prstence obrácené ven směrem k bodu c (vnitřní strana tribuny
    do hřiště, kterou zakrývají sedadla)."""
    E = g4.out_edges(ring)
    bad = [float(np.dot((p + q) / 2 - np.asarray(c), n)) < 0 for p, q, n in E]
    return lambda i: bad[i]


def drape(G, ring, ter, lift, m, cell=12.0):
    """Plocha položená na terén (svahy, náspy, plochy kolem stadionu) – kit_g4.drape_area v souřadnicích dominanty."""
    g4.drape_area(G, ring, ter, lift, m, cell=cell)


# ------------------------------------------------------------------------------------------------ mezikruží (střechy s otvorem)
def _ray_hit(ring, c, d):
    """Nejvzdálenější průsečík paprsku c + t·d (t > 0) s obrysem ring; vrací t (nebo None)."""
    r = np.asarray(ring_pos(ring), float)
    best = None
    for i in range(len(r)):
        a, b = r[i], r[(i + 1) % len(r)]
        e = b - a
        den = d[0] * (-e[1]) - d[1] * (-e[0])
        if abs(den) < 1e-12:
            continue
        w = a - c
        t = (w[0] * (-e[1]) - w[1] * (-e[0])) / den
        s = (d[0] * w[1] - d[1] * w[0]) / den
        if t > 1e-6 and -1e-9 <= s <= 1 + 1e-9:
            best = t if best is None else max(best, t)
    return best


def annulus(G, outer, inner, center, y_out, y_in, m, n=48, down=False, extra_angles=()):
    """Plocha mezi dvěma prstenci hvězdicovitými vůči center (střecha stadionu s otvorem nad hřištěm): paprsky po 360/n °
    a ve všech vrcholech obou prstenců, vnější hrana ve výšce y_out, vnitřní y_in (y_* může být funkce úhlu). down = normála
    dolů (podhled). Vrací seznam (úhel, bod vně, bod uvnitř)."""
    c = np.asarray(center, float)
    angs = set(round(2 * math.pi * i / n, 6) for i in range(n))
    for rg in (outer, inner):
        for p in ring_pos(rg):
            angs.add(round(math.atan2(p[1] - c[1], p[0] - c[0]) % (2 * math.pi), 6))
    for a in extra_angles:
        angs.add(round(a % (2 * math.pi), 6))
    angs = sorted(angs)
    pts = []
    for a in angs:
        d = np.array([math.cos(a), math.sin(a)])
        to, ti = _ray_hit(outer, c, d), _ray_hit(inner, c, d)
        if to is None or ti is None:
            continue
        pts.append((a, c + d * to, c + d * ti))
    yo = (lambda a: y_out) if not callable(y_out) else y_out
    yi = (lambda a: y_in) if not callable(y_in) else y_in
    for k in range(len(pts)):
        a0, o0, i0 = pts[k]
        a1, o1, i1 = pts[(k + 1) % len(pts)]
        q = [(o0[0], yo(a0), o0[1]), (o1[0], yo(a1), o1[1]), (i1[0], yi(a1), i1[1]), (i0[0], yi(a0), i0[1])]
        mid = ((o0[0] + i1[0]) / 2, (yo(a0) + yi(a1)) / 2, (o0[1] + i1[1]) / 2)
        G.poly_away(q, m, (mid[0], mid[1] + (30 if down else -30), mid[2]))
    return pts


def ring_to(ring, frame_uv):
    """Prstenec v souřadnicích dominanty (x, z) -> (u, v) rámce stavby (frame_uv = funkce (x, z) -> (u, v))."""
    return [tuple(frame_uv(p[0], p[1])) for p in ring]


def axis_fns(c, deg):
    """Převody mezi souřadnicemi dominanty (x, z) a osami stavby (u, v) pro Frame.axis(c, deg)."""
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)

    def uv(x, z):
        dx, dz = x - c[0], z - c[1]
        return (dx * ca + dz * sa, -dx * sa + dz * ca)

    def xz(u, v):
        return (c[0] + u * ca - v * sa, c[1] + u * sa + v * ca)
    return uv, xz


def glyphs(text):
    """Bitmapová písmena 5 × 7 (řádek 0 nahoře) pro nápisy ze sedadel (SPARTA, SLAVIA, BOHEMIANS…)."""
    F = {
        'A': ['01110', '10001', '10001', '11111', '10001', '10001', '10001'],
        'B': ['11110', '10001', '10001', '11110', '10001', '10001', '11110'],
        'C': ['01111', '10000', '10000', '10000', '10000', '10000', '01111'],
        'D': ['11110', '10001', '10001', '10001', '10001', '10001', '11110'],
        'E': ['11111', '10000', '10000', '11110', '10000', '10000', '11111'],
        'H': ['10001', '10001', '10001', '11111', '10001', '10001', '10001'],
        'I': ['01110', '00100', '00100', '00100', '00100', '00100', '01110'],
        'K': ['10001', '10010', '10100', '11000', '10100', '10010', '10001'],
        'L': ['10000', '10000', '10000', '10000', '10000', '10000', '11111'],
        'M': ['10001', '11011', '10101', '10101', '10001', '10001', '10001'],
        'N': ['10001', '11001', '10101', '10011', '10001', '10001', '10001'],
        'O': ['01110', '10001', '10001', '10001', '10001', '10001', '01110'],
        'P': ['11110', '10001', '10001', '11110', '10000', '10000', '10000'],
        'R': ['11110', '10001', '10001', '11110', '10100', '10010', '10001'],
        'S': ['01111', '10000', '10000', '01110', '00001', '00001', '11110'],
        'T': ['11111', '00100', '00100', '00100', '00100', '00100', '00100'],
        'U': ['10001', '10001', '10001', '10001', '10001', '10001', '01110'],
        'V': ['10001', '10001', '10001', '10001', '10001', '01010', '00100'],
        'Z': ['11111', '00001', '00010', '00100', '01000', '10000', '11111'],
        ' ': ['00000'] * 7,
    }
    cols = []
    for ch in text.upper():
        g = F.get(ch, F[' '])
        for x in range(5):
            cols.append([g[y][x] == '1' for y in range(7)])
        cols.append([False] * 7)
    return cols[:-1]      # sloupce zleva, v každém 7 řádků shora


def lettered(text, base, ink, seg_lo, seg_hi, row_lo, row_hi):
    """mat pro tier: nápis text ze sedadel barvy ink na úsecích seg_lo..seg_hi−1 (1 úsek = 1 sloupec písma) a řadách
    row_lo..row_hi (7 řad písma, row_hi nahoře = zadní řady; nejlépe 7 nebo 14 řad), jinde base."""
    cols = glyphs(text)
    nseg = seg_hi - seg_lo
    off = (nseg - len(cols)) // 2

    def f(i, k):
        j = i - seg_lo - off
        if 0 <= j < len(cols) and row_lo <= k <= row_hi:
            y = (row_hi - k) * 7 // (row_hi - row_lo + 1)
            if cols[j][min(6, y)]:
                return ink
        return base(i, k) if callable(base) else base
    return f


def split_path(a, b, n):
    """Úsečka a → b rozdělená na n stejných úseků (n + 1 bodů)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return [tuple(a + (b - a) * i / n) for i in range(n + 1)]


def preview_terrain(lid, origin, ext, step=8.0, pad=100.0):
    """Terén DMR 5G v náhledu Blenderu (jako kit_g4.preview_terrain, ale snese i další argumenty scene_setup)."""
    import sys
    X = sys.modules.get('__main__')
    if X is None or not hasattr(X, 'scene_setup') or getattr(X.scene_setup, '_ter', None) == lid:
        return
    orig = X.scene_setup

    def scene_setup(lid_, ext_, *a, **k):
        cam = orig(lid_, ext_, *a, **k)
        if lid_ != lid:
            return cam
        import bpy
        ox, oy, oz = origin
        (x0, z0), (x1, z1) = (ext[0][0] - pad, ext[0][1] - pad), (ext[1][0] + pad, ext[1][1] + pad)
        nx, nz = int((x1 - x0) / step) + 1, int((z1 - z0) / step) + 1
        verts, faces = [], []
        hmin = 1e9
        for j in range(nz):
            for i in range(nx):
                x, z = x0 + i * step, z0 + j * step
                h = g4.terrain_h(ox + x, oz + z)
                h = (h - oy) if h is not None else 0.0
                hmin = min(hmin, h)
                verts.append((x, -z, h - 0.08))
        for j in range(nz - 1):
            for i in range(nx - 1):
                a_ = j * nx + i
                faces.append((a_, a_ + nx, a_ + nx + 1, a_ + 1))
        me = bpy.data.meshes.new('teren')
        me.from_pydata(verts, [], faces)
        me.materials.append(bpy.data.materials.get('lm_zem'))
        for p in me.polygons:
            p.use_smooth = True
        ob = bpy.data.objects.new('teren', me)
        zem = bpy.data.objects.get('zem')
        coll = zem.users_collection[0] if zem else bpy.context.scene.collection
        coll.objects.link(ob)
        if zem:
            zem.location.z = hmin - 0.5 - zem.data.vertices[0].co.z
        return cam
    scene_setup._ter = lid
    X.scene_setup = scene_setup


def cam(xz_cam, y_cam, xz_tgt, y_tgt, lens=35):
    """Pohled pro VIEWS/REFS z polohy kamery (x, z, výška y nad origin) na cíl (x, z, y) -> dict(target, az, el, dist)."""
    dx, dy, dz = xz_cam[0] - xz_tgt[0], y_cam - y_tgt, xz_cam[1] - xz_tgt[1]
    d = math.sqrt(dx * dx + dy * dy + dz * dz)
    return dict(target=(xz_tgt[0], y_tgt, xz_tgt[1]), az=math.degrees(math.atan2(dx, -dz)) % 360,
                el=math.degrees(math.asin(dy / d)), dist=d, lens=lens)
