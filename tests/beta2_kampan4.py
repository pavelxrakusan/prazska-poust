"""Beta2: Dějství IV – Podzemí (beta2/mise-4.js) a rozšíření stavebnice (w2 souřadnice, volné pořadí dějství, mapa kampaně celé Prahy). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_kampan4.py [--only stav|mapa|mise|<id mise>]

Kontroly:
  a) stav: Dějství IV v CAMP2ACTS (5 misí), misCheck všech bez chyb, souřadnice w2 bez převodu LEGX (misLX = x − WOX), postup dějství I–III a starý
     pp_camp2 dál platí, Dějství IV se odemkne až po dějství III, pořadí misí, syntetické dějství s volným pořadím (free) a jeho kontrola v misBuild;
  b) mapa kampaně: ortofoto Praha 12 + schématická mapa celé Prahy (záložky), body, výběr mise, bez chyb v konzoli;
  c) každá mise Dějství IV: načtení (výsek obsahuje všechny body), start, bot podle solve ji dohraje; snímek briefingu a startu do tests/out/kampan4/.
"""
import os, sys, json, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'kampan4')
os.makedirs(OUT, exist_ok=True)
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
W, HH = 1280, 800
IDS = ['d_pruzkum', 'd_krc', 'd_pankrac', 'd_nusle', 'd_vysehrad']
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


FAILS = []


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    if not cond:
        FAILS.append(msg)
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
    pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if (m.type == 'error' and 'Failed to load resource' not in m.text) or (m.type == 'warning' and ('Mise' in m.text or 'Zóny' in m.text) and 'neplatné free' not in m.text) else None)
    pg.goto(url)
    return ctx, pg


