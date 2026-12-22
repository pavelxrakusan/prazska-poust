"""Trailer beta2, fáze 1: deterministický záznam snímků podle tools/trailer/shots.json. Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T -e CHROME_ARGS=--disable-dev-shm-usage pp-dev python tools/trailer/capture.py --stills --aspect 9x16

Volby: --stills (první, prostřední a poslední snímek záběru), --aspect 9x16|16x9, --shots S1,S3 (jen vybrané záběry výchozí sady) nebo
--shots tools/trailer/reels/<jmeno>.json (reel: vlastní sada záběrů, titulky a hudba, výstupy frames/<jmeno>_<aspect>), --scale 0.5 (vykreslení v menší
velikosti, výstup zůstane v tomto rozlišení), --ss 2 (supersampling: vykreslí se ve 2× rozlišení a zmenší se Lanczosem na výstupní velikost),
--mb N (rozmazání pohybu: N podsnímků na snímek, per záběr "mb"), --shutter 0.5 (uzávěrka jako zlomek snímku), --out složka
(výchozí docs/marketing/trailer/stills/<aspect>), --seed N, --render (finální snímky), --limit N (jen prvních N snímků záběru).

Princip: hra se spustí v testovacím režimu (seedovaný Math.random i SRND, kvalita high), reálná simulace je pozastavená (__game.paused) a čas se posouvá ručně
přes __game.step(1/30, n). Kamera je volná (pozice, cíl, fov z klíčových snímků): zalomí se do updateCam bez zásahu do souborů hry. UI se skryje třídou body.cine.
Souřadnice v shots.json jsou ve světě W2 (S-JTSK), výšky nad terénem (AGL); v bitvě se převádějí na lokální (− WOX/WOZ).
"""
import os, sys, json, time, math, io
from urllib.parse import quote
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
import smoke                                    # noqa: E402
from smoke import BASE, wait_js                 # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
from PIL import Image                            # noqa: E402
import reelcfg                                   # noqa: E402


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


ASPECT = arg('--aspect', '9x16')
SIZE = {'9x16': (1080, 1920), '16x9': (1920, 1080)}[ASPECT]
SCALE = float(arg('--scale', 1))
CFG, NAME = reelcfg.load()
SS = float(arg('--ss', CFG.get('ss', 1)))                       # supersampling: renderuje se v SS× větším okně, výstup se zmenší
OW, OH = int(round(SIZE[0] * SCALE)), int(round(SIZE[1] * SCALE))   # výstupní velikost snímku
VW, VH = int(round(OW * SS)), int(round(OH * SS))                    # velikost okna prohlížeče
MB = int(arg('--mb', CFG.get('mb', 1)))                         # podsnímků na snímek (rozmazání pohybu), per záběr "mb"
SHUTTER = float(arg('--shutter', CFG.get('shutter', .5)))       # délka uzávěrky jako zlomek snímku (0,5 = 180°)
ONLY = reelcfg.only_ids()
OUT = arg('--out', os.path.join(ROOT, 'docs', 'marketing', 'trailer', 'stills', reelcfg.tag(NAME, ASPECT)))
FPS = 30
RENDER = '--render' in sys.argv
FRAMES = arg('--frames', reelcfg.frames_dir(NAME, ASPECT))
PRE = POST = 3
QUAL = int(arg('--quality', 95))
errs = []
SEED_JS = smoke.SEED_JS.replace('Math.random=', 'window.__seed=function(s){a=s>>>0};Math.random=', 1)

CINE_CSS = ("body.cine>*:not(#c):not(#ttl):not(#rt):not(script):not(style){display:none!important}"
            "body.cine #c{display:block!important}")
FC_JS = """(()=>{window.__fc={on:false,p:[0,0,0],t:[0,0,0],fov:40,roll:0};
 const o=updateCam;
 updateCam=function(dt){const f=window.__fc;
  if(f.on){const dx=f.p[0]-f.t[0],dy=f.p[1]-f.t[1],dz=f.p[2]-f.t[2],hd=Math.hypot(dx,dz);
   cam.x=f.t[0];cam.z=f.t[2];cam.dist=Math.max(20,Math.hypot(dx,dy,dz));cam.yaw=Math.atan2(dx,dz);cam.pa=false;cam.top=false;cam.pt=cam.pitch=Math.max(.05,Math.min(1.5,Math.atan2(dy,hd)));}
  o(dt);
  if(f.on){camera.position.set(f.p[0],f.p[1],f.p[2]);camera.up.set(Math.sin(f.roll),Math.cos(f.roll),0);camera.lookAt(f.t[0],f.t[1],f.t[2]);
   if(camera.fov!==f.fov){camera.fov=f.fov;camera.updateProjectionMatrix();}}
 };})()"""


# virtuální čas: performance.now, Date.now a časové razítko rAF vrací ručně posouvaný čas (po aktivaci), takže voda, počasí, povodeň a efekty
# běží přesně 1/30 s na snímek videa a nezávisí na rychlosti SwiftShaderu. Do aktivace (načítání) běží čas skutečný.
VT_JS = """(()=>{const real=performance.now.bind(performance),D=Date.now.bind(Date);const v=window.__vt={on:false,t:0,d:0,real:real,gate:false,q:[]};
 performance.now=function(){return v.on?v.t:real();};Date.now=function(){return v.on?v.d+v.t:D();};
 const raf=window.requestAnimationFrame.bind(window);v.raf=raf;
 window.requestAnimationFrame=function(cb){if(v.gate){v.q.push(cb);return 0;}return raf(function(ts){cb(v.on?v.t:ts);});};
 v.step=function(){return new Promise(function(res){const q=v.q;v.q=[];raf(function(ts){const t=v.on?v.t:ts;q.forEach(function(cb){try{cb(t);}catch(e){console.error(e);}});res();});});};})()"""
