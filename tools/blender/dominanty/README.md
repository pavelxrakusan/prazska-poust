# Vlastní modely dominant (Blender, headless bpy)

Ručně (procedurálně) modelované dominanty pro Mapu Prahy a bitvu. `export_lm.py` vyrobí GLB (f32) do `.cache/lm_out/`,
`pack_lm.py` ho zkomprimuje do hry (`data/landmarks/<id>.glbz`, formát C v `data/landmarks/README.md`, čte ho
`js/35-svet-dominanty.js`, `lmGlb`), zdroj `src: "C"` (vlastní model).
Plán: `docs/plans/2026-12-30-dominanty-modely.md`. Pilot: `tyn.py`.

| Soubor | Co to je |
|---|---|
| `kit.py` | Stavebnice: rámce, tělesa, okna, oblouky, opěráky, fiály, věžičky, štíty, římsy, střechy, kopule, sloupy, skleněné fasády, příhradoviny, generický dům, materiály `MATS`. Čistý Python + numpy (bez bpy), takže jde zkoušet i mimo Blender. |
| `export_lm.py` | Stavba → scéna `.blend` → GLB do `.cache/lm_out/` → náhledy a srovnání s fotkami. Obecné pro každé `id`. |
| `<id>.py` | Model jedné dominanty: `build(G, ctx)`, `VIEWS`, `REFS`, `BUDGET`, `SOURCE`, `ATTRIBUTION`. |
| `footprints.py` | V `pp-dev`: půdorysy a výšky z OSM (`building:part`) a RÚIAN pro dominantu → `data/<id>.json` (lokální souřadnice). |
| `pack_lm.py` | Komprese do hry: `.cache/lm_out/*.glb` → `data/landmarks/<id>.glbz` (gzip, KHR_mesh_quantization: polohy i16, normály i8) + `manifest.json` (licence, `replaces_cover`, výška, obálka, žádný kód RÚIAN dvakrát). Lze pouštět opakovaně. |
| `shots.py` | Záběry pro náhled ve hře (`tools/trailer/capture.py`, scéna `mapa`). |
| `data/<id>.json` | Podklady (ODbL / RÚIAN): `osm_parts` (id, tagy, polygony), `ruian` (kód, prstence, okap, hřeben). |
| `<id>.blend` | Scéna pro schválení v Blenderu (necommituje se, `*.blend` v `.gitignore`). |

## Postup pro novou dominantu

1. Podklady (jednou, v kontejneru):
   ```
   docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python tools/blender/dominanty/footprints.py <id>
   ```
2. Dnešní model a půdorys si prohlédni (otevři `<id>.blend` po prvním exportu, kolekce `<id>_orig`), z `data/<id>.json`
   vezmi polohu, natočení osy a rozměry. Fotky z `.cache/ref/dominanty/<id>/` (Wikimedia Commons, jen pro srovnání,
   do repa nepatří).
3. Napiš `tools/blender/dominanty/<id>.py` (vzor `tyn.py`):
   ```python
   import kit
   from kit import Frame, ngon, rect, window, window_outline
   ID = '<id>'
   BUDGET = 60000            # lod0 trojúhelníků (Hrad do 150 k); lod1 ≤ 15 % lod0
   SOURCE = 'vlastní model (tools/blender/dominanty/<id>.py); půdorys a výšky podle …'
   ATTRIBUTION = '…'         # zachovat atribuci zdroje půdorysu (OSM: ODbL, IPR: CC BY 4.0)
   VIEWS = {'namesti': dict(target=(x, y, z), az=262, el=9, dist=175, lens=40), …}   # 3–4 náhledy
   REFS = {'foto1': dict(target=…, az=…, el=…, dist=…, lens=…)}                      # pohled jako fotka
   def build(G, ctx):        # ctx: man (záznam manifestu), place (origin, bbox, top, height, foot), data (footprints)
       with G.at(Frame.axis((x0, z0), deg)):
           G.part('vez')
           …
   ```
4. Export, scéna a náhledy (na Macu, headless):
   ```
   .cache/bpyenv/bin/python tools/blender/dominanty/export_lm.py <id> --preview [--compare] [--samples 24]
   ```
   Vypíše počty trojúhelníků, vrcholů, velikost, **pokrytí starého půdorysu** (musí být ≥ 0,85) a výšku (±5 %),
   uloží `tools/blender/dominanty/<id>.blend`, `.cache/lm_out/<id>.glb`, `.cache/lm_out/manifest.json`,
   `.cache/lm_out/<id>_report.json` a náhledy `docs/marketing/dominanty/<id>_blender_<pohled>.png`.
   S `--compare` ke každé fotce `.cache/ref/dominanty/<id>/<jméno>.jpg`, která má pohled v `REFS`, vyrobí
   `docs/marketing/dominanty/<id>_srovnani_<jméno>.jpg` (fotka vlevo, render vpravo). Podle srovnání oprav proporce,
   siluetu, počet oken a věžiček a barvy (pohled v `REFS` laď, dokud nesedí horizont a sbíhání).
