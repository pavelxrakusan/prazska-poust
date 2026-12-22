"""Pomůcky letectva v3 (heli, hcarrier) v jazyce dronu a tanku: klínové fazetované trupy, rotory v kruhových krytech
(ducted fans) s motorovou gondolou, statory, lamelami a týmovými oblouky, krátké široké listy, kontejnery raket, kýlovky.
Dron používá starší _spol.py (ten se nemění)."""
import math
from mathutils import Vector, Matrix
import _spol as S


def wring(y, hb, zb, hw, zc, zc2, hu, zt, ridge=0.0, x=0.0):
    """Klínový řez trupu jako věž tanku: úzké dno, šikmý spodní bok k lomu (zc), svislý pás (zc..zc2), šikmý horní bok,
    plochá střecha s volitelným hřbetem (ridge)."""
    p = [(x - hb, y, zb), (x + hb, y, zb), (x + hw, y, zc)]
    if zc2 > zc + 1e-4:
        p.append((x + hw, y, zc2))
    p.append((x + hu, y, zt))
    if ridge:
        p.append((x, y, zt + ridge))
    p.append((x - hu, y, zt))
    if zc2 > zc + 1e-4:
        p.append((x - hw, y, zc2))
    p.append((x - hw, y, zc))
    return p


def refine(spec, maxlen):
    out = [tuple(spec[0])]
    for a, b in zip(spec, spec[1:]):
        n = max(1, int(math.ceil(abs(b[0] - a[0]) / maxlen)))
        for i in range(1, n + 1):
            t = i / n
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(len(a))))
    return out


def wedge(m, spec, node='body', mat='pancir', name='trup', tri=True, maxlen=0.0):
    """Klínový trup z řezů (y, hb, zb, hw, zc, zc2, hu, zt, ridge, x). Všechny řezy musí mít stejný tvar (ridge i zc2 buď
    všude, nebo nikde)."""
    sp = [list(s) + [0.0] * (10 - len(s)) for s in spec]
    # stejný počet bodů ve všech řezech: chybějící hřbet / svislý pás nahradí téměř nulovým
    if any(s[8] for s in sp):
        for s in sp:
            s[8] = s[8] or 0.002
    if any(s[5] > s[4] + 1e-4 for s in sp):
        for s in sp:
            s[5] = max(s[5], s[4] + 0.002)
    sp = [tuple(s) for s in sp]
    if maxlen:
        sp = refine(sp, maxlen)
    return m.plate([wring(*s) for s in sp], node=node, m=mat, name=name, tri=tri)


def rz(cx, cy, a):
    """Otočení kolem svislé osy procházející (cx, cy)."""
    return Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(a, 4, 'Z')


def arc(m, c, r0, r1, z0, z1, a0, a1, n=4, node='body', mat='team', name='team_oblouk', seam=0):
    """Mezikruhová výseč (oblouková deska) mezi úhly a0..a1 (radiány)."""
    cx, cy = c[0], c[1]
    secs = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        ca, sa = math.cos(a), math.sin(a)
        secs.append([(cx + r0 * ca, cy + r0 * sa, z0), (cx + r1 * ca, cy + r1 * sa, z0),
                     (cx + r1 * ca, cy + r1 * sa, z1), (cx + r0 * ca, cy + r0 * sa, z1)])
    return m.plate(secs, node=node, m=mat, name=name, seam=seam)


def duct(m, c, r_in, r_out, h, seg=16, node='body', team=((0.35, 1.25), (3.5, 4.4)), ribs=8, stators=3, stator_a=0.0,
         fan_z=None, hub_len=0.3):
    """Kruhový kryt rotoru: grafitová vnitřní stěna, pískový fazetovaný pancéřový pás se spárami, grafitové lemy nahoře
    a dole, žebra s černými lamelami, červené týmové oblouky na horním lemu (viditelné shora), uvnitř statory a motorová
    gondola. Vrací výšku osy rotoru (z), na kterou se posadí náboj (náboj se dotýká gondoly)."""
    cx, cy, cz = c
    zt, zb = cz + h / 2, cz - h / 2
    S.tube(m, (cx, cy, cz + 0.03), r_in + 0.14, r_in, h + 0.06, seg, node, 'grafit', 'kryt_stena', seam=0)
    S.tube(m, (cx, cy, cz + 0.06), r_out, r_in + 0.1, h - 0.12, seg, node, 'pancir', 'kryt')
    S.tube(m, (cx, cy, zb + 0.08), r_out + 0.03, r_in, 0.16, seg, node, 'grafit', 'kryt_lem', seam=0)
    for a0, a1 in team:
        arc(m, (cx, cy), r_in + 0.15, r_out - 0.02, zt - 0.01, zt + 0.03, a0, a1, 4, node)
    # žebra (grafit) s trojicí černých lamel mezi nimi
    for i in range(ribs):
        a = (i + 0.5) * 2 * math.pi / ribs
        m.box((0.16, 0.18, h * 0.86), (r_out + 0.05, 0, cz), node, 'grafit', name='kryt_zebro', seam=0, rot=rz(cx, cy, a))
        if i % 2 == 0:
            b = a + math.pi / ribs
            for k in (-1, 0, 1):
                m.box((0.1, 0.42, 0.06), (r_out, 0, cz + k * 0.13), node, 'cerna', name='lamela', seam=0,
                      rot=rz(cx, cy, b))
    # gondola motoru a statory (vše pod body, rotor je jen náboj a listy)
    fz = zt - 0.22 if fan_z is None else fan_z
    top = fz - hub_len / 2 + 0.01
    gh = max(0.5, top - (zb - 0.1))
    rn = max(0.3, r_in * 0.2)
    m.cyl(rn, gh, (cx, cy, top - gh / 2), 'Z', node, 'grafit', 12, name='gondola')
    m.cyl(rn * 0.75, 0.25, (cx, cy, top - gh - 0.1), 'Z', node, 'cerna', 10, r2=rn * 0.95, name='gondola_spod')
    m.cyl(rn * 1.08, 0.12, (cx, cy, top - gh * 0.45), 'Z', node, 'ocel', 12, name='gondola_krouzek')
    zs = top - gh * 0.45
    for i in range(stators):
        a = stator_a + i * 2 * math.pi / stators
        L = r_in + 0.08 - rn * 0.8
        m.box((L, 0.14, 0.3), (rn * 0.8 + L / 2, 0, zs), node, 'grafit', name='stator', seam=0, rot=rz(cx, cy, a))
    return fz


