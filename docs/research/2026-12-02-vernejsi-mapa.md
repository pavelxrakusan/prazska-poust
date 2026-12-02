# Věrnější mapa: výšky budov, ortofoto, masky využití území

Ověřeno: 2026-12-02. Stránky a API byly skutečně otevřeny (viz Zdroje); nic se nestahovalo ve velkém (jen JSON metadata a bodové dotazy). Není to právní poradenství. U věcí, které jsem nemohl ověřit, je výslovně „NEOVĚŘENO“.

## 0. Přesný výřez mapy (z `tools/build8.py`)

Počátek `lat0=49.986, lon0=14.4255`, `KX=111320*cos(lat0)=71 575 m/°`, `KZ=110 574 m/°`, posun `CX=-200, CZ=-150`, `HALF=4000`. Lokální `x = (lon-lon0)*KX - CX`, `z = -(lat-lat0)*KZ - CZ`, rozsah x i z je ±4000 m (osa +z míří na jih).

| | hodnota |
|---|---|
| Střed výseku | lat 49,98736, lon 14,42270 |
| WGS84 bbox (vypočteno) | lon 14,3668 až 14,4786; lat 49,9512 až 50,0235 |
| S-JTSK (EPSG:5514), obálka natočeného čtverce | Y -748 750 až -739 710, X -1 058 600 až -1 049 530 (odhad z 3 bodů naměřených IPR službou, natočení Krováka ~7,9°, přesnost ~100 m) |
| Pokrytí IPR rastrem relativních výšek | S-JTSK x -757 500 až -720 000, y -1 060 000 až -1 032 000 (jih bboxu má rezervu ~1,4 km) |

Poznámka k `map.json`: budova je `[typ, h, souřadnice]`, výška `h` je dnes z OSM `height`, jinak `building:levels*2,9+(1,5 nebo 0,5)`, jinak výchozí podle typu (`bldInfo`, build8.py ř. 83–101). Výškový údaj už v `map.json` je, takže nové výšky nezvětší soubor.

OSM v bboxu (Overpass, 2026-12-02): `way[building]` = 18 812, z nich s `height` jen 51 (0,3 %). Počet s `building:levels` jsem nezjistil (Overpass 429/502, opakování selhalo). Skoro všechny výšky jsou tedy dnes odhad podle typu, takže OSM samo nestačí.

## 1. Výšky budov

