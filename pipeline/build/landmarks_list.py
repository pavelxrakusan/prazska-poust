"""Seznam pražských dominant pro věrné 3D modely (beta2/data/landmarks/).

Každá položka:
  id       krátký identifikátor (jméno souboru GLB)
  name     český název
  lon, lat referenční bod WGS84 (střed objektu; test: model leží do ~30 m od bodu)
  r        poloměr výřezu v metrech (kolem bodu; všechno, co do něj spadá, se bere jako součást dominanty)
  parts    volitelně další body výřezu [(lon, lat, r), ...] (areál z více částí, např. Karlův most s věžemi)
  height   očekávaná výška nejvyššího bodu nad terénem (m) pro test, None = netestuje se
  budget   rozpočet trojúhelníků LOD0
  osm      volitelně klíčová slova jmen OSM (malými písmeny), podle nichž se ověří poloha a vybere zdroj B
  src      'auto' (vybere se lepší z A/B), 'A' (IPR I3S), 'B' (OSM)
  group    'centrum' | 'pankrac' | 'domov' (domácí výřez Modřany/Točná)
  bridge   True = most: zdroj A bere i vrstvu IPR „Mosty 3D“ (Budovy_3D_WSL2), zdroj B se nestaví
  min_cover   volitelně nejmenší podíl půdorysu budovy RÚIAN pod modelem, aby se nahradila (výchozí 0,5)
  ipr_layers  volitelně vrstvy IPR (výchozí ['budovy'] + ['mosty'] u mostů)
  src='C'     vlastní model (tools/blender/dominanty, pack_lm.py); pipeline/build/landmarks.py ho nepřestaví.
              Dnes jsou vlastní modely všechny dominanty (manifest má src C), A/B zůstává jako původní zdroj.
              lon/lat = origin modelu (pack_lm.py), budget = BUDGET z tools/blender/dominanty/<id>.py.
  no_ruian    True = model nestojí na budově RÚIAN (pomník, metronom), seznam nahrazovaných smí být prázdný
  height_tol  volitelně tolerance testu výšky (výchozí 0,1)

Pražský hrad je rozdělený na dva GLB s jedním zdrojem: hrad (areál, A) a hrad_katedrala (B).
Výšky (zdroje veřejné, zaokrouhlené): katedrála sv. Víta hlavní věž 96,5 m; Žižkovský vysílač 216 m;
Petřínská rozhledna 63,5 m; Týnský chrám 80 m; Staroměstská radnice věž 69,5 m; Vyšehradská bazilika 58 m;
Národní muzeum (kopule) ~70 m; City Tower 109 m; City Empiria 104 m; hotel International 88 m.
Radnice a Národní muzeum výšku netestují: fotogrammetrický model IPR nemá horní část věže/kopule (54 m, 62 m),
OSM je tam neúplné.
"""

