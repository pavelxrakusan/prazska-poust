"""Beta2: 3D modely pražských dominant (beta2/js/35-svet-dominanty.js, data beta2/data/landmarks) v Mapě Prahy a v bitvě.
Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_dominanty.py [--quick]

Kontroly:
  1. Mapa Prahy nad Hradčany a nad Vítkovem: manifest a modely načtené, viditelné (lod0/lod1), budovy RÚIAN z replaces_ruian
     ve workeru vynechané (o.skip, žádná jiná), výběr klikem na model vrátí jméno dominanty (panel #w2info), atribuce #w2src;
     přehled 30 km: dominanty nejvýš 2 draw cally (sloučené LOD);
  2. bitva ve výseku Staré Město s modely a s ?nolm: modely ve scéně, budovy RÚIAN zůstávají (stejný počet BINFO), stateHash po 30 s
     simulace shodný, výkon celého snímku (draw cally +6, trojúhelníky +10 %), výběr modelu vrátí budovu dominanty;
  3. snímky do tests/out/beta2_dominanty/ (Hrad z Malé Strany, Staroměstské náměstí s Týnem, Vítkov se Žižkovským vysílačem, Vyšehrad,
     Staré Město v bitvě), v konzoli žádná chyba.
"""
import os, sys, json, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'beta2_dominanty')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'data')
QUICK = '--quick' in sys.argv
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''   # ladění: jen 'mapa' nebo 'bitva'
W, HH = 960, 600
MAN = json.load(open(os.path.join(DATA, 'landmarks', 'manifest.json'), encoding='utf-8')) if os.path.exists(os.path.join(DATA, 'landmarks', 'manifest.json')) else None
LM = {d['id']: d for d in MAN['landmarks']} if MAN else {}
errs = []
ok = True
# Math.random ze semínka + window.__seed (přenastavení těsně před startem bitvy, jako determinism_beta): vizuál při načítání ho spotřebuje různě
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def wait_idle(pg, timeout=300):
    wait_js(pg, "window.__w2&&window.__w2.ready&&window.__w2.idle()&&window.__w2.drawn()>0", timeout)
    for _ in range(3):
        frames(pg, 3)
        wait_js(pg, "window.__w2.idle()", timeout)


def cam(pg, x, z, d, pitch, yaw):
    pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, pitch])
    frames(pg, 2)
    wait_idle(pg)


def wait_lm(pg, ids, timeout=120):
    wait_js(pg, "window.__w2lm&&%s.every(id=>{const L=window.__w2lm.byId(id);return L&&L.st>=2;})" % json.dumps(ids), timeout)
    frames(pg, 3)
    wait_idle(pg)


def org(i):
    o = LM[i]['origin']
    return o[0], o[2]


# pohledy Mapy Prahy: jméno, cíl (x, z), výška kamery, náklon, yaw (dopředu = (−sin yaw, −cos yaw)), dominanty, které mají být vidět
SHOTS = [
    ('hrad_z_male_strany', org('hrad'), 950, 20, math.pi / 4, ['hrad']),
    ('staromestske_nam_tyn', org('tyn'), 480, 26, -math.pi / 2 - 0.25, ['tyn', 'radnice', 'staromestske_namesti']),
    ('vitkov_zizkov', (LM['vitkov']['origin'][0] - 20, LM['vitkov']['origin'][2] + 250), 800, 16, math.pi - 0.05, ['vitkov', 'zizkov_vysilac']),
    ('vysehrad', org('vysehrad'), 650, 24, -math.pi / 2, ['vysehrad', 'vysehrad_hradby']),
    ('vaclavske_namesti', org('svaty_vaclav'), 520, 22, -3 * math.pi / 4, ['vaclavske_namesti', 'vaclavske_namesti_z', 'svaty_vaclav', 'narodni_muzeum']),
    ('letna_metronom', org('metronom_letna'), 650, 20, 0.0, ['metronom_letna', 'stadion_letna']),
    ('vodarna_podoli', org('vodarna_podoli'), 450, 22, math.pi / 2, ['vodarna_podoli']),
] if LM else []


