#!/usr/bin/env python3
"""Kontrola vendor/three-0.187.0: sha256 souborů z MANIFEST.json, LICENSE, velikost < 2,5 MB."""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, "vendor")
DIR = os.path.join(VENDOR, "three-0.187.0")
errors = []


def err(msg):
    errors.append(msg)
    print("CHYBA:", msg)


man_path = os.path.join(DIR, "MANIFEST.json")
if not os.path.isfile(man_path):
    err("chybí " + man_path)
else:
    with open(man_path, encoding="utf-8") as f:
        man = json.load(f)
    if man.get("version") != "0.187.0":
        err("verze v MANIFEST.json není 0.187.0")
    if not str(man.get("npm_integrity", "")).startswith("sha512-"):
        err("npm_integrity nezačíná sha512-")
    files = man.get("files", {})
    if not files:
        err("MANIFEST.json nemá žádné soubory")
    base = os.path.realpath(DIR)
    for rel, want in files.items():
        p = os.path.join(DIR, rel)
        if os.path.isabs(rel) or not os.path.realpath(p).startswith(base + os.sep):
            err("klíč mimo vendor/three-0.187.0: " + rel)
            continue
        if not os.path.isfile(p):
            err("chybí soubor " + rel)
            continue
        with open(p, "rb") as f:
            got = hashlib.sha256(f.read()).hexdigest()
        if got != want:
            err("sha256 nesedí: " + rel)
    actual = set()
    for d, _, fs in os.walk(DIR):
        for n in fs:
            r = os.path.relpath(os.path.join(d, n), DIR).replace(os.sep, "/")
            if r != "MANIFEST.json":
                actual.add(r)
    for r in sorted(actual - set(files)):
        err("soubor navíc mimo manifest: " + r)
    for r in sorted(set(files) - actual):
        err("soubor z manifestu chybí: " + r)
    if "LICENSE" not in files:
        err("v manifestu chybí LICENSE")
    for need in ("three.module.js", "three.core.js"):
        if need not in files:
            err("v manifestu chybí " + need)

if not os.path.isfile(os.path.join(DIR, "LICENSE")):
    err("chybí LICENSE")

total = 0
for d, _, fs in os.walk(VENDOR):
    for n in fs:
        total += os.path.getsize(os.path.join(d, n))
print("velikost vendor/: %d B" % total)
if total >= int(2.5 * 1024 * 1024):
    err("vendor/ je větší než 2,5 MB")

if errors:
    print("VÝSLEDEK: SELHALO (%d chyb)" % len(errors))
    sys.exit(1)
print("VÝSLEDEK: OK")
