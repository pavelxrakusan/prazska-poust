# pipeline/fetch: stažení zdrojových vektorových dat beta2

Všechno do `.cache/beta2/<vrstva>/` (mimo git), souřadnice S-JTSK EPSG:5514 (E, N; u ArcGIS REST `outSR=5514`).
Každá vrstva má `source.json` (zdroj, datum stažení, licence, atribuce, počty, sha256, velikosti, výsledky `runs`).
Skripty jsou jen ze standardní knihovny (`_net.py` = společné HTTP a ArcGIS pomůcky; `gtfs.py` navíc `pyproj` přes
`pipeline.common.crs`, ten bere numpy/pyproj z `.cache/pylib`).

## Spuštění (v kontejneru pp-dev, z /work)

```
docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python pipeline/fetch/<skript>.py [--bbox home|praha] [--force] [--probe]
```

- `--bbox home` (výchozí): 8 × 8 km kolem herního počátku (E0 −744 000, N0 −1 054 000 ± 4000 m).
- `--bbox praha`: správní území Prahy (maska z 57 městských částí) + 500 m. Vyžaduje `ipr_mc.py` (spustit první).
- `--probe`: jen metadata a počty. `--force`: ignoruje cache.
- Cache: hotové dávky (`raw_*/*.json.gz`) a výstupy se nestahují znovu.
- Slušnost: pauza 1 s mezi dotazy na službu, retry s back-off (4, 8, 16 … s), User-Agent bez osobních údajů,
  stránkování po objectIds (2000 prvků/dávka, POST).

## Pořadí a skripty

| skript | vrstva | výstup (`.cache/beta2/…`) |
|---|---|---|
| `ipr_mc.py` | městské části (57) | `ipr_mc/mestske_casti.geojson` |
| `ruian_budovy.py` | RÚIAN stavební objekty (polygony + atributy) | `ruian_budovy/budovy_<bbox>.geojsonl.gz` |
| `ipr_zaplavy.py` | Q5/Q20/Q50/Q100, kategorie zón, drobné toky, rozliv 2013 | `ipr_zaplavy/<vrstva>_<bbox>.geojson` |
| `ipr_stromy.py` | IPR vegetační prvky (body) | `ipr_stromy/prvky_<bbox>.geojsonl.gz` |
| `osm.py` | BBBike „Prag“ `.osm.pbf` + ověření | `osm/Prag.osm.pbf` |
| `gtfs.py` | PID GTFS + výřez metra | `gtfs/PID_GTFS.zip`, `gtfs/metro.json` |
| `ipr_vysky.py` | ověření ImageServerů IPR (relativní výšky budov) a ČÚZK DMP 1G | `ipr_vysky/source.json` |

`dmr5g.py` (terén) patří jinému agentovi a je zde jen kvůli úplnosti.

Formát vektorů: GeoJSON (malé vrstvy) nebo GeoJSON Lines (`.geojsonl.gz`, 1 Feature na řádek, souřadnice na 0,01 m).
Žádná GIS knihovna není potřeba. Datumová pole ArcGIS (`platiod`, `dokonceni`, `aktualizace`) jsou ms od epochy.

## Poznámky ke službám

- **RÚIAN** (`ags.cuzk.gov.cz/arcgis/rest/services/RUIAN/Prohlizeci_sluzba_nad_daty_RUIAN/MapServer/3`) vrací polygony.
  Dotaz na složitý polygon celé Prahy server odmítá (HTTP 400), parametr `distance` u polygonu ignoruje a `returnCentroid`
  nepodporuje. Proto se Praha stahuje po buňkách 2 × 2 km (`returnIdsOnly` obdélníkem), a po stažení se prvky filtrují
  maskou (Praha + 500 m, raster 250 m) podle prvního vrcholu polygonu.
- **IPR** (`mp.iprpraha.cz/arcgis/rest/services/Hosted/…/FeatureServer/0`): `outSR=5514` funguje, max 2000 prvků na dotaz.
  Vegetační prvky jsou `MultiPoint` (skoro vždy s jedním bodem), atributy jsou jen číselné kódy, jejich významy zapisuje
  skript do `source.json` (`domains`).
- **OSM** (BBBike, ODbL): PBF je ve WGS84, do S-JTSK ho převede až zpracování (`pipeline/build`).
  V kontejneru ani `.venv` **není osmium/pyosmium**. Nejmenší řešení: `pyosmium` má hotové wheely pro linux aarch64
  a Python 3.12 (`osmium-4.4.0`, 1,7 MB, ověřeno `pip download`): `docker compose … exec -T pp-dev python -m pip install --target .cache/pylib osmium`
  (do stejné složky, kde už je numpy/pyproj/scipy). Zatím NENAINSTALOVÁNO, čeká na souhlas.
- **GTFS** (PID, CC BY 4.0): ZIP ~50 MB, `stop_times.txt` 148 MB, `shapes.txt` 134 MB (čte se streamem).
  Intervaly v `metro.json` jsou z prvního odjezdu jízdy (jízdy z různých výchozích stanic se míchají, např. zkrácené
  spoje linky A), pro přesnost se bude počítat podle jedné stanice.

## Atribuce

- ČÚZK (RÚIAN, DMP 1G, DMR 5G): CC BY 4.0, licenci u RÚIAN REST písemně potvrdit.
- IPR Praha: „data base © IPR Praha“, CC BY 4.0.
- OSM: „© přispěvatelé OpenStreetMap“, ODbL (držet v samostatných souborech).
- PID: „Data: Pražská integrovaná doprava (ROPID), CC BY 4.0, upraveno“.
