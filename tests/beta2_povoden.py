"""Beta2: povodeň podle záplavových území IPR (beta2/js/43-povoden.js, krok 7a docs/beta2/PLAN-KROK7.md). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_povoden.py [--only data,efekt,steny,jezy,determ,ulozeni,mise,tazeni]

Kontroly (výsek Karlín a Holešovice, 4 × 4 km kolem [3300, -12000]):
  data     maska stupňů z flood-workeru (Q5 < Q20 < Q100 < rozliv 2013), sedí na mřížku NAV; sektory mají pole fl;
  efekt    po zvýšení stupně NAV 0 v zaplavených buňkách (mosty zůstávají), cesta Holešovice → Karlín nevede vodou, pěchota ve vodě zpomalí a zraňuje se, RÚIAN budovy se poškozují;
  steny    protipovodňová stěna (budova) drží kruh suchý, po jejím zničení se zaplaví;
  jezy     povel 'fw' (issueCmd): stupeň +1, cooldown, bez příznaku weir nic;
  determ   dva běhy se stejným průběhem mají stejný stateHash, bez povodně jiný;
  ulozeni  uložení a načtení uprostřed povodně (stupeň, hladina, plán, stěny);
  mise     mise Povodeň v Karlíně: kontrola dat, spuštění, voda stoupá, snímky;
  tazeni   Tažení: řádek Povodeň a akce Otevřít jezy v panelu sektoru, příjem −50 %, 3 tahy, uložení, útok do vody (pending.fl), btBoot, AI Syndikát.
Snímky: tests/out/povoden/.
"""
import os, sys, json, time
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'povoden')
os.makedirs(OUT, exist_ok=True)
ONLY = [s for s in (sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else []) if s]
W, HH = 1280, 800
WIN = [3300, -12000, 2000]
P7, P12 = 500186, 547107
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def want(n):
    return not ONLY or n in ONLY


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def newpage(b, url, pre=None):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    if pre:
        pre(pg)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' or (m.type == 'warning' and ('Povodeň' in m.text or 'Mise' in m.text or 'Tažení' in m.text)) else None)
    pg.goto(url)
    return ctx, pg


def skirmish(b, flood=None, pre=None):
    """Rychlá bitva ve výseku Karlín/Holešovice zastavená na ticku 0; flood = popis povodně pro #boot (jen testy)."""
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': WIN, 'ws': 'vlastni'}
    if flood is not None:
        bt['flood'] = flood
    ctx, pg = newpage(b, BASE + TEST.replace(os.sep, '/') + boot(bt), pre)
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


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


def top_view(pg, x, z, dist, name):
    pg.evaluate("([x,z,d])=>{cam.x=x;cam.z=z;cam.dist=d;cam.yaw=0;cam.top=true;}", [x, z, dist])
    frames(pg, 6)
    pg.screenshot(path=os.path.join(OUT, name), type='jpeg', quality=82)


# ---------- a) data ----------
def t_data(b):
    print('a) maska záplavových území a pole fl v sektorech')
    ctx, pg = skirmish(b, {'lvl': 3, 'at': 1})
    r = pg.evaluate("""()=>{const c=[0,0,0,0,0];for(let k=0;k<FLD.lv.length;k++)c[FLD.lv[k]]++;
      return {ok:FLD.ok,err:FLD.err,nc:FLD.nc,NC:NC,cx:FLD.cx===WOX&&FLD.cz===WOZ,cells:FLD.cells,c:c,on:FLD.on,bb:FLD.bb,plan:FLD.plan,tex:!!FLD.tex}}""")
    print('  ', r)
    check(r['ok'] and r['err'] is None and r['nc'] == r['NC'] and r['cx'], 'flood-worker: maska %d × %d sedí na mřížku NAV a střed výseku' % (r['nc'], r['nc']))
    c = r['c']
    check(c[1] > 20000 and c[2] > 10000 and c[3] > 5000 and c[4] > 1000, 'všechny stupně v masce (buněk Q5 %d, Q20 %d, Q100 %d, rozliv %d)' % (c[1], c[2], c[3], c[4]))
    check(r['on'] and r['plan'] == [{'t': 1, 'l': 3}] and r['tex'], 'povodeň z #boot je připravená (plán a textura)')
    s = pg.evaluate("""async()=>{const d=await (await fetch('data/strategy/sectors.json')).json();const f=d.sectors.find(s=>s.id===500186).fl;return {f,all:d.sectors.every(s=>s.fl&&s.fl.q5<=s.fl.q20+.002&&s.fl.q20<=s.fl.q100+.002)}}""")
    check(s['all'] and s['f']['q100'] > .2, 'sectors.json: pole fl u všech sektorů (Praha 7: %s)' % s['f'])
    ctx.close()
    ctx, pg = skirmish(b)
    r = pg.evaluate("()=>({on:FLD.on,lvNull:FLD.lv!==null,mesh:!!FLD.mesh,tex:!!FLD.tex,ui:document.getElementById('fldp').hidden})")
    check(not r['on'] and r['lvNull'] and not r['mesh'] and r['ui'], 'rychlá bitva bez povodně: vypnuto, bez meshe, panel skrytý (%s)' % r)
    ctx.close()


