"""Doplňky stavebnice pro skupinu G2 (Staré a Nové Město): klasicistní a novorenesanční fasády (okna se šambránami,
frontony, pilastry, bosáž, balustrády, atiky), žebrované kopule, mansardy, orloj. Používá kit.py jen pro čtení.

Konvence jako kit.py: rámec stěny (s podél stěny, y nahoru, n ven), plochy CCW při pohledu zvenku.
"""
import math

import numpy as np

import kit
from kit import Frame, ngon, rect, wall_box, arch_pts, area2, _band

# ------------------------------------------------------------------------------------------------ materiály G2
# Doplní kit.MATS jen v běžícím procesu (kit.py se nemění). Klíče s předponou g2_ nekolidují s ostatními skupinami.
G2_MATS = {
    'g2_radnice_kamen': ((146, 136, 120), 0.0, 'pískovec a opuka radniční věže, šedohnědý (medián z fotky 00_front)'),
    'g2_orloj_nebe': ((58, 108, 168), 0.3, 'orloj: modrá obloha ciferníku'),
    'g2_orloj_noc': ((52, 38, 34), 0.15, 'orloj: hnědočerná noc ciferníku'),
    'g2_orloj_usvit': ((150, 82, 52), 0.15, 'orloj: červenohnědý soumrak a úsvit'),
    'g2_kalendar': ((224, 204, 150), 0.35, 'kalendářní deska orloje (zlatavá s malbami)'),
    'g2_cervena': ((150, 52, 44), 0.05, 'tmavě červená malba, terakota'),
    'g2_sgrafito': ((212, 204, 188), 0.0, 'sgrafita (světlá s tmavou kresbou, z dálky šedavá)'),
    'g2_omitka_kriz': ((214, 196, 164), 0.0, 'novorenesanční fasáda Křížovského domu'),
    'g2_omitka_volflin': ((196, 150, 120), 0.0, 'Volflínovský dům: růžovohnědá omítka'),
    'g2_omitka_mikes': ((226, 214, 186), 0.0, 'Mikešovský dům: světlá omítka'),
    'g2_omitka_kohout': ((222, 186, 132), 0.0, 'dům U Kohouta: okrová omítka'),
    'g2_mozaika': ((196, 150, 84), 0.45, 'mozaika (zlato a barvy, Obecní dům)'),
    'g2_mozaika_modra': ((70, 104, 140), 0.4, 'modrá mozaika, glazura'),
    'g2_piskovec_tmavy': ((184, 148, 112), 0.0, 'hořický pískovec Národního divadla (medián z fotky 01_front)'),
    'g2_piskovec_nd': ((198, 164, 122), 0.0, 'světlejší teplý pískovec: římsy a rámy Národního divadla'),
    'g2_piskovec_nm': ((198, 184, 152), 0.0, 'pískovec Národního muzea'),
    'g2_secese_omitka': ((220, 199, 169), 0.0, 'secesní omítka Obecního domu, teplá okrově krémová (medián z fotky 00_front)'),
    'g2_med_svetla': ((112, 162, 140), 0.35, 'světlejší patina mědi (kopule)'),
    'g2_modra_strecha': ((52, 74, 112), 0.35, 'modrá střecha (ND: modrá s hvězdami)'),
    'g2_beton_emauzy': ((198, 178, 142), 0.05, 'beton Šrámkových věží Emauz, šedobéžový (medián z fotky 00_front)'),
    'g2_sklo_hala': ((120, 150, 160), 0.6, 'prosklení nádražní haly'),
    'g2_radnice_tmavy': ((104, 94, 82), 0.0, 'tmavší kvádry zdiva radniční věže'),
    'g2_radnice_rezavy': ((132, 104, 86), 0.0, 'rezavě hnědé kvádry zdiva radniční věže'),
    'g2_oxblood': ((112, 42, 40), 0.05, 'tmavě červená omítka novogotického domu U Kříže (podle fotek)'),
    'g2_rudolfinum': ((172, 150, 117), 0.0, 'pískovec Rudolfina (medián z fotky 00_front, zatažené nebe +10 %)'),
    'g2_od_kopule_sklo': ((176, 196, 190), 0.55, 'prosklená pole kopule Obecního domu'),
    'g2_od_kopule_tmave': ((38, 50, 56), 0.6, 'tmavé prosklené pole kopule Obecního domu (podle fotek)'),
    'g2_kopule_nm': ((184, 176, 132), 0.5, 'kopule Národního muzea: světlá zlatavá (sklo v měděných žebrech, podle fotek)'),
    'g2_hala_strecha': ((172, 180, 184), 0.45, 'světlá prosklená střecha nástupištní haly'),
    'g2_ocel_hala': ((70, 84, 90), 0.35, 'ocel nádražní haly (natřená)'),
}
for _k, _v in G2_MATS.items():
    kit.MATS.setdefault(_k, _v)


