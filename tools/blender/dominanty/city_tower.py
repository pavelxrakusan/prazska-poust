"""City Tower (Pankrác, Hvězdova, 109 m): štíhlá kancelářská deska s pásovými okny po 27 patrech, odsazené přízemí na
sloupech, technické patro s žaluziemi a stožárem; severně nižší křídlo (23 m). Půdorysy z RÚIAN (IPR/ČÚZK)."""
import math

import numpy as np

import kit
import kit_g4 as g4
from kit import Frame, ngon, rect, ring_pos

SOURCE = 'vlastní model; půdorysy a výšky z IPR Praha / RÚIAN (CC BY 4.0)'
BUDGET = 20000
VIEWS = {
    'jz': dict(target=(0, 55, -2), az=225, el=14, dist=330, lens=50),
    'bok': dict(target=(0, 55, -2), az=135, el=10, dist=330, lens=50),
    'vrchol': dict(target=(0, 100, -2), az=215, el=18, dist=120, lens=50),
    'podium': dict(target=(0, 18, -50), az=210, el=14, dist=130, lens=50),
}
# pohledy podle fotek (věž: dlouhá osa sever–jih, široké fasády na východ a západ, nižší křídlo na severu)
REFS = {'00_front': dict(target=(5, 55, 2), az=265, el=-6.8, dist=170, lens=46),
        '01_side': dict(target=(5, 55, 2), az=292, el=-22, dist=145, lens=24),
        '02_aerial': dict(target=(5, 60, 2), az=330, el=2.5, dist=2500, lens=200)}
# fotka 03 (Pankrácká pláň) ukazuje V Tower, ne City Tower: ze srovnání vyřazena


def build(G, ctx):
    lo = G.lod == 0
    d = ctx['data']
    rt = {r['kod']: r for r in d['ruian']}
    tower = kit.simplify_ring([tuple(p) for p in rt[26862140]['rings'][0]], 0.3)
    wing = kit.simplify_ring([tuple(p) for p in rt[24891762]['rings'][0]], 0.4)
    # --- nižší křídlo
    G.part('kridlo')
    g4.curtain_tower(G, wing, 0.0, 23.4, 3.9, 'beton', 'sklo_modre', 0.6, mull=3.0 if lo else None, floor_m='beton_tmavy', m_lod1='plech', m_spandrel='omitka_seda', sills=True, sub_mull=1.5)
    G.prism(kit.offset_ring(wing, -0.4) or wing, 23.4, 24.2, 'beton_tmavy', mtop='plech')
    # --- věž
    G.part('vez_podnoz')
    inner = kit.offset_ring(tower, 1.3) or tower
    G.prism(inner, 0.0, 7.0, 'sklo_modre', top=False)
    if lo:
        g4.mullions(G, inner, 0.0, 7.0, 2.4, 'ocel_svetla')
        # sloupy před odsazeným přízemím
        for (p, q, n) in g4.out_edges(tower):
            L = float(np.hypot(*(q - p)))
            k = max(1, int(L / 8.0))
            t = (q - p) / L
            for j in range(k + 1):
                c = p + t * L * j / k
                G.prism(rect(c[0] - 0.45, c[1] - 0.45, c[0] + 0.45, c[1] + 0.45), 0.0, 7.0, 'beton', top=False)
    G.prism(tower, 6.6, 7.4, 'beton_tmavy', top=False)
    G.part('vez')
    nfl = g4.curtain_tower(G, tower, 7.4, 99.2, 3.4, 'beton_tmavy', 'sklo', 0.9, mull=1.35 if lo else None, mull_m=('ocel_svetla', 1.15),
                           mull_w=0.09, mull_off=0.1, floor_m='ocel_svetla', m_lod1='beton_tmavy', m_spandrel='sklo_modre', sills=False, sub_mull=None)
    if lo:
        # hustý bílý rastr: mezipříčle v polovině patra (fotka 00)
        y = 7.4 + 1.7
        while y < 99.0:
            g4.band(G, tower, y - 0.05, y + 0.05, ('ocel_svetla', 1.1), off=0.11)
            y += 3.4
    # pás schodišťového jádra uprostřed užších stěn (fotky 00, 01): plný světlý pilíř přes celou výšku
    G.part('vez_jadro')
    for (p, q, n) in g4.out_edges(tower):
        L = float(np.hypot(*(q - p)))
        if L < 20.0 or L > 40.0:
            continue
        m_ = (p + q) / 2
        t = (q - p) / L
        a0, b0 = m_ - t * 1.6, m_ + t * 1.6
        box = [tuple(a0 - n * 0.2), tuple(b0 - n * 0.2), tuple(b0 + n * 0.45), tuple(a0 + n * 0.45)]
        if kit.area2(box) < 0:
            box = box[::-1]
        G.prism(box, 0.0, 110.0, ('beton', 1.12), mtop='beton')
    # technické patro
    G.part('vez_vrchol')
    G.prism(tower, 99.2, 108.2, 'sklo_modre', mtop='beton_tmavy', top=True)
    if lo:
        for k in range(3):
            g4.band(G, tower, 100.2 + k * 2.6, 101.4 + k * 2.6, 'plech', off=0.08)
    top2 = kit.offset_ring(tower, 4.0)
    if top2:
        G.prism(top2, 108.2, 112.0, 'plech', mtop='ocel')
        G.prism(kit.offset_ring(top2, 3.0) or top2, 112.0, 113.4, 'ocel', mtop='ocel_svetla')
    c = np.mean(np.array(tower), axis=0)
    G.rod((c[0], 108.2, c[1]), (c[0], 116.6, c[1]), 0.2, 'ocel_svetla', seg=6)
    if lo:
        G.rod((c[0], 112.0, c[1]), (c[0] + 3.0, 111.0, c[1] - 2.0), 0.1, 'ocel')
        G.sphere((c[0], 116.9, c[1]), 0.3, 'zluta_znacka', seg=6, rings=3)