def menu_page(b):
    """Stránka s hlavním menu (bez mise): rychlá bitva zastavená na ticku 0 není potřeba, stačí načtená hra."""
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'})
    ctx, pg = page(b, url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    return ctx, pg


# ---------- a) stav ----------
def stav(b):
    print('a) Dějství IV: data, odemykání, volné pořadí, starý postup')
    ctx, pg = menu_page(b)
    r = pg.evaluate("""()=>{const A=CAMP2ACTS.map(a=>a.ids),o={acts:A.length,a4:A[3]||[],err:!!window.PP_MISERR,n:A.map(a=>a.length)};
      o.chk=['d_pruzkum','d_krc','d_pankrac','d_nusle','d_vysehrad'].map(id=>{const d=MISD.find(m=>m.id===id);return d?misCheck(d).join(';'):'chybí'});
      o.w2=MISD.filter(m=>m.act===4).every(m=>m.w2===true&&m.win&&m.solve&&m.solve.length&&m.b&&m.n);
      o.free=CAMP2ACTS.map(a=>a.free);
      // souřadnice w2: bez převodu LEGX, převod staré mapy beze změny pro Dějství I–III
      const d4=MISD.find(m=>m.id==='d_krc'),d1=MISD.find(m=>m.id==='vysadek');
      MISSEL=d4;o.lx4=[misLX(2340,-2740),2340-WOX];MISSEL=d1;o.lx1=[misLX(100,200),legLX(100,200)];MISSEL=null;
      o.legx=[legLX(100,200)-(legP(LEGX.x,100,200)-WOX)];
      return o;}""")
    print('  ', r)
    check(r['acts'] == 5 and r['a4'] == IDS and not r['err'], 'CAMP2ACTS má 5 dějství, čtvrté = %s, bez PP_MISERR' % r['a4'])
    check(all(c == '' for c in r['chk']), 'misCheck všech pěti misí bez chyb (%s)' % r['chk'])
    check(r['w2'] and all(f is None for f in r['free'][:4]), 'mise Dějství IV: w2, win, solve, briefing; Dějství I–IV nemají free (volné je až V)')
    check(abs(r['lx4'][0] - r['lx4'][1]) < 1e-9 and abs(r['lx1'][0] - r['lx1'][1]) < 1e-9 and abs(r['legx'][0]) < 1e-9, 'w2 mise: misLX = x − WOX; Dějství I: dál převod LEGX')
    # odemykání a starý postup
    u = pg.evaluate("""()=>{const o={},st=ids=>ids.map(i=>camp2St(i));
      const all3=CAMP2ACTS.slice(0,3).reduce((a,x)=>a.concat(x.ids),[]);
      CAMP2=camp2New('pra');o.fresh=st(['d_pruzkum','d_krc']);
      CAMP2.done=all3.slice(0,all3.length-1);o.almost=st(['d_pruzkum']);
      CAMP2.done=all3.slice();o.a3=st(['d_pruzkum','d_krc','d_pankrac','d_nusle','d_vysehrad']);o.next=camp2Next();
      o.valid3=camp2Valid(CAMP2);
      CAMP2.done=all3.concat(['d_pruzkum']);o.a4=st(['d_pruzkum','d_krc','d_pankrac']);o.valid4=camp2Valid(CAMP2);
      CAMP2.done=all3.concat(['d_pruzkum','d_krc','d_pankrac','d_nusle']);o.last=st(['d_nusle','d_vysehrad']);o.next2=camp2Next();
      CAMP2.done=all3.concat(IDS_ALL);o.fin=camp2Next();
      // starý postup: c0, c1 a Výsadek (jako uložila starší verze), Dějství IV zamčené
      CAMP2=camp2New('pra');CAMP2.done=['c0','c1','vysadek'];o.old=[camp2Valid(CAMP2),st(['d_pruzkum'])[0],camp2Next()];
      CAMP2=null;return o;}""".replace('IDS_ALL', json.dumps(IDS)))
    print('  ', u)
    check(u['fresh'] == ['lock', 'lock'] and u['almost'] == ['lock'], 'Dějství IV je zamčené, dokud není hotové celé Dějství III (%s, %s)' % (u['fresh'], u['almost']))
    check(u['a3'] == ['open', 'lock', 'lock', 'lock', 'lock'] and u['next'] == 'd_pruzkum' and u['valid3'], 'po Dějství III se otevře jen Průzkum trasy D, další mise zamčené, postup platný')
    check(u['a4'] == ['done', 'open', 'lock'] and u['valid4'] and u['last'] == ['done', 'open'] and u['next2'] == 'd_vysehrad' and u['fin'] == 's_vysilac', 'misemi po řadě: každá odemkne další, po Vyšehradu se otevře Dějství V (%s)' % u['last'])
    check(u['old'][0] and u['old'][1] == 'lock', 'starý pp_camp2 (c0, c1, Výsadek) platí, Dějství IV zůstává zamčené (další mise %s)' % u['old'][2])
    # volné pořadí (syntetické dějství): přehled v misBuild a odemykání v camp2St
    f = pg.evaluate("""()=>{const o={},mk=(id,act)=>({id:id,n:'Test '+id,act:act,win:'stmesto',start:{units:[['soldier',0,0,0]]},obj:[{id:'o',t:'reach',x:0,z:0}],solve:[['wait','time',1]]});
      const base=PP_MIS_SAVE=window.PP_MIS;
      const P=(free,ids)=>[{act:7,n:'Syntetické dějství',ids:ids||['f1','f2','f3','f4','f5'],free:free,mis:['f1','f2','f3','f4','f5'].map(i=>mk(i,7))}];
      const ok=misBuild(P({need:3,final:'f5'})),bad=[misBuild(P({need:5,final:'f5'})),misBuild(P({need:0,final:'f5'})),misBuild(P({need:2,final:'xx'})),misBuild(P({need:2.5,final:'f5'})),misBuild(P('ano'))];
      o.ok=[ok.err,ok.acts[0].free];o.bad=bad.map(x=>[x.err,x.acts[0].free]);
      const real=CAMP2ACTS;CAMP2ACTS=real.concat(ok.acts);CAMP2=camp2New('pra');
      const all3=real.slice(0,5).reduce((a,x)=>a.concat(x.ids),[]);
      const st=()=>['f1','f2','f3','f4','f5'].map(camp2St);
      CAMP2.done=all3.slice(0,all3.length-1);o.locked=st();
      CAMP2.done=all3.slice();o.open=st();o.next=camp2Next();
      CAMP2.done=all3.concat(['f2']);o.d1=st();
      CAMP2.done=all3.concat(['f2','f4']);o.d2=st();
      CAMP2.done=all3.concat(['f2','f4','f1']);o.d3=st();o.next3=camp2Next();
      CAMP2.done=all3.concat(['f2','f4','f1','f5']);o.d4=st();o.valid=camp2Valid(CAMP2);
      CAMP2=null;CAMP2ACTS=real;return o;}""".replace('PP_MIS_SAVE=', ''))
    print('  ', f)
    check(f['ok'][0] == 0 and f['ok'][1] == {'need': 3, 'final': 'f5'}, 'misBuild: platné free {need:3, final:f5} se uloží do dějství')
    check(all(x[0] == 1 and x[1] is None for x in f['bad']), 'misBuild: neplatné free (need ≥ počtu, 0, neznámé final, ne celé číslo, ne objekt) = varování a dějství bez free (%s)' % f['bad'])
    check(f['locked'] == ['lock'] * 5 and f['open'] == ['open', 'open', 'open', 'open', 'lock'] and f['next'] == 'f1', 'volné dějství: po předchozím dějství jsou všechny mise kromě finále otevřené, finále zamčené (%s)' % f['open'])
    check(f['d1'] == ['open', 'done', 'open', 'open', 'lock'] and f['d2'] == ['open', 'done', 'open', 'done', 'lock'], 'volné dějství: libovolné pořadí, finále zamčené pod N splněnými (%s, %s)' % (f['d1'], f['d2']))
    check(f['d3'][4] == 'open' and f['next3'] == 'f3' and f['d4'][4] == 'done' and f['valid'], 'finále se odemkne po 3 splněných z 4 (%s), postup platný' % f['d3'])
    ctx.close()


# ---------- b) mapa kampaně ----------
def mapa(b):
    print('b) mapa kampaně: Praha 12 a schématická mapa celé Prahy')
    ctx, pg = menu_page(b)
    pg.evaluate("""()=>{const all3=CAMP2ACTS.slice(0,3).reduce((a,x)=>a.concat(x.ids),[]);CAMP2=camp2New('pra');CAMP2.done=all3.slice();camp2Save();campSync();C2SEL=null;C2VIEW=null;}""")
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=camp]').click()}")
    wait_js(pg, "document.querySelector('#mb .cmap')", 60)
    r = pg.evaluate("""()=>({view:C2VIEW,sel:C2SEL,mk:[...document.querySelectorAll('#mb .cmk')].map(m=>m.dataset.cmk),tabs:[...document.querySelectorAll('#mb [data-cmv]')].map(t=>t.dataset.cmv),
      sch:!!document.querySelector('#mb .cmap.sch'),det:document.getElementById('cmd').textContent.slice(0,120)})""")
    print('  ', r)
    check(r['view'] == 'w' and r['sel'] == 'd_pruzkum' and r['sch'] and r['mk'] == IDS + ['s_vysilac', 's_vitkov', 's_muzeum', 's_orloj', 's_karluv', 's_hrad'] and r['tabs'] == ['o', 'w'], 'po Dějství III se otevře schématická mapa celé Prahy s misemi Dějství IV a V a záložkami (%s)' % r['mk'])
    check('Průzkum trasy D' in r['det'], 'detail vybrané mise: %s' % r['det'])
    wait_js(pg, "document.querySelectorAll('#mb .cmap path.sec').length>0", 60)
    n = pg.evaluate("()=>document.querySelectorAll('#mb .cmap path.sec').length")
    check(n >= 3, 'na schématu jsou obrysy sektorů Tažení (%d)' % n)
    pg.screenshot(path=os.path.join(OUT, 'mapa_cela_praha.png'))
    # výběr mise, záložka Praha 12
    pg.evaluate("()=>document.querySelector('#mb [data-cmk=d_krc]').click()")
    s = pg.evaluate("()=>({sel:C2SEL,det:document.getElementById('cmd').textContent.slice(0,120)})")
    check(s['sel'] == 'd_krc' and 'Výpad' in s['det'], 'klik na bod mise vybere ji a ukáže detail zamčené mise (%s)' % s['det'])
    pg.evaluate("()=>document.querySelector('#mb [data-cmv=o]').click()")
    r2 = pg.evaluate("""()=>({view:C2VIEW,mk:document.querySelectorAll('#mb .cmk').length,sch:!!document.querySelector('#mb .cmap.sch'),img:!!document.querySelector('#mb .cmimg'),sel:C2SEL,
      ls:(()=>{C2SUB='list';renderCamp();const n=document.querySelectorAll('#mb .cml li').length;C2SUB='map';renderCamp();return n;})()})""")
    print('  ', r2)
    check(r2['view'] == 'o' and not r2['sch'] and r2['img'] and r2['mk'] >= 10 and r2['ls'] >= 22, 'záložka Praha 12: ortofoto a body Dějství I–III (%d), záložní seznam všech misí (%d)' % (r2['mk'], r2['ls']))
    pg.screenshot(path=os.path.join(OUT, 'mapa_praha12.png'))
    # bez dokončeného Dějství III: výchozí pohled je Praha 12, mapa nespadne
    pg.evaluate("""()=>{CAMP2=camp2New('pra');camp2Save();campSync();C2SEL=null;C2VIEW=null;renderCamp();}""")
    r3 = pg.evaluate("()=>({view:C2VIEW,sch:!!document.querySelector('#mb .cmap.sch'),mk:document.querySelectorAll('#mb .cmk').length})")
    check(r3['view'] == 'o' and not r3['sch'] and r3['mk'] >= 10, 'nová kampaň: výchozí pohled Praha 12, mapa se vykreslí (%s)' % r3)
    pg.evaluate("()=>{try{localStorage.removeItem('pp_camp2')}catch(e){}}")
    ctx.close()