# ------------------------------------------------------------------------------------------------ souřadnice
def to_frame(o, deg, p):
    """Bod p = (x, z) dominanty do rámce Frame.axis(o, deg): vrací (u, v)."""
    a = math.radians(deg)
    dx, dz = p[0] - o[0], p[1] - o[1]
    return (dx * math.cos(a) + dz * math.sin(a), -dx * math.sin(a) + dz * math.cos(a))


def bays(L, n, margin=0.0):
    """Středy n polí rovnoměrně na délce L (od okraje margin)."""
    if n <= 0:
        return []
    w = (L - 2 * margin) / n
    return [margin + w * (i + 0.5) for i in range(n)]


def faces_of_rect(u0, v0, u1, v1):
    """Čtyři stěny obdélníku u0..u1 × v0..v1 jako (a, b, inside, jméno) pro G.wall (s jde zleva doprava zvenku)."""
    c = ((u0 + u1) / 2, (v0 + v1) / 2)
    return [((u0, v1), (u1, v1), c, 'jih'), ((u1, v1), (u1, v0), c, 'vychod'), ((u1, v0), (u0, v0), c, 'sever'),
            ((u0, v0), (u0, v1), c, 'zapad')]


# ------------------------------------------------------------------------------------------------ okna a ozdoby (rámec stěny)
def glass(G, pts, m='sklo', n=0.05):
    pts = list(pts) if area2(pts) > 0 else list(pts)[::-1]
    G.poly([(p[0], p[1], n) for p in pts], m)


def win(G, s, y0, w, h, kind='flat', m_glass='sklo', m_trim='stuk', frame=0.16, d=0.12, sill=True, head=None,
        head_rise=0.5, mull=True, recess=0.0):
    """Okno paláce v rámci stěny (bez otvoru ve zdi): sklo, šambrána (rám), parapet, nadokenní římsa nebo fronton.
    kind: 'flat' (obdélník), 'round' (půlkruh), 'segment'. head: None, 'cornice', 'tri' (trojúhelníkový fronton),
    'seg' (segmentový). recess > 0 = sklo zapuštěné (stěna musí mít otvor; obvykle 0)."""
    if G.lod >= 1:
        o = arch_pts(w, y0 + h - kit.arch_height(w, kind, 0.25), kind, 0.25, n=2, y0=y0, s0=s)
        glass(G, o, m_glass, 0.08)
        return
    rise = kit.arch_height(w, kind, 0.25)
    o = arch_pts(w, y0 + h - rise, kind, 0.25, n=4 if kind != 'flat' else 1, y0=y0, s0=s)
    glass(G, o, m_glass, 0.04 - recess)
    if frame > 0:
        if kind == 'flat':
            _band(G, rect(s - w / 2 - frame, y0 - frame * 0.3, s + w / 2 + frame, y0 + h + frame),
                  rect(s - w / 2, y0, s + w / 2, y0 + h), d, m_trim)
        else:
            oo = arch_pts(w + 2 * frame, y0 + h - rise, kind, 0.25, n=4, y0=y0 - frame * 0.3, s0=s)
            ii = arch_pts(w, y0 + h - rise, kind, 0.25, n=4, y0=y0, s0=s)
            _band(G, oo[1:] + oo[:1], ii[1:] + ii[:1], d, m_trim, closed=False)
    if mull and w > 0.9:     # křížový rám (tmavý)
        wall_box(G, s - 0.05, s + 0.05, y0, y0 + h - rise * 0.3, 0.0, 0.07, 'ram', bottom=False, ends=False)
        yy = y0 + (h - rise) * 0.68
        wall_box(G, s - w / 2, s + w / 2, yy - 0.05, yy + 0.05, 0.0, 0.07, 'ram', bottom=False, ends=False)
    if sill:
        wall_box(G, s - w / 2 - frame - 0.1, s + w / 2 + frame + 0.1, y0 - 0.22, y0 - 0.02, 0.0, d + 0.12, m_trim)
    yt = y0 + h + frame
    if head == 'cornice':
        wall_box(G, s - w / 2 - frame - 0.15, s + w / 2 + frame + 0.15, yt + 0.05, yt + 0.28, 0.0, d + 0.2, m_trim)
    elif head == 'tri':
        pediment(G, s - w / 2 - frame - 0.2, s + w / 2 + frame + 0.2, yt + 0.05, head_rise, 0.0, d + 0.22, m_trim)
    elif head == 'seg':
        seg_pediment(G, s - w / 2 - frame - 0.2, s + w / 2 + frame + 0.2, yt + 0.05, head_rise, 0.0, d + 0.22, m_trim)


