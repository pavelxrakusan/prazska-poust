# Fáze 2, grafika: rešerše (2026-12-01)

Rámec: Three.js 0.187.0 (r187, vydáno 2026-10-30), statický hosting z gitu (GitHub Pages), assety v desítkách MB, soubor < 50 MB, musí běžet na mobilu. Stav bbety, ze kterého vycházím: `samples:4` HalfFloat render target v EffectComposeru, stínová mapa `PCFShadowMap` 2048 (1024 na dotyku), ortho stínová kamera sleduje střed pohledu (`S = min(1400, dist*1.35+60)`), CSP už má `worker-src 'self' blob:`.

Označení: **[ověřeno]** = přečteno z primárního zdroje (API, zdrojový kód, README). **[odhad]** = moje úvaha, nezměřeno.

## Souhrn doporučení (podle přínosu / náročnosti)

1. **Textury: 5–6 sad Poly Haven (CC0) v 1K, kódované do KTX2 (ETC1S pro barvu, UASTC pro normály), v texture array.** Odhad celkem 3–5 MB při 1K, ~1–1,5 MB při 512. Největší vizuální skok za málo peněz.
2. **Falešné AO do terénu a budov zadarmo** (ztmavení podle vzdálenosti od půdorysů budov z OSM, předpočítané do masky). Pro pohled shora dává většinu efektu AO bez ceny za snímek.
3. **Stíny: zůstat u jedné stínové mapy sledující kameru**, přidat texel snapping a ladění. CSM nenasazovat.
4. **Systém kvality 3 úrovně + dynamické škálování rozlišení** (pixelRatio) jako první páka. Detekce: heuristika při startu + měření FPS v prvních sekundách + ruční přepsání v nastavení.
5. **Skutečné SSAO jen na „vysoké“: `GTAOPass` v poloviční velikosti**. N8AO jen jako záloha (kolize s MSAA). SAOPass ne.
6. **KTX2 loader a transcoder do `vendor/`**, přidat `'wasm-unsafe-eval'` do CSP (ověřit testem).

## 1. Textury terénu (CC0)

