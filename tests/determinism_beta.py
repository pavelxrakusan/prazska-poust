"""Beta: test determinismu simulace (lockstep multiplayer, fáze 8, úkol 1). Jen beta/index.html.

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/determinism_beta.py
    ... python tests/determinism_beta.py --same        # kontrola testu: dva běhy se stejnou kadencí a kvalitou MUSÍ dát stejný otisk

Postup: stejné semínko, rychlá bitva, 300 s herního času, stejné povely i zásahy ve stejném ČÍSLE TICKU.
  běh A: snímky po 1000/60 ms (60 fps), pp_q=high
  běh B: snímky po 1000/30 ms (30 fps), pp_q=low
Čas řídí virtuální hodiny (tools/trailer/clock.js: requestAnimationFrame / performance.now / Date.now
řídí skript, jedno volání __pump(dt) = přesně jeden snímek hry). Playwright page.clock by při kroku
33 ms spustil 2 snímky rAF, proto stejná fronta rAF jako u trailerů.

Povely a kontrolní otisky se neprovádějí po snímku, ale uvnitř simulačního ticku: háček v testovací kopii
stránky (EXTRA, stejný mechanismus jako ve smoke.py) obalí globální simTick a po každém ticku zavolá
plán podle čísla ticku Math.round(time/TICK). Při 30 fps a 60 fps tak padnou na stejný tick.
Plán (herní čas): 5 s útok + kasárna, 8 s silo hráče, 10 s hrdina hráče a nepřítele (+ dovednosti, AI hrdiny),
od 8 s každých 30 s červ (nextWorm), od 15 s každých 20 s vynucené počasí (WX.next), od 15 s každých 30 s
schopnosti hrdiny hráče, od 20 s každých 25 s salva ze sila, ve 100 s atomovka, ve 40 s ústup + výroba.
Pokrytí (kolikrát se co skutečně stalo) se vypisuje; když některá oblast nebyla vyzkoušena, test je neplatný (kód 2).

Otisk: entity (id, typ, tým, x, z, hp; 1e-3), suroviny, čas, zničené budovy, počasí (k, r, flood; 1e-4), množství v polích
cukru, vlastníci a kapacita sektorů, hrdinové všech týmů (lvl, xp, hp), počet raket a stav červa.
Kontrolní otisky ve zvolených časech ukážou, kdy se běhy poprvé rozejdou.
Návratový kód 0 = shoda, 1 = neshoda, 2 = neplatný test (chyba v konzoli, chybí pokrytí).
Volby: --page (výchozí beta/index.html), --seed, --secs (výchozí 300), --same, --render (nevypínat vykreslování; v Dockeru velmi pomalé).
Vykreslení (renderFrame) se jinak vypíná, simulace na něm nezávisí a softwarové WebGL by tisíce snímků nestihlo.
Poznámka: virtuální performance.now je uvnitř snímku konstantní; reálný časový rozpočet cest už hra nepoužívá (PATHS_PER_TICK).
"""
import os, sys, json, hashlib, time as _time
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
smoke.EXTRA += ("get water(){return water},get fuel(){return fuel},resPay:resPay,resDeny:resDeny,validSpot:validSpot,")
DRIVER = r"""__detInstall:(window.__detInstall=function(D,secs){
  var END=Math.round(secs*30),R3=function(x){return Math.round(x*1000)/1000},R4=function(x){return Math.round(x*10000)/10000};
  var cov=D.cov={salvo:0,nuke:0,hc0:0,hc1:0,hai:0,worm:0,wxS:0,wxR:0,wxD:0,flood:0,mis:0,heroes:0},wasWorm=false;
  var oc=heroCast;heroCast=function(t,i,x,z){var ok=oc(t,i,x,z);if(ok){if(t===0)cov.hc0++;else cov.hc1++;}return ok;};
  var oa=heroAI;heroAI=function(t){cov.hai++;return oa(t);};
  var of=fireSilo;fireSilo=function(k,e,x,z){var ok=of(k,e,x,z);if(ok){if(k==='nuke')cov.nuke++;else cov.salvo++;}return ok;};
  var fp=function(){var live=ents.filter(function(e){return !e.dead;});
    var rows=live.map(function(e){return [e.id,e.type,e.team,R3(e.x),R3(e.z),R3(e.hp)];});rows.sort(function(a,b){return a[0]-b[0];});
    return {rows:rows,credits:credits.map(R3),water:water.map(R3),fuel:fuel.map(R3),time:R3(time),
      deadEnts:ents.length-live.length,bdest:BINFO.filter(function(b){return b.dead;}).length,state:state,
      wx:[R4(WX.k),R4(WX.r),R4(WX.flood),WX.target,WX.rt,WX.dt],fields:fields.map(function(f){return R3(f.amt);}),
      sectors:SECTORS.map(function(s){return [s.owner,R3(s.cap)];}),
      hero:HERO.map(function(h){var e=h.ent&&!h.ent.dead?h.ent:null;return [h.lvl,R3(h.xp),e?R3(e.hp):-1,h.rk.join(''),h.tree.length];}),
      mis:MIS.length,worm:[worm.on?1:0]};};
  var hq0=function(){return ents.find(function(e){return !e.dead&&e.team===0&&e.type==='hq';});};
  var hq1=function(){return ents.find(function(e){return !e.dead&&e.team===1&&e.type==='hq';});};
  var spot=function(type,hq,r0,r1){for(var r=r0;r<=r1;r+=10)for(var k=0;k<12;k++){var a=k*Math.PI/6,x=hq.x+Math.cos(a)*r,z=hq.z+Math.sin(a)*r;if(validSpot(0,type,x,z))return [x,z];}return null;};
  var cmd1=function(){var hq=hq0(),en=hq1(),sp=hq?spot('barracks',hq,50,140):null;
    if(sp&&!resDeny(0,'barracks')){resPay(0,'barracks');D.bar=spawn('barracks',0,sp[0],sp[1],true);}
    var us=ents.filter(function(e){return !e.dead&&e.team===0&&!e.b&&e.type!=='harv';});if(us.length&&en)formation(us,en.x,en.z,'amove');
    D.log.push('5 s: útok '+us.length+' jednotek, kasárna '+(sp?'postavena':'bez místa'));};
  var cmd2=function(){var hq=hq0();
    if(D.bar&&!D.bar.dead){setSel([D.bar]);train('soldier');train('soldier');}
    var us=ents.filter(function(e){return !e.dead&&e.team===0&&!e.b&&e.type!=='harv';});if(us.length&&hq)formation(us,hq.x+60,hq.z+60,'move');
    D.log.push('40 s: ústup '+us.length+' jednotek, výroba pěšáků');};
  var mkSilo=function(){var hq=hq0(),sp=hq?spot('silo',hq,40,160):null;
    if(sp){D.silo=spawn('silo',0,sp[0],sp[1]);D.silo.cdN=0;D.silo.cdS=0;}D.log.push('8 s: silo '+(sp?'postaveno':'bez místa'));};
  var mkHeroes=function(){var hq=hq0(),en=hq1();
    if(hq&&!HERO[0].rec){var q=findFree(hq.x+26,hq.z+30,4,80);spawn('hero',0,q[0],q[1]);}
    if(hq&&!HERO[1].rec){var q1=findFree(hq.x+90,hq.z+90,4,80);spawn('hero',1,q1[0],q1[1]);}
    heroXP(0,5000);heroXP(1,5000);heroAISpend(0);heroAISpend(1);cov.heroes=(heroOf(0)?1:0)+(heroOf(1)?2:0);
    D.log.push('10 s: hrdinové (hráč '+(heroOf(0)?'ano':'ne')+', nepřítel '+(heroOf(1)?'ano':'ne')+')');};
  var nearestFoe=function(e){var b=null,bd=1e18;ents.forEach(function(u){if(u.dead||u.team===e.team||u.osm)return;var d=Math.hypot(u.x-e.x,u.z-e.z);if(d<bd){bd=d;b=u;}});return b;};
  var castHero=function(){var e=heroOf(0);if(!e)return;var f=nearestFoe(e),x=f?f.x:e.x+25,z=f?f.z:e.z+25;for(var i=0;i<3;i++)heroCast(0,i,x,z);};
  var fireS=function(kind){var s=D.silo,en=hq1(),me=hq0();if(!s||s.dead||!en||!me)return;
    var dx=me.x-en.x,dz=me.z-en.z,d=Math.hypot(dx,dz)||1,off=kind==='nuke'?260:120;   // mimo velitelství nepřítele, ať bitva nekončí vítězstvím
    fireSilo(kind,s,en.x+dx/d*off,en.z+dz/d*off);};
  var evr=function(tk,st,per){return tk>=st*30&&(tk-st*30)%(per*30)===0;};
  var hook=function(){
    var tk=Math.round(time*30);
    if(tk===5*30)cmd1();if(tk===8*30)mkSilo();if(tk===10*30)mkHeroes();if(tk===40*30)cmd2();
    if(evr(tk,8,30)&&nextWorm>3)nextWorm=3;
    if(evr(tk,15,20)&&WX.target===0&&WX.rt===0&&WX.dt===0&&WX.next>1){var wk=D.wxN=(D.wxN||0)+1;   // střídavě: náhodný druh (1. bouře), vynucený déšť, vynucené sucho
      if(wk%3===0){WX.rt=1;WX.left=70;WX.wx=.6;WX.wz=.8;}else if(wk%3===2){WX.dt=1;WX.left=40;WX.wx=.6;WX.wz=.8;}else WX.next=1;}
    if(evr(tk,15,30))castHero();
    if(evr(tk,20,25))fireS('salvo');
    if(tk===100*30)fireS('nuke');
    if(WX.target)cov.wxS++;if(WX.rt)cov.wxR++;if(WX.dt)cov.wxD++;cov.flood=Math.max(cov.flood,R4(WX.flood));cov.mis=Math.max(cov.mis,MIS.length);
    if(worm.on&&!wasWorm)cov.worm++;wasWorm=!!worm.on;
    D.check.forEach(function(c){if(!(c in D.cp)&&tk>=Math.round(c*30))D.cp[c]=fp();});
    if(tk>=END)D.fin=1;
  };
  var os=simTick;simTick=function(dt){os(dt);if(state!=='play'){if(!D.fin){D.check.forEach(function(c){if(!(c in D.cp))D.cp[c]=fp();});D.log.push('konec hry '+R3(time)+' s: '+state);D.fin=1;}return;}if(!D.fin)hook();};
},1),"""
smoke.EXTRA += DRIVER
if '--render' not in sys.argv:   # softwarové WebGL v Dockeru by 7 200 snímků nestihlo; vykreslení simulaci neovlivňuje
    smoke.EXTRA += "__noRender:(renderFrame=function(){},1),"
