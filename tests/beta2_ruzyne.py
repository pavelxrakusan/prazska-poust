"""Beta2: Letiště Ruzyně jako letecká základna (zóna s bonusem airbase, Letecká základna, bitevní letoun, těžký transportní vrtulník, průzkumný letoun,
AI, mise Ruzyně). Kód v beta2/js (37-zony, 50-jednotky-modely, 60-simulace, 65-update-ovladani, 90-vizual-hud), mise v beta2/mise-b2.js. Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_ruzyne.py [--only zakl|nalet|vrtulnik|pruzkum|ai|ulozeni|det|mise|legacy]

Kontroly:
  a) výsek Letiště Ruzyně (nabídka v menu, zóna ruzyne, Syndikát ji drží), stavba Letecké základny: mimo zónu a bez držení zóny odmítnuta,
     uvnitř při držení povolená; výroba tří jednotek, při ztrátě zóny výroba stojí, po znovudobytí pokračuje; HUD (tlačítka, text podmínky);
  b) nálet bitevního letounu: poškodí cíle v pruhu, mimo pruh ne, vrátí se na základnu, přezbrojení 40 s, pak znovu připraven; zasáhne ho jen PVO / raketa;
  c) těžký transportní vrtulník: 10 pěšáků nebo 1 vozidlo (ne obojí), nastoupit / vystoupit, přenos;
  d) průzkumný letoun: přelet odkryje pruh mlhy mimo dosah našich jednotek, po ~30 s zmizí, letoun se vrátí;
  e) AI držící zónu postaví Leteckou základnu a vyrobí letectvo;
  f) uložení a načtení zachová nová letadla, náklad a stav letu; stateHash shodný ve dvou bězích;
  g) mise Ruzyně: bot ji dohraje; #legacy bez chyb; žádné chyby v konzoli.
"""
import os, sys, json, time
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'beta2_ruzyne')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'beta2', 'data')
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
W, HH = 1280, 800
RUZYNE = [-10100, -14700, 2000]
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def page(b, url, pre=''):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    if pre:
        pg.add_init_script(pre)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' or (m.type == 'warning' and ('Mise' in m.text or 'Zóny' in m.text)) else None)
    pg.goto(url)
    return ctx, pg


def skirmish(b, legacy=False):
    """Rychlá bitva ve výseku Letiště Ruzyně, zastavená na ticku 0; tým 1 bez AI (HUMAN), když ho test řídí sám."""
    q = '?legacy' if legacy else ''
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'}
    bt.update({'ws': 'klasik'} if legacy else {'win': RUZYNE, 'ws': 'ruzyne'})
    url = BASE + TEST.replace(os.sep, '/') + q + boot(bt)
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


# pomocné funkce ve stránce (globální rozsah hry)
HELP = """()=>{
window.__Z=function(){return zonById('ruzyne');};
window.__hold=function(team){const Z=zonById('ruzyne');Z.own=team;Z.who=team;Z.p=team>=0?1:0;zonRefresh();return Z;};
window.__rich=function(t){credits[t]=20000;water[t]=3000;fuel[t]=3000;};
window.__near=function(x,z,r){const q=findFree(x,z,r||6,300);return q;};   // volné místo u (x,z)
window.__ids=function(a){return a.map(e=>e.id);};
window.__mine=function(t,ty){return ents.filter(e=>!e.dead&&e.team===t&&e.type===ty);};
window.__base=function(){   // Letecká základna týmu 0 uvnitř zóny hotová (příkaz bd přes issueCmd, simulace do dokončení)
  const g=window.__game,Z=zonById('ruzyne');__hold(0);__rich(0);EXPS[0].fill(1);
  const q=__near(Z.x+140,Z.z+60,18);g.issueCmd({c:'bd',t:'airbase',x:q[0],z:q[1]});g.flushCmds();g.step(1/30,30*20);
  return __mine(0,'airbase')[0]||null;};
return 1;}"""


