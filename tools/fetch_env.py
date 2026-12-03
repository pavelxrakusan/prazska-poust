#!/usr/bin/env python3
"""Fáze 9, úkol 1: stromy, keře, tráva a skály pro betu z Quaternius Stylized Nature MegaKit (Standard, zdarma) do assets/models/env/.

Spouštět z kořene projektu v kontejneru pp-dev (potřebuje Pillow, ta je v obrazu):
    python tools/fetch_env.py            # stáhne kit (itch.io, bez účtu), vyrobí GLB + MANIFEST.json (idempotentní)
    python tools/fetch_env.py --check    # jen ověří, že assets/models/env odpovídá MANIFESTu (sha256), nic nestahuje
    python tools/fetch_env.py --list     # vypíše zdrojové modely kitu (trojúhelníky, materiály)

Zdroj: https://quaternius.com/packs/stylizednaturemegakit.html (stránka uvádí CC0), stažení z https://quaternius.itch.io/stylized-nature-megakit
(itch.io: stejné kroky jako tlačítko "No thanks, just take me to the downloads": csrf token, /download_url, /file/<id>; bez přihlášení).
Zip zůstává v .cache/env_raw/ (necommituje se), do repa jdou jen vybrané a zpracované GLB.
Licence: zip obsahuje License_Standard.txt "CC0 1.0 Universal"; od 28. 8. 2026 má quaternius.com vlastní obecnou licenci (viz docs/research),
Pavel přijal riziko 2026-12-01. Skript při každém běhu kontroluje CC0 na stránce balíku i v zipu.

Zpracování (kit je texturovaný, s alfa kartami listů; beta chce vertex colors bez textur kvůli CSP a výkonu):
- kmeny, větve, skály: trojúhelníky s barvou z textury (po vrcholech, u zjednodušených po plochách), zjednodušení quadric edge collapse (_glbprops),
- listové karty (alfa textura): každá karta se nahradí 4-8úhelníkem z konvexního obalu alfa masky (jeden obal na kartu), část karet
  se vynechá a zbylé se zvětší, barva = průměrná barva textury x svislý přechod x hash karty,
- tráva: zjednodušení geometrie, barva z pruhové textury,
- měřítko na metry (výška v MANIFESTu), pivot u paty (y = 0 je zem, osa stromu v x = z = 0), +y nahoru,
- břízy: kmeny přebarvené na bílou s tmavými skvrnami (kit břízu nemá), listí světlejší.
Výstup je neindexovaná geometrie POSITION + COLOR_0 (lineární), bez normál (beta počítá ploché normály, jako u jednotek a aut).
"""
import colorsys
import hashlib
import http.cookiejar
import json
import math
import os
import re
import struct
import sys
import urllib.parse
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _glbprops as gp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, ".cache", "env_raw")
OUT = os.path.join(ROOT, "assets", "models", "env")
DATE = "2026-12-03"
PAGE = "https://quaternius.com/packs/stylizednaturemegakit.html"
ITCH = "https://quaternius.itch.io/stylized-nature-megakit"
UPLOAD_NAME = "Stylized Nature MegaKit[Standard].zip"
ZIP_SHA256 = "298f6732b872e4cf7b30e6e7abf9641c7f6dc6b326df37ac089533ed7e3d58c9"
LICENSE = "CC0 1.0 (Public Domain)"
MAX_ONE = 1536 * 1024
MAX_ALL = 8 * 1024 * 1024
MAX_TRI = 3000
PREFIX = "glTF/"