def corbel(G, s, y0, y1, d, w, m):
    """Krakorec (konzola) v rámci stěny: klín od y0 (u zdi) do y1 s vyložením d."""
    G.poly([(s - w / 2, y0, 0), (s + w / 2, y0, 0), (s + w / 2, y1, d), (s - w / 2, y1, d)], m)
    G.poly([(s + w / 2, y0, 0), (s + w / 2, y1, 0), (s + w / 2, y1, d)], m)
    G.poly([(s - w / 2, y0, 0), (s - w / 2, y1, d), (s - w / 2, y1, 0)], m)


def pediment(G, s0, s1, y, rise, n0, n1, m, m_tymp=None, cornice=0.18):
    """Trojúhelníkový fronton (deska) s římsou dole; m_tymp = jiný materiál tympanonu (zapuštěný)."""
    w = s1 - s0
    G.extrude_profile([(s0, y), (s1, y), (s0 + w / 2, y + rise)], n0, n1, m)
    if cornice and G.lod == 0:
        wall_box(G, s0 - 0.08, s1 + 0.08, y - cornice, y, n0, n1 + 0.06, m)
    if m_tymp and G.lod == 0:
        k = 0.16 * w
        G.poly([(s0 + k, y + 0.12, n1 + 0.01), (s1 - k, y + 0.12, n1 + 0.01), (s0 + w / 2, y + rise - k * rise / (w / 2) * 0.9, n1 + 0.01)],
               m_tymp)


def seg_pediment(G, s0, s1, y, rise, n0, n1, m, n=6):
    """Segmentový fronton (oblouková deska)."""
    w = s1 - s0
    pts = [(s0, y), (s1, y)]
    for i in range(1, n):
        t = i / n
        pts.append((s1 - w * t, y + rise * math.sin(math.pi * t) ** 0.8))
    G.extrude_profile(pts, n0, n1, m)
    if G.lod == 0:
        wall_box(G, s0 - 0.08, s1 + 0.08, y - 0.16, y, n0, n1 + 0.06, m)


def cornice_wall(G, L, y, h=0.8, d=0.7, m='stuk', steps=3, e0=0.0, e1=0.0):
    """Hlavní korunní římsa na stěně (odstupňovaná, vyložení d), s přesahem e0/e1 za rohy."""
    st = steps if G.lod == 0 else 1
    for i in range(st):
        t = d * (i + 1) / st
        y0 = y - h + h * i / st
        y1 = y - h + h * (i + 1) / st
        wall_box(G, -e0 - t * 0.0, L + e1, y0, y1, 0.0, t, m, bottom=(i == 0) or True)


def band(G, L, y, h=0.35, d=0.2, m='stuk'):
    wall_box(G, 0.0, L, y - h, y, 0.0, d, m, ends=False)


def rustic(G, L, y0, y1, m, step=0.55, d=0.1, sub=6.0):
    """Bosáž přízemí: vodorovné pásy kvádrů (střídavě vystouplé), na lod1 jen plocha."""
    if G.lod >= 1:
        G.quad((0, y0, 0), (L, y0, 0), (L, y1, 0), (0, y1, 0), m, sub)
        return
    n = max(1, int(round((y1 - y0) / step)))
    for i in range(n):
        ya = y0 + (y1 - y0) * i / n
        yb = y0 + (y1 - y0) * (i + 1) / n
        mk = m[0] if isinstance(m, tuple) else m
        f = (m[1] if isinstance(m, tuple) else 1.0) * (0.93 if i % 2 else 1.0)
        G.quad((0, ya, 0), (L, ya, 0), (L, yb - 0.06, 0), (0, yb - 0.06, 0), (mk, f), sub)
        G.quad((0, yb - 0.06, 0), (L, yb - 0.06, 0), (L, yb - 0.06, -0.06), (0, yb - 0.06, -0.06), (mk, 0.7), None)
        G.quad((0, yb - 0.06, -0.06), (L, yb - 0.06, -0.06), (L, yb, -0.06), (0, yb, -0.06), (mk, 0.6), None)
        G.quad((0, yb, -0.06), (L, yb, -0.06), (L, yb, 0), (0, yb, 0), (mk, 0.95), None)
    if d:
        pass


def pilaster_row(G, s_list, y0, y1, w=0.7, d=0.22, m='stuk', cap=True, base=True):
    if G.lod >= 1:
        return
    for s in s_list:
        wall_box(G, s - w / 2, s + w / 2, y0, y1, 0.0, d, m, bottom=False)
        if cap:
            wall_box(G, s - w / 2 - 0.12, s + w / 2 + 0.12, y1 - 0.4, y1, d, d + 0.14, m)
        if base:
            wall_box(G, s - w / 2 - 0.08, s + w / 2 + 0.08, y0, y0 + 0.45, d, d + 0.1, m)