def fan(m, node, c, n, r_hub, r_tip, chord=0.75, pitch=22, tip=0.3, th=0.07, hub_len=0.3, phase=0.0):
    """Rotor do krytu (celý pod uzlem node, osa Z): grafitový náboj s ocelovým kuželem, n krátkých širokých listů
    se sklonem (pitch°) a červenou špičkou."""
    cx, cy, cz = c
    m.cyl(r_hub, hub_len, (cx, cy, cz), 'Z', node, 'grafit', 12, name='naboj_r')
    m.cyl(r_hub * 0.6, 0.22, (cx, cy, cz + hub_len / 2 + 0.1), 'Z', node, 'ocel', 10, r2=r_hub * 0.2, name='naboj_kuzel')
    p = math.radians(pitch)
    for i in range(n):
        a = phase + i * 2 * math.pi / n
        ca, sa = math.cos(a), math.sin(a)
        u = (ca, sa, 0)
        v = (-sa * math.cos(p), ca * math.cos(p), math.sin(p))
        S.blade(m, node, c, u, v, r_hub * 0.6, r_tip - tip, chord, chord * 0.9, th, 'grafit', 'list')
        S.blade(m, node, c, u, v, r_tip - tip - 0.03, r_tip, chord * 0.9, chord * 0.8, th * 1.15, 'team', 'list_tip')


def fin(m, prof, x_root, z_root, cant, thick=0.16, side=1, node='body', mat='pancir', name='kyl', off=0.0, tri=True):
    """Kýlovka z bočního profilu (y, z), vyklopená od svislice o cant° na stranu side. off = posun po normále (týmový pruh)."""
    t = math.tan(math.radians(cant))
    k = 1 / math.cos(math.radians(cant))

    def layer(d):
        return [(side * (x_root + (z - z_root) * t + d * k), y, z) for y, z in prof]
    a = layer(off - thick / 2)
    b = layer(off + thick / 2)
    return m.plate([a, b], node=node, m=mat, name=name, seam=0.04 if mat == 'pancir' else 0, tri=tri)


def launcher(m, x, y, z, L=2.0, w=0.7, hgt=0.55, rows=2, cols=2, node='body', name='raketnice'):
    """Kontejner raket ve stylu tanku: zkosený pískový kvádr, grafitová čelní rám a černé trubky s ocelovými hroty (−Y)."""
    m.box((w, L, hgt), (x, y, z), node, 'pancir', taper=(0.18, 0.04), ch=0.0, name=name, tri=True)
    m.box((w * 0.92, 0.12, hgt * 0.9), (x, y - L / 2 - 0.04, z), node, 'grafit', name=name + '_ram', seam=0)
    r = min(w / cols, hgt / rows) * 0.32
    for i in range(cols):
        for j in range(rows):
            px = x + (i - (cols - 1) / 2) * w * 0.85 / cols
            pz = z + (j - (rows - 1) / 2) * hgt * 0.8 / rows
            m.cyl(r, 0.08, (px, y - L / 2 - 0.13, pz), 'Y', node, 'cerna', 8, name=name + '_trubka')
            m.cyl(r * 0.5, 0.06, (px, y - L / 2 - 0.15, pz), 'Y', node, 'ocel', 6, r2=r * 0.2, name=name + '_hrot')
    m.box((w * 0.6, L * 0.4, 0.03), (x, y + L * 0.1, z + hgt / 2 + 0.005), node, 'team', name='team', seam=0)


def leg(m, top, foot, r=0.1, node='body', pad=0.24):
    """Krátká robustní noha: grafitová vzpěra, ocelový píst, kloub a talířová patka stojící na z = 0."""
    top, foot = Vector(top), Vector(foot)
    knee = foot + Vector((0, 0, 0.32))
    m.rod(top, knee, r, node, 'grafit', 6, 'noha')
    mid = top.lerp(knee, 0.35)
    m.rod(mid + Vector((0, 0.12, 0)), knee + Vector((0, 0.12, 0.05)), r * 0.55, node, 'ocel', 6, 'noha_pist')
    m.cyl(r * 1.4, 0.3, knee, 'X', node, 'ocel', 8, name='noha_kloub')
    m.rod(knee, (foot.x, foot.y, 0.1), r * 0.9, node, 'grafit', 6, 'noha_spod')
    m.cyl(pad, 0.12, (foot.x, foot.y, 0.06), 'Z', node, 'grafit', 10, r2=pad * 0.8, name='pata')
