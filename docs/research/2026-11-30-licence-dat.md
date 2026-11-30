# Licence a stažení dat pro fázi 3 (věrnější mapa)

Ověřeno: 2026-11-30, z otevřených stránek (viz Zdroje). Nic nebylo staženo. Toto není právní poradenství.

## Souhrn

| # | Zdroj dat | Smí do veřejného repa? | Licence | Atribuce | Stažení |
|---|---|---|---|---|---|
| 1 | ČÚZK Ortofoto ČR | ANO (ortofoto je otevřená data; vyjmuty jsou jen letecké měřické snímky) | CC BY 4.0, otevřená data ZÚ od 1. 7. 2023 | „ČÚZK, 2025“ | ATOM / WMTS / WMS, JPEG + JGW, 12,5 cm/px |
| 2a | ČÚZK DMR 5G | ANO | CC BY 4.0 | „ČÚZK, <rok>“ | ATOM, listy LAZ (TIN body) |
| 2b | ČÚZK DMP 1G | ANO | CC BY 4.0 | „ČÚZK, <rok>“ | ATOM, listy LAZ |
| 3a | IPR Praha 3D model budov (LOD2, CityGML) | PODMÍNĚNĚ (obecně open data IPR = CC BY; u konkrétního datasetu 3D budov licenci nepotvrzeno) | CC BY, text „data base © IPR Praha“ (obecná stránka open data) | „data base © IPR Praha“ | balíčky pro celou Prahu nebo po mapových listech; CityGML, multipatch, polygonZ |
| 3b | IPR Praha fotorealistický mesh | NEPOTVRZENO (stránka říká „otevřená data“, ale licenci neuvádí a má „všechna práva vyhrazena“) | neuvedena | neuvedena | OBJ po listech přes ArcGIS Online; velikost neznámá |
| 4 | OSM | ANO, s ODbL povinnostmi | ODbL 1.0 | „© OpenStreetMap contributors“ + odkaz na licenci | již máme |

## 1. ČÚZK ortofoto

- Odpověď: ANO. Rozlišení: licence se týká „veškerých prostorových dat s výjimkou leteckých měřických snímků a archiválií“. Ortofoto (zpracovaný ortorektifikovaný produkt) je výslovně v seznamu otevřených dat. Vyjmuté jsou surové měřické snímky a archiválie, ne ortofoto.
- Od kdy: ZÚ publikuje ortofoto ČR jako otevřená data od 1. 7. 2023.
- Licence: CC BY 4.0, bezúplatně. Metadata záznamu Ortofoto ČR: CC BY 4.0, „no charges“, bez omezení veřejného přístupu.
- Úprava a redistribuce: podmínky ČÚZK výslovně dovolují data používat, kombinovat, transformovat a šířit včetně komerčně, při splnění atribuce. Převzorkování na 2 m/px, řezání na dlaždice a uložení do veřejného gitu tedy spadá do licence. Podmínky dále požadují: šířit údaje společně s metadaty, odkázat na podmínky a popsat provedené úpravy.
- Atribuce (podle podmínek ČÚZK, rok = aktuálnost použité sady): `Zdroj: ČÚZK, 2025` (stránka předepisuje tvar „ČÚZK, [rok]“). Doporučená věta pro hru: „Ortofoto: ČÚZK, 2025, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), převzorkováno na 2 m/px a rozřezáno na dlaždice.“ Rok ověřit podle konkrétní stažené sady (metadata uvádí pokrytí 2024–2025).
- Parametry: JPEG 8 bit, ZIP, world files (JGW) pro S-JTSK, ETRS89-TM33N a TM34N; 12,5 cm/px; distribuční jednotka 2,5 × 2 km (klad SM 5). Velikost jednoho listu neověřena.
- Postup stažení:
  1. ATOM: https://atom.cuzk.gov.cz/ORTOFOTO/ORTOFOTO.xml
  2. nebo výběr na mapě: https://ags.cuzk.gov.cz/geoprohlizec/?atom=ortofoto (hotové soubory) či export oblasti `?export=Ortofoto`
  3. alternativně WMTS/WMS (https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer/WMTS). Pro nasazení hry stačí jednorázové stažení listů a převzorkování offline; za provozu hra WMS/WMTS volat nemusí.
- Poznámka: v e-mailové konferenci talk-cz z 2025 padla pochybnost o licenci WMS služby. Oficiální metadata ale pro datovou sadu uvádějí CC BY 4.0. Pro hru doporučeno bulk stažení přes ATOM (licence jednoznačná), ne WMS.

## 2. ČÚZK DMP 1G a DMR 5G

