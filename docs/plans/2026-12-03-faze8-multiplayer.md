# Fáze 8: multiplayer 1v1 (beta)

**Cíl:** dva lidé hrají proti sobě v betě. Jeden založí hru a pošle odkaz, druhý ho otevře a hra začne. Pavel 2026-12-03: „navrhni to sám a pracuj“. Návrh je proto rozhodnutí Opuse.

**Podklady:**
- `docs/research/2026-12-03-multiplayer.md` (Supabase Realtime, WebRTC, limity, determinismus),
- průzkumy kódu (shrnuté níže, čísla řádků se mohla posunout).

## Rozhodnutí (Opus)
- **Pozvánka odkazem**, žádné vyhledávání soupeře ani účet.
  - Hostitel klikne „Založit hru“ a dostane odkaz `…/beta/#mp=<kód>` (kód má 10 náhodných znaků).
  - Host volí výsek mapy a obtížnost nemá. Startovní suroviny jsou pro oba stejné.
  - Host = tým 0, host je i „vlastník“ výseku. Host i host-klient bootují přes stávající `#boot`.
- **Spojení:** WebRTC DataChannel (P2P, STUN Google + Cloudflare).
  - Signalizace (offer/answer/ICE) jde přes **Supabase Realtime Broadcast** na veřejném kanálu `pp-mp-<kód>`. Je to surový WebSocket bez knihovny, protokol Phoenix `vsn=2.0.0`.
  - Když P2P do 8 s nevznikne, povely jdou **přes Broadcast jako relay**. Posílá se dávka za tah, cca 5 zpráv/s na hráče.
  - **TURN se nepoužívá**: znamenal by třetí stranu, tajný klíč a IP hráčů u ní.
  - CSP bety dostane `wss://ryfhbzotchnirkbtslzf.supabase.co`.
- **Synchronizace lockstep:**
  - Oba klienti počítají stejnou simulaci a posílají si jen povely.
  - Simulace běží s pevným krokem `TICK = 1/30 s`. Tah má 3 ticky (100 ms), zpoždění povelů je 2 tahy.
  - Když chybí povely soupeře, simulace čeká a ukáže „Čekám na soupeře…“.
  - Rychlost hry je v MP pevně 1×. Pauzu může dát kdokoli a platí pro oba (je to povel).
- **Kontrola shody:** `stateHash()` každých 30 tahů (3 s), oba si ho pošlou.
  - Při neshodě: hláška „Hra se rozešla (desync)“, konec hry bez vítěze a zápis do konzole (tick, hashe).
  - Resynchronizace za běhu se v v1 nedělá, `snapshot()` nenese celý stav.
- **Deterministická matematika jen v MP:** `Math.sin/cos/tan/atan/atan2/asin/acos/exp/log/pow/hypot/cbrt` se po startu MP hry nahradí čistě JS verzemi (port fdlibm). Ve hře jednoho hráče zůstává nativní `Math` kvůli výkonu.
- **Odpojení:** když soupeř 20 s nepošle nic, výhra zbývajícího hráče. Zavření stránky pošle „leave“.
- **Ukládání v MP je vypnuté.** Kampaň ani skirmish se nemění.

## Globální omezení
- Vše jen v `beta/index.html` (+ testy, docs). `index.html` se nemění. Formát `pp_save` zůstává kompatibilní s ostrou verzí.
- Determinismus (úkoly 1–3) **mění i hru jednoho hráče**: pevný krok, oddělená náhoda. Vzhled a chování musí zůstat stejné, smoke, ekonomika, modely i výkon musí projít (`sim_ms` smí růst do +50 %).
- Žádná nová knihovna ani nová doména kromě `wss://` Supabase a STUN.
- Žádné `eval`, CSP bez `unsafe-eval`. Uživatelský text jen přes `esc()`. Zprávy od soupeře se validují (tvar, typy, meze, id jednotek musí patřit odesílateli).
- Do `beta/index.html` píše vždy jen jeden worker.

## Úkoly

### Úkol 1: test determinismu (tester, `tests/determinism_beta.py`)
- Spustí betu dvakrát se stejným semínkem a jinou kadencí snímků. Použije Playwright `page.clock`: běh A po 16,7 ms, běh B po 33,3 ms a s jinou kvalitou (`pp_q=high` / `low`).
- Odehraje rychlou bitvu 120 s herního času, se stejnými povely zadanými přes `__game` v daný herní čas.
- Porovná otisk stavu: seřazené entity `type, team, x, z (zaokrouhleno 1e-3), hp`, plus `credits`, `water`, `fuel`, `time`, počet zničených budov.
- Na začátku **musí selhat** (dnešní stav). Hotovo, když test existuje, běží do ~5 min a vypíše, kde se běhy rozcházejí.

### Úkol 2: pevný krok a simulace mimo snímky (implementer)
- `frame`: akumulátor, `update(TICK)` po pevném kroku `TICK=1/30` (rychlost 2×/4× = víc ticků, max 8 ticků na snímek, zbytek se zahodí).
- Do pevného kroku přesunout:
  - `envFrame` (počasí `WX`),
  - `floodFrame` (`WX.flood`, `FLOODY`),
  - `missilesUpdate`, `cloudsUpdate`, `radsUpdate`,
  - simulační část `fogUpdate` (viditelnost pro `findEnemy`/`validSpot`, každých 6 ticků).
- Vizuální část (lerpy oblohy, částice) zůstane po snímku.
- `processPaths`: místo časového rozpočtu 7 ms pevný počet cest na tick (změřit, aby neklesl výkon, např. 6).
- Hotovo, když `all.py --fast --page beta/index.html` projde a hra vypadá stejně (snímky).

