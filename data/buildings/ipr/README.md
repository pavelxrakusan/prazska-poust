# Střechy z 3D modelu budov IPR Praha (dlaždice L1, formát PIR1)

Pro budovy RÚIAN (`data/buildings`, PBD1) v historickém centru Prahy nese skutečný tvar střechy a střešních detailů (komíny, vikýře,
nástavby) z 3D modelu budov IPR Praha (LOD2). Hra si nechává stěny z půdorysu RÚIAN (simulace, výběr, zničení, okna), střecha z IPR je
oříznutá na půdorys RÚIAN a vršek každé stěny sleduje výšku střechy těsně uvnitř půdorysu (profil po hranách). Čistě vizuální vrstva:
`B.rec` (okap, hřeben, typ z PBD1) se nemění.

## Zdroj, licence a atribuce

| | |
|---|---|
| zdroj | IPR Praha, 3D model budov (LOD2), 3D shapefile PolygonZ po mapových listech SM5 (`BD3_Prah_X-Y_shp`, položky ArcGIS Online vlastníka `opendatapraha`, S-JTSK EPSG:5514, výšky Bpv). Stav převážně 2009, část 2010, 2011, 2016, 2020. |
| půdorysy | RÚIAN © ČÚZK (`data/buildings`) |
| licence | CC BY 4.0 podle podmínek otevřených dat IPR Praha; atribuce **„data base © IPR Praha, 3D model budov“** (stejný text v `manifest.json`, `attribution`) |
| pozor | položky ArcGIS mají `licenseInfo` prázdné, katalog „Budovy 3D“ uvádí „CC BY“. **Před vydáním ověřit u IPR, že CC BY 4.0 platí i pro BD3 shapefile.** |

Listy (ZIP, sha256 a id položek jsou v `pipeline/fetch/ipr_bd3.py` a v `manifest.json`, `sheets`) se stahují do `.cache/` a nepatří do gitu.
Číslování: `Praha X-Y`, X = sloupec (roste na západ: 6 = E −742 500…−740 000, 7 = −745 000…−742 500), Y = řada (roste na jih: 1 = N −1 042 000…−1 044 000).
Centrum = listy 7-1, 7-2, 6-1, 6-2.

## Jak vyrobit

Běží v kontejneru `pp-dev` (shapely je jen v `.cache/pylib_shp`, skript si cestu přidá sám). Běh ~45 s:

```
docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/fetch/ipr_bd3.py
docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/ipr_roofs.py
docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/tests/test_ipr_roofs.py
```

Volby `ipr_roofs.py`: `--sheets 7-1,7-2,6-1,6-2`, `--bbox centrum|sheets|x0,z0,x1,z1` (svět W2; záporná čísla jako `--bbox=-1000,-11750,2300,-9250`),
`--out`, `--cover 0.75`, `--max-ridge-diff 4` (0 = kontrola stáří vypnutá). Výchozí výřez `centrum`: x −1000…2300, z −11 750…−9250
(Hradčany, Malá Strana, Staré Město, Josefov, Nové Město po Václavské a Karlovo náměstí). Výstup je deterministický (stejné bajty při každém běhu).

## Které budovy mají střechu z IPR

- **Párování** překryvem půdorysu: podíl plochy půdorysu RÚIAN, který kryjí průměty střech IPR (bez ohledu na `ID_BUD`, IPR má celé bloky
  jako jednu budovu), alespoň 75 %. Nespárované (novostavby po 2009, dvorní přístavky, jiný půdorys) si nechají dnešní střechu.
- **Stáří:** když výška střech IPR (největší kusy nad 3 m²) nesedí s hřebenem PBD1 o víc než 4 m, budova se vynechá (přestavba, nástavba, stržení).
- **Dominanty** (`replaces_ruian`): kusy se generují normálně; vynechání pod modelem dominanty řeší hra za běhu (seznam dominant se mění).
- Úspory trojúhelníků: kusy střechy v jedné rovině (tolerance 8 cm) se sloučí před triangulací, detaily s povrchem pod 1 m² se vynechají,
  profil stěn se zjednodušuje s tolerancí 15 cm.

## Soubor .bin (PIR1)

Jako PBD1 je celý soubor **gzip** (`mtime = 0`, přípona není `.gz`; dekodér pozná podle `1f 8b`). Po rozbalení little-endian:

| část | obsah |
|---|---|
| hlavička 16 B | `PIR1` (4 B), `tx` i32, `tz` i32, `n` u32 (počet budov v dlaždici) |
| `n` × budova | `kod` u32 (RÚIAN, stejný jako v PBD1, budovy v pořadí záznamů PBD1), `eave` u16, `nv` u32, `nt` u32, `npb` u32 (bajtů profilu), pak `nv` × vrchol (i16 x, i16 z, u16 y), `3·nt` × u16 index, `nt` × u8 třída, profil `npb` B |

- **Mřížka:** dlaždice `(tx, tz)` je stejná jako u PBD1 a terénu L1 (1280 m, `x ∈ [tx·1280, (tx+1)·1280]`), budova je v dlaždici svého těžiště; soubor `L1/{tx}_{tz}.bin`.
- **Vrcholy:** `x`, `z` lokálně k počátku dlaždice (`tx·1280`, `tz·1280`) po 5 cm, `y` = výška n. m. `(y − 150) / 0,05`, sdílené v rámci budovy. Indexy jsou lokální k budově. Limit 65 535 vrcholů na budovu.
- **`eave`:** `150 + eave·0,05` m n. m., 10. percentil profilu (okno fasády končí v okapu, štíty nad ním jsou hladké).
- **Třída trojúhelníku:** 0 šikmá střecha, 1 plochá střecha, 2 bok detailu, 3 vršek detailu. Vinutí: střechy a vršky hledí nahoru, boky detailů ven od těžiště detailu.
- **Profil vršku stěn:** pro každý prstenec půdorysu RÚIAN (pořadí jako v PBD1) a pro každou jeho hranu `k → k+1` (poslední zpět k prvnímu) záznam:
  počet bodů `c` u8 (0 u hrany kratší než 5 cm), pak `c` × (`t` u16 = poloha na hraně `t/65535`, `h` u16 = výška vršku stěny `(h)·0,05 + 150` m n. m.).
  Počet záznamů = počet vrcholů všech prstenců budovy v PBD1.

Dekodéry: Python `pipeline/build/ipr_roofs.py` (`decode_tile`), JS `pipeline/js/ipr_roofs_decode.js` (`PPIprRoofsDecode.decodeTile`, typed arrays,
pro vector-worker). Test `pipeline/tests/test_ipr_roofs.py` (manifest, round-trip, `kod` v PBD1, normály, stáří, JS = Python, celek do 4 MB).

## Velikost

Centrum (9 dlaždic): 4 270 budov (z 4 807), 2,47 MB gzip, 261 tis. trojúhelníků.
(celé listy centra 4,8 MB, + Holešovice 7-0 a 6-0 1,5 MB, Karlín východ 5-1 0,5 MB, Vinohrady 5-2 0,8 MB, Smíchov 8-2 0,8 MB).
