"""Průzkum mapy: --probe '{"w":1280,"h":720,"info":1,"shots":[{"name":"a","e":[x,z,h],"l":[x,z,h],"fov":48,"time":300}]}'
Snímky jdou do .cache/trailer/probe/<name>.jpg."""
import os, json, sys


def run(R, errs):
    a = R.arg('--probe')
    cfg = json.load(open(a[1:])) if a.startswith('@') else json.loads(a)
    w, h = cfg.get('w', 1280), cfg.get('h', 720)
    out = os.path.join(R.CACHE, 'probe'); os.makedirs(out, exist_ok=True)
    with R.sync_playwright() as p:
        b, ctx, pg = R.open_game(p, w, h, errs)
        R.start_battle(pg)
        if cfg.get('info'):
            print(json.dumps(pg.evaluate('()=>window.__tr.info()')))
        if cfg.get('js'):
            print(json.dumps(pg.evaluate(cfg['js'])))
        if cfg.get('mini'):
            import base64
            d = pg.evaluate("()=>window.__tr.mini()")
            open(os.path.join(out, 'mini.png'), 'wb').write(base64.b64decode(d.split(',')[1]))
        import time as _t
        for bc in cfg.get('bench', []):
            pg.set_viewport_size({'width': bc['w'], 'height': bc['h']})
            pg.evaluate('b=>{window.__tr.setPost(b.post!==false);window.__tr.shadows(b.shadows!==false);window.__tr.free={e:[300,-300,40],l:[0,0,0],fov:48,n:0}}', bc)
            for hi in bc.get('hide', []): pg.evaluate('i=>window.__tr.hideTop(i,false)', hi)
            R.pump(pg, 1); pg.evaluate('()=>window.__tr.sync()')
            t0 = _t.time(); R.pump(pg, 2); pg.evaluate('()=>window.__tr.sync()'); dt = (_t.time() - t0) / 2
            for hi in bc.get('hide', []): pg.evaluate('i=>window.__tr.hideTop(i,true)', hi)
            t1 = _t.time(); d = pg.evaluate("function(){return window.__tr.grab(0,.9).length}") if bc.get('grab') else 0; dj = _t.time() - t1
            print('bench', json.dumps(bc), 'pump %.2f s' % dt, 'toDataURL %.2f s' % dj, 'ri', pg.evaluate('()=>window.__tr.ri()'), flush=True)
        if cfg.get('shot'):
            import plan as P
            spec = P.build(cfg.get('fmt', '9x16'))
            sh = [x for x in spec['shots'] if x['id'] == cfg['shot']][0]
            pg.evaluate('p=>{window.__tr.plan={W:%d,H:%d,items:[],fades:[]}}' % (w, h))
            pg.evaluate('s=>window.__tr.startShot(s)', sh['spec'])
            for i in range(cfg.get('frames', 30)):
                pg.evaluate('a=>window.__tr.fr(a[0],a[1],a[2],.5)', [66.7, i / 15.0, i / 15.0])
                print(i, json.dumps(pg.evaluate('()=>window.__tr.fxInfo()')), flush=True)
        if cfg.get('autohide'):
            top = pg.evaluate('()=>window.__tr.top()')
            pg.set_viewport_size({'width': 1280, 'height': 720})
            pg.evaluate('()=>{window.__tr.free={e:[300,-300,40],l:[0,0,0],fov:48,n:0}}')
            R.pump(pg, 2); pg.evaluate('()=>window.__tr.sync()')
            for t in [None] + [x for x in top if x[6] > 80000]:
                if t: pg.evaluate('i=>window.__tr.hideTop(i,false)', t[0])
                t0 = _t.time(); R.pump(pg, 2); pg.evaluate('()=>window.__tr.sync()')
                print('bez', t and t[:3] + [t[6]], 'real %.2f s/snímek' % ((_t.time() - t0) / 2), pg.evaluate('()=>window.__tr.ri()'), flush=True)
                if t: pg.evaluate('i=>window.__tr.hideTop(i,true)', t[0])
        for s in cfg.get('shots', []):
            import base64, time as _t
            pg.evaluate('s=>{const T=window.__tr;T.plan={W:%d,H:%d,items:[],fades:[]};T.setTime(s.time??300);T.free={e:s.e,l:s.l,fov:s.fov||48,n:0};}' % (w, h), s)
            t0 = _t.time()
            d = pg.evaluate('()=>window.__tr.frame(33.3,0,.9)')
            open(os.path.join(out, s['name'] + '.jpg'), 'wb').write(base64.b64decode(d.split(',')[1]))
            print('snímek', s['name'], '%.1f s' % (_t.time() - t0), flush=True)
        print('chyby:', errs[:5])
        b.close()