| zdroj | licence | formát | velikost | URL | doporučení |
|---|---|---|---|---|---|
| **IPR Praha: Relativní výšky budov** (výška nad terénem, počítáno z modelu zástavby a DTM) | CC BY 4.0 (Hub API: `license: CC-BY-4.0`, text „data base © IPR Praha“) | rastr 1 m/px, F32, hodnoty -4 až 221 m, NoData mimo budovy a mosty; ImageServer i ZIP `bud_rel.zip` | ZIP 214 MB (celá Praha, jen vývoj, necommitovat); výřez ImageServerem | ImageServer: https://gs-pub.praha.eu/imgs/rest/services/d3m/relativni_vysky_budov/ImageServer ; ZIP: https://www.arcgis.com/sharing/rest/content/items/ad9aca20e9c042d2b52eb31ff18961b6/data (odpověď přes 10 MB, soubor existuje, nestaženo) ; položka: https://opendata.geoportalpraha.cz/api/search/v1/collections/all/items/ad9aca20e9c042d2b52eb31ff18961b6 | **ANO, hlavní zdroj.** Vyzkoušeno: bodový `identify` na budově vrátil 7,8 m, statistika výřezu 3×2 km: 339 487 pixelů, max 53,9 m, průměr 8,5 m. |
| IPR: Absolutní výšky budov / Nadmořské výšky terén a budovy | CC BY | rastr 1 m, F32 | 4,2 GB (zip) | https://gs-pub.praha.eu/imgs/rest/services/d3m/absolutni_vysky_budov/ImageServer | NE, relativní stačí |
| IPR: Digitální model povrchu 1 m | CC BY | rastr | 1,8 GB | položka na https://opendata.geoportalpraha.cz (Image Collection, modifikováno 2026-11-27) | NE (tvar střech by šel, ale příliš velké) |
| IPR: Budovy 3D (LOD2, plošky stěn/střech, ID budovy) | CC BY 4.0 potvrzeno v metadatech Hub (dříve v CLAUDE/rešerši „nepotvrzeno“) | 3D shapefile po listech 1:5000, od 2023 i CityGML a multipatch, S-JTSK | neznámá (odkaz na balíčky nenalezen; Hub položka je jen Web Scene) | https://opendata.geoportalpraha.cz/datasets/budovy-3d-buildings-3d-model ; popis https://geoportalpraha.cz/en/data-and-services/articles-and-projects/3d-model/3d-model-budovy-mosty | ZATÍM NE. Přesnost ≥ 0,5 m, vznik 2001–2008, aktualizace 2020. Dává tvary střech, ale převod LOD2 do prohlížeče je velká práce. Zvážit pro dominanty. |
| IPR: 3D mesh (fotorealistický) | licence neuvedena, „všechna práva vyhrazena“ | OBJ | GB | https://geoportalpraha.cz/data-a-sluzby/clanky-a-projekty/3D-model/3D-mesh | NEVHODNÉ (licence nepotvrzena, velikost) |
| ČÚZK DMP 1G minus DMR 5G | CC BY 4.0 (metadata obou) | TIN body LAZ (S-JTSK, ETRS89/TMzn), ATOM po listech | velikost listu NEOVĚŘENA; ATOM XML je > 10 MB, nešlo otevřít | https://atom.cuzk.gov.cz/DMP1G-SJTSK/DMP1G-SJTSK.xml ; metadata https://geoportal.gov.cz/php/micka/record/basic/CZ-CUZK-DMP1G-V?dlang=eng | Jen záloha pro okraje mimo Prahu. DMP 1G: sběr 2009–2013, chyba 0,4 m u budov, revize 2023. Vyžaduje zpracování mračen bodů (PDAL/lidR), nejdražší varianta. |
| ČÚZK RÚIAN `PocetPodlazi` (VFR) | CC BY 4.0 | XML (VFR) | po obcích | https://cuzk.gov.cz/ruian/Poskytovani-udaju-ISUI-RUIAN-VDP/Vymenny-format-RUIAN-(VFR)/DL058RR2-v5-0-Struktura-a-popis-VFR_final.aspx | Volitelné pro okraje: podlaží, ne výška; budovy jako body, párování nepřesné. |
| OSM `height` / `building:levels` | ODbL | už v `map.json` | 0 | – | Ponechat jako záloha a pro novostavby. `height` je jen u 51 budov. |

### Doporučená kombinace a párování

1. Pro každou budovu z OSM (`map.json`, souřadnice v lokálních m, x, z) vrať polygon do S-JTSK (inverze `P()` a Krovák, např. pyproj v `.venv`) a udělej zonální statistiku nad rastrem relativních výšek: pixely uvnitř polygonu zmenšeného o ~1 m, ignorovat NoData.
2. Výška `h`: pro ploché střechy medián, pro šikmé střechy 80.–90. percentil jako hřeben a (pokud hra staví střechu zvlášť) 10.–20. percentil jako okap. Při pokrytí pixely < 30 % polygonu (stará data, novostavba) použít stávající odhad z OSM.
3. Mosty jsou v rastru taky; OSM maska budov je odstraní.
4. Výstup jako samostatný soubor `heights.json` (pole indexované pořadím `b` v `map.json`, 1 desetinné místo nebo uint16 po 0,1 m, ~40–80 KB), aby se licence IPR (CC BY) nemíchala přímo do ODbL souboru `map.json`. Kontrola: počet záznamů a hash `map.json` v hlavičce.
5. Zdrojový raster a ZIP ukládat do `.cache/` (necommitovat).