# po aktivaci se smyčky hry a mapy (rAF) drží ve frontě a jeden snímek se pustí jen na povel (v.step), takže snímek stránky (screenshot) nespouští další vykreslení
VT_ON = """async()=>{const v=window.__vt;v.t=v.real();v.d=Date.now()-v.t;v.on=true;v.gate=true;
 await new Promise(r=>v.raf(()=>v.raf(()=>v.raf(r))));}"""

TITLES = [
    dict(t0=0, t1=3, big=True, lines=[('Pražská poušť', 'big')], y=(.50, .44)),
    dict(t0=3, t1=7, lines=[('Celá Praha. Měřítko 1 : 1.', 'mid')]),
    dict(t0=7, t1=13, lines=[('Bojuj ulici po ulici', 'mid')]),
    dict(t0=13, t1=17, lines=[('Pod pískem není bezpečno', 'mid')]),
    dict(t0=17, t1=21, lines=[('Noc, bouře, povodeň', 'mid')]),
    dict(t0=21, t1=25, lines=[('Dobuď všech 57 městských částí', 'mid')]),
    dict(t0=25, t1=30.5, end=True, y=(.50, .50), lines=[('Pražská poušť', 'big'), ('Hraj zdarma v prohlížeči', 'sub'),
                                                       ('pavelxrakusan.github.io/prazska-poust', 'url'),
                                                       ('Strategie v reálném čase · © 2026 Pavel X. Rakušan', 'fine')]),
]
FADE = 0.3


def title_css():
    u = SCALE * SS
    px = lambda n: '%.1fpx' % (n * u)
    wide = ASPECT == '16x9'
    big = 150 if wide else 108
    mid = 66 if wide else 78
    sub = 56 if wide else 62
    url = 38 if wide else 40
    fine = 26 if wide else 28
    maxw = '86%' if wide else '88%'
    return ("#ttl{position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:99999;pointer-events:none;font-family:'Archivo',sans-serif;color:#fff;overflow:hidden}"
            "#ttl .scr{position:absolute;inset:0;opacity:0;background:radial-gradient(ellipse at 50%% 50%%,rgba(8,6,4,.50),rgba(8,6,4,.72))}"
            "#ttl .sh{position:absolute;inset:0;opacity:0;background:linear-gradient(to top,rgba(8,6,4,.42),rgba(8,6,4,0) %s)}"
            "#ttl .t{position:absolute;left:0;right:0;height:0;display:none;justify-content:center;align-items:center}"
            "#ttl .in{display:flex;flex-direction:column;align-items:center;text-align:center;max-width:%s;text-wrap:balance;text-shadow:0 %s %s rgba(0,0,0,.55),0 0 %s rgba(0,0,0,.45)}"
            "#ttl .big{font-weight:800;font-size:%s;letter-spacing:.015em;line-height:1.05;white-space:nowrap}"
            "#ttl .mid{font-weight:700;font-size:%s;letter-spacing:.012em;line-height:1.12}"
            "#ttl .sub{font-weight:600;font-size:%s;letter-spacing:.012em;margin-top:%s;line-height:1.15;color:#ffe9b8}"
            "#ttl .url{font-weight:600;font-size:%s;letter-spacing:.03em;margin-top:%s}"
            "#ttl .fine{font-weight:500;font-size:%s;letter-spacing:.04em;margin-top:%s;opacity:.82}"
            ) % ('55%' if wide else '38%', maxw, px(3), px(16), px(3), px(big), px(mid), px(sub), px(26), px(url), px(30), px(fine), px(34))


def title_setup(pg):
    """DOM překryv s titulky ve fontu hry (Archivo); __ttl(sekundy) nastaví průhlednost podle času."""
    spec = []
    for T in TITLES:
        y = T.get('y') or (.84, .70)
        spec.append(dict(t0=T['t0'], t1=T['t1'], end=bool(T.get('end')), lines=T['lines'], y=(y[0] if ASPECT == '16x9' else y[1])))
    pg.add_style_tag(content=title_css())
    pg.evaluate("""async(a)=>{const S=a[0],FD=a[1];
      await Promise.all([document.fonts.load('800 100px Archivo'),document.fonts.load('700 100px Archivo'),document.fonts.load('600 100px Archivo'),document.fonts.load('500 100px Archivo')]);
      const r=document.createElement('div');r.id='ttl';const scr=document.createElement('div');scr.className='scr';const sh=document.createElement('div');sh.className='sh';r.appendChild(scr);r.appendChild(sh);
      const els=S.map(s=>{const t=document.createElement('div');t.className='t';t.style.top=(s.y*100)+'%';const i=document.createElement('div');i.className='in';
        s.lines.forEach(l=>{const d=document.createElement('div');d.className=l[1];d.textContent=l[0];i.appendChild(d);});t.appendChild(i);r.appendChild(t);return [t,i];});
      document.body.appendChild(r);
      window.__ttl=function(T){let sc=0,sd=0;S.forEach((s,k)=>{let o=Math.max(0,Math.min(1,Math.min((T-s.t0)/FD,(s.t1-T)/FD)));o=o*o*(3-2*o);
        const e=els[k];e[0].style.display=o>0?'flex':'none';e[1].style.opacity=o;e[1].style.transform='translateY('+((1-o)*14)+'px)';
        if(s.end)sc=Math.max(sc,o);else sd=Math.max(sd,o);});scr.style.opacity=sc;sh.style.opacity=sd;};
      window.__ttl(-1);}""", [spec, FADE])


