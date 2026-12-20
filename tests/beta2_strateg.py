"""Beta2: strategické tažení na Mapě Prahy, část 6a (beta2/js/42-strateg.js, data beta2/data/strategy/). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_strateg.py [--only data,start,...] [--quick]

Sekce (--only čárkami): data, start, prijem, pohyb, boj, ai, ulozeni, bot, snimky.
  data     57 sektorů, sousedé symetričtí, silnice a mosty (via_bridges, bridges.sectors) konzistentní (Python) a totéž ve hře (STRG.sectors, sousedé);
  start    rozdělení start.campaign (odboj = Praha 12, Libuš, Kunratice, Šeberov), po jedné armádě v sektoru, platný stav, volný režim ze semínka;
  prijem   příjem za tah = součet score držených sektorů podle vzorce (nezávisle v Pythonu), po konci tahu zásoby = před − údržba + příjem;
  pohyb    soused ano, nesoused ne, přes řeku bez mostu ne, s drženým mostem ano, se zničeným ne, armáda se hýbe jednou za tah, slévání;
  boj      auto vyhodnocení deterministické (stejné semínko = stejný výsledek i otisk stavu), výhra a prohra, ztráty obou stran, cena útoku, režim 'battle' stav nemění;
  ai       po 10 tazích AI něco udělala (síla vzrostla, armády se hýbaly), stav validní, žádné NaN, 2× stejný průběh = stejný otisk;
  ulozeni  uložení a načtení (pp2_camp) se shodným otiskem, poškozená data odmítnuta;
  bot      bot odehraje 30 tahů (najímá a útočí) bez chyb, stav konzistentní po každém tahu;
  snimky   Mapa Prahy v režimu Tažení: barvy sektorů (tint v terénu), hranice, značky, výběr klikem na plátno, panel, lišta, akce, konec tažení,
           rozpočet (draw cally +≤ 2 proti Mapě bez tažení, čas snímku), snímky do tests/out/strateg/.
"""
import os, sys, json, time, math
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += "camSet:camSet,get cam(){return cam},setPost:setPost,get postOn(){return postOn},"
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'strateg')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'beta2', 'data', 'strategy')
ONLY = [s for s in (sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else []) if s]
QUICK = '--quick' in sys.argv
W, HH = 1280, 800
errs = []
ok = True


def want(n):
    return not ONLY or n in ONLY


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    ok &= bool(cond)


def frames(pg, n=3):
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", n)


SEC = json.load(open(os.path.join(DATA, 'sectors.json'), encoding='utf-8'))
LNK = json.load(open(os.path.join(DATA, 'links.json'), encoding='utf-8'))
LMK = json.load(open(os.path.join(DATA, 'landmarks_zones.json'), encoding='utf-8'))
SBC = {s['id']: s for s in SEC['sectors']}
P12, LIBUS, KUNR, SEB, ZBR, CHUCH, P4, P1 = 547107, 547051, 547042, 539724, 539864, 547115, 500119, 500054


def newpage(b, hash_=''):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' or (m.type == 'warning' and ('Tažení' in m.text or 'W2' in m.text)) else None)
    pg.goto(BASE + TEST.replace(os.sep, '/') + hash_)
    return pg


def logic_page(b):
    pg = newpage(b)
    wait_js(pg, "window.__strateg&&window.__ppLoaded&&window.__ppLoaded.indexOf('42-strateg')>=0", 120)
    pg.evaluate("()=>window.__strateg.load()")
    return pg