from smoke import BASE, ROOT, TEST, serve
from playwright.sync_api import sync_playwright

SEED = smoke.SEED
SECS = float(sys.argv[sys.argv.index('--secs') + 1]) if '--secs' in sys.argv else 300.0
SAME = '--same' in sys.argv
CLOCK = os.path.join(ROOT, 'tools', 'trailer', 'clock.js')
CHECK = [1, 3, 10, 30, 60, 90, 150, 200, SECS]
CHECK = sorted(set(c for c in CHECK if c <= SECS))
# náhrada Math.random ze semínka (stejná jako SEED_JS ve smoke) + window.__seed pro přenastavení těsně před startem hry
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % SEED)

errs = []
COV = {}
# co musí běh skutečně vyzkoušet (jinak je test neplatný); jen pro výchozí délku
COVNEED = {'salva': lambda c: c['salvo'] > 0, 'atomovka': lambda c: c['nuke'] > 0, 'schopnosti hrdiny hráče': lambda c: c['hc0'] > 0,
           'heroAI': lambda c: c['hai'] > 0, 'červ': lambda c: c['worm'] > 0, 'bouře': lambda c: c['wxS'] > 0, 'déšť': lambda c: c['wxR'] > 0, 'sucho': lambda c: c['wxD'] > 0, 'záplava': lambda c: c['flood'] > 0,
           'hrdinové': lambda c: c['heroes'] == 3, 'rakety': lambda c: c['mis'] > 0}

