# Doprava beta2 (metro A/B/C, trasa D, tramvaje, autobusy, graf)

Generuje `pipeline/build/transit.py` (pomocné moduly `transit_gtfs/osm/depth/metro/d/tram/graph/geo.py`, náhled `transit_preview.py`).
Soubor `manifest.json` obsahuje velikosti a sha256. Test: `pipeline/tests/test_transit.py`.

## Atribuce a licence (zvlášť podle souboru)

| soubor | zdroje | licence |
|---|---|---|
| `metro.json`, `tram.json`, `bus.json` | PID GTFS | **Jízdní řády PID © ROPID, CC BY 4.0, upraveno** |
| `metro.json` (hloubky, typy stanic) | cs.wikipedia (infobox stanic, jen čísla/fakta), viz „Hloubky“ | fakta, zdroj uveden |
| `metro.json` (výška osy `y`, režim `m`) | + OSM (`railway=subway`, `tunnel`/`bridge`) a DMR 5G | odvozeno i z OSM: **ODbL 1.0**, „© přispěvatelé OpenStreetMap“ |
| `osm/metro_d.json` | OSM (BBBike „Prag“), DMR 5G, stav výstavby z veřejných zdrojů | **ODbL 1.0**, „© přispěvatelé OpenStreetMap“ |
| `graph.json` | PID, IPR (městské části), uzly/hrany linky D z OSM | CC BY 4.0; položky `planned: true` ODbL |
| vše | výška terénu DMR 5G © ČÚZK (CC BY 4.0), městské části data base © IPR Praha (CC BY 4.0) | |

## Souřadnice

Herní souřadnice jako zbytek beta2 (`x = E - E0`, `z = -(N - N0)`, S-JTSK, 1 jednotka = 1 m), `y` = m n. m. Všechny soubory jsou kompaktní JSON.
Režim osy `m`: **0 tunel, 1 povrch, 2 most/estakáda**. Typické dny jízdních řádů (GTFS): pracovní úterý 2026-12-22, sobota 2026-12-19, neděle 2026-12-20.

## metro.json

```
{ format, version, crs, attribution[], license, gtfs{feed, zip_sha256, typical_days}, axis_modes, periods, periods_note,
  stations_count,
  lines: [ { id "A", name, route_id, color "#00A562", text_color, long_name, stations[id…] (pořadí od 1. konce),
             closed_stations[id…], termini[2], length_m, run_time_s (součet jízdních dob bez zdržení),
             axis: [[x, z, y, m], …]            // jedna osa (směry sloučeny průměrem mezi stanicemi), RDP 1 m, vrcholy po ≤ 20 m
             station_axis: [index do axis…],     // vrchol osy v místě stanice
             segments: [ {from, to, length_m, time_s, time_s_dir{fwd,bwd}, time_estimated, surface_m} ],
             headsigns{dir}, headways{ stanice, nazev, dny{ pracovni|sobota|nedele: {
                 spicka_rano, spicka_odpoledne, spicka, sedlo, vecer, noc: { dir{0|1:{median_s, mean_s, min_s, max_s, n}}, interval_s },
                 provoz_od_s, provoz_do_s, odjezdu_celkem } } } } ],
  stations: [ { id (parent_station PID, "U1072S1"), name, lines[], x, z, ground_y, depth_m (největší z linek), depth_src, type,
                by_line{A:{depth_m, src, typ, mode, y, ground_y, served}}, sector (kód MČ), transfer, closed_in_gtfs, dwell_s,
                platforms[{stop_id, line, code, x, z, level}] , entrances[{name, x, z, wheelchair}] } ] }
```

- **Intervaly** jsou počítané z odjezdů z jedné prostřední stanice linky (`headways.nazev`), zvlášť pro směr; `interval_s` = průměr mediánů obou směrů.
  Okna (hodiny od půlnoci): špička ráno 7–9, špička odpoledne 15:30–18:30, `spicka` = obě, sedlo 9:30–14:30, večer 19–22:30, noc 0–6:30 a 22:30–30 (okrajové provozní hodiny; metro v noci nejezdí).
- **Jízdní doby**: medián `příjezd(další) − odjezd(předchozí)` ze všech jízd; `dwell_s` = medián zdržení ve stanici.
- **Flora** (A): v aktuálním GTFS nezastavuje žádná jízda, ale stanice a tvar trati existují. Je v datech s `closed_in_gtfs: true`; časy dvou sousedních úseků jsou rozdělené podle délky (`time_estimated: true`). Wikipedie uvádí 61 dvojic linka–stanice (A 17, B 24, C 20), unikátních stanic je 58.
- **Entrances** = `location_type 2` v GTFS (333 vstupů/výstupů), nástupiště = zastávky s `parent_station` (hloubka podle `level_index`: −1 … −5 je jen orientační, do dat se nepřebírá).