Odhad zisku: místo odhadu podle typu skutečné výšky u všech budov v Praze, odhad velikosti v repu +0,05 MB.

Pokrytí: IPR data jsou jen Praha. Bbox je podle Hub/ImageServer extentů celý uvnitř obdélníku služby (lat 49,919–50,214), ale hranice Prahy z obdélníku nevyplývá. Jihovýchod (Dolní Břežany) a pravděpodobně úzké pruhy na jihu a západě jsou mimo hlavní město, tam bude NoData. NEOVĚŘENO přesným podílem; zjistí se při zonální statistice (podíl budov bez pixelů).

Rizika kvality: model zástavby vznikl 2001–2008, aktualizace 2020; rastr má `modified` 2026-04-30, ale zdroj aktualizace nepopsán. Novostavby po 2008 mohou chybět nebo mít starou výšku (NEOVĚŘENO, ověřit na Modřanka Tower).

## 2. Ortofoto jako barevný podklad terénu

| zdroj | licence | formát a služba | rozlišení | URL | doporučení |
|---|---|---|---|---|---|
| **ČÚZK Ortofoto ČR** | CC BY 4.0, bez poplatků, otevřená data od 1. 7. 2023 | ArcGIS MapServer (REST, WMS, WMTS), dlaždice 256 px, S-JTSK, max export 4096×4096 px; ATOM JPEG listy 2,5×2 km | 12,5 cm/px, snímkování 2024–2025, revize 31. 12. 2025 | https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer ; metadata https://geoportal.gov.cz/php/micka/record/basic/CZ-CUZK-ORTOFOTO-R?dlang=eng | **ANO, hlavní.** Jeden zdroj pro celý bbox včetně okrajů mimo Prahu. `copyrightText` služby: „© ČÚZK“. |
| IPR Praha ortofoto (barevné) | CC BY (Hub) | ImageServer, S-JTSK, `exportImage` do 15 000×4 100 px | 10 cm/px; popis služby uvádí snímkování 8. 6. 2024, Hub popis datum 2026 (NESOULAD, nejde se spolehnout na datum) | https://gs-pub.praha.eu/imgs/rest/services/ort/letecke_snimkovani/ImageServer | Záloha pro Prahu. Pozor, kryje jen Prahu. |
| IPR ortofoto mimovegetační (jaro, bez listí) | CC BY | ImageServer | 5 cm/px (služba), snímkování březen 2025 | https://gs-pub.praha.eu/imgs/rest/services/ort/mimovegetacni_letecke_snimkovani/ImageServer | Zajímavé pro čitelnější zem pod stromy (parky, zahrady), ale extent jen S-JTSK x -757 500 až -722 500, y -1 060 000 až -1 034 000: sever bboxu OK, jih těsně. |

Atribuce: ČÚZK: „ČÚZK, 2025“ a odkaz na CC BY 4.0, uvést úpravu („převzorkováno a rozřezáno“). Podmínky síťových služeb ČÚZK (v1.0, 2016) navíc u použití služby žádají „ČÚZK – on-line“ a odkaz na podmínky; protože do repa půjde jednorázový export a ne živá služba, spadá to pod licenci dat CC BY 4.0 (viz předchozí rešerše), ale konzervativně uvést obojí. IPR: „data base © IPR Praha“ (EN stránka) / „datový podklad © IPR Praha“ (CS stránka).

### Rozlišení, formát, rozpočet (8×8 km)

GPU paměť, ne soubor, je limit: textura 4096² RGBA = 64 MB (+33 % mipmapy), 8192² = 256 MB, mobil to neunese. Velikosti souborů níže jsou odhady (nezkoušeno) pro letecký snímek:

| varianta | m/px | pixely | JPEG q~70 | WebP q~70 | poznámka |
|---|---|---|---|---|---|
| nízké | 4 | 2048² | ~1 MB | ~0,7 MB | mobil / low |
| **doporučené** | 2 (1,95 při exportu 4096 px) | 4096² | 3–5 MB | 2–3,5 MB | desktop high; jeden export z ČÚZK |
| detail | 1 | 8192² (4×4096² dlaždice) | 12–18 MB | 8–12 MB | jen dlaždicově podle vzdálenosti, ne do plánu |

Doporučení: 4096² (≈1,95 m/px) jako jedna dlaždice nebo 4×2048², uložit WebP/JPEG (CSP: bez eval, textura z `Image`, ne KTX2, pokud nebude `ktx2` lokálně; KTX2 UASTC/ETC1S snižuje GPU paměť, ale vyžaduje `toktx` nástroj). Ortofoto použít jako **nízkofrekvenční barvu** (tint) k CC0 detailním texturám, ne jako finální vzhled: obsahuje střechy, stíny aut a stromů a světlo z jednoho času (dvojí stíny s dynamickým sluncem ve hře).

Postup stažení (konkrétně):
- ČÚZK export, jediný požadavek (NEOVĚŘENO spuštěním, standardní ArcGIS REST): `…/ORTOFOTO/MapServer/export?bbox=<xmin>,<ymin>,<xmax>,<ymax>&bboxSR=5514&imageSR=5514&size=4096,4096&format=jpg&f=image`. Obálka natočeného čtverce v S-JTSK má ~9,1 km, tj. ~2,2 m/px při 4096 px; výsledek je v S-JTSK a je třeba přeprojekce na lokální osy hry (rotace ~7,9° + měřítko), proto raději exportovat v EPSG:3857/4326 `bboxSR=4326&imageSR=3857`, nebo vlastní warp (rasterio/gdalwarp ve `.venv`).
- Alternativa bez nejistot ke službě: ATOM listy JPEG (12,5 cm, listy 2,5×2 km, tj. ~4 listy na 5×4 km, pro 8×8 km řádově 6–9 listů, velikost listu NEOVĚŘENA) a zmenšit. Licence je tu nejjednoznačnější.
- Limity: žádný číselný limit pro ČÚZK ani IPR nenalezen. ČÚZK si ponechává právo technicky zablokovat přetěžující uživatele. Stačí ≤ 10 požadavků s prodlevou, žádné stahování dlaždic po stovkách. User-Agent obecný (bez údajů o projektu).
- Talk-cz (2025) zpochybňoval licenci WMS ČÚZK; oficiální metadata říkají CC BY 4.0. U sporu je bezpečnější ATOM nebo kontaktovat ČÚZK.

## 3. Masky využití území

Co máme: `map.json` už obsahuje plochy (`farm, meadow, resid, indus, allot, orchard, cemet, park, scrub, forest, pitch, water, runway`) z OSM. Chybí zahrady u domů, zpevněné plochy, parkoviště.

| zdroj | licence | co dává | URL | doporučení |
|---|---|---|---|---|
| Ortofoto jako tint (viz 2) | CC BY | všechno najednou: zahrady, parkoviště, pole, zeleň, i s aktuální barvou | – | **První volba**, nejvíc za nejméně práce |
| OSM `landuse`/`leisure`/`amenity=parking` (už zpracováno, lze přidat `parking`, `landuse=garages`, `residential`) | ODbL | plochy z OSM, ostré hrany | Overpass | Levné doplnění do `areaClass` v `tools/build8.py` (parkoviště, zahrady); `map.json` roste málo |
| IPR Sdílená data o zeleni (základní plochy zeleně, vegetační prvky plocha), Parky ÚAP, Stromořadí | CC BY (Hub, Feature Service, modif. 2026-11-20) | polygony zeleně a vegetace včetně soukromé zeleně? (NEOVĚŘENO, popisy mluví o městské zeleni) | https://opendata.geoportalpraha.cz/api/search/v1/collections/all/items?q=zele%C5%88 | Volitelné, jen Praha, vyžaduje stahování FeatureService (GeoJSON), plochy zeleně do masky |
| ČÚZK ZABAGED polohopis / RÚIAN druh pozemku | CC BY 4.0 | zahrady, zpevněné plochy, travní porosty; i mimo Prahu | ATOM, https://www.cuzk.gov.cz/Uvod/Produkty-a-sluzby/Otevrena-data/Otevrena-data-zakladni-informace.aspx | Zatím ne: názvy tříd a velikosti nepotvrzeny (NEOVĚŘENO) |

