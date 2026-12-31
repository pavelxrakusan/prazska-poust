"""Trailer beta2: kódování na Macu (mimo Docker), jen ffmpeg z imageio_ffmpeg v .venv:

    .venv/bin/python tools/trailer/encode.py [--only 9x16,4x5,16x9] [--sfx]

Vstup: docs/marketing/trailer/frames/{9x16,16x9}/f_%04d.jpg (900 snímků, 30 fps) po compose.py, hudba music/determined_pursuit_loop.wav.
Výstup: docs/marketing/trailer/out/trailer_{9x16,4x5,16x9}.mp4, poster_{16x9,9x16}.jpg, og.jpg.

Reel:   .venv/bin/python tools/trailer/encode.py --shots tools/trailer/reels/<jmeno>.json [--only 9x16] [--draft] [--sfx]
Vstup frames/<jmeno>_<aspect>/f_%04d.jpg (délka podle záběrů), výstup out/<jmeno>_<aspect>.mp4 (30 fps nativně, bez interpolace), hudba z klíče "music":
{"file": "determined_pursuit_loop.wav" (v music/ nebo cesta od kořene), "start": 12, "dur": délka videa, "fade_in": 0.3, "fade_out": 1.5, "gain_db": 0}.
Volitelně "sfx": [["boom_l1.ogg", 2.4, 0.38], ...] (soubor z assets/sounds, čas v reelu, hlasitost; zapne se s --sfx nebo vždy, když je klíč v reelu).
--master = vstup z compose.py --master: každý formát má vlastní složku frames/<reel>_<formát>/ (4x5 bez ořezu), --suffix nahled = výstup <reel>_nahled_<formát>.mp4.
--draft = rychlé kódování (veryfast, crf 26) pro kontrolu střihu.
"""
import os, sys, re, json, subprocess
import shutil
try:
    import imageio_ffmpeg
except ImportError:      # bez balíčku: ffmpeg z PATH (např. Homebrew)
    imageio_ffmpeg = None
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelcfg

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
T = os.path.join(ROOT, 'docs', 'marketing', 'trailer')
OUT = os.path.join(T, 'out')
FF = imageio_ffmpeg.get_ffmpeg_exe() if imageio_ffmpeg else shutil.which('ffmpeg')
MUSIC = os.path.join(T, 'music', 'determined_pursuit_loop.wav')
SND = os.path.join(ROOT, 'assets', 'sounds')
os.makedirs(OUT, exist_ok=True)
CFG, NAME = reelcfg.load()
only = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else (['9x16', '4x5', '16x9', 'posters'] if NAME is None else ['9x16'])
SFX = '--sfx' in sys.argv or bool(NAME and CFG.get('sfx'))
DRAFT = '--draft' in sys.argv
MASTER = '--master' in sys.argv
SUFFIX = sys.argv[sys.argv.index('--suffix') + 1] if '--suffix' in sys.argv else None
DUR = 30.0 if NAME is None else reelcfg.total_frames(CFG) / 30.0
MUS = CFG.get('music', {}) if NAME else {}


