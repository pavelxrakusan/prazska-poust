# Rešerše: budovy, stromy a drobné prvky (low-poly, CC0)

Datum: 2026-12-02. Stav kódu: `beta/index.html`, `buildBuildings` (ř. ~1366) a `buildTrees` (ř. ~1632).

## Co je ve hře dnes

- **Budovy:** vytažené OSM polygony, jeden sloučený mesh s vertex colors. Okna jsou přes UV (`wsp`, `fh`) ve shaderu. Sokl, římsa, balkony, vchody a prvky na střeše se generují jen při `DET` (ne `LOWQ`). Šikmá střecha je jen „stan“ (jehlan do těžiště) pro typy 0, 5, 6 s n ≤ 8 a plochou < 420 m². Ostatní jsou ploché s atikou. Mapa nenese `roof:shape`, jen `[typ, výška, body]`.
- **Stromy:** 3 druhy (jehličnan, listnáč, suchý) z primitiv, 3 `InstancedMesh`, až 26 000 kusů, barva přes `setColorAt`. Konus 7 stran + válec 5 stran, tj. cca 40–80 trojúhelníků na strom.

Závěr: stromy jsou levné a jednotvárné, budovy mají nejvíc co získat tvarem střechy, ne modely.

## 1. Stromy a vegetace

Triangle counts se z webu ověřit nepodařilo (stránky packů je neuvádějí, poly.pizza je ukazuje jen na detailu modelu). Čísla je nutné změřit po stažení (`tools/fetch_models.py` už počty trojúhelníků do MANIFESTu zapisuje).

