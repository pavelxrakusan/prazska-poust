# Pestřejší hra: nová kampaň, boj o vodu a benzín, chytřejší nepřítel (návrh)

Stav: návrh schválený Pavlem v chatu 2026-12-04 („Jdi na to…“). Jen beta (`beta/index.html`), ostrá verze beze změny, dokud Pavel neřekne.

## Proč
Pavel: hra je „příliš lineární… pořád to samé dokola“. Každá hra (střední obtížnost) jde stejně: zabrat území, zabrat naleziště, postavit raketové věže, počkat na dron, najít nepřítele, poslat atomovku. Vadí mu hlavně:
- **nepřítel netlačí a je čitelný** („používá stejné trasy“, „měl by se trochu víc snažit“),
- **každá hra má stejný cíl** (mise se liší mapou, ne tím, co dělám).
Atomovka a věže nejsou primární problém (Pavel vybral body 2 a 3, ne 1).

Inspirace (Pavel): mise s úkoly navíc – někoho zachránit, někoho vyléčit; mise s omezenými jednotkami na začátku, kde se nové zpřístupní, až hráč někam dojde a spojí se s dalšími. „Víc misí“, „může být i mise jen pro velitele“, „ne všechno na mapě 4×4… procházíš s jednotkou mapou, pomalu objevuješ další jednotky, které nabíráš cestou, a pak někde zaútočíš nebo obsadíš kontrolní bod pro další misi.“ Pavel chce kreativitu.

## Cíle
1. **Kampaň ~15 misí ve 3 dějstvích** s různými typy misí a souvislým příběhem po skutečných místech Prahy 12 a okolí.
2. **Voda a benzín jako předmět boje** (Pavel: „Něco o co se bojuje… je to důležité“), ne tichý pasivní příjem.
3. **Nepřítel, který tlačí a není čitelný** – platí pro rychlou bitvu i kampaň, všechny obtížnosti.

## Ne-cíle
- Neměnit ostrou verzi `index.html`. Nepřepínat betu na ostrou.
- Neměnit podstatně atomovku a raketové věže (případné vyvážení jen jako vedlejší efekt chytřejší AI).
- Žádný nový hosting, žádné velké assety (CLAUDE.md: jen git + GitHub Pages).
- Žádné namluvené dialogy jako soubory (hlášky jdou přes existující `heroSay`/`auRadio`).
- MP 1v1 se kampaň netýká; chytřejší AI se MP netýká (v MP hrají lidé), ale nesmí rozbít determinismus.

## Anti-cíle (selhání, i kdyby to technicky fungovalo)
- Mise, které jsou jen „znič velitelství“ s jiným textem v briefingu.
- Nepřítel, který podvádí viditelně (jednotky z ničeho za zády hráče) místo toho, aby hrál chytřeji.
- Kampaň, která se zasekne (úkol nejde splnit, jednotka uvízne, spouštěč se nespustí) – každá mise musí jít dohrát, test to ověří.
- Rozbitý determinismus (simulace jen `SRND`, povely přes `issueCmd`) nebo rozbitý formát uložení sdílený s ostrou verzí.

## Rozhodnuto (Pavel)
- Kampaň se rozšiřuje (víc misí), pestré úkoly: záchrana, léčení, eskorta, omezený start se spojením a odemčením jednotek.
- Mise jen pro velitele.
- Mise na větším území než 4×4 km, postupné objevování a nábor jednotek cestou, konec obsazením kontrolního bodu pro další misi.
- Voda a benzín = o co se bojuje.
- Nepřítel: víc se snaží, méně čitelný, různé trasy.

## Navrženo Opusem a odsouhlaseno („Jdi na to“) – kostra
### Typy misí
- **Expedice** – velitel + pár vojáků, bez základny, větší výsek (6×6 km nebo dlouhý pás podél Vltavy), odkrývání, rozprášené jednotky se připojí po dojetí k nim, konec obsazením kontrolního bodu (stane se základnou další mise).
- **Velitel sám** – jen hrdina a schopnosti (např. noční průnik Modřanskou roklí, sabotáž skladu paliva). Plíživý postup, hlídky s výhledem.
- **Spojení** – výroba zamčená, po probojování ke spojencům (např. Libuš) se odemkne základna a nové jednotky.
- **Záchrana / eskorta** – cisterny s vodou z Vltavy do Modřan, ranění ke zdravotníkovi, uvězněná posádka.
- **Boj o zdroje** – udržet vodárnu, přerušit nepříteli palivo před příjezdem kolony.
- **Živel** – přechod pouště v písečné bouři (červi, malý výhled).
- Existujících 6 misí (`CAMPD`) zůstává, předělaných a doplněných vedlejšími úkoly.

### Tažení s volbou
Mapa tažení jižní Prahy, mise jako body. Občas volba ze dvou cest (např. Písnické doly = cukr vs. Komořanský průmysl = benzín); volba mění startovní podmínky další mise a kam nepřítel udeří.

### Trvalá družina
Velitel + 4–6 veteránských jednotek přechází mezi misemi, zachránění zůstávají, padlý veterán je pryč.

