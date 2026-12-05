# Pražská poušť – bitva o jižní Prahu

Realtime strategie (ve stylu Dune 2 / C&C / Dawn of War) v prohlížeči. Odehrává se v Praze 12 a okolí v měřítku 1 : 1: skutečné budovy a ulice z OpenStreetMap a výškopis z DMR 5G (ČÚZK). Autor: Pavel X. Rakušan, © 2026, https://www.airepublic.cz/ (ve hře v menu a na úvodní obrazovce, v obou verzích).

- Hra: https://pavelxrakusan.github.io/prazska-poust/ (GitHub Pages z větve `main`, kořen repozitáře)
- Repozitář: https://github.com/pavelxrakusan/prazska-poust
- Komunikace s autorem a texty ve hře: **česky**.

## Struktura

| Soubor | Co to je |
|---|---|
| `index.html` | Celá hra: HTML, CSS a jeden velký `<script>` (~6 000 řádků). Three.js **r128** z CDN (cdnjs, globální `THREE`). |
| `beta/index.html` | Beta na Three.js **r187** (ES moduly, importmap na `../vendor/three-0.187.0/`, postprocessing z addonů). Hra: …/prazska-poust/beta/. Sdílí localStorage s ostrou verzí, formát uložení se nesmí lišit. |
| `vendor/three-0.187.0/` | Three.js 0.187.0 z npm (ověřené sha512, `MANIFEST.json`), stahuje `tools/vendor_three.py`, hlídá `tests/test_vendor.py` (součást `all.py`; porovnává sha256 s `MANIFEST.json`, vazbu na npm sha512 ověřuje jen `vendor_three.py` při stažení, takže vendor a manifest se ručně neupravují). Limit 2,5 MB. |
| `assets/textures/` | Textury terénu pro betu (Poly Haven, CC0, 512 px, `MANIFEST.json` se zdrojem a sha256, licence v `assets/LICENSES.md`). Jednorázově stáhl `tools/fetch_textures.py`, hlídá `tests/test_assets.py`. Beta je načítá asynchronně (`window.__terTex`), bez nich zůstane procedurální vzhled. Rozpočet assetů fáze 2: do 8 MB. |
| `assets/models/` | Low-poly modely jednotek pro betu (GLB, `MANIFEST.json` s licencí, autorem, sha256, trojúhelníky, uzly a materiály). Stáhl `tools/fetch_models.py`, hlídá `tests/test_assets.py`. Beta je načítá asynchronně (`UNITGLB`, `window.__unitGlb`) a peče do 2 sloučených geometrií na jednotku. Bez nich zůstane procedurální model z `MODELS`. Test `tests/models_beta.py`. Limit 6 MB, soubor do 1,5 MB. |
| `assets/models/nature/`, `assets/models/props/` | Low-poly stromy (Kenney Nature Kit) a drobné prvky (Kenney Car Kit a City Kit: auta, lampa, plot), CC0, s `MANIFEST.json`. Stáhly je `tools/fetch_nature.py` a `tools/fetch_props.py`, auta zjednodušuje `tools/_glbprops.py`. Beta je načítá asynchronně (`window.__natGlb`, `window.__propsGlb`). Stromy jsou modely jen do ~300 m od kamery (LOD), dál primitiva. Lampy a ploty jsou jen na mid/high. Fallback: procedurální `carGeo()` a dnešní stromy. |
| `assets/models/env/` | Prostředí pro betu (fáze 9): stromy, keře, tráva, skály a kameny z Quaternius Stylized Nature MegaKit (CC0 dle stránky v den stažení, zapsáno v `MANIFEST.json`), barvy ve vrcholech, pivot u paty. Stáhl a zpracoval `tools/fetch_env.py` (`--check`), náhled `tests/env_preview.py`, hlídá `tests/test_assets.py`. Limit 8 MB, soubor do 1,5 MB. Beta je načítá asynchronně (`window.__envGlb`): stromy (borovice, smrk, dub, bříza; LOD do ~220 m, výběr jen v pohledu kamery s rozpočtem trojúhelníků), podrost a skály (`ENVU`, `envInit`/`envRefresh`/`envSpot`, `InstancedMesh` po dlaždicích 24 m, skály 96 m) čistě vizuálně: hash pozice, statické `NAVF0`, bezpečná zóna kolem základen, vlajek a polí, `envReset` při nové hře. Low = jen velké skály. Test `tests/env_beta.py` (vč. shody `stateHash` s/bez GLB). |
| `assets/models/units2/` | Detailnější vozidla, vrtulník a dron pro betu (fáze 10) z tevy.dev (CC0 dle prohlášení provozovatele, autor neuveden). Převádí `tools/fetch_units2.mjs` (meshopt + KTX2 → bez textur, barvy ve vrcholech, `KHR_mesh_quantization`). Uzly `body`/`head`/`spin`/`spin2`/`spinM1–3`, materiál `team` (šedý odstín × týmová barva) a `vc` (skutečné barvy), +z vpředu, metry, `game_scale` v MANIFEST. Limit 4 MB, soubor 250 kB. Dnešní `assets/models/*.glb` zůstávají jako záloha. |
| `assets/map/` | Data fáze 5 pro betu: `heights.json` (výšky budov z IPR Praha, CC BY 4.0, po 0,1 m, pořadí jako `b` v `map.json`, hlavička se sha256 `map.json` a počtem), `ortho_2048.jpg` a `ortho_4096.jpg` (ortofoto ČÚZK, CC BY 4.0, lokální osy mapy, řádek 0 = sever) a `MANIFEST.json`. Vyrobily je `tools/fetch_heights.py` a `tools/fetch_ortho.py`, hlídá `tests/test_assets.py`. Beta je načítá asynchronně (`hgtLoad`/`hgtApply`, `loadOrtho`, ladicí `window.__heights`, `window.__ortho`). Bez nich zůstane dnešní odhad výšek a vzhled terénu. Celkem 4,5 MB. |
| `map.json` | Mapová data 8 × 8 km (budovy, cesty, voda, les, pole, výškopis). Výšky jsou delta-kódované po 0,1 m, mřížka 10 m, n = 801. |
| `tests/smoke.py` | Automatický test hry v Playwrightu (viz Testování). |
| `tests/test_guard.py` | Test hlídače hranic projektu. |
| `tests/all.py`, `tests/lint.py` | Všechny kontroly jedním příkazem, ESLint s baseline (`package.json`, `eslint.config.mjs`). |
| `docs/plans/` | Implementační plány (aktuálně fáze 1: Three.js r187). |
| `docker/` | Jediný kontejner `pp-dev` (náhled hry + testy). |
| `supabase/migrations/` | Schéma databáze (už aplikované). |
| `.claude/` | Nastavení Claude Code: `settings.json` (sandbox, hook), `hooks/guard.py` (hlídač hranic), `agents/` (workeři). |
| `tools/build8.py` | Původní generátor `map.json` z OSM a výškového rastru. Krok s DMR 5G proběhl ručně, `map.json` v repu je finální. |

