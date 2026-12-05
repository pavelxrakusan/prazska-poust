"""Beta: zátěžový test (mnoho jednotek, prozkoumaná mapa, načítání, shadery, posun kamery). NENÍ v all.py.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/stress_beta.py
Volby: --page (výchozí beta/index.html; „před“: beta/_stress_base.html, kopie zamčeného stavu, necommitovat)  --tag  --scenes 50,150,300,500  --ticks 300  --sweep-frames 300  --skip-load  --skip-scenes  --skip-sweep  --seed N

Výstup: tests/out/beta/stress.json a .cache/sdd/perf/stress-report.md (tabulky; odhad úzkých míst se do reportu dopisuje ručně).
Hru nemění; háčky (simTick, updateFx, findFree, EXPS, ...) se vkládají jen do testovací kopie stránky (EXTRA jako ve smoke.py).
Docker = SwiftShader: absolutní časy vykreslení nic neříkají, počty draw callů a poměry ano. Čas simulace je čistě CPU.
"""
import os, sys, json, time as _time, statistics as st, math, collections
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get VISS(){return VISS},get EXPS(){return EXPS},get NF(){return NF},simTick:simTick,updateFx:updateFx,findFree:findFree,"
                "rf:function(){renderFrame()},get fx(){return fx},get shots(){return shots},"
                "setNoRender:function(v){if(v){if(!window.__rf0)window.__rf0=renderFrame;renderFrame=function(){};}else if(window.__rf0){renderFrame=window.__rf0;}},")
from smoke import BASE, ROOT, TEST, serve, SEED_JS, GL_COUNTER_JS
from playwright.sync_api import sync_playwright

OUT = smoke.OUT
REP_DIR = os.path.join(ROOT, '.cache', 'sdd', 'perf')


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


SCENES = [int(x) for x in arg('--scenes', '50,150,300,500').split(',')]
TICKS = int(arg('--ticks', '300'))
SWEEP_N = int(arg('--sweep-frames', '300'))
# štítek výstupu: měření „před“ běží na kopii beta/_stress_base.html (volba --page), výstup stress_base.json / stress-report_base.md
TAG = arg('--tag', '_base' if '_stress_base' in smoke.PAGE else '')

