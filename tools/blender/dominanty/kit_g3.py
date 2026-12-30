"""Doplňkové díly skupiny G3 (kostely a památníky): stěny s okny po hranách prstence, prolamovaná (kružbová) helmice,
polygonální apsida, mozaika v tympanonu, jezdecká socha, štít s arkádou. Používá kit.py jen pro čtení.

Konvence jako kit: aktuální rámec (u, y, v), prstenec v (u, v), stěna v (s, y, n) s n ven.
Doplňkové materiály (add_mats) se přidají do kit.MATS za běhu (jen v procesu exportu, kit.py se nemění).
"""
import math

import numpy as np

import kit
from kit import Frame, ngon, ring_pos, rect

EXTRA_MATS = {
    'mozaika_zlata': ((200, 160, 72), 0.6, 'mozaika: zlaté pozadí'),
    'mozaika_modra': ((52, 82, 132), 0.45, 'mozaika: modrá (roucha, nebe)'),
    'mozaika_cervena': ((150, 54, 44), 0.35, 'mozaika: červená'),
    'mozaika_bila': ((226, 220, 204), 0.35, 'mozaika: světlé tváře a roucha'),
    'cihla_tmava': ((98, 60, 50), 0.0, 'tmavé klinkerové cihly (Plečnik, Srdce Páně)'),
    'kamen_sedy': ((168, 166, 158), 0.0, 'světle šedá žula / obklad (Vítkov)'),
    'omitka_piskova': ((214, 196, 160), 0.0, 'pískově žlutá omítka (novorenesance)'),
    'kamen_cerny': ((64, 60, 54), 0.0, 'zčernalý pískovec (helmice, fiály)'),
    'kamen_sedy_tmavy': ((98, 86, 68), 0.0, 'tmavý hnědošedý pískovec (zvětralé zdivo, Vyšehrad)'),
    'kamen_vys_clanky': ((128, 114, 90), 0.0, 'světlejší pískovcové články (Vyšehrad)'),
    'kamen_karlin_pole': ((132, 117, 96), 0.0, 'hnědošedé zdivo výplní (Karlín)'),
    'kamen_karlin': ((98, 88, 74), 0.0, 'tmavý hnědošedý pískovec (Karlín, Smíchov)'),
    'cihla_smichov': ((112, 92, 80), 0.0, 'režné šedohnědé cihly (sv. Václav, Smíchov)'),
    'omitka_lososova': ((196, 108, 86), 0.0, 'lososově červené pilastry a římsy (sv. Václav, Smíchov)'),
    'omitka_okrova': ((196, 140, 96), 0.0, 'okrová omítka (sv. Václav, Smíchov)'),
    'med_tmava': ((70, 120, 100), 0.1, 'tmavší měď (lucerny)'),
    'omitka_veletrzni': ((192, 186, 172), 0.0, 'béžově šedá omítka (Veletržní palác)'),
    'omitka_kremova': ((236, 222, 178), 0.0, 'krémová omítka (Modřany)'),
    'omitka_okrova_svetla': ((222, 186, 120), 0.0, 'světle okrové pilastry a šambrány (Modřany)'),
    'piskovec_cerveny': ((150, 112, 96), 0.0, 'červenavý pískovec (ostění portálu, Modřany)'),
    'drevo_okr': ((196, 150, 60), 0.0, 'okrově natřená vrata (Modřany)'),
    'cihla_fialova': ((72, 58, 62), 0.0, 'tmavé fialovohnědé klinkerové cihly (Srdce Páně)'),
    'kamen_hnedy': ((116, 100, 80), 0.0, 'hnědošedé zdivo z cihel a pískovce (sv. Ludmila)'),
    'kamen_hnedy_svetly': ((150, 130, 100), 0.0, 'pískovcové články, kružby (sv. Ludmila)'),
    'kamen_spire': ((74, 68, 60), 0.05, 'zčernalé kamenné jehlany (sv. Ludmila)'),
    'bridlice_modra': ((70, 78, 92), 0.25, 'modrošedá břidlice (helmice novogotických věží)'),
}


def add_mats():
    for k, v in EXTRA_MATS.items():
        kit.MATS.setdefault(k, v)


add_mats()


# ------------------------------------------------------------------------------------------------ hrany a stěny
def faces(ring):
    """[(a, b)] hrany prstence tak, aby Frame.wall(a, b) mířil n ven (s od a k b)."""
    r = ring_pos(ring)[::-1]
    return [(r[i], r[(i + 1) % len(r)]) for i in range(len(r))]


def seg_len(a, b):
    return float(math.hypot(b[0] - a[0], b[1] - a[1]))


def fix_outline(o):
    """Doplní do obrysu otvoru body na svislici středu (dole a u ploché hlavy i nahoře). kit.wall_with_openings dělí
    stěnu svislicí středu otvoru a bez těchto bodů vynechá roh otvoru (šikmé ostění vlevo dole)."""
    o = list(o) if kit.area2(o) > 0 else list(o)[::-1]
    xs = [p[0] for p in o]
    c = 0.5 * (min(xs) + max(xs))
    out = []
    n = len(o)
    for i in range(n):
        p, q = o[i], o[(i + 1) % n]
        out.append(p)
        if abs(p[1] - q[1]) < 1e-6 and (p[0] - c) * (q[0] - c) < -1e-9:
            out.append((c, p[1]))
    return out


def wall_wins(G, L, y0, y1, wins, m, sub=4.0):
    """Stěna (s 0..L, y0..y1) s okny wins = [dict(s, y0, w, h, kind, k, mullions, transoms, tracery, depth, hood,
    m_frame, m_glass)]. lod0: otvory + ostění + kružby (kit.window), lod1: plná stěna + sklo."""
    wins = [w for w in wins if w['w'] > 0.2]
    if G.lod == 0 and wins:
        # kit.wall_with_openings neumí okna nad sebou (otvory se nesmí překrývat v s): stěnu rozdělíme na vodorovné
        # pásy po řadách oken (řada = okna s překrývajícím se rozsahem y), řez vede uprostřed mezery mezi řadami
        rows = []
        for w in sorted(wins, key=lambda w: w['y0']):
            a, b = w['y0'], w['y0'] + w['h']
            if rows and a < rows[-1][1] - 1e-6:
                rows[-1][1] = max(rows[-1][1], b)
                rows[-1][2].append(w)
            else:
                rows.append([a, b, [w]])
        cuts = [y0] + [0.5 * (rows[i][1] + rows[i + 1][0]) for i in range(len(rows) - 1)] + [y1]
        for i, (_, _, ws) in enumerate(rows):
            outs = [fix_outline(kit.window_outline(w['s'], w['y0'], w['w'], w['h'], w.get('kind', 'pointed'), w.get('k', 1.0)))
                    for w in ws]
            G.wall_with_openings(L, cuts[i], cuts[i + 1], outs, m, sub)
    else:
        G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), m, sub if G.lod == 0 else None)
    for w in wins:
        kit.window(G, w['s'], w['y0'], w['w'], w['h'], kind=w.get('kind', 'pointed'), k=w.get('k', 1.0),
                   depth=w.get('depth', 0.5), splay=w.get('splay', 0.2), mullions=w.get('mullions', 0),
                   transoms=w.get('transoms', 0), tracery=w.get('tracery', True), m_frame=w.get('m_frame', 'kamen_svetly'),
                   m_glass=w.get('m_glass', 'sklo'), hood=w.get('hood', False))


