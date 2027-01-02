# Licence assetů

Každý asset: název, autor, licence, URL, úpravy.

## 3D modely jednotek (`assets/models/`)

Stáhl `tools/fetch_models.py` dne 2026-12-01 z poly.pizza (GLB, beze změn). Zdroj, autor, licence, sha256, počty trojúhelníků a jména uzlů a materiálů každého souboru jsou v `assets/models/MANIFEST.json`.

- **Quaternius** (https://quaternius.com/): `tank`, `htank`, `scout`, `truck`, `soldier`. Stránky modelů na poly.pizza je označují „Public Domain (CC0)“. Quaternius Asset License v1.0 (aktualizace 2026-08-28, https://quaternius.com/license.html) uvádí, že uvedení autora není povinné, a zakazuje šířit samotné soubory modelů mimo hotový produkt. Do repozitáře proto patří jen tyto vybrané modely používané ve hře, nikdy celé balíky ani původní soubory. Rozhodnutí o riziku: Pavel, 2026-12-01.
  - `tank`: https://poly.pizza/m/jWS1CLA0RO, `htank`: https://poly.pizza/m/uYHpj7lz1J (Animated Tanks Pack)
  - `scout`: https://poly.pizza/m/xsMtZhBkxL (SUV)
  - `truck`: https://poly.pizza/m/cXw6oiFtZ8
  - `soldier`: https://poly.pizza/m/Btfn3G5Xv4 (SWAT, animace)
- **kazuma**, `heli`: CC0 (Public Domain), https://poly.pizza/m/EQJ2MECUbx
- **NateGazzard**, `drone`: **CC BY 3.0, nutné uvést autora** (poly.pizza: „Creative Commons Attribution“), https://poly.pizza/m/DNbUoMtG3H. Uvést ve hře v menu u zdrojů dat.

## Stromy a keře (`assets/models/nature/`)

Stáhl `tools/fetch_nature.py` dne 2026-12-02 z oficiálního zipu **Kenney Nature Kit 2.1** (29. 4. 2020), https://kenney.nl/assets/nature-kit.

- Autor: **Kenney** (https://www.kenney.nl), licence **CC0 1.0** (Public Domain), https://creativecommons.org/publicdomain/zero/1.0/. Uvedení autora není povinné, ve hře ho stejně uvádíme.
- Vybráno 8 modelů (formát GLB z kitu, `Models/GLTF format/`): `leaf_oak` (tree_oak), `leaf_default` (tree_default), `leaf_fat` (tree_fat), `conifer_tall` (tree_pineTallC), `conifer_round` (tree_pineRoundD), `bush_large` (plant_bushLarge), `bush_small` (plant_bush), `dead_thin` (tree_thin).
- Úpravy: beze změn kromě `dead_thin`, kde jsou odebrány listy (materiál `leafsGreen`) a GLB přebalen jen s použitými daty. Zdroj, sha256 originálu i výsledku, trojúhelníky a materiály každého modelu jsou v `assets/models/nature/MANIFEST.json`.

## Drobné prvky: auta, lampa, plot (`assets/models/props/`)

Stáhl `tools/fetch_props.py` dne 2026-12-02 z oficiálních zipů Kenney, autor **Kenney** (https://www.kenney.nl), licence **CC0 1.0** (Public Domain), https://creativecommons.org/publicdomain/zero/1.0/. Uvedení autora není povinné, ve hře ho stejně uvádíme.

- **Kenney Car Kit** (3.1), https://kenney.nl/assets/car-kit: `car_sedan` (sedan), `car_hatch` (hatchback-sports), `car_suv` (suv).
- **Kenney City Kit (Roads)**, https://kenney.nl/assets/city-kit-roads: `lamp` (light-square).
- **Kenney City Kit (Suburban)**, https://kenney.nl/assets/city-kit-suburban: `fence` (fence).
- Úpravy: paleta `colormap.png` vypečena do barev vrcholů (lineární COLOR_0), bez textur. Karoserie aut decimována (quadric edge collapse z ~700-1150 na ~210-230 trojúhelníků), kola zjednodušena na 16 trojúhelníků, lak je bílý (hra ho obarví barvou instance). Hlava lampy má hodnotu barvy > 1 jako značku pro noční svit. Zdroj, sha256 originálu i výsledku, trojúhelníky a materiály každého modelu jsou v `assets/models/props/MANIFEST.json`.
- Lavičky v kitech nejsou, ve hře zatím nejsou.

## Dvory a haly: kontejner, popelnice, palety, sudy, lavička (`assets/models/yard/`)

Vlastní tvorba projektu (kvádry a válce bez textur, barvy ve vrcholech), generuje deterministicky `tools/make_yard.py` (2026-12-24), žádný cizí zdroj. Věnováno do public domain, licence **CC0 1.0**, https://creativecommons.org/publicdomain/zero/1.0/. Soubory, sha256 a počty trojúhelníků jsou v `assets/models/yard/MANIFEST.json`, kontrola `tests/test_assets.py`.

## Prostředí: stromy, keře, tráva, skály (`assets/models/env/`)

Vyrobil `tools/fetch_env.py` dne 2026-12-03 z balíku **Stylized Nature MegaKit** (verze Standard, zdarma, 68 z 116 modelů), autor **Quaternius** (https://quaternius.com).

- Zdroj: https://quaternius.com/packs/stylizednaturemegakit.html (stažení: https://quaternius.itch.io/stylized-nature-megakit, soubor `Stylized Nature MegaKit[Standard].zip`, sha256 v `assets/models/env/MANIFEST.json`).
- Licence: **CC0 1.0** (Public Domain), https://creativecommons.org/publicdomain/zero/1.0/. Stránka balíku na quaternius.com i itch.io a soubor `License_Standard.txt` v zipu uvádějí CC0 (ověřeno 2026-12-03). Od 28. 8. 2026 má quaternius.com vlastní obecnou licenci (zakazuje samostatnou redistribuci assetů); Pavel přijal toto riziko 2026-12-01, do repa jdou jen vybrané a zpracované modely, nikdy celý balík. Uvedení autora není povinné, ve hře ho uvádíme.
- Vybráno 24 modelů (GLB): `tree_round_a/b/c` (CommonTree_1/5/2), `tree_birch_a/b` (CommonTree_3/4), `tree_pine_a/b` (Pine_3/1), `tree_spruce_a/b` (Pine_4/5), `tree_dead_a/b` (DeadTree_1/3), `bush_a/b/c` (Bush_Common_Flowers, Bush_Common), `grass_a/b` (Grass_Common_Short/Tall), `rock_big_a..d` a `rock_small_a/b` (Rock_Medium_1/2/3), `rock_small_c/d` (Pebble_Round_1, Pebble_Square_1).
- Úpravy (modely jsou odvozená díla, kit sám je v repu jen ve výběru): textury vypečeny do barev vrcholů (lineární COLOR_0, bez textur), kmeny a skály zjednodušeny (quadric edge collapse), listové karty s alfa texturou nahrazeny polygony z alfa masky (část karet vynechána, zbylé zvětšeny), přeškálováno na metry, pivot u paty. Břízy jsou kmeny stromů CommonTree_3/4 přebarvené na bílou s tmavými skvrnami (kit břízu nemá), keře a skály částečně upraveny měřítkem a zrcadlením. Zdroj, sha256 originálu i výsledku, trojúhelníky a výška každého modelu jsou v `assets/models/env/MANIFEST.json`.

## Vozidla a letectvo fáze 10 (`assets/models/units2/`)

Vyrobil `tools/fetch_units2.mjs` dne 2026-12-03 z katalogu **tevy.dev** (https://tevy.dev/models, repozitář https://github.com/iruizsalinas/tevy), soubory `https://tevy.dev/models/<id>/v1/lod2.glb`: `main-battle-tank` (tank, těžký tank), `haul-truck` (sběrač), `military-utility-vehicle` (průzkumný vůz), `dune-buggy` (pouštní stíhač), `semi-truck` (raketomet), `tracked-infantry-fighting-vehicle` (PVO vůz, obrněný transportér), `light-helicopter` (bitevní vrtulník), `quad-rotor-recon-drone` (dron), `tow-truck` (opravárenský vůz).

- Licence: **CC0 1.0** (https://creativecommons.org/publicdomain/zero/1.0/). Doloženo jen **prohlášením provozovatele katalogu**: README repozitáře („Models: CC0 1.0“), LICENSE (dodatek „The 3D models in site/public/models are released under CC0 1.0“) a `asset.copyright` v každém GLB („CC0 1.0, https://tevy.dev“). **Autor ani původ modelů uveden není** (nevíme, zda jde o ruční, procedurální nebo generovanou tvorbu). Uvedení autora se proto nedá dodržet a CC0 ho nevyžaduje. Kdyby se licence ukázala sporná, vrátí se dnešní modely z `assets/models/` (zůstávají jako fallback).
- Úpravy (odvozená díla): meshopt a KTX2 rozbaleno, textury zapečeny do barev vrcholů (COLOR_0, sRGB), bez textur, hlavní plochy označeny materiálem `team` (odstín k přebarvení týmem), geometrie sloučena do uzlů `body`/`head`/`spin*`, přeškálováno a otočeno do konvence projektu (předek +z, pivot na zemi uprostřed, metry), doplňky z primitiv (boční sukně a druhá hlaveň těžkého tanku, raketové kontejnery a radar, křidélka vrtulníku), `haul-truck` zjednodušen. Zdroj a výstup (sha256, velikost, trojúhelníky, rozměry, datum stažení) jsou v `assets/models/units2/MANIFEST.json`. Zdrojové soubory se do repozitáře nedávají (stahují se do `.cache/units2/raw` a ověřují se sha256).

## Budova Velitelství (`assets/models/hq/`)

- Název: `velitelstvi.glb` (zdroj v Blenderu zůstává u autora, v repozitáři není), model budovy Velitelství (typ `hq`).
- Autor: Pavel X. Rakušan, vlastní model vytvořený v Blenderu pro tuto hru. Licence: © 2026 Pavel X. Rakušan, vlastní dílo pro hru (žádný cizí asset).
- URL: žádná, model vznikl v tomto repozitáři.
- Úpravy: export do glTF (Blender glTF I/O), bez textur; hra z něj při načtení upeče barvy vrcholů, týmový materiál `team` přebarvuje. Sha256, trojúhelníky a materiály v `assets/models/hq/MANIFEST.json`.

## Těžký tank (`assets/models/tank_v2/`)

- Název: `tank_v2.glb`, model těžkého tanku (typ `htank`).
- Autor: Pavel X. Rakušan, vlastní model vytvořený v Blenderu pro tuto hru. Licence: © 2026 Pavel X. Rakušan, vlastní dílo pro hru (žádný cizí asset).
- URL: žádná, model vznikl pro tento repozitář (zdroj v Blenderu zůstává u autora, v repozitáři není).
- Úpravy: vlastní export do glTF (uzly `body` a `head`, materiály `team` a `vc`, barvy ve vrcholech), hra ho jen zmenší na délku 12,2 m. Sha256 a rozměry v `assets/models/tank_v2/MANIFEST.json`. Dříve používaný `assets/models/units2/htank.glb` zůstává jako záloha.

## Armáda v3 (`assets/models/armada/`)

- Soubory: 29 modelů `.glb` (vozidla tank, apc, arty, aav, scout, raider, mech, harv; letectvo heli, hcarrier, strike, recon, drone; budovy hq, barracks, refinery, factory, radar, repair, mg, rturret, aa, heliport, airbase, power, dorm, pump, depot, silo) a 6 modelů pěchoty `inf_<typ>.glb` (soldier, rocket, medic, engi, sniper, hero) na kostře `soldier.glb`, manifest `MANIFEST_inf.json`, export `tools/blender/armada/export_inf.py`.
- Autor: Pavel X. Rakušan, vlastní modely vytvořené v Blenderu pro tuto hru. Licence: © 2026 Pavel X. Rakušan, vlastní dílo pro hru (žádný cizí asset).
- URL: žádná, modely vznikly pro tento repozitář (zdroj `armada.blend` a `knihovna.blend` zůstává u autora, v repozitáři není, `.gitignore` vylučuje `*.blend`). Zdrojové skripty jsou v `tools/blender/armada/`.
- Úpravy: export `tools/blender/armada/export_glb.py` (sloučení do uzlů `body`/`head`/`spin*`/`usti*`, zjednodušení na herní rozpočet, barvy do `COLOR_0`, materiály `team`/`vc`/`glow`, kvantizace). Sha256, trojúhelníky, rozměry, pivoty a ústí v `assets/models/armada/MANIFEST.json`.

## Pěchota v4, lidští vojáci (`assets/models/inf2/`)

- Soubory: 6 modelů `inf_<typ>.glb` (soldier, rocket, medic, engi, sniper, hero; velitel obsahuje tři sítě `inf_hero@pra`, `@poust`, `@syn`) a `MANIFEST.json` (zdroje, sha256, trojúhelníky, výšky, ústí zbraní).
- Tělo: **Universal Base Characters [Standard]**, autor **Quaternius**, licence **CC0 1.0**, https://quaternius.com/packs/universalbasecharacters.html (stažení https://quaternius.itch.io/universal-base-characters, anonymní bezplatné stažení skriptem `tools/fetch_inf2.py`, sha256 balíku v MANIFESTu). Použité jen `Male.glb` a `Female.glb` (síť těla, váhy, barva pleti z textury). Původní soubory balíku v repozitáři nejsou.
- Kostra a animace: **SWAT** (`assets/models/soldier.glb`), autor Quaternius, CC0 1.0, https://poly.pizza/m/Btfn3G5Xv4. Jména kloubů a 6 klipů (Idle_Gun, Walk, Run, Run_Shoot, Idle_Gun_Shoot, Death), klouby přesunuté na proporce UBC a klipy přepočítané (IK paží ke zbrani v obou rukou, IK nohou).
- Výstroj, zbraně, uniformy a úpravy: Pavel X. Rakušan, vlastní dílo pro hru (skripty `tools/blender/inf2/`: decimace těla na ~2,6–3 k trojúhelníků, oblečení a maskování v barvách vrcholů, helmy, nosiče plátů, batohy, zbraně z vlastních low-poly dílů, export s `KHR_mesh_quantization`, bez textur).

## Věrnější mapa: výšky budov a ortofoto (`assets/map/`)

Obě sady jsou **CC BY 4.0** (https://creativecommons.org/licenses/by/4.0/), uvedení zdroje je povinné (ve hře v menu u zdrojů dat). Soubory jsou záměrně oddělené od `map.json` (OSM, ODbL), aby se licence nemíchaly. Zdroj, sha256, úpravy a datum stažení jsou v `assets/map/MANIFEST.json`, postup `tools/fetch_heights.py` a `tools/fetch_ortho.py`.

- **Výšky budov** (`heights.json`): data base © **IPR Praha**, služba Relativní výšky budov (https://gs-pub.praha.eu/imgs/rest/services/d3m/relativni_vysky_budov/ImageServer), licence CC BY 4.0. Úprava: zonální statistika (medián, u šikmých střech 85. percentil) nad půdorysy budov z `map.json`, výška po 0,1 m, budovy bez dostatečného pokrytí mají 0. Uvést: „Výšky budov © IPR Praha (CC BY 4.0)“.
- **Ortofoto** (`ortho_2048.jpg`, `ortho_4096.jpg`): **ČÚZK**, Ortofoto ČR (https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer), licence CC BY 4.0. Úprava: export 1 m/px v S-JTSK, převzorkováno na lokální osy mapy, zmenšeno, JPEG. Uvést: „Ortofoto © ČÚZK“ (s poznámkou o úpravě).

## Střechy historického centra (`data/buildings/ipr/`)

- **3D model budov (BD3)**: data base © **IPR Praha**, 3D model budov (open data IPR Praha, katalog „Budovy 3D“ uvádí CC BY). Úprava: střechy a profil stěn převedené do formátu PIR1 po dlaždicích L1 (`pipeline/build/ipr_roofs.py`, stahuje `pipeline/fetch/ipr_bd3.py`), souřadnice kvantované po 5 cm. Uvést: „data base © IPR Praha, 3D model budov (CC BY 4.0)“ (ve hře v menu a na úvodní obrazovce). **Před vydáním ověřit u IPR, že CC BY 4.0 platí i pro BD3 shapefile** (položky ArcGIS mají `licenseInfo` prázdné).

## Hlas hry (`assets/sounds/voice/`)

- **Model**: Pocket TTS Czech (`vvolhejn/pocket-tts-czech`, 6 vrstev, architektura Kyutai Pocket TTS, Hugging Face), váhy licence **CC BY 4.0**. Trénováno na korpusu **ParCzech4Speech** (ÚFAL, Univerzita Karlova, CC BY 4.0), hlasové vzorky mluvčích (`cs_m_zenisek`, `cs_f_nytrova`, `cs_m_rykala`, `cs_m_eybert`) jsou z téhož korpusu. Uvést: „Hlas: Pocket TTS Czech (vvolhejn), data ParCzech4Speech, ÚFAL UK, CC BY 4.0“.
- Hlášky velitelů (`pra`, `poust`, `syn`), rádio misí a události (`radio`) jsou vygenerované `tools/tts/gen_voice.py`, filtr (pásmová propust, lehké zkreslení, šum) ve stejném skriptu, výstup OGG Opus. Zdroj textů, sha256 a velikosti jsou v `assets/sounds/voice/MANIFEST.json`.

## Písmo Archivo (`assets/fonts/`)

- Autor: Omnibus-Type (Archivo), licence **SIL Open Font License 1.1** (text v `assets/fonts/OFL.txt`), zdroj https://github.com/google/fonts/tree/main/ofl/archivo. Použití a vložení do webu je dovolené, písmo se nesmí samostatně prodávat.
- Použití: `assets/fonts/archivo-var.woff2` (variabilní osy šířky 62–125 a váhy 100–900), načítá `beta2/css/ui.css`. Stahuje a podmnožuje `tools/fetch_fonts.py`.
- Úpravy: podmnožení na latinku a latin-ext (čeština), bez hintingu, převod TTF na woff2. Zdroj, sha256 a velikost jsou v `assets/fonts/MANIFEST.json`. Nahrazuje dřívější písmo Orbitron a Exo 2 (OFL), které bylo vložené jako base64.

## Poly Haven (textury terénu)

- Autor: Poly Haven a přispěvatelé, licence **CC0 1.0** (bez nutnosti uvádět autora), https://polyhaven.com/license
- Použití: `assets/textures/` (mapy diffuse a normal GL, zdroj 1K: soubory bez přípony zmenšené na 512 px, `*_1k` v 1024 px pro high, JPG/WebP), stahuje `tools/fetch_textures.py`.
- Úpravy: pouze zmenšení (Lanczos) a překódování; zdroje, sha256 a velikosti v `assets/textures/MANIFEST.json`.
- Sady:
  - `sand_01`: https://polyhaven.com/a/sand_01
  - `grass_ground`: https://polyhaven.com/a/grass_ground
  - `dry_mud_field_001`: https://polyhaven.com/a/dry_mud_field_001
  - `asphalt_02`: https://polyhaven.com/a/asphalt_02
  - `concrete_floor_worn_001`: https://polyhaven.com/a/concrete_floor_worn_001
  - `gravelly_sand`: https://polyhaven.com/a/gravelly_sand
  - `rock_face_03`: https://polyhaven.com/a/rock_face_03
  - `gravel_stones`: https://polyhaven.com/a/gravel_stones