# id; src: model v kitu; kind; h: cílová výška v m (ymax po úpravě); tris: cíl trojúhelníků (kmen/skála/tráva) nebo listí
MODELS = [
    # kulaté koruny (dub, lípa)
    {"id": "tree_round_a", "src": "CommonTree_1", "kind": "tree_round", "h": 11.0, "trunk": 520, "leaf": 1800, "poly": 6, "note": "dub: široká koruna, kmen s kořenovými náběhy"},
    {"id": "tree_round_b", "src": "CommonTree_5", "kind": "tree_round", "h": 9.5, "trunk": 420, "leaf": 1500, "poly": 6, "note": "lípa: nižší, hustá koruna"},
    {"id": "tree_round_c", "src": "CommonTree_2", "kind": "tree_round", "h": 12.0, "trunk": 520, "leaf": 1600, "poly": 6, "note": "listnáč s vyšším kmenem, rozložitá koruna"},
    # břízy: bílý kmen, štíhlé
    {"id": "tree_birch_a", "src": "CommonTree_3", "kind": "tree_birch", "h": 13.0, "sx": 0.72, "trunk": 380, "leaf": 700, "poly": 5, "birch": True, "tint": (1.3, 1.35, 0.85), "note": "bříza: kmen z CommonTree_3 přebarvený na bílý"},
    {"id": "tree_birch_b", "src": "CommonTree_4", "kind": "tree_birch", "h": 11.5, "sx": 0.8, "trunk": 380, "leaf": 500, "poly": 5, "birch": True, "tint": (1.3, 1.35, 0.85), "note": "bříza: kmen z CommonTree_4, koruna jen nahoře"},
    # borovice: holý spodní kmen
    {"id": "tree_pine_a", "src": "Pine_3", "kind": "tree_pine", "h": 16.0, "trunk": 520, "leaf": 1400, "poly": 4, "note": "borovice: dlouhý holý kmen, užší koruna"},
    {"id": "tree_pine_b", "src": "Pine_1", "kind": "tree_pine", "h": 13.0, "trunk": 520, "leaf": 1400, "poly": 4, "note": "borovice: širší koruna od 2 m"},
    # smrky: koruna až dolů
    {"id": "tree_spruce_a", "src": "Pine_4", "kind": "tree_spruce", "h": 17.0, "trunk": 300, "leaf": 1400, "poly": 4, "note": "smrk: vysoký, hustý"},
    {"id": "tree_spruce_b", "src": "Pine_5", "kind": "tree_spruce", "h": 13.0, "trunk": 200, "leaf": 1400, "poly": 4, "note": "smrk: nižší, široký"},
    # suché stromy
    {"id": "tree_dead_a", "src": "DeadTree_1", "kind": "tree_dead", "h": 8.0, "trunk": 1100, "note": "suchý strom s rozvětvenou korunou"},
    {"id": "tree_dead_b", "src": "DeadTree_3", "kind": "tree_dead", "h": 10.0, "trunk": 1100, "note": "suchý strom, užší a vyšší"},
    # keře
    {"id": "bush_a", "src": "Bush_Common_Flowers", "kind": "bush", "h": 1.5, "keepmat": "Leaves_NormalTree", "leaf": 420, "poly": 6, "note": "keř bez květů, zelený"},
    {"id": "bush_b", "src": "Bush_Common", "kind": "bush", "h": 1.2, "sx": 1.25, "leaftex": "Leaves_NormalTree_C", "leaf": 380, "poly": 6, "tint": (0.82, 0.9, 0.7), "note": "nižší, širší tmavší keř"},
    {"id": "bush_c", "src": "Bush_Common_Flowers", "kind": "bush", "h": 1.0, "sx": 1.5, "sz": 1.3, "keepmat": "Leaves_NormalTree", "leaf": 340, "poly": 5, "offset": 1, "rot": 70, "tint": (1.1, 1.05, 0.8), "note": "plochý světlejší keř"},
    # tráva
    {"id": "grass_a", "src": "Grass_Common_Short", "kind": "grass", "h": 0.5, "grass": 70, "note": "nízký trs trávy"},
    {"id": "grass_b", "src": "Grass_Common_Tall", "kind": "grass", "h": 0.85, "grass": 90, "note": "vyšší trs trávy"},
    # skály (Rock_Medium nese mech v textuře)
    {"id": "rock_big_a", "src": "Rock_Medium_1", "kind": "rock_big", "h": 3.6, "sx": 1.1, "rock": 340, "note": "velký balvan"},
    {"id": "rock_big_b", "src": "Rock_Medium_3", "kind": "rock_big", "h": 4.4, "mirror": True, "rock": 460, "note": "vysoký skalní blok se stupni"},
    {"id": "rock_big_c", "src": "Rock_Medium_2", "kind": "rock_big", "h": 2.6, "sx": 1.4, "rot": 90, "rock": 244, "note": "široký plochý balvan"},
    {"id": "rock_big_d", "src": "Rock_Medium_3", "kind": "rock_big", "h": 2.8, "sx": 1.2, "rot": 140, "rock": 420, "note": "střední hranatý balvan"},
    {"id": "rock_small_a", "src": "Rock_Medium_2", "kind": "rock_small", "h": 0.8, "rot": 200, "rock": 150, "note": "menší kámen"},
    {"id": "rock_small_b", "src": "Rock_Medium_1", "kind": "rock_small", "h": 0.55, "sx": 1.2, "rot": 310, "rock": 130, "note": "kámen"},
    {"id": "rock_small_c", "src": "Pebble_Round_1", "kind": "rock_small", "h": 0.3, "sx": 1.1, "rot": 20, "note": "oblázek"},
    {"id": "rock_small_d", "src": "Pebble_Square_1", "kind": "rock_small", "h": 0.32, "rot": 140, "note": "hranatý oblázek"},
]