# ---------- titulky reelů (styly act, landmark, end) ----------
# Barvy a písmo z css/ui.css: pískovec #E9DDC6, zlatá #D6AE55, prach #A89B86, písmo Archivo. Instagram: nahoře ~250 px a dole ~420 px z 1920 nic důležitého
# (9:16: svislá bezpečná pásma y 0,13–0,78), proto act sedí na ~0,36, landmark na ~0,64–0,72, end na ~0,46.
def reel_title_css():
    u = SCALE * SS
    px = lambda n: '%.1fpx' % (n * u)
    w = ASPECT == '16x9'
    return ("#rt{position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:99999;pointer-events:none;font-family:'Archivo',sans-serif;color:#E9DDC6;overflow:hidden}"
            "#rt .it{position:absolute;display:none}"
            "#rt .dim{position:absolute;inset:0;opacity:0}"
            "#rt .ctr{left:0;right:0;flex-direction:column;align-items:center;text-align:center}"
            "#rt .sh{text-shadow:0 %s %s rgba(0,0,0,.6),0 0 %s rgba(0,0,0,.5)}"
            "#rt .ak{font-weight:800;font-size:%s;letter-spacing:.07em;line-height:1.05;text-transform:uppercase;white-space:nowrap}"
            "#rt .as{font-weight:600;font-size:%s;letter-spacing:.05em;line-height:1.15;color:#D6AE55;margin-top:%s;text-wrap:balance;max-width:88%%}"
            "#rt .ln{height:%s;background:#D6AE55;box-shadow:0 0 %s rgba(214,174,85,.55)}"
            "#rt .lm{left:%s;flex-direction:column;align-items:flex-start;max-width:78%%}"
            "#rt .lt{font-weight:700;font-size:%s;letter-spacing:.012em;line-height:1.08;text-wrap:balance}"
            "#rt .ls{font-weight:500;font-size:%s;letter-spacing:.04em;line-height:1.2;color:#C9BBA2;margin-top:%s}"
            "#rt .el{font-weight:800;font-size:%s;letter-spacing:.015em;line-height:1.05;white-space:nowrap}"
            "#rt .es{font-weight:600;font-size:%s;letter-spacing:.012em;color:#ffe9b8;margin-top:%s}"
            "#rt .eu{font-weight:600;font-size:%s;letter-spacing:.03em;margin-top:%s}"
            ) % (px(3), px(14), px(3), px(120 if not w else 104), px(54 if not w else 46), px(22), px(4), px(10), px(84 if not w else 140),
                 px(66 if not w else 58), px(34 if not w else 30), px(12), px(132 if not w else 120), px(58 if not w else 50), px(30),
                 px(44 if not w else 38), px(28))


