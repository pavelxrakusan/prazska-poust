which = [int(a) for a in sys.argv[1:]] or [1, 2, 3, 4, 5]
TOTAL = 48

def WIDE(d): return rel([10, -45, 32], [0, 40, 0], [7, -32, 34], [0, 45, 2], d, 62, 58)
def ELEV(d): return rel([6, -30, 58], [0, 14, 0], [4, -20, 62], [0, 22, 0], d, 60, 56)
def WIDE2(d): return ELEV(d)
def SIDE(d): return rel([-30, -6, 55], [0, 8, 0], [-24, 4, 58], [0, 14, 0], d, 58, 54)
def FRONT(d): return rel([12, 34, 55], [0, -6, 0], [8, 26, 58], [0, -4, 0], d, 60, 56)
def HERO(d): return rel([-6, -22, 40], [0, 8, 0], [-4, -14, 40], [0, 10, 0], d, 56, 52)
def SIDE_O(d): return rel([-17, -8, 9], [0, 6, 3], [-14, 2, 8], [0, 10, 3], d, 58, 54)
def TOP(d): return rel([0, -6, 80], [0, 18, 0], [0, 4, 100], [0, 26, 0], d, 54, 50)
def LOWB(d): return rel([4, -26, 13], [0, 30, 3], [2, -10, 11], [0, 38, 3], d, 66, 62)
def LOWC(d): return rel([17, -20, 14], [0, 12, 3], [13, -4, 13], [0, 20, 3], d, 64, 60)
def SIDEH(d): return rel([-36, -22, 28], [0, -6, 12], [-30, -6, 30], [0, -2, 14], d, 62, 58)
def LOWF(d): return rel([10, 36, 12], [0, -8, 3], [6, 22, 11], [0, -4, 3], d, 64, 60)
def AIRC(d): return rel([22, -24, 44], [0, -46, 34], [16, -14, 44], [0, -40, 32], d, 60, 56)
def HERO_O(d): return rel([-9, -9, 4], [0, 8, 3], [-7, -5, 4], [0, 10, 3], d, 56, 52)



def finish(R, lms, act, sub):
    """Titulky: act na začátku, landmarky podle (index záběru, text, podtitul), end na posledních 4 dobách."""
    R.title(0.15, 2.9, 'act', act, sub)
    t = [0.0]
    for s in R.d['shots']:
        t.append(t[-1] + s['dur'])
    for (i, text, st) in lms:
        R.title(t[i] + 0.1, t[i + 1] - 0.1, 'landmark', text, st, fi=0.25, fo=0.25)
    R.title(44 * B - 0.02, R.t, 'end', fi=0.4, fo=0.2)
    R.save()


def last(R, env, cam_fn, scene='mapa'):
    """Poslední záběr (mapa) doplní délku na TOTAL dob."""
    used = round(R.t / B)
    n = TOTAL - used
    R.shot(scene, n, env, cam_fn(n * B), title='konec')


