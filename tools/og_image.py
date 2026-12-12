"""Náhledový obrázek pro sdílení (assets/og.jpg, 1200x630) vyrobený z hry.

Spuštění v kontejneru pp-dev (z kořene repozitáře):
    python tools/og_image.py            # vyrobí kandidáty a vybere VYBER
    python tools/og_image.py --all      # jen kandidáty do tests/out/hra/og_cand_N.png

Postup: Playwright servíruje soubory projektu přes page.route (bez lokálního portu), spustí rychlou bitvu
s pevným semínkem (Math.random i simulace), kvalitu high, postaví u základny dvě skupiny jednotek proti sobě,
posune simulaci a z canvasu se zakrytým HUD udělá snímek. Text se do obrázku nepíše.
"""
import io, mimetypes, os, sys
from urllib.parse import urlparse, unquote
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_bp = os.environ.get('PLAYWRIGHT_BROWSERS_PATH')
if _bp and _bp != '0' and not os.path.isabs(_bp):
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = os.path.join(ROOT, _bp)
BASE = 'http://pp.test/'
W, H_ = 1200, 630
SEED = 12345
VYBER = 3   # index kandidáta, který se uloží jako assets/og.jpg (viz CANDS)
OUT = os.path.join(ROOT, 'tests', 'out', 'hra')
HIDE_CSS = ("#top,#panel,#minifr,#mini,#herocard,#tbar,#banner,#nflash,#grpbar,#htree,#ov,#help,#gear,#menuBtn,#optp,#hold,#info,"
            "#cri,#modal,#card,#mside,.radio,#radio,#msg,#toast,[id^=rad],[id^=mis],#hint,#fps{display:none!important}")
SEED_JS = ("(()=>{let a=%d>>>0;Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};window.__simSeed=%d;})();" % (SEED, SEED))

# Kandidáti: (dx, dz) posun středu střetu od základny hráče, yaw kamery, vzdálenost kamery, ticky bitvy
CANDS = [
    dict(name='zpoza_blizko', ox=70, oz=-60, yaw=2.6, dist=72, ticks=130),
    dict(name='zpoza_bok', ox=70, oz=-60, yaw=2.2, dist=80, ticks=160),
    dict(name='panelaky_blizko', ox=0, oz=100, yaw=0.2, dist=95, ticks=220),
    dict(name='panelaky_bok', ox=0, oz=100, yaw=0.6, dist=85, ticks=200),
]

def serve(route):
    rel = unquote(urlparse(route.request.url).path).lstrip('/') or 'index.html'
    f = os.path.realpath(os.path.join(ROOT, rel.replace('\0', '')))
    parts = f.split(os.sep)[len(ROOT.split(os.sep)):]
    if not f.startswith(ROOT + os.sep) or not os.path.isfile(f) or parts[0] in ('.git', '.claude', '.venv', '.cache'):
        return route.fulfill(status=404, body='not found')
    ct = mimetypes.guess_type(f)[0] or 'application/octet-stream'
    with open(f, 'rb') as fh:
        route.fulfill(status=200, body=fh.read(), headers={'Content-Type': ct, 'Cache-Control': 'no-store'})

def wait_js(pg, expr, timeout_s):
    import time
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            if pg.evaluate('() => !!(' + expr + ')'):
                return
        except Exception:
            pass
        pg.wait_for_timeout(250)
    raise TimeoutError(expr)

SCENE_JS = """(c)=>{
  const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
  const cx=hq.x+c.ox,cz=hq.z+c.oz,ux=Math.cos(c.yaw+1.57),uz=-Math.sin(c.yaw+1.57);   // osa střetu kolmo na směr kamery
  const mk=(t,team,x,z)=>g.spawn(t,team,x,z);
  const own=[['tank',-6,-4],['tank',-2,-9],['htank',-10,2],['tank',-14,-7],['soldier',-4,5],['soldier',-1,7],['soldier',-6,8],['soldier',-9,6],['rocket',-12,10],['soldier',-3,11],['arty',-20,-3]];
  const foe=[['tank',6,3],['htank',10,-5],['tank',3,8],['soldier',7,11],['soldier',11,8],['rocket',14,3],['soldier',9,-9],['soldier',5,-12],['raider',16,-6]];
  const put=(a,team,sign)=>a.forEach(p=>{const x=cx+ux*p[1]*3+(-uz)*p[2]*2.2*sign*0,z=cz+uz*p[1]*3;mk(p[0],team,cx+ux*p[1]*2.6-uz*p[2]*2.0,cz+uz*p[1]*2.6+ux*p[2]*2.0);});
  put(own,0,1);put(foe,1,1);
  g.cam.x=cx;g.cam.z=cz;g.cam.yaw=c.yaw;g.cam.dist=c.dist;
  return {hq:[hq.x,hq.z],n:g.ents.length};
}"""

def run(only_all):
    from PIL import Image
    with sync_playwright() as p:
        b = p.chromium.launch(args=os.environ.get('CHROME_ARGS', '').split() or None)
        res = []
        for i, c in enumerate(CANDS):
            if not only_all and i != VYBER:
                res.append(None)
                continue
            ctx = b.new_context(viewport={'width': W, 'height': H_}, device_scale_factor=1)
            pg = ctx.new_page()
            pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_snd','0')}catch(e){}")
            pg.add_init_script(SEED_JS)
            pg.route(BASE + '**', serve)
            # háčky __game jsou v index.html (window.__ppHooks); EXTRA z tests/smoke.py tu netřeba
            pg.goto(BASE + 'index.html')
            wait_js(pg, "document.getElementById('go').disabled===false", 240)
            pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
            wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
            wait_js(pg, "window.__unitGlb&&Object.values(window.__unitGlb).length>3&&Object.values(window.__unitGlb).every(v=>v==='ok'||v==='err')", 180)
            pg.evaluate("()=>{window.__game.paused=true}")
            pg.add_style_tag(content=HIDE_CSS)
            print(c['name'], pg.evaluate(SCENE_JS, c))
            pg.evaluate("(n)=>{for(let i=0;i<n;i+=10)window.__game.step(1/30,Math.min(10,n-i));}", c['ticks'])
            pg.wait_for_timeout(2500)
            png = pg.screenshot()
            path = os.path.join(OUT, 'og_cand_%d.png' % i)
            open(path, 'wb').write(png)
            res.append(png)
            ctx.close()
        b.close()
    if only_all:
        return
    im = Image.open(io.BytesIO(res[VYBER])).convert('RGB')
    if im.size != (W, H_):
        im = im.resize((W, H_), Image.LANCZOS)
    im.save(os.path.join(OUT, 'og_preview.png'))
    for q in (88, 82, 76, 70, 62):
        out = os.path.join(ROOT, 'assets', 'og.jpg')
        im.save(out, 'JPEG', quality=q, optimize=True, progressive=True)
        if os.path.getsize(out) < 200 * 1024:
            break
    print('assets/og.jpg: %d B, kvalita %d' % (os.path.getsize(out), q))

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    run('--all' in sys.argv)
