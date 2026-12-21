"""Beta2: strategické tažení na Mapě Prahy, část 6a (beta2/js/42-strateg.js, data beta2/data/strategy/). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_strateg.py [--only data,start,...] [--quick]

Sekce (--only čárkami): data, start, prijem, pohyb, boj, ai, ulozeni, bot, logistika, mosty, bonusy, bal, free, bitva, menu, snimky.
  data     57 sektorů, sousedé symetričtí, silnice a mosty (via_bridges, bridges.sectors) konzistentní (Python) a totéž ve hře (STRG.sectors, sousedé);
  start    rozdělení start.campaign (odboj = Praha 12, Libuš, Kunratice, Šeberov), po jedné armádě v sektoru, platný stav, volný režim ze semínka;
  prijem   příjem za tah = součet score držených sektorů podle vzorce (nezávisle v Pythonu), po konci tahu zásoby = před − údržba + příjem;
  pohyb    soused ano, nesoused ne, přes řeku bez mostu ne, s drženým mostem ano, se zničeným ne, armáda se hýbe jednou za tah, slévání;
  boj      auto vyhodnocení deterministické (stejné semínko = stejný výsledek i otisk stavu), výhra a prohra, ztráty obou stran, cena útoku, režim 'battle' stav nemění;
  ai       po 10 tazích AI něco udělala (síla vzrostla, armády se hýbaly), stav validní, žádné NaN, 2× stejný průběh = stejný otisk;
  ulozeni  uložení a načtení (pp2_camp) se shodným otiskem, poškozená data odmítnuta;
  bot      bot odehraje 30 tahů (najímá a útočí) bez chyb, stav konzistentní po každém tahu;
  logistika metro (držení stanic na obou koncích, přerušení tratí, 1 přesun za tah, +1 s Hlavním nádražím), tramvaj (+1 pohyb po trati, zásobování), letecký přesun z Točné;
  mosty    vyhození mostu (8 benzínu, akce armády, trvalé uložení, památka ne), blokace přechodu, AI vyhodí most při silné nevýhodě u řeky;
  bonusy   bonus.code dominant → efekty (cukr, nábor, obnova, dohled, metro, letecky, přechod u Karlova mostu), vypadnutí frakce bez sektorů;
  bal      vyvážení: pasivní hráč drží do 10. tahu aspoň 2 sektory, jednoduchý agresivní bot vyhraje za ~25–45 tahů, chytřejší bot do 60 tahů aspoň 4 z 5 semínek;
  bitva    Hrát bitvu z panelu: pending (uložení, validace, blokace tahu), výsek u sektoru a síly z atkStr/defStr, návrat výsledku (výhra i prohra) přes „Zpět do tažení", přerušení + Vyhodnotit automaticky, stateHash normální bitvy beze změny;
  free     volný režim (start.free): 5 semínek dává platný stav a výchozí sektor hráče;
  menu     karta „Bitva o Prahu“ v Kampani (Začít / Pokračovat / Nové), spuštění Mapy v režimu Tažení;
  snimky   Mapa Prahy v režimu Tažení: barvy sektorů (tint v terénu), hranice, značky, výběr klikem na plátno, panel, lišta, akce, konec tažení,
           rozpočet (draw cally +≤ 2 proti Mapě bez tažení, čas snímku), snímky do tests/out/strateg/.
"""
import os, sys, json, time, math
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += "get STGB(){return STGB},get WOX(){return WOX},get WOZ(){return WOZ},camSet:camSet,get cam(){return cam},setPost:setPost,get postOn(){return postOn},"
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
      C.au=[9,9,9];S.setBridge('prazsky_okruh',true);out.riverOwnDown=S.canMove(a2,zi);S.setBridge('prazsky_okruh',false);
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
      const old=JSON.parse(txt);delete old.mu;delete old.au;delete old.out;localStorage.setItem('pp2_camp',JSON.stringify(old));const mig=S.readSaved()!==null;
      localStorage.setItem('pp2_camp','{rozbite');const r1=S.readSaved();localStorage.setItem('pp2_camp',JSON.stringify({v:1}));const r2=S.readSaved();
      localStorage.setItem('pp2_camp',txt);
      return {h,back,same,len:txt.length,bad,r1,r2,mig,validRaw:S.valid(raw)}}""", [P12])
    check(r['back'] and r['same'], 'uložit (pp2_camp, %d B) a načíst: stejný otisk stavu %s' % (r['len'], r['h']))
    check(r['validRaw'] and not any(r['bad']), 'poškozená data odmítnutá (%d variant: verze, délka owner, null a záporné zásoby, armáda mimo sektor, NaN, cizí frakce, neznámý most, rs, duplicita, log, konec)' % len(r['bad']))
    check(r['r1'] is None and r['r2'] is None, 'nečitelný JSON a neúplný objekt se nenačtou')
    check(r['mig'], 'uložený stav z 6a (bez mu/au/out) se doplní a načte')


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


# ---------- 9. logistika ----------
def t_logistika(pg):
    print('9) logistika (metro, tramvaj, letecky)')
    P2, P3, P5, P8, P11, P1_, P4_ = 500089, 500097, 500143, 500208, 547034, 500054, 500119
    r = pg.evaluate("""([P1,P2,P4,P5,P8,P11])=>{
      const S=window.__strateg,I=c=>S.idx(c);const out={};
      const own=(...cs)=>{const C=S.newGame(1);for(const c of cs){C.owner[I(c)]=0;const a=S.armyAt(I(c));a.fac=0;}return C;};
      let C=own(P4,P2,P1,P8,P5);
      const a4=S.armyAt(I(P4),0);const c1=S.canMove(a4,I(P1));out.m1={ok:c1.ok,reason:c1.reason,mode:c1.mode,txt:c1.metro&&c1.metro.text,cap:c1.metro&&c1.metro.cap,stops:c1.metro&&c1.metro.stops};
      out.adj=S.sectors[I(P4)].nb.some(n=>n.i===I(P1));
      const mv=S.move(a4,I(P1));out.mv={ok:mv.ok,mode:mv.mode,route:mv.route,sec:S.armyAt(I(P1),0)!==null,mu:C.mu[0],valid:S.valid(C)};
      const a5=S.armyAt(I(P5),0);out.second=S.move(a5,I(P8));out.mu2=C.mu[0];
      S.endTurn();out.muReset=C.mu.join(',');
      // neobsazený prostřední sektor přeruší trať (Praha 4 → Praha 8 vede přes Praha 2 a Praha 1)
      C=own(P4,P2,P8);out.cut=S.canMove(S.armyAt(I(P4),0),I(P8));
      C=own(P4,P2,P1,P8);out.full=S.canMove(S.armyAt(I(P4),0),I(P8));
      // nepřítel na cíli: metro jen do vlastního sektoru
      C=own(P4);out.enemy=S.canMove(S.armyAt(I(P4),0),I(P1));
      // Nuselský most: Praha 11 → Praha 2 jede linkou C přes úsek Vyšehrad–Pražského povstání
      C=own(P11,P4,P2);out.c0=S.canMove(S.armyAt(I(P11),0),I(P2));
      S.setBridge('nuselsky_most',true);out.cDown=S.canMove(S.armyAt(I(P11),0),I(P2));out.cNear=S.canMove(S.armyAt(I(P11),0),I(P4));S.setBridge('nuselsky_most',false);
      // kapacita: příliš silná armáda
      C=own(P4,P2,P1);const mc=S.RULES.metroCap;S.RULES.metroCap=10;const big=S.armyAt(I(P4),0);big.str=big.max=70;const cc=S.canMove(big,I(P1));out.cap={ok:cc.ok,reason:cc.reason};big.str=big.max=30;out.cap2=S.canMove(big,I(P1)).ok;S.RULES.metroCap=mc;
      // Hlavní nádraží (Praha 2) = 2. přesun metrem za tah
      C=own(P4,P1,P2,P8,P5);out.lim=S.metroLimit(0);const C0=S.newGame(1);out.lim0=S.metroLimit(0);
      return out}""", [P1_, P2, P4_, P5, P8, P11])
    check(r['m1']['ok'] and r['m1']['mode'] == 'metro' and not r['adj'] and r['m1']['txt'].startswith('metrem: C ') and 'Vyšehrad' in r['m1']['txt'], 'metro mezi nesousedy (Praha 4 → Praha 1) při držení obou konců: %s (kapacita %s, %s zast.)' % (r['m1']['txt'] or r['m1'].get('reason') or r['m1'].get('reason'), r['m1']['cap'], r['m1']['stops']))
    check(r['mv']['ok'] and r['mv']['mode'] == 'metro' and r['mv']['mu'] == 1 and r['mv']['valid'] and 'metrem' in r['mv']['route'], 'přesun metrem proběhl, počítadlo metra za tah = 1, stav platný')
    check(r['second']['ok'] and r['mu2'] == 2, 'Hlavní nádraží: druhý přesun metrem v tahu projde (použito %s)' % r['mu2'])
    check(r['muReset'] == '0,0,0', 'konec tahu vynuluje počítadla metra')
    check(not r['cut']['ok'] and r['full']['ok'] and r['full']['mode'] == 'metro', 'trať přerušená nedrženým sektorem (Praha 1) nejede, s ním ano: %s' % r['full'].get('metro', {}).get('text'))
    check(not r['enemy']['ok'], 'metro nevede do nepřátelského sektoru (nesousedí): %s' % r['enemy'].get('reason'))
    check(r['c0']['ok'] and r['c0']['mode'] == 'metro' and not r['cDown']['ok'] and r['cNear']['ok'], 'Nuselský most zničený = linka C přerušená (Praha 11 → Praha 2 ne, do Prahy 4 ano)')
    check(not r['cap']['ok'] and 'kapacita' in (r['cap'].get('reason') or '') and r['cap2'], 'kapacita linky omezuje sílu přesunu (70 ne, 30 ano při metroCap 10): %s' % r['cap'].get('reason'))
    check(r['lim0'] == 1, 'bez Hlavního nádraží 1 přesun metrem za tah (limit %s)' % r['lim0'])
    # Hlavní nádraží: +1 metro
    r2 = pg.evaluate("""([P2,P4,P5,P1,P8])=>{const S=window.__strateg,I=c=>S.idx(c);const C=S.newGame(1);for(const c of [P2,P4,P5,P1,P8]){C.owner[I(c)]=0;S.armyAt(I(c)).fac=0;}
      const lim=S.metroLimit(0);const a=S.armyAt(I(P4),0),b=S.armyAt(I(P5),0);const m1=S.move(a,I(P1)),m2=S.move(b,I(P8));return {lim,m1:m1.ok,m2:m2.ok&&m2.mode,mu:C.mu[0]}}""", [P2, P4_, P5, P1_, P8])
    check(r2['lim'] == 2 and r2['m1'] and r2['m2'], 'Hlavní nádraží (Praha 2) dává 2 přesuny metrem za tah (limit %s, použito %s)' % (r2['lim'], r2['mu']))
    # tramvaj
    t = pg.evaluate("""()=>{const S=window.__strateg,I=c=>S.idx(c);const out={};
      let trip=null;const SEC=S.sectors;
      for(let a=0;a<SEC.length&&!trip;a++)for(const t1 of SEC[a].tram)for(const t2 of SEC[t1.i].tram){const b=t1.i,c=t2.i;if(c===a||SEC[a].nb.every(n=>n.i!==b)||SEC[b].nb.every(n=>n.i!==c))continue;
        if(SEC[a].nb.some(n=>n.i===c))continue;
        const C=S.newGame(1);[a,b,c].forEach(x=>{C.owner[x]=0;});C.armies=C.armies.filter(q=>q.sec!==b&&q.sec!==c);
        C.armies.forEach(q=>{if(q.sec===a)q.fac=0;});
        const army=S.armyAt(a,0);if(!army)continue;
        if(S.edgeInfo(0,a,b).ok&&S.edgeInfo(0,b,c).ok&&S.edgeInfo(0,a,b).tram){trip=[a,b,c];break;}}
      if(!trip)return {none:true};
      const [a,b,c]=trip;const army=S.armyAt(a,0);
      const m1=S.move(army,b);out.m1={ok:m1.ok,mode:m1.mode,moved:army.moved,tr:army.tr,at:army.sec===b};
      // po tramvaji jen další tramvajová trať do vlastního sektoru
      const m2=S.canMove(army,c);out.m2={ok:m2.ok,mode:m2.mode};
      const m3=S.move(army,c);out.m3={ok:m3.ok,moved:army.moved,at:army.sec===c,valid:S.valid(S.camp)};
      out.again=S.canMove(army,b).ok;
      out.names=trip.map(i=>SEC[i].name);
      // netramvajový následný pohyb po prvním tramvajovém přesunu se zamítne
      const C2=S.newGame(1);[a,b,c].forEach(x=>{C2.owner[x]=0;});C2.armies=C2.armies.filter(q=>q.sec!==b&&q.sec!==c);C2.armies.forEach(q=>{if(q.sec===a)q.fac=0;});
      const ar2=S.armyAt(a,0);S.move(ar2,b);let nt=null;for(const n of SEC[b].nb){if(n.i!==a&&n.i!==c&&!S.tramEdge(b,n.i)){nt=n.i;break;}}
      out.nonTram=nt===null?null:S.canMove(ar2,nt);
      // tramvajové zásobování: armáda ve vlastním sektoru s tramvají k vlastnímu sektoru obnoví o 1 víc
      const C3=S.newGame(1);C3.owner[a]=0;C3.owner[b]=0;const g=S.armyAt(a);g.fac=0;g.max=60;g.str=20;const lecba=SEC[a].score.lecba;S.heal(0);out.heal=g.str-20;out.healExp=((lecba+1)>>1)+1+S.lmFx(0).heal;
      return out}""")
    check(not t.get('none'), 'našla se trojice sektorů s tramvajovou tratí a silnicí: %s' % t.get('names'))
    if not t.get('none'):
        check(t['m1']['ok'] and t['m1']['mode'] == 'tram' and not t['m1']['moved'] and t['m1']['tr'] and t['m1']['at'], 'tramvaj: první přesun po trati nechá armádě +1 pohyb')
        check(t['m2']['ok'] and t['m3']['ok'] and t['m3']['moved'] and t['m3']['at'] and t['m3']['valid'] and not t['again'], 'tramvaj: druhý přesun přes 2 vlastní sektory v jednom tahu, pak armáda stojí')
        check(t['nonTram'] is None or (not t['nonTram']['ok'] and 'tramvaj' in t['nonTram']['reason']), 'po tramvajovém přesunu nejde pokračovat mimo tramvajovou trať')
        check(t['heal'] == t['healExp'], 'tramvajové zásobování: obnova síly %s = %s (léčba + 1 za tramvaj + bonus dominant)' % (t['heal'], t['healExp']))
    a = pg.evaluate("""([P12,P11,Z])=>{const S=window.__strateg,I=c=>S.idx(c);const C=S.newGame(1);C.owner[I(P11)]=0;S.armyAt(I(P11)).fac=0;
      const a=S.armyAt(I(P12),0);const c1=S.canMove(a,I(P11));const lim=S.airLimit(0);const m=S.move(a,I(P11));
      const a2=S.armyAt(I(P11),0);const far=S.canMove(S.armyAt(I(P12),0)||a2,I(Z));return {c1:{ok:c1.ok,mode:c1.mode,km:c1.km},lim,m:{ok:m.ok,au:C.au[0]},route:m.route}}""", [P12, P11, 500054])
    check(a['c1']['ok'] and a['c1']['mode'] == 'air' and a['lim'] == 1 and a['m']['ok'] and a['m']['au'] == 1, 'letiště Točná (Praha 12): letecký přesun do vlastní Prahy 11 (%s km), 1× za tah' % a['c1']['km'])


# ---------- 10. mosty ----------
def t_mosty(pg):
    print('10) ničení mostů')
    r = pg.evaluate("""([P12,P4,Z,P1])=>{const S=window.__strateg,I=c=>S.idx(c);const out={};
      let C=S.newGame(1);out.lowFuel=S.canBlow(0,I(P12),'prazsky_okruh');
      C.res[0].benzin=20;out.ok=S.canBlow(0,I(P12),'prazsky_okruh');out.list=S.bridgesAt(I(P12));
      const be=C.res[0].benzin;const b=S.blowBridge(0,I(P12),'prazsky_okruh');
      out.blow={ok:b.ok,fuel:be-C.res[0].benzin,down:C.bridgesDown.slice(),moved:S.armyAt(I(P12),0).moved,valid:S.valid(C),log:C.log[C.log.length-1]};
      out.again=S.canBlow(0,I(P12),'prazsky_okruh');
      out.noOwn=S.canBlow(0,I(P4),'barrandovsky_most');
      out.wrong=S.canBlow(0,I(P12),'cechuv_most');
      const h0=S.hash();S.endTurn();out.persist=C.bridgesDown.indexOf('prazsky_okruh')>=0;
      S.setState(null);const lo=S.loadSaved();out.saved=lo&&S.camp.bridgesDown.indexOf('prazsky_okruh')>=0;
      // zničený most blokuje přechod, i když sektor držím
      C=S.newGame(1);C.res[0].benzin=20;C.owner[I(Z)]=0;S.armyAt(I(Z)).fac=0;S.blowBridge(0,I(P12),'prazsky_okruh');
      const a=S.armyAt(I(Z),0);C.au=[9,9,9];out.cross=S.canMove(a,I(P12));
      // památka
      C=S.newGame(1);C.res[0].benzin=50;C.owner[I(P1)]=0;S.armyAt(I(P1)).fac=0;out.heritage=S.canBlow(0,I(P1),'karluv_most');out.manes=S.canBlow(0,I(P1),'manesuv_most').ok;
      // bez armády v sektoru
      C=S.newGame(1);C.res[0].benzin=50;C.armies=C.armies.filter(q=>q.sec!==I(P12));out.noArmy=S.canBlow(0,I(P12),'prazsky_okruh');
      return out}""", [P12, P4, ZBR, P1])
    check(not r['lowFuel']['ok'] and 'benzín' in r['lowFuel']['reason'], 'bez benzínu (8) most nelze vyhodit: %s' % r['lowFuel']['reason'])
    check(r['ok']['ok'] and 'prazsky_okruh' in r['list'], 'z Prahy 12 jde vyhodit Pražský okruh (mosty sektoru: %s)' % r['list'])
    b = r['blow']
    check(b['ok'] and b['fuel'] == 8 and b['down'] == ['prazsky_okruh'] and b['moved'] and b['valid'] and 'vyhodil most' in b['log'], 'vyhození: -8 benzínu, akce armády spotřebována, most v bridgesDown, zápis do logu: %s' % b['log'])
    check(not r['again']['ok'] and not r['noOwn']['ok'] and not r['wrong']['ok'] and not r['noArmy']['ok'], 'zničený/cizí/nepříslušný most a sektor bez armády se vyhodit nedá')
    check(r['persist'] and r['saved'], 'bridgesDown přežije konec tahu i uložení a načtení')
    check(not r['cross']['ok'] and 'most' in r['cross']['reason'], 'přes zničený most se neprojde: %s' % r['cross'].get('reason'))
    check(not r['heritage']['ok'] and 'Památku' in r['heritage']['reason'] and r['manes'], 'Karlův most (památka) se nevyhazuje, Mánesův ano')
    ai = pg.evaluate("""([P12,Z])=>{const S=window.__strateg,I=c=>S.idx(c);const C=S.newGame(1);
      C.owner[I(P12)]=1;S.armyAt(I(P12)).fac=1;S.armyAt(I(P12)).str=S.armyAt(I(P12)).max=4;
      const e=S.armyAt(I(Z));C.owner[I(Z)]=2;e.fac=2;e.str=e.max=70;C.res[1].benzin=30;
      const used=S.aiBridge(1);return {used,down:C.bridgesDown.slice(),valid:S.valid(C),fuel:C.res[1].benzin}}""", [P12, ZBR])
    check(ai['used'] == 1 and 'prazsky_okruh' in ai['down'] and ai['valid'] and ai['fuel'] == 22, 'AI vyhodí most, když je obránce u řeky v silné nevýhodě (benzín 30 → %s)' % ai['fuel'])
    ai2 = pg.evaluate("""([P12,Z])=>{const S=window.__strateg,I=c=>S.idx(c);const C=S.newGame(1);
      C.owner[I(P12)]=1;S.armyAt(I(P12)).fac=1;S.armyAt(I(P12)).str=S.armyAt(I(P12)).max=60;
      C.owner[I(Z)]=2;S.armyAt(I(Z)).fac=2;C.res[1].benzin=30;return {used:S.aiBridge(1),down:C.bridgesDown.length}}""", [P12, ZBR])
    check(ai2['used'] == 0 and ai2['down'] == 0, 'silný obránce most nevyhazuje')
    ai3 = pg.evaluate("([P12,Z])=>{const S=window.__strateg,I=c=>S.idx(c);const C=S.newGame(1);C.owner[I(P12)]=1;const a=S.armyAt(I(P12));a.fac=1;a.str=a.max=4;const e=S.armyAt(I(Z));C.owner[I(Z)]=2;e.fac=2;e.str=e.max=70;C.res[1].benzin=8;return {used:S.aiBridge(1),need:S.upkeep(1).benzin,down:C.bridgesDown.length}}", [P12, ZBR])
    check(ai3['need'] > 0 and ai3['used'] == 0 and ai3['down'] == 0, 'AI nevyhodí most, když by jí nezbyl benzín na údržbu (údržba %s)' % ai3['need'])


# ---------- 11. bonusy dominant a vypadnutí frakce ----------
def t_bonusy(pg):
    print('11) bonusy dominant')
    LMS = {}
    for l in LMK['landmarks']:
        LMS.setdefault(l['sector'], []).append(l)
    def fx(secs):
        r = dict(cukr=0, nabor=0)
        for c in secs:
            for l in LMS.get(c, []):
                r['cukr'] += l['prestige'] // 2
                code, st = l['bonus']['code'], l['bonus']['strength']
                if code == 'sugar_center': r['cukr'] += 2 * st
                elif code == 'legitimacy': r['cukr'] += 6
                elif code == 'morale': r['cukr'] += 1
                elif code == 'artillery': r['nabor'] += 3
                elif code == 'research_recruit': r['nabor'] += 2
        return r
    for extra, name in (([P1], 'Praha 1 (Hrad, Staroměstské, Muzeum, Obecní dům, divadla)'), ([500097], 'Praha 3 (Vítkov, Žižkovský vysílač)')):
        r = pg.evaluate("""([ex,P12])=>{const S=window.__strateg,I=c=>S.idx(c);const C=S.newGame(1);const b=S.income(0);ex.forEach(c=>{C.owner[I(c)]=0;S.armyAt(I(c)).fac=0;});const a=S.income(0);
          let sec={cukr:0,nabor:0};ex.forEach(c=>{const q=S.secIncome(I(c));sec.cukr+=q.cukr;sec.nabor+=q.nabor});return {b,a,sec}}""", [extra, P12])
        e = fx(extra)
        check(r['a']['cukr'] - r['b']['cukr'] == r['sec']['cukr'] + e['cukr'] and r['a']['nabor'] - r['b']['nabor'] == r['sec']['nabor'] + e['nabor'],
              '%s: příjem + %d cukru a + %d nábor z bonusů (nezávisle z dat): %s → %s' % (name, e['cukr'], e['nabor'], r['b'], r['a']))
    v = pg.evaluate("""([P1,P3])=>{const S=window.__strateg,I=c=>S.idx(c);const out={};let C=S.newGame(1);const far=S.sectors.findIndex(s=>s.name==='Praha-Běchovice');const nei=S.sectors[I(%d)].nb[0].i;
      out.far0=S.visible(far);out.nei=S.visible(nei);out.own=S.visible(I(%d));
      C.owner[I(P3)]=0;S.armyAt(I(P3)).fac=0;S.setState(C);out.radar=S.visible(far);out.fx=S.lmFx(0).radar;
      C=S.newGame(1);C.owner[I(P1)]=0;S.armyAt(I(P1)).fac=0;S.setState(C);const h2=S.sectors[I(P1)].nb[0].i;const h3=S.sectors[h2].nb[0].i;out.spot=S.visible(h3);out.spotFx=S.lmFx(0).spot.length;
      out.legit=S.lmFx(0).heal;
      return out}""" % (P12, P12), [P1, 500097])
    check(not v['far0'] and v['nei'] and v['own'], 'dohled: vlastní sektor a sousedé vidět, vzdálený (Běchovice) ne („?“)')
    check(v['fx'] and v['radar'], 'Žižkovský vysílač (radar) v držení: vidět síly všude')
    check(v['spot'] and v['spotFx'] >= 1 and v['legit'] == 1, 'Petřín/vyhlídky: dohled do 2 kroků od dominanty; Hrad: +1 obnova všem armádám')
    q = pg.evaluate("""()=>{const S=window.__strateg,I=c=>S.idx(c);const out={};
      let C=S.newGame(1);[500054,500186].forEach(c=>{C.owner[I(c)]=0;S.armyAt(I(c)).fac=0;});
      S.setBridge('cechuv_most',true);S.setBridge('stefanikuv_most',true);
      const e=S.edgeInfo(0,I(500054),I(500186));out.ped={ok:e.ok,via:e.via};
      C=S.newGame(1);C.owner[I(500186)]=0;S.armyAt(I(500186)).fac=0;S.setBridge('cechuv_most',true);S.setBridge('stefanikuv_most',true);
      out.nop=S.edgeInfo(0,I(500186),I(500054)).ok;
      // vypadnutí frakce
      C=S.newGame(1);let keep=-1;for(let i=0;i<C.owner.length;i++){if(C.owner[i]===2){if(keep<0)keep=i;else{C.owner[i]=1;const a=S.armyAt(i);if(a)a.fac=1;}}}
      const k=S.armyAt(keep,2);S.setState(C);
      const nb=S.sectors[keep].nb.map(n=>n.i);let att=-1;for(const j of nb){if(C.owner[j]===1&&S.armyAt(j,1)){att=j;break;}}
      const ar=S.armyAt(att,1);ar.str=ar.max=90;C.res[1].benzin=20;
      out.cnt0=S.count(2);const r=S.applyResult(ar,keep,{won:true,atkStr:50,defStr:0});
      out.out=C.out.slice();out.log=C.log.filter(l=>l.indexOf('vypadla')>=0);out.cnt=S.count(2);out.valid=S.valid(C);
      const r2=C.res[2].cukr;const t=S.endTurn();out.after={ok:t.ok,valid:S.valid(C),res2:C.res[2].cukr===r2,turn:C.turn};
      return out}""")
    check(q['ped']['ok'] and q['ped']['via'] == 'karluv_most' and not q['nop'], 'Karlův most (bridge_ped): držitel Prahy 1 přejde Vltavu do Prahy 7 i při zničených mostech; bez něj ne')
    check(q['cnt0'] == 1 and q['cnt'] == 0 and q['out'] == [2] and q['log'] and q['valid'], 'frakce bez sektorů vypadne z tažení a dostane zápis do logu: %s' % (q['log'][:1],))
    check(q['after']['ok'] and q['after']['valid'] and q['after']['res2'] and q['after']['turn'] == 2, 'vypadlá frakce už v tahu nehraje (zásoby beze změny, stav platný)')
    t = pg.evaluate("()=>window.__strateg.bonText({bonus:{code:'sugar_center',strength:3}})")
    check('6 cukru' in t, 'text bonusu: %s' % t)


# ---------- 12. vyvážení ----------
BAL = """([mode,seeds])=>{
  const S=window.__strateg;S.RULES.winLm=15;const res=[];
  const simple=(seed,n)=>{const C=S.newGame(seed);
    for(let t=0;t<n&&!C.end;t++){
      const mine=S.sectors.map((s,i)=>i).filter(i=>C.owner[i]===0).map(i=>({i,e:S.sectors[i].nb.filter(q=>C.owner[q.i]!==0).length})).sort((a,b)=>b.e-a.e||a.i-b.i);
      for(const m of mine)S.hire(0,m.i);
      for(const a of C.armies.filter(x=>x.fac===0).slice()){
        if(a.moved||C.armies.indexOf(a)<0)continue;let best=-1,br=0;
        for(const q of S.sectors[a.sec].nb){if(C.owner[q.i]===0)continue;const c=S.canMove(a,q.i);if(!c.ok)continue;const e=S.estimate(a,q.i);if(e.ratio>1.15&&e.ratio>br){br=e.ratio;best=q.i;}}
        if(best>=0)S.resolveAttack(a,best,'auto');}
      S.endTurn();}
    return C;};
  const smart=(seed,n)=>{const C=S.newGame(seed);const SEC=S.sectors;
    const threat=i=>{let t=0;for(const q of SEC[i].nb){if(C.owner[q.i]!==0){const e=S.armyAt(q.i,C.owner[q.i]);t+=10+(e?e.str:0);}}return t;};
    for(let t=0;t<n&&!C.end;t++){
      const mine=SEC.map((s,i)=>i).filter(i=>C.owner[i]===0).map(i=>({i,t:threat(i)})).filter(m=>m.t>0).sort((a,b)=>b.t-a.t||a.i-b.i);
      for(const m of mine)S.hire(0,m.i);
      const arms=C.armies.filter(x=>x.fac===0).sort((a,b)=>b.str-a.str||a.id-b.id);
      for(const a of arms){
        if(a.moved||C.armies.indexOf(a)<0)continue;let best=-1,br=0;
        for(const q of SEC[a.sec].nb){if(C.owner[q.i]===0)continue;const c=S.canMove(a,q.i);if(!c.ok)continue;const e=S.estimate(a,q.i);const sc=e.ratio*(1+.15*SEC[q.i].lm.length);if(e.ratio>=1.25&&sc>br){br=sc;best=q.i;}}
        if(best>=0)S.resolveAttack(a,best,'auto');}
      for(let i=0;i<SEC.length;i++){if(C.owner[i]!==0)continue;const a=S.armyAt(i,0);if(!a||a.moved)continue;
        for(const q of SEC[i].nb){if(!q.r||!q.r.river||C.owner[q.i]===0)continue;const e=S.armyAt(q.i,C.owner[q.i]);if(!e||e.str<=1.3*S.defOf(i).eff)continue;
          const list=(q.r.via_bridges||[]).concat(q.r.via_other||[]);let done=false;for(const id of list){if(S.canBlow(0,i,id).ok&&C.res[0].benzin>=14){S.blowBridge(0,i,id);done=true;break;}}if(done)break;}}
      const dist=new Array(SEC.length).fill(-1),q=[];
      for(let i=0;i<SEC.length;i++)if(C.owner[i]===0&&SEC[i].nb.some(n=>C.owner[n.i]!==0)){dist[i]=0;q.push(i);}
      for(let k=0;k<q.length;k++){const u=q[k];for(const n of SEC[u].nb)if(dist[n.i]<0&&C.owner[n.i]===0){dist[n.i]=dist[u]+1;q.push(n.i);}}
      for(const a of C.armies.filter(x=>x.fac===0&&!x.moved).slice()){if(C.armies.indexOf(a)<0||dist[a.sec]<=0)continue;
        for(const n of SEC[a.sec].nb){if(dist[n.i]===dist[a.sec]-1&&C.owner[n.i]===0&&S.move(a,n.i).ok)break;}}
      S.endTurn();}
    return C;};
  for(const seed of seeds){
    let C;
    if(mode==='passive'){C=S.newGame(seed);for(let t=0;t<10;t++)S.endTurn();res.push({own:S.count(0),valid:S.valid(C),end:C.end&&C.end.r});}
    else{C=mode==='simple'?simple(seed,90):smart(seed,90);res.push({win:!!(C.end&&C.end.r==='win'),turn:C.turn,own:S.count(0),valid:S.valid(C)});}
  }
  return res}"""


def t_bal(pg):
    print('12) vyvážení (RULES)')
    seeds = [1, 2, 3, 4, 5]
    p = pg.evaluate(BAL, ['passive', seeds])
    check(all(x['own'] >= 2 and x['valid'] for x in p), 'pasivní hráč drží po 10 tazích aspoň 2 sektory: %s' % [x['own'] for x in p])
    si = pg.evaluate(BAL, ['simple', seeds])
    ts = sorted(x['turn'] for x in si)
    check(all(x['win'] and x['valid'] for x in si) and 25 <= ts[2] <= 45 and ts[0] >= 18 and ts[-1] <= 60, 'jednoduchý agresivní bot vyhraje (všech 5 semínek), medián %d tahů (25–45), rozsah %d–%d: %s' % (ts[2], ts[0], ts[-1], ts))
    sm = pg.evaluate(BAL, ['smart', seeds])
    good = [x for x in sm if x['win'] and x['turn'] <= 60]
    check(len(good) >= 4 and all(x['valid'] for x in sm), 'chytřejší bot (hranice, odhad ≥1,25, ochrana Vltavy, posily) vyhraje do 60 tahů v %d z 5 semínek: %s' % (len(good), [x['turn'] for x in sm]))
    r2 = pg.evaluate(BAL, ['smart', seeds])
    check(r2 == sm, 'vyvážení je deterministické (opakovaný běh = stejné výsledky)')


# ---------- 13. volný režim ----------
def t_free(pg):
    print('13) volný režim (API)')
    r = pg.evaluate("""()=>{const S=window.__strateg;const out=[];
      for(let k=1;k<=5;k++){const C=S.newGame(100+k,{free:k});const C2=S.newGame(100+k,{free:k});
        out.push({k,valid:S.valid(C),mode:C.mode,start:C.startSec,own:C.owner[C.startSec],same:C.startSec===C2.startSec,cnt:[0,1,2].map(f=>S.count(f)),str:S.armyAt(C.startSec,0).str,
          base:6+(S.sectors[C.startSec].score.nabor>>1)+4,ok:C.owner.length===57});}
      return out}""")
    fr = SEC['start']['free']
    for x in r:
        v = fr[str(x['k'])]['value']
        check(x['valid'] and x['mode'] == 'free' and x['own'] == 0 and x['same'] and all(c > 0 for c in x['cnt']) and x['str'] == x['base'] and (max(v) - min(v)) / max(v) < 0.05,
              'free %d: stav platný, výchozí sektor hráče %s (Odboj, stejný při stejném semínku), sektory %s, hodnoty frakcí %s' % (x['k'], x['start'], x['cnt'], v))
    check(len({x['start'] for x in r}) >= 3, 'výchozí sektory se mezi semínky liší (%s)' % sorted({x['start'] for x in r}))
    f2 = pg.evaluate("""()=>{const S=window.__strateg;const C=S.newGame(7,{free:3});const h=S.hash();S.endTurn();S.endTurn();const ok=S.valid(S.camp);S.loadSaved();return {ok,mode:S.camp.mode,startKept:S.camp.startSec!==undefined}}""")
    check(pg.evaluate("()=>window.__strateg.newGame(3).log.indexOf('Syndikát a klany se první tahy opevňují.')>=0"), 'tah 1: hráči se v logu řekne, že AI se první tahy opevňuje')
    check(f2['ok'] and f2['mode'] == 'free' and f2['startKept'], 'volný režim jde hrát (tahy) a uložit včetně výchozího sektoru')


# ---------- 14. menu ----------
def t_menu(b):
    print('14) menu Kampaň: Bitva o Prahu')
    pg = newpage(b)
    wait_js(pg, "window.__strateg&&document.getElementById('mnav')", 180)
    pg.evaluate("()=>{try{localStorage.removeItem('pp2_camp')}catch(e){}}")
    pg.evaluate("()=>document.querySelector('#mnav [data-tab=camp]').click()")
    frames(pg, 2)
    m = pg.evaluate("()=>{const s=document.querySelector('#mb .stgm');return s?{txt:s.innerText,btns:[...s.querySelectorAll('button')].map(b=>b.dataset.stg+':'+b.textContent)}:null}")
    check(m and 'Bitva o Prahu' in m['txt'] and m['btns'] == ['new:Začít tažení'], 'Kampaň: karta „Bitva o Prahu“ s tlačítkem Začít tažení (bez uloženého): %s' % (m and m['btns']))
    pg.screenshot(path=os.path.join(OUT, 'menu_bitva_o_praze.png'))
    pg.evaluate("()=>window.__strateg.load()")
    pg.evaluate("()=>{const S=window.__strateg;S.newGame(9);for(let i=0;i<4;i++)S.endTurn();document.querySelector('#mnav [data-tab=home]')&&document.querySelector('#mnav [data-tab=home]').click();document.querySelector('#mnav [data-tab=camp]').click();}")
    frames(pg, 2)
    m2 = pg.evaluate("()=>[...document.querySelectorAll('#mb .stgm button')].map(b=>b.dataset.stg+':'+b.textContent)")
    check(m2 == ['go:Pokračovat (tah 5)', 'new:Nové tažení'], 's uloženým tažením: Pokračovat (tah 5) a Nové tažení: %s' % m2)
    pg.screenshot(path=os.path.join(OUT, 'menu_bitva_o_praze_pokracovat.png'))
    pg.evaluate("()=>document.querySelector('#mb .stgm [data-stg=go]').click()")
    wait_js(pg, "window.__w2&&window.__w2.on&&window.__strateg.on&&window.__strateg.camp&&window.__strateg.tex()", 300)
    check(pg.evaluate("()=>window.__strateg.camp.turn===5&&window.__strateg.camp.seed===9&&document.getElementById('modal').className==='hide'"), 'Pokračovat: Mapa Prahy v Tažení, stejný stav (tah 5, semínko 9), menu skryté')
    pg.evaluate("()=>document.getElementById('w2back').click()")
    frames(pg, 3)
    wait_js(pg, "!window.__w2.on&&!window.__strateg.on", 60)
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=camp]').click()}")
    frames(pg, 2)
    ask = pg.evaluate("()=>{document.querySelector('#mb .stgm [data-stg=new]').click();return ({t:document.querySelector('#mb .stgm [data-stg=new]').textContent,on:window.__w2.on,sv:!!localStorage.getItem('pp2_camp')})}")
    check('Opravdu' in ask['t'] and not ask['on'] and ask['sv'], 'Nové tažení z menu chce potvrzení, nic se nesmaže: %s' % ask['t'])
    pg.evaluate("()=>document.querySelector('#mb .stgm [data-stg=new]').click()")
    wait_js(pg, "window.__w2.on&&window.__strateg.on&&window.__strateg.camp&&window.__strateg.camp.turn===1", 300)
    check(pg.evaluate("()=>{const t=localStorage.getItem('pp2_camp');return !!t&&JSON.parse(t).turn===1&&JSON.parse(t).seed!==9}"), 'Nové tažení: staré uložení smazáno, začíná tah 1 s novým semínkem')
    pg.context.close()


# ---------- 16. bitva z tažení ----------
NORMAL_HASH = ['ad79de45', 21]   # otisk rychlé bitvy (výsek 1800, -9800, semínko smoke.SEED, 60 s) změřený PŘED napojením tažení (6b2)
# 2026-12-21: vědomá změna z ab5c4303 – průchodnost navigace (souvislé oblasti NREG, spawny do platné oblasti, měkčí vozidlová mřížka NAVV,
# osy ulic přes budovy, ranveje průchozí, přímá viditelnost s bočním odstupem); determinism_beta.py s jinou kadencí dál shodný


def normal_hash(b):
    """Rychlá bitva ve výseku se semínkem, 60 s simulace, stateHash (nesmí se změnit napojením tažení)."""
    from urllib.parse import quote
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': [1800, -9800, 2000], 'ws': 'vlastni'}
    pg = newpage(b, '#boot=' + quote(json.dumps(bt, separators=(',', ':'))))
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % smoke.SEED)
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    h = pg.evaluate("()=>{const g=window.__game;g.paused=true;g.step(1/30,30*60);return [g.stateHash(),g.ents.length]}")
    pg.context.close()
    return h


def wait_nav(pg, js, secs=300):
    """wait_js přes přenačtení stránky (kontext zaniká, volání na chvíli selže)."""
    t0 = time.time()
    while time.time() - t0 < secs:
        try:
            if pg.evaluate("()=>{try{return !!(%s)}catch(e){return false}}" % js):
                return True
        except Exception:
            pass
        time.sleep(1.5)
    raise RuntimeError('časový limit: ' + js)


P4I = 500119
ATK_SETUP = """([P12,P4])=>{const S=window.__strateg,I=c=>S.idx(c);S.load();const C=S.newGame(5);C.res[0].benzin=10;
  const a=S.armyAt(I(P12),0);a.str=a.max=17;S.refresh();S.select(I(P4));return {atk:a.id,sec:I(P4)}}"""


def t_bitva_logika(pg):
    print('16a) bitva z tažení: stav a pravidla (logika)')
    r = pg.evaluate("""([P12,P4])=>{const S=window.__strateg,I=c=>S.idx(c),out={};
      let C=S.newGame(5);C.res[0].benzin=10;const a=S.armyAt(I(P12),0);a.str=a.max=17;const h0=S.hash();
      const b=S.btStart(a.id,I(P4));out.b={ok:b.ok,p:C.pending};out.fuel=C.res[0].benzin;out.valid=S.valid(C);out.hashDiff=S.hash()!==h0;
      out.params=S.btParams(C.pending);const dd=S.defOf(I(P4));out.defSum=[C.pending.defStr,dd.str+dd.garrison,C.pending.defArmy,dd.str];
      out.endTurn=S.endTurn();out.move=S.canMove(a,I(P4));out.hire=S.canHire(0,I(P12));out.blow=S.canBlow(0,I(P12),'prazsky_okruh');
      out.again=S.btStart(a.id,I(P4));
      const snap=JSON.stringify(C);
      // uložení a načtení s pending
      S.save();S.setState(null);out.loaded=S.loadSaved()&&!!S.camp.pending&&S.camp.pending.seed===JSON.parse(snap).pending.seed;
      // poškozený pending se odmítne
      const bad=[c=>{c.pending.atk=999},c=>{c.pending.sec=I(P12)},c=>{c.pending.seed=-1},c=>{c.pending.atkStr=NaN},c=>{c.pending.defMult=0},c=>{c.pending.defFac=0},c=>{c.pending=5}];
      out.bad=bad.map(f=>{const c=JSON.parse(snap);f(c);return S.valid(c)});
      // automatické vyhodnocení se stejným semínkem je deterministické a stojí jednou 3 benzín
      S.setState(JSON.parse(snap));const f0=S.camp.res[0].benzin;const r1=S.btAuto();const h1=S.hash(),f1=S.camp.res[0].benzin,pend1=S.camp.pending,rs1=S.camp.rs;
      S.setState(JSON.parse(snap));S.btAuto();const h2=S.hash();
      out.auto={ok:r1.ok,won:r1.won,same:h1===h2,fuel:f0-f1,pend:pend1,valid:S.valid(S.camp),rsKept:rs1===JSON.parse(snap).rs};
      // hlavní hra se neudržuje: výsledek po btAuto je stejný jako přímé auto se semínkem bitvy
      S.setState(JSON.parse(snap));const C2=S.camp;C2.pending=null;C2.res[0].benzin=f0;C2.rs=JSON.parse(snap).pending.seed;const dir=S.resolveAttack(S.armyAt(I(P12),0),I(P4),'auto');out.sameAsDirect=dir.won===r1.won&&Math.round(dir.atkStr)===Math.round(r1.atkStr);
      // slabá armáda se při bitvě nepočítá stejně jako hráč (zbytek síly 0 = armáda zanikne)
      S.setState(JSON.parse(snap));const C3=S.camp,p3=C3.pending;C3.pending=null;const ar=S.armyById(p3.atk);const ap=S.applyResult(ar,p3.sec,{won:false,atkStr:0,defStr:5,atkLoss:17,defLoss:5});out.lostAll={armyGone:S.armyById(p3.atk)===null,owner:C3.owner[p3.sec],valid:S.valid(C3)};
      return out}""", [P12, P4I])
    check(r['b']['ok'] and r['b']['p']['atkStr'] == 17 and r['b']['p']['defStr'] > 0 and r['b']['p']['defMult'] >= 1 and r['valid'] and r['hashDiff'], 'btStart zapíše CAMP.pending (síla útoku 17 proti %s, násobek ×%s), stav platný, otisk se změní' % (r['b']['p']['defStr'], r['b']['p']['defMult']))
    check(r['fuel'] == 7, 'útok stojí 3 benzín hned při startu bitvy (10 → %s)' % r['fuel'])
    check(not r['endTurn']['ok'] and not r['move']['ok'] and not r['hire']['ok'] and not r['blow']['ok'] and not r['again']['ok'], 'pending blokuje Konec tahu, přesuny, najímání, vyhazování mostů i další bitvu: %s' % r['endTurn'].get('reason'))
    check(r['loaded'], 'pending přežije uložení a načtení (pp2_camp)')
    check(not any(r['bad']), 'poškozený pending se odmítne (7 variant: armáda, cíl vlastní, semínko, NaN, násobek, frakce, nesmysl)')
    au = r['auto']
    check(au['ok'] and au['same'] and au['fuel'] == 0 and au['pend'] is None and au['valid'] and au['rsKept'], 'automatické vyhodnocení: pending zmizí, deterministické (2× stejný otisk), útok se neplatí podruhé (zaplacen při startu), stav kostek tažení se nemění')
    check(r['sameAsDirect'], 'automatické vyhodnocení pending = auto útok se semínkem bitvy')
    check(r['lostAll']['armyGone'] and r['lostAll']['owner'] != 0 and r['lostAll']['valid'], 'prohra s nulovou zbylou silou: armáda zanikne, sektor zůstane nepříteli')
    check(abs(r['defSum'][0] - r['defSum'][1]) < 0.06 and abs(r['defSum'][2] - r['defSum'][3]) < 0.06, 'pending: obrana = síla armády + posádka sektoru (%s = %s), z toho armáda %s' % (r['defSum'][0], round(r['defSum'][1], 1), r['defSum'][2]))
    p = r['params']
    check(abs(p['dx'] ** 2 + p['dz'] ** 2 - 1) < 0.01 and p['cx'] != 0, 'parametry bitvy: střed sektoru (%s, %s), směr útoku (%s, %s)' % (p['cx'], p['cz'], p['dx'], p['dz']))


def t_bitva(b):
    print('16b) bitva z tažení: spuštění, návrat, přerušení')
    h = normal_hash(b)
    check(h == NORMAL_HASH, 'rychlá bitva se semínkem: stateHash beze změny oproti stavu před napojením tažení (%s, %s entit)' % (h[0], h[1]))
    # --- spuštění z panelu sektoru ---
    pg = newpage(b, '#mapa&tazeni')
    wait_js(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.tex()", 300)
    st = pg.evaluate(ATK_SETUP, [P12, P4I])
    frames(pg, 4)
    pg.evaluate("()=>{localStorage.setItem('pp2_auto','AUTO0');localStorage.setItem('pp2_save','SAVE0')}")
    btns = pg.evaluate("()=>[...document.querySelectorAll('#stgp .ia button')].filter(b=>b.id.indexOf('stgbt')===0).map(b=>[b.id,b.textContent,b.disabled])")
    bid = 'stgbt%d' % st['atk']
    check(btns and any(x[0] == bid and not x[2] for x in btns), 'panel nepřátelského sektoru nabízí „Hrát bitvu z …“: %s' % btns)
    pg.evaluate("()=>window.__game.camSet(1851,-5545,9000,0,.95)")
    frames(pg, 3)
    pg.screenshot(path=os.path.join(OUT, 'bitva_tlacitko.png'))
    pg.evaluate("()=>{setTimeout(()=>document.getElementById(%s).click(),0)}" % json.dumps(bid))
    wait_nav(pg, "window.__game&&window.__game.state==='play'&&window.__game.STGB", 300)
    pg.evaluate("()=>{window.__game.paused=true}")
    frames(pg, 3)
    r = pg.evaluate("""()=>{const g=window.__game,B=g.STGB,sv=JSON.parse(localStorage.getItem('pp2_camp')),e=B?g.BASEP:null;
      const cost={tank:170,soldier:60,rocket:90,scout:120},mob=t=>g.ents.filter(x=>!x.dead&&x.team===t&&!x.b&&x.type!=='harv'&&x.type!=='hero').length;
      const E=g.BASEP[1],P=g.BASEP[0],cx=B.cx-g.WOX,cz=B.cz-g.WOZ;
      return {B:{sec:B.sec,seed:B.seed,atk:B.atkStr,def:B.defStr,mult:B.defMult,n:B.n,v0:B.v0},pend:sv.pending,E,P,c:[cx,cz],dist:Math.hypot(P[0]-E[0],P[1]-E[1]),
        dot:((P[0]-E[0])*B.dx+(P[1]-E[1])*B.dz)/Math.hypot(P[0]-E[0],P[1]-E[1]),half:g.HALF||0,wox:g.WOX,woz:g.WOZ,mob0:mob(0),mob1:mob(1),sim:typeof g.state,diff:document.getElementById('banner')?0:0}}""")
    pe = r['pend']
    check(r['B']['sec'] == st['sec'] and r['B']['seed'] == pe['seed'] and r['B']['atk'] == pe['atkStr'] and r['B']['def'] == pe['defStr'], 'bitva běží s parametry z pending (sektor %s, semínko %s, síly %s / %s)' % (r['B']['sec'], r['B']['seed'], r['B']['atk'], r['B']['def']))
    check(math.hypot(r['E'][0] - r['c'][0], r['E'][1] - r['c'][1]) < 200, 'obránce stojí uprostřed výseku u středu sektoru (%.0f m od středu)' % math.hypot(r['E'][0] - r['c'][0], r['E'][1] - r['c'][1]))
    check(800 <= r['dist'] <= 1500 and r['dot'] > 0.5, 'útočník startuje %.0f m od obránce na straně, odkud útočí (kosinus směru %.2f)' % (r['dist'], r['dot']))
    check(r['B']['n'][0] >= 2 and r['B']['n'][1] >= 1 and (r['B']['n'][0] >= r['B']['n'][1]) == (r['B']['atk'] >= r['B']['def'] * r['B']['mult']), 'síly úměrné atkStr/defStr: přidané jednotky %s : %s, hodnota %.0f : %.0f kreditů (1 síla = 20 kreditů, obránce ×násobek terénu)' % (r['B']['n'][0], r['B']['n'][1], r['B']['v0'][0], r['B']['v0'][1]))
    d7 = pg.evaluate("()=>{const g=window.__game,sv=JSON.parse(localStorage.getItem('pp2_camp'));return {turn:sv.turn,doy:g.STGB.doy,sd:window.__wx2.simd()}}")
    check(d7['doy'] == (100 + (d7['turn'] - 1) * 7 - 1) % 365 + 1 and d7['sd']['dt'] and d7['sd']['doy'] == d7['doy'] and d7['sd']['fogK'] == 0 and 0.6 <= d7['sd']['nk'] <= 1,
          'bitva z tažení má datum: tah %s → den %s (start den 100, tah = 7 dní), simulace ho zná %s' % (d7['turn'], d7['doy'], d7['sd']))
    pg.screenshot(path=os.path.join(OUT, 'bitva_start_z_tazeni.png'))
    sv = pg.evaluate("()=>{const r={a:saveGame('pp_auto'),s:saveGame('pp_save')};menuBtns();r.dis=document.getElementById('sv').disabled;r.title=document.getElementById('sv').title;r.auto=localStorage.getItem('pp2_auto');r.save=localStorage.getItem('pp2_save');return r}")
    check(sv['a'] is False and sv['s'] is False and sv['dis'] and 'nelze uložit' in sv['title'] and sv['auto'] == 'AUTO0' and sv['save'] == 'SAVE0', 'bitva z tažení neukládá (ani autosave): pp2_auto a pp2_save beze změny, tlačítko Uložit zablokované (%s)' % sv['title'])
    # --- výhra: obránce padl, útočník ztratil polovinu jednotek ---
    pg.evaluate("""()=>{const g=window.__game;g.ents.filter(x=>!x.dead&&x.team===0&&!x.b&&x.type!=='harv'&&x.type!=='hero').forEach((x,i)=>{if(i%2)x.hp=Math.max(1,x.hp*.4)});
      g.paused=false;g.endGame(true,'');}""")
    wait_js(pg, "(()=>{const b=document.getElementById('stgbback');return !!b&&!b.disabled})()", 120)
    res = pg.evaluate("()=>({t:document.getElementById('mt').textContent,p:document.getElementById('stgbres').textContent,b:document.getElementById('stgbback').innerText,btns:[...document.querySelectorAll('#mb button')].map(b=>b.id||b.dataset.act)})")
    check(res['t'] == 'Vítězství!' and 'Zpět do tažení' in res['b'] and res['btns'] == ['stgbback'], 'obrazovka výsledku: %s, jediné tlačítko „Zpět do tažení“ (text: %s)' % (res['t'], res['p']))
    pg.screenshot(path=os.path.join(OUT, 'bitva_vysledek.png'))
    pg.evaluate("()=>{setTimeout(()=>document.getElementById('stgbback').click(),0)}")
    wait_nav(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.camp&&window.__strateg.camp.turn===1&&window.__strateg.tex()", 300)
    check(pg.evaluate("()=>[localStorage.getItem('pp2_auto'),localStorage.getItem('pp2_save')]") == ['AUTO0', 'SAVE0'], 'po návratu do tažení jsou pp2_auto a pp2_save pořád původní')
    d = pg.evaluate("""([sec,atk])=>{const S=window.__strateg,C=S.camp,a=S.armyById(atk);return {pend:C.pending,owner:C.owner[sec],a:a?{sec:a.sec,str:a.str,moved:a.moved}:null,log:C.log[C.log.length-1],valid:S.valid(C),bar:document.getElementById('stgbar').innerText,end:document.getElementById('stgend').disabled}}""", [st['sec'], st['atk']])
    check(d['pend'] is None and d['owner'] == 0 and d['a'] and d['a']['sec'] == st['sec'] and 1 <= d['a']['str'] <= 17 and d['a']['moved'] and d['valid'], 'návrat do tažení: pending zmizel, sektor dobyt, armáda v něm se zbytkem síly %s z 17, stav platný' % (d['a'] and d['a']['str']))
    check('dobyl' in d['log'] and not d['end'], 'deník tažení: „%s“, Konec tahu zase povolený' % d['log'])
    wait_js(pg, "window.__w2.idle()&&window.__w2.drawn()>0", 300)
    frames(pg, 3)
    cd = pg.evaluate("()=>window.__game.cam.dist")
    check(cd >= 20000, 'po návratu z bitvy je kamera Mapy Prahy přehledová (vzdálenost %d m), init bitvy ji nepřebil' % cd)
    pg.evaluate("()=>{window.__game.camSet(1851,-5545,16000,0,1.1);window.__strateg.select(window.__strateg.idx(%d))}" % P4I)
    wait_js(pg, "window.__w2.idle()&&window.__w2.drawn()>0", 300)
    for _ in range(6):
        frames(pg, 4)
        wait_js(pg, "window.__w2.idle()", 300)
    check(pg.evaluate("()=>window.__w2.drawn()") > 0, 'po návratu z bitvy se terén Mapy Prahy načte (dlaždic: %s)' % pg.evaluate("()=>window.__w2.drawn()"))
    pg.screenshot(path=os.path.join(OUT, 'bitva_navrat_tazeni.png'))
    pg.context.close()
    # --- prohra + přerušení ---
    pg = newpage(b, '#mapa&tazeni')
    wait_js(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.tex()", 300)
    st = pg.evaluate(ATK_SETUP, [P12, P4I])
    frames(pg, 4)
    bid = 'stgbt%d' % st['atk']
    pg.evaluate("()=>{setTimeout(()=>document.getElementById(%s).click(),0)}" % json.dumps(bid))
    wait_nav(pg, "window.__game&&window.__game.state==='play'&&window.__game.STGB", 300)
    pg.evaluate("()=>{window.__game.paused=true}")
    # odchod bez dohrání: stránka znovu na mapě tažení (pending zůstává v úložišti)
    pg.goto('about:blank')
    pg.goto(BASE + TEST.replace(os.sep, '/') + '#mapa&tazeni')
    wait_js(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.camp&&window.__strateg.tex()", 300)
    frames(pg, 4)
    q = pg.evaluate("""()=>{const e=document.getElementById('stgendw'),S=window.__strateg;return {vis:!e.hidden,txt:e.innerText,pend:!!S.camp.pending,end:document.getElementById('stgend').disabled,btns:[...e.querySelectorAll('button')].map(b=>b.id)}}""")
    check(q['pend'] and q['vis'] and 'nedohrána' in q['txt'] and q['btns'] == ['stgpa', 'stgpr'], 'po odchodu z bitvy nabídka: „%s“' % q['txt'].replace('\n', ' | '))
    check(q['end'], 'Konec tahu je zakázaný, dokud se pending nevyřeší')
    pg.screenshot(path=os.path.join(OUT, 'bitva_nedohrana.png'))
    pg.evaluate("()=>document.getElementById('stgpa').click()")
    frames(pg, 4)
    z = pg.evaluate("""([sec])=>{const S=window.__strateg,C=S.camp;return {pend:C.pending,valid:S.valid(C),log:C.log[C.log.length-1],hidden:document.getElementById('stgendw').hidden,end:document.getElementById('stgend').disabled,fuel:C.res[0].benzin,saved:JSON.parse(localStorage.getItem('pp2_camp')).pending}}""", [st['sec']])
    check(z['pend'] is None and z['saved'] is None and z['valid'] and z['hidden'] and not z['end'] and z['fuel'] == 7, 'Vyhodnotit automaticky: pending vyřešen a uložen, nabídka zmizela, benzín 10 − 3 = %s: „%s“' % (z['fuel'], z['log']))
    # prohra v taktické bitvě: obrazovka porážky, armáda zanikne a sektor zůstane
    st = pg.evaluate(ATK_SETUP, [P12, P4I])
    frames(pg, 3)
    bid = 'stgbt%d' % st['atk']
    pg.evaluate("()=>{setTimeout(()=>document.getElementById(%s).click(),0)}" % json.dumps(bid))
    wait_nav(pg, "window.__game&&window.__game.state==='play'&&window.__game.STGB", 300)
    pg.evaluate("()=>{const g=window.__game;g.ents.filter(x=>!x.dead&&x.team===0&&!x.b).forEach(x=>{x.hp=0;x.dead=true});g.paused=false;g.endGame(false,'');}")
    wait_js(pg, "(()=>{const b=document.getElementById('stgbback');return !!b&&!b.disabled})()", 120)
    check(pg.evaluate("()=>document.getElementById('mt').textContent") == 'Porážka', 'prohra: obrazovka Porážka s tlačítkem Zpět do tažení')
    pg.screenshot(path=os.path.join(OUT, 'bitva_prohra.png'))
    pg.evaluate("()=>{setTimeout(()=>document.getElementById('stgbback').click(),0)}")
    wait_nav(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.camp&&window.__strateg.tex()", 300)
    l = pg.evaluate("([sec,atk])=>{const S=window.__strateg,C=S.camp;return {pend:C.pending,owner:C.owner[sec],gone:S.armyById(atk)===null,def:S.armyAt(sec,C.owner[sec]),log:C.log[C.log.length-1],valid:S.valid(C)}}", [st['sec'], st['atk']])
    check(l['pend'] is None and l['owner'] != 0 and l['gone'] and l['def'] and l['valid'], 'po prohře: sektor zůstal nepříteli, útočná armáda zanikla, obránce přežil, deník: „%s“' % l['log'])
    pg.context.close()
    # --- podvržený #boot: síly se berou z uloženého pending, ne z URL; nesedící sektor/semínko = běžná bitva ---
    pg = newpage(b, '#mapa&tazeni')
    wait_js(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.tex()", 300)
    st = pg.evaluate(ATK_SETUP, [P12, P4I])
    pg.evaluate("()=>{const S=window.__strateg;S.btStart(%d,S.sel());}" % st['atk'])
    pe = pg.evaluate("()=>window.__strateg.camp.pending")
    pg.evaluate("""([forgeSeed])=>{const S=window.__strateg,b=S.btParams(S.camp.pending);b.atkStr=200;b.defStr=400;b.defMult=6;b.defArmy=90;if(forgeSeed)b.seed=b.seed+1;
      rebootTo(winClamp(b.cx,b.cz,2000),{ws:'mapa',mis:'0',nen:'1',auto:1,fac:'pra',diff:'normal',stg:b});}""", [False])
    wait_nav(pg, "window.__game&&window.__game.state==='play'&&window.__game.STGB", 300)
    f = pg.evaluate("()=>{const B=window.__game.STGB;return {a:B.atkStr,d:B.defStr,m:B.defMult,ar:B.defArmy}}")
    check(f['a'] == pe['atkStr'] and f['d'] == pe['defStr'] and f['m'] == pe['defMult'], 'podvržené síly v #boot (200 / 400 / ×6) se ignorují, bitva běží se silami z pending: %s' % f)
    pg.evaluate("()=>{const g=window.__game;g.paused=true;g.ents.filter(x=>!x.dead&&x.team===0&&!x.b&&x.type!=='harv'&&x.type!=='hero').forEach((x,i)=>{if(i)x.hp=x.hp*.5});g.paused=false;g.endGame(true,'');}")
    wait_js(pg, "(()=>{const b=document.getElementById('stgbback');return !!b&&!b.disabled})()", 120)
    pg.evaluate("()=>{setTimeout(()=>document.getElementById('stgbback').click(),0)}")
    wait_nav(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.camp&&window.__strateg.tex()", 300)
    o = pg.evaluate("([atk])=>{const S=window.__strateg,a=S.armyById(atk);return {str:a&&a.str,max:S.RULES.armyMax,valid:S.valid(S.camp)}}", [st['atk']])
    check(o['str'] is not None and 1 <= o['str'] <= pe['atkStr'] and o['str'] <= o['max'] and o['valid'], 'výsledek je oříznutý na původní sílu útočníka (%s ≤ %s, limit armády %s)' % (o['str'], pe['atkStr'], o['max']))
    pg.context.close()
    pg = newpage(b, '#mapa&tazeni')
    wait_js(pg, "window.__strateg&&window.__strateg.on&&window.__strateg.tex()", 300)
    st = pg.evaluate(ATK_SETUP, [P12, P4I])
    pg.evaluate("()=>{const S=window.__strateg;S.btStart(%d,S.sel());}" % st['atk'])
    pg.evaluate("""()=>{const S=window.__strateg,b=S.btParams(S.camp.pending);b.seed=b.seed+1;
      rebootTo(winClamp(b.cx,b.cz,2000),{ws:'mapa',mis:'0',nen:'1',auto:1,fac:'pra',diff:'normal',stg:b});}""")
    wait_nav(pg, "window.__game&&window.__game.state==='play'", 300)
    nb = pg.evaluate("()=>({stg:!!window.__game.STGB,msg:document.getElementById('msgs')?document.getElementById('msgs').innerText:'',pend:!!JSON.parse(localStorage.getItem('pp2_camp')).pending})")
    check(not nb['stg'] and nb['pend'], 'nesedící semínko v #boot: žádná bitva z tažení (běžná bitva), pending v uložení zůstává')
    pg.context.close()


# ---------- 15. snímky ----------
def t_snimky(b):
    print('15) Mapa Prahy v režimu Tažení')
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
    check(any(a[0].startswith('stga') and not a[2] for a in atk) and any(a[0].startswith('stgbt') and not a[2] for a in atk), 'panel nepřítele: Zaútočit z vlastní armády i Hrát bitvu (taktická bitva): %s' % [a[1] for a in atk])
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
    # zničený most a panel s metrem (vlastní sektory Praha 4 + Praha 2 + Praha 1)
    pg.evaluate("""()=>{const S=window.__strateg,I=c=>S.idx(c),C=S.camp;[500119,500089,500054,547107].forEach(c=>{C.owner[I(c)]=0;const a=S.armyAt(I(c));if(a)a.fac=0;});
      [500119,547107].forEach(c=>{if(!S.armyAt(I(c),0)){const o=S.armyAt(I(c));if(o)C.armies.splice(C.armies.indexOf(o),1);C.armies.push({id:C.nid++,fac:0,sec:I(c),str:20,max:20,moved:false});}});
      C.res[0].benzin=40;C.armies.forEach(a=>{if(a.fac===0)a.moved=false;});S.blowBridge(0,I(547107),'prazsky_okruh');S.refresh();}""")
    pg.evaluate("()=>{const b=window.__strateg.bridges['prazsky_okruh'];window.__game.camSet(b.x,b.z,3500,0,.95)}")
    idle()
    pg.evaluate("()=>window.__strateg.select(window.__strateg.idx(547107))")
    frames(pg, 4)
    pt = pg.evaluate("()=>document.getElementById('stgp').innerText")
    check('zničen' in pt, 'panel sektoru ukazuje stav mostu (zničen): Mosty ...')
    pg.screenshot(path=os.path.join(OUT, 'zniceny_most.png'))
    pg.evaluate("()=>{const s=window.__strateg.sectors[window.__strateg.idx(500054)];window.__game.camSet(s.centroid[0],s.centroid[1]+900,7000,0,.95)}")
    idle()
    pg.evaluate("()=>window.__strateg.select(window.__strateg.idx(500054))")
    frames(pg, 4)
    pt = pg.evaluate("()=>document.getElementById('stgp').innerText")
    check('metrem: C' in pt and 'Drží:' in pt and 'Doprava' in pt, 'panel Prahy 1: řádek Doprava, dominanty „Drží: … – efekt“ a přesun metrem s trasou: %s' % pt.replace('\n', ' | ')[-700:])
    lay = pg.evaluate("()=>{const dl=document.querySelector('#stgp dl.ir'),dt=dl.querySelector('dt'),dd=dl.querySelector('dd');return {dt:dt.getBoundingClientRect().width,dd:dd.getBoundingClientRect().width}}")
    check(lay['dt'] <= 110 and lay['dd'] >= 120, 'panel: pevný sloupec popisků (%d px), hodnoty mají místo (%d px)' % (lay['dt'], lay['dd']))
    pg.evaluate("()=>{const b=[...document.querySelectorAll('#stgp .ia button')].find(x=>x.textContent.indexOf('metrem')>=0);if(b)b.scrollIntoView({block:'end'});}")
    frames(pg, 3)
    pg.screenshot(path=os.path.join(OUT, 'panel_metro.png'))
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
            if '--hash-only' in sys.argv:
                print('HASH', normal_hash(b))
                b.close()
                return
            if any(want(n) for n in ('data', 'start', 'prijem', 'pohyb', 'boj', 'ai', 'ulozeni', 'bot', 'logistika', 'mosty', 'bonusy', 'bal', 'free', 'bitva')):
                pg = logic_page(b)
                for n, f in (('data', t_data), ('start', t_start), ('prijem', t_prijem), ('pohyb', t_pohyb), ('boj', t_boj), ('ai', t_ai), ('ulozeni', t_ulozeni), ('bot', t_bot), ('logistika', t_logistika), ('mosty', t_mosty), ('bonusy', t_bonusy), ('bal', t_bal), ('free', t_free), ('bitva', t_bitva_logika)):
                    if want(n):
                        f(pg)
                pg.context.close()
            if want('bitva'):
                t_bitva(b)
            if want('menu'):
                t_menu(b)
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