def akt1():
    R = Reel(1, 'Dějství I Jižní fronta: svítání a prach, výsadek u Chuchle, Modřany, Libuš',
             63, 'hudba 63 s (nabírání), drop na 9,0 s reelu (72 v hudbě): střih na 9,0 s; bary po 2,25 s')
    for m in ('vysadek', 'hlidka', 'libus'):
        R.scene(m, 'mission', mis=m)
    R.scene('mapa', 'mapa')
    vy = leg(-1960, -1610); hl = leg(-380, -1170); li = leg(1800, -2620)
    mk = lm('modrany_kostel')
    R.shot('mapa', 6, 'dawn', fly([-2500, -2900, 240], [-1700, -1900, 5], [-1700, -2350, 200], [-1089, -1930, 5], 6 * B, 62, 58), title='uvod praha12')
    R.stage('vysadek', 4, 'dawn', vy, -0.35, OWN_FULL, FOE_FULL, WIDE(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 9, None)], title='vysadek siroky')
    R.stage('vysadek', 2, 'dawn', vy, -0.35, OWN_G, FOE_FULL, SIDE_O(2 * B), [(0.3, 1, 0, 12, None)], title='vysadek bok')
    R.stage('vysadek', 4, 'dawn', vy, -0.35, OWN_AIR, FOE_FULL, ELEV(4 * B), [(0.5, 1, 0, 10, None)], title='vysadek vrtulniky')
    R.shot('vysadek', 4, 'day', orbit(mk[0], mk[1], 3.7, 3.2, 170, 115, 55, 38, 8, 54, 48, dur=4 * B), title='lm modrany')
    R.stage('hlidka', 4, 'night', hl, 0.0, OWN_INF[1:], FOE_INF, WIDE2(4 * B), [(1.0, 1, 0, 8, None), (1.8, 1, 1, 9, None)], title='modrany noc')
    R.stage('hlidka', 3, 'day', hl, 0.0, OWN_ARMOR, FOE_ARMOR, SIDE(3 * B), [(0.6, 1, 0, 11, None)], title='modrany tanky')
    R.stage('hlidka', 2, 'day', hl, 0.0, OWN_ARMOR, FOE_ARMOR, FRONT(2 * B), [(0.1, 1, 0, 13, None)], title='modrany zepredu')
    R.stage('libus', 4, 'dusk', li, 0.137, OWN_FULL, FOE_FULL, LOWB(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 9, None)], title='libus siroky')
    R.stage('libus', 2, 'dusk', li, 0.137, OWN_G, FOE_FULL, LOWC(2 * B), [(0.3, 1, 0, 12, None)], title='libus bok')
    R.stage('libus', 3, 'dusk', li, 0.137, OWN_G, FOE_FULL, HERO_O(3 * B), [(0.4, 1, 0, 12, None)], title='libus shora')
    last(R, 'dusk', lambda d: fly([1000, -3100, 230], [1800, -2300, 5], [1700, -3200, 260], [1900, -2400, 10], d, 60, 52))
    finish(R, [(4, 'Kostel Nanebevzetí Panny Marie', 'Praha 12 · Modřany')], 'Dějství I', 'Jižní fronta')


def akt2():
    R = Reel(2, 'Dějství II Benzín: horký den, Písnické doly, Komořany, Točná, palivo a obrana',
             0, 'hudba 0 s (tichá část), drop na 18,0 s reelu (18 v hudbě): nejtvrdší střihy a výbuchy od 18 s')
    for m in ('doly', 'komorany', 'konvoj'):
        R.scene(m, 'mission', mis=m)
    R.scene('mapa', 'mapa')
    do = leg(2990, -1700); ko = leg(-1050, -500); tc = leg(2700, -600)
    kom = [-1000, -300]
    doR = leg(3150, -1540)
    R.shot('mapa', 4, 'noon', fly([2500, -2600, 220], [3150, -1700, 5], [2700, -2300, 180], [3150, -1600, 5], 4 * B, 62, 56), title='uvod doly')
    R.stage('doly', 4, 'noon', do, 1.33, OWN_ARMOR, FOE_ARMOR, LOWB(4 * B), [(0.6, 1, 0, 11, None), (1.7, 1, 1, 12, None)],
            extra=[boomat(0.8, doR[0], doR[1], 20)], title='doly tanky')
    R.stage('doly', 2, 'noon', do, 1.33, OWN_G, FOE_ARMOR, LOWF(2 * B), [(0.2, 1, 0, 12, None)], title='doly zepredu')
    R.stage('komorany', 4, 'gold', ko, -1.07, OWN_ARMOR, FOE_INF, LOWB(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 9, None)], title='komorany siroky')
    R.stage('komorany', 2, 'day', ko, -1.07, OWN_INF[1:], FOE_INF, HERO(2 * B), [(0.3, 1, 0, 11, None)], title='komorany pesaci')
    R.shot('mapa', 4, 'day', fly([-1500, -900, 200], [-1000, -400, 8], [-1500, -150, 150], [-1000, -450, 10], 4 * B, 58, 54), title='lm komorany')
    R.stage('konvoj', 4, 'day', tc, 3.28, OWN_AIR, FOE_AIR, ELEV(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 10, None)], title='konvoj vrtulniky')
    R.stage('konvoj', 3, 'dusk', tc, 3.28, OWN_G, FOE_AIR, LOWB(3 * B), [(0.3, 1, 0, 12, None)], title='konvoj bok')
    R.stage('doly', 3, 'dusk', do, 1.33, OWN_ARMOR, FOE_ARMOR, LOWF(3 * B), [(0.4, 1, 0, 12, None)],
            extra=[boomat(0.3, doR[0], doR[1], 24), boomat(1.0, doR[0] + 40, doR[1] - 30, 18)], title='doly shora')
    R.stage('doly', 4, 'dusk', do, 1.33, OWN_FULL, FOE_ARMOR, LOWB(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 9, None)],
            extra=[boomat(0.6, doR[0], doR[1], 22)], title='doly dusk siroky')
    R.stage('konvoj', 3, 'dusk', tc, 3.28, OWN_G, FOE_AIR, LOWC(3 * B), [(0.4, 1, 0, 12, None)], title='konvoj shora')
    R.stage('komorany', 4, 'dusk', ko, -1.07, OWN_FULL, FOE_FULL, LOWB(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 9, None)], title='komorany dusk')
    last(R, 'dusk', lambda d: fly([-1500, -700, 220], [-1000, -300, 10], [-1900, -1100, 260], [-1100, -400, 20], d, 60, 52))
    finish(R, [(1, 'Písnické doly', 'Praha 12 · Písnice'), (5, 'Komořanský průmysl', 'Praha 12 · Komořany')], 'Dějství II', 'Benzín')