# ---------------------------------------------------------------- JS ve stránce
INIT_JS = r"""(function(){
 var g=function(){return window.__game};
 var info=function(){var r=window.__dbg&&window.__dbg.renderer;if(!r)return null;var i=r.info;return {p:i.programs?i.programs.length:-1,geo:i.memory.geometries,tex:i.memory.textures};};
 var mon={frames:[],ld:[],goT:0,sweep:null,last:0,prev:{}};
 function loop(t){requestAnimationFrame(loop);
   var sw=mon.sweep,G=g(),rec=false;
   if(sw&&!sw.done&&G&&G.cam){var p=sw.path[sw.i++];G.cam.x=p[0];G.cam.z=p[1];if(sw.i>=sw.path.length)sw.done=true;rec=true;}
   if(mon.last&&mon.frames.length<30000){var f={t:Math.round(t),dt:+(t-mon.last).toFixed(1)};var i=info();if(i){f.p=i.p;f.geo=i.geo;f.tex=i.tex;}
     if(G&&G.cam){f.x=Math.round(G.cam.x);f.z=Math.round(G.cam.z);}if(sw&&!sw.fin)f.sw=1;mon.frames.push(f);}
   if(sw&&sw.done)sw.fin=true;
   mon.last=t;}
 requestAnimationFrame(loop);
 function snap(){var o={};var G=['__unitGlb','__envGlb','__natGlb','__propsGlb'];
   G.forEach(function(n){var v=window[n];if(v)for(var k in v)o[n.slice(2)+'.'+k]=String(v[k]).slice(0,40);});
   var tt=window.__terTex;o['terTex']=tt?JSON.stringify(tt).slice(0,60):'unset';
   o['ortho']=window.__ortho?'set':'unset';o['heights']=window.__heights?'set':'unset';
   var s=window.__unitGlbSrc;if(s)for(var k2 in s)o['src.'+k2]=s[k2];return o;}
 setInterval(function(){var s=snap(),t=performance.now();for(var k in s){if(mon.prev[k]!==s[k]){mon.ld.push({t:Math.round(t),k:k,v:s[k]});mon.prev[k]=s[k];}}},40);
 function raf(){return new Promise(function(r){requestAnimationFrame(r)});}
 function gl(){return window.__dbg.renderer.getContext();}
 function R(){var G=g(),c=gl(),t=performance.now();G.rf();c.finish();return performance.now()-t;}
 var S={mon:mon,info:info,
  loaded:function(){var o=snap(),bad=0,n=0;for(var k in o){if(k.indexOf('src.')===0)continue;n++;if(o[k]==='loading')bad++;}return {n:n,loading:bad,terTex:o.terTex};},
  goMark:function(){mon.goT=performance.now();return mon.goT;},
  setup:function(n,explored,vis){var G=g();G.newGame();G.paused=true;
   var P=G.BASEP[0],E=G.BASEP[1],mx=(P[0]+E[0])/2,mz=(P[1]+E[1])/2,dx=E[0]-P[0],dz=E[1]-P[1],d=Math.hypot(dx,dz)||1;dx/=d;dz/=d;
   var mix=[['soldier',.37],['rocket',.12],['tank',.18],['scout',.05],['arty',.08],['aav',.05],['htank',.05],['raider',.05],['heli',.05]];
   var seq=function(k){var s=0,w=(k*0.61803398875)%1;for(var j=0;j<mix.length;j++){s+=mix[j][1];if(w<s)return mix[j][0];}return 'soldier';};
   var half=Math.floor(n/2),ids=[[],[]],cen=[];
   for(var t=0;t<2;t++){var cx=mx+(t?1:-1)*dx*60,cz=mz+(t?1:-1)*dz*60;cen.push([cx,cz]);
     for(var k=0;k<half;k++){var a=k*2.39996,r=Math.sqrt(k)*7,x=cx+Math.cos(a)*r,z=cz+Math.sin(a)*r,ty=seq(k);
       var q=ty==='heli'?[x,z]:G.findFree(x,z,3,60);var e=G.spawn(ty,t,q[0],q[1]);ids[t].push(e.id);}}
   var ok=[0,1].map(function(t){return G.execCmd(t,{c:'am',ids:ids[t],x:cen[1-t][0],z:cen[1-t][1]});});
   if(explored)G.EXPS.forEach(function(v){v.fill(1);});
   if(vis)G.VISS[0].fill(1);
   G.cam.x=mx;G.cam.z=mz;G.cam.dist=320;
   var live=G.ents.filter(function(e){return !e.dead;}).length;
   return {live:live,cmdOk:ok,mid:[mx,mz],half:G.HALF};},
  tickRun:function(n){var G=g(),a=[],f=[];for(var i=0;i<n;i++){var t0=performance.now();G.simTick(1/30);var t1=performance.now();G.updateFx(1/30);f.push(performance.now()-t1);a.push(t1-t0);}
   var live=G.ents.filter(function(e){return !e.dead;}),bt={};live.forEach(function(e){var k=e.team+(e.b?'b':'u');bt[k]=(bt[k]||0)+1;});
   return {a:a,f:f,live:live.length,teams:bt,state:G.state,pathQ:G.pathQ?G.pathQ.length:-1};},
  frames:async function(nf){var out=[],t0=0;for(var i=0;i<nf+1;i++){await raf();var t=performance.now();if(i)out.push(t-t0);t0=t;}
   var Rs=[R(),R(),R()].sort(function(a,b){return a-b;}),fi=window.__fi&&window.__fi.last;
   return {period:out,rMs:Rs[1],calls:fi?fi.calls:-1,tris:fi?fi.tris:-1,info:info()};},
  firstApp:async function(list){var G=g(),P=G.BASEP[0];G.newGame();G.paused=true;G.EXPS.forEach(function(v){v.fill(1);});G.VISS[0].fill(1);
   G.cam.x=P[0]+10;G.cam.z=P[1]+60;G.cam.dist=140;await raf();await raf();await raf();var res=[];
   for(var i=0;i<list.length;i++){var ty=list[i][0],tm=list[i][1],q=G.findFree(P[0]+(i%7)*9-27,P[1]+55+Math.floor(i/7)*10,3,40);
     var i0=info();G.VISS[0].fill(1);var e=G.spawn(ty,tm,q[0],q[1]);G.VISS[0].fill(1);
     var t0=performance.now();await raf();var p1=performance.now()-t0;var i1=info();t0=performance.now();await raf();var p2=performance.now()-t0;
     res.push({type:ty,team:tm,p1:p1,p2:p2,dp:i1.p-i0.p,dgeo:i1.geo-i0.geo,dtex:i1.tex-i0.tex,progs:i1.p});}
   return res;},
  effect:async function(label,ticks,per,pre){var G=g(),rows=[];if(pre)pre(G);
   var i0=info();await raf();var prev=performance.now();
   for(var k=0;k<ticks;k+=per){var s0=performance.now();for(var j=0;j<per;j++){G.simTick(1/30);G.updateFx(1/30);}var s1=performance.now()-s0;
     await raf();var now=performance.now(),per_=now-prev-s1;prev=now;var i=info();
     rows.push({k:k,step:s1,frame:per_,p:i.p,geo:i.geo,tex:i.tex,fx:G.fx.length,shots:G.shots.length,live:G.ents.filter(function(e){return !e.dead;}).length,state:G.state});}
   return {label:label,rows:rows,p0:i0.p,geo0:i0.geo,tex0:i0.tex};},
  fight:function(G){var P=G.BASEP[0],E=G.BASEP[1],mx=(P[0]+E[0])/2,mz=(P[1]+E[1])/2,dx=E[0]-P[0],dz=E[1]-P[1],d=Math.hypot(dx,dz)||1;dx/=d;dz/=d;
   var kinds=['tank','tank','tank','htank','arty','arty','rocket','rocket','soldier','soldier','soldier','soldier','aav','heli','scout'],ids=[[],[]];
   for(var t=0;t<2;t++)for(var k=0;k<30;k++){var ty=kinds[k%kinds.length],x=mx+(t?1:-1)*dx*(25+(k%5)*5)+(k%6)*4*-dz,z=mz+(t?1:-1)*dz*(25+(k%5)*5)+(k%6)*4*dx;
     var q=ty==='heli'?[x,z]:G.findFree(x,z,3,50);ids[t].push(G.spawn(ty,t,q[0],q[1]).id);}
   G.EXPS.forEach(function(v){v.fill(1);});G.VISS[0].fill(1);G.cam.x=mx;G.cam.z=mz;G.cam.dist=170;
   for(var t2=0;t2<2;t2++)G.execCmd(t2,{c:'am',ids:ids[t2],x:mx+(t2?-1:1)*dx*10,z:mz+(t2?-1:1)*dz*10});},
  sweep:function(path){mon.frames.length=0;mon.sweep={path:path,i:0,done:false,fin:false};},
  sweepDone:function(){return !!(mon.sweep&&mon.sweep.fin);},
  monFrames:function(){return mon.frames;},
  gl:function(){return gl()!==null;}
 };
 window.__S=S;
})();"""