### Dějství
- **I. Sucho** – Chuchle, Modřany, voda.
- **II. Benzín** – průmysl (Komořany, Modřany), Točná, Cholupice.
- **III. Bitva o Prahu.**

### Rádio
Úkoly přibývají během mise přes hlášky vysílačky („Hlídka hlásí raněné u Komořanského potoka.“).

### Voda a benzín
- Na mapě skutečná zdrojová místa: vodárny/čerpadla u Vltavy a rybníků, sklady pohonných hmot v průmyslových areálech.
- Zdroj se obsazuje a drží (jako sektor), pak dává plný výkon; pumpa/sklad mimo zdroj = málo (nouzová studna).
- Zásobování lze přerušit (vzít zdroj, napadnout cisterny/vedení). Bez benzínu vozidla zpomalí a nejdou vyrábět, bez vody slábne pěchota. Platí pro obě strany (vyhladovění nepřítele).
- Vidět na mapě i minimapě, kde zdroje jsou a kdo je drží; při stavbě zvýraznit vhodná místa.
- Cukr zůstává hlavní měna.

### Nepřítel
- Střídá směry útoků, obchází věže, hledá slabé místo.
- Taktiky: nájezdy rychlých jednotek na naleziště a zásobování, klamný útok + hlavní úder, dělostřelectvo proti věžím, výsadek vrtulníkem do týlu.
- Reaguje na hráče (hodně věží → dělostřelectvo/letectvo, slabá PVO → vrtulníky).
- Sám se rozpíná (sektory, zdroje), čekání = ztráta území.
- Obtížnost určuje rychlost a chytrost, ne jen příjem.
- AI používá jen to, co vidí (`VISS`/`EXPS`, `visT`), žádné podvádění s výhledem (dnešní pravidlo determinismu).

## Omezení (technická)
- Jeden HTML soubor bety; do něj píše vždy jen jeden worker. Determinismus bety (CLAUDE.md). Save formát: nová pole jen volitelná (princip „Uložení vody a paliva“), kampaň v `pp_camp` musí projít `campValid` a starý postup kampaně se nesmí ztratit.
- Mapa: data 8×8 km, výsek 4×4 (6×6 se 2 soupeři) přes `WINS`/`cropMap`, změna výseku = reboot přes `#boot`. Výkon na mobilu (viz probíhající výkonové opravy, `.cache/sdd/perf/`).
- Nové jednotky fáze 10 (mech, zdravotník, ženista, odstřelovač, transportér) – plán `docs/plans/2026-12-03-faze10-jednotky.md`, úkol 3; kampaň na ně staví (zdravotník = léčení, transportér = převoz zachráněných, ženista = opravy).

## Rozhodnutí Opuse (po kontrole návrhu; Pavel může změnit)
- **Uložení kampaně:** nová kampaň v betě má vlastní klíč `pp_camp2` (a v cloudu volitelné pole `c2` v `progress.data`), aby ji ostrá verze nepřepsala. Při prvním spuštění se postup z `pp_camp` převezme (dokončené staré mise → odpovídající nové mise, velitel se přenese). `pp_camp` beta dál nemění.
- **Stávajících 6 misí** se přečísluje do dějství (přes převodní tabulku), starý postup se neztratí.
- **Velikost území:** expedice na výseku 6×6 km (existuje). Podlouhlý pás nebo 8×8 až po výkonových opravách a jen když to unese mobil.
- **Nové jednotky fáze 10 (úkol 3) jdou před kampaní**; mise s léčením a převozem na ně spoléhají.
- **Boj o vodu a benzín platí pro nové hry v rychlé bitvě i kampani**; uložené hry ze staré verze dohrají po staru (příznak v save).
- **Obtížnost:** „střední“ má tlačit znatelně víc než dnes (Pavel hraje na střední a je to snadné); „lehká“ zůstane shovívavá; „těžká“ nejchytřejší a nejrychlejší.
- **Trvalá družina:** padlý veterán je pryč, ale opakování mise vrací stav družiny ze začátku mise (žádná ztráta kvůli jednomu nepovedenému pokusu).
- **Texty a příběh** píše Opus česky (tón jako dnešní briefingy), Pavel je uvidí ve hře a může je změnit.
- Datový formát mise: deklarativní `{start, objectives[], triggers[], radio[], recruits[]}` + interpret v `missionTick`; spouštěče jen z deterministického stavu.

## Nechává se na stavitelích (plánu)
- Datový formát mise (úkoly, spouštěče, události, nábor), editor/stavebnice misí v kódu.
- Přesný seznam 15 misí, jejich pořadí, texty a místa (návrh v plánu, Pavel uvidí).
- Výsek pro expedice (6×6, nebo nový podlouhlý), pokud to výkon dovolí.
- Konkrétní čísla (výkony zdrojů, spotřeby, četnost útoků AI).
- Pořadí etap. Opus navrhuje: (1) výkonové opravy, (2) nové jednotky fáze 10 úkol 3, (3) stavebnice misí + úkoly + rádio, (4) boj o vodu a benzín, (5) chytřejší AI, (6) mise po dějstvích, (7) mapa tažení s volbou a trvalá družina.