def die(msg):
    raise SystemExit("CHYBA: " + msg)


# ---------- stažení z itch.io ----------

def itch_download(dest):
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    ua = {"User-Agent": "Mozilla/5.0 (fetch-env)"}

    def req(url, data=None, ref=None):
        h = dict(ua)
        if ref:
            h["Referer"] = ref
            h["X-Requested-With"] = "XMLHttpRequest"
        r = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data is not None else None, headers=h)
        with op.open(r, timeout=300) as x:
            return x.read()

    page = req(PAGE).decode("utf-8", "replace")
    if "creativecommons.org/publicdomain/zero" not in page or "CC0" not in page:
        die("stránka balíku neuvádí CC0")
    html = req(ITCH).decode("utf-8", "replace")
    m = re.search(r'csrf_token" value="([^"]+)"', html)
    if not m or "Creative Commons Zero" not in html:
        die("itch.io stránka: chybí csrf token nebo CC0")
    j = json.loads(req(ITCH + "/download_url", {"csrf_token": m.group(1)}, ITCH))
    dl = req(j["url"]).decode("utf-8", "replace")
    m2 = re.search(r'csrf_token" value="([^"]+)"', dl)
    uploads = re.findall(r'data-upload_id="(\d+)".*?<strong title="([^"]+)"', dl, re.S)
    uid = [u for u, n in uploads if n == UPLOAD_NAME]
    if not uid or not m2:
        die("v seznamu stažení chybí %s (je: %s)" % (UPLOAD_NAME, [n for _, n in uploads]))
    j2 = json.loads(req("%s/file/%s?source=view_game&as_props=1&after_download_lightbox=true" % (ITCH, uid[0]), {"csrf_token": m2.group(1)}, j["url"]))
    data = req(j2["url"])
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data)


def get_zip():
    p = os.path.join(RAW, "nature.zip")
    if not (os.path.exists(p) and zipfile.is_zipfile(p)):
        print("stahuji", UPLOAD_NAME, "(~100 MB) ...")
        itch_download(p)
    sha = hashlib.sha256(open(p, "rb").read()).hexdigest()
    if sha != ZIP_SHA256 and "--accept-new-zip" not in sys.argv:
        die("zip má jiné sha256 (%s) než očekávaných %s; zkontroluj licenci a spusť s --accept-new-zip" % (sha, ZIP_SHA256))
    z = zipfile.ZipFile(p)
    lic = z.read("License_Standard.txt").decode("utf-8", "replace")
    if "CC0 1.0" not in lic or "Quaternius" not in lic:
        die("License_Standard.txt v zipu není CC0 od Quaternia")
    return z, sha


# ---------- načtení kitu ----------