def bay_wins(L, n, y0, w, h, margin=0.0, **kw):
    """n oken rovnoměrně v polích po délce L (středy polí), okraj margin na obou koncích."""
    if n <= 0:
        return []
    step = (L - 2 * margin) / n
    out = []
    for i in range(n):
        d = dict(kw)
        d.update(s=margin + step * (i + 0.5), y0=y0, w=w, h=h)
        out.append(d)
    return out


def ring_walls(G, ring, y0, y1, m, face_fn=None, sub=4.0):
    """Stěny nad prstencem po hranách: face_fn(i, L, G) -> okna pro hranu i (volá se uvnitř rámce stěny,
    smí kreslit i ozdoby na líc). Bez face_fn plné stěny."""
    for i, (a, b) in enumerate(faces(ring)):
        L = seg_len(a, b)
        if L < 0.05:
            continue
        with G.wall(a, b, 0.0):
            wins = face_fn(i, L, G) if face_fn else []
            if wins is False:        # hrana se nekreslí (přiléhá k jiné části)
                continue
            wall_wins(G, L, y0, y1, wins or [], m, sub)


def poly_out(G, pts, d, m):
    """Mnohoúhelník orientovaný tak, aby normála mířila ve směru d (u, y, v)."""
    P = np.asarray(pts, float)
    n = np.zeros(3)
    for i in range(len(P)):
        n += np.cross(P[i], P[(i + 1) % len(P)])
    G.poly(P if n @ np.asarray(d, float) >= 0 else P[::-1], m)


def edge_frame(a, b, y0=0.0):
    """Rámec stěny na hraně a → b (n ven, je-li hrana z faces())."""
    return Frame.wall(a, b, y0)


# ------------------------------------------------------------------------------------------------ věže a helmice
def _face_pt(B0, B1, A, s, t):
    L = B0 + (A - B0) * t
    R = B1 + (A - B1) * t
    return L + (R - L) * s


def openwork_spire(G, c, r, y0, y1, seg=8, rot=22.5, m='kamen_tmavy', m_rib='kamen', rows=6, solid_top=0.16,
                   crockets=True, cross=1.6, m_cross='kamen_tmavy', thick=0.22, solid_bottom=0.0, hole=1.0,
                   crocket_step=1.7, crocket_size=1.0):
    """Prolamovaná (kružbová) kamenná helmice: n-boký jehlan, každá stěna v řadách s lomenými průhledy (skutečné
    otvory, rám z obou stran + ostění), nárožní žebra s kraby, plná špička a kytka s křížem.
    solid_bottom = podíl výšky dole bez průhledů (slepá kružba), hole = zmenšení průhledů (<1 = plnější),
    crocket_step = rozteč krabů po žebru (m), crocket_size = velikost krabů.
    lod1: plný jehlan. Vrací výšku vrcholu kříže."""
    cu, cv = c
    if G.lod >= 1:
        G.pyramid(ngon(c, r, min(seg, 8), rot), y0, (cu, y1, cv), m)
        G.box((cu, y1, cv), (0.15, cross, 0.15), m_cross)
        return y1 + cross
    base = [np.array([p[0], y0, p[1]]) for p in ngon(c, r, seg, rot)]
    A = np.array([cu, y1, cv])
    yt = y0 + (y1 - y0) * (1 - solid_top)
    tt = (yt - y0) / (y1 - y0)
    for i in range(seg):
        B0, B1 = base[i], base[(i + 1) % seg]
        nrm = np.cross(B1 - B0, A - B0)
        nrm /= np.linalg.norm(nrm)
        out_dir = (B0 + B1) / 2 - np.array([cu, y0, cv])
        if nrm @ out_dir < 0:                       # pořadí bodů tak, aby normála mířila ven
            B0, B1 = B1, B0
            nrm = -nrm
        back = -nrm * thick
        # řady s otvory (rozteč se směrem nahoru zmenšuje)
        ts = [tt * (1 - (1 - k / rows) ** 1.25) for k in range(rows + 1)]
        for k in range(rows):
            ta, tb = ts[k], ts[k + 1]
            hgt = tb - ta
            P = lambda s, t: _face_pt(B0, B1, A, s, t)   # noqa: E731
            outer = [P(0.0, ta), P(1.0, ta), P(1.0, tb), P(0.5, tb), P(0.0, tb)]
            sw = 0.5 - (0.33 - 0.05 * k / rows) * hole
            vb = 0.5 - 0.4 * hole
            inner = [P(sw, ta + hgt * vb), P(1 - sw, ta + hgt * vb), P(1 - sw, ta + hgt * (vb + 0.48 * hole)),
                     P(0.5, tb - hgt * (0.5 - 0.4 * hole)), P(sw, ta + hgt * (vb + 0.48 * hole))]
            if ta < solid_bottom * tt:                          # slepá kružba: plná stěna, tmavší vpadlé pole
                G.poly(outer, m)
                G.poly([p + nrm * 0.03 for p in inner], (m, 0.72))
                continue
            for j in range(5):
                q = [outer[j], outer[(j + 1) % 5], inner[(j + 1) % 5], inner[j]]
                G.poly(q, m)                                    # líc
                G.poly([p + back for p in q[::-1]], m)          # rub (průhled je vidět skrz)
                a, b = inner[j], inner[(j + 1) % 5]
                G.poly([b, a, a + back, b + back], m_rib)       # ostění
        # plná špička
        G.poly([_face_pt(B0, B1, A, 0, tt), _face_pt(B0, B1, A, 1, tt), A], m)
    # vnitřní stožár (jádro helmice, v průhledech tmavý)
    G.prism(ngon(c, r * 0.12, 6), y0, yt, 'cerna', top=False)
    # žebra s kraby
    for i in range(seg):
        B = base[i]
        d = B - np.array([cu, y0, cv])
        d[1] = 0
        d /= np.linalg.norm(d) or 1
        a = B + d * 0.12
        G.rod(a, A + np.array([0, 0.3, 0]), 0.16, m_rib, seg=4)
        if crockets:
            L = np.linalg.norm(A - a)
            nk = max(2, int(L / crocket_step))
            cs = crocket_size
            for kk in range(1, nk):
                p = a + (A - a) * kk / nk
                tip = p + d * 0.55 * cs + np.array([0, 0.25 * cs, 0])
                G.pyramid(ngon((p[0], p[2]), 0.16 * cs, 4, 45), p[1] - 0.1 * cs, tuple(tip), m_rib)
    # vodorovný věnec u paty
    G.prism(ngon(c, r * 1.04, seg, rot), y0, y0 + 0.5, m_rib, top=False)
    # kytka a kříž
    G.lathe(c, [(0.3, y1 - 0.2), (0.55, y1 + 0.4), (0.15, y1 + 0.9)], m_rib, seg=8)
    yt2 = y1 + 0.9
    G.box((cu, yt2, cv), (0.14, cross, 0.14), m_cross)
    G.box((cu, yt2 + cross * 0.62, cv), (cross * 0.55, 0.14, 0.14), m_cross)
    return yt2 + cross


