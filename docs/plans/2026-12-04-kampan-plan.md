# Pestřejší hra – implementační plán (beta)

> **Pro workery:** provádí se přes superpowers:subagent-driven-development (Opus řídí, `implementer`/`tech-artist`/`tester` pracují, `reviewer` reviduje, commituje jen Opus). Kroky `- [ ]`.

**Cíl:** kampaň ~15 misí s různými typy úkolů, boj o vodu a benzín, nepřítel, který tlačí a není čitelný.

**Architektura:** vše v `beta/index.html`. Mise se popisují daty (`MISD`) a vykonává je jeden deterministický interpret (`misTick` v `simTick`). Zdroje vody a benzínu jsou místa na mapě s vlastníkem (jako sektory). AI dostane vrstvu „velitele“ (`aiPlan`), která volí taktiku podle toho, co vidí (`VISS`/`EXPS`).

**Tech:** čistý JS v jednom HTML, Three.js r187, Playwright testy v `pp-dev`.

**Spec:** `docs/plans/2026-12-04-kampan-design.md` (čti celý, včetně „Rozhodnutí Opuse“).

## Globální omezení
- Jen `beta/index.html` a testy; `index.html` beze změny. Beta zůstává betou.
- Determinismus bety (CLAUDE.md): simulace jen `SRND`; žádný čas/kamera/`Q`/`ME`/`VIS` v simulaci; každý vstup hráče přes `issueCmd({c:…})` → `execCmd`. `tests/determinism_beta.py` a `tests/mp_beta.py` musí projít po každém úkolu.
- Save: nová pole jen volitelná (ostrá verze je ignoruje), chybějící pole = dnešní chování. Kampaň beta v `pp_camp2` (+ cloud `progress.data.c2`), `pp_camp` beta jen čte (převod).
- Texty česky, uživatelský text do HTML jen přes `esc()`.
- Výkon: smoke bety v toleranci `tests/perf_baseline.json`; baseline mění jen Opus.
- Do `beta/index.html` píše vždy jen jeden worker. `BUILD` mění Opus při commitu.
- Před těžkým testem `python .cache/probe/ps.py` v kontejneru; docker příkazy samostatně.

## Review Focus (vstupy, které testy snadno minou)
1. Mise, která nejde dokončit (jednotka k náboru uvízne v budově/vodě, spouštěč v nedosažitelném místě) → test dohratelnosti každé mise (úkol 3.4, 6.x).
2. Načtení uložené hry uprostřed mise s rozpracovanými úkoly/spouštěči → stav úkolů se obnoví, už splněné spouštěče se nespustí znovu (úkol 3.2).
3. Starý save / starý `pp_camp` / cloud bez `c2` → nic se neztratí, hra jede po staru (úkoly 3.5, 4.1).
4. Hráč ztratí všechny zdroje benzínu → vozidla zpomalí, ale hra nezamrzne a jde se z toho dostat (úkol 4.2).
5. AI v rychlé bitvě s 2 soupeři na 6×6 → nové taktiky nerozbijí výkon ani determinismus (úkol 5.3).

---

## Etapa 1: výkonové opravy
Brief `.cache/sdd/perf/fix-1-brief.md` (rozpočet smyčky, A*, fronta cest, prostorová mřížka) + zátěžový test `tests/stress_beta.py`. Po nich podle výsledků zátěžového testu další opravy (HUD, efekty, mlha, podrost – revize `.cache/sdd/perf/review.md`).

## Etapa 2: nové jednotky
Plán `docs/plans/2026-12-03-faze10-jednotky.md`, úkol 3 (mech, zdravotník, ženista, odstřelovač, transportér) a úkol 4 (ověření). Kampaň počítá s: léčení zdravotníkem, opravy ženistou, transportér nese pěchotu (nástup/výstup přes povel).

---

## Etapa 3: stavebnice misí

### Úkol 3.1: datový formát a interpret misí
**Soubory:** `beta/index.html` (blok KAMPAŇ / mise ~ř. 4947 a 6899), test `tests/missions_beta.py` (nový, krok v `tests/all.py`).

