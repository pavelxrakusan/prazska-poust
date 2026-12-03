# Rešerše: propracovanější prostředí (stromy, skály, detaily budov)

Datum: 2026-12-03. Rešerši dělal agent `researcher`. Zdroje se ověřovaly přes webové stránky autorů. Nic se nestahovalo a nic se neinstalovalo, takže **počty trojúhelníků a velikosti jednotlivých GLB jsou odhady nebo údaje „neověřeno“**. U každého balíku je nutné po stažení (do scratchpadu, ne do repa) změřit trojúhelníky a ověřit soubor LICENSE uvnitř zipu.

Rozpočet: nové assety celkem do ~15 MB, soubor do 5 MB, mobil musí unést (na low se detaily vypnou). Současný stav: Kenney Nature Kit (CC0), Kenney Car/City Kit, Poly Haven textury 512 px.

## 0. Licenční upozornění (přečíst první)

| Téma | Zjištění | Dopad |
|---|---|---|
| Quaternius: nová licence | Na https://quaternius.com/license.html je vlastní licence „Version 1.0“, naposledy aktualizovaná 28. 8. 2026. Zakazuje „extract, repackage, sublicense, sell, or otherwise redistribute the Assets“ jako samostatné assety (zdarma i placeně). Distribuce hotové hry je povolená. Licence neříká, na které balíky se vztahuje, a podle §7 se nová verze nevztahuje zpětně na již získané assety. Stránky balíků (Stylized Nature MegaKit, Downtown City MegaKit z 05/2026) dál uvádějí **CC0**, itch.io také „Creative Commons Zero v1.0 Universal“. | Pro balíky s CC0 na stránce je to v pořádku. Veřejný git s rozbalenými GLB je „extract + redistribute“, takže pod novou licencí by to byl sporný případ. **Doporučení:** stahovat jen balíky s výslovným CC0 na itch.io i quaternius.com, uložit si screenshot stránky a kopii LICENSE (datum stažení) do `assets/LICENSES.md`, a do git dávat jen vybrané, zjednodušené modely (ne celý pack). Nejistota viz konec. |
| Poly Haven | Modely i textury CC0 (https://polyhaven.com/license). Web (loga, náhledy, texty) CC0 není, scraping webu je zakázán, API má vlastní podmínky. | Stahovat ručně jednotlivé assety, náhledy nekopírovat. |
| ambientCG | „All ambientCG assets are provided under CC0 1.0“ (https://docs.ambientcg.com/license/). | OK. |
| Poly Pizza | Směs CC0 a CC-BY podle autora modelu, stránku `/about` jsem neotevřel (404). | Brát jen modely s CC0 nebo CC-BY a u CC-BY vést atribuci. Jednotlivě ověřit. |
| Nekomerční a „personal use“ | CGTrader/TurboSquid/Fab výsledky jsou royalty-free, ne CC0. | Nevhodné, nepoužívat. |

## 1. Stromy, keře, tráva

| Zdroj | URL | Licence | Formát | Obsah | Odhad trojúhelníků | Velikost | Styl | Přímé stažení bez účtu | Poznámka |
|---|---|---|---|---|---|---|---|---|---|
| **Quaternius Stylized Nature MegaKit** | https://quaternius.com/packs/stylizednaturemegakit.html, https://quaternius.itch.io/stylized-nature-megakit | CC0 (stránka i itch.io, údaj k 2026-12-03) | glTF, FBX, OBJ | 116 modelů: 40 stromů, 35 rostlin a květin, 27 skal, trávy, keře. OGA tagy: birch, pine. Listy lze přepínat pro varianty. | neověřeno (stylizované, lze čekat stovky až nízké tisíce na strom) | Standard zip **99 MB** (OGA zrcadlo 104 MB), jednotlivé GLB desítky až stovky kB | Stylizované, hladké, texturované, lepší než Kenney, spíš pohádkový než realistický | Standard zdarma na itch.io (cena „zadej libovolnou“, bez účtu možné přes „No thanks“). Zip je velký, do repa jen vybrané soubory | Nejlepší kandidát na stromy, keře, skály i trs. Poslední aktualizace 07/2024. Druhy nejsou jmenovitě uvedeny, ověřit ve zipu (bříza, borovice, listnáč). |
| **KayKit Forest Nature Pack** | https://kaylousberg.itch.io/kaykit-forest | CC0 | glTF, FBX, OBJ | Free: 100+ modelů stromů, skal, keřů, trávy. Celý pack 200+ unikátních (1588 s barevnými variantami). | neověřeno (velmi low-poly, ploché stínování) | Free zip **6,1 MB** (Extra 81 MB za $4.99+) | Ploché stínování, jednotná paleta, velmi čitelné, jednodušší než Quaternius | Free ano (itch.io) | Vhodné jako fallback pro low kvalitu a mobil. Styl pro RTS shora dobře čitelný, ale hodně „kreslený“. |
| Quaternius Textured LowPoly Trees | https://quaternius.itch.io/textured-lowpoly-trees | CC0 | FBX, OBJ, Blend (**bez glTF**) | 45 stromů, tagy birch a pine, 18 barevných textur | neověřeno | 11 MB zip | Starší (05/2020) | ano | Bez glTF, musel by se převést v Blenderu (nemáme v projektu). Nižší priorita. |
| Quaternius Ultimate Nature Pack | https://quaternius.com/packs/ultimatenature.html | CC0 | FBX, OBJ, Blend (bez glTF) | 150 modelů, 06/2019 | neověřeno | neověřeno | Staré, jednoduché, podobné Kenney | ano | Nepřináší oproti Kenney velký posun. |
| Kenney Nature Kit | https://kenney.nl/assets/nature-kit | CC0 | glTF/GLB (už používáme) | 330 souborů | velmi nízký | – | Velmi jednoduché | ano | Už v projektu. |
| Poly Haven modely | https://polyhaven.com/models, API https://api.polyhaven.com/assets?t=models&c=trees | CC0 | glTF + JPG textury | Fir Tree 01, Pine Tree 01, Tree Small 02, Fir/Pine Sapling, keře (Nettle Plant aj.) | **vysoké, například Boulder 01 = 123 976 trojúhelníků** | Boulder 01: bin 2,9 MB + textury 1k 2,8 MB, 2k 10,6 MB | Fotorealistické skeny a geometry nodes | ano | Nevhodné pro RTS bez decimace (potřeba Blender/meshopt). Nepoužívat přímo. |
| Poly Pizza | https://poly.pizza/ | CC0 i CC-BY podle modelu | GLB | 10 700+ modelů | proměnné | malé | Různé, mnohé z Quaternius/Kenney | ano (stahování GLB bez účtu je u webu běžné, neověřeno) | Vhodné jen na ruční výběr jednotlivých modelů, vždy ověřit licenci. |
| happykeys Low Poly Pine Trees | https://happykeys.itch.io/pine-trees | CC0 (dle vyhledávače) | GLB (PinetreeGroup.glb 1,2 MB) | jehličnany | neověřeno | 1,2 MB | neověřeno | ano | Rezerva pro smrk/borovici, licenci ověřit na stránce. |
| EZ-Tree (generátor) | https://github.com/dgreenheck/ez-tree | MIT (kód); výstup stromů je tvůj | JS knihovna + export GLB, LOD (`generateLODs()`) | procedurální listnáče a jehličnany, přednastavení | nastavitelné | knihovna malá, GLB podle nastavení | Realistické, z billboardových listů | ano | Zajímavé: vygenerovat 6–10 druhů offline (v prohlížeči, standalone aplikace) a exportovat GLB. Žádný build server netřeba. Počet přednastavení Oak/Pine/Birch jsem nepotvrdil. |

### Doporučení: stromy, keře, tráva (podle přínosu/náročnosti)

1. **Quaternius Stylized Nature MegaKit** (vybrat ~10 stromů, 8 keřů/trav, překlopit na jeden atlas/paletu), CC0. Největší skok kvality, glTF, ale vybírat a váhově omezit (cíl do 4–5 MB celkem pro rostliny). Vyžaduje stažení 99 MB zipu mimo repo.
2. **KayKit Forest Nature Pack (free, 6,1 MB)**, CC0. Levná, čitelná varianta pro `low` kvalitu a jako náhrada za Kenney. Cenou je odlišný styl od Quaternius, nemíchat bez sjednocení barev.
3. **EZ-Tree** jako zdroj chybějících druhů (smrk, bříza, lípa) exportem do GLB. MIT, malý rozpočet, ale kvalita výstupu a počet trojúhelníků se musí ověřit.

## 2. Skály a kameny

| Zdroj | URL | Licence | Formát | Obsah | Trojúhelníky | Velikost | Styl | Přímé stažení |
|---|---|---|---|---|---|---|---|---|
| **Quaternius Stylized Nature MegaKit** | viz výše | CC0 | glTF | 27 skal (balvany, výchozy) | neověřeno, stylizované nízké | součást zipu | Hladké stylizované, texturované | Standard zdarma |
| **KayKit Forest Nature Pack (free)** | https://kaylousberg.itch.io/kaykit-forest | CC0 | glTF | skály v 100+ modelech free verze | neověřeno, nízké | 6,1 MB zip celkem | Ploché, low-poly | ano |
| Kenney Nature Kit | https://kenney.nl/assets/nature-kit | CC0 | glTF | skály, kameny, útesy | velmi nízké | už máme | Jednoduché | ano |
| Poly Haven (Boulder 01, Rock 07, Mountainside, …) | https://polyhaven.com/models | CC0 | glTF + JPG | skeny | 100 000+ | 4–15 MB na model | Fotorealistické | ano |
| 3D Abiotic Nature (OGA, CC0) | https://opengameart.org/content/3d-abiotic-nature-under-cc0 | CC0 (dle titulku, ověřit) | neověřeno | skály | neověřeno | neověřeno | neověřeno | ano |

Doporučení:
1. Skály z **Quaternius MegaKit** (CC0), 5–6 tvarů balvanů a 2 výchozy, hotové v rozpočtu stovek kB.
2. **KayKit** jako nižší kvalita.
3. Z Poly Haven **nepoužívat modely**, jen případně texturu skály (viz oddíl 3) na procedurální balvany (ikosféra se šumem, textura trojplanárně). To jde bez dalších souborů.

## 3. Detaily budov

### 3.1 Modely a kity

| Zdroj | URL | Licence | Formát | Obsah | Použitelnost |
|---|---|---|---|---|---|
| Kenney City Kit (Suburban) | https://kenney.nl/assets/city-kit-suburban | CC0 | glTF (potvrzeno na itch.io) | 40 modelů rodinných domů, plotů, stromů, v2.0 z 24. 4. 2025 | Rodinné domy, ale americký styl (sedlové střechy, garáže). Dobré na detaily komínů, dveří, ale půdorysy z OSM zůstanou. |
| Kenney City Kit (Commercial) | https://kenney.nl/assets/city-kit-commercial | CC0 | glTF (nepotvrzeno) | 50 souborů, mrakodrapy a obchody | Na paneláky nevhodné, použít jen drobnosti (markýzy, klimatizace). |
| Kenney City Kit (Industrial) | https://kenney.nl/assets/city-kit-industrial | CC0 | neověřeno | 40 souborů, tagy factory, warehouse; vydáno 06/2025, update 2.0 31. 8. 2026 | Střešní prvky a sila pro průmysl, ověřit obsah (komíny, nádrže). |
| Quaternius Downtown City MegaKit | https://quaternius.com/packs/downtowncitymegakit.html | CC0 (stránka, 05/2026) | glTF, FBX, Blend | 315 modulárních kusů, styl Boston/NYC | Americký styl, nevhodný na paneláky, jen drobné kusy (klimatizace, komíny, antény). Viz licenční varování. |
| Quaternius Ultimate Buildings Pack / Simple Buildings Pack | https://quaternius.com/ (seznam balíků) | neověřeno (u starších CC0) | neověřeno | domy | Nevím, nehodnoceno. |

Důležité zjištění: **žádný ověřený CC0 balík nenabízí české panelové domy ani středoevropské rodinné domy**. Nejlevnější cesta je procedurální vzhled (3.3) plus malá sada střešních prvků.

### 3.2 Textury fasád

| Zdroj | URL | Licence | Formát | Velikost | Poznámka |
|---|---|---|---|---|---|
| ambientCG (Facade001, 006, 009, 017, 018A, 019A, 020A, PaintedPlaster006 a další) | https://ambientcg.com/list?category=Facade | CC0 | JPG/PNG zip | 1K zipy 2,9–9 MB (celý PBR set) | Stáhnout jen barevnou mapu, zmenšit na 256–512 px (cca 50–200 kB). Konkrétní kandidáty vybrat vizuálně. |
| ambientCG Plaster / Painted Plaster | https://ambientcg.com/list?category=Plaster | CC0 | JPG | 1K zip ~9 MB | Na omítky rodinných domů. |
| Poly Haven Concrete Tile Facade | https://polyhaven.com/a/concrete_tile_facade | CC0 | JPG, EXR | 1K–8K (68 MB je 4K sada) | Panelové obklady. Brát 1K, jen diffuse. |
| Poly Haven Precast Concrete Wall | https://polyhaven.com/a/precast_concrete_wall | CC0 | JPG | podobně | Ideální na panelák (spáry panelů). |

Doporučení: 2–3 fasádní textury (panelový beton, omítka, cihla) v 512 px jako jeden atlas, celkem do 1 MB.

### 3.3 Okna, balkony: techniky

| Technika | Popis | Zdroj, odkaz | Poznámka |
|---|---|---|---|
| Procedurální okna ve fragment shaderu | Podle výšky (y) a vodorovné souřadnice se spočítá index patra a sloupce, buňka se maskuje, hash dává různé svícení oken v noci. Žádné textury navíc, ideální pro paneláky. | A-Frame `aframe-shader-buildings` (https://www.npmjs.com/package/aframe-shader-buildings) jako příklad parametrizace. Splitgate window shader (https://pirog.artstation.com/projects/oJREQ4) jako vzor ovládání (počet sloupců/řad, velikost). | Můj odhad: nejlepší poměr přínos/náročnost. `onBeforeCompile` do stávajícího materiálu budov, výška patra 2,8 m. Na low se vypne. Ověření obecné správnosti postupu jen z popisu zdrojů, ne z ladění. |
| Interior mapping | Falešné interiéry za okny. | https://kristian-dixon.github.io//2025/02/27/InteriorMapping.html | Autor sám píše, že vzhled není ideální. Pro RTS z 60–400 m zbytečné. |
| Trim sheet / atlas | Jedna textura s okny, balkony, římsami, UV podle typu budovy. | Kenney, ambientCG (výše) | Vyžaduje úpravu UV u vytažených půdorysů, náročnější než shader. |
| Střešní prvky | Instancované drobné modely (komíny, výtahové strojovny, satelity, klimatizace) na střechách podle deterministického semínka budovy. | Kenney City Kit (Industrial/Commercial), Quaternius Downtown City MegaKit | Detail je maličký, stačí kvádry/válce z primitiv (nulová velikost assetu). Modely jen u high. |

## 4. Techniky pro prohlížeč (stromy, skály, výkon)

| Technika | Doporučení | Zdroj |
|---|---|---|
| Instancing | `InstancedMesh` na druh stromu (a částí: kmen, koruna), jeden draw call na druh. Hrubý výběr (frustum) po dlaždicích. | https://discourse.threejs.org/t/lod-instancing/20524 |
| LOD | Tři úrovně: model do ~300 m (už to děláme), zjednodušená koruna do 700 m, dál primitiva nebo impostor. Built-in `THREE.LOD` s instancováním nefunguje, LOD se musí dělat po dlaždicích nebo ve vertex shaderu. | https://discourse.threejs.org/t/procedural-instanced-forest-high-performance-real-trees/88610 |
| Billboardy a impostory | Jednoduché „cross“ billboardy (dvě křížené roviny s alpha testem) jsou levné a dostačují z RTS pohledu. Octahedrální impostory zatím experimentální: `agargaro/octahedral-impostor`, MIT, 72 hvězd, označeno „wip“, vyžaduje ekosystém `three.ez`. | https://discourse.threejs.org/t/a-forest-of-octahedral-impostors/85735, https://github.com/agargaro/octahedral-impostor |
| Rozptyl skal a keřů | Deterministicky: hash(x, z) a mulberry32 (`SRND` se do vizuálu nesmí mísit, použít `UGSEQ`/Math.random podle konvence), hustota podle OSM využití území a sklonu, vyhnout se budovám a silnicím. | konvence projektu (CLAUDE.md) |
| Alpha testování listů | `alphaTest` místo blendingu (bez třídění), `alphaToCoverage` při MSAA. Na mobilu omezit overdraw. | obecné doporučení, neověřeno zdrojem |
| Textury | KTX2/Basis by zmenšil paměť, ale vyžaduje transcoder (WASM) a CSP ho musí povolit. Zatím držet JPG/PNG 512 px. | – |

## 5. Souhrnná doporučení (TOP 2–3 na kategorii)

| Kategorie | 1. | 2. | 3. |
|---|---|---|---|
| Stromy, keře, tráva | Quaternius Stylized Nature MegaKit (výběr) | KayKit Forest (free 6,1 MB) pro low | EZ-Tree export GLB pro chybějící druhy (smrk, lípa) |
| Skály a kameny | Quaternius MegaKit skály | KayKit skály | procedurální balvany + Poly Haven textura |
| Budovy, fasády | procedurální okna ve shaderu + ambientCG/Poly Haven panelová textura (512 px) | střešní prvky z primitiv a vybraných kusů Kenney City Kit (Industrial) | rodinné domy: vlastní UV omítky z ambientCG Plaster |
| Technika | InstancedMesh po dlaždicích + LOD | křížové billboardy pro dálku | rozptyl deterministický podle využití území |

Odhad rozpočtu: stromy a keře 4–5 MB, skály 1 MB, textury fasád 1–2 MB, střešní prvky <0,5 MB. Celkem cca 7–9 MB, tedy pod hranicí 15 MB.

## 6. Nejistoty

- Licence Quaternius: stránky balíků říkají CC0, ale od 28. 8. 2026 existuje vlastní licence s omezením redistribuce. Není jasné, zda se vztahuje i na starší balíky (MegaKit z 07/2024). Před přidáním do repa ověřit LICENSE v zipu a případně napsat autorovi.
- Počty trojúhelníků a velikosti jednotlivých souborů u Quaternius a KayKit se ze stránek zjistit nedaly. Je to nutné změřit po stažení.
- Druhy stromů v MegaKit (bříza, borovice, dub) nejsou potvrzené, OGA uvádí jen tagy birch a pine.
- KayKit: formát glTF potvrzen (itch.io), přesná struktura a velikosti souborů nikoli. Aktualizováno nedávno (stránka „před 6 dny“).
- Kenney City Kit (Commercial) a (Industrial): formáty a obsah neověřeny na stránce kenney.nl.
- Poly Pizza: stránka `/about` neexistuje, licence jsou po modelech.
- Fasádní textury ambientCG: v API nešly číst čísla spolehlivě pro všechny položky, výběr konkrétních textur je zatím jen z názvů. Nutné vizuální prohlédnutí.
- Procedurální okna a billboardy jsou doporučení z obecných znalostí, ne z ověřeného zdroje pro r187.
- Mobilní výkon se v Dockeru neověří, jen přes `#bench` v prohlížeči.

## Zdroje

- https://quaternius.com/license.html
- https://quaternius.com/packs/stylizednaturemegakit.html
- https://quaternius.itch.io/stylized-nature-megakit
- https://opengameart.org/content/stylized-nature-megakit
- https://quaternius.com/packs/downtowncitymegakit.html
- https://quaternius.com/packs/ultimatenature.html
- https://quaternius.itch.io/textured-lowpoly-trees
- https://kaylousberg.itch.io/kaykit-forest
- https://kenney.nl/assets/nature-kit
- https://kenney.nl/assets/city-kit-suburban
- https://kenney.nl/assets/city-kit-industrial
- https://polyhaven.com/license
- https://api.polyhaven.com/files/boulder_01
- https://polyhaven.com/a/concrete_tile_facade
- https://docs.ambientcg.com/license/
- https://github.com/dgreenheck/ez-tree
- https://github.com/agargaro/octahedral-impostor
- https://discourse.threejs.org/t/a-forest-of-octahedral-impostors/85735
- https://discourse.threejs.org/t/procedural-instanced-forest-high-performance-real-trees/88610
- https://discourse.threejs.org/t/lod-instancing/20524
