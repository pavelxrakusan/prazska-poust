# Záplavová území beta2

Generuje `pipeline/build/flood.py` z `.cache/beta2/ipr_zaplavy/` (IPR Praha). Formát PVT1 jako OSM, viz `../osm/README.md`
(dlaždice L1 1280 m, `L1/{tx}_{tz}.pvt`, quant 0,1 m, polygony, vnější kruh první, bez uzavíracího bodu).

Licence **CC BY 4.0**, atribuce „data base © IPR Praha, CC BY 4.0“ (v `manifest.json`). Jiná licence než OSM, proto jiný adresář.

Vrstvy (pořadí kreslení zezadu): `q100`, `q50`, `q20`, `q5` (sloupec `q` = průtok m³/s, provozní mapy 2009: ~1770/2720/3440/4020),
`zones` (`kateg` 1 aktivní, 2 průtočná, 3 neprůtočná, 4 chráněná městem, 5 chráněná individuálně), `dvt` (drobné toky, `kateg`,
`cat` text), `rozliv2013` (skutečný rozliv). Zjednodušeno Douglas-Peuckerem na 1,5 m; kruh větší plochy je vnější, ostatní díry.
Pozn.: Q polygony jsou celkové plochy rozlivu (Q5 14,8 < Q20 20,5 < Q50 21,8 < Q100 22,9 km²), tedy postupné hladiny.
Mikroskopické útržky (< 1 m² po zjednodušení) se zahazují (počty v manifestu: `droppedTinyPolygons`).
Celá Praha: 239 dlaždic, 0,37 MB, běh 3 s.
