"""Beta2: přechod jednotek přes mosty (beta2/js/39-mosty.js, 40-budovy-prostredi.js navigace). Doplněk k beta2_mosty.py. Běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/beta2_mosty_prechod.py [--only chuze|brod|zniceny|nusle|prehled]

  a) pěšák, tank a těžký tank dostanou povel 'mv' na druhý břeh Čechova mostu: dojdou, trasa vede po mostě (nad vodou je výška brgH mostovka, ne dno),
     čas vs. vzdušná vzdálenost; stejně přehled všech mostů přes vodu ve výseku (cesta pěšky / vozidlem);
  b) brody: buňky NAV nad vodou, které nepatří žádnému mostu; jednotka při zničených mostech řeku nepřejde;
  c) zničený most: jednotka přejde jinudy (dalším mostem) nebo nedojde;
  d) Nuselský most (mise d_nusle, údolí): jde se po něm horem, pěšák i vozidlo.
Snímky: tests/out/mosty/.
"""
import os, sys, json, time
from urllib.parse import quote
if '--page' not in sys.argv:
    sys.argv += ['--page', 'beta2/index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, wait_js
from playwright.sync_api import sync_playwright   # noqa: E402

OUT = os.path.join(ROOT, 'tests', 'out', 'mosty')
os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(ROOT, 'beta2', 'data')
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else ''
W, HH = 1280, 800
WIN = [1194, -10990, 2000]
errs = []
ok = True
SEED_JS = ("(()=>{let a=%d>>>0;window.__seed=function(s){a=s>>>0};Math.random=function(){a=(a+0x6D2B79F5)>>>0;let t=a;"
           "t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();" % smoke.SEED)


def check(cond, msg):
    global ok
    print(('  OK     ' if cond else '  SELHALO ') + msg)
    sys.stdout.flush()
    ok &= bool(cond)


def boot(b):
    return '#boot=' + quote(json.dumps(b, separators=(',', ':')))


def page(b, url):
    ctx = b.new_context(viewport={'width': W, 'height': HH})
    pg = ctx.new_page()
    pg.set_default_timeout(300000)
    pg.add_init_script(SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','high');localStorage.setItem('pp_snd','0');localStorage.setItem('pp_mus','0')}catch(e){}")
    pg.route(BASE + '**', smoke.serve)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(url)
    return ctx, pg


def skirmish(b):
    bt = {'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'win': WIN, 'ws': 'vlastni'}
    url = BASE + TEST.replace(os.sep, '/') + boot(bt)
    ctx, pg = page(b, url)
    wait_js(pg, "document.getElementById('go').disabled===false", 300)
    pg.evaluate("()=>{window.__seed(%d);window.__simSeed=%d;document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();window.__game.paused=true;}" % (smoke.SEED, smoke.SEED))
    wait_js(pg, "window.__game&&window.__game.state==='play'", 240)
    pg.evaluate("()=>{window.__game.paused=true}")
    return ctx, pg


HELP = """()=>{
const g=window.__game;
window.__B=function(n){return BRG.list.find(b=>b.name===n);};
window.__ends=function(B){
  const l=B.lines.reduce((m,p)=>brgLen(p)>brgLen(m)?p:m,B.lines[0]),n=l.length;let a=[l[0],l[1]],e=[l[n-2],l[n-1]];if(a[1]>e[1]){const t=a;a=e;e=t;}
  const L=Math.hypot(e[0]-a[0],e[1]-a[1]),dx=(e[0]-a[0])/L,dz=(e[1]-a[1])/L;
  const road=(x,z)=>{const k=navCell(x,z);return k>=0&&NAV[k]===3&&walkable(x,z);};
  const fr=(x,z,ux,uz)=>{for(let o=0;o<=100;o+=10)for(const l of [0,10,-10,20,-20,35,-35]){const px=x+ux*o-uz*l,pz=z+uz*o+ux*l;if(road(px,pz))return [px,pz];}const q=findFree(x,z,10,300);return q||[x,z];};
  return {a:a,e:e,dx:dx,dz:dz,L:L,na:fr(a[0]-dx*35,a[1]-dz*35,-dx,-dz),se:fr(e[0]+dx*35,e[1]+dz*35,dx,dz)};};
// jednotka jde na (tx,tz); každou herní vteřinu se zapíše poloha; vrací souhrn
window.__walk=function(type,fx,fz,tx,tz,maxS,shot){
  const u=g.spawn(type,0,fx,fz);u.hold=false;const sx=u.x,sz=u.z;
  const ok=g.execCmd(0,{c:'mv',ids:[u.id],x:tx,z:tz});
  const tr=[];let t=0,arr=-1,stuck=0,px=u.x,pz=u.z,minD=1e9;
  while(t<maxS&&!u.dead){g.step(1/30,30);t++;
    const dd=Math.hypot(u.x-tx,u.z-tz);if(dd<minD)minD=dd;
    const lv=brgLvl(u.x,u.z),bh=brgH(u.x,u.z),h=H(u.x,u.z),d=BRG.list.length?Math.min.apply(null,BRG.list.map(B=>brgDist(B,u.x,u.z))):1e9;
    tr.push([Math.round(u.x),Math.round(u.z),Math.round(bh*10)/10,Math.round(h*10)/10,lv===lv?Math.round(lv*10)/10:null,Math.round(d)]);
    if(window.__onTick)window.__onTick(u,t);
    if(dd<14){arr=t;break;}
    if(Math.hypot(u.x-px,u.z-pz)<.05){if(++stuck>=40)break;}else stuck=0;px=u.x;pz=u.z;}
  const air=Math.hypot(tx-sx,tz-sz);
  const over=tr.filter(p=>p[4]!==null);   // vzorky nad vodní plochou
  const wet=over.filter(p=>p[5]>9&&p[3]<p[4]-0.5);        // nad vodou a dál než 9 m od mostu = v řece mimo most
  const lowest=over.length?Math.min.apply(null,over.map(p=>p[2]-p[4])):null;
  return {ok:ok,type:type,arr:arr,t:t,air:Math.round(air),minD:Math.round(minD),dead:u.dead,end:[Math.round(u.x),Math.round(u.z)],
    over:over.length,wet:wet.length,lowest:lowest===null?null:Math.round(lowest*10)/10,
    path:tr.length>40?tr.filter((p,i)=>i%Math.ceil(tr.length/40)===0):tr,id:u.id,u:u};};
g.HUMAN[1]=true;EXPS[0].fill(1);VISS[0].fill(1);return 1;}"""

CLEAR = "()=>{ents.filter(e=>!e.dead&&!e.b).forEach(e=>{e.hp=0;kill(e);});return 1}"


def chuze(b):
    print('a) chůze přes Čechův most pěšky, tankem a těžkým tankem')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    pg.evaluate(CLEAR)
    res = {}
    for ty in ('soldier', 'tank', 'htank', 'jeep'):
        r = pg.evaluate("""ty=>{if(!DEF[ty])return null;const B=__B('Čechův most'),E=__ends(B);const r=__walk(ty,E.na[0],E.na[1],E.se[0],E.se[1],400);delete r.u;
          r.cy=Math.round(B.cy*10)/10;r.hw=B.hw;r.L=B.L;return r;}""", ty)
        if r is None:
            print('  (typ %s neexistuje)' % ty)
            continue
        res[ty] = r
        print('  ', ty, {k: v for k, v in r.items() if k != 'path'})
        print('     trasa [x,z,brgH,H,hladina,vzd. od mostu]:', r['path'][:: max(1, len(r['path']) // 14)])
        check(r['ok'] is not False and r['arr'] > 0, '%s dorazil na druhý břeh za %s s (vzdušně %s m; zbývalo %s m)' % (ty, r['arr'], r['air'], r['minD']))
        if r['arr'] > 0:
            check(r['over'] >= 3 and r['wet'] == 0, '%s: nad vodou %d vzorků, z toho mimo most %d' % (ty, r['over'], r['wet']))
            check(r['lowest'] is not None and r['lowest'] >= 1.0, '%s: nad hladinou nejméně %s m (mostovka, ne dno; návrh profilu 4,2 m, vyhlazení ho u břehu sníží)' % (ty, r['lowest']))
            sp = {'soldier': 7.5, 'tank': 13, 'htank': 9.5, 'jeep': 20}.get(ty, 10)
            check(r['arr'] <= r['air'] / sp * 1.6 + 8, '%s: čas %s s vs. ideálně %.0f s (rychlost %s m/s, vzdušně %s m)' % (ty, r['arr'], r['air'] / sp, sp, r['air']))
    # snímek: jednotky na mostě
    pg.evaluate(CLEAR)
    pg.evaluate("""()=>{const B=__B('Čechův most'),E=__ends(B);const g=window.__game;
      const mk=(ty,s,off)=>{const x=E.a[0]+E.dx*s+(-E.dz)*off,z=E.a[1]+E.dz*s+E.dx*off;const u=g.spawn(ty,0,x,z);return u;};
      window.__shotU=[mk('soldier',B.L*.45,-1.5),mk('soldier',B.L*.47,1.5),mk('tank',B.L*.55,0),mk('htank',B.L*.65,0)];
      window.__shotU.forEach(u=>{u.hold=true;});
      g.cam.x=B.x;g.cam.z=B.z+25;g.cam.dist=230;g.step(1/30,3);}""")
    pg.wait_for_timeout(1500)
    pg.screenshot(path=os.path.join(OUT, 'cechuv_jednotky.png'))
    info = pg.evaluate("()=>window.__shotU.map(u=>[u.type,Math.round(brgH(u.x,u.z)*10)/10,Math.round(H(u.x,u.z)*10)/10,Math.round(u.mesh?u.mesh.position.y*10:-1)/10])")
    print('   snímek, [typ, brgH, H, mesh.y]:', info)
    check(all(i[3] >= i[2] + 3 for i in info), 'na snímku stojí všechny 4 jednotky na mostovce (mesh.y > terén o 3+ m)')
    pg.evaluate("()=>{window.__game.cam.dist=70;window.__game.cam.x=window.__shotU[2].x;window.__game.cam.z=window.__shotU[2].z+8;}")
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(OUT, 'cechuv_zblizka.png'))
    ctx.close()


def prehled(b):
    print('a2) přehled všech mostů přes vodu: cesta pěšky a vozidlem z konce na konec')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    rows = pg.evaluate("""()=>BRG.list.filter(B=>B.wet).map(B=>{const E=__ends(B);const f=(veh)=>{const p=findPath(E.na[0],E.na[1],E.se[0],E.se[1],veh);
      if(!p||!p.found)return null;let md=0;for(let i=0;i<p.length;i++)md=Math.max(md,0);let L=0;for(let i=1;i<p.length;i++)L+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);
      let mind=1e9;for(let i=0;i<p.length;i++)mind=Math.min(mind,brgDist(B,p[i][0],p[i][1]));return {n:p.length,len:Math.round(L),near:Math.round(mind)};};
      return {name:B.name,L:B.L,cls:B.cls,hw:Math.round(B.hw*10)/10,foot:f(false),veh:f(true),air:Math.round(Math.hypot(E.na[0]-E.se[0],E.na[1]-E.se[1])),
        wc:B.cellA.length,lvl:Math.round(brgLvl(B.x,B.z)),cy:Math.round(B.cy)}})""")
    for r in rows:
        print('  %-22s cls%s L=%4d š=%s buňky=%3d vzduch=%4d  pěšky=%s  vozidlo=%s  (mostovka %s / hladina %s)' % (r['name'], r['cls'], r['L'], r['hw'] * 2, r['wc'], r['air'], r['foot'], r['veh'], r['cy'], r['lvl']))
    check(len(rows) >= 6, 've výseku je %d mostů přes vodu' % len(rows))
    nofoot = [r['name'] for r in rows if not r['foot']]
    nover = [r['name'] for r in rows if not r['veh']]
    if nofoot:   # diagnostika: kde se přerušuje souvislost
        d = pg.evaluate("""()=>BRG.list.filter(B=>B.wet).map(B=>{const E=__ends(B);
          const f=(ax,az,bx,bz)=>{const p=findPath(ax,az,bx,bz,false);return !!(p&&p.found);};
          const l=B.lines.reduce((m,p)=>brgLen(p)>brgLen(m)?p:m,B.lines[0]);const s=brgSmp(l,CS);const cells=[];
          for(let i=0;i<s.length;i+=2){const k=navCell(s[i],s[i+1]);cells.push(k<0?-1:NAV[k]*10+(NAVV[k]?1:0));}
          const nav=(p)=>{const k=navCell(p[0],p[1]);return k<0?-1:NAV[k];};
          return {name:B.name,L:B.L,naNav:nav(E.na),seNav:nav(E.se),na:E.na.map(Math.round),se:E.se.map(Math.round),a:E.a.map(Math.round),e:E.e.map(Math.round),
            aToE:f(E.a[0],E.a[1],E.e[0],E.e[1]),naToA:f(E.na[0],E.na[1],E.a[0],E.a[1]),eToSe:f(E.e[0],E.e[1],E.se[0],E.se[1]),
            deckCells:cells.join(','),nlines:B.lines.length}}).filter(r=>!r.aToE||!r.naToA||!r.eToSe)""")
        for r in d:
            print('   diag', r)
        g = pg.evaluate("""()=>{const B=__B('Palackého most');if(!B)return null;const E=__ends(B),o={};
          const grid=(c,R)=>{const rows=[];for(let dz=-R;dz<=R;dz+=CS){let s='';for(let dx=-R;dx<=R;dx+=CS){const k=navCell(c[0]+dx,c[1]+dz);s+=k<0?'#':(NAV[k]?(DYN[k]?'d':String(NAV[k])):'.');}rows.push(s);}return rows;};
          o.cs=CS;o.gridE=grid(E.e,36);o.gridSe=grid(E.se,24);
          o.pts=[[E.e[0]-20,E.e[1]],[E.e[0]-40,E.e[1]],[E.e[0]-60,E.e[1]]].map(p=>{const q=findFree(p[0],p[1],10,300)||p;const f=findPath(E.e[0],E.e[1],q[0],q[1],false);return [q.map(Math.round),!!(f&&f.found)];});
          return o;}""")
        print('   Palackého most, okolí východního konce (NAV: . = zeď/voda, číslo = průchodnost, d = DYN) :')
        if g:
            print('   CS=%s' % g['cs'])
            for row in g['gridE']:
                print('    ', row)
            print('   okolí cíle:')
            for row in g['gridSe']:
                print('    ', row)
            print('   cesty od konce:', g['pts'])
    big = [r for r in rows if r['L'] >= 100]
    bad = [r['name'] for r in big if not r['foot'] or r['foot']['near'] > 12 or not r['veh'] or r['veh']['near'] > 14]
    check(not bad, 'u mostů nad 100 m (%d) vede cesta pěšky i vozidlem po mostě (výjimky: %s)' % (len(big), bad))
    check(not nofoot, 'pěšky se dá přejít všechny mosty (nejdou: %s)' % nofoot)
    check(not nover, 'vozidlem se dá přejít všechny mosty (nejdou: %s)' % nover)
    ctx.close()


def brod(b):
    print('b) brody: kudy se dá přejít řeku mimo most')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const o={};let wcells=0,pass=0,passFoot=0,ex=[];
      for(const w of WATERS){const x0=Math.max(w.b[0],-HALF+CS),x1=Math.min(w.b[2],HALF-CS),z0=Math.max(w.b[1],-HALF+CS),z1=Math.min(w.b[3],HALF-CS);
        for(let z=z0;z<z1;z+=CS)for(let x=x0;x<x1;x+=CS){if(!pipR(x+CS/2,z+CS/2,w.rs))continue;wcells++;const k=navCell(x+CS/2,z+CS/2);if(k<0)continue;
          if(NAV[k]>0&&H(x+CS/2,z+CS/2)<w.lvl-0.5){pass++;const near=BRG.list.some(B=>brgDist(B,x+CS/2,z+CS/2)<B.hw+4);if(!near){passFoot++;if(ex.length<10)ex.push([Math.round(x+WOX),Math.round(z+WOZ),NAV[k],NAVF[k]]);}}}}
      const per=[];WATERS.forEach((w,wi)=>{let n=0,sx=0,sz=0,dm=0,tot=0;const x0=Math.max(w.b[0],-HALF+CS),x1=Math.min(w.b[2],HALF-CS),z0=Math.max(w.b[1],-HALF+CS),z1=Math.min(w.b[3],HALF-CS);
        for(let z=z0;z<z1;z+=CS)for(let x=x0;x<x1;x+=CS){if(!pipR(x+CS/2,z+CS/2,w.rs))continue;tot++;const k=navCell(x+CS/2,z+CS/2);if(k>=0&&NAV[k]>0&&H(x+CS/2,z+CS/2)<w.lvl-0.5&&!BRG.list.some(B=>brgDist(B,x+CS/2,z+CS/2)<B.hw+4)){n++;sx+=x;sz+=z;dm+=w.lvl-H(x+CS/2,z+CS/2);}}
        if(n)per.push({wi:wi,n:n,tot:tot,lvl:Math.round(w.lvl),cx:Math.round(sx/n),cz:Math.round(sz/n),dm:Math.round(dm/n*10)/10,bb:w.b.map(Math.round)});});
      o.per=per.sort((a,b)=>b.n-a.n).slice(0,8);
      o.wcells=wcells;o.pass=pass;o.outsideBridge=passFoot;o.ex=ex;o.CS=CS;
      // skutečná chůze: všechny mosty zničit (bez obětí) a poslat jednotky přes řeku
      BRG.list.forEach(B=>{if(!B.dead)brgDie(B,0,true);});
      const B=__B('Čechův most'),E=__ends(B);
      o.leaks=BRG.list.filter(Bx=>Bx.wet&&Bx.L>=100).map(Bx=>{const Ex=__ends(Bx);const pf=findPath(Ex.na[0],Ex.na[1],Ex.se[0],Ex.se[1],false);return [Bx.name,!!(pf&&pf.found)];}).filter(v=>v[1]).map(v=>v[0]);
      o.pathFoot=!!findPath(E.na[0],E.na[1],E.se[0],E.se[1],false).found;o.pathVeh=!!findPath(E.na[0],E.na[1],E.se[0],E.se[1],true).found;
      return o;}""")
    print('  ', r)
    print('   podle vodních ploch (n průchodných zatopených buněk, cx/cz lokální):', r['per'])
    check(r['outsideBridge'] == 0, 'žádná skutečně zatopená buňka (terén > 0,5 m pod hladinou) mimo mosty není průchodná (brodů: %d, průchodných zatopených buněk celkem %d; příklady [x,z,NAV,flags]: %s)' % (r['outsideBridge'], r['pass'], r['ex']))
    check(not r['leaks'], 'po zničení všech mostů nevede cesta pěšky mezi konci žádného velkého mostu (úniky: %s)' % r['leaks'])
    check(not r['pathFoot'] and not r['pathVeh'], 'po zničení všech mostů hledač cesty přes řeku nic nenajde (pěšky %s, vozidlo %s)' % (r['pathFoot'], r['pathVeh']))
    pg.evaluate(CLEAR)
    res = {}
    for ty in ('soldier', 'tank'):
        rr = pg.evaluate("""ty=>{const B=__B('Čechův most'),E=__ends(B);const r=__walk(ty,E.na[0],E.na[1],E.se[0],E.se[1],120);r.na=E.na.map(Math.round);delete r.u;return r;}""", ty)
        res[ty] = rr
        print('  ', ty, {k: v for k, v in rr.items() if k != 'path'})
        check(rr['arr'] < 0 and rr['wet'] == 0 and rr['minD'] > rr['air'] * .5, '%s bez mostů řeku nepřejde ani nepřebrodí (zbývá %s m z %s m, vzorků ve vodě %d)' % (ty, rr['minD'], rr['air'], rr['wet']))
    # povel na bod uprostřed řeky: jednotka se do vody nedostane
    rr = pg.evaluate("""()=>{const B=__B('Čechův most');const g=window.__game;const mx=B.x,mz=B.z;let q=null;
      for(let d=30;d<120&&!q;d+=10)for(const s of [-1,1]){const E=__ends(B);const x=mx+E.dx*0,z=mz;const px=x+(-E.dz)*s*d*2,pz=z+E.dx*s*d*2;if(brgLvl(px,pz)===brgLvl(px,pz)){q=[px,pz];break;}}
      if(!q)return {q:null};const u=g.spawn('soldier',0,E0=__ends(B).na[0],__ends(B).na[1]);const ok=g.execCmd(0,{c:'mv',ids:[u.id],x:q[0],z:q[1]});
      g.step(1/30,30*60);return {q:q.map(Math.round),inWater:brgLvl(u.x,u.z)===brgLvl(u.x,u.z)&&H(u.x,u.z)<brgLvl(u.x,u.z)-0.5,pos:[Math.round(u.x),Math.round(u.z)],d:Math.round(Math.hypot(u.x-q[0],u.z-q[1])),dead:u.dead};}""")
    print('   cíl ve vodě:', rr)
    check(rr.get('q') is None or not rr['inWater'], 'povel do vody: jednotka se do ní nedostane')
    ctx.close()


def zniceny(b):
    print('c) zničený most: jednotky jdou jinudy / nedojdou')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    pg.evaluate(CLEAR)
    r = pg.evaluate("""()=>{const B=__B('Čechův most'),E=__ends(B),o={};
      const a=__walk('soldier',E.na[0],E.na[1],E.se[0],E.se[1],400);o.live={arr:a.arr,air:a.air,over:a.over,wet:a.wet};a.u.hp=0;kill(a.u);
      brgDie(B,0,true);o.live2=BRG.live;
      const p=findPath(E.na[0],E.na[1],E.se[0],E.se[1],false);o.found=!!(p&&p.found);
      if(o.found){let L=0;for(let i=1;i<p.length;i++)L+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);o.len=Math.round(L);o.near=Math.round(Math.min.apply(null,Array.from(p,q=>brgDist(B,q[0],q[1]))));
        const vias=BRG.list.filter(x=>!x.dead).map(x=>[x.name,Math.round(Math.min.apply(null,Array.from(p,q=>brgDist(x,q[0],q[1]))))]).filter(v=>v[1]<12);o.via=vias;}
      const w=__walk('soldier',E.na[0],E.na[1],E.se[0],E.se[1],900);o.after={arr:w.arr,t:w.t,air:w.air,minD:w.minD,over:w.over,wet:w.wet,low:w.lowest};w.u.hp=0;kill(w.u);
      const v=__walk('tank',E.na[0],E.na[1],E.se[0],E.se[1],900);o.afterV={arr:v.arr,t:v.t,minD:v.minD,over:v.over,wet:v.wet,low:v.lowest};
      return o;}""")
    print('  ', r)
    check(r['live']['arr'] > 0, 'před zničením pěšák přešel Čechův most za %s s' % r['live']['arr'])
    check((not r['found']) or r['near'] > 10, 'po zničení cesta nevede přes Čechův most (%s)' % {k: r.get(k) for k in ('found', 'len', 'near', 'via')})
    if r['found']:
        check(r['after']['arr'] > 0 and r['after']['wet'] == 0, 'pěšák dorazil jinudy za %s s (původně %s s, vzdušně %s m, trasa %s m), v řece mimo most %d vzorků, po mostě %s' % (r['after']['arr'], r['live']['arr'], r['after']['air'], r['len'], r['after']['wet'], r.get('via')))
        check(r['afterV']['arr'] > 0 and r['afterV']['wet'] == 0, 'tank dorazil jinudy za %s s, v řece mimo most %d vzorků' % (r['afterV']['arr'], r['afterV']['wet']))
    else:
        check(r['after']['arr'] < 0 and r['after']['over'] == 0, 'bez náhradní trasy pěšák nedojde a nejde do vody')
    # snímek ruin
    pg.evaluate("""()=>{const g=window.__game,B=__B('Čechův most');g.cam.x=B.x;g.cam.z=B.z+20;g.cam.dist=260;g.step(1/30,10);}""")
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(OUT, 'cechuv_zniceny.png'))
    ctx.close()


def nusle(b):
    print('d) Nuselský most (údolí): přechod horem')
    url = BASE + TEST.replace(os.sep, '/') + boot({'fac': 'pra', 'mis': '0', 'nen': '1', 'diff': 'normal', 'mis2': 'd_nusle', 'auto': 1})
    ctx, pg = page(b, url)
    wait_js(pg, "window.__game&&window.__game.state==='play'&&window.__game.mis&&window.__game.mis.d.id==='d_nusle'", 500)
    pg.evaluate("()=>{window.__game.paused=true}")
    pg.evaluate(HELP)
    pg.evaluate("()=>{window.__game.mis=null;}")
    pg.evaluate(CLEAR)
    r = pg.evaluate("""()=>{const B=brgNear(misLX(1508,-8487),misLZ(1508,-8487),250),o={};if(!B)return {none:1};
      const E=__ends(B);o.name=B.name;o.dry=B.dry;o.L=B.L;o.hw=B.hw;o.cy=Math.round(B.cy*10)/10;o.terr=Math.round(H(B.x,B.z)*10)/10;o.alt=Math.round(B.alt*10)/10;
      o.ends=[E.na.map(Math.round),E.se.map(Math.round)];
      const pf=findPath(E.na[0],E.na[1],E.se[0],E.se[1],false),pv=findPath(E.na[0],E.na[1],E.se[0],E.se[1],true);
      const near=p=>p&&p.found?Math.round(Math.max.apply(null,Array.from(p,q=>brgDist(B,q[0],q[1])))):null;
      o.foot=!!(pf&&pf.found);o.veh=!!(pv&&pv.found);o.footMaxOff=near(pf);o.vehMaxOff=near(pv);
      const res={};
      for(const ty of ['soldier','tank','htank']){const w=__walk(ty,E.na[0],E.na[1],E.se[0],E.se[1],400);
        res[ty]={arr:w.arr,t:w.t,air:w.air,minD:w.minD,dead:w.dead,
          hi:Math.round(Math.max.apply(null,w.path.map(p=>p[2]-p[3]))*10)/10};w.u.hp=0;kill(w.u);}
      o.walk=res;
      // všechny buňky mostu
      o.d=BRG.D.reduce((a,v)=>a+(v?1:0),0);
      return o;}""")
    print('  ', r)
    check(not r.get('none') and r['dry'], 'Nuselský most nalezen jako suchý most %s' % {k: r.get(k) for k in ('name', 'L', 'cy', 'terr')})
    check(r['foot'] and r['veh'], 'cesta pěšky %s i vozidlem %s z konce na konec existuje' % (r['foot'], r['veh']))
    for ty, w in r['walk'].items():
        check(w['arr'] > 0, '%s přešel Nuselský most za %s s (vzdušně %s m)' % (ty, w['arr'], w['air']))
    # snímek: jednotky uprostřed
    pg.evaluate(CLEAR)
    pg.evaluate("""()=>{const g=window.__game,B=brgNear(misLX(1508,-8487),misLZ(1508,-8487),250),E=__ends(B);
      const mk=(ty,s,off)=>g.spawn(ty,0,E.a[0]+E.dx*s+(-E.dz)*off,E.a[1]+E.dz*s+E.dx*off);
      window.__shotU=[mk('soldier',B.L*.5,-1.5),mk('soldier',B.L*.52,1.5),mk('tank',B.L*.6,0)];window.__shotU.forEach(u=>{u.hold=true;});
      g.cam.x=B.x;g.cam.z=B.z+30;g.cam.dist=260;g.step(1/30,3);}""")
    pg.wait_for_timeout(1500)
    pg.screenshot(path=os.path.join(OUT, 'nuselsky_jednotky.png'))
    ctx.close()


def pruchod(b):
    print('e) průchodnost navigace v zástavbě a na předmostích (souvislost mřížky NAV, náhodné dvojice bodů)')
    ctx, pg = skirmish(b)
    pg.evaluate(HELP)
    r = pg.evaluate("""()=>{const o={},N=NC*NC,comp=new Int32Array(N).fill(-1),sizes=[];
      for(const veh of [false,true]){comp.fill(-1);sizes.length=0;
        const ok=k=>veh?(NAVV[k]>0&&DYN[k]===0):(NAV[k]>0&&DYN[k]===0);
        const q=new Int32Array(N);let nc=0;
        for(let s0=0;s0<N;s0++){if(comp[s0]>=0||!ok(s0))continue;let h=0,t=0;q[t++]=s0;comp[s0]=nc;
          while(h<t){const k=q[h++],i=k%NC,j=(k/NC)|0;
            for(let dj=-1;dj<=1;dj++)for(let di=-1;di<=1;di++){if(!di&&!dj)continue;const a=i+di,c=j+dj;if(a<1||c<1||a>=NC-1||c>=NC-1)continue;const k2=c*NC+a;if(comp[k2]>=0||!ok(k2))continue;
              if(di&&dj&&(!ok(j*NC+a)||!ok(c*NC+i)))continue;comp[k2]=nc;q[t++]=k2;}}
          sizes.push(t);nc++;}
        let big=0;sizes.forEach((v,i)=>{if(v>sizes[big])big=i;});
        let tot=0,inBig=0,roadTot=0,roadBig=0;for(let k=0;k<N;k++){if(comp[k]<0)continue;tot++;if(comp[k]===big)inBig++;if(NAV[k]===3){roadTot++;if(comp[k]===big)roadBig++;}}
        // izolované kapsy nad 400 buněk (~6400 m2): těžiště
        const pk=[];sizes.forEach((v,i)=>{if(i!==big&&v>=400)pk.push([i,v]);});
        const cen=pk.slice(0,6).map(([ci,v])=>{let sx=0,sz=0,n=0;for(let k=0;k<N;k++)if(comp[k]===ci){sx+=k%NC;sz+=(k/NC)|0;n++;}return [Math.round((sx/n)*CS-HALF+WOX),Math.round((sz/n)*CS-HALF+WOZ),v];});
        // konce mostů v hlavní komponentě
        const ends=BRG.list.filter(B=>B.wet&&B.L>=100).map(B=>{const E=__ends(B);const kk=(p)=>{const k=navCell(p[0],p[1]);return k>=0&&comp[k]===big;};
          const ka=navCell(E.a[0]-E.dx*8,E.a[1]-E.dz*8),ke=navCell(E.e[0]+E.dx*8,E.e[1]+E.dz*8);
          return [B.name,ka>=0&&comp[ka]===big,ke>=0&&comp[ke]===big];});
        o[veh?'veh':'foot']={comps:nc,tot:tot,inBig:Math.round(inBig/tot*1000)/10,roadShare:Math.round(roadBig/roadTot*1000)/10,pockets:pk.length,cen:cen,ends:ends.filter(e=>!e[1]||!e[2])};
      }
      // náhodné dvojice silničních buněk 300–900 m od sebe (deterministicky, hash indexu), cesta pěšky a vozidlem
      const roads=[];for(let k=0;k<N;k+=7)if(NAV[k]===3&&walkableV((k%NC)*CS-HALF+2,((k/NC)|0)*CS-HALF+2))roads.push(k);
      let h=12345;const rnd=()=>{h=(Math.imul(h,1103515245)+12345)>>>0;return h/4294967296;};
      let n=0,f=0,v=0,fail=[];
      for(let t=0;t<400&&n<40;t++){const a=roads[(rnd()*roads.length)|0],c=roads[(rnd()*roads.length)|0];
        const ax=(a%NC)*CS-HALF+2,az=((a/NC)|0)*CS-HALF+2,cx=(c%NC)*CS-HALF+2,cz=((c/NC)|0)*CS-HALF+2,d=Math.hypot(ax-cx,az-cz);if(d<300||d>900)continue;n++;
        const pf=findPath(ax,az,cx,cz,false),pv=findPath(ax,az,cx,cz,true);if(pf&&pf.found)f++;if(pv&&pv.found)v++;else if(fail.length<6)fail.push([Math.round(ax+WOX),Math.round(az+WOZ),Math.round(cx+WOX),Math.round(cz+WOZ),!!(pf&&pf.found)]);}
      o.pairs={n:n,foot:f,veh:v,fail:fail};
      return o;}""")
    for k in ('foot', 'veh'):
        print('  ', k, r[k])
    print('   dvojice:', r['pairs'])
    check(r['foot']['inBig'] >= 90 and r['foot']['roadShare'] >= 97, 'pěšky: %s %% průchodných buněk a %s %% silnic leží v jedné souvislé oblasti (kapes nad 6400 m2: %d)' % (r['foot']['inBig'], r['foot']['roadShare'], r['foot']['pockets']))
    check(r['veh']['roadShare'] >= 95, 'vozidlem: %s %% silnic v hlavní oblasti, %s %% průchodných buněk' % (r['veh']['roadShare'], r['veh']['inBig']))
    check(not r['foot']['ends'], 'předmostí všech velkých mostů je v hlavní oblasti (pěšky; mimo: %s)' % r['foot']['ends'])
    check(not r['veh']['ends'], 'předmostí všech velkých mostů je v hlavní oblasti (vozidlem; mimo: %s)' % r['veh']['ends'])
    check(r['pairs']['n'] >= 20 and r['pairs']['foot'] >= r['pairs']['n'] * .9 and r['pairs']['veh'] >= r['pairs']['n'] * .9, 'náhodné dvojice silnic 300-900 m: cesta pěšky %d / %d, vozidlem %d / %d' % (r['pairs']['foot'], r['pairs']['n'], r['pairs']['veh'], r['pairs']['n']))
    # skutečná chůze v hustém centru: 3 jednotky přes Staré Město
    pg.evaluate(CLEAR)
    w = pg.evaluate("""()=>{const o={};const B=__B('Karlův most'),M=__B('Čechův most');const E=__ends(M);
      // z levého břehu Čechova mostu k Mánesovu mostu (po nábřeží a přes zástavbu), potom z konce k Palackého
      const T=__B('Palackého most'),F=__ends(T);
      o.a=['soldier','tank'].map(ty=>{const r=__walk(ty,E.se[0],E.se[1],F.na[0],F.na[1],240);delete r.u;return {ty:ty,arr:r.arr,t:r.t,air:r.air,minD:r.minD,end:r.end};});
      return o;}""")
    print('   chůze Čechův (jih) -> Palackého (sever):', w)
    pg.evaluate("""()=>{const g=window.__game,T=__B('Palackého most'),E=__ends(T);g.cam.x=T.x;g.cam.z=T.z+25;g.cam.dist=320;g.step(1/30,2);}""")
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(OUT, 'predmosti_palackeho.png'))
    ctx.close()


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        t0 = time.time()
        for key, fn in (('chuze', chuze), ('prehled', prehled), ('brod', brod), ('zniceny', zniceny), ('nusle', nusle), ('pruchod', pruchod)):
            if ONLY in ('', key):
                fn(b)
        print('  celkem %.0f s' % (time.time() - t0))
        b.close()
    print('chyby v konzoli:', errs[:8])
    global ok
    ok &= not errs


def main():
    for d in ('terrain', 'buildings', 'osm', 'strategy'):
        if not os.path.isdir(os.path.join(DATA, d)):
            print('chybí beta2/data/%s' % d)
            sys.exit(1)
    smoke.EXTRA += "camSet:camSet,get FACT(){return FACT;},"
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
