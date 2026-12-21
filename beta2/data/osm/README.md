# Vektorové dlaždice beta2 (OSM) a formát PVT1

Generuje `pipeline/build/osm.py` (OSM), `flood.py`, `trees.py` (stejný formát; `sectors.py` píše JSON). Tato složka se necommituje,
vše jde kdykoli přegenerovat. Společný kodek a geometrie: `pipeline/build/osm_vec.py`. Dekodéry: Python `osm_vec.decode_tile`,
JavaScript bez závislostí `pipeline/js/vector_decode.js` (`PPVectorDecode.decodeTile(arrayBuffer)`, test bit po bitu
`pipeline/tests/test_osm_js.py`).

## Licence a atribuce

**ODbL 1.0.** Atribuce ve hře: „© přispěvatelé OpenStreetMap, ODbL“ (plný text v `manifest.json`, `attribution`).
Zdroj: extrakt BBBike „Prag“ (`Prag.osm.pbf`, replikace 2026-12-12, sha256 v manifestu). Data z OSM jsou **jen v této složce**
a ve `beta2/data/trees/osm/`. CC BY data (IPR, ČÚZK) jsou v samostatných souborech (`flood/`, `sectors/`, `trees/ipr/`, terén,
RÚIAN budovy). Do OSM dlaždic se žádné cizí atributy nemíchají. Jediná vazba: `buildings_extra` vznikla filtrem podle polohy
budov RÚIAN (pouze se vybralo, které OSM budovy se zahodí; atributy z RÚIAN se nepřebírají).

## Souřadnice a dlaždice

Svět = S-JTSK s počátkem jako terén (`pipeline/common/crs.py`): `world_x = E - E0`, `world_z = -(N - N0)`, `E0 = -744000`,
`N0 = -1054000`, 1 j = 1 m. Dlaždice = **L1 (1280 m)** stejně jako terén: `(tx, tz)` pokrývá `x ∈ [tx*1280, (tx+1)*1280)`,
`z` analogicky. Soubor `L1/{tx}_{tz}.pvt`. Existují jen dlaždice s aspoň jedním prvkem, v obálce Prahy (`tiles_intersecting_prague(1)`,
tj. bbox 14,22–14,71 / 49,94–50,18 + okraj); prvky mimo jsou zahozeny. Seznam dlaždic, velikostí a sha256 je v `manifest.json`.
Linie a polygony jsou **oříznuty přesně na hranici dlaždice** (sdílené body na hraně v obou dlaždicích), prvek přes hranici je v každé
dlaždici zvlášť (stejné `id`). Polygony se ořezávají Sutherland-Hodgmanem po kruzích: u polygonu přes hranici mohou vzniknout
nulově tenké hrany podél hranice dlaždice a díra dotýkající se hranice se může stát kruhem podél ní (plochou i vyplněním je to
správně, triangulace earcut to zvládá; pro přesnou topologii spojte sousední dlaždice).
Souřadnice v dlaždici jsou **celá čísla int16 v jednotkách `quant` metrů, lokální k `(tx*1280, tz*1280)`**; svět = `x0 + qx*quant`.
`quant`: 0,05 m (silnice, tratě, vodní toky a plochy, budovy), 0,1 m (plochy, POI, stromy, záplavy). Rozsah 0 až 1280/quant.

## Formát souboru (verze 1)

Celý soubor je **gzip** (`mtime = 0`; přípona není `.gz`; dekodér pozná podle magic bytů `1f 8b`). Po rozbalení, vše little-endian:

Hlavička 32 B: `'PVT1'` | u8 verze (1) | u8 dataset (1 osm, 2 flood, 3 trees_ipr, 4 trees_osm) | u16 počet vrstev | i32 tx | i32 tz |
f32 velikost dlaždice (1280) | f32 x0 | f32 z0 | f32 0.

Pak za sebou bloky vrstev:

| část | obsah |
|---|---|
| název | u8 délka + ASCII |
| záhlaví vrstvy 28 B | u8 druh (1 bod, 2 linie, 3 polygon), u8 počet sloupců, 2 B 0, f32 `quant`, u32 počet prvků `nfeat`, u32 počet kruhů `nrings` (u bodů 0), u32 počet vrcholů `nverts`, u32 počet řetězců, u32 bajtů tabulky řetězců |
| definice sloupců | pro každý sloupec: u8 typ (1 u8, 2 i8, 3 u16, 4 i16, 5 u32, 6 f32, 7 str = u16 index, 8 f64), u8 délka jména, jméno ASCII |
| (jen linie a polygony) | `u16[nfeat]` počet kruhů/částí na prvek, pak `u16[nrings]` počet vrcholů každého kruhu (prosté pole, bez rovin) |
| souřadnice | všechny vrcholy vrstvy v pořadí prvek → kruh → vrchol. `qx`, pak `qz`; každá jako delta proti předchozímu vrcholu (první proti 0), zigzag `((d<<1) ^ (d>>31)) & 0xFFFF` do u16, **bajtové roviny** (nejdřív nižší bajty všech hodnot, pak vyšší) |
| sloupce | v pořadí definic, každý `nfeat` hodnot v bajtových rovinách (jen u vícebajtových typů) |
| řetězce | `u16[nstr]` délky v bajtech, pak UTF-8 data; sloupec `str` = index 1..nstr (0 = žádná hodnota) |

Polygon = jeden **prvek = jeden polygon**: první kruh vnější, další díry; kruh **bez opakovaného posledního bodu**; vnější kruh má
kladnou plochu podle shoelace v (x, z) (z roste na jih), díry zápornou. Multipolygony jsou rozdělené na více prvků se stejnými atributy.
Linie: `ringCounts` = 1 (delší než 60000 vrcholů v dlaždici se dělí). Bod: jeden vrchol na prvek.
Pořadí prvků ve vrstvě je pořadí kreslení zezadu dopředu (u `areas` podle priority třídy, pak větší první; u `roads` podle `layer`,
pak menší třídy první, takže mosty a hlavní silnice jsou nahoře).