BATCH_JS = """([dt,cps])=>{
  const g=window.__game,D=window.__det;
  for(let i=0;i<cps&&!D.fin;i++)window.__pump(dt);
  return {t:g.time,fin:!!D.fin,state:g.state};
}"""


def pump(pg, n=1, dt=1000 / 30):
    pg.evaluate('([n,dt])=>{for(let i=0;i<n;i++)window.__pump(dt)}', [n, dt])


def wait_pump(pg, expr, max_s=240, dt=1000 / 30):
    end = _time.time() + max_s
    while _time.time() < end:
        pump(pg, 1, dt)
        try:
            if pg.evaluate('()=>!!(' + expr + ')'):
                return
        except Exception:
            pass
        pg.wait_for_timeout(300)
        if any('pageerror' in x for x in errs):
            break
    print('chyby v konzoli:', errs[:5])
    raise TimeoutError(expr)


def play(b, name, dt, q):
    ctx = b.new_context(viewport={'width': 480, 'height': 300}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script(path=CLOCK)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}" % q)
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('%s pageerror: %s %s' % (name, e, (getattr(e, 'stack', '') or '')[:400])))
    pg.on('console', lambda m: errs.append('%s console.error: %s' % (name, m.text)) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    t0 = _time.time()
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_pump(pg, "document.getElementById('go')&&document.getElementById('go').disabled===false")
    # asynchronní glTF modely a textury se načtou před startem (jinak by se vzhled a výška budov mezi běhy lišily)
    wait_pump(pg, "Object.keys(window.__unitGlb||{}).length>0&&Object.values(window.__unitGlb||{}).every(v=>v!=='loading')&&Object.values(window.__natGlb||{}).every(v=>v!=='loading')&&Object.values(window.__propsGlb||{}).every(v=>v!=='loading')", 400)
    pump(pg, 30, 1000 / 30)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;window.__det={cp:{},check:%s,log:[],fin:0};window.__detInstall(window.__det,%s);document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}" % (SEED, SEED, json.dumps(CHECK), SECS))
    wait_pump(pg, "window.__game&&window.__game.state==='play'&&window.__game.ents.length>5", 120)
    print('  [%s] start hry po %.0f s, q=%s, dt=%.2f ms' % (name, _time.time() - t0, q, dt))
    t1 = _time.time(); last = -1  # last: poslední vypsaný 20s úsek (jen průběh)
    while True:
        r = pg.evaluate(BATCH_JS, [dt, 600])
        if int(r['t']) // 20 != last:
            last = int(r['t']) // 20
            print('  [%s] herní čas %.1f s (%.0f s reálně)' % (name, r['t'], _time.time() - t1))
        if r['fin']:
            break
    out = pg.evaluate("()=>({cp:window.__det.cp,log:window.__det.log,cov:window.__det.cov})")
    COV[name] = out['cov']
    print('  [%s] hotovo za %.0f s reálně, herní čas %.3f, stav %s; %s' % (name, _time.time() - t0, r['t'], r['state'], '; '.join(out['log'])))
    ctx.close()
    return out['cp']


