"""Generátor scénářů reelů v2 (2026-12-30): tools/trailer/reels/hra.json, armada.json, dominanty.json, umi.json.

    python3 tools/trailer/gen_reely_v2.py [hra armada dominanty umi]

JSONy jsou výstup, ručně se do nich nezasahuje (měň tento soubor a spusť znovu). Rytmus: doba = 17 snímků (106 BPM, 0,5667 s),
střihy jsou na celé doby, délky záběrů jsou násobky půldoby (8,5 snímku → zaokrouhleno na celé snímky).
Souřadnice kamery jsou ve světě W2 (S-JTSK), výška nad terénem (AGL); u záběrů s "rel" jsou to odsazení [bok, vpřed, výška] od jednotky.
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.join(HERE, 'reels')
B = 17                       # snímků na dobu
FPS = 30

SCENES = {
    'mapa': {'kind': 'mapa'},
    'bitva': {'kind': 'skirmish', 'win': [1194, -10990, 2000]},
    'povoden': {'kind': 'skirmish', 'win': [3300, -12000, 2000], 'flood': {'lvl': 3, 'at': 1}},
    'strateg': {'kind': 'strateg'},
    'povoden4': {'kind': 'skirmish', 'win': [3300, -12000, 2000], 'flood': {'lvl': 4, 'at': 1}},
}

DAY = {'doy': 172, 'tod': .42, 'sand': 0.0}
GOLD = {'doy': 200, 'tod': .66, 'sand': .12}
DUSK = {'doy': 172, 'tod': .78, 'sand': .2}
DAWN = {'doy': 172, 'tod': .235, 'sand': 0.0}
NIGHT = {'doy': 300, 'tod': .97, 'sand': 0.0}


def env(base, **kw):
    d = dict(base)
    d.update(kw)
    return d


def r1(v):
    return round(v, 1)


# ---------- kamera ----------
def orbit(cx, cz, a0, a1, r0, r1_, h0, h1, lh, dur, fov=(46, 46), n=4, lx=0.0, lz=0.0, lh1=None):
    """Oblouk kolem bodu: azimut a (stupně, 0 = kamera na jih od cíle), poloměr r, výška kamery h (AGL), výška cíle lh. Klíče po lineárním."""
    ks = []
    for i in range(n + 1):
        u = i / n
        a = math.radians(a0 + (a1 - a0) * u)
        r = r0 + (r1_ - r0) * u
        ks.append({'t': r1(dur * u), 'p': [r1(cx + math.sin(a) * r), r1(cz + math.cos(a) * r), r1(h0 + (h1 - h0) * u)],
                   'l': [r1(cx + lx), r1(cz + lz), r1(lh + ((lh1 if lh1 is not None else lh) - lh) * u)], 'fov': r1(fov[0] + (fov[1] - fov[0]) * u)})
    return ks


def line(p0, p1, l0, l1, dur, fov=(50, 50)):
    return [{'t': 0, 'p': list(p0), 'l': list(l0), 'fov': fov[0]}, {'t': r1(dur), 'p': list(p1), 'l': list(l1), 'fov': fov[1]}]


def rel(p0, p1, l0, l1, dur, fov=(58, 56)):
    return line(p0, p1, l0, l1, dur, fov)


# ---------- akce ----------
def stage_js(units, cx, cz, face, move=0, move_team=0, air_ok=True):
    """Postaví jednotky kolem bodu (W2) a natočí je ve směru face (stupně, 0 = k jihu +z, 90 = k východu +x). units = [typ, tým, vpřed, vpravo].
    Pozemní jednotky se posunou na nejbližší průchozí bod. move>0: povel 'am' o move metrů dopředu (jednotky jedou/jdou kamerou sledovaným směrem)."""
    A = math.radians(face)
    u = json.dumps(units, separators=(',', ':'))
    return ("const g=window.__game,ox=g.WOX||0,oz=g.WOZ||0,A=%.5f,CX=%d,CZ=%d,fx=Math.sin(A),fz=Math.cos(A),rx=Math.cos(A),rz=-Math.sin(A);"
            "const id0=Math.max(...g.ents.map(e=>e.id));window.__stage0=id0;"
            "const P=(f,r,w)=>{const x0=CX+fx*f+rx*r-ox,z0=CZ+fz*f+rz*r-oz;if(!w)return [x0,z0];for(let k=0;k<40;k++){const a=k*2.4,q=k*.8;const x=x0+Math.cos(a)*q,z=z0+Math.sin(a)*q;if(g.walkable(x,z))return [x,z];}return [x0,z0];};"
            "%s.forEach(u=>{const d=DEF[u[0]];const p=P(u[2],u[3],!(d.b||d.air));const e=g.spawn(u[0],u[1],p[0],p[1]);e.face=A;if(e.mesh)e.mesh.rotation.y=A;if(d.air&&d.alt)e.alt=d.alt;});"
            "%s") % (A, cx, cz, u,
                     ("{const ids=g.ents.filter(e=>e.id>id0&&e.team===%d&&!e.b).map(e=>e.id);g.issueCmd({c:'am',ids:ids,x:CX+fx*%d-ox,z:CZ+fz*%d-oz});}" % (move_team, move, move)) if move else '')


def aim_pt(cx, cz, face, dist):
    A = math.radians(face)
    return [r1(cx + math.sin(A) * dist), r1(cz + math.cos(A) * dist)]


def act_js(t, code):
    return {'t': t, 'op': 'js', 'code': code}


BOOM = ("const g=window.__game,ox=g.WOX||0,oz=g.WOZ||0;{const x=%.1f-ox,z=%.1f-oz;boom(x,z,H(x,z)+%.1f,%.1f,0xffa040);}")


def boom_at(t, x, z, y=3, r=14):
    return act_js(t, BOOM % (x, z, y, r))


# bojová scéna: dvě skupiny proti sobě ve vzdálenosti cca 45 m; vlastní jede dopředu, nepřítel proti nim (jen rozmístění, boj vede simulace)
def fight_js(cx, cz, face, mine, foes, gap=48, move=60):
    A = math.radians(face)
    ms = [[m[0], 0, m[1], m[2]] for m in mine]
    fs = [[m[0], 1, gap + m[1], m[2]] for m in foes]
    s = stage_js(ms + fs, cx, cz, face, 0)
    s += ("{const ids=g.ents.filter(e=>e.id>id0&&e.team===0&&!e.b&&!e.air).map(e=>e.id);g.issueCmd({c:'am',ids:ids,x:CX+fx*%d-ox,z:CZ+fz*%d-oz});"
          "const jd=g.ents.filter(e=>e.id>id0&&e.team===1&&!e.b&&!e.air).map(e=>e.id);g.issueCmd({c:'am',ids:jd,x:CX-ox,z:CZ-oz});}") % (move, move)
    return s


FIGHT_MINE = [('tank', 0, 0), ('tank', -12, 12), ('soldier', 6, -6), ('soldier', 3, 6), ('soldier', 0, -10), ('soldier', -4, 4), ('rocket', -6, -4), ('htank', -22, -8)]
FIGHT_FOES = [('tank', 0, 0), ('tank', 8, 14), ('soldier', 4, -8), ('mg', 2, 8), ('rocket', 10, -4), ('soldier', 6, 12), ('soldier', 12, 6), ('tank', 20, -10)]


# ---------- sestavení reelu ----------
class Reel:
    def __init__(self, name, music, ss=1, mb=1):
        self.name, self.music, self.ss, self.mb = name, music, ss, mb
        self.shots, self.titles, self.t = [], [], 0.0

    def add(self, sid, scene, frames, cam, env_, cut='hard', title=None, **kw):
        """frames = počet snímků záběru; title = dict(style=..., text=..., sub=..., kick=..., t0=odsazení, t1=odsazení od konce)."""
        nf = max(9, int(round(frames * 18 / 17 / 9.0)) * 9)   # 100 BPM = 18 snímků na dobu: délky po půldobách
        k_ = nf / float(frames)
        frames = nf
        for c_ in cam:
            if 't' in c_:
                c_['t'] = round(c_['t'] * k_, 4)
        dur = frames / FPS
        sh = {'id': sid, 'title': kw.pop('note', sid), 'scene': scene, 'dur': round(dur, 4), 'cut': cut, 'env': env_, 'cam': cam, 'ease': kw.pop('ease', 'lin')}
        sh.update(kw)
        c9 = sh.get('cam_9x16')
        self.shots.append(sh)
        if title:
            T = dict(title)
            t0 = self.t + T.pop('t0', .12)
            t1 = self.t + dur - T.pop('t1', .08)
            self.titles.append(dict(t0=round(t0, 3), t1=round(t1, 3), **T))
        self.t += dur
        return sh

    def dump(self):
        cfg = {'fps': FPS, 'ss': self.ss, 'mb': self.mb, 'hide_star': True, 'music': self.music, 'scenes': SCENES, 'titles': self.titles, 'shots': self.shots}
        p = os.path.join(OUTD, self.name + '.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
        n = sum(int(round(s['dur'] * FPS)) for s in self.shots)
        print('%s: %d záběrů, %d snímků = %.1f s -> %s' % (self.name, len(self.shots), n, n / FPS, p))


def card(text, sub='', kick='', **kw):
    d = dict(style='card', text=text, sub=sub, kick=kick)
    d.update(kw)
    return d


def landmark(text, sub='', **kw):
    d = dict(style='landmark', text=text, sub=sub)
    d.update(kw)
    return d


def end_card(**kw):
    d = dict(style='end', sub='Hraj zdarma v prohlížeči', fine='Strategie v reálném čase · © 2026 Pavel X. Rakušan', t0=.15, t1=.0, fi=.45, fo=.01)
    d.update(kw)
    return d


def music(start, fo=1.2, fi=.15, file='determined_pursuit_loop.wav'):
    return {'file': file, 'start': start, 'fade_in': fi, 'fade_out': fo, 'bpm': 100, 'beats': {'bpm': 100.0, 'first_beat_s': 0.45, 'beat_frames': 18}}


# ---------- dominanty (data/landmarks/manifest.json: origin) ----------
LM = json.load(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), 'data', 'landmarks', 'manifest.json'), encoding='utf-8'))
LMO = {x['id']: (x['origin'][0] + (x['bbox_local'][0][0] + x['bbox_local'][1][0]) / 2, x['origin'][2] + (x['bbox_local'][0][2] + x['bbox_local'][1][2]) / 2, x['height']) for x in LM['landmarks']}


def lmo(i):
    return LMO[i][:2]


# ======================================================================================================================
def build_dominanty():
    R = Reel('dominanty', music(20.85, 1.4), ss=1, mb=1)
    # úvod: celá Praha za svítání, pomalý nájezd
    R.add('D0', 'mapa', 51, line([2500, -8300, 1500], [900, -10300, 700], [900, -10900, 100], [700, -11100, 120], 51 / FPS, (50, 46)), DAWN,
          title=card('Praha 1 : 1', 'Skutečné budovy, ulice a dominanty', 'Dominanty'), note='celá Praha za svítání')
    MORN = {'doy': 172, 'tod': .30, 'sand': 0.0}
    L = [
        # id, název, čtvrť, env, orbit(cx,cz → a0,a1,r0,r1,h0,h1,lh,fov); azimut a = poloha kamery od cíle (0 = jih, 90 = východ), světlo viz a_s v dokumentaci
        ('hrad_katedrala', 'Pražský hrad', 'Hradčany · Praha 1', MORN, (60, 110, 430, 340, 175, 135, 25, (54, 50))),
        ('karluv_most', 'Karlův most', 'Staré Město · Malá Strana', GOLD, (275, 300, 330, 260, 75, 58, 12, (58, 54))),
        ('petrin', 'Petřínská rozhledna', 'Petřín · Praha 1', GOLD, (250, 310, 200, 150, 95, 115, 30, (58, 54))),
        ('tyn', 'Staroměstské náměstí', 'Týnský chrám a orloj · Praha 1', GOLD, (255, 300, 230, 160, 115, 80, 25, (58, 56))),
        ('narodni_divadlo', 'Národní divadlo', 'Nové Město · Praha 1', GOLD, (250, 290, 300, 230, 85, 62, 20, (58, 54))),
        ('emauzy', 'Klášter Emauzy', 'Nové Město · Praha 2', GOLD, (280, 330, 260, 200, 115, 90, 35, (58, 54))),
        ('zizkov_vysilac', 'Žižkovský vysílač', 'Žižkov · Praha 3', DUSK, (20, -20, 430, 310, 50, 130, 110, (54, 54))),
        ('vysehrad', 'Vyšehrad', 'Praha 2', GOLD, (280, 320, 290, 220, 125, 95, 20, (58, 54))),
        ('obecni_dum', 'Obecní dům', 'Nové Město · Praha 1', GOLD, (235, 275, 300, 230, 140, 105, 15, (58, 54))),
        ('strahov', 'Strahovský klášter', 'Hradčany · Praha 1', MORN, (70, 110, 380, 290, 160, 125, 20, (58, 54))),
    ]
    for i, (lid, nm, sub, ev, o) in enumerate(L):
        cx, cz = lmo(lid)
        a0, a1, r0, rr1, h0, h1, lh, fov = o
        R.add('D%d' % (i + 1), 'mapa', 68, orbit(cx, cz, a0, a1, r0, rr1, h0, h1, lh, 68 / FPS, fov), ev,
              title=landmark(nm, sub, t0=.2, t1=.15), note=lid)
    # závěr: bitva pod Týnem
    cx, cz = 1210, -10985
    R.add('D12', 'mapa', 76, orbit(1100, -10800, 200, 170, 1800, 1500, 700, 500, 60, 76 / FPS, (52, 48), 3), DUSK,
          title=end_card(), note='závěr, logo')
    R.dump()


# ======================================================================================================================
# spoty pro hrdinské záběry (střed W2, směr pohybu ve stupních: 0 = jih, 90 = východ, 180 = sever, 270 = západ)
SPOT = {
    'stare': (1215, -10990, 270),    # Staroměstské náměstí, jednotka jede na západ, kamera před ní, za ní Týn
    'kampa': (200, -11400, 90),      # Kampa, jede na východ, za ní Hrad (ověřeno: rovina 50 m kolem)
    'nadr': (2060, -10160, 90),      # u Hlavního nádraží, za ní Národní muzeum
    'plato': (1120, -12160, 90),     # plošina na Letné (rovina 50 m kolem)
    'florenc': (2320, -10900, 270),  # Florenc, za ní Vítkov
    'smich': (0, -10200, 90),        # Smíchov, rovina
}


def hero_cam(kind, dur):
    if kind == 'inf':
        return 'stage', rel([-3.2, 5.6, 1.9], [-5.0, 0.2, 2.1], [0, .8, 1.1], [0, .6, 1.15], dur, (56, 54))
    if kind == 'hero':
        return 'stage', rel([-4.6, 8.8, 2.5], [-7.2, 0.8, 2.7], [0, .8, 1.3], [0, .6, 1.35], dur, (56, 54))
    if kind in ('veh', 'fast'):
        return 'stage', rel([-7, 18, 3.6], [-15, 8, 4.2], [0, 1.0, 1.3], [0, 1.0, 1.4], dur, (55, 55))
    if kind == 'big':
        return 'stage', rel([-9, 23, 4.3], [-19, 10, 5.0], [0, 1.0, 1.5], [0, 1.0, 1.6], dur, (55, 55))
    raise ValueError(kind)


def air_cam(alt, dist, dur):
    return 'stageair', rel([-dist * .75, dist * 1.1, alt + 4], [-dist * 1.05, -dist * .35, alt + 9], [0, 0, alt], [0, 0, alt], dur, (56, 54))


def build_armada():
    R = Reel('armada', music(72.45, 1.4), ss=1, mb=1)
    R.add('A0', 'mapa', 68, orbit(700, -11000, 200, 240, 1500, 1100, 520, 380, 40, 68 / FPS, (54, 50), 3), DAWN,
          title=card('Armáda', 'Pražský odboj a pouštní klany', 'Pražská poušť'), note='úvod')
    # (id, typ, tým, jednotky [typ, tým, vpřed, vpravo], posun m, druh kamery, spot, env, kick, název, podtitul)
    H = [
        ('A1', 'soldier', 0, [('soldier', 0, 0, 0), ('soldier', 0, -3, 2.5), ('soldier', 0, -3.5, -2.5), ('rocket', 0, -6.5, 0)], 45, 'inf', 'stare', GOLD, 'Pěchota', 'Pěšák', 'Levná pěchota na boj s pěchotou'),
        ('A2', 'rocket', 0, [('rocket', 0, 0, 0), ('rocket', 0, -3, 2.5), ('soldier', 0, -3, -2.5)], 45, 'inf', 'nadr', GOLD, 'Pěchota', 'Raketometník', 'Ničí tanky a budovy'),
        ('A3', 'sniper', 0, [('sniper', 0, 0, 0), ('medic', 0, -3, 2.5), ('engi', 0, -3, -2.5)], 45, 'inf', 'plato', DAY, 'Pěchota', 'Odstřelovač', 'Jedna rána, jeden pěšák'),
        ('A4', 'hero', 0, [('hero', 0, 0, 0), ('soldier', 0, -3, 2.5), ('soldier', 0, -3, -2.5)], 45, 'hero', 'florenc', GOLD, 'Hrdina', 'Velitel', 'Roste v úrovních a velí třemi schopnostmi'),
        ('A5', 'scout', 0, [('scout', 0, 0, 0)], 90, 'fast', 'nadr', DAY, 'Vozidla', 'Průzkumný vůz', 'Rychlý, vidí na 340 metrů'),
        ('A6', 'tank', 0, [('tank', 0, 0, 0), ('soldier', 0, -8, 3), ('soldier', 0, -9, -3)], 40, 'veh', 'stare', GOLD, 'Vozidla', 'Tank', 'Univerzální obrněná síla'),
        ('A7', 'htank', 0, [('htank', 0, 0, 0)], 30, 'big', 'kampa', DUSK, 'Vozidla', 'Těžký tank', 'Pomalý, houževnatý a silný'),
        ('A8', 'arty', 0, [('arty', 0, 0, 0)], 30, 'veh', 'plato', GOLD, 'Vozidla', 'Raketomet', 'Salvy raket na 430 metrů'),
        ('A9', 'apc', 0, [('apc', 0, 0, 0)], 40, 'veh', 'smich', GOLD, 'Vozidla', 'Transportér', 'Veze až pět pěšáků'),
        ('A10', 'raider', 0, [('raider', 0, 0, 0)], 90, 'fast', 'florenc', GOLD, 'Pouštní klany', 'Pouštní stíhač', 'Rychlý nájezdník s raketami'),
    ]
    for (sid, tp, tm, units, mv, kind, spot, ev, kick, nm, sub) in H:
        cx, cz, face = SPOT[spot]
        rl, cam = hero_cam(kind, 51 / FPS)
        R.add(sid, 'bitva', 51, cam, ev, actions=[act_js(0, stage_js([list(u) for u in units], cx, cz, face, mv, tm))], rel=rl, hd=True,
              aimw=aim_pt(cx, cz, face, 120), mb=2, title=card(nm, sub, kick, t0=.08, t1=.06), note='%s %s' % (nm, spot))
    # letectvo: hrdinské záběry kolem vznášející se jednotky (výška nad terénem podle DEF.alt)
    AIR = [
        ('A11', 'heli', 0, 38, 28, 'stare', DAY, 'Letectvo', 'Vrtulník', 'Přelétá domy a ničí tanky'),
        ('A12', 'strike', 0, 55, 27, 'plato', DAY, 'Letectvo', 'Bitevní letoun', 'Nálet po přímce'),
        ('A13', 'hcarrier', 0, 34, 46, 'kampa', GOLD, 'Letectvo', 'Těžký transportní vrtulník', 'Veze deset pěšáků nebo vozidlo'),
        ('A14', 'drone', 0, 95, 15, 'nadr', DAWN, 'Letectvo', 'Průzkumný dron', 'Vysoko nad městem, vidí na 450 metrů'),
    ]
    for (sid, tp, tm, alt, dist, spot, ev, kick, nm, sub) in AIR:
        cx, cz, face = SPOT[spot]
        rl, cam = air_cam(alt, dist, 51 / FPS)
        R.add(sid, 'bitva', 51, cam, ev, actions=[act_js(0, stage_js([[tp, tm, 0, 0]], cx, cz, face, 60, tm))], rel=rl, hd=True,
              aimw=aim_pt(cx, cz, face, 120), mb=2, title=card(nm, sub, kick, t0=.08, t1=.06), note='%s %s' % (nm, spot))
    # budovy základny: orbita kolem postavené budovy
    BL = [
        ('A15', 'hq', 'plato', 'Základna', 'Velitelství', 'Srdce základny', 70, 34, 16, DAY),
        ('A16', 'factory', 'smich', 'Základna', 'Továrna', 'Tanky, vozidla i transportéry', 60, 30, 8, GOLD),
        ('A17', 'silo', 'florenc', 'Základna', 'Raketové silo', 'Atomový úder na poloměr 170 metrů', 70, 36, 14, GOLD),
    ]
    for (sid, tp, spot, kick, nm, sub, r, h, lh, ev) in BL:
        cx, cz, face = SPOT[spot]
        R.add(sid, 'bitva', 51, orbit(cx, cz, 215, 160, r, r * .85, h, h * .9, lh, 51 / FPS, (54, 52), 3), ev,
              actions=[act_js(0, stage_js([[tp, 0, 0, 0]], cx, cz, face))], title=card(nm, sub, kick, t0=.08, t1=.06), note='%s %s' % (nm, spot))
    R.add('A18', 'mapa', 76, orbit(1100, -10800, 220, 160, 1700, 1400, 650, 450, 60, 76 / FPS, (52, 48), 3), DUSK,
          title=end_card(), note='závěr, logo')
    R.dump()


# ======================================================================================================================
def kill_bld_js(x, z, n=2, r=45):
    """Zničí n nejbližších budov kolem bodu W2 (stejná cesta jako zásah ve hře: osmDamage → zřícení, trosky, 3D detaily mizí)."""
    return ("const g=window.__game,ox=g.WOX||0,oz=g.WOZ||0,X=%.1f-ox,Z=%.1f-oz;const L=[];bldNear(X,Z,%d,b=>{if(!b.dead&&b.h>8)L.push(b);});"
            "L.sort((a,b)=>Math.hypot(a.x-X,a.z-Z)-Math.hypot(b.x-X,b.z-Z));L.slice(0,%d).forEach(b=>{boom(b.x,b.z,H(b.x,b.z)+b.h*.5,16,0xffa040);osmDamage(b,1e6);});") % (x, z, r, n)


def hero_js(cx, cz, face, tx, tz):
    """Velitel s družinou proti skupině; schopnosti 1 (granáty), 2 (rozkaz „Za mnou“) a 3 (dělostřelectvo) na úrovni 6 (výbava velitele nastavená stejně jako postup po úrovních)."""
    return stage_js([['hero', 0, 0, 0], ['soldier', 0, -3, 3], ['soldier', 0, -3, -3], ['rocket', 0, -6, 0]] +
                    [[t, 1, 70 + f, r] for t, f, r in (('tank', 0, 0), ('soldier', 4, -7), ('soldier', 5, 7), ('rocket', 10, 0), ('mg', 12, -9))], cx, cz, face, 0) + \
        "HERO[0].rk=[3,3,3];HERO[0].cd=[0,0,0];HERO[0].lvl=6;"


def build_hra():
    R = Reel('hra', music(24.45, 1.5), ss=1, mb=1)
    cx, cz = SPOT['stare'][:2]
    # 1 hák: červ vyráží z písku
    R.add('H8', 'bitva', 72, rel([14, 34, 12], [-14, 30, 13], [0, 2, 8], [0, 2, 8], 72 / FPS, (62, 60)), env(GOLD, sand=0.0),
          actions=[{'t': -1.5, 'op': 'worm', 'bait': [['tank', 0, 24, 0], ['soldier', 0, 32, 6], ['soldier', 0, 34, -6]], 'warn': .05}], rel='worm', hd=True, warm=1.5,
          hide_js="window.__game.fields.forEach(f=>{if(f.mesh){f.mesh.visible=false;f.mesh.scale.setScalar(0);f.mesh.updateMatrix();}});", mb=2,
          title=card('Písečný červ', 'Pod pískem není bezpečno', 'Pouštní hrozba'), note='červ')
    # 2 celá Praha z výšky
    R.add('H2', 'mapa', 68, line([2900, -8100, 1900], [1000, -10500, 800], [900, -10900, 100], [700, -11050, 100], 68 / FPS, (52, 48)), DAWN,
          title=dict(style='act', text='Pražská poušť', sub='Celá Praha. Měřítko 1 : 1.', t0=.1, t1=.15, fi=.3, fo=.3), note='celá Praha z výšky')
    # 3 pád do ulic: nízký přelet nad Vltavou
    R.add('H3', 'mapa', 51, line([349, -10450, 88], [390, -10800, 82], [150, -11200, -40], [210, -11500, -40], 51 / FPS, (76, 76)), env(DUSK, sand=.35), note='nízký přelet nad Vltavou')
    fa = [act_js(0, fight_js(cx, cz, 90, FIGHT_MINE, FIGHT_FOES, 46, 70)), boom_at(.35, cx + 36, cz + 3, 3, 15), boom_at(.9, cx + 44, cz - 6, 3, 13)]
    R.add('H1', 'bitva', 51, rel([1.5, -16, 2.0], [1.5, -8, 2.2], [0, 30, 3.5], [0, 34, 3.5], 51 / FPS, (72, 70)), GOLD, actions=fa, rel='stage', hd=True, aimw=aim_pt(cx, cz, 90, 100),
          until='window.__game.ents.some(e=>!e.dead&&!e.b&&e.team===0&&e.target)', until_max=60, mb=3, note='tank pod Týnem')
    # 4 bitva v písečném závanu
    cx4, cz4, f4 = SPOT['nadr']
    R.add('H4', 'bitva', 51, rel([-8, -15, 6.5], [-12, -10, 8], [0, 18, 2.5], [0, 20, 2.8], 51 / FPS, (62, 60)), env(GOLD, sand=.6),
          actions=[act_js(0, fight_js(cx4, cz4, f4, FIGHT_MINE, FIGHT_FOES, 36, 70)), boom_at(.5, cx4 + 36, cz4, 3, 14)],
          rel='stage', hd=True, aimw=aim_pt(cx4, cz4, f4, 100), until='window.__game.ents.some(e=>!e.dead&&!e.b&&e.team===0&&e.target)', until_max=60, mb=2,
          title=card('Bojuj ulici po ulici', 'Skutečné domy a ulice', 'Strategie v reálném čase'), note='bitva v písečném závanu')
    # 5 dominanta
    hx, hz = lmo('hrad_katedrala')
    R.add('H5', 'mapa', 68, orbit(hx, hz, 60, 110, 430, 340, 175, 135, 25, 68 / FPS, (54, 50)), {'doy': 172, 'tod': .30, 'sand': 0.0}, title=landmark('Pražský hrad', 'Hradčany · Praha 1', t0=.2), note='Hrad')
    zx, zz = lmo('zizkov_vysilac')
    R.add('H5b', 'mapa', 51, orbit(zx, zz, 20, -20, 430, 310, 50, 130, 110, 51 / FPS, (54, 54), 3), DUSK, title=landmark('Žižkovský vysílač', 'Žižkov · Praha 3', t0=.2), note='Žižkov')
    # 6 armáda: tři rychlé záběry
    for sid, tp, tm, units, mv, kind, spot, ev in (
            ('H6a', 'tank', 0, [('tank', 0, 0, 0), ('tank', 0, -10, 6), ('soldier', 0, -8, -3)], 40, 'veh', 'stare', GOLD),
            ('H6b', 'htank', 0, [('htank', 0, 0, 0)], 30, 'big', 'kampa', DUSK),
            ('H6c', 'raider', 0, [('raider', 0, 0, 0)], 90, 'fast', 'florenc', GOLD)):
        sx, sz, sf = SPOT[spot]
        rl, cam = hero_cam(kind, 34 / FPS)
        R.add(sid, 'bitva', 34, cam, ev, actions=[act_js(0, stage_js([list(u) for u in units], sx, sz, sf, mv, tm))], rel=rl, hd=True,
              aimw=aim_pt(sx, sz, sf, 120), mb=2, title=card('Dvě armády', 'Pražský odboj proti pouštním klanům', 'Přes 35 typů jednotek a budov') if sid == 'H6a' else None, note='armáda ' + tp)
    ax, az, af = SPOT['plato']
    rl, cam = air_cam(38, 28, 34 / FPS)
    R.add('H6d', 'bitva', 34, cam, DAY, actions=[act_js(0, stage_js([['heli', 0, 0, 0]], ax, az, af, 60, 0))], rel=rl, hd=True, aimw=aim_pt(ax, az, af, 120), mb=2, note='vrtulník')
    sx2, sz2, sf2 = SPOT['plato']
    rl, cam = air_cam(55, 27, 34 / FPS)
    R.add('H6e', 'bitva', 34, cam, DAY, actions=[act_js(0, stage_js([['strike', 0, 0, 0]], sx2, sz2, sf2, 60, 0))], rel=rl, hd=True, aimw=aim_pt(sx2, sz2, sf2, 120), mb=2, note='bitevní letoun')
    # 7 noc
    nx, nz, nf = SPOT['stare']
    # 9 povodeň
    R.add('H10', 'strateg', 51, line([1800, 3500, 22000], [1800, 1000, 19000], [1800, -8000, 0], [1800, -7800, 0], 51 / FPS, (40, 40)), {'doy': 172, 'tod': .4},
          setup=[{'op': 'js', 'code': 'const S=window.__strateg;S.newGame(5);for(let i=0;i<8;i++)S.endTurn();S.refresh();'}],
          actions=[act_js(1.0, 'const S=window.__strateg;for(let i=0;i<8;i++)S.endTurn();S.refresh();')],
          title=card('Dobuď všech 57 městských částí', 'Tažení po celé Praze', 'Kampaň'), note='strategická mapa')
    # 11 závěr
    R.add('H11', 'mapa', 76, orbit(1100, -10800, 220, 160, 1800, 1500, 700, 500, 60, 76 / FPS, (52, 48), 3), DUSK, title=end_card(), note='závěr, logo')
    R.dump()


def build_umi():
    R = Reel('umi', music(76.05, 1.4), ss=1, mb=1)
    bx, bz = lmo('karluv_most')
    R.add('U1', 'mapa', 68, line([2900, -8100, 1900], [1000, -10500, 800], [900, -10900, 100], [700, -11050, 100], 68 / FPS, (52, 48)), DAWN,
          title=card('Celá Praha', 'Měřítko 1 : 1, skutečné budovy a ulice', 'Co hra umí'), note='celá Praha')
    # den a noc: boj pod Týnem, v druhém záběru už soumrak (Mapa Prahy nemá vlastní den a noc), titulek přes oba záběry
    sx_, sz_ = SPOT['stare'][:2]
    fa = [act_js(0, fight_js(sx_, sz_, 90, FIGHT_MINE, FIGHT_FOES, 46, 70)), boom_at(.35, sx_ + 36, sz_ + 3, 3, 15), boom_at(.9, sx_ + 44, sz_ - 6, 3, 13)]
    R.add('U2', 'bitva', 54, orbit(sx_, sz_, 215, 245, 95, 80, 40, 34, 4, 54 / FPS, (62, 60), 3), {'doy': 200, 'tod': .58, 'sand': .05}, actions=fa, mb=2,
          title=card('Den a noc', 'Slunce, svítící okna, noční Praha', 'Dynamický svět', t1=-1.75), note='den, boj pod Týnem')
    R.add('U3', 'bitva', 54, orbit(sx_, sz_, 245, 275, 80, 70, 34, 30, 4, 54 / FPS, (60, 58), 3), {'doy': 172, 'tod': .82, 'sand': 0.0}, mb=2, note='soumrak, boj pokračuje')
    cx, cz, f = SPOT['nadr']
    R.add('U4', 'bitva', 68, rel([-7, -12, 3.6], [-10, -6, 4.4], [0, 20, 2.4], [0, 22, 2.8], 68 / FPS, (62, 60)), env(GOLD, sand=.95, tod=.5),
          actions=[act_js(0, fight_js(cx, cz, f, FIGHT_MINE, FIGHT_FOES, 44, 70))], rel='stage', hd=True, aimw=aim_pt(cx, cz, f, 100),
          until='window.__game.ents.some(e=>!e.dead&&!e.b&&e.team===0&&e.target)', until_max=60, mb=2, title=card('Písečná bouře', 'Viditelnost klesá, boj pokračuje', 'Počasí'), note='písečná bouře')
    # zničitelné budovy: celá budova se zřítí (zásah ve hře: osmDamage), kamera zepředu z náměstí
    R.add('U7', 'bitva', 72, orbit(1216, -10929, 175, 205, 70, 58, 24, 18, 9, 72 / FPS, (60, 58), 3), GOLD, actions=[act_js(.1, kill_bld_js(1216, -10929, 1, 10))], mb=2,
          title=card('Zničitelné budovy', 'Domy se hroutí i s posádkou', 'Bojiště se mění'), note='zřícení budovy')
    # metro: pěchota míří do vstupu stanice Muzeum (povel 'mt' jako ve hře), kamera 50 m nad vstupem
    EX, EZ = 1696, -10065
    metro = ("const g=window.__game,ox=g.WOX||0,oz=g.WOZ||0;const id0=Math.max(...g.ents.map(e=>e.id));window.__stage0=id0;"
             "let a=null,da=1e9;MET.E.forEach(e=>{const d=Math.hypot(e.ex-(%d-ox),e.ez-(%d-oz));if(d<da){da=d;a=e;}});"
             "let b=null,db=1e9;MET.E.forEach(e=>{if(e.s===a.s)return;const d=Math.hypot(e.ex-a.ex,e.ez-a.ez);if(d<db){db=d;b=e;}});"
             "const U=[[-16,4],[-19,-3],[-22,6],[-25,-5],[-28,2]];"
             "U.forEach(u=>{const e=g.spawn('soldier',0,a.ex+u[0],a.ez+u[1]);});"
             "const ids=g.ents.filter(e=>e.id>id0).map(e=>e.id);g.issueCmd({c:'mt',ids:ids,a:a.i,b:b.i});") % (EX, EZ)
    R.add('U6', 'bitva', 54, orbit(EX, EZ, 200, 240, 55, 45, 55, 48, 2, 54 / FPS, (60, 58), 3), DUSK, actions=[act_js(0, metro)], safe=False,
          title=card('Metro', 'Přesuny pěchoty pod zemí', 'Praha pod Prahou'), note='metro')
    # povodeň: záplavová území IPR Praha, výhled z výšky na údolí Vltavy v Karlíně
    R.add('U5', 'povoden4', 54, rel([0, -1500, 2300], [0, -1300, 1900], [0, 0, 0], [0, 0, 0], 54 / FPS, (50, 50)), {'doy': 172, 'tod': .45, 'sand': 0, 'rain': 0}, actions=[], rel='flood', warm=0,
          until="typeof FLD!=='undefined'&&FLD.app>=4", until_max=200, title=card('Povodeň Vltavy', 'Záplavová území podle IPR Praha', 'Počasí'), note='povodeň z výšky')
    # multiplayer: dvě barvy týmů v boji
    mx, mz, mf = SPOT['nadr']
    R.add('U10', 'bitva', 54, rel([-8, -15, 6.5], [-12, -10, 8], [0, 18, 2.5], [0, 20, 2.8], 54 / FPS, (62, 60)), DUSK,
          actions=[act_js(0, fight_js(mx, mz, mf, FIGHT_MINE, FIGHT_FOES, 36, 70)), boom_at(.5, mx + 36, mz, 3, 14)], rel='stage', hd=True, aimw=aim_pt(mx, mz, mf, 100),
          until='window.__game.ents.some(e=>!e.dead&&!e.b&&e.team===0&&e.target)', until_max=60, mb=2, title=card('Multiplayer 1 : 1', 'Poměř síly s kamarádem online', 'Hra proti hráči'), note='multiplayer')
    hx, hz, hf = SPOT['plato']
    R.add('U8', 'bitva', 68, rel([-5.5, -9, 2.6], [-8.5, -4, 3.4], [-0.8, 1.5, 1.6], [-0.8, 3, 1.7], 68 / FPS, (60, 58)), GOLD,
          actions=[act_js(0, hero_js(hx, hz, hf, 0, 0)), act_js(.35, "const g=window.__game;const e=HERO[0].ent;if(e)heroCast(0,1,e.x,e.z);"),
                   act_js(.9, "const g=window.__game;const e=HERO[0].ent;if(e){const q=g.ents.filter(u=>!u.dead&&u.team===1&&!u.b)[0];if(q)heroCast(0,2,q.x,q.z);}")],
          rel='stage', hd=True, aimw=aim_pt(hx, hz, hf, 100), mb=2, title=card('Velitel', 'Úrovně, výbava a tři schopnosti', 'Hrdina'), note='velitel')
    sx, sz, sf = SPOT['kampa']
    rl, cam = hero_cam('big', 36 / FPS)
    R.add('U8b', 'bitva', 36, cam, DUSK, actions=[act_js(0, stage_js([['htank', 0, 0, 0]], sx, sz, sf, 30, 0))], rel=rl, hd=True, aimw=aim_pt(sx, sz, sf, 120), mb=2,
          title=card('Přes 35 typů', 'Pěchota, vozidla, letectvo a budovy', 'Armáda'), note='těžký tank')
    ax, az, af = SPOT['nadr']
    rl, cam = air_cam(38, 28, 36 / FPS)
    R.add('U8c', 'bitva', 36, cam, DAY, actions=[act_js(0, stage_js([['heli', 0, 0, 0]], ax, az, af, 60, 0))], rel=rl, hd=True, aimw=aim_pt(ax, az, af, 120), mb=2, note='vrtulník')
    R.add('U9', 'strateg', 68, line([1800, 3500, 22000], [1800, 1000, 19000], [1800, -8000, 0], [1800, -7800, 0], 68 / FPS, (40, 40)), {'doy': 172, 'tod': .4},
          setup=[{'op': 'js', 'code': 'const S=window.__strateg;S.newGame(5);for(let i=0;i<8;i++)S.endTurn();S.refresh();'}],
          actions=[act_js(1.2, 'const S=window.__strateg;for(let i=0;i<8;i++)S.endTurn();S.refresh();')],
          title=card('Kampaň o pěti dějstvích', 'Od Modřan až k Pražskému hradu', 'Příběh'), note='kampaň')
    R.add('U11', 'mapa', 76, orbit(1100, -10800, 220, 160, 1800, 1500, 700, 500, 60, 76 / FPS, (52, 48), 3), DUSK, title=end_card(sub='Zdarma, bez instalace'), note='závěr, logo')
    R.dump()


BUILDERS = {'dominanty': build_dominanty, 'armada': build_armada, 'hra': build_hra, 'umi': build_umi}

if __name__ == '__main__':
    names = sys.argv[1:] or list(BUILDERS)
    for n in names:
        BUILDERS[n]()