def akt3():
    R = Reel(3, 'Dějství III Bitva o Prahu: bouře, Kamýk, Modřany, předmostí, kostel v dešti',
             36, 'hudba 36 s (plná energie od začátku); bary po 2,25 s')
    R.scene('zasobovani', 'mission', mis='zasobovani')
    po = leg(-1050, -500); bi = leg(-380, -1170)
    mk = lm('modrany_kostel')
    R.shot('zasobovani', 4, 'storm', fly([-1800, -2700, 230], [-1000, -2100, 5], [-1300, -3300, 260], [-700, -2300, 10], 4 * B, 62, 58), title='uvod bourka')
    R.stage('zasobovani', 4, 'storm', po, -1.64, OWN_FULL, FOE_FULL, LOWB(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 9, None)], title='posadka siroky')
    R.stage('zasobovani', 2, 'storm', po, -1.64, OWN_INF[1:], FOE_INF, LOWB(2 * B), [(0.3, 1, 0, 11, None)], title='posadka pesaci')
    R.stage('zasobovani', 4, 'storm', bi, 0.0, OWN_ARMOR, FOE_ARMOR, LOWB(4 * B), [(0.6, 1, 0, 11, None), (1.7, 1, 1, 12, None)], title='bitva tanky')
    R.stage('zasobovani', 2, 'storm', po, -1.64, OWN_ARMOR, FOE_ARMOR, LOWC(2 * B), [(0.3, 1, 0, 12, None)], title='bitva shora')
    R.stage('zasobovani', 4, 'storm', bi, 0.0, OWN_ARMOR, FOE_INF, LOWB(4 * B), [(0.5, 1, 0, 11, None), (1.5, 1, 1, 10, None)], title='bitva arty')
    R.shot('zasobovani', 4, 'storm', orbit(mk[0], mk[1], 2.2, 1.7, 160, 110, 50, 35, 8, 54, 48, dur=4 * B), title='lm kostel bourka')
    R.stage('zasobovani', 3, 'storm', po, -1.64, OWN_AIR, FOE_AIR, SIDEH(3 * B), [(0.5, 1, 0, 10, None), (1.2, 1, 1, 10, None)], title='bitva vrtulniky')
    R.stage('zasobovani', 2, 'storm', po, -1.64, OWN_G, FOE_INF, LOWC(2 * B), [(0.1, 1, 0, 13, None)], title='bitva exploze')
    R.stage('zasobovani', 4, 'storm', po, -1.64, OWN_G, FOE_FULL, LOWC(4 * B), [(0.4, 1, 0, 12, None), (1.4, 1, 1, 10, None)], title='posadka bok')
    R.stage('zasobovani', 4, 'storm', po, -1.64, OWN_FULL, FOE_FULL, LOWB(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 9, None)], title='posadka siroky2')
    last(R, 'storm', lambda d: fly([-1200, -1900, 230], [-300, -2800, 5], [-1600, -2200, 270], [-300, -2900, 20], d, 60, 52), 'zasobovani')
    finish(R, [(6, 'Kostel Nanebevzetí Panny Marie', 'Praha 12 · Modřany')], 'Dějství III', 'Bitva o Prahu')