Licence: Poly Haven „all licensed as CC0“, bez nutnosti uvádět autora ([licence](https://polyhaven.com/license)). ambientCG „CC0 1.0 Universal“, i pro hry ([licence](https://docs.ambientcg.com/license/)). Obojí vhodné. Velikosti Poly Haven jsou z `api.polyhaven.com/files/<id>` (JPG 1K, bajty, ověřeno 2026-12-01). Poly Haven nabízí 1k, 2k, 4k, 8k (někde 16k), **512 neexistuje**, 512 se dělá zmenšením u nás. ambientCG v API také nenabízí 512 a jeho zip s 1K má 5–10 MB (obsahuje všechny mapy včetně displacement), takže pro nás je Poly Haven praktičtější (soubory jdou stáhnout po mapách, `arm` = AO+roughness+metal v jednom).

Doporučená sada (zdrojové JPG 1K, [diff / normal GL / arm] v kB):

| Použití | Sada | Odkaz | Diff | Nor | ARM |
|---|---|---|---|---|---|
| písek / poušť | `sand_01` | https://polyhaven.com/a/sand_01 | 485 | 878 | 131 |
| suchá tráva | `grass_ground` (Dry & Sparse Grass) | https://polyhaven.com/a/grass_ground | 877 | 1311 | 896 |
| pole / hlína (orba) | `dry_mud_field_001` (Compacted Soil) | https://polyhaven.com/a/dry_mud_field_001 | 340 | 588 | 214 |
| asfalt | `asphalt_02` (Cracked Asphalt) | https://polyhaven.com/a/asphalt_02 | 732 | 1240 | 297 |
| beton | `concrete_floor_worn_001` | https://polyhaven.com/a/concrete_floor_worn_001 | 119 | 111 | 153 |
| štěrk | `gravelly_sand` (Sandy Gravel) | https://polyhaven.com/a/gravelly_sand | 1063 | 1388 | 826 |

Alternativy: beton `concrete_floor_02` (776 / 193 / 146 kB), štěrk `gravel_concrete_03` (859 / 790 / 385 kB), asfalt z ambientCG `Asphalt033` (zip 9,7 MB), `Road012A` (8,3 MB); ambientCG štěrk `Gravel043` (10,4 MB zip), hlína `Ground081` (5,7 MB zip). Jednotlivé mapy ambientCG jsem neměřil (jen zip).

Součet zdrojových JPG (diff + normal, 6 sad) je ~9,1 MB. Po překódování do KTX2 **[odhad]**: 1K asi 3–5 MB (barva ETC1S ~0,1–0,3 MB, normál UASTC+zstd ~0,5–0,9 MB nebo ETC1S dvou kanálů ~0,2 MB), 512 asi 1–1,5 MB. Cíl 8 MB je splnitelný i s rezervou. Skutečná čísla ukáže až zkušební kódování (viz rizika). Roughness: buď zapéct do alfy normálu (normal.xy + roughness + AO), nebo vynechat a mít roughness konstantní podle vrstvy (terén je matný, ušetří se celá mapa).

Barevné ladění: tyto textury jsou fotografické a pro „poušť v Praze“ bude potřeba je sladit (odstín, saturace) v shaderu podle vrstvy, ne přeexportovat.

### Jak míchat
- **Splatting podle masek.** Masky z OSM už existují (pole, les, voda, cesty, zástavba). Pro 6 vrstev stačí 2 RGBA masky v nízkém rozlišení (třeba 1 px / 4 m, tj. 1000 × 1000 pro 4 km), lineárně filtrované, a v shaderu je zjemnit šumem a výškou (height-blend), aby hrany nebyly rozmazané.
- **Texture array místo 12 samplerů.** WebGL2 má min. 16 fragment samplerů, a v bete už je stínová mapa, masky atd. Jedno pole pro barvy a jedno pro normály = 2 samplery bez ohledu na počet vrstev. `KTX2Loader` v r187 umí `CompressedArrayTexture` jen při transkódování z Basis (ETC1S/UASTC) a `layerCount > 1` **[ověřeno ze zdroje loaderu]**. Raw KTX2 cesta pole nevytvoří. Alternativa bez pole: atlas (špatný s mipmapami a opakováním, nedoporučuji) nebo `DataArrayTexture` z WebP dekódovaného přes canvas (funguje, ale dočasně 4 MB RGBA na vrstvu).
- **Bez viditelného opakování.** Dvě osvědčené techniky: (a) Íñigo Quílez, „Texture Repetition“, varianty 4 fetche (offset + zrcadlení po dlaždicích) nebo „index-based“ 2 fetche ([článek](https://iquilezles.org/articles/texturerepetition/), licence kódu neuvedena, takže psát vlastní implementaci podle popisu); (b) hex-tiling Mikkelsen 2022 (JCGT, 3 fetche na mapu, [demo](https://github.com/mmikk/hextile-demo), licence MIT je nepřímo doložená portem, ověřit LICENSE v repu před převzetím kódu). Na mobilu: jen lacinější varianta (2 fetche) a jen na barvě, nebo vůbec ne a rozbíjet opakování nízkofrekvenčním šumem (barevná variace podle světových souřadnic), což je zadarmo. Hex-tiling jen na „vysoké“.
- **Triplanar jen na svazích.** Terén z DMR 5G je převážně mírný, protažení textur dělá jen strmé řezy (lomy, náspy). Nepoužívat triplanar plošně (3 fetche × vrstvy). Lepší je biplanar jen tam, kde `normal.y < ~0,75`, s dynamickou větví, nebo u strmých svahů prostě vrstva skály/hlíny s jednou projekcí.
- **Šetřit fetche.** Ve shaderu přeskočit vrstvy s vahou < ~0,02 (u spojitých masek většina pixelů má 1–2 aktivní vrstvy).

## 2. KTX2 / Basis v r187

**Soubory pro vendor** (z `three@0.187.0`, velikosti [ověřeno] přes GitHub API pro tag r187):
- `examples/jsm/libs/basis/basis_transcoder.wasm` 527 333 B, `basis_transcoder.js` 57 529 B (Basis Universal, Binomial, Apache-2.0)
- `examples/jsm/loaders/KTX2Loader.js` (velikost neměřena) + `utils/WorkerPool.js`
- `examples/jsm/libs/ktx-parse.module.js` 19 932 B, `libs/zstddec.module.js` 39 754 B
- dohromady asi 0,65 MB, načítá se až při prvním KTX2.

**Nesmí z CDN**: loader bere cestu z `setTranscoderPath('vendor/three-0.187.0/libs/basis/')` (bez ní by použil `import.meta.url`, tedy také vendor). Loader skládá JS transcoderu a worker kód do `Blob` a vytváří `new Worker(blobURL)`, wasm posílá do workeru jako ArrayBuffer **[ověřeno]**. Důsledky pro CSP:
- `worker-src 'self' blob:` už je v bete [ověřeno v `beta/index.html`], hotovo.
- Pravděpodobně přibude **`'wasm-unsafe-eval'` v `script-src`** (instance WebAssembly ve workeru). V loaderu o CSP nic není, je to moje odvození, **ověřit testem v Chromiu** (a ideálně i v Safari/Firefoxu). Nic z toho není `unsafe-eval`, takže pravidlo „bez unsafe-eval“ zůstává.
- Pozor, `tests/smoke.py` musí transcoder umět načíst (route přes Playwright).

**Integrita.** SRI se na `import`/`fetch` z JS neaplikuje, a soubory jsou stejného původu jako stránka, takže runtime SRI chrání málo. Skutečné riziko je supply chain při vendorování. Proto:
1. Do `vendor/three-0.187.0/MANIFEST.json` přidat SHA-256 všech nových souborů (stejný mechanismus jako dnes) a `npm_integrity` tarballu (už tam je) použít k ověření při vendorování: rozbalit `three-0.187.0.tgz`, ověřit sha512 proti `registry.npmjs.org`, teprve pak kopírovat.
2. Test (např. rozšíření `tests/`) počítá hashe a porovnává s MANIFEST.
3. Volitelně v runtime: před `KTX2Loader` stáhnout `.wasm`, spočítat `crypto.subtle.digest('SHA-256')` (GitHub Pages je HTTPS) a porovnat s konstantou. Loader si ale transcoder stahuje sám (FileLoader), takže to znamená podtřídu nebo předběžný fetch do HTTP cache. Za cenu nepřidává mnoho, nedoporučuji jako první krok.
4. `<link rel="modulepreload" integrity>` pro moduly je možné, podpora v importmap integrity je mi nejistá, neověřeno.

**Kódování** (nástroje, nic neinstalováno): `basisu` z [BinomialLLC/basis_universal](https://github.com/BinomialLLC/basis_universal) (Apache-2.0): `basisu -mipmap -quality 75 x.png` (ETC1S, KTX2 s mipmapami) a `basisu -uastc -uastc_rdo_l 1.0 -mipmap x.png` (UASTC) **[ověřeno z README]**. Alternativa [KhronosGroup/KTX-Software](https://github.com/KhronosGroup/KTX-Software) (`toktx`; GitHub vede licenci jako „Other“, jde o směs Apache-2.0 a dalších, ověřit; poslední push 2026-11-17). Pro pole vrstev musí nástroj umět `-tex_array` nebo ekvivalent, nepotvrzeno, ověřit. Do Dockeru by to chtělo novou službu `pp-…` s `profiles` a `--rm` (schvaluje Pavel). Normal mapy: kódovat jako lineární (ne sRGB) a v shaderu rekonstruovat Z.

**Loader nevyžaduje mipmapy v souboru, ale nic negeneruje**: bez mipmap v KTX2 je `LinearFilter`, což u terénu z dálky blýská. Mipmapy do souboru (`-mipmap`) jsou nutné **[ověřeno]**.

**Formát na zařízení** (priorita loaderu): ETC1S → ETC2, ETC1, BC7, BC1/3, PVRTC, RGBA32; UASTC → ASTC, BC7, ETC2, … **[ověřeno]**. Na Linuxu (ne Android) loader vypíná ASTC/ETC, pokud je i S3TC, kvůli softwarové emulaci v Mese.

**KTX2 vs WebP + mipmapy, pro mobil:**
| | KTX2 (ETC1S/UASTC) | WebP + mipmapy |
|---|---|---|
| VRAM | zůstává komprimované, 4–8 bpp, 1K s mipmapami ~0,7–1,3 MB | RGBA8, 1K s mipmapami ~5,3 MB |
| 12 map 1K | ~10–16 MB VRAM **[odhad]** | ~64 MB VRAM **[odhad]** |
| Velikost v gitu | podobná nebo menší | podobná |
| Dekódování | worker, wasm | prohlížeč, async, ale poté nahrání RGBA |
| Složitost | transcoder, CSP, nástroj pro kódování | žádná, `generateMipmaps` na GPU |
| Kvalita | ETC1S má artefakty u jemných vzorů, UASTC je lepší a větší | lepší na barvě při stejné velikosti |

Závěr: **pro mobil KTX2** (VRAM a šířka pásma jsou tam úzké hrdlo, ne velikost souboru). WebP držet jako záložní cestu, pokud transcoder selže. Neměřeno na zařízení, ověřit.

## 3. Ambient occlusion v r187

| | GTAOPass | SAOPass | N8AO |
|---|---|---|---|
| Zdroj | `three/addons`, MIT (jako three.js) | `three/addons`, MIT | [N8python/n8ao](https://github.com/N8python/n8ao), **CC0-1.0**, v1.9.4, poslední push 2026-11-15, 528 hvězd |
| Velikost | `GTAOPass.js` 19,9 kB + GTAOShader, PoissonDenoiseShader, SimplexNoise (velikosti neměřeny) | `SAOPass.js` 13,1 kB + shadery | `dist/N8AO.js` 195 kB (nezmenšený, `.min.js` neměřen) |
| Kvalita | nejlepší z three addonů, denoise | starší, horší | velmi dobrá, režimy Performance až Ultra, `halfRes` |
| Render scény navíc | **ano**, celá scéna s `MeshNormalMaterial`/normal override do HalfFloat targetu | ano | ano (vlastní depth), nahrazuje RenderPass |
| MSAA | G-buffer bez MSAA, výstup se násobí do `readBuffer` | totéž | **README: hardware MSAA s AO nefunguje, doporučuje SMAA** |

**Důsledek pro nás, hlavní riziko:** GTAOPass i SAOPass vykreslí celou scénu znovu s override materiálem. Dnešní scéna má 137 draw callů a ~5,2 M trojúhelníků na snímek (baseline v CLAUDE.md), takže geometrická cena se zhruba zdvojnásobí. Override materiál navíc **ignoruje naše `onBeforeCompile`** (mlha války `fogPatch`, vítr atd.), takže AO se může počítat nad jinou geometrií než se kreslí. Instancované meshe fungují, vlastní vertex úpravy ne. Řešením je externí G-buffer: v r187 konstruktor bere `parameters.depthTexture`/`normalTexture` a pak scénu nerenderuje **[ověřeno]**, ale kombinovaná depth+normal textura byla v r187 odstraněna a z multisamplovaného depth se nedá číst, takže by bylo nutné renderovat depth/normal vlastním průchodem stejně. Žádné zlevnění.

**Pozn. r187 [ověřeno z release notes]:** opravena falešná okluze na vzdálených šikmých plochách a směr pohledu pro ortografické kamery. Naše kamera je perspektivní s `near=1, far=14000`, což je pro rekonstrukci hloubky nevýhodné (přesnost). Pro AO zvýšit `near` (např. 5–10) a omezit `distanceFallOff`.

**Řetěz a MSAA:** `RenderPass → GTAOPass → UnrealBloom → grading → OutputPass`. AO musí být před bloomem a před tone mappingem (v OutputPass), tedy v lineárním HDR, což dnešní pořadí splňuje. `EffectComposer` s `samples:4` funguje, AO pass čte rozlišený `readBuffer`. Hrany AO (bez MSAA) se mírně rozcházejí s hranami barvy, při RTS vzdálenosti nezásadní. GTAOPass nemá volbu škálování, ale konstruktor bere `width/height`, takže poloviční rozlišení = předat poloviční velikost a v `setSize` ji udržet. Denoise (Poisson) při polovičním rozlišení rozmaže jemné detaily, dobré pro naši estetiku.

**Cena na mobilu:** neměřeno, v Dockeru nezměřitelné. Odhad: extra geometrický průchod + 2 průchody AO/denoise v půl rozlišení, na mobilu nezanedbatelné. **AO na nízké a střední neaktivovat.**

**Nastavení pro RTS pohled shora [odhad, ladit v prohlížeči]:** malý poloměr ve světových jednotkách (~1–3 m, budovy a jednotky, ne velké scény), `blendIntensity` 0,5–0,7, `distanceFallOff` do ~ 150–300 m (daleký terén nepotřebuje), `thickness` malé, `samples` 8–16, `pdSamples` 8, `screenSpaceRadius` false. Vypínat podle vzdálenosti kamery (při velkém oddálení AO nic nepřidá).

**Jen pro „vysokou“?** Ano, jde to: `pass.enabled = false` pro přeskočení celého průchodu (včetně renderu G-bufferu). Pass vytvořit líně až při přepnutí na vysokou, ať se nealokují targety.

**Doporučení:** 1) Nejdřív „zdarma“ AO: tmavnutí u paty budov a pod stromy z masky (předpočítané), vertex-color AO v mergovaných budovách. 2) GTAOPass v půl rozlišení jen na vysoké, za přepínačem. 3) N8AO nasadit jen když GTAO neobstojí, protože nahrazuje RenderPass, nesnáší MSAA (nutný SMAAPass, 50 kB v addonech) a přidá závislost CC0 s 195 kB bundlem (jestli je ES modul, nepotvrzeno). 4) SAOPass ne.

## 4. Stíny

Stav bety: jedna ortho stínová kamera sleduje střed pohledu, rozsah `S = min(1400, dist*1.35+60)`, mapa 2048, `PCFShadowMap`, stíny vypnuté nad `dist ≥ 1300`.

- **CSM addon** ([CSM.js](https://github.com/mrdoob/three.js/blob/r187/examples/jsm/csm/CSM.js), MIT, 13,9 kB + CSMFrustum 5,3 kB + CSMShader 13,4 kB): **[ověřeno ze zdroje]** vytvoří jedno `DirectionalLight` na kaskádu (výchozí 3), globálně přepíše `ShaderChunk` (`lights_fragment_begin`, `lights_pars_begin`) a každý materiál se musí zaregistrovat přes `setupMaterial()` (používá `onBeforeCompile`). Pro nás: ×3 stínové průchody nad 137 draw cally, konflikt s našimi 8 patchi `onBeforeCompile` a `fogPatch`, a hlídání všech materiálů. Při perspektivní kameře s úhlem pohledu shora (RTS) je rozsah viditelné země úzký a dobře se vejde do jedné mapy. **Nedoporučuji.**
- **Doporučení: zůstat u jedné mapy a doladit.**
  1. Snapping středu stínové kamery na mřížku texelů ve světlovém prostoru (odstraní blikání hran při posunu a zoomu). Z toho plyne i kvantování `S` (kroky, ne spojitě), jinak se při zoomu mapa „plazí“.
  2. Rozsah odvodit z průsečíku frustumu kamery se zemí, ne jen z `dist`. Současný vzorec je dobrý začátek.
  3. `shadow.normalBias` a `bias` ladit s ohledem na změny r182+ v shadow shaderech (v r182 byl WebGLRenderer přepsán, `PCFSoftShadowMap` je deprecated, `PCFShadowMap` je teď měkký, [diskuse o pixelaci po r182](https://discourse.threejs.org/t/shadow-pixelation-issue-in-three-js-0-182-0/88746), z druhé ruky). Beta už `PCFShadowMap` používá. V r187 je navíc oprava PCF radiusu pro nečtvercové mapy.
  4. Velikost: 1024 nízká (nebo stíny jen pod `dist<600`), 2048 střední, 4096 jen vysoká na desktopu s `maxTextureSize ≥ 8192` (4096² depth ~ 64 MB v 32bit, ověřit).
  5. Na nízké nahradit stíny jednotek „blob“ stíny (průhledný kruh pod jednotkou), stíny budov nechat nebo předpočítat do masky terénu.
- 2 kaskády (blízká + daleká) zvážit až na vysoké a jen vlastní implementací bez ShaderChunk patche, pokud blízký zoom ukáže nedostatek. Dnes není důvod.

## 5. Systém kvality

Dnes: `LOWQ = TOUCH` (hrubé, podle `pointer: coarse`) řídí pixelRatio (≤1,5 vs 1,75) a velikost stínové mapy.

**Co přepínat:**

| | Nízká | Střední | Vysoká |
|---|---|---|---|
| pixelRatio | ≤ 1,0–1,25 | ≤ 1,5 | ≤ 2 |
| MSAA (`samples`) | 0 (bez composeru nebo FXAA) | 4 (nebo 2) | 4 |
| Postprocessing | vůbec ne (`renderer.toneMapping`, bez composeru) | bloom půl rozlišení + OutputPass | + GTAO půl rozlišení |
| Stíny | 1024, jen blízko, blob stíny | 2048 | 2048–4096 |
| Textury terénu | 512 KTX2, jen barva (bez normal map), šumová variace místo hex-tilingu | 1K, barva + normál | 1K, hex-tiling |
| Částice, trávy, stromy | nižší počty (násobič) | střední | plné |
| Vzdálenost mlhy / kreslení | kratší | střední | plná |

**Detekce slabého zařízení (vrstvit, žádná sama nestačí):**
1. Dotyk (`pointer: coarse`) = výchozí „střední“ (ne rovnou nízká), moderní telefony zvládnou víc než staré notebooky.
2. `renderer.capabilities`: `maxTextureSize`, `maxTextures`, `precision`, `isWebGL2`. Pod `maxTextureSize < 8192` vynechat 4096 stíny. Užitečné jen k vyloučení, ne k hodnocení výkonu.
3. GPU řetězec přes `WEBGL_debug_renderer_info`: v Safari a Firefoxu je maskovaný nebo zobecněný, tedy jen pomocný signál (třeba „SwiftShader“, „llvmpipe“, „Mali-4xx“ = nízká).
4. `navigator.hardwareConcurrency`, `navigator.deviceMemory` (jen Chromium, zaokrouhlené). Jako slabý signál.
5. **Měření FPS** (rozhodující): po načtení mapy zahodit prvních ~30 snímků (kompilace shaderů, nahrávání textur), pak měřit medián času snímku ~60–120 snímků při typickém pohledu. Nad ~28 ms (méně než ~36 FPS) snížit o stupeň a měřit znovu, max. 2 kroky. **Nejdřív snižovat pixelRatio** (nejlevnější a nejméně viditelná páka), až potom vypínat efekty. Automaticky nikdy nezvyšovat (kmitání), jen doporučit v nastavení.
6. Výsledek uložit do `localStorage` (např. `pp_q`) a **vždy dát ruční volbu** Auto / Nízká / Střední / Vysoká do nastavení. Reset při změně GPU řetězce nebo verze.
7. Průběžně: dynamické škálování rozlišení (pixelRatio ±0,25 podle klouzavého průměru, hystereze), aby se nezasekla špatná počáteční volba.

Smoke test běží softwarově v Dockeru a FPS nezměří. Konfigurace úrovní musí jít vynutit přes `#boot` / parametr, ať je jde testovat deterministicky (počty draw callů a trojúhelníků na úroveň v `perf_baseline.json`).

## Rizika a nejistoty

- **Velikosti po KTX2 kódování jsou odhady.** Změřit zkušebním kódováním jedné sady (ETC1S vs UASTC) a ověřit, jestli ETC1S nepoškodí normály a jemné vzory (štěrk).
- **`'wasm-unsafe-eval'` v CSP** je moje odvození, ne doložené. Ověřit v Chromiu, Safari i Firefoxu na GitHub Pages (blob worker + wasm).
- **Texture array přes KTX2** vyžaduje, aby kódovací nástroj uměl pole (nepotvrzeno), jinak plán B: oddělené `CompressedTexture` pro 4 vrstvy (limit samplerů) nebo `DataArrayTexture` z WebP.
- **GTAO přes override materiál** může nesouhlasit s naší `onBeforeCompile` geometrií (mlha války, instance). Zjistit na prototypu. Cena na mobilu neznámá a v Dockeru neměřitelná, rozhodne se v Pavlově prohlížeči (`#bench`).
- **N8AO**: nepotvrdil jsem, jestli `dist/N8AO.js` je čistý ES modul s `import 'three'` a zda je potřeba balík `postprocessing` (README mluví o závislosti, ale zřejmě jen pro `N8AOPostPass`). Velikost `.min.js` neznámá.
- **Licence kódu technik opakování**: IQ článek bez uvedené licence, Mikkelsen jen nepřímo MIT. Psát vlastní implementaci z popisu, nebo ověřit LICENSE.
- **Poly Haven / ambientCG**: datum poslední aktivity jsem neověřoval (API odpovídá, katalog je živý). Licence CC0 platí k datu čtení 2026-12-01, u každé stažené sady uložit do repa odkaz na stránku assetu.
- **Rozdíly po r182 v PCF stínech** (pixelace) z diskusí z druhé ruky, neověřeno proti oficiálnímu migračnímu průvodci.
- Ortofoto, LOD2 budovy IPR a Mixamo modely nebyly součástí zadání a nejsou zde zkoumány.

## Zdroje
- https://polyhaven.com/license, https://api.polyhaven.com/files/sand_01 (a ostatní id)
- https://docs.ambientcg.com/license/, https://ambientcg.com/api/v2/full_json
- https://github.com/mrdoob/three.js/tree/r187/examples/jsm (GTAOPass, SAOPass, CSM, KTX2Loader, libs/basis), release r187
- https://github.com/N8python/n8ao (CC0-1.0, v1.9.4)
- https://github.com/BinomialLLC/basis_universal (Apache-2.0), https://github.com/KhronosGroup/KTX-Software
- https://iquilezles.org/articles/texturerepetition/, https://github.com/mmikk/hextile-demo, https://jcgt.org/published/0011/03/05/paper.pdf
