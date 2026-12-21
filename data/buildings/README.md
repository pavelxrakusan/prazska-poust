# Budovy beta2 (dlaždice L1, formát PBD1)

Generuje `pipeline/` (`fetch/ruian_budovy.py`, `fetch/ipr_vysky_raster.py`, `build/terrain.py`, pak `build/buildings.py`). Tato složka se necommituje (`.gitignore`), dlaždice i `manifest.json` jdou kdykoli přegenerovat.

Atribuce: **Budovy: RÚIAN © ČÚZK, CC BY 4.0; výšky budov data base © IPR Praha, CC BY 4.0; DMR 5G © ČÚZK; odvozeno (výšky, typy střech).** (stejný text je v `manifest.json`, `attribution`).

## Odkud co je

| údaj | zdroj |
|---|---|
| půdorys (polygony, díry), využití, podlaží, konstrukce, č. domovní, rok, byty, výtah, plochy | RÚIAN stavební objekty (ČÚZK) |
| výška okapu a hřebene, typ střechy, sklon, orientace | raster „relativní výšky budov“ IPR Praha (ImageServer, 1 m/px, výška střech nad terénem) |
| výška paty, rozpětí terénu | DMR 5G (ČÚZK), dlaždice terénu L3 (2 m, domácí výřez) a L1 (10 m) |

Souřadnice jsou stejné jako u terénu (`beta2/data/terrain/README.md`): `world_x = E - E0`, `world_z = -(N - N0)`, S-JTSK, 1 jednotka = 1 m, výška v m n. m. Mřížka a pojmenování dlaždic jsou **stejné jako terén L1**: dlaždice `(tx, tz)` je čtverec 1280 m, `x in [tx*1280, (tx+1)*1280]`, `z` analogicky. Budova patří dlaždici podle **těžiště** vnějšího prstence (nekrájí se, může přesahovat do sousedů). Soubor: `L1/{tx}_{tz}.bin`. Dlaždice existují jen tam, kde jsou budovy.

## Soubor .bin

Celý soubor je **gzip** (`mtime = 0`, přípona není `.gz`, aby server nepřidal `Content-Encoding`; dekodér pozná podle `1f 8b`, jestli ještě rozbalovat). Po rozbalení, little-endian:

| část | obsah |
|---|---|
| hlavička 36 B | `PBD1` (4 B), verze u8 (1), úroveň u8 (1), `recordSize` u16 (72), `tx` i32, `tz` i32, `n` u32 (počet budov), `nRings` u32, `nVerts` u32, `strBytes` u32, `xyQuant` f32 (0,05) |
| záznamy | `n` x 72 B, pořadí podle `kod` (seznam polí níže) |
| délky prstenců | `nRings` x u16 (počet vrcholů prstence) |
| vrcholy | `nVerts` x (i16 x, i16 z), jednotka `xyQuant` = 5 cm, **lokálně k počátku dlaždice** (`x = qx * 0,05 + tx*1280`); rozsah ±1638 m |
| texty | UTF-8 halda čísel domovních |

Prstence: budova `i` má `ring_count` prstenců od indexu `ring_start` v tabulce délek, vrcholy po sobě v pořadí tabulky. Prstenec nemá opakovaný první bod. **Vnější prstenec má v rovině (x, z) kladnou plochu** (vzorec tkaniček `sum(x_i z_{i+1} - x_{i+1} z_i)`), **díra (vnitřní dvůr) zápornou**; díra následuje svůj vnější prstenec (vícedílné objekty mají víc vnějších prstenců, `flags` bit 0). Půdorys je zjednodušený Douglas-Peuckerem 0,3 m; kvantizace přidá ≤ 3,6 m·10⁻² (≤ 5 cm, hlídá test).

### Pole záznamu (72 B)

Výškové údaje jsou po 0,1 m (`u16`). `eave` a `ridge` jsou **nad patou** (`foot`).