def h(fp):
    return hashlib.sha256(json.dumps(fp, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def compare(ca, cb):
    """Vrátí True při shodě; vypíše první rozdíly."""
    same = True
    keys = sorted(set(ca) | set(cb), key=lambda k: float(k))
    for k in keys:
        a, b = ca.get(k), cb.get(k)
        if a is None or b is None:
            print('kontrolní bod %s s: chybí v běhu %s' % (k, 'A' if a is None else 'B')); same = False; continue
        ha, hb = h(a), h(b)
        print('kontrolní bod %5s s: A %s  B %s  %s' % (k, ha[:16], hb[:16], 'SHODA' if ha == hb else 'ROZDÍL'))
        if ha != hb:
            same = False
    first = next((k for k in keys if ca.get(k) is not None and cb.get(k) is not None and h(ca[k]) != h(cb[k])), None)
    if first is None:
        return same
    a, b = ca[first], cb[first]
    print('\nPrvní rozdíl při kontrolním bodu %s s (herní čas A %s, B %s):' % (first, a['time'], b['time']))
    for key in ('time', 'credits', 'water', 'fuel', 'bdest', 'deadEnts', 'state', 'wx', 'fields', 'sectors', 'hero', 'mis', 'worm'):
        if a[key] != b[key]:
            print('  %-9s A=%s  B=%s' % (key, a[key], b[key]))
    ra, rb = a['rows'], b['rows']
    print('  počet živých entit: A=%d  B=%d' % (len(ra), len(rb)))
    from collections import Counter
    sa, sb = Counter(tuple(r) for r in ra), Counter(tuple(r) for r in rb)
    only_a, only_b = sa - sb, sb - sa
    print('  entit s jiným otiskem: jen v A %d, jen v B %d (z %d)' % (sum(only_a.values()), sum(only_b.values()), max(len(ra), len(rb))))
    tc = Counter(r[1] + '/' + str(r[2]) for r in ra); tb = Counter(r[1] + '/' + str(r[2]) for r in rb)
    dt = {k: (tc.get(k, 0), tb.get(k, 0)) for k in set(tc) | set(tb) if tc.get(k, 0) != tb.get(k, 0)}
    if dt:
        print('  počty podle typ/tým (A, B):', dt)
    shown = 0
    for i in range(min(len(ra), len(rb))):
        if ra[i] != rb[i]:
            print('  první rozdílná entita v seřazeném seznamu, index %d:\n    A %s\n    B %s' % (i, ra[i], rb[i])); shown += 1
            if shown >= 3:
                break
    # největší odchylka polohy u entit stejného typu a týmu (seřazené podle x, z se nepáruje spolehlivě, proto nejbližší soused)
    mx = 0.0
    for r in only_a:
        c = [x for x in only_b if x[1] == r[1] and x[2] == r[2]]
        if c:
            mx = max(mx, min(((r[3] - x[3]) ** 2 + (r[4] - x[4]) ** 2) ** .5 for x in c))
    print('  největší vzdálenost entity A od nejbližší stejného typu v B (jen rozdílné entity): %.2f m' % mx)
    last = keys[-1]
    if last != first and ca.get(last) and cb.get(last):
        a, b = ca[last], cb[last]
        print('\nKonečný stav (%s s): živých entit A=%d B=%d, credits A=%s B=%s, water A=%s B=%s, fuel A=%s B=%s, zničených budov A=%s B=%s'
              % (last, len(a['rows']), len(b['rows']), a['credits'], b['credits'], a['water'], b['water'], a['fuel'], b['fuel'], a['bdest'], b['bdest']))
        ta = Counter(r[1] + '/' + str(r[2]) for r in a['rows']); tb2 = Counter(r[1] + '/' + str(r[2]) for r in b['rows'])
        print('  počty typ/tým A:', dict(sorted(ta.items())))
        print('  počty typ/tým B:', dict(sorted(tb2.items())))
    return False


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        if SAME:
            print('Režim --same: dva běhy se stejnou kadencí (60 fps) a kvalitou (high), semínko %d, %.0f s' % (SEED, SECS))
            ca = play(b, 'A', 1000 / 60, 'high')
            cb = play(b, 'A2', 1000 / 60, 'high')
        else:
            print('A: 60 fps, q=high  x  B: 30 fps, q=low, semínko %d, %.0f s' % (SEED, SECS))
            ca = play(b, 'A', 1000 / 60, 'high')
            cb = play(b, 'B', 1000 / 30, 'low')
        b.close()
    print()
    for n, c in COV.items():
        print('pokrytí [%s]: %s' % (n, ', '.join('%s=%s' % kv for kv in sorted(c.items()))))
    miss = sorted(set(k for c in COV.values() for k, need in COVNEED.items() if not need(c)))
    same = compare(ca, cb)
    print('chyby v konzoli:', errs[:5])
    if errs:
        print('VÝSLEDEK: SELHALO (chyba v konzoli, test je neplatný)'); sys.exit(2)
    if miss and SECS >= 250:
        print('VÝSLEDEK: SELHALO (test je neplatný, nevynuceno: %s)' % ', '.join(miss)); sys.exit(2)
    print('VÝSLEDEK:', 'OK, stavy se shodují' if same else 'SELHALO, stavy se rozcházejí')
    sys.exit(0 if same else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
