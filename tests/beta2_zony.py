"""Beta2: zóny dominant v bitvě (beta2/js/37-zony.js, data beta2/data/strategy/landmarks_zones.json). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_zony.py [--only zony|mise|domov]

Kontroly:
  a) zóny se načtou ve výseku Staré Město (Staroměstské náměstí, Karlův most, Pražský hrad…), kruhy jsou 1 síť, otisk dat je v __heights.sha;
     domácí výsek (Modřany a Točná): bitva běží, zóna Letiště Točná drží hráč, 30 s simulace bez chyby;
  b) obsazení: jedna jednotka obsadí neutrální zónu za capture_s (ne dřív), spor (dva týmy) postup zastaví, cizí jednotka zónu nejdřív
     neutralizuje (ztráta) a pak obsadí;
  c) bonusy: radar (Žižkovský vysílač) odkryje celý výsek, Staroměstské náměstí přidává cukr, rychlost výroby a poškození podle bonusů;
  d) stateHash: dva běhy se stejným semínkem dají stejný otisk, otisk závisí na stavu zón; uložení a načtení zachová vlastníky, postup a prestiž;
     zničení budovy dominanty vlastním týmem ubere prestiž;
  e) mise Staroměstské náměstí (beta2/mise-b2.js): bot ji dohraje (vítězství);
  f) snímky tests/out/beta2_zony/*.jpg (kruh zóny na Staroměstském náměstí, HUD se seznamem dominant).
"""
import os, sys, json, time, re
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'beta2_zony')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'beta2', 'data')
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
W, HH = 1280, 800
ZJ = json.load(open(os.path.join(DATA, 'strategy', 'landmarks_zones.json'), encoding='utf-8'))
ZD = {d['id']: d for d in ZJ['landmarks']}
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def page(b, url):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' or (m.type == 'warning' and ('Zóny' in m.text or ('Mise' in m.text and 'b2_test_nozone' not in m.text))) else None)
    pg.goto(url)
    return ctx, pg


