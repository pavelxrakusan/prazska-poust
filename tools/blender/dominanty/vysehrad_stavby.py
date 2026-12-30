"""Brány a budovy Vyšehradu pro vysehrad_hradby.py (portály tunelu, Libušina lázeň, Staré purkrabství, rotunda
sv. Martina, Leopoldova, Táborská a Cihelná brána, Špička, Nové děkanství). Souřadnice baziliky (viz vysehrad_hradby).
Každá funkce dostane G a DMR (kit_vys.DMR) a sama si založí díl G.part(...)."""
import math

import numpy as np

import kit
import kit_vys as KV
from kit import Frame, ngon, rect


def faces(ring):
    P = kit.ring_pos(ring)
    return [(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]


def portal_tunel(G, D, c, deg, w=7.6, h=6.2, tower_side=1):
    """Novogotický portál Vyšehradského tunelu (1902–1905): kyklopské zdivo, oblouk s pískovcovou obrubou, vlys
    obloučků a cimbuří, válcová věž s cimbuřím na jedné straně. c = střed paty portálu (x, z), deg = osa líce
    (u podél líce), líc míří k −v (od skály, tunel pokračuje k +v)."""
    y0 = float(D.sample(c[0], c[1])) - 0.4
    with G.at(Frame.axis(c, deg, y0)):
        L = 15.0
        H = h + 4.2
        with G.wall((L / 2, 0.0), (-L / 2, 0.0), 0.0, inside=(0.0, 3.0)):
            o = kit.window_outline(L / 2, 0.0, w, h, 'round')
            G.wall_with_openings(L, 0.0, H, [o], 'kamen_nabrezi', sub=5.0)
            G.reveal(o, 0.0, -3.0, ('kamen_nabrezi', 0.8))
            G.poly([(p[0], p[1], -3.0) for p in o], 'cerna')
            if G.lod == 0:
                oo = kit.shrink_sy(o, -0.7)
                kit._band(G, oo, o, 0.25, 'kamen_hradby', closed=False, side=True)
                n = 11
                for i in range(n):          # vlys obloučků pod cimbuřím
                    sc = 0.6 + (L - 1.2) * (i + 0.5) / n
                    a = kit.arch_pts(0.75, H - 0.75, 'round', n=3, y0=H - 1.2, s0=sc)
                    G.poly([(p[0], p[1], 0.32) for p in a], ('kamen_hradby', 0.85))
                kit.wall_box(G, 0.0, L, H - 0.5, H, 0.0, 0.45, 'kamen_hradby')
                KV.crenel(G, L, H, h=0.95, w=0.9, gap=0.7, d=0.45, m='kamen_nabrezi')
            else:
                kit.wall_box(G, 0.0, L, H - 0.4, H + 0.9, 0.0, 0.4, 'kamen_nabrezi')
        tc = (tower_side * (L / 2 - 0.6), -0.6)      # válcová věž
        seg = 10 if G.lod == 0 else 6
        G.prism(ngon(tc, 2.0, seg), 0.0, H + 3.0, 'kamen_nabrezi', top=False)
        G.prism(ngon(tc, 2.35, seg), H + 3.0, H + 3.7, 'kamen_hradby', top=True)
        if G.lod == 0:
            for i in range(0, seg, 2):
                a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 0.8) / seg
                p = [(tc[0] + 2.3 * math.cos(a), tc[1] + 2.3 * math.sin(a)) for a in (a0, a1)]
                q = [(tc[0] + 1.7 * math.cos(a), tc[1] + 1.7 * math.sin(a)) for a in (a0, a1)]
                G.prism([p[0], p[1], q[1], q[0]], H + 3.7, H + 4.6, 'kamen_nabrezi')
            bc = (-tower_side * (L / 2 + 1.2), -0.3)       # nízká hranolová věžička na druhé straně
            G.prism(rect(bc[0] - 1.1, bc[1] - 1.1, bc[0] + 1.1, bc[1] + 1.1), 0.0, H - 1.0, 'kamen_nabrezi', top=True)
            G.prism(rect(bc[0] - 1.3, bc[1] - 1.3, bc[0] + 1.3, bc[1] + 1.3), H - 1.0, H - 0.5, 'kamen_hradby', top=True)