## Vrstvy OSM (`manifest.json` → `layers`, `classes` obsahuje číselníky)

| vrstva | druh | sloupce |
|---|---|---|
| `areas` | polygon | `cls` (landuse/landcover/leisure/natural, viz `classes.areas_cls`: les, park, zahrada, louka, pole, sad, vinice, zahrádky, hřbitov, průmysl, obchod, bydlení, hřiště, křoviny, mokřad, písek/skála, parkoviště, vojenské, železnice, letiště, apron, areál škol/nemocnic, pěší plocha, církevní), `rel` (1 = z relace), `name` (jen les, park, hřbitov, hřiště/stadion, letiště, areál), `id` (OSM id, f64) |
| `water` | polygon | `cls` (1 řeka/plocha, 2 jezero/rybník, 3 nádrž, 4 kanál, 5 retenční, 6 jiná, 7 bazén, 8 dok), `rel`, `name`, `id`. Multipolygony (Vltava) mají díry (ostrovy) |
| `waterways` | linie | `cls` (řeka, potok, kanál, příkop, drenáž, jez, hráz), `w` šířka v 0,1 m, `wsrc`, `tunnel` (0, 1 tunel, 2 propustek, 3 průchod), `name`, `id` |
| `rails` | linie | `cls` (rail, tram, light_rail, subway, narrow_gauge, funicular, monorail), `bridge`, `tunnel`, `layer`, `svc` (0 hlavní, yard, siding, spur, crossover), `name`, `id`. Metro (`cls` 4) se kreslí jen u mostů, jinak je to informace o tunelu |
| `roads` | linie | `cls` (1 motorway … 9 service, 10 pedestrian, 11 track, 12 footway, 13 path, 14 steps, 15 cycleway, 16 bridleway, 17 busway, 20 runway, 21 taxiway), `link` (1 = `*_link`), `w` šířka v 0,1 m, `wsrc` (0 výchozí podle třídy, 1 `lanes` × 3,25 m, 2 tag `width`), `sub` (chodník, přechod, příjezd, parkovací ulička, ulička), `bridge`, `tunnel`, `layer` (−5…5), `oneway` (1 = jednosměrka, **geometrie je už otočená ve směru jízdy**), `lanes`, `surf` (1 asfalt, 2 beton, 3 dlažba, 4 štěrk, 5 nezpevněný, 6 tráva, 7 zpevněný, 9 dřevo, 10 kov, 0 neznámý), `name`, `id`. Mosty jsou samostatné úseky (OSM `bridge=*`) |
| `buildings_extra` | polygon | `btype` (hodnota `building=`), `levels` (`building:levels`), `height` (0,1 m), `roof` (`roof:shape`), `name`, `id`, `rel`. Jen OSM budovy **bez protějšku v RÚIAN** (těžiště OSM budovy ani ≥ 50 % jejích vrcholů neleží v budově RÚIAN) a v pokrytí RÚIAN (±100 m kolem RÚIAN budov): garáže, kůlny, přístavky. `building:part` se nepřebírá |
| `poi` | bod | `cls` (1 nádraží/zastávka, 2 metro, 3 nemocnice, 4 škola, 5 kostel, 6 památka, 7 turistický cíl, 8 letiště, 9 most, 10 název místa, 11 úřad/divadlo/stadion, 12 park, 13 voda, 14 vrch, 15 věž/komín, 16 obchodní centrum), `val` (hodnota OSM tagu), `name`, `id`. Jen pojmenované; duplicity (uzel + plocha téhož objektu) sloučeny; mosty = jeden bod na jméno do 400 m |

Stromy z OSM (`natural=tree`, `tree_row`) **nejsou zde**, ale v `beta2/data/trees/osm/`.

Zjednodušení geometrie (Douglas-Peucker před ořezem): silnice a tratě 0,3 m, vodní toky a plochy 0,5 m, plochy 1 m, budovy 0,3 m.
Kruhy zjednodušuje každý polygon zvlášť (sousední polygony tak mohou mít mezery/překryv do tolerance; díry se zachovávají).
Zahazují se jen mikroskopické plochy (< 8 m² `areas`, < 2 m² `water`, < 1,5 m² budovy).

## Velikost a běh

Celá Praha: 700 dlaždic, 9,6 MB (největší dlaždice 83 kB). Běh `osm.py` ~1 min (čtení PBF ~12 s, filtr RÚIAN ~13 s).
Potřebuje `pyosmium` (`pip install --target .cache/pylib osmium` v pp-dev), `.cache/beta2/osm/Prag.osm.pbf` a RÚIAN budovy.
Náhled: `pipeline/build/osm_preview.py` → `.cache/beta2/osm_preview/{home,center}.png`.
Testy: `pipeline/tests/test_osm.py`, `test_osm_js.py` (spouští `run_all.py`).

## Známé problémy

- OSM v Praze je velmi detailní (spousta `footway` a `service`); klient může `cls` ≥ 12 na nízké kvalitě vynechat.
- Převod WGS84 → S-JTSK jde přes pyproj bez síťové mřížky (přesnost ~ metr); 163 tis. z ~191 tis. OSM budov se v RÚIAN našlo, takže
  posun je v praxi pod několik metrů, ale není měřen.
- BBBike extrakt je obdélník: OSM data mimo obálku Prahy se zahazují, `buildings_extra` jen kde je RÚIAN.
- POI jsou jen pojmenované; pomníčky (`historic=memorial`, Stolpersteine) se záměrně nepřebírají.
