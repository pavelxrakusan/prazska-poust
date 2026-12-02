"""Hudba a zvuk trailerů: vlastní syntéza v numpy/scipy (žádné cizí nahrávky ani samply = žádná licenční rizika).

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/music.py --fmt 16x9

Vstup:  .cache/trailer/work/<fmt>/plan.json (časy střihů a sekcí z render.py) a events.json (výbuchy a výstřely
        ve videu, zaznamenané při renderu, takže zvuky sedí na výbuchy v záběrech).
Výstup: .cache/trailer/work/<fmt>/audio.wav (48 kHz, 16 bit, stereo; špička -1 dBFS; hlasitost na ~-14 LUFS dorovná build.py přes ffmpeg loudnorm).
Tónina d moll, BPM z plánu (střihy jsou na dobu). Deterministické (vlastní generátor se semínkem).
Závislosti: numpy, scipy (pip install --target .cache/pylib numpy scipy imageio-ffmpeg).
"""
import os, sys, json, wave
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, '.cache', 'pylib'))
import numpy as np
from scipy import signal

SR = 48000
CACHE = os.path.join(ROOT, '.cache', 'trailer')
rng = np.random.default_rng(20260101)


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def hz(note):   # MIDI číslo -> Hz
    return 440.0 * 2 ** ((note - 69) / 12)


class Buf:
    """Stereo sběrnice o délce n vzorků."""
    def __init__(self, n):
        self.l = np.zeros(n); self.r = np.zeros(n); self.n = n

    def add(self, x, t, pan=0.0, gain=1.0):
        i0 = int(t * SR)
        if i0 >= self.n or i0 + len(x) <= 0:
            return
        a = max(0, -i0); i0 = max(0, i0)
        x = x[a:a + self.n - i0]
        # pan -1..1 (konstantní výkon)
        ang = (pan + 1) * np.pi / 4
        self.l[i0:i0 + len(x)] += x * np.cos(ang) * gain
        self.r[i0:i0 + len(x)] += x * np.sin(ang) * gain


def lp(x, fc, order=2):
    sos = signal.butter(order, min(fc, SR * .45) / (SR / 2), 'low', output='sos')
    return signal.sosfilt(sos, x)


def hp(x, fc, order=2):
    sos = signal.butter(order, fc / (SR / 2), 'high', output='sos')
    return signal.sosfilt(sos, x)


def bp(x, f0, f1, order=2):
    sos = signal.butter(order, [f0 / (SR / 2), min(f1, SR * .45) / (SR / 2)], 'band', output='sos')
    return signal.sosfilt(sos, x)


def env(n, a, r, curve=1.0):
    """Nárůst a, pak plynulý doběh r (exponenciální)."""
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(r, 1e-4) * curve)
    return e


def adsr(n, a, d, s, r):
    t = np.arange(n) / SR
    dur = n / SR
    e = np.where(t < a, t / max(a, 1e-4), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    rel = np.clip((dur - t) / max(r, 1e-4), 0, 1)
    return e * rel


def saw_stack(f, n, detune=(0.0,), harm=24, bright=1.0):
    """Aditivní pila (omezená na Nyquist) s odladěním ve centech; bright < 1 zeslabí vyšší harmonické."""
    t = np.arange(n) / SR
    out = np.zeros(n)
    for d in detune:
        fd = f * 2 ** (d / 1200)
        ph = rng.uniform(0, 2 * np.pi)
        for k in range(1, harm + 1):
            if fd * k > SR * .45:
                break
            out += np.sin(2 * np.pi * fd * k * t + ph * k) / (k ** (1 + (1 - bright) * 1.5))
    return out / len(detune) * .55


def noise(n):
    return rng.standard_normal(n)


# ------------------------------------------------------------------ nástroje
def kick(vol=1.0):
    n = int(.42 * SR); t = np.arange(n) / SR
    f = 46 + 110 * np.exp(-t / .028)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / .16)
    x += noise(n) * np.exp(-t / .004) * .35
    return np.tanh(x * 2.2) * .8 * vol


def taiko(vol=1.0, deep=1.0):
    n = int(1.6 * SR); t = np.arange(n) / SR
    f = (52 + 70 * np.exp(-t / .05)) * deep
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / .38)
    x += lp(noise(n), 600) * np.exp(-t / .09) * .9
    x += np.sin(2 * np.pi * 120 * deep * t) * np.exp(-t / .25) * .3
    return np.tanh(x * 1.6) * .9 * vol