| pole | typ | význam |
|---|---|---|
| `kod` | u4 | kód stavebního objektu RÚIAN (jedinečný) |
| `iskn` | u4 | ISKN id budovy (`isknbudovaid`), 0 = není |
| `ring_start`, `str_off` | u4 | index prstence, offset textu v haldě |
| `zastavena`, `podlahova`, `obestaveny` | u4 | zastavěná plocha (m²), podlahová plocha (m²), obestavěný prostor (m³) z RÚIAN, 0 = neuvedeno |
| `cast_obce` | u4 | kód části obce |
| `foot` | u2 | výška paty = 5. percentil terénu DMR pod půdorysem, `h = 150 + foot*0,1` (m n. m.) |
| `eave`, `ridge` | u2 | výška okapu a hřebene nad patou, 0,1 m |
| `cx`, `cz` | i2 | střed orientovaného obdélníku střechy, 0,1 m, lokálně k počátku dlaždice |
| `rect_a`, `rect_b` | u2 | poloviční rozměry obdélníku: **ve směru hřebene** a kolmo na něj, 0,1 m |
| `ridge_len` | u2 | délka hřebene, 0,1 m (0 u plochých, pultových, stanových) |
| `ridge_off` | i2 | posun hřebene od osy obdélníku kolmo na hřeben (ve směru `azim` + 90°), 0,1 m |
| `byty` | u2 | počet bytů, 65535 = neuvedeno |
| `rok` | u2 | rok dokončení (z `dokonceni`), 0 = neuvedeno |
| `area` | u2 | plocha půdorysu z geometrie, m² |
| `str_len` | u1 | délka čísla domovního (bajty UTF-8) |
| `podlazi` | u1 | počet nadzemních podlaží, 0 = neuvedeno (RÚIAN ve vrstvě podzemní podlaží neuvádí) |
| `vyuziti` | u1 | způsob využití (číselník `codelists.vyuziti`) |
| `konstrukce` | u1 | druh konstrukce (`codelists.konstrukce`; 4 a 41–43 = stěnové panely) |
| `vytah` | u1 | 1 s výtahem, 2 bez, 9 nezjištěno, 0 neuvedeno |
| `vytapeni` | u1 | způsob vytápění |
| `typ_so` | u1 | typ stavebního objektu (č. p., č. ev., bez čísla) |
| `roof` | u1 | typ střechy: 0 plochá, 1 pultová, 2 sedlová, 3 valbová, 4 stanová, 5 složitá |
| `azim` | u1 | azimut: úhel v rovině (x východ, z jih) od +x k +z, `úhel = azim/256 * 2π`; **hřeben** (sedlová, valbová, stanová: osa hřebene, směr jen do 180°), u **pultové směr vzestupu** střechy, u ploché a složité delší osa půdorysu |
| `slope` | u1 | sklon střechy ve stupních (0 u ploché a složité) |
| `hsrc` | u1 | zdroj výšky: 0 raster IPR, 1 záloha z počtu podlaží (3 m na patro + 1 m), 2 záloha podle využití |
| `fit_rms` | u1 | střední chyba proložení střechy rastrem v cm (255 = max), 0 u zálohy |
| `terr_range` | u1 | rozpětí terénu pod půdorysem (p95 − p5), 0,1 m, max 25,5 m (pro základy na svazích) |
| `flags` | u1 | bit 0 vícedílný objekt, bit 1 záložní typ střechy (z využití), bit 2 bez signálu v rastru IPR |
| `ring_count` | u1 | počet prstenců |

`manifest.json` obsahuje totéž (`fields`: jméno, typ, offset, popis), **číselníky** kód → český text (`codelists`: využití, konstrukce, výtah, vytápění, typ SO, typy střech, zdroje výšky, příznaky), seznam dlaždic (`tx, tz, počet, bajty, sha256`) a statistiky.

## Typy střech a jejich parametry

Střecha se prokládá (robustní oříznuté čtverce) v souřadnicích orientovaného obdélníku (nejmenší plocha, podle hrany obálky půdorysu) nad bodami rastru uvnitř půdorysu po erozi o 1 px (ořez šumu u hran). K relativní výšce se přičítá terén DMR, aby svah pod domem nevypadal jako sklon střechy.

- **plochá**: `eave = ridge` = medián výšky střechy (vybavení na střeše a atiky se neberou).
- **pultová**: rovina; `eave` = nejnižší, `ridge` = nejvyšší bod roviny nad rohy obdélníku, `azim` = směr vzestupu.
- **sedlová**: hřeben podél delší nebo kratší osy, `ridge_off` = posun hřebene, `ridge_len` = délka obdélníku ve směru hřebene, `eave = ridge − tan(sklon)·rect_b`.
- **valbová / stanová**: stejný sklon na všech plochách, hřeben zkrácený (`ridge_len = 2e`); stanová když je hřeben téměř nulový nebo je půdorys skoro čtverec.
- **složitá**: žádný model nesedí (L-půdorysy, vícehřebenové střechy, haly s nástavbami); `eave` = medián, `ridge` = 95. percentil výšky střechy. Půdorys je v pořádku, jen tvar střechy je nutné řešit jinak (např. plochá střecha ve výšce `eave`).

Bez signálu v rastru (75. percentil < 1 m: novostavba po nasnímání, mimo pokrytí IPR) se použije záloha: výška = 3 m × podlaží + 1 m (bez počtu podlaží typické podlaží podle využití), typ střechy podle využití (rodinný dům, rekreace, usedlost, objekt k bydlení: sedlová 35°; bytový dům do 3 podlaží sedlová; jinak plochá). `hsrc` a `flags` to označují.

## Dekodéry a testy

- Python: `pipeline/build/bld_io.py` (`decode_tile`).
- JavaScript bez závislostí: `pipeline/js/buildings_decode.js` (`PPBuildingsDecode.decodeTile(arrayBuffer)`; typované pole pro každé pole záznamu, `verts` ve světových souřadnicích, `ringsOf(i)`, `tel(i)`, `heights(i)`); `DecompressionStream`, funguje v prohlížeči i v Node 18+.
- Test `pipeline/tests/test_buildings.py` (součást `pipeline/tests/run_all.py`): počty vstup/výstup, kvantizace, dlaždice těžiště, díry, rozsahy výšek, známé budovy, statistiky, shoda JS s Pythonem.
- Náhledy: `pipeline/build/bld_preview.py` (mapa střech a detail se třemi panely: typ střechy, výška, rastr IPR).
