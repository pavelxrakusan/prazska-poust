"""Hlavní smyčka renderu: projde záběry z plan.py, každý snímek uloží jako JPEG a zapíše plan.json + events.json pro music.py."""
import os, json, base64, time as _t, shutil


def overlay_pass(R, p, spec, wd, W, H, P, fmt):
    """Titulky a přechody jako PNG s alfa kanálem po 1/30 s (bez hry, jen 2D canvas)."""
    import base64
    od = os.path.join(wd, 'overlay'); os.makedirs(od, exist_ok=True)
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={'width': 400, 'height': 300})
    pg.set_content('<html><body></body></html>')
    pg.add_script_tag(path=os.path.join(R.HERE, 'overlay.js'))
    pg.evaluate('p=>window.__ov.init(p)', {'W': W, 'H': H, 'DW': P.SIZE[fmt][0], 'DH': P.SIZE[fmt][1], 'items': spec['items'], 'fades': spec['fades']})
    blank = pg.evaluate('()=>{const c=document.createElement("canvas");c.width=%d;c.height=%d;return c.toDataURL("image/png")}' % (W, H))
    n = int(round(spec['dur'] * 30))
    for g in range(n):
        d = pg.evaluate('t=>window.__ov.draw(t)', g / 30.0) or blank
        open(os.path.join(od, '%05d.png' % g), 'wb').write(base64.b64decode(d.split(',')[1]))
    b.close()
    print('titulky: %d PNG snímků ve 30 fps' % n, flush=True)


def run(R, errs):
    import plan as P
    fmt = R.arg('--fmt', '16x9')
    draft = '--draft' in R.sys.argv
    W, H = P.DRAFT[fmt] if draft else P.SIZE[fmt]
    FPS = int(R.arg('--rfps', 15))       # fps renderu 3D scény; na 30 fps se doplňuje v build.py (minterpolate), titulky jsou ve 30 fps zvlášť
    spec = P.build(fmt, draft)
    only = R.arg('--shots')
    only = only.split(',') if only else None
    preview = '--preview' in R.sys.argv     # jen jeden snímek z každého záběru (uprostřed)
    wd = os.path.join(R.CACHE, 'work', fmt + ('-draft' if draft else ''))
    fd = os.path.join(wd, 'frames')
    os.makedirs(fd, exist_ok=True)
    if '--preview' not in R.sys.argv and not only and '--resume' not in R.sys.argv and '--overlay-only' not in R.sys.argv:
        for f in os.listdir(fd):
            if f.endswith('.jpg'):
                os.remove(os.path.join(fd, f))
        for f in os.listdir(wd):
            if f.startswith('ev_'):
                os.remove(os.path.join(wd, f))
    fr_range = R.arg('--frames')
    f0, f1 = (int(x) for x in fr_range.split(':')) if fr_range else (0, 10 ** 9)
    json.dump({'fmt': fmt, 'dur': spec['dur'], 'bpm': spec['bpm'], 'fps': FPS, 'out_fps': 30, 'shots': [{'id': s['id'], 't0': s['t0'], 't1': s['t1']} for s in spec['shots']],
               'sections': spec['sections'], 'title_t': spec['title_t'], 'risers': spec['risers'], 'hits': spec['hits'], 'fade_out': spec.get('fade_out', 2.0), 'thumbs': spec.get('thumbs', [])},
              open(os.path.join(wd, 'plan.json'), 'w'), indent=1)
    t_start = _t.time(); nfr = 0
    if '--overlay-only' in R.sys.argv or not (preview or only):
        with R.sync_playwright() as p0:
            overlay_pass(R, p0, spec, wd, W, H, P, fmt)
        if '--overlay-only' in R.sys.argv:
            return
    with R.sync_playwright() as p:
        b, ctx, pg = R.open_game(p, W, H, errs)
        R.start_battle(pg)
        pg.evaluate('()=>{window.__tr.rec=false}')
        print('font PPOrb:', pg.evaluate('()=>window.__tr.fonts()'))
        pg.evaluate('p=>{window.__tr.plan=p}', {'W': W, 'H': H, 'DW': P.SIZE[fmt][0], 'DH': P.SIZE[fmt][1], 'items': spec['items'], 'fades': spec['fades']})
        events = []; warns = []
        for s in spec['shots']:
            if only and s['id'] not in only:
                continue
            n = int(round((s['t1'] - s['t0']) * FPS))
            g0 = int(round(s['t0'] * FPS))
            if g0 + n <= f0 or g0 >= f1:
                continue
            evf = os.path.join(wd, 'ev_%s.json' % s['id'])
            if '--resume' in R.sys.argv and os.path.exists(evf) and all(os.path.exists(os.path.join(fd, '%05d.jpg' % (g0 + i))) for i in range(n)):
                print('záběr %s: už hotový, přeskakuji' % s['id'], flush=True)
                continue
            pg.evaluate('s=>{window.__tr.rec=false;window.__tr.startShot(s)}', s['spec'])
            print('záběr %s: %d snímků, příprava hotová (%.0f s od začátku)' % (s['id'], n, _t.time() - t_start), flush=True)
            idx = [int(n * .12), n // 2, int(n * .88)] if preview else range(n)
            prev = 0.0
            for i in idx:
                if preview:
                    pg.evaluate('a=>window.__tr.simulate(a[0],a[1])', [prev, i / FPS]); prev = i / FPS
                g = g0 + i
                tg = g / FPS
                pg.evaluate('()=>{window.__tr.rec=true}')
                d = pg.evaluate('a=>window.__tr.fr(a[0],a[1],a[2],a[3])', [1000.0 / FPS, tg, (g - g0) / FPS, .94])
                open(os.path.join(fd, '%05d.jpg' % g), 'wb').write(base64.b64decode(d.split(',')[1]))
                nfr += 1
                if nfr % 10 == 0:
                    el = _t.time() - t_start
                    print('  snímek %d (%s), %.1f s/snímek' % (g, s['id'], el / nfr), flush=True)
            for w in pg.evaluate('()=>{const w=window.__tr.warns;window.__tr.warns=[];return w}'):
                warns.append(w)
            ev = pg.evaluate('()=>{const e=window.__tr.ev;window.__tr.ev=[];return e}')
            events += ev
            if not preview:
                json.dump(ev, open(evf, 'w'))
        if not preview:   # události všech záběrů (i z dřívějších běhů) -> events.json pro music.py
            allev = []
            for sh in spec['shots']:
                f = os.path.join(wd, 'ev_%s.json' % sh['id'])
                if os.path.exists(f):
                    allev += json.load(open(f))
            json.dump(sorted(allev, key=lambda e: e[1]), open(os.path.join(wd, 'events.json'), 'w'))
        if warns:
            ids = sorted(set(w[0] for w in warns))
            print('VAROVÁNÍ kamera:', {i: [(w[1]) for w in warns if w[0] == i][:6] for i in ids})
        print('hotovo: %d snímků za %.0f s, chyby v konzoli: %s' % (nfr, _t.time() - t_start, errs[:5]))
        b.close()
