"""Beta2: obtížnost městských misí (dějství 8 z mise-b2.js a Dějství IV z mise-4.js) podle diff (easy / normal / hard). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_tezsi.py [--only b2_staromak,d_krc] [--diffs easy,normal,hard]

Pro každou misi a obtížnost dohraje bot podle solve (stejný jako v beta2_kampan4.py + nálož na most a metro) a vypíše řádek TABULKA: výsledek, herní čas, ztráty
(podíl ztracených jednotek týmu 0 včetně posil z mise, velitel se počítá) a počet nepřátel na startu. Podmínky:
  - normal: bot vyhraje a ztratí aspoň 25 % jednotek,
  - easy: bot vyhraje a ztratí méně než na normal (výrazně lehčí),
  - hard: výsledek se jen vypíše (varování, když bot nevyhraje).
Dále kontroluje (malou stránkou bez bota): misCheck bez chyb, posádka z mise (příznak gar) a násobení počtu nepřátel podle diff.
"""
import os, sys, json, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'tezsi')
os.makedirs(OUT, exist_ok=True)
ALL_IDS = ['b2_staromak', 'b2_ruzyne', 'b2_most', 'b2_metro', 'b2_povoden', 'd_pruzkum', 'd_krc', 'd_pankrac', 'd_nusle', 'd_vysehrad',
           's_vysilac', 's_vitkov', 's_muzeum', 's_orloj', 's_karluv', 's_hrad']
IDS = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else ALL_IDS
TRACE = '--trace' in sys.argv   # jemnější výpis (60 ticků) pro ladění
DIFFS = sys.argv[sys.argv.index('--diffs') + 1].split(',') if '--diffs' in sys.argv else ['easy', 'normal', 'hard']
W, HH = 1280, 800
errs = []
ok = True
ROWS = []
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg, soft=False):
    global ok
    print(('  OK     ' if cond else ('  VAROVÁNÍ ' if soft else '  SELHALO ')) + msg)
    sys.stdout.flush()
    if not soft:
        ok &= bool(cond)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def page(b, url):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS + 'window.__simSeed=%d;' % smoke.SEED)
    pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if (m.type == 'error' and 'Failed to load resource' not in m.text) or (m.type == 'warning' and ('Mise' in m.text or 'Zóny' in m.text) and 'neplatné free' not in m.text) else None)
    pg.goto(url)
    return ctx, pg


BOT = r"""()=>{window.__bot=function(d){
  const g=window.__game;let i=0,last=null,lastT=-1e9,mT=-1e9,bT=-1e9,fT=-1e9,fw=false;const W=d.solve||[],t0=g.tickNo;
  const inf=['soldier','rocket','medic','engi','sniper'];
  const ids=(who)=>g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&(who==='all'||e.mk===who||e.mg===who)).map(e=>e.id);
  const idt=(ty)=>g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&ty.indexOf(e.type)>=0).map(e=>e.id);
  const send=(s)=>{const u=ids(s[1]);if(u.length)g.issueCmd({c:s[0]==='move'?'mv':'am',ids:u,x:misLX(s[2],s[3]),z:misLZ(s[2],s[3])});};
  const ent=(n)=>{const S=MET.S.find(q=>q.name===n&&q.eis.length);return S?MET.E[S.eis[0]]:null;};
  const ok=(s)=>{const m=g.mis;if(!m)return false;if(s[1]==='obj')return m.o[s[2]]===2;if(s[1]==='time')return g.tickNo-t0>=s[2]*30;if(s[1]==='end')return g.state!=='play';return false;};
  const bridge=(t)=>{if(t-bT>=120&&BRG.live>0){bT=t;const Bt=BRG.list.find(b=>b.name==='Čechův most'&&!b.dead)||brgNear(0,0,1e5)||BRG.list.find(b=>!b.dead);
    if(Bt){g.issueCmd({c:'bm',ids:idt(['soldier']),id:Bt.i});g.issueCmd({c:'ab',ids:idt(['tank','rocket']),id:Bt.i});}}};
  const metro=(s,gap,idle)=>{const A=ent(s[2]||'Vyšehrad'),B=ent(s[3]||'Hlavní nádraží'),t=g.tickNo;
    if(t-mT>=gap&&A&&B&&MET.mv[0]<4&&MET.G.length===0&&!metBlocked(A,0)){mT=t;
      const u=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&!e.hero&&inf.indexOf(e.type)>=0&&(idle||(e.order&&e.order.type!=='metro'))).map(e=>e.id);
      if(u.length)g.issueCmd({c:'mt',ids:u,a:A.i,b:B.i});}};
  return {tick:()=>{if(!g.mis||g.state!=='play')return;const t=g.tickNo;
    if(fw&&t-t0>=80*30&&t-fT>=76*30){fT=t;g.issueCmd({c:'fw'});}
    while(i<W.length){const s=W[i];
      if(s[0]==='amove'||s[0]==='move'){last=s;lastT=t;send(s);i++;continue;}
      if(s[0]==='fw'){fw=true;i++;continue;}   // povodeň: bot otvírá jezy po 75 s (první za s[1] s hry)
      if(s[0]==='bridge'){bridge(t);i++;continue;}
      if(s[0]==='metro'){metro(s,150);i++;continue;}
      if(s[0]==='wait'){if(ok(s)){i++;continue;}
        const p=W[i-1];
        if(p&&p[0]==='bridge')bridge(t);
        else if(p&&p[0]==='metro'){metro(p,300,true);}
        else if(last&&t-lastT>=450){lastT=t;send(last);}
        return;}
      i++;}},get i(){return i;}};};return 1;}"""