def snare(vol=1.0):
    n = int(.4 * SR); t = np.arange(n) / SR
    x = bp(noise(n), 1500, 7500) * np.exp(-t / .09)
    x += np.sin(2 * np.pi * 190 * t) * np.exp(-t / .05) * .5
    return np.tanh(x * 1.5) * .55 * vol


def hat(vol=1.0, open_=False):
    n = int((.25 if open_ else .06) * SR); t = np.arange(n) / SR
    return hp(noise(n), 7500) * np.exp(-t / (.09 if open_ else .014)) * .25 * vol


def impact(vol=1.0, tail=3.5):
    """Velký úder: spad basu, šum, kovový dozvuk."""
    n = int(tail * SR); t = np.arange(n) / SR
    f = 28 + 90 * np.exp(-t / .12)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / 1.1) * 1.0
    x += lp(noise(n), 1800) * np.exp(-t / .35) * .9
    x += hp(noise(n), 3000) * np.exp(-t / .08) * .5
    for fr in (73.4, 110, 146.8):
        x += np.sin(2 * np.pi * fr * t) * np.exp(-t / .9) * .12
    return np.tanh(x * 1.4) * .95 * vol


def riser(dur, vol=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; u = t / dur
    x = np.zeros(n)
    for i in range(14):
        f0 = rng.uniform(180, 700); f1 = f0 * rng.uniform(4, 8)
        f = f0 * (f1 / f0) ** u
        x += np.sin(2 * np.pi * np.cumsum(f) / SR + rng.uniform(0, 6)) * .08
    nz = hp(noise(n), 1800) * (u ** 2.2) * .25
    return (x * u ** 1.5 + nz) * vol


def whoosh(dur=.9, vol=1.0, up=True):
    n = int(dur * SR); t = np.arange(n) / SR; u = t / dur
    sh = np.sin(np.pi * u) ** 2
    x = hp(noise(n), 500) * sh
    x = bp(x, 400, 5000)
    return (x * (u if up else 1 - u) ** .5 * .35 * vol)


def pad(freqs, dur, vol=1.0, cutoff=1400, attack=1.2, release=1.8):
    n = int(dur * SR)
    x = np.zeros(n)
    for f in freqs:
        x += saw_stack(f, n, detune=(-9, 0, 8), harm=16, bright=.7)
    x = lp(x, cutoff, 2)
    return x * adsr(n, attack, .5, .85, release) * vol / max(1, len(freqs)) ** .5


def pluck(f, dur=.3, vol=1.0, cutoff=2600):
    n = int(dur * SR)
    x = saw_stack(f, n, detune=(-5, 5), harm=14, bright=.85)
    x = lp(x, cutoff)
    return x * np.exp(-np.arange(n) / SR / (dur * .35)) * vol


def brass(freqs, dur, vol=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.zeros(n)
    for f in freqs:
        x += saw_stack(f, n, detune=(-7, 0, 6), harm=20, bright=.95)
    # filtr se rozevře po nástupu (typický „brass swell“)
    y1 = lp(x, 700); y2 = lp(x, 3400)
    mix = np.clip(t / .22, 0, 1)
    x = y1 * (1 - mix) + y2 * mix
    return x * adsr(n, .16, .6, .75, .5) * vol / max(1, len(freqs)) ** .5


def bell(f, dur=2.5, vol=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) + .5 * np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t / .5) + .3 * np.sin(2 * np.pi * f * 3.97 * t) * np.exp(-t / .3)
    return x * np.exp(-t / .9) * .25 * vol


def sub(f, dur, vol=1.0, a=1.5, r=2.0):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) + .25 * np.sin(2 * np.pi * f * 2 * t)
    return x * adsr(n, a, .3, 1.0, r) * vol


def boom_sfx(size, vol=1.0):
    """Výbuch ve hře: šum s klesajícím filtrem a dunění."""
    dur = .5 + min(size, 12) * .12
    n = int(dur * SR); t = np.arange(n) / SR
    x = lp(noise(n), 1200 + 1400 / (1 + size * .2)) * np.exp(-t / (dur * .28))
    x += hp(noise(n), 2500) * np.exp(-t / .03) * .35
    f = 38 + 60 * np.exp(-t / .09)
    x += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (dur * .35)) * 1.1
    return np.tanh(x * 1.2) * vol