| Zdroj | Licence | Obsah | Formát / velikost | Poslední aktivita | Hodnocení |
|---|---|---|---|---|---|
| [Kenney Nature Kit](https://kenney.nl/assets/nature-kit) | CC0 | 330 objektů: stromy (různé druhy, kmeny, pařezy), keře, skály, rostliny | GLB/OBJ/FBX, balík v řádu MB | v1.0, 29. 4. 2020 | Nejčistší licence. Velmi jednoduché tvary, jedna paleta barev (vhodné pro vertex colors). Trojúhelníky neověřeno, očekávám jednotky stovek na strom. |
| [Quaternius Stylized Nature MegaKit](https://quaternius.com/packs/stylizednaturemegakit.html) | CC0 (viz pozn. o Quaternius licenci) | 116 modelů: 40 stromů, 35 rostlin a květin, 27 skal, keře, tráva | glTF/FBX/OBJ, **Standard zip 99 MB** (vybereme pár modelů) | červenec 2024 | Hezčí, ale zřejmě těžší (hustší koruny, textury). Pro tisíce instancí nejspíš nad 400 tri, nutný LOD nebo výběr nejlehčích. Suchý strom nepotvrzen. |
| Quaternius Ultimate Nature Pack ([150+ LowPoly Nature Models](https://quaternius.itch.io/150-lowpoly-nature-models)) | CC0 | 150+ modelů, ~21 MB zip | Blend/FBX/OBJ, **glTF nepotvrzeno** | neověřeno | Velmi low-poly, ale bez glTF nutná konverze (Blender mimo naše nástroje). Poly.pizza má část jednotlivě v GLB. |
| [poly.pizza](https://poly.pizza/search/pine%20tree) (Quaternius „Pine Trees“, Kenney „Tree“ aj.) | podle modelu, hledat CC0 | jednotlivé GLB | GLB, desítky kB | průběžně | Cesta, kterou už používáme pro jednotky (`fetch_models.py`). Po jednom modelu s kontrolou licence. |

Poznámka k licenci Quaternius: [quaternius.com/license.html](https://quaternius.com/license.html) nevyžaduje uvedení autora a povoluje použití v produktu, ale zakazuje šířit soubory modelů samostatně (balík, šablona). Do repa dávat jen vybrané použité modely, nikdy celý balík (stejné rozhodnutí jako u jednotek, Pavel 2026-12-01). Kenney tohle omezení nemá.

Suché pouštní stromy: žádný ověřený hotový model. Dnešní `dead` z primitiv je přijatelný. Případně vzít kmen a větve z Kenney/Quaternius a odebrat listy, nebo ponechat procedurální.

### Technika (rozpočet)
- Z každého druhu vybrat 1–2 varianty, celkem ~6–8 modelů. Cíl 150–400 tri, ideálně kolem 200.
- Každý druh = jeden sloučený `BufferGeometry` s vertex colors (jako `ugGeo` u jednotek), jeden `InstancedMesh` na druh. Stejný pečicí postup jako u jednotek, textury se vypečou do barev vrcholů kvůli CSP.
- Náhodná barva přes `setColorAt` zůstane (násobí se s vertex colors).
- LOD: jednoduše dva meshe na druh (blízko ~300 tri, daleko dnešní primitivum 40–80 tri), rozdělení podle vzdálenosti na dlaždicích `TGRID`. Alternativa: snížit `MAXN` v `LOWQ`. Stíny vypnout u vzdálených.
- Odhad velikosti: ~8 modelů × 20–60 kB = pod 0,5 MB.
- Další vegetace: keře (instancing, ~50–100 tri) do `scrub`, `allot`, `resid`. Zvážit i trs trávy/křoví jako malé instance kolem cest.

## 2. Budovy: zpřehlednění procedurálních

Hotové GLB budovy (Kenney City Kit, Quaternius Downtown) **nejsou vhodné jako náhrada**: OSM půdorysy jsou libovolné polygony, modulární kusy sedí jen na obdélníky. Použít je spíš jako zdroj tvarů detailů (komíny, vikýře, markýzy) nebo textur.

| Zdroj | Licence | Využití | Odkaz |
|---|---|---|---|
| Kenney City Kit (Suburban, Commercial, Industrial) | CC0 | 40 / 50 / 40 kusů, vzor pro rodinné domy, komerční a průmysl. Reference barev, střech, markýz. v2.0, aktualizace 2025–2026 | [Suburban](https://kenney.nl/assets/city-kit-suburban), [Industrial](https://kenney.nl/assets/city-kit-industrial) |
| Quaternius Downtown City MegaKit | CC0 | 315 modulárních modelů, sdílené textury. Zdroj fasádních prvků (okna, římsy), květen 2026 | [odkaz](https://quaternius.com/packs/downtowncitymegakit.html) |
| Poly Haven / ambientCG textury | CC0 | omítky, cihla, beton, plechová střecha. Už používáme Poly Haven pro terén | [polyhaven.com/license](https://polyhaven.com/license) |

### Techniky (seřazeno podle přínosu / náročnosti)

1. **Sedlové a valbové střechy z půdorysu (heuristika, bez dat).** OSM `roof:shape` mapa nenese, takže heuristika: hřeben podél nejdelší hrany minimálního orientovaného obdélníku (OBB) půdorysu. Pro domy typu 0 (a malé 5/6) obdélníkový nebo téměř obdélníkový půdorys → sedlová (gabled) nebo valbová (hipped), jinak dnešní stan. Sklon cca 30–40°, převis 0,3 m. Střechy se pak liší směrem hřebene, což město hned zpřehlední. Zdroj tvarů: OSM wiki [Simple 3D Buildings](https://wiki.openstreetmap.org/wiki/Simple_3D_Buildings) (gabled, hipped, výška fasády = height − roof:height). Pozor na artefakty u nepravidelných půdorysů: u L a T tvarů použít OBB jen když plocha půdorysu ≥ ~85 % plochy OBB, jinak plochá nebo stan (OSMgo diary uvádí stejný problém a řeší to jen pro „jednoduché malé budovy“). Práce na straně buildu, žádný asset.
2. **Okna jako atlas / procedurální shader.** Dnes jsou okna přes UV, takže je to vlastně hotové. Vylepšení: malý atlas 256–512 px s 3–4 variantami oken (CC0 z Poly Haven nebo vlastní) a výběr varianty podle typu budovy v UV. Podle publikované metody (ISPRS 2011, [pdf](https://isprs-archives.copernicus.org/articles/XXXVIII-5-W16/177/2011/isprsarchives-XXXVIII-5-W16-177-2011.pdf)) se z atlasu skládají okna, dveře a zeď v shaderu. Procedurální varianta: v `onBeforeCompile` počítat okno z `fract(uv)` + noční osvětlená okna náhodně podle `floor(uv)`. Žádné assety, pár kB shaderu. Pozor: textury se kvůli CSP pečou do dat nebo načítají jako soubor z vlastní domény (soubor z `assets/` CSP povoluje stejně jako terénní textury).
3. **Typové palety a detaily podle typu:** panelák (typ 2: bílo-šedá, pásy oken, lodžie), rodinný dům (typ 0: omítka + cihlová/šedá střecha, komín), průmysl (typ 3: plechová střecha, žádná okna, rampy). Většina je už v kódu (balkony, vchody), chybí hlavně střechy a barevnost podle typu.
4. **Římsy a sokl:** už jsou (`fq` pro sokl a římsu). Doplnit podstřešní římsu u sedlových střech (převis).
5. **Komíny, vikýře, antény:** komíny už jsou. Vikýře jako malé instance (box + malá sedlová střecha) na delší straně sedlové střechy, jen v `DET`.
6. **Vegetace u budov:** keře a stromy podél domů (`resid`) jsou zatím jen z hustoty.

### Jak to dělají jiné projekty
| Projekt | Licence kódu | Poznámka |
|---|---|---|
| [Streets GL](https://github.com/StrandedKitty/streets-gl) (StrandedKitty) | MIT (c) 2020–2023 | WebGL2 OSM renderer, geometrii staví za běhu podle schématu Simple 3D Buildings (včetně `roof:shape`). Detaily oken a střech ve stránce repa nepopsány, nutno číst zdroj (`src/app/...`). Dobrá reference algoritmů, kód lze použít (MIT, ponechat licenci). |
| [OSM Buildings](https://github.com/kekscom/osmbuildings) | BSD-2-Clause | Podporuje `roof:shape`, `roof:color`, `roof:material` (dle README jen dome explicitně). Barva podle materiálu, textury se nepoužívají. |
| OSM2World, F4Map | neověřeno (u OSM2World jde o LGPL, nutno ověřit) | Jen jako inspirace pojmenovaných tvarů střech. Kód nekopírovat. |

## 3. Drobné prvky

| Zdroj | Licence | Obsah | Odkaz |
|---|---|---|---|
| Kenney Car Kit | CC0 | 45 modelů vozidel, v3.1 z 2. 4. 2026 | [odkaz](https://kenney.nl/assets/car-kit) |
| Kenney City Kit (Roads / Suburban / Commercial) | CC0 | silnice, ploty, stromy, lampy, markýzy, značky | [Suburban](https://kenney.nl/assets/city-kit-suburban), [Commercial](https://kenney.nl/assets/city-kit-commercial) |
| Quaternius Downtown City MegaKit | CC0 | 315 modelů, včetně městských prvků | [odkaz](https://quaternius.com/packs/downtowncitymegakit.html) |
| Quaternius Modular Street, LowPoly Cars (OpenGameArt) | CC0 | ulice, auta, glTF nepotvrzeno | [Modular Street](https://quaternius.itch.io/lowpoly-modular-street), [Cars](https://opengameart.org/content/lowpoly-cars) |

Stav ve hře: `CARS` a `PARK` už jsou `InstancedMesh` (ř. ~3965, ~4680) z primitiv. Nahradit je 3–5 variantami aut z Kenney Car Kit (cca 100–300 tri, jedna paleta) je levné. Lampy a lavičky: Kenney City Kit, každý 20–100 tri, instancing podél cest podle OSM. Zastávky a ploty: ploty lze rovnou procedurálně (tenký pás podél hranic parcel).

## Doporučení (podle přínosu / náročnosti)

1. **Sedlové a valbové střechy z OBB půdorysu** (jen kód v `buildBuildings`, 0 MB, licence nehraje roli). Největší vizuální zlepšení za nejmenší cenu.
2. **Varianty oken v shaderu / malý atlas** a barvy podle typu (panelák, dům, průmysl). Kód nebo ≤ 1 MB CC0 textur.
3. **Stromy: Kenney Nature Kit (CC0)** jako primární zdroj, 6–8 modelů, 150–400 tri, instancing a dvě úrovně detailu. Quaternius MegaKit jen jako doplněk (jednotlivé modely, pozor na licenční omezení šíření souborů).
4. **Auta na parkovištích: Kenney Car Kit (CC0)**, 3–5 modelů místo primitiv.
5. **Lampy, lavičky, ploty:** Kenney City Kit, instancing podél OSM cest, jen v `DET`.
6. **Vikýře, komíny, markýzy** jako malé instance. Nízká priorita.
7. **Hotové GLB budovy nepoužívat** jako náhradu OSM budov.

## Nejistoty

- Počty trojúhelníků stromů, aut a lamp **nejsou ověřeny**. Stránky packů je neuvádějí. Nejdřív stáhnout vybrané modely přes `tools/fetch_models.py` a změřit.
- Formáty: Kenney Nature Kit a Car Kit pravděpodobně obsahují GLB, ale stránka formáty neuvádí. Quaternius Ultimate Nature Pack glTF nepotvrzen.
- Dostupnost suchého (pouštního) stromu v kterémkoli packu nepotvrzena.
- Licence Quaternius zakazuje šířit soubory samostatně. Veřejné repo s vybranými modely je riziko, které Pavel už přijal pro jednotky. Kenney (CC0) je v tomto čistší.
- Streets GL a OSM Buildings: algoritmy střech a oken jsem nečetl ve zdrojích, jen licence (MIT, BSD-2-Clause) a popis. Licence OSM2World neověřena.
- Dopad na výkon (draw cally, trojúhelníky) se v Dockeru neposoudí, `perf_baseline.json` bude nutné vědomě aktualizovat (stromy zvednou počet trojúhelníků).
- Datum poslední aktivity: u Kenney a Quaternius dle stránek balíků (viz tabulky), u GitHub repozitářů nezjištěno.
