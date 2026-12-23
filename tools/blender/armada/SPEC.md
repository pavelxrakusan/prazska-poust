# Armáda v3: zadání modelů

Všechny jednotky a budovy hry v jednom stylu podle schváleného těžkého tanku autora (`tank_v2`).
Do hry nic nejde, dokud autor neschválí showcase. Necommitují se soubory `.blend`.

## Postup a nástroje

- Knihovna: `assets/models/armada/knihovna.blend` je jen pro čtení. Je to kopie autorova `modely_v02.blend`.
  - Scéna `Tank_v2` obsahuje díly tanku, scéna `Tank_v2_render` jeho render.
  - Scéna `Velitelstvi_v2` obsahuje dnešní Velitelství (starší styl, beton a oliva). Ten **není** vzor stylu.
- Stavebnice: `tools/blender/armada/kit.py` obsahuje třídu `Model`, kopie autorových dílů (`copy`, `copy_turret`, `side_shields`, `running_gear`, `gun`) a nové pláty ve stejném jazyce (`plate`, `box`, `cyl`, `rod`, `wheel`, `team_panel`, `optic`, `vents`, `light`, `antenna`, `muzzle`). `kit.py` needitovat. Chybějící pomůcky patří do `_spol.py` ve vlastní složce, chybu kitu nahlas hlavnímu agentovi.
- Model je jeden soubor `tools/blender/armada/<skupina>/<typ>.py` se `SPEC = {...}` a `def build(k, coll=None): m = k.Model(SPEC['typ'], coll); …; return m`. Vzor je `vozidla/htank.py`.
- Náhled a kontrola: `.cache/bpyenv/bin/python tools/blender/armada/render.py <skupina>/<typ>.py` (s `--fast` rychlý náhled).
  - Výstupem je list 4 pohledů `.cache/armada/<typ>.png`: vpředu vlevo, vzadu vpravo, bok, herní pohled shora. Prohlédni si ho nástrojem Read.
  - Dál vznikne kontrola `.cache/armada/<typ>.json` (pole `warn`) a soubor `.cache/armada/<typ>.blend`.
- **Hotovo**, když platí všechno:
  - `warn` je prázdné, nebo je u každého varování ve SPEC poznámka, proč je v pořádku;
  - model prošel aspoň 3 koly prohlídky listu a oprav;
  - prošel kontrolním seznamem níže a nese styl tank_v2.

## Osy a měřítko

- Z nahoru, předek **−Y**, X vpravo, metry, model stojí na z = 0 se středem v počátku. Odpovídá to autorovu tanku: po exportu do glTF je předek +z.
- Uzly (prázdné objekty, `m.node`):
  - `body` je kořen.
  - `head` je otočná věž nebo nástavba, pivot leží v ose otáčení.
  - Rotory vrtulníků jsou `spin` (hlavní) a `spin2` (vyrovnávací nebo druhý). Dron má `spin`, `spinM1`, `spinM2` a `spinM3`.
  - Ústí zbraní jsou `usti` a `usti2`… Výstřel ve hře vychází z nich.
- Díly otočné části patří pod její uzel (`node='head'`). Vše ostatní je pod `body`.

## Styl (závazný)

Podívej se na `.cache/armada/htank.png` a na autorův render (`assets/models/vozidla_v3/ref_tank_v2.png`, detail `ref_tank_detail.png`).

- **Pancíř:** pískové pláty `pancir` se spárami `hrany`. Žádný holý kvádr: pláty jsou šikmé, zkosené a fazetované. Tvary trupu a věží dělej lofty přes řezy (`plate`) s klíny a zkosenými hranami, případně `tri=True`.
- **Konstrukce:** pojezd, rámy, hlavně a podvozky jsou `grafit`, detaily `cerna` a `ocel`.
- **Optika a světla:** `optika` (tyrkysová, svítí). Na vozidlech jsou úzké lišty světel vpředu a vzadu jako na tanku.
- **Týmová barva:** `team`, červené plochy. Ve hře se přebarví podle týmu.
  - Každé vozidlo nebo letoun má 2–4 dobře viditelné týmové plochy, viditelné i shora z herního pohledu.
  - Budovy mají týmové pruhy nebo panely na střeše i na bocích.
- **Opakované prvky tanku:**
  - boční štíty s panty (`side_shields`);
  - černé větrací lamely;
  - dýmnice;
  - věžička RWS s kulometem a zaměřovač (díly `rws`, `rws_telo`, `kulomet`, `zam`, `zamerovac`, `zam_opt`);
  - antény;
  - úsťová brzda.
- **Proporce:** nízké, široké, agresivní siluety s klínovou přídí. Čitelné z herní kamery: velké tvary, ne drobotina.
- Budovy používají stejný jazyk: pancéřové pískové panely se spárami, grafitová nosná konstrukce, tyrkysová okna a průzory, týmové panely.
  - Beton (`beton`, `beton_tm`) jen jako základová deska nebo dlažba.
  - Pytle s pískem (`pytel`) jen jako doplněk.
  - Olivovou barvu nepoužívat.