def akt4():
    R = Reel(4, 'Dějství IV Podzemí: noc, trasa D metra, Pankrác, Nuselský most, Vyšehrad (vše ve scénách misí kvůli nočnímu světlu)',
             56.25, 'hudba 56,25 s (střední intenzita), drop na 15,75 s reelu (72 v hudbě)')
    for m in ('d_pankrac', 'd_nusle', 'd_vysehrad'):
        R.scene(m, 'mission', mis=m)
    pa = [2050, -6745]; nu = [1700, -7680]; vs = [1320, -7960]
    nm = lm('nuselsky_most'); ctw = lm('city_tower'); vy = lm('vysehrad')
    R.shot('d_pankrac', 4, 'night', fly([900, -7000, 230], [1700, -6800, 20], [1300, -7400, 250], [1700, -6800, 30], 4 * B, 62, 58), title='uvod noc pankrac')
    R.stage('d_pankrac', 3, 'night', pa, 3.14, OWN_INF[1:], FOE_INF, rel([0, -4, 110], [0, 2, 0], [0, -2, 90], [0, 2, 0], 3 * B, 64, 60),
            [(0.3, 1, 0, 8, None)], setup=[dict(op='js', code='if(typeof MET!=="undefined")MET.ug=true;')], title='metro podzemi')
    R.stage('d_pankrac', 4, 'night', pa, 3.14, OWN_ARMOR, FOE_INF, LOWB(4 * B), [(0.6, 1, 0, 11, None), (1.7, 1, 1, 12, None)], title='pankrac tanky')
    R.shot('d_nusle', 4, 'night', orbit(nm[0], nm[1], 1.35, 1.8, 330, 250, 110, 85, 22, 56, 50, dur=4 * B), title='lm nuselsky most')
    R.stage('d_pankrac', 4, 'night', [pa[0] + 110, pa[1] + 40], 3.14, OWN_ARMOR, FOE_INF, LOWC(4 * B), [(0.5, 1, 0, 11, None), (1.5, 1, 1, 10, None)], title='pankrac boj')
    R.stage('d_pankrac', 2, 'night', pa, 3.14, OWN_INF[1:], FOE_INF, LOWF(2 * B), [(0.3, 1, 0, 11, None)], title='pankrac pesaci')
    R.shot('d_pankrac', 4, 'night', orbit(ctw[0], ctw[1], 3.6, 3.1, 500, 380, 90, 110, 90, 58, 50, dur=4 * B), title='lm city tower')
    R.stage('d_pankrac', 2, 'night', pa, 3.14, OWN_INF[1:], FOE_INF, LOWC(2 * B), [(0.1, 1, 0, 13, None)], title='pankrac exploze')
    R.stage('d_pankrac', 2, 'night', pa, 3.14, OWN_ARMOR, FOE_INF, LOWC(2 * B), [(0.3, 1, 0, 12, None)], title='pankrac shora')
    R.stage('d_vysehrad', 4, 'night', vs, -2.51, OWN_G, FOE_FULL, HERO(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 9, None)], title='vysehrad boj')
    R.shot('mapa', 4, 'night', orbit(vy[0], vy[1], 0.9, 1.4, 330, 250, 100, 70, 30, 56, 50, dur=4 * B), title='lm vysehrad')
    last(R, 'night', lambda d: fly([200, -7500, 230], [1000, -8200, 5], [600, -8900, 270], [1000, -8300, 20], d, 60, 52), 'd_vysehrad')
    finish(R, [(3, 'Nuselský most', 'Praha 4 · Nusle'), (6, 'City Tower', 'Praha 4 · Pankrác'), (10, 'Vyšehrad', 'Praha 2 · Vyšehrad')], 'Dějství IV', 'Podzemí')


