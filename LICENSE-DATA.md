# Licence mapových dat

Kód hry a mapová data mají různé licence. Tento soubor se týká jen dat.

## `map.json` – Open Database License (ODbL) 1.0

`map.json` obsahuje databázi odvozenou z OpenStreetMap (budovy, cesty, voda, les, pole) a výškopis ČÚZK.

- Část odvozená z OpenStreetMap: © přispěvatelé OpenStreetMap, k dispozici pod licencí
  [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
  Zdroj a podmínky: <https://www.openstreetmap.org/copyright>.
  Kdokoli smí `map.json` kopírovat, upravovat a šířit za podmínek ODbL (uvedení zdroje, sdílení odvozené databáze pod stejnou licencí).
- Výškopis: Digitální model reliéfu ČR 5. generace (DMR 5G), © ČÚZK,
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), upraveno (převzorkováno na mřížku 10 m, delta-kódováno po 0,1 m).

Postup výroby: `tools/build8.py` (OSM + výškový rastr).

## Atribuce ve hře

```
Mapa © přispěvatelé OpenStreetMap (ODbL)
Výškopis DMR 5G © ČÚZK (CC BY 4.0)
```

Až přibudou další zdroje (ortofoto, DMP 1G, data IPR Praha), doplní se sem i do atribuce ve hře
podle `docs/research/2026-11-30-licence-dat.md`.