Offline verze (jeden HTML soubor s vloženou mapou) se **už nedělá**.

## Orientace v index.html

Kód je rozdělený komentářovými hlavičkami `// ===== … =====` a `// ---------- … ----------`. Najdeš je přes `grep -n "^// ====\|^// ------" index.html`. Hlavní bloky:
- renderer, atmosféra, částice, postprocessing (vlastní vložený EffectComposer + UnrealBloom ze staré verze)
- zvuk: vše syntetizované přes WebAudio, žádné soubory (`AU`, `auShot`, `auBoom`, `auRadio`, hudba `musTick`)
- terén `H(x,z)`, budovy z OSM, stromy, navigační mřížka 4 m
- jednotky `DEF`, modely `MODELS` (skládané z primitiv přes builder `p.B/C/S/K`, přední strana je +z), `buildModel` s cache podle `type_team`
- stav `ents`, boj (`damage`, `kill`, `gainXP`, `fire`), pohyb, červ, AI (`aiTick`), `update(dt)`
- výběr a ovládání, dotykové ovládání, HUD, mlha války, sektory (`SECTORS`, `ownedCount`)
- mise (`mission` 0–4, `missionTick`, `applyMission`), ukládání (`saveGame`/`loadGame`, localStorage `pp_save`)
- výsek mapy: hra vždy běží na výseku 4 × 4 km (se 2 soupeři 6 × 6 km) z 8 × 8 km dat. `cropMap`, `WINS`, letiště Točná musí být vždy uvnitř. Změna výseku = reboot stránky přes `location.hash` (`#boot={win,fac,mis,nen,diff,camp,auto,load}`).
- VELITEL (hrdina): `HERO[team]`, strom dovedností `HTREE`, výbava `HGEAR` (4 možnosti na úrovních 3/6/9), modifikátory `heroRecalc` → `HMOD[team]`, schopnosti `heroCast`, hlášky `HLINES` + `heroSay` (speechSynthesis; bez mužského českého hlasu jde „vysílačka“ `auRadio`)
- KAMPAŇ: `CAMPD` (6 misí), `CAMP` (localStorage `pp_camp`), `campStart`, `campApply`, `campEnd`
- účet + cloud: `SB` (Supabase přes čistý `fetch`, bez knihovny), `sbPull`/`sbPush`
- vzkazy (fórum): `FORUM`, `renderForum`, tabulka `messages`
- hlavní menu: `mtab(tab)` s taby `home/camp/skirm/help/forum/set/pause/res`, `showMenu`/`hideMenu`

## Pasti a konvence

