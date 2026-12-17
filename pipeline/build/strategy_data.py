"""Pevná data strategické mapy (herní rozhodnutí, ne měření): dominanty a jejich OSM reference, bonusy, počáteční
rozdělení kampaně. Čísla měřená z dat (poloha, výška terénu, sektor) se dopočítají v strategy_landmarks.py.

OSM reference `ref`: 'n:<id>' uzel, 'w:<id>' uzavřená cesta (plocha), 'r:<id>' multipolygon (relace). Polohy a jména jsou
ověřené proti .cache/beta2/osm/Prag.osm.pbf (strategy_osm.py je při extrakci kontroluje, nesedí-li jméno, skončí chybou).
"""

# kódy MČ (RÚIAN)
P1, P2, P3, P4, P5, P6, P7, P8, P9, P10 = 500054, 500089, 500097, 500119, 500143, 500178, 500186, 500208, 500216, 500224
P12, LIBUS, KUNRATICE, SEBEROV = 547107, 547051, 547042, 539724

OWN_PLAYER, OWN_SYND, OWN_CLANS = 'odboj', 'syndikat', 'klany'
OWNERS = (OWN_PLAYER, OWN_SYND, OWN_CLANS)
OWNER_NAMES = {OWN_PLAYER: 'Pražský odboj', OWN_SYND: 'Syndikát', OWN_CLANS: 'Pouštní klany'}

