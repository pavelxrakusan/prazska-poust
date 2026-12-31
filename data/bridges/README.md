# Výšky mostovek a nájezdových ramp (PBR1)

`bridges.json` = výška mostovky ve vrcholech os všech mostních cest OSM v Praze (silnice, chodníky, tramvaje, železnice) a výšky
nájezdových ramp na navazujících cestách. Čte ho Mapa Prahy (`js/workers/vector-worker.js`, `opOsm`) i bitva (`js/36-mapa2.js`
→ `js/39-mosty.js`). Když soubor chybí, hra počítá výšky po staru z terénu (DMR) na koncích mostu.

Vyrábí `pipeline/build/bridges.py` (postup v hlavičce skriptu a v `docs/research/mosty-audit.md`), vstupy stahuje
`pipeline/fetch/ipr_mosty.py` (IPR) a `pipeline/fetch/osm.py` (PBF). Běh ~20 s:

```
docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/fetch/ipr_mosty.py
docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/build/bridges.py
```

Kontroly: `pipeline/tests/test_bridges.py` (spouští `pipeline/tests/run_all.py`).

## Zdroje, licence a atribuce

| část | zdroj | licence |
|---|---|---|
| osy mostů a ramp (poloha, OSM way id) | © přispěvatelé OpenStreetMap, extrakt BBBike „Prag“ (stejný PBF jako `data/osm/`) | ODbL 1.0 |
| výška mostovky | IPR Praha, **Mosty 3D** (`Budovy_3D_WSL2`, I3S SceneServer, stav 2020): medián nejvyšších bodů v příčném řezu ±12 m | CC BY 4.0, „data base © IPR Praha“ |
| terén pod mostem, konce bez IPR, rampy | ČÚZK, DMR 5G (`data/terrain/`) | CC BY 4.0, „© ČÚZK“ |

Soubor je odvozená databáze z OSM, proto jako celek **ODbL 1.0**; výšky jsou odvozené z dat CC BY 4.0 (IPR Praha, ČÚZK),
jejichž atribuce se uvádí spolu s OSM (pole `attribution`). IPR Mosty 3D nemá Dvorecký most, Štvanickou a Trojskou lávku
(stav 2020): u nich a u všech mostů mimo IPR je výška odhadem (konce = DMR navazující cesty 20–40 m za koncem, mezi nimi
lineárně po grafu, nad Vltavou a Berounkou nejméně hladina + 7 m, nad ostatní vodou + 2 m, nejméně terén + 0,3 m).

## Formát

JSON (`format: "PBR1"`, `version: 1`, `quant: 0.1`). Souřadnice světa W2 (S-JTSK s počátkem jako terén, `pipeline/common/crs.py`:
`x = E − E0`, `z = −(N − N0)`), výšky v m n. m. (Bpv). Body jsou celá čísla v 0,1 m, **delta kódovaná**: `[x0, z0, y0, dx1, dz1, dy1, …]`
(první bod absolutně, další jako rozdíl proti předchozímu).

| pole | obsah |
|---|---|
| `ways` | `[[osm_way_id, flags, body], …]` osa mostní cesty od prvního uzlu OSM (zjednodušená Douglas-Peuckerem 3D na 0,1 m). `flags`: 1 = železnice/tramvaj, 2 = most s modelem dominanty (Karlův, Nuselský), 4 = aspoň část z IPR |
| `ramps` | `[[osm_way_id, 0, body], …]` úsek navazující (nemostní) cesty od konce mostu, kde výška klesá z mostovky (5 %, pěší 8 %, železnice 2 %) až na terén. Jedna cesta může mít víc úseků (mezi dvěma mosty) |
| `bridges` | souhrn pojmenovaných mostů (≥ 40 m): jméno, id cest, délka, podíl bodů z IPR, `lm` (id dominanty) |
| `counts`, `source` | počty a sha256 vstupního PBF, údaje o stažení IPR |

Použití v klientu: bod silnice/trati s daným `id` se promítne na osu té cesty (nejbližší bod lomené čáry) a výška se lineárně
interpoluje. Rampa platí jen uvnitř svého úseku (průmět za koncem úseku = terén). Dlaždice OSM jsou oříznuté na 1280 m
a zjednodušené na 0,3 m, osa v tomto souboru je celá cesta, takže most přes hranu dlaždice má v obou dlaždicích stejnou výšku.
