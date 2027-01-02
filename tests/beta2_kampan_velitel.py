"""Beta2: velitel v kampani – vylepšení (úroveň, strom dovedností, výbava, body) se přenášejí do další mise. Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_kampan_velitel.py

Scénáře (mise ze stavebnice přes #boot mis2+c2, výhra přes endGame, další mise přes camp2Play, vč. rebootu výseku):
  a) vylepšení koupená během mise + výhra -> další mise: lvl, xp, pts, tree, gear i účinky (maxhp, dmg entity velitele podle HMOD);
  b) totéž po opakované hotové misi (rep);
  c) (mimo test: na obrazovce výsledku jsou klávesy K/Y/U/I vypnuté, state!=='play', takže utrácení po výhře není v UI možné);
  d) klasická mise c0 (campStart) -> výhra -> další mise.
"""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beta2_kampan4 as K
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

check = K.check
boot = K.boot

# rychlé vybavení velitele: úroveň 6, 2 uzly stromu (A1, A2) + výbava 1. a 2. stupně
BUY = """()=>{const HS=HERO[0];heroXP(0,HXP[5]-HS.xp+1);const o={lvl0:HS.lvl,pts0:HS.pts};
  o.a=treeLearn(0,'A1');o.b=treeLearn(0,'B1');o.g1=heroGear(0,2);o.g2=heroGear(0,1);
  const e=heroOf(0);return Object.assign(o,{lvl:HS.lvl,xp:HS.xp,pts:HS.pts,tree:HS.tree.slice(),gear:HS.gear.slice(),maxhp:e?e.maxhp:null,dmg:e?e.def.dmg:null});}"""
SNAP = """()=>{const HS=HERO[0],e=heroOf(0);return {c2:!!C2RUN,mis:MSTATE?MSTATE.d.id:null,lvl:HS.lvl,xp:HS.xp,pts:HS.pts,tree:HS.tree.slice(),gear:HS.gear.slice(),
  maxhp:e?e.maxhp:null,dmg:e?e.def.dmg:null,st:state};}"""
STORED = """()=>{const c=JSON.parse(localStorage.getItem('pp2_camp2')||'null');return c&&{hero:c.hero,done:c.done};}"""


def prep(b):
    """Postup se všemi c0–c5 hotovými v localStorage; vrátí (id první a druhé otevřené mise ze stavebnice)."""
    ctx, pg = K.menu_page(b)
    r = pg.evaluate("""()=>{CAMP2=camp2New('pra');CAMP2.done=['c0','c1','c2','c3','c4','c5'];camp2Save(false);campSync();
      const n1=camp2Next();CAMP2.done.push(n1);const n2=camp2Next();CAMP2.done.pop();return {n1,n2,raw:localStorage.getItem('pp2_camp2')};}""")
    ctx.close()
    return r


def start(b, raw, mid, c2=1):
    pre = "try{if(!localStorage.getItem('pp2_camp2')){localStorage.setItem('pp2_camp2',%s);localStorage.setItem('pp2_camp2x','1');}}catch(e){}" % json.dumps(raw)
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': mid, 'c2': c2, 'auto': 1})
    ctx, pg = K.page(b, url, 'window.__simSeed=%d;' % smoke.SEED + pre)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id===%s" % json.dumps(mid), 500)
    pg.evaluate("()=>{window.__game.paused=true}")
    return ctx, pg


def next_mission(pg, mid):
    """camp2Play(mid) a čekání na start (i po rebootu výseku)."""
    try:
        pg.evaluate("(id)=>{camp2Play(id)}", mid)
    except Exception:
        pass
    time.sleep(1.0)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id===%s" % json.dumps(mid), 500)
    pg.evaluate("()=>{window.__game.paused=true}")


def same_hero(a, s, what):
    check(s['lvl'] == a['lvl'] and s['tree'] == a['tree'] and s['gear'] == a['gear'] and s['pts'] == a['pts'],
          '%s: lvl %s/%s, pts %s/%s, tree %s/%s, gear %s/%s' % (what, s['lvl'], a['lvl'], s['pts'], a['pts'], s['tree'], a['tree'], s['gear'], a['gear']))
    if a.get('maxhp') and s.get('maxhp'):
        check(abs(s['maxhp'] - a['maxhp']) <= 1 and abs(s['dmg'] - a['dmg']) < 1e-6, '%s: účinky (maxhp %s/%s, dmg %s/%s)' % (what, s['maxhp'], a['maxhp'], s['dmg'], a['dmg']))