def skirmish(b, win, ws, nolm=False):
    """Rychlá bitva ve výseku win (svět W2), zastavená na ticku 0 (nolm = bez modelů dominant)."""
    url = BASE + TEST.replace(os.sep, '/') + ('?nolm' if nolm else '') + boot({'win': win, 'ws': ws, 'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'})
    ctx, pg = page(b, url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    return ctx, pg


def step(pg, sec):
    n = int(round(sec * 30))
    while n > 0:
        k = min(n, 300)
        pg.evaluate("k=>window.__game.step(1/30,k)", k)
        n -= k


ZST = "id=>{const Z=window.__zon.Z.find(z=>z.id===id);return Z?{own:Z.own,who:Z.who,p:Z.p,con:Z.con,n:Z.n.slice(),x:Z.x,z:Z.z,cs:Z.cs}:null}"


def zst(pg, zid):
    return pg.evaluate(ZST, zid)


def zony(b):
    print('a) výsek Staré Město: načtení zón')
    ctx, pg = skirmish(b, [1192, -10992, 2000], 'stmesto')
    r = pg.evaluate("""()=>{const z=window.__zon;return {on:z.on,ids:z.Z.map(q=>q.id),own:z.Z.map(q=>[q.id,q.own]),sha:(window.__heights||{}).sha||'',
      mesh:!!z.mesh,mvis:z.mesh&&z.mesh.visible,nmesh:window.__dbg.scene.children.filter(o=>o.name==='zony').length,lmz:Object.keys(z.ZLM).length,
      hud:!document.getElementById('zonl').hidden,rows:document.querySelectorAll('#zonl .zr').length,fac:window.__game.FACT}}""")
    print('  zóny:', r['own'], 'modely→zóny', r['lmz'], 'sha', r['sha'])
    need = ['staromestske_namesti', 'karluv_most', 'prazsky_hrad', 'narodni_divadlo', 'rudolfinum', 'obecni_dum', 'petrin']
    check(r['on'] and all(i in r['ids'] for i in need), 'Staré Město: zóny zapnuté, ve výseku %s' % ', '.join(r['ids']))
    check(r['mesh'] and r['mvis'] and r['nmesh'] == 1, 'kruhy zón jako jedna síť ve scéně')
    check(re.search(r'\+z[0-9a-f]+\.[0-9a-f]+(\+m[0-9a-f]+\.[0-9a-f]+)?$', r['sha']) and not re.sub(r'\+m.*$', '', r['sha']).endswith('.0'), 'otisk dat zón a manifestu dominant v __heights.sha (%s)' % r['sha'])
    own = dict(r['own'])
    check(own['staromestske_namesti'] == 1 and own['karluv_most'] == 1, 'počáteční vlastník: Syndikát (1 soupeř) = tým 1')
    check(r['lmz'] > 0, 'modely dominant navázané na zóny (%d)' % r['lmz'])
    pg.evaluate("()=>{window.__game.paused=true;window.__zon.sel=0}")
    frames(pg, 2)
    check(r['hud'] or pg.evaluate("()=>!document.getElementById('zonl').hidden"), 'HUD: seznam dominant (%d řádků)' % r['rows'])

    print('b) obsazení, spor, ztráta')
    # jen pro test: AI soupeře vypnout (HUMAN), aby jednotky v zónách neřídila; zdravotníci nestřílí, takže spor nekončí bojem
    zid = pg.evaluate("""()=>{const g=window.__game;g.HUMAN[1]=true;const B=g.BASEP;let best=null,bd=-1;
      for(const Z of window.__zon.Z){if(Z.areas.length!==1)continue;const d=Math.min(Math.hypot(Z.x-B[0][0],Z.z-B[0][1]),Math.hypot(Z.x-B[1][0],Z.z-B[1][1]));if(d>bd){bd=d;best=Z;}}
      best.own=-1;best.who=-1;best.p=0;return best.id;}""")
    z0 = zst(pg, zid)
    cs = z0['cs']
    pg.evaluate("""([x,z])=>{const q=findFree(x,z,2,60);const e=window.__game.spawn('medic',0,q[0],q[1]);e.hold=true;window.__tm0=e;}""", [z0['x'], z0['z']])
    step(pg, cs - 2)
    a1 = zst(pg, zid)
    step(pg, 3)
    a2 = zst(pg, zid)
    print('  zóna %s (capture_s %d): po %d s %s, po %d s %s' % (zid, cs, cs - 2, a1, cs + 1, a2))
    check(a1['own'] == -1 and a1['who'] == 0 and 0.9 < a1['p'] < 1 and a2['own'] == 0 and a2['p'] == 1, 'jedna jednotka dobyde neutrální zónu za capture_s (%d s), ne dřív' % cs)
    pg.evaluate("""([x,z])=>{const q=findFree(x+6,z,2,60);const e=window.__game.spawn('medic',1,q[0],q[1]);e.hold=true;window.__tm1=e;}""", [z0['x'], z0['z']])
    step(pg, 1)
    c1 = zst(pg, zid)
    step(pg, 10)
    c2 = zst(pg, zid)
    check(c1['con'] == 1 and c2['con'] == 1 and c2['own'] == 0 and c2['p'] == c1['p'], 'spor: dva týmy v zóně, postup stojí (%s)' % c2)
    pg.evaluate("()=>{window.__game.damage(window.__tm0,1e6)}")
    step(pg, cs / 2 + 1)
    l1 = zst(pg, zid)
    step(pg, cs / 2 + 1)
    l2 = zst(pg, zid)
    step(pg, cs + 1)
    l3 = zst(pg, zid)
    print('  ztráta: %s → %s → %s' % (l1, l2, l3))
    check(l1['own'] == 0 and l1['p'] < 0.6 and l2['own'] == -1 and l3['own'] == 1, 'cizí jednotka nejdřív sníží postup na 0 (ztráta), pak zónu obsadí')

    print('c) bonusy')
    # Staroměstské náměstí (sugar_center, síla 3): +0,8 × 3 cukru za s držiteli; sběrače hráče pryč, ať příjem nekolísá
    pg.evaluate("""()=>{const g=window.__game;g.ents.filter(e=>e.type==='harv').forEach(e=>g.damage(e,1e6));}""")
    step(pg, 1)
    def income(own):
        pg.evaluate("o=>{const Z=window.__zon.Z.find(z=>z.id==='staromestske_namesti');Z.own=o;Z.who=o;Z.p=o>=0?1:0;}", own)
        c0 = pg.evaluate("()=>window.__game.credits[0]")
        step(pg, 10)
        return pg.evaluate("()=>window.__game.credits[0]") - c0
    i0 = income(0)
    i1 = income(-1)
    print('  cukr za 10 s: drží hráč %.1f, neutrální %.1f' % (i0, i1))
    check(20 < i0 - i1 < 27, 'Staroměstské náměstí: +2,4 cukru za s držiteli (rozdíl %.1f za 10 s)' % (i0 - i1))
    tk = pg.evaluate("""()=>{const Z=window.__zon.Z,f=id=>Z.find(z=>z.id===id);const nm=f('narodni_muzeum'),hn=f('hlavni_nadrazi'),hr=f('prazsky_hrad');
      const r={};if(nm){nm.own=0;nm.who=0;nm.p=1;}if(hn){hn.own=0;hn.who=0;hn.p=1;}if(hr){hr.own=0;hr.who=0;hr.p=1;}window.__game.step(1/30,16);
      r.inf=window.__zon.trainK(0,'soldier');r.veh=window.__zon.trainK(0,'tank');r.foe=window.__zon.trainK(1,'soldier');r.dk=window.__zon.ZDK.slice();r.has=[!!nm,!!hn,!!hr];return r;}""")
    print('  výroba a morálka:', tk)
    check(tk['has'] == [True, True, True] and abs(tk['inf'] - 1.2 * 1.3) < 1e-6 and abs(tk['veh'] - 1.2) < 1e-6 and tk['foe'] == 1 and abs(tk['dk'][0] - 1.15) < 1e-6,
          'Národní muzeum (pěchota +30 %), Hlavní nádraží (výroba +20 %), Hrad (poškození +15 %) jen pro držitele')
    # d) determinismus a uložení
    print('d) stateHash a uložení')
    def run_once():
        h0 = pg.evaluate("()=>{window.__seed(7);window.__simSeed=4242;const g=window.__game;g.HUMAN[1]=false;g.newGame();g.paused=true;return g.stateHash()}")
        step(pg, 60)
        return [h0] + pg.evaluate("()=>[window.__game.stateHash(),window.__zon.PR.slice(),window.__zon.Z.map(z=>z.own+':'+z.p.toFixed(3)).join(',')]")
    ha, hb, hc = run_once(), run_once(), run_once()   # A hned po ručních zásazích testu b/c: stav zón minulé hry nesmí prosáknout (mlha při newGame)
    print('  běh A', ha, '\n  běh B', hb, '\n  běh C', hc)
    check(ha[:2] == hb[:2] == hc[:2] and hb[2][1] > 0, 'stateHash po 60 s shodný ve dvou bězích (%s), prestiž Syndikátu roste (%.2f)' % (hb[1], hb[2][1]))
    hz = pg.evaluate("()=>{const g=window.__game,Z=window.__zon.Z[0],h0=g.stateHash(),p=Z.p;Z.p=p*.5;const h1=g.stateHash();Z.p=p;return [h0,h1,g.stateHash()];}")
    check(hz[0] != hz[1] and hz[0] == hz[2], 'stateHash závisí na postupu zóny')
    sv = pg.evaluate("""()=>{const g=window.__game,Z=window.__zon.Z,f=id=>Z.find(z=>z.id===id);const a=f('staromestske_namesti'),k=f('karluv_most');
      a.own=0;a.who=0;a.p=1;k.own=1;k.who=0;k.p=.37;window.__zon.PR[0]=12.5;window.__zon.PR[1]=-3;
      const before={a:[a.own,a.who,a.p],k:[k.own,k.who,k.p],pr:window.__zon.PR.slice()};const ok1=g.saveGame('pp_save');
      a.own=1;a.who=1;k.p=1;window.__zon.PR[0]=0;const ok2=g.loadGame('pp_save');
      const a2=f('staromestske_namesti'),k2=f('karluv_most');return {ok1,ok2,before,after:{a:[a2.own,a2.who,a2.p],k:[k2.own,k2.who,k2.p],pr:window.__zon.PR.slice()},on:window.__zon.on};}""")
    print('  uložení:', sv)
    check(sv['ok1'] and sv['ok2'] and sv['on'] and sv['before'] == sv['after'], 'save/load zachová vlastníky, postup a prestiž zón')
    # zničení budovy dominanty vlastním týmem: prestiž −2× prestige, jednou za památku (druhá budova téže památky už nic)
    pd = pg.evaluate(LMKILL)
    print('  zničení dominanty:', pd)
    check(pd and pd['dead'] and abs(pd['d'] + 2 * pd['pr']) < 1e-6, 'zničení budovy dominanty vlastním týmem: prestiž −2× prestige (%s)' % (pd and pd['name']))
    check(pd and pd['n2'] > 0 and pd['d2'] == 0 and pd['raz'] > 0, 'druhá budova téže památky: bez dalšího postihu (%s budov)' % (pd and pd['n2']))

    print('f) snímky')
    pg.evaluate("""()=>{const g=window.__game;g.newGame();g.paused=true;const Z=window.__zon.Z.find(z=>z.id==='staromestske_namesti');Z.own=1;Z.who=0;Z.p=.4;
      for(let k=0;k<4;k++){const q=findFree(Z.x+k*6,Z.z,2,60);g.spawn('soldier',0,q[0],q[1]);}
      EXPL.fill(1);VIS.fill(1);fogVis(true);window.__zon.sel=window.__zon.Z.indexOf(Z);
      document.body.insertAdjacentHTML('beforeend','<style>#panel{display:none!important}</style>');}""")
    zx = zst(pg, 'staromestske_namesti')
    pg.evaluate("([x,z])=>window.__game.camSet(x,z,420,-0.5,0.7)", [zx['x'], zx['z']])
    frames(pg, 6)
    pg.screenshot(path=os.path.join(OUT, 'staromestske_namesti.jpg'), type='jpeg', quality=85)
    pg.evaluate("([x,z])=>window.__game.camSet(x,z,1600,0.3,1.0)", [zx['x'], zx['z']])
    frames(pg, 6)
    pg.screenshot(path=os.path.join(OUT, 'stare_mesto_prehled.jpg'), type='jpeg', quality=85)
    # radar: výsek se Žižkovským vysílačem
    ctx.close()
    print('c) radar: výsek Žižkov a Staré Město')
    ctx, pg = skirmish(b, [2400, -10400, 2000], 'mapa')
    r = pg.evaluate("""()=>{const g=window.__game;g.HUMAN[1]=true;const Z=window.__zon.Z.find(z=>z.id==='zizkov_vysilac');if(!Z)return null;g.step(1/30,30);const v0=window.__fogdbg();
      Z.own=0;Z.who=0;Z.p=1;g.step(1/30,30);const v1=window.__fogdbg(),rd=window.__zon.ZB[0].radar;
      Z.own=1;Z.who=1;g.step(1/30,30);const v2=window.__fogdbg();return {n:v1.NF*v1.NF,v0:v0.vis,v1:v1.vis,x1:v1.expl,v2:v2.vis,x2:v2.expl,radar:rd};}""")
    print('  radar:', r)
    check(r and r['radar'] == 3 and r['v0'] < r['n'] * 0.5 and r['v1'] == r['n'], 'Žižkovský vysílač: radar odkryje celý výsek (%s / %s polí)' % (r and r['v1'], r and r['n']))
    check(r and r['x1'] < r['n'] * 0.5 and r['v2'] < r['n'] * 0.5, 'radar nepíše do prozkoumaných polí (%s), po ztrátě se mapa znovu zakryje (%s viditelných)' % (r and r['x1'], r and r['v2']))
    ctx.close()


LMKILL = """()=>{const g=window.__game,B=window.__dbg.BINFO,Z=window.__zon.Z;const b=B.find(q=>q.zlm!==undefined&&!q.dead);if(!b)return null;
  const z=Z[b.zlm],p0=window.__zon.PR[0];const src=g.ents.find(e=>e.team===0&&!e.b);g.damage(b,1e7,src);const d=window.__zon.PR[0]-p0;
  const o=B.filter(q=>q!==b&&q.zlm===b.zlm&&q.zlb===b.zlb&&!q.dead),p1=window.__zon.PR[0];o.forEach(q=>g.damage(q,1e7,src));
  return {name:z.name,pr:z.pr,d:d,dead:b.dead,n2:o.length,d2:window.__zon.PR[0]-p1,raz:z.raz,nz:B.filter(q=>q.zlm!==undefined).length};}"""


def lmdet(b):
    print('g) prestiž za zničení památky s modely a bez nich (?nolm): stejný stateHash')
    res = []
    for nolm in (False, True):
        ctx, pg = skirmish(b, [1192, -10992, 2000], 'stmesto', nolm)
        if not nolm:
            wait_js(pg, "window.__map2&&window.__map2.lm&&window.__map2.lm.list&&window.__map2.lm.list.length>0", 120)
        r = pg.evaluate("()=>{const g=window.__game;g.step(1/30,30);return 1}")
        pd = pg.evaluate(LMKILL)
        r = pg.evaluate("()=>{const g=window.__game;g.step(1/30,150);return {h:g.stateHash(),pr:window.__zon.PR.slice(),sha:window.__heights.sha,lm:Object.keys(window.__zon.ZLM).length}}")
        print('  %s:' % ('?nolm' if nolm else 'modely'), pd, r)
        res.append((pd, r))
        ctx.close()
    (pa, ra), (pb, rb) = res
    check(ra['lm'] > 0 and rb['lm'] == 0, 'modely: %d navázaných, ?nolm: %d' % (ra['lm'], rb['lm']))
    check(pa and pb and pa['nz'] == pb['nz'] > 0 and pa['d'] == pb['d'] < 0, 'budovy památek bez GLB stejné (%s), postih %s = %s' % (pa and pa['nz'], pa and pa['d'], pb and pb['d']))
    check(ra['h'] == rb['h'] and ra['pr'] == rb['pr'] and ra['sha'] == rb['sha'], 'stateHash, prestiž a otisk dat shodné s modely i bez (%s)' % ra['h'])


def domov(b):
    print('a) domácí výsek (Modřany a Točná)')
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'ws': 'klasik'})
    ctx, pg = page(b, url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    step(pg, 30)
    r = pg.evaluate("()=>({ids:window.__zon.Z.map(z=>z.id+':'+z.own),on:window.__zon.on,st:window.__game.state,hash:window.__game.stateHash(),nan:window.__game.ents.filter(e=>!isFinite(e.hp)).length})")
    print('  ', r)
    check(r['st'] == 'play' and r['nan'] == 0 and 'letiste_tocna:0' in r['ids'], 'domácí výsek: 30 s simulace, Letiště Točná drží hráč (%s)' % r['ids'])
    m = pg.evaluate("()=>{const r=window.__game.misLoad({id:'b2_test_nozone',n:'Test',zones:true,start:{},obj:[{id:'z',t:'zone',z:'staromestske_namesti',T:10}]});return {r:r,st:window.__game.state,mis:!!window.__game.mis,b:document.getElementById('banner').textContent}}")
    print('  mise bez zóny:', m)
    check(m['r'] is False and not m['mis'] and 'chybí zóna' in m['b'], 'mise s úkolem zone mimo výsek zóny se nespustí (hláška)')
    ctx.close()


def mise(b):
    print('e) mise Staroměstské náměstí (bot)')
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 'b2_staromak', 'auto': 1})
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis", 400)
    pg.evaluate("()=>{window.__game.paused=true}")
    r = pg.evaluate("()=>({id:window.__game.mis.d.id,on:window.__zon.on,z:window.__zon.Z.map(z=>z.id+':'+z.own),u:window.__game.ents.filter(e=>e.team===0).length,btn:!document.getElementById('zmis').hidden})")
    print('  start:', r)
    check(r['id'] == 'b2_staromak' and r['on'] and 'staromestske_namesti:1' in r['z'] and r['u'] >= 10, 'mise načtená ve výseku Staré Město, zóny zapnuté, náměstí drží Syndikát')
    t0 = time.time()
    res = None
    for k in range(80):   # nejvýš 80 × 10 s herního času
        res = pg.evaluate("""()=>{const g=window.__game,Z=window.__zon.Z.find(z=>z.id==='staromestske_namesti');
          if(g.state!=='play')return {end:g.state,t:g.mis&&g.mis.t};
          const own=g.ents.filter(e=>e.team===0&&!e.b&&!e.dead);
          const idle=own.filter(e=>!e.order&&!e.target&&Math.hypot(e.x-Z.x,e.z-Z.z)>Z.areas[0].r*.6);
          if(idle.length){g.issueCmd({c:'am',ids:idle.map(e=>e.id),x:Z.x,z:Z.z});g.flushCmds();}
          g.step(1/30,300);return {t:g.mis.t,own:Z.own,who:Z.who,p:+Z.p.toFixed(2),n:Z.n.slice(),u:own.length,o:g.mis.o,pp:g.mis.p,st:g.state};}""")
        if k % 3 == 0 or res.get('end'):
            print('  ', res)
        if res.get('end') or res.get('st') != 'play':
            break
    fin = pg.evaluate("()=>({st:window.__game.state,mt:document.getElementById('mt').textContent,o:window.__game.mis&&window.__game.mis.o})")
    print('  konec:', fin, '%.0f s' % (time.time() - t0))
    check(fin['st'] == 'over' and 'Vítězství' in fin['mt'], 'bot dohrál misi Staroměstské náměstí (vítězství)')
    pg.screenshot(path=os.path.join(OUT, 'mise_konec.jpg'), type='jpeg', quality=80)
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        if ONLY in ('', 'zony'):
            zony(b)
        if ONLY in ('', 'lm'):
            lmdet(b)
        if ONLY in ('', 'domov'):
            domov(b)
        if ONLY in ('', 'mise'):
            mise(b)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs


def main():
    for d in ('terrain', 'buildings', 'osm', 'strategy'):
        if not os.path.isdir(os.path.join(DATA, d)):
            print('chybí beta2/data/%s' % d)
            sys.exit(1)
    smoke.EXTRA += "camSet:camSet,get FACT(){return FACT;},"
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
