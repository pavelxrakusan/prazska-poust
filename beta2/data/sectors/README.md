# Sektory (městské části) beta2

`sectors.json` (118 kB, necomprimované; server může gzipovat) generuje `pipeline/build/sectors.py` z IPR „Městské části“ (57 polygonů).
Licence **CC BY 4.0**, atribuce „data base © IPR Praha, CC BY 4.0“.

```
{ format, version, crs, license, attribution, simplifyToleranceM: 10, count: 57,
  sectors: [ { code (kód MČ z RÚIAN), name ("Praha 12", "Praha-Libuš"), short, centroid [x,z], area_km2, area_src_km2,
               bbox [x0,z0,x1,z1], neighbors: [{code, border_m}] (seřazeno podle délky společné hranice),
               polygons: [ [vnější, díry…] ]  // kruh = [x0,z0,x1,z1,…] ve světových souřadnicích, 0,1 m, bez uzavíracího bodu,
                                              // vnější kruh má kladnou plochu (shoelace v x,z) } ] }
```

Souřadnice jsou herní (`world_x = E - E0`, `world_z = -(N - N0)`). Zjednodušení ~10 m je po **sdílených obloucích**: hranice mezi
sousedy se zjednoduší stejně z obou stran (bez mezer a překryvů). Sousednost = společná hrana (≥ 1 sdílený úsek). Celková plocha
496,2 km² (shoda s originálem). Pozn.: `SHAPE__Area` v atributech IPR je v pseudo-Mercatoru (~2,4× větší), proto `area_src_km2` je
spočtená z originálních polygonů.