## Kontrolní seznam každého modelu („fyzikálně i pro hru“)

1. Kola, pásy, podvozky, nohy a ližiny stojí na z = 0. Nic nevisí ve vzduchu, nic není pod zemí. Kontrola hlásí plovoucí díly.
2. Otočná část se může otočit o 360° a nenarazí do trupu: spodek věže leží nad trupem a hlaveň je nad štíty.
3. Kola jsou v podběhu se světlou výškou, pásy mají napínací a hnací kolo, rotor nezasahuje do trupu.
4. Zbraně míří dopředu (−Y). Ústí má uzel `usti`.
5. Rozměry odpovídají SPEC (kontrola hlídá délku ±8 %).
6. Rozpočet trojúhelníků je bez modifikátorů. Je to zdrojový model, hra dostane zjednodušenou verzi.
7. Z herního pohledu shora (pohled d) je jednotka na první pohled rozpoznatelná a odlišitelná od ostatních.
8. Týmová barva je vidět shora i z boku.
9. Žádné otočené normály, prázdné díly ani duplicitní díly na stejném místě.

## Jednotky

Délka je délka modelu s hlavní a s rotory. Měřítko je stejné jako u htank (11,43 m).

| typ | skupina | co to je | délka m | max š. m | uzly | tris | poznámky |
|---|---|---|---|---|---|---|---|
| htank | vozidla | těžký tank (hotový, autorův) | 11,43 | 6,7 | head | — | vzor, neměnit |
| tank | vozidla | tank, lehčí sourozenec htank | 9,6 | 5,0 | head, usti | 14000 | kratší trup (4–5 štítů na bok), jedna hlaveň s úsťovou brzdou, menší věž, RWS |
| apc | vozidla | pásový obrněný transportér pro 5 vojáků | 8,0 | 4,6 | head, usti | 14000 | vysoká korba se zadní rampou, malá věž s kanonem a kulometem, průzory, poklopy |
| arty | vozidla | raketomet (salvy raket na 430 m) | 8,2 | 4,6 | head | 14000 | pásový podvozek z dílů tanku, otočná raketnice (kontejner 2×6 trubek zvednutý ~25°), podpěry |
| aav | vozidla | PVO vůz (rakety jen na vrtulníky) | 8,0 | 4,6 | head | 14000 | podvozek tanku, věž s 2 kontejnery raket po stranách a radarem na stožáru |
| scout | vozidla2 | průzkumný vůz 4×4, rychlý | 5,8 | 3,0 | head, usti | 9000 | klínový obrněný vůz s velkými koly, věžička RWS, senzorový stožár |
| raider | vozidla2 | pouštní stíhač (Pouštní klany), rychlý nájezdník s raketami | 5,6 | 3,0 | head | 9000 | lehký, otevřený rám s pancéřovými pláty, velká kola s pérováním, raketnice na otočném čepu |
| mech | vozidla2 | opravář vozidel 6×6 bez zbraně | 7,6 | 3,4 | head | 12000 | kabina vpředu, otočný jeřáb (head) s hákem, bedny s nářadím, majáky (`optika`) |
| harv | vozidla2 | sběrač cukru 6×6 | 8,6 | 3,8 | — | 12000 | velká násypka/korba s nákladem (`pancir_sv` nebo `bila`), sací rameno vpředu, výrazný, pomalý |
| heli | letectvo | bitevní vrtulník (rakety proti tankům) | 15,0 | 13 (rotor) | spin, spin2, head, usti | 12000 | tandemový kokpit, křidélka s raketnicemi, kanon pod nosem (head), ližiny na z = 0 |
| hcarrier | letectvo | těžký transportní vrtulník (10 vojáků nebo 1 vozidlo) | 19,0 | 18 (rotory) | spin, spin2 | 14000 | tandemové rotory (spin vpředu, spin2 vzadu), zadní rampa, kola na z = 0 |
| strike | letectvo | bitevní letoun (nálet po přímce) | 15,0 | 13 | usti | 12000 | přímé křídlo, 2 motory, rakety pod křídly, podvozek vysunutý na z = 0 |
| recon | letectvo | průzkumný letoun, vysoko a rychle | 11,0 | 14 | spin | 9000 | dlouhé štíhlé křídlo, tlačná vrtule vzadu (spin), senzorová koule pod nosem |
| drone | letectvo | průzkumný dron (vysoko, bez zbraně) | 6,0 | 6,0 | spin, spinM1, spinM2, spinM3 | 7000 | čtyřrotor s pancéřovaným trupem, rotory v kruhových krytech, senzorová koule, nožky na z = 0 |
| soldier | pechota | pěšák s puškou | výška 1,78 | — | (kostra soldier.glb) | 3000 | viz Pěchota |
| rocket | pechota | raketometník | 1,78 | — | — | 3000 | raketomet na rameni, batoh s raketami |
| medic | pechota | zdravotník | 1,78 | — | — | 3000 | brašna, tyrkysový kříž (`optika`) místo červeného (červená je týmová) |
| engi | pechota | ženista | 1,78 | — | — | 3000 | nářadí, svařovací maska nebo štít, batoh s nářadím |
| sniper | pechota | odstřelovač | 1,78 | — | — | 3000 | dlouhá puška, kápě nebo maskovací plášť |
| hero | pechota | velitel (hrdina) | 2,0 | — | — | 5000 | těžký bojový oblek ve stylu tanku, plášť nebo výrazná helma, víc týmové barvy |

