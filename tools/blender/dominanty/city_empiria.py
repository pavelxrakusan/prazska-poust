"""City Empiria (Pankrác, 104 m): věž se zkosenými rohy, bílá svislá žebra přes skleněné pásy, vrchol s věncem nosníků;
tři nižší křídla (12 a 25 m, oblé jižní křídlo se zelenou střechou). Půdorysy z RÚIAN (IPR/ČÚZK)."""
import math

import numpy as np

import kit
import kit_g4 as g4
from kit import Frame, ngon, rect

SOURCE = 'vlastní model; půdorysy a výšky z IPR Praha / RÚIAN (CC BY 4.0)'
BUDGET = 25000
VIEWS = {
    'jz': dict(target=(0, 50, 30), az=215, el=12, dist=340, lens=50),
    'jv': dict(target=(0, 50, 30), az=140, el=14, dist=340, lens=50),
    'vrchol': dict(target=(2, 98, -3), az=215, el=18, dist=110, lens=50),
    'podium': dict(target=(2, 15, 65), az=200, el=15, dist=170, lens=50),
}
# pohledy podle fotek: 00 z ulice Na Pankráci (Arkády vpravo, na jihu), 01 od Kongresového centra (SZ), 02 z dálky
REFS = {'00_front': dict(target=(0, 50, 0), az=290, el=-12.7, dist=220, lens=28),
        '01_side': dict(target=(0, 45, 20), az=205, el=-10.7, dist=230, lens=32),
        '02_aerial': dict(target=(0, 55, 0), az=300, el=2, dist=2500, lens=200),
        '03_side': dict(target=(0, 50, 0), az=160, el=-9, dist=300, lens=24)}