def pick_center(pg):
    """Klik doprostřed obrazovky (a když nic, v okolí po 12 px): první zásah modelu."""
    return pg.evaluate("""([w,h])=>{const c=document.getElementById('c');let r=null;
      for(const [dx,dy] of [[0,0],[12,0],[-12,0],[0,12],[0,-12],[24,24],[-24,24],[24,-24],[-24,-24],[36,0],[-36,0],[0,36],[0,-36]]){
        const o={bubbles:true,clientX:w/2+dx,clientY:h/2+dy,button:0,pointerId:7,isPrimary:true,pointerType:'mouse'};
        c.dispatchEvent(new PointerEvent('pointerdown',o));c.dispatchEvent(new PointerEvent('pointerup',o));
        r={lm:window.__w2lm.selected(),b:window.__w2b.selected(),vis:document.getElementById('w2info').className!=='hide',txt:document.getElementById('w2infob').textContent,at:[dx,dy]};
        if(r.lm)break;}
      return r;}""", [W, HH])


SKIP_JS = """()=>{const S=new Set(window.__w2lm.skip),L=window.__w2b.layer;let rep=0,sk=0,bad=0,tiles=0;
  for(const k in L.T){const o=L.T[k].o;if(!o)continue;tiles++;for(let i=0;i<o.n;i++){const r=S.has(o.rec.kod[i]),s=!!(o.skip&&o.skip[i]);if(r)rep++;if(s)sk++;if(r!==s)bad++;}}
  return {rep,sk,bad,tiles};}"""