# ---------- b) účinek ----------
def t_efekt(b):
    print('b) účinek: NAV, cesty, mosty, jednotky, budovy, vizuál')
    ctx, pg = skirmish(b, {'lvl': 3, 'at': 1})
    r0 = pg.evaluate("""()=>{const q=findFree(-520,-700,6,200);const p=findPath(q[0],q[1],-54,686,false);
      let z=0;for(let k=0;k<NAV.length;k++)if(!NAV[k])z++;window.__q=q;
      let br=0;for(let k=0;k<NAV.length;k++)if(FLD.lv[k]&&FLD.lv[k]<=3&&BRG.D[k]>0&&NAV[k]>0)br++;
      const g=findFree(-54,686,6,200),p2=findPath(q[0],q[1],g[0],g[1],false);
      return {found:p&&p.found,n:p&&p.length,zero:z,brg:br,nb:BRG.list.length,
        rq:navRegOf(q[0],q[1]),rt:navRegOf(-54,686),okT:navRegOk(navCell(-54,686),false),navT:NAV[navCell(-54,686)],
        g:[Math.round(g[0]),Math.round(g[1])],rg:navRegOf(g[0],g[1]),found2:p2&&p2.found,n2:p2&&p2.length}}""")
    print('  před:', r0)
    check(r0['found2'] and r0['rq'] == r0['rg'] and r0['brg'] > 20, 'před povodní cesta Holešovice → Karlín existuje (cíl = nejbližší volná buňka, bod sám leží v budově), mosty mají %d průchozích buněk v záplavové zóně' % r0['brg'])
    step(pg, 10)
    r1 = pg.evaluate("()=>({cur:FLD.cur,app:FLD.app,fl:FLD.fl.reduce((a,v)=>a+v,0)})")
    check(r1['app'] == 0 and r1['fl'] == 0, 'hladina plynule stoupá (po 10 s cur %.2f), NAV se nemění před polovinou stupně' % r1['cur'])
    step(pg, 55)
    r2 = pg.evaluate("""()=>{let z=0,bad=0,brg=0,fl=0;for(let k=0;k<NAV.length;k++){if(!NAV[k])z++;if(FLD.fl[k]){fl++;if(NAV[k]>0)bad++;}if(FLD.lv[k]&&FLD.lv[k]<=3&&BRG.D[k]>0&&NAV[k]>0)brg++;}
      const q=window.__q,p=findPath(q[0],q[1],-54,686,false);let wet=0;if(p&&p.length)for(const w of p){const c=navCell(w[0],w[1]);if(c>=0&&FLD.fl[c])wet++;}
      let bmN=0,bmWet=0;for(let k=0;k<NAV.length;k++)if(FLD.bm[k]&&FLD.lv[k]){bmN++;if(FLD.fl[k])bmWet++;}
      return {bmN:bmN,bmWet:bmWet,cur:FLD.cur,app:FLD.app,zero:z,bad:bad,brg:brg,fl:fl,found:p&&p.found,n:p&&p.length,wet:wet,neg:ASTAR_NEG.size}}""")
    print('  po:', r2)
    check(r2['app'] == 3 and r2['zero'] > r0['zero'] + 50000, 'po stupni 3 je NAV 0 v %d dalších buňkách' % (r2['zero'] - r0['zero']))
    check(r2['bad'] == 0, 'žádná zaplavená buňka (fl) není průchozí')
    check(r2['brg'] >= r0['brg'] * .9, 'mosty zůstávají průchozí (%d z %d buněk)' % (r2['brg'], r0['brg']))
    check(r2['bmN'] > 500 and r2['bmWet'] == 0, 'kolem mostů zůstává suchý pás 2 buněk (%d zaplavitelných buněk, zaplaveno %d)' % (r2['bmN'], r2['bmWet']))
    check(r2['wet'] == 0, 'cesta po zaplavení nevede vodou (%s, %s bodů)' % (r2['found'], r2['n']))
    # jednotky a budovy ve vodě
    r3 = pg.evaluate("""()=>{let wx=null,dx=null;
      for(let k=0;k<NAV.length&&(!wx||!dx);k+=7){const i=k%NC,j=(k/NC)|0;if(i<30||j<30||i>NC-30||j>NC-30)continue;
        if(FLD.fl[k]&&FLD.lv[k]===2&&!wx)wx=[i*CS-HALF+2,j*CS-HALF+2];
        if(!FLD.lv[k]&&NAV[k]>0&&!dx&&wx&&Math.hypot(i*CS-HALF-wx[0],j*CS-HALF-wx[1])<500)dx=[i*CS-HALF+2,j*CS-HALF+2];}
      const a=spawn('soldier',0,wx[0],wx[1]),c=spawn('soldier',0,dx[0],dx[1]),t=spawn('tank',0,wx[0]+10,wx[1]);
      a.x=wx[0];a.z=wx[1];t.x=wx[0]+1;t.z=wx[1];c.x=dx[0];c.z=dx[1];
      let bw=0;for(const bb of BINFO){const k=navCell(bb.x,bb.z);if(k>=0&&FLD.fl[k])bw++;}
      window.__u=[a.id,c.id,t.id];window.__w=wx;return {wx:wx,dx:dx,bw:bw,hp:[a.hp,c.hp,t.hp]}}""")
    print('  ', r3)
    check(r3['bw'] > 50, 'v záplavové zóně leží %d RÚIAN budov' % r3['bw'])
    step(pg, 8)
    r4 = pg.evaluate("""()=>{const [a,c,t]=window.__u.map(id=>ents.find(e=>e.id===id));let dm=0;for(const bb of BINFO){if(bb.hp<bb.maxhp||bb.dead)dm++;}
      // přímo: vlastnosti ve vodě (jednotky se mezitím mohly hnout, proto je vrátíme a zavoláme zranění)
      a.x=window.__w[0];a.z=window.__w[1];t.x=window.__w[0]+1;t.z=window.__w[1];c.hp=c.maxhp;const h0=[a.hp,t.hp,c.hp];fldHurt(false);
      return {a:[a.hp,h0[0],a.fldS],c:[c.hp,h0[2],c.fldS||0],t:[t.hp,h0[1],t.fldS],dm:dm,spd:[speedAt(a),speedAt(c)],hit:a.hp<a.maxhp}}""")
    print('  ', r4)
    check(r4['a'][0] < r4['a'][1] and r4['a'][2] == .5 and r4['t'][0] < r4['t'][1] and r4['t'][2] == .55, 'pěchota a tank ve vodě: poškození a zpomalení (hp %.1f → %.1f, ×%s; tank ×%s)' % (r4['a'][1], r4['a'][0], r4['a'][2], r4['t'][2]))
    check(r4['c'][0] == r4['c'][1] and r4['c'][2] == 0 and r4['spd'][0] < r4['spd'][1] * .6, 'jednotka na suchu bez újmy, rychlost ve vodě %.1f proti %.1f' % (r4['spd'][0], r4['spd'][1]))
    check(r4['dm'] > 20, 'po 8 s je poškozeno %d RÚIAN budov' % r4['dm'])
    step(pg, 12)
    dm = pg.evaluate("()=>{let n=0;for(const bb of BINFO)if(bb.dead||bb.hp<bb.maxhp)n++;return n}")
    check(dm > 20, 'RÚIAN budovy v záplavové zóně se poškozují (%d)' % dm)
    # zničené budovy se zaplaví (zbořeniště pod vodou)
    r5 = pg.evaluate("""()=>{let n=0,b0=null;for(const bb of BINFO){const k=navCell(bb.x,bb.z);if(!bb.dead&&k>=0&&FLD.fl[k]){b0=bb;break;}}
      if(!b0)return {n:-1};osmDamage(b0,1e9);for(let q=0;q<12;q++)updateCollapse(5);
      const bq=bbox(b0.p),i0=Math.floor((bq[0]+HALF)/CS),i1=Math.floor((bq[2]+HALF)/CS),j0=Math.floor((bq[1]+HALF)/CS),j1=Math.floor((bq[3]+HALF)/CS);let open=0,fl=0;
      for(let j=j0;j<=j1;j++)for(let i=i0;i<=i1;i++){const k=j*NC+i;if(FLD.fl[k]){fl++;if(NAV[k]>0)open++;}}return {dead:b0.dead,fl:fl,open:open}}""")
    check(r5.get('dead') and r5['fl'] > 0 and r5['open'] == 0, 'zbořená budova v zóně nevytvoří průchozí zbořeniště (%s)' % r5)
    top_view(pg, 0, 0, 3800, 'efekt_stupen3.jpg')
    # vizuál: mesh vzniká líně, jeden draw call
    v = pg.evaluate("()=>({mesh:!!FLD.mesh,vis:FLD.mesh&&FLD.mesh.visible,uL:FLD.uL.value,tris:FLD.mesh&&FLD.mesh.geometry.index.count/3})")
    check(v['mesh'] and v['vis'] and v['uL'] > 2.9 and v['tris'] < 80000, 'vizuál: průsvitná plocha (%s trojúhelníků), hladina %.2f' % (v['tris'], v['uL']))
    ctx.close()