def gallery(G, ring, y, h=1.1, m='kamen_svetly', pin=True, pin_h=3.2, pin_r=0.35):
    """Ochoz s kružbovým zábradlím kolem paty helmice: krakorcová římsa, parapet (lod0 s kružbou) a fiály v rozích."""
    kit.cornice(G, ring, y, 0.6, 0.45, m, steps=2)
    r = ring_pos(ring)
    grown = kit.offset_ring(r, -0.4) or r
    for a, b in faces(grown):
        L = seg_len(a, b)
        with G.wall(a, b, 0.0):
            G.quad((0, y, 0), (L, y, 0), (L, y + h, 0), (0, y + h, 0), m)
            G.quad((L, y, -0.25), (0, y, -0.25), (0, y + h, -0.25), (L, y + h, -0.25), m)
            G.quad((0, y + h, 0), (L, y + h, 0), (L, y + h, -0.25), (0, y + h, -0.25), m)
            if G.lod == 0:     # kružba: řada slepých oblouků
                n = max(2, int(L / 0.9))
                for k in range(n):
                    s = L * (k + 0.5) / n
                    o = kit.arch_pts(L / n * 0.62, y + h * 0.55, 'pointed', 0.8, n=2, y0=y + 0.15, s0=s)
                    G.poly([(p[0], p[1], 0.04) for p in o], 'cerna')
    if pin:
        for p in grown:
            kit.pinnacle(G, (p[0], p[1]), pin_r, y, pin_h, m)


def corner_buttresses(G, ring, y0, y1, w=0.9, d=1.0, steps=3, m='kamen', m_cap='kamen_svetly', pin_h=0.0):
    """Opěráky na nárožích prstence (věže): dva na každém rohu kolmo na obě stěny."""
    for a, b in faces(ring):
        L = seg_len(a, b)
        with G.wall(a, b, 0.0):
            for s in (w / 2 + 0.05, L - w / 2 - 0.05):
                kit.buttress(G, s, w, d, y0, y1, steps=steps if G.lod == 0 else 1, m=m, m_cap=m_cap,
                             pin_h=pin_h if G.lod == 0 else 0.0)


def belfry_wins(L, y0, h, n=2, w=None, kind='pointed', **kw):
    """Zvonová okna (n vedle sebe) uprostřed líce délky L."""
    w = w or min(1.6, L / (n * 1.9))
    gap = w * 0.45
    tot = n * w + (n - 1) * gap
    s0 = (L - tot) / 2 + w / 2
    return [dict(s=s0 + i * (w + gap), y0=y0, w=w, h=h, kind=kind, **kw) for i in range(n)]


# ------------------------------------------------------------------------------------------------ apsida a střechy
def apse_pts(cu, cv, ru, rv, k):
    """Body polygonálního závěru (k stěn) od (cu, cv − rv) přes (cu + ru, cv) do (cu, cv + rv)."""
    return [(cu + ru * math.cos(-math.pi / 2 + math.pi * j / k), cv + rv * math.sin(-math.pi / 2 + math.pi * j / k))
            for j in range(k + 1)]


def apse(G, cu, cv, ru, rv, k, y0, eave, ridge, m, m_roof, win=None, butt=None, flip=False, m_cornice='kamen_svetly',
         frieze=None):
    """Polygonální apsida (presbytář) z bodu cu ve směru +u (flip = −u): stěny s okny, opěráky v rozích, střecha jako
    vějíř trojúhelníků k hřebeni (cu, ridge, cv). win(L) -> okna jedné stěny, butt = dict(w, d, steps, pin_h)."""
    sg = -1 if flip else 1
    pts = apse_pts(0, cv, ru, rv, k)
    pts = [(cu + sg * p[0], p[1]) for p in pts]
    if flip:
        pts = pts[::-1]
    # stěny: polygon je otevřený (k hran), n ven
    for j in range(k):
        a, b = pts[j], pts[j + 1]
        if not flip:
            a, b = b, a
        L = seg_len(a, b)
        with G.wall(a, b, 0.0):
            wall_wins(G, L, y0, eave, win(L) if win else [], m)
            if G.lod == 0:
                kit.wall_box(G, -0.05, L + 0.05, eave - 0.5, eave, 0.0, 0.45, m_cornice)
            if frieze:
                tracery_frieze(G, L, eave - 0.5, **frieze)
    if butt:
        for j in range(1, k):
            p = pts[j]
            dvec = np.array([p[0] - cu, 0, p[1] - cv])
            dvec /= np.linalg.norm(dvec) or 1
            t = np.array([-dvec[2], 0, dvec[0]])
            with G.at(Frame.make((p[0], 0, p[1]), t, (0, 1, 0), dvec)):
                kit.buttress(G, 0.0, butt.get('w', 0.9), butt.get('d', 1.2), y0, butt.get('y1', eave - 0.6),
                             steps=butt.get('steps', 2) if G.lod == 0 else 1, m=butt.get('m', m), m_cap=butt.get('m_cap', 'kamen_svetly'),
                             pin_h=butt.get('pin_h', 0.0) if G.lod == 0 else 0.0)
    # střecha (přesah 0,4 m)
    ov = 0.4
    f = 1 + ov / max(ru, rv)
    ep = [(cu + (p[0] - cu) * f, cv + (p[1] - cv) * f) for p in pts]
    ye = eave - ov * (ridge - eave) / max(rv, 0.1)
    top = (cu, ridge, cv)
    for j in range(k):
        a, b = ep[j], ep[j + 1]
        tri = [(a[0], ye, a[1]), (b[0], ye, b[1]), top]
        # orientace ven (normála nahoru-ven)
        n = np.cross(np.subtract(tri[1], tri[0]), np.subtract(tri[2], tri[0]))
        if n[1] < 0:
            tri = tri[::-1]
        G.poly(tri, m_roof)
    return pts


