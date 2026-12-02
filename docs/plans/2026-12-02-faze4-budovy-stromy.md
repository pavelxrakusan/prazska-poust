# Fáze 4: propracovanější budovy, stromy a drobné prvky (beta)

**Cíl:** Město v betě má vypadat propracovaně a ve stejném low-poly stylu jako nové jednotky. Pavel to chtěl 2026-12-02: „propracovanější budovy, stromy, atd.“

**Rešerše:** `docs/research/2026-12-02-budovy-stromy.md`.

## Globální omezení
- Měnit se smí jen `beta/index.html`, `tools/`, `assets/`, `tests/`. `index.html` se nemění.
- Assety jsou jen CC0 (Kenney). Každý má záznam v `MANIFEST.json` a `assets/LICENSES.md`. Celý přírůstek fáze je do 3 MB a jeden soubor do 1,5 MB.
- Textury se pečou do vertex colors (kvůli CSP, stejně jako `ugFetch`). Assety se načítají asynchronně a bez nich zůstane dnešní procedurální vzhled.
- Determinismus: vizuální náhoda nesmí přidat ani ubrat volání `Math.random` během simulace. Při stavbě scény se smí, ale jen ve stejném pořadí, jinak použij `UGSEQ` nebo hash souřadnic.
- Výkon, měřeno smoke proti `tests/perf_baseline.json` (beta 105 callů / 4,90 M trojúhelníků):
  - draw cally nejvýš +15 %,
  - trojúhelníky nejvýš +15 %,
  - když je víc trojúhelníků potřeba, schvaluje to Opus přes `--update-perf`.
  - Na `low` kvalitě zůstane dnešní jednoduchá cesta.
- Každý úkol končí `tests/all.py --fast --page beta/index.html` = `CELKEM: OK` a snímky v `.cache/sdd/faze4/<úkol>/`.

## Úkol 0: oprava „levitujících“ aut (běží)
Místo kvádrů low-poly auto s koly na zemi. Parkovat jen u zástavby.

## Úkol 1: střechy
Ve `buildBuildings` dostanou obdélníkové půdorysy obytných domů do ~400 m² sedlovou nebo valbovou střechu podle nejmenšího otočeného obdélníku (OBB). Velké a nepravidelné budovy zůstanou ploché, s atikou a technikou na střeše.
- Barva střech: cihlová, tmavě šedá nebo hnědá, podle hashe budovy.
- Sloučeno do existujících sloučených geometrií budov (bez nových draw callů navíc).
- Stíny a AO (`aBase`) fungují.

## Úkol 2: typy budov a fasády
Klasifikace podle výšky, plochy a OSM typu (pokud je v `map.json`):
- panelák,
- rodinný dům,
- průmysl/hala,
- občanská/obchod.

Pro každý typ:
- paleta fasády,
- vzor oken (šířka, rozteč, pásová okna u paneláků, žádná nebo pásová u hal),
- sokl (tmavší pás dole),
- římsa nahoře.

Řešit shaderem nebo UV atlasem, který už okna má. Noční svícení oken zachovat.

## Úkol 3: stromy z Kenney Nature Kit
- `tools/fetch_nature.py` stáhne Kenney Nature Kit (CC0), vybere 6–8 modelů a uloží GLB do `assets/models/nature/` s MANIFESTem:
  - 2–3 listnaté,
  - 2 jehličnaté,
  - 1–2 keře,
  - případně suchý strom.
- `buildTrees` je načte asynchronně, upeče do vertex colors a nahradí geometrii instancí (`InstancedMesh` na model, stejné matice). Dnešní primitivní stromy zůstanou jako fallback a na `low`.
- Lom a pád stromu (`TREE0`, `flushTrees`) musí fungovat dál.

## Úkol 4: drobné prvky z Kenney (Car Kit, City Kit)
- Auta z Car Kit (2–3 typy) nahradí procedurální auto z úkolu 0.
- Lampy podél hlavních ulic a pár laviček a plotů u domů, instancované. Jen `mid`/`high`.

## Závěr
- CLAUDE.md doplnit o `assets/models/nature/` a pasti.
- Commit `v11.3-beta.N`.
- Zpráva Pavlovi se snímky.
