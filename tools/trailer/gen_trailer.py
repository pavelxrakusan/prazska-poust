"""Generátor scénáře filmového traileru v2 (2026-12-31, návrh docs/plans/2026-12-31-trailer-v2-design.md; v1 z 2026-12-30): tools/trailer/reels/trailer.json.

    python3 tools/trailer/gen_trailer.py

Plán docs/plans/2026-12-30-trailer-cinematic-plan.md (Task 2), návrh docs/plans/2026-12-30-trailer-cinematic-design.md.
JSON je výstup, ručně se do něj nezasahuje (měň tento soubor a spusť znovu).

Master je čtverec 1920x1920. Podstatné je ve středovém čtverci 1080x1080 (9:16 a 16:9 ořezy jsou jeho výřezy, 4:5 ořez je 1536x1920).
Svislá i vodorovná zorná pole jsou proto stejná: dominanta musí být ve středních ~56 % obrazu.
Souřadnice kamer jsou jako v reelech: svět W2 (S-JTSK), [x, z, výška nad terénem]; u záběrů s "rel" odsazení od jednotky.

Rytmus v2: délky záběrů jsou násobky 9 snímků (půldoba při 100 BPM), ale záběry mají 6-10 jednotek (1,8-3 s), žádné střihy po 9 snímcích.
Osnova: Praha, Hrozba (bouře a červ), karty výhod, Ruzyně, válka, finále (~75 s).
Každý záběr má "act" (1-3) a "titles" [{style, text, sub, t0, t1}] s časy od začátku záběru; stejné titulky v absolutním čase jsou i v "titles" celého reelu
(tak je čte capture.py). Styl "perk" (karta výhody v2): kick = dominanta, text = výhoda, sub = ZCODES[code].d(strength); titulek smí trvat i přes další záběr ("span"). Styl "bonus" (v1): text = ZCODES[code].n, sub = ZCODES[code].d(strength), hodnoty počítá node přímo z js/37-zony.js
a z data/strategy/landmarks_zones.json (nic ručně, hlídá tools/trailer/test_trailer.py).
"""
import json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import gen_reely_v2 as G          # noqa: E402  (pomocníci: orbit, line, rel, stage_js, fight_js, hero_cam, air_cam, SPOT, lmo ...)

FPS = 30
U = 9                              # snímků na jednotku střihu
OUT = os.path.join(HERE, 'reels', 'trailer.json')

# ---------- data zón a ZCODES ----------
ZONES = json.load(open(os.path.join(ROOT, 'data', 'strategy', 'landmarks_zones.json'), encoding='utf-8'))
ZL = {L['id']: L for L in ZONES['landmarks']}