# ---------- c) mise ----------
BOT = r"""()=>{window.__bot=function(d){
  const g=window.__game;let i=0,last=null,lastT=-1e9,mT=-1e9;const W=d.solve||[],t0=g.tickNo;
  const inf=['soldier','rocket','medic','engi','sniper'];
  const ids=(who)=>g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&(who==='all'||e.mk===who||e.mg===who)).map(e=>e.id);
  const send=(s)=>{const u=ids(s[1]);if(u.length)g.issueCmd({c:s[0]==='move'?'mv':'am',ids:u,x:misLX(s[2],s[3]),z:misLZ(s[2],s[3])});};
  const ent=(n)=>{const S=MET.S.find(q=>q.name===n&&q.eis.length);return S?MET.E[S.eis[0]]:null;};
  const ok=(s)=>{const m=g.mis;if(!m)return false;if(s[1]==='obj')return m.o[s[2]]===2;if(s[1]==='time')return g.tickNo-t0>=s[2]*30;if(s[1]==='end')return g.state!=='play';return false;};
  return {tick:()=>{if(!g.mis||g.state!=='play')return;const t=g.tickNo;
    while(i<W.length){const s=W[i];
      if(s[0]==='amove'||s[0]==='move'){last=s;lastT=t;send(s);i++;continue;}
      if(s[0]==='metro'){const A=ent(s[2]),B=ent(s[3]);if(t-mT>=150&&A&&B&&MET.mv[0]<4&&MET.G.length===0){mT=t;
          const u=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&!e.hero&&inf.indexOf(e.type)>=0&&e.order&&e.order.type!=='metro').map(e=>e.id);
          if(u.length)g.issueCmd({c:'mt',ids:u,a:A.i,b:B.i});}
        i++;continue;}
      if(s[0]==='wait'){if(ok(s)){i++;continue;}
        if(W[i-1]&&W[i-1][0]==='metro'){const pm=W[i-1];const A=ent(pm[2]),B=ent(pm[3]);if(t-mT>=300&&A&&B&&MET.mv[0]<4&&MET.G.length===0){mT=t;
          const u=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&!e.hero&&inf.indexOf(e.type)>=0).map(e=>e.id);if(u.length)g.issueCmd({c:'mt',ids:u,a:A.i,b:B.i});}}
        else if(last&&t-lastT>=450){lastT=t;send(last);}
        return;}
      i++;}},get i(){return i;}};};return 1;}"""