def zakladna(b):
    print('a) výsek Ruzyně, stavba Letecké základny, výroba, HUD')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const Z=zonById('ruzyne');return {zone:!!Z,own:Z&&Z.own,r0:Z&&Z.r0,code:Z&&Z.code,x:Z&&Z.x,z:Z&&Z.z,areas:Z&&Z.areas.map(a=>a.n),
      opt:!!document.querySelector('#win option[value=ruzyne]'),wins:!!WINS.ruzyne,btn:!!document.getElementById('zmis2'),mis:!!MISX.b2_ruzyne,
      chk:MISX.b2_ruzyne?misCheck(MISX.b2_ruzyne):['chybí'],half:HALF,
      bld:!!document.querySelector('#buildRow button[data-type=airbase]'),tr:['strike','hcarrier','recon'].map(t=>!!document.querySelector('#trainRow button[data-type='+t+']')),
      act:['srun','rfly'].map(a=>!!document.querySelector('#actRow button[data-id='+a+']')),rt:reqText('airbase'),ru:reqText('strike')}}""")
    print('  ', r)
    check(r['zone'] and r['own'] == 1 and r['code'] == 'airbase' and len(r['areas']) == 4, 'zóna Letiště Ruzyně ve výseku, bonus airbase, drží Syndikát (tým 1), podzóny %s' % r['areas'])
    check(r['opt'] and r['wins'], 'nabídka místa bitvy „Letiště Ruzyně“ v menu')
    check(r['btn'] and r['mis'] and r['chk'] == [], 'mise Ruzyně: tlačítko, registrace, misCheck bez chyb')
    check(r['bld'] and all(r['tr']) and all(r['act']), 'HUD: tlačítka Letecké základny, tří jednotek a povelů Nálet / Přelet')
    check('Ruzyn' in r['rt'] and 'Ruzyn' in r['ru'], 'text podmínky: %s | %s' % (r['rt'], r['ru']))
    # stavba: Syndikát drží (hráč ne) → odmítnuto; mimo zónu → odmítnuto; uvnitř při držení → povoleno
    st = pg.evaluate("""()=>{const g=window.__game,Z=zonById('ruzyne');__hold(1);__rich(0);EXPS[0].fill(1);const out={};
      const q=__near(Z.x+140,Z.z+60,18);out.q=q;
      out.reqNo=reqOk(0,'airbase');out.spotNo=validSpot(0,'airbase',q[0],q[1]);
      g.issueCmd({c:'bd',t:'airbase',x:q[0],z:q[1]});g.flushCmds();out.n0=__mine(0,'airbase').length;
      __hold(0);out.reqYes=reqOk(0,'airbase');out.spotYes=validSpot(0,'airbase',q[0],q[1]);
      const far=__near(Z.x-1850,Z.z+20,18);out.far=[far[0]-Z.x,far[1]-Z.z,Math.hypot(far[0]-Z.x,far[1]-Z.z)];
      out.spotFar=validSpot(0,'airbase',far[0],far[1]);const c0=credits[0];
      g.issueCmd({c:'bd',t:'airbase',x:far[0],z:far[1]});g.flushCmds();out.n1=__mine(0,'airbase').length;out.cr1=credits[0]===c0;
      g.issueCmd({c:'bd',t:'airbase',x:q[0],z:q[1]});g.flushCmds();out.n2=__mine(0,'airbase').length;out.cr2=c0-credits[0];
      out.train0=g.execCmd(0,{c:'tr',t:'strike'});
      return out;}""")
    print('  ', st)
    check(st['reqNo'] is False and st['n0'] == 0, 'bez držení zóny se Letecká základna nestaví (příkaz bd odmítnut)')
    check(st['reqYes'] and st['spotYes'] and st['n2'] == 1 and st['cr2'] == 600, 'při držení zóny uvnitř jejího poloměru se postaví (cena 600 cukru)')
    check(st['spotFar'] is False and st['n1'] == 0 and st['cr1'], 'mimo poloměr zóny (%.0f m) odmítnuto, suroviny nezmizely' % st['far'][2])
    check(st['train0'] is False, 'jednotky se nevyrábí, dokud základna není hotová')
    step(pg, 20)
    # výroba všech tří; ztráta zóny zastaví výrobu
    pr = pg.evaluate("""()=>{const g=window.__game,Z=zonById('ruzyne'),o={};__rich(0);const B=__mine(0,'airbase')[0];o.prog=B.prog;
      o.cmd=['strike','hcarrier','recon'].map(t=>g.execCmd(0,{c:'tr',t:t,ids:[B.id]}));o.q=B.queue.map(q=>q.type);
      g.step(1/30,30*10);const t1=B.queue.length?B.queue[0].t:-1;const tn=B.queue.length?B.queue[0].type:'';
      __hold(1);o.reqLost=reqOk(0,'strike');g.step(1/30,30*20);const t2=B.queue.length?B.queue[0].t:-1;o.frozen=[t1,t2,tn];
      __hold(0);g.step(1/30,30*80);o.have=['strike','hcarrier','recon'].map(t=>__mine(0,t).length);o.qleft=B.queue.length;
      o.hold1=__hold(1)&&0;return o;}""")
    print('  ', pr)
    check(pr['prog'] >= 1 and all(pr['cmd']) and pr['q'] == ['strike', 'hcarrier', 'recon'], 'Letecká základna hotová, do fronty jdou tři nové jednotky')
    check(pr['reqLost'] is False and pr['frozen'][0] == pr['frozen'][1] and pr['frozen'][0] > 0, 'po ztrátě zóny výroba stojí (průběh %.2f = %.2f s), hotové jednotky zůstávají' % (pr['frozen'][0], pr['frozen'][1]))
    check(pr['have'] == [1, 1, 1] and pr['qleft'] == 0, 'po znovudobytí zóny se vyrobí bitevní letoun, těžký vrtulník i průzkumný letoun %s' % pr['have'])
    pg.evaluate("""()=>{const g=window.__game;__hold(0);const a=__mine(0,'strike')[0];setSel([a]);}""")
    vis = pg.evaluate("()=>({n:getComputedStyle(document.querySelector('#actRow button[data-id=srun]')).display,r:getComputedStyle(document.querySelector('#actRow button[data-id=rfly]')).display,sub:document.getElementById('selsub').textContent})")
    check(vis['n'] != 'none' and vis['r'] == 'none', 'výběr bitevního letounu ukáže Nálet (J), ne Přelet: %s' % vis)
    # AA a zbraně: bitevní letoun a vrtulník zasáhne raketa a PVO, ne puška; průzkumný jen PVO
    ch = pg.evaluate("""()=>{const a=__mine(0,'strike')[0],r=__mine(0,'recon')[0],c=__mine(0,'hcarrier')[0];const f=(t)=>({def:DEF[t]});
      return {strike:['soldier','rocket','aav','tank'].map(t=>canHit(f(t),a)),recon:['rocket','aav','hero'].map(t=>canHit(f(t),r)),car:canHit(f('rocket'),c)};}""")
    check(ch['strike'] == [False, True, True, False] and ch['recon'] == [False, True, False] and ch['car'], 'zranitelnost: letoun zasáhne raketa a PVO (ne puška ani tank), průzkumný jen PVO: %s' % ch)
    pg.evaluate("""()=>{const Z=zonById('ruzyne');camSet(Z.x+140,Z.z+60,260,.4,.7);}""")
    pg.evaluate("n=>new Promise(r=>{let k=0;const f=()=>{if(++k>=n)r();else requestAnimationFrame(f)};requestAnimationFrame(f)})", 4)
    pg.screenshot(path=os.path.join(OUT, 'letecka_zakladna.jpg'), type='jpeg', quality=82)
    ctx.close()


def nalet(b):
    print('b) nálet bitevního letounu')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,Z=zonById('ruzyne');g.HUMAN[1]=true;const B=__base();if(!B)return {err:'bez základny'};
      const u=g.spawn('strike',0,B.x+30,B.z+20);u.alt=55;g.step(1/30,3);
      // směr náletu: od letounu k cíli 600 m na západ
      const tx=u.x-600,tz=u.z,dx=-1,dz=0;
      const mk=(t,x,z)=>{const e=g.spawn(t,1,x,z);e.hold=true;return e;};
      const inS=[mk('tank',tx-20,tz+4),mk('tank',tx+60,tz-12),mk('tank',tx-90,tz+10),mk('soldier',tx+10,tz+14)];   // v pruhu: před cílem 120 m až za cílem 210 m
      const out=[mk('tank',tx,tz+150),mk('tank',tx-30,tz-180),mk('tank',tx+400,tz)];                                  // mimo pruh (boční odstup 150 m+, nebo za koncem)
      EXPS[0].fill(1);
      const r0={hp:inS.map(e=>e.hp),ho:out.map(e=>e.hp)};
      const ok=g.execCmd(0,{c:'sr',ids:[u.id],x:tx,z:tz});
      window.__st={u:u,inS:inS,out:out,B:B,tx:tx,tz:tz};
      return {ok:ok,ph:u.av.ph,rdy:u.av.rdy,hp0:r0.hp,ho0:r0.ho,d:Math.hypot(u.x-tx,u.z-tz)};}""")
    print('  ', r)
    check(r.get('ok') is True and r['ph'] == 0, 'povel sr přijat (letoun je připraven)')
    step(pg, 9)
    mid = pg.evaluate("()=>{const s=window.__st;return {ph:s.u.av.ph,on:s.u.av.on,x:s.u.x,hp:s.inS.map(e=>Math.round(e.hp)),ho:s.out.map(e=>Math.round(e.hp))}}")
    step(pg, 30)
    end = pg.evaluate("""()=>{const s=window.__st,u=s.u;return {ph:u.av.ph,rdy:u.av.rdy,rt:u.av.rt,hp:s.inS.map(e=>Math.round(e.hp)),dead:s.inS.map(e=>e.dead),ho:s.out.map(e=>Math.round(e.hp)),
      db:Math.hypot(u.x-s.B.x,u.z-s.B.z),alive:!u.dead,k:u.av.k}}""")
    print('  uprostřed:', mid, '\n  po návratu:', end)
    hit = sum(1 for i in range(len(end['hp'])) if end['dead'][i] or end['hp'][i] < r['hp0'][i])
    check(hit >= 3, 'rakety zasáhly cíle v pruhu (%d ze 4 poškozeno nebo zničeno, vypáleno %d raket)' % (hit, end['k']))
    check(end['ho'] == [round(x) for x in r['ho0']], 'cíle mimo pruh nepoškozené %s' % end['ho'])
    check(end['ph'] == 3 and end['rdy'] == 0 and end['rt'] > 0 and end['db'] < 40 and end['alive'], 'po průletu se letoun vrátil na základnu (%.0f m) a přezbrojuje se (%.0f s)' % (end['db'], end['rt']))
    ref = pg.evaluate("()=>{const s=window.__st,g=window.__game;const o=g.execCmd(0,{c:'sr',ids:[s.u.id],x:s.tx,z:s.tz});return o}")
    check(ref is False, 'během přezbrojení nový nálet nejde nařídit')
    step(pg, 41)
    rd = pg.evaluate("()=>{const s=window.__st,g=window.__game;return {ph:s.u.av.ph,rdy:s.u.av.rdy,cmd:g.execCmd(0,{c:'sr',ids:[s.u.id],x:s.tx,z:s.tz})}}")
    check(rd['ph'] == 0 and rd['rdy'] == 1 and rd['cmd'] is True, 'po 40 s je letoun zase připraven k náletu a povel projde')
    # AI strana: amove bitevního letounu = nálet (tým bez povelu hráče)
    am = pg.evaluate("""()=>{const g=window.__game,Z=zonById('ruzyne');const e=g.spawn('strike',1,Z.x-700,Z.z+300);e.alt=55;const t=g.spawn('tank',0,Z.x-1100,Z.z+300);t.hold=true;const h0=t.hp;
      e.order={type:'amove',x:t.x,z:t.z};g.step(1/30,30*18);return {d:h0-t.hp,dead:t.dead,ph:e.av&&e.av.ph};}""")
    check(am['d'] > 0 or am['dead'], 'rozkaz amove (mise, AI) = nálet na bod, cíl poškozen (%.0f HP)' % am['d'])
    ctx.close()