# --- dominanty -------------------------------------------------------------------------------------------------------
# zones: (id, jméno, ref, jméno v OSM (kontrola), poloměr zóny v m)
# bonus: kód podle DESIGN-KAMPAN, strength 1–3, text česky. prestige 1–10. owner = výchozí vlastník v kampani.
LANDMARKS = [
    dict(id='zizkov_vysilac', name='Žižkovský vysílač', owner=OWN_SYND, prestige=9, height_m=216,
         bonus=dict(code='radar', strength=3, text='Radar přes celý výřez bitvy a odkrytá strategická mapa, odposlech plánů nepřítele.'),
         zones=[('vysilac', 'Žižkovský vysílač', 'w:457404360', 'Žižkovský vysílač', 70)]),
    dict(id='vitkov', name='Národní památník na Vítkově', owner=OWN_SYND, prestige=8,
         bonus=dict(code='artillery', strength=3, text='Dělostřelecké krytí Karlína, Žižkova a Libně, výškový bonus dostřelu a morálka obránců.'),
         zones=[('pamatnik', 'Národní památník', 'r:5389879', 'Národní památník na Vítkově', 110)]),
    dict(id='staromestske_namesti', name='Staroměstské náměstí', owner=OWN_SYND, prestige=9,
         bonus=dict(code='sugar_center', strength=3, text='Obchod: více cukru ze všech sektorů centra; mise Orloj (vlna každou hodinu).'),
         zones=[('namesti', 'Staroměstské náměstí', 'r:2362716', 'Staroměstské náměstí', 90),
                ('radnice', 'Staroměstská radnice s orlojem', 'w:255771323', 'Staroměstská radnice', 40),
                ('tyn', 'Týnský chrám', 'w:379512802', 'Matka Boží před Týnem', 45)]),
    dict(id='prazsky_hrad', name='Pražský hrad', owner=OWN_SYND, prestige=10,
         bonus=dict(code='legitimacy', strength=3, text='Sídlo vlády: legitimita, morálka všech MČ, neutrální sektory se přidávají. Vítězství kampaně.'),
         zones=[('nadvori', '2. nádvoří Pražského hradu', 'r:3367923', '2. nádvoří', 55),
                ('katedrala', 'Katedrála sv. Víta', 'w:1568419039', 'Katedrála svatého Víta, Václava a Vojtěcha', 55),
                ('zlata_ulicka', 'Zlatá ulička', 'n:4172786092', 'Zlatá ulička', 40),
                ('palac', 'Starý královský palác', 'r:6311645', 'Starý královský palác', 45)]),
    dict(id='narodni_muzeum', name='Národní muzeum a Václavské náměstí', owner=OWN_CLANS, prestige=8,
         bonus=dict(code='research_recruit', strength=2, text='Archiv: výzkum vylepšení a nábor ze shromáždění na Václavském náměstí.'),
         zones=[('muzeum', 'Národní muzeum', 'r:85291', 'Národní muzeum', 80),
                ('vaclavak', 'Václavské náměstí', 'r:3366641', 'Václavské náměstí', 110)]),
    dict(id='vysehrad', name='Vyšehrad', owner=OWN_SYND, prestige=8,
         bonus=dict(code='defense', strength=3, text='Pevnost a legenda: obranný bonus a morálka, kontrola Nuselského mostu a údolí.'),
         zones=[('pevnost', 'Vyšehradská pevnost', 'r:8001448', 'Vyšehrad', 220)]),
    dict(id='petrin', name='Petřínská rozhledna', owner=OWN_CLANS, prestige=6,
         bonus=dict(code='spotter', strength=2, text='Pozorovatelna: navádění dělostřelectva na Malou Stranu a Staré Město.'),
         zones=[('rozhledna', 'Petřínská rozhledna', 'w:7645353', 'Petřínská rozhledna', 60)]),
    dict(id='karluv_most', name='Karlův most', owner=OWN_SYND, prestige=8,
         bonus=dict(code='bridge_ped', strength=2, text='Jediný pěší přechod Vltavy v centru, obě mostecké věže lze obsadit pěchotou.'),
         zones=[('most', 'Karlův most', 'w:119016167', 'Karlův most', 70),
                ('veze_staromestska', 'Staroměstská mostecká věž', 'w:839278890', 'Staroměstská mostecká věž', 35),
                ('veze_malostranska', 'Malostranská mostecká věž', 'w:839278891', 'Malostranská mostecká věž', 35)]),
    dict(id='nuselsky_most', name='Nuselský most', owner=OWN_SYND, prestige=7,
         bonus=dict(code='metro_c_link', strength=3, text='Drží metro C nad údolím mezi Pražským povstáním a Vyšehradem; lze ho poškodit a přerušit linku.'),
         zones=[('most', 'Nuselský most', 'w:162054137', 'Nuselský most', 90)]),
    dict(id='pankracke_veze', name='Pankrácké věže', owner=OWN_CLANS, prestige=7,
         bonus=dict(code='sniper', strength=2, text='Výšková stanoviště pro odstřelovače a výhled přes celý jih.'),
         zones=[('city_tower', 'City Tower', 'w:182957682', 'City Tower', 45),
                ('city_empiria', 'City Empiria', 'w:28498966', 'City Empiria', 45)]),
    dict(id='hlavni_nadrazi', name='Hlavní nádraží', owner=OWN_CLANS, prestige=7,
         bonus=dict(code='logistics', strength=2, text='Logistika: rychlejší přesuny metrem a vlakem, posily z okraje.'),
         zones=[('nadrazi', 'Hlavní nádraží', 'w:188824307', 'Praha hlavní nádraží', 80)]),
    dict(id='tancici_dum', name='Tančící dům', owner=OWN_SYND, prestige=4,
         bonus=dict(code='morale', strength=1, text='Malá dominanta: morálka.'),
         zones=[('dum', 'Tančící dům', 'r:6751056', 'Tančící dům', 35)]),
    dict(id='narodni_divadlo', name='Národní divadlo', owner=OWN_SYND, prestige=5,
         bonus=dict(code='morale', strength=1, text='Malá dominanta: morálka a vedlejší úkoly.'),
         zones=[('divadlo', 'Národní divadlo', 'w:7649971', 'Národní divadlo', 50)]),
    dict(id='rudolfinum', name='Rudolfinum', owner=OWN_SYND, prestige=4,
         bonus=dict(code='morale', strength=1, text='Malá dominanta: morálka.'),
         zones=[('rudolfinum', 'Rudolfinum', 'w:30123527', 'Rudolfinum', 50)]),
    dict(id='obecni_dum', name='Obecní dům a Prašná brána', owner=OWN_SYND, prestige=5,
         bonus=dict(code='sugar_center', strength=1, text='Malá dominanta: trochu cukru a morálka.'),
         zones=[('obecni_dum', 'Obecní dům', 'w:27124435', 'Obecní dům', 50),
                ('prasna_brana', 'Prašná brána', 'w:27124370', 'Prašná brána', 30)]),
    dict(id='letiste_tocna', name='Letiště Točná', owner=OWN_PLAYER, prestige=6,
         bonus=dict(code='heli', strength=2, text='Domovská základna: vrtulníky a výsadky.'),
         zones=[('letiste', 'Letiště Točná', 'w:638709403', 'Točná', 250)]),
    # Letiště Václava Havla: Terminál 1 (w), Terminál 2 (relace), věž ŘLP (w, aeroway=tower), křížení ranvejí 12/30 a 06/24
    # (střed zóny = průsečík čar obou ranvejí, 6. prvek `cross` = ref druhé ranveje)
    dict(id='ruzyne', name='Letiště Václava Havla (Ruzyně)', owner=OWN_SYND, prestige=8,
         bonus=dict(code='airbase', strength=3, text='Letecká základna: odemkne bitevní letouny, těžké transportní vrtulníky a průzkumné letouny.'),
         zones=[('t1', 'Terminál 1', 'w:8094707', 'Terminál 1', 90),
                ('t2', 'Terminál 2', 'r:12182622', 'Terminál 2', 90),
                ('vez', 'Řídicí věž', 'w:8094580', 'Řízení letového provozu', 50),
                ('ranvej', 'Ranveje 06/24 a 12/30', 'w:4052652', '', 120, dict(cross='w:90078438'))]),
]

# --- počáteční rozdělení kampaně ---------------------------------------------------------------------------------------
# hráč: jih (Praha 12, Libuš, Kunratice, Šeberov); Syndikát: centrum a sever; Pouštní klany: východ a západ.
START_PLAYER = (P12, LIBUS, KUNRATICE, SEBEROV)
CENTER_XZ = (800.0, -10300.0)      # střed historického centra (Staroměstské náměstí ~ (1174, -10993))
SYND_RADIUS_M = 7500.0             # do této vzdálenosti od středu = centrum (Syndikát)
SYND_NORTH_DZ = -3000.0            # sever: těžiště aspoň 3 km severně od středu a nejdál 8 km do strany
SYND_NORTH_DX = 8000.0

# bonusy dominant pro převod na hru: pořadí a stupnice
SCALE_MIN, SCALE_MAX = 1, 10
