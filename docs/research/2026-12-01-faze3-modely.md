# Fáze 3: hotové 3D modely jednotek (rešerše 2026-12-01)

Cíl: nahradit modely skládané z kvádrů a válců hotovými low-poly modely. Rozpočet: celá fáze 3 zhruba 10-15 MB v gitu, jeden soubor do 2 MB, licence CC0 nebo CC BY s uvedením autora, formát glTF/GLB.

Metodická poznámka: nástroje této rešerše uměly číst jen textový obsah stránek. **Počty trojúhelníků a velikosti souborů se u většiny sad nepodařilo zjistit** (poly.pizza ani Quaternius je na stránkách neuvádějí). Všude, kde je v tabulce "?", je potřeba model po stažení změřit (např. `gltf-transform inspect`), než se rozhodne. Nic nebylo staženo do repozitáře.

## Shrnutí doporučení

1. Základ stylu a pěchota: **Quaternius** (CC0, jednotný low-poly styl, animované postavy, tanky, obrněná auta) přes poly.pizza (GLB/GLTF jednotlivě, takže se nestahují celé balíky) a balíky na quaternius.com.
2. Vozidla, která Quaternius nemá (transportér, raketomet, protiletadlové vozidlo, vrtulník): doplnit z poly.pizza modely autorů **J-Toastie, madtrollstudio, Zsky, Alex Safayan** (všechno CC BY 3.0, nutné uvést autora) a CC0 balík **Low Poly Battle Pack** (itch.io, lightning-poly).
3. Animace pěchoty navíc: **Quaternius Universal Animation Library** (CC0, 120+ animací, GLB, univerzální humanoidní rig, obsahuje střelbu, smrt, běh).
4. Červ: neexistuje hotový "pouštní červ" s jasnou licencí. Použít **Quaternius Worm** (CC0) jako základ nebo ho udělat procedurálně (segmentované tělo, vlastní animace v kódu). Procedurální varianta je bezpečnější proti podobnosti s Dunou.

## Licence, na co dát pozor

- **Quaternius**: stránky balíků uvádějí "CC0" ("free to use in personal and commercial projects"). Ale `https://quaternius.com/license.html` je dnes **Quaternius Asset License (QAL) v1.0, aktualizováno 8/28/2026**. Podle shrnutí stránky: "You can use these assets, free of charge, in personal, educational, and commercial games", "No attribution is required", ale 3(a) zakazuje "extract, repackage, sublicense, sell, or otherwise redistribute the Assets" (jako samostatné assety, ne hotový produkt) a podle sekce 7 platí verze licence platná v době získání assetů. **Riziko:** veřejný git repozitář s nahranými `.glb` soubory může být vykládán jako redistribuce. Doporučení: v repu držet jen zpracované, spojené a zmenšené modely uvnitř hry (ne původní balíky ani celé sady), zapsat datum stažení a verzi licence do `CREDITS`/README a (pokud chceme jistotu) napsat autorovi. Modely stažené přes poly.pizza jsou označené "Public Domain (CC0)", ale také tam jde o to, co je skutečně v souboru. Nejsem právník, jde o výklad.
- **CC BY 3.0** (poly.pizza, OpenGameArt): stačí uvést autora, název a licenci, např. na obrazovce "O hře"/`CREDITS.md`. Je to přípustné podle zadání, ale musí se to opravdu udělat.
- **Mixamo** (Adobe): animace jsou zdarma, ale nejsou CC0/CC BY (vlastní licence Adobe). Pro "jen CC0/CC BY" pravidlo je nevhodné, nahradit Quaternius Universal Animation Library.
- **Kenney**: vše CC0, ale ve 3D nemá vojenské vozidlové sady (viz níže).

## Sady a modely