**Rozhraní (produkuje):**
- `MISD` – pole misí. Mise: `{id:'str', n:'název', act:1..3, win:'klíč WINS', b:'briefing html', start:{units:[[typ,tým,x,z]...], base:bool, cr, water, fuel, lock:['typ',...]}, obj:[Obj], trig:[Trig], radio:{klíč:'text'}, nen, el}`.
- `Obj`: `{id, t:'reach'|'kill'|'hold'|'escort'|'rescue'|'heal'|'survive'|'destroy'|'collect', side:bool, …parametry (x,z,r | typ,počet | T)}`, stav v `MIS.o[id] = 0 (skryté) | 1 (aktivní) | 2 (splněné) | 3 (selhané)`.
- `Trig`: `{id, when:{t:'objDone'|'area'|'time'|'unitDead'|'own', …}, once:true, do:[Akce]}`; akce: `{a:'obj',id}` (zpřístupnit úkol), `{a:'radio',k}`, `{a:'spawn',units}`, `{a:'recruit',ids}` (předat jednotky týmu 0), `{a:'unlock',types}`, `{a:'base'}` (povolit stavbu), `{a:'win'}`, `{a:'lose'}`.
- `MIS` – stav běžící mise `{d:MISD[i], o:{}, f:{}, t:0}` (`f` = spuštěné spouštěče), resetuje `newGame`.
- `misTick()` – volá se v `simTick` (pevný krok), vyhodnotí úkoly a spouštěče v pevném pořadí. Jen deterministický stav.
- `misUI()` – volá se po snímku, vykreslí seznam úkolů do `#obj` (hlavní + vedlejší, splněné přeškrtnuté).
- Dnešní mise `mission` 0–4 a `missionTick`/`applyMission` zůstávají pro rychlou bitvu; kampaň přechází na `MISD`.

- [ ] Test `missions_beta.py::formát`: testovací mise přes `__game.misLoad(obj)` s úkolem `reach` a spouštěčem `objDone → radio + obj(side) + win`; krokování `step`, přesun jednotky povelem → úkol 2, rádio hláška zaznamenaná (`__game.radioLog`), konec `endGame(true,'mission')`.
- [ ] Test, že `stateHash` dvou běhů s jinou kadencí sedí (vzor `determinism_beta.py`).
- [ ] Implementace, testy projdou, `all.py --fast` OK.

### Úkol 3.2: uložení stavu mise
- `snapshot`/`loadGame` ukládají `mis:{id, o, f, t}` jako volitelné pole. Načtení obnoví stav, spuštěné spouštěče se znovu nespustí.
- [ ] Test: uprostřed mise uložit, načíst, ověřit `MIS.o`, `MIS.f`, a že rádio hláška již spuštěného spouštěče se po načtení neopakuje.

### Úkol 3.3: rádio a nábor
- `misRadio(k)` – hláška přes `heroSay`/`auRadio` (vizuál/zvuk mimo simulaci; simulace jen zapíše do fronty `RADQ`, kterou čte UI).
- Nábor: jednotky týmu 3 (`NEUT=3`, neutrální, nehýbou se, nestřílí, AI je ignoruje, mlha je ukazuje jen po odkrytí) se po přiblížení jednotky hráče na `r` (výchozí 25 m) předají týmu 0 (akce `recruit`) s hláškou.
- Zamčené typy (`start.lock`) nejdou postavit/vyrobit, dokud je `unlock` neodemkne (UI tlačítka šedá s popiskem „Zatím nedostupné“; `execCmd` odmítne).
- [ ] Testy: nábor po přiblížení, `execCmd` odmítne zamčený typ, `unlock` ho povolí, rádio fronta.