# ---------------------------------------------------------------- pomocné


def stats(a):
    a = sorted(a)
    n = len(a)
    return {'avg': sum(a) / n, 'p50': a[n // 2], 'p95': a[min(n - 1, int(n * .95))], 'max': a[-1], 'n': n}


def prof_analyse(prof, top=25):
    nodes = {n['id']: n for n in prof['nodes']}
    parent = {}
    for n in prof['nodes']:
        for c in n.get('children', []):
            parent[c] = n['id']
    key = {}
    for i, n in nodes.items():
        cf = n['callFrame']
        fn = cf['functionName'] or '(anonymous)'
        url = cf.get('url', '')
        base = 'html' if '_test_' in url else (url.rsplit('/', 1)[-1] if url else '')
        key[i] = (fn, base, cf.get('lineNumber', -1) + 1)
    selft = collections.defaultdict(float)
    incl = collections.defaultdict(float)
    S, D = prof['samples'], prof['timeDeltas']
    total = 0.0
    special = {}
    for i, s in enumerate(S):
        dt = (D[i + 1] if i + 1 < len(D) else D[i]) / 1000.0
        k = key[s]
        if k[0] == '(idle)':
            continue
        total += dt
        selft[k] += dt
        seen = set()
        c = s
        while c is not None:
            kk = key[c]
            if kk not in seen and kk[0] not in ('(root)',):
                seen.add(kk)
                incl[kk] += dt
            c = parent.get(c)
    rows = sorted(selft.items(), key=lambda kv: -kv[1])[:top]
    res = [{'fn': k[0], 'file': k[1], 'line': k[2], 'self_ms': v, 'pct': 100 * v / total if total else 0, 'incl_ms': incl[k]} for k, v in rows]
    inc = sorted([(k, v) for k, v in incl.items() if k[1] == 'html' and not k[0].startswith('(')], key=lambda kv: -kv[1])[:14]
    res_i = [{'fn': k[0], 'file': k[1], 'line': k[2], 'incl_ms': v, 'pct': 100 * v / total if total else 0} for k, v in inc]
    return {'total_ms': total, 'top_self': res, 'top_incl_html': res_i}


def profile(pg, cdp, fn):
    cdp.send('Profiler.start')
    r = fn()
    prof = cdp.send('Profiler.stop')['profile']
    return r, prof_analyse(prof)


def fmt_prof(p, title):
    s = ['**%s** (celkem %.0f ms vzorků mimo idle)' % (title, p['total_ms']), '',
         '| # | funkce | kód:ř. | self ms | self % | incl ms |', '|--|--|--|--|--|--|']
    for i, r in enumerate(p['top_self'], 1):
        s.append('| %d | `%s` | %s:%d | %.0f | %.1f | %.0f |' % (i, r['fn'], r['file'], r['line'], r['self_ms'], r['pct'], r['incl_ms']))
    s += ['', 'Nejvyšší inkluzivní čas (funkce hry):', '', '| funkce | ř. | incl ms | % |', '|--|--|--|--|']
    for r in p['top_incl_html']:
        s.append('| `%s` | %d | %.0f | %.1f |' % (r['fn'], r['line'], r['incl_ms'], r['pct']))
    return '\n'.join(s) + '\n'


# ---------------------------------------------------------------- běh
errs = []
R = {'seed': smoke.SEED, 'ticks': TICKS, 'scenes': [], 'profiles': {}, 'load': {}, 'first': [], 'effects': [], 'sweep': {}}
md = []


def log(*a):
    print(*a, flush=True)


def new_page(b):
    ctx = b.new_context(viewport={'width': 1280, 'height': 720}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.set_default_timeout(900000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script(GL_COUNTER_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}")
    pg.add_init_script(INIT_JS)
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: %s' % e))
    pg.on('console', lambda m: errs.append('console.error: %s' % m.text[:300]) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    return ctx, pg


def phase_load(pg):
    log('== načítání')
    t0 = _time.time()
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    smoke.wait_js(pg, "document.getElementById('go')&&document.getElementById('go').disabled===false", 300)
    log('  menu po %.0f s' % (_time.time() - t0))
    pre = pg.evaluate("()=>window.__S.loaded()")
    smoke.click(pg, '#mnav [data-tab=skirm]')
    go_t = pg.evaluate("()=>{const t=window.__S.goMark();document.getElementById('go').click();return t}")
    smoke.wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.ents.length>5", 300)
    t1 = _time.time()
    while _time.time() - t1 < 150:
        l = pg.evaluate("()=>window.__S.loaded()")
        if l['loading'] == 0 and l['terTex'] != 'unset':
            break
        pg.wait_for_timeout(1000)
    l = pg.evaluate("()=>window.__S.loaded()")
    pg.wait_for_timeout(8000)   # dál sledujeme běžící bitvu: dobíhá ještě něco?
    pg.evaluate("()=>{window.__game.paused=true}")
    d = pg.evaluate("()=>({ld:window.__S.mon.ld,go:window.__S.mon.goT,frames:window.__S.mon.frames.slice(),now:performance.now(),res:performance.getEntriesByType('resource').map(r=>({n:r.name.replace(location.origin+'/',''),s:Math.round(r.startTime),e:Math.round(r.responseEnd),sz:r.encodedBodySize||r.decodedBodySize||0}))})")
    R['load'] = {'pre_menu': pre, 'after': l, 'go': d['go'], 'ld': d['ld'], 'res': d['res']}
    fr = [f for f in d['frames'] if f['t'] >= d['go']]
    fr_top = sorted(fr, key=lambda f: -f['dt'])[:10]
    # změny programů/geometrií/textur v čase po startu hry
    ch = []
    prev = None
    for f in fr:
        if prev and (f.get('p') != prev.get('p') or f.get('geo') != prev.get('geo') or f.get('tex') != prev.get('tex')):
            ch.append({'t': f['t'] - d['go'], 'dt': f['dt'], 'dp': f.get('p', 0) - prev.get('p', 0), 'dgeo': f.get('geo', 0) - prev.get('geo', 0), 'dtex': f.get('tex', 0) - prev.get('tex', 0)})
        prev = f
    R['load']['frames_after_go'] = len(fr)
    R['load']['top_frames'] = [{'t': f['t'] - d['go'], 'dt': f['dt'], 'p': f.get('p'), 'geo': f.get('geo'), 'tex': f.get('tex')} for f in fr_top]
    R['load']['mem_changes'] = ch
    log('  hotovo, snímků po startu %d, událostí načítání %d' % (len(fr), len(d['ld'])))
    s = ['## Načítání a shadery', '', '### 1. Časová osa načítání (ms od navigace stránky; start hry = %.0f ms)' % d['go'], '']
    s += ['Stav po startu: %s (loading = kolik položek ještě „loading“).' % json.dumps(l, ensure_ascii=False), '',
          'Dokončení glTF/textur (změny stavů `__unitGlb/__envGlb/__natGlb/__propsGlb/__terTex/__ortho/__heights`, čas v ms od navigace):', '',
          '| t ms | po startu hry? | položka | stav |', '|--|--|--|--|']
    for e in d['ld']:
        if e['v'] == 'loading' and e['t'] < d['go']:
            continue
        s.append('| %d | %s | %s | %s |' % (e['t'], 'ANO (+%.0f ms)' % (e['t'] - d['go']) if e['t'] > d['go'] else 'ne', e['k'], e['v']))
    late = [r for r in d['res'] if r['e'] > d['go'] and ('assets/' in r['n'] or 'vendor' in r['n'] or r['n'].endswith('.json'))]
    s += ['', 'Síťové odpovědi dokončené až PO startu hry (%d):' % len(late), '', '| n ms | start | konec | velikost kB | soubor |', '|--|--|--|--|--|']
    for r in sorted(late, key=lambda r: r['e'])[:40]:
        s.append('| %d | %d | %d | %.0f | %s |' % (r['e'] - d['go'], r['s'], r['e'], r['sz'] / 1024, r['n']))
    s += ['', 'Největší soubory podle doby stahování (vše):', '', '| doba ms | konec | kB | soubor |', '|--|--|--|--|']
    for r in sorted(d['res'], key=lambda r: -(r['e'] - r['s']))[:8]:
        s.append('| %d | %d | %.0f | %.0f | %s |' % (r['e'] - r['s'], r['e'], r['sz'] / 1024, r['sz'] / 1024, r['n']))
    s += ['', 'Nejdelší snímky po startu hry (rAF perioda; v SwiftShaderu jsou snímky pomalé vždy, sleduj hlavně změny programů):', '',
          '| t po startu ms | perioda ms | programy | geometrie | textury |', '|--|--|--|--|--|']
    for f in R['load']['top_frames']:
        s.append('| %.0f | %.0f | %s | %s | %s |' % (f['t'], f['dt'], f['p'], f['geo'], f['tex']))
    s += ['', 'Snímky, kdy se změnil počet programů / geometrií / textur (nový shader = kompilace, nová geometrie/textura = nahrání na GPU):', '',
          '| t po startu ms | perioda ms | Δprogramy | Δgeometrie | Δtextury |', '|--|--|--|--|--|']
    for c in sorted(ch, key=lambda c: -c['dt'])[:25]:
        s.append('| %.0f | %.0f | %+d | %+d | %+d |' % (c['t'], c['dt'], c['dp'], c['dgeo'], c['dtex']))
    md.append('\n'.join(s) + '\n')


def phase_first(pg):
    log('== první výskyt typů a efektů')
    types = ['soldier', 'rocket', 'scout', 'tank', 'htank', 'raider', 'arty', 'aav', 'heli', 'drone', 'hero',
             'barracks', 'factory', 'radar', 'mg', 'rturret', 'aa', 'silo']
    lst = [[t, 0] for t in types] + [[t, 1] for t in types[:11]]
    rows = pg.evaluate("(l)=>window.__S.firstApp(l)", lst)
    R['first'] = rows
    s = ['### 2. První výskyt typu jednotky/budovy (spawn do mapy, po 2 reálných snímcích; hra v pauze, mlha odkryta)', '',
         'p1 = perioda snímku, kdy typ poprvé přišel do scény; p2 = následující snímek. Δprog = nové shader programy. Absolutní ms jsou SwiftShader.', '',
         '| typ | tým | p1 ms | p2 ms | Δprog | Δgeo | Δtex | programů |', '|--|--|--|--|--|--|--|--|']
    for r in rows:
        s.append('| %s | %d | %.0f | %.0f | %+d | %+d | %+d | %d |' % (r['type'], r['team'], r['p1'], r['p2'], r['dp'], r['dgeo'], r['dtex'], r['progs']))
    base = st.median([r['p2'] for r in rows])
    sp = [r for r in rows if r['p1'] > 2 * base or r['dp'] > 0]
    s += ['', 'Medián p2 = %.0f ms; typy s prvním snímkem > 2× medián nebo s novým programem: %s' % (base, ', '.join('%s/%d' % (r['type'], r['team']) for r in sp) or 'žádné'), '']
    md.append('\n'.join(s) + '\n')

    log('== efekty')
    effs = []
    JSPRE = {
        'boj 30 vs 30 (tanky, raketomety, PVO, vrtulníky)': ("(G)=>window.__S.fight(G)", 240, 3),
        'silo: salva raket': ("(G)=>{var P=G.BASEP[0],E=G.BASEP[1];var q=G.findFree(P[0]+30,P[1]+60,10,80);var s=G.spawn('silo',0,q[0],q[1]);s.cdN=0;s.cdS=0;window.__silo=s;G.fireSilo('salvo',s,(P[0]+E[0])/2,(P[1]+E[1])/2);}", 240, 3),
        'silo: atomovka': ("(G)=>{var P=G.BASEP[0],E=G.BASEP[1];G.fireSilo('nuke',window.__silo,(P[0]+E[0])/2,(P[1]+E[1])/2);}", 420, 4),
        'červ': ("(G)=>{G.setWorm(0.05);}", 600, 6),
        'déšť': ("(G)=>{G.WX.rt=1;G.WX.left=70;G.WX.wx=.6;G.WX.wz=.8;}", 300, 6),
        'písečná bouře': ("(G)=>{G.WX.next=1;}", 300, 6),
        'zřícení budov (osmDamage)': ("(G)=>{var d=window.__dbg,c=G.cam,b=d.BINFO.filter(function(x){return !x.dead&&x.osm&&Math.hypot(x.x-c.x,x.z-c.z)<250;}).slice(0,12);b.forEach(function(x){d.osmDamage(x,1e5);});}", 240, 3),
    }
    pg.evaluate("()=>{const G=window.__game;G.newGame();G.paused=true;G.EXPS.forEach(v=>v.fill(1));G.VISS[0].fill(1);}")
    for label, (pre, ticks, per) in JSPRE.items():
        if label.startswith('boj'):
            pg.evaluate("()=>{const G=window.__game;G.newGame();G.paused=true;}")
        r = pg.evaluate("async ([l,t,p])=>{const f=(" + pre + ");return await window.__S.effect(l,t,p,f);}", [label, ticks, per])
        effs.append(r)
        log('  %s: max snímek %.0f ms, Δprog %d' % (label, max(x['frame'] for x in r['rows']), r['rows'][-1]['p'] - r['p0']))
    R['effects'] = effs
    s = ['### 3. Efekty: nejdelší snímky (render a vizuál bez simulace; perioda snímku mínus čas ticků)', '',
         '| scéna | medián snímku ms | max snímku ms | při ticku | Δprogramy | Δgeo | Δtex | max fx | max střel |', '|--|--|--|--|--|--|--|--|--|']
    for e in effs:
        rows = e['rows']
        fm = st.median([x['frame'] for x in rows])
        mx = max(rows, key=lambda x: x['frame'])
        s.append('| %s | %.0f | %.0f | %d | %+d | %+d | %+d | %d | %d |' % (e['label'], fm, mx['frame'], mx['k'], rows[-1]['p'] - e['p0'], rows[-1]['geo'] - e['geo0'], rows[-1]['tex'] - e['tex0'],
                                                                         max(x['fx'] for x in rows), max(x['shots'] for x in rows)))
    s += ['', 'Snímky, kde se v průběhu efektu změnil počet shader programů (nová kompilace):', '', '| scéna | tick | snímek ms | Δprogram | programů |', '|--|--|--|--|--|']
    n = 0
    for e in effs:
        pp = e['p0']
        for x in e['rows']:
            if x['p'] != pp:
                s.append('| %s | %d | %.0f | %+d | %d |' % (e['label'], x['k'], x['frame'], x['p'] - pp, x['p'])); n += 1
                pp = x['p']
    if not n:
        s.append('| (žádná změna programů) | | | | |')
    s.append('')
    md.append('\n'.join(s) + '\n')


def phase_sweep(pg, cdp):
    log('== posun kamery po mapě')
    half = pg.evaluate("()=>{const G=window.__game;G.newGame();G.paused=true;return G.HALF}")
    # klikatá trasa přes celou mapu: 3 řádky
    pts = []
    a = half * 0.85
    wp = [(-a, -a), (a, -a), (a, 0), (-a, 0), (-a, a), (a, a)]
    segs = list(zip(wp[:-1], wp[1:]))
    L = sum(math.hypot(b[0] - a_[0], b[1] - a_[1]) for a_, b in segs)
    for (p, q) in segs:
        n = max(1, int(SWEEP_N * math.hypot(q[0] - p[0], q[1] - p[1]) / L))
        for i in range(n):
            pts.append([p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n])
    step_m = L / len(pts)
    out = {}
    s = ['### 4. Posun kamery přes celou mapu (%d snímků, %.0f m/snímek, kamera ve výšce dist 320, bez jednotek, hra v pauze)' % (len(pts), step_m), '']
    for mode in ('render', 'bez renderu'):
        pg.evaluate("(v)=>window.__game.setNoRender(v)", mode != 'render')
        pg.evaluate("()=>{const G=window.__game;G.cam.dist=320;}")
        pg.wait_for_timeout(1500)
        pg.evaluate("(p)=>window.__S.sweep(p)", pts)
        cdp.send('Profiler.start')
        t0 = _time.time()
        while not pg.evaluate("()=>window.__S.sweepDone()") and _time.time() - t0 < 600:
            pg.wait_for_timeout(500)
        prof = prof_analyse(cdp.send('Profiler.stop')['profile'])
        fr = [f for f in pg.evaluate("()=>window.__S.monFrames()") if f.get('sw')]
        dts = [f['dt'] for f in fr]
        sd = stats(dts)
        med = sd['p50']
        spikes = []
        prev = None
        for f in fr:
            d = {'dt': f['dt'], 'x': f['x'], 'z': f['z'], 'dp': (f['p'] - prev['p']) if prev and 'p' in f else 0,
                 'dgeo': (f['geo'] - prev['geo']) if prev and 'geo' in f else 0, 'dtex': (f['tex'] - prev['tex']) if prev and 'tex' in f else 0}
            spikes.append(d)
            prev = f
        top = sorted(spikes, key=lambda x: -x['dt'])[:10]
        out[mode] = {'stats': sd, 'top': top, 'profile': prof}
        s += ['#### Režim: %s' % mode, '', 'Perioda snímku ms: medián %.1f, průměr %.1f, p95 %.1f, **max %.0f** (n=%d)' % (sd['p50'], sd['avg'], sd['p95'], sd['max'], sd['n']), '',
              '| perioda ms | kamera x | kamera z | Δprog | Δgeo | Δtex |', '|--|--|--|--|--|--|']
        for x in top:
            s.append('| %.0f | %d | %d | %+d | %+d | %+d |' % (x['dt'], x['x'], x['z'], x['dp'], x['dgeo'], x['dtex']))
        s += ['', fmt_prof(prof, 'CPU profil posunu kamery (%s)' % mode)]
        log('  %s: medián %.1f, max %.0f ms' % (mode, sd['p50'], sd['max']))
    pg.evaluate("()=>window.__game.setNoRender(false)")
    R['sweep'] = out
    md.append('\n'.join(s) + '\n')


def phase_scenes(pg, cdp):
    log('== scény')
    for explored in (False, True):
        for n in SCENES:
            name = '%d jednotek%s' % (n, ', celá mapa prozkoumána' if explored else '')
            su = pg.evaluate("([n,e])=>window.__S.setup(n,e,false)", [n, explored])
            pg.wait_for_timeout(500)
            r = pg.evaluate("(n)=>window.__S.tickRun(n)", TICKS)
            sd = stats(r['a'])
            fx = stats(r['f'])
            fr = pg.evaluate("()=>window.__S.frames(8)")
            ps = st.median(fr['period'])
            sc = {'n': n, 'explored': explored, 'live0': su['live'], 'cmdOk': su['cmdOk'], 'live_end': r['live'], 'teams': r['teams'], 'state': r['state'], 'pathQ': r['pathQ'],
                  'tick': sd, 'fx': fx, 'render_ms': fr['rMs'], 'frame_period_ms': ps, 'calls': fr['calls'], 'tris': fr['tris'], 'info': fr['info']}
            R['scenes'].append(sc)
            log('  %s: spawn %d, tick avg %.2f / p95 %.2f / max %.1f ms, fx %.2f, render %.0f ms, calls %s, state %s, živých po %d' % (name, su['live'], sd['avg'], sd['p95'], sd['max'], fx['avg'], fr['rMs'], fr['calls'], r['state'], r['live']))
            if n >= 300 and (explored or n == max(SCENES)):
                su = pg.evaluate("([n,e])=>window.__S.setup(n,e,false)", [n, explored])
                pg.wait_for_timeout(300)
                _, p = profile(pg, cdp, lambda: pg.evaluate("(n)=>window.__S.tickRun(n)", 200))
                R['profiles']['sim_%d%s' % (n, '_exp' if explored else '')] = p
                if explored:
                    _, pf = profile(pg, cdp, lambda: pg.evaluate("()=>window.__S.frames(12)"))
                    R['profiles']['frame_%d_exp' % n] = pf
                log('    profil %d%s hotov' % (n, ' prozkoumáno' if explored else ''))
    # tabulka
    s = ['## Simulace a vykreslení podle počtu jednotek', '',
         'ms/tick = čas `simTick(1/30)` (AI, cesty, boj, pohyb, počasí, každých 6 ticků mlha). `fx` = `updateFx` na tick (vizuál, běží po snímku). Stav po %d tickách boje. Mezi „celá mapa“ a ne je jediný rozdíl `EXPS[*].fill(1)`.' % TICKS, '',
         '| scéna | spawn | ms/tick avg | p95 | max | updateFx ms | živých po | pathQ | render ms* | perioda snímku ms* | draw calls | trojúhelníků | programů |', '|--|--|--|--|--|--|--|--|--|--|--|--|--|']
    for sc in R['scenes']:
        s.append('| %d%s | %d | %.2f | %.2f | %.1f | %.2f | %d | %s | %.0f | %.0f | %s | %s | %s |' % (sc['n'], ' exp' if sc['explored'] else '', sc['live0'], sc['tick']['avg'], sc['tick']['p95'], sc['tick']['max'], sc['fx']['avg'], sc['live_end'], sc['pathQ'], sc['render_ms'], sc['frame_period_ms'], sc['calls'], sc['tris'], sc['info']['p'] if sc['info'] else '?'))
    s += ['', '*render a perioda jsou SwiftShader (bez GPU), použitelné jen jako poměr; draw calls a trojúhelníky jsou skutečné.', '']
    # růst
    for ex in (False, True):
        pts = [(sc['live0'], sc['tick']['avg']) for sc in R['scenes'] if sc['explored'] == ex and sc['live0'] > 0]
        if len(pts) >= 3:
            xs = [math.log(p[0]) for p in pts]; ys = [math.log(p[1]) for p in pts]
            mx_, my_ = st.mean(xs), st.mean(ys)
            slope = sum((x - mx_) * (y - my_) for x, y in zip(xs, ys)) / sum((x - mx_) ** 2 for x in xs)
            s.append('Růst ms/tick%s: log-log sklon %.2f (1 = lineární, 2 = kvadratický); ms/jednotku: %s' % (' (prozkoumáno)' if ex else '', slope, ', '.join('%d: %.3f' % (p[0], p[1] / p[0]) for p in pts)))
    s.append('')
    for k, p in R['profiles'].items():
        s += ['### CPU profil: %s' % k, '', fmt_prof(p, k)]
    md.append('\n'.join(s) + '\n')


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx, pg = new_page(b)
        cdp = ctx.new_cdp_session(pg)
        cdp.send('Profiler.enable')
        cdp.send('Profiler.setSamplingInterval', {'interval': 250})
        phase_load(pg)
        if '--skip-load' not in sys.argv:
            phase_first(pg)
        if '--skip-sweep' not in sys.argv:
            phase_sweep(pg, cdp)
        if '--skip-scenes' not in sys.argv:
            phase_scenes(pg, cdp)
        b.close()


def main():
    smoke.build_test_copy()
    t0 = _time.time()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    R['errors'] = errs[:20]
    R['secs'] = _time.time() - t0
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(REP_DIR, exist_ok=True)
    json.dump(R, open(os.path.join(OUT, 'stress%s.json' % TAG), 'w'), ensure_ascii=False, indent=1)
    head = ['# Zátěžový test bety (tests/stress_beta.py)', '',
            'Seed %d, Docker/SwiftShader (výkon vykreslení jen relativně), %.0f s běhu. Chyby v konzoli: %s' % (smoke.SEED, R['secs'], errs[:5] or 'žádné'), '']
    # pořadí: scény, načítání a shadery, sweep (podle pořadí vzniku je jiné, seřadit podle nadpisu)
    order = sorted(md, key=lambda x: 0 if x.startswith('## Simulace') else 1)
    open(os.path.join(REP_DIR, 'stress-report%s.md' % TAG), 'w').write('\n'.join(head) + '\n' + '\n'.join(order))
    log('hotovo za %.0f s; chyb v konzoli: %d' % (R['secs'], len(errs)))
    sys.exit(2 if errs else 0)


if __name__ == '__main__':
    main()