### 1. Quaternius, Animated Tanks Pack
- URL: https://quaternius.com/packs/animatedtanks.html
- Licence: stránka uvádí CC0 ("free to use in both personal and commercial projects"), červen 2019. Viz ale poznámka k QAL výše.
- Obsah: 4 animované tanky. Formáty FBX, OBJ, Blend (bez GLB, převod přes Blender nebo `gltf-transform`/FBX2glTF).
- Trojúhelníky: ? (Quaternius tanky bývají do ~2-3 tis.). Velikost: ?
- Animace: ano (neupřesněno, pravděpodobně věž/hlaveň a pásy).
- Vhodnost: vysoká pro tank. Chce se po převodu ověřit pivoty věže.
- Jednotlivé tanky v GLB na poly.pizza (CC0): https://poly.pizza/m/Dc4k4CooN3 (Tank, 2022, FBX/GLTF), další např. https://poly.pizza/m/j59k7ctnZM, https://poly.pizza/m/FA5daiyZQq.

### 2. Quaternius, Ultimate Modular Men Pack
- URL: https://quaternius.com/packs/ultimatemodularcharacters.html
- Licence: CC0 podle stránky.
- Obsah: 11 postav, každá ze 4 vyměnitelných částí. 24 animací. FBX, OBJ, Blend (zmíněno i glTF).
- Trojúhelníky: ?. Velikost: ?
- Vhodnost: střední, spíš civilní/fantasy postavy. Pro pěchotu lepší níže.

### 3. Quaternius, Character Soldier / Soldier / SWAT (poly.pizza)
- https://poly.pizza/m/PpLF4rt4ah (Character Soldier, **CC0**, animated, FBX/GLTF, 2022-12-16)
- https://poly.pizza/m/oAArCNHjFB (Soldier, **CC BY 3.0** podle stránky, animated, 2022-04-10, tedy ne CC0, nutné uvést autora)
- https://poly.pizza/m/Btfn3G5Xv4 (SWAT, Quaternius, licence neověřena)
- Trojúhelníky: ?. Animace: tag "Animated", jména animací neuvedena (u Quaternius typicky Idle, Walk, Run, Shoot/Gun, Death).
- Vhodnost: vysoká pro pěchotu, jednotný styl s tanky. Ověřit, které animace skutečně mají (potřeba idle, chůze/běh, střelba, smrt).

### 4. Quaternius, Universal Animation Library (volitelně)
- URL: https://quaternius.com/packs/universalanimationlibrary.html (existuje i verze 2)
- Licence: CC0. Existuje bezplatná "Standard" část.
- Obsah: 120+ animací (chůze/běh v 8 směrech, sprint, smrt, boj a střelba s pistolí/puškou, emotes). Formáty FBX, GLB, Blend. Univerzální humanoidní rig pro retargeting.
- Vhodnost: dobrá, když chceme jednu sadu animací pro více postav (Three.js `AnimationMixer`, stejná kostra). Pozor: při retargetingu se musí shodovat jména kostí. Velikost animací v GLB může být jednotky stovek kB až MB, ořezat jen potřebné klipy.

### 5. Quaternius, Animated Monster Pack a Worm
- https://quaternius.com/packs/animatedmonster.html (CC0, 4 animované příšery, FBX/OBJ/Blend)
- https://poly.pizza/m/KiNAaBa4cK (Worm, Quaternius, **CC0**, FBX/GLTF, 2022-06-20, animace neuvedena)
- Vhodnost pro červa: nízká až střední. Je to roztomilý červ, ne obří pouštní tvor. Doporučuji procedurální tvorbu (segmenty s fázovým posunem), tím se vyhneme jakékoli podobnosti s Dunou.