def libusina_lazen(G, D, c=(-144.0, 93.0)):
    """Zřícenina gotické strážní věže (tzv. Libušina lázeň) na výběžku skály nad tunelem: obvodové zdi z lomového
    kamene bez střechy, nerovná koruna, velký oblouk k řece a okénka."""
    G.part('libusina_lazen')
    y0 = float(D.sample(c[0], c[1])) - 2.0
    with G.at(Frame.axis(c, 100.0, y0)):
        L, W, t = 9.0, 5.6, 0.9
        P = kit.ring_pos(rect(-L / 2, -W / 2, L / 2, W / 2))
        tops = [7.2, 5.6, 6.4, 4.8]
        for i in range(4):
            a, b = P[i], P[(i + 1) % 4]
            Lw = float(np.hypot(b[0] - a[0], b[1] - a[1]))
            with G.wall(a, b, 0.0, inside=(0.0, 0.0)):
                ops = []
                if G.lod == 0 and i == 0:
                    ops = [kit.window_outline(Lw * 0.5, 2.0, 2.4, 3.6, 'round')]
                elif G.lod == 0 and i == 2:
                    ops = [kit.window_outline(Lw * 0.3, 3.0, 0.8, 1.4, 'round'),
                           kit.window_outline(Lw * 0.72, 3.0, 0.8, 1.4, 'round')]
                y1 = tops[i]
                G.wall_with_openings(Lw, 0.0, y1, ops, 'kamen_lazen', sub=3.0)
                for o in ops:
                    G.reveal(o, 0.0, -t, ('kamen_lazen', 0.8))
                if G.lod == 0:
                    for k in range(4):           # nerovná koruna zříceniny
                        s0, s1 = Lw * k / 4, Lw * (k + 1) / 4
                        dh = 0.4 + 0.9 * abs(math.sin(i * 1.7 + k * 2.3))
                        kit.wall_box(G, s0, s1, y1, y1 + dh, -t, 0.0, ('kamen_lazen', 0.95 + 0.05 * (k % 2)), bottom=False)
                else:
                    kit.wall_box(G, 0.0, Lw, y1 - 0.1, y1, -t, 0.0, 'kamen_lazen', bottom=False)
        Pi = kit.offset_ring(P, t) or P
        Pi = kit.ring_pos(Pi)
        for i in range(4):              # vnitřní líce (vidět shora)
            a, b = Pi[(i + 1) % 4], Pi[i]
            G.poly_away([(a[0], 0.0, a[1]), (b[0], 0.0, b[1]), (b[0], tops[i], b[1]), (a[0], tops[i], a[1])],
                        ('kamen_lazen', 0.75), ((a[0] + b[0]) * 1.5, 2.0, (a[1] + b[1]) * 1.5))
        G.poly([(p[0], 0.6, p[1]) for p in Pi[::-1]], 'zelen_skala')


def purkrabstvi(G, D, ring):
    """Staré purkrabství (Galerie Vyšehrad) na hraně skály: bílá omítka, sedlová střecha z pálených tašek."""
    G.part('stare_purkrabstvi')
    c, deg, lu, lv = KV.min_rect(ring)
    y0 = float(D.sample(*c)) - 1.2
    with G.at(Frame.axis(c, deg, y0)):
        u0, u1, v0, v1 = -lu / 2, lu / 2, -lv / 2, lv / 2
        eave, ridge = 6.6, 12.2
        for a, b in faces(rect(u0, v0, u1, v1)):
            Lw = float(np.hypot(b[0] - a[0], b[1] - a[1]))
            with G.wall(a, b, 0.0, inside=(0.0, 0.0)):
                G.quad((0, 0, 0), (Lw, 0, 0), (Lw, eave, 0), (0, eave, 0), 'omitka_bila', 6.0)
                if Lw > 15:
                    n = int(Lw / 3.6)
                    for k in range(n):
                        for fl in (1.4, 4.2):
                            kit.rect_window(G, Lw * (k + 0.5) / n, fl, 1.0, 1.4, m_trim='omitka_bila')
                else:
                    G.poly([(0, eave, 0), (Lw, eave, 0), (Lw / 2, ridge, 0)], 'omitka_bila')
                    for k, fl in ((0.3, 1.4), (0.7, 1.4), (0.3, 4.2), (0.7, 4.2), (0.5, 7.4)):
                        kit.rect_window(G, Lw * k, fl, 0.9, 1.3, m_trim='omitka_bila')
        kit.roof_gable(G, u0, u1, v0, v1, eave, ridge, m='tasky', overhang=0.45, courses=8, step=0.04)


