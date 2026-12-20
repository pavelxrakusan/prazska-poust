"""Strategická mapa: podíl plochy sektoru v záplavových územích IPR (q5, q20, q100, rozliv 2013) -> pole `fl`.

Rastr po 25 m (stejná mřížka štítků jako strategy_lib.Sectors), polygon po polygonu even-odd (díry), sjednocení po vrstvě.
Licence CC BY 4.0, „data base © IPR Praha“."""
import glob
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.build import osm_vec as V  # noqa: E402
from pipeline.build import strategy_lib as L  # noqa: E402
import numpy as np  # noqa: E402

LAYERS = (('q5', 'q5'), ('q20', 'q20'), ('q100', 'q100'), ('r13', 'rozliv2013'))


def fill(mask, S, rings):
    """Even-odd výplň polygonu (vnější kruh + díry, světové m) do mask (nz,nx) na mřížce S."""
    ed = []
    for p in rings:
        q = np.roll(p, -1, axis=0)
        ed.append(np.hstack([p, q]))
    e = np.vstack(ed)
    x0, z0, x1, z1 = e[:, 0], e[:, 1], e[:, 2], e[:, 3]
    j0 = max(0, int((min(z0.min(), z1.min()) - S.gz0) / L.CELL) - 1)
    j1 = min(S.nz - 1, int((max(z0.max(), z1.max()) - S.gz0) / L.CELL) + 1)
    for j in range(j0, j1 + 1):
        zr = S.gz0 + (j + 0.5) * L.CELL
        m = (z0 <= zr) != (z1 <= zr)
        if not m.any():
            continue
        xs = np.sort(x0[m] + (zr - z0[m]) * (x1[m] - x0[m]) / (z1[m] - z0[m]))
        for a, b in zip(xs[0::2], xs[1::2]):
            ia = max(0, int(math.ceil((a - S.gx0) / L.CELL - 0.5)))
            ib = min(S.nx, int(math.ceil((b - S.gx0) / L.CELL - 0.5)))
            if ib > ia:
                mask[j, ia:ib] = True


def shares(S):
    """-> {index sektoru: {q5,q20,q100,r13}} podíl plochy sektoru (0–1, 3 desetinná místa)."""
    masks = {k: np.zeros((S.nz, S.nx), dtype=bool) for k, _ in LAYERS}
    for f in sorted(glob.glob(os.path.join(L.DATA, 'flood', 'L1', '*.pvt'))):
        t = V.decode_tile(open(f, 'rb').read())
        for key, layer in LAYERS:
            for _f, rings, _L in L.layer_rings(t, layer):
                fill(masks[key], S, rings)
    n = len(S.items)
    tot = np.bincount(S.grid[S.grid >= 0].ravel(), minlength=n).astype(np.float64)
    out = [dict() for _ in range(n)]
    for key, _ in LAYERS:
        cnt = np.bincount(S.grid[(S.grid >= 0) & masks[key]].ravel(), minlength=n)
        for i in range(n):
            out[i][key] = round(float(cnt[i] / tot[i]) if tot[i] else 0.0, 3)
    return out