## Pěchota

Hra animuje pěchotu kostrou z `assets/models/soldier.glb`. Klipy jsou Idle, Run, střelba, Death a další.

- Nové modely musí jít na **stejnou kostru se stejnými jmény kostí a klipy**.
- Postup: v bpy naimportuj `soldier.glb` a zjisti kosti. Vymodeluj díly výstroje ve stylu tanku: helma, hrudní pancíř, ramenní a stehenní pláty, batoh a zbraň. Každý díl připni tuhou vahou k jedné kosti, například helmu k hlavě. Tělo pod tím může zůstat z původního meshe, přebarvené do palety.
- Zbraně ve hře dnes přidává kód (`ugHold`), ve showcase je ale modeluj taky a dej je na kost ruky.
- Showcase ukazuje klidovou pózu (Idle). Export do hry řeší hlavní agent.

## Budovy

Půdorys: největší rozměr ≤ 1,6 × r ze hry. Budova stojí na základové desce (`beton`), předek (vjezd, brána) je −Y.

| typ | co to je | max rozměr m | uzly | tris | poznámky |
|---|---|---|---|---|---|
| hq | Velitelství, srdce základny, vyrábí sběrače a velitele | 26 × 20, výška ≤ 12 | spin (radar) | 25000 | nový návrh ve stylu tanku, nahradí dnešní; velitelský bunkr s věží, přistávací plocha, anténa a radar |
| barracks | Kasárna (výcvik pěchoty) | 19 | — | 14000 | ubikace a cvičiště, vstup pro pěchotu, vlajkový stožár |
| refinery | Cukrovar (sběrači sem vykládají cukr) | 22 | — | 18000 | násypka a vykládací rampa pro sběrač, sila, potrubí, komín |
| factory | Továrna (výroba vozidel) | 25 | — | 22000 | velká hala s vraty pro tank vpředu, jeřábová dráha, montážní plošina |
| radar | Radar | 11 | spin | 10000 | velká otočná radarová anténa (spin), stanoviště |
| repair | Opravna vozidel | 16 | — | 12000 | plošina s ramenem nebo portálem, nářadí, světla |
| mg | Kulometná věž | 6,4 | head, usti | 6000 | malá obrněná věž na podstavci, dvojitý kulomet |
| rturret | Raketová věž | 6,4 | head | 6000 | věž s kontejnerem raket |
| aa | PVO věž | 6,4 | head | 6000 | radar a 2 kontejnery raket mířící vzhůru |
| heliport | Heliport | 22 | — | 14000 | plocha s označením H a osvětlením, malá věž řízení, palivo |
| airbase | Letecká základna | 27 | — | 22000 | hangár s obloukovou střechou, ranvej nebo plocha, řídicí věž |
| power | Elektrárna | 18 | spin (ventilátor) | 16000 | reaktor nebo generátorový blok, chladiče, kabely, tyrkysové jádro |
| dorm | Ubikace | 14 | — | 10000 | obytné moduly, schody, klimatizace |
| pump | Čerpací stanice vody | 13 | — | 10000 | čerpadlo, nádrž, potrubí, modrá kapka (`optika`) |
| depot | Palivový sklad | 16 | — | 12000 | ležaté nádrže, výdejní stojan, výstražné pruhy (`zluta`/`cerna`) |
| silo | Raketové silo | 25 | head (víko) | 18000 | podzemní silo s posuvnými víky, raketa, výstražné prvky |

## Export do hry (v13.4)

- `export_glb.py [typ…|--all] [--manifest]`: vozidla, letectvo a budovy do `assets/models/armada/<typ>.glb`. Díly se slučují po uzlech (`body`, `head`, `spin*`, `usti*` jako sourozenci v kořeni, translace = pivot), barvy a okluze se pečou do COLOR_0, skryté plochy se mažou a díly se decimují na rozpočet. Zapisuje `MANIFEST.json`.
- `export_inf.py --all`: pěchota do `inf_<typ>.glb` na kostře `soldier.glb` (62 kostí, rootBone Chest), jen 6 herních klipů. Zapisuje `MANIFEST_inf.json`.
- `check_glb.py --all`: kontrola GLB (uzly, materiály, rozpočty) a náhledy do `.cache/armada/`.
- Rozpočty: vozidla a letectvo ≤ 6000 tris (dron 4000), věže ≤ 4000, ostatní budovy ≤ 9000, hq ≤ 12000, pěchota ≤ 8200; soubor ≤ 400 kB, složka ≤ 10 MB.
