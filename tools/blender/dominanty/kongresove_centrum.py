"""Kongresové centrum Praha (Pankrác, 1981), přepracováno podle fotek 01 a 02: ustupující tmavě prosklené přízemí pod
bílou markýzou, nad ním bílé (krémové) obkladové pásy střídané tmavými bronzovými pásovými okny, dvě ustupující patra se
šikmými bílými parapety, hlavní sál jako bílý hranol s vysokou plnou atikou (40 m) a nárožní věže schodišť s žebrovaným
obkladem. Půdorys z RÚIAN (IPR/ČÚZK, CC BY 4.0), výšky pásů odměřené z fotky 01."""
import math

import numpy as np

import kit
import kit_g4 as g4
from kit import Frame, ngon, rect

SOURCE = 'vlastní model; půdorys a výšky z IPR Praha / RÚIAN (CC BY 4.0)'
BUDGET = 30000
VIEWS = {
    'jz': dict(target=(5, 15, 0), az=215, el=18, dist=330, lens=50),
    'jv': dict(target=(5, 15, 0), az=130, el=18, dist=330, lens=50),
    'shora': dict(target=(5, 15, 0), az=200, el=55, dist=380, lens=50),
    'detail': dict(target=(40, 20, -50), az=200, el=12, dist=140, lens=50),
}
# pohledy podle fotek: 00 z Nuselského mostu (SZ, ve výšce mostovky), 01 z magistrály 5. května (západ), 02 sever od západu
REFS = {'00_aerial': dict(target=(5, 15, 0), az=330, el=4.8, dist=300, lens=35),
        '01_front': dict(target=(-40, 15, 10), az=252, el=-6.5, dist=118, lens=22),
        '02_side': dict(target=(5, 15, 0), az=300, el=-3.8, dist=200, lens=30),
        '03_detail': VIEWS['detail']}


WHITE = ('kamen_svetly', 1.05)
GLASS = ('sklo', 0.5)


def ribbon(G, ring, y0, y1, lo, pitch=1.6):
    """Tmavé pásové okno: zapuštěné sklo s tenkými sloupky."""
    if not lo:
        return
    g4.band(G, ring, y0, y1, GLASS, off=0.05)
    g4.mullions(G, ring, y0, y1, pitch, ('ocel', 0.8), w=0.08, off=0.08)


def step_level(G, name, ring, y0, y1, win, cant=1.2):
    """Ustupující patro: bílá stěna s pásovým oknem a šikmým parapetem nahoře."""
    lo = G.lod == 0
    G.part(name)
    G.prism(ring, y0, y1 - 1.6, WHITE, top=False)
    ribbon(G, ring, *win, lo)
    top = kit.offset_ring(ring, cant) or ring
    G.frustum(ring, y1 - 1.6, top, y1, WHITE, mtop=('beton', 0.9))
    return top


def build(G, ctx):
    lo = G.lod == 0
    d = ctx['data']
    R = [tuple(p) for p in d['ruian'][0]['rings'][0]]
    R = kit.simplify_ring(R, 0.6)
    # --- ustupující prosklené přízemí a markýza
    G.part('sokl')
    ins = kit.offset_ring(R, 1.6) or R
    G.prism(ins, 0.0, 4.6, GLASS, top=False)
    if lo:
        g4.mullions(G, ins, 0.0, 4.6, 2.4, ('ocel', 0.8), w=0.12, off=0.08)
        for (p, q, n) in g4.out_edges(R):          # sloupy pod markýzou
            L = float(np.hypot(*(q - p)))
            k = max(1, int(L / 9.0))
            t = (q - p) / L
            for j in range(k + 1):
                c = p + t * L * j / k - n * 0.8
                G.prism(rect(c[0] - 0.35, c[1] - 0.35, c[0] + 0.35, c[1] + 0.35), 0.0, 4.6, WHITE, top=False)
    G.prism(R, 4.6, 5.3, WHITE, bottom=True, top=False)
    # --- hlavní korpus: bílé pásy a dvě pásová okna (fotka 01)
    G.part('korpus')
    G.prism(R, 5.3, 21.0, WHITE, mtop=('beton', 0.9))
    ribbon(G, R, 7.6, 11.0, lo)
    ribbon(G, R, 13.2, 16.6, lo)
    if lo:
        g4.band(G, R, 20.4, 21.0, ('beton', 0.95), off=0.12)
    # --- ustupující patra
    R2 = g4.clip_rect(R, -62.0, -80.0, 120.0, 80.0)
    r2 = kit.offset_ring(R2, 4.0) or R2
    step_level(G, 'patro2', r2, 21.0, 27.0, (22.0, 24.6))
    R3 = g4.clip_rect(R, -40.0, -52.0, 90.0, 46.0)
    r3 = kit.offset_ring(R3, 8.0) or R3
    step_level(G, 'patro3', r3, 27.0, 33.0, (28.0, 30.6))
    # --- hlavní sál: bílý hranol s vysokou plnou atikou
    G.part('hlavni_sal')
    hall = rect(10.0, -46.0, 75.0, 26.0)
    G.prism(hall, 33.0, 40.4, WHITE, mtop=('beton', 0.85))
    if lo:
        ribbon(G, hall, 33.4, 35.2, lo, pitch=2.0)
        g4.band(G, hall, 39.8, 40.4, ('beton', 0.9), off=0.1)
        for i in range(6):       # technika na střeše sálu
            G.box((20 + i * 9.5, 40.4, -20 + (i % 2) * 24), (6.0, 1.8, 6.0), 'plech')
    # --- nárožní věže schodišť s žebrovaným obkladem (fotky 01, 02)
    G.part('narozni_veze')
    xs = [p[0] for p in R]
    zs = [p[1] for p in R]
    for cx, cz in ((max(xs), min(zs)), (max(xs), max(zs)), (min(xs), min(zs)), (min(xs), max(zs))):
        q = min(R, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cz) ** 2)
        sx = -1 if cx > 0 else 1
        sz = -1 if cz > 0 else 1
        x0, z0 = q[0] + sx * 1.0, q[1] + sz * 1.0
        box = rect(min(x0, x0 + sx * 9.0), min(z0, z0 + sz * 9.0), max(x0, x0 + sx * 9.0), max(z0, z0 + sz * 9.0))
        G.prism(box, 0.0, 27.5, ('kamen_svetly', 0.95), mtop=('beton', 0.85))
        if lo:
            g4.mullions(G, box, 0.5, 27.5, 0.6, ('kamen_svetly', 0.8), w=0.12, off=0.06)
