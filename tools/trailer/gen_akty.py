"""Generátor scénářů reelů akt1-5 (zapisuje tools/trailer/reels/aktN.json). Spuštění: python3 gen_akty.py [1 2 ...]"""
import json, math, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = 0.5625            # doba (s), takt = 4 doby = 2,25 s
LEGX_X = [-224.35019038880563, 0.9924898589497954, -0.1371017285613742, 1.2783238919753822e-08, 1.8591612444790868e-07, 7.578621694843184e-11]
LEGX_Z = [57.142354245384126, 0.13655848455310024, 0.996437881055264, -9.258974199201654e-08, 2.5668166578379043e-08, -8.704373435608841e-10]


def leg(a, b):
    f = lambda c: c[0] + c[1] * a + c[2] * b + c[3] * a * a + c[4] * a * b + c[5] * b * b
    return [round(f(LEGX_X)), round(f(LEGX_Z))]


LM = {l['id']: l for l in json.load(open(os.path.join(ROOT, 'data/landmarks/manifest.json')))['landmarks']}


def lm(i):
    o = LM[i]['origin']; b = LM[i]['bbox_local']
    return o[0] + (b[0][0] + b[1][0]) / 2, o[2] + (b[0][2] + b[1][2]) / 2, b[1][1]


# ---------- prostředí ----------
ENV = {
    'dawn': dict(doy=172, tod=0.31, sand=0.04),
    'day': dict(doy=200, tod=0.5, sand=0.0),
    'noon': dict(doy=200, tod=0.47, sand=0.0),
    'overcast': dict(doy=250, tod=0.66, sand=0.0, rain=0.3),
    'storm': dict(doy=250, tod=0.6, sand=0.0, rain=0.5),
    'dusk': dict(doy=172, tod=0.72, sand=0.05),
    'night': dict(doy=172, tod=0.84, sand=0.0),
    'gold': dict(doy=172, tod=0.69, sand=0.05),
}

# ---------- sestavy jednotek: (typ, tým, vpřed, bokem) ----------
def U(lst, team):
    return [[t, team, f, r] for (t, f, r) in lst]


OWN_G = [('tank', -34, -7), ('tank', -40, 9), ('soldier', -26, -3), ('soldier', -28, 4), ('soldier', -24, 10), ('soldier', -30, -11), ('rocket', -33, 0), ('rocket', -22, -9), ('htank', -48, 0)]
OWN_FULL = OWN_G + [('heli', -62, -14)]
FOE_FULL = [('tank', 40, -9), ('tank', 48, 10), ('rocket', 36, 3), ('rocket', 44, -2), ('soldier', 34, -14), ('soldier', 38, 14), ('soldier', 30, 0), ('soldier', 42, 6), ('mg', 52, 0)]
OWN_ARMOR = [('tank', -30, -8), ('tank', -34, 8), ('htank', -42, 0), ('tank', -48, -12), ('soldier', -24, 5), ('soldier', -22, -4), ('rocket', -26, 12), ('arty', -56, 0)]
FOE_ARMOR = [('raider', 38, -10), ('raider', 44, 8), ('tank', 50, 0), ('rocket', 34, 5), ('soldier', 32, -6), ('soldier', 36, 12), ('mg', 56, -4)]
OWN_INF = [('hero', -22, 0), ('soldier', -26, -6), ('soldier', -28, 5), ('soldier', -24, 11), ('soldier', -30, -12), ('rocket', -27, 0), ('sniper', -33, 7), ('medic', -36, -3), ('tank', -42, -9)]
FOE_INF = [('soldier', 32, -10), ('soldier', 36, 8), ('soldier', 30, 2), ('rocket', 38, -3), ('soldier', 42, 13), ('tank', 52, 0), ('soldier', 34, -16)]
OWN_AIR = [('tank', -32, -8), ('soldier', -24, 4), ('soldier', -26, -6), ('rocket', -28, 9), ('heli', -48, -6), ('heli', -56, 10), ('strike', -70, 0), ('aav', -40, 12)]
FOE_AIR = [('tank', 42, -6), ('tank', 50, 9), ('rocket', 36, 0), ('soldier', 32, -12), ('soldier', 34, 13), ('mg', 56, 3)]


def stage_js(c, A, own, foe, tgt=95, back=40):
    """Vlastní a nepřátelské jednotky ve formaci na bodě c (svět W2) ve směru A (rad), pak postup k cíli."""
    U_ = json.dumps(U(own, 0) + U(foe, 1), ensure_ascii=False)
    return ("const g=window.__game,ox=g.WOX||0,oz=g.WOZ||0;const A=%.6f,CX=%.6f,CZ=%.6f,fx=Math.cos(A),fz=Math.sin(A);"
            "const P=(f,r)=>{const x0=CX+fx*f-fz*r-ox,z0=CZ+fz*f+fx*r-oz;for(let k=0;k<50;k++){const a=k*2.4,q=k*1.6;const x=x0+Math.cos(a)*q,z=z0+Math.sin(a)*q;if(g.walkable(x,z))return [x,z];}return [x0,z0];};"
            "if(window.__stage0){const od=g.ents.filter(e=>!e.dead&&!e.b&&e.id>window.__stage0);od.forEach(e=>{e.hp=0;e.dead=true;});}"
            "const id0=Math.max(...g.ents.map(e=>e.id));window.__stage0=id0;const U=%s;U.forEach(u=>{const p=P(u[2],u[3]);g.spawn(u[0],u[1],p[0],p[1]);});"
            "const mine=g.ents.filter(e=>e.id>id0&&e.team===0).map(e=>e.id);const th=g.ents.filter(e=>e.id>id0&&e.team===1).map(e=>e.id);"
            "const tx=CX+fx*%.6f-ox,tz=CZ+fz*%.6f-oz;g.issueCmd({c:'am',ids:mine,x:tx,z:tz});"
            "const mx=CX-fx*%.6f-ox,mz=CZ-fz*%.6f-oz;g.issueCmd({c:'am',ids:th,x:mx,z:mz});") % (A, c[0], c[1], U_, tgt, tgt, back, back)


