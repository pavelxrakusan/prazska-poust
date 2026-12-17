"""Geometrie půdorysů budov: zjednodušení (Douglas-Peucker), plocha, těžiště, minimální orientovaný obdélník."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402,F401  (přidá .cache/pylib do sys.path)
import numpy as np  # noqa: E402
from scipy.spatial import ConvexHull  # noqa: E402


def signed_area(r):
    """Plocha s znaménkem (vzorec tkaniček) prstence N x 2 (bez opakovaného posledního bodu)."""
    x = r[:, 0]
    y = r[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def centroid(r):
    """Těžiště prstence (plošné); u degenerovaného průměr vrcholů."""
    x = r[:, 0]
    y = r[:, 1]
    x1 = np.roll(x, -1)
    y1 = np.roll(y, -1)
    cr = x * y1 - x1 * y
    a = cr.sum() / 2
    if abs(a) < 1e-9:
        return float(x.mean()), float(y.mean())
    return float(((x + x1) * cr).sum() / (6 * a)), float(((y + y1) * cr).sum() / (6 * a))


def _dp(pts, i0, i1, eps, keep):
    stack = [(i0, i1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        p = pts[a]
        q = pts[b]
        d = q - p
        seg = pts[a + 1:b] - p
        ln = float(np.hypot(*d))
        if ln < 1e-12:
            dist = np.hypot(seg[:, 0], seg[:, 1])
        else:
            dist = np.abs(seg[:, 0] * d[1] - seg[:, 1] * d[0]) / ln
        k = int(np.argmax(dist))
        if dist[k] > eps:
            m = a + 1 + k
            keep[m] = True
            stack.append((a, m))
            stack.append((m, b))


def simplify_ring(r, eps):
    """Douglas-Peucker uzavřeného prstence (N x 2, bez opakovaného posledního bodu). Vždy aspoň 3 vrcholy."""
    n = len(r)
    if n <= 3:
        return r
    # rozdělení prstence v bodě 0 a v nejvzdálenějším bodě od něj
    d0 = np.hypot(r[:, 0] - r[0, 0], r[:, 1] - r[0, 1])
    m = int(np.argmax(d0))
    pts = np.vstack([r, r[:1]])
    keep = np.zeros(n + 1, dtype=bool)
    keep[0] = keep[m] = keep[n] = True
    _dp(pts, 0, m, eps, keep)
    _dp(pts, m, n, eps, keep)
    out = pts[:n][keep[:n]]
    if len(out) < 3:
        # příliš zjednodušeno: ponechej tři nejvýznamnější body
        idx = np.argsort(-d0)[:3]
        out = r[np.sort(idx)]
    return out


def min_area_rect(r):
    """Minimální obdélník orientovaný podél hrany konvexní obálky.
    Vrací (cx, cz, ux, uz, a, b): střed, jednotkový vektor DELŠÍ osy u, poloviční délky podél u (a >= b) a kolmo."""
    pts = np.unique(np.round(r, 4), axis=0)
    if len(pts) < 3:
        c = pts.mean(axis=0)
        return float(c[0]), float(c[1]), 1.0, 0.0, 0.05, 0.05
    try:
        hull = pts[ConvexHull(pts).vertices]
    except Exception:
        c = pts.mean(axis=0)
        return float(c[0]), float(c[1]), 1.0, 0.0, 0.05, 0.05
    e = np.roll(hull, -1, axis=0) - hull
    ang = np.arctan2(e[:, 1], e[:, 0])
    best = None
    for t in np.unique(np.round(np.mod(ang, np.pi / 2), 6)):
        c, s = np.cos(t), np.sin(t)
        u = hull @ np.array([c, s])
        v = hull @ np.array([-s, c])
        area = (u.max() - u.min()) * (v.max() - v.min())
        if best is None or area < best[0] - 1e-9:
            best = (area, t, u.min(), u.max(), v.min(), v.max())
    _, t, u0, u1, v0, v1 = best
    c, s = np.cos(t), np.sin(t)
    a, b = (u1 - u0) / 2, (v1 - v0) / 2
    ux, uz = c, s
    if b > a:
        a, b = b, a
        ux, uz = -s, c
    cx = (u0 + u1) / 2 * c - (v0 + v1) / 2 * s
    cz = (u0 + u1) / 2 * s + (v0 + v1) / 2 * c
    return float(cx), float(cz), float(ux), float(uz), float(a), float(b)