def reel_title_setup(pg, titles):
    """DOM překryv s titulky reelu; __ttl(sekundy reelu) nastaví průhlednost, posun a rozjezd čar podle času."""
    wide = ASPECT == '16x9'
    spec = []
    for T in titles:
        st = T.get('style', 'landmark')
        spec.append(dict(t0=T['t0'], t1=T['t1'], style=st, text=T.get('text', ''), sub=T.get('sub', ''),
                         url=T.get('url', 'pavelxrakusan.github.io/prazska-poust'), fine=T.get('fine', ''),
                         fi=T.get('fi', .45 if st != 'landmark' else .5), fo=T.get('fo', .4),
                         y=T.get('y', {'act': .36 if not wide else .40, 'end': .46 if not wide else .50, 'landmark': .64 if not wide else .70}[st])))
    pg.add_style_tag(content=reel_title_css())
    u = SCALE * SS
    dims = {'%ACW%': "'%dpx'" % round(300 * u), '%ACM%': "'%dpx auto 0'" % round(24 * u), '%LNW%': "'%dpx'" % round(110 * u), '%LNM%': "'%dpx'" % round(20 * u)}
    code = """async(S)=>{
      await Promise.all(['800','700','600','500'].map(w=>document.fonts.load(w+' 100px Archivo')));
      const r=document.createElement('div');r.id='rt';document.body.appendChild(r);
      const mk=(c,t)=>{const d=document.createElement('div');d.className=c;if(t!==undefined)d.textContent=t;return d;};
      const els=S.map(s=>{const it=mk('it');const dim=mk('dim');let a=[];
        if(s.style==='act'){it.className='it ctr sh';it.style.top=(s.y*100)+'%';it.style.transform='translateY(-50%)';
          dim.style.background='radial-gradient(ellipse at 50% '+(s.y*100)+'%,rgba(8,6,4,.62),rgba(8,6,4,.18) 70%,rgba(8,6,4,0))';
          const k=mk('ak',s.text),l=mk('ln'),b=mk('as',s.sub);l.style.width=%ACW%;l.style.margin=%ACM%;it.append(k,l,b);a=[k,l,b];}
        else if(s.style==='end'){it.className='it ctr sh';it.style.top=(s.y*100)+'%';it.style.transform='translateY(-50%)';
          dim.style.background='radial-gradient(ellipse at 50% 50%,rgba(8,6,4,.62),rgba(8,6,4,.78))';
          const k=mk('el',s.text||'Pražská poušť'),b=mk('es',s.sub||'Hraj zdarma v prohlížeči'),u=mk('eu',s.url);it.append(k,b,u);
          if(s.fine){const f=mk('eu',s.fine);f.style.fontWeight='500';f.style.opacity='.8';f.style.fontSize='.7em';it.append(f);}a=[k,b,u];}
        else{it.className='it lm sh';it.style.top=(s.y*100)+'%';
          dim.style.background='linear-gradient(to top,rgba(8,6,4,.58),rgba(8,6,4,0))';dim.style.top='50%';
          const l=mk('ln'),k=mk('lt',s.text),b=s.sub?mk('ls',s.sub):null;l.style.width=%LNW%;l.style.marginBottom=%LNM%;it.append(l,k);if(b)it.append(b);a=[l,k,b].filter(Boolean);}
        r.appendChild(dim);r.appendChild(it);return {s,it,dim,a};});
      window.__ttl=function(T){els.forEach(e=>{const s=e.s;
        let o=Math.max(0,Math.min(1,Math.min((T-s.t0)/s.fi,(s.t1-T)/s.fo)));o=o*o*(3-2*o);
        e.it.style.display=o>0?'flex':'none';e.dim.style.opacity=o;if(o<=0)return;
        const u=Math.max(0,Math.min(1,(T-s.t0)/(s.fi*1.6)));const g=1-Math.pow(1-u,3);
        e.it.style.opacity=o;
        e.a.forEach((x,i)=>{if(x.classList.contains('ln')){x.style.transform='scaleX('+g+')';x.style.transformOrigin=s.style==='act'?'50% 50%':'0 50%';return;}
          const ug=Math.max(0,Math.min(1,(T-s.t0-i*.12)/(s.fi*1.4)));x.style.transform='translateY('+((1-(1-Math.pow(1-ug,3)))*18)+'px)';});});};
      window.__ttl(-1);}"""
    for k, v in dims.items():
        code = code.replace(k, v)
    pg.evaluate(code, spec)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def open_scene(br, sc):
    """Nová stránka a hra podle popisu scény sc: {kind: mission|skirmish|mapa|strateg, ...}."""
    ctx = br.new_context(viewport={'width': VW, 'height': VH})
    pg = ctx.new_page()
    pg.set_default_timeout(600000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script(VT_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
    k = sc['kind']
    url = BASE + 'index.html'
    if k == 'mission':
        url += boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': sc['mis'], 'auto': 1})
    elif k == 'skirmish':
        b = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': sc['win'], 'ws': 'vlastni'}
        if 'flood' in sc:
            b['flood'] = sc['flood']
        url += boot(b)
    elif k == 'mapa':
        url += '#mapa'
    elif k == 'strateg':
        url += '#mapa&tazeni'
    pg.goto(url)
    if k == 'mission':
        wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis", 900)
    elif k == 'skirmish':
        wait_js(pg, "document.getElementById('go').disabled===false", 900)
        pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}" % (smoke.SEED, smoke.SEED))
        wait_js(pg, "window.__game&&window.__game.state==='play'", 900)
    elif k == 'mapa':
        wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b&&window.__w2b.layer", 900)
    else:
        wait_js(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.tex()", 900)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.add_style_tag(content=CINE_CSS)
    pg.evaluate("()=>document.body.classList.add('cine')")
    pg.evaluate(FC_JS)
    return ctx, pg


def wait_glb(pg):
    wait_js(pg, "Object.values(window.__natGlb||{}).every(v=>v!=='loading')&&Object.values(window.__envGlb||{}).every(v=>v!=='loading')&&(!window.__unitGlb||Object.values(window.__unitGlb).every(v=>v!=='loading'))", 300)


def wait_idle(pg):
    frames(pg, 2)
    for _ in range(60):
        if pg.evaluate("()=>!window.__w2||!window.__w2.ready||window.__w2.idle()"):
            break
        frames(pg, 2)
    frames(pg, 2)


def frame_ms(pg):
    """Doba jednoho vykresleného snímku (rAF → rAF), průměr ze 2: odhad ceny snímku při finálním renderu."""
    return pg.evaluate("()=>new Promise(r=>{requestAnimationFrame(()=>{const t=performance.now();requestAnimationFrame(()=>requestAnimationFrame(()=>r((performance.now()-t)/2)));});})")


# ---------- prostředí ----------
def apply_env(pg, env):
    pg.evaluate("""(e)=>{const w=window.__wx2;
      if(e.doy!==undefined)w.doy(e.doy);if(e.tod!==undefined)w.tod(e.tod);if(e.fog)w.fog(e.fog[0],e.fog[1]);
      if(e.sand!==undefined){WX.k=WX.target=e.sand;}if(e.rain!==undefined){WX.r=WX.rt=e.rain;}
      if(e.dry!==undefined){WX.dr=WX.dt=e.dry;}}""", env)


# ---------- akce ----------
def run_action(pg, a, battle):
    op = a['op']
    if op == 'js':
        pg.evaluate("()=>{%s}" % a['code'])
    elif op == 'amove':      # povel všem jednotkám týmu na bod (svět W2 -> lokální)
        pg.evaluate("""(a)=>{const g=window.__game,ox=g.WOX||0,oz=g.WOZ||0;
          const ids=g.ents.filter(e=>!e.dead&&e.team===a.team&&!e.b&&e.type!=='harv'&&(!a.types||a.types.includes(e.type))).map(e=>e.id);
          const x=a.leg?misLX(a.leg[0],a.leg[1]):a.x-ox,z=a.leg?misLZ(a.leg[0],a.leg[1]):a.z-oz;
          g.issueCmd({c:a.cmd||'am',ids:ids,x:x,z:z});}""", a)
    elif op == 'worm':       # vynucené vynoření červa na bodě (jako tests/beta2_cerv.py): worm.tx/tz/warn
        pg.evaluate("""(a)=>{const g=window.__game,w=g.worm,ox=g.WOX||0,oz=g.WOZ||0;let x=a.x-ox,z=a.z-oz;
          if(a.x===undefined){const hq=g.ents.find(e=>!e.dead&&e.team===0&&e.type==='hq')||g.ents.find(e=>!e.dead&&e.team===0),hs=g.ents.filter(e=>!e.dead&&e.type==='hq');let best=null;
            const open=(x,z)=>{for(let r=8;r<=110;r+=17)for(let k=0;k<12;k++){const t=k*.5236;if(!g.walkable(x+Math.cos(t)*r,z+Math.sin(t)*r))return false;}return true;};
            for(let R=(a.rmin||500);R<=3000&&!best;R+=100)for(let t=0;t<6.28&&!best;t+=.17){const X=hq.x+Math.cos(t)*R,Z=hq.z+Math.sin(t)*R;
              if(Math.abs(X)<g.HALF-300&&Math.abs(Z)<g.HALF-300&&hs.every(h=>Math.hypot(h.x-X,h.z-Z)>450)&&open(X,Z))best=[X,Z];}
            if(best){x=best[0];z=best[1];}}
          (a.bait||[]).forEach((b,i)=>g.spawn(b[0],b[1],x+b[2],z+b[3]));w.tx=x;w.tz=z;w.warn=a.warn||.05;}""", a)
    elif op == 'flood':      # stupeň povodně (povel 'fw' otevře jezy: +1)
        pg.evaluate("(a)=>{for(let i=0;i<a.n;i++)window.__game.issueCmd({c:'fw'});}", a)
    elif op == 'setsel':
        pass
    else:
        raise ValueError(op)


def sim_to(pg, st, t, acts, battle):
    """Posune simulaci na čas t (s od začátku záběru) včetně akcí; st = {'t': aktuální čas}."""
    while True:
        nxt = [a for a in acts if not a.get('_done') and a['t'] <= t]
        if not nxt:
            break
        a = min(nxt, key=lambda q: q['t'])
        sim_adv(pg, st, a['t'], battle)
        run_action(pg, a, battle)
        a['_done'] = True
    sim_adv(pg, st, t, battle)


def sim_adv(pg, st, t, battle):
    n = int(round((t - st['t']) * FPS))
    if n > 0 and battle:
        while n > 0:
            k = min(n, 300)
            pg.evaluate("k=>window.__game.step(1/30,k)", k)
            n -= k
    if n > 0 or not battle:
        st['t'] = max(st['t'], t)
    else:
        st['t'] = t


# ---------- kamera ----------
def ease(u, kind):
    return u * u * (3 - 2 * u) if kind == 'inout' else u


def cam_at(kfs, t, kind):
    if t <= kfs[0]['t']:
        k = kfs[0]
        return k
    for i in range(len(kfs) - 1):
        a, b = kfs[i], kfs[i + 1]
        if t <= b['t']:
            u = ease((t - a['t']) / max(1e-6, b['t'] - a['t']), kind)
            L = lambda x, y: [x[j] + (y[j] - x[j]) * u for j in range(3)]
            return {'p': L(a['p'], b['p']), 'l': L(a['l'], b['l']), 'fov': a.get('fov', 40) + (b.get('fov', 40) - a.get('fov', 40)) * u, 'roll': a.get('roll', 0) + (b.get('roll', 0) - a.get('roll', 0)) * u}
    return kfs[-1]


SET_CAM_JS = """([c,agl,al])=>{const g=window.__game,w2=window.__w2&&window.__w2.on,ox=w2?0:(g.WOX||0),oz=w2?0:(g.WOZ||0);
  const HC=w2?window.__w2.hCam:H;let bx=0,bz=0,fx=0,fz=1;
  // poloha jednotky v zlomku al kroku simulace (rozmazání pohybu: kamera sleduje stejnou interpolovanou polohu jako model); al=1 = stav simulace
  const A=al==null?1:al,ep=(e)=>(A===1||e.ix0===undefined)?[e.x,e.z]:[e.ix0+(e.ix1-e.ix0)*A,e.iz0+(e.iz1-e.iz0)*A];
  if(c.rel){let L=[];
    if(c.rel==='worm'){L=[[g.worm.hx,g.worm.hz]];fx=Math.sin(g.worm.face);fz=Math.cos(g.worm.face);}
    else if(c.rel==='stage'||c.rel==='stagef'){const s0=window.__stage0||0,q=g.ents.filter(e=>!e.dead&&e.team===(c.rel==='stage'?0:1)&&e.id>s0&&!e.b&&!e.air),tk=q.filter(e=>e.type==='tank'),u=tk.length?tk[0]:q[0];L=u?[ep(u)]:[];}   // vlastní jednotky postavené akcí js (window.__stage0 = poslední id před nimi)
    else if(c.rel==='tank'){const tk=g.ents.filter(e=>!e.dead&&e.team===0&&e.type==='tank');L=tk.length?[ep(tk[0])]:[];}
    else if(c.rel==='flood'){const n=FLD.fl?FLD.fl.length:0;for(let x=-HALF;x<HALF;x+=40)for(let z=-HALF;z<HALF;z+=40){const k=navCell(x,z);if(k>=0&&FLD.fl[k])L.push([x,z]);}}
    else{const tm=c.rel==='own'?0:1;L=g.ents.filter(e=>!e.dead&&e.team===tm&&!e.b&&e.type!=='harv').map(e=>ep(e));}
    if(L.length){bx=L.reduce((a,q)=>a+q[0],0)/L.length;bz=L.reduce((a,q)=>a+q[1],0)/L.length;}
    if(c.aimw){const ax=c.aimw[0]-ox,az=c.aimw[1]-oz,d=Math.hypot(ax-bx,az-bz)||1;fx=(ax-bx)/d;fz=(az-bz)/d;}   // směr k bodu ve světě W2
    if(c.aim){const ax=misLX(c.aim[0],c.aim[1]),az=misLZ(c.aim[0],c.aim[1]),d=Math.hypot(ax-bx,az-bz)||1;fx=(ax-bx)/d;fz=(az-bz)/d;}}
  // offsety q=[bok, vpřed, výška]; bez směru (hd) jsou to osy světa (x, z)
  const cv=(q)=>{let x,z;if(c.rel&&c.hd){x=bx+q[1]*fx-q[0]*fz;z=bz+q[1]*fz+q[0]*fx;}else if(c.rel){x=bx+q[0];z=bz+q[1];}else{x=q[0]-ox;z=q[1]-oz;}
    return [x,agl?HC(x,z)+q[2]:q[2],z];};
  const f=window.__fc;f.p=cv(c.p);f.t=cv(c.l);
  // kamera nesmí být uvnitř budovy bitvy (BINFO): zvedne se nad střechu (vypnutí: "safe": false u záběru)
  if(c.safe!==false&&typeof bldNear==='function'&&typeof pip==='function'){let top=-1e9;bldNear(f.p[0],f.p[2],2,function(b){if(!b.dead&&b.p&&b.h&&pip(f.p[0],f.p[2],b.p))top=Math.max(top,b.base+b.h);});if(top>-1e8&&f.p[1]<top+22)f.p[1]=top+22;}
  if(!w2){f.p[1]=Math.max(f.p[1],H(f.p[0],f.p[2])+2);}
  f.fov=c.fov||40;f.roll=c.roll||0;f.on=true;
  g.__info={bx:bx+ox,bz:bz+oz,fx:fx,fz:fz};}"""

PRIME_JS = """()=>{if(typeof ZON!=='undefined'&&ZON.mesh)ZON.mesh.material.visible=false;if(typeof RSVIS!=='undefined'&&RSVIS)RSVIS.forEach(m=>{if(m)m.material.visible=false;});if(typeof worm!=='undefined'&&worm.on&&typeof wormVis==='function'){for(let i=0;i<45;i++)wormVis(1/30,WV.bd===undefined?1e9:WV.bd);}
  scene.traverse(o=>{if(o.isMesh&&o.geometry&&(o.geometry.type==='RingGeometry'))o.visible=false;});}"""


def render_frame(pg, c, rel=None):
    c = dict(c, rel=rel.get('rel') if rel else None, hd=bool(rel and rel.get('hd')), aim=rel.get('aim') if rel else None, aimw=rel.get('aimw') if rel else None, safe=rel.get('safe', True) if rel else True)
    pg.evaluate(SET_CAM_JS, [c, True])
    pg.evaluate(PRIME_JS)
    wait_idle(pg)


def shot_cam(shot):
    return shot.get('cam_' + ASPECT, shot['cam'])


def prep_shot(pg, shot, battle):
    """Rozjede simulaci do času 0 záběru (warm, akce se záporným časem, until). Vrací (st, acts)."""
    st = {'t': -shot.get('warm', 0)}
    acts = [dict(a) for a in shot.get('actions', [])]
    if shot.get('warm') and battle:
        sim_to(pg, st, 0, acts, battle)
    if shot.get('until') and battle:   # simulace do splnění podmínky (např. začala střelba), čas záběru 0 = okamžik splnění
        for a in acts:
            if a['t'] <= 0:
                run_action(pg, a, battle); a['_done'] = True
        for _ in range(int(shot.get('until_max', 90) * 2)):
            if pg.evaluate("()=>{return !!(%s)}" % shot['until']):
                break
            pg.evaluate("()=>window.__game.step(1/30,15)")
        st['t'] = 0.0
    return st, acts


def stills(pg, shot, out, battle):
    D = shot['dur']
    kfs = shot_cam(shot)
    st, acts = prep_shot(pg, shot, battle)
    res = []
    for suffix, t in (('a', 0.0), ('b', D / 2), ('c', D)):
        if suffix not in arg('--st', 'abc'):    # --st b = jen prostřední snímek (rychlejší ladění kamer)
            continue
        t0 = time.time()
        sim_to(pg, st, t, acts, battle)
        c = cam_at(kfs, t, shot.get('ease', 'inout'))
        if shot.get('hide_js'):
            pg.evaluate("()=>{%s}" % shot['hide_js'])
        render_frame(pg, c, shot if shot.get('rel') else None)
        path = os.path.join(OUT, '%s_%s.jpg' % (shot['id'], suffix))
        if SS == 1:
            pg.screenshot(path=path, type='jpeg', quality=90)
        else:
            finish(grab(pg, 96), path, 92)
        dt = time.time() - t0
        fm = frame_ms(pg)
        res.append((path, dt, fm))
        print('  %s: %.1f s celkem (čekání na dlaždice, krok simulace, snímek), čistý snímek %.1f s' % (os.path.basename(path), dt, fm / 1000))
        sys.stdout.flush()
    return res


# ---------- video ----------
VFRAME_JS = """([T,dtf])=>{const v=window.__vt;v.t+=1000/30*dtf;if(window.__ttl)window.__ttl(T/30);
  if(typeof worm!=='undefined'&&worm.on&&typeof wormVis==='function')wormVis(1/30,WV.bd===undefined?1e9:WV.bd);
  scene.traverse(o=>{if(o.isMesh&&o.geometry&&(o.geometry.type==='RingGeometry'))o.visible=false;});
  if(typeof ZON!=='undefined'&&ZON.mesh)ZON.mesh.material.visible=false;if(typeof RSVIS!=='undefined'&&RSVIS)RSVIS.forEach(m=>{if(m)m.material.visible=false;});%s}"""
HIDE = {}   # JS navíc na snímek podle záběru (skrytí rušivých prvků), plní se z shots.json (klíč "hide")
XDIR = None


def vframe_wait(pg):
    """Jeden snímek s novou kamerou, pak čekání na dlaždice mapy (typicky hned hotovo)."""
    pg.evaluate("()=>window.__vt.step()")
    k = 1
    for _ in range(80):
        if pg.evaluate("()=>!window.__w2||!window.__w2.ready||window.__w2.idle()"):
            break
        pg.evaluate("()=>window.__vt.step()")
        k += 1
    return k


# hloubka ostrosti: vlastní ShaderPass za RenderPass (BokehPass ve vendoru není a přes hook ho nejde přidat bez zásahu do vendor/ ani index.html).
# Hloubka se bere z DepthTexture přidané do obou cílů composeru; rozostření = disk 32 vzorků, poloměr = aperture·|z−focus|/z jako zlomek výšky obrazu.
DOF_JS = """()=>{if(window.__dofSet)return true;
 if(!composer&&typeof initPost==='function'){initPost();if(composer)setPost(true);}   // režim Mapa Prahy běží bez composeru: zapne se postprocessing hry (bloom, barevné ladění) i pro tento záběr
 if(typeof composer==='undefined'||!composer)return false;const P=window.PPLIB,T=P.THREE;
 [composer.renderTarget1,composer.renderTarget2].forEach(rt=>{const d=new T.DepthTexture(rt.width,rt.height);d.type=T.UnsignedIntType;rt.depthTexture=d;rt.dispose();});
 const pass=new P.ShaderPass({uniforms:{tDiffuse:{value:null},tDepth:{value:null},res:{value:new T.Vector2(1,1)},focus:{value:50},aperture:{value:.05},maxblur:{value:.02},near:{value:1},far:{value:1000}},
  vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`uniform sampler2D tDiffuse,tDepth;uniform vec2 res;uniform float focus,aperture,maxblur,near,far;varying vec2 vUv;
   float vz(vec2 uv){float z=texture2D(tDepth,uv).x*2.-1.;return 2.*near*far/(far+near-z*(far-near));}
   float coc(vec2 uv){float z=vz(uv);return clamp(aperture*abs(z-focus)/max(z,.001),0.,maxblur);}
   void main(){float c0=coc(vUv);vec4 base=texture2D(tDiffuse,vUv);if(c0<.0004){gl_FragColor=base;return;}
    float asp=res.x/res.y;vec3 acc=base.rgb;float ws=1.;
    for(int i=1;i<=32;i++){float r=sqrt(float(i)/32.),a=float(i)*2.39996;vec2 o=vec2(cos(a)/asp,sin(a))*r*c0;vec2 uv=vUv+o;
     float ct=coc(uv);float w=clamp(ct/max(r*c0,1e-5),0.,1.);acc+=texture2D(tDiffuse,uv).rgb*w;ws+=w;}
    gl_FragColor=vec4(acc/ws,base.a);}`});
 pass.enabled=false;composer.insertPass(pass,1);
 const r0=pass.render.bind(pass);
 pass.render=function(rr,wb,rb,dt,m){const d=window.__dof,u=this.uniforms,f=window.__fc;u.tDepth.value=rb.depthTexture;u.near.value=camera.near;u.far.value=camera.far;u.res.value.set(rb.width,rb.height);
  u.focus.value=d.focus>0?d.focus:Math.hypot(f.p[0]-f.t[0],f.p[1]-f.t[1],f.p[2]-f.t[2]);u.aperture.value=d.aperture;u.maxblur.value=d.maxblur;r0(rr,wb,rb,dt,m);};
 window.__dof={focus:0,aperture:.05,maxblur:.02};window.__dofSet=function(c){if(c){window.__dof.focus=(typeof c.focus_m==='number')?c.focus_m:0;window.__dof.aperture=c.aperture==null?.05:c.aperture;window.__dof.maxblur=c.maxblur==null?.02:c.maxblur;}pass.enabled=!!c;};
 return true;}"""


def dof_set(pg, shot):
    d = shot.get('dof')
    if d and not pg.evaluate(DOF_JS):
        print('  VAROVÁNÍ: hloubku ostrosti nelze zapnout (composer neběží)'); d = None
    if not d and not pg.evaluate("()=>!!window.__dofSet"):
        return
    pg.evaluate("c=>window.__dofSet(c)", d or None)


def grab(pg, quality):
    """Snímek stránky jako PIL obrázek (JPEG kvalita 96; při supersamplingu a rozmazání se průměrováním artefakty ztratí)."""
    return Image.open(io.BytesIO(pg.screenshot(type='jpeg', quality=quality))).convert('RGB')


def finish(im, path, quality=95):
    """Zmenšení z velikosti okna na výstupní (Lanczos) a uložení JPEG bez podvzorkování barev."""
    if im.size != (OW, OH):
        im = im.resize((OW, OH), Image.LANCZOS)
    im.save(path, quality=quality, subsampling=0)


def shot_mb(shot):
    return max(1, int(shot.get('mb', MB)))


def render_shot(pg, shot, battle, g0, n, FD, PRE, POST, quality=95, pre=True, post=True):
    """Vykreslí záběr: finální snímky g0..g0+n-1 do FD, překryvové (PRE před, POST za) do XDIR (jen když je pro prolínačku potřeba).
    Rozmazání pohybu (mb=N): N podsnímků v intervalu uzávěrky před okamžikem snímku, kamera i modely jednotek se interpolují mezi dvěma kroky
    simulace (interpFrame), podsnímky se zprůměrují. Efekty (výbuchy, částice) se hýbou jen po krocích simulace, ty rozmazat nejdou."""
    D = shot['dur']
    kfs = shot_cam(shot)
    st, acts = prep_shot(pg, shot, battle)
    pg.evaluate("()=>{if(typeof worm!=='undefined'&&worm.on&&typeof wormVis==='function'){for(let i=0;i<45;i++)wormVis(1/30,WV.bd===undefined?1e9:WV.bd);}}")
    dof_set(pg, shot)
    extra = HIDE_JS(shot)
    N = shot_mb(shot)
    sh = float(shot.get('shutter', SHUTTER))
    ease_k = shot.get('ease', 'inout')
    cnt = 0
    for i in range(-PRE if pre else 0, n + (POST if post else 0)):
        t = i / FPS
        if i >= 0:
            sim_to(pg, st, t, acts, battle)
        tt = time.time()
        acc = None
        blur = N > 1 and i >= 0
        for k in range(N if blur else 1):
            off = sh * (N - 1 - k) / (N - 1) / FPS if blur else 0.0     # o kolik dřív než okamžik snímku (poslední podsnímek = okamžik snímku)
            al = 1.0 - off * FPS
            c = cam_at(kfs, min(max(t - off, 0), D), ease_k)
            c = dict(c, rel=shot.get('rel'), hd=bool(shot.get('hd')), aim=shot.get('aim'), aimw=shot.get('aimw'), safe=shot.get('safe', True))
            if blur and battle:
                pg.evaluate("a=>interpFrame(a)", al)
            pg.evaluate(SET_CAM_JS, [c, True, al])
            pg.evaluate(VFRAME_JS % extra, [g0 + i, 1.0 / (N if blur else 1)])
            vframe_wait(pg)
            if not blur and SS == 1:
                break
            im = grab(pg, 96)
            acc = im if acc is None else Image.blend(acc, im, 1.0 / (k + 1))
        if blur and battle:
            pg.evaluate("()=>interpFrame(1)")
        if 0 <= i < n:
            path = os.path.join(FD, 'f_%04d.jpg' % (g0 + i))
            o = os.path.join(XDIR, 'orig_%04d.jpg' % (g0 + i))
            if os.path.exists(o):
                os.remove(o)
        elif i < 0:
            path = os.path.join(XDIR, '%s_pre_%d.jpg' % (shot['id'], i + PRE))
        else:
            path = os.path.join(XDIR, '%s_post_%d.jpg' % (shot['id'], i - n))
        if acc is None:                       # výchozí cesta (bez supersamplingu a rozmazání): snímek rovnou z Chromu jako dřív
            pg.screenshot(path=path, type='jpeg', quality=quality)
        else:
            finish(acc, path, quality)
        cnt += 1
        if os.environ.get('TRAILER_PROF'):
            print('    prof i=%d %.1f s' % (i, time.time() - tt)); sys.stdout.flush()
        if cnt % 10 == 0:
            print('    %s snímek %d/%d' % (shot['id'], cnt, n + (PRE if pre else 0) + (POST if post else 0))); sys.stdout.flush()
    return cnt


def HIDE_JS(shot):
    return shot.get('hide_js', '')


def main():
    cfg = CFG
    allshots = cfg['shots']
    shots = [s for s in allshots if not ONLY or s['id'] in ONLY]
    if RENDER:   # záběry se stejnou scénou po sobě (méně načítání), globální čísla snímků podle pořadí v traileru
        g0, G = 0, {}
        for s in allshots:
            G[s['id']] = (g0, int(round(s['dur'] * FPS)))
            g0 += int(round(s['dur'] * FPS))
        print('celkem snímků:', g0)
        first = {}
        for k, s in enumerate(allshots):
            first.setdefault(json.dumps(cfg['scenes'][s['scene']], sort_keys=True), k)
        shots.sort(key=lambda s: (first[json.dumps(cfg['scenes'][s['scene']], sort_keys=True)], allshots.index(s)))
        global XDIR
        XDIR = FRAMES + '_x'
        os.makedirs(FRAMES, exist_ok=True); os.makedirs(XDIR, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    times, fms = [], []
    with sync_playwright() as p:
        br = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None,
                               args=os.environ.get('CHROME_ARGS', '').split() or None)
        key, ctx, pg = None, None, None
        for s in shots:
            sc = cfg['scenes'][s['scene']]
            k = json.dumps(sc, sort_keys=True)
            print('záběr %s (%s), scéna %s, okno %dx%d, výstup %dx%d, mb %d' % (s['id'], s.get('title', ''), s['scene'], VW, VH, OW, OH, shot_mb(s)))
            t0 = time.time()
            new_page = k != key
            if k != key:
                if ctx:
                    ctx.close()
                ctx, pg = open_scene(br, sc)
                key = k
                print('  scéna načtena za %.0f s' % (time.time() - t0))
            battle = sc['kind'] in ('mission', 'skirmish')
            for fn in s.get('setup', []):
                run_action(pg, dict(fn, t=0), battle)
            apply_env(pg, s.get('env', {}))
            if battle:
                wait_glb(pg)
            if RENDER:
                if new_page:
                    pg.evaluate(VT_ON)
                    if NAME is None:
                        title_setup(pg)
                    elif cfg.get('titles'):
                        reel_title_setup(pg, cfg['titles'])
                t1 = time.time()
                g0, n = G[s['id']]
                n = min(n, int(arg('--limit', n)))
                k = allshots.index(s)
                # překryvové snímky jen tam, kde se opravdu prolíná (cut 'fade'); výchozí shots.json: všude
                need_pre = k > 0 and s.get('cut', 'fade') == 'fade'
                need_post = k < len(allshots) - 1 and allshots[k + 1].get('cut', 'fade') == 'fade'
                cnt = render_shot(pg, s, battle, g0, n, FRAMES, PRE, POST, QUAL, need_pre, need_post)
                print('  %s: %d snímků za %.0f s (%.1f s/snímek)' % (s['id'], cnt, time.time() - t1, (time.time() - t1) / cnt))
                continue
            res = stills(pg, s, OUT, battle)
            times += [r[1] for r in res]
            fms += [r[2] / 1000 for r in res]
        if ctx:
            ctx.close()
        br.close()
    if times:
        print('ČAS NA SNÍMEK (%s, %dx%d, scale %.2f): průměr %.1f s, medián %.1f s, max %.1f s' % (ASPECT, VW, VH, SCALE, sum(times) / len(times), sorted(times)[len(times) // 2], max(times)))
    if fms:
        print('ČISTÝ SNÍMEK (rAF, bez čekání na data): průměr %.1f s, max %.1f s' % (sum(fms) / len(fms), max(fms)))
    print('chyby v konzoli:', errs[:8])


if __name__ == '__main__':
    main()