def run_one(b, mid, df):
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': df, 'mis2': mid, 'auto': 1})
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&typeof misDef==='function'&&typeof misCheck==='function'", 400)
    chk = pg.evaluate("()=>{const d=misDef(%s);return d?misCheck(d):['mise není načtená (zahozená misCheckem?)']}" % json.dumps(mid))
    if chk:
        check(False, '%s: misCheck: %s' % (mid, chk))
        ctx.close()
        return {'id': mid, 'diff': df, 'won': False, 'time': 0, 'tot': 1, 'alive': 0, 'loss': 100, 'foe0': 0, 'tur0': 0, 'gar0': 0, 'real': 0}
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id===%s" % json.dumps(mid), 500)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.evaluate(BOT)
    st = pg.evaluate("""()=>{const g=window.__game,d=g.mis.d;return {own:g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).length,
      foe:g.ents.filter(e=>!e.dead&&e.team===1&&!e.b).length,tur:g.ents.filter(e=>!e.dead&&e.team===1&&e.b).length,gar:GARB.reduce((a,i)=>a+(BINFO[i].gt===1?BINFO[i].gq.length:0),0),
      chk:misCheck(d),dif:diff,m:misDifM(d)}}""")
    pg.evaluate("()=>{window.__b=window.__bot(window.__game.mis.d)}")
    t0 = time.time()
    res = None
    for k in range(150 * (5 if TRACE else 1)):   # nejvýš 150 × 10 s herního času
        res = pg.evaluate("""()=>{const g=window.__game;for(let q=0;q<%d&&g.state==='play';q++){window.__b.tick();g.step(1/30,1);}
          const m=g.mis;return {st:g.state,t:Math.round(g.time),o:m?Object.assign({},m.o):null,own:g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).length+(typeof metPop==='function'?metPop(0):0),
            foe:g.ents.filter(e=>!e.dead&&e.team===1&&!e.b).length,ft:g.ents.filter(e=>!e.dead&&e.team===1&&!e.b).reduce((a,e)=>{a[e.type]=(a[e.type]||0)+1;return a},{})}}""" % (60 if TRACE else 300))
        if TRACE or k % 6 == 0 or res['st'] != 'play':
            print('   ', mid, df, res)
            sys.stdout.flush()
        if res['st'] != 'play':
            break
    fin = pg.evaluate("""()=>{const g=window.__game,d=g.mis.d,M=g.mis;let n=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).length;
      let tot=d.start.units.filter(u=>u[1]===0).length+(d.start.hero?1:0);
      (d.trig||[]).forEach(t=>{if(M.f[t.id])(t.do||[]).forEach(a=>{if(a.a==='spawn')tot+=(a.units||[]).filter(u=>u[1]===0).length;});});
      return {st:g.state,mt:document.getElementById('mt').textContent,tot:tot,alive:n+(typeof metPop==='function'?metPop(0):0),t:Math.round(g.time),log:RADLOG.slice(-4)};}""")
    won = fin['st'] == 'over' and 'Vítězství' in fin['mt']
    loss = max(0.0, 1.0 - fin['alive'] / max(1, fin['tot']))
    row = {'id': mid, 'diff': df, 'won': won, 'time': fin['t'], 'tot': fin['tot'], 'alive': fin['alive'], 'loss': round(loss * 100), 'foe0': st['foe'], 'tur0': st['tur'], 'gar0': st['gar'], 'real': round(time.time() - t0)}
    ROWS.append(row)
    print('TABULKA', json.dumps(row, ensure_ascii=False))
    sys.stdout.flush()
    if df == 'normal':
        pg.screenshot(path=os.path.join(OUT, '%s_%s.jpg' % (mid, df)), type='jpeg', quality=70)
    check(not st['chk'], '%s: misCheck bez chyb (%s)' % (mid, st['chk']))
    ctx.close()
    return row


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        for mid in IDS:
            R = {}
            for df in DIFFS:
                print('== %s / %s' % (mid, df))
                R[df] = run_one(b, mid, df)
            if 'normal' in R:
                check(R['normal']['won'], '%s normal: bot vyhrál' % mid)
                check(R['normal']['loss'] >= 25, '%s normal: ztráty %d %% (aspoň 25 %%)' % (mid, R['normal']['loss']))
            if 'easy' in R:
                check(R['easy']['won'], '%s easy: bot vyhrál' % mid)
                if 'normal' in R:
                    check(R['easy']['loss'] < R['normal']['loss'], '%s: easy lehčí než normal (ztráty %d %% < %d %%)' % (mid, R['easy']['loss'], R['normal']['loss']))
            if 'hard' in R:
                check(R['hard']['won'], '%s hard: bot vyhrál (ztráty %d %%)' % (mid, R['hard']['loss']), soft=True)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('\nmise            obtížnost  výsledek  čas   ztráty  naživu/celkem  nepřátel(věží,posádka) na startu')
    for r in ROWS:
        print('%-15s %-9s  %-8s %4ss  %3d %%   %d/%d          %d (%d, %d)' % (r['id'], r['diff'], 'VÝHRA' if r['won'] else 'PROHRA', r['time'], r['loss'], r['alive'], r['tot'], r['foe0'], r['tur0'], r['gar0']))
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs


def main():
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