def run(args, capture=False):
    r = subprocess.run([FF, '-y', '-hide_banner'] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        print(r.stdout[-3000:])
        raise SystemExit('ffmpeg selhal')
    return r.stdout


def audio():
    """Hudba 12–42 s, náběh 0,3 s, doznění 2 s, (volitelně tiché SFX), loudnorm na -14 LUFS ve dvou průchodech, AAC 192k 48 kHz."""
    a = os.path.join(OUT, '_audio.m4a' if NAME is None else '_audio_%s.m4a' % NAME)
    mf = MUS.get('file')
    mpath = MUSIC if not mf else (mf if os.path.isabs(mf) else (os.path.join(T, 'music', mf) if os.path.exists(os.path.join(T, 'music', mf)) else os.path.join(ROOT, mf)))
    fi, fo = float(MUS.get('fade_in', 0.3)), float(MUS.get('fade_out', 2 if NAME is None else 1.5))
    ins = ['-ss', str(MUS.get('start', 12)), '-t', str(MUS.get('dur', DUR)), '-i', mpath]
    fc = '[0:a]aresample=48000,afade=t=in:st=0:d=%g,afade=t=out:st=%g:d=%g' % (fi, DUR - fo, fo)
    if MUS.get('gain_db'):
        fc += ',volume=%gdB' % MUS['gain_db']
    fc += '[m]'
    last = 'm'
    if SFX:   # (soubor, čas v traileru s, hlasitost)
        sfx = CFG.get('sfx', []) if NAME else (json.load(open(os.path.join(HERE, 'sfx.json'))) if os.path.exists(os.path.join(HERE, 'sfx.json')) else [])
        for k, (f, t, v) in enumerate(sfx):
            ins += ['-i', os.path.join(SND, f)]
            fc += ';[%d:a]aresample=48000,adelay=%d|%d,volume=%g[s%d]' % (k + 1, int(t * 1000), int(t * 1000), v, k)
        if sfx:
            fc += ';[m]' + ''.join('[s%d]' % k for k in range(len(sfx))) + 'amix=inputs=%d:normalize=0:duration=first[mx]' % (len(sfx) + 1)
            last = 'mx'
    m = run(ins + ['-filter_complex', fc + ';[%s]loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json[o]' % last, '-map', '[o]', '-f', 'null', '-'])
    j = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', m, re.S).group(0))
    ln = ('loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true'
          % (j['input_i'], j['input_tp'], j['input_lra'], j['input_thresh'], j['target_offset']))
    run(ins + ['-filter_complex', fc + ';[%s]%s,aresample=48000[o]' % (last, ln), '-map', '[o]', '-t', str(DUR), '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', a])
    print('audio hotovo, změřeno %s LUFS' % j['input_i'])
    return a


def video(name, src_aspect, crop, a):
    fr = os.path.join(reelcfg.frames_dir(NAME, src_aspect), 'f_%04d.jpg')
    vf = ('crop=%s,' % crop if crop else '') + 'scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p'
    o = os.path.join(OUT, ('trailer_%s.mp4' % name) if NAME is None else ('%s_%s_%s.mp4' % (NAME, SUFFIX, name) if SUFFIX else '%s_%s.mp4' % (NAME, name)))
    run(['-framerate', '30', '-i', fr, '-i', a, '-vf', vf, '-c:v', 'libx264', '-profile:v', 'high', '-pix_fmt', 'yuv420p',
         '-crf', '26' if DRAFT else '18', '-preset', 'veryfast' if DRAFT else 'slow',
         '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-r', '30',
         '-c:a', 'copy', '-t', str(DUR), '-movflags', '+faststart', o])
    print(o, round(os.path.getsize(o) / 1e6, 1), 'MB')


def posters():
    f16 = os.path.join(T, 'frames', '16x9', 'f_%04d.jpg')
    f9 = os.path.join(T, 'frames', '9x16', 'f_%04d.jpg')
    run(['-start_number', '840', '-i', f16, '-frames:v', '1', '-q:v', '2', os.path.join(OUT, 'poster_16x9.jpg')])
    run(['-start_number', '840', '-i', f9, '-frames:v', '1', '-q:v', '2', os.path.join(OUT, 'poster_9x16.jpg')])
    run(['-start_number', '55', '-i', f16, '-frames:v', '1', '-vf', 'scale=1200:675,crop=1200:630', '-q:v', '2', os.path.join(OUT, 'og.jpg')])


if __name__ == '__main__':
    a = os.path.join(OUT, '_audio.m4a' if NAME is None else '_audio_%s.m4a' % NAME)
    a = a if ('--reuse-audio' in sys.argv and os.path.exists(a)) else audio()
    if '9x16' in only:
        video('9x16', '9x16', None, a)
    if '4x5' in only:
        video('4x5', '4x5' if MASTER else '9x16', None if MASTER else '1080:1350:0:285', a)
    if '16x9' in only:
        video('16x9', '16x9', None, a)
    if 'posters' in only:
        posters()
