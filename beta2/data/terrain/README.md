# Terén beta2 (dlaždice výšek)

Generuje `pipeline/` (`fetch/dmr5g.py` stáhne data z ČÚZK, `build/terrain.py` je převede do dlaždic). Tato složka se necommituje (`.gitignore`), manifest a dlaždice se dají kdykoli přegenerovat.

Zdroj: Digitální model reliéfu ČR 5. generace (DMR 5G), © ČÚZK, 2026, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); převzorkováno a kvantizováno.

## Souřadnice

Herní svět = S-JTSK (EPSG:5514) s pevným počátkem, 1 jednotka = 1 m:

- `world_x = E - E0` (metry na východ), `world_z = -(N - N0)` (metry na jih), výška v m n. m.
- `E0 = -744000`, `N0 = -1054000` (E, N = souřadnice EPSG:5514 v pořadí východ, sever, jak je vrací `pyproj` s `always_xy=True`; v ČR záporné). Počátek leží u středu dnešní herní mapy Praha 12.
- Osy světa jsou osy S-JTSK, takže „sever“ světa (−z) je v Praze od zeměpisného severu stočený asi o 7,9°.

## Dlaždice

`manifest.json` popisuje všechno (CRS, kvantizaci, úrovně, dlaždice se sha256, atribuci). Úrovně:

| úroveň | krok | buněk na dlaždici | vzorků | velikost dlaždice | dlaždic | MB | pokrytí |
|---|---|---|---|---|---|---|---|
| L0 | 20 m | 128 | 129 x 129 | 2560 m | 193 | 2,4 | celá Praha (obálka + okraj ~1 km) |
| L1 | 10 m | 128 | 129 x 129 | 1280 m | 706 | 7,2 | celá Praha |
| L2 | 4 m | 320 | 321 x 321 | 1280 m | 706 | 33,4 | celá Praha (stejné dlaždice jako L1) |
| L3 | 2 m | 320 | 321 x 321 | 640 m | 2709 | 104,1 | celá Praha (vč. domácího výřezu tx,tz = −7..6, ±4480 m) |

Celkem 4314 souborů, 147,1 MB (gzip). L2 je nová úroveň (4 m, ne 5 m: 5 není násobek 2 m zdroje a 4 m dává dlaždice 1280 m shodné s L1). Runtime, který L2 nezná, ji může ignorovat: pojmenování `L2/{tx}_{tz}.dem`, formát i mřížka jsou stejné jako u ostatních úrovní. Velikosti dlaždic L0, L1/L2 a L3 jsou 2 : 1 : 0,5 násobky, takže tvoří quadtree: dlaždice L0 `(tx,tz)` obsahuje L1 (a L2) dlaždice `(2tx..2tx+1, 2tz..2tz+1)`, L1/L2 `(tx,tz)` obsahuje L3 `(2tx..2tx+1, 2tz..2tz+1)`.

Dlaždice `(tx, tz)` pokrývá `x in [tx*T, (tx+1)*T]`, `z in [tz*T, (tz+1)*T]` (T = velikost dlaždice, `tx`, `tz` mohou být záporné). Vzorky leží ve **vrcholech** mřížky: vzorek `[r][c]` má světovou polohu `(x0 + c*krok, z0 + r*krok)`, kde `x0 = tx*T`, `z0 = tz*T`. Poslední řádek a sloupec (index `cells`) je zároveň prvním vzorkem souseda: sousední dlaždice mají na společné hraně shodné hodnoty (bez švů). Řádek 0 je sever (nejmenší z).

Soubor: `L{lod}/{tx}_{tz}.dem`.

## Formát souboru .dem (verze 1)

Celý soubor je **gzip** (`mtime = 0`, deterministický). Přípona není `.gz`, aby server nepřidal `Content-Encoding`. Kdyby ho přesto přidal a prohlížeč už rozbalil, dekodér pozná podle magic bytů (`1f 8b`), zda ještě rozbalovat.

Po rozbalení: hlavička 40 bajtů (little-endian) + data.

