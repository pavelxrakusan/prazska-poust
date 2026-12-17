"""Výchozí měření výkonu a zdrojů (pro srovnání verzí). Není součást all.py.

    python tests/_baseline.py [--seed N] [--q low,high] [--out soubor.json]

Pro každou kvalitu (localStorage pp_q) nová stránka v čistém kontextu: časy načítání (od goto, performance.now() stránky,
vzorkováno setInterval 10 ms, takže přesnost je omezená vytížením hlavního vlákna), paměť, renderer.info, objem dat
(nekomprimované velikosti odpovědí + odhad gzip, GitHub Pages posílá gzip) a čas 60 s herního času přes step().
SwiftShader: časy jsou jen relativní, FPS se neměří.
"""
import os, sys, json, time, zlib
from urllib.parse import urlparse, unquote
import smoke
from smoke import ROOT, BASE, TEST, wait_js, SEED_JS, GL_COUNTER_JS, FRAME_SAMPLES_JS, SEED
from playwright.sync_api import sync_playwright

QS = (sys.argv[sys.argv.index('--q') + 1] if '--q' in sys.argv else 'low,high').split(',')
OUTF = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(ROOT, 'tests', 'out', 'baseline.json')

MARKS_JS = """(()=>{const M=window.__marks={};
  const set=(k)=>{if(!(k in M))M[k]=Math.round(performance.now());};
  const iv=setInterval(()=>{
    try{
      const mb=document.getElementById('mb'),go=document.getElementById('go');
      if(mb&&mb.innerHTML.length>50)set('menu_html');
      if(go&&go.disabled===false)set('go_enabled');
      if(window.PPJS&&window.__ppLoaded&&window.__ppLoaded.length===window.PPJS.length)set('core_loaded');
      if(window.__game&&window.__game.state==='play')set('play');
      const u=window.__unitGlb,n=window.__natGlb,e=window.__envGlb;
      if(u&&Object.keys(u).length>0&&Object.values(u).every(v=>v!=='loading'))set('unit_glb');
      if(u&&Object.keys(u).length>0&&Object.values(u).every(v=>v!=='loading')&&n&&Object.values(n).every(v=>v!=='loading')&&e&&Object.values(e).every(v=>v!=='loading'))set('all_glb');
    }catch(x){}
  },10);})();"""

MEM_JS = """()=>{if(window.gc){window.gc();}const m=performance.memory||{};
  const d=window.__dbg&&window.__dbg.renderer?window.__dbg.renderer.info:null;
  return {used_mb:m.usedJSHeapSize?+(m.usedJSHeapSize/1048576).toFixed(1):null,total_mb:m.totalJSHeapSize?+(m.totalJSHeapSize/1048576).toFixed(1):null,
    geometries:d?d.memory.geometries:null,textures:d?d.memory.textures:null};}"""


def category(rel):
    if rel.startswith('vendor/'): return 'vendor'
    if rel == 'map.json' or rel.startswith('assets/map/'): return 'map'
    if rel.startswith('assets/'): return 'assets'
    if rel.endswith('.js') or rel.endswith('.html'): return 'js'
    return 'other'


def run_quality(b, q):
    bytes_raw, bytes_gz, files = {}, {}, {}
    def serve(route):
        rel = unquote(urlparse(route.request.url).path).lstrip('/') or 'index.html'
        f = os.path.realpath(os.path.join(ROOT, rel))
        smoke.serve(route)
        if os.path.isfile(f) and f.startswith(ROOT + os.sep):
            data = open(f, 'rb').read()
            c = category(rel)
            bytes_raw[c] = bytes_raw.get(c, 0) + len(data)
            gz = len(zlib.compress(data, 6)) if rel.endswith(('.js', '.json', '.html')) else len(data)
            bytes_gz[c] = bytes_gz.get(c, 0) + gz
            files[rel] = len(data)
    ctx = b.new_context(viewport={'width': 1440, 'height': 860})
    pg = ctx.new_page()
    errs = []
    pg.add_init_script(SEED_JS)
    pg.add_init_script("window.__simSeed=%d" % SEED)
    pg.add_init_script(GL_COUNTER_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','%s')}catch(e){}" % q)
    pg.add_init_script(MARKS_JS)
    pg.route(BASE + '**', serve)
    pg.set_default_timeout(180000)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
    r = {'quality': q, 'seed': SEED}
    t0 = time.time()
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go')&&document.getElementById('go').disabled===false", 180)
    pg.wait_for_timeout(300)
    r['mem_menu'] = pg.evaluate(MEM_JS)
    # čas načtení map.json a heights.json z Resource Timing (responseEnd od počátku navigace)
    r['resources_ms'] = pg.evaluate("""()=>{const o={};performance.getEntriesByType('resource').forEach(e=>{
      if(/map\\.json$|heights\\.json$/.test(e.name))o[e.name.split('/').pop()]={start:Math.round(e.startTime),end:Math.round(e.responseEnd)};});return o;}""")
    # rychlá bitva, hned pauza (deterministicky)
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 180)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.wait_for_timeout(500)
    r['mem_battle_start'] = pg.evaluate(MEM_JS)
    wait_js(pg, "window.__marks.all_glb", 300)
    r['mem_after_glb'] = pg.evaluate(MEM_JS)
    r['load_ms'] = pg.evaluate("()=>window.__marks")
    r['n_ents_start'] = pg.evaluate("()=>window.__game.ents.filter(e=>!e.dead).length")
    # 60 s herního času
    r['sim60_ms'] = pg.evaluate("()=>{const t=performance.now();window.__game.step(0.1,600);return Math.round(performance.now()-t)}")
    r['nan_hp'] = pg.evaluate("window.__game.ents.filter(e=>!e.dead&&!isFinite(e.hp)).length")
    pg.wait_for_timeout(1000)
    r['mem_after_sim'] = pg.evaluate(MEM_JS)
    fs = pg.evaluate(FRAME_SAMPLES_JS)
    best = min(fs['samples'], key=lambda x: (x['calls'], x['tris']))
    info = pg.evaluate("()=>{const i=window.__dbg.renderer.info;return {calls:i.render.calls,triangles:i.render.triangles,geometries:i.memory.geometries,textures:i.memory.textures,programs:i.programs.length}}")
    r['render'] = {'gl_calls_min': best['calls'], 'gl_tris_min': best['tris'], 'ents': fs['ents'], 'info': info}
    pg.screenshot(path=os.path.join(ROOT, 'tests', 'out', 'baseline_%s.png' % q))
    r['bytes_raw'] = dict(bytes_raw, total=sum(bytes_raw.values()))
    r['bytes_gzip_est'] = dict(bytes_gz, total=sum(bytes_gz.values()))
    r['top_files'] = dict(sorted(files.items(), key=lambda kv: -kv[1])[:8])
    r['errors'] = errs[:5]
    r['wall_s'] = round(time.time() - t0, 1)
    ctx.close()
    return r


def main():
    smoke.build_test_copy()
    t0 = time.time()
    res = {}
    try:
        with sync_playwright() as p:
            args = os.environ.get('CHROME_ARGS', '').split() + ['--enable-precise-memory-info', '--js-flags=--expose-gc']
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=args)
            for q in QS:
                res[q] = run_quality(b, q)
                print('hotovo', q, res[q]['wall_s'], 's', file=sys.stderr)
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    res['total_wall_s'] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(OUTF), exist_ok=True)
    json.dump(res, open(OUTF, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
