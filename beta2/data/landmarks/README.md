# Dominanty beta2 (3D modely, GLB)

Generuje `pipeline/` a složka se necommituje (`.gitignore`, `beta2/data/`). Postup:

```
python pipeline/fetch/ipr_3d.py                 # IPR Budovy 3D + Mosty 3D (I3S), jen listy ve výřezech dominant (~5 MB)
python pipeline/build/landmarks_osm.py --extract  # OSM building:part z .cache/beta2/osm/Prag.osm.pbf
python pipeline/build/landmarks.py --preview    # GLB + manifest.json + náhledy .cache/beta2/landmarks_preview/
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

Atribuci je nutné uvést v titulcích hry (obě, pokud se načítají modely z obou zdrojů).

## Soubor GLB

- glTF 2.0 binární, bez textur, jeden materiál (`dominanta`, bílý, `metallic 0`, `roughness 0.9`), barva je ve vrcholech (`COLOR_0`, u8 RGBA, normalizované).
- Dva uzly (= dvě sítě): `lod0` (plný model) a `lod1` (vzdálený: nejvyšší budovy si drží tvar, ostatní jsou bloky nebo zjednodušené s pevnými okraji).
- Atributy `POSITION` (f32), `NORMAL` (f32, úhel zlomu 35°: ostré hrany zdí, hladké kopule), indexy u16 (u32 nad 65 535 vrcholů).
- Souřadnice jsou **lokální** k `origin` z manifestu: `svět = origin + vrchol`, x na východ, y nahoru (m), z na jih. `origin` = referenční bod dominanty (svět, 0,1 m) a nejnižší bod modelu (m n. m.). Výšky modelu jsou absolutní (Bpv), s DMR 5G sedí na desítky cm (`base_model` vs. `foot_dmr`).
- `asset.extras` v GLB opakuje `id`, `name`, zdroj, licenci, atribuci a `origin`.

## manifest.json

`landmarks[]`: `id`, `name`, `group` (centrum / pankrac / domov), `file`, `src`, `source`, `license`, `license_url`, `attribution`, `ref_lonlat`, `origin`, `tileL1` (dlaždice L1 1280 m s počátkem), `bbox_local`, `foot_dmr` (5. percentil DMR pod půdorysem), `base_model`, `top`, `height` (nejvyšší bod nad DMR), `height_expected`, `dist_ref`, `tris` (`source`, `lod0`, `lod1`), `budget`, `replaces_ruian` (kódy `kod` RÚIAN budov z PBD1, jejichž půdorys je z ≥ 50 % pod modelem; generátor budov je nemá kreslit), `replaces_cover`, `source_ids` (ID_BUD IPR, `most:<id>`, nebo OSM `w/<id>`, `r/<id>`), `bytes`, `sha256`. Dále `totals`, `licenses`, `attribution`, `crs`.

## Runtime (návrh, zatím neimplementováno)

1. Načíst `manifest.json`, podle `group`/`tileL1` načítat jen dominanty v okolí kamery (GLTFLoader, `parse` z `ArrayBuffer`).
2. `MeshStandardMaterial({vertexColors: true})` (sdílený pro všechny), uzel `lod0` blízko, `lod1` od ~1,5 km (THREE.LOD), `position.set(...origin)`.
3. Při stavbě dlaždice budov (worker) přeskočit záznamy s `kod` v množině všech `replaces_ruian` (jednorázově z manifestu).
4. Mosty (`karluv_most`, `nuselsky_most`) kreslí i OSM vrstva silnic jako desku; buď ji u nich vynechat, nebo nechat pod modelem.
5. Atribuce do titulků podle zdrojů, které se skutečně načetly.