def akt5():
    R = Reel(5, 'Dějství V Srdce Prahy: zlatá hodina, Žižkovský vysílač, Národní muzeum, Staroměstské náměstí, Týn, Karlův most, Hrad',
             72, 'hudba 72 s (drop hned na 0 s, plná energie); bary po 2,25 s')
    for m in ('s_vysilac', 's_orloj', 's_hrad'):
        R.scene(m, 'mission', mis=m)
    R.scene('mapa', 'mapa')
    vyl = lm('zizkov_vysilac'); ty = lm('tyn'); km = lm('karluv_most'); hr = lm('hrad_katedrala'); nm = lm('narodni_muzeum')
    R.shot('mapa', 4, 'gold', fly([1800, -9300, 300], [2600, -10300, 20], [1600, -9500, 260], [2500, -10400, 30], 4 * B, 64, 58), title='uvod zizkov')
    R.shot('mapa', 4, 'gold', orbit(vyl[0], vyl[1], 2.4, 2.9, 380, 300, 40, 60, 140, 58, 52, dur=4 * B), title='lm vysilac')
    R.shot('mapa', 4, 'gold', orbit(vyl[0], vyl[1], 4.2, 5.0, 330, 270, 60, 90, 110, 62, 56, dur=4 * B), title='vysilac zespodu')
    R.shot('mapa', 3, 'gold', orbit(nm[0], nm[1], 1.0, 1.5, 330, 260, 80, 70, 35, 58, 52, dur=3 * B), title='lm muzeum')
    R.stage('s_orloj', 4, 'gold', [1215, -10995], 0.0, OWN_G, FOE_INF, LOWB(4 * B), [(0.5, 1, 0, 11, None), (1.5, 1, 1, 10, None)], title='orloj boj')
    R.stage('s_orloj', 2, 'gold', [1215, -10995], 0.0, OWN_G, FOE_INF, FRONT(2 * B), [(0.1, 1, 0, 13, None)], title='orloj exploze')
    R.shot('mapa', 4, 'gold', orbit(ty[0], ty[1], 3.6, 3.1, 300, 220, 80, 60, 50, 58, 52, dur=4 * B), title='lm tyn')
    R.shot('mapa', 3, 'gold', orbit(ty[0], ty[1], 0.4, 1.1, 480, 420, 190, 150, 30, 58, 52, dur=3 * B), title='staré město')
    R.shot('mapa', 4, 'gold', orbit(km[0], km[1], 4.2, 3.7, 330, 230, 50, 40, 25, 58, 52, dur=4 * B), title='lm karluv most')
    R.stage('s_hrad', 4, 'gold', [-190, -11560], 3.14159, OWN_FULL, FOE_FULL, LOWB(4 * B), [(0.5, 1, 0, 10, None), (1.4, 1, 1, 9, None)], title='hrad boj')
    R.stage('s_hrad', 2, 'gold', [-190, -11560], 3.14159, OWN_ARMOR, FOE_FULL, SIDE(2 * B), [(0.3, 1, 0, 12, None)], title='hrad bok')
    R.shot('mapa', 4, 'gold', orbit(hr[0], hr[1], 0.4, 0.9, 450, 340, 110, 85, 60, 60, 54, dur=4 * B), title='lm hrad')
    last(R, 'gold', lambda d: fly([-900, -12000, 300], [-200, -11500, 20], [-1200, -11700, 330], [-200, -11560, 40], d, 60, 52))
    finish(R, [(1, 'Žižkovský vysílač', 'Praha 3 · Žižkov'), (3, 'Národní muzeum', 'Praha 1 · Nové Město'), (6, 'Staroměstská radnice a Týn', 'Praha 1 · Staré Město'), (8, 'Karlův most', 'Praha 1 · Malá Strana'), (11, 'Pražský hrad', 'Praha 1 · Hradčany')], 'Dějství V', 'Srdce Prahy')


for n in which:
    globals()['akt%d' % n]()
