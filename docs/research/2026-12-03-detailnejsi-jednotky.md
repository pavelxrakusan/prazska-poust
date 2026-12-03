# Detailnější modely jednotek (rešerše 2026-12-03)

Navazuje na `docs/research/2026-12-01-faze3-modely.md` (Quaternius, poly.pizza, Kenney, itch.io, tam probrané věci se neopakují). Cíl: modely výrazně detailnější než dnešní (cca 1–8 tis. trojúhelníků na vozidlo, pěchota rigovaná s animacemi), licence CC0 / CC BY, celkem do 12 MB, soubor do 1,5 MB, jen git.

Metoda: čtení stránek zdrojů a hlaviček souborů. Nic nebylo staženo do repozitáře ani nainstalováno. Tevy čísla (trojúhelníky, MB) jsou ze stránek modelů, u jednoho modelu (Main Battle Tank, LOD2) jsem navíc přečetl JSON hlavičku GLB.

## Hlavní zjištění

1. **Našel se zdroj, který pokrývá většinu vozidel: tevy.dev** (https://tevy.dev/models, repo https://github.com/iruizsalinas/tevy). 1655 modelů, **všechno CC0 1.0** (kód webu MIT), GLB, tři LOD u každého. **LOD2 má 2–9 tis. trojúhelníků a 150–430 kB**, přesně ve vašem rozpětí. Modely mají pojmenované pohyblivé díly (`turret`, `gun`, `wheel_FL`, `rotor_*`, `boom`, `dump_body`), takže věž, rotor a kola jdou řídit z kódu stejně jako dnes.
2. **Pěchota z tevy nepochází** (v katalogu jsem našel jen statické civilní postavy: Casual Walker, Cyclist, Astronaut). Pro pěchotu zůstává **Quaternius** (rig + 24 klipů už máme u SWAT) a rozlišení rolí přes barvy a nasazené doplňky.
3. **Chybí hotový MLRS, PVO vůz a bitevní vrtulník.** Řešení: tevy podvozek + procedurální nástavba (viz tabulka).
4. **Mixamo je nevhodné** pro veřejný git: licence Adobe zakazuje redistribuci surových souborů postav a animací, GLB v repu by jí byl. Použití "zapečené ve hře" se obecně tvrdí jako povolené, ale repo je veřejné a licenci nelze ověřit z primárního textu (jen fóra Adobe).

## Důležitá technická past: tevy GLB nejdou přímo do hry

Přečtená hlavička `main-battle-tank/v1/lod2.glb`:

- `extensionsRequired`: **EXT_meshopt_compression, KHR_mesh_quantization, KHR_texture_basisu**
- 5 materiálů, 2 textury, obě `image/ktx2`; bez skinů a animací.
- Další použité: `KHR_materials_emissive_strength`, `KHR_materials_transmission` (okna, ta je třeba při konverzi vyhodit).

Důsledky pro projekt:
- `vendor/three-0.187.0/` neobsahuje `MeshoptDecoder` ani `KTX2Loader` s basis transcoderem (v `GLTFLoader.js` jsou jen odkazy). KTX2 transcoder je WASM, což by chtělo CSP `'wasm-unsafe-eval'`, a na to hlídač CSP v `index.html` není připraven.
- Doporučení: **jednorázová offline konverze v `tools/`** (nový `tools/fetch_tevy.py`): stáhnout LOD2, rozbalit meshopt (kvantizace na float), dekódovat KTX2 na PNG, zapéct do vertex colors nebo malé palety a uložit jako obyčejné GLB. Hra pak načítá jen běžné GLB, jak je zvyklá (`ugPrep` stejně zapéká textury do barev vrcholů kvůli CSP). Nástroj (`gltf-transform` + `ktx` z KTX-Software nebo `basisu`) by se musel doinstalovat do `.cache/`/`node_modules`, to jsem nedělal.
- Velikost po konverzi odhadem 150–350 kB na vozidlo (bez textur, s vertex colors), takže 15 vozidel zhruba 3–5 MB.

Nejistota: zda textury nesou jen barvu (pak zapečení do vertex colors projde), nebo i detail (opotřebení, špína), který se ztratí. Zjistí se po první konverzi jednoho modelu.

## Kandidáti

### A. tevy.dev (doporučeno pro vozidla a dron)

Společně: CC0 1.0, formát GLB (meshopt + KTX2, viz past), přímé stažení bez přihlášení (`https://tevy.dev/models/<id>/v1/lod2.glb`, verze v1 je pevná), verze v1 z období 27. 10. až 7. 11. 2026. Generický moderní/post-apokalyptický styl, matné, zaprášené, olivové a pouštní barvy, bez odkazu na konkrétní reálný stroj a bez chráněné IP. Textury u LOD2 jsou KTX2 (rozměry nezjištěny).

| Model (URL `https://tevy.dev/models/…`) | LOD2 trojúhelníky | LOD2 soubor | Pohyblivé díly | Pro jednotku |
|---|---|---|---|---|
| `main-battle-tank` | 6 221 | 288 kB | turret, gun, 14 kol, sprockety, poklopy | tank |
| `tracked-infantry-fighting-vehicle` | 5 191 | 269 kB | věž s dělem, poklopy, rampa, kola | BVP / obrněný transportér (pásový) |
| `military-utility-vehicle` | 5 844 | 242 kB | 4 kola, řízení, 4 dveře | průzkumný vůz (4×4, pouštní barva) |
| `dune-buggy` | 4 937 | 254 kB | 4 kola, řízení | průzkumný vůz / základ pro stíhače klanů |
| `armoured-scrap-truck` | 7 640 | 247 kB | 4 kola, dveře | pouštní stíhač (klany), po přidání raketových lafet |
| `haul-truck` (Mining Haul Truck) | 9 094 | 362 kB | dump_body, písty, kola, dveře | sběrač (důlní vůz); mírně nad 8 tis., jde zjednodušit |
| `tow-truck` | 5 487 | 266 kB | boom, boom_extension, hook, underlift, kola | opravárenský vůz s jeřábem |
| `mobile-crane` | 9 220 | 255 kB | 28 dílů, výložník, 4 podpěry | alternativa opravárenského vozu |
| `ambulance` | 5 362 | 244 kB | dveře, kola | sanitka (zdravotnický vůz) |
| `light-helicopter` | 3 912 | 428 kB | main rotor, tail rotor, dveře | vrtulník (bílá/modrá, nutné přebarvit a doplnit křidélka s raketami) |
| `utility-helicopter` | 4 634 | 432 kB | main rotor, tail rotor | vrtulník (červená/bílá, záchranářský) |
| `quad-rotor-recon-drone` | 2 412 | 149 kB | 4 rotory, gimbal | dron |
| `spherical-hover-sentry-drone` | 2 140 | 136 kB | orb_drone | dron (varianta pro klany) |
| `towed-howitzer` | 3 880 | 205 kB | hlaveň, rozchody, kola | rezerva: dělostřelectvo místo MLRS |
| `combat-mech` | 5 050 | 238 kB | nohy, paže, raketový modul | nepoužít (jiný žánr), jen jako rezerva |

Poznámka: u `tow-truck`, `mobile-crane`, `ambulance` je na stránce uvedeno jen LOD0 30–70 tis., LOD2 je ten použitelný.

Rizika tevy:
- **Původ neznámý**: stránka ani repo neuvádí autora ani to, zda jde o procedurální, ruční nebo AI tvorbu. Licence CC0 je deklarovaná vlastníkem katalogu. Repo: 62 commitů, 1 hvězdička, 3 forky, datum posledního commitu nezjištěno (modely mají data 27. 10. až 7. 11. 2026). Projekt je mladý a malý, proto stáhnout jednou a zapsat sha256 a datum do MANIFESTu. CC0 se zpětně odvolat nedá.
- **Styl se liší od Quaternius** (realističtější, špinavé, hranatější) a nejde o jeden autor s pěchotou. Řeší se jednotnou paletou frakcí a barvami vrcholů při pečení.

### B. Vinish (doplněk pro kolový 8×8)

- URL: https://vinish.dev/free-3d-models/military-vehicles
- Licence: **CC BY 4.0**, autor vinish.dev, příklad atribuce na stránce ("8x8 Armoured Carrier by vinish.dev, CC BY 4.0"). Stránka uvádí originální návrhy.
- Obsah: Main Battle Tank (23 852 trojúhelníků, 1,9 MB), **8x8 Armoured Carrier (19 894, 629 kB)**, 4x4 Patrol Vehicle (16 283, 739 kB), 6x6 Cargo Truck (24 159, 1 009 kB). GLB/glTF/OBJ/STL, texturované s normálovými mapami, věž, kanón a kola samostatné uzly, přímé stažení bez přihlášení (celý ZIP 1,7 MB).
- Problém: 16–24 tis. trojúhelníků, takže nutné zjednodušit (`gltf-transform simplify`) na ~6 tis.; detail normálové mapy se při tom neprojeví a při pečení do vertex colors se stejně ztratí.
- Vhodnost: **jediný nalezený kolový 8×8 APC s čistou licencí**. Pokud je pásový BVP z tevy dostačující, Vinish není potřeba.

### C. Pěchota

| Zdroj | Licence | Obsah | Trojúhelníky | Stažení | Animace | Hodnocení |
|---|---|---|---|---|---|---|
| **Quaternius SWAT** (už v repu, `assets/models/soldier.glb`) | CC0 (stránka poly.pizza), viz riziko QAL | 1 postava | 7 752, 1,56 MB | ano | 24 klipů (Idle, Walk, Run, Run_Shoot, Gun_Shoot, Death, HitRecieve, Interact …) | základ pro všechny role |
| **Quaternius Character Soldier** https://poly.pizza/m/PpLF4rt4ah | CC0 (Public Domain, stránka) | 1 postava s přilbou, tag Animated | nezjištěno | tlačítko Download (FBX/GLTF) | seznam nezjištěn | druhý model stejné kostry, ověřit po stažení |
| **Quaternius Ultimate Animated Character Pack** https://quaternius.com/packs/ultimatedanimatedcharacter.html | CC0 (stránka) | 52 animovaných postav | nezjištěno | zdarma, FBX/OBJ/Blend (bez GLB) | "mnoho" | pravděpodobně stejný rig/jména klipů jako SWAT; jména postav (zdravotník, dělník) se nepodařilo ověřit |
| Quaternius Universal Base Characters + Universal Animation Library https://quaternius.com/packs/universalbasecharacters.html | CC0 (stránka) | 6 základních těl, 20 účesů; UAL 130+ klipů, jen část zdarma | **průměr 13 tis.**, příliš mnoho | ano | ano, univerzální rig | nevhodné pro 20–120 px jednotky, jen jako rezerva |
| Kenney Mini Characters (v2.0, 7. 11. 2026) https://kenney.nl/assets/mini-characters | CC0 | 40 assetů, animované | nezjištěno | ano | seznam nezjištěn | chibi styl, nesedí k realistickým vozidlům |
| Kenney Animated Characters Protagonists (v1.2, 30. 11. 2026) | CC0 | 10 postav | nezjištěno | ano | nezjištěno | civilní/sci-fi, nízká priorita |
| Sketchfab "Military RTS Character 1" (britdawgmasterfunk) | **CC BY 4.0** (název říká CC0, přepínač Sketchfabu to nedovolil) | 1 postava, ~10 tis. trojúhelníků, 2k textury | 10 000 | ano | **není rigovaná** | nevhodné |
| Mixamo | Adobe, není CC | | | s přihlášením | | **nevhodné** (viz výše) |

Doporučení pro pěchotu (cena/přínos): **nepřidávat nové postavy, vyrobit role ze SWAT (a případně Character Soldier)**:

| Role | Jak |
|---|---|
| pěšák | SWAT, barvy frakce |
| raketometník | SWAT + procedurální trubka na rameni (připojit na kost `Shoulder.R`/`UpperArm.R`) |
| odstřelovač | SWAT + dlouhá puška (štíhlý válec na `Wrist.R`), maskovací barva |
| ženista | SWAT + batoh a nářadí (kvádr + palice) |
| zdravotník | SWAT + bílá/červená výbava, kříž z dvou kvádrů na zádech |
| velitel (hrdina) | SWAT + barevný pruh/baret, o ~10 % větší |

Po prověření obsahu "Ultimate Animated Character Pack" by se mohly přidat 1–2 skutečné odlišné postavy (nutná konverze FBX na GLB).

### D. Zamítnuté nebo záložní

| Zdroj | Důvod |
|---|---|
| Sketchfab "Military Landvehicle Kit 1.2 (CC0)" (britdawgmasterfunk) https://www.sketchfab.com/3d-models/military-landvehicle-kit-12-cc0-91f495435f624d8b97a768f692aa6ce9 | CC BY 4.0, **3,5 mil. trojúhelníků**, kit na sestavení, nepoužitelné |
| Zsky Low Poly Military Vehicles https://zsky2000.itch.io/low-poly-military-vehicles | CC BY 4.0, 9 vozidel, ZIP 4,7 MB, FBX/OBJ/Blend, názvy a trojúhelníky nezjištěny, pay-what-you-want (stažení bez přihlášení neověřeno). Poly.pizza verze CC BY 3.0. Záložní zdroj |
| Quaternius Animated Tanks Pack | CC0, už použito (tank 6 064, htank 11 402) |
| rg-poly Army Pack Cute Series https://rg-poly.itch.io/army-pack-cute-series | CC0, ale plná verze od 15 USD, volná jen 96 náhodných modelů, cartoon styl |
| EH98 Low Poly Armor Free Sample, craftuz Free Low Poly Tanks, Low-Poly Military Kit Free | licence u všech nepotvrzena |
| OpenGameArt "heavy tank extra low poly RTS" https://opengameart.org/content/heavy-tankextra-low-poly-rts | CC0, GLB, ~1 100 plošek, ale stránka vrací 403, nelze ověřit; je to nižší detail než dnešek |
| OpenGameArt military vehicles pack (node 126407) | CC BY 4.0, 9 modelů, FBX/OBJ/Blend, stránka 403, nelze ověřit |
| CGTrader, Fab, Unity Asset Store, Synty | placené nebo vlastní licence |

## Doporučené sady

### Sada 1 (doporučeno): tevy LOD2 pro vozidla + Quaternius SWAT pro pěchotu

Jeden styl vozidel (generický moderní, špinavý), pěchota ve stylu Quaternius, sjednocení přes paletu a vertex colors.

| Jednotka | Zdroj | Co doplnit procedurálně |
|---|---|---|
| pěšák, velitel, raketometník, odstřelovač, ženista, zdravotník | Quaternius SWAT (stávající) | doplňky na kostech (viz tabulka C) |
| sběrač | tevy `haul-truck` | nic (dump_body se může zvedat při vykládce) |
| průzkumný vůz | tevy `military-utility-vehicle` nebo `dune-buggy` | kruhový držák se zbraní |
| tank | tevy `main-battle-tank` | nic |
| těžký tank | tevy `main-battle-tank` ×1,25 + boční sukně/dvojitá věž z primitiv, nebo ponechat Quaternius `htank` | boční pancíř |
| pouštní stíhač | tevy `armoured-scrap-truck` (klany) nebo `dune-buggy` | 2 raketové lafety na korbě |
| raketomet (MLRS) | tevy podvozek (`haul-truck`/`armoured-scrap-truck`/`tow-truck`) | **raketový blok 12–16 trubek** (kvádr s otvory) |
| PVO vůz | tevy `tracked-infantry-fighting-vehicle` | radar (talíř), 4 trubky raket, nová věž |
| bitevní vrtulník | tevy `light-helicopter` (přebarvit) | křidélka s raketovými kontejnery, kulomet pod nosem |
| dron | tevy `quad-rotor-recon-drone` (nebo `spherical-hover-sentry-drone`) | nic |
| opravárenský vůz | tevy `tow-truck` | žlutý maják, kufr s nářadím |
| sanitka (nová) | tevy `ambulance` | přebarvit kříž |
| obrněný transportér | tevy `tracked-infantry-fighting-vehicle` (pásový BVP) | nic |

Pokrytí: všech 13 jednotek, z toho 10 vozidel čistě hotovým modelem, 3 s menší nástavbou (MLRS, PVO, vrtulník). Odhad velikosti: 12 vozidel × 150–350 kB + SWAT 1,5 MB = **4–6 MB**, do limitu 12 MB se vejde s rezervou. Každé vozidlo musí projít přes konverzi (past výše).

### Sada 2 (záloha, dokud nebude vyřešena konverze tevy): Quaternius + Vinish

- Tank a těžký tank: Quaternius `tank.glb`/`htank.glb` (už v repu).
- Kolový 8×8 APC: Vinish `8x8 Armoured Carrier` (CC BY 4.0, zjednodušit na ~6 tis.). Tank, 4×4 patrol a 6×6 truck od Vinishe lze použít jako detailnější alternativy (průzkumný vůz, sběrač) po zjednodušení, **ale pozor na licenci CC BY: nutná atribuce ve hře a v `assets/LICENSES.md`**.
- Zbytek zůstane jako dnes (Quaternius SUV a truck, kazuma vrtulník, NateGazzard dron CC BY).

Menší zisk, větší práce se zjednodušením, nižší jednotnost.

## Navrhované kroky (nic z toho jsem neudělal)

1. Vyzkoušet konverzi jednoho modelu (`main-battle-tank` LOD2): meshopt decode, KTX2 decode, pečení do vertex colors, ověřit vzhled ve hře (vstup: `tools/fetch_env.py` jako vzor stahovacího nástroje). Rozhodne, zda je sada 1 průchodná.
2. Zapsat do `assets/models/MANIFEST.json` a `assets/LICENSES.md`: URL (verze `v1`), CC0, datum, sha256 zdrojového i výsledného GLB, trojúhelníky.
3. Přiřazení uzlů k `UNITGLB` (`turret`→`head`, `gun`, `rotor_*`→`spin`/`spin2`, kola `wheel_*`).
4. Nástavby (MLRS, PVO, křidélka) přidat procedurálně v `ugPrep`.
5. Pěchotní doplňky na kostech a barvy frakcí.

## Nejistoty

- **Konverze tevy** (meshopt + KTX2): nevyzkoušeno, nástroje nejsou nainstalovány. Neznámé rozlišení a obsah KTX2 textur.
- **Původ a autorství tevy**: neuvedeno. CC0 jen podle prohlášení vlastníka katalogu. Mladý projekt (1 hvězdička), mohl by zmizet (proto zkopírovat do repa a zapsat sha256).
- **Počty trojúhelníků u tevy jsou ze stránek modelů** (LOD2), po konverzi a zjednodušení se mohou lehce lišit. Hranice 8 tis. se u `haul-truck` (9 094) a `mobile-crane` (9 220) mírně překračuje.
- **Jméno postav v Quaternius Ultimate Animated Character Pack** a jeho trojúhelníky nezjištěny, stránka je neuvádí. Nezkoušel jsem poly.pizza hledání pro každého zvlášť.
- **Quaternius licence**: stránky balíků říkají CC0, ale `quaternius.com/license.html` je QAL v1.0 (8/28/2026), která zakazuje redistribuci samotných assetů (rizikové pro veřejný git). Podle paměti projektu to Pavel už vědomě přijal (2026-12-01), tady jen připomenutí. Tevy a Vinish toto riziko nemají.
- **Zsky itch.io balík**: licence potvrzena, ale obsah (9 vozidel) a polygony nezjištěny, stažení bez přihlášení neověřeno.
- Stránky OpenGameArt vracely 403, jejich údaje jsou jen z vyhledávání.
- Kenney Mini Characters a Protagonists: formáty a seznamy animací nezjištěny.
- Vzhled a výkon v enginu (jednotnost stylu tevy vs. Quaternius) se z textů posoudit nedá.

## Zdroje

- https://tevy.dev/models , https://tevy.dev/ , https://github.com/iruizsalinas/tevy
- https://tevy.dev/models/main-battle-tank , /tracked-infantry-fighting-vehicle , /military-utility-vehicle , /dune-buggy , /armoured-scrap-truck , /haul-truck , /tow-truck , /mobile-crane , /ambulance , /light-helicopter , /utility-helicopter , /quad-rotor-recon-drone , /spherical-hover-sentry-drone , /towed-howitzer , /combat-mech
- https://tevy.dev/models/main-battle-tank/v1/lod2.glb (hlavička GLB)
- https://vinish.dev/free-3d-models/military-vehicles
- https://github.com/SasquatchPDX/godot-military-assets (rozcestník)
- https://quaternius.com/license.html , https://quaternius.com/packs/ultimatedanimatedcharacter.html , https://quaternius.com/packs/universalbasecharacters.html , https://quaternius.com/packs/universalanimationlibrary2.html , https://poly.pizza/m/PpLF4rt4ah
- https://kenney.nl/assets/mini-characters , https://kenney.nl/assets/animated-characters-protagonists
- https://www.sketchfab.com/3d-models/military-landvehicle-kit-12-cc0-91f495435f624d8b97a768f692aa6ce9 , https://sketchfab.com/3d-models/military-rts-character-1-cc0-908065a7006443b29edca30276750a6d
- https://zsky2000.itch.io/low-poly-military-vehicles , https://rg-poly.itch.io/army-pack-cute-series
- Mixamo licence (jen fóra Adobe): https://community.adobe.com/questions-696/mixamo-faq-licensing-royalties-ownership-eula-and-tos-589400
