#!/usr/bin/env python3
"""Jednorázové stažení jednorázových zvuků (CC0) a převod do beta2/assets/sounds/ (mono Ogg Opus).

Jen standardní knihovna + ffmpeg (s libopus). Spouštět z kořene projektu:
    python3 tools/fetch_sounds.py            # stáhne balíky, vybere zvuky, převede, zapíše MANIFEST.json + CREDITS.md
    python3 tools/fetch_sounds.py --check    # offline kontrola hotových souborů proti MANIFEST.json (velikosti, sha256, licence)
    python3 tools/fetch_sounds.py --list     # vypíše výběr

Zdroje (vše CC0, licence se ověřuje na stránce balíku v den stažení a zapisuje do MANIFEST):
  Kenney Interface Sounds, Impact Sounds, Sci-fi Sounds (kenney.nl),
  OpenGameArt: 150 Combat Sound Effects (untamedpixels, kolekce více CC0 autorů, LICENSES.txt v archivu),
               The Free Firearm Sound Library (Ben Jaszczak a spol., .7z, rozbalí se bsdtar; bez něj se balík přeskočí).
Archivy se stahují do .cache/sounds_src/<balík>/ (gitignored), rozbalují se zipfile s ochranou proti ../ cestám, nic se nespouští.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, ".cache", "sounds_src")
OUT = os.path.join(ROOT, "beta2", "assets", "sounds")
MAX_ONE = 200 * 1024
MAX_ALL = 3 * 1024 * 1024
LICENSE = "CC0 1.0 (Public Domain)"
UA = "Mozilla/5.0 (fetch-sounds)"

PACKS = {
    "kenney-interface": {"name": "Kenney Interface Sounds", "author": "Kenney (www.kenney.nl)", "page": "https://kenney.nl/assets/interface-sounds",
                         "kenney": "interface-sounds", "root": "Audio/"},
    "kenney-impact": {"name": "Kenney Impact Sounds", "author": "Kenney (www.kenney.nl)", "page": "https://kenney.nl/assets/impact-sounds",
                      "kenney": "impact-sounds", "root": "Audio/"},
    "kenney-scifi": {"name": "Kenney Sci-fi Sounds", "author": "Kenney (www.kenney.nl)", "page": "https://kenney.nl/assets/sci-fi-sounds",
                     "kenney": "sci-fi-sounds", "root": "Audio/"},
    "oga-150": {"name": "150 Combat Sound Effects", "author": "untamedpixels (kolekce: CoMiGo, Kenney, Kronbits, lentikula)",
                "page": "https://opengameart.org/content/150-combat-sound-effects",
                "file": "https://opengameart.org/sites/default/files/150gameeffectsounds.zip", "root": ""},
    "oga-firearm": {"name": "The Free Firearm Sound Library", "author": "Ben Jaszczak, Brian Nelson, Kevin Heras, Matthew Nanney (freefirearmsfx.com)",
                    "page": "https://opengameart.org/content/the-free-firearm-sound-library",
                    "file": "https://opengameart.org/sites/default/files/Prepared%20SFX%20Library.7z", "root": "Prepared SFX Library/"},
}

# id, balík, soubor v balíku (relativně k root), volby: max = nejvýše s, gain = dB navíc, ar = vzorkovací frekvence, fade = ms
S = []


def add(i, pack, member, **kw):
    S.append(dict(id=i, pack=pack, member=member, **kw))


# --- UI ---
add("ui_click", "kenney-interface", "click_002.ogg", gain=-2)
add("ui_sel", "kenney-interface", "select_001.ogg", gain=-4)
add("ui_cmd", "kenney-interface", "tick_002.ogg", gain=-2)
add("ui_ok", "kenney-interface", "confirmation_001.ogg", gain=-3)
add("ui_ready", "kenney-interface", "confirmation_003.ogg", gain=-3)
add("ui_err", "kenney-interface", "error_004.ogg", gain=-2)
add("alarm1", "kenney-impact", "impactBell_heavy_000.ogg", gain=-4, max=1.4, fade=200)
add("alarm2", "kenney-impact", "impactBell_heavy_002.ogg", gain=-4, max=1.4, fade=200)
# --- kroky, stavba, zásahy budov ---
add("step1", "kenney-impact", "footstep_concrete_000.ogg", gain=-8)
add("step2", "kenney-impact", "footstep_concrete_002.ogg", gain=-8)
add("step3", "kenney-impact", "footstep_grass_001.ogg", gain=-8, max=0.4)
add("build1", "kenney-impact", "impactMining_000.ogg", gain=-4, max=0.7)
add("build2", "kenney-impact", "impactMetal_heavy_001.ogg", gain=-4)
add("build3", "kenney-impact", "impactWood_heavy_001.ogg", gain=-4)
add("hit_b1", "kenney-impact", "impactPlate_heavy_000.ogg", gain=-2)
add("hit_b2", "kenney-impact", "impactPlate_heavy_003.ogg", gain=-2)
# --- výbuchy ---
add("boom_s1", "kenney-scifi", "explosionCrunch_000.ogg", ar=24000)
add("boom_s2", "kenney-scifi", "explosionCrunch_002.ogg", ar=24000, max=1.0)
add("boom_l1", "kenney-scifi", "explosionCrunch_003.ogg", ar=22050)
add("boom_l2", "kenney-scifi", "lowFrequency_explosion_001.ogg", ar=22050)
add("collapse1", "kenney-scifi", "lowFrequency_explosion_000.ogg", ar=22050, fade=400)
add("collapse2", "kenney-scifi", "explosionCrunch_004.ogg", ar=22050, fade=300)
add("glass1", "oga-150", "03_explosions_destruction/BreakGlass_01_s01.wav", gain=-3)
# --- raketa ---
add("rocket1", "kenney-scifi", "thrusterFire_000.ogg", ar=24000, max=1.3, fade=350, gain=-6, skip=0.6)
add("rocket2", "kenney-scifi", "thrusterFire_002.ogg", ar=24000, max=1.3, fade=350, gain=-6, skip=0.6)
# --- střelba (Free Firearm Sound Library: nahrávky jsou delší sekvence, bere se první výstřel, ořez max) ---
add("rifle1", "oga-firearm", "Mosin Nagant/M_21P.wav", max=0.7, fade=120)
add("rifle2", "oga-firearm", "SKS/U_14P.wav", max=0.6, fade=100)
add("rifle3", "oga-firearm", "AR-15/D_32P.wav", max=0.6, fade=100)
add("rifle4", "oga-firearm", "1917/B_24P.wav", max=0.7, fade=120)
add("mg1", "oga-firearm", "AK-47/C_28P.wav", max=0.35, fade=80)
add("mg2", "oga-firearm", "PPSh/P_30P.wav", max=0.3, fade=70)
add("mg3", "oga-firearm", "Carl Gustav M45/G_31P.wav", max=0.3, fade=70)
# dělo tanku: těžká puška zpomalená (hlubší, delší dozvuk)
add("cannon1", "oga-firearm", "1917/B_16P.wav", ar=24000, max=1.3, fade=300, slow=0.5, gain=-1)
add("cannon2", "oga-firearm", "Mosin Nagant/M_26P.wav", ar=24000, max=1.3, fade=300, slow=0.45, gain=-1)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def get(url, binary=True, referer=None, timeout=300):
    h = {"User-Agent": UA}
    if referer:
        h["Referer"] = referer
    req = urllib.request.Request(url, headers=h)
    for pokus in range(1, 4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
            return b if binary else b.decode("utf-8", "replace")
        except Exception as e:  # nestabilní síť: zkusit znovu
            print("  pokus %d selhal: %s" % (pokus, e))
            time.sleep(2 * pokus)
    raise SystemExit("CHYBA: stažení selhalo: " + url)


def safe_unzip(zp, dest):
    os.makedirs(dest, exist_ok=True)
    base = os.path.realpath(dest)
    with zipfile.ZipFile(zp) as z:
        for i in z.infolist():
            t = os.path.realpath(os.path.join(dest, i.filename))
            if t != base and not t.startswith(base + os.sep):
                raise SystemExit("CHYBA: nebezpečná cesta v archivu: " + i.filename)
            if i.is_dir():
                os.makedirs(t, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(t), exist_ok=True)
                with open(t, "wb") as f:
                    f.write(z.read(i))


def verify_license(key, pk):
    """Licenci ověří na stránce balíku (v den stažení); vrátí text důkazu."""
    html = get(pk["page"], False)
    if "creativecommons.org/publicdomain/zero" not in html:
        raise SystemExit("CHYBA: stránka %s neuvádí CC0" % pk["page"])
    if key.startswith("oga") and not re.search(r"license-name'>CC0<", html):
        raise SystemExit("CHYBA: OGA stránka %s nemá štítek CC0" % pk["page"])
    return html


def fetch_pack(key, need):
    """Připraví rozbalený balík v .cache/sounds_src/<key>/x. Vrací cestu k root nebo None, když nejde."""
    pk = PACKS[key]
    d = os.path.join(SRC, key)
    x = os.path.join(d, "x")
    os.makedirs(d, exist_ok=True)
    marker = os.path.join(d, "LICENSE_OK")
    if not os.path.exists(marker):
        verify_license(key, pk)
        open(marker, "w").write(time.strftime("%Y-%m-%d"))
    if key.startswith("kenney"):
        zp = os.path.join(d, pk["kenney"] + ".zip")
        if not zipfile.is_zipfile(zp):
            dlid = ("assets/" + pk["kenney"]).encode().hex()
            j = json.loads(get("https://kenney.nl/download-link/" + dlid, False, referer=pk["page"]))
            if "url" not in j:
                raise SystemExit("CHYBA: odkaz ke stažení nevrátil URL: %r" % j)
            open(zp, "wb").write(get(j["url"]))
            if not zipfile.is_zipfile(zp):
                raise SystemExit("CHYBA: stažený soubor není zip")
        if not os.path.isdir(x):
            safe_unzip(zp, x)
    elif pk["file"].endswith(".zip"):
        zp = os.path.join(d, "pack.zip")
        if not zipfile.is_zipfile(zp):
            open(zp, "wb").write(get(pk["file"], timeout=900))
            if not zipfile.is_zipfile(zp):
                raise SystemExit("CHYBA: stažený soubor není zip (nedokončené stažení?)")
        if not os.path.isdir(x):
            safe_unzip(zp, x)
    else:  # .7z: jen bsdtar, jen potřebné soubory
        zp = os.path.join(d, "pack.7z")
        if not os.path.exists(zp):
            open(zp, "wb").write(get(pk["file"], timeout=1800))
        bt = shutil.which("bsdtar")
        if not bt:
            print("  UPOZORNĚNÍ: bsdtar chybí, balík %s se přeskakuje" % key)
            return None
        os.makedirs(x, exist_ok=True)
        subprocess.run([bt, "-xf", zp, "-C", x] + [pk["root"] + m for m in sorted(set(need))], check=True)
    return os.path.join(x, pk["root"])


def probe_dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def convert(src, dst, sp):
    ar = sp.get("ar", 32000)
    tmp = tempfile.mkdtemp(prefix="snd_")
    try:
        t1 = os.path.join(tmp, "a.wav")
        flt = []
        if sp.get("slow"):   # zpomalení = nižší tón i delší trvání
            flt.append("asetrate=%d,aresample=%d" % (int(sp.get("sr", 96000) * sp["slow"]), 48000))
        if sp.get("skip"):
            flt.append("atrim=start=%s,asetpts=PTS-STARTPTS" % sp["skip"])
        flt += ["silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.004",
                "areverse", "silenceremove=start_periods=1:start_threshold=-52dB:start_silence=0.01", "areverse"]
        if sp.get("max"):
            flt.append("atrim=end=%s" % sp["max"])
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ac", "1", "-af", ",".join(flt), "-ar", str(ar), t1], check=True)
        dur = probe_dur(t1)
        fade = sp.get("fade", 15) / 1000.0
        fade = min(fade, dur * 0.8)
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", t1, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
        m = re.search(r"max_volume: (-?[\d.]+) dB", r.stderr)
        peak = float(m.group(1)) if m else 0.0
        g = -1.0 - peak + sp.get("gain", 0)
        af = "volume=%sdB,afade=t=out:st=%.4f:d=%.4f" % (round(g, 2), max(0, dur - fade), fade)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", t1, "-af", af, "-c:a", "libopus", "-b:a", "40k", "-vbr", "on",
                        "-application", "audio", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact", dst], check=True)
        return probe_dur(dst)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def credits(files, packs):
    L = ["# Zvuky: zdroje a licence", "",
         "Všechny zvuky ve složce jsou **CC0 1.0** (Public Domain), atribuce není povinná, uvádíme ji pro dohledatelnost.",
         "Převedeno na mono Ogg Opus (ořez ticha, normalizace), původní soubory jsou v `MANIFEST.json`.", ""]
    for key in packs:
        pk = PACKS[key]
        L.append("- **%s** – %s. %s" % (pk["name"], pk["author"], pk["page"]))
    L += ["", "Balík „150 Combat Sound Effects“ je kolekce CC0 zdrojů: Kenney (Impact Sounds, RPG Audio, Sci-fi Sounds),",
          "CoMiGo (Bleeps and Bloops), Kronbits (200 Free SFX), lentikula (Sci-Fi Weapon Shots a Spell Impacts); podle LICENSES.txt v archivu všechny CC0.", ""]
    return "\n".join(L)


def run():
    if not shutil.which("ffmpeg"):
        raise SystemExit("CHYBA: chybí ffmpeg")
    os.makedirs(OUT, exist_ok=True)
    need = {}
    for sp in S:
        need.setdefault(sp["pack"], []).append(sp["member"])
    roots = {}
    for key in PACKS:
        if key in need:
            roots[key] = fetch_pack(key, need[key])
    day = time.strftime("%Y-%m-%d")
    files, used = [], []
    for sp in S:
        root = roots.get(sp["pack"])
        if not root:
            print("  PŘESKOČENO (balík chybí): " + sp["id"])
            continue
        src = os.path.join(root, sp["member"])
        if not os.path.exists(src):
            raise SystemExit("CHYBA: v balíku chybí " + sp["member"])
        dst = os.path.join(OUT, sp["id"] + ".ogg")
        dur = convert(src, dst, sp)
        b = open(dst, "rb").read()
        if len(b) > MAX_ONE:
            raise SystemExit("CHYBA: %s má %d B (limit %d)" % (sp["id"], len(b), MAX_ONE))
        pk = PACKS[sp["pack"]]
        if sp["pack"] not in used:
            used.append(sp["pack"])
        files.append({"file": sp["id"] + ".ogg", "size": len(b), "sha256": sha(b), "duration_s": round(dur, 3),
                      "source_pack": pk["name"], "source_url": pk["page"], "author": pk["author"],
                      "original": sp["member"], "license": "CC0"})
        print("  %-10s %6d B  %.2f s  <- %s" % (sp["id"], len(b), dur, sp["member"]))
    total = sum(f["size"] for f in files)
    if total > MAX_ALL:
        raise SystemExit("CHYBA: celkem %d B (limit %d)" % (total, MAX_ALL))
    man = {"generator": "tools/fetch_sounds.py", "date": day, "license": LICENSE,
           "format": "Ogg Opus, mono, libopus 40 kbit/s, vstup 22,05-32 kHz", "total_bytes": total, "files": files}
    json.dump(man, open(os.path.join(OUT, "MANIFEST.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(OUT, "CREDITS.md"), "w", encoding="utf-8").write(credits(files, used))
    print("Hotovo: %d souborů, %.2f MB" % (len(files), total / 1048576))


def check():
    errs = []
    mp = os.path.join(OUT, "MANIFEST.json")
    m = json.load(open(mp, encoding="utf-8"))
    listed = {f["file"] for f in m["files"]}
    present = {f for f in os.listdir(OUT) if f.endswith(".ogg")}
    errs += ["chybí soubor: " + x for x in sorted(listed - present)]
    errs += ["soubor navíc: " + x for x in sorted(present - listed)]
    total = 0
    for f in m["files"]:
        p = os.path.join(OUT, f["file"])
        if not os.path.exists(p):
            continue
        b = open(p, "rb").read()
        total += len(b)
        if sha(b) != f["sha256"]:
            errs.append("sha256 nesedí: " + f["file"])
        if len(b) != f["size"]:
            errs.append("velikost nesedí: " + f["file"])
        if len(b) > MAX_ONE:
            errs.append("soubor nad 200 kB: " + f["file"])
        if f.get("license") != "CC0":
            errs.append("licence není CC0: " + f["file"])
        if not f.get("source_url", "").startswith("https://") or not f.get("author") or not f.get("original"):
            errs.append("neúplný zdroj: " + f["file"])
        if b[:4] != b"OggS":
            errs.append("není Ogg: " + f["file"])
    if total > MAX_ALL:
        errs.append("celkem nad 3 MB: %d" % total)
    if not os.path.exists(os.path.join(OUT, "CREDITS.md")):
        errs.append("chybí CREDITS.md")
    print("beta2/assets/sounds: %d souborů, %.2f MB" % (len(listed), total / 1048576))
    for e in errs:
        print("CHYBA:", e)
    return 1 if errs else 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(check())
    if "--list" in sys.argv:
        for sp in S:
            print(sp["id"], sp["pack"], sp["member"])
        sys.exit(0)
    run()