Maska RGBA z `map.json` se dá generovat za běhu (z AREAS) bez nového assetu, 0 B. Z ortofota se dá odvodit pouze přibližně (NDVI není, jen RGB).

## 4. Rizika

- **Licence a atribuce**: ČÚZK (CC BY 4.0, „ČÚZK, 2025“, uvést úpravu) a IPR (CC BY 4.0, „data base © IPR Praha“) do menu „Zdroje“ a na úvodní obrazovku vedle OSM (ODbL). Data nemíchat v jednom souboru s OSM (`heights.json`, textury zvlášť). IPR Budovy 3D licence dříve „nepotvrzena“, nyní CC BY 4.0 podle Hub API.
- **Rozpor v datech**: IPR popis ortofota (2026) vs. služba (8. 6. 2024 / 2025). U atribuce nepsat konkrétní rok snímkování IPR, jen „IPR Praha“.
- **Hranice Prahy**: IPR data končí; jihovýchod bboxu leží mimo (Dolní Břežany). Fallback na OSM a ČÚZK ortofoto.
- **Velikost a paměť**: ortofoto 4096² = 64–85 MB GPU, na slabých zařízeních nabídnout 2048² (Q=low).
- **Vizuální**: ortofoto má vlastní stíny, střechy a auta, v noci a při změně času dává nepřirozený vzhled. Použít zjednodušený (rozmazaný) tint s nízkou sytostí.
- **Aktuálnost**: IPR 3D model 2001–2008 (aktualizace 2020), ČÚZK DMP 1G 2009–2013, ortofoto 2024–2025: novostavby bez výšek.
- **ODbL**: `map.json` je pravděpodobně odvozená databáze (viz 2026-11-30-licence-dat.md); doplnění o vrstvy z jiných licencí raději odděleně.
- **Servisní limity**: ČÚZK/IPR mohou zablokovat přetížení; stažení jednorázové, výsledek commitnout jednou a v `MANIFEST.json` uvést zdroj a sha256.

## 5. Doporučený postup (5–8 kroků)

1. `tools/fetch_heights.py` (dev, výstup do `.cache/`): stáhnout výřez rastru relativních výšek (ImageServer `exportImage` po pásech nebo ZIP 214 MB), uložit GeoTIFF. Velikost v repu 0.
2. Zonální statistika nad polygony z `map.json` (pyproj pro S-JTSK, rasterio/numpy; ověřit na 5–10 známých budovách: Modřanka Tower, radnice Prahy 12, panelák Modřany), vypsat podíl budov bez dat.
3. Zapsat `heights.json` (uint16, 0,1 m, ~40–80 KB) a do hry (beta) použít místo odhadu z typu, s fallbackem na stávající `h`. Test: `tests/all.py`, výška v mezích, žádné NaN.
4. `tools/fetch_ortho.py`: ČÚZK export 4096² (bbox v EPSG:4326/5514), přeprojekce na lokální osy, uložit JPEG/WebP 2048² a 4096². Spočítat sha256, `MANIFEST.json` s atribucí (zdroj, licence, úpravy).
5. Do bety: textura jako tint terénu (násobení s CC0 detailem), 2048² při `LOWQ`, 4096² jinak, asynchronní načtení jako `window.__terTex`; bez ní zůstane současný vzhled.
6. Masky: rozšířit `areaClass` v `build8.py` (parkoviště, zahrady) nebo generovat masku za běhu z `AREAS`.
7. Atribuce do menu „Zdroje“, `assets/LICENSES.md` a úvodní obrazovky; `LICENSE-DATA.md` s ODbL pro `map.json`.
8. Teprve pak zvážit IPR Budovy 3D (LOD2) pro dominanty a RÚIAN/DMP pro okraje.

