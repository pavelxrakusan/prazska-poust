#!/usr/bin/env python3
"""Jednorázové stažení drobných prvků (auta, lampa, plot, lavička) z Kenney Car Kit a City Kit Suburban/Roads (CC0) do assets/models/props/.

Jen standardní knihovna. Spouštět z kořene projektu (v Dockeru: pp-dev):
    python tools/fetch_props.py            # stáhne kity, vybere modely, zapíše assets/models/props + MANIFEST.json
    python tools/fetch_props.py --list     # vypíše všechny modely z kitů (trojúhelníky, materiály)

Zdroje: https://kenney.nl/assets/car-kit, https://kenney.nl/assets/city-kit-suburban, https://kenney.nl/assets/city-kit-roads (CC0).
Zip se bere přes odkaz tlačítka "Continue without donating" (kenney.nl/download-link/<id>, chce Referer), stejně jako v fetch_nature.py.
Zipy a rozbalené soubory zůstávají v .cache/props_raw/ (necommituje se), do repa jdou jen vybrané GLB.
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_nature as fn  # noqa: E402  (sdílené: get, parse_glb, build_glb, stats, bbox)
import _glbprops as gp  # noqa: E402  (PNG paleta, decimace, zápis GLB)
import colorsys  # noqa: E402
import math  # noqa: E402

import zipfile  # noqa: E402

ROOT = fn.ROOT
RAW = os.path.join(ROOT, ".cache", "props_raw")
OUT = os.path.join(ROOT, "assets", "models", "props")
DATE = "2026-12-02"
MAX_ONE = 48 * 1024
MAX_ALL = 512 * 1024
MAX_TRI = 320
LICENSE = "CC0 1.0 (Public Domain)"

KITS = {
    "car": {"slug": "car-kit", "name": "Kenney Car Kit"},
    "sub": {"slug": "city-kit-suburban", "name": "Kenney City Kit (Suburban)"},
    "road": {"slug": "city-kit-roads", "name": "Kenney City Kit (Roads)"},
}

# id: cílový soubor; kit: klíč do KITS; src: jméno souboru (bez .glb) v kitu; kind: car|lamp|fence;
# body/wheel: cílový počet trojúhelníků po decimaci (jen auta)
MODELS = [
    {"id": "car_sedan", "kit": "car", "src": "sedan", "kind": "car", "body": 210, "wheel": 16, "note": "sedan"},
    {"id": "car_hatch", "kit": "car", "src": "hatchback-sports", "kind": "car", "body": 210, "wheel": 16, "note": "hatchback"},
    {"id": "car_suv", "kit": "car", "src": "suv", "kind": "car", "body": 230, "wheel": 16, "note": "SUV"},
    {"id": "lamp", "kit": "road", "src": "light-square", "kind": "lamp", "note": "pouliční lampa; hlava (bílé plochy) má v COLOR_0 hodnotu > 1 = značka pro noční svit"},
    {"id": "fence", "kit": "sub", "src": "fence", "kind": "fence", "note": "dřevěný plot, jeden díl 0,475 m"},
]
DARK_WIN = (0.03, 0.045, 0.06)


def paint_hue(body):
    """Odstín laku: nejčastější sytý odstín (vážený plochou) mezi plochami karoserie."""
    h = [0.0] * 36
    for p0, p1, p2, c in body:
        hh, ss, vv = colorsys.rgb_to_hsv(c[0] / 255, c[1] / 255, c[2] / 255)
        if ss > 0.35 and vv > 0.35:
            n = gp.tri_n(p0, p1, p2)
            h[int(hh * 36) % 36] += math.sqrt(sum(x * x for x in n))
    k = max(range(36), key=lambda i: h[i])
    return (k + 0.5) / 36


def car_color_fn(hue):
    def fn_(c):
        hh, ss, vv = colorsys.rgb_to_hsv(c[0] / 255, c[1] / 255, c[2] / 255)
        d = min(abs(hh - hue), 1 - abs(hh - hue))
        if ss > 0.3 and d < 0.075:
            return (1.0, 1.0, 1.0)            # lak: bílá, obarví ji instanceColor
        if ss < 0.3 and vv > 0.8:
            return DARK_WIN                   # okna
        return tuple(gp.lin(x) for x in c)
    return fn_


def lin_color_fn(head_white=False):
    def fn_(c):
        if head_white and c == (255, 255, 255):
            return (3.0, 3.0, 2.4)            # hlava lampy: značka pro emisi v noci (hodnota > 1)
        return tuple(gp.lin(x) for x in c)
    return fn_


def process(mdl, js, bn, img):
    gr = gp.groups(js, bn, img)
    if mdl["kind"] == "car":
        body = gr["body"]
        hue = paint_hue(body)
        tris = gp.decimate(body, mdl["body"])
        for k, v in gr.items():
            if k.startswith("wheel"):
                tris += gp.decimate(v, mdl["wheel"])
        return gp.write_glb(tris, car_color_fn(hue), mdl["id"]), len(tris)
    tris = [t for v in gr.values() for t in v]
    if mdl["kind"] == "lamp":   # hlava: konec ramene (nahoře a vpředu, z < -0,1 m) i spodní bílé plochy; značka pro emisi
        hy = max(p[1] for t in tris for p in t[:3])
        tris = [(t[0], t[1], t[2], (255, 255, 255)) if (sum(p[1] for p in t[:3]) / 3 > hy * 0.9 and sum(p[2] for p in t[:3]) / 3 < -0.1) or t[3] == (255, 255, 255) else t for t in tris]
    return gp.write_glb(tris, lin_color_fn(mdl["kind"] == "lamp"), mdl["id"]), len(tris)


def fetch_kit(key):
    k = KITS[key]
    os.makedirs(RAW, exist_ok=True)
    p = os.path.join(RAW, k["slug"] + ".zip")
    if os.path.exists(p) and zipfile.is_zipfile(p):
        return p
    page = "https://kenney.nl/assets/" + k["slug"]
    html = fn.get(page, False)
    if "creativecommons.org/publicdomain/zero" not in html:
        raise SystemExit("CHYBA: stránka %s neuvádí CC0" % k["slug"])
    dlid = ("assets/" + k["slug"]).encode().hex()
    j = json.loads(fn.get("https://kenney.nl/download-link/" + dlid, False, referer=page))
    if "url" not in j:
        raise SystemExit("CHYBA: odkaz ke stažení nevrátil URL: %r" % j)
    with open(p, "wb") as f:
        f.write(fn.get(j["url"]))
    if not zipfile.is_zipfile(p):
        raise SystemExit("CHYBA: stažený soubor není zip")
    return p


def glb_names(z):
    return sorted(n for n in z.namelist() if n.lower().endswith(".glb") and "__MACOSX" not in n)


def find(z, src):
    c = [n for n in glb_names(z) if os.path.basename(n)[:-4] == src]
    if not c:
        raise SystemExit("CHYBA: %s v kitu není" % src)
    return c[0]


def main():
    zips = {}
    for key in KITS:
        zips[key] = zipfile.ZipFile(fetch_kit(key))
        lic = zips[key].read("License.txt").decode("utf-8", "replace")
        if "Creative Commons Zero" not in lic or "Kenney" not in lic:
            raise SystemExit("CHYBA: License.txt v zipu %s není CC0 od Kenneyho" % key)
    if "--list" in sys.argv:
        for key, z in zips.items():
            print("==", key)
            for n in glb_names(z):
                js, _ = fn.parse_glb(z.read(n))
                print("%-50s %4d tri  %s" % (n, fn.stats(js), [m.get("name") for m in js.get("materials", [])]))
        return
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".glb"):
            os.remove(os.path.join(OUT, f))
    kits = {}
    for key, k in KITS.items():
        kits[key] = {"name": k["name"], "page": "https://kenney.nl/assets/" + k["slug"],
                     "zip_sha256": hashlib.sha256(open(os.path.join(RAW, k["slug"] + ".zip"), "rb").read()).hexdigest()}
    manifest = {"generated": DATE, "kits": kits, "files": []}
    total = 0
    for mdl in MODELS:
        z = zips[mdl["kit"]]
        src = find(z, mdl["src"])
        src_b = z.read(src)
        js, bn = fn.parse_glb(src_b)
        img = gp.decode_png(z.read(os.path.dirname(src) + "/Textures/colormap.png"))
        b, tris = process(mdl, js, bn, img)
        js, bn = fn.parse_glb(b)
        if tris > MAX_TRI:
            raise SystemExit("CHYBA: %s má %d tri (limit %d)" % (mdl["id"], tris, MAX_TRI))
        if len(b) > MAX_ONE:
            raise SystemExit("CHYBA: %s má %d B (limit %d)" % (mdl["id"], len(b), MAX_ONE))
        total += len(b)
        if total > MAX_ALL:
            raise SystemExit("CHYBA: celkem nad %d B" % MAX_ALL)
        with open(os.path.join(OUT, mdl["id"] + ".glb"), "wb") as f:
            f.write(b)
        lo, hi = fn.bbox(js)
        kit = kits[mdl["kit"]]
        e = {
            "file": mdl["id"] + ".glb", "kind": mdl["kind"],
            "source_url": kit["page"], "source_page": kit["page"], "source_file": src,
            "source_sha256": hashlib.sha256(src_b).hexdigest(), "modified": True,
            "modification": "paleta colormap.png vypečena do barev vrcholů (lineární COLOR_0), geometrie bez textur"
                            + ("; karoserie decimována (quadric edge collapse), kola zjednodušena, lak bílý" if mdl["kind"] == "car" else ""),
            "title": mdl["src"], "author": "Kenney", "license": LICENSE, "downloaded": DATE,
            "kit": kit["name"], "sha256": hashlib.sha256(b).hexdigest(), "size": len(b), "triangles": tris,
            "bbox_min": lo, "bbox_max": hi,
            "node_names": [n.get("name", "") for n in js.get("nodes", []) if n.get("name")],
            "material_names": [m.get("name", "") for m in js.get("materials", [])],
            "materials": [{"name": m.get("name", ""), "doubleSided": bool(m.get("doubleSided"))} for m in js.get("materials", [])],
            "note": mdl["note"],
        }
        manifest["files"].append(e)
        print("%-10s %-6s %6d B %4d tri  %s" % (mdl["id"], mdl["kind"], len(b), tris, [m["name"] for m in e["materials"]]))
    with open(os.path.join(OUT, "MANIFEST.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("celkem %d souborů, %.1f kB" % (len(MODELS), total / 1024))


if __name__ == "__main__":
    main()