# pp_camp2 = postup staré hry Prahy 12 (smazaná, hráči ho mají v localStorage): hra ho jednou importuje, ale nesmí do něj zapsat ani ho smazat (vlastní klíče pp2_camp2*)
ROOT_C2 = json.dumps({'v': 2, 'fac': 'pra', 'done': ['c0', 'c1', 'vysadek'], 'choice': {}, 'squad': [], 'hero': {'lvl': 2, 'xp': 100, 'pts': 1, 'tree': [], 'gear': [0, 0, 0], 'kills': 1}, 't': 1000})
SEED_ROOT = ("try{if(!sessionStorage.getItem('t_rc2')){sessionStorage.setItem('t_rc2','1');localStorage.setItem('pp_'+'camp2',%s);}}catch(e){}" % json.dumps(ROOT_C2))


def mise(b, mid):
    print('c) mise %s' % mid)
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': mid, 'auto': 1})
    ctx, pg = page(b, url, 'window.__simSeed=%d;' % smoke.SEED + SEED_ROOT)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id===%s" % json.dumps(mid), 500)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.evaluate(BOT)
    geo = pg.evaluate("""()=>{const g=window.__game,d=g.mis.d,P=[];
      (function walk(v,k,path){if(!v||typeof v!=='object')return;
        if(Array.isArray(v)){if((k==='hero')&&typeof v[0]==='number'){P.push(['hero',v[0],v[1]]);return;}
          if(k==='units'){v.forEach(u=>P.push([path+u[0]+(u[4]||''),u[2],u[3]]));return;}
          if(k==='pts'){v.forEach((q,i)=>P.push([path+'pt'+i,q[0],q[1]]));return;}
          if(k==='solve')return;
          v.forEach(q=>walk(q,'',path));return;}
        if(typeof v.x==='number'&&typeof v.z==='number')P.push([path+(v.id||v.a||v.t||'x'),v.x,v.z]);
        for(const kk in v)if(Object.prototype.hasOwnProperty.call(v,kk))walk(v[kk],kk,path+(v.id?v.id+'.':''));})(d,'','');
      const lim=HALF-40,bad=P.filter(q=>!(Math.abs(misLX(q[1],q[2]))<lim&&Math.abs(misLZ(q[1],q[2]))<lim)).map(q=>q[0]+':'+Math.round(misLX(q[1],q[2]))+','+Math.round(misLZ(q[1],q[2])));
      const own=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b),foe=g.ents.filter(e=>!e.dead&&e.team===1&&!e.b);
      // jednotky nesmí stát mimo výsek ani ve vodě / v budově (spawn je přesunul na volné místo): poloha vůči plánované
      const shift=[],PU=d.start.units.concat(d.start.hero?[['hero',0,d.start.hero[0],d.start.hero[1]]]:[]),cnt=(t,ty)=>g.ents.filter(q=>!q.dead&&q.team===t&&!q.b&&q.type===ty).length;
      PU.forEach(u=>{if(u[6]||u[7]||(d.dif&&u[1]===1))return;   // posádka v budově a jednotky podle obtížnosti nejsou v ents na plánovaném místě, u nepřítele s `dif` se kopie a padlé originály nedají spárovat
        const px=misLX(u[2],u[3]),pz=misLZ(u[2],u[3]);
        if(cnt(u[1],u[0])<PU.filter(q=>q[0]===u[0]&&q[1]===u[1]).length)return;   // některá jednotka toho typu už padla (boj hned po startu, než se hra zastaví): poloha se nedá přiřadit
        const e=g.ents.filter(q=>!q.dead&&q.team===u[1]&&!q.b&&q.type===u[0]).sort((a,c)=>Math.hypot(a.x-px,a.z-pz)-Math.hypot(c.x-px,c.z-pz))[0];if(e&&Math.hypot(e.x-px,e.z-pz)>60)shift.push(u[0]+u[1]+':'+Math.round(Math.hypot(e.x-px,e.z-pz)));});
      return {n:P.length,bad:bad,win:[WOX,WOZ,HALF],own:own.length,foe:foe.length,hero:own.some(e=>e.hero),base:g.ents.filter(e=>e.team===0&&e.b).length,shift:shift,
        zone:(d.obj.find(o=>o.t==='zone')||{}).z||null,zon:d.zones?ZON.on:null,met:MET.on,dOn:MET.dOn,brg:BRG.on,
        zown:d.zones?ZONES.filter(Z=>d.obj.some(o=>o.z===Z.id)).map(Z=>Z.id+':'+Z.own):null,date:d.date||null,fog:d.fog||null,
        nb:d.bridges?BRG.list.filter(B=>Math.hypot(B.x-misLX(1508,-8487),B.z-misLZ(1508,-8487))<250).map(B=>B.name):null,
        ents:MET.on&&d.metro?MET.S.filter(S=>S.eis.length).map(S=>S.name):null};}""")
    print('  start:', geo)
    check(geo['n'] >= 12 and not geo['bad'], 'všech %d bodů mise (jednotky, spawn, cíle, hlídky) leží uvnitř výseku %s (mimo: %s)' % (geo['n'], geo['win'], geo['bad']))
    check(geo['own'] >= 4 and geo['hero'] and geo['base'] == 0 and geo['foe'] >= 6, 'start: naši %d s velitelem bez základny, nepřítel %d' % (geo['own'], geo['foe']))
    check(not geo['shift'], 'jednotky stojí do 60 m od plánu (jinak je spawn přesunul: %s)' % geo['shift'])
    d = pg.evaluate("()=>window.__game.mis.d")
    if d.get('zones'):
        check(geo['zon'] and all(z.endswith(':1') for z in geo['zown']), 'zóna %s drží Syndikát (tým 1) bez ohledu na frakci (%s)' % (geo['zone'], geo['zown']))
    if d.get('metro'):
        check(geo['met'] and geo['dOn'] and 'Nové Dvory' in geo['ents'] and 'Pankrác' in geo['ents'], 'trasa D načtená, stanice Nové Dvory a Pankrác mají vstup ve výřezu (%s)' % geo['ents'])
    if d.get('metroD') and not d.get('metro'):
        check(geo['dOn'], 'trasa D je ve hře (metroD)')
    if d.get('bridges'):
        check(geo['brg'] and geo['nb'] and any('Nusel' in (n or '') for n in geo['nb']), 'Nuselský most je ve výseku (%s)' % geo['nb'])
    # snímek startu (briefing = banner + panel úkolů)
    pg.evaluate("""()=>{const g=window.__game,u=g.ents.find(e=>!e.dead&&e.team===0&&e.type==='hero')||g.ents.find(e=>!e.dead&&e.team===0&&!e.b);
      if(u){g.cam.x=u.x;g.cam.z=u.z+20;g.cam.dist=260;}}""")
    pg.wait_for_timeout(900)
    pg.screenshot(path=os.path.join(OUT, '%s_start.png' % mid))
    pg.evaluate("()=>{window.__b=window.__bot(window.__game.mis.d)}")
    t0 = time.time()
    res = None
    for k in range(120):   # nejvýš 120 × 10 s herního času
        res = pg.evaluate("""()=>{const g=window.__game;for(let q=0;q<300&&g.state==='play';q++){window.__b.tick();g.step(1/30,1);}
          const m=g.mis;return {st:g.state,t:Math.round(g.time),o:m?Object.assign({},m.o):null,p:m?Object.assign({},m.p):null,own:g.ents.filter(e=>!e.dead&&e.team===0&&!e.b).length,
            foe:g.ents.filter(e=>!e.dead&&e.team===1&&!e.b).length,bi:window.__b.i,al:m?m.al:null,mv:MET.mv[0],log:RADLOG.slice(-3)}}""")
        if k % 3 == 0 or res['st'] != 'play':
            print('  ', res)
        if res['st'] != 'play':
            break
        if k == 4:
            pg.screenshot(path=os.path.join(OUT, '%s_boj.png' % mid))
    fin = pg.evaluate("()=>({st:window.__game.state,mt:document.getElementById('mt').textContent,log:RADLOG.slice(),hp:window.__game.ents.filter(e=>!e.dead&&e.team===0&&e.hero).map(e=>Math.round(e.hp/e.maxhp*100)),foe:window.__game.ents.filter(e=>!e.dead&&e.team===1&&!e.b).map(e=>[e.type,e.mk,Math.round(e.x+WOX),Math.round(e.z+WOZ),e.order&&e.order.type])})")
    print('  konec:', fin, '%.0f s reálně' % (time.time() - t0))
    check(fin['st'] == 'over' and 'Vítězství' in fin['mt'], 'bot dohrál misi %s (vítězství, herní čas %s s, %d vlastních jednotek naživu)' % (mid, res['t'], res['own']))
    check('vyhra' in fin['log'] and fin['log'][0] == 'start', 'rádio: úvodní a závěrečná hláška (%s)' % fin['log'])
    pg.screenshot(path=os.path.join(OUT, '%s_konec.png' % mid))
    kk = pg.evaluate("()=>({root:localStorage.getItem('pp_'+'camp2'),own:localStorage.getItem('pp2_camp2'),x:localStorage.getItem('pp2_camp2x')})")
    check(kk['root'] == ROOT_C2, 'po dohrání %s zůstal pp_camp2 kořenové hry beze změny (bajt po bajtu)' % mid)
    check(kk['own'] is not None and 'c0' in json.loads(kk['own'])['done'] and kk['x'] == '1', 'postup beta2 je v pp2_camp2 (import z pp_camp2 proběhl jednou, pp2_camp2x=1)')   # mise spuštěná přes #boot výhru do kampaně nezapisuje
    ctx.close()