# ---------- 1. data ----------
def t_data(pg):
    print('1) data')
    s = SEC['sectors']
    check(len(s) == 57 and SEC['count'] == 57, '57 sektorů (městských částí)')
    ids = {x['id'] for x in s}
    nb = {x['id']: {n['code'] for n in x['neighbors']} for x in s}
    sym = all(x['id'] in nb[c] for x in s for c in nb[x['id']] if c in nb)
    check(sym and all(c in ids for v in nb.values() for c in v), 'sousedé symetričtí a ukazují jen na existující sektory')
    check(all(x['neighbors'] for x in s), 'každý sektor má souseda (graf bez osamělých)')
    seen, st = {s[0]['id']}, [s[0]['id']]
    while st:
        for c in nb[st.pop()]:
            if c not in seen:
                seen.add(c); st.append(c)
    check(len(seen) == 57, 'graf sousednosti je souvislý (%d z 57)' % len(seen))
    br = {b['id']: b for b in LNK['bridges']}
    rr = {(r['a'], r['b']): r for r in LNK['roads']}
    check(all(tuple(sorted((x['id'], c))) in rr for x in s for c in nb[x['id']]), 'ke každé sousednosti je silnice v links.roads (%d)' % len(rr))
    river = [r for r in LNK['roads'] if r['river']]
    check(river and all(all(k in br for k in r.get('via_bridges', []) + r.get('via_other', [])) for r in river), 'řeka: %d hran, všechny mosty z via_bridges a via_other existují' % len(river))
    check(all(len(b['sectors']) == 2 and all(c in ids for c in b['sectors']) for b in br.values()), 'mosty mají sektory obou břehů (%d mostů)' % len(br))
    check(all(set(sc.keys()) >= {'nabor', 'benzin', 'voda', 'cukr', 'lecba', 'obrana'} and all(1 <= v <= 10 for v in sc.values()) for sc in (x['score'] for x in s)), 'score 1-10 u všech sektorů')
    r = pg.evaluate("""()=>{const S=window.__strateg;return {n:S.sectors.length,lm:S.landmarks.length,hrad:S.hrad,nb:S.sectors.map(s=>s.nb.length),br:Object.keys(S.bridges).length,roads:S.roads.length}}""")
    check(r['n'] == 57 and r['br'] == len(br) and r['roads'] == len(LNK['roads']) and r['hrad'] >= 0 and r['lm'] == len(LMK['landmarks']),
          'hra načetla data: %d sektorů, %d dominant, %d mostů, Hrad v sektoru %s' % (r['n'], r['lm'], r['br'], r['hrad']))
    check(all(r['nb'][i] == len(s[i]['neighbors']) for i in range(57)), 'sousedé ve hře = sousedé v datech')


# ---------- 2. start ----------
def t_start(pg):
    print('2) start')
    r = pg.evaluate("""([a,b,c,d])=>{const S=window.__strateg,C=S.newGame(1);const own=[0,1,2].map(f=>S.count(f));
      const mine=S.sectors.map((s,i)=>C.owner[i]===0?s.id:0).filter(x=>x);const per=S.sectors.map((s,i)=>C.armies.filter(a=>a.sec===i).length);
      return {own,mine,per:per.every(x=>x===1),n:C.armies.length,valid:S.valid(C),turn:C.turn,res:C.res[0],end:C.end,owners:C.owner.slice()}}""", [P12, LIBUS, KUNR, SEB])
    check(sorted(r['mine']) == sorted([P12, LIBUS, KUNR, SEB]), 'hráč (Odboj) drží Praha 12, Libuš, Kunratice, Šeberov: %s' % r['mine'])
    exp = SEC['start']['campaign']
    check([sum(1 for v in exp.values() if v == f) for f in ('odboj', 'syndikat', 'klany')] == r['own'], 'rozdělení = start.campaign: %s' % r['own'])
    check(r['per'] and r['n'] == 57 and r['valid'] and r['turn'] == 1 and r['end'] is None, 'po jedné armádě v sektoru, stav platný, tah 1, tažení neskončilo')
    check(all(v >= 0 for v in r['res'].values()), 'úvodní zásoby: %s' % r['res'])
    f = pg.evaluate("""()=>{const S=window.__strateg,out=[];for(const k of [1,5,16]){const C=S.newGame(1,{free:k});out.push(S.valid(C)&&C.mode==='free'&&C.owner.length===57&&[0,1,2].every(f=>S.count(f)>0));}return out}""")
    ex = pg.evaluate("()=>[1,5,16].map(k=>1)")
    check(all(f), 'volný režim ze semínek 1, 5, 16: platný stav, všechny tři frakce mají sektory')
    fo = SEC['start']['free']['5']['owners']
    got = pg.evaluate("()=>{const S=window.__strateg;return S.newGame(1,{free:5}).owner}")
    check([['odboj', 'syndikat', 'klany'][v] for v in got] == fo, 'volný režim, semínko 5 = start.free[5].owners')