def vrtulnik(b):
    print('c) těžký transportní vrtulník')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,Z=zonById('ruzyne');g.HUMAN[1]=true;__hold(0);__rich(0);EXPS[0].fill(1);
      const p=findFree(Z.x+400,Z.z+200,8,200);const c=g.spawn('hcarrier',0,p[0],p[1]);c.alt=34;
      const inf=[];for(let k=0;k<11;k++){const q=findFree(p[0]+(k%4)*5-8,p[1]+14+Math.floor(k/4)*5,1,60);inf.push(g.spawn('soldier',0,q[0],q[1]));}
      g.issueCmd({c:'ld',ids:__ids(inf),tid:c.id});g.flushCmds();g.step(1/30,30*40);
      const o={cap:c.def.cap,n:c.cargo.length,left:inf.filter(e=>!e.dead).length,pop:popOf(0)};
      window.__c={c:c,inf:inf,p:p};
      // vozidlo do plného (pěchota) nejde
      const tk=g.spawn('tank',0,p[0]+12,p[1]-14);o.vehInInf=g.execCmd(0,{c:'ld',ids:[tk.id],tid:c.id});
      window.__c.tk=tk;return o;}""")
    print('  ', r)
    check(r['cap'] == 10 and r['n'] == 10 and r['left'] == 1, 'nastoupilo 10 pěšáků z 11 (11. se nevešel, zůstal venku)')
    check(r['vehInInf'] is False, 'do vrtulníku s pěšáky vozidlo nenastoupí')
    pr = pg.evaluate("""()=>{const g=window.__game,s=window.__c,c=s.c;const x0=c.x,z0=c.z;const q=[s.p[0]+260,s.p[1]+40];
      g.issueCmd({c:'mv',ids:[c.id],x:q[0],z:q[1]});g.flushCmds();g.step(1/30,30*14);const moved=Math.hypot(c.x-x0,c.z-z0);const d=Math.hypot(c.x-q[0],c.z-q[1]);
      const n0=g.ents.filter(e=>!e.dead&&e.team===0&&e.type==='soldier').length;
      g.issueCmd({c:'ul',ids:[c.id]});g.flushCmds();g.step(1/30,3);
      const out=g.ents.filter(e=>!e.dead&&e.team===0&&e.type==='soldier'&&Math.hypot(e.x-c.x,e.z-c.z)<80).length;
      return {moved:moved,d:d,n0:n0,n1:g.ents.filter(e=>!e.dead&&e.team===0&&e.type==='soldier').length,out:out,cargo:c.cargo.length};}""")
    print('  ', pr)
    check(pr['d'] < 30 and pr['n1'] - pr['n0'] == 10 and pr['cargo'] == 0 and pr['out'] >= 10, 'vrtulník doletěl s posádkou (%.0f m od cíle) a vysadil 10 pěšáků' % pr['d'])
    vv = pg.evaluate("""()=>{const g=window.__game,s=window.__c,c=s.c;const tk=s.tk;
      const q=findFree(c.x,c.z,4,60);tk.x=q[0]+14;tk.z=q[1];g.issueCmd({c:'ld',ids:[tk.id],tid:c.id});g.flushCmds();g.step(1/30,30*12);
      const o={n:c.cargo.length,t:c.cargo[0]&&c.cargo[0].t,tkDead:tk.dead,ord:tk.order&&tk.order.type,d:Math.hypot(tk.x-c.x,tk.z-c.z),pend:tk.pending,path:tk.path&&tk.path.length,cx:[c.x,c.z],tk:[tk.x,tk.z]};
      const t2=g.spawn('tank',0,c.x+16,c.z+4);o.second=g.execCmd(0,{c:'ld',ids:[t2.id],tid:c.id});
      const sd=g.spawn('soldier',0,c.x+10,c.z+8);o.inf=g.execCmd(0,{c:'ld',ids:[sd.id],tid:c.id});
      const hp=c.cargo[0]?c.cargo[0].h:0;o.hp=hp;
      g.issueCmd({c:'ul',ids:[c.id]});g.flushCmds();g.step(1/30,2);o.after=c.cargo.length;o.tanks=g.ents.filter(e=>!e.dead&&e.team===0&&e.type==='tank').length;return o;}""")
    print('  ', vv)
    check(vv['n'] == 1 and vv['t'] == 'tank' and vv['tkDead'], 'nastoupilo 1 vozidlo (tank)')
    check(vv['second'] is False and vv['inf'] is False, 'druhé vozidlo ani pěšák se k vozidlu v nákladu nevejdou')
    check(vv['after'] == 0 and vv['tanks'] >= 2, 'vystoupení vrátí vozidlo do hry')
    ctx.close()


def pruzkum(b):
    print('d) průzkumný letoun: pruh mlhy na ~30 s')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game,Z=zonById('ruzyne');g.HUMAN[1]=true;__hold(0);__rich(0);
      // bod M daleko od našich jednotek, budov a obsazených sektorů; trasa vede přes něj
      const mine=ents.filter(e=>!e.dead&&e.team===0&&e.type!=='recon');let best=null;
      for(let a=0;a<24&&!best;a++){const an=a/24*6.283,x=Math.cos(an)*900,z=Math.sin(an)*900;
        if(Math.abs(x)>1300||Math.abs(z)>1300)continue;
        if(mine.every(e=>Math.hypot(e.x-x,e.z-z)>800)&&SECTORS.every(S=>Math.hypot(S.x-x,S.z-z)>700))best=[x,z,an];}
      if(!best)return {err:'bez volného bodu'};
      const M=best,dx=Math.cos(M[2]+1.57),dz=Math.sin(M[2]+1.57),P0=[M[0]-dx*450,M[1]-dz*450],T=[M[0]+dx*450,M[1]+dz*450];
      const u=g.spawn('recon',0,P0[0],P0[1]);u.alt=90;g.step(1/30,3);
      const near=ents.filter(e=>!e.dead&&e.team===0&&e!==u&&Math.hypot(e.x-M[0],e.z-M[1])<500).length;
      const v0=VISS[0][fogIdx(M[0],M[1])];
      const ok=g.execCmd(0,{c:'rc',ids:[u.id],x:T[0],z:T[1]});window.__rc={u:u,M:M,P0:P0,T:T};
      return {ok:ok,near:near,v0:v0,M:M,P0:P0,T:T};}""")
    print('  ', r)
    check(r.get('ok') is True and r['near'] == 0 and r['v0'] == 0, 'povel rc přijat, bod trasy je mimo dosah našich jednotek a zahalený mlhou')
    step(pg, 13)
    a = pg.evaluate("""()=>{const s=window.__rc,u=s.u,k=fogIdx(s.M[0],s.M[1]);return {v:VISS[0][k],d:Math.hypot(u.x-s.M[0],u.z-s.M[1]),tr:u.av.tr.length/3,ph:u.av.ph,ex:EXPS[0][k]}}""")
    step(pg, 10)
    a2 = pg.evaluate("""()=>{const s=window.__rc,u=s.u,k=fogIdx(s.M[0],s.M[1]);return {ph:u.av.ph,v:VISS[0][k],tr:u.av.tr.length/3}}""")
    step(pg, 60)
    c = pg.evaluate("""()=>{const s=window.__rc,u=s.u,k=fogIdx(s.M[0],s.M[1]);return {ph:u.av.ph,v:VISS[0][k],ex:EXPS[0][k],tr:u.av.tr.length/3,d:Math.hypot(u.x-s.P0[0],u.z-s.P0[1])}}""")
    print('  za letu:', a, '\n  přelet hotov:', a2, '\n  po 60 s:', c)
    check(a['v'] == 1 and a['d'] > 335 and a['tr'] > 3, 'za letu je bod trasy viditelný, i když je letoun dál než jeho dohled (stopa %d bodů)' % a['tr'])
    check(c['v'] == 0 and c['tr'] == 0 and c['ex'] == 1, 'po ~30 s stopa zmizela (bod znovu v mlze), ale zůstal prozkoumaný')
    check(c['ph'] == 0 and c['d'] < 30, 'letoun se vrátil na výchozí místo (%.0f m) a je zase připraven' % c['d'])
    ctx.close()