def shot_sfx(kind, vol=1.0):
    if kind in ('cannon', 'arty'):
        n = int(.9 * SR); t = np.arange(n) / SR
        x = lp(noise(n), 2000) * np.exp(-t / .12) + np.sin(2 * np.pi * np.cumsum(60 + 90 * np.exp(-t / .05)) / SR) * np.exp(-t / .22)
        return np.tanh(x * 1.2) * vol
    if kind in ('rocket', 'hrocket', 'aa'):
        return whoosh(.7, vol * .9, up=False)
    n = int(.08 * SR); t = np.arange(n) / SR
    return hp(noise(n), 1800) * np.exp(-t / .012) * .5 * vol


def make_ir(sec=2.6):
    n = int(sec * SR); t = np.arange(n) / SR
    irl = noise(n) * np.exp(-t / (sec * .22)); irr = noise(n) * np.exp(-t / (sec * .22))
    irl = lp(irl, 5000); irr = lp(irr, 5000)
    irl[:int(.012 * SR)] *= np.linspace(0, 1, int(.012 * SR)); irr[:int(.012 * SR)] *= np.linspace(0, 1, int(.012 * SR))
    return irl / np.sqrt(np.sum(irl ** 2)) * 3, irr / np.sqrt(np.sum(irr ** 2)) * 3


# ------------------------------------------------------------------ skladba
CHORDS = [  # d moll: Dm, Bb, F, C (MIDI)
    ([38, 50, 53, 57], 62), ([34, 46, 50, 53], 58), ([41, 53, 57, 60], 65), ([36, 48, 52, 55], 60)]