### Úkol 3: oddělená náhoda (implementer)
- `SRND()`: seedovaný generátor simulace (LCG/xorshift, stav v `SR.s`). Používají ho všechna simulační místa:
  - `spawn` face, rozestup, `damage` uhnutí, `fire`, `formation` (tiebreak deterministicky podle id), rally jitter,
  - červ, AI, rakety, hrdina, `heroGear`, `crushTrees`, `pickBases`, `weatherReset`.
- Vizuální a zvukové náhody zůstávají `Math.random`. Init mapy (barvy, stromy, auta) nesmí ovlivnit `SRND`.
- Id entit jsou deterministické (počítadlo v simulaci).
- Výšky budov (`hgtApply`) ovlivňují HP. V MP je proto `heights.json` povinný, v handshake se porovnává `map_sha256` a `heights` ok.
- `#bench` a testy seedují `SRND`, ne jen `Math.random`. Ponechat i stávající náhradu `Math.random`, ať se nemění vizuál benche.
- Hotovo, když `tests/determinism_beta.py` projde (stejný otisk při jiné kadenci i kvalitě) a projde `all.py --fast`.

### Úkol 4: „můj tým“ a vrstva povelů (implementer)
- `ME` (výchozí 0) a `HUMAN[t]`. Všechna místa „hráč = 0“ z průzkumu (~150) převést na `ME`, pokud jde o pohled hráče:
  - HUD, výběr, mlha, minimapa, hlášky, zvuk, kamera, panel velitele, výsledek hry.
- Simulace (sektory, vítězství) pracuje s týmy obecně. `endGame` vyhodnotí výsledek pro `ME`.
- AI (`aiTick`, `heroAI`) běží jen pro týmy s `!HUMAN[t]`.
- **Povely:** veškerý vstup hráče se převede na objekty a jde přes `issueCmd(cmd)` → fronta → `execCmd(team,cmd)` v ticku. V SP se provede v následujícím ticku. Typy:
  - `mv` / `am` / `at` (ids, x, z, cíl),
  - `st` / `hd` (ids),
  - `rl` (ids budov, x, z),
  - `bd` (typ, x, z),
  - `tr` (typ),
  - `hc` (index, x, z),
  - `sl` (silo id, druh, x, z),
  - `ht` / `hg` (strom, výbava),
  - `ps` (pauza).
- `execCmd` ověřuje vlastnictví, suroviny a platnost stejně jako dnes UI.
- Hotovo, když SP funguje stejně (smoke, ekonomika, test determinismu) a nový test v `tests/determinism_beta.py` přehraje stejné povely přes `issueCmd` se stejným výsledkem.

### Úkol 5: síť a lockstep (implementer, model opus)
- `NET`: transport s rozhraním `send(obj)`, `onmsg`, `state`. Implementace:
  - `bc`: BroadcastChannel, jen pro testy a dvě karty na jednom počítači, `#mp=<kód>&tr=bc`,
  - `rt`: Supabase Realtime WS (signalizace + relay),
  - `p2p`: RTCPeerConnection + DataChannel (ordered, reliable).
- Lockstep plánovač (tahy, zpoždění, čekání, ping), `stateHash()`, výměna hashů, desync, odpojení, „leave“.
- Handshake:
  - verze hry (sha bety / `BUILD`), `map_sha256`, výsek, semínko (generuje host),
  - kdo je host = tým 0,
  - start v dohodnutý tick 0.
- Deterministická `Math` (fdlibm port) se zapne před `newGame` v MP.
- Test `tests/mp_beta.py`:
  - dvě stránky v jednom prohlížeči přes `tr=bc`,
  - oba zadají povely, 120 s,
  - hashe se shodují a nenastal desync,
  - jedna stránka se zavře → druhá vyhraje do 25 s.
- Hotovo, když test projde a `all.py --fast` je OK.

### Úkol 6: lobby a UI (implementer)
- Menu bety, tab „Multiplayer“:
  - „Založit hru“ → výsek mapy (stávající výběr), kód, tlačítko „Kopírovat odkaz“, stav „Čekám na soupeře…“,
  - otevření odkazu → „Připojuji…“ → lobby: oba vidí přezdívku (volitelné, `esc()`, max 20 znaků), stav spojení (P2P / přes server), ping, host klikne „Start“.
- Ve hře:
  - ukazatel spojení a pingu,
  - překryv „Čekám na soupeře…“,
  - tlačítka rychlosti skrytá,
  - Menu = pauza pro oba,
  - konec hry s výsledkem a „Odveta“ (nové semínko, stejný výsek).
- Mobil se musí vejít.
- Hotovo, když lobby funguje přes `bc` v testu a v Chromu (Claude in Chrome) přes Supabase mezi dvěma kartami: P2P i vynucený relay (`&tr=rt`).

### Úkol 7: ověření a dokumentace (Opus)
- Ruční test ve dvou kartách Chromu přes nasazenou betu.
- CLAUDE.md:
  - pasti: determinismus, `SRND` vs `Math.random`, `issueCmd`, `ME`,
  - nové testy do `all.py`.
- Pavlovi napsat, jak hru vyzkoušet s kamarádem.

## Riziko a rozhodnutí na později
- **Desync mezi prohlížeči:** Chrome vs Safari vs Firefox. Hlídá ho hash, oprava je deterministická `Math`. Když se objeví, další krok je deterministický `sqrt` (už je IEEE) a audit `toFixed`/řazení.
- **Kvóta Supabase při relay:** zhruba 80 her měsíčně při relay. P2P kvótu nečerpá.