### Úkol 3.4: testy dohratelnosti
- `tests/missions_beta.py --all`: pro každou misi v `MISD` „bot“ (skript přes `__game` a `issueCmd`, ne AI) dokáže splnit hlavní úkoly do limitu ticků. Každá mise má v datech `solve` – posloupnost povelů pro test (např. `[[ 'move', ids|'all', x, z ], ['wait','objDone','o1'], …]`).
- [ ] Ukázková mise „Výsadek u Chuchle“ (expedice: velitel + 4 vojáci, 3 skupiny k náboru, kontrolní bod) dohratelná botem.

### Úkol 3.5: kampaň 2 – uložení, převod, menu
- `CAMP2` v `pp_camp2`: `{v:2, fac, done:['id',...], choice:{}, squad:[{t,xp,vet,hp}], hero:{…jako dnes}, t}`; `camp2Valid`; převod z `pp_camp` při prvním spuštění (`CAMPCONV` tabulka staré index → nové id); cloud `c2` přes `sbPush`/`sbPull` jako volitelné pole. Ostrá verze při uložení přepíše celé `data` a `c2` ztratí; beta proto při `sbPull` bez `c2` ponechá lokální `pp_camp2` a při dalším `sbPush` ho znovu nahraje.
- Menu kampaně (tab `camp`) ukazuje mise dějství a postup; zatím seznam, mapa tažení až v etapě 7.
- [ ] Testy: převod starého postupu, poškozený `pp_camp2` odmítnut, cloud bez `c2` nic nesmaže.

## Etapa 4: boj o vodu a benzín

### Úkol 4.1: zdroje jako místa s vlastníkem
- `RSRC` – seznam zdrojů `{k:'w'|'f', x, z, r, name, owner:-1|tým, cap}` z `RESC` (voda: řeka/rybníky; průmysl: `indus`), vybrat 6–10 míst na výsek (deterministicky podle mapy, rovnoměrně, ne v základnách). Názvy podle nejbližší čtvrti/ulice (data mapy).
- Zabírání jako sektory (pomalé, jednotky v kruhu, blokuje nepřítel v kruhu); vlastnictví ve `stateHash` a v save (`rs:[owner,cap]` volitelné).
- `resYieldAt` nově: pumpa/sklad do `r` od zdroje, který tým drží → 1; jinak `RES_EMERG` (výchozí 0,25). Platí jen pro hry s příznakem `RULES.res2` (nové hry; starý save bez příznaku = dnešní pravidlo).
- Zobrazení: ikony zdrojů na mapě a minimapě v barvě vlastníka; při stavbě pumpy/skladu zvýraznit kruhy zdrojů (modrá/oranžová).
- [ ] Testy: zabrání zdroje, výnos 1 vs 0,25, starý save bez příznaku = 1/0,5, hash a save.

### Úkol 4.2: nedostatek a přerušení zásobování
- Bez benzínu (`fuel[t]<=0`): vozidla a letectvo rychlost ×0,6, výroba vozidel stojí (hláška jednou). Bez vody: pěchota rychlost ×0,8 a poškození ×0,8. Jen `RULES.res2`.
- Přerušení zásobování = ztráta zdroje nebo zničení pumpy/skladu (žádné samostatné cisterny na mapě; cisterny jen jako cíl eskortních misí v etapě 6).
- [ ] Testy: nulový benzín zpomalí tank, nezamrzne (výroba se obnoví po doplnění), AI se z nedostatku dostane (zabere zdroj).

## Etapa 5: chytřejší nepřítel