def compose(plan, ev):
    dur = plan['dur']; bpm = plan.get('bpm', 96); beat = 60 / bpm; bar = beat * 4
    N = int((dur + 3.5) * SR)
    dry = Buf(N); wet = Buf(N); sfx = Buf(N); sfxw = Buf(N)
    sec = plan.get('sections', [[0, 'intro']])
    # intenzita 0..1 podle sekce
    lvl = {'intro': .25, 'build': .55, 'battle': .9, 'climax': 1.0, 'title': .8, 'outro': .5}

    def at(t):
        name = 'intro'
        for s, nm in sec:
            if t >= s - 1e-6:
                name = nm
        return name

    sec_t = {nm: s for s, nm in sec}
    t_title = plan.get('title_t', dur - 8)
    t_build = sec_t.get('build', 8); t_battle = sec_t.get('battle', 20); t_clim = sec_t.get('climax', 38)

    # --- drone a pad v celé délce (D1 + pád, filtr se otevírá)
    dry.add(sub(hz(26), dur + 1, .32, a=3, r=2.5), 0)
    for i in range(int(np.ceil(dur / bar))):
        t0 = i * bar
        if t0 >= dur:
            break
        ch, _ = CHORDS[i % 4]
        nm = at(t0); k = lvl.get(nm, .5)
        p = pad([hz(m) for m in ch[1:]], bar + 1.6, .22 + .25 * k, cutoff=500 + 2600 * k, attack=.9, release=1.6)
        wet.add(p, t0, -.2 if i % 2 else .2, .8); dry.add(p, t0, 0, .55)
    # --- bicí a puls
    t = 0.0
    step = beat / 4  # šestnáctinky
    k16 = 0
    while t < dur - 1e-6:
        nm = at(t); L = lvl.get(nm, .5); bi = k16 % 16
        if nm == 'title' and t > t_title + 6:
            L *= .5
        # srdeční tep v intru: taiko na 1. době každého 2. taktu
        if nm == 'intro':
            if bi == 0 and (k16 // 16) % 2 == 0 and t > 3:
                tk = taiko(.55, 1.0); dry.add(tk, t, 0, .8); wet.add(tk, t, 0, .5)
        if nm in ('build', 'battle', 'climax'):
            if nm == 'build':
                if bi in (0, 8) or (t > t_build + (t_battle - t_build) * .5 and bi in (4, 12)):
                    dry.add(kick(.75), t)
                if bi % 4 == 2 and t > t_build + 3:
                    dry.add(hat(.7), t, .3)
            else:
                if bi in (0, 4, 8, 12) or (nm == 'climax' and bi in (6, 14)):
                    dry.add(kick(.95), t)
                if bi in (4, 12):
                    sn = snare(.9); dry.add(sn, t, -.05); wet.add(sn, t, 0, .35)
                if bi % 2 == 0:
                    dry.add(hat(.8 if bi % 4 == 2 else .55, open_=(bi == 14)), t, .35 if (bi // 2) % 2 else -.35)
                if bi in (0, 10) and nm != 'title':
                    tk = taiko(.7); dry.add(tk, t, 0, .55); wet.add(tk, t, 0, .6)
        # basový puls v osminách (od build)
        if nm in ('build', 'battle', 'climax') and bi % 2 == 0:
            ch, _ = CHORDS[int(t // bar) % 4]
            root = ch[0] + (12 if nm != 'build' else 0)
            b = pluck(hz(root), .26, .55 + .3 * L, cutoff=420 + 900 * L)
            dry.add(b, t, 0, .9 if bi % 4 == 0 else .6)
        # ostinato smyčců/pluck v 16-nách (battle+)
        if nm in ('battle', 'climax'):
            ch, _ = CHORDS[int(t // bar) % 4]
            arp = [ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[2] + 12]
            if bi % 2 == 1 or bi % 4 == 0:
                f = hz(arp[(bi // 2) % 4] + (12 if nm == 'climax' and bi % 8 > 3 else 0))
                pl = pluck(f, .22, .36, 3200); dry.add(pl, t, .25 if bi % 8 < 4 else -.25, 1); wet.add(pl, t, 0, .4)
        t += step; k16 += 1
    # --- brass údery na začátku taktů v bitvě a klimaxu
    for i in range(int(np.ceil(dur / bar))):
        t0 = i * bar
        nm = at(t0)
        if nm in ('battle', 'climax') and t0 < t_title - .01:
            ch, _ = CHORDS[i % 4]
            br = brass([hz(m + 12) for m in ch[1:]], bar * .9, .5 if nm == 'battle' else .7)
            dry.add(br, t0, 0, .55); wet.add(br, t0, 0, .5)
        if nm == 'build' and i % 2 == 0 and t0 > t_build + 2:
            sw = brass([hz(ch_m + 12) for ch_m in CHORDS[i % 4][0][1:3]], bar * 1.8, .3)
            dry.add(sw, t0, 0, .4); wet.add(sw, t0, 0, .6)
    # --- melodie: jednoduchý motiv v klimaxu a v titulku (d moll)
    MEL = [74, 77, 81, 79, 77, 74, 76, 72]
    for i in range(int(np.ceil(dur / bar))):
        t0 = i * bar; nm = at(t0)
        if nm in ('climax', 'title') and t0 < dur - 1:
            m = MEL[i % len(MEL)]
            ld = brass([hz(m), hz(m - 12)], bar * 1.1, .30 if nm == 'climax' else .36)
            dry.add(ld, t0, .1, .55); wet.add(ld, t0, .1, .8)
    # --- zvonky v intru
    for tb, nt in ((1.2, 86), (4.6, 81), (7.5, 77)):
        if tb < t_build + 1:
            bl = bell(hz(nt), 3.0, .6); wet.add(bl, tb, .3, 1); dry.add(bl, tb, .3, .35)
    # --- rizery do přechodů a před titulkem
    for (r0, r1) in plan.get('risers', []):
        rs = riser(r1 - r0, .7); wet.add(rs, r0, 0, .8); dry.add(rs, r0, 0, .6)
    # --- údery na střihy
    for h in plan.get('hits', []):
        tt = h['t'] if isinstance(h, dict) else h
        big = h.get('big') if isinstance(h, dict) else False
        if big:
            im = impact(1.0); dry.add(im, tt, 0, 1.0); wet.add(im, tt, 0, .7)
            dry.add(sub(hz(26), 6.0, .6, a=.02, r=4), tt, 0, .8)
        else:
            nmx = at(tt)
            if nmx == 'intro':
                continue
            tk = taiko(.55, .8); dry.add(tk, tt, 0, .5); wet.add(tk, tt, 0, .4)
            wh = whoosh(.5, .5, up=False); sfx.add(wh, tt - .05, 0, .6)
    # --- zvuky z události ve hře
    last_b = -1.0; nsh = {}
    for e in ev:
        if e[0] == 'b':
            _, tt, d, sz, sand = e
            if tt > dur or tt - last_b < .09:
                continue
            att = 1 / (1 + d / 220.0)
            if sz < 2.5 and d > 120:
                continue
            v = np.clip(sz / 10, .12, 1.0) * att * (1.4 if sand else 1.0)
            if v < .03:
                continue
            last_b = tt
            bx = boom_sfx(sz, v * .8)
            pan = ((int(tt * 1000) * 2654435761) % 2000) / 1000 - 1
            sfx.add(bx, tt, pan * .6, 1); sfxw.add(bx, tt, pan * .6, .45 * min(1, v * 2))
        elif e[0] == 's':
            _, tt, d, w = e
            if tt > dur:
                continue
            key = int(tt * 5)
            nsh[key] = nsh.get(key, 0) + 1
            lim = 2 if w in ('rifle', 'mg') else 1
            if nsh[key] > lim:
                continue
            att = 1 / (1 + d / 160.0)
            vv = {'cannon': .55, 'arty': .6, 'rocket': .5, 'hrocket': .5, 'aa': .4}.get(w, .22) * att
            if vv < .03:
                continue
            pan = ((int(tt * 1000) * 40503) % 2000) / 1000 - 1
            sfx.add(shot_sfx(w, vv), tt, pan * .7, 1)
    return dry, wet, sfx, sfxw, N


def main():
    fmt = arg('--fmt', '16x9')
    wd = os.path.join(CACHE, 'work', fmt + ('-draft' if '--draft' in sys.argv else ''))
    plan = json.load(open(os.path.join(wd, 'plan.json')))
    evp = os.path.join(wd, 'events.json')
    ev = json.load(open(evp)) if os.path.exists(evp) else []
    dry, wet, sfx, sfxw, N = compose(plan, ev)
    irl, irr = make_ir()
    wl = signal.fftconvolve(wet.l + sfxw.l, irl)[:N]; wr = signal.fftconvolve(wet.r + sfxw.r, irr)[:N]
    dur = plan['dur']
    # hlasitostní oblouk podle sekcí (intro tiché, ke klimaxu roste, titulek doznívá)
    lv = {'intro': .30, 'build': .55, 'battle': .85, 'climax': 1.0, 'title': .8, 'outro': .5}
    secs = plan.get('sections', [[0, 'intro']])
    px, py = [], []
    for i, (s0, nm) in enumerate(secs):
        s1 = secs[i + 1][0] if i + 1 < len(secs) else dur
        px += [s0, s1 - .01]; py += [lv.get(nm, .6) * (0.8 if nm in ('build',) else 1.0)] * 2
        if nm in ('intro', 'build'):   # uvnitř sekce nárůst
            py[-2] = lv[nm] * .75; py[-1] = lv[nm] * 1.15
    tt = np.arange(N) / SR
    envm = np.interp(tt, px, py)
    k = int(SR * 1.0)
    envm = np.convolve(envm, np.ones(k) / k, mode='same')
    L = (dry.l * envm + sfx.l * .9 + wl * .32 * envm)
    R = (dry.r * envm + sfx.r * .9 + wr * .32 * envm)
    # fade out konec, fade in začátek
    n = len(L); t = np.arange(n) / SR
    fo = plan.get('fade_out', 2.0)
    g = np.clip((dur - t) / fo, 0, 1) ** 1.5 * np.clip(t / .6, 0, 1)
    L *= g; R *= g
    L = L[:int(dur * SR)]; R = R[:int(dur * SR)]
    st = np.stack([L, R], 1)
    st = np.tanh(st * 1.1) / np.tanh(1.1)
    st = st / (np.max(np.abs(st)) + 1e-9) * .80   # špička -2 dBFS (rezerva pro AAC a loudnorm)
    out = os.path.join(wd, 'audio.wav')
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype('<i2').tobytes())
    rms = 20 * np.log10(np.sqrt(np.mean(st ** 2)) + 1e-9)
    print('audio.wav: %.1f s, RMS %.1f dBFS, špička %.1f dBFS, událostí ve hře: %d' % (dur, rms, 20 * np.log10(np.max(np.abs(st))), len(ev)))


if __name__ == '__main__':
    main()