class Kit:
    def __init__(self, z):
        self.z = z
        self.tex = {}

    def model(self, name):
        js = json.loads(self.z.read(PREFIX + name + ".gltf").decode("utf-8"))
        bn = self.z.read(PREFIX + name + ".bin")
        h = hashlib.sha256(self.z.read(PREFIX + name + ".gltf") + bn).hexdigest()
        return js, bn, h

    def texture(self, name, size):
        """Vrací (rgba obrázek zmenšený na size, průměrná barva neprůhledných pixelů 0-255)."""
        from PIL import Image
        import io
        k = (name, size)
        if k not in self.tex:
            im = Image.open(io.BytesIO(self.z.read(PREFIX + name + ".png"))).convert("RGBA")
            full = im
            im = im.resize((size, size), Image.BOX)
            raw = full.resize((128, 128), Image.BOX).tobytes()
            px = [raw[i:i + 4] for i in range(0, len(raw), 4)]
            sr = sg = sb = n = 0
            for r, g, b, a in px:
                if a > 128:
                    sr += r
                    sg += g
                    sb += b
                    n += 1
            avg = (sr / n, sg / n, sb / n) if n else (128, 128, 128)
            self.tex[k] = (im, avg, full)
        return self.tex[k]


def tex_name(js, mat):
    m = js["materials"][mat]
    i = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    return js["images"][js["textures"][i]["source"]]["uri"][:-4]


def prim_data(js, bn, pr):
    a = pr["attributes"]
    pos = gp.read_acc(js, bn, a["POSITION"])
    uv = gp.read_acc(js, bn, a["TEXCOORD_0"]) if "TEXCOORD_0" in a else None
    col = gp.read_acc(js, bn, a["COLOR_0"]) if "COLOR_0" in a else None
    idx = [x[0] for x in gp.read_acc(js, bn, pr["indices"])]
    return pos, uv, col, idx


def sample_px(im, u, v):
    w, h = im.size
    x = min(w - 1, max(0, int(u * w)))
    y = min(h - 1, max(0, int(v * h)))
    return im.getpixel((x, y))


def hash01(*a):
    h = hashlib.md5(repr(a).encode()).digest()
    return int.from_bytes(h[:4], "little") / 4294967296.0


def lin3(c):
    return (gp.lin(c[0]), gp.lin(c[1]), gp.lin(c[2]))


# ---------- geometrie: kmen, skála ----------

def textured_tris(js, bn, pr, kit, texsize, per_vertex, vtint=True):
    """Trojúhelníky (p0,p1,p2,(c0,c1,c2) lineární) z jednoho primitiva; barva = textura x COLOR_0."""
    pos, uv, col, idx = prim_data(js, bn, pr)
    im, avg, _ = kit.texture(tex_name(js, pr["material"]), texsize)
    cache = {}

    def vcol(i):
        if i in cache:
            return cache[i]
        r, g, b, a = sample_px(im, uv[i][0], uv[i][1]) if uv else (180, 180, 180, 255)
        c = lin3((r, g, b))
        if col and vtint:
            c = (c[0] * min(1.0, col[i][0]), c[1] * min(1.0, col[i][1]), c[2] * min(1.0, col[i][2]))
        cache[i] = c
        return c
    out = []
    for k in range(0, len(idx) - 2, 3):
        a, b, c = idx[k:k + 3]
        cs = (vcol(a), vcol(b), vcol(c))
        if not per_vertex:
            m = tuple(sum(x[j] for x in cs) / 3 for j in range(3))
            cs = (m, m, m)
        out.append((pos[a], pos[b], pos[c], cs))
    return out


def decim(tris, target):
    """Zjednodušení; barva plochy je trojice po vrcholech (jedna hodnota) a při sloučení zůstává u plochy."""
    if len(tris) <= target:
        return tris
    t2 = [(a, b, c, cs[0]) for a, b, c, cs in tris]    # decimate nese barvu plochy
    # barva plochy = průměr tří vrcholů (decimace potřebuje jednu hodnotu)
    t2 = [(a, b, c, tuple(sum(cs[i][j] for i in range(3)) / 3 for j in range(3))) for a, b, c, cs in tris]
    d = gp.decimate(t2, target)
    return [(a, b, c, (col, col, col)) for a, b, c, col in d]