### Odhad velikosti assetů

| položka | velikost v repu |
|---|---|
| `heights.json` | 0,04–0,08 MB |
| ortofoto 4096² WebP/JPEG | 2–5 MB |
| ortofoto 2048² (low) | 0,7–1,5 MB |
| maska využití (pokud ne za běhu) | 0–0,5 MB |
| celkem | ~3–7 MB (v rozpočtu fáze, mimo 8 MB textur terénu jen těsně; sečíst s `assets/textures/`) |

## Nejistoty

- Velikosti souborů ortofota jsou odhady, nezkoušeno na skutečném exportu.
- Příkazy `export`/`exportImage` nebyly spuštěny (WebFetch neumí binární obrázek); ověřeny byly jen `identify`, `computeStatisticsHistograms` a JSON metadata.
- S-JTSK obálka bboxu je proložená z 3 bodů; nahradit přesným výpočtem v pyproj.
- Počet OSM budov s `building:levels` a přesný podíl bboxu mimo Prahu neznám.
- Zdroj a rok aktualizace rastru relativních výšek (stáří novostaveb).
- Text licence IPR (https://geoportalpraha.cz/backend/getdokument/1) jsem nepřečetl (PDF s komprimovaným textem); spoléhám na Hub API a stránku Open data (CC BY 4.0).
- ČÚZK ATOM XML je > 10 MB, skutečný klad a velikost listů DMP 1G, DMR 5G a ortofota nezjištěny.

## Zdroje (otevřené 2026-12-02)

- IPR Open data: https://www.geoportalpraha.cz/en/data-and-services/open-data a https://geoportalpraha.cz/data-a-sluzby/otevrena-data
- IPR Hub API (licence, velikosti): https://opendata.geoportalpraha.cz/api/search/v1/collections/all/items?q=budovy , `…?q=relativn%C3%AD%20v%C3%BD%C5%A1ky%20budov`, `…?q=ortofotomapa`, `…?q=zele%C5%88`
- IPR ImageServery: https://gs-pub.praha.eu/imgs/rest/services/d3m/relativni_vysky_budov/ImageServer , …/ort/letecke_snimkovani/ImageServer , …/ort/mimovegetacni_letecke_snimkovani/ImageServer
- IPR 3D model: https://geoportalpraha.cz/en/data-and-services/articles-and-projects/3d-model/3d-model-budovy-mosty , https://geoportalpraha.cz/data-a-sluzby/clanky-a-projekty/3D-model , https://geoportalpraha.cz/data-a-sluzby/clanky-a-projekty/3D-model/3D-model-dsm
- IPR mapové služby: https://geoportalpraha.cz/data-a-sluzby/mapove-sluzby
- IPR ÚAP výšky: https://geoportal.gov.cz/php/micka/record/turtle/%7B20E37C83-C2B7-496C-821C-DDE1F0068A80%7D
- ČÚZK ortofoto služba: https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer?f=pjson
- ČÚZK metadata ortofoto, DMP 1G: https://geoportal.gov.cz/php/micka/record/basic/CZ-CUZK-ORTOFOTO-R?dlang=eng , https://geoportal.gov.cz/php/micka/record/basic/CZ-CUZK-DMP1G-V?dlang=eng
- ČÚZK otevřená data: https://www.cuzk.gov.cz/Uvod/Produkty-a-sluzby/Otevrena-data/Otevrena-data-zakladni-informace.aspx
- Podmínky síťových služeb ČÚZK (z výsledků vyhledávání, nečteno přímo): https://www.cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-sitovych-sluzeb-CUZK.aspx
- Overpass API (počty OSM): https://overpass-api.de/api/interpreter