### Úkol 5.1: velitel AI (`aiPlan`)
- Každých `AIPLAN_T` (výchozí 20 s hry) AI vyhodnotí, co vidí (`VISS`/`EXPS`): hráčovy věže, PVO, armádu, zdroje, sektory. Zvolí taktiku z: `raid` (rychlé jednotky na naleziště/zdroj/sběrače), `feint` (malý útok jinudy, hlavní úder o 20–40 s později), `siege` (dělostřelectvo proti shluku věží), `drop` (vrtulník do týlu), `expand` (zabírá sektory/zdroje), `defend`. Volba váženě přes `SRND`.
- Trasa útoku: 3 kandidátní směry (koridory podle navigace, `aiRoutes`), volba podle hustoty viděné obrany a historie (neopakovat stejnou 2× po sobě).
- Reakce: ≥ 4 viděné věže → priorita `siege`/letectvo; slabá PVO → `drop`/vrtulníky.
- Obtížnost: `DIFF[diff].ai = {plan:sekundy, tactics:[povolené], react:bool}`; lehká: jen `expand`/`defend`/přímý útok, pomalu; střední: vše kromě `drop`, reaguje; těžká: vše, rychle.
- [ ] Testy (`tests/ai_beta.py`): na semínku AI za 15 min použije ≥ 3 různé taktiky a ≥ 2 různé směry; s 6 věžemi hráče zvolí `siege`; AI nikdy nevydá rozkaz na cíl, který nevidí ani neprozkoumala; determinismus.

### Úkol 5.2: rozpínání a nájezdy na zásobování
- AI zabírá sektory a zdroje mimo základnu (s `RULES.res2` hlavně zdroje), útočí na hráčovy sběrače a pumpy/sklady.
- [ ] Test: AI bez zásahu hráče během 10 min drží ≥ 2 zdroje a ≥ 1× napadne hráčovo zásobování.

### Úkol 5.3: výkon a vyvážení
- Zátěžový test (`tests/stress_beta.py`) s novou AI: ms/tick do +10 % proti stavu po etapě 1. Hra bot vs AI na střední: AI vyhraje nad „pasivním“ botem (jen věže) do 25 min.

## Etapa 6: mise po dějstvích (hruběji)
- Každá mise = data v `MISD` + `solve` pro test dohratelnosti; po každém dějství commit a Pavel hraje.
- **I. Sucho:** Výsadek u Chuchle (expedice), Jiskra v Chuchli (předělaná, vedlejší: zachraň hlídku), Vodárna (boj o zdroj, eskorta cisteren), Obrana Modřan (předělaná, útoky z různých směrů), Noc v rokli (velitel sám, sabotáž skladu paliva).
- **II. Benzín:** volba Písnické doly / Komořanský průmysl, Spojení na Libuši (zamčená výroba, odemčení), Letiště Točná (předělaná), Konvoj přes Cholupice (eskorta transportérů), Bouře nad Zbraslaví (živel, předělaná).
- **III. Bitva o Prahu:** Ztracená posádka (záchrana + zdravotník), Přerušené zásobování (vyhladovět nepřítele), Bitva o Prahu (předělaná, vícefázová).
- Texty a rádio píše Opus; Pavel je uvidí ve hře.

## Etapa 7: mapa tažení a trvalá družina (hruběji)
- Tab kampaň: mapa jižní Prahy (ortofoto/mapa výseku jako podklad, `assets/map/ortho_2048.jpg`), body misí, čáry, volby (2 cesty). Volba se zapíše do `CAMP2.choice` a mění `start` další mise (suroviny, kde začne nepřítel).
- Družina: po výhře se uloží velitel + až 6 jednotek s nejvíc XP, které přežily (`squad`); start další mise je přidá. Opakování mise = družina ze začátku mise.
- Testy: volba mění start, družina přežije přechod, padlý veterán zmizí, opakování vrací stav.

## Změna pořadí (Pavel 2026-12-05)
Pavel chce vidět víc misí → po úkolu 3.5 jdou mise Dějství I (bez „Vodárny“) jako etapa 6a, pak etapa 4 + „Vodárna“, etapa 5, etapa 6b (Dějství II a III), etapa 7. Mise Dějství I nesmí záviset na etapách 4–5 (zdroje, aiPlan); po etapě 5 se jejich nepřítel jen přeladí.

## Pořadí a commity
Etapa po etapě, každý úkol: implementer → tester (pokud jde o nový test) → reviewer → `all.py` → commit `v11.7-beta.N: …` → push → kontrola Pages. Pavlovi zpráva po každé etapě (co zkusit).