### 6. Quaternius vozidla na poly.pizza
- Truck Armored: https://poly.pizza/m/VvX8nmoCN5 (**CC0**, 2024-03-17), Pickup Truck Armored: https://poly.pizza/m/RUwMItmU4B, Truck: https://poly.pizza/m/cXw6oiFtZ8, Pickup Truck: https://poly.pizza/m/qn4grQgHm8, Pickup Tank (cisterna?): https://poly.pizza/m/c6E9QTukqK (licence a podoba neověřena).
- Vhodnost: obrněný transportér (Truck Armored), nákladní auto, případně cisterna/sběrač (Truck Tank z KolosStudios https://poly.pizza/m/64ayx6pW3O, licence neověřena). Stejná autorská ruka jako tanky.

### 7. Další modely z poly.pizza (CC BY 3.0, nutné uvést)
- Helicopter, Zsky: https://poly.pizza/m/hG2Qr0A3zR (**CC BY 3.0**, 2021, FBX/GLTF). Zsky má i Light Tank, Truck.
- M939 Truck, J-Toastie: https://poly.pizza/m/y8lBpvMlim (**CC BY 3.0**, 2024, FBX/GLTF). Cargo Truck od J-Toastie https://poly.pizza/m/Fy3WI3uXNQ (licence neověřena).
- Humvee, madtrollstudio: https://poly.pizza/m/Ebryot9iKM (**CC BY 3.0**, 2024). Madtrollstudio má také Soldier a Military man.
- Military Truck, Alex Safayan: https://poly.pizza/m/3XAD5t0Djqv (**CC BY 3.0**, 2018, OBJ/GLTF).
- Vhodnost: dobrá pro doplnění chybějících typů (vrtulník, transportér, nákladní auto), ale **různí autoři = riziko nejednotného stylu** a barevnosti (sjednotit materiály a paletu v kódu).
- Poly by Google (spousta helikoptér, letadel, vozidel): na poly.pizza jsou pod CC BY 3.0, kvalita a styl velmi různé.

### 8. Low Poly Battle Pack (lightning-poly, itch.io)
- URL: https://lightning-poly.itch.io/low-poly-battle-pack
- Licence: **CC0** (stránka odkazuje na CC0 1.0).
- Obsah: stylizovaná low-poly vozidla, zbraně a prostředí. Formáty .fbx (4,1 MB), .dae.zip (4,3 MB), .blend (8,2 MB). Bez GLB (převod nutný). Trojúhelníky ?, animace nejspíš ne.
- Vhodnost: střední, dobrý zdroj statických vozidel pod CC0. Prohlédnout screenshoty na stránce.

### 9. Low Poly Helicopter with animations (kumasousa, itch.io)
- URL: https://kumasousa.itch.io/low-poly-helicopter-with-animations
- Licence: **CC0** ("CC0 license. free for commercial use or anything you want").
- Obsah: jeden vrtulník, FBX, zip 62 kB (velmi malý). Animace neupřesněny (asi rotor). Trojúhelníky ?.
- Vhodnost: dobrá jako CC0 vrtulník, ověřit vzhled a převést do GLB.

### 10. Pixelmannen, Low-poly tank assets (OpenGameArt)
- URL: https://opengameart.org/content/low-poly-tank-assets (stránka vrátila 403, údaje jsou z výsledku vyhledávání)
- Licence: CC0 podle výsledku vyhledávání, rok 2015. Starý a neověřený formát. Vhodnost: záložní.

### 11. Kenney
- Kenney je CC0, ale ve 3D nemá vojenské vozidlové sady. Ověřeno: Car Kit (CC0, 45 assetů, civilní auta), Animated Characters Protagonists (CC0, 10 postav, animované, poslední aktualizace v1.2 30. 11. 2026). Hotová "Tank Kit" stránka neexistuje (404).
- Vhodnost: Car Kit pro civilní provoz a figuríny; postavy jsou spíš civilní/sci-fi. Nízká priorita.

### Nevhodné nebo nejisté (neuvádět do hry)
- Widgeon "3d Low Poly Military Vehicles" (itch.io, tank, vrtulník, obrněné auto, OBJ): licence neuvedena v dostupném textu, pay-what-you-want. Nevhodné, dokud není jasná licence.
- CraftUz "Free Low Poly Tanks Pack" (itch.io, GLB): licence neověřena.
- Sami "Helicopter" (Huey, itch.io): "free to use commercially, credit me in a comment", nejasné. Také vypadá jako konkrétní reálný stroj.
- CGTrader "royalty free", Unity Asset Store, Fab: komerční licence, ne CC. Nevhodné.
- Sketchfab: bez ověření konkrétní licence nezařazeno (nedostupné pro tento průzkum).
- Mixamo: licence Adobe (viz výše).

## Doporučení podle typů jednotek

| Jednotka | Doporučený zdroj | Licence | Poznámka |
|---|---|---|---|
| Pěchota (idle, chůze/běh, střelba, smrt) | Quaternius Character Soldier (poly.pizza) + případně Universal Animation Library | CC0 | ověřit, které animace skutečně obsahuje |
| Tank | Quaternius Animated Tanks / Tank (poly.pizza) | CC0 | FBX, převést do GLB |
| Obrněný transportér | Quaternius Truck Armored, nebo Humvee (madtrollstudio) | CC0 / CC BY 3.0 | |
| Nákladní auto | Quaternius Truck nebo J-Toastie M939 | CC0 / CC BY 3.0 | |
| Cisterna, sběrač (harvester) | Quaternius Pickup Tank / KolosStudios Truck Tank, nebo upravit nákladní auto | ověřit | harvester pravděpodobně nutno složit z existujících částí |
| Dělostřelectvo, raketomet | chybí hotový model | | složit z nákladního auta + vlastní nástavba |
| Protiletadlové vozidlo | chybí | | tank/transportér + vlastní věž z primitiv |
| Vrtulník | kumasousa (CC0) nebo Zsky (CC BY) | CC0 / CC BY 3.0 | |
| Letadlo | Poly by Google / jiné | CC BY 3.0 | nízká priorita |
| Obří červ | procedurální + Quaternius Worm jako reference | CC0 | nekopírovat Dunu |

## Co chybí
Raketomet/dělostřelectvo, protiletadlové vozidlo, harvester s vlastním vzhledem a transportní vrtulník ve stejném stylu. Doporučuji tyto kusy dostavět vlastními úpravami (spojení hotových dílů v Blenderu a barevná paleta).

## Barvení týmu
Žádná z prověřených sad nemá přednastavený "team color". Postup: (a) při konverzi do GLB dát na tým vyhrazený materiál (např. pojmenovaný `team`) a v kódu mu měnit `material.color` při klonování (`SkeletonUtils.clone` + vlastní materiál na jednotku), nebo (b) tintovat podle jména materiálu už při načtení. Pro low-poly modely s plnými barvami materiálů (Quaternius používá materiály, ne atlasy) je to nejjednodušší. Je potřeba udělat ručně v Blenderu u každého modelu (vybrat faces, přiřadit materiál `team`).

## Velikost a rozpočet
Vyžaduje měření. Orientační odhad: 15-20 modelů po 50-300 kB (GLB, Draco/meshopt nebo bez, bez textur) = 2-5 MB, plus animace postavy (asi 0,3-1 MB). Do 10-15 MB se vejdeme s rezervou, hlavní riziko není velikost, ale licence a jednotnost stylu. Poznámka: Three.js r187 umí načíst `GLTFLoader` a `SkeletonUtils` z addonů (v `vendor/three-0.187.0/` ověřit, že jsou obsažené).

## Nejistoty
- Počty trojúhelníků a velikosti souborů nezjištěny (stránky je neuvádějí a nešlo stahovat).
- Přesný obsah a seznam animací u Animated Tanks a u Character Soldier nezjištěn.
- Quaternius QAL v1.0 (8/28/2026) vs. CC0 na stránkách balíků: vliv na veřejný repozitář je výklad shrnutí stránky, ne plné znění. Doporučuji přečíst plný text `license.html` a při pochybnostech napsat autorovi.
- Licence u poly.pizza se liší model od modelu (CC0 vs CC BY 3.0 u stejného autora), vždy ověřit na stránce modelu v den stažení a zapsat do `CREDITS`.
- Sketchfab CC0 nebylo možné prohledat, mohou tam být kvalitnější vrtulníky a transportéry.
- Stylová jednotnost míchání autorů se musí posoudit až vizuálně v enginu.

## Zdroje
- https://quaternius.com/ , https://quaternius.com/license.html
- https://quaternius.com/packs/animatedtanks.html
- https://quaternius.com/packs/ultimatemodularcharacters.html
- https://quaternius.com/packs/universalanimationlibrary.html
- https://quaternius.com/packs/animatedmonster.html
- https://kenney.nl/assets/car-kit , https://kenney.nl/assets/animated-characters-protagonists
- https://poly.pizza/search/tank , /helicopter , /soldier , /truck , /worm a jednotlivé modely uvedené výše
- https://kumasousa.itch.io/low-poly-helicopter-with-animations
- https://lightning-poly.itch.io/low-poly-battle-pack
- https://opengameart.org/content/low-poly-tank-assets