- **Nikdy nepoužívej `H` jako lokální proměnnou.** `H(x,z)` je globální výška terénu a zastínění už jednou rozbilo hru.
- Před commitem zkontroluj duplicitní deklarace na nejvyšší úrovni scriptu. Kolize jmen dřív způsobila nesmrtelné jednotky (NaN HP). Známé neškodné duplicity: `POPCAP`, `UPV`, `makeField`, `FACN`. Hlídá to automaticky hook `check_game.py` po každé úpravě a ESLint (`tests/lint.py`).
- `damage()` má ochranu `if(!(amt>0))return;` a opravu NaN, tu nemazat.
- Hra je zatím jeden soubor, úpravy dělej cíleně (Edit). Rozdělení do modulů přijde s přechodem na nové Three.js.
- `window.__dbg` / `window.__game` na konci scriptu jsou ladicí háčky, které používají testy. Neodstraňovat.
- **CSP** je v `<meta http-equiv="Content-Security-Policy">` na začátku `index.html`, bez `unsafe-eval`. Nová externí doména (CDN, API) se musí přidat do CSP, jinak se nenačte. V testech nepoužívat `wait_for_function` (je to eval), ale `wait_js`.
- **SRI**: Three.js z CDN má `integrity`. Při změně verze nebo souboru se hash musí přepočítat (spočítat v `pp-dev` a ověřit proti `api.cdnjs.com`).
- Uživatelský text do HTML jen přes `esc()`. Data z localStorage a cloudu před použitím ověřit (`campValid`, `heroClean`, kontrola tvaru v `loadGame`).
- **Modely jednotek v betě (glTF):** registr `UNITGLB`, načítání `ugLoad`, příprava `ugPrep`/`ugGeo` (model se upeče do několika sloučených geometrií podle skupin `b`/`h`/`spin`/`spin2`/`spinMore`/`k`, s vertex colors a sdíleným `UMAT`, textury se vypečou do barev vrcholů kvůli CSP), klon `ugModel`, výměna za běhu `ugSwap`, pěchota `ugSkinModel` + mixer `ugAnimTick`.
  - Kontrakt s herní logikou: `buildModel` vrací `Group`, `userData.head` (věž), `spin`/`spin2`/`spinMore` (rotory), `anim` (pěchota), `legL`/`legR` jen u procedurálního fallbacku.
  - Když se GLB nenačte, zůstane procedurální `MODELS`.
  - **Fáze 10 (detailnější modely):** vozidla, vrtulník a dron míří na `assets/models/units2/` (`vcol:true` = čte se `COLOR_0` v sRGB, materiál `team` = odstín × týmová barva), každá konfigurace má `fb` = starý GLB. Řetěz: units2 → starý GLB → `MODELS`; `window.__unitGlbSrc[typ]` = `'units2'`/`'old'`. Pivoty věží a rotorů z uzlů modelu (`nodePiv`). Týmové barvy jednotek tlumí `ugTeamCol` (sytost × 0,75, 35 % k olivě) a jas `UGTK`. Připravené pro nové jednotky: `UNITGLB.mech`, `apc` (bez fallbacku) a role pěchoty `sniper`, `engi`, `medic` (doplňky ve skinned geometrii). Testovací háčky `window.__THREE`, `window.__ugModel`. Snímky `tests/units_shots.py`.