# ---------- listové karty -> polygony ----------

def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    up = []
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def simplify_poly(poly, n):
    poly = list(poly)
    while len(poly) > n:
        best, bi = None, 0
        for i in range(len(poly)):
            a, b, c = poly[i - 1], poly[i], poly[(i + 1) % len(poly)]
            ar = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
            if best is None or ar < best:
                best, bi = ar, i
        poly.pop(bi)
    return poly


def cardtris(n):
    """Rozklad karty na trojúhelníky: samostatný trojúhelník, nebo čtyřúhelník s úhlopříčkou 1-3 (pořadí vrcholů po obvodu)."""
    return ((0, 1, 2),) if n == 3 else ((0, 1, 3), (2, 1, 3))


def card_poly(kit, texname, uvs, n, shrink):
    """Polygon karty v UV: čtyřúhelník uvs je z větší části neprůhledný (kit ho už vystřihl do tvaru) -> beze změny; jinak obal
    alfa masky uvnitř čtyřúhelníku, zjednodušený na n vrcholů a zmenšený k těžišti."""
    _, _, full = kit.texture(texname, 64)
    rect = (min(u[0] for u in uvs), min(u[1] for u in uvs), max(u[0] for u in uvs), max(u[1] for u in uvs))
    W = 64 if (rect[2] - rect[0]) * (rect[3] - rect[1]) > 0.1 else 256   # malé výseky potřebují jemnější masku
    a = full.getchannel("A").resize((W, W))
    x0, x1 = max(0, int(rect[0] * W)), min(W, int(math.ceil(rect[2] * W)))
    y0, y1 = max(0, int(rect[1] * W)), min(W, int(math.ceil(rect[3] * W)))
    tot = op = 0
    pts = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            p = ((x + 0.5) / W, (y + 0.5) / W)
            inside = False
            for tri in cardtris(len(uvs)):
                w = bary(p, uvs[tri[0]], uvs[tri[1]], uvs[tri[2]])
                if w and min(w) >= 0:
                    inside = True
                    break
            if not inside:
                continue
            tot += 1
            if a.getpixel((x, y)) > 128:
                op += 1
                pts.append((p[0] * W, p[1] * W))
    if tot < 3:
        return [tuple(u) for u in uvs]
    if op < 3:
        return None
    if op / tot > 0.85:
        return [tuple(u) for u in uvs]
    h = simplify_poly(hull(pts), n)
    cx = sum(p[0] for p in h) / len(h)
    cy = sum(p[1] for p in h) / len(h)
    return [((cx + (p[0] - cx) * shrink) / W, (cy + (p[1] - cy) * shrink) / W) for p in h]


def bary(p, a, b, c):
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-12:
        return None
    l1 = ((b[1] - c[1]) * (p[0] - c[0]) + (c[0] - b[0]) * (p[1] - c[1])) / d
    l2 = ((c[1] - a[1]) * (p[0] - c[0]) + (a[0] - c[0]) * (p[1] - c[1])) / d
    return l1, l2, 1 - l1 - l2


def uv_to_pos(p, uvs, ps):
    """Bod p v UV čtyřúhelníku (uvs, ps = 4 vrcholy v pořadí obvodu, úhlopříčka 1-3) na pozici, mimo čtyřúhelník extrapolace."""
    best = None
    for tri in cardtris(len(uvs)):
        w = bary(p, uvs[tri[0]], uvs[tri[1]], uvs[tri[2]])
        if w is None:
            continue
        pen = -min(w)
        if best is None or pen < best[0]:
            best = (pen, tri, w)
    if best is None:
        return None
    _, tri, w = best
    return tuple(sum(w[i] * ps[tri[i]][j] for i in range(3)) for j in range(3))


