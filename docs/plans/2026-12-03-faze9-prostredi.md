# Fáze 9: propracovanější prostředí (beta)

**Cíl:** prostředí bety má působit propracovaně. Týká se to stromů, keřů, trávy, skal a kamenů a detailů budov.
- Pavel 2026-12-03: „grafika mi stále přijde dost slabá. Chtělo by to propracovanější modely všeho. Domy, stromy, sem tam nějaká skála, kámen…“
- Na doptání Pavel odpověděl: „Chci to prostě propracovanější.“ Návrh je proto rozhodnutí Opuse.

**Podklady:** `docs/research/2026-12-03-propracovanejsi-prostredi.md`

**Stav dnes:** stromy jsou z Kenney Nature Kit (hranaté koule a kužely). Zem je skoro jednolitá, bez kamenů a podrostu. Budovy jsou vytažené půdorysy s fasádami podle typu (fáze 4).

## Rozhodnutí (Opus)
- **Stromy, keře, tráva, skály:**
  - Hlavní zdroj je Quaternius Stylized Nature MegaKit, low-poly bez textur (styl fáze 3).
  - Pavel 2026-12-01 přijal licenční riziko Quaternia. Postup:
    - přednostně stahovat kusy, které poly.pizza označuje jako CC0,
    - v MANIFEST uvádět licenci a datum stažení,
    - do repa dávat jen zpracované a vybrané GLB, nikdy celé balíky.
  - Doplněk a záloha je KayKit Forest (CC0).
  - Druhy stromů:
    - listnaté: bříza, dub/lípa (kulatá koruna),
    - jehličnaté: borovice, smrk,
    - suchý strom, 2–3 keře, 2 trsy trávy,
    - 5–6 skal a balvanů, drobné kameny.
- **Rozmístění:**
  - Stromy zůstanou tam, kde jsou dnes (data lesa a solitéry).
  - Nově se rozmístí keře, tráva, kameny a skály. Kameny a skály patří na svahy, k okrajům lesa, k polím a na pustá místa. Na cestách, vodě a v budovách nic.
  - Rozmístění je **čistě vizuální**: žádné kolize ani vliv na navigaci či simulaci.
  - Náhoda je vlastní hash podle pozice: nesmí to být `SRND` a nesmí to měnit sekvenci `Math.random`, aby se nehnul vzhled mapy ani bench.
- **Vykreslování:**
  - `InstancedMesh` po dlaždicích. Model se peče do 1–2 sloučených geometrií s vertex colors a sdíleným materiálem (stejně jako `ugPrep`).
  - LOD po dlaždicích: model do ~300 m (mid ~200 m), dál dnešní jednoduchý strom nebo křížový billboard.
  - Tráva a drobné kameny jen do ~120 m od kamery, jen mid/high.
  - Low kvalita: dnešní stav plus nanejvýš velké skály.
- **Budovy:**
  - Procedurální okna ve fragment shaderu podle výšky patra a typu:
    - panelák: pásy oken, spáry panelů, lodžie jako tmavší pásy,
    - dům: 1–2 řady oken,
    - průmysl a garáže: pás horních oken nebo vrata.
  - V noci se náhodně svítí část oken (hash podle budovy a patra).
  - Střešní prvky jako instancovaná primitiva:
    - strojovny výtahů a antény na panelácích,
    - komíny na domech,
    - klimatizace a světlíky na průmyslu.
  - Fasádní textury: 2–3 kusy CC0 o 512 px, jen diffuse (Poly Haven, ambientCG).
  - Nic z toho nemění HP, kolize ani výšky.
- **Rozpočet:** nové assety do 15 MB, jeden soubor do 5 MB. Výkon nesmí v betě klesnout:
  - draw cally nejvýš +15 % proti baseline (se schválením Opuse lze baseline posunout, když vzhled stojí za to),
  - na mobilu (low) beze změny.

## Globální omezení
- Vše jen v `beta/index.html`, `assets/`, `tools/`, `tests/`. `index.html` se nemění.
- Do `beta/index.html` píše vždy jen jeden worker. Nejdřív se dokončí multiplayer (fáze 8, úkoly 5–6), potom úkoly 2–4 této fáze.
- Determinismus bety (CLAUDE.md):
  - nic z této fáze nesmí volat `SRND`, číst nebo měnit simulaci, ani posunout `Math.random` sekvenci před simulací,
  - `tests/determinism_beta.py` a `tests/mp_beta.py` musí projít.
- Fallback: bez GLB zůstane dnešní vzhled.
- CSP beze změny: assety jsou ze `'self'`.

## Úkoly
1. **Assety (tech-artist, jen `tools/`, `assets/`, `tests/test_assets.py`):**
   - `tools/fetch_env.py` stáhne vybrané modely, zjednoduší je a uloží do `assets/models/env/` s `MANIFEST.json` (zdroj, autor, licence, datum, sha256, trojúhelníky).
   - Do `assets/LICENSES.md` přijde atribuce.
   - `tests/test_assets.py` hlídá sha a limity.
   - Náhledový snímek všech modelů: `tests/out/env_preview.png` přes Playwright a Three.js z vendoru.
2. **Stromy a podrost v betě (tech-artist):**
   - načtení `window.__envGlb`, výměna stromů, LOD,
   - keře, tráva, kameny a skály podle pravidel výše,
   - snímky zblízka a z dálky.
3. **Budovy (tech-artist):** okna v shaderu, noční okna, střešní prvky, fasádní textury.
4. **Výkon a ověření (Opus):**
   - `all.py`, `compare.py --report-only`, snímky před a po,
   - Pavlovi `#bench` na PC a mobilu,
   - CLAUDE.md.