def oddeleni(b):
    print('e) oddělené uložení kampaně: jednorázový import z pp_camp2, kořenový klíč se nemění ani nemaže')
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'})
    ctx, pg = page(b, url, SEED_ROOT)
    wait_js(pg, "document.getElementById('go').disabled===false", 240)
    q = "()=>({root:localStorage.getItem('pp_'+'camp2'),rootx:localStorage.getItem('pp_'+'camp2x'),own:localStorage.getItem('pp2_camp2'),x:localStorage.getItem('pp2_camp2x'),bad:localStorage.getItem('pp2_camp2_bad'),done:CAMP2&&CAMP2.done.slice()})"
    r1 = pg.evaluate(q)
    check(r1['root'] == ROOT_C2 and r1['rootx'] is None, 'start: kořenový pp_camp2 nedotčený, pp_camp2x nevznikl')
    check(r1['own'] is not None and json.loads(r1['own'])['done'] == ['c0', 'c1', 'vysadek'] and r1['x'] == '1' and r1['done'] == ['c0', 'c1', 'vysadek'], 'import z pp_camp2 do pp2_camp2 proběhl (%s)' % r1['done'])
    # smazání postupu v beta2 (creset): maže jen pp2_*, další načtení už neimportuje znovu
    pg.evaluate("()=>{CAMP2=null;localStorage.removeItem('pp2_camp2');camp2Load();}")
    r2 = pg.evaluate(q)
    check(r2['root'] == ROOT_C2 and r2['own'] is None and r2['done'] is None, 'po smazání pp2_camp2 se nic neimportuje podruhé, pp_camp2 zůstává')
    ctx.close()