- **`assets/map/heights.json` je vázaný na `map.json`** (hlavička `map_sha256` a `count`, výšky jdou ve stejném pořadí jako `b`). Po každé změně `map.json` je nutné znovu spustit `tools/fetch_heights.py`, jinak test selže (`tests/test_assets.py` hlídá sha256). Hra sama kontroluje jen počet budov (`hgtApply`), při stejném počtu a jiném pořadí by výšky tiše přiřadila špatně. Ortofoto: `high` 4096², jinak 2048². Hra použije IPR výšku jen tam, kde je > 0 a kde se neliší od odhadu o > 3× a zároveň > 20 m; u šikmých střech (domy) se okap sníží o převýšení střechy. Ortofoto je v betě jen nízkofrekvenční tint terénu (jen odstín a sytost, jas zůstává), tlumený k písku (`uOrthoK`, `uOrthoD`).
- **Determinismus (ostrá verze):** vizuální náhoda nesmí používat `Math.random`, testy i `#bench` jedou na semínku a každé volání posune simulaci.
- **Výkon bety (v11.6-beta.4):** simulace má časový rozpočet ve `simAdvance` (`SIMBUDGET` 20 ms, měří se jen mimo `simTick`; SP přebytek zahodí, MP dohání). A* je přerušitelné (`asBegin`/`asStep`/`asFinish`, `PATH_NODES_PER_TICK`, `ASTAR_CAP`, negativní cache `ASTAR_NEG` podle cíle + dlaždice zdroje), povely hráče mají frontu s předností (`PATHPRI`), jednotka při čekání na cestu jede dál. Mřížka entit `sgBuild` (64 m) jednou za tick pro `findEnemy`, odpuzování, kolize. Vykreslování: vozidla a letadla přes `InstancedMesh` (`uiFrame`, proxy meshe, `ugModel(…,real)`), vzdálená pěchota z předpečených snímků animace (VAT, `vatBake`, `vatDist`, test `tests/vat_beta.py`), sdílené materiály efektů (`FXPOOL`/`fxMat`, žádné `dispose` po výstřelu), načtení modelů a předehřátí shaderů před bitvou (`assetsWait`, `warmUp`, limit 8 s / 120 s). Ladicí `window.__ui()`, `__warm`, `__vatCheck`.
- **Podpůrné jednotky (beta, fáze 10):** `mech` (opravář vozidel), `medic` (léčí pěchotu), `engi` (opravuje budovy), `sniper` (potřebuje Radar), `apc` (transportér, posádka až 5 jako záznam `apc.cargo`, ne entita). Blok `// ---------- podpůrné jednotky (fáze 10)` (`supWork`, `supAI`, `engiAI`, `boardAI`, `apcStow`/`apcUnload`). Povely: `at` na vlastní poškozený cíl = opravit/ošetřit, `ld` nastoupit, `ul` vystoupit. Ukládání: nové typy v `eb` (`SAVEEB`), plná fronta výroby v `qx` (v `q` jen typy ostré verze), posádky v `ld`. Test `tests/units_beta.py`.
- **Stavebnice misí (beta, kampaň etapa 3):** data `MISD` (mise `{id,n,act,win,b,start,obj,trig,radio,solve}`), stav `MSTATE` (ne `MIS` – to jsou rakety sila), `misLoad`/`misApply`/`misTick` (v `simTick` po `update`)/`misObj`/`misWhen`/`misDo`, validátor `misCheck(d)`, hash `misHash`, uložení volitelné pole `mis` (`misSave`/`misRestore`). Neutrálové `NEUT=3` (k náboru, nezranitelní, AI a výběr je ignorují), zamčené typy `misLocked` v `reqOk`. Rádio: simulace jen plní `RADQ`, `misUI` hlásí. Spuštění `#boot` s `mis2`, test `tests/missions_beta.py` (`--all` = dohratelnost všech misí botem podle `solve`). Plán `docs/plans/2026-12-04-kampan-plan.md`.
- **Kampaň 2 (beta):** postup v `pp_camp2` (`CAMP2`, `camp2Valid`/`camp2Clean`), `pp_camp` beta jen čte (převod `pp_camp2x`, doplňování hotových c0–c5 z ostré verze `camp2Fill`). Cloud: volitelné `c2` v `progress.data`, slučuje `camp2Merge` (sjednotí `done`, velitel z novějšího `t`), `c2` s `v>2` se nepřepisuje. Poškozený `pp_camp2` se zálohuje do `pp_camp2_bad`. Menu: dějství `CAMP2ACTS`, nové mise z `MISD` + klasické `c0–c5`; spuštění `#boot` s `mis2` a `c2:1` (ne `camp`). Test `tests/camp2_beta.py`.
- **Determinismus (beta, základ multiplayeru):** simulace běží s pevným krokem `TICK=1/30` (`simTick`, akumulátor ve `frame`, max 8 ticků na snímek). Mesh jednotek se interpoluje mezi ticky (`ix0..ir1`, `interpFrame`).
  - **Simulace používá jen `SRND()`** (seedovaný mulberry32, `srndSeed`, semínko z `SIMSEED` / `window.__simSeed` / náhodně v `newGame`). Vizuál, zvuk a vzhled mapy používají jen `Math.random` (nebo `UGSEQ`). Míchat se nesmí: `Math.random` v logice nebo `SRND` v efektu = rozjetý multiplayer.
  - V simulaci žádné `performance.now`/`Date.now`, čtení z meshe, kamery, `Q`/`LOWQ` ani časování snímků. Sim. část počasí, záplav, raket a mlhy je v `envSim`, `floodSim`, `missilesUpdate`, `fogSim` (v ticku), vizuální v `envFrame`, `floodFrame`, `fogVis` (po snímku). Cesty mají deterministický rozpočet na tick.
  - **Můj tým a povely (beta):** `ME` = tým, jehož pohledem se hraje (HUD, výběr, mlha na obrazovce, zvuk, hlášky, výsledek), `HUMAN[t]` = tým řídí člověk (AI jen pro `!HUMAN[t]`). Simulace nesmí číst `ME` ani `VIS`/`EXPL` (to je pohled `ME`). Pro rozhodování používá `VISS[t]`/`EXPS[t]` a `visT(t,x,z)`. Každý vstup hráče, který mění stav hry, jde přes `issueCmd({c:…})` → `CMDQ` → `execCmd(team,cmd)` na začátku `simTick` (validuje vlastnictví, suroviny, meze). Nevolat `spawn`/`resPay`/`formation` přímo z UI. V SP pauze se povel provede hned. Testy po povelu volají `__game.flushCmds()`.
  - **Multiplayer 1v1 (beta, `beta/mp-net.js`, `beta/mp-math.js`):** odkaz `#mp=<kód 8–40 znaků>[&host=1][&tr=bc|rt|p2p]`. Transport `PPNET` (BroadcastChannel jen pro testy, Supabase Realtime WS = signalizace + relay, WebRTC DataChannel), lockstep (`MPTURN=3` ticky, zpoždění `MPDELAY=2` tahy) přes `NETHOOK=mpHook`, `stateHash` výměna → desync = konec hry. V MP se už při načtení stránky nahradí `Math.*` deterministickým portem fdlibm (`PPMATH`), bez `#mp` zůstává nativní. Soupeřův tým se bere z role (`1-ME`), nikdy z těla zprávy; každá příchozí zpráva se validuje (`mpOkCmd`, okna `n`, limity ids a délky, `cfg`/`deny` jen od `MP.hostId`). **`BUILD` měnit s každou verzí bety** (handshake ho porovnává). V MP je rychlost 1×, menu hru nezastaví, ukládání je vypnuté.
    - **Předsálí (lobby):** tab „Hra pro dva“ (`mpTabHTML`, `mpCreate` → kód 12 znaků z `crypto`, reload jako hostitel), panel `#mpst` (přezdívky `pp_mpnick` jen přes `textContent`, `mpNickClean`; Kopírovat odkaz; „Spustit hru“ jen hostitel; Zrušit = zpráva `leave`). Zprávy `nk` (přezdívka), `rm` (žádost o odvetu, platí až po `MP.over`). Odveta = nová místnost `<kód>-r2`. Cizí odesílatel projde `mp-net.js` jen s `hello` a dostane `deny` `full`; neznámé `ready` → `deny` `gone` (host se vrátí do `hello`). Odpovědi omezuje `mpRate`. Ticho: lobby `MPLOBBY` 60 s, hra `MPDROP` 20 s. `&as=1` = hostitel startuje bez kliknutí (jen testy). V menu pauzy se „Hra pro dva“ nenabízí.
    - Test `tests/mp_beta.py` (součást `all.py`, jen přes `bc`; `rt`/`p2p` jen ručně v Chromu).
  - Hlídá to `tests/determinism_beta.py` (dvě kadence snímků a dvě kvality musí dát stejný otisk stavu). `#bench` bety není porovnatelný s výsledky před pevným krokem (2026-12-03).
