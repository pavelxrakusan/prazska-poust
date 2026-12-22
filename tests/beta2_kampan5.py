"""Beta2: Dějství V – Srdce Prahy (mise-5.js, act 5, volné pořadí). Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_kampan5.py [--only stav|mapa|mise|<id mise>]

Kontroly:
  a) stav: Dějství V v CAMP2ACTS (6 misí, free {need:3, final:s_hrad}), misCheck, zóny a w2 souřadnice, odemykání: pět misí otevřených najednou
     po Dějství IV (zamčené dřív), Hrad zamčený do 3 hotových z 5, libovolné pořadí, platnost postupu, Orloj = pět odbití po 62,5 s v datech;
  b) mapa kampaně: po Dějství IV jsou všech 11 w2 bodů na schématu, Dějství V má 5 otevřených bodů a zamčený Hrad, snímek briefingu každé mise
     (detail v mapě) do tests/out/kampan5/;
  c) každá mise: start (výsek obsahuje všechny body, naši s velitelem, zóna drží Syndikát), bot podle solve ji dohraje; snímky startu a bitvy.
Využívá funkce z beta2_kampan4.py (stránka, bot, kontroly startu).
"""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beta2_kampan4 as K
import smoke
from smoke import ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'kampan5')
os.makedirs(OUT, exist_ok=True)
K.OUT = OUT
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
IDS5 = ['s_vysilac', 's_vitkov', 's_muzeum', 's_orloj', 's_karluv', 's_hrad']
check = K.check


