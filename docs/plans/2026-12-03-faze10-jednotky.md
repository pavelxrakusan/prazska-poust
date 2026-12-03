# Fáze 10: nové jednotky a detailnější modely jednotek (beta)

**Cíl:** víc druhů jednotek a propracovanější modely všech jednotek.
- Pavel 2026-12-03: „Co tak víc jednotek? Chybí nějaký mobilní opravář například…“
- Pavel 2026-12-03: „Samozřejmě, chci i propracovanější modely jednotek.“
- Návrh je rozhodnutí Opuse, protože Pavel chce autonomní práci.

**Podklady:**
- `docs/research/2026-12-03-detailnejsi-jednotky.md`
- spike `.cache/sdd/faze10/spike-tevy.md`, náhled `tests/out/tevy_spike.png`
- `tools/_tevy_spike.mjs`

## Rozhodnutí (Opus)
- **Vozidla, letectvo a dron z tevy.dev:**
  - Licence je CC0 podle README, LICENSE a `asset.copyright` v GLB. Autor a původ uvedené nejsou.
  - Do MANIFEST se zapíše URL, sha256, datum a text licence.
  - Kdyby se licence ukázala sporná, vrátí se dnešní modely (fallback zůstává).
- **Převod:** offline skript `tools/fetch_units2.mjs` (z `tools/_tevy_spike.mjs`):
  - meshopt + KTX2 → GLB bez textur s barvami ve vrcholech,
  - `KHR_mesh_quantization` je povolené, protože ho vendor GLTFLoader umí,
  - přebarvení při pečení: hlavní plochy dostanou týmovou barvu, ostatní kov a tmavé díly; dnešní bledá písková se nepoužije,
  - pojmenované uzly (věž, hlaveň, kola, rotory, výložník) se mapují na kontrakt `buildModel` (`head`, `spin`…).
- **Pěchota** zůstane na Quaternius SWAT (animace). Role se rozliší doplňky na kostech a barvami:
  - raketometník: tubus,
  - odstřelovač: dlouhá puška,
  - ženista: brašna a klíč,
  - zdravotník: bílý kříž a brašna,
  - velitel: baret a plášť.
- **Nové jednotky** (hodnoty se doladí v testech balance):
  | Typ | Budova | Zbraň | Schopnost |
  |---|---|---|---|
  | `mech` opravárenský vůz (tow-truck) | Továrna | žádná | opravuje vozidla do 30 m (~8 HP/s), automaticky nejbližší poškozené, dá se poslat na cíl |
  | `medic` zdravotník | Kasárna | žádná | léčí pěchotu do 25 m |
  | `engi` ženista | Kasárna | slabá pistole | opravuje vlastní budovy (povel „Opravit“ = `at` na vlastní budovu) |
  | `sniper` odstřelovač | Kasárna, potřebuje Radar | puška 260 m, silná proti pěchotě, slabá proti vozidlům | pomalý, křehký |
  | `apc` obrněný transportér (IFV) | Továrna | kulomet | volitelný: naloží až 5 pěšáků (povely `ld`/`ul`); když nevyjde, zůstane jen jako bojové vozidlo |
- Každá nová jednotka:
  - jde přes povely `issueCmd`/`execCmd` s validací, funguje v MP, deterministicky (`SRND`),
  - AI ji vyrábí a používá: opravář jede za armádou, zdravotník za pěchotou,
  - má hlášky, popis, ikonu, klávesu a nápovědu.
- Ukládání: nové typy se ukládají do pole `eb`, protože ostrá `loadGame` by na neznámý typ spadla (stejně jako `pump`/`depot`).

## Úkoly
1. **Převod modelů (tech-artist, `tools/`, `assets/models/`, `tests/`):**
   - vozidla tank, těžký tank, sběrač, průzkumný vůz, stíhač, raketomet, PVO, vrtulník, dron, opravář, transportér,
   - MANIFEST, test assetů, náhled.
2. **Výměna modelů v betě (tech-artist):**
   - `UNITGLB` na nové modely, týmové barvy, otáčení věží a rotorů,
   - doplňky pěchoty,
   - snímky, výkon (draw cally a trojúhelníky v toleranci).
3. **Nové jednotky – logika (implementer):**
   - `DEF`, výroba, `execCmd`, opravy a léčení v `simTick`, AI, ukládání, UI, nápověda,
   - testy (determinismus, MP, ekonomika).
4. **Ověření (Opus):** `all.py`, revize, snímky, balance, `#bench` pro Pavla.

## Pořadí
Po fázi 8 (MP) a fázi 9 (prostředí). Do `beta/index.html` píše vždy jen jeden worker. Úkol 1 smí běžet souběžně s čímkoli, protože HTML nemění.
