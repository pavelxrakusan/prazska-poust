"""Scénář trailerů: záběry, kamery, titulky. build(fmt) vrací všechno, co potřebuje render.py a music.py.

Souřadnice: x na východ, z na jih, výšky v metrech nad terénem (AGL). Slunce je vždy na straně +x, proto kamery koukají
převážně na západ (-x) nebo kolmo, jinak se přes obraz převalí „god rays“ a scéna se vypálí do běla.
Klíč kamery: [t, ex, ez, eh, lx, lz, lh, fov] (oko, cíl, svislý fov). Se `anchor` jsou x,z relativní ke vůdci skupiny:
(side, fwd) v souřadnicích natočených o `rot` (rot = směr jízdy, atan2(dx,dz)).
"""
import math

SIZE = {'16x9': (1920, 1080), '9x16': (1080, 1920)}
DRAFT = {'16x9': (1280, 720), '9x16': (540, 960)}
BPM = 96
BAR = 4 * 60.0 / BPM     # 2,5 s

SAND = '#ecd9b0'
TEAL = '#3de6d3'
WEST = -math.pi / 2      # směr jízdy na západ


# ------------------------------------------------------------------ pomocné konstruktory záběrů
def tod(hour_t):
    """Herní čas pro denní dobu: TOD=(0.30+time/1500)%1. Např. dawn=-45 (TOD .27), ráno 0, poledne 300, soumrak 600, noc 975."""
    return hour_t


def unit(t, type, team, x, z, face=0, g=None, order=None, fs=None, alt=None):
    o = {'t': t, 'op': 'unit', 'type': type, 'team': team, 'x': x, 'z': z, 'face': face}
    if g: o['g'] = g
    if order: o['order'] = order
    if fs: o['fs'] = fs
    if alt: o['alt'] = alt
    return o


def line(t, a, b, n, team, type=None, types=None, g=None, order=None, fs=None, jit=0, face=None):
    o = {'t': t, 'op': 'line', 'a': a, 'b': b, 'n': n, 'team': team, 'g': g}
    if type: o['type'] = type
    if types: o['types'] = types
    if order: o['order'] = order
    if fs: o['fs'] = fs
    if jit: o['jit'] = jit
    if face is not None: o['face'] = face
    return o


def boom(t, x, z, size=8, y=1, col=0xffb347, shake=0):
    return {'t': t, 'op': 'boom', 'x': x, 'z': z, 'size': size, 'y': y, 'col': col, 'shake': shake}


def shot(id, dur, spec_tod, keys, ops=(), warm=0, anchor=None, rot=0, ease=.3, trees='all', seed=None, nofire=False):
    return {'id': id, 'nofire': nofire, 'dur': dur, 'tod': spec_tod, 'warm': warm, 'ops': list(ops), 'trees': trees,
            'cam': {'keys': keys, 'anchor': anchor, 'rot': rot, 'ease': ease}, 'seed': seed}


# ------------------------------------------------------------------ titulky
def _txt(t0, t1, text, x, y, size, c='#fff', align='left', sp=0, **kw):
    d = {'k': 'text', 't0': t0, 't1': t1, 'text': text, 'x': x, 'y': y, 'size': size, 'c': c, 'align': align, 'sp': sp}
    d.update(kw); return d


def claim(fmt, t0, t1, lines, sub=None, y=None):
    """Pruh s výrazným textem vlevo dole (16:9) nebo ve spodní třetině uprostřed (9:16). lines = řádky velkého textu."""
    W, H = SIZE[fmt]
    out = []
    if fmt == '16x9':
        size = 66; x = 150; y0 = (y or .80) * H
        n = len(lines)
        base = y0 - (n - 1) * size * 1.15
        out.append({'k': 'rect', 't0': t0, 't1': t1, 'x': x - 30, 'y': base - size * .86, 'w': 7, 'h': (n - 1) * size * 1.15 + size * 1.0 + (52 if sub else 0), 'c': TEAL, 'a': 1, 'fi': .5})
        for i, l in enumerate(lines):
            out.append(_txt(t0 + i * .12, t1, l, x, base + i * size * 1.15, size, '#fff', 'left', 5))
        if sub:
            out.append(_txt(t0 + .3, t1, sub, x, base + (n - 1) * size * 1.15 + 54, 31, SAND, 'left', 2, wt=500))
    else:
        size = 60; x = W / 2; y0 = (y or .70) * H
        n = len(lines)
        base = y0 - (n - 1) * size * 1.2
        for i, l in enumerate(lines):
            out.append(_txt(t0 + i * .12, t1, l, x, base + i * size * 1.2, size, '#fff', 'center', 4))
        out.append({'k': 'rect', 't0': t0, 't1': t1, 'x': x, 'y': base + (n - 1) * size * 1.2 + 24, 'w': 180, 'h': 6, 'c': TEAL, 'a': 1, 'grow': 1, 'align': 'center', 'fi': .6})
        if sub:
            out.append(_txt(t0 + .3, t1, sub, x, base + (n - 1) * size * 1.2 + 80, 32, SAND, 'center', 1, wt=500))
    return out