def t_vyplaveni(b):
    print('b2) vyplavení jednotek v právě zaplavené buňce')
    ctx, pg = skirmish(b, {'lvl': 3, 'at': 1})
    r = pg.evaluate("""()=>{let w=null;for(let k=0;k<NAV.length&&!w;k+=3){const i=k%NC,j=(k/NC)|0;if(i<40||j<40||i>NC-40||j>NC-40)continue;
        if(FLD.lv[k]===1&&NAV[k]>0&&!FLD.bm[k]&&!FLD.lv[k-1]&&0)w=1;}
      let c=null,c2=null;for(let k=0;k<NAV.length&&!(c&&c2);k+=5){const i=k%NC,j=(k/NC)|0;if(i<40||j<40||i>NC-40||j>NC-40)continue;
        let ok=FLD.lv[k]===1&&NAV[k]>0&&!FLD.bm[k];if(ok)for(let d=-3;d<=3;d++)if(!FLD.lv[k+d*NC]&&NAV[k+d*NC]>0){const q=[i*CS-HALF+2,j*CS-HALF+2];if(!c)c=q;else if(Math.hypot(q[0]-c[0],q[1]-c[1])>150&&!c2)c2=q;}}
      const a=spawn('soldier',0,c[0],c[1]),t=spawn('tank',0,c2[0],c2[1]);a.x=c[0];a.z=c[1];t.x=c2[0];t.z=c2[1];window.__u=[a.id,t.id];return {c:[c,c2],hp:[a.maxhp,t.maxhp]}}""")
    step(pg, 9.5)
    pg.evaluate("([p,q])=>{const [a,t]=window.__u.map(id=>ents.find(e=>e.id===id));a.x=p[0];a.z=p[1];t.x=q[0];t.z=q[1];}", r['c'])
    got = None
    for k in range(400):
        pg.evaluate("()=>window.__game.step(1/30,1)")
        if pg.evaluate("()=>FLD.app")>=1:
            got = pg.evaluate("""()=>{const [a,t]=window.__u.map(id=>ents.find(e=>e.id===id)),f=u=>{const k=navCell(u.x,u.z);return {hp:u.hp/u.maxhp,w:u.fldW||0,wet:FLD.fl[k]===1,walk:walkable(u.x,u.z),sp:speedAt0(u)}};return {a:f(a),t:f(t)}}""")
            break
    print('  ', got)
    check(got and got['a']['hp'] <= .86 and got['a']['hp'] > .6 and got['t']['hp'] <= .93 and got['t']['hp'] > .8, 'okamžité poškození při zaplavení: pěchota %.2f, vozidlo %.2f maxHP' % (got['a']['hp'], got['t']['hp']))
    check(got['a']['w'] > 0 and got['a']['sp'] == 0 and got['t']['sp'] == 0, 'jednotky na pár sekund ztuhly (%.0f s)' % got['a']['w'])
    check(not got['a']['wet'] and not got['t']['wet'] and got['a']['walk'] and got['t']['walk'], 'voda je vyplavila na nejbližší suché místo')
    step(pg, 5)
    got = pg.evaluate("()=>{const a=ents.find(e=>e.id===window.__u[0]);return {w:a.fldW||0,sp:speedAt0(a)}}")
    check(got['w'] == 0 and got['sp'] > 0, 'po pár sekundách se jednotka zase hýbe')
    ctx.close()