| offset | typ | význam |
|---|---|---|
| 0 | 4 B | magic `PDT1` (`50 44 54 31`) |
| 4 | u8 | verze formátu (1) |
| 5 | u8 | číslo úrovně (0, 1, 2, 3) |
| 6 | u8 | příznaky: bit 0 = bajtové roviny (vždy 1) |
| 7 | u8 | 0 |
| 8 | u16 | `nx`, počet vzorků ve sloupci (x) |
| 10 | u16 | `nz`, počet vzorků v řádku (z) |
| 12 | i32 | `tx` |
| 16 | i32 | `tz` |
| 20 | f32 | krok vzorků v m |
| 24 | f32 | `offset` (150) |
| 28 | f32 | `quant` (0,05) |
| 32 | f32 | `x0` světové x vzorku [0][0] |
| 36 | f32 | `z0` světové z vzorku [0][0] |
| 40 | data | `nx * nz` hodnot, viz níže |

Výška: `h = offset + v * quant` (m n. m.), `v` je uint16; **`v = 65535` = NODATA** (v dnešních datech se nevyskytuje). Pokrytí 150 m až 3 426 m, krok 0,05 m (chyba kvantizace ≤ 2,5 cm).

Kódování hodnot `v[r][c]` (po řádcích):

1. predikce `p`: pro `c > 0` je `p = v[r][c-1]`; pro `c = 0`, `r > 0` je `p = v[r-1][0]`; pro `[0][0]` je `p = 0`;
2. rozdíl `d = (v - p)` modulo 65536 jako **int16**;
3. zigzag: `z = ((d << 1) ^ (d >> 15)) & 0xFFFF`;
4. bajtové roviny: nejdřív `nx*nz` nižších bajtů všech `z` v pořadí po řádcích, pak `nx*nz` vyšších bajtů.

Dekódování: z rovin složit `z`, `d = (z >> 1) ^ -(z & 1)`, a kumulativně: první sloupec `v[r][0] = (v[r-1][0] + d[r][0]) & 0xFFFF`, dál `v[r][c] = (v[r][c-1] + d[r][c]) & 0xFFFF`.

Referenční dekodéry: Python `pipeline/common/tilefmt.py` (`decode_tile`), JavaScript bez závislostí `pipeline/js/terrain_decode.js` (`decodeTile(arrayBuffer)` → `{heights: Float32Array, q: Uint16Array, nx, nz, tx, tz, lod, step, x0, z0, offset, quant}`; NODATA = NaN; používá `DecompressionStream('gzip')`, funguje v prohlížeči i v Node 18+). Test `pipeline/tests/test_js_decoder.py` ověřuje bit po bitu shodu s Pythonem.

## Tvorba úrovní

Jediný zdroj: `exportImage` z ImageServeru DMR 5G v plném rozlišení 2 m (`pixelType=F32`, `RSP_BilinearInterpolation`, S-JTSK), bbox posunutý o půl kroku, takže vzorky leží ve vrcholech mřížky. Stahuje `pipeline/fetch/dmr5g.py prague2` (bloky ≤ 2000 px, server vrací HTTP 500 u větších, pauza 1,5 s, jen bloky protínající dlaždice L0, cache komprimovaná uint16 po 0,01 m v `.cache/beta2/dmr5g/`, ~1,5 GB; 130 bloků, 425 s). Z 2 m mřížky (17 941 x 21 781 vzorků) staví `pipeline/build/terrain.py` (192 s):

- L3 = přímý řez mřížky 2 m.
- L2, L1, L0 = separabilní trojúhelníkový (tent) filtr o poloměru rovném poměru kroků (L2: `[1,2,1]/4`, L1: ±10 m, L0: ±20 m) vyhodnocený ve vrcholech výstupní mřížky (každý 2., 5., 10. vzorek). Žádná data ze serverové přehledové pyramidy. Důsledek: ve společných bodech se L3 a L1 liší jen o vyhlazení (medián 0,05 m, p99 0,8 m; dřív p99 2,6 m), L2 a L3 (p99 0,2 m) a mezi L1 a L0 žádné skoky.
- Jedno zaokrouhlení na kvantum 0,05 m na úroveň.
- Obálka Prahy je jen bbox (lon 14,22–14,71, lat 49,94–50,18) + okraj ~1 km, ne správní hranice; mimo město leží výšky okolí (až ~505 m na jihozápadním okraji obálky).
- DMR 5G je terén bez budov a vegetace. Mosty a tunely nejsou v modelu (viz `docs/research/2026-12-17-beta2-teren.md`, část 6).
- Testy: `TERRAIN_DIR=beta2/data/terrain_next python pipeline/tests/test_terrain.py` (sha256 podle manifestu, švy všech úrovní, shoda L0/L1/L2 s filtrem L3 do 0,05 m, průměr L3 v buňce L1 vs L1, množiny dlaždic = obálka).