- Odpověď: ANO u obou.
- Licence: v metadatech obou záznamů CC BY 4.0, bez poplatků, bez omezení přístupu. Poznámka: obecná stránka „Otevřená data – základní informace“ DMR 5G ani DMP 1G jmenovitě neuvádí; licence je tedy doložena metadaty záznamů, ne seznamem na této stránce.
- Atribuce: stejná jako výše, „ČÚZK, <rok>“. Metadata: DMR 5G revize 1. 6. 2026, zdrojová data ze skenování 2009–2013 (dokončeno 30. 6. 2016); DMP 1G zdroj 2009–2013, revize 10. 6. 2023.
- Formát: TIN (body X, Y, H); ATOM položky označeny „LAZ“ v S-JTSK a ETRS89/TMzn. Velikost listu a přesné parametry kladu listů z metadat nezjištěny (neověřeno).
- Postup stažení:
  - DMR 5G: https://atom.cuzk.gov.cz/DMR5G-SJTSK/DMR5G-SJTSK.xml, mapa https://ags.cuzk.gov.cz/geoprohlizec/?atom=dmr5g, export `?export=DMR5G`
  - DMP 1G: https://atom.cuzk.gov.cz/DMP1G-SJTSK/DMP1G-SJTSK.xml, mapa https://ags.cuzk.gov.cz/geoprohlizec/?atom=dmp1g, export `?export=DMP1G`
  - Pro Prahu 12: vybrat listy v mapě geoprohlížeče nad oblastí, stáhnout, offline rasterizovat do mřížky (zpracování mimo repo).

## 3. IPR Praha

