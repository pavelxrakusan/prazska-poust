"""Hlas hry (v13.15): předgenerované hlášky assets/sounds/voice (Pocket TTS Czech, CC BY 4.0), přehrávání v js/20-zvuk.js (auv*, voiceEvt),
napojení v js/94-velitel.js (heroSay), js/80-mise.js (misSpeak) a událostí v js/20 a js/60. Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_hlas.py

Kontroly:
  1) MANIFEST.json: model, licence, atribuce, soubory existují, sha256 a velikost sedí, celek do 10 MB, jen platná jména;
  2) pokrytí: každá hláška HLINES (pra, poust, syn) a každý pevný text rádia misí (MISD) má soubor, všechny události mají soubor;
  3) přehrávání: dekódování přes decodeAudioData, hlas velitele (heroSay), rádio (misSpeak), událost (voiceEvt), počty v window.__voice;
  4) fallback: manifest i soubory 404 → Web Speech záloha se zavolá, události mlčí, žádné výjimky;
  5) žádné chyby v konzoli.
"""
import os, sys, json, hashlib, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

VDIR = os.path.join(smoke.ROOT, 'assets', 'sounds', 'voice')
ok = True
errs = []
SEED_JS = ("(()=>{let a=%d>>>0;Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def new_page(b, block):
    ctx = b.new_context(viewport={'width': 1280, 'height': 800})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")

    def serve(route):
        if block and '/assets/sounds/voice/' in route.request.url:
            return route.fulfill(status=404, body='not found')
        smoke.serve(route)
    pg.route(BASE + '**', serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text))
          if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false&&typeof MREADY!=='undefined'&&MREADY", 300)
    return ctx, pg


def start_battle(pg):
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
    pg.evaluate("()=>{window.__game.paused=true;time=10;auInit();}")
    wait_js(pg, "AU.ctx&&AU.ctx.state==='running'", 30)