def leaf_polys(js, bn, pr, kit, spec, texname=None):
    """Z karet listů (čtyřúhelníky po dvou trojúhelnících) udělá polygony; vrací seznam (p0,p1,p2,(c,c,c))."""
    pos, uv, col, idx = prim_data(js, bn, pr)
    tn = texname or tex_name(js, pr["material"])
    _, avg, _ = kit.texture(tn, 64)
    base = lin3(avg)
    tint = spec.get("tint", (1, 1, 1))
    quads = []   # karty: čtyřúhelník (dva trojúhelníky se společnou hranou) nebo samostatný trojúhelník
    nt = len(idx) // 3
    i = 0
    while i < nt:
        t1 = idx[i * 3:i * 3 + 3]
        t2 = idx[i * 3 + 3:i * 3 + 6] if i + 1 < nt else []
        sh = [x for x in t1 if x in t2]
        if len(sh) == 2 and len(set(t1 + t2)) == 4:
            o1 = [x for x in t1 if x not in sh][0]
            d = [x for x in t2 if x not in t1][0]
            quads.append([o1, sh[0], d, sh[1]])
            i += 2
        else:
            quads.append(list(t1))
            i += 1
    if not quads:
        return []
    n_keep = max(1, spec["leaf"] // max(1, spec["poly"] - 2))   # poly = počet vrcholů polygonu (4 = dva trojúhelníky)
    if n_keep >= len(quads):
        sel = list(range(len(quads)))
    else:
        step = len(quads) / n_keep
        sel = [int(i * step + spec.get("offset", 0)) % len(quads) for i in range(n_keep)]
    scale = math.sqrt(len(quads) / len(sel)) * spec.get("cscale", 0.85) if len(sel) < len(quads) else 1.0
    ys = [pos[i][1] for q in quads for i in q]
    y0, y1 = min(ys), max(ys)
    rcache = {}
    out = []
    for qi in sel:
        q = quads[qi]
        uvs = [uv[i] for i in q]
        ps = [pos[i] for i in q]
        key = tuple(round(x, 3) for u in uvs for x in u)
        if key not in rcache:
            rcache[key] = card_poly(kit, tn, uvs, spec["poly"], spec.get("shrink", 0.92))
        hp = rcache[key]
        if not hp:
            continue
        wp = [uv_to_pos(p, uvs, ps) for p in hp]
        if any(w is None for w in wp):
            continue
        cx = sum(w[0] for w in wp) / len(wp)
        cy = sum(w[1] for w in wp) / len(wp)
        cz = sum(w[2] for w in wp) / len(wp)
        wp = [(cx + (w[0] - cx) * scale, cy + (w[1] - cy) * scale, cz + (w[2] - cz) * scale) for w in wp]
        # barva: svislý přechod a hash karty (světlejší nahoře, tmavší u kmene)
        ty = (cy - y0) / max(1e-6, y1 - y0)
        r = math.sqrt(cx * cx + cz * cz)
        f = (0.72 + 0.42 * ty) * (0.9 + 0.2 * hash01(qi, spec["id"])) * (0.9 + 0.1 * min(1.0, r / 1.5))
        c = (base[0] * f * tint[0], base[1] * f * tint[1], base[2] * f * tint[2])
        for i in range(1, len(wp) - 1):
            out.append((wp[0], wp[i], wp[i + 1], (c, c, c)))
    return out


# ---------- barvy a transformace ----------

def birchify(tris):
    out = []
    for a, b, c, cs in tris:
        cx = (a[0] + b[0] + c[0]) / 3
        cy = (a[1] + b[1] + c[1]) / 3
        cz = (a[2] + b[2] + c[2]) / 3
        band = int(cy * 3.4 + math.atan2(cz, cx) * 1.3)
        dark = hash01("birch", band) < 0.3 or (cy < 0.5)
        col = lin3((46, 42, 40)) if dark else lin3((226, 222, 212))
        if cy > 4.5:   # tenké větve nahoře tmavší
            col = lin3((92, 84, 78))
        out.append((a, b, c, (col, col, col)))
    return out


def xform(tris, s, sx, sz, rot, mirror):
    ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    out = []
    for t in tris:
        ps = []
        for p in t[:3]:
            x, y, z = p[0] * s * sx * (-1 if mirror else 1), p[1] * s, p[2] * s * sz
            ps.append((x * ca + z * sa, y, -x * sa + z * ca))
        if mirror:
            ps = [ps[0], ps[2], ps[1]]
            cs = (t[3][0], t[3][2], t[3][1])
        else:
            cs = t[3]
        out.append((ps[0], ps[1], ps[2], cs))
    return out


def height(tris):
    return max(p[1] for t in tris for p in t[:3])


def bbox(tris):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for t in tris:
        for p in t[:3]:
            for i in range(3):
                lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
    return [round(x, 3) for x in lo], [round(x, 3) for x in hi]


def write_glb(tris, name):
    pos, col = [], []
    for a, b, c, cs in tris:
        for p, q in zip((a, b, c), cs):
            pos.append(struct.pack("<3f", *p))
            col.append(struct.pack("<3f", *q))
    pos, col = b"".join(pos), b"".join(col)
    lo, hi = bbox(tris)
    n = len(tris) * 3
    js = {"asset": {"version": "2.0", "generator": "tools/fetch_env.py"}, "scene": 0, "scenes": [{"nodes": [0]}],
          "nodes": [{"mesh": 0, "name": name}],
          "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "COLOR_0": 1}, "material": 0}]}],
          "materials": [{"name": "vertexcolor", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 1.0}, "doubleSided": True}],
          "accessors": [{"bufferView": 0, "componentType": 5126, "count": n, "type": "VEC3", "min": lo, "max": hi},
                        {"bufferView": 1, "componentType": 5126, "count": n, "type": "VEC3"}],
          "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos), "target": 34962},
                          {"buffer": 0, "byteOffset": len(pos), "byteLength": len(col), "target": 34962}],
          "buffers": [{"byteLength": len(pos) + len(col)}]}
    j = json.dumps(js, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    bn = pos + col
    total = 12 + 8 + len(j) + 8 + len(bn)
    return b"glTF" + struct.pack("<II", 2, total) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(bn), 0x004E4942) + bn