def roof_hip_end(G, u_end, v0, v1, y_eave, y_ridge, u_ridge_end, m, overhang=0.4):
    """Valba na konci hřebene (trojúhelník) – doplněk k roof_gable bez štítu."""
    tri = [(u_end, y_eave, v0), (u_end, y_eave, v1), (u_ridge_end, y_ridge, (v0 + v1) / 2)]
    n = np.cross(np.subtract(tri[1], tri[0]), np.subtract(tri[2], tri[0]))
    if n[1] < 0:
        tri = tri[::-1]
    G.poly(tri, m)


def gable_wall(G, a, b, y0, rise, m, thick=0.8, kind='tri', m_trim=None, pinnacles=False, crockets_n=0):
    """Štít na hraně a → b (z faces(), n ven) nad y0: deska tloušťky thick (−thick..0 dovnitř + 0,15 ven)."""
    L = seg_len(a, b)
    with G.wall(a, b, 0.0):
        pts = kit.gable(G, L, y0, rise, -thick, 0.15, m, kind=kind, m_trim=m_trim, pinnacles=pinnacles)
        if crockets_n and G.lod == 0:
            kit.crockets(G, (0.2, y0 + 0.3), (L / 2, y0 + rise), crockets_n, 0.14, 0.5, m_trim or m)
            kit.crockets(G, (L / 2, y0 + rise), (L - 0.2, y0 + 0.3), crockets_n, 0.14, 0.5, m_trim or m)
    return L, pts


# ------------------------------------------------------------------------------------------------ výzdoba
def mosaic_tympanum(G, s, y_spring, w, kind='pointed', k=0.9, n=0.12, theme='soud'):
    """Mozaika v tympanonu nad portálem (v rámci stěny): zlaté pole tvaru oblouku a zjednodušené postavy
    (Kristus v mandorle a světci po stranách). lod1: jen zlaté pole."""
    o = kit.arch_pts(w, y_spring, kind, k, n=6, y0=y_spring - 0.02, s0=s)[2:]
    G.poly([(p[0], p[1], n) for p in o], 'mozaika_zlata')
    if G.lod >= 1:
        return
    rise = kit.arch_height(w, kind, k)
    hh = rise * 0.82
    n2 = n + 0.03
    # mandorla s Kristem
    mand = [(s + 0.22 * w * math.cos(a) * 0.62, y_spring + hh * 0.5 + hh * 0.48 * math.sin(a))
            for a in np.linspace(0, 2 * math.pi, 13)[:-1]]
    G.poly([(p[0], p[1], n2) for p in mand], 'mozaika_modra')
    G.poly([(s - 0.06 * w, y_spring + hh * 0.12, n2 + 0.02), (s + 0.06 * w, y_spring + hh * 0.12, n2 + 0.02),
            (s + 0.045 * w, y_spring + hh * 0.72, n2 + 0.02), (s - 0.045 * w, y_spring + hh * 0.72, n2 + 0.02)], 'mozaika_cervena')
    G.poly([(p[0], p[1], n2 + 0.03) for p in ngon((s, y_spring + hh * 0.8), 0.045 * w, 8)], 'mozaika_bila')
    # světci po stranách (roucha, tváře, svatozáře)
    for side in (-1, 1):
        for j, f in enumerate((0.22, 0.34)):
            sc = s + side * f * w
            if abs(sc - s) > w * 0.46:
                continue
            top = y_spring + hh * (0.62 - 0.22 * j)
            col = 'mozaika_cervena' if (j + (side > 0)) % 2 else 'mozaika_modra'
            G.poly([(sc - 0.045 * w, y_spring + 0.05, n2), (sc + 0.045 * w, y_spring + 0.05, n2),
                    (sc + 0.03 * w, top, n2), (sc - 0.03 * w, top, n2)], col)
            G.poly([(p[0], p[1], n2 + 0.01) for p in ngon((sc, top + 0.04 * w), 0.032 * w, 8)], 'mozaika_bila')


def mosaic_panel(G, s0, s1, y0, y1, n=0.1, figures=3):
    """Obdélníková mozaika na líci (vlys, pás): zlaté pozadí, postavy v rouchách."""
    G.poly([(s0, y0, n), (s1, y0, n), (s1, y1, n), (s0, y1, n)], 'mozaika_zlata')
    if G.lod >= 1:
        return
    w = (s1 - s0) / figures
    hh = y1 - y0
    for i in range(figures):
        sc = s0 + w * (i + 0.5)
        col = ('mozaika_modra', 'mozaika_cervena', 'mozaika_bila')[i % 3]
        G.poly([(sc - w * 0.22, y0 + hh * 0.06, n + 0.02), (sc + w * 0.22, y0 + hh * 0.06, n + 0.02),
                (sc + w * 0.14, y0 + hh * 0.7, n + 0.02), (sc - w * 0.14, y0 + hh * 0.7, n + 0.02)], col)
        G.poly([(p[0], p[1], n + 0.03) for p in ngon((sc, y0 + hh * 0.8), min(w, hh) * 0.09, 8)], 'mozaika_bila')


