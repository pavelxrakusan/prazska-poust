"""Sonda: co jsou neprůchodné nestavební buňky na přímce start-cíl (Karlín S2, S3). Jen měří.
    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_cerne.py
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
import beta2_pruchod_centrum as pc
from smoke import BASE, TEST, ROOT, wait_js
from playwright.sync_api import sync_playwright

LINES = {'S2': [[-526, 240], [-578, 30]], 'S3': [[761, -943], [359, -881]]}
PROBE = r"""(L)=>{
const out=[],E0=null;
for(const [nm,ln] of Object.entries(L)){
  const [a,b]=ln,n=200,cells=[];
  for(let q=0;q<=n;q++){const x=a[0]+(b[0]-a[0])*q/n,z=a[1]+(b[1]-a[1])*q/n,c=navCell(x,z);
    if(c>=0&&NAV[c]===0&&!(NAVF[c]&2))cells.push([x,z,c,q]);}
  const pick=[];for(let k=0;k<5&&cells.length;k++)pick.push(cells[Math.floor((cells.length-1)*k/4)]);
  const res=pick.map(p=>{const w=[];WATERS.forEach((W,i)=>{if(pipR(p[0],p[1],W.rs))w.push({idx:i,rings:W.rs.length,verts:W.rs.reduce((s,r)=>s+r.length,0),bbox:W.b.map(Math.round),area:Math.round((W.b[2]-W.b[0])*(W.b[3]-W.b[1]))});});
    let bld=0;const i0=Math.floor((p[0]+HALF)/CS),j0=Math.floor((p[1]+HALF)/CS);
    return {local:[Math.round(p[0]),Math.round(p[1])],world:[Math.round(p[0]+WOX),Math.round(p[1]+WOZ)],NAV:NAV[p[2]],NAVF:NAVF[p[2]],NAVV:NAVV[p[2]],waters:w,H:Math.round(H(p[0],p[1])*10)/10};});
  out.push({nm:nm,blackCells:cells.length,of:n+1,pts:res});
}
const rings=(window.__wi||[20,16]).map(i=>({idx:i,rings:WATERS[i].rs.map(r=>{let a=1e9,b=1e9,c=-1e9,d=-1e9;r.forEach(q=>{a=Math.min(a,q[0]);b=Math.min(b,q[1]);c=Math.max(c,q[0]);d=Math.max(d,q[1]);});return [r.length,Math.round(a),Math.round(b),Math.round(c),Math.round(d)];})}));
return {rings:rings,out:out,WOX:WOX,WOZ:WOZ,nW:WATERS.length,E0:window.W2&&W2.E0,N0:window.W2&&W2.N0};}"""
def main():
    smoke.build_test_copy()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
            url = BASE + TEST.replace(os.sep, '/') + pc.boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': pc.WINS['karlin'], 'ws': 'vlastni'})
            ctx = b.new_context(viewport={'width': 1280, 'height': 800}); pg = ctx.new_page(); pg.set_default_timeout(600000)
            pg.add_init_script(pc.SEED_JS); pg.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
            pg.route(BASE + '**', smoke.serve); pg.goto(url)
            wait_js(pg, "document.getElementById('go').disabled===false", 300)
            pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
            wait_js(pg, "window.__game&&window.__game.state==='play'", 300)
            pg.evaluate("()=>{window.requestAnimationFrame=function(){return 0;};}")
            r = pg.evaluate(PROBE, LINES)
            print(json.dumps(r['rings'], ensure_ascii=False)); print(json.dumps(r['out'][0]['blackCells']), json.dumps(r['out'][1]['blackCells']))
            b.close()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t): os.remove(t)
main()
