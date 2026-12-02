# Fáze 6: druhá a třetí surovina – voda a palivo (beta)

**Cíl:** Vedle cukru (`credits`) přibudou dvě suroviny, **voda** a **palivo**. Ekonomika získá hloubku a přitom zůstane jednoduchá. Pavel 2026-12-02: „obojí“ (voda i palivo). Multiplayer přijde až po této fázi.

**Podklad:** přehled ekonomiky ze scouta (popis níže, čísla řádků se mohla posunout), `beta/index.html`.

## Rozhodnutí (Opus, 2026-12-02)
- **Cukr zůstává hlavní surovinou**: těží ho sběrače z polí a platí se jím všechno jako dnes.
- **Voda** = pasivní příjem z nové budovy **Čerpací stanice** (`pump`).
  - Plný výkon do 60 m od vody: plocha `a` typu `water` nebo tok `w` s modrou vlajkou. Dál od vody čerpá ze studny poloviční výkon, takže hra jde hrát na každém výseku.
  - Spotřebovává ji pěchota (`soldier`, `rocket`, `hero`) a `dorm`.
- **Palivo** = pasivní příjem z nové budovy **Palivový sklad** (`depot`).
  - Plný výkon na průmyslové ploše (`a` typu `indus`) nebo do 60 m od ní, jinak poloviční.
  - Spotřebovávají ho vozidla a letectvo (`scout`, `raider`, `tank`, `htank`, `arty`, `aav`, `heli`, `drone`) a `heliport`, `silo`.
  - **Bez údržby a bez spotřeby za jízdy** (v1). Rozšíření jen jako poznámka do budoucna.
- **Výchozí hodnoty k doladění:**
  - čerpadlo i sklad stojí 250 cukru a staví se 9 s,
  - spotřebují 1 energii,
  - plný výkon je 1,5 jednotky za sekundu,
  - start hráče i AI je 150 vody a 150 paliva,
  - AI dostane příjem násobený `DIFF.inc`.
- **Ceny:**

  | Spotřebitel | Voda | Palivo |
  |---|---|---|
  | `soldier` | 15 | |
  | `rocket` | 20 | |
  | `hero` | 60 | |
  | `dorm` | 40 | |
  | `scout` | | 20 |
  | `raider` | | 30 |
  | `tank` | | 40 |
  | `aav` | | 40 |
  | `arty` | | 50 |
  | `htank` | | 70 |
  | `drone` | | 30 |
  | `heli` | | 60 |
  | `heliport` | | 80 |
  | `silo` | | 300 |

  Ceny se zapisují jako `DEF[t].w` / `DEF[t].f`.
- **Ukládání:** sdílený localStorage s ostrou verzí se nesmí rozbít.
  - Nové údaje jsou jen **volitelná přidaná pole** v `snapshot`: `wat:[…3]`, `fuel:[…3]`.
  - Ostrá verze je ignoruje, beta při jejich chybění doplní výchozí hodnoty.
  - Typy budov `pump`/`depot` v uložené hře ostrá verze nezná. Ověř, že ostrá `loadGame` neznámý typ entity přeskočí a nespadne. Pokud ne, beta je uloží do samostatného pole (`eb`), které ostrá nečte.
  - Ukládací klíč se nemění.
- **Determinismus:** žádné nové volání `Math.random`. Výkon a umístění jsou deterministické.

## Úkoly
1. **Data a logika:**
   - `DEF` pump/depot (jména „Čerpací stanice“, „Palivový sklad“, popisy česky),
   - zařazení do `BUILDS`/`req` (po `refinery`),
   - pole `water[3]`, `fuel[3]` v `newGame`,
   - příjem v `update` podle hotových budov a jejich výkonu (výkon se spočítá jednou při dokončení stavby: `u.yield` 1 nebo 0,5),
   - kontrola a odečet ve `placeAt`, `train`, `aiTrain`, `aiBuild`, včetně vrácení při zrušení fronty, pokud existuje,
   - hlášky „Nedostatek vody“ / „Nedostatek paliva“.
2. **HUD:**
   - ukazatele vody a paliva vedle cukru s vlastními ikonami (styl `ico`),
   - tlačítka stavby ukazují všechny ceny,
   - `disabled`, když chybí kterákoli surovina,
   - tooltip/popis se všemi cenami,
   - při umisťování čerpadla nebo skladu náhled, jestli bude plný výkon (např. barva duchu nebo text „plný výkon / poloviční“).
   - Mobil (dotyk) se musí vejít.
3. **AI:**
   - postaví 1 čerpadlo a 1 sklad brzy po rafinerii a později druhé,
   - místo vybere u vody nebo průmyslu, pokud je v dosahu základny,
   - výroba čeká na suroviny, ale nesmí se zaseknout: když chybí palivo, staví pěchotu a naopak.
4. **Mise a kampaň:**
   - startovní voda a palivo v `applyMission`/`campApply` tak, aby šly všechny mise dohrát,
   - mise, které nedávají stavbu, dostanou dost surovin.
5. **Ukládání a vizuál:**
   - `snapshot`/`loadGame` s validací (`isNum`),
   - procedurální low-poly modely obou budov ve stylu ostatních budov (čerpadlo: věž, potrubí, nádrž; sklad: válcové nádrže),
   - stavba a zničení fungují jako u ostatních budov.
6. **Testy:** rozšířit `tests/smoke.py` přes `EXTRA` háčky (`typeof` pro funkce jen v betě) nebo samostatný `tests/economy_beta.py`:
   - příjem roste,
   - stavba tanku odečte palivo,
   - bez paliva tank nejde,
   - save/load zachová vodu a palivo,
   - starý save bez nových polí se načte,
   - AI do 4 min postaví čerpadlo a sklad.

Hotovo, když `tests/all.py --fast --page beta/index.html` končí `CELKEM: OK`, nový test projde a snímky HUD (desktop i mobil) a budov jsou v `.cache/sdd/suroviny/`.
