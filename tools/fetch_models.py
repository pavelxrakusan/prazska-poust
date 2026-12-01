#!/usr/bin/env python3
"""Jednorázové stažení vybraných low-poly modelů (GLB) z poly.pizza do assets/models/.

Jen standardní knihovna. Spouštět z kořene projektu (v Dockeru: pp-dev):
    python tools/fetch_models.py            # stáhne MODELS, zapíše assets/models + MANIFEST.json
    python tools/fetch_models.py --probe ID [ID...]   # jen stáhne a vypíše statistiky (nic nekopíruje)

Zdroj: stránka modelu https://poly.pizza/m/<ID> -> odkaz static.poly.pizza/<uuid>.glb.
Surové soubory jdou do .cache/models_raw/ (necommituje se). Do assets/models/ se kopírují
jen vybrané modely (každý do 1,5 MB, celkem do 6 MB). Autor a licence se ověřují z textu stránky.
"""
import hashlib
import html
import json
import os
import re
import struct
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, ".cache", "models_raw")
OUT = os.path.join(ROOT, "assets", "models")
DATE = "2026-12-01"
MAX_ONE = 1536 * 1024
MAX_ALL = 6 * 1024 * 1024
CC0 = "CC0 1.0 (Public Domain, podle stránky poly.pizza)"