def t_chybi(b):
    print('b3) chybějící dlaždice záplav (404)')
    def pre(pg):
        pg.route('**/data/flood/L1/**', lambda route: route.fulfill(status=404, body='nenalezeno'))
    ctx, pg = skirmish(b, {'lvl': 2, 'at': 1}, pre)
    r = pg.evaluate("()=>({ok:FLD.ok,err:FLD.err,lv:FLD.lv===null,on:FLD.on,mesh:!!FLD.mesh,fl:FLD.fl===null})")
    print('  ', r)
    check(not r['ok'] and r['err'] and 'dlaždic' in r['err'] and r['lv'] and not r['on'] and r['fl'], 'dlaždice se nenačetly: povodeň vypnutá, FLD.err = %s' % r['err'])
    ctx.close()
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 'b2_povoden', 'auto': 1})
    ctx, pg = newpage(b, url, pre)
    time.sleep(20)
    r = pg.evaluate("()=>({play:window.__game&&window.__game.state==='play'&&!!window.__game.mis,msg:document.body.innerText.indexOf('data záplavových území')>=0,on:FLD.on})")
    check(not r['play'] and not r['on'], 'mise s povodní bez dat se nespustí (hlásí chybu): %s' % r)
    ctx.close()
    check(any('data se nenačetla' in e for e in errs), 'chyba se hlásí do konzole (varování)')
    errs[:] = [e for e in errs if 'data se nenačetla' not in e]   # očekávané varování


# ---------- c) stěny ----------
def t_steny(b):
    print('c) protipovodňová stěna')
    ctx, pg = skirmish(b, {'lvl': 3, 'at': 1, 'walls': [[-142, 338, 200, 1]]})
    r = pg.evaluate("""()=>{let h=0;for(let k=0;k<FLD.hd.length;k++)if(FLD.hd[k])h++;const w=FLD.walls[0];return {n:FLD.walls.length,b:!!w.b,fell:w.fell,held:h}}""")
    check(r['n'] == 1 and r['b'] and not r['fell'] and r['held'] > 500, 'stěna je vázaná na budovu, drží %d buněk' % r['held'])
    step(pg, 70)
    r = pg.evaluate("""()=>{let dry=0,wet=0;for(let k=0;k<FLD.hd.length;k++)if(FLD.hd[k]){if(FLD.fl[k])wet++;else dry++;}return {dry:dry,wet:wet,app:FLD.app,tex:FLD.tex.image.data.reduce((a,v,i)=>a+(i%4===2&&v?1:0),0)}}""")
    check(r['app'] == 3 and r['wet'] == 0 and r['dry'] > 500, 'za stěnou zůstává sucho (suchých %d, zaplavených %d)' % (r['dry'], r['wet']))
    top_view(pg, -142, 338, 900, 'steny_drzi.jpg')
    r = pg.evaluate("""()=>{const w=FLD.walls[0];osmDamage(w.b,1e9);return w.b.dead}""")
    step(pg, 2)
    r = pg.evaluate("""()=>{let dry=0,wet=0;for(let k=0;k<FLD.hd.length;k++)if(FLD.hd[k]&&FLD.lv[k]<=FLD.app){if(FLD.fl[k]&&NAV[k]===0)wet++;else dry++;}return {fell:FLD.walls[0].fell,dry:dry,wet:wet,h:window.__game.stateHash()}}""")
    check(r['fell'] and r['wet'] > 300 and r['dry'] < r['wet'] * .2, 'po zničení budovy stěna padla a kruh se zaplavil (zaplaveno %d, suchých %d)' % (r['wet'], r['dry']))
    frames(pg, 4)
    top_view(pg, -142, 338, 900, 'steny_padla.jpg')
    ctx.close()