def portal(G, s, y0, w, h, kind='pointed', k=0.9, steps=3, m='kamen_svetly', m_door='drevo', depth=1.2,
           gable_rise=0.0, tympanum=None, m_gable=None):
    """Ustupující (archivoltový) portál v rámci stěny BEZ otvoru ve zdi: stupně ostění vystupují před líc,
    dveře v hloubce, volitelně mozaika v tympanonu a vimperk (štítek) nad portálem."""
    rise = kit.arch_height(w, kind, k)
    ys = y0 + h - rise
    st = steps if G.lod == 0 else 1
    for i in range(st):
        f = 1 + 0.18 * (st - i)
        ww = w * f
        o = kit.arch_pts(ww, ys, kind, k, n=6 if G.lod == 0 else 2, y0=y0, s0=s)
        nn = depth * (st - i) / st
        inner = kit.arch_pts(w * (1 + 0.18 * (st - i - 1)), ys, kind, k, n=6 if G.lod == 0 else 2, y0=y0, s0=s)
        kit._band(G, o, inner, nn, m, side=True)
    # dveře a tympanon
    dw = w * 0.9
    door_h = ys - y0 - (0.15 if tympanum else 0)
    G.poly([(s - dw / 2, y0, 0.05), (s + dw / 2, y0, 0.05), (s + dw / 2, y0 + door_h, 0.05), (s - dw / 2, y0 + door_h, 0.05)], m_door)
    if tympanum == 'relief':      # kamenný reliéf v tympanonu
        G.poly([(s - w / 2, ys - 0.25, 0.08), (s + w / 2, ys - 0.25, 0.08), (s + w / 2, ys, 0.08), (s - w / 2, ys, 0.08)], m)
        o = kit.arch_pts(w, ys, kind, k, n=6 if G.lod == 0 else 2, y0=ys - 0.02, s0=s)[2:]
        G.poly([(p[0], p[1], 0.06) for p in o], 'socha')
        if G.lod == 0:
            for j, f in enumerate((-0.25, 0.0, 0.25)):
                kit.statue(G, (s + f * w, 0.2), ys, rise * (0.75 if j == 1 else 0.55), m='socha', arms=True)
    elif tympanum:
        G.poly([(s - w / 2, ys - 0.25, 0.08), (s + w / 2, ys - 0.25, 0.08), (s + w / 2, ys, 0.08), (s - w / 2, ys, 0.08)], m)
        mosaic_tympanum(G, s, ys, w, kind, k, n=0.07, theme=tympanum)
    else:
        o = kit.arch_pts(w, ys, kind, k, n=6 if G.lod == 0 else 2, y0=ys - 0.02, s0=s)[2:]
        G.poly([(p[0], p[1], 0.05) for p in o], 'cerna')
    if gable_rise > 0:
        ww = w * (1 + 0.18 * st) + 0.6
        top = ys + rise + gable_rise
        pts = [(s - ww / 2, ys + rise * 0.4), (s + ww / 2, ys + rise * 0.4), (s, top)]
        if G.lod == 0:    # prolomený vimperk: jen rám, tympanon pod ním zůstane vidět
            inner = kit.shrink_sy(pts, 0.42)
            kit._band(G, pts, inner, depth + 0.1, m_gable or m, side=True)
            ci = ((inner[0][0] + inner[1][0] + inner[2][0]) / 3, (inner[0][1] + inner[1][1] + inner[2][1]) / 3)
            kit.rose(G, ci[0], ci[1], min(0.5 * (inner[1][0] - inner[0][0]) * 0.36, 0.9), n=6, m=m_gable or m,
                     m_glass='kamen_tmavy', depth=0.2)
        else:
            G.extrude_profile(pts, depth * 0.6, depth + 0.1, m_gable or m)
        if G.lod == 0:
            kit.pinnacle(G, (s - ww / 2 - 0.15, depth * 0.8), 0.25, y0 + h * 0.55, top - y0 - h * 0.45, m)
            kit.pinnacle(G, (s + ww / 2 + 0.15, depth * 0.8), 0.25, y0 + h * 0.55, top - y0 - h * 0.45, m)
            G.pyramid(ngon((s, depth * 0.8), 0.2, 4, 45), top - 0.1, (s, top + 0.8, depth * 0.8), m)