def zcodes_text(pairs):
    """{code: {strength: [n, d(strength)]}} z bloku var ZCODES v js/37-zony.js, spočteno v node (stejný kód jako ve hře)."""
    src = open(os.path.join(ROOT, 'js', '37-zony.js'), encoding='utf-8').read()
    i = src.index('var ZCODES={')
    j = src.index('\n};', i) + 3
    prog = src[i:j] + "\nconst P=%s,o={};P.forEach(p=>{o[p[0]]=o[p[0]]||{};o[p[0]][p[1]]=[ZCODES[p[0]].n,ZCODES[p[0]].d(p[1])];});console.log(JSON.stringify(o));" % json.dumps(pairs)
    r = subprocess.run(['node', '-'], input=prog, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def bonus_title(zid, kick, **kw):
    """Titulek bonusu zóny dominanty zid (id v landmarks_zones.json): text = název bonusu, sub = popis podle síly."""
    L = ZL[zid]
    code, st = L['bonus']['code'], L['bonus']['strength']
    n, d = ZC[code][str(st)]
    t = dict(style='bonus', text=n, sub=d, kick=kick, lm=zid, code=code, strength=st)
    t.update(kw)
    return t


_pairs = sorted({(L['bonus']['code'], L['bonus']['strength']) for L in ZONES['landmarks']})
ZC = zcodes_text([list(p) for p in _pairs])

# ---------- scény ----------
SCENES = dict(G.SCENES)
SCENES['bitva_v'] = {'kind': 'skirmish', 'win': [2900, -10400, 2000]}      # Žižkov a Vítkov
SCENES['bitva_ruz'] = {'kind': 'skirmish', 'win': [-10100, -14700, 2000]}      # Letiště Ruzyně
SCENES['bitva_vys'] = {'kind': 'skirmish', 'win': [700, -9500, 2000]}      # Vyšehrad
STORM = {'doy': 172, 'tod': .60, 'sand': 1.0}
COLD = {'doy': 172, 'tod': .5, 'sand': .45}
MORN, GOLD, DUSK, DAWN, NIGHT, DAY = {'doy': 172, 'tod': .30, 'sand': 0.0}, G.GOLD, G.DUSK, G.DAWN, G.NIGHT, G.DAY

# ---------- společné úryvky js ----------
# po předchozím záběru ve stejné stránce zmizí postavené jednotky a budovy (bez výbuchů a vraků), první volání si zapamatuje poslední id hry
CLEAN = ("if(typeof worm!=='undefined'){if(worm.on){worm.on=false;worm.life=0;worm.grp.visible=false;}worm.warn=0;if(worm.ring)worm.ring.visible=false;nextWorm=1e9;}"
         "if(typeof bloomPass!=='undefined'&&bloomPass)bloomPass.strength=.78;{const g=window.__game;if(window.__base0===undefined)window.__base0=Math.max(...g.ents.map(e=>e.id));"
         "g.ents.forEach(e=>{if(e.id>window.__base0&&!e.dead){e.dead=true;if(e.b&&typeof markDyn==='function')markDyn(e,-1);scene.remove(e.mesh);ugFree(e.mesh);}});}")
# kruhy zón: záznam je jinak skrývá (PRIME_JS), tady se vrací/skrývají přes vlastnost materiálu
RING_ON = "if(typeof ZON!=='undefined'&&ZON.mesh)Object.defineProperty(ZON.mesh.material,'visible',{get:()=>true,set:()=>{},configurable:true});"
RING_OFF = "if(typeof ZON!=='undefined'&&ZON.mesh)Object.defineProperty(ZON.mesh.material,'visible',{get:()=>false,set:()=>{},configurable:true});"


def A(t, code):
    return G.act_js(t, code)


def pre(ring=False):
    return CLEAN + (RING_ON if ring else RING_OFF)


# ---------- sestavení ----------
class T(G.Reel):
    def __init__(self):
        G.Reel.__init__(self, 'trailer', G.music(12.0, 2.0), ss=1, mb=1)
        self.act = 1

    def add(self, sid, scene, u, cam, env_, titles=None, **kw):
        """u = délka v jednotkách po 9 snímcích; titles = seznam titulků (t0 = odsazení od začátku, t1 = odsazení od konce záběru)."""
        frames = u * U
        dur = frames / float(FPS)
        sh = {'id': sid, 'title': kw.pop('note', sid), 'scene': scene, 'act': self.act, 'dur': round(dur, 4), 'cut': kw.pop('cut', 'hard'), 'env': env_, 'cam': cam, 'ease': kw.pop('ease', 'lin')}
        sh.update(kw)
        sh['titles'] = []
        for T_ in (titles or []):
            T_ = dict(T_)
            a = round(T_.pop('t0', .15), 3)
            sp = T_.get('span', 0)
            b = round(dur - T_.pop('t1', .1), 3)
            T_.update(t0=a, t1=b)
            sh['titles'].append(T_)       # záběrový titulek končí s záběrem, celoreelový se protáhne o "span" do dalšího záběru
            self.titles.append(dict(T_, t0=round(self.t + a, 3), t1=round(self.t + b + sp, 3)))
        self.shots.append(sh)
        self.t += dur
        return sh

    def dump(self):
        cfg = {'fps': FPS, 'ss': self.ss, 'mb': self.mb, 'hide_star': True, 'music': self.music, 'scenes': SCENES, 'titles': self.titles, 'shots': self.shots}
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
        n = sum(int(round(s['dur'] * FPS)) for s in self.shots)
        print('trailer: %d záběrů, %d snímků = %.1f s -> %s' % (len(self.shots), n, n / float(FPS), OUT))


def lm_title(text, sub, ids, **kw):
    d = G.landmark(text, sub, t0=.18, t1=.12)
    d['lm'] = list(ids)
    d.update(kw)
    return d


def center(*ids):
    """Střed dominant (W2)."""
    p = [G.lmo(i) for i in ids]
    return sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)


