"""Sestavení videa: snímky + audio.wav -> mp4 (H.264, AAC), náhledové PNG a kontaktní arch.

  docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/build.py --fmt 16x9 [--draft]

Vstup:  .cache/trailer/work/<fmt>/frames/%05d.jpg, audio.wav (music.py), plan.json
Výstup: .cache/trailer/out/prazska-poust-trailer-<fmt>.mp4, thumb-<fmt>-*.png, sheet-<fmt>.png
Hlasitost: ffmpeg loudnorm ve dvou průchodech na -14 LUFS (špička -1,5 dBTP).
"""
import os, sys, re, json, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, '.cache', 'pylib'))
import imageio_ffmpeg
from PIL import Image, ImageStat, ImageDraw

FF = imageio_ffmpeg.get_ffmpeg_exe()
CACHE = os.path.join(ROOT, '.cache', 'trailer')


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def info(path):
    """Stream info z `ffmpeg -i` (ffprobe v balíčku není)."""
    r = run([FF, '-hide_banner', '-i', path])
    t = r.stderr
    d = {}
    m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', t)
    if m: d['duration'] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    m = re.search(r'Video: (\w+)', t)
    if m: d['vcodec'] = m.group(1)
    m = re.search(r'Video:.*?(yuv\w+)', t)
    if m: d['pix'] = m.group(1)
    m = re.search(r'Video:.*?, (\d{3,5})x(\d{3,5})', t)
    if m: d['w'], d['h'] = int(m.group(1)), int(m.group(2))
    m = re.search(r'(\d+(?:\.\d+)?) fps', t)
    if m: d['fps'] = float(m.group(1))
    m = re.search(r'Audio: (\w+)[^,]*, (\d+) Hz, (\w+)', t)
    if m: d.update(acodec=m.group(1), ar=int(m.group(2)), ch=m.group(3))
    return d


def main():
    fmt = arg('--fmt', '16x9'); draft = '--draft' in sys.argv
    wd = os.path.join(CACHE, 'work', fmt + ('-draft' if draft else ''))
    plan = json.load(open(os.path.join(wd, 'plan.json')))
    fps = plan['fps']
    out = os.path.join(CACHE, 'out'); os.makedirs(out, exist_ok=True)
    name = 'prazska-poust-trailer-%s%s.mp4' % (fmt, '-draft' if draft else '')
    mp4 = os.path.join(out, name)
    frames = os.path.join(wd, 'frames', '%05d.jpg')
    wav = os.path.join(wd, 'audio.wav')
    af = None
    if os.path.exists(wav):
        # průchod 1: změřit hlasitost
        r = run([FF, '-hide_banner', '-i', wav, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=9:print_format=json', '-f', 'null', '-'])
        m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr, re.S)
        if m:
            j = json.loads(m.group(0))
            af = ('loudnorm=I=-14:TP=-1.5:LRA=9:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true'
                  % (j['input_i'], j['input_tp'], j['input_lra'], j['input_thresh'], j['target_offset']))
            print('hlasitost před normalizací: %s LUFS, špička %s dBTP' % (j['input_i'], j['input_tp']))
    ofps = plan.get('out_fps', 30)
    od = os.path.join(wd, 'overlay', '%05d.png')
    interp = ('--interp' in sys.argv) or (not draft and '--no-interp' not in sys.argv)
    nout = int(round(plan['dur'] * ofps))
    # 3D scéna se renderuje v 15 fps a doplňuje na 30 fps pohybovou interpolací (mci); titulky (PNG s alfa) se přikládají až po ní
    vf0 = ('minterpolate=fps=%d:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1' % ofps) if interp else ('fps=%d' % ofps)
    cmd = [FF, '-y', '-hide_banner', '-framerate', str(fps), '-i', frames, '-framerate', str(ofps), '-i', od]
    if af:
        cmd += ['-i', wav]
    cmd += ['-filter_complex', '[0:v]%s[v0];[v0][1:v]overlay=0:0:format=auto,scale=in_range=pc:out_range=tv:flags=bicubic,format=yuv420p[v]' % vf0, '-map', '[v]']
    if af:
        cmd += ['-map', '2:a', '-af', af + ',alimiter=limit=0.85:level=disabled,aresample=48000', '-c:a', 'aac', '-b:a', '192k']
    cmd += ['-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-r', str(ofps), '-frames:v', str(nout), '-movflags', '+faststart']
    if af:
        cmd += ['-shortest']
    cmd += [mp4]
    import time as _t
    t0 = _t.time()
    r = run(cmd)
    if r.returncode:
        print(r.stderr[-2500:]); sys.exit(1)
    print('kódování a interpolace trvaly %.0f s' % (_t.time() - t0))
    print(name, json.dumps(info(mp4)))
    # kontrola výsledné hlasitosti
    if af:
        r = run([FF, '-hide_banner', '-i', mp4, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=9:print_format=json', '-vn', '-f', 'null', '-'])
        m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr, re.S)
        if m:
            j = json.loads(m.group(0)); print('výsledná hlasitost: %s LUFS, špička %s dBTP' % (j['input_i'], j['input_tp']))
    # kontaktní arch: 12 rovnoměrně vybraných snímků z hotového mp4
    dur = info(mp4)['duration']
    tmp = os.path.join(wd, 'sheet'); os.makedirs(tmp, exist_ok=True)
    thumbs = []
    for i in range(12):
        tt = dur * (i + .5) / 12
        p = os.path.join(tmp, '%02d.png' % i)
        run([FF, '-y', '-hide_banner', '-ss', '%.3f' % tt, '-i', mp4, '-frames:v', '1', p])
        thumbs.append((tt, p))
    w0, h0 = Image.open(thumbs[0][1]).size
    cols = 4 if w0 >= h0 else 6
    rows = 12 // cols
    tw = 480 if w0 >= h0 else 240
    th = int(tw * h0 / w0)
    sheet = Image.new('RGB', (cols * tw, rows * th), (20, 20, 20))
    bad = []
    for i, (tt, p) in enumerate(thumbs):
        im = Image.open(p).convert('RGB')
        lum = ImageStat.Stat(im.convert('L')).mean[0]
        if lum < 12 or lum > 245:
            bad.append((round(tt, 1), round(lum)))
        sheet.paste(im.resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
        ImageDraw.Draw(sheet).text(((i % cols) * tw + 6, (i // cols) * th + 4), '%.1f s' % tt, fill=(255, 255, 0))
    sp = os.path.join(out, 'sheet-%s%s.png' % (fmt, '-draft' if draft else ''))
    sheet.save(sp)
    print('kontaktní arch:', sp, '| příliš tmavé/světlé snímky:', bad or 'žádné')
    # náhledy (titulní obrázky) z hotového videa
    if not draft:
        for k, tt in enumerate(plan.get('thumbs') or []):
            run([FF, '-y', '-hide_banner', '-ss', '%.3f' % tt, '-i', mp4, '-frames:v', '1', os.path.join(out, 'thumb-%s-%d.png' % (fmt, k + 1))])
        print('náhledy:', len(plan.get('thumbs') or []))


if __name__ == '__main__':
    main()