- **Uložení vody a paliva (beta):** beta ukládá `water`, `fuel` a budovy `pump`/`depot` do volitelných polí `wat`, `fuel`, `eb` (budovy musí mimo `e`, ostrá `loadGame` by na neznámý typ spadla). Ostrá verze je ignoruje, takže když save přepíše, tyto údaje se ztratí. Beta při jejich chybění doplní 150 / 150.
- **Budovy (beta, fáze 9):** procedurální fasáda `FACADE_GLSL`/`fFacade` (okna, spáry, lodžie, parapety, noční okna) a střešní prvky `roofProps` (strojovny, VZT, světlíky, šachty, komíny) jen mimo low, jen z `bhash` (žádné `Math.random`/`SRND`). Prvky jsou ve sloučené geometrii budov (`BMESH`, rozsah `v0..v1` v `BINFO`), takže padají se zřícenou budovou a výběr přes `TRI2B` funguje. Ladicí `window.__roofStats`, testovací příznak `window.__noRoofProps`. Test `tests/bld_beta.py` (součást `all.py`).
- **Háčky v `tests/smoke.py` (`EXTRA`)** se vkládají do obou stránek. Na funkci, která je jen v betě, odkazuj s `typeof … === 'function'`, jinak test ostré verze spadne na ReferenceError.

## Testování

Celé lokální prostředí je **jeden kontejner `pp-dev`** (Python, Playwright, Chromium). Servíruje hru na http://127.0.0.1:8780 a spouštějí se v něm testy. Každý příkaz spouštěj samostatně a začínej přímo `docker` (ne `cd … &&`, ne roura), jinak spadne do sandboxu:

```bash
docker compose -f docker/compose.yml -p pp-dev up -d                              # start (po změně Dockerfile --build)
docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/all.py --fast   # během práce (~2 min)
docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/all.py          # před commitem
docker compose -f docker/compose.yml -p pp-dev stop                               # zastavení, nic nemaže
python3 tests/test_guard.py                                                       # hlídač hranic (na Macu)
```
- **Docker příkaz nikdy s `2>&1`, `| tail`, `| grep`, `; echo` ani jiným dodatkem.** Cokoli navíc za příkazem (i přesměrování) = jiný tvar = sandbox = chyba `unknown shorthand flag 'f'` nebo `~/.docker/config.json`. Výstup je krátký, čti ho celý.
- Když `docker` hlásí `~/.docker/config.json: operation not permitted` nebo nedosáhne na socket, příkaz běžel v sandboxu: pracovní složka není kořen projektu nebo před `docker` něco stojí. Nejdřív samostatně `cd /Users/pavelrakusan/projects/prazska-poust`, pak příkaz znovu.
- `tests/all.py`: kontrola vendoru, lint + smoke pro `index.html` a (pokud existuje) `beta/index.html`, na konci `CELKEM: OK/SELHALO`. Volby `--fast` (rychlý smoke), `--page <stránka>`. `-j N` (výchozí 3) spouští nezávislé kroky souběžně, kroky s měřením výkonu/časování (smoke, env_beta, mp_beta) běží vždy samostatně po nich, `-j 1` = sekvenčně jako dřív, `--dry` jen vypíše skupiny a pořadí.
- `tests/stress_beta.py`: zátěžový test bety (načítání a první výskyt shaderů, efekty, posun kamery, scény 50–500 jednotek s ms/tick, draw cally a CPU profilem). Běží dlouho (SwiftShader), vždy samostatně. Volby `--scenes 300,500 --ticks 150 --skip-load --skip-sweep --tag X`, `--page` pro porovnání se starší kopií. Report `.cache/sdd/perf/stress-report*.md`.
- `tests/compare.py`: snímky 5 scén (menu/den/noc/les/velitel) r128 proti betě a tabulka jasu, tolerance ±5 % (u scény les průměrná barva výřezu lesa po kanálech, ±8 %). Selže i na chybě v konzoli. `--post-ref` porovná obě verze s postprocessingem, `--report-only` jen vypíše. Barvy a světla bety se ladí proti němu.
- **Kvalita bety:** `Q` = low/mid/high, volba v Nastavení, localStorage `pp_q` (výchozí auto: dotyk nebo slabá GPU → low, jinak high a po 30 snímcích s mediánem > 25 ms jednou o stupeň níž). `LOWQ` = `Q==='low'`. Testy si nastavují `pp_q=high` (Docker je SwiftShader). Bench: `#bench=30&q=mid`. Při opakovaném benchi v Chromu měň i query (`?r=N`), samotná změna `#` stránku nenačte znovu.
- **`#bench`** (i `#bench=sekundy`, výchozí 30): v obou verzích rychlá bitva s pevným semínkem a trasou kamery, pak panel s FPS, 5. percentilem, dobou snímku, draw cally (všechny průchody vč. stínů, rozpis `passes`: shadow/main/bloom/grade) a tlačítkem Kopírovat. Výsledek ve `window.__bench`. Nic neukládá. Výkon se porovnává jen bench proti benchi na stejném zařízení.
- `tests/lint.py`: ESLint nad scripty vytaženými ze stránky (čísla řádků sedí s HTML). Hlídá kolize jmen, lokální `H`, nedefinované proměnné, `eval`. Staré nálezy jsou v `tests/lint_baseline.json`, selže jen na nových.
- Po každé úpravě HTML běží hook `.claude/hooks/check_game.py` (< 1 s): lokální `H`, nové duplicitní deklarace, háčky, ochrana `damage()`.
- **Výkon:** smoke měří na úrovni WebGL draw cally a trojúhelníky na snímek a čas simulace 120 s. Porovnává je s `tests/perf_baseline.json`: draw cally a trojúhelníky nad +15 % = chyba, simulace nad +50 % = varování. Výchozí stav r128: 138 draw callů, 5,16 M trojúhelníků; beta r187 s prostředím fáze 9: 86 draw callů, 5,85 M. Měří se deterministicky: beta se zastaví hned při startu bitvy (`__game.paused`, tick 0), smoke počká na všechny GLB (jednotky, `__natGlb`, `__envGlb`), simulaci řídí jen `step()` a bere se minimum z 9 snímků. Baseline se mění jen vědomě (`--update-perf`, schvaluje Opus).
- **Determinismus:** testy nahrazují `Math.random` generátorem se semínkem (`--seed`, výchozí 12345), takže stejný běh = stejná bitva. V betě se navíc seeduje `SRND` (`window.__simSeed`). `tests/determinism_beta.py` (součást `all.py`) porovná dva běhy s jinou kadencí snímků a kvalitou.
- `tests/smoke.py` si vyrobí `_test.html` s rozšířenými háčky, soubory servíruje přes Playwright `page.route` (žádný lokální port) a projde: menu, rychlou bitvu, velitele + strom dovedností, 2 minuty simulace (žádné NaN HP), misi 1 kampaně a chyby v konzoli. Po změnách ho vždy spusť. U vizuálních změn se podívej na snímky v `tests/out/`.
- Klikání v testech přes `click(pg, sel)` (DOM klik). WebGL v Dockeru jede softwarově (bez GPU) a Playwrightí klik by čekal na snímek.
- **Výkon (FPS) a vzhled pokročilé grafiky se v Dockeru posoudit nedají**, to se ověřuje v Pavlově prohlížeči (nebo přes rozšíření Claude in Chrome).
- Nativně na Macu (`.venv/bin/python tests/smoke.py`) test v sandboxu Claude Code nepoběží, Chromium nemůže registrovat Mach porty. Pavel si ho může pustit sám v terminálu (`--headed` = s oknem).

