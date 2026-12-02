#!/usr/bin/env python3
"""Jednorázové stažení vybraných low-poly stromů a keřů z Kenney Nature Kit (CC0) do assets/models/nature/.

Jen standardní knihovna. Spouštět z kořene projektu (v Dockeru: pp-dev):
    python tools/fetch_nature.py            # stáhne kit, vybere modely, zapíše assets/models/nature + MANIFEST.json
    python tools/fetch_nature.py --list     # vypíše všechny stromy/keře z kitu (trojúhelníky, materiály)

Zdroj: https://kenney.nl/assets/nature-kit (v2.1, 29. 4. 2020, CC0). Oficiální zip se bere přes stejný
odkaz, který používá tlačítko "Continue without donating" na stránce (kenney.nl/download-link/<id>, chce Referer).
Zip a rozbalené soubory zůstávají v .cache/nature_raw/ (necommituje se), do repa jdou jen vybrané GLB.
Suché stromy kit nemá: vznikají odebráním listů (materiál leafs*) z listnatých stromů a přebalením GLB.
"""
import hashlib
import json
import os
import struct
import sys
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, ".cache", "nature_raw")
OUT = os.path.join(ROOT, "assets", "models", "nature")
DATE = "2026-12-02"
PAGE = "https://kenney.nl/assets/nature-kit"
DLID = "6173736574732f6e61747572652d6b6974"  # hex("assets/nature-kit")
MAX_ONE = 64 * 1024
MAX_ALL = 1024 * 1024
MAX_TRI = 400
LICENSE = "CC0 1.0 (Public Domain)"
PREFIX = "Models/GLTF format/"

# id: jméno cílového souboru; src: soubor v kitu; kind: leaf|conifer|bush|dead; strip: odebrat materiály s tímto prefixem
MODELS = [
    {"id": "leaf_oak", "src": "tree_oak", "kind": "leaf", "note": "dub: široká koruna s kořenovými náběhy"},
    {"id": "leaf_default", "src": "tree_default", "kind": "leaf", "note": "klasický strom: oválná koruna na štíhlém kmeni"},
    {"id": "leaf_fat", "src": "tree_fat", "kind": "leaf", "note": "kompaktní kuželovitá koruna, nejlevnější (50 tri)"},
    {"id": "conifer_tall", "src": "tree_pineTallC", "kind": "conifer", "note": "vysoká štíhlá borovice/smrk"},
    {"id": "conifer_round", "src": "tree_pineRoundD", "kind": "conifer", "note": "plnější smrk s patrovitými větvemi"},
    {"id": "bush_large", "src": "plant_bushLarge", "kind": "bush", "note": "keř z listových plátů (60 tri), dvojitá strana nutná"},
    {"id": "bush_small", "src": "plant_bush", "kind": "bush", "note": "menší keř (32 tri), dvojitá strana nutná"},
    {"id": "dead_thin", "src": "tree_thin", "kind": "dead", "strip": "leafs", "note": "suchý strom: kmen s větvemi z tree_thin bez listů"},
]


