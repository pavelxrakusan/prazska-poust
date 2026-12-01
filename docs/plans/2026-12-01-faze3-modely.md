# Fáze 3: 3D modely jednotek v betě (glTF, low-poly)

> Provedení: `superpowers:subagent-driven-development` s workery z `.claude/agents/`, ledger v `.cache/sdd/faze3/progress.md`.

**Cíl:** dnešní jednotky skládané z kvádrů a válců nahradit hotovými low-poly 3D modely (glTF). Pěchota dostane skeletální animace. Hratelnost, výkon a uložení hry se nemění.

**Podklady:**
- rešerše `docs/research/2026-12-01-faze3-modely.md`,
- poznámky `.cache/sdd/faze3/notes.md`,
- paměť `faze3-modely-rozhodnuti`.

**Rozhodnutí (Pavel, 2026-12-01):**
- styl low-poly,
- zdroj Quaternius, a to i přes licenční riziko (licence v1.0 z 28. 8. 2026, §3a zakazuje šířit samotné soubory, hotová hra je povolená).

## Globální omezení
- **Co se mění:** jen `beta/index.html`, `assets/models/`, `tools/`, `tests/` a `vendor/` (jen přes `tools/vendor_three.py`). `index.html` (ostrá) se nemění.
- **Rozpočet assetů:** modely celkem do 6 MB, jeden soubor do 1,5 MB, jen GLB.
- **Licence a manifest:** `assets/models/MANIFEST.json` uvádí pro každý soubor:
  - zdroj (URL), autora, název a verzi licence a datum stažení,
  - sha256, velikost a počet trojúhelníků.

  `assets/LICENSES.md` doplnit. Autor se uvede ve hře v menu (řádek s mapou a výškopisem).
- **V repu jen zpracované modely:** jen použité meshe, sloučené materiály, bez textur, pokud nejsou nutné. Nikdy celé balíky.
- **Kontrakt s herní logikou zůstává:**
  - `buildModel(type,team)` vrací `Group`,
  - `userData.head` (věž), `spin`/`spin2` (rotory), `legL`/`legR` u pěchoty nahradí animace, `blink`,
  - vraky přes `WRECKM` (traverse), `alt`, `face`, `DEF.r`.
- **Fallback:** dokud se GLB nenačte, nebo když selže, použije se dnešní procedurální model z `MODELS` (jedno `console.warn`, ne `error`).
- **Výkon:**
  - bench (`#bench=30&q=high` a `mid`) v Chromu nesmí klesnout pod 95 % stavu před fází 3,
  - smoke draw cally nejvýš +15 % proti baseline 99 (jinak rozhodne Opus).
- **Barva týmu:** vyhrazený materiál nebo část modelu se přebarví podle `TC[team]`. Hráč musí vždy poznat svůj tým od nepřítele, i na nízké kvalitě.
- **Co se nemění:** CSP, formát uložení `pp_save` ani herní hodnoty v `DEF` (r, hp, rychlosti).

## Úkoly

### Úkol 0: Loader a pipeline (předpoklad)
- **Kdo:** implementer (tools) a tech-artist (beta).
- **Vendor:** rozšířit `tools/vendor_three.py` o `loaders/GLTFLoader.js` a `utils/SkeletonUtils.js` (včetně závislostí), znovu vygenerovat vendor a `MANIFEST.json`. Limit vendoru 2,5 MB. `tests/test_vendor.py` musí projít.
- **Stahování:** `tools/fetch_models.py` jednorázově stáhne vybrané modely (seznam ve skriptu), ověří sha256, zapíše MANIFEST a zmenší, co jde: odstranit nepoužité uzly a animace, zaokrouhlit atributy. Spouští se v `pp-dev`, výsledek se commituje.
- **Beta:**
  - registr `UNITGLB = {type: {file, scale, rotY, yOff, head:'jméno uzlu', spin:…, team:'jméno materiálu', anims:{…}}}`,
  - asynchronní načtení po startu,
  - `buildModel` vrátí klon glTF (`SkeletonUtils.clone` u skinned) s přebarveným týmovým materiálem a jinak procedurální model,
  - jednotky, které vznikly před načtením, se po načtení přepnou (vyměnit `e.mesh` se zachovanou pozicí, rotací a výběrem).
- **Hotovo, když:**
  - jeden testovací model (tank) se načte a zobrazí ve správném měřítku, orientaci a barvě týmu,
  - věž se otáčí při míření,
  - fallback funguje (test s neexistujícím souborem),
  - `all.py --fast --page beta/index.html` končí OK.

### Úkol 1: Vozidla
- **Kdo:** tech-artist.
- `tank`, `htank` (jiný model nebo varianta ×1,22), `scout`/`raider` (odlišit), `harv` (sběrač, z kamionu nebo nákladního auta plus nástavba), `arty` (raketomet: podvozek plus vlastní nástavba z primitiv, pokud chybí model), `aav` (PVO).
- Kola a pásy mohou být statické.
- **Hotovo, když:**
  - všechna vozidla jsou glTF,
  - tým je rozlišitelný,
  - vraky fungují,
  - bench v toleranci,
  - snímky pro Pavla.

### Úkol 2: Letadla
- **Kdo:** tech-artist.
- `heli` (rotor `spin`, ocas `spin2`) a `drone`.
- **Hotovo, když** se rotory točí, výška letu sedí a stín je správně.

### Úkol 3: Pěchota se skeletální animací
- **Kdo:** tech-artist.
- `soldier`, `rocket`, `hero` (hrdina: stejný skelet, odlišení měřítkem, barvou a doplňkem).
- **Animace:** klidová, chůze/běh podle rychlosti, střelba při `fire`, smrt při `kill` (pak vrak nebo zmizení jako dnes).
- **AnimationMixer na jednotku.** Při 80 a více jednotkách hlídat cenu na CPU:
  - aktualizovat mixer jen u viditelných jednotek, vzdálené s nižší frekvencí,
  - zvážit sdílené klipy.
- **Hotovo, když:**
  - pěšáci chodí, střílejí a umírají,
  - simulace v smoke (`sim_ms`) nevzroste o víc než 50 %,
  - bench v toleranci.

### Úkol 4: Závěr fáze
- **Revize celé fáze:**
  - bench všech úrovní kvality v Chromu,
  - snímky před a po pro Pavla,
  - uvedení autora v menu,
  - CLAUDE.md (assets/models, fetch_models, kontrakt modelů),
  - `tests/test_assets.py` rozšířit o modely (licence, velikosti, sha256).
- Commity `v11.2-beta.N: …`.

## Pořadí
Úkol 0 → 1 → 2 → 3 → 4.
- Do `beta/index.html` píše vždy jen jeden worker.
- Část úkolu 0 (vendor a `fetch_models.py`) může běžet souběžně s jinou prací v betě.

## Poznámky z revizí
- **Textury v GLB (truck `Atlas`, drone `ColourPalette`):** GLTFLoader je načítá přes `blob:` URL a `connect-src` to nepovoluje. Řešení: vypéct texturu do vertex colors při `ugPrep` (preferované, zachová 2 draw cally), nebo přidat `blob:` do `connect-src`.
- **Tris na jednotku:** tank 6 k a htank 11 k. `ugGeo` zatím ukládá geometrii bez indexů, je potřeba indexovaná. Pokud bench ukáže pokles, přidat decimaci nebo LOD.
- **Pivot věže:** dnes střed bboxu `Tank_Turret`. Ověřit za pohybu. Pokud se věž „houpe“, vzít x/z z osy těla.
- **Smoke:** před měřením výkonu počkat na `__unitGlb` ≠ `loading` (stabilní počet tris).
