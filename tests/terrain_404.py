"""Odolnost textur terénu: vrstvy 6-7 (rock_face_03) vrátí 404, původních 6 vrstev se musí načíst (window.__terTex.ok, opt = počet chybějících volitelných).
Běží v pp-dev: python tests/terrain_404.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
import terrain_shots as ts
import models_beta as mb
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright


def main():
    smoke.build_test_copy()
    ok = False
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            pg = ts.newpage(b)
            pg.route(BASE + 'assets/textures/rock_face_03_*', lambda r: r.fulfill(status=404, body='x'))
            mb.start_battle_fast(pg)
            wait_js(pg, "window.__terTex&&window.__terTex.ok!==undefined", 120)
            r = pg.evaluate("()=>({t:window.__terTex,d:!!TERU.tDiff.value,l:TERU.tDiff.value&&TERU.tDiff.value.image.depth})")
            print('výsledek:', r)
            ok = bool(r['t'].get('ok')) and r['t'].get('opt', 0) >= 1 and r['d'] and r['l'] == 8
            errs = [e for e in ts.errs if '404' not in e and 'Failed to load resource' not in e]
            print('chyby v konzoli:', errs[:8])
            ok = ok and not errs
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
    print('terrain_404:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