def title_card(fmt, t0, t1):
    W, H = SIZE[fmt]
    o = [{'k': 'dim', 't0': t0, 't1': t1, 'a0': .42, 'a1': .58, 'fi': 1.0, 'fo': .1}]
    if fmt == '16x9':
        cx = W / 2
        o.append(_txt(t0 + .15, t1, 'PRAŽSKÁ POUŠŤ', cx, H * .45, 150, '#fff', 'center', 16, sp0=60, spd=1.8, glow='rgba(61,230,211,.55)', fi=.9))
        o.append({'k': 'rect', 't0': t0 + .9, 't1': t1, 'x': cx, 'y': H * .45 + 30, 'w': 560, 'h': 5, 'c': TEAL, 'align': 'center', 'grow': 1, 'fi': .8})
        o.append(_txt(t0 + 1.2, t1, 'BITVA O JIŽNÍ PRAHU', cx, H * .45 + 104, 52, SAND, 'center', 12))
        o.append(_txt(t0 + 2.1, t1, 'Real-time strategie zdarma v prohlížeči', cx, H * .45 + 180, 40, '#fff', 'center', 1, wt=500))
        o.append({'k': 'rect', 't0': t0 + 2.7, 't1': t1, 'x': cx - 430, 'y': H * .45 + 226, 'w': 860, 'h': 78, 'c': 'rgba(61,230,211,.16)', 'fi': .5})
        o.append(_txt(t0 + 2.8, t1, 'pavelxrakusan.github.io/prazska-poust', cx, H * .45 + 280, 41, TEAL, 'center', 1, wt=700))
        o.append(_txt(t0 + 3.4, t1, '© 2026 Pavel X. Rakušan · airepublic.cz', cx, H * .93, 27, SAND, 'center', 1, wt=500))
    else:
        cx = W / 2
        o.append(_txt(t0 + .15, t1, 'PRAŽSKÁ', cx, H * .35, 150, '#fff', 'center', 14, sp0=22, spd=1.8, glow='rgba(61,230,211,.55)', fi=.9))
        o.append(_txt(t0 + .35, t1, 'POUŠŤ', cx, H * .35 + 160, 150, '#fff', 'center', 14, sp0=22, spd=1.8, glow='rgba(61,230,211,.55)', fi=.9))
        o.append({'k': 'rect', 't0': t0 + .9, 't1': t1, 'x': cx, 'y': H * .35 + 205, 'w': 420, 'h': 5, 'c': TEAL, 'align': 'center', 'grow': 1, 'fi': .8})
        o.append(_txt(t0 + 1.2, t1, 'BITVA O JIŽNÍ PRAHU', cx, H * .35 + 275, 44, SAND, 'center', 8))
        o.append(_txt(t0 + 2.0, t1, 'Real-time strategie', cx, H * .35 + 365, 42, '#fff', 'center', 1, wt=500))
        o.append(_txt(t0 + 2.2, t1, 'zdarma v prohlížeči', cx, H * .35 + 418, 42, '#fff', 'center', 1, wt=500))
        o.append({'k': 'rect', 't0': t0 + 2.7, 't1': t1, 'x': 40, 'y': H * .35 + 465, 'w': W - 80, 'h': 74, 'c': 'rgba(61,230,211,.16)', 'fi': .5})
        o.append(_txt(t0 + 2.8, t1, 'pavelxrakusan.github.io/prazska-poust', cx, H * .35 + 515, 36, TEAL, 'center', 0, wt=700))
        o.append(_txt(t0 + 3.4, t1, '© 2026 Pavel X. Rakušan · airepublic.cz', cx, H * .35 + 610, 28, SAND, 'center', 1, wt=500))
    return o


# ------------------------------------------------------------------ scénář
def build(fmt, draft=False):
    return (_build_16x9 if fmt == '16x9' else _build_9x16)(fmt)


