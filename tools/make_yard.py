#!/usr/bin/env python3
"""Generátor drobných prvků dvorů a hal (assets/models/yard): kontejner, popelnice, palety s bednami, sudy, lavička.
Vlastní jednoduchá geometrie (kvádry a válce) bez textur, barvy ve vrcholech (lineární COLOR_0), dlouhá osa = +x, pata v y=0.
Autor Pražská poušť (vlastní tvorba, věnováno do public domain, CC0 1.0). Spuštění: python3 tools/make_yard.py (deterministické)."""
import hashlib
import json
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_nature as fn  # noqa: E402  (build_glb)

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models", "yard")


def lin(h):
    r, g, b = [((h >> s) & 255) / 255.0 for s in (16, 8, 0)]
    f = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return (f(r), f(g), f(b))


class M:
    def __init__(self):
        self.t = []  # (p0,p1,p2,color)

    def box(self, cx, y0, cz, sx, sy, sz, col):
        c = lin(col) if isinstance(col, int) else col
        x0, x1, z0, z1, y1 = cx - sx / 2, cx + sx / 2, cz - sz / 2, cz + sz / 2, y0 + sy
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]
        for q in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (0, 3, 2, 1)):
            a, b, c2, d = [v[i] for i in q]
            self.t.append((a, b, c2, c))
            self.t.append((a, c2, d, c))

    def cyl(self, cx, y0, cz, r, h, col, n=8):
        c = lin(col) if isinstance(col, int) else col
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            p0 = (cx + r * math.cos(a0), y0, cz + r * math.sin(a0))
            p1 = (cx + r * math.cos(a1), y0, cz + r * math.sin(a1))
            q0, q1 = (p0[0], y0 + h, p0[2]), (p1[0], y0 + h, p1[2])
            self.t.append((p0, p1, q1, c))
            self.t.append((p0, q1, q0, c))
            self.t.append(((cx, y0 + h, cz), q0, q1, c))


def container():
    m = M()
    L, W, Hh = 6.06, 2.44, 2.59
    panel, rib, dark = (.74, .74, .74), (1.0, 1.0, 1.0), lin(0x1e1e1e)   # lak přibarví instanceColor, panely mezi žebry jsou tmavší
    m.box(0, 0.14, 0, L, Hh - .14, W, panel)
    m.box(0, 0, 0, L - .3, .14, W - .3, dark)
    for i in range(14):
        x = -L / 2 + .3 + i * (L - .6) / 13
        for s in (-1, 1):
            m.box(x, .2, s * (W / 2 + .05), .2, Hh - .35, .12, rib)
    m.box(0, 0.14, W / 2 + .03, L, .1, .06, rib)
    m.box(0, 0.14, -W / 2 - .03, L, .1, .06, rib)
    m.box(0, Hh - .1, W / 2 + .03, L, .1, .06, rib)
    m.box(0, Hh - .1, -W / 2 - .03, L, .1, .06, rib)
    m.box(0, Hh, 0, L - .1, .05, W - .1, (.6, .6, .6))
    # dveře na čele (+x): rám, dvě křídla, svislé zamykací tyče a madla
    m.box(L / 2 + .02, .12, 0, .08, Hh - .12, W, rib)
    for s in (-1, 1):
        m.box(L / 2 + .07, .25, s * .56, .06, Hh - .4, 1.02, (.62, .62, .62))
        m.box(L / 2 + .12, .22, s * .9, .05, Hh - .35, .07, dark)
        m.box(L / 2 + .12, .22, s * .22, .05, Hh - .35, .07, dark)
        m.box(L / 2 + .14, 1.0, s * .22, .06, .3, .1, (.3, .3, .3))
    m.box(L / 2 + .1, .8, 0, .05, .04, W - .1, dark)
    return m


def dumpster():
    m = M()
    body, dark = (1.0, 1.0, 1.0), lin(0x1c1c1c)
    m.box(0, .18, 0, 1.8, .9, 1.0, body)
    m.box(0, 1.06, -.04, 1.86, .1, 1.1, (.55, .55, .55))
    m.box(0, 1.12, .52, 1.8, .06, .08, dark)
    for x in (-.45, .45):
        m.box(x, .3, .52, .06, .7, .04, (.7, .7, .7))
    for x in (-.75, .75):
        for z in (-.38, .38):
            m.box(x, 0, z, .16, .18, .16, dark)
    return m