def half_column(G, s, y0, y1, r=0.4, m='piskovec', seg=8):
    """Polosloup přiložený ke stěně (rámec stěny): dřík jako polovina n-úhelníku + hlavice a patka."""
    if G.lod >= 1:
        wall_box(G, s - r, s + r, y0, y1, 0.0, r * 0.7, m, bottom=False)
        return
    pts = [(s + r * math.cos(math.pi * i / seg), r * math.sin(math.pi * i / seg)) for i in range(seg + 1)]
    for i in range(seg):
        p, q = pts[i], pts[i + 1]
        G.poly([(p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], y1, q[1]), (p[0], y1, p[1])][::-1], m)
    wall_box(G, s - r * 1.3, s + r * 1.3, y1 - 0.45, y1, 0.0, r * 1.3, m)
    wall_box(G, s - r * 1.25, s + r * 1.25, y0, y0 + 0.4, 0.0, r * 1.25, m)


def column_free(G, c, r, y0, y1, m='piskovec', seg=10):
    """Volný sloup (portikus): kit.column s lepší hlavicí (abakus)."""
    kit.column(G, c, r, y0, y1, m, seg=seg)
    if G.lod == 0:
        G.lathe(c, [(r * 0.9, y1 - 0.75), (r * 1.25, y1 - 0.4)], m, seg=seg, cap=False)


def balustrade(G, s0, s1, y, h=1.0, n0=-0.3, n1=0.2, m='piskovec', step=0.42, posts=None):
    """Balustráda v rámci stěny (stojí na y, mezi n0 a n1): sokl, kuželky, madlo, sloupky po 'posts' m."""
    if G.lod >= 1:
        wall_box(G, s0, s1, y, y + h, n0, n1, m, bottom=False)
        back(G, s0, s1, y, y + h, n0, m)
        return
    wall_box(G, s0, s1, y, y + 0.18, n0, n1, m, bottom=False)
    wall_box(G, s0, s1, y + h - 0.18, y + h, n0 - 0.03, n1 + 0.03, m, bottom=True)
    back(G, s0, s1, y, y + 0.18, n0, m)
    back(G, s0, s1, y + h - 0.18, y + h, n0 - 0.03, m)
    nc = (n0 + n1) / 2
    r = min(0.11, (n1 - n0) * 0.3)
    n = max(1, int((s1 - s0) / step))
    for i in range(n):
        s = s0 + (s1 - s0) * (i + 0.5) / n
        if posts and abs(((s - s0) % posts)) < step * 0.5:
            continue
        G.prism(ngon((s, nc), r, 4, 45), y + 0.18, y + h - 0.18, m, top=False)
    if posts:
        k = int((s1 - s0) / posts)
        for i in range(k + 1):
            s = s0 + min(s1 - s0, i * posts)
            s = min(max(s, s0 + 0.2), s1 - 0.2)
            wall_box(G, s - 0.2, s + 0.2, y, y + h + 0.05, n0 - 0.02, n1 + 0.02, m)


def back(G, s0, s1, y0, y1, n, m):
    """Zadní líc desky (normála do −n): balustrády, atiky a mříže viditelné z obou stran."""
    G.poly([(s1, y0, n), (s0, y0, n), (s0, y1, n), (s1, y1, n)], m)


def attic_wall(G, L, y, h, m='piskovec', n0=-0.4, n1=0.15):
    wall_box(G, 0.0, L, y, y + h, n0, n1, m, bottom=False)


def vase(G, c, y0, h, m='piskovec'):
    """Váza / akroterion na atice (soustružená)."""
    r = h * 0.3
    G.lathe(c, [(r * 0.6, y0), (r * 0.45, y0 + h * 0.15), (r, y0 + h * 0.5), (r * 0.5, y0 + h * 0.85), (0.0, y0 + h)], m,
            seg=6 if G.lod == 0 else 4, cap=False)


def figure(G, c, y0, h, m='socha', facing=(0, 1), wings=False, arms_up=False):
    """Zjednodušená socha na atice/štítu (stojící postava): podstavec, roucho, trup, hlava; volitelně křídla
    (Viktorie) a zdvižené paže (vozatajové, alegorie)."""
    seg = 6 if G.lod == 0 else 4
    G.box((c[0], y0, c[1]), (h * 0.3, h * 0.06, h * 0.3), m)
    y1 = y0 + h * 0.06
    G.lathe(c, [(h * 0.15, y1), (h * 0.11, y1 + h * 0.5), (h * 0.12, y1 + h * 0.66), (h * 0.06, y1 + h * 0.76)], m, seg=seg)
    G.sphere((c[0], y1 + h * 0.84, c[1]), h * 0.07, m, seg=seg, rings=3)
    if G.lod >= 1:
        return
    f = np.asarray(facing, float)
    f /= np.linalg.norm(f) or 1
    sd = np.array([-f[1], f[0]])
    if arms_up:
        for k in (-1, 1):
            a = (c[0] + sd[0] * k * h * 0.12, y1 + h * 0.66, c[1] + sd[1] * k * h * 0.12)
            b = (c[0] + sd[0] * k * h * 0.22 + f[0] * h * 0.05, y1 + h * 1.02, c[1] + sd[1] * k * h * 0.22 + f[1] * h * 0.05)
            G.rod(a, b, h * 0.035, m, seg=4)
    if wings:
        for k in (-1, 1):
            p0 = np.array([c[0] - f[0] * h * 0.08, y1 + h * 0.7, c[1] - f[1] * h * 0.08])
            p1 = p0 + np.array([sd[0] * k * h * 0.4, h * 0.25, sd[1] * k * h * 0.4]) - np.array([f[0], 0, f[1]]) * h * 0.1
            p2 = p0 + np.array([sd[0] * k * h * 0.15, -h * 0.3, sd[1] * k * h * 0.15])
            G.poly([tuple(p0), tuple(p1), tuple(p2)], m)
            G.poly([tuple(p0), tuple(p2), tuple(p1)], m)