def main():
    global ok
    print('1) manifest a soubory')
    man = json.load(open(os.path.join(VDIR, 'MANIFEST.json'), encoding='utf-8'))
    check('Pocket TTS' in man['model'] and man['license'] == 'CC BY 4.0' and 'ParCzech4Speech' in man['attribution'], 'model, licence, atribuce')
    bad = 0; total = 0
    for rel, m in man['files'].items():
        p = os.path.join(VDIR, rel)
        if not os.path.isfile(p):
            bad += 1; continue
        b = open(p, 'rb').read()
        total += len(b)
        if hashlib.sha256(b).hexdigest() != m['sha256'] or len(b) != m['bytes'] or not b.startswith(b'OggS'):
            bad += 1
    check(bad == 0 and len(man['files']) > 250, 'soubory existují, sha256 a velikost sedí (%d souborů, %.2f MB, vadných %d)' % (len(man['files']), total / 1e6, bad))
    check(total <= 10e6, 'celek do 10 MB')
    import re
    check(all(re.match(r'^[a-z]{1,8}/[0-9a-f]{10}\.ogg$', r) for r in man['files']), 'jména souborů platná')
    disk = sum(len(f) for _, _, f in os.walk(VDIR)) - 1
    check(disk == len(man['files']), 'na disku nejsou sirotci (%d vs %d)' % (disk, len(man['files'])))

    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist',
                                    '--autoplay-policy=no-user-gesture-required'])
        print('2) pokrytí textů')
        ctx, pg = new_page(b, False)
        texts = pg.evaluate("""()=>{const h={};for(const f in HLINES){const s=[];for(const k in HLINES[f]){const L=HLINES[f][k];(Array.isArray(L[0])?[].concat.apply([],L):L).forEach(t=>s.push(t));}h[f]=s;}
            const r=[];MISD.forEach(m=>{const d=m.radio||{};for(const k in d)if(typeof d[k]==='string')r.push(d[k]);});return {h:h,r:r};}""")
        miss = [(f, t) for f, L in texts['h'].items() for t in L if t not in man['texts'].get(f, {})]
        check(not miss, 'každá hláška HLINES má soubor (%d hlášek, chybí %s)' % (sum(map(len, texts['h'].values())), miss[:3]))
        missr = [t for t in texts['r'] if t not in man['texts']['radio']]
        check(not missr, 'každý text rádia misí má soubor (%d textů, chybí %s)' % (len(texts['r']), missr[:2]))
        check(len(man['events']) >= 16 and all(r in man['files'] for r in man['events'].values()), 'události: %d, všechny mají soubor' % len(man['events']))
        evs = pg.evaluate("()=>Object.keys(AUVCD)")
        check(sorted(evs) == sorted(man['events']), 'klíče událostí v kódu = v manifestu')

        print('3) přehrávání')
        start_battle(pg)
        pg.evaluate("()=>{window.__fb=0;window.__r1=auvSay('pra','Rozkaz?',1,()=>{window.__fb++;});}")
        wait_js(pg, "__voice.n.played>=1", 60)
        r = pg.evaluate("()=>({r1:window.__r1,n:Object.assign({},__voice.n),fb:window.__fb,cur:!!__voice.cur})")
        check(r['r1'] is True and r['n']['loaded'] >= 1 and r['n']['played'] >= 1 and r['fb'] == 0, 'auvSay: dekódováno a přehráno %s' % r)
        pg.evaluate("()=>{AUV.lastPlayed=AUV.n.played;}")
        pg.evaluate("()=>{auvStop();heroSay(ME,'move',0,true);}")
        wait_js(pg, "__voice.n.played>AUV.lastPlayed", 60)
        check(True, 'heroSay → přehrán klip velitele')
        rad = texts['r'][0]
        pg.evaluate("t=>{AUV.lastPlayed=AUV.n.played;misSpeak(t);}", rad)
        wait_js(pg, "__voice.n.played>AUV.lastPlayed", 60)
        check(True, 'misSpeak → přehráno rádio')
        pg.evaluate("()=>{auvStop();AUV.lastPlayed=AUV.n.played;}")
        pg.evaluate("()=>{voiceEvt('built');}")
        wait_js(pg, "__voice.n.played>AUV.lastPlayed", 60)
        check(True, 'voiceEvt(built) → přehráno')
        q = pg.evaluate("""()=>{auvStop();const b=AUV.buf[Object.keys(AUV.buf)[0]];
            auvGive(b,2);const c1=!!AUV.cur;auvGive(b,0);const c2=AUV.q.length;auvGive(b,2);const c3=AUV.q.length;auvGive(b,2);auvGive(b,2);auvGive(b,2);const c4=AUV.q.length;auvStop();
            const sp=voiceOn;voiceEvt('built');const again=AUV.evT.built;return {c1:c1,c2:c2,c3:c3,c4:c4,sp:sp,again:again};}""")
        check(q['c1'] and q['c2'] == 0 and q['c3'] == 1 and q['c4'] == 3, 'priorita: událost se zahodí, rádio se řadí do fronty (max 3): %s' % q)
        cd = pg.evaluate("()=>{const a=AUV.n.events;voiceEvt('built');return AUV.n.events-a;}")
        check(cd == 0, 'odstup mezi událostmi (spam) drží')
        # hlas vypnutý tlačítkem: žádný klip
        pg.evaluate("()=>{auvStop();voiceOn=false;AUV.lastPlayed=AUV.n.played;AUV.evT={};voiceEvt('unit');}")
        pg.wait_for_timeout(800)
        check(pg.evaluate("()=>AUV.n.played===AUV.lastPlayed"), 'voiceOn=false: událost mlčí')
        ctx.close()

        print('4) fallback při 404')
        ctx, pg = new_page(b, True)
        start_battle(pg)
        pg.evaluate("()=>{window.__fb=0;window.__r2=auvSay('pra','Rozkaz?',1,()=>{window.__fb++;});voiceEvt('built');}")
        wait_js(pg, "window.__fb===1", 60)
        r = pg.evaluate("()=>({r2:window.__r2,n:Object.assign({},__voice.n),fb:window.__fb})")
        check(r['r2'] is True and r['n']['played'] == 0 and r['n']['failed'] >= 1 and r['n']['fallback'] >= 1, 'manifest 404: záloha zavolána, nic nehraje %s' % r)
        pg.evaluate("()=>{misSpeak('Zkouška rádia.');heroSay(ME,'sel',0,true);}")
        pg.wait_for_timeout(600)
        check(pg.evaluate("()=>__voice.n.played")==0, 'misSpeak a heroSay bez souborů nevyhodí výjimku')
        ctx.close()
        b.close()

    print('chyby v konzoli: %d' % len(errs))
    for e in errs[:20]:
        print('   ', e[:300])
    check(not errs, 'žádné chyby v konzoli')
    print('\nCELKEM: %s' % ('OK' if ok else 'SELHALO'))


def run():
    smoke.build_test_copy()
    try:
        main()
    finally:
        t = os.path.join(smoke.ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    run()
