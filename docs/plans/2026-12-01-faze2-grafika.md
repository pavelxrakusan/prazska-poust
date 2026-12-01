# Fáze 2: grafika v betě (textury terénu, AO, stíny, kvalita)

> Provedení: `superpowers:subagent-driven-development`, workeři z `.claude/agents/`, ledger v `.cache/sdd/faze2/progress.md`.

**Cíl:** První viditelné vylepšení v betě (`beta/index.html`, r187): skutečné textury terénu, stínění u budov, lepší stíny a přepínač kvality. Výkon nesmí klesnout pod ostrou verzi.

**Podklady:**
- Rešerše: `docs/research/2026-12-01-faze2-grafika.md`.
- Rozhodnutí: paměť `roadmap-decisions` (Pavel chce rychle vidět změnu).

## Globální omezení

- Měníme jen `beta/index.html`, `assets/`, `tools/` a `tests/`. Ostrá hra `index.html` zůstává beze změny.
- Assety jen v gitu a jen pro GitHub Pages:
  - celkem do 8 MB za celou fázi, každý soubor do 2 MB,
  - jen licence CC0 (Poly Haven), zapsat do `assets/LICENSES.md`,
  - binárky necommitovat opakovaně, vyladit před commitem.
- **Formát textur:** v této fázi JPG a WebP 512 a 1K připravené v `pp-dev` (Pillow), s mipmapami z prohlížeče.
  - KTX2 až později. Vyžaduje kódovač jako novou službu v compose (schvaluje Pavel) a `wasm-unsafe-eval` v CSP.
- CSP bety se nemění.
- **Výkon** podle `#bench` v Pavlově Chromu (měří Opus přes Claude in Chrome):
  - na vysoké kvalitě beta ≥ 95 % FPS ostré verze,
  - na střední ≥ ostrá verze.
- **Docker smoke** (`tests/perf_baseline.json`) hlídá draw cally a trojúhelníky. Baseline se mění jen s rozhodnutím Opuse.
- **Barvy:** textury jsou sRGB (`sTex()`). `compare.py` už nemá držet ±5 % proti r128, vzhled se mění záměrně. Platí pravidlo:
  - snímky se prohlédnou,
  - noc zůstane nocí,
  - průměrný jas dne v pásmu 0,85–1,15× r128.

## Úkoly

### Úkol 0: Výkon bety proti r128 (předpoklad)
- **Kdo:** tech-artist.
- **Proč:** `#bench` naměřil v betě 185 draw callů proti 134 v r128 a −7 % FPS. Smoke test měřící poslední průchod přitom ukazuje 132 proti 137.
- **Postup:**
  - Zjistit, odkud je +51 volání: stínová mapa (počet světel se stíny, `shadowMap.autoUpdate`), bloom mipy, GRADE nebo OutputPass, dvojí render.
  - Rozpis po průchodech přidat do `#bench` jako `passes`, aby šel číst v prohlížeči.
  - Odstranit zbytečné průchody.
- **Hotovo, když:**
  - bench draw cally bety ≤ r128 + 10 %,
  - vzhled se nezmění (`compare.py --post-ref` do ±5 %),
  - Opus pak změří FPS v Chromu.

### Úkol 1: Textury terénu
- **Kdo:** tech-artist.
- **Assety:**
  - `tools/fetch_textures.py` stáhne z Poly Haven API sady `sand_01`, `grass_ground`, `dry_mud_field_001`, `asphalt_02`, `concrete_floor_worn_001` a `gravelly_sand` (diffuse a normál, 1K).
  - Ověří licenci a sha256 a zmenší je na 512 (JPG q85 nebo WebP) do `assets/textures/`.
  - Do `assets/textures/MANIFEST.json` zapíše zdroj, licenci a sha256.
  - Stahuje se jednou a výsledky se commitují. Skript se nespouští při každém buildu.
- **Shader terénu:**
  - Splatting podle masek využití území z OSM (pole, les, cesty, zástavba, voda) a výšky. Svahy dostanou štěrk nebo hlínu.
  - Proti opakování: dvě měřítka UV s natočením a míchání podle šumu (vlastní kód, ne převzatý).
  - Normálová mapa jen na vysoké kvalitě.
  - Stávající `terrainDetail` nahradit, ne zdvojit.
- **Hotovo, když:**
  - na snímcích je vidět písek, tráva, pole, asfalt a beton podle mapy, bez viditelných dlaždic,
  - tests: `all.py` OK,
  - assety mají do 4 MB.

### Úkol 2: Stínění u paty budov (předpočítané AO)
- **Kdo:** tech-artist.
- Z OSM půdorysů v `map.json` se při startu (nebo v `tools/`) vypočítá maska vzdálenosti od budov. Terén u paty budov ztmavne a stěny budov ztmavnou u země (vertex color nebo gradient podle výšky).
- Cena za snímek je nulová.
- **Hotovo, když:**
  - budovy na snímku „sedí“ na zemi,
  - draw cally ani FPS se nezmění,
  - start hry se prodlouží nejvýš o 300 ms (měřit).

### Úkol 3: Nastavení kvality
- **Kdo:** implementer.
- Tři úrovně: nízká, střední a vysoká. Volí se v nastavení a ukládají v localStorage pod `pp_q` (nový klíč, formát uložení hry se nemění).
- **Výchozí volba:** automatická detekce.
  - Mobil nebo slabá GPU → nízká.
  - Medián doby snímku po prvních ~30 snímcích hry > 25 ms → o stupeň níž, nejvýš jednou.
- **Co se přepíná:**
  - pixelRatio (1 / 1,5 / ≤2),
  - stíny (velikost mapy 1024 / 2048 / 4096),
  - postprocessing (vypnutý / bloom / bloom + další),
  - normálové mapy terénu,
  - hustota částic.
- Stávající `LOWQ` se sjednotí do nového systému.
- **Hotovo, když:**
  - `#bench` umí `#bench&q=low|mid|high`,
  - smoke ověří všechny tři úrovně (načtení bez chyb).

### Úkol 4: Stíny
- **Kdo:** tech-artist.
- Jedna stínová mapa sledující kameru s přichycením na texely (proti mihotání). Rozsah podle zoomu kamery.
- Velikost mapy podle kvality.
- Ověřit nastavení `shadow.bias` a `normalBias` pro r187.
- **Hotovo, když:**
  - stíny při posunu kamery neblikají (ověří Opus v Chromu),
  - jsou ostřejší než dnes na vysoké kvalitě,
  - draw cally stínů se nezvýší.

### Úkol 5: GTAO jen na vysoké kvalitě (volitelné podle výkonu)
- **Kdo:** tech-artist.
- `GTAOPass` z addonů, poloviční rozlišení, jen na vysoké kvalitě.
- **Pozor:** override materiál ignoruje `onBeforeCompile`, scéna se kreslí dvakrát.
- **Hotovo, když:** efekt je vidět a vysoká kvalita drží ≥ 95 % FPS ostré verze. Jinak se úkol odloží a rozhodnutí se zapíše do ledgeru.

### Úkol 6: Závěr fáze
- Revize celé fáze, `#bench` všech úrovní v Chromu, snímky před a po pro Pavla.
- Aktualizovat CLAUDE.md (assety, kvalita, `tools/fetch_textures.py`).
- Commity `v11.1-beta.N: …`.

## Pořadí
Úkol 0 → 1 → 2 → 3 → 4 → 5 → 6. Do `beta/index.html` píše vždy jen jeden worker. `tools/fetch_textures.py` (část úkolu 1) může běžet souběžně s úkolem 0.