def boom_js(team, idx, size, kinds=("tank", "htank", "raider", "rocket", "soldier")):
    ks = json.dumps(list(kinds))
    return ("const g=window.__game;const K=%s;const q=g.ents.filter(e=>!e.dead&&e.team===%d&&e.id>(window.__stage0||0)&&!e.b&&K.includes(e.type));const e=q[%d];"
            "if(e){boom(e.x,e.z,H(e.x,e.z)+2,%d,0xffa040);damage(e,99999,null);}") % (ks, team, idx, size)


def boomat(t, x, z, size=18, col='0xff8030', dy=6):
    return dict(t=round(t, 3), op='js', code="const g=window.__game,ox=g.WOX||0,oz=g.WOZ||0;const x=%d-ox,z=%d-oz;boom(x,z,H(x,z)+%d,%d,%s);" % (x, z, dy, size, col))


def stage_actions(c, A, own, foe, booms, tgt=95, extra=None):
    a = [dict(t=0, op='js', code=stage_js(c, A, own, foe, tgt))] + (extra or [])
    for (t, team, idx, size, kinds) in booms:
        a.append(dict(t=round(t, 3), op='js', code=boom_js(team, idx, size, kinds or ("tank", "htank", "raider", "rocket", "soldier"))))
    return a


def kf(t, p, l, fov=50, roll=0):
    d = dict(t=round(t, 3), p=[round(v, 1) for v in p], l=[round(v, 1) for v in l], fov=fov)
    if roll:
        d['roll'] = roll
    return d


class Reel:
    def __init__(self, n, note, music, hits):
        self.n = n
        self.d = dict(hide_star=True, fps=30, ss=1, mb=1, music=dict(file='determined_pursuit_loop.wav', start=music, fade_in=0.15, fade_out=1.5),
                      beats=dict(start_s=music, bar_s=2.25, beat_s=B, hits_s=[round(i * 2.25, 3) for i in range(12)], note=hits), _note=note,
                      scenes={}, titles=[], shots=[])
        self.t = 0.0
        self.k = 0

    def scene(self, sid, kind, **kw):
        self.d['scenes'][sid] = dict(kind=kind, **kw)

    def shot(self, scene, beats, env, cam, cut='hard', **kw):
        """cam = klíčové snímky kamery (relativní k jednotkám nebo W2 absolutně podle kw['rel'])."""
        self.k += 1
        dur = round(beats * B, 4)
        s = dict(id='%s%02d' % ('K', self.k), title=kw.pop('title', ''), scene=scene, dur=dur, cut=cut, env=dict(ENV[env]), cam=cam, ease=kw.pop('ease', 'lin'))
        s.update(kw)
        s['t0'] = self.t
        self.t += dur
        self.d['shots'].append(s)
        return s

    def stage(self, scene, beats, env, c, A, own, foe, cam, booms, aim=None, tgt=95, cut='hard', extra=None, **kw):
        aim = aim or [c[0] + math.cos(A) * 95, c[1] + math.sin(A) * 95]
        extra = list(extra or [])
        return self.shot(scene, beats, env, cam, cut=cut, actions=stage_actions(c, A, own, foe, booms, tgt, extra),
                         until="window.__game.ents.some(e=>!e.dead&&!e.b&&e.team===0&&e.target)", until_max=60,
                         rel='stage', hd=True, aimw=[round(aim[0]), round(aim[1])], **kw)

    def title(self, t0, t1, style, text='', sub='', **kw):
        d = dict(t0=round(t0, 3), t1=round(t1, 3), style=style)
        if text:
            d['text'] = text
        if sub:
            d['sub'] = sub
        d.update(kw)
        self.d['titles'].append(d)

    def save(self):
        # id a title podle pořadí
        for i, s in enumerate(self.d['shots']):
            s['title'] = s['title'] or s['id']
            s.pop('t0', None)
        p = os.path.join(ROOT, 'tools/trailer/reels/akt%d.json' % self.n)
        json.dump(self.d, open(p, 'w'), ensure_ascii=False, indent=1)
        beats = self.t / B
        print('akt%d: %.2f s = %.1f dob, %d záběrů' % (self.n, self.t, beats, len(self.d['shots'])))


def orbit(cx, cz, a0, a1, d0, d1, h0, h1, lh, fov0=50, fov1=46, dur=2.0, lx=None, lz=None):
    """Kamera kolem bodu: azimut a (rad), vzdálenost d (m), výška AGL h; cíl pohledu ve výšce lh."""
    lx = cx if lx is None else lx
    lz = cz if lz is None else lz
    return [kf(0, [cx + math.cos(a0) * d0, cz + math.sin(a0) * d0, h0], [lx, lz, lh], fov0),
            kf(dur, [cx + math.cos(a1) * d1, cz + math.sin(a1) * d1, h1], [lx, lz, lh], fov1)]


def fly(p0, l0, p1, l1, dur, fov0=52, fov1=48):
    return [kf(0, p0, l0, fov0), kf(dur, p1, l1, fov1)]


def rel(p0, l0, p1, l1, dur, fov0=58, fov1=54):
    return [kf(0, p0, l0, fov0), kf(dur, p1, l1, fov1)]


def end_title(R, start_beat=44):
    R.title(start_beat * B - 0.02, R.t, 'end', fi=0.4, fo=0.2)


exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reels_akty_def.py')).read())