# ---------- sestavení modelu ----------

def build(kit, m):
    js, bn, src_sha = kit.model(m["src"])
    mats = js["materials"]
    prims = js["meshes"][0]["primitives"]
    tris = []
    kind = m["kind"]
    for pr in prims:
        mname = mats[pr["material"]]["name"]
        is_leaf = mname.startswith("Leaves") or mname.startswith("Leaf")
        if is_leaf and "leaf" in m:
            if m.get("keepmat") and mname != m["keepmat"]:
                continue
            tris += leaf_polys(js, bn, pr, kit, dict(m), m.get("leaftex"))
        elif mname == "Flowers" or (is_leaf and kind in ("bush",) and "leaf" not in m):
            continue
        elif mname.startswith("Bark"):
            t = textured_tris(js, bn, pr, kit, 512, False)
            t = decim(t, m["trunk"])
            if m.get("birch"):
                t = birchify(t)
            tris += t
        elif mname == "Grass":
            t = textured_tris(js, bn, pr, kit, 64, True, False)
            tris += decim(t, m["grass"])
        elif mname in ("Rocks", "PathRocks"):
            t = textured_tris(js, bn, pr, kit, 512, True, False)
            tris += decim(t, m["rock"]) if "rock" in m else t
    if not tris:
        die("%s: prázdný model" % m["id"])
    # měřítko na metry: výška = ymax (kmen začíná na y = 0)
    h0 = height(tris)
    s = m["h"] / h0
    tris = xform(tris, s, m.get("sx", 1.0), m.get("sz", m.get("sx", 1.0)), m.get("rot", 0), m.get("mirror", False))
    # pivot: osa v x=z=0 (u stromů už je), skály a keře vystředit v xz a posadit na y = 0
    if kind in ("rock_big", "rock_small", "bush", "grass"):
        lo, hi = bbox(tris)
        cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
        dy = -lo[1] - (0.06 * (hi[1] - lo[1]) if kind.startswith("rock") else 0.0)   # skála se trochu zabořuje (spodek bývá nerovný)
        tris = [tuple(tuple((p[0] - cx, p[1] + dy, p[2] - cz)) for p in (a, b, c)) + (cs,) for a, b, c, cs in tris]
    return tris, src_sha