def stav(b):
    print('a) Dějství V: data, volné pořadí, odemykání')
    ctx, pg = K.menu_page(b)
    r = pg.evaluate("""()=>{const A=CAMP2ACTS,o={n:A.length,a5:A[4]&&A[4].ids,free:A[4]&&A[4].free,err:!!window.PP_MISERR};
      const L=MISD.filter(m=>m.act===5);o.chk=L.map(m=>misCheck(m).join(';'));
      o.w2=L.every(m=>m.w2===true&&m.win&&m.zones===true&&m.zo&&m.solve&&m.solve.length&&m.b&&m.n&&Array.isArray(m.dif)&&m.dif.length===3);
      o.zones=L.map(m=>Object.keys(m.zo)[0]);
      const orl=MISD.find(m=>m.id==='s_orloj');o.orl=orl.trig.filter(t=>/^h\\d$/.test(t.id)).map(t=>t.when.T);o.dl=DAYLEN/24;o.tod=orl.tod;o.hod=orl.trig.filter(t=>/^h\\d$/.test(t.id)).map(t=>(orl.tod+t.when.T/DAYLEN)*24).every(h=>Math.abs(h-Math.round(h))<1e-9);
      const pl=orl.obj.find(x=>x.id==='posl');o.pT=pl.T;o.trg=pl.T>=DAYLEN/24&&orl.trig.some(t=>t.when.t==='trig'&&t.when.id==='h4'&&t.do.some(a=>a.a==='obj'&&a.id==='posl'))&&orl.trig.some(t=>t.when.t==='all'&&t.when.w.some(q=>q.t==='trig'&&q.id==='h4')&&t.do.some(a=>a.a==='lose'));
      const hr=MISD.find(m=>m.id==='s_hrad');o.hr=hr.obj.map(x=>x.id);
      return o;}""")
    print('  ', r)
    check(r['n'] == 5 and r['a5'] == IDS5 and r['free'] == {'need': 3, 'final': 's_hrad'} and not r['err'], 'CAMP2ACTS: páté dějství = %s, free {need:3, final:s_hrad}, bez PP_MISERR' % r['a5'])
    check(all(c == '' for c in r['chk']) and r['w2'], 'misCheck všech 6 misí bez chyb; w2, win, zones, zo, dif, solve a briefing')
    check(r['zones'] == ['zizkov_vysilac', 'vitkov', 'narodni_muzeum', 'staromestske_namesti', 'karluv_most', 'prazsky_hrad'], 'mise drží zóny dominant: %s' % r['zones'])
    check(r['orl'] == [62.5 * i for i in range(1, 5)] and abs(r['dl'] - 62.5) < 1e-9, 'Orloj: odbití každých DAYLEN/24 = %s s (%s)' % (r['dl'], r['orl']))
    check(r['hod'] and r['trg'], 'Orloj: start v 8:00 (tod %.4f), všechna odbití h1–h4 padnou na celé herní hodiny %s; poslední hodina (úkol posl %s s) navázaná na spouštěč h4, prohra na h4' % (r['tod'], r['hod'], r['pT']))
    check(r['hr'] == ['zl', 'kat', 'nad', 'dobyt'], 'Hrad: Zlatá ulička, katedrála, 2. nádvoří, pak zóna Hradu (%s)' % r['hr'])
    u = pg.evaluate("""()=>{const o={},st=ids=>ids.map(i=>camp2St(i)),V=IDS5;
      const pre=CAMP2ACTS.slice(0,4).reduce((a,x)=>a.concat(x.ids),[]);
      CAMP2=camp2New('pra');o.fresh=st(V);
      CAMP2.done=pre.slice(0,pre.length-1);o.almost=st(V);
      CAMP2.done=pre.slice();o.open=st(V);o.next=camp2Next();o.valid=camp2Valid(CAMP2);
      CAMP2.done=pre.concat(['s_karluv']);o.d1=st(V);
      CAMP2.done=pre.concat(['s_karluv','s_orloj']);o.d2=st(V);
      CAMP2.done=pre.concat(['s_karluv','s_orloj','s_vitkov']);o.d3=st(V);o.next3=camp2Next();o.valid3=camp2Valid(CAMP2);
      CAMP2.done=pre.concat(['s_karluv','s_orloj','s_vitkov','s_hrad']);o.hrad=st(V);o.valid4=camp2Valid(CAMP2);
      CAMP2.done=pre.concat(V);o.fin=camp2Next();o.validAll=camp2Valid(CAMP2);
      CAMP2=null;return o;}""".replace('IDS5', json.dumps(IDS5)))
    print('  ', u)
    check(u['fresh'] == ['lock'] * 6 and u['almost'] == ['lock'] * 6, 'Dějství V je zamčené, dokud není hotové celé Dějství IV')
    check(u['open'] == ['open'] * 5 + ['lock'] and u['next'] == 's_vysilac' and u['valid'], 'po Dějství IV je pět misí otevřených najednou, Hrad zamčený (%s)' % u['open'])
    check(u['d1'] == ['open', 'open', 'open', 'open', 'done', 'lock'] and u['d2'] == ['open', 'open', 'open', 'done', 'done', 'lock'], 'libovolné pořadí: hotové mise se označí, Hrad zůstane zamčený pod třemi (%s)' % u['d2'])
    check(u['d3'] == ['open', 'done', 'open', 'done', 'done', 'open'] and u['valid3'] and u['hrad'][5] == 'done' and u['valid4'], 'po třech hotových z pěti se odemkne Hrad a postup platí (%s)' % u['d3'])
    check(u['fin'] is None and u['validAll'], 'po všech šesti kampaň končí (další mise %s), postup platí' % u['fin'])
    # uložený postup se čtyřmi hotovými dějstvími (JSON v localStorage, jako ho zapsala hra) se načte, projde camp2Valid a nabídne s_vysilac
    sv = pg.evaluate("""()=>{const pre=CAMP2ACTS.slice(0,4).reduce((a,x)=>a.concat(x.ids),[]);
      CAMP2=camp2New('pra');CAMP2.done=pre.slice();const raw=JSON.stringify(CAMP2);CAMP2=null;
      localStorage.setItem('pp2_camp2',raw);camp2Load();
      const o={ld:!!CAMP2,valid:!!CAMP2&&camp2Valid(CAMP2),n:CAMP2?CAMP2.done.length:0,pre:pre.length,st:IDS5.map(camp2St),next:camp2Next(),bad:localStorage.getItem('pp2_camp2_bad')};
      CAMP2=null;localStorage.removeItem('pp2_camp2');return o;}""".replace('IDS5', json.dumps(IDS5)))
    print('  ', sv)
    check(sv['ld'] and sv['valid'] and sv['n'] == sv['pre'] and sv['bad'] is None, 'uložený postup se 4 dokončenými dějstvími (%d misí) se načte a projde camp2Valid' % sv['pre'])
    check(sv['st'] == ['open'] * 5 + ['lock'] and sv['next'] == 's_vysilac', 'po načtení uloženého postupu je s_vysilac otevřený (další mise %s), Hrad zamčený (%s)' % (sv['next'], sv['st']))
    ctx.close()


MOST_JS = """()=>{const g=window.__game;g.paused=true;misClear(1);
  const X=misLX(167.3,-11110.6),Z=misLZ(167.3,-11110.6),BX=misLX(418,-10996),BZ=misLZ(418,-10996);
  const own=g.ents.filter(e=>!e.dead&&e.team===0&&!e.b&&!e.def.air),veh=own.filter(e=>e.def.veh),inf=own.filter(e=>!e.def.veh);
  execCmd(0,{c:'mv',ids:own.map(e=>e.id),x:X,z:Z});
  const onB={},arr={};let s=0;
  for(;s<400&&g.state==='play';s++){for(let q=0;q<30;q++)g.step(1/30,1);if(s%5===0)misClear(1);
    own.forEach(e=>{if(e.dead)return;if(Math.hypot(e.x-BX,e.z-BZ)<=40)onB[e.id]=1;if(!arr[e.id]&&Math.hypot(e.x-X,e.z-Z)<=90)arr[e.id]=Math.round(g.time);});
    if(own.every(e=>arr[e.id]||e.dead))break;}
  return {veh:veh.map(e=>e.type),inf:inf.length,vehOn:veh.filter(e=>onB[e.id]).length,infOn:inf.filter(e=>onB[e.id]).length,vehArr:veh.filter(e=>arr[e.id]).length,infArr:inf.filter(e=>arr[e.id]).length,
    dead:own.filter(e=>e.dead).length,t:s*30,vehs:(()=>{const d=g.mis.d,L=(d.start.units||[]).slice();(d.trig||[]).forEach(t=>(t.do||[]).forEach(a=>{if(a.a==='spawn')L.push(...(a.units||[]));}));return L.filter(u=>DEF[u[0]]&&(DEF[u[0]].veh||DEF[u[0]].air)).map(u=>u[0]);})()};}"""