# Místa (ověřeno průzkumem mapy; slunce je na +x, kamery koukají na západ)
ST = {'a': [545, -1636], 'b': [330, -1626]}        # ulice mezi panelovými deskami (sídliště), osa x, z ≈ -1630
FO = [880, -1156]                                   # les východně od sídliště
AF = [268, 173]                                     # letiště Točná: rovina bez budov


def _build_16x9(fmt):
    S = []; items = []; fades = []; hits = []
    t = 0.0

    def add(sh, claim_items=None):
        nonlocal t
        sh['seed'] = 777 + len(S) * 101
        s = {'id': sh['id'], 't0': t, 't1': t + sh['dur'], 'spec': dict(sh)}
        S.append(s)
        if claim_items:
            items.extend(claim_items(t))
        hits.append(t)
        t += sh['dur']

    # 1. úvod: úsvit nad údolím, mlha (0-5)
    add(shot('intro', 5.0, -45, [[0, 1500, -1050, 150, 700, -1050, -5, 52], [5, 1050, -1010, 110, 250, -1000, -15, 52]], trees='all', nofire=True),
        lambda t0: [_txt(t0 + .9, t0 + 4.6, 'PRAHA 12.', 150, 760, 96, '#fff', 'left', 10, fi=.8, sp0=40, spd=1.6),
                    _txt(t0 + 1.5, t0 + 4.6, 'ROK NULA.', 150, 880, 96, TEAL, 'left', 10, fi=.8, sp0=40, spd=1.6)])
    # 2. sídliště, nízký přelet ulicí (5-10)
    add(shot('street', 5.0, 15, [[0, 610, -1631, 30, 380, -1630, 12, 52], [5, 430, -1631, 22, 150, -1630, 14, 52]], trees='none'),
        lambda t0: claim(fmt, t0 + .6, t0 + 4.4, ['SKUTEČNÁ MAPA 1 : 1'], 'Ulice a budovy z OpenStreetMap, výškopis ČÚZK', y=.84))
    # 3. kolona tanků ulicí (10-15)
    add(shot('column', 5.0, 300, [[0, -3, 44, 2.8, 0, -10, 2.2, 48], [5, -3, 18, 3.0, 0, -12, 2.4, 48]],
             ops=[line(-6, [440, -1636], [522, -1636], 5, 0, types=['htank', 'tank', 'tank', 'scout', 'tank'], g='col', order=['move', -300, 0], fs=.5, face=WEST)],
             anchor='col', rot=WEST, trees='none', warm=4),
        lambda t0: claim(fmt, t0 + .5, t0 + 4.4, ['TANKY V ULICÍCH'], 'Pražský odboj proti pouštním klanům', y=.2))
    # 4. vrtulníky a drony nad letištěm (15-20)
    add(shot('air', 5.0, 120, [[0, -20, -26, 38, 4, 12, 36, 58], [5, -16, -8, 34, 2, 30, 30, 58]],
             ops=[line(-8, [AF[0] + 260, AF[1] - 20], [AF[0] + 230, AF[1] + 40], 3, 0, type='heli', g='heli', order=['amove', -500, 0], fs=.8, face=WEST),
                  line(-8, [AF[0] - 30, AF[1] - 50], [AF[0] - 30, AF[1] + 60], 4, 1, types=['tank', 'soldier', 'tank', 'rocket'], g='foe', order=['amove', 200, 0], face=-WEST, jit=3),
                  unit(-8, 'drone', 0, AF[0] + 300, AF[1] + 10, WEST, g='dr', order=['move', AF[0] - 400, AF[1] + 10])],
             anchor='heli', rot=WEST, trees='noshadow', warm=8),
        lambda t0: claim(fmt, t0 + .5, t0 + 4.4, ['VRTULNÍKY A DRONY'], 'Vzduch, souš i dělostřelectvo v jedné bitvě', y=.2))
    # 5. bitva v ulici (20-25)
    add(shot('clash', 5.0, 90, [[0, 486, -1627, 4.2, 410, -1634, 3, 52], [5, 470, -1627, 4.5, 400, -1634, 3.2, 52]],
             ops=[line(-6, [478, -1639], [478, -1625], 8, 0, types=['tank', 'soldier', 'soldier', 'rocket', 'soldier', 'tank', 'soldier', 'rocket'], g='a', order=['amove', -140, 0], face=WEST, jit=3),
                  line(-6, [378, -1639], [378, -1625], 8, 1, types=['tank', 'soldier', 'soldier', 'rocket', 'soldier', 'tank', 'soldier', 'rocket'], g='b', order=['amove', 140, 0], face=-WEST, jit=3),
                  {'t': -6, 'op': 'hero', 'x': 486, 'z': -1632, 'face': WEST, 'g': 'h', 'order': ['amove', -100, 0]},
                  boom(1.2, 400, -1630, 5), boom(3.0, 392, -1634, 5),
                  {'t': 1.2, 'op': 'dmg', 'x': 420, 'z': -1656, 'amt': 300}, {'t': 2.4, 'op': 'dmg', 'x': 400, 'z': -1612, 'amt': 300}],
             trees='none', warm=5),
        lambda t0: claim(fmt, t0 + .5, t0 + 4.4, ['BITVA O KAŽDÝ DŮM'], None, y=.2))
    # 6. les (25-30)
    add(shot('forest', 5.0, 30, [[0, -16, -30, 12, 0, 20, 3, 58], [5, 18, -10, 10, 0, 45, 3, 58]],
             ops=[line(-6, [FO[0] + 60, FO[1] - 10], [FO[0] + 60, FO[1] + 20], 3, 0, type='tank', g='f', order=['move', -240, 0], face=WEST, fs=.8)],
             anchor='f', rot=WEST, trees='all', warm=4),
        lambda t0: claim(fmt, t0 + .5, t0 + 4.4, ['LES PRYČ'], 'Tanky drtí stromy a ničí budovy', y=.2))
    # 7. noc (30-35)
    add(shot('night', 5.0, 975, [[0, -4, -50, 4.5, 0, 20, 4, 55], [5, 6, -26, 6, 0, 30, 3, 55]],
             ops=[line(-5, [500, -1628], [470, -1628], 4, 0, types=['tank', 'soldier', 'rocket', 'tank'], g='a', order=['amove', -150, 0], face=WEST, jit=2),
                  line(-5, [350, -1640], [350, -1625], 4, 1, types=['tank', 'soldier', 'rocket', 'tank'], g='b', order=['amove', 150, 0], face=-WEST, jit=2)],
             anchor='b', rot=WEST, trees='none', warm=6),
        lambda t0: claim(fmt, t0 + .5, t0 + 4.4, ['DEN I NOC'], 'Svítící okna, lampy, záblesky výstřelů', y=.2))
    # 8. červ (35-37.5)
    add(shot('worm', 2.5, 600, [[0, AF[0] - 96, AF[1] - 44, 2.6, AF[0] - 152, AF[1] + 4, 8, 50], [2.5, AF[0] - 102, AF[1] - 38, 3.2, AF[0] - 152, AF[1] + 4, 9, 50]],
             ops=[line(-1, [AF[0] - 140, AF[1] - 14], [AF[0] - 140, AF[1] + 14], 3, 0, type='tank', g='t', face=-WEST),
                  line(-1, [AF[0] - 134, AF[1] - 18], [AF[0] - 134, AF[1] + 18], 4, 0, type='soldier', g='s', face=-WEST),
                  {'t': .1, 'op': 'worm', 'x': AF[0] - 150, 'z': AF[1], 'life': 12}, {'t': .15, 'op': 'shake', 'v': .6}],
             trees='noshadow', warm=3, nofire=True),
        lambda t0: claim(fmt, t0 + .3, t0 + 2.3, ['POZOR NA ČERVA'], None, y=.2))
    # 9. velitel (37.5-42.5)
    add(shot('hero', 5.0, 560, [[0, -7, -9, 1.9, 5, 60, 5, 55], [5, -6, -4, 2.6, 2, 70, 8, 55]],
             ops=[{'t': -8, 'op': 'hero', 'x': AF[0] + 40, 'z': AF[1], 'face': WEST, 'g': 'h'},
                  line(-8, [AF[0] - 50, AF[1] - 30], [AF[0] - 50, AF[1] + 30], 4, 1, types=['tank', 'soldier', 'rocket', 'tank'], g='foe', face=-WEST, jit=3),
                  line(-8, [AF[0] + 36, AF[1] - 14], [AF[0] + 36, AF[1] + 14], 5, 0, type='soldier', g='sq', order=['amove', -50, 0], face=WEST, jit=2),
                  {'t': .3, 'op': 'cast', 'i': 2, 'x': AF[0] - 50, 'z': AF[1]}],
             anchor='h', rot=WEST, trees='noshadow', warm=8),
        lambda t0: claim(fmt, t0 + .5, t0 + 4.4, ['VELITEL A JEHO SCHOPNOSTI'], 'Dovednosti, výbava, dělostřelecký úder', y=.2))
    # 10. závěrečná karta (42.5-50)
    t_title = t
    add(shot('card', 7.5, 640, [[0, -380, -1305, 42, -414, -1345, 14, 50], [7.5, -440, -1290, 34, -414, -1345, 16, 50]], trees='noshadow', nofire=True),
        lambda t0: title_card(fmt, t0 + .3, t0 + 7.5))
    # přechody
    fades.append({'t0': 0, 't1': .9, 'a0': 1, 'a1': 0, 'c': '#000'})
    for s in S[1:]:
        tt = s['t0']
        fades.append({'t0': tt, 't1': tt + .2, 'a0': .55, 'a1': 0, 'c': '#000'})
    fades.append({'t0': t_title, 't1': t_title + .25, 'a0': .9, 'a1': 0, 'c': '#fff'})
    fades.append({'t0': t - 1.0, 't1': t, 'a0': 0, 'a1': 1, 'c': '#000'})
    dur = t
    sections = [[0, 'intro'], [10, 'build'], [20, 'battle'], [35, 'climax'], [t_title, 'title']]
    risers = [[7.5, 10.0], [17.5, 20.0], [32.5, 35.0], [t_title - 2.5, t_title]]
    return {'dur': dur, 'bpm': BPM, 'shots': S, 'items': items, 'fades': fades, 'sections': sections, 'title_t': t_title, 'risers': risers,
            'hits': [{'t': h} for h in hits[1:-1]] + [{'t': t_title, 'big': True}], 'fade_out': 2.5,
            'thumbs': [t_title + 5.5, S[4]['t0'] + 3.0, S[8]['t0'] + 3.0]}


