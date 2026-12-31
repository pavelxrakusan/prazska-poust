"""Záznamník traileru v prohlížeči: vyrobí _rec.html (testovací kopie index.html vedle něj, v .gitignore, nikdy na GitHub Pages).

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/rec/build_rec.py

Kopie vznikne jako tests/smoke.py build_test_copy (háčky EXTRA za window.__dbg=) a navíc:
  - hned za CSP: seedovaný Math.random + window.__seed (capture.SEED_JS), virtuální čas (capture.VT_JS), window.__pump(dtMs) a pp_q z ?q= (výchozí high);
  - před zavaděčem: window.__RECCAP (řetězce JS z capture.py: FC_JS, SET_CAM_JS, FIX_JS, PRIME_JS, DOF_JS, CINE_CSS a předkompilované
    kódy "js" akcí, "until" a "hide_js" ze všech tools/trailer/shots.json a reels/*.json; stránka nemá unsafe-eval) a tools/trailer/rec/rec.js.
Po změně shots.json nebo reelu (nové "js" akce) se _rec.html musí vyrobit znovu.

Natáčení v Chromu (http://127.0.0.1:8780, pp-dev běží), v konzoli nebo přes Claude in Chrome:
  1. otevřít http://127.0.0.1:8780/_rec.html?q=high#mapa (nebo adresu z __rec.url(scéna) po __rec.load(...));
  2. await __rec.load('tools/trailer/reels/trailer.json')      // sada záběrů a scén (výchozí tools/trailer/shots.json)
  3. await __rec.open('mapa')                                    // počká na scénu, pozastaví hru, skryje UI
  4. __rec.pick()  <- GESTO UŽIVATELE (klik / Enter v konzoli), systémový dialog, složka docs/marketing/trailer/frames/
     (po přenačtení stačí await __rec.restore(), případně restore(true) s gestem)
  5. await __rec.shot(__rec.spec('S1'))                          // -> {frames, ms_per_frame, ...}, snímky <složka>/S1/f_00000.webp
  6. po přerušení: přenačíst, restore, open, await __rec.resume('S1')
Karta musí zůstat vpředu a okno vidět (jinak chyba „karta není aktivní“).
"""
import os, sys, json, glob

HERE = os.path.dirname(os.path.abspath(__file__))
TR = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TR))
sys.path.insert(0, TR)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
_argv = sys.argv
sys.argv = [sys.argv[0]]          # capture.py a smoke.py čtou volby z sys.argv při importu
import smoke                      # noqa: E402
import capture                    # noqa: E402
sys.argv = _argv

OUT = os.path.join(ROOT, '_rec.html')


def lit(s):
    """Řetězec jako JS literál, bezpečný uvnitř <script>."""
    return json.dumps(s, ensure_ascii=True).replace('</', '<\\/')


def body(s, what):
    if '</script' in s.lower():
        raise SystemExit('build_rec: %s obsahuje </script>' % what)
    return s


def collect_codes():
    """Kódy akcí "js" (a "setup"), "hide_js" (příkazy) a "until" (výrazy) ze všech sad záběrů."""
    stm, ex = {}, {}
    files = [os.path.join(TR, 'shots.json')] + sorted(glob.glob(os.path.join(TR, 'reels', '*.json')))
    for f in files:
        d = json.load(open(f, encoding='utf-8'))
        for s in d.get('shots', []):
            for a in s.get('actions', []) + s.get('setup', []):
                if a.get('op') == 'js':
                    stm[a['code']] = f
            if s.get('hide_js'):
                stm[s['hide_js']] = f
            if s.get('until'):
                ex[s['until']] = f
    return stm, ex, files


def reccap():
    stm, ex, files = collect_codes()
    js = ',\n'.join('%s:function(){%s\n}' % (lit(c), body(c, 'akce js')) for c in sorted(stm))
    exs = ',\n'.join('%s:function(){return !!(%s\n);}' % (lit(c), body(c, 'until')) for c in sorted(ex))
    s = ('window.__RECCAP={seed:%d,\n' % smoke.SEED +
         'fc:function(){%s;},\n' % body(capture.FC_JS, 'FC_JS') +
         'setCam:%s,\n' % body(capture.SET_CAM_JS, 'SET_CAM_JS') +
         'fix:function(){%s\n},\n' % body(capture.FIX_JS, 'FIX_JS') +
         'prime:%s,\n' % body(capture.PRIME_JS, 'PRIME_JS') +
         'dof:%s,\n' % body(capture.DOF_JS, 'DOF_JS') +
         'cine:%s,\n' % lit(capture.CINE_CSS) +
         'js:{%s},\nex:{%s}};\n' % (js, exs))
    return s, len(stm), len(ex), files


HEAD = ("try{var __q=new URLSearchParams(location.search).get('q')||'high';if(/^(low|mid|high)$/.test(__q))localStorage.setItem('pp_q',__q);}catch(e){}\n"
        "window.__pump=function(dt){var v=window.__vt;if(!v.on)throw new Error('__pump: virtuální čas není zapnutý (__rec.activate)');"
        "v.t+=dt||0;var q=v.q,t=v.t;v.q=[];for(var i=0;i<q.length;i++){try{q[i](t);}catch(e){console.error(e);}}};\n")


def build():
    s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    # 1) háčky jako smoke.build_test_copy
    line = next(l for l in s.split('\n') if l.startswith('window.__dbg='))
    hook = line.replace('window.__game={', smoke.EXTRA, 1)
    k = s.index('\n' + line + '\n') + len(line) + 2
    s = s[:k] + hook + '\n' + s[k:]
    # 2) seed, virtuální čas a kvalita hned za CSP (před všemi skripty stránky)
    i = s.index('<meta http-equiv="Content-Security-Policy"')
    i = s.index('\n', i) + 1
    head = '<script>/* _rec.html: záznamník traileru (tools/trailer/rec/build_rec.py), jen lokálně */\n%s;\n%s;\n%s</script>\n' % (
        body(capture.SEED_JS, 'SEED_JS'), body(capture.VT_JS, 'VT_JS'), HEAD)
    s = s[:i] + head + s[i:]
    # 3) __RECCAP a rec.js před zavaděčem
    cap, ns, ne, files = reccap()
    rec = body(open(os.path.join(HERE, 'rec.js'), encoding='utf-8').read(), 'rec.js')
    j = s.index('<script type="module"')
    s = s[:j] + '<script>\n' + cap + '</script>\n<script>\n' + rec + '\n</script>\n' + s[j:]
    open(OUT, 'w', encoding='utf-8').write(s)
    return {'out': OUT, 'js': ns, 'until': ne, 'files': len(files)}


if __name__ == '__main__':
    r = build()
    print('_rec.html: %s (akcí js %d, until %d, sad záběrů %d)' % (r['out'], r['js'], r['until'], r['files']))