def zone_area(zid, area):
    for z in ZL[zid]['zones']:
        if z['id'] == zid + '.' + area:
            return z['center'][0], z['center'][1], z['radius']
    raise KeyError(zid + '.' + area)


ZUNITS = [['tank', 0, 0, 0], ['soldier', 0, 5, 6], ['soldier', 0, 5, -6], ['soldier', 0, -3, 9], ['soldier', 0, -4, -9], ['rocket', 0, -8, 0]]


PERKS = {   # dominanta -> titulek výhody (velký řádek); účinek (sub) se bere ze ZCODES
    'zizkov_vysilac': 'Vidíš celé bojiště',
    'vitkov': 'Delší dostřel z výšiny',
    'vysehrad': 'Pevnost drží',
    'karluv_most': 'Rychlý přechod Vltavy',
    'staromestske_namesti': 'Víc cukru z města',
    'prazsky_hrad': 'Celá armáda silnější',
    'ruzyne': 'Letiště ti otevře nebe',
}


KICKN = {'vitkov': 'Vítkov', 'ruzyne': 'Letiště Ruzyně'}   # kratší jména dominant pro kick


def perk_title(zid, span=0.0, **kw):
    """Karta výhody: kick = dominanta · bonus, text = výhoda, sub = účinek z ZCODES (hodnoty počítá node z js/37-zony.js)."""
    L = ZL[zid]
    code, st = L['bonus']['code'], L['bonus']['strength']
    n, d = ZC[code][str(st)]
    t = dict(style='perk', text=PERKS[zid], sub=d, kick='%s · %s' % (KICKN.get(zid) or L['name'].split(' (')[0], n), lm=zid, code=code, strength=st, span=span)
    t.update(kw)
    return t


def blk(js):
    return '{' + js + '}'


def zone_shot(R, sid, scene, zid, area, ux, uz, face, cam, env_, note, dur_u=7, span=0.0, extra=''):
    """Skutečné obsazení zóny hráčem: vlastní jednotky se postaví do podzóny, simulace se rozjede do okamžiku těsně před přechodem vlastníka
    (until), záběr trvá do přechodu a kruh zóny se přebarví. Vlastník se nepřepisuje. span = o kolik s titulek výhody přesahuje do dalšího záběru."""
    L = ZL[zid]
    cs = L['capture_s']
    thr = round(1 - 0.9 * 3.0 / cs, 4)
    until = "(()=>{const Z=zonById('%s');return !!Z&&Z.who===0&&Z.p>=%s;})()" % (zid, thr)
    return R.add(sid, scene, dur_u, cam, env_, titles=[perk_title(zid, span, t0=.25, t1=.15)],
                 actions=[A(0, pre(True) + G.stage_js([list(u) for u in ZUNITS], ux, uz, face, 0, 0) + extra)],
                 until=until, until_max=100, safe=False, mb=2, note=note, zone=zid)


def effect(R, sid, scene, u, cam, env_, js, note, **kw):
    """Záběr s viditelným účinkem bonusu hned po obsazení (stejná stránka a stav simulace jako předchozí záběr, bez CLEAN)."""
    acts = [A(0, js)] if js else []
    return R.add(sid, scene, u, cam, env_, actions=acts, mb=2, safe=False, note=note, **kw)


AIRC = "const g=window.__game,ox=g.WOX||0,oz=g.WOZ||0;"