5. Náhled ve hře bez zásahu do `data/` (kontejner, `LM_OUT` přesměruje `data/landmarks/*` na `.cache/lm_out/`):
   ```
   python3 tools/blender/dominanty/shots.py <id> po        # pohledy doplň do shots.py (VIEWS)
   # z kořene projektu, příkaz docker samostatně (viz CLAUDE.md, Testování)
   docker compose -f docker/compose.yml -p pp-dev exec -T -e CHROME_ARGS=--disable-dev-shm-usage -e LM_OUT=.cache/lm_out pp-dev python tools/trailer/capture.py --stills --st a --aspect 16x9 --scale 0.6667 --shots .cache/dominanty/<id>_po.json --out docs/marketing/dominanty
   ```
   „Před“ stejně, jen bez `-e LM_OUT=…` a se značkou `pred`. Pozor: výška cíle kamery je nad `hCam` (počítá i budovy),
   cíl dávej na volné místo.
6. **Schválení** (Pavel v Blenderu): teprve pak zabalit do hry (zabalí všechny modely z `.cache/lm_out/manifest.json`, nebo
   jen vyjmenované; staré `*.glb` z `data/landmarks/` smaže, zálohy jsou v `.cache/landmarks_orig/`):
   ```
   docker compose -f docker/compose.yml -p pp-dev exec -T -e PYTHONPATH=/work/.cache/pylib pp-dev python tools/blender/dominanty/pack_lm.py [id …] [--dry]
   ```
   Vypíše velikost před/po, chybu kvantizace a změny `replaces_ruian` (kód s pokrytím < 0,5 zůstane z RÚIAN, kód dvou dominant
   dostane ta s větším pokrytím). Nová dominanta musí být i v `pipeline/build/landmarks_list.py` (`src='C'`, lon/lat = origin,
   `budget`; `pack_lm.py` na chybějící upozorní). Pak `pipeline/tests/test_landmarks.py`, `tests/beta2_dominanty.py`
   a `tests/all.py --fast`.

## Konvence

- **Osy a jednotky:** kit pracuje v herních lokálních souřadnicích dominanty: x = východ, y = nahoru, z = jih, metry,
  počátek = `origin` z manifestu (y = 0 je `origin[1]` = pata modelu; terén pod půdorysem bývá 0–2 m nad ní, zdi začínej
  na y = 0). V Blenderu je X = x, Y = −z (sever), Z = y. Přední strana stavby není pevná, osu stavby dává `Frame.axis`.
- **Poloha a půdorys:** musí sedět na dnešní model (`pokryti_stareho` ≥ 0,85 v reportu, výška ±5 %). Nejvyšší bod drž
  na stejném místě a výšce (test porovnává výšku nad DMR s manifestem ±0,5 m, manifest ji z exportu přepočítá).
- **`replaces_ruian` se nemění:** model musí pokrýt všechny budovy RÚIAN z tohoto seznamu (jinak díra ve městě),
  proto se modelují i okolní domy bloku (`kit.house_block`, okna jen do ulice: `win_skip` se sousedy).
- **Rozpočet:** soubor do 1,5 MiB po `pack_lm.py` (test), lod0 do `BUDGET` trojúhelníků, lod1 ≤ 15 % lod0. Velikost určují hlavně
  **vrcholy** (28 B: pozice a normála f32, barva u8): ostré hrany a změny materiálu je zdvojují. Prakticky ~40 k vrcholů
  na soubor. Šetři: okna domů jako `rect_window` (bez otvoru), opakované drobnosti jen na lod0 (`if G.lod == 0`),
  velké plochy `sub=` jen tam, kde je potřeba AO.
- **Díly:** `G.part('jmeno')` = jeden objekt v Blenderu, česky bez diakritiky a logicky (`vez_sever`, `vez_sever_helmice`,
  `lod_hlavni`, `strecha_lod`, `presbytar`, `stit_zapad`, `madona`, `tynska_skola`, `dum_<osm id>`…).
- **Barvy:** jen klíče `kit.MATS` (sRGB + lesk). Nové materiály přidávej do `MATS` s popisem. Odstín plochy jde
  doladit `(klíč, faktor)` (řady krytiny, zvětrání). Lesk: sklo 0,55–0,7, zlato 0,75, patina 0,35, břidlice 0,25.
  Hra barvy stěn mírně tlumí (stěny ×0,84 v Mapě Prahy, ×0,8 v bitvě), ve hře vypadají tmavší než v Blenderu.