# ------------------------------------------------------------------------------------------------ střechy a kopule
def mansard(G, ring, y0, y_break, y_top, inset1, inset2, m='bridlice', m_top=None, overhang=0.2):
    """Mansardová střecha nad půdorysem: strmý spodní plášť do y_break (posun inset1), mírný horní do y_top (inset2)."""
    r = kit.ring_pos(ring)
    out = kit.offset_ring(r, -overhang) or r
    a = kit.offset_ring(r, inset1)
    b = kit.offset_ring(r, inset2) if a is not None else None
    if a is None or b is None:
        kit.roof_ring(G, r, y0, y_top - y0, m)
        return
    G.frustum(out, y0, a, y_break, m, top=False, sub=6.0)
    G.frustum(a, y_break, b, y_top, m_top or m, mtop=m_top or m, top=True, sub=6.0)


def frustum_in(G, r0, y0, r1, y1, m, sub=None):
    """Plášť mezi prstenci s normálou dovnitř (vnitřní svah střechy kolem dvora, ostění)."""
    a, b = list(r0), list(r1)
    if area2(a) < 0:
        a, b = a[::-1], b[::-1]
    n = len(a)
    for i in range(n):
        p, q = a[i], a[(i + 1) % n]
        P, Q = b[i], b[(i + 1) % n]
        G.quad((p[0], y0, p[1]), (q[0], y0, q[1]), (Q[0], y1, Q[1]), (P[0], y1, P[1]), m, sub)


def shrink_radial(ring, t):
    """Prstenec zmenšený o t směrem k těžišti (pro hvězdicové půdorysy, kde offset_ring selže)."""
    return kit._grow(kit.ring_pos(ring), -t)


def ridge_roof(G, ring, y_eave, y_break, y_ridge, y_court, t1=2.0, t2=4.5, t3=9.0, m='bridlice', m_in=None,
               m_court='plech_tmavy'):
    """Obvodová střecha kolem dvora: strmý mansardový pás (offset t1), horní pás k hřebeni (t2), vnitřní svah
    do dvora (t3) a plochý dvůr. Vnitřní prstence se zmenšují radiálně (robustní i pro nepravidelné půdorysy)."""
    r = kit.ring_pos(ring)
    a = kit.offset_ring(r, t1) or shrink_radial(r, t1)
    G.frustum(r, y_eave, a, y_break, m, top=False, sub=6.0)
    b = shrink_radial(a, t2 - t1)
    c = shrink_radial(a, t3 - t1)
    G.frustum(a, y_break, b, y_ridge, m, top=False, sub=6.0)
    frustum_in(G, c, y_court, b, y_ridge, m_in or m, sub=6.0)
    G.poly([(p[0], y_court, p[1]) for p in kit.ring_pos(c)[::-1]], m_court)
    return c


