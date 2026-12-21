# Strategická mapa beta2 (herní data „Bitvy o Prahu“)

Generuje `pipeline/build/strategy.py` (moduly `strategy_osm/lib/econ/sectors/links/landmarks/data/preview.py`), deterministicky:
stejné vstupy = stejné bajty (v souborech není datum ani náhoda). Test `pipeline/tests/test_strategy.py` (součást
`pipeline/tests/run_all.py`). Složka se necommituje (`.gitignore` beta2/data), vše jde kdykoli přegenerovat:

```
pipeline/build/strategy_osm.py   # jednorázově: extrakce z OSM PBF -> .cache/beta2/strategy_src/osm_strategy.json.gz (~1 min)
pipeline/build/strategy.py       # data -> beta2/data/strategy/ (~10 s)
pipeline/build/strategy_preview.py   # náhled .cache/beta2/strategy_preview.png
```

## Licence a atribuce

Data jsou odvozená, každý soubor nese `attribution`. Souhrn: hranice MČ a výšky budov **IPR Praha CC BY 4.0**, budovy a byty
**RÚIAN © ČÚZK CC BY 4.0**, terén **DMR 5G © ČÚZK CC BY 4.0**, metro a tramvaje **Jízdní řády PID © ROPID CC BY 4.0**,
obchody, služby, paliva, nemocnice, vodárny, mosty a dominanty **© přispěvatelé OpenStreetMap, ODbL 1.0**
(odvozená databáze, atribuce ve hře). Zdroje a sha256 vstupů jsou v `manifest.json`.

Souřadnice jsou herní jako zbytek beta2: `world_x = E - E0`, `world_z = -(N - N0)` (S-JTSK, `E0 = -744000`, `N0 = -1054000`), metry; sever je **−z**.

## sectors.json (101 kB)

57 městských částí (`id` = kód MČ z RÚIAN, stejný jako `sectors/sectors.json`):

```
{ format, version, crs, attribution, scale, simplify_m: 50, population_note, owners{odboj,syndikat,klany},
  start: { campaign{kód: vlastník}, free_algorithm (text), free_seeds [1..16], free{seed: {owners[57 podle pořadí sektorů], value[3]}} },
  sectors: [ { id, name, short, centroid[x,z], area_km2, bbox, polygons: [[vnější, díry…]] (kruh = [x0,z0,x1,z1,…], zjednodušeno ~50 m
               po sdílených obloucích: sousedé na sebe navazují), neighbors[{code, border_m}],
               score{nabor,benzin,voda,cukr,lecba,obrana} (1–10), populace, fl{q5,q20,q100,r13}, raw{…}, start_owner } ] }
```

### Herní ekonomika (`score` 1–10 a `raw`)

Stupnice: `1 + 9 × (0,5 × percentil pořadí + 0,5 × √(hodnota / největší hodnota))`, zaokrouhleno. Každý sektor má aspoň 1.

| surovina | surová hodnota (`raw.*_raw`) | z čeho |
|---|---|---|
| `nabor` | `byty_bd` = počet bytů v bytových domech | RÚIAN `vyuziti = 6`, pole `byty` (580 tis. z 584 tis. je skutečný údaj z RÚIAN); chybí-li, odhad `podlaží × zastavěná plocha × 0,8 / 70 m²` |
| `benzin` | `ind_m2 + 2 × prum_m2 + 15 000 × fuel` | OSM `landuse=industrial` (plocha), RÚIAN využití 1 a 12 (zastavěná plocha průmyslu a skladů), OSM `amenity=fuel` (303 stanic) |
| `voda` | `river_m + water_m2 / 40 + waterworks_w` | délka vodních toků (řeka, kanál; hlavně Vltava) v sektoru, plocha rybníků a nádrží (OSM), vodárny a vodní stavby (`man_made=water_works` 3000, `water_tower`/`reservoir_covered` 800, `pumping_station` 500, jiné 100; Podolská vodárna je v Praze 4) |
| `cukr` | `shops + 0,5 × services + sluzby_m2 / 400` | OSM `shop=*`, OSM `amenity` (restaurace, kavárny, banky, lékárny, kina…), RÚIAN občanská vybavenost a obchod (využití 5, 9, 10, 11, 14, 15) |
| `lecba` | `hospitals + hospital_m2 / 20000 + 0,1 × clinics` | OSM `amenity=hospital` (sloučené uzly a plochy téhož objektu), plocha areálu, ambulance. **RÚIAN využití „zdravotnictví“ v číselníku není**, proto jen OSM |
| `obrana` | `√(relief_m × slope_deg)` | převýšení sektoru (p95 − p5) a průměrný sklon z dlaždic terénu L1 (10 m) |

`fl` = podíl plochy sektoru (0–1, 3 desetinná místa) v záplavových územích IPR Praha Q5, Q20, Q100 a v rozlivu 2013 (`pipeline/build/strategy_flood.py`: rastr po 25 m z `beta2/data/flood`, CC BY 4.0). Q5 zahrnuje i samotné koryto Vltavy.

`populace` je **odhad** (`byty_bd × 1,9 + byty_rd × 2,6`, kalibrováno na 1,38 mil. obyvatel Prahy). Pozn.: Podolí leží v **Praze 4**
(Podolská vodárna, břeh Vltavy), ne v Praze 2; Praha 2 má jen krátký úsek Vltavy (`voda` 3).

### Počáteční rozdělení

- `start.campaign`: **hráč (`odboj`)**: Praha 12, Libuš, Kunratice, Šeberov (jih). **Syndikát**: centrum (těžiště do 7,5 km od Staroměstského náměstí) a sever
  (aspoň 3 km severně od středu a do 8 km do strany). **Pouštní klany**: zbytek (východ a západ). Totéž je `start_owner` v sektoru.
