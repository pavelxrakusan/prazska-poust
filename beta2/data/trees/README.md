# Stromy beta2

Generuje `pipeline/build/trees.py` (po `osm.py`, který připraví `.cache/beta2/osm_extract/trees.pkl`). Formát PVT1, viz `../osm/README.md`
(dlaždice L1 1280 m, quant 0,1 m). `manifest.json` obsahuje obě sady (`sets.ipr`, `sets.osm`) s vlastním seznamem dlaždic.

## Dvě sady, dvě licence (rozhodnutí)

Licence se **drží odděleně**, protože kombinace ODbL (OSM) a CC BY (IPR) v jedné databázi je právně neověřená; konzervativně každá
sada ve svém adresáři a vlastních dlaždicích, každá s vlastní atribucí v manifestu. Klient je může kreslit společně (jde o dva
nezávislé soubory na dlaždici); ve hře musí být uvedeny obě atribuce.

| sada | adresář | licence | atribuce | obsah |
|---|---|---|---|---|
| IPR | `ipr/L1/*.pvt` | CC BY 4.0 | data base © IPR Praha | vrstva `trees` (bod): `kind` (1 strom, 2 keř, 3 zeleň v nádobách, 4 popínavá), `leaf` (kategorie dřevin: 0 neurčeno, 1 jehličnatý, 2 listnatý, 3 ovocný, 4 smíšený, 5 vřesovištní), `row` (1 = uliční stromořadí, `id_strom` vyplněno) |
| OSM | `osm/L1/*.pvt` | ODbL 1.0 | © přispěvatelé OpenStreetMap, ODbL | `trees` (bod, `natural=tree`): `leaf` (0, 1 listnatý, 2 jehličnatý, 3 smíšený), `h` (výška v m, 0 = neuvedeno); `tree_rows` (linie `tree_row`): `leaf`, `id` |

## Sloučení duplicit

- **IPR:** vrstva obsahuje zdvojené záznamy (stejná poloha, stejný `id_strom`, různé `objectid`; 139 653 z 358 234 bodů = 39 %,
  pravděpodobně historie aktualizací). Body téhož druhu do 0,3 m se slučují, zůstává záznam s vyplněnou kategorií dřevin a novější
  aktualizací. Zbývá **218 580** bodů.
- **OSM proti IPR:** OSM strom do 2 m od IPR stromu nebo keře se zahazuje (IPR má přednost, 320 kusů); OSM stromy mezi sebou do 2 m
  také (61). Zbývá 20 692 OSM stromů a 2 830 stromořadí.
- IPR pokrývá Prahu nerovnoměrně (správci plní data postupně): na okrajích a v lesích body chybí, tam doplní hra procedurální výplň.

Velikost: IPR 316 dlaždic 0,68 MB, OSM 467 dlaždic 0,16 MB. Běh 2 s.