- **LOD1** staví stejný `build` s `G.lod == 1`: prvky kitu se zjednoduší samy (okna = tmavé plochy bez otvorů,
  věžičky = jehlan, bez kružeb, vikýřů, kraby, řad krytiny), zdi bez otvorů (`outs if G.lod == 0 else []`).
- **Orientace ploch:** CCW při pohledu zvenku (pravotočivě, normála ven). Pomocníci kitu to dodržují; u nejistého pořadí
  `G.poly_away(body, m, bod_uvnitř)`. Na normálách záleží kvůli zapečenému AO (paprsky jdou ven).
- **Licence:** žádné cizí modely ani textury. Půdorys a výšky z OSM (ODbL) nebo IPR (CC BY 4.0) → atribuci zachovat
  v `ATTRIBUTION` a v manifestu (`license` beze změny).

## API kitu (výběr)

Rámce a pomůcky: `Frame.axis((x, z), deg)` (osy stavby u, y, v), `Frame.make(o, ex, ey, ez)`, `G.at(frame)`,
`G.wall(a, b, y0, inside)` (líc stěny: s podél, y nahoru, n ven), `ngon`, `rect`, `ring_pos`, `offset_ring`,
`simplify_ring`, `densify`, `inside_pt`, `outline_walls(G, ring, y0, y1, m)`.

Tělesa: `G.poly`, `G.poly_away`, `G.quad(…, sub=)`, `G.prism(ring, y0, y1, m)`, `G.frustum`, `G.pyramid`, `G.box`,
`G.sphere`, `G.lathe(c, [(r, y)…])` (rotační: kopule, balustry, sloupy), `G.extrude_profile` (deska z obrysu ve stěně),
`G.rod(a, b, r)` (tyče, lana).

Stěny a otvory (v rámci stěny): `G.wall_with_openings(L, y0, y1, [obrysy])` (otvory smí být i nad sebou v řadách, stěna se
sama rozdělí na vodorovné pásy; v jedné řadě se otvory nesmí v s překrývat), `window_outline`, `window` (gotické /
půlkruhové / segmentové / oslí hřbet: ostění, sklo, sloupky, příčle, kružba, okapnice), `blind_window` (reliéf bez otvoru),
`rect_window` (obdélník + parapet, nadpraží, šambrána), `facade_grid` (řady oken po patrech), `arcade` (podloubí),
`rose` (rozeta), `dial` (ciferník, orloj), `pilasters`, `wall_box` (římsa, pilastr, lizéna), `band_wall` (kordonová římsa).

Gotika a věže: `buttress` (opěrák s odskoky a fiálou), `pinnacle`, `crockets` (kraby po hraně štítu), `spire` (jehla,
podsada, pásy krytiny, makovice, kříž), `turret` (nárožní věžička na krakorci), `lucarne` (vikýř), `statue` (socha se
svatozáří).

Střechy a kopule: `roof_gable` (sedlová / valbová, řady krytiny `courses`), `roof_shed` (pultová), `roof_ring` (valba
nad libovolným půdorysem), `roof_cone`, `dome` (tambur s okny, lucerna), `onion` (cibule), `gable`/`gable_profile`
(`tri`, `stepped`, `venetian`, `curved`).

Moderní stavby: `glass_facade` (sklo + sloupky + pásy), `ribbon_windows` (pásová okna), `truss` (příhradový nosník),
`column` (sloup s patkou a hlavicí).

Generické: `house_block(G, ring, y0, eave, ridge, m_wall, m_roof, win_skip=…)` (dům bloku s okny a valbou).

Umístění: `kit.place(záznam manifestu)` → origin, bbox (lo, hi) lokálně, top a foot nad origin.

## Formát a kontroly

- GLB: uzly `lod0`, `lod1`, materiál `dominanta`, `asset.extras` = id, jméno, zdroj, licence, atribuce, origin, model.
  Barvy: RGB = sRGB materiálu × odstín × AO (16 paprsků do 9 m, zem v úrovni paty) × šum zvětrání × špína u země,
  A = 255 − lesk·255. Normály: úhel zlomu 35° (ostré hrany zdí, hladké kopule a oblouky).
- Ve hře (`pack_lm.py`): gzip + KHR_mesh_quantization, chyba poloh < 1 cm, normál < 0,5°, ~25 % velikosti GLB. Limit souboru
  1,5 MiB platí po zabalení (Hrad 1,18 MiB), celkem do 12 MiB (test). Hra stahuje jen dominanty u kamery / ve výřezu bitvy.
- Testy po převzetí do `data/`: `pipeline/tests/test_landmarks.py` (formát C, velikost, sha, výška, licence, GLTFLoader po rozbalení),
  `tests/beta2_dominanty.py` (líné načítání, dekódování, výběr, bitva s modely a bez) a `tests/all.py --fast` (hra se načte bez chyb).