## Nasazení

Commit a push do `main` → GitHub Pages nasadí do 1–2 minut. Zprávy commitů česky ve stylu `v10.3: zvuk, nastavení, vzkazy` (číslo verze + co se změnilo).

## Supabase (účty, postup kampaně, vzkazy)

- Projekt `prazska-poust`, ref `ryfhbzotchnirkbtslzf`, eu-central-1, free tier. Schéma je v `supabase/migrations/` (už aplikované). Nové změny databáze piš jako další soubor migrace a aplikuj jen na tento projekt.
- Publishable key je ve hře (`SB.key`), to je v pořádku. Service role key nikdy nedávat do klienta.
- Tabulky (všechny s RLS):
  - `progress(user_id PK, nick, data jsonb, updated_at)`: každý jen svůj řádek.
  - `messages(id, user_id, nick, kind[pripominka|chyba|napad|jine], body ≤1500, reply_to, created_at)`: číst může každý, psát a mazat jen přihlášený vlastní. Trigger `messages_rate_limit` povolí max. 5 vzkazů za 10 min.
- Auth: e-mail + heslo, potvrzení e-mailem. Site URL a redirect jsou nastavené na GitHub Pages. Výchozí Supabase e-mail má nízký hodinový limit, pro víc hráčů nastavit vlastní SMTP.

## Ověření prostředí na začátku sezení

Na začátku každého nového sezení (nebo když něco nefunguje) ověř a krátce nahlas:
1. `pwd` je kořen tohoto projektu a `git remote -v` ukazuje jen `pavelxrakusan/prazska-poust`.
2. `git status` a `git log --oneline -5`: v jakém stavu je repo.
3. `docker version` a `docker ps --filter label=project=prazska-poust`: Docker běží, případné kontejnery `pp-*`.
4. `gh auth status` (pokud je `gh`): přihlášení do GitHubu funguje.
5. Dostupné MCP servery (Supabase, GitHub…): u Supabase zkontroluj, že pracuješ s ref `ryfhbzotchnirkbtslzf`.
6. Hlídač `.claude/hooks/guard.py` je aktivní: zkus `ls ..` a příkaz musí být zablokovaný.
7. `python3 tests/test_guard.py` projde a kontejner `pp-dev` jde nastartovat.

## Hranice projektu (závazné)

Cache npm, pip a prohlížeče Playwrightu jsou přesměrované do projektu (`.cache/`, `.venv/`, viz `env` v `.claude/settings.json`), aby se nic neukládalo do domovské složky.

**Uvnitř této složky může Claude cokoliv** bez ptaní: upravovat a mazat soubory, instalovat balíčky do projektu (`node_modules`, `.venv`), spouštět servery, testy a Docker, commitovat a pushovat do `origin`.