def get(url, binary=True, referer=None):
    h = {"User-Agent": "Mozilla/5.0 (fetch-nature)"}
    if referer:
        h["Referer"] = referer
    req = urllib.request.Request(url, headers=h)
    for pokus in range(1, 5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                b = r.read()
            return b if binary else b.decode("utf-8", "replace")
        except Exception as e:  # nestabilní síť: zkusit znovu
            print("  pokus %d selhal: %s" % (pokus, e))
            time.sleep(2 * pokus)
    raise SystemExit("CHYBA: stažení selhalo: " + url)


def fetch_zip():
    os.makedirs(RAW, exist_ok=True)
    p = os.path.join(RAW, "nature-kit.zip")
    if os.path.exists(p) and zipfile.is_zipfile(p):
        return p
    page = get(PAGE, False)
    if "creativecommons.org/publicdomain/zero" not in page:
        raise SystemExit("CHYBA: stránka kitu neuvádí CC0")
    j = json.loads(get("https://kenney.nl/download-link/" + DLID, False, referer=PAGE))
    if "url" not in j:
        raise SystemExit("CHYBA: odkaz ke stažení nevrátil URL: %r" % j)
    with open(p, "wb") as f:
        f.write(get(j["url"]))
    if not zipfile.is_zipfile(p):
        raise SystemExit("CHYBA: stažený soubor není zip")
    return p


def parse_glb(b):
    if len(b) < 20 or b[:4] != b"glTF":
        raise ValueError("chybí magic glTF")
    ver, ln = struct.unpack("<II", b[4:12])
    if ver != 2 or ln != len(b):
        raise ValueError("verze/délka nesedí")
    off, js, bn = 12, None, b""
    while off + 8 <= len(b):
        cl, ct = struct.unpack("<II", b[off:off + 8])
        data = b[off + 8:off + 8 + cl]
        if ct == 0x4E4F534A:
            js = json.loads(data.decode("utf-8"))
        elif ct == 0x004E4942:
            bn = data
        off += 8 + cl
    if js is None:
        raise ValueError("chybí JSON chunk")
    return js, bn


def build_glb(js, bn):
    j = json.dumps(js, separators=(",", ":")).encode("utf-8")
    j += b" " * (-len(j) % 4)
    bn = bn + b"\0" * (-len(bn) % 4)
    total = 12 + 8 + len(j) + 8 + len(bn)
    return (b"glTF" + struct.pack("<II", 2, total) + struct.pack("<II", len(j), 0x4E4F534A) + j
            + struct.pack("<II", len(bn), 0x004E4942) + bn)


def strip_materials(js, bn, prefix):
    """Odebere primitiva s materiálem jména prefix* a přebalí buffer jen s použitými daty."""
    for k in ("images", "textures", "animations", "skins", "samplers"):
        if js.get(k):
            raise SystemExit("CHYBA: strip nepodporuje " + k)
    mats = js.get("materials", [])
    drop = {i for i, m in enumerate(mats) if m.get("name", "").startswith(prefix)}
    if not drop:
        raise SystemExit("CHYBA: materiál %s* v modelu není" % prefix)
    for m in js["meshes"]:
        m["primitives"] = [p for p in m["primitives"] if p.get("material") not in drop]
    keep_m = [i for i in range(len(mats)) if i not in drop]
    mmap = {o: n for n, o in enumerate(keep_m)}
    for m in js["meshes"]:
        for p in m["primitives"]:
            if "material" in p:
                p["material"] = mmap[p["material"]]
    js["materials"] = [mats[i] for i in keep_m]
    # přebalení: jen použité akcesory a jejich bufferViews
    used = []
    for m in js["meshes"]:
        for p in m["primitives"]:
            used += list(p["attributes"].values())
            if "indices" in p:
                used.append(p["indices"])
    used = sorted(set(used))
    amap = {o: n for n, o in enumerate(used)}
    out, views, newv, vmap = b"", [], [], {}
    for o in used:
        a = js["accessors"][o]
        if "sparse" in a:
            raise SystemExit("CHYBA: sparse akcesor")
        bv = a["bufferView"]
        if bv not in vmap:
            v = dict(js["bufferViews"][bv])
            data = bn[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
            out += b"\0" * (-len(out) % 4)
            v["byteOffset"] = len(out)
            v["buffer"] = 0
            out += data
            vmap[bv] = len(newv)
            newv.append(v)
        a2 = dict(a)
        a2["bufferView"] = vmap[bv]
        views.append(a2)
    js["accessors"], js["bufferViews"] = views, newv
    for m in js["meshes"]:
        for p in m["primitives"]:
            p["attributes"] = {k: amap[v] for k, v in p["attributes"].items()}
            if "indices" in p:
                p["indices"] = amap[p["indices"]]
    js["buffers"] = [{"byteLength": len(out)}]
    return js, out


def stats(js):
    acc, meshes, nodes = js.get("accessors", []), js.get("meshes", []), js.get("nodes", [])
    tris, seen = 0, set()

    def walk(i):
        nonlocal tris
        if i in seen:
            return
        seen.add(i)
        nd = nodes[i]
        if "mesh" in nd:
            for pr in meshes[nd["mesh"]].get("primitives", []):
                if pr.get("mode", 4) == 4:
                    tris += (acc[pr["indices"]]["count"] if "indices" in pr else acc[pr["attributes"]["POSITION"]]["count"]) // 3
        for c in nd.get("children", []):
            walk(c)

    sc = js.get("scenes", [])
    for r in (sc[js.get("scene", 0)].get("nodes", []) if sc else range(len(nodes))):
        walk(r)
    return tris


def bbox(js):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for m in js["meshes"]:
        for p in m["primitives"]:
            a = js["accessors"][p["attributes"]["POSITION"]]
            for i in range(3):
                lo[i], hi[i] = min(lo[i], a["min"][i]), max(hi[i], a["max"][i])
    return [round(x, 3) for x in lo], [round(x, 3) for x in hi]


def main():
    zp = fetch_zip()
    z = zipfile.ZipFile(zp)
    lic = z.read("License.txt").decode("utf-8", "replace")
    if "Creative Commons Zero" not in lic or "Kenney" not in lic:
        raise SystemExit("CHYBA: License.txt v zipu není CC0 od Kenneyho")
    zsha = hashlib.sha256(open(zp, "rb").read()).hexdigest()
    if "--list" in sys.argv:
        for n in sorted(z.namelist()):
            if n.startswith(PREFIX) and n.endswith(".glb") and any(k in n for k in ("tree", "plant", "stump")):
                js, _ = parse_glb(z.read(n))
                print("%-40s %4d tri  %s" % (os.path.basename(n), stats(js), [m.get("name") for m in js.get("materials", [])]))
        return
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".glb"):
            os.remove(os.path.join(OUT, f))
    manifest = {"generated": DATE, "source_page": PAGE, "kit": "Kenney Nature Kit 2.1 (29. 4. 2020)", "zip_sha256": zsha, "files": []}
    total = 0
    for mdl in MODELS:
        src = PREFIX + mdl["src"] + ".glb"
        b = z.read(src)
        js, bn = parse_glb(b)
        orig_sha = hashlib.sha256(b).hexdigest()
        if mdl.get("strip"):
            js, bn = strip_materials(js, bn, mdl["strip"])
            b = build_glb(js, bn)
        tris = stats(js)
        if tris > MAX_TRI:
            raise SystemExit("CHYBA: %s má %d tri (limit %d)" % (mdl["id"], tris, MAX_TRI))
        if len(b) > MAX_ONE:
            raise SystemExit("CHYBA: %s má %d B (limit %d)" % (mdl["id"], len(b), MAX_ONE))
        total += len(b)
        if total > MAX_ALL:
            raise SystemExit("CHYBA: celkem nad %d B" % MAX_ALL)
        with open(os.path.join(OUT, mdl["id"] + ".glb"), "wb") as f:
            f.write(b)
        lo, hi = bbox(js)
        e = {
            "file": mdl["id"] + ".glb",
            "kind": mdl["kind"],
            "source_url": PAGE,
            "source_page": PAGE,
            "source_file": src,
            "source_sha256": orig_sha,
            "modified": bool(mdl.get("strip")),
            "title": mdl["src"],
            "author": "Kenney",
            "license": LICENSE,
            "downloaded": DATE,
            "sha256": hashlib.sha256(b).hexdigest(),
            "size": len(b),
            "triangles": tris,
            "bbox_min": lo,
            "bbox_max": hi,
            "node_names": [n.get("name", "") for n in js.get("nodes", []) if n.get("name")],
            "material_names": [m.get("name", "") for m in js.get("materials", [])],
            "materials": [{"name": m.get("name", ""), "color": m.get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1]),
                           "doubleSided": bool(m.get("doubleSided"))} for m in js.get("materials", [])],
            "note": mdl["note"],
        }
        manifest["files"].append(e)
        print("%-14s %-8s %6d B %4d tri  %s" % (mdl["id"], mdl["kind"], len(b), tris, [m["name"] for m in e["materials"]]))
    with open(os.path.join(OUT, "MANIFEST.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("celkem %d souborů, %.1f kB" % (len(MODELS), total / 1024))


if __name__ == "__main__":
    main()