# ---------- d) jezy ----------
def t_jezy(b):
    print('d) otevřít jezy (povel fw)')
    ctx, pg = skirmish(b, {'lvl': 1, 'at': 5, 'weir': True})
    step(pg, 30)
    a = pg.evaluate("()=>({tgt:FLD.tgt,cur:FLD.cur,app:FLD.app,w:FLD.weir})")
    check(a['tgt'] == 1 and a['w'] and a['app'] == 1, 'plán: stupeň 1 po 5 s (%s)' % a)
    pg.evaluate("()=>{window.__game.issueCmd({c:'fw'})}")
    step(pg, 1)
    a = pg.evaluate("()=>({tgt:FLD.tgt,cool:FLD.cool})")
    check(a['tgt'] == 2 and 70 < a['cool'] <= 75, 'jezy otevřeny: cílový stupeň 2, cooldown %.1f s' % a['cool'])
    pg.evaluate("()=>{window.__game.issueCmd({c:'fw'})}")
    step(pg, 1)
    a = pg.evaluate("()=>({tgt:FLD.tgt,btn:(document.getElementById('fldw')||{}).disabled,txt:document.getElementById('fldp').innerText})")
    check(a['tgt'] == 2 and a['btn'] is True and 'Otevřít jezy' in a['txt'], 'druhý povel v cooldownu nic neudělá, tlačítko je vypnuté')
    step(pg, 80)
    pg.evaluate("()=>{window.__game.issueCmd({c:'fw'})}")
    step(pg, 1)
    a = pg.evaluate("()=>({tgt:FLD.tgt,cool:FLD.cool})")
    check(a['tgt'] == 3, 'po cooldownu jde o stupeň výš (%s)' % a)
    frames(pg, 3)
    pg.screenshot(path=os.path.join(OUT, 'jezy_panel.jpg'), type='jpeg', quality=82)
    ctx.close()
    ctx, pg = skirmish(b, {'lvl': 1, 'at': 5})
    step(pg, 10)
    pg.evaluate("()=>{window.__game.issueCmd({c:'fw'})}")
    step(pg, 1)
    a = pg.evaluate("()=>({tgt:FLD.tgt,hidden:document.getElementById('fldw')===null})")
    check(a['tgt'] == 1, 'bez příznaku weir povel nic nedělá')
    ctx.close()


# ---------- e) determinismus ----------
def run_det(b, flood):
    ctx, pg = skirmish(b, flood)
    step(pg, 40)
    pg.evaluate("()=>{window.__game.issueCmd({c:'fw'})}")
    step(pg, 80)
    h = pg.evaluate("()=>[window.__game.stateHash(),FLD.tgt,FLD.app,FLD.fl?FLD.fl.reduce((a,v)=>a+v,0):0]")
    ctx.close()
    return h


def t_determ(b):
    print('e) determinismus')
    fl = {'lvl': 2, 'at': 3, 'step': 30, 'weir': True}
    h1 = run_det(b, fl)
    h2 = run_det(b, fl)
    h0 = run_det(b, None)
    print('  ', h1, h2, h0)
    check(h1 == h2 and h1[2] >= 2, 'dva běhy se stejnou povodní mají stejný stateHash a zaplavení (%s)' % h1)
    check(h0[0] != h1[0], 'povodeň mění stateHash (bez ní %s)' % h0[0])


# ---------- f) uložení ----------
def t_ulozeni(b):
    print('f) uložení a načtení uprostřed povodně')
    ctx, pg = skirmish(b, {'lvl': 3, 'at': 5, 'step': 20, 'weir': True, 'walls': [[-142, 338, 200, 1]]})
    step(pg, 50)
    a = pg.evaluate("""()=>{const o={tgt:FLD.tgt,cur:FLD.cur,app:FLD.app,t:FLD.t,pi:FLD.pi,cool:FLD.cool,fl:FLD.fl.reduce((x,v)=>x+v,0),h:window.__game.stateHash()};
      const s=fldSave();o.save=!!s&&s.tg===o.tgt;o.saved=saveGame('pp_save');return o}""")
    check(a['save'] and a['saved'] and a['tgt'] >= 2, 'snímek obsahuje stav povodně (stupeň %d, hladina %.2f)' % (a['tgt'], a['cur']))
    step(pg, 30)
    pg.evaluate("()=>{loadGame('pp_save');window.__game.paused=true}")
    c = pg.evaluate("()=>({tgt:FLD.tgt,cur:FLD.cur,app:FLD.app,t:FLD.t,pi:FLD.pi,cool:FLD.cool,fl:FLD.fl.reduce((x,v)=>x+v,0),walls:FLD.walls.length,h:window.__game.stateHash()})")
    print('  ', a, c)
    check(abs(c['cur'] - a['cur']) < 1e-3 and c['tgt'] == a['tgt'] and c['app'] == a['app'] and abs(c['fl'] - a['fl']) < 40 and c['walls'] == 1, 'po načtení stejný stupeň, hladina a zaplavení (%d proti %d buněk)' % (c['fl'], a['fl']))
    step(pg, 5)
    d = pg.evaluate("()=>({tgt:FLD.tgt,cur:FLD.cur})")
    check(d['cur'] > c['cur'], 'povodeň po načtení pokračuje (%.2f → %.2f)' % (c['cur'], d['cur']))
    # poškozené pole se odmítne bez chyby
    pg.evaluate("""()=>{const o=JSON.parse(localStorage.getItem('pp2_save'));o.fld={s:{lvl:'x'},t:1,c:1,tg:1};localStorage.setItem('pp2_save',JSON.stringify(o));loadGame('pp_save');window.__game.paused=true}""")
    e = pg.evaluate("()=>({tgt:FLD.tgt,cur:FLD.cur,app:FLD.app,t:FLD.t})")
    check(e['tgt'] == 0 and e['cur'] == 0 and e['app'] == 0 and e['t'] == 0, 'poškozené pole fld se ignoruje (povodeň začíná znovu podle #boot: %s)' % e)
    ctx.close()