**Mimo tuto složku nic.** Konkrétně:
- Nečíst, neupravovat ani nespouštět nic v jiných složkách. Hlavně ne v ostatních projektech v `~/projects` a ne v `~/.ssh`, `~/.config`, `~/Documents`, `~/Downloads`… Používej cesty od kořene projektu.
- Žádné `sudo`, `brew install/upgrade`, globální `npm -g`, `pip install` mimo `.venv`, žádné `launchctl`, `crontab`, `defaults write`.
- Žádné `pkill`/`killall`. Ukončuj jen procesy, které jsi sám spustil, podle PID.
- **Docker:** s prostředky projektu (kontejnery, obrazy, svazky a sítě s předponou `pp-`, štítek `project=prazska-poust`) cokoliv: start, stop, rm, rmi, exec, logs, rebuild. **S cizími nic**, ani `logs`/`inspect`/`exec`. Výpis `docker ps`/`images` je v pořádku. Na stroji běží a leží další projekty, nesmí se jim nic stát. Nikdy `prune` v žádné podobě, `--privileged`, `docker.sock`, host namespace, `--cap-add`, `--device`, `docker context/login/swarm`. `docker compose` vždy s `-p pp-…`. Připojovat jen složku projektu, porty jen `127.0.0.1:8700–8799`. Pavel chce jen jeden kontejner (`pp-dev`), další (např. GIS nástroje) jen dočasně s `--rm`.
- **Git/GitHub:** jen tento repozitář. Žádný `push --force`, žádné mazání větví na GitHubu, žádné změny `git remote` ani globálního `git config`.
- **Supabase:** jen projekt `ryfhbzotchnirkbtslzf`. Ostatní projekty v účtu nikdy nečíst ani neměnit. Žádné zakládání, mazání ani pozastavování projektů.

Technicky to hlídá hook `.claude/hooks/guard.py` (spouští se před každým nástrojem) a sandbox v `.claude/settings.json`:
- Sandbox dovolí zápis jen do projektu a `$TMPDIR` a čtení `~/projects` jen pro tuto složku (`sandbox.filesystem`). `allowUnsandboxedCommands: false` brání obejít sandbox přes `dangerouslyDisableSandbox`.
- Sandbox: Bash čte jen projekt (domovská složka je zakázaná celá), zapisuje jen do projektu a `$TMPDIR`, ale ne do `.git/hooks`, `.git/config`, `.claude/`, `docker/compose.yml`, `docker/Dockerfile`, `tests/test_guard.py`.
- Mimo sandbox běží jen přesné tvary (`excludedCommands`): `git push origin main`, `git fetch origin`, `git pull --ff-only origin main`, `gh auth status`, `gh api repos/pavelxrakusan/prazska-poust/…`, `docker ps/images/version`, `docker compose -f docker/compose.yml -p pp-dev …` a `docker logs/inspect/port/exec/rm/rmi pp-…`. Vše ostatní (i `git commit`) běží v sandboxu. Příkaz musí stát samostatně, ne za `cd … &&` ani v rouře. Hlídač pro tyto programy používá povolené tvary (allowlist), ne seznam zákazů.
- **Docker jen přes `docker/compose.yml`.** `docker run/build/volume/network` jsou zakázané. Nový kontejner (např. GIS nástroje) = nová služba `pp-…` v compose souboru s `profiles`, kterou schválí Pavel.
- **Zamčené soubory** (`.claude/**`, `.mcp.json`, `docker/compose.yml`, `docker/Dockerfile`, `tests/test_guard.py`, `.git/**`) nezmění ani Edit/Write. Změnu navrhni Pavlovi. Ten odemkne příkazem `touch ~/.claude/pp-unlock` ve svém terminálu (platí 30 minut), po úpravě zámek smaže (`rm ~/.claude/pp-unlock`). Po každé změně hlídače spusť `python3 tests/test_guard.py` (184 případů).
- `git commit` běží v sandboxu (zapisuje jen do `.git/objects` a refs). `git push -u`, `--force`, mazání větví a změny remote/config jsou zakázané.
- Výjimka mimo projekt: paměť Claude Code tohoto projektu (`~/.claude/projects/<projekt>/memory`), schválil Pavel.
- Hlídač dál blokuje: zápis do `.git/` (hooks, config) a `git config`/`git -c` (git běží mimo sandbox, šlo by tak spustit kód), `gh` mimo tento repozitář a `gh api` jinak než GET, MCP servery, které k projektu nepatří (povolené jsou Supabase hry, GitHub repozitář, prohlížeč, dokumentace). Při chybě hlídač blokuje.
- Kontejner `pp-dev` má `.claude/` a `.git/` připojené jen pro čtení.
- Osobní cesty k tajným údajům jsou v `.claude/settings.local.json` (necommituje se), sdílené zákazy čtení v `settings.json`.
- Režim bez ptaní (`bypassPermissions`) se z projektového nastavení nenačte, spouštěj `claude --permission-mode bypassPermissions`. Když hook něco zablokuje, **neobcházej ho**: najdi cestu uvnitř projektu, nebo se zeptej Pavla.

## Workflow agentů

**Opus (hlavní agent) řídí, Sonnet a Haiku pracují.** Opus mluví s Pavlem, plánuje, rozkládá práci na malé úkoly s jasným „hotovo, když…“, rozhoduje o architektuře, kontroluje výsledky a jako jediný commituje a pushuje. Sám dělá jen drobnosti (do ~20 řádků), konfiguraci `.claude/` a commity.

Workeři (`.claude/agents/`):