def mapa(b):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' or (m.type == 'warning' and 'Dominanty' in m.text) else None)
    pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa')
    print('1) Mapa Prahy')
    wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__w2b.layer&&window.__w2lm&&window.__w2lm.settled()", 180)
    r = pg.evaluate("()=>({n:window.__w2lm.list.length,err:window.__w2lm.err,st:window.__w2lm.list.map(L=>L.st)})")
    check(r['n'] == len(MAN['landmarks']) and not r['err'], 'manifest dominant: %d modelů (%s)' % (r['n'], r['err'] or 'bez chyby'))

    wait_idle(pg)   # úvodní pohled Mapy dočtený, teprve pak přesun kamery (dřív ho ještě přepíše start režimu)
    for label, ids, pk in (('Hradčany', ['hrad', 'loreta', 'strahov', 'mikulas_ms'], 'hrad'), ('Vítkov', ['vitkov', 'zizkov_vysilac', 'karlin_cyril'], 'vitkov')):
        x, z = org(pk)
        cam(pg, x + 300, z + 300, 900, 35, math.pi / 4)
        cam(pg, x + 300, z + 300, 900, 35, math.pi / 4)
        wait_lm(pg, ids)
        st = pg.evaluate("""(ids)=>{const A=window.__w2lm;return {ids:ids.map(id=>{const L=A.byId(id);return [id,L.st,A.vis(0)[L.i]+A.vis(1)[L.i]];}),stats:Object.assign({},A.stats),
          src:document.getElementById('w2src').textContent,m:A.meshes().map(m=>m&&m.geometry.index.count/3)}}""", ids)
        vis = [q for q in st['ids'] if q[2] > 0]
        check(all(q[1] == 2 for q in st['ids']) and len(vis) >= 1 and ('hrad' if pk == 'hrad' else 'vitkov') in [q[0] for q in vis],
              '%s: modely načtené %s, vidět %s; stats %s' % (label, [q[0] for q in st['ids'] if q[1] == 2], [q[0] for q in vis], st['stats']))
        check('Dominanty: vlastní 3D modely' in st['src'], '%s: atribuce #w2src „%s“' % (label, st['src'][-110:]))
        sk = pg.evaluate(SKIP_JS)
        check(sk['rep'] > 0 and sk['bad'] == 0 and sk['sk'] == sk['rep'], '%s: worker vynechal nahrazené budovy RÚIAN %d/%d v %d dlaždicích (jiné vynechané %d)'
              % (label, sk['sk'], sk['rep'], sk['tiles'], sk['bad']))
        bb = LM[pk]['bbox_local']
        cam(pg, x + (bb[0][0] + bb[1][0]) / 2, z + (bb[0][2] + bb[1][2]) / 2, 420, 90, 0.0)
        got = pick_center(pg)
        nm = LM[pk]['name']
        if pk == 'hrad' and got['lm'] and got['lm']['id'] == 'hrad_katedrala':   # střed výřezu Hradu leží v katedrále (samostatný model)
            nm = LM['hrad_katedrala']['name']
        check(got['lm'] and got['lm']['name'] == nm and got['vis'] and nm in got['txt'] and not got['b'],
              '%s: výběr klikem na model = %s' % (label, (got['lm'] or {}).get('name') or got['b'] or got['txt'][:60]))
        pg.evaluate("()=>document.getElementById('w2infox').click()")

    # líné načítání: daleké dominanty (Točná, letiště) se ve středu města nestahují; načtené se dekódují přesně (formát C: gzip + kvantizace)
    lz = pg.evaluate("""()=>{const A=window.__w2lm;return {st:Object.fromEntries(A.list.map(L=>[L.id,L.st])),stats:Object.assign({},A.stats),skip:A.skip.length,
      dec:A.list.filter(L=>L.st===2).map(L=>{const g=L.g.lod0;let mn=[1e9,1e9,1e9],mx=[-1e9,-1e9,-1e9];for(let i=0;i<g.nv;i++)for(let c=0;c<3;c++){const v=g.pos[3*i+c];if(v<mn[c])mn[c]=v;if(v>mx[c])mx[c]=v;}
        let nl=0;for(let i=0;i<g.nv;i++){const x=g.nrm[3*i],y=g.nrm[3*i+1],z=g.nrm[3*i+2];nl=Math.max(nl,Math.abs(Math.hypot(x,y,z)-1));}
        return [L.id,g.nt,g.nv,L.g.lod1.nt,mn,mx,nl,g.c8.length];})}}""")
    loaded = [i for i, v in lz['st'].items() if v == 2]
    print('  Mapa Prahy (high, budovy do 7 km): načteno %d z %d dominant, %.1f MB staženo, chyby %d'
          % (len(loaded), len(MAN['landmarks']), lz['stats']['bytes'] / 1048576, lz['stats']['fail']))
    check(lz['stats']['fail'] == 0 and len(loaded) > 0, 'dominanty se stahují bez chyb')
    check(lz['skip'] == sum(len(LM[i]['replaces_ruian']) for i in loaded), 'nahrazené budovy RÚIAN = jen načtené modely (%d)' % lz['skip'])
    bad = []
    for lid, nt, nv, nt1, mn, mx, nl, nc in lz['dec']:
        e, bb = LM[lid], LM[lid]['bbox_local']
        okb = all(abs(mn[c] - bb[0][c]) <= 0.03 and abs(mx[c] - bb[1][c]) <= 0.03 for c in range(3))
        if nt != e['tris']['lod0'] or nt1 != e['tris']['lod1'] or nv != e.get('verts', {}).get('lod0', nv) or not okb or nl > 1e-3 or nc != 4 * nv:
            bad.append((lid, nt, nv, nt1, mn, mx, nl))
    check(not bad and lz['dec'], 'dekódování %d modelů: trojúhelníky, vrcholy a obálka sedí s manifestem %s' % (len(lz['dec']), bad[:2]))

    print('2) snímky Mapy Prahy')
    for name, (x, z), d, p, yaw, ids in SHOTS:
        pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p*Math.PI/180)", [x, z, d, yaw, p])
        frames(pg, 2)
        wait_lm(pg, ids)
        st = pg.evaluate("(ids)=>ids.map(id=>{const A=window.__w2lm,L=A.byId(id);return A.vis(0)[L.i]+A.vis(1)[L.i];})", ids)
        check(all(v > 0 for v in st), '%s: dominanty %s vidět' % (name, ids))
        pg.screenshot(path=os.path.join(OUT, name + '.jpg'), type='jpeg', quality=85)
    # přehled 30 km: rozpočet draw callů dominant
    pg.evaluate("()=>window.__game.camSet(2500,-7500,30000,0,Math.PI/2)")
    frames(pg, 2)
    wait_idle(pg)
    frames(pg, 4)
    s = pg.evaluate("()=>({lm:Object.assign({},window.__w2lm.stats),w:{calls:window.__w2.stats.glCalls,tris:window.__w2.stats.glTris}})")
    print('  VÝKON přehled 30 km: celý snímek %d draw callů %.2f M trojúh.; dominanty %d dc (lod0 %d, lod1 %d), %d trojúh.'
          % (s['w']['calls'], s['w']['tris'] / 1e6, s['lm']['calls'], s['lm']['v0'], s['lm']['v1'], s['lm']['tris']))
    check(s['lm']['calls'] <= 2, 'přehled 30 km: dominanty %d draw cally (≤ 2 + stíny)' % s['lm']['calls'])
    pg.screenshot(path=os.path.join(OUT, 'praha_30km.jpg'), type='jpeg', quality=85)
    ctx.close()