def okraj(b):
    print('b2) nálet a přelet u okraje mapy se vrátí')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game;g.HUMAN[1]=true;__hold(0);EXPS[0].fill(1);const o=[];
      const mk=(t,x,z)=>{const e=g.spawn(t,0,x,z);e.alt=60;return e;};
      const s1=mk('strike',HALF-260,-300),s2=mk('strike',HALF-150,HALF-200),r1=mk('recon',-HALF+200,HALF-250),r2=mk('recon',HALF-100,-HALF+120);
      const t1=g.spawn('tank',1,HALF-15,-300);t1.hold=true;
      g.step(1/30,3);
      o.push(g.execCmd(0,{c:'sr',ids:[s1.id],x:HALF-15,z:-300}),g.execCmd(0,{c:'sr',ids:[s2.id],x:HALF-8,z:HALF-8}),
             g.execCmd(0,{c:'rc',ids:[r1.id],x:-HALF+3,z:HALF-3}),g.execCmd(0,{c:'rc',ids:[r2.id],x:HALF-2,z:-HALF+2}));
      window.__edge={s1:s1,s2:s2,r1:r1,r2:r2,t1:t1};return o;}""")
    check(all(r), 'povely sr / rc s cílem těsně u okraje mapy přijaty %s' % r)
    step(pg, 70)
    e = pg.evaluate("""()=>{const s=window.__edge,f=(u)=>({ph:u.av.ph,k:u.av.k,x:Math.round(u.x),z:Math.round(u.z),rdy:u.av.rdy,rt:Math.round(u.av.rt)});
      return {s1:f(s.s1),s2:f(s.s2),r1:f(s.r1),r2:f(s.r2),hp:s.t1.hp,half:HALF};}""")
    print('  ', e)
    check(e['s1']['ph'] in (0, 3) and e['s2']['ph'] in (0, 3), 'bitevní letouny u okraje dokončily průlet a vrátily se (fáze %d, %d), nevisí ve fázi 1' % (e['s1']['ph'], e['s2']['ph']))
    check(e['s1']['k'] < 40 and e['s2']['k'] < 40, 'nestřílí donekonečna (výstřely %d, %d)' % (e['s1']['k'], e['s2']['k']))
    check(e['r1']['ph'] == 0 and e['r2']['ph'] == 0, 'průzkumné letouny u okraje se vrátily (fáze %d, %d)' % (e['r1']['ph'], e['r2']['ph']))
    ctx.close()


def ai(b):
    print('e) AI držící Ruzyni')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    pg.evaluate("()=>{const g=window.__game;g.HUMAN[1]=false;credits[1]=6000;water[1]=2000;fuel[1]=2000;}")
    res = None
    for k in range(40):
        step(pg, 15)
        res = pg.evaluate("""()=>{const o={ab:__mine(1,'airbase').length,abp:(__mine(1,'airbase')[0]||{}).prog,own:zonById('ruzyne').own,t:Math.round(time)};
          for(const t of ['strike','recon'])o[t]=__mine(1,t).length;o.runs=__mine(1,'strike').filter(e=>e.av&&e.av.ph>0).length;o.k=__mine(1,'strike').reduce((a,e)=>a+(e.av?e.av.k:0),0);
          o.nan=ents.filter(e=>!isFinite(e.hp)).length;return o;}""")
        if res['strike'] and res['recon'] and k > 20:
            break
    print('  ', res)
    check(res['own'] == 1 and res['ab'] >= 1 and res['abp'] >= 1, 'AI, která drží zónu, postavila Leteckou základnu')
    check(res['strike'] >= 1 and res['recon'] >= 1, 'AI vyrábí bitevní letouny (%d) a průzkumný letoun (%d)' % (res['strike'], res['recon']))
    check(res['nan'] == 0, 'bez NaN HP')
    # použití: shluk našich vojáků u základny AI → AI pošle bitevní letouny do náletu; průzkumný letoun vyletí na neprozkoumané místo
    pg.evaluate("""()=>{const g=window.__game,B=__mine(1,'airbase')[0];g.HUMAN[0]=true;window.__aiB=B;
      for(let k=0;k<6;k++){const q=findFree(B.x+50+(k%3)*6,B.z+40+Math.floor(k/3)*6,1,60);const e=g.spawn('soldier',0,q[0],q[1]);e.hold=true;}window.__hp0=g.ents.filter(e=>!e.dead&&e.team===0&&e.type==='soldier').map(e=>e.hp).reduce((a,c)=>a+c,0);}""")
    fl = {'runs': 0, 'rc': 0, 'k': 0}
    for k in range(30):
        step(pg, 4)
        q = pg.evaluate("""()=>({runs:__mine(1,'strike').filter(e=>e.av&&e.av.ph===1).length,rc:__mine(1,'recon').filter(e=>e.av&&e.av.ph>0).length,k:__mine(1,'strike').reduce((a,e)=>a+(e.av?e.av.k:0),0),
          hp:ents.filter(e=>!e.dead&&e.team===0&&e.type==='soldier').map(e=>e.hp).reduce((a,c)=>a+c,0),hp0:window.__hp0})""")
        fl['runs'] = max(fl['runs'], q['runs']); fl['rc'] = max(fl['rc'], q['rc']); fl['k'] = max(fl['k'], q['k']); fl['hp'] = (q['hp0'], q['hp'])
        if fl['k'] and fl['rc'] and fl['hp'][1] < fl['hp'][0]:
            break
    print('  ', fl)
    check(fl['runs'] > 0 and fl['k'] > 0 and fl['hp'][1] < fl['hp'][0], 'AI použila bitevní letouny proti shluku (výstřelů %d, zdraví %d → %d)' % (fl['k'], fl['hp'][0], fl['hp'][1]))
    check(fl['rc'] > 0, 'AI poslala průzkumný letoun na neprozkoumané místo')
    ctx.close()


def ulozeni(b):
    print('f) uložení a načtení, stateHash')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    sv = pg.evaluate("""()=>{const g=window.__game,Z=zonById('ruzyne');g.HUMAN[1]=true;const B=__base();__rich(0);
      const c=g.spawn('hcarrier',0,B.x+60,B.z+10);const s=g.spawn('strike',0,B.x+30,B.z+20);const r=g.spawn('recon',0,B.x+80,B.z-30);
      const inf=[];for(let k=0;k<4;k++){const q=findFree(c.x+k*4,c.z+12,1,40);inf.push(g.spawn('soldier',0,q[0],q[1]));}
      g.issueCmd({c:'ld',ids:__ids(inf),tid:c.id});g.flushCmds();g.step(1/30,30*30);
      g.execCmd(0,{c:'sr',ids:[s.id],x:s.x-500,z:s.z});g.execCmd(0,{c:'rc',ids:[r.id],x:r.x+600,z:r.z});g.step(1/30,30*8);
      const snap=()=>({ab:__mine(0,'airbase').length,c:(__mine(0,'hcarrier')[0]||{cargo:[]}).cargo.length,s:(()=>{const e=__mine(0,'strike')[0];return e&&e.av?[e.av.ph,e.av.rdy,Math.round(e.av.rt),e.av.on]:null})(),
        r:(()=>{const e=__mine(0,'recon')[0];return e&&e.av?[e.av.ph,e.av.tr.length]:null})(),own:zonById('ruzyne').own});
      const before=snap();const ok1=g.saveGame('pp_save');
      g.step(1/30,30*30);__hold(1);const mid=snap();const ok2=g.loadGame('pp_save');const after=snap();
      g.step(1/30,30*20);return {ok1:ok1,ok2:ok2,before:before,mid:mid,after:after,nan:ents.filter(e=>!isFinite(e.hp)).length,st:g.state};}""")
    print('  ', sv)
    check(sv['ok1'] and sv['ok2'] and sv['before'] == sv['after'] and sv['before']['ab'] == 1 and sv['before']['c'] == 4 and sv['before']['s'] and sv['before']['r'],
          'save/load zachová základnu, 4 pěšáky v nákladu, stav letu bitevního i průzkumného letounu a držení zóny')
    check(sv['nan'] == 0 and sv['st'] == 'play', 'po načtení hra běží dál bez NaN')
    # determinismus: stejný scénář dvakrát
    def run_once():
        return pg.evaluate("""()=>{window.__seed(7);window.__simSeed=4242;const g=window.__game;g.HUMAN[1]=true;g.newGame();g.paused=true;const Z=zonById('ruzyne');
          __hold(0);__rich(0);EXPS[0].fill(1);const q=findFree(Z.x+140,Z.z+60,18,300);g.issueCmd({c:'bd',t:'airbase',x:q[0],z:q[1]});g.flushCmds();g.step(1/30,30*20);
          const B=__mine(0,'airbase')[0];['strike','recon','hcarrier'].forEach(t=>g.execCmd(0,{c:'tr',t:t,ids:[B.id]}));g.step(1/30,30*50);
          const t=g.spawn('tank',1,B.x-500,B.z+10);t.hold=true;const s=__mine(0,'strike')[0],r=__mine(0,'recon')[0];
          g.execCmd(0,{c:'sr',ids:[s.id],x:t.x,z:t.z});g.execCmd(0,{c:'rc',ids:[r.id],x:B.x+500,z:B.z+300});g.step(1/30,30*25);
          return [g.stateHash(),__mine(0,'strike').length,Math.round(t.hp)];}""")
    ha, hb = run_once(), run_once()
    print('  běh A', ha, '\n  běh B', hb)
    check(ha == hb and ha[1] == 1, 'stateHash po 95 s (stavba, výroba, nálet, přelet) shodný ve dvou bězích (%s)' % ha[0])
    ctx.close()


BOT = r"""()=>{window.__bot=function(d){
  const g=window.__game;let i=0,last=null,lastT=-1e9;const W=d.solve||[],t0=g.tickNo;
  const ids=(who)=>g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&(who==='all'?(e.mk!=='garn'||(g.mis&&g.mis.o.dobyt===2)):(e.mk===who||e.mg===who))).map(e=>e.id);   // posádky terminálů (garn) zůstávají u věže
  const send=(s)=>{const u=ids(s[1]),P=window.__g2l(s[2],s[3]);if(u.length)g.issueCmd({c:'am',ids:u,x:P[0],z:P[1]});};
  const ok=(s)=>{const m=g.mis;if(!m)return false;if(s[1]==='obj')return m.o[s[2]]===2;if(s[1]==='time')return g.tickNo-t0>=s[2]*30;return false;};
  return {tick:()=>{if(!g.mis||g.state!=='play')return;const t=g.tickNo;
    while(i<W.length){const s=W[i];
      if(s[0]==='amove'){last=s;lastT=t;send(s);i++;continue;}
      if(s[0]==='wait'){if(ok(s)){i++;continue;}if(last&&t-lastT>=450){lastT=t;send(last);}return;}
      i++;}},get i(){return i;}};};return 1;}"""


def mise(b):
    print('g) mise Letiště Ruzyně (bot)')
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 'b2_ruzyne', 'auto': 1})
    # SRND semínko mise nesmí záviset na počtu volání Math.random při načítání (časování asynchronních modelů): pevné __simSeed už před startem
    ctx, pg = page(b, url, 'window.__simSeed=%d;' % smoke.SEED)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis", 400)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.evaluate(BOT)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const g=window.__game;return {id:g.mis.d.id,zon:zonById('ruzyne').own,on:ZON.on,u:g.ents.filter(e=>e.team===0&&!e.b).length,foe:g.ents.filter(e=>e.team===1&&!e.b).length,
      base:g.ents.filter(e=>e.team===0&&e.b).length,sr:SR.s,nid:g.ents.length,hero:g.ents.some(e=>e.team===0&&e.hero),o:Object.assign({},g.mis.o)}}""")
    print('  start:', r)
    check(r['id'] == 'b2_ruzyne' and r['on'] and r['zon'] == 1 and r['base'] == 0 and r['hero'] and r['u'] >= 12 and r['foe'] >= 12, 'mise ve výseku Ruzyně: výsadek bez základny s velitelem, Syndikát drží zónu a hlídá věž a terminály')
    geo = pg.evaluate("""()=>{const d=window.__game.mis.d,P=[];
      (function walk(v,k,path){if(!v||typeof v!=='object')return;
        if(Array.isArray(v)){if(k==='hero'&&typeof v[0]==='number'){P.push(['hero',v[0],v[1]]);return;}
          if(k==='units'){v.forEach(u=>P.push([path+u[0]+(u[4]||''),u[2],u[3]]));return;}
          if(k==='solve')return;
          v.forEach((q,i)=>walk(q,'',path));return;}
        if(typeof v.x==='number'&&typeof v.z==='number')P.push([path+(v.id||v.a||v.t||'x'),v.x,v.z]);
        for(const kk in v)if(Object.prototype.hasOwnProperty.call(v,kk))walk(v[kk],kk,path+(v.id?v.id+'.':''));})(d,'','');
      const lim=HALF-40,bad=P.filter(q=>{const x=misLX(q[1],q[2]),z=misLZ(q[1],q[2]);return !(Math.abs(x)<lim&&Math.abs(z)<lim);}).map(q=>q[0]+':'+Math.round(misLX(q[1],q[2]))+','+Math.round(misLZ(q[1],q[2])));
      const objs=['vez','t1','t2','ranv'].map(id=>{const o=d.obj.find(q=>q.id===id);return [id,Math.round(misLX(o.x,o.z)),Math.round(misLZ(o.x,o.z))];});
      return {n:P.length,bad:bad,objs:objs,win:[WOX,WOZ,HALF]};}""")
    print('  body mise:', geo['n'], 'okno', geo['win'], 'cíle', geo['objs'])
    check(geo['n'] >= 60 and not geo['bad'], 'všechny %d body mise (jednotky, spawn, cíle vez/t1/t2/ranv, spouštěče) leží uvnitř výseku po m2MisFit (mimo: %s)' % (geo['n'], geo['bad']))
    pg.evaluate("()=>{window.__orig=window.__game.ents.filter(e=>e.team===0&&!e.b).map(e=>e.id)}")
    t0 = time.time()
    res = None
    pg.evaluate("()=>{window.__b=window.__bot(window.__game.mis.d)}")
    for k in range(260):   # nejvýš 260 × 10 s herního času
        res = pg.evaluate("""()=>{const g=window.__game;for(let q=0;q<300&&g.state==='play';q++){window.__b.tick();g.step(1/30,1);}
          const m=g.mis;return {st:g.state,t:Math.round(g.time),o:m?Object.assign({},m.o):null,own:g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).length,garn:g.ents.filter(e=>!e.dead&&e.team===0&&e.mk==='garn').length,
            foe:g.ents.filter(e=>!e.dead&&e.team===1&&!e.b).length,st2:__mine(1,'strike').length,bi:window.__b.i,z:zonById('ruzyne').own}}""")
        if k % 6 == 0 or res['st'] != 'play':
            print('  ', res)
        if res['st'] != 'play':
            break
        if res['own'] <= res['garn']:   # bot už nemá útočné jednotky (zůstaly jen posádky terminálů): patová situace, nemá smysl čekat
            print('  ', res)
            break
    fin = pg.evaluate("()=>({st:window.__game.state,mt:document.getElementById('mt').textContent})")
    print('  konec:', fin, '%.0f s' % (time.time() - t0))
    check(fin['st'] == 'over' and 'Vítězství' in fin['mt'], 'bot dohrál misi Letiště Ruzyně (vítězství, herní čas %s s)' % res['t'])
    ls = pg.evaluate("""()=>{const g=window.__game,o=window.__orig;const alive=o.filter(id=>g.ents.some(e=>e.id===id&&!e.dead)).length;
      return {n:o.length,alive:alive,garn:g.ents.filter(e=>!e.dead&&e.team===0&&e.mk==='garn').length,log:RADLOG.slice(),foe:g.ents.filter(e=>!e.dead&&e.team===1&&!e.b).map(e=>e.type).join(',')};}""")
    lost = ls['n'] - ls['alive']
    print('  ZTRÁTY BOTA: %d z %d výsadkových jednotek padlo (%.0f %%), posil naživu %d, hlášky %s, zbývá nepřítel: %s' % (lost, ls['n'], 100.0 * lost / ls['n'], ls['garn'], ls['log'], ls['foe']))
    check(lost >= 0.2 * ls['n'], 'protiútok je hrozba: bot ztratil %.0f %% výsadkářů (cíl ≥ 20 %%)' % (100.0 * lost / ls['n']))
    check('zhroz' in ls['log'] or 'ztrata' in ls['log'], 'rádio varovalo před ohrožením nebo ztrátou zóny letiště')
    pg.screenshot(path=os.path.join(OUT, 'mise_konec.jpg'), type='jpeg', quality=80)
    ctx.close()


def legacy(b):
    print('h) stará mapa (#legacy)')
    ctx, pg = skirmish(b, legacy=True)
    r = pg.evaluate("""()=>{const g=window.__game;const o={map2:MAP2.on,zone:!!zonById('ruzyne'),on:ZON.on,req:reqOk(0,'airbase'),btn:!!document.querySelector('#buildRow button[data-type=airbase]')};
      o.cmd=g.execCmd(0,{c:'bd',t:'airbase',x:0,z:0});g.step(1/30,300);o.st=g.state;o.nan=g.ents.filter(e=>!isFinite(e.hp)).length;return o;}""")
    print('  ', r)
    check(not r['map2'] and not r['zone'] and r['req'] is False and r['cmd'] is False and r['st'] == 'play' and r['nan'] == 0, 'stará mapa: bez zón a Letecké základny, hra běží')
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        for key, fn in (('zakl', zakladna), ('nalet', nalet), ('vrtulnik', vrtulnik), ('pruzkum', pruzkum), ('okraj', okraj), ('ai', ai), ('ulozeni', ulozeni), ('mise', mise), ('legacy', legacy)):
            if ONLY in ('', key) or (key == 'ulozeni' and ONLY == 'det'):
                fn(b)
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