# type: jméno cílového souboru (assets/models/<type>.glb); id: poly.pizza; author: očekávaný autor
CCBY = "CC BY 3.0 (podle stránky poly.pizza: Creative Commons Attribution)"
QN = "Quaternius"
MODELS = [
    {"type": "tank", "id": "jWS1CLA0RO", "author": QN, "license": CC0, "note": "Animated Tanks Pack, tank 3; věž Tank_Turret, hlaveň Tank_Gun"},
    {"type": "htank", "id": "uYHpj7lz1J", "author": QN, "license": CC0, "note": "Animated Tanks Pack, těžký tank; věž Tank_Turret, hlaveň Tank_Gun"},
    {"type": "scout", "id": "xsMtZhBkxL", "author": QN, "license": CC0, "note": "SUV jako průzkumný vůz; kola jako samostatné uzly"},
    {"type": "truck", "id": "cXw6oiFtZ8", "author": QN, "license": CC0, "note": "nákladní auto, podvozek sběrače; materiál Atlas = textura"},
    {"type": "heli", "id": "EQJ2MECUbx", "author": "kazuma", "license": CC0, "note": "jeden mesh bez rotoru; rotory je nutné doplnit z primitiv (Quaternius vrtulník na poly.pizza není)"},
    {"type": "drone", "id": "DNbUoMtG3H", "author": "NateGazzard", "license": CCBY, "note": "CC BY: nutné uvést autora (NateGazzard) ve hře/LICENSES.md; rotory Rotor_FL/FR/BL/BR; materiál ColourPalette = textura"},
    {"type": "soldier", "id": "Btfn3G5Xv4", "author": QN, "license": CC0, "note": "SWAT, animovaná postava (24 klipů); nad 1,5 MB jen těsně, klipy jdou ořezat"},
]


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (fetch-models)"})
    for pokus in range(1, 5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
            return b if binary else b.decode("utf-8", "replace")
        except Exception as e:  # nestabilní síť: zkusit znovu
            print("  pokus %d selhal: %s" % (pokus, e))
            time.sleep(2 * pokus)
    raise SystemExit("CHYBA: stažení selhalo: " + url)


def page_info(mid):
    page = "https://poly.pizza/m/" + mid
    h = get(page)
    g = re.search(r"https://static\.poly\.pizza/([0-9a-f-]{36})\.glb", h)
    if not g:
        raise SystemExit("CHYBA: na stránce %s není odkaz na GLB" % page)
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    t = re.sub(r"<[^>]+>", "|", t)
    t = html.unescape(re.sub(r"[|\s]+", " ", t))
    ti = re.search(r'og:title" content="([^"]*)', h)
    m = re.search(r"Download (.*?) \d+ Comments", t)
    info = m.group(1) if m else ""
    au = re.search(r"Free Model By (.+)$", html.unescape(ti.group(1))) if ti else None
    return {
        "page": page,
        "url": "https://static.poly.pizza/%s.glb" % g.group(1),
        "title": html.unescape(ti.group(1)) if ti else "",
        "author": au.group(1).strip() if au else "",
        "info": info,
        "cc0": "Public Domain (CC0)" in info,
        "ccby": "Creative Commons Attribution" in info or "CC-BY" in info,
    }


def parse_glb(b):
    """Vrátí (json, bin). Vyhodí ValueError, když to není glTF binárka."""
    if len(b) < 20 or b[:4] != b"glTF":
        raise ValueError("chybí magic glTF")
    ver, ln = struct.unpack("<II", b[4:12])
    if ver != 2 or ln != len(b):
        raise ValueError("verze/délka nesedí (%d, %d != %d)" % (ver, ln, len(b)))
    off = 12
    js = bn = None
    while off + 8 <= len(b):
        cl, ct = struct.unpack("<II", b[off:off + 8])
        data = b[off + 8:off + 8 + cl]
        if ct == 0x4E4F534A:
            js = json.loads(data.decode("utf-8"))
        elif ct == 0x004E4942:
            bn = data
        off += 8 + cl + (-cl % 4) * 0
    if js is None:
        raise ValueError("chybí JSON chunk")
    return js, bn


def stats(js):
    """Počet trojúhelníků (instance uzlů scény), jména animací, uzlů a materiálů."""
    acc = js.get("accessors", [])
    meshes = js.get("meshes", [])
    nodes = js.get("nodes", [])

    def mesh_tris(mi):
        n = 0
        for pr in meshes[mi].get("primitives", []):
            if pr.get("mode", 4) != 4:
                continue
            if "indices" in pr:
                n += acc[pr["indices"]]["count"] // 3
            else:
                n += acc[pr["attributes"]["POSITION"]]["count"] // 3
        return n

    tris = 0
    seen = set()

    def walk(i):
        nonlocal tris
        if i in seen:
            return
        seen.add(i)
        nd = nodes[i]
        if "mesh" in nd:
            tris += mesh_tris(nd["mesh"])
        for c in nd.get("children", []):
            walk(c)

    scenes = js.get("scenes", [])
    for r in (scenes[js.get("scene", 0)].get("nodes", []) if scenes else range(len(nodes))):
        walk(r)
    return {
        "triangles": tris,
        "animations": [a.get("name", "anim%d" % i) for i, a in enumerate(js.get("animations", []))],
        "node_names": [n.get("name", "") for n in nodes if n.get("name")],
        "material_names": [m.get("name", "") for m in js.get("materials", [])],
        "skinned": bool(js.get("skins")),
        "textures": len(js.get("images", [])),
    }


def download(mid):
    info = page_info(mid)
    os.makedirs(RAW, exist_ok=True)
    p = os.path.join(RAW, mid + ".glb")
    b = get(info["url"], True)
    try:
        js, _ = parse_glb(b)
    except ValueError as e:
        raise SystemExit("CHYBA: %s není glTF binárka: %s" % (mid, e))
    with open(p, "wb") as f:
        f.write(b)
    return info, b, js


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--probe":
        for mid in sys.argv[2:]:
            info, b, js = download(mid)
            st = stats(js)
            print("== %s | %s | %s | %s" % (mid, info["title"], "CC0" if info["cc0"] else info["info"][-60:], info["page"]))
            print("   %d B, %d trojúhelníků, skinned=%s, textur=%d" % (len(b), st["triangles"], st["skinned"], st["textures"]))
            print("   animace:", st["animations"])
            print("   uzly (%d):" % len(st["node_names"]), st["node_names"][:14])
            print("   materiály:", st["material_names"])
        return
    if not MODELS:
        raise SystemExit("CHYBA: MODELS je prázdné")
    os.makedirs(OUT, exist_ok=True)
    manifest = {"generated": DATE, "files": []}
    total = 0
    for mdl in MODELS:
        info, b, js = download(mdl["id"])
        if info["author"] != mdl["author"]:
            raise SystemExit("CHYBA: autor %r != %r (%s)" % (info["author"], mdl["author"], mdl["id"]))
        if (mdl["license"] == CC0 and not info["cc0"]) or (mdl["license"] == CCBY and not info["ccby"]):
            raise SystemExit("CHYBA: licence %s nesedí se stránkou: %s" % (mdl["id"], info["info"]))
        if len(b) > MAX_ONE:
            raise SystemExit("CHYBA: %s má %d B (limit %d)" % (mdl["type"], len(b), MAX_ONE))
        total += len(b)
        if total > MAX_ALL:
            raise SystemExit("CHYBA: celkem nad %d B" % MAX_ALL)
        st = stats(js)
        with open(os.path.join(OUT, mdl["type"] + ".glb"), "wb") as f:
            f.write(b)
        e = {
            "file": mdl["type"] + ".glb",
            "source_url": info["url"],
            "source_page": info["page"],
            "title": info["title"],
            "author": info["author"],
            "license": mdl["license"],
            "downloaded": DATE,
            "sha256": hashlib.sha256(b).hexdigest(),
            "size": len(b),
            "triangles": st["triangles"],
            "animations": st["animations"],
            "node_names": st["node_names"],
            "material_names": st["material_names"],
        }
        if mdl.get("note"):
            e["note"] = mdl["note"]
        manifest["files"].append(e)
        print("%-10s %7d B %6d tri  %s" % (mdl["type"], len(b), st["triangles"], info["page"]))
    with open(os.path.join(OUT, "MANIFEST.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("celkem %d souborů, %.2f MB" % (len(MODELS), total / 1048576))


if __name__ == "__main__":
    main()
