"""Zřícení zničené budovy je vidět na snímku (před / uprostřed / po) a BDET moduly zmizí. Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/zric_shots.py

Snímky: tests/out/zric/zric_{pred,pul,po}.png. Test selže, když se obraz po zničení neliší od obrazu před (zřícení není vidět)."""
import os, sys, json
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
import models_beta as mb
import env_beta as eb
import bld_beta as bb
from smoke import BASE, OUT, serve, wait_js
from playwright.sync_api import sync_playwright

D = os.path.join(os.path.dirname(OUT), 'zric')
HIDE = "()=>document.querySelectorAll('body > *:not(canvas)').forEach(e=>{e.dataset.d=e.style.display;e.style.display='none'})"


def diff(a, b):
    from PIL import Image, ImageChops
    d = ImageChops.difference(Image.open(a).convert('RGB'), Image.open(b).convert('RGB'))
    import warnings; warnings.simplefilter('ignore')
    px = list(d.convert('L').getdata())
    return sum(1 for v in px if v > 24) / len(px)


def run():
    ok = True
    os.makedirs(D, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})
        pg = eb.page(ctx, serve, 'high')
        mb.start_battle_fast(pg)
        sp = pg.evaluate(bb.PICK, {'typ': 1, 'min': 300, 'max': 2500}) or pg.evaluate(bb.PICK, {'typ': 2, 'min': 600, 'max': 4000})
        print('budova', sp)
        pg.evaluate("([x,z])=>{const g=window.__game;g.time=300;g.setFog(1);g.cam.x=x;g.cam.z=z;g.cam.dist=70;g.cam.yaw=0.7;g.paused=false;%s}" % HIDE.replace('()=>', ''), [sp['x'], sp['z']])
        pg.wait_for_timeout(1500)
        pg.evaluate("()=>{window.__game.paused=true}")
        pg.wait_for_timeout(500)
        f = lambda n: os.path.join(D, 'zric_%s.png' % n)
        pg.screenshot(path=f('pred'))
        det0 = pg.evaluate("(i)=>window.__bldDet().of(i)", sp['i'])
        pg.evaluate("(i)=>{const b=window.__dbg.BINFO[i];window.__dbg.osmDamage(b,1e7);}", sp['i'])
        pg.evaluate("()=>{const g=window.__game;for(let k=0;k<27;k++)g.updateCollapse(1/30);}")
        pg.wait_for_timeout(900)
        pg.screenshot(path=f('pul'))
        pg.evaluate("(i)=>{const g=window.__game;for(let k=0;k<80&&!window.__dbg.BINFO[i].rubble;k++)g.updateCollapse(1/30);}", sp['i'])
        pg.wait_for_timeout(900)
        pg.screenshot(path=f('po'))
        r = pg.evaluate("(i)=>{const b=window.__dbg.BINFO[i],pa=window.__game.bpos;let mn=1e9,mx=-1e9;for(let v=b.v0;v<b.v1;v++){mn=Math.min(mn,pa[v*3+1]);mx=Math.max(mx,pa[v*3+1]);}return {mn,mx,base:b.base,rubble:!!b.rubble}}", sp['i'])
        det1 = pg.evaluate("(i)=>window.__bldDet().of(i)", sp['i'])
        print('vrcholy po:', r, 'BDET před:', json.dumps(det0), 'po:', json.dumps(det1))
        d1, d2 = diff(f('pred'), f('pul')), diff(f('pred'), f('po'))
        print('rozdíl obrazu pred/pul %.4f, pred/po %.4f' % (d1, d2))
        ok &= d1 > 0.003 and d2 > 0.003
        # model dominanty: budova s b.lm, po zničení všech budov modelu se model smrští a zmizí
        lm = pg.evaluate("()=>{const m=window.__map2,B=window.__dbg.BINFO;if(!m||!m.lmB)return null;for(const li in m.lmB){const ids=m.lmB[li];const b=B[ids[0]];return {li:+li,ids:ids,x:b.x,z:b.z,n:ids.length};}return null;}")
        print('dominanta:', lm)
        if lm:
            pg.evaluate("([x,z])=>{const g=window.__game;g.cam.x=x;g.cam.z=z;g.cam.dist=160;g.cam.yaw=0.7;g.paused=false}", [lm['x'], lm['z']])
            pg.wait_for_timeout(2500)
            pg.evaluate("()=>{window.__game.paused=true}")
            pg.wait_for_timeout(500)
            pg.screenshot(path=f('lm_pred'))
            pg.evaluate("(ids)=>{ids.forEach(i=>window.__dbg.osmDamage(window.__dbg.BINFO[i],1e7));const g=window.__game;for(let k=0;k<27;k++){g.updateCollapse(1/30);g.lmFrame(1/30);}}", lm['ids'])
            pg.wait_for_timeout(900)
            pg.screenshot(path=f('lm_pul'))
            pg.evaluate("()=>{const g=window.__game;for(let k=0;k<60;k++){g.updateCollapse(1/30);g.lmFrame(1/30);}for(let k=0;k<60;k++)g.lmFrame(1/30);}")
            left = pg.evaluate("()=>window.__game.lmkLeft()")
            print('přídavky na střeše zničených budov po zřícení:', left)
            ok &= left == 0
            pg.wait_for_timeout(900)
            pg.screenshot(path=f('lm_po'))
            pg.evaluate("()=>{window.__map2.lmMesh.visible=false}")
            pg.wait_for_timeout(900)
            pg.screenshot(path=f('lm_bezmodelu'))
            pg.evaluate("()=>{window.__map2.lmMesh.visible=true}")
            st = pg.evaluate("(li)=>({gone:window.__map2.lmGone,vis:window.__map2.lmInst.filter(q=>q&&q.L.i===li).map(q=>window.__map2.lmMesh.getVisibleAt(q.id))})", lm['li'])
            print('model po zřícení:', st)
            ok &= bool(st['gone'].get(str(lm['li']))) and not any(st['vis'])
            d3 = diff(f('lm_pred'), f('lm_po'))
            print('rozdíl dominanta pred/po %.4f' % d3)
            ok &= d3 > 0.003
        b.close()
    print('chyby:', bb.errs[:5])
    ok &= not bb.errs
    print('ZRICENI: OK' if ok else 'ZRICENI: SELHALO')
    return ok


if __name__ == '__main__':
    smoke.build_test_copy()
    tp = os.path.join(smoke.ROOT, mb.TEST)
    h = open(tp, encoding='utf-8').read()
    i = h.rindex('window.__game={')
    open(tp, 'w', encoding='utf-8').write(h[:i] + 'window.__game={lmFrame:function(d){landmarksFrame(d);},lmkLeft:function(){return LMK.filter(function(o){return o.b.dead;}).length;},updateCollapse:updateCollapse,get bpos(){return BMESH.geometry.attributes.position.array;},set time(v){time=v;},setFog:function(v){FOGOFF.value=v;},' + h[i + len('window.__game={'):])
    res = False
    try:
        res = run()
    finally:
        t = os.path.join(smoke.ROOT, mb.TEST)
        if os.path.exists(t):
            os.remove(t)
    sys.exit(0 if res else 1)