### Hloubky (zdroje a odhady)

- `depth_src: "cs.wikipedia"` – infobox „hloubka“ v článku každé stanice (`pipeline/build/transit_depth.py`, mezipaměť `.cache/beta2/transit_src/wiki/`). Přestupní stanice mají hloubku zvlášť pro každou linku (`by_line`). Budějovická: infobox hloubku nemá, 9 m je z textu článku. Wikipedie a seznam stanic jsou CC BY-SA, přebírají se jen jednotlivá čísla jako fakta.
- Stanice označené v článku jako povrchové (Depo Hostivař, Vyšehrad, Luka, Hůrka, Černý Most, Nemocnice Motol…) mají malou hloubku; pokud OSM vede úsek v tunelu (kryté zářezy), drží osa **min. 3 m pod terénem**, stanice min. 4 m.
- Mezi stanicemi se výška osy mění **lineárně**, v tunelu je vždy ≥ 3 m pod DMR (portály 1,5 m), povrchové úseky (OSM bez `tunnel`) kopírují terén, mosty jsou lineárně mezi pevnými body a ≥ 1 m nad terénem. Výpočet na dlaždicích L1 (10 m).

## osm/metro_d.json (ODbL)

Trasa D ve výstavbě: osa z OSM (`railway=construction|proposed` + `subway`, jedna kolej, délka 10,63 km), 10 stanic (Náměstí Míru, Nusle, Pankrác, Ryšánka, Nádraží Krč, Nemocnice Krč, Nové Dvory, Libuš, Písnice, Depo Písnice; polohy z OSM uzlů `station=subway`), depo (koleje `service=yard|siding`).
Pole `stations[]`: `package` (I.D1a …), `status` (`stavba` | `priprava`), `construction_start`, `planned_opening_year`, `depth_m`, `depth_src`, `mode`, `y`, `ground_y`, `sector`.
Stav k 2026-12 (rešerše + cs.wikipedia „Trasa D pražského metra“): I.D1a Pankrác–Ryšánka ve výstavbě od 2022-04-21; I.D1b Ryšánka–Nové Dvory od 2026-06-19; I.D2 Libuš–Depo (zakázka vyhlášena 10/2026) a I.D3 Náměstí Míru–Pankrác jsou v přípravě. Zprovoznění dle harmonogramu 2032–2036 (zdroje uvádějí i posun).
**Odhady:** hloubka stanic (jen Depo Písnice má v OSM `depth=7`; ostatní z OSM `layer`: −1 → 10, −2 → 20, −3 → 30, −4 → 40 m), Nádraží Krč je podle OSM na mostě (nástupiště 8 m nad terénem), `time_s_estimated` úseků (délka / 16 m/s + 20 s).

## tram.json, bus.json

`tram.json`: `lines[{id, name, color, night, headsigns, length_m, trips_workday, run_time_s, stops[{id,name,x,z,sector}], interval_spicka_s, interval_sedlo_s, interval_vecer_s, shape[[x,z]…] (RDP 2 m)}]`, `by_sector{kód:{stops, lines}}`. Intervaly z jedné prostřední zastávky, pracovní den.
`bus.json`: jen počty na sektor (`stops`, `lines_city`, `lines_regional`, `lines_night`, `lines_trolley`; linka se počítá do sektoru, kde má zastávku), bez tvarů.

## graph.json

`nodes[]`: `kind: sector` (kód MČ, jméno, těžiště, plocha, počty tramvají a autobusů) a `kind: metro` (id stanice, linky, sektor, `planned`, `closed`).
`edges[]` (`a`, `b` = id uzlů, kódy MČ jako řetězce): `border` (sousednost z `sectors.json`, `border_m`, `road_m` = vzdušná vzdálenost těžišť × 1,3 – **odhad**, `road_time_s` = `road_m / 11 m/s` – odhad), `metro` (úsek mezi stanicemi, `time_s`, `line`, `planned` pro D), `tram` (mezi sousedními sektory: `lines`, `n_lines`, `interval_s` kombinovaný, `time_s`), `access` (stanice ↔ sektor, pevných 240 s – **odhad**, jen pro propojení grafu).
Graf je souvislý i bez plánované linky D.