def boot_hash(win):
    b = {'win': win, 'ws': 'stmesto', 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    from urllib.parse import quote
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def battle(b, nolm):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script(smoke.GL_COUNTER_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.goto(BASE + TEST.replace(os.sep, '/') + ('?nolm' if nolm else '') + boot_hash([1192, -10992, 2000]))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    lazy = None if nolm else pg.evaluate("()=>{const A=window.__w2lm;return {st:Object.fromEntries(A.list.map(L=>[L.id,L.st])),bytes:A.stats.bytes}}")
    r = pg.evaluate("""()=>{const g=window.__game,B=window.__dbg.BINFO,M=window.__map2,m=window.__dbg.scene.getObjectByName('dominanty');
      return {WOX:g.WOX,WOZ:g.WOZ,tick:g.tickNo,nb:B.length,lm:B.filter(b=>b.lm!==undefined).length,empty:B.filter(b=>b.lm!==undefined&&b.t0!==b.t1).length,
        ids:M.stats.landmarks||[],mesh:!!m,mtris:m?m.geometry.index.count/3:0,src:!document.getElementById('lmsrc').hidden}}""")
    wait_js(pg, "window.__w2&&window.__w2.batStats().on&&window.__w2.idle()", 300)
    frames(pg, 4)
    wait_js(pg, "window.__w2.idle()", 300)
    s = pg.evaluate(smoke.FRAME_SAMPLES_JS)
    sm = s['samples']
    r['perf'] = min(sm, key=lambda q: q['calls']) if sm else {'calls': -1, 'tris': -1}
    r['w2lm'] = pg.evaluate("()=>Object.assign({},window.__w2lm.stats)")
    r['lazy'] = lazy
    if not nolm:
        tx, tz = LM['tyn']['origin'][0] - r['WOX'], LM['tyn']['origin'][2] - r['WOZ']
        pg.evaluate("([x,z])=>window.__game.camSet(x,z,420,0,Math.PI/2)", [tx, tz])
        frames(pg, 3)
        r['pick'] = pg.evaluate("""([w,h])=>{ray.setFromCamera({x:0,y:0},camera);const p=m2LmPick(ray);if(!p)return null;
          const L=window.__map2.lm.list.find(L=>L.i===p.b.lm);return {lm:L&&L.id,ru:p.b.ru,name:p.b.def.name}}""", [W, HH])
    t1 = time.time()
    for _ in range(6):
        pg.evaluate("()=>window.__game.step(1/20,100)")   # 6 × 5 s = 30 s simulace
    r['hash'] = pg.evaluate("()=>window.__game.stateHash()")
    r['tick2'] = pg.evaluate("()=>window.__game.tickNo")
    r['simS'] = time.time() - t1
    if not nolm:   # snímky až po stateHash: odkrytí mlhy (VIS/EXPL) by změnilo simulaci
        pg.evaluate("()=>{EXPL.fill(1);VIS.fill(1);fogVis(true);document.body.insertAdjacentHTML('beforeend','<style>#panel,#minifr,#top,#tbar,#grpbar,#herocard,#ov{display:none!important}</style>');}")
        for name, lid, dd, yaw, pitch, off in (('bitva_staromestske_nam_tyn', 'tyn', 380, -math.pi / 2 - 0.3, 0.45, (-40, 0)), ('bitva_hrad_z_male_strany', 'hrad', 800, math.pi / 4, 0.42, (60, 60)),
                                               ('bitva_karluv_most', 'karluv_most', 600, 0.2, 0.5, (0, 0))):
            x, z = LM[lid]['origin'][0] - r['WOX'] + off[0], LM[lid]['origin'][2] - r['WOZ'] + off[1]
            pg.evaluate("([x,z,d,y,p])=>window.__game.camSet(x,z,d,y,p)", [x, z, dd, yaw, pitch])
            frames(pg, 5)
            pg.screenshot(path=os.path.join(OUT, name + '.jpg'), type='jpeg', quality=85)
    ctx.close()
    return r


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        if ONLY != 'bitva':
            mapa(b)
        if ONLY == 'mapa':
            b.close()
            return
        print('3) bitva Staré Město s modely a bez (?nolm)')
        a = battle(b, False)
        n = battle(b, True)
        print('  s modely: %s' % json.dumps({k: a[k] for k in ('tick', 'nb', 'lm', 'ids', 'mtris', 'perf', 'w2lm', 'pick', 'tick2')}, ensure_ascii=False))
        print('  bez:      %s' % json.dumps({k: n[k] for k in ('tick', 'nb', 'lm', 'mtris', 'perf', 'tick2')}, ensure_ascii=False))
        check(a['mesh'] and 'tyn' in a['ids'] and a['lm'] > 0 and a['empty'] == 0 and a['src'], 'bitva: modely ve scéně (%s), %d budov RÚIAN nahrazeno (bez geometrie), %d trojúh. modelů, atribuce v menu'
              % (','.join(a['ids']), a['lm'], a['mtris']))
        lz = a['lazy']
        check(lz['st']['tocna_hangar'] == 0 and lz['st']['ruzyne'] == 0 and all(lz['st'][i] == 2 for i in a['ids']),
              'líné načítání: při startu bitvy načteno %d z %d dominant (%.1f MB), výřez %s, Točná a letiště ne'
              % (sum(1 for v in lz['st'].values() if v == 2), len(lz['st']), lz['bytes'] / 1048576, a['ids']))
        check(not n['mesh'] and n['lm'] == 0 and not n['ids'] and not n['src'], '?nolm: žádné modely, budovy jako dřív')
        check(a['nb'] == n['nb'], 'počet budov BINFO stejný: %d / %d' % (a['nb'], n['nb']))
        check(a['tick'] == n['tick'] and a['tick2'] == n['tick2'] and abs(a['WOX'] - 1192) <= 8 and abs(a['WOZ'] + 10992) <= 8,
              'výsek Staré Město (%s, %s), start na ticku %d, %d ticků' % (a['WOX'], a['WOZ'], a['tick'], a['tick2']))
        check(a['hash'] == n['hash'], 'stateHash po 30 s shodný s ?nolm: %s / %s' % (a['hash'], n['hash']))
        pa, pn = a['perf'], n['perf']
        print('  VÝKON Staré Město start: s modely %d draw callů %.2f M trojúh., bez %d / %.2f M (rozdíl %+d dc, %+.1f %%)'
              % (pa['calls'], pa['tris'] / 1e6, pn['calls'], pn['tris'] / 1e6, pa['calls'] - pn['calls'], 100 * (pa['tris'] / max(1, pn['tris']) - 1)))
        check(pa['calls'] - pn['calls'] <= 6 and pa['tris'] <= pn['tris'] * 1.10, 'rozpočet bitvy: +%d draw callů (≤ 6), trojúhelníky %+.1f %% (≤ +10 %%)'
              % (pa['calls'] - pn['calls'], 100 * (pa['tris'] / max(1, pn['tris']) - 1)))
        pk = a.get('pick') or {}
        check(pk.get('lm') == 'tyn', 'bitva: výběr modelu Týna = budova %s (%s)' % (pk.get('ru'), pk.get('name')))
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', errs[:6])
    global ok
    ok &= not errs


def main():
    for d in ('terrain', 'buildings', 'osm', 'landmarks'):
        if not os.path.exists(os.path.join(DATA, d, 'manifest.json')):
            print('chybí data/%s (vyrob pipeline)' % d)
            sys.exit(1)
    smoke.EXTRA += "camSet:camSet,"
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