| Agent | Model | Na co | Smí psát |
|---|---|---|---|
| `implementer` | Sonnet | herní logika, UI, zvuk, AI, ukládání, nástroje v `tools/` | celý projekt kromě zamčených souborů |
| `tech-artist` | Sonnet | shadery, materiály, světla, stíny, postprocessing, textury, modely, asset pipeline, výkon vykreslování | celý projekt kromě zamčených souborů |
| `tester` | Sonnet | nové testy, ověřování oprav, kontrola snímků | jen `tests/` |
| `reviewer` | Sonnet | revize `git diff` před commitem | nic |
| `researcher` | Sonnet | rešerše na webu a GitHubu: knihovny, data, textury, licence | jen `docs/research/`, když je o to požádán |
| `scout` | Haiku | rychlé hledání v kódu a shrnutí | nic |
| `runner` | Haiku | testy, kontejner `pp-dev`, krátké shrnutí výstupu | nic |

Zadání pro workera vždy obsahuje: cíl, soubory a místa (od `scout`), co nedělat, „hotovo, když…“ a jaký test má projít. U práce podle plánu stačí cesta k plánu a číslo úkolu. Worker zná jen to, co dostane v zadání. Na nejtěžší úkoly (architektura, složité shadery) může Opus spustit workera s `model: opus`.

**Hotovo (Definition of Done)** pro každý úkol:
1. `tests/all.py` v `pp-dev` končí `CELKEM: OK` (lint bez nových nálezů, smoke obou stránek, výkon v toleranci).
2. Opus si prohlédl snímky v `tests/out/index/` a `tests/out/beta/` (srovnání verzí `tests/out/cmp_*`; u grafiky i porovnání s předchozím stavem).
3. `reviewer` nemá kritické ani důležité nálezy.
4. CLAUDE.md a plán jsou aktuální (nové soubory, příkazy, pasti).
5. Commit česky `vX.Y: …` (beta `v11.0-beta.N: …`), push, kontrola nasazení Pages.
6. U grafiky a výkonu: co má Pavel ověřit v prohlížeči (`#bench`, konkrétní scéna).

**Paralelní práce:** do jednoho HTML souboru píše vždy jen jeden worker. Paralelně smí běžet jen úkoly v různých souborech (např. `tools/`, `tests/`, `assets/`), rešerše a čtení.

Postup úkolu:
1. Opus ujasní zadání. Když je nejasné nebo drahé na předělání, zeptá se Pavla.
2. `scout` najde relevantní místa v kódu (u rešerší `researcher`).
3. Opus napíše plán a úkoly (TodoWrite).
4. `implementer` provede změny. **Do `index.html` (a `beta/index.html`) píše vždy jen jeden agent najednou.** Paralelně jen úkoly v různých souborech nebo úkoly jen pro čtení.
5. `runner` spustí smoke test v `pp-dev`. Když neprojde, úkol se vrací implementerovi, nejvýš 3×, pak rozhoduje Opus.
6. `reviewer` projde `git diff`.
7. Opus zkontroluje snímky v `tests/out/`, commitne česky (`vX.Y: co se změnilo`) a pushne na GitHub Pages.
8. Opus pošle Pavlovi krátké shrnutí: co se změnilo, co je ověřené, co zbývá.

### Superpowers (skills) v tomto projektu
Procesní skills používá **jen Opus**, workeři je nespouštějí (dostávají hotové zadání).
- Nová funkce nebo velká změna (nová grafika, mapa, mechanika): `superpowers:brainstorming` s Pavlem, pak `superpowers:writing-plans`. Plán ulož do `docs/plans/`.
- Provedení plánu: `superpowers:subagent-driven-development` s workery výše (ne obecnými agenty).
- Chyba nebo neprocházející test: `superpowers:systematic-debugging` dřív, než se začne opravovat.
- Před commitem a před „hotovo“: `superpowers:verification-before-completion` (smoke test v `pp-dev`, `test_guard.py`, snímky).
- Revize: `reviewer` (místo obecného `requesting-code-review`).
- Nepoužívat: `using-git-worktrees` (sandbox, jeden pracovní strom stačí), `finishing-a-development-branch` (pracuje se přímo na `main`, betu oddělujeme složkou `beta/`).
- Malé úpravy (texty, drobné opravy) jdou bez procesních skills, aby se neplýtvalo časem.

## Plán (další kroky)

1. **Přechod na aktuální Three.js (r187)** jako testovací verze. Body přechodu:
   - ES moduly + importmap (od r160 není `three.min.js`)
   - color management (r152): doladit barvy, `colorSpace` u CanvasTexture
   - fyzikální jednotky světel (r155): přeladit intenzity
   - 8× `onBeforeCompile` se starými názvy shader chunků: přepsat
   - vložený EffectComposer/UnrealBloom nahradit addony z `three/addons`
   - `WebGLMultisampleRenderTarget` → `samples`
2. **Grafika:** postprocessing (GTAO, bloom, barevné ladění), textury terénu (Poly Haven / ambientCG, CC0), skutečné glTF modely a skeletální animace (Mixamo), VFX, textury fasád. Inspirace Dawn of War, ale nic převzatého z Warhammeru (chráněná IP).
   **Věrnější mapa** (budovy, textury) až po přechodu na r187. Závazné: všechno musí unést git a GitHub Pages, **žádný jiný hosting**. Assety v řádu desítek MB, soubory pod 50 MB, binárky necommitovat opakovaně. Cesta: sdílené CC0 textury (fasády, povrchy) + masky využití území, ortofoto ČÚZK jen v nízkém rozlišení jako barevný podklad, výšky budov z DMP 1G − DMR 5G předpočítané do mapy. 3D model budov IPR Praha (LOD2) zvážit až po ověření licence a velikosti.
3. Moderace vzkazů ve hře (role autora), případně namluvené hlášky velitelů.