def niche_statue(G, s, y0, h, m='socha', depth=0.5, m_niche='cerna'):
    """Socha ve výklenku na líci stěny (v rámci stěny)."""
    w = h * 0.42
    o = kit.arch_pts(w, y0 + h * 0.85, 'pointed', 0.8, n=3, y0=y0, s0=s)
    G.poly([(p[0], p[1], 0.03) for p in o], m_niche)
    if G.lod == 0:
        with G.at(Frame.make((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            kit.statue(G, (s, 0.25), y0, h * 0.9, m=m, facing=(0, 1))


def cross_top(G, c, y, h=1.6, m='zlato', w=None):
    w = w or h * 0.55
    G.box((c[0], y, c[1]), (0.14, h, 0.14), m)
    G.box((c[0], y + h * 0.62, c[1]), (w, 0.14, 0.14), m)
    G.box((c[0], y + h * 0.62, c[1]), (0.14, 0.14, w), m)


# ------------------------------------------------------------------------------------------------ jezdecká socha
def rot_frame(o, yaw_deg=0.0, axis='y'):
    """Rámec v bodě o = (u, y, v): axis 'x' = lokální osa y míří podél +u (lathe ležící ve směru u), otočený
    kolem svislé osy o yaw_deg (od +u ke +v)."""
    a = math.radians(yaw_deg)
    cu, sv = math.cos(a), math.sin(a)
    U = np.array([cu, 0, sv])
    V = np.array([-sv, 0, cu])
    Y = np.array([0, 1.0, 0])
    if axis == 'x':     # lokální x = −Y (dolů), y = U, z = V  (det = +1)
        return Frame.make(o, -Y, U, V)
    return Frame.make(o, U, Y, V)


def equestrian(G, c, y0, scale=1.0, yaw=0.0, m='socha_tmava', weapon=True, weapon_side=-1):
    """Jezdecká socha podle Žižky na Vítkově (B. Kafka): mohutný chladnokrevník v klidném postoji (všechny čtyři
    nohy na zemi, přední rozkročené), krk vyklenutý a hlava sklopená k hrudi, dlouhý hustý ocas; jezdec vzpřímeně,
    pravou rukou drží palcát šikmo dopředu dolů, levou otěže. c = (u, v), y0 = horní plocha podstavce, scale 1 =
    kůň ~1,9 m v kohoutku (Vítkov: scale ≈ 2,6 → socha ~9 m). Směr hlavy = +u otočené o yaw."""
    s = scale
    lo = G.lod == 0
    seg = 12 if lo else 5
    sq = 8 if lo else 4
    o = (c[0], y0, c[1])

    su = 1.3 * s       # podélné měřítko: chladnokrevník je dlouhý (nos–ocas ≈ 1,45 × výška v kohoutku)

    def P(u, y, v=0.0):
        return (u * su, y * s, v * s)
    with G.at(rot_frame(o, yaw)):
        # trup (rotační těleso podél u, záď → hruď)
        with G.at(rot_frame(P(-1.08, 1.5), 0, 'x')):
            G.lathe((0, 0), [(0.12 * s, 0.0), (0.4 * s, 0.16 * su), (0.5 * s, 0.5 * su), (0.5 * s, 1.15 * su),
                             (0.52 * s, 1.6 * su), (0.44 * s, 1.88 * su), (0.2 * s, 2.06 * su)], m, seg=seg)
        if lo:
            for sv in (-1, 1):       # široká záď a plece
                G.sphere(P(-0.7, 1.62, 0.18 * sv), 0.4 * s, m, seg=seg, rings=4)
            G.sphere(P(0.68, 1.42, 0.0), 0.44 * s, m, seg=seg, rings=4)
        # vyklenutý krk a sklopená hlava
        G.rod(P(0.62, 1.66), P(1.02, 2.18), 0.37 * s, m, seg=sq)
        G.rod(P(1.0, 2.2), P(1.3, 2.2), 0.27 * s, m, seg=sq)
        G.rod(P(1.32, 2.2), P(1.52, 1.5), 0.18 * s, m, seg=sq)
        if lo:
            G.sphere(P(1.53, 1.47), 0.14 * s, m, seg=6, rings=3)         # nozdry
            G.rod(P(0.66, 2.0), P(1.22, 2.45), 0.14 * s, m, seg=4)       # hříva
            for sv in (-1, 1):
                G.rod(P(1.3, 2.38, 0.08 * sv), P(1.36, 2.55, 0.1 * sv), 0.04 * s, m, seg=3)   # uši
        # ocas: hustý, až k hleznům
        G.rod(P(-1.08, 1.8), P(-1.32, 1.25), 0.16 * s, m, seg=4)
        G.rod(P(-1.32, 1.25), P(-1.4, 0.5), 0.14 * s, m, seg=4)
        # nohy: (kyčel/loket, koleno/hlezno, kopyto)
        legs = [((0.72, 0.26), (0.8, 0.62), (0.86, 0.0)), ((0.68, -0.26), (0.62, 0.62), (0.56, 0.0)),
                ((-0.78, 0.26), (-0.98, 0.72), (-0.9, 0.0)), ((-0.78, -0.26), (-0.9, 0.72), (-0.8, 0.0))]
        for (u0, v0), (u1, y1), (u2, y2) in legs:
            G.rod(P(u0, 1.3, v0), P(u1, y1, v0), 0.19 * s, m, seg=sq)
            G.rod(P(u1, y1, v0), P(u2, 0.13, v0), 0.12 * s, m, seg=4)
            if lo:
                G.frustum(ngon((u2 * su, v0 * s), 0.15 * s, 6), 0.0, ngon((u2 * su, v0 * s), 0.12 * s, 6), 0.16 * s, m,
                          top=False)
        # jezdec
        for sv in (-1, 1):
            G.rod(P(0.02, 2.0, 0.22 * sv), P(0.26, 1.62, 0.52 * sv), 0.12 * s, m, seg=4)    # stehna
            G.rod(P(0.26, 1.62, 0.52 * sv), P(0.18, 1.12, 0.5 * sv), 0.09 * s, m, seg=4)    # holeně
            if lo:
                G.box(P(0.26, 1.08, 0.5 * sv), (0.3 * s, 0.1 * s, 0.13 * s), m)            # boty ve třmenech
        G.lathe((0.0, 0), [(0.34 * s, 1.95 * s), (0.31 * s, 2.35 * s), (0.3 * s, 2.7 * s), (0.18 * s, 2.82 * s)], m,
                seg=seg)
        G.sphere(P(0.03, 2.98), 0.15 * s, m, seg=seg, rings=4 if lo else 3)
        if lo:
            G.frustum(ngon((0.03 * s, 0), 0.17 * s, 6), 3.0 * s, ngon((0.03 * s, 0), 0.1 * s, 6), 3.2 * s, m)   # čepice
            G.frustum(ngon((-0.12 * s, 0), 0.46 * s, 6), 1.85 * s, ngon((-0.06 * s, 0), 0.3 * s, 6), 2.75 * s, m,
                      top=False)    # plášť
            G.rod(P(0.08, 2.62, 0.3 * -weapon_side), P(0.45, 2.15, 0.2 * -weapon_side), 0.07 * s, m, seg=4)  # otěže
        if weapon:     # pravá ruka s palcátem zdvižená do strany (fotka zepředu)
            w = -weapon_side
            sh = P(0.06, 2.68, -0.3 * w)
            elbow = P(0.14, 2.82, -0.62 * w)
            hand = P(0.2, 3.22, -0.78 * w)
            G.rod(sh, elbow, 0.085 * s, m, seg=4)
            G.rod(elbow, hand, 0.075 * s, m, seg=4)
            G.rod(P(0.22, 3.05, -0.8 * w), P(0.16, 3.75, -0.95 * w), 0.04 * s, m, seg=4)
            G.sphere(P(0.15, 3.78, -0.96 * w), 0.11 * s, m, seg=6, rings=3)


# ------------------------------------------------------------------------------------------------ různé
def ring_from_rect(u0, v0, u1, v1):
    return rect(u0, v0, u1, v1)


def axis_frame(o_xz, deg):
    return Frame.axis(o_xz, deg)


# ------------------------------------------------------------------------------------------------ obecné stavební celky
def tower(G, ring, top, rows, m='kamen', m_trim='kamen_svetly', keep=None, bands=(), butt=None, west=None,
          clock=None, wimperg=None, corner_pins=None, deck=None, m_low=None):
    """Hranolová věž nad prstencem (obdélník) do výšky top.
    rows = [dict(y0, h, n, w, kind, k, mullions, transoms, m_glass)] okna na každé stěně (n vedle sebe),
    keep(mid, row) -> False = okno na stěně se středem mid vynechat (pod střechou lodi), bands = výšky kordonových říms,
    butt = dict(w, d, steps, y1) nárožní opěráky, west = (mid_test, fn(G, L)) ozdoba vybrané stěny (portál),
    clock = dict(y, r, test) ciferníky, wimperg = dict(rise, rose) štítky nad hranolem, corner_pins = dict(r, h),
    m_low = (y, materiál) jiné zdivo dolní části (do výšky y, okna celá pod ní)."""
    for a, b in faces(ring):
        L = seg_len(a, b)
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        with G.wall(a, b, 0.0):
            wins = []
            for r in rows:
                if keep and keep(mid, r) is False:
                    continue
                wins += belfry_wins(L, r['y0'], r['h'], n=r.get('n', 1), w=r.get('w'), kind=r.get('kind', 'pointed'),
                                    k=r.get('k', 0.9), mullions=r.get('mullions', 0), transoms=r.get('transoms', 0),
                                    depth=r.get('depth', 0.5), m_glass=r.get('m_glass', 'sklo'),
                                    tracery=r.get('tracery', True), m_frame=r.get('m_frame', m_trim))
            if m_low:
                yl = m_low[0]
                wall_wins(G, L, 0.0, yl, [w for w in wins if w['y0'] + w['h'] <= yl], m_low[1])
                wall_wins(G, L, yl, top, [w for w in wins if w['y0'] + w['h'] > yl], m)
            else:
                wall_wins(G, L, 0.0, top, wins, m)
            for y in bands:
                kit.wall_box(G, 0.0, L, y - 0.45, y, 0.0, 0.32, m_trim)
            if west and west[0](mid):
                west[1](G, L)
            if clock and (clock.get('test') is None or clock['test'](mid)):
                kit.dial(G, L / 2, clock['y'], clock['r'], m_face=clock.get('m_face', 'ciselnik'),
                         m_ring=clock.get('m_ring', 'zlato'), m_hand=clock.get('m_hand', 'zlato'))
            if wimperg:
                with G.at(Frame.make((L * 0.08, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                    w2 = L * 0.84
                    kit.gable(G, w2, top - 0.3, wimperg['rise'], -0.3, 0.35, m, kind='tri', m_trim=m_trim)
                    if G.lod == 0:
                        kit.crockets(G, (0.3, top + 0.3), (w2 / 2, top + wimperg['rise'] - 0.4), 4, 0.13, 0.5, m_trim)
                        kit.crockets(G, (w2 / 2, top + wimperg['rise'] - 0.4), (w2 - 0.3, top + 0.3), 4, 0.13, 0.5, m_trim)
                        G.pyramid(ngon((w2 / 2, 0.0), 0.22, 4, 45), top + wimperg['rise'] - 0.4,
                                  (w2 / 2, top + wimperg['rise'] + 0.9, 0.0), m_trim)
                        if wimperg.get('clock'):
                            with G.at(Frame.make((0, 0, 0.35), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                                kit.dial(G, w2 / 2, top + wimperg['rise'] * 0.36, wimperg['rise'] * 0.24, m_face='cerna',
                                         m_ring='zlato', m_hand='zlato')
                        elif wimperg.get('rose'):
                            with G.at(Frame.make((0, 0, 0.35), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
                                kit.rose(G, w2 / 2, top + wimperg['rise'] * 0.38, wimperg['rise'] * 0.2, n=8, m=m_trim,
                                         m_glass='cerna')
    if butt:
        corner_buttresses(G, ring, 0.0, butt.get('y1', top * 0.7), w=butt.get('w', 1.1), d=butt.get('d', 1.3),
                          steps=butt.get('steps', 3), m=m, m_cap=m_trim)
    if corner_pins:
        for p in ring:
            kit.pinnacle(G, (p[0], p[1]), corner_pins.get('r', 0.45), top - 0.5, corner_pins.get('h', 5.0),
                         corner_pins.get('m', m_trim), m_tip=corner_pins.get('m_tip'))
            if corner_pins.get('crockets'):
                pinnacle_crockets(G, (p[0], p[1]), corner_pins.get('r', 0.45), top - 0.5, corner_pins.get('h', 5.0),
                                  corner_pins.get('m', m_trim), n=corner_pins['crockets'])
    G.prism(ring, top - 0.4, top - 0.1, deck or m, top=True, walls=False)


def solid_spire(G, c, r, y0, y1, seg=8, rot=22.5, m='kamen_tmavy', m_rib='kamen', crockets=True, cross=1.6,
                m_cross='zlato', bands=0, m_band=None, ball=0.0, lucarnes=0, lucarne_t=0.06):
    """Plná n-boká helmice (kamenná nebo krytá) s nárožními žebry, kraby, světlejšími pásy a křížem; lucarnes = počet
    vikýřků (štítků) u paty."""
    cu, cv = c
    kit.spire(G, c, r, y0, y1, m=m, seg=seg, rot=rot, bands=bands, m_band=m_band or m)
    if G.lod == 0:
        base = [np.array([p[0], y0, p[1]]) for p in ngon(c, r, seg, rot)]
        A = np.array([cu, y1, cv])
        for B in base:
            d = B - np.array([cu, y0, cv])
            d[1] = 0
            d /= np.linalg.norm(d) or 1
            a = B + d * 0.08
            G.rod(a, A, 0.12, m_rib, seg=4)
            if crockets:
                L = np.linalg.norm(A - a)
                nk = max(2, int(L / 1.8))
                for kk in range(1, nk):
                    p = a + (A - a) * kk / nk
                    tip = p + d * 0.45 + np.array([0, 0.2, 0])
                    G.pyramid(ngon((p[0], p[2]), 0.13, 4, 45), p[1] - 0.08, tuple(tip), m_rib)
        if lucarnes:
            ring = ngon(c, r, seg, rot)
            for i in range(0, seg, max(1, seg // lucarnes)):
                p, q = np.asarray(ring[i]), np.asarray(ring[(i + 1) % seg])
                mid = (p + q) / 2
                dn = mid - np.asarray(c)
                dn /= np.linalg.norm(dn)
                t = (q - p) / np.linalg.norm(q - p)
                w = np.linalg.norm(q - p) * 0.5 * (1 - lucarne_t)
                hh = (y1 - y0) * 0.14
                mid = np.asarray(c) + (mid - np.asarray(c)) * (1 - lucarne_t)
                o = (mid[0] + dn[0] * 0.15, y0 + (y1 - y0) * lucarne_t, mid[1] + dn[1] * 0.15)
                with G.at(Frame.make(o, (t[0], 0, t[1]), (0, 1, 0), (dn[0], 0, dn[1]))):
                    kit.gable(G, w, 0.0, hh, -0.8, 0.0, m_rib, kind='tri')
                    G.poly([(w * 0.3, 0.2, 0.03), (w * 0.7, 0.2, 0.03), (w * 0.7, hh * 0.45, 0.03), (w * 0.5, hh * 0.65, 0.03),
                            (w * 0.3, hh * 0.45, 0.03)], 'cerna')
    yt = y1
    if ball:
        G.sphere((cu, yt + ball * 0.7, cv), ball, 'zlato', seg=8 if G.lod == 0 else 5, rings=4 if G.lod == 0 else 3)
        yt += ball * 1.4
    if cross:
        cross_top(G, c, yt, cross, m_cross)
        yt += cross
    return yt


def nave_walls(G, u0, u1, v, y0, y1, wins_u, m, m_trim='kamen_svetly', butt_u=(), butt=None, cornice=True, out_sign=1,
               frieze=None):
    """Podélná stěna lodi v rovině v = konst. od u0 do u1 (n ven = out_sign·v). wins_u = [dict(u, y0, w, h, …)],
    butt_u = polohy opěráků (u), butt = dict(w, d, steps, pin_h, y1)."""
    a, b = ((u0, v), (u1, v)) if out_sign > 0 else ((u1, v), (u0, v))
    L = u1 - u0
    with G.wall(a, b, 0.0):
        def S(u):
            return u - u0 if out_sign > 0 else u1 - u
        wins = []
        for w in wins_u:
            d = dict(w)
            d['s'] = S(d.pop('u'))
            wins.append(d)
        wall_wins(G, L, y0, y1, wins, m)
        if cornice and G.lod == 0:
            kit.wall_box(G, -0.05, L + 0.05, y1 - 0.55, y1, 0.0, 0.45, m_trim)
        if frieze:
            tracery_frieze(G, L, y1 - (0.55 if cornice else 0.0), **frieze)
        if butt:
            for u in butt_u:
                kit.buttress(G, S(u), butt.get('w', 0.85), butt.get('d', 1.2), y0, butt.get('y1', y1 + 0.4),
                             steps=butt.get('steps', 2) if G.lod == 0 else 1, m=butt.get('m', m), m_cap=butt.get('m_cap', m_trim),
                             pin_h=butt.get('pin_h', 0.0) if G.lod == 0 else 0.0, pin_m=butt.get('pin_m'))


def end_wall(G, u, v0, v1, y0, y1, m, out_sign=-1, fn=None):
    """Čelní stěna v rovině u = konst. (v0..v1), n ven = out_sign·u; fn(G, L) kreslí výzdobu (s od v0 pro out −1)."""
    a, b = ((u, v0), (u, v1)) if out_sign < 0 else ((u, v1), (u, v0))
    L = abs(v1 - v0)
    with G.wall(a, b, 0.0):
        wins = fn(G, L) if fn else []
        wall_wins(G, L, y0, y1, wins or [], m)


def tracery_frieze(G, L, y, h=0.75, pitch=0.75, d=0.16, m='kamen_svetly', m_hole='cerna', margin=0.1):
    """Kružbový vlys (ochoz) pod korunní římsou v rámci stěny: pás s řadou drobných lomených trojlistů, nahoře
    lišta; y = horní hrana. lod1: nic."""
    if G.lod >= 1 or L < 0.8:
        return
    kit.wall_box(G, -0.02, L + 0.02, y - h, y, 0.0, d, m)
    n = max(1, int((L - 2 * margin) / pitch))
    w = (L - 2 * margin) / n
    for i in range(n):
        sc = margin + w * (i + 0.5)
        o = kit.arch_pts(w * 0.62, y - h * 0.3, 'pointed', 0.9, n=2, y0=y - h * 0.82, s0=sc)
        G.poly([(p[0], p[1], d + 0.01) for p in o], m_hole)
    kit.wall_box(G, -0.08, L + 0.08, y - h - 0.12, y - h + 0.02, 0.0, d + 0.06, m)


def cresting(G, u0, u1, y, v=0.0, h=0.75, pitch=0.6, m='plech_tmavy'):
    """Litinový hřebenový ozdobný hřeben (cresting) podél u na hřebeni (y, v): sloupky, horní lišta, kosočtverce.
    lod1: nic."""
    if G.lod >= 1:
        return
    n = max(1, int((u1 - u0) / pitch))
    G.rod((u0, y + h, v), (u1, y + h, v), 0.035, m, seg=3)
    G.rod((u0, y + 0.15, v), (u1, y + 0.15, v), 0.03, m, seg=3)
    for i in range(n + 1):
        u = u0 + (u1 - u0) * i / n
        G.rod((u, y, v), (u, y + h + (0.25 if i % 4 == 0 else 0.0), v), 0.03, m, seg=3)
        if i < n:
            um = u + (u1 - u0) / n / 2
            G.poly([(um, y + 0.2, v), (um + 0.16, y + h / 2 + 0.08, v), (um, y + h - 0.05, v), (um - 0.16, y + h / 2 + 0.08, v)], m)
            G.poly([(um, y + 0.2, v), (um - 0.16, y + h / 2 + 0.08, v), (um, y + h - 0.05, v), (um + 0.16, y + h / 2 + 0.08, v)], m)


def pinnacle_crockets(G, c, r, y0, h, m, n=3, size=1.0):
    """Kraby po hranách jehlanu kit.pinnacle (fiála c, r, y0, h; jehlan začíná ve 40 % výšky)."""
    if G.lod >= 1:
        return
    ys = y0 + h * 0.4
    apex = np.array([c[0], y0 + h, c[1]])
    for corner in ngon(c, r * 1.15, 4, 45):
        b = np.array([corner[0], ys, corner[1]])
        dv = np.array([corner[0] - c[0], 0.0, corner[1] - c[1]])
        dv /= np.linalg.norm(dv) or 1
        for k in range(1, n + 1):
            p = b + (apex - b) * k / (n + 1)
            tip = p + dv * 0.28 * size + np.array([0, 0.18 * size, 0])
            G.pyramid(ngon((p[0], p[2]), 0.08 * size, 4, 45), p[1] - 0.06 * size, tuple(tip), m)


def lombard(G, L, y, pitch=0.9, h=0.55, d=0.14, m='omitka_bila', margin=0.2):
    """Obloučkový vlys (románský / novorománský) pod římsou v rámci stěny: řada drobných půlkruhových obloučků."""
    if G.lod >= 1:
        return
    n = max(1, int((L - 2 * margin) / pitch))
    w = (L - 2 * margin) / n
    for i in range(n):
        s = margin + w * (i + 0.5)
        o = kit.arch_pts(w, y - h * 0.55, 'round', n=2, y0=y - h, s0=s)[2:]
        inn = kit.arch_pts(w * 0.7, y - h * 0.55, 'round', n=2, y0=y - h, s0=s)[2:]
        kit._band(G, o, inn, d, m, closed=False)
    kit.wall_box(G, 0.0, L, y - 0.05, y + 0.25, 0.0, d + 0.1, m)


def lesenes(G, L, y0, y1, pitch, w=0.7, d=0.15, m='omitka_bila', ends=True):
    """Lizény v pravidelném rytmu (pitch) po délce stěny."""
    if G.lod >= 1:
        return
    n = max(1, int(round(L / pitch)))
    for i in range(0 if ends else 1, n + 1 if ends else n):
        s = min(max(L * i / n, w / 2), L - w / 2)
        kit.wall_box(G, s - w / 2, s + w / 2, y0, y1, 0.0, d, m, bottom=False)