def pallets():
    m = M()
    wood, wood2, card = lin(0x9a7a4e), lin(0x6e5538), lin(0xb59a6a)
    for k, (px, pz) in enumerate(((-.7, 0), (.7, 0))):
        for j in range(3):
            m.box(px, 0, pz + (j - 1) * .34, 1.2, .06, .12, wood)
        for j in range(3):
            m.box(px + (j - 1) * .5, .06, pz, .12, .08, .8, wood2)
        for j in range(5):
            m.box(px, .14, pz + (j - 2) * .17, 1.2, .025, .13, wood)
    m.box(-.7, .165, 0, 1.0, .7, .7, card)
    m.box(-.7, .865, 0, .9, .5, .6, lin(0xa38a5c))
    m.box(.7, .165, .05, .95, .9, .7, (.75, .75, .75))
    m.box(.7, 1.065, .05, 1.0, .02, .75, (.55, .55, .55))
    return m


def barrels():
    m = M()
    for bx, bz in ((-.35, -.2), (.3, -.25), (0, .35)):
        m.cyl(bx, 0, bz, .29, .88, (1.0, 1.0, 1.0))
        m.cyl(bx, .28, bz, .305, .06, (.6, .6, .6))
        m.cyl(bx, .6, bz, .305, .06, (.6, .6, .6))
        m.cyl(bx, .88, bz, .26, .03, lin(0x2a2a2a))
    return m


def bench():
    m = M()
    wood, steel = lin(0x7b5a38), lin(0x2c2f33)
    for s in (-.7, .7):
        m.box(s, 0, 0, .08, .45, .5, steel)
        m.box(s, .45, -.18, .08, .45, .06, steel)
    for j in range(3):
        m.box(0, .45, (j - 1) * .17, 1.7, .05, .14, wood)
    for j in range(2):
        m.box(0, .72 + j * .17, -.22, 1.7, .12, .04, wood)
    return m


ITEMS = [("yard_container", "container", container, "kontejner 6 m, barva z instanceColor"),
         ("yard_dumpster", "dumpster", dumpster, "popelnice velká, barva z instanceColor"),
         ("yard_pallets", "pallets", pallets, "palety s bednami"),
         ("yard_barrels", "barrels", barrels, "sudy, barva z instanceColor"),
         ("yard_bench", "bench", bench, "lavička")]


def glb(m):
    P, C = [], []
    for a, b, c, col in m.t:
        for p in (a, b, c):
            P += list(p)
            C += list(col)
    pb = struct.pack("<%df" % len(P), *P)
    cb = struct.pack("<%df" % len(C), *C)
    n = len(P) // 3
    mn = [min(P[i::3]) for i in range(3)]
    mx = [max(P[i::3]) for i in range(3)]
    js = {"asset": {"version": "2.0", "generator": "tools/make_yard.py"}, "scene": 0, "scenes": [{"nodes": [0]}],
          "nodes": [{"name": "yard", "mesh": 0}],
          "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "COLOR_0": 1}, "material": 0}]}],
          "materials": [{"name": "vertexcolor", "doubleSided": True, "pbrMetallicFactor": 0, "pbrRoughnessFactor": 1}],
          "accessors": [{"bufferView": 0, "componentType": 5126, "count": n, "type": "VEC3", "min": mn, "max": mx},
                        {"bufferView": 1, "componentType": 5126, "count": n, "type": "VEC3"}],
          "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(pb)},
                          {"buffer": 0, "byteOffset": len(pb), "byteLength": len(cb)}],
          "buffers": [{"byteLength": len(pb) + len(cb)}]}
    return fn.build_glb(js, pb + cb), n // 3, mn, mx


def main():
    os.makedirs(OUT, exist_ok=True)
    files = []
    total = 0
    for fid, kind, fnc, note in ITEMS:
        b, tris, mn, mx = glb(fnc())
        open(os.path.join(OUT, fid + ".glb"), "wb").write(b)
        total += len(b)
        files.append({"file": fid + ".glb", "kind": kind, "title": note, "author": "Pražská poušť (vlastní tvorba)",
                      "license": "CC0 1.0 (Public Domain)", "source_url": "tools/make_yard.py", "modified": False,
                      "sha256": hashlib.sha256(b).hexdigest(), "size": len(b), "triangles": tris,
                      "bbox_min": [round(v, 3) for v in mn], "bbox_max": [round(v, 3) for v in mx]})
        print("%-16s %5d B %4d tri" % (fid, len(b), tris))
    json.dump({"generated": "2026-12-24", "generator": "tools/make_yard.py", "files": files},
              open(os.path.join(OUT, "MANIFEST.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print("celkem %.1f kB" % (total / 1024))


if __name__ == "__main__":
    main()