def nusle_pad(b):
    print('d) Nuselský most nesmí padnout: zřícení = prohra mise (spouštěč bridgeDown)')
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 'd_nusle', 'auto': 1})
    ctx, pg = page(b, url, 'window.__simSeed=%d;' % smoke.SEED)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id==='d_nusle'", 500)
    r = pg.evaluate("""()=>{const g=window.__game;g.paused=true;g.step(1/30,60);const o={before:g.state,f:Object.assign({},g.mis.f)};
      const B=brgNear(misLX(1508,-8487),misLZ(1508,-8487),200);o.name=B&&B.name;brgDie(B,1,true);
      g.step(1/30,60);o.after=g.state;o.mt=document.getElementById('mt').textContent;o.log=RADLOG.slice();o.t3=g.mis.f.t3;return o;}""")
    print('  ', r)
    check(r['before'] == 'play' and not r['f'].get('t3') and r['after'] == 'over' and 'Vítězství' not in r['mt'] and 'most' in r['log'] and r['t3'] == 1, 'zřícený %s: hláška a prohra mise (%s)' % (r['name'], r['mt']))
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        if ONLY in ('', 'stav'):
            stav(b)
        if ONLY in ('', 'mapa'):
            mapa(b)
        for mid in IDS:
            if ONLY in ('', 'mise', mid):
                mise(b, mid)
        if ONLY in ('', 'odd'):
            oddeleni(b)
        if ONLY in ('', 'mise', 'pad', 'd_nusle'):
            nusle_pad(b)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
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