def ribbed_dome(G, c, r, y0, h, nrib=8, m='med', m_rib='zlato', seg=24, rings=8, rib_w=0.35, rib_d=0.25,
                lantern=None, m_lantern='piskovec', m_lantern_roof='med', oculi=0, profile='round'):
    """Žebrovaná kopule: plášť (profile 'round' = polokoule, 'pointed' = mírně lomená, 'bell' = zvoncová),
    vystouplá žebra (zlatá / kamenná), oválná okénka (oculi) mezi žebry, lucerna (r, h) se sloupky a bání.
    Vrací výšku vrcholu."""
    seg = seg if G.lod == 0 else max(8, seg // 3)
    rings = rings if G.lod == 0 else 3

    def prof(t):   # t 0..1 od paty k vrcholu: (poloměr, výška)
        a = math.pi / 2 * t
        if profile == 'pointed':
            rr = r * math.cos(a) ** 0.85
            yy = h * math.sin(a) ** 0.9
        elif profile == 'bell':
            rr = r * (1 - t ** 1.6) ** 0.7
            yy = h * (t * 1.0)
            rr = r * math.cos(a) * (1 + 0.08 * math.sin(math.pi * t))
            yy = h * math.sin(a)
        else:
            rr, yy = r * math.cos(a), h * math.sin(a)
        return rr, y0 + yy
    lr = lantern[0] if lantern else 0.0
    P = []
    for j in range(rings + 1):
        rr, yy = prof(j / rings)
        if lantern and rr < lr:
            break
        P.append((rr, yy))
    if lantern:
        # dojet přesně na poloměr lucerny
        lo, hi = 0.0, 1.0
        for _ in range(30):
            mid = (lo + hi) / 2
            if prof(mid)[0] > lr:
                lo = mid
            else:
                hi = mid
        P.append(prof(lo))
    G.lathe(c, P, m, seg=seg, cap=bool(lantern), rot=180.0 / seg)
    if G.lod == 0 and nrib:
        for k in range(nrib):
            a = 2 * math.pi * k / nrib
            d = np.array([math.cos(a), 0, math.sin(a)])
            t_ = np.array([-math.sin(a), 0, math.cos(a)])
            for j in range(len(P) - 1):
                (r0, y_0), (r1, y_1) = P[j], P[j + 1]
                p0 = np.array([c[0], y_0, c[1]]) + d * r0
                p1 = np.array([c[0], y_1, c[1]]) + d * r1
                o0, o1 = d * rib_d, d * rib_d
                w0, w1 = t_ * rib_w / 2, t_ * rib_w / 2
                A, B, C, D = p0 - w0, p0 + w0, p1 + w1, p1 - w1
                G.poly([tuple(A + o0), tuple(B + o0), tuple(C + o1), tuple(D + o1)][::-1], m_rib)
                G.poly([tuple(A), tuple(A + o0), tuple(D + o1), tuple(D)][::-1], m_rib)
                G.poly([tuple(B + o0), tuple(B), tuple(C), tuple(C + o1)][::-1], m_rib)
        if oculi:
            for k in range(oculi):
                a = 2 * math.pi * (k + 0.5) / oculi
                d = np.array([math.cos(a), 0, math.sin(a)])
                t_ = np.array([-math.sin(a), 0, math.cos(a)])
                rr, yy = prof(0.22)
                cc = np.array([c[0], yy, c[1]]) + d * (rr + 0.06)
                pts = []
                for i in range(8):
                    b = 2 * math.pi * i / 8
                    pts.append(tuple(cc + t_ * math.cos(b) * r * 0.07 + np.array([0, 1, 0]) * math.sin(b) * r * 0.1))
                G.poly(pts[::-1] if np.dot(np.cross(np.array(pts[1]) - pts[0], np.array(pts[2]) - pts[0]), d) < 0 else pts, 'sklo')
    top = P[-1][1]
    if lantern:
        lr, lh = lantern
        yl = top
        G.prism(ngon(c, lr * 1.1, 8 if G.lod == 0 else 6), yl - 0.2, yl + 0.4, m_lantern, top=False)
        if G.lod == 0:
            G.prism(ngon(c, lr * 0.82, 8), yl + 0.4, yl + lh * 0.62, 'sklo', top=False)
            for k in range(8):
                a = 2 * math.pi * (k + 0.5) / 8
                kit.column(G, (c[0] + math.cos(a) * lr * 0.95, c[1] + math.sin(a) * lr * 0.95), lr * 0.11, yl + 0.4,
                           yl + lh * 0.62, m_lantern, seg=6, base=False, capital=False)
        else:
            G.prism(ngon(c, lr * 0.9, 6), yl + 0.4, yl + lh * 0.62, m_lantern, top=False)
        G.prism(ngon(c, lr * 1.12, 8 if G.lod == 0 else 6), yl + lh * 0.62, yl + lh * 0.7, m_lantern, top=False, bottom=True)
        G.lathe(c, [(lr * 1.0, yl + lh * 0.7), (lr * 0.75, yl + lh * 0.82), (lr * 0.25, yl + lh * 0.93), (0.0, yl + lh)],
                m_lantern_roof, seg=8 if G.lod == 0 else 6)
        top = yl + lh
    return top


# ------------------------------------------------------------------------------------------------ orloj
def orloj(G, s, y0, scale=1.0):
    """Staroměstský orloj v rámci stěny věže (s = osa orloje, y0 = pata, n ven):
    kamenná gotická obruba se stříškou, okénka apoštolů, astronomický ciferník (modrá obloha, hnědá noc,
    zvířetník, zlaté ručičky), kalendářní deska a sochy po stranách. Rozměry ve skutečnosti ~4,5 × 13 m."""
    k = scale
    Wd = 4.6 * k
    top = y0 + 12.6 * k
    m_st = 'kamen_svetly'
    # zadní deska a obruba (vystupuje z věže)
    wall_box(G, s - Wd / 2, s + Wd / 2, y0 + 1.0 * k, top, 0.0, 0.35, 'g2_radnice_kamen')
    if G.lod == 0:
        for sx in (-1, 1):                # boční pilíře s fiálami
            wall_box(G, s + sx * Wd / 2 - 0.25 * k, s + sx * Wd / 2 + 0.25 * k, y0, top + 0.4, 0.0, 0.7, m_st)
            kit.pinnacle(G, (s + sx * Wd / 2, 0.45), 0.22, top + 0.4, 1.6, m_st)
    # stříška nad orlojem (pultová, plech/měď) se štítkem
    yr = top
    G.poly([(s - Wd / 2 - 0.3, yr, 1.5), (s + Wd / 2 + 0.3, yr, 1.5), (s + Wd / 2 + 0.3, yr + 1.6 * k, 0.1),
            (s - Wd / 2 - 0.3, yr + 1.6 * k, 0.1)], 'bridlice_svetla')
    G.poly([(s - Wd / 2 - 0.3, yr, 1.5), (s - Wd / 2 - 0.3, yr + 1.6 * k, 0.1), (s - Wd / 2 - 0.3, yr, 0.1)], 'kamen_svetly')
    G.poly([(s + Wd / 2 + 0.3, yr, 1.5), (s + Wd / 2 + 0.3, yr, 0.1), (s + Wd / 2 + 0.3, yr + 1.6 * k, 0.1)], 'kamen_svetly')
    # okénka apoštolů (dvě, s lomeným záklenkem) a kohout nad nimi
    ya = y0 + 10.2 * k
    for sx in (-0.9 * k, 0.9 * k):
        o = arch_pts(1.05 * k, ya + 1.2 * k, 'pointed', 0.9, n=3, y0=ya, s0=s + sx)
        glass(G, o, 'cerna', 0.37)
        if G.lod == 0:
            _band(G, arch_pts(1.35 * k, ya + 1.2 * k, 'pointed', 0.9, n=3, y0=ya - 0.15, s0=s + sx)[1:],
                  arch_pts(1.05 * k, ya + 1.2 * k, 'pointed', 0.9, n=3, y0=ya, s0=s + sx)[1:], 0.42, m_st, closed=False)
    if G.lod == 0:
        G.box((s, ya + 1.9 * k, 0.6), (0.35, 0.5, 0.25), 'zlato')     # kohout
    # astronomický ciferník
    yc = y0 + 7.2 * k
    R = 1.75 * k
    seg = 24 if G.lod == 0 else 10
    n0 = 0.4
    # rám ciferníku (kamenný čtverec s cviklíky)
    if G.lod == 0:
        wall_box(G, s - R - 0.45, s + R + 0.45, yc - R - 0.45, yc + R + 0.45, 0.35, 0.42, m_st)
    disc = ngon((s, yc), R, seg)
    G.poly([(p[0], p[1], n0 + 0.05) for p in disc], 'g2_orloj_noc')
    if G.lod == 0:
        # modrá obloha nahoře (nad obzorem), červenohnědé pásy soumraku
        sky = [(s + R * 0.98 * math.cos(a), yc + R * 0.98 * math.sin(a)) for a in np.linspace(math.radians(-18), math.radians(198), 14)]
        sky = [(s + R * 0.98 * math.cos(math.radians(198)), yc - 0.25 * k)] + sky[::-1][::-1]
        hz = [(s - R * 0.93, yc - 0.32 * k), (s + R * 0.93, yc - 0.32 * k)]
        poly_sky = [hz[1]] + [(s + R * 0.97 * math.cos(a), yc + R * 0.97 * math.sin(a))
                               for a in np.linspace(math.radians(-10), math.radians(190), 14)] + [hz[0]]
        G.poly([(p[0], p[1], n0 + 0.07) for p in poly_sky], 'g2_orloj_nebe')
        dawn = [(s - R * 0.97, yc - 0.32 * k), (s - R * 0.75, yc - 0.32 * k), (s - R * 0.62, yc - 0.95 * k), (s - R * 0.78, yc - 1.05 * k)]
        G.poly([(p[0], p[1], n0 + 0.08) for p in dawn[::-1]], 'g2_orloj_usvit')
        dusk = [(2 * s - p[0], p[1]) for p in dawn]
        G.poly([(p[0], p[1], n0 + 0.08) for p in dusk], 'g2_orloj_usvit')
        # zlaté obvodové mezikruží (24 hodin), excentrický zvířetník, ručičky
        _band(G, ngon((s, yc), R * 1.06, seg), ngon((s, yc), R * 0.9, seg), n0 + 0.12, 'zlato', side=True)
        _band(G, ngon((s, yc + 0.38 * k), R * 0.62, 16), ngon((s, yc + 0.38 * k), R * 0.5, 16), n0 + 0.16, 'zlato')
        for i in range(24):
            a = 2 * math.pi * i / 24
            cc = (s + math.cos(a) * R * 0.98, yc + math.sin(a) * R * 0.98)
            G.poly([(p[0], p[1], n0 + 0.14) for p in ngon(cc, 0.09 * k, 4, 45)], 'cerna')
        for ang, L, wd, mm in ((math.radians(64), 0.95, 0.05, 'zlato'), (math.radians(140), 0.85, 0.04, 'zlato')):
            e = np.array([math.cos(ang), math.sin(ang)])
            nn = np.array([-e[1], e[0]]) * wd * R
            a0 = np.array([s, yc])
            b0 = a0 + e * L * R
            G.poly([(*(a0 - nn), n0 + 0.19), (*(b0 - nn * 0.3), n0 + 0.19), (*(b0 + nn * 0.3), n0 + 0.19), (*(a0 + nn), n0 + 0.19)], mm)
        G.sphere((s + R * 0.45, yc + R * 0.55, n0 + 0.2), 0.17 * k, 'zlato', seg=6, rings=3)   # slunce
        G.sphere((s - R * 0.35, yc + R * 0.2, n0 + 0.2), 0.14 * k, 'socha_tmava', seg=6, rings=3)  # měsíc
    # kalendářní deska (dole)
    yk = y0 + 3.0 * k
    Rk = 1.45 * k
    G.poly([(p[0], p[1], 0.5) for p in ngon((s, yk), Rk, seg)], 'g2_kalendar')
    if G.lod == 0:
        _band(G, ngon((s, yk), Rk * 1.08, seg), ngon((s, yk), Rk * 0.96, seg), 0.55, 'zlato', side=True)
        _band(G, ngon((s, yk), Rk * 0.55, 16), ngon((s, yk), Rk * 0.42, 16), 0.55, 'g2_cervena')
        for i in range(12):
            a = 2 * math.pi * (i + 0.5) / 12
            cc = (s + math.cos(a) * Rk * 0.75, yk + math.sin(a) * Rk * 0.75)
            G.poly([(p[0], p[1], 0.54) for p in ngon(cc, Rk * 0.16, 6)], 'g2_orloj_nebe' if i % 2 else 'g2_cervena')
        G.poly([(p[0], p[1], 0.56) for p in ngon((s, yk), Rk * 0.3, 8)], 'zlato')
        # plastiky: 4 u ciferníku (Marnivec, Lakomec, Smrt, Turek) a 4 u kalendáře (Filozof, Archanděl, Astronom, Kronikář)
        for i, (sx, yy) in enumerate(((-1, yc + 0.3), (-1, yc - 1.2), (1, yc + 0.3), (1, yc - 1.2),
                                      (-1, yk + 0.1), (-1, yk - 1.3), (1, yk + 0.1), (1, yk - 1.3))):
            mm = 'socha_tmava' if i < 4 else 'socha'
            figure(G, (s + sx * (R + 0.75 * k), 0.75), yy, 1.25 * k, mm, facing=(0, 1))
        # gotický baldachýn nad kalendářem a nápisová páska
        wall_box(G, s - Wd / 2 + 0.3, s + Wd / 2 - 0.3, yc - R - 0.75, yc - R - 0.5, 0.35, 0.6, m_st)


def stair_turret(G, c, r, y0, y1, y_tip, m='g2_radnice_kamen', m_roof='bridlice', seg=8, slits=4):
    """Válcová schodišťová věžička s úzkými okénky po spirále a kuželovou střechou."""
    seg = seg if G.lod == 0 else 6
    G.prism(ngon(c, r, seg, 22.5), y0, y1, m, top=False, sub=5.0)
    if G.lod == 0:
        ring = ngon(c, r + 0.03, seg, 22.5)
        for j in range(slits):
            i = (j * 3) % seg
            p, q = np.asarray(ring[i]), np.asarray(ring[(i + 1) % seg])
            mid = (p + q) / 2
            d = (q - p) / (np.linalg.norm(q - p) or 1)
            ya = y0 + (y1 - y0) * (0.2 + 0.7 * j / max(1, slits))
            a, b = mid - d * 0.2, mid + d * 0.2
            G.poly([(b[0], ya, b[1]), (a[0], ya, a[1]), (a[0], ya + 1.2, a[1]), (b[0], ya + 1.2, b[1])], 'cerna')
        G.prism(ngon(c, r * 1.1, seg, 22.5), y1 - 0.3, y1, 'kamen_svetly', top=False, bottom=True)
    kit.roof_cone(G, c, r * 1.15, y1, y_tip, seg=seg, m=m_roof, rot=22.5)
