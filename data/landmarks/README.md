# Dominanty (3D modely)

**Od 2026-12-30 jsou všechny dominanty vlastní modely (zdroj C)** z `tools/blender/dominanty/` (Blender, headless bpy):
`export_lm.py <id>` → `.cache/lm_out/<id>.glb` (f32, k náhledu a schválení) → `pack_lm.py` → `data/landmarks/<id>.glbz` + `manifest.json`
(formát C níže). Pipeline IPR/OSM (zdroje A a B) zůstává jako původní podklad; `pipeline/build/landmarks.py` dominanty se zdrojem C
přeskočí (nepřepíše `.glbz` ani jejich záznam v manifestu), přestavbu z IPR/OSM dělá jen výslovně s `--replace-c`.
Zálohy původních modelů A/B: `.cache/landmarks_orig/` (lokálně).

```
.cache/bpyenv/bin/python tools/blender/dominanty/export_lm.py <id>          # model (na Macu)
docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python tools/blender/dominanty/pack_lm.py   # zabalení všech z .cache/lm_out
docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python pipeline/tests/test_landmarks.py
```

Původní postup A/B (pipeline):

```
python pipeline/fetch/ipr_3d.py                 # IPR Budovy 3D + Mosty 3D (I3S), jen listy ve výřezech dominant (~5 MB)
python pipeline/build/landmarks_osm.py --extract  # OSM building:part z .cache/beta2/osm/Prag.osm.pbf
python pipeline/build/landmarks.py --preview    # GLB + manifest.json + náhledy .cache/beta2/landmarks_preview/ (z hotového GLB, vidět zastínění)
LM_OUT=cesta python pipeline/build/landmarks.py # výstup mimo data/ (ladění)
python pipeline/tests/test_landmarks.py         # (součást pipeline/tests/run_all.py)
```
V `pp-dev` s `-e PYTHONPATH=/work/.cache/pylib` (DracoPy, fast_simplification, pyfqmr, osmium, scipy, PIL).
Seznam dominant a jejich výřezy: `pipeline/build/landmarks_list.py`.

## Zdroje a licence

Každý GLB je z **jednoho** zdroje (pole `src` v manifestu), licence se nemíchají:

| src | zdroj | licence, atribuce |
|---|---|---|
| A | IPR Praha „Budovy 3D“ (`Budovy_3D_WSL1`) a „Mosty 3D“ (`Budovy_3D_WSL2`), I3S SceneServer, stav 2020 | CC BY 4.0, „data base © IPR Praha“ |
| B | OpenStreetMap, Simple 3D Buildings (`building:part`, `height`, `min_height`, `roof:*`, barvy) | ODbL 1.0, „© přispěvatelé OpenStreetMap“ |
| C | vlastní model (`tools/blender/dominanty/<id>.py`), půdorysy a výšky z OSM `building:part` (ODbL), RÚIAN (CC BY 4.0 © ČÚZK) a výšek IPR (CC BY 4.0) | `license` = licence zdroje půdorysu (`ODbL 1.0` nebo `CC BY 4.0`), `attribution` ji uvádí |

Atribuci je nutné uvést v titulcích hry: v Mapě Prahy `#w2src` podle zdrojů viditelných modelů (`ATT` v js/35), v menu `#lmsrc`
(index.html, zobrazí se, když bitva má dominanty).

## Formát C (`<id>.glbz`, tools/blender/dominanty/pack_lm.py)

- Celý soubor je **gzip** (`mtime = 0`, úroveň 9; přípona není `.gz`, aby server nepřidal `Content-Encoding`). Hra rozbalí
  `DecompressionStream('gzip')`, a když už server rozbalil, pozná to podle magic (`1f 8b`). Uvnitř je platný glTF 2.0 GLB
  (GLTFLoader r187 ho po rozbalení přečte, ověřuje `pipeline/tests/test_landmarks.py`).
- `extensionsRequired: ["KHR_mesh_quantization"]`: `POSITION` = SHORT normalizovaný (VEC3, `byteStride` 8), uzel `lod0`/`lod1` má
  `translation` = střed obálky a `scale` = polovina nejdelší hrany ve všech osách stejně (normály zůstanou platné):
  `poloha = translation + scale · max(q / 32767, −1)`. `NORMAL` = BYTE normalizovaný (VEC3, `byteStride` 4), `q = round(n · 127)`.
  `COLOR_0` u8 RGBA a indexy u16/u32 beze změny. Vrcholy se neslučují ani nepřeřazují.
- Chyba: polohy nejvýš 0,7 cm (Ruzyně, největší obálka), obvykle 0,05–0,5 cm; normály do 0,4°. 46 modelů: 42,8 MiB GLB →
  10,6 MiB, největší `hrad.glbz` 1,18 MiB.
- Manifest navíc: `verts` (`lod0`, `lod1`), `quant_err_cm`; `bytes`/`sha256` jsou zabaleného souboru. `height`, `top`,
  `bbox_local`, `ref_lonlat` (= origin) přepočítá `pack_lm.py` z dekódovaného lod0. `replaces_cover` počítá `pack_lm.py`
  z půdorysu lod0 proti budovám PBD1; budova RÚIAN patří dominantě s největším pokrytím (≥ 0,5, `ruzyne` 0,25), pod tím zůstane
  z RÚIAN (žádná díra). Žádný kód není u dvou dominant.

## Načítání ve hře (js/35-svet-dominanty.js)

