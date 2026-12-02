# Fáze 5: věrnější mapa (výšky budov, ortofoto) – beta

**Cíl:** budovy mají skutečné výšky a terén má barvy podle ortofota. Pavel to zvolil 2026-12-02.

**Rešerše:** `docs/research/2026-12-02-vernejsi-mapa.md` (zdroje, licence, postup).

## Globální omezení
- Všechno musí unést git a GitHub Pages. Přírůstek v repu má být do 8 MB, jeden soubor do 5 MB. Zdrojová data (ZIP, GeoTIFF) zůstávají v `.cache/` a necommitují se.
- Python knihovny se instalují jen do projektu: v kontejneru `pip install --target .cache/pylib …`, na Macu `.venv`. Nic globálně.
- `map.json` se nemění. Výšky jdou do samostatného `assets/map/heights.json`, aby se licence IPR (CC BY 4.0) nemíchala s ODbL.
- Atribuce:
  - „Ortofoto © ČÚZK“,
  - „Výšky budov © IPR Praha (CC BY 4.0)“.
  Obojí jde do `assets/LICENSES.md`, `MANIFEST.json` a menu hry (Zdroje / úvodní obrazovka).
- Všechno se načítá asynchronně. Když soubor chybí, zůstane dnešní vzhled.

## Úkol A: data (jen `tools/`, `assets/map/`)
1. `tools/fetch_heights.py` stáhne výřez rastru relativních výšek IPR do `.cache/map/`. Pak udělá zonální statistiku nad polygony budov z `map.json` (pořadí `b`):
   - medián pro ploché střechy,
   - ~85. percentil pro šikmé,
   - pokrytí < 30 % = bez dat (0).
   Výstup je `assets/map/heights.json`: hlavička se sha256 `map.json` a počtem budov, výšky jako pole po 0,1 m. Na konci vypíše podíl budov bez dat a kontrolu na 5–10 známých budovách.
2. `tools/fetch_ortho.py` stáhne ortofoto ČÚZK pro výřez a převzorkuje ho na lokální osy mapy (stejné souřadnice jako `map.json`, sever/osa z podle `build8.py`). Výstup:
   - `assets/map/ortho_2048.jpg`,
   - `assets/map/ortho_4096.jpg` (nebo WebP, pokud je menší a projde CSP),
   - `assets/map/MANIFEST.json` (zdroj, licence, sha256, úpravy, datum).
3. `tests/test_assets.py` doplní kontroly: sha256, velikosti, licence v `LICENSES.md`.

## Úkol B: hra (`beta/index.html`, až po fázi 6)
1. Budovy použijí výšku z `heights.json`, pokud je > 0. Jinak zůstane dnešní odhad. Pozor na fasády podle typu, střechy (OBB) a počet pater u paneláků (`FACADE_GLSL`).
2. Ortofoto jako nízkofrekvenční barevný podklad terénu: násobí se s CC0 detailem. Na `high` se použije 4096², jinak 2048² (rozhodnutí po revizi: GPU paměť), s plynulým náběhem jako `__terTex`. Barvy se ladí přes `tests/compare.py` (les ±8 %).
3. Atribuce v menu.
4. Test: výšky v mezích, žádné NaN, smoke a výkon v toleranci, snímky sídliště a Modřan.