# ---------- 3. příjem ----------
def t_prijem(pg):
    print('3) příjem')
    pg.evaluate("()=>window.__strateg.newGame(2)")
    inc = pg.evaluate("()=>window.__strateg.income(0)")
    mine = [SBC[c] for c in (P12, LIBUS, KUNR, SEB)]
    cu = sum(math.ceil(s['score']['cukr'] * 2) for s in mine)
    nb = sum(s['score']['nabor'] for s in mine)
    be = sum(math.ceil(s['score']['benzin'] * .5) for s in mine)
    vo = sum(math.ceil(s['score']['voda'] * .5) for s in mine)
    lm = sum(l['prestige'] // 2 for l in LMK['landmarks'] if l['sector'] in (P12, LIBUS, KUNR, SEB))
    exp = dict(cukr=cu + lm, nabor=nb, benzin=be, voda=vo)
    check(inc == exp, 'příjem Odboje = součet score (cukr 2×, nábor 1×, benzín a voda ½ nahoru) + dominanty (%s): %s' % (exp, inc))
    check(lm > 0, 'dominanta Točná v držení dává cukr (+%d)' % lm)
    one = pg.evaluate("()=>{const S=window.__strateg;return S.secIncome(S.idx(%d))}" % P12)
    s = SBC[P12]['score']
    check(one == dict(cukr=s['cukr'] * 2, nabor=s['nabor'], benzin=math.ceil(s['benzin'] / 2), voda=math.ceil(s['voda'] / 2)), 'příjem Prahy 12 ze score %s: %s' % (s, one))
    r = pg.evaluate("""()=>{const S=window.__strateg,C=S.camp;const b=Object.assign({},C.res[0]),up=S.upkeep(0);S.endTurn();const inc=S.income(0);
      return {b,up,a:Object.assign({},C.res[0]),inc,turn:C.turn}}""")
    exp2 = {k: r['b'][k] - r['up'].get(k, 0) + r['inc'][k] for k in r['b']}
    check(r['turn'] == 2 and r['a'] == exp2, 'po konci tahu zásoby = před − údržba + příjem: %s' % r['a'])


# ---------- 4. pohyb ----------
def t_pohyb(pg):
    print('4) pohyb')
    r = pg.evaluate("""([P12,LIBUS,P1,CH,ZBR,P4])=>{
      const S=window.__strateg;const out={};const I=c=>S.idx(c);
      let C=S.newGame(3);const a=S.armyAt(I(P12),0);
      out.nei=S.canMove(a,I(LIBUS));out.far=S.canMove(a,I(P1));
      out.chuch=S.canMove(a,I(CH));
      out.zbr=S.canMove(a,I(ZBR));out.zbrOwn=C.owner[I(ZBR)];
      S.setBridge('prazsky_okruh',true);out.zbrDown=S.canMove(a,I(ZBR));S.setBridge('prazsky_okruh',false);
      const info=S.edgeInfo(0,I(P12),I(ZBR));out.info=info;
      // slévání do sousední vlastní armády
      const s0=a.str,l=S.armyAt(I(LIBUS),0).str;const m=S.move(a,I(LIBUS));const merged=S.armyAt(I(LIBUS),0);
      out.merge={ok:m.ok,str:merged.str,exp:s0+l,moved:merged.moved,gone:!S.armyAt(I(P12),0),valid:S.valid(C)};
      out.again=S.canMove(merged,I(P12));
      // přes řeku do vlastního sektoru po drženém mostě, pak se zničeným mostem
      C=S.newGame(3);const zi=I(ZBR);C.owner[zi]=0;const za=S.armyAt(zi);za.fac=0;
      const a2=S.armyAt(I(P12),0);out.riverOwn=S.canMove(a2,zi);
      S.setBridge('prazsky_okruh',true);out.riverOwnDown=S.canMove(a2,zi);S.setBridge('prazsky_okruh',false);
      const mv=S.move(a2,zi);out.riverMove={ok:mv.ok,valid:S.valid(C),at:S.armyAt(zi,0).str};
      // útok přes řeku bez benzínu
      C=S.newGame(3);C.res[0].benzin=0;out.noFuel=S.canMove(S.armyAt(I(P12),0),I(P4));
      // hranice most nedrženého břehu: bez vlastního břehu nelze
      C=S.newGame(3);C.owner[I(P12)]=1;S.armyAt(I(P12)).fac=1;
      return out}""", [P12, LIBUS, P1, CHUCH, ZBR, P4])
    check(r['nei']['ok'] and not r['nei']['attack'], 'soused (Libuš, vlastní) ano: pohyb bez útoku')
    check(not r['far']['ok'] and 'nesousedí' in r['far']['reason'], 'nesoused (Praha 1) ne: %s' % r['far'].get('reason'))
    check(not r['chuch']['ok'] and r['chuch']['reason'], 'přes řeku bez mostu (Velká Chuchle) ne: %s' % r['chuch'].get('reason'))
    br = {b['id']: b for b in LNK['bridges']}['prazsky_okruh']
    check(P12 in br['sectors'] or ZBR in br['sectors'], 'most prazsky_okruh má na jednom břehu Prahu 12 nebo Zbraslav: %s' % br['sectors'])
    check(r['zbr']['ok'] and r['zbr']['river'] and r['zbr']['via'] == 'prazsky_okruh', 'přes řeku s drženým mostem (Zbraslav po Pražském okruhu) ano: %s' % {k: r['zbr'].get(k) for k in ('ok', 'attack', 'via')})
    check(not r['zbrDown']['ok'], 'se zničeným mostem ne: %s' % r['zbrDown'].get('reason'))
    m = r['merge']
    check(m['ok'] and m['str'] == m['exp'] and m['moved'] and m['gone'] and m['valid'], 'přesun do vlastního sektoru slije armády (síla %s = %s), stav platný' % (m['str'], m['exp']))
    check(not r['again']['ok'] and 'už' in r['again']['reason'], 'armáda se hýbe jen jednou za tah: %s' % r['again'].get('reason'))
    check(r['riverOwn']['ok'] and not r['riverOwn']['attack'] and not r['riverOwnDown']['ok'], 'přes řeku do vlastního sektoru jen po nezničeném mostě')
    check(r['riverMove']['ok'] and r['riverMove']['valid'], 'přesun přes řeku proběhl, stav platný')
    check(not r['noFuel']['ok'] and r['noFuel'].get('attack') and 'benzín' in r['noFuel']['reason'], 'útok bez benzínu ne: %s' % r['noFuel'].get('reason'))


# ---------- 5. boj ----------
def t_boj(pg):
    print('5) boj')
    js = """([P12,P4,seed,str])=>{
      const S=window.__strateg;const I=c=>S.idx(c);const C=S.newGame(seed);const a=S.armyAt(I(P12),0);a.str=a.max=str;
      const h0=S.hash(),be=C.res[0].benzin,def0=S.armyAt(I(P4)),dstr=def0?def0.str:0,own0=C.owner[I(P4)];
      const bt=S.resolveAttack(a,I(P4),'battle');const hb=S.hash();
      const r=S.resolveAttack(a,I(P4),'auto');
      return {r,h0,hb,h1:S.hash(),be,be1:C.res[0].benzin,dstr,own0,own1:C.owner[I(P4)],atSec:a.sec===I(P4),exists:C.armies.indexOf(a)>=0,aStr:a.str,valid:S.valid(C),bt,
        def:S.armyAt(I(P4))&&S.armyAt(I(P4)).fac,rs:C.rs}}"""
    win = pg.evaluate(js, [P12, P4, 7, 90])
    win2 = pg.evaluate(js, [P12, P4, 7, 90])
    check(win['r']['ok'] and win['r']['won'], 'silná armáda (síla 90) dobyla Prahu 4 (q %.2f)' % win['r']['q'])
    check(win['hb'] == win['h0'] and win['bt']['pending'] and win['bt']['mode'] == 'battle', "mód 'battle' jen popíše bitvu a stav nemění (střed %s, %s)" % (round(win['bt']['cx']), round(win['bt']['cz'])))
    check(win['r']['atkLoss'] > 0 and (win['dstr'] == 0 or win['r']['defLoss'] > 0), 'ztráty obou stran: útočník %d, obránce %d (obránce měl sílu %d)' % (win['r']['atkLoss'], win['r']['defLoss'], win['dstr']))
    check(win['own0'] != 0 and win['own1'] == 0 and win['atSec'] and win['valid'], 'sektor přešel na Odboj, armáda stojí v něm, stav platný')
    check(win['be'] - win['be1'] == 3, 'útok stál 3 benzín (%s → %s)' % (win['be'], win['be1']))
    check(win['h1'] == win2['h1'] and win['r'] == win2['r'], 'auto vyhodnocení je deterministické: stejné semínko = stejný výsledek a otisk (%s)' % win['h1'])
    other = pg.evaluate(js, [P12, P4, 8, 90])
    check(other['r']['a'] != win['r']['a'] or other['r']['d'] != win['r']['d'], 'jiné semínko = jiné kostky')
    lose = pg.evaluate(js, [P12, P4, 7, 2])
    check(lose['r']['ok'] and not lose['r']['won'] and lose['own1'] == lose['own0'] and lose['valid'], 'slabá armáda (síla 2) prohrála, sektor zůstal: ztráty %d / %d' % (lose['r']['atkLoss'], lose['r']['defLoss']))
    check(not lose['exists'] or lose['aStr'] < 2 or lose['r']['atkLoss'] > 0, 'poražený útočník utrpěl ztráty')
    nb = pg.evaluate("""([P12,LIBUS])=>{const S=window.__strateg;S.newGame(1);return S.resolveAttack(S.armyAt(S.idx(P12),0),S.idx(LIBUS),'auto')}""", [P12, LIBUS])
    check(not nb['ok'], 'útok na vlastní sektor se odmítne: %s' % nb.get('reason'))
    est = pg.evaluate("""([P12,P4])=>{const S=window.__strateg;S.newGame(1);const e=S.estimate(S.armyAt(S.idx(P12),0),S.idx(P4));return e}""", [P12, P4])
    check(est['ratio'] > 0 and math.isfinite(est['ratio']) and est['def'] > 0, 'odhad síly: útok %.1f proti obraně %.1f (poměr %.2f)' % (est['atk'], est['def'], est['ratio']))
    ap = pg.evaluate("""([P12,P4])=>{const S=window.__strateg;const C=S.newGame(1);const a=S.armyAt(S.idx(P12),0);const r=S.applyResult(a,S.idx(P4),{won:true,atkStr:5,defStr:0});
      return {r:r.ok,own:C.owner[S.idx(P4)],at:a.sec===S.idx(P4),valid:S.valid(C)}}""", [P12, P4])
    check(ap['r'] and ap['own'] == 0 and ap['at'] and ap['valid'], 'applyResult (rozhraní pro 6b: výsledek taktické bitvy) dobyje sektor')


# ---------- 6. ai ----------
def t_ai(pg):
    print('6) AI')
    js = """([seed,n])=>{
      const S=window.__strateg;const C=S.newGame(seed);const str=f=>C.armies.filter(a=>a.fac===f).reduce((s,a)=>s+a.str,0);
      const s0=[str(1),str(2)],o0=C.owner.slice(),logs0=C.log.length;let valid=true,fin=true;const seq=[];
      for(let i=0;i<n;i++){const r=S.endTurn();valid=valid&&S.valid(C);seq.push(S.hash());
        fin=fin&&C.armies.every(a=>Number.isFinite(a.str)&&a.str>0)&&C.res.every(r=>Object.values(r).every(v=>Number.isFinite(v)&&v>=0));}
      const ch=C.owner.filter((o,i)=>o!==o0[i]).length;
      return {turn:C.turn,valid,fin,s0,s1:[str(1),str(2)],changed:ch,logs:C.log.length-logs0,hash:S.hash(),seq,own:[0,1,2].map(f=>S.count(f)),res:C.res,end:C.end,
        moved:C.log.filter(l=>/dobyl|nezdařil/.test(l)).length}}"""
    r = pg.evaluate(js, [11, 10])
    check(r['turn'] == 11 and r['valid'] and r['fin'], '10 tahů: stav po každém tahu platný, žádné NaN ani záporné zásoby (sektory %s)' % r['own'])
    check(r['s1'][0] > r['s0'][0] or r['s1'][1] > r['s0'][1], 'AI najímá: síla Syndikátu %d → %d, klanů %d → %d' % (r['s0'][0], r['s1'][0], r['s0'][1], r['s1'][1]))
    check(r['changed'] > 0 or r['moved'] > 0, 'AI bojuje: %d sektorů změnilo vlastníka, %d bojových zpráv v logu' % (r['changed'], r['moved']))
    r2 = pg.evaluate(js, [11, 10])
    check(r2['hash'] == r['hash'] and r2['seq'] == r['seq'], '2× stejné semínko = stejný průběh tahů (otisk %s)' % r['hash'])
    r3 = pg.evaluate(js, [12, 10])
    check(r3['hash'] != r['hash'], 'jiné semínko = jiný průběh')
    print('  info: po 10 tazích sektory (O/S/K) %s, zpráv v logu +%d' % (r['own'], r['logs']))


# ---------- 7. uložení ----------
def t_ulozeni(pg):
    print('7) uložení')
    r = pg.evaluate("""([P12])=>{
      const S=window.__strateg;const C=S.newGame(5);S.hire(0,S.idx(P12));S.endTurn();S.endTurn();S.hire(0,S.idx(P12));
      const h=S.hash(),txt=localStorage.getItem('pp2_camp');
      const live=S.camp;S.setState(null);const back=S.loadSaved();const same=S.hash()===h&&S.camp!==live;
      const raw=JSON.parse(txt);const bad=[];const t=(f)=>{const c=JSON.parse(txt);f(c);bad.push(S.valid(c));};
      t(c=>{c.v=2});t(c=>{c.owner.pop()});t(c=>{c.res[0].cukr=null});t(c=>{c.res[1].voda=-3});t(c=>{c.armies[0].sec=999});t(c=>{c.armies[0].str=NaN});
      t(c=>{c.armies[0].fac=(c.armies[0].fac+1)%3});t(c=>{c.bridgesDown=['neexistuje']});t(c=>{c.rs=-5});t(c=>{c.armies.push(Object.assign({},c.armies[0]))});t(c=>{c.log=[1]});t(c=>{c.end={r:'x',f:0}});
      localStorage.setItem('pp2_camp','{rozbite');const r1=S.readSaved();localStorage.setItem('pp2_camp',JSON.stringify({v:1}));const r2=S.readSaved();
      localStorage.setItem('pp2_camp',txt);
      return {h,back,same,len:txt.length,bad,r1,r2,validRaw:S.valid(raw)}}""", [P12])
    check(r['back'] and r['same'], 'uložit (pp2_camp, %d B) a načíst: stejný otisk stavu %s' % (r['len'], r['h']))
    check(r['validRaw'] and not any(r['bad']), 'poškozená data odmítnutá (%d variant: verze, délka owner, null a záporné zásoby, armáda mimo sektor, NaN, cizí frakce, neznámý most, rs, duplicita, log, konec)' % len(r['bad']))
    check(r['r1'] is None and r['r2'] is None, 'nečitelný JSON a neúplný objekt se nenačtou')


# ---------- 8. bot ----------
BOT = """([seed,n])=>{
  const S=window.__strateg;S.RULES.winLm=n>=30?99:15;const C=S.newGame(seed);const log=[];let bad=null,att=0,hires=0,t0=performance.now();
  for(let t=0;t<n&&!C.end;t++){
    // najmout v sektorech s nejvíc nepřáteli kolem, dokud jsou zásoby
    const mine=S.sectors.map((s,i)=>i).filter(i=>C.owner[i]===0).map(i=>({i,e:S.sectors[i].nb.filter(q=>C.owner[q.i]!==0).length})).sort((a,b)=>b.e-a.e||a.i-b.i);
    for(const m of mine){if(S.hire(0,m.i).ok)hires++;}
    // útok tam, kde je převaha, jinak armáda stojí
    for(const a of C.armies.filter(x=>x.fac===0).slice()){
      if(a.moved||C.armies.indexOf(a)<0)continue;let best=-1,br=0;
      for(const q of S.sectors[a.sec].nb){if(C.owner[q.i]===0)continue;const c=S.canMove(a,q.i);if(!c.ok)continue;const e=S.estimate(a,q.i);if(e.ratio>1.15&&e.ratio>br){br=e.ratio;best=q.i;}}
      if(best>=0){const r=S.resolveAttack(a,best,'auto');att++;if(!r.ok)bad='útok: '+r.reason;}
    }
    S.endTurn();
    if(!S.valid(C)&&!bad)bad='neplatný stav po tahu '+t;
    const fin=C.armies.every(a=>Number.isFinite(a.str)&&a.str>=1)&&C.res.every(r=>Object.values(r).every(v=>Number.isFinite(v)&&v>=0));
    if(!fin&&!bad)bad='NaN nebo záporná hodnota po tahu '+t;
    log.push(S.hash());
  }
  return {turn:C.turn,bad,att,hires,hash:S.hash(),own:[0,1,2].map(f=>S.count(f)),end:C.end,ms:performance.now()-t0,log:log.length,armies:C.armies.length,json:JSON.stringify(C).length,
    sum:C.owner.length===57&&[0,1,2].reduce((s,f)=>s+S.count(f),0)===57}}"""


def t_bot(pg):
    print('8) bot (30 tahů)')
    r = pg.evaluate(BOT, [21, 30])
    check(r['bad'] is None, 'bot odehrál %d tahů (%d útoků, %d najmutí) bez chyb, stav platný po každém tahu%s' % (r['log'], r['att'], r['hires'], '' if r['bad'] is None else ': ' + r['bad']))
    check(r['sum'], 'sektory O/S/K %s po %d tazích, konec: %s' % (r['own'], r['log'], r['end']))
    check(r['att'] > 0, 'bot zaútočil aspoň jednou (%d útoků)' % r['att'])
    r2 = pg.evaluate(BOT, [21, 30])
    pg.evaluate("()=>{window.__strateg.RULES.winLm=15}")
    check(r['turn'] == 31 and not r['end'], 'bot dohrál všech 30 tahů (vítězství vypnuté, tah %d)' % r['turn'])
    check(r2['hash'] == r['hash'], '2× stejné semínko a stejný bot = stejný otisk (%s)' % r['hash'])
    rw = pg.evaluate(BOT, [21, 25])
    check(rw['bad'] is None and (rw['end'] is None or rw['end']['r'] in ('win', 'lose')), 'běh s pravidlem vítězství (Hrad + 15 dominant): konec %s v tahu %d' % (rw['end'], rw['turn']))
    print('  VÝKON 30 tahů + bot: %.0f ms, stav %d B, armád %d' % (r['ms'], r['json'], r['armies']))
    check(r['ms'] < 20000, 'výpočet 30 tahů je rychlý (%.0f ms)' % r['ms'])


# ---------- 9. snímky ----------
def t_snimky(b):
    print('9) Mapa Prahy v režimu Tažení')
    pg = newpage(b, '#mapa')
    wait_js(pg, "window.__w2&&window.__w2.on&&window.__w2.ready&&window.__strateg", 240)
    pg.evaluate("()=>{try{localStorage.removeItem('pp2_camp')}catch(e){}}")

    def idle():
        wait_js(pg, "window.__w2.idle()&&window.__w2.drawn()>0", 300)
        for _ in range(3):
            frames(pg, 3)
            wait_js(pg, "window.__w2.idle()", 300)
    idle()
    pg.evaluate("()=>window.__strateg.load()")
    # výchozí pohled Mapy bez tažení: rozpočet
    pg.evaluate("()=>window.__game.camSet(4450,-6030,34000,0,1.15)")
    idle()
    base = pg.evaluate("()=>({c:window.__w2.stats.glCalls,t:window.__w2.stats.glTris})")
    pg.evaluate("()=>document.getElementById('w2taz').click()")
    wait_js(pg, "window.__strateg.on&&window.__strateg.tex()&&window.__strateg.lines()", 120)
    idle()
    frames(pg, 6)
    on = pg.evaluate("()=>({c:window.__w2.stats.glCalls,t:window.__w2.stats.glTris,k:window.__w2.uniforms().uTzK.value.x,ms:window.__w2.stats.ms,vis:getComputedStyle(document.getElementById('stgbar')).display})")
    check(on['k'] == 1 and on['vis'] != 'none', 'režim Tažení zapnutý: barvy vlastníků v terénu, lišta tahu viditelná')
    check(on['c'] - base['c'] <= 2 and on['t'] - base['t'] < 20000, 'rozpočet: draw cally %d → %d (+%d, hranice = 1 draw call), trojúhelníky %d → %d' % (base['c'], on['c'], on['c'] - base['c'], base['t'], on['t']))
    ms = pg.evaluate("""()=>new Promise(r=>{const t=[];let p=performance.now(),k=0;const f=()=>{const n=performance.now();t.push(n-p);p=n;if(++k<40)requestAnimationFrame(f);else{t.sort((a,b)=>a-b);r({med:t[20],avg:t.reduce((a,b)=>a+b)/t.length})}};requestAnimationFrame(f)})""")
    print('  VÝKON snímek (SwiftShader) medián %.1f ms, CPU snímek %.1f ms' % (ms['med'], on['ms']))
    pg.screenshot(path=os.path.join(OUT, 'mapa_tazeni_cela.png'))
    # klik na plátno vybere sektor: několik sektorů, kde těžiště leží uvnitř polygonu
    res = pg.evaluate("""()=>{const S=window.__strateg,cam=window.__dbg.camera,V=cam.position.constructor,out=[];
      const want=[547107,500054,500119,500178,547034,538060];
      for(const code of want){const i=S.idx(code),s=S.sectors[i];if(S.secOf(s.centroid[0],s.centroid[1])!==i){out.push([code,'mimo']);continue;}
        const h=window.__w2.heightAt(s.centroid[0],s.centroid[1]);const v=new V(s.centroid[0],h,s.centroid[1]).project(cam);
        const x=(v.x*.5+.5)*innerWidth,y=(-v.y*.5+.5)*innerHeight;const c=document.getElementById('c');
        const o={bubbles:true,clientX:x,clientY:y,button:0,pointerId:7,isPrimary:true,pointerType:'mouse'};
        c.dispatchEvent(new PointerEvent('pointerdown',o));c.dispatchEvent(new PointerEvent('pointerup',o));
        out.push([code,S.sel()===i,document.getElementById('stgp').hidden]);}
      return out}""")
    good = [r for r in res if r[1] is True]
    check(len(good) >= 4 and all(r[2] is False for r in good) and not any(r[1] is False for r in res), 'klik na plátno vybere správný sektor (%d z %d bodů): %s' % (len(good), len(res), res))
    check(pg.evaluate("()=>window.__w2b.selected()===null&&document.getElementById('w2info').className==='hide'"), 'klik v Tažení neotevře panel budovy')
    # panel vlastního sektoru
    pg.evaluate("()=>window.__strateg.select(window.__strateg.idx(547107))")
    frames(pg, 3)
    txt = pg.evaluate("()=>document.getElementById('stgp').innerText")
    check('Praha 12' in txt and 'Příjem za tah' in txt and 'RÚIAN' in txt and 'Obrana' in txt and 'Sousedé' in txt and 'Najmout' in txt, 'panel sektoru: jméno, příjem, vysvětlení dat, obrana, sousedé, akce Najmout')
    pg.screenshot(path=os.path.join(OUT, 'panel_sektor.png'))
    before = pg.evaluate("()=>({s:window.__strateg.armyAt(window.__strateg.idx(547107),0).str,c:window.__strateg.camp.res[0].cukr})")
    pg.evaluate("()=>document.getElementById('stgh').click()")
    frames(pg, 3)
    after = pg.evaluate("()=>({s:window.__strateg.armyAt(window.__strateg.idx(547107),0).str,c:window.__strateg.camp.res[0].cukr})")
    check(after['s'] == before['s'] + 8 and after['c'] == before['c'] - 14, 'akce Najmout z panelu: síla %s → %s, cukr %s → %s' % (before['s'], after['s'], before['c'], after['c']))
    # útok z panelu na nepřátelského souseda
    pg.evaluate("()=>window.__strateg.select(window.__strateg.idx(500119))")
    frames(pg, 3)
    atk = pg.evaluate("()=>[...document.querySelectorAll('#stgp .ia button')].map(b=>[b.id,b.textContent,b.disabled])")
    check(any(a[0].startswith('stga') and not a[2] for a in atk) and any(a[0] == 'stgb' and a[2] for a in atk), 'panel nepřítele: Zaútočit z vlastní armády, Hrát bitvu zatím vypnuto: %s' % [a[1] for a in atk])
    pg.screenshot(path=os.path.join(OUT, 'panel_nepritel.png'))
    t0 = pg.evaluate("()=>window.__strateg.camp.turn")
    pg.evaluate("()=>document.getElementById('stgend').click()")
    frames(pg, 4)
    t1 = pg.evaluate("()=>({t:window.__strateg.camp.turn,bar:document.getElementById('stgbar').innerText})")
    check(t1['t'] == t0 + 1 and 'Tah %d' % (t0 + 1) in t1['bar'], 'Konec tahu z lišty: tah %d → %d' % (t0, t1['t']))
    idle()
    for i in range(8):
        pg.evaluate("()=>document.getElementById('stgend').click()")
    frames(pg, 6)
    idle()
    pg.evaluate("()=>window.__strateg.select(-1)")
    pg.evaluate("()=>window.__game.camSet(4450,-6030,34000,0,1.15)")
    idle()
    pg.screenshot(path=os.path.join(OUT, 'mapa_tazeni_tah10.png'))
    if not QUICK:
        pg.evaluate("()=>window.__game.camSet(-500,-1800,9500,0,.95)")
        idle()
        pg.evaluate("()=>window.__strateg.select(window.__strateg.idx(547107))")
        frames(pg, 3)
        pg.screenshot(path=os.path.join(OUT, 'jih_zblizka.png'))
        pg.evaluate("()=>window.__game.camSet(600,-10200,6500,0,.85)")
        idle()
        pg.evaluate("()=>window.__strateg.select(window.__strateg.idx(500054))")
        frames(pg, 3)
        pg.screenshot(path=os.path.join(OUT, 'centrum_zblizka.png'))
    # konec tažení: obrazovka
    pg.evaluate("()=>{const S=window.__strateg;S.camp.end={r:'win',f:0};S.refresh()}")
    frames(pg, 3)
    e = pg.evaluate("()=>({vis:!document.getElementById('stgendw').hidden,txt:document.getElementById('stgendw').innerText})")
    check(e['vis'] and 'Praha je naše' in e['txt'], 'obrazovka konce tažení (vítězství): %s' % e['txt'].replace('\n', ' | '))
    pg.screenshot(path=os.path.join(OUT, 'konec_tazeni.png'))
    # vypnutí režimu vrátí terén bez barev a zruší hranice
    pg.evaluate("()=>{window.__strateg.camp.end=null;window.__strateg.refresh();document.getElementById('w2taz').click()}")
    frames(pg, 4)
    off = pg.evaluate("()=>({on:window.__strateg.on,k:window.__w2.uniforms().uTzK.value.x,lines:window.__strateg.lines(),ui:document.getElementById('stgui').hidden,p:document.getElementById('stgp').hidden})")
    check(not off['on'] and off['k'] == 0 and off['lines'] is None and off['ui'] and off['p'], 'tlačítko Tažení znovu: režim vypnutý, tint a hranice pryč, UI skryté')
    pg.context.close()
    # vstup přes #mapa&tazeni
    pg = newpage(b, '#mapa&tazeni')
    wait_js(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.tex()", 300)
    check(pg.evaluate("()=>window.__w2.on&&window.__strateg.on&&document.getElementById('stgbar').innerText.indexOf('Tah')>=0"), 'vstup přes #mapa&tazeni: Mapa Prahy rovnou v Tažení')
    pg.evaluate("()=>{window.__strateg.select(window.__strateg.idx(547107));}")
    wait_js(pg, "window.__w2.idle()", 300)
    frames(pg, 3)
    pg.screenshot(path=os.path.join(OUT, 'vstup_hash.png'))
    pg.context.close()


def main():
    for f in ('sectors', 'links', 'landmarks_zones'):
        if not os.path.exists(os.path.join(DATA, f + '.json')):
            print('chybí beta2/data/strategy/%s.json (vyrob pipeline)' % f)
            sys.exit(1)
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            if any(want(n) for n in ('data', 'start', 'prijem', 'pohyb', 'boj', 'ai', 'ulozeni', 'bot')):
                pg = logic_page(b)
                for n, f in (('data', t_data), ('start', t_start), ('prijem', t_prijem), ('pohyb', t_pohyb), ('boj', t_boj), ('ai', t_ai), ('ulozeni', t_ulozeni), ('bot', t_bot)):
                    if want(n):
                        f(pg)
                pg.context.close()
            if want('snimky'):
                t_snimky(b)
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby v konzoli:', errs[:6])
    check(not errs, 'v konzoli žádná chyba')
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
