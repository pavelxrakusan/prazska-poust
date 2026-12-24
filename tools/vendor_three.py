#!/usr/bin/env python3
"""Stáhne Three.js 0.187.0 z npm, ověří integritu a uloží potřebné soubory do vendor/three-0.187.0/.
Jen standardní knihovna. Spouštět z kořene projektu (v Dockeru: pp-dev)."""
import base64
import hashlib
import io
import json
import os
import posixpath
import re
import sys
import tarfile
import time
import urllib.request

VER = "0.187.0"
META = "https://registry.npmjs.org/three/" + VER
TGZ = "https://registry.npmjs.org/three/-/three-%s.tgz" % VER
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "vendor", "three-" + VER)

JSM = "package/examples/jsm/"
START = [
    JSM + "postprocessing/" + n + ".js"
    for n in ("EffectComposer", "Pass", "RenderPass", "ShaderPass", "MaskPass", "UnrealBloomPass", "OutputPass", "GTAOPass", "SMAAPass")
] + [
    JSM + "shaders/" + n + ".js" for n in ("CopyShader", "LuminosityHighPassShader", "OutputShader", "GTAOShader", "PoissonDenoiseShader", "SMAAShader")
] + [
    JSM + "lights/SunLight.js",
    JSM + "lights/SunLightShadow.js",
    JSM + "loaders/GLTFLoader.js",
    JSM + "utils/SkeletonUtils.js",
]
IMP = re.compile(r"""(?:from|import)\s*['"](\.{1,2}/[^'"]+)['"]""")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "vendor-three/1.0"})
    for pokus in range(1, 6):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:  # nestabilní síť: zkusit znovu
            print("pokus %d selhal: %s" % (pokus, e))
            time.sleep(2 * pokus)
    die("stažení selhalo: " + url)


def die(msg):
    print("CHYBA:", msg)
    sys.exit(1)


meta = json.loads(get(META))
integrity = meta["dist"]["integrity"]
if not integrity.startswith("sha512-"):
    die("neočekávaný formát integrity: " + integrity)
data = get(TGZ)
got = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
if got != integrity:
    die("integrita nesedí: %s != %s" % (got, integrity))
print("integrita OK", integrity[:30] + "...")

tf = tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")


def read(name):
    try:
        m = tf.getmember(name)
    except KeyError:
        die("v balíčku chybí " + name)
    if not m.isfile():
        die("není soubor: " + name)
    return tf.extractfile(m).read()


# kolekce souborů: cíl (relativně k OUT) -> bajty
files = {}
files["three.module.js"] = read("package/build/three.module.js")
files["three.core.js"] = read("package/build/three.core.js")
files["LICENSE"] = read("package/LICENSE")
if b"three.core.js" not in files["three.module.js"]:
    die("three.module.js neimportuje three.core.js")

seen = set()
queue = list(START)
while queue:
    n = queue.pop()
    if n in seen:
        continue
    if not n.startswith(JSM):
        die("import mimo examples/jsm: " + n)
    seen.add(n)
    src = read(n)
    files["addons/" + n[len(JSM):]] = src
    for rel in IMP.findall(src.decode("utf-8")):
        queue.append(posixpath.normpath(posixpath.join(posixpath.dirname(n), rel)))

# vše ověřeno, teď se zapisuje
manifest = {"version": VER, "npm_integrity": integrity, "files": {}}
for rel in sorted(files):
    p = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(files[rel])
    manifest["files"][rel] = hashlib.sha256(files[rel]).hexdigest()
with open(os.path.join(OUT, "MANIFEST.json"), "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)
    f.write("\n")
print("zapsáno %d souborů do %s" % (len(files), OUT))