def most(b):
    print('b2) Karlův most: naše pěchota přejde most k Malostranské věži, vozidla po něm nejedou')
    url = K.BASE + K.TEST.replace(os.sep, '/') + K.boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 's_karluv', 'auto': 1})
    ctx, pg = K.page(b, url, 'window.__simSeed=%d;' % smoke.SEED)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id==='s_karluv'", 500)
    r = pg.evaluate(MOST_JS)
    print('  ', r)
    check(r['infOn'] > 0 and r['infArr'] == r['inf'], 'Karlův most: pěchota byla na mostě (%d z %d) a došla k Malostranské věži (%d z %d)' % (r['infOn'], r['inf'], r['infArr'], r['inf']))
    check(not r['veh'] and not r['vehs'], 'Karlův most je jen pro pěší (vozidla po něm nejedou, zjištěno měřením): mise nemá žádná vozidla ani na startu, ani ve spawnech (%s %s)' % (r['veh'], r['vehs']))
    ctx.close()


def mapa(b):
    print('b) mapa kampaně: body Dějství V a snímky briefingů')
    ctx, pg = K.menu_page(b)
    pg.evaluate("""()=>{const pre=CAMP2ACTS.slice(0,4).reduce((a,x)=>a.concat(x.ids),[]);CAMP2=camp2New('pra');CAMP2.done=pre.slice();camp2Save();campSync();C2SEL=null;C2VIEW=null;}""")
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=camp]').click()}")
    wait_js(pg, "document.querySelector('#mb .cmap')", 60)
    r = pg.evaluate("""()=>({view:C2VIEW,sel:C2SEL,sch:!!document.querySelector('#mb .cmap.sch'),
      mk:[...document.querySelectorAll('#mb .cmk')].map(m=>[m.dataset.cmk,m.className.replace('cmk ','').replace(' sel','')])})""")
    print('  ', r)
    d = dict(r['mk'])
    check(r['view'] == 'w' and r['sch'] and r['sel'] == 's_vysilac', 'po Dějství IV se otevře schématická mapa a vybere první mise Dějství V (%s)' % r['sel'])
    check(len(d) == 11 and all(d[i] in ('op', 'open', 'next') for i in IDS5[:5]) and d['s_hrad'] in ('lock', 'lk'), 'na mapě jsou body obou dějství, pět misí V je otevřených, Hrad zamčený (%s)' % d)
    wait_js(pg, "document.querySelectorAll('#mb .cmap path.sec').length>0", 60)
    for mid in IDS5:
        pg.evaluate("(id)=>document.querySelector('#mb [data-cmk='+id+']').click()", mid)
        det = pg.evaluate("()=>document.getElementById('cmd').textContent")
        nm = pg.evaluate("(id)=>camp2Def(id).n", mid)
        check(nm in det and (len(det) > 120 or (mid == 's_hrad' and 'zamčen' in det)), 'detail mise %s ukazuje briefing (zamčený Hrad jen název a stav) (%d znaků)' % (mid, len(det)))
        pg.screenshot(path=os.path.join(OUT, 'briefing_%s.png' % mid))
    pg.screenshot(path=os.path.join(OUT, 'mapa_cela_praha.png'))
    pg.evaluate("""()=>{const pre=CAMP2ACTS.slice(0,4).reduce((a,x)=>a.concat(x.ids),[]);CAMP2.done=pre.concat(['s_vitkov','s_orloj','s_karluv']);renderCamp();
      document.querySelector('#mb [data-cmk=s_hrad]').click();}""")
    det = pg.evaluate("()=>document.getElementById('cmd').textContent")
    check('Pražský hrad' in det and len(det) > 120, 'po třech hotových misích se Hrad odemkne a detail ukáže briefing (%d znaků)' % len(det))
    pg.screenshot(path=os.path.join(OUT, 'briefing_s_hrad_odemceny.png'))
    pg.evaluate("()=>{CAMP2=camp2New('pra');camp2Save();}")
    pg.evaluate("()=>{try{localStorage.removeItem('pp2_camp2')}catch(e){}}")
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        if ONLY in ('', 'stav'):
            stav(b)
        if ONLY in ('', 'mapa'):
            mapa(b)
        if ONLY in ('', 'most', 's_karluv'):
            most(b)
        for mid in IDS5:
            if ONLY in ('', 'mise', mid):
                K.mise(b, mid)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', K.errs[:8])
    K.ok &= not K.errs


def main():
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    for f in K.FAILS:
        print('SELHALA KONTROLA:', f)
    print('VÝSLEDEK:', 'OK' if K.ok else 'SELHALO')
    sys.exit(0 if K.ok else 1)


if __name__ == '__main__':
    main()