def _build_9x16(fmt):
    """Samostatně komponované záběry na výšku (vertikální fov 66-72, subjekt uprostřed, titulky v bezpečné zóně 15-85 %)."""
    S = []; items = []; fades = []; hits = []
    t = 0.0

    def add(sh, claim_items=None):
        nonlocal t
        sh['seed'] = 777 + len(S) * 101
        s = {'id': sh['id'], 't0': t, 't1': t + sh['dur'], 'spec': dict(sh)}
        S.append(s)
        if claim_items:
            items.extend(claim_items(t))
        hits.append(t)
        t += sh['dur']

    add(shot('intro', 5.0, -45, [[0, 1500, -1050, 150, 700, -1050, -20, 70], [5, 1050, -1010, 110, 250, -1000, -25, 70]], trees='all', nofire=True),
        lambda t0: [_txt(t0 + .9, t0 + 4.6, 'PRAHA 12.', 540, 560, 112, '#fff', 'center', 10, fi=.8, sp0=40, spd=1.6),
                    _txt(t0 + 1.5, t0 + 4.6, 'ROK NULA.', 540, 690, 112, TEAL, 'center', 10, fi=.8, sp0=40, spd=1.6)])
    add(shot('street', 5.0, 15, [[0, 610, -1631, 26, 380, -1630, 10, 72], [5, 430, -1631, 20, 150, -1630, 12, 72]], trees='none'),
        lambda t0: claim(fmt, t0 + .6, t0 + 4.4, ['SKUTEČNÁ', 'MAPA 1 : 1'], 'Ulice a budovy z OpenStreetMap', y=.72))
    add(shot('column', 5.0, 300, [[0, -3, 42, 2.8, 0, -10, 2.2, 60], [5, -3, 18, 3.0, 0, -12, 2.4, 60]],
             ops=[line(-6, [440, -1636], [522, -1636], 5, 0, types=['htank', 'tank', 'tank', 'scout', 'tank'], g='col', order=['move', -300, 0], fs=.5, face=WEST)],
             anchor='col', rot=WEST, trees='none', warm=4),
        lambda t0: claim(fmt, t0 + .5, t0 + 4.4, ['TANKY', 'V ULICÍCH'], 'Pražský odboj proti pouštním klanům', y=.26))
    add(shot('clash', 5.0, 90, [[0, 486, -1627, 4.2, 410, -1634, 3, 62], [5, 470, -1627, 4.5, 400, -1634, 3.2, 62]],
             ops=[line(-6, [478, -1639], [478, -1625], 8, 0, types=['tank', 'soldier', 'soldier', 'rocket', 'soldier', 'tank', 'soldier', 'rocket'], g='a', order=['amove', -140, 0], face=WEST, jit=3),
                  line(-6, [378, -1639], [378, -1625], 8, 1, types=['tank', 'soldier', 'soldier', 'rocket', 'soldier', 'tank', 'soldier', 'rocket'], g='b', order=['amove', 140, 0], face=-WEST, jit=3),
                  {'t': -6, 'op': 'hero', 'x': 486, 'z': -1632, 'face': WEST, 'g': 'h', 'order': ['amove', -100, 0]},
                  boom(1.2, 400, -1630, 5), boom(3.0, 392, -1634, 5),
                  {'t': 1.2, 'op': 'dmg', 'x': 420, 'z': -1656, 'amt': 300}, {'t': 2.4, 'op': 'dmg', 'x': 400, 'z': -1612, 'amt': 300}],
             trees='none', warm=5),
        lambda t0: claim(fmt, t0 + .5, t0 + 4.4, ['BITVA', 'O KAŽDÝ DŮM'], None, y=.26))
    add(shot('night', 2.5, 975, [[0, -4, -50, 4.5, 0, 20, 4, 68], [2.5, 6, -26, 6, 0, 30, 3, 68]],
             ops=[line(-5, [500, -1628], [470, -1628], 4, 0, types=['tank', 'soldier', 'rocket', 'tank'], g='a', order=['amove', -150, 0], face=WEST, jit=2),
                  line(-5, [350, -1640], [350, -1625], 4, 1, types=['tank', 'soldier', 'rocket', 'tank'], g='b', order=['amove', 150, 0], face=-WEST, jit=2)],
             anchor='b', rot=WEST, trees='none', warm=6),
        lambda t0: claim(fmt, t0 + .3, t0 + 2.3, ['DEN I NOC'], None, y=.26))
    add(shot('worm', 2.5, 600, [[0, AF[0] - 96, AF[1] - 44, 2.6, AF[0] - 152, AF[1] + 4, 9, 60], [2.5, AF[0] - 102, AF[1] - 38, 3.2, AF[0] - 152, AF[1] + 4, 10, 60]],
             ops=[line(-1, [AF[0] - 140, AF[1] - 14], [AF[0] - 140, AF[1] + 14], 3, 0, type='tank', g='t', face=-WEST),
                  line(-1, [AF[0] - 134, AF[1] - 18], [AF[0] - 134, AF[1] + 18], 4, 0, type='soldier', g='s', face=-WEST),
                  {'t': .1, 'op': 'worm', 'x': AF[0] - 150, 'z': AF[1], 'life': 12}, {'t': .15, 'op': 'shake', 'v': .6}],
             trees='noshadow', warm=3, nofire=True),
        lambda t0: claim(fmt, t0 + .3, t0 + 2.3, ['POZOR', 'NA ČERVA'], None, y=.26))
    t_title = t
    add(shot('card', 5.0, 640, [[0, -380, -1305, 42, -414, -1345, 14, 62], [5, -440, -1290, 34, -414, -1345, 16, 62]], trees='noshadow', nofire=True),
        lambda t0: title_card(fmt, t0 + .2, t0 + 5.0))
    fades.append({'t0': 0, 't1': .8, 'a0': 1, 'a1': 0, 'c': '#000'})
    for s in S[1:]:
        fades.append({'t0': s['t0'], 't1': s['t0'] + .2, 'a0': .55, 'a1': 0, 'c': '#000'})
    fades.append({'t0': t_title, 't1': t_title + .25, 'a0': .9, 'a1': 0, 'c': '#fff'})
    fades.append({'t0': t - 1.0, 't1': t, 'a0': 0, 'a1': 1, 'c': '#000'})
    sections = [[0, 'intro'], [5, 'build'], [15, 'battle'], [20, 'climax'], [t_title, 'title']]
    risers = [[3.75, 5.0], [12.5, 15.0], [t_title - 2.5, t_title]]
    return {'dur': t, 'bpm': BPM, 'shots': S, 'items': items, 'fades': fades, 'sections': sections, 'title_t': t_title, 'risers': risers,
            'hits': [{'t': h} for h in hits[1:-1]] + [{'t': t_title, 'big': True}], 'fade_out': 2.0,
            'thumbs': [t_title + 3.5, S[2]['t0'] + 2.5, S[3]['t0'] + 3.0]}