### 3a. 3D model budov a mostů (LOD2, CityGML)
- Stránka produktu (https://geoportalpraha.cz/en/data-and-services/articles-and-projects/3D-model/3d-model-budovy-mosty): model všech budov a mostů z leteckých snímků, přesnost alespoň 0,5 m, vznik 2001–2008, kvalita dat aktualizována 2020. Licenci, formát ani velikost neuvádí. Kontakt: Ondřej Míček (IPR).
- Stránka Open data IPR (https://www.geoportalpraha.cz/en/data-and-services/open-data): otevřená data lze používat bez omezení, i komerčně, pod CC BY s textem „data base © IPR Praha“. 3D data jsou ke stažení jako balíčky pro celou Prahu nebo po mapových listech, formáty multipatch, CityGML, polygonZ. Rastry S-JTSK v TIFF/JPEG.
- Závěr: PODMÍNĚNĚ. Obecná licence CC BY platí pro otevřená data IPR a 3D budovy jsou mezi nabízenými 3D daty, ale konkrétní datovou sadu „3D model budov“ v seznamu open data jsem neotevřel, takže licenci u datasetu a verzi (LOD2, CityGML 3.0 z prezentace IPR 11/2025) označuji za NEOVĚŘENO na úrovni datasetu. Před použitím ověřit u datasetu v katalogu a případně u kontaktu.
- Velikost: neověřeno. Pro hru je LOD2 pro Prahu 12 vhodné řezat offline a převést do kompaktního formátu.
- Pravidla od 22. 1. 2024: Rada hl. m. Prahy schválila nová pravidla poskytování geografických dat (zjednodušení podmínek open data). Text pravidel jsem nenačetl (neověřeno).

### 3b. Fotorealistický 3D mesh Prahy
- Zdroj: https://geoportalpraha.cz/data-a-sluzby/clanky-a-projekty/3D-model/3D-mesh (zpráva z 24. 4. 2024 o jeho vzniku ze šikmých leteckých snímků).
- Stránka uvádí „Data jsou dostupná jako otevřená data rozdělená podle specifického kladu listů ve formátu OBJ“, stahování přes ArcGIS Online (iprpraha.maps.arcgis.com).
- Licence: na stránce neuvedena, atribuce neuvedena, patička má „všechna práva vyhrazena“. Veřejné vložení do gitu proto NELZE považovat za potvrzené. Označeno jako nevhodné, dokud IPR licenci písemně nepotvrdí (např. CC BY). Velikost: neuvedena, OBJ mesh celé Prahy bude řádově v GB; pro statický hosting s limitem 50 MB na soubor je nepraktický i při povolení.

## 4. OpenStreetMap (ODbL 1.0)

- Atribuce: musí zaznamenat zdroj a jasně říct, že data jsou pod ODbL. Přijatelný text: `© OpenStreetMap contributors`, s odkazem na https://www.openstreetmap.org/copyright (Attribution Guidelines OSMF; u tištěných/neinteraktivních užití se URL vypisuje celé). Pro hru: v menu „O hře / Zdroje“ a viditelně na úvodní obrazovce či v HUD: „Mapová data © OpenStreetMap contributors, ODbL (openstreetmap.org/copyright)“.
- Je `map.json` odvozená databáze? Pravděpodobně ANO. ODbL definuje Derivative Database jako databázi založenou na původní, včetně extrakce podstatné části obsahu do nové databáze. `map.json` je extrakce a úprava budov, cest, vody, lesa a polí z OSM pro celé území 8 × 8 km (stovky až tisíce prvků, systematicky). To je „podstatné“ (guideline: pod 100 prvků a jednorázově je nepodstatné, území do 1000 obyvatel; Praha 12 má řádově desítky tisíc obyvatel, takže se výjimka nevztahuje).
- Důsledky:
  - 4.4 Share-alike: veřejně užívaná odvozená databáze musí být pod ODbL (nebo kompatibilní). Hra je veřejná, takže `map.json` by měl být nabízen pod ODbL.
  - 4.6: musí být veřejně dostupná strojově čitelná kopie odvozené databáze (nebo souboru změn), zdarma. `map.json` v repu na GitHub Pages to splňuje, pokud je odkázán a označen licencí.
  - 4.2: u distribuce přiložit licenci nebo její URI a zachovat upozornění.
  - Kód hry (index.html) tím ODbL nepodléhá: hra jako program je ke „kolektivní databázi“ / Produced Work blíže a OSMF guideline říká, že Produced Work (např. obraz, vykreslený svět) nevytváří odvozenou databázi sám o sobě, ale u veřejného Produced Work se uvádí atribuce a licence (4.3). Důležité: výsledek smíchání dat s jinou licencí (CC BY ČÚZK, IPR) v jedné databázi je právně složitější, proto doporučeno držet OSM data (`map.json`) oddělená od výškopisu a ortofota, tedy jako samostatné soubory se svou licencí.
- Doporučení: přidat do repa `LICENSE-DATA.md` (nebo README sekci) s ODbL pro `map.json`, odkazy na zdroj a seznam úprav, a v herních „Zdrojích“ uvést atribuci. Viz nejistoty.

## Doporučená atribuce ve hře (sloučená)

```
Mapová data © OpenStreetMap contributors (ODbL, openstreetmap.org/copyright).
Výškopis a ortofoto: ČÚZK, 2025 (CC BY 4.0), upraveno (převzorkováno, rozřezáno).
[Pokud se použije] Budovy: data base © IPR Praha (CC BY).
```

## Nejistoty a neověřené

- Přesná licence konkrétního datasetu „3D model budov“ a „3D mesh“ u IPR; text nových pravidel IPR z 22. 1. 2024.
- Velikosti listů ortofota, DMR 5G, DMP 1G, IPR CityGML a OBJ; skutečný klad listů pro Prahu 12.
- Skutečný ATOM formát DMR 5G (metadata říkají LAZ/TIN; ověřit při prvním stažení).
- Rok v atribuci ČÚZK musí odpovídat stažené sadě.
- ODbL: výklad „podstatné části“ a hranice mezi odvozenou databází a Produced Work u her je právně sporný (stránka OSMF Produced Work hry nezmiňuje). Doporučeno konzervativně považovat `map.json` za odvozenou databázi a vydat pod ODbL. Není to právní poradenství.
- Rozhodnutí o omezení WMS (talk-cz 2025) nebylo oficiálně vyvráceno ani potvrzeno; použít ATOM.

## Zdroje (otevřené stránky)

- ČÚZK Otevřená data (aktualizace 8. 4. 2025): https://www.cuzk.gov.cz/Uvod/Produkty-a-sluzby/Otevrena-data/Otevrena-data-zakladni-informace.aspx
- ČÚZK Podmínky poskytování prostorových dat (30. 6. 2023): https://cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx
- Metadata Ortofoto ČR: https://geoportal.gov.cz/php/micka/record/basic/CZ-CUZK-ORTOFOTO-R?dlang=eng
- Metadata DMR 5G: https://geoportal.gov.cz/php/micka/record/basic/CZ-CUZK-DMR5G-V?dlang=eng
- Metadata DMP 1G: https://geoportal.gov.cz/php/micka/record/basic/CZ-CUZK-DMP1G-V?dlang=eng
- IPR 3D model budov a mostů: https://geoportalpraha.cz/en/data-and-services/articles-and-projects/3D-model/3d-model-budovy-mosty
- IPR Open data: https://www.geoportalpraha.cz/en/data-and-services/open-data
- IPR 3D mesh: https://geoportalpraha.cz/data-a-sluzby/clanky-a-projekty/3D-model/3D-mesh
- IPR novinky: https://geoportalpraha.cz/en/newsreel
- OSMF Attribution Guidelines: https://osmfoundation.org/wiki/Licence/Attribution_Guidelines
- OSMF Substantial Guideline: https://osmfoundation.org/wiki/Licence/Community_Guidelines/Substantial_-_Guideline
- OSMF Produced Work Guideline: https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline
- ODbL 1.0: https://opendatacommons.org/licenses/odbl/1-0/
- OSM copyright: https://www.openstreetmap.org/copyright