- `start.free[seed]`: 16 hotových vyvážených rozdělení pro volný režim (semínka 1–16), `value` = součet herní hodnoty frakcí (rozdíl do ~3 %).
  Algoritmus popisuje `start.free_algorithm` (stejný generátor `mulberry32` lze napsat v JS), implementace `strategy_sectors.free_owners`.

## links.json (54 kB)

```
{ roads: [ {a, b, border_m, dist_m, road_m, time_s, river, via_bridges[id], via_other[id]} ],       // a < b, kódy MČ
  bridges: [ {id, name, named, x, z, kinds[silnice|tram|zeleznice|pesi|metro], main, crosses: vltava|udolí, span_m,
              sectors[kód břehu 1, kód břehu 2], destructible, heritage, osm_ways[]} ],
  metro: { lines[{id,name,color,stations,closed_stations}], stations[{id,name,lines,sector,x,z,transfer,closed,depth_m}],
           links[{line, from_station, to_station, from_name, to_name, from_sector, to_sector, time_s, length_m, time_estimated,
                  interval_peak_s, trains_per_hour_peak, capacity 1–5, closed}] },
  metro_d: { hidden: true, stations[], segments[], secret_route[{station,name,sector,t_s,x,z,depth_m}] (Depo Písnice → Pankrác), secret_route_time_s },
  tram: [ {a, b, lines[], n_lines, interval_s, time_s, capacity 1–5} ] }
```

- **Silnice:** `time_s` = vzdušná vzdálenost těžišť × 1,3 / 11 m/s (odhad, stejný jako v `transit/graph.json`). `river: true` znamená, že společná hranice
  sektorů vede převážně Vltavou (≥ 50 % délky do 150 m od osy): přejít lze jen mostem z `via_bridges` (silnice a tramvaj), pěchota navíc přes `via_other`
  (železniční mosty, lávky); bez mostu jen vrtulník nebo obojživelník.
- **Mosty:** 23 mostů a lávek přes Vltavu (OSM `bridge=*` na `highway`/`railway`, průsečík s osou `waterway=river name=Vltava`, úseky téhož mostu do 130 m sloučené)
  + **Nuselský most** (`crosses: udolí`, Praha 2 ↔ Praha 4, silnice + metro C). `sectors` = sektory na obou březích (u mostů uvnitř jedné MČ, např. Karlův most, jsou stejné).
  Bez jména v OSM mají `name` „Most (Praha 5)“ apod. a `named: false`. Karlův most je `pesi` + `heritage`.
- **Metro:** úseky A/B/C z `transit/metro.json`; kapacita z intervalu ve špičce pracovního dne (≤ 150 s → 5, ≤ 200 → 4, ≤ 300 → 3, ≤ 450 → 2, jinak 1).
  Flora (A) není v GTFS obsluhovaná (`closed`), časy jejích úseků jsou odhad. **Trasa D** je rozestavěná a skrytá (`hidden`), `secret_route` = tajná cesta z domácího jihu pod Pankrác (631 s odhadem).
- **Tramvaj:** hrany z `transit/graph.json` mezi sousedními sektory (zásobování).

## landmarks_zones.json (19 kB)

16 dominant: `id, name, sector, center, ground_y, radius, owner, prestige 1–10, capture_s, bonus{code,strength,text}, [height_m], [bridge], zones[]`.
`zones[]`: `id` (`dominanta.zóna`), `name`, `center`, `radius` (m), `ground_y` (m n. m., DMR 5G bilineárně), `sector`, `polygon` (volitelně, obrys z OSM, plochy ≥ 3000 m²),
`osm{ref, name, x, z, wikidata}`. Polohy jsou střed objektu v OSM (`n:` uzel, `w:` plocha/cesta, `r:` multipolygon), jméno v OSM se kontroluje při extrakci.
Hrad má 4 zóny (2. nádvoří, katedrála, Zlatá ulička, Starý královský palác), Staroměstské náměstí 3 (náměstí, radnice s orlojem, Týn), Karlův most 3 (most, obě věže).
`bonus.code`: radar, artillery, sugar_center, legitimacy, research_recruit, defense, spotter, bridge_ped, metro_c_link, sniper, logistics, morale, heli (jak v DESIGN-KAMPAN).
`owner` = výchozí vlastník v kampani. Čísla `prestige`, `capture_s`, `strength` jsou herní ladění, ne měření.

## metro_entrances.json (71 kB)

340 vstupů do stanic A/B/C (`transit/metro.json`): `id` (`stanice.pořadí`), `station`, `station_name`, `lines`, `name`, `x`, `z`, `sector` (podle polohy vstupu),
`station_sector`, `wheelchair`, `depth_m`, `dwell_s`. Zdroj: PID GTFS `location_type 2`.

## Známé problémy

- Osa Vltavy v OSM má jen hlavní koryto (8 cest); mosty přes vedlejší ramena (ostrovy, Čertovka) se neberou, mosty na ostrovy se přidávají ke clusteru jen když přetínají hlavní osu.
- Hrany `river` bez mostu (Praha 6–8, Praha 6–Troja, Praha 8–Suchdol, Praha 12–Velká Chuchle) odpovídají tomu, co OSM jako most přes osu Vltavy nezná (např. Podbaba).
- Čas po silnicích je odhad ze vzdálenosti těžišť, ne routing.
- Zdravotnictví z RÚIAN chybí, `lecba` je z OSM (31 nemocnic po sloučení 30).