LANDMARKS = [
    # --- Pražský hrad a Hradčany
    dict(id='hrad_katedrala', name='Katedrála sv. Víta, Václava a Vojtěcha (Pražský hrad)', lon=14.40045, lat=50.09085, r=64,
         height=96.5, budget=150000, osm=['katedrála svatého víta', 'katedrála sv. víta'], src='B', group='centrum', only_zone='prazsky_hrad.katedrala'),   # OSM: pilíře, věže, vížky (IPR ji má hladkou a bez věží)
    dict(id='hrad', name='Pražský hrad (Starý královský palác, bazilika sv. Jiří, Zlatá ulička a další budovy areálu)',
         lon=14.40045, lat=50.09085, r=95,
         parts=[(14.3985, 50.0905, 110), (14.4030, 50.0912, 95), (14.4048, 50.0920, 45)],
         height=None, budget=150000, osm=['první nádvoří', 'starý královský palác'], src='A', group='centrum',
         exclude_zone='prazsky_hrad.katedrala'),   # areál z IPR (střechy), katedrála se vyřízne podle půdorysu a je zvlášť (hrad_katedrala)
    dict(id='strahov', name='Strahovský klášter', lon=14.38935, lat=50.08640, r=75, height=None, budget=45000,
         osm=['strahovský klášter', 'nanebevzetí panny marie'], src='auto', group='centrum'),
    dict(id='loreta', name='Loreta', lon=14.39183, lat=50.08932, r=40, height=None, budget=25000,
         osm=['loreta'], src='auto', group='centrum'),
    dict(id='mikulas_ms', name='Chrám sv. Mikuláše (Malá Strana)', lon=14.40303, lat=50.08801, r=45, height=None,
         budget=40000, osm=['svatý mikuláš', 'svatomikulášská'], src='auto', group='centrum'),
    dict(id='petrin', name='Petřínská rozhledna', lon=14.39509, lat=50.08351, r=16, height=63.5, budget=25000,
         osm=['petřínská rozhledna'], src='B', group='centrum'),   # IPR rozhlednu (ocelová příhradová) nemá
    # --- Karlův most
    dict(id='karluv_most', name='Karlův most s Malostranskou a Staroměstskou mosteckou věží', lon=14.41022, lat=50.08672,
         r=28, parts=[(14.40685, 50.08730, 28), (14.40797, 50.08711, 28), (14.40910, 50.08691, 28),
                      (14.41022, 50.08672, 28), (14.41134, 50.08653, 28), (14.41247, 50.08633, 28),
                      (14.41359, 50.08614, 28)],
         height=None, budget=60000, osm=['karlův most', 'mostecká věž'], src='A', group='centrum', bridge=True),
    # --- Staré a Nové Město
    dict(id='tyn', name='Týnský chrám', lon=14.42255, lat=50.08765, r=40, height=80.0, budget=60000,
         osm=['matky boží před týnem'], src='B', group='centrum'),
    dict(id='radnice', name='Staroměstská radnice s orlojem', lon=14.42070, lat=50.08700, r=35, height=None,
         budget=60000, osm=['staroměstská radnice'], src='A', group='centrum'),   # OSM má věž s orlojem (59 m), ale střecha plave nad chybějícím dříkem; IPR dřík má, bez špice (54 m)
    dict(id='mikulas_so', name='Kostel sv. Mikuláše (Staré Město)', lon=14.41991, lat=50.08791, r=30, height=None,
         budget=30000, osm=['svatý mikuláš'], src='auto', group='centrum'),
    dict(id='obecni_dum', name='Obecní dům a Prašná brána', lon=14.42775, lat=50.08750, r=20,
         parts=[(14.42775, 50.08775, 40), (14.42775, 50.08726, 15)], height=None, budget=60000,
         osm=['obecní dům', 'prašná brána'], src='A', group='centrum'),   # v IPR jedna budova
    dict(id='rudolfinum', name='Rudolfinum', lon=14.41530, lat=50.08990, r=60, height=None, budget=60000,
         osm=['rudolfinum'], src='auto', group='centrum'),
    dict(id='narodni_divadlo', name='Národní divadlo', lon=14.41354, lat=50.08080, r=45, height=None, budget=60000,
         osm=['národní divadlo'], src='auto', group='centrum'),
    dict(id='tancici_dum', name='Tančící dům', lon=14.41400, lat=50.07545, r=22, height=None, budget=25000,
         osm=['tančící dům'], src='auto', group='centrum'),
    dict(id='emauzy', name='Emauzy (klášter Na Slovanech)', lon=14.41757, lat=50.07238, r=65, height=None,
         budget=60000, osm=['emauzy', 'na slovanech'], src='auto', group='centrum'),
    dict(id='narodni_muzeum', name='Národní muzeum (historická a nová budova)', lon=14.43088, lat=50.07896, r=70,
         parts=[(14.43206, 50.07995, 50)], height=None, budget=60000, osm=['národní muzeum'], src='A',
         group='centrum'),   # IPR bez špice kopule (62 m), OSM neúplné
    dict(id='hlavni_nadrazi', name='Hlavní nádraží (Fantova budova)', lon=14.43530, lat=50.08300, r=60, height=None,
         budget=60000, osm=['fantova budova', 'hlavní nádraží'], src='auto', group='centrum'),
    dict(id='ludmila', name='Kostel sv. Ludmily (náměstí Míru)', lon=14.43719, lat=50.07547, r=35, height=60.0,
         budget=40000, osm=['svaté ludmily', 'sv. ludmily'], src='auto', group='centrum'),
    dict(id='srdce_pane', name='Kostel Nejsvětějšího Srdce Páně (Jiřího z Poděbrad)', lon=14.45041, lat=50.07801,
         r=40, height=None, budget=25000, osm=['nejsvětějšího srdce páně'], src='auto', group='centrum'),
    dict(id='vitkov', name='Národní památník na Vítkově', lon=14.45008, lat=50.08854, r=60, height=None,
         budget=25000, osm=['národní památník na vítkově'], src='A', group='centrum'),
    dict(id='zizkov_vysilac', name='Žižkovský vysílač', lon=14.45105, lat=50.08085, r=22, height=216.0, budget=30000,
         osm=['žižkovský vysílač', 'televizní vysílač'], src='A', group='centrum'),
    dict(id='veletrzni', name='Veletržní palác', lon=14.43233, lat=50.10115, r=60, height=None, budget=30000,
         osm=['veletržní palác'], src='auto', group='centrum'),
    dict(id='international', name='Hotel International (Dejvice)', lon=14.39327, lat=50.10937, r=55, height=88.0,
         budget=40000, osm=['international'], src='B', group='centrum'),
    dict(id='smichov_vaclav', name='Kostel sv. Václava (Smíchov)', lon=14.40454, lat=50.07339, r=40, height=None,
         budget=30000, osm=['svatý václav'], src='auto', group='centrum'),
    dict(id='karlin_cyril', name='Kostel sv. Cyrila a Metoděje (Karlín)', lon=14.44808, lat=50.09129, r=40,
         height=None, budget=40000, osm=['svatý cyril a metoděj'], src='auto', group='centrum'),
    # --- Vyšehrad, Nusle, Pankrác
    dict(id='vysehrad', name='Vyšehrad: bazilika sv. Petra a Pavla', lon=14.41788, lat=50.06444, r=45, height=58.0,
         budget=45000, osm=['svatý petr a pavel'], src='B', group='centrum'),
    dict(id='nuselsky_most', name='Nuselský most', lon=14.43039, lat=50.06589, r=60,
         parts=[(14.4302, 50.0680, 60), (14.4306, 50.0638, 60)], height=None, budget=25000,
         osm=['nuselský most'], src='A', group='pankrac', bridge=True,
         ipr_layers=['mosty']),
    dict(id='kongresove_centrum', name='Kongresové centrum Praha', lon=14.42837, lat=50.06206, r=90, height=None,
         budget=30000, osm=['kongresové centrum'], src='A', group='pankrac'),
    dict(id='city_tower', name='City Tower (Pankrác)', lon=14.43617, lat=50.05035, r=40, height=109.0, budget=20000,
         osm=['city tower'], src='A', group='pankrac'),
    dict(id='city_empiria', name='City Empiria (Pankrác)', lon=14.43919, lat=50.05022, r=35, height=104.0, height_tol=0.12,
         budget=25000, osm=['city empiria'], src='A', group='pankrac'),   # vlastní model: nejvyšší bod = stožár antén nad střechou ve 104 m (~116 m)
    # --- Letiště Václava Havla (Ruzyně): Terminál 1, Terminál 2, řídicí věž (ranveje a prsty se nemodelují)
    dict(id='ruzyne', name='Letiště Václava Havla (Ruzyně): Terminál 1 a 2, řídicí věž', lon=14.26694, lat=50.10615, r=40,
         parts=[(14.26803, 50.10835, 115), (14.26611, 50.10481, 105), (14.26878, 50.11023, 80), (14.26557, 50.10873, 80),
                (14.26329, 50.10643, 80)], height=None, budget=60000, min_cover=0.25,
         osm=['terminál 1', 'terminál 2', 'řízení letového provozu'], src='B', group='centrum'),   # IPR 3D letiště nepokrývá
    # --- domácí výřez (Praha 12, Točná)
    dict(id='modrany_kostel', name='Kostel Nanebevzetí Panny Marie (Modřany)', lon=14.40697, lat=50.00400, r=25,
         height=None, budget=15000, osm=['nanebevzetí panny marie'], src='auto', group='domov'),
    dict(id='tocna_hangar', name='Letiště Točná: hangár', lon=14.42525, lat=49.98666, r=40, height=None,
         budget=6000, osm=['hangar'], src='auto', group='domov'),
    # --- vlastní modely (tools/blender/dominanty, jen src C; pipeline/build/landmarks.py je nepřestaví)
    dict(id='metronom_letna', no_ruian=True, name='Metronom na Letné', lon=14.4157794, lat=50.0949616, r=85, height=None,
         budget=8000, osm=[], src='C', group='centrum'),
    dict(id='stadion_viktoria', name='Stadion FK Viktoria Žižkov', lon=14.4445747, lat=50.0839197, r=80, height=None,
         budget=15000, osm=[], src='C', group='centrum'),
    dict(id='stadion_juliska', name='Stadion Juliska', lon=14.3875331, lat=50.1117001, r=120, height=None,
         budget=15000, osm=[], src='C', group='centrum'),
    dict(id='stadion_dolicek', name='Ďolíček', lon=14.454054, lat=50.0669363, r=85, height=None,
         budget=15000, osm=[], src='C', group='centrum'),
    dict(id='stadion_strahov', name='Velký strahovský stadion', lon=14.3877752, lat=50.0804896, r=214, height=None,
         budget=20000, osm=[], src='C', group='centrum'),
    dict(id='stadion_eden', name='Fortuna Arena (Eden)', lon=14.4714983, lat=50.067456, r=102, height=None,
         budget=15000, osm=[], src='C', group='centrum'),
    dict(id='stadion_letna', name='epet ARENA (Letná)', lon=14.4158308, lat=50.0997973, r=108, height=None,
         budget=15000, osm=[], src='C', group='centrum'),
    dict(id='svaty_vaclav', no_ruian=True, name='Pomník svatého Václava', lon=14.4297274, lat=50.0797773, r=9, height=None,
         budget=15000, osm=[], src='C', group='centrum'),
    dict(id='vaclavske_namesti_z', name='Václavské náměstí – západní strana', lon=14.4265016, lat=50.0820947, r=367, height=None,
         budget=60000, osm=[], src='C', group='centrum'),
    dict(id='vaclavske_namesti', name='Václavské náměstí', lon=14.4265016, lat=50.0820947, r=340, height=None,
         budget=60000, osm=[], src='C', group='centrum'),
    dict(id='staromestske_namesti', name='Staroměstské náměstí', lon=14.4210177, lat=50.0874968, r=152, height=None,
         budget=45000, osm=[], src='C', group='centrum'),
    dict(id='vodarna_podoli', name='Podolská vodárna', lon=14.4198625, lat=50.0564229, r=66, height=None,
         budget=20000, osm=[], src='C', group='centrum'),
    dict(id='vysehrad_hradby', name='Vyšehrad: skála, hradby a brány', lon=14.4197193, lat=50.0634232, r=374, height=None,
         budget=60000, osm=[], src='C', group='centrum'),
]


def by_id(lid):
    for d in LANDMARKS:
        if d['id'] == lid:
            return d
    raise KeyError(lid)


def circles(d):
    """Všechny kruhy výřezu (lon, lat, r) dominanty."""
    return [(d['lon'], d['lat'], d['r'])] + list(d.get('parts') or [])