def rotunda(G, D, c=(249.2, 122.3)):
    """Rotunda sv. Martina (konec 11. stol., obnova 1878): válcová loď z opukových kvádrů, kuželová střecha z tašek
    s lucernou a křížem, půlkruhová apsida na východě, novorománský portál na západě."""
    G.part('rotunda')
    y0 = float(D.sample(*c)) - 0.6
    seg = 20 if G.lod == 0 else 10
    R = 4.75
    with G.at(Frame.make((0, y0, 0))):
        G.prism(ngon(c, R + 0.15, seg), 0.0, 0.5, 'kamen_tmavy', top=False)
        G.prism(ngon(c, R, seg), 0.5, 7.4, ('kamen', 1.05), top=False, sub=3.0)
        kit.cornice(G, ngon(c, R, seg), 7.9, 0.5, 0.35, 'omitka_bila', steps=1)
        G.lathe(c, [(R + 0.45, 7.75), (2.1, 9.6), (1.95, 9.7)], 'tasky', seg=seg, cap=False)
        G.prism(ngon(c, 1.95, seg // 2), 9.6, 12.6, 'kamen', top=False)        # lucerna
        kit.cornice(G, ngon(c, 1.95, seg // 2), 12.8, 0.3, 0.25, 'omitka_bila', steps=1)
        G.lathe(c, [(2.25, 12.7), (0.18, 13.9)], 'tasky', seg=seg // 2, cap=False)
        G.sphere((c[0], 14.1, c[1]), 0.18, 'zlato', seg=6, rings=3)
        G.rod((c[0], 14.1, c[1]), (c[0], 15.2, c[1]), 0.05, 'zlato')
        G.rod((c[0] - 0.3, 14.85, c[1]), (c[0] + 0.3, 14.85, c[1]), 0.04, 'zlato')
        ac = (c[0] + R - 0.6, c[1])           # apsida k východu
        n_a = 7 if G.lod == 0 else 4
        apse = [(ac[0] + 2.4 * math.cos(a), ac[1] + 2.4 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, n_a)]
        G.prism(apse[::-1] if kit.area2(apse) < 0 else apse, 0.0, 5.0, 'kamen', top=True)
        G.lathe(ac, [(2.75, 4.95), (0.2, 6.6)], 'tasky', seg=seg, cap=False)
        if G.lod == 0:
            for ang in (200.0, 90.0, 270.0, 330.0):
                a = math.radians(ang)
                p = (c[0] + R * math.cos(a), c[1] + R * math.sin(a))
                t = (-math.sin(a), math.cos(a))
                with G.wall((p[0] - t[0] * 0.6, p[1] - t[1] * 0.6), (p[0] + t[0] * 0.6, p[1] + t[1] * 0.6), 0.0, inside=c):
                    kit.blind_window(G, 0.6, 4.2, 0.75, 1.7, 'round', mullions=0, m_frame='omitka_bila', m_glass='sklo')
            for ang in range(0, 360, 90):
                a = math.radians(ang + 45)
                p = (c[0] + 1.98 * math.cos(a), c[1] + 1.98 * math.sin(a))
                t = (-math.sin(a), math.cos(a))
                with G.wall((p[0] - t[0] * 0.5, p[1] - t[1] * 0.5), (p[0] + t[0] * 0.5, p[1] + t[1] * 0.5), 0.0, inside=c):
                    for s0 in (0.05, 0.55):
                        o2 = kit.arch_pts(0.38, 11.7, 'round', n=3, y0=10.4, s0=s0 + 0.2)
                        G.poly([(q[0], q[1], 0.05) for q in o2], 'cerna')
            pw = (c[0] - R - 0.05, c[1])
            with G.wall((pw[0], pw[1] + 1.3), (pw[0], pw[1] - 1.3), 0.0, inside=c):
                o = kit.window_outline(1.3, 0.5, 1.5, 2.9, 'round')
                G.poly([(p[0], p[1], 0.15) for p in o], 'drevo')
                oo = kit.shrink_sy(o, -0.45)
                kit._band(G, oo, o, 0.3, ('piskovec', 0.85), closed=False, side=True)
                kit.wall_box(G, 0.2, 2.4, 0.0, 0.5, 0.0, 0.6, 'kamen_tmavy')


def leopoldova(G, D, c, deg):
    """Leopoldova brána (po 1670): raně barokní pískovcová brána, rustikované pilastry, oblouk průjezdu, kladí,
    zalomený štít s erby, kamenné koule na nárožích a nástavec uprostřed. c, deg = střed a osa průčelí."""
    G.part('leopoldova_brana')
    y0 = float(D.sample(*c)) - 0.4
    m = ('piskovec', 0.84)
    with G.at(Frame.axis(c, deg, y0)):
        W, Dp, H = 9.4, 4.2, 8.3
        for sgn in (-1, 1):                     # obě průčelí (vnější a vnitřní)
            v = sgn * Dp / 2
            a, b = ((W / 2, v), (-W / 2, v)) if sgn < 0 else ((-W / 2, v), (W / 2, v))
            with G.wall(a, b, 0.0, inside=(0.0, 0.0)):
                o = kit.window_outline(W / 2, 0.0, 3.6, 5.3, 'round')
                G.wall_with_openings(W, 0.0, H, [o], m, sub=4.0)
                G.reveal(o, 0.0, -Dp / 2, ('piskovec', 0.7))
                if G.lod == 0:
                    oo = kit.shrink_sy(o, -0.55)
                    kit._band(G, oo, o, 0.25, ('piskovec', 0.92), closed=False, side=True)
                    for sp in (0.75, 2.05, W - 2.05, W - 0.75):        # rustikované pilastry (pásy kvádrů)
                        for k in range(7):
                            y = 0.3 + k * 0.95
                            kit.wall_box(G, sp - 0.5, sp + 0.5, y, y + 0.78, 0.0, 0.32 + 0.05 * (k % 2), ('piskovec', 0.88))
                    kit.wall_box(G, 0.0, W, 0.0, 0.35, 0.0, 0.45, ('piskovec', 0.76))
                    kit.wall_box(G, W / 2 - 0.4, W / 2 + 0.4, 4.9, 5.9, 0.0, 0.45, ('piskovec', 0.96))     # klenák
                    for sx, sy, rr in ((W / 2 - 1.6, H + 0.7, 0.45), (W / 2 + 1.6, H + 0.7, 0.45), (W / 2, H + 2.3, 0.55)):
                        G.poly([(sx + rr * math.cos(t), sy + rr * 1.25 * math.sin(t), 0.25)
                                for t in np.linspace(0, 2 * math.pi, 9)[:-1]], ('piskovec', 0.74))
                kit.wall_box(G, -0.3, W + 0.3, H - 0.9, H, 0.0, 0.55, ('piskovec', 0.96))        # kladí
                G.poly([(0.6, H, 0.1), (W - 0.6, H, 0.1), (W - 2.4, H + 1.2, 0.1), (W / 2 + 1.5, H + 1.2, 0.1),
                        (W / 2 + 1.5, H + 3.3, 0.1), (W / 2, H + 4.0, 0.1), (W / 2 - 1.5, H + 3.3, 0.1),
                        (W / 2 - 1.5, H + 1.2, 0.1), (2.4, H + 1.2, 0.1)], ('piskovec', 0.9))       # zalomený štít
        G.prism(rect(-W / 2 + 0.6, -Dp / 2 + 0.1, W / 2 - 0.6, Dp / 2 - 0.1), H, H + 1.2, ('piskovec', 0.8), top=True)
        G.prism(rect(-1.5, -Dp / 2 + 0.1, 1.5, Dp / 2 - 0.1), H + 1.2, H + 3.3, ('piskovec', 0.8), top=False)
        kit.roof_gable(G, -Dp / 2 + 0.1, Dp / 2 - 0.1, -1.5, 1.5, H + 3.3, H + 4.0, m=('piskovec', 0.72), overhang=0.12)
        for sx in (-W / 2 + 0.7, W / 2 - 0.7, 0.0):          # koule a nástavec
            yb = H + (4.0 if sx == 0 else 0.0)
            G.box((sx, yb, 0.0), (0.6, 0.5, 0.6), ('piskovec', 0.9))
            G.sphere((sx, yb + 0.85, 0.0), 0.42 if sx else 0.5, ('piskovec', 0.92), seg=8 if G.lod == 0 else 5,
                     rings=4 if G.lod == 0 else 2)
        for sgn in (-1, 1):                              # navazující zídky
            u0, u1 = sorted((sgn * W / 2, sgn * (W / 2 + 4.5)))
            G.prism(rect(u0, -0.8, u1, 0.8), 0.0, 3.2, 'cihla_hradby', top=True)


def taborska(G, D, ring):
    """Táborská brána (1655): vnější brána, spodní průjezd s pískovcovým obloukem, patro s pilastry a nikami
    v krémové omítce, nástavce nad římsou, malá valbová střecha z tašek; cihlové zdi po stranách."""
    G.part('taborska_brana')
    c, deg, lu, lv = KV.min_rect(ring)
    y0 = float(np.min(D.sample([p[0] for p in ring], [p[1] for p in ring]))) - 0.5
    with G.at(Frame.axis(c, deg + 90.0, y0)):
        W, Dp = 10.4, 9.0
        H1, H2 = 6.6, 11.0
        for sgn in (-1, 1):
            v = sgn * Dp / 2
            a, b = ((W / 2, v), (-W / 2, v)) if sgn < 0 else ((-W / 2, v), (W / 2, v))
            with G.wall(a, b, 0.0, inside=(0.0, 0.0)):
                o = kit.window_outline(W / 2, 0.0, 3.8, 5.0, 'round')
                G.wall_with_openings(W, 0.0, H1, [o], 'omitka_bila', sub=4.0)
                G.reveal(o, 0.0, -Dp / 2, ('kamen', 0.75))
                if G.lod == 0:
                    kit.wall_box(G, W / 2 - 2.9, W / 2 - 1.9, 0.0, 5.4, 0.0, 0.18, ('kamen', 0.95), bottom=False)
                    kit.wall_box(G, W / 2 + 1.9, W / 2 + 2.9, 0.0, 5.4, 0.0, 0.18, ('kamen', 0.95), bottom=False)
                    oo = kit.shrink_sy(o, -0.9)
                    kit._band(G, oo, o, 0.2, ('kamen', 0.92), closed=False, side=True)
                    kit.wall_box(G, 0.0, W, H1 - 0.45, H1, 0.0, 0.4, 'stuk')
                G.quad((0, H1, 0), (W, H1, 0), (W, H2, 0), (0, H2, 0), 'omitka_bila', 4.0)
                if G.lod == 0:
                    kit.pilasters(G, [0.4, 2.6, 4.1, 6.3, 7.8, W - 0.4], H1, H2 - 0.6, w=0.5, d=0.2, m='stuk')
                    for sx, sw in ((1.5, 0.8), (3.35, 0.9), (W / 2, 1.4), (7.05, 0.9), (8.9, 0.8)):
                        o2 = kit.window_outline(sx, H1 + 1.2, sw, 1.5, 'round')
                        G.poly([(p[0], p[1], 0.03) for p in o2], 'cerna' if sw < 1.2 else 'omitka_seda')
                    kit.wall_box(G, -0.1, W + 0.1, H2 - 0.6, H2 - 0.2, 0.0, 0.35, 'stuk')
                    for k in range(6):                # nástavce nad římsou
                        sx = 0.5 + k * (W - 1.0) / 5
                        kit.wall_box(G, sx - 0.45, sx + 0.45, H2 - 0.2, H2 + 1.4, -0.9, 0.0, 'omitka_bila', bottom=False)
                        kit.wall_box(G, sx - 0.55, sx + 0.55, H2 + 1.4, H2 + 1.6, -1.0, 0.1, 'bridlice_svetla', bottom=False)
        for sgn in (-1, 1):
            u = sgn * W / 2
            a, b = ((u, -Dp / 2), (u, Dp / 2)) if sgn > 0 else ((u, Dp / 2), (u, -Dp / 2))
            with G.wall(a, b, 0.0, inside=(0.0, 0.0)):
                G.quad((0, 0, 0), (Dp, 0, 0), (Dp, H2, 0), (0, H2, 0), 'omitka_bila', 4.0)
        G.prism(rect(-W / 2 + 0.9, -Dp / 2 + 0.9, W / 2 - 0.9, Dp / 2 - 0.9), H2 - 0.2, H2 + 0.6, 'omitka_seda', top=False)
        kit.roof_gable(G, -W / 2 + 1.0, W / 2 - 1.0, -Dp / 2 + 1.0, Dp / 2 - 1.0, H2 + 0.6, H2 + 3.3, m='tasky',
                       overhang=0.3, courses=6, hip0=2.0, hip1=2.0, step=0.04)
        for sgn in (-1, 1):                     # cihlové zdi s průchodem po stranách
            u0, u1 = sorted((sgn * W / 2, sgn * (W / 2 + 9.0)))
            G.prism(rect(u0, -Dp / 2, u1, -Dp / 2 + 3.0), 0.0, 6.0, 'cihla_hradby', top=True)
            if G.lod == 0 and sgn < 0:
                with G.wall((u0 + 6.2, -Dp / 2), (u0 + 2.2, -Dp / 2), 0.0, inside=(u0 + 4.0, 0.0)):
                    G.poly([(0.6, 0.0, 0.04), (3.4, 0.0, 0.04), (3.4, 3.0, 0.04), (0.6, 3.0, 0.04)], 'cerna')
    return c


def spicka(G, D, ring):
    """Zbytky gotické brány Špička (14. stol.): dva pilíře lomového kamene a fragment zdi."""
    G.part('spicka')
    c, deg, lu, lv = KV.min_rect(ring)
    y0 = float(D.sample(*c)) - 0.8
    with G.at(Frame.axis(c, deg, y0)):
        for sgn, hh in ((-1, 6.4), (1, 5.1)):
            G.prism(rect(sgn * 3.0 - 1.4, -lv / 2 + 1.0, sgn * 3.0 + 1.4, lv / 2 - 1.0), 0.0, hh, ('kamen_lazen', 0.85), top=True)
            if G.lod == 0:
                G.prism(rect(sgn * 3.0 - 1.1, -lv / 2 + 1.3, sgn * 3.0 + 0.9, lv / 2 - 1.6), hh, hh + 1.0,
                        ('kamen_lazen', 0.8), top=True)
        G.prism(rect(-lu / 2, lv / 2 - 1.6, -4.4, lv / 2 - 0.2), 0.0, 3.2, ('kamen_lazen', 0.8), top=True)


def cihelna(G, D, c, ang):
    """Cihelná (Chotkova) brána (1841): klasicistní portál z červenohnědého pískovce s pilastry, kladím a atikou
    ve vysoké cihlové hradbě; za ní zatravněná hmota kasemat. c = střed paty vnějšího líce, ang = osa líce."""
    G.part('cihelna_brana')
    y0 = float(D.sample(c[0], c[1])) - 0.5
    m = 'piskovec_cerveny'
    with G.at(Frame.axis(c, ang, y0)):
        W = 9.0
        with G.wall((-W / 2, 0.45), (W / 2, 0.45), 0.0, inside=(0.0, 5.0)):
            o = kit.window_outline(W / 2, 0.0, 3.0, 5.0, 'round')
            G.wall_with_openings(W, 0.0, 9.4, [o], m, sub=4.0)
            G.reveal(o, 0.0, -8.0, 'cihla_hradby_tmava')
            G.poly([(p[0], p[1], -8.0) for p in o], 'cerna')
            if G.lod == 0:
                kit.pilasters(G, [0.7, 2.2, W - 2.2, W - 0.7], 0.0, 7.0, w=0.75, d=0.35, m=('piskovec_cerveny', 1.05))
                kit.wall_box(G, -0.25, W + 0.25, 7.0, 7.9, 0.0, 0.65, ('piskovec_cerveny', 1.08))
                kit.wall_box(G, 0.6, W - 0.6, 7.9, 9.4, 0.0, 0.4, ('piskovec_cerveny', 0.95))
                oo = kit.shrink_sy(o, -0.4)
                kit._band(G, oo, o, 0.2, ('piskovec_cerveny', 1.1), closed=False, side=True)


def dekanstvi(G, D, ring):
    """Nové děkanství (1874–1877): třípatrová budova s valbovou břidlicovou střechou, světlá omítka, šambrány."""
    G.part('nove_dekanstvi')
    y0 = float(np.min(D.sample([p[0] for p in ring], [p[1] for p in ring]))) - 0.4
    kit.house_block(G, ring, y0, y0 + 11.0, y0 + 16.4, m_wall='omitka_zluta', m_roof='bridlice', floors=3,
                    cornice_m='stuk', m_trim='stuk', spacing=3.4)