- Manifest se načte při vstupu do Mapy Prahy nebo bitvy (`W2LM.loadMan`), modely **líně** přes frontu s prioritou, nejvýš 2/3/4
  souběžně (low/mid/high): bitva (`forWindow`: modely zasahující do výřezu, start bitvy na ně čeká) > dlaždice budov W2 v LOD ≥ 1
  (`tileReady`: dlaždice se postaví až po dominantách, které do ní zasahují i s okrajem 200 m) > okolí kamery (2,2 / 3,5 / 5 km) >
  obzor (Hrad, katedrála, Petřín, vysílač, City Tower, City Empiria; do 9 / 16 km, na low ne).
- Kódy `replaces_ruian` dostanou workery vrstev jen od úspěšně načtených modelů (`W2.vcfg({skip})` po každém načtení). Protože se
  dlaždice LOD ≥ 1 staví až po svých dominantách (i zvýšení LOD dlaždice ve frontě, js/32), nevznikne dvojí budova ani díra;
  nenačtený nebo vadný model = jeho budovy zůstanou z RÚIAN. Rastr střech (LOD 0) se nehlídá (je jen v terénu).
- Načtený model zůstává v paměti. W2 kreslí všechny ve dvou sloučených sítích (lod0, lod1), které se jen doplňují (`addUpdateRange`,
  kapacita roste 2×); vrchol na GPU 21 B (poloha f32, normála i8, barva u8 sRGB + lesk, aId u16).
- Ladění: `window.__w2lm` (`stats.loaded/fail/loading/queued/bytes`, `byId(id).st` 0 nic / 1 stahuje / 2 načteno / 3 chyba,
  `want([ids])`).

## Soubor GLB (zdroje A a B, původní pipeline)

- glTF 2.0 binární, bez textur, jeden materiál (`dominanta`, bílý, `metallic 0`, `roughness 0.9`), barva je ve vrcholech (`COLOR_0`, u8 RGBA, normalizované). **RGB** = barva podle pravidel materiálu (`pipeline/build/landmarks_look.py`: omítka, pískovec, břidlice, patinovaná měď, sklo…) vynásobená zapečeným zastíněním (AO) a hladkým šumem (zvětrání); **A** = lesk: `255 − lesk · 255` (255 = matné; sklo 0,7, patina mědi 0,35). Hra z alfy dělá jemný odlesk slunce a odraz oblohy (js/35, na `low` vypnuto), jiné prohlížeče ji ignorují (materiál je `OPAQUE`).
- Dominanty s pravidly vzhledu (`landmarks_look.RULES`: hrad, karluv_most, tyn, radnice, narodni_muzeum, vitkov, zizkov_vysilac, vysehrad, nuselsky_most, kongresove_centrum, city_tower, city_empiria) mají síť zjemněnou půlením dlouhých hran (jen body na hranách, tvar se nemění) do rozpočtu `budget`, aby zastínění mělo rozlišení i na velkých plochách. Zdrojový detail se tím nezvětšuje: IPR LOD2 má jen to, co má (Hrad 7,6 k trojúhelníků), proto je u Hradu, Týnu a Vyšehradu zdroj B (OSM `building:part` má katedrálu, věže a vížky podrobněji).
- Dva uzly (= dvě sítě): `lod0` (plný model) a `lod1` (vzdálený: nejvyšší budovy si drží tvar, ostatní jsou bloky nebo zjednodušené s pevnými okraji).
- Atributy `POSITION` (f32), `NORMAL` (f32, úhel zlomu 35°: ostré hrany zdí, hladké kopule), indexy u16 (u32 nad 65 535 vrcholů).
- Souřadnice jsou **lokální** k `origin` z manifestu: `svět = origin + vrchol`, x na východ, y nahoru (m), z na jih. `origin` = referenční bod dominanty (svět, 0,1 m) a nejnižší bod modelu (m n. m.). Výšky modelu jsou absolutní (Bpv), s DMR 5G sedí na desítky cm (`base_model` vs. `foot_dmr`).
- `asset.extras` v GLB opakuje `id`, `name`, zdroj, licenci, atribuci a `origin`.

## manifest.json

`landmarks[]`: `id`, `name`, `group` (centrum / pankrac / domov), `file`, `src`, `source`, `license`, `license_url`, `attribution`, `ref_lonlat`, `origin`, `tileL1` (dlaždice L1 1280 m s počátkem), `bbox_local`, `foot_dmr` (5. percentil DMR pod půdorysem), `base_model`, `top`, `height` (nejvyšší bod nad DMR), `height_expected`, `dist_ref`, `tris` (`source`, `lod0`, `lod1`), `budget`, `replaces_ruian` (kódy `kod` RÚIAN budov z PBD1, jejichž půdorys je z ≥ 50 % pod modelem; generátor budov je nemá kreslit), `replaces_cover`, `source_ids` (ID_BUD IPR, `most:<id>`, nebo OSM `w/<id>`, `r/<id>`), `bytes`, `sha256`. Dále `totals`, `licenses`, `attribution`, `crs`.

## Runtime (původní návrh, implementace viz výše)

1. Načíst `manifest.json`, podle `group`/`tileL1` načítat jen dominanty v okolí kamery (GLTFLoader, `parse` z `ArrayBuffer`).
2. `MeshStandardMaterial({vertexColors: true})` (sdílený pro všechny), uzel `lod0` blízko, `lod1` od ~1,5 km (THREE.LOD), `position.set(...origin)`.
3. Při stavbě dlaždice budov (worker) přeskočit záznamy s `kod` v množině všech `replaces_ruian` (jednorázově z manifestu).
4. Mosty (`karluv_most`, `nuselsky_most`) kreslí i OSM vrstva silnic jako desku; buď ji u nich vynechat, nebo nechat pod modelem.
5. Atribuce do titulků podle zdrojů, které se skutečně načetly.