def sc_a(b, p):
    print('a) vylepšení v misi + výhra -> další mise')
    ctx, pg = start(b, p['raw'], p['n1'])
    h0 = pg.evaluate(SNAP)
    print('  start:', h0)
    a = pg.evaluate(BUY)
    print('  koupeno:', a)
    check(a['a'] and a['b'] and a['g1'] and a['tree'] == ['A1', 'B1'] and a['gear'][0] == 2, 'vylepšení koupená (2 uzly, výbava)')
    pg.evaluate("()=>{endGame(true,'mission')}")
    st = pg.evaluate(STORED)
    print('  uloženo po výhře:', st['hero'])
    check(st['hero']['tree'] == a['tree'] and st['hero']['gear'] == a['gear'] and st['hero']['lvl'] == a['lvl'] and st['hero']['pts'] == a['pts'], 'po výhře je velitel v pp2_camp2')
    # c) body utracené na obrazovce výsledku (stav over)
    nxt = pg.evaluate("()=>camp2Next()")
    check(nxt == p['n2'], 'další mise = %s' % p['n2'])
    next_mission(pg, nxt)
    s = pg.evaluate(SNAP)
    print('  další mise:', s)
    check(s['c2'] and s['mis'] == nxt, 'běží další mise kampaně 2')
    same_hero(a, s, 'velitel v další misi')
    ctx.close()
    return a


def sc_b(b, p):
    print('b) opakování hotové mise: vylepšení se uloží')
    raw = json.loads(p['raw'])
    raw['done'].append(p['n1'])
    ctx, pg = start(b, json.dumps(raw), p['n1'])
    a = pg.evaluate(BUY)
    pg.evaluate("()=>{endGame(true,'mission')}")
    st = pg.evaluate(STORED)
    check(st['hero']['tree'] == a['tree'] and st['hero']['gear'] == a['gear'], 'opakovaná mise: velitel uložen (%s)' % st['hero'])
    ctx.close()


def sc_d(b, p):
    print('d) klasická mise c0 (campStart) -> výhra -> další mise')
    fresh = json.dumps({'v': 2, 'fac': 'pra', 'done': ['vysadek', 'rokle'], 'choice': {}, 'squad': [], 'hero': {'lvl': 1, 'xp': 0, 'pts': 1, 'tree': [], 'gear': [0, 0, 0], 'kills': 0}, 't': 1})
    pre = "try{if(!localStorage.getItem('pp2_camp2')){localStorage.setItem('pp2_camp2',%s);localStorage.setItem('pp2_camp2x','1');}}catch(e){}" % json.dumps(fresh)
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal'})
    ctx, pg = K.page(b, url, 'window.__simSeed=%d;' % smoke.SEED + pre)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    print('  c0:', pg.evaluate("()=>({st:camp2St('c0'),ready:MREADY,mp:MP.on,c:!!CAMP2,w:sameWin(campWin(0))})"))
    try:
        pg.evaluate("()=>{camp2Play('c0')}")
    except Exception:
        pass
    time.sleep(1.0)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&CAMPI===0", 120)
    pg.evaluate("()=>{window.__game.paused=true}")
    a = pg.evaluate(BUY)
    pg.evaluate("()=>{endGame(true,'mission')}")
    st = pg.evaluate(STORED)
    print('  uloženo po výhře c0:', st)
    check(st['hero']['tree'] == a['tree'] and st['hero']['gear'] == a['gear'] and st['hero']['lvl'] == a['lvl'], 'klasická mise: velitel uložen v CAMP2')
    nxt = pg.evaluate("()=>camp2Next()")
    try:
        pg.evaluate("(id)=>{camp2Play(id)}", nxt)
    except Exception:
        pass
    time.sleep(1.0)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.ents.length>0&&(CAMPI>=0||C2RUN)", 500)
    pg.evaluate("()=>{window.__game.paused=true}")
    s = pg.evaluate(SNAP)
    print('  další mise (%s):' % nxt, s)
    same_hero(a, s, 'po klasické misi')
    ctx.close()


def main():
    smoke.build_test_copy()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            p = prep(b)
            print('  mise:', p['n1'], p['n2'])
            only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
            for f in (sc_a, sc_b, sc_d):
                if only and f.__name__ != 'sc_' + only:
                    continue
                try:
                    f(b, p)
                except Exception as e:
                    check(False, '%s: výjimka %s' % (f.__name__, str(e)[:300]))
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('chyby v konzoli:', K.errs[:8])
    ok = not K.FAILS and not K.errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