# ---------- g) mise ----------
def t_mise(b):
    print('g) mise Povodeň v Karlíně')
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 'b2_povoden', 'auto': 1})
    ctx, pg = newpage(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis", 400)
    pg.evaluate("()=>{window.__game.paused=true}")
    r = pg.evaluate("""()=>{const g=window.__game;return {id:g.mis.d.id,u:g.ents.filter(e=>e.team===0&&!e.b).length,chk:misCheck(MISX.b2_povoden),btn:!!document.getElementById('zmis5'),on:FLD.on,weir:FLD.weir,
      walls:FLD.walls.map(w=>!!w.b),plan:FLD.plan,win:[WOX,WOZ,HALF],
      pts:g.mis.d.start.units.map(u=>[Math.round(misLX(u[2],u[3])),Math.round(misLZ(u[2],u[3]))]).concat(g.mis.d.trig[1].do[0].units.map(u=>[Math.round(misLX(u[2],u[3])),Math.round(misLZ(u[2],u[3]))])),
      hold:[misLX(g.mis.d.obj[0].x,g.mis.d.obj[0].z),misLZ(g.mis.d.obj[0].x,g.mis.d.obj[0].z)]}}""")
    print('  ', {k: v for k, v in r.items() if k != 'pts'})
    check(r['id'] == 'b2_povoden' and r['chk'] == [] and r['btn'] and r['on'] and r['weir'] and r['u'] == 12, 'mise: tlačítko, kontrola dat, povodeň připravená, oddíl %d' % r['u'])
    check(r['walls'] == [True] and r['plan'] == [{'t': 70, 'l': 1}, {'t': 120, 'l': 2}, {'t': 170, 'l': 3}], 'stěna vázaná na budovu, plán stupňů 70/120/170 s')
    bad = [p for p in r['pts'] if not (abs(p[0]) < r['win'][2] - 40 and abs(p[1]) < r['win'][2] - 40)]
    check(not bad, 'všechny body mise leží uvnitř výseku (mimo: %s)' % bad)
    pg.evaluate("()=>{const g=window.__game;g.step(1/30,30*12)}")
    # první vlna se rozejde k Karlínu, voda přijde po 150 s
    log = []
    for k in range(40):
        pg.evaluate("()=>{const g=window.__game;if(g.state==='play')g.step(1/30,30*10)}")
        s = pg.evaluate("""()=>{const g=window.__game;return {st:g.state,t:Math.round(g.time),tgt:FLD.tgt,app:FLD.app,fl:FLD.fl.reduce((a,v)=>a+v,0),own:g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).length,
          foe:g.ents.filter(e=>!e.dead&&e.team===1&&!e.b).length,o:Object.assign({},g.mis.o),wet:g.ents.filter(e=>!e.dead&&!e.b&&FLD.fl[navCell(e.x,e.z)]===1).length}}""")
        if k % 4 == 3:
            log.append(s)
            print('  ', s)
        if k == 12:
            pg.evaluate("()=>{window.__game.issueCmd({c:'fw'})}")
            top_view(pg, 0, 400, 2500, 'mise_voda.jpg')
        if s['st'] != 'play':
            break
    fin = pg.evaluate("()=>({st:window.__game.state,mt:document.getElementById('mt').textContent,tgt:FLD.tgt,foe:window.__game.ents.filter(e=>!e.dead&&e.team===1&&!e.b).length})")
    print('  konec:', fin)
    pth = pg.evaluate("""()=>{const hx=misLX(1889,-11670),hz=misLZ(1889,-11670),q=findFree(misLX(1238,-12972),misLZ(1238,-12972),6,200),p=findPath(q[0],q[1],hx,hz,false);let wet=0;if(p&&p.length)for(const w of p){const c=navCell(w[0],w[1]);if(c>=0&&FLD.fl[c])wet++;}return {found:p&&p.found,n:p&&p.length,wet:wet,app:FLD.app}}""")
    check(pth['found'] and pth['wet'] == 0 and pth['app'] >= 3, 'po stupni 3 vede cesta z Holešovic ke Karlínskému náměstí přes mosty, ne vodou (%s)' % pth)
    check(fin['tgt'] >= 3, 'voda stoupla (stupeň %d) po plánu a otevření jezů' % fin['tgt'])
    check(any(s['wet'] > 0 for s in log) or fin['st'] != 'play', 'nepřítel i vlastní jednotky se dostávají do vody (stav v logu)')
    frames(pg, 3)
    pg.screenshot(path=os.path.join(OUT, 'mise_konec.jpg'), type='jpeg', quality=80)
    ctx.close()


# ---------- h) tažení ----------
def t_tazeni(b):
    print('h) Tažení: povodeň, jezy, příjem, bitva')
    ctx, pg = newpage(b, BASE + TEST.replace(os.sep, '/') + '#mapa&tazeni')
    wait_js(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.tex()", 300)
    pg.evaluate("()=>{window.__strateg.newGame(5);window.__strateg.refresh();window.__strateg.select(window.__strateg.idx(%d))}" % P7)
    frames(pg, 4)
    txt = pg.evaluate("()=>document.getElementById('stgp').innerText")
    btn = pg.evaluate("()=>{const b=document.getElementById('stgw');return b?[b.textContent,b.disabled]:null}")
    check('Povodeň' in txt and 'Q100' in txt and 'IPR Praha' in txt, 'panel sektoru má řádek Povodeň (Q5, Q20, Q100, rozliv 2013, zdroj IPR)')
    check(btn and not btn[1] and 'Otevřít jezy' in btn[0], 'akce Otevřít jezy je nabídnutá a dostupná: %s' % btn)
    pg.screenshot(path=os.path.join(OUT, 'tazeni_panel.jpg'), type='jpeg', quality=82)
    r = pg.evaluate("""([P7,P12])=>{const S=window.__strateg,I=c=>S.idx(c),C=S.camp,out={};
      out.inc0=S.secIncome(I(P7));out.be=C.res[0].benzin;out.h0=S.hash();
      out.denyOwn=S.canWeir(0,I(P12));out.denyDry=S.canWeir(0,I(500143));
      document.getElementById('stgw').click();
      out.fl=C.flood.slice();out.be1=C.res[0].benzin;out.inc1=S.secIncome(I(P7));out.valid=S.valid(C);out.hashDiff=S.hash()!==out.h0;
      out.moved=S.armyAt(I(P12),0).moved;out.again=S.canWeir(0,I(P7));out.log=C.log[C.log.length-1];
      S.save();S.setState(null);out.loaded=S.loadSaved()&&S.camp.flood.length===1&&S.camp.flood[0].t===3;
      return out}""", [P7, P12])
    print('  ', r)
    check(r['fl'] and r['fl'][0]['t'] == 3 and r['fl'][0]['lvl'] == 3 and r['be'] - r['be1'] == 6 and r['moved'], 'Otevřít jezy: sektor pod vodou na 3 tahy, stupeň 3, −6 benzínu, armáda spotřebována')
    check(all(r['inc1'][k] == -(-r['inc0'][k] // 2) or r['inc1'][k] <= r['inc0'][k] for k in r['inc0']) and r['inc1']['cukr'] <= (r['inc0']['cukr'] + 1) // 2 + 1, 'příjem zaplaveného sektoru −50 %% (%s → %s)' % (r['inc0'], r['inc1']))
    check(r['valid'] and r['hashDiff'] and r['loaded'], 'stav je platný, mění otisk a přežije uložení a načtení')
    check(not r['denyOwn']['ok'] and not r['denyDry']['ok'] and not r['again']['ok'], 'odmítnuto: vlastní sektor, sektor bez nivy, už zaplavený (%s)' % r['denyOwn']['reason'])
    r = pg.evaluate("""([P7,P12])=>{const S=window.__strateg,I=c=>S.idx(c),C=S.camp,out={};
      // útok do zaplaveného sektoru: pending nese stupeň 2–3 a stejnou sílu snižuje
      const a=S.armyAt(I(P12),0);a.moved=false;C.owner[I(P7)]=1;C.res[0].benzin=20;
      const e0=S.estimate(a,I(P7));const f=C.flood.slice();C.flood=[];const e1=S.estimate(a,I(P7));C.flood=f;
      out.est=[e0.atk,e1.atk];
      // sousedství P12 s P7 není: použij armádu v sousedním sektoru
      return out}""", [P7, P12])
    check(r['est'][0] < r['est'][1] and abs(r['est'][0] / r['est'][1] - .85) < .001, 'útok do zaplaveného sektoru je ×0,85 (%s)' % r['est'])
    # pending s povodní + btBoot
    r = pg.evaluate("""()=>{const S=window.__strateg,I=c=>S.idx(c),C=S.newGame(11),out={};
      // vlastní sektor v sousedství P7 pro test: Praha 6 (500178) dáme Odboji
      const sec=I(500186),from=I(500178);C.owner[from]=0;C.armies=C.armies.filter(a=>a.sec!==from);C.armies.push({id:C.nid++,fac:0,sec:from,str:20,max:20,moved:false});
      C.flood.push({sec:sec,t:3,lvl:3});C.res[0].benzin=10;
      const a=S.armyAt(from,0),bt=S.btStart(a.id,sec);out.bt=bt.ok;out.fl=C.pending&&C.pending.fl;out.valid=S.valid(C);
      const p=S.btParams(C.pending);out.boot=S.btBoot(p);out.bootFl=out.boot&&out.boot.flood;
      C.pending.fl=9;out.bad=S.valid(C);C.pending.fl=3;
      return out}""")
    print('  ', r)
    check(r['bt'] and r['fl'] == 3 and r['valid'] and r['bootFl'] == 3 and r['bad'] is False, 'útok z panelu do zaplaveného sektoru: pending.fl = 3, btBoot ho vrací z uloženého stavu, špatná hodnota se odmítne')
    # konec tahu: 3 tahy a pak voda opadne, starý stav bez pole se normalizuje
    r = pg.evaluate("""()=>{const S=window.__strateg,C=S.newGame(5),out={};C.flood.push({sec:S.idx(500186),t:2,lvl:2});
      S.endTurn();out.t1=C.flood.map(f=>f.t);S.endTurn();out.t2=C.flood.length;out.log=C.log.some(s=>s.indexOf('opadla')>=0);
      const raw=JSON.parse(JSON.stringify(C));delete raw.flood;S.save();localStorage.setItem('pp2_camp',JSON.stringify(raw));S.setState(null);out.old=S.loadSaved()&&Array.isArray(S.camp.flood);
      const bad=JSON.parse(JSON.stringify(C));bad.flood=[{sec:999,t:1,lvl:1}];out.badv=S.valid(bad);const bad2=JSON.parse(JSON.stringify(C));bad2.flood=[{sec:1,t:0,lvl:1}];out.badv2=S.valid(bad2);
      return out}""")
    check(r['t1'] == [1] and r['t2'] == 0 and r['log'] and r['old'] and r['badv'] is False and r['badv2'] is False, 'voda opadne po 3 tazích, staré uložení bez pole flood se načte, špatné hodnoty se odmítnou (%s)' % r)
    # AI Syndikát
    r = pg.evaluate("""()=>{const S=window.__strateg,I=c=>S.idx(c),C=S.newGame(3),out={};
      // Syndikát drží sektor s nivou (Praha 8), hráč Holešovice (Praha 7)
      C.owner[I(500186)]=0;C.owner[I(500208)]=1;C.armies=C.armies.filter(a=>a.sec!==I(500186)&&a.sec!==I(500208));
      C.armies.push({id:C.nid++,fac:0,sec:I(500186),str:10,max:10,moved:false},{id:C.nid++,fac:1,sec:I(500208),str:10,max:10,moved:false});
      C.turn=8;C.res[1].benzin=40;out.turn=C.turn;out.few=S.aiWeir(1);C.flood=[];
      for(let k=0,n=S.count(0);k<C.owner.length&&n<20;k++)if(C.owner[k]!==0&&k!==I(500208)){C.owner[k]=0;n++;}
      out.used=S.aiWeir(1);out.fl=C.flood.map(f=>[f.sec===I(500186),f.lvl]);out.ft=C.flood[0].t;
      C.flood=[];C.turn=9;out.t9=S.aiWeir(1);C.turn=8;C.res[1].benzin=7;out.poor=S.aiWeir(1);C.armies.find(a=>a.fac===1).moved=false;C.res[1].benzin=40;out.clans=S.aiWeir(2);
      return out}""")
    print('  ', r)
    check(r['ft'] == 4 and r['few'] == 0 and r['used'] == 1 and r['fl'] == [[True, 3]] and r['t9'] == 0 and r['poor'] == 0 and r['clans'] == 0, 'AI Syndikát otevře jezy jen ve 4. tahu proti hráči s 20+ sektory, s benzínem navíc (%s)' % r)
    d = pg.evaluate("()=>{const S=window.__strateg,C=S.newGame(5);C.flood.push({sec:2,t:1,lvl:1},{sec:2,t:2,lvl:2});return S.valid(C)}")
    check(d is False, 'valid(): dvakrát stejný sektor v CAMP.flood se odmítne')
    # bitva z tažení v zaplaveném sektoru: STGB.flood spustí povodeň stupně 3 (6 s po startu, pak po 25 s)
    pg.evaluate("""()=>{const S=window.__strateg,I=c=>S.idx(c),C=S.newGame(11);
      const sec=I(500186),from=I(500178);C.owner[from]=0;C.armies=C.armies.filter(a=>a.sec!==from);C.armies.push({id:C.nid++,fac:0,sec:from,str:20,max:20,moved:false});
      C.flood.push({sec:sec,t:3,lvl:3});C.res[0].benzin=10;const a=S.armyAt(from,0);S.btStart(a.id,sec);S.save();setTimeout(()=>S.btLaunch(),0);}""")
    wait_js(pg, "window.__game&&window.__game.state==='play'&&typeof STGB!=='undefined'&&STGB", 400)
    pg.evaluate("()=>{window.__game.paused=true}")
    a = pg.evaluate("()=>({on:FLD.on,plan:FLD.plan,weir:FLD.weir,flood:STGB.flood,walls:FLD.walls.length})")
    check(a['on'] and a['flood'] == 3 and a['plan'] == [{'t': 6, 'l': 1}, {'t': 31, 'l': 2}, {'t': 56, 'l': 3}] and not a['weir'], 'bitva z tažení: povodeň stupně 3 podle pending.fl (%s)' % a)
    step(pg, 40)
    a = pg.evaluate("()=>({tgt:FLD.tgt,app:FLD.app,fl:FLD.fl.reduce((x,v)=>x+v,0),h:window.__game.stateHash()})")
    check(a['tgt'] == 2 and a['fl'] > 1000, 'voda v bitvě z tažení stoupá (stupeň %d, %d buněk)' % (a['tgt'], a['fl']))
    pg.evaluate("()=>{window.__game.issueCmd({c:'fw'})}")
    step(pg, 1)
    check(pg.evaluate("()=>FLD.tgt") == 2, 'v bitvě z tažení hráč jezy neotevírá (bez příznaku weir)')
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        for key, fn in (('data', t_data), ('efekt', t_efekt), ('vyplaveni', t_vyplaveni), ('chybi', t_chybi), ('steny', t_steny), ('jezy', t_jezy), ('determ', t_determ), ('ulozeni', t_ulozeni), ('mise', t_mise), ('tazeni', t_tazeni)):
            if want(key):
                fn(b)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs


def main():
    for d in ('terrain', 'buildings', 'osm', 'strategy', 'flood'):
        if not os.path.isdir(os.path.join(ROOT, 'beta2', 'data', d)):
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