def src_info(m):
    return "%s%s.gltf" % (PREFIX, m["src"])


def run(check_only=False):
    os.makedirs(OUT, exist_ok=True)
    if check_only:
        return check()
    z, zsha = get_zip()
    kit = Kit(z)
    if "--list" in sys.argv:
        for n in sorted(z.namelist()):
            if n.startswith(PREFIX) and n.endswith(".gltf"):
                js = json.loads(z.read(n))
                tr = 0
                for pr in js["meshes"][0]["primitives"]:
                    tr += js["accessors"][pr["indices"]]["count"] // 3
                print("%-34s %5d tri  %s" % (os.path.basename(n), tr, [mm["name"] for mm in js["materials"]]))
        return 0
    old = {}
    mp = os.path.join(OUT, "MANIFEST.json")
    if os.path.exists(mp):
        old = {f["file"]: f["sha256"] for f in json.load(open(mp, encoding="utf-8"))["files"]}
    for f in os.listdir(OUT):
        if f.endswith(".glb"):
            os.remove(os.path.join(OUT, f))
    manifest = {"generated": DATE, "kit": "Quaternius Stylized Nature MegaKit (Standard, 68 z 116 modelů)", "source_page": PAGE,
                "download_page": ITCH, "download_file": UPLOAD_NAME, "zip_sha256": zsha,
                "license_check": "quaternius.com a itch.io stránka balíku uvádějí CC0, License_Standard.txt v zipu: CC0 1.0 Universal; ověřeno %s" % DATE,
                "files": []}
    total = 0
    for m in MODELS:
        tris, src_sha = build(kit, m)
        if len(tris) > MAX_TRI:
            die("%s má %d tri (limit %d)" % (m["id"], len(tris), MAX_TRI))
        b = write_glb(tris, m["id"])
        if len(b) > MAX_ONE:
            die("%s má %d B (limit %d)" % (m["id"], len(b), MAX_ONE))
        total += len(b)
        if total > MAX_ALL:
            die("celkem nad %d B" % MAX_ALL)
        with open(os.path.join(OUT, m["id"] + ".glb"), "wb") as f:
            f.write(b)
        lo, hi = bbox(tris)
        sha = hashlib.sha256(b).hexdigest()
        manifest["files"].append({
            "file": m["id"] + ".glb", "kind": m["kind"], "title": m["src"],
            "source_url": ITCH, "source_page": PAGE, "source_file": src_info(m), "source_sha256": src_sha,
            "author": "Quaternius", "license": LICENSE, "downloaded": DATE,
            "modified": True, "sha256": sha, "size": len(b), "triangles": len(tris),
            "height": round(hi[1], 2), "bbox_min": lo, "bbox_max": hi, "note": m["note"],
        })
        print("%-14s %-12s %7d B %5d tri  h=%5.2f m  %s" % (m["id"], m["kind"], len(b), len(tris), hi[1], "" if old.get(m["id"] + ".glb") in (None, sha) else "(změna)"))
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("celkem %d souborů, %.0f kB" % (len(MODELS), total / 1024))
    return 0


def check():
    mm = json.load(open(os.path.join(OUT, "MANIFEST.json"), encoding="utf-8"))
    bad = 0
    for f in mm["files"]:
        b = open(os.path.join(OUT, f["file"]), "rb").read()
        if hashlib.sha256(b).hexdigest() != f["sha256"]:
            print("sha256 nesedí:", f["file"])
            bad += 1
    print("kontrola: %d souborů, chyb %d" % (len(mm["files"]), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(run("--check" in sys.argv))