def build(G, ctx):
    lo = G.lod == 0
    d = ctx['data']
    rt = {r['kod']: r for r in d['ruian']}
    tower = kit.simplify_ring([tuple(p) for p in rt[25458167]['rings'][0]], 0.45)
    blk = kit.simplify_ring([tuple(p) for p in rt[27068099]['rings'][0]], 0.4)
    arc = kit.simplify_ring([tuple(p) for p in rt[93981571]['rings'][0]], 0.5)
    # --- podium: dvě křídla
    G.part('kridlo_stred')
    g4.curtain_tower(G, blk, 0.0, 12.3, 4.1, 'omitka_bila', 'sklo', 0.55, mull=3.0 if lo else None, floor_m='stuk', m_lod1='kamen_svetly', m_spandrel='omitka_bila', sills='stuk', sub_mull=1.5)
    G.prism(kit.offset_ring(blk, -0.3) or blk, 12.3, 12.9, 'stuk', mtop='beton')
    G.part('kridlo_jih')
    g4.curtain_tower(G, arc, 0.0, 25.4, 4.2, 'omitka_bila', 'sklo', 0.52, mull=3.0 if lo else None, floor_m='stuk', m_lod1='kamen_svetly', m_spandrel='omitka_bila', sills='stuk', sub_mull=1.5)
    G.prism(kit.offset_ring(arc, -0.4) or arc, 25.4, 26.2, 'stuk', mtop='beton')
    inn = kit.offset_ring(arc, 3.0) or rect(-36.0, 50.0, 38.0, 92.0)      # zubatý obrys RÚIAN se nedá odsadit
    if inn:
        G.prism(inn, 26.2, 28.2, 'plech', mtop='beton')
        if lo:
            g4.band(G, inn, 26.8, 27.8, 'sklo_modre', off=0.07)
            # ocelová příhradová střecha nad křídlem (fotka 01): sloupky, horní pás a diagonály k vrcholu
            R = kit.ring_pos(rect(-26.0, 57.0, 28.0, 85.0))
            cc = np.mean(np.array(R), axis=0)
            for i in range(len(R)):
                a_, b_ = np.array(R[i]), np.array(R[(i + 1) % len(R)])
                G.rod((a_[0], 28.2, a_[1]), (a_[0], 31.5, a_[1]), 0.15, 'ocel_svetla', seg=3)
                G.rod((a_[0], 31.5, a_[1]), (b_[0], 31.5, b_[1]), 0.15, 'ocel_svetla', seg=3)
                if i % 3 == 0:
                    G.rod((a_[0], 31.5, a_[1]), (cc[0], 34.5, cc[1]), 0.12, 'ocel_svetla', seg=3)
    # --- věž
    G.part('vez_podnoz')
    ins = kit.offset_ring(tower, 1.5) or tower
    G.prism(ins, 0.0, 8.0, 'sklo_modre', top=False)
    if lo:
        g4.mullions(G, ins, 0.0, 8.0, 2.4, 'ocel_svetla')
        for i, (p, q, n) in enumerate(g4.out_edges(tower)):
            L = float(np.hypot(*(q - p)))
            if L < 3:
                continue
            k = max(1, int(L / 6.0))
            t = (q - p) / L
            for j in range(k + 1):
                c = p + t * L * j / k
                G.prism(rect(c[0] - 0.4, c[1] - 0.4, c[0] + 0.4, c[1] + 0.4), 0.0, 8.0, 'stuk', top=False)
    G.prism(tower, 7.6, 8.4, 'stuk', top=False)
    # věž: prosklený osmiboký trup (jih) + plné bílé jádro schodišť na severu, které přečnívá střechu (fotka 01)
    glass = tower
    cores = [g4.clip_rect(tower, 15.0, 5.0, 60, 60), g4.clip_rect(tower, -60, 5.0, -11.2, 60)]
    G.part('vez')
    g4.curtain_tower(G, glass, 8.4, 98.6, 3.6, 'ocel_svetla', ('sklo_modre', 0.8), 0.86, mull=1.35 if lo else None,
                     mull_m=('ocel_svetla', 1.1), mull_w=0.1, mull_off=0.1, floor_m=('ocel_svetla', 1.15), m_lod1='ocel_svetla',
                     m_spandrel=('sklo_modre', 0.7), sills=False, sub_mull=None)
    G.part('vez_jadro')
    for core in cores:
      core = kit.offset_ring(core, -0.2) or core
      G.prism(core, 0.0, 106.0, ('omitka_bila', 1.02), mtop='beton')
      if lo:
        for (p, q, n) in g4.out_edges(core):         # úzké svislé pásy oken schodiště
            L = float(np.hypot(*(q - p)))
            if L < 4:
                continue
            m_ = (p + q) / 2
            t = (q - p) / L
            a0, b0 = m_ - t * 0.5, m_ + t * 0.5
            G.poly_away([(a0[0] + n[0] * 0.06, 9.0, a0[1] + n[1] * 0.06), (b0[0] + n[0] * 0.06, 9.0, b0[1] + n[1] * 0.06),
                         (b0[0] + n[0] * 0.06, 104.0, b0[1] + n[1] * 0.06), (a0[0] + n[0] * 0.06, 104.0, a0[1] + n[1] * 0.06)],
                        ('sklo', 0.8), (m_[0] - n[0], 50, m_[1] - n[1]))
    # nárožní pilastry na zkosených rozích (fotka 00)
    G.part('vez_pilastry')
    for q in kit.ring_pos(glass):
        if q[1] > 7.0:
            continue
        G.prism(ngon(tuple(q), 0.55, 4, 45), 8.4, 102.2, ('ocel_svetla', 0.85), top=True)
    G.part('vez_vrchol')
    G.prism(glass, 98.6, 101.6, ('sklo', 1.15), mtop='beton')
    if lo:
        g4.mullions(G, glass, 98.6, 101.6, 1.35, 'ocel_svetla', w=0.1, off=0.08)
        g4.band(G, glass, 101.2, 101.6, 'ocel_svetla', off=0.1)
        # koruna: otevřený ocelový rám nad atikou (sloupky, dva prstence, diagonály)
        R = kit.ring_pos(kit.offset_ring(glass, 0.6) or glass)
        for i in range(len(R)):
            a_, b_ = np.array(R[i]), np.array(R[(i + 1) % len(R)])
            L = float(np.hypot(*(b_ - a_)))
            k = max(1, int(L / 3.0))
            for j in range(k):
                c0 = a_ + (b_ - a_) * j / k
                c1 = a_ + (b_ - a_) * (j + 1) / k
                G.rod((c0[0], 101.6, c0[1]), (c0[0], 105.4, c0[1]), 0.09, 'ocel_svetla', seg=3)
                G.rod((c0[0], 101.6, c0[1]), (c1[0], 105.4, c1[1]), 0.05, 'ocel_svetla', seg=3)
            for yy in (103.5, 105.4):
                G.rod((a_[0], yy, a_[1]), (b_[0], yy, b_[1]), 0.08, 'ocel_svetla', seg=3)
    # příhradový stožár antén uprostřed
    G.part('vez_anteny')
    c = np.mean(np.array(kit.ring_pos(glass)), axis=0)
    cx, cz = float(c[0]), float(c[1])
    corners = [(cx - 0.9, cz - 0.9), (cx + 0.9, cz - 0.9), (cx + 0.9, cz + 0.9), (cx - 0.9, cz + 0.9)]
    for (x, z) in corners:
        G.rod((x, 101.6, z), (cx + (x - cx) * 0.5, 113.0, cz + (z - cz) * 0.5), 0.1, 'ocel_svetla', seg=3)
    if lo:
        for k in range(6):
            y = 102.5 + k * 1.8
            f = 1.0 - (y - 101.6) / 11.4 * 0.5
            pts = [(cx + (x - cx) * f, cz + (z - cz) * f) for x, z in corners]
            for i in range(4):
                (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % 4]
                G.rod((x0, y, z0), (x1, y, z1), 0.05, 'ocel', seg=3)
            G.box((cx + 0.6, y + 0.6, cz), (0.3, 1.2, 0.5), 'ocel_svetla')
    G.rod((cx, 113.0, cz), (cx, 119.0, cz), 0.07, 'ocel_svetla', seg=3)