def build():
    R = T()
    sp = G.SPOT

    # ================= 1. Praha (~10 s) =================
    R.act = 1
    R.add('P1', 'mapa', 9, G.line([1150, -10650, 400], [800, -10900, 300], [-233, -11563, 90], [-233, -11563, 110], 2.7, (38, 36)), DAWN,
          titles=[dict(style='act', text='Praha', sub='Skutečné město, měřítko 1 : 1', t0=.3, t1=.4)], note='svítání nad Hradčany, Vltava a mosty')
    cx, cz = G.lmo('hrad_katedrala')
    R.add('P2', 'mapa', 7, G.orbit(cx, cz, 60, 110, 430, 340, 175, 135, 25, 2.1, (54, 50)), MORN,
          titles=[lm_title('Pražský hrad', 'Hradčany · Praha 1', ['hrad_katedrala'])], note='Pražský hrad a katedrála')
    cx, cz = G.lmo('karluv_most')
    R.add('P3', 'mapa', 7, G.orbit(cx, cz, 60, 82, 380, 280, 78, 58, 25, 2.1, (56, 54), 4, -70, -50), GOLD,
          titles=[lm_title('Karlův most', 'Staré Město · Malá Strana · Praha 1', ['karluv_most'])], note='Karlův most')
    cx, cz = G.lmo('tyn')
    R.add('P4', 'mapa', 6, G.orbit(cx, cz, 255, 300, 230, 160, 115, 80, 25, 1.8, (58, 56)), GOLD,
          titles=[lm_title('Staroměstské náměstí a Týn', 'Staré Město · Praha 1', ['staromestske_namesti', 'tyn'])], note='Staroměstské náměstí a Týnský chrám')
    cx, cz = G.lmo('svaty_vaclav')
    R.add('P5', 'mapa', 6, G.orbit(cx, cz, 208, 222, 200, 150, 58, 46, 16, 1.8, (50, 48)), GOLD,
          titles=[lm_title('Václavské náměstí a sv. Václav', 'Nové Město · Praha 1', ['vaclavske_namesti', 'svaty_vaclav'])], note='Václavské náměstí, pomník sv. Václava, Národní muzeum')

    # ================= 2. Hrozba: bouře a pouštní červ (~8 s) =================
    R.act = 2
    cx_, cz_, f_ = sp['kampa']
    col = [('tank', 1, 0, 0), ('tank', 1, -14, 3), ('soldier', 1, -6, -5), ('soldier', 1, -8, 5), ('rocket', 1, -22, 0), ('tank', 1, -30, -2), ('soldier', 1, -34, 4), ('soldier', 0, 30, 9), ('soldier', 0, 32, -10), ('rocket', 0, 34, 0)]
    R.add('H1', 'bitva', 8, G.rel([-6, 26, 2.6], [-11, 12, 3.2], [0, 0, 3.5], [0, -2, 4.2], 2.4, (66, 62)), G.env(GOLD, sand=1.0, tod=.58), actions=[A(0, pre() + G.stage_js([list(c) for c in col], cx_, cz_, f_, 80, 1))],
          rel='stagef', hd=True, aimw=G.aim_pt(cx_, cz_, f_, 120), mb=2, safe=False,
          titles=[dict(style='act', text='Poušť přišla do Prahy.', sub='Písečná bouře, pouštní klany a něco pod pískem', t0=.2, t1=.3)], note='písečná bouře maximální síly, nepřátelská kolona na Kampě')
    # červ na Letné (rovina nad Vltavou, za ním Staré Město), návnada proti směru k jihovýchodu; slabší bloom (tlama jinak přepálí snímek)
    wx_, wz_, wf = sp['plato']
    bait = [['tank', 0, 26, 0], ['soldier', 0, 34, 6], ['soldier', 0, 36, -6], ['tank', 0, 70, 10], ['soldier', 0, 78, -8], ['rocket', 0, 82, 4]]
    HIDEF = "window.__game.fields.forEach(f=>{if(f.mesh){f.mesh.visible=false;f.mesh.scale.setScalar(0);f.mesh.updateMatrix();}});if(typeof bloomPass!=='undefined'&&bloomPass)bloomPass.strength=.25;"
    wenv = G.env(GOLD, sand=.5)
    R.add('W1', 'bitva', 9, G.rel([70, 10, 58], [62, -12, 54], [0, 4, 12], [0, 4, 12], 2.7, (50, 48)), wenv,
          actions=[A(-.4, pre()), {'t': -.3, 'op': 'worm', 'x': wx_, 'z': wz_, 'bait': bait, 'warn': .05}], rel='worm', hd=True, warm=.4, hide_js=HIDEF, mb=2,
          titles=[G.card('Pouštní červ', 'Pod pískem není bezpečno', 'Hrozba', t0=.2, t1=.15)], note='červ vyrazí z písku na Letné, kamera nad stromy, za ním Praha')
    R.add('W2', 'bitva', 8, G.rel([-46, 16, 10], [-38, -6, 11], [0, 3, 6], [0, 1, 6.5], 2.4, (62, 60)), wenv, rel='worm', hd=True, hide_js=HIDEF, mb=2, safe=False,
          note='červ zblízka, lov')

    # ================= 3. Karty výhod (~28 s) =================
    R.act = 3
    cx, cz = G.lmo('zizkov_vysilac')
    R.add('K0', 'mapa', 6, G.orbit(cx, cz, 150, 190, 900, 800, 380, 330, 120, 1.8, (52, 50), 3), DUSK,
          titles=[dict(style='act', text='Drž Prahu.', sub='Získej výhody.', t0=.2, t1=.2)], note='úvod karet: Žižkov a Vítkov z výšky')
    # --- Žižkovský vysílač: radar ---
    x, z, _ = zone_area('zizkov_vysilac', 'vysilac')
    # Radar před/po zkoušen (mlha války přes FOGOFF): ve snímání je mapa odkrytá, mlha se nikde neztmavuje, rozdíl se nepozná, proto jen obsazení zóny
    zone_shot(R, 'K1', 'bitva_v', 'zizkov_vysilac', 'vysilac', x - 25, z + 20, 270, G.orbit(x, z, 190, 232, 215, 190, 24, 30, 92, 2.7, (62, 60)), G.env(DUSK, sand=.3),
              'obsazení zóny Žižkovský vysílač (účinek radaru je jen mlha války, ve snímku se nepozná)', dur_u=9)
    # --- Vítkov: výšina, dělostřelba na 430 m ---
    x, z, _ = zone_area('vitkov', 'pamatnik')
    zone_shot(R, 'K2a', 'bitva_v', 'vitkov', 'pamatnik', x - 40, z + 10, 270, G.orbit(x, z, 250, 295, 170, 150, 55, 40, 14, 2.1, (62, 60)), G.env(GOLD, sand=.3),
              'obsazení zóny Vítkov', dur_u=7, span=2.4)
    arty = (blk(G.stage_js([['arty', 0, 0, 0], ['arty', 0, -8, 7], ['arty', 0, -8, -7]], x - 20, z + 5, 180, 0, 0)) +
            blk(G.stage_js([['tank', 1, 430, 0], ['tank', 1, 436, 14], ['soldier', 1, 428, -12], ['soldier', 1, 440, -5]], x, z, 180, 0, 1)))
    effect(R, 'K2b', 'bitva_v', 8, G.line([x - 55, z + 110, 32], [x - 40, z + 80, 36], [x - 20, z - 140, 55], [x - 20, z - 260, 55], 2.4, (64, 62)), G.env(GOLD, sand=.3), arty, 'dělostřelba z výšiny na 430 m')
    # --- Vyšehrad: pevnost, odražený útok ---
    zone_shot(R, 'K3a', 'bitva_vys', 'vysehrad', 'pevnost', 560, -8470, 90, G.orbit(602, -8483, 200, 250, 130, 115, 32, 45, 32, 2.1, (62, 60)), G.env(GOLD, sand=.3),
              'obsazení zóny Vyšehrad', dur_u=7, span=2.4)
    fgt = G.fight_js(590, -8470, 90, G.FIGHT_MINE, G.FIGHT_FOES, 56, 40)
    effect(R, 'K3b', 'bitva_vys', 8, G.orbit(610, -8470, 20, -30, 150, 125, 75, 62, 2, 2.4, (62, 60), 3), G.env(GOLD, sand=.3), fgt,
           'útok na pevnost se rozbíjí o obránce')
    # --- Karlův most: obsazení (pěchota po mostovce se natočit nedá, viz zpráva) ---
    x, z, _ = zone_area('karluv_most', 'most')
    zone_shot(R, 'K4', 'bitva', 'karluv_most', 'most', x, z, 248, G.orbit(x, z, 150, 185, 115, 90, 38, 30, 12, 2.7, (62, 60)), G.env(GOLD, sand=.3),
              'obsazení zóny Karlův most (účinek +20 % rychlost se na záběru nepozná, vojáci se na most v navigaci nedostanou)', dur_u=9)
    # --- Staroměstské náměstí: cukr (účinek není vidět, stačí obsazení) ---
    x, z, _ = zone_area('staromestske_namesti', 'namesti')
    zone_shot(R, 'K5', 'bitva', 'staromestske_namesti', 'namesti', x + 20, z, 90, G.orbit(x + 20, z, 255, 290, 80, 65, 30, 28, 22, 2.7, (62, 60)), G.env(GOLD, sand=.3),
              'obsazení zóny Staroměstské náměstí', dur_u=9)
    # --- Pražský hrad: legitimita, armáda ---
    x, z, _ = zone_area('prazsky_hrad', 'katedrala')
    zone_shot(R, 'K6a', 'bitva', 'prazsky_hrad', 'katedrala', x - 45, z + 5, 90, G.line([x - 175, z + 75, 100], [x - 160, z + 62, 94], [x - 40, z, 32], [x - 40, z, 34], 2.1, (64, 62)), G.env(MORN, sand=.35),
              'obsazení zóny Pražský hrad', dur_u=7, span=2.4)
    army = [['htank', 0, 0, 0], ['tank', 0, -6, 12], ['tank', 0, -6, -12], ['soldier', 0, -14, 5], ['soldier', 0, -15, -5], ['soldier', 0, -17, 9], ['soldier', 0, -17, -9], ['rocket', 0, -22, 0]]
    effect(R, 'K6b', 'bitva', 8, G.line([x - 190, z + 110, 60], [x - 175, z + 92, 52], [x - 95, z + 30, 14], [x - 85, z + 30, 16], 2.4, (56, 54)), G.env(GOLD, sand=.15),
           G.stage_js(army, x - 118, z + 40, 90, 70, 0), 'armáda na nádvoří před katedrálou, za ní věže sv. Víta')

    # ================= 4. Vrchol: Ruzyně (~11 s) =================
    R.act = 4
    cx, cz = G.lmo('ruzyne')
    R.add('R1', 'mapa', 7, G.orbit(cx, cz, 200, 250, 520, 380, 190, 140, 10, 2.1, (56, 52)), GOLD,
          titles=[lm_title('Letiště Václava Havla', 'Ruzyně · Praha 6', ['ruzyne'])], note='letiště Ruzyně z výšky')
    x, z, _ = zone_area('ruzyne', 't1')
    zone_shot(R, 'R2a', 'bitva_ruz', 'ruzyne', 't1', x - 30, z + 20, 270, G.orbit(x, z, 160, 215, 230, 190, 100, 85, 8, 2.1, (62, 60)), G.env(GOLD, sand=.2),
              'obsazení zóny Letiště Ruzyně', dur_u=7, span=2.4)
    tx, tz = x - 520, z + 60
    base = (AIRC + "const Z=zonById('ruzyne'),q=findFree(Z.x+140,Z.z+60,18,300);const s0=Math.max(...g.ents.map(e=>e.id));g.spawn('airbase',0,q[0],q[1],true);"
            "for(let i=0;i<3;i++){const e=g.spawn('strike',0,q[0]-36+i*18,q[1]+46);if(e&&DEF.strike.alt)e.alt=DEF.strike.alt;}" +
            blk(G.stage_js([['tank', 1, 0, 0], ['tank', 1, 12, 14], ['soldier', 1, 6, -10], ['rocket', 1, -8, 6]], tx, tz, 270, 0, 1)) + "window.__stage0=s0;")
    sr = A(1.5, AIRC + "const ids=g.ents.filter(e=>!e.dead&&e.team===0&&e.type==='strike').map(e=>e.id);g.issueCmd({c:'sr',ids:ids,x:%.1f-ox,z:%.1f-oz});" % (tx, tz))
    sh = effect(R, 'R2b', 'bitva_ruz', 8, G.rel([55, -85, 70], [45, -68, 64], [0, -20, 48], [0, 0, 52], 2.4, (62, 60)), G.env(GOLD, sand=.2), base, 'Letecká základna a start bitevních letounů, široký pohled zpoza letounů na letiště',
                rel='stageair', hd=True, aimw=[tx, tz])
    sh['actions'].append(sr)
    R.add('R3', 'bitva_ruz', 8, G.rel([-22, 30, 46], [-30, -10, 52], [0, 0, 55], [0, 0, 55], 2.4, (58, 56)), G.env(GOLD, sand=.2), rel='stageair', hd=True,
          aimw=[tx, tz], mb=2, safe=False, note='nálet bitevních letounů')
    # přelet nad Hradem (výsek bitvy kolem Starého Města)
    hx, hz = G.lmo('hrad_katedrala')
    fl = G.stage_js([['strike', 0, 0, 0]], hx + 330, hz + 30, 270, 0, 0) + "{const ids=g.ents.filter(e=>e.id>id0&&e.type==='strike').map(e=>e.id);g.issueCmd({c:'sr',ids:ids,x:%.1f-ox,z:%.1f-oz});}" % (hx - 800, hz + 30)
    R.add('R4', 'bitva', 8, G.rel([-24, 24, 70], [-30, 0, 72], [0, 0, 52], [0, 0, 52], 2.4, (62, 60)), GOLD, actions=[A(-2.0, pre() + fl)], warm=2.0, rel='stageair', hd=True,
          aimw=[hx - 1500, hz + 30], mb=2, safe=False, note='přelet bitevního letounu nad Pražským hradem',
          titles=[G.card('Letectvo', 'Bitevní letouny, vrtulníky a průzkum', 'Letiště Ruzyně', t0=.2, t1=.15)])

    # ================= 5. Válka (~12 s) =================
    R.act = 5
    cx, cz, f = sp['nadr']
    dx, dz = math.sin(math.radians(f)), math.cos(math.radians(f))
    fa = [A(0, pre() + G.fight_js(cx, cz, f, G.FIGHT_MINE, G.FIGHT_FOES, 46, 70)), G.boom_at(.4, cx + dx * 70, cz + dz * 70, 3, 15)]
    R.add('V1', 'bitva', 8, G.orbit(cx + dx * 24, cz + dz * 24, 215, 255, 95, 80, 34, 28, 4, 2.4, (62, 60), 3), GOLD, actions=fa, mb=2,
          titles=[dict(style='act', text='Pak přijde válka.', sub='Pražský odboj proti pouštním klanům', t0=.2, t1=.3)], note='boj o město')
    hx, hz, hf = sp['kampa']
    R.add('V2', 'bitva', 7, G.rel([-4.6, 8.8, 2.5], [-7.2, 0.8, 2.7], [0, .8, 1.3], [0, .6, 1.35], 2.1, (56, 54)), GOLD,
          actions=[A(0, pre() + G.hero_js(hx, hz, hf, 0, 0) + "if(typeof bloomPass!=='undefined'&&bloomPass)bloomPass.strength=0;"), A(1.0, "const g=window.__game;const e=HERO[0].ent;if(e){const q=g.ents.filter(u=>!u.dead&&u.team===1&&!u.b)[0];if(q)heroCast(0,1,q.x,q.z);}")],
          rel='stage', hd=True, aimw=G.aim_pt(hx, hz, hf, 100), mb=2, titles=[G.card('Velitel', 'Úrovně, výbava a tři schopnosti', 'Hrdina', t0=.1, t1=.1)], note='velitel a schopnost')
    R.add('V3', 'povoden4', 6, G.rel([0, -1500, 2300], [0, -1300, 1900], [0, 0, 0], [0, 0, 0], 1.8, (50, 50)), {'doy': 172, 'tod': .45, 'sand': 0, 'rain': 0}, rel='flood', warm=0,
          actions=[A(0, pre())], until="typeof FLD!=='undefined'&&FLD.app>=4", until_max=200,
          titles=[dict(style='card', text='Povodeň Vltavy', sub='Záplavová území podle IPR Praha', kick='Počasí', t0=.15, t1=.1)], note='povodeň z výšky')
    EX, EZ = 1696, -10065
    metro = ("const g=window.__game,ox=g.WOX||0,oz=g.WOZ||0;const id0=Math.max(...g.ents.map(e=>e.id));window.__stage0=id0;"
             "let a=null,da=1e9;MET.E.forEach(e=>{const d=Math.hypot(e.ex-(%d-ox),e.ez-(%d-oz));if(d<da){da=d;a=e;}});"
             "let b=null,db=1e9;MET.E.forEach(e=>{if(e.s===a.s)return;const d=Math.hypot(e.ex-a.ex,e.ez-a.ez);if(d<db){db=d;b=e;}});"
             "const U=[[-16,4],[-19,-3],[-22,6],[-25,-5],[-28,2]];U.forEach(u=>{const e=g.spawn('soldier',0,a.ex+u[0],a.ez+u[1]);});"
             "const ids=g.ents.filter(e=>e.id>id0).map(e=>e.id);g.issueCmd({c:'mt',ids:ids,a:a.i,b:b.i});") % (EX, EZ)
    sx_, sz_ = sp['stare'][:2]
    fa4 = [A(0, pre() + G.fight_js(sx_, sz_, 90, G.FIGHT_MINE, G.FIGHT_FOES, 46, 70)), G.boom_at(.35, sx_ + 36, sz_ + 3, 3, 15), G.boom_at(.9, sx_ + 44, sz_ - 6, 3, 13)]
    R.add('V4', 'bitva', 6, G.orbit(sx_, sz_, 215, 245, 95, 80, 36, 30, 4, 1.8, (62, 60), 3), NIGHT, actions=fa4, mb=2, safe=False,
          titles=[dict(style='card', text='Noc', sub='Svítící okna, boj v ulicích', kick='Praha nespí', t0=.15, t1=.1)], note='noční boj pod Týnem (nahrazuje metro)')
    # zřícení budovy se ve snímání nezobrazí (viz zpráva): místo něj boj o ulici s výbuchy na Smíchově
    fx0, fz0, ff0 = sp['smich']
    dx5, dz5 = math.sin(math.radians(ff0)), math.cos(math.radians(ff0))
    fa5 = [A(0, pre() + G.fight_js(fx0, fz0, ff0, G.FIGHT_MINE, G.FIGHT_FOES, 46, 70)), G.boom_at(.35, fx0 + dx5 * 60, fz0 + dz5 * 60, 3, 15), G.boom_at(.9, fx0 + dx5 * 72, fz0 + dz5 * 72 + 6, 3, 14)]
    R.add('V5', 'bitva', 7, G.orbit(fx0 + dx5 * 24, fz0 + dz5 * 24, 215, 255, 95, 80, 34, 28, 4, 2.1, (62, 60), 3), G.env(GOLD, sand=.5), actions=fa5, mb=2,
          titles=[G.card('Ulici po ulici', 'Skutečné domy a ulice, bitva do posledního tanku', 'Strategie v reálném čase', t0=.15, t1=.1)], note='boj o ulici na Smíchově (zřícení budovy nelze natočit)')
    mx, mz, mf = sp['nadr']
    R.add('V6', 'bitva', 7, G.rel([-8, -15, 6.5], [-12, -10, 8], [0, 18, 2.5], [0, 20, 2.8], 2.1, (62, 60)), DAY,
          actions=[A(0, pre() + G.fight_js(mx, mz, mf, G.FIGHT_MINE, G.FIGHT_FOES, 36, 70) + "if(typeof bloomPass!=='undefined'&&bloomPass)bloomPass.strength=.3;")], rel='stage', hd=True, aimw=G.aim_pt(mx, mz, mf, 100),
          until='window.__game.ents.some(e=>!e.dead&&!e.b&&e.team===0&&e.target)', until_max=60, mb=2,
          titles=[G.card('Hra pro dva', 'Poměř síly s kamarádem online, 1 : 1', 'Multiplayer', t0=.1, t1=.1)], note='Hra pro dva (titulek přes boj dvou barev)')

    # ================= 6. Finále (~7 s) =================
    R.act = 6
    R.add('F1', 'mapa', 8, G.line([2900, -8100, 1900], [1000, -10500, 800], [900, -10900, 100], [700, -11050, 100], 2.4, (52, 48)), DAWN,
          titles=[dict(style='act', text='Ubráníš svou Prahu?', sub='Celá Praha. Každá ulice, každý dům', t0=.25, t1=.3)], note='celá Praha z výšky')
    R.add('F2', 'mapa', 14, G.line([800, -10900, 300], [1150, -10650, 400], [-233, -11563, 110], [-233, -11563, 90], 4.2, (36, 38)), DAWN,
          titles=[dict(style='end', text='Pražská poušť', sub='Drž Prahu. Získej výhody.', url='https://pavelxrakusan.github.io/prazska-poust/',
                       fine='Strategie v reálném čase · Hraj zdarma v prohlížeči · © 2026 Pavel X. Rakušan', t0=.4, t1=.0, fi=.6, fo=.01)], note='svítání nad Hradem, závěr')
    R.dump()


if __name__ == '__main__':
    build()
